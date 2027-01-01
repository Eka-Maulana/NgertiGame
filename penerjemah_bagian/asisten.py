# Bagian dari penerjemah.py (asisten). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# ASISTEN PERBAIKAN (semua engine): pelacak per tahap, sidik jari masalah, analisis otomatis tanpa AI,
# resep aman (hanya cara baca, tidak mengubah file game), saran aksi (Pencari Kunci, cari kalimat terlewat, persingkat
# dialog yang tidak muat di kotak) dan pustaka resep di HP. Unity punya resepnya di sini; engine lain dinilai dari hasil
# Ambil teks + catatan proses, lalu diperbaiki lewat profil skrip dan uji salinan di asisten_engine.py.
# ==========================================================
import contextlib

ENGINE_SUSAH = {"UNITY"}               # engine dengan resep baca otomatis (lainnya: analisis + saran aksi)
TAHAP_ENGINE = {"UNITY": [("cari", "Cari berkas"), ("kunci", "Buka kunci"), ("bungkus", "Buka bungkus"),
                          ("isi", "Baca isi"), ("teks", "Ambil teks"), ("masuk", "Masukkan teks"),
                          ("kotak", "Kotak dialog"), ("kemas", "Bungkus ulang")]}
TAHAP_UMUM = [("cari", "Cari berkas"), ("kunci", "Buka arsip/kunci"), ("isi", "Baca skrip/data"), ("teks", "Ambil teks"),
              ("masuk", "Masukkan teks"), ("kotak", "Kotak dialog"), ("kemas", "Tulis ke game")]


def tahap_engine(engine):
    return TAHAP_ENGINE.get(engine, TAHAP_UMUM)
ASISTEN_AKHIR = [None]            # kartu terakhir proses ini (dipakai notifikasi akhir proses)
_KARTU_MAKS = 30


def asisten_aktif(pr):
    return bool(getattr(pr, "engine", "")) and set_asli("asisten_mode", "otomatis") != "mati"


def dir_asisten(pr):
    return os.path.join(pr.kerja, "asisten")


def file_resep_game(pr):
    return os.path.join(dir_asisten(pr), "resep.json")


def file_pustaka_asisten():
    return os.path.join(KERJA, "asisten_pustaka.json")


def file_kartu_asisten():
    return os.path.join(KERJA, "asisten_kartu.json")


def _json_aman(path, bawaan):
    try:
        d = baca_json(path) if os.path.exists(path) else None
    except Exception:
        d = None
    return d if isinstance(d, type(bawaan)) else bawaan


@contextlib.contextmanager
def timpa_set(d):
    """Pengaturan ditimpa sementara selama blok berjalan; nilai pilihan pengguna dikembalikan sesudahnya dan tidak
    pernah tersimpan permanen (lihat simpan_pengaturan)."""
    baru = [k for k in (d or {}) if k not in _TIMPA_SET]
    for k in baru:
        _TIMPA_SET[k] = SET[k] if k in SET else _TANPA_NILAI
    SET.update(d or {})
    try:
        yield
    finally:
        for k in baru:
            v = _TIMPA_SET.pop(k, _TANPA_NILAI)
            if v is _TANPA_NILAI:
                SET.pop(k, None)
            else:
                SET[k] = v


# ---------------------------------------------------------------- resep aman Unity
# Setiap resep hanya mengubah cara MEMBACA (pengaturan sementara), jadi aman dicoba otomatis: file game tidak
# diubah dan kuota AI tidak dipakai. Resep yang berhasil disimpan per game dan dipakai juga saat Inject agar
# teks yang dimasukkan sama persis dengan yang diambil.
RESEP_UNITY = {
    "per_bagian": ("Baca bundle besar per bagian",
                   "Bundle besar dibuka satu file aset demi satu file aset, gambar & suara tidak dibuka (hemat memori).",
                   {"unity_paksa_per_bagian": True, "unity_baca_per_bagian": True, "unity_cek_memori": True}),
    "buka_semua": ("Buka juga bundle yang tampak tanpa teks",
                   "Bundle yang dari kepalanya tampak hanya berisi gambar/suara tetap dibuka dan diperiksa.",
                   {"unity_lewati_bundle_tanpa_teks": False}),
    "field_lain": ("Ambil kalimat di field yang belum dikenal",
                   "Field MonoBehaviour yang isinya jelas kalimat ikut diambil (seperti allow_field).", {}),
    "pindai_biner": ("Pindai MonoBehaviour tanpa struktur",
                     "Isi MonoBehaviour yang strukturnya dihapus saat build dipindai langsung untuk mencari kalimat.",
                     {"unity_pindai_biner": True}),
    "xor": ("Deteksi enkripsi XOR", "File yang kepalanya teracak dicoba dibuka dengan kunci XOR ringan.",
            {"unity_deteksi_xor": True}),
    "streaming": ("Baca file teks di StreamingAssets", "File .json/.csv/.txt/.xml di StreamingAssets ikut dibaca.",
                  {"unity_streaming_assets": True}),
    "ui_toolkit": ("Baca teks UI Toolkit", "Teks di file .uxml/.uss ikut dibaca.", {"unity_ui_toolkit": True}),
    "teks_kode": ("Ambil kalimat dari kode program", "Kalimat di kode game (IL2CPP global-metadata) ikut dibaca.",
                  {"unity_teks_kode": True}),
}


# Saran aksi (semua engine): bukan pengaturan baca, tetapi proses yang dijalankan saat tombolnya diketuk.
RESEP_AKSI = {
    "pencari_kunci": ("Jalankan Pencari Kunci", "Mencari kunci enkripsi game ini dan mengujinya pada datanya "
                      "(hanya membaca, file game tidak diubah)."),
    "cari_rgss": ("Cari kalimat yang belum terambil", "Memindai script & data RPG Maker XP/VX/Ace untuk kalimat "
                  "yang terlewat (sama dengan menu 14)."),
    "persingkat": ("Persingkat dialog yang tidak muat", "AI menerjemahkan ulang dialog yang keluar dari kotak dengan "
                   "versi lebih ringkas (memakai kuota AI), lalu dimasukkan lagi ke game."),
}


def resep_info(kode):
    r = RESEP_UNITY.get(kode) or RESEP_AKSI.get(kode) or RESEP_ENGINE.get(kode)
    return {"kode": kode, "judul": r[0] if r else kode, "ket": r[1] if r else "", "aksi": kode in RESEP_AKSI}


def resep_game(pr):
    d = _json_aman(file_resep_game(pr), {})
    return [r for r in d.get("resep") or [] if isinstance(r, dict) and isinstance(r.get("set"), dict)]


def resep_set_game(pr):
    out = {}
    for r in resep_game(pr):
        out = gabung_set_asisten(out, r["set"])
    return out


def _gabung_set(a, b):
    return gabung_set_asisten(a, b)


