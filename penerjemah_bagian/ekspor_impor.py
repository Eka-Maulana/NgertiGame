# Bagian dari penerjemah.py (ekspor_impor). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# EKSPOR / IMPOR PEKERJAAN & PATCH TERJEMAHAN
# ==========================================================
def _zip_aman(z, prefix, tujuan):
    """Urai entri berawalan 'prefix' ke folder tujuan, menolak nama berbahaya (../). -> daftar path tujuan."""
    akar = os.path.realpath(tujuan)
    out = []
    for info in z.infolist():
        if info.is_dir() or not info.filename.startswith(prefix):
            continue
        rel = info.filename[len(prefix):]
        t = os.path.realpath(os.path.join(tujuan, rel))
        if not rel or not t.startswith(akar + os.sep):
            continue
        out.append((info, t))
    return out


def ekspor_pekerjaan(pr):
    """ZIP kecil berisi hasil terjemahan (teks/, istilah, ringkasan, glosarium) untuk dipindah ke HP lain/dibagikan.
    File game TIDAK ikut. -> (path_zip, jumlah_file)"""
    if not os.path.isdir(pr.dir_teks):
        raise RuntimeError("Belum ada hasil terjemahan untuk diekspor. Jalankan Ambil teks dulu.")
    d = os.path.join(ROOT, "_ekspor")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, f"{aman_nama(pr.nama)}_terjemahan_{time.strftime('%Y%m%d-%H%M')}.zip")
    tmp, n = out + ".sementara", 0
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("oct_pekerjaan.json", json.dumps({"jenis": "pekerjaan", "nama": pr.nama, "engine": getattr(pr, "engine", ""),
                                                     "versi": VERSI, "waktu": time.strftime("%Y-%m-%d %H:%M")}, ensure_ascii=False))
        for r, ds, fs in os.walk(pr.kerja):
            rr = os.path.relpath(r, pr.kerja)
            if rr == ".":
                ds[:] = [x for x in ds if x == "teks"]
            for f in fs:
                if f.endswith((".sementara", ".tmp")) or (rr == "." and (not f.lower().endswith((".txt", ".json")) or f == "_dibuat.json")):
                    continue
                full = os.path.join(r, f)
                z.write(full, "kerja/" + os.path.relpath(full, pr.kerja).replace(os.sep, "/"))
                n += 1
    os.replace(tmp, out)
    return out, n


def baca_meta_zip(path):
    """-> meta (dict) bila ZIP ini hasil ekspor pekerjaan / patch NgertiGame, selain itu None."""
    try:
        with zipfile.ZipFile(path) as z:
            for nm in ("oct_pekerjaan.json", "oct_patch.json"):
                if nm in z.namelist():
                    m = json.loads(z.read(nm).decode("utf-8"))
                    m["jenis"] = "pekerjaan" if nm == "oct_pekerjaan.json" else "patch"
                    return m
    except (zipfile.BadZipFile, OSError, ValueError):
        return None
    return None


def _cek_engine(pr, meta):
    e = meta.get("engine") or ""
    if e and getattr(pr, "engine", "") and e != pr.engine:
        raise RuntimeError(f"Berkas ini untuk game {NAMA_MESIN.get(e, e)}, sedangkan game tujuan {NAMA_MESIN.get(pr.engine, pr.engine)}.")


