# scav-s1-jpeg

First seminar of Video from the course SCAV: **S1 – Build your own JPEG** (JPEG · JPEG2000 · FFmpeg).

## How to run

Requirements: Python 3, FFmpeg, and the packages `numpy scipy pywavelets pillow` (`pytest` for the tests).

```bash
python3 -m venv .venv
.venv/bin/pip install numpy scipy pywavelets pillow pytest
```

```bash
.venv/bin/python first_seminar.py          # every exercise (2 to 9)
.venv/bin/python first_seminar.py 5        # only exercise 5
.venv/bin/python first_seminar.py rgb 255 0 0   # RGB -> YUV -> RGB of one colour
```

The output images go to `results/exN/`.

```bash
.venv/bin/python -m pytest -v              # unit tests (exercise 10)
```

---

## 1) Install FFmpeg

Screenshots of `ffmpeg -version` and `ffmpeg -codecs`:

![ffmpeg -version](<Screenshot 2026-11-29 at 21.53.39.png>)
![ffmpeg -codecs](<Screenshot 2026-11-29 at 21.53.46.png>)

Installed on macOS with Homebrew (`brew install ffmpeg`). This build has no `libopenjpeg`, so exercise 9 uses FFmpeg's native `jpeg2000` encoder.

## 2) RGB ↔ YUV

Code: `ColorTranslator.rgb_to_yuv()`, `yuv_to_rgb()`, `to_8bit()`. Run: `first_seminar.py 2`

```
(0, 0, 0)       -> (16, 128, 128)  -> (0, 0, 0)        same: True
(255, 0, 0)     -> (82, 90, 240)   -> (255, 1, 0)      same: False  (without rounding: (254.95, 0.03, 0.12))
(0, 255, 0)     -> (145, 54, 34)   -> (0, 255, 1)      same: False
(200, 100, 50)  -> (123, 91, 175)  -> (200, 101, 50)   same: False
(17, 89, 203)   -> (85, 189, 88)   -> (16, 89, 203)    same: False
23179 of 140608 colours come back exactly (16.5%)
```

**Round trip RGB → YUV → RGB: do you get exactly the same values? If not, why not?**

No, not always. Only 16.5% of the colours I tested come back exactly; the rest are off by ±1 in one or more channels. There are two reasons:
1. **Rounding to 8 bits.** Y, U and V are floats, but a file stores them as integers from 0 to 255, so each one gets rounded. That small error is then multiplied by the inverse coefficients (1.164, 1.596, 2.018…), so it can push an RGB value to the next integer.
2. **The coefficients are rounded too.** The forward and inverse matrices only have 3 decimals, so they are not exact inverses. Even without rounding YUV, (255, 0, 0) comes back as (254.95, 0.03, 0.12). On top of that, studio-range Y is only 16–235 (219 levels for 256 RGB values), so several RGB colours end up with the same YUV value.

## 3) The chroma lie

Run: `first_seminar.py 3`. Results in `results/ex3/`.

Raw 600×400 frames (`-f rawvideo`, so no compression):

| Format | Size (bytes) | % of 4:4:4 |
|--------|--------------|------------|
| yuv444p | 720000 | 100% |
| yuv422p | 480000 | 67% |
| yuv420p | 360000 | 50% |
| yuv411p | 360000 | 50% |

![original / chroma blurred / luma blurred](results/ex3/original_chroma_luma.png)

Same Gaussian blur (σ = 15) on only one part each time:

| Blurred | PSNR (dB) | SSIM |
|---------|-----------|------|
| chroma (U, V) | 29.42 | 0.904 |
| luma (Y) | 19.93 | 0.492 |

**Blur only the chroma vs. only the luma: which one do you notice?**

The luma blur, straight away. The whole picture goes soft, you can't see the wood grain anymore and the edges of the cup and spoon are gone. With the chroma blur the picture still looks sharp. You only notice something if you look closely at the edges, where a bit of colour bleeds (for example, a reddish halo around the white rim of the cup). The numbers agree: SSIM 0.90 for the chroma blur and 0.49 for the luma blur.

**Why do JPEG and every video codec do this? (2–3 lines)**

Our eyes have many more rods/cones for brightness detail than for colour detail, so we see the edges and texture in Y and barely notice lost resolution in U and V. Subsampling the chroma (4:2:0 keeps ¼ of each chroma plane) cuts the raw data in half before any DCT runs, and the picture looks almost the same. You save 50% of the data almost for free.

## 4) Resize with FFmpeg

Code: `ColorTranslator.resize_image()`. Run: `first_seminar.py 4`. Results in `results/ex4/`.

Sizes: 1/2 → 300×200, 1/4 → 150×100, 1/8 → 75×50.

Each algorithm downscales to 1/4, then the result is scaled back to 600×400 with bicubic and compared with the original:

