"""Uji mutu terjemahan cerita panjang: cek selaras per baris, rantai batch berurutan per pekerja, satu model dulu /
tunggu kuota, dan proses 2 (pengecek berbukti per bab, bab uji kesalahan tanaman, pilih pengecek & jumlahnya,
mode hemat Batch). Tanpa internet: AI tiruan. Pakai: python tests/tes_cek_kualitas.py <folder_kerja>"""
import os, sys, shutil, io, contextlib, re, time, threading, json
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def ok(t):
    print("  ok:", t)


# 1) cek selaras per baris (tanpa AI)
P.SET["cek_selaras"] = True
pas = {i: ("「今日はいい天気ですね、散歩に行こう」", f"Hari ini cerah, ayo jalan-jalan {i}.") for i in range(1, 7)}
pas[7] = ("「今日はいい天気ですね、散歩に行こう」", "Ya.")                                       # terlalu pendek: bergeser/terpotong
pas[8] = ("「本当に行くの？」", "Kamu benar-benar pergi.")                                             # tanda tanya hilang
pas[9] = ("アリスが来た。", "Arisa datang.")                                                           # istilah wajib tidak dipakai
r = P.cek_selaras_batch(pas, [("アリス", "Alice")])
assert set(r) == {7, 8, 9}, r
assert P.cek_selaras_batch({1: ("「本当に行くの？」", "Kamu benar-benar pergi?")}, []) == {}
ok("cek selaras: panjang jauh beda, tanda tanya hilang, istilah wajib hilang -> ditolak & diulang")

# 2) rantai batch berurutan per pekerja: urutan kirim berselang-seling, tiap potongan menunggu batch sebelumnya
bs = [[k] for k in range(10)]
urut = P.urut_rantai(bs, 3)
assert [b[0][0] for b in urut] == [0, 4, 8, 1, 5, 9, 2, 6, 3, 7], [b[0][0] for b in urut]
selesai, kunci = [], threading.Lock()


def kerja(b):
    time.sleep(0.01 * (3 - b[0] % 3))
    with kunci:
        selesai.append(b[0])
    return 1, 0, "-", []


from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(max_workers=3) as ex:
    list(ex.map(lambda x: P._rantai_jalan(kerja, *x), urut))
for pot in ([0, 1, 2, 3], [4, 5, 6, 7], [8, 9]):
    pos = [selesai.index(k) for k in pot]
    assert pos == sorted(pos), (pot, selesai)
ok("rantai: tiap pekerja mengerjakan potongan cerita bersambung secara berurutan, tanpa macet")


# 3) satu model dulu, tunggu model teratas, mode tunggu kuota
def kolam(*kom):
    k = P.Kolam()
    for n, (label, prov, key, model, prio) in enumerate(kom):
        k.kombinasi.append({"id": f"{label}:{model}", "prov": prov, "key": key, "label": label, "model": model, "base": None,
                            "cadangan": [], "prio": prio, "jeda_dasar": 0.0, "jeda_bawah": 0.0, "awal": [], "limit_t": 0.0,
                            "fase": 0, "lancar": 0, "next": 0.0, "last_used": 0.0, "busy": 0})
    return k


k = kolam(("G1", "gemini", "k1", "gemini-2.5-flash", 0), ("G2", "gemini", "k2", "gemini-2.5-flash", 0),
          ("G1", "gemini", "k1", "gemini-2.5-flash-lite", 1), ("G2", "gemini", "k2", "gemini-2.5-flash-lite", 1))
P.SET["satu_model"], P.SET["kuota_habis"] = True, "pindah"
dipakai = set()
for _ in range(6):
    c, t = k.pilih(set())
    dipakai.add(c["model"])
    k.lepas(c)
    c["next"] = 0
assert dipakai == {"gemini-2.5-flash"}, dipakai                  # dulu berselang-seling dengan flash-lite
for c in k.kombinasi[:2]:
    k.cooldown[c["id"]] = time.time() + 10                          # limit per menit sebentar: tunggu, jangan pindah
c, t = k.pilih(set())
assert c is None and 0 < t <= 10.5
for c in k.kombinasi[:2]:
    k.mati.add(c["id"])                                             # kuota harian habis di semua key
c, t = k.pilih(set())
assert c and c["model"] == "gemini-2.5-flash-lite"                 # mode pindah: model terdekat berikutnya
k.lepas(c)
P.SET["kuota_habis"] = "tunggu"
assert k.pilih(set()) == (None, None)                               # mode tunggu: berhenti (HABIS) -> lanjut otomatis nanti
c, t = k.pilih(set(), hanya={"gemini:gemini-2.5-flash-lite"})      # pengecek: model tertentu tetap bisa dipakai
assert c and c["model"] == "gemini-2.5-flash-lite"
P.SET["kuota_habis"] = "pindah"
ok("kolam: model sama di semua key dulu, limit sebentar ditunggu, kuota habis -> pindah atau tunggu sesuai setelan")

# 4) bukti temuan pengecek
baris = [(1, "アリス", "今日は学校に行かない。", "Hari ini aku pergi ke sekolah."),
         (2, "", "アリスが来た。", "Alice datang.")]
tm = P.saring_temuan([
    {"id": 1, "kategori": "salah_arti", "kutipan_asli": "行かない", "kutipan_terjemahan": "aku pergi", "alasan": "negasi hilang"},
    {"id": 2, "kategori": "salah_arti", "kutipan_asli": "来なかった", "kutipan_terjemahan": "datang", "alasan": "dikarang"},
    {"id": 2, "kategori": "nama_istilah", "kutipan_asli": "アリス", "kutipan_terjemahan": "Alice", "alasan": "?"},
    {"id": 3, "kategori": "salah_arti", "kutipan_asli": "x", "kutipan_terjemahan": "y", "alasan": "id lain"},
    {"id": 1, "kategori": "bebas", "kutipan_asli": "学校", "kutipan_terjemahan": "sekolah", "alasan": "kategori asing"},
], baris, [("アリス", "Alice")])
assert tm == {1: ("salah_arti", "negasi hilang")}, tm
assert P.urai_temuan('```json\n{"temuan": [{"id": 1}]}\n```') == [{"id": 1}] and P.urai_temuan("bukan json") == []
ok("bukti: kutipan harus ada di baris itu, kategori tetap, istilah yang sudah benar bukan temuan")

