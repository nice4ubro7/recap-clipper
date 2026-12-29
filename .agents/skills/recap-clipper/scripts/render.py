"""Render satu klip recap dari plan.json. Format plan: lihat references/plan.md."""
import asyncio, base64, hashlib, json, math, os, re, shutil, subprocess, sys, time
from pathlib import Path

import edge_tts
import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import sfx

W, H = 1080, 1920
ASSETS = Path(__file__).resolve().parent.parent / "assets"
WINFONTS = Path("C:/Windows/Fonts")
FISH_URL = "https://api.fish.audio/v1/tts/stream/with-timestamp"
FISH_KEY = Path.home() / ".fish_audio_key"  # di luar proyek agar tidak ikut terbagikan
FISH_VOICE = "544e7b0f4260485787b458ea24e0b47c"


def run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode:
        sys.exit(f"GAGAL: {cmd[0]}\n{r.stderr[-2500:]}")
    return r


def probe(path):
    d = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]).stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    n, m = map(int, v["avg_frame_rate"].split("/"))
    return {"dur": float(d["format"]["duration"]), "w": v["width"], "h": v["height"],
            "fps": 60 if m and n / m > 45 else 30, "audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def font_file(name, fallback):
    own = ASSETS / "fonts" / name
    found = own if own.exists() else WINFONTS / fallback
    if not found.exists():
        sys.exit(f"GAGAL: font {name} belum ada di {own.parent}. Di Linux/cloud jalankan scripts/setup_cloud.sh.")
    return found


# ---------- suara AI ----------
async def _edge(text, voice, rate, mp3):
    words = []
    with open(mp3, "wb") as f:
        async for c in edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary").stream():
            if c["type"] == "audio":
                f.write(c["data"])
            elif c["type"] == "WordBoundary":
                s = c["offset"] / 1e7
                words.append({"w": c["text"], "s": s, "e": s + c["duration"] / 1e7})
    return words


def _fish(text, voice, model, mp3):
    key = os.environ.get("FISH_AUDIO_KEY", "").strip()  # di cloud: Environment variables
    if not key and not FISH_KEY.exists():
        sys.exit(f"GAGAL: API key Fish Audio belum ada. Simpan di {FISH_KEY} (satu baris) atau variabel FISH_AUDIO_KEY.")
    key = key or FISH_KEY.read_text(encoding="utf-8-sig").strip()
    r = requests.post(FISH_URL, headers={"Authorization": f"Bearer {key}", "model": model}, stream=True, timeout=(15, 120),
                      json={"text": text, "reference_id": voice, "format": "mp3"})
    if r.status_code in (400, 401, 402, 404, 422):  # mengulang tidak akan membantu
        arti = {401: "API key salah", 402: "saldo habis"}.get(r.status_code, "permintaan ditolak")
        sys.exit(f"GAGAL: Fish Audio {r.status_code} ({arti}): {r.text[:300]}")
    r.raise_for_status()
    audio, chunks = b"", {}
    for line in r.iter_lines():
        if line.startswith(b"data:"):
            ev = json.loads(line[5:])
            audio += base64.b64decode(ev.get("audio_base64") or "")
            if ev.get("alignment"):  # tiap snapshot menggantikan yang lama untuk chunk yang sama
                chunks[ev["chunk_seq"]] = (ev["chunk_audio_offset_sec"], ev["alignment"]["segments"])
    mp3.write_bytes(audio)
    words, in_tag = [], False
    for _, (off, segs) in sorted(chunks.items()):
        for g in segs:
            w = g["text"].strip()
            tag = in_tag or w.startswith("[")  # arahan emosi seperti [excited] tidak ikut jadi subtitle
            in_tag = tag and "]" not in w
            if w and not tag:
                words.append({"w": w, "s": g["start"] + off, "e": g["end"] + off})
    return words


def speed_up(src, t0, dur, words, speed, out):
    """Persingkat narasi `speed` kali tanpa kesan ngebut: jeda dipangkas dulu, sisanya baru dipercepat."""
    log = run(["ffmpeg", "-hide_banner", "-ss", t0, "-t", dur, "-i", src, "-af", "silencedetect=n=-35dB:d=0.14",
               "-f", "null", "-"]).stderr
    starts = [max(0, float(x)) for x in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    pauses = [(a + 0.05, b - 0.05) for a, b in zip(starts, ends + [dur]) if b - a > 0.14]
    need, total = dur - dur / speed, sum(b - a for a, b in pauses)
    part = min(1, need / total) if total else 0
    cuts = [(a, a + (b - a) * part) for a, b in pauses]
    tempo = (dur - total * part) / (dur / speed)
    # atrim + concat, bukan aselect: hasil aselect berbeda antarversi ffmpeg dan membuat subtitle meleset
    edges = [0, *(x for cut in cuts for x in cut), dur]
    keep = [(a, b) for a, b in zip(edges[::2], edges[1::2]) if b - a > 0.001]
    graph = "".join(f"[0:a]atrim={a:.4f}:{b:.4f},asetpts=PTS-STARTPTS,aresample=48000[k{i}];" for i, (a, b) in enumerate(keep))
    graph += "".join(f"[k{i}]" for i in range(len(keep)))
    graph += f"concat=n={len(keep)}:v=0:a=1,rubberband=tempo={tempo:.5f}:pitch=0.97:formant=preserved[a]"
    run(["ffmpeg", "-v", "error", "-y", "-ss", t0, "-t", dur, "-i", src, "-filter_complex", graph, "-map", "[a]", out])

    def at(t):
        return (t - sum(min(max(t - a, 0), b - a) for a, b in cuts)) / tempo
    print(f"suara x{speed}: jeda dipangkas {total * part:.2f} dtk, ucapan dipercepat x{tempo:.2f}", flush=True)
    return out, 0, dur / speed, [{"w": w["w"], "s": at(w["s"]), "e": at(w["e"])} for w in words]


def tts(text, plan, work):
    """-> (mp3, awal, durasi, kata). Hening di awal/akhir dibuang; hasil disimpan agar render ulang cepat."""
    voice = plan.get("voice", FISH_VOICE)
    edge = voice.endswith("Neural")  # nama suara edge-tts, mis. id-ID-ArdiNeural
    opt = plan.get("rate", "+18%") if edge else plan.get("tts_model", "s3-pro-free")
    key = hashlib.sha1(f"{voice}|{opt}|{text}".encode()).hexdigest()[:12]
    mp3, meta = work / f"vo_{key}.mp3", work / f"vo_{key}.json"
    if not meta.exists():
        for wait in (3, 8, 20, None):  # layanan ini kadang memutus koneksi sesaat
            try:
                words = asyncio.run(_edge(text, voice, opt, mp3)) if edge else _fish(text, voice, opt, mp3)
                break
            except Exception as e:
                if wait is None:
                    sys.exit(f"GAGAL membuat suara AI (cek internet / nama voice): {e}")
                time.sleep(wait)
        if not words:
            sys.exit(f"GAGAL: suara AI kosong untuk teks: {text!r}")
        meta.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    words = json.loads(meta.read_text(encoding="utf-8"))
    t0 = max(0, words[0]["s"] - 0.05)
    words = [{"w": w["w"], "s": w["s"] - t0, "e": w["e"] - t0} for w in words]
    dur, speed = words[-1]["e"] + 0.15, plan.get("speed", 1 if edge else 1.2)
    return speed_up(mp3, t0, dur, words, speed, work / f"vo_{key}_cepat.wav") if speed != 1 else (mp3, t0, dur, words)


# ---------- subtitle ----------
def dialog_words(text, spoken, start, end):
    """Kata subtitle dialog, relatif ke awal potongan. `text` = koreksi ejaan dari transkrip."""
    spoken = [{"w": w["w"], "s": max(w["s"], start) - start, "e": min(w["e"], end) - start}
              for w in spoken if start <= (w["s"] + w["e"]) / 2 < end]
    if text is None:
        return spoken
    fixed = text.split()
    if len(fixed) == len(spoken):
        return [{**s, "w": f} for f, s in zip(fixed, spoken)]
    # Jumlah kata berbeda: sebar menurut panjang kata di rentang ucapan.
    a, b = (spoken[0]["s"], spoken[-1]["e"]) if spoken else (0, end - start)
    total, out = sum(len(f) + 1 for f in fixed), []
    for f in fixed:
        d = (b - a) * (len(f) + 1) / total
        s = out[-1]["e"] if out else a
        out.append({"w": f, "s": s, "e": s + d})
    return out


def check_speech(i, seg, spoken, dur):
    """Kreator harus selesai bicara sebelum narasi masuk, dan narasi tidak boleh menimpa ucapannya."""
    if seg.get("force") or seg["type"] == "cover":
        return
    start, end = seg["start"], seg["start"] + dur
    if seg["type"] == "dialog":
        cut = [w for w in spoken if w["s"] < end < w["e"] - 0.05 or end <= w["s"] < end + 0.4]
        if cut:
            lanjut = " ".join(w["w"] for w in spoken if cut[0]["s"] <= w["s"] < end + 4)
            sys.exit(f"GAGAL: segmen {i} berhenti di {end:.2f} saat kreator belum selesai bicara: \"{lanjut}\". "
                     "Majukan/mundurkan 'end' ke jeda bicara.")
    elif over := [w for w in spoken if w["e"] > start + 0.1 and w["s"] < end - 0.1]:
        sys.exit(f"GAGAL: narasi segmen {i} ({start:.1f}-{end:.1f}) menimpa ucapan kreator di {over[0]['s']:.1f}: "
                 f"\"{' '.join(w['w'] for w in over[:8])}\". Pilih 'start' di bagian tanpa ucapan.")


def write_ass(path, words, dur, y, highlight=()):
    ts = lambda t: f"{int(t // 3600)}:{int(t // 60) % 60:02}:{t % 60:05.2f}"
    family, style = ImageFont.truetype(str(font_file("subtitle.ttf", "ariblk.ttf")), 20).getname()
    if style != "Regular":  # libass mencari nama lengkap, mis. "Arial Black"
        family += f" {style}"
    bare = lambda x: re.sub(r"\W", "", x).lower()
    marked = {bare(h) for h in highlight}
    rows = []
    for i, w in enumerate(words):
        nxt = words[i + 1]["s"] if i + 1 < len(words) else dur
        end = min(nxt, w["e"] + 0.5, dur)
        text = re.sub(r"[{}\\]", "", w["w"]).strip(".,")
        if text and end > w["s"]:
            color = r"{\c&H00E1FF&}" if bare(text) in marked else ""  # kuning (urutan BGR)
            pop = r"{\an5\pos(540,%d)\fscx75\fscy75\t(0,80,\fscx108\fscy108)\t(80,140,\fscx100\fscy100)}" % y
            rows.append(f"Dialogue: 0,{ts(w['s'])},{ts(end)},S,,0,0,0,,{pop}{color}{text}")
    path.write_text(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: S,{family},84,&H00FFFFFF,&H00000000,&H80000000,0,1,8,4,5,40,40,40

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(rows) + "\n", encoding="utf-8")


# ---------- cover ----------
def cover_image(c, src, base, work):
    frame = work / "cover_frame.png"
    run(["ffmpeg", "-v", "error", "-y", "-ss", c["frame"], "-i", src, "-frames:v", "1", frame])
    im = Image.open(frame).convert("RGB")
    if c.get("crop"):
        x, y, w, h = c["crop"]
        im = im.crop((int(x * im.width), int(y * im.height), int((x + w) * im.width), int((y + h) * im.height)))

    def fill(img, w, h, fx=0.5):
        s = max(w / img.width, h / img.height)
        img = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
        x = int((img.width - w) * fx)
        y = (img.height - h) // 2
        return img.crop((x, y, x + w, y + h))

    bg = ImageEnhance.Brightness(fill(im, W, H).filter(ImageFilter.GaussianBlur(40))).enhance(0.45)
    if c.get("people"):  # PNG transparan, kiri ke kanan
        n = len(c["people"])
        for i, f in enumerate(c["people"]):
            p = Image.open(base / f).convert("RGBA")
            p = p.crop(p.getbbox())
            s = min(1130 / p.height, W * (1.0 if n == 1 else 1.3 / n) / p.width)
            p = p.resize((int(p.width * s), int(p.height * s)), Image.LANCZOS)
            bg.paste(p, (int(W * (i + 0.5) / n - p.width / 2), 1400 - p.height), p)
    else:
        bg.paste(fill(im, W, 1130, c.get("focus", 0.5)), (0, 270))

    d = ImageDraw.Draw(bg)
    tf = str(font_file("title.ttf", "impact.ttf"))
    y = 1300
    colors = [((255, 40, 40), (200, 0, 0)), ((255, 225, 0), (255, 120, 0)), ((255, 255, 255), (215, 215, 215))]
    for line, (top, bot), maxh in zip(c["title"], colors, (105, 150, 95)):
        size = maxh
        while (font := ImageFont.truetype(tf, size)).getlength(line) > W - 100 and size > 20:
            size -= 2
        d.text((W / 2, y), line, font=font, anchor="mt", fill="black", stroke_width=12, stroke_fill="black")
        mask = Image.new("L", (W, H))
        ImageDraw.Draw(mask).text((W / 2, y), line, font=font, anchor="mt", fill=255)
        grad = Image.new("RGB", (1, 2))
        grad.putpixel((0, 0), top)
        grad.putpixel((0, 1), bot)
        box = mask.getbbox()
        bg.paste(grad.resize((W, box[3] - box[1]), Image.BILINEAR), (0, box[1]), mask.crop((0, box[1], W, box[3])))
        y = box[3] + 28
    if c.get("label"):
        x = int(W * c.get("label_x", 0.5))
        d.text((x, 150), c["label"], font=ImageFont.truetype(tf, 64), anchor="mm", fill="white",
               stroke_width=7, stroke_fill="black")
        d.line([(x, 200), (x, 275)], fill=(230, 0, 0), width=20)
        d.polygon([(x - 38, 265), (x + 38, 265), (x, 325)], fill=(230, 0, 0))
    out = work / "cover.png"
    bg.save(out)
    return out


# ---------- segmen ----------
def dark_gamma(src, start, dur, stack):
    """Gambar gelap (malam, game horor) sulit dilihat di HP: naikkan gamma bila rata-rata kecerahannya rendah."""
    x, y, w, h = stack[0] if stack else (0, 0, 1, 1)
    log = run(["ffmpeg", "-v", "error", "-ss", start, "-t", dur, "-i", src, "-vf",
               f"fps=2,crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},scale=160:-2,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-",
               "-an", "-f", "null", "-"]).stdout
    avg = [float(v) for v in re.findall(r"YAVG=([\d.]+)", log)]
    return 1.35 if avg and sum(avg) / len(avg) < 50 else 1


def layout_filter(seg, plan, info, gamma):
    """Video sumber [0:v] -> [base] 1080x1920 dengan latar blur; juga posisi y subtitle."""
    stack = seg.get("stack", plan.get("stack"))
    lift = f",eq=gamma={gamma}" if gamma != 1 else ""
    bg = f"scale=108:192:force_original_aspect_ratio=increase,crop=108:192,boxblur=8:2,scale={W}:{H},eq=brightness=-0.08"
    if stack:
        crops = [f"crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},scale={W}:810:force_original_aspect_ratio=increase,crop={W}:810"
                 for x, y, w, h in stack]
        return (f"[0:v]split=3[a][b][c];[a]{bg}[bg];[b]{crops[0]}{lift}[t];[c]{crops[1]}[u];"
                f"[bg][t]overlay=0:145[m];[m][u]overlay=0:965[base]"), 1640
    fx = seg.get("focus", plan.get("focus", 0.5))
    ratio = W / 1170
    crop = f"crop='min(iw,ih*{ratio})':'min(ih,iw/{ratio})':'(iw-ow)*{fx}':'(ih-oh)/2',scale={W}:1170{lift}"
    return f"[0:v]split=2[a][b];[a]{bg}[bg];[b]{crop}[f];[bg][f]overlay=0:375[base]", 1480


def prepare_sfx(name, e, start, dur, work):
    """Ambil bagian yang dipakai saja, haluskan ujungnya, dan samakan kerasnya antarefek."""
    end = start + dur
    clean = end >= e["selesai"] - 0.02 or any(abs(end - c) < 0.03 for c in e["potong"])
    fade = 0.04 if clean else min(0.25, dur * 0.3)  # dipotong saat masih berbunyi: dipudarkan, bukan diputus
    cut = (f"aresample=48000,aformat=channel_layouts=stereo,atrim={start:.3f}:{end:.3f},asetpts=PTS-STARTPTS,"
           f"afade=in:d=0.004,afade=out:st={max(0, dur - fade):.3f}:d={fade:.3f}")
    src = sfx.find(name, ASSETS / "sfx")
    log = run(["ffmpeg", "-hide_banner", "-i", src, "-vn", "-af", f"{cut},volumedetect,apad=pad_dur=0.5,ebur128", "-f", "null", "-"]).stderr
    loud = max(float(m) for m in re.findall(r"M:\s*(-?[\d.]+)", log))
    peak = float(re.search(r"max_volume: (-?[\d.]+)", log)[1])
    f = work / f"sfx_{re.sub('[^A-Za-z0-9-]', '_', name)}_{int(start * 100)}_{int(dur * 100)}.wav"
    run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-af", f"{cut},volume={min(-17 - loud, -3 - peak):.2f}dB", "-c:a", "pcm_s16le", f])
    return f


def plan_sfx(plan, timeline, work):
    """Tempatkan efek di klip akhir: hentakannya jatuh di `kena`, dan ekornya dipotong sebelum ucapan berikutnya."""
    total, out = timeline[-1][1], []
    speech = sorted((t0 + w["s"], t0 + w["e"], w["w"]) for t0, _, words in timeline for w in words)
    for i, (seg, (t0, t1, _)) in enumerate(zip(plan["segments"], timeline)):
        cover = seg["type"] == "cover"
        for x in seg.get("sfx", [{"nama": "boom", "at": 0}] if cover and any((ASSETS / "sfx").glob("boom.*")) else []):
            name, when = x["nama"], x.get("kena", x.get("at"))
            if when is None or not 0 <= when < t1 - t0:
                sys.exit(f"GAGAL: segmen {i}: sfx {name} butuh `kena` antara 0 dan {t1 - t0:.1f} dtk (sekarang {when}).")
            e = sfx.analyse(sfx.find(name, ASSETS / "sfx"), ASSETS / "sfx")
            point = t0 + when + (0 if "kena" in x else sfx.anchor(e) - e["mulai"])
            # kata yang sedang diucapkan dianggap selesai: akhir kata di subtitle sering terlambat
            room = next((a for a, _, _ in speech if a > point), total) - point - 0.05
            start, dur = x.get("mulai", e["mulai"]), x.get("dur")
            if dur is None:
                dur = e["selesai"] - start
                if not cover and dur > 0.8 and start + dur > sfx.anchor(e) + room:
                    part = sfx.fit(e, room)
                    if part and "mulai" not in x:
                        start, dur = part
                        print(f"sfx {name}: dipakai {start:.2f}-{start + dur:.2f} dari {e['selesai']:.2f} dtk (jeda {room:.2f} dtk)")
                    elif not part:
                        print(f"PERINGATAN: sfx {name} di segmen {i} tidak muat di jeda {room:.2f} dtk dan ucapannya tidak boleh dipotong. "
                              "Pilih efek lain atau panjangkan jeda.")
            at = point - (sfx.anchor(e) - start)
            if at < 0:
                start, dur, at = start - at, dur + at, 0
            if dur <= 0.02:
                sys.exit(f"GAGAL: segmen {i}: sfx {name}: `mulai`/`dur` tidak menyisakan bunyi.")
            hit = [w for a, b, w in speech if a > point - 0.05 and min(b, at + dur) - a > 0.1]
            if not cover and dur > 0.8 and hit:
                print(f"PERINGATAN: sfx {name} ({dur:.1f} dtk) di segmen {i} menutupi ucapan \"{' '.join(hit[:6])}\". "
                      "Hapus `dur` supaya dipotong otomatis, atau geser ke jeda.")
            out.append((prepare_sfx(name, e, start, dur, work), at, dur, x.get("volume", 1)))
    return out


def render_segment(i, seg, plan, src, info, spoken, base, work):
    fps, kind = info["fps"], seg["type"]
    vo, dur = segment_time(seg, plan, work, fps)
    check_speech(i, seg, spoken, vo[2] if vo else seg["end"] - seg["start"])
    inputs, y = [], 1480
    if kind == "cover":
        inputs += ["-loop", "1", "-framerate", fps, "-t", dur, "-i", cover_image(seg, src, base, work)]
        # menghentak masuk lalu membesar pelan, supaya cover tidak terasa seperti foto diam
        z = "(1+0.12*exp(-14*t)+0.015*t)"
        graph, words = (f"[0:v]scale={W}:{H}:out_color_matrix=bt709:out_range=tv,format=yuv420p,split[c0][c1];"
                        f"[c1]scale=w='2*trunc({W // 2}*{z})':h='2*trunc({H // 2}*{z})':eval=frame[c2];"
                        "[c0][c2]overlay=x='(W-w)/2':y='(H-h)/2':eval=frame[base]"), []
        if dur > 3:
            print(f"PERINGATAN: cover {dur:.1f} dtk, sebaiknya di bawah 3. Pendekkan kalimat hook.")
    else:
        if seg["start"] + dur > info["dur"] + 0.05:
            sys.exit(f"GAGAL: segmen {i} butuh {dur:.1f} dtk mulai {seg['start']}, melewati akhir video ({info['dur']:.1f}).")
        inputs += ["-ss", seg["start"], "-t", dur, "-i", src]
        stack = seg.get("stack", plan.get("stack"))
        graph, y = layout_filter(seg, plan, info, seg.get("gamma", plan.get("gamma")) or dark_gamma(src, seg["start"], dur, stack))
        words = vo[3] if vo else dialog_words(seg.get("text"), spoken, seg["start"], seg["end"])
    n = 1
    if vo:
        inputs += ["-ss", vo[1], "-i", vo[0]]
        vo_i, n = n, n + 1
    last = "base"
    for k, m in enumerate(seg.get("zoom", [])):  # punch-in: seluruh gambar diperbesar ke satu titik
        (cx, cy), sc = m.get("ke", [0.5, 0.72 if stack else 0.5]), m.get("skala", 1.35)
        graph += (f";[{last}]split[p{k}][q{k}];[q{k}]scale=iw*{sc}:-2,crop={W}:{H}:(iw-ow)*{cx}:(ih-oh)*{cy}[r{k}];"
                  f"[p{k}][r{k}]overlay=enable='between(t,{m['at']},{m['at'] + m.get('dur', 1.2)})'[zo{k}]")
        last = f"zo{k}"
    for m in seg.get("memes", []):
        f, md = base / m["file"], m.get("dur", 1.2)
        loop = ["-loop", "1"] if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") else ["-stream_loop", "-1"]
        inputs += [*loop, "-t", md, "-i", f]
        graph += (f";[{n}:v]scale=600:600:force_original_aspect_ratio=decrease,format=rgba,fps={fps},"
                  f"fade=in:st=0:d=0.12:alpha=1,fade=out:st={max(0, md - 0.15)}:d=0.15:alpha=1,"
                  f"setpts=PTS+{m['at']}/TB[k{n}];[{last}][k{n}]overlay=(W-w)/2:{m.get('y', 960)}-h/2:eof_action=pass[o{n}]")
        last, n = f"o{n}", n + 1
    write_ass(work / f"seg{i}.ass", words, dur, y, plan.get("sorot", []))
    graph += (f";[{last}]ass=seg{i}.ass:fontsdir=fonts,fps={fps},setsar=1,format=yuv420p,"
              # tag seragam: metadata warna yang berubah antarsegmen membuat sebagian pemutar/filter mulai ulang
              "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709[v]")
    norm = "loudnorm=I=-16:TP=-2,aresample=48000,aformat=channel_layouts=stereo"
    has_src = info["audio"] and kind != "cover"
    if vo and has_src:
        graph += f";[{vo_i}:a]{norm}[n];[0:a]{norm},volume={seg.get('bg', 0.12)}[s];[n][s]amix=2:duration=longest:normalize=0,apad[au]"
    elif vo:
        graph += f";[{vo_i}:a]{norm},apad[au]"
    elif has_src:
        graph += f";[0:a]{norm},apad[au]"
    else:
        graph += ";anullsrc=r=48000:cl=stereo[au]"
    out = work / f"seg{i}.mkv"
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "[v]", "-map", "[au]", "-t", dur,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "pcm_s16le", out], cwd=work)
    print(f"segmen {i} ({kind}) {dur:.1f} dtk", flush=True)
    return out