| Algorithm | PSNR (dB) | SSIM |
|-----------|-----------|------|
| bicubic | 25.87 | 0.7556 |
| neighbor | 23.97 | 0.7150 |
| bilinear | 25.43 | 0.7337 |
| area | 25.85 | 0.7558 |
| lanczos | 25.97 | 0.7609 |

![1/8 with neighbor / bicubic / lanczos](results/ex4/compare_1_8_neighbor_bicubic_lanczos.png)

**Which scaling algorithm does FFmpeg use by default? How does it compare with the others?**

The default of the `scale` filter (libswscale) is **bicubic**. It does well: it is almost tied with `area` and just below `lanczos`, which is the best one (+0.1 dB, +0.005 SSIM), but lanczos is slower because it uses a bigger kernel. `bilinear` is a bit softer, and `neighbor` is clearly the worst (−1.9 dB). Neighbor just drops pixels and doesn't average anything, so you get aliasing: in the 1/8 image the wood grain and the spoon look jagged and noisy, while bicubic and lanczos look smooth. For downscaling, bicubic is a good default between quality and speed.

## 5) Zigzag

Code: `ColorTranslator.zigzag()`, `inverse_zigzag()`. Run: `first_seminar.py 5`

On a block with the values 0..63: `[0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, …, 55, 62, 63]`, and `inverse_zigzag` gives back the same block.

**Why this order? (one line)**

It goes through the coefficients from low to high frequency, so after quantization the non-zero values end up at the start and the zeros are grouped in one long run at the end, which RLE compresses very well.

## 6) DCT + quantization

Code: class `DCT` (`encode`, `decode`, `quant_table`, `quantize`, `dequantize`). Run: `first_seminar.py 6`

Block: 8×8 of the gray image at rows 248–255, columns 384–391 (edge of the spoon, lots of detail). "High frequencies" = coefficients with i + j ≥ 8 (bottom-right half).

| Quality | Non-zero coefs | In high frequencies | Block PSNR (dB) |
|---------|----------------|---------------------|-----------------|
| 90 | 60 | 26 | 36.1 |
| 50 | 25 | 2 | 21.8 |
| 10 | 7 | 0 | 18.1 |

**What happens to the high-frequency coefficients when the quality goes down?**

They become zero. A lower quality multiplies the quantization table by a bigger factor, and the table already has its biggest steps (around 100) in the high frequencies. So the small high-frequency coefficients get rounded to 0 first. At q90 there are still 26 of them, at q50 only 2, and at q10 none: only 7 low-frequency coefficients are left (DC + a few AC). The block loses its fine detail and gets smoother/blockier, and the PSNR goes from 36 to 18 dB. It also helps compression: more zeros means longer zero runs for RLE.

## 7) Run-length encoding

Code: `ColorTranslator.rle_encode()`, `rle_decode()`. Run: `first_seminar.py 7`

Same block as in exercise 6, quality 50, after the zigzag:

```
zigzag: [-48, -7, 8, 3, -8, 4, 0, 3, -2, -1, -2, 2, -1, 1, -1, 0, -2, 2, -2, 2, 0, 0, 0, -1, 2, -1,
         0, 0, 0, 0, 0, -1, 1, 0, 0, …(18 zeros)…, -1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0]
RLE:    [(-48, 1), (-7, 1), (8, 1), (3, 1), (-8, 1), (4, 1), (0, 1), (3, 1), (-2, 1), (-1, 1), (-2, 1),
         (2, 1), (-1, 1), (1, 1), (-1, 1), (0, 1), (-2, 1), (2, 1), (-2, 1), (2, 1), (0, 3), (-1, 1),
         (2, 1), (-1, 1), (0, 5), (-1, 1), (1, 1), (0, 18), (-1, 1), (0, 3), (1, 1), (0, 8)]
64 values -> 32 pairs
decoded == original: True
```

The lossless round trip works. 64 values become 32 pairs, and almost all the gain comes from the zero runs at the end ((0, 18), (0, 8)…). In the first part, where nearly every value is different, a (value, count) pair is actually *bigger* than the value alone. That is why real JPEG uses (number of zeros before, value) pairs plus an End-Of-Block code, and then Huffman on top.

## 8) Mini-JPEG vs FFmpeg

Code: `mini_jpeg()`. Run: `first_seminar.py 8`. Results in `results/ex8/`.

Gray 600×400 image (240000 bytes raw). The mini-JPEG size is an estimate: 3 bytes per RLE pair (2 for the value + 1 for the count).

