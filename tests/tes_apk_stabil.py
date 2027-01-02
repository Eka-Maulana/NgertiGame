"""Uji perbaikan APK web supaya lebih ringan: audio kembar yang tidak dipakai engine di HP tidak ikut ke APK.
Pakai: python tests/tes_apk_stabil.py <folder_kerja>"""
import os, sys, io, json, struct, zipfile, shutil, contextlib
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

# ---------- teks game lebih jelas di APK: hanya bila "Pakai juga di APK" dinyalakan ----------
pr = P.siapkan_game(os.path.join(R, "AudioMZ"))
for pakai in (False, True):
    P.SET.update(teks_font="sans", teks_ukuran=110, teks_garis="tebal", apk_teks_jelas=pakai)
    with contextlib.redirect_stdout(io.StringIO()):
        P.aksi_apk_web(pr, {"sumber": "asli", "nama": "Uji Teks", "orientasi": "landscape", "layar": "normal",
                            "kontrol": "mati", "menu_ringan": False})
    hasil = P.file_apk_web(pr)
    if not os.path.exists(hasil):
        hasil = hasil[:-4] + "_belum_ditandatangani.apk"
    with zipfile.ZipFile(hasil) as z:
        nm = set(z.namelist())
        html = z.read("assets/www/index.html")
    assert ("assets/www/oct_font.js" in nm) == pakai and (b"oct_font.js" in html) == pakai, (pakai, sorted(nm)[:20])
P.SET.update(teks_font="asli", teks_ukuran=100, teks_garis="asli", apk_teks_jelas=False)
print("  ok: teks jelas ikut ke APK hanya bila dinyalakan")

# ---------- tawaran Kecilkan ukuran sebelum APK web, video 720p hanya untuk kompres kali itu ----------
pr = P.siapkan_game(os.path.join(R, "AudioMZ"))
tulis(os.path.join(pr.folder, "movies", "op.webm"), b"v" * 100)
dipanggil = []
asli_kompres = P.aksi_kompres


def kompres_palsu(p):
    dipanggil.append(P.SET.get("video_tinggi_maks"))
    shutil.copytree(p.folder, os.path.join(P.DIR_ANDROID, p.nama), dirs_exist_ok=True)


P.aksi_kompres = kompres_palsu
P.SET["video_tinggi_maks"] = 0
with contextlib.redirect_stdout(io.StringIO()):
    assert P._kompres_dulu(pr, {"kompres": False}) is False and not dipanggil
    P.aksi_apk_web(pr, {"kompres": True, "video_720": True, "nama": "Uji Audio", "orientasi": "landscape",
                        "layar": "normal", "kontrol": "mati", "menu_ringan": False})
assert dipanggil == [720] and P.SET["video_tinggi_maks"] == 0, (dipanggil, P.SET["video_tinggi_maks"])
assert P._ada_video(pr.folder) and not P._ada_video(os.path.join(pr.folder, "data"))
buf = io.StringIO()
with contextlib.redirect_stdout(buf):                  # salinan _android sudah ada: langsung dipakai, tanpa kompres lagi
    P.aksi_apk_web(pr, {"sumber": "kecil", "nama": "Uji Audio", "orientasi": "landscape", "layar": "normal",
                        "kontrol": "mati", "menu_ringan": False})
assert len(dipanggil) == 1 and "salinan yang sudah dikecilkan" in buf.getvalue()
P.aksi_kompres = asli_kompres
shutil.rmtree(os.path.join(P.DIR_ANDROID, pr.nama), ignore_errors=True)
print("  ok: Kecilkan ukuran ditawarkan sebelum APK web, video 720p tidak mengubah pengaturan")

