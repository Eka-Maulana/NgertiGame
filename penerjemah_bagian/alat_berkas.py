# Bagian dari penerjemah.py (alat_berkas). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# ALAT BERKAS: periksa berkas/folder, uji format, pindai terjemahan, bandingkan folder, penampil hex
# ==========================================================
# Semua alat hanya membaca, kecuali Bandingkan folder yang menyalin berkas berubah/baru ke folder tujuan pilihan
# pengguna. Data terenkripsi hanya dikenali dan disebut, tidak pernah dibuka; tidak ada pencari kunci enkripsi.
import random

REL_ALAT = "_alat"
_MOJIBAKE = re.compile(r"(?:Ã[\x80-\xbf]|ã[\x80-\x83][\x80-\xbf]|ï¼|â€|Â[\xa0-\xbf])")


def dir_alat():
    d = os.path.join(KERJA, REL_ALAT)
    os.makedirs(d, exist_ok=True)
    return d


def simpan_laporan_alat(nama, baris):
    """Tulis laporan alat ke _kerja/_alat/<nama>_<waktu>.txt supaya bisa disalin/dibagikan. -> path"""
    p = os.path.join(dir_alat(), f"{nama}_{time.strftime('%Y%m%d_%H%M%S')}.txt")
    with open(p, "w", encoding="utf-8") as o:
        o.write("\n".join(baris) + "\n")
    return p


def _sha256_berkas(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(4 << 20), b""):
            h.update(b)
    return h.hexdigest()