def simpan_resep_game(pr, kode, set_r, sumber="otomatis"):
    daf = [r for r in resep_game(pr) if r.get("kode") != kode]
    if kode == "field_lain" or kode in RESEP_ENGINE:
        lama = next((r for r in resep_game(pr) if r.get("kode") == kode), None)
        if lama:
            set_r = _gabung_set(lama["set"], set_r)
    daf.append({"kode": kode, "judul": resep_info(kode)["judul"], "set": set_r, "sumber": sumber, "t": int(time.time())})
    os.makedirs(dir_asisten(pr), exist_ok=True)
    simpan_json(file_resep_game(pr), {"resep": daf})


def hapus_resep_game(pr):
    try:
        os.remove(file_resep_game(pr))
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- analisis otomatis (tanpa AI)
_RE_CJK_ASISTEN = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def kalimat_asisten(t):
    """Teks yang tampak kalimat tampilan (bukan id/kode). Kalimat Jepang/Mandarin/Korea tidak berspasi, jadi
    dihitung dari jumlah hurufnya, bukan jumlah kata."""
    s = (t or "").strip()
    if not s or nilai_bukan_teks(s):
        return False
    if len(_RE_CJK_ASISTEN.findall(s)) >= 4:
        return True
    return mirip_kalimat(s)


def nilai_teks_unity(entries):
    n = len(entries or ())
    kode = sum(1 for e in entries or () if str(e.get("file", "")).endswith(("::lit", "::us")))
    kal = sum(1 for e in entries or () if not str(e.get("file", "")).endswith(("::lit", "::us"))
              and kalimat_asisten(e.get("original")))
    return {"n": n, "kode": kode, "kalimat": kal, "skor": kal * 3 + (n - kode) + kode * 0.2}


def entropi(b):
    if not b:
        return 0.0
    c = Counter(b)
    n = float(len(b))
    return -sum(v / n * math.log2(v / n) for v in c.values())


def periksa_kepala_berkas(path):
    """Ciri singkat sebuah file data: jenis kepala dan seberapa acak isinya."""
    try:
        with open(path, "rb") as fh:
            h = fh.read(65536)
    except OSError:
        return {"kepala": "tidak terbaca", "acak": 0.0}
    if h.startswith(b"UnityFS"):
        k = "UnityFS"
    elif h.startswith((b"UnityWeb", b"UnityRaw", b"UnityArchive")):
        k = h[:8].decode("ascii", "replace")
    elif len(h) > 48 and _mirip_serialized(h, os.path.getsize(path)):
        k = "SerializedFile"
    else:
        k = "tidak dikenal"
    return {"kepala": k, "acak": round(entropi(h[64:]), 2)}


def _ukuran_data_game(root, batas=20000):
    tot, n = 0, 0
    for dp, _, fs in os.walk(root):
        for f in fs:
            n += 1
            if n > batas:
                return tot
            try:
                tot += os.path.getsize(os.path.join(dp, f))
            except OSError:
                pass
    return tot


def _kategori_galat(alasan):
    a = alasan.lower()
    if "memori" in a or "terlalu besar" in a:
        return "memori"
    if "webgl" in a or "brotli" in a:
        return "webgl"
    if "unitypy" in a:
        return "tak_terbaca"
    return "lain"


