"""Uji jalur AI dengan penyedia tiruan (tanpa internet, tanpa kuota): kuota harian habis, HTTP 429 (limit per menit,
retry-after, backoff, permintaan kebesaran), key ditolak, galat jaringan, dan balasan AI yang rusak
(bukan JSON, kosong, terpotong, menolak, JSON setengah jadi). Terakhir alur Terjemahkan utuh: kuota habis di tengah
jalan -> berhenti rapi, progres batch yang lolos tersimpan, jadwal lanjut otomatis dicatat.
Pakai: python tests/tes_ai.py <folder_sampel>"""
import os, sys, io, re, json, time, contextlib, threading
R = os.path.abspath(sys.argv[1])
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
os.makedirs(R, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
P.SET.update({"jeda_min": 0, "fase_jeda": [0, 0, 0, 0, 0, 0], "tunggu_utama": 0, "maks_tunggu": 3,
              "analisis_awal": "mati", "mode_mesin": "ai", "pekerja": 1})
lulus = []


def ok(nama):
    lulus.append(nama)
    print("  ok:", nama)


# ---------- penyedia tiruan: tiap permintaan dijawab oleh fungsi 'jawab' yang dipasang per uji ----------
class Jawab:
    def __init__(self, kode, isi, hd=None):
        self.status_code, self._isi, self.headers = kode, isi, hd or {}
        self.text = isi if isinstance(isi, str) else json.dumps(isi)

    def json(self):
        if isinstance(self._isi, str):
            raise ValueError("bukan json")
        return self._isi


kiriman = []


class HttpPalsu:
    jawab = None

    def post(self, url, json=None, headers=None, timeout=None):
        key = (headers or {}).get("x-goog-api-key") or (headers or {}).get("Authorization", "").replace("Bearer ", "")
        model = url.split("/models/")[1].split(":")[0] if "/models/" in url else (json or {}).get("model", "")
        kiriman.append((key, model))
        return HttpPalsu.jawab(key, model, json)


def gemini_ok(teks):
    return Jawab(200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": teks}]}}]})


def oai_ok(teks, fr="stop"):
    return Jawab(200, {"choices": [{"finish_reason": fr, "message": {"content": teks}}], "usage": {"total_tokens": 10}})


def kolam(*kombinasi):
    """Kolam berisi kombinasi (label, prov, key, model) tanpa menghubungi server daftar model."""
    k = P.Kolam()
    for n, (label, prov, key, model) in enumerate(kombinasi):
        k.kombinasi.append({"id": f"{label}:{model}", "prov": prov, "key": key, "label": label, "model": model,
                            "base": None if prov == "gemini" else (P.BASE_OPENROUTER if prov == "openrouter" else P.BASE_GROQ),
                            "cadangan": [], "prio": (0 if prov == "gemini" else 1000) + (n if prov != "gemini" else 0),
                            "jeda_dasar": 0.0, "jeda_bawah": 0.0, "awal": [], "limit_t": 0.0, "fase": 0, "lancar": 0,
                            "next": 0.0, "last_used": 0.0, "busy": 0})
    P.KOLAM = k
    kiriman.clear()
    return k


def panggil(prompt="1|こんにちは", **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        hasil = P.panggil_ai(prompt, "sistem", **kw)
    return hasil, buf.getvalue()


http_lama, P._http = P._http, HttpPalsu()
tes_lama = os.environ.pop("PENERJEMAH_TES")          # jalur AI sungguhan (bukan balasan uji bawaan)
try:
    # ---------- kuota harian habis: kombinasi itu dimatikan, pindah ke key lain ----------
    k = kolam(("G1", "gemini", "kg1", "gemini-2.5-flash"), ("G2", "gemini", "kg2", "gemini-2.5-flash"))
    HttpPalsu.jawab = lambda key, model, js: (
        Jawab(429, {"error": {"code": 429, "message": "Quota exceeded for metric: generate_content_free_tier_requests, "
                                                       "limit: 250, quota_id: GenerateRequestsPerDayPerProjectPerModel-FreeTier"}})
        if key == "kg1" else gemini_ok("1|Halo"))
    (teks, label, st), log = panggil()
    assert (teks, label, st) == ("1|Halo", "G2:gemini-2.5-flash", "OK"), (teks, label, st)
    assert "G1:gemini-2.5-flash" in k.mati and "G2:gemini-2.5-flash" not in k.mati and "[Kuota habis] G1" in log
    harian = P.baca_pakai_harian()["key"][P.sidik_key("kg1")]
    assert harian.get("habis") and harian.get("habis_model") == ["gemini-2.5-flash"], harian
    # kuota semua kombinasi habis: berhenti dengan status HABIS (tidak berputar 40 kali / menunggu lama)
    k = kolam(("G1", "gemini", "kg1", "gemini-2.5-flash"), ("Q1", "groq", "kq1", "llama-3.3-70b-versatile"))
    HttpPalsu.jawab = lambda key, model, js: (
        Jawab(429, {"error": {"message": "limit: 0, per day"}}) if key == "kg1"
        else Jawab(429, {"error": {"message": "Rate limit reached for model on tokens per day (TPD): Limit 100000, Used 99990"}}))
    t0 = time.time()
    (teks, label, st), _ = panggil()
    assert (teks, label, st) == (None, None, "HABIS") and len(kiriman) == 2 and time.time() - t0 < 2, (st, kiriman)
    assert k.mati == {"G1:gemini-2.5-flash", "Q1:llama-3.3-70b-versatile"}
    # OpenRouter: 402 (saldo/kredit) mematikan kombinasi; kuota gratis harian per akun mematikan SEMUA model :free key itu
    k = kolam(("R1", "openrouter", "kr1", "a/m1:free"), ("R1", "openrouter", "kr1", "b/m2:free"),
              ("R1", "openrouter", "kr1", "c/m3"), ("R2", "openrouter", "kr2", "a/m1:free"))
    HttpPalsu.jawab = lambda key, model, js: (
        Jawab(429, {"error": {"message": "Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day"}})
        if key == "kr1" and model.endswith(":free") else
        Jawab(402, {"error": {"message": "Insufficient credits"}}) if model == "c/m3" else oai_ok("1|Hai"))
    (teks, label, st), _ = panggil()
    assert (teks, st) == ("1|Hai", "OK") and label == "R2:a/m1:free", label
    assert {"R1:a/m1:free", "R1:b/m2:free"} <= k.mati and "R2:a/m1:free" not in k.mati
    assert ("kr1", "b/m2:free") not in kiriman, kiriman                # dimatikan tanpa sempat dicoba
    ok("kuota habis: kombinasi dimatikan, pindah key/model; semua habis -> HABIS cepat; 402 & kuota :free OpenRouter")

    # ---------- kolam dikosongkan di tengah batch (proses baru dimulai / key diubah): batch tetap jalan ----------
    k = kolam(("G1", "gemini", "kg1", "gemini-2.5-flash"))

    def kosongkan(key, model, js):
        P.KOLAM = None                                                   # seperti app_api.mulai() di tengah jalan
        return gemini_ok("1|Halo")
    HttpPalsu.jawab = kosongkan
    (teks, label, st), log = panggil()
    assert (teks, st) == ("1|Halo", "OK") and k.kombinasi[0]["busy"] == 0, (teks, st, k.kombinasi[0]["busy"])
    bangun_lama = P.Kolam.bangun
    P.Kolam.bangun = lambda self: self.kombinasi.append(dict(k.kombinasi[0]))
    try:
        HttpPalsu.jawab = lambda key, model, js: gemini_ok("1|Halo")
        (teks, label, st), log = panggil()                                # KOLAM None -> dibangun lagi, bukan 'pilih'
        assert (teks, st) == ("1|Halo", "OK") and P.KOLAM is not None and P.KOLAM is not k
    finally:
        P.Kolam.bangun = bangun_lama
    ok("kolam AI dikosongkan di tengah batch: rujukan dipegang sampai selesai, kolam baru dibangun otomatis")

    # ---------- HTTP 429 limit per menit: istirahat sesuai retry-after, backoff bila berulang, tidak dimatikan ----------
    k = kolam(("G1", "gemini", "kg1", "gemini-2.5-flash"), ("G2", "gemini", "kg2", "gemini-2.5-flash"))
    hit = {"kg1": 0}

    def menit(key, model, js):
        if key == "kg1":
            hit["kg1"] += 1
            return Jawab(429, {"error": {"code": 429, "message": "Resource exhausted. Please try again later.",
                                         "details": [{"retryDelay": "7s"}]}}, {"retry-after": "7"})
        return gemini_ok("1|Halo")
    HttpPalsu.jawab = menit
    t0 = time.time()
    (teks, label, st), log = panggil()
    c1 = next(c for c in k.kombinasi if c["key"] == "kg1")
    tunggu1 = k.cooldown[c1["id"]] - t0
    assert st == "OK" and label == "G2:gemini-2.5-flash" and not k.mati and c1["fase"] == 1 and c1["lim_n"] == 1
    assert 7 <= tunggu1 <= 9.5, tunggu1                                 # retry-after 7 dtk (+1 dtk jaga-jaga)
    assert "[Limit/menit] G1" in log and P.baca_pakai_harian()["key"][P.sidik_key("kg1")].get("limit_t")
    k.cooldown[c1["id"]] = 0                                            # limit kedua berturut-turut: waktu tunggu digandakan
    c2 = next(c for c in k.kombinasi if c["key"] == "kg2")
    c2["next"] = time.time() + 30                                       # G2 sedang menjaga jarak: G1 dicoba lebih dulu
    k.cooldown[c2["id"]] = 0
    t0 = time.time()
    hasil, _ = panggil()
    assert c1["lim_n"] == 2 and 15 <= k.cooldown[c1["id"]] - t0 <= 18, k.cooldown[c1["id"]] - t0
    assert hasil == (None, None, "HABIS")                               # sisa hanya kombinasi yang menunggu > maks_tunggu
    k.sukses(c1)
    assert c1["lim_n"] == 0
    # batas header Groq habis -> ditunggu SEBELUM kena 429
    k = kolam(("Q1", "groq", "kq1", "llama-3.3-70b-versatile"))
    HttpPalsu.jawab = lambda key, model, js: Jawab(200, {"choices": [{"finish_reason": "stop", "message": {"content": "1|Hai"}}],
                                                         "usage": {"total_tokens": 10}},
                                                   {"x-ratelimit-remaining-requests": "0", "x-ratelimit-reset-requests": "12.5s"})
    t0 = time.time()
    (teks, label, st), _ = panggil()
    assert st == "OK" and 12 <= k.cooldown["Q1:llama-3.3-70b-versatile"] - t0 <= 13.5
    # 429 karena permintaan terlalu besar: BLOK (pemanggil membelah batch), bukan ditunggu atau dimatikan
    k = kolam(("Q1", "groq", "kq1", "llama-3.1-8b-instant"))
    HttpPalsu.jawab = lambda key, model, js: Jawab(429, {"error": {"message": "Request too large for model: Limit 6000, Requested 9000"}})
    (teks, label, st), _ = panggil()
    assert st == "BLOK" and len(kiriman) == 1 and not k.mati and not k.cooldown
    # OpenRouter: HTTP 200 berisi galat 429 dari provider hulu diperlakukan seperti 429
    k = kolam(("R1", "openrouter", "kr1", "a/m1:free"), ("R2", "openrouter", "kr2", "a/m1:free"))
    HttpPalsu.jawab = lambda key, model, js: (Jawab(200, {"error": {"code": 429, "message": "Provider returned error"}})
                                              if key == "kr1" else oai_ok("1|Hai"))
    (teks, label, st), _ = panggil()
    assert st == "OK" and label == "R2:a/m1:free" and k.kombinasi[0]["lim_n"] == 1 and not k.mati
    assert P.tunggu_dari("please try again in 1m30.5s") == 91.5 and P.tunggu_dari("retry in 3s") == 4
    assert P.tunggu_dari("tanpa petunjuk") is None and P.tunggu_dari("retry-after=500 ") == 120
    ok("HTTP 429: retry-after dipatuhi, backoff ganda, header batas Groq, kebesaran -> belah batch, 429 di balik HTTP 200")

    # ---------- key ditolak & galat jaringan / server ----------
    k = kolam(("G1", "gemini", "kg1", "gemini-2.5-flash"), ("G1", "gemini", "kg1", "gemini-2.5-pro"),
              ("G2", "gemini", "kg2", "gemini-2.5-flash"))

    def tolak(key, model, js):
        if key == "kg1":
            return Jawab(400, {"error": {"message": "API key not valid. Please pass a valid API key."}})
        return gemini_ok("1|Halo")
    HttpPalsu.jawab = tolak
    (teks, label, st), log = panggil()
    assert st == "OK" and "kg1" in k.key_mati and ("kg1", "gemini-2.5-pro") not in kiriman and "[Key ditolak] G1" in log
    k = kolam(("Q1", "groq", "kq1", "llama-3.3-70b-versatile"), ("Q2", "groq", "kq2", "llama-3.3-70b-versatile"))

    class Putus(Exception):
        pass

    def jaringan(key, model, js):
        if key == "kq1":
            raise Putus("Connection reset by peer")
        return oai_ok("1|Hai")
    HttpPalsu.jawab = jaringan
    (teks, label, st), _ = panggil()
    assert st == "OK" and label == "Q2:llama-3.3-70b-versatile" and k.kombinasi[0]["err_n"] == 1
    assert 4 <= k.cooldown["Q1:llama-3.3-70b-versatile"] - time.time() <= 5.5 and not k.mati
    k = kolam(("Q1", "groq", "kq1", "m"), ("Q2", "groq", "kq2", "m"))
    HttpPalsu.jawab = lambda key, model, js: Jawab(503, "<html>Service Unavailable</html>") if key == "kq1" else oai_ok("1|Hai")
    (teks, label, st), _ = panggil()
    assert st == "OK" and k.kombinasi[0]["err_n"] == 1 and k.cooldown["Q1:m"] > time.time() and not k.mati
    ok("key ditolak dimatikan per key; galat jaringan & 5xx hanya istirahat sebentar, tidak dimatikan")

    # ---------- balasan AI rusak ----------
    c = {"prov": "groq", "model": "m", "key": "k", "base": P.BASE_GROQ}
    rusak = [
        (Jawab(200, "<html>bukan json</html>"), (None, "KOSONG")),
        (Jawab(200, {"choices": []}), (None, "KOSONG")),
        (Jawab(200, ["bukan", "objek"]), (None, "KOSONG")),
        (oai_ok(""), (None, "KOSONG")),
        (oai_ok("1|setengah", fr="tool_calls"), (None, "KOSONG")),
        (oai_ok("1|x", fr="content_filter"), (None, "BLOK")),
        (oai_ok("", fr="length"), (None, "HTTP_413:length")),
        (oai_ok("<think>menimbang...</think>1|Hai"), ("1|Hai", "OK")),
    ]
    for jawab, harap in rusak:
        HttpPalsu.jawab = lambda key, model, js, j=jawab: j
        assert P._kirim_mentah(c, "p", None, 0.3) == harap, (jawab.text, harap)
    cg = {"prov": "gemini", "model": "gemini-2.5-flash", "key": "k"}
    for jawab, harap in [(Jawab(200, "bukan json"), (None, "KOSONG")),
                         (Jawab(200, {"candidates": []}), (None, "KOSONG")),
                         (Jawab(200, {"promptFeedback": {"blockReason": "OTHER"}}), (None, "BLOK")),
                         (Jawab(200, {"candidates": [{"finishReason": "STOP", "content": {}}]}), (None, "KOSONG")),
                         (Jawab(200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [
                             {"text": "rencana...", "thought": True}, {"text": "1|Halo"}]}}]}), ("1|Halo", "OK"))]:
        HttpPalsu.jawab = lambda key, model, js, j=jawab: j
        assert P._kirim_mentah(cg, "p", None, 0.3) == harap, (jawab.text, harap)
    # JSON setengah jadi / bukan JSON / JSON kosong lewat mode terjemahan
    assert P.json_ke_baris('{"hasil": [{"id": 1, "t": "Halo"}, {"id": 2, "t": "Apa ka') == "1|Halo"
    assert P.json_ke_baris("```json\n[{\"id\": 3, \"t\": \"a\\nb\"}]\n```") == "3|a<BR>b"
    assert P.json_ke_baris("Maaf, saya tidak bisa.") is None and P.json_ke_baris("[{]") is None
    assert P.json_ke_baris('{"hasil": []}') == "" and P.json_ke_baris('[{"id": "x", "t": 5}]') is None
    cj = {"prov": "groq", "model": "llama-3.3-70b-versatile", "key": "k", "base": P.BASE_GROQ}
    assert P.pakai_json(cj)
    HttpPalsu.jawab = lambda key, model, js: oai_ok('{"hasil": []}')
    assert P._kirim(cj, "1|a", None, 0.3, terjemah=True) == (None, "KOSONG")
    HttpPalsu.jawab = lambda key, model, js: oai_ok("Maaf, saya tidak bisa menerjemahkan teks ini.")
    assert P._kirim(cj, "1|a", None, 0.3, terjemah=True) == ("Maaf, saya tidak bisa menerjemahkan teks ini.", "OK")
    # Groq gagal membuat JSON: failed_generation yang masih utuh diselamatkan, selain itu diulang (bukan dimatikan)
    gagal = {"error": {"code": "json_validate_failed", "message": "Failed to generate JSON. json_validate_failed",
                       "failed_generation": '{"hasil": [{"id": 1, "t": "Hai"}]}'}}
    HttpPalsu.jawab = lambda key, model, js: Jawab(400, gagal)
    assert P._kirim(cj, "1|a", None, 0.3, terjemah=True) == ("1|Hai", "OK")
    gagal["error"]["failed_generation"] = '{"hasil": [{"id": 1, "t":'
    assert P._kirim(cj, "1|a", None, 0.3, terjemah=True) == (None, "KOSONG")
    # panggil_ai: balasan kosong/menolak dari satu kombinasi -> kombinasi lain dipakai; Gemini menolak -> hindari Gemini
    k = kolam(("G1", "gemini", "kg1", "gemini-2.5-flash"), ("Q1", "groq", "kq1", "llama-3.3-70b-versatile"))
    HttpPalsu.jawab = lambda key, model, js: (gemini_ok("Maaf, saya tidak dapat membantu dengan permintaan ini.")
                                              if key == "kg1" else oai_ok("1|Halo\n2|Dunia"))
    (teks, label, st), _ = panggil("1|a\n2|b", baris=2)
    assert (teks, st) == ("1|Halo\n2|Dunia", "OK") and label.startswith("Q1") and kiriman[0][0] == "kg1"
    k = kolam(("Q1", "groq", "kq1", "m"))
    HttpPalsu.jawab = lambda key, model, js: oai_ok("tidak ada format baris di sini")
    (teks, label, st), _ = panggil("1|a\n2|b", baris=2)
    assert st == "BLOK" and len(kiriman) >= 2                          # semua balasan menolak -> BLOK, bukan HABIS
    k = kolam(("Q1", "groq", "kq1", "m"), ("Q2", "groq", "kq2", "m"))
    HttpPalsu.jawab = lambda key, model, js: oai_ok("") if key == "kq1" else oai_ok("1|Hai")
    (teks, label, st), _ = panggil()
    assert st == "OK" and label == "Q2:m" and k.cooldown["Q1:m"] > time.time()
    # terpotong (batas token): tanda POTONG hanya diteruskan bila diminta
    k = kolam(("Q1", "groq", "kq1", "m"))
    HttpPalsu.jawab = lambda key, model, js: oai_ok("1|Halo\n2|Dun", fr="length")
    assert panggil("1|a\n2|b", baris=2)[0] == ("1|Halo\n2|Dun", "Q1:m", "OK")
    teks = panggil("1|a\n2|b", baris=2, tandai_potong=True)[0][0]
    assert teks.endswith(P.POTONG) and P.parse_balasan(teks, {1, 2}) == {1: "Halo"}
    # parse_balasan: teks pembuka, komentar AI, baris membengkak, pilihan arti
    hasil = P.parse_balasan("Berikut terjemahannya:\n1|Halo\n2|Satu\ndua\ntiga\nempat\n**Catatan:** ini komentar\n"
                            "3|A|Bank sungai", {1, 2, 3}, br={1: 0, 2: 0, 3: 0}, pilihan=(pil := {}))
    assert hasil == {1: "Halo", 3: "Bank sungai"} and pil == {3: "A"}, (hasil, pil)
    assert P.parse_balasan("", {1}) == {} and P.parse_balasan("1|   ", {1}) == {}
    # ID yang dikarang AI (tidak ada di batch): dibuang beserta lanjutannya, tidak menempel ke ID sebelumnya
    hasil = P.parse_balasan("1|Halo\n9|nyasar\nlanjutan nyasar\n2|Dunia\n- 10|juga nyasar\n3|Tiga\nbaris kedua",
                            {1, 2, 3})
    assert hasil == {1: "Halo", 2: "Dunia", 3: "Tiga<BR>baris kedua"}, hasil
    assert P.parse_balasan("7|semua\n8|nyasar", {1, 2}) == {}
    ok("balasan rusak: bukan JSON, kosong, diblok, terpotong, menolak, JSON setengah jadi, komentar AI, ID karangan AI")

    # ---------- penyedia utama macet (limit per menit terus-menerus): tidak ditunggu selamanya, pindah ke Groq ----------
    k = kolam(*[(f"G{n}", "gemini", f"kg{n}", "gemini-2.5-flash") for n in range(1, 5)],
              ("Q1", "groq", "kq1", "llama-3.3-70b-versatile"))
    HttpPalsu.jawab = lambda key, model, js: (
        Jawab(429, {"error": {"code": 429, "message": "Resource exhausted. Please retry in 1s."}})
        if key.startswith("kg") else oai_ok("1|Halo"))
    jeda_lama = P.SET.get("fase_jeda")
    P.SET["fase_jeda"] = [0, 0, 0, 0, 0, 0]
    P.PEMAKAIAN["jenis"].clear()
    t0 = time.time()
    try:
        (teks, label, st), log = panggil()
    finally:
        P.SET["fase_jeda"] = jeda_lama
    n_gemini = sum(1 for key, _m in kiriman if key.startswith("kg"))
    assert st == "OK" and label.startswith("Q1"), (st, label, kiriman)
    assert n_gemini <= P.PROV_MACET and time.time() - t0 < 60, (n_gemini, time.time() - t0)
    assert k.prov_macet("gemini") and not k.prov_macet("groq")
    assert "Gemini:" in P.ringkas_galat() and "dibatasi per menit" in P.ringkas_galat(), P.ringkas_galat()
    assert P.galat_utama() == "dibatasi per menit" and not k.semua_macet()      # Groq masih lancar
    k.gagal_prov(k.kombinasi[-1]); k.prov_gagal["groq"][0] = P.PROV_MACET
    assert k.semua_macet()                            # semua penyedia macet: tunggu dipersingkat
    k.sukses(k.kombinasi[0])
    assert not k.prov_macet("gemini") and not k.semua_macet()                 # satu yang berhasil: penyedia utama dipakai lagi
    ok("penyedia utama yang terus dibatasi tidak ditunggu terus: pindah ke penyedia lain")

    # satu model saja (pengecek) yang terus dibatasi: berhenti setelah 3 kali, tidak berputar 40 kali (bisa 1,5 jam)
    k = kolam(("O1", "openrouter", "ko1", "z-ai/glm-5.3:free"), ("Q1", "groq", "kq1", "llama-3.3-70b-versatile"))
    HttpPalsu.jawab = lambda key, model, js: Jawab(429, {"error": {"message": "Rate limit exceeded. Please retry in 1s."}})
    jeda_lama = P.SET.get("fase_jeda")
    P.SET["fase_jeda"] = [0, 0, 0, 0, 0, 0]
    t0 = time.time()
    try:
        (teks, label, st), log = panggil(hanya={"openrouter:z-ai/glm-5.3:free"})
    finally:
        P.SET["fase_jeda"] = jeda_lama
    assert st == "HABIS" and len(kiriman) <= 3 and time.time() - t0 < 60, (st, kiriman, time.time() - t0)
    ok("pengecek yang terus dibatasi: diserahkan ke pengecek lain setelah 3 kali, tidak menunggu lama")

    # Hentikan saat permintaan AI sedang berjalan: tidak menunggu jawaban server
    k = kolam(("G1", "gemini", "kg1", "gemini-2.5-flash"))
    HttpPalsu.jawab = lambda key, model, js: (time.sleep(6), gemini_ok("1|Halo"))[1]
    threading.Timer(0.5, P.BERHENTI.set).start()
    t0 = time.time()
    try:
        panggil()
        raise AssertionError("seharusnya dihentikan")
    except KeyboardInterrupt:
        pass
    finally:
        P.BERHENTI.clear()
    assert time.time() - t0 < 3, time.time() - t0
    ok("Hentikan: permintaan AI yang sedang berjalan tidak ditunggu")
