# Bagian dari penerjemah.py (asisten). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# ASISTEN PERBAIKAN (engine sulit): pelacak per tahap, sidik jari masalah, analisis otomatis tanpa AI,
# resep aman (hanya pengaturan baca, tidak mengubah file game, tanpa kuota AI) dan pustaka resep di HP.
# Tahap A+B: belum ada skrip mini / AI (tahap C+D).
# ==========================================================
import contextlib

ENGINE_SUSAH = {"UNITY"}
TAHAP_ENGINE = {"UNITY": [("cari", "Cari berkas"), ("kunci", "Buka kunci"), ("bungkus", "Buka bungkus"),
                          ("isi", "Baca isi"), ("teks", "Ambil teks"), ("masuk", "Masukkan teks"),
                          ("kemas", "Bungkus ulang")]}
ASISTEN_AKHIR = [None]            # kartu terakhir proses ini (dipakai notifikasi akhir proses)
_KARTU_MAKS = 30


def asisten_aktif(pr):
    return getattr(pr, "engine", "") in ENGINE_SUSAH and set_asli("asisten_mode", "otomatis") != "mati"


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


def resep_info(kode):
    r = RESEP_UNITY.get(kode)
    return {"kode": kode, "judul": r[0] if r else kode, "ket": r[1] if r else ""}


def resep_game(pr):
    d = _json_aman(file_resep_game(pr), {})
    return [r for r in d.get("resep") or [] if isinstance(r, dict) and isinstance(r.get("set"), dict)]


def resep_set_game(pr):
    out = {}
    for r in resep_game(pr):
        for k, v in r["set"].items():
            if k == "unity_field_tambahan":
                out[k] = list(dict.fromkeys((out.get(k) or []) + list(v or [])))
            else:
                out[k] = v
    return out


def _gabung_set(a, b):
    out = dict(a)
    for k, v in (b or {}).items():
        out[k] = list(dict.fromkeys((out.get(k) or []) + list(v or []))) if k == "unity_field_tambahan" else v
    return out


def simpan_resep_game(pr, kode, set_r, sumber="otomatis"):
    daf = [r for r in resep_game(pr) if r.get("kode") != kode]
    if kode == "field_lain":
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
    t["masuk"] = t["kemas"] = ("belum", "")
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
        kode_t = [k for k, _ in TAHAP_ENGINE["UNITY"]]
        for k in kode_t[kode_t.index(tg) + 1:] if tg in kode_t else ():
            t[k] = ("belum", "")
        t[tg] = ("gagal", f"{galat.__class__.__name__}: {str(galat)[:80]}")
        jenis = f"galat:{galat.__class__.__name__}"
        temuan.insert(0, f"Proses berhenti di tahap {dict(TAHAP_ENGINE['UNITY']).get(tg, tg)}: "
                         f"{galat.__class__.__name__}: {str(galat)[:120]}")
        if isinstance(galat, MemoryError) and "per_bagian" not in saran:
            saran.insert(0, "per_bagian")
    masalah = galat is not None or any(v[0] in ("gagal", "sebagian") for v in t.values())
    if masalah and not jenis:
        jenis = "sedikit" if sedikit else "lain"
    for k in saran:
        set_r.setdefault(k, RESEP_UNITY[k][2])
    return {"tahap": t, "temuan": temuan, "saran": list(dict.fromkeys(saran)), "set": set_r, "masalah": masalah,
            "jenis": jenis, "mutu": mutu}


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
            if os.path.isfile(p) and os.path.getsize(p) <= maks:
                with open(p, "rb") as fh:
                    out[f] = fh.read()
    except OSError:
        pass
    return out


def _pulihkan_kerja(pr, potret):
    try:
        for f in os.listdir(pr.kerja):
            p = os.path.join(pr.kerja, f)
            if os.path.isfile(p) and f not in potret and os.path.getsize(p) <= 16 << 20:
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


def buat_kartu(pr, proses, an, status, judul, ringkas, dipakai=(), dicoba=()):
    nama = dict(TAHAP_ENGINE.get(pr.engine, []))
    tahap = [{"kode": k, "nama": nama[k], "status": an["tahap"].get(k, ("belum", ""))[0],
              "ket": an["tahap"].get(k, ("belum", ""))[1]} for k, _ in TAHAP_ENGINE.get(pr.engine, [])]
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


