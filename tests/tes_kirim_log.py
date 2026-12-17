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
print("LULUS")
