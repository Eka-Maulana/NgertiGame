"""Uji Asisten perbaikan (engine sulit, tahap A+B): pelacak per tahap, analisis tanpa AI, resep aman yang dicoba
otomatis (dipakai hanya bila lebih baik, hasil ditolak dikembalikan), resep per game ikut dipakai saat Inject,
pustaka resep di HP, timpaan pengaturan tidak tersimpan permanen, kartu catatan untuk ikon mengambang, dan API aplikasi.
Pakai: python tests/tes_asisten.py <folder_kerja>"""
import os, sys, json, shutil
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import penerjemah as P
P.muat_pengaturan()


def ok(m):
    print("  ok: " + m)


# ---------- penilaian teks & ciri file ----------
assert P.kalimat_asisten("突然僕の携帯が鳴った……") and P.kalimat_asisten("She opened the door slowly and smiled.")
assert not P.kalimat_asisten("btn_start") and not P.kalimat_asisten("Sign in")
m = P.nilai_teks_unity([{"file": "a::1", "original": "突然僕の携帯が鳴った……"}, {"file": "a::2", "original": "OK"},
                        {"file": "global-metadata.dat::lit", "original": "Please enter your password again."}])
assert m["n"] == 3 and m["kode"] == 1 and m["kalimat"] == 1, m
d = os.path.join(R, "berkas"); os.makedirs(d)
with open(os.path.join(d, "acak.bin"), "wb") as f:
    f.write(os.urandom(70000))
with open(os.path.join(d, "ufs.bundle"), "wb") as f:
    f.write(b"UnityFS\0" + b"\0" * 2000)
a, b = P.periksa_kepala_berkas(os.path.join(d, "acak.bin")), P.periksa_kepala_berkas(os.path.join(d, "ufs.bundle"))
assert a["kepala"] == "tidak dikenal" and a["acak"] > 7.6 and b["kepala"] == "UnityFS", (a, b)
ok("kalimat Jepang tanpa spasi dihitung kalimat; teks kode dipisah; file teracak dikenali dari kepala & keacakannya")

# ---------- timpaan pengaturan sementara ----------
P.SET["unity_lewati_bundle_tanpa_teks"] = True
P.simpan_pengaturan()
with P.timpa_set({"unity_lewati_bundle_tanpa_teks": False, "unity_field_tambahan": ["isi"]}):
    assert P.SET["unity_lewati_bundle_tanpa_teks"] is False and P.set_asli("unity_lewati_bundle_tanpa_teks") is True
    P.simpan_pengaturan()
    disimpan = json.load(open(P.FILE_SET, encoding="utf-8"))
    assert disimpan["unity_lewati_bundle_tanpa_teks"] is True and disimpan.get("unity_field_tambahan") in (None, []), disimpan
assert P.SET["unity_lewati_bundle_tanpa_teks"] is True and P.SET.get("unity_field_tambahan") in (None, [])
ok("resep hanya menimpa pengaturan selama proses; pilihan pengguna tidak tertimpa dan tidak ikut tersimpan")


# ---------- game Unity tiruan ----------
class Pr:
    def __init__(self, nama):
        self.engine, self.nama = "UNITY", nama
        self.folder = self.root = os.path.join(R, "_game", nama)
        self.kerja = os.path.join(P.KERJA, nama)
        os.makedirs(self.root, exist_ok=True)
        os.makedirs(self.kerja, exist_ok=True)
        with open(os.path.join(self.root, "data.unity3d"), "wb") as f:
            f.write(b"UnityFS\0" + b"\0" * (200 << 20 >> 8))          # cukup besar: bukan "isi diunduh"
        self.unity_info = {"backend": "Mono"}


UI = [{"file": "level0::1", "path": "t/[]", "original": t} for t in ("Start", "Options", "Quit", "Sign in")]
CERITA = [{"file": "cerita::%d" % i, "path": "t/[]", "original": "Pagi itu aku bangun kesiangan lagi, kata Shiori %d." % i}
          for i in range(40)]
panggil = []