def loudness(path):
    log = run(["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af", "ebur128", "-f", "null", "-"]).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])


def find_bgm(plan, base):
    """`bgm`: nama file di assets/bgm atau path relatif ke plan; "" = tanpa musik; kosong = file pertama di assets/bgm."""
    name = plan.get("bgm")
    if name is None:
        files = sorted(f for f in (ASSETS / "bgm").glob("*") if f.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg", ".flac"))
        return files[0] if files else None
    if not name:
        return None
    for f in (base / name, ASSETS / "bgm" / name):
        if f.exists():
            return f
    sys.exit(f"GAGAL: backsound tidak ada: {name}")


def music_start(bgm):
    """Detik saat musik mulai berisi, agar intro pelan tidak membuat cover terasa kosong."""
    log = run(["ffmpeg", "-hide_banner", "-t", "30", "-i", bgm, "-vn", "-af", "ebur128", "-f", "null", "-"]).stderr
    level = [(float(t), float(m)) for t, m in re.findall(r"t:\s*([\d.]+)\s.*?M:\s*(-?[\d.]+)", log)]
    # angka M adalah rata-rata 0,4 dtk ke belakang
    target = loudness(bgm) - 6
    return next((max(0, t - 0.4) for t, m in level if m > target), 0)


def mix_audio(video, bgm, effects, plan, dialogs, out):
    """Tambahkan musik (turun `bgm_turun` dB saat giliran kreator) dan efek suara, tanpa render ulang gambar."""
    total = probe(video)["dur"]
    inputs, graph, names = ["-i", video], "", "[0:a]"
    if bgm:
        gain = plan.get("bgm_lufs", -22) - loudness(bgm)
        skip = plan["bgm_mulai"] if "bgm_mulai" in plan else music_start(bgm)
        low = 10 ** (-plan.get("bgm_turun", 3) / 20)
        # turun 0,3 dtk sebelum kreator mulai, naik lagi 0,3 dtk setelah selesai
        ramps = "+".join(f"clip(min((t-{a - 0.3:.3f})/0.3,({b + 0.3:.3f}-t)/0.3),0,1)" for a, b in dialogs) or "0"
        inputs += ["-stream_loop", "-1", "-i", bgm]
        graph += (f"[1:a]atrim=start={skip:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,volume={gain:.2f}dB,"
                  f"volume='1-{1 - low:.4f}*min(1,{ramps})':eval=frame,atrim=0:{total:.3f},"
                  f"afade=in:d=0.3,afade=out:st={max(0, total - 1):.3f}:d=1[m];")
        names += "[m]"
    for k, (f, at, dur, vol) in enumerate(effects):
        graph += (f"[{inputs.count('-i')}:a]aresample=48000,volume={vol},"
                  f"adelay={int(at * 1000)}:all=1[fx{k}];")
        inputs += ["-i", f]
        names += f"[fx{k}]"
    graph += f"{names}amix={names.count('[')}:duration=first:normalize=0,alimiter=limit=0.84:level=0[a]"
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph,
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])


