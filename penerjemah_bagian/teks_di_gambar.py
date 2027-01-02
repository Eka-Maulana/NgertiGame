# Bagian dari penerjemah.py (teks_di_gambar). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# TEKS DI GAMBAR: Gemini Vision menemukan tulisan -> dihapus -> diganti terjemahan
# ==========================================================
GBR_AI_FOLDER = re.compile(r"(?i)(^|/)(titles?\d*|pictures?|system|gui|ui|menu|logo|title|cg|bgimage|image|images|"
                           r"ev|event|tutorial|help|manual|button|btn|text|banner|interface)(/|$)")
GBR_AI_LEWATI = re.compile(r"(?i)(^|/)(characters?|faces?|sv_actors|sv_enemies|enemies|tilesets?|parallaxes|"
                           r"animations?|battlebacks\d*|fgimage|chara|sprites?|effects?|particles?)(/|$)")
FONT_GAMBAR = ("/system/fonts/Roboto-Bold.ttf", "/system/fonts/NotoSans-Bold.ttf", "/system/fonts/Roboto-Regular.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
               "C:/Windows/Fonts/arialbd.ttf", "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf")

PROMPT_GAMBAR = """Gambar ini berasal dari sebuah game. Temukan SEMUA tulisan yang dibaca pemain (judul, tombol, papan, catatan, menu).
Abaikan tulisan yang hanya hiasan tak terbaca, angka saja, atau logo perusahaan.
Terjemahkan setiap tulisan ke {tujuan} yang alami dan PENDEK (harus muat di tempat aslinya).{istilah}
Balas HANYA JSON berupa daftar, satu objek per blok tulisan:
[{{"box_2d": [ymin, xmin, ymax, xmax], "teks": "tulisan asli", "terjemahan": "terjemahan", "warna": "#rrggbb", "tepi": "#rrggbb atau kosong", "tebal": true, "arah": "mendatar"}}]
box_2d memakai skala 0-1000 dan harus mengurung tulisan itu saja. "warna" = warna huruf, "tepi" = warna garis tepi huruf bila ada.
"arah" = "menurun" bila tulisan asli ditulis vertikal dari atas ke bawah (gaya Jepang), selain itu "mendatar".
Satu kata/frasa yang hurufnya ditumpuk ke bawah tetap SATU blok (bukan satu blok per huruf). Tulisan yang terpisah
(tombol/label berbeda, baris menu berbeda) adalah blok terpisah: jangan digabung jadi satu kalimat.
Gambar kecil atau sempit (mis. tombol menu): terjemahan sesingkat mungkin, cukup 1-2 kata.
Bila tidak ada tulisan, balas []."""


def _font_gambar(ukuran):
    from PIL import ImageFont
    for p in ([SET.get("font_gambar")] if SET.get("font_gambar") else []) + list(FONT_GAMBAR):
        if p and os.path.exists(p):
            try:
                return ImageFont.truetype(p, ukuran)
            except Exception:
                catat_galat_diam()
    try:
        return ImageFont.load_default(size=ukuran)
    except TypeError:
        return ImageFont.load_default()


def _warna(h, cadang):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(h or "").strip())
    if not m:
        return cadang
    v = int(m.group(1), 16)
    return (v >> 16 & 255, v >> 8 & 255, v & 255)


def _kontras(c):
    return (0, 0, 0) if (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) > 140 else (255, 255, 255)


def _bungkus_px(draw, teks, font, lebar):
    baris = []
    for par in teks.split("\n"):
        kini = ""
        for kata in par.split(" "):
            coba = (kini + " " + kata).strip()
            if not kini or draw.textlength(coba, font=font) <= lebar:
                kini = coba
            else:
                baris.append(kini)
                kini = kata
        baris.append(kini)
    return baris


ARAH_TULISAN = {"mendatar": "Mendatar", "putar": "Mendatar diputar (dibaca dari atas)", "menurun": "Menurun (huruf ditumpuk)"}


def _kotak_px(b, ukuran):
    """box_2d (0-1000) -> (lebar, tinggi) piksel, atau None."""
    try:
        y0, x0, y1, x1 = [float(v) for v in b["box_2d"]][:4]
        W, H = [float(v) for v in ukuran][:2]
    except Exception:
        return None
    return abs(x1 - x0) * W / 1000.0, abs(y1 - y0) * H / 1000.0


def arah_bawaan(b, ukuran=None):
    """Arah tulisan terjemahan bila belum dipilih sendiri. Kotak biasa -> mendatar. Kotak tinggi-sempit (tombol menu
    vertikal, tulisan Jepang menurun) -> menurun (huruf ditumpuk seperti aslinya) bila hurufnya tetap cukup besar,
    kalau terlalu panjang diputar 90 derajat. Dulu selalu mendatar: di tombol 50x200 hasilnya huruf kecil bertumpuk
    beberapa baris dan berantakan."""
    uk = _kotak_px(b, ukuran) if ukuran else None
    if not uk or uk[0] <= 0 or uk[1] < 2.2 * uk[0]:
        return "mendatar"
    w, h = uk
    tl = str(b.get("terjemahan") or b.get("teks") or "").strip()
    if not tl:
        return "menurun"
    baris = float(len(tl.replace("\n", " ")))           # huruf + celah antar kata
    uk_tumpuk = min(0.8 * w, h / (baris * 1.05))
    uk_putar = min(0.85 * w, 0.95 * h / (0.62 * len(tl)))
    return "menurun" if uk_tumpuk >= max(10.0, 0.45 * uk_putar) else "putar"     # ditumpuk selama huruf tetap terbaca


def arah_efektif(b, ukuran=None):
    """Arah yang dipakai saat menggambar: pilihan pengguna atau arah yang sudah ditetapkan saat pindai/edit menang.
    Hasil pindai lama (selalu 'mendatar', tanpa penanda tetap) diperiksa ulang dari bentuk kotaknya. Dulu arah
    'mendatar' dihitung ulang tiap kali digambar dari panjang terjemahan, jadi tulisan bisa tiba-tiba menurun/diputar
    sendiri setelah terjemahannya diubah."""
    a = b.get("arah") or "mendatar"
    if b.get("arah_dipilih") or b.get("arah_tetap") or a != "mendatar":
        return a
    return arah_bawaan(b, ukuran)


BARIS_TULISAN = {"otomatis": "Otomatis", "satu": "Satu baris", "bungkus": "Bungkus"}


def _teks_pas(d, tl, lw, lh, satu_boleh=True, mode="otomatis"):
    """Cari ukuran huruf terbesar agar tl muat di kotak lw x lh. -> (font, baris, tinggi_baris, jarak, total)
    mode: otomatis (kotak lebar: satu baris dulu), satu (selalu satu baris, huruf mengecil), bungkus (selalu boleh
    pindah baris)."""
    uk = max(8, int(lh * 0.85))
    if mode == "satu":
        tl = tl.replace("\n", " ")
        satu = True
    elif mode == "bungkus":
        satu = False
    else:
        satu = satu_boleh and "\n" not in tl and lw > 3 * lh                # kotak lebar: utamakan satu baris
    while True:
        f = _font_gambar(uk)
        baris = [tl] if satu else _bungkus_px(d, tl, f, lw)
        if mode != "satu" and satu and d.textlength(tl, font=f) > lw and uk <= max(8, int(lh * 0.5)):
            satu = False                                      # terlalu kecil bila satu baris: boleh dibungkus
            uk = max(8, int(lh * 0.85))
            continue
        tinggi_b = (f.getbbox("Ag")[3] - f.getbbox("Ag")[1]) if hasattr(f, "getbbox") else uk
        jarak = int(tinggi_b * 1.2)
        total = jarak * (len(baris) - 1) + tinggi_b
        if uk <= 8 or (total <= lh and all(d.textlength(x, font=f) <= lw for x in baris)):
            return f, baris, tinggi_b, jarak, total, uk
        uk -= 1


