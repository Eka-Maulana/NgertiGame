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


def ukuran_seharusnya(path):
    """Arsip/skrip VN yang daftar isinya di depan: ukuran file terkecil yang disebut daftar isi itu, atau None bila tidak bisa
    ditentukan. File yang lebih pendek berarti salinannya terpotong (unduhan atau penyalinan berhenti di tengah)."""
    u4 = struct.Struct("<I").unpack_from
    try:
        uk = os.path.getsize(path)
        with open(path, "rb") as f:
            k = f.read(min(uk, 1 << 22))
    except OSError:
        return None

    def tabel(awal, n, lebar, p_off, p_uk, dasar=0, nama=0):
        """Entri tetap: [nama][offset][ukuran]. None bila isinya tidak seperti daftar isi."""
        if not 0 < n <= 500000:
            return None
        akhir = awal + n * lebar
        for i in range(n):
            q = awal + i * lebar
            if q + lebar > len(k):
                return akhir if uk < akhir else None
            o, s = u4(k, q + p_off)[0], u4(k, q + p_uk)[0]
            nm = k[q:q + nama].split(b"\0")[0]
            if nama and (not nm or any(c < 0x20 for c in nm)) or o >= 0x7FFFFFFF or s >= 0x7FFFFFFF or dasar + o < awal:
                return None
            akhir = max(akhir, dasar + o + s)
        return akhir
    try:
        if k[:12] in (b"BURIKO ARC20", b"PackFile    "):
            lebar, nl = (0x80, 0x60) if k[:1] == b"B" else (0x20, 0x10)
            n = u4(k, 12)[0]
            return tabel(16, n, lebar, nl, nl + 4, 16 + lebar * n, nl)
        if k[:4] == b"KIF\0" and k[8:20] != b"__key__.dat\0":
            n = u4(k, 4)[0]
            a = [tabel(8, n, nl + 8, nl, nl + 4, 0, nl) for nl in (0x40, 0x20)]
            return next((x for x in a if x), None)
        if k[:3] == b"PAC" and k[3:4] in (b"\0", b"K"):
            n = u4(k, 4)[0]
            a = [tabel(12, n, nl + 12, nl, nl + 8, 0, nl) for nl in (0x20, 0x40)]
            return next((x for x in a if x), None)
        if k[:4] == b"YPF\0":
            return max([32 + u4(k, 12)[0]] + ([e[1] + e[2] for e in ypf_indeks(path, 1 << 40)] if uk >= 32 + u4(k, 12)[0] else []))
        if k[:10] == b"MajiroArcV" and k[10:11] in b"123":
            ver, n = k[10] - 0x30, u4(k, 16)[0]
            if ver > 1:
                return tabel(0x1C, n, 4 * (ver + 1), 4 * (ver - 1), 4 * ver)
            return u4(k, 0x1C + 8 * n + 4)[0] if 0x1C + 8 * n + 8 <= len(k) else 0x1C + 8 * n + 8
        if k[:4] == b"SCR\0":
            n, pertama = u4(k, 4)[0], u4(k, 8)[0]
            q = 0x10 + 16 * (n - 1)
            return pertama + (u4(bytes(c ^ 0xA5 for c in k[q + 12:q + 16]), 0)[0] if q + 16 <= len(k) else 0) if 0 < n < 500000 else None
        if k[:6] == b"Entis\x1a" and k[0x10:0x22] == b"Cotopha Image file":
            with open(path, "rb") as f:
                p = 0x40
                while p + 16 <= uk:
                    f.seek(p)
                    b = f.read(16)
                    if b[:8] == bytes(8):
                        return p
                    p += 16 + struct.unpack_from("<Q", b, 8)[0]
                return p
        if path.lower().endswith(".hcb"):
            n = u4(k, 0)[0]
            return n + 8 if 16 < n < 0x7FFFFFFF and k[4:5] and k[4] <= 0x27 else None
        if path.lower().endswith(".pck") and len(k) > 12:           # Circus: tabel (offset, ukuran) lalu tabel nama
            n = u4(k, 0)[0]
            return tabel(4, n, 8, 0, 4) if 0 < n <= 100000 and u4(k, 4)[0] == 4 + n * 0x48 else None
    except (struct.error, ValueError, IndexError):
        pass
    return None


