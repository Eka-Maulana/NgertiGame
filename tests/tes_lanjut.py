"""Uji perbaikan versi 1.3: simpan_json aman antar-thread, .rpyc berisi defaultdict, Godot RSCC (FastLZ/Deflate),
MonoBehaviour Unity tanpa typetree (pindai biner), teks KiriKiri tersamar/XOR, arsip RGSS lewat mmap, dan inti Rust
(bila libngerti_core tersedia: hasil wajib sama persis dengan jalur Python).
Pakai: python tests/tes_lanjut.py <folder_kerja>"""
import os, sys, json, io, struct, zlib, random, pickle, collections, threading, contextlib
R = os.path.abspath(sys.argv[1]); os.environ["PENERJEMAH_ROOT"] = R; os.environ["PENERJEMAH_TES"] = "1"
os.makedirs(R, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
lulus = []


def ok(nama):
    lulus.append(nama)
    print("  ok:", nama)


# ---------- simpan_json: dict diubah thread lain saat ditulis ----------
data = {i: i for i in range(20000)}
berhenti = threading.Event()


def pengacau():
    i = 0
    while not berhenti.is_set():
        data[100000 + i % 50] = i
        data.pop(100000 + (i + 25) % 50, None)
        i += 1


t = threading.Thread(target=pengacau)
t.start()
f = os.path.join(R, "aman", "x.json")
try:
    for _ in range(30):
        P.simpan_json(f, data, rapat=True, ringan=True)
finally:
    berhenti.set()
    t.join()
assert isinstance(json.load(open(f)), dict)
assert not [x for x in os.listdir(os.path.dirname(f)) if x.endswith(".tmp")]
ok("simpan_json aman saat dict berubah")

# ---------- .rpyc: defaultdict/OrderedDict/deque ----------
d = {"x": collections.defaultdict(list), "o": collections.OrderedDict(a=1), "q": collections.deque([1, 2], 5)}
d["x"]["a"].append(1)
for proto in (0, 2, 4):
    r = P._UnpickleRenpy(io.BytesIO(pickle.dumps(d, proto)), encoding="bytes").load()
    assert r["x"] == {"a": [1]} and r["o"] == {"a": 1} and list(r["q"]) == [1, 2], r
ok("rpyc defaultdict (TypeError 'type' object is not iterable)")


# ---------- FastLZ & RSCC ----------
def fl1_enc(data):
    out, i, lit, n = bytearray(), 0, bytearray(), len(data)

    def flush():
        nonlocal lit
        while lit:
            ch = lit[:32]
            out.append(len(ch) - 1)
            out.extend(ch)
            lit = lit[32:]
    while i < n:
        best = (0, 0)
        for dd in range(1, min(i, 400) + 1):
            L = 0
            while i + L < n and L < 264 and data[i - dd + L] == data[i + L]:
                L += 1
            if L > best[0]:
                best = (L, dd)
        if best[0] >= 3 and i > 0:
            flush()
            L, dd = best
            dist, ln = dd - 1, L - 3
            if ln < 6:
                out.append(((ln + 1) << 5) | (dist >> 8))
            else:
                out.append((7 << 5) | (dist >> 8))
                out.append(ln - 6)
            out.append(dist & 255)
            i += L
        else:
            lit.append(data[i])
            i += 1
    flush()
    return bytes(out)


random.seed(1)
contoh = bytes(random.choice(b"abcAB  ") for _ in range(1500)) + b"x" * 300
enk = fl1_enc(contoh)
assert P.fastlz_buka(enk, len(contoh)) == contoh
blob = b"RSRC" + bytes(random.randrange(256) for _ in range(9000))
assert P.gd_buka_rscc(P.gd_kemas_rscc(blob)) == blob
bs = 4096
parts = [fl1_enc(blob[i:i + bs]) for i in range(0, len(blob) // bs * bs + 1, bs)]
rs = (b"RSCC" + struct.pack("<III", 0, bs, len(blob)) + struct.pack(f"<{len(parts)}I", *map(len, parts)) +
      b"".join(parts) + b"RSCC")
assert P.gd_buka_rscc(rs) == blob
ok("Godot RSCC FastLZ/Deflate")


# ---------- Unity MonoBehaviour tanpa typetree ----------
def us(t):
    b = t.encode()
    return struct.pack("<I", len(b)) + b + b"\0" * ((4 - len(b) % 4) % 4)


raw = (b"\1" * 12 + b"\1\0\0\0" + b"\2" * 12 + us("NamaObj") + struct.pack("<i", 5) + us("Halo, apa kabar?") +
       us("btn_ok") + us("こんにちは") + struct.pack("<f", 1.5))
r = P.unity_pindai_biner(raw)
assert [t for _, _, t in r] == ["Halo, apa kabar?", "こんにちは"], r
g = {o: (u, "Hai juga, kawan baru!" if "Halo" in t else "Halo") for o, u, t in r}
raw2 = P.unity_ganti_biner(raw, g)
assert [t for _, _, t in P.unity_pindai_biner(raw2, saring=False)] == ["NamaObj", "Hai juga, kawan baru!", "btn_ok", "Halo"]
assert raw2[-4:] == raw[-4:] and len(raw2) % 4 == 0
ok("Unity pindai biner + tulis ulang panjang/padding")

# ---------- KiriKiri ----------
t = "*start\n[cm]こんにちは[p]\n".encode("utf-16-le")
n = len(t) // 2
ch = struct.unpack(f"<{n}H", t)
m0 = b"\xfe\xfe\x00\xff\xfe" + struct.pack(f"<{n}H", *[c ^ (((c & 0xFE) << 8) ^ 1) if c >= 0x20 else c for c in ch])
m1 = b"\xfe\xfe\x01\xff\xfe" + struct.pack(f"<{n}H", *[((c & 0xAAAA) >> 1) | ((c & 0x5555) << 1) for c in ch])
z = zlib.compress(b"\xff\xfe" + t)
m2 = b"\xfe\xfe\x02\xff\xfe" + struct.pack("<QQ", len(z), len(t) + 2) + z
for m in (m0, m1):
    assert P.kiri_buka_teks(m) == b"\xff\xfe" + t
assert P.kiri_buka_teks(m2)[2:].endswith(t)
assert P.kiri_coba_buka(bytes(b ^ 0x5A for b in b"\xff\xfe" + t))[1] == 0x5A
assert P.kiri_coba_buka(bytes(b ^ 0x33 for b in "*start\n[cm]テスト\n".encode("cp932")))[1] == 0x33
assert P.kiri_coba_buka(bytes(range(256)) * 3) is None
ok("KiriKiri teks tersamar FE FE & XOR 1 byte")


# ---------- RGSS ----------
def buat_rgss3(path, files, seed=0x1234):
    key = (seed * 9 + 3) & 0xFFFFFFFF
    kb = key.to_bytes(4, "little")
    head = b"RGSSAD\0\x03" + struct.pack("<I", seed)
    idx_len = sum(16 + len(n.encode()) for n in files) + 16
    off = len(head) + idx_len
    idx, body = b"", b""
    for i, (nama, isi) in enumerate(files.items()):
        nb = nama.encode()
        fk = 0xABCD0000 + i
        idx += struct.pack("<IIII", off ^ key, len(isi) ^ key, fk ^ key, len(nb) ^ key)
        idx += bytes(b ^ kb[j % 4] for j, b in enumerate(nb))
        body += P._rgss_dekripsi_k(isi, fk)[0]
        off += len(isi)
    idx += struct.pack("<IIII", key, key, key, key)
    open(path, "wb").write(head + idx + body)


isi = {"Data\\Map001.rvdata2": bytes(random.randrange(256) for _ in range(200003)), "Data\\System.rvdata2": b"abc",
       "..\\jahat.txt": b"x"}
arsip = os.path.join(R, "Game.rgss3a")
inti_asli = P.inti_rust
P.inti_rust = lambda paksa=False: None
buat_rgss3(arsip, isi)
tuj = os.path.join(R, "rgss_py")
assert P.buka_rgss_arsip(arsip, tuj) == 2
assert open(os.path.join(tuj, "Data", "Map001.rvdata2"), "rb").read() == isi["Data\\Map001.rvdata2"]
assert not os.path.exists(os.path.join(R, "jahat.txt"))
ok("RGSS lewat mmap (Python)")
P.inti_rust = inti_asli

# ---------- inti Rust: wajib identik dengan Python ----------
inti = P.inti_rust(paksa=True)
if inti is None:
    print("  [lewati] libngerti_core tidak ada (", P._INTI["info"], ")")
else:
    tuj2 = os.path.join(R, "rgss_rs")
    assert inti.rgss_ekstrak(arsip, tuj2) == 2
    assert open(os.path.join(tuj2, "Data", "Map001.rvdata2"), "rb").read() == isi["Data\\Map001.rvdata2"]
    d = bytes(random.randrange(256) for _ in range(1003))
    P.inti_rust = lambda paksa=False: None
    py = P._rgss_dekripsi_k(d, 0xDEADBEEF)
    P.inti_rust = inti_asli
    assert inti.rgss_dekripsi(d, 0xDEADBEEF) == py[0]
    assert inti.xor(d, 0x5A) == bytes(b ^ 0x5A for b in d)
    P.inti_rust = lambda paksa=False: None
    py_u = P.unity_pindai_biner(raw, saring=False)
    P.inti_rust = inti_asli
    assert inti.unity_pindai(raw) == py_u and P.unity_pindai_biner(raw) == [x for x in py_u if x[2] in ("Halo, apa kabar?", "こんにちは")]
    assert inti.fastlz_buka(enk, len(contoh)) == contoh
    cari = inti.pencocok(["勇者", "魔王", "", "魔王城"])
    assert cari("勇者よ、魔王城へ行け") == [0, 1, 3]
    ok("inti Rust identik dengan Python")

# ---------- penyimpanan: cek ruang, bersihkan cache, kelola proyek ----------
import shutil as _sh
_du = _sh.disk_usage
P.shutil.disk_usage = lambda p: type("U", (), {"free": 100 * 1048576})()
assert P.cek_ruang(R, 10 * 1048576, 2.5, "uji") is True
assert P.cek_ruang(R, 60 * 1048576, 2.5, "uji") is False
P.shutil.disk_usage = _du
kj = os.path.join(P.KERJA, "GameUji")
os.makedirs(os.path.join(kj, "teks"), exist_ok=True)
os.makedirs(os.path.join(kj, "_kemas"), exist_ok=True)
os.makedirs(os.path.join(kj, "kompres", "sedang"), exist_ok=True)
open(os.path.join(kj, "_kemas", "x.bin"), "wb").write(b"0" * 5000)
open(os.path.join(kj, "kompres", "sedang", "a.png"), "wb").write(b"0" * 3000)
open(os.path.join(kj, "translate.json.tmp"), "wb").write(b"0" * 100)
P.simpan_json(os.path.join(kj, "teks", "01.json"), {"entries": [{"original": "a", "translation": "b"}, {"original": "c", "translation": ""}]})
h = P.bersihkan_cache("aman")
assert h["dibebaskan"] >= 5100 and not os.path.exists(os.path.join(kj, "_kemas"))
assert os.path.exists(os.path.join(kj, "kompres")) and os.path.exists(os.path.join(kj, "teks", "01.json"))
P.bersihkan_cache("menyeluruh")
assert not os.path.exists(os.path.join(kj, "kompres")) and os.path.exists(os.path.join(kj, "teks", "01.json"))
pk = [x for x in P.daftar_proyek_kelola() if x["nama"] == "GameUji"][0]
assert pk["total"] == 2 and pk["selesai"] == 1 and pk["persen"] == 50 and pk["status"] == "aktif"
try:
    P.hapus_proyek("..")
    raise AssertionError("nama .. harus ditolak")
except ValueError:
    pass
P.hapus_proyek("GameUji")
assert not os.path.exists(kj)
ok("penyimpanan: cek ruang, pembersih cache, kelola proyek")

# ---------- kompres: tileset hanya lossless ----------
assert P.POLA_GAMBAR_PETAK.search("img/tilesets/Outside_A1.png") and P.POLA_GAMBAR_PETAK.search("www/img/characters/Actor1.png")
assert not P.POLA_GAMBAR_PETAK.search("img/pictures/Title.png")
ok("kompres: pola gambar petak")

# ---------- APK web: OCG_TILE_FIX, layar, gamepad (idempoten) ----------
html = (b"<!DOCTYPE html><html><head><meta charset='UTF-8'></head><body>"
        b"<script type='text/javascript' src='js/libs/pixi.js'></script><script type='text/javascript' src='js/main.js'></script></body></html>")
cfg = P.konfigurasi_pad({"kontrol": "touchscreen", "tipe_pad": "analog", "cheat": True, "layar": "stretch",
                         "tombol_tambahan": [{"label": "MAP<", "keyCode": 77, "key": "m"}, {"label": "x", "keyCode": "salah"}]})
assert cfg["controlMode"] == "touchscreen" and cfg["autoDash"] and cfg["cheatEnabled"] and len(cfg["buttons"]) == 4
h1 = P.sisip_ocg_web(html, "MV", "tajam", "stretch", cfg)
assert P.sisip_ocg_web(h1, "MV", "tajam", "stretch", cfg) == h1
assert h1.index(b"OCG_TILE_FIX") < h1.index(b"js/main.js") and b"SCALE_MODES.NEAREST" in h1 and b"ocg-stretch-style" in h1
assert h1.index(b"ocg-base-touch-style") < h1.index(b"</head>") and h1.index(b"ocg_gamepad.js") > h1.index(b"js/main.js")
h2 = P.sisip_ocg_web(h1, "MZ", "halus", "normal", None)
assert b"pixelated" not in h2 and b"ocg_gamepad" not in h2 and b"ocg-stretch" not in h2 and h2.count(b"OCG_TILE_FIX -->") == 2
assert "__OCG_GAMEPAD_LOADED__" in P.JS_OCG_GAMEPAD and "stopPropagation" in P.JS_OCG_GAMEPAD
ok("APK web: perbaikan tileset, layar & gamepad")

# ---------- kode \N[1] rusak: dipulihkan otomatis ----------
assert P.perbaiki_kode_rpgm(r"\N[1]「こんにちは」", r"[1]「Halo」") == r"\N[1]「Halo」"
assert P.perbaiki_kode_rpgm(r"\n[1]「やあ」", r"\[1]「Hai」") == r"\n[1]「Hai」"
assert P.perbaiki_kode_rpgm(r"\N[1]は\V[3]G", r"N[1] punya V[3]G") == r"\N[1] punya \V[3]G"
assert P.perbaiki_kode_rpgm(r"\N[1]", "\\\\N[1] ok") == r"\N[1] ok"
assert P.perbaiki_kode_rpgm("Item [1]", "Barang [1]") == "Barang [1]"
assert P.ganti_aman("X", r"\N[1]", "aXb") == r"a\N[1]b"
ok("pulihkan kode \\N[x]/\\V[x] & ganti aman")

# ---------- LZString (save MV) cocok dengan pustaka JS ----------
for t in ("", "a", '{"party":{"_gold":5}}', "勇者よ🎮" * 40 + "abcabcabc"):
    assert P.lz_buka_base64(P.lz_kompres_base64(t)) == t
assert P.lz_kompres_base64("hello") == "BYUwNmD2Q===" and P.lz_buka_base64("BYUwNmD2Q===") == "hello"
sv = {"party": {"_gold": 10}, "system": {"_saveEnabled": False}, "switches": {"_data": {"@a": [None, False]}},
      "variables": {"_data": [0]}, "player": {}}
uh = P.ubah_save_mv(sv, {"gold": 777, "save_dimana_saja": True, "switch_on": [3], "variabel": {"2": 9}, "teleport": ["5", "1", "2"]})
assert sv["party"]["_gold"] == 777 and sv["switches"]["_data"]["@a"][3] is True and sv["variables"]["_data"][2] == 9
assert sv["player"]["_newMapId"] == 5 and sv["system"]["_saveEnabled"] and len(uh) == 5
ok("LZString & ubah save MV/MZ")

# ---------- Ruby Marshal 4.8 tanpa Ruby: tulis ulang identik ----------
dump = bytes.fromhex(  # dibuat Ruby: Marshal.dump([0,122,-123,-6,s,s,:abc,:abc,3.5,2**120,{1=>true},true]) + Marshal.dump(Game_Party)
    "04085b116900697f698069f549220be58b87e88085063a06455440063a086162633b066608332e356c2b0d00000000000000000000"
    "0000000000017b066906545404086f3a0f47616d655f5061727479063a0a40676f6c646902e803")
ob = P.marshal_baca_semua(dump)
assert P.marshal_tulis_semua(ob) == dump
assert P.ubah_save_rgss(ob, {"gold": 50000}) == ["gold = 50000"] and ob[1].ivar["@gold"] == 50000
ob2 = P.marshal_baca_semua(P.marshal_tulis_semua(ob))
assert ob2[1].ivar["@gold"] == 50000 and ob2[0][4] is ob2[0][5] and ob2[0][9] == 2 ** 120 and ob2[0][4].b.decode() == "勇者"
ok("Ruby Marshal baca/tulis (save XP/VX/Ace)")

# ---------- Asisten QA: tahap A (lokal), tahap B (AI tiruan), terapkan saran ----------
class _PrQA:
    engine, nama = "MV", "QA"
    kerja = os.path.join(R, "_kerja", "QA")
os.makedirs(_PrQA.kerja, exist_ok=True)
_dq = {"engine": "MV", "entries": [
    {"file": "Map001.json", "path": "events/1/0", "kind": "dialog", "original": r"\N[1]「行くぞ」", "translation": "[1]「Ayo」", "pembicara": "Taro"},
    {"file": "Map001.json", "path": "events/1/1", "kind": "dialog", "original": "お前は誰だ？", "translation": "Siapa Anda?", "pembicara": "Taro"},
    {"file": "Map001.json", "path": "events/1/2", "kind": "dialog", "original": "魔王を倒せ", "translation": "魔王を倒せ", "pembicara": "Raja"},
    {"file": "Map001.json", "path": "events/1/3", "kind": "dialog", "original": "勇者よ", "translation": "Wahai pahlawan", "pembicara": "Raja"}]}
_asli_fn = (P.muat_entries, P.simpan_teks, P.baca_istilah, P.baca_ringkasan, P.pola_engine)
P.muat_entries = lambda pr: _dq
P.simpan_teks = lambda pr, data, **k: None
P.baca_istilah = lambda pr: [("勇者", "Pahlawan Agung")]
P.baca_ringkasan = lambda pr: ("CERITA: Taro melawan raja iblis.", [("Taro", "Taro", "gender: pria")])
P.pola_engine = lambda pr: P.KODE_RPGM
lq = P.audit_qa_lokal(_PrQA)
kode = sorted(t["kode"] for t in lq["temuan"])
assert kode == ["BELUM_DITERJEMAHKAN", "ISTILAH_TIDAK_KONSISTEN", "TAG_RUSAK"], kode
assert [t for t in lq["temuan"] if t["kode"] == "TAG_RUSAK"][0]["saran_perbaikan"] == r"\N[1]「Ayo」"
assert P.qa_perbaiki_tag(_PrQA) == 1 and _dq["entries"][0]["translation"] == r"\N[1]「Ayo」"
assert P.audit_gaya_ai(_PrQA) == 1
lq = json.load(open(os.path.join(_PrQA.kerja, "laporan_qa.json"), encoding="utf-8"))
g = [t for t in lq["temuan"] if t["kode"] == "GAYA_BAHASA"][0]
assert P.qa_terapkan_saran(_PrQA, [g["indeks"]]) == 1 and _dq["entries"][g["indeks"]]["translation"] == g["saran_perbaikan"]
assert _dq["entries"][g["indeks"]]["riwayat"][0]["t"] == g["terjemahan"]
P.muat_entries, P.simpan_teks, P.baca_istilah, P.baca_ringkasan, P.pola_engine = _asli_fn
ok("Asisten QA tahap A & B, terapkan saran")

# ---------- Atlas / sprite sheet ----------
from PIL import Image as _Im
_at = _Im.new("RGBA", (512, 256), (0, 0, 0, 0))
for (x, y, w, h) in [(10, 10, 120, 40), (200, 20, 150, 60), (40, 150, 300, 80)]:
    _at.paste((255, 0, 0, 255), (x, y, x + w, y + h))
k = sorted(P.atlas_dari_alpha(_at))
assert len(k) == 3, k
for (x, y, w, h), (ex, ey, ew, eh) in zip(k, sorted([(10, 10, 120, 40), (200, 20, 150, 60), (40, 150, 300, 80)])):
    assert abs(x - ex) <= 3 and abs(y - ey) <= 3 and abs(w - ew) <= 4 and abs(h - eh) <= 4, (x, y, w, h)
assert P.atlas_dari_alpha(_Im.new("RGB", (300, 300))) == []
gdx = "\nui.png\nsize: 512,256\nformat: RGBA8888\nfilter: Linear,Linear\nrepeat: none\ntombol\n  rotate: false\n  xy: 10, 10\n  size: 120, 40\nlabel\n  rotate: true\n  xy: 200, 20\n  size: 60, 150\n"
assert P._atlas_libgdx(gdx, "ui.png") == [(10, 10, 120, 40), (200, 20, 150, 60)]
assert P._atlas_libgdx(gdx, "lain.png") == []
tp = {"frames": {"a.png": {"frame": {"x": 1, "y": 2, "w": 30, "h": 20}}, "b.png": {"frame": {"x": 40, "y": 2, "w": 20, "h": 30}, "rotated": True}}, "meta": {"image": "ui.png"}}
assert P._atlas_json(tp, "ui.png") == [(1, 2, 30, 20), (40, 2, 30, 20)]
import plistlib
pl = plistlib.dumps({"frames": {"a": {"frame": "{{5,6},{70,30}}", "rotated": False}, "b": {"textureRect": "{{80,6},{20,50}}", "textureRotated": True}}})
assert P._atlas_plist(pl) == [(5, 6, 70, 30), (80, 6, 50, 20)]
assert P.atlas_kotak(None, "img/biasa.png", _at) == []          # nama tidak berbau atlas, tanpa metadata
assert len(P.atlas_kotak(None, "img/ui_atlas.png", _at)) == 3
# pemetaan balik: AI menandai tulisan di sel pertama, kotak harus jatuh di potongan aslinya
_kot = [(10, 10, 120, 40), (200, 20, 150, 60), (40, 150, 300, 80)]
lembar, tata = P._atlas_lembar(_at, _kot)
(ox, oy, ow, oh), (px, py, pw, ph), s = tata[1]
LW, LH = lembar.size
_vb = [{"box_2d": [(py - 5) * 1000 / LH, (px + pw * .2) * 1000 / LW, (py + ph * .5) * 1000 / LH, (px + pw * .8) * 1000 / LW],
        "teks": "START", "terjemahan": "MULAI"}]
_asli_v = P.panggil_gemini_gambar
P.panggil_gemini_gambar = lambda b, m, pr: ([dict(x) for x in _vb], "OK")
hb, stt = P.pindai_atlas(_at, [_kot[1]] + [_kot[0], _kot[2]], "p")
P.panggil_gemini_gambar = _asli_v
assert stt == "OK" and len(hb) == 1, hb
y0, x0, y1, x1 = [v * d / 1000 for v, d in zip(hb[0]["box_2d"], (256, 512, 256, 512))]
assert hb[0]["potongan"] == [200, 20, 150, 60]
assert 199 <= x0 and x1 <= 351 and abs(y0 - 20) < 1.5 and y1 <= 81 and x1 - x0 > 80, (y0, x0, y1, x1)
ok("Atlas / sprite sheet: metadata, alpha, lembar kontak, petakan balik")

# ---------- KiriKiri .ksd (variabel sistem sf): galeri/CG/adegan ----------
_ksd_teks = ('%[\n "cg" => [0, 1, 0, void],\n "scene_flag" => %[ "s01" => 0, "s02" => 1, "judul" => "回想\\"A\\"" ],\n'
             ' "bgmvolume" => 0,\n "omake_open" => 0,\n "nama" => "Taro",\n "kidoku" => 0x1.8p+1,\n'
             ' "ending" => %[ "true_end" => 0.0, "list" => [[0, 0], [1, 0]] ],\n "kosong" => %[],\n "okt" => <% 00 ff %>\n]')
o = P.tjs_urai(_ksd_teks)
assert P.tjs_urai(P.tjs_tulis(o)) is not None and P.tjs_tulis(P.tjs_urai(P.tjs_tulis(o))) == P.tjs_tulis(o)
t = P.ksd_flag_galeri(o)
jalur = sorted(j for j, _ in t)
assert jalur == sorted(["sf.cg[0]", "sf.cg[2]", "sf.cg[3]", "sf.scene_flag.s01", "sf.omake_open",
                        "sf.ending.true_end", "sf.ending.list[0][0]", "sf.ending.list[0][1]", "sf.ending.list[1][1]"]), jalur
_sd = os.path.join(R, "_ksd", "savedata")
os.makedirs(_sd, exist_ok=True)
class _PrK:
    folder = os.path.join(R, "_ksd"); asli = os.path.join(R, "_asli", "ksd"); engine = "KIRIKIRI"; nama = "ksd"
for mode in (None, 0, 1, 2, "utf8"):
    pth = os.path.join(_sd, "datasu.ksd")
    u16 = _ksd_teks.encode("utf-16-le")
    if mode is None:
        data = b"\xff\xfe" + u16
    elif mode == "utf8":
        data = _ksd_teks.encode("utf-8")
    else:
        data = P._kiri_samarkan(u16, mode)
        assert P.kiri_buka_teks(data) == b"\xff\xfe" + u16
    open(pth, "wb").write(data)
    assert pth in P.daftar_save(_PrK)
    ub = P.ubah_save(_PrK, pth, {"galeri": True, "set": {"clear_all": 1}})
    assert ub == ["9 flag galeri/CG/adegan dinyalakan", "sf.clear_all = 1"], ub
    o2, bentuk = P.baca_ksd(pth)
    assert bentuk["samaran"] == (mode if mode != "utf8" else None)
    assert P.ksd_flag_galeri(o2) == []
    d = {k.nilai: v for k, v in o2}
    assert d["bgmvolume"].teks == "0" and d["nama"].nilai == "Taro" and d["kidoku"].teks == "0x1.8p+1"
    assert [v.teks for v in d["cg"]] == ["1", "1", "1", "1"] and d["clear_all"].teks == "1"
    assert dict((k.nilai, v) for k, v in d["scene_flag"])["judul"].nilai == '回想"A"'
    assert d["okt"].teks == "<% 00 ff %>"
    if mode == "utf8":
        assert open(pth, "rb").read()[:2] == b"%["
assert os.path.isdir(os.path.join(_PrK.asli, "saves_backup"))
ok("KiriKiri .ksd: urai/tulis TJS, samaran 0/1/2, buka flag galeri")

# ---------- Kompres anti-panas: lewati kecil/berpalet, kuantisasi di dalam proses, audio hemat, ffmpeg 2 thread ----------
import random, shutil as _sh, subprocess as _sp
from PIL import Image as _Im2
_kd = os.path.join(R, "_kmp"); os.makedirs(_kd, exist_ok=True)
random.seed(3)
_pal = [(random.randrange(256), random.randrange(256), random.randrange(256)) for _ in range(180)]
_big = _Im2.new("RGB", (400, 400))
_big.putdata([_pal[random.randrange(180)] for _ in range(400 * 400)])
_bp = os.path.join(_kd, "besar.png"); _big.save(_bp)
assert os.path.getsize(_bp) > P.KOMPRES_MIN_GAMBAR
_alat = {"ffmpeg": None, "ffprobe": None, "pngquant": None, "optipng": None}
o, ket = P.kompres_satu(_bp, ".png", "sedang", _alat, _kd)
assert o and os.path.getsize(o) < os.path.getsize(_bp), ket
with _Im2.open(o) as q:
    assert q.mode == "P" and q.convert("RGB").tobytes() == _big.tobytes()   # 180 warna: tanpa kehilangan
_kp = os.path.join(_kd, "kecil.png"); _Im2.new("RGB", (32, 32), (9, 9, 9)).save(_kp)
assert P.kompres_satu(_kp, ".png", "kuat", _alat, _kd) == (None, "terlalu kecil")
_pp = os.path.join(_kd, "palet.png"); _big.quantize(256).save(_pp)
assert not P.kuantisasi_png(_pp, os.path.join(_kd, "x.png"), 0.75)
# gradien halus: kuantisasi kasar ditolak bila melebihi batas mutu
_g = _Im2.new("RGB", (512, 512)); _g.putdata([(x // 2, y // 2, (x + y) // 4) for y in range(512) for x in range(512)])
_gp = os.path.join(_kd, "gradien.png"); _g.save(_gp)
_gk = os.path.join(_kd, "gk.png")
if P.kuantisasi_png(_gp, _gk, 0.85):
    with _Im2.open(_gk) as q:
        assert P._galat_gambar(_g, q) <= 2.4
ff = _sh.which("ffmpeg")
if ff:
    alat = P.alat_kompres()
    _ap = os.path.join(_kd, "sfx.ogg")
    _sp.run([ff, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=440:d=1", "-c:a", "libvorbis", "-b:a", "192k", _ap], check=True)
    assert P.kompres_satu(_ap, ".ogg", "kuat", alat, _kd)[1] in ("efek suara pendek", "bitrate sudah rendah")
    _ap2 = os.path.join(_kd, "rendah.mp3")
    _sp.run([ff, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=440:d=5", "-c:a", "libmp3lame", "-b:a", "64k", _ap2], check=True)
    assert P.kompres_satu(_ap2, ".mp3", "kuat", alat, _kd)[1] == "bitrate sudah rendah"
    _asli_run = P.subprocess.run
    dicatat = []
    def _rekam(cmd, *a, **k):
        if "-b:a" in cmd or "-b:v" in cmd:
            dicatat.append(cmd)
        return _asli_run(cmd, *a, **k)
    P.subprocess.run = _rekam
    _ap3 = os.path.join(_kd, "bgm.ogg")
    _asli_run([ff, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=440:d=6", "-c:a", "libvorbis", "-b:a", "192k", _ap3], check=True)
    P.kompres_satu(_ap3, ".ogg", "kuat", alat, _kd)
    P.subprocess.run = _asli_run
    assert dicatat and all(c[c.index("-threads") + 1] == "2" for c in dicatat), dicatat
assert P.video_hw() is None                 # bukan di Android
assert P.bebaskan_memori() >= 0
ok("kompres anti-panas: lewati kecil/berpalet, kuantisasi in-process, audio hemat, ffmpeg 2 thread")
print(f"LULUS ({len(lulus)} uji)")
