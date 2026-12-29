"""Subtitle otomatis YouTube (.vtt, barisnya berulang) -> teks ringkas, satu baris per ~15 detik."""
import re, sys
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])
rows, last, t = [], None, 0
for line in src.read_text(encoding="utf-8").splitlines():
    if m := re.match(r"(\d+):(\d\d):(\d\d)\.\d+ -->", line):
        h, mi, s = map(int, m.groups())
        t = h * 3600 + mi * 60 + s
        continue
    text = re.sub(r"<[^>]+>", "", line).replace("&nbsp;", " ").strip()
    if not text or text == last or not rows and not t and re.match(r"WEBVTT|Kind:|Language:", text):
        continue
    last = text
    if not rows or t // 15 != rows[-1][0] // 15:
        rows.append([t, []])
    rows[-1][1].append(text)
out.write_text("\n".join(f"[{t}] {' '.join(x)}" for t, x in rows), encoding="utf-8")
print(len(rows), "baris")