finally:
    P._http = http_lama
    os.environ["PENERJEMAH_TES"] = tes_lama
    P.KOLAM = None

# ---------- daftar model Groq: aturan kualitas yang sama dengan OpenRouter ----------
class HttpModel:
    def __init__(self, isi):
        self.isi = isi

    def get(self, url, params=None, headers=None, timeout=None):
        return Jawab(200, self.isi)


def m_groq(mid, konteks=131072, aktif=True):
    return {"id": mid, "active": aktif, "context_window": konteks}


http_lama = P._http
P._http = HttpModel({"data": [m_groq(x) for x in (
    "llama-3.1-8b-instant", "llama-3.3-70b-versatile", "openai/gpt-oss-120b",          # dari daftar pengaturan
    "groq/compound", "groq/compound-mini", "allam-2-7b", "gemma2-9b-it", "whisper-large-v3", "playai-tts",
    "meta-llama/llama-prompt-guard-2-86m", "openai/gpt-oss-safeguard-20b", "mistral-saba-24b",
    "zz/model-baru-tanpa-ukuran", "moonshotai/kimi-k2-instruct-0905", "qwen/qwen3-32b")]
    + [m_groq("model-konteks-kecil-70b", 8192), m_groq("moonshotai/kimi-k2-lama", aktif=False)]})