def impor_pekerjaan(pr, path):
    """Pasang hasil ekspor pekerjaan ke game ini. Teks lama disimpan di teks_sebelum_impor/. -> jumlah file"""
    meta = baca_meta_zip(path)
    if not meta or meta["jenis"] != "pekerjaan":
        raise RuntimeError("Ini bukan berkas ekspor pekerjaan NgertiGame.")
    _cek_engine(pr, meta)
    with zipfile.ZipFile(path) as z:
        isi = _zip_aman(z, "kerja/", pr.kerja)
        if not isi:
            raise RuntimeError("Berkas ekspor kosong.")
        if os.path.isdir(pr.dir_teks):
            cad = os.path.join(pr.kerja, "teks_sebelum_impor")
            shutil.rmtree(cad, ignore_errors=True)
            os.replace(pr.dir_teks, cad)
        for info, t in isi:
            os.makedirs(os.path.dirname(t), exist_ok=True)
            with z.open(info) as src, open(t + ".sementara", "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            os.replace(t + ".sementara", t)
    return len(isi)


def file_diubah(pr):
    """File game yang berbeda dari aslinya (hasil Inject) + file baru yang dibuat penerjemah. -> [rel]"""
    import filecmp
    out = []
    if os.path.isdir(pr.asli):
        for r, _, fs in os.walk(pr.asli):
            for f in fs:
                if f.endswith(".sementara"):
                    continue
                rel = os.path.relpath(os.path.join(r, f), pr.asli)
                if rel.split(os.sep)[0] == "_paket":
                    continue
                cur = os.path.join(pr.folder, rel)
                if os.path.isfile(cur) and not filecmp.cmp(cur, os.path.join(r, f), shallow=False):
                    out.append(rel)
    for p in pr.daftar_dibuat():
        if os.path.isfile(p):
            out.append(os.path.relpath(p, pr.folder))
    return sorted(set(out))


def buat_patch(pr):
    """ZIP berisi HANYA file game yang diubah terjemahan. Pemilik game asli tinggal memasangnya. -> path"""
    files = file_diubah(pr)
    if not files:
        raise RuntimeError("Belum ada file game yang diubah. Jalankan langkah 3 (Masukkan ke game) dulu.")
    d = os.path.join(ROOT, "_ekspor")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, f"{aman_nama(pr.nama)}_patch_indonesia_{time.strftime('%Y%m%d-%H%M')}.zip")
    tmp = out + ".sementara"
    total = sum(os.path.getsize(os.path.join(pr.folder, f)) for f in files)
    print(f"Membuat patch: {len(files)} file ({fmt_ukuran(total)})...")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("oct_patch.json", json.dumps({"jenis": "patch", "nama": pr.nama, "engine": getattr(pr, "engine", ""),
                                                 "versi": VERSI, "waktu": time.strftime("%Y-%m-%d %H:%M"),
                                                 "file": [f.replace(os.sep, "/") for f in files]}, ensure_ascii=False, indent=1))
        z.writestr("BACA_SAYA.txt",
                   f"Patch terjemahan {nama_tujuan().capitalize()} untuk: {pr.nama}\n"
                   f"Dibuat dengan NgertiGame ({time.strftime('%Y-%m-%d')}).\n\n"
                   "Cara memasang:\n"
                   "- Dengan aplikasi NgertiGame: tambahkan dulu game aslinya, lalu Game > Lanjutan > "
                   "Impor pekerjaan / pasang patch, pilih berkas ini. File asli dicadangkan otomatis.\n"
                   "- Manual: salin isi folder 'game' ke folder game asli (timpa file lama). Cadangkan dulu file aslinya.\n")
        for i, f in enumerate(files, 1):
            z.write(os.path.join(pr.folder, f), "game/" + f.replace(os.sep, "/"))
            if i % 20 == 0:
                print(f"  {i}/{len(files)} file")
    os.replace(tmp, out)
    print(f"Patch selesai: {os.path.basename(out)} ({fmt_ukuran(os.path.getsize(out))})")
    return out