# ---------- salinan _android (Kecilkan ukuran) dibuat SEBELUM Inject: APK tetap memakai teks hasil Inject ----------
pr = P.siapkan_game(os.path.join(R, "AudioMZ"))
kecil = os.path.join(P.DIR_ANDROID, pr.nama)
tulis(os.path.join(pr.folder, "data", "Map001.json"), '{"events": ["Hello"]}')
tulis(os.path.join(pr.folder, "img", "pictures", "Judul.png"), b"P" * 400)
tulis(os.path.join(pr.folder, "img", "pictures", "Latar.png"), b"L" * 400)
tulis(os.path.join(pr.folder, "js", "plugins", "Lama.js"), "// plugin yang nanti hilang")
shutil.rmtree(kecil, ignore_errors=True)
shutil.copytree(pr.folder, kecil)                       # potret saat dikompres: teks masih asli
tulis(os.path.join(kecil, "img", "pictures", "Judul.png"), b"p" * 100)   # media versi kecil
tulis(os.path.join(kecil, "img", "pictures", "Latar.png"), b"l" * 100)
os.remove(os.path.join(pr.folder, "js", "plugins", "Lama.js"))
for rel in ("data/Map001.json", "img/pictures/Judul.png"):          # Inject: teks & gambar terjemahan
    pr.cadangkan(os.path.join(pr.folder, *rel.split("/")))
tulis(os.path.join(pr.folder, "data", "Map001.json"), '{"events": ["Halo"]}')
tulis(os.path.join(pr.folder, "img", "pictures", "Judul.png"), b"T" * 500)
baru = os.path.join(pr.folder, "js", "plugins", "OCT_TeksLolos.js")
tulis(baru, "// plugin terjemahan")
pr.catat_baru(baru)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.aksi_apk_web(pr, {"sumber": "kecil", "nama": "Uji Segar", "orientasi": "landscape", "layar": "normal",
                        "kontrol": "mati", "menu_ringan": False})
hasil = P.file_apk_web(pr)
if not os.path.exists(hasil):
    hasil = hasil[:-4] + "_belum_ditandatangani.apk"
with zipfile.ZipFile(hasil) as z:
    nm = set(z.namelist())
    assert z.read("assets/www/data/Map001.json") == b'{"events": ["Halo"]}', buf.getvalue()[-1500:]
    assert z.read("assets/www/img/pictures/Judul.png") == b"T" * 500       # gambar terjemahan menang
    assert z.read("assets/www/img/pictures/Latar.png") == b"l" * 100       # media lain tetap versi kecil
    assert z.read("assets/www/js/plugins/OCT_TeksLolos.js") == b"// plugin terjemahan"
assert "assets/www/js/plugins/Lama.js" not in nm and "assets/www/apk_info.json" not in nm
assert "Teks & data diambil dari folder game" in buf.getvalue()
shutil.rmtree(kecil, ignore_errors=True)
pr.pulihkan_semua()
print("  ok: APK dari salinan _android memakai teks hasil Inject terbaru (media tetap versi kecil)")

# ---------- APK hasil terjemahan (RPG Maker MV/MZ, Tyrano dari APK) memakai lapisan yang sama dengan APK dari game PC ----------
apk_mv = os.path.join(R, "GameMvAndroid.apk")
with zipfile.ZipFile(apk_mv, "w") as z:
    z.writestr("AndroidManifest.xml", axml_mini(["manifest", "com.contoh.mv", "Game"]))
    z.writestr("classes.dex", b"dex\n035\0")
    z.writestr("assets/www/index.html", "<!DOCTYPE html><html><head></head><body><script src='js/main.js'></script></body></html>")
    z.writestr("assets/www/js/main.js", "")
    z.writestr("assets/www/js/plugins.js", "var $plugins = [];")
    z.writestr("assets/www/js/rpg_managers.js", INTI_MV)
    z.writestr("assets/www/data/System.json", '{"gameTitle": "Uji APK", "switches": ["", "CG Galeri 1"]}')