# ---------------------------------------------------------------- pembungkus Ambil teks / Inject
def asisten_jalankan_ekstrak(pr, fungsi):
    """Ambil teks engine sulit lewat Asisten: resep game dipakai, hasil dinilai per tahap, resep aman dicoba
    otomatis bila ada masalah (mode otomatis), lalu kartu catatan dibuat untuk ikon mengambang."""
    if not asisten_aktif(pr):
        return fungsi(pr)
    ASISTEN_AKHIR[0] = None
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
                   + dict(TAHAP_ENGINE[pr.engine]).get(pr._tahap, pr._tahap),
                   "Asisten mencatat letak masalahnya. Coba saran di bawah, lalu Lanjut dari tahap ini.")
        raise
    an = analisis_unity(pr, getattr(pr, "_jejak_unity", {}), entries)
    coba_paksa = list(getattr(pr, "_asisten_coba", None) or [])
    pr._asisten_coba = None
    dipakai, dicoba = [], []
    if an["masalah"] or coba_paksa:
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
    if not asisten_aktif(pr):
        return fungsi(pr, entries, lap)
    ASISTEN_AKHIR[0] = None
    dasar = resep_set_game(pr)
    pr._tahap = "cari"
    n_lewat_awal = len(lap.dilewati)
    kode_t = [k for k, _ in TAHAP_ENGINE[pr.engine]]
    try:
        with timpa_set(dasar):
            n = fungsi(pr, entries, lap)
    except KeyboardInterrupt:
        raise
    except Exception as ex:
        tg = getattr(pr, "_tahap", "masuk") or "masuk"
        t = {k: ("ok", "") for k in kode_t[:kode_t.index(tg)]} if tg in kode_t else {}
        t[tg] = ("gagal", f"{ex.__class__.__name__}: {str(ex)[:80]}")
        an = {"tahap": t, "temuan": [f"Inject berhenti di tahap {dict(TAHAP_ENGINE[pr.engine]).get(tg, tg)}: "
                                     f"{ex.__class__.__name__}: {str(ex)[:120]}",
                                     "File game sudah dicadangkan; menu Pulihkan mengembalikannya ke asli."],
              "saran": [], "set": {}, "masalah": True, "jenis": f"galat:{ex.__class__.__name__}", "mutu": {}}
        buat_kartu(pr, "inject", an, "perlu", "Masukkan ke game berhenti", "Asisten mencatat letak masalahnya.")
        raise
    serius = Counter()
    contoh = {}
    for _, _, alasan in lap.dilewati[n_lewat_awal:]:
        a = str(alasan).lower()
        for kata, tahap in _KATA_INJECT_SERIUS:
            if kata in a:
                serius[tahap] += 1
                contoh.setdefault(tahap, str(alasan))
                break
    if not serius:
        kartu_hapus_game(pr.folder, "inject")
        return n
    t = {k: ("ok", "") for k in kode_t}
    for tahap, jml in serius.items():
        t[tahap] = ("sebagian" if n else "gagal", f"{jml} teks tidak masuk")
    temuan = [f"{contoh[k]} ({serius[k]} teks)" for k, _ in serius.most_common()]
    if serius.get("masuk") or serius.get("cari"):
        temuan.append("Isi game berubah sejak Ambil teks: jalankan Ambil teks lagi (terjemahan lama dipertahankan), lalu Inject.")
    if serius.get("bungkus"):
        temuan.append("Tutup aplikasi lain lalu Inject lagi; bundle besar diinject per bagian bila memori kurang.")
    an = {"tahap": t, "temuan": temuan, "saran": [], "set": {}, "masalah": True, "jenis": "inject:" + serius.most_common(1)[0][0],
          "mutu": {}}
    kartu = buat_kartu(pr, "inject", an, "perlu", f"Masukkan ke game: {sum(serius.values())} teks tidak masuk",
                       "Teks lain sudah masuk. Teks yang gagal tetap memakai teks asli (game aman).")
    if serius.get("masuk") or serius.get("cari"):
        daf = _kartu_semua()
        for k in daf:
            if k.get("id") == kartu["id"]:
                k["lanjut"] = {"jenis": "pilihan", "arg": [pr.folder, "1"], "judul": "Ambil teks"}
        _kartu_simpan(daf)
    return n


def asisten_coba_resep(pr, kode):
    """Tombol saran di panel asisten: resep dicoba sekali lewat Ambil teks (dibandingkan dengan cara sekarang,
    dipakai hanya bila lebih baik)."""
    if pr.engine not in ENGINE_SUSAH:
        print("Asisten perbaikan hanya untuk engine sulit (Unity).")
        return False
    set_k = None
    for k in _kartu_semua():
        if k.get("folder") == pr.folder:
            for s in k.get("saran") or ():
                if s.get("kode") == kode and isinstance(s.get("set"), dict) and s["set"]:
                    set_k = s["set"]
    if set_k is None and kode not in RESEP_UNITY:
        raise RuntimeError(f"Resep tidak dikenal: {kode}")
    pr._asisten_coba = [(kode, set_k or RESEP_UNITY[kode][2])]
    return aksi_ekstrak(pr)
