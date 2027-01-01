"""Uji folder game terpusat (_game/): game lama yang lepas di folder kerja dipindah SEKALI ke _game/ dengan aman
(nama bentrok tidak ditimpa, folder tak dikenali dibiarkan, dicatat, path tersimpan disesuaikan), game baru dari
ZIP / APK masuk _game/, dan game lama yang masih lepas (Termux/PC) tetap terdaftar.
Pakai: python tests/tes_folder_game.py <folder_kerja>"""
import os, sys, json, shutil, zipfile, time
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import penerjemah as P
P.muat_pengaturan()


def game_mv(folder):
    os.makedirs(os.path.join(folder, "data"), exist_ok=True)
    with open(os.path.join(folder, "data", "System.json"), "w", encoding="utf-8") as f:
        json.dump({"gameTitle": "x"}, f)
    return folder


# ---- keadaan lama: game lepas di folder kerja, bercampur dengan folder lain ----
a = game_mv(os.path.join(R, "GameA"))
b = game_mv(os.path.join(R, "GameB"))
c = game_mv(os.path.join(R, "Bentrok"))
game_mv(os.path.join(R, "_game", "Bentrok"))                 # nama sama sudah ada di _game/ -> jangan ditimpa
os.makedirs(os.path.join(R, "Catatan"))                         # bukan game -> dibiarkan
with open(os.path.join(R, "Catatan", "isi.txt"), "w") as f:
    f.write("bukan game")
game_mv(os.path.join(R, "RTP2000"))                             # paket bersama -> tidak dipindah
os.makedirs(os.path.join(R, "_kerja", "GameA", "teks"))
with open(os.path.join(R, "_kerja", "GameA", "teks", "penanda.txt"), "w") as f:
    f.write("terjemahan lama")

# ---- Termux/PC (tanpa pemindahan): game lepas tetap terdaftar bersama isi _game/ ----
nama = sorted(n for n, _, _ in P.daftar_game())
assert nama == ["Bentrok", "Bentrok", "GameA", "GameB"], nama
assert P.folder_untuk_apk("/x/Coba.apk") == os.path.join(P.DIR_GAME, "Coba_apk")
os.makedirs(os.path.join(R, "Lama_apk"))
assert P.folder_untuk_apk("/x/Lama.apk") == os.path.join(R, "Lama_apk"), "bongkaran APK lama harus tetap dipakai"
os.rmdir(os.path.join(R, "Lama_apk"))
assert P.cari_folder_game("GameA") == a
print("  ok: game lepas (Termux/PC) dan isi _game/ sama-sama terdaftar")

# path tersimpan yang menunjuk ke game lama
P.SET["folder_game_aplikasi"] = [os.path.join(a, "www"), "/sdcard/Lain"]
P.simpan_pengaturan()
with open(P.file_lanjut_kuota(), "w", encoding="utf-8") as f:
    json.dump({"folder": b, "nama": "GameB", "pilihan": "1", "waktu": 1}, f)

# ---- aplikasi Android dibuka: pemindahan sekali jalan ----
sys.path.insert(0, os.path.join(REPO, "android", "app", "src", "main", "python"))
import app_api as A
A.P = P
A.siapkan(R)
P = A.P
h = A._PINDAH_GAME
G = os.path.join(R, "_game")
assert sorted(os.path.basename(x) for x, _ in h["pindah"]) == ["GameA", "GameB"], h
assert os.path.isdir(os.path.join(G, "GameA", "data")) and not os.path.exists(a)
assert os.path.isdir(os.path.join(G, "GameB")) and not os.path.exists(b)
assert os.path.isdir(c) and os.path.isdir(os.path.join(G, "Bentrok")), "nama bentrok tidak boleh ditimpa"
assert os.path.isfile(os.path.join(R, "Catatan", "isi.txt")) and os.path.isdir(os.path.join(R, "RTP2000"))
alasan = dict(h["dibiarkan"])
assert "tidak ditimpa" in alasan["Bentrok"] and "bukan game" in alasan["Catatan"], alasan
log = open(P.LOG_PINDAH_GAME, encoding="utf-8").read()
assert "DIPINDAH  " + a + " -> " + os.path.join(G, "GameA") in log and "DIBIARKAN Bentrok" in log, log
assert open(os.path.join(R, "_kerja", "GameA", "teks", "penanda.txt")).read() == "terjemahan lama"
assert P.Proyek(os.path.join(G, "GameA")).kerja == os.path.join(R, "_kerja", "GameA"), "pekerjaan ikut nama folder"
P.muat_pengaturan()
assert P.SET["folder_game_aplikasi"] == [os.path.join(G, "GameA", "www"), "/sdcard/Lain"], P.SET["folder_game_aplikasi"]
assert P.SET.get(P.KUNCI_PINDAH_SELESAI) is True
assert json.load(open(P.file_lanjut_kuota(), encoding="utf-8"))["folder"] == os.path.join(G, "GameB")
assert P.peta_pindah_game() == {a: os.path.join(G, "GameA"), b: os.path.join(G, "GameB")}
print("  ok: game lama dipindah ke _game/, bentrok & bukan-game dibiarkan, dicatat, path tersimpan disesuaikan")

