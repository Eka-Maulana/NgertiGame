# Bagian dari penerjemah.py (aksi_utama). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# AKSI UTAMA: EKSTRAK / INJECT / PULIHKAN / STATUS
# ==========================================================
def muat_entries(pr):
    return muat_teks(pr)


RE_KODE_WARNA = re.compile(r"\\[A-Za-z]+\[[^\]]*\]|\\[{}|.!<>^$]")


def tebak_pembicara(teks):
    """Tebak nama pembicara dari pola umum di baris pertama dialog RPG Maker / KAG. '' bila tidak yakin."""
    baris = teks.split("\n")
    pertama = baris[0].strip()
    m = RE_NAMA_KOTAK.search(pertama)
    if m:
        return m.group(1).strip()
    m = re.fullmatch(r"\\[Nn]\[(\d+)\]\s*[:：]?", pertama)                 # baris pertama hanya \N[1]
    if m and len(baris) >= 2:
        return f"\\N[{m.group(1)}]"
    bersih = RE_KODE_WARNA.sub("", pertama).strip()
    if bersih.startswith(("[[", "<<")):                                   # link / makro Twine, bukan nama
        return ""
    m = re.match(r"^[【\[]([^】\]\n]{1,16})[】\]]", bersih)               # 【Nama】 / [Nama]
    if m and re.search(r"\w", m.group(1)) and not re.fullmatch(r"[a-z_/][\w=,.:#-]*", m.group(1)):   # ["] / [c_red] = tag
        return m.group(1).strip()
    m = re.match(r"^([^\s「『（(\"“。、！？!?…]{1,12})[「『]", bersih)            # Nama「...」
    if m:
        return m.group(1)
    if len(baris) >= 2 and bersih and len(bersih) <= 12 and not re.search(r"[。、！？!?…,.「」『』]", bersih):
        b2 = RE_KODE_WARNA.sub("", baris[1]).strip()
        if b2[:1] in ("「", "『", "（", "(", '"', "“"):                    # nama sendirian, ucapan di baris berikutnya
            return bersih
    m = re.match(r"^([A-Z][A-Za-z'. -]{0,15}):\s+\S", bersih)            # Inggris: "Alice: Hello"
    if m and m.group(1).lower() not in ("note", "hint", "tip", "warning", "quest", "objective"):
        return m.group(1).strip()
    return ""


def isi_pembicara(entries):
    """Lengkapi 'pembicara' dialog yang belum punya (heuristik), dan ganti \\N[n] dengan nama aktor bila diketahui."""
    aktor = {}
    for e in entries:
        f = e.get("file", "").lower()
        m = re.search(r"(\d+)/@?name$", e.get("path", ""))
        if f.startswith("actors") and m:
            aktor[m.group(1)] = e["original"].strip()
    n = 0
    for e in entries:
        if e.get("kind") != "dialog":
            continue
        p = e.get("pembicara") or tebak_pembicara(e["original"])
        m = re.fullmatch(r"\\[Nn]\[(\d+)\]", p or "")
        if m and m.group(1) in aktor:
            p = aktor[m.group(1)]
        if p and p != e.get("pembicara"):
            e["pembicara"] = p
            n += 1
    return n


_RE_BYTE_RUSAK = re.compile("[\ud800-\udfff]")
EKSTRAK_ENGINE = {"TYRANO": "tyrano_ekstrak", "MV": "mv_ekstrak", "MZ": "mv_ekstrak", "RGSS": "rgss_ekstrak",
                  "RENPY": "renpy_ekstrak", "KIRIKIRI": "kiri_ekstrak", "GODOT": "godot_ekstrak", "UNITY": "unity_ekstrak"}


def ekstrak_engine(pr):
    pr.tak_terbaca = {}                                    # file terkunci/rusak dicatat pembaca engine (berkas_terkunci.py)
    if pr.engine in EKSTRAK_ENGINE:
        return globals()[EKSTRAK_ENGINE[pr.engine]](pr)
    try:
        hasil = VN_ENGINE[pr.engine]["ekstrak"](pr)
    except (ValueError, IndexError, KeyError, EOFError, struct.error, zlib.error, UnicodeError):
        hasil = []
        cek_terkunci_vn(pr, hasil)
        if not pr.tak_terbaca:
            raise
        return hasil
    if pr.engine != "UNREAL":
        cek_terkunci_vn(pr, hasil)
    utuh = [e for e in hasil if not _RE_BYTE_RUSAK.search(f"{e.get('original')}{e.get('file')}{e.get('path')}")]
    if len(utuh) < len(hasil):                             # byte yang bukan huruf di enkoding skrip: tidak bisa disimpan atau diterjemahkan
        print(f"  [!] {len(hasil) - len(utuh)} teks memuat byte rusak dan dilewati (filenya mungkin terpotong atau berubah).")
    return utuh


def aksi_ekstrak(pr):
    _tulis_sidik_ambil(pr, {"sedang": True})       # berhenti di tengah = Lanjutkan membaca ulang, bukan memakai yang setengah
    try:
        ok = _aksi_ekstrak(pr)
        if ok:
            _tulis_sidik_ambil(pr, sidik_ambil(pr))
        return ok
    finally:
        bebaskan_memori()             # arsip besar baru saja dibongkar: lepaskan memori ke sistem


# ---------- sidik sumber Ambil teks: 'Lanjutkan' tidak membaca ulang game yang tidak berubah ----------
# Pengaturan yang menentukan teks mana yang diambil (yang lain, mis. model AI atau cek kualitas, tidak berpengaruh).
_SET_AMBIL = ("bahasa_sumber", "db_mode", "ekstrak_tinjau", "sertakan_js", "rgss_skrip_teks", "rgss_lewati", "ai_pilah",
              "ai_pilah_yakin", "jangan_terjemah_bawaan", "tyrano_tag_ekstra", "kag_pisah_bawaan", "batas_ui",
              "godot_semua_bahasa", "ue_budaya", "ue_semua_budaya", "unity_baca_per_bagian", "unity_deteksi_xor",
              "unity_field_tambahan", "unity_il2cpp_kata_pendek", "unity_lewati_bundle_tanpa_teks", "unity_mono_kode",
              "unity_paksa_per_bagian", "unity_peta_lengkap", "unity_pindai_bernama", "unity_pindai_biner",
              "unity_slot_bahasa", "unity_streaming_assets", "unity_teks_kode", "unity_ui_toolkit")
_DIR_BUKAN_SUMBER = {"save", "saves", "savedata", "log", "logs", "__pycache__", "__macosx"}
_EKS_BUKAN_SUMBER = (".log", ".sav", ".save", ".rpgsave", ".rmmzsave", ".ksd", ".kdt", ".lsd", ".tmp", ".bak", ".sementara")


def _file_sidik_ambil(pr):
    return os.path.join(pr.kerja, "sidik_ambil.json")


