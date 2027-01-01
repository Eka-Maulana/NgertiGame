"""Uji kotak dialog untuk semua engine: TyranoScript dibungkus per kata dan kelebihan baris pindah halaman [p]
(ukuran kotak dari [position] bila dialog asli tidak memakai [r]); NScripter dipecah dengan kode halaman \\;
engine tanpa pemecah halaman: dialog yang tidak muat ditandai (Cek mutu 'Tidak muat di kotak dialog') dan
dipersingkat lewat QC (hasil ulang yang lebih panjang ditolak); ringkasan kotak sesudah Inject.
Pakai: python tests/tes_kotak_umum.py <folder_kerja>"""
import os, sys, shutil, types, io, contextlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import penerjemah as P
P.muat_pengaturan()


def ok(m):
    print("  ok: " + m)


assert P.kotak_cara("MV") == P.kotak_cara("KIRIKIRI") == P.kotak_cara("TYRANO") == P.kotak_cara("NSCRIPTER") == "pecah"
assert P.kotak_cara("RENPY") == P.kotak_cara("UNITY") == P.kotak_cara("ARTEMIS") == "cek"

# ---------- TyranoScript: dialog asli tanpa [r] -> ukuran dari [position] & ukuran huruf ----------
g = os.path.join(R, "tyrano")
os.makedirs(os.path.join(g, "data", "scenario"))
os.makedirs(os.path.join(g, "data", "system"))
with open(os.path.join(g, "data", "scenario", "first.ks"), "w", encoding="utf-8") as f:
    f.write("*start\n[position layer=message0 left=20 top=400 width=920 height=200 margint=45 marginl=50 "
            "marginr=70 marginb=60 page=fore visible=true]\n[deffont size=28]\n")
with open(os.path.join(g, "data", "system", "Config.tjs"), "w", encoding="utf-8") as f:
    f.write(";defaultFontSize = 26;\n;defaultLineSpacing = 8;\n")
pr = types.SimpleNamespace(engine="TYRANO", root=g, kerja=os.path.join(R, "_kerja_ty"))
os.makedirs(pr.kerja)
uk = P.tyrano_ukuran_skrip(pr)
assert uk == (round(800 / 28.0, 2), 2), uk                      # (920-50-70)/28 em; (200-45-60+8)//(28+8) baris
panjang = ("Hari ini cuacanya sangat cerah sekali, jadi kami memutuskan untuk berjalan-jalan ke taman kota bersama "
           "teman-teman sekelas sambil membawa bekal makan siang yang sudah disiapkan sejak pagi tadi.")
es = [{"kind": "dialog", "file": "data/scenario/first.ks", "path": f"L{i}-{i}", "original": "今日はいい天気ですね。[p]",
       "translation": ""} for i in range(5)]
es[0]["translation"] = panjang + "[p]"
hasil, info = P.kag_bungkus(es, {}, pr)
assert info and info["pisah"] == "[p]" and info["baris"] == 2 and info["dipecah"] == 1, info
lap = P.Laporan()
tl = P.terjemahan_valid(hasil[0], P.KODE_TYRANO, lap)
hal = [h for h in tl.split("[p]") if h.strip()]
assert len(hal) >= 2 and all(len([b for b in P._baris_tampil_kag(h) if b.strip()]) <= 2 for h in hal), tl
assert all(P._em_latin(b) <= uk[0] * 0.9 + 0.01 for h in hal for b in P._baris_tampil_kag(h)), tl
assert " ".join(P.re.sub(r"\[r\]|\[p\]|\n", " ", tl).split()) == panjang, tl         # tidak ada kata yang hilang
info_pv = P.info_pratinjau(pr, {"engine": "TYRANO", "entries": es})
assert info_pv["gaya"] == "kag" and info_pv["pisah"] == "[p]" and info_pv["baris"] == 2, info_pv
ok("TyranoScript: ukuran kotak dari [position]/[deffont], dibungkus per kata, kelebihan baris pindah halaman [p]")

# ---------- NScripter: kode halaman \ ----------
asli = "春香「おはよう、先輩！今日はいい天気ですね。\nどこへ行きますか」\\"
vn = [{"file": "0.txt", "path": f"L{i}-{i + 1}", "kind": "dialog", "original": asli, "translation": ""} for i in range(25)]
vn[0]["translation"] = ("Haruka: Selamat pagi senpai, hari ini cuacanya sangat cerah sekali, ayo kita pergi jalan-jalan ke "
                        "taman kota bersama teman-teman sekelas setelah sekolah nanti\\")