def kenali_format(path, kepala=None, ekor=None):
    """-> (format, engine) dari tanda tangan isi berkas (bukan hanya ekstensi)."""
    if kepala is None:
        with open(path, "rb") as f:
            kepala = f.read(4096)
            try:
                f.seek(-64, 2)
                ekor = f.read(64)
            except OSError:
                ekor = kepala
    low = os.path.basename(path).lower()
    tanda = [
        (b"UnityFS\0", "Bundle UnityFS", "Unity"), (b"UnityWeb", "Bundle UnityWeb", "Unity"),
        (b"UnityRaw", "Bundle UnityRaw", "Unity"), (XP3_MAGIC[:4], "Arsip XP3", "Kirikiri"),
        (b"GDPC", "Arsip PCK", "Godot"), (b"RPA-", "Arsip RPA", "Ren'Py"), (b"RGSSAD\0", "Arsip RGSS", "RPG Maker XP/VX/Ace"),
        (b"\x89PNG", "Gambar PNG", ""), (b"\xff\xd8\xff", "Gambar JPEG", ""), (b"OggS", "Audio/Video OGG", ""),
        (b"RIFF", "RIFF (WAV/WEBP/AVI)", ""), (b"PK\x03\x04", "ZIP/APK", ""), (b"\x1aE\xdf\xa3", "Video WebM/MKV", ""),
        (b"\xfe\xfe", "Teks Kirikiri tersamar", "Kirikiri"), (b"RSRC", "Resource biner Godot", "Godot"),
        (b"RSCC", "Resource Godot terkompresi", "Godot"), (b"TLG", "Gambar TLG", "Kirikiri"),
    ]
    for m, fmt, eng in tanda:
        if kepala.startswith(m):
            return fmt, eng
    if kepala[:4] == b"FORM" and b"GEN8" in kepala[:64]:
        return "Data GameMaker (data.win)", "GameMaker"
    if len(kepala) >= 4 and struct.unpack_from("<I", kepala, 0)[0] == IL2CPP_MAGIC:
        return "Metadata IL2CPP", "Unity"
    if kepala[4:8] in (b"ftyp",):
        return "Video MP4", ""
    if ekor and len(ekor) >= 4 and ekor[-4:] == b"GDPC":
        return "PCK Godot tertanam", "Godot"
    if ekor and struct.pack("<I", UE_PAK_MAGIC) in ekor:
        return "Arsip PAK", "Unreal"
    if low.endswith(".wolf"):
        return "Arsip Wolf", "Wolf RPG"
    if kepala[:3] == b"\xef\xbb\xbf" or kepala[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return "Teks", ""
    if kepala and _seperti_teks(kepala):
        return "Teks", ""
    return "Biner tidak dikenal", ""


def _seperti_teks(b):
    if b"\0" in b:
        return False
    if sum(32 <= c < 127 or c in (9, 10, 13) for c in b) >= 0.9 * len(b):
        return True
    for enc in ("utf-8", "cp932"):
        try:
            t = b.decode(enc)
        except UnicodeDecodeError as ex:
            if ex.start < len(b) - 4:
                continue
            t = b[:ex.start].decode(enc)
        return sum(ch.isprintable() or ch in "\t\r\n" for ch in t) >= 0.95 * max(1, len(t))
    return False


def _encoding_teks(b):
    if b[:3] == b"\xef\xbb\xbf":
        return "UTF-8 (BOM)", b[3:].decode("utf-8", "replace")
    if b[:2] == b"\xff\xfe":
        return "UTF-16LE", b[2:].decode("utf-16-le", "replace")
    if b[:2] == b"\xfe\xff":
        return "UTF-16BE", b[2:].decode("utf-16-be", "replace")
    try:
        return "UTF-8", b.decode("utf-8")
    except UnicodeDecodeError:
        pass
    try:
        return "Shift-JIS", b.decode("cp932")
    except UnicodeDecodeError:
        return "tidak dikenal", b.decode("latin-1")


def periksa_berkas(path):
    """Periksa satu berkas -> dict(format, engine, ukuran, sha256, status, catatan[], isi{})."""
    hasil = {"path": path, "nama": os.path.basename(path), "ukuran": os.path.getsize(path), "catatan": [],
             "status": "SEHAT", "isi": {}}
    fmt, eng = kenali_format(path)
    hasil["format"], hasil["engine"] = fmt, eng
    hasil["sha256"] = _sha256_berkas(path) if hasil["ukuran"] <= 1024 * 2 ** 20 else "(berkas > 1 GB, dilewati)"
    with open(path, "rb") as f:
        contoh = f.read(65536)
    ent = _entropi(contoh)
    hasil["entropi"] = round(ent, 2)
    jelek = lambda s, t: (hasil["catatan"].append(t), hasil.update(status=s if hasil["status"] != "MASALAH" else "MASALAH"))
    try:
        if fmt == "Arsip XP3":
            with open(path, "rb") as f:
                idx = xp3_indeks(f)
            hasil["isi"]["jumlah berkas"] = len(idx)
            prot = sum(1 for _, (_, p) in idx.items() if p)
            asli = sum(sum(s[2] for s in segs) for segs, _ in idx.values())
            padat = sum(sum(s[3] for s in segs) for segs, _ in idx.values())
            hasil["isi"]["ukuran isi"] = f"{fmt_ukuran(asli)} (terkompresi {fmt_ukuran(padat)})"
            if prot:
                jelek("PERINGATAN", f"{prot} berkas ditandai terlindungi/terenkripsi (tidak dibuka)")
            hasil["isi"]["jenis teratas"] = _jenis_teratas(idx)
        elif fmt in ("Arsip PCK", "PCK Godot tertanam"):
            pk = Pck(path)
            hasil["isi"]["versi Godot"] = ".".join(map(str, pk.godot))
            if pk.terenkripsi:
                jelek("PERINGATAN", "indeks PCK terenkripsi (tidak dibuka)")
            else:
                hasil["isi"]["jumlah berkas"] = len(pk.files)
                enk = sum(1 for v in pk.files.values() if v[3] & 1)
                if enk:
                    jelek("PERINGATAN", f"{enk} berkas terenkripsi (tidak dibuka)")
                rusak = [n for n, v in pk.files.items() if v[0] + v[1] > hasil["ukuran"]]
                if rusak:
                    jelek("MASALAH", f"{len(rusak)} berkas menunjuk ke luar arsip (arsip terpotong/rusak)")
                hasil["isi"]["jenis teratas"] = _jenis_teratas(pk.files)
        elif fmt == "Arsip PAK":
            with open(path, "rb") as fh:
                pk = UePak(_UeJendela(fh, 0, hasil["ukuran"]), hasil["nama"])
                hasil["isi"]["versi pak"] = pk.versi
                hasil["isi"]["jumlah berkas"] = len(pk.entri)
                if pk.enkrip_indeks:
                    jelek("PERINGATAN", "indeks PAK terenkripsi (tidak dibuka)")
                enk = sum(1 for e in pk.entri.values() if e.get("enkrip"))
                if enk:
                    jelek("PERINGATAN", f"{enk} berkas terenkripsi AES (tidak dibuka)")
                if pk.kompresi:
                    hasil["isi"]["kompresi"] = ", ".join(x for x in pk.kompresi if x)
        elif fmt.startswith("Bundle UnityFS"):
            ub = UfsBundle(path)
            hasil["isi"]["versi UnityFS"] = ub.versi
            hasil["isi"]["engine"] = ub.mesin
            hasil["isi"]["jumlah node"] = len(ub.node)
            hasil["isi"]["blok"] = len(ub.blok)
            if ub.akhir_data > hasil["ukuran"]:
                jelek("MASALAH", "data blok melewati akhir berkas (terpotong/rusak)")
        elif fmt == "Arsip RPA":
            idx = rpa_indeks(path)
            hasil["isi"]["jumlah berkas"] = len(idx)
            hasil["isi"]["jenis teratas"] = _jenis_teratas(idx)
        elif fmt.startswith("Data GameMaker"):
            b = _baca(path, "rb")
            ch, urut = gm_chunk(b)
            hasil["isi"]["chunk"] = ", ".join(urut)
            hasil["isi"]["string STRG"] = len(gm_teks(b))
            aw, uk = ch[urut[-1]]
            if aw + uk != len(b):
                jelek("PERINGATAN", "data tidak berakhir di chunk terakhir")
        elif fmt == "Metadata IL2CPP":
            with open(path, "rb") as f:
                versi, lit = il2cpp_literal_baca(f.read())
            hasil["isi"]["versi metadata"] = versi
            hasil["isi"]["string literal"] = len(lit)
        elif fmt == "Teks" or fmt == "Teks Kirikiri tersamar":
            raw = _baca(path, "rb")
            if fmt == "Teks Kirikiri tersamar":
                raw = kiri_buka_teks(raw)
            enc, t = _encoding_teks(raw[:2 ** 20])
            hasil["isi"]["encoding"] = enc
            hasil["isi"]["baris"] = t.count("\n") + 1
            if enc == "tidak dikenal":
                jelek("PERINGATAN", "encoding teks tidak dikenali")
            if len(_MOJIBAKE.findall(t)) >= 3:
                jelek("PERINGATAN", "kemungkinan salah kode (huruf rusak/mojibake), mis. teks UTF-8 yang dibaca sebagai "
                                    "Shift-JIS/ANSI")
        elif fmt == "Biner tidak dikenal" and ent > 7.5 and hasil["ukuran"] >= 4096:
            jelek("PERINGATAN", "isi acak sempurna: kemungkinan terenkripsi atau terkompresi (tidak dibuka)")
    except Exception as ex:
        jelek("MASALAH", f"tidak bisa dibaca sebagai {fmt}: {str(ex)[:80]} (rusak, terpotong, atau versi belum didukung)")
    return hasil


def _jenis_teratas(nama_nama, n=6):
    c = Counter(os.path.splitext(str(x))[1].lower() or "(tanpa)" for x in nama_nama)
    return ", ".join(f"{k} x{v}" for k, v in c.most_common(n))


def laporan_periksa_berkas(h):
    b = [f"Berkas: {h['path']}", f"Status: {h['status']}", f"Format: {h['format']}" + (f" ({h['engine']})" if h["engine"] else ""),
         f"Ukuran: {fmt_ukuran(h['ukuran'])} ({h['ukuran']} byte)", f"SHA-256: {h['sha256']}", f"Entropi: {h['entropi']} bit/byte"]
    b += [f"{k}: {v}" for k, v in h["isi"].items()]
    b += [f"[!] {c}" for c in h["catatan"]]
    return b


def periksa_folder(path, maks_berkas=20000):
    """Periksa semua berkas di folder -> (ringkasan dict, [hasil per arsip/skrip])."""
    jml, ukuran, per_fmt, eks, besar, per_eng = 0, 0, Counter(), Counter(), [], Counter()
    detail = []
    n_folder = 0
    for r, ds, fs in os.walk(path):
        ds[:] = [d for d in ds if not d.startswith(".")]
        n_folder += len(ds)
        for f in fs:
            p = os.path.join(r, f)
            try:
                u = os.path.getsize(p)
            except OSError:
                continue
            jml += 1
            ukuran += u
            eks[os.path.splitext(f)[1].lower() or "(tanpa)"] += 1
            besar.append((u, os.path.relpath(p, path)))
            if jml > maks_berkas:
                continue
            try:
                fmt, eng = kenali_format(p)
            except OSError:
                continue
            per_fmt[fmt] += 1
            if eng:
                per_eng[eng] += 1
            if fmt.startswith(("Arsip", "Bundle", "PCK", "Data GameMaker", "Metadata", "Teks Kirikiri")) or \
                    (fmt == "Teks" and f.lower().endswith((".ks", ".tjs", ".rpy", ".json", ".csv", ".txt", ".scn"))
                     and u <= 8 * 2 ** 20) or (fmt == "Biner tidak dikenal" and u >= 65536):
                h = periksa_berkas(p)
                h["rel"] = os.path.relpath(p, path)
                detail.append(h)
    besar.sort(reverse=True)
    st = Counter(h["status"] for h in detail)
    try:
        d = deteksi_game(path)
        engine = NAMA_MESIN.get(d["engine"], d["engine"]) if d else ""
    except Exception:
        engine = ""
    ringkas = {"folder": path, "ukuran": ukuran, "berkas": jml, "subfolder": n_folder, "engine": engine,
               "engine_berkas": dict(per_eng.most_common()), "format": dict(per_fmt.most_common()),
               "ekstensi": dict(eks.most_common(12)), "terbesar": besar[:10], "diperiksa": len(detail),
               "sehat": st.get("SEHAT", 0), "peringatan": st.get("PERINGATAN", 0), "masalah": st.get("MASALAH", 0)}
    return ringkas, detail


def laporan_periksa_folder(r, detail):
    b = [f"Folder: {r['folder']}", f"Ukuran: {fmt_ukuran(r['ukuran'])} · {r['berkas']} berkas · {r['subfolder']} subfolder",
         f"Engine terdeteksi: {r['engine'] or '-'}" + (f" (tanda di berkas: {', '.join(r['engine_berkas'])})"
                                                       if r["engine_berkas"] else ""),
         f"Diperiksa: {r['diperiksa']} arsip/skrip · {r['sehat']} sehat · {r['peringatan']} peringatan · "
         f"{r['masalah']} masalah", "", "Format:"]
    b += [f"  {k}: {v}" for k, v in r["format"].items()]
    b += ["", "Ekstensi teratas: " + ", ".join(f"{k} x{v}" for k, v in r["ekstensi"].items()), "", "Berkas terbesar:"]
    b += [f"  {fmt_ukuran(u)}  {n}" for u, n in r["terbesar"]]
    masalah = [h for h in detail if h["status"] != "SEHAT"]
    if masalah:
        b += ["", "Perlu dilihat:"]
        for h in masalah[:60]:
            b.append(f"  [{h['status']}] {h['rel']} ({h['format']}): " + "; ".join(h["catatan"]))
    return b


# ---------- uji format: bongkar -> kemas -> bongkar -> bandingkan ----------
FORMAT_UJI = ("Arsip XP3", "Arsip PCK", "PCK Godot tertanam", "Arsip PAK", "Bundle UnityFS", "Arsip Wolf")


def _pilih_sampel(nama_nama, mode, n, nama, seed):
    daftar = sorted(nama_nama)
    if nama:
        return [x for x in daftar if x == nama or x.endswith("/" + nama)][:1]
    if mode == "semua":
        return daftar
    rng = random.Random(seed)
    return rng.sample(daftar, min(len(daftar), 1 if mode == "satu" else max(1, int(n or 5))))


def uji_format(path, mode="satu", n=5, nama=None, batas_kb=4096, seed=None):
    """Uji kemas ulang satu arsip memakai penulis yang dipakai Inject. -> (ringkasan, [(nama, ukuran, sha_asli,
    sha_hasil, cocok)])."""
    fmt, eng = kenali_format(path)
    if fmt not in FORMAT_UJI:
        raise ValueError(f"format '{fmt}' belum bisa diuji kemas ulang (yang bisa: XP3, PCK, PAK, UnityFS, Wolf)")
    seed = int(seed) if seed not in (None, "") else random.randrange(1, 10 ** 6)
    batas = int(float(batas_kb or 0) * 1024)
    tmp = os.path.join(dir_alat(), "_uji_format")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    baris, cocok_berkas = [], None
    sha = lambda b: hashlib.sha256(b).hexdigest()
    try:
        if fmt == "Arsip XP3":
            with open(path, "rb") as f:
                idx = {k: v for k, v in xp3_indeks(f).items() if not v[1]}
                calon = [k for k, (segs, _) in idx.items() if not batas or sum(s[2] for s in segs) <= batas]
                pilih = _pilih_sampel(calon, mode, n, nama, seed)
                data = {k: xp3_baca(f, idx[k][0]) for k in pilih}
            t = os.path.join(tmp, "uji.xp3")
            xp3_tulis(t, data)
            with open(t, "rb") as f:
                baru = xp3_indeks(f)
                for k, d in data.items():
                    d2 = xp3_baca(f, baru[k][0]) if k in baru else b""
                    baris.append((k, len(d), sha(d), sha(d2), d == d2))
            kenal = kenali_format(t)[0] == fmt
        elif fmt in ("Arsip PCK", "PCK Godot tertanam"):
            pk = Pck(path)
            if pk.terenkripsi:
                raise ValueError("PCK terenkripsi: tidak dibuka")
            if ruang_bebas(dir_alat()) < os.path.getsize(path) * 1.2:
                raise ValueError("ruang penyimpanan tidak cukup untuk menulis salinan uji PCK")
            nama_nama = [k for k, v in pk.files.items() if not v[3] & 1 and (not batas or v[1] <= batas)]
            pilih = _pilih_sampel(nama_nama, mode, n, nama, seed)
            t = os.path.join(tmp, "uji.pck")
            pk.tulis_ulang(t, {k: pk.baca(k) for k in pilih})
            baru = Pck(t)
            for k in pilih:
                d, d2 = pk.baca(k), baru.baca(k) if k in baru.files else b""
                baris.append((k, len(d), sha(d), sha(d2), d == d2))
            kenal = kenali_format(t)[0] in ("Arsip PCK", "PCK Godot tertanam")
            if mode == "semua":
                cocok_berkas = _sha256_berkas(t) == _sha256_berkas(path)
        elif fmt == "Arsip PAK":
            with open(path, "rb") as fh:
                pk = UePak(_UeJendela(fh, 0, os.path.getsize(path)), os.path.basename(path))
                if pk.enkrip_indeks:
                    raise ValueError("indeks PAK terenkripsi: tidak dibuka")
                nama_nama = [k for k, e in pk.entri.items() if not e.get("enkrip") and (not batas or e["asli"] <= batas)]
                pilih = _pilih_sampel(nama_nama, mode, n, nama, seed)
                data = {}
                for k in pilih:
                    try:
                        data[k] = pk.baca(k)
                    except ValueError as ex:
                        baris.append((k, 0, "-", f"dilewati: {str(ex)[:50]}", None))
            t = os.path.join(tmp, "uji_P.pak")
            ue_pak_tulis(t, pk.mount or "../../../", data)
            with open(t, "rb") as fh:
                baru = UePak(_UeJendela(fh, 0, os.path.getsize(t)), "uji_P.pak")
                for k, d in data.items():
                    d2 = baru.baca(k) if k in baru.entri else b""
                    baris.append((k, len(d), sha(d), sha(d2), d == d2))
            kenal = kenali_format(t)[0] == "Arsip PAK"
        elif fmt == "Arsip Wolf":                       # lewat inti Rust, sama seperti Inject
            inti = inti_rust()
            if not (inti and inti.ada("wolf_arsip_ganti")):
                raise ValueError("arsip .wolf butuh inti Rust versi baru")
            raw = _baca(path, "rb")
            isi = {_wolf_nama(n).replace("\\", "/"): (n, d) for n, d in inti.wolf_arsip_buka(raw)}
            nama_nama = [k for k, (_, d) in isi.items() if not batas or len(d) <= batas]
            pilih = _pilih_sampel(nama_nama, mode, n, nama, seed)
            baru = {_wolf_nama(n_).replace("\\", "/"): d for n_, d in
                    inti.wolf_arsip_buka(inti.wolf_arsip_ganti(raw, {isi[k][0]: isi[k][1] for k in pilih}))}
            for k in pilih:
                d, d2 = isi[k][1], baru.get(k, b"")
                baris.append((k, len(d), sha(d), sha(d2), d == d2))
            kenal = True
        else:                                           # UnityFS: node file serial ditulis ulang lewat UfsBundle
            ub = UfsBundle(path)
            nama_nama = [ub.node[i][3] for i in ub.node_serial() if not batas or ub.node[i][1] <= batas]
            pilih = _pilih_sampel(nama_nama, mode, n, nama, seed)
            idx = {ub.node[i][3]: i for i in range(len(ub.node))}
            ganti = {idx[k]: ub.baca_node(idx[k]) for k in pilih}
            t = os.path.join(tmp, "uji.bundle")
            ub.tulis(t, ganti)
            baru = UfsBundle(t)
            for k in pilih:
                d, d2 = ganti[idx[k]], baru.baca_node(idx[k])
                baris.append((k, len(d), sha(d), sha(d2), d == d2))
            kenal = kenali_format(t)[0] == fmt
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok = [x for x in baris if x[4]]
    gagal = [x for x in baris if x[4] is False]
    ringkas = {"format": fmt, "engine": eng, "seed": seed, "mode": mode, "diuji": len(baris), "cocok": len(ok),
               "beda": len(gagal), "kepala_dikenali": kenal, "berkas_sama_persis": cocok_berkas}
    return ringkas, baris


def laporan_uji_format(path, r, baris):
    b = [f"Uji format: {path}", f"Format: {r['format']} ({r['engine']}) · mode {r['mode']} · seed {r['seed']}",
         f"Hasil: {r['cocok']} cocok, {r['beda']} beda dari {r['diuji']} berkas · kepala arsip baru "
         f"{'dikenali' if r['kepala_dikenali'] else 'TIDAK dikenali'}"]
    if r["berkas_sama_persis"] is not None:
        b.append("Arsip hasil " + ("sama persis byte demi byte dengan aslinya" if r["berkas_sama_persis"] else
                                   "isinya sama tetapi susunannya berbeda dari aslinya"))
    b.append("")
    for k, u, s1, s2, c in baris:
        tanda = "OK  " if c else ("LEWAT" if c is None else "BEDA")
        b.append(f"{tanda} {k} ({fmt_ukuran(u)}) sha256 {s1[:16]}" + ("" if c else f" -> {s2[:16]}"))
    return b


# ---------- pindai terjemahan ----------
def pindai_terjemahan(pr, batas=40):
    """-> dict kategori -> [(indeks, asli, terjemahan, ket)] : kode berubah, terlalu panjang, tidak konsisten,
    sama dengan asli, kosong."""
    data = muat_entries(pr)
    if not data:
        raise ValueError("Belum ada teks. Jalankan Ambil teks dulu.")
    es = data["entries"]
    pola = pola_engine(pr)
    kat = {k: [] for k in ("kode berubah", "baris terlalu panjang", "tidak konsisten", "sama dengan asli", "kosong")}
    per_asli = defaultdict(set)
    for i, e in enumerate(es):
        if e.get("kind") == "lolos" or e.get("dilewati"):
            continue
        o, t = e.get("original") or "", (e.get("translation") or "")
        if not t.strip():
            kat["kosong"].append((i, o, t, ""))
            continue
        if t.strip() == o.strip():
            if re.search(r"[^\W\d_]", pola.sub("", o)) and not e.get("lain"):
                kat["sama dengan asli"].append((i, o, t, ""))
            continue
        if not tag_sama(o, t, pola):
            kat["kode berubah"].append((i, o, t, ""))
        for b in pola.sub("", t).split("\n"):
            if batas and len(b.strip()) > batas:
                kat["baris terlalu panjang"].append((i, o, t, f"{len(b.strip())} huruf"))
                break
        per_asli[o.strip()].add(re.sub(r"\s+", " ", t).strip())
    for i, e in enumerate(es):
        o = (e.get("original") or "").strip()
        if len(per_asli.get(o, ())) > 1:
            kat["tidak konsisten"].append((i, o, e.get("translation") or "", f"{len(per_asli[o])} versi"))
    return {"total": len(es), "batas": batas, "kategori": kat}


def laporan_pindai_terjemahan(pr, h):
    b = [f"Pindai terjemahan: {pr.nama}", f"Total baris: {h['total']} · batas panjang {h['batas']} huruf per baris", ""]
    b += [f"{k}: {len(v)}" for k, v in h["kategori"].items()]
    for k, v in h["kategori"].items():
        if not v:
            continue
        b += ["", f"== {k} =="]
        for i, o, t, ket in v[:40]:
            b.append(f"#{i}{' (' + ket + ')' if ket else ''}: {re.sub(chr(10), ' / ', o)[:90]}")
            if t:
                b.append(f"    -> {re.sub(chr(10), ' / ', t)[:90]}")
    return b


# ---------- bandingkan folder ----------
def bandingkan_folder(asli, ubah, abaikan="", salin_ke=None):
    """-> {"berubah": [rel], "baru": [rel], "hilang": [rel], "disalin": n}. abaikan: pola nama dipisah koma/baris."""
    pola = [x.strip() for x in re.split(r"[,\n]", abaikan or "") if x.strip()]
    lewat = lambda rel: any(fnmatch.fnmatch(os.path.basename(rel), p) or fnmatch.fnmatch(rel, p) for p in pola)

    def daftar(akar):
        out = {}
        for r, ds, fs in os.walk(akar):
            ds[:] = [d for d in ds if not d.startswith(".")]
            for f in fs:
                p = os.path.join(r, f)
                rel = os.path.relpath(p, akar).replace(os.sep, "/")
                if not lewat(rel):
                    out[rel] = p
        return out
    a, b = daftar(asli), daftar(ubah)
    berubah = []
    for rel in sorted(set(a) & set(b)):
        if os.path.getsize(a[rel]) != os.path.getsize(b[rel]) or _sha256_berkas(a[rel]) != _sha256_berkas(b[rel]):
            berubah.append(rel)
    baru = sorted(set(b) - set(a))
    hilang = sorted(set(a) - set(b))
    n = 0
    if salin_ke:
        akar_salin = os.path.realpath(salin_ke)
        if akar_salin in (os.path.realpath(asli), os.path.realpath(ubah)):
            raise ValueError("folder tujuan salinan harus berbeda dari kedua folder yang dibandingkan")
        for rel in berubah + baru:
            t = os.path.join(akar_salin, *rel.split("/"))
            os.makedirs(os.path.dirname(t), exist_ok=True)
            shutil.copy2(b[rel], t)
            n += 1
    return {"berubah": berubah, "baru": baru, "hilang": hilang, "disalin": n}


def laporan_bandingkan(asli, ubah, h, salin_ke=None):
    b = [f"Asli : {asli}", f"Ubah : {ubah}",
         f"Berubah {len(h['berubah'])} · baru {len(h['baru'])} · hilang {len(h['hilang'])}"]
    if salin_ke:
        b.append(f"{h['disalin']} berkas berubah/baru disalin ke {salin_ke} (bisa dipakai sebagai patch)")
    for k in ("berubah", "baru", "hilang"):
        if h[k]:
            b += ["", f"== {k} =="] + [f"  {x}" for x in h[k][:300]]
    return b


# ---------- penampil hex ----------
def hex_lihat(path, offset=0, panjang=512):
    """-> {"ukuran", "offset", "baris": [(offset, hex, teks_ascii, teks_sjis)]}"""
    ukuran = os.path.getsize(path)
    offset = max(0, min(int(offset), max(0, ukuran - 1))) // 16 * 16
    panjang = max(16, min(int(panjang), 4096))
    with open(path, "rb") as f:
        f.seek(offset)
        b = f.read(panjang)
    baris = []
    for i in range(0, len(b), 16):
        r = b[i:i + 16]
        asc = "".join(chr(c) if 32 <= c < 127 else "." for c in r)
        baris.append((offset + i, " ".join(f"{c:02X}" for c in r), asc))
    return {"ukuran": ukuran, "offset": offset, "baris": baris}


def hex_cari(path, kueri, mode="utf8", mulai=0, mundur=False):
    """Cari teks/byte di berkas. mode: utf8 | sjis | utf16 | hex. -> offset atau -1."""
    if mode == "hex":
        pola = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", kueri))
    elif mode == "sjis":
        pola = kueri.encode("cp932", "replace")
    elif mode == "utf16":
        pola = kueri.encode("utf-16-le")
    else:
        pola = kueri.encode("utf-8")
    if not pola:
        return -1
    ukuran, blok = os.path.getsize(path), 8 << 20
    with open(path, "rb") as f:
        if not mundur:
            pos = max(0, int(mulai))
            while pos < ukuran:
                f.seek(pos)
                d = f.read(blok + len(pola))
                i = d.find(pola)
                if i >= 0:
                    return pos + i
                pos += blok
        else:
            akhir = min(ukuran, int(mulai))
            while akhir > 0:
                awal = max(0, akhir - blok)
                f.seek(awal)
                d = f.read(akhir - awal + len(pola) - 1)
                i = d.rfind(pola, 0, akhir - awal + len(pola) - 1)
                while i >= 0 and awal + i >= int(mulai):
                    i = d.rfind(pola, 0, i)
                if i >= 0:
                    return awal + i
                akhir = awal
    return -1
