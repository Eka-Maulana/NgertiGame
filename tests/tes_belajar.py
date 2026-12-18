"""Uji belajar lintas game: memori sadar pembicara, pelajaran dari koreksi per tokoh, warisan seri, dan mutu model.
Pakai: python tests/tes_belajar.py <folder_kerja>"""
import os, sys, shutil, re
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
P.SET["kamus_global"] = True
P.SET["pakai_kamus"] = True


def proyek(nama):
    q = P.Proyek(os.path.join(R, nama))
    q.engine = "MV"
    return q


pola = re.compile(r"\\[A-Za-z]+\[\d+\]")

# ---------- 1. memori sadar pembicara ----------
a = proyek("Petualangan")
es = [
    {"original": "はい", "translation": "Iya", "kind": "dialog", "pembicara": "春香", "kamus": "benar"},
    {"original": "はい", "kind": "dialog", "pembicara": "春香", "translation": ""},
    {"original": "はい", "kind": "dialog", "pembicara": "健太", "translation": ""},
    {"original": "今日はいい天気だね、本当に", "translation": "Hari ini cerah banget ya", "kind": "dialog", "pembicara": "春香"},
    {"original": "今日はいい天気だな、本当に", "translation": "Cuacanya cerah sekali hari ini", "kind": "dialog", "pembicara": "健太"},
]
k = P.Kamus(a, pola, es)
r1 = k.cari(es[1])
assert r1 and r1[0] == "langsung" and r1[1] == "Iya", r1
r2 = k.cari(es[2])
assert r2 and r2[0] == "pilihan", ("tokoh lain: jangan dipakai langsung", r2)
assert any("diucapkan 春香" in b for b in P.teks_opsi(r2[1], pola)), P.teks_opsi(r2[1], pola)
# kalimat mirip: pembicara sama didahulukan
uj = {"original": "今日はいい天気だね、本当にさ", "kind": "dialog", "pembicara": "健太", "translation": ""}
m = k.mirip(uj, 2)
assert m and "健太" in m[0][1][4], m
# kamus global: dialog bertokoh dari game lain tidak dipakai langsung
P.sinkron_global(a, [es[0], dict(es[0], pembicara="春香")], pola, tampil=False)
b = proyek("Lain")
kb = P.Kamus(b, pola, [])
x = {"original": "はい", "kind": "dialog", "pembicara": "太郎", "translation": ""}
r3 = kb.cari(x)
assert r3 is None or r3[0] != "langsung", r3
if r3:
    assert any("tokoh di game lain" in s and "春香" not in s for s in P.teks_opsi(r3[1], pola)), P.teks_opsi(r3[1], pola)

# ---------- 2. pelajaran dari koreksi ----------
def kor(o, ai, tl, pem):
    return {"original": o, "tl_ai": ai, "translation": tl, "sumber": "manual", "kind": "dialog", "pembicara": pem}

pel_es = [
    kor("私は行く", "Saya akan pergi sekarang", "Aku akan pergi sekarang", "春香"),
    kor("私は食べる", "Saya mau makan dulu", "Aku mau makan dulu", "春香"),
    kor("私は寝る", "Saya mau tidur dulu", "Aku mau tidur dulu", "春香"),
    kor("あなたは誰", "Siapakah Anda sebenarnya", "Siapa kamu sebenarnya", "春香"),
    {"original": "おはよう", "translation": "Pagi, Kak! Aku sudah bangun lho", "kind": "dialog", "pembicara": "春香", "kamus": "benar"},
    kor("剣を取れ", "Ambil pedang itu sekarang", "Ambil bilah itu sekarang", "健太"),
    kor("剣を振れ", "Ayunkan pedang itu sekarang", "Ayunkan bilah itu sekarang", "健太"),
    kor("剣を見ろ", "Lihat pedang itu baik-baik", "Lihat bilah itu baik-baik", "美咲"),
    {"original": "x", "tl_ai": "Saya pergi", "translation": "Saya pergi", "sumber": "manual", "kind": "dialog", "pembicara": "春香"},
]
h = P.hitung_pelajaran(pel_es)
t = h["tokoh"]["春香"]
assert 'pakai "aku", bukan "saya"' in t["catatan"], t
assert any("Aku sudah bangun" in c for c in t["contoh"]), t["contoh"]
assert "saya|aku" not in h["ganti"], "kata ganti = gaya tokoh, bukan aturan umum"
assert h["ganti"]["pedang|bilah"][0] == 3
pg = P.pelajaran_game(a, pel_es)
assert 'pakai "bilah", bukan "pedang"' in pg["umum"], pg["umum"]
assert os.path.isfile(P.file_pelajaran(a))
gk = P.pelajaran_baris_prompt(pg, ["春香", "春香", "無名"])
assert len(gk) == 1 and gk[0].startswith("春香: ") and "aku" in gk[0], gk
assert not P.dikoreksi(pel_es[-1]) and P.disetujui(pel_es[4])
# satu koreksi saja belum jadi aturan
assert not P.hitung_pelajaran(pel_es[:1])["tokoh"].get("春香", {}).get("catatan")

