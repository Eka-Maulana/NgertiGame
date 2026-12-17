"""Uji teks plugin JS RPG Maker MV/MZ: teks di template literal `...${...}...` ikut diambil (nomor T, terpisah
dari nomor S lama), dan hasil inject .js dijaga: kode di luar teks harus sama persis dan (bila node ada)
`node --check` harus tetap lulus; bila tidak, file dibiarkan asli dan baris dilaporkan.
Pakai: python tests/tes_js_plugin.py <folder_kerja>"""
import os, sys, json, shutil, types
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()

src = ('var a = "こんにちは"; var b = `名前は${actor.name()}です、${x ? "y" : `z${1}`}よ`;\n'
       'function f(){ return `戻る`; }\nvar r = String.raw`生\\n`; // `コメント`\nvar c = \'さようなら\';\n')
assert [src[a:b] for a, b in P.js_template(src)] == ["名前は", "です、", "よ", "戻る"]
assert [src[a:b] for a, b, _ in P.js_literals(src)] == ["こんにちは", "さようなら"], "nomor S lama tidak boleh bergeser"
assert P.js_buka_tpl(r"a\`b\${c}\n") == "a`b${c}\n"
assert P.js_buka_tpl(P.js_tutup_tpl("x`y${z}\\w\nv")) == "x`y${z}\\w\nv"
print("  ok: potongan teks template literal; ${...}, template bertag, dan komentar dilewati")

g = os.path.join(R, "GameMv")
os.makedirs(os.path.join(g, "js", "plugins"))
with open(os.path.join(g, "js", "plugins.js"), "w", encoding="utf-8") as f:
    f.write('var $plugins =\n[\n{"name":"Teks","status":true,"description":"","parameters":{}}\n];\n')
f_js = os.path.join(g, "js", "plugins", "Teks.js")
with open(f_js, "w", encoding="utf-8") as f:
    f.write(src)


def cadangkan(p):
    asli = p + ".asli"
    if not os.path.exists(asli):
        shutil.copy2(p, asli)
    return asli


pr = types.SimpleNamespace(root=g, cadangkan=cadangkan, rel=lambda p: os.path.relpath(p, g).replace(os.sep, "/"))
es = P.mv_js_ekstrak(pr, "Jepang")
peta = {e["original"]: e for e in es}
assert peta["こんにちは"]["path"] == "S0" and peta["さようなら"]["path"] == "S1", es
assert peta["名前は"]["path"] == "T0" and peta["戻る"]["path"] == "T3", es
assert "生\\n" not in peta and "コメント" not in peta
print("  ok: ekstrak .js mengambil literal biasa (S) dan template (T)")

TL = {"こんにちは": 'Halo "teman"', "さようなら": "Sampai jumpa", "名前は": "Namanya `", "です、": " ${bukan kode}, ",
      "よ": " ya", "戻る": "Kembali"}


def inject():
    lap = P.Laporan()
    P.mv_js_inject(pr, [(e, TL[e["original"]]) for e in es], lap)
    return lap, open(f_js, encoding="utf-8").read()


lap, hasil = inject()
assert lap.dipakai == 6 and not lap.dilewati, (lap.dipakai, lap.dilewati)
assert '"Halo \\"teman\\""' in hasil and "`Namanya \\`${actor.name()} \\${bukan kode}, ${x ? \"y\" : `z${1}`} ya`" in hasil, hasil
assert P.js_kerangka(hasil) == P.js_kerangka(src)
node = shutil.which("node")
if node:
    assert P.js_cek_node(hasil) is True, hasil
    import subprocess
    uji = os.path.join(R, "jalan.js")
    with open(uji, "w", encoding="utf-8") as f:
        f.write("var actor={name:function(){return 'Taro'}},x=0;\n" + hasil + "\nconsole.log(b)")
    out = subprocess.run([node, uji], capture_output=True, text=True).stdout.strip()
    assert out == "Namanya `Taro ${bukan kode}, z1 ya", out
print("  ok: inject literal dan template; tanda kutip, backtick, dan ${ di terjemahan di-escape")

# ---------- pengaman: hasil rusak -> file asli dipertahankan ----------
asli_tutup = P.js_tutup
P.__dict__["js_tutup"] = lambda teks, kutip: teks          # tiru escape yang rusak
try:
    lap, hasil = inject()
finally:
    P.__dict__["js_tutup"] = asli_tutup
assert hasil == src and lap.dipakai == 0 and lap.dilewati and "dikembalikan ke asli" in lap.dilewati[0][2], lap.dilewati
if node:
    asli_kerangka, asli_tpl = P.js_kerangka, P.js_tutup_tpl
    P.__dict__["js_kerangka"] = lambda s: ""                  # lewati cek kerangka: tinggal cek node
    P.__dict__["js_tutup_tpl"] = lambda teks: teks + "`"
    try:
        lap, hasil = inject()
    finally:
        P.__dict__["js_kerangka"] = asli_kerangka
        P.__dict__["js_tutup_tpl"] = asli_tpl
    assert hasil == src and "sintaks" in lap.dilewati[0][2], lap.dilewati
print("  ok: kode di luar teks berubah atau sintaks tidak sah -> file .js dibiarkan asli dan dilaporkan")
print("LULUS")
