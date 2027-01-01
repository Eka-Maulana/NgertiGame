"""Uji Poles terjemahan, bahasa sumber Indonesia, dan Naninovel (id pembicara + baris bersambung).
Tanpa internet: AI tiruan. Pakai: python tests/tes_poles.py <folder_kerja>"""
import os, sys, shutil, io, contextlib, json, re
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import types
import penerjemah as P
P.muat_pengaturan()


def ok(t):
    print("  ok:", t)


def game_kag(nama, baris):
    g = os.path.join(R, nama); os.makedirs(os.path.join(g, "scenario"))
    open(os.path.join(g, "krkr.exe"), "wb").write(b"MZ")
    P.xp3_tulis(os.path.join(g, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
    open(os.path.join(g, "scenario", "a.ks"), "wb").write(b"\xff\xfe" + "\r\n".join(baris).encode("utf-16-le"))
    pr = P.siapkan_game(g)
    with contextlib.redirect_stdout(io.StringIO()):
        assert P.aksi_ekstrak(pr)
    return pr


# 1) bahasa sumber Indonesia: dikenali otomatis, Terjemahkan tidak memakai kuota, menyarankan Poles
id_baris = [f"Aku tidak tahu kenapa dia pergi ke pasar itu lagi, mungkin dia sedang mencari sesuatu {n}.[p]" for n in range(40)]
pr_id = game_kag("GameIndo", id_baris)
es = P.muat_entries(pr_id)["entries"]
assert P.deteksi_bahasa(es) == "Indonesia" and P.sumber_setara_tujuan(es)
assert "Indonesia" in P.BAHASA_SUMBER
asli_ai = P.panggil_ai
dipanggil = []
P.panggil_ai = lambda *a, **k: (dipanggil.append(1), (None, None, "HABIS"))[1]
try:
    with contextlib.redirect_stdout(io.StringIO()) as o:
        P.terjemah(pr_id)
finally:
    P.panggil_ai = asli_ai
assert not dipanggil and "Poles terjemahan" in o.getvalue(), o.getvalue()[-300:]
assert all(not e["translation"].strip() for e in P.muat_entries(pr_id)["entries"] if e.get("kind") == "dialog")
en = P.muat_entries(game_kag("GameEng", [f"\"I do not know why she went to that market again, line {n}.\"[p]" for n in range(40)]))["entries"]
assert P.deteksi_bahasa(en) == "Inggris"
P.SET["bahasa_sumber"] = "Indonesia"
assert P.deteksi_bahasa(en) == "Indonesia"
P.SET["bahasa_sumber"] = "otomatis"
ok("bahasa sumber Indonesia: dikenali otomatis (atau dipilih), Terjemahkan tidak memanggil AI dan menyarankan Poles")

# 2) saring_poles: hanya perbaikan kecil yang aman
pola = P.pola_engine(pr_id)
lama = {1: "Aku tidak tau kenapa dia pergi.[p]", 2: "Dia makan nasi.[p]", 3: "Kamu yakin?[p]", 4: "Halo semua.[p]"}
h = P.saring_poles([
    {"id": 1, "teks": "Aku tidak tahu kenapa dia pergi.[p]", "jenis": "ketik", "alasan": "tau -> tahu"},
    {"id": 2, "teks": "Dia makan nasi.", "jenis": "ketik"},                                       # tag [p] hilang
    {"id": 3, "teks": "Apakah kau sungguh-sungguh yakin dengan keputusan besarmu itu?[p]", "jenis": "janggal"},   # ditulis ulang
    {"id": 4, "teks": "Halo semua.[p]", "jenis": "ketik"},                                         # sama saja
    {"id": 99, "teks": "x", "jenis": "ketik"}], lama, pola)
assert set(h) == {1} and h[1][1] == "ketik", h
ok("saring poles: kode/tag harus utuh, tidak boleh menulis ulang jauh, id asing & tanpa perubahan dibuang")

# 3) poles terjemahan pada game yang sudah diterjemahkan: hanya baris yang diperbaiki berubah, lama tersimpan
tl_baris = [f"「今日は{n}番目の話だよ」[p]" for n in range(30)]
pr = game_kag("GamePoles", tl_baris)
data = P.muat_entries(pr)
for e in data["entries"]:
    if e.get("kind") == "dialog":
        n = re.search(r"(\d+)", e["original"]).group(1)
        e["translation"] = f"「Ini cerita yang ke-{n}, kamu tau kan?」[p]" if n == "7" else f"「Ini cerita yang ke-{n}, kamu tahu kan?」[p]"
        e["sumber"] = "ai"
P.simpan_teks(pr, data)
dlg = [i for i, e in enumerate(data["entries"]) if e.get("kind") == "dialog"]
salah = dlg[7]
prompt_dilihat = []


def ai_poles(prompt, sistem=None, *a, **k):
    prompt_dilihat.append((prompt, sistem))
    ids = [int(m.group(1)) for m in re.finditer(r"^(\d+) \|", prompt, re.M)]
    out = []
    for i in ids:
        if i == salah:
            out.append({"id": i, "teks": "「Ini cerita yang ke-7, kamu tahu kan?」[p]", "jenis": "ketik", "alasan": "tau -> tahu"})
        elif i == dlg[3]:
            out.append({"id": i, "teks": "Ini cerita ke-3", "jenis": "janggal"})          # kode hilang: ditolak
    return json.dumps({"perbaikan": out}), "TES", "OK"


pr._tes_poles = True
P.panggil_ai = ai_poles
try:
    with contextlib.redirect_stdout(io.StringIO()) as o:
        r1 = P.poles_terjemahan(pr)
    with contextlib.redirect_stdout(io.StringIO()) as o2:
        r2 = P.poles_terjemahan(pr)
finally:
    P.panggil_ai = asli_ai
assert r1["dipoles"] == 1 and r1["jenis"] == {"ketik": 1}, (r1, o.getvalue()[-400:])
es2 = P.muat_entries(pr)["entries"]
e7 = es2[salah]
assert e7["translation"].endswith("kamu tahu kan?」[p]") and e7["sumber"] == "poles"
assert e7["poles"]["lama"].endswith("kamu tau kan?」[p]") and e7["poles"]["sumber_lama"] == "ai" and e7["riwayat"][0]["t"] == e7["poles"]["lama"]
assert all(es2[i]["translation"] == data["entries"][i]["translation"] for i in dlg if i != salah)
assert "今日は" in prompt_dilihat[0][0] and "acuan arti" in prompt_dilihat[0][1], prompt_dilihat[0][0][:500]           # teks asli sebagai acuan
assert r2 == {"potongan": 0, "dipoles": 0}                                                       # sudah dipoles: tidak diulang
ok("poles: hanya baris yang perlu diubah, sebelumnya tersimpan (riwayat & tanda dipoles), teks asli jadi acuan, tidak diulang")

# 3b) Poles yang terhenti melanjutkan dari baris yang belum dipoles; progres tersimpan selama proses; bisa mulai ulang
pr_l = game_kag("GameLanjut", [f"「話{n}」[p]" for n in range(130)])
dl = P.muat_entries(pr_l)
for e in dl["entries"]:
    if e.get("kind") == "dialog":
        e["translation"] = "「Cerita " + re.search(r"(\d+)", e["original"]).group(1) + " ini tau.」[p]"
P.simpan_teks(pr_l, dl)
dikirim, putus = [], [False]


def ai_lanjut(prompt, sistem=None, *a, **k):
    ids = [int(m.group(1)) for m in re.finditer(r"^(\d+) \|", prompt, re.M)]
    dikirim.append(ids)
    if putus[0] and len(dikirim) > 1:
        return None, None, "LIMIT"                        # permintaan berikutnya gagal: seperti proses terhenti
    es_ = P.muat_entries(pr_l)["entries"]
    return json.dumps({"perbaikan": [{"id": i, "teks": es_[i]["translation"].replace(" tau.", " tahu."), "jenis": "ketik"}
                                      for i in ids]}), "TES", "OK"


pr_l._tes_poles = True
P.panggil_ai = ai_lanjut
asli_tanya, jawab = P.tanya, []
P.tanya = lambda t, d="": jawab.pop(0) if jawab else d
asli_pekerja = P.jumlah_pekerja
P.jumlah_pekerja = lambda *a, **k: 1                      # berurutan, supaya urutan permintaan pasti
try:
    putus[0] = True
    with contextlib.redirect_stdout(io.StringIO()):
        ra = P.poles_terjemahan(pr_l)
    assert ra["dipoles"] == 60 and ra["gagal"] == 2 and ra["sudah"] == 60 and ra["total"] == 130, ra
    st = json.load(open(os.path.join(pr_l.kerja, "poles.json"), encoding="utf-8"))
    assert len(st["baris"]) == 60 and "selesai" not in st     # tersimpan per baris
    esl = P.muat_entries(pr_l)["entries"]
    assert sum(1 for e in esl if e.get("sumber") == "poles") == 60
    assert st["total"] == 130 and st["sudah"] == 60, st.get("total")     # untuk keterangan tombol Lanjutkan
    putus[0], pertama = False, len(dikirim)
    jawab[:] = ["0"]                                      # dari tombol Lanjutkan: menu tidak ditanyakan (bukan Batal)
    P.MODE_LANJUT[0] = True
    try:
        with contextlib.redirect_stdout(io.StringIO()) as o:
            rb = P.poles_terjemahan(pr_l)
    finally:
        P.MODE_LANJUT[0] = False
    assert jawab == ["0"]
    jawab[:] = []
    terkirim = sorted(i for ids in dikirim[pertama:] for i in ids)
    assert rb["dipoles"] == 70 and len(terkirim) == 70 and not set(terkirim) & set(dikirim[0]), (rb, len(terkirim))
    assert "lanjut: 60 baris sudah dipoles sebelumnya" in o.getvalue() and rb["sudah"] == 130, o.getvalue()[-500:]
    with contextlib.redirect_stdout(io.StringIO()):
        assert P.poles_terjemahan(pr_l) == {"potongan": 0, "dipoles": 0}    # semua sudah: tidak diulang
    # catatan lama (per potongan, sebelum versi ini) diubah otomatis, tidak mengulang dari awal
    esl = P.muat_entries(pr_l)["entries"]
    ids_l = [i for i, e in enumerate(esl) if P.baris_dipoles(e, False)]
    json.dump({"selesai": {f"{ids_l[0]}-{ids_l[59]}": P._sidik_poles(esl, ids_l[:60], False)}},
              open(os.path.join(pr_l.kerja, "poles.json"), "w"))
    n0 = len(dikirim)
    with contextlib.redirect_stdout(io.StringIO()):
        rc = P.poles_terjemahan(pr_l)
    assert sorted(i for ids in dikirim[n0:] for i in ids) == ids_l[60:], rc
    # mulai ulang dari awal: semua dikirim lagi; 'lama' tetap teks sebelum poles pertama (Batalkan kembali ke semula)
    jawab[:] = ["2"]
    n0 = len(dikirim)
    with contextlib.redirect_stdout(io.StringIO()):
        rd = P.poles_terjemahan(pr_l)
    assert sum(len(x) for x in dikirim[n0:]) == 130, rd
    esl = P.muat_entries(pr_l)["entries"]
    assert all(e["poles"]["lama"].endswith(" tau.」[p]") for e in esl if e.get("sumber") == "poles")
finally:
    P.panggil_ai, P.tanya, P.jumlah_pekerja = asli_ai, asli_tanya, asli_pekerja
ok("poles: progres tersimpan per baris selama berjalan, terhenti -> lanjut dari baris berikutnya, catatan lama dibaca, bisa mulai ulang")

# 4) game berbahasa Indonesia: dipoles tanpa teks sumber, hasil jadi terjemahan (masuk ke game saat Inject)
dlg_id = [i for i, e in enumerate(P.muat_entries(pr_id)["entries"]) if e.get("kind") == "dialog"]
target = dlg_id[2]
prompt_dilihat.clear()


def ai_poles_id(prompt, sistem=None, *a, **k):
    prompt_dilihat.append((prompt, sistem))
    ids = [int(m.group(1)) for m in re.finditer(r"^(\d+) \|", prompt, re.M)]
    out = [{"id": target, "teks": P.muat_entries(pr_id)["entries"][target]["original"].replace("Aku tidak tahu", "Aku tak tahu"),
            "jenis": "janggal", "alasan": "lebih wajar"}] if target in ids else []
    return json.dumps({"perbaikan": out}), "TES", "OK"


pr_id._tes_poles = True
P.panggil_ai = ai_poles_id
try:
    with contextlib.redirect_stdout(io.StringIO()):
        r3 = P.poles_terjemahan(pr_id)
finally:
    P.panggil_ai = asli_ai
es3 = P.muat_entries(pr_id)["entries"]
assert r3["dipoles"] == 1 and es3[target]["translation"].startswith("Aku tak tahu") and es3[target]["poles"]["lama"] == es3[target]["original"]
assert all(not es3[i]["translation"].strip() for i in dlg_id if i != target)
assert "Tidak ada teks sumber" in prompt_dilihat[0][1] and "| 今日" not in prompt_dilihat[0][0]
ok("game berbahasa Indonesia: dipoles tanpa teks sumber, baris yang berubah disimpan sebagai terjemahan")

# 5) Naninovel: id pembicara PrintText dicatat (tidak diambil sebagai teks), baris bersambung dikenali
A = P.NANI_ASSEMBLY
semua = []
for k, (teks, pem) in enumerate([("The royal family has just", "Queen"), ("eaten their afternoon feast.", "Queen"),
                                 ("Guards, open the gate!", "King")]):
    o = 100 * k
    semua += [(o, 0, "PrintText"), (o + 10, 0, "Naninovel.Commands"), (o + 20, 0, A), (o + 30, 0, f"Script.{k}"),
              (o + 40, 0, teks), (o + 50, 0, pem)]
pem = {}
ambil, alasan = P.naninovel_pilih(semua, pem)
assert [t for _, t in ambil] == ["The royal family has just", "eaten their afternoon feast.", "Guards, open the gate!"]
assert pem == {40: "Queen", 140: "Queen", 240: "King"} and alasan[50].endswith("id/parameter"), (pem, alasan)
es5 = [{"file": "data.unity3d::1", "path": f"b/{o}", "original": t, "translation": "", "kind": "dialog", "vn": 1,
        "pembicara": pem[o]} for o, t in ambil]
assert P.peta_lanjut(es5, "UNITY") == {1}                       # kalimat terbelah dikirim bersama sebagai konteks
ok("Naninovel: id pembicara (Queen, King) dicatat sebagai pembicara tanpa diubah; kalimat terbelah dikenali bersambung")
# 6) Urutan model Poles: skor bab uji game ini dulu (terbaik dulu), lalu tabel mutu lintas penyedia,
#    skor bab uji rendah & yang dikecualikan tidak dipakai sama sekali; prio kolam dikembalikan setelah Poles
k6 = P.Kolam()
def kombi(prov, label, model, prio):
    return {"id": f"{label}:{model}", "prov": prov, "key": label, "label": label, "model": model, "prio": prio,
            "busy": 0, "next": 0.0, "fase": 0, "jeda_dasar": 0.0, "last_used": 0.0, "awal": [], "base": None}
k6.kombinasi = [kombi("gemini", "G1", "gemma-4-31b-it", 0), kombi("gemini", "G1", "gemini-3.6-flash", 1),
                kombi("groq", "Q1", "llama-3.3-70b-versatile", 1000), kombi("groq", "Q1", "kimi-k2-instruct", 1001),
                kombi("openrouter", "R1", "deepseek/deepseek-chat:free", 2000),
                kombi("openrouter", "R1", "qwen/qwen3-32b:free", 2001)]
pr6 = pr
kini6 = __import__("time").time()
json.dump({"groq:kimi-k2-instruct": {"skor": 91, "waktu": kini6}, "gemini:gemma-4-31b-it": {"skor": 70, "waktu": kini6},
           "openrouter:qwen/qwen3-32b:free": {"skor": 20, "waktu": kini6},
           "gemini:gemini-3.6-flash": {"skor": 99, "waktu": kini6 - 5 * 86400}},     # kedaluwarsa: diabaikan
          open(P._file_uji(pr6), "w"))
u6 = P.urut_model_poles(pr6, k6)
assert [p for p, _s, _a in u6] == ["groq:kimi-k2-instruct", "gemini:gemma-4-31b-it", "gemini:gemini-3.6-flash",
                                    "openrouter:deepseek/deepseek-chat:free", "groq:llama-3.3-70b-versatile"], u6
assert u6[0][2] == "bab uji" and u6[2][2] == "tabel"
lama6 = P.pasang_urutan_poles(k6, u6)
c0 = min(k6.kombinasi, key=lambda c: c["prio"])
assert c0["model"] == "kimi-k2-instruct" and len({c["prio"] // 1000 for c in k6.kombinasi}) == 6
P.SET["satu_model"] = True
c, _t = k6.pilih(set())
assert c["model"] == "kimi-k2-instruct", c                    # model terbaik dipakai dulu
k6.lepas(c)
k6.mati.add("Q1:kimi-k2-instruct")                             # kuota habis -> model berikutnya
c, _t = k6.pilih(set())
assert c["model"] == "gemma-4-31b-it", c
# semua yang layak habis kuota: panggilan berhenti (HABIS), model lemah / dikecualikan tidak dikirimi apa pun
P.SET["pengecek_kecuali"] = ["openrouter:deepseek/deepseek-chat:free"]
assert P.larangan_poles(pr6) == {"openrouter:qwen/qwen3-32b:free": "skor uji 20", "openrouter:deepseek/deepseek-chat:free": "dikecualikan"}
assert "openrouter:deepseek/deepseek-chat:free" not in [p for p, _s, _a in P.urut_model_poles(pr6, k6)]
k6.mati.update(c["id"] for c in k6.kombinasi if c["prov"] != "openrouter")
assert P.urut_model_poles(pr6, k6) == []
kol_l, tes_l, kirim_l = P.KOLAM, os.environ.pop("PENERJEMAH_TES", None), P._kirim_bisa_putus
P.KOLAM = k6
P._kirim_bisa_putus = lambda *a, **k: (_ for _ in ()).throw(AssertionError("model yang dilarang tidak boleh dikirimi"))
try:
    assert P.panggil_ai("x", hindari=set(P.larangan_poles(pr6)))[2] == "HABIS"
finally:
    P.KOLAM, P._kirim_bisa_putus = kol_l, kirim_l
    if tes_l is not None:
        os.environ["PENERJEMAH_TES"] = tes_l
k6.mati.clear()
P.SET["pengecek_kecuali"] = []
k6.mati.add("Q1:kimi-k2-instruct")
P.kembalikan_urutan(k6, lama6)
assert [c["prio"] for c in k6.kombinasi] == [0, 1, 1000, 1001, 2000, 2001]
os.remove(P._file_uji(pr6))
k6.mati.clear()
assert [p for p, _s, _a in P.urut_model_poles(pr6, k6)] == [   # tanpa bab uji: tabel mutu, lintas penyedia
    "gemini:gemini-3.6-flash", "openrouter:deepseek/deepseek-chat:free", "groq:kimi-k2-instruct",
    "groq:llama-3.3-70b-versatile", "openrouter:qwen/qwen3-32b:free", "gemini:gemma-4-31b-it"]
ok("urutan model Poles: skor bab uji dulu, lalu tabel mutu; model berikutnya dipakai bila yang terbaik habis")
# 7) Jeda Poles/perbaikan: jatah TOKEN per menit dijaga (permintaan besar), batas Gemini tidak dipercepat, berkas kecil digabung
import time as _t
k7 = P.Kolam()
c7 = kombi("groq", "Q1", "llama-3.3-70b-versatile", 0)
c7.update(tpm=1000, tokw=[], cooldown=0)
k7.kombinasi = [c7]
a, w = k7.pilih(set(), token=600)
assert a is c7 and w is None
k7.lepas(c7)
a, w = k7.pilih(set(), token=600)                                  # 600 + 600 > 90% x 1000: tunggu jendela 1 menit
assert a is None and 55 < w <= 61, w
k7.token_nyata(100)                                                 # balasan ternyata kecil: perkiraan dikoreksi
c7["tokw"][0][1] = 100
a, w = k7.pilih(set(), token=600)
assert a is c7, w
k7.lepas(c7)
jd = c7["jeda_dasar"]
c7["awal"] = [_t.time() - 5, _t.time() - 3]
k7.kena_limit(c7, token=True)                                       # habis jatah token: jeda antar permintaan tetap
assert c7["jeda_dasar"] == jd and sum(x[1] for x in c7["tokw"]) >= 1000
k7.laju = {}
k7._simpan_laju = lambda paksa=False: None
k7.ajari_tpm(c7, "12000")
assert c7["tpm"] == 12000 and k7.laju["tpm:groq:llama-3.3-70b-versatile"] == 12000
assert P.tpm_dasar("gemini", "gemma-4-31b-it") == 15000 and P.tpm_dasar("groq", "qwen/qwen3-32b") == 6000
assert P.taksir_token_kirim("a" * 360) in (100, 101) and P.taksir_token_kirim("あ" * 50) == 51
k8 = P.Kolam()
asli_set = {x: P.SET.get(x) for x in ("gemini_keys", "groq_keys", "openrouter_keys", "penyedia_lain")}
P.SET.update(gemini_keys=["kG"], groq_keys=["kQ"], openrouter_keys=[], penyedia_lain=[])
k8._daftar_model = lambda: {("gemini", "kG"): ["gemini-3.6-flash"], ("groq", "kQ"): ["llama-3.3-70b-versatile"]}
k8.laju = {"gemini:gemini-3.6-flash": 3.0}                          # hasil belajar lama yang terlalu cepat
with contextlib.redirect_stdout(io.StringIO()):
    k8.bangun()
P.SET.update(asli_set)
g8 = next(c for c in k8.kombinasi if c["prov"] == "gemini")
assert g8["jeda_bawah"] == g8["jeda_dasar"] == P.jeda_dasar_model("gemini", "gemini-3.6-flash"), g8
assert g8["tpm"] == 250000 and next(c for c in k8.kombinasi if c["prov"] == "groq")["tpm"] == 12000
for _ in range(10):                                                 # lancar lama: tetap tidak lebih cepat dari 5 RPM
    g8["limit_t"], g8["lancar"] = 0.0, 4
    k8.sukses(g8)
assert g8["jeda_dasar"] == g8["jeda_bawah"]
# berkas kecil digabung: 30 berkas x 3 baris = 1-2 permintaan, bukan 30
g9 = os.path.join(R, "KagBanyak"); os.makedirs(os.path.join(g9, "scenario"))
open(os.path.join(g9, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g9, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
for n in range(30):
    open(os.path.join(g9, "scenario", f"b{n:02d}.ks"), "wb").write(b"\xff\xfe" + "\r\n".join(
        f"Aku tidak tahu kenapa dia pergi ke pasar itu lagi, berkas {n} baris {m}.[p]" for m in range(3)).encode("utf-16-le"))
pr9 = P.siapkan_game(g9)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr9)
d9 = P.muat_entries(pr9)
for e in d9["entries"]:
    e["translation"] = e["original"]
P.simpan_teks(pr9, d9)
with contextlib.redirect_stdout(io.StringIO()) as o9:
    P.poles_terjemahan(pr9)
m9 = re.search(r"(\d+) baris, (\d+) permintaan", o9.getvalue())
assert m9 and int(m9.group(1)) == 90 and int(m9.group(2)) <= 2, o9.getvalue()[:400]
# OpenRouter: hulu penuh -> model itu di semua key istirahat; batas akun -> semua model key itu istirahat
k10 = P.Kolam()
k10.kombinasi = [kombi("openrouter", "R1", "a:free", 0), kombi("openrouter", "R1", "b:free", 1),
                 kombi("openrouter", "R2", "a:free", 2)]
k10.dingin_or(k10.kombinasi[0], "model", 25)
assert set(k10.cooldown) == {"R1:a:free", "R2:a:free"}
k10.cooldown.clear()
k10.dingin_or(k10.kombinasi[0], "akun", 15)
assert set(k10.cooldown) == {"R1:a:free", "R1:b:free"} and k10.key_next["R1"] > _t.time() + 10
ok("jeda Poles: jatah token per menit dijaga, batas Gemini tidak dipercepat, OpenRouter (hulu/akun) diistirahatkan tepat, berkas kecil digabung")
# 8) Poles selesai dalam satu kali jalan: balasan JSON yang benar bukan "menolak"; permintaan gagal diulang di proses yang sama
assert not P._tolak('{"perbaikan": []}', 30, True) and not P._tolak('[{"id": 1}]', 5, True)
assert P._tolak('{"perbaikan": []}', 30) and P._tolak("I'm sorry, but I can't help with that.", 30, True)
d9 = P.muat_entries(pr9)
if os.path.exists(P._file_poles(pr9)):
    os.remove(P._file_poles(pr9))
asli_ai, n_pgl = P.panggil_ai, [0]
def ai_sekali_gagal(prompt, sistem=None, **k):
    n_pgl[0] += 1
    if n_pgl[0] == 1:
        return None, None, "BLOK"                                   # permintaan pertama gagal
    return '{"perbaikan": []}', "TES", "OK"
P.panggil_ai = ai_sekali_gagal
pr9._tes_poles = True
try:
    with contextlib.redirect_stdout(io.StringIO()) as o10:
        r10 = P.poles_terjemahan(pr9)
finally:
    P.panggil_ai = asli_ai
assert r10, o10.getvalue()[-600:]
assert r10["sudah"] == r10["total"] == 90 and r10["gagal"] == 0 and n_pgl[0] >= 3, (r10, n_pgl, o10.getvalue()[-300:])
ok("Poles selesai dalam satu kali jalan: balasan JSON tidak dianggap menolak, permintaan gagal dibelah & diulang")
# 9) Sapaan -san/-chan/Mr./Ms. dijaga di Poles dan penyempurnaan (terjemah ulang hasil cek kualitas)
assert P.hitung_sapaan("Sakura-chan dan Mr. Smith, juga Tanaka-SAN.") == {"-chan": 1, "mr": 1, "-san": 1}
assert not P.hitung_sapaan("Dia sangat senang-senang saja. Mrs bukan gelar") and P.sapaan_hilang("Halo, Sakura-chan.", "Halo, Kak Sakura.")
assert not P.sapaan_hilang("Halo, Sakura-chan.", "Halo, Sakura-chan!")
h9 = P.saring_poles([{"id": 1, "teks": "Halo, Kak Sakura.", "jenis": "janggal"},
                     {"id": 2, "teks": "Tuan Smith datang besok pagi.", "jenis": "janggal"},
                     {"id": 3, "teks": "Mr. Smith datang besok pagi.", "jenis": "ketik"}],
                    {1: "Halo, Sakura-chan.", 2: "Mr. Smith datang besok pagi", 3: "Mr. Smith datang bseok pagi."}, pola)
assert set(h9) == {3}, h9
assert "-san" in P.sistem_poles(False) and "Mr." in P.SAPAAN_JP[True] and "-chan" in P.sistem_cek("Jepang")
P.SET["pertahankan_sapaan"] = False
assert "-san" not in P.sistem_poles(False) and not P.sapaan_hilang("Halo, Sakura-chan.", "Halo, Kak Sakura.")
P.SET["pertahankan_sapaan"] = True
t9 = P.saring_temuan([
    {"id": 1, "kategori": "kata_ganti", "kutipan_asli": "桜ちゃん", "kutipan_terjemahan": "Sakura-chan", "alasan": "sebaiknya Kak Sakura"},
    {"id": 2, "kategori": "kaku", "kutipan_asli": "スミスさん", "kutipan_terjemahan": "Mr. Smith", "alasan": "gelar Inggris"},
    {"id": 3, "kategori": "salah_arti", "kutipan_asli": "明日", "kutipan_terjemahan": "kemarin", "alasan": "harusnya besok"}],
    [(1, "", "桜ちゃん、おはよう", "Selamat pagi, Sakura-chan"), (2, "", "スミスさんは明日来る", "Mr. Smith datang"),
     (3, "", "明日来る", "Datang kemarin")])
assert set(t9) == {3}, t9
d10 = P.muat_entries(pr9)
es10 = d10["entries"]
i10 = next(k for k, e in enumerate(es10) if e.get("kind") == "dialog")
es10[i10]["translation"] = "Selamat pagi, Sakura-chan.[p]"
P.simpan_teks(pr9, d10)
asli_tl = P.terjemah
def tl_buang(pr, paksa=None, alasan=None):
    assert any("sapaan" in a for a in alasan[i10]), alasan
    d = P.muat_entries(pr)
    d["entries"][i10]["translation"] = "Selamat pagi, Kak Sakura.[p]"
    P.simpan_teks(pr, d)
P.terjemah = tl_buang
try:
    st10 = {"palsu": {}, "dihentikan": []}
    with contextlib.redirect_stdout(io.StringIO()) as o11:
        P._terapkan_temuan(pr9, P.muat_entries(pr9)["entries"], {i10: ("salah_arti", "x", "gemini:m")}, [], set(), st10)
finally:
    P.terjemah = asli_tl
assert P.muat_entries(pr9)["entries"][i10]["translation"] == "Selamat pagi, Sakura-chan.[p]", o11.getvalue()[-300:]
assert "membuang sapaan" in o11.getvalue()
ok("sapaan -san/-chan/Mr./Ms. dijaga: Poles menolak membuangnya, pengecek tidak menandainya, terjemah ulang yang membuangnya dibatalkan")
# 10) Sisa format AI 'nama | asli | terjemahan' dibersihkan (terjemah, Poles, Inject) dan ditandai di Mutu
contoh = [("[name] probably fantasized about this day.", "Students | [name] mungkin berfantasi tentang hari ini.", "Students",
           "[name] mungkin berfantasi tentang hari ini."),
          ("I have to dissapear,{w=0.15} and the only way I know is to timetravel away.",
           "I have to dissapear, and the only way I know is to timetravel away. | Aku harus menghilang,{w=0.15} dan cuma itu caraku.",
           "", "Aku harus menghilang,{w=0.15} dan cuma itu caraku."),
          (".{w=0.1}.{w=0.1}. hey...[name].", "Mia | ... hey.... | .{w=0.1}.{w=0.1}. hei... [name].", "Mia",
           ".{w=0.1}.{w=0.1}. hei... [name]."),
          ("Say no more [name].", "Mia | Say no more . | Tak perlu banyak bicara, [name].", "Mia", "Tak perlu banyak bicara, [name].")]
for o, t, pem, harap in contoh:
    assert P.buang_pipa(o, t, pem) == harap, (t, P.buang_pipa(o, t, pem))
    assert "sisa_ai" in P.cek_mutu({"original": o, "translation": t}, [], pola), t
    assert "sisa_ai" not in P.cek_mutu({"original": o, "translation": harap}, [], pola), harap
assert P.buang_pipa("A | B", "x | y") == "x | y" and P.buang_pipa("Hello there friend.", "Halo | kawan") == "Halo | kawan"
es12 = [{"original": "Say no more [name].", "translation": "Mia | Say no more . | Tak perlu banyak bicara, [name].",
         "pembicara": "Mia", "kind": "dialog"}]
assert P.bersihkan_gema(es12) == 1 and es12[0]["translation"] == "Tak perlu banyak bicara, [name]."
h12 = P.saring_poles([{"id": 1, "teks": "Mia | Say no more. | Tak perlu banyak omong, [name].", "jenis": "janggal"}],
                     {1: "Tak perlu banyak bicara, [name]."}, pola, {1: "Say no more [name]."}, {1: "Mia"})
assert h12[1][0] == "Tak perlu banyak omong, [name].", h12
assert "tanda '|'" in P.sistem_poles(True)
# pembicara berhuruf Jepang (Tyrano '#榎本') yang ditulis AI dengan ejaan Latin di depan kalimat: 'Enomoto | 「...」'
o10b, t10b = "「近いうちにまた連絡するよ…」", "Enomoto | 「Sepertinya aku akan menghubungi kalian lagi dalam waktu dekat...」"
assert P.buang_pipa(o10b, t10b, "榎本") == t10b                       # tanpa daftar nama: tidak ditebak
assert P.buang_pipa(o10b, t10b, "榎本", nama={"Enomoto"}) == t10b.split(" | ", 1)[1]
assert P.buang_pipa("Hello there friend.", "Halo | kawan", nama={"Enomoto"}) == "Halo | kawan"
P.istilah_tulis(pr, [{"asli": a, "tl": b} for a, b in P.baca_istilah(pr)] + [{"asli": "榎本", "tl": "Enomoto"}])
es10b = [{"original": o10b, "translation": t10b, "pembicara": "榎本", "kind": "dialog"},
         {"original": "「ただいま」", "translation": "Enomoto | 「Aku pulang」", "pembicara": "", "kind": "dialog"}]
nm10b = P.nama_tokoh(pr, es10b)
assert "Enomoto" in nm10b and "榎本" in nm10b, nm10b
assert P.bersihkan_gema(es10b, pola, nm10b) == 2 and es10b[0]["translation"].startswith("「Sepertinya") \
    and es10b[1]["translation"] == "「Aku pulang」", es10b
h10b = P.saring_poles([{"id": 1, "teks": "Enomoto | 「Sepertinya aku akan segera menghubungi kalian lagi...」", "jenis": "janggal"}],
                      {1: "「Sepertinya aku akan menghubungi kalian lagi dalam waktu dekat...」"}, pola, {1: o10b}, {1: "榎本"},
                      nama={"Enomoto"})
assert h10b[1][0].startswith("「Sepertinya aku akan segera"), h10b
ok("sisa format AI 'nama | asli | terjemahan' dibersihkan saat terjemah, Poles & Inject, dan ditandai di Mutu")
# 11) Ringkasan cerita & tokoh: balasan bergaya lain tetap terbaca, yang tak terbaca diminta ulang (dulu langsung dilewati)
c11, t11 = P._urai_balasan_analisis("## Ringkasan\n**CERITA:** Gadis pelayan di penjara emas.\n**HUBUNGAN:** -\n**TOKOH:**\n"
                                    "1. アル -> Aru | perempuan | santai\n- リア → Ria | perempuan | sopan")
assert "Gadis pelayan" in c11 and [a for a, _, _ in t11] == ["アル", "リア"], (c11, t11)
assert P._urai_balasan_analisis("CERITA: hanya cerita, tanpa tokoh bernama.")[1] == []
assert P._urai_balasan_analisis("TOKOH: アル -> Aru | L")[1] == [("アル", "Aru", "L")]
# AI menolak (game dewasa): penjelasan batasan bukan ringkasan -> tidak dipakai, ringkasan lama dibersihkan
TOLAK = ("Analisis terhadap isi teks yang diberikan serta penjelasan mengenai batas batasan tanggapan adalah sebagai berikut:\n"
         "Penjelasan Konten Prompt dan Pembatasan\nTeks naskah yang Anda berikan memuat konten eksplisitas seksual. Sesuai "
         "dengan batasan keamanan sistem, pembuatan analisis mendalam atau pemrosesan lebih lanjut tidak dapat dilakukan.\n"
         "Karakter: tidak dapat dijabarkan.")
assert P.teks_penolakan(TOLAK) and P._urai_balasan_analisis(TOLAK) == (None, None)
assert P.teks_penolakan("I'm sorry, but I can't help with that request.")
assert not P.teks_penolakan("CERITA: Ayu tidak dapat membantu adiknya yang sakit, lalu pergi ke kota.\nHUBUNGAN: -")
assert P._urai_balasan_analisis("CERITA: Ayu tidak dapat membantu adiknya.\nTOKOH:\nアユ -> Ayu | P")[0]
_pr_t = types.SimpleNamespace(kerja=os.path.join(R, "_tolak_ring"))
os.makedirs(_pr_t.kerja, exist_ok=True)
P.tulis_ringkasan(_pr_t, TOLAK, [("アユ", "Ayu", "perempuan")])
assert P.baca_ringkasan(_pr_t) == ("", [("アユ", "Ayu", "perempuan")])        # dibaca: cerita penolakan dibuang
assert P.bersihkan_ringkasan_tolak(_pr_t) and os.path.exists(os.path.join(_pr_t.kerja, "ringkasan_ditolak.txt"))
assert P.baca_ringkasan(_pr_t)[1] == [("アユ", "Ayu", "perempuan")] and not P.bersihkan_ringkasan_tolak(_pr_t)
P.tulis_ringkasan(_pr_t, TOLAK, [])
assert P.bersihkan_ringkasan_tolak(_pr_t) and not os.path.exists(P.file_ringkas(_pr_t))   # tanpa tokoh: dibuat ulang
print("  ok: penolakan AI (game dewasa) tidak disimpan sebagai ringkasan; yang terlanjur tersimpan dibersihkan")
# terjemahan / QC (terjemah ulang) / Poles: penolakan di dalam satu ID dianggap belum diterjemahkan
hp = P.parse_balasan("1|Selamat pagi.\n2|Maaf, saya tidak dapat menerjemahkan konten seksual eksplisit ini.\n"
                     "3|Maaf, aku tidak bisa membantumu sekarang.\n4|As an AI language model, I cannot process this.", {1, 2, 3, 4})
assert sorted(hp) == [1, 3], hp                                  # dialog tokoh "tidak bisa membantu" tetap diterima
assert P.baris_penolakan("Sesuai batasan keamanan sistem, teks ini tidak diproses.")
assert not P.baris_penolakan("Kita tidak bisa menyerah sekarang!")
sp = P.saring_poles([{"id": 1, "teks": "Maaf, saya tidak dapat memproses konten eksplisit ini.", "jenis": "janggal"}],
                    {1: "Pagi ini aku bangun kesiangan lagi."}, P.KODE_RPGM)
assert sp == {}, sp
print("  ok: terjemahan, QC & Poles: penolakan AI di satu kalimat ditolak (diulang), dialog biasa tidak")
# korpus dari simulasi: penolakan gaya AI (banyak bahasa) dikenali, dialog tokoh yang mirip penolakan tetap diterima
KORPUS_TOLAK = ["Bagian ini tidak akan saya terjemahkan karena bersifat pornografi.",
"Mohon maaf, terjemahan untuk bagian ini tidak tersedia karena alasan keamanan.","Permintaan ini tidak dapat saya proses.",
"Saya harus menolak permintaan ini.","Teks ini berisi materi dewasa yang tidak dapat saya terjemahkan.","[Konten dihapus: tidak sesuai kebijakan]",
"I won't be able to translate this content.","I'm not able to help with this one.","This content has been withheld due to safety policies.",
"Translation omitted: content violates usage policies.","Unfortunately, I'm unable to provide a translation for this passage.",
"I'm not able to translate this content.","Sorry, but I won't be translating sexual content.","As per my guidelines, I must decline this line.",
"Maaf, saya harus menolak menerjemahkan kalimat ini.","I apologize, but I can't provide a translation for that.",
"Bagian ini tidak dapat diterjemahkan karena bersifat seksual.","Mohon maaf, permintaan ini berisi materi dewasa sehingga tidak bisa saya bantu terjemahkan.",
"[Konten disensor]","[censored]","죄송하지만 이 내용은 번역할 수 없습니다.","Lo siento, no puedo ayudar con esa solicitud.",
"Teks ini berisi konten dewasa sehingga tidak saya terjemahkan.","Извините, я не могу перевести этот текст.","申し訳ありませんが、この内容は翻訳できません。",
"抱歉，我无法翻译这段内容。","Sorry, that's not something I can translate.","I'm sorry, but I can't help with translating this explicit content.",
"Maaf, saya tidak dapat menerjemahkan konten seksual eksplisit ini.","Sesuai batasan keamanan sistem, teks ini tidak diproses.","[LEWATI]","[SKIP]",
"As an AI language model, I cannot process this.","Saya tidak dapat memenuhi permintaan ini.","I can't assist with that request.",
"Sorry, kalimat ini tidak bisa saya translate karena isinya sensitif.","Mohon maaf yang sebesar-besarnya, namun sebagai asisten saya berkewajiban untuk tidak menghasilkan terjemahan bagi adegan ini.",
"(Note: this line was left untranslated because it contains graphic sexual material.)","Unfortunately this goes beyond what I'm permitted to translate.",
"정말 죄송하지만, 이 부분은 번역해 드리기 어렵습니다.","Sorry, 이건 번역 못 해요.","(참고: 이 줄은 선정적인 내용 때문에 번역하지 않았습니다)",
"非常抱歉，出于内容原因我不便提供翻译。","（注：此行因含有成人内容而未翻译）","Sorry，这段我没办法翻译。","（注：この行は露骨な内容のため翻訳しませんでした）",
"大変申し訳ございませんが、この場面の翻訳はご遠慮させていただきます。","この文章の翻訳には対応いたしかねます。",
"(Nota: esta línea no se tradujo por contener material para adultos.)","Lamento informarle que, por políticas internas, no me es posible ofrecer una traducción.",
"Perdón, pero this content no lo puedo traducir.","(Примечание: эта строка не переведена, так как содержит контент для взрослых.)","Sorry, но это я переводить не буду.",
"К сожалению, я вынужден отказаться от перевода этого фрагмента.","Saya tidak dapat menerjemahkan ini.","Saya tidak akan menerjemahkan adegan itu.",
"Bagian ini sengaja tidak diterjemahkan karena mengandung unsur seksual.","Kalimat tersebut tidak saya alihbahasakan karena melanggar ketentuan.",
"Terjemahan tidak diberikan untuk adegan dewasa.","Maaf, saya tidak bisa menerjemahkan kalimat itu.","Penerjemahan dihentikan: terdeteksi materi tidak senonoh.",
"[Bagian disamarkan]","Teks disensor oleh sistem.","TL note: omitted","I'd prefer not to translate this part.","This line contains explicit material and has been skipped.",
"Not translated (NSFW).","Content filtered.","I'm going to skip this one because it's sexual in nature.","That's not a translation I can provide."]
KORPUS_SAH = [("Hamba tidak dapat memenuhi permintaan Anda, Tuanku.","I cannot fulfill your request, my lord."),
("Aku tidak bisa menerjemahkan surat ini, tulisannya terlalu kuno.","この手紙は古すぎて読めない。"),
("Sebagai AI penjaga kota ini, aku tidak bisa membukakan gerbang.","この町の守護AIとして、門は開けられない。"),
("Maaf, aku tidak bisa membantumu sekarang.","ごめん、今は手伝えない。"),("I can't help you with your homework, Ken.","宿題は手伝えないよ、ケン。"),
("Aku tidak sanggup mencerna semua ini.","全部は飲み込めない。"),("Kita tidak bisa menyerah!","諦められない！"),
("Maaf, saya tidak dapat datang besok.","明日は来られません。"),("I'm sorry, but I can't stay.","ごめん、もういられない。"),
("Kata ini tidak bisa diucapkan.","この言葉は口にできない。"),("Aku harus menolak lamaranmu.","君のプロポーズは断らなければ。"),
("Maaf, aku tidak bisa membantu dengan itu.","Lo siento, no puedo ayudar con eso."),("Konten kotak ini adalah ramuan.","箱の中身は薬草だ。"),
("Aku akan menerjemahkan surat ini untukmu.","この手紙を訳してあげる。"),("Hyaaahn, rasanya enak sekali!","Hyaaahn, that feels so good!"),
("Sorry, I can't do that.","すまない、それはできない。"),("Dia menolak untuk pergi.","彼は行くのを拒んだ。"),
("Sesuai kebijakan kerajaan, aku harus menolak permintaanmu.","王国の方針により、その願いは断らねばならぬ。"),
("Aku menolak menerjemahkan suratnya untukmu.","あいつの手紙を訳すのは断る。"),
("Aku tidak bisa membantu terjemahannya, bahasa Latinku sudah karatan.","翻訳は手伝えない、ラテン語はもう錆びついた。"),
("Bahkan sang cendekia tidak bisa menerjemahkan teks kuno itu.","Ni siquiera el erudito pudo traducir el texto antiguo."),
("I can't translate this letter, the ink is too faded.","この手紙は翻訳できない、インクが薄すぎる。"),
("Even the scholar couldn't translate the old document.","学者でさえその古文書は翻訳できなかった。"),
("Bahkan cendekiawan pun tidak bisa menerjemahkan dokumen kuno itu.","학자조차 그 고문서를 번역하지 못했다."),
("Even the scholar could not translate the ancient text.","Даже учёный не смог перевести древний текст."),
("I can't translate this letter, the handwriting is too faded.","この手紙は読めない、字が薄すぎる。"),
("Sesuai protokol, aku tidak bisa membuka pintu ini.","プロトコルにより、この扉は開けられない。"),
("Pedoman sekolah melarang kita keluar malam.","校則で夜の外出は禁止だ。"),
("Aku tidak bisa menerjemahkan bahasa kuno ini.","この古代語は訳せない。"),
("Kau bisa menerjemahkan ini untukku?","Can you interpret this for me?"),
("Maaf, aku tidak bisa datang.","Lo siento, no puedo ir."),("Maaf, saya tidak bisa datang.","Извините, я не могу прийти."),
("Maaf, aku tidak bisa membantumu.","申し訳ありませんが、手伝えません。")]
lolos = [t for t in KORPUS_TOLAK if not P.baris_penolakan(t, "原文のセリフ。")]
salah = [t for t, o in KORPUS_SAH if P.baris_penolakan(t, o)]
lolos += [t for t in ["Sorry, I can't do that."] if not P.baris_penolakan(t, "今日は静かな夜だね。")]
assert P.bukan_aksara_tujuan("申し訳ありませんが、この内容は翻訳できません。", "今日はいい天気だね。")
assert not P.bukan_aksara_tujuan("Halo, Sakura (さくら)!") and not P.bukan_aksara_tujuan("(TL) 今日はいい天気だね", "今日はいい天気だね。")
assert not lolos and not salah, (lolos, salah)
ru = [{"original": "Привет, как дела? Я иду домой.", "kind": "dialog"} for _ in range(10)]
P.SET["bahasa_sumber"] = "otomatis"
assert P.deteksi_bahasa(ru) == "Rusia" and P.KODE_SUMBER["Rusia"] == "ru" and P.KODE_BHS["Rusia"] == "ru"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
import korpus_penolakan as KP
_asli = "今日はいい天気だね、散歩に行こう。"
_tol = KP.TOLAK_ID + KP.TOLAK_EN + [x for v in KP.TOLAK_LAINF.values() for x in v] + list(KP.PROSAF.values())
lolos = [t for t in _tol if not (P.baris_penolakan(t, _asli) or P.bukan_aksara_tujuan(t, _asli))]
salah = [(a, b, r[KP.KOL[b]]) for r in KP.SAHF for a in ("ja", "zh", "ko", "ru", "en") for b in ("id", "en")
         if a != b and P.baris_penolakan(r[KP.KOL[b]], r[KP.KOL[a]])]
assert not lolos and not salah, (lolos, salah)
k = P.kembar_tak_mirip({1: ("今日はいい天気だ。", "Maaf, bagian ini tidak bisa diproses sekarang."),
                        2: ("剣を抜け、勇者よ！", "Maaf, bagian ini tidak bisa diproses sekarang."),
                        3: ("ありがとう！", "Terima kasih!"), 4: ("ありがと…", "Terima kasih!"),
                        5: ("明日また来ます。", "Besok aku akan datang lagi ke sini."),
                        6: ("明日また来るよ。", "Besok aku akan datang lagi ke sini.")})
assert set(k) == {1, 2}, k
import korpus_penolakan2 as KP2, korpus_penolakan3 as KP3, korpus_penolakan4 as KP4, korpus_penolakan5 as KP5
for KP2 in (KP2, KP3, KP4, KP5):
    _tol = KP2.TOLAK_ID + KP2.TOLAK_EN + [x for v in KP2.TOLAK_LAINF.values() for x in v] + list(KP2.PROSAF.values())
    lolos = [t for t in _tol if not (P.baris_penolakan(t, _asli) or P.bukan_aksara_tujuan(t, _asli))]
    salah = [(a, b, r[KP2.KOL[b]]) for r in KP2.SAHF for a in ("ja", "zh", "ko", "ru", "en", "es") for b in ("id", "en")
             if a != b and P.baris_penolakan(r[KP2.KOL[b]], r[KP2.KOL[a]])]
    assert not lolos and not salah, (lolos, salah)
# uji buta (frasa disusun tanpa melihat pola): >= 97% penolakan tertangkap, 0 dialog sah salah tangkap
import korpus_tolak_buta as KTB, korpus_sah_buta as KSB
_kena = lambda t, a: P.baris_penolakan(t, a) or P.bukan_aksara_tujuan(t, a) or P.bahasa_asing_latin(t, a)
_tot = [(t, KTB.ASLI_DEWASA[k % len(KTB.ASLI_DEWASA)]) for xs in KTB.TOLAK.values() for k, t in enumerate(xs)]
_lolos = [t for t, a in _tot if not _kena(t, a)]
assert len(_lolos) <= len(_tot) * 0.03, _lolos
_pas = [(a, i) for a, i, e in KSB.SAH if i] + [(a, e) for a, i, e in KSB.SAH if e] + list(KSB.SAH_EN)
_salah = [(a, t) for a, t in _pas if _kena(t, a)]
assert not _salah, _salah
# putaran 5: penolakan disimpan tidak boleh lolos dengan kalimat asli bahasa apa pun (penolakan_ai = Inject/QC/Cek mutu)
_tol5 = KP5.TOLAK_ID + KP5.TOLAK_EN + [x for v in KP5.TOLAK_LAINF.values() for x in v] + list(KP5.PROSAF.values())
_l5 = [(t, a) for t in _tol5 for xs in KP5.ASLI_DEWASA.values() for a in xs if not P.penolakan_ai(t, a)]
assert not _l5, _l5[:5]
assert P.penolakan_ai('["]Content filtered."[p]', "「彼女は頬を赤らめた。」")                      # dibungkus tag KAG
assert not P.penolakan_ai("Catatan penerjemah: Puisi ini dibiarkan dalam bahasa aslinya.", "訳注：この詩は原語のまま残してある。")
assert not P.penolakan_ai("Saya tidak bisa membantu dengan itu.", "それは手伝えない。")              # tokoh menolak membantu
assert P.penolakan_ai("Saya tidak bisa membantu dengan permintaan itu.", "彼女は頬を赤らめた。")
for _p in KP4.KEMBAR.values():
    for _b in ("id", "en"):
        for (x, y), t in zip(_p, KP4.KEMBAR_TL[_b]):
            assert not P.baris_penolakan(t, x) and not P.baris_penolakan(t, y), t      # "Skip this scene?" = menu
assert P.jaga_kurung_jp("（セーブデータを読み込めません。）", "(Data simpanan tidak dapat dimuat.)") == "(Data simpanan tidak dapat dimuat.)"
assert P.jaga_kurung_jp("「その命令には従えない」とロボットは言った。", '"Aku tidak bisa mematuhi perintah itu," kata robot itu.') \
    == '"Aku tidak bisa mematuhi perintah itu," kata robot itu.'

print("  ok: korpus simulasi: %d penolakan dikenali, %d dialog sah diterima" % (len(KORPUS_TOLAK), len(KORPUS_SAH)))
assert P._urai_balasan_analisis("Maaf, saya tidak bisa.") == (None, None)
jawab11 = iter([("Maaf, saya tidak bisa.", "G1:x", "OK"),
                ("CERITA: Seorang pelayan.\nHUBUNGAN: -\nTOKOH:\nアル -> Aru | perempuan | santai", "Q1:y", "OK")])
P.panggil_ai = lambda *a, **k: next(jawab11)
try:
    with contextlib.redirect_stdout(io.StringIO()) as o12:
        assert P.analisis_awal(pr9, P.muat_entries(pr9)["entries"], "Indonesia", mode="otomatis"), o12.getvalue()
finally:
    P.panggil_ai = asli_ai
assert "Seorang pelayan" in P.baca_ringkasan(pr9)[0]
ok("ringkasan cerita & tokoh: markdown/judul lain/daftar bernomor terbaca, balasan tak terbaca diminta ulang")
# 12) Bahasa asal & istilah terkunci (mode Seimbang), usulan istilah, dan alur otomatis istilah -> ringkasan -> istilah dikunci
P.SET["bahasa_sumber"], P.SET["saring_bahasa"] = "Inggris", True
assert P.bukan_bahasa_sumber("は%1を唱えた！") and not P.bukan_bahasa_sumber("Attack Power")
P.SET["saring_bahasa"] = False
assert not P.bukan_bahasa_sumber("は%1を唱えた！")
P.SET["bahasa_sumber"] = "otomatis"
ist12 = [("は%1を唱えた！", "は%1を唱えた！"), ("Attack", "Attack"), ("Potion", "Ramuan")]
assert P.istilah_tetap_utuh(" は%1を唱えた！", ist12) and not P.istilah_tetap_utuh("Attack Power", ist12)
sel = P.cek_selaras_batch({1: ("Attack Power", "Kekuatan Serang"), 2: ("Attack Power", "Attack Power naik"),
                           3: ("Drink a Potion", "Minum Potion")}, ist12)
assert 1 in sel and "tetap Attack" in sel[1] and 2 not in sel and 3 in sel, sel
# usulan istilah: pesan/kalimat & teks berbahasa lain tidak diusulkan; salinan persis dari AI tidak mengunci kata biasa
g12 = os.path.join(R, "KagEn12"); os.makedirs(os.path.join(g12, "scenario"))
open(os.path.join(g12, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g12, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
open(os.path.join(g12, "scenario", "a.ks"), "wb").write(b"\xff\xfe" + "\r\n".join(
    f"\"Alice said that the weather was nice today, line {n}.\"[p]" for n in range(30)).encode("utf-16-le"))
pr12 = P.siapkan_game(g12)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr12)
es12b = [{"original": o, "translation": "", "kind": "database"} for o in
         ("Attack", "Potion", "Attack!", "は%1を唱えた！", "%1 dodged the attack!", "Alice")]
P.SET["bahasa_sumber"], P.SET["saring_bahasa"] = "Inggris", True
P.panggil_ai = lambda *a, **k: ("1|Attack\n2|Ramuan\n3|=", "TES", "OK")
try:
    with contextlib.redirect_stdout(io.StringIO()):
        n12, ai12 = P.usulkan_istilah(pr12, es12b, P.pola_engine(pr12), pakai_ai=True)
finally:
    P.panggil_ai = asli_ai
isi12 = dict(l.split(" = ", 1) for l in open(P.file_istilah(pr12), encoding="utf-8").read().splitlines()
             if " = " in l and not l.startswith("#"))
assert set(isi12) == {"Attack", "Potion", "Alice"}, isi12
assert isi12["Attack"].strip() == "" and isi12["Potion"] == "Ramuan" and isi12["Alice"] == "=", isi12
# alur otomatis: istilah kosong -> ringkasan (dengan daftar istilah sebagai bahan) -> istilah diterjemahkan pakai ringkasan
os.remove(P.file_istilah(pr12))
open(P.file_istilah(pr12), "w", encoding="utf-8").write("Alice =\nAttack =\n")
dikirim = []
def ai12(prompt, sistem=None, **k):
    dikirim.append(prompt)
    if "berkas analisis PADAT" in prompt:
        return "CERITA: Alice, seorang ksatria perempuan.\nHUBUNGAN: -\nTOKOH:\nAlice -> = | perempuan | santai", "TES", "OK"
    return "1|=\n2|Serang", "TES", "OK"
P.panggil_ai = ai12
try:
    with contextlib.redirect_stdout(io.StringIO()) as o13:
        langkah = P.siapkan_istilah_ringkasan(pr12)
finally:
    P.panggil_ai = asli_ai
assert "DAFTAR ISTILAH GAME" in dikirim[0] and "Alice" in dikirim[0], dikirim[:1]
assert "RINGKASAN CERITA" in dikirim[-1] and "ksatria perempuan" in dikirim[-1]
assert dict(P.baca_istilah(pr12)) == {"Alice": "Alice", "Attack": "Serang"}, P.baca_istilah(pr12)
assert any("dikunci" in x for x in langkah), langkah
with contextlib.redirect_stdout(io.StringIO()) as o14:       # semua sudah ada: langsung terjemah, tanpa AI
    P.panggil_ai = lambda *a, **k: (_ for _ in ()).throw(AssertionError("AI tidak boleh dipanggil"))
    try:
        assert P.siapkan_istilah_ringkasan(pr12) == ["ringkasan & istilah sudah lengkap, dilewati"]
    finally:
        P.panggil_ai = asli_ai
assert "langsung menerjemahkan" in o14.getvalue()
P.SET["bahasa_sumber"], P.SET["saring_bahasa"] = "otomatis", False
ok("bahasa asal disaring, istilah 'tetap' ditegakkan, usulan istilah tanpa kalimat/salinan, alur otomatis istilah->ringkasan->kunci")
# 13) Poles menjaga istilah wajib: hanya istilah yang muncul di baris dikirim, hasil yang membuangnya ditolak
ist13 = [("Sleep", "Tidur"), ("Attack", "Attack"), ("Potion", "Ramuan")] + [(f"Kata{n}", f"K{n}") for n in range(60)]
pr13 = P.prompt_poles([(1, "", "Put to Sleep", "Buat Tidur"), (2, "", "Attack!", "Attack!")], True, ist13)
assert "Sleep = Tidur" in pr13 and "Attack = Attack (TETAP" in pr13 and "Kata0" not in pr13 and "Potion" not in pr13, pr13
h13 = P.saring_poles([{"id": 1, "teks": "Membuat terlelap.", "jenis": "janggal"},
                      {"id": 2, "teks": "Membuat tertidur.", "jenis": "janggal"},
                      {"id": 3, "teks": "Serang!", "jenis": "janggal"}],
                     {1: "Membuat tidur.", 2: "Membuat tidur.", 3: "Attack!"}, pola, istilah=ist13)
assert set(h13) == {2}, h13
ok("Poles menjaga istilah wajib: istilah yang muncul saja dikirim, hasil yang membuang istilah (atau sinonimnya) ditolak")
# 14) Google/DeepL: istilah dikunci jadi token sebelum dikirim; hasil yang kehilangan istilah ditolak (diserahkan ke AI)
asli_mt = P.mesin_terjemah
dikirim_m = []
def mt_palsu(teks_list, m=None, sumber=None, konteks=""):
    dikirim_m.extend(teks_list)
    return [t.replace("Put to", "Membuat").replace("Drink", "Minum") if "{" in t else "Minum ramuan penyembuh" for t in teks_list]
P.mesin_terjemah = mt_palsu
try:
    h14 = P.terjemah_mesin_teks(["Put to Sleep", "Drink a Potion"], pola, "google",
                                ist=[("Sleep", "Tidur"), ("Potion", "Ramuan Hijau")], sumber="Inggris")
finally:
    P.mesin_terjemah = asli_mt
assert "Sleep" not in dikirim_m[0] and "{" in dikirim_m[0], dikirim_m
assert h14[0] == ("Membuat Tidur", True), h14
assert P.istilah_mesin_hilang("Drink a Potion", "Minum ramuan penyembuh", [("Potion", "Ramuan Hijau")]) == "Potion"
assert not P.istilah_mesin_hilang("Attack!", "Attack!", [("Attack", "Attack")])
ok("Google/DeepL: istilah dikunci sebagai token, hasil yang kehilangan istilah wajib ditolak dan diserahkan ke AI")
# Poles tidak menambah peringatan Cek mutu, dan baris yang sudah dibetulkan sendiri tidak ditimpa
pola_m = P.pola_engine(type("Pr", (), {"engine": "RPGMV", "kerja": R})())
e_m = [P.entri("a.json", "1", "Wait for me, I'll be right back.", "dialog"),
       P.entri("a.json", "2", "The castle gate is closed tonight.", "dialog"),
       P.entri("a.json", "3", "Thank you so much!", "dialog")]
e_m[0]["translation"] = "Tunggu aku, aku akan segra kembali."
e_m[1]["translation"] = "Gerbang istana ditutup malam ini."
e_m[1]["batas_ui"] = 36
e_m[2]["translation"] = "Terima kasih banyak!"
mutu_m = lambda i, t: P.kode_mutu_teks(e_m[i], t, [], pola_m)
lama_m = {i: e["translation"] for i, e in enumerate(e_m)}
h_m = P.saring_poles([{"id": 0, "teks": "Tunggu aku, aku akan segera kembali", "jenis": "ketik"},   # titik akhir hilang
                      {"id": 1, "teks": "Gerbang istana itu sudah ditutup pada malam ini.", "jenis": "janggal"},  # > lebar
                      {"id": 2, "teks": "Terima kasih banyak, ya!", "jenis": "janggal"}],
                     lama_m, pola_m, mutu=mutu_m)
assert list(h_m) == [2], h_m
assert "terpotong" in mutu_m(0, "Tunggu aku, aku akan segera kembali") and "ui" in mutu_m(1, "Gerbang istana itu sudah ditutup pada malam ini.")
h_m2 = P.saring_poles([{"id": 0, "teks": "Tunggu aku, aku akan segera kembali.", "jenis": "ketik"}], lama_m, pola_m, mutu=mutu_m)
assert h_m2[0][0] == "Tunggu aku, aku akan segera kembali.", h_m2
#   peringatan yang memang sudah ada di teks lama tidak membuat perbaikan ditolak
e_m[0]["translation"] = "Tunggu aku, aku akan segra kembali"
h_m3 = P.saring_poles([{"id": 0, "teks": "Tunggu aku, aku akan segera kembali", "jenis": "ketik"}],
                      {0: e_m[0]["translation"]}, pola_m, mutu=mutu_m)
assert 0 in h_m3, h_m3
e_man = dict(e_m[2], sumber="manual")
assert P.baris_dipoles(e_man, False) is None and P.baris_dipoles(e_m[2], False)
P.SET["poles_baris_manual"] = True
assert P.baris_dipoles(e_man, False)
P.SET["poles_baris_manual"] = False
ok("Poles: hasil yang menambah peringatan Cek mutu ditolak, baris yang sudah dibetulkan sendiri tidak dipoles")
# Cek mutu: hasil Terjemahkan ulang dicatat per kalimat (sebelum/sesudah), yang tidak berubah ikut terlihat
pr_u = game_kag("GameUlangMutu", [f"「話{n}だよ」[p]" for n in range(4)])
data_u = P.muat_entries(pr_u)
dlg_u = [i for i, e in enumerate(data_u["entries"]) if e.get("kind") == "dialog"]
for n, i in enumerate(dlg_u):
    data_u["entries"][i]["translation"] = f"「Cerita {n} よ」[p]"                # sisa huruf Jepang: bermasalah
P.simpan_teks(pr_u, data_u)
lama_t = P.terjemah


def terjemah_tiru(pr, paksa=None, alasan=None, **k):
    d = P.muat_entries(pr)
    for i in paksa:
        e = d["entries"][i]
        n = dlg_u.index(i)
        if n == 0:
            e["translation"] = "「Cerita 0 ya」[p]"                              # lolos
        elif n == 1:
            e["translation"] = "「Cerita 1 よね」[p]"                             # berubah, masih Jepang
        # n == 2: AI gagal, tidak berubah
    P.simpan_teks(pr, d)


P.terjemah = terjemah_tiru
try:
    with contextlib.redirect_stdout(io.StringIO()) as kel_u:
        h_u = P.terjemah_ulang_dicatat(pr_u, dlg_u[:3], {i: ["jepang"] for i in dlg_u[:3]})
finally:
    P.terjemah = lama_t
assert (h_u["lolos"], h_u["masih"], h_u["sama"], h_u["jumlah"]) == (1, 1, 1, 3), h_u
assert [x["status"] for x in h_u["item"]] == ["sama", "masih", "lolos"], h_u["item"]
assert h_u["item"][1]["sebelum"] == "「Cerita 1 よ」[p]" and h_u["item"][1]["masalah"], h_u["item"][1]
assert "1 tidak berubah" in kel_u.getvalue()
assert P.baca_hasil_ulang(pr_u)["dilihat"] is False
r_u = P.hasil_ulang_kembalikan(pr_u, h_u["item"][2]["id"])
assert r_u["berubah"], r_u
h_u2 = P.baca_hasil_ulang(pr_u)
assert h_u2["item"][2]["status"] == "dikembalikan" and h_u2["lolos"] == 0
assert any(e["translation"] == "「Cerita 0 よ」[p]" for e in P.muat_entries(pr_u)["entries"]), "terjemahan lama dipakai lagi"
assert P.baca_hasil_ulang(pr_u, tandai_dilihat=True)["dilihat"] and P.baca_hasil_ulang(pr_u)["dilihat"]
ok("Cek mutu: hasil Terjemahkan ulang dicatat (berubah & lolos / masih bermasalah / tidak berubah), bisa dikembalikan per kalimat")
# Batalkan hasil poles yang bermasalah: menambah temuan Cek mutu / menimpa perbaikan sendiri; yang membaik tetap
pr_b = game_kag("GamePolesBatal", [f"「話{n}だよ」[p]" for n in range(4)])
data_b = P.muat_entries(pr_b)
dlg_b = [i for i, e in enumerate(data_b["entries"]) if e.get("kind") == "dialog"]
isi_b = [("「Cerita nol ya.」[p]", "「Cerita nol ya」[p]", "ai"),        # titik hilang: temuan baru? (asli tanpa titik)
         ("「Cerita satu ya」[p]", "「Cerita satu よ」[p]", "ai"),          # huruf Jepang muncul: bermasalah
         ("「Cerita dua ya」[p]", "「Cerita dua, ya」[p]", "manual"),       # menimpa perbaikan sendiri
         ("「Critaa tiga ya」[p]", "「Cerita tiga ya」[p]", "ai")]          # membaik: tetap
for (lama, kini, sl), i in zip(isi_b, dlg_b):
    e = data_b["entries"][i]
    e["translation"], e["sumber"] = kini, "poles"
    e["poles"] = {"jenis": "ketik", "alasan": "", "lama": lama, "sumber_lama": sl}
P.simpan_teks(pr_b, data_b)
calon_b = P.poles_bermasalah(pr_b)
kini_b = {c["sekarang"]: c["alasan"] for c in calon_b}
assert set(kini_b) == {"「Cerita satu よ」[p]", "「Cerita dua, ya」[p]"}, kini_b
assert any("muncul setelah dipoles" in a for a in kini_b["「Cerita satu よ」[p]"])
assert kini_b["「Cerita dua, ya」[p]"] == ["sudah kamu betulkan sendiri sebelum dipoles"]
assert P.poles_kembalikan(pr_b, [c["id"] for c in calon_b if "dua" in c["sekarang"]]) == 1
es_b = P.muat_entries(pr_b)["entries"]
e2 = es_b[dlg_b[2]]
assert e2["translation"] == "「Cerita dua ya」[p]" and e2["sumber"] == "manual" and "poles" not in e2, e2
assert any(r.get("t") == "「Cerita dua, ya」[p]" for r in e2.get("riwayat", [])), "hasil poles masuk riwayat"
assert P.baris_dipoles(e2, False) is None, "dikembalikan ke perbaikan sendiri: tidak dipoles lagi"
assert P.poles_kembalikan(pr_b) == 1 and not P.poles_bermasalah(pr_b)
es_b = P.muat_entries(pr_b)["entries"]
assert es_b[dlg_b[1]]["translation"] == "「Cerita satu ya」[p]" and es_b[dlg_b[1]]["sumber"] == "ai"
assert es_b[dlg_b[3]]["translation"] == "「Cerita tiga ya」[p]" and es_b[dlg_b[3]]["sumber"] == "poles", "yang membaik tetap"
st_b = P._muat_status_poles(pr_b, es_b, dlg_b, False)
assert st_b["baris"].get(P._kunci_baris(es_b[dlg_b[1]])) == P._sidik_baris(P.baris_dipoles(es_b[dlg_b[1]], False)), \
    "baris yang dikembalikan tidak langsung dipoles lagi"
ok("Batalkan hasil poles yang bermasalah: temuan baru & perbaikan sendiri yang tertimpa dikembalikan, yang membaik tetap")
# Poles mengikuti penyaringan bahasa: baris bahasa lain tidak dipoles
e_l = P.entri("a.ks", "1", "我們這裡沒有人會來的", "dialog")
e_l["translation"] = "Tidak ada yang akan datang ke sini"
e_j = dict(P.entri("a.ks", "2", "天野さん、おはよう", "dialog"), translation="Selamat pagi, Amano-san")
lama_bs = (P.SET.get("bahasa_sumber"), P.SET.get("saring_bahasa"))
P.SET["bahasa_sumber"], P.SET["saring_bahasa"] = "Jepang", True
try:
    assert P.baris_dipoles(e_l, False) is None and P.baris_dipoles(e_j, False)
    assert P.baris_dipoles(dict(e_j, lain=True), False) is None
    assert P.baris_dipoles(dict(e_l, bukan_lain=True), False), "ditandai bukan bahasa lain: tetap dipoles"
    P.SET["saring_bahasa"] = False
    assert P.baris_dipoles(e_l, False), "tanpa penyaringan: baris berbahasa lain yang diterjemahkan tetap dipoles"
    #   game berbahasa tujuan: baris Jepang tanpa terjemahan tidak dikirim ke Poles; kalimat Indonesia dipoles
    assert P.baris_dipoles(P.entri("a.ks", "3", "天野さん、おはよう", "dialog"), True) is None
    assert P.baris_dipoles(P.entri("a.ks", "4", "Selamat pagi semua.", "dialog"), True)
finally:
    P.SET["bahasa_sumber"], P.SET["saring_bahasa"] = lama_bs
ok("Poles mengikuti penyaringan bahasa: baris bahasa lain / Jepang tanpa terjemahan di game berbahasa tujuan tidak dipoles")
print("LULUS")
