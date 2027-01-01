"""Uji dialog berkurung sudut ganda (<<Where are you?>>): bukan tag game, di semua engine, pemeriksa, dan editor; serta pembukaan
kalimat yang dulu terkunci. Tanpa internet. Pakai: python tests/tes_kurung_sudut.py <folder_kerja>"""
import json, os, shutil, subprocess, sys
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [AKAR, os.path.join(AKAR, "android", "app", "src", "main", "python")]
import penerjemah as P
import app_api as A
A.P = P
A.siapkan(R)


def ok(t):
    print("  ok:", t)


POLA = {"rpgm": P.KODE_RPGM, "unity": P.KODE_UNITY, "bgi": P.KODE_BGI, "softpal": P.KODE_SOFTPAL, "escude": P.KODE_ESCUDE,
        "entis": P.KODE_ENTIS}
SEMUA = {**POLA, "ue": P.KODE_UE, "ue3": P.KODE_UE3, "gm": P.KODE_GM_LONGGAR}
K = "\\C[31]Ett\\C[0]\n"

# 1. kalimat tidak dikunci, tag asli tetap dijaga
for n, p in SEMUA.items():
    for s in ("<<Where are you?>>", "<<I see.>>", "<<Hello!>>"):
        assert P.lindungi(s, p)[0] == s, (n, s, P.lindungi(s, p))
    assert p.findall("<b>Hi</b>") == ["<b>", "</b>"], n
    assert p.findall("<<b>Hi</b>>") == ["<b>", "</b>"], n          # tag di dalam kurung ganda
    assert p.findall("<b><<Hi.>></b>") == ["<b>", "</b>"], n
assert P.KODE_UNITY.findall("Hi <<wait 2>>") == ["<<wait 2>>"]      # perintah Yarn Spinner tetap utuh
assert P.lindungi('<<link "Go">>', P.KODE_TWINE)[0] != '<<link "Go">>'
assert P.KODE_RPGM.findall("\\n<Alice>Hi") == P.KODE_RPGM.findall("\\n<Alisa>Hai")
ok("kalimat <<...>> tidak dikunci di semua engine; tag dan makro asli tetap dijaga")

# 2. pemeriksa: panjang terjemahan dan kata "I" tidak memicu peringatan, tag yang benar-benar hilang tetap ketahuan
pas = [(K + "<<Wow! What in the world is this strange thing over here?!>>", K + "<<Wah! Apaan ini?!>>"),
       (K + "<<I would love to keep calling you that\nno matter what.>>", K + "<<Aku ingin tetap memanggilmu begitu\napa pun yang terjadi.>>"),
       ("[I think so too.]", "[Menurutku juga begitu.]"), ("{I guess it's fine}", "{Kurasa tidak apa-apa}"),
       ("<<Size does matter!>>", "<<Ukuran itu penting!>>")]
for o, t in pas:
    assert P.tag_sama(o, t, P.KODE_RPGM), o
    assert "tag_timpang" not in P.cek_mutu({"original": o, "translation": t, "kind": "dialog", "file": "Map1.json", "path": "x"}, (), P.KODE_RPGM), o
for o, t in (("<i>Hi</i>", "<i>Hai"), ("<<i>Hi</i>>", "<<i>Hai>>"), ("{b}Hi{/b}", "Hai{/b}"), ("[color=red]Hi[/color]", "[color=red]Hai"),
             ("{a=go}Hi{/a}", "Hai{/a}"), ("<font size=3>Hi</font>", "Hai</font>"), ("<size=5>Hi</size>", "<size=5>Hai")):
    assert "tag_timpang" in P.cek_ketat(o, t), (o, t)
assert not P.tag_sama("<b>Hi</b>", "<b>Hai", P.KODE_RPGM)
assert P.terlihat_inggris("<<Where are you going with all of that?>>") and P.terlihat_indonesia("<<Kamu mau ke mana dengan semua itu?>>")
assert P.deteksi_bahasa_teks("<<Where are you going?>>") == "Inggris" and P.bukan_aksara_tujuan("<<どこへ行くのですか>>", "x")
ok("Cek mutu: alarm palsu hilang, tag yang hilang tetap dilaporkan")