def ekstrak_tiruan(pr):
    """Kalimat cerita ada di field 'isiCerita' yang belum dikenal: hanya terambil bila resep field_lain dipakai."""
    panggil.append(dict(field=list(P.SET.get("unity_field_tambahan") or []), cache=P.SET.get("unity_cache_baca", True)))
    pr._tahap = "teks"
    ambil = "isiCerita" in (P.SET.get("unity_field_tambahan") or [])
    with open(os.path.join(pr.kerja, "unity_isi_aset.txt"), "w", encoding="utf-8") as f:
        f.write("dengan resep" if ambil else "cara bawaan")
    pr._jejak_unity = {"berkas": 2, "dibuka": 2, "obj_baca": 50, "gagal": {}, "tanpa_teks": [],
                       "field_lain": {} if ambil else {"isiCerita": [40, CERITA[0]["original"]]}}
    return [dict(e) for e in UI + (CERITA if ambil else [])]


pr = Pr("GameCerita")
P.SET["asisten_mode"] = "otomatis"
hasil = P.asisten_jalankan_ekstrak(pr, ekstrak_tiruan)
assert len(hasil) == 44, len(hasil)
assert len(panggil) == 2 and panggil[1]["field"] == ["isiCerita"] and panggil[1]["cache"] is False, panggil
r = P.resep_game(pr)
assert [x["kode"] for x in r] == ["field_lain"] and r[0]["set"]["unity_field_tambahan"] == ["isiCerita"], r
k = P.asisten_kartu_daftar()[0]
assert k["status"] == "diperbaiki" and k["folder"] == pr.folder and k["proses"] == "ekstrak", k
assert [t["kode"] for t in k["tahap"]] == ["cari", "kunci", "bungkus", "isi", "teks", "masuk", "kotak", "kemas"]
assert k["lanjut"] == {"jenis": "pilihan", "arg": [pr.folder, "1"], "judul": "Ambil teks"}
assert P.asisten_hitung() == {"perlu": 0, "diperbaiki": 1}
assert P.ASISTEN_AKHIR[0]["status"] == "diperbaiki"
pus = P.pustaka_asisten()
assert any(v.get("field_lain", {}).get("ok") for v in pus.values()), pus
assert P.SET.get("unity_field_tambahan") in (None, []), "resep tidak boleh menempel di pengaturan umum"
ok("kalimat di field tak dikenal: resep 'field_lain' dicoba otomatis (tanpa cache), lebih baik -> dipakai & disimpan per game, "
   "pustaka mencatat, kartu 'diperbaiki' dibuat")

# Ambil teks berikutnya memakai resep game langsung (sekali jalan, tanpa coba-coba), kartu 'diperbaiki' tetap
panggil.clear()
hasil = P.asisten_jalankan_ekstrak(pr, ekstrak_tiruan)
assert len(hasil) == 44 and len(panggil) == 1 and panggil[0]["field"] == ["isiCerita"], panggil
assert P.asisten_kartu_daftar()[0]["status"] == "diperbaiki"
# ... dan Inject juga memakai resep yang sama (teks yang dimasukkan = teks yang diambil)
lihat = []


def inject_tiruan(pr, entries, lap):
    lihat.append(list(P.SET.get("unity_field_tambahan") or []))
    pr._tahap = "kemas"
    return 1


assert P.asisten_jalankan_inject(pr, [], P.Laporan(), inject_tiruan) == 1 and lihat == [["isiCerita"]]
ok("Ambil teks berikutnya & Inject memakai resep game yang sama, tanpa mencoba ulang")

# ---------- resep yang tidak memperbaiki: hasil & file kerja dikembalikan ----------
pr2 = Pr("GameTanpaTeks")


def ekstrak_tetap(pr):
    panggil.append(1)
    with open(os.path.join(pr.kerja, "unity_isi_aset.txt"), "w", encoding="utf-8") as f:
        f.write("coba %d" % len(panggil))
    pr._jejak_unity = {"berkas": 3, "dibuka": 1, "obj_baca": 5, "gagal": {}, "tanpa_teks": ["a.bundle", "b.bundle"],
                       "field_lain": {}}
    return [dict(e) for e in UI]


