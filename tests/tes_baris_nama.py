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

# nama yang menyatu dengan ucapan berkutip: suntingan manual / disetujui / aslinya sebaris -> hanya baris barunya yang kembali
kt = "\"Good at cooking\"... Don't talk as if I'm bad at everything else."
tk = "'Jago memasak'... Jangan bicara seolah-olah aku payah dalam hal lainnya."
kasus = [("Mashiro\n" + kt, "Mashiro " + tk, {}, 1), ("Mashiro\n" + kt, "Mashiro " + tk, {"sumber": "manual"}, 1),
         ("Mashiro\n" + kt, "Mashiro " + tk, {"tanda": "ok"}, 1), ("Mashiro " + kt, "Mashiro " + tk, {}, 1),
         ("Mashiro\n" + kt + " Mashiro!", "Mashiro " + tk, {}, 1), ("Mashiro\n" + kt, "Mashiro" + tk, {}, 1),
         ("\\c[2]Mashiro\\c[0] " + kt, "\\c[2]Mashiro\\c[0] " + tk, {}, 1),
         ("Robert \"The Iron\" Smith is here.", "Robert \"Si Besi\" Smith di sini.", {}, 0),           # julukan, bukan ucapan
         ("Bridge (closed)", "Jembatan (ditutup)", {}, 0), ("Mashiro\nFine.", "Mashiro baik-baik saja.", {"sumber": "manual"}, 1),
         ("Mashiro\nFine.", "Aku baik.", {"sumber": "manual"}, 0)]
es2 = es_dari(dasar + [(o, t) for o, t, _x, _h in kasus])
for e, k in zip(es2[mulai:], kasus):
    e.update(k[2])
P.rapikan_nama_dan_ekor(es2, {"Mashiro"}, [("Mashiro", "Mashiro")])
for e, (o, t, x, h) in zip(es2[mulai:], kasus):
    n = e["translation"]
    assert ("\n" in n) == bool(h) and re.sub(r"\s", "", n) == re.sub(r"\s", "", t) and (h or n == t), (o, x, n)
    if h:
        assert P._polos_kepala(P.kotak_dialog(e, n, 40, 4)[0][0]) == "Mashiro", (o, P.kotak_dialog(e, n, 40, 4))
