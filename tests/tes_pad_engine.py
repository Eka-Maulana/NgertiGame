"""Uji tombol layar + panel ATUR di mesin asli (Godot 4, Godot 3, LÖVE 11) dan lapisan Godot untuk APK hasil terjemahan.
Pakai: python tests/tes_pad_engine.py <folder_kerja>
  NGERTI_GODOT4=<path godot 4>  NGERTI_GODOT3=<path godot 3 headless>  NGERTI_LOVE=<path love>
Tanpa variabel itu bagian mesin dilewati (hanya uji bentuk skrip & lapisan APK)."""
import os, sys, json, shutil, struct, subprocess, types
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()
DATA = os.path.join(D, "data", "pad_engine")
tata = json.dumps(P.rapikan_tata(None))

# bentuk skrip: tanpa indentasi spasi (GDScript memakai tab), semua penanda terganti, fungsi versi lengkap
for v, s in ((4, P.GD_PAD_4), (3, P.GD_PAD_3)):
    assert s.count("__TATA__") == 2 and not any(b.startswith("    ") for b in s.splitlines()), v
    for f in ("_gambar_ulang", "_tandai", "_teks", "_baca_teks", "_tulis_teks", "_json_baca", "_json_tulis", "_jalankan_sel"):
        assert "func " + f + "(" in s, (v, f)
assert P.LUA_PAD.count("__TATA__") == 2 and "wheelmoved" in P.LUA_PAD and "love.mouse.isDown" in P.LUA_PAD
print("  ok: skrip tombol layar Godot 3/4 & LÖVE berisi panel ATUR, mouse dan gulir")

# lapisan Godot untuk Buat APK hasil terjemahan (file lepas di assets/)
akar = os.path.join(R, "gd_apk", "assets")
os.makedirs(os.path.join(akar, ".godot"))
pb = b"ECFG" + struct.pack("<I", 0)
open(os.path.join(akar, "project.binary"), "wb").write(pb)
open(os.path.join(akar, ".godot", "uid_cache.bin"), "wb").write(b"x")
pr = types.SimpleNamespace(engine="GODOT", root=akar, folder=os.path.join(R, "gd_apk"), kerja=os.path.join(R, "kerja"))
out = P.lapisan_apk_godot(pr, {}, {"pad_godot": True})
assert set(out) == {"assets/project.binary", "assets/ngerti_pad.gd"}, out
assert b"autoload/NgertiPad" in open(out["assets/project.binary"], "rb").read()
assert "DisplayServer" in open(out["assets/ngerti_pad.gd"], encoding="utf-8").read()     # Godot 4 (.godot/)
assert P.lapisan_apk_godot(pr, {}, {"pad_godot": False}) == {}
assert P.lapisan_apk_godot(types.SimpleNamespace(engine="UNITY", root=akar, folder=R, kerja=R), {}) == {}
print("  ok: APK Godot hasil terjemahan diberi autoload NgertiPad")


def jalan(cmd, cwd, tanda):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)
    keluar = r.stdout + r.stderr
    assert tanda in keluar and "SCRIPT ERROR" not in keluar and "Error:" not in keluar, keluar[-3000:]
    return keluar