def segment_time(seg, plan, work, fps):
    vo = tts(seg["text"], plan, work) if seg["type"] in ("cover", "vo") else None
    return vo, math.ceil((vo[2] if vo else seg["end"] - seg["start"]) * fps) / fps


def validate(plan, base):
    segs = plan.get("segments") or sys.exit("GAGAL: 'segments' kosong.")
    for i, s in enumerate(segs):
        need = {"cover": ("text", "title", "frame"), "vo": ("text", "start"), "dialog": ("start", "end")}.get(s.get("type"))
        if not need:
            sys.exit(f"GAGAL: segmen {i}: type harus cover, vo, atau dialog.")
        if miss := [k for k in need if k not in s]:
            sys.exit(f"GAGAL: segmen {i} ({s['type']}) kurang: {', '.join(miss)}")
        src = base / s.get("source", plan["source"])
        if not src.exists():
            sys.exit(f"GAGAL: segmen {i}: video tidak ada: {src}")
        info = probe(src)
        if s["type"] == "dialog" and not 0 <= s["start"] < s["end"] <= info["dur"] + 0.05:
            sys.exit(f"GAGAL: segmen {i}: rentang {s['start']}-{s['end']} di luar video ({info['dur']:.1f} dtk).")
        for f in [m["file"] for m in s.get("memes", [])] + s.get("people", []):
            if not (base / f).exists():
                sys.exit(f"GAGAL: segmen {i}: file tidak ada: {base / f}")