f_mv = os.path.join(R, "GameMvAndroid_apk")
P.apk_bongkar(apk_mv, f_mv)
pr = P.siapkan_game(f_mv)
assert pr.engine == "MV", pr.engine
P.SET.update(apk_mode_kontrol="gamepad", apk_cheat=True)
buf = io.StringIO()
stdin_lama, sys.stdin = sys.stdin, io.StringIO("")            # semua pertanyaan memakai jawaban bawaan
try:
    with contextlib.redirect_stdout(buf):
        assert P.aksi_kemas_apk(pr), buf.getvalue()[-1500:]
finally:
    sys.stdin = stdin_lama
assert "Lapisan NgertiGame dipasang: gamepad (gamepad) + tombol Atur, menu game" in buf.getvalue(), buf.getvalue()[-1500:]
with zipfile.ZipFile(os.path.join(P.DIR_APK_HASIL, "GameMvAndroid_id.apk")) as z:
    html_k = z.read("assets/www/index.html")
    assert b"<!-- OCG_PAD -->" in html_k and b"<!-- OCG_MENU -->" in html_k and b'"cheat": true' in html_k
    assert z.read("assets/www/js/ocg_gamepad.js") == P.JS_OCG_GAMEPAD.encode() and z.read("assets/www/js/ocg_menu.js")
    assert z.read("assets/www/js/main.js") == b""
assert open(os.path.join(f_mv, "www", "index.html"), "rb").read().count(b"OCG_") == 0      # folder game tidak diubah
assert P.lapisan_apk_web(pr, {}, {"lapisan": False}) == {}
assert set(P.lapisan_apk_web(pr, {}, {"lapisan": True, "kontrol": "mati"})) == {"www/index.html", "www/js/ocg_menu.js", "www/js/ocg_lancar.js"}
P.SET.update(apk_cheat=False)
print("  ok: Buat APK hasil terjemahan (MV dari APK) memasang gamepad, tombol Atur dan menu game")
# Tes APK tanpa terjemahan: isi APK asli saja (tanpa Pulihkan/Inject, tanpa lapisan), nama file terpisah
open(os.path.join(f_mv, "www", "data", "System.json"), "w").write('{"gameTitle": "Diterjemahkan"}')
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    assert P.aksi_kemas_apk(pr, uji_asli=True), buf.getvalue()[-1500:]
with zipfile.ZipFile(apk_mv) as za, zipfile.ZipFile(os.path.join(P.DIR_APK_HASIL, "GameMvAndroid_id.uji_asli.apk")) as zu:
    for n in za.namelist():
        if not n.startswith(("META-INF/", "AndroidManifest", "classes")):
            assert zu.read(n) == za.read(n), n
    assert "assets/www/js/ocg_menu.js" not in zu.namelist()
assert os.path.exists(os.path.join(P.DIR_APK_HASIL, "GameMvAndroid_id.apk"))      # APK terjemahan tidak tertimpa
with contextlib.redirect_stdout(io.StringIO()):
    pr.pulihkan_semua()
print("  ok: Tes APK tanpa terjemahan: APK asli dikemas ulang saja, tanpa Pulihkan/Inject")

# ---------- Unity: .resS/.resource/bundle tanpa kompresi ----------
for n in ("assets/bin/Data/sharedassets0.assets.resS", "assets/bin/Data/sharedassets0.resource", "assets/hd.bundle",
          "assets/x.unity3d", "assets/bin/Data/Video.RESS"):
    assert P._metode_zip_apk(n, 8) == 0, n
assert P._metode_zip_apk("assets/bin/Data/level0", 8) == 8 and P._metode_zip_apk("assets/data.json", 8) == 8
print("  ok: aturan entri Unity (tanpa kompresi)")

# ---------- tanda tangan v1 jadi pilihan (mati secara bawaan), v2 + v3 selalu ----------
arg = P.perintah_apksigner("apksigner", "k.ks", "a.apk")
i = arg.index("--v1-signing-enabled")
assert arg[i + 1] == "false" and arg[arg.index("--v2-signing-enabled") + 1] == "true"
assert arg[arg.index("--v3-signing-enabled") + 1] == "true" and arg[-1] == "a.apk"
P.SET["apk_tanda_v1"] = True
assert P.perintah_apksigner("apksigner", "k.ks", "a.apk")[i + 1] == "true"
dipanggil = []