def pasang_patch(pr, path):
    """Pasang patch ke game ini; file yang ditimpa dicadangkan ke _asli/ (bisa dipulihkan). -> jumlah file"""
    meta = baca_meta_zip(path)
    if not meta or meta["jenis"] != "patch":
        raise RuntimeError("Ini bukan berkas patch NgertiGame.")
    _cek_engine(pr, meta)
    with zipfile.ZipFile(path) as z:
        isi = _zip_aman(z, "game/", pr.folder)
        if not isi:
            raise RuntimeError("Patch kosong.")
        print(f"Memasang patch '{meta.get('nama', '')}' ({len(isi)} file) ke {pr.nama}...")
        for n, (info, t) in enumerate(isi, 1):
            if os.path.exists(t):
                pr.cadangkan(t)
            else:
                pr.catat_baru(t)
            os.makedirs(os.path.dirname(t), exist_ok=True)
            with z.open(info) as src, open(t + ".sementara", "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            os.replace(t + ".sementara", t)
            if n % 20 == 0:
                print(f"  {n}/{len(isi)} file")
    print(f"Patch terpasang: {len(isi)} file. File asli aman di {pr.asli} (ruang Pulihkan untuk membatalkan).")
    return len(isi)


def ulang_terbaik(pr, rels):
    """Terjemahkan ulang file bagian terpilih dengan model terbaik + konteks lebih banyak; terjemahan lama jadi acuan.
    Kalau gagal, terjemahan lama tetap dipakai; yang lama masuk riwayat per kalimat."""
    global MODE_TERBAIK, KOLAM
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ambil teks dulu.")
        return 0
    rels, asal = set(rels or []), getattr(pr, "_asal", {}) or {}
    ids = {i for i, e in enumerate(data["entries"]) if asal.get(e.get("id")) in rels and e["original"].strip()
           and not e.get("dilewati") and not e.get("lain") and not (e.get("dirujuk") and e.get("boleh") is not True)}
    if not ids:
        print("Tidak ada kalimat di bagian yang dipilih.")
        return 0
    print(f"{len(ids)} kalimat di {len(rels)} bagian diterjemahkan ulang dengan model terbaik (konteks lebih panjang).")
    lama_k = SET.get("jumlah_konteks", 3)
    MODE_TERBAIK, KOLAM = True, None
    SET["jumlah_konteks"] = max(6, int(lama_k or 0))
    try:
        terjemah(pr, paksa=ids, alasan={i: ["halus"] for i in ids})
    finally:
        MODE_TERBAIK, KOLAM = False, None
        SET["jumlah_konteks"] = lama_k
    return len(ids)


def hitung_kode_beda(pr):
    """Jumlah baris yang kodenya berbeda dari asli (akan DILEWATI saat Inject)."""
    data = muat_entries(pr)
    if not data:
        return 0
    pola = pola_engine(pr)
    return sum(1 for e in data["entries"] if e["original"].strip() and e["translation"].strip()
               and e["translation"] != e["original"] and not tag_sama(e["original"], e["translation"], pola))


def ubah_terjemahan(pr, rel, eid, tl, sebelum=None, sesudah=None):
    """Ubah terjemahan SATU kalimat langsung di file bagiannya (edit cepat dari aplikasi). Terjemahan lama masuk riwayat.
    sebelum/sesudah(semua_entri_bagian, entri): dipanggil sebelum diubah dan sebelum ditulis (boleh memasang tanda).
    -> {"kode_ok": bool, "berubah": bool}"""
    f = os.path.realpath(os.path.join(pr.dir_teks, rel))
    if not f.startswith(os.path.realpath(pr.dir_teks) + os.sep) or not os.path.exists(f):
        raise ValueError("File bagian tidak ditemukan. Buka ulang daftar.")
    d = baca_json(f)
    es = [e for g in d["grup"] for e in g.get("entries") or []] if isinstance(d.get("grup"), list) else d.get("entries") or []
    e = next((x for x in es if (x.get("id") or f"{x.get('file')}|{x.get('path')}") == eid), None)
    if e is None:
        raise ValueError("Kalimat ini sudah tidak ada di file bagiannya (mungkin baru diterjemahkan ulang). Buka ulang daftar.")
    tl = str(tl).replace("\r\n", "\n")
    lama = e.get("translation", "")
    pola = pola_engine(pr)
    kode_ok = not tl.strip() or tl == e["original"] or tag_sama(e["original"], tl, pola)
    if sebelum:
        sebelum(es, e)
    berubah = tl != lama
    if berubah:
        sumber_lama = e.get("sumber") or ""
        if lama and lama != e["original"] and not e.get("tl_ai"):
            e["tl_ai"] = lama
        e["translation"] = tl
        catat_riwayat(e, lama, sumber_lama)
        for k in ("disesuaikan", "ui_kembali", "pilih_ai"):
            e.pop(k, None)
        e["sumber"] = "manual"
    tanda = e.get("tanda")
    if sesudah:
        sesudah(es, e)
    if not berubah and e.get("tanda") == tanda:
        return {"kode_ok": kode_ok, "berubah": False}
    d["selesai"] = sum(1 for x in es if (x.get("translation") or "").strip())
    tmp = f + ".sementara"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(d, ensure_ascii=False, indent=1))
    os.replace(tmp, f)
    db_perbarui_berkas(pr, rel, d, f)
    return {"kode_ok": kode_ok, "berubah": berubah}