def main(plan_path, only_audio=False):
    plan_path = Path(plan_path).resolve()
    base, plan = plan_path.parent, json.loads(plan_path.read_text(encoding="utf-8"))
    out = base / plan["output"]
    validate(plan, base)
    sources = [base / s.get("source", plan["source"]) for s in plan["segments"]]
    if out.resolve() in [s.resolve() for s in sources]:
        sys.exit("GAGAL: output sama dengan video sumber.")
    fps = max(probe(s)["fps"] for s in sources)  # semua segmen harus sama agar bisa disambung
    work = base / f"_{plan_path.stem}"
    (work / "fonts").mkdir(parents=True, exist_ok=True)
    shutil.copytree(ASSETS / "fonts", work / "fonts", dirs_exist_ok=True)
    bgm, voice = find_bgm(plan, base), work / "tanpa_bgm.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    if only_audio and not voice.exists():
        sys.exit("GAGAL: --audio hanya bisa setelah render biasa.")
    speech = load_speech(plan, base)
    timeline, t = [], 0
    for s, spoken in zip(plan["segments"], speech):
        vo, d = segment_time(s, plan, work, fps)
        timeline.append((t, t + d, vo[3] if vo else dialog_words(None, spoken, s["start"], s["end"])))
        t += d
    effects = plan_sfx(plan, timeline, work)  # sebelum render yang lama, supaya salah nama ketahuan duluan
    if not only_audio:
        render_all(plan, base, sources, speech, fps, work, voice)
    dialogs = [(a, b) for s, (a, b, _) in zip(plan["segments"], timeline) if s["type"] == "dialog"]
    mix_audio(voice, bgm, effects, plan, dialogs, out)
    print(f"backsound: {bgm.name if bgm else '-'} | sfx: " + (", ".join(f"{f.stem[4:].rsplit('_', 2)[0]} @{at:.2f}" for f, at, *_ in effects) or "-"))
    report(out)


