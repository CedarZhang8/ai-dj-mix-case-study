"""Short ids for the 13 ROIT tracks."""
import os, glob, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config

KEYS = [("2026 World", "worlds2026"), ("Burn It All", "burn"), ("Die For You", "dieforyou"), ("Fire Again", "fireagain"),
        ("GODS", "gods"), ("If The Sun", "ifthesun"), ("Know My Name", "knowmyname"), ("Last Shot", "lastshot"),
        ("Legends Never", "legends"), ("RISE", "rise"), ("Ticking Away", "ticking"), ("Warriors", "warriors"),
        ("Way Too Long", "waytoolong")]


def files():
    out = {}
    for f in sorted(glob.glob(os.path.join(config.SONGS_DIR, "*.mp3"))):
        b = os.path.basename(f)
        for k, i in KEYS:
            if b.startswith(k):
                out[i] = f
    return out


def name_of(i):
    return os.path.splitext(os.path.basename(files()[i]))[0]


STEMS = os.path.join(config.WORK_DIR, "stems")
