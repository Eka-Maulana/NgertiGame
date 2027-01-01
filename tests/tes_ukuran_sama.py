"""T1: bundle UnityFS hasil Inject berukuran sama persis dengan aslinya (blok pengisi, data lama dinolkan)."""
import os
import random
import struct as _st
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P  # noqa: E402

P.muat_pengaturan()
R = tempfile.mkdtemp(prefix="ng_ukuran_")


def ufs_lz(path, node_isi, codec=2, blok=0x20000, pad=True):
    aliran = b"".join(d for _, d in node_isi)
    bl, isi_blok = [], b""
    for k in range(0, len(aliran), blok):
        potong = aliran[k:k + blok]
        kd, f = P._kompres_unity(potong, codec)
        bl.append((len(potong), len(kd), f))
        isi_blok += kd
    info = b"\0" * 16 + _st.pack(">i", len(bl)) + b"".join(_st.pack(">IIH", u, c, f) for u, c, f in bl)
    off, nodes = 0, b""
    for nama, d in node_isi:
        nodes += _st.pack(">qqI", off, len(d), 0 if nama.endswith(".resS") else 4) + nama.encode() + b"\0"
        off += len(d)
    info += _st.pack(">i", len(node_isi)) + nodes
    flags = 0x200 if pad else 0
    k = b"UnityFS\0" + _st.pack(">I", 7) + b"5.x.x\0" + b"2022.3.10f1\0"
    pos = len(k)
    k += _st.pack(">qIII", 0, len(info), len(info), flags)
    k += b"\0" * ((-len(k)) % 16)
    k += info
    if pad:
        k += b"\0" * ((-len(k)) % 16)
    isi = bytearray(k + isi_blok)
    _st.pack_into(">q", isi, pos, len(isi))
    open(path, "wb").write(isi)


rnd = random.Random(5)
kata = [b"dialog", b"Halo", b"teks ", b"MonoBehaviour", b"\x00\x00\x01", b"m_Text", b"Ria", b"\x10\x00"]
serial = b"".join(rnd.choice(kata) for _ in range(90000))           # ~600 KB, mudah dikompres
tekstur = bytes(rnd.getrandbits(8) for _ in range(300000))           # acak: tidak terkompres
uji_ok = 0
for codec in (2, 1):
    for nama_kasus, ubah in (("lebih panjang", lambda d: d.replace(b"Halo", b"Halo, apa kabar", 400)),
                             ("lebih pendek", lambda d: d.replace(b"MonoBehaviour", b"MB", 300))):
        asli = os.path.join(R, f"asli{codec}.bundle")
        ufs_lz(asli, [("CAB-a", serial), ("CAB-a.resS", tekstur), ("CAB-b", serial[:5000])], codec=codec)
        ub = P.UfsBundle(asli)
        assert ub.codec_utama() == codec and ub.baca_node(1) == tekstur
        baru = os.path.join(R, f"baru{codec}.bundle")
        serial_baru = ubah(serial)
        ub.tulis(baru, {0: serial_baru})                 # cara lama: node baru tanpa kompresi di akhir -> lebih besar
        assert os.path.getsize(baru) != os.path.getsize(asli)
        hasil = P.ufs_samakan_ukuran(asli, baru)
        if codec == 2 and nama_kasus == "lebih panjang":   # LZ4 tidak cukup rapat: hanya muat dengan LZMA (aturan ketat)
            assert hasil is False and P.ufs_samakan_ukuran(asli, baru, codec=(1,)) is True
        else:
            assert hasil is True, (codec, nama_kasus)
        assert os.path.getsize(baru) == os.path.getsize(asli), (os.path.getsize(baru), os.path.getsize(asli))
        cek = P.UfsBundle(baru)
        assert cek.ukuran == os.path.getsize(baru)
        assert [n[3] for n in cek.node] == ["CAB-a", "CAB-a.resS", "CAB-b"]
        assert cek.baca_node(0) == serial_baru and cek.baca_node(1) == tekstur and cek.baca_node(2) == serial[:5000]
        try:
            import UnityPy
            env = UnityPy.load(baru)
            bf = list(env.files.values())[0]
            isi_bf = {k: v for k, v in bf.files.items()}
            assert sorted(isi_bf) == ["CAB-a", "CAB-a.resS", "CAB-b"], list(isi_bf)
            f0 = isi_bf["CAB-a"]
            f0.seek(0) if hasattr(f0, "seek") else None
            dat = f0.read_bytes(len(serial_baru)) if hasattr(f0, "read_bytes") else f0.bytes
            assert bytes(dat) == serial_baru
        except ImportError:
            pass
        uji_ok += 1
assert uji_ok == 4, uji_ok
print(f"  ok: {uji_ok} bundle (LZ4 & LZMA, terjemahan lebih panjang & pendek) dibuat sama persis ukurannya dan "
      "terbaca UnityPy")

# tidak muat: terjemahan jauh lebih besar daripada ruang yang tersedia -> False, file tidak diubah
asli = os.path.join(R, "kecil.bundle")
ufs_lz(asli, [("CAB-a", serial[:20000])], codec=2)
baru = os.path.join(R, "kecil_baru.bundle")
acak = bytes(rnd.getrandbits(8) for _ in range(60000))
P.UfsBundle(asli).tulis(baru, {0: acak})
ukuran_sebelum = os.path.getsize(baru)
assert P.ufs_samakan_ukuran(asli, baru) is False and os.path.getsize(baru) == ukuran_sebelum


# alur Inject: aturan aman 'ukuran_ketat' -> bundle yang tidak muat dikembalikan ke asli
class _Pr:
    def __init__(s, asli, kerja):
        s.asli_map, s.kerja = asli, kerja

    def cadangkan(s, p):
        return s.asli_map.get(p, p)


kerja = os.path.join(R, "kerja")
os.makedirs(kerja)
lap = P.Laporan()
e = {"file": "kecil.bundle::1", "path": "m_Text", "original": "a", "translation": "b"}
lap.dipakai = 1
pr = _Pr({baru: asli}, kerja)
P.unity_ukuran_sama(pr, [baru], {baru: [e]}, lap)
assert os.path.getsize(baru) == ukuran_sebelum and lap.dipakai == 1    # tanpa aturan: bundle besar tetap dipakai
P.aturan_aman_ubah(pr, ukuran_ketat=True)
P.unity_ukuran_sama(pr, [baru], {baru: [e]}, lap)
assert open(baru, "rb").read() == open(asli, "rb").read() and lap.dipakai == 0 and lap.dilewati, lap.dilewati
print("  ok: tidak muat -> bundle besar dipakai; dengan aturan 'ukuran_ketat' dikembalikan ke asli dan dilaporkan")
print("OK tes_ukuran_sama")
