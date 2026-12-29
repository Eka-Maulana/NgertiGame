"""Cek kualitas yang berhenti di tengah lalu dilanjutkan: baris yang sudah dicek tidak dibaca ulang, catatan versi lama
dipindahkan, pengecek diambil dari tabel (bukan daftar lama), semua key dicoba, dan layar memberi tahu saat menunggu.
Tanpa internet: AI tiruan. Pakai: python tests/tes_cek_lanjut.py <folder_kerja>"""
import os, sys, re, io, json, shutil, contextlib, time, random, types, threading
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"], os.environ["PENERJEMAH_TES"] = R, "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
P.SET["lanjut_otomatis"] = False
asli_ai, asli_uji = P.panggil_ai, P.uji_pengecek


def ok(t):
    print("  ok:", t)


def game(nama, n=1500):
    g = os.path.join(R, nama); os.makedirs(os.path.join(g, "scenario"))
    open(os.path.join(g, "krkr.exe"), "wb").write(b"MZ")
    P.xp3_tulis(os.path.join(g, "data.xp3"), {"image/bg.png": b"\x89PNG"})
    naskah = []
    for i in range(n):
        if i % 300 == 0:
            naskah.append(f"*bab{i // 300}|第{i // 300}章")
        naskah.append(f'[nm t="アリス"]「今日は{i}番目の話だよ、聞いてくれる？」[p]' if i % 2 else f"静かな朝が{i}回目に来た。[p]")
    open(os.path.join(g, "scenario", "first.ks"), "wb").write(b"\xff\xfe" + "\r\n".join(naskah).encode("utf-16-le"))
    rnd = random.Random(3)
    with contextlib.redirect_stdout(io.StringIO()):
        pr = P.siapkan_game(g)
        assert P.aksi_ekstrak(pr)
    d = P.muat_entries(pr)
    for e in d["entries"]:
        if e.get("kind") == "dialog":
            k = int(re.search(r"(\d+)", e["original"])[1])
            s = " pergi ke pasar" if rnd.random() < .05 else ""          # 5% baris salah, tersebar di semua potongan
            e["translation"] = (f"「Ini cerita ke-{k}{s}, mau dengar, kan?」[p]" if k % 2
                                else f"Pagi yang tenang datang untuk ke-{k} kalinya{s}.[p]")
    P.simpan_teks(pr, d)
    pr._tes_cek = True
    return pr


def kolam(*model):
    kk = [{"id": f"G{k}/{m}", "label": f"G{k}", "prov": m.split(":")[0], "key": f"k{k}{m.split(':')[0]}", "model": m.split(":", 1)[1],
           "prio": j, "busy": 0, "fase": 0, "next": 0, "last_used": 0, "awal": [], "jeda_dasar": 0}
          for j, m in enumerate(model) for k in range(1, 6)]
    return types.SimpleNamespace(kombinasi=kk, mati=set(), key_mati=set(), cadangan_cek=set(), sisa_cek={}, bangun=lambda: None)


def matikan(pid):
    for c in P.KOLAM.kombinasi:
        if f"{c['prov']}:{c['model']}" == pid:
            P.KOLAM.mati.add(c["id"])


kirim, batas = [], [10 ** 9]


def baca(prompt):
    return [(int(m[1]), m[4]) for m in re.finditer(r"^(\d+) \| (.*?) \| (.*?) \| (.*)$", prompt, re.M)]


def jawab(prompt):
    return json.dumps({"temuan": [{"id": i, "kategori": "tambahan", "kutipan_asli": "", "kutipan_terjemahan": "pergi ke pasar",
                                   "alasan": "x"} for i, t in baca(prompt) if "pasar" in t]}), "x", "OK"


def ai(prompt, sistem=None, *a, **kw):
    if not kw.get("hanya"):
        return asli_ai(prompt, sistem, *a, **kw)
    if len(kirim) >= batas[0]:
        matikan(next(iter(kw["hanya"])))
        return None, None, "HABIS"
    kirim.append([i for i, _t in baca(prompt)])
    return jawab(prompt)


