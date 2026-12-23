# S1 exercise 6: DCT + quantization
import numpy as np
from scipy.fft import dctn, idctn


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
