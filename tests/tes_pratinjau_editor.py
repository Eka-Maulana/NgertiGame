"""Uji 🖼 Pratinjau dialog di editor.html: lebar, bungkus, dan pembagian kotak sama dengan hasil Inject
(RPG Maker: lebar_untuk + bungkus + pecah_kotak; VN: bungkus_vn; plugin word wrap game: tidak dibungkus).
Bagian JS dijalankan dengan node bila ada.
Pakai: python tests/tes_pratinjau_editor.py <folder_kerja>"""
import os, sys, json, shutil, subprocess, types
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AKAR)
import penerjemah as P
P.muat_pengaturan()

TL = ["Selamat pagi senpai, hari ini cuacanya sangat cerah sekali, ayo kita pergi jalan-jalan ke taman kota bersama teman-teman",
      "Pendek saja",
      "Baris pertama yang agak panjang\nlalu baris kedua yang juga cukup panjang untuk dibungkus ulang",
      "Katakanlah\\C[2]sesuatu\\C[0] yang penting kepada semua orang di desa ini sebelum matahari terbenam nanti"]

# ---------- sisi Python: info pratinjau + hasil Inject ----------
rpgm = [{"file": "Map001.json", "path": f"events/1/pages/0/list/{i}/dialogue", "kind": "dialog",
         "original": "おはよう、先輩！今日はいい天気ですね。\nどこへ行きますか" + "あ" * (i % 5)} for i in range(30)]
pr = types.SimpleNamespace(engine="MV", root=None)
info = P.info_pratinjau(pr, {"engine": "MV", "entries": rpgm})
assert info["gaya"] == "rpgm" and info["p90"] > 0 and info["px"] is None, info
P.hitung_lebar(rpgm)
P.LEBAR["kotak"] = None
harap_rpgm = []
for k, tl in enumerate(TL):
    e = rpgm[k]
    lebar = P.lebar_untuk(e)
    baris = P.bungkus(tl, lebar).split("\n")
    harap_rpgm.append({"lebar": lebar, "kotak": P.pecah_kotak(baris, P.SET["maks_baris_kotak"])})

vn = [{"file": "0.txt", "path": f"L{i}", "kind": "dialog",
       "original": "春香「おはよう、先輩！今日はいい天気ですね。\nどこへ行きますか」"} for i in range(25)]
info_vn = P.info_pratinjau(types.SimpleNamespace(engine="NSCRIPTER"), {"engine": "NSCRIPTER", "entries": vn})
# NScripter punya kode pindah halaman (\): kelebihan baris dipecah ke halaman berikutnya, pratinjau ikut
assert info_vn == {"gaya": "vn", "lebar": P.lebar_vn(vn, P.KODE_NSCRIPTER), "baris": 2, "pisah": "\\"}, info_vn
def _hal_vn(tl):
    b = P.bungkus_vn_teks(tl, info_vn["lebar"], P.KODE_NSCRIPTER).split("\n")
    return [b[i:i + info_vn["baris"]] for i in range(0, len(b), info_vn["baris"])]
harap_vn = [_hal_vn(tl) for tl in TL[:3]]
# Inject memakai pemecah yang sama: kode \ di ujung baris terakhir tiap halaman (kecuali halaman terakhir)
_pecah = P.vn_pecah_halaman(P.bungkus_vn_teks(TL[0], info_vn["lebar"], P.KODE_NSCRIPTER), info_vn["baris"], "\\")
assert [len(h) for h in harap_vn[0]] == [2, 2] and _pecah.split("\n")[1].endswith("\\") and not _pecah.endswith("\\"), _pecah
# engine yang membungkus sendiri: hanya ukuran isi kotak (untuk peringatan "tidak muat"), contoh < 30 -> None
assert P.info_pratinjau(types.SimpleNamespace(engine="TWINE"), {"engine": "TWINE", "entries": vn}) is None
info_tw = P.info_pratinjau(types.SimpleNamespace(engine="TWINE"), {"engine": "TWINE", "entries": vn * 2})
assert info_tw["gaya"] == "umum" and info_tw["kap"] >= 40, info_tw
kag = [{"file": "data/scenario/bab1.ks", "path": f"L{i}", "kind": "dialog",
        "original": "【春香】Good morning, senpai! The weather is really nice today.[r]\nWhere shall we go after school, "
                    "together?[r]\nLet us decide it" + " soon" * (i % 4) + ".[p][cm]"} for i in range(30)]