out, lebar = P.bungkus_vn(vn, "NSCRIPTER")
assert lebar and P.BUNGKUS_VN_INFO["baris"] == 2 and P.BUNGKUS_VN_INFO["dipecah"] == 1, P.BUNGKUS_VN_INFO
t = P.terjemahan_valid(out[0], P.KODE_NSCRIPTER, P.Laporan())
brs = t.split("\n")
assert len(brs) > 2 and brs[1].endswith("\\") and brs[-1].endswith("\\") and not brs[0].endswith("\\"), brs
assert t.count("\\") == (len(brs) - 1) // 2 + 1, t
ok("NScripter: lebih dari 2 baris -> \\ di ujung baris terakhir tiap halaman (ditambah sesudah pemeriksaan kode)")

# ---------- engine tanpa pemecah halaman: ditandai & dipersingkat ----------
asli_rp = "おはよう、先輩！今日もいい天気ですね。一緒に行きましょうか。"
rp = [{"file": "script.rpy", "path": f"L{i}", "kind": "dialog", "original": asli_rp + "あ" * (i % 5),
       "translation": "Selamat pagi, senpai! Cuacanya bagus lagi hari ini. Mau pergi bersama?"} for i in range(40)]
rp[3]["translation"] = ("Selamat pagi, senpai! Cuacanya bagus sekali lagi hari ini, langitnya biru tanpa awan sedikit pun, "
                        "anginnya sejuk, dan burung-burung berkicau riang. Bagaimana kalau kita pergi jalan-jalan bersama "
                        "ke taman kota lalu makan siang di kafe dekat stasiun?")
m = P.daftar_meluber("RENPY", rp)
assert list(m) == [3] and m[3][2] == "kolom", m
assert P.daftar_meluber("MV", rp) == {}                          # RPG Maker memecah kotak sendiri
P.SET["cek_kotak"] = False
assert P.daftar_meluber("RENPY", rp) == {}
P.SET["cek_kotak"] = True
ok("engine yang membungkus sendiri: hanya dialog yang jauh melebihi dialog asli terpanjang game yang ditandai")

# Cek mutu & QC persingkat (terjemah tiruan)
os.makedirs(os.path.join(R, "GameRenpy"))
pq = P.Proyek(os.path.join(R, "GameRenpy"))
pq.engine, pq.varian, pq.root = "RENPY", "", pq.folder
P.simpan_teks(pq, {"engine": "RENPY", "entries": [dict(e) for e in rp]})
mk = P.mutu_kelompok(pq)
gk = next(x for x in mk["kelompok"] if x["kode"] == "kotak")
assert gk["jumlah"] == 1 and "Tidak muat" in gk["judul"], gk
panggil = []
asli_terjemah = P.terjemah


def terjemah_tiruan(pr_, paksa=None, alasan=None, **kw):
    panggil.append((set(paksa), alasan))
    d = P.muat_entries(pr_)
    for i in paksa:
        d["entries"][i]["translation"] = "Pagi, senpai! Cuacanya cerah. Jalan-jalan ke taman, lalu makan siang?"
    P.simpan_teks(pr_, d)


P.terjemah = terjemah_tiruan
try:
    n = P.persingkat_meluber(pq)
finally:
    P.terjemah = asli_terjemah
assert n == 1 and panggil[0][0] == {3} and "persingkat" in panggil[0][1][3][0] and "kolom" in panggil[0][1][3][0], panggil
assert P.daftar_meluber("RENPY", P.muat_entries(pq)["entries"]) == {}


def terjemah_lebih_panjang(pr_, paksa=None, alasan=None, **kw):
    d = P.muat_entries(pr_)
    for i in paksa:
        d["entries"][i]["translation"] = d["entries"][i]["translation"] + " " + "Lalu kami pulang. " * 12
    P.simpan_teks(pr_, d)


d = P.muat_entries(pq)
d["entries"][5]["translation"] = rp[3]["translation"]
P.simpan_teks(pq, d)
P.terjemah = terjemah_lebih_panjang
try:
    assert P.persingkat_meluber(pq) == 0
finally:
    P.terjemah = asli_terjemah
assert P.muat_entries(pq)["entries"][5]["translation"] == rp[3]["translation"]       # hasil lebih panjang ditolak
ok("Cek mutu 'Tidak muat di kotak dialog'; QC mempersingkat dengan alasan batas kolom, hasil yang lebih panjang ditolak")

