"""Parse the .lrc files next to each song: timed lines, credits removed, repeated lines (hooks) found."""
import os, re, sys, json, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config

TAG = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")
CREDIT = re.compile(r"^(作词|作曲|编曲|制作|混音|母版|演唱|艺人|制作人|纯音乐)")


def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", s.lower().replace("’", "'")).strip()


def parse(path):
    lines = []
    for raw in open(path, encoding="utf-8", errors="replace"):
        raw = raw.strip()
        if raw.startswith("{"):
            continue
        tags = TAG.findall(raw)
        text = TAG.sub("", raw).strip()
        for m, s in tags:
            lines.append((int(m) * 60 + float(s), text))
    lines.sort()
    out = []
    for i, (t, text) in enumerate(lines):
        if not text or CREDIT.match(text) or "：" in text[:6]:
            continue
        nxt = lines[i + 1][0] if i + 1 < len(lines) else t + 4
        out.append(dict(t=round(t, 3), end=round(min(nxt, t + 8), 3), text=text))
    cnt = collections.Counter(norm(l["text"]) for l in out)
    for l in out:
        l["repeats"] = cnt[norm(l["text"])]
    return out


if __name__ == "__main__":
    res = {}
    for f in sorted(glob.glob(os.path.join(config.SONGS_DIR, "*.lrc"))):
        name = os.path.splitext(os.path.basename(f))[0]
        L = parse(f)
        res[name] = L
        hooks = sorted({(l["repeats"], l["text"]) for l in L if l["repeats"] >= 2}, reverse=True)[:4]
        first = L[0]["t"] if L else None
        print(f"{name[:40]:40s} lines={len(L):3d} first_vocal={first} hooks={[(n, t[:38]) for n, t in hooks]}")
    json.dump(res, open(os.path.join(config.WORK_DIR, "lyrics.json"), "w"), ensure_ascii=False, indent=1)
