"""Uji Kemas APK tanpa Inject: APK tanpa perubahan dikemas ulang apa adanya, file yang diedit sendiri di folder game
(tanpa salinan _asli) ikut dikemas (APK utama dan OBB), file yang hanya tersentuh tanpa beda isi tidak ikut, dan perubahan
dari Inject tetap dipakai seperti biasa. Juga: nama berkas berbahaya (../) di APK tidak ditulis di luar folder game."""
import contextlib
import io
import os
import shutil
import sys
import time
import zipfile

R = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "_kemas_tanpa_inject")
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R)
os.environ["PENERJEMAH_ROOT"], os.environ["PENERJEMAH_TES"] = R, "1"
SINI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(SINI), SINI]
sys.stdin = open(os.devnull)
import penerjemah as P  # noqa: E402
from sim_apk import bungkus as B  # noqa: E402


class Penanda:
    def buatKunci(self, ks, *a):
        open(ks, "wb").write(b"k")
        return ""

    def tandatangani(self, *a):
        return ""


P.muat_pengaturan()
P.PENANDA = P.alat_tanda_tangan.__globals__["PENANDA"] = Penanda()
P.SET.update(verifikasi_pasca_kompilasi=False)


def siapkan(nama):
    apk = os.path.join(R, nama)
    folder = P.folder_untuk_apk(apk)
    shutil.rmtree(folder, ignore_errors=True)
    with contextlib.redirect_stdout(io.StringIO()):
        P.apk_bongkar(apk, folder)
    pr = P.Proyek(folder)
    pr.engine, pr.varian, pr.root = "UJI", "", folder
    return pr, folder


def kemas(pr, nama):
    shutil.rmtree(P.DIR_APK_HASIL, ignore_errors=True)
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        ok = P.aksi_kemas_apk(pr)
    stem = os.path.splitext(nama)[0]
    out = {}
    for r, _, fs in os.walk(P.DIR_APK_HASIL):
        for f in fs:
            if f.startswith(stem + "_") or os.path.relpath(r, P.DIR_APK_HASIL).startswith(stem + "_"):
                out[f] = os.path.join(r, f)
    return ok, out, log.getvalue()


def edit_sendiri(folder, rel, isi, nanti=5):
    """Edit langsung tanpa pr.cadangkan (seperti pengguna mengedit berkas di pengelola file)."""
    p = os.path.join(folder, *rel.split("/"))
    open(p, "wb").write(isi)
    t = time.time() + nanti
    os.utime(p, (t, t))


# ---- 1. APK tunggal tanpa perubahan apa pun: tetap dikemas ulang apa adanya
B.tulis_zip(os.path.join(R, "Satu.apk"), B.inti_apk("libmain.so") + [
    ("assets/www/data/a.json", b'{"a":"Hello"}', 8), ("assets/www/data/b.json", b'{"b":"World"}', 8),
    ("assets/www/img/x.png", b"\x89PNG" * 9, 0)], 16384, True)
pr, f = siapkan("Satu.apk")
ok, out, log = kemas(pr, "Satu.apk")
assert ok and list(out) == ["Satu_kemas_ulang.apk"], (log, out)
assert "dikemas ulang apa adanya" in log, log
m = B.periksa_wadah(os.path.join(R, "Satu.apk"), out["Satu_kemas_ulang.apk"], lambda t: False)
assert not m, m

# ---- 2. Edit sendiri tanpa Inject: ukuran beda, dan ukuran sama tapi isi beda; berkas yang hanya tersentuh tidak ikut
edit_sendiri(f, "www/data/a.json", b'{"a":"Halo, dunia"}')        # ukuran beda
edit_sendiri(f, "www/data/b.json", b'{"b":"Dunia"}')              # ukuran sama, isi beda
p_png = os.path.join(f, "www", "img", "x.png")
t = time.time() + 5
os.utime(p_png, (t, t))                                          # tersentuh, isi sama
ok, out, log = kemas(pr, "Satu.apk")
assert ok and list(out) == ["Satu_id.apk"], (log, out)
assert "2 file yang diubah langsung" in log, log
q = out["Satu_id.apk"]
m = B.periksa_wadah(os.path.join(R, "Satu.apk"), q, lambda t: t in ("assets/www/data/a.json", "assets/www/data/b.json"))
assert not m, m
with zipfile.ZipFile(q) as z:
    assert z.read("assets/www/data/a.json") == b'{"a":"Halo, dunia"}'
    assert z.read("assets/www/data/b.json") == b'{"b":"Dunia"}'

# ---- 3. Perubahan dari Inject (dengan salinan _asli) + edit sendiri di berkas lain: keduanya ikut
pr, f = siapkan("Satu.apk")
p = os.path.join(f, "www", "data", "a.json")
pr.cadangkan(p)
open(p, "wb").write(b'{"a":"Halo (Inject)"}')
edit_sendiri(f, "www/data/b.json", b'{"b":"Sendiri!"}')
ok, out, log = kemas(pr, "Satu.apk")
assert ok and "Satu_id.apk" in out, (log, out)
assert "1 file yang diubah langsung" in log, log
with zipfile.ZipFile(out["Satu_id.apk"]) as z:
    assert z.read("assets/www/data/a.json") == b'{"a":"Halo (Inject)"}'
    assert z.read("assets/www/data/b.json") == b'{"b":"Sendiri!"}'

# ---- 4. XAPK + OBB: edit sendiri berkas yang asalnya dari OBB masuk ke OBB, bukan ke APK
B.tulis_zip(os.path.join(R, "main"), [("Kota/naskah.txt", b"Hello world", 8), ("Kota/musik.ogg", b"OggS" * 9, 0)])
B.tulis_zip(os.path.join(R, "dasar"), B.inti_apk("libmain.so"))
with zipfile.ZipFile(os.path.join(R, "Dua.xapk"), "w") as z:
    for n, src in (("com.sim.kota.apk", "dasar"), ("Android/obb/com.sim.kota/main.7.com.sim.kota.obb", "main")):
        z.write(os.path.join(R, src), n)
pr, f = siapkan("Dua.xapk")
assert os.path.isfile(os.path.join(f, "Kota", "naskah.txt"))
edit_sendiri(f, "Kota/naskah.txt", b"Halo dunia, ini terjemahan")
ok, out, log = kemas(pr, "Dua.xapk")
assert ok and "main.7.com.sim.kota.obb" in out, (log, out)
with zipfile.ZipFile(out["main.7.com.sim.kota.obb"]) as z:
    assert z.read("Kota/naskah.txt") == b"Halo dunia, ini terjemahan"
    assert z.read("Kota/musik.ogg") == b"OggS" * 9

# ---- 5. Nama berbahaya di APK: dilewati, tidak menimpa berkas di luar folder game
with zipfile.ZipFile(os.path.join(R, "Jahat.apk"), "w") as z:
    z.writestr("AndroidManifest.xml", b"x")
    z.writestr("assets/www/index.html", b"<html></html>")
    z.writestr("assets/../../pengaturan_palsu.json", b"{}")
    z.writestr("assets//abs.txt", b"x")
pr, f = siapkan("Jahat.apk")
assert not os.path.exists(os.path.join(R, "pengaturan_palsu.json"))
assert os.path.isfile(os.path.join(f, "www", "index.html"))

print("LULUS tes_kemas_tanpa_inject")
