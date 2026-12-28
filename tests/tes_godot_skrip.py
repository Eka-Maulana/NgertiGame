"""Godot: PCK v4 dan .sparsepck, skrip .gdc terkompilasi (v13, v100, v101), pembanding di skrip ikut diganti, properti buatan game, .po,
dan file terkunci yang dikenali tanpa disentuh. Skrip .gdc disusun sendiri di sini menurut susunan resmi Godot.
Jalankan: python tests/tes_godot_skrip.py <folder_sementara>"""
import contextlib
import hashlib
import io
import os
import re
import shutil
import struct
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.abspath(sys.argv[1])
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path[:0] = [os.path.join(REPO, "android", "app", "src", "main", "python"), REPO]
sys.stdin = open(os.devnull)
import penerjemah as P  # noqa: E402

P.muat_pengaturan()
P.SET.update(ai_pilah=False, qa_sebelum_inject=False)


def kemas_gdc(teks, versi):
    """GDScript teks -> .gdc dengan susunan Godot asli (tanpa kompresi)."""
    nama = {12: P._GDC3L, 13: P._GDC3, 100: P._GDC4, 101: P._GDC4B}[versi]
    g4 = versi >= 100
    ids, tet, tok, baris = [], [], [], []
    for t in P.gd_token_teks(teks):
        j, v, _, br = t[:4]
        if j == "nl":
            if not g4:
                tok.append((nama.index("Newline"), br))
            continue
        if g4 and tok and br > tok[-1][1]:
            baris.append((len(tok), br))
        if j in ("s", "sn", "x"):
            k = ("x", int(v)) if j == "x" else (j, v)
            if k not in tet:
                tet.append(k)
            tok.append((nama.index("Literal") | tet.index(k) << 8, br))
        elif v in nama:
            tok.append((nama.index(v), br))
        elif v == ":=":
            tok += [(nama.index(":"), br), (nama.index("="), br)]
        else:
            if v not in ids:
                ids.append(v)
            tok.append((nama.index("Annotation" if j == "an" else "Identifier") | ids.index(v) << 8, br))

    def pad(b):
        return b + bytes(-len(b) % 4)
    o = b""
    for x in ids:
        b = x.encode("utf-32-le") if g4 else pad(x.encode() + b"\0")
        o += struct.pack("<I", len(x) if g4 else len(b)) + bytes(c ^ 0xB6 for c in b)
    for j, v in tet:
        o += struct.pack("<Ii", 2, v) if j == "x" else struct.pack("<II", 21 if j == "sn" else 4, len(v.encode())) + pad(v.encode())
    for i, br in baris:
        o += struct.pack("<II", i, br)
    for i, br in baris if g4 else ():
        o += struct.pack("<II", i, 1)
    for t, br in tok:
        if g4:
            o += struct.pack("<II", t | 0x80, br)
        else:
            o += struct.pack("<I", t | 0x80) if t & ~0x7F else bytes([t])
    n = (len(ids), len(tet), len(baris))
    if not g4:
        return b"GDSC" + struct.pack("<5I", versi, *n, len(tok)) + o
    return b"GDSC" + struct.pack("<II", versi, 0) + (struct.pack("<5I", *n, 0xBAADF00D, len(tok)) if versi == 100 else struct.pack("<4I", *n, len(tok))) + o


def pck(tujuan, isi, versi=4, godot=(4, 7, 0), kunci=(), flags=2, renggang=False):
    """PCK v1-v4; kunci = nama file yang ditandai terenkripsi."""
    aw = "res://" if godot < (4, 4) else ""
    if versi < 3:
        kep = b"GDPC" + struct.pack("<4I", versi, *godot) + (struct.pack("<IQ", 0, 0) if versi == 2 else b"") + bytes(64)
        dir_ = lambda pos: struct.pack("<I", len(isi)) + b"".join(
            struct.pack("<I", len(n)) + n + struct.pack("<QQ", pos[k], len(isi[k])) + hashlib.md5(isi[k]).digest() + (struct.pack("<I", 0) if versi == 2 else b"")
            for k in isi for n in [(aw + k).encode() + bytes(-len((aw + k).encode()) % 4)])
        p = len(kep) + len(dir_({k: 0 for k in isi}))
        pos = {}
        for k in isi:
            pos[k] = p
            p += len(isi[k])
        open(tujuan, "wb").write(kep + dir_(pos) + b"".join(isi.values()))
        return
    badan, d = b"", struct.pack("<I", len(isi))
    for k, v in isi.items():
        n = (aw + k).encode()
        n += bytes(-len(n) % 4)
        d += struct.pack("<I", len(n)) + n + struct.pack("<QQ", 0 if renggang else len(badan), len(v)) + hashlib.md5(v).digest() + struct.pack("<I", 1 if k in kunci else 0)
        badan += b"" if renggang else v + bytes(-len(v) % 32)
    open(tujuan, "wb").write(b"GDPC" + struct.pack("<4I", versi, *godot) + struct.pack("<IQQ", flags | (4 if renggang else 0), 104, 104 + len(badan)) + bytes(64) + badan + d)


