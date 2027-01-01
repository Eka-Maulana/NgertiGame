"""Nama pembicara di baris pertama ("Mashiro" lalu pindah baris) tetap di barisnya sendiri di SEMUA engine: pembungkus baris
visual novel, RPG Maker 2000/2003, Wolf RPG ('@1' foto wajah), KiriKiri & TyranoScript, dan engine yang membungkus sendiri.
Pakai: python tests/tes_nama_mesin_lain.py <folder_kerja>"""
import json, os, re, shutil, subprocess, sys, types
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AKAR)
import penerjemah as P
P.muat_pengaturan()
KAL = ["The weather is really nice today, is it not?", "Shall we go to the market before the rain?", "I have been waiting here since morning."]
TL = "Cuacanya benar-benar cerah hari ini, bagaimana kalau kita pergi ke pasar sebelum hujan turun lagi, lalu makan siang bersama di tepi danau dan pulang sore nanti"
NAMA = ("Mashiro", "Knight", "Old Man")
ADA_NODE = shutil.which("node")
html = open(os.path.join(AKAR, "editor.html"), encoding="utf-8").read()


def pratinjau_js(engine, es):
    """Hasil susunPratinjau (editor) untuk entri-entri itu: kotak berisi baris."""
    info = P.info_pratinjau(types.SimpleNamespace(engine=engine, root=None, kerja=R), {"engine": engine, "entries": es})
    potong = lambda a, b: html[html.index(a):html.index(b)]
    js = "\n".join([potong("var POLA={", "function kodeDari"), potong("var RE_LEBAR=", "function uiPanjang"),
                    potong("function esc(s)", "function escRe"), potong("// ---- pratinjau kotak dialog:", "function pratinjau()")])
    f, m = os.path.join(R, "u.js"), os.path.join(R, "m.json")
    json.dump({"info": info, "engine": engine, "es": es}, open(m, "w", encoding="utf-8"))
    open(f, "w", encoding="utf-8").write("var $=function(){return {value:'auto'}};var asal=null,data=null;\n" + js + """
var k=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));asal={engine:k.engine,pratinjau:k.info};data={entries:k.es};
console.log(JSON.stringify(k.es.map(function(e){return susunPratinjau(e,e.translation).kotak})));""")
    return json.loads(subprocess.run(["node", f, m], capture_output=True, text=True, check=True).stdout)


def buat(file, path, awal="", br="\n", ekor=""):
    """60 dialog bernama (asli 2-3 baris). Terjemahan: benar / nama menyatu / nama hilang / nama menyatu lalu disunting manual."""
    es = []
    for k in range(60):
        n = NAMA[k % 3]
        isi = [f"{KAL[k % 3]} {k}"] + ([KAL[(k + 1) % 3]] if k % 2 else [])
        o = awal + br.join([n] + isi) + ekor
        t = awal + [n + br + TL, n + " " + TL, TL, n + " " + TL][k % 4] + ekor
        es.append(dict(P.entri(file, path.format(k), o, "dialog"), translation=t, sumber="manual" if k % 4 == 3 else "ai"))
    return es


def periksa(label, es, baris_dari, awal=()):
    salah = []
    for k, e in enumerate(es):
        b, n = baris_dari(e), NAMA[k % 3]
        b = list(b)
        if b[:len(awal)] != list(awal):
            salah.append((k, b)); continue
        if b[len(awal)] != n or not b[len(awal) + 1].startswith("Cuacanya"):
            salah.append((k, b))
    assert not salah, (label, len(salah), salah[:3])


# ---------- pembungkus bersama engine visual novel (termasuk RPG Maker 2000/2003 dan Wolf RPG) ----------
n_mesin = 0
for eng in P.VN_ENGINE:
    awal = "@1\n" if eng == "WOLF" else ""
    es = buat("a.bin", "L{}", awal)
    P.rapikan_nama_dan_ekor(es, set(NAMA))
    out, lebar = P.bungkus_vn(es, eng)
    if eng not in P.VN_TANPA_BUNGKUS:
        assert 40 <= lebar <= 60, (eng, lebar, "baris nama tidak boleh dihitung sebagai lebar kotak")
        assert all(P.kolom_teks(b) <= lebar for e in out for b in e["translation"].split("\n")), eng
    periksa(eng, out, lambda e: e["translation"].split("\n"), ["@1"] if awal else [])
    if ADA_NODE and eng in ("SIGLUS", "WOLF", "NSCRIPTER"):
        for e, kt in zip(out, pratinjau_js(eng, es)):
            pc = e.get("_vn_pecah")
            tl = P.vn_pecah_halaman(e["translation"], *pc).replace("\\\n", "\x00").split("\x00") if pc else [e["translation"]]
            assert kt == [h.split("\n") for h in tl], (eng, kt, tl)
    n_mesin += 1
