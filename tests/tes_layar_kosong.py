"""Uji perbaikan setelah 1.3.6e:
(1) daftar game tidak memuat semua teks selagi proses berjalan (tampilan aplikasi tidak tertahan saat dibuka lagi),
(2) tampilan dibuat ulang selagi terjemahan berjalan tidak memuat ulang modul,
(3) 'Terjemahkan otomatis' yang Inject-nya tidak memasukkan apa pun berakhir GAGAL dengan alasan, bukan "selesai".
Pakai: python tests/tes_layar_kosong.py <folder_kerja>"""
import os, sys, json, shutil, io, contextlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "android", "app", "src", "main", "python"))
import penerjemah as P
import app_api as A
A.P = P
A.siapkan(R)
P = A.P

# game MV kecil dengan teks yang sudah diekstrak
g = os.path.join(P.DIR_GAME, "GameMV")
os.makedirs(os.path.join(g, "data"))
open(os.path.join(g, "index.html"), "w").write("<html></html>")
json.dump([None, {"id": 1, "name": "Pedang"}], open(os.path.join(g, "data", "Weapons.json"), "w"))
open(os.path.join(g, "data", "System.json"), "w").write('{"gameTitle":"Tes"}')
pr = P.Proyek(g)
pr.engine = "MV"
es = [{"file": "data/Weapons.json", "path": f"[{i}].name", "original": f"剣{i}", "translation": (f"Pedang {i}" if i % 2 else ""),
       "kind": "database"} for i in range(1, 41)]
P.simpan_teks(pr, {"engine": "MV", "varian": "", "entries": es})

# (1) status lengkap sekali (cache dibuat), lalu file teks berubah selagi "proses berjalan"
baris, _ = P.status_game(pr)
assert "50%" in baris[0], baris
dimuat = []
asli_muat = P.muat_teks
P.muat_teks = lambda pr_: dimuat.append(1) or asli_muat(pr_)
for r, _, fs in os.walk(pr.dir_teks):
    for f in fs:
        os.utime(os.path.join(r, f), (2e9, 2e9))
P._CACHE_STATUS.clear()
A.K.selesai = False                     # seolah terjemahan sedang berjalan
d = A.daftar()
gm = [x for x in d["games"] if x["nama"] == "GameMV"][0]
assert gm["persen"] == 50 and not dimuat, (gm, dimuat)
# tanpa cache sama sekali: tidak memuat teks, persen kosong
os.remove(os.path.join(pr.kerja, "status_ringkas.json"))
P._CACHE_STATUS.clear()
gm = [x for x in A.daftar()["games"] if x["nama"] == "GameMV"][0]
assert gm["persen"] is None and not dimuat, gm
print("  ok: daftar game memakai angka terakhir selagi proses berjalan (teks tidak dimuat)")

# (2) tampilan dibuat ulang selagi proses berjalan: modul tidak dimuat ulang
modul = A.P
A.siapkan(R)
assert A.P is modul and A.WAKTU["muat_modul"] == 0
A.K.selesai = True
A.siapkan(R)
P = A.P
P.muat_teks = asli_muat
P._CACHE_STATUS.clear()
gm = [x for x in A.daftar()["games"] if x["nama"] == "GameMV"][0]
assert gm["persen"] == 50, gm
print("  ok: modul tidak dimuat ulang selagi proses berjalan; setelah selesai daftar dihitung lagi")

# (3) Inject yang tidak memasukkan apa pun -> berakhir gagal dengan alasan
pr = P.siapkan_game(g)
dil = [("data/x.assets::1", f"b/{i}", "isi aset berubah (ekstrak ulang)") for i in range(3)] + \
      [("data/x.assets::2", "b/9", "data/x.assets: gagal disimpan/diverifikasi (boom) -> asli dipakai")]
assert P.ringkas_alasan_dilewati(dil) == [("isi aset berubah", 3), ("gagal disimpan/diverifikasi", 1)]
P.aksi_ekstrak = lambda pr_: True
P.terjemah = lambda pr_: None
def inject_kosong(pr_, aktif=False):
    pr_.hasil_inject = {"dipakai": 0, "file": 0, "dilewati": 4, "gambar": 0, "alasan": P.ringkas_alasan_dilewati(dil)}
    return True
P.aksi_inject = inject_kosong
out = io.StringIO()
os.environ.pop("PENERJEMAH_APLIKASI", None)
with contextlib.redirect_stdout(out):
    hasil = P.jalankan_semua(pr, tanya_kemas=False)
assert hasil is False and "BELUM SELESAI" in out.getvalue() and "Semua tahap selesai" not in out.getvalue(), out.getvalue()
assert "3x isi aset berubah" in out.getvalue(), out.getvalue()
os.environ["PENERJEMAH_APLIKASI"] = "1"
try:
    with contextlib.redirect_stdout(io.StringIO()):
        P.jalankan_semua(pr, tanya_kemas=False)
    raise AssertionError("di aplikasi harus berakhir gagal")
except RuntimeError as ex:
    assert "0 terjemahan" in str(ex) and "inject_dilewati.txt" in str(ex), ex
print("  ok: Inject tanpa hasil membuat 'Terjemahkan otomatis' berakhir gagal dengan alasan, tidak 'selesai'")
