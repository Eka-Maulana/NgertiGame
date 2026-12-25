"""Uji core/project_packer dengan proyek dummy buatan sendiri: RPG Maker MV, MZ (termasuk subfolder www/),
Godot (godotpcktool tiruan) dan proyek loose.
Pakai: python tests/tes_project_packer.py <folder_kerja>"""
import json, os, shutil, stat, sys, tempfile, zipfile
R = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="tes_packer_"))
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core.project_packer as PP
from core.project_packer import pack, build_manifest, PackError, rpgmaker

KEY = "0123456789abcdef0123456789abcdef"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + bytes(range(40))
OGG = b"OggS" + bytes(range(60))
M4A = b"\x00\x00\x00\x20ftypM4A " + bytes(range(30))


def tulis(p, isi):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb" if isinstance(isi, bytes) else "w") as f:
        f.write(isi)


def proyek_rpgm(nama, mz=False, key=KEY, akar_www=False):
    d = os.path.join(R, nama)
    b = os.path.join(d, "www") if akar_www else d
    sysj = {"gameTitle": "Proyek Uji", "hasEncryptedImages": False, "hasEncryptedAudio": False}
    if key:
        sysj["encryptionKey"] = key
    tulis(os.path.join(b, "data", "System.json"), json.dumps(sysj))
    tulis(os.path.join(b, "data", "Map001.json"), "{}")
    tulis(os.path.join(b, "js", "rmmz_core.js" if mz else "rpg_core.js"), "// inti")
    tulis(os.path.join(b, "index.html"), "<html></html>")
    tulis(os.path.join(b, "img", "pictures", "Gambar.png"), PNG)
    tulis(os.path.join(b, "img", "system", "Window.png"), PNG[:10])  # file pendek (< 16 byte)
    tulis(os.path.join(b, "audio", "bgm", "Lagu.ogg"), OGG)
    tulis(os.path.join(b, "audio", "se", "Efek.m4a"), M4A)
    tulis(os.path.join(b, "icon", "icon.png"), PNG)                  # di luar img/: tidak dienkripsi
    tulis(os.path.join(b, "save", "file1.rpgsave"), "simpanan")      # tidak ikut
    tulis(os.path.join(d, "game.rmmzproject" if mz else "Game.rpgproject"), "RPGMV 1.6.2")  # tidak ikut
    tulis(os.path.join(d, ".git", "HEAD"), "ref: refs/heads/main")  # tidak ikut
    if akar_www:
        tulis(os.path.join(d, "package.json"), '{"main": "www/index.html"}')
    return d


def isi_dir(d):
    hasil = {}
    for a, _, fs in os.walk(d):
        for n in fs:
            p = os.path.join(a, n)
            hasil[os.path.relpath(p, d)] = open(p, "rb").read()
    return hasil


def cek_terenkripsi(data, asli, key_hex):
    """Cocokkan hasil dengan rumus format: kepala RPGMV + 16 byte pertama XOR key."""
    key = bytes.fromhex(key_hex)
    assert data[:16] == rpgmaker.HEADER, data[:16]
    isi = data[16:]
    assert len(isi) == len(asli)
    n = min(16, len(asli))
    assert bytes(a ^ k for a, k in zip(asli[:n], key[:n])) == isi[:n]
    assert isi[n:] == asli[n:]


# 0. Tidak ada fungsi dekripsi/pembongkar yang diekspor
import core.project_packer.rpgmaker as RM, core.project_packer.godot as GD, core.project_packer.manifest as MF
import core.project_packer.pck_writer as PW, core.project_packer.apk_finalize as AFN
for mod in (PP, RM, GD, MF, PW, AFN):
    for nama in dir(mod):
        assert "decrypt" not in nama.lower() and "unpack" not in nama.lower() and "extract" not in nama.lower(), nama

# 1. RPG Maker MV: manifest
mv = proyek_rpgm("ProyekMV")
sebelum = isi_dir(mv)
man = build_manifest(mv)
assert man.engine == PP.ENGINE_MV and man.title == "Proyek Uji" and man.has_encryption_key
jalur = {f.path: f for f in man.files}
assert "save/file1.rpgsave" not in jalur and "Game.rpgproject" not in jalur and ".git/HEAD" not in jalur, jalur
assert jalur["img/pictures/Gambar.png"].action == "encrypt"
assert jalur["audio/bgm/Lagu.ogg"].action == "encrypt" and jalur["audio/se/Efek.m4a"].action == "encrypt"
assert jalur["icon/icon.png"].action == "copy" and jalur["data/Map001.json"].action == "copy"
assert len(jalur["index.html"].sha256) == 64
json.loads(man.to_json())