# 5) game KAG 150 baris -> ekstrak, isi terjemahan, satu baris dikarang AI
g = os.path.join(R, "CekGame"); os.makedirs(os.path.join(g, "scenario"))
open(os.path.join(g, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
naskah = ["*bab1|第一章"]
for n in range(150):
    if n == 75:
        naskah.append("*bab2|第二章")
    naskah.append(f"[nm t=\"アリス\"]「今日は{n}番目の話だよ、聞いてくれる？」[p]" if n % 2 else f"静かな朝が{n}回目に来た。[p]")
open(os.path.join(g, "scenario", "first.ks"), "wb").write(b"\xff\xfe" + "\r\n".join(naskah).encode("utf-16-le"))
pr = P.siapkan_game(g)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr)
data = P.muat_entries(pr)
es = data["entries"]
dlg = [i for i, e in enumerate(es) if e.get("kind") == "dialog"]
assert len(dlg) == 150
for i in dlg:
    n = int(re.search(r"(\d+)", es[i]["original"]).group(1))
    es[i]["translation"] = (f"「Ini cerita ke-{n}, mau dengar, kan?」[p]" if "番目" in es[i]["original"]
                            else f"Pagi yang tenang datang untuk ke-{n} kalinya.[p]")
salah = dlg[40]
es[salah]["translation"] = es[salah]["translation"].replace("[p]", " Lalu semua pergi ke pasar membeli ikan.[p]")
P.simpan_teks(pr, data)
assert P.perlu_cek_otomatis(pr)

# 6) bab uji: kesalahan ditanam kode, pengecek sempurna dapat skor 100, pengecek buta 0
pola = P.pola_engine(pr)
bu, tanam = P.buat_bab_uji(es, pola)
assert len(bu) == 100 and 15 <= len(tanam) <= 20, (len(bu), len(tanam))
asli_tl = {k + 1: P._bersih(es[i]["translation"], pola) for k, i in enumerate([i for i in dlg if P.baris_dicek(es[i])][25:125])}


def pengecek_sempurna(bar):
    out = []
    for i, p, a, tl in bar:
        if tl != asli_tl.get(i):
            kat = tanam.get(i, "salah_arti")
            out.append({"id": i, "kategori": kat, "kutipan_asli": a[:4], "kutipan_terjemahan": tl[:6], "alasan": "uji"})
    return out


tm = P.saring_temuan(pengecek_sempurna(bu), bu)
assert P.skor_uji(tm, tanam, len(bu)) == 100, P.skor_uji(tm, tanam, len(bu))
assert P.skor_uji({}, tanam, len(bu)) == 0
assert P.skor_uji({i: 1 for i in range(1, 101)}, tanam, len(bu)) < 10          # menandai semua: skor rendah
ok(f"bab uji: {len(tanam)} kesalahan ditanam di 100 baris, skor = tertangkap - tanda palsu")

# 7) pilih pengecek: tabel mutu -> bab uji -> lolos dalam 10 poin -> jumlah sesuai kebutuhan
P.KOLAM = kolam(("G1", "gemini", "k1", "gemini-2.5-pro", 0), ("G1", "gemini", "k1", "gemini-2.5-flash", 1),
                ("Q1", "groq", "q1", "llama-3.3-70b-versatile", 1000), ("Q1", "groq", "q1", "llama-3.1-8b-instant", 1001))
assert P.calon_pengecek()[0] == "gemini:gemini-2.5-pro" and P.calon_pengecek()[-1] == "groq:llama-3.1-8b-instant"
assert P.calon_pengecek(batch=True) == ["gemini:gemini-2.5-pro", "gemini:gemini-2.5-flash"]
skor_palsu = {"gemini:gemini-2.5-pro": 85, "gemini:gemini-2.5-flash": 78, "groq:llama-3.3-70b-versatile": 70,
              "groq:llama-3.1-8b-instant": 30}
asli_uji = P.uji_pengecek
P.uji_pengecek = lambda pr_, es_, pola_, kandidat, bahasa: {p: skor_palsu[p] for p in kandidat}
try:
    pilih, skor, pesan = P.pilih_pengecek(pr, es, pola, 40, "Jepang")
    assert pilih == ["gemini:gemini-2.5-pro"], pilih                       # jatah pro (50) cukup untuk 40 permintaan
    pilih, skor, pesan = P.pilih_pengecek(pr, es, pola, 120, "Jepang")
    assert pilih == ["gemini:gemini-2.5-pro", "gemini:gemini-2.5-flash"], pilih    # 70b tertinggal 15 poin: tidak lolos
    pilih, skor, pesan = P.pilih_pengecek(pr, es, pola, 5000, "Jepang")
    assert pilih == ["gemini:gemini-2.5-pro", "gemini:gemini-2.5-flash"] and "hari" in pesan, pesan
    pk = P.baca_json(os.path.join(pr.kerja, "pengecek_peringkat.json"))
    peran = {b["pid"]: b["peran"] for b in pk["model"]}
    assert peran == {"gemini:gemini-2.5-pro": "dipakai", "gemini:gemini-2.5-flash": "dipakai",
                     "groq:llama-3.3-70b-versatile": "tidak lolos", "groq:llama-3.1-8b-instant": "tidak lolos"}, peran
    # AI lain yang skornya tidak jauh dari AI utama -> cadangan (diuji: model terbaik tiap penyedia ikut bab uji)
    skor_palsu["groq:llama-3.3-70b-versatile"] = 80
    pilih, skor, pesan = P.pilih_pengecek(pr, es, pola, 40, "Jepang")
    pk = P.baca_json(os.path.join(pr.kerja, "pengecek_peringkat.json"))
    assert pilih == ["gemini:gemini-2.5-pro"] and [b["pid"] for b in pk["model"]][:3] == [
        "gemini:gemini-2.5-pro", "gemini:gemini-2.5-flash", "groq:llama-3.3-70b-versatile"], pk["model"]
    assert {b["pid"]: b["peran"] for b in pk["model"]}["groq:llama-3.3-70b-versatile"] == "cadangan", pk["model"]
    skor_palsu["groq:llama-3.3-70b-versatile"] = 70
    # AI utama = Groq: model Groq didahulukan walau tabel mutu Gemini lebih tinggi
    P.SET["penyedia_utama"] = "groq"
    assert P.calon_pengecek()[0] == "groq:llama-3.3-70b-versatile", P.calon_pengecek()
    P.SET["penyedia_utama"] = "gemini"
    # tambahkan ke QC: model berskor rendah ikut daftar, tetapi urutannya menurut skor (paling belakang)
    def uji_t(pr_, es_, pola_, kandidat, bahasa):
        return {p: s for p, s in {"gemini:gemini-2.5-pro": 92, "gemini:gemini-2.5-flash": 60,
                                  "groq:llama-3.3-70b-versatile": 88}.items() if p in kandidat}
    P.uji_pengecek = uji_t
    P.SET["pengecek_tambah"] = []
    pk0 = {b["pid"]: b["peran"] for b in P.susun_peringkat(P.calon_pengecek(), uji_t(0, 0, 0, P.calon_pengecek(), 0))}
    assert pk0["gemini:gemini-2.5-flash"] == "tidak lolos", pk0
    P.SET["pengecek_tambah"] = ["gemini:gemini-2.5-flash"]
    pilih, skor, pesan = P.pilih_pengecek(pr, es, pola, 5, "Jepang")
    pk = P.baca_json(os.path.join(pr.kerja, "pengecek_peringkat.json"))["model"]
    pk = [(b["pid"], b["peran"], b["tambah"]) for b in pk if b["uji"] is not None]
    assert pilih == ["gemini:gemini-2.5-pro"] and pk[-1] == ("gemini:gemini-2.5-flash", "cadangan", True) \
        and pk[1][0].startswith("groq:"), (pilih, pk)
    # skor < 40 tetap tidak dipakai; sematan versi lama dibaca sebagai tambahan
    assert P._lolos({"gemini:gemini-2.5-pro": 92, "gemini:gemini-2.5-flash": 39}) == ["gemini:gemini-2.5-pro"]
    del P.SET["pengecek_tambah"]
    P.SET["pengecek_sematkan"] = ["groq:x"]
    assert P.pengecek_tambah() == ["groq:x"]
    P.SET["pengecek_sematkan"], P.SET["pengecek_kecuali"] = [], ["gemini:gemini-2.5-pro"]
    assert "gemini:gemini-2.5-pro" not in P.calon_pengecek()
    P.SET["pengecek_kecuali"] = []
finally:
    P.uji_pengecek = asli_uji
ok("pilih pengecek: AI utama dulu, AI lain diuji & jadi cadangan bila skornya dekat, tabel peringkat tersimpan")

# 7c) penjaga cadangan: cadangan AI lain yang menandai jauh lebih banyak daripada AI utama dihentikan
lj = {"gemini:gemini-2.5-pro": [3, 300, 15], "groq:llama-3.3-70b-versatile": [1, 100, 40]}
assert not P.cadangan_menyimpang("groq:llama-3.3-70b-versatile", lj)        # baru 1 potongan: belum dinilai
lj["groq:llama-3.3-70b-versatile"] = [2, 200, 80]
assert P.cadangan_menyimpang("groq:llama-3.3-70b-versatile", lj).startswith("40%"), lj
assert not P.cadangan_menyimpang("gemini:gemini-2.5-pro", {"gemini:gemini-2.5-pro": [5, 500, 300]})   # AI utama: tidak
lj["groq:llama-3.3-70b-versatile"] = [2, 200, 16]                            # 8% vs 5%: wajar
assert not P.cadangan_menyimpang("groq:llama-3.3-70b-versatile", lj)
# 7d) kuota disisakan untuk cek: model pengecek yang sisa jatahnya tinggal bagian cek tidak dipakai menerjemahkan
k_s = kolam(("S1", "gemini", "ks1", "gemini-2.5-flash", 0), ("S2", "groq", "ks2", "llama-3.3-70b-versatile", 1))
lama_k, P.KOLAM = P.KOLAM, k_s
k_s.sisa_cek = {"gemini:gemini-2.5-flash": 20}
c_s, _t = k_s.pilih(set())
assert c_s and c_s["prov"] == "groq", c_s
c_s, _t = k_s.pilih(set(), hanya={"gemini:gemini-2.5-flash"})
assert c_s and c_s["prov"] == "gemini", c_s                                  # cek kualitas tetap boleh memakainya
k_s.sisa_cek = {"gemini:gemini-2.5-flash": 5}                                  # jatah masih lebih: boleh menerjemahkan
c_s, _t = k_s.pilih(set())
assert c_s and c_s["prov"] == "gemini", c_s
P.KOLAM = lama_k
ok("penjaga cadangan menyimpang; kuota disisakan untuk cek; tambahkan/kecualikan pengecek")

kolam_7 = P.KOLAM
# 7a) sisa jatah dihitung dari pemakaian hari ini: AI utama yang sudah terkuras terjemahan turun di peringkat
P.KOLAM = kolam(("Z1", "gemini", "kz1", "gemini-2.5-flash", 0), ("Z2", "groq", "kz2", "llama-3.3-70b-versatile", 1))
assert P.jatah_model("gemini:gemini-2.5-flash") == 20
for _ in range(18):
    P.catat_pakai({"key": "kz1", "prov": "gemini", "model": "gemini-2.5-flash"}, token=10)
assert P.jatah_model("gemini:gemini-2.5-flash") == 2, P.jatah_model("gemini:gemini-2.5-flash")
assert P.calon_pengecek()[0] == "gemini:gemini-2.5-flash"           # masih ada sisa: AI utama tetap didahulukan
for _ in range(2):
    P.catat_pakai({"key": "kz1", "prov": "gemini", "model": "gemini-2.5-flash"}, token=10)
assert P.calon_pengecek()[0] == "groq:llama-3.3-70b-versatile", P.calon_pengecek()   # sisa 0: AI lain naik
P.KOLAM = kolam_7
ok("pengecek: sisa jatah hari ini dihitung dari pemakaian; AI utama yang habis turun ke bawah")
# 7b) semua Gemini sudah habis kuota hari ini: tidak dicoba lagi, pengecek diambil dari Groq yang masih siap
k_h = kolam(("G1", "gemini", "kh1", "gemini-2.5-pro", 0), ("G1", "gemini", "kh1", "gemini-2.5-flash", 1),
            ("G2", "gemini", "kh2", "gemini-2.5-pro", 2), ("G2", "gemini", "kh2", "gemini-2.5-flash", 3),
            ("Q1", "groq", "qh1", "llama-3.3-70b-versatile", 1000), ("Q1", "groq", "qh1", "openai/gpt-oss-120b", 1001))
for kk in ("kh1", "kh2"):
    for mm in ("gemini-2.5-pro", "gemini-2.5-flash"):
        P._catat_harian({"key": kk, "prov": "gemini"}, habis="10:00", habis_model=mm)
with contextlib.redirect_stdout(io.StringIO()):
    assert k_h.tandai_habis_hari_ini() == 4
P.KOLAM = k_h
assert all(p.startswith("groq:") for p in P.calon_pengecek()), P.calon_pengecek()
# habis baru ketahuan saat bab uji (kolam belum tahu): calon berikutnya diuji, tidak langsung menyerah
P.KOLAM = kolam(("G1", "gemini", "kx1", "gemini-2.5-pro", 0), ("G1", "gemini", "kx1", "gemini-2.5-flash", 1),
                ("G1", "gemini", "kx1", "gemini-2.0-flash", 2), ("G1", "gemini", "kx1", "gemini-2.5-flash-lite", 3),
                ("Q1", "groq", "qx1", "llama-3.3-70b-versatile", 1000))
diuji_7b = []
def _uji_7b(pr_, es_, pola_, kandidat, bahasa):
    diuji_7b.extend(kandidat)
    return {p: 72 for p in kandidat if p.startswith("groq:")}
P.uji_pengecek = _uji_7b
try:
    pilih, skor, pesan = P.pilih_pengecek(pr, es, pola, 40, "Jepang")
    assert pilih == ["groq:llama-3.3-70b-versatile"], (pilih, pesan, diuji_7b)
finally:
    P.uji_pengecek = asli_uji
P.KOLAM = kolam_7
ok("pengecek: key/model yang habis hari ini dilewati; calon yang gagal bab uji diganti calon berikutnya (Groq)")

# 8) proses 2 utuh: hanya baris yang ditandai dengan bukti yang diterjemahkan ulang; satu bab = satu pengecek
panggilan = []
asli_panggil = P.panggil_ai


def ai_palsu(prompt, sistem=None, *a, **kw):
    if kw.get("hanya"):
        pid = next(iter(kw["hanya"]))
        bar = [(int(m.group(1)), m.group(2), m.group(3), m.group(4))
               for m in re.finditer(r"^(\d+) \| (.*?) \| (.*?) \| (.*)$", prompt, re.M)]
        panggilan.append((pid, bar[0][0], bar[-1][0]))
        temuan = [{"id": i, "kategori": "tambahan", "kutipan_asli": "", "kutipan_terjemahan": "pergi ke pasar",
                   "alasan": "isi dikarang"} for i, p, a_, tl in bar if "pasar" in tl]
        temuan += [{"id": bar[1][0], "kategori": "salah_arti", "kutipan_asli": "tidak ada di teks",
                    "kutipan_terjemahan": "juga tidak ada", "alasan": "tanpa bukti"}]
        return json.dumps({"temuan": temuan}), pid, "OK"
    return asli_panggil(prompt, sistem, *a, **kw)


P.SET["cek_pilih"] = False          # mekanisme cek penuh (mode Teliti); cek selektif diuji di tes_bahasa_campur
P.panggil_ai = ai_palsu
P.uji_pengecek = lambda pr_, es_, pola_, kandidat, bahasa: {p: skor_palsu[p] for p in kandidat}
pr._tes_cek = True
try:
    # cek terhenti sesudah semua bab dicek tapi sebelum temuan diterapkan (Hentikan / aplikasi ditutup): temuannya
    # tersimpan, dan Terjemahkan berikutnya menerapkannya tanpa mengecek ulang (dulu hilang dan tidak pernah diulang)
    asli_terapkan = P._terapkan_temuan
    def _putus(*a_, **k_):
        raise KeyboardInterrupt
    P._terapkan_temuan = _putus
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            P.cek_kualitas(pr)
        raise AssertionError("seharusnya terhenti")
    except KeyboardInterrupt:
        pass
    finally:
        P._terapkan_temuan = asli_terapkan
        P.BERHENTI.clear()
    st_cek = json.load(open(os.path.join(pr.kerja, "cek_kualitas.json"), encoding="utf-8"))
    assert list(st_cek["temuan"].values())[0]["kat"] == "tambahan" and len(st_cek["temuan"]) == 1, st_cek["temuan"]
    n_sebelum = len(panggilan)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        hasil = P.cek_kualitas(pr)
    out = buf.getvalue()
    assert len(panggilan) == n_sebelum and "temuan dari cek sebelumnya" in out, out[-600:]    # tidak dicek ulang
    assert not json.load(open(os.path.join(pr.kerja, "cek_kualitas.json"), encoding="utf-8"))["temuan"]
    assert hasil["ulang"] == 1 and hasil["ditandai"] == 1, (hasil, out[-800:])
    es2 = P.muat_entries(pr)["entries"]
    assert "pasar" not in es2[salah]["translation"] and es2[salah]["translation"].startswith("(TL)"), es2[salah]["translation"]
    assert all(es2[i]["translation"] == es[i]["translation"] for i in dlg if i != salah)
    per_bab = {}
    for pid, a_, b_ in panggilan:
        bab = "bab1" if a_ <= dlg[74] else "bab2"
        per_bab.setdefault(bab, set()).add(pid)
    assert all(len(v) == 1 for v in per_bab.values()), per_bab
    n0 = len(panggilan)
    with contextlib.redirect_stdout(io.StringIO()):
        h2 = P.cek_kualitas(pr)                                       # hanya potongan yang barisnya diulang dicek lagi
    assert h2["ditandai"] == 0 and len(panggilan) - n0 == 1, (h2, panggilan[n0:])
    with contextlib.redirect_stdout(io.StringIO()):
        assert P.cek_kualitas(pr) == {"potongan": 0}
    # menu QC terjemahan (Q): sesi cek dijalankan lagi tanpa menerjemahkan ulang; bagian yang sudah dicek dilewati.
    # QU: dari awal, semua bagian dicek lagi; terjemahan yang benar tetap utuh
    tl_qc = [e["translation"] for e in P.muat_entries(pr)["entries"]]
    n_q = len(panggilan)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert P.jalankan_qc(pr) == {"potongan": 0}
    assert len(panggilan) == n_q and "QC TERJEMAHAN" in buf.getvalue(), buf.getvalue()
    with contextlib.redirect_stdout(io.StringIO()):
        P.jalankan_qc(pr, ulang=True)
    assert len(panggilan) > n_q, "QC dari awal harus mengecek lagi"
    assert [e["translation"] for e in P.muat_entries(pr)["entries"]] == tl_qc
    with contextlib.redirect_stdout(io.StringIO()):
        assert P.jalankan_pilihan(pr, "q") is None and len(panggilan) > n_q
    ok("proses 2: 1 baris dikarang ditandai dengan bukti & diulang (juga bila cek terhenti sebelum diterapkan), "
       "temuan tanpa bukti dibuang, baris lain utuh, "
       "bab yang sudah dicek tidak diulang (kecuali potongan yang barisnya baru diterjemahkan ulang)")

    # rem 30%: pengecek yang menandai terlalu banyak -> potongan ditahan, tidak diterjemahkan ulang
    data = P.muat_entries(pr)
    for i in dlg:
        data["entries"][i]["translation"] = data["entries"][i]["translation"].replace("[p]", " Lalu pergi ke pasar.[p]") \
            if "pasar" not in data["entries"][i]["translation"] else data["entries"][i]["translation"]
    P.simpan_teks(pr, data)
    with contextlib.redirect_stdout(io.StringIO()) as b3:
        hasil = P.cek_kualitas(pr)
    assert hasil["ulang"] == 0 and hasil["ditahan"] >= 1 and "DITAHAN" in b3.getvalue(), hasil
    ok("rem: potongan dengan > 30% baris ditandai ditahan untuk diperiksa sendiri")

    # pengecek kena limit/kuota habis: bab dipindah ke pengecek lain; semua habis -> 'belum dicek' + lanjut otomatis
    def ai_habis(mati):
        def f(prompt, sistem=None, *a, **kw):
            if kw.get("hanya") and next(iter(kw["hanya"])) in mati:
                pid_ = next(iter(kw["hanya"]))
                panggilan.append((pid_, -1, -1))
                for c_ in P.KOLAM.kombinasi:                  # kuota harian habis: kolam menandai semua key model itu
                    if f"{c_['prov']}:{c_['model']}" == pid_:
                        P.KOLAM.mati.add(c_["id"])
                return None, None, "HABIS"
            return ai_palsu(prompt, sistem, *a, **kw)
        return f
    os.remove(P._file_cek(pr))
    P.panggil_ai = ai_habis({"gemini:gemini-2.5-pro"})
    P.SET["lanjut_otomatis"] = True
    with contextlib.redirect_stdout(io.StringIO()) as b5:
        h5 = P.cek_kualitas(pr)
    o5 = b5.getvalue()
    assert h5.get("belum") == 0 and "Diganti" in o5 and "2.5-pro -> gemini-2.5-flash" in o5, o5[-900:]   # AI utama dulu
    assert "Cek kualitas: " in o5 and "baris dicek" in o5, o5[-900:]           # bar progres cek (log biasa)
    os.remove(P._file_cek(pr))
    P.panggil_ai = ai_habis(set(skor_palsu))
    with contextlib.redirect_stdout(io.StringIO()) as b6:
        h6 = P.cek_kualitas(pr)
    o6 = b6.getvalue()
    es6 = P.muat_entries(pr)["entries"]
    assert h6["belum"] > 0 and all(es6[i].get("belum_dicek") for i in dlg), (h6, o6[-900:])
    assert "Belum dicek" in o6 and P.baca_lanjut_kuota(), o6[-900:]
    P.KOLAM.mati.clear()
    # sibuk / limit per menit (kolam TIDAK menandai habis harian): pengecek istirahat sebentar lalu dipakai lagi,
    # cek tidak berhenti dan tidak menunggu kuota pulih esok hari
    sibuk = {"n": 0}
    def ai_sibuk(prompt, sistem=None, *a, **kw):
        if kw.get("hanya") and sibuk["n"] < 3:
            sibuk["n"] += 1
            return None, None, "HABIS"
        return ai_palsu(prompt, sistem, *a, **kw)
    P.SET["cek_rehat_detik"] = 0.2
    P.hapus_lanjut_kuota()
    os.remove(P._file_cek(pr))
    P.panggil_ai = ai_sibuk
    with contextlib.redirect_stdout(io.StringIO()) as b7:
        h7 = P.cek_kualitas(pr)
    assert h7.get("belum") == 0 and not h7.get("habis") and not P.baca_lanjut_kuota(), (h7, b7.getvalue()[-900:])
    # potongan berisi kalimat yang ditolak filter keamanan (BLOK): pengecek TIDAK dianggap habis, potongan itu
    # dicoba di penyedia lain lalu dilewati; potongan lain tetap dicek, tidak menunggu kuota pulih
    teks_blok = "静かな朝が0回目に来た"
    dipanggil_blok = []
    def ai_blok(prompt, sistem=None, *a, **kw):
        if kw.get("hanya") and teks_blok in prompt:
            dipanggil_blok.append(next(iter(kw["hanya"])))
            return None, None, "BLOK"
        return ai_palsu(prompt, sistem, *a, **kw)
    P.hapus_lanjut_kuota()
    os.remove(P._file_cek(pr))
    P.panggil_ai = ai_blok
    with contextlib.redirect_stdout(io.StringIO()) as b8:
        h8 = P.cek_kualitas(pr)
    o8 = b8.getvalue()
    es8 = P.muat_entries(pr)["entries"]
    assert h8.get("belum") == 0 and not h8.get("habis") and not P.baca_lanjut_kuota(), (h8, o8[-900:])
    assert "Ditolak AI" in o8 and es8[dlg[0]].get("belum_dicek"), o8[-900:]
    assert len(dipanggil_blok) <= 2, dipanggil_blok             # paling banyak 1 penyedia lain dicoba
    with contextlib.redirect_stdout(io.StringIO()) as b9:      # cek berikutnya tidak mengulang potongan yang ditolak
        P.cek_kualitas(pr)
    assert len(dipanggil_blok) <= 2 and "semua bab sudah dicek" in b9.getvalue(), (dipanggil_blok, b9.getvalue()[-400:])
    # semua pengecek dibatasi per menit + satu model gratis yang selalu gagal: MENUNGGU, bukan menguji model terus.
    # Dulu: glm:free diuji 3 kali dan model Gemini lain diuji setiap kali semua pengecek istirahat (kuota habis untuk uji)
    kolam_lama, ukuran_lama = P.KOLAM, P.CEK_UKURAN
    P.KOLAM = kolam(("G1", "gemini", "m1", "gemini-3.6-flash", 0), ("G1", "gemini", "m1", "gemini-3.8-flash", 1),
                    ("G1", "gemini", "m1", "gemini-3.5-flash", 2), ("G1", "gemini", "m1", "gemini-3-flash-preview", 3),
                    ("R1", "openrouter", "m2", "z-ai/glm-5.3:free", 2000))
    # memeriksa kuota dibuat lambat: dulu model yang ditolak baru dicatat istirahat SETELAH kunci antreannya dilepas, jadi
    # di sela itu pekerja lain ikut mengirim permintaan yang pasti ditolak (di mesin lambat 18 penolakan, bukan 10)
    class _Lambat(list):
        def __iter__(self):
            if threading.current_thread() is not threading.main_thread():
                time.sleep(0.02)
            return super().__iter__()
    P.KOLAM.kombinasi = _Lambat(P.KOLAM.kombinasi)
    P.CEK_UKURAN = 5
    for f_ in (P._file_cek(pr), P._file_uji(pr), P._file_awal(pr)):
        if os.path.exists(f_):
            os.remove(f_)
    catat = {"uji": [], "cek_ok": 0, "cek_gagal": 0, "sedang_uji": False, "jendela": {}}
    kunci_c = threading.Lock()
    MENIT = 0.5                                              # satu "menit" tiruan
    def ai_menit(prompt, sistem=None, *a, **kw):
        pid_ = next(iter(kw["hanya"])) if kw.get("hanya") else ""
        if not pid_:
            return ai_palsu(prompt, sistem, *a, **kw)
        time.sleep(0.03)                                     # waktu jawab: pekerja lain sempat mengantre di model ini
        with kunci_c:
            if catat["sedang_uji"]:
                catat["uji"].append(pid_)
                catat["uji_telat"] = catat.get("uji_telat", 0) + (catat["cek_ok"] + catat["cek_gagal"] > 0)
            w = [t for t in catat["jendela"].get(pid_, []) if t > time.time() - MENIT]
            boleh = not pid_.startswith("openrouter") and len(w) < 3
            if boleh:
                w.append(time.time())
            catat["jendela"][pid_] = w
            if not catat["sedang_uji"]:
                catat["cek_ok" if boleh else "cek_gagal"] += 1
        return ai_palsu(prompt, sistem, *a, **kw) if boleh else (None, None, "HABIS")
    uji_asli_m = P.uji_pengecek
    def uji_m(pr_, es_, pola_, kandidat, bahasa):
        catat["sedang_uji"] = True
        try:
            return {p: 90 for p in asli_uji(pr_, es_, pola_, kandidat, bahasa)}
        finally:
            catat["sedang_uji"] = False
    P.uji_pengecek, P.panggil_ai, P.SET["cek_rehat_detik"] = uji_m, ai_menit, MENIT
    try:
        with contextlib.redirect_stdout(io.StringIO()) as bm:
            hm = P.cek_kualitas(pr)
        om = bm.getvalue()
        print(f"  simulasi limit per menit: uji {len(catat['uji'])}x {sorted(catat['uji'])}, cek berhasil {catat['cek_ok']}, "
              f"ditolak {catat['cek_gagal']}, belum {hm.get('belum')}")
        assert hm.get("belum") == 0 and not hm.get("habis") and catat["cek_ok"] >= 30, (hm, om[-1200:])
        assert catat["uji"].count("openrouter:z-ai/glm-5.3:free") <= 1 and len(catat["uji"]) <= 4, catat["uji"]
        assert "openrouter:z-ai/glm-5.3:free" in P.uji_baru_gagal(pr)
        assert catat["uji_telat"] == 0, catat                  # tabel disusun sekali di awal; tidak ada uji selama cek
        pkm = P.baca_json(os.path.join(pr.kerja, "pengecek_peringkat.json"))["model"]
        prm = {b["pid"].split(":", 1)[1]: b["peran"] for b in pkm}
        assert prm["gemini-3.6-flash"] in ("dipakai", "cadangan") and prm["gemini-3.8-flash"] in ("dipakai", "cadangan"), prm
        assert prm["z-ai/glm-5.3:free"] == "tidak tersedia" and pkm[-1]["pid"].endswith("glm-5.3:free"), prm
        assert "UTAMA (dipakai)" in om and "cadangan" in om, om[:1500]
        assert catat["cek_gagal"] <= catat["cek_ok"] // 2, catat                # tidak menyerbu model yang baru pulih
        # sesi berikutnya: skor tersimpan dan kegagalan diingat -> tidak ada bab uji sama sekali
        n_uji = len(catat["uji"])
        os.remove(P._file_cek(pr))
        with contextlib.redirect_stdout(io.StringIO()):
            P.cek_kualitas(pr)
        assert len(catat["uji"]) == n_uji, catat["uji"]
    finally:
        P.KOLAM, P.CEK_UKURAN, P.uji_pengecek = kolam_lama, ukuran_lama, uji_asli_m
        P.hapus_lanjut_kuota()
        for f_ in (P._file_uji(pr), P._file_awal(pr)):
            if os.path.exists(f_):
                os.remove(f_)
    ok("pengecek dibatasi per menit: menunggu, bukan menguji model terus; model yang gagal diuji diingat")
    P.SET.pop("cek_rehat_detik", None)
    P.panggil_ai = ai_palsu
    os.remove(P._file_cek(pr))
    with contextlib.redirect_stdout(io.StringIO()):
        P.cek_kualitas(pr)
    assert not any(e.get("belum_dicek") for e in P.muat_entries(pr)["entries"])     # sudah dicek: tanda dilepas
    P.hapus_lanjut_kuota()
    ed = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "editor.html"), encoding="utf-8").read()
    assert 'value="belum_dicek"' in ed and "e.belum_dicek" in ed
    ok("pengecek kena limit: bab dipindah ke pengecek lain; semua habis -> baris ditandai 'belum dicek' & lanjut otomatis")

    # mode hemat AI (Batch): pengecek hanya Gemini, dikirim sebagai satu pekerjaan Batch lalu hasilnya diambil
    P.SET["mode_hemat_batch"], P.SET["gemini_keys"] = True, ["kunci-uji"]
    P.BATCH_SISA_BIASA = 0
    os.remove(P._file_cek(pr))
    with contextlib.redirect_stdout(io.StringIO()) as b4:
        h1 = P.cek_kualitas(pr)
    assert h1.get("batch") == "kirim" and os.path.exists(P._file_batch_cek(pr)), (h1, b4.getvalue())
    with contextlib.redirect_stdout(io.StringIO()):
        h2 = P.cek_kualitas(pr)
    assert not os.path.exists(P._file_batch_cek(pr)) and "ulang" in h2, h2
    # key menolak Batch API (mis. key gratis): cek tetap jalan dengan cara biasa, Batch tidak dicoba lagi untuk key ini
    asli_kirim = P._batch_kirim

    def kirim_tolak(*a_, **k_):
        raise RuntimeError("Batch tidak bisa dikirim (HTTP 400: FAILED_PRECONDITION). Mode hemat butuh key Gemini yang mendukung Batch API.")
    P._batch_kirim = kirim_tolak
    os.remove(P._file_cek(pr))
    n_sebelum = len(panggilan)
    try:
        with contextlib.redirect_stdout(io.StringIO()) as b7:
            h7 = P.cek_kualitas(pr)
    finally:
        P._batch_kirim = asli_kirim
    assert h7 and "batch" not in h7 and len(panggilan) > n_sebelum and "cara biasa" in b7.getvalue(), (h7, b7.getvalue()[-600:])
    assert not P.batch_hemat_aktif() and P.SET["batch_gagal"]["keys"] == P._sidik_keys_gemini()
    P.SET["gemini_keys"] = ["kunci-uji-lain"]
    assert P.batch_hemat_aktif()                       # key lain: dicoba lagi
    P.SET.pop("batch_gagal", None)
    P.SET["mode_hemat_batch"] = False
    ok("mode hemat AI: cek dikirim sebagai pekerjaan Batch Gemini, hasil diambil di jalan berikutnya")