def _tulis_sidik_ambil(pr, d):
    try:
        os.makedirs(pr.kerja, exist_ok=True)
        simpan_json(_file_sidik_ambil(pr), d)
    except Exception:
        catat_galat_diam()


def _sumber_ambil(pr):
    """{rel: [ukuran, waktu ubah, dari cadangan asli?]} semua file game. File yang sudah dicadangkan dinilai dari
    cadangannya (itulah yang dibaca Ambil teks), jadi Inject tidak dianggap perubahan; file buatan kita dan save dilewati."""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    dibuat |= {p + "c" for p in dibuat}
    out = {}
    for r, ds, fs in os.walk(pr.folder):
        ds[:] = [d for d in ds if not d.startswith(".") and d.lower() not in _DIR_BUKAN_SUMBER]
        for f in fs:
            fl, p = f.lower(), os.path.join(r, f)
            if f.startswith(".") or fl.endswith(_EKS_BUKAN_SUMBER) or re.match(r"save\d*\.(rvdata2?|rxdata)$", fl) or p in dibuat:
                continue
            rel = os.path.relpath(p, pr.folder)
            asli = os.path.join(pr.asli, rel)
            try:
                cad = os.path.exists(asli)
                st = os.stat(asli if cad else p)
            except OSError:
                continue
            out[rel.replace(os.sep, "/")] = [st.st_size, int(st.st_mtime), int(cad)]
    return out


def _isi_ambil(pr):
    """Pilihan & kamus per game yang ikut menentukan teks yang diambil -> {nama: sidik}."""
    out = {}
    for f in (file_jangan_terjemah(pr), file_jangan_terjemah_bersama(), file_resep_game(pr),
              os.path.join(pr.kerja, "kiri_sumber.json"), os.path.join(pr.kerja, "siglus_kunci.txt")):
        try:
            with open(f, "rb") as fh:
                out[os.path.basename(f) + ("*" if not f.startswith(pr.kerja) else "")] = hashlib.sha1(fh.read()).hexdigest()[:16]
        except OSError:
            pass
    return out


def sidik_ambil(pr):
    return {"mesin": f"{pr.engine}/{pr.varian or ''}", "set": {k: SET.get(k) for k in _SET_AMBIL}, "isi": _isi_ambil(pr),
            "file": _sumber_ambil(pr)}


def alasan_ambil_ulang(pr):
    """None bila teks yang sudah diambil masih cocok dengan game (Lanjutkan boleh langsung ke tahap berikutnya), atau
    kalimat pendek mengapa teks harus dibaca (ulang)."""
    if not ada_teks(pr):
        return "teks belum diambil"
    if getattr(pr, "_asisten_coba", None):
        return "resep asisten dicoba"
    f = _file_sidik_ambil(pr)
    if not os.path.exists(f):                         # diambil dengan versi aplikasi lama: nilai dari catatan tahap & waktu file
        r = baca_alur(pr).get("ekstrak") or {}
        if r.get("st") != "ok" or not r.get("t"):
            return "belum ada catatan pengambilan teks sebelumnya"
        kini = sidik_ambil(pr)
        for rel, (_u, t, cad) in kini["file"].items():
            if not cad and t > r["t"]:
                return f"{rel} berubah"
        _tulis_sidik_ambil(pr, kini)
        return None
    try:
        lama = baca_json(f)
    except Exception:
        return "catatan pengambilan teks rusak"
    if not isinstance(lama, dict) or not isinstance(lama.get("file"), dict):
        return "pengambilan teks terakhir belum selesai"
    kini = json.loads(json.dumps(sidik_ambil(pr)))
    if lama.get("mesin") != kini["mesin"]:
        return "engine yang terdeteksi berubah"
    beda = [k for k in _SET_AMBIL if (lama.get("set") or {}).get(k) != kini["set"].get(k)]
    if beda:
        return "pengaturan berubah: " + ", ".join(beda[:3])
    beda = [k for k in set(lama.get("isi") or {}) | set(kini["isi"]) if (lama.get("isi") or {}).get(k) != kini["isi"].get(k)]
    if beda:
        return "pilihan game berubah: " + ", ".join(sorted(beda)[:3])
    for rel in sorted(set(lama["file"]) | set(kini["file"])):
        a, b = lama["file"].get(rel), kini["file"].get(rel)
        if a is None or b is None:
            return f"file game {'baru' if a is None else 'hilang'}: {rel}"
        # baru dicadangkan (saat Inject): salinannya bisa berwaktu lain di penyimpanan HP, jadi cukup ukurannya
        if a[0] != b[0] or (a[2] == b[2] and abs(a[1] - b[1]) > 2):
            return f"file game berubah: {rel}"
    return None


def _aksi_ekstrak(pr):
    print(f"\n== EKSTRAK: {pr.nama} ({pr.engine}{' ' + pr.varian if pr.varian else ''}) ==")
    pr.tinjau_baru = None
    arsip_besar = _ukuran_arsip_game(pr.folder)
    if arsip_besar > 200 * 1048576 and not cek_ruang(pr.kerja, arsip_besar, 2.5, "Ekstrak arsip"):
        return False
    if pr.engine not in EKSTRAK_ENGINE and pr.engine not in VN_ENGINE:
        print("Engine belum didukung.")
        return False
    awal = {}

    def simpan(es):
        if "lama" not in awal:                             # dibaca sekali, sebelum ditimpa penyimpanan pertama
            awal["lama"] = muat_entries(pr)
        return _simpan_ambil(pr, es, awal["lama"], cadangkan="asal" not in awal)

    def simpan_dulu_(es):                                  # dipanggil Asisten sebelum menguji resep
        with contextlib.redirect_stdout(io.StringIO()) as catatan:
            hasil = simpan([dict(e) for e in es])
        awal.update(asal=es, hasil=hasil, catatan=catatan.getvalue())

    pr._simpan_dulu = simpan_dulu_
    pr._korpus_ambil = ()
    try:
        entries = asisten_jalankan_ekstrak(pr, ekstrak_engine)
    finally:
        pr.__dict__.pop("_simpan_dulu", None)
        korpus = pr.__dict__.pop("_korpus_ambil", None)
    if pr.engine not in ("UNITY", "UNREAL", "GODOT"):      # tiga engine itu melapor sendiri di dalam pembacanya
        lapor_tak_terbaca(pr, bool(entries))
    if "asal" in awal and entries is awal["asal"]:                   # Asisten tidak menambah apa pun: yang tersimpan tadi sudah final
        print(awal["catatan"], end="")
        hasil = awal["hasil"]
    else:
        pr._korpus_ambil = korpus or ()
        try:
            hasil = simpan(entries)
        finally:
            pr.__dict__.pop("_korpus_ambil", None)
    if not hasil:
        print("Tidak ada teks yang ditemukan.")
        return False
    entries, dipulihkan = hasil
    per_kind = Counter(e.get("kind", "?") for e in entries)
    print(f"{len(entries)} entri tersimpan ke {pr.dir_teks}  ({len(pr._cache_teks)} file bagian)")
    print("  " + ", ".join(f"{k}: {v}" for k, v in per_kind.most_common()))
    n_dlg = sum(1 for e in entries if e.get("kind") == "dialog")
    n_pem = sum(1 for e in entries if e.get("kind") == "dialog" and e.get("pembicara"))
    if n_dlg:
        print(f"  Pembicara dikenali: {n_pem} dari {n_dlg} dialog (dipakai AI untuk gaya bicara per tokoh)")
    if dipulihkan:
        print(f"  {dipulihkan} terjemahan lama dipertahankan (cadangan folder: teks.bak)")
    simpan_cek_bahasa(pr, entries)                   # Bahasa sumber di Pengaturan cocok dengan teks game ini?
    try:
        peta_cakupan_umum(pr, entries)              # baca semua file game: kalimat yang belum ikut diambil
    except Exception as ex:
        catat_galat_diam()
        print(f"  [Info] Pembacaan menyeluruh dilewati ({ex.__class__.__name__}).")
    if pr.engine in ("GODOT", "KIRIKIRI", "WOLF", "UNREAL", "GAMEMAKER"):
        simpan_json(os.path.join(pr.kerja, "uji_kemas_ulang.json"), uji_kemas_ulang_engine(pr))
    return True


