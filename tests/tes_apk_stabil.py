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

# ---------- Unity: .resS/.resource/bundle tanpa kompresi, StreamingAssets ke akar assets/ ----------
for n in ("assets/bin/Data/sharedassets0.assets.resS", "assets/bin/Data/sharedassets0.resource", "assets/hd.bundle",
          "assets/x.unity3d", "assets/bin/Data/Video.RESS"):
    assert P._metode_zip_apk(n, 8) == 0, n
assert P._metode_zip_apk("assets/bin/Data/level0", 8) == 8 and P._metode_zip_apk("assets/data.json", 8) == 8
assert P.nama_apk_unity("StreamingAssets/video/op.mp4") == "assets/video/op.mp4"
assert P.nama_apk_unity("streamingassets/cfg.json") == "assets/cfg.json"
assert P.nama_apk_unity("StreamingAssets/bin/x") == "assets/bin/Data/StreamingAssets/bin/x"
assert P.nama_apk_unity("StreamingAssets/oct_pembungkus.json") == "assets/bin/Data/StreamingAssets/oct_pembungkus.json"
assert P.nama_apk_unity("level0") == "assets/bin/Data/level0" and P.nama_apk_unity("Managed/A.dll") == "assets/bin/Data/Managed/A.dll"
print("  ok: aturan entri Unity (tanpa kompresi, StreamingAssets)")

u = os.path.join(R, "UjiUnity")
tulis(os.path.join(u, "Uji_Data", "globalgamemanagers"), b"\0" * 20 + b"2019.4.31f1\0" + b"\0" * 64)
tulis(os.path.join(u, "Uji_Data", "Managed", "Assembly-CSharp.dll"), b"MZ")
tulis(os.path.join(u, "Uji_Data", "sharedassets0.assets.resS"), b"T" * 5000)
tulis(os.path.join(u, "Uji_Data", "StreamingAssets", "video", "op.mp4"), b"V" * 5000)
tulis(os.path.join(u, "Uji_Data", "StreamingAssets", "teks.json"), b"{}" * 2000)
ftpl = os.path.join(R, "_tpl_unity.apk")
with zipfile.ZipFile(ftpl, "w") as z:
    z.writestr("AndroidManifest.xml", axml_mini(["manifest", "com.ngerti.templat", "Templat"]))
    z.writestr("classes.dex", b"dex\n035")
    z.writestr("lib/armeabi-v7a/libunity.so", b"\x7fELF" + b"\0" * 64 + b"2019.4.31f1_abc")
    z.writestr("lib/armeabi-v7a/libmonobdwgc-2.0.so", b"\x7fELF")
    z.writestr("assets/bin/Data/Managed/mscorlib.dll", b"MZ")
    z.writestr("assets/bin/Data/unity default resources", b"R")
P.axml_atur_label = lambda man, nama: man          # manifest tiruan tanpa atribut label (yang diuji isi assets/)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    ok = P.aksi_apk_unity(u, {"templat": ftpl, "nama": "Uji Unity", "unduh": False})
log = buf.getvalue()
hasil = P.file_apk_porting(u)
if not os.path.exists(hasil):
    hasil = hasil[:-4] + "_belum_ditandatangani.apk"
assert os.path.exists(hasil), log[-2000:]
with zipfile.ZipFile(hasil) as z:
    info = {i.filename: i for i in z.infolist()}
assert "assets/video/op.mp4" in info and "assets/teks.json" in info, sorted(info)
assert not any(n.startswith("assets/bin/Data/StreamingAssets/") for n in info), sorted(info)
assert info["assets/bin/Data/sharedassets0.assets.resS"].compress_type == 0
assert info["assets/video/op.mp4"].compress_type == 0 and info["assets/teks.json"].compress_type == 8
print("  ok: APK Unity (StreamingAssets di akar assets/, .resS tanpa kompresi)")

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
P.SET["kompres_hemat"], asli_jeda, P.JEDA_HEMAT = True, P.JEDA_HEMAT, 0.01   # mode hemat daya pilihan pengguna
import time as _time
t0 = _time.time()
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.jalankan_kompres(prk, "ringan")
assert "[Mode hemat daya]" in buf.getvalue() and "1 proses)" in buf.getvalue(), buf.getvalue()[-500:]
assert _time.time() - t0 >= 0.04 and P._ffmpeg_threads() == ["-threads", "1"]
P.SET["kompres_hemat"], P.JEDA_HEMAT = False, asli_jeda
assert P._ffmpeg_threads() == ["-threads", "2"]
P.kompres_satu, P.PANAS_CEK = asli_satu, asli_cek
print("  ok: mode hemat daya kompres (1 proses, ffmpeg 1 thread, jeda tiap file)")
print("  ok: kompres berhenti saat HP panas dan lanjut saat dingin; tanpa data daya tidak berhenti")

print("LULUS tes_apk_stabil")
