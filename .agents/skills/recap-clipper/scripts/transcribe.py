"""Transkrip video per kata -> <out>.json (untuk render) dan <out>.txt (untuk dibaca)."""
import argparse, json, subprocess, sys, tempfile
from pathlib import Path

from faster_whisper import WhisperModel

sys.stdout.reconfigure(encoding="utf-8")
p = argparse.ArgumentParser()
p.add_argument("video")
p.add_argument("--out", required=True, help="path tanpa ekstensi, mis. kerja/transkrip")
p.add_argument("--start", type=float, default=0)
p.add_argument("--end", type=float)
p.add_argument("--model", default="small")
p.add_argument("--lang", default="id")
a = p.parse_args()

out = Path(a.out)
out.parent.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    wav = str(Path(tmp) / "a.wav")
    cut = ["-t", str(a.end - a.start)] if a.end else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a.start), *cut, "-i", a.video,
                    "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(wav, language=a.lang, beam_size=1, word_timestamps=True, vad_filter=True)
    words, lines = [], []
    for s in segments:
        lines.append(f"[{s.start + a.start:.2f}-{s.end + a.start:.2f}] {s.text.strip()}")
        print(lines[-1], flush=True)
        words += [{"w": w.word.strip(), "s": round(w.start + a.start, 3), "e": round(w.end + a.start, 3)}
                  for w in s.words]
out.with_suffix(".txt").write_text("\n".join(lines), encoding="utf-8")
out.with_suffix(".json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
