"""Cek cepat: python test_render.py  (butuh internet untuk suara AI)."""
import io
import contextlib
import base64, json, subprocess, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import render

spoken = [{"w": "halo", "s": 10.0, "e": 10.4}, {"w": "emel", "s": 10.4, "e": 11.0}]
same = render.dialog_words("halo ML", spoken, 10, 12)
assert [w["w"] for w in same] == ["halo", "ML"] and abs(same[1]["s"] - 0.4) < 1e-6
more = render.dialog_words("halo juga ML", spoken, 10, 12)
assert len(more) == 3 and abs(more[-1]["e"] - 1.0) < 1e-6
assert render.dialog_words("", spoken, 10, 12) == []

# "halo emel" selesai di 11.0: berhenti di tengah kata/kalimat atau narasi yang menimpa harus ditolak.
for tipe, start, dur, boleh in (("dialog", 10, 0.4, False), ("dialog", 10, 0.7, False), ("dialog", 10, 1.3, True),
                                ("vo", 10.5, 3, False), ("vo", 11.2, 3, True), ("vo", 7, 3, True)):
    try:
        render.check_speech(0, {"type": tipe, "start": start}, spoken, dur)
        lolos = True
    except SystemExit:
        lolos = False
    assert lolos == boleh, (tipe, start, dur)
render.check_speech(0, {"type": "vo", "start": 10.5, "force": True}, spoken, 3)

with tempfile.TemporaryDirectory() as t:
    t, asli = Path(t), render.ASSETS
    render.ASSETS = t / "assets"  # efek suara asli tidak ikut di repo
    (render.ASSETS / "sfx").mkdir(parents=True)
    render.shutil.copytree(asli / "fonts", render.ASSETS / "fonts")
    for n in ("boom", "whoosh", "pop"):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=600:d=0.2", str(render.ASSETS / "sfx" / f"{n}.wav")], check=True)
    for name, audio in (("a", ["-f", "lavfi", "-i", "sine=300:d=8"]), ("bisu", [])):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=8", *audio,
                        "-pix_fmt", "yuv420p", str(t / f"{name}.mp4")], check=True)
        render.Image.new("RGB", (300, 300), "red").save(t / "m.png")
        (t / f"{name}.json").write_text(json.dumps({"source": f"{name}.mp4", "output": f"out_{name}.mp4", "voice": "id-ID-ArdiNeural", "bgm": "", "sorot": ["Juga"], "segments": [
            {"type": "cover", "text": "Tes cover.", "title": ["SATU", "DUA", "TIGA"], "frame": 1, "label": "KAGET"},
            {"type": "vo", "text": "Ini narasi.", "start": 1, "zoom": [{"at": 0.2, "dur": 0.4}], "sfx": [{"nama": "whoosh", "at": 0}, {"nama": "pop", "at": 0.2}], "memes": [{"file": "m.png", "at": 0.1, "dur": 0.6}]},
            {"type": "dialog", "start": 4, "end": 5.5, "text": "halo juga", "zoom": [{"at": 0.5}], "sfx": [{"nama": "pop", "at": 0.5}], "gamma": 1.35, "stack": [[0, 0, .5, 1], [.5, 0, .5, 1]]}]}))
        render.main(t / f"{name}.json")
        r = render.probe(t / f"out_{name}.mp4")
        assert (r["w"], r["h"], r["audio"]) == (1080, 1920, True) and 3 < r["dur"] < 8, r
        warna = render.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                            "frame=color_space,color_range", "-of", "csv=p=0", t / f"out_{name}.mp4"]).stdout.split()
        warna = {x.rstrip(",") for x in warna}  # sebagian versi ffprobe menambah koma di akhir
        assert len(warna) == 1, warna
    render.ASSETS = asli

# Sorotan hanya pada kata yang diminta; gambar gelap dicerahkan, gambar terang tidak.
with tempfile.TemporaryDirectory() as t:
    f = Path(t) / "x.ass"
    render.write_ass(f, [{"w": "Halo,", "s": 0, "e": 0.5}, {"w": "hacker!", "s": 0.5, "e": 1}], 1, 960, ["HACKER"])
    baris = [b for b in f.read_text(encoding="utf-8").splitlines() if b.startswith("Dialogue")]
    assert ["00E1FF" in b for b in baris] == [False, True], baris
    for warna, gamma in (("0x101010", 1.35), ("0xB0B0B0", 1)):
        v = Path(t) / "v.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={warna}:s=320x180:d=2", str(v)], check=True)
        assert render.dark_gamma(v, 0, 2, None) == gamma, warna

