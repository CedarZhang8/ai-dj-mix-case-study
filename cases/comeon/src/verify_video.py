"""Check the final MP4: streams/duration, audio offset vs the mix (should be INTRO = 3.000 s), key frames."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import config
import sys, subprocess, json, os
import numpy as np
import soundfile as sf
import imageio_ffmpeg
from scipy import signal

FF = imageio_ffmpeg.get_ffmpeg_exe()
vid = sys.argv[1]
MIX = config.MIX_WAV
HERE = os.path.dirname(os.path.abspath(__file__))

info = subprocess.run([FF, "-hide_banner", "-i", vid], capture_output=True, text=True).stderr
for line in info.splitlines():
    if "Duration" in line or "Stream" in line:
        print(line.strip())

# audio offset check at three points across the set
mix, sr = sf.read(MIX, dtype="float32", always_2d=True)
mixm = mix.mean(axis=1)
for t_mix in (60.0, 1323.0, 2600.0):
    t_vid = t_mix + 3.0
    tmp = os.path.join(config.WORK_DIR, "chk.wav")
    subprocess.run([FF, "-y", "-loglevel", "error", "-ss", f"{t_vid - 2:.3f}", "-t", "4", "-i", vid, "-vn", "-ac", "1",
                    "-ar", str(sr), tmp], check=True)
    a, _ = sf.read(tmp, dtype="float32")
    ref = mixm[int((t_mix - 2) * sr):int((t_mix + 2) * sr)]
    n = min(len(a), len(ref))
    cc = signal.correlate(a[:n], ref[:n], mode="full", method="fft")
    lag = (np.argmax(cc) - (n - 1)) / sr
    print(f"audio @ mix {t_mix:7.1f}s: residual offset {lag*1000:+.1f} ms (0 = exactly 3.000 s delay)")

# key frames
for tv, name in ((1.5, "intro"), (1326.55, "manila_drop"), (2542.5, "finale"), (2674.5, "outro")):
    out = os.path.join(config.WORK_DIR, f"final_{name}.png")
    subprocess.run([FF, "-y", "-loglevel", "error", "-ss", f"{tv:.3f}", "-i", vid, "-frames:v", "1", "-vf", "scale=960:-1", out], check=True)
    print("frame", name, out)
