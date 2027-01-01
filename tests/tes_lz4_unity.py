"""Uji LZ4 bundle Unity di aplikasi Android: (1) LZ4 cadangan murni Python dibantu inti Rust (ng_lz4_buka_ke)
hasilnya identik, menulis langsung ke penampung, data rusak jatuh ke jalur Python; (2) UnityPy bawaan aplikasi
membuka blok bundle ke satu penampung (tanpa b"".join yang menggandakan memori) dengan isi sama persis;
(3) bundle yang jelas melebihi memori HP dilewati dengan keterangan, bukan dibuka paksa.
Pakai: python tests/tes_lz4_unity.py <folder_kerja>"""
import os, sys, shutil, random, struct, subprocess, importlib.util
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AKAR)
import penerjemah as P
P.muat_pengaturan()
PY_APP = os.path.join(AKAR, "android", "app", "src", "main", "python")

spec = importlib.util.spec_from_file_location("lz4_cadangan", os.path.join(PY_APP, "_cadangan", "lz4", "block.py"))
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)

rnd = random.Random(7)
kata = [b"dialog ", b"Halo", b"\x00\x00\x01", b"m_Text", b"Ria", bytes(rnd.getrandbits(8) for _ in range(9))]
data = b"".join(rnd.choice(kata) for _ in range(40000))
kd = B.compress(data, store_size=False)
murni = B.decompress(kd, len(data))
assert murni == data
r = P.inti_rust()
if r is not None and "ng_lz4_buka_ke" in r._ada:
    B.PEMBUKA_KE = r.lz4_buka_ke
    assert B.decompress(kd, len(data)) == data
    tujuan = bytearray(b"\xAA" * (len(data) + 20))
    assert B.decompress_ke(kd, tujuan, 10, len(data)) and tujuan[10:10 + len(data)] == data
    assert tujuan[:10] == b"\xAA" * 10 and tujuan[-10:] == b"\xAA" * 10, "tidak menulis di luar bagiannya"
    rusak = bytearray(kd); rusak[5] ^= 0xFF; rusak = bytes(rusak[:len(rusak) // 2])
    assert not B.decompress_ke(rusak, bytearray(len(data)), 0, len(data)), "data rusak: jalur Python"
    assert not B.decompress_ke(kd, bytearray(len(data)), 0, len(data) - 1), "penampung kurang: jalur Python"
    print("  ok: LZ4 cadangan + inti Rust identik, ditulis langsung ke penampung, data rusak -> jalur Python")
else:
    print("  [lewat] inti Rust tidak ada: hanya LZ4 murni Python diuji")
B.PEMBUKA_KE = None

# (2) bundle UnityFS LZ4 beberapa blok, dibuka UnityPy bawaan aplikasi (lz4 cadangan, dengan/tanpa Rust)
aliran = b"".join(rnd.choice(kata) for _ in range(70000))
bl, isi_blok = [], b""
for k in range(0, len(aliran), 0x8000):
    potong = aliran[k:k + 0x8000]
    c = B.compress(potong, store_size=False)
    bl.append((len(potong), len(c), 2))
    isi_blok += c
info = b"\0" * 16 + struct.pack(">i", len(bl)) + b"".join(struct.pack(">IIH", u, c, f) for u, c, f in bl)
info += struct.pack(">i", 1) + struct.pack(">qqI", 0, len(aliran), 0) + b"CAB-uji.resS\0"
kep = b"UnityFS\0" + struct.pack(">I", 7) + b"5.x.x\0" + b"2022.3.10f1\0"
pos = len(kep)
kep += struct.pack(">qIII", 0, len(info), len(info), 0x200)
kep += b"\0" * ((-len(kep)) % 16) + info
kep += b"\0" * ((-len(kep)) % 16)
bun = bytearray(kep + isi_blok)
struct.pack_into(">q", bun, pos, len(bun))
f_bun = os.path.join(R, "uji.bundle")
open(f_bun, "wb").write(bun)
assert P.unity_ukuran_isi(f_bun) == len(aliran)

anak = os.path.join(R, "anak.py")
open(anak, "w").write(r'''
import sys, hashlib
sys.path[:0] = [sys.argv[2], sys.argv[3]]
import lz4.block as b
assert hasattr(b, "PEMBUKA_KE"), b.__file__
if sys.argv[4] == "rust":
    sys.path.insert(0, sys.argv[5])
    import penerjemah as P
    P.muat_pengaturan()
    b.PEMBUKA_KE = P.inti_rust().lz4_buka_ke
from UnityPy.files.BundleFile import BundleFile
from UnityPy.streams import EndianBinaryReader
assert "NgertiGame" in open(sys.modules["UnityPy.files.BundleFile"].__file__, encoding="utf-8").read()
bf = BundleFile(EndianBinaryReader(open(sys.argv[1], "rb").read()), None)
f = next(iter(bf.files.values()))
d = f.bytes if hasattr(f, "bytes") else f.read()
print(len(d), hashlib.sha1(bytes(d)).hexdigest())
''')
harap = f"{len(aliran)} {__import__('hashlib').sha1(aliran).hexdigest()}"
for cara in ("murni", "rust") if r is not None and "ng_lz4_buka_ke" in r._ada else ("murni",):
    h = subprocess.run([sys.executable, anak, f_bun, os.path.join(PY_APP, "_cadangan"), PY_APP, cara, AKAR],
                       capture_output=True, text=True, env=dict(os.environ))
    if h.returncode and "No module named" in h.stderr and "UnityPy" not in h.stderr.split("No module named")[1][:20]:
        print(f"  [lewat] UnityPy bawaan aplikasi butuh paket yang tidak terpasang: {h.stderr.strip().splitlines()[-1]}")
        break
    assert h.returncode == 0, h.stderr[-1500:]
    assert h.stdout.strip() == harap, (cara, h.stdout, harap)
else:
    print("  ok: UnityPy bawaan aplikasi membuka blok ke satu penampung, isi sama persis (LZ4 murni & Rust)")

# (3) bundle yang jelas melebihi memori HP dilewati dengan keterangan
asli = P.memori_tersedia
P.memori_tersedia = lambda: 50 << 20
besar = os.path.join(R, "besar.bundle")
with open(besar, "wb") as fh:
    fh.truncate(80 << 20)
k = P.cek_memori_bundle([besar])
assert k and k[0] >= 80 << 20 and k[1] == 50 << 20, k
assert P.cek_memori_bundle([f_bun]) is None, "bundle kecil tidak diperiksa"
# file aset biasa (bukan bundle) 80 MB: butuh ~100 MB, bukan 4x (dulu 320 MB -> salah dilewati)
aset = os.path.join(R, "sharedassets1.assets")
with open(aset, "wb") as fh:
    fh.truncate(80 << 20)
P.memori_tersedia = lambda: 150 << 20
assert P.cek_memori_bundle([aset]) is None, P.cek_memori_bundle([aset])
P.memori_tersedia = lambda: 90 << 20
assert P.cek_memori_bundle([aset]), "aset biasa yang tetap melebihi memori dilewati"
with open(besar, "r+b") as fh:
    fh.write(b"UnityFS\0")
P.memori_tersedia = lambda: 150 << 20
assert P.cek_memori_bundle([besar]), "bundle tanpa kepala terbaca: perkiraan isi 3x"
P.memori_tersedia = lambda: 4 << 30
assert P.cek_memori_bundle([besar]) is None
P.SET["unity_cek_memori"] = False
P.memori_tersedia = lambda: 1
assert P.cek_memori_bundle([besar]) is None
P.SET["unity_cek_memori"] = True
P.memori_tersedia = asli
print("  ok: bundle yang melebihi memori HP saat ini dilewati dengan keterangan (bisa dimatikan)")
print("LULUS")
