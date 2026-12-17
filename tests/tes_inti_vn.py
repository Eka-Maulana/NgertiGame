"""Uji kompresi skrip VN & gambar KiriKiri: LZSS Siglus (kemas sungguhan + buka), LZSS AGE, LZW Escu:de,
DSC BGI, TLG5/TLG6. Jalur Python diuji selalu; bila libngerti_core (inti Rust) ada, hasilnya WAJIB identik
byte demi byte dengan jalur Python, termasuk untuk data rusak (Rust menyerahkan ke Python, hasil akhir sama).
Pakai: python tests/tes_inti_vn.py <folder_kerja>"""
import os, sys, ast, random, struct
R = os.path.abspath(sys.argv[1]); os.environ["PENERJEMAH_ROOT"] = R; os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()
os.makedirs(R, exist_ok=True)
random.seed(20261217)


def ok(t):
    print("  ok:", t)


def fungsi_sampel(nama):
    """Ambil encoder uji dari buat_sampel.py tanpa menjalankan skripnya."""
    src = open(os.path.join(D, "buat_sampel.py"), encoding="utf-8").read()
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == nama)
    ns = {"P": P, "struct": struct}
    exec(compile(ast.Module([fn], []), "buat_sampel.py", "exec"), ns)
    return ns[nama]


esc_lzw, dsc_kemas = fungsi_sampel("esc_lzw"), fungsi_sampel("dsc_kemas")
inti_asli = P.inti_rust


def hasil(fn, *a):
    try:
        return ("ok", bytes(fn(*a)))
    except Exception as e:
        return ("galat", type(e).__name__)


def tanpa_rust(fn, *a):
    P.inti_rust = lambda paksa=False: None
    try:
        return hasil(fn, *a)
    finally:
        P.inti_rust = inti_asli


def teks_vn(n):
    kata = ["こんにちは", "勇者", "魔王", "さま", "です", "。", "、", "「", "」", "先輩"]
    out = bytearray()
    while len(out) < n:
        out += bytes([random.randrange(40)]) * random.randrange(1, 4)
        out += "".join(random.choice(kata) for _ in range(random.randrange(1, 8))).encode("utf-16-le")
    return bytes(out[:n])


contoh = [b"", b"a", b"ab", b"abc" * 3, b"\0" * 100000, bytes(random.randrange(256) for _ in range(6000)),
          teks_vn(150000), (b"Z" + bytes(range(256)) * 20) * 3,
          b"".join(bytes(random.randrange(256) for _ in range(5000)) * 2 for _ in range(3))]

# ---------- jalur Python (selalu) ----------
for d in contoh:
    k = P._lzss_sig_kemas_py(d)
    assert struct.unpack_from("<II", k) == (len(k), len(d))
    assert P._lzss_sig_buka_py(k) == d and P._lzss_sig_buka_py(k, 7) == d[:7]
besar = teks_vn(150000)
k = P._lzss_sig_kemas_py(besar)
assert len(k) < len(besar) * 0.5, (len(k), len(besar))         # dulu semua literal: +12,5%
assert len(P.lzss_sig_literal(besar)) > len(besar)
ok("LZSS Siglus dikompres sungguhan di jalur Python (%d -> %d byte) dan terbaca utuh" % (len(besar), len(k)))
sk = "春香「おはよう」\n" * 40
assert P._esc_lzw_buka_py(esc_lzw(sk.encode("cp932"))) == sk.encode("cp932")
dd = ("静かな朝だった。" * 30).encode("cp932")
assert P._dsc_buka_py(dsc_kemas(dd)) == dd
ok("LZW Escu:de dan DSC BGI terbaca di jalur Python")

# TLG6 terpotong: dulu berputar tanpa akhir di pembaca golomb, kini galat
t6 = open(os.path.join(D, "data", "tlg_t6_4.tlg"), "rb").read()
w, h = struct.unpack_from("<II", t6, 15)
try:
    P._tlg6_golomb(b"\x02", 500)
    raise AssertionError("golomb terpotong harus galat")
except ValueError:
    pass
ok("pembaca golomb TLG6 berhenti dengan galat pada data terpotong")

inti = P.inti_rust(paksa=True)
fungsi = ("sig_lzss_buka", "sig_lzss_kemas", "age_lzss", "esc_lzw_buka", "dsc_buka", "tlg_buka")
if inti is None or not all(inti.ada(f) for f in fungsi):
    print("  [lewati] inti Rust tidak ada / versi lama (", P._INTI["info"], "): uji kesamaan dilewati")
    print("LULUS")
    sys.exit(0)

# ---------- Siglus: kemas identik, buka identik ----------
for d in contoh:
    kr = inti.sig_lzss_kemas(d)
    assert kr == P._lzss_sig_kemas_py(d), f"kemas Siglus beda ({len(d)} byte)"
    assert inti.sig_lzss_buka(kr) == d and inti.sig_lzss_buka(kr, 5) == d[:5] and inti.sig_lzss_buka(kr, 0) == b""
    assert P.lzss_sig_kemas(d) == kr
