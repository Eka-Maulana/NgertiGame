"""Uji titik pulih hemat ruang: file besar disimpan sebagai beda terhadap salinan asli, dan kembali persis sama.
Pakai: python tests/tes_titik_hemat.py <folder_kerja>"""
import io, os, sys, random, shutil, zipfile, zlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AKAR)
import penerjemah as P
P.muat_pengaturan()
r = random.Random(3)


def f(n, b=None):
    p = os.path.join(R, n)
    if b is not None:
        with open(p, "wb") as o:
            o.write(b)
    return p


def isi(p):
    with open(p, "rb") as x:
        return x.read()


# 1) acak: sisip, hapus, timpa -> hasil persis, atau disalin utuh
n_beda = 0
for i in range(150):
    a = b"".join(r.choice((r.randbytes(r.randint(1, 40000)), bytes(r.randint(1, 9000)), b"halo dunia " * r.randint(1, 900))) for _ in range(r.randint(0, 40)))
    b = bytearray(a)
    for _ in range(r.choice((0, 1, 3, 30))):
        p, m, x = r.randint(0, len(b)), r.random(), r.randbytes(r.choice((1, 5, 40, 3000)))
        if m < 0.4:
            b[p:p + len(x)] = x
        elif m < 0.7:
            b[p:p] = x
        else:
            del b[p:p + r.randint(1, 5000)]
    if P.beda_buat(f("a", a), f("b", bytes(b)), f("c")):
        P.beda_pakai(f("a"), f("c"), f("o"))
        assert isi(f("o")) == bytes(b), i
        n_beda += 1
assert n_beda > 60, n_beda
print(f"  ok: {n_beda} beda acak kembali persis")

# 2) teks berubah di file besar: bedanya kecil; isi yang sama sekali lain: disalin utuh
a = r.randbytes(3 << 20)
b = a[:1000000] + b"terjemahan yang lebih panjang" + a[1000010:]
assert P.beda_buat(f("a", a), f("b", b), f("c")) and os.path.getsize(f("c")) < 5000
assert not P.beda_buat(f("a"), f("lain", r.randbytes(3 << 20)), f("d"))

# 3) asli yang berubah atau berkas beda yang terpotong ditolak, tujuan tidak disentuh
f("o", b"lama")
for as_, bd in ((f("a2", a[:-1] + b"x"), f("c")), (f("a"), f("c2", isi(f("c"))[:-3]))):
    try:
        P.beda_pakai(as_, bd, f("o"))
        raise SystemExit("beda yang tidak cocok malah dipakai")
    except ValueError:
        assert isi(f("o")) == b"lama" and not os.path.exists(f("o") + ".sementara")
print("  ok: file besar hemat, berkas tak cocok ditolak")

# 4) alur titik pulih di proyek
g = os.path.join(R, "Game")
os.makedirs(os.path.join(g, "data"))
f("Game/besar.bin", a)
f("Game/data/kecil.json", b"{}")


pr = P.Proyek(g)
pr.root, pr.engine, pr.varian = g, "GAMEMAKER", ""
pr.cadangkan(os.path.join(g, "besar.bin"))
pr.cadangkan(os.path.join(g, "data", "kecil.json"))
f("Game/besar.bin", b)
f("Game/data/kecil.json", b'{"a":1}')
t = P.simpan_titik_pulih(pr, None)
d = os.path.join(pr.dir_riwayat, t)
assert os.path.exists(os.path.join(d, "beda", "besar.bin.beda")) and os.path.exists(os.path.join(d, "file", "data", "kecil.json"))
assert sum(os.path.getsize(os.path.join(x, y)) for x, _, z in os.walk(d) for y in z) < 20000
f("Game/besar.bin", b"rusak" + a)
f("Game/data/kecil.json", b"[]")
assert P.lapor_titik(pr, t) == ["besar.bin", "data/kecil.json"]
P.pulihkan_titik(pr, t)
assert isi(f("Game/besar.bin")) == b and isi(f("Game/data/kecil.json")) == b'{"a":1}' and P.lapor_titik(pr, t) == []
print("  ok: titik pulih disimpan hemat dan kembali persis")

# 5) Kemas: berkas besar dikompresi langsung ke zip
x = (b"Halo dunia, ini data game. " * 1000 + r.randbytes(20000)) * 220
e = P._entri_dari_berkas("assets/game.droid", f("x", x), 8)
assert isinstance(e[4], P._DeflateBerkas)
P.zip_tulis_rapi(f("k.zip"), [lambda: e, ("b.txt", 0, zlib.crc32(b"b"), 1, b"b", (33, 0))])
with zipfile.ZipFile(f("k.zip")) as z:
    assert z.testzip() is None and z.read("assets/game.droid") == x and z.read("b.txt") == b"b"
print("  ok: berkas besar dikompresi langsung ke zip")
print("LULUS tes_titik_hemat")