assert P.rapikan_nama_dan_ekor(es2, {"Mashiro"}, [("Mashiro", "Mashiro")]) == (0, 0)
assert "prompt(" not in re.search(r"function ubahTeks.*?\n}\n", P.JS_DEBUG_UMUM, re.S).group(0), "Ubah di sini: baris baru harus bisa disimpan"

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
console.log(JSON.stringify([o,kepalaDialog({original:"I think\\nit will rain."},"Kurasa\\nhujan",p),kepalaDialog({original:"\\\\n[1]\\nHi"},"\\\\n[1]\\nHai",p),
kepalaDialog({original:"Mashiro 'Good'... Fine."},"Mashiro\\n'Jago'... Baik.",p),kepalaDialog({original:"Bridge (closed)"},"Jembatan\\n(ditutup)",p)]));
""" % (json.dumps(info), json.dumps(e), json.dumps("Mashiro\n" + kata))
    h = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert h == [P.kotak_dialog(e, "Mashiro\n" + kata, 30, 4), "", "\\n[1]", "Mashiro", ""], h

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

# ---------- bentuk dari laporan pengguna (RPG Maker MZ): kode foto wajah sebelum nama, nama yang jarang muncul, nama dobel ----------
def dlg_uji(o, t, **k):
    return dict(P.entri("Map001.json", f"events/1/pages/0/list/{len(es)}/dialogue", o, "dialog"), translation=t, sumber="ai", **k)


es = []
for k in range(60):
    nm = ("\\F[m1_c]\\n[2]", "\\n[1]", "\\F[ro0s]Robert", "Shopkeeper")[k % 4]
    es.append(dlg_uji(f"{nm}\nThe market opens at {k} today.\nShall we go?", f"{nm}\nPasar buka jam {k} hari ini.\nAyo ke sana?"))
n0 = len(es)
ISI = "'Jago memasak'...\nJangan bicara seolah-olah aku payah dalam hal lainnya."
es.append(dlg_uji("\\F[m1_c]\\n[2]\n'Good at cooking'...\nDon't say it like I'm bad at everything else.", "\\F[m1_c]\\n[2]\n" + ISI))
es.append(dlg_uji("Cat\n\\{Meow!!", "Kucing\n\\{Meong!!"))
es.append(dlg_uji("Fortune-Teller Hin=Tman\nAllow me to help you today.", "Peramal Hin=Tman\nIzinkan aku membantumu hari ini."))
es.append(dlg_uji("\\n[2]'s Voice\nIs anybody there?", "Suara \\n[2]\nApa ada orang di sana?"))
es.append(dlg_uji("Shopkeeper\nWelcome to my store!", "Pemilik Toko\nSelamat datang di tokoku!"))
es.append(dlg_uji("Shopkeeper\nWe sell herbs.", "Shopkeeper\nPemilik Toko\nKami menjual jamu.", riwayat=[{"t": "Pemilik Toko\nKami menjual jamu.", "s": "ai"}]))
es.append(dlg_uji("The rain stopped\nbefore the evening came.", "Hujan berhenti\nsebelum malam tiba."))
es.append(dlg_uji("First Trip +1\nYou went to the sea.", "Perjalanan Pertama +1\nKamu pergi ke laut."))
for putaran in range(3):                                       # berulang kali: hasilnya harus tetap sama
    P.rapikan_nama_dan_ekor(es, {"Shopkeeper"}, [])
    awal = [P.kotak_dialog(e, e["translation"], 50, 4)[0][0] for e in es]
    assert awal[:n0] == ["\\F[m1_c]\\n[2]", "\\n[1]", "\\F[ro0s]Robert", "Shopkeeper"] * 15, awal[:8]
    assert awal[n0:n0 + 6] == ["\\F[m1_c]\\n[2]", "Kucing", "Peramal Hin=Tman", "Suara \\n[2]", "Pemilik Toko", "Pemilik Toko"], awal[n0:]
    assert awal[n0 + 6:] == ["Hujan berhenti sebelum malam tiba.", "Perjalanan Pertama +1 Kamu pergi ke laut."], awal[n0 + 6:]
    assert es[n0 + 5]["translation"] == "Pemilik Toko\nKami menjual jamu.", es[n0 + 5]
assert P.kotak_dialog(es[n0], es[n0]["translation"], 50, 4) == [["\\F[m1_c]\\n[2]", "'Jago memasak'... Jangan bicara seolah-olah aku", "payah dalam hal lainnya."]]
assert P.pulihkan_kepala("{1}{2}\nHello there.", "{1}{2} Halo.", "\\n[2]") == "{1}{2}\nHalo."      # bentuk bertoken saat dikirim ke AI
if shutil.which("node"):
    html = open(os.path.join(AKAR, "editor.html"), encoding="utf-8").read()
    ptg = lambda a, b: html[html.index(a):html.index(b)]
    open(os.path.join(R, "kp.js"), "w", encoding="utf-8").write("\n".join([
        ptg("var POLA={", "function kodeDari"), ptg("var RE_LEBAR=", "function uiPanjang"), ptg("function esc(s)", "function escRe"),
        ptg("// ---- pratinjau kotak dialog:", "function pratinjau()"),
        "var k=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));console.log(JSON.stringify(k.es.map(function(e){return kepalaDialog(e,e.translation,{kepala:k.k})})))"]))
    json.dump({"es": es, "k": sorted(P.KEPALA["nama"])}, open(os.path.join(R, "kp.json"), "w"))
    r = subprocess.run(["node", os.path.join(R, "kp.js"), os.path.join(R, "kp.json")], capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == [P.pisah_kepala(e["original"], e["translation"])[0] for e in es], r.stdout[-400:]
print("LULUS")