def _simpan_ambil(pr, entries, lama, cadangkan=True):
    """Hasil Ambil teks dirapikan, digabung dengan terjemahan `lama`, lalu disimpan. -> (entries, jumlah terjemahan yang
    dipertahankan) atau None bila kosong. cadangkan=False: cadangan teks.bak sudah dibuat penyimpanan sebelumnya."""
    if entries:
        entries, _ = saring_jangan_terjemah(pr, entries)       # kamus jangan diterjemahkan dicek paling awal
    if not entries:
        return None
    if pr.engine != "RENPY":
        isi_pembicara(entries)
    isi_grup(entries)
    tandai_dilewati(entries, pola_engine(pr), pr.engine)
    tandai_otomatis(entries)
    pasang_batas_ui(entries, pr.engine)
    dipulihkan = 0

    def rasio_jp(es):
        t = [e for e in es if e.get("kind") == "dialog"]
        return (sum(1 for e in t if JP.search(e["original"])) / len(t)) if len(t) >= 20 else None
    rb = rasio_jp(entries)
    rl = rasio_jp(lama["entries"]) if lama else None
    if (rl is not None and rb is not None and rl > 0.3 and rb < rl - 0.3) or (rb is not None and rb < 0.1 and SET["bahasa_sumber"] == "Jepang"):
        print("  [!] PERINGATAN: teks hasil ekstrak tampak SUDAH BUKAN bahasa asli (kurang aksara Jepang).")
        print(f"      Kemungkinan cadangan {pr.asli} berisi file yang sudah diterjemahkan.")
        print("      Perbaikan: taruh file game ASLI yang bersih, hapus folder _asli/<game> tadi, lalu Ekstrak lagi.")
    if lama:
        if os.path.isdir(pr.dir_teks) and cadangkan:
            bak = pr.dir_teks + ".bak"
            shutil.rmtree(bak, ignore_errors=True)
            shutil.copytree(pr.dir_teks, bak)
        peta = {(e["file"], e["path"], e["original"]): e for e in lama["entries"]}
        for e in entries:
            o = peta.get((e["file"], e["path"], e["original"]))
            if not o:
                continue
            if o.get("translation"):
                e["translation"] = o["translation"]
                dipulihkan += 1
            for k in ("lain", "boleh", "bukan_lain", "bukan_kode", "tl_sebelum_kode", "kamus", "sumber", "tl_ai", "pilih_ai", "disesuaikan", "opsi_arti",
                      "ui_kembali", "tanda", "tl_kunci", "catatan", "asli_lama", "tl_lama", "model"):
                if o.get(k) is not None:
                    e[k] = o[k]
            if o.get("pembicara_manual"):                  # koreksi pembicara dari editor menang atas tebakan
                e["pembicara"], e["pembicara_manual"] = o.get("pembicara", ""), True
        pr._laporan_versi = bawa_terjemahan_pindah(entries, [e for e in lama["entries"] if e.get("kind") != "lolos"], peta)
        entries.extend(dict(e) for e in lama["entries"] if e.get("kind") == "lolos")   # teks lolos dari Uji main tetap ada
        dipulihkan += pr._laporan_versi["dipindah"]
    lepas_lain_keliru(entries, pola_engine(pr))   # tanda 'bahasa lain' lama yang tak cocok dengan bahasa sumber sekarang
    rapikan_kode_aset(entries, pr.engine, pola_engine(pr))   # terjemahan lama baris kode aset tidak ikut disuntik
    data_baru = {"engine": pr.engine, "varian": pr.varian, "info_wajah": 1, "entries": entries}
    if pr.engine in ("MV", "MZ", "RGSS"):
        try:
            data_baru["nama_peta"] = nama_peta(pr)
        except Exception:
            data_baru["nama_peta"] = {}
        if SET.get("db_mode", "aman") == "aman":
            pindai_rujukan(pr, entries)
    pr._cache_teks = {}
    if os.path.isdir(pr.dir_teks):                       # susun ulang bersih (file bagian lama yang tak terpakai dihapus)
        for r, _, fs in os.walk(pr.dir_teks):
            for f in fs:
                rel = os.path.relpath(os.path.join(r, f), pr.dir_teks).replace(os.sep, "/")
                if f.endswith(".json") and rel not in ("00_indeks.json", REL_TINJAU):
                    os.remove(os.path.join(r, f))
    simpan_teks(pr, data_baru)
    if os.path.exists(pr.file_json):
        os.replace(pr.file_json, pr.file_json + ".lama")
    tulis_tinjau(pr, getattr(pr, "tinjau_baru", None))
    return entries, dipulihkan


