"""Waktu per kata dari subtitle otomatis YouTube -> json untuk render.
python vtt_to_words.py sub.vtt keluar.json <awal> <akhir>   (detik; waktu hasil dihitung dari <awal>)"""
import json, re, sys
from pathlib import Path

src, out, start, end = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
sec = lambda x: sum(float(a) * b for a, b in zip(x.split(":"), (3600, 60, 1)))
words, cue = [], 0
for line in Path(src).read_text(encoding="utf-8").splitlines():
    if m := re.match(r"(\d+:\d\d:\d\d\.\d+) --> ", line):
        cue = sec(m[1])
    elif "<c>" in line:
        if first := re.match(r"([^<]+)<", line):
            words.append((cue, first[1].strip()))
        words += [(sec(t), w.strip()) for t, w in re.findall(r"<([\d:.]+)><c>([^<]*)</c>", line)]
res = []
for i, (t, w) in enumerate(words):
    if start <= t < end and w:
        nxt = words[i + 1][0] if i + 1 < len(words) else t + 0.5
        res.append({"w": w, "s": round(t - start, 3), "e": round(min(max(nxt, t + 0.1), t + 0.6) - start, 3)})
Path(out).write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
print(" ".join(f"{x['s']:.2f}:{x['w']}" for x in res))
