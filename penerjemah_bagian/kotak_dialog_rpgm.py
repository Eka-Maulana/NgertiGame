# Bagian dari penerjemah.py (kotak_dialog_rpgm). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# UKURAN KOTAK DIALOG RPG MAKER: dibaca dari file game (layar, font, plugin) lalu diukur per piksel
# ==========================================================
class Px(int):
    """Lebar batas dalam PIKSEL (bukan kolom)."""


_FONT_CACHE = {}


def _muat_font(path, ukuran):
    k = (path, ukuran)
    if k not in _FONT_CACHE:
        try:
            from PIL import ImageFont
            _FONT_CACHE[k] = ImageFont.truetype(path, ukuran)
        except Exception:
            _FONT_CACHE[k] = None
    return _FONT_CACHE[k]


def _angka(v):
    m = re.match(r"\s*(\d+)", str(v))
    return int(m.group(1)) if m else None


def _param_plugin(pr):
    """Parameter plugin aktif yang relevan dengan kotak pesan -> {'lebar_layar':..,'lebar_pesan':..,'font':..}"""
    out = {}
    js = ci(pr.root, "js")
    pj = ci(js, "plugins.js") if js else None
    if not pj:
        return out
    try:
        _, arr, _ = plugins_js_baca(pj)
    except Exception:
        return out
    for p in arr:
        if not p.get("status"):
            continue
        nama = str(p.get("name", "")).lower()
        for k, v in (p.get("parameters") or {}).items():
            kk = re.sub(r"[\s_]", "", k.lower())
            n = _angka(v)
            if n is None:
                continue
            if kk in ("screenwidth", "gamewidth", "resolutionwidth") and "core" in nama:
                out["lebar_layar"] = n
            elif kk in ("messagewidth", "windowwidth") and "message" in nama:
                out["lebar_pesan"] = n
            elif kk in ("fontsize", "messagefontsize", "mainfontsize") and ("message" in nama or "core" in nama):
                out.setdefault("font", n)
    return out


def _cari_font_mv(pr, sistem):
    fonts = ci(pr.root, "fonts")
    if not fonts or not os.path.isdir(fonts):
        return None
    nama = (sistem.get("advanced") or {}).get("mainFontFilename") if sistem else None
    if not nama:
        css = ci(fonts, "gamefont.css")
        if css:
            m = re.search(r"url\(\s*[\"']?([^\"')]+)", _baca(css, encoding="utf-8", errors="ignore"))
            nama = m.group(1) if m else None
    if nama:
        f = ci(fonts, os.path.basename(nama))
        if f and os.path.isfile(f):
            return f
    for f in sorted(os.listdir(fonts)):
        if f.lower().endswith((".ttf", ".otf", ".woff")):
            return os.path.join(fonts, f)
    return None


def _skrip_rgss(pr):
    """Cari Graphics.resize_screen(w,h) dan Font.default_size di Scripts.rvdata2/.rvdata/.rxdata (zlib di dalam Marshal)."""
    data = ci(pr.root, "data")
    sc = None
    if data:
        for n in os.listdir(data):
            if n.lower() in ("scripts.rvdata2", "scripts.rvdata", "scripts.rxdata"):
                sc = os.path.join(data, n)
    out = {}
    if not sc:
        return out
    import zlib
    raw = _baca(sc, "rb")
    teks = []
    for m in re.finditer(rb"\x78[\x01\x5e\x9c\xda]", raw):
        try:
            d = zlib.decompressobj().decompress(raw[m.start():])
            teks.append(d.decode("utf-8", "ignore"))
        except Exception:
            catat_galat_diam()
    s = "\n".join(teks)
    m = re.search(r"Graphics\.resize_screen\(\s*(\d+)\s*,\s*(\d+)", s)
    if m:
        out["lebar_layar"] = int(m.group(1))
    m = re.search(r"Font\.default_size\s*=\s*(\d+)", s)
    if m:
        out["font"] = int(m.group(1))
    return out