class PenandaTiruan:
    def tandatangani(self, *a):
        dipanggil.append(a)
        return ""


P.PENANDA = PenandaTiruan()
assert P.tanda_tangan_apk("a.apk", {"apksigner": "(aplikasi)"}, "k.ks") == "" and dipanggil[-1][-1] is True
P.SET["apk_tanda_v1"] = False
assert P.tanda_tangan_apk("a.apk", {"apksigner": "(aplikasi)"}, "k.ks") == "" and dipanggil[-1][-1] is False
P.PENANDA = None
kt = open(os.path.join(os.path.dirname(D), "android", "app", "src", "main", "java", "com", "oneclick", "translate",
                       "Penanda.kt"), encoding="utf-8").read()
assert ".setV1SigningEnabled(v1)" in kt and ".setV2SigningEnabled(true)" in kt and ".setV3SigningEnabled(true)" in kt
print("  ok: tanda tangan v1 pilihan (bawaan mati), v2 dan v3 selalu")

# ---------- file besar ditulis ke APK bertahap (RAM tidak sebesar file) ----------
import zlib, tracemalloc
besar = os.path.join(R, "besar.mp4")
with open(besar, "wb") as f:
    for i in range(24):
        f.write(os.urandom(1 << 20))
e = P._entri_dari_berkas("assets/www/movies/op.mp4", besar, 0)
assert e[1] == 0 and e[4] == besar and e[3] == 24 << 20
teks = os.path.join(R, "besar.json")
with open(teks, "wb") as f:
    f.write(b'{"a": "kalimat yang berulang"}\n' * 200000)
e = P._entri_dari_berkas("assets/www/data/x.json", teks, 8)
asli = open(teks, "rb").read()
assert e[1] == 8 and zlib.decompress(e[4], -15) == asli and e[2] == zlib.crc32(asli) & 0xFFFFFFFF and e[3] == len(asli)
keluar = os.path.join(R, "uji_besar.zip")
tracemalloc.start()
P.zip_tulis_rapi(keluar, [lambda: P._entri_dari_berkas("assets/www/movies/op.mp4", besar, 0)])
_, puncak = tracemalloc.get_traced_memory()
tracemalloc.stop()
assert puncak < (8 << 20), puncak                      # file 24 MB, memori puncak jauh di bawahnya
with zipfile.ZipFile(keluar) as z:
    assert z.testzip() is None and z.getinfo("assets/www/movies/op.mp4").file_size == 24 << 20
print(f"  ok: file 24 MB ditulis ke APK dengan memori puncak {puncak >> 10} KB")
# ---------- kompres berhenti sebentar saat HP panas, lanjut saat dingin ----------
kg = os.path.join(R, "KompresPanas")
tulis(os.path.join(kg, "index.html"), "<html></html>")
tulis(os.path.join(kg, "js", "rmmz_core.js"), "")
tulis(os.path.join(kg, "js", "rmmz_managers.js"), INTI_MZ)
tulis(os.path.join(kg, "js", "plugins.js"), "var $plugins = [];")
tulis(os.path.join(kg, "data", "System.json"), '{"gameTitle": "Panas", "switches": []}')
for i in range(4):
    tulis(os.path.join(kg, "img", "pictures", f"g{i}.png"), b"\x89PNG\r\n\x1a\n" + os.urandom(30000))
prk = P.siapkan_game(kg)
asli_satu, asli_cek = P.kompres_satu, P.PANAS_CEK
P.kompres_satu = lambda *a, **k: (None, "tidak lebih kecil")
P.PANAS_CEK = 0.05
urutan = [{"termal": 0, "suhu": 36.0}, {"termal": 3, "suhu": 39.0},   # yang pertama dibaca alasan_hemat saat mulai
           {"termal": 2, "suhu": 39.0}, {"termal": 1, "suhu": 38.0}]