SKRIP = '''extends Node
signal tampil(isi)
var catatan = []
func say(who, isi):
	catatan.append(isi)
func babak():
	say("Mira", "The rain finally stopped this morning.")
	say("Hadi", "We should meet near the old station.")
	print("mulai cerita babak satu")
	var pilihan = ["Follow the light", "Go back home"]
	if pilihan[0] == "Follow the light":
		say("Mira", "The bridge is closed for the night.")
	var keadaan = "Lantern Room Locked"
	if keadaan == "Lantern Room Locked":
		say("Hadi", "It takes three days to cross the valley.")
	get_node("Papan/Isi Surat").text = tr("Good evening, everyone.")
'''
BENAR = ["The rain finally stopped this morning.", "We should meet near the old station.", "Follow the light", "Go back home", "The bridge is closed for the night.",
         "It takes three days to cross the valley.", "Good evening, everyone."]
SALAH = ["mulai cerita babak satu", "Lantern Room Locked", "Papan/Isi Surat", "Mira", "Hadi"]
PROYEK = b"ECFG" + struct.pack("<I", 0)


def jalan(nama, isi, **op):
    g = os.path.join(R, nama)
    os.makedirs(g)
    pck(os.path.join(g, "Kota.pck"), isi, **op)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        pr = P.siapkan_game(g)
        P.aksi_ekstrak(pr)
        data = P.muat_entries(pr)
    return g, pr, data, out


for versi, godot, vp in ((13, (3, 5, 0), 1), (100, (4, 3, 0), 2), (101, (4, 5, 0), 3), (101, (4, 7, 0), 4), (0, (4, 2, 0), 2)):
    nm = "a.gdc" if versi else "a.gd"
    isi = {nm: kemas_gdc(SKRIP, versi) if versi else SKRIP.encode(), "project.binary": PROYEK, "icon.png": b"\x89PNG" + bytes(200)}
    g, pr, data, out = jalan(f"skrip{versi}_{vp}", isi, versi=vp, godot=godot)
    asli = {e["original"]: e for e in data["entries"]}
    assert not set(BENAR) - set(asli), (versi, vp, set(BENAR) - set(asli), out.getvalue()[-500:])
    assert not set(SALAH) & set(asli), (versi, set(SALAH) & set(asli))
    assert asli["We should meet near the old station."].get("pembicara") == "Hadi"
    for e in data["entries"]:
        e["translation"] = "Terjemahan: " + e["original"].replace("the", "sang") + " é"
    with contextlib.redirect_stdout(out):
        P.simpan_teks(pr, data)
        P.aksi_inject(pr, None)
    pk = P.Pck(os.path.join(g, "Kota.pck"))
    peta = pk.daftar()
    b = pk.baca(peta[nm])
    assert pk.baca(peta["icon.png"]) == isi["icon.png"] and pk.versi == vp
    tok = P.GdcSkrip(b).deret() if versi else P.gd_token_teks(b.decode())
    s = [x[1] for x in tok if x[0] == "s"]
    assert s.count("Terjemahan: Follow sang light é") == 2 and "Follow the light" not in s, s      # teks tampil DAN pembandingnya
    assert s.count("Lantern Room Locked") == 2 and "mulai cerita babak satu" in s and "Papan/Isi Surat" in s
    lama = P.GdcSkrip(isi[nm]).deret() if versi else P.gd_token_teks(SKRIP)
    assert [x[0] for x in tok] == [x[0] for x in lama]
print("ok: .gdc v13/v100/v101 dan .gd di PCK v1-v4: teks tampil terambil, pembanding ikut diganti, sisanya sama")

