"""Uji Porting Godot: PCK tambahan (paket suara/musik/DLC tanpa project.binary) ikut ke APK, PCK utama dipilih
dengan benar, dan suara di luar .pck diperingatkan.
Pakai: python tests/tes_godot_pck_tambahan.py <folder_kerja>
  NGERTI_TES_GODOT_TPL=<android_release.apk>  bangun APK nyata dari templat lokal (opsional)"""
import os, sys, shutil, zipfile
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
sys.path.insert(0, os.path.join(D, "core"))
import fixtures as fx
import penerjemah as P
P.muat_pengaturan()

PB = b"ECFG" + b"\0" * 4                     # project.binary kosong (0 pengaturan)
g = os.path.join(R, "GameSuara")
# urutan abjad sengaja menaruh PCK suara lebih dulu
fx.make_pck(os.path.join(g, "Audio.pck"), {"music/bgm.ogg.import": b"[remap]\n", ".godot/imported/bgm.ogg-1.oggvorbisstr": b"S" * 64,
                                           "sfx/klik.wav.import": b"[remap]\nbaru\n"})
fx.make_pck(os.path.join(g, "Game.pck"), {"project.binary": PB, "main.tscn": b"x", "sfx/klik.wav.import": b"[remap]\nlama\n"})
fx.make_pck(os.path.join(g, "Kunci.pck"), {"a": b"x"}, dir_encrypted=True)

utama, tambahan, lain = P.gd_pck_porting(g)
assert os.path.basename(utama[0]) == "Game.pck", utama
assert [os.path.basename(p) for p, _ in tambahan] == ["Audio.pck"], tambahan
assert [os.path.basename(p) for p in lain] == ["Kunci.pck"], lain
gi = P.gd_info_porting(g)
assert gi["pck"].endswith("Game.pck") and not gi["terenkripsi"] and gi["suara_pck"] == 1, gi
lap = P.periksa_porting(g)
assert lap["putusan"] == "bisa", lap
assert any("Audio.pck" in x for x in lap["info"]), lap["info"]
assert any("Kunci.pck" in x for x in lap["peringatan"]), lap["peringatan"]
print("  ok: PCK utama & PCK tambahan dipilih benar")

# PCK tertanam di .exe didahulukan dari .pck lain yang juga berisi project.binary
g2 = os.path.join(R, "GameExe")
fx.make_pck(os.path.join(g2, "Game.exe"), {"project.binary": PB}, embed_prefix=b"MZ" + b"\0" * 62)
fx.make_pck(os.path.join(g2, "aaa_cadangan.pck"), {"project.binary": PB})
u2, t2, l2 = P.gd_pck_porting(g2)
assert u2[0].endswith("Game.exe") and not t2 and l2 and l2[0].endswith("aaa_cadangan.pck"), (u2, t2, l2)
print("  ok: PCK tertanam di .exe didahulukan")

# suara di luar .pck -> peringatan
g3 = os.path.join(R, "GameLuar")
fx.make_pck(os.path.join(g3, "Game.pck"), {"project.binary": PB, "main.tscn": b"x"})
fx.write(os.path.join(g3, "music", "lagu.ogg"), b"OggS")
gi3 = P.gd_info_porting(g3)
assert gi3["suara_pck"] == 0 and gi3["suara_luar"] == ["music/lagu.ogg"], gi3
lap3 = P.periksa_porting(g3)
assert any("music/lagu.ogg" in x for x in lap3["peringatan"]), lap3["peringatan"]
print("  ok: suara di luar .pck diperingatkan")

# file data lain di luar .pck diperingatkan; override.cfg ikut; file mesin/dokumen tidak dihitung
fx.write(os.path.join(g3, "video", "op.ogv"), b"x")
fx.write(os.path.join(g3, "override.cfg"), b"[display]\n")
fx.write(os.path.join(g3, "README.txt"), b"x")
fx.write(os.path.join(g3, "steam_api64.dll"), b"x")
gi3 = P.gd_info_porting(g3)
assert gi3["file_luar"] == ["music/lagu.ogg", "video/op.ogv"] and gi3["override"], gi3
lap3 = P.periksa_porting(g3)
assert any("video/op.ogv" in x for x in lap3["peringatan"]), lap3["peringatan"]
assert any("override.cfg" in x for x in lap3["info"]), lap3["info"]
print("  ok: file data di luar .pck diperingatkan, override.cfg dikenali")

tpl = os.environ.get("NGERTI_TES_GODOT_TPL")
if tpl:
    P.pasang_templat_godot(gi["versi"], tpl)
    P.aksi_apk_godot(g, {"nama": "Game Suara", "orientasi": "landscape", "unduh": False})
    f = P.file_apk_porting(g)
    if not os.path.exists(f):
        f = f[:-4] + "_belum_ditandatangani.apk"
    with zipfile.ZipFile(f) as z:
        nm = z.namelist()
        assert "assets/.godot/imported/bgm.ogg-1.oggvorbisstr" in nm and "assets/music/bgm.ogg.import" in nm, nm[-20:]
        assert z.read("assets/sfx/klik.wav.import") == b"[remap]\nbaru\n"
        assert nm.count("assets/sfx/klik.wav.import") == 1 and "assets/main.tscn" in nm and "assets/a" not in nm
    print("  ok: APK nyata membawa isi PCK tambahan")
    P.aksi_apk_godot(g3, {"nama": "Game Luar", "orientasi": "landscape", "unduh": False})
    f = P.file_apk_porting(g3)
    if not os.path.exists(f):
        f = f[:-4] + "_belum_ditandatangani.apk"
    with zipfile.ZipFile(f) as z:
        assert z.read("assets/override.cfg") == b"[display]\n"
    print("  ok: APK nyata membawa override.cfg")
print("LULUS tes_godot_pck_tambahan")