def analisis_unity(pr, jj, entries, galat=None):
    """-> {"tahap": {kode: (status, ket)}, "temuan": [...], "saran": [kode...], "set": {kode: set}, "masalah": bool,
    "jenis": str, "mutu": {...}}. Semua dari hitungan yang sudah dikumpulkan saat Ambil teks (tanpa membuka ulang)."""
    jj = jj or {}
    mutu = nilai_teks_unity(entries)
    gagal = Counter(jj.get("gagal") or {})
    kat = Counter()
    for a, n in gagal.items():
        kat[_kategori_galat(a)] += n
    temuan, saran, set_r = [], [], {}
    t = {}
    berkas = jj.get("berkas", 0)
    rinci = [f"{rel}: {sebab}" for rel, sebab, _ in (jj.get("gagal_berkas") or [])[:15]] + [f"{a} ({n} kali)" for a, n in gagal.most_common(10)]
    tanpa_teks = jj.get("tanpa_teks") or []
    t["cari"] = ("ok", f"{berkas} file data" + (f", {len(tanpa_teks)} dilewati (tampak hanya gambar/suara)" if tanpa_teks else "")) \
        if berkas else ("gagal", "file data Unity tidak ditemukan")
    acak = []
    for rel, sebab, _ in (jj.get("gagal_berkas") or [])[:6]:
        if sebab not in ("memori",):
            info = periksa_kepala_berkas(os.path.join(pr.root, rel))
            if info["kepala"] == "tidak dikenal" and info["acak"] >= 7.6:
                acak.append(rel)
    if kat["webgl"]:
        t["kunci"] = ("gagal", f"{kat['webgl']} file WebGL tidak bisa dibuka")
    elif acak:
        t["kunci"] = ("gagal", f"{len(acak)} file tampak terenkripsi")
    else:
        t["kunci"] = ("ok", f"{jj['kunci']} file dibuka kuncinya (XOR)" if jj.get("kunci") else "tidak terenkripsi")
    n_bungkus = kat["memori"] + kat["tak_terbaca"]
    if n_bungkus:
        t["bungkus"] = ("sebagian" if jj.get("dibuka") or jj.get("cache") else "gagal",
                        f"{n_bungkus} file/bagian gagal dibuka" + (f", {jj['per_bagian']} dibaca per bagian" if jj.get("per_bagian") else ""))
    else:
        t["bungkus"] = ("ok", f"{jj.get('dibuka', 0)} dibuka" + (f", {jj['cache']} dari hasil simpanan" if jj.get("cache") else "")
                        + (f", {jj['per_bagian']} per bagian" if jj.get("per_bagian") else ""))
    tt, tto = jj.get("tanpa_tree", 0), jj.get("tanpa_tree_ok", 0)
    t["isi"] = ("ok", f"{jj.get('obj_baca', 0)} objek berstruktur" + (f", {tt} tanpa struktur ({tto} berisi teks)" if tt else "")
                + (f", {jj['ta']} TextAsset" if jj.get("ta") else "")
                + (f" ({len(jj['ta_biner'])} biner)" if jj.get("ta_biner") else ""))
    if mutu["n"] == 0:
        t["teks"] = ("gagal", "tidak ada teks yang terambil")
    elif mutu["kalimat"] < 20 or (mutu["kode"] > 0.6 * mutu["n"]):
        t["teks"] = ("sebagian", f"{mutu['n']} teks, hanya {mutu['kalimat']} yang tampak kalimat")
    else:
        t["teks"] = ("ok", f"{mutu['n']} teks ({mutu['kalimat']} kalimat)")
    t["masuk"] = t["kotak"] = t["kemas"] = ("belum", "")
    jenis = ""
    # temuan & saran (urutan = dugaan terkuat dulu)
    for a, n in gagal.most_common(3):
        temuan.append(f"{a} ({n}x)" if n > 1 else a)
    if kat["memori"]:
        jenis = jenis or "memori"
        if not SET.get("unity_paksa_per_bagian") or not SET.get("unity_baca_per_bagian", True):
            saran.append("per_bagian")
    sedikit = mutu["kalimat"] < 50
    if tanpa_teks and sedikit:
        temuan.append(f"{len(tanpa_teks)} bundle tidak dibuka karena dari kepalanya tampak hanya berisi gambar/suara: "
                      + ", ".join(os.path.basename(x) for x in tanpa_teks[:3]))
        jenis = jenis or "tanpa_teks"
        if SET.get("unity_lewati_bundle_tanpa_teks", True):
            saran.append("buka_semua")
    fl = [(f, v) for f, v in (jj.get("field_lain") or {}).items() if v and v[0] >= 3]
    if fl:
        temuan.append(f"{sum(v[0] for _, v in fl)} kalimat ada di field yang belum dikenal: "
                      + "; ".join(f'{f} ({v[0]}x, mis. "{re.sub(chr(10), " ", str(v[1]))[:40]}")' for f, v in fl[:3]))
        jenis = jenis or "field_lain"
        baru = [f for f, _ in fl[:4] if f not in (SET.get("unity_field_tambahan") or [])]
        if baru:
            saran.append("field_lain")
            set_r["field_lain"] = {"unity_field_tambahan": baru}
    if tt and not SET.get("unity_pindai_biner", True):
        temuan.append(f"{tt} MonoBehaviour tanpa struktur tidak dipindai (pindai biner mati).")
        saran.append("pindai_biner")
    if acak:
        temuan.append(f"{len(acak)} file kepalanya tidak dikenal dan isinya sangat acak (kemungkinan terenkripsi): "
                      + ", ".join(os.path.basename(x) for x in acak[:3])
                      + ". Coba menu Pencari Kunci untuk game ini.")
        jenis = jenis or "terenkripsi"
        if not SET.get("unity_deteksi_xor", True):
            saran.append("xor")
    if sedikit:
        for kode, kunci in (("streaming", "unity_streaming_assets"), ("ui_toolkit", "unity_ui_toolkit"),
                            ("teks_kode", "unity_teks_kode")):
            if not SET.get(kunci, True):
                saran.append(kode)
    tb = sorted(jj.get("ta_biner") or [], key=lambda x: -x[1])
    besar = [x for x in tb if x[1] >= 4096]
    if besar and sedikit:
        temuan.append(f"{len(tb)} TextAsset berisi data biner yang tidak terbaca sebagai teks, terbesar: "
                      + ", ".join(f"{n} ({fmt_ukuran(z)})" for n, z in besar[:3])
                      + ". Cerita bisa tersimpan di sana dalam format khusus/terkompres (perlu skrip mini, tahap berikutnya).")
        jenis = jenis or "ta_biner"
    if mutu["n"] and mutu["kode"] > 0.6 * mutu["n"]:
        temuan.append(f"Sebagian besar teks ({mutu['kode']} dari {mutu['n']}) berasal dari kode program (menu, pesan akun), "
                      "bukan cerita.")
        jenis = jenis or "kode_dominan"
    if sedikit and not n_bungkus and not tanpa_teks and not fl:
        try:
            ukuran = _ukuran_data_game(pr.root)
        except Exception:
            ukuran = 0
        if ukuran and ukuran < 80 << 20:
            temuan.append(f"File data game ini kecil (±{fmt_ukuran(ukuran)}). Cerita kemungkinan diunduh setelah game "
                          "dibuka: jalankan game sekali (pilih unduh/main offline), lalu salin folder "
                          "Android/data/<paket game>/files ke folder game dan Ambil teks lagi.")
            jenis = jenis or "isi_diunduh"
    if galat is not None:
        tg = getattr(pr, "_tahap", "") or "cari"
        kode_t = [k for k, _ in TAHAP_ENGINE["UNITY"] if k not in ("masuk", "kotak", "kemas")]
        for k in kode_t[kode_t.index(tg) + 1:] if tg in kode_t else ():
            t[k] = ("belum", "")
        t[tg] = ("gagal", f"{galat.__class__.__name__}: {str(galat)[:80]}")
        jenis = f"galat:{galat.__class__.__name__}"
        rinci = rinci_galat(galat) + rinci
        temuan.insert(0, f"Proses berhenti di tahap {dict(tahap_engine('UNITY')).get(tg, tg)}: "
                         f"{galat.__class__.__name__}: {str(galat)[:120]}")
        if isinstance(galat, MemoryError) and "per_bagian" not in saran:
            saran.insert(0, "per_bagian")
    masalah = galat is not None or any(v[0] in ("gagal", "sebagian") for v in t.values())
    if masalah and not jenis:
        jenis = "sedikit" if sedikit else "lain"
    for k in saran:
        set_r.setdefault(k, RESEP_UNITY[k][2])
    return {"tahap": t, "temuan": temuan, "saran": list(dict.fromkeys(saran)), "set": set_r, "masalah": masalah,
            "jenis": jenis, "mutu": mutu, "rinci": rinci}


def lebih_baik(baru, lama):
    """Hasil resep dipakai hanya bila jelas lebih baik: kalimat bertambah berarti, atau galat berkurang tanpa
    kehilangan kalimat."""
    mb, ml = baru["mutu"], lama["mutu"]
    if mb["kalimat"] < ml["kalimat"]:
        return False
    if mb["kalimat"] >= ml["kalimat"] + max(10, ml["kalimat"] // 5):
        return True
    gb = sum(1 for v in baru["tahap"].values() if v[0] in ("gagal", "sebagian"))
    gl = sum(1 for v in lama["tahap"].values() if v[0] in ("gagal", "sebagian"))
    return gb < gl and mb["n"] >= ml["n"]


# ---------------------------------------------------------------- sidik jari & pustaka resep di HP
def sidik_masalah(pr, an):
    info = getattr(pr, "unity_info", None) or {}
    dasar = {"engine": pr.engine, "tahap": next((k for k, v in an["tahap"].items() if v[0] == "gagal"),
                                                next((k for k, v in an["tahap"].items() if v[0] == "sebagian"), "")),
             "jenis": an.get("jenis", "")}
    persis = dict(dasar, backend=info.get("backend", ""))
    f = lambda d: hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:12]
    return f(persis), f(dasar)


def pustaka_asisten():
    return _json_aman(file_pustaka_asisten(), {})


def pustaka_catat(sidik, kode, berhasil, game=""):
    d = pustaka_asisten()
    for s in sidik:
        x = d.setdefault(s, {}).setdefault(kode, {"ok": 0, "gagal": 0})
        x["ok" if berhasil else "gagal"] += 1
        x["t"] = int(time.time())
        if berhasil and game:
            x["contoh"] = game
    try:
        simpan_json(file_pustaka_asisten(), d)
    except OSError:
        pass


