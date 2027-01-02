"""Uji mode lancar otomatis (penerjemah_bagian/lancar_apk.py): pilihan & sisipan index.html, game.love, autoload Godot, Ren'Py, dan
simulasi jam tiruan MV/MZ/TyranoScript (tests/sim_lancar.js, bila node ada). LÖVE dijalankan dengan luajit bila ada.
Pakai: python tests/tes_lancar.py <folder_kerja>"""
import os, sys, io, json, struct, zipfile, shutil, subprocess, types, pickle, zlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()

# ---------- pilihan ----------
assert P.SET["apk_lancar"] == "otomatis" and P.mode_lancar() == "otomatis"
assert P.mode_lancar({"lancar": "hemat"}) == "hemat" and P.mode_lancar({"lancar": "entah"}) == "otomatis"
P.SET["apk_lancar"] = "penuh"
assert P.mode_lancar({}) == "penuh" and P.mode_lancar({"lancar": "mati"}) == "mati"
P.SET["apk_lancar"] = "otomatis"
assert P.konfigurasi_lancar({}, "MV") == {"engine": "MV", "mode": "otomatis"}
assert P.konfigurasi_lancar({"lancar": "mati"}, "MZ") is None and P.konfigurasi_lancar({}, "GODOT") is None
blok = P.blok_lancar({"engine": "MV", "mode": "hemat", "x": "</script>"})
assert blok.count(b"</script>") == 2 and blok.startswith(b"<!-- OCG_LANCAR -->") and blok.rstrip().endswith(b"<!-- /OCG_LANCAR -->")
print("  ok: pilihan mode lancar dan blok index.html")

# ---------- index.html: dipasang sekali, sebelum menu game; dibuang bila dimatikan ----------
html = (b"<!DOCTYPE html><html><head></head><body><script src='js/libs/pixi.js'></script><script src='js/main.js'></script></body></html>")
menu = {"engine": "MV", "gold": True}
a = P.sisip_ocg_web(html, None, menu_cfg=menu, lancar_cfg={"engine": "MV", "mode": "otomatis"})
b = P.sisip_ocg_web(a, None, menu_cfg=menu, lancar_cfg={"engine": "MV", "mode": "hemat"})
assert b.count(b"ocg_lancar.js") == 1 and b'"mode": "hemat"' in b and b.index(b"<!-- OCG_LANCAR -->") < b.index(b"<!-- OCG_MENU -->")
assert b.index(b"js/main.js") < b.index(b"js/ocg_lancar.js")
assert b"OCG_LANCAR" not in P.sisip_ocg_web(b, None, menu_cfg=menu)
print("  ok: sisipan index.html tidak menumpuk")

# ---------- LÖVE ----------
lv = os.path.join(R, "UjiLove"); os.makedirs(lv)
open(os.path.join(lv, "main.lua"), "w").write("langkah = 0\nfunction love.update(dt) langkah = langkah + 1 end\nfunction love.draw() end\n")
open(os.path.join(lv, "conf.lua"), "w").write("function love.conf(t) t.window.msaa = 8; t.window.title = 'Asli'; t.identity = 'uji' end\n")
def isi_love(mode, pad=False):
    f = os.path.join(R, "_u_%s_%d.love" % (mode, pad))
    P.buat_game_love(P.love_sumber(lv), f, pad=pad, lancar=mode)
    with zipfile.ZipFile(f) as z:
        assert len(z.namelist()) == len(set(z.namelist())), z.namelist()
        return {n: z.read(n) for n in z.namelist()}
