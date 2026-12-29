# ---------------------------------------------------------------------------
# File yang tidak bisa dibaca: dibedakan antara terkunci (dienkripsi pembuat game), hanya terkompres, rusak/terpotong,
# dan format baru yang belum dikenal. Dipakai semua engine.
# - File terkunci hanya DIKENALI dan DIJELASKAN: tidak dibuka, tidak ditulis saat Inject, dan tidak menghentikan
#   pembacaan file lain.
# - Hasilnya dicatat di pr.terkunci, dicetak sekali di akhir Ambil teks, dan disimpan di _kerja/<game>/file_terkunci.txt.
# ---------------------------------------------------------------------------
MAGIC_KOMPRES = ((b"\x1f\x8b", "gzip"), (b"\x28\xb5\x2f\xfd", "zstd"), (b"\x04\x22\x4d\x18", "lz4"), (b"PK\x03\x04", "zip"), (b"PK\x05\x06", "zip"),
                 (b"7z\xbc\xaf\x27\x1c", "7z"), (b"Rar!", "rar"), (b"\xfd7zXZ", "xz"), (b"BZh", "bzip2"))
MAGIC_MEDIA = (b"\x89PNG", b"\xff\xd8\xff", b"OggS", b"RIFF", b"ID3", b"\xff\xfb", b"\xff\xf3", b"GIF8", b"DDS ", b"FSB5", b"fLaC", b"\x1aE\xdf\xa3", b"wOFF",
               b"OTTO", b"\0\1\0\0\0", b"BM", b"qoif", b"\xabKTX", b"BKHD", b"AKPK", b"%PDF", b"SQLite format 3")
RE_VERSI_WAJAR = re.compile(rb"^[\x20-\x7e]{1,40}\0")


def entropi_bit(b):
    """Rata-rata bit informasi per byte (0..8)."""
    n = len(b)
    if not n:
        return 0.0
    return -sum(c / n * math.log2(c / n) for c in Counter(b).values())


def tampak_acak(b):
    """Isi yang rata acak seperti hasil enkripsi (atau kompresi). Contoh pendek dinilai terhadap batas sampelnya:
    n byte acak punya entropi kira-kira 8 - 184/n bit."""
    n = len(b)
    if n < 256:
        return False
    return entropi_bit(b) > 8 - 184 / n - (0.35 if n < 2048 else 0.12 if n < 16384 else 0.05)