# 2. RPG Maker MV: pack ke zip
out = os.path.join(R, "dist", "mv.zip")
hasil = pack(mv, out)
assert isinstance(hasil, PP.Manifest) and hasil.output_path == out
assert hasil.summary["encrypted_images"] == 2 and hasil.summary["encrypted_audio"] == 2, hasil.summary
z = zipfile.ZipFile(out)
nama = set(z.namelist())
for n in ("img/pictures/Gambar.rpgmvp", "img/system/Window.rpgmvp", "audio/bgm/Lagu.rpgmvo",
          "audio/se/Efek.rpgmvm", "icon/icon.png", "data/System.json", "js/rpg_core.js", "index.html"):
    assert n in nama, (n, nama)
for n in ("img/pictures/Gambar.png", "audio/bgm/Lagu.ogg", "save/file1.rpgsave", "Game.rpgproject", ".git/HEAD"):
    assert n not in nama, n
cek_terenkripsi(z.read("img/pictures/Gambar.rpgmvp"), PNG, KEY)
cek_terenkripsi(z.read("img/system/Window.rpgmvp"), PNG[:10], KEY)
cek_terenkripsi(z.read("audio/bgm/Lagu.rpgmvo"), OGG, KEY)
cek_terenkripsi(z.read("audio/se/Efek.rpgmvm"), M4A, KEY)
sj = json.loads(z.read("data/System.json"))
assert sj["hasEncryptedImages"] is True and sj["hasEncryptedAudio"] is True and sj["encryptionKey"] == KEY
assert z.read("icon/icon.png") == PNG
z.close()
assert isi_dir(mv) == sebelum, "proyek sumber berubah"

# 3. Hanya gambar dienkripsi, keluaran folder, folder akar di zip
out_dir = os.path.join(R, "dist", "mv_folder")
pack(mv, out_dir, {"encrypt_audio": False, "output_format": "folder"})
assert os.path.isfile(os.path.join(out_dir, "img", "pictures", "Gambar.rpgmvp"))
assert open(os.path.join(out_dir, "audio", "bgm", "Lagu.ogg"), "rb").read() == OGG
sj = json.load(open(os.path.join(out_dir, "data", "System.json")))
assert sj["hasEncryptedImages"] is True and sj["hasEncryptedAudio"] is False
out_root = os.path.join(R, "dist", "mv_root.zip")
pack(mv, out_root, PP.PackOptions(root_folder="ProyekMV"))
assert "ProyekMV/data/System.json" in zipfile.ZipFile(out_root).namelist()

# 4. MZ: ekstensi gaya MZ secara bawaan, gaya MV bila diminta
mz = proyek_rpgm("ProyekMZ", mz=True)
assert build_manifest(mz).engine == PP.ENGINE_MZ
out = os.path.join(R, "dist", "mz.zip")
pack(mz, out)
nama = set(zipfile.ZipFile(out).namelist())
assert {"img/pictures/Gambar.png_", "audio/bgm/Lagu.ogg_", "audio/se/Efek.m4a_"} <= nama, nama
out = os.path.join(R, "dist", "mz_mv.zip")
pack(mz, out, {"encrypted_ext_style": "mv"})
nama = set(zipfile.ZipFile(out).namelist())
assert {"img/pictures/Gambar.rpgmvp", "audio/bgm/Lagu.rpgmvo", "audio/se/Efek.rpgmvm"} <= nama, nama

# 5. Proyek MV dengan subfolder www/ (package.json di akar ikut)
www = proyek_rpgm("ProyekWWW", akar_www=True)
out = os.path.join(R, "dist", "www.zip")
hasil = pack(www, out)
nama = set(zipfile.ZipFile(out).namelist())
assert {"package.json", "www/img/pictures/Gambar.rpgmvp", "www/data/System.json"} <= nama, nama
assert "www/save/file1.rpgsave" not in nama

# 6. Tanpa encryptionKey: galat, kecuali generate_key
tanpa = proyek_rpgm("ProyekTanpaKey", key=None)
try:
    pack(tanpa, os.path.join(R, "dist", "tanpa.zip"))
    raise AssertionError("seharusnya galat tanpa key")
except PackError:
    pass