dibaca = []


def daya_palsu():
    dibaca.append(1)
    return urutan.pop(0) if urutan else {"termal": 0, "suhu": 36.0}


P.DAYA, P._HEMAT[0] = daya_palsu, 0
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.jalankan_kompres(prk, "sedang")
log = buf.getvalue()
assert log.count("[Jeda]") == 1 and "kompres dilanjutkan" in log and not urutan, log[-800:]
assert P.terlalu_panas({"suhu": 46.0}) and not P.terlalu_panas({"termal": 2, "suhu": 40.0})
assert P.sudah_dingin({}) and not P.sudah_dingin({"termal": 2}) and not P.sudah_dingin({"suhu": 42.0})
P.DAYA = None                                          # Termux/PC: tidak ada data daya, tidak pernah berhenti
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.jalankan_kompres(prk, "kuat")
assert "[Jeda]" not in buf.getvalue()
P.SET["kompres_hemat"], asli_jeda, P.JEDA_HEMAT = True, P.JEDA_HEMAT, 1.0    # mode hemat daya pilihan pengguna: istirahat selama kerjanya
import time as _time
P.kompres_satu = lambda *a, **k: (_time.sleep(0.02), (None, "tidak lebih kecil"))[1]
t0 = _time.time()
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.jalankan_kompres(prk, "ringan")
assert "[Mode hemat daya]" in buf.getvalue() and "1 proses)" in buf.getvalue(), buf.getvalue()[-500:]
assert _time.time() - t0 >= 0.15 and P._ffmpeg_threads() == ["-threads", "1"]
P.SET["kompres_hemat"], P.JEDA_HEMAT = False, asli_jeda
assert P._ffmpeg_threads() == ["-threads", "2"]
P.kompres_satu, P.PANAS_CEK = asli_satu, asli_cek
print("  ok: mode hemat daya kompres (1 proses, ffmpeg 1 thread, jeda tiap file)")
print("  ok: kompres berhenti saat HP panas dan lanjut saat dingin; tanpa data daya tidak berhenti")

# ---------- game TyranoScript terkemas (app.nw): APK berisi hasil bongkaran saja, tanpa kemasan & file PC ----------
ty = os.path.join(R, "TyranoNW")
os.makedirs(ty, exist_ok=True)
tulis(os.path.join(ty, "Game.exe"), b"x" * 5000)
tulis(os.path.join(ty, "nw.dll"), b"x" * 5000)
with zipfile.ZipFile(os.path.join(ty, "app.nw"), "w") as z:
    z.writestr("index.html", "<!DOCTYPE html><html><head></head><body></body></html>")
    z.writestr("data/scenario/first.ks", "Halo[p]")
    z.writestr("data/system/Config.tjs", ";title=Uji Tyrano")
    z.writestr("tyrano/tyrano.js", "//")
    z.writestr("data/bgimage/bg.png", b"\x89PNG" + b"x" * 3000)
prt = P.siapkan_game(ty)
assert prt.engine == "TYRANO"
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_apk_web(prt, {"nama": "Uji Tyrano", "orientasi": "landscape", "layar": "normal", "menu_ringan": False})
hasil = P.file_apk_web(prt)
if not os.path.exists(hasil):
    hasil = hasil[:-4] + "_belum_ditandatangani.apk"
with zipfile.ZipFile(hasil) as z:
    nm = set(z.namelist())
assert {"assets/www/index.html", "assets/www/data/scenario/first.ks", "assets/www/tyrano/tyrano.js",
        "assets/www/data/bgimage/bg.png"} <= nm, sorted(nm)
