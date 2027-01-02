"""Uji 'Isi profil dengan AI' (analisis_awal.py isi_profil_ai): beberapa pembicara sekaligus dalam satu permintaan, hasil tidak
disimpan sendiri, ejaan yang dikunci dipakai, satu tokoh yang ditolak tidak menggagalkan yang lain. AI tiruan, tanpa internet.
Pakai: python tests/tes_profil_ai.py <folder_kerja>"""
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
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.argv = sys.argv[:1]
import penerjemah as P
P.muat_pengaturan()

g = os.path.join(R, "game"); os.makedirs(os.path.join(g, "www", "data")); os.makedirs(os.path.join(g, "www", "js"))
NAMA = ["Everyone", "Kaede Sato", "Yumi", "Grandma", "Vendor", "Rei"] + [f"Villager {k}" for k in range(40)]
daftar = []
for n in NAMA:
    for k in range(8 if n != "Rei" else 2):
        daftar += [{"code": 101, "indent": 0, "parameters": ["", 0, 0, 2]}, {"code": 401, "indent": 0, "parameters": [f"\\C[6]{n}\\C[0]:"]},
                   {"code": 401, "indent": 0, "parameters": [f"This is line number {k} that {n} says today."]}]
daftar.append({"code": 0, "indent": 0, "parameters": []})
tulis = lambda n, x: json.dump(x, open(os.path.join(g, "www", "data", n), "w", encoding="utf-8"))
tulis("Map001.json", {"displayName": "", "events": [None, {"id": 1, "name": "EV1", "note": "", "pages": [{"list": daftar}]}]})
tulis("System.json", {"gameTitle": "Uji", "terms": {"basic": [], "commands": [], "params": [], "messages": {}}, "elements": [], "skillTypes": [], "weaponTypes": [], "armorTypes": [], "equipTypes": [], "switches": [], "variables": []})
open(os.path.join(g, "www", "index.html"), "w").write("<html></html>")
open(os.path.join(g, "www", "js", "rpg_core.js"), "w").write("//")
pr = P.siapkan_game(g)
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_ekstrak(pr)
data = P.muat_entries(pr)
for e in data["entries"]:                       # pembicara ditetapkan di sini: yang diuji pengisian profilnya
    e["pembicara"] = next((n for n in sorted(NAMA, key=len, reverse=True) if f"that {n} says" in e["original"]), "")
P.simpan_teks(pr, data)
d = P.profil_tokoh_data(pr)
assert {p["nama"] for p in d["pembicara"]} == set(NAMA), d["pembicara"]
assert [p["nama"] for p in d["pembicara"] if p.get("umum")] == ["Everyone"]
for n, u in (("???", 1), ("？？？", 1), ("全員", 1), ("Narrator", 1), ("Alice", 0), ("Everette", 0), ("みんなの母", 0), ("Allen", 0)):
    assert P.pembicara_umum(n) == bool(u), n
print("  ok: semua pembicara terdaftar; 'Everyone'/'???'/narator ditandai bukan satu tokoh")

minta, mode = [], ["ok"]


def ai(prompt, sistem=None, **kw):
    minta.append(prompt)
    if mode[0] == "habis" or (mode[0] == "habis2" and len(minta) > 1):
        return None, "", "HABIS"
    if mode[0] == "blok" and ". Vendor\n" in prompt:
        return None, "", "BLOK"
    out = ["Berikut profilnya:"]
    for no, n in re.findall(r"^(\d+)\. (.+)$", prompt, re.M):
        if n == "Yumi" and len(minta) == 1 and mode[0] == "ok":
            continue                            # terlewat di jawaban pertama: ditanyakan sekali lagi
        out.append({"Kaede Sato": f"{no} | = | perempuan | aku-kamu, lembut, sopan", "Grandma": f"**{no}** | Nenek | female | aku-kamu, hangat |",
                    "Vendor": f"{no}. | Vendor -> Penjual | ? | saya-Anda, ramah", "Rei": f"{no} | Rei | ? | ?"}.get(n, f"{no} | {n} | laki-laki | gue-lo, santai"))
    return "\n".join(out), "Uji:tiruan", "OK"