finally:
    P.panggil_ai = asli_panggil
    P.uji_pengecek = asli_uji
# 9) Terjemahkan utuh (AI tiruan, 3 pekerja, batch kecil): rantai berurutan dipakai, semua baris jadi, tidak macet
P.KOLAM = None
g2 = os.path.join(R, "RantaiGame"); os.makedirs(os.path.join(g2, "scenario"))
open(os.path.join(g2, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g2, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
open(os.path.join(g2, "scenario", "a.ks"), "wb").write(
    b"\xff\xfe" + "\r\n".join(f"「これは{n}番目の台詞です」[p]" for n in range(120)).encode("utf-16-le"))
pr2 = P.siapkan_game(g2)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr2)
P.SET.update({"maks_baris_batch": 10, "pekerja": 3, "konfirmasi_mulai": False, "analisis_awal": "mati", "pakai_kamus": False})
log = os.path.join(R, "prompt.log")
os.environ["PENERJEMAH_TES_LOG"] = log
t0 = time.time()
with contextlib.redirect_stdout(io.StringIO()):
    P.terjemah(pr2)
del os.environ["PENERJEMAH_TES_LOG"]
es3 = P.muat_entries(pr2)["entries"]
assert all(e["translation"].startswith("(TL)") for e in es3 if e.get("kind") == "dialog"), [e["translation"] for e in es3][:3]
isi = open(log, encoding="utf-8").read()
assert isi.count("=====PROMPT=====") >= 12 and time.time() - t0 < 120
assert "'asli => terjemahan'" in isi and "(TL)" in isi.split("KONTEKS SEBELUMNYA")[2]   # konteks berisi terjemahan jadi
ok("Terjemahkan utuh dengan 3 pekerja: potongan bersambung, konteks sebelumnya berisi terjemahan yang sudah jadi")
# 10) pengecek dipilih di AWAL proses 1 dari baris dialog awal game ini, lalu disisihkan dari sisa terjemahan
g3 = os.path.join(R, "AwalGame"); os.makedirs(os.path.join(g3, "scenario"))
open(os.path.join(g3, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g3, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
open(os.path.join(g3, "scenario", "a.ks"), "wb").write(
    b"\xff\xfe" + "\r\n".join(f"\"This is line number {n} of the long story, right?\"[p]" for n in range(260)).encode("utf-16-le"))
pr3 = P.siapkan_game(g3)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr3)
es4 = P.muat_entries(pr3)["entries"]
blok = P.blok_uji_awal(es4)
dlg4 = [i for i, e in enumerate(es4) if e.get("kind") == "dialog"]
assert blok == dlg4[5:105], (blok[:3], dlg4[:7])
P.KOLAM = kolam(("G1", "gemini", "k1", "gemini-3.8-flash", 0), ("G1", "gemini", "k1", "gemma-4-31b-it", 1),
                ("Q1", "groq", "q1", "openai/gpt-oss-120b", 1000))
dilihat = {}


def uji_awal(pr_, es_, pola_, kandidat, bahasa):
    dilihat["n"] = len(es_)
    dilihat["terjemah"] = all(e["translation"].startswith("(TL)") for e in es_)
    return {p: {"gemini:gemini-3.8-flash": 88, "gemini:gemma-4-31b-it": 84, "groq:openai/gpt-oss-120b": 60}[p] for p in kandidat}


asli_uji, asli_cek = P.uji_pengecek, P.cek_kualitas
P.uji_pengecek, P.cek_kualitas = uji_awal, (lambda pr_, paksa_ulang=False: dilihat.setdefault("proses2", True))
pr3._tes_cek = True
try:
    with contextlib.redirect_stdout(io.StringIO()) as b5:
        P.terjemah(pr3)
finally:
    P.uji_pengecek, P.cek_kualitas = asli_uji, asli_cek
out5 = b5.getvalue()
assert dilihat.get("n") == 100 and dilihat.get("terjemah"), (dilihat, out5[-600:])     # bab uji dari 100 baris awal yang sudah jadi
d = P.baca_json(P._file_awal(pr3))
assert d["pilih"] == ["gemini:gemini-3.8-flash"] and d["cadang"] == ["gemini:gemini-3.8-flash"], d
assert P.KOLAM.cadangan_cek == set()                 # penyisihan dilepas setelah Terjemahkan (Poles/editor boleh memakai)
P.KOLAM.cadangan_cek = set(d["cadang"])               # selama proses 1: pengecek tidak dipakai menerjemahkan
for _ in range(4):                                                     # sisa proses 1 tidak memakai pengecek
    c, t = P.KOLAM.pilih(set())
    assert c is None or c["model"] != "gemini-3.8-flash", c
    if c:
        P.KOLAM.lepas(c)
        c["next"] = 0
assert P.KOLAM.model_utama() == ("gemini", "gemma-4-31b-it")
c, t = P.KOLAM.pilih(set(), hanya={"gemini:gemini-3.8-flash"})        # pengecek tetap bisa dipanggil untuk cek
assert c and c["model"] == "gemini-3.8-flash"
P.KOLAM.lepas(c)
assert all(e["translation"].startswith("(TL)") for e in P.muat_entries(pr3)["entries"] if e.get("kind") == "dialog")
assert dilihat.get("proses2") and "pengecek dipilih dari 100 baris dialog awal" in out5, out5[-500:]
assert P.pengecek_tersimpan(pr3)[0] == ["gemini:gemini-3.8-flash"]     # proses 2 memakai pengecek yang sama
# pengecek berkuota besar (Gemma 14.400/hari) tetap boleh ikut menerjemahkan
P.KOLAM.cadangan_cek = set()
P.uji_pengecek = lambda pr_, es_, pola_, kandidat, bahasa: {p: (90 if "gemma" in p else 50) for p in kandidat}
try:
    with contextlib.redirect_stdout(io.StringIO()):
        P.sisihkan_pengecek(pr3, P.muat_entries(pr3)["entries"], P.pola_engine(pr3), "Jepang")
finally:
    P.uji_pengecek = asli_uji
assert P.baca_json(P._file_awal(pr3))["pilih"] == ["gemini:gemma-4-31b-it"] and not P.KOLAM.cadangan_cek
P.KOLAM = None
ok("pengecek dipilih dari 100 baris dialog awal game ini yang diterjemahkan lebih dulu; pengecek berkuota kecil "
   "disisihkan dari sisa proses 1 (berkuota besar tetap ikut), proses 2 memakai pengecek yang sama")
# Terjemahan bergeser ke kotak sebelah (Rural Homecoming 2): narasi dipecah per baris disusun ulang AI, isinya
# meluber ke kotak berikutnya lalu satu kalimat kembar di ujung -> dialog acak/diulang/salah tokoh
_asli = ["最近はずっと残業続きで、", "栞との時間を", "ほとんど作れていないことに", "僕は罪悪感を覚えていた。",
         "その時……", "急に僕の携帯が鳴った……", "僕の人生にさらなる混乱と", "変化をもたらした仕事の最中に",
         "かかってきた一本の電話。", "携帯に表示されたその名前は", "僕のよく見知ったもので……",
         "大変だったんだね、叔父さん……", "僕はどうすればいい？　お金を送ろうか？", "はっ、いやいや、そんなことはせんでいいわい。"]
_benar = ["Belakangan aku terus lembur,", "dan hampir tidak punya", "waktu untuk Shiori,", "aku merasa bersalah.",
          "Saat itulah...", "Ponselku tiba-tiba berdering...", "Sebuah telepon yang membawa", "kekacauan dan perubahan",
          "masuk di tengah pekerjaan.", "Nama yang tertera di ponsel", "adalah nama yang sangat kukenal...",
          "Pasti berat ya, Paman...", "Aku harus bagaimana? Mau kukirimi uang?", "Ah, tidak usah repot-repot."]
_geser = ["aku merasa bersalah", "karena hampir tidak punya waktu", "untuk berdua dengan Shiori.", "Saat itulah...",
          "Ponselku tiba-tiba berdering...", "Sebuah panggilan telepon yang masuk", "di tengah kesibukan kerja yang membawa",
          "kekacauan dan perubahan baru dalam hidupku.", "Nama yang tertera di layar ponsel",
          "adalah seseorang yang sangat kukenal...", "Panggilan itu berasal dari pamanku.",
          "Aku harus bagaimana? Mau kukirimi uang?", "Aku harus bagaimana? Mau kukirimi uang?", "Ah, tidak usah repot-repot."]
assert P.deteksi_geser(list(zip(range(len(_asli)), _asli, _benar))) == {}, P.deteksi_geser(list(zip(range(len(_asli)), _asli, _benar)))
g = P.deteksi_geser(list(zip(range(len(_asli)), _asli, _geser)))
assert {5, 7, 8, 9, 11, 12} <= set(g) and 13 not in g, sorted(g)
cs = P.cek_selaras_batch({i: (o, t) for i, (o, t) in enumerate(zip(_asli, _geser))})
assert {8, 9, 11, 12} <= set(cs) and "bergeser" in cs[9], cs
assert not P.cek_selaras_batch({i: (o, t) for i, (o, t) in enumerate(zip(_asli, _benar))})
es = [dict(P.entri("a.json", str(i), o, "dialog"), translation=t) for i, (o, t) in enumerate(zip(_asli, _geser))]
es += [dict(P.entri("b.json", str(i), o, "dialog"), translation=t) for i, (o, t) in enumerate(zip(_asli, _benar))]
bg = P.baris_bergeser(es)
assert bg and all(i < len(_asli) for i in bg), sorted(bg)
assert "geser" in P.ringkas_mutu(es, [], P.KODE_UNITY)[12]
P.SET["cek_geser"] = False
assert not P.baris_bergeser(es)
P.SET["cek_geser"] = True
# percakapan Jepang santai tanpa tanda baca di akhir (わ/の/よ) + terjemahan bertitik: benar, tidak boleh ditandai
_a2 = ["もしもし、栞？", "うん、私よ", "突然僕の携帯が鳴った……", "食事は終わったわ", "そうか…", "今はもうホテルの部屋にいるの",
       "何か困ってることはないか?", "平気よ", "明日は早いから、もう寝るね", "わかった、おやすみ"]
_t2 = ["Halo, Shiori?", "Iya, ini aku.", "Tiba-tiba ponselku berdering……", "Makan malamnya sudah selesai.",
       "Begitu ya...", "Sekarang aku sudah ada di kamar hotel.", "Ada sesuatu yang membuatmu kesulitan?",
       "Aku baik-baik saja kok.", "Besok aku harus bangun pagi, jadi aku tidur dulu ya.", "Baiklah, selamat malam."]
assert P.deteksi_geser(list(zip(range(len(_a2)), _a2, _t2))) == {}, P.deteksi_geser(list(zip(range(len(_a2)), _a2, _t2)))
ok("terjemahan yang bergeser ke kotak sebelah ditandai (batch AI diulang, Cek mutu 'Terjemahan bergeser'); yang benar tidak")
print("LULUS tes_cek_kualitas")
