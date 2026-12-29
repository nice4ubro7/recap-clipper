# Recap Clipper

Skill Antigravity untuk mengubah video panjang (livestream, podcast, vlog) menjadi klip recap bernarasi 20-35 detik,
1080x1920, untuk Shorts, TikTok, dan Reels.

- Narasi suara AI yang bercerita, dengan dialog asli di momen lucunya
- Subtitle satu kata, cover hook bergerak, zoom di punchline
- Backsound yang mengecil saat kreator bicara
- Efek suara dipilih menurut emosi, dipotong, dan ditempatkan tepat di momennya
- Menolak render bila ucapan kreator terpotong atau tertimpa narasi

## Pasang

Butuh Windows, Python 3.13, [ffmpeg](https://ffmpeg.org) versi lengkap (dengan libass dan rubberband), dan yt-dlp.

```
pip install faster-whisper edge-tts pillow requests yt-dlp
```

Buka folder ini di Antigravity, lalu minta: "bikin klip dari video ini" beserta link atau filenya. Agent menampilkan pilihan momen
dan naskah untuk disetujui sebelum merender.

**Suara AI:** simpan API key Fish Audio di `~/.fish_audio_key`, bukan di folder ini. Tanpa key, pakai `"voice": "id-ID-ArdiNeural"` (gratis).

**Lagu, efek suara, dan meme tidak disertakan** karena hak cipta. Taruh milik Anda di `.agents/skills/recap-clipper/assets/`;
tiap folder punya `BACA.txt`.

## Cek

```
python .agents/skills/recap-clipper/scripts/test_render.py
```

Pakai hanya video yang boleh Anda gunakan, dan cantumkan kredit kreator aslinya.