def cek(pr, maks=None):
    kirim.clear(); batas[0] = maks if maks is not None else 10 ** 9; P.KOLAM.mati.clear()
    with contextlib.redirect_stdout(io.StringIO()) as b:
        h = P.cek_kualitas(pr)
    return h, b.getvalue(), [i for x in kirim for i in x]


P.panggil_ai = ai
P.uji_pengecek = lambda pr_, e_, p_, k_, b_: {p: 90 for p in k_}
P.KOLAM = kolam("gemini:gemini-2.5-pro")
for pilih in (False, True):
    nama = "selektif" if pilih else "penuh"
    P.SET["cek_pilih"] = pilih
    P.CEK_SAMPEL_MIN = 0.85                            # game uji kecil: sampel besar supaya ceknya cukup panjang
    pr = game("Lanjut_" + nama)
    h, o, s1 = cek(pr, 7 if not pilih else 5)
    assert h["belum"] > 0 and h["ulang"] > 0, (nama, h)
    salin = os.path.join(R, "sesi1_" + nama); shutil.copytree(pr.kerja, salin)
    # 1) dilanjutkan: yang sudah dicek hanya ikut sebagai konteks baris yang diterjemahkan ulang
    h, o, s2 = cek(pr)
    n_ulang = len(set(s1) & set(s2))
    assert h["belum"] == 0 and "melanjutkan:" in o, (nama, h, o[:600])
    assert n_ulang <= 0.35 * len(set(s1)), (nama, n_ulang, len(set(s1)))        # dulu 100% dibaca ulang
    # 2) baris yang diterjemahkan ulang diperiksa sekali lagi, lalu selesai (tidak berputar terus)
    for _ in range(4):
        h, o, s3 = cek(pr)
        if h.get("potongan") == 0:
            break
        assert len(s3) <= 0.35 * len(set(s1) | set(s2)), (nama, len(s3))
    assert h == {"potongan": 0} and "semua bab sudah dicek" in o, (nama, h)
    es = P.muat_entries(pr)["entries"]
    terbaca = set(s1) | set(s2)
    assert not [i for i in terbaca if "pasar" in es[i]["translation"]], nama
    # 3) catatan versi lama (tanpa ingatan per baris): potongan yang isinya tidak berubah tetap dianggap sudah dicek
    shutil.rmtree(pr.kerja); shutil.copytree(salin, pr.kerja)
    d = P.muat_entries(pr)
    f = P._file_cek(pr); st = P.baca_json(f)
    for kp in list(st["selesai"]):                                              # anggap tidak ada yang diulang
        a_, b_ = map(int, re.search(r"#(\d+)-(\d+)$", kp).groups())
        ids = [i for x in P.unit_cek(d["entries"], pilih, [], P.pola_engine(pr)) for i in x[1]]
        if a_ in ids and b_ in ids:
            st["selesai"][kp] = P._sidik_potongan(d["entries"], ids[ids.index(a_):ids.index(b_) + 1])
    P.simpan_json(f, st); os.remove(P._file_baris(pr))
    h, o, s4 = cek(pr)
    m = re.search(r"melanjutkan: (\d+) dari", o)
    assert m and int(m[1]) >= 0.8 * len(set(s1)), (nama, m and m[0], len(set(s1)))
    # potongan lama yang ada barisnya berubah dibaca paling akhir, sesudah bagian yang belum pernah dicek
    shutil.rmtree(pr.kerja); shutil.copytree(salin, pr.kerja); os.remove(P._file_baris(pr))
    h, o, s5 = cek(pr, 3)
    assert len(set(s5) & set(s1)) <= 0.1 * len(set(s5)), (nama, len(set(s5) & set(s1)), len(set(s5)))
    ok(f"lanjut ({nama}): {len(set(s1))} baris sudah dicek, saat dilanjutkan hanya {n_ulang} dibaca lagi; catatan lama dipakai")