set_lama = P.SET.get("model_groq")
try:
    P.SET["model_groq"] = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "model-sudah-dihapus", "llama-3.1-8b-instant"]
    with contextlib.redirect_stdout(io.StringIO()):
        daftar, berhasil = P.Kolam()._model_groq("kq")
    assert berhasil
    # urutan pengaturan dipertahankan (model kecil yang dipilih sendiri tetap ada), lalu model baru menurut kualitas
    assert daftar == ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "llama-3.1-8b-instant",
                      "moonshotai/kimi-k2-instruct-0905", "qwen/qwen3-32b", "zz/model-baru-tanpa-ukuran"], daftar
    for x in ("groq/compound", "allam-2-7b", "gemma2-9b-it", "openai/gpt-oss-safeguard-20b", "mistral-saba-24b",
              "playai-tts", "whisper-large-v3"):
        assert not P._groq_layak(x), x
    assert P._groq_layak("meta-llama/llama-4-scout-17b-16e-instruct") and P._groq_layak("openai/gpt-oss-20b")
    # OpenRouter tetap memakai aturan lamanya
    assert P._or_layak("deepseek/deepseek-chat-v3.1:free") and not P._or_layak("meta-llama/llama-3.2-3b-instruct:free")
    assert not P._or_layak("llama-3.3-70b") and not P._or_layak("~openai/gpt-latest")
