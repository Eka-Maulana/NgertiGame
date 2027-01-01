"""T2 Jaga otomatis: perbaikan mutu sebelum Inject dan pemeriksaan bentuk file game sesudah Inject.
Pakai: python tests/tes_jaga_otomatis.py <folder_kerja>"""
import os, sys, shutil, io, contextlib, json
R = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ng_jaga"); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def tulis(nama, isi, enc="utf-8"):
    p = os.path.join(R, nama)
    with open(p, "w", encoding=enc, newline="") as f:
        f.write(isi)
    return p


# 1) pemeriksa bentuk per format
a = tulis("a.ks", "*start\n[cm]\n【ア】「おはよう[r]元気？」[p]\n@jump target=*x\n")
b = tulis("b.ks", "*start\n[cm]\n【ア】「Selamat pagi[r]sehat?」[p]\n@jump target=*x\n")
assert P.cek_bentuk_berkas(b, a) is None
b = tulis("b.ks", "*start\n[cm]\n【ア】「Selamat pagi sehat?」 p]\n@jump target=*x\n")
r = P.cek_bentuk_berkas(b, a)
assert r and r[1] == [3], r
b = tulis("b.ks", "*start\n[cm]\n【ア】「Selamat pagi[r]sehat?」[r][p]\n@jump target=*x\n")    # word wrap [r]: boleh
assert P.cek_bentuk_berkas(b, a) is None
a = tulis("a.rpy", 'label start:\n    e "こんにちは"\n    jump end\n')
b = tulis("b.rpy", 'label start:\n    e "Halo "kamu""\n    jump end\n')
assert P.cek_bentuk_berkas(b, a) == ("indentasi/tanda kutip berubah", [2]), P.cek_bentuk_berkas(b, a)
b = tulis("b.rpy", 'label start:\n    e "Halo \\"kamu\\""\n    jump end\n')
assert P.cek_bentuk_berkas(b, a) is None
a = tulis("a.json", json.dumps([None, {"name": "剣", "price": 10}]))
assert P.cek_bentuk_berkas(tulis("b.json", json.dumps([None, {"name": "Pedang", "price": 10}])), a) is None
assert P.cek_bentuk_berkas(tulis("b.json", '[null, {"name": "Pedang "tajam"", "price": 10}]'), a)[0].startswith("JSON rusak")
a = tulis("a.csv", "id,teks\n1,はい\n")
assert P.cek_bentuk_berkas(tulis("b.csv", "id,teks\n1,Ya, baik\n"), a) == ("jumlah kolom CSV berubah", [2])
assert P.cek_bentuk_berkas(tulis("b.csv", 'id,teks\n1,"Ya, baik"\n'), a) is None
print("  ok: bentuk KAG/Ren'Py/JSON/CSV diperiksa; tag pindah baris tambahan & kutip ber-escape tidak dianggap rusak")

# 2) alur KiriKiri: mutu otomatis (tanpa AI) lalu Inject lalu bentuk
SKRIP = ["*start|始まり", "[cm]", "【アリス】「おはよう[r]元気？」[p]", "ねえ、聞いてる？[p]", "[ア]「うん」[p]", "@cm"]
g = os.path.join(R, "KagGame"); os.makedirs(os.path.join(g, "scenario"))
open(os.path.join(g, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
with open(os.path.join(g, "scenario", "first.ks"), "wb") as f:
    f.write(b"\xff\xfe" + "\r\n".join(SKRIP).encode("utf-16-le"))
pr = P.siapkan_game(g)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr)
data = P.muat_entries(pr)
dlg = [e for e in data["entries"] if e.get("kind") == "dialog"]
pakai = {"おはよう": "selamat pagi", "ねえ、聞いてる？": "Hei, kamu dengar?", "うん": "iya"}
for e in dlg:
    t = e["original"]
    for k, v in pakai.items():
        t = t.replace(k, v)
    e["translation"] = t.replace("元気？", "sehat?")
rusak = next(e for e in dlg if "[r]" in e["original"])
rusak["translation"] = rusak["translation"].replace("[r]", " ")                     # kode game hilang
P.simpan_teks(pr, data)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    mutu = P.perbaiki_mutu_otomatis(pr, ulang=False)
assert mutu["temuan"] >= 1 and len(mutu["asli"]) == 1 and mutu["asli"][0]["alasan"] == "kode game berbeda", mutu
d2 = P.muat_entries(pr)
e2 = next(e for e in d2["entries"] if e["original"] == rusak["original"])
assert e2["translation"] == e2["original"] and e2.get("tanda") == "kunci" and e2.get("aman_asli") == "kode"
assert any(e["translation"].startswith("Hei, kamu dengar?") for e in d2["entries"])
print("  ok: baris berkode hilang dikembalikan ke asli dan dikunci; baris baik tetap")

with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_inject(pr, None)
    b0 = P.periksa_bentuk(pr)
assert b0["diperiksa"] >= 1 and not b0["masalah"], b0
# kerusakan sesudah Inject (mis. injector salah tulis): tag baris 'Hei, kamu dengar?' hilang
f = os.path.join(g, "scenario", "first.ks")
isi = open(f, "rb").read()[2:].decode("utf-16-le").split("\r\n")
k = next(i for i, x in enumerate(isi) if "Hei, kamu dengar?" in x)
isi[k] = isi[k].replace("[p]", "")
open(f, "wb").write(b"\xff\xfe" + "\r\n".join(isi).encode("utf-16-le"))
with contextlib.redirect_stdout(io.StringIO()):
    b1 = P.periksa_bentuk(pr, ulang_inject=False)
assert b1["masalah"] and b1["masalah"][0]["baris"] == [k + 1] and b1["asli_baris"] == 1, b1
d3 = P.muat_entries(pr)
e3 = next(e for e in d3["entries"] if e["original"].startswith("ねえ"))
assert e3["translation"] == e3["original"] and e3.get("aman_asli") == "bentuk"
# Inject ulang: file kembali utuh
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_inject(pr, None)
    b2 = P.periksa_bentuk(pr)
assert not b2["masalah"], b2
akhir = open(f, "rb").read()[2:].decode("utf-16-le").split("\r\n")
assert akhir[k] == SKRIP[k], (akhir[k], SKRIP[k])
with contextlib.redirect_stdout(io.StringIO()):
    lap = P.laporan_otomatis(pr, mutu, b1)
assert lap["dibiarkan_asli"] == 2 and os.path.exists(os.path.join(pr.kerja, "laporan_otomatis.json"))
print("  ok: kerusakan sesudah Inject ditemukan per baris, barisnya dikembalikan ke asli, Inject ulang utuh; ringkasan ditulis")
print("LULUS tes_jaga_otomatis")
