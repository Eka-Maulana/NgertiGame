"""Uji letak kode game di dalam kalimat (letak_kode.py): kode tepi tidak dikirim ke AI, kode yang salah tempat dibetulkan tanpa AI, yang sudah
benar tidak disentuh, dan proses Terjemahkan/Poles/QC/Cek mutu memakainya. AI tiruan, tanpa internet.
Pakai: python tests/tes_letak_kode.py <folder_kerja>"""
import contextlib
import io
import json
import os
import re
import shutil
import sys
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D)); sys.path.insert(0, D)
sys.argv = sys.argv[:1]
import penerjemah as P
import sim_kode as K
P.muat_pengaturan()
MV = P.KODE_RPGM

# 1. contoh nyata: "\t\<" di tiap baris, AI melewatkan kode baris nama lalu menomori ulang
NM = "\\t\\<Gacha Man:\n"
contoh = [
    (NM + "\\t\\<I'll give you my \\C[14]treasure\\C[0]!", "Gacha Man:\n\\t\\<Akan kuberi \\tharta karun\\< milikku!\\C[14]\\C[0]",
     NM + "\\t\\<Akan kuberi \\C[14]harta karun\\C[0] milikku!"),
    (NM + "\\t\\<I'll be here at \\C[14]night\\C[0].", "Gacha Man:\n\\t\\<Aku akan berada di sini pada \\tmalam hari\\<.\\C[14]\\C[0]",
     NM + "\\t\\<Aku akan berada di sini pada \\C[14]malam hari\\C[0]."),
    (NM + "\\t\\<I'm \\C[14]Gacha Man\\C[0]!\\.\n\\t\\<The number 1 fan!", "Gacha Man:\n\\t\\<Aku adalah \\tGacha Man\\<!\\C[14]\n\\C[0]\\.Penggemar nomor 1!\\t\\<",
     NM + "\\t\\<Aku adalah \\C[14]Gacha Man\\C[0]!\\.\n\\t\\<Penggemar nomor 1!"),
]
for o, t, benar in contoh:
    assert P.nilai_letak(o, t, MV), t
    h, st = P.betulkan_letak(o, t, MV)
    assert (h, st) == (benar, "betul"), (h, st)
    assert P.betulkan_letak(o, benar, MV) == (benar, ""), "yang sudah benar tidak disentuh"
print("  ok: tiga contoh dari game nyata pulih tanpa AI")

# 2. yang dilihat AI: tanpa kode tepi, warna sebagai pasangan
m, d = P.topeng_ai(contoh[0][0], MV)
assert P.ke_tanda(m, d) == "Gacha Man:\nI'll give you my <1>treasure</1>!", P.ke_tanda(m, d)
assert P.pulihkan(P.dari_tanda("Gacha Man:\nAkan kuberi <1>harta karun</1> milikku!", d), d) == (contoh[0][2], True)
assert P.pulihkan(P.dari_tanda("Gacha Man: Akan kuberi < 1 >harta karun</ 1> milikku!", d), d)[0] == contoh[0][2], "baris yang disatukan AI dibelah lagi"
m, d = P.topeng_ai("\\N[1], take \\V[2] coins.\\| Now!", MV)
assert P.ke_tanda(m, d) == "{1}, take {2} coins. Now!", P.ke_tanda(m, d)
assert P.pulihkan("{1}, ambil {2} koin. Sekarang!", d) == ("\\N[1], ambil \\V[2] koin.\\| Sekarang!", True)
t = P.lengkapi_kode(P.dari_tanda("Gacha Man:\nAkan kuberi <1>harta karun milikku!", P.topeng_ai(contoh[0][0], MV)[1]), P.topeng_ai(contoh[0][0], MV)[1])
assert t and P.tag_sama(contoh[0][0], P.pulihkan(t, P.topeng_ai(contoh[0][0], MV)[1])[0], MV), t
assert P.lengkapi_kode("ambil {2} koin", d) is None, "nama yang hilang tidak boleh ditebak"
print("  ok: kode tepi & jeda dipasang aplikasi, pasangan warna dikirim sebagai <1>..</1>")

# 3. semua pola engine, kesulitan bertingkat: kunci jawaban tidak pernah dianggap salah atau diubah; batas mutu dijaga
for t_ in K.TINGKAT:
    for e in K.E:
        pola = getattr(P, K.E[e][0])
        for u in range(4):
            for k, (o, tl) in enumerate(K.KALIMAT[K.TINGKAT[t_][0]]):
                kn = f"tes{t_}{e}{u}{k}"
                a, b = K.hias(o, e, kn, K.TINGKAT[t_][2]), K.hias(tl, e, kn, K.TINGKAT[t_][2])
                assert not P.nilai_letak(a, b, pola), (e, P.nilai_letak(a, b, pola), a, b)
                assert P.betulkan_letak(a, b, pola) == (b, ""), (e, a, b, P.betulkan_letak(a, b, pola))