def deteksi_kotak(pr):
    """-> dict(sumber, area, area_wajah, ukuran_font, font_path) atau None bila tak bisa diperkirakan."""
    try:
        if pr.engine in ("MV", "MZ"):
            sistem = {}
            data = ci(pr.root, "data")
            sj = ci(data, "System.json") if data else None
            if sj:
                try:
                    sistem = baca_json_berkas(sj, encoding="utf-8-sig")
                except Exception:
                    sistem = {}
            adv = sistem.get("advanced") or {}
            mz = pr.engine == "MZ"
            layar = adv.get("screenWidth") or 816
            ukuran = adv.get("fontSize") or (26 if mz else 28)
            pad = 12 if mz else 18
            prm = _param_plugin(pr)
            layar = prm.get("lebar_layar", layar)
            ukuran = prm.get("font", ukuran)
            lebar = prm.get("lebar_pesan", layar)
            font = _cari_font_mv(pr, sistem)
            sumber = "System.json/plugins.js" if (sj or prm) else "bawaan " + pr.engine
            return {"sumber": sumber, "area": lebar - 2 * pad, "area_wajah": lebar - 2 * pad - 168,
                    "ukuran_font": int(ukuran), "font_path": font, "layar": layar}
        if pr.engine == "RGSS":
            v = pr.varian
            dasar = {"XP": (640, 22, 16, 480, 0), "VX": (544, 20, 16, 544, 112), "VXAce": (544, 24, 12, 544, 112)}[v]
            layar, ukuran, pad, lebar, wajah = dasar
            s = _skrip_rgss(pr)
            if "lebar_layar" in s and v == "VXAce":
                layar = lebar = s["lebar_layar"]
            ukuran = s.get("font", ukuran)
            return {"sumber": "Scripts" if s else f"bawaan {v}", "area": lebar - 2 * pad,
                    "area_wajah": lebar - 2 * pad - wajah, "ukuran_font": ukuran, "font_path": None, "layar": layar}
    except Exception:
        return None
    return None


def ukur_px(s, kotak):
    """Lebar teks dalam piksel. Kode kontrol tidak dihitung; \\N[1]/\\V[1] dihitung kira-kira 6 huruf."""
    s = re.sub(r"\\[NnVv]\[\d+\]", "XXXXXX", s)
    s = KODE_RPGM.sub("", s)
    f = _muat_font(kotak["font_path"], kotak["ukuran_font"]) if kotak.get("font_path") else None
    if f is not None:
        try:
            return f.getlength(s)
        except Exception:
            catat_galat_diam()
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s) * kotak["ukuran_font"] / 2


def siapkan_kotak(pr, data):
    """Dipanggil saat Inject: tentukan LEBAR['kotak'] (mode piksel) bila bisa; None -> pakai perkiraan kolom dari teks asli."""
    LEBAR["kotak"] = None
    if SET.get("mode_bungkus", "otomatis") != "otomatis" or pr.engine not in ("MV", "MZ", "RGSS"):
        return None
    if not data.get("info_wajah"):
        return None           # translate.json lama (belum tahu dialog mana yang berfoto wajah): ekstrak ulang dulu
    k = deteksi_kotak(pr)
    if k:
        # Koreksi dari teks asli: penulis game tidak mungkin menulis baris yang melebihi kotak. Bila game memakai plugin
        # yang mengubah letak/lebar teks (margin kiri-kanan, nama pembicara, dll.), lebar kotak terbaca terlalu besar;
        # baris asli terpanjang (diukur dengan font yang sama) memberi batas yang sebenarnya.
        nf, wj = [], []
        for e in data["entries"]:
            if e.get("kind") != "dialog" or e["path"].endswith("/scroll"):
                continue
            for b in e["original"].split("\n"):
                if b.strip():
                    (wj if e.get("wajah") else nf).append(ukur_px(b, k))
        def p99(v):
            v = sorted(v)
            return v[min(len(v) - 1, int(len(v) * 0.99))] if len(v) >= 20 else None
        a_nf, a_wj = p99(nf), p99(wj)
        k["area_asli"] = k["area"]
        if a_nf and a_nf * 1.03 < k["area"]:
            k["area"] = int(a_nf * 1.03)
            k["dari_asli"] = True
        if a_wj and a_wj * 1.03 < k["area_wajah"]:
            k["area_wajah"] = int(a_wj * 1.03)
            k["dari_asli"] = True
        elif k.get("dari_asli") and not a_wj:
            k["area_wajah"] = min(k["area_wajah"], k["area"] - (k["area_asli"] - k["area_wajah"]))
        LEBAR["kotak"] = k
    return k