# ---------- Indeks SQLite proyek (_kerja/<game>/proyek.db) ----------
# Berkas teks/*.json tetap sumber utama (dipakai ekstrak, AI, inject, editor PC, ekspor/impor). proyek.db adalah
# indeks yang selalu disamakan dengannya: daftar kalimat per halaman (LIMIT/OFFSET) & saringan status cepat
# tanpa memuat ribuan baris ke tampilan. Berkas yang berubah dibaca ulang otomatis (mtime + ukuran).
DB_VERSI = "1"
_DB_SKEMA = """
CREATE TABLE IF NOT EXISTS info(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS berkas(rel TEXT PRIMARY KEY, mtime REAL, ukuran INTEGER);
CREATE TABLE IF NOT EXISTS baris(rel TEXT NOT NULL, id TEXT NOT NULL, urut INTEGER, original TEXT, translation TEXT,
    kind TEXT, pembicara TEXT, status TEXT, PRIMARY KEY(rel, id));
CREATE INDEX IF NOT EXISTS baris_status ON baris(status, rel, urut);
CREATE INDEX IF NOT EXISTS baris_urut ON baris(rel, urut);
"""
STATUS_DB = ("belum", "selesai", "bermasalah")
_DB_KUNCI = threading.Lock()


def file_db(pr):
    return os.path.join(pr.kerja, "proyek.db")


def _db_buka(pr):
    import sqlite3
    os.makedirs(pr.kerja, exist_ok=True)
    c = sqlite3.connect(file_db(pr), timeout=15)
    c.execute("PRAGMA journal_mode=TRUNCATE")        # tanpa WAL: aman di penyimpanan bersama Android (FUSE)
    c.execute("PRAGMA synchronous=NORMAL")
    c.executescript(_DB_SKEMA)
    v = c.execute("SELECT v FROM info WHERE k='versi'").fetchone()
    if not v or v[0] != DB_VERSI:
        c.executescript("DELETE FROM berkas; DELETE FROM baris;")
        c.execute("INSERT OR REPLACE INTO info VALUES('versi', ?)", (DB_VERSI,))
        c.commit()
    return c


def status_baris(e, pola):
    """'belum' | 'selesai' | 'bermasalah' (kode game berbeda dengan asli, atau ditandai perlu dicek)."""
    if not selesai_baris(e):
        return "belum"
    t = e.get("translation") or ""
    if t.strip() and t != e.get("original") and not tag_sama(e.get("original") or "", t, pola):
        return "bermasalah"
    if e.get("tanda") in ("cek", "ulang") or e.get("catatan"):
        return "bermasalah"
    return "selesai"


def _db_isi_berkas(c, rel, d, st, pola):
    c.execute("DELETE FROM baris WHERE rel=?", (rel,))
    rows = []
    for n, e in enumerate(_es_bagian(d)):
        eid = e.get("id") or f"{e.get('file')}|{e.get('path')}"
        rows.append((rel, eid, n, e.get("original") or "", e.get("translation") or "", e.get("kind") or "",
                     e.get("pembicara") or "", status_baris(e, pola)))
    c.executemany("INSERT OR REPLACE INTO baris VALUES(?,?,?,?,?,?,?,?)", rows)
    c.execute("INSERT OR REPLACE INTO berkas VALUES(?,?,?)", (rel, st.st_mtime, st.st_size))
    return len(rows)


def sinkron_db(pr, paksa=False):
    """Samakan proyek.db dengan teks/*.json (hanya berkas yang berubah). -> jumlah berkas yang dibaca ulang."""
    with _DB_KUNCI:
        c = _db_buka(pr)
        try:
            lama = {r: (m, u) for r, m, u in c.execute("SELECT rel, mtime, ukuran FROM berkas")}
            ada, n, pola = set(), 0, None
            for rel, full in _bagian_semua(pr):
                ada.add(rel)
                try:
                    st = os.stat(full)
                except OSError:
                    continue
                if not paksa and lama.get(rel) == (st.st_mtime, st.st_size):
                    continue
                try:
                    d = baca_json(full)
                except Exception:
                    continue
                if pola is None:
                    pola = pola_engine(pr)
                _db_isi_berkas(c, rel, d, st, pola)
                n += 1
            hilang = [r for r in lama if r not in ada]
            for r in hilang:
                c.execute("DELETE FROM baris WHERE rel=?", (r,))
                c.execute("DELETE FROM berkas WHERE rel=?", (r,))
            c.commit()
            return n + len(hilang)
        finally:
            c.close()


def db_perbarui_berkas(pr, rel, d, full):
    """Dipanggil setelah satu berkas bagian ditulis (edit cepat): baris di indeks langsung ikut berubah."""
    if not os.path.exists(file_db(pr)):
        return
    try:
        with _DB_KUNCI:
            c = _db_buka(pr)
            try:
                _db_isi_berkas(c, rel, d, os.stat(full), pola_engine(pr))
                c.commit()
            finally:
                c.close()
    except Exception:
        catat_galat_diam()