# semua dialog hanya nama + satu baris: dulu lebar kotak ditebak dari panjang nama, jadi tiap baris hanya satu kata
es = [e for k, e in enumerate(buat("a.bin", "L{}")) if not k % 2]
assert P.bungkus_vn(es, "SIGLUS")[1] == 0
print(f"  ok: {n_mesin} engine: nama tetap sendirian (benar, menyatu, hilang, suntingan manual), lebar kotak tidak dihitung dari nama")

# ---------- NScripter: nama diulang di halaman lanjutan ----------
es = buat("0.txt", "L{}")
P.rapikan_nama_dan_ekor(es, set(NAMA))
for e, n in zip(P.bungkus_vn(es, "NSCRIPTER")[0], NAMA * 20):
    hal = P.vn_pecah_halaman(e["translation"], *e["_vn_pecah"]).split("\\\n")
    assert len(hal) >= 2 and all(h.split("\n")[0] == n and len(h.split("\n")) <= 3 for h in hal), hal
    assert " ".join(b for h in hal for b in h.split("\n")[1:]) == TL

# ---------- RPG Maker 2000/2003: kotak 4 baris ----------
enk = lambda s: s.encode("cp932")
for wajah in (False, True):
    for n, tl in (("Mashiro", "Mashiro\n" + TL), ("", TL)):
        asli = ([n] if n else []) + [KAL[0], KAL[1]]
        cmds = ([[P.RM2K_WAJAH, 0, b"Actor1", [0, 0, 0]]] if wajah else []) + [
            [P.RM2K_PESAN if not i else P.RM2K_PESAN2, 0, enk(b), []] for i, b in enumerate(asli)]
        a = len(cmds) - len(asli)
        jadi = P.rm2k_cmd_baru(cmds, {f"x:M{a}-{len(cmds) - 1}": tl}, "cp932", "x", P.Laporan())
        kotak = []
        for c in jadi:
            if c[0] == P.RM2K_PESAN: kotak.append([])
            if c[0] in (P.RM2K_PESAN, P.RM2K_PESAN2): kotak[-1].append(c[2].decode("cp932"))
        assert all(len(k) <= 4 and (not n or k[0] == n) for k in kotak), kotak
        assert " ".join(b for k in kotak for b in k[bool(n):]) == TL, kotak
print("  ok: NScripter & RPG Maker 2000/2003: nama diulang di halaman/kotak lanjutan, tidak ada kata yang hilang")

# ---------- KiriKiri & TyranoScript ----------
for eng, pisah in (("KIRIKIRI", "[p][er]"), ("TYRANO", "[p]")):
    es = buat("data/scenario/a.ks", "L{}", br="[r]\n", ekor="[p]")
    P.rapikan_nama_dan_ekor(es, set(NAMA))
    pr = types.SimpleNamespace(engine=eng, root=None, kerja=R)
    out, info = P.kag_bungkus(es, {}, pr)
    assert info["lebar_em"] > 15, info
    for k, e in enumerate(out):
        t = P.terjemahan_valid(e, P.KODE_TYRANO, P.Laporan())
        hal = [[P._RE_TAG_KAG.sub("", b) for b in h.split("\n")] for h in (t[:-3] if t.endswith("[p]") else t).split(pisah + "\n")]
        assert len(hal) >= 2 and all(h[0] == NAMA[k % 3] and len(h) <= info["baris"] for h in hal), (eng, t)
        assert " ".join(b for h in hal for b in h[1:]) == TL, (eng, t)
        assert P.kag_bungkus_teks(t, *e["_kag_bungkus"]).count(NAMA[k % 3]) >= len(hal)
    if ADA_NODE:
        js = pratinjau_js(eng, es)
        for e, kt in zip(out, js):
            t = P.terjemahan_valid(e, P.KODE_TYRANO, P.Laporan())
            hal = [[P._RE_TAG_KAG.sub("", b) for b in re.split(r"\[r\]\n", h)] for h in (t[:-3] if t.endswith("[p]") else t).split(pisah + "\n")]
            assert kt == hal, (eng, kt, hal)
