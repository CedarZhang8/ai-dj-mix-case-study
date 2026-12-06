"""Demucs htdemucs_ft stem separation (drums/bass/other/vocals) for every track; skips finished ones."""
import os, sys, time
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, soundfile as sf, torch
import ids
from demucs.api import Separator

dev = sys.argv[1] if len(sys.argv) > 1 else ("mps" if torch.backends.mps.is_available() else "cpu")
only = sys.argv[2:]
sep = Separator(model="htdemucs_ft", device=dev, shifts=1, overlap=0.25, progress=False)
for tid, path in ids.files().items():
    if only and tid not in only:
        continue
    od = os.path.join(ids.STEMS, tid)
    if all(os.path.exists(os.path.join(od, s + ".wav")) for s in ("drums", "bass", "other", "vocals")):
        print(tid, "skip", flush=True); continue
    os.makedirs(od, exist_ok=True)
    t0 = time.time()
    _, res = sep.separate_audio_file(path)
    for s, w in res.items():
        sf.write(os.path.join(od, s + ".wav"), w.cpu().numpy().T.astype(np.float32), sep.samplerate, subtype="PCM_24")
    print(tid, f"{time.time() - t0:.1f}s sr={sep.samplerate}", flush=True)
print("STEMS DONE", flush=True)