def db_halaman(pr, status="", cari="", rel="", mulai=0, batas=50):
    """Satu halaman daftar kalimat. -> {"baris": [...], "total": n, "hitung": {status: n}, "mulai", "batas"}"""
    sinkron_db(pr)
    batas = max(1, min(200, int(batas or 50)))
    mulai = max(0, int(mulai or 0))
    syarat, arg = [], []
    if status in STATUS_DB:
        syarat.append("status=?")
        arg.append(status)
    if rel:
        syarat.append("rel=?")
        arg.append(rel)
    if cari:
        q = "%" + str(cari).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        syarat.append("(original LIKE ? ESCAPE '\\' OR translation LIKE ? ESCAPE '\\' OR pembicara LIKE ? ESCAPE '\\')")
        arg += [q, q, q]
    where = (" WHERE " + " AND ".join(syarat)) if syarat else ""
    with _DB_KUNCI:
        c = _db_buka(pr)
        try:
            total = c.execute("SELECT COUNT(*) FROM baris" + where, arg).fetchone()[0]
            rows = c.execute("SELECT rel, id, original, translation, kind, pembicara, status FROM baris" + where +
                             " ORDER BY rel, urut LIMIT ? OFFSET ?", arg + [batas, mulai]).fetchall()
            hitung = {s_: 0 for s_ in STATUS_DB}
            for s_, n in c.execute("SELECT status, COUNT(*) FROM baris GROUP BY status"):
                hitung[s_] = n
        finally:
            c.close()
    return {"baris": [{"rel": r[0], "id": r[1], "asli": r[2][:400], "tl": r[3][:400], "jenis": r[4], "pembicara": r[5],
                       "status": r[6]} for r in rows],
            "total": total, "hitung": hitung, "mulai": mulai, "batas": batas}


def ulang_bermasalah(pr, pilih=None):
    """Terjemahkan ulang HANYA baris bermasalah. pilih: kumpulan kode mutu (None = tanyakan)."""
    data = muat_entries(pr)
    es = data["entries"]
    hasil = ringkas_mutu(es, baca_istilah(pr), pola_engine(pr), pr.engine in MESIN_SJIS)
    per = Counter(k.split(":")[0] for v in hasil.values() for k in v)
    if not per and not (pilih and "kotak" in pilih):
        print("Tidak ada baris bermasalah. Tidak ada yang perlu diulang.")
        return 0
    if pilih is None:
        kode_list = [k for k, _ in per.most_common()]
        print("Baris bermasalah menurut pemeriksaan mutu:")
        for n, k in enumerate(kode_list, 1):
            print(f"  {n}. {LABEL_MUTU.get(k, 'istilah tidak dipakai')}: {per[k]}")
        bawaan = ",".join(str(n) for n, k in enumerate(kode_list, 1) if k != "panjang")
        v = tanya("Nomor yang diulang, pisah koma (0 = batal)", bawaan or "0").replace(" ", "")
        if v in ("0", ""):
            return 0
        pilih = {kode_list[int(x) - 1] for x in v.split(",") if x.isdigit() and 1 <= int(x) <= len(kode_list)}
    pilih = set(pilih)
    n_kotak = 0
    if "kotak" in pilih:     # "Tidak muat di kotak dialog" bukan hasil cek_mutu: dipersingkat dengan batas kotaknya
        pilih.discard("kotak")
        if daftar_meluber(pr.engine, es):
            n_kotak = persingkat_meluber(pr) or 0
            if not pilih:
                return n_kotak
            data = muat_entries(pr)
            es = data["entries"]
            hasil = ringkas_mutu(es, baca_istilah(pr), pola_engine(pr), pr.engine in MESIN_SJIS)
        elif not pilih:
            print("Tidak ada dialog yang tidak muat di kotak (sudah diperbaiki, atau ambil teks / Inject ulang dulu).")
            return 0
    ids = {i: [k for k in ks if k.split(":")[0] in pilih] for i, ks in hasil.items()}
    ids = {i: ks for i, ks in ids.items() if ks}
    if not ids:
        print("Tidak ada baris terpilih.")
        return n_kotak
    print(f"{len(ids)} baris akan diterjemahkan ulang; baris lain tidak disentuh. Kalau gagal, terjemahan lama tetap dipakai.")
    terjemah_ulang_dicatat(pr, list(ids), ids)
    return len(ids) + n_kotak