info_kag = P.info_pratinjau(types.SimpleNamespace(engine="KIRIKIRI", kerja=R), {"engine": "KIRIKIRI", "entries": kag})
uk = P.kag_ukuran_kotak(kag)
assert info_kag == {"gaya": "kag", "lebar_em": round(uk[0] * 0.9, 2), "baris": uk[1], "pisah": "[p][cm]", "longgar": 1.1}, info_kag
TL_KAG = ["【春香】Selamat pagi senpai! Cuaca hari ini benar-benar cerah sekali, bagaimana kalau sepulang sekolah kita "
          "pergi jalan-jalan ke taman kota bersama teman-teman dan makan es krim di kedai dekat stasiun?[p][cm]",
          "【春香】Pagi, senpai![p][cm]",
          "Baris pertama yang cukup pendek.[r]\nBaris kedua juga pendek.[p][cm]",
          # tag halaman di tengah kalimat, sisa satu kata, patah janggal dari AI, tag berspasi, dan *aksi*
          "Sudah cukup.[r]\nBukan hanya satu[p][cm] kali dua atau tiga kali saja, aku bahkan terus begitu sampai sore hari tiba.[p][cm]",
          "satu dua tiga empat lima enam tujuh delapan sembilan sepuluh sebelas dua belas tiga belas empat belas lima belas "
          "enam belas tujuh belas delapan belas.[p][cm]",
          "kali[r]\ndua atau tiga kali.[p][cm]",
          "Teh[r]\n@se storage=tuang\nitu dituangkan ke cangkir kecil yang kami beli bersama di pasar pagi tadi sekali.[p][cm]",
          "Ini kalimat dengan tanda [hati tx=merah kecil] di tengah dan [hati tx=biru besar sekali] lagi di sini *menghela napas* lalu pergi jauh.[p][cm]"]


def hal_kag(t):
    isi = "".join(b for b in t.split("\n") if not P._RE_BARIS_TETAP_KAG.match(P._RE_TAG_KAG.sub("", b))).strip()
    isi = P._RE_NAMA_KAG.sub("", isi)
    hal = [[P._RE_TAG_KAG.sub("", x) for x in P.re.split(r"\[r\]", h, flags=P.re.I)]
           for h in P.re.split(r"\[p\]\s*\[(?:cm|er)\]", isi, flags=P.re.I)]
    while len(hal) > 1 and not any(b.strip() for b in hal[-1]):
        hal.pop()
    return hal


harap_kag = [hal_kag(P.kag_bungkus_teks(tl, info_kag["lebar_em"], info_kag["baris"], info_kag["pisah"], None, info_kag["longgar"])) for tl in TL_KAG]
assert len(harap_kag[0]) == 2 and max(map(len, harap_kag[0])) <= info_kag["baris"] and harap_kag[1] == [["Pagi, senpai!"]] and harap_kag[2] == [["Baris pertama yang cukup pendek.", "Baris kedua juga pendek."]], harap_kag
# KiriKiri dengan font sendiri: lebar huruf diukur dari font (di .xp3), Inject & editor memakai tabel yang sama
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
info_kagf = None
if os.path.exists(FONT):
    gk = os.path.join(R, "GameKag")
    os.makedirs(gk)
    P.xp3_tulis(os.path.join(gk, "data.xp3"), {"fonts/mono.ttf": open(FONT, "rb").read()})
    prk = types.SimpleNamespace(engine="KIRIKIRI", root=gk, kerja=os.path.join(R, "_kerja_kag"))
    os.makedirs(prk.kerja)
    fnt = P.kag_tabel_font(prk)
    assert fnt and fnt["nama"] == "mono.ttf" and abs(fnt["tabel"]["i"] - fnt["tabel"]["M"]) < 0.01, fnt   # huruf rata
    assert os.path.exists(os.path.join(prk.kerja, "kag_font.json")) and P.kag_tabel_font(prk) == fnt
    info_kagf = P.info_pratinjau(prk, {"engine": "KIRIKIRI", "entries": kag})
    assert info_kagf["font"] == "mono.ttf" and info_kagf["tabel"] == fnt["tabel"], info_kagf
    uk_f = P.kag_ukuran_kotak(kag, fnt["tabel"])
    assert info_kagf["lebar_em"] == round(uk_f[0] * 0.95, 2), (info_kagf, uk_f)
    harap_kagf = [hal_kag(P.kag_bungkus_teks(tl, info_kagf["lebar_em"], info_kagf["baris"], info_kagf["pisah"],
                                             info_kagf["tabel"], info_kagf["longgar"])) for tl in TL_KAG]
    assert harap_kagf[0] != harap_kag[0], "font rata harus membungkus berbeda dari perkiraan proporsional"
    ek, ik = P.kag_bungkus([dict(kag[0], translation=TL_KAG[0])] + kag[1:], {}, prk)
    assert ik["font"] == "mono.ttf" and ek[0]["_kag_bungkus"][3] == fnt["tabel"], ik
