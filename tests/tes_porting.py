"""Uji menu Porting: pemeriksa kelayakan semua sampel, gerbang, cek 16 KB, ECFG Godot, game.love + tombol layar,
plugin pemblokir sentuh MV, dan (bila templat tersedia) APK LÖVE / Godot nyata.
Pakai: python tests/tes_porting.py <folder_kerja>
  NGERTI_TES_UNDUH=1        unduh APK LÖVE resmi (dicek SHA-256) dan bangun APK LÖVE - dipakai CI
  NGERTI_TES_LOVE=<apk>     pakai love.apk lokal
  NGERTI_TES_GODOT=<versi>  ambil templat Android Godot versi itu (±90 MB, sebagian dari paket resmi) & bangun APK"""
import os, sys, io, json, struct, zipfile, shutil, subprocess, contextlib, zlib, re
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
unduh = os.environ.get("NGERTI_TES_UNDUH") == "1"
if not unduh and not os.environ.get("NGERTI_TES_GODOT"):
    os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
subprocess.run([sys.executable, os.path.join(D, "buat_sampel.py"), R], capture_output=True, check=True)
import penerjemah as P
P.muat_pengaturan()

# 1) semua sampel bisa diperiksa tanpa error; putusan & jalur masuk akal
hasil = {}
for n in sorted(os.listdir(R)):
    p = os.path.join(R, n)
    if os.path.isdir(p) and not n.startswith(("_", ".")):
        lap = P.periksa_porting(p)
        assert lap["putusan"] in ("bisa", "bersyarat", "tidak"), lap
        assert lap["putusan"] != "tidak" or lap["alasan"], f"{n}: 'tidak' tanpa alasan"
        hasil[n] = (lap["engine"], lap["putusan"], lap["jalur"])
assert hasil["Rm2kGame"][1:] == ("bisa", "easyrpg"), hasil["Rm2kGame"]
for n, (e, put, jal) in hasil.items():
    if e in ("MV", "MZ", "TYRANO"):
        assert (put, jal) == ("bisa", "web"), (n, put, jal)
    if e in ("RGSS", "RENPY", "KIRIKIRI"):
        assert jal == "pemutar", (n, jal)
    if e in ("NSCRIPTER", "SIGLUS", "BGI", "UNREAL"):
        assert put == "tidak", (n, put)
print(f"  ok: {len(hasil)} sampel diperiksa ({sum(1 for v in hasil.values() if v[1] != 'tidak')} bisa/bersyarat)")

# 2) Unity: Mono -> bersyarat (versi terbaca), IL2CPP -> tidak; GameMaker YYC -> tidak; LÖVE versi 0.10 -> tidak
u = os.path.join(R, "_u", "UjiUnity"); os.makedirs(os.path.join(u, "Uji_Data", "Managed"))
with open(os.path.join(u, "Uji_Data", "globalgamemanagers"), "wb") as f:
    f.write(b"\0" * 20 + b"2019.4.31f1\0" + b"\0" * 64)
open(os.path.join(u, "Uji_Data", "Managed", "Assembly-CSharp.dll"), "wb").write(b"MZ")
lap = P.periksa_porting(u)
assert lap["engine"] == "UNITY" and lap["versi"] == "2019.4.31f1" and lap["putusan"] == "bersyarat" and lap["jalur"] == "unity", lap
open(os.path.join(u, "GameAssembly.dll"), "wb").write(b"MZ")
assert P.periksa_porting(u)["putusan"] == "tidak"
assert P.gerbang_porting(u, "unity") is None
g = os.path.join(R, "_u", "UjiGM"); os.makedirs(g)
with open(os.path.join(g, "data.win"), "wb") as f:
    isi = b"GEN8" + struct.pack("<I", 4) + b"\0" * 4 + b"CODE" + struct.pack("<I", 0) + b"STRG" + struct.pack("<I", 4) + b"\0" * 4
    f.write(b"FORM" + struct.pack("<I", len(isi)) + isi)
assert P.gm_yyc(os.path.join(g, "data.win")) is True
lg = P.periksa_porting(g)
assert lg["putusan"] == "tidak" and "YYC" in lg["alasan"][0], lg
lv = os.path.join(R, "UjiLove"); os.makedirs(lv)
open(os.path.join(lv, "main.lua"), "w").write('function love.keypressed(k) print("tekan", k) end\nfunction love.draw() love.graphics.print("hai", 10, 10) end\n')
open(os.path.join(lv, "conf.lua"), "w").write('function love.conf(t) t.version = "11.4"; t.title = "Uji Lucu" end\n')
lap = P.periksa_porting(lv)
assert (lap["engine"], lap["putusan"], lap["jalur"], lap["versi"]) == ("LOVE", "bisa", "love", "11.4"), lap
lv0 = os.path.join(R, "_u", "Love010"); os.makedirs(lv0)
open(os.path.join(lv0, "main.lua"), "w").write("x=1\n")
open(os.path.join(lv0, "conf.lua"), "w").write('function love.conf(t) t.version = "0.10.2" end\n')
assert P.periksa_porting(lv0)["putusan"] == "tidak"
print("  ok: Unity Mono/IL2CPP, GameMaker YYC, LÖVE 11/0.10")

# 3) ELF 16 KB
def elf(align):
    h = bytearray(64 + 56)
    h[:4], h[4], h[5] = b"\x7fELF", 2, 1
    struct.pack_into("<Q", h, 32, 64); struct.pack_into("<HH", h, 54, 56, 1)
    struct.pack_into("<IIQQQQQQ", h, 64, 1, 5, 0, 0, 0, 0, 0, align)
    return bytes(h)
assert P.elf_rata_16k(elf(16384)) is True and P.elf_rata_16k(elf(4096)) is False and P.elf_rata_16k(b"bukan") is None
print("  ok: cek 16 KB ELF")

# 4) ECFG Godot: tambah autoload, entri lama utuh, entri sama diganti
def ecfg(pasangan):
    out = b"ECFG" + struct.pack("<I", len(pasangan))
    for k, v in pasangan:
        out += struct.pack("<I", len(k)) + k + struct.pack("<I", len(v)) + v
    return out
asli = ecfg([(b"application/config/name", struct.pack("<II", 4, 3) + b"Abc\0"), (b"autoload/Lama", struct.pack("<II", 4, 1) + b"x\0\0\0")])
baru = P.godot_ecfg_tambah(asli, "autoload/NgertiPad", "*res://ngerti_pad.gd", 4)
baru = P.godot_ecfg_tambah(baru, "autoload/NgertiPad", "*res://ngerti_pad.gd", 4)
assert struct.unpack_from("<I", baru, 4)[0] == 3 and baru.count(b"autoload/NgertiPad") == 1 and b"*res://ngerti_pad.gd" in baru
assert P._cl_godot(["--a", "bc"]) == struct.pack("<I", 2) + struct.pack("<I", 3) + b"--a" + struct.pack("<I", 2) + b"bc"
for skrip in (P.GD_PAD_4, P.GD_PAD_3):
    assert "__TATA__" in skrip and not any(b.startswith("    ") for b in skrip.splitlines())
print("  ok: project.binary (autoload), _cl_ Godot")

