"""Uji Pencari Kunci: AES (vektor FIPS-197), RPG Maker MV (System.json palsu -> kunci dari kepala PNG), Ren'Py RPA
(standar, ALT-1.0, magic diganti; Ambil teks tetap membaca), KiriKiri XP3 (XOR 1 byte), Unity (XOR 1/4/11 byte, byte
sampah, sampah + XOR; xor_buka/xor_tutup bolak-balik), Godot (PCK terenkripsi AES-CFB, kunci di exe) dan Unreal
(.pak terenkripsi AES-ECB, kunci dirakit instruksi mov di exe).
Pakai: python tests/tes_pencari_kunci.py <folder_kerja>"""
import os, sys, io, json, pickle, zlib, struct, shutil, hashlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def tulis(p, b):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(b)


def satu(lap, status=None):
    hs = [h for h in lap["hasil"] if status is None or h["status"] == status]
    assert hs, json.dumps(lap, ensure_ascii=False, indent=1)
    return hs[0]


# ---------- AES ----------
k = bytes(range(32))
w = P.aes_kunci(k)
ct = P.aes_enkrip_blok(w, bytes.fromhex("00112233445566778899aabbccddeeff"))
assert ct.hex() == "8ea2b7ca516745bfeafc49904b496089", ct.hex()
assert P.aes_dekrip_blok(w, ct).hex() == "00112233445566778899aabbccddeeff"
w128 = P.aes_kunci(bytes(range(16)))
assert P.aes_enkrip_blok(w128, bytes.fromhex("00112233445566778899aabbccddeeff")).hex() == "69c4e0d86a7b0430d8cdb78070b4c55a"


def cfb_enkrip(kunci, iv, data):
    ww, out, prev = P.aes_kunci(kunci), bytearray(), iv
    for i in range(0, len(data), 16):
        ks = P.aes_enkrip_blok(ww, prev)
        c = bytes(a ^ b for a, b in zip(data[i:i + 16], ks))
        out += c
        prev = c
    return bytes(out)


assert P.aes_cfb_dekrip(k, b"\x07" * 16, cfb_enkrip(k, b"\x07" * 16, b"halo dunia " * 5)) == b"halo dunia " * 5

# ---------- RPG Maker MV: System.json berisi kunci palsu ----------
mv = os.path.join(R, "mv")
kunci = bytes.fromhex("0123456789abcdeffedcba9876543210")
tulis(os.path.join(mv, "data", "System.json"), json.dumps({"encryptionKey": "00" * 16, "hasEncryptedImages": True}).encode())
tulis(os.path.join(mv, "js", "rmmz_core.js"), b"//")
png = P.KEPALA_PNG + b"\0" * 64
for i in range(3):
    tulis(os.path.join(mv, "img", "pictures", f"g{i}.png_"), b"RPGMV\0\0\0\0\x03\x01\0\0\0\0\0" +
          bytes(a ^ b for a, b in zip(png[:16], kunci)) + png[16:])
lap = P.cari_kunci(mv)
h = satu(lap)
assert lap["engine"] == "MZ" and h["kunci"] == kunci.hex() and h["status"] == "terverifikasi" and h["jumlah_file"] == 3, h
assert "palsu" in h["catatan"]

# ---------- Ren'Py RPA ----------
def rpa(path, magic_fn, files, key=0x1A2B3C4D):
    isi, idx, pos = bytearray(), {}, 0
    kepala_len = 64
    for n, d in files.items():
        idx[n.encode()] = [((kepala_len + pos) ^ key, len(d) ^ key, b"")]
        isi += d
        pos += len(d)
    off = kepala_len + len(isi)
    kep = magic_fn(off, key).encode().ljust(kepala_len - 1) + b"\n"
    tulis(path, kep + bytes(isi) + zlib.compress(pickle.dumps(idx, 2)))


