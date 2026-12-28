"""Uji game Jepang dengan baris Inggris (rilis campuran, mis. RPG Maker MV): pesan sistem "%1 takes %2 damage!",
"Attack", "Obtained %1!" tidak boleh dianggap 'bahasa lain' lalu dibiarkan Inggris. Bila AI menyalinnya apa adanya,
mode Seimbang mengisinya lewat mesin dengan bahasa sumber Inggris. Tanpa internet: AI & mesin tiruan.
Pakai: python tests/tes_bahasa_campur.py <folder_kerja>"""
import os, sys, io, json, shutil, contextlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
P.SET["analisis_awal"] = "mati"
P.terapkan_mode_tl("seimbang")
P.SET["cek_kualitas"], P.SET["pengecek_awal"] = "mati", False
P.SET["bahasa_sumber"], P.SET["saring_bahasa"] = "otomatis", False

# 1. teks Latin yang tak jelas bahasanya bukan bukti "bahasa lain" (kecuali penyaringan bahasa aktif)
for t in ("Attack", "{1} takes {2} damage!", "Critical Hit!!", "Obtained {1}!"):
    assert P.deteksi_bahasa_teks(t) == "?", t
    assert not P.adalah_bahasa_lain(t, "Jepang"), t
P.SET["saring_bahasa"] = True
assert P.adalah_bahasa_lain("Attack", "Jepang")
P.SET["saring_bahasa"] = False
pola = P.re.compile(r"\\[A-Za-z]+\[\d+\]")
for o in ("Obtained %1!", "%1 wins!", "%1 takes %2 damage!"):
    assert P.perlu_ulang({"kind": "sistem", "original": o}, pola), o
assert not P.perlu_ulang({"kind": "database", "original": "Attack"}, pola)
assert P.baris_latin_di_cjk("{1} takes {2} damage!", "Jepang") and not P.baris_latin_di_cjk("「やあ」", "Jepang")
assert not P.baris_latin_di_cjk("Hello there", "Inggris")
print("  ok: teks Latin pendek tidak lagi dianggap bahasa lain; pesan %1 dihitung kalimat")

# 2. game MV tiruan: sebagian besar Jepang, pesan sistem Inggris
g = os.path.join(R, "Game")
d = os.path.join(g, "www", "data")
os.makedirs(d)
os.makedirs(os.path.join(g, "www", "js"))
open(os.path.join(g, "Game.exe"), "wb").write(b"MZ")
open(os.path.join(g, "www", "js", "rpg_core.js"), "w").write("//")
msgs = {"actorDamage": "%1 takes %2 damage!", "enemyDamage": "%1 takes %2 damage!", "obtainItem": "Obtained %1!",
        "victory": "%1 wins!", "actorNoDamage": "Did not cause any damage to %1!"}
json.dump({"gameTitle": "Uji", "equipTypes": ["", "Weapon"],
           "terms": {"basic": ["Level"], "commands": ["Fight", "Escape", "Attack"], "params": ["Max HP"],
                     "messages": msgs}}, open(os.path.join(d, "System.json"), "w"))
lst = []
for n in range(12):
    lst += [{"code": 101, "parameters": ["", 0, 0, 2]}, {"code": 401, "parameters": [f"「おはよう、ご主人様。今日も頑張ろう{n}」"]}]
json.dump([None, {"id": 1, "name": "a", "list": lst + [{"code": 0, "parameters": []}]}],
          open(os.path.join(d, "CommonEvents.json"), "w"))
for f in ("Actors", "Items", "Weapons", "Armors", "Enemies", "States", "Classes", "Skills", "Troops", "MapInfos",
          "Animations", "Tilesets"):
    json.dump([None], open(os.path.join(d, f + ".json"), "w"))

dikirim, mesin = [], []
salin = {"aktif": True}