for _ in range(1500):                                             # data rusak: hasil akhir wajib sama
    d = random.choice(contoh[1:4] + [teks_vn(300)])
    b = bytearray(P._lzss_sig_kemas_py(d))
    for _ in range(random.randrange(1, 4)):
        b[random.randrange(len(b))] = random.randrange(256)
    if random.random() < 0.3:
        b = b[:random.randrange(len(b) + 1)]
    bt = random.choice([None, 0, 3, 50])
    assert hasil(P.lzss_sig_buka, bytes(b), bt) == tanpa_rust(P.lzss_sig_buka, bytes(b), bt), bytes(b).hex()
ok("LZSS Siglus: kemas & buka Rust identik dengan Python (termasuk data rusak)")

# ---------- AGE: aliran acak apa pun sah ----------
for _ in range(800):
    d = bytes(random.randrange(256) for _ in range(random.randrange(0, 400)))
    off, n = random.randrange(0, 20), random.randrange(0, 500)
    assert inti.age_lzss(d, off, n) == P._age_lzss_py(d, off, n)
    assert P._age_lzss(d, off, n) == P._age_lzss_py(d, off, n)
idx = teks_vn(3000)
assert P._age_lzss(P._age_lzss_literal(idx), 0, 1 << 20) == idx
ok("LZSS AGE: Rust identik dengan Python")

# ---------- Escu:de LZW ----------
for s in (b"", b"a", b"abababababababab" * 50, teks_vn(4000), bytes(random.randrange(256) for _ in range(3000))):
    z = esc_lzw(s)
    assert inti.esc_lzw_buka(z) == P._esc_lzw_buka_py(z) == s
    assert P.esc_lzw_buka(P.esc_lzw_literal(s)) == s
for _ in range(600):
    b = bytearray(esc_lzw(random.choice([b"halo halo halo dunia", teks_vn(200)])))
    for _ in range(random.randrange(1, 3)):
        b[random.randrange(8, len(b))] = random.randrange(256)
    if random.random() < 0.3:
        b = b[:random.randrange(8, len(b) + 1)]
    assert hasil(P.esc_lzw_buka, bytes(b)) == tanpa_rust(P.esc_lzw_buka, bytes(b))
assert P.esc_lzw_buka(b"bukan acp") == b"bukan acp"
ok("LZW Escu:de: Rust identik dengan Python (termasuk data rusak)")

# ---------- BGI DSC ----------
for s in (b"", b"x", dd, ("「行こう」" * 100).encode("cp932") + bytes(range(256)), teks_vn(1500)):
    z = dsc_kemas(s)
    assert inti.dsc_buka(z) == P._dsc_buka_py(z) == s
dz = dsc_kemas(dd)
for _ in range(400):
    b = bytearray(dz)
    for _ in range(random.randrange(1, 3)):
        b[random.randrange(len(b))] = random.randrange(256)
    if random.random() < 0.3:
        b = b[:random.randrange(len(b) + 1)]
    assert hasil(P.dsc_buka, bytes(b)) == tanpa_rust(P.dsc_buka, bytes(b))
ok("DSC BGI: Rust identik dengan Python (termasuk data rusak)")

# ---------- TLG5 / TLG6 ----------
from PIL import Image


def kepala(b):
    p = 15 if b[:11] == b"TLG0.0\x00sds\x1a" else 0
    if b[p:p + 6] == b"TLG6.0":
        w, h = struct.unpack_from("<II", b, p + 15)
        return 6, p + 23, w, h, b[p + 11]
    w, h = struct.unpack_from("<II", b, p + 12)
    return 5, p + 20, w, h, b[p + 11]


gbr = Image.new("RGBA", (29, 17))
gbr.putdata([(random.randrange(256), random.randrange(256), random.randrange(256), random.randrange(256))
             for _ in range(29 * 17)])
berkas = [open(os.path.join(D, "data", f"tlg_{n}.tlg"), "rb").read() for n in ("t5_4", "t6_3", "t6_4")]
berkas += [P.tlg5_tulis(gbr), P.tlg5_tulis(gbr.convert("RGB"))]
for b in berkas:
    v, p, w, h, warna = kepala(b)
    py = (P._tlg6 if v == 6 else P._tlg5)(b, p, w, h, warna)
    assert inti.tlg_buka(v, b, p, w, h, warna) == bytes(py), f"TLG{v} beda"
    assert hasil(lambda y: P.tlg_baca(y).tobytes(), b) == tanpa_rust(lambda y: P.tlg_baca(y).tobytes(), b)
for b in berkas[:3]:
    v, p, w, h, warna = kepala(b)
    data_awal = p + 8
    for _ in range(60):
        x = bytearray(b)
        for _ in range(random.randrange(1, 4)):
            x[random.randrange(data_awal, len(x))] = random.randrange(256)
        if random.random() < 0.3:
            x = x[:random.randrange(data_awal, len(x) + 1)]
        x = bytes(x)
        dengan = hasil(lambda y: P.tlg_baca(y).tobytes(), x)
        assert dengan == tanpa_rust(lambda y: P.tlg_baca(y).tobytes(), x), f"TLG{v} rusak beda hasil"
ok("TLG5/TLG6: Rust identik dengan Python (berkas contoh, hasil tulis ulang, data rusak)")
print("LULUS")
