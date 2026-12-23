# S1 exercise 8: the mini-JPEG, and the PSNR to measure it
import numpy as np

from services.s1.color import ColorTranslator
from services.s1.dct import DCT


def psnr(a, b):
    mse = np.mean((a.astype(float) - b.astype(float)) ** 2)
    if mse == 0:
        return float("inf")
    return 10 * np.log10(255 ** 2 / mse)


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