for v, var in ((4, "NGERTI_GODOT4"), (3, "NGERTI_GODOT3")):
    exe = os.environ.get(var)
    if not exe:
        print(f"  [lewat] Godot {v}: {var} tidak diisi")
        continue
    d = os.path.join(R, f"godot{v}")
    os.makedirs(d)
    open(os.path.join(d, "ngerti_pad.gd"), "w", encoding="utf-8").write((P.GD_PAD_4 if v == 4 else P.GD_PAD_3).replace("__TATA__", tata))
    shutil.copy(os.path.join(DATA, f"uji_godot{v}.gd"), os.path.join(d, "uji.gd"))
    if v == 4:
        tscn = '[gd_scene format=3]\n\n[ext_resource type="Script" path="res://uji.gd" id="1"]\n\n[node name="Uji" type="Node"]\nscript = ExtResource("1")\n'
    else:
        tscn = '[gd_scene load_steps=2 format=2]\n\n[ext_resource path="res://uji.gd" type="Script" id=1]\n\n[node name="Uji" type="Node"]\nscript = ExtResource( 1 )\n'
    open(os.path.join(d, "main.tscn"), "w").write(tscn)
    open(os.path.join(d, "project.godot"), "w").write(
        f'config_version={5 if v == 4 else 4}\n\n[application]\nrun/main_scene="res://main.tscn"\n\n[autoload]\nNgertiPad="*res://ngerti_pad.gd"\n')
    env = dict(os.environ, HOME=os.path.join(R, f"home{v}"))
    r = subprocess.run([exe] + (["--headless"] if v == 4 else []) + ["--path", d], capture_output=True, text=True, errors="replace", timeout=120, env=env)
    k = r.stdout + r.stderr
    assert "UJI_OK" in k and "GAMBAR_SELESAI" in k and "SCRIPT ERROR" not in k, k[-3000:]
    for baris in ("accept=true", "atur=true", "tambah=8", "ganti=gulir:5", "selesai=true", "tampil=false", "reset=7"):
        assert baris.lower() in k.lower(), (v, baris, k[-2000:])
    print(f"  ok: Godot {v} asli menjalankan tombol layar + panel ATUR (tambah, ganti fungsi, geser, simpan, muat)")

exe = os.environ.get("NGERTI_LOVE")
if exe:
    d = os.path.join(R, "love")
    os.makedirs(d)
    open(os.path.join(d, "ngerti_pad.lua"), "w", encoding="utf-8").write(P.LUA_PAD.replace("__TATA__", P._lua_tabel(P.rapikan_tata(None))))
    shutil.copy(os.path.join(DATA, "uji_love.lua"), os.path.join(d, "main.lua"))
    env = dict(os.environ, XDG_DATA_HOME=os.path.join(R, "data_love"))   # HOME baru membuat fontconfig membangun cache lama
    log = os.path.join(R, "love.log")
    for _ in range(2):          # dua kali: berkas simpanan dari jalan pertama tidak boleh menggantikan modul ngerti_pad
        with open(log, "wb") as fl:
            subprocess.run(["bash", "-c", 'xvfb-run -a -s "-screen 0 1280x720x24" "$0" "$1" 2>&1 | cat', exe, d],
                           stdout=fl, stdin=subprocess.DEVNULL, timeout=120, env=env)
        k = open(log, encoding="utf-8", errors="replace").read()
        assert "UJI_OK" in k and "kp:z kr:z mp:2 wh:1" in k and "Error" not in k.replace("Error generated on device", ""), k[-3000:]
    print("  ok: LÖVE asli menjalankan tombol layar + panel ATUR (tombol keyboard, mouse kanan, gulir)")
else:
    print("  [lewat] LÖVE: NGERTI_LOVE tidak diisi")

# ---------- Artemis: gamepad layar ikut arsip patch saat Inject ----------
import hashlib, io, contextlib, re
sys.path.insert(0, D)


def pf8(files):
    names = [(k, k.replace("/", "\\").encode()) for k in files]
    isz = 4 + sum(4 + len(n) + 12 for _, n in names)
    pos, idx = 7 + isz, bytearray(struct.pack("<I", len(names)))
    for k, n in names:
        idx += struct.pack("<I", len(n)) + n + struct.pack("<III", 0, pos, len(files[k])); pos += len(files[k])
    key = hashlib.sha1(bytes(idx)).digest()
    out = bytearray(b"pf8" + struct.pack("<I", isz) + idx)
    for k, _ in names:
        out += bytes(b ^ key[i % 20] for i, b in enumerate(files[k]))
    return bytes(out)