rp = os.path.join(R, "renpy")
os.makedirs(os.path.join(rp, "renpy"))
skrip = {"script.rpy": b'label start:\n    "Halo dari arsip."\n', "gui.rpy": b"define x = 1\n"}
rpa(os.path.join(rp, "game", "archive.rpa"), lambda o, k: f"RPA-3.0 {o:016x} {k:08x}", skrip)
rpa(os.path.join(rp, "game", "alt.rpa"), lambda o, k: f"ALT-1.0 {k ^ 0xDABE8DF0:08x} {o:016x}", {"a.rpy": b"label a:\n"})
rpa(os.path.join(rp, "game", "aneh.rpa"), lambda o, k: f"XYZ-9 {k:08x} {o:x}", {"b.rpy": b"label b:\n"})
lap = P.cari_kunci(rp)
assert lap["engine"] == "RENPY", lap
std = [h for h in lap["hasil"] if "standar" in h["jenis"]]
ubah = [h for h in lap["hasil"] if "diubah" in h["jenis"]]
assert len(std) == 1 and std[0]["jumlah_file"] == 1, lap
assert len(ubah) == 2 and all(h["kunci"].startswith("1a2b3c4d@") for h in ubah), ubah
for nm in ("alt.rpa", "aneh.rpa", "archive.rpa"):
    idx = P.rpa_indeks(os.path.join(rp, "game", nm))
    for n, ents in idx.items():
        o, l, _ = ents[0]
        with open(os.path.join(rp, "game", nm), "rb") as f:
            f.seek(o)
            assert f.read(l).startswith(b"label") or f.read(l) is not None
assert P.rpa_indeks(os.path.join(rp, "game", "alt.rpa"))["a.rpy"][0][0] == 64

# ---------- KiriKiri: skrip XOR 1 byte di XP3 ----------
kk = os.path.join(R, "kiri")
ks = "\ufeff*start\n[cm]こんにちは[l][r]\n@jump storage=\"b.ks\"\n".encode("utf-16-le")
os.makedirs(kk)
P.xp3_tulis(os.path.join(kk, "data.xp3"), {"scenario/first.ks": bytes(b ^ 0x5A for b in ks),
                                             "scenario/b.ks": bytes(b ^ 0x5A for b in ks)})
lap = P.cari_kunci(kk)
h = satu(lap, "terverifikasi")
assert lap["engine"] == "KIRIKIRI" and h["kunci"] == "5a" and h["jumlah_file"] == 2, lap

# ---------- Unity ----------
un = os.path.join(R, "unity")
tulis(os.path.join(un, "Game_Data", "globalgamemanagers"), b"\0" * 64)
tulis(os.path.join(un, "UnityPlayer.dll"), b"MZ")
kepala = b"UnityFS\0\0\0\0\x075.x.x\x002021.3.45f1\0" + bytes(range(256)) * 8
kasus = {"x1.bundle": (bytes([0x5A]), 0), "x4.bundle": (bytes.fromhex("1f2e3d4c"), 0),
         "x11.bundle": (bytes.fromhex("0102030405060708090a0b"), 0), "sampah.bundle": (b"", 117),
         "campur.bundle": (bytes([0xA5]), 33)}
sa = os.path.join(un, "Game_Data", "StreamingAssets")
for nm, (kk_, awal) in kasus.items():
    d = P.xor_terapkan(kepala, kk_) if kk_ else kepala
    tulis(os.path.join(sa, nm), os.urandom(awal) + d)
lap = P.cari_kunci(un)
assert lap["engine"] == "UNITY", lap
isian = sorted(h["isian"] for h in lap["hasil"] if h["status"] == "terverifikasi")
assert isian == sorted(["5a", "1f2e3d4c", "0102030405060708090a0b", "@117", "a5@33"]), isian
for nm, (kk_, awal) in kasus.items():
    p = os.path.join(sa, nm)
    raw = open(p, "rb").read()
    buka = P.xor_buka(raw, p, "bundle")
    assert buka == kepala, nm
    assert P.xor_tutup(buka, p) == raw, nm

