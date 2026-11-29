# first_seminar.py
# Seminar 1 - JPEG and JPEG2000
#
# How to run:
#   python first_seminar.py              -> runs every exercise (2 to 9)
#   python first_seminar.py 5            -> runs only exercise 5
#   python first_seminar.py rgb 255 0 0  -> round trip of one RGB colour
#
# Needs: numpy, scipy, pywavelets, pillow and ffmpeg installed.
# If there is no input.png in the folder it uses the "coffee" picture from scikit-image.

import os
import sys
import subprocess
import numpy as np
from PIL import Image
from scipy.fft import dctn, idctn
import pywt

IMG = "input.png"
OUT = "results"


def run_ffmpeg(args):
    # small helper so I don't have to write the same thing every time
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + args
    subprocess.run(cmd, check=True)


def compare(img1, img2, gray=False):
    # returns (psnr, ssim) between two images using the ffmpeg filters
    fmt = "gray" if gray else "rgb24"
    result = []
    for f in ["psnr", "ssim"]:
        p = subprocess.run(["ffmpeg", "-i", img1, "-i", img2, "-lavfi",
                            f"[0]format={fmt}[a];[1]format={fmt}[b];[a][b]{f}",
                            "-f", "null", "-"], capture_output=True, text=True)
        lines = [l for l in p.stderr.splitlines() if f.upper() in l]
        if p.returncode != 0 or not lines:
            raise RuntimeError(f"ffmpeg {f} failed on {img1} / {img2}:\n{p.stderr}")
        line = lines[-1]
        if f == "psnr":
            result.append(float(line.split("average:")[1].split()[0]))
        else:
            result.append(float(line.split("All:")[1].split()[0]))
    return result[0], result[1]


def psnr(a, b):
    mse = np.mean((a.astype(float) - b.astype(float)) ** 2)
    if mse == 0:
        return float("inf")
    return 10 * np.log10(255 ** 2 / mse)


# ---------------------------------------------------------------------------
# Exercise 2, 4, 5, 7 -> methods in my class
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Exercise 6 -> DCT + quantization
# ---------------------------------------------------------------------------
class DCT:

    # standard JPEG luminance table (Annex K of the standard)
    LUMA_TABLE = np.array([
        [16, 11, 10, 16, 24, 40, 51, 61],
        [12, 12, 14, 19, 26, 58, 60, 55],
        [14, 13, 16, 24, 40, 57, 69, 56],
        [14, 17, 22, 29, 51, 87, 80, 62],
        [18, 22, 37, 56, 68, 109, 103, 77],
        [24, 35, 55, 64, 81, 104, 113, 92],
        [49, 64, 78, 87, 103, 121, 120, 101],
        [72, 92, 95, 98, 112, 100, 103, 99],
    ])

    def __init__(self, quality=50):
        self.quality = quality
        self.table = self.quant_table(quality)

    def quant_table(self, quality):
        # scaling used by libjpeg (IJG) for the quality factor 1-100
        quality = max(1, min(100, quality))
        if quality < 50:
            scale = 5000 / quality
        else:
            scale = 200 - 2 * quality
        table = np.floor((self.LUMA_TABLE * scale + 50) / 100)
        table[table < 1] = 1
        return table

    def encode(self, block):
        # pixels 0..255 -> centered around 0 -> DCT-II
        return dctn(block.astype(float) - 128, type=2, norm="ortho")

    def decode(self, coefs):
        return idctn(coefs, type=2, norm="ortho") + 128

    def quantize(self, coefs):
        return np.round(coefs / self.table).astype(int)

    def dequantize(self, q):
        return q * self.table


# ---------------------------------------------------------------------------
# Exercise 9 -> DWT
# ---------------------------------------------------------------------------
class DWT:

    def __init__(self, wavelet="haar"):
        self.wavelet = wavelet

    def encode(self, img):
        # pywt gives cA, (cH, cV, cD)
        # I call them LL, LH, HL, HH (horizontal details, vertical details, diagonal)
        LL, (LH, HL, HH) = pywt.dwt2(img.astype(float), self.wavelet)
        return LL, LH, HL, HH

    def decode(self, LL, LH, HL, HH):
        return pywt.idwt2((LL, (LH, HL, HH)), self.wavelet)

    def subbands_image(self, LL, LH, HL, HH):
        # puts the 4 subbands in the classic square layout
        def norm(x, details):
            if details:
                x = np.abs(x)  # details can be negative
                x = x / (x.max() + 1e-9) * 255 * 3  # *3 so you can see something
            else:
                span = x.max() - x.min()
                # a flat LL (constant image) would divide by 0 -> NaN
                x = (x - x.min()) / span * 255 if span > 0 else np.zeros_like(x)
            return np.clip(x, 0, 255)

        top = np.hstack([norm(LL, False), norm(LH, True)])
        bottom = np.hstack([norm(HL, True), norm(HH, True)])
        return np.vstack([top, bottom]).astype(np.uint8)