# 4) dilanjutkan dengan daftar pengecek lama yang cuma 1 model: pengecek diambil dari tabel, tidak ada uji ulang
P.SET["cek_pilih"] = False
pr = game("Tabel", 900)
P.KOLAM = kolam("gemini:gemini-3.8-flash", "gemini:gemini-3.6-flash", "groq:openai/gpt-oss-120b")
P.simpan_json(P._file_awal(pr), {"pilih": ["gemini:gemini-3.6-flash"], "skor": {"gemini:gemini-3.6-flash": 89}})
kini = time.time()
P.simpan_json(P._file_uji(pr), {p: {"skor": v, "waktu": kini} for p, v in (
    ("gemini:gemini-3.8-flash", 95), ("gemini:gemini-3.6-flash", 89), ("groq:openai/gpt-oss-120b", 88))})
diuji, dipakai, ket = [], [], []


def uji_(pr_, e_, p_, k_, b_):
    baru = [p for p in k_ if p not in P.uji_tersimpan(pr_)]
    diuji.extend(baru)
    return asli_uji(pr_, e_, p_, [p for p in k_ if p not in baru], b_)


def ai_sibuk(prompt, sistem=None, *a, **kw):
    if not kw.get("hanya"):
        return asli_ai(prompt, sistem, *a, **kw)
    pid = next(iter(kw["hanya"])); dipakai.append(pid)
    return (None, None, "HABIS") if pid == "gemini:gemini-3.6-flash" else jawab(prompt)


P.uji_pengecek, P.panggil_ai = uji_, ai_sibuk
h, o, _s = cek(pr)
assert h["belum"] == 0 and not diuji and "menunggu ±" not in o, (h, diuji, o[-900:])
assert "gemini:gemini-3.8-flash" in dipakai and "UTAMA (dipakai)" in o, (dipakai, o[:900])
ok("lanjut: pengecek dari tabel (skor tersimpan), bukan daftar lama 1 model; tidak menunggu dan tidak menguji ulang")

# 5) semua dibatasi: layar memberi tahu sedang dijeda + hitung mundur, dan lama menunggu jawaban; bar tidak mulai dari 0
pr = game("Layar", 300)
P.KOLAM = kolam("gemini:gemini-3.6-flash")
P.uji_pengecek = lambda pr_, e_, p_, k_, b_: {p: 90 for p in k_}
P.SET["cek_rehat_detik"] = 5
gagal = [1]


def ai_batas(prompt, sistem=None, *a, **kw):
    if kw.get("hanya") and gagal[0]:
        gagal[0] -= 1
        return None, None, "HABIS"
    return jawab(prompt) if kw.get("hanya") else asli_ai(prompt, sistem, *a, **kw)


P.panggil_ai = ai_batas
gambar = P.Progres.gambar
P.Progres.gambar = lambda self, paksa=False: (ket.append(self.ket), gambar(self, paksa))[1]
h, o, _s = cek(pr)
P.Progres.gambar = gambar
P.SET.pop("cek_rehat_detik")
mundur = [int(m[1]) for m in (re.search(r"Dijeda: gemini-3\.6-flash dibatasi per menit, lanjut sendiri ±(\d+) dtk", k) for k in ket) if m]
assert h["belum"] == 0 and len(mundur) >= 2 and mundur[-1] < mundur[0], (h, ket)
b = P.Progres("x", 10, 1000); b.st = b.dasar = 900; b.mulai_t -= 10
assert b.persen == 90 and b.eta() is None
b.st = 950
assert 9 < b.eta() < 11, b.eta()                                                 # sisa waktu dari laju sesi ini saja
ok("layar: 'Dijeda … lanjut sendiri ±N dtk' menghitung mundur; bar melanjutkan dari yang sudah dicek")

# 5b) tombol Uji di tabel peringkat: satu model per panggilan, langsung tersimpan, bisa dihentikan, tidak bentrok proses
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "android", "app", "src", "main", "python"))
import app_api as A
A.P = P
pr = game("TombolUji", 300)
folder = pr.folder
P.SET["penyedia_utama"] = "gemini"
P.KOLAM = kolam("gemini:gemini-3.8-flash", "gemini:gemini-3.6-flash", "gemini:gemini-3.5-flash-lite", "groq:openai/gpt-oss-120b")
P.simpan_json(P._file_uji(pr), {"gemini:gemini-3.8-flash": {"skor": 95, "waktu": time.time()}})
n_ai = []


