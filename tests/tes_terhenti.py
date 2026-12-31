"""Uji tombol Lanjutkan / Ulangi untuk proses yang terhenti di tengah (aplikasi Android).
Tanpa internet: pekerjaan tiruan. Pakai: python tests/tes_terhenti.py <folder_kerja>"""
import os, sys, json, shutil, time
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import penerjemah as P
P.muat_pengaturan()
sys.path.insert(0, os.path.join(REPO, "android", "app", "src", "main", "python"))
import app_api as A
A.P = P
A.siapkan(R)
P = A.P
K = A.K


def ok(t):
    print("  ok:", t)


def tunggu_selesai(jawab=None, batas=15):
    """Tunggu proses selesai; jawab pertanyaan dengan isi daftar 'jawab' bila ditanya."""
    jawab = list(jawab or [])
    ditanya = []
    akhir = time.time() + batas
    while time.time() < akhir:
        r = A.ambil()
        if r["tanya"] and r["tanya"]["id"] not in [d["id"] for d in ditanya]:
            ditanya.append(r["tanya"])
            A.jawab(jawab.pop(0) if jawab else "")
        if r["selesai"] and not K.pindah:
            return r, ditanya
        time.sleep(0.05)
    raise AssertionError("proses tidak selesai")


game = os.path.join(R, "GameUji")
os.makedirs(os.path.join(game, "scenario"))
open(os.path.join(game, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(game, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
open(os.path.join(game, "scenario", "a.ks"), "wb").write(b"\xff\xfe" + "\r\n".join(
    f"Teks uji nomor {n}.[p]" for n in range(10)).encode("utf-16-le"))

# 1) pembagian proses: bisa dilanjutkan vs dimulai dari awal vs tanpa tombol
assert A._jenis_terhenti("pilihan", [game, "2"]) == ("pilihan:2", game, "lanjut")
assert A._jenis_terhenti("pilihan", [game, "P"])[2] == "lanjut"
assert A._jenis_terhenti("pilihan", [game, "15"])[2] == "lanjut"
assert A._jenis_terhenti("gambar_pindai", [game, None, True, None]) == ("gambar_pindai", game, "lanjut")
assert A._jenis_terhenti("pilihan", [game, "1"])[2] == "ulang"
assert A._jenis_terhenti("pilihan", [game, "3"])[2] == "ulang"
assert A._jenis_terhenti("cek_ai", None) == ("cek_ai", "", "ulang")
assert A._jenis_terhenti("pilihan", [game, "6"]) is None and A._jenis_terhenti("pengaturan", None) is None
ok("pembagian: Terjemahkan/Poles/Kecilkan/Pindai gambar dilanjutkan; Ambil teks/Masukkan/Cek AI diulang; menu biasa tanpa tombol")

# 2) Kecilkan ukuran dihentikan di tengah: tombol Lanjutkan dengan progres, jawaban aman dicatat
asli = P.jalankan_pilihan
catat = {"n": 0, "lanjut": [], "jawab": []}


def palsu(pr, p):
    catat["n"] += 1
    catat["lanjut"].append(P.MODE_LANJUT[0])
    if p == "15":
        catat["jawab"].append(input("Tingkat: 1 ringan | 2 sedang | 3 kuat"))
        catat["jawab"].append(input("Yakin menimpa file media asli? Ketik YA"))
        pg = P.Progres("Mengecilkan", 10, 10)
        pg.satuan = "file"
        pg.mulai()
        pg.tambah(ok=3)
        if catat["n"] == 1:
            raise KeyboardInterrupt                 # Hentikan di tengah
        pg.tambah(ok=7)
        pg.selesai()
        return None
    if p == "1":
        raise KeyboardInterrupt
    return None


P.jalankan_pilihan = palsu
try:
    A.mulai("pilihan", [game, "15"], "Kecilkan ukuran game · GameUji")
    r, ditanya = tunggu_selesai(["2", "YA"])
    assert r["galat"] == "dibatalkan" and len(ditanya) == 2, (r, ditanya, "".join(K.log[-20:]) if isinstance(K.log, list) else "")
    th = A.terhenti(game)
    assert len(th) == 1 and th[0]["tombol"] == "Lanjutkan" and th[0]["mode"] == "lanjut", th
    assert "3 dari 10 file" in th[0]["ket"] and "dihentikan" in th[0]["ket"], th[0]["ket"]
    assert th[0]["judul"] == "Kecilkan ukuran game" and "tidak diulang" in th[0]["catatan"]
    akhir = A.terhenti_akhir()
    assert akhir and akhir["kunci"] == "pilihan:15"
    assert "Lanjutkan" in A.pesan_akhir()["bawah"]
    simpan = json.load(open(A._file_terhenti()))
    jw = simpan[game]["pilihan:15"]["jawaban"]
    assert [x["a"] for x in jw] == ["2"], jw                 # konfirmasi "Ketik YA" tidak dicatat
    ok("Kecilkan dihentikan: tombol Lanjutkan dengan progres (3 dari 10 file), notifikasi menyebut Lanjutkan")

    # 3) Lanjutkan: jawaban tingkat dipakai lagi tanpa ditanya, konfirmasi berbahaya tetap ditanyakan; tuntas -> hilang
    A.mulai("lanjut", [game, "pilihan:15"], th[0]["judul_penuh"])
    r, ditanya = tunggu_selesai(["YA"])
    assert r["galat"] is None and catat["lanjut"][-1] is True and P.MODE_LANJUT[0] is False
    assert [d["teks"] for d in ditanya] == ["Yakin menimpa file media asli? Ketik YA"], ditanya
    assert catat["jawab"][-2:] == ["2", "YA"]
    assert A.terhenti(game) == [] and A.terhenti_akhir() is None
    ok("Lanjutkan: jawaban sebelumnya dipakai lagi (konfirmasi tetap ditanyakan), mode lanjut aktif, tuntas -> tombol hilang")

    # 4) Ambil teks dihentikan: tombol Ulangi dengan keterangan dimulai dari awal; Tutup menghapusnya
    A.mulai("pilihan", [game, "1"], "Ambil teks dari game · GameUji")
    r, _ = tunggu_selesai()
    th = A.terhenti(game)
    assert th and th[0]["tombol"] == "Ulangi" and "dimulai dari awal" in th[0]["catatan"], th
    assert "Ulangi" in A.pesan_akhir()["bawah"]
    A.terhenti_lupakan(game, "pilihan:1")
    assert A.terhenti(game) == []
    ok("Ambil teks dihentikan: tombol Ulangi (dimulai dari awal), bisa ditutup")

    # 5) aplikasi ditutup paksa saat berjalan: catatan 'berjalan' dari sesi lain -> tombol muncul
    d = json.load(open(A._file_terhenti())) if os.path.exists(A._file_terhenti()) else {}
    d.setdefault(game, {})["pilihan:15"] = {"kunci": "pilihan:15", "folder": game, "jenis": "pilihan", "arg": [game, "15"],
                                            "judul": "Kecilkan ukuran game · GameUji", "mode": "lanjut", "status": "berjalan",
                                            "sesi": "sesi-lama", "waktu": int(time.time()),
                                            "progres": {"teks": 1240, "total": 5300, "satuan": "file"}}
    json.dump(d, open(A._file_terhenti(), "w"))
    th = A.terhenti(None)
    assert th and "1.240 dari 5.300 file" in th[0]["ket"] and "aplikasi tertutup" in th[0]["ket"], th
    assert A.status(game)["terhenti"][0]["kunci"] == "pilihan:15"
    ok("aplikasi ditutup paksa: tombol Lanjutkan tetap muncul dengan progres terakhir (1.240 dari 5.300)")
finally:
    P.jalankan_pilihan = asli

# 6) tampilan memasang tombolnya
W = open(os.path.join(REPO, "android", "app", "src", "main", "assets", "web", "index.html"), encoding="utf-8").read()
for k in ('function terhentiHtml', 'oct("terhenti_akhir")', 'jalankan("lanjut"', 'id="wgTh"', '["terhenti",[null]]',
          'terhenti_lupakan'):
    assert k in W, k
ok("tampilan: kartu Lanjutkan/Ulangi di halaman game, layar proses, dan tab Aktivitas")
# setiap fungsi yang dipanggil halaman (oct/octLatar) boleh dipanggil lewat jembatan; dulu Tutup di kartu terhenti
# memanggil terhenti_lupakan yang tidak terdaftar, galatnya tertelan, dan kartunya muncul lagi
import re as _re
_html = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "android", "app", "src", "main",
                          "assets", "web", "index.html"), encoding="utf-8").read()
_nama = set(_re.findall(r'\boct(?:Latar)?\(\s*"([A-Za-z_0-9]+)"', _html))
_kurang = sorted(n for n in _nama if n not in A._BOLEH and n not in ("latar_mulai", "latar_ambil"))
assert not _kurang, _kurang
# yang digabung lewat banyak() harus terdaftar di sana juga
_gabung = set(_re.findall(r'\["([a-z_]+)",\[(?:null)?\]\]', _html)) | {n for m in _re.findall(r'octLatar\("banyak",\[\[([^\]]*)\]\.map', _html)
                                                                      for n in _re.findall(r'"([a-z_]+)"', m)}
assert {"terhenti", "pengaturan_ai", "opsi_lanjut"} <= _gabung <= A._BOLEH_BANYAK, _gabung
import json as _json
A.panggil("terhenti", "[]")
assert _json.loads(A.panggil("terhenti_lupakan", _json.dumps(["x", "y"])))["ok"]
print("  ok: semua panggilan halaman terdaftar (Tutup di kartu terhenti benar-benar menghapus)")
# key DeepL / Google Cloud bisa dihapus; kolom kosong + Simpan tidak lagi diam-diam menghapus
P.SET["deepl_key"] = "a" * 36 + ":fx"
try:
    A.atur_mesin({"deepl_key": ""})
    raise AssertionError("kolom kosong seharusnya ditolak")
except ValueError:
    pass
assert P.SET["deepl_key"] == "a" * 36 + ":fx"
assert A.atur_mesin({"hapus_key": "deepl_key"})["deepl_key"] == "" and P.SET["deepl_key"] == ""
print("  ok: key DeepL bisa dihapus lewat Hapus key; kolom kosong tidak menghapus diam-diam")

# 7) kartu tahap 'Jalankan semua': tahap terhenti ditandai, tombol menyebut dari mana lanjutnya, Poles opsional
pr7 = A._pr(game)
if not P.ada_teks(pr7):
    P.aksi_ekstrak(pr7)
assert P.ada_teks(pr7)
P.alur_tandai(pr7, "ekstrak", "ok")
P.alur_tandai(pr7, "istilah", "ok")
P.alur_tandai(pr7, "terjemah", "ok")
P.alur_tandai(pr7, "cek", "jalan")               # proses tertutup saat Cek kualitas berjalan
d7 = A._baca_terhenti()
d7.setdefault(game, {})["pilihan:A"] = {"kunci": "pilihan:A", "folder": game, "jenis": "pilihan", "arg": [game, "A"],
    "judul": "Jalankan semua · GameUji", "mode": "lanjut", "status": "berjalan", "sesi": "sesi-lama",
    "waktu": int(time.time()), "progres": {"judul": "Memilih pengecek", "teks": 0, "total": 4, "satuan": "model"}}
A._simpan_terhenti(d7)
lama_cek = P.SET.get("cek_kualitas")
P.SET["cek_kualitas"] = "otomatis"
al = A.status(game)["alur"]
st7 = {x["kunci"]: x for x in al["tahap"]}
assert st7["ekstrak"]["st"] == "ok" and st7["cek"]["st"] == "terhenti", al
assert "Memilih pengecek 0/4" in st7["cek"]["ket"], st7["cek"]
assert al["berhenti"] and "tertutup" in al["berhenti"]["sebab"], al["berhenti"]
assert al["lanjut"]["dari"] in ("terjemah", "cek") and "Masukkan ke game" in al["lanjut"]["ket"], al["lanjut"]
assert "Poles" not in " ".join(x["nama"] for x in al["tahap"])       # Poles tidak ikut Jalankan semua
P.SET["cek_kualitas"] = "mati"
al = A.status(game)["alur"]
assert {x["kunci"]: x for x in al["tahap"]}["cek"]["st"] == "lewat"
P.SET["cek_kualitas"] = lama_cek or "otomatis"
P.alur_tandai(pr7, "cek", "tunda", "40 baris belum dicek · menunggu kuota pulih")   # kuota pengecek habis di tengah
_c = {x["kunci"]: x for x in A.status(game)["alur"]["tahap"]}["cek"]
assert _c["st"] == "terhenti" and "40 baris belum dicek" in _c["ket"], _c
P.alur_tandai(pr7, "cek", "ok")
assert not A.status(game)["alur"]["tahap"][3]["st"] == "terhenti"
P.TAHAP_KINI.clear()
pr7._otomatis = True
P.alur_tandai(pr7, "inject", "jalan")
assert P.TAHAP_KINI["nama"] == "Masukkan ke game" and P.TAHAP_KINI["no"] == 5
pr7._otomatis = False
for k in ("function alurHtml", "function alurTombolHtml", "data-alj", "Poles (opsional)", "r.tahap"):
    assert k in W, k
ok("kartu tahap: terhenti di Cek kualitas ditunjukkan, tombol Lanjutkan dari tahapnya, Poles opsional terpisah")

# 8) tabel peringkat AI pengecek dari semua penyedia (layar Periksa -> Peringkat AI pengecek)
def _kolam8():
    k8 = P.Kolam()
    for n, (lb, pv, ky, md) in enumerate((("G1", "gemini", "g1", "gemini-2.5-pro"), ("G1", "gemini", "g1", "gemini-2.5-flash"),
                                          ("Q1", "groq", "q1", "llama-3.3-70b-versatile"), ("R1", "openrouter", "r1", "deepseek/deepseek-chat:free"))):
        k8.kombinasi.append({"id": f"{lb}:{md}", "prov": pv, "key": ky, "label": lb, "model": md, "base": None,
                             "cadangan": [], "prio": n, "jeda_dasar": 0.0, "jeda_bawah": 0.0, "awal": [], "limit_t": 0.0,
                             "fase": 0, "lancar": 0, "next": 0.0, "last_used": 0.0, "busy": 0})
    k8.mati.add("G1:gemini-2.5-flash")                 # kuota Flash habis hari ini
    return k8
lama_k8, P.KOLAM = P.KOLAM, _kolam8()
try:
    f8 = os.path.join(pr7.kerja, "pengecek_peringkat.json")
    if os.path.exists(f8):
        os.remove(f8)
    r8 = A.peringkat_pengecek(game)
    pid8 = [b["pid"] for b in r8["model"]]
    assert r8["sumber"] == "sekarang" and len(pid8) == 4 and {p.split(":")[0] for p in pid8} == {"gemini", "groq", "openrouter"}, r8
    assert pid8[0] == "gemini:gemini-2.5-pro" and r8["model"][0]["utama"], r8               # AI utama dulu
    assert pid8[-1] == "gemini:gemini-2.5-flash" and r8["model"][-1]["peran"] == "habis" and r8["model"][-1]["jatah"] == 0, r8
    P.simpan_json(f8, {"butuh": 9, "waktu": "x", "model": [{"pid": "groq:a", "uji": 80, "mutu": 76, "jatah": 500,
                                                             "nilai": 80, "dipilih": True}]})
    assert A.peringkat_pengecek(game)["sumber"] == "terakhir" and A.peringkat_pengecek(game, True)["sumber"] == "sekarang"
finally:
    P.KOLAM = lama_k8
ok("peringkat pengecek: semua penyedia tampil, AI utama dulu, yang kuotanya habis hari ini di bawah")
print("LULUS")
