# Unit tests of our S1 code (Seminar 1, exercise 10).
# P1 changes: the import, and FFmpeg can now be in the other container.
# Run with:  python -m pytest -v
#
# Expected values come from the JPEG standard / BT.601 / Haar maths, not from
# running the code, so a failing test means the code (or the test) is wrong.

import os
import shutil
import subprocess
import warnings

import numpy as np
import pytest
from PIL import Image

import services.s1 as fs
from services.s1 import exercises

HAS_FFMPEG = bool(shutil.which("ffmpeg") or os.getenv("FFMPEG_URL"))
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")

# JPEG zigzag order as listed in the standard (index = row * 8 + col)
JPEG_ZIGZAG = [
    0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5,
    12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63,
]


@pytest.fixture
def ct():
    return fs.ColorTranslator()


@pytest.fixture
def natural_image():
    # smooth gradient + some texture, deterministic
    rng = np.random.default_rng(0)
    y, x = np.mgrid[0:64, 0:80]
    img = 100 + 60 * np.sin(x / 9) * np.cos(y / 7) + rng.normal(0, 8, (64, 80))
    return np.clip(img, 0, 255).astype(np.uint8)


@pytest.fixture
def png(tmp_path, natural_image):
    path = tmp_path / "in.png"
    rgb = np.stack([natural_image] * 3, axis=-1)
    Image.fromarray(rgb).save(path)
    return str(path)


# ---------------------------------------------------------------------------
# ColorTranslator: rgb_to_yuv / yuv_to_rgb / to_8bit
# ---------------------------------------------------------------------------
class TestColorConversion:

    @pytest.mark.parametrize("rgb, yuv", [
        ((0, 0, 0), (16, 128, 128)),          # black -> studio-range black
        ((255, 255, 255), (235, 128, 128)),   # white -> studio-range white
        ((255, 0, 0), (82, 90, 240)),         # pure red (BT.601 reference)
        ((0, 255, 0), (145, 54, 34)),         # pure green
        ((0, 0, 255), (41, 240, 110)),        # pure blue
    ])
    def test_rgb_to_yuv_reference_values(self, ct, rgb, yuv):
        assert ct.to_8bit(ct.rgb_to_yuv(*rgb)) == yuv

    def test_grey_has_neutral_chroma(self, ct):
        for v in (0, 64, 128, 200, 255):
            _, u, vv = ct.rgb_to_yuv(v, v, v)
            assert u == pytest.approx(128, abs=0.5)
            assert vv == pytest.approx(128, abs=0.5)

    @pytest.mark.parametrize("rgb", [(0, 0, 0), (255, 255, 255), (200, 100, 50),
                                     (17, 89, 203), (128, 128, 128)])
    def test_float_round_trip_is_almost_exact(self, ct, rgb):
        # without the 8-bit rounding the two matrices are (almost) inverses
        back = ct.yuv_to_rgb(*ct.rgb_to_yuv(*rgb))
        assert back == pytest.approx(rgb, abs=1.0)

    def test_8bit_round_trip_error_is_small(self, ct):
        worst = 0
        for r in range(0, 256, 15):
            for g in range(0, 256, 15):
                for b in range(0, 256, 15):
                    back = ct.to_8bit(ct.yuv_to_rgb(*ct.to_8bit(ct.rgb_to_yuv(r, g, b))))
                    worst = max(worst, *(abs(x - y) for x, y in zip(back, (r, g, b))))
        assert worst <= 3

    def test_yuv_to_rgb_black_and_white(self, ct):
        assert ct.to_8bit(ct.yuv_to_rgb(16, 128, 128)) == (0, 0, 0)
        assert ct.to_8bit(ct.yuv_to_rgb(235, 128, 128)) == (255, 255, 255)

    def test_to_8bit_clips_and_returns_ints(self, ct):
        out = ct.to_8bit((-20.3, 300.9, 12.6))
        assert out == (0, 255, 13)
        assert all(type(x) is int for x in out)

    def test_to_8bit_uses_bankers_rounding(self, ct):
        # documents a known behaviour (see AI_REVIEW.md, suggestion rejected):
        # Python round() sends .5 to the nearest even number
        assert ct.to_8bit((0.5, 1.5, 2.5)) == (0, 2, 2)


