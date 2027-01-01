"""Tombol 'Lanjutkan dari ...' (Terjemahkan otomatis): tahap yang sudah selesai tidak diulang. Teks hanya diambil ulang bila
file game / pengaturan yang menentukannya berubah; istilah yang sudah dijawab AI tidak dikirim lagi."""
import os, sys, io, time, json, contextlib
R = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "_tes_lanjut_tahap")
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(R, exist_ok=True)
os.environ["PENERJEMAH_ROOT"] = R
sys.path[:0] = [AKAR, os.path.join(AKAR, "android", "app", "src", "main", "python")]
import penerjemah as P
P.muat_pengaturan()
import app_api as A
A.P = P
A.siapkan(R)
P = A.P


def ok(t):
    print("  ok:", t)


g = os.path.join(R, "KagLanjut")
os.makedirs(os.path.join(g, "scenario"), exist_ok=True)
open(os.path.join(g, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
KS = os.path.join(g, "scenario", "first.ks")


def tulis_ks(n):
    with open(KS, "wb") as f:
        f.write(b"\xff\xfe" + "\r\n".join(f"これは{i}番目の台詞です。[p]" for i in range(n)).encode("utf-16-le"))


tulis_ks(30)
n_ambil, asli_ambil = [], P._aksi_ekstrak
P._aksi_ekstrak = lambda pr: (n_ambil.append(1), asli_ambil(pr))[1]
P.siapkan_istilah_ringkasan = lambda pr, _a=P.siapkan_istilah_ringkasan: None
urut = []


def terjemah_tiruan(pr):
    urut.append("terjemah")
    d = P.muat_entries(pr)
    for e in d["entries"]:
        if not e.get("dilewati"):
            e["translation"] = e["original"].replace("これは", "Ini kalimat ").replace("番目の台詞です。", ".")
    P.simpan_teks(pr, d)


P.terjemah = terjemah_tiruan
P.SET["jaga_otomatis"] = False


def jalan(jenis="pilihan", arg=None):
    n_ambil.clear(); urut.clear()
    A.mulai(jenis, arg or [g, "A"], "Terjemahkan otomatis")
    t = time.time()
    while not A.K.selesai and time.time() - t < 30:
        time.sleep(.02)
    A.K.diambil.set()
    assert A.K.selesai and not A.K.galat, (A.K.galat, "".join(map(str, A.K.keluaran))[-800:])
    return "".join(map(str, A.K.keluaran))


# 1) pertama kali: teks diambil; Lanjutkan sesudah Inject: langsung ke Terjemahkan
o = jalan()
assert n_ambil == [1] and urut == ["terjemah"], (n_ambil, urut)
for _ in range(2):
    o = jalan()
    assert not n_ambil and urut == ["terjemah"] and "langsung ke tahap berikutnya" in o and "EKSTRAK" not in o, (n_ambil, o)
st = {x["kunci"]: x["st"] for x in A.status(g)["alur"]["tahap"]}
assert st["ekstrak"] == "ok" and st["inject"] == "ok", st
# lewat tombol Lanjutkan dari catatan proses terhenti
d = A._baca_terhenti()
d.setdefault(g, {})["pilihan:A"] = {"kunci": "pilihan:A", "folder": g, "jenis": "pilihan", "arg": [g, "A"], "judul": "x", "mode": "lanjut",
                                    "status": "henti", "sesi": "lama", "waktu": int(time.time()), "progres": None}
A._simpan_terhenti(d)
jalan("lanjut", [g, "pilihan:A"])
assert not n_ambil and urut == ["terjemah"], (n_ambil, urut)
ok("Lanjutkan langsung ke tahap yang belum selesai, teks tidak diambil ulang (juga setelah Inject)")

# 2) save & log dari main game bukan perubahan; pengaturan yang tidak berkaitan juga bukan
os.makedirs(os.path.join(g, "savedata"), exist_ok=True)
open(os.path.join(g, "savedata", "datasu.ksd"), "w").write("x")
open(os.path.join(g, "krkr.console.log"), "w").write("x")
P.SET["cek_pilih"] = not P.SET.get("cek_pilih")
jalan()
assert not n_ambil
# 3) yang benar-benar berubah: diambil ulang sekali, terjemahan lama tetap, dan alasannya ditulis
open(os.path.join(g, "scenario", "baru.ks"), "wb").write(b"\xff\xfe" + "新しい台詞です。[p]".encode("utf-16-le"))
o = jalan()
assert n_ambil == [1] and "file game baru: scenario/baru.ks" in o and "terjemahan lama dipertahankan" in o, o
jalan(); assert not n_ambil
lama_bhs = P.SET.get("bahasa_sumber")
P.SET["bahasa_sumber"] = "Jepang" if lama_bhs != "Jepang" else "otomatis"
o = jalan(); assert n_ambil == [1] and "pengaturan berubah: bahasa_sumber" in o, o
P.SET["bahasa_sumber"] = lama_bhs
jalan()
pr = A._pr(g)
P.tambah_jangan_terjemah(P.file_jangan_terjemah(pr), [("abc", "")])
o = jalan(); assert n_ambil == [1] and "jangan_terjemah.txt" in o, o
ok("file game / pengaturan / kamus yang berubah: teks diambil ulang sekali dengan alasan; save, log, setelan lain tidak")

# 4) Ambil teks berhenti di tengah -> Lanjutkan membaca ulang (hasil setengah tidak dipakai)
P._tulis_sidik_ambil(pr, {"sedang": True})
o = jalan(); assert n_ambil == [1] and "belum selesai" in o, o
# 5) game dari versi aplikasi lama (belum ada sidik): dinilai dari catatan tahap; file lebih baru dari itu = baca ulang
f = P._file_sidik_ambil(pr)
os.remove(f)
jalan(); assert not n_ambil and os.path.exists(f)
os.remove(f)
nanti = time.time() + 60
os.utime(os.path.join(g, "data.xp3"), (nanti, nanti))
if not os.path.exists(os.path.join(pr.asli, "data.xp3")):
    jalan(); assert n_ambil == [1]
# menu Ambil teks selalu membaca ulang
n_ambil.clear()
with contextlib.redirect_stdout(io.StringIO()):
    P._otomatis = False
    P.aksi_ekstrak(pr)
assert n_ambil == [1]
ok("Ambil teks yang terhenti diulang; game dari versi lama ikut langsung lanjut; menu Ambil teks tetap membaca ulang")

# 6) istilah yang sudah dijawab AI tetapi tetap kosong tidak dikirim lagi saat Lanjutkan
with open(P.file_istilah(pr), "w", encoding="utf-8") as fh:
    fh.write("アリス = \nユキ = \n剣 = pedang\n")
kirim = []
P.siapkan_kolam = lambda *a, **k: None
P.panggil_ai = lambda prompt, **k: (kirim.append(prompt), ("1|Alice\n2|ユキ", "x", "OK"))[1]
with contextlib.redirect_stdout(io.StringIO()):
    assert P.terjemahkan_istilah_kosong(pr, P.pola_engine(pr)) == 1
assert P.istilah_kosong(pr) == ["ユキ"] and P.istilah_belum_dicoba(pr) == [], P.istilah_belum_dicoba(pr)
P.panggil_ai = lambda prompt, **k: (kirim.append(prompt), (None, "x", "HABIS"))[1]
with open(P.file_istilah(pr), "a", encoding="utf-8") as fh:
    fh.write("盾 = \n")
with contextlib.redirect_stdout(io.StringIO()):
    P.terjemahkan_istilah_kosong(pr, P.pola_engine(pr))
assert P.istilah_belum_dicoba(pr) == ["盾"], P.istilah_belum_dicoba(pr)      # kuota habis bukan 'sudah dicoba'
ok("istilah: yang sudah dijawab AI tidak dikirim lagi tiap Lanjutkan; yang gagal karena kuota tetap dicoba")
# 6) Poles dan QC yang dijalankan sendiri (tab Periksa) terlihat di kartu tahap layar game: sedang berjalan, lalu selesai
import re, threading
gp = os.path.join(R, "KagPoles")
os.makedirs(gp, exist_ok=True)
open(os.path.join(gp, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(gp, "data.xp3"), {"scenario/first.ks": b"\xff\xfe" + "\r\n".join(
    f"これは{i}番目の台詞です。[p]" for i in range(130)).encode("utf-16-le")})
prp = A._pr(gp)
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_ekstrak(prp)
dp = P.muat_entries(prp)
for e_ in dp["entries"]:
    e_["translation"] = "Ini kalimat ke-" + re.search(r"(\d+)", e_["original"]).group(1) + " ya.[p]"
P.simpan_teks(prp, dp)
buka, asli_p = threading.Event(), (P.panggil_ai, P.cek_kualitas, P.jumlah_pekerja, P.Kolam, P.SET.get("cek_kualitas"))
n_ai = []


class _KolamTiruan:
    kombinasi, mati, key_mati = [{"id": "T:x", "prov": "gemini", "key": "k", "model": "gemini-2.5-flash", "prio": 0}], set(), set()

    def bangun(self, *a, **k):
        pass


def ai_lambat(prompt, *a, **k):
    n_ai.append(1)
    if len(n_ai) > 1:
        buka.wait(20)
    return json.dumps({"perbaikan": []}), "TES", "OK"


def tunggu(syarat, d=15):
    t = time.time()
    while not syarat() and time.time() - t < d:
        time.sleep(.02)
    assert syarat(), "".join(map(str, A.K.keluaran))[-600:]


def kartu():
    al = A.status(gp)["alur"]
    return al, {x["kunci"]: x for x in al["tahap"]}


P.panggil_ai, P.jumlah_pekerja, P.Kolam = ai_lambat, lambda *a, **k: 1, _KolamTiruan
try:
    al, _ = kartu()
    assert al["poles"] is None and not al["berjalan"], al
    A.mulai("pilihan", [gp, "P"], "Poles terjemahan")
    tunggu(lambda: (A.K.progres or {}).get("teks"))
    al, st = kartu()
    assert al["berjalan"] and al["poles"].get("jalan") and "/130" in al["poles"]["ket"] and al["poles"]["total"] == 130, al["poles"]
    assert all(x["st"] != "jalan" for x in al["tahap"]), al["tahap"]           # hanya Poles yang berjalan
    buka.set()
    tunggu(lambda: A.K.selesai)
    A.K.diambil.set()
    al, _ = kartu()
    assert al["poles"] == {"selesai": 130, "total": 130}, al["poles"]
    # model yang layak tidak ada lagi: Poles berhenti dengan sebabnya (bukan 'Selesai'), bisa dilanjutkan
    dp = P.muat_entries(prp)
    for e_ in dp["entries"][:40]:
        e_["translation"] = e_["translation"].replace("Ini kalimat", "Itu kalimat")
    P.simpan_teks(prp, dp)
    n_ai.clear()
    P.SET["pengecek_kecuali"] = ["gemini:gemini-2.5-flash"]
    A.mulai("pilihan", [gp, "P"], "Poles terjemahan")
    t_ = time.time()
    while not A.K.selesai and time.time() - t_ < 15:
        if A.K.tanya:
            A.jawab("1")
        time.sleep(.05)
    o = "".join(map(str, A.K.keluaran))
    assert A.K.selesai and not n_ai and "tidak ada model AI yang layak" in o and "gemini-2.5-flash (dikecualikan)" in o, o[-900:]
    ak = A.pesan_akhir()
    assert ak["atas"].startswith("Belum selesai") and "90 dari 130" in ak["bawah"], ak
    assert A.terhenti(gp)[0]["sebab"] == "tidak ada model AI yang layak", A.terhenti(gp)
    A.K.diambil.set()
    P.SET["pengecek_kecuali"] = []
    A.mulai("lanjut", [gp, "pilihan:P"], "Poles terjemahan")
    tunggu(lambda: A.K.selesai)
    A.K.diambil.set()
    assert n_ai and A._poles_hitung(gp) == (130, 130) and not A.terhenti(gp) and A._poles_sebab(gp) == "", A.terhenti(gp)
    for mode_cek, hasil_qc, harap in (("otomatis", {"belum": 0}, "ok"), ("mati", {"belum": 0}, "ok"), ("otomatis", {"belum": 7, "habis": True}, "terhenti")):
        buka.clear()
        P.SET["cek_kualitas"] = mode_cek
        P.cek_kualitas = lambda pr, paksa_ulang=False, h=hasil_qc: (buka.wait(20), h)[1]
        A.mulai("pilihan", [gp, "Q"], "QC terjemahan")
        tunggu(lambda: (P.baca_alur(prp).get("cek") or {}).get("st") == "jalan")
        al, st = kartu()
        assert st["cek"]["st"] == "jalan" and "sedang berjalan" in st["cek"]["ket"] and not al["poles"].get("jalan"), st["cek"]
        buka.set()
        tunggu(lambda: A.K.selesai)
        A.K.diambil.set()
        _, st = kartu()
        assert st["cek"]["st"] == harap, (mode_cek, hasil_qc, st["cek"], "".join(map(str, A.K.keluaran))[-600:])
finally:
    buka.set()
    P.panggil_ai, P.cek_kualitas, P.jumlah_pekerja, P.Kolam, P.SET["cek_kualitas"] = asli_p
W_ = open(os.path.join(AKAR, "android", "app", "src", "main", "assets", "web", "index.html"), encoding="utf-8").read()
assert "function alurLangsung" in W_ and "alurLangsung(r);" in W_ and "p.jalan" in W_
ok("Poles & QC yang dijalankan sendiri terlihat di kartu tahap: sedang berjalan dengan angkanya, lalu selesai / terhenti")
print("LULUS tes_lanjut_tahap")
