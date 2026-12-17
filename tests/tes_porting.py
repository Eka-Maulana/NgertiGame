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
print("  ok: plugin pemblokir sentuh MV, shim process")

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
print("  ok: templat Unity per versi")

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
