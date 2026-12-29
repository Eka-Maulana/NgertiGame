"""Uji jalan pintas (percepat.py, PolaTersaring, pemindai kalimat, LZ4 cadangan): hasilnya harus sama persis dengan cara asalnya.
Pakai: python tests/tes_percepat.py <folder_kerja>"""
import os, sys, random, shutil
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AKAR)
import penerjemah as P
P.muat_pengaturan()
r = random.Random(11)

# ---- teks acak yang padat kata pemicu ----
DASAR = ["Aku tidak tahu harus berkata apa.", "Saya tidak bisa menerjemahkan teks ini.", "I can't translate this line.", "Dia sudah menunggu di sana sejak malam.",
         "「今日はいい天気ですね」", "これは長い文です。", "[Disensor]", "Sorry, I cannot fulfill your request.", "No puedo traducir esta línea porque es explícito.",
         "\\C[2]Pedang\\C[0] itu terlalu berat", "<b>Halo</b> {0}", "Нет, я не могу.", "이건 번역 못 해요", "konten dewasa eksplisit", "Kisah yang tenang ini berlanjut sampai malam.",
         "The old door opened slowly and nobody came.", "sebagai model bahasa, saya harus menolak", "", " ", "Su Wan", "(Catatan: baris ini tidak diterjemahkan)"]
KATA = sorted({k for t in DASAR for k in t.split()} | {"tidak", "bisa", "aku", "teks", "baris", "ini", "itu", "AI", "the", "que", "el", "ß", "İ", "ſ"})


def teks_acak():
    m = r.random()
    if m < 0.3:
        return r.choice(DASAR)
    if m < 0.7:
        t = " ".join(r.choice(KATA) for _ in range(r.randint(1, 9)))
    else:
        a, b = r.choice(DASAR), r.choice(DASAR)
        i = r.randint(0, len(b))
        t = b[:i] + a + b[i:]
    return t.upper() if r.random() < 0.1 else t


T = [teks_acak() for _ in range(2500)]
A = [r.choice(T) for _ in T]

# 1) pola tersaring = pola asli, juga setelah gabungan pilihannya melewati batas ingatan
pola = [(n, v) for n, v in vars(P).items() if isinstance(v, P.PolaTersaring)] + [("ciri_" + g[0], g[2]) for g in P._CIRI_TOLAK]
assert len(pola) >= 8, len(pola)
for maks in (60, 0):
    P.PolaTersaring.MAKS_JADI = maks
    for n, v in pola:
        for t in T:
            a, b = v.search(t), v.pola.search(t)
            assert (a and a.span()) == (b and b.span()), (n, t)
P.PolaTersaring.MAKS_JADI = 60
print(f"  ok: {len(pola)} pola penolakan sama dengan aslinya")

# 2) pembungkus percepat = fungsi asal
for bahasa in ("otomatis", "Mandarin"):
    P.SET["bahasa_sumber"] = bahasa
    for n in ("deteksi_bahasa_teks", "terlihat_inggris", "terlihat_indonesia"):
        for t in T:
            assert getattr(P, n)(t) == P._ASAL_CEPAT[n](t), (n, t)
    for n in ("bahasa_asing_latin", "bukan_aksara_tujuan", "penolakan_ai"):
        for _ in range(2):                             # kedua kalinya lewat ingatan
            for t, a in zip(T, A):
                assert bool(getattr(P, n)(t, a)) == bool(P._ASAL_CEPAT[n](t, a)), (n, t, a)
P.SET["bahasa_sumber"] = "otomatis"
print("  ok: pemeriksa per baris sama dengan fungsi asal")

# 3) kalimat di data mentah: inti Rust = regex
KAL = ["The old door opened slowly.", "Où est la clé dorée ? Je ne sais pas", "これは長い文ですよね、そうでしょう", "Привет мир как дела", "res://a/b.png", "ab\u00e9cd ef gh"]


def data_acak():
    o = []
    for _ in range(r.randint(2, 25)):
        o.append(r.choice(KAL).encode(r.choice(("utf-8", "utf-16-le", "cp932")), "ignore"))
        n = r.randint(1, 50)
        o.append(r.choice((r.randbytes(n), bytes(n % 9 + 1), bytes(r.choice(b"ab \x82\x83\xa0\x9f\xc3\xa9\xe3\x81\x40\x00") for _ in range(n)))))
    return b"".join(o)


asli, n_kal, ada = P._deretan_teks, 0, P.inti_rust() is not None and P.inti_rust().ada("pindai_kalimat")
for _ in range(500):
    d = data_acak()
    a = P.kalimat_di_data(d)
    P._deretan_teks = P._deretan_regex
    b = P.kalimat_di_data(d)
    P._deretan_teks = asli
    n_kal += len(b)
    assert a == b, a ^ b
assert n_kal > 500
print(f"  ok: pemindai kalimat, {n_kal} kalimat sama" + ("" if ada else " (tanpa inti Rust)"))

# 4) LZ4 cadangan memakai pengemas dari inti: tetap bisa dibuka pembaca Python
import importlib.util
sp = importlib.util.spec_from_file_location("lz4_cadangan", os.path.join(AKAR, "android/app/src/main/python/_cadangan/lz4/block.py"))
L = importlib.util.module_from_spec(sp)
sp.loader.exec_module(L)
for pengemas in (None, P.inti_rust().lz4_kompres if ada else None, lambda d: None):
    L.PENGEMAS = pengemas
    for d in (b"", b"a", b"halo dunia " * 900, r.randbytes(5000), bytes(131072)):
        for ukuran in (True, False):
            k = L.compress(d, store_size=ukuran)
            assert L.decompress(k, uncompressed_size=-1 if ukuran else len(d)) == d if d or ukuran else True
print("  ok: LZ4 cadangan bolak-balik")

# 5) deteksi encoding: byte tinggi & kewajaran dihitung cara lama
for _ in range(400):
    d = data_acak() if r.random() < 0.5 else r.choice(KAL + DASAR).encode(r.choice(("utf-8", "utf-16-le", "utf-16-be", "cp932", "gbk")), "ignore")
    assert len(d) - len(d.translate(None, P._BYTE_TINGGI)) == sum(x >= 0x80 for x in d)
    t = d.decode("utf-8", "ignore")
    if t and "\0" not in t:
        assert P._teks_wajar(t) == (len(P._RENTANG_WAJAR.findall(t)) >= 0.97 * len(t))
print("  ok: hitungan deteksi encoding")
print("LULUS tes_percepat")