BATAS = {1: (95, 1), 2: (95, 1), 3: (92, 3), 4: (86, 7), 5: (58, 27), 6: (33, 43)}       # (TEPAT minimal %, SALAH maksimal %); dulu T4 54/37
for t_, (min_t, maks_s) in BATAS.items():
    c = {"TEPAT": 0, "SALAH": 0, "GAGAL": 0, "n": 0}
    for e in K.E:
        h = K.jalankan(t_, e, 5)[0]
        for k in ("TEPAT", "SALAH", "GAGAL"):
            c[k] += h[k]
        c["n"] += sum(h.values())
    tp, sl = 100 * c["TEPAT"] / c["n"], 100 * (c["SALAH"] + c["GAGAL"]) / c["n"]
    assert tp >= min_t and sl <= maks_s, (t_, tp, sl)
    print(f"  ok: tingkat {t_}: tepat {tp:.1f}%, mengganggu {sl:.1f}% ({c['n']} kalimat, {len(K.E)} engine)")
for t_ in (1, 2, 3):
    for e in K.E:
        a, b, rusak, c = K.terjemahan_lama(t_, e, 5)
        assert not rusak and b["TEPAT"] >= a["TEPAT"], (t_, e, a, b, c)
print("  ok: terjemahan lama dirapikan tanpa AI; yang sudah benar tidak berubah")

# 4. lewat proses sungguhan: Terjemahkan dengan AI yang salah menaruh tanda
g = os.path.join(R, "game"); os.makedirs(os.path.join(g, "www", "data")); os.makedirs(os.path.join(g, "www", "js"))
DIALOG = [["\\t\\<Gacha Man:", "\\t\\<I'll give you my \\C[14]treasure\\C[0]!"],
          ["\\t\\<Gacha Man:", "\\t\\<I'll be here at \\C[14]night\\C[0]."],
          ["\\t\\<Gacha Man:", "\\t\\<Do you want the \\C[14]gacha items\\C[0], \\N[1]?\\!"],
          ["\\t\\<Gacha Man:", "\\t\\<Come back in the \\C[2]morning\\C[0] with \\V[3] coins."]]
ID = {"I'll give you my": "Akan kuberi <1>harta karun</1> milikku!", "I'll be here": "Aku akan di sini pada <1>malam hari</1>.",
      "Do you want": "Apa kamu mau <1>barang gacha</1> itu, {2}?", "Come back": "Kembalilah <1>pagi-pagi</1> dengan {2} koin."}


def peta(isi):
    daftar = []
    for dlg in isi:
        daftar.append({"code": 101, "indent": 0, "parameters": ["", 0, 0, 2]})
        daftar += [{"code": 401, "indent": 0, "parameters": [x]} for x in dlg]
    daftar.append({"code": 0, "indent": 0, "parameters": []})
    return {"displayName": "", "events": [None, {"id": 1, "name": "EV1", "note": "", "pages": [{"list": daftar}]}]}


def tulis(n, x):
    json.dump(x, open(os.path.join(g, "www", "data", n), "w", encoding="utf-8"), ensure_ascii=False)


tulis("Map001.json", peta(DIALOG))
tulis("System.json", {"gameTitle": "Uji", "terms": {"basic": [], "commands": [], "params": [], "messages": {}}, "elements": [], "skillTypes": [], "weaponTypes": [], "armorTypes": [], "equipTypes": [], "switches": [], "variables": []})
open(os.path.join(g, "www", "index.html"), "w").write("<html></html>")
open(os.path.join(g, "www", "js", "rpg_core.js"), "w").write("//")
dikirim, ke = [], {}


def ai(prompt, sistem=None, **kw):
    """Percobaan pertama: tanda ditumpuk di ujung / dipindah ke kata lain; sesudah ditegur: benar."""
    if "TERJEMAHKAN:\n" not in prompt:
        return "-", "Uji:tiruan", "OK"
    out = []
    for b in prompt.split("TERJEMAHKAN:\n")[-1].splitlines():
        i, _, t = b.partition("|")
        if not i.strip().isdigit():
            continue
        dikirim.append(t)
        h = next((v for k, v in ID.items() if k in t), None)
        if h is None:
            out.append(f"{i}|TL {t}")
            continue
        ke[t] = ke.get(t, 0) + 1
        if ke[t] == 1 and "Come back" in t:
            h = "Kembalilah pagi-pagi dengan {2} koin.<1></1>"
        out.append(f"{i}|Gacha Man:<BR>{h}")
    return "\n".join(out), "Uji:tiruan", "OK"