# ---------------------------------------------------------------------------
# The exercises
# ---------------------------------------------------------------------------
def exercise2(colours=None):
    print("\n=== 2) RGB <-> YUV ===")
    ct = ColorTranslator()
    if colours is None:
        colours = [(0, 0, 0), (255, 255, 255), (255, 0, 0), (0, 255, 0),
                   (0, 0, 255), (128, 128, 128), (200, 100, 50), (17, 89, 203)]
    for rgb in colours:
        yuv = ct.to_8bit(ct.rgb_to_yuv(*rgb))
        back = ct.to_8bit(ct.yuv_to_rgb(*yuv))
        back_float = ct.yuv_to_rgb(*ct.rgb_to_yuv(*rgb))
        print(f"{rgb} -> {yuv} -> {back}  same: {back == rgb}  "
              f"(without rounding: {tuple(round(x, 2) for x in back_float)})")

    # try a lot of colours to see how often it fails
    total = 0
    exact = 0
    for r in range(0, 256, 5):
        for g in range(0, 256, 5):
            for b in range(0, 256, 5):
                back = ct.to_8bit(ct.yuv_to_rgb(*ct.to_8bit(ct.rgb_to_yuv(r, g, b))))
                total += 1
                if back == (r, g, b):
                    exact += 1
    print(f"{exact} of {total} colours come back exactly ({exact / total * 100:.1f}%)")


def exercise3():
    print("\n=== 3) The chroma lie ===")
    folder = os.path.join(OUT, "ex3")
    os.makedirs(folder, exist_ok=True)

    # raw files so the size is only the pixels, no compression involved
    sizes = {}
    for fmt in ["yuv444p", "yuv422p", "yuv420p", "yuv411p"]:
        raw = os.path.join(folder, f"{fmt}.yuv")
        run_ffmpeg(["-i", IMG, "-pix_fmt", fmt, "-f", "rawvideo", raw])
        sizes[fmt] = os.path.getsize(raw)
        # also back to png to look at it
        run_ffmpeg(["-i", IMG, "-vf", f"format={fmt},format=rgb24",
                    os.path.join(folder, f"view_{fmt}.png")])
    for fmt, s in sizes.items():
        print(f"{fmt}: {s} bytes ({s / sizes['yuv444p'] * 100:.0f}% of 4:4:4)")

    # blur only U,V and then only Y with extractplanes / mergeplanes
    for name, blur_y, blur_uv in [("blur_chroma", "null", "gblur=sigma=15"),
                                  ("blur_luma", "gblur=sigma=15", "null")]:
        graph = ("format=yuv444p,extractplanes=y+u+v[y][u][v];"
                 f"[y]{blur_y}[y2];[u]{blur_uv}[u2];[v]{blur_uv}[v2];"
                 "[y2][u2][v2]mergeplanes=0x001020:yuv444p,format=rgb24")
        out = os.path.join(folder, name + ".png")
        run_ffmpeg(["-i", IMG, "-filter_complex", graph, out])
        p, s = compare(out, IMG)
        print(f"{name}: PSNR {p:.2f} dB, SSIM {s:.3f}")
    run_ffmpeg(["-i", IMG, "-i", os.path.join(folder, "blur_chroma.png"),
                "-i", os.path.join(folder, "blur_luma.png"), "-filter_complex",
                "[0]format=rgb24[a];[a][1][2]hstack=inputs=3",
                os.path.join(folder, "original_chroma_luma.png")])


def exercise4():
    print("\n=== 4) Resize with FFmpeg ===")
    folder = os.path.join(OUT, "ex4")
    os.makedirs(folder, exist_ok=True)
    ct = ColorTranslator()

    for factor in [2, 4, 8]:
        out = ct.resize_image(IMG, factor, os.path.join(folder, f"resized_1_{factor}.png"))
        w, h = Image.open(out).size
        print(f"1/{factor}: {w}x{h}")

    # default is bicubic. Compare with others: go down to 1/4 and back up
    # to the original size (always with bicubic) and measure the PSNR
    print("\nDown to 1/4 with each algorithm, then back up to compare:")
    w, h = Image.open(IMG).size
    for alg in ["bicubic", "neighbor", "bilinear", "area", "lanczos"]:
        small = ct.resize_image(IMG, 4, os.path.join(folder, f"small_{alg}.png"), alg)
        back = os.path.join(folder, f"back_{alg}.png")
        run_ffmpeg(["-i", small, "-vf", f"scale={w}:{h}", "-sws_flags", "bicubic", back])
        p, s = compare(back, IMG)
        print(f"{alg:9}  PSNR {p:.2f} dB  SSIM {s:.4f}")

    # zoom of the 1/8 version: neighbor vs bicubic vs lanczos so you can see it
    tiles = []
    for alg in ["neighbor", "bicubic", "lanczos"]:
        small = ct.resize_image(IMG, 8, os.path.join(folder, f"eighth_{alg}.png"), alg)
        tiles.append(small)
    run_ffmpeg(["-i", tiles[0], "-i", tiles[1], "-i", tiles[2], "-filter_complex",
                "[0][1][2]hstack=inputs=3,scale=iw*4:ih*4:flags=neighbor",
                os.path.join(folder, "compare_1_8_neighbor_bicubic_lanczos.png")])


