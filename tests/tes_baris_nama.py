"""Nama pembicara di baris pertama dialog RPG Maker ("Mashiro" lalu pindah baris) dan huruf liar di ujung terjemahan:
dijaga saat menerjemahkan, dipulihkan pada terjemahan lama tanpa AI, dan tidak disatukan dengan kalimatnya saat Inject.
Pakai: python tests/tes_baris_nama.py <folder_kerja>"""
import json, os, re, shutil, subprocess, sys
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AKAR)
import penerjemah as P
P.muat_pengaturan()


def es_dari(pasangan):
    return [dict(P.entri("Map001.json", f"events/1/pages/0/list/{k * 5}/dialogue", o, "dialog"), translation=t, sumber="ai")
            for k, (o, t) in enumerate(pasangan)]


dasar = []
for k in range(12):
    dasar += [(f"Mashiro\nGood morning number {k}.\nDid you sleep well?", f"Mashiro\nSelamat pagi nomor {k}.\nTidurmu nyenyak?"),
              (f"Robert\nThe train is late again {k}.", f"Robert\nKeretanya telat lagi {k}."),
              (f"Old Man\nWelcome to the shop {k}.", f"Pak Tua\nSelamat datang di toko {k}."),
              (f"\\n[1]\n(I should hurry, it is already {k}.)", f"\\n[1]\n(Aku harus cepat, sudah jam {k}.)"),
              (f"I think\nthe road is closed {k}.", f"Kurasa\njalannya ditutup {k}."),
              (f"The weather is nice today {k}.\nLet us go out.", f"Cuacanya cerah hari ini {k}.\nAyo keluar.")]
rusak = [  # (asli, terjemahan yang ada, seharusnya)
    ("Mashiro\nAh... the cake!", "Ah... kuenya!", "Mashiro\nAh... kuenya!"),
    ("Robert\n\\{Hooray!!", "\\{Hore!!", "Robert\n\\{Hore!!"),
    ("\\c[2]Mashiro\\c[0]\nWait for me.", "\\c[2]\\c[0]Tunggu aku.", "\\c[2]Mashiro\\c[0]\nTunggu aku."),
    ("Mashiro\nGood night.", "Mashiro: Selamat malam.", "Mashiro\nSelamat malam."),
    ("Mashiro\nGood evening.", "Mashiro Selamat sore.", "Mashiro\nSelamat sore."),
    ("Mashiro\nMashiro is my name.", "Mashiro adalah namaku.", "Mashiro\nMashiro adalah namaku."),
    ("Old Man\nCome back soon.", "Datang lagi ya.", "Pak Tua\nDatang lagi ya."),
    ("\\n[1]\nHey, wait.", "\\n[1] Hei, tunggu.", "\\n[1]\nHei, tunggu."),
    ("\\n[1]\n(Even just a little...)", "\\n[1]\n(Meski hanya sedikit...)k", "\\n[1]\n(Meski hanya sedikit...)"),
    ("Robert\nWhat should I do...!?", "Apa yang harus kulakukan...!?k", "Robert\nApa yang harus kulakukan...!?"),
]
tetap = [  # tidak boleh berubah
    ("I think\nit will rain.", "Sepertinya akan hujan."),
    ("The bridge is out.\nGo back.", "Jembatannya putus.\nKembali."),
    ("Is that so...", "Begitu...ya"),
    ("He said \"no\"", "Dia bilang \"tidak\"kok"),
    ("Press OK!", "Tekan OK"),
    ("Mashiro\nFine.", "Mashiro\nBaik."),
]
es = es_dari(dasar + [(o, t) for o, t, _ in rusak] + tetap)
a, b = P.rapikan_nama_dan_ekor(es, {"Mashiro"}, [("Mashiro", "Mashiro")])
mulai = len(dasar)
for e, (o, _t, h) in zip(es[mulai:], rusak):
    assert e["translation"] == h, (o, e["translation"], h)
for e, (o, t) in zip(es[mulai + len(rusak):], tetap):
    assert e["translation"] == t, (o, e["translation"])
assert [e["translation"] for e in es[:mulai]] == [t for _o, t in dasar], "dialog yang sudah benar tidak berubah"
assert a == 9 and b == 2, (a, b)
assert es[mulai]["riwayat"][0]["t"] == "Ah... kuenya!", "terjemahan lama bisa dikembalikan"
assert P.rapikan_nama_dan_ekor(es, {"Mashiro"}, [("Mashiro", "Mashiro")]) == (0, 0), "kedua kalinya tidak ada yang berubah"
assert set(P.KEPALA["nama"]) == {"Mashiro", "Robert", "Old Man", "\\n[1]"} and P.KEPALA["tl"]["Old Man"] == "Pak Tua", P.KEPALA
man = es_dari(dasar + [("Mashiro\nHi.", "Hai.")]); man[-1]["sumber"] = "manual"
P.rapikan_nama_dan_ekor(man, {"Mashiro"}); assert man[-1]["translation"] == "Hai.", "suntingan manual tidak disentuh"
# game tanpa nama di baris pertama: tidak ada yang dianggap nama
biasa = es_dari([(f"Then\nWe went home {k}.", f"Lalu kami pulang {k}.") for k in range(20)]
                + [(f"Red Potion\nheals {k} HP.", f"Ramuan Merah memulihkan {k} HP.") for k in range(20)])
