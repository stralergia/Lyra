import subprocess
import threading
import time

# --- AudioSpectrumCapture (PipeWire/PulseAudio low-CPU FFT) ---
class AudioSpectrumCapture:
    SAMPLE_RATE = 16000
    N = 512
    BANDS = 32

    def __init__(self, on_update):
        self._on_update = on_update
        self._lock = threading.Lock()
        self._stop_evt = threading.Event()
        self._proc = None
        self._thread = None
        self._running = False

        import math
        self._math = math
        try:
            import numpy as np
            self._np = np
            self._window = np.hanning(self.N).astype(np.float32)
        except Exception:
            self._np = None
            self._window = [0.5 * (1.0 - math.cos(2.0 * math.pi * i / (self.N - 1))) for i in range(self.N)]
            # Precompute bit-reversal & twiddle factors for pure-Python radix-2 FFT fallback
            bits = int(math.log2(self.N))
            self._bitrev = [int(f"{i:0{bits}b}"[::-1], 2) for i in range(self.N)]

        # Precompute 32 logarithmic frequency bands (31 Hz .. 7800 Hz)
        max_bin = self.N // 2 - 1
        edges = []
        f_min, f_max = 1.0, float(max_bin)
        for i in range(self.BANDS + 1):
            e = int(round(f_min * ((f_max / f_min) ** (i / self.BANDS))))
            edges.append(max(1, min(max_bin, e)))
        self._band_ranges = []
        self._band_tilt = []
        for i in range(self.BANDS):
            lo = edges[i]
            hi = max(lo + 1, edges[i + 1])
            self._band_ranges.append((lo, min(max_bin + 1, hi)))
            self._band_tilt.append(1.0 + 0.85 * (i / max(1, self.BANDS - 1)))

    def _fft_mags_py(self, samples):
        import cmath
        n = self.N
        a = [complex(samples[self._bitrev[i]], 0.0) for i in range(n)]
        length = 2
        while length <= n:
            ang = -2.0 * self._math.pi / length
            wlen = complex(self._math.cos(ang), self._math.sin(ang))
            half = length // 2
            for i in range(0, n, length):
                w = 1.0 + 0.0j
                for j in range(half):
                    u = a[i + j]
                    v = a[i + j + half] * w
                    a[i + j] = u + v
                    a[i + j + half] = u - v
                    w *= wlen
            length <<= 1
        return [abs(a[k]) for k in range(n // 2 + 1)]

    def compute_bands(self, raw_pcm: bytes, smooth_state: list, peak_box: list, avg_state: list = None) -> list:
        if self._np is not None:
            np = self._np
            arr = np.frombuffer(raw_pcm, dtype=np.int16).astype(np.float32) * (1.0 / 32768.0)
            mags = np.abs(np.fft.rfft(arr * self._window))
        else:
            import struct
            vals = struct.unpack(f"<{self.N}h", raw_pcm)
            win = self._window
            mags = self._fft_mags_py([(vals[i] / 32768.0) * win[i] for i in range(self.N)])

        if avg_state is None:
            avg_state = [0.0] * self.BANDS

        raw_bands = []
        frame_max = 0.0
        for i, (lo, hi) in enumerate(self._band_ranges):
            if self._np is not None:
                v = float(mags[lo:hi].max()) if hi > lo else float(mags[lo])
            else:
                v = max(mags[lo:hi]) if hi > lo else mags[lo]
            # Log compression + perceptual treble tilt
            v = self._math.log1p(v * 3.5) * self._band_tilt[i]
            raw_bands.append(v)
            if v > frame_max:
                frame_max = v

        # Fast-adapting AGC with low floor so beats pop even at 15-25% volume
        peak = max(frame_max, peak_box[0] * 0.94, 0.025)
        peak_box[0] = peak
        inv_peak = 1.0 / peak

        out = []
        for i, v in enumerate(raw_bands):
            norm = min(1.0, max(0.0, v * inv_peak))
            # Running baseline per band to accentuate sudden beat/vocal jumps
            avg = avg_state[i] * 0.82 + norm * 0.18
            avg_state[i] = avg
            spike = max(0.0, norm - avg) * 1.45
            shaped = min(1.0, (norm ** 1.35) + spike)
            prev = smooth_state[i]
            alpha = 0.85 if shaped > prev else 0.30
            val = prev + alpha * (shaped - prev)
            smooth_state[i] = val
            out.append(round(val, 3))
        return out

    def start(self):
        with self._lock:
            if self._running:
                return
            import shutil
            parec = shutil.which("parec")
            if not parec:
                return
            self._stop_evt.clear()
            self._running = True
            self._thread = threading.Thread(target=self._run, args=(parec,), daemon=True, name="lyra-spectrum")
            self._thread.start()

    def stop(self):
        with self._lock:
            if not self._running and self._proc is None:
                return
            self._running = False
            self._stop_evt.set()
            proc = self._proc
            self._proc = None
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=0.4)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        try:
            self._on_update([0.0] * self.BANDS, False)
        except Exception:
            pass

    def _run(self, parec_bin: str):
        frame_bytes = self.N * 2  # s16le mono
        smooth = [0.0] * self.BANDS
        avg_state = [0.0] * self.BANDS
        peak_box = [0.15]
        proc = None
        try:
            proc = subprocess.Popen(
                [
                    parec_bin,
                    "--format=s16le",
                    f"--rate={self.SAMPLE_RATE}",
                    "--channels=1",
                    "--device=@DEFAULT_MONITOR@",
                    "--latency-msec=40",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            with self._lock:
                if not self._running or self._stop_evt.is_set():
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                    return
                self._proc = proc

            last_emit = 0.0
            stdout = proc.stdout
            while not self._stop_evt.is_set():
                buf = bytearray()
                while len(buf) < frame_bytes:
                    chunk = stdout.read(frame_bytes - len(buf))
                    if not chunk:
                        break
                    buf.extend(chunk)
                if len(buf) < frame_bytes or self._stop_evt.is_set():
                    break
                now = time.monotonic()
                if now - last_emit < 0.036:  # cap ~27 FPS
                    continue
                last_emit = now
                bands = self.compute_bands(bytes(buf), smooth, peak_box, avg_state)
                if not self._stop_evt.is_set():
                    self._on_update(bands, True)
        except Exception:
            pass
        finally:
            with self._lock:
                if self._proc is proc:
                    self._proc = None
                self._running = False
            if proc is not None:
                try:
                    proc.terminate()
                    proc.wait(timeout=0.3)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            try:
                self._on_update([0.0] * self.BANDS, False)
            except Exception:
                pass
# --- End AudioSpectrumCapture ---
