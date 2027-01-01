"""Uji kemas ulang APK dan paket PC (cepat, tanpa apksigner): nama non-Latin, .so rata 16 KB, file baru tanpa kompresi, APK pecahan, OBB,
OBB di dalam APK, OBB berupa PCK, tanda OBB Unity, salinan yang sama di beberapa bagian, dan asar dengan berkas di luar arsip.
Simulasi lengkapnya: tests/sim_kemas.py (butuh apksigner, zipalign, dan alat pembuat game)."""
import contextlib
import io
import json
import os
import shutil
import struct
import sys
import tracemalloc
import zipfile

R = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "_kemas_apk")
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


def alur(nama, ubah, godot_pad=None):
    """bongkar -> ubah(folder) -> kemas; -> ({nama hasil: path}, log)"""
    apk = os.path.join(R, nama)
    folder = P.folder_untuk_apk(apk)
    P.apk_bongkar(apk, folder)
    pr = P.Proyek(folder)
    pr.engine, pr.varian, pr.root = "UJI", "", folder
    ubah(pr, folder)
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        ok = P.aksi_kemas_apk(pr)
    out = {}
    stem = os.path.splitext(nama)[0]
    for r, _, fs in os.walk(P.DIR_APK_HASIL):
        for f in fs:
            if os.path.relpath(os.path.join(r, f), P.DIR_APK_HASIL).startswith(stem + "_"):
                p = os.path.join(r, f)
                if f.endswith(".apks"):
                    with zipfile.ZipFile(p) as z:
                        z.extractall(p + "_isi")
                        out.update({n: os.path.join(p + "_isi", n) for n in z.namelist()})
                else:
                    out[f] = p
    return ok, out, log.getvalue()


def ganti(pr, folder, rel, isi):
    p = os.path.join(folder, *rel.split("/"))
    pr.cadangkan(p)
    open(p, "wb").write(isi)