assert not os.path.exists(os.path.join(R, "dist", "tanpa.zip"))
assert not [n for n in os.listdir(os.path.join(R, "dist")) if n.startswith(".pack_")], "file sementara tertinggal"
hasil = pack(tanpa, os.path.join(R, "dist", "tanpa.zip"), {"generate_key": True})
assert hasil.summary["key_generated"] is True
z = zipfile.ZipFile(os.path.join(R, "dist", "tanpa.zip"))
k_baru = json.loads(z.read("data/System.json"))["encryptionKey"]
assert len(k_baru) == 32
cek_terenkripsi(z.read("img/pictures/Gambar.rpgmvp"), PNG, k_baru)
assert "encryptionKey" not in json.load(open(os.path.join(tanpa, "data", "System.json"))), "sumber tidak boleh diubah"
# key rusak
rusak = proyek_rpgm("ProyekKeyRusak", key="bukan-hex")
try:
    pack(rusak, os.path.join(R, "dist", "rusak.zip"))
    raise AssertionError("seharusnya galat key rusak")
except PackError:
    pass

# 7. Aset yang sudah berformat terenkripsi di proyek disalin apa adanya (tidak dibuka)
tulis(os.path.join(mv, "img", "faces", "Lama.rpgmvp"), b"isi-apa-adanya")
nama_z = os.path.join(R, "dist", "mv2.zip")
pack(mv, nama_z)
assert zipfile.ZipFile(nama_z).read("img/faces/Lama.rpgmvp") == b"isi-apa-adanya"
# nama bentrok (Gambar.png dan Gambar.rpgmvp sekaligus) -> galat, tanpa file setengah jadi
tulis(os.path.join(mv, "img", "pictures", "Gambar.rpgmvp"), b"x")
try:
    pack(mv, os.path.join(R, "dist", "bentrok.zip"))
    raise AssertionError("seharusnya galat nama bentrok")
except FileExistsError:
    pass
assert not os.path.exists(os.path.join(R, "dist", "bentrok.zip"))
os.remove(os.path.join(mv, "img", "pictures", "Gambar.rpgmvp"))

# 8. Keluaran di dalam folder proyek ditolak
try:
    pack(mv, os.path.join(mv, "dist.zip"))
    raise AssertionError("seharusnya ditolak")
except PackError:
    pass

# 9. Proyek loose
lo = os.path.join(R, "ProyekLoose")
tulis(os.path.join(lo, "main.py"), "print('halo')")
tulis(os.path.join(lo, "aset", "gambar.png"), PNG)
tulis(os.path.join(lo, ".git", "config"), "x")
tulis(os.path.join(lo, ".env"), "RAHASIA=1")
tulis(os.path.join(lo, "build", "tmp.o"), "o")
man = build_manifest(lo)
assert man.engine == PP.ENGINE_LOOSE
out = os.path.join(R, "dist", "loose.zip")
pack(lo, out, {"exclude": ["build", "build/*"]})
z = zipfile.ZipFile(out)
assert sorted(z.namelist()) == ["aset/gambar.png", "main.py"], z.namelist()
assert z.read("aset/gambar.png") == PNG
pack(lo, os.path.join(R, "dist", "loose_hidden.zip"), {"include_hidden": True})
assert ".env" in zipfile.ZipFile(os.path.join(R, "dist", "loose_hidden.zip")).namelist()
try:
    PP.PackOptions.from_any({"tidak_ada": 1})
    raise AssertionError("pilihan asing seharusnya ditolak")
except ValueError:
    pass

# 10. Godot dengan godotpcktool tiruan
gd = os.path.join(R, "ProyekGodot")
tulis(os.path.join(gd, "project.godot"),
      'config_version=5\n[application]\nconfig/name="Uji"\nconfig/features=PackedStringArray("4.2", "Mobile")\n')
tulis(os.path.join(gd, "main.tscn"), "[gd_scene]")
tulis(os.path.join(gd, "icon.svg"), "<svg/>")
tulis(os.path.join(gd, ".godot", "imported", "icon.svg-x.ctex"), "ctex")
tulis(os.path.join(gd, ".godot", "editor", "cache.cfg"), "editor")
tulis(os.path.join(gd, "export_presets.cfg"), "rahasia export")
man = build_manifest(gd)
assert man.engine == PP.ENGINE_GODOT and man.godot_version == "4.2.0", (man.engine, man.godot_version)
jalur = {f.path for f in man.files}
assert ".godot/imported/icon.svg-x.ctex" in jalur and ".godot/editor/cache.cfg" not in jalur, jalur
assert "export_presets.cfg" not in jalur