# ---- properti buatan game, .po, dan file terenkripsi di PCK yang sama
TRES = '''[gd_resource type="Resource" load_steps=2 format=3]

[ext_resource type="Script" path="res://barang.gd" id="1"]

[resource]
script = ExtResource("1")
daftar = {
"itm_1": {"name": "Copper Lantern", "description": "It keeps burning even in heavy rain.", "icon": "res://i/1.png", "category": "light source"},
"itm_2": {"name": "Old Compass", "description": "The needle always points to the sea.", "icon": "res://i/2.png", "category": "travel tool"}
}
'''
PO = 'msgid ""\nmsgstr ""\n"Language: en\\n"\n\n#: a.gd:1\nmsgid "UI_START"\nmsgstr "Start the "\n"journey"\n\n#, fuzzy\nmsgid "UI_OLD"\nmsgstr "Old one"\n'
rahasia = os.urandom(96)
g, pr, data, out = jalan("campur", {"barang.tres": TRES.encode(), "lang/en.po": PO.encode(), "rahasia.gdc": rahasia, "project.binary": PROYEK}, kunci=("rahasia.gdc",))
asli = {e["original"] for e in data["entries"]}
assert {"Copper Lantern", "Old Compass", "It keeps burning even in heavy rain.", "Start the journey"} <= asli, asli
assert not {"light source", "travel tool", "Old one", "res://i/1.png"} & asli, asli
assert re.search(r"Kota\.pck[^\n]*terkunci|terkunci[^\n]*Kota\.pck", out.getvalue(), re.I), out.getvalue()[-900:]
for e in data["entries"]:
    e["translation"] = "Terj " + e["original"]
with contextlib.redirect_stdout(out):
    P.simpan_teks(pr, data)
    P.aksi_inject(pr, None)
pk = P.Pck(os.path.join(g, "Kota.pck"))
o, u, _, fl = pk.files["rahasia.gdc"]
assert fl == 1 and open(pk.path, "rb").read()[o:o + u] == rahasia
assert P.gd_po_baca(pk.baca("lang/en.po").decode())[1][0][1] == "Terj Start the journey"
print("ok: properti buatan game dan .po terambil; file terkunci di PCK disebut dan tidak berubah")

# ---- .sparsepck Android: isi file lepas, ukuran dicatat ulang
g = os.path.join(R, "android")
os.makedirs(g)
isi = {"a.gdc": kemas_gdc(SKRIP, 101), "project.binary": PROYEK}
pck(os.path.join(g, "assets.sparsepck"), isi, renggang=True, versi=3, godot=(4, 5, 0))
for k, v in isi.items():
    open(os.path.join(g, k), "wb").write(v)
out = io.StringIO()
with contextlib.redirect_stdout(out):
    pr = P.siapkan_game(g)
    P.aksi_ekstrak(pr)
    data = P.muat_entries(pr)
    for e in data["entries"]:
        e["translation"] = "Terjemahan yang lebih panjang: " + e["original"]
    P.simpan_teks(pr, data)
    P.aksi_inject(pr, None)
b = open(os.path.join(g, "a.gdc"), "rb").read()
pk = P.Pck(os.path.join(g, "assets.sparsepck"))
assert len(b) > len(isi["a.gdc"]) and pk.files["a.gdc"][1] == len(b) and pk.files["a.gdc"][2] == hashlib.md5(b).digest(), out.getvalue()[-500:]
print("ok: .sparsepck Android: file lepas diganti dan ukurannya dicatat ulang")

# ---- PCK rusak dan versi baru disebut, game lain tetap jalan
b = open(os.path.join(R, "campur", "Kota.pck"), "rb").read()
g = os.path.join(R, "rusak")
os.makedirs(g)
pck(os.path.join(g, "Kota.pck"), {"barang.tres": TRES.encode(), "project.binary": PROYEK})
open(os.path.join(g, "putus.pck"), "wb").write(b[:len(b) // 2])
open(os.path.join(g, "baru.pck"), "wb").write(b"GDPC" + struct.pack("<I", 9) + bytes(200))
out = io.StringIO()
with contextlib.redirect_stdout(out):
    pr = P.siapkan_game(g)
    P.aksi_ekstrak(pr)
assert any(e["original"] == "Copper Lantern" for e in P.muat_entries(pr)["entries"]) and "putus.pck" in out.getvalue() and "baru.pck" in out.getvalue(), out.getvalue()[-900:]
print("ok: PCK putus dan format baru disebut namanya; paket lain tetap diproses")
print("LULUS tes_godot_skrip")