# Percepatan: nada 0,6 dtk, hening 0,6 dtk, nada 0,6 dtk. Kata kedua harus tetap jatuh di awal nada kedua.
with tempfile.TemporaryDirectory() as t:
    a, b = Path(t) / "a.wav", Path(t) / "b.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "aevalsrc='0.5*sin(1400*t)*(lt(t,0.6)+gt(t,1.2))':d=1.8:s=48000", str(a)], check=True)
    kata = [{"w": "a", "s": 0, "e": 0.6}, {"w": "b", "s": 1.2, "e": 1.8}]
    for speed in (1.2, 2.0):  # cukup dari jeda saja, lalu jeda + percepatan
        _, _, dur, w = render.speed_up(a, 0, 1.8, kata, speed, b)
        log = render.run(["ffmpeg", "-hide_banner", "-i", b, "-af", "silencedetect=n=-35dB:d=0.03", "-f", "null", "-"]).stderr
        mulai = float(render.re.search(r"silence_end: ([\d.]+)", log)[1])
        nyata = float(render.json.loads(render.run(["ffprobe", "-v", "error", "-show_format", "-of", "json", b]).stdout)["format"]["duration"])
        assert abs(nyata - 1.8 / speed) < 0.06 and abs(w[1]["s"] - mulai) < 0.06, (speed, nyata, dur, w, mulai)

# Backsound: video bisu 6 dtk + musik; dialog di 2-4 dtk harus 3 dB lebih pelan, sisanya normal.
with tempfile.TemporaryDirectory() as t:
    v, m, o = (Path(t) / n for n in ("v.mp4", "m.wav", "o.mp4"))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=64x64:d=6", "-f", "lavfi", "-i",
                    "anullsrc=r=48000:cl=stereo", "-t", "6", str(v)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=440:d=2.5", str(m)], check=True)
    render.mix_audio(v, m, [], {}, [(2, 4)], o)

    def db(a, b):
        log = render.run(["ffmpeg", "-hide_banner", "-ss", a, "-t", b - a, "-i", o, "-vn", "-af", "volumedetect", "-f", "null", "-"]).stderr
        return float(render.re.search(r"mean_volume: (-?[\d.]+)", log)[1])
    assert abs(db(0.5, 1.5) - db(2.3, 3.7) - 3) < 0.5 and abs(db(0.5, 1.5) - db(4.4, 4.9)) < 0.5

# Efek suara: hening di depan dibuang, keras/pelan disamakan, jatuh di waktu yang diminta, salah nama ditolak.
with tempfile.TemporaryDirectory() as t:
    t, asli = Path(t), render.ASSETS
    (t / "sfx").mkdir()
    for nama, vol in (("keras", 0.9), ("pelan", 0.05)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc='{vol}*sin(6000*t)*gt(t,0.5)':d=1.5:s=48000",
                        str(t / "sfx" / f"{nama}.wav")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=64x64:d=6", "-f", "lavfi", "-i",
                    "anullsrc=r=48000:cl=stereo", "-t", "6", str(t / "v.mp4")], check=True)
    render.ASSETS = t
    seg = lambda *fx: {"segments": [{"type": "dialog", "sfx": []}, {"type": "dialog", "sfx": list(fx)}]}
    garis = [(0, 1, []), (1, 6, [{"w": "halo", "s": 0, "e": 0.5}, {"w": "juga", "s": 0.5, "e": 0.9}])]
    fx = render.plan_sfx(seg({"nama": "keras", "at": 1}, {"nama": "pelan", "at": 3}), garis, t)
    render.mix_audio(t / "v.mp4", None, fx, {}, [], t / "o.mp4")
    log = render.run(["ffmpeg", "-hide_banner", "-i", t / "o.mp4", "-vn", "-af", "silencedetect=n=-45dB:d=0.2", "-f", "null", "-"]).stderr
    mulai = [float(x) for x in render.re.findall(r"silence_end: ([\d.]+)", log)][:2]
    assert abs(mulai[0] - 2) < 0.08 and abs(mulai[1] - 4) < 0.08, mulai
    keras = [float(render.re.search(r"mean_volume: (-?[\d.]+)", render.run(["ffmpeg", "-hide_banner", "-ss", a, "-t", 0.6, "-i", t / "o.mp4",
             "-vn", "-af", "volumedetect", "-f", "null", "-"]).stderr)[1]) for a in (2.2, 4.2)]
    assert abs(keras[0] - keras[1]) < 1, keras
    # efek 1 dtk dengan hentakan di 0,5; "halo" 1,0-1,5 lalu "juga" 1,9: jedanya 0,4 dtk
    garis = [(0, 1, []), (1, 6, [{"w": "halo", "s": 0, "e": 0.5}, {"w": "juga", "s": 0.9, "e": 1.4}])]
    for fx, durasi, pesan in (({"kena": 0.5}, 0.35, "dipakai"), ({"kena": 2}, 1, ""), ({"kena": 0.5, "dur": 1}, 1, "menutupi ucapan")):
        with contextlib.redirect_stdout(io.StringIO()) as teks:
            (f, at, dur, _), = render.plan_sfx(seg({"nama": "keras", **fx}), garis, t)
        assert abs(dur - durasi) < 0.06 and abs(at - 1 - fx["kena"]) < 0.06 and pesan in teks.getvalue(), (fx, at, dur, teks.getvalue())
        assert pesan or not teks.getvalue()
    try:
        render.plan_sfx(seg({"nama": "tidak-ada", "at": 0}), garis, t)
        raise AssertionError("nama salah lolos")
    except SystemExit as e:
        assert "tidak ada" in str(e)
    render.ASSETS = asli

