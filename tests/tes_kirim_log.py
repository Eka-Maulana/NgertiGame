"""Uji Kirim log: ZIP laporan berisi info.json dengan jam pembuatan (waktu) dan catatan waktu proses
(waktu_proses) sebagai dua kunci terpisah, dan API key tidak ikut.
Pakai: python tests/tes_kirim_log.py <folder_kerja>"""
import os, sys, json, shutil, zipfile, re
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
P.SET["gemini_keys"] = ["AIzaRAHASIA1234567890"]

path = A.kirim_log({"model": "uji"})["path"]
assert os.path.isfile(path), path
with zipfile.ZipFile(path) as z:
    info = json.loads(z.read("info.json"))
    semua = b"".join(z.read(n) for n in z.namelist())
assert isinstance(info.get("waktu"), str) and re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", info["waktu"]), info.get("waktu")
assert isinstance(info.get("waktu_proses"), dict) and "muat_modul_detik" in info["waktu_proses"], info.get("waktu_proses")
assert info["hp"] == {"model": "uji"}
assert b"AIzaRAHASIA1234567890" not in semua, "API key ikut ke laporan"
print("  ok: info.json memuat jam laporan dan waktu proses terpisah, API key tidak ikut")
# game terakhir: daftar file, file yang tidak ada saat Uji main, skrip pembuka Tyrano
g = os.path.join(P.DIR_GAME if hasattr(P, "DIR_GAME") else os.path.join(R, "_game"), "GameTy")
for rel, isi in (("index.html", "<html></html>"), ("data/scenario/first.ks", "[jump storage=title.ks]"),
                 ("data/scenario/title.ks", "[bg storage=judul.png]"), ("tyrano/tyrano.js", "//"),
                 ("data/system/Config.tjs", ";configSave=file")):
    os.makedirs(os.path.dirname(os.path.join(g, rel)) or g, exist_ok=True)
    open(os.path.join(g, rel), "w").write(isi)
prg = P.Proyek(g)
os.makedirs(os.path.join(prg.kerja, "_uji_main"), exist_ok=True)
open(os.path.join(prg.kerja, "_uji_main", "tidak_ada.txt"), "w").write("data/bgimage/judul.png\n")
path = A.kirim_log({})["path"]
with zipfile.ZipFile(path) as z:
    nm = z.namelist()
    daftar = z.read("game_terakhir/GameTy/daftar_file.txt").decode()
    assert "data/scenario/title.ks" in daftar and "tyrano/tyrano.js" in daftar, daftar
    assert z.read("game_terakhir/GameTy/uji_main_tidak_ada.txt").decode().strip() == "data/bgimage/judul.png"
    assert b"[bg storage=judul.png]" == z.read("game_terakhir/GameTy/data/scenario/title.ks")
print("  ok: laporan memuat daftar file game terakhir, file yang tidak ada saat Uji main, dan skrip pembuka")
print("LULUS")
