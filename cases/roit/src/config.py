"""Paths for the ROIT pipeline. Override with environment variables:
  MIX_SONGS_DIR  folder with the 13 input tracks (.mp3) and their .lrc lyric files (default: <case>/songs)
  MIX_WORK_DIR   intermediate files: stems, lyrics, word timings, grids, render cache (default: <case>/work)
  MIX_OUT_DIR    final outputs: roit_mix.wav/.mp3, tracklist, video (default: <case>/output)
Audited analysis results that ship with the repository live in <case>/data and are used when work/ has none."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SONGS_DIR = os.environ.get("MIX_SONGS_DIR", os.path.join(ROOT, "songs"))
WORK_DIR = os.environ.get("MIX_WORK_DIR", os.path.join(ROOT, "work"))
OUT_DIR = os.environ.get("MIX_OUT_DIR", os.path.join(ROOT, "output"))
DATA_DIR = os.path.join(ROOT, "data")
CACHE = os.path.join(WORK_DIR, "cache")
MIX_NAME = "roit_mix"


def data_or_work(*parts):
    """work/<parts> if it exists (fresh analysis), else the shipped data/<parts>."""
    w = os.path.join(WORK_DIR, *parts)
    return w if os.path.exists(w) else os.path.join(DATA_DIR, *parts)


for _d in (WORK_DIR, OUT_DIR, CACHE):
    os.makedirs(_d, exist_ok=True)