# Bagian yang dipakai: ancang-ancang dibuang, potong di lembah, ucapan tidak boleh dirusak.
e = {"mulai": 0, "hentakan": 1, "selesai": 3, "potong": [1.6, 2.4], "suara": False, "utuh": False, "ucapan": []}
assert render.sfx.fit(e, 2) == (0, 3) and render.sfx.fit(e, 0.8) == (0.92, 0.68) and render.sfx.fit(e, 0.4) == (0.92, 0.48)
assert render.sfx.fit({**e, "suara": True}, 1.8) == (0, 1.6) and render.sfx.fit({**e, "suara": True}, 1) is None
assert render.sfx.fit({**e, "utuh": True}, 2.5) is None

# Pencarian SFX: catatan manusia > nama/folder > padanan emosi; nama kembar di dua folder harus disebut lengkap.
with tempfile.TemporaryDirectory() as t:
    root = Path(t)
    for rel in ("a/sadViolin_01.wav", "b/sadViolin_01.wav", "kaget/xx.wav", "dramatic boom.wav", "favorit.wav", "meja.wav"):
        (root / rel).parent.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=440:d=1", str(root / rel)], check=True)
    (root / "katalog.csv").write_text("nama;emosi;pakai;jangan\nfavorit;kaget;a;b\n", encoding="utf-8")
    cari = lambda *a: [x[2] for x in render.sfx.search(*a, root=root)]
    assert cari("kaget") == ["favorit", "dramatic boom", "kaget/xx"], cari("kaget")
    assert cari("sedih") == ["a/sadViolin_01", "b/sadViolin_01"] and cari("kaget", 0.5) == []
    assert render.sfx.find("b/sadViolin_01", root).parent.name == "b" and render.sfx.find("XX", root).stem == "xx"
    try:
        render.sfx.find("sadViolin_01", root)
        raise AssertionError("nama kembar lolos")
    except SystemExit as e:
        assert "beberapa folder" in str(e)

# Fish Audio lewat server tiruan: tanpa API key asli dan tanpa biaya.
seen = {}


class Fake(BaseHTTPRequestHandler):
    def do_POST(self):
        seen["h"], seen["b"] = self.headers, json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        bad = seen["b"]["text"] == "tolak"
        self.send_response(401 if bad else 200)
        self.end_headers()
        seg = lambda *x: [{"text": t, "start": a, "end": b} for t, a, b in x]
        for audio, seq, off, al in [] if bad else [
                (b"AB", 0, 0, None), (b"", 0, 0, {"segments": seg(("salah", 0, 9))}),
                (b"C", 0, 0, {"segments": seg(("[sangat", 0, 0), ("kaget]", 0, 0.1), ("Halo", 0.1, 0.5))}),
                (b"D", 1, 2.0, {"segments": seg(("cuy.", 0.2, 0.6))})]:
            ev = {"audio_base64": base64.b64encode(audio).decode(), "chunk_seq": seq, "chunk_audio_offset_sec": off, "alignment": al}
            self.wfile.write(b"event: message\ndata: " + json.dumps(ev).encode() + b"\n\n")

    def log_message(self, *a):
        pass


srv = HTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
render.FISH_URL = f"http://127.0.0.1:{srv.server_port}/"
with tempfile.TemporaryDirectory() as t:
    render.FISH_KEY = Path(t) / "kunci"
    render.os.environ.pop("FISH_AUDIO_KEY", None)
    for siap, teks, pesan in ((False, "halo", "belum ada"), (True, "tolak", "401")):
        if siap:
            render.FISH_KEY.write_text("tes\n", encoding="utf-8-sig")
        try:
            render.tts(teks, {}, Path(t))
            raise AssertionError("harus gagal")
        except SystemExit as e:
            assert pesan in str(e), e
    mp3, t0, dur, words = render.tts("Halo cuy.", {"speed": 1}, Path(t))
    assert mp3.read_bytes() == b"ABCD" and [w["w"] for w in words] == ["Halo", "cuy."], words
    assert abs(t0 - 0.05) < 1e-6 and abs(words[1]["s"] - 2.15) < 1e-6 and abs(dur - 2.7) < 1e-6
    assert seen["h"]["Authorization"] == "Bearer tes" and seen["h"]["model"] == "s3-pro-free"
print("OK")