def contoh_berkas(path, tiap=16384):
    """Potongan awal, tengah, akhir file (memori kecil)."""
    n = os.path.getsize(path)
    with open(path, "rb") as f:
        a = f.read(tiap)
        if n <= tiap * 3:
            return a + f.read()
        f.seek(n // 2)
        t = f.read(tiap)
        f.seek(n - tiap)
        return a + t + f.read(tiap)


def nilai_tak_dikenal(kepala, contoh=None):
    """File yang formatnya tidak dikenali pembaca engine -> (jenis, penjelasan).
    jenis: "terkunci" | "kompres" | "media" | "kosong" | "teks" | "lain"."""
    b = bytes(contoh if contoh is not None else kepala)
    if not b or not any(b):
        return "kosong", "isinya kosong (nol semua)"
    for m, nm in MAGIC_KOMPRES:
        if kepala.startswith(m):
            return "kompres", f"terkompres {nm}, bukan terkunci"
    if kepala.startswith(MAGIC_MEDIA) or kepala[4:8] == b"ftyp":
        return "media", "gambar/suara/video biasa"
    if kepala[:1] == b"\x78" and len(kepala) > 1 and (kepala[0] * 256 + kepala[1]) % 31 == 0:
        try:
            if zlib.decompressobj().decompress(b[:4096]):
                return "kompres", "terkompres zlib, bukan terkunci"
        except zlib.error:
            pass
    if tampak_acak(b):
        return "terkunci", "isinya acak seluruhnya tanpa tanda format apa pun: dienkripsi pembuat game"
    try:
        t = b[:4000].decode("utf-8", "ignore")
        if t and sum(c.isprintable() or c in "\r\n\t" for c in t) > 0.95 * len(t):
            return "teks", "berisi teks biasa"
    except Exception:
        pass
    return "lain", "formatnya tidak dikenal"


_KET_JENIS = {"terkunci": "terkunci", "rusak": "rusak atau tidak lengkap", "baru": "format baru yang belum dikenal", "kompres": "kompresi yang belum didukung"}


def catat_tak_terbaca(pr, rel, jenis, alasan, bagian=""):
    """jenis: terkunci | rusak | baru | kompres. bagian = isi yang ikut tidak terambil, mis. "dialog bab 3"."""
    d = pr.__dict__.setdefault("tak_terbaca", {})
    d[rel] = (jenis, alasan, bagian)


def catat_gagal(pr, rel, sumber, bagian, ex=None):
    """File yang gagal dibaca pembaca engine-nya: tentukan sendiri terkunci, terkompres, rusak, atau format baru.
    sumber = path file atau isinya (bytes)."""
    try:
        b = bytes(sumber) if isinstance(sumber, (bytes, bytearray)) else contoh_berkas(sumber)
    except OSError:
        b = b""
    jenis, ket = nilai_tak_dikenal(b[:64], b)
    if jenis == "teks" and re.fullmatch(rb"[A-Za-z0-9+/=\r\n_-]{200,}", b[:4000].strip()):
        jenis, ket = "terkunci", "isinya deretan huruf acak: disandikan pembuat game"
    if jenis not in ("terkunci", "kompres"):
        rusak = jenis == "kosong" or isinstance(ex, (zlib.error, struct.error, EOFError, IndexError, UnicodeDecodeError))
        jenis, ket = ("rusak", ket if jenis == "kosong" else "isinya terpotong atau tidak lengkap") if rusak else \
            ("baru", f"{ket or 'formatnya tidak dikenal'}" + (f" ({str(ex)[:60]})" if ex else ""))
    catat_tak_terbaca(pr, rel, jenis, ket, bagian)
    return jenis


def lewati_berkas(pr, rel, ex, bagian="dialog di file itu", data=None):
    """Satu file skrip/arsip gagal dibaca saat Ambil teks: dicatat dengan penjelasan, file lain tetap jalan.
    rel boleh "arsip/skrip di dalamnya": bila skripnya sendiri yang gagal, sebut skripnya."""
    p = os.path.join(pr.root, *str(rel).replace("::", "/").split("/"))
    if data is None and os.path.isfile(p):
        data = pr.cadangkan(p)
    if data is None or not len(data):
        jenis = "rusak" if isinstance(ex, (zlib.error, struct.error, EOFError, IndexError)) else "baru"
        catat_tak_terbaca(pr, str(rel), jenis, "isinya terpotong atau tidak lengkap" if jenis == "rusak" else f"tidak dikenali ({str(ex)[:60]})", bagian)
        return jenis
    if isinstance(data, (bytes, bytearray)) and len(data) > 65536:
        data = bytes(data[:32768]) + bytes(data[-32768:])
    return catat_gagal(pr, str(rel), data, bagian, ex)


# arsip yang daftar isinya polos di depan file: bila bagian itu acak, arsipnya dikunci
_ARSIP_INDEKS_DEPAN = {"BGI": r"\.arc$", "ARTEMIS": r"\.pfs(\.\d{3})?$", "CIRCUS": r"\.pck$", "WILLPLUS": r"\.arc$", "MAJIRO": r"\.arc$",
                       "NEXAS": r"\.pac$", "SOFTPAL": r"\.pac$", "HEXENHAUS": r"\.arc$", "SILKY": r"\.arc$", "RM2K": r"\.(lmu|ldb)$"}
_RE_BUKAN_DATA = re.compile(r"(?i)\.(exe|dll|so|ttf|otf|ttc|png|jpe?g|bmp|ogg|mp3|wav|wma|mp4|mpg|avi|wmv|webm|zip|7z|rar|pdf|sav|ico|cur|lnk|url)$")


def berkas_acak(akar, dalam=2, maks=400):
    """File data (bukan media, program, atau arsip umum) yang seluruh contoh isinya acak. -> [rel]"""
    out, n = [], 0
    for r, ds, fs in os.walk(akar):
        kep = os.path.relpath(r, akar)
        if kep != "." and kep.count(os.sep) + 1 >= dalam:
            ds[:] = []
        for f in sorted(fs):
            p = os.path.join(r, f)
            n += 1
            if n > maks or _RE_BUKAN_DATA.search(f):
                continue
            try:
                if os.path.getsize(p) < 1024:
                    continue
                b = contoh_berkas(p)
            except OSError:
                continue
            if not b.startswith(MAGIC_MEDIA) and not any(b.startswith(m) for m, _ in MAGIC_KOMPRES) and tampak_acak(b[64:]):
                out.append(os.path.relpath(p, akar).replace(os.sep, "/"))
    return out


def cek_terkunci_vn(pr, entries):
    """Sesudah pembaca engine selesai: arsip yang daftar isinya acak, atau (bila tidak ada teks sama sekali) file data yang acak."""
    d = pr.__dict__.setdefault("tak_terbaca", {})
    pola = _ARSIP_INDEKS_DEPAN.get(pr.engine)
    if pola:
        dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
        for r, ds, fs in os.walk(pr.root):
            if os.path.relpath(r, pr.root).count(os.sep) >= 2:
                ds[:] = []
            for f in sorted(fs):
                p = os.path.join(r, f)
                rel = os.path.relpath(p, pr.root).replace(os.sep, "/")
                if not re.search(pola, f, re.I) or rel in d or os.path.abspath(p) in dibuat or os.path.getsize(p) < 1024:
                    continue
                with open(pr.cadangkan(p) if pr.engine == "RM2K" else p, "rb") as h:
                    b = h.read(4160)
                if tampak_acak(b[64:]):
                    catat_tak_terbaca(pr, rel, "terkunci", "daftar isi atau datanya acak: dienkripsi pembuat game", "teks di file itu")
    if not entries and not any(v[0] == "terkunci" for v in d.values()):
        for rel in berkas_acak(pr.root)[:5]:
            if rel not in d or d[rel][0] != "terkunci":
                catat_tak_terbaca(pr, rel, "terkunci", "isinya acak seluruhnya: dienkripsi pembuat game", "teks di file itu")


def daftar_terkunci(pr):
    return {k: v for k, v in (getattr(pr, "tak_terbaca", None) or {}).items() if v[0] == "terkunci"}


def lapor_tak_terbaca(pr, ada_teks=None):
    """Cetak satu ringkasan yang jelas: file mana, kunci jenis apa, apa yang tidak ikut, dan jalan yang tersedia."""
    d = getattr(pr, "tak_terbaca", None) or {}
    f = os.path.join(pr.kerja, "file_terkunci.txt")
    if not d:
        try:
            if os.path.exists(f):
                os.remove(f)
        except OSError:
            pass
        return
    urut = sorted(d.items(), key=lambda x: (x[1][0] != "terkunci", x[0]))
    for jenis in ("terkunci", "rusak", "baru", "kompres"):
        g = [(k, v) for k, v in urut if v[0] == jenis]
        if not g:
            continue
        print(f"  [{'Terkunci' if jenis == 'terkunci' else 'Dilewati'}] {len(g)} file {_KET_JENIS[jenis]}; file lain tetap diproses:")
        per = {}
        for k, (_, al, bg) in g:
            per.setdefault((al, bg), []).append(k)
        for (al, bg), ks in list(per.items())[:6]:
            nm = ", ".join(os.path.basename(k.split("::")[-1]) or k for k in ks[:4]) + (f" dan {len(ks) - 4} lagi" if len(ks) > 4 else "")
            print(f"    - {nm} ({_KET_JENIS[jenis]}): {al}." + (f" Yang tidak ikut: {bg}." if bg else ""))
        if jenis == "terkunci":
            print("    File itu tidak dibuka dan tidak diubah saat Inject. " + ("Teks lain di game ini tetap bisa diterjemahkan. " if ada_teks else "") +
                  "Jalan yang ada: pakai folder game yang isinya memang sudah terbuka (versi lain atau rilis tanpa enkripsi), "
                  "dukungan bahasa atau mod resmi game, atau minta file teksnya ke pembuat game.")
        elif jenis == "rusak":
            print("    Salin ulang file itu dari sumbernya, lalu Ambil teks lagi.")
    try:
        os.makedirs(pr.kerja, exist_ok=True)
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("File yang tidak dibaca dan tidak diubah NgertiGame\n\n" + "\n".join(
                f"{k}\t{_KET_JENIS[j]}\t{al}" + (f"\ttidak ikut: {bg}" if bg else "") for k, (j, al, bg) in urut) + "\n")
    except OSError:
        pass