print("  ok: info pratinjau RPG Maker, VN dan KiriKiri dihitung dengan rumus Inject (KiriKiri: lebar huruf dari font game)")

# ---------- simpan_teks menulis "pratinjau" ke file bagian ----------
g = os.path.join(R, "GameNs")
os.makedirs(g)
with open(os.path.join(g, "0.txt"), "wb") as f:
    f.write("*start\r\n「こんにちは」\\\r\nend\r\n".encode("cp932"))
with open(os.path.join(g, "arc.nsa"), "wb") as f:
    f.write(b"\0" * 6)
prg = P.siapkan_game(g)
P.simpan_teks(prg, {"engine": "NSCRIPTER", "entries": [dict(e) for e in vn]})
bagian = [os.path.join(r, f) for r, _, fs in os.walk(prg.dir_teks) for f in fs if f.endswith(".json") and f != "00_indeks.json"]
assert bagian and all(P.baca_json(b).get("pratinjau") == info_vn for b in bagian), bagian
print("  ok: file bagian membawa ukuran pratinjau")

# ---------- sisi JS (editor.html) ----------
node = shutil.which("node")
if not node:
    print("LULUS tes_pratinjau_editor (node tidak ada: uji JS dilewati)")
    sys.exit(0)
html = open(os.path.join(AKAR, "editor.html"), encoding="utf-8").read()
potong = lambda a, b: html[html.index(a):html.index(b)]
js = "\n".join([
    potong("var POLA={", "function kodeDari"),
    potong("var RE_LEBAR=", "function uiPanjang"),
    potong("function esc(s)", "function escRe"),
    potong("// ---- pratinjau kotak dialog:", "function pratinjau()"),
])
uji = os.path.join(R, "uji.js")
with open(uji, "w", encoding="utf-8") as f:
    f.write("var $=function(){return {value:'auto'}};var asal=null,data=null;\n" + js + """
var masuk=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8')),out={};
function jalan(kasus){
  asal={engine:kasus.engine,pratinjau:kasus.info};data={entries:kasus.entries};
  return kasus.tl.map(function(t,i){var r=susunPratinjau(kasus.entries[i],t);return {lebar:r.lebar,kotak:r.kotak}});
}
Object.keys(masuk).forEach(function(k){out[k]=jalan(masuk[k])});
console.log(JSON.stringify(out));
""")
info_ww = dict(info, bungkus_game="YEP_MessageCore")
masuk = {"rpgm": {"engine": "MV", "info": info, "entries": rpgm, "tl": TL},
         "vn": {"engine": "NSCRIPTER", "info": info_vn, "entries": vn, "tl": TL[:3]},
         "ww": {"engine": "MV", "info": info_ww, "entries": rpgm, "tl": TL[:1]},
         "rpgm_lama": {"engine": "MV", "info": None, "entries": rpgm, "tl": TL[:1]},
         "kag": {"engine": "KIRIKIRI", "info": info_kag, "entries": kag, "tl": TL_KAG}}
