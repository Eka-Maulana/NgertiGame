"""Uji penjelajah file game: dekoder TLG5/TLG6 (dibanding dekoder resmi KiriKiri), XYZ, aset MV/MZ terenkripsi,
arsip RGSS/RPA/XP3/ZIP/GameMaker, ekspor, dan ganti (diubah kembali ke format asli game)."""
import os, sys, json, io, struct, zlib, pickle, zipfile
R = os.path.abspath(sys.argv[1]); os.environ["PENERJEMAH_ROOT"] = R; os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
from PIL import Image, ImageDraw
import penerjemah as P
P.muat_pengaturan()
os.makedirs(R, exist_ok=True)


def proyek(folder):
    pr = P.Proyek(folder)
    pr.engine, pr.varian, pr.root = "UJI", None, folder
    return pr


def png(im):
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


# 1. TLG: hasil harus sama persis dengan dekoder resmi (tlg-wic-codec)
for n in ("t5_4", "t6_3", "t6_4"):
    im = P.tlg_baca(open(os.path.join(D, "data", f"tlg_{n}.tlg"), "rb").read())
    ref = Image.open(os.path.join(D, "data", f"tlg_{n}_ref.png"))
    assert im.mode == ref.mode and im.tobytes() == ref.tobytes(), f"TLG {n} berbeda dari dekoder resmi"
contoh = Image.new("RGBA", (37, 21), (0, 0, 0, 0)); ImageDraw.Draw(contoh).ellipse((3, 2, 30, 19), fill=(200, 40, 90, 180))
for mode in ("RGB", "RGBA"):
    x = contoh.convert(mode)
    assert P.tlg_baca(P.tlg5_tulis(x)).convert(mode).tobytes() == x.tobytes(), "TLG5 tulis-baca " + mode
# sds (TLG0) pembungkus
b5 = open(os.path.join(D, "data", "tlg_t5_4.tlg"), "rb").read()
sds = b"TLG0.0\x00sds\x1a" + struct.pack("<I", len(b5)) + b5 + b"\0" * 4
assert P.tlg_baca(sds).size == (77, 45)

# 2. XYZ (RPG Maker 2000/2003)
x = P.xyz_baca(P.xyz_tulis(contoh.convert("RGB")))
assert x.size == (37, 21) and x.mode == "P"

# 3. Game MV terenkripsi: tanpa System.json kunci ditebak dari kepala PNG
g = os.path.join(R, "MVEnk")
os.makedirs(os.path.join(g, "img", "pictures"), exist_ok=True); os.makedirs(os.path.join(g, "audio", "bgm"), exist_ok=True)
kunci = bytes(range(1, 17))
kepala = b"RPGMV\0\0\0\0\x03\x01\0\0\0\0\0"
gambar = Image.new("RGB", (64, 32), (10, 120, 200))
open(os.path.join(g, "img", "pictures", "Judul.rpgmvp"), "wb").write(P.mv_kunci_aset(png(gambar), kepala, kunci))
ogg = b"OggS\0\x02" + b"\0" * 40
open(os.path.join(g, "audio", "bgm", "Lagu.rpgmvo"), "wb").write(P.mv_kunci_aset(ogg, kepala, kunci))
pr = proyek(g)
akar = P.jelajah_daftar(pr, "")
assert [x["nama"] for x in akar["isi"]] == ["audio", "img"] and akar["induk"] is None
isi = P.jelajah_daftar(pr, "img/pictures")
assert isi["induk"] == "img" and isi["isi"][0]["jenis"] == "gambar"
h = P.jelajah_buka(pr, "img/pictures/Judul.rpgmvp")
assert h["jenis"] == "gambar" and (h["lebar"], h["tinggi"]) == (64, 32) and h["bisa_ganti"] and "MV" in h["format"]
assert Image.open(h["pratinjau"]).getpixel((0, 0)) == (10, 120, 200)
a = P.jelajah_buka(pr, "audio/bgm/Lagu.rpgmvo")
assert a["jenis"] == "audio" and open(a["pratinjau"], "rb").read() == ogg
e = P.jelajah_ekspor(pr, "img/pictures/Judul.rpgmvp")
assert e.endswith("Judul.png") and Image.open(e).size == (64, 32)
# ganti: gambar suntingan (ukuran beda) -> diubah ukurannya & dienkripsi ulang dengan kepala aslinya
sunting = os.path.join(R, "sunting.png"); Image.new("RGB", (128, 64), (250, 0, 0)).save(sunting)
r = P.jelajah_ganti(pr, "img/pictures/Judul.rpgmvp", sunting)
assert r["tujuan"].endswith(os.path.join("gambar", "img", "pictures", "Judul.rpgmvp"))
data = open(r["tujuan"], "rb").read()
assert data[:16] == kepala
baru = Image.open(io.BytesIO(P.mv_buka_aset(data, kunci)))
assert baru.size == (64, 32) and baru.convert("RGB").getpixel((32, 16)) == (250, 0, 0)
assert P.jelajah_buka(pr, "img/pictures/Judul.rpgmvp")["sudah_diganti"]
try:
    P.jelajah_ganti(pr, "audio/bgm/Lagu.rpgmvo", sunting); raise AssertionError("audio diganti gambar")
