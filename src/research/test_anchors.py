import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import config
import json, glob, os, sys, numpy as np, librosa
from pedalboard.io import AudioFile
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anchors import find_anchors, phase_from_anchors, SR
def run(f):
    d = json.load(open(f))
    with AudioFile(os.path.join(config.SONGS_DIR, d['file'])) as a:
        sr0=a.samplerate; y=a.read(a.frames).mean(0)
    y = librosa.resample(y, orig_sr=sr0, target_sr=SR, res_type='soxr_hq')
    an = find_anchors(y, d['bpm'])
    P = 60/d['bpm']
    ph, db, cons = phase_from_anchors(an, d['bpm'], d['first_beat'])
    old = d['first_beat'] % P
    diff = ((ph-old+P/2)%P-P/2)*1000
    rel = [ (round(t,2), round(j), round(((t-ph+P/2)%P-P/2)*1000)) for t,j in an]
    return f"{d['name'][:34]:34s} {d['bpm']:6.2f} cons={cons:.2f} ph={ph:.3f} kickgrid_diff={diff:+5.0f}ms db={db} anchors(t,dB,dev_ms)={rel}"
if __name__ == '__main__':
    files = sorted(f for f in glob.glob(os.path.join(config.ANALYSIS1, '*.json')) if 'Yearmix' not in f and '.phase.' not in f)
    with Pool(8) as p:
        for line in p.imap(run, files): print(line, flush=True)
