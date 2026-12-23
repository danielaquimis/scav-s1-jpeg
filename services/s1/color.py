# S1 exercises 2, 4, 5 and 7
import numpy as np

from services.s1.ffmpeg_tools import run_ffmpeg


class ColorTranslator:

    # BT.601 coefficients, the same ones that are in the T1 slides
    def rgb_to_yuv(self, r, g, b):
        y = 0.257 * r + 0.504 * g + 0.098 * b + 16
        u = -0.148 * r - 0.291 * g + 0.439 * b + 128
        v = 0.439 * r - 0.368 * g - 0.071 * b + 128
        return y, u, v

    def yuv_to_rgb(self, y, u, v):
        b = 1.164 * (y - 16) + 2.018 * (u - 128)
        g = 1.164 * (y - 16) - 0.813 * (v - 128) - 0.391 * (u - 128)
        r = 1.164 * (y - 16) + 1.596 * (v - 128)
        return r, g, b

    def to_8bit(self, values):
        # values are stored as integers 0-255 in a real file
        return tuple(int(min(255, max(0, round(x)))) for x in values)

    # ---- exercise 4 ----
    def resize_image(self, input_file, factor, output_file, algorithm=None):
        # factor 2 -> 1/2, factor 4 -> 1/4 ...
        # -2 keeps the size even (some formats need that)
        args = ["-i", input_file, "-vf", f"scale=iw/{factor}:-2"]
        if algorithm is not None:
            args += ["-sws_flags", algorithm]
        args.append(output_file)
        run_ffmpeg(args)
        return output_file

    # ---- exercise 5 ----
    def zigzag(self, block):
        # go through the anti-diagonals (i + j = constant).
        # even diagonals go up (row decreasing), odd ones go down
        n = 8
        block = np.asarray(block)
        if block.shape != (n, n):
            raise ValueError(f"zigzag needs an 8x8 block, got {block.shape}")
        out = []
        for d in range(2 * n - 1):
            if d % 2 == 0:
                i = min(d, n - 1)
                while i >= 0 and d - i < n:
                    out.append(block[i, d - i].item())  # .item() keeps 2.7 as 2.7
                    i -= 1
            else:
                j = min(d, n - 1)
                while j >= 0 and d - j < n:
                    out.append(block[d - j, j].item())
                    j -= 1
        return out

    def inverse_zigzag(self, values):
        # same walk as zigzag() but writing instead of reading
        n = 8
        if len(values) != n * n:
            raise ValueError(f"inverse_zigzag needs 64 values, got {len(values)}")
        block = np.zeros((n, n))
        k = 0
        for d in range(2 * n - 1):
            if d % 2 == 0:
                i = min(d, n - 1)
                while i >= 0 and d - i < n:
                    block[i][d - i] = values[k]
                    k += 1
                    i -= 1
            else:
                j = min(d, n - 1)
                while j >= 0 and d - j < n:
                    block[d - j][j] = values[k]
                    k += 1
                    j -= 1
        return block

    # ---- exercise 7 ----
    def rle_encode(self, values):
        # list of (value, how many times in a row)
        if len(values) == 0:
            return []
        encoded = []
        current = values[0]
        count = 1
        for v in values[1:]:
            if v == current:
                count += 1
            else:
                encoded.append((int(current), count))
                current = v
                count = 1
        encoded.append((int(current), count))
        return encoded

    def rle_decode(self, encoded):
        values = []
        for value, count in encoded:
            values += [value] * count
        return values