finally:
    P._http = http_lama
    P.SET["model_groq"] = set_lama
ok("model Groq baru disaring (agen, khusus, kecil, konteks kecil, nonaktif) dan diurutkan menurut kualitas")

# ---------- penyedia lain (Z.ai, Cloudflare, dst.): aturan kualitas & parameter yang cocok ----------
assert P.urut_model_lain(["glm-4.6v-flash", "glm-4.5-flash", "glm-4.7-flash"]) == \
    ["glm-4.7-flash", "glm-4.5-flash", "glm-4.6v-flash"], "kualitas dulu, model penglihatan paling belakang"
assert P.urut_model_lain(["@cf/google/gemma-sea-lion-v4-27b-it", "@cf/zai-org/glm-4.7-flash"])[0] == "@cf/zai-org/glm-4.7-flash"
assert P.urut_model_lain(["model-a", "model-b", "model-a"]) == ["model-a", "model-b"], "model tak dikenal: urutan isian"
b, ms = P.rapikan_penyedia_lain("https://api.cloudflare.com/client/v4/accounts/abc123/", ["zai-org/glm-4.7-flash", "@cf/x"])
assert b == "https://api.cloudflare.com/client/v4/accounts/abc123/ai/v1" and ms == ["@cf/zai-org/glm-4.7-flash", "@cf/x"], (b, ms)
assert P.rapikan_penyedia_lain("https://api.cloudflare.com/client/v4/accounts/abc123/ai/run", [])[0].endswith("/abc123/ai/v1")
assert P.rapikan_penyedia_lain("https://api.z.ai/api/paas/v4/", ["glm-4.7-flash"]) == ("https://api.z.ai/api/paas/v4", ["glm-4.7-flash"])
assert P.jeda_dasar_model("oa:Zai", "glm-4.7-flash", "https://api.z.ai/api/paas/v4") == 3.0
assert P.jeda_dasar_model("oa:Lain", "m", "https://contoh.dev/v1") == float(P.SET.get("jeda_dasar_lain", 2.0))
cz = {"prov": "oa:Zai", "model": "glm-4.7-flash", "base": "https://api.z.ai/api/paas/v4"}
pl = P._payload_oai(cz, "halo", "sistem", 0.3, False)
assert pl["thinking"] == {"type": "disabled"} and pl["max_tokens"] == P.MAKS_KELUAR, pl
assert "thinking" not in P._payload_oai(dict(cz, pikir_mundur=1), "halo", None, 0.3, False)
cf = {"prov": "oa:Cloudflare", "model": "@cf/zai-org/glm-4.7-flash", "base": "https://api.cloudflare.com/client/v4/accounts/a/ai/v1"}
pl = P._payload_oai(cf, "halo", None, 0.3, False)
assert pl["max_tokens"] == P.MAKS_KELUAR and "thinking" not in pl, "Cloudflare: batas keluaran eksplisit (bawaannya 256)"
assert "max_tokens" not in P._payload_oai(dict(cf, maks_mundur=True), "halo", None, 0.3, False)
set_lama = {k: P.SET.get(k) for k in ("gemini_keys", "groq_keys", "openrouter_keys", "penyedia_lain")}
try:
    P.SET.update({"gemini_keys": [], "groq_keys": [], "openrouter_keys": [], "penyedia_lain": [
        {"nama": "Z.ai", "base": "https://api.z.ai/api/paas/v4", "keys": ["kz"],
         "models": ["glm-4.6v-flash", "glm-4.5-flash", "glm-4.7-flash"]},
        {"nama": "Cloudflare", "base": "https://api.cloudflare.com/client/v4/accounts/abc", "keys": ["kc"],
         "models": ["@cf/google/gemma-sea-lion-v4-27b-it", "zai-org/glm-4.7-flash"]}]})
    with contextlib.redirect_stdout(io.StringIO()):
        kl = P.Kolam()
        kl.laju = {}
        kl.bangun()
    zai = sorted((c for c in kl.kombinasi if c["prov"] == "oa:Zai"), key=lambda c: c["prio"])
    assert [c["model"] for c in zai] == ["glm-4.7-flash", "glm-4.5-flash", "glm-4.6v-flash"], [c["model"] for c in zai]
    cfk = sorted((c for c in kl.kombinasi if c["prov"] == "oa:Cloudflare"), key=lambda c: c["prio"])
    assert cfk[0]["model"] == "@cf/zai-org/glm-4.7-flash" and cfk[0]["base"].endswith("/accounts/abc/ai/v1"), cfk[0]
    assert zai[0]["jeda_dasar"] == 3.0 and cfk[0]["jeda_dasar"] == 1.5
