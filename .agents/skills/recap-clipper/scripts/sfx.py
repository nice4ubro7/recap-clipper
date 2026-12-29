"""Cari efek suara menurut emosi atau kata: python sfx.py "kaget" [--maks 1.5] [--jumlah 12]
Daftar yang belum dicatat di katalog: python sfx.py --belum [--jumlah 40]"""
import argparse, csv, difflib, json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "assets" / "sfx"
AUDIO = {".mp3", ".wav", ".ogg", ".m4a", ".flac", ".aac", ".opus"}
# Nama file SFX umumnya berbahasa Inggris, sedangkan momen dicari dalam Bahasa Indonesia.
EMOSI = {
    "kaget": "shock shocked surprise surprised gasp boom vine bruh huh what dun dramatic suspense jumpscare explosion explode",
    "gagal": "fail failed failure lose loser lost wrong error buzzer trombone wasted gameover oof zonk incorrect",
    "sedih": "sad cry crying violin sorrow lonely emotional tears",
    "marah": "angry rage mad scream yell shout getout furious",
    "panik": "panic scream alarm siren chaos fah run emergency",
    "takut": "scary horror creepy ghost jumpscare fear spooky",
    "tegang": "suspense tension heartbeat drum riser countdown clock tick",
    "kagum": "wow amazing anime awesome omg impressive sparkle",
    "menang": "win winner victory success level levelup tada fanfare achievement correct",
    "ketawa": "laugh laughing lol haha giggle laughter crowd",
    "garing": "fart cricket crickets awkward silence badumtss rimshot joke",
    "bingung": "confused huh what question hmm thinking",
    "mengusir": "getout leave kick door out bye",
    "gerakan": "whoosh swoosh swish swipe transition slide zip",
    "muncul": "pop bubble appear plop bloop notification ding",
    "pukulan": "punch hit slap impact smack bonk hammer kick glass break shot gun explosion",
    "uang": "cash money coin register kaching dollar",
    "ide": "ding idea bell lightbulb correct",
    "jijik": "disgusting eww gross vomit yuck",
    "romantis": "romance romantic love kiss saxophone",
    "klik": "click camera shutter mouse button keyboard typing",
}


def files(root=ROOT):
    return sorted(f for f in root.rglob("*") if f.suffix.lower() in AUDIO)


def find(name, root=ROOT):
    """`vine-boom` atau `kaget/vine-boom`. Yang paling dekat ke folder utama menang; bila sama dekat, minta nama foldernya."""
    want = name.replace("\\", "/").lower()
    every = {f: f.relative_to(root).with_suffix("").as_posix() for f in files(root)}
    hits = [f for f, rel in every.items() if rel.lower() == want or rel.lower().endswith("/" + want)]
    if not hits:
        mirip = difflib.get_close_matches(want, {r.lower().split("/")[-1] for r in every.values()}, 5, 0.4)
        sys.exit(f"GAGAL: efek suara '{name}' tidak ada. Mirip: {', '.join(mirip) or '-'}. Cari dengan sfx.py.")
    top = min(len(f.parts) for f in hits)
    hits = [f for f in hits if len(f.parts) == top]
    if len({f.parent for f in hits}) > 1:
        sys.exit(f"GAGAL: '{name}' ada di beberapa folder, tulis lengkap: {', '.join(every[f] for f in hits[:8])}")
    return hits[0]


def tokens(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return {w for w in re.split(r"[^a-z]+", text.lower()) if len(w) > 2}


def index(root=ROOT):
    """Durasi tiap file, disimpan supaya hanya file baru atau berubah yang diperiksa."""
    store = root / "indeks.json"
    old = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}

    def entry(f):
        st, rel = f.stat(), f.relative_to(root).as_posix()
        if (e := old.get(rel)) and e["ukuran"] == st.st_size and e["ubah"] == int(st.st_mtime):
            return rel, e
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                           capture_output=True, text=True)
        try:
            dur = round(float(r.stdout), 2)
        except ValueError:
            dur = None  # rusak: tetap dicatat agar tidak diperiksa ulang tiap kali
        return rel, {"ukuran": st.st_size, "ubah": int(st.st_mtime), "dur": dur}
    every, new = files(root), {}
    with ThreadPoolExecutor(4) as pool:
        for i in range(0, len(every), 200):  # disimpan bertahap: bila terputus, tinggal dijalankan lagi
            part = dict(pool.map(entry, every[i:i + 200]))
            new |= part
            if any(old.get(k) != v for k, v in part.items()):
                store.write_text(json.dumps(old | new, ensure_ascii=False, indent=0), encoding="utf-8")
                print(f"mendata sfx {len(new)}/{len(every)}", file=sys.stderr, flush=True)
    if new.keys() != old.keys():
        store.write_text(json.dumps(new, ensure_ascii=False, indent=0), encoding="utf-8")
    return new