assert P.rapikan_nama_dan_ekor(biasa) == (0, 0) and not P.KEPALA["nama"], P.KEPALA
# Jepang: nama di baris pertama tanpa kurung
jp = es_dari([(f"ましろ\n{k}時に行くよ。", f"Mashiro\nAku pergi jam {k}.") for k in range(8)]
             + [(f"そして\n{k}年が過ぎた。", f"Lalu {k} tahun berlalu.") for k in range(8)] + [("ましろ\nうん。", "Ya.")])
assert P.rapikan_nama_dan_ekor(jp) == (1, 0) and jp[-1]["translation"] == "Mashiro\nYa.", jp[-1]

# ---------- Inject MV: nama tetap di barisnya sendiri dan diulang di kotak lanjutan ----------
P.rapikan_nama_dan_ekor(es, {"Mashiro"}, [("Mashiro", "Mashiro")])
P.hitung_lebar(es); P.LEBAR["kotak"] = None
kata = "Selamat pagi semuanya hari ini kita akan pergi bersama ke taman kota untuk melihat bunga yang baru mekar di tepi danau " \
       "lalu makan siang dan pulang sebelum hujan turun lagi di sore hari nanti"
e = dict(P.entri("Map001.json", "events/1/pages/0/list/0/dialogue", "Mashiro\nGood morning, everyone!", "dialog"))
data = {"events": [None, {"pages": [{"list": [{"code": 101, "indent": 0, "parameters": ["", 0, 0, 2]},
                                              {"code": 401, "indent": 0, "parameters": ["Mashiro"]},
                                              {"code": 401, "indent": 0, "parameters": ["Good morning, everyone!"]},
                                              {"code": 0, "indent": 0, "parameters": []}]}]}]}
P.mv_terapkan(data, [(e, "Mashiro\n" + kata)], P.Laporan())
lst, kotak = data["events"][1]["pages"][0]["list"], []
for c in lst:
    if c["code"] == 101: kotak.append([])
    elif c["code"] == 401: kotak[-1].append(c["parameters"][0])
assert len(kotak) >= 2 and all(k[0] == "Mashiro" and 2 <= len(k) <= 4 for k in kotak), kotak
assert " ".join(b for k in kotak for b in k[1:]) == kata, kotak
# dialog tanpa nama: sama seperti sebelumnya
e2 = P.entri("Map001.json", "events/1/pages/0/list/0/dialogue", "The weather is nice.\nLet us go out.", "dialog")
assert P.kotak_dialog(e2, kata, 30, 4) == P.pecah_kotak(P.bungkus(kata, 30).split("\n"), 4)

# ---------- pratinjau editor = Inject ----------
if shutil.which("node"):
    import types
    info = P.info_pratinjau(types.SimpleNamespace(engine="MV", root=None), {"engine": "MV", "entries": es})
    assert "Mashiro" in info["kepala"], info
    html = open(os.path.join(AKAR, "editor.html"), encoding="utf-8").read()
    fungsi = "\n".join(re.search(r"^function " + n + r"\(.*?^}", html, re.M | re.S).group(0) for n in ("kepalaDialog", "bungkusJs"))
    js = "var lebarUI=function(b){return b.length};\n" + fungsi + """
var p=%s,e=%s,t=%s,maks=4,k=kepalaDialog(e,t,p),bs=bungkusJs(t.slice(t.indexOf("\\n")+1),30,e,true),o=[];
for(var j=0;j<bs.length;j+=3) o.push([k].concat(bs.slice(j,j+3)));
console.log(JSON.stringify([o,kepalaDialog({original:"I think\\nit will rain."},"Kurasa\\nhujan",p),kepalaDialog({original:"\\\\n[1]\\nHi"},"\\\\n[1]\\nHai",p)]));
""" % (json.dumps(info), json.dumps(e), json.dumps("Mashiro\n" + kata))
    h = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert h == [P.kotak_dialog(e, "Mashiro\n" + kata, 30, 4), "", "\\n[1]"], h