P.panggil_ai = ai
P.SET.update(bahasa_sumber="Inggris", cek_kualitas="mati", mode_mesin="ai")
pr = P.siapkan_game(g)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.aksi_ekstrak(pr)
    P.terjemah(pr)
es = P.muat_entries(pr)["entries"]
tl = {re.sub(r"\\[A-Za-z<]+(\[\d+\])?", "", e["original"]).split("\n")[-1][:12]: e for e in es if "Gacha Man" in e["original"]}
assert len(tl) == 4, [e["original"] for e in es]
harap = {"I'll give you": "\\t\\<Akan kuberi \\C[14]harta karun\\C[0] milikku!", "I'll be here": "\\t\\<Aku akan di sini pada \\C[14]malam hari\\C[0].",
         "Do you want": "\\t\\<Apa kamu mau \\C[14]barang gacha\\C[0] itu, \\N[1]?\\!", "Come back": "\\t\\<Kembalilah \\C[2]pagi-pagi\\C[0] dengan \\V[3] koin."}
for e in tl.values():
    k = next(v for k, v in harap.items() if k.split()[0] + " " + k.split()[1] in e["original"])
    assert e["translation"] == "\\t\\<Gacha Man:\n" + k, (e["original"], e["translation"], buf.getvalue()[-1500:])
assert not any("\\t" in t or "\\<" in t or "\\C" in t for t in dikirim) and any("<1>treasure</1>" in t for t in dikirim), dikirim
assert sum("Come back" in t for t in dikirim) == 2 and sum("give you" in t for t in dikirim) == 1, "hanya yang salah letak yang ditanya lagi"
print("  ok: Terjemahkan: kode utuh di tempat yang benar, hanya satu baris ditanya ulang")

# 5. game dari aplikasi lama: dirapikan sekali tanpa AI, suntingan sendiri tidak disentuh, riwayat tersimpan
data = P.muat_entries(pr); es = data["entries"]
rusak = {"I'll give you": "Gacha Man:\n\\t\\<Akan kuberi \\tharta karun\\< milikku!\\C[14]\\C[0]", "I'll be here": "Gacha Man:\n\\t\\<Aku di sini \\tmalam hari\\<.\\C[14]\\C[0]"}
for e in es:
    for k, v in rusak.items():
        if k.split()[1] + " " + k.split()[2] in e["original"]:
            e["translation"] = v
            if "here" in k:
                e["sumber"] = "manual"
P.simpan_teks(pr, data)
n_ai = len(dikirim)
with contextlib.redirect_stdout(buf):
    d = P.rapikan_terjemahan_lama(pr, paksa=True)
es = P.muat_entries(pr)["entries"]
a = next(e for e in es if "give you" in e["original"]); b = next(e for e in es if "be here" in e["original"])
assert a["translation"] == "\\t\\<Gacha Man:\n\\t\\<Akan kuberi \\C[14]harta karun\\C[0] milikku!", a
assert a["riwayat"][0]["t"] == rusak["I'll give you"] and "\\tmalam" in b["translation"], (a, b)
assert d["letak"] == 1 and len(dikirim) == n_ai, d
print("  ok: terjemahan lama dibetulkan tanpa AI, suntingan sendiri dibiarkan, versi lama ada di riwayat")

# 6. Cek mutu melaporkan yang tidak bisa dipastikan; Poles yang memindahkan warna ditolak
o = "Bring the \\C[2]old map\\C[0] to the tower."
assert "letak_kode" in P.cek_mutu({"original": o, "translation": "Bawa peta tua ke menara.\\C[2]\\C[0]", "kind": "dialog"}, (), MV)
assert "letak_kode" not in P.cek_mutu({"original": o, "translation": "Bawa \\C[2]peta tua\\C[0] ke menara.", "kind": "dialog"}, (), MV)
assert "letak_kode" in P.JUDUL_MUTU and "letak_kode" in P.KAT_ULANG
lama = {0: "Bawalah \\C[2]peta tua\\C[0] ke menara."}
saring = lambda t: P.saring_poles([{"id": 0, "teks": t, "jenis": "janggal"}], lama, MV, {0: o})
assert not saring("Bawa peta tua itu ke menara.\\C[2]\\C[0]"), "Poles tidak boleh melepas warna dari katanya"
assert saring("Bawa \\C[2]peta tua\\C[0] itu ke menara.")[0][0] == "Bawa \\C[2]peta tua\\C[0] itu ke menara."
print("  ok: Cek mutu menandai kode salah tempat, Poles tidak bisa merusaknya")
print("LULUS")
