"""Unreal: .pak (indeks v3-v7 dan v8+) yang bloknya dikompres Oodle dibuka lewat inti Rust (oozextract), teksnya diambil, dan Inject membuat pak
tambalan. Blok Oodle di sini memakai bentuk "tanpa kompresi" (4C 06) karena pengemas Oodle tidak ikut disertakan.
Jalankan: python tests/tes_unreal_oodle.py <folder_sementara>   (dilewati bila inti Rust belum dibangun)"""
import contextlib
import hashlib
import io
import json
import os
import shutil
import struct
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(REPO, "android", "app", "src", "main", "python")
R = os.path.abspath(sys.argv[1])
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path[:0] = [APP, REPO]
sys.stdin = open(os.devnull)
import penerjemah as P  # noqa: E402

inti = P.inti_rust()
if not inti or not inti.ada("oodle_buka"):
    print("LEWAT: inti Rust dengan pembuka Oodle belum dibangun (cd inti && cargo build --release)")
    sys.exit(0)


def oodle_utuh(b):
    return b"".join(b"\x4c\x06" + b[i:i + 0x40000] for i in range(0, len(b), 0x40000))


def fs(s):
    b = s.encode() + b"\0"
    return struct.pack("<i", len(b)) + b


def pak(tujuan, isi, versi=7, blok=0x10000):
    o, daf = bytearray(), []
    for nama, d in isi.items():
        z = [oodle_utuh(d[i:i + blok]) for i in range(0, len(d), blok)]

        def entri(ofs, kepala):
            e = struct.pack("<QQQI", ofs, sum(map(len, z)), len(d), 4 if versi < 8 else 1) + hashlib.sha1(b"".join(z)).digest() + struct.pack("<I", len(z))
            p = kepala
            for x in z:
                e += struct.pack("<QQ", p, p + len(x))
                p += len(x)
            return e + b"\0" + struct.pack("<I", blok)
        kep = len(entri(0, 0))
        ofs = len(o)
        o += entri(0, kep) + b"".join(z)
        daf.append((nama, entri(ofs, kep)))
    idx = fs("../../../") + struct.pack("<I", len(daf)) + b"".join(fs(n) + e for n, e in daf)
    ekor = bytes(16) + b"\0" + struct.pack("<IIQQ", 0x5A6F12E1, versi, len(o), len(idx)) + hashlib.sha1(idx).digest()
    if versi >= 8:
        ekor += b"".join(x.ljust(32, b"\0") for x in (b"Oodle", b"", b"", b"", b""))
    open(tujuan, "wb").write(bytes(o) + idx + ekor)


P.muat_pengaturan()
KAL = [f"The lamp keeper wrote letter number {i} by the window." for i in range(900)]
for versi in (7, 8):
    g = os.path.join(R, f"Game{versi}")
    paks = os.path.join(g, "Kota", "Content", "Paks")
    os.makedirs(paks)
    d = json.dumps({"lines": [{"id": i, "text": t} for i, t in enumerate(KAL)]}).encode()
    assert len(d) > 0x10000                                 # lebih dari satu blok
    pak(os.path.join(paks, "Kota-WindowsNoEditor.pak"), {"Kota/Content/Data/dialog.json": d, "Kota/Content/Data/lain.txt": b"abc"}, versi)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        pr = P.siapkan_game(g)
        P.SET["ai_pilah"] = False
        P.SET["qa_sebelum_inject"] = False
        P.aksi_ekstrak(pr)
        data = P.muat_entries(pr)
    asli = [e["original"] for e in data["entries"]]
    assert pr.engine == "UNREAL" and set(KAL) <= set(asli), (versi, pr.engine, len(asli), out.getvalue()[-600:])
    data["entries"][0]["translation"] = "Penjaga lampu menulis surat di dekat jendela."
    with contextlib.redirect_stdout(out):
        P.simpan_teks(pr, data)
        P.aksi_inject(pr, None)
    baru = [f for f in os.listdir(paks) if f.endswith("_P.pak")]
    assert baru and b"Penjaga lampu menulis surat" in open(os.path.join(paks, baru[0]), "rb").read(), out.getvalue()[-600:]
try:
    inti.oodle_buka(b"rusak" * 20, 4000)
    raise SystemExit("blok rusak harus ditolak")
except ValueError:
    pass
print("OK: pak Unreal berkompresi Oodle terbaca (indeks v7 dan v8), teks terambil, Inject jalan")
