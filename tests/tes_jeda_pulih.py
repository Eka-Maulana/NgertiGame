"""Uji putaran perbaikan: jeda per model & per akun, Cek AI bergantian per key + coba ulang saat dibatasi + uji mutu
terpisah, Pulihkan yang memeriksa berkas & mengembalikan langkah progress, dan Inject gambar saja.
Pakai: python tests/tes_jeda_pulih.py <folder_kerja>"""
import os, sys, shutil, io, contextlib, time, threading
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def ok(t):
    print("  ok:", t)


# 1) jeda dasar per model (batas gratis per menit)
J = P.jeda_dasar_model
assert J("gemini", "gemini-3.8-flash") >= 12 and J("gemini", "gemini-3.6-flash") >= 12
assert J("gemini", "gemini-3.5-flash-lite") == 4.2 and J("gemini", "gemini-2.5-flash-lite") == 6.2
assert J("gemini", "gemma-4-31b-it") == 2.2
assert P.jeda_akun("openrouter") > 3 and P.jeda_akun("gemini") == 0
assert P.jeda_akun("oa:Zai", "https://api.z.ai/api/paas/v4") > 0
ok("jeda per model: Flash ~12,5 dtk, Flash-Lite 4,2, Gemma 2,2; OpenRouter dijaga per akun")

# 2) jarak per AKUN: dua model OpenRouter di satu key tidak dipakai berdempetan
k = P.Kolam()


def komb(prov, key, model, prio):
    return {"id": f"{key}:{model}", "prov": prov, "key": key, "label": "R1", "model": model, "base": None, "cadangan": [],
            "prio": prio, "jeda_dasar": 0.1, "jeda_bawah": 0.07, "awal": [], "limit_t": 0.0, "fase": 0, "lancar": 0,
            "next": 0.0, "last_used": 0.0, "busy": 0, "lim_n": 0, "err_n": 0}


P.SET["satu_model"] = False
k.kombinasi = [komb("openrouter", "kunciA", "m1:free", 0), komb("openrouter", "kunciA", "m2:free", 1)]
c1, _ = k.pilih(set())
k.lepas(c1)
c2, tunggu = k.pilih(set())
assert c1 is not None and c2 is None and tunggu and tunggu > 2.5, (c1 and c1["model"], c2, tunggu)
k.key_next["kunciA"] = 0
c2, _ = k.pilih(set())
assert c2 is not None and c2["model"] != c1["model"]
P.SET["satu_model"] = True
ok("OpenRouter: model lain di key yang sama menunggu jarak per akun (20 permintaan/menit)")

# 3) Cek AI: per key bergantian, coba ulang sekali saat dibatasi, kesimpulan memisahkan 'dibatasi', tanpa uji mutu
del os.environ["PENERJEMAH_TES"]
P.SET["gemini_keys"] = ["G" * 39, "H" * 39, "I" * 39]
P.SET["openrouter_keys"] = ["sk-or-" + "x" * 30]
waktu, kunci_jalan, serentak = [], {}, []
gembok = threading.Lock()
coba = {}


class KolamPalsu:
    def __init__(self):
        self.kombinasi = [komb("openrouter", "kunciB", f"m{i}:free", i) for i in range(4)] + \
                         [dict(komb("gemini", "kunciG", "gemini-3.8-flash", 1000), label="G1"),
                          dict(komb("gemini", "kunciG2", "gemini-3.8-flash", 1000), label="G2"),
                          dict(komb("gemini", "kunciG3", "gemma-4-26b-a4b-it", 1001), label="G3")]

    def bangun(self):
        pass


def kirim_palsu(c, prompt, sistem, suhu, terjemah=False, skema=None):
    with gembok:
        kunci_jalan[c["key"]] = kunci_jalan.get(c["key"], 0) + 1
        serentak.append(kunci_jalan[c["key"]])
        coba[c["id"]] = coba.get(c["id"], 0) + 1
    time.sleep(0.02)
    with gembok:
        kunci_jalan[c["key"]] -= 1
    if prompt.startswith("Terjemahkan"):
        raise AssertionError("uji mutu tidak boleh jalan dari Cek AI")
    if c["model"] == "m1:free" and coba[c["id"]] == 1:
        return None, "HTTP 429 rate limit, retry in 1s"
    if c["model"] == "m2:free":
        return None, "HTTP 429 rate limit per minute"
    if c["model"] == "gemma-4-26b-a4b-it":
        return None, "HTTP_503:The model is overloaded"
    return "OK", "OK"


Kolam_asli, kirim_asli, J_asli = P.Kolam, P._kirim, P.jeda_dasar_model
P.Kolam, P._kirim = KolamPalsu, kirim_palsu
P.CEK_AI_JEDA = 0.01
try:
    keluar = io.StringIO()
    with contextlib.redirect_stdout(keluar):
        P.cek_ai()
finally:
    P.Kolam, P._kirim, P.CEK_AI_JEDA = Kolam_asli, kirim_asli, None
