"""Laporan Pencari Kunci: sebab kegagalan disebut dengan benar (terenkripsi, format belum dikenal, tidak terenkripsi, tidak lengkap).
Semua file buatan sendiri; tidak ada kunci yang dicari atau diuji di sini."""
import os
import random
import struct
import sys
import tempfile
import zlib

R = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
os.environ["PENERJEMAH_ROOT"] = os.path.join(R, "kerja")
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.argv = sys.argv[:1]
import penerjemah as P  # noqa: E402

r = random.Random(7)
acak = lambda n: bytes(r.getrandbits(8) for _ in range(n))  # noqa: E731
pola = b"".join(struct.pack("<IIHH", i, i * 3 % 97, i % 7, 5) for i in range(3000))       # data terstruktur, bukan acak


def tulis(g, rel, b):
    p = os.path.join(R, g, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(b)


def lapor(g, dalam=True):
    lap = P.cari_kunci(os.path.join(R, g), dalam)
    return lap, {h["sumber"]: h for h in lap["hasil"]}


# ---- Unity: bundle acak, bundle berformat lain, bundle yang sebenarnya zip
for nm, isi in (("a.bundle", acak(20000)), ("b.bundle", b"KOTA0001" + pola), ("c.bundle", b"PK\x03\x04" + acak(9000))):
    tulis("U_" + nm[0], "Kota_Data/globalgamemanagers", bytes(20) + b"2022.3.35f1\0" + bytes(200))
    tulis("U_" + nm[0], "Kota.exe", b"MZ" + bytes(64))
    tulis("U_" + nm[0], "Kota_Data/StreamingAssets/" + nm, isi)
for g, sebab, st in (("U_a", "enkripsi", "gagal"), ("U_b", "format", "gagal"), ("U_c", "polos", "polos")):
    lap, d = lapor(g)
    h = next(h for k, h in d.items() if k.endswith(".bundle"))
    assert h.get("sebab") == sebab and h["status"] == st, (g, h)
assert "Terenkripsi" in P.laporan_kunci_teks(lapor("U_a")[0]) and "Format belum dikenal" in P.laporan_kunci_teks(lapor("U_b")[0])

# ---- Godot: PCK versi yang belum dikenal, terpotong, dan utuh
kep = lambda v, n: b"GDPC" + struct.pack("<4I", v, 4, 3, 0) + struct.pack("<IQ", 0, 0) + bytes(64) + struct.pack("<I", n)  # noqa: E731
tulis("G_baru", "game.pck", b"GDPC" + struct.pack("<4I", 9, 9, 0, 0) + pola)
tulis("G_putus", "game.pck", kep(2, 40) + bytes(300))
for g, sebab in (("G_baru", "format"), ("G_putus", "rusak")):
    lap = {"hasil": P.perjelas_hasil_kunci(os.path.join(R, g), "GODOT", [], True)}
    assert [h["sebab"] for h in lap["hasil"]] == [sebab], (g, lap)

# ---- Unreal: pak yang tidak terkunci tidak lagi menutupi .utoc yang dienkripsi atau pak berformat asing
toc = bytearray(144)
toc[:16] = b"-==--==--==--==-"
toc[16] = 5
struct.pack_into("<9I", toc, 20, 144, 0, 0, 12, 0, 32, 65536, 0, 1)
for g, isi in (("E_toc", {"Kota-Windows.utoc": bytes(toc[:80]) + b"\2" + bytes(toc[81:])}), ("E_toc_utuh", {"Kota-Windows.utoc": bytes(toc)}), ("E_asing", {"pakchunk0.pak": pola})):
    for k, b in isi.items():
        tulis(g, "Kota/Content/Paks/" + k, b)
    hs = P.perjelas_hasil_kunci(os.path.join(R, g), "UNREAL", [P._hasil("Unreal Engine", "Kunci AES .pak", "", "polos", "", "Indeks .pak tidak terenkripsi.")], True)
    assert [h.get("sebab") for h in hs] == {"E_toc": ["enkripsi"], "E_toc_utuh": [None], "E_asing": ["format"]}[g], (g, hs)

# ---- KiriKiri: indeks XP3 yang hanya terpotong tidak disebut terenkripsi
tulis("K", "data.xp3", P.XP3_MAGIC + struct.pack("<Q", 1 << 40) + pola[:3000])
tulis("K2", "data.xp3", P.XP3_MAGIC + struct.pack("<Q", 19) + b"\1" + struct.pack("<QQ", 5000, 9000) + zlib.compress(pola)[:200])
for g in ("K", "K2"):
    h = [h for h in lapor(g)[0]["hasil"] if h["status"] == "gagal"]
    assert h and all(x["sebab"] in ("format", "rusak") for x in h), (g, h)

# ---- semua polos: laporan mengarahkan ke sebab lain
lap = P.cari_kunci(os.path.join(R, "U_c"), True)
assert any("bukan kunci" in x for x in lap["catatan"]), lap
print("LULUS tes_laporan_kunci")