P.panggil_ai = ai
r = P.isi_profil_ai(pr, ["Kaede Sato", "Grandma", "Yumi", "Vendor", "Rei", "Kaede Sato", "Tidak Ada"])
h = {x["asli"]: x for x in r["hasil"]}
assert len(minta) == 2 and "Yumi" in minta[1] and "Grandma" not in minta[1], len(minta)
assert r["gagal"] == ["Tidak Ada"] and list(h) == ["Kaede Sato", "Grandma", "Yumi", "Vendor", "Rei"], r
assert h["Kaede Sato"]["tetap"] and h["Kaede Sato"]["gender"] == "perempuan" and h["Kaede Sato"]["gaya"] == "aku-kamu, lembut, sopan", h["Kaede Sato"]
assert (h["Grandma"]["latin"], h["Grandma"]["gender"], h["Grandma"]["gaya"]) == ("Nenek", "perempuan", "aku-kamu, hangat"), h["Grandma"]
assert (h["Vendor"]["latin"], h["Vendor"]["gender"]) == ("Penjual", ""), h["Vendor"]
assert h["Rei"]["gaya"] == "" and h["Rei"]["n"] == 2
assert minta[0].count("   - ") == 6 * 4 + 2 and "\\C" not in minta[0] and "   - Kaede" not in minta[0], minta[0][:900]
assert not P.baca_ringkasan(pr)[1], "belum disimpan sebelum diperiksa pengguna"
print("  ok: beberapa tokoh dalam satu permintaan, yang terlewat ditanya lagi, nama ganda dibuang, tidak menyimpan sendiri")

minta.clear()
r = P.isi_profil_ai(pr, NAMA)
assert len(minta) == 3 and len(r["hasil"]) == len(NAMA) and not r["gagal"], (len(minta), r["gagal"])
print(f"  ok: {len(NAMA)} tokoh = {len(minta)} permintaan (30 per permintaan + 1 yang terlewat)")

minta.clear(); mode[0] = "blok"
r = P.isi_profil_ai(pr, ["Yumi", "Vendor", "Grandma", "Rei"])
assert r["gagal"] == ["Vendor"] and r["sebab"] == "ditolak AI" and len(r["hasil"]) == 3, r
minta.clear(); mode[0] = "habis2"
r = P.isi_profil_ai(pr, NAMA)
assert len(r["hasil"]) == 30 and len(r["gagal"]) == len(NAMA) - 30 and "kuota" in r["sebab"], (len(r["hasil"]), r["sebab"])
mode[0] = "habis"
for nama, psn in ((["Yumi"], "kuota"), ([], "Pilih dulu")):
    try:
        P.isi_profil_ai(pr, nama)
        raise AssertionError("harus gagal dengan pesan jelas")
    except (RuntimeError, ValueError) as ex:
        assert psn in str(ex), ex
print("  ok: yang ditolak AI dilewati, kuota habis di tengah jalan: yang sudah terisi tetap dikembalikan")

# disimpan lalu dipakai saat menerjemahkan; ejaan yang dikunci pengguna menang dari tebakan AI
mode[0] = "x"; minta.clear()
with open(P.file_istilah(pr), "w", encoding="utf-8") as f:
    f.write("Vendor = Abang Warung\n")
r = P.isi_profil_ai(pr, ["Vendor", "Grandma"])
assert r["hasil"][0]["latin"] == "Abang Warung" and "Vendor = Abang Warung" in minta[0], r["hasil"][0]
P.profil_tokoh_simpan(pr, None, r["hasil"])
t = P.baca_ringkasan(pr)[1]
assert ("Grandma", "Nenek", "perempuan | aku-kamu, hangat") in t, t
assert P.tokoh_relevan("Grandma: hello", t) == ["Grandma -> Nenek | perempuan | aku-kamu, hangat"], P.tokoh_relevan("Grandma: hello", t)
d = P.profil_tokoh_data(pr)
assert next(p for p in d["pembicara"] if p["nama"] == "Grandma")["ada"]
print("  ok: setelah disimpan, profil ikut dikirim ke AI saat menerjemahkan; ejaan yang kamu kunci tetap dipakai")
print("LULUS tes_profil_ai")
