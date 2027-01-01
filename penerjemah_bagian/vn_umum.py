# Bagian dari penerjemah.py (vn_umum). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# ENGINE VISUAL NOVEL TAMBAHAN (tahap 1): NScripter/ONScripter, Artemis, BGI/Ethornell, WillPlus/AdvHD, SiglusEngine,
# KiriKiri Z .scn (PSB, dipakai engine KIRIKIRI).
# Ditulis sendiri. Tata letak arsip Artemis (.pfs) dan BGI (.arc, kompresi DSC) mengikuti dokumentasi format
# di GARbro (lisensi MIT, (c) morkt). Prinsip: sumber selalu dibaca dari salinan ASLI, hasil ditulis ke folder game.
# ==========================================================
KODE_NSCRIPTER = re.compile(r"!s\d+|!sd|!w\d+|!d\d+|#[0-9A-Fa-f]{6}|[@\\]|[%$](?:\d+|[A-Za-z_]\w*)|/$", re.M)
KODE_ARTEMIS = re.compile(r"<#\d+>")
KODE_BGI = re.compile(tag_sudut(r"[^<>\n]{1,40}") + r"|\\[nrt]")


RE_UCAPAN_LATIN = re.compile(r"""["“].*[A-Za-z\u00c0-\u024f\u0400-\u04ff].*[.!?…,~-]["”]|[A-Z\u00c0-\u00de\u0410-\u042f][\w'’-]*(?:[?!]+|\.{3}|…)""", re.S)


def ucapan_latin(s):
    """Ucapan pendek yang jelas milik pemain: '"Huh?"', 'What?!', 'I...'. Pengenal dan nama aset tidak pernah berbentuk begini."""
    return bool(RE_UCAPAN_LATIN.fullmatch(s.strip()))


def teks_lain_vn(s):
    """Resep Asisten 'bahasa_lain': kalimat selain Jepang di skrip engine Jepang (rilis Inggris/Korea/Rusia/...)."""
    if not bahasa_latin_vn():
        return False
    if ucapan_latin(s):
        return True
    if not SET.get("asisten_bahasa_lain") and re.search(r"[A-Za-z0-9_]+[\\/][A-Za-z0-9_]|\.[A-Za-z0-9]{2,4}$|[{};=<>$|]|_\w", s.strip()):
        return False                                # hanya karena bahasa sumbernya Inggris/Spanyol: tetap seketat teks_sumber_vn
    k = kuat_teks(re.sub(r"@[A-Za-z]\w*?\d+|@[A-Za-z]|%[A-Z]{1,2}|\\[A-Za-z]", " ", s))      # kode umum skrip VN
    return k == 2 or k == 1 and (" " in s.strip() or not s.isascii() or s.strip()[-1:] in ".!?")


def teks_vn(s):
    """Potongan skrip VN yang tampil ke pemain menurut aksaranya (Jepang/Han selalu; lainnya lewat resep Asisten)."""
    return bool(JP.search(s)) or teks_lain_vn(s)


RE_KANA = re.compile(r"[\u3040-\u30ff]")
RE_VN_KALIMAT = re.compile(r"[。、！？!?…「」『』（）♪\s]")
RE_VN_ASET = re.compile(r"(?:BGM|SE|CG|EV|BG|FG|VO|VOICE|MOVIE|FACE|STAND|SCENE|MASK|EFF?|SCR|SYS)[ .:-]*\d+[A-Z]?", re.I)
RE_VN_BERKAS = re.compile(r"[\\/_]|\.[A-Za-z0-9]{2,4}$")
RE_NAMA_LATIN = re.compile(r"(?:\?{2,4}|[A-Z\u00c0-\u00de][\w'’.\-]*(?: (?:[A-Z\u00c0-\u00de][\w'’.\-]*|of|the|de|la|&|\d{1,2})){0,3})")


def aset_jp(s):
    """Nama aset atau pengenal yang memakai huruf Jepang ("立ち絵_春香", "背景/教室.png", "ＢＧＭ０１"), bukan teks ke pemain."""
    t = s.strip()
    if not t or RE_VN_KALIMAT.search(t) or re.search(r"\\[A-Za-z](?![A-Za-z0-9_])|<[a-z]+>", t):      # kode baris \\n: teks, bukan jalur
        return False
    n = unicodedata.normalize("NFKC", t)
    return bool(RE_VN_BERKAS.search(n) or RE_VN_ASET.fullmatch(n))


def bahasa_latin_vn():
    """Teks selain Jepang ikut diambil: bahasa sumbernya Inggris/Spanyol, atau Asisten sudah menemukannya."""
    return bool(SET.get("asisten_bahasa_lain")) or SET.get("bahasa_sumber") in ("Inggris", "Spanyol")


def nama_latin(s):
    t = s.strip()
    return len(t) <= 24 and "_" not in t and not re.search(r"\d{2}", t) and bool(RE_NAMA_LATIN.fullmatch(t))


BUKAN_NAMA_LATIN = set("""fade normal center left right top bottom default arial main start end wait stop play none true false title system
config save load on off yes no ok cancel next back skip auto menu scene chapter prologue epilogue black white red blue green yellow random
clear show hide open close init exit bgm se cg voice font times verdana tahoma meiryo wipe dissolve crossfade linear add sub""".split())


