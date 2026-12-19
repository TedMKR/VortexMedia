"""Nine octave bands for decoded stereo PCM. The flat path stays in Qt."""
import ctypes
import math
from pathlib import Path
import sys

BANDS = (62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)
FLAT = (0,) * len(BANDS)


class Filter:
    def __init__(self):
        suffix = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
        root = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
        self.process = ctypes.CDLL(str(root / ("vortexeq" + suffix))).filter_stereo
        self.process.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
        self.process.restype = None
        self.coeff = (ctypes.c_double * 45)()
        self.reset()

    def reset(self):
        self.state = (ctypes.c_double * 37)()
        self.state[36] = 1

    def configure(self, gains, rate):
        for i, (hz, db) in enumerate(zip(BANDS, gains, strict=True)):
            if not db or hz >= rate / 2:
                self.coeff[i*5:i*5+5] = (0,) * 5
                self.state[i*4:i*4+4] = (0,) * 4
                continue
            # RBJ peaking EQ, Q = sqrt(2) for octave-spaced centers.
            omega = 2 * math.pi * hz / rate
            alpha = math.sin(omega) / (2 * math.sqrt(2))
            a = 10 ** (db / 40)
            middle = -2 * math.cos(omega)
            a0 = 1 + alpha / a
            terms = (1 + alpha*a, middle, 1 - alpha*a, middle, 1 - alpha/a)
            self.coeff[i*5:i*5+5] = [v / a0 for v in terms]

    def apply(self, samples):
        pcm = bytearray(samples)
        self.process(ctypes.addressof(ctypes.c_char.from_buffer(pcm)), len(pcm) // 8,
                     self.coeff, self.state)
        return pcm