def urut_calon(an, sidik):
    """Resep dari pustaka yang pernah berhasil untuk masalah bersidik sama didahulukan; yang selalu gagal
    untuk sidik ini tidak dicoba otomatis lagi."""
    d = pustaka_asisten()
    nilai = Counter()
    jelek = set()
    for s in sidik:
        for kode, x in (d.get(s) or {}).items():
            nilai[kode] += x.get("ok", 0) * 2 - x.get("gagal", 0)
            if x.get("gagal", 0) >= 2 and not x.get("ok"):
                jelek.add(kode)
    calon = [k for k in an["saran"] if k not in jelek]
    return sorted(calon, key=lambda k: (-nilai[k], an["saran"].index(k)))


# ---------------------------------------------------------------- potret folder kerja (hasil resep yang ditolak)
def _potret_kerja(pr, maks=16 << 20):
    out = {}
    try:
        for f in os.listdir(pr.kerja):
            p = os.path.join(pr.kerja, f)
            if os.path.isfile(p) and os.path.getsize(p) <= maks and not f.startswith("proyek.db"):   # indeks editor: disamakan sendiri
                with open(p, "rb") as fh:
                    out[f] = fh.read()
    except OSError:
        pass
    return out


def _pulihkan_kerja(pr, potret):
    try:
        for f in os.listdir(pr.kerja):
            p = os.path.join(pr.kerja, f)
            if os.path.isfile(p) and f not in potret and os.path.getsize(p) <= 16 << 20 and not f.startswith("proyek.db"):
                os.remove(p)
        for f, b in potret.items():
            with open(os.path.join(pr.kerja, f), "wb") as fh:
                fh.write(b)
    except OSError:
        catat_galat_diam()


# ---------------------------------------------------------------- kartu catatan (ikon mengambang)
def _kartu_semua():
    return [k for k in _json_aman(file_kartu_asisten(), []) if isinstance(k, dict)]


def _kartu_simpan(daf):
    try:
        simpan_json(file_kartu_asisten(), daf[:_KARTU_MAKS])
    except OSError:
        pass


def kartu_hapus_game(folder, proses):
    """Masalah yang sudah beres: kartu 'perlu' game & proses ini dibuang (kartu 'diperbaiki' tetap sampai dibaca/dihapus)."""
    daf = _kartu_semua()
    sisa = [k for k in daf if not (k.get("folder") == folder and k.get("proses") == proses and k.get("status") == "perlu")]
    if len(sisa) != len(daf):
        _kartu_simpan(sisa)


def rinci_galat(ex):
    """Letak galat di program (paling banyak 3 langkah terakhir), untuk rincian kartu asisten."""
    import traceback
    out = [f"{ex.__class__.__name__}: {str(ex)[:300]}"]
    for t in traceback.extract_tb(ex.__traceback__)[-3:]:
        out.append(f"di {os.path.basename(t.filename)} baris {t.lineno} ({t.name})")
    return out


def buat_kartu(pr, proses, an, status, judul, ringkas, dipakai=(), dicoba=()):
    tahap = [{"kode": k, "nama": nm, "status": an["tahap"].get(k, ("belum", ""))[0],
              "ket": an["tahap"].get(k, ("belum", ""))[1]} for k, nm in tahap_engine(pr.engine)]
    saran = []
    for k in an["saran"]:
        if k in dipakai or k in dicoba:
            continue
        s = resep_info(k)
        s["set"] = an["set"].get(k) or {}
        saran.append(s)
    temuan = list(an["temuan"])
    for k in dicoba:
        temuan.append(f"Sudah dicoba otomatis: {resep_info(k)['judul']} (tidak memperbaiki, hasil lama dipakai).")
    kartu = {"id": f"{int(time.time() * 1000):x}", "folder": pr.folder, "game": pr.nama, "engine": pr.engine,
             "proses": proses, "waktu": int(time.time()), "status": status, "judul": judul, "ringkas": ringkas,
             "tahap": tahap, "temuan": temuan, "saran": saran,
             "rinci": [str(x)[:400] for x in dict.fromkeys(an.get("rinci") or ()) if x][:30],   # catatan mentah untuk panel
             "resep_aktif": [{"kode": r.get("kode"), "judul": r.get("judul")} for r in resep_game(pr)],
             "dibaca": False, "sidik": list(sidik_masalah(pr, an)) if an["masalah"] else [],
             "lanjut": {"jenis": "pilihan", "arg": [pr.folder, "1" if proses == "ekstrak" else "3"],
                        "judul": "Ambil teks" if proses == "ekstrak" else "Masukkan ke game"}}
    daf = [k for k in _kartu_semua() if not (k.get("folder") == pr.folder and k.get("proses") == proses)]
    _kartu_simpan([kartu] + daf)
    ASISTEN_AKHIR[0] = {"t": time.time(), "status": status, "judul": judul, "ringkas": ringkas}
    try:
        os.makedirs(dir_asisten(pr), exist_ok=True)
        simpan_json(os.path.join(dir_asisten(pr), f"jejak_{proses}.json"), dict(kartu, mutu=an.get("mutu")))
    except OSError:
        pass
    return kartu


def asisten_hitung():
    daf = _kartu_semua()
    return {"perlu": sum(1 for k in daf if not k.get("dibaca") and k.get("status") == "perlu"),
            "diperbaiki": sum(1 for k in daf if not k.get("dibaca") and k.get("status") == "diperbaiki")}


def asisten_kartu_daftar():
    return _kartu_semua()


def asisten_tandai_baca(ids):
    ids = set(ids or ())
    daf = _kartu_semua()
    for k in daf:
        if k.get("id") in ids:
            k["dibaca"] = True
    _kartu_simpan(daf)


def asisten_hapus_kartu(kid):
    _kartu_simpan([k for k in _kartu_semua() if k.get("id") != kid])


ASISTEN_JALAN = [False]


def simpan_dulu(pr, entries):
    """Teks yang sudah terambil disimpan sebelum resep diuji: Hentikan, aplikasi tertutup, atau uji yang macet tidak membuang
    hasil Ambil teks. Penyimpannya dipasang _aksi_ekstrak (pr._simpan_dulu)."""
    fn = pr.__dict__.get("_simpan_dulu")
    if fn and entries:
        try:
            fn(entries)
        except KeyboardInterrupt:
            raise
        except Exception:
            catat_galat_diam()


