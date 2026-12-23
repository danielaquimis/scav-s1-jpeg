# S1 exercise 9: DWT
import numpy as np
import pywt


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