assert not any(n.endswith(("app.nw", "Game.exe", "nw.dll")) for n in nm), sorted(nm)
print("  ok: APK dari game Tyrano terkemas: isi hasil bongkaran saja, tanpa kemasan app.nw dan file PC")
# ---------- ikon game diambil dari .exe game PC bila game tidak punya icon.png ----------
def pe_dengan_ikon(png_besar, png_kecil):
    """PE32 kecil dengan resource GROUP_ICON (id 1) berisi 2 ikon (16px dan 256px PNG)."""
    RVA, OFF = 0x1000, 0x200
    ikon = [(1, 16, png_kecil), (2, 0, png_besar)]
    # tata letak .rsrc: root(2 jenis) -> jenis 3 (2 nama) & 14 (1 nama) -> bahasa -> data
    def dirhdr(n):
        return struct.pack("<IIHHHH", 0, 0, 0, 0, 0, n)
    root = dirhdr(2) + struct.pack("<II", 3, 0x80000000 | 0x20) + struct.pack("<II", 14, 0x80000000 | 0x40)
    root = root.ljust(0x20, b"\0")
    t3 = (dirhdr(2) + struct.pack("<II", 1, 0x80000000 | 0x60) + struct.pack("<II", 2, 0x80000000 | 0x78)).ljust(0x20, b"\0")
    t14 = (dirhdr(1) + struct.pack("<II", 1, 0x80000000 | 0x90)).ljust(0x20, b"\0")
    lang = b""
    for k in range(3):                                    # 0x60, 0x78, 0x90: masing-masing 1 entri bahasa
        lang += (dirhdr(1) + struct.pack("<II", 0x409, 0xA8 + 16 * k)).ljust(0x18, b"\0")
    grp = struct.pack("<HHH", 0, 1, 2) + b"".join(struct.pack("<BBBBHHIH", w, w, 0, 0, 1, 32, len(d), nid) for nid, w, d in ikon)
    datas = [png_kecil, png_besar, grp]
    pos = 0xD8
    ent, blob = b"", b""
    for d in datas:
        ent += struct.pack("<IIII", RVA + pos + len(blob), len(d), 0, 0)
        blob += d + b"\0" * (-len(d) % 4)
    rsrc = root + t3 + t14 + lang
    rsrc = rsrc.ljust(0xA8, b"\0") + ent
    rsrc = rsrc.ljust(0xD8, b"\0") + blob
    pe = 0x40
    opt = struct.pack("<H", 0x10B).ljust(96, b"\0") + b"\0" * 16 + struct.pack("<II", RVA, len(rsrc)) + b"\0" * 112
    sek = b".rsrc\0\0\0" + struct.pack("<IIII", len(rsrc), RVA, len(rsrc), OFF) + b"\0" * 16
    hdr = b"MZ".ljust(0x3C, b"\0") + struct.pack("<I", pe) + b"PE\0\0" + struct.pack("<HHIIIHH", 0x14C, 1, 0, 0, 0, len(opt), 0) + opt + sek
    return hdr.ljust(OFF, b"\0") + rsrc


from PIL import Image
def png_warna(w, c):
    b = io.BytesIO(); Image.new("RGBA", (w, w), c).save(b, "PNG"); return b.getvalue()
besar = png_warna(256, (200, 30, 30, 255))
tulis(os.path.join(ty, "Yoake.exe"), pe_dengan_ikon(besar, png_warna(16, (0, 0, 255, 255))))
assert P.ikon_exe(os.path.join(ty, "Yoake.exe")) == besar
assert [os.path.basename(x) for x in P._exe_game(ty)] == ["Game.exe", "Yoake.exe"]      # Game.exe tanpa ikon dilewati
pk = P.ikon_atau_exe(None, ty, prt.kerja)
assert pk and open(pk, "rb").read() == besar
assert P.ikon_atau_exe(os.path.join(ty, "nw.dll"), ty, prt.kerja).endswith("nw.dll")     # ikon yang sudah ada tetap dipakai
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_apk_web(prt, {"nama": "Uji Tyrano", "orientasi": "landscape", "layar": "normal", "menu_ringan": False})
hasil = P.file_apk_web(prt)
if not os.path.exists(hasil):
    hasil = hasil[:-4] + "_belum_ditandatangani.apk"
