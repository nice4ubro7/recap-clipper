---
name: recap-clipper
description: >-
  Mengubah video panjang (podcast, streaming, konten YouTube) menjadi klip recap lucu bernarasi
  20-35 detik 1080x1920 untuk Shorts/TikTok/Reels: cover hook dengan judul 3 baris, narator suara AI
  yang bercerita ("jadi pas Bang X lagi...", "nah tapi kocaknya..."), dialog asli di momen lucu,
  latar blur, subtitle satu kata, dan meme reaksi. Gunakan saat user minta klip recap, klip bernarasi,
  klip gaya motionklip/ezklip, "bikin clipper", atau memotong video jadi klip lucu yang diceritakan ulang.
  Bukan untuk motion graphics/Remotion (pakai clipper-pipeline atau nalarka-youtube-clipper-skill).
---

# Recap Clipper

Klip ini menceritakan ulang satu kejadian: narator membangun konteks, dialog asli memberi punchline.
Bicara dengan user dalam Bahasa Indonesia. `<SKILL>` di bawah adalah folder skill ini.

Butuh: `ffmpeg`, `yt-dlp` (jika input link), `pip install faster-whisper edge-tts pillow requests`.
Suara AI memakai Fish Audio; teks narasi dikirim ke server mereka, jadi jangan masukkan data pribadi ke naskah.
API key ada di `~/.fish_audio_key`. Jangan membaca isinya, menampilkannya, atau menulisnya ke plan/skrip. Jika render bilang
key belum ada atau salah, minta user menyimpannya sendiri di file itu. Cadangan tanpa key: `"voice": "id-ID-ArdiNeural"`.

**Di Linux/cloud**: pakai `python3` bila `python` tidak ada. Bila ada alat atau font yang kurang, jalankan `bash <SKILL>/scripts/setup_cloud.sh`.
Key dibaca dari variabel `FISH_AUDIO_KEY`; jangan menampilkannya. Folder SFX/backsound yang kosong bukan kesalahan: lanjutkan tanpa itu dan beri tahu user.
Bila YouTube menolak unduhan dari server ("confirm you're not a bot"), jangan mencoba mengakalinya. Minta user mengunduh potongannya di komputer sendiri
lalu melampirkannya lewat Google Drive.

## 1. Input

Buat folder kerja `klip/<nama-video>/`. Tanyakan hanya yang belum jelas: video mana dan berapa klip (default 3).
Pakai video yang boleh dipakai user. Jika berupa link, ambil subtitle dulu, bukan videonya:

```
yt-dlp --skip-download --write-subs --write-auto-subs --sub-langs "id.*" --write-info-json -o "klip/<nama>/sub" "<URL>"
python <SKILL>/scripts/vtt_to_txt.py klip/<nama>/sub.id-orig.vtt klip/<nama>/sub.txt
```

Nama file subtitle bisa berbeda (`sub.id.vtt`). Baca seluruh `sub.txt` (angka di kurung = detik), pilih kandidat, lalu unduh
potongannya saja dengan jarak aman beberapa detik di kedua ujung. Ini jauh lebih hemat untuk livestream berjam-jam:

```
yt-dlp -f "bv*[height<=1080]+ba/b" --merge-output-format mp4 --download-sections "*<awal>-<akhir>" -o "klip/<nama>/<momen>.%(ext)s" "<URL>"
```

Waktu di file potongan mulai lagi dari 0. Tanpa subtitle, unduh video penuh (hapus `--download-sections`) lalu transkrip.

## 2. Transkrip

```
python <SKILL>/scripts/transcribe.py <video> --out klip/<nama>/transkrip [--start 600 --end 900]
```

Hasil: `transkrip.txt` untuk dibaca dan `transkrip.json` (waktu per kata) untuk render.
Tanpa GPU, prosesnya kira-kira selama durasi video. Untuk video di atas 15 menit yang punya subtitle YouTube,
cari momen dari subtitle dulu, lalu transkrip hanya rentang kandidat (beda `--out` per rentang).

Jika ada subtitle otomatis YouTube, waktu per katanya bisa langsung dipakai dan sering lebih akurat daripada Whisper
saat ada suara game atau musik:

```
python <SKILL>/scripts/vtt_to_words.py klip/<nama>/sub.id-orig.vtt klip/<nama>/<momen>_kata.json <awal> <akhir>
```

`<awal>` harus sama dengan awal `--download-sections`, supaya waktunya cocok. Jika Whisper menulis hal yang tidak masuk akal,
kemungkinan ia menangkap suara game: transkrip ulang per potongan pendek dan bandingkan dengan subtitle.

## 3. Pilih momen -> user memilih

Cari kejadian yang utuh: ada situasi, ada kejutan, ada reaksi. Salah paham, malu, jawaban tak terduga, dan
gagal total biasanya kuat. Momen yang butuh penjelasan panjang biasanya lemah.
Cek juga gambarnya (perintah di langkah 4): hindari layar yang menampilkan email, nomor telepon, atau data pribadi,
dan beri tahu user bila ada darah/gore atau tuduhan ke orang tertentu.
Tampilkan tabel: No | Timestamp | Kejadian | Hook | Kenapa lucu. **Berhenti dan tunggu pilihan user.**