AST = 'astver = 2.0\nast = {\n\tblock_00000 = {\n\t\ttext = { ja = { { name = {"春香"}, "おはよう、先輩！" } } },\n\t},\n}\n'
INIT = b"\xef\xbb\xbfgame_init = (game_init or 0) + 1\nfunction game_frame() game_n = (game_n or 0) + 1 end\ne:setEventHandler{onEnterFrame = \"game_frame\"}\n"
g = os.path.join(R, "ArtPad")
os.makedirs(g)
open(os.path.join(g, "root.pfs"), "wb").write(pf8({"script/main.ast": AST.encode(), "system/init.lua": INIT,
                                                    "system.ini": b"CAPTION=x\r\nWIDTH=1920\r\nHEIGHT=1080\r\n"}))
open(os.path.join(g, "Artemis.exe"), "wb").write(b"MZ")
pr = P.siapkan_game(g)
assert pr.engine == "ARTEMIS", pr.engine
assert P.art_ukuran_layar(pr) == (1920, 1080)
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_ekstrak(pr)
data = P.muat_entries(pr)
for e in data["entries"]:
    e["translation"] = re.sub(r"[^\x00-\x7f]+", "kata", e["original"])
P.simpan_teks(pr, data)
for putaran in (1, 2):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        P.aksi_inject(pr, None)
    assert "Gamepad layar NgertiGame ikut dipasang" in buf.getvalue(), buf.getvalue()[-2000:]
patch = os.path.join(g, "root.pfs.000")
assert os.path.exists(patch) and not os.path.exists(os.path.join(g, "root.pfs.001")), sorted(os.listdir(g))
ver, ents, key = P.pfs_indeks(patch)
isi = {n: P.pfs_baca(patch, off, size, key) for n, off, size in ents}
assert "script/main.ast" in isi and "system/init.lua" in isi, sorted(isi)
pngs = [n for n in isi if n.startswith("system/ngerti_pad/")]
assert len(pngs) == len(P.ART_PAD_TOMBOL) and all(isi[n][:8] == b"\x89PNG\r\n\x1a\n" for n in pngs), pngs
init = isi["system/init.lua"]
assert init.startswith(b"\xef\xbb\xbf-- NgertiGame") and init.endswith(INIT[3:]) and init.count(b"ngerti_pad_bingkai") >= 2
assert b"x = 1747" in init or b"x = 1728" in init        # posisi tombol mengikuti lebar 1920
print("  ok: Inject Artemis menambah gamepad layar ke arsip patch (init.lua asli tetap jalan sesudahnya)")

lua = shutil.which("lua5.1") or shutil.which("luajit")
if lua:
    f_init = os.path.join(R, "art_init.lua")
    open(f_init, "wb").write(init[3:])
    uji = os.path.join(R, "art_uji.lua")
    open(uji, "w").write(r"""
local log, mx, my, down, edge, handler = {}, 0, 0, false, false, nil
local E = {}
function E:tag(t) log[#log + 1] = t[1] end
function E:overrideKey(t) log[#log + 1] = "ovr:" .. t.key .. ":" .. t.status end
function E:getMousePoint() return mx, my end
function E:isDown(k) return k == 1 and down end
function E:isDownEdge(k) return k == 1 and edge end
function E:setEventHandler(t) if t.onEnterFrame then handler = t.onEnterFrame end end
e = setmetatable({}, {__index = E})
assert(loadfile(arg[1]))()
assert(handler == "ngerti_pad_bingkai" and game_init == 1, tostring(handler))
_G[handler]()
mx, my, down, edge = 1728, 842, true, true; _G[handler](); edge = false
down = false; _G[handler]()
local s = table.concat(log, " ")
assert(s:find("ovr:13:46") and s:find("ovr:13:16") and s:find("lyc"), s)
assert(game_n == 3, game_n)
print("LUA_OK")
""")
    r = subprocess.run([lua, uji, f_init], capture_output=True, text=True)
    assert "LUA_OK" in r.stdout, r.stdout + r.stderr
    print("  ok: gamepad Artemis di Lua 5.1 (tiruan mesin): tombol OK meniru Enter, frame game tetap dipanggil")
else:
    print("  [lewat] gamepad Artemis di Lua: lua5.1/luajit tidak ada")
print("LULUS")