# ---------------------------------------------------------------------------
# ColorTranslator: zigzag / inverse_zigzag
# ---------------------------------------------------------------------------
class TestZigzag:

    def test_matches_jpeg_standard_order(self, ct):
        block = np.arange(64).reshape(8, 8)
        assert ct.zigzag(block) == JPEG_ZIGZAG

    def test_inverse_restores_block(self, ct):
        block = np.random.default_rng(1).integers(-50, 50, (8, 8))
        assert np.array_equal(ct.inverse_zigzag(ct.zigzag(block)), block)

    def test_inverse_of_standard_order(self, ct):
        assert np.array_equal(ct.inverse_zigzag(JPEG_ZIGZAG), np.arange(64).reshape(8, 8))

    def test_accepts_list_of_lists(self, ct):
        block = np.arange(64).reshape(8, 8).tolist()
        assert ct.zigzag(block) == JPEG_ZIGZAG

    def test_returns_python_ints(self, ct):
        out = ct.zigzag(np.arange(64).reshape(8, 8))
        assert all(type(v) is int for v in out)

    def test_does_not_truncate_floats(self, ct):
        # bug found in review: int() turned 2.7 into 2
        out = ct.zigzag(np.full((8, 8), 2.7))
        assert out == [2.7] * 64

    @pytest.mark.parametrize("shape", [(4, 4), (16, 16), (8, 7)])
    def test_rejects_wrong_shape(self, ct, shape):
        with pytest.raises(ValueError):
            ct.zigzag(np.zeros(shape))

    @pytest.mark.parametrize("n", [0, 10, 63, 65])
    def test_inverse_rejects_wrong_length(self, ct, n):
        with pytest.raises(ValueError):
            ct.inverse_zigzag(list(range(n)))


# ---------------------------------------------------------------------------
# ColorTranslator: rle_encode / rle_decode
# ---------------------------------------------------------------------------
class TestRLE:

    def test_encode_basic(self, ct):
        assert ct.rle_encode([5, 5, 5, 0, 0, 7]) == [(5, 3), (0, 2), (7, 1)]

    def test_encode_empty(self, ct):
        assert ct.rle_encode([]) == []

    def test_encode_single_value(self, ct):
        assert ct.rle_encode([9]) == [(9, 1)]

    def test_encode_all_zero_block_is_one_pair(self, ct):
        assert ct.rle_encode([0] * 64) == [(0, 64)]

    def test_decode_basic(self, ct):
        assert ct.rle_decode([(5, 3), (0, 2), (7, 1)]) == [5, 5, 5, 0, 0, 7]

    def test_decode_empty(self, ct):
        assert ct.rle_decode([]) == []

    def test_round_trip_on_zigzag_of_quantized_block(self, ct):
        d = fs.DCT(50)
        block = np.random.default_rng(2).integers(0, 256, (8, 8))
        zz = ct.zigzag(d.quantize(d.encode(block)))
        assert ct.rle_decode(ct.rle_encode(zz)) == zz

    def test_round_trip_numpy_input(self, ct):
        values = np.array([3, 3, -1, -1, -1, 0])
        assert ct.rle_decode(ct.rle_encode(values)) == values.tolist()