## 4. Naskah -> user menyetujui

Lihat dulu gambarnya, jangan hanya transkrip, supaya narasi cocok dengan visual dan `focus` tidak memotong orang:

```
ffmpeg -ss <awal> -t <durasi> -i <video> -vf "fps=1/2,scale=320:-2,tile=5x4" -frames:v 1 klip/<nama>/lihat.jpg
```

Susunan (total 20-35 detik, narasi sekitar 45-70 kata):

| Bagian | Isi | Contoh |
|---|---|---|
| Cover, 2-3 dtk | Hook yang menyebut kejadian, bukan akhirnya | "Penjual akun dibikin malu sama pembeli loh ya" |
| Konteks | Siapa, sedang apa | "Jadi pas Bang Yello lagi nungguin customer, tiba-tiba dia kedatangan tamu" |
| Dialog 1 | Percakapan asli pendek | |
| Belokan | Pancing rasa penasaran | "Nah tapi kocaknya, pas Bang Yello nyoba nawarin, dia malah..." |
| Dialog 2 | Punchline asli, biarkan utuh | |
| Penutup | Satu komentar singkat, opsional | "Untungnya transaksinya tetap kelar" |

- Bahasa lisan santai (cuy, njir, kocaknya), secukupnya. Kalimat pendek, karena suara AI terdengar kaku di kalimat panjang.
- Ceritakan yang benar-benar terjadi. Jangan mengarang ucapan atau menuduh orang di video.
- Whisper sering salah pada nama dan slang. Perbaiki di `text` dialog; jika ragu dengan nama, tanya user.
- Biarkan kreator selesai bicara. Akhiri dialog di jeda setelah kalimatnya tuntas, ditambah 0,3-0,5 detik, baru masuk narasi.
  Kalau kalimatnya terlalu panjang, pilih potongan lain; jangan memotong di tengah.
- Letakkan gambar narasi di bagian saat kreator diam, supaya narasi tidak menimpa ucapannya. Render menolak plan yang melanggar.
- Meme 2-4 per klip, tepat setelah ucapan lucu. Pilih dari `<SKILL>/assets/memes`; jika kosong, lewati dan beri tahu user.

### Sesuaikan dengan videonya

Setiap video berbeda, jadi tentukan tampilan dari gambar yang Anda lihat, bukan menyalin plan klip sebelumnya:

| Jenis | Tata letak | Titik zoom |
|---|---|---|
| Livestream game dengan facecam | `stack`: game di atas, wajah di bawah | Wajah saat bereaksi; game saat kejadiannya di layar |
| Podcast / ngobrol | Tanpa `stack`, `focus` ke orang yang bicara, ganti per segmen | Wajah yang kaget atau diam |
| Vlog, prank, kejadian di jalan | Tanpa `stack`, `focus` ke kejadiannya | Benda atau orang yang jadi pusat kejadian |

- Zoom 2-4 kali per klip, tepat di kata punchline (ambil waktunya dari file `words`), masing-masing 1-2 detik. Terlalu sering membuatnya tidak terasa.
- Efek suara: **baca [references/sfx.md](references/sfx.md) sebelum memilih**, lalu pilih dari emosi momennya dan tulis alasannya di naskah.
  Untuk momen sedih atau serius, lewati zoom dan efek suara.
- Pilih `sorot` dari kata yang membawa cerita, bukan kata sambung.
- Hook cover maksimal sekitar 8 kata supaya selesai di bawah 3 detik.

Tampilkan naskah lengkap dengan timestamp, judul cover, zoom, efek suara beserta alasannya, dan meme. **Tunggu persetujuan**, karena render memakan waktu.

## 5. Render

Baca [references/plan.md](references/plan.md), tulis `klip/<nama>/klip1.json`, lalu:

```
python <SKILL>/scripts/render.py klip/<nama>/klip1.json
```

Render satu per satu agar PC tidak kehabisan memori.

Backsound dari `<SKILL>/assets/bgm` dipasang otomatis dan mengecil sedikit saat kreator bicara. Sebutkan judul lagunya ke user
dan ingatkan soal hak cipta bila itu lagu komersial. Untuk mengubah musik atau efek suara saja, edit plan lalu tambahkan `--audio`; hanya beberapa
detik karena video tidak dirender ulang:

```
python <SKILL>/scripts/render.py klip/<nama>/klip1.json --audio
```

## 6. Cek hasil

Perbaiki semua `PERINGATAN`, lalu lihat hasilnya:

```
ffmpeg -i <hasil.mp4> -vf "fps=1,scale=216:-2,tile=8x5" -frames:v 1 klip/<nama>/cek.jpg
```

Pastikan judul terbaca, wajah tidak terpotong, ejaan subtitle benar, dan meme tidak menutupi punchline.
Ubah plan dan render ulang bila perlu; suara AI yang teksnya sama tidak dibuat ulang.

## 7. Serahkan

Berikan path MP4, judul (maks. 60 karakter), caption 1-2 kalimat dengan kredit kreator asli, dan 3-5 hashtag.
Jangan mengunggah. Katakan bila ada yang belum dicek, misalnya Anda tidak bisa mendengar intonasi suaranya.