def _indeks_wajar(path):
    """Daftar isinya terbuka dan bernama wajar: isi yang tampak acak hanyalah data terkompres, bukan file yang dienkripsi."""
    with open(path, "rb") as f:
        k = f.read(8)
        if k == b"MajiroAr":
            f.seek(20)
            f.seek(struct.unpack("<I", f.read(4).ljust(4, b"\0"))[0])
            return re.match(rb"[ -~\x80-\xfc]{1,60}\.\w{1,5}\0", f.read(80)) is not None
    if k[:4] in (b"KIF\0", b"PAC\0", b"PACK", b"BURI", b"Pack"):
        return True                                            # nama tiap entri sudah diperiksa di ukuran_seharusnya
    try:
        return k[:4] == b"YPF\0" and bool(ypf_indeks(path, 1 << 40))
    except (ValueError, struct.error, IndexError):
        return False


def berkas_terpotong(akar, dalam=2, maks=400):
    """-> [(rel, ukuran sekarang, ukuran seharusnya)]"""
    out, n = [], 0
    for r, ds, fs in os.walk(akar):
        if os.path.relpath(r, akar).count(os.sep) + 1 >= dalam and r != akar:
            ds[:] = []
        for f in sorted(fs):
            n += 1
            p = os.path.join(r, f)
            if n <= maks and f.lower().endswith(".pack") and os.path.basename(r).lower() == "gamedata":      # QLIE: daftar isinya di ujung file
                with open(p, "rb") as h:
                    h.seek(max(0, os.path.getsize(p) - 0x1C))
                    if b"FilePackVer" not in h.read(0x1C) and not tampak_acak(contoh_berkas(p)[64:]):
                        out.append((os.path.relpath(p, akar).replace(os.sep, "/"), os.path.getsize(p), 0))
                continue
            if n > maks or not re.search(r"(?i)\.(arc|int|pac|ypf|scd|csx|hcb|pck)$", f):
                continue
            mau = ukuran_seharusnya(p)
            if mau and mau > os.path.getsize(p) and (_indeks_wajar(p) or not tampak_acak(contoh_berkas(p)[64:4160])):
                out.append((os.path.relpath(p, akar).replace(os.sep, "/"), os.path.getsize(p), mau))
    return out


def _ket_terpotong(ada, mau):
    if not mau:
        return "tidak lengkap: bagian akhir yang memuat daftar isinya tidak ada"
    b = lambda x: f"{x / 1048576:.1f} MB" if x >= 1048576 else f"{x / 1024:.1f} KB"
    return f"terpotong: daftar isinya menyebut data sampai {b(mau)}, filenya hanya {b(ada)}"


def cek_terkunci_vn(pr, entries):
    """Sesudah pembaca engine selesai: arsip yang daftar isinya acak, atau (bila tidak ada teks sama sekali) file data yang acak."""
    d = pr.__dict__.setdefault("tak_terbaca", {})
    for rel, ada, mau in berkas_terpotong(pr.root):
        catat_tak_terbaca(pr, rel, "rusak", _ket_terpotong(ada, mau), "teks di bagian yang hilang")
    pola = _ARSIP_INDEKS_DEPAN.get(pr.engine)
    terbaca = {str(e.get("file") or "") for e in entries}
    if pola:
        dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
        for r, ds, fs in os.walk(pr.root):
            if os.path.relpath(r, pr.root).count(os.sep) >= 2:
                ds[:] = []
            for f in sorted(fs):
                p = os.path.join(r, f)
                rel = os.path.relpath(p, pr.root).replace(os.sep, "/")
                if not re.search(pola, f, re.I) or rel in d or any(t == rel or t.startswith(rel + "/") for t in terbaca) or os.path.abspath(p) in dibuat or os.path.getsize(p) < 1024:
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


# ---------- laporan Pencari Kunci: kenapa sebuah kunci tidak ditemukan
_SEBAB_KUNCI = {
    "enkripsi": ("Terenkripsi", "File ini memang dienkripsi pembuat game dan kuncinya tidak tersimpan dalam bentuk yang bisa dibaca di file game. "
                 "Jalan lain: folder game yang isinya sudah terbuka (versi lain atau rilis tanpa enkripsi), dukungan bahasa atau mod resmi, "
                 "atau minta file teksnya ke pembuat game."),
    "format": ("Format belum dikenal", "Isinya tidak acak, jadi kemungkinan besar bukan enkripsi: susunan filenya belum dikenal NgertiGame. "
               "Kirim catatan masalah dari menu supaya formatnya bisa ditambahkan."),
    "polos": ("Tidak terenkripsi", "File ini ternyata tidak terenkripsi, jadi tidak ada kunci yang perlu dicari."),
    "rusak": ("File tidak lengkap", "Salin ulang file ini dari sumbernya, lalu periksa lagi."),
}


