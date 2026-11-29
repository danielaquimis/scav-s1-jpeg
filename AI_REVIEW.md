# AI_REVIEW.md: Exercise 10, AI code review

Two AIs reviewed `first_seminar.py`:

| # | AI | What it was asked for | Output |
|---|----|-----------------------|--------|
| 1 | ChatGPT | maths review, bug hunt, unit tests (3 prompts) | review text (kept in the [appendix](#appendix-chatgpt-review-original-answer)); its test file was **not delivered** to the repo |
| 2 | Claude (Claude Code, Opus 5.5) | code review + unit tests that really run with `pytest` | the review table below, `test_first_seminar.py` (92 tests) |

## 1. Prompts used

### ChatGPT (3 prompts, `first_seminar.py` uploaded)

1. > Review mathematical correctness, especially RGB/YUV conversion, DCT normalization, quantization and DWT.
2. > Identify bugs or possible runtime failures.
3. > Generate pytest unit tests for every class and method without modifying the original implementation.

### Claude Code (1 prompt, run inside the repo folder)

> Here is exercise 10 of the seminar (slide attached). Apply it to this repository:
>
> - Do a **code review** of `first_seminar.py`.
> - Write **pytest unit tests** for each class and method, and make sure they run.
> - Deliver `AI_REVIEW.md` with the prompts used and a table: *suggestion → accepted / rejected → why*.
> - If a test fails, work out whose fault it is: the code's or the AI's.

<sub>Original wording: "do the step 10 on the folder", with the slide of exercise 10 attached.</sub>

I did not just copy the reviews. I checked each suggestion against the code and ran it on real inputs. Then I accepted it, accepted it only as documentation, or rejected it.

## 2. Suggestions: accepted / rejected / why

Source: **G** = ChatGPT, **C** = Claude, **G+C** = both found it.

| # | Src | Suggestion | Decision | Why |
|---|-----|-----------|----------|-----|
| 1 | C | `zigzag()` uses `int(...)`, so a float block is **silently truncated** (2.7 becomes 2) | ✅ Accepted | Real bug, reproduced. It was hidden because I only call zigzag on quantized ints, but the method is wrong for any other input. Fixed with `.item()`, which keeps ints as `int` and floats as `float`. |
| 2 | G+C | `zigzag()` hard-codes 8×8 and does not check the shape | ✅ Accepted | Reproduced: a 16×16 block **silently returns only 64 values**, and a 4×4 block crashes with an unclear `IndexError`. Now it raises `ValueError` for anything that is not 8×8. |
| 3 | G+C | `inverse_zigzag()` does not check that it gets 64 values | ✅ Accepted | With fewer values it gives an `IndexError`. With 65 values the extra one is **silently dropped**. Now it raises `ValueError`. |
| 4 | G+C | `DWT.subbands_image()` divides by zero when LL is constant | ✅ Accepted | Reproduced with a flat image: `RuntimeWarning`, NaN, and then a NaN→uint8 cast, which gives garbage. Now a flat LL is drawn as 0. |
| 5 | G+C | `compare()` crashes with `IndexError` if ffmpeg fails | ✅ Accepted | Reproduced with a missing file. The error said nothing useful. It now raises `RuntimeError` with ffmpeg's stderr. |
| 6 | G | Unknown exercise number on the CLI gives a `KeyError` | ✅ Accepted | Small, user-facing. It now prints the valid choices and exits with code 1. |
| 7 | G | Explain that `mini_jpeg()` is a simplified JPEG (no DC differential coding, no Huffman, no file headers), and that the Haar DWT is not a full JPEG2000 | ✅ Accepted (documentation only) | This is right, and I need it to explain the size estimate in exercise 8 (`~3 bytes per RLE pair` is a rough estimate, not a real file size). The code comment already says *"8x8 blocks -> DCT -> quantization -> zigzag -> RLE"*, so I changed no code. |
| 8 | G | RGB↔YUV uses limited-range BT.601 (Y 16–235), not full range | ✅ Accepted (explanation only) | This is correct and intentional: they are the coefficients from the T1 slides. The tests check it (black → 16, white → 235). |
| 9 | G+C | `to_8bit()` / `np.round` use round-half-to-even ("banker's rounding") | ❌ Rejected | I measured it: only **0.47 %** of the components in the exercise 2 grid (1970 of 421 824) land exactly on .5. Both rounding rules keep the error ≤ 0.5. Changing it would only move a few results by 1 and change the statistic I already reported. A test (`test_to_8bit_uses_bankers_rounding`) documents the behaviour. |
| 10 | G | Odd image sizes reconstruct one pixel bigger after IDWT | ❌ Rejected (no code change) | This is how pywt works (it pads by symmetric extension), not a bug in my class. The decoder only gets the subbands, so it cannot know the original size. The caller has to crop. `input.png` is 600×400 (even), so exercise 9 is not affected. A test documents and checks the cropped result. |
| 11 | G | Validate the `factor` in `resize_image()` | ❌ Rejected | The factors are hard-coded (2, 4, 8). A bad factor already fails loudly: ffmpeg returns an error and `check=True` raises `CalledProcessError` (tested). More validation would just repeat that. |
| 12 | G | `DCT.quantize()` assumes 8×8 | ❌ Rejected | The quantization table is 8×8 by definition (JPEG). numpy already raises a clear broadcasting error for other shapes. |
| 13 | G | `rle_decode()` should validate the counts | ❌ Rejected | Its only input is the output of `rle_encode()`, which can only produce counts ≥ 1. Validating a format I produce myself is just noise here. |
| 14 | G | `mini_jpeg()` assumes a non-empty 2D image | ❌ Rejected | The input is always `convert("L")` / `format=gray`, so it is 2D. Even a 1×1 image works (tested). |
| 15 | C | `zigzag`/RLE do not belong in a class called `ColorTranslator` (low cohesion) | ❌ Rejected | The seminar statement asks for these exercises as methods of the same class, so I follow the assignment. |
| 16 | C | Import `pywt` lazily so the module loads without it | ❌ Rejected | pywavelets is a stated requirement of the seminar (header of the file). Optional imports only add complexity. |
| 17 | G | Trust its result "63 / 63 tests passed" | ❌ Rejected | The test file was never delivered, so I cannot run it. ChatGPT also says it ran the tests with a **placeholder instead of PyWavelets**, so the DWT was never really tested. I replaced it with a suite that runs here with the real libraries. |

**Result:** 8 accepted (6 code fixes and 2 explanations), 9 rejected.

## 3. Unit tests

File: `test_first_seminar.py`. **92 tests, all passing.**

```bash
python3 -m venv .venv
.venv/bin/pip install numpy scipy pywavelets pillow pytest
.venv/bin/python -m pytest -v
```

(The tests that need ffmpeg are skipped automatically if it is not installed.)

| Area | Methods / functions covered | What is checked |
|------|------------------------------|-----------------|
| `ColorTranslator` colour | `rgb_to_yuv`, `yuv_to_rgb`, `to_8bit` | BT.601 reference values (black, white, R, G, B), neutral chroma for greys, round trip error ≤ 3, clipping, ints |
| `ColorTranslator` zigzag | `zigzag`, `inverse_zigzag` | the exact JPEG standard order (typed in by hand, not generated by the code), inverse, no float truncation, bad shapes and lengths |
| `ColorTranslator` RLE | `rle_encode`, `rle_decode` | basic cases, empty input, all-zero block = 1 pair, round trip on a real quantized block |
| `ColorTranslator` resize | `resize_image` | output size for 1/2, 1/4, 1/8, all 5 algorithms, error on a missing input |
| `DCT` | `__init__`, `quant_table`, `encode`, `decode`, `quantize`, `dequantize` | q50 = standard table, q100 = ones, q1 = ×50, clamping, monotonic tables, DC = 8·mean, no uint8 overflow, Parseval (energy), exact inverse, quantization error ≤ step/2 |
| `DWT` | `__init__`, `encode`, `decode`, `subbands_image` | 4 half-size bands, Haar constant image (LL = 2c), edge in only one detail band, perfect reconstruction (haar, db2, bior2.2), odd sizes, layout and type, flat image without NaN |
| helpers | `psnr`, `run_ffmpeg`, `compare` | known PSNR values, no uint8 wrap-around, ffmpeg PSNR = numpy PSNR, identical images → inf / SSIM 1, errors |
| integration | `mini_jpeg`, `exercise5` | shapes incl. odd and 1×1, flat image → 1 pair per block and lossless, q100 > 45 dB, higher quality gives better PSNR and more pairs |

All expected values come from the maths or the standard (BT.601 tables, the JPEG zigzag order, Haar and DCT properties), **not from running my code and copying what it printed**. Otherwise the tests would only prove that the code does what it does.

## 4. "If a test fails, whose fault is it?"

I ran the same test file against both versions of the code:

| Code version | Result |
|--------------|--------|
| original (`git show HEAD:first_seminar.py`) | **10 failed**, 82 passed |
| after the accepted fixes | **92 passed** |

The 10 failures on the original code were:

- `test_does_not_truncate_floats` → suggestion #1
- `test_rejects_wrong_shape` ×3 → #2 (for 16×16 the old code returned a wrong result with no error)
- `test_inverse_rejects_wrong_length` ×4 → #3
- `test_subbands_image_constant_image_no_nan` → #4
- `test_compare_missing_file_raises` → #5

**These were my faults, not the AI's.** For each one I reproduced the bad behaviour by hand before trusting the test. A failing test can also be the test's fault, though. For example, a test that expected "half-up" rounding in `to_8bit()` would fail, but there it is the test that is wrong (see #9). So the rule I followed: before deciding who is guilty, check the **expected value against the theory**, not against the code or the AI.

---

## Appendix: ChatGPT review (original answer)

_Kept as received. Its claims are evaluated in the table above._

I've reviewed the structure of your `first_seminar.py` implementation. I would approach this as a proper code review with three separate objectives:

1. **Mathematical validation:** Check whether the transformations implement the intended JPEG/JPEG2000 mathematics, not just whether the code executes.
2. **Software reliability:** Identify incorrect outputs, edge cases, invalid inputs and possible runtime failures.
3. **Automated testing:** Create a separate pytest suite covering the classes, methods and important standalone functions, without changing your original implementation.

One important distinction: a transformation can be mathematically correct but still have implementation problems, particularly with image dimensions, input validation and numerical edge cases.

## **1. Mathematical correctness: initial findings**

| Component    | Assessment              | Main observation                                                                                                     |
| ------------ | ----------------------- | -------------------------------------------------------------------------------------------------------------------- |
| RGB ↔ YUV    | Mostly correct          | Coefficients implement limited-range BT.601 Y′CbCr, commonly called YUV in image-processing exercises.               |
| DCT          | Correct                 | `norm="ortho"` provides an orthonormal DCT-II, suitable for JPEG's 8×8 transform.                                    |
| Quantization | Mostly correct          | IJG quality scaling and the standard luminance table are implemented correctly.                                      |
| Zigzag       | Correct for 8×8         | Traversal and inverse traversal are consistent, but dimensions and input lengths are not validated.                  |
| RLE          | Correct for valid input | Basic run-length encoding and decoding work conceptually; malformed input is not handled.                            |
| DWT          | Mostly correct          | PyWavelets decomposition and reconstruction are used correctly, but subband visualization has a numerical edge case. |

A few important details:

- **RGB/YUV:** These coefficients assume gamma-encoded RGB and studio-range values (Y: 16–235, chroma centered around 128). They are not a full-range RGB conversion.
- **DCT:** The forward and inverse transforms are mathematically consistent. The 128 level shift is also correct for JPEG.
- **Quantization:** The quality scaling is correct for integer quality factors from 1 to 100. However, `np.round()` uses ties-to-even rounding, which can differ from other JPEG quantization implementations at exact half-integer values.
- **DWT:** Constant-valued approximation subbands can cause division by zero in `subbands_image()`. Odd image dimensions can also produce a reconstructed image larger than the original.

These are worth distinguishing from outright mathematical errors.

## **2. Runtime and implementation problems**

I also confirmed that the Python source parses and compiles successfully. However, I could not execute the complete module in this environment because `PyWavelets` (`pywt`) is not installed.

The most relevant potential failures are:

| Location               | Problem                                           | Possible consequence                                   |
| ---------------------- | ------------------------------------------------- | ------------------------------------------------------ |
| `compare()`            | Assumes FFmpeg produces the expected output lines | `IndexError` or `ValueError`                           |
| `resize_image()`       | No validation of `factor`                         | Invalid FFmpeg filter or unexpected dimensions         |
| `zigzag()`             | Hardcoded 8×8 traversal                           | Incorrect results or `IndexError` for other dimensions |
| `inverse_zigzag()`     | No validation of input length                     | `IndexError` for fewer than 64 values                  |
| `rle_decode()`         | No validation of run lengths                      | Invalid or unexpected output                           |
| `DCT.quantize()`       | Assumes an 8×8 coefficient matrix                 | Broadcasting errors                                    |
| `DWT.subbands_image()` | Divides by zero for constant LL subbands          | Runtime warnings and potentially misleading output     |
| `mini_jpeg()`          | Assumes a nonempty, two-dimensional image         | Padding or shape errors                                |
| CLI                    | Invalid exercise number produces `KeyError`       | Unfriendly termination                                 |

There are also environmental dependencies: FFmpeg must be installed and accessible, and the fallback image requires scikit-image.

## **3. Pytest test suite**

**test_first_seminar.py**

340 lines · Separate test file · Original implementation unchanged

Created

**68 parametrized test cases**

| Test category         | Coverage |
| --------------------- | -------- |
| ColorTranslator       | 22       |
| DCT                   | 15       |
| DWT                   | 5        |
| Helper functions      | 5        |
| Mini-JPEG integration | 21       |

The test file covers every public method in all three classes, plus the important standalone functions.

Download the pytest suite

### **What the tests verify**

**ColorTranslator**

- RGB/YUV reference values.
- RGB → YUV → RGB round trips.
- Clipping and rounding to 8-bit.
- FFmpeg resize command construction.
- Zigzag ordering and inverse reconstruction.
- RLE encoding and decoding.

**DCT**

- Quantization tables at qualities 1, 10, 25, 50, 75, 90 and 100.
- Correct standard luminance table.
- Forward/inverse DCT reconstruction.
- Zero coefficients for a constant 128 block.
- Quantization and dequantization consistency.

**DWT**

- Four-subband decomposition.
- Haar reconstruction.
- Constant-image reconstruction.
- Subband visualization dimensions and data type.
- Custom wavelet selection.

**Mini-JPEG**

- Different image dimensions, including odd dimensions.
- Quality factors 10, 50 and 90.
- Output dimensions and data types.
- Reconstruction and RLE pair count.

### **Test execution**

I ran the suite in the available environment, using a lightweight placeholder for the unavailable PyWavelets dependency to test the independent components.

**Execution results**

63 passed

# **63 / 63**

63 passed · 5 DWT tests not executed because PyWavelets is unavailable in this environment.

To run the complete suite on your computer:

```
pip install pytest numpy scipy pywavelets pillow
python -m pytest -v test_first_seminar.py
```

Keep the test file in the same directory as your original `first_seminar(1).py`.

## **4. My recommendations before submission**

There are three improvements I would prioritize.

**1. Fix the DWT visualization normalization.**

Currently:

```
x = (x - x.min()) / (x.max() - x.min()) * 255
```

When the approximation coefficients are constant, the denominator is zero. A safe implementation should explicitly handle that case.

**2. Add input validation.**

In particular:

- Require 8×8 matrices for zigzag and DCT quantization.
- Require exactly 64 values for inverse zigzag.
- Reject invalid resize factors.
- Validate RLE counts.

**3. Clarify what your JPEG implementation actually represents.**

Your `mini_jpeg()` is a simplified JPEG pipeline, not a complete JPEG encoder. It implements DCT, quantization, zigzag and basic RLE, but does not implement the complete JPEG entropy-coding process, DC differential coding or file structure.

Likewise, your Haar DWT demonstrates wavelet decomposition, but it is not a complete JPEG2000 implementation.

These distinctions are important if you need to explain your mathematical decisions during the seminar.

**My overall assessment:** Your implementation has a solid mathematical foundation. The DCT and quantization are particularly well structured. I would focus on edge cases, numerical robustness and clearly explaining the simplifications rather than rewriting the code.

Most importantly, I have kept your original implementation untouched. The new test suite is entirely separate.