alat_dir = os.path.join(R, "_alat")
os.makedirs(alat_dir)
catatan = os.path.join(R, "_alat", "panggilan.json")
palsu = os.path.join(alat_dir, "godotpcktool")
tulis(palsu, """#!%s
import json, os, sys
a = sys.argv[1:]
if a == ["--help"]:
    print("usage: godotpcktool --pack P --action add --file F --encryption-key KEY")
    sys.exit(0)
pck = a[a.index("--pack") + 1]
src = a[a.index("--file") + 1]
isi = sorted(os.path.relpath(os.path.join(r, n), src).replace(os.sep, "/") for r, _, fs in os.walk(src) for n in fs)
json.dump({"args": a, "files": isi}, open(%r, "w"))
open(pck, "wb").write(b"GDPC")
print("Added %%d files" %% len(isi))
""" % (sys.executable, catatan))
os.chmod(palsu, os.stat(palsu).st_mode | stat.S_IXUSR)
out = os.path.join(R, "dist", "game.pck")
hasil = pack(gd, out, {"godotpcktool": palsu})
assert open(out, "rb").read() == b"GDPC" and hasil.summary["encrypted"] is False
c = json.load(open(catatan))
a = c["args"]
assert a[a.index("--action") + 1] == "add" and a[a.index("--set-godot-version") + 1] == "4.2.0", a
assert "--encryption-key" not in a
assert c["files"] == [".godot/imported/icon.svg-x.ctex", "icon.svg", "main.tscn", "project.godot"], c["files"]
assert not [n for n in os.listdir(os.path.join(R, "dist")) if n.startswith((".pck_isi_", ".pack_"))]
# dengan key milik proyek
GKEY = "ab" * 32
hasil = pack(gd, out, {"godotpcktool": palsu, "encryption_key": GKEY, "godot_version": "4.3.0"})
a = json.load(open(catatan))["args"]
assert a[a.index("--encryption-key") + 1] == GKEY and a[a.index("--set-godot-version") + 1] == "4.3.0"
assert hasil.summary["encrypted"] is True and GKEY not in hasil.summary["tool_log"]
# key dari file config milik proyek (tidak ikut terkemas) dan dari variabel lingkungan
tulis(os.path.join(gd, "config", "kunci_pck.txt"), GKEY.upper() + "\n")
hasil = pack(gd, out, {"godotpcktool": palsu, "encryption_key_file": "config/kunci_pck.txt"})
c = json.load(open(catatan))
assert c["args"][c["args"].index("--encryption-key") + 1] == GKEY and "config/kunci_pck.txt" not in c["files"], c
os.remove(os.path.join(gd, "config", "kunci_pck.txt"))
for salah in ({"godotpcktool": palsu, "encryption_key": "pendek"},
              {"godotpcktool": palsu, "encryption_key_file": "tidak/ada.txt"},
              {"godotpcktool": palsu, "encryption_key": GKEY, "godot_key_flag": "--flag-yang-tidak-ada"},
              {"godotpcktool": os.path.join(alat_dir, "tidak-ada"), "godot_writer": "tool"},
              {"godotpcktool": os.path.join(alat_dir, "tidak-ada"), "encryption_key": GKEY},
              {"godot_writer": "lain"}):
    try:
        pack(gd, os.path.join(R, "dist", "gagal.pck"), salah)
        raise AssertionError("seharusnya galat: %r" % salah)
    except PackError:
        pass
assert not os.path.exists(os.path.join(R, "dist", "gagal.pck"))


# 10b. Penulis .pck bawaan (godotpcktool tidak ada) -> .pck polos; dibaca balik dengan pembaca kecil di tes ini
def baca_pck_uji(path):
    import hashlib, struct
    d = open(path, "rb").read()
    magic, fmt, ma, mi, pa = struct.unpack_from("<5I", d, 0)
    assert magic == 0x43504447
    o = 20
    base = 0
    if fmt == 2:
        flags, base = struct.unpack_from("<IQ", d, o)
        assert flags == 0
        o += 12
    o += 64
    (n,) = struct.unpack_from("<I", d, o)
    o += 4
    isi = {}
    for _ in range(n):
        (ln,) = struct.unpack_from("<I", d, o)
        o += 4
        nama = d[o:o + ln].rstrip(b"\0").decode()
        o += ln
        ofs, uk = struct.unpack_from("<QQ", d, o)
        o += 16
        md5 = d[o:o + 16]
        o += 16
        if fmt == 2:
            (ff,) = struct.unpack_from("<I", d, o)
            o += 4
            assert ff == 0
        mulai = base + ofs
        assert mulai % 32 == 0
        data = d[mulai:mulai + uk]
        assert hashlib.md5(data).digest() == md5, nama
        isi[nama] = data
    return fmt, (ma, mi, pa), isi