print("  ok: KiriKiri & TyranoScript: nama[r] tetap sendirian dan diulang di halaman lanjutan; pratinjau editor sama")

# ---------- engine yang membungkus sendiri: teks yang disimpan sudah benar ----------
for eng, kiri, kanan in (("RENPY", "{b}", "{/b}"), ("UNITY", "<color=#ff0>", "</color>"), ("GODOT", "[b]", "[/b]"), ("UNREAL", "", "")):
    es = buat("a", "L{}")
    for e, n in zip(es, NAMA * 20):
        e["original"] = e["original"].replace(n, kiri + n + kanan, 1)
        e["translation"] = e["translation"].replace(n, kiri + n + kanan, 1)
    P.rapikan_nama_dan_ekor(es, set(NAMA))
    for e, n in zip(es, NAMA * 20):
        assert e["translation"] == kiri + n + kanan + "\n" + TL, (eng, e["translation"])
# Wolf RPG lewat AI: '@1' sudah jadi token
k = P.hitung_kepala(buat("a", "L{}", "@1\n"), set(NAMA))
assert P.pulihkan_kepala("{1}\nMashiro\nHello there.", "{1}\nHalo di sana.", "Mashiro", k) == "{1}\nMashiro\nHalo di sana."
assert P.pisah_kepala("@1\nJust a long sentence.", "@1\nHanya kalimat panjang.") == ("@1", "Hanya kalimat panjang.")

# ---------- semua engine x semua bentuk baris nama: kode gaya tiap engine, kurung nama, 'Nama:', huruf Jepang, nama berupa kode ----------
UMUM = ["%s","【%s】","[%s]","＜%s＞","%s:"]
RPG = ["\\c[2]%s\\c[0]","\\F[m1_c]%s","\\C[3]【%s】\\C[0]","\\>%s\\<","\\af[2]%s"]
BENTUK = {"MV":RPG,"RM2K":["\\c[2]%s\\c[0]","\\s[3]%s","\\>%s\\<","\\_%s"],"WOLF":["\\c[2]%s\\c[0]","\\f[20]%s\\E","\\font[1]%s","\\img[3]%s","<C>%s","\\-[3]%s"],
"NSCRIPTER":["#FF0000%s#FFFFFF","!s0%s!sd","%s@","!w100%s"],"ARTEMIS":["<#3>%s<#0>"],"BGI":["<c1>%s</c>"],"SIGLUS":["＠1%s"],"YURIS":["＠1%s"],
"CATSYSTEM2":["\\fn%s","\\c2;%s\\c0;","\\pc%s","\\@%s"],"CIRCUS":["\\k%s"],"ITUFURU":["\\k%s"],"QLIE":["[c,1]%s[c]","\\k%s"],"SILKY":["[c1]%s[c0]"],"ENTIS":["\\k%s","<c1>%s"],
"SOFTPAL":["<c1>%s<c0>"],"ESCUDE":["<c1>%s<c0>"],"NEXAS":["@v001%s","@h%s"],"WILLPLUS":["%%XS12;%s","%s%%K%%P"],"FVP":["%s%%K"],"HEXENHAUS":["\\k%s"],
"AGE":[],"MAJIRO":[],"KIRIKIRI":['[font color=0xff0000]%s[resetfont]','[face name=a]%s','[nm t="a"]%s'],"TYRANO":['[font color="0xff0000"]%s[resetfont]','[b]%s[/b]']}
JP3 = ("真白", "騎士", "老人")
n_bentuk, js_es = 0, []
for eng, bt in BENTUK.items():
    kag = eng in ("KIRIKIRI", "TYRANO"); br = "[r]\n" if kag else "\n"; ekor = "[p]" if kag else ""
    kode = (("\\n[1]", "\\n[2]", "\\n[3]"),) if eng in ("MV", "RM2K") else (("\\self[1]", "\\cself[2]", "\\sys[3]"),) if eng == "WOLF" else ()
    for bentuk in UMUM + bt:
        for tiga in (NAMA, JP3) + kode:
            n_bentuk += 1; es = []
            for k in range(44):
                b = bentuk % tiga[k % 3]
                es.append(dict(P.entri("a.ks" if kag else "a", f"L{k}", b + br + KAL[k % 3] + f" {k}" + (br + KAL[(k + 1) % 3] if k % 2 else "") + ekor, "dialog"),
                               translation=b + (" " if k % 4 == 3 else br) + TL + ekor, sumber="ai"))          # seperempatnya: nama menyatu
            P.rapikan_nama_dan_ekor(es, (), [])
            if kag:
                hasil = [P.terjemahan_valid(e, P.KODE_TYRANO, P.Laporan()) for e in P.kag_bungkus(es, {}, types.SimpleNamespace(engine=eng, root=None, kerja=R))[0]]
            elif eng == "MV":
                hasil = [P.kotak_dialog(e, e["translation"], 44, 4)[0][0] for e in es]
            else:
                hasil = [e["translation"] for e in P.bungkus_vn(es, eng)[0]]
            for k, h in enumerate(hasil):
                assert h and h.split("\n")[0].replace("[r]", "").strip() == bentuk % tiga[k % 3], (eng, bentuk, k, h)
            js_es.append((es[:4], sorted(P.KEPALA["nama"]), [P.pisah_kepala(e["original"], e["translation"])[0] for e in es[:4]]))
