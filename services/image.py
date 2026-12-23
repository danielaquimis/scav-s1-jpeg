"""Image operations (P1 ex 4 and 6)."""
import numpy as np
from PIL import Image

from services.ffmpeg_client import IMAGE_FORMATS
from services.s1 import ColorTranslator, compare, mini_jpeg, psnr

# The "j" formats are full range (0-255), the ones JPEG uses
CHROMA_JPEG = {"4:4:4": "yuvj444p", "4:2:2": "yuvj422p", "4:2:0": "yuvj420p"}


def finite(value):
    """Infinite PSNR (identical images) is not valid JSON: use None."""
    return None if np.isinf(value) else round(float(value), 4)


class ImageProcessor:
    """Resize, chroma subsampling and the JPEG vs JPEG2000 battle."""

    def __init__(self, ffmpeg):
        self.ffmpeg = ffmpeg
        self.translator = ColorTranslator()

    def size(self, path):
        """Return (width, height). Raises FFmpegError if it's no image."""
        data = self.ffmpeg.probe(path, "-show_streams", formats=IMAGE_FORMATS)
        stream = data["streams"][0]
        return stream["width"], stream["height"]

    def resize(self, source, output, factor, algorithm):
        """S1 ex 4: divide the size by a factor."""
        self.translator.resize_image(str(source), factor, str(output),
                                     algorithm)

    def rgb_to_yuv(self, r, g, b):
        """S1 ex 2: one pixel, rounded to 8 bits."""
        return self.translator.to_8bit(self.translator.rgb_to_yuv(r, g, b))

    @staticmethod
    def mini_jpeg(source, quality):
        """S1 ex 8: estimated size and PSNR of our own JPEG (gray)."""
        with Image.open(source) as image:
            gray = np.array(image.convert("L"))
        decoded, pairs = mini_jpeg(gray, quality)
        value = psnr(gray, decoded)
        return {"width": gray.shape[1], "height": gray.shape[0],
                "raw_bytes": gray.size, "rle_pairs": pairs,
                # Same estimate as in S1: 2 bytes value + 1 byte count
                "size_bytes": pairs * 3,
                "psnr_db": finite(value)}

    def chroma(self, source, output, mode):
        """Save as JPEG with the chosen chroma subsampling."""
        self.ffmpeg.run(["-i", source, "-pix_fmt", CHROMA_JPEG[mode],
                         "-q:v", 2, "-frames:v", 1, output])

    def _search(self, source, output, target, args_for, low, high):
        """Binary search: lowest compression that fits in target bytes.

        args_for(level) gives the encoder options; higher level = smaller.
        """
        best = high
        while low <= high:
            level = (low + high) // 2
            self.ffmpeg.run(["-i", source, *args_for(level),
                             "-frames:v", 1, output])
            if output.stat().st_size <= target:
                best, high = level, level - 1
            else:
                low = level + 1
        self.ffmpeg.run(["-i", source, *args_for(best),
                         "-frames:v", 1, output])

    def battle(self, source, folder, target):
        """JPEG vs JPEG2000 at (as close as possible) the same file size."""
        rivals = {
            "jpeg": (folder / "out.jpg", 1, 69, lambda q: [
                # S1 ex 8: q goes up to 69 if qmin and qmax change too
                "-c:v", "mjpeg", "-pix_fmt", "yuvj420p", "-qmin", q,
                "-qmax", q, "-q:v", q]),
            # For OpenJPEG, compression_level is the ratio (20 = 20:1)
            "jpeg2000": (folder / "out.jp2", 1, 1000, lambda ratio: [
                "-c:v", "libopenjpeg", "-pix_fmt", "yuv420p",
                "-compression_level", ratio]),
        }
        report = {"target_bytes": target}
        for name, (output, low, high, args_for) in rivals.items():
            self._search(source, output, target, args_for, low, high)
            size = output.stat().st_size
            # JPEG steps are big: JPEG2000 must fit in what JPEG really used
            target = min(target, size)
            quality, similarity = compare(str(output), str(source))
            report[name] = {
                "size_bytes": size,
                "target_reached": size <= target,
                "psnr_db": finite(quality),
                "ssim": similarity,
            }
        return report