panggil.clear()
hasil = P.asisten_jalankan_ekstrak(pr2, ekstrak_tetap)
assert len(hasil) == 4 and len(panggil) == 2
assert open(os.path.join(pr2.kerja, "unity_isi_aset.txt"), encoding="utf-8").read() == "coba 1", "file kerja harus kembali"
assert not P.resep_game(pr2)
k2 = next(x for x in P.asisten_kartu_daftar() if x["folder"] == pr2.folder)
assert k2["status"] == "perlu" and any("Sudah dicoba otomatis" in t for t in k2["temuan"]), k2
assert any("tidak dibuka" in t for t in k2["temuan"]), k2["temuan"]
assert not any(s["kode"] == "buka_semua" for s in k2["saran"])
ok("resep yang tidak memperbaiki: hasil lama & file kerja dikembalikan, kartu 'perlu' menyebut yang sudah dicoba")

# resep yang 2x gagal untuk sidik masalah yang sama tidak dicoba otomatis lagi
panggil.clear()
P.asisten_jalankan_ekstrak(pr2, ekstrak_tetap)
panggil.clear()
P.asisten_jalankan_ekstrak(pr2, ekstrak_tetap)
assert len(panggil) == 1, panggil
ok("pustaka: resep yang selalu gagal untuk masalah bersidik sama tidak dicoba otomatis lagi (hemat waktu & panas HP)")

# ---------- mode 'beritahu': tidak mencoba apa-apa; tombol saran tetap bisa mencoba ----------
pr3 = Pr("GameBeritahu")
P.SET["asisten_mode"] = "beritahu"
panggil.clear()
P.asisten_jalankan_ekstrak(pr3, ekstrak_tiruan)
assert len(panggil) == 1
k3 = next(x for x in P.asisten_kartu_daftar() if x["folder"] == pr3.folder)
assert k3["status"] == "perlu" and [s["kode"] for s in k3["saran"]] == ["field_lain"], k3["saran"]
assert k3["saran"][0]["set"] == {"unity_field_tambahan": ["isiCerita"]}
pr3._asisten_coba = [("field_lain", k3["saran"][0]["set"])]
panggil.clear()
hasil = P.asisten_jalankan_ekstrak(pr3, ekstrak_tiruan)
assert len(hasil) == 44 and len(panggil) == 2 and P.resep_game(pr3)
ok("mode 'Hanya beri tahu': tidak ada percobaan otomatis; saran di kartu bisa dicoba lewat tombol")

# ---------- galat di tengah proses: letak tahap dicatat, proses tetap berhenti ----------
pr4 = Pr("GameMacet")
P.SET["asisten_mode"] = "otomatis"


def ekstrak_macet(pr):
    pr._tahap = "bungkus"
    pr._jejak_unity = {"berkas": 1}
    raise MemoryError("bundle terlalu besar")


try:
    P.asisten_jalankan_ekstrak(pr4, ekstrak_macet)
    raise AssertionError("galat harus diteruskan")
except MemoryError:
    pass
k4 = next(x for x in P.asisten_kartu_daftar() if x["folder"] == pr4.folder)
st = {t["kode"]: t["status"] for t in k4["tahap"]}
assert st["bungkus"] == "gagal" and st["isi"] == st["teks"] == "belum", st
assert k4["saran"][0]["kode"] == "per_bagian" and "Buka bungkus" in k4["judul"], k4
ok("proses berhenti di tengah: tahap yang gagal ditandai merah, tahap sesudahnya belum jalan, saran baca per bagian")

# TextAsset biner besar (cerita dalam format khusus) & file data kecil (cerita diunduh) dijelaskan ke pengguna
an = P.analisis_unity(pr4, {"berkas": 2, "dibuka": 2, "ta": 3, "ta_biner": [["story_bab1", 900000], ["ikon", 10]]}, UI)
assert any("story_bab1" in t and "skrip mini" in t for t in an["temuan"]) and an["jenis"] == "ta_biner", an
pk = Pr("GameKecil")
os.remove(os.path.join(pk.root, "data.unity3d"))
open(os.path.join(pk.root, "level0"), "wb").write(b"x" * 5000)
an = P.analisis_unity(pk, {"berkas": 1, "dibuka": 1}, UI)
assert an["masalah"] and an["jenis"] == "isi_diunduh" and any("Android/data" in t for t in an["temuan"]), an
ok("temuan tanpa resep: TextAsset biner besar (format khusus) dan isi game yang diunduh setelah dibuka dijelaskan")

