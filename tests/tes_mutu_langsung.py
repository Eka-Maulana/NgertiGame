"""Uji Cek mutu setelah satu kalimat dibetulkan: kalimatnya langsung hilang dari daftar tanpa memeriksa seluruh game, dan
daftar yang ditambal selalu sama dengan daftar yang dihitung ulang dari nol. Tanpa internet.
Pakai: python tests/tes_mutu_langsung.py <folder_kerja>"""
import contextlib, io, os, random, shutil, sys, time
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
T = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [T, os.path.join(T, "android", "app", "src", "main", "python")]
import penerjemah as P
P.muat_pengaturan()
bisu = lambda: contextlib.redirect_stdout(io.StringIO())


def ok(t):
    print("  ok:", t)


g = os.path.join(R, "Mutu"); os.makedirs(os.path.join(g, "scenario"))
open(os.path.join(g, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
for f in "ab":
    baris = [f"「今日は{f}の{n}番目の話を聞いてください、とても大事です。」[p]" for n in range(120)]
    open(os.path.join(g, "scenario", f + ".ks"), "wb").write(b"\xff\xfe" + "\r\n".join(baris).encode("utf-16-le"))
pr = P.siapkan_game(g)
with bisu():
    assert P.aksi_ekstrak(pr)
P.istilah_tulis(pr, [{"asli": "番目", "tl": "urutan", "auto": False}])
data = P.muat_entries(pr)
RUSAK = ["「Ya.」[p]", "「Tolong dengar cerita ke-{n} 今日 ini urutan yang penting.」[p]", "「Tolong dengarkan cerita urutan ke-{n} ini, sangat penting.」",
         "「Tolong dengarkan cerita ke-{n} ini, sangat penting.」[p]", "「Tolong dengarkan <b>cerita urutan ke-{n} ini, sangat penting.」[p]"]
BAIK = "「Tolong dengarkan cerita urutan ke-{n} ini, sangat penting.」[p]"
r = random.Random(3)
dlg = [e for e in data["entries"] if e.get("kind") == "dialog"]
assert len(dlg) == 240
for n, e in enumerate(dlg):
    e["translation"], e["sumber"] = (r.choice(RUSAK) if n % 4 == 0 else BAIK).replace("{n}", str(n)), "ai"
P.simpan_teks(pr, data)
kosong = lambda h: None


def daftar():
    with bisu():
        return P.mutu_kelompok_simpanan(pr, 80, kosong)


def dari_nol():
    shutil.rmtree(P.dir_layar(pr) if hasattr(P, "dir_layar") else os.path.join(pr.kerja, "_layar"), ignore_errors=True)
    P._MEMO_MUTU.clear()
    return daftar()


ringkas = lambda h: ({x["kode"]: (x["jumlah"], sorted((str(i["id"]), i["tl"], i["cat"]) for i in x["item"])) for x in h["kelompok"]},
                     h["bermasalah"], h["jumlah"])

# 1) tiap jenis masalah dibetulkan satu per satu: daftar tambalan = daftar hitungan ulang
h = daftar()
awal = h["bermasalah"]
assert awal >= 50 and {"kode", "pendek", "istilah", "jepang", "tag_timpang"} <= {x["kode"] for x in h["kelompok"]}, [x["kode"] for x in h["kelompok"]]
waktu = []
for langkah in range(14):
    kel = h["kelompok"][langkah % len(h["kelompok"])]
    x = kel["item"][0]
    n = next(i for i, e in enumerate(dlg) if str(e.get("id")) == str(x["id"]))
    t0 = time.time()
    with bisu():
        s = P.betulkan_kalimat(pr, x["rel"], x["id"], BAIK.replace("{n}", str(n)))
    waktu.append(time.time() - t0)
    assert s["berubah"] and s["kode_ok"] and s["oke"] and not s["sisa"], (kel["kode"], s["sisa"])
    assert s["mutu"], "daftar tersimpan harus bisa ditambal"
    assert not any(str(i["id"]) == str(x["id"]) for k in s["mutu"]["kelompok"] for i in k["item"]), kel["kode"]
    assert not P.mutu_terakhir(pr)["basi"], "membuka Cek mutu lagi tidak memeriksa ulang"
    h = s["mutu"]
    if langkah % 5 == 4:
        tambal = ringkas(h)
        h = dari_nol()
        assert ringkas(h) == tambal, langkah
assert h["bermasalah"] == awal - 14, (awal, h["bermasalah"])
ok(f"kalimat yang dibetulkan langsung hilang ({1000 * sorted(waktu)[7]:.0f} ms per kalimat), daftar tetap sama dengan hitungan ulang")

# 2) yang disimpan sendiri dianggap benar walau aturan masih ragu (pendek, tanpa istilah); yang merusak game tetap dilaporkan
def ambil(kode):
    return next(x for k in daftar()["kelompok"] if k["kode"] == kode for x in k["item"])


x = ambil("pendek")
with bisu():
    s = P.betulkan_kalimat(pr, x["rel"], x["id"], "「Ya, dengar.」[p]")
assert s["oke"] and not s["sisa"]
e = next(e for e in P.muat_entries(pr)["entries"] if str(e.get("id")) == str(x["id"]))
assert e["tanda"] == "ok" and e["sumber"] == "manual"
assert not any(str(i["id"]) == str(x["id"]) for k in dari_nol()["kelompok"] for i in k["item"]), "tetap hilang setelah diperiksa ulang"
x = ambil("kode")
with bisu():
    s = P.betulkan_kalimat(pr, x["rel"], x["id"], "「Tolong dengarkan cerita urutan ini, sangat penting sekali.」")
assert not s["oke"] and not s["kode_ok"] and s["sisa"][0]["kode"] == "kode" and s["sisa"][0]["tetap"]
with bisu():
    s = P.betulkan_kalimat(pr, x["rel"], x["id"], "「Tolong dengarkan cerita urutan ini, sangat penting sekali.」", True)
assert [q["kode"] for q in s["sisa"]] == ["kode"], "beda kode tidak bisa disembunyikan"
ok("yang kamu simpan sendiri dianggap benar; kode game yang berbeda tetap dilaporkan")

# 3) 'Sudah benar' tanpa mengubah apa pun, satu dan banyak
x = ambil("istilah")
with bisu():
    s = P.betulkan_kalimat(pr, x["rel"], x["id"], x["tl"], True)
assert not s["berubah"] and s["oke"] and not s["sisa"]
banyak = [i["id"] for k in daftar()["kelompok"] if k["kode"] in ("istilah", "pendek") for i in k["item"]]
with bisu():
    assert P.tandai_benar(pr, banyak) == len(set(banyak))
assert not {k["kode"] for k in daftar()["kelompok"]} & {"istilah", "pendek"}
ok("tombol Sudah benar: satu kalimat atau beberapa sekaligus")

# 4) diterjemahkan ulang: tanda 'Sudah oke' tidak dibawa ke hasil baru
P._lepas_meta(e)
assert "tanda" not in e
# 5) teks diubah pihak lain sejak daftar disimpan: tidak ditambal (tampilan memeriksa ulang)
x = ambil("jepang")
data = P.muat_entries(pr); data["entries"][-1]["catatan"] = "x"; time.sleep(0.02); P.simpan_teks(pr, data)
with bisu():
    s = P.betulkan_kalimat(pr, x["rel"], x["id"], BAIK.replace("{n}", "1"))
assert s["mutu"] is None and s["oke"]
ok("daftar basi tidak ditambal; hasil AI baru diperiksa lagi")
# 6) lewat aplikasi (app_api)
import app_api as A
A.P = P
x = ambil("jepang")
s = A.mutu_simpan(g, x["rel"], x["id"], BAIK.replace("{n}", "2"))
assert s["mutu"] and "teks" in s["mutu"] and s["oke"]
assert A.mutu_benar(g, [ambil("jepang")["id"]])["jumlah"] == 1
ok("aplikasi: simpan & tandai benar")
print("LULUS tes_mutu_langsung")