except ValueError:
    pass
assert P.jelajah_batal_ganti(pr, "img/pictures/Judul.rpgmvp") and not os.path.exists(r["tujuan"])
try:
    P.jelajah_daftar(pr, "../"); raise AssertionError("jalur keluar folder diterima")
except ValueError:
    pass

# 4. Arsip
g = os.path.join(R, "Arsip")
os.makedirs(os.path.join(g, "game"), exist_ok=True)
tlg6 = open(os.path.join(D, "data", "tlg_t6_4.tlg"), "rb").read()
# RGSS3
berkas = {"Graphics/Pictures/cg.png": png(gambar), "Data/Teks.txt": "こんにちは".encode("utf-8")}
benih = 0x1234
k = (benih * 9 + 3) & 0xFFFFFFFF
idx, isi_b, off = b"", b"", 0
awal_data = 12 + sum(16 + len(n.encode()) for n in berkas) + 16
for i, (n, d) in enumerate(berkas.items()):
    nb = bytearray(n.encode())
    for j in range(len(nb)):
        nb[j] ^= (k >> (8 * (j % 4))) & 0xFF
    fk = 0x55AA00 + i
    idx += struct.pack("<IIII", (awal_data + off) ^ k, len(d) ^ k, fk ^ k, len(nb) ^ k) + bytes(nb)
    isi_b += P.rgss_dekripsi(d, fk); off += len(d)
open(os.path.join(g, "Game.rgss3a"), "wb").write(b"RGSSAD\0\x03" + struct.pack("<I", benih) + idx + struct.pack("<IIII", k, 0, 0, 0) + isi_b)
# RPA-3.0
kr = 0x42
data_rpa, ind, pos = b"", {}, 51
for n, d in {"images/bg.png": png(gambar), "script.rpy": b"label start:\n    \"Halo\"\n"}.items():
    ind[n] = [(pos ^ kr, len(d) ^ kr, b"")]; data_rpa += d; pos += len(d)
ipos = pos
rpa = b"RPA-3.0 %016x %08x\n" % (ipos, kr)
rpa = rpa.ljust(51, b"\0") + data_rpa + zlib.compress(pickle.dumps(ind, 2))
open(os.path.join(g, "game", "images.rpa"), "wb").write(rpa)
# XP3 berisi TLG
P.xp3_tulis(os.path.join(g, "data.xp3"), {"image/bg.tlg": tlg6, "scenario/a.ks": "*start\nこんにちは[p]\n".encode("utf-16")})
# ZIP
with zipfile.ZipFile(os.path.join(g, "package.nw"), "w") as z:
    z.writestr("www/img/a.png", png(gambar))