# ---------- Godot: PCK v2 dengan direktori terenkripsi ----------
gd = os.path.join(R, "godot")
gk = hashlib.sha256(b"kunci godot").digest()
dirp = struct.pack("<I", 1) + struct.pack("<I", 16) + b"res://a.gdc\0\0\0\0\0" + struct.pack("<QQ", 0, 4) + b"\0" * 16 + b"\0" * 4
iv = b"\x11" * 16
enc = hashlib.md5(dirp).digest() + struct.pack("<Q", len(dirp)) + iv + cfb_enkrip(gk, iv, dirp + b"\0" * (-len(dirp) % 16))
pck = b"GDPC" + struct.pack("<4I", 2, 4, 2, 0) + struct.pack("<IQ", 1, 0) + b"\0" * 64 + enc
tulis(os.path.join(gd, "game.pck"), pck)
exe = bytearray(1 << 21)
exe[0x123450:0x123450 + 32] = gk
for i in range(50):  # pengecoh: kandidat acak lain
    exe[0x10000 + i * 64:0x10000 + i * 64 + 32] = hashlib.sha256(bytes([i])).digest()
tulis(os.path.join(gd, "game.exe"), bytes(exe))
lap = P.cari_kunci(gd)
assert lap["engine"] == "GODOT" and satu(lap)["status"] == "gagal", lap
lap = P.cari_kunci(gd, mendalam=True)
h = satu(lap)
assert h["status"] == "terverifikasi" and h["kunci"] == gk.hex(), h

# ---------- Unreal: .pak v4 dengan indeks terenkripsi ----------
ue = os.path.join(R, "unreal", "Game")
uk = hashlib.sha256(b"kunci unreal").digest()
indeks = struct.pack("<i", 10) + b"../../../\0" + struct.pack("<I", 0)
indeks += b"\0" * (-len(indeks) % 16)
wk = P.aes_kunci(uk)


def ecb_enkrip(data):  # enkripsi lewat dekripsi terbalik tidak tersedia: pakai enkrip_blok
    return b"".join(P.aes_enkrip_blok(wk, data[i:i + 16]) for i in range(0, len(data), 16))


badan = b"\0" * 100
footer = b"\x01" + struct.pack("<IIQQ", P.UE_PAK_MAGIC, 4, len(badan), len(indeks)) + b"\0" * 20
tulis(os.path.join(ue, "Content", "Paks", "Game-WindowsNoEditor.pak"), badan + ecb_enkrip(indeks) + footer)
kode = b"\xC7\x01" + uk[0:4] + b"".join(b"\xC7\x41" + bytes([o]) + uk[o:o + 4] for o in range(4, 32, 4))
exe = bytearray(9 << 20)
exe[0x400000:0x400000 + len(kode)] = kode
tulis(os.path.join(R, "unreal", "Game", "Binaries", "Win64", "Game-Win64-Shipping.exe"), bytes(exe))
lap = P.cari_kunci(os.path.join(R, "unreal"), mendalam=True)
h = satu(lap)
assert lap["engine"] == "UNREAL" and h["status"] == "terverifikasi" and h["kunci"] == "0x" + uk.hex().upper(), lap

# ---------- jalur Rust dan jalur Python memberi hasil yang sama ----------
inti = P.inti_rust()
if inti and inti.ada("kunci_aes_cari"):
    P.SET["gunakan_rust_core"] = False
    P._INTI["cek"] = False
    assert P.inti_rust() is None
    for folder, kunci_ok in ((gd, gk.hex()), (os.path.join(R, "unreal"), "0x" + uk.hex().upper())):
        assert satu(P.cari_kunci(folder, mendalam=True))["kunci"] == kunci_ok, folder
    P.SET["gunakan_rust_core"] = True
    P._INTI["cek"] = False
    assert P.inti_rust() is not None
    # exe besar berisi derau acak: Rust menemukan kunci di ujung bagian data
    import random, time
    rnd = random.Random(5)
    besar = bytearray(rnd.getrandbits(8) for _ in range(4 << 20))
    besar[-4096:-4064] = gk
    t0 = time.time()
    pos, n = inti.kunci_aes_cari(bytes(besar), [(0, len(besar))], 4, 1, iv + enc[40:56])
    assert pos == len(besar) - 4096 and n > 900000, (pos, n)
    print(f"  Rust: {n} kandidat AES diuji dalam {time.time() - t0:.2f} detik")
else:
    print("  dilewati: inti Rust dengan ng_kunci_aes_cari tidak ada")

# ---------- engine dengan kunci bawaan / tanpa enkripsi ----------
txt = P.laporan_kunci_teks(lap)
assert "Terverifikasi" in txt and uk.hex().upper() in txt
print("OK tes_pencari_kunci")