if ADA_NODE:
    potong = lambda a, b: html[html.index(a):html.index(b)]
    open(os.path.join(R, "k.js"), "w", encoding="utf-8").write("\n".join([
        potong("var POLA={", "function kodeDari"), potong("var RE_LEBAR=", "function uiPanjang"), potong("function esc(s)", "function escRe"),
        potong("// ---- pratinjau kotak dialog:", "function pratinjau()"),
        "console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(process.argv[2],'utf8')).map(function(x){"
        "return x[0].map(function(e){return pisahKepala(e,e.translation,{kepala:x[1]})[0]})})))"]))
    json.dump(js_es, open(os.path.join(R, "k.json"), "w", encoding="utf-8"))
    r = subprocess.run(["node", os.path.join(R, "k.js"), os.path.join(R, "k.json")], capture_output=True, text=True, check=True)
    for (es, _k, harap), h in zip(js_es, json.loads(r.stdout)):
        assert h == harap, (es[0]["original"][:40], h, harap)
print(f"  ok: {n_bentuk} gabungan engine x bentuk nama: tetap sendirian, yang menyatu dipisah, pratinjau editor sama")

# ---------- kalimat biasa tidak dikira nama ----------
BIASA = [("The old castle\nwas destroyed long ago.", "Kastel tua itu\nsudah lama hancur."), ("And then\nThe rain came.", "Lalu\nHujan turun."),
         ("Thank you!\nSee you tomorrow.", "Terima kasih!\nSampai besok."), ("Please wait\nI will be right back.", "Tunggu dulu\nAku segera kembali."),
         ("[Obtained 3 Herbs!]\nThey smell nice.", "[Mendapat 3 Herba!]\nBaunya harum."), ("quietly brought the\nLetter to him.", "diam-diam membawa\nSurat itu.")]
es = buat("a.bin", "L{}")
es = [e for k, e in enumerate(es) if not k % 4] * 4 + [dict(P.entri("a.bin", f"B{k}", o, "dialog"), translation=t, sumber="ai") for k, (o, t) in enumerate(BIASA)]
P.rapikan_nama_dan_ekor(es, set(NAMA), [])
for e, (o, t) in zip(es[-len(BIASA):], BIASA):
    assert e["translation"] == t and not P.kepala_dialog(o), (o, e["translation"], P.kepala_dialog(o))
print("  ok: kalimat biasa di baris pertama tidak dikira nama")
print("LULUS tes_nama_mesin_lain")