# ---------------------------------------------------------------- pembungkus Ambil teks / Inject
def asisten_jalankan_ekstrak(pr, fungsi):
    """Ambil teks engine sulit lewat Asisten: resep game dipakai, hasil dinilai per tahap, resep aman dicoba
    otomatis bila ada masalah (mode otomatis), lalu kartu catatan dibuat untuk ikon mengambang."""
    if not asisten_aktif(pr):
        return ekstrak_lengkap(pr, fungsi) if pr.engine not in ENGINE_SUSAH else fungsi(pr)
    ASISTEN_AKHIR[0] = None
    if pr.engine not in ENGINE_SUSAH:
        return _asisten_ekstrak_umum(pr, fungsi)
    dasar = resep_set_game(pr)
    if dasar:
        print("  [Asisten] Resep game ini dipakai: " + ", ".join(r.get("judul", "") for r in resep_game(pr)))
    pr._tahap, pr._jejak_unity = "cari", {}
    try:
        with timpa_set(dasar):
            entries = fungsi(pr)
    except KeyboardInterrupt:
        raise
    except Exception as ex:
        an = analisis_unity(pr, getattr(pr, "_jejak_unity", {}), [], galat=ex)
        buat_kartu(pr, "ekstrak", an, "perlu", "Ambil teks berhenti di tahap "
                   + dict(tahap_engine(pr.engine)).get(pr._tahap, pr._tahap),
                   "Asisten mencatat letak masalahnya. Coba saran di bawah, lalu Lanjut dari tahap ini.")
        raise
    an = analisis_unity(pr, getattr(pr, "_jejak_unity", {}), entries)
    coba_paksa = list(getattr(pr, "_asisten_coba", None) or [])
    pr._asisten_coba = None
    dipakai, dicoba = [], []
    if an["masalah"] or coba_paksa:
        simpan_dulu(pr, entries)
        sidik = sidik_masalah(pr, an)
        calon = []
        for kode, set_k in coba_paksa:
            calon.append((kode, set_k or an["set"].get(kode) or RESEP_UNITY.get(kode, ("", "", {}))[2]))
        if set_asli("asisten_mode", "otomatis") == "otomatis" and an["masalah"]:
            aktif = {r.get("kode") for r in resep_game(pr) if r.get("kode") != "field_lain"}
            maks = max(0, int(set_asli("asisten_maks_coba", 2) or 0))
            calon += [(k, an["set"][k]) for k in urut_calon(an, sidik) if k not in aktif][:maks]
        sudah = set()
        for kode, set_k in calon:
            if kode in sudah or not set_k:
                continue
            sudah.add(kode)
            ASISTEN_JALAN[0] = True
            print(f"  [Asisten] Mencoba resep aman: {resep_info(kode)['judul']} (file game tidak diubah)...")
            potret = _potret_kerja(pr)
            jj_lama = pr._jejak_unity
            try:
                with timpa_set(_gabung_set(dict(dasar, unity_cache_baca=False), set_k)):
                    e2 = fungsi(pr)
                an2 = analisis_unity(pr, getattr(pr, "_jejak_unity", {}), e2)
            except KeyboardInterrupt:
                ASISTEN_JALAN[0] = False
                _pulihkan_kerja(pr, potret)
                raise
            except Exception as ex:
                catat_galat_diam()
                print(f"  [Asisten] Resep gagal dijalankan ({ex.__class__.__name__}).")
                e2 = an2 = None
            finally:
                ASISTEN_JALAN[0] = False
            if e2 is not None and lebih_baik(an2, an):
                print(f"  [Asisten] Berhasil: {an['mutu']['kalimat']} -> {an2['mutu']['kalimat']} kalimat. "
                      "Resep disimpan untuk game ini (dipakai juga saat Inject).")
                pustaka_catat(sidik, kode, True, pr.nama)
                simpan_resep_game(pr, kode, set_k)
                dasar = resep_set_game(pr)
                entries, an = e2, an2
                dipakai.append(kode)
                if not an["masalah"]:
                    break
            else:
                print(f"  [Asisten] {resep_info(kode)['judul']}: tidak memperbaiki, hasil sebelumnya dipakai.")
                pustaka_catat(sidik, kode, False)
                _pulihkan_kerja(pr, potret)
                pr._jejak_unity = jj_lama
                dicoba.append(kode)
    if not an["masalah"] and not dipakai and not dicoba:
        kartu_hapus_game(pr.folder, "ekstrak")       # masalah lama sudah beres: kartunya tidak perlu lagi
        return entries
    if dipakai and not an["masalah"]:
        status, judul = "diperbaiki", "Asisten memperbaiki Ambil teks"
        ringkas = ("Dipakai: " + ", ".join(resep_info(k)["judul"] for k in dipakai)
                   + f". Sekarang {an['mutu']['kalimat']} kalimat terambil.")
    elif an["masalah"]:
        tg = next((v for k, v in an["tahap"].items() if v[0] == "gagal"), None)
        status = "perlu"
        judul = "Ambil teks: " + ("ada tahap yang gagal" if tg else "teks cerita mungkin belum terambil semua")
        ringkas = (("Sebagian sudah diperbaiki (" + ", ".join(resep_info(k)["judul"] for k in dipakai) + "). ") if dipakai else "") \
            + (f"Terambil {an['mutu']['n']} teks, {an['mutu']['kalimat']} di antaranya kalimat. "
               + ("Lihat temuan dan coba saran di bawah." if an["saran"] else "Lihat temuan di bawah."))
    else:
        status, judul = "info", "Resep dicoba, hasil tetap sama"
        ringkas = "Resep yang dicoba tidak mengubah hasil; cara sebelumnya tetap dipakai."
    buat_kartu(pr, "ekstrak", an, status, judul, ringkas, dipakai, dicoba)
    return entries


_KATA_INJECT_SERIUS = (("memori", "bungkus"), ("tidak bisa dibuka", "bungkus"), ("webgl", "kunci"),
                       ("gagal disimpan", "kemas"), ("diverifikasi", "kemas"), ("tidak ditemukan di file aset", "masuk"),
                       ("file aset tidak ada lagi", "cari"))