out = os.path.join(R, "dist", "bawaan.pck")
hasil = pack(gd, out, {"godotpcktool": os.path.join(alat_dir, "tidak-ada")})
assert hasil.summary["writer"] == "builtin" and hasil.summary["encrypted"] is False, hasil.summary
fmt, versi, isi = baca_pck_uji(out)
assert fmt == 2 and versi == (4, 2, 0), (fmt, versi)
assert sorted(isi) == ["res://.godot/imported/icon.svg-x.ctex", "res://icon.svg", "res://main.tscn",
                       "res://project.godot"], sorted(isi)
assert isi["res://main.tscn"] == b"[gd_scene]"
gd3 = os.path.join(R, "ProyekGodot3")
tulis(os.path.join(gd3, "project.godot"), 'config_version=4\n[application]\nconfig/name="Lama"\n')
tulis(os.path.join(gd3, "Main.tscn"), "[gd_scene format=2]")
pack(gd3, os.path.join(R, "dist", "g3.pck"), {"godot_writer": "builtin"})
fmt, versi, isi = baca_pck_uji(os.path.join(R, "dist", "g3.pck"))
assert fmt == 1 and versi == (3, 5, 0) and isi["res://Main.tscn"] == b"[gd_scene format=2]"
tulis(os.path.join(R, "GodotTanpaVersi", "project.godot"), "[application]\n")
try:
    pack(os.path.join(R, "GodotTanpaVersi"), os.path.join(R, "dist", "x.pck"), {"godot_writer": "builtin"})
    raise AssertionError("tanpa versi seharusnya galat")
except PackError:
    pass
pack(os.path.join(R, "GodotTanpaVersi"), os.path.join(R, "dist", "x.pck"),
     {"godot_writer": "builtin", "godot_version": "4.3"})
assert baca_pck_uji(os.path.join(R, "dist", "x.pck"))[1] == (4, 3, 0)

# 10c. APK milik sendiri: folder APK dibongkar -> rata zipalign + tanda tangan (penanda tiruan seperti apksig)
import struct
from core.project_packer import apk_finalize as AF
ak = os.path.join(R, "ApkSaya")
tulis(os.path.join(ak, "AndroidManifest.xml"), b"\x03\x00\x08\x00manifest-biner")
tulis(os.path.join(ak, "classes.dex"), b"dex\n035\0" + bytes(200))
tulis(os.path.join(ak, "resources.arsc"), b"\x02\x00\x0c\x00" + bytes(37))
tulis(os.path.join(ak, "lib", "arm64-v8a", "libgame.so"), b"\x7fELF" + bytes(5000))
tulis(os.path.join(ak, "assets", "www", "img", "a.png"), PNG)
tulis(os.path.join(ak, "res", "raw", "teks.txt"), "halo " * 200)
tulis(os.path.join(ak, "META-INF", "MANIFEST.MF"), "Manifest-Version: 1.0")
tulis(os.path.join(ak, "META-INF", "CERT.SF"), "lama")
tulis(os.path.join(ak, "META-INF", "CERT.RSA"), b"lama")
tulis(os.path.join(ak, "META-INF", "services", "x.y"), "tetap")
man = build_manifest(ak)
assert man.engine == PP.ENGINE_APK
jalur = {f.path for f in man.files}
assert "META-INF/CERT.RSA" not in jalur and "META-INF/MANIFEST.MF" not in jalur and "META-INF/services/x.y" in jalur


class PenandaTiruan:
    def __init__(self):
        self.panggil = []

    def tandatangani(self, apk, ks, sandi, alias, v1):
        self.panggil.append((ks, sandi, alias, v1, AF.check_alignment(apk)))
        with open(apk, "ab"):
            pass
        return ""


ks = os.path.join(R, "kunci", "saya.p12")
tulis(ks, b"keystore-tiruan")
pen = PenandaTiruan()
out = os.path.join(R, "dist", "saya.apk")
try:
    pack(ak, out)
    raise AssertionError("tanpa keystore seharusnya galat")
except PackError:
    pass