# ---------- Inject: teks yang tidak masuk karena isi game berubah -> sarankan Ambil teks ----------
def inject_hilang(pr, entries, lap):
    lap.lewati({"file": "x::5", "path": "t/[]"}, "objek Unity tidak ditemukan di file aset (path_id 5); ekstrak ulang")
    lap.lewati({"file": "x::6", "path": "t/[]"}, "tag tidak cocok")
    return 1


P.asisten_jalankan_inject(pr4, [], P.Laporan(), inject_hilang)
k5 = next(x for x in P.asisten_kartu_daftar() if x["folder"] == pr4.folder and x["proses"] == "inject")
assert k5["status"] == "perlu" and k5["lanjut"]["arg"] == [pr4.folder, "1"] and "1 teks" in k5["judul"], k5
assert any("tidak ditemukan di file aset" in x for x in k5["rinci"]), k5["rinci"]     # baris yang gagal tampil di kartu
assert {t["kode"]: t["status"] for t in k5["tahap"]}["masuk"] == "sebagian"
P.asisten_jalankan_inject(pr4, [], P.Laporan(), inject_tiruan)
assert not any(x["folder"] == pr4.folder and x["proses"] == "inject" for x in P.asisten_kartu_daftar())
ok("Inject: teks gagal masuk karena struktur ditandai per tahap (galat terjemahan biasa tidak); Inject bersih menghapus kartunya")

# engine biasa / mode mati: tidak lewat asisten
pr5 = Pr("GameMati")
P.SET["asisten_mode"] = "mati"
panggil.clear()
P.asisten_jalankan_ekstrak(pr5, ekstrak_tiruan)
assert len(panggil) == 1 and not any(x["folder"] == pr5.folder for x in P.asisten_kartu_daftar())
pr5.engine, P.SET["asisten_mode"] = "MV", "otomatis"
assert P.asisten_aktif(pr5)
ok("mode Mati tidak lewat asisten; engine lain ikut asisten (analisis umum)")

# ---------- semua engine: Ambil teks dinilai dari hasil + catatan proses ----------
pk = Pr("GameKiri")
pk.engine = "KIRIKIRI"
def ekstrak_kosong(pr_):
    print("[SKIP] data.xp3: arsip terenkripsi (filter tidak dikenal)")
    print("[Info] 3 tag tidak dikenal dibiarkan")
    return []
P.asisten_jalankan_ekstrak(pk, ekstrak_kosong)
kk = next(x for x in P.asisten_kartu_daftar() if x["folder"] == pk.folder and x["proses"] == "ekstrak")
st = {t["kode"]: t["status"] for t in kk["tahap"]}
assert kk["status"] == "perlu" and st["kunci"] == "gagal" and st["teks"] == "gagal", (kk, st)
assert [s["kode"] for s in kk["saran"]] == ["pencari_kunci"] and kk["saran"][0]["aksi"], kk["saran"]
assert any("terenkripsi" in x for x in kk["temuan"]) and not any("tag tidak dikenal" in x for x in kk["temuan"]), kk["temuan"]
assert [t["kode"] for t in kk["tahap"]] == ["cari", "kunci", "isi", "teks", "masuk", "kotak", "kemas"]
banyak = [{"file": "a.ks", "path": f"L{i}", "kind": "dialog", "original": f"今日はいい天気ですね、先輩{i}。",
           "translation": ""} for i in range(60)]
P.asisten_jalankan_ekstrak(pk, lambda pr_: banyak)
assert not any(x["folder"] == pk.folder and x["proses"] == "ekstrak" for x in P.asisten_kartu_daftar())
def ekstrak_galat(pr_):
    raise FileNotFoundError("scenario/first.ks")