def ai_uji(prompt, sistem=None, *a, **kw):
    pid = next(iter(kw["hanya"])); n_ai.append(pid)
    assert kw.get("maks_detik")
    if pid.startswith("groq"):
        return None, None, "HABIS"
    if pid.endswith("3.6-flash"):
        P.BERHENTI.wait(5)
        raise KeyboardInterrupt
    return json.dumps({"temuan": [{"id": i, "kategori": tanam[i], "kutipan_asli": a_[:4], "kutipan_terjemahan": t_[:6], "alasan": "x"}
                                  for i, _p, a_, t_ in bab if i in tanam and i != min(tanam)]}), pid, "OK"


bab, tanam = P.buat_bab_uji(P.muat_entries(pr)["entries"], P.pola_engine(pr))
P.panggil_ai = ai_uji
t5 = {b["pid"]: b["peran"] for b in A.peringkat_pengecek(folder, True)["model"]}
assert t5["gemini:gemini-3.8-flash"] == "dipakai" and t5["gemini:gemini-3.5-flash-lite"] == "belum diuji", t5


def uji_latar(*pid, henti=None):
    """Lewat jalur proses yang sama dengan aplikasi: mulai -> thread sendiri -> selesai (tidak bergantung layar)."""
    P.BERHENTI, kol = threading.Event(), P.KOLAM
    asli_kolam, P.ambil_kolam = P.ambil_kolam, lambda: setattr(P, "KOLAM", kol) or kol
    try:
        A.mulai("uji_pengecek", [folder, list(pid)], "Uji AI pengecek")
        if henti:
            time.sleep(henti); A.batal()
        t = time.time()
        while not A.K.selesai and time.time() - t < 15:
            time.sleep(.05)
        A.K.diambil.set()
        assert A.K.selesai, "proses tidak selesai"
        return A.K.hasil, A.K.galat, "".join(map(str, A.K.keluaran))
    finally:
        P.ambil_kolam, P.KOLAM = asli_kolam, kol


h5, g5, o5 = uji_latar("gemini:gemini-3.5-flash-lite", "groq:openai/gpt-oss-120b")
assert not g5 and h5 == {"folder": folder, "peringkat": True}, (h5, g5, o5[-600:])
skor5 = P.uji_tersimpan(pr)["gemini:gemini-3.5-flash-lite"]
assert 85 <= skor5 <= 95 and n_ai == ["gemini:gemini-3.5-flash-lite", "groq:openai/gpt-oss-120b"], (skor5, n_ai)
assert f"gemini-3.5-flash-lite: skor {skor5}" in o5 and "gpt-oss-120b: tidak bisa diuji" in o5 and "2 model dicoba, 1 dapat skor, 1 tidak" in o5, o5
t5 = {b["pid"]: b["peran"] for b in A.peringkat_pengecek(folder, True)["model"]}
assert t5["gemini:gemini-3.5-flash-lite"] == "cadangan" and t5["groq:openai/gpt-oss-120b"] == "tidak tersedia", t5
# dihentikan di tengah: skor yang sudah ada tetap tersimpan, tidak dicatat gagal, dan bisa dilanjutkan (yang berskor dilewati)
P.simpan_json(P._file_uji(pr), {k: v for k, v in P.baca_json(P._file_uji(pr)).items() if "lite" not in k})
n_ai.clear(); t0 = time.time()
h5, g5, o5 = uji_latar("gemini:gemini-3.5-flash-lite", "gemini:gemini-3.6-flash", "groq:openai/gpt-oss-120b", henti=1.0)
assert g5 == "dibatalkan" and time.time() - t0 < 6 and n_ai == ["gemini:gemini-3.5-flash-lite", "gemini:gemini-3.6-flash"], (g5, n_ai)
assert set(P.uji_tersimpan(pr)) == {"gemini:gemini-3.8-flash", "gemini:gemini-3.5-flash-lite"} and "gemini:gemini-3.6-flash" not in P.uji_baru_gagal(pr)
th = A._baca_terhenti().get(folder, {}).get("uji_pengecek")
assert th and th["status"] != "berjalan" and th["mode"] == "lanjut", th
n_ai.clear()
uji_latar("gemini:gemini-3.5-flash-lite", "groq:openai/gpt-oss-120b")
assert n_ai == ["groq:openai/gpt-oss-120b"], n_ai
P.BERHENTI = threading.Event()
# model yang diuji lewat tombol ikut dipakai cek kualitas tanpa diuji lagi
n0 = len(n_ai)
P.uji_pengecek = asli_uji
with contextlib.redirect_stdout(io.StringIO()):
    pl, sk, _ps = P.pilih_pengecek(pr, P.muat_entries(pr)["entries"], P.pola_engine(pr), 10, "Jepang")