def baru(pr, folder, rel, isi):
    p = os.path.join(folder, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(isi)
    pr.catat_baru(p)


# ---- 1. APK tunggal: nama Jepang tanpa tanda UTF-8, .so 16 KB
gbr = "assets/www/img/背景_夜.png"
B.tulis_zip(os.path.join(R, "Satu.apk"), B.inti_apk("libmain.so") + [("assets/www/data/a.json", b'{"a":"Hello"}', 8), (gbr, b"\x89PNG" * 9, 0), ("assets/www/music.ogg", b"OggS" * 9, 0)], 16384, True)


def ubah1(pr, f):
    assert os.path.isfile(os.path.join(f, "www", "img", "背景_夜.png")), "nama Jepang harus terbongkar benar"
    ganti(pr, f, "www/data/a.json", b'{"a":"Halo"}')


ok, out, log = alur("Satu.apk", ubah1)
assert ok and len(out) == 1, log
q = next(iter(out.values()))
m = B.periksa_wadah(os.path.join(R, "Satu.apk"), q, lambda t: t == "assets/www/data/a.json")
assert not m, m
with zipfile.ZipFile(q) as z:
    assert z.read("assets/www/data/a.json") == b'{"a":"Halo"}' and gbr in z.namelist()

# ---- 2. OBB: paket patch baru harus tanpa kompresi; OBB yang tidak berubah tetap ikut; .ucas besar tetap di OBB
paks = "Kota/Content/Paks/Kota-Android"
ucas = os.urandom(9 << 20)
B.tulis_zip(os.path.join(R, "main"), [(paks + ".pak", b"pak" * 99, 0), (paks + ".utoc", b"toc" * 99, 0), (paks + ".ucas", ucas, 0)])
B.tulis_zip(os.path.join(R, "patch"), [("Kota/Content/Movies/a.mp4", b"film" * 99, 0)])
B.tulis_zip(os.path.join(R, "dasar"), B.inti_apk("libUE4.so"))
with zipfile.ZipFile(os.path.join(R, "Dua.xapk"), "w") as z:
    for n, p in (("com.sim.kota.apk", "dasar"), ("Android/obb/com.sim.kota/main.7.com.sim.kota.obb", "main"), ("Android/obb/com.sim.kota/patch.7.com.sim.kota.obb", "patch")):
        z.write(os.path.join(R, p), n)


def ubah2(pr, f):
    assert os.path.isfile(os.path.join(f, *(paks + ".utoc").split("/"))) and os.path.isfile(os.path.join(f, *(paks + ".ucas.octref").split("/")))
    pr.folder = f
    j = P._ue_buka(pr, os.path.join(f, *(paks + ".ucas.octref").split("/")))
    assert j.baca(5 << 20, 64) == ucas[5 << 20:(5 << 20) + 64]
    j.tutup()
    for e in (".pak", ".utoc", ".ucas"):
        baru(pr, f, paks + "_OCT_P" + e, b"patch" * 50)


ok, out, log = alur("Dua.xapk", ubah2)
assert ok and {"main.7.com.sim.kota.obb", "patch.7.com.sim.kota.obb"} <= set(out), (log, out)
m = B.periksa_wadah(os.path.join(R, "main"), out["main.7.com.sim.kota.obb"], lambda t: "_OCT_P" in t, False)
assert not m, m
assert open(out["patch.7.com.sim.kota.obb"], "rb").read() == open(os.path.join(R, "patch"), "rb").read()

# ---- 3. OBB di dalam APK (assets/main.obb.png)
B.tulis_zip(os.path.join(R, "Tiga.apk"), B.inti_apk("libUE4.so") + [("assets/main.obb.png", os.path.join(R, "main"), 0), ("assets/UE4CommandLine.txt", b"../../../Kota/Kota.uproject", 8)])
h = P.apk_cek(os.path.join(R, "Tiga.apk"))
assert h["engine"] == "UNREAL" and h["status"] == "mungkin" and not h["obb"], h
ok, out, log = alur("Tiga.apk", lambda pr, f: baru(pr, f, paks + "_OCT_P.pak", b"patch" * 50))
assert ok, log
m = B.periksa_wadah(os.path.join(R, "Tiga.apk"), next(iter(out.values())), lambda t: t == "assets/main.obb.png")
assert not m, m
with zipfile.ZipFile(next(iter(out.values()))) as z, zipfile.ZipFile(io.BytesIO(z.read("assets/main.obb.png"))) as z2:
    assert z.getinfo("assets/main.obb.png").compress_type == 0 and z2.getinfo(paks + "_OCT_P.pak").compress_type == 0 and z2.read(paks + ".ucas") == ucas

# ---- 4. Unity + OBB: tanda OBB di settings.xml ikut berubah
B.tulis_zip(os.path.join(R, "uobb"), [("assets/bin/Data/level1", b"level" * 50000, 8), ("assets/bin/Data/x.resS", b"r" * 400, 0)])
xml = f'<settings><bool name="useObb">True</bool><bool name="{B.md5_unity(os.path.join(R, "uobb"))}">True</bool></settings>'
B.tulis_zip(os.path.join(R, "uapk"), B.inti_apk("libunity.so") + [("assets/bin/Data/settings.xml", xml.encode(), 8), ("assets/bin/Data/globalgamemanagers", b"ggm", 8)])
with zipfile.ZipFile(os.path.join(R, "Empat.xapk"), "w") as z:
    z.write(os.path.join(R, "uapk"), "com.sim.kota.apk")
    z.write(os.path.join(R, "uobb"), "Android/obb/com.sim.kota/main.7.com.sim.kota.obb")
ok, out, log = alur("Empat.xapk", lambda pr, f: ganti(pr, f, "bin/Data/level1", b"terjemahan" * 40000))
assert ok, log
with zipfile.ZipFile(next(p for n, p in out.items() if n.endswith(".apk"))) as z:
    assert B.md5_unity(out["main.7.com.sim.kota.obb"]).encode() in z.read("assets/bin/Data/settings.xml")
shutil.copy(os.path.join(R, "uapk"), os.path.join(R, "UapkSaja.apk"))
assert any("OBB" in x for x in P.apk_cek(os.path.join(R, "UapkSaja.apk"))["catatan"]), "APK Unity tanpa OBB harus diperingatkan"

# ---- 5. APK pecahan: salinan yang sama ikut diganti, standalone tidak ikut, APK dasar saja diperingatkan
aset = [("assets/www/data/a.json", b'{"a":"Hello"}', 8)]
B.tulis_zip(os.path.join(R, "b1"), B.inti_apk(None, wajib_split=True) + aset)
B.tulis_zip(os.path.join(R, "b2"), [e for e in B.inti_apk(None, split="config.xhdpi") if e[0] != "resources.arsc"] + aset)
with zipfile.ZipFile(os.path.join(R, "Lima.apks"), "w") as z:
    z.write(os.path.join(R, "b1"), "splits/base-master.apk")
    z.write(os.path.join(R, "b2"), "splits/base-xhdpi.apk")
    z.write(os.path.join(R, "b1"), "standalones/standalone-x.apk")
ok, out, log = alur("Lima.apks", lambda pr, f: ganti(pr, f, "www/data/a.json", b'{"a":"Halo"}'))
assert ok and set(out) == {"base-master.apk", "base-xhdpi.apk"}, (out, log)
for p in out.values():
    with zipfile.ZipFile(p) as z:
        assert z.read("assets/www/data/a.json") == b'{"a":"Halo"}'
shutil.copy(os.path.join(R, "b1"), os.path.join(R, "Dasar.apk"))
assert any("split APK" in x for x in P.apk_cek(os.path.join(R, "Dasar.apk"))["catatan"])

# ---- 6. Godot: OBB = PCK mentah
pck = P.GD_MAGIC + struct.pack("<4I", 1, 3, 5, 0) + bytes(64) + struct.pack("<I", 0)
B.tulis_zip(os.path.join(R, "gapk"), B.inti_apk("libgodot_android.so"))
with zipfile.ZipFile(os.path.join(R, "Enam.xapk"), "w") as z:
    z.write(os.path.join(R, "gapk"), "com.sim.kota.apk")
    z.writestr("Android/obb/com.sim.kota/main.7.com.sim.kota.obb", pck)
assert P.apk_cek(os.path.join(R, "Enam.xapk"))["status"] == "bisa"
ok, out, log = alur("Enam.xapk", lambda pr, f: ganti(pr, f, "main.7.com.sim.kota.obb", pck + b"terjemahan"))
assert ok and open(out["main.7.com.sim.kota.obb"], "rb").read() == pck + b"terjemahan", log

# ---- 7. isi yang berubah tanpa sebab ketahuan; entri besar tidak dimuat ke memori
with zipfile.ZipFile(os.path.join(R, "main")) as z:
    B.tulis_zip(os.path.join(R, "rusak"), [(paks + ".pak", b"lain", 0), (paks + ".utoc", b"toc" * 99, 0)])
    assert P._beda_kemas(z, os.path.join(R, "rusak"), {paks + ".pak"}) == [paks + ".ucas"]
    tracemalloc.start()
    P.zip_tulis_rapi(os.path.join(R, "salin"), P._bangun_wadah(z, {}, {}, buang_tanda=False))
    puncak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert puncak < 4 << 20, puncak

# ---- 8. app.asar: berkas di luar arsip, tautan, tanda jalan, integritas
d = os.path.join(R, "asar")
os.makedirs(os.path.join(d, "data"))
open(os.path.join(d, "data", "a.json"), "wb").write(b"baru sekali")
open(os.path.join(d, "alat.sh"), "wb").write(b"#!")
j = json.dumps({"files": {"data": {"files": {"a.json": {"size": 4, "offset": "0", "integrity": {"algorithm": "SHA256", "hash": "x", "blockSize": 4194304, "blocks": ["x"]}}}},
                          "alat.sh": {"size": 2, "offset": "4", "executable": True}, "t": {"link": "alat.sh"},
                          "node_modules": {"files": {"m.node": {"size": 5, "unpacked": True}}}}}).encode()
pad = -len(j) % 4
p = os.path.join(R, "app.asar")
open(p, "wb").write(struct.pack("<IIII", 4, 8 + len(j) + pad, 4 + len(j) + pad, len(j)) + j + bytes(pad) + b"lama#!")
P.buka_asar(p, os.path.join(R, "asar_buka"))
assert sorted(os.listdir(os.path.join(R, "asar_buka"))) == ["alat.sh", "data"]
P.buat_asar(d, p)
b = open(p, "rb").read()
n = struct.unpack_from("<I", b, 12)[0]
t = json.loads(b[16:16 + n])["files"]
import hashlib  # noqa: E402
assert t["node_modules"]["files"]["m.node"].get("unpacked") and t["t"] == {"link": "alat.sh"} and t["alat.sh"]["executable"] is True
assert t["data"]["files"]["a.json"]["integrity"]["hash"] == hashlib.sha256(b"baru sekali").hexdigest()
# ---- 9. hasil Inject dengan ukuran dan detik yang sama dengan aslinya tetap dikenali sebagai berubah
a, b = os.path.join(R, "wkt_a"), os.path.join(R, "wkt_b")
for f, isi in ((a, b"isi lama"), (b, b"isi baru")):
    open(f, "wb").write(isi)
os.utime(a, ns=(1_700_000_000_100_000_000,) * 2)
os.utime(b, ns=(1_700_000_000_900_000_000,) * 2)
assert not P._sama_file(a, b)
for f in (a, b):                                        # penyimpanan yang hanya mencatat detik bulat
    os.utime(f, ns=(1_700_000_000_000_000_000,) * 2)
assert not P._sama_file(a, b)
shutil.copy2(a, b)
assert P._sama_file(a, b)
# ---- 10. RPG Maker XP/VX/Ace: file terjemahan ditulis ke dalam arsip Game.rgss3a / .rgss2a, isi lain tetap
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "sim_lain"))
import bangun_lain as BL  # noqa: E402
for versi, eks in ((3, ".rvdata2"), (1, ".rvdata")):
    g = os.path.join(R, f"rgss{versi}")
    isi = {"Data/Map001" + eks: b"peta lama " * 9, "Data/System" + eks: b"sistem", "Graphics/Pictures/cg.png": os.urandom(70001), "Data/Items" + eks: b""}
    for rel, b in isi.items():
        os.makedirs(os.path.dirname(os.path.join(g, rel)), exist_ok=True)
        open(os.path.join(g, rel), "wb").write(b)
    BL.rgss_arsip(g, versi)
    nm = os.listdir(g)[0]
    baru = os.path.join(R, "peta_baru")
    open(baru, "wb").write(b"peta yang jauh lebih panjang " * 5000 + b"x")
    P.tulis_rgss_arsip(os.path.join(g, nm), os.path.join(R, nm), {"Data\\Map001" + eks: baru})
    os.replace(os.path.join(R, nm), os.path.join(g, nm))
    lepas = os.path.join(R, f"rgss{versi}_buka")
    P.buka_rgss_arsip(os.path.join(g, nm), lepas)
    BL.rgss_arsip_buka(g)
    for rel, b in isi.items():
        mau = open(baru, "rb").read() if "Map001" in rel else b
        assert open(os.path.join(g, rel), "rb").read() == mau == open(os.path.join(lepas, rel), "rb").read(), (versi, rel)
print("LULUS tes_kemas_apk")