def asisten_jalankan_inject(pr, entries, lap, fungsi):
    """Inject lewat Asisten (semua engine): galat dicatat per tahap, teks yang gagal masuk dikelompokkan, dan kotak
    dialog diperiksa (dialog yang tidak muat -> saran Persingkat)."""
    dasar = resep_set_game(pr)               # resep yang dipakai saat Ambil teks harus sama saat Inject
    if not asisten_aktif(pr):
        with timpa_set(dasar if pr.engine not in ENGINE_SUSAH else {}):
            return inject_lengkap(pr, entries, lap, fungsi)
    ASISTEN_AKHIR[0] = None
    KOTAK_AKHIR[0] = None
    pr._tahap = "cari" if pr.engine in ENGINE_SUSAH else None
    n_lewat_awal = len(lap.dilewati)
    daf_t = tahap_engine(pr.engine)
    kode_t = [k for k, _ in daf_t]
    try:
        with timpa_set(dasar):
            n = inject_lengkap(pr, entries, lap, fungsi)
    except KeyboardInterrupt:
        raise
    except Exception as ex:
        tg = getattr(pr, "_tahap", None) or _tebak_tahap_inject(ex)
        t = {k: ("ok", "") for k in kode_t[:kode_t.index(tg)]} if tg in kode_t else {}
        t[tg] = ("gagal", f"{ex.__class__.__name__}: {str(ex)[:80]}")
        an = {"tahap": t, "temuan": [f"Inject berhenti di tahap {dict(daf_t).get(tg, tg)}: "
                                     f"{ex.__class__.__name__}: {str(ex)[:120]}",
                                     "File game sudah dicadangkan; menu Pulihkan mengembalikannya ke asli."],
              "saran": [], "set": {}, "masalah": True, "jenis": f"galat:{ex.__class__.__name__}", "mutu": {}, "rinci": rinci_galat(ex)}
        buat_kartu(pr, "inject", an, "perlu", "Masukkan ke game berhenti", "Asisten mencatat letak masalahnya.")
        raise
    serius, contoh = Counter(), {}
    n_kode, rinci = 0, []
    for berkas, letak, alasan in lap.dilewati[n_lewat_awal:]:
        a = str(alasan).lower()
        if len(rinci) < 30 and (a.startswith("kode/tag game berbeda") or any(k in a for k, _ in _KATA_INJECT_SERIUS)):
            rinci.append(f"{berkas} ({str(letak)[:80]}): {alasan}")
        if a.startswith("kode/tag game berbeda"):
            n_kode += 1
            continue
        for kata, tahap in _KATA_INJECT_SERIUS:
            if kata in a:
                tahap = tahap if tahap in kode_t else ("isi" if tahap == "bungkus" else tahap)
                serius[tahap] += 1
                contoh.setdefault(tahap, str(alasan))
                break
    kt = KOTAK_AKHIR[0] or {}
    meluber, dipecah = int(kt.get("meluber") or 0), int(kt.get("dipecah") or 0)
    batas_kode = max(5, int(lap.dipakai * 0.02)) if getattr(lap, "dipakai", 0) else 5
    if not serius and not meluber and n_kode < batas_kode:
        kartu_hapus_game(pr.folder, "inject")
        return n
    t = {k: ("ok", "") for k in kode_t}
    if dipecah:
        t["kotak"] = ("ok", f"{dipecah} dialog panjang dipindah ke halaman/kotak berikutnya")
    for tahap, jml in serius.items():
        t[tahap] = ("sebagian" if n else "gagal", f"{jml} teks tidak masuk")
    temuan = [f"{contoh[k]} ({serius[k]} teks)" for k, _ in serius.most_common()]
    saran = []
    if n_kode >= batas_kode:
        if t.get("masuk", ("ok",))[0] == "ok":
            t["masuk"] = ("sebagian", f"{n_kode} teks dilewati (kode game berbeda)")
        temuan.append(f"{n_kode} terjemahan dilewati karena kode/tag game di dalamnya berbeda dari teks asli (teks asli "
                      "dipakai, game aman). Samakan kodenya di Cek mutu › Kode game berbeda, lalu Inject lagi.")
    if meluber:
        t["kotak"] = ("sebagian", f"{meluber} dialog tidak muat di kotak")
        contoh_k = "; ".join(f"\"{str(c.get('asli', ''))[:30]}\" ({c.get('n')} {c.get('satuan')}, muat ±{c.get('maks')})"
                             for c in (kt.get("contoh") or [])[:2])
        temuan.append(f"{meluber} dialog lebih panjang dari kotak dialog game dan engine ini tidak bisa memindahkan "
                      "kelebihannya ke halaman berikutnya: baris bawah bisa keluar kotak."
                      + (f" Contoh: {contoh_k}." if contoh_k else "")
                      + " Persingkat otomatis (tombol di bawah / QC terjemahan) atau di Cek mutu › Tidak muat di kotak.")
        saran.append("persingkat")
    if serius.get("masuk") or serius.get("cari"):
        temuan.append("Isi game berubah sejak Ambil teks: jalankan Ambil teks lagi (terjemahan lama dipertahankan), lalu Inject.")
    if serius.get("bungkus") or serius.get("isi"):
        temuan.append("Tutup aplikasi lain lalu Inject lagi; bundle besar diinject per bagian bila memori kurang.")
    utama = serius.most_common(1)[0][0] if serius else ("kotak" if meluber else "kode")
    an = {"tahap": t, "temuan": temuan, "saran": saran, "set": {}, "masalah": True, "jenis": "inject:" + utama,
          "mutu": {}, "rinci": rinci}
    if serius:
        judul = f"Masukkan ke game: {sum(serius.values())} teks tidak masuk"
    elif meluber:
        judul = f"Masukkan ke game: {meluber} dialog tidak muat di kotak"
    else:
        judul = f"Masukkan ke game: {n_kode} teks dilewati"
    kartu = buat_kartu(pr, "inject", an, "perlu", judul,
                       "Teks lain sudah masuk. Teks yang gagal tetap memakai teks asli (game aman)." if serius or n_kode
                       else "Semua teks sudah masuk; sebagian dialog terlalu panjang untuk kotaknya.")
    if serius.get("masuk") or serius.get("cari"):
        daf = _kartu_semua()
        for k in daf:
            if k.get("id") == kartu["id"]:
                k["lanjut"] = {"jenis": "pilihan", "arg": [pr.folder, "1"], "judul": "Ambil teks"}
        _kartu_simpan(daf)
    return n


def _tebak_tahap_inject(ex):
    m = str(ex).lower()
    if isinstance(ex, (FileNotFoundError, NotADirectoryError)):
        return "cari"
    if re.search(r"kunci|key|decrypt|encrypt|xor", m):
        return "kunci"
    if isinstance(ex, (PermissionError, OSError)) and not isinstance(ex, FileNotFoundError):
        return "kemas"
    return "masuk"


# ---------------------------------------------------------------- Ambil teks engine lain (tanpa resep baca)
class _Rekam:
    """sys.stdout sementara: semua tulisan diteruskan, sebagian disimpan untuk dianalisis (catatan proses)."""
    def __init__(self, asli, maks=4000):
        self.asli, self.buf, self.maks = asli, [], maks

    def write(self, t):
        if len(self.buf) < self.maks:
            self.buf.append(t)
        return self.asli.write(t)

    def flush(self):
        return self.asli.flush()

    def __getattr__(self, k):
        return getattr(self.asli, k)


@contextlib.contextmanager
def rekam_keluaran():
    asli = sys.stdout
    r = _Rekam(asli)
    sys.stdout = r
    try:
        yield r
    finally:
        if sys.stdout is r:
            sys.stdout = asli


_POLA_CATATAN = (
    ("kunci", re.compile(r"terenkripsi|enkripsi|encrypt|dienkripsi|kunci (?:salah|tidak|belum)|tanpa kunci|"
                         r"butuh kunci|perlu kunci|password|sandi|protected|terlindungi|teracak", re.I)),
    ("memori", re.compile(r"memori (?:hp )?(?:tidak|kurang|habis)|MemoryError|out of memory", re.I)),
    ("cari", re.compile(r"(?:file|folder|berkas|arsip)[^\n]{0,40}tidak (?:ditemukan|ada)|tidak ada (?:file|berkas|arsip)|"
                        r"not found", re.I)),
    ("isi", re.compile(r"\[SKIP\]|\[Lewati\]|gagal (?:dibaca|dibuka|membaca|membuka|diurai)|tidak bisa (?:dibaca|dibuka)|"
                       r"\brusak\b|corrupt|belum didukung|unsupported", re.I)),
)