finally:
    P.SET.update(set_lama)
ok("penyedia lain: model diurutkan menurut kualitas, alamat Cloudflare dibetulkan, GLM tanpa mode berpikir")

# ---------- daftar model semua key dicek paralel lalu disimpan sementara ----------
class HttpHitung(HttpModel):
    def __init__(self, isi):
        super().__init__(isi)
        self.n = 0
        self.serentak = self.puncak = 0
        self.kunci = threading.Lock()

    def get(self, url, params=None, headers=None, timeout=None):
        with self.kunci:
            self.n += 1
            self.serentak += 1
            self.puncak = max(self.puncak, self.serentak)
        time.sleep(0.2)
        with self.kunci:
            self.serentak -= 1
        return Jawab(200, self.isi)


import threading, time
set_lama = {k: P.SET.get(k) for k in ("gemini_keys", "groq_keys", "openrouter_keys", "penyedia_lain", "model_groq")}
http_lama = P._http
try:
    P._CACHE_MODEL.clear()
    P._http = HttpHitung({"data": [m_groq("llama-3.3-70b-versatile")]})
    P.SET.update({"gemini_keys": [], "openrouter_keys": [], "penyedia_lain": [], "groq_keys": ["q1", "q2", "q3", "q4"],
                  "model_groq": ["llama-3.3-70b-versatile"]})
    t0 = time.time()
    with contextlib.redirect_stdout(io.StringIO()):
        kl = P.Kolam()
        kl.laju = {}
        kl.bangun()
    assert P._http.n == 4 and P._http.puncak >= 2 and time.time() - t0 < 0.7, (P._http.n, P._http.puncak)
    assert {c["model"] for c in kl.kombinasi} == {"llama-3.3-70b-versatile"} and len(kl.kombinasi) == 4
    with contextlib.redirect_stdout(io.StringIO()):
        P.Kolam().bangun()
    assert P._http.n == 4, "daftar model dari simpanan sementara, tanpa request /models lagi"
    P.SET["model_groq"] = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b"]   # pengaturan berubah -> cek ulang
    with contextlib.redirect_stdout(io.StringIO()):
        P.Kolam().bangun()
    assert P._http.n == 8, P._http.n