assert "gemini:gemini-3.5-flash-lite" in sk and "gemini:gemini-3.5-flash-lite" not in n_ai[n0:], (sk, n_ai[n0:])
ok("tombol Uji: berjalan sebagai proses latar, 1 permintaan per model, langsung tersimpan, bisa dihentikan & dilanjutkan")
# pengguna hanya menguji dua model Lite (skor 75): model teratas AI utama yang belum diuji tetap diuji saat QC dimulai,
# bukan langsung memakai Lite sebagai utama
P.KOLAM = kolam("gemini:gemini-3.8-flash", "gemini:gemini-3.5-flash-lite", "gemini:gemini-3.1-flash-lite")
diuji_ = []
P.uji_pengecek = lambda pr_, e_, p_, k_, b_: (diuji_.extend(k_), {p: 75 if "lite" in p else 93 for p in k_})[1]
for bagus, harus in ((75, True), (97, False)):
    P.simpan_json(P._file_uji(pr), {f"gemini:gemini-{v}-flash-lite": {"skor": bagus, "waktu": time.time()} for v in ("3.5", "3.1")})
    diuji_.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        pl, sk, _ps = P.pilih_pengecek(pr, P.muat_entries(pr)["entries"], P.pola_engine(pr), 10, "Jepang")
    assert ("gemini:gemini-3.8-flash" in diuji_) == harus and (not harus or pl[0] == "gemini:gemini-3.8-flash"), (bagus, diuji_, pl)
P.uji_pengecek = asli_uji
ok("model teratas AI utama yang belum diuji ikut diuji di awal bila semua yang berskor lebih rendah dari perkiraannya")

# 5c) cek selektif: sampel 20% benar-benar 20% (dulu 80-99% game ikut terbaca), letaknya tetap, yang sudah dicek dihitung
P.CEK_SAMPEL_MIN = 0.2


def naskah(n, tiap):
    return [{"id": i, "file": f"s{i // 250}", "kind": "dialog", "original": f"She walked to room number {i} and waited there.",
             "translation": f"Dia berjalan ke kamar nomor {i} lalu menunggu di sana.", **({"cek_selaras": True} if tiap and i % tiap == 0 else {})}
            for i in range(n)]


def terpilih(es, **kw):
    return {i for x in P.unit_cek(es, True, **kw) for i in x[1]}