# ---------------------------------------------------------------------------
# ColorTranslator: resize_image (needs ffmpeg)
# ---------------------------------------------------------------------------
@needs_ffmpeg
class TestResize:

    @pytest.mark.parametrize("factor, size", [(2, (40, 32)), (4, (20, 16)), (8, (10, 8))])
    def test_output_size(self, ct, png, tmp_path, factor, size):
        out = ct.resize_image(png, factor, str(tmp_path / f"r{factor}.png"))
        assert Image.open(out).size == size

    @pytest.mark.parametrize("alg", ["neighbor", "bilinear", "bicubic", "area", "lanczos"])
    def test_algorithms(self, ct, png, tmp_path, alg):
        out = ct.resize_image(png, 4, str(tmp_path / f"{alg}.png"), alg)
        assert os.path.exists(out)
        assert Image.open(out).size == (20, 16)

    def test_returns_output_path(self, ct, png, tmp_path):
        target = str(tmp_path / "x.png")
        assert ct.resize_image(png, 2, target) == target

    def test_missing_input_raises(self, ct, tmp_path):
        with pytest.raises(subprocess.CalledProcessError):
            ct.resize_image(str(tmp_path / "nope.png"), 2, str(tmp_path / "o.png"))


# ---------------------------------------------------------------------------
# DCT
# ---------------------------------------------------------------------------
class TestDCT:

    def test_default_quality_is_50_and_table_is_standard(self):
        d = fs.DCT()
        assert d.quality == 50
        assert np.array_equal(d.table, fs.DCT.LUMA_TABLE)

    def test_quality_100_table_is_all_ones(self):
        assert np.all(fs.DCT(100).table == 1)

    def test_quality_1_scales_by_50(self):
        # scale = 5000 -> 16 * 50 = 800
        assert fs.DCT(1).table[0, 0] == 800

    @pytest.mark.parametrize("q, clamped", [(0, 1), (-10, 1), (150, 100)])
    def test_quality_is_clamped(self, q, clamped):
        assert np.array_equal(fs.DCT(q).table, fs.DCT(clamped).table)

    def test_table_never_below_one(self):
        for q in range(1, 101):
            assert fs.DCT(q).table.min() >= 1

    def test_higher_quality_never_gives_bigger_steps(self):
        tables = [fs.DCT(q).table for q in range(1, 101)]
        for a, b in zip(tables, tables[1:]):
            assert np.all(b <= a)

    def test_quant_table_shape(self):
        assert fs.DCT(75).quant_table(75).shape == (8, 8)

    def test_encode_flat_128_is_all_zero(self):
        coefs = fs.DCT().encode(np.full((8, 8), 128, dtype=np.uint8))
        assert np.allclose(coefs, 0)

    def test_encode_flat_block_only_has_dc(self):
        # orthonormal 2D DCT: DC = 8 * mean of the centred block
        coefs = fs.DCT().encode(np.full((8, 8), 200, dtype=np.uint8))
        assert coefs[0, 0] == pytest.approx(8 * (200 - 128))
        coefs[0, 0] = 0
        assert np.allclose(coefs, 0)

    def test_encode_does_not_overflow_uint8(self):
        # uint8 - 128 would wrap around if the cast to float was missing
        coefs = fs.DCT().encode(np.zeros((8, 8), dtype=np.uint8))
        assert coefs[0, 0] == pytest.approx(-1024)

    def test_encode_preserves_energy(self):
        block = np.random.default_rng(3).integers(0, 256, (8, 8))
        coefs = fs.DCT().encode(block)
        assert np.sum(coefs ** 2) == pytest.approx(np.sum((block - 128.0) ** 2))

    def test_decode_inverts_encode(self):
        d = fs.DCT()
        block = np.random.default_rng(4).integers(0, 256, (8, 8))
        assert np.allclose(d.decode(d.encode(block)), block)

    def test_quantize_returns_ints(self):
        d = fs.DCT()
        q = d.quantize(d.encode(np.random.default_rng(5).integers(0, 256, (8, 8))))
        assert np.issubdtype(q.dtype, np.integer)

    def test_quantize_divides_by_table(self):
        d = fs.DCT(50)
        coefs = d.table * 3.2
        assert np.all(d.quantize(coefs) == 3)

    def test_dequantize_multiplies_by_table(self):
        d = fs.DCT(50)
        q = np.ones((8, 8), dtype=int)
        assert np.array_equal(d.dequantize(q), d.table)

    def test_quantization_error_bounded_by_half_step(self):
        d = fs.DCT(30)
        coefs = d.encode(np.random.default_rng(6).integers(0, 256, (8, 8)))
        err = np.abs(d.dequantize(d.quantize(coefs)) - coefs)
        assert np.all(err <= d.table / 2 + 1e-9)

    def test_lower_quality_more_zeros(self):
        block = np.random.default_rng(7).integers(0, 256, (8, 8))
        zeros = [np.sum(fs.DCT(q).quantize(fs.DCT(q).encode(block)) == 0) for q in (90, 50, 10)]
        assert zeros[0] <= zeros[1] <= zeros[2]