def _lapis_mendatar(lebar, tinggi, tl, warna, tepi, mode="otomatis"):
    """Lapisan transparan lebar x tinggi berisi tl mendatar, di tengah."""
    from PIL import Image, ImageDraw
    lap = Image.new("RGBA", (max(1, lebar), max(1, tinggi)), (0, 0, 0, 0))
    d = ImageDraw.Draw(lap)
    lw, lh = lebar - 2, tinggi - 2
    f, baris, _tb, jarak, total, uk = _teks_pas(d, tl, lw, lh, mode=mode)
    y = (tinggi - total) // 2 - (f.getbbox("Ag")[1] if hasattr(f, "getbbox") else 0)
    sw = max(1, uk // 12) if tepi else 0
    for x in baris:
        w = d.textlength(x, font=f)
        d.text(((lebar - w) / 2, y), x, font=f, fill=warna + (255,), stroke_width=sw,
               stroke_fill=(tepi + (255,)) if tepi else None)
        y += jarak
    return lap


def _menurun_satu_kolom(d, kata, lebar, tinggi):
    """Huruf Latin satu kolom, kata dipisah celah setengah huruf. -> (ukuran, font) terbesar yang muat."""
    n_huruf = sum(len(k) for k in kata)
    uk = max(8, min(lebar, tinggi))
    while True:
        f = _font_gambar(uk)
        tinggi_h = int(uk * 1.05)
        lebar_h = max(d.textlength(c, font=f) for k in kata for c in k)
        if uk <= 8 or (lebar_h * 1.1 <= lebar and n_huruf * tinggi_h + (len(kata) - 1) * tinggi_h * 0.5 <= tinggi):
            return uk, f
        uk -= 1


def _lapis_menurun(lebar, tinggi, tl, warna, tepi):
    """Huruf ditumpuk dari atas ke bawah. Huruf Latin (DARI AWAL): satu kolom, kata dipisah celah, selama hurufnya
    tetap cukup besar; kalau tidak, satu kolom per kata dari kiri ke kanan. Huruf Jepang/CJK: kolom kanan ke kiri."""
    from PIL import Image, ImageDraw
    lap = Image.new("RGBA", (max(1, lebar), max(1, tinggi)), (0, 0, 0, 0))
    d = ImageDraw.Draw(lap)
    kata = [k for k in tl.replace("\n", " ").split(" ") if k] or [tl]
    latin = not re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", tl)
    if latin:
        uk1, f1 = _menurun_satu_kolom(d, kata, lebar, tinggi)
        if len(kata) == 1 or uk1 >= max(10, 0.3 * lebar):
            sw = max(1, uk1 // 12) if tepi else 0
            tinggi_h = int(uk1 * 1.05)
            total = sum(len(k) for k in kata) * tinggi_h + (len(kata) - 1) * tinggi_h * 0.5
            y = (tinggi - total) / 2
            for n, k in enumerate(kata):
                if n:
                    y += tinggi_h * 0.5
                for c in k:
                    w = d.textlength(c, font=f1)
                    d.text(((lebar - w) / 2, y), c, font=f1, fill=warna + (255,), stroke_width=sw,
                           stroke_fill=(tepi + (255,)) if tepi else None)
                    y += tinggi_h
            return lap
    uk = max(8, min(lebar, tinggi))
    while True:
        f = _font_gambar(uk)
        tinggi_h = int(uk * 1.05)
        lebar_h = max(d.textlength(c, font=f) for k in kata for c in k)
        maks_baris = max(1, tinggi // max(1, tinggi_h))
        kolom = []
        for k in kata:                                   # kata panjang dipecah ke beberapa kolom
            for i in range(0, len(k), maks_baris):
                kolom.append(k[i:i + maks_baris])
        lebar_k = lebar_h * 1.25
        if uk <= 8 or (len(kolom) * lebar_k <= lebar and max(len(k) for k in kolom) * tinggi_h <= tinggi):
            break
        uk -= 1
    sw = max(1, uk // 12) if tepi else 0
    total_w = len(kolom) * lebar_k
    x_kanan = (lebar + total_w) / 2
    for i, k in enumerate(kolom):
        cx = (x_kanan - total_w + lebar_k * (i + 0.5)) if latin else x_kanan - lebar_k * (i + 0.5)
        y = (tinggi - len(k) * tinggi_h) / 2
        for c in k:
            w = d.textlength(c, font=f)
            d.text((cx - w / 2, y), c, font=f, fill=warna + (255,), stroke_width=sw,
                   stroke_fill=(tepi + (255,)) if tepi else None)
            y += tinggi_h
    return lap


SKALA_HURUF = (50, 200)    # ukuran huruf yang bisa dipilih di editor, persen dari ukuran otomatis


def skala_huruf(b):
    """Ukuran huruf pilihan pengguna (persen dari otomatis), 100 bila belum dipilih."""
    try:
        v = int(round(float(b.get("skala") or 100)))
    except (TypeError, ValueError):
        return 100
    return max(SKALA_HURUF[0], min(SKALA_HURUF[1], v))


def _kotak_skala(kotak, skala=100):
    """Kotak yang diperbesar/diperkecil dari titik tengahnya (ukuran huruf pilihan pengguna)."""
    x0, y0, x1, y1 = kotak
    if skala == 100:
        return kotak
    f = skala / 100.0
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    w2, h2 = max(4, int((x1 - x0) * f)), max(4, int((y1 - y0) * f))
    x0, y0 = int(round(cx - w2 / 2.0)), int(round(cy - h2 / 2.0))
    return x0, y0, x0 + w2, y0 + h2


def _gambar_teks(kerja, kotak, tl, warna, tepi, arah="mendatar", skala=100, mode="otomatis"):
    """skala != 100: tulisan digambar pada kotak yang diperbesar/diperkecil dari titik tengah kotak asli, jadi huruf
    ikut membesar/mengecil (boleh melewati kotak tulisan asli, terpotong di tepi gambar)."""
    x0, y0, x1, y1 = _kotak_skala(kotak, skala)
    lebar, tinggi = x1 - x0, y1 - y0
    if arah == "putar":
        lap = _lapis_mendatar(tinggi, lebar, tl, warna, tepi, mode).rotate(-90, expand=True)
    elif arah == "menurun":
        lap = _lapis_menurun(lebar, tinggi, tl, warna, tepi)
    else:
        lap = _lapis_mendatar(lebar, tinggi, tl, warna, tepi, mode)
    W, H = kerja.size
    sx, sy = max(0, -x0), max(0, -y0)
    if sx >= lap.width or sy >= lap.height or x0 >= W or y0 >= H:
        return
    kerja.alpha_composite(lap, (max(0, x0), max(0, y0)), (sx, sy))


def gambar_tulis_ulang(im, blok):
    """Hapus tulisan asli di setiap kotak lalu gambar terjemahannya. im: PIL Image -> Image baru (mode sama)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageStat
    mode = im.mode
    kerja = im.convert("RGBA")
    W, H = kerja.size
    for b in blok:
        try:
            y0, x0, y1, x1 = [float(v) for v in b["box_2d"]]
        except Exception:
            continue
        tl = str(b.get("terjemahan") or "").strip()
        if not tl or b.get("aktif") is False:
            continue
        x0, x1 = sorted((int(x0 * W / 1000), int(x1 * W / 1000)))
        y0, y1 = sorted((int(y0 * H / 1000), int(y1 * H / 1000)))
        pad = max(2, (y1 - y0) // 10)
        x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
        if x1 - x0 < 4 or y1 - y0 < 4:
            continue
        kotak_teks = (x0, y0, x1, y1)
        sk = skala_huruf(b)
        if sk > 100:                                  # huruf diperbesar: latar ikut melebar sampai menutup tulisannya
            ex0, ey0, ex1, ey1 = _kotak_skala(kotak_teks, sk)
            x0, y0, x1, y1 = max(0, min(x0, ex0)), max(0, min(y0, ey0)), min(W, max(x1, ex1)), min(H, max(y1, ey1))
        kotak = (x0, y0, x1, y1)
        reg = kerja.crop(kotak)
        alpha = reg.getchannel("A")
        transparan = sum(1 for a in alpha.getdata() if a < 128) / max(1, reg.width * reg.height)
        latar_pilih = _warna(b.get("latar"), None)
        if latar_pilih:                                                         # warna latar pilihan pengguna: kotak rata
            isi = Image.new("RGBA", reg.size, latar_pilih + (255,))
        elif transparan > 0.3:
            isi = Image.new("RGBA", reg.size, (0, 0, 0, 0))                       # tulisan di atas latar transparan
        else:
            # cincin di luar kotak = warna latar; seragam -> isi rata, ramai -> kaburkan
            luar = kerja.crop((max(0, x0 - 4), max(0, y0 - 4), min(W, x1 + 4), min(H, y1 + 4))).convert("RGB")
            st = ImageStat.Stat(luar)
            if max(st.stddev) < 28:
                isi = Image.new("RGBA", reg.size, tuple(int(v) for v in st.median) + (255,))
            else:
                r = max(4, (y1 - y0) // 2)
                isi = kerja.crop((max(0, x0 - r), max(0, y0 - r), min(W, x1 + r), min(H, y1 + r))).filter(
                    ImageFilter.GaussianBlur(r)).crop((x0 - max(0, x0 - r), y0 - max(0, y0 - r),
                                                       x0 - max(0, x0 - r) + reg.width, y0 - max(0, y0 - r) + reg.height))
            isi.putalpha(alpha)
        kerja.paste(isi, kotak)
        latar = tuple(int(v) for v in ImageStat.Stat(isi.convert("RGB")).median)
        warna = _warna(b.get("warna"), _kontras(latar))
        tepi = _warna(b.get("tepi"), None) if b.get("tepi") else None
        _gambar_teks(kerja, kotak_teks, tl, warna, tepi, arah_efektif(b, (W, H)), sk, b.get("baris") or "otomatis")
    if mode in ("RGBA", "LA", "PA") or (mode == "P" and "transparency" in im.info):
        return kerja
    return kerja.convert("RGB") if mode != "L" else kerja.convert("L")


def _vision_palsu(gambar_bytes):
    """Mode uji: satu blok di tengah gambar."""
    return [{"box_2d": [400, 200, 600, 800], "teks": "テスト", "terjemahan": "Mulai permainan baru", "warna": "#ffffff"}]


GBR_VERSI_HASIL = 2           # hasil pindai "tanpa tulisan" dari versi sebelum ini dipindai lagi otomatis
GBR_MAKS_KELUAR = 8192         # token keluaran pindai gambar (dulu 4096: gambar penuh tulisan terpotong)
_GBR_MODEL = {"id": ""}        # model yang membaca gambar terakhir (untuk memutuskan perlu diulang model lain)


def urai_blok_gambar(teks):
    """Balasan AI pindai gambar -> (daftar blok | None). None = bukan JSON yang bisa dibaca (BUKAN 'tanpa tulisan').
    Balasan terpotong: objek yang sudah lengkap tetap diambil."""
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(teks or "").strip(), flags=re.I)
    if not t:
        return None
    try:
        d = json.loads(t)
        if isinstance(d, dict):
            d = next((v for v in d.values() if isinstance(v, list)), None)
        if isinstance(d, list):
            return [x for x in d if isinstance(x, dict)]
    except ValueError:
        pass
    m = re.search(r"\[.*\]", t, re.S)
    if m:
        try:
            d = json.loads(m.group(0))
            if isinstance(d, list):
                return [x for x in d if isinstance(x, dict)]
        except ValueError:
            pass
    out, dec, i = [], json.JSONDecoder(), t.find("{")
    while i >= 0:                                     # selamatkan objek lengkap dari balasan yang terpotong
        try:
            o, j = dec.raw_decode(t, i)
            if isinstance(o, dict) and "box_2d" in o:
                out.append(o)
            i = t.find("{", j)
        except ValueError:
            i = t.find("{", i + 1)
    return out or None


def _gbr_model_lemah(cid):
    m = (cid or "").split(":", 1)[-1].lower()
    return m.startswith("gemma") or "lite" in m


def panggil_gemini_gambar(gambar_bytes, mime, prompt, kuat=False, tanpa=()):
    """-> (daftar_blok | None, status). Hanya penyedia Gemini (punya kemampuan melihat gambar).
    status: OK | HABIS (tidak ada model yang bisa dipakai lagi) | GAGAL (gambar ini gagal dibaca setelah dicoba ulang) |
    DITOLAK (isi gambarnya ditolak 3 model) | PUTUS (internet terputus terlalu lama).
    kuat=True: hanya model Gemini yang bukan Gemma/lite. tanpa: nama model yang dilewati (sudah mencoba gambar ini dan
    tidak menemukan tulisan), selama masih ada model kuat lain."""
    if os.environ.get("PENERJEMAH_TES"):
        _GBR_MODEL["id"] = "TES"
        return _vision_palsu(gambar_bytes), "OK"
    import base64
    siapkan_kolam()
    kolam = ambil_kolam()
    b64 = base64.b64encode(gambar_bytes).decode("ascii")
    hindari = {"groq", "openrouter"}
    hanya = None
    if kuat:
        hanya = {f"{c['prov']}:{c['model']}" for c in kolam.kombinasi if c["prov"] == "gemini"
                 and c["id"] not in kolam.mati and c["key"] not in kolam.key_mati and not _gbr_model_lemah(c["model"])}
        if not hanya:
            return None, "HABIS"
        lain = {h for h in hanya if h.split(":", 1)[1] not in set(tanpa or ())}
        if lain:
            hanya = lain                              # model kuat lain dulu: model yang sama memberi jawaban yang sama
    # Yang dihitung hanya kiriman yang benar-benar sampai ke AI. Dulu menunggu giliran, batas per menit, dan internet putus
    # ikut dihitung (gambar dicap "gagal" padahal belum pernah dibaca), dan gambar yang isinya ditolak dikirim 12x ke
    # model yang sama, padahal jatah harian model gambar hanya sekitar 20 per key.
    ditolak, gagal, putus, mulai = set(), 0, 0, time.time()
    while gagal < 6:
        if BERHENTI.is_set():
            raise KeyboardInterrupt
        c, tunggu = kolam.pilih(hindari, hanya)
        if c is None:
            if tunggu is None:
                return None, "DITOLAK" if ditolak else "HABIS"
            if time.time() - mulai > 300 or tunggu > 300:
                return None, "PUTUS" if putus else "HABIS"
            BERHENTI.wait(min(tunggu, 5))
            continue
        try:
            JEDA.tunggu()
            m = c["model"].lower()
            cfg = {"temperature": 0.2, "maxOutputTokens": GBR_MAKS_KELUAR, "responseMimeType": "application/json"}
            if "2.5" in m and "pro" not in m:
                cfg["thinkingConfig"] = {"thinkingBudget": 0}
            elif _tingkat_pikir(c):                   # Gemini 3+: berpikir seminimal mungkin agar token tak habis
                cfg["thinkingConfig"] = {"thinkingLevel": _tingkat_pikir(c)}
            payload = {"generationConfig": cfg, "safetySettings": SAFETY,
                       "contents": [{"parts": [{"inline_data": {"mime_type": mime, "data": b64}}, {"text": prompt}]}]}
            if m.startswith("gemma"):
                payload["generationConfig"].pop("responseMimeType", None)
            r = _http.post(f"{BASE_GEMINI}/models/{c['model']}:generateContent", json=payload,
                           headers={"x-goog-api-key": c["key"]}, timeout=120)
        except Exception as ex:
            if "connect" in f"{type(ex).__name__} {ex}".lower() or "network" in str(ex).lower():
                putus += 1                             # internet HP terputus: ditunggu
                if time.time() - mulai > 300:
                    return None, "PUTUS"
                BERHENTI.wait(min(30, 5 * putus))
            else:
                gagal += 1
                kolam.dingin(c, 10)
            continue
        finally:
            kolam.lepas(c)
        putus = 0
        if r.status_code == 200:
            try:
                j = r.json()
            except ValueError:
                gagal += 1
                kolam.dingin(c, 5)
                continue
            catat_pakai(c, (j.get("usageMetadata") or {}).get("totalTokenCount"))
            cands = j.get("candidates") or []
            fr = cands[0].get("finishReason") if cands else None
            teks = "".join(p.get("text", "") for p in ((cands[0].get("content") or {}).get("parts") or [])
                           if not p.get("thought")) if cands else ""
            if (j.get("promptFeedback") or {}).get("blockReason") or fr in GEMINI_BLOK:
                catat_galat(c, "menolak isi gambar")
                ditolak.add(c["model"])               # model ini akan menolak lagi: berikutnya model lain, paling banyak 3
                hindari.add(f"{c['prov']}:{c['model']}")
                if len(ditolak) >= 3:
                    return None, "DITOLAK"
                continue
            data = urai_blok_gambar(teks)
            if data is None or (fr and fr not in ("STOP", "MAX_TOKENS")):
                catat_galat(c, "balasan pindai gambar tidak terbaca" + (f" ({fr})" if fr else ""))
                gagal += 1
                kolam.dingin(c, 5)                     # balasan kosong/terpotong/diblok: coba lagi (model lain), bukan "tanpa tulisan"
                continue
            kolam.sukses(c)
            _GBR_MODEL["id"] = c["id"]
            return data, "OK"
        low = r.text.lower()
        if r.status_code == 429 and any(x in low for x in ("perday", "per day", "daily", "limit: 0")):
            kolam.matikan(c)
        elif r.status_code in (400, 404) and ("image" in low or "modality" in low or "not supported" in low):
            kolam.matikan(c)                                   # model ini tidak bisa melihat gambar
        elif r.status_code in (401, 403):
            kolam.matikan_key(c)
        else:
            gagal += r.status_code != 429
            kolam.dingin(c, tunggu_dari(low) or 20)
    return None, "GAGAL"


def _istilah_gambar(pr):
    try:
        g = [b.strip() for b in _baca(pr.file_glos, encoding="utf-8-sig").splitlines() if "=" in b or "->" in b]
    except Exception:
        g = []
    if not g:
        return ""
    return "\nPakai istilah/nama ini secara konsisten:\n" + "\n".join(g[:40])


# ---------- Terjemahkan gambar: pilih folder -> pindai (AI) -> cek & edit -> buat ----------
def _gbr_w_file(pr):
    return os.path.join(_gbr_dir(pr)[0], "wizard.json")


def gbr_status(pr):
    f = _gbr_w_file(pr)
    try:
        st = baca_json(f) if os.path.exists(f) else {}
    except Exception:
        st = {}
    st.setdefault("folder", None)
    st.setdefault("hasil", {})
    return st


def gbr_simpan(pr, st):
    simpan_json(_gbr_w_file(pr), st)


def gbr_saran(folder):
    """Folder yang biasanya berisi gambar bertulisan."""
    f = re.sub(r"(?i)\.(xp3|rpa|rgss\w*)(/|$)", r"\2", folder.replace(PEMISAH_ARSIP, "/"))   # bgimage.xp3:: -> bgimage
    return bool(GBR_AI_FOLDER.search(f)) and not GBR_AI_LEWATI.search(f)


_WOLF_TANPA_GAMBAR = {"basicdata", "mapdata", "bgm", "se", "sound", "voice", "bgs", "movie"}


def _gbr_semua(pr):
    """Semua gambar yang bisa diterjemahkan (berkas lepas + isi arsip RPA/RGSS, dan XP3 di game KiriKiri: gambar
    penggantinya ditulis ke patch buatan kita saat Inject). -> {folder: [rel, ...]}"""
    akar = _jelajah_akar(pr)
    out = {}
    boleh = arsip_gambar_bisa_ganti(pr)
    patch_kita = kiri_patch_kita(pr) if getattr(pr, "engine", "") == "KIRIKIRI" else None
    try:
        dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}       # arsip patch buatan kita (berisi gambar pengganti)
    except Exception:
        dibuat = set()
    for r, ds, fs in os.walk(akar):
        ds[:] = sorted(d for d in ds if not d.startswith(".") and d not in ("_asli", "_kerja", "__pycache__", "_android"))
        for f in sorted(fs):
            full = os.path.join(r, f)
            rel = os.path.relpath(full, akar).replace(os.sep, "/")
            j = jelajah_jenis(f)
            if j == "gambar" and not f.lower().endswith((".ico",)):
                out.setdefault(os.path.dirname(rel), []).append(rel)
            elif j == "arsip" and _tanda_arsip(full):
                if patch_kita and rel.lower() == patch_kita.lower():
                    continue                     # patch terjemahan kita sendiri: isinya gambar yang sudah diganti
                if os.path.abspath(full) in dibuat:
                    continue
                if f.lower().endswith(".wolf") and f.lower()[:-5] in _WOLF_TANPA_GAMBAR:
                    continue                     # arsip data/peta/suara Wolf RPG: tidak dibuka (dibuka utuh, berat)
                try:
                    a = _arsip_j(full)
                except Exception:
                    continue
                if a.jenis not in boleh:
                    continue
                for nama in sorted(a.isi):
                    if jelajah_jenis(nama) == "gambar":
                        d = nama.rsplit("/", 1)[0] if "/" in nama else ""
                        out.setdefault(rel + PEMISAH_ARSIP + d, []).append(rel + PEMISAH_ARSIP + nama)
    return out


def _gbr_perlu_ulang(v):
    """Hasil pindai yang dipindai lagi otomatis: gagal, atau 'tanpa tulisan' dari versi lama yang bisa salah.
    Gambar yang isinya sudah ditolak AI di dua kali Pindai hanya dikirim lagi lewat Pindai ulang."""
    return (v.get("status") == "gagal" and v.get("ditolak", 0) < 2) or (v.get("status") == "kosong" and (v.get("v", 1) < GBR_VERSI_HASIL
                                                                           or v.get("lemah")))


def gbr_folder_daftar(pr):
    """Folder gambar untuk dipilih. -> [{"folder", "jumlah", "saran", "contoh": [rel x3], "dipindai", "bertulisan"}]"""
    st = gbr_status(pr)
    hasil = st["hasil"]
    out = []
    dihapus = set(st.get("dihapus") or ())
    for d, fs in _gbr_semua(pr).items():
        fs = [f for f in fs if f not in dihapus]
        if not fs:
            continue
        out.append({"folder": d, "jumlah": len(fs), "saran": gbr_saran(d), "contoh": fs[:3],
                    "dipindai": sum(1 for f in fs if f in hasil and not _gbr_perlu_ulang(hasil[f])),
                    "bertulisan": sum(1 for f in fs if hasil.get(f, {}).get("status") == "teks")})
    out.sort(key=lambda x: (not x["saran"], x["folder"].lower()))
    return out


def gbr_pilih_otomatis(pr):
    return [x["folder"] for x in gbr_folder_daftar(pr) if x["saran"]]


def _gbr_data_asli(pr, rel):
    """Isi gambar ASLI game. Setelah Inject, berkas di folder game sudah berisi gambar terjemahan; aslinya ada di
    cadangan _asli. Dulu editor membaca berkas yang sudah diganti, jadi gambar yang pernah di-inject tampil (dan
    dipindai/dibuat ulang) dari hasil terjemahannya sendiri."""
    try:
        p, dalam = _jelajah_path(pr, rel)
        if dalam is None and hasattr(pr, "_dest"):
            for cad in {pr._dest(p), pr._dest(os.path.join(os.path.abspath(pr.folder),
                                                           os.path.relpath(p, os.path.realpath(pr.folder))))}:
                if os.path.isfile(cad):
                    with open(cad, "rb") as f:
                        return f.read()
    except (ValueError, OSError):
        pass
    return jelajah_data(pr, rel)


def _gbr_buka(pr, rel):
    """-> (bytes asli, hasil jelajah_urai) untuk gambar game (dari cadangan asli bila gambarnya sudah diganti)."""
    asli = _gbr_data_asli(pr, rel)
    h = jelajah_urai(pr, rel.rsplit("/", 1)[-1].split(PEMISAH_ARSIP)[-1], asli)
    if h.get("gambar") is None:
        raise ValueError(h.get("catatan") or "bukan gambar yang terbaca")
    return asli, h


def _gbr_rapikan(blok, ukuran=None):
    out = []
    for b in blok or []:
        try:
            box = [float(v) for v in b["box_2d"]][:4]
        except Exception:
            continue
        if len(box) != 4:
            continue
        menurun = str(b.get("arah", "")).lower() in ("menurun", "vertikal", "vertical")
        tl = str(b.get("terjemahan") or "").strip()
        nb = {"box_2d": box, "teks": str(b.get("teks") or ""), "terjemahan": tl, "tl_ai": tl,
              "warna": b.get("warna"), "warna_ai": b.get("warna"), "tepi": b.get("tepi"), "tebal": b.get("tebal", True),
              "asli_menurun": menurun, "arah": "mendatar", "aktif": bool(tl)}
        nb["arah"] = arah_bawaan(nb, ukuran)
        nb["arah_tetap"] = True                      # tidak berubah sendiri saat terjemahannya diubah
        out.append(nb)
    return out


# ---------- Penerjemah texture atlas / sprite sheet ----------
# Atlas = satu gambar berisi banyak potongan kecil (tombol, label, ikon). Dikirim utuh, potongan kecil
# sulit terbaca AI dan kotak tulisannya bisa melewati batas potongan. Di sini tiap potongan dicari
# (dari metadata .atlas/.plist/.json, atau dari bagian transparan), disusun ulang jadi "lembar kontak"
# yang diperbesar, lalu hasil AI dipetakan kembali ke koordinat gambar asli dan dijepit ke potongannya.
POLA_NAMA_ATLAS = re.compile(r"(atlas|sheet|sprite|packed|texturepack|spritesheet|_ui\b|uiatlas)", re.I)
ATLAS_MAKS_SEL = 16


def _atlas_angka(s):
    return [int(float(v)) for v in re.findall(r"-?\d+(?:\.\d+)?", str(s))]


def _atlas_libgdx(teks, nama_png):
    """Format LibGDX (.atlas): halaman = baris nama berkas, region = baris nama + 'xy:'/'size:' atau 'bounds:'."""
    out, halaman, cocok, cur = [], None, True, None

    def tutup():
        if cur and "xy" in cur and "size" in cur:
            (x, y), (w, h) = cur["xy"][:2], cur["size"][:2]
            if cur.get("rotate"):
                w, h = h, w
            out.append((x, y, w, h))
        elif cur and "bounds" in cur and len(cur["bounds"]) >= 4:
            x, y, w, h = cur["bounds"][:4]
            if cur.get("rotate"):
                w, h = h, w
            out.append((x, y, w, h))

    baris = teks.splitlines()
    for i, b in enumerate(baris):
        if not b.strip():
            if cur is not None and cocok:
                tutup()
            cur, halaman = None, None
            continue
        if ":" in b:
            k, v = b.split(":", 1)
            k = k.strip().lower()
            if cur is None:
                continue          # atribut halaman (size/format/filter/repeat)
            if k == "rotate":
                cur["rotate"] = v.strip().lower() in ("true", "90")
            elif k in ("xy", "size", "bounds"):
                cur[k] = _atlas_angka(v)
            continue
        if halaman is None:
            halaman = b.strip()
            cocok = not nama_png or os.path.basename(halaman).lower() == nama_png.lower()
            cur = None
            continue
        if cur is not None and cocok:
            tutup()
        cur = {}
    if cur is not None and cocok:
        tutup()
    return out


def _atlas_json(data, nama_png):
    """TexturePacker JSON (hash atau array) / Phaser multiatlas."""
    out = []
    if isinstance(data, dict) and isinstance(data.get("textures"), list):
        for t in data["textures"]:
            if not nama_png or os.path.basename(str(t.get("image", ""))).lower() == nama_png.lower():
                out += _atlas_json({"frames": t.get("frames", [])}, "")
        return out
    if not isinstance(data, dict):
        return out
    meta = data.get("meta") or {}
    if nama_png and meta.get("image") and os.path.basename(str(meta["image"])).lower() != nama_png.lower():
        return out
    fr = data.get("frames")
    isi = fr.values() if isinstance(fr, dict) else (fr or [])
    for f in isi:
        k = (f or {}).get("frame") if isinstance(f, dict) else None
        if not isinstance(k, dict):
            continue
        try:
            x, y, w, h = int(k["x"]), int(k["y"]), int(k["w"]), int(k["h"])
        except Exception:
            continue
        if f.get("rotated"):
            w, h = h, w
        out.append((x, y, w, h))
    return out


def _atlas_plist(b):
    """Cocos2d .plist: frames{nama: {frame|textureRect: "{{x,y},{w,h}}", rotated|textureRotated}}."""
    import plistlib
    try:
        d = plistlib.loads(b)
    except Exception:
        return []
    out = []
    for f in (d.get("frames") or {}).values():
        if not isinstance(f, dict):
            continue
        r = f.get("frame") or f.get("textureRect")
        if r is None and all(k in f for k in ("x", "y", "width", "height")):
            r = [f["x"], f["y"], f["width"], f["height"]]
        n = _atlas_angka(r) if r is not None else []
        if len(n) < 4:
            continue
        x, y, w, h = n[:4]
        if f.get("rotated") or f.get("textureRotated"):
            w, h = h, w
        out.append((x, y, w, h))
    return out


def atlas_dari_metadata(pr, rel):
    """Cari berkas metadata bertetangga (nama sama, ekstensi .atlas/.plist/.json/.txt). -> daftar (x,y,w,h)."""
    dasar = rel.rsplit(".", 1)[0] if "." in rel.rsplit("/", 1)[-1] else rel
    nama_png = rel.rsplit("/", 1)[-1].split(PEMISAH_ARSIP)[-1]
    for eks in (".atlas", ".plist", ".json", ".atlas.txt", ".txt"):
        try:
            b = jelajah_data(pr, dasar + eks)
        except Exception:
            continue
        try:
            if eks == ".plist":
                k = _atlas_plist(b)
            elif eks == ".json":
                k = _atlas_json(json.loads(b.decode("utf-8-sig")), nama_png)
            else:
                k = _atlas_libgdx(b.decode("utf-8-sig", "replace"), nama_png)
        except Exception:
            k = []
        if len(k) >= 2:
            return k
    return []


def atlas_dari_alpha(im, ambang=15, pad=4, min_w=24, min_h=12, maks_sisi=512):
    """Potongan dicari dari bagian tidak transparan (komponen terhubung pada salinan kecil). -> daftar (x,y,w,h)."""
    if im.mode not in ("RGBA", "LA", "PA") and not (im.mode == "P" and "transparency" in im.info):
        return []
    a = im.convert("RGBA").getchannel("A")
    W, H = a.size
    f = max(1.0, max(W, H) / float(maks_sisi))
    w, h = max(1, int(round(W / f))), max(1, int(round(H / f)))
    kecil = a.resize((w, h)) if f > 1 else a
    px = kecil.load()
    isi = bytearray(w * h)
    n_isi = 0
    for y in range(h):
        for x in range(w):
            if px[x, y] > ambang:
                isi[y * w + x] = 1
                n_isi += 1
    if not n_isi or n_isi > 0.92 * w * h:
        return []           # kosong atau hampir penuh: bukan lembar sprite
    r = max(1, int(round(pad / f)))   # rapatkan celah kecil antar huruf/bagian
    tebal = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            if isi[y * w + x]:
                for yy in range(max(0, y - r), min(h, y + r + 1)):
                    o = yy * w
                    for xx in range(max(0, x - r), min(w, x + r + 1)):
                        tebal[o + xx] = 1
    lihat = bytearray(w * h)
    out = []
    for awal in range(w * h):
        if not tebal[awal] or lihat[awal]:
            continue
        lihat[awal] = 1
        tumpuk = [awal]
        x0 = x1 = awal % w
        y0 = y1 = awal // w
        ada = False
        while tumpuk:
            p = tumpuk.pop()
            x, y = p % w, p // w
            ada = ada or isi[p]
            x0, x1, y0, y1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
            for q in (p - 1 if x else -1, p + 1 if x + 1 < w else -1, p - w, p + w):
                if 0 <= q < w * h and tebal[q] and not lihat[q]:
                    lihat[q] = 1
                    tumpuk.append(q)
        if not ada:
            continue
        # kembalikan ke ukuran asli, buang tebalan
        X0 = max(0, int((x0 + r) * f) - 1) if x0 > 0 else 0
        Y0 = max(0, int((y0 + r) * f) - 1) if y0 > 0 else 0
        X1 = min(W, int(math.ceil((x1 - r + 1) * f)) + 1) if x1 + 1 < w else W
        Y1 = min(H, int(math.ceil((y1 - r + 1) * f)) + 1) if y1 + 1 < h else H
        if X1 - X0 >= min_w and Y1 - Y0 >= min_h:
            out.append((X0, Y0, X1 - X0, Y1 - Y0))
    return out


def atlas_kotak(pr, rel, im):
    """Potongan atlas sebuah gambar, atau [] bila gambar ini bukan atlas.
    Metadata selalu dipercaya; deteksi alpha hanya untuk nama berbau atlas/sprite sheet (hindari salah tebak)."""
    W, H = im.size
    k = []
    try:
        k = atlas_dari_metadata(pr, rel) if pr is not None else []
    except Exception:
        k = []
    if not k and POLA_NAMA_ATLAS.search(rel.rsplit("/", 1)[-1]) and max(W, H) >= 256:
        k = atlas_dari_alpha(im)
    bersih = []
    for x, y, w, h in k:
        x, y = max(0, x), max(0, y)
        w, h = min(w, W - x), min(h, H - y)
        if w >= 8 and h >= 8 and (x, y, w, h) not in bersih:
            bersih.append((x, y, w, h))
    return bersih if len(bersih) >= 2 else []


PROMPT_ATLAS_TAMBAHAN = """
PENTING: gambar ini adalah LEMBAR KONTAK berisi beberapa potongan sprite terpisah (dipisah garis abu-abu).
Setiap kotak tulisan harus berada di dalam SATU potongan saja; jangan gabungkan tulisan dari potongan berbeda."""


def _atlas_lembar(im, kotak, sisi=1536, celah=12):
    """Susun potongan jadi satu lembar kontak. -> (gambar RGB, tata letak [(kotak_asli, (px,py,pw,ph), skala)])."""
    from PIL import Image
    n = len(kotak)
    kol = max(1, int(math.ceil(math.sqrt(n))))
    bar = int(math.ceil(n / float(kol)))
    sel_w = (sisi - celah * (kol + 1)) // kol
    sel_h = (sisi - celah * (bar + 1)) // bar
    lembar = Image.new("RGB", (celah + kol * (sel_w + celah), celah + bar * (sel_h + celah)), (150, 150, 150))
    rgba = im.convert("RGBA")
    tata = []
    for i, (x, y, w, h) in enumerate(kotak):
        s = min(sel_w / float(w), sel_h / float(h), 4.0)
        pw, ph = max(1, int(w * s)), max(1, int(h * s))
        pot = rgba.crop((x, y, x + w, y + h)).resize((pw, ph), Image.LANCZOS if s > 1 else Image.BILINEAR)
        alas = Image.new("RGBA", (pw, ph), (64, 64, 64, 255))
        alas.alpha_composite(pot)
        c, b = i % kol, i // kol
        px, py = celah + c * (sel_w + celah), celah + b * (sel_h + celah)
        lembar.paste(alas.convert("RGB"), (px, py))
        tata.append(((x, y, w, h), (px, py, pw, ph), s))
    return lembar, tata


def _atlas_petakan(blok, lembar_ukuran, tata, ukuran_asli):
    """Kotak AI (0-1000 lembar kontak) -> kotak 0-1000 gambar asli, dijepit ke potongan yang paling banyak tertimpa."""
    LW, LH = lembar_ukuran
    W, H = ukuran_asli
    out = []
    for b in blok or []:
        try:
            y0, x0, y1, x1 = [float(v) for v in b["box_2d"]][:4]
        except Exception:
            continue
        y0, y1 = sorted((y0 * LH / 1000.0, y1 * LH / 1000.0))
        x0, x1 = sorted((x0 * LW / 1000.0, x1 * LW / 1000.0))
        terbaik, luas = None, 0.0
        for t in tata:
            px, py, pw, ph = t[1]
            iw = min(x1, px + pw) - max(x0, px)
            ih = min(y1, py + ph) - max(y0, py)
            if iw > 0 and ih > 0 and iw * ih > luas:
                terbaik, luas = t, iw * ih
        if terbaik is None:
            continue
        (ox, oy, ow, oh), (px, py, pw, ph), s = terbaik
        cx0, cx1 = max(x0, px), min(x1, px + pw)
        cy0, cy1 = max(y0, py), min(y1, py + ph)
        ax0, ax1 = ox + (cx0 - px) / s, ox + (cx1 - px) / s
        ay0, ay1 = oy + (cy0 - py) / s, oy + (cy1 - py) / s
        nb = dict(b)
        nb["box_2d"] = [round(ay0 * 1000.0 / H, 2), round(ax0 * 1000.0 / W, 2),
                        round(ay1 * 1000.0 / H, 2), round(ax1 * 1000.0 / W, 2)]
        nb["potongan"] = [ox, oy, ow, oh]
        out.append(nb)
    return out


def pindai_atlas(im, kotak, prompt):
    """Pindai atlas per kelompok <= ATLAS_MAKS_SEL potongan. -> (blok mentah berkoordinat gambar asli | None, status)."""
    semua = []
    urut = sorted(kotak, key=lambda k: (k[1], k[0]))
    for i in range(0, len(urut), ATLAS_MAKS_SEL):
        lembar, tata = _atlas_lembar(im, urut[i:i + ATLAS_MAKS_SEL])
        buf = io.BytesIO()
        lembar.save(buf, "JPEG", quality=90)
        blok, status = panggil_gemini_gambar(buf.getvalue(), "image/jpeg", prompt + PROMPT_ATLAS_TAMBAHAN)
        if blok is None:
            return (semua or None), status
        semua += _atlas_petakan(blok, lembar.size, tata, im.size)
    return semua, "OK"


PROMPT_GAMBAR_TELITI = ("\nPEMERIKSAAN ULANG: pemindaian sebelumnya tidak menemukan tulisan di gambar ini, padahal "
                        "kemungkinan besar ada. Periksa dengan teliti seluruh gambar, termasuk tulisan kecil, tipis, miring, "
                        "melengkung, bergaya (huruf hias, kaligrafi), tulisan tangan, tulisan menurun, dan tulisan berwarna "
                        "samar di atas latar ramai.")
GBR_SISI_KIRIM = 1536


def _gbr_siapkan_kirim(im):
    """Gambar -> RGB untuk dikirim ke AI. Bagian transparan diberi latar yang KONTRAS dengan tulisannya: dulu
    convert('RGB') membuat latar transparan jadi hitam, jadi tulisan gelap di PNG transparan tidak terlihat sama sekali."""
    from PIL import Image, ImageStat
    if im.mode == "P" and "transparency" in im.info:
        im = im.convert("RGBA")
    if im.mode in ("RGBA", "LA"):
        im = im.convert("RGBA")
        a = im.getchannel("A")
        if a.getextrema()[0] < 250:
            rgb = im.convert("RGB")
            terang = ImageStat.Stat(rgb, mask=a.point(lambda v: 255 if v >= 128 else 0)).mean if a.getextrema()[1] >= 128 else [128] * 3
            lum = 0.299 * terang[0] + 0.587 * terang[1] + 0.114 * terang[2]
            latar = Image.new("RGB", im.size, (255, 255, 255) if lum < 128 else (40, 40, 40))
            latar.paste(rgb, mask=a)
            return latar
    return im.convert("RGB")


def _gbr_potongan(ukuran, sisi=GBR_SISI_KIRIM):
    """Gambar sangat tinggi/lebar (mis. lembar komik, banner) dipotong searah sisi panjangnya dengan tumpang tindih,
    supaya tulisan tidak mengecil terlalu jauh saat dikirim. -> [(x0, y0, x1, y1)] ([kotak penuh] bila tidak perlu)."""
    W, H = ukuran
    panjang, pendek = max(W, H), min(W, H)
    if panjang <= sisi or panjang < 2.2 * pendek:
        return [(0, 0, W, H)]
    langkah = max(pendek, int(min(sisi, 1.3 * pendek)))
    tumpang = langkah // 6
    out, a = [], 0
    while True:
        b = min(panjang, a + langkah)
        out.append((0, a, W, b) if H >= W else (a, 0, b, H))
        if b >= panjang:
            break
        a = b - tumpang
    return out


def _gbr_kirim_satu(im, prompt, kuat=True, tanpa=()):
    """Satu gambar (atau potongan) -> (blok berkoordinat 0-1000 gambar itu | None, status)."""
    from PIL import Image
    kirim = _gbr_siapkan_kirim(im)
    if max(kirim.size) > GBR_SISI_KIRIM:
        kirim.thumbnail((GBR_SISI_KIRIM, GBR_SISI_KIRIM))
    elif max(kirim.size) < 512:                   # tombol kecil (mis. 50x200): perbesar agar AI membacanya jelas;
        s_ = 512.0 / max(kirim.size)              # kotak AI berskala 0-1000, jadi tidak perlu dipetakan ulang
        kirim = kirim.resize((max(1, int(kirim.width * s_)), max(1, int(kirim.height * s_))), Image.LANCZOS)
    buf = io.BytesIO()
    kirim.save(buf, "JPEG", quality=90)
    return panggil_gemini_gambar(buf.getvalue(), "image/jpeg", prompt, kuat=kuat, tanpa=tanpa)


def gbr_pindai_gambar(im, prompt, tanpa=()):
    """Pindai satu gambar: model kuat dulu (selain 'tanpa'), model ringan hanya bila yang kuat habis; gambar sangat
    tinggi/lebar dipindai per potongan lalu kotaknya dipetakan kembali. -> (blok | None, status, model)"""
    W, H = im.size
    semua, model = [], ""
    for (x0, y0, x1, y1) in _gbr_potongan((W, H)):
        pot = im if (x0, y0, x1, y1) == (0, 0, W, H) else im.crop((x0, y0, x1, y1))
        _GBR_MODEL["id"] = ""
        blok, status = _gbr_kirim_satu(pot, prompt, True, tanpa)
        if blok is None and status == "HABIS":
            blok, status = _gbr_kirim_satu(pot, prompt, False, tanpa)
        if blok is None:
            if semua:                                 # sebagian potongan sudah terbaca: pakai yang ada
                break
            return None, status, ""
        model = model or (_GBR_MODEL["id"] or "").split(":", 1)[-1]
        pw, ph = x1 - x0, y1 - y0
        for b in blok:
            try:
                ya, xa, yb, xb = [float(v) for v in b["box_2d"]][:4]
            except Exception:
                continue
            b = dict(b)
            b["box_2d"] = [(y0 + ya * ph / 1000.0) * 1000.0 / H, (x0 + xa * pw / 1000.0) * 1000.0 / W,
                           (y0 + yb * ph / 1000.0) * 1000.0 / H, (x0 + xb * pw / 1000.0) * 1000.0 / W]
            sama = next((c for c in semua if c.get("teks") == b.get("teks") and _tumpang(c["box_2d"], b["box_2d"])), None)
            if not sama:                              # tulisan di daerah tumpang tindih cukup sekali
                semua.append(b)
    return semua, "OK", model


def _tumpang(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def gbr_pindai(pr, folder=None, file=None, ulang=False):
    """Kirim gambar ke AI untuk dibaca tulisannya + diterjemahkan. Gambar BELUM diubah.
    folder: daftar folder (None = pilihan terakhir / otomatis); file: daftar rel tertentu. -> jumlah gambar bertulisan baru"""
    try:
        from PIL import Image
    except ImportError:
        print("  Pillow belum terpasang (Termux: pkg install python-pillow).")
        return 0
    st = gbr_status(pr)
    semua = _gbr_semua(pr)
    if file is None:
        if folder is None:
            folder = st.get("folder") or gbr_pilih_otomatis(pr)
        st["folder"] = list(folder)
        file = [f for d in folder for f in semua.get(d, [])]
    dihapus = set(st.get("dihapus") or ())
    # "tanpa tulisan" dari versi lama (sebelum v2) dipindai lagi: dulu balasan AI yang terpotong/rusak dicatat sebagai
    # tanpa tulisan, sehingga hanya sebagian gambar di folder penuh tulisan yang terbaca
    calon = [f for f in file if f not in dihapus and
             (ulang or f not in st["hasil"] or _gbr_perlu_ulang(st["hasil"][f]))]
    gbr_simpan(pr, st)
    if not calon:
        print("  Semua gambar terpilih sudah dipindai. Lanjut ke Cek & edit.")
        return 0
    print(f"  {len(calon)} gambar dipindai AI (1 permintaan per gambar). Gambar belum diubah sampai kamu menekan Buat.")
    prompt = PROMPT_GAMBAR.format(istilah=_istilah_gambar(pr), tujuan=nama_tujuan())
    bar = Progres("Pindai tulisan", len(calon), len(calon))
    bar.mulai()
    n_teks, n_gagal = 0, 0
    try:
        for i, rel in enumerate(calon, 1):
            try:
                asli, h = _gbr_buka(pr, rel)
                im = h["gambar"]
                if min(im.size) < 24:
                    st["hasil"][rel] = {"status": "kosong", "blok": [], "ukuran": list(im.size), "v": GBR_VERSI_HASIL}
                    bar.tambah(ok=1)
                    continue
                kotak = atlas_kotak(pr, rel, im) if SET.get("atlas_otomatis", True) else []
                _m = None
                if kotak:
                    blok, status = pindai_atlas(im, kotak, prompt)
                else:
                    # model kuat dulu; model yang sudah tidak menemukan tulisan di gambar ini dilewati, dan gambar yang
                    # sebelumnya "tanpa tulisan" dipindai dengan perintah memeriksa lebih teliti
                    lama0 = st["hasil"].get(rel, {})
                    tanpa = list(lama0.get("dicoba") or []) if lama0.get("status") == "kosong" else []
                    pr_ = prompt + (PROMPT_GAMBAR_TELITI if lama0.get("status") == "kosong" else "")
                    blok, status, _m = gbr_pindai_gambar(im, pr_, tanpa)
                if blok is None and status in ("GAGAL", "DITOLAK"):
                    n_gagal += 1
                    lama = st["hasil"].get(rel, {})
                    if lama.get("status") == "teks":       # pindai ulang yang gagal tidak menghapus hasil yang sudah ada
                        print(f"  [!] [{i}/{len(calon)}] {rel}: " + ("isinya ditolak AI" if status == "DITOLAK" else "gagal dibaca AI")
                              + "; hasil sebelumnya tetap dipakai.")
                    elif status == "DITOLAK":
                        n_t = lama.get("ditolak", 0) + 1
                        st["hasil"][rel] = {"status": "gagal", "blok": [], "galat": "isi gambar ditolak AI", "ditolak": n_t}
                        print(f"  [!] [{i}/{len(calon)}] {rel}: isi gambar ditolak AI; "
                              + ("dicoba sekali lagi saat Pindai berikutnya." if n_t < 2 else "pakai Pindai ulang bila ingin mencoba lagi."))
                    else:
                        st["hasil"][rel] = {"status": "gagal", "blok": [], "galat": "balasan AI tidak terbaca setelah dicoba ulang"}
                        print(f"  [!] [{i}/{len(calon)}] {rel}: gagal dibaca AI; dicoba lagi saat Pindai dijalankan lagi.")
                    bar.tambah(miss=1)
                    gbr_simpan(pr, st)
                    continue
                if blok is None:
                    n_sisa = len(calon) - i + 1
                    print(("  [!] Internet terputus. " if status == "PUTUS" and not internet_hidup() else
                           "  [!] Server Gemini terus memutus sambungan. " if status == "PUTUS" else
                           f"  [!] AI gambar tidak tersedia ({status}): kuota Gemini habis atau semua model sedang dibatasi. ") +
                          f"{n_sisa} gambar belum dipindai; jalankan lagi nanti (tombol Lanjutkan) untuk melanjutkan, "
                          f"yang sudah dipindai tersimpan.")
                    break
                blok = _gbr_rapikan(blok, im.size)
                lama = st["hasil"].get(rel, {})
                model = _m if _m is not None else (_GBR_MODEL["id"] or "").split(":", 1)[-1]
                lemah = _gbr_model_lemah(model)
                if not blok and lama.get("status") == "teks":
                    # pindai ulang tidak pernah menghapus hasil yang tadinya bertulisan
                    print(f"  [{i}/{len(calon)}] {rel}: {model or 'AI'} tidak menemukan tulisan; hasil sebelumnya "
                          f"({len(lama.get('blok') or [])} tulisan) tetap dipakai")
                    bar.tambah(ok=1)
                    gbr_simpan(pr, st)
                    continue
                dicoba = [] if blok else list(dict.fromkeys((lama.get("dicoba") or [] if lama.get("status") == "kosong"
                                                             else []) + ([model] if model else [])))
                st["hasil"][rel] = {"status": "teks" if blok else "kosong", "blok": blok, "ukuran": list(im.size),
                                    "lewati": False, "dibuat": False, "tertulis": bool(lama.get("tertulis")),
                                    "waktu": int(time.time()), "v": GBR_VERSI_HASIL, "model": model}
                if dicoba:
                    st["hasil"][rel]["dicoba"] = dicoba       # model berikutnya untuk gambar ini memakai model lain
                if not blok and lemah:
                    st["hasil"][rel]["lemah"] = True       # belum pasti: dipindai lagi saat model kuat tersedia
                if kotak:
                    st["hasil"][rel]["atlas"] = len(kotak)
                if blok:
                    n_teks += 1
                    print(f"  [{i}/{len(calon)}] {rel} ({model or 'AI'}): "
                          + " | ".join(f"{b['teks']} -> {b['terjemahan']}" for b in blok)[:160])
                else:
                    print(f"  [{i}/{len(calon)}] {rel}: tidak ada tulisan menurut {model or 'AI'}"
                          + (" (model ringan, dipindai lagi saat model kuat tersedia)" if lemah else ""))
            except KeyboardInterrupt:
                raise
            except Exception as ex:
                st["hasil"][rel] = {"status": "gagal", "blok": [], "galat": str(ex)}
                print(f"  [!] {rel}: {ex}")
            bar.tambah(ok=1)
            gbr_simpan(pr, st)
    finally:
        gbr_simpan(pr, st)
        bar.selesai()
        bebaskan_memori()
    total = sum(1 for v in st["hasil"].values() if v.get("status") == "teks")
    pilihan = set(calon)
    hs = {r: st["hasil"].get(r, {}).get("status") for r in pilihan}
    n_belum = sum(1 for v in hs.values() if v is None)
    print(f"  Selesai: {n_teks} gambar bertulisan ditemukan (total {total}). "
          f"Dari {len(calon)} gambar: {sum(1 for v in hs.values() if v == 'teks')} bertulisan, "
          f"{sum(1 for v in hs.values() if v == 'kosong')} tanpa tulisan, {sum(1 for v in hs.values() if v == 'gagal')} gagal"
          + (f", {n_belum} belum dipindai" if n_belum else "") + ". Cek & edit terjemahannya, lalu Buat gambar.")
    n_lemah = sum(1 for r in pilihan if st["hasil"].get(r, {}).get("lemah"))
    if n_lemah:
        print(f"  {n_lemah} gambar dianggap tanpa tulisan oleh model ringan karena kuota model Gemini Flash habis; "
              "gambar itu dipindai lagi otomatis saat Pindai dijalankan setelah kuota pulih.")
    if any(v == "kosong" for v in hs.values()):
        print("  Gambar yang dianggap tanpa tulisan padahal bertulisan bisa dipindai lagi dengan Pindai ulang (gambar atau folder);"
              " hasil yang sudah bertulisan tidak akan hilang.")
    return n_teks


def gbr_folder_dari(rel):
    """Folder sebuah gambar dengan kunci yang sama seperti _gbr_semua ('img/a' atau 'data.rpa::images/bg')."""
    if PEMISAH_ARSIP in rel:
        luar, _, dalam = rel.partition(PEMISAH_ARSIP)
        return luar + PEMISAH_ARSIP + (dalam.rsplit("/", 1)[0] if "/" in dalam else "")
    return rel.rsplit("/", 1)[0] if "/" in rel else ""


def gbr_daftar(pr, folder="semua"):
    """Gambar bertulisan untuk dicek (urut nama). Gambar yang dihapus dari daftar tidak ikut, tetapi namanya
    dikembalikan di 'dihapus' agar bisa dipulihkan.
    folder: "semua" (bawaan), "aktif" (folder yang terakhir dipilih untuk dipindai; semua bila folder itu belum punya
    gambar bertulisan) atau daftar folder. Suntingan folder lain tetap tersimpan, hanya tidak ditampilkan.
    'per_folder' berisi semua folder yang punya gambar bertulisan, untuk pilihan folder di editor."""
    st = gbr_status(pr)
    dihapus = set(st.get("dihapus") or ())
    semua = []
    for rel, v in sorted(st["hasil"].items()):
        if v.get("status") != "teks" or rel in dihapus:
            continue
        uk = v.get("ukuran")
        blok = [dict(b, arah=arah_efektif(b, uk)) for b in v["blok"]]     # arah yang benar-benar dipakai saat dibuat
        semua.append({"rel": rel, "folder": gbr_folder_dari(rel), "blok": blok,
                      "ukuran": v.get("ukuran"), "lewati": bool(v.get("lewati")), "dibuat": bool(v.get("dibuat")),
                      "siap": not v.get("lewati") and any(b.get("aktif") and b.get("terjemahan") for b in v["blok"])})
    per = {}
    for x in semua:
        p_ = per.setdefault(x["folder"], {"folder": x["folder"], "jumlah": 0, "dibuat": 0})
        p_["jumlah"] += 1
        p_["dibuat"] += 1 if x["dibuat"] else 0
    pilih = None
    if folder == "aktif":
        pilih = [f for f in (st.get("folder") or []) if f in per] or None
    elif isinstance(folder, (list, tuple)):
        pilih = [str(f) for f in folder]
    elif isinstance(folder, str) and folder != "semua":
        pilih = [folder]
    out = [x for x in semua if pilih is None or x["folder"] in pilih]
    hapus_l = sorted(r for r in dihapus if pilih is None or gbr_folder_dari(r) in pilih)
    hasil = [v for r, v in st["hasil"].items() if pilih is None or gbr_folder_dari(r) in pilih]
    kosong = sum(1 for v in hasil if v.get("status") == "kosong")
    gagal = sum(1 for v in hasil if v.get("status") == "gagal")
    tanpa = [{"rel": r, "status": v.get("status"), "model": v.get("model") or "", "lemah": bool(v.get("lemah")),
              "galat": v.get("galat") or "", "dicoba": list(v.get("dicoba") or [])}
             for r, v in sorted(st["hasil"].items()) if v.get("status") in ("kosong", "gagal") and r not in dihapus
             and (pilih is None or gbr_folder_dari(r) in pilih)]
    return {"gambar": out, "kosong": kosong, "gagal": gagal, "folder": st.get("folder"), "dihapus": hapus_l,
            "tanpa": tanpa,
            "tampil": pilih, "per_folder": sorted(per.values(), key=lambda x: x["folder"].lower())}


def gbr_hapus(pr, rels, hapus=True):
    """Keluarkan gambar dari daftar (hapus=True) atau kembalikan (False). Gambar yang dikeluarkan tidak dipindai,
    tidak dibuat, dan tidak dipasang saat Inject: file pengganti buatan NgertiGame untuknya dihapus, jadi Inject
    berikutnya memakai gambar asli game. File pengganti yang kamu taruh/ubah sendiri tidak disentuh. -> jumlah berubah"""
    st = gbr_status(pr)
    dihapus = set(st.get("dihapus") or ())
    n = 0
    for rel in rels or ():
        rel = str(rel)
        if hapus and rel not in dihapus:
            dihapus.add(rel)
            n += 1
            v = st["hasil"].get(rel)
            if v:
                tujuan = os.path.join(folder_gambar(pr), *jelajah_tujuan_ganti(pr, rel).split("/"))
                milik_kita = v.get("tertulis") and (not v.get("sidik") or v["sidik"] == _gbr_sidik(tujuan))
                if milik_kita and os.path.isfile(tujuan):
                    os.remove(tujuan)
                if milik_kita:
                    v["dibuat"] = v["tertulis"] = False
                    v.pop("sidik", None)
        elif not hapus and rel in dihapus:
            dihapus.discard(rel)
            n += 1
            if rel in st["hasil"]:
                st["hasil"][rel]["dibuat"] = False
    st["dihapus"] = sorted(dihapus)
    gbr_simpan(pr, st)
    return n


def _hex_atau_kosong(v, nama):
    v = str(v or "").strip()
    if not v:
        return None
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", v):
        raise ValueError(f"{nama} harus kode warna seperti #ffcc00")
    return "#" + v.lstrip("#").lower()


def gbr_ubah(pr, rel, i=None, terjemahan=None, aktif=None, arah=None, lewati=None, warna=None, latar=None, skala=None,
             baris=None):
    """Ubah satu tulisan (i) atau satu gambar (lewati). Mengubah = gambar perlu dibuat ulang.
    warna: warna huruf ('' = kembali ke warna yang dibaca AI), latar: warna latar kotak tulisan ('' = otomatis dari
    warna sekitar), skala: ukuran huruf dalam persen dari ukuran otomatis (100 = otomatis)."""
    st = gbr_status(pr)
    v = st["hasil"].get(rel)
    if not v:
        raise ValueError("gambar belum dipindai")
    if lewati is not None:
        v["lewati"] = bool(lewati)
    if i is not None:
        b = v["blok"][int(i)]
        if not (b.get("arah_dipilih") or b.get("arah_tetap")):
            b["arah"] = arah_efektif(b, v.get("ukuran"))      # arah yang tampil sekarang ditetapkan sebelum diubah
            b["arah_tetap"] = True
        if baris is not None:
            if baris not in BARIS_TULISAN:
                raise ValueError("pilihan baris tidak dikenal")
            b["baris"] = baris
        if terjemahan is not None:
            b["terjemahan"] = str(terjemahan).strip()
        if aktif is not None:
            b["aktif"] = bool(aktif)
        if arah is not None:
            if arah not in ARAH_TULISAN:
                raise ValueError("arah tidak dikenal")
            b["arah"] = arah
            b["arah_dipilih"] = True
        if warna is not None:
            b.setdefault("warna_ai", b.get("warna"))
            b["warna"] = _hex_atau_kosong(warna, "Warna huruf") or b.get("warna_ai")
        if latar is not None:
            b["latar"] = _hex_atau_kosong(latar, "Warna latar")
        if skala is not None:
            b["skala"] = skala_huruf({"skala": skala})
    v["dibuat"] = False
    v["ubah_t"] = time.time()
    gbr_simpan(pr, st)
    return v


def _gabung_teks(a, b):
    a, b = str(a or "").strip(), str(b or "").strip()
    if not a or not b:
        return a or b
    cjk = r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]"
    return a + ("" if re.search(cjk + "$", a) and re.match(cjk, b) else " ") + b


def gbr_gabung(pr, rel, i):
    """Gabungkan tulisan i dengan tulisan berikutnya (pindai kadang memecah satu kalimat jadi beberapa baris).
    Kotaknya disatukan, teks & terjemahan disambung; asal keduanya disimpan agar bisa dipisah lagi."""
    st = gbr_status(pr)
    v = st["hasil"].get(rel)
    if not v:
        raise ValueError("gambar belum dipindai")
    i = int(i)
    if not (0 <= i < len(v["blok"]) - 1):
        raise ValueError("tidak ada tulisan berikutnya untuk digabung")
    a, b = v["blok"][i], v["blok"][i + 1]
    ka, kb = [float(x) for x in a["box_2d"]], [float(x) for x in b["box_2d"]]
    g = dict(a)
    g["box_2d"] = [min(ka[0], kb[0]), min(ka[1], kb[1]), max(ka[2], kb[2]), max(ka[3], kb[3])]
    g["teks"] = _gabung_teks(a.get("teks"), b.get("teks"))
    g["terjemahan"] = _gabung_teks(a.get("terjemahan") if a.get("aktif", True) else "",
                                   b.get("terjemahan") if b.get("aktif", True) else "")
    g["tl_ai"] = _gabung_teks(a.get("tl_ai"), b.get("tl_ai"))
    g["aktif"] = bool(g["terjemahan"])
    g["asal"] = [a, b]
    if not a.get("arah_dipilih"):
        g["arah"] = "mendatar"
        g["arah"] = arah_bawaan(g, v.get("ukuran"))
    v["blok"][i:i + 2] = [g]
    v["dibuat"] = False
    gbr_simpan(pr, st)
    return v


def gbr_pisah(pr, rel, i):
    """Batalkan gabungan: tulisan i kembali menjadi tulisan-tulisan asalnya."""
    st = gbr_status(pr)
    v = st["hasil"].get(rel)
    if not v:
        raise ValueError("gambar belum dipindai")
    i = int(i)
    asal = v["blok"][i].get("asal") if 0 <= i < len(v["blok"]) else None
    if not asal:
        raise ValueError("tulisan ini bukan hasil gabungan")
    v["blok"][i:i + 1] = asal
    v["dibuat"] = False
    gbr_simpan(pr, st)
    return v


def gbr_render(pr, rel, maks=None):
    """Gambar hasil (PIL) dari data terkini; maks = batas sisi untuk pratinjau."""
    st = gbr_status(pr)
    v = st["hasil"].get(rel)
    if not v:
        raise ValueError("gambar belum dipindai")
    _, h = _gbr_buka(pr, rel)
    im = h["gambar"]
    hasil = gambar_tulis_ulang(im, v["blok"]) if not v.get("lewati") else im
    if maks and max(hasil.size) > maks:
        hasil = hasil.copy()
        hasil.thumbnail((maks, maks))
    return hasil, h["gambar"]


def _gbr_sidik(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()
    except OSError:
        return None


def gbr_buat(pr, rel_pilih=None):
    """Tulis gambar hasil (format asli game) ke folder gambar pengganti; dipasang saat Inject. -> jumlah dibuat"""
    st = gbr_status(pr)
    n = n_hapus = n_manual = 0
    dihapus = set(st.get("dihapus") or ())
    for rel, v in sorted(st["hasil"].items()):
        if v.get("status") != "teks" or (rel_pilih and rel not in rel_pilih) or rel in dihapus:
            continue
        tujuan = os.path.join(folder_gambar(pr), *jelajah_tujuan_ganti(pr, rel).split("/"))
        pakai = not v.get("lewati") and any(b.get("aktif") and b.get("terjemahan") for b in v["blok"])
        # file pengganti yang ditaruh/diubah sendiri oleh pengguna (atau lewat Penjelajah › Ganti) tidak disentuh
        manual = os.path.isfile(tujuan) and (not v.get("tertulis") or (v.get("sidik") and v["sidik"] != _gbr_sidik(tujuan)))
        if manual and pakai and float(v.get("ubah_t") or 0) > os.path.getmtime(tujuan):
            # gambar ini diedit di editor SETELAH file pengganti ditaruh/diubah sendiri: hasil editor yang dipakai,
            # file lama disimpan sebagai cadangan (dulu editan baru tidak pernah masuk ke game)
            cad = os.path.join(_gbr_dir(pr)[0], "cadangan_manual", *jelajah_tujuan_ganti(pr, rel).split("/"))
            os.makedirs(os.path.dirname(cad), exist_ok=True)
            shutil.copy2(tujuan, cad)
            print(f"  [Gambar] {rel}: file pengganti lama diganti hasil editor (cadangan di {cad}).")
            manual = False
        if manual:
            print(f"  [Gambar] {rel}: file pengganti sudah kamu ubah/taruh sendiri, tidak ditimpa. Hapus file itu bila ingin dibuat ulang.")
            v["dibuat"] = False
            n_manual += 1
            continue
        if not pakai:
            if v.get("tertulis") and os.path.isfile(tujuan):
                os.remove(tujuan)
                n_hapus += 1
            v["dibuat"] = v["tertulis"] = False
            v.pop("sidik", None)
            continue
        if v.get("dibuat") and os.path.isfile(tujuan) and (not v.get("sidik") or v["sidik"] == _gbr_sidik(tujuan)):
            continue
        try:
            asli, h = _gbr_buka(pr, rel)
            data = kode_format_asli(pr, asli, h, gambar_tulis_ulang(h["gambar"], v["blok"]))
            os.makedirs(os.path.dirname(tujuan), exist_ok=True)
            tulis_atomik(tujuan, data)
            v["dibuat"] = v["tertulis"] = True
            v["sidik"] = hashlib.sha1(data).hexdigest()
            n += 1
        except Exception as ex:
            print(f"  [!] {rel}: {ex}")
    gbr_simpan(pr, st)
    print(f"  {n} gambar dibuat" + (f", {n_hapus} pengganti lama dihapus (dilewati)" if n_hapus else "") +
          (f", {n_manual} dilewati karena sudah kamu ganti sendiri" if n_manual else "") +
          f". Hasil di {folder_gambar(pr)}; dipasang ke game saat Inject.")
    return n


def gbr_perlu_dibuat(pr):
    """Gambar yang sudah diedit/siap di editor tetapi belum dibuat ulang (Buat belum ditekan). -> [rel]"""
    if not os.path.exists(_gbr_w_file(pr)):
        return []
    st = gbr_status(pr)
    dihapus = set(st.get("dihapus") or ())
    return [rel for rel, v in st["hasil"].items() if v.get("status") == "teks" and rel not in dihapus
            and not v.get("dibuat") and not v.get("lewati")
            and any(b.get("aktif") and b.get("terjemahan") for b in v.get("blok") or [])]


def gambar_ai(pr, kata=None, maks=None):
    """Sekali jalan: pilih otomatis (atau kata kunci nama file) -> pindai -> langsung buat. -> jumlah gambar dibuat"""
    st = gbr_status(pr)
    semua = _gbr_semua(pr)
    kata = (kata or "").strip().lower()
    if kata:
        file = [f for fs in semua.values() for f in fs if kata in f.lower()]
    else:
        file = [f for d in (st.get("folder") or gbr_pilih_otomatis(pr)) for f in semua.get(d, [])]
    file = [f for f in file if f not in set(st.get("dihapus") or ())]
    if maks:
        file = file[:int(maks)]
    if not file:
        print("  Tidak ada gambar di folder judul/gambar/sistem. Pilih folder sendiri di menu Terjemahkan gambar.")
        return 0
    gbr_pindai(pr, file=file)
    st = gbr_status(pr)
    baru = [f for f in file if st["hasil"].get(f, {}).get("status") == "teks" and not st["hasil"][f].get("dibuat")]
    if not baru:
        print("  Tidak ada gambar baru yang perlu dibuat.")
        return 0
    return gbr_buat(pr, set(baru))


def aksi_gambar(pr):
    """Menu teks: pilih folder (nomor, bisa beberapa) -> pindai -> cek & edit -> buat."""
    while True:
        d = gbr_daftar(pr)
        siap = sum(1 for g in d["gambar"] if g["siap"])
        UI.menu("Terjemahkan gambar", [(None, [
            ("1", "Pilih folder (otomatis atau sendiri, bisa beberapa)"),
            ("2", "Pindai tulisan dengan AI (gambar belum diubah)"),
            ("3", f"Cek & edit hasil ({len(d['gambar'])} gambar bertulisan)"),
            ("4", f"Buat gambar ({siap} siap)"),
            ("5", "Masukkan ke game (Inject)"),
            ("6", f"Mode ukuran gambar pengganti: {SET.get('gambar_ukuran', 'pad')}"),
            ("0", "Kembali")])], status=[f"Folder dipilih: {', '.join(d['folder'] or []) or '(otomatis)'}"])
        p = tanya("Pilih", "0")
        if p == "0":
            return
        if p == "1":
            fl = gbr_folder_daftar(pr)
            for i, x in enumerate(fl, 1):
                print(f"  {i:3}. {'*' if x['saran'] else ' '} {x['folder'] or '(folder game)'}  ({x['jumlah']} gambar)")
            print("  * = disarankan (biasanya bertulisan)")
            j = tanya("Nomor folder, pisahkan koma (mis. 1,3,4) | Enter = otomatis", "").strip()
            if j:
                pil = [fl[int(x) - 1]["folder"] for x in re.split(r"[,\s]+", j) if x.isdigit() and 0 < int(x) <= len(fl)]
            else:
                pil = [x["folder"] for x in fl if x["saran"]]
            st = gbr_status(pr)
            st["folder"] = pil
            gbr_simpan(pr, st)
            print(f"  {len(pil)} folder dipilih.")
        elif p == "2":
            gbr_pindai(pr)
        elif p == "3":
            for gi, g in enumerate(d["gambar"], 1):
                print(f"\n  [{gi}] {g['rel']}" + ("  (dilewati)" if g["lewati"] else ""))
                for bi, b in enumerate(g["blok"], 1):
                    print(f"      {bi}. {'✓' if b['aktif'] else '✗'} {b['teks']}  ->  {b['terjemahan']}  [{b.get('arah', 'mendatar')}]")
            j = tanya("Ubah: nomor gambar.nomor tulisan (mis. 2.1) | L<n> = lewati/pakai gambar | Enter = kembali", "").strip()
            m = re.fullmatch(r"(\d+)\.(\d+)", j)
            if m:
                g = d["gambar"][int(m.group(1)) - 1]
                bi = int(m.group(2)) - 1
                tl = tanya("Terjemahan baru (- = biarkan tulisan asli, Enter = tetap)", "").strip()
                arah = tanya("Arah: 1 mendatar | 2 diputar | 3 menurun | Enter = tetap", "").strip()
                gbr_ubah(pr, g["rel"], bi, terjemahan=None if not tl or tl == "-" else tl, aktif=False if tl == "-" else (True if tl else None),
                         arah={"1": "mendatar", "2": "putar", "3": "menurun"}.get(arah))
            elif re.fullmatch(r"[lL]\d+", j):
                g = d["gambar"][int(j[1:]) - 1]
                gbr_ubah(pr, g["rel"], lewati=not g["lewati"])
        elif p == "4":
            gbr_buat(pr)
        elif p == "5":
            aksi_inject(pr)
        elif p == "6":
            urut = ["pad", "crop", "resize", "otomatis", "mati"]
            SET["gambar_ukuran"] = urut[(urut.index(SET["gambar_ukuran"]) + 1) % len(urut)] if SET["gambar_ukuran"] in urut else "pad"
            simpan_pengaturan()
            print(KET_GAMBAR[SET["gambar_ukuran"]])