d = A.daftar()
fol = sorted(os.path.relpath(g["folder"], R) for g in d["games"])
assert fol == ["Bentrok", os.path.join("_game", "Bentrok"), os.path.join("_game", "GameA"),
               os.path.join("_game", "GameB")], fol
assert d["pindah"] == P.peta_pindah_game() and d["info_pindah"]["jumlah"] == 2, d.get("info_pindah")
assert [x["nama"] for x in d["lain"]] == ["Catatan"], d["lain"]

# ---- hanya sekali: game yang disalin pengguna ke folder kerja sesudahnya tidak dipindah lagi ----
game_mv(os.path.join(R, "Salinan"))
A.siapkan(R)
P = A.P
assert A._PINDAH_GAME is None and os.path.isdir(os.path.join(R, "Salinan"))
assert any(g["folder"] == os.path.join(R, "Salinan") for g in A.daftar()["games"])
print("  ok: pemindahan hanya sekali; game lepas yang baru tetap terbaca di tempatnya")

# ---- daftar dari aplikasi memakai hasil tersimpan (pindah tab tanpa memindai ulang folder di HP) ----
def _daf(segar=False):
    r = json.loads(A.panggil("daftar", json.dumps([segar])))
    assert r["ok"], r
    return sorted(g["folder"] for g in r["hasil"]["games"])
awal = _daf()
game_mv(os.path.join(R, "Salinan2"))
assert _daf() == awal, "hasil tersimpan dipakai"
assert os.path.join(R, "Salinan2") in _daf(True), "segar: dipindai ulang"
game_mv(os.path.join(R, "Salinan3"))
A.panggil("atur_opsi_lanjut", json.dumps([{"bak_lama_hari": 14}]))     # panggilan yang mengubah: hasil tersimpan dibuang
assert os.path.join(R, "Salinan3") in _daf()
game_mv(os.path.join(R, "Salinan4"))
A.panggil("info", "[]")                                               # hanya membaca: tetap tersimpan
assert os.path.join(R, "Salinan4") not in _daf()
t = json.loads(A.panggil("latar_mulai", json.dumps(["daftar", [False]])))["hasil"]
for _ in range(200):
    r = json.loads(A.panggil("latar_ambil", json.dumps([t])))["hasil"]
    if r["selesai"]:
        break
    time.sleep(0.02)
assert os.path.join(R, "Salinan4") not in [g["folder"] for g in r["hasil"]["games"]], "daftar bisa dari latar"
sb = json.loads(A.panggil("sampul_banyak", json.dumps([[os.path.join(R, "Salinan"), os.path.join(R, "tidak_ada")]])))
assert sb["ok"] and set(sb["hasil"]) == {os.path.join(R, "Salinan"), os.path.join(R, "tidak_ada")}, sb
print("  ok: daftar game tersimpan dipakai saat pindah tab; dibuang saat ada perubahan; daftar & sampul bisa dari latar")

# ---- game baru dari ZIP masuk _game/, tanpa menimpa nama yang sudah ada (di _game/ maupun lepas) ----
imp = os.path.join(R, "_impor")
os.makedirs(imp, exist_ok=True)


def zip_game(nama, akar):
    z = os.path.join(imp, nama)
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr(akar + "data/System.json", "{}")
    return z


r = A.impor(zip_game("Baru.zip", ""))
assert r["path"] == os.path.join(G, "Baru") and P.deteksi_game(r["path"]), r
r = A.impor(zip_game("GameA.zip", ""))
assert r["path"] == os.path.join(G, "GameA_2"), r
r = A.impor(zip_game("Salinan.zip", ""))
assert r["path"] == os.path.join(G, "Salinan_2"), "nama yang masih lepas di folder kerja juga dihindari"
r = A.impor(zip_game("Bungkus.zip", "Dalam/"))
assert r["path"] == os.path.join(G, "Dalam") and P.deteksi_game(r["path"]), r
r = A.impor(zip_game("Bungkus2.zip", "GameB/"))
assert os.path.dirname(r["path"]) == G and r["path"] != os.path.join(G, "GameB") and P.deteksi_game(r["path"]), r
assert os.path.isdir(os.path.join(G, "GameB", "data")), "game yang sudah ada tidak boleh tertimpa"
print("  ok: game baru dari ZIP masuk _game/ tanpa menimpa folder yang sudah ada")