finally:
    P._http = http_lama
    P.SET.update(set_lama)
    P._CACHE_MODEL.clear()
ok("daftar model: semua key dicek paralel, disimpan 30 menit, dicek ulang bila pengaturan model berubah")

# ---------- alur Terjemahkan utuh: kuota habis di tengah jalan ----------
pr = None
for nama in sorted(os.listdir(R)):
    d = os.path.join(R, nama)
    if not os.path.isdir(d) or nama.startswith("_"):
        continue
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            calon = P.siapkan_game(d)
            if not P.ada_teks(calon) and not P.aksi_ekstrak(calon):
                continue
        except SystemExit:
            continue
    data = P.muat_entries(calon)
    n = sum(1 for e in data["entries"] if e["original"].strip() and e.get("kind", "dialog") == "dialog")
    if n >= 6:
        pr = calon
        break
assert pr is not None, "tidak ada game sampel dengan >= 6 baris dialog"
data = P.muat_entries(pr)
for e in data["entries"]:
    e["translation"] = ""
P.simpan_teks(pr, data)
P.hapus_lanjut_kuota(pr)
P.SET.update({"maks_baris_batch": 2, "gemini_keys": ["kg1"], "groq_keys": [], "openrouter_keys": [], "penyedia_lain": []})
batch = {"n": 0}


