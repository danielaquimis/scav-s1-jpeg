# Seminar 1 - JPEG and JPEG2000: the exercises
#
# How to run (from the root of the repo, with ffmpeg installed):
#   python -m services.s1.exercises              -> every exercise (2 to 9)
#   python -m services.s1.exercises 5            -> only exercise 5
#   python -m services.s1.exercises rgb 255 0 0  -> round trip of one colour
#
# If there is no input.png in the folder it uses the "coffee" picture from scikit-image.

import os
import sys
import numpy as np
from PIL import Image

from services.s1 import (DCT, DWT, ColorTranslator, compare, mini_jpeg, psnr,
                         run_ffmpeg)
from services.s1.ffmpeg_tools import call_ffmpeg

IMG = "input.png"
OUT = "results"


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
    encoders = call_ffmpeg(["-hide_banner", "-encoders"]).stdout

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
    