if info_kagf:
    masuk["kagf"] = {"engine": "KIRIKIRI", "info": info_kagf, "entries": kag, "tl": TL_KAG}
f_masuk = os.path.join(R, "masuk.json")
json.dump(masuk, open(f_masuk, "w", encoding="utf-8"), ensure_ascii=False)
r = subprocess.run([node, uji, f_masuk], capture_output=True, text=True)
assert r.returncode == 0, r.stderr
hasil = json.loads(r.stdout)
for k, (h, j) in enumerate(zip(harap_rpgm, hasil["rpgm"])):
    assert h["lebar"] == j["lebar"] and h["kotak"] == j["kotak"], (k, h, j)
for k, (h, j) in enumerate(zip(harap_vn, hasil["vn"])):
    assert h == j["kotak"], (k, h, j)
assert hasil["ww"][0]["kotak"] == [[TL[0]]], hasil["ww"]
for k, (h, j) in enumerate(zip(harap_kag, hasil["kag"])):
    assert h == j["kotak"], (k, h, j)
if info_kagf:
    for k, (h, j) in enumerate(zip(harap_kagf, hasil["kagf"])):
        assert h == j["kotak"], ("font", k, h, j)
assert hasil["rpgm_lama"][0]["kotak"], hasil["rpgm_lama"]
print("  ok: pratinjau editor = hasil Inject (RPG Maker, VN, KiriKiri, plugin word wrap); file lama tetap jalan")
# ---------- daftar bagian: judul rapi + tanda selesai tanpa memuat ulang daftar ----------
js2 = "function esc(s){return String(s)}\n" + potong("/** judul bagian -> nama berkas", "function daftarFile(){")
blok_daftar = potong("function daftarFile(){", '(function(){var t=$("tl");')
cek = blok_daftar[blok_daftar.index('closest(".cek")'):]
cek = cek[:cek.index("return}")]
assert "daftarFile(" not in cek and "tandaBaris(" in cek and "ringkasTanda()" in cek, "tanda selesai tidak boleh memuat ulang daftar"
uji2 = os.path.join(R, "uji2.js")
with open(uji2, "w", encoding="utf-8") as f:
    f.write("""var EL={rkF:{innerHTML:''},sub:{textContent:''}};var $=function(i){return EL[i]};
function jamTgl(t){return 'jam'}var TANDA={};
""" + js2 + """
var out={};
out.j1=judulFile({judul:'Dialog - data/scenario/slg/command_morning.ks',rel:'dialog/x.json'});
out.j2=judulFile({judul:'Pilihan jawaban',rel:'pilihan.json'});
out.j3=judulFile({rel:'menu_sistem.json'});
out.p=[persenFile({jumlah:8,selesai:3}),persenFile({jumlah:0}),persenFile({})];
var kls={},lb={className:'',textContent:''};
var tr={classList:{toggle:function(k,v){kls[k]=v}},querySelector:function(){return lb}};
TANDA={'a.json':{s:1}};tandaBaris(tr,'a.json');out.t1=[kls.sl,lb.className,lb.textContent];
TANDA={'a.json':{e:5}};tandaBaris(tr,'a.json');out.t2=[kls.sl,lb.className,lb.textContent];
TANDA={};tandaBaris(tr,'a.json');out.t3=[kls.sl,lb.className,lb.textContent];
DAF={file:[{rel:'a.json'},{rel:'b.json'},{rel:'c.json'}]};TANDA={'a.json':{s:1},'b.json':{e:2}};ringkasTanda();
out.r=[EL.sub.textContent,EL.rkF.innerHTML.indexOf('1 selesai')>=0,EL.rkF.innerHTML.indexOf('1 belum disentuh')>=0];
console.log(JSON.stringify(out));
""")
r = subprocess.run([node, uji2], capture_output=True, text=True)
assert r.returncode == 0, r.stderr
o = json.loads(r.stdout)
assert o["j1"] == {"n": "command_morning.ks", "s": "Dialog · data/scenario/slg"}, o["j1"]
assert o["j2"] == {"n": "Pilihan jawaban", "s": ""} and o["j3"]["n"] == "menu_sistem", o
assert o["p"] == ["38%", "0%", ""], o["p"]
assert o["t1"] == [True, "lbl2 s", "✓ Selesai diperiksa"] and o["t2"][:2] == [False, "lbl2 e"] and o["t3"] == [False, "lbl2", ""], o
assert o["r"] == ["3 bagian · 1 selesai · ketuk untuk membuka", True, True], o["r"]
print("  ok: daftar bagian editor rapi, tanda selesai diubah di tempat")
# ---------- saring Daftar file + lompat ke bagian berikutnya yang belum dicentang ----------
assert 'id="saringF"' in blok_daftar and 'id="fLompat"' in blok_daftar and "lompatBelum" in blok_daftar
assert "relTerakhir" in blok_daftar and "sorotBaris(tb)" in blok_daftar, "kembali dari bagian: daftar menunjuk bagian itu"
DOM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dom_tiruan.js")
uji3 = os.path.join(R, "uji3.js")
with open(uji3, "w", encoding="utf-8") as f:
    f.write("const {El,buatDokumen}=require(" + json.dumps(DOM) + ");const document=buatDokumen();\n"
            "var window={innerHeight:1000};var LS={};function ambil(k){return k in LS?LS[k]:null}function taruh(k,v){LS[k]=v}\n"
            "var $=function(i){return document.getElementById(i)};var FOLDER='g',DIR='',TANDA={},DAF=null;\n"
            "El.prototype.scrollIntoView=function(){LIHAT.push(this.getAttribute('data-rel'))};var LIHAT=[];\n"
            "function esc(s){return String(s)}function jamTgl(){return ''}\n" + js2 + """
var idx=new El('div');idx.id='idx';document.body.appendChild(idx);
idx.innerHTML='<div class="saringF" id="saringF"></div><div class="dafF">'+['a:100','b:40','c:100','d:0'].map(function(x){
  var p=x.split(':');return '<div class="fR" data-rel="'+p[0]+'" data-p="'+p[1]+'"></div>'}).join('')+
  '</div><div class="kosongF" id="kosongF"></div><button id="fLompat"></button>';
var rows=idx.querySelectorAll('.fR[data-rel]');rows.forEach(function(r,k){r.getBoundingClientRect=function(){return {top:k*100}}});
function lihat(){return rows.filter(function(r){return r.style.display!=='none'}).map(function(r){return r.getAttribute('data-rel')}).join('')}
var out={};TANDA={a:{s:1}};
saringDaftar();out.semua=lihat();out.lompatAda=$('fLompat').style.display;
['belum','kurang','sudah'].forEach(function(m){taruh(kunciSaring(),m);saringDaftar();out[m]=lihat()});
taruh(kunciSaring(),'semua');saringDaftar();
lompatBelum();lompatBelum();lompatBelum();lompatBelum();out.lompat=LIHAT.join('');
out.sorot=idx.querySelectorAll('.fR.sorot').map(function(r){return r.getAttribute('data-rel')}).join('');
taruh(kunciSaring(),'belum');saringDaftar();TANDA.b={s:2};saringDaftar(true);out.tetap=lihat();saringDaftar();out.lepas=lihat();
TANDA={a:{s:1},b:{s:1},c:{s:1},d:{s:1}};saringDaftar();out.kosong=[lihat(),$('kosongF').style.display,$('fLompat').style.display];
console.log(JSON.stringify(out));
""")
r = subprocess.run([node, uji3], capture_output=True, text=True)
assert r.returncode == 0, r.stderr
o = json.loads(r.stdout)
assert o["semua"] == "abcd" and o["lompatAda"] == "", o
assert o["belum"] == "bcd" and o["kurang"] == "bd" and o["sudah"] == "a", o
assert o["lompat"] == "bcdb" and o["sorot"] == "b", o                 # berurutan, berputar ke atas di akhir
assert o["tetap"] == "bcd" and o["lepas"] == "cd", o                  # baru dicentang: tidak langsung hilang
assert o["kosong"] == ["", "", "none"], o
print("  ok: saring Daftar file (belum dicentang / belum 100% / sudah) dan lompat ke yang belum dicentang")
print("LULUS")
