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
print("LULUS")