# ---------- mesin non-AI: hanya kalimatnya yang dikirim, nama dipasang lagi ----------
kirim = []
asli_mesin = P.mesin_terjemah
P.mesin_terjemah = lambda teks, *a, **k: [kirim.append(t) or "Terjemahan kalimat ini." for t in teks]
try:
    h = P.terjemah_mesin_teks(["Robert\nThe train is late.", "Just a sentence."], P.KODE_RPGM, "google")
finally:
    P.mesin_terjemah = asli_mesin
assert kirim == ["The train is late.", "Just a sentence."] and h[0] == ("Robert\nTerjemahan kalimat ini.", True) and h[1][1], (kirim, h)
# ---------- nama yang berupa kata umum ----------
P.NAMA_KUNCI_PENUH.update({"Old Man", "Mashiro"})
for o, harap in (("Robert\nHey, Grumpy Old Man.", False), ("Old Man\nHello.", True), ("I saw Old Man at the gate.", True),
                 ("Grumpy Old Man, ask Old Man first.", True)):
    assert P.istilah_dipaksa("Old Man", "Old Man", o, "dialog") == harap, o
assert P.istilah_dipaksa("Mashiro", "Mashiro", "Hey, Little Mashiro.", "dialog"), "nama orang tetap wajib"

# ---------- alur penuh: AI membuang nama dan menambah huruf di ujung ----------
import contextlib, io
P.SET.update({"analisis_awal": "mati", "cek_kualitas": "mati", "pengecek_awal": False, "bahasa_sumber": "Inggris", "saring_bahasa": False})
g = os.path.join(R, "Game"); d = os.path.join(g, "www", "data"); os.makedirs(d); os.makedirs(os.path.join(g, "www", "js"))
open(os.path.join(g, "Game.exe"), "wb").write(b"MZ"); open(os.path.join(g, "www", "js", "rpg_core.js"), "w").write("//")
json.dump({"gameTitle": "Uji", "terms": {"basic": [], "commands": [], "params": [], "messages": {}}}, open(os.path.join(d, "System.json"), "w"))
lst = []
for k in range(40):
    nm = ("Mashiro", "Robert", "\\n[1]")[k % 3]
    lst += [{"code": 101, "indent": 0, "parameters": ["", 0, 0, 2]}] + [{"code": 401, "indent": 0, "parameters": [b]} for b in
            (nm, f"(We should go to the market number {k}", "before the rain starts again.)")]
json.dump([None, {"id": 1, "name": "a", "list": lst + [{"code": 0, "indent": 0, "parameters": []}]}], open(os.path.join(d, "CommonEvents.json"), "w"))
for f in ("Items", "Weapons", "Armors", "Enemies", "States", "Classes", "Skills", "Troops", "MapInfos", "Animations", "Tilesets"):
    json.dump([None], open(os.path.join(d, f + ".json"), "w"))
json.dump([None, {"id": 1, "name": "Kaito", "nickname": "", "profile": "", "note": ""}], open(os.path.join(d, "Actors.json"), "w"))
minta = []


def ai(p, sistem=None, **kw):
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"
    out = []
    for b in p.split("TERJEMAHKAN:\n", 1)[1].splitlines():
        if "|" in b:
            i, t = b.split("|", 1)
            no = re.search(r"number (\d+)", t)
            isi = f"(Kita harus pergi ke pasar nomor {no.group(1)}<BR>sebelum hujan turun lagi.)k" if no else t
            out.append(i + "|" + ("{1}<BR>" if t.startswith("{1}") else "") + isi)
    minta.append((p, len(out)))
    return "\n".join(out), "tiruan", "OK"


P.panggil_ai = ai
pr = P.siapkan_game(g)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.aksi_ekstrak(pr)
    open(os.path.join(pr.kerja, "istilah.txt"), "w", encoding="utf-8").write("Mashiro = =\nRobert = =\n")
    P.terjemah(pr)
dlg = [e for e in P.muat_entries(pr)["entries"] if e["kind"] == "dialog"]
assert len(dlg) == 40
for k, e in enumerate(dlg):
    assert e["translation"] == f"{e['original'].split(chr(10))[0]}\n(Kita harus pergi ke pasar nomor {k}\nsebelum hujan turun lagi.)", e
n_dialog = sum(n for p, n in minta if "number" in p)
assert n_dialog <= 41, ("baris tidak boleh dikirim ulang hanya karena namanya dibuang AI", n_dialog, len(minta))
assert any("NAMA DI BARIS PERTAMA" in p for p, _n in minta)
with contextlib.redirect_stdout(buf):
    assert P.aksi_inject(pr) is not False
jadi = json.load(open(os.path.join(pr.root, "data", "CommonEvents.json"), encoding="utf-8"))[1]["list"]
awal = [jadi[i + 1]["parameters"][0] for i, c in enumerate(jadi) if c["code"] == 101]
assert set(awal) == {"Mashiro", "Robert", "\\n[1]"}, set(awal)
print("LULUS")
