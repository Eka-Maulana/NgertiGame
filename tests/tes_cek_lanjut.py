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
print("LULUS tes_cek_lanjut")
