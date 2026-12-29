# Memilih efek suara

SFX bertugas memperkuat reaksi yang **sudah ada** di video. Kalau momennya tidak lucu tanpa efek, efek tidak menolongnya.

## Cara memilih

1. Tandai 1-3 momen puncak di naskah: ucapan yang bikin kaget, ucapan yang gagal, perpindahan yang tegas.
2. Untuk tiap momen, tanyakan **emosi apa yang dirasakan penonton di detik itu**, lalu cari emosi itu dengan `sfx.py`.
   Pilih dari emosi, bukan dari kata yang diucapkan: "boom" di dialog bukan alasan memakai `boom`.
3. Tidak ada yang cocok? Kosongkan. Satu efek yang pas lebih baik daripada lima yang asal ramai.
4. Tulis alasannya satu baris per efek di naskah, supaya user bisa menolak:
   `28,7 vine-boom - setelah "hack Bang Mewok aja", karena dia tega menumbalkan orang lain`

## Mencari

Folder bisa berisi ribuan file. Jangan membaca daftarnya; cari per momen:

```
python <SKILL>/scripts/sfx.py "kaget"                 # emosi
python <SKILL>/scripts/sfx.py "door slam" --maks 1.5  # kata Inggris, maksimal 1,5 detik
```

Emosi yang dikenal: kaget, gagal, sedih, marah, panik, takut, tegang, kagum, menang, ketawa, garing, bingung, mengusir, gerakan,
muncul, pukulan, uang, ide, jijik, romantis, klik. Di luar itu pakai kata benda atau bunyinya dalam Bahasa Inggris.

- Setelah banyak file baru masuk, pencarian pertama mendata durasinya dulu (sekitar 1-1,5 menit per 1.000 file). Bila terputus, jalankan lagi;
  prosesnya berlanjut. Sesudahnya sekitar 1 detik.
- `--maks` hanya untuk efek yang harus pendek. Efek panjang tidak perlu disingkirkan, karena bisa dipotong.
- Utamakan hasil yang punya keterangan `pakai`/`jangan`: kapan memakainya sudah dicatat. Tanpa keterangan, Anda hanya menebak dari nama file,
  jadi sebutkan itu di naskah dan minta user mendengarkannya dulu.
- Bandingkan 2-3 kandidat dengan momennya. Jangan otomatis memakai hasil teratas, dan variasikan antarklip.

## Menganalisis dan memotong

Anda tidak bisa mendengar, tetapi bisa mengukur. Kerjakan berurutan untuk tiap efek reaksi:

1. **Cari jeda yang sebenarnya** di video. Waktu akhir kata di subtitle sering terlambat, jadi jangan dipakai mentah:
   `python <SKILL>/scripts/sfx.py --sepi klip/<nama>/<momen>.mp4 33 38` -> `sepi 34.66 - 37.5 (2.84 dtk)`
2. **Tentukan `kena`**: sekitar 0,1 detik setelah kreator selesai. Untuk tatapan kosong atau keheningan canggung, 0,3-0,5 detik lebih lucu.
   Nilainya dihitung sejak awal segmen: `kena = 34.76 - start segmen`.
3. **Beri ruang**: panjangkan `end` dialog sampai efeknya sempat terasa (biasanya 0,8-1,3 detik setelah `kena`), selama masih di dalam jeda tadi.
4. **Analisis 2-3 kandidat** dengan ruang itu (yang pertama kali agak lama, sesudahnya tersimpan):
   `python <SKILL>/scripts/sfx.py --analisa vine-boom fah --jeda 1.2`
5. **Pilih yang paling pas**, dengan membaca hasilnya:

| Yang terlihat | Artinya |
|---|---|
| Hentakan dekat `mulai`, bentuk langsung tinggi lalu turun | Pukulan. Cocok untuk satu kata punchline; aman dipotong pendek |
| Hentakan jauh setelah `mulai` | Ada ancang-ancang. Cocok bila ketegangannya ingin dibangun; kalau tidak, bagian itu dibuang otomatis |
| Bentuk rata dan panjang | Musik atau dengung. Pakai sebagian saja, 1-2 detik |
| Naik turun berulang, banyak `potongan bersih` | Bunyi berulang (tawa, klakson). Satu atau dua ulangan cukup |
| Ada `ucapan` atau `HARUS UTUH` | Kalimatnya harus selesai. Kalau `TIDAK MUAT`, ganti efek atau panjangkan jeda |

Render mengurus sisanya: hentakan jatuh tepat di `kena`, efek yang terlalu panjang dipotong di titik bersih atau dipudarkan sebelum ucapan
berikutnya, dan kerasnya disamakan. Isi `mulai` dan `dur` sendiri hanya bila Anda ingin bagian tertentu, misalnya kalimat kedua dari sebuah efek.

Seberapa banyak yang dipakai tergantung bobot momennya: punchline utama boleh hampir utuh, momen kecil cukup hentakannya (`"dur": 0.3`-`0.5`),
dan tidak semua momen perlu efek.

Setelah render, baca baris `sfx ... dipakai` dan perbaiki semua `PERINGATAN`. Tulis di naskah:
`28,9 vine-boom, 1,1 dtk - setelah "hack Bang Mewok aja", karena dia tega menumbalkan orang lain`.

## Penempatan

- Efek reaksi masuk **setelah kata terakhir** punchline, bukan di atasnya. Efek gerakan (`whoosh`, `pop`, `click`): `kena` sama dengan `at` zoom atau meme.
- Total 2-4 efek per klip termasuk cover, berjarak minimal 3 detik. Efek heboh seperti `fah` maksimal 1 per klip.
  Jangan mengulang efek reaksi yang sama kecuali memang lelucon berulang.
- Momen sedih, kecelakaan, agama, atau konflik serius: tanpa efek reaksi, dan matikan `boom` cover dengan `"sfx": []`.

## File baru

File baru bisa dicari dari nama file dan nama foldernya, tetapi nama meme sering tidak menyebut emosinya ("wiwok-detok"),
jadi perlu dicatat dulu di `assets/sfx/katalog.csv` (`nama;emosi;pakai;jangan;sumber;utuh`):

1. `python <SKILL>/scripts/sfx.py --belum` menampilkan 40 efek yang belum dicatat.
2. Tambahkan baris untuk yang Anda kenali. Mulai kolom `emosi` dengan salah satu emosi di atas, isi `sumber` dengan `tebakan`,
   dan `utuh` dengan `ya` bila efek itu berisi kalimat yang tidak boleh terpotong.
3. Yang tidak dikenali jangan ditebak; tanyakan ke user, beberapa sekaligus.
4. Saat user membenarkan atau menolak, perbaiki barisnya dan ubah `sumber` menjadi `user`.

Untuk ribuan file, cukup catat bertahap; efek yang belum dicatat tetap bisa dicari lewat namanya.
Potongan suara tokoh nyata (mis. politisi) hanya untuk reaksi ringan. Jangan sampai terkesan tokoh itu mengomentari kejadian di klip.
Efek dari film, kartun, atau meme bisa berhak cipta; ingatkan user bila klipnya untuk monetisasi.