try:
    P.asisten_jalankan_ekstrak(pk, ekstrak_galat)
    raise AssertionError("galat harus diteruskan")
except FileNotFoundError:
    pass
kk = next(x for x in P.asisten_kartu_daftar() if x["folder"] == pk.folder and x["proses"] == "ekstrak")
assert {t["kode"]: t["status"] for t in kk["tahap"]}["cari"] == "gagal" and "Cari berkas" in kk["judul"], kk
assert sys.stdout.__class__.__name__ != "_Rekam"
ok("semua engine: hasil kosong + pesan terenkripsi -> tahap Buka arsip/kunci merah, saran Pencari Kunci; "
   "hasil normal tanpa kartu; galat dicatat di tahapnya")

# Inject engine lain: dialog yang tidak muat di kotak -> saran Persingkat; kode berbeda banyak -> dicatat
def inject_meluber(pr_, es_, lap_):
    lap_.dipakai = 100
    P.KOTAK_AKHIR[0] = {"meluber": 3, "dipecah": 0, "contoh": [{"asli": "長い台詞", "n": 120, "maks": 80, "satuan": "kolom"}]}
    return 1
P.asisten_jalankan_inject(pk, [], P.Laporan(), inject_meluber)
ki = next(x for x in P.asisten_kartu_daftar() if x["folder"] == pk.folder and x["proses"] == "inject")
assert ki["status"] == "perlu" and "tidak muat" in ki["judul"] and [s["kode"] for s in ki["saran"]] == ["persingkat"], ki
assert {t["kode"]: t["status"] for t in ki["tahap"]}["kotak"] == "sebagian"
def inject_rapi(pr_, es_, lap_):
    P.KOTAK_AKHIR[0] = {"meluber": 0, "dipecah": 5}
    return 1
P.asisten_jalankan_inject(pk, [], P.Laporan(), inject_rapi)
assert not any(x["folder"] == pk.folder and x["proses"] == "inject" for x in P.asisten_kartu_daftar())
ok("Inject semua engine: dialog tidak muat di kotak -> kartu dengan saran Persingkat; dipecah halaman = beres")

# ---------- ujung ke ujung: Ambil teks Unity sungguhan (objek tiruan, tanpa UnityPy) ----------
import copy, io, contextlib as _cl


class _Tipe:
    def __init__(s, n): s.name = n


class _MB:
    def __init__(s, pid, tree): s.path_id, s.tree, s.type, s.container = pid, tree, _Tipe("MonoBehaviour"), None
    def read_typetree(s): return copy.deepcopy(s.tree)


class _Env:
    def __init__(s, objs): s.objects = objs


g = os.path.join(R, "GameField")
os.makedirs(g)
fb = os.path.join(g, "level1")
open(fb, "wb").write(b"x" * 10)
cerita = [f"Pagi itu aku bangun kesiangan lagi dan berlari ke sekolah nomor {i}." for i in range(30)]
env = _Env([_MB(1, {"m_Name": "Menu", "lines": [{"text": "Start game"}]})] +
           [_MB(10 + i, {"m_Name": f"Adegan{i}", "isiCerita": t}) for i, t in enumerate(cerita)])


class _Src:
    def __init__(s, pr): s.daftar = [("bin/Data/level1", [fb])]
    def bagian_bersih(s, b): return b