def nama_sebelum_dialog(urut):
    """urut [(kunci, teks)] seperti urutan skrip -> {kunci} string pendek berhuruf Latin yang menjadi nama pembicara:
    langsung disusul kalimat berkutip, atau (tiga kali atau lebih) disusul kalimat."""
    if not bahasa_latin_vn():
        latin = sum(1 for _k, s in urut if s.isascii() and s.count(" ") >= 2 and s.rstrip()[-1:] in ".!?\"'")
        if latin < 8 or latin < 3 * sum(1 for _k, s in urut if RE_KANA.search(s)):
            return set()
    calon, petik, kal, ikut, semua = {}, set(), Counter(), 0, 0
    for (k, s), (_k2, b) in zip(urut, urut[1:]):
        if nama_latin(s) and s.strip().lower() not in BUKAN_NAMA_LATIN:
            calon.setdefault(s, []).append(k)
            semua += 1
            if b.lstrip()[:1] in ('"', "“", "«", "'", "‘", "「", "(") and " " in b.strip():
                petik.add(s)
                ikut += 1
            elif not nama_latin(b) and (teks_sumber_vn(b) or ucapan_latin(b) or b.count(" ") >= 2 and b.rstrip()[-1:] in ".!?…"):
                kal[s] += 1
                ikut += 1
    if len(calon) >= 3 and ikut >= 8 and ikut * 5 >= semua * 4:
        return {k for s, daftar in calon.items() if s in petik or kal[s] for k in daftar}      # game ini selalu menulis nama lalu kalimat
    return {k for s, daftar in calon.items() if s in petik or kal[s] >= 3 and kal[s] * 5 >= len(daftar) * 4 for k in daftar}


def pisah_nama_ucapan(t, maks=24):
    """'春香「おはよう」' -> ('春香', '「おはよう」'). Narasi yang memuat kutipan ('彼は「はい」と言った。') tidak dipecah."""
    m = re.match(r"([^「」『』（）\n【】。、！？!?…]{1,%d})([「『].*)$" % maks, t, re.S)
    if not m:
        return None, t
    nm, isi = m.group(1), m.group(2)
    ekor = isi.rstrip()
    if re.search(r"[」』]", ekor) and ekor[-1:] not in "」』)）":
        return None, t                              # kalimat berlanjut sesudah kutipan: narasi
    if len(nm.strip()) > 2 and re.search(r"(?:[はがをもにとで]|[っいきしちりえけせてねめれ]た|した|んだ|から|って|という)$", nm.strip()) and \
            re.search(r"[\u4e00-\u9fff]", nm):
        return None, t
    return nm, isi


def potong_byte(b, n, enc):
    """Potong teks terenkode menjadi paling banyak n byte di batas huruf, bila bisa di batas kata."""
    if len(b) <= n:
        return b
    t = b[:n].decode(enc, "ignore")
    sp = t.rfind(" ")
    if sp > len(t) * 0.6:
        t = t[:sp]
    return t.encode(enc)


def tulis_atomik(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".sementara"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _u32(b, p):
    return int.from_bytes(b[p:p + 4], "little")


def enc_vn():
    """Enkoding teks skrip engine Jepang: Shift-JIS, kecuali resep Asisten menemukan game ini memakai enkoding lain
    (mis. rilis Mandarin GBK, Korea cp949)."""
    return SET.get("asisten_enkoding") or "cp932"


def teks_sjis_aman(s, enc=None):
    """Huruf yang tidak ada di enkoding skrip (Shift-JIS) diganti padanan ASCII-nya (é -> e), sisanya '?'."""
    enc = enc or enc_vn()
    out = []
    for ch in s:
        try:
            ch.encode(enc)
            out.append(ch)
        except UnicodeEncodeError:
            out.append(unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode() or "?")
    return "".join(out)


def _dekode_teks(raw):
    """-> (teks, encoding, bom). utf-8 bila valid (dan ada huruf non-ASCII), selain itu cp932. Byte aneh dipertahankan."""
    bom = raw.startswith(b"\xef\xbb\xbf")
    if bom:
        raw = raw[3:]
    if bom or any(b > 0x7f for b in raw[:65536]):
        try:
            return raw.decode("utf-8"), "utf-8", bom
        except UnicodeDecodeError:
            t = raw.decode("utf-8", "surrogateescape")       # UTF-8 dengan sedikit byte rusak tetap UTF-8
            rusak = len(re.findall("[\udc80-\udcff]", t))
            if bom or rusak * 50 < sum(1 for c in t if c > "\x7f"):
                return t, "utf-8", bom
    return raw.decode(enc_vn(), "surrogateescape"), enc_vn(), bom


def _enkode_teks(teks, enc, bom):
    if enc != "utf-8":
        try:
            return teks.encode(enc, "surrogateescape")
        except UnicodeEncodeError:                           # é, ñ, — dan sejenisnya tidak ada di enkoding ini: pakai padanannya
            return b"".join(x.encode(enc, "surrogateescape") if re.match("[\udc80-\udcff]", x) else teks_sjis_aman(x, enc).encode(enc, "replace")
                            for x in re.split("([\udc80-\udcff]+)", teks) if x)
    return (b"\xef\xbb\xbf" if bom else b"") + teks.encode("utf-8", "surrogateescape")