# tombol "Terjemahkan ulang N kalimat ini dengan AI" di kelompok itu (Istilah & mutu pilihan 5, kode "kotak"):
# dulu "Tidak ada baris terpilih." karena kode kotak bukan hasil cek_mutu
d = P.muat_entries(pq)
d["entries"][5]["translation"] = rp[3]["translation"] + " " + "Lalu kami pulang. " * 6
P.simpan_teks(pq, d)
panggil.clear()
P.terjemah = terjemah_tiruan
try:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        P.istilah_opsi(pq, "5", pilih=["kotak"])
finally:
    P.terjemah = asli_terjemah
assert "Tidak ada baris terpilih" not in buf.getvalue() and panggil and panggil[0][0] == {5}, (buf.getvalue(), panggil)
assert "persingkat" in panggil[0][1][5][0] and P.daftar_meluber("RENPY", P.muat_entries(pq)["entries"]) == {}
ok("tombol Terjemahkan ulang di kelompok 'Tidak muat di kotak' mempersingkat kalimatnya, tidak lagi 'tidak ada yang dipilih'")
d = P.muat_entries(pq)
d["entries"][5]["translation"] = rp[3]["translation"]            # keadaan semula untuk uji berikutnya
P.simpan_teks(pq, d)

# terjemahan lama berisi penolakan AI: Cek mutu menandai, QC menerjemahkan ulang
d = P.muat_entries(pq)
d["entries"][7]["translation"] = "Maaf, saya tidak dapat menerjemahkan konten seksual eksplisit ini."
P.simpan_teks(pq, d)
mk = P.mutu_kelompok(pq)
assert next(x for x in mk["kelompok"] if x["kode"] == "tolak")["jumlah"] == 1
P.terjemah = terjemah_tiruan
panggil.clear()
try:
    assert P.ulang_penolakan(pq) == 1
finally:
    P.terjemah = asli_terjemah
assert panggil[0][0] == {7} and not P.baris_penolakan(P.muat_entries(pq)["entries"][7]["translation"])
assert P.muat_entries(pq)["entries"][7]["tl_tolak"].startswith("Maaf")
# mode "AI + cadangan Google/DeepL": yang tetap ditolak semua model diisi mesin
d = P.muat_entries(pq)
d["entries"][7]["translation"] = "Maaf, saya tidak dapat menerjemahkan konten seksual eksplisit ini."
P.simpan_teks(pq, d)
mesin_dipanggil = []
_asli_mesin, _asli_mode = P.isi_dengan_mesin, P.SET.get("mode_mesin", "ai")
P.terjemah = lambda pr, paksa=None, alasan=None: None              # semua model AI tetap menolak
P.isi_dengan_mesin = lambda pr, kind_pendek=False, hanya_asli=None: mesin_dipanggil.append(hanya_asli) or 0
P.SET["mode_mesin"] = "ai"                                         # semua mode (mesin_saat_tolak)
try:
    P.ulang_penolakan(pq)
finally:
    P.terjemah, P.isi_dengan_mesin, P.SET["mode_mesin"] = asli_terjemah, _asli_mesin, _asli_mode
assert mesin_dipanggil and P.muat_entries(pq)["entries"][7]["translation"] == ""   # kosong, bukan penolakan
assert mesin_dipanggil[0] == {P.muat_entries(pq)["entries"][7]["original"]}, mesin_dipanggil
ok("terjemahan berisi penolakan AI: Cek mutu 'Berisi penolakan AI', QC menerjemahkan ulang")

# penanda [LEWATI]/[SKIP] dan penolakan per ID dicatat (adegan jadi "sensitif", model penolak dihitung)
dt = set()
hp = P.parse_balasan("1|Halo.\n2|[LEWATI]\n3|[SKIP]\n4|Maaf, saya tidak dapat menerjemahkan konten eksplisit.", {1, 2, 3, 4}, ditolak=dt)
assert hp == {1: "Halo."} and dt == {2, 3, 4}, (hp, dt)
assert "[LEWATI]" in P.ATURAN_FIKSI_ID and "[SKIP]" in P.ATURAN_FIKSI_EN
# model yang sering menolak di game ini diurutkan paling belakang; statistik disimpan per game
P.TOLAK_MODEL.clear()
ca = {"prov": "gemini", "model": "a", "prio": 0}
cb = {"prov": "gemini", "model": "b", "prio": 1}
assert min([ca, cb], key=P._prio_tolak) is ca
for _ in range(3):
    P.catat_tolak_model(ca, True)