def baca_catatan(teks):
    """Catatan proses -> {jenis: [baris contoh]} (paling banyak 5 contoh per jenis, hitungan di kunci '#jenis')."""
    out = {}
    for b in teks.splitlines():
        b = b.strip()
        if not b or b.startswith("=="):
            continue
        biasa = bool(re.match(r"\[(?:Info|OK|Pengaman|Asisten)\]", b, re.I)) or "agar " in b.lower()
        for jenis, pola in _POLA_CATATAN:
            if jenis in ("isi", "cari") and biasa:
                continue
            if pola.search(b):
                out["#" + jenis] = out.get("#" + jenis, 0) + 1
                daf = out.setdefault(jenis, [])
                if len(daf) < 5:
                    daf.append(b[:160])
                break
    return out


def nilai_teks_umum(entries):
    es = entries or ()
    dlg = sum(1 for e in es if e.get("kind") in ("dialog", "pilihan"))
    kal = sum(1 for e in es if kalimat_asisten(e.get("original")))
    return {"n": len(es), "dialog": dlg, "kalimat": kal, "kode": 0, "skor": kal * 3 + len(es)}


def _tebak_tahap(ex):
    m = str(ex).lower()
    if isinstance(ex, (FileNotFoundError, NotADirectoryError)):
        return "cari"
    if re.search(r"kunci|key|decrypt|encrypt|password|sandi|xor", m):
        return "kunci"
    if isinstance(ex, (MemoryError, UnicodeDecodeError, EOFError)) or type(ex).__module__ in ("zlib", "struct", "lzma"):
        return "isi"
    if isinstance(ex, (ValueError, IndexError, KeyError)):
        return "isi"
    return "teks"


def analisis_umum(pr, entries, catatan, galat=None):
    """Penilaian Ambil teks untuk engine selain Unity, dari hasilnya dan catatan proses. -> bentuk sama dengan
    analisis_unity."""
    mutu = nilai_teks_umum(entries)
    t, temuan, saran = {}, [], []
    nk, ni, nc, nm = (catatan.get("#kunci", 0), catatan.get("#isi", 0), catatan.get("#cari", 0), catatan.get("#memori", 0))
    sedikit = mutu["kalimat"] < 20
    t["cari"] = ("gagal", "file teks game tidak ditemukan") if nc and not mutu["n"] else ("ok", "")
    t["kunci"] = ("gagal" if not mutu["n"] else "sebagian", f"{nk} pesan tentang enkripsi/kunci") if nk else ("ok", "")
    if nm or ni:
        t["isi"] = ("gagal" if not mutu["n"] else "sebagian",
                    ", ".join(x for x in (f"{ni} file dilewati/gagal dibaca" if ni else "",
                                          f"{nm} kali memori kurang" if nm else "") if x))
    else:
        t["isi"] = ("ok", "")
    if not mutu["n"]:
        t["teks"] = ("gagal", "tidak ada teks yang terambil")
    elif sedikit and mutu["n"] < 50:
        t["teks"] = ("sebagian", f"hanya {mutu['n']} teks ({mutu['kalimat']} kalimat)")
    else:
        t["teks"] = ("ok", f"{mutu['n']} teks ({mutu['kalimat']} kalimat, {mutu['dialog']} dialog/pilihan)")
    t["masuk"] = t["kotak"] = t["kemas"] = ("belum", "")
    jenis = ""
    for k in ("kunci", "memori", "cari", "isi"):
        for b in (catatan.get(k) or [])[:2]:
            temuan.append(b)
    rinci = [b for k in ("kunci", "memori", "cari", "isi") for b in catatan.get(k) or ()]
    if nk:
        jenis = "terenkripsi"
        temuan.append("Ada arsip/skrip yang terenkripsi. Pencari Kunci bisa mencari kuncinya dari file game "
                      "(hanya membaca).")
        saran.append("pencari_kunci")
    if nm:
        jenis = jenis or "memori"
        temuan.append("Memori HP kurang saat membuka file besar: tutup aplikasi lain lalu Ambil teks lagi.")
    if not mutu["n"]:
        jenis = jenis or "kosong"
        temuan.append("Tidak ada teks yang terambil. Kemungkinan: arsip terenkripsi, format/versi engine ini belum "
                      "dikenali, atau ceritanya disimpan di gambar. Lihat isi game di Penjelajah berkas; bila buntu, "
                      "ketuk Laporkan kendala.")
        if "pencari_kunci" not in saran:
            saran.append("pencari_kunci")
    if pr.engine == "RGSS" and mutu["kalimat"] < 50:
        saran.append("cari_rgss")
        jenis = jenis or "sedikit"
    if galat is not None:
        tg = _tebak_tahap(galat)
        kode_t = [k for k, _ in TAHAP_UMUM[:4]]
        for k in kode_t[kode_t.index(tg) + 1:]:
            t[k] = ("belum", "")
        t[tg] = ("gagal", f"{galat.__class__.__name__}: {str(galat)[:80]}")
        jenis = f"galat:{galat.__class__.__name__}"
        rinci = rinci_galat(galat) + rinci
        temuan.insert(0, f"Proses berhenti di tahap {dict(TAHAP_UMUM).get(tg, tg)}: "
                         f"{galat.__class__.__name__}: {str(galat)[:120]}")
        if tg == "kunci" and "pencari_kunci" not in saran:
            saran.append("pencari_kunci")
    masalah = galat is not None or any(v[0] in ("gagal", "sebagian") for v in t.values())
    if masalah and not jenis:
        jenis = "lain"
    return {"tahap": t, "temuan": temuan, "saran": list(dict.fromkeys(saran)), "set": {}, "masalah": masalah,
            "jenis": jenis, "mutu": mutu, "rinci": rinci}


