"""Uji lima alat berkas: periksa berkas/folder, uji format (bongkar-kemas-bandingkan), pindai terjemahan,
bandingkan folder, penampil hex. Pakai: python tests/tes_alat_berkas.py <folder_kerja>"""
import os, sys, shutil, struct, hashlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def ok(m):
    print("  ok: " + m)


def pck_v1(path, files):
    kepala = b"GDPC" + struct.pack("<4I", 1, 3, 5, 0) + b"\0" * 64 + struct.pack("<I", len(files))
    entri, data = b"", b""
    dasar = len(kepala) + sum(4 + len(n.encode()) + 32 for n in files)
    for n, d in files.items():
        nb = n.encode()
        entri += struct.pack("<I", len(nb)) + nb + struct.pack("<QQ", dasar + len(data), len(d)) + hashlib.md5(d).digest()
        data += d
    open(path, "wb").write(kepala + entri + data)


def ufs_buat(path, node_isi, blok=7):
    aliran = b"".join(d for _, d in node_isi)
    bl = [(len(aliran[k:k + blok]), len(aliran[k:k + blok]), 0x40) for k in range(0, len(aliran), blok)]
    info = b"\0" * 16 + struct.pack(">i", len(bl)) + b"".join(struct.pack(">IIH", u, c, f) for u, c, f in bl)
    off, nodes = 0, b""
    for nama, d in node_isi:
        nodes += struct.pack(">qqI", off, len(d), 4 if not nama.endswith(".resS") else 0) + nama.encode() + b"\0"
        off += len(d)
    info += struct.pack(">i", len(node_isi)) + nodes
    k = b"UnityFS\0" + struct.pack(">I", 7) + b"5.x.x\0" + b"2021.3.1f1\0"
    k += struct.pack(">qIII", 0, len(info), len(info), 0x200)
    k += b"\0" * ((-len(k)) % 16) + info
    k += b"\0" * ((-len(k)) % 16)
    open(path, "wb").write(k + aliran)


g = os.path.join(R, "game")
os.makedirs(os.path.join(g, "data"))
isi_xp3 = {"scenario/first.ks": "[cm]こんにちは、世界。今日はいい天気ですね。\n".encode("utf-16-le"),
           "image/bg.png": b"\x89PNG" + b"z" * 300, "system/Config.tjs": b"var a = 1;\n" * 20}
P.xp3_tulis(os.path.join(g, "data.xp3"), isi_xp3)
pck_v1(os.path.join(g, "game.pck"), {"res://a.tscn": b'text = "Hello"\n', "res://b.png": b"\x89PNG" + b"q" * 50,
                                     "res://c.gd": b"extends Node\n" * 9})
ufs_buat(os.path.join(g, "data", "data.unity3d"), [("CAB-1", b"SERIAL-ASLI-111"), ("CAB-1.resS", b"TEKSTUR" * 9),
                                                   ("CAB-2", b"SERIAL-DUA")])
P.ue_pak_tulis(os.path.join(g, "Game-P.pak"), "../../../", {"Game/Content/Localization/en/Game.locres": b"LOCRES" * 30,
                                                           "Game/Content/x.txt": b"hello world"})
open(os.path.join(g, "rusak.xp3"), "wb").write(P.XP3_MAGIC + b"\0" * 20)
open(os.path.join(g, "acak.bin"), "wb").write(os.urandom(70000))
open(os.path.join(g, "salah_kode.txt"), "w", encoding="utf-8").write("ã“ã‚“ã«ã¡ã¯ ï¼ Ã©tÃ© â€œhaloâ€\n")