lama = (P.UnitySumber, P._gabung, P._env_dari, P.bundle_punya_teks, P.unitypy, P.unity_ai_pilah, P.SET.get("ai_pilah"))
P.UnitySumber, P._gabung, P._env_dari, P.bundle_punya_teks = _Src, (lambda b: b[0]), (lambda d: env), (lambda p: True)
P.unitypy = lambda: None
P.SET["ai_pilah"] = False
P.SET["asisten_mode"] = "otomatis"
P.SET["unity_pilah_lokal"] = False                       # penilaian lokal dimatikan: yang diuji asisten sebagai jaring pengaman
pg = P.Proyek(g)
pg.engine, pg.root, pg.kemasan = "UNITY", g, None
try:
    o = io.StringIO()
    with _cl.redirect_stdout(o):
        es = P.asisten_jalankan_ekstrak(pg, P.unity_ekstrak)
    asli = {e["original"] for e in es}
    assert set(cerita) <= asli and "Start game" in asli, (sorted(asli)[:5], o.getvalue()[-1500:])
    assert "[Asisten] Berhasil" in o.getvalue(), o.getvalue()[-1500:]
    assert P.resep_game(pg)[0]["set"]["unity_field_tambahan"] == ["isiCerita"]
    jj = pg._jejak_unity
    assert jj["berkas"] == 1 and jj["dibuka"] == 1 and not jj["field_lain"], jj
    kg = next(x for x in P.asisten_kartu_daftar() if x["folder"] == pg.folder)
    assert kg["status"] == "diperbaiki" and {t["kode"]: t["status"] for t in kg["tahap"]}["teks"] == "ok", kg
    # Ambil teks berikutnya: resep game dipakai, cache bundle dari percobaan tidak ada -> dibaca sekali lalu tersimpan
    o = io.StringIO()
    with _cl.redirect_stdout(o):
        es2 = P.asisten_jalankan_ekstrak(pg, P.unity_ekstrak)
    assert {e["original"] for e in es2} == asli and "Resep game ini dipakai" in o.getvalue()
    assert "Mencoba resep" not in o.getvalue()
finally:
    P.UnitySumber, P._gabung, P._env_dari, P.bundle_punya_teks, P.unitypy, P.unity_ai_pilah, ai = lama
    P.SET["ai_pilah"] = ai if ai is not None else True
    P.SET["unity_pilah_lokal"] = True
ok("ujung ke ujung: dialog Unity di field tak dikenal -> asisten mengambilnya sendiri, resep dipakai lagi tanpa coba ulang")

# ---------- API aplikasi ----------
sys.path.insert(0, os.path.join(REPO, "android", "app", "src", "main", "python"))
import app_api as A
A.P = P
A.siapkan(R)
P = A.P
d = A.asisten_daftar()
assert d["mode"] == "otomatis" and d["ikon"] in ("selalu", "catatan", "mati") and d["kartu"]
assert all("sidik" not in k and all(set(s) == {"kode", "judul", "ket"} for s in k["saran"]) for k in d["kartu"])
kid = d["kartu"][0]["id"]
assert next(k for k in A.asisten_baca([kid])["kartu"] if k["id"] == kid)["dibaca"]
assert not any(k["id"] == kid for k in A.asisten_hapus(kid)["kartu"])
assert any(k["resep_aktif"] for k in A.asisten_daftar()["kartu"] if k["folder"] == pr3.folder)
P.siapkan_game = lambda f: Pr(os.path.basename(f))
A.asisten_resep_batal(pr3.folder)
assert not P.resep_game(pr3) and not any(k["resep_aktif"] for k in A.asisten_daftar()["kartu"] if k["folder"] == pr3.folder)
o = A.atur_opsi_lanjut({"asisten_mode": "beritahu", "asisten_ikon": "selalu"})["nilai"]
assert o["asisten_mode"] == "beritahu" and o["asisten_ikon"] == "selalu"
try:
    A.atur_opsi_lanjut({"asisten_mode": "aneh"})
    raise AssertionError("nilai salah harus ditolak")
except ValueError:
    pass
assert "asisten_daftar" in A._BOLEH_LATAR and "asisten_daftar" in A._TANPA_UBAH and "asisten_resep_batal" in A._BOLEH
A.K.judul, A.K.galat, A.K.t_mulai = "Ambil teks", None, 0
P.ASISTEN_AKHIR[0] = {"t": 10, "status": "perlu", "judul": "Ambil teks: ada tahap yang gagal", "ringkas": ""}
pa = A.pesan_akhir()
assert pa["jenis"] == "catatan" and "ikon asisten" in pa["bawah"], pa
ok("API: daftar kartu (tanpa data internal), tandai dibaca, hapus, kembali ke cara bawaan, pengaturan, notifikasi akhir")
print("LULUS tes_asisten")
