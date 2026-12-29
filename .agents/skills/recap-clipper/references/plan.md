# Format plan.json

Semua path relatif ke folder plan. Waktu dalam detik; waktu segmen mengacu ke video sumber.

```json
{
  "source": "sumber.mp4",
  "words": "transkrip.json",
  "output": "hasil/klip1.mp4",
  "tts_model": "s3-pro-free",
  "focus": 0.5,
  "segments": [
    {"type": "cover", "text": "Penjual akun dibikin malu sama pembeli loh ya", "frame": 754.2,
     "title": ["PENJUAL AKUN", "DIBIKIN MALU", "SAMA PEMBELI LHO YA"], "label": "KAGET", "label_x": 0.3},
    {"type": "vo", "text": "Jadi pas Bang Yello lagi nungguin customer...", "start": 731.0},
    {"type": "dialog", "start": 740.2, "end": 743.9, "text": "budget berapa? budget 500",
     "memes": [{"file": "memes/tahan-tawa.png", "at": 1.5, "dur": 1.2}]}
  ]
}
```

| Kolom | Arti |
|---|---|
| `voice` | ID suara Fish Audio; kosongkan untuk suara default user. Nama berakhiran `Neural` (`id-ID-ArdiNeural` pria, `id-ID-GadisNeural` wanita) memakai edge-tts |
| `tts_model` | `s3-pro-free` (default, untuk uji coba) atau `s3-pro` (berbayar, untuk klip yang dipublikasikan). Salah ketik nama model akan ditagih sebagai `s3-pro`. Tanyakan user sebelum memakai yang berbayar |
| `rate` | Kecepatan, hanya untuk edge-tts, default `+18%` |
| `speed` | Mempersingkat narasi, default `1.2` untuk Fish Audio (1 = asli). Jeda dipangkas dulu, sisanya baru dipercepat, jadi tidak terdengar ngebut. Di atas 1.3 mulai terasa terburu-buru; lebih baik pendekkan kalimat |
| `bgm` | Backsound: nama file di `assets/bgm`. Dikosongkan = file pertama di folder itu; `""` = tanpa musik |
| `bgm_lufs` | Volume musik di bawah narasi, default `-22` (suara sekitar -14). Lebih keras: `-20`; lebih pelan: `-25`. User merasa `-28` terlalu kecil |
| `bgm_turun` | Berapa dB musik turun lagi saat giliran kreator (segmen dialog), default `3` |
| `bgm_mulai` | Detik awal lagu yang dipakai. Dikosongkan = intro pelan dilewati otomatis |
| `sorot` | Daftar kata yang subtitlenya berwarna kuning, mis. `["hacker", "damai"]`. Cukup 2-5 kata kunci per klip |
| `gamma` | Kecerahan gambar. Dikosongkan = gambar gelap dicerahkan otomatis (1.35); `1` = jangan diubah. Bisa per segmen |
| `focus` | Posisi crop horizontal: 0 kiri, 0.5 tengah, 1 kanan. Bisa per segmen |
| `stack` | Dua kamera atas-bawah: `[[x,y,lebar,tinggi],[x,y,lebar,tinggi]]`, pecahan 0-1 dari gambar sumber. Bisa di plan atau per segmen; `null` di segmen untuk mematikan |

Di Fish Audio, arahan emosi boleh ditulis dalam kurung siku di `text`, mis. `[excited] Jadi pas...`; tidak muncul di subtitle.

**Kreator selesai bicara dulu**: jika `words` ada, render berhenti bila dialog terpotong di tengah ucapan atau narasi menimpa ucapan.
Geser `start`/`end`. `"force": true` di segmen hanya jika transkripnya jelas salah. `bg` (vo) = volume audio asli di bawah narasi,
default 0.12; pakai 0 bila dialog gamenya mengganggu.

Setiap segmen boleh punya `source` dan `words` sendiri, untuk menggabungkan momen dari beberapa potongan video.

**Livestream dengan facecam**: pakai `stack`, gameplay di atas dan wajah di bawah. Contoh untuk facecam kecil di kanan:
`[[0.08,0,0.6,0.8],[0.828,0.535,0.172,0.23]]`. Potong bagian bawah gameplay agar subtitle game tidak ikut.
Ukur posisi wajah dari gambar; rasio tiap kotak sebaiknya 4:3 dalam piksel.

**cover**: `crop` = `[x,y,lebar,tinggi]` pecahan 0-1 untuk memperbesar wajah dari frame. `frame` = detik sumber untuk gambar (pilih ekspresi paling kuat). `title` = 3 baris (merah, kuning, putih).
`label` + `label_x` (0-1) = teks kecil dan panah menunjuk ke bawah. `people` = daftar PNG transparan dari user, kiri ke kanan,
menggantikan frame. Jangan pakai emoji di judul atau label.

**vo**: narasi di atas video mulai `start`; panjangnya mengikuti suara dan audio asli dikecilkan. Pilih gambar yang cocok dengan
kalimat, dan jangan memakai bagian yang membocorkan punchline.

**dialog**: audio asli. `text` = koreksi subtitle; jumlah kata yang sama dengan transkrip memberi sinkron terbaik.
Hapus `text` untuk memakai transkrip apa adanya; `""` untuk tanpa subtitle.

**memes** (vo/dialog): `file` gambar/GIF/video (suaranya tidak dipakai), `at` detik sejak segmen mulai, `dur`, `y` titik tengah (default 960).

**zoom** (vo/dialog): `[{"at": 1.3, "dur": 1.5}]`, gambar membesar mendadak pada detik itu sejak segmen mulai. `skala` default 1.35.
`ke` = titik tujuan `[x,y]` 0-1; default tengah, atau wajah di bawah bila memakai `stack`. Arahkan ke wajah bila posisinya lain.

**sfx** (semua segmen): `[{"nama": "vine-boom", "kena": 9.51}]`. `nama` dari `sfx.py`, boleh dengan folder (`kaget/vine-boom`).
`kena` = detik sejak segmen mulai saat **hentakannya** terdengar. Efek panjang dipotong otomatis sebelum ucapan berikutnya.
Opsional: `mulai` dan `dur` (bagian file yang dipakai), `volume` (default 1). Cara memilih dan mengukurnya di [sfx.md](sfx.md).
Cover otomatis memakai `boom`; `"sfx": []` untuk mematikan.

**Font**: taruh `title.ttf` dan `subtitle.ttf` di `assets/fonts` untuk mengganti Impact dan Arial Black.