# ---------- 1) periksa berkas & folder ----------
h = P.periksa_berkas(os.path.join(g, "data.xp3"))
assert h["format"] == "Arsip XP3" and h["engine"] == "Kirikiri" and h["isi"]["jumlah berkas"] == 3 and h["status"] == "SEHAT", h
assert h["sha256"] == hashlib.sha256(open(os.path.join(g, "data.xp3"), "rb").read()).hexdigest()
assert P.periksa_berkas(os.path.join(g, "game.pck"))["isi"]["jumlah berkas"] == 3
assert P.periksa_berkas(os.path.join(g, "data", "data.unity3d"))["isi"]["jumlah node"] == 3
hp = P.periksa_berkas(os.path.join(g, "Game-P.pak"))
assert hp["format"] == "Arsip PAK" and hp["isi"]["jumlah berkas"] == 2, hp
assert P.periksa_berkas(os.path.join(g, "rusak.xp3"))["status"] == "MASALAH"
ha = P.periksa_berkas(os.path.join(g, "acak.bin"))
assert ha["status"] == "PERINGATAN" and "terenkripsi" in ha["catatan"][0], ha
hk = P.periksa_berkas(os.path.join(g, "salah_kode.txt"))
assert any("mojibake" in c for c in hk["catatan"]), hk
r, detail = P.periksa_folder(g)
assert r["berkas"] == 7 and r["masalah"] == 1 and r["peringatan"] >= 2, r
teks = "\n".join(P.laporan_periksa_folder(r, detail))
assert "rusak.xp3" in teks and "Berkas terbesar" in teks
ok("periksa berkas/folder: format, engine, SHA-256, isi arsip, berkas rusak, isi acak/terenkripsi, salah kode")

# ---------- 2) uji format ----------
for nama, fmt in (("data.xp3", "Arsip XP3"), ("game.pck", "Arsip PCK"), ("Game-P.pak", "Arsip PAK"),
                  (os.path.join("data", "data.unity3d"), "Bundle UnityFS")):
    rr, baris = P.uji_format(os.path.join(g, nama), mode="semua")
    assert rr["format"] == fmt and rr["diuji"] >= 2 and rr["beda"] == 0 and rr["kepala_dikenali"], (nama, rr, baris)
rr, baris = P.uji_format(os.path.join(g, "data.xp3"), mode="acak", n=2, seed=7)
rr2, baris2 = P.uji_format(os.path.join(g, "data.xp3"), mode="acak", n=2, seed=7)
assert rr["diuji"] == 2 and [b[0] for b in baris] == [b[0] for b in baris2]
rr, baris = P.uji_format(os.path.join(g, "data.xp3"), nama="first.ks")
assert [b[0] for b in baris] == ["scenario/first.ks"]
rr, baris = P.uji_format(os.path.join(g, "game.pck"), mode="semua")
assert rr["berkas_sama_persis"] in (True, False), rr   # dilaporkan; perataan bisa beda dari pembuat aslinya
rr, baris = P.uji_format(os.path.join(g, "data.xp3"), mode="semua", batas_kb=0.2)
assert all(b[1] <= 205 for b in baris), baris
# Wolf: inti Rust tiruan (arsip = nama\0isi per baris), kemas ulang lewat wolf_arsip_ganti
class _IntiWolf:
    def ada(s, n): return True
    def wolf_arsip_buka(s, raw): return [tuple(x.split(b"\0", 1)) for x in raw.split(b"\n") if x]
    def wolf_arsip_ganti(s, raw, ganti):
        isi = dict(s.wolf_arsip_buka(raw)); isi.update(ganti)
        return b"\n".join(k + b"\0" + v for k, v in isi.items())
fw = os.path.join(R, "Data.wolf")
open(fw, "wb").write(b"BasicData\\Game.dat\0DATA1\nMapData\\Map001.mps\0MAPISI")
lama_inti = P.inti_rust
P.inti_rust = lambda: _IntiWolf()
try:
    rr, baris = P.uji_format(fw, mode="semua")
finally:
    P.inti_rust = lama_inti
assert rr["format"] == "Arsip Wolf" and rr["diuji"] == 2 and rr["beda"] == 0, (rr, baris)
try:
    P.uji_format(os.path.join(g, "acak.bin"))
    raise AssertionError("format tak dikenal harus ditolak")
except ValueError:
    pass
assert "cocok" in "\n".join(P.laporan_uji_format("x", rr, baris))
assert not os.path.exists(os.path.join(P.KERJA, "_alat", "_uji_format"))
ok("uji format: XP3, PCK, PAK, UnityFS, Wolf dibongkar-dikemas-dibandingkan SHA-256; satu/acak (seed sama = pilihan sama)/nama/batas ukuran")


# ---------- 3) pindai terjemahan ----------
class _Pr:
    engine = "RENPY"
    nama = "Uji"
    kerja = os.path.join(R, "kerja")