# GameMaker
strg = struct.pack("<I", 0)
txtr_awal = 8 + 8 + len(strg) + 8
txtr = struct.pack("<II", 1, txtr_awal + 8) + png(gambar)
audo_awal = txtr_awal + len(txtr) + 8
audo = struct.pack("<II", 1, audo_awal + 8) + struct.pack("<I", len(ogg)) + ogg
ch = b"STRG" + struct.pack("<I", len(strg)) + strg + b"TXTR" + struct.pack("<I", len(txtr)) + txtr + b"AUDO" + struct.pack("<I", len(audo)) + audo
open(os.path.join(g, "data.win"), "wb").write(b"FORM" + struct.pack("<I", len(ch)) + ch)

pr = proyek(g)
akar = {x["nama"]: x for x in P.jelajah_daftar(pr, "")["isi"]}
assert akar["Game.rgss3a"]["jenis"] == "arsip" and akar["Game.rgss3a"]["rel"] == "Game.rgss3a::"
d = P.jelajah_daftar(pr, "Game.rgss3a::")
assert d["arsip"] == "RGSS" and [x["nama"] for x in d["isi"]] == ["Data", "Graphics"] and d["induk"] == ""
d = P.jelajah_daftar(pr, "Game.rgss3a::Graphics/Pictures")
assert d["isi"][0]["rel"] == "Game.rgss3a::Graphics/Pictures/cg.png" and d["induk"] == "Game.rgss3a::Graphics"
h = P.jelajah_buka(pr, "Game.rgss3a::Graphics/Pictures/cg.png")
assert h["jenis"] == "gambar" and h["bisa_ganti"]
t = P.jelajah_buka(pr, "Game.rgss3a::Data/Teks.txt")
assert t["jenis"] == "teks" and "こんにちは" in t["teks"]
r = P.jelajah_ganti(pr, "Game.rgss3a::Graphics/Pictures/cg.png", sunting)
assert r["tujuan"].endswith(os.path.join("gambar", "Graphics", "Pictures", "cg.png")) and Image.open(r["tujuan"]).size == (64, 32)
# RPA: berkas lepas di game/ didahulukan Ren'Py -> boleh diganti
h = P.jelajah_buka(pr, "game/images.rpa::images/bg.png")
assert h["jenis"] == "gambar" and h["bisa_ganti"]
assert P.jelajah_tujuan_ganti(pr, "game/images.rpa::images/bg.png") == "game/images/bg.png"
assert P.jelajah_daftar(pr, "game/images.rpa::images")["induk"] == "game/images.rpa::"
# XP3 di game bukan KiriKiri: TLG di dalam arsip terbaca, tapi tidak bisa diganti (tidak ada patch yang membacanya)
h = P.jelajah_buka(pr, "data.xp3::image/bg.tlg")
assert h["format"].startswith("TLG") and (h["lebar"], h["tinggi"]) == (77, 45) and not h["bisa_ganti"]
assert Image.open(h["pratinjau"]).tobytes() == Image.open(os.path.join(D, "data", "tlg_t6_4_ref.png")).tobytes()
assert "こんにちは" in P.jelajah_buka(pr, "data.xp3::scenario/a.ks")["teks"]
assert P.jelajah_buka(pr, "package.nw::www/img/a.png")["jenis"] == "gambar"
d = P.jelajah_daftar(pr, "data.win::")
assert d["arsip"] == "GameMaker" and {x["nama"] for x in d["isi"]} == {"audio", "tekstur"}
assert P.jelajah_buka(pr, "data.win::tekstur/halaman_000.png")["lebar"] == 64
assert P.jelajah_buka(pr, "data.win::audio/audio_0000.ogg")["jenis"] == "audio"
# ekspor satu folder (isi arsip) jadi ZIP berformat umum
zp, n = P.jelajah_ekspor_folder(pr, "data.xp3::")
with zipfile.ZipFile(zp) as z:
    nama = set(z.namelist())