# ---------------------------------------------------------------------------
# DWT
# ---------------------------------------------------------------------------
class TestDWT:

    def test_default_wavelet_is_haar(self):
        assert fs.DWT().wavelet == "haar"

    def test_encode_gives_four_half_size_subbands(self):
        bands = fs.DWT().encode(np.zeros((32, 48)))
        assert len(bands) == 4
        for b in bands:
            assert b.shape == (16, 24)

    def test_haar_constant_image(self):
        # orthonormal Haar: LL = (a+b+c+d)/2 = 2c, details = 0
        LL, LH, HL, HH = fs.DWT().encode(np.full((16, 16), 50))
        assert np.allclose(LL, 100)
        for b in (LH, HL, HH):
            assert np.allclose(b, 0)

    def test_vertical_edge_only_in_one_detail_band(self):
        img = np.zeros((16, 16))
        img[:, 7:] = 255  # edge falls inside a 2x2 Haar block (cols 6-7)
        _, LH, HL, HH = fs.DWT().encode(img)
        assert np.allclose(LH, 0)
        assert not np.allclose(HL, 0)
        assert np.allclose(HH, 0)

    @pytest.mark.parametrize("wavelet", ["haar", "db2", "bior2.2"])
    def test_decode_inverts_encode(self, natural_image, wavelet):
        dwt = fs.DWT(wavelet)
        rec = dwt.decode(*dwt.encode(natural_image))
        h, w = natural_image.shape
        assert np.allclose(rec[:h, :w], natural_image)

    def test_odd_size_reconstruction_is_one_pixel_bigger(self):
        # documented pywt behaviour: the caller must crop (see AI_REVIEW.md)
        dwt = fs.DWT()
        rec = dwt.decode(*dwt.encode(np.ones((7, 9))))
        assert rec.shape == (8, 10)
        assert np.allclose(rec[:7, :9], 1)

    def test_subbands_image_layout_and_type(self, natural_image):
        dwt = fs.DWT()
        LL, LH, HL, HH = dwt.encode(natural_image)
        out = dwt.subbands_image(LL, LH, HL, HH)
        assert out.dtype == np.uint8
        assert out.shape == (2 * LL.shape[0], 2 * LL.shape[1])
        # LL is min-max normalised -> uses the full range
        top_left = out[:LL.shape[0], :LL.shape[1]]
        assert top_left.min() == 0 and top_left.max() == 255

    def test_subbands_image_constant_image_no_nan(self):
        # bug found in review: flat LL divided by zero
        dwt = fs.DWT()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            out = dwt.subbands_image(*dwt.encode(np.full((8, 8), 77)))
        assert np.all(out == 0)