mati = isi_love("mati")
assert "ngerti_lancar.lua" not in mati and b"msaa = 8" in mati["conf.lua"]
oto = isi_love("otomatis", True)
assert {"ngerti_lancar.lua", "ngerti_conf_asli.lua", "ngerti_main_asli.lua", "ngerti_pad.lua"} <= set(oto) and b"msaa = 8" in oto["ngerti_conf_asli.lua"]
if shutil.which("luajit"):
    w = os.path.join(R, "_lua"); os.makedirs(w)
    for n in ("conf.lua", "ngerti_conf_asli.lua", "ngerti_lancar.lua"):
        open(os.path.join(w, n), "wb").write(oto[n])
    for n in os.listdir(w):
        r = subprocess.run(["luajit", "-bl", os.path.join(w, n)], capture_output=True)
        assert r.returncode == 0, (n, r.stderr)
    open(os.path.join(w, "uji.lua"), "w").write("""
love = { filesystem = { load = loadfile, getInfo = function(n) local f = io.open(n); if f then f:close(); return {} end end } }
dofile("conf.lua")
local t = { window = {}, modules = {} }
love.conf(t)
assert(t.identity == "uji" and t.window.title == "Asli", "conf.lua asli tidak dijalankan")
print("conf ok msaa " .. tostring(t.window.msaa))
""")
    r = subprocess.run(["luajit", "uji.lua"], cwd=w, capture_output=True, text=True)
    assert r.returncode == 0 and "conf ok" in r.stdout, r.stdout + r.stderr
print("  ok: LÖVE (conf.lua dan main.lua asli tetap dipakai)")

# ---------- Godot ----------
def ecfg(pasangan):
    o = b"ECFG" + struct.pack("<I", len(pasangan))
    for k, v in pasangan:
        o += struct.pack("<I", len(k)) + k + struct.pack("<I", len(v)) + v
    return o
for v in (3, 4):
    assert P.gd_skrip_lancar(v, "penuh") is None and P.gd_skrip_lancar(v, "mati") is None
    for m in ("otomatis", "hemat"):
        s = P.gd_skrip_lancar(v, m)
        assert 'const MODE = "%s"' % m in s and "__" not in s.replace("__MODE__", "!!") and "!!" not in s
        assert not any(x.startswith("    ") for x in s.splitlines()), "indentasi GDScript harus tab"
        assert "_physics" not in "".join(x for x in s.splitlines() if not x.lstrip().startswith("#") and "ticks_per_second" in x)
assert P.gd_skrip_lancar(3, "hemat") != P.gd_skrip_lancar(4, "hemat")
print("  ok: skrip Godot 3 dan 4")

# ---------- Ren'Py ----------
class _Node(object):
    def __init__(self, **kw):
        self.__dict__.update(kw)
def _modul(n, **kw):
    m = types.ModuleType(n); m.__dict__.update(kw); sys.modules[n] = m
    return m
if "renpy" not in sys.modules:
    Init = type("Init", (_Node,), {"__module__": "renpy.ast"}); Python = type("Python", (_Node,), {"__module__": "renpy.ast"})
    PyCode = type("PyCode", (_Node,), {"__module__": "renpy.ast"})
    _modul("renpy"); _modul("renpy.ast", Init=Init, Python=Python, PyCode=PyCode)
isi = P.RPY_LANCAR_ISI
assert "__MODE__" in isi and P.renpy_lancar_rpyc([], "otomatis") is None and P.renpy_lancar_rpyc([("x", "x")], "mati") is None
print("  ok: Ren'Py (tanpa contoh .rpyc dan saat mati tidak dipasang)")

# ---------- simulasi jam tiruan ----------
node = shutil.which("node")
if node:
    js = os.path.join(R, "ocg_lancar.js")
    open(js, "w", encoding="utf-8").write(P.JS_OCG_LANCAR)
    r = subprocess.run([node, os.path.join(D, "sim_lancar.js"), js], capture_output=True, text=True, encoding="utf-8", timeout=180)
    print("\n".join(x for x in r.stdout.splitlines() if not x.startswith("      ")))
    assert r.returncode == 0 and "GAGAL" not in r.stdout, r.stdout[-3000:] + r.stderr[-2000:]
else:
    print("  lewati: simulasi MV/MZ (node tidak ada)")
print("LULUS tes_lancar")
