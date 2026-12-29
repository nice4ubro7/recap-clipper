#!/usr/bin/env bash
# Menyiapkan skill di Linux/cloud. Aman dijalankan berulang.
set -euo pipefail
assets="$(cd "$(dirname "$0")/../assets" && pwd)"
uploads="${1:-/home/antigravity/upload}"
root=""; [ "$(id -u)" = 0 ] || root="sudo"

ffmpeg_ok() { command -v ffmpeg >/dev/null && ffmpeg -hide_banner -filters 2>/dev/null | awk '{print $2}' | grep -cxE "ass|rubberband" | grep -qx 2; }
if ! ffmpeg_ok || ! python3 -m pip --version >/dev/null 2>&1; then
  $root apt-get update -qq
  $root apt-get install -y -qq ffmpeg python3-pip curl
fi
ffmpeg_ok || { echo "GAGAL: ffmpeg tanpa libass/rubberband."; exit 1; }

pkgs="faster-whisper edge-tts pillow requests yt-dlp"
python3 -m pip install -q $pkgs 2>/dev/null || python3 -m pip install -q --break-system-packages $pkgs

# Pengganti Impact dan Arial Black yang bebas dipakai (lisensi OFL)
fonts=https://raw.githubusercontent.com/google/fonts/main/ofl
mkdir -p "$assets/fonts"
[ -s "$assets/fonts/title.ttf" ] || curl -fsSL --retry 3 -o "$assets/fonts/title.ttf" $fonts/anton/Anton-Regular.ttf
[ -s "$assets/fonts/subtitle.ttf" ] || curl -fsSL --retry 3 -o "$assets/fonts/subtitle.ttf" $fonts/archivoblack/ArchivoBlack-Regular.ttf

# SFX, backsound, dan meme milik user; file yang sudah ada tidak ditimpa
python3 - "$assets" "$uploads" <<'PY'
import sys, zipfile
from pathlib import Path
assets, uploads = map(Path, sys.argv[1:])
for z in sorted(uploads.glob("assets*.zip")):
    with zipfile.ZipFile(z) as f:
        new = [i for i in f.infolist() if not i.is_dir() and i.filename.split("/")[0] in ("sfx", "bgm", "memes", "fonts")
               and not (assets / i.filename).exists()]
        for i in new:
            f.extract(i, assets)
        print(f"{z.name}: {len(new)} file disalin")
PY
echo "Recap Clipper siap."