assert n == 2 and "image/bg.png" in nama and "scenario/a.txt" in nama, nama
# TLG lepas: diganti -> ditulis sebagai TLG5 yang terbaca lagi
open(os.path.join(g, "lepas.tlg"), "wb").write(tlg6)
r = P.jelajah_ganti(pr, "lepas.tlg", sunting)
assert P.tlg_baca(open(r["tujuan"], "rb").read()).size == (77, 45)
# Game terkemas (NW.js package.nw): penjelajah & terjemahan gambar harus memakai hasil bongkaran di _kerja,
# bukan folder game PC yang cuma berisi locales/resources/dll.
nw = os.path.join(R, "GameNW")
os.makedirs(os.path.join(nw, "locales"), exist_ok=True)
os.makedirs(os.path.join(nw, "resources"), exist_ok=True)
open(os.path.join(nw, "nw.dll"), "wb").write(b"x")
with zipfile.ZipFile(os.path.join(nw, "package.nw"), "w") as z:
    z.writestr("data/System.json", "{}")
    z.writestr("js/rpg_core.js", "//")
    z.writestr("img/pictures/judul.png", png(gambar))
sys.path.insert(0, os.path.join(os.path.dirname(D), "android", "app", "src", "main", "python"))
import app_api as A
A.P = P
pr0 = A._pr_data(nw)
assert os.path.realpath(pr0.root) == os.path.realpath(nw), "belum dibongkar: belum ada yang dipakai"
d = A.pj_daftar(nw, "")
nama = {x["nama"] for x in d["isi"]}
assert {"img", "js", "data"} <= nama and "locales" not in nama and "nw.dll" not in nama, nama
pr1 = A._pr_data(nw)
assert pr1.engine == "MV" and pr1.root.startswith(os.path.join(pr1.kerja, "paket")), pr1.root
assert "img/pictures" in [x["folder"] for x in A.gbr_folder(nw)["folder"]]
print("  ok: game terkemas memakai hasil bongkaran di _kerja")
# Setelah dibongkar, engine game terkemas dikenali (dulu tetap "?" sehingga Buat APK/Porting tidak ditawarkan)
dk = P.deteksi_game(nw)
assert dk["engine"] == "MV" and dk["kemasan"] and dk["root"].startswith(os.path.join(pr1.kerja, "paket")), dk
st = A.status(nw)
assert st["engine"] == "MV" and st["bisa_web"], (st["engine"], st["bisa_web"])
assert A._info_game(nw, dk)["web"]
lap = P.periksa_porting(nw)
assert lap["jalur"] == "web" and "Engine game tidak dikenali." not in lap["alasan"], lap
# TyranoScript dalam app.nw, belum dibongkar: porting langsung 'bisa' (dibongkar saat Buat APK, tanpa Ambil teks)
ty = os.path.join(R, "GameTyrano")
os.makedirs(ty, exist_ok=True)
with zipfile.ZipFile(os.path.join(ty, "app.nw"), "w") as z:
    z.writestr("index.html", "<html></html>")
    z.writestr("data/scenario/first.ks", "Halo[p]")
    z.writestr("tyrano/tyrano.js", "//")
assert P.deteksi_game(ty)["engine"] == "?"
lt = P.periksa_porting(ty)
assert lt["putusan"] == "bisa" and lt["engine"] == "TYRANO" and any("tanpa perlu Ambil teks" in x for x in lt["info"]), lt
P.siapkan_game(ty)
assert P.deteksi_game(ty)["engine"] == "TYRANO" and A.status(ty)["bisa_web"]
print("  ok: game terkemas (MV / TyranoScript) dikenali setelah dibongkar: Buat APK & Porting tersedia")
print("LULUS tes_jelajah")
