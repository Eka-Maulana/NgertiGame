"""Uji Porting langsung dari file game asli, tanpa Ambil teks atau terjemahan: data/aset MV terenkripsi, package.nw yang
belum pernah dibongkar, game NW.js satu .exe, .exe Enigma Virtual Box, dan VX Ace dengan Game.rgss3a.
Pakai: python tests/tes_porting_asli.py <folder_kerja>"""
import os, sys, io, json, struct, zipfile, shutil, contextlib, hashlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()


def tulis(p, data):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


def sidik(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def axml_mini(strings):
    isi, offs = bytearray(), []
    for s in strings:
        offs.append(len(isi))
        b = s.encode("utf-8")
        isi += bytes([len(s), len(b)]) + b + b"\0"
    while len(isi) % 4:
        isi += b"\0"
    hs = 28
    s_start = hs + 4 * len(strings)
    pool = struct.pack("<HHIIIIII", 0x0001, hs, s_start + len(isi), len(strings), 0, 0x100, s_start, 0) + \
        struct.pack(f"<{len(strings)}I", *offs) + bytes(isi)
    return struct.pack("<HHI", 0x0003, 8, 8 + len(pool)) + pool


tpl = os.path.join(R, "pembungkus.apk")
with zipfile.ZipFile(tpl, "w") as z:
    z.writestr("AndroidManifest.xml", axml_mini(["manifest", P.PAKET_TEMPLAT, P.LABEL_TEMPLAT]))
    z.writestr("classes.dex", b"dex\n035\0")
    z.writestr("res/drawable-nodpi-v4/ikon.png", b"\x89PNG\r\n\x1a\n")
os.environ["OCT_PEMBUNGKUS"] = tpl
G = os.path.join(R, "_game")
OPSI = {"sumber": "asli", "orientasi": "landscape", "layar": "normal", "kontrol": "mati", "menu_ringan": False,
        "cheat": False, "kompres": False, "tl_main": False}


def bangun(folder, nama):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        P.aksi_porting(folder, None, dict(OPSI, nama=nama))      # tanpa apksigner: APK dibuat tanpa tanda tangan
    log = buf.getvalue()
    with contextlib.redirect_stdout(io.StringIO()):
        pr = P.siapkan_game(folder)
    hasil = P.file_apk_web(pr)
    if not os.path.exists(hasil):
        hasil = hasil[:-4] + "_belum_ditandatangani.apk"
    assert os.path.exists(hasil), log[-2500:]
    return hasil, log


def isi_mv(root, enkripsi=False):
    sistem = os.urandom(64) if enkripsi else json.dumps({"gameTitle": "Uji", "switches": [""]}).encode()
    tulis(os.path.join(root, "data", "System.json"), sistem)          # data dikunci pembuatnya (dibaca plugin saat main)
    tulis(os.path.join(root, "data", "Map001.json"), os.urandom(40) if enkripsi else b"{}")
    tulis(os.path.join(root, "index.html"), "<!DOCTYPE html><html><head><title>x</title></head><body>"
          "<script src='js/main.js'></script></body></html>")
    tulis(os.path.join(root, "js", "main.js"), "PluginManager.setup($plugins);")
    tulis(os.path.join(root, "js", "plugins.js"), "var $plugins = [];")
    tulis(os.path.join(root, "img", "pictures", "Judul.rpgmvp"), b"RPGMV\0\0\0" + os.urandom(64))


# ---------- 1) MV dengan data & aset terenkripsi: langsung jadi APK, isi file tidak diubah ----------
mv = os.path.join(G, "MVTerkunci")
isi_mv(os.path.join(mv, "www"), enkripsi=True)
lap = P.periksa_porting(mv)
assert lap["putusan"] == "bisa" and lap["jalur"] == "web", lap
apk, log = bangun(mv, "MV Terkunci")
with zipfile.ZipFile(apk) as z:
    for rel in ("data/System.json", "data/Map001.json", "img/pictures/Judul.rpgmvp"):
        assert z.read("assets/www/" + rel) == open(os.path.join(mv, "www", *rel.split("/")), "rb").read(), rel
assert not os.path.exists(os.path.join(P.Proyek(mv).kerja, "teks")), "porting tidak boleh menjalankan Ambil teks"
print("  ok: MV dengan data & gambar terenkripsi diporting apa adanya, tanpa Ambil teks")

# ---------- 2) package.nw yang belum pernah dibongkar ----------
pk = os.path.join(G, "MVPaket")
src = os.path.join(R, "_src_pk")
isi_mv(os.path.join(src, "www"))
tulis(os.path.join(src, "package.json"), '{"main": "www/index.html", "name": "uji"}')
os.makedirs(pk)
with zipfile.ZipFile(os.path.join(pk, "package.nw"), "w") as z:
    for r, _, fs in os.walk(src):
        for f in fs:
            z.write(os.path.join(r, f), os.path.relpath(os.path.join(r, f), src).replace(os.sep, "/"))
tulis(os.path.join(pk, "Game.exe"), b"MZ" + b"\0" * 200)
asli_pk = sidik(os.path.join(pk, "package.nw"))
assert P.intip_kemasan(os.path.join(pk, "package.nw"), "zip") == ("MV", "")
lap = P.periksa_porting(pk)
assert lap["putusan"] == "bisa" and lap["jalur"] == "web" and lap["engine"] == "MV", lap
assert any("tanpa perlu Ambil teks" in x for x in lap["info"]), lap
apk, log = bangun(pk, "MV Paket")
with zipfile.ZipFile(apk) as z:
    nm = z.namelist()
    assert "assets/www/data/System.json" in nm and "assets/www/img/pictures/Judul.rpgmvp" in nm, nm
    assert not any(n.endswith("package.nw") or n.endswith("Game.exe") for n in nm), nm
assert sidik(os.path.join(pk, "package.nw")) == asli_pk
print("  ok: package.nw yang belum dibongkar: periksa 'bisa', dibongkar saat Buat APK, kemasan asli tetap")

# ---------- 3) TyranoScript NW.js satu .exe (zip ditempel di belakang program) ----------
ex = os.path.join(G, "TyranoExe")
src = os.path.join(R, "_src_ty")
tulis(os.path.join(src, "index.html"), "<!DOCTYPE html><html><head><title>t</title></head><body></body></html>")
tulis(os.path.join(src, "package.json"), '{"main": "index.html", "name": "ty"}')
tulis(os.path.join(src, "data", "scenario", "first.ks"), "*start\n[bg storage=a.jpg]\nHalo[p]\n")
tulis(os.path.join(src, "data", "system", "Config.tjs"), ";System.title = Uji Exe;\n;scWidth = 1280;\n;scHeight = 720;\n")
tulis(os.path.join(src, "tyrano", "tyrano.js"), "var TYRANO={};")
zb = io.BytesIO()
with zipfile.ZipFile(zb, "w") as z:
    for r, _, fs in os.walk(src):
        for f in fs:
            z.write(os.path.join(r, f), os.path.relpath(os.path.join(r, f), src).replace(os.sep, "/"))
program = b"MZ" + b"\x90" * 3000
tulis(os.path.join(ex, "UjiGame.exe"), program + zb.getvalue())
tulis(os.path.join(ex, "nw.dll"), b"MZ")
asli_ex = sidik(os.path.join(ex, "UjiGame.exe"))
k = P.cari_kemasan(ex)
assert k and k[1] == "zipexe" and k[0].endswith("UjiGame.exe"), k
assert P.intip_kemasan(*k) == ("TYRANO", "")
lap = P.periksa_porting(ex)
assert lap["putusan"] == "bisa" and lap["engine"] == "TYRANO", lap
apk, log = bangun(ex, "Tyrano Exe")
with zipfile.ZipFile(apk) as z:
    nm = z.namelist()
    assert "assets/www/data/scenario/first.ks" in nm and not any(n.endswith(".exe") for n in nm), nm
assert sidik(os.path.join(ex, "UjiGame.exe")) == asli_ex
# bungkus ulang (dipakai Inject terjemahan): bagian program tetap, zip isi game diganti
salin = os.path.join(R, "salin.exe")
shutil.copy(os.path.join(ex, "UjiGame.exe"), salin)
baru = os.path.join(R, "_baru")
tulis(os.path.join(baru, "index.html"), "<html>baru</html>")
P.bungkus_kemasan(baru, salin, "zipexe")
data = open(salin, "rb").read()
assert data[:len(program)] == program and zipfile.ZipFile(salin).read("index.html") == b"<html>baru</html>"
print("  ok: game NW.js satu .exe dikenali tanpa dibongkar, diporting, .exe asli tetap; bungkus ulang menjaga program")

# ---------- 4) Enigma Virtual Box: tidak dibuka, alasannya jelas ----------
en = os.path.join(G, "Enigma")
tulis(os.path.join(en, "Game.exe"), b"MZ" + b"\0" * 300 + b".enigma1\0\0" + b".enigma2\0\0" + os.urandom(500))
lap = P.periksa_porting(en)
assert lap["putusan"] == "tidak" and any("Enigma Virtual Box" in x for x in lap["alasan"]), lap
print("  ok: .exe Enigma Virtual Box tidak dibuka; alasan dijelaskan")

# ---------- 5) VX Ace dengan Game.rgss3a: lewat pemutar, arsip tidak disentuh ----------
va = os.path.join(G, "VXAceArsip")
tulis(os.path.join(va, "Game.rgss3a"), b"RGSSAD\0\x03" + os.urandom(200))
tulis(os.path.join(va, "Game.exe"), b"MZ")
tulis(os.path.join(va, "Game.ini"), "[Game]\nRTP=RPGVXAce\nScripts=Data\\Scripts.rvdata2\n")
asli_va = sidik(os.path.join(va, "Game.rgss3a"))
lap = P.periksa_porting(va)
assert lap["jalur"] == "pemutar" and lap["putusan"] == "bersyarat", lap
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_porting(va, None, {}) is False
assert os.path.isfile(os.path.join(va, "Game.rgss3a")) and sidik(os.path.join(va, "Game.rgss3a")) == asli_va
print("  ok: VX Ace (Game.rgss3a) dimainkan lewat pemutar; arsip game tidak dibongkar")
print("LULUS")
