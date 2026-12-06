"""Paths for the whole pipeline. Override with environment variables:
  MIX_SONGS_DIR  folder with the input tracks (default: <repo>/songs)
  MIX_WORK_DIR   intermediate files: pass-1 analysis, caches, timeline, video data (default: <repo>/work)
  MIX_OUT_DIR    final outputs: comeon_mix.wav/.mp3, tracklist, video (default: <repo>/output)
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SONGS_DIR = os.environ.get("MIX_SONGS_DIR", os.path.join(ROOT, "songs"))
WORK_DIR = os.environ.get("MIX_WORK_DIR", os.path.join(ROOT, "work"))
OUT_DIR = os.environ.get("MIX_OUT_DIR", os.path.join(ROOT, "output"))
DATA_DIR = os.path.join(ROOT, "data")

ANALYSIS1 = os.path.join(WORK_DIR, "analysis")             # pass 1: tempo / first grid / bar maps
ANALYSIS2 = os.environ.get("MIX_ANALYSIS_DIR", os.path.join(DATA_DIR, "analysis"))  # pass 2: consensus grid (shipped)
DB_OVERRIDE = os.path.join(DATA_DIR, "db_override.json")   # manual downbeat decisions (see the paper, §3.2)
CACHE = os.path.join(WORK_DIR, "cache")
VIZ = os.path.join(WORK_DIR, "viz")
TIMELINE = os.path.join(WORK_DIR, "timeline.json")
RENDER_META = os.path.join(WORK_DIR, "render_meta.json")
MIX_NAME = "comeon_mix"
MIX_WAV = os.path.join(OUT_DIR, MIX_NAME + ".wav")

for _d in (WORK_DIR, OUT_DIR, CACHE, ANALYSIS1):
    os.makedirs(_d, exist_ok=True)
