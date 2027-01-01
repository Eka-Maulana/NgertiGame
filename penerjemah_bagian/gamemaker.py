# Bagian dari penerjemah.py (gamemaker). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# GAMEMAKER (data.win / game.droid / game.unx / game.ios): tabel teks STRG
# ==========================================================
GM_NAMA_DATA = ("data.win", "game.droid", "game.unx", "game.ios", "data.droid")
KODE_GM = re.compile(r"\\[nrt#\"']|#|\[[^\[\]\n]{1,40}\]|%[sd0-9]|\{[0-9a-zA-Z_]{1,20}\}|\$[0-9]")
RE_GM_JEPANG = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\uff01-\uff9f]")
RE_GM_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*")
RE_GM_BUKAN = re.compile(r"(?i)^(gml_|spr_|obj_|snd_|rm_|scr_|bg_|fnt_|sh_|tl_|seq_|@@)|"
                         r"\.(png|jpg|ogg|wav|mp3|ini|json|txt|csv|sav|dat|ttf|otf|gml|yy)$|^[a-z]+://")
RE_GM_SHADER = re.compile(r"gl_|uniform\s|varying\s|attribute\s|precision\s|#define|#version|void\s+main|float\d")


def gm_file(root):
    for n in GM_NAMA_DATA:
        p = ci(root, n)
        if p and os.path.isfile(p):
            with open(p, "rb") as f:
                if f.read(4) == b"FORM":
                    return p
    return None


def gm_cek(d, isi):
    return any(f.lower() in GM_NAMA_DATA and os.path.isfile(os.path.join(d, f)) for f in isi)


def gm_chunk(b):
    """-> {nama: (awal_data, ukuran)} dan urutan nama."""
    if b[:4] != b"FORM":
        raise ValueError("bukan data GameMaker (FORM)")
    akhir = 8 + struct.unpack_from("<I", b, 4)[0]
    p, out, urut = 8, {}, []
    while p + 8 <= min(akhir, len(b)):
        nm = b[p:p + 4].decode("latin-1")
        n = struct.unpack_from("<I", b, p + 4)[0]
        out[nm] = (p + 8, n)
        urut.append(nm)
        p += 8 + n
    if "STRG" not in out:
        raise ValueError("chunk STRG tidak ada")
    return out, urut


def gm_teks(b):
    """-> [(indeks, pointer_ke_panjang, teks)] dari STRG."""
    ch, _ = gm_chunk(b)
    a, _ = ch["STRG"]
    n = struct.unpack_from("<I", b, a)[0]
    out = []
    for i in range(n):
        ptr = struct.unpack_from("<I", b, a + 4 + 4 * i)[0]
        if ptr + 4 > len(b):
            continue
        ln = struct.unpack_from("<I", b, ptr)[0]
        raw = b[ptr + 4:ptr + 4 + ln]
        try:
            out.append((i, ptr, raw.decode("utf-8")))
        except UnicodeDecodeError:
            pass
    return out


def gm_layak(t):
    s = t.strip()
    if len(s) < 2 or "\0" in t:
        return False
    if RE_GM_SHADER.search(t) or RE_GM_BUKAN.search(s):
        return False
    if RE_GM_JEPANG.search(t):
        return not re.search(r"[/\\]\S*\.\w{2,4}$", s)
    if RE_GM_IDENT.fullmatch(s) and not re.fullmatch(r"[A-Z][a-z]+\.", s):
        return False                                        # nama aset/variabel/fungsi
    if not re.search(r"[A-Za-z]{2}", s):
        return False
    if re.search(r"[;{}=]|\)\s*\(|^\s*(var|if|return|function)\b", s):
        return False                                        # potongan kode
    return bool(re.search(r"\s|[.!?…,:]$|[.!?]\s", s))


KODE_GM_LONGGAR = re.compile(r"\^\d|\\[A-Za-z]\d?|/%+$|%%$|/$|" + tag_sudut(r"/?[A-Za-z][^<>\n]{0,40}") + r"|@[A-Za-z]\d?|" + KODE_GM.pattern)


def kode_gm():
    return KODE_GM_LONGGAR if SET.get("asisten_gm_longgar") else KODE_GM


def gm_layak_asisten(t):
    """Resep Asisten 'gm_longgar': kalimat berisi kode warna/isian/penanda yang ditolak aturan biasa."""
    s = t.strip()
    if gm_layak(t):
        return True
    if not SET.get("asisten_gm_longgar") or "\0" in t or RE_GM_SHADER.search(t) or RE_GM_BUKAN.search(s) or RE_GM_IDENT.fullmatch(s):
        return False
    return kuat_teks(KODE_GM_LONGGAR.sub(" ", s)) == 2