# ---- pakai_folder: game di _game/ tidak dicatat sebagai folder tambahan ----
sebelum = list(P.SET.get("folder_game_aplikasi", []))
A.pakai_folder(os.path.join(G, "Baru"))
assert P.SET.get("folder_game_aplikasi", []) == sebelum

# ---- tampilan: path tersimpan (game terakhir, riwayat dibuka) ikut diganti ----
import re, subprocess
node = shutil.which("node")
if node:
    html = open(os.path.join(REPO, "android", "app", "src", "main", "assets", "web", "index.html"), encoding="utf-8").read()
    fn = re.search(r"function pindahPath\(.*?\n", html).group(0)
    js = fn + "const pe=" + json.dumps({"/r/A": "/r/_game/A"}) + ";console.log(JSON.stringify([pindahPath('/r/A',pe)," \
         "pindahPath('/r/A/www',pe),pindahPath('/r/AB',pe),pindahPath('/x',pe),pindahPath('',pe)]))"
    out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=30)
    assert json.loads(out.stdout) == ["/r/_game/A", "/r/_game/A/www", "/r/AB", "/x", ""], out.stdout + out.stderr
    assert "sesuaikanPindah(d.pindah)" in html
    print("  ok: tampilan menyesuaikan path game terakhir & riwayat dibuka")

# ---- Pengaturan > Folder: game yang disalin belakangan dirapikan ke _game/ atas permintaan ----
game_mv(os.path.join(R, "Bungkusan", "GameDalam"))                       # game di subfolder ikut dengan folder luarnya
os.makedirs(os.path.join(R, "_kerja", "Salinan2"), exist_ok=True)
with open(os.path.join(R, "_kerja", "Salinan2", "penanda.txt"), "w") as f:
    f.write("kerja")
lepas = A.daftar()["lepas"]
assert lepas == ["Bentrok", "Bungkusan", "Salinan", "Salinan2", "Salinan3", "Salinan4"], lepas
selesai_asli, A.K.selesai = A.K.selesai, False
try:
    A.rapikan_folder_game()
    raise SystemExit("harus menolak saat ada proses")
except RuntimeError as e:
    assert "proses" in str(e)
finally:
    A.K.selesai = selesai_asli
with open(os.path.join(R, "Salinan3", "simpan.txt"), "w") as f:
    f.write("utuh")
h = A.rapikan_folder_game()
assert h["jumlah"] == 5, h
assert sorted(n for n, _ in h["dibiarkan"]) == ["Bentrok"], h          # nama sama: tidak ditimpa
assert os.path.isdir(os.path.join(R, "Bentrok")) and os.path.isdir(os.path.join(R, "Catatan")) and os.path.isdir(os.path.join(R, "RTP2000"))
assert open(os.path.join(G, "Salinan3", "simpan.txt")).read() == "utuh" and not os.path.exists(os.path.join(R, "Salinan3"))
assert os.path.isdir(os.path.join(G, "Bungkusan", "GameDalam", "data"))
d = A.daftar()
assert d["lepas"] == ["Bentrok"] and any(x["folder"] == os.path.join(G, "Salinan2") for x in d["games"]), d["lepas"]
assert P.Proyek(os.path.join(G, "Salinan2")).kerja == os.path.join(R, "_kerja", "Salinan2")
print("  ok: game yang disalin belakangan dirapikan ke _game/; nama sama tidak ditimpa, ditolak saat ada proses")

# ---- Pencari Kunci memuat SEMUA game, termasuk hasil ekstrak APK (daftar Porting sengaja membuangnya) ----
dari_apk = game_mv(os.path.join(P.DIR_GAME, "Porting_apk", "assets", "www"))
with open(os.path.join(P.DIR_GAME, "Porting_apk", P.APK_INFO), "w") as f:
    f.write("{}")
kd = A.kunci_daftar()
pk = [g for g in kd if g["path"] == os.path.join(P.DIR_GAME, "Porting_apk")]
assert pk and "dari APK" in pk[0]["mesin"] and not pk[0].get("mentah"), kd
assert not any(g["path"] == os.path.join(P.DIR_GAME, "Porting_apk") for g in A.porting_daftar()), "Porting tetap tanpa game APK"
assert any(g["nama"] == "Catatan" for g in kd), "folder yang belum dikenali tetap bisa diperiksa"
lap = A.kunci_cari(pk[0]["path"])
assert lap["engine"] in ("MV", "MZ"), lap
print("  ok: Pencari Kunci memuat game hasil APK dan folder lain; Porting tetap tanpa game APK")
print("LULUS")