es = [{"original": "Hello [name]!", "translation": "Halo!"},
      {"original": "Good morning.", "translation": "Selamat pagi, ini kalimat yang sengaja dibuat sangat panjang sekali."},
      {"original": "Yes", "translation": "Ya"}, {"original": "Yes", "translation": "Iya"},
      {"original": "Thank you", "translation": "Thank you"}, {"original": "Bye", "translation": ""},
      {"original": "123", "translation": "123"}]
lama = P.muat_entries
P.muat_entries = lambda pr: {"entries": es, "engine": "RENPY"}
try:
    hs = P.pindai_terjemahan(_Pr(), batas=40)
    os.makedirs(_Pr.kerja, exist_ok=True)
    kode0 = {t["kode"] for t in P.audit_qa_lokal(_Pr(), tulis=False)["temuan"]}
    P.SET["pindai_batas_baris"] = 40
    lap = P.audit_qa_lokal(_Pr(), tulis=False)["temuan"]
    kode1 = {(t["indeks"], t["kode"]) for t in lap}
finally:
    P.muat_entries = lama
    P.SET.pop("pindai_batas_baris", None)
assert "BARIS_TERLALU_PANJANG" not in kode0 and "TERJEMAHAN_TIDAK_SAMA" not in kode0, kode0
assert (1, "BARIS_TERLALU_PANJANG") in kode1 and (2, "TERJEMAHAN_TIDAK_SAMA") in kode1, kode1
k = {a: [x[0] for x in b] for a, b in hs["kategori"].items()}
assert k["kode berubah"] == [0] and k["baris terlalu panjang"] == [1] and k["tidak konsisten"] == [2, 3], k
assert k["sama dengan asli"] == [4] and k["kosong"] == [5], k
assert "kode berubah: 1" in "\n".join(P.laporan_pindai_terjemahan(_Pr(), hs))
ok("pindai terjemahan: kode berubah, terlalu panjang, tidak konsisten, sama dengan asli, kosong; batasnya ikut ke Cek mutu")

# ---------- 4) bandingkan folder ----------
a, b, patch = os.path.join(R, "a"), os.path.join(R, "b"), os.path.join(R, "patch")
for d in (a, b):
    os.makedirs(os.path.join(d, "sub"))
open(os.path.join(a, "sama.txt"), "w").write("x")
open(os.path.join(b, "sama.txt"), "w").write("x")
open(os.path.join(a, "sub", "ubah.txt"), "w").write("lama")
open(os.path.join(b, "sub", "ubah.txt"), "w").write("baru")
open(os.path.join(a, "hilang.txt"), "w").write("h")
open(os.path.join(b, "baru.txt"), "w").write("n")
open(os.path.join(b, "log.tmp"), "w").write("t")
hb = P.bandingkan_folder(a, b, abaikan="*.tmp", salin_ke=patch)
assert hb["berubah"] == ["sub/ubah.txt"] and hb["baru"] == ["baru.txt"] and hb["hilang"] == ["hilang.txt"], hb
assert hb["disalin"] == 2 and open(os.path.join(patch, "sub", "ubah.txt")).read() == "baru"
try:
    P.bandingkan_folder(a, b, salin_ke=b)
    raise AssertionError("tujuan salinan tidak boleh sama")
except ValueError:
    pass
ok("bandingkan folder: berubah/baru/hilang, pola abaikan, salin jadi folder patch")

# ---------- 5) penampil hex ----------
f = os.path.join(g, "data.xp3")
hx = P.hex_lihat(f, 0, 64)
assert hx["baris"][0][0] == 0 and hx["baris"][0][1].startswith("58 50 33") and hx["baris"][0][2].startswith("XP3")
assert P.hex_lihat(f, 37, 16)["offset"] == 32
raw = open(f, "rb").read()
assert P.hex_cari(f, "58 50 33", "hex") == 0
t = os.path.join(R, "sjis.bin")
open(t, "wb").write(b"\0" * 100 + "こんにちは".encode("cp932") + b"\0" * 10 + "abc".encode("utf-16-le"))
assert P.hex_cari(t, "こんにちは", "sjis") == 100 and P.hex_cari(t, "abc", "utf16") == 120
assert P.hex_cari(t, "こんにちは", "sjis", mulai=101) == -1 and P.hex_cari(t, "こんにちは", "sjis", mulai=200, mundur=True) == 100
assert raw.find(b"XP3") == 0
ok("penampil hex: baris per 16 byte, cari UTF-8/Shift-JIS/UTF-16/hex maju dan mundur")
print("LULUS")
