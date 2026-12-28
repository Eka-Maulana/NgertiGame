"""Uji baris bersambung (satu kalimat yang dipecah game ke beberapa string): deteksi per engine/struktur dan isi prompt AI
(panggil_ai diganti tiruan). Pakai: python tests/tes_paragraf.py <folder_sampel buat_sampel.py>"""
import os, sys, re, io, json, contextlib
R = os.path.abspath(sys.argv[1])
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
P.SET["analisis_awal"] = "mati"


def e(path, teks, pem=None, f="a", kind="dialog"):
    x = P.entri(f, path, teks, kind)
    if pem:
        x["pembicara"] = pem
    return x


def t(*j):
    return "t/" + json.dumps(list(j))


# Unity MonoBehaviour: elemen daftar yang berurutan = bersebelahan; indeks loncat / daftar lain = tidak
es = [e(t("lines", 0), "今日は学校に行って"), e(t("lines", 1), "友達に会った。"), e(t("lines", 2), "楽しかった"),
      e(t("lines", 4), "でも疲れた"), e(t("other", 5), "それから"), e(t("lines", 6), "「ねえ"), e(t("lines", 7), "「何？」"),
      e(t("lines", 8), "I was walking"), e(t("lines", 9), "Down the street.")]
assert P.peta_lanjut(es, "UNITY") == {1, 8}, P.peta_lanjut(es, "UNITY")
# TextAsset baris: baris kosong di antaranya = paragraf baru, walau tanda bahasanya kuat
es = [e("l/5/0", "彼は言った、"), e("l/6/0", "もう帰ろう。"), e("l/8/0", "翌朝、"), e("l/10/0", "雨だった。")]
assert P.peta_lanjut(es, "UNITY") == {1}, P.peta_lanjut(es, "UNITY")
# pindai biner: hanya string yang benar-benar bersebelahan di berkas
a = "長い一日が"
o2 = 100 + 4 + len(a.encode()) + (4 - len(a.encode()) % 4) % 4
es = [e("b/100", a), e(f"b/{o2}", "終わった。"), e(f"b/{o2 + 40}", "次の日"), e(f"b/{o2 + 400}", "朝になった")]
assert P.peta_lanjut(es, "UNITY") == {1}, P.peta_lanjut(es, "UNITY")
# engine lain tanpa struktur: hanya tanda kuat (kurung belum ditutup, koma, kalimat Latin berlanjut huruf kecil)
es = [e("S1", "「ねえ、", "Ai"), e("S2", "聞いてる？」"), e("S3", "そうだね"), e("S4", "行こう"),
      e("S5", "Well, if you want"), e("S6", "we can go later."), e("S7", "Wait,", "Ai"), e("S8", "no.", "Bo"),
      e("S9", "まず、", f="b"), e("S10", "次に"), e("S11", "ボタン、", kind="ui"), e("S12", "決定")]
assert P.peta_lanjut(es, "CATSYSTEM2") == {1, 5}, P.peta_lanjut(es, "CATSYSTEM2")
# engine per kotak pesan: hanya kalimat yang jelas diteruskan ke kotak berikut (pembicara sama; kotak tanpa kana yang
# tidak ditutup tanda kalimat, atau berakhir koma/partikel sambung). Kurung 「 yang dibuka tokoh lain, ucapan Jepang
# santai tanpa 。 (そうだね / 行こう) tidak.
assert P.peta_lanjut(es, "MV") == {5} and P.peta_lanjut(es, "TYRANO") == {5} and P.peta_lanjut(es, "KIRIKIRI") == {5}
assert P.rantai_lanjut([3, 4, 5, 7, 8, 10], {4, 5, 8, 9}) == [[3, 4, 5], [7, 8]]
print("  ok: deteksi baris bersambung (Unity daftar/baris/biner, engine lain, engine per pesan)")