# 5) game.love: main.lua asli dipindah, pembungkus + pad dimasukkan; Lua bisa dikompilasi (bila luajit ada)
gl = os.path.join(R, "_u", "game.love")
n = P.buat_game_love(P.love_sumber(lv), gl)
with zipfile.ZipFile(gl) as z:
    nm = set(z.namelist())
    assert {"main.lua", "ngerti_main_asli.lua", "ngerti_pad.lua", "conf.lua"} <= nm, nm
    assert b"ngerti_main_asli.lua" in z.read("main.lua") and b"love.keypressed" in z.read("ngerti_main_asli.lua")
    pad_lua = z.read("ngerti_pad.lua")
if shutil.which("luajit"):
    tmp = os.path.join(R, "_u", "pad.lua"); open(tmp, "wb").write(pad_lua)
    r = subprocess.run(["luajit", "-bl", tmp], capture_output=True)
    assert r.returncode == 0, r.stderr
print("  ok: game.love + tombol layar Lua")

# 6) MV: plugin pemblokir sentuh dimatikan, plugin lain utuh; shim process ada di skrip Android
pj = b'// x\nvar $plugins =\n[{"name":"DisableMouse","status":true,"parameters":{}},{"name":"YEP_Core","status":true,"parameters":{}}];\n'
data, mati = P.matikan_plugin_mouse(pj)
assert mati == ["DisableMouse"] and b'"name": "YEP_Core", "status": true' in data and b'"status": false' in data, data
assert P.matikan_plugin_mouse(b"var $plugins = [];")[1] == []
assert "window.process" in P._js_android("MV", False)
# main.js MZ membaca process.mainModule.filename begitu 'process' berupa objek (isPathRandomized)
if shutil.which("node"):
    uji = ("var window=globalThis;delete globalThis.process;" + P._js_android("MZ", False)
           + "if(!(typeof process==='object'&&process.mainModule.filename.startsWith('/private/var')===false))throw 1;"
           + "require('process').exit(0);")      # penjaga layar memakai setInterval: node tidak keluar sendiri
    r = subprocess.run(["node", "-e", uji], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    # require tiruan (seperti JoiPlay): plugin NW.js (Steamworks) tidak menghentikan game, RPG Maker tetap bukan NW.js
    js = os.path.join(R, "oct_android.js")
    open(js, "w", encoding="utf-8").write(P._js_android("MV", False))
    uji = ("const vm=require('vm');const ctx={setTimeout,setInterval,clearInterval,Proxy,Symbol,Error,String,Array};"
           "ctx.window=ctx;ctx.AudioManager={};ctx.Utils={isNwjs:function(){return typeof require==='function'&&typeof process==='object';}};"
           "vm.createContext(ctx);vm.runInContext(require('fs').readFileSync(process.argv[1],'utf8'),ctx);"
           "vm.runInContext(\"if(Utils.isNwjs()!==false)throw 'nwjs';var gw=require('./greenworks');if(gw.initAPI()!==undefined)throw 'gw';"
           "if(require('path').join('a','b/','c.txt')!=='a/b/c.txt')throw 'path';if(require('fs').existsSync('x'))throw 'fs';"
           "require('nw.gui').Window.get().on('close',function(){});if((gw.getStatsInt('a')>5)!==false||String(gw)!=='')throw 'stub';"
           "clearInterval(0);\",ctx);process.exit(0);")
    r = subprocess.run(["node", "-e", uji, js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    # MV: skala layar dari area yang terlihat (clientWidth/Height), bukan innerWidth/Height yang bisa lebih besar
    uji = ("const vm=require('vm');const ctx={setTimeout,setInterval,clearInterval,Proxy,Symbol,Error,String,Array,Math};"
           "ctx.window=ctx;ctx.innerWidth=1640;ctx.innerHeight=900;ctx.document={documentElement:{clientWidth:1568,clientHeight:720}};"
           "ctx.addEventListener=()=>{};ctx.AudioManager={};ctx.Utils={isNwjs:()=>false};"
           "ctx.Graphics={_stretchEnabled:true,_width:1280,_height:720,_canvas:{},_updateAllElements(){},"
           "_updateRealScale(){this._realScale=Math.min(window.innerWidth/this._width,window.innerHeight/this._height);}};"
           "vm.createContext(ctx);vm.runInContext(require('fs').readFileSync(process.argv[1],'utf8'),ctx);"
           "ctx.Graphics._updateRealScale();if(Math.abs(ctx.Graphics._realScale-1)>1e-9)process.exit(3);process.exit(0);")
    r = subprocess.run(["node", "-e", uji, js], capture_output=True, text=True)
    assert r.returncode == 0, (r.returncode, r.stderr)
    # plugin resolusi mengganti _updateRealScale sendiri (kanvas kebesaran) -> penjaga mengecilkan skala sampai pas
    uji = ("const vm=require('vm');const ctx={setTimeout,setInterval,clearInterval,Proxy,Symbol,Error,String,Array,Math};"
           "ctx.window=ctx;ctx.innerWidth=1640;ctx.innerHeight=900;ctx.document={documentElement:{clientWidth:1568,clientHeight:720}};"
           "ctx.addEventListener=()=>{};ctx.AudioManager={};ctx.Utils={isNwjs:()=>false};"
           "ctx.Graphics={_stretchEnabled:true,_width:1280,_height:720,_realScale:1,_updateAllElements(){},"
           "_canvas:{getBoundingClientRect(){return {width:1280*ctx.Graphics._realScale,height:720*ctx.Graphics._realScale};}},"
           "_updateRealScale(){}};"
           "vm.createContext(ctx);vm.runInContext(require('fs').readFileSync(process.argv[1],'utf8'),ctx);"
           "ctx.Graphics._updateRealScale=function(){this._realScale=1.6;};ctx.Graphics._updateRealScale();"
           "ctx.__ngertiPasLayar();const s=ctx.Graphics._realScale;"
           "if(!(1280*s<=1568+0.01&&720*s<=720+0.01&&s>0.99))process.exit(4);"
           "ctx.__ngertiPasLayar();if(ctx.Graphics._realScale!==s)process.exit(5);process.exit(0);")
    r = subprocess.run(["node", "-e", uji, js], capture_output=True, text=True)
    assert r.returncode == 0, (r.returncode, r.stderr)
    # MZ, stretch dimatikan, plugin resolusi mengganti skala setelah skrip kita (kasus ekam: 1120x630 di 820x360)
    open(js, "w", encoding="utf-8").write(P._js_android("MZ", False))
    uji = ("const vm=require('vm');const ctx={setTimeout,setInterval,clearInterval,Proxy,Symbol,Error,String,Array,Math};"
           "ctx.window=ctx;ctx.innerWidth=820;ctx.innerHeight=360;ctx.document={documentElement:{clientWidth:820,clientHeight:360}};"
           "ctx.addEventListener=()=>{};ctx.AudioManager={};ctx.Utils={isNwjs:()=>false};"
           "ctx.Graphics={_stretchEnabled:false,_width:1120,_height:630,_realScale:1,_updateAllElements(){},"
           "_canvas:{getBoundingClientRect(){return {width:1120*ctx.Graphics._realScale,height:630*ctx.Graphics._realScale};}},"
           "_updateRealScale(){this._realScale=1;}};"
           "vm.createContext(ctx);vm.runInContext(require('fs').readFileSync(process.argv[1],'utf8'),ctx);"
           "ctx.Graphics._updateRealScale=function(){this._realScale=1;};ctx.Graphics._updateRealScale();"
           "ctx.__ngertiPasLayar();if(!ctx.Graphics._updateRealScale.__ngerti)process.exit(6);"
           "ctx.Graphics._updateRealScale();const s=ctx.Graphics._realScale;"
           "if(Math.abs(s-Math.min(820/1120,360/630))>1e-6)process.exit(7);process.exit(0);")
    r = subprocess.run(["node", "-e", uji, js], capture_output=True, text=True)
    assert r.returncode == 0, (r.returncode, r.stderr)
print("  ok: plugin pemblokir sentuh MV, shim process & require, skala layar MV dari area terlihat")

# 7) APK LÖVE nyata
src = os.environ.get("NGERTI_TES_LOVE")
if unduh or (src and os.path.isfile(src)):
    P.pasang_plugin("love", None if unduh else src)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ok = P.aksi_apk_love(lv, {"nama": "Uji Lucu"})
    print(buf.getvalue()[-400:])
    f = P.file_apk_porting(lv)
    if not os.path.exists(f):
        f = f[:-4] + "_belum_ditandatangani.apk"
    assert os.path.exists(f), "APK LÖVE tidak dibuat"
    with zipfile.ZipFile(f) as z:
        man = z.read("AndroidManifest.xml")
        st = P.axml_string(man)
        paket = P.nama_paket_game("UjiLove")
        assert paket in st and "Uji Lucu" in st and "org.love2d.android.GameActivity" in st
        assert "org.love2d.android" not in st
        assert "assets/game.love" in z.namelist() and not any(x.startswith("lib/x86") for x in z.namelist())
        _, n_sudah = P.arsc_atur_bool(z.read("resources.arsc"), "embed", True)
        assert n_sudah >= 1
        el = {k: a for _p, _h, _n, a, k in P._axml_elemen(man) if k}
        assert P.AXML_ATTR_CONFIG_CHANGES in el["org.love2d.android.GameActivity"]
    print("  ok: APK LÖVE (embed, paket, label, ARM saja)")
else:
    print("  (APK LÖVE dilewati: tanpa NGERTI_TES_UNDUH/NGERTI_TES_LOVE)")

# 7b) tata letak tombol: dibersihkan (aksi tidak bisa disusupi), diperiksa, dan dipakai skrip pad
t = P.rapikan_tata({"ukuran": 9, "tombol": [{"id": "a", "x": 5, "label": '"]..os.exit()', "aksi": ["jahat"]}, {"id": "menu", "tampil": False}]})
assert t["ukuran"] == 0.25 and all(b["id"] != "menu" for b in t["tombol"])
ta = next(b for b in t["tombol"] if b["id"] == "a")
assert ta["x"] == 1.0 and '"' not in ta["label"] and "jahat" not in ta["aksi"]
assert P.cek_tata_pad(P.TATA_PAD_BAWAAN) == [] and P.cek_tata_pad(P.TATA_PAD_BAWAAN, 20 / 9) == []
w = P.cek_tata_pad({"ukuran": 0.07, "tombol": [{"id": "a", "x": 0.12, "y": 0.62}]})
assert any("kecil" in x for x in w) and any("bertumpuk" in x for x in w)
assert '"tampil"' not in json.dumps(P.rapikan_tata(None)) and P.rapikan_tata("x") is P.TATA_PAD_BAWAAN
print("  ok: tata letak tombol")

# 7c) pemeriksa terjemahan ketat
c = P.cek_ketat
assert c(r"\C[2]あ\C[0]", r"\ C[2]a\C[0]") == ["kode_rusak"] and c(r"\C[2]x", "C[2]x") == ["kode_rusak"]
assert c(r"\N[1]さん", "￥N[1]-san") == ["kode_rusak"] and c(r"\C[2]x", r"\C[2]y") == []
assert c("<b>強い</b>", "<b>kuat") == ["tag_timpang"] and c("[color=red]赤[/color]", "[color=red]merah[/color]") == []
assert c("{i}あ{/i}{w}", "{i}a{/i}{w}") == [] and c("あ", "ok ✓", True) == ["sjis"] and c("あ", "ok é", True) == []
assert "kode_rusak" in P.LABEL_MUTU and "sjis" in P.LABEL_MUTU and "RM2K" in P.MESIN_SJIS
print("  ok: pemeriksa ketat")

# 7d) templat Unity per versi (alur GitHub Actions): pasang dari berkas, unduh 404 -> langkah membuat, berkas alur ada
fake = os.path.join(R, "_tpl_unity.apk")
with zipfile.ZipFile(fake, "w") as z:
    z.writestr("AndroidManifest.xml", b"\x03\x00\x08\x00" + b"ngertipencatat")
    z.writestr("classes.dex", b"dex\n035")
    z.writestr("lib/armeabi-v7a/libunity.so", b"\x7fELF" + b"\0" * 64 + b"2019.4.31f1_abc")
    z.writestr("lib/armeabi-v7a/libmonobdwgc-2.0.so", b"\x7fELF")
    z.writestr("assets/bin/Data/Managed/mscorlib.dll", b"MZ")
assert P.cek_templat_unity(fake, "2019.4.31f1")[0], P.cek_templat_unity(fake, "2019.4.31f1")
assert not P.cek_templat_unity(fake, "2020.3.1f1")[0]
tp = P.pasang_templat_unity("2019.4.31f1", fake)
assert P.templat_unity_terpasang("2019.4.31f1") == tp and P.daftar_templat_unity()[0][0] == "2019.4.31f1"
assert P.templat_unity_terpasang("2021.3.1f1") is None and P.templat_unity_terpasang("../../x") is None
class _R404:
    status_code = 404
    headers = {}
lama_get = P._http.get
P._http.get = lambda *a, **k: _R404()
try:
    P.pasang_templat_unity("2021.3.1f1")
    raise AssertionError("harus TemplatBelumAda")
except P.TemplatBelumAda as e:
    assert "templat-unity.yml" in str(e) and "2021.3.1f1" in str(e)
finally:
    P._http.get = lama_get
assert P.daftar_plugin()["unity"]["jenis"] == "templat_versi"
alur = os.path.join(os.path.dirname(D), ".github", "workflows", "templat-unity.yml")
isi_alur = open(alur, encoding="utf-8").read()
assert "NgertiTemplat.Bangun" in isi_alur and "UNITY_LICENSE" in isi_alur and "--prerelease" in isi_alur
assert "aktivasi_unity.sh" in isi_alur and "UNITY_LICENSE_AKTIF" in isi_alur and "uji_aktivasi_saja" in isi_alur
sk = os.path.join(os.path.dirname(D), "templat", "aktivasi_unity.sh")
assert subprocess.run(["bash", "-n", sk]).returncode == 0
cs = open(os.path.join(os.path.dirname(D), "templat", "unity_kosong", "Assets", "Editor", "NgertiTemplat.cs"), encoding="utf-8").read()
assert "Mono2x" in cs and "public static void Bangun()" in cs and "-keluaran" in cs
assert "add-mask" in isi_alur and "MethodParameters" in isi_alur and "_templat_ada_pencatat(f)" in isi_alur
# Pencatat tanpa kelas anonim/lambda: D8 Unity 2019.x crash pada MethodParameters tanpa nama.
pj = open(os.path.join(os.path.dirname(D), "templat", "unity_kosong", "pencatat", "src", "id", "ngertigame",
                       "catat", "Pencatat.java"), encoding="utf-8").read()
assert not re.search(r"new\s+[\w.]+\s*\([^;{]*\)\s*\{", pj) and "->" not in pj and "::" not in pj
# Pencatat menangkap crash yang mematikan proses seketika: tulis segera, penjaga crash Java, alasan keluar Android
# (tombstone crash native di Android 12) pada jalan berikutnya.
assert "setDefaultUncaughtExceptionHandler" in pj and "getHistoricalProcessExitReasons" in pj and "getTraceInputStream" in pj
assert "Thread.sleep(1500)" not in pj and "Alasan keluar: " in pj and "SDK_INT >= 30" in pj
print("  ok: templat Unity per versi")


def axml_mini(strings):
    isi, offs = bytearray(), []
    for s_ in strings:
        offs.append(len(isi))
        b = s_.encode("utf-8")
        isi += bytes([len(s_), len(b)]) + b + b"\0"
    while len(isi) % 4:
        isi += b"\0"
    s_start = 28 + 4 * len(strings)
    pool = struct.pack("<HHIIIIII", 0x0001, 28, s_start + len(isi), len(strings), 0, 0x100, s_start, 0) + \
        struct.pack(f"<{len(strings)}I", *offs) + bytes(isi)
    elemen = b""
    for el, attr in (("manifest", [("package", 2)]), ("application", [("label", len(strings) - 1)])):
        if el not in strings:
            continue
        ext = struct.pack("<IIHHHHHH", 0xFFFFFFFF, strings.index(el), 20, 20, len(attr), 0, 0, 0)
        for an, v in attr:
            ext += struct.pack("<IIIHBBI", 0xFFFFFFFF, strings.index(an), v, 8, 0, 0x03, v)
        elemen += struct.pack("<HHIII", 0x0102, 16, 16 + len(ext), 1, 0xFFFFFFFF) + ext
    return struct.pack("<HHI", 0x0003, 8, 8 + len(pool) + len(elemen)) + pool + elemen


# 7d2) APK Unity dari templat: nama paket resources.arsc ikut diganti (UnityPlayer memanggil
# getIdentifier("game_view_content_description", "string", getPackageName()); dulu id 0 -> game tertutup saat dibuka),
# DLL paket dari game, modul khusus PC & UnitySubsystems tidak dibawa, boot.config & ScriptingAssemblies.json
# disesuaikan, Application.Quit di kelas Steam dilewati.
sys.path.insert(0, D)
import apk_unity_sintetis as US
PK_TPL = "com.ngertigame.templatunity"
tpl_u = os.path.join(R, "_tpl_unity_2021.apk")
with zipfile.ZipFile(tpl_u, "w") as z:
    z.writestr("AndroidManifest.xml", axml_mini(["manifest", "package", PK_TPL, PK_TPL + ".ngertipencatat", "application", "label",
                                                  "com.unity3d.player.UnityPlayerActivity", "Templat Unity"]))
    z.writestr("resources.arsc", US.buat_arsc(PK_TPL, {"app_name": "Templat Unity", "game_view_content_description": "Game view"}))
    z.writestr("classes.dex", b"dex\n035")
    z.writestr("lib/armeabi-v7a/libunity.so", b"\x7fELF" + b"\0" * 64 + b"2021.3.17f1_abc")
    z.writestr("lib/armeabi-v7a/libmonobdwgc-2.0.so", b"\x7fELF")
    z.writestr("assets/bin/Data/boot.config", "wait-for-native-debugger=0\nandroidStartInFullscreen=1\ngc-max-time-slice=3\n")
    z.writestr("assets/bin/Data/ScriptingAssemblies.json", json.dumps({
        "names": ["UnityEngine.dll", "UnityEngine.CoreModule.dll", "UnityEngine.AndroidJNIModule.dll", "UnityEngine.UI.dll",
                  "Unity.TextMeshPro.dll", "Unity.Services.Core.dll"], "types": [2, 2, 2, 16, 16, 16]}))
    for f in ("unity default resources", "Resources/unity_builtin_extra", "level0", "unity_app_guid"):
        z.writestr("assets/bin/Data/" + f, b"tpl")
    for f in ("UnityEngine.dll", "UnityEngine.CoreModule.dll", "UnityEngine.AndroidJNIModule.dll", "UnityEngine.UI.dll",
              "Unity.TextMeshPro.dll", "Unity.Services.Core.dll", "mscorlib.dll", "System.Core.dll"):
        z.writestr("assets/bin/Data/Managed/" + f, b"MZtpl")
gu = os.path.join(R, "_u", "PanasUnity"); gd = os.path.join(gu, "PanasUnity_Data")
for sub in ("Managed", "Plugins/x86_64", "Resources", "UnitySubsystems/OpenVR", "StreamingAssets"):
    os.makedirs(os.path.join(gd, sub))
bs_u = struct.pack("<i", 1) + b"\0" * 40 + struct.pack("<ii", 1, 2)          # BuildSettings: ..., m_GraphicsAPIs [Direct3D11]
ps_u = bytes(range(16)) + b"\0\1\0\0" + struct.pack("<i", 4) + b"\0" * 20      # PlayerSettings: GUID, 3 bool, orientasi Auto
ggm_u = US.buat_serialized_objek(19, [(129, ps_u), (141, bs_u), (30, b"\2" * 12)])
open(os.path.join(gd, "globalgamemanagers"), "wb").write(ggm_u)
ser_b = US.buat_serialized_objek(19, [(28, b"t" * 70000)])
os.makedirs(os.path.join(gd, "StreamingAssets", "aa", "StandaloneWindows64"))
open(os.path.join(gd, "StreamingAssets", "aa", "StandaloneWindows64", "a.bundle"), "wb").write(US.buat_ufs([("CAB-a", ser_b, 4)]))
os.makedirs(os.path.join(gu, "DlcBundles", "StandaloneWindows64"))
open(os.path.join(gu, "DlcBundles", "StandaloneWindows64", "dlc.bundle"), "wb").write(US.buat_ufs([("CAB-d", ser_b, 4)]))
import base64
ex_u = base64.b64encode(b"\x07xx" + b'{"m_Hash":"ab","m_Crc":3735928559,"m_BundleSize":9}').decode()
open(os.path.join(gd, "StreamingAssets", "aa", "catalog.json"), "w").write(json.dumps({
    "m_LocatorId": "AddressablesMainContentCatalog", "m_InternalIdPrefixes": [],
    "m_InternalIds": ["{UnityEngine.AddressableAssets.Addressables.RuntimePath}\\StandaloneWindows64\\a.bundle",
                      "DlcBundles\\StandaloneWindows64\\dlc.bundle", "Assets/Scenes/Judul.unity",
                      "DlcBundles\\StandaloneWindows64\\hilang.bundle"],
    "m_ExtraDataString": ex_u, "m_EntryDataString": "AAAA"}))
open(os.path.join(gd, "level0"), "wb").write(US.buat_serialized(5, 17, isi=b"game-level0"))
open(os.path.join(gd, "sharedassets0.resS"), "wb").write(b"\x13\0\0\0tekstur mentah")
os.makedirs(os.path.join(gd, "StreamingAssets", "aa"), exist_ok=True)
open(os.path.join(gd, "StreamingAssets", "aa", "x.bundle"), "wb").write(b"UnityFS\0" + b"\0" * 64)
open(os.path.join(gd, "boot.config"), "w").write("gfx-enable-gfx-jobs=1\ngfx-enable-native-gfx-jobs=1\n"
                                                 "wait-for-native-debugger=1\nvr-enabled=0\nbuild-guid=abc123\n")
open(os.path.join(gd, "ScriptingAssemblies.json"), "w").write(json.dumps({
    "names": ["UnityEngine.dll", "UnityEngine.CoreModule.dll", "UnityEngine.NVIDIAModule.dll", "UnityEngine.UI.dll",
              "Unity.TextMeshPro.dll", "com.rlabrecque.steamworks.net.dll", "Assembly-CSharp.dll"],
    "types": [2, 2, 2, 16, 16, 16, 16]}))
for f in ("UnityEngine.dll", "UnityEngine.CoreModule.dll", "UnityEngine.NVIDIAModule.dll", "UnityEngine.UI.dll",
          "Unity.TextMeshPro.dll", "com.rlabrecque.steamworks.net.dll", "mscorlib.dll"):
    open(os.path.join(gd, "Managed", f), "wb").write(b"MZgame")
dll_steam = US.buat_dll_steam(datapath=True)
open(os.path.join(gd, "Managed", "Assembly-CSharp.dll"), "wb").write(dll_steam)
open(os.path.join(gd, "Plugins", "x86_64", "steam_api64.dll"), "wb").write(b"MZ")
open(os.path.join(gd, "UnitySubsystems", "OpenVR", "UnitySubsystemsManifest.json"), "w").write("{}")
open(os.path.join(gd, "Resources", "unity default resources"), "wb").write(b"pc")
open(os.path.join(gd, "StreamingAssets", "data.txt"), "w").write("x")
# ikon game PC: dari <Game>.exe (PNG 256 px dipilih), cadangan Resources/UnityPlayer.png
png_ikon = b"\x89PNG\r\n\x1a\n" + b"ikon-besar" * 20
dib_ikon = struct.pack("<IiiHHIIiiII", 40, 16, 32, 1, 32, 0, 0, 0, 0, 0, 0) + b"\0" * (16 * 16 * 4 + 64)
open(os.path.join(gd, "Resources", "UnityPlayer.png"), "wb").write(b"\x89PNG\r\n\x1a\n" + b"cadangan" * 20)
assert P.ikon_unity(gd, gu).endswith("UnityPlayer.png")
open(os.path.join(gu, "PanasUnity.exe"), "wb").write(US.buat_exe_ikon([(32, 32, 32, dib_ikon), (0, 0, 32, png_ikon)]))
open(os.path.join(gu, "UnityCrashHandler64.exe"), "wb").write(b"MZ")
ik_u = P.ikon_unity(gd, gu)
assert ik_u.endswith(".png") and open(ik_u, "rb").read() == png_ikon, ik_u
ico_u = P.ikon_dari_exe(os.path.join(gu, "PanasUnity.exe").replace("PanasUnity.exe", "PanasUnity.exe"))
assert ico_u == (png_ikon, ".png")
open(os.path.join(R, "_ikon_dib.exe"), "wb").write(US.buat_exe_ikon([(16, 16, 32, dib_ikon)]))
ico_d = P.ikon_dari_exe(os.path.join(R, "_ikon_dib.exe"))
assert ico_d[1] == ".ico" and ico_d[0][:6] == struct.pack("<HHH", 0, 1, 1) and ico_d[0].endswith(dib_ikon)
assert P.ikon_dari_exe(os.path.join(gu, "UnityCrashHandler64.exe")) is None
lama_tt = P._tandatangani
P._tandatangani = lambda p: True
try:
    with contextlib.redirect_stdout(io.StringIO()) as keluar_u:
        assert P.aksi_apk_unity(gu, {"templat": tpl_u, "nama": "Panas"}), "APK Unity gagal dibuat"
finally:
    P._tandatangani = lama_tt
apk_u = P.file_apk_porting(gu)
with zipfile.ZipFile(apk_u) as z:
    nm_u = set(z.namelist())
    arsc_u = z.read("resources.arsc")
    paket_u = P.nama_paket_game("PanasUnity")
    assert [n for _i, n in P.arsc_paket(arsc_u)] == [paket_u], P.arsc_paket(arsc_u)
    assert P.arsc_cari_id(arsc_u, paket_u, "string", "game_view_content_description") == 0x7F010001
    assert P.arsc_cari_id(z.read("resources.arsc"), PK_TPL, "string", "game_view_content_description") == 0
    assert z.getinfo("resources.arsc").compress_type == 0
    assert paket_u in P.axml_string(z.read("AndroidManifest.xml"))
    md = "assets/bin/Data/Managed/"
    # mesin & pustaka sistem: versi Android templat; paket & kode game: versi game
    for f in ("UnityEngine.dll", "UnityEngine.CoreModule.dll", "mscorlib.dll", "UnityEngine.AndroidJNIModule.dll", "System.Core.dll"):
        assert z.read(md + f) == b"MZtpl", f
    for f in ("UnityEngine.UI.dll", "Unity.TextMeshPro.dll", "com.rlabrecque.steamworks.net.dll"):
        assert z.read(md + f) == b"MZgame", f
    assert md + "UnityEngine.NVIDIAModule.dll" not in nm_u
    assert sum(1 for n in z.namelist() if n == md + "UnityEngine.UI.dll") == 1
    assert not any("UnitySubsystems" in n or "steam_api" in n or "Plugins/" in n for n in nm_u)
    assert z.read("assets/data.txt") == b"x" and z.read("assets/bin/Data/sharedassets0.resS") == b"\x13\0\0\0tekstur mentah"
    # target platform data PC (19 / 5) -> Android (13); isi lain tidak berubah
    for f, asli in (("globalgamemanagers", ggm_u), ("level0", US.buat_serialized(5, 17, isi=b"game-level0"))):
        b_ = z.read("assets/bin/Data/" + f)
        lt = P.unity_letak_target(b_[:128], len(b_))
        assert lt and lt[1] == 13 and len(b_) == len(asli), (f, lt)
        if f == "level0":
            assert b_[:lt[0]] == asli[:lt[0]] and b_[lt[0] + 4:] == asli[lt[0] + 4:]
    # BuildSettings.m_GraphicsAPIs Direct3D11 -> OpenGL ES 3; isi lain sama
    g_ = z.read("assets/bin/Data/globalgamemanagers")
    _c, aw_, uk_ = P.unity_objek_serial(g_)[2]
    assert _c == 141 and g_[aw_ + uk_ - 4:aw_ + uk_] == struct.pack("<i", 11)
    assert len(g_) == len(ggm_u) and g_[60:64] == struct.pack("<i", 13)
    _c, aw_, _u = P.unity_objek_serial(g_)[1]
    assert _c == 129 and g_[aw_ + 20:aw_ + 24] == struct.pack("<i", 3), "orientasi mendatar (LandscapeLeft)"
    assert sum(a_ != b_ for a_, b_ in zip(g_, ggm_u)) == 3, "hanya target, API & orientasi yang berubah"
    # bundle (StreamingAssets/aa dan DlcBundles di folder game) bertarget Android, katalog menunjuk ke assets/aa
    for nb in ("assets/aa/StandaloneWindows64/a.bundle", "assets/aa/DlcBundles/StandaloneWindows64/dlc.bundle"):
        pb_ = os.path.join(R, "_bundle_uji.bundle")
        open(pb_, "wb").write(z.read(nb))
        ub_ = P.UfsBundle(pb_)
        nd_ = ub_.baca_node(0)
        assert P.unity_letak_target(nd_[:256], len(nd_))[1] == 13 and nd_[64:] == ser_b[64:], nb
        assert z.getinfo(nb).compress_type == 0
    kat_u = json.loads(z.read("assets/aa/catalog.json"))
    assert kat_u["m_InternalIds"][:3] == ["{UnityEngine.AddressableAssets.Addressables.RuntimePath}/StandaloneWindows64/a.bundle",
                                          "{UnityEngine.AddressableAssets.Addressables.RuntimePath}/DlcBundles/StandaloneWindows64/dlc.bundle",
                                          "Assets/Scenes/Judul.unity"], kat_u["m_InternalIds"]
    ex2_u = base64.b64decode(kat_u["m_ExtraDataString"])
    assert len(ex2_u) == len(base64.b64decode(ex_u)) and b'"m_Crc":0 ' in ex2_u and b"3735928559" not in ex2_u
    assert kat_u["m_EntryDataString"] == "AAAA"
    # Application.dataPath -> persistentDataPath di assembly game (simpanan bisa ditulis)
    m_dp = P.DotNetMeta(z.read(md + "Assembly-CSharp.dll"))
    assert [m_dp.s(r_[1]) for r_ in m_dp.tabel[0x0A]] == ["Quit", "Quit", "get_persistentDataPath"]
    assert z.read("assets/bin/Data/unity default resources") == b"tpl"
    boot_u = z.read("assets/bin/Data/boot.config").decode()
    assert "androidStartInFullscreen=1" in boot_u and "build-guid=abc123" in boot_u and "wait-for-native-debugger=0" in boot_u
    assert "gfx-enable" not in boot_u and "vr-enabled" not in boot_u
    sa_u = json.loads(z.read("assets/bin/Data/ScriptingAssemblies.json"))
    assert "UnityEngine.NVIDIAModule.dll" not in sa_u["names"] and "UnityEngine.AndroidJNIModule.dll" in sa_u["names"]
    assert "Assembly-CSharp.dll" in sa_u["names"] and "Unity.Services.Core.dll" not in sa_u["names"]
    assert len(sa_u["names"]) == len(sa_u["types"]) and sa_u["types"][sa_u["names"].index("Assembly-CSharp.dll")] == 16
    # Application.Quit() di SteamManager.Awake jadi NOP, Quit(int) jadi pop+NOP; kelas lain & OnApplicationQuit tetap
    cs_u = z.read(md + "Assembly-CSharp.dll")
    assert len(cs_u) > len(dll_steam)
    badan = [cs_u[o:o + l] for o, l in P.DotNetMeta(cs_u).badan_method()]
    assert badan[0] == bytes.fromhex("1726") + b"\0" * 5 + bytes.fromhex("1626") + b"\0" * 4 + b"\x2a", badan[0].hex()
    assert badan[1] == badan[2] == bytes.fromhex("280100000a2a")
assert "SteamManager.Awake" in keluar_u.getvalue() and "NVIDIAModule" in keluar_u.getvalue()
assert "Target data game diubah ke Android" in keluar_u.getvalue() and "aa/x.bundle" in keluar_u.getvalue()
assert "hilang.bundle" in keluar_u.getvalue() and "API grafis" in keluar_u.getvalue() and "Lokasi simpanan" in keluar_u.getvalue()
assert "Target 2 asset bundle" in keluar_u.getvalue(), keluar_u.getvalue()
assert P.unity_tambal_api_grafis(US.buat_serialized_objek(13, [(141, b"\0" * 8 + struct.pack("<iii", 2, 21, 11))])) == {}
assert P.unity_datapath_ke_persistent(US.buat_dll_steam())[1] == 0
assert P.unity_katalog_android("bukan json", R, R) is None
assert P.unity_tambal_orientasi(US.buat_serialized_objek(13, [(129, b"\1" * 44)])) == {}      # bukan pola PlayerSettings

# 7d3) nama scene & alamat Addressables tidak ikut diterjemahkan di teks kode (dulu "Title" -> "Judul":
# "Scene 'Judul' couldn't be loaded")
def _st(t):
    b_ = t.encode()
    return struct.pack("<i", len(b_)) + b_ + b"\0" * ((-len(b_)) % 4)
gk = os.path.join(R, "_u", "KunciUnity", "Kunci_Data")
os.makedirs(os.path.join(gk, "StreamingAssets", "aa"))
open(os.path.join(gk, "globalgamemanagers"), "wb").write(US.buat_serialized_objek(19, [
    (129, b"\0" * 40), (141, struct.pack("<i", 2) + _st("Assets/Scenes/Title.unity") + _st("Assets/Scenes/Main.unity")
                         + b"\0" * 20 + struct.pack("<ii", 1, 2))]))
open(os.path.join(gk, "StreamingAssets", "aa", "catalog.json"), "w").write(json.dumps({
    "m_InternalIds": ["Assets/Scenes/Ending.unity", "{x}/a.bundle"],
    "m_KeyDataString": base64.b64encode(b"\x02\0\0\0\0\x07\0\0\0Gallery").decode()}))
kunci_u = P.unity_nama_kunci(os.path.dirname(gk))
assert {"Title", "Main", "Ending", "Assets/Scenes/Title.unity", "Gallery"} <= kunci_u, kunci_u
ent_u = [{"file": "Kunci_Data/Managed/Assembly-CSharp.dll::us", "path": "us/1", "original": "Title"},
         {"file": "Kunci_Data/Managed/Assembly-CSharp.dll::us", "path": "us/2", "original": "Title Screen"},
         {"file": "level0::b", "path": "b/1", "original": "Title"},
         {"file": "x::lit", "path": "s/1", "original": "Gallery"}]
kunci_u2, scene_u = P.unity_nama_kunci(os.path.dirname(gk), dengan_scene=True)
assert kunci_u2 == kunci_u and "Title" in scene_u and "Gallery" not in scene_u
ent_u.append({"file": "level0::b", "path": "b/2", "original": "Gallery"})
at_u = {"kategori": P.KATEGORI_AKTIF_BAWAAN, "nama_kunci": kunci_u, "nama_scene": scene_u}
ko_u = P.aturan_unity_konteks(at_u, ent_u)
# kode: scene & alamat; aset: hanya nama scene (label "Gallery" di aset tetap diterjemahkan)
assert set(ko_u) == {id(ent_u[0]), id(ent_u[2]), id(ent_u[3])} and all("nama_scene" in v for v in ko_u.values()), ko_u
assert P.aturan_unity_konteks(dict(at_u, kategori=P.KATEGORI_AKTIF_BAWAAN - {"nama_scene"}), ent_u) == {}
print("  ok: nama scene & alamat Addressables dilindungi dari terjemahan teks kode")
assert P.unity_letak_target(b"UnityFS" + b"\0" * 100) is None and P.unity_letak_target(b"\0" * 128) is None
assert P.unity_letak_target(US.buat_serialized(19)[:128], 999) is None          # ukuran tidak cocok: bukan data Unity
assert P.unity_letak_target(US.buat_serialized(13, 17)[:128])[1] == 13
assert P.unity_lewati_quit_steam(b"MZ bukan dll") == (b"MZ bukan dll", [])
assert P.unity_lewati_quit_steam(P.unity_lewati_quit_steam(dll_steam)[0])[1] == []      # sudah dilewati: tidak berubah lagi
assert P.unity_gabung_scripting_assemblies("bukan json", "", set()) is None
assert P.unity_gabung_boot_config("a=1\nhdr-display-enabled=1\n", "hdr-display-enabled=0\n")[0] == "hdr-display-enabled=0\na=1\n"
d_log = P.diagnosa_log("E AndroidRuntime: FATAL EXCEPTION: main\nCaused by: android.content.res.Resources$NotFoundException: "
                       "String resource ID #0x0\n\tat com.unity3d.player.UnityPlayer.GetGlViewContentDescription\n")
assert any("Resource aplikasi" in j for j, _s, _b in d_log), d_log
assert any("CRASH_NATIVE" in j or "native" in j for j, _s, _b in P.diagnosa_log("Keluar: x · Alasan keluar: CRASH_NATIVE (crash native)"))
print("  ok: APK Unity (orientasi mendatar, API grafis, bundle & katalog Addressables, simpanan, ikon dari .exe, target data Android, paket resources.arsc, DLL paket dari game, boot.config, Steam Quit)")

# 7e) pembaca log porting (aturan lokal; AI tidak dipanggil di tes)
log = ("I/Unity ( 1): Initialize engine version: 2019.4.31f1\nE/Unity ( 1): DllNotFoundException: steam_api64\n"
       "E/Unity ( 1): MissingMethodException: Method not found\nW/Unity ( 1): WARNING: Shader Unsupported: 'X'\n"
       "F/libc ( 1): Fatal signal 11 (SIGSEGV)\nI/Unity ( 1): Loading libunity.so\n")
judul = [j for j, _s, _b in P.diagnosa_log(log)]
assert judul[0] == "Pustaka Windows tidak ada: steam_api64" and "Game memakai Steam" in judul
assert "Versi DLL tidak cocok" in judul and "Shader tidak didukung HP" in judul and "Game tertutup paksa (crash)" in judul
assert P.diagnosa_log("I/Unity: Loading libunity.so\nI/Unity: ok") == []
f_log = os.path.join(R, "log_uji.txt"); open(f_log, "w", encoding="utf-8").write(log)
h = P.baca_log_porting(f_log, pakai_ai=False)
assert len(h["aturan"]) == 5 and h["ai"] == ""
print("  ok: pembaca log porting")

# 7f) Ren'Py: pemilihan templat, pemeriksa templat, ganti paket di resources.arsc, perakit APK
import tarfile
pilih = P.pilih_templat_renpy
ada = ["7.4.11", "7.8.7", "8.0.3", "8.2.3", "8.3.7"]
assert pilih("8.3.7", ada) == ("8.3.7", "")
assert pilih("8.1.3", ada)[0] == "8.2.3" and "lebih baru" in pilih("8.1.3", ada)[1]
assert pilih("8.4.1", ada)[0] == "8.3.7" and "LEBIH LAMA" in pilih("8.4.1", ada)[1]
assert pilih("7.5.3", ada)[0] == "7.8.7"
assert pilih("8", ada)[0] == "8.3.7" and pilih("7", ada)[0] == "7.8.7"
assert pilih("6.99.14", ada)[0] is None and pilih("", ada)[0] is None
assert pilih("8.3.7", ["7.4.11"])[0] is None


def _arsc_uji(nama):
    pk = struct.pack("<HHI", 0x0200, 288, 288) + struct.pack("<I", 0x7F) + nama.encode("utf-16-le").ljust(256, b"\0") \
        + b"\0" * 20
    return struct.pack("<HHII", 0x0002, 12, 12 + len(pk), 1) + pk


ar = P.arsc_ganti_paket(_arsc_uji("com.ngertigame.templatrenpy"), "com.ngertigame.templatrenpy", "com.oct.uji.g123456")
assert len(ar) == len(_arsc_uji("x")) and "com.oct.uji.g123456".encode("utf-16-le") in ar
try:
    P.arsc_ganti_paket(ar, "org.lain", "x.y")
    raise AssertionError("paket yang tidak ada harus ditolak")
except ValueError:
    pass


def _private_uji(versi):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        isi = b"\xe3\0\0\0" + (versi + ".25031702").encode() + b"z\x05Second Star"
        ti = tarfile.TarInfo("renpy/vc_version.pyc")
        ti.size = len(isi)
        t.addfile(ti, io.BytesIO(isi))
    return b.getvalue()


def templat_renpy_uji(path, versi, dasar=None):
    """Templat Ren'Py tiruan: manifest/arsc dari APK nyata `dasar` (bila ada) + isi khas RAPT."""
    with zipfile.ZipFile(path, "w") as z:
        if dasar:
            with zipfile.ZipFile(dasar) as d:
                for n in d.namelist():
                    if n.startswith(("AndroidManifest.xml", "resources.arsc", "res/", "classes")):
                        z.writestr(n, d.read(n))
        z.writestr("assets/private.mp3", _private_uji(versi))
        z.writestr("assets/x-renpy/x-common/x-00start.rpy", b"# mesin")
        z.writestr("lib/arm64-v8a/librenpython.so", b"\x7fELF" + b"\0" * 60)
        z.writestr("lib/x86_64/librenpython.so", b"\x7fELF" + b"\0" * 60)
        z.writestr("assets/x-game/x-script.rpyc", b"RPYC-TEMPLAT")
        z.writestr("assets/x-game/x-" + P.RPY_LOADER + "c", b"RPYC-LOADER")
        z.writestr("assets/x-android.json", json.dumps({"package": "x", "name": "NgertiRenPy"}))


tr = os.path.join(R, "renpy_tpl.apk")
templat_renpy_uji(tr, "8.3.7")
ok, pesan, info = P.cek_templat_renpy(tr, "8.1.3")
assert ok and info["versi"] == "8.3.7" and info["loader"] and info["abi"] == ["arm64-v8a", "x86_64"], pesan
assert not P.cek_templat_renpy(tr, "7.4.11")[0]                       # beda generasi (Python 2 vs 3)
with zipfile.ZipFile(tr, "a") as z:
    z.writestr("assets/ngerti_templat.json", json.dumps({"engine": "renpy", "versi": "8.3.6"}))
assert P.cek_templat_renpy(tr)[2]["versi"] == "8.3.6"                  # penanda templat diutamakan
bukan = os.path.join(R, "bukan.apk")
with zipfile.ZipFile(bukan, "w") as z:
    z.writestr("assets/game.love", b"x")
assert not P.cek_templat_renpy(bukan)[0]

# game Ren'Py tiruan (distribusi PC)
rg = os.path.join(R, "UjiRenpy")
os.makedirs(os.path.join(rg, "renpy"))
os.makedirs(os.path.join(rg, "game", "images"))
os.makedirs(os.path.join(rg, "game", "saves"))
os.makedirs(os.path.join(rg, "game", "bab"))
open(os.path.join(rg, "renpy", "vc_version.py"), "w").write("version = '8.3.7.25031702'\nversion_tuple = (8, 3, 7, 25031702)\n")
open(os.path.join(rg, "UjiRenpy.py"), "w").write("# peluncur\n")
open(os.path.join(rg, "UjiRenpy.exe"), "wb").write(b"MZ")
open(os.path.join(rg, "game", "script.rpy"), "w").write('label start:\n    "Halo"\n')
open(os.path.join(rg, "game", "script.rpyc"), "wb").write(b"RPYC-GAME")
open(os.path.join(rg, "game", "bab", "dua.rpy"), "w").write('label dua:\n    "Dua"\n')   # tanpa .rpyc
open(os.path.join(rg, "game", "images", "bg.png"), "wb").write(b"\x89PNG\r\n\x1a\n" + b"\0" * 64)
open(os.path.join(rg, "game", "saves", "1-1-LT1.save"), "wb").write(b"save")
open(os.path.join(rg, "game", P.RPY_LOADER), "w").write(P.RPY_LOADER_ISI)
open(os.path.join(rg, "game", P.RPY_DATA), "w").write('{"Halo": "Hai"}')
lap = P.periksa_porting(rg)
assert lap["engine"] == "RENPY" and lap["jalur"] == "renpy" and lap["putusan"] == "bisa", lap
assert lap["versi"] == "8.3.7" and any("bab/dua.rpy" in x for x in lap["peringatan"]), lap["peringatan"]
assert P.renpy_skrip_tanpa_rpyc(os.path.join(rg, "game")) == ["bab/dua.rpy"]
assert P._nama_aset_renpy("gui/bar/a.png") == "assets/x-game/x-gui/x-bar/x-a.png"

dasar = os.environ.get("NGERTI_TES_LOVE") or P.plugin_terpasang("love")
nyata = os.environ.get("NGERTI_TES_RENPY")
if nyata or (dasar and os.path.isfile(dasar)):
    if not nyata:
        templat_renpy_uji(tr, "8.3.7", dasar)
    tpl = nyata or tr
    vt = P.cek_templat_renpy(tpl)[2].get("versi") or "8.3.7"
    open(os.path.join(rg, "renpy", "vc_version.py"), "w").write(
        "version = '%s.25031702'\nversion_tuple = (%s, 25031702)\n" % (vt, vt.replace(".", ", ")))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ok = P.aksi_apk_renpy(rg, {"templat": tpl, "nama": "Uji Renpy"})
    keluaran = buf.getvalue()
    assert ok, keluaran[-800:]
    f = P.file_apk_porting(rg)
    with zipfile.ZipFile(f) as z, zipfile.ZipFile(tpl) as zt:
        nm = set(z.namelist())
        paket = P.nama_paket_game("UjiRenpy")
        man = z.read("AndroidManifest.xml")
        assert P._axml_paket(man) == paket and "Uji Renpy" in P.axml_string(man)
        arsc = z.read("resources.arsc")
        assert paket.encode("utf-16-le") in arsc, "paket resources.arsc belum diganti"
        assert z.read("assets/x-game/x-script.rpyc") == b"RPYC-GAME"          # isi game, bukan templat
        assert z.read("assets/x-game/x-" + P.RPY_LOADER + "c") == zt.read("assets/x-game/x-" + P.RPY_LOADER + "c")
        assert "assets/x-game/x-" + P.RPY_LOADER not in nm and "assets/x-game/x-script.rpy" not in nm
        assert "assets/x-game/x-bab/x-dua.rpy" in nm and "assets/x-game/x-" + P.RPY_DATA in nm
        assert z.getinfo("assets/x-game/x-images/x-bg.png").compress_type == 0
        assert z.getinfo("assets/x-game/x-script.rpyc").compress_type == 0
        assert not any("x-saves" in n or n.endswith((".keystore", ".exe")) for n in nm)
        assert "assets/ngerti_templat.json" not in nm and not any(n.startswith("lib/x86") for n in nm)
        assert json.loads(z.read("assets/x-android.json"))["package"] == paket
        assert z.read("assets/private.mp3") == zt.read("assets/private.mp3")
    assert "tanpa .rpyc" in keluaran
    print("  ok: APK Ren'Py (" + ("templat nyata" if nyata else "templat tiruan") + "): x-game, loader, paket arsc, kompresi")
else:
    print("  (APK Ren'Py dilewati: tanpa NGERTI_TES_LOVE/NGERTI_TES_RENPY)")
sk = os.path.join(os.path.dirname(D), "templat", "bangun_renpy.sh")
assert subprocess.run(["bash", "-n", sk]).returncode == 0
isi_sk = open(sk, encoding="utf-8").read()
assert "RPY_LOADER_ISI" in isi_sk and "android_build" in isi_sk and "ngerti_templat.json" in isi_sk
alur_r = open(os.path.join(os.path.dirname(D), ".github", "workflows", "templat-renpy.yml"), encoding="utf-8").read()
assert "bangun_renpy.sh" in alur_r and "cek_templat_renpy" in alur_r and "templat-renpy" in alur_r
# runner GitHub tidak lagi membawa JDK 8 (RAPT 7.x/8.0/8.1 gagal di Java baru)
assert re.search(r"setup-java@v\d+[\s\S]*java-version:[\s\S]*\b8\b[\s\S]*\b21\b", alur_r)
assert "NGERTI_CERMIN_MAVEN" in alur_r
_sk = open(os.path.join(os.path.dirname(D), "templat", "bangun_renpy.sh"), encoding="utf-8").read()
_cm = open(os.path.join(os.path.dirname(D), "templat", "gradle", "cermin_maven.gradle"), encoding="utf-8").read()
assert "cermin_maven.gradle" in _sk and "trap" in _sk and "BUILD SUCCESSFUL" in _sk and 'rm -f "$RAPT"/bin/*.apk' in _sk
assert "maven-central.storage-download.googleapis.com" in _cm and "repo.maven.apache.org" in _cm and "addFirst" in _cm
assert "versi_ndk_diminta" in _sk and "No version of NDK matched" in open(os.path.join(os.path.dirname(D), "templat", "versi_ndk.sh"), encoding="utf-8").read()
assert "unset ANDROID_NDK_HOME" in open(os.path.join(os.path.dirname(D), "templat", "bangun_renpy.sh"), encoding="utf-8").read()
assert "tidak ditemukan" in open(os.path.join(os.path.dirname(D), "templat", "bangun_renpy.sh"), encoding="utf-8").read()
assert P.URL_TEMPLAT_RENPY.format(v="8.3.7").endswith("/templat-renpy/renpy-8.3.7.apk")
assert P.daftar_plugin()["renpy"]["jenis"] == "templat_versi"
print("  ok: templat Ren'Py per versi")

# 8) APK Godot nyata (opsional, berat)
gv = os.environ.get("NGERTI_TES_GODOT")
if gv:
    pck = os.environ.get("NGERTI_TES_GODOT_PCK")
    gd = os.path.join(R, "UjiGodot"); os.makedirs(gd, exist_ok=True)
    shutil.copy(pck, os.path.join(gd, "UjiGodot.pck"))
    ok = P.aksi_apk_godot(gd, {"nama": "Uji Godot", "orientasi": "landscape", "unduh": True})
    f = P.file_apk_porting(gd)
    if not os.path.exists(f):
        f = f[:-4] + "_belum_ditandatangani.apk"
    with zipfile.ZipFile(f) as z:
        nm = z.namelist()
        assert "assets/project.binary" in nm and nm.count("assets/project.binary") == 1 and "assets/_cl_" in nm
        assert b"autoload/NgertiPad" in z.read("assets/project.binary")
    print("  ok: APK Godot")
print("LULUS tes_porting")