o = keluar.getvalue()
assert max(serentak) == 1, serentak                                     # satu key tidak pernah dites serentak
assert coba["kunciB:m1:free"] == 2 and coba["kunciB:m2:free"] == 2      # dibatasi -> dicoba ulang sekali
assert "5 dari 7 kombinasi siap" in o and "1 kombinasi lain sedang dibatasi" in o, o
assert o.index("--- KESIMPULAN ---") < o.index("--- RINCIAN PER KEY ---"), o
assert "[G1, G2] 1 dari 1 model siap (hasil semua key ini sama)" in o, o
assert coba["kunciG3:gemma-4-26b-a4b-it"] == 2 and "Catatan Gemma" in o and "Server penyedia sedang sibuk" in o, o
assert "✓ Siap dipakai (3): m0:free, m1:free, m3:free" in o and "⏳ Dibatasi per menit, bisa dipakai lagi setelah jeda (1): m2:free" in o, o
assert "UJI MUTU" not in o and "Uji mutu AI" in o
ok("Cek AI: model satu key dites bergantian, dibatasi dicoba ulang sekali, 'dibatasi' dipisah, uji mutu tidak ikut")
os.environ["PENERJEMAH_TES"] = "1"

# 4) Pulihkan semua: berkas dicek, langkah 'Masukkan ke game' kembali ke Belum
game = os.path.join(R, "GameUji")
os.makedirs(os.path.join(game, "data"))
os.makedirs(os.path.join(game, "img"))
for rel, isi in (("data/Map001.json", b'{"t":"asli"}'), ("img/title.png", b"PNGasli")):
    with open(os.path.join(game, *rel.split("/")), "wb") as f:
        f.write(isi)
pr = P.Proyek(game)
pr.engine, pr.varian, pr.root, pr.kemasan, pr.bayangan = "MV", "", game, None, None
assert not P.sudah_terpasang(pr)
for rel in ("data/Map001.json", "img/title.png"):
    pr.cadangkan(os.path.join(game, *rel.split("/")))
time.sleep(1.1)
with open(os.path.join(game, "data", "Map001.json"), "wb") as f:
    f.write(b'{"t":"terjemah"}')
baru = os.path.join(game, "js", "OCT_Baru.js")
os.makedirs(os.path.dirname(baru))
open(baru, "w").write("//")
pr.catat_baru(baru)
P.simpan_titik_pulih(pr, None)
assert P.sudah_terpasang(pr) and P.daftar_titik(pr)
with contextlib.redirect_stdout(io.StringIO()) as o:
    P.aksi_pulihkan(pr)
o = o.getvalue()
assert "✓ Terverifikasi" in o and "kembali ke Belum" in o, o
assert not P.sudah_terpasang(pr) and P.daftar_titik(pr)                 # titik pulih tetap ada, tapi game = asli
assert open(os.path.join(game, "data", "Map001.json"), "rb").read() == b'{"t":"asli"}' and not os.path.exists(baru)
v = P.verifikasi_asli(pr)
assert not v["beda"] and not v["hilang"] and not v["buatan"] and v["dicek"] == 2
# berkas yang gagal dikembalikan terlihat di laporan
with open(os.path.join(game, "data", "Map001.json"), "wb") as f:
    f.write(b'{"t":"rusak"}')
with contextlib.redirect_stdout(io.StringIO()) as o:
    P.lapor_pulih(pr, "uji")
assert "✗ Belum sepenuhnya asli" in o.getvalue() and "data/Map001.json" in o.getvalue()
shutil.copy2(os.path.join(pr.asli, "data", "Map001.json"), os.path.join(game, "data", "Map001.json"))
ok("Pulihkan semua: berkas dicek sama dengan asli, langkah Masukkan kembali ke Belum, berkas bermasalah dilaporkan")

# 5) Inject gambar saja: teks yang sudah masuk tidak disentuh, gambar dipasang, gambar lama yang dikeluarkan dikembalikan
time.sleep(1.1)
with open(os.path.join(game, "data", "Map001.json"), "wb") as f:
    f.write(b'{"t":"terjemah"}')
P.tulis_status_inject(pr, {"aktif": ["data/Map001.json"]})
os.makedirs(os.path.join(P.folder_gambar(pr), "img"))
with open(os.path.join(P.folder_gambar(pr), "img", "title.png"), "wb") as f:
    f.write(b"PNGindonesia")
with contextlib.redirect_stdout(io.StringIO()) as o:
    hasil = P.inject_gambar(pr)
assert hasil, o.getvalue()
assert open(os.path.join(game, "img", "title.png"), "rb").read() == b"PNGindonesia"
assert open(os.path.join(game, "data", "Map001.json"), "rb").read() == b'{"t":"terjemah"}'
st = P.baca_status_inject(pr)
assert st["aktif"] == ["data/Map001.json", "gambar"], st
shutil.rmtree(P.folder_gambar(pr))
os.makedirs(P.folder_gambar(pr))
open(os.path.join(P.folder_gambar(pr), "lain.txt"), "w").write("x")       # folder tidak kosong, tapi title dikeluarkan
with contextlib.redirect_stdout(io.StringIO()):
    P.inject_gambar(pr)
assert open(os.path.join(game, "img", "title.png"), "rb").read() == b"PNGasli"
assert open(os.path.join(game, "data", "Map001.json"), "rb").read() == b'{"t":"terjemah"}'
ok("Inject gambar saja: teks yang sudah masuk tetap, gambar dipasang, gambar yang dikeluarkan kembali ke asli")
print("LULUS")