hasil = pack(ak, out, {"keystore": ks, "key_alias": "milikku", "keystore_password": "rahasia", "signer": pen})
assert hasil.summary["signed"] and hasil.summary["aligned"] and hasil.summary["output_format"] == "apk"
assert pen.panggil == [(ks, "rahasia", "milikku", False, [])], pen.panggil
z = zipfile.ZipFile(out)
assert z.testzip() is None
nama = z.namelist()
assert nama[:2] == ["AndroidManifest.xml", "resources.arsc"], nama
assert not any(n.upper().startswith("META-INF/CERT") or n == "META-INF/MANIFEST.MF" for n in nama), nama
info = {i.filename: i for i in z.infolist()}
assert info["resources.arsc"].compress_type == 0 and info["lib/arm64-v8a/libgame.so"].compress_type == 0
assert info["res/raw/teks.txt"].compress_type == 8
assert z.read("res/raw/teks.txt") == ("halo " * 200).encode() and z.read("assets/www/img/a.png") == PNG
z.close()
assert AF.check_alignment(out) == []
pack(ak, os.path.join(R, "dist", "tanpa_ttd.apk"), {"require_signature": False})
assert AF.check_alignment(os.path.join(R, "dist", "tanpa_ttd.apk")) == []

# finalize_apk untuk file .apk yang belum rata, dengan apksigner tiruan (sandi lewat env, bukan argumen)
mentah = os.path.join(R, "dist", "mentah.apk")
with zipfile.ZipFile(mentah, "w") as zz:
    zz.writestr("AndroidManifest.xml", b"m" * 3, compress_type=zipfile.ZIP_STORED)
    zz.writestr("x", b"y", compress_type=zipfile.ZIP_STORED)
    zz.writestr("resources.arsc", b"r" * 21, compress_type=zipfile.ZIP_STORED)
    zz.writestr("lib/armeabi-v7a/liba.so", b"s" * 33, compress_type=zipfile.ZIP_STORED)
    zz.writestr("assets/t.txt", b"teks " * 50, compress_type=zipfile.ZIP_DEFLATED)
    zz.writestr("META-INF/OLD.SF", b"lama")
assert AF.check_alignment(mentah), "zip uji seharusnya belum rata"
catat_ttd = os.path.join(R, "_alat", "apksigner.json")
ttd = os.path.join(alat_dir, "apksigner")
tulis(ttd, """#!%s
import json, os, sys
json.dump({"args": sys.argv[1:], "ks": os.environ.get("NGERTI_KS_PASS"), "key": os.environ.get("NGERTI_KEY_PASS")},
          open(%r, "w"))
""" % (sys.executable, catat_ttd))
os.chmod(ttd, os.stat(ttd).st_mode | stat.S_IXUSR)
os.environ["SANDI_KS_UJI"] = "rahasia2"
AF._penanda_aplikasi = lambda: None  # paksa jalur PC/Termux
r = PP.finalize_apk(mentah, os.path.join(R, "dist", "rapi.apk"),
                    {"keystore": ks, "key_alias": "milikku", "keystore_password_env": "SANDI_KS_UJI", "apksigner": ttd})
assert r["signed"] and AF.check_alignment(os.path.join(R, "dist", "rapi.apk")) == []
c = json.load(open(catat_ttd))
assert c["ks"] == "rahasia2" and c["key"] == "rahasia2" and "rahasia2" not in " ".join(c["args"]), c
assert c["args"][0] == "sign" and "--v2-signing-enabled" in c["args"]
zz = zipfile.ZipFile(os.path.join(R, "dist", "rapi.apk"))
assert "META-INF/OLD.SF" not in zz.namelist() and zz.read("assets/t.txt") == b"teks " * 50 and zz.testzip() is None
for salah in ({"keystore": ks, "key_alias": "milikku"},                          # tanpa sandi
              {"keystore": os.path.join(R, "tidak.p12"), "key_alias": "a", "keystore_password": "x"},
              {"keystore": ks, "key_alias": "a", "keystore_password": "x", "apksigner": "/tidak/ada"}):
    try:
        PP.finalize_apk(mentah, os.path.join(R, "dist", "gagal.apk"), salah)
        raise AssertionError("seharusnya galat: %r" % salah)
    except PackError:
        pass
assert not os.path.exists(os.path.join(R, "dist", "gagal.apk"))
assert not [n for n in os.listdir(os.path.join(R, "dist")) if n.startswith((".pack_", ".apk_isi_", ".pck_isi_"))]

# 11. Folder tidak ada
try:
    build_manifest(os.path.join(R, "TidakAda"))
    raise AssertionError("seharusnya galat")
except PackError:
    pass
print("LULUS tes_project_packer")