def exercise5():
    print("\n=== 5) Zigzag ===")
    ct = ColorTranslator()
    block = np.arange(64).reshape(8, 8)
    print(block)
    zz = ct.zigzag(block)
    print("zigzag:", zz)
    back = ct.inverse_zigzag(zz)
    print("inverse is the same block:", np.array_equal(back, block))


def exercise6():
    print("\n=== 6) DCT + quantization ===")
    img = np.array(Image.open(IMG).convert("L"))
    block = img[248:256, 384:392]  # block on the edge of the spoon, lots of detail
    print("original block:\n", block)

    for quality in [90, 50, 10]:
        d = DCT(quality)
        coefs = d.encode(block)
        q = d.quantize(coefs)
        rec = np.clip(np.round(d.decode(d.dequantize(q))), 0, 255)
        # high frequencies = bottom right half of the block
        high = sum(q[i][j] != 0 for i in range(8) for j in range(8) if i + j >= 8)
        print(f"\nquality {quality}: {np.count_nonzero(q)} non zero coefs, "
              f"{high} of them in the high frequencies, block PSNR {psnr(block, rec):.1f} dB")
        print(q)


def mini_jpeg(img, quality):
    # gray image -> 8x8 blocks -> DCT -> quantization -> zigzag -> RLE
    # and back. Returns the decoded image and the number of RLE pairs
    ct = ColorTranslator()
    d = DCT(quality)
    h, w = img.shape
    # pad so the size is a multiple of 8
    H = (h + 7) // 8 * 8
    W = (w + 7) // 8 * 8
    padded = np.pad(img, ((0, H - h), (0, W - w)), mode="edge")

    stream = []  # all the encoded blocks
    for i in range(0, H, 8):
        for j in range(0, W, 8):
            q = d.quantize(d.encode(padded[i:i + 8, j:j + 8]))
            stream.append(ct.rle_encode(ct.zigzag(q)))
    pairs = sum(len(b) for b in stream)

    # decoder
    out = np.zeros((H, W))
    k = 0
    for i in range(0, H, 8):
        for j in range(0, W, 8):
            q = ct.inverse_zigzag(ct.rle_decode(stream[k]))
            out[i:i + 8, j:j + 8] = d.decode(d.dequantize(q))
            k += 1
    out = np.clip(np.round(out), 0, 255).astype(np.uint8)
    return out[:h, :w], pairs


def exercise7():
    print("\n=== 7) Run-length encoding ===")
    ct = ColorTranslator()
    img = np.array(Image.open(IMG).convert("L"))
    d = DCT(50)
    q = d.quantize(d.encode(img[248:256, 384:392]))
    zz = ct.zigzag(q)
    rle = ct.rle_encode(zz)
    print("zigzag:", zz)
    print("RLE:", rle)
    print(f"{len(zz)} values -> {len(rle)} pairs")
    print("decoded == original:", ct.rle_decode(rle) == zz)


def exercise8():
    print("\n=== 8) Mini-JPEG vs FFmpeg ===")
    folder = os.path.join(OUT, "ex8")
    os.makedirs(folder, exist_ok=True)
    gray_png = os.path.join(folder, "gray.png")
    run_ffmpeg(["-i", IMG, "-vf", "format=gray", gray_png])
    img = np.array(Image.open(gray_png))
    h, w = img.shape
    print(f"original: {w}x{h} = {w * h} bytes raw")

    print("\nMy mini-JPEG:")
    for quality in [90, 50, 10]:
        rec, pairs = mini_jpeg(img, quality)
        Image.fromarray(rec).save(os.path.join(folder, f"mini_q{quality}.png"))
        # rough size: 2 bytes for the value + 1 byte for the count per pair
        print(f"quality {quality}: {pairs} RLE pairs (~{pairs * 3} bytes), "
              f"PSNR {psnr(img, rec):.2f} dB")

    print("\nFFmpeg JPEG (-q:v, lower = better):")
    for n in [2, 10, 31]:
        out = os.path.join(folder, f"ffmpeg_q{n}.jpg")
        run_ffmpeg(["-i", gray_png, "-q:v", str(n), out])
        p, _ = compare(out, gray_png, gray=True)
        print(f"-q:v {n}: {os.path.getsize(out)} bytes, PSNR {p:.2f} dB")

    # hardest: by default qmax is 31 so -q:v above 31 does nothing.
    # the mjpeg encoder accepts up to 69 if I also change qmin/qmax
    out = os.path.join(folder, "ffmpeg_hardest.jpg")
    run_ffmpeg(["-i", gray_png, "-q:v", "69", "-qmin", "69", "-qmax", "69", out])
    p, s = compare(out, gray_png, gray=True)
    print(f"hardest (-q:v 69): {os.path.getsize(out)} bytes, PSNR {p:.2f} dB, SSIM {s:.3f}")