# ---------------------------------------------------------------------------
# helper functions: psnr, run_ffmpeg, compare
# ---------------------------------------------------------------------------
class TestHelpers:

    def test_psnr_identical_is_inf(self):
        a = np.full((4, 4), 10, dtype=np.uint8)
        assert fs.psnr(a, a) == float("inf")

    def test_psnr_known_value(self):
        a = np.zeros((4, 4), dtype=np.uint8)
        b = np.full((4, 4), 255, dtype=np.uint8)
        assert fs.psnr(a, b) == pytest.approx(0.0)
        # MSE = 1 -> 20*log10(255)
        assert fs.psnr(a, a + 1) == pytest.approx(48.1308, abs=1e-3)

    def test_psnr_no_uint8_wraparound(self):
        a = np.array([[0]], dtype=np.uint8)
        b = np.array([[10]], dtype=np.uint8)
        assert fs.psnr(a, b) == fs.psnr(b, a)

    @needs_ffmpeg
    def test_run_ffmpeg_creates_file(self, png, tmp_path):
        out = tmp_path / "copy.bmp"
        fs.run_ffmpeg(["-i", png, str(out)])
        assert out.exists()

    @needs_ffmpeg
    def test_run_ffmpeg_raises_on_error(self, tmp_path):
        with pytest.raises(subprocess.CalledProcessError):
            fs.run_ffmpeg(["-i", str(tmp_path / "missing.png"), str(tmp_path / "o.png")])

    @needs_ffmpeg
    def test_compare_identical_images(self, png):
        p, s = fs.compare(png, png)
        assert p == float("inf")
        assert s == pytest.approx(1.0)

    @needs_ffmpeg
    def test_compare_agrees_with_numpy_psnr(self, png, tmp_path, natural_image):
        noisy = np.clip(natural_image.astype(int) + 5, 0, 255).astype(np.uint8)
        path = tmp_path / "noisy.png"
        Image.fromarray(noisy).save(path)
        p, s = fs.compare(str(path), png, gray=True)
        assert p == pytest.approx(fs.psnr(noisy, natural_image), abs=0.05)
        assert 0 < s < 1

    @needs_ffmpeg
    def test_compare_missing_file_raises(self, png, tmp_path):
        with pytest.raises(RuntimeError):
            fs.compare(str(tmp_path / "missing.png"), png)


# ---------------------------------------------------------------------------
# mini_jpeg (integration of DCT + quantization + zigzag + RLE)
# ---------------------------------------------------------------------------
class TestMiniJpeg:

    @pytest.mark.parametrize("shape", [(64, 80), (17, 23), (8, 8), (1, 1)])
    def test_output_shape_and_type(self, shape):
        img = np.random.default_rng(8).integers(0, 256, shape).astype(np.uint8)
        rec, pairs = fs.mini_jpeg(img, 50)
        assert rec.shape == shape
        assert rec.dtype == np.uint8
        assert pairs >= 1

    def test_flat_image_one_pair_per_block(self):
        img = np.full((16, 24), 128, dtype=np.uint8)
        rec, pairs = fs.mini_jpeg(img, 50)
        assert pairs == 6  # 2x3 blocks, each one (0, 64)
        assert np.array_equal(rec, img)

    def test_quality_100_is_near_lossless(self, natural_image):
        rec, _ = fs.mini_jpeg(natural_image, 100)
        assert fs.psnr(natural_image, rec) > 45

    def test_higher_quality_better_psnr_and_more_pairs(self, natural_image):
        results = [fs.mini_jpeg(natural_image, q) for q in (90, 50, 10)]
        psnrs = [fs.psnr(natural_image, r) for r, _ in results]
        pairs = [p for _, p in results]
        assert psnrs[0] > psnrs[1] > psnrs[2]
        assert pairs[0] > pairs[1] > pairs[2]

    def test_pairs_never_exceed_64_per_block(self, natural_image):
        _, pairs = fs.mini_jpeg(natural_image, 100)
        assert pairs <= 64 * (64 // 8) * (80 // 8)


# ---------------------------------------------------------------------------
# exercise 5 output (pure python, no files needed)
# ---------------------------------------------------------------------------
def test_exercise5_prints_true(capsys):
    exercises.exercise5()
    assert "inverse is the same block: True" in capsys.readouterr().out