def bawa_terjemahan_pindah(entries, lama_entries, peta_persis):
    """Setelah pencocokan persis (file, path, asli): bawa terjemahan baris yang PINDAH tempat
    (file sama / file lain, teks asli sama) dan catat baris baru, berubah, dan hilang. -> laporan."""
    dipakai = {(e["file"], e["path"], e["original"]) for e in entries if (e["file"], e["path"], e["original"]) in peta_persis}
    per_file_asli, per_asli = defaultdict(list), defaultdict(list)
    per_tempat = {}
    for o in lama_entries:
        k = (o["file"], o["path"], o["original"])
        per_tempat[(o["file"], o["path"])] = o
        if k in dipakai or not (o.get("translation") or "").strip():
            continue
        per_file_asli[(o["file"], o["original"])].append(o)
        per_asli[o["original"]].append(o)
    lap = {"dipindah": 0, "baru": [], "berubah": [], "hilang": []}
    terpakai = set()
    asli_baru = {e["original"] for e in entries}
    for e in entries:
        if (e["file"], e["path"], e["original"]) in peta_persis:
            continue
        kand = [o for o in per_file_asli.get((e["file"], e["original"]), []) if id(o) not in terpakai] or \
            [o for o in per_asli.get(e["original"], []) if id(o) not in terpakai] or per_asli.get(e["original"], [])
        tl = {o["translation"] for o in kand}
        if kand and len(tl) == 1:
            o = kand[0]
            terpakai.add(id(o))
            e["translation"] = o["translation"]
            for k in ("kamus", "sumber", "tanda", "tl_kunci", "catatan", "boleh"):
                if o.get(k) is not None:
                    e[k] = o[k]
            lap["dipindah"] += 1
            continue
        o = per_tempat.get((e["file"], e["path"]))
        if o and o["original"] != e["original"] and (o.get("translation") or "").strip() and o["original"] not in asli_baru:
            terpakai.add(id(o))
            e["asli_lama"], e["tl_lama"] = o["original"], o["translation"]
            if not e.get("tanda"):
                e["tanda"] = "cek"
            lap["berubah"].append(e)
        else:
            lap["baru"].append(e)
    for o in lama_entries:
        if (o.get("translation") or "").strip() and (o["file"], o["path"], o["original"]) not in dipakai \
                and id(o) not in terpakai and o["original"] not in asli_baru:
            lap["hilang"].append(o)
    return lap


def tulis_laporan_versi(pr, lap):
    """Simpan laporan pindah versi ke _kerja/<game>/laporan_versi_baru.txt -> path."""
    f = os.path.join(pr.kerja, "laporan_versi_baru.txt")
    baris = [f"Laporan pindah ke versi baru: {pr.nama}  ({time.strftime('%Y-%m-%d %H:%M')})", "",
             f"Terjemahan lama yang dibawa: tempat sama + {lap['dipindah']} baris yang pindah tempat",
             f"Baris BARU (belum diterjemahkan): {len(lap['baru'])}",
             f"Baris BERUBAH (teks asli diganti pembuat game; ditandai 🔵 Cek nanti, terjemahan lama ada di editor): {len(lap['berubah'])}",
             f"Baris HILANG (ada di versi lama, tidak ada lagi): {len(lap['hilang'])}", ""]
    for judul, daf, f_ in (("== BERUBAH ==", lap["berubah"], lambda e: f"{e['file']} {e['path']}\n  lama: {e.get('asli_lama', '')}\n  baru: {e['original']}\n  terjemahan lama: {e.get('tl_lama', '')}"),
                           ("== BARU ==", lap["baru"], lambda e: f"{e['file']} {e['path']}\n  {e['original']}"),
                           ("== HILANG ==", lap["hilang"], lambda e: f"{e['file']} {e['path']}\n  {e['original']}\n  terjemahan: {e.get('translation', '')}")):
        if daf:
            baris.append(judul)
            baris += [f_(e) for e in daf[:3000]]
            if len(daf) > 3000:
                baris.append(f"... dan {len(daf) - 3000} lainnya")
            baris.append("")
    os.makedirs(pr.kerja, exist_ok=True)
    with open(f, "w", encoding="utf-8") as fh:
        fh.write("\n".join(baris))
    return f


def pindah_versi_baru(pr):
    """Game diperbarui pembuatnya: file game baru sudah ditimpa ke folder game.
    Cadangan asli lama disingkirkan, teks diambil ulang dari versi baru, terjemahan lama dibawa, lalu dilaporkan."""
    if not ada_teks(pr):
        print("Teks game ini belum pernah diambil. Pakai langkah 1 Ambil teks saja.")
        return None
    lama_asli = pr.asli + ".versi_lama"
    if os.path.isdir(pr.asli):
        shutil.rmtree(lama_asli, ignore_errors=True)
        os.replace(pr.asli, lama_asli)
    print("Cadangan asli versi lama disimpan sebagai " + os.path.basename(lama_asli) + ". File game sekarang dianggap versi baru yang asli.")
    pr._laporan_versi = None
    tl_lama = {(e.get("translation") or "").strip() for e in muat_entries(pr)["entries"] if (e.get("translation") or "").strip()}
    try:
        ok = aksi_ekstrak(pr)
        if ok:
            baru = [e["original"].strip() for e in muat_entries(pr)["entries"] if e.get("kind") in ("dialog", "database")]
            sudah_tl = sum(1 for o in baru if o in tl_lama)
            if len(baru) >= 5 and sudah_tl > len(baru) * 0.3:
                print(f"  [!] {sudah_tl} dari {len(baru)} teks di folder game ternyata SUDAH terjemahan kita: file game versi baru belum ditimpa.")
                print("      Salin dulu file game versi baru (dari unduhan pembuat game) ke folder game, lalu ulangi.")
                bak = pr.dir_teks + ".bak"
                if os.path.isdir(bak):
                    shutil.rmtree(pr.dir_teks, ignore_errors=True)
                    shutil.copytree(bak, pr.dir_teks)
                    pr._cache_teks = {}
                shutil.rmtree(pr.asli, ignore_errors=True)
                ok = False
    except BaseException:
        ok = False
        raise
    finally:
        if not ok and os.path.isdir(lama_asli) and not os.path.isdir(pr.asli):
            os.replace(lama_asli, pr.asli)
    lap = getattr(pr, "_laporan_versi", None)
    if not ok or lap is None:
        print("Pindah versi dibatalkan; cadangan asli lama dikembalikan.")
        return None
    f = tulis_laporan_versi(pr, lap)
    print(f"\nPindah versi selesai: {lap['dipindah']} baris pindah tempat ikut dibawa, {len(lap['baru'])} baru, "
          f"{len(lap['berubah'])} berubah (🔵), {len(lap['hilang'])} hilang.")
    print("Laporan lengkap: " + f)
    print("Lanjutkan dengan langkah 2 Terjemahkan (hanya baris baru/berubah yang dikirim ke AI), lalu langkah 3.")
    return {"dipindah": lap["dipindah"], "baru": len(lap["baru"]), "berubah": len(lap["berubah"]),
            "hilang": len(lap["hilang"]), "laporan": f}


# ---------- inject per bagian, verifikasi, riwayat titik pulih (poin 15 & 13d) ----------
INJEK = {"tinjau": True, "gambar": True}
EKS_ARSIP = (".rgss3a", ".rgss2a", ".rgssad")
LEWAT_CMD_VERIF = (101, 401, 405, 408, 655)       # perintah yang boleh bertambah saat kotak dialog dipecah / teks dibungkus


def baca_status_inject(pr):
    f = os.path.join(pr.kerja, "status_inject.json")
    try:
        return baca_json(f) if os.path.exists(f) else {"aktif": None}
    except Exception:
        return {"aktif": None}