for tiap, atas in ((0, 0.21), (50, 0.23), (20, 0.27)):
    e_ = naskah(5000, tiap); t_ = terpilih(e_)
    assert 0.19 <= len(t_) / 5000 <= atas, (tiap, len(t_))
    assert not tiap or all(j in t_ for i in range(0, 5000, tiap) for j in range(max(0, i - 2), min(5000, i + 3)) if i // 250 == j // 250)
    blok = sorted(t_); assert max(sum(1 for i in blok if a <= i < a + 1000) for a in range(0, 5000, 1000)) < 400, "tidak merata"
e_ = naskah(5000, 50); t1 = terpilih(e_)
for i in list(t1)[:60]:                                 # 60 baris diterjemahkan ulang: pilihan tidak bergeser
    e_[i]["translation"] += " Benar."; e_[i].pop("cek_selaras", None)
assert len(terpilih(e_) - t1) <= 60, len(terpilih(e_) - t1)
ingat = {P._sidik_cek(e_[i]) for i in range(2000)}      # 40% game sudah pernah dibaca: hanya baris curiga yang tersisa
r_ = {}; t2 = terpilih(e_, ingat=ingat, rinci=r_)
belum_ = [i for i in t2 if P._sidik_cek(e_[i]) not in ingat]
assert r_["sampel"] == 0 and len(belum_) <= 3000 // 50 * 5 + 5, (r_, len(belum_))
ok("cek selektif: sampel 20% = 20% game (cuplikan utuh, merata, letaknya tetap); yang sudah dicek ikut dihitung")

# 6) pengecek dengan 5 key: semua key dicoba sebelum model dianggap sibuk (dulu berhenti setelah 3 kegagalan)
P.panggil_ai = asli_ai
os.environ.pop("PENERJEMAH_TES")
lama = P.ambil_kolam, P._kirim_bisa_putus, P.JEDA
coba = []


class Kol(types.SimpleNamespace):
    def pilih(self, hindari, hanya, token=0):
        c = self.kombinasi[len(coba) % 5]
        return c, None
    lepas = dingin = sukses = gagal_prov = token_nyata = lambda self, *a, **k: None
    def kena_limit(self, c, token=False):
        return 1


try:
    kol = Kol(kombinasi=kolam("gemini:gemini-3.6-flash").kombinasi, mati=set(), key_mati=set())
    P.ambil_kolam = lambda: kol
    P.JEDA = types.SimpleNamespace(tunggu=lambda: None)

    def kirim_(c, *a, **k):
        coba.append(c["key"])
        return ("jawaban", "OK") if len(coba) == 5 else ("", "HTTP 429 rate limit per minute")
    P._kirim_bisa_putus = kirim_
    with contextlib.redirect_stdout(io.StringIO()):
        t, _l, s = P.panggil_ai("x", hanya={"gemini:gemini-3.6-flash"}, skema={"type": "object"})
    assert len(set(coba)) == 5 and s in ("OK", "HABIS"), (coba, s)
    assert s == "OK", (coba, s, t)
finally:
    P.ambil_kolam, P._kirim_bisa_putus, P.JEDA = lama
    os.environ["PENERJEMAH_TES"] = "1"
ok("pengecek: semua key dicoba sebelum model dianggap sibuk")
# 7) server sibuk / tidak menjawab = masalah model, bukan key: berhenti setelah 2 kali (1 kali bila model itu baru gagal),
#    tidak diulang di semua key. Permintaan gagal seperti itu tetap memotong kuota harian Gemini.
KIRIM, P.panggil_ai = [], asli_ai
tes_lama, kirim_lama = os.environ.pop("PENERJEMAH_TES", None), P._kirim
catat_lama, http_lama = P._catat_harian, P._http


class KolamUji(P.Kolam):
    def dingin(self, c, d):
        super().dingin(c, 0)

    def kena_limit(self, c, token=False):
        return 1


def kolam5():
    k = KolamUji()
    for n in range(1, 6):
        k.kombinasi.append({"id": f"G{n}:gemini-3.8-flash", "prov": "gemini", "key": f"kk{n}", "label": f"G{n}", "model": "gemini-3.8-flash",
                            "base": None, "cadangan": [], "prio": 0, "jeda_dasar": 0.0, "jeda_bawah": 0.0, "awal": [], "limit_t": 0.0,
                            "fase": 0, "lancar": 0, "next": 0.0, "last_used": 0.0, "busy": 0})
    return k


try:
    P._catat_harian = lambda *a, **k: None
    for st_, kw, n, sebab in (("HTTP_503:overloaded", {}, 2, "servernya sibuk"), ("HTTP_503:overloaded", {"maks_server": 1}, 1, "servernya sibuk"),
                              ("ERR:ReadTimeout", {"maks_server": 1}, 1, "tidak menjawab"), ("KOSONG", {}, 2, "balasannya kosong"),
                              ("HTTP_429:rate limit per minute", {"maks_server": 1}, 5, "dibatasi per menit")):
        P.KOLAM, inf = kolam5(), {}
        KIRIM.clear()
        P._kirim = lambda c, *a, **k: (KIRIM.append(c["key"]), (None, st_))[1]
        with contextlib.redirect_stdout(io.StringIO()):
            h7 = P.panggil_ai("x", hanya={"gemini:gemini-3.8-flash"}, skema=P.SKEMA_CEK, info=inf, **kw)
        assert h7[2] == "HABIS" and len(KIRIM) == n and inf["sebab"] == sebab, (st_, kw, len(KIRIM), inf)
        assert len(set(KIRIM)) == n, KIRIM                        # tiap percobaan memakai key lain
    # terjemahan & Poles (tanpa 'hanya'): model yang sibuk beruntun istirahat di SEMUA key, lalu model lain dipakai; sesudah
    # istirahat dicoba satu permintaan dulu; berhasil = pulih
    k7 = P.Kolam(); k7.kombinasi = kolam5().kombinasi
    k7.kombinasi.append(dict(k7.kombinasi[0], id="G1:lite", model="gemini-3.5-flash-lite", prio=5))
    P.KOLAM = k7
    KIRIM.clear()
    P._kirim = lambda c, *a, **k: (KIRIM.append(c["model"]), ("1|a", "OK") if "lite" in c["model"] else (None, "HTTP_503:x"))[1]
    P.SET["tunggu_model"] = 0; t7 = time.time()
    h7 = P.panggil_ai("x")
    assert h7[2] == "OK" and KIRIM == ["gemini-3.8-flash"] * 2 + ["gemini-3.5-flash-lite"], KIRIM          # dulu 5x + 1
    assert len([1 for c in k7.kombinasi if k7.cooldown.get(c["id"], 0) > t7 + 15]) == 5
    k7.cooldown.clear(); k7.model_istirahat.clear()
    for c in k7.kombinasi:
        c["next"] = 0
    k7.key_next.clear()
    c1 = k7.pilih(set())[0]; c2 = k7.pilih(set())[0]
    assert c1["model"] == "gemini-3.8-flash" and (c2 is None or "lite" in c2["model"]), (c1, c2)          # satu percobaan saja
    k7.sukses(c1); k7.lepas(c1)
    assert not k7.model_sibuk and k7.pilih(set())[0]["model"] == "gemini-3.8-flash"
    # beberapa permintaan bersamaan yang gagal dalam satu gelombang dihitung sekali
    k7.server_gagal(c1, 1); [k7.server_gagal(c1, 1) for _ in range(6)]
    assert k7.model_sibuk[("gemini", "gemini-3.8-flash")] == 2, k7.model_sibuk
    P.SET.pop("tunggu_model", None)
    # sisa jatah harian: gagal karena server sibuk / tidak menjawab dihitung, ditolak karena limit atau tidak tersambung tidak
    hit = []
    P._catat_harian = lambda c, **k: hit.append(k.get("req_model"))
    c7 = kolam5().kombinasi[0]
    for galat, harus in ((503, True), (429, False), ("ReadTimeout", True), ("ConnectTimeout", False)):
        def post(*a, **k):
            assert k["timeout"][1] == P.BACA_LAMA                 # cek 100 baris ditunggu lebih lama daripada diulang dari nol
            if isinstance(galat, str):
                raise type(galat, (Exception,), {})()
            return types.SimpleNamespace(status_code=galat, text="x", headers={})
        P._http = types.SimpleNamespace(post=post)
        P._kirim_gemini(c7, "x", None, 0, P.SKEMA_CEK)
        assert bool(hit[-1]) == harus, (galat, hit[-1])
finally:
    P._kirim, P._catat_harian = kirim_lama, catat_lama
    P._http = http_lama
    if tes_lama is not None:
        os.environ["PENERJEMAH_TES"] = tes_lama
ok("server sibuk: 1-2 percobaan, bukan di semua key; permintaan gagal ikut mengurangi sisa jatah harian")
print("LULUS tes_cek_lanjut")