def _asisten_ekstrak_umum(pr, fungsi):
    """Ambil teks engine selain Unity: resep game dipakai, skrip game dipindai (profil engine), dugaan penyebab diuji di
    salinan kecil, dan resep yang terbukti menambah teks dipakai (lihat asisten_engine.py)."""
    pr._tahap = None
    paksa = list(getattr(pr, "_asisten_coba", None) or [])
    pr._asisten_coba = None
    dasar = resep_set_game(pr)
    if dasar:
        print("  [Asisten] Resep game ini dipakai: " + ", ".join(r.get("judul", "") for r in resep_game(pr)))
    galat_enk = None
    with rekam_keluaran() as rek, timpa_set(dasar):
        try:
            entries = ekstrak_lengkap(pr, fungsi)
        except KeyboardInterrupt:
            raise
        except Exception as ex:
            galat_enk = ex
            entries = None
    if galat_enk is not None:
        ex, entries = galat_enk, []
        if isinstance(ex, (UnicodeError, ValueError)) and pr.engine in ENGINE_BINER_JP:
            try:                                          # skrip berenkoding lain bisa menghentikan pembaca di awal
                with rekam_keluaran() as rek2:
                    an0 = analisis_umum(pr, [], {}, galat=ex)
                    with timpa_set(dasar):
                        entries, info0 = asisten_perbaiki(pr, fungsi, [], an0, dasar)
                rek = rek2 if entries else rek
            except KeyboardInterrupt:
                raise
            except Exception:
                catat_galat_diam()
                entries = []
        if not entries:
            an = analisis_umum(pr, [], baca_catatan("".join(rek.buf)), galat=ex)
            buat_kartu(pr, "ekstrak", an, "perlu", "Ambil teks berhenti di tahap "
                       + dict(TAHAP_UMUM).get(_tebak_tahap(ex), ""),
                       "Asisten mencatat letak masalahnya. Coba saran di bawah, lalu Lanjut dari tahap ini.")
            raise ex
        dasar = resep_set_game(pr)
    catatan = baca_catatan("".join(rek.buf))
    an = analisis_umum(pr, entries or [], catatan)
    info = None
    simpan_dulu(pr, entries)
    try:
        n_awal = an["mutu"]
        with timpa_set(dasar):
            entries, info = asisten_perbaiki(pr, fungsi, entries or [], an, dasar, paksa)
    except KeyboardInterrupt:
        raise
    except Exception:
        catat_galat_diam()
    if galat_enk is not None and info is not None and info0["dipakai"]:
        info["dipakai"] = info0["dipakai"] + info["dipakai"]
    prof = (info or {}).get("profil") or {}
    if info and info["dipakai"]:
        an = analisis_umum(pr, entries, {k: v for k, v in catatan.items() if not k.endswith("cari")})
        print(f"  [Asisten] Berhasil: {n_awal['n']} -> {an['mutu']['n']} teks. Resep disimpan untuk game ini "
              "(dipakai juga saat Inject).")
    if info:
        tambahan = temuan_profil(pr, info)
        if prof.get("hilang"):
            an["masalah"], an["jenis"] = True, "berkas_hilang"
            if an["tahap"]["cari"][0] == "ok":
                an["tahap"]["cari"] = ("sebagian", "ada file game yang hilang")
        for k in info["usul"]:
            an["saran"].append(k["resep"])
            an["set"][k["resep"]] = k["set"]
        if an["masalah"] or info["dipakai"] or info["gagal"] or info["usul"]:
            an["temuan"] = tambahan + an["temuan"]
    if info and info["dipakai"] and not prof.get("hilang") and an["tahap"]["kunci"][0] == "ok" and an["tahap"]["isi"][0] == "ok":
        kartu = buat_kartu(pr, "ekstrak", an, "diperbaiki", "Asisten memperbaiki Ambil teks",
                           "Dipakai: " + ", ".join(resep_info(k)["judul"] for k, *_ in info["dipakai"])
                           + f". Sekarang {an['mutu']['n']} teks terambil (tadinya {n_awal['n']}).",
                           [k for k, *_ in info["dipakai"]])
        _kartu_profil(pr, kartu, prof)
        return entries
    if not an["masalah"]:
        if info and info["usul"]:
            _kartu_profil(pr, buat_kartu(pr, "ekstrak", an, "perlu", "Asisten menemukan teks yang belum terambil",
                                         "Coba saran di bawah. Hasil lama tetap dipakai bila tidak lebih baik."), prof)
        elif info and sum(n for _, _, n in info["gagal"]) >= 5:
            _kartu_profil(pr, buat_kartu(pr, "ekstrak", an, "info", "Ada teks yang belum bisa diambil dengan aman",
                                         "Teks lain sudah terambil normal. Lihat temuan di bawah."), prof)
        else:
            kartu_hapus_game(pr.folder, "ekstrak")
        return entries
    mu = an["mutu"]
    gagal = any(v[0] == "gagal" for v in an["tahap"].values())
    # banyak kalimat terambil dan hanya sebagian kecil file dilewati: catatan biasa (tidak menambah angka di ikon)
    status = "info" if not gagal and mu["kalimat"] >= 200 and not an["saran"] else "perlu"
    judul = "Ambil teks: " + ("ada tahap yang gagal" if gagal else
                              "sebagian file dilewati" if status == "info" else "teks mungkin belum terambil semua")
    ringkas = f"Terambil {mu['n']} teks, {mu['kalimat']} di antaranya kalimat. " + \
        ("Lihat temuan dan coba saran di bawah." if an["saran"] else "Lihat temuan di bawah.")
    if info and info["dipakai"]:
        ringkas = "Sebagian sudah diperbaiki (" + ", ".join(resep_info(k)["judul"] for k, *_ in info["dipakai"]) + "). " + ringkas
    _kartu_profil(pr, buat_kartu(pr, "ekstrak", an, status, judul, ringkas), prof)
    return entries


def _kartu_profil(pr, kartu, prof):
    """Baris 'Profil engine' di kartu."""
    t = ringkas_profil(pr, prof) if prof else ""
    if t:
        daf = _kartu_semua()
        for k in daf:
            if k.get("id") == kartu["id"]:
                k["profil"] = t
        _kartu_simpan(daf)


def asisten_coba_resep(pr, kode):
    """Tombol saran di panel asisten. Resep baca Unity: dicoba sekali lewat Ambil teks (dibandingkan dengan cara
    sekarang, dipakai hanya bila lebih baik). Saran aksi (semua engine): prosesnya dijalankan."""
    if kode in RESEP_AKSI:
        return _jalankan_aksi(pr, kode)
    set_k = None
    for k in _kartu_semua():
        if k.get("folder") == pr.folder:
            for s in k.get("saran") or ():
                if s.get("kode") == kode and isinstance(s.get("set"), dict) and s["set"]:
                    set_k = s["set"]
    if set_k is None and (kode not in RESEP_UNITY or pr.engine not in ENGINE_SUSAH):
        raise RuntimeError(f"Resep tidak dikenal: {kode}")
    pr._asisten_coba = [(kode, set_k or RESEP_UNITY[kode][2])]
    return aksi_ekstrak(pr)


def _jalankan_aksi(pr, kode):
    if kode == "pencari_kunci":
        print(f"\n== PENCARI KUNCI: {pr.nama} ==")
        lap = cari_kunci(pr.root, False, lambda t: print(t, flush=True))
        print(laporan_kunci_teks(lap))
        return lap
    if kode == "cari_rgss":
        return jalankan_pilihan(pr, "14")
    if kode == "persingkat":
        n = persingkat_meluber(pr)
        if n:
            print("  [Asisten] Memasukkan lagi ke game...")
            aksi_inject(pr)
        else:
            print("  [Asisten] Tidak ada dialog yang berhasil dipersingkat; game tidak diubah.")
        return n
    raise RuntimeError(f"Aksi tidak dikenal: {kode}")