def ai(p, sistem=None, **kw):
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"
    out = []
    for b in p.split("TERJEMAHKAN:\n", 1)[1].splitlines():
        if "|" not in b:
            continue
        i, t = b.split("|", 1)
        dikirim.append(t)
        jp = P.JP.search(t)
        out.append(i + "|" + ("Selamat pagi, Tuan." if jp else (t if salin["aktif"] else "ID " + t)))
    return "\n".join(out), "tiruan", "OK"


def mesin_palsu(kirim, m, sumber, konteks=""):
    mesin.append((sumber, list(kirim)))
    return [k if sumber == "Jepang" else "MESIN " + k for k in kirim]   # "dari Jepang": kalimat Inggris kembali apa adanya


P.panggil_ai = ai
P.mesin_terjemah = mesin_palsu
P.mesin_dipilih = lambda: "google"
pr = P.siapkan_game(g)
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_ekstrak(pr)
    open(os.path.join(pr.kerja, "istilah.txt"), "w", encoding="utf-8").write("Escape = =\n")
    P.terjemah(pr)
es = {e["path"]: e for e in P.muat_entries(pr)["entries"]}
for k in ("actorDamage", "enemyDamage", "obtainItem", "victory", "actorNoDamage"):
    e = es["terms/messages/" + k]
    assert e["translation"].startswith("MESIN "), (k, e)
    assert not e.get("lain"), e
assert es["terms/commands/1"]["translation"] == "Escape", "istilah 'tetap' tetap dibiarkan"
assert any(s == "Inggris" and any("takes" in t for t in ts) for s, ts in mesin), mesin
assert not any(e.get("lain") for e in es.values()), [p for p, e in es.items() if e.get("lain")]
print("  ok: AI menyalin pesan Inggris -> diisi mesin dengan sumber Inggris; tidak ada yang ditandai 'bahasa lain'")

# 3. proyek lama: tanda 'bahasa lain' keliru pada teks pendek dilepas dan dikirim lagi ke AI
data = P.muat_teks(pr)
for e in data["entries"]:
    if e["path"].startswith("terms/messages/") or e["path"] == "terms/commands/2":
        e["translation"], e["lain"], e["sumber"] = e["original"], True, "ai"
        e.pop("salin_ai", None)
P.simpan_teks(pr, data)
salin["aktif"], dikirim[:] = False, []
with contextlib.redirect_stdout(io.StringIO()):
    P.terjemah(pr)
es = {e["path"]: e for e in P.muat_entries(pr)["entries"]}
assert es["terms/commands/2"].get("tl_ai") == "ID Attack" or es["terms/commands/2"]["translation"] == "ID Attack", es["terms/commands/2"]
assert es["terms/messages/victory"]["translation"] == "ID %1 wins!", es["terms/messages/victory"]
assert "Attack" in dikirim and not any(e.get("lain") for e in es.values())
print("  ok: tanda lama yang keliru dilepas, teksnya diterjemahkan lagi")
# 4. istilah berhuruf besar hanya cocok bila ditulis berhuruf besar: kata biasa di kalimat tidak dipaksa
ist = [("Escape", "Escape"), ("Attack", "Serangan"), ("kun", "kun")]
assert P.istilah_cocok("Escape", "Escape") and not P.istilah_cocok("Escape", "Ria wanted to escape.")
assert P.istilah_cocok("Escape", "ESCAPE!") and P.istilah_cocok("kun", "Taro-kun")
assert not P.istilah_relevan("Ria wanted to escape from the attack.", ist)
assert P.cek_selaras_batch({1: ("Ria wanted to escape.", "Ria ingin kabur.")}, ist) == {}
assert P.cek_selaras_batch({1: ("Use Escape now.", "Pakai Kabur sekarang.")}, ist), "istilah tetap berhuruf besar tetap dijaga"
assert P.kunci_istilah("Ria wanted to escape. Escape!", [], ist) == "Ria wanted to escape. {1}!"
print("  ok: istilah 'Escape = =' tidak lagi memaksa kata biasa 'escape' tetap Inggris")

