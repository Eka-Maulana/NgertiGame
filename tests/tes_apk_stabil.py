"""Uji perbaikan APK web supaya lebih ringan: audio kembar yang tidak dipakai engine di HP tidak ikut ke APK.
Pakai: python tests/tes_apk_stabil.py <folder_kerja>"""
import os, sys, io, struct, zipfile, shutil, contextlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()


def tulis(p, data):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


# Potongan AudioManager.audioFileExt sesuai kode asli engine
INTI_MV = ("AudioManager.audioFileExt = function() {\n    if (WebAudio.canPlayOgg() && !Utils.isMobileDevice()) {\n"
           "        return '.ogg';\n    } else {\n        return '.m4a';\n    }\n};\n")
INTI_MZ = 'AudioManager.audioFileExt = function() {\n    return ".ogg";\n};\n'


def game(nama, engine, inti, plugin=None):
    root = os.path.join(R, nama, "www") if engine == "MV" else os.path.join(R, nama)
    tulis(os.path.join(root, "index.html"), "<!DOCTYPE html><html><head></head><body><script src='js/main.js'></script></body></html>")
    tulis(os.path.join(root, "js", "main.js"), "")
    tulis(os.path.join(root, "js", "plugins.js"), "var $plugins = [];")
    tulis(os.path.join(root, "js", "rpg_managers.js" if engine == "MV" else "rmmz_managers.js"), inti)
    tulis(os.path.join(root, "data", "System.json"), '{"gameTitle": "Uji Audio", "switches": []}')
    if plugin:
        tulis(os.path.join(root, "js", "plugins", "Suara.js"), plugin)
    for rel in ("audio/bgm/Tema.ogg", "audio/bgm/Tema.m4a", "audio/se/Klik.ogg", "audio/me/Menang.M4A",
                "audio/me/menang.ogg", "audio/bgs/Hujan.rpgmvo", "audio/bgs/Hujan.rpgmvm", "audio/se/Pintu.m4a"):
        tulis(os.path.join(root, rel), b"x" * 1000)
    return root


mv = game("AudioMV", "MV", INTI_MV)
assert P.format_audio_hp(mv, "MV") == "m4a"
assert P.audio_kembar_dibuang(mv, "MV") == {"audio/bgm/tema.ogg", "audio/me/menang.ogg", "audio/bgs/hujan.rpgmvo"}
mz = game("AudioMZ", "MZ", INTI_MZ)
assert P.format_audio_hp(mz, "MZ") == "ogg"
assert P.audio_kembar_dibuang(mz, "MZ") == {"audio/bgm/tema.m4a", "audio/me/menang.m4a", "audio/bgs/hujan.rpgmvm"}
# plugin yang mengganti format sendiri, kode engine yang tidak dikenali, atau engine lain: tidak ada yang dibuang
assert P.audio_kembar_dibuang(game("AudioPlugin", "MZ", INTI_MZ, "AudioManager.audioFileExt = function(){return '.m4a';};"), "MZ") == set()
assert P.audio_kembar_dibuang(game("AudioMin", "MV", "AudioManager.audioFileExt=function(){return x?'.ogg':'.m4a'}"), "MV") == set()
assert P.audio_kembar_dibuang(mz, "TYRANO") == set()
print("  ok: audio kembar yang dibuang (MV pakai m4a, MZ pakai ogg, tanpa kembaran tetap ada)")


def axml_mini(strings):
    isi, offs = bytearray(), []
    for s in strings:
        offs.append(len(isi))
        b = s.encode("utf-8")
        isi += bytes([len(s), len(b)]) + b + b"\0"
    while len(isi) % 4:
        isi += b"\0"
    hs = 28
    s_start = hs + 4 * len(strings)
    pool = struct.pack("<HHIIIIII", 0x0001, hs, s_start + len(isi), len(strings), 0, 0x100, s_start, 0) + \
        struct.pack(f"<{len(strings)}I", *offs) + bytes(isi)
    return struct.pack("<HHI", 0x0003, 8, 8 + len(pool)) + pool


tpl = os.path.join(R, "pembungkus.apk")
with zipfile.ZipFile(tpl, "w") as z:
    z.writestr("AndroidManifest.xml", axml_mini(["manifest", P.PAKET_TEMPLAT, P.LABEL_TEMPLAT]))
    z.writestr("classes.dex", b"dex\n035\0")
    z.writestr("res/drawable-nodpi-v4/ikon.png", b"\x89PNG\r\n\x1a\n")
os.environ["OCT_PEMBUNGKUS"] = tpl
for folder, ada, tidak in (("AudioMV", "Tema.m4a", "Tema.ogg"), ("AudioMZ", "Tema.ogg", "Tema.m4a")):
    pr = P.siapkan_game(os.path.join(R, folder))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        P.aksi_apk_web(pr, {"sumber": "asli", "nama": "Uji Audio", "orientasi": "landscape", "layar": "normal",
                            "kontrol": "mati", "menu_ringan": False})
    log = buf.getvalue()
    hasil = P.file_apk_web(pr)
    if not os.path.exists(hasil):
        hasil = hasil[:-4] + "_belum_ditandatangani.apk"
    assert os.path.exists(hasil), log[-1500:]
    assert "Audio kembar tidak ikut: 3 file" in log, log[-1500:]
    with zipfile.ZipFile(hasil) as z:
        nm = set(z.namelist())
        android_js = z.read("assets/www/oct_android.js").decode()
    assert "assets/www/audio/bgm/" + ada in nm and "assets/www/audio/bgm/" + tidak not in nm, sorted(nm)
    assert "assets/www/audio/se/Klik.ogg" in nm and "assets/www/audio/se/Pintu.m4a" in nm
    assert "audioFileExt" not in android_js                 # MV tetap memakai m4a bawaannya
print("  ok: APK web tanpa audio kembar")
print("LULUS tes_apk_stabil")
