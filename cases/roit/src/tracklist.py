"""Write tracklist.txt from work/render_log.json (sections + transition events) and the final wav's stats."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import soundfile as sf
import config, mix

VERSION = sys.argv[1] if len(sys.argv) > 1 else "v3"
log = json.load(open(os.path.join(config.WORK_DIR, "render_log.json")))
y, sr = sf.read(os.path.join(config.OUT_DIR, "roit_mix.wav"), dtype="float32"); y = y.T
mm = lambda t: "%d:%02d" % (int(t) // 60, int(t) % 60)
rows = [(t, 0, "■ " + s) for t, s in log["sections"]] + [(t, 1, "   ▶ " + e) for t, e in log["events"]]
rows.sort(key=lambda r: (round(r[0], 1), r[1]))
out = [f"ROIT MIX {VERSION} —— 英雄联盟 × 无畏契约",
       f"时长 {mm(y.shape[1] / sr)} · {mix.lufs_integrated(y):.1f} LUFS · 真峰值 {mix.true_peak_db(y):.1f} dBTP · 13 首", ""]
out += ["%5s  %s" % (mm(t), txt) for t, _, txt in rows]
open(os.path.join(config.OUT_DIR, "tracklist.txt"), "w").write("\n".join(out) + "\n")
print("\n".join(out))