def _sebab_isi(p, formal=False):
    """-> (sebab, keterangan) dari isi file. formal = kepala arsipnya sendiri menyatakan isinya dienkripsi."""
    try:
        b = contoh_berkas(p)
    except OSError:
        return "rusak", "file tidak bisa dibaca"
    if formal:
        return "enkripsi", ""
    kepala = b[:64]
    jenis, ket = nilai_tak_dikenal(kepala, b[64:] if len(b) > 4096 else b)
    if any(kepala.startswith(m) for m, _ in MAGIC_KOMPRES) or kepala.startswith(MAGIC_MEDIA):
        jenis, ket = nilai_tak_dikenal(kepala, b)
    return {"terkunci": "enkripsi", "kosong": "rusak", "lain": "format"}.get(jenis, "polos"), ket


def _pasang_sebab(h, sebab, ket=""):
    nama, saran = _SEBAB_KUNCI[sebab]
    h["sebab"], h["status_nama"] = sebab, nama
    if sebab == "polos":
        h["status"] = "polos"
    awal = "" if sebab in ("format", "polos", "rusak") else h["catatan"].rstrip(". ") + ". " if h["catatan"] else ""
    h["catatan"] = awal + (ket[:1].upper() + ket[1:] + ". " if ket else "") + saran
    return h


def _arsip_luput(root, engine):
    """Arsip yang tidak bisa dinilai pemeriksa kunci (jadi dulu tidak disebut sama sekali). -> [(nama engine, path, sebab, keterangan)]"""
    out = []
    ks = (".pck",) if engine == "GODOT" else (".pak", ".utoc") if engine == "UNREAL" else ()
    for p in _jalan(root, lambda f: f.endswith(ks), 200) if ks else ():
        try:
            if p.lower().endswith(".pck"):
                Pck(p)
            elif p.lower().endswith(".utoc"):
                if UeToc(p).terkunci:
                    out.append(("Unreal Engine", p, "enkripsi", "wadah IoStore (.utoc/.ucas) ini dienkripsi"))
            elif _ue_footer_mentah(p) is None:
                out.append(("Unreal Engine", p, *_sebab_isi(p)))
        except (ValueError, struct.error, IndexError, OSError) as ex:
            s, ket = _sebab_isi(p)
            if s != "enkripsi":
                s = "rusak" if s == "rusak" or re.search(r"terpotong|rusak", str(ex)) or isinstance(ex, (struct.error, IndexError)) else "format"
            out.append(("Godot" if engine == "GODOT" else "Unreal Engine", p, s, str(ex)[:120]))
    return out


def perjelas_hasil_kunci(root, engine, hasil, mendalam=False):
    """Hasil Pencari Kunci yang gagal diberi sebabnya: terenkripsi, format belum dikenal, ternyata tidak terenkripsi, atau file tidak
    lengkap. Tidak mencari kunci apa pun; hanya membaca kepala dan contoh isi file."""
    formal = re.compile(r"(?i)godot|unreal|rpg maker|catsystem|siglus|wolf")          # kepala arsipnya sendiri menandai enkripsi
    for h in hasil:
        if h["status"] != "gagal" or not mendalam and "Mode mendalam" in h["catatan"]:
            continue
        rel = next((x for x in [*h["file"], *h["sumber"].split(", ")] if x and os.path.isfile(os.path.join(root, *x.split("/")))), None)
        if h["file"] and not rel or not rel:
            _pasang_sebab(h, "enkripsi")                   # isi di dalam arsip (skrip XP3): sudah dinilai pemeriksanya
        else:
            _pasang_sebab(h, *_sebab_isi(os.path.join(root, *rel.split("/")), bool(formal.search(h["engine"]))))
    per = {}
    for nm, p, s, ket in _arsip_luput(root, engine):
        per.setdefault((nm, s, ket), []).append(os.path.relpath(p, root).replace(os.sep, "/"))
    if per and any(k[1] != "polos" for k in per):
        hasil[:] = [h for h in hasil if h["status"] != "polos"]
    for (nm, s, ket), fs in per.items():
        hasil.append(_pasang_sebab(_hasil(nm, "Arsip yang tidak terbaca", "", "gagal", fs[0], "", fs), s, ket))
    return hasil
