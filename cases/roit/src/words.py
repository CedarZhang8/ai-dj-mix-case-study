"""Whisper (small) word timestamps on the Demucs vocal stem, prompted with the LRC lyrics. Writes work/words/<id>.json"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, soundfile as sf, librosa, torch
import config, ids
from multiprocessing import Pool

OUT = os.path.join(config.WORK_DIR, "words")


def run(tid):
    torch.set_num_threads(3)
    import whisper
    dst = os.path.join(OUT, tid + ".json")
    if os.path.exists(dst):
        return tid, "skip"
    lyr = json.load(open(os.path.join(config.WORK_DIR, "lyrics.json"))).get(ids.name_of(tid), [])
    if not lyr:
        json.dump(dict(id=tid, words=[]), open(dst, "w")); return tid, "no lyrics"
    y, sr = sf.read(os.path.join(ids.STEMS, tid, "vocals.wav"), dtype="float32", always_2d=True)
    y = librosa.resample(y.mean(1), orig_sr=sr, target_sr=16000, res_type="soxr_hq")
    m = whisper.load_model("small", device="cpu")
    prompt = " ".join(dict.fromkeys(l["text"] for l in lyr))[:600]
    r = m.transcribe(y, language="en", word_timestamps=True, initial_prompt=prompt, fp16=False,
                     condition_on_previous_text=False, no_speech_threshold=0.5)
    words = [dict(w=w["word"].strip(), t0=round(w["start"], 3), t1=round(w["end"], 3), p=round(w.get("probability", 0), 3))
             for s in r["segments"] for w in s.get("words", [])]
    json.dump(dict(id=tid, words=words, text=r["text"]), open(dst, "w"), ensure_ascii=False)
    return tid, f"{len(words)} words"


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    tids = sys.argv[1:] or list(ids.files())
    with Pool(3) as p:
        for tid, msg in p.imap_unordered(run, tids):
            print(tid, msg, flush=True)
    print("WORDS DONE")