# 5. mode Seimbang: kalimat dialog kembar tidak lagi diisi mesin sebelum AI (konteks & kata ganti dari AI)
assert P.MODE_TL["seimbang"]["mode_mesin"] == "cadangan"
d5 = os.path.join(R, "Game5", "www", "data")
shutil.copytree(os.path.join(R, "Game"), os.path.join(R, "Game5"), ignore=shutil.ignore_patterns("_*"))
ce = [None, {"id": 1, "name": "a", "list": [{"code": 101, "parameters": ["", 0, 0, 2]},
                                           {"code": 401, "parameters": ["「はい」"]},
                                           {"code": 101, "parameters": ["", 0, 0, 2]},
                                           {"code": 401, "parameters": ["「はい」"]}, {"code": 0, "parameters": []}]}]
json.dump(ce, open(os.path.join(d5, "CommonEvents.json"), "w"))
mesin[:] = []
salin["aktif"] = False
pr5 = P.siapkan_game(os.path.join(R, "Game5"))
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_ekstrak(pr5)
    P.terjemah(pr5)
assert not any("「はい」" in t for _s, ts in mesin for t in ts), mesin
print("  ok: dialog kembar diterjemahkan AI, bukan draf Google/DeepL")

# 6. terjemahan ulang cek kualitas dipakai juga oleh salinannya; kotak nama yang hilang dipulihkan
es6 = [{"original": "「はい」", "pembicara": "Ria", "translation": "Ya, Tuan."},
       {"original": "「はい」", "pembicara": "Ria", "translation": "Baik."},
       {"original": "「はい」", "pembicara": "Aru", "translation": "Baik."},
       {"original": "「はい」", "pembicara": "Ria", "translation": "Baik.", "sumber": "manual"}]
assert P.samakan_kembar(es6, {0: "Baik."}) == 1
assert es6[1]["translation"] == "Ya, Tuan." and es6[2]["translation"] == "Baik." and es6[3]["translation"] == "Baik."
es7 = [{"original": "【Ria】\n“......Ah......Umm”", "translation": "......Ah......Umm"}]
assert P.jaga_kotak_nama(es7) == 1 and es7[0]["translation"] == "【Ria】\n“......Ah......Umm”", es7
# kotak nama yang sudah diterjemahkan tidak ditempeli kotak asli lagi (dulu: '【少女】\n「【Gadis】\n「…」」')
es7b = [{"original": "【少女】\n「……あの……」", "translation": "【Gadis】\n「......Anu......」"},
        {"original": "【少女】\n「……え？」", "translation": "「......Eh?」"},
        {"original": "【ミア】\n「……うん」", "translation": "「......Iya」"},
        {"original": "【ミア】\n「……ねえ」", "translation": "  【Mia】「......Hei」"}]
assert P.jaga_kotak_nama(es7b, istilah=[("ミア", "Mia")]) == 2, es7b
assert es7b[0]["translation"] == "【Gadis】\n「......Anu......」", es7b[0]
assert es7b[1]["translation"] == "【Gadis】\n「......Eh?」", es7b[1]            # nama terjemahan dari baris lain
assert es7b[2]["translation"] == "【Mia】\n「......Iya」", es7b[2]              # nama terjemahan dari Istilah wajib
assert es7b[3]["translation"] == "  【Mia】「......Hei」", es7b[3]               # sudah berkotak (satu baris): dibiarkan
print("  ok: salinan kalimat ikut terjemahan ulang; kotak nama 【Ria】 dipulihkan")
# 7. mode Hemat: Batch dikirim bergelombang; batch berikutnya ikut sesudah baris sebelumnya diterjemahkan
es8 = [{"file": "a", "original": f"x{i}", "translation": ""} for i in range(16)]
bs8 = [[0, 1], [2, 3], [4, 5], [6, 7], [8, 9], [10, 11], [12, 13], [14, 15]]
g1 = P.gelombang_hemat(es8, bs8, 4)
assert g1 == [[0, 1], [8, 9]], g1
for b in g1:
    for i in b:
        es8[i]["translation"] = "t"