def exercise9():
    print("\n=== 9) DWT: JPEG vs JPEG2000 ===")
    folder = os.path.join(OUT, "ex9")
    os.makedirs(folder, exist_ok=True)

    # DWT class and subbands
    img = np.array(Image.open(IMG).convert("L"))
    dwt = DWT("haar")
    LL, LH, HL, HH = dwt.encode(img)
    rec = dwt.decode(LL, LH, HL, HH)
    print(f"DWT -> IDWT max error: {np.abs(rec - img).max():.2e}")
    Image.fromarray(dwt.subbands_image(LL, LH, HL, HH)).save(
        os.path.join(folder, "subbands_LL_LH_HL_HH.png"))

    # battle at the same small size
    jpg = os.path.join(folder, "battle.jpg")
    run_ffmpeg(["-i", IMG, "-q:v", "45", "-qmin", "45", "-qmax", "45", jpg])
    target = os.path.getsize(jpg)

    j2k = os.path.join(folder, "battle.jp2")
    w, h = Image.open(IMG).size
    encoders = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                              capture_output=True, text=True).stdout

    if "libopenjpeg" in encoders:
        # with libopenjpeg -compression_level is the compression ratio,
        # so I try a few until the size is close to the jpeg one
        ratio = w * h * 3 / target
        for _ in range(6):
            run_ffmpeg(["-i", IMG, "-c:v", "libopenjpeg", "-compression_level",
                        str(int(ratio)), j2k])
            ratio = ratio * os.path.getsize(j2k) / target
    else:
        # my ffmpeg (mac/brew) doesn't have libopenjpeg, so I use the native
        # jpeg2000 encoder. Bigger -q:v = smaller file, so I search the q
        # that gives a size just below the jpeg one (binary search)
        low, high = 1, 5000
        while low < high:
            q = (low + high) // 2
            run_ffmpeg(["-i", IMG, "-c:v", "jpeg2000", "-q:v", str(q),
                        "-tile_width", str(w), "-tile_height", str(h), j2k])
            if os.path.getsize(j2k) > target:
                low = q + 1
            else:
                high = q
        run_ffmpeg(["-i", IMG, "-c:v", "jpeg2000", "-q:v", str(low),
                    "-tile_width", str(w), "-tile_height", str(h), j2k])

    for name, f in [("JPEG", jpg), ("JPEG2000", j2k)]:
        p, s = compare(f, IMG)
        print(f"{name:9} {os.path.getsize(f)} bytes  PSNR {p:.2f} dB  SSIM {s:.4f}")

    # screenshots: whole images and a zoom (spoon area) x3
    run_ffmpeg(["-i", IMG, "-i", jpg, "-i", j2k, "-filter_complex",
                "[0]format=rgb24[a];[1]format=rgb24[b];[2]format=rgb24[c];"
                "[a][b][c]hstack=inputs=3", os.path.join(folder, "original_jpeg_jpeg2000.png")])
    crop = "crop=160:120:300:220,scale=iw*3:ih*3:flags=neighbor"
    run_ffmpeg(["-i", IMG, "-i", jpg, "-i", j2k, "-filter_complex",
                f"[0]format=rgb24,{crop}[a];[1]format=rgb24,{crop}[b];"
                f"[2]format=rgb24,{crop}[c];[a][b][c]hstack=inputs=3",
                os.path.join(folder, "zoom_original_jpeg_jpeg2000.png")])


if __name__ == "__main__":
    if not os.path.exists(IMG):
        from skimage import data
        Image.fromarray(data.coffee()).save(IMG)
    os.makedirs(OUT, exist_ok=True)

    exercises = {"2": exercise2, "3": exercise3, "4": exercise4, "5": exercise5,
                 "6": exercise6, "7": exercise7, "8": exercise8, "9": exercise9}

    if len(sys.argv) == 5 and sys.argv[1] == "rgb":
        exercise2([tuple(int(x) for x in sys.argv[2:5])])
    elif len(sys.argv) == 2:
        if sys.argv[1] not in exercises:
            sys.exit(f"unknown exercise '{sys.argv[1]}', choose one of {', '.join(exercises)}")
        exercises[sys.argv[1]]()
    else:
        for ex in exercises.values():
            ex()
    