def tulis_status_inject(pr, st):
    simpan_json(os.path.join(pr.kerja, "status_inject.json"), st)


def _sama_file(a, b):
    try:
        sa, sb = os.stat(a), os.stat(b)
    except OSError:
        return False
    if sa.st_size != sb.st_size or int(sa.st_mtime) != int(sb.st_mtime):
        return False
    # Ukuran dan detiknya sama belum tentu isinya sama: bundle Unity sengaja disamakan ukurannya saat Inject, dan
    # Inject bisa jatuh di detik yang sama dengan pembongkaran. Waktu yang persis sama (salinan copy2) = tidak berubah;
    # selain itu, atau bila penyimpanan hanya mencatat detik bulat, isinya dibandingkan.
    persis = sa.st_mtime_ns == sb.st_mtime_ns
    if persis and (sa.st_mtime_ns % 1_000_000_000 or sa.st_size > 32 * 1048576):
        return True
    try:
        with open(a, "rb") as fa, open(b, "rb") as fb:
            while True:
                x, y = fa.read(1048576), fb.read(1048576)
                if x != y:
                    return False
                if not x:
                    return True
    except OSError:
        return False


def _pasangan_asli(pr):
    """[(salinan_asli, lokasi_sekarang, rel)] untuk semua file yang pernah dicadangkan."""
    out = []
    if not os.path.isdir(pr.asli):
        return out
    for r, _, fs in os.walk(pr.asli):
        for f in fs:
            src = os.path.join(r, f)
            rel = os.path.relpath(src, pr.asli)
            if rel.split(os.sep)[0] == "_paket":
                dst = os.path.join(pr.kerja, "paket", os.path.relpath(rel, "_paket"))
            else:
                dst = os.path.join(pr.folder, rel)
            out.append((src, dst, rel.replace(os.sep, "/")))
    return out


def reset_ke_asli(pr):
    """Kembalikan file game yang berubah ke salinan asli (arsip RGSS yang sudah dibongkar tidak dikembalikan),
    dan hapus file buatan program. Dipakai sebelum Inject agar hasil selalu = asli + bagian aktif."""
    n = pr.hapus_buatan()
    for src, dst, rel in _pasangan_asli(pr):
        if rel.lower().endswith(EKS_ARSIP) or (os.path.exists(dst) and _sama_file(src, dst)):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        n += 1
    return n


def file_berubah(pr):
    """[(asli, sekarang, rel)] file game yang isinya kini berbeda dari asli."""
    return [(s_, d, r) for s_, d, r in _pasangan_asli(pr)
            if not r.lower().endswith(EKS_ARSIP) and os.path.exists(d) and not _sama_file(s_, d)]


def _sama_struktur(a, b):
    """Sama kecuali isi teks. Daftar perintah event boleh berbeda pada perintah teks (kotak dipecah ulang)."""
    if isinstance(a, str) and isinstance(b, str):
        return True
    if isinstance(a, bool) or isinstance(b, bool) or not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        if type(a) is not type(b):
            return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_sama_struktur(a[k], b[k]) for k in a)
    if isinstance(a, list):
        if any(isinstance(x, dict) and "code" in x for x in a[:3]):
            a = [x for x in a if not (isinstance(x, dict) and x.get("code") in LEWAT_CMD_VERIF)]
            b = [x for x in b if not (isinstance(x, dict) and x.get("code") in LEWAT_CMD_VERIF)]
        return len(a) == len(b) and all(_sama_struktur(x, y) for x, y in zip(a, b))
    return a == b


RUBY_VERIFIKASI = r'''
LEWAT = [101, 401, 405, 408, 655]
def cmd_v?(c); !c.nil? && !c.is_a?(String) && !c.is_a?(Numeric) && c.instance_variable_defined?(:@code); end
def sama(a, b, d = 0)
  return true if a.is_a?(String) && b.is_a?(String)
  return false unless a.class == b.class
  return true if d > 200
  case a
  when Numeric, Symbol, TrueClass, FalseClass, NilClass then a == b
  when UDDasar then a.instance_variable_get(:@raw) == b.instance_variable_get(:@raw)
  when Array
    if cmd_v?(a.compact.first) || cmd_v?(b.compact.first)
      a = a.reject { |x| cmd_v?(x) && LEWAT.include?(x.instance_variable_get(:@code)) }
      b = b.reject { |x| cmd_v?(x) && LEWAT.include?(x.instance_variable_get(:@code)) }
    end
    a.size == b.size && a.zip(b).all? { |x, y| sama(x, y, d + 1) }
  when Hash then a.keys == b.keys && a.keys.all? { |k| sama(a[k], b[k], d + 1) }
  else
    ia = a.instance_variables.sort; ib = b.instance_variables.sort
    ia == ib && ia.all? { |iv| sama(a.instance_variable_get(iv), b.instance_variable_get(iv), d + 1) }
  end
end
pasangan = JSON.parse(File.read(ARGV[0], encoding: 'UTF-8'))
buruk = []
pasangan.each do |asli, baru, rel|
  begin
    buruk << [rel, 'struktur data berbeda dari asli'] unless sama(muat(asli), muat(baru))
  rescue Exception => e
    buruk << [rel, "tidak bisa dibaca ulang (#{e.class})"]
  end
end
File.write(ARGV[1], JSON.generate(buruk), encoding: 'UTF-8')
'''


def verifikasi_inject(pr):
    """Poin 13d. Muat ulang setiap file data yang berubah; bila struktur (selain teks) beda dari asli atau tak terbaca,
    file itu dikembalikan ke asli. -> [(rel, alasan)]"""
    rusak, rb = [], []
    for src, dst, rel in file_berubah(pr):
        low = rel.lower()
        if low.endswith(".json") and "/data/" in "/" + low.replace("\\", "/"):
            try:
                if not _sama_struktur(baca_json(src), baca_json(dst)):
                    rusak.append((rel, "struktur data berbeda dari asli"))
            except Exception as ex:
                rusak.append((rel, f"tidak bisa dibaca ulang ({ex.__class__.__name__})"))
        elif low.endswith((".rvdata2", ".rvdata", ".rxdata")):
            rb.append([src, dst, rel])
    if rb and not rgss_pakai_ruby():
        rusak += [tuple(x) for x in rgss_verifikasi_python(rb)]
    elif rb:
        helper = os.path.join(pr.kerja, "rgss_verifikasi.rb")
        with open(helper, "w", encoding="utf-8") as f:
            f.write(RUBY_HELPER.split("spec = JSON.parse")[0] + RUBY_VERIFIKASI)
        f_in, f_out = os.path.join(pr.kerja, "_verif.json"), os.path.join(pr.kerja, "_verif_hasil.json")
        simpan_json(f_in, rb, rapat=True)
        subprocess.run([cari_ruby(), helper, f_in, f_out], capture_output=True, text=True)
        if os.path.exists(f_out):
            rusak += [tuple(x) for x in baca_json(f_out)]
            os.remove(f_out)
        else:
            print("  [!] Verifikasi RGSS tidak berjalan (Ruby gagal); hasil inject tidak diperiksa.")
        os.remove(f_in)
    peta = {r: (s_, d) for s_, d, r in _pasangan_asli(pr)}
    for rel, _ in rusak:
        if rel in peta:
            shutil.copy2(*peta[rel])
    return rusak