sisa = [b for b in bs8 if b not in g1]
assert P.gelombang_hemat(es8, sisa, 4) == [[2, 3], [10, 11]]
print("  ok: Hemat kuota mengirim Batch bergelombang (konteks bagian sebelumnya sudah diterjemahkan)")
# 8. kunci label/penuh dan padanan
P.ISTILAH_INFO.clear(); P.NAMA_KUNCI_PENUH.clear()
assert P.urai_istilah_tetap("=") == (None, []) and P.urai_istilah_tetap("= [penuh]") == ("penuh", [])
assert P.urai_istilah_tetap("= | kabur/lari") == ("label", ["kabur", "lari"]) and P.urai_istilah_tetap("Serangan") is None
open(P.file_istilah(pr), "w", encoding="utf-8").write("Escape = = | kabur/lari\nRia = =\nGold = =\nHoly = = [penuh]\n")
P.catat_nama_kunci(pr, [{"kind": "dialog", "pembicara": "Ria", "original": "x", "file": "a"}])
ist9 = P.baca_istilah(pr)
assert P.jenis_istilah("Ria") == "penuh" and P.jenis_istilah("Escape") == "label" and P.jenis_istilah("Gold") == "label"
assert P.jenis_istilah("Holy") == "penuh"
assert P.istilah_dipaksa("Escape", "Escape", "Escape", "sistem")                       # menu: tetap
assert not P.istilah_dipaksa("Escape", "Escape", "Then I chose Escape.", "dialog")    # dialog: sesuai konteks
assert P.istilah_dipaksa("Escape", "Escape", "Choose [Escape] to run.", "dialog")     # sebutan menu
assert P.istilah_dipaksa("Ria", "Ria", "Ria smiled.", "dialog")                        # nama: kunci penuh
assert P.kunci_istilah("Then I chose Escape.", [], ist9, "dialog") == "Then I chose {1}."
d9 = []
assert P.kunci_istilah("Then I chose Escape.", d9, ist9, "dialog") and d9 == ["kabur"]
assert P.cek_selaras_batch({1: ("Then I chose Escape.", "Lalu aku memilih kabur.")}, ist9, {1: "dialog"}) == {}
assert P.cek_selaras_batch({1: ("Ria chose Escape.", "Dia memilih kabur.")}, ist9, {1: "dialog"})
dft = {x["asli"]: x for x in P.istilah_daftar(pr)}
assert dft["Escape"]["kunci"] == "label" and dft["Escape"]["padanan"] == ["kabur", "lari"] and dft["Ria"]["kunci"] == "penuh"
print("  ok: kunci label (menu/sebutan tetap, dialog sesuai konteks + padanan) dan kunci penuh (nama tokoh)")

# 9. cek kualitas selektif: hanya baris curiga + 2 tetangganya
es10 = [{"file": "a", "kind": "dialog", "original": f"o{i}", "translation": f"t{i}", "sumber": "ai"} for i in range(12)]
es10[6]["sumber"] = "mesin"
u = P.unit_cek(es10, True, [], None)
# baris curiga + 2 tetangganya, ditambah sampel minimum 20% dialog (di sini 1 baris sampel + tetangganya)
dibaca = [i for _k, ids in u for i in ids]
assert {4, 5, 6, 7, 8} <= set(dibaca) and len(dibaca) <= 8, u
assert sum(len(ids) for _k, ids in P.unit_cek(es10)) == 12
print("  ok: cek kualitas selektif membaca hasil mesin & baris curiga bersama konteksnya saja")

# 10. jalur paralel per bab
bs = [[k] for k in range(12)]
bab = lambda b: "A" if b[0] < 3 else ("B" if b[0] < 9 else "C")
jl = P.potong_per_bab(bs, 3, bab)
assert sorted(len(j) for j in jl) == [3, 3, 6] and all(len({bab(b) for b in j}) == 1 for j in jl), jl
print("  ok: jalur paralel dipotong di pergantian bab")
print("LULUS tes_bahasa_campur")