| Encoder | Setting | Size | PSNR (dB) |
|---------|---------|------|-----------|
| mini-JPEG | quality 90 | ~294459 B (98153 pairs) | 40.00 |
| mini-JPEG | quality 50 | ~129879 B (43293 pairs) | 32.39 |
| mini-JPEG | quality 10 | ~48447 B (16149 pairs) | 27.53 |
| FFmpeg | `-q:v 2` | 58570 B | 42.00 |
| FFmpeg | `-q:v 10` | 19617 B | 32.43 |
| FFmpeg | `-q:v 31` | 8918 B | 27.84 |
| FFmpeg (hardest) | `-q:v 69` | 6270 B | 25.61 (SSIM 0.659) |

**Comment on the results (mini-JPEG vs FFmpeg, hardest compression):**

In quality the two are very close: mini-JPEG q50 and FFmpeg `-q:v 10` both give ~32.4 dB, and q10 vs `-q:v 31` gives 27.5 vs 27.8 dB. That makes sense, because both are the same DCT + quantization. The big difference is size. FFmpeg's file is **5–7× smaller** for the same PSNR, and at q90 my "compressed" stream is even bigger than the raw image. The missing part is the entropy coding. My stream stores every (value, count) pair with fixed bytes, while real JPEG codes the DC as the difference from the previous block, uses (zero-run, size) symbols with an End-Of-Block code, and compresses them with Huffman. Those steps are lossless but they are where most of the bytes are saved.

The hardest compression only works if you also change `-qmin/-qmax` (qmax is 31 by default, so a higher `-q:v` alone does nothing). At `-q:v 69` the file goes down to 6270 B (≈38× smaller than raw), but the image falls apart: 25.6 dB, SSIM 0.66, with obvious 8×8 blocks and flat areas with no texture. Going from `-q:v 31` to 69 only saves 30% more bytes and costs over 2 dB, so the returns are small.

## 9) DWT: JPEG vs JPEG2000 battle

Code: class `DWT` (`encode`, `decode`, `subbands_image`). Run: `first_seminar.py 9`. Results in `results/ex9/`.

Haar DWT → IDWT gives back the image with a max error of 1.7·10⁻¹³ (so it is perfect reconstruction, only float error).

![LL LH / HL HH subbands](results/ex9/subbands_LL_LH_HL_HH.png)

JPEG at `-q:v 45`, and JPEG2000 (native FFmpeg encoder, one tile) with its `-q:v` found by binary search so both files are about the same size:

| Codec | Size (bytes) | PSNR (dB) | SSIM |
|-------|--------------|-----------|------|
| JPEG | 10772 | 26.10 | 0.6891 |
| JPEG2000 | 10765 | 26.19 | 0.6976 |

![original / JPEG / JPEG2000](results/ex9/original_jpeg_jpeg2000.png)
![zoom: original / JPEG / JPEG2000](results/ex9/zoom_original_jpeg_jpeg2000.png)

**Artifacts: blocking vs ringing/blur**

The numbers are almost tied (JPEG2000 +0.09 dB, +0.009 SSIM), but the zoom on the spoon looks very different. **JPEG** shows **blocking**: you can see the 8×8 grid everywhere, each block is flat or has a single gradient, and there are hard steps between neighbouring blocks, with colour blocks around the spoon (the chroma is even coarser). **JPEG2000** has no grid because the wavelet works on the whole image. Instead it is **blurry** and has **ringing**: the spoon is soft, the texture of the saucer is gone, and there are light/dark halos along strong edges like the spoon outline and the highlights. At this rate the JPEG2000 image is more pleasant to look at, because blur looks more natural to us than a block grid. Its PSNR advantage is still small, though (FFmpeg's native JPEG2000 encoder is not a very optimised one).

**If JPEG2000 wins… why is the whole world still using JPEG? (one paragraph)**

Because "a bit better" is not enough to replace something that works everywhere. JPEG has been the standard since 1992. Every browser, camera, phone, OS and image editor can decode it, often in hardware, while JPEG2000 never got browser support (only Safari had it, and it dropped it) and almost no camera saves it. JPEG2000 is also much more complex and slower to encode and decode (wavelets on the whole image plus EBCOT bit-plane coding, against 8×8 DCT + Huffman), and for a long time there were patent worries and few good free libraries. The gain only really shows at very low bitrates. At normal qualities, as in our test where the PSNR is almost the same, JPEG is "good enough" and the images are small anyway with today's bandwidth and storage. So JPEG2000 stayed in niches where its features matter (digital cinema DCPs, medical imaging/DICOM, archives, satellite images: lossless mode, high bit depth, progressive decoding by resolution/quality, regions of interest). And for the web, the newer formats (WebP, AVIF, JPEG XL) took the "better than JPEG" place instead.

## 10) AI code review

The only exercise where AI was allowed. The prompts, the table of suggestions (accepted / rejected / why) and the test results are in [AI_REVIEW.md](AI_REVIEW.md). The unit tests are in [test_first_seminar.py](test_first_seminar.py) (92 tests, all passing with `pytest`).