def gemini_dua_batch(key, model, js):
    isi = js["contents"][0]["parts"][0]["text"]
    if "TERJEMAHKAN:\n" not in isi:
        return gemini_ok("-")                                           # glosarium
    batch["n"] += 1
    if batch["n"] > 2:
        return Jawab(429, {"error": {"code": 429, "message": "Quota exceeded, limit: 250, per day"}})
    baris = [b for b in isi.split("TERJEMAHKAN:\n", 1)[1].splitlines() if re.match(r"^\d+\|", b)]
    hasil = [{"id": int(b.split("|", 1)[0]), "t": "Terjemahan uji " + b.split("|", 1)[0]} for b in baris]
    return gemini_ok(json.dumps({"hasil": hasil}))


def bangun_tiruan(self):
    self.kombinasi.append({"id": "G1:gemini-2.5-flash", "prov": "gemini", "key": "kg1", "label": "G1",
                           "model": "gemini-2.5-flash", "base": None, "cadangan": [], "prio": 0, "jeda_dasar": 0.0,
                           "jeda_bawah": 0.0, "awal": [], "limit_t": 0.0, "fase": 0, "lancar": 0, "next": 0.0,
                           "last_used": 0.0, "busy": 0})


HttpPalsu.jawab = gemini_dua_batch
bangun_lama, P.Kolam.bangun = P.Kolam.bangun, bangun_tiruan
http_lama, P._http = P._http, HttpPalsu()
os.environ.pop("PENERJEMAH_TES")
buf = io.StringIO()
try:
    with contextlib.redirect_stdout(buf):
        P.terjemah(pr)
