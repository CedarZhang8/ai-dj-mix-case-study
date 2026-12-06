#!/usr/bin/env bash
# ROIT pipeline, end to end.
#   Input : the 13 tracks (.mp3) and their .lrc lyric files in cases/roit/songs (or set MIX_SONGS_DIR).
#   Needs : pip install -r requirements.txt -r requirements-roit.txt
#           The first run downloads Demucs htdemucs_ft (~320 MB) and Whisper small (~461 MB).
#   Output: cases/roit/output/{roit_mix.wav, roit_mix.mp3, tracklist.txt, roit_mix_video.mp4}
#
# The audited beat grids, the tempo scan and the loudness table ship in cases/roit/data and are used by default.
# To re-analyse from scratch, set REANALYSE=1: fresh results go to work/ and take precedence over data/.
# Audit them with  python src/beatview.py <id> [bar0 bar1]  and put corrections (e.g. "downbeat", "bar0")
# in data/grid_override.json, because setlist.py's bar numbers assume the audited grids.
set -euo pipefail
cd "$(dirname "$0")"
OUT="${MIX_OUT_DIR:-output}"

python src/lrc.py                       # timed lyrics from the .lrc files -> work/lyrics.json
python src/stems.py                     # Demucs stems (MPS if available, else CPU) -> work/stems/
python src/words.py                     # Whisper word timings on the vocal stem -> work/words/
if [ "${REANALYSE:-0}" = "1" ]; then
  python src/tempo_scan.py              # wide tempo scan with phase-stability check
  python src/grid.py                    # beat / downbeat / bar grid from the drum stem
fi
python src/render.py                    # setlist.py -> roit_mix.wav/.mp3 + work/render_log.json (~40 s)
python src/qa.py                        # alignment in overlaps, loudness continuity, gaps
python src/seamcheck.py "$OUT/roit_mix.wav"                 # per-band jump check with source baselines
python src/specreview.py "$OUT/roit_mix.wav" "$OUT/specreview"   # whole-set spectral review
python src/tracklist.py v8              # tracklist.txt with every technique's time stamp
python src/roit_viz.py                  # data for the video
python src/roit_video.py smoke          # 203-frame contact sheet covering every effect
python src/roit_video.py full "$OUT/roit_mix_video.mp4"    # poster: set ROIT_POSTER, else a placeholder
python src/make_figures.py              # paper figures (fig_r5 needs ROIT_V3_WAV / ROIT_V3_LOG)