# 3. editor memakai aturan yang sama
node = shutil.which("node")
if node:
    html = open(os.path.join(AKAR, "editor.html"), encoding="utf-8").read()
    pot = lambda a, b: html[html.index(a):html.index(b, html.index(a))]
    teks = sorted({x for a in pas for x in a} | {"<b>Hi</b>", "<<b>Hi</b>>", "<i>Hai", "Hi <<wait 2>>", "{a=go}x{/a}", "<<Hello!>>", "<<I>>",
                  "[color=red]Hi[/color]", "<br><<Apa itu?>>", "<size=5>Hai</size>", "<<Tunggu\u2026>>", "a < b > c", "<<<Hm.>>>", "<I <b>do</b>>"})
    f = os.path.join(R, "uji.js")
    open(f, "w", encoding="utf-8").write(pot("var POLA={", "\nvar ENG_POLA") + "\n" + pot("var TAGP=", "function len(s)") + """
var t=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8')),o={};
t.forEach(function(x){o[x]={tag:imbangTag(x)};%s.forEach(function(k){o[x][k]=x.match(new RegExp(POLA[k].source,'g'))||[]})});
console.log(JSON.stringify(o));""" % json.dumps(list(POLA)))
    open(f + "on", "w", encoding="utf-8").write(json.dumps(teks))
    js = json.loads(subprocess.run([node, f, f + "on"], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    for x in teks:
        for n, p in POLA.items():
            assert js[x][n] == [m.group(0) for m in p.finditer(x)], (n, x, js[x][n], p.findall(x))
        assert js[x]["tag"] == ",".join(sorted("%d%s:%d" % (i // 2, k, v) for (i, k), v in P._imbang_tag(x).items())), (x, js[x]["tag"], P._imbang_tag(x))
    ok("editor: pola dan keseimbangan tag sama dengan aplikasi")

# 4. terjemahan lama: yang terkunci dibuka, yang dikembalikan ke bahasa asli dipulihkan, lainnya tidak disentuh
g = os.path.join(R, "_game", "Sudut"); D = os.path.join(g, "data"); os.makedirs(D); os.makedirs(os.path.join(g, "js"))
W = lambda n, d: json.dump(d, open(os.path.join(D, n), "w", encoding="utf-8"), ensure_ascii=False)
W("System.json", {"gameTitle": "Test", "locale": "en_US", "terms": {"basic": [], "commands": [], "params": [], "messages": {}}})
W("MapInfos.json", [None, {"id": 1, "name": "M"}])
kal = ["<<Where are you going?>>", "<<I would love to go with you today.>>", "<<I guess we could try that again.>>", "<<Rem>>", "<<Come back here!>>",
       "He said <<Leave me alone.>> and left the room.", "The weather is very nice today.", "<<Please wait for me.>>"]
isi = []
for k in kal:
    isi += [{"code": 101, "indent": 0, "parameters": ["", 0, 0, 2, "Ett"]}, {"code": 401, "indent": 0, "parameters": [k]}]
W("Map001.json", {"displayName": "", "events": [None, {"id": 1, "name": "EV", "pages": [{"list": isi + [{"code": 0, "indent": 0, "parameters": []}]}]}]})
open(os.path.join(g, "index.html"), "w").write("<html></html>"); open(os.path.join(g, "js", "rmmz_core.js"), "w").write("")
P.SET["bahasa_sumber"] = "Inggris"


def siapkan():
    pr = P.siapkan_game(g)
    P.aksi_ekstrak(pr)
    data = P.muat_entries(pr)
    e = {x["original"]: x for x in data["entries"]}
    assert all(k in e for k in kal if k != "<<Rem>>"), [k for k in kal if k not in e]
    for k in (0, 7):
        e[kal[k]].update(translation=kal[k], sumber="ai", salin_ai=2)
    e[kal[7]]["sumber"] = "manual"                                                  # pilihanmu sendiri: jangan disentuh
    e[kal[1]].update(translation=kal[1], tanda="kunci", aman_asli="tag_timpang", riwayat=[{"t": "<<Aku ingin ikut denganmu hari ini.>>", "s": "ai"}])
    e[kal[2]].update(translation=kal[2], tanda="kunci", aman_asli="tag_timpang")
    e[kal[4]].update(translation=kal[4], tanda="kunci")                             # dikunci pengguna
    e[kal[5]].update(translation="Dia berkata <<Leave me alone.>> lalu pergi.", sumber="ai")
    e[kal[6]].update(translation="Cuacanya cerah sekali hari ini.", sumber="ai")
    P.simpan_teks(pr, data)
    f = P._file_rapi(pr)
    json.dump({"versi": 1, "tolak": 0, "tutup": True}, open(f, "w"))
    return pr


for cara in ("latar", "terjemah"):
    pr = siapkan()
    h = P.rapikan_lama_latar(pr) if cara == "latar" else P.rapikan_terjemahan_lama(pr)
    assert (h["sudut"], h["sudut_pulih"], h["tutup"]) == (3, 1, True), h
    e = {x["original"]: x for x in P.muat_entries(pr)["entries"]}
    assert [e[kal[k]]["translation"] for k in (0, 2, 5)] == ["", "", ""]
    assert e[kal[1]]["translation"] == "<<Aku ingin ikut denganmu hari ini.>>" and not e[kal[1]].get("tanda") and not e[kal[1]].get("aman_asli")
    assert not e[kal[2]].get("tanda") and "salin_ai" not in e[kal[0]]
    assert e[kal[4]]["tanda"] == "kunci" and e[kal[4]]["translation"] == kal[4]
    assert e[kal[7]]["translation"] == kal[7] and e[kal[6]]["translation"] == "Cuacanya cerah sekali hari ini."
    assert e[kal[5]]["riwayat"][0]["t"].startswith("Dia berkata")                    # hasil lama masih bisa dikembalikan
    assert P.rapikan_lama_latar(pr) == h                                            # cukup sekali
r = A._rapi_lama(pr)
assert r and r["sudut"] == 3 and r["sudut_pulih"] == 1 and r["tolak"] == 0, r
A.rapi_lama_tutup(g, True)
assert A._rapi_lama(pr) is None
ok("terjemahan lama: 3 kalimat dibuka, 1 dipulihkan tanpa AI, pilihan pengguna tidak disentuh")

# 5. jaga otomatis menyimpan terjemahan yang dikembalikannya ke bahasa asli
data = P.muat_entries(pr)
x = next(e for e in data["entries"] if e["original"] == kal[6])
x["translation"] = "<i>Cuacanya cerah sekali hari ini."
P.simpan_teks(pr, data)
lap = P.perbaiki_mutu_otomatis(pr, ulang=False)
x = next(e for e in P.muat_entries(pr)["entries"] if e["original"] == kal[6])
assert x["translation"] == kal[6] and x["aman_asli"] and x["riwayat"][0]["t"].startswith("<i>Cuaca"), (lap, x)
assert next(e for e in P.muat_entries(pr)["entries"] if e["original"] == kal[1])["translation"].startswith("<<Aku")
ok("jaga otomatis: hanya tag rusak yang dikembalikan, terjemahannya tersimpan di riwayat")
print("LULUS tes_kurung_sudut")