# prompt nyata: game sampel GameMaker, entri diganti potongan kalimat
prompt = []
def tiruan(p, sistem=None, **kw):
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"
    prompt.append(p)
    out = []
    for b in p.split("TERJEMAHKAN:\n", 1)[1].splitlines():
        i, _t = b.split("|", 1)
        out.append(i + "|potongan " + i)
    return "\n".join(out), "tiruan", "OK"
P.panggil_ai = tiruan
d = os.path.join(R, "GmGame")
with contextlib.redirect_stdout(io.StringIO()):
    pr = P.siapkan_game(d)
    assert P.ada_teks(pr) or P.aksi_ekstrak(pr)
data = P.muat_entries(pr)
f = data["entries"][0]["file"]
data["entries"] = [e("S1", "扉を開けて、", f=f), e("S2", "暗い部屋に入った。", f=f), e("S3", "誰もいない。", f=f),
                   e("S4", "扉を開けて、", f=f), e("S5", "外に出た。", f=f), e("S6", "誰もいない。", f=f)]
P.simpan_teks(pr, data)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.terjemah(pr)
assert prompt, buf.getvalue()[-800:]
semua = "\n".join(prompt)
assert "BARIS BERSAMBUNG" in semua and "ID 0 + 1 adalah SATU kalimat" in semua and "ID 3 + 4 adalah SATU kalimat" in semua, semua[:1500]
assert "Bersambung" in buf.getvalue(), buf.getvalue()[-800:]
data = P.muat_entries(pr)
tl = [x["translation"] for x in data["entries"]]
assert tl[0] == "potongan 0" and tl[3] == "potongan 3", tl           # potongan sama di kalimat lain: diterjemahkan sendiri
assert tl[5] == tl[2], tl                                           # kalimat utuh yang sama tetap dipakai ulang
print("  ok: prompt AI menandai baris bersambung; potongan kembar tidak digabung")
# adegan sensitif: satu ID dijawab [LEWATI] -> batch berikutnya di adegan itu dikirim kecil, kalimatnya ke Google/DeepL
ukuran, mesin_isi = [], []
def tiruan_tolak(p, sistem=None, **kw):
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"
    baris = [b for b in p.split("TERJEMAHKAN:\n", 1)[1].splitlines() if "|" in b]
    ukuran.append(len(baris))
    return "\n".join(b.split("|", 1)[0] + ("|[LEWATI]" if "禁" in b else "|kalimat " + b.split("|", 1)[0]) for b in baris), "tiruan", "OK"
P.panggil_ai = tiruan_tolak
asli_isi, asli_siap = P.isi_dengan_mesin, P._tujuan_siap
P.isi_dengan_mesin = lambda pr, kind_pendek=False, hanya_asli=None: mesin_isi.append(hanya_asli) or 0
P._tujuan_siap = lambda pr: True
lama_set = {k: P.SET.get(k) for k in ("maks_baris_batch", "batch_sensitif", "mode_mesin", "mesin_saat_tolak")}
P.SET.update({"maks_baris_batch": 12, "batch_sensitif": 3, "mode_mesin": "ai", "mesin_saat_tolak": True})
data = P.muat_entries(pr)
data["entries"] = [e(f"S{k}", ("禁じられた夜だった。" if k == 1 else f"静かな日{k}番目だった。"), f=f) for k in range(30)]
P.simpan_teks(pr, data)
try:
    with contextlib.redirect_stdout(io.StringIO()):
        P.terjemah(pr)
finally:
    P.isi_dengan_mesin, P._tujuan_siap = asli_isi, asli_siap
    P.SET.update(lama_set)
assert ukuran[0] > 3 and any(n <= 3 for n in ukuran[1:]), ukuran
assert mesin_isi and "禁じられた夜だった。" in mesin_isi[0], mesin_isi
tl = [x["translation"] for x in P.muat_entries(pr)["entries"]]
assert "[LEWATI]" not in " ".join(tl) and tl[2] == "kalimat 2", tl[:4]
print("  ok: adegan sensitif: [LEWATI] tidak tersimpan, batch berikutnya dikecilkan, kalimatnya ke Google/DeepL")
print("LULUS tes_paragraf")