def load_speech(plan, base):
    files = [s.get("words", plan.get("words")) for s in plan["segments"]]
    speech = [json.loads((base / f).read_text(encoding="utf-8")) if f else [] for f in files]
    for i, (s, spoken) in enumerate(zip(plan["segments"], speech)):  # semua dialog dicek sebelum render yang lama
        if s["type"] == "dialog":
            check_speech(i, s, spoken, s["end"] - s["start"])
    return speech


def render_all(plan, base, sources, speech, fps, work, voice):
    parts = []
    for i, (s, src, spoken) in enumerate(zip(plan["segments"], sources, speech)):
        parts.append(render_segment(i, s, plan, src, {**probe(src), "fps": fps}, spoken, base, work))
    (work / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", "list.txt", "-c:v", "copy",
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000", "-c:a", "aac", "-b:a", "192k",
         voice], cwd=work)
    for p in parts:
        p.unlink()


def report(out):
    r, lufs = probe(out), loudness(out)
    print(f"SELESAI {out}\n{r['w']}x{r['h']} {r['fps']}fps {r['dur']:.1f} dtk {lufs} LUFS")
    if not 20 <= r["dur"] <= 45:
        print("PERINGATAN: durasi di luar 20-45 detik.")
    if abs(lufs + 14) > 2:
        print("PERINGATAN: volume jauh dari -14 LUFS.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1], "--audio" in sys.argv)  # --audio: hanya campur ulang musik dan efek suara, tanpa render video