def notes(root=ROOT):
    f = root / "katalog.csv"
    if not f.exists():
        return {}
    text = f.read_text(encoding="utf-8-sig")
    return {r["nama"].lower(): r for r in csv.DictReader(text.splitlines(), delimiter=";" if ";" in text.split("\n")[0] else ",")}


def search(query, longest=None, count=12, root=ROOT):
    words = tokens(query)
    related = {w for q in words for w in EMOSI.get(q, "").split()}
    book, found = notes(root), []
    for rel, e in index(root).items():
        if not e["dur"] or longest and e["dur"] > longest:
            continue
        name = rel.rsplit(".", 1)[0]
        note = book.get(name.lower()) or book.get(name.split("/")[-1].lower()) or {}
        own, tagged = tokens(name), tokens(note.get("emosi", ""))
        # catatan manusia paling dipercaya, lalu kata persis di nama/folder, lalu padanan emosinya
        score = 5 * len(words & tagged) + len(words & tokens(note.get("pakai", ""))) + 3 * len(words & own) + 2 * len(related & own)
        if score:
            found.append((-score, e["dur"], name, note))
    return sorted(found, key=lambda x: x[:3])[:count]



def envelope(path):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    n = 160  # 10 ms
    if len(a) < n:
        sys.exit(f"GAGAL: efek suara kosong atau rusak: {path}")
    db = 20 * np.log10(np.sqrt((a[:len(a) // n * n].reshape(-1, n) ** 2).mean(1)) + 1e-6)
    return a, np.convolve(np.pad(db, 2, mode="edge"), np.ones(5) / 5, "valid")


def spoken_words(a):
    """(ada suara manusia?, kata). Deteksi suara dulu, karena Whisper mengarang kata pada bunyi biasa."""
    import numpy as np
    from faster_whisper import WhisperModel
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    pad = np.zeros(8000, np.float32)
    if not get_speech_timestamps(np.concatenate([pad, a, pad]), VadOptions(threshold=0.3, min_speech_duration_ms=150)):
        return False, []
    spoken_words.model = getattr(spoken_words, "model", None) or WhisperModel("small", device="cpu", compute_type="int8")
    parts, _ = spoken_words.model.transcribe(a[:16000 * 15], beam_size=1, temperature=0, word_timestamps=True, max_new_tokens=80,
                                             condition_on_previous_text=False)
    words = [[w.word.strip(), round(float(w.start), 2), round(float(w.end), 2)] for p in parts for w in p.words]
    ngawur = any(len(w[0]) > 18 or len(w[0]) > 6 and len(set(w[0])) < 4 for w in words) or len(words) > 6 and len({w[0].lower() for w in words}) < len(words) / 3
    return True, [] if ngawur else words


def analyse(path, root=ROOT):
    """Peta bunyi dalam detik file asli: mulai, hentakan, selesai, titik potong yang bersih, dan ucapan."""
    store, st = root / "analisa.json", path.stat()
    cache = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    key, stamp = path.relative_to(root).as_posix(), [st.st_size, int(st.st_mtime)]
    e = cache.get(key)
    if not e or e["cap"] != stamp:
        a, db = envelope(path)
        top = float(db.max())
        loud = [i for i, x in enumerate(db) if x > top - 30]
        first, last = loud[0], loud[-1] + 1
        hit = next(i for i in range(first, last) if db[i] > top - 6)
        voice, words = spoken_words(a)
        if words:  # di antara kata yang berjeda, bukan di tengah kalimat
            cuts = [w[2] for w, nxt in zip(words, words[1:]) if nxt[1] - w[2] >= 0.15]
        else:  # lembah di antara dua bunyi; untuk suara manusia harus benar-benar hening
            deep = 20 if voice else 5
            cuts = [i / 100 for i in range(hit + 10, last - 5) if db[i] == db[max(0, i - 10):i + 11].min()
                    and db[max(hit, i - 30):i].max() - db[i] > deep and db[i:i + 30].max() - db[i] > deep]
        step = max(10, len(db) // 40)
        e = {"cap": stamp, "mulai": first / 100, "hentakan": hit / 100, "selesai": last / 100, "potong": cuts, "suara": voice, "ucapan": words,
             "bentuk": "".join("▁▂▃▄▅▆▇█"[max(0, min(7, int((float(db[i:i + step].max()) - top + 32) / 4)))]
                               for i in range(0, len(db), step)), "langkah": step / 100}
        cache[key] = e
        store.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")
    book, name = notes(root), key.rsplit(".", 1)[0].lower()
    note = book.get(name) or book.get(name.split("/")[-1]) or {}
    return {**e, "utuh": (note.get("utuh") or "").strip().lower() == "ya"}


def anchor(e):
    """Titik yang harus jatuh di momennya: awal ucapan, atau hentakan untuk bunyi biasa."""
    return e["mulai"] if e["suara"] or e["utuh"] else e["hentakan"]


def fit(e, room):
    """Bagian efek yang muat bila ada `room` detik kosong sejak titik `anchor`: (mulai, durasi), atau None bila tidak boleh dipotong."""
    start, stop = e["mulai"], anchor(e) + room
    if e["selesai"] <= stop:
        return round(start, 2), round(e["selesai"] - start, 2)
    if e["utuh"]:
        return None
    if anchor(e) - start > 0.25:
        start = anchor(e) - 0.08  # ancang-ancang dibuang, hentakannya yang dibutuhkan
    ends = [c for c in e["potong"] if anchor(e) + 0.25 <= c <= stop]
    if ends:
        return round(start, 2), round(ends[-1] - start, 2)
    return None if e["suara"] or room < 0.15 else (round(start, 2), round(stop - start, 2))


def quiet(video, start, end):
    """Bagian yang benar-benar sepi di video. Waktu akhir kata di subtitle sering terlambat beberapa ratus milidetik."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(end - start), "-i", str(video), "-vn", "-f", "wav", "-"],
                       capture_output=True)
    if r.returncode:
        sys.exit(f"GAGAL: {r.stderr.decode(errors='replace')[-500:]}")
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "a.wav").write_bytes(r.stdout)
        _, db = envelope(Path(t) / "a.wav")
    out, i, limit = [], 0, float(db.max()) - 12
    while i < len(db):
        j = i
        while j < len(db) and db[j] < limit:
            j += 1
        if j - i >= 25:
            out.append((round(start + i / 100, 2), round(start + j / 100, 2)))
        i = j + 1
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cari", nargs="?")
    p.add_argument("--belum", action="store_true", help="tampilkan efek yang belum ada di katalog.csv")
    p.add_argument("--maks", type=float, help="durasi terpanjang (detik)")
    p.add_argument("--jumlah", type=int, default=12)
    p.add_argument("--analisa", nargs="+", metavar="NAMA", help="peta bunyi efek dan bagian yang sebaiknya dipakai")
    p.add_argument("--jeda", type=float, help="ruang kosong yang tersedia (detik), dipakai bersama --analisa")
    p.add_argument("--sepi", nargs=3, metavar=("VIDEO", "AWAL", "AKHIR"), help="cari jeda sebenarnya di video, untuk menempatkan efek")
    a = p.parse_args()
    if a.belum:
        book = notes()
        sisa = [(n, e["dur"]) for r, e in index().items() if e["dur"] and (n := r.rsplit(".", 1)[0]).lower() not in book
                and n.split("/")[-1].lower() not in book]
        print(f"{len(sisa)} belum dicatat", *(f"{n} | {d} dtk" for n, d in sisa[:a.jumlah]), sep="\n")
        sys.exit()
    if a.sepi:
        for x, y in quiet(a.sepi[0], float(a.sepi[1]), float(a.sepi[2])):
            print(f"sepi {x} - {y} ({y - x:.2f} dtk)")
        sys.exit()
    for name in a.analisa or []:
        e = analyse(find(name))
        isi = " ".join(f"{w}[{x}-{y}]" for w, x, y in e["ucapan"]) or ("suara manusia, kata tidak terbaca" if e["suara"] else "-")
        print(f"{name}: mulai {e['mulai']}, hentakan {e['hentakan']}, selesai {e['selesai']}"
              f" | potongan bersih: {e['potong'] or 'tidak ada'}{' | HARUS UTUH' if e['utuh'] else ''}\n"
              f"  bentuk (tiap {e['langkah']} dtk): {e['bentuk']}\n  ucapan: {isi}")
        if a.jeda:
            f = fit(e, a.jeda)
            print(f"  untuk jeda {a.jeda}: " + (f"mulai {f[0]}, dur {f[1]}" if f else "TIDAK MUAT tanpa merusak ucapannya. Pilih efek lain."))
    if a.analisa:
        sys.exit()
    if not a.cari:
        p.error("tulis emosi atau kata yang dicari")
    hasil = search(a.cari, a.maks, a.jumlah)
    for _, dur, name, note in hasil:
        print(f"{name} | {dur} dtk" + (f" | {note['emosi']} | pakai: {note['pakai']} | jangan: {note['jangan']} | sumber: {note.get('sumber') or 'user'}" + (" | harus utuh" if note.get('utuh') == 'ya' else "") if note else ""))
    if not hasil:
        print(f"Tidak ada yang cocok. Emosi yang dikenal: {', '.join(EMOSI)}. Atau cari kata Inggrisnya.")
