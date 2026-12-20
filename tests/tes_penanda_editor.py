"""Uji 📌 Penanda di editor.html: satu penanda per file, disimpan di tanda per file (aplikasi) atau localStorage
(peramban), tombol menunjukkan barisnya, dan Ke penanda melompat ke baris itu.
Pakai: python tests/tes_penanda_editor.py <folder_kerja>"""
import os, sys, json, shutil, subprocess
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
node = shutil.which("node")
if not node:
    print("LULUS tes_penanda_editor (node tidak ada: uji JS dilewati)")
    sys.exit(0)
html = open(os.path.join(AKAR, "editor.html"), encoding="utf-8").read()
for t in ('id="bPen"', 'id="mPen"', 'id="penKe"', 'id="penPasang"', 'id="penHapus"', "aturTombolPenanda();"):
    assert t in html, t
blok = html[html.index("// ---- penanda:"):html.index('$("bMas").onclick=function(){')]
f = os.path.join(R, "uji.js")
open(f, "w", encoding="utf-8").write("""
var EL={};function $(i){return EL[i]||(EL[i]={id:i,style:{},textContent:'',innerHTML:'',className:'',
  classList:{on:{},toggle:function(c,v){this.on[c]=!!v}}})}
var LS={},localStorage={getItem:function(k){return k in LS?LS[k]:null},setItem:function(k,v){LS[k]=String(v)},removeItem:function(k){delete LS[k]}};
function ambil(k){return localStorage.getItem(k)}
var TANDA={},relAktif='',disimpan=0;function simpanTanda(){disimpan++}
var data={entries:new Array(233)},daftar=[],pos=0,kunciDraf='draf2:dialog_001:233',nama='dialog_001.json',lompatKe=-1;
for(var i=0;i<233;i++) daftar.push(i);
function lompat(i){lompatKe=i;pos=daftar.indexOf(i)}
""" + blok + """
var out={};
// peramban: belum ada penanda -> pasang di baris 4 (indeks 3)
pos=3;$("bPen").onclick();out.info0=$("penInfo").textContent;out.ke0=$("penKe").style.display;out.pasang0=$("penPasangT").textContent;
$("penPasang").onclick();out.ls=LS["oct_penanda:draf2:dialog_001:233"];out.tombol1=$("bPen").innerHTML;
// pindah ke baris lain: tombol menonjol, Ke penanda melompat
pos=150;aturTombolPenanda();out.menonjol=$("bPen").classList.on.p;$("bPen").onclick();out.ke1=$("penKe").style.display;out.keT=$("penKeT").textContent;
$("penKe").onclick();out.lompat=lompatKe;out.pos=pos;
// aplikasi: tersimpan di tanda per file, entri tanda tetap ada walau belum diedit
relAktif='dialog/001.json';pos=120;$("penPasang").onclick();out.tanda=JSON.parse(JSON.stringify(TANDA[relAktif]));out.disimpan=disimpan;
$("penHapus").onclick();out.tanda2=TANDA[relAktif]===undefined;
console.log(JSON.stringify(out));
""")
r = json.loads(subprocess.run([node, f], capture_output=True, text=True, check=True).stdout)
assert r["info0"] == "Belum ada penanda di file ini." and r["ke0"] == "none" and r["pasang0"] == "Pasang penanda di baris 4", r
assert r["ls"] == "3" and "Baris 4" in r["tombol1"], r
assert r["menonjol"] is True and r["ke1"] == "" and r["keT"] == "Ke penanda (baris 4)", r
assert r["lompat"] == 3 and r["pos"] == 3, r
assert r["tanda"]["b"] == 120 and r["disimpan"] == 1 and r["tanda2"] is True, r
print("  ok: penanda dipasang, dipindah, dipakai untuk lompat dan dihapus (peramban & aplikasi)")
print("LULUS tes_penanda_editor")
