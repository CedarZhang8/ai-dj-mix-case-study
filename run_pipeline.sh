#!/usr/bin/env bash
# End-to-end pipeline. Put your tracks in ./songs (or set MIX_SONGS_DIR).
set -euo pipefail
cd "$(dirname "$0")"
python src/analyze.py
python src/analyze2.py
python src/timeline.py
python src/engine.py
python src/verify.py "${MIX_OUT_DIR:-output}"
python src/diag.py
python src/viz_data.py
python src/render_video.py full "${MIX_OUT_DIR:-output}/comeon_mix_video.mp4"
python src/verify_video.py "${MIX_OUT_DIR:-output}/comeon_mix_video.mp4"
python src/make_figures.py