def gm_ekstrak(pr):
    p = gm_file(pr.root)
    if p is None:
        for n in GM_NAMA_DATA:
            q = ci(pr.root, n)
            if q and os.path.isfile(q):
                catat_gagal(pr, pr.rel(q), q, "semua teks game")
        return []
    b = _baca_peta(pr.cadangkan(p))
    rel = pr.rel(p)
    out = []
    try:
        ch, _ = gm_chunk(b)
        teks = gm_teks(b)
    except (ValueError, struct.error) as ex:
        catat_gagal(pr, rel, p, "semua teks game", ex if isinstance(ex, struct.error) else struct.error(str(ex)))
        return []
    try:
        info = gm_kode_pakai(b, ch)
    except (struct.error, IndexError, KeyError, ValueError):
        catat_galat_diam()
        info = None
    for i, _, t in teks:
        if gm_putus(i, t, info):
            out.append(entri(rel, f"S{i}", t, "dialog"))
    for h in lepas_cari(pr, out):                          # file bahasa di samping data.win (lang_en.json, .csv, .ini, ...)
        teks_l = _lepas_baca(pr, os.path.join(pr.root, *h["rel"].split("/")))[0]
        tambah = lepas_entri(h["rel"], teks_l) if teks_l else []
        out += tambah
        print(f"  {h['rel']}: {len(tambah)} teks dari file bahasa di samping data game.")
    if not out:
        print("  STRG tidak berisi teks cerita. Bila game dibuat dengan YYC, teks tersimpan di kode mesin (tidak bisa).")
    return out


def gm_inject(pr, entries, lap):
    p = gm_file(pr.root)
    if p is None:
        return 0
    rel = pr.rel(p)
    daftar = {e["path"]: e for e in entries if e["file"] == rel}
    if not daftar:
        return 0
    asli = pr.cadangkan(p)
    b = _baca_peta(asli)                                   # data.win bisa ratusan MB: hanya potongan yang berubah yang dipegang
    ch, urut = gm_chunk(b)
    a, _ = ch["STRG"]
    tambahan, ubah, panjang_kini = bytearray(), [], {}
    dasar = len(b)
    pad = (-dasar) % 4
    dasar += pad
    tambahan += bytes(pad)
    for i, ptr, t in gm_teks(b):
        e = daftar.get(f"S{i}")
        if not e:
            continue
        tl = terjemahan_valid(e, kode_gm(), lap)
        if tl is None:
            continue
        baru = tl.encode("utf-8")
        lama = panjang_kini.get(ptr)
        if lama is None:
            lama = struct.unpack_from("<I", b, ptr)[0]
        if len(baru) <= lama:
            # muat di tempat: konten tetap di alamat yang sama (rujukan lain ke string ini tetap sah)
            ubah.append((ptr, struct.pack("<I", len(baru)) + baru + bytes(lama - len(baru) + 1)))
            panjang_kini[ptr] = len(baru)
        else:
            # lebih panjang: taruh di ujung file (di dalam chunk terakhir), pointer STRG diarahkan ke sana
            posisi = dasar + len(tambahan)
            tambahan += struct.pack("<I", len(baru)) + baru + b"\0"
            tambahan += bytes((-len(tambahan)) % 4)
            ubah.append((a + 4 + 4 * i, struct.pack("<I", posisi)))
        lap.dipakai += 1
    if len(tambahan) > pad:
        terakhir = urut[-1]
        aw, uk = ch[terakhir]
        if aw + uk != len(b):
            raise ValueError("data GameMaker tidak berakhir di chunk terakhir; tidak aman ditambah")
        ubah += [(aw - 4, struct.pack("<I", uk + len(tambahan))), (4, struct.pack("<I", len(b) + len(tambahan) - 8))]
    else:
        tambahan = b""
    b = None
    sementara = p + ".sementara"
    try:
        shutil.copyfile(asli, sementara)
        with open(sementara, "r+b") as f:
            for posisi, isi in ubah:
                f.seek(posisi)
                f.write(isi)
            f.seek(0, 2)
            f.write(tambahan)
        os.replace(sementara, p)
    finally:
        if os.path.exists(sementara):
            os.remove(sementara)
    return 1