# ---------- 4. model per baris ----------
pel_es[0]["model"] = pel_es[1]["model"] = "gemini-2.5-flash"
pel_es[4]["model"] = "gemini-2.5-flash"
pel_es[5]["model"] = "llama-3.3-70b"
for i in range(3):
    pel_es.append({"original": f"z{i}", "translation": f"Baris {i}", "kind": "dialog", "model": "llama-3.3-70b"})
mm = P.mutu_model(a, pel_es)
g = {x["model"]: x for x in mm["game"]}
assert g["gemini-2.5-flash"]["baris"] == 3 and g["gemini-2.5-flash"]["dikoreksi"] == 2 and g["gemini-2.5-flash"]["benar"] == 1, g
assert g["llama-3.3-70b"]["baris"] == 4 and g["llama-3.3-70b"]["persen"] == 25, g
assert P.nama_model("Gemini 1:gemini-2.5-flash") == "gemini-2.5-flash"
P.sinkron_pelajaran(a, pel_es)
gl = P.baca_json(P.FILE_PELAJARAN_GLOBAL)
assert gl["model"]["Petualangan"]["llama-3.3-70b"][0] == 4 and "pedang|bilah" in gl["ganti"]["Petualangan"]
c = proyek("Catatan")
semua = {x["model"]: x for x in P.mutu_model(c, [{"original": "q", "translation": "w", "model": "llama-3.3-70b"}])["semua"]}
assert semua["llama-3.3-70b"]["baris"] == 5, semua
# pelajaran umum dari game lain ikut terbawa ke game baru
assert 'pakai "bilah", bukan "pedang"' in P.pelajaran_game(c, [], simpan=False)["umum"]
e = {"original": "a", "translation": "b", "sumber": "ai", "model": "m"}
P._lepas_meta(e)
assert "model" not in e

# ---------- 3. warisan seri ----------
P.tulis_ringkasan(a, "CERITA: petualangan", [("春香", "Haruka", "perempuan | aku-kamu, ceria"), ("健太", "Kenta", "laki-laki | gue-lo")])
seq = proyek("Petualangan 2")
es2 = [{"original": "行こう！", "kind": "dialog", "pembicara": "春香", "translation": ""},
       {"original": "おう", "kind": "dialog", "pembicara": "健太", "translation": ""},
       {"original": "誰？", "kind": "dialog", "pembicara": "新人", "translation": ""}]
P.tulis_ringkasan(seq, "CERITA: lanjutan", [("春香", "Haruka-chan", ""), ("新人", "Shinjin", "")])
lain = P.profil_game_lain(seq, es2)
assert lain and lain[0]["nama"] == "Petualangan" and lain[0]["mirip"] and lain[0]["sama"] == 2, lain
hh = P.profil_ambil(seq, "Petualangan", es2)
assert hh == {"tokoh": 2, "pelajaran": 2}, hh      # 春香 dan 健太 (新人 tidak ada di game itu)
tk = {x[0]: x for x in P.baca_ringkasan(seq)[1]}
assert tk["春香"][1] == "Haruka-chan", "isian game ini tidak ditimpa"
assert "aku-kamu" in tk["春香"][2] and tk["健太"][1] == "Kenta" and "新人" in tk
pg2 = P.pelajaran_game(seq, es2, simpan=False)
assert pg2["tokoh"]["春香"]["dari"] == "Petualangan" and 'pakai "aku", bukan "saya"' in pg2["tokoh"]["春香"]["catatan"]
prof = {x["asli"]: x for x in P.profil_tokoh_data(seq)["tokoh"]}
assert prof["春香"]["pelajaran"] and prof["春香"]["pelajaran_dari"] == "Petualangan"
# otomatis untuk game baru satu seri: profil dari game sebelumnya menang (nama tokoh sama di seluruh seri)
seq3 = proyek("Petualangan 3")
P.tulis_ringkasan(seq3, "CERITA: tiga", [("春香", "Haruka-san", "")])
so = P.seri_otomatis(seq3, es2)
assert so and so[0] in ("Petualangan", "Petualangan 2"), so
nama_seri = {x[0]: x for x in P.baca_ringkasan(P.Proyek(os.path.join(R, so[0])))[1]}["春香"][1]
assert {x[0]: x for x in P.baca_ringkasan(seq3)[1]}["春香"][1] == nama_seri != "Haruka-san"
assert P.seri_otomatis(proyek("Beda Sekali"), es2) is None
# gabungan untuk layar Istilah
sg = P.seri_game_lain(seq)
assert sg[0]["nama"] in ("Petualangan", "Petualangan 3") and sg[0]["tokoh"] >= 1, sg
try:
    P.seri_ambil(seq, "../x")
    raise AssertionError("nama game tidak sah harus ditolak")
except ValueError:
    pass
print("LULUS tes_belajar")