def daftar_titik(pr):
    out = []
    if os.path.isdir(pr.dir_riwayat):
        for n in sorted(os.listdir(pr.dir_riwayat)):
            f = os.path.join(pr.dir_riwayat, n, "manifest.json")
            if os.path.exists(f):
                try:
                    out.append((n, baca_json(f)))
                except Exception:
                    catat_galat_diam()
    return out


# Titik pulih file besar hanya menyimpan bagian yang berbeda dari salinan asli di _asli/ (dulu salinan utuh: ratusan MB tiap
# Inject di game Unity/GameMaker). Isi <file>.beda: kepala JSON satu baris, lalu data barunya. Langkahnya bergantian:
# [posisi di asli, panjang] = salin dari asli, [panjang] = ambil dari data baru berikutnya.
BEDA_MIN = 1 << 20
_BEDA_BLOK = 1 << 20


def _sidik_isi(path):
    h = hashlib.blake2b(digest_size=16)
    with open(path, "rb") as f:
        while x := f.read(_BEDA_BLOK):
            h.update(x)
    return h.hexdigest()


def beda_buat(asli, baru, tujuan, porsi=0.6):
    """Tulis <tujuan> berisi beda `baru` terhadap `asli`. False bila bedanya lebih dari `porsi` ukuran file (lebih baik disalin utuh)."""
    ua, ub = os.path.getsize(asli), os.path.getsize(baru)
    langkah, sisa_lit = [], int(ub * porsi)
    with open(asli, "rb") as fa, open(baru, "rb") as fb:
        def di(f, p, n):
            f.seek(p)
            return f.read(n)

        def lit(a, z):
            nonlocal sisa_lit
            if z > a:
                langkah.append((None, a, z - a))
                sisa_lit -= z - a

        a = b = awal_lit = 0
        jendela, w0 = b"", -1                          # potongan asli tempat sambungan berikutnya dicari
        while b < ub and sisa_lit > 0:
            # 1) maju selama sama
            a0, b0 = a, b
            while True:
                n = _BEDA_BLOK if b - b0 >= 65536 else 65536
                x, y = di(fa, a, n), di(fb, b, n)
                if x and x == y:
                    a, b = a + len(x), b + len(x)
                    continue
                lo, hi = 0, min(len(x), len(y))        # awalan terpanjang yang sama
                while lo < hi:
                    t = (lo + hi + 1) // 2
                    if x[lo:t] == y[lo:t]:
                        lo = t
                    else:
                        hi = t - 1
                a, b = a + lo, b + lo
                break
            if b - b0 >= 256:
                lit(awal_lit, b0)
                langkah.append((a0, b0, b - b0))
                awal_lit = b
            if b >= ub:
                break
            # 2) cari tempat isi baru sama lagi dengan asli
            p, maju, ketemu = b, 256, None
            while p + 32 + maju <= ub and p - awal_lit < sisa_lit:
                p += maju
                maju = min(65536, maju + maju // 8)
                cari, harap = di(fb, p, 32), a + p - b
                if di(fa, harap, 32) == cari:
                    ketemu = harap
                    break
                if len(set(cari)) < 6:                 # nol atau pengisi: ada di mana-mana
                    continue
                if w0 < 0 or not w0 <= max(0, harap - 65536) or harap + 65536 > w0 + len(jendela) and w0 + len(jendela) < ua:
                    w0 = max(0, harap - (256 << 10))
                    jendela = di(fa, w0, 5 << 18)
                j = jendela.find(cari)
                if j >= 0:
                    ketemu = w0 + j
                    break
            if ketemu is None:
                b = ub
                break
            n = min(p - awal_lit, ketemu, 65536)       # mundur: bagian sebelum titik temu yang ternyata juga sama
            x, y = di(fa, ketemu - n, n), di(fb, p - n, n)
            k = 0
            while k < n and x[n - 1 - k] == y[n - 1 - k]:
                k += 1
            a, b = ketemu - k, p - k
        lit(awal_lit, ub if b >= ub else b)
        if sisa_lit <= 0 or b < ub:
            return False
        kepala = {"asli": [ua, _sidik_isi(asli)], "baru": [ub, _sidik_isi(baru)],
                  "langkah": [[n] if q is None else [q, n] for q, _, n in langkah]}
        with open(tujuan, "wb") as o:
            o.write(json.dumps(kepala, separators=(",", ":")).encode("ascii") + b"\n")
            for q, r, n in langkah:
                if q is None:
                    fb.seek(r)
                    while n:
                        x = fb.read(min(n, _BEDA_BLOK))
                        o.write(x)
                        n -= len(x)
    return True


def beda_pakai(asli, beda, tujuan):
    """asli + beda -> tujuan (ditulis utuh dulu, lalu diganti). ValueError bila asli bukan yang dulu atau hasilnya tidak sama."""
    sementara = tujuan + ".sementara"
    try:
        with open(beda, "rb") as f:
            kepala = json.loads(f.readline())
            if os.path.getsize(asli) != kepala["asli"][0] or _sidik_isi(asli) != kepala["asli"][1]:
                raise ValueError("salinan asli berbeda dari saat titik pulih dibuat")
            h = hashlib.blake2b(digest_size=16)
            with open(asli, "rb") as fa, open(sementara, "wb") as o:
                for x in kepala["langkah"]:
                    sumber, n = (f, x[0]) if len(x) == 1 else (fa, x[1])
                    if len(x) == 2:
                        fa.seek(x[0])
                    while n:
                        d = sumber.read(min(n, _BEDA_BLOK))
                        if not d:
                            raise ValueError("berkas titik pulih terpotong")
                        o.write(d)
                        h.update(d)
                        n -= len(d)
        if os.path.getsize(sementara) != kepala["baru"][0] or h.hexdigest() != kepala["baru"][1]:
            raise ValueError("isi titik pulih rusak")
        os.replace(sementara, tujuan)
    finally:
        if os.path.exists(sementara):
            os.remove(sementara)


def simpan_titik_pulih(pr, aktif):
    """Salin semua file game yang kini berbeda dari asli (hasil inject ini) ke riwayat/<waktu>/."""
    ubah = [(d, r) for _, d, r in file_berubah(pr) if not r.startswith("_paket")]
    dibuat = [os.path.relpath(x, pr.folder).replace(os.sep, "/") for x in pr.daftar_dibuat() if os.path.isfile(x)]
    if not ubah and not dibuat:
        return None
    nama = time.strftime("%Y%m%d-%H%M%S")
    d = os.path.join(pr.dir_riwayat, nama)
    k = 1
    while os.path.exists(d):
        k += 1
        d = os.path.join(pr.dir_riwayat, f"{nama}-{k}")
    total = 0
    asli = {r: s_ for s_, _, r in _pasangan_asli(pr)}
    for src, rel in ubah + [(os.path.join(pr.folder, r), r) for r in dibuat]:
        if rel in asli and os.path.getsize(src) >= BEDA_MIN:
            tj = os.path.join(d, "beda", *rel.split("/")) + ".beda"
            os.makedirs(os.path.dirname(tj), exist_ok=True)
            try:
                if beda_buat(asli[rel], src, tj):
                    total += os.path.getsize(tj)
                    continue
            except (OSError, ValueError):
                catat_galat_diam()
            if os.path.exists(tj):
                os.remove(tj)
        tj = os.path.join(d, "file", *rel.split("/"))
        os.makedirs(os.path.dirname(tj), exist_ok=True)
        shutil.copy2(src, tj)
        total += os.path.getsize(src)
    simpan_json(os.path.join(d, "manifest.json"), {
        "waktu": time.strftime("%d-%m-%Y %H:%M:%S"), "aktif": aktif, "file": [r for _, r in ubah], "dibuat": dibuat,
        "ukuran_mb": round(total / 1048576, 1)})
    titik = daftar_titik(pr)
    maks = max(1, int(SET.get("riwayat_maks", 5) or 5))
    if total > 100 * 1048576:                        # kemasan besar (app.asar / package.nw / xp3): hemat memori
        maks = min(maks, 2)
    for n_, _ in titik[:-maks]:
        shutil.rmtree(os.path.join(pr.dir_riwayat, n_), ignore_errors=True)
    return os.path.basename(d)


def pulihkan_titik(pr, nama):
    """Game kembali persis seperti sesudah inject pada titik itu."""
    m = baca_json(os.path.join(pr.dir_riwayat, nama, "manifest.json"))
    reset_ke_asli(pr)
    n, asli = 0, {r: s_ for s_, _, r in _pasangan_asli(pr)}
    for rel in m.get("file", []) + m.get("dibuat", []):
        src = os.path.join(pr.dir_riwayat, nama, "file", *rel.split("/"))
        beda = os.path.join(pr.dir_riwayat, nama, "beda", *rel.split("/")) + ".beda"
        if os.path.exists(beda):
            try:
                beda_pakai(asli[rel], beda, os.path.join(pr.folder, *rel.split("/")))
                n += 1
            except (OSError, ValueError, KeyError) as ex:
                print(f"  [!] {rel} tidak bisa dikembalikan ke titik ini ({ex}); file aslinya dipakai. Jalankan Inject lagi.")
        elif os.path.exists(src):
            dst = os.path.join(pr.folder, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            n += 1
    for rel in m.get("dibuat", []):
        pr.catat_baru(os.path.join(pr.folder, *rel.split("/")))
    st = baca_status_inject(pr)
    st["aktif"] = m.get("aktif")
    tulis_status_inject(pr, st)
    sinkron_dari_status(pr)
    return n


def lapor_titik(pr, nama):
    """Cek ulang setelah kembali ke titik pulih: file game = salinan di titik itu."""
    m = baca_json(os.path.join(pr.dir_riwayat, nama, "manifest.json"))
    beda = []
    for rel in m.get("file", []) + m.get("dibuat", []):
        src = os.path.join(pr.dir_riwayat, nama, "file", *rel.split("/"))
        dst = os.path.join(pr.folder, *rel.split("/"))
        f_beda = os.path.join(pr.dir_riwayat, nama, "beda", *rel.split("/")) + ".beda"
        if os.path.exists(f_beda):
            with open(f_beda, "rb") as f:
                sama = os.path.exists(dst) and [os.path.getsize(dst), _sidik_isi(dst)] == json.loads(f.readline())["baru"]
            if not sama:
                beda.append(rel)
        elif os.path.exists(src) and not _sama_isi(src, dst):
            beda.append(rel)
    ak = m.get("aktif")
    print(f"\n--- HASIL PULIHKAN: titik {m.get('waktu')} ---")
    if beda:
        print(f"✗ {len(beda)} file belum sama dengan titik itu: " + ", ".join(beda[:6]))
    else:
        print(f"✓ Terverifikasi: {len(m.get('file', [])) + len(m.get('dibuat', []))} file sama dengan titik pulih itu.")
    print("  Bagian aktif sekarang: " + ("semua" if ak is None else (", ".join(ak[:6]) + (" ..." if len(ak) > 6 else "")
                                                                   if ak else "tidak ada (game asli)")))
    return beda


def daftar_bagian(pr, data):
    """[(rel, judul, jumlah, selesai)] semua bagian yang bisa di-inject (+ tinjau & gambar)."""
    per = {}
    peta = data.get("nama_peta") or {}
    for e in data["entries"]:
        rel, judul, _ = bagian_untuk(e, pr.engine, peta)
        b = per.setdefault(rel, [rel, judul, 0, 0])
        b[2] += 1
        b[3] += bool((e.get("translation") or "").strip()) and e["translation"] != e["original"]
    out = [tuple(v) for _, v in sorted(per.items())]
    d = muat_tinjau(pr)
    if d and d.get("entries"):
        es = d["entries"]
        out.append((REL_TINJAU, "Perlu tinjau - komentar, script & plugin (hanya yang disetujui)", len(es),
                    sum(1 for e in es if _boleh(e) and (e.get("translation") or "").strip())))
    if os.path.isdir(folder_gambar(pr)) and any(fs for _, _, fs in os.walk(folder_gambar(pr))):
        out.append(("gambar", "Gambar pengganti (folder gambar/)", 0, 0))
    return out


def _urai_pilihan(teks, bag):
    """'1,3,5-7' / 'dialog' (awalan nama file) / 'semua' -> daftar rel."""
    teks = teks.strip().lower()
    if teks in ("semua", "all", "*"):
        return [b[0] for b in bag]
    pilih = []
    for bagian_ in re.split(r"[,\s]+", teks):
        if not bagian_:
            continue
        m = re.fullmatch(r"(\d+)-(\d+)", bagian_)
        if m:
            pilih += [bag[i - 1][0] for i in range(int(m.group(1)), int(m.group(2)) + 1) if 1 <= i <= len(bag)]
        elif bagian_.isdigit():
            if 1 <= int(bagian_) <= len(bag):
                pilih.append(bag[int(bagian_) - 1][0])
        else:
            pilih += [b[0] for b in bag if b[0].lower().startswith(bagian_)]
    return list(dict.fromkeys(pilih))


def _tampil_bagian(bag, aktif):
    for i, (rel, judul, n, ok) in enumerate(bag, 1):
        tanda = "x" if aktif is None or rel in aktif else " "
        isi = f"{ok}/{n} diterjemahkan" if n else ""
        print(f"  [{tanda}] {i:>2}. {rel:<44} {isi}")


def menu_inject(pr):
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ekstrak dulu.")
        return
    while True:
        st = baca_status_inject(pr)
        aktif = st.get("aktif")
        bag = daftar_bagian(pr, data)
        print()
        UI.menu("Inject", [(None, [
            ("1", "Inject SEMUA bagian"),
            ("2", "Pilih bagian yang di-inject (bagian lain kembali ke asli) - untuk mencoba dulu"),
            ("3", "Tambah bagian ke yang aktif"),
            ("4", "Lepas bagian dari yang aktif"),
            ("5", "Inject ulang dengan pilihan sekarang (mis. setelah mengedit terjemahan)"),
            ("6", "Inject gambar saja (teks yang sudah masuk tidak diulang)"),
            ("0", "Kembali")])],
            status=["Aktif sekarang: " + ("SEMUA bagian" if aktif is None else f"{len(aktif)} dari {len(bag)} bagian"),
                    "Setiap Inject = file asli + bagian aktif, lalu diverifikasi & dibuat titik pulih."])
        p = tanya("Pilih", "0")
        if p == "0":
            return
        if p == "1":
            pr.hasil_inject = None
            lapor_inject(pr, aksi_inject(pr, None))
            return
        if p == "5":
            pr.hasil_inject = None
            lapor_inject(pr, aksi_inject(pr))
            return
        if p == "6":
            inject_gambar(pr)
            return
        if p in ("2", "3", "4"):
            _tampil_bagian(bag, aktif)
            print("Ketik nomor (1,3,5-7), awal nama (mis. dialog, database/item), atau 'semua'.")
            pil = _urai_pilihan(tanya("Bagian"), bag)
            if not pil:
                print("Tidak ada yang dipilih.")
                continue
            kini = [b[0] for b in bag] if aktif is None else list(aktif)
            if p == "2":
                baru = pil
            elif p == "3":
                baru = list(dict.fromkeys(kini + pil))
            else:
                baru = [x for x in kini if x not in pil]
            print(f"Akan di-inject {len(baru)} bagian: " + ", ".join(baru[:8]) + (" ..." if len(baru) > 8 else ""))
            if tanya("Lanjut? (y/n)", "y").lower().startswith("y"):
                aksi_inject(pr, None if set(baru) >= {b[0] for b in bag} else baru)
            return


def menu_pulihkan(pr):
    while True:
        titik = daftar_titik(pr)
        print()
        UI.menu("Pulihkan", [(None, [
            ("1", "Batalkan inject terakhir (kembali ke titik sebelumnya)"),
            ("2", "Pilih titik pulih dari riwayat"),
            ("3", "Lepas bagian tertentu (inject ulang tanpa bagian itu)"),
            ("4", "Kembalikan file game tertentu ke asli"),
            ("5", "Kembalikan SEMUA ke asli", "bahaya"),
            ("0", "Kembali")])], status=[f"Titik pulih tersimpan: {len(titik)} (maks {SET.get('riwayat_maks', 5)})"])
        p = tanya("Pilih", "0")
        if p == "0":
            return
        if p == "1":
            if not titik:
                print("Belum ada riwayat inject.")
                continue
            terakhir = titik[-1][0]
            if len(titik) >= 2:
                n = pulihkan_titik(pr, titik[-2][0])
                print(f"Kembali ke titik {titik[-2][0]} ({titik[-2][1].get('waktu')}): {n} file dipulihkan.")
            else:
                n = reset_ke_asli(pr)
                st = baca_status_inject(pr)
                st["aktif"] = []
                tulis_status_inject(pr, st)
                sinkron_dari_status(pr)
                print(f"Itu inject pertama: game dikembalikan ke asli ({n} file). Bagian aktif dikosongkan.")
            shutil.rmtree(os.path.join(pr.dir_riwayat, terakhir), ignore_errors=True)
            if len(titik) >= 2:
                lapor_titik(pr, titik[-2][0])
            else:
                lapor_pulih(pr, "batalkan inject pertama")
        elif p == "2":
            if not titik:
                print("Belum ada riwayat inject.")
                continue
            for i, (n_, m) in enumerate(titik, 1):
                ak = m.get("aktif")
                print(f"  {i}. {m.get('waktu')}  | {len(m.get('file', []))} file, {m.get('ukuran_mb', 0)} MB | bagian: "
                      + ("semua" if ak is None else ", ".join(ak[:4]) + (" ..." if len(ak) > 4 else "")))
            v = tanya("Nomor titik", str(len(titik)))
            if v.isdigit() and 1 <= int(v) <= len(titik):
                n = pulihkan_titik(pr, titik[int(v) - 1][0])
                print(f"Game kini seperti sesudah inject {titik[int(v) - 1][1].get('waktu')} ({n} file).")
                lapor_titik(pr, titik[int(v) - 1][0])
        elif p == "3":
            data = muat_entries(pr)
            if not data:
                continue
            bag = daftar_bagian(pr, data)
            aktif = baca_status_inject(pr).get("aktif")
            _tampil_bagian(bag, aktif)
            pil = _urai_pilihan(tanya("Bagian yang dilepas"), bag)
            if pil:
                kini = [b[0] for b in bag] if aktif is None else list(aktif)
                aksi_inject(pr, [x for x in kini if x not in pil])
        elif p == "4":
            ubah = file_berubah(pr)
            dibuat = pr.daftar_dibuat()
            daftar = [(r, s_, d) for s_, d, r in ubah] + [(os.path.relpath(x, pr.folder), None, x) for x in dibuat if os.path.exists(x)]
            if not daftar:
                print("Tidak ada file game yang berbeda dari asli.")
                continue
            for i, (r, s_, _) in enumerate(daftar, 1):
                print(f"  {i:>3}. {r}" + ("  (file buatan program, akan dihapus)" if s_ is None else ""))
            for k in [int(x) for x in re.findall(r"\d+", tanya("Nomor file (boleh beberapa: 1,4)"))]:
                if 1 <= k <= len(daftar):
                    r, s_, d = daftar[k - 1]
                    if s_ is None:
                        os.remove(d)
                    else:
                        shutil.copy2(s_, d)
                    print(f"  {r} dikembalikan.")
            sisa = len(file_berubah(pr)) + sum(1 for x in pr.daftar_dibuat() if os.path.isfile(x))
            print("✓ Semua file game kini sama dengan asli: langkah 'Masukkan ke game' kembali ke Belum." if not sisa else
                  f"Masih ada {sisa} file yang berbeda dari asli, jadi game tetap dihitung sudah dimasukkan (sebagian).")
        elif p == "5":
            if tanya("Kembalikan SEMUA file game ke asli? (y/n)", "n").lower().startswith("y"):
                aksi_pulihkan(pr)