finally:
    P._http, P.Kolam.bangun = http_lama, bangun_lama
    os.environ["PENERJEMAH_TES"] = tes_lama
out = buf.getvalue()
data = P.muat_entries(pr)
jadi = [e for e in data["entries"] if e["translation"].startswith("Terjemahan uji")]
assert "Traceback" not in out and "AI habis/tak bisa dipakai: progres aman" in out, out[-2000:]
unik = {e["original"] for e in jadi}                                # 2 batch x 2 teks unik (baris kembar ikut terisi)
assert len(unik) == 4 and any(not e["translation"] for e in data["entries"] if e["original"].strip()), len(unik)
assert batch["n"] == 3, batch                                       # berhenti setelah kuota habis, tidak terus mengirim
assert P.AKHIR_TL.get("habis") and P.AKHIR_TL.get("kosong", 0) > 0 and P.AKHIR_TL.get("ok", 0) > 0 \
    and not P.AKHIR_TL.get("tanpa_hasil"), (P.AKHIR_TL, out[-1800:])  # bahan notifikasi akhir
assert P.baca_lanjut_kuota() and os.path.exists(P.file_lanjut_kuota()) and "Lanjut nanti" in out, out[-1500:]
log = os.path.join(pr.kerja, "error.log")
assert not os.path.exists(log) or "habis" in open(log, encoding="utf-8").read()
P.hapus_lanjut_kuota(pr)
ok(f"Terjemahkan utuh: kuota habis setelah 2 batch -> berhenti rapi, {len(unik)} teks tersimpan, lanjut otomatis dijadwalkan")

print(f"LULUS tes_ai ({len(lulus)} uji)")