P.catat_tolak_model(ca, False)
assert not P.model_sering_tolak(ca)                                   # baru 4 balasan: belum dinilai
P.catat_tolak_model(ca, True)
assert P.model_sering_tolak(ca) and min([ca, cb], key=P._prio_tolak) is cb
for _ in range(3):                                                     # keduanya sering menolak: yang lebih jarang dulu
    P.catat_tolak_model(cb, True)
for _ in range(9):
    P.catat_tolak_model(cb, False)
assert P.model_sering_tolak(cb) and min([ca, cb], key=P._prio_tolak) is cb
P.simpan_tolak_model(pq)
P.TOLAK_MODEL.clear()
P.muat_tolak_model(pq)
P.TOLAK_MODEL.clear(); P.TOLAK_MODEL[P._kunci_model(ca)] = [9, 1]; P.TOLAK_MODEL[P._kunci_model(cb)] = [0, 3]
assert min([ca, cb], key=P._prio_tolak) is cb
P.TOLAK_MODEL[P._kunci_model(cb)] = [0, 4]                   # balasan ke-15: penalti dilepas sekali (penjelajahan)
assert min([ca, cb], key=P._prio_tolak) is ca
P.TOLAK_MODEL.clear()
P.muat_tolak_model(pq)
assert P.TOLAK_MODEL["gemini:a"] == [4, 1]
P.TOLAK_MODEL.clear()
ok("penanda [LEWATI]/[SKIP], penolakan per ID dicatat, model yang sering menolak di game ini dipakai paling akhir")

# game dari versi lama: dirapikan sekali tanpa AI, kalimat penolakan dihitung, Inject memakai teks asli
d = P.muat_entries(pq)
d["entries"][9]["translation"] = "Maaf, saya tidak dapat menerjemahkan konten seksual eksplisit ini."
P.simpan_teks(pq, d)
if os.path.exists(os.path.join(pq.kerja, "rapi_lama.json")):
    os.remove(os.path.join(pq.kerja, "rapi_lama.json"))
r1 = P.rapikan_terjemahan_lama(pq)
assert r1["versi"] == P.RAPI_VERSI and r1["tolak"] >= 1, r1
assert P.rapikan_terjemahan_lama(pq) == r1                      # sekali per versi: tidak dihitung ulang
class _Lap:
    def __init__(self):
        self.alasan = []
    def lewati(self, e, a):
        self.alasan.append(a)
lp = _Lap()
assert P.terjemahan_valid(P.muat_entries(pq)["entries"][9], P.pola_engine(pq), lp) is None and "penolakan" in lp.alasan[0]
ok("terjemahan versi lama dirapikan sekali tanpa AI; penolakan dihitung & tidak pernah ikut di-inject")

# ringkasan sesudah Inject
h = P.periksa_kotak_inject(pq, P.muat_entries(pq)["entries"])
assert h["cara"] == "cek" and h["meluber"] == 1 and h["contoh"][0]["satuan"] == "kolom", h
assert os.path.isfile(P.file_kotak(pq))
h2 = P.periksa_kotak_inject(types.SimpleNamespace(engine="TYRANO", kerja=pr.kerja), [], {"dipecah": 4, "pisah": "[p]"})
assert h2["cara"] == "pecah" and h2["dipecah"] == 4 and h2["meluber"] == 0, h2
ok("ringkasan kotak dialog sesudah Inject untuk Asisten (dipecah / tidak muat)")
print("LULUS tes_kotak_umum")

# Unity dsb.: dialog asli satu baris (game membungkus sendiri) -> kalimat asli terpanjang hanya batas bawah kotak.
# Di RH2 "65 kolom, kotak muat ±53" ternyata tampil utuh satu baris: peringatan baru muncul bila jauh melebihi (2x)
jp = "今日はとてもいい天気なので公園まで散歩しに行こうか"            # 25 huruf lebar = 50 kolom
uu = [{"kind": "dialog", "file": "a", "path": f"t/{i}", "original": jp[: 10 + i % 16], "translation": "x"} for i in range(40)]
uk_u = P.ukur_kotak(uu, P._pola_kotak("UNITY"))
assert uk_u["lemah"] and uk_u["lebar"] == 0, uk_u
uu[0]["translation"] = "Kalau dipikir-pikir, lumayan juga ya tidak perlu masak makan malam."      # ±67 kolom
uu[1]["translation"] = "Kalimat yang sangat panjang sekali. " * 4                                   # ±144 kolom
m_u = P.daftar_meluber("UNITY", uu)
assert 0 not in m_u and 1 in m_u, m_u
ok("kotak Unity dari kalimat asli satu baris dianggap tebakan lemah: tidak ada peringatan palsu, yang jauh melebihi tetap ditandai")