with zipfile.ZipFile(hasil) as z:
    ik = Image.open(io.BytesIO(z.read("res/drawable-nodpi-v4/ikon.png"))).convert("RGBA")
assert ik.getpixel((256, 256))[:3] == (200, 30, 30), ik.getpixel((256, 256))
print("  ok: ikon APK diambil dari .exe game PC bila game tidak punya icon.png")
# ---------- zip Windows Jepang (nama Shift-JIS tanpa tanda UTF-8) & nama beda huruf besar/kecil ----------
sj = os.path.join(R, "TyranoSJIS")
os.makedirs(sj, exist_ok=True)
nama_jp = "data/bgimage/タイトル背景.png"
asli_enc = zipfile.ZipInfo._encodeFilenameFlags
def enc_sjis(self):
    try:
        return self.filename.encode("ascii"), self.flag_bits
    except UnicodeEncodeError:
        return self.filename.encode("cp932"), self.flag_bits & ~0x800
zipfile.ZipInfo._encodeFilenameFlags = enc_sjis
try:
    with zipfile.ZipFile(os.path.join(sj, "package.nw"), "w") as z:
        z.writestr("index.html", "<!DOCTYPE html><html><head></head><body></body></html>")
        z.writestr("data/scenario/first.ks", "[bg storage=タイトル背景.png]")
        z.writestr("tyrano/tyrano.js", "//")
        z.writestr(nama_jp, b"\x89PNG" + b"y" * 500)
        z.writestr("data/fgimage/Title.PNG", b"\x89PNG" + b"z" * 500)
finally:
    zipfile.ZipInfo._encodeFilenameFlags = asli_enc
with zipfile.ZipFile(os.path.join(sj, "package.nw")) as z:
    m = [x for x in z.infolist() if not x.filename.isascii()][0]
    assert not (m.flag_bits & 0x800) and P.nama_zip_benar(m) == nama_jp
# hasil bongkaran versi lama (nama acak cp437) dibetulkan di tempat, tanpa membongkar ulang
prs = P.Proyek(sj)
isi_lama = os.path.join(prs.kerja, "paket")
with zipfile.ZipFile(os.path.join(sj, "package.nw")) as z:
    z.extractall(isi_lama)                                # cara lama: nama Jepang jadi huruf acak
open(isi_lama + ".lengkap", "w").write("package.nw")
assert not os.path.exists(os.path.join(isi_lama, *nama_jp.split("/")))
prs = P.siapkan_game(sj)
assert os.path.isfile(os.path.join(isi_lama, *nama_jp.split("/"))), os.listdir(os.path.join(isi_lama, "data", "bgimage"))
assert "nama-v2" in open(isi_lama + ".lengkap").read()
# bongkar baru: nama langsung benar
shutil.rmtree(isi_lama); os.remove(isi_lama + ".lengkap")
prs = P.siapkan_game(sj)
assert os.path.isfile(os.path.join(isi_lama, *nama_jp.split("/")))
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_apk_web(prs, {"nama": "Uji SJIS", "orientasi": "landscape", "layar": "normal", "menu_ringan": False})
hasil = P.file_apk_web(prs)
if not os.path.exists(hasil):
    hasil = hasil[:-4] + "_belum_ditandatangani.apk"
with zipfile.ZipFile(hasil) as z:
    nm = set(z.namelist())
    peta = json.loads(z.read("assets/oct_nama.json"))
assert "assets/www/" + nama_jp in nm, sorted(nm)
assert peta.get("data/fgimage/title.png") == "data/fgimage/Title.PNG", peta
print("  ok: nama file Jepang di package.nw (Shift-JIS) terbaca benar; daftar nama untuk huruf besar/kecil")
print("LULUS tes_apk_stabil")
