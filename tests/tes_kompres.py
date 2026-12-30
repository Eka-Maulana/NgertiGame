"""Uji Kompres untuk Android yang diringankan: PNG tanpa rugi di dalam proses, kepala audio dibaca tanpa ffmpeg, WebP bawaan Android,
salinan persis dan nama kembar, audio yang tidak diputar di HP, laju istirahat. Pakai: python tests/tes_kompres.py <folder_kerja>"""
import contextlib
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import types

R = os.path.abspath(sys.argv[1])
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P  # noqa: E402
from PIL import Image, ImageFilter, WebPImagePlugin, features  # noqa: E402

P.muat_pengaturan()
random.seed(7)


def ok(t):
    print("  ok:", t)


def jl(*b):
    p = os.path.join(R, *b)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def tulis(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(d if isinstance(d, bytes) else d.encode("utf-8"))


# ---------- PNG tanpa rugi: piksel persis sama untuk semua jenis PNG ----------
W, H = 300, 260
derau = Image.frombytes("RGB", (W, H), random.randbytes(W * H * 3)).filter(ImageFilter.GaussianBlur(2))
topeng = Image.new("L", (W, H), 0)
topeng.paste(255, (40, 30, 200, 210))
halus = topeng.filter(ImageFilter.GaussianBlur(6))


def tembus(warna, isi=derau, a=topeng):
    im = Image.new("RGB", (W, H), warna)
    im.paste(isi, mask=a.point(lambda v: 255 if v else 0))
    im.putalpha(a)
    return im


padat = derau.convert("RGBA")
sedikit = derau.quantize(60).convert("RGB")
p_tembus = derau.quantize(200)
bentrok = tembus((0, 0, 0))
bentrok.putpixel((100, 100), (0, 0, 0, 255))                       # hitam pekat dipakai juga di bagian yang terlihat
acak = Image.frombytes("RGB", (W, H), random.randbytes(W * H * 3))
acak.putalpha(topeng)                                            # warna piksel tembus berbeda-beda
contoh = {"rgb": derau, "rgba halus": tembus((9, 9, 9), a=halus), "rgba padat": padat, "tembus sewarna": tembus((255, 0, 255)), "tembus bentrok": bentrok,
          "tembus acak": acak, "60 warna": sedikit, "60 warna rgba": tembus((1, 2, 3), sedikit), "abu": derau.convert("L"), "abu alfa": tembus((5, 5, 5)).convert("LA"),
          "palet": p_tembus, "satu bit": derau.convert("1")}
for n, im in contoh.items():
    a, b = jl("png", n + ".png"), jl("png", n + "_k.png")
    im.save(a, compress_level=1, **({"transparency": 3} if n == "palet" else {}))
    h = P.png_tanpa_rugi(a, b)
    assert h is not None, n
    with Image.open(a) as x, Image.open(b) as y:
        assert x.size == y.size and x.convert("RGBA").tobytes() == y.convert("RGBA").tobytes(), n
with Image.open(jl("png", "tembus sewarna_k.png")) as y:
    assert y.mode == "RGB" and y.info["transparency"] == (255, 0, 255)
with Image.open(jl("png", "tembus bentrok_k.png")) as y:
    assert y.mode == "RGBA"
with Image.open(jl("png", "rgba padat_k.png")) as y:
    assert y.mode == "RGB"
with Image.open(jl("png", "60 warna_k.png")) as y:
    assert y.mode == "P"
Image.new("I;16", (200, 200), 777).save(jl("png", "16bit.png"))
assert P.png_tanpa_rugi(jl("png", "16bit.png"), jl("png", "x.png")) is None
gerak = jl("png", "gerak.png")
derau.save(gerak, save_all=True, append_images=[derau.transpose(Image.Transpose.FLIP_LEFT_RIGHT)], duration=100)
for tk in ("ringan", "sedang", "kuat"):
    assert P.kompres_satu(gerak, ".png", tk, {}, R, webp=True) == (None, "gambar bergerak")     # tidak boleh tinggal satu gambar
ok(f"PNG tanpa rugi: {len(contoh)} jenis PNG terbaca kembali persis sama; 16-bit dan PNG bergerak tidak disentuh")

# ---------- kepala audio dibaca langsung = kata ffmpeg ----------
ff = shutil.which("ffmpeg")
if ff:
    n = 0
    for eks, kod, ops in (("ogg", "libvorbis", ["-b:a", "160k"]), ("ogg", "libvorbis", ["-q:a", "3"]), ("ogg", "libopus", ["-b:a", "128k"]), ("opus", "libopus", ["-b:a", "96k"]),
                          ("mp3", "libmp3lame", ["-b:a", "192k"]), ("mp3", "libmp3lame", ["-q:a", "4"]), ("mp3", "libmp3lame", ["-b:a", "64k", "-ar", "22050", "-ac", "1"]),
                          ("mp3", "libmp3lame", ["-b:a", "128k", "-write_xing", "0", "-id3v2_version", "0"]), ("m4a", "aac", ["-b:a", "128k"]),
                          ("m4a", "aac", ["-b:a", "128k", "-movflags", "+faststart"])):
        for detik in (0.7, 7.3):
            p = jl("audio", f"a{n}.{eks}")
            n += 1
            subprocess.run([ff, "-y", "-v", "error", "-f", "lavfi", "-i", f"anoisesrc=d={detik}:a=0.3", "-ac", "2", "-ar", "44100" if "opus" not in kod else "48000",
                            "-metadata", "title=Uji", "-c:a", kod, *ops, p], check=True)
            info = P.info_audio(open(p, "rb").read(), "." + eks)
            assert info, (eks, ops, detik)
            t = subprocess.run([ff, "-hide_banner", "-i", p], capture_output=True, text=True).stderr
            m = re.search(r"Duration: \d+:\d+:([\d.]+)", t)
            br = re.search(r"Audio:[^\n]*?(\d+) kb/s", t) or re.search(r"bitrate: (\d+) kb/s", t)
            assert abs(info[1] - float(m.group(1))) < 0.12, (eks, ops, info, m.group(1))
            assert detik < 1 or abs(info[0] / 1000 / float(br.group(1)) - 1) < 0.06, (eks, ops, info, br.group(0))
    for rusak in (b"", b"OggS", b"OggS" + bytes(300), b"ID3" + bytes(50), random.randbytes(4000), open(jl("audio", "a1.ogg"), "rb").read()[:200]):
        for e in (".ogg", ".mp3", ".m4a"):
            i = P.info_audio(rusak, e)
            assert i is None or len(i) == 2
    alat = P.alat_kompres()
    besar = jl("audio", "besar.ogg")
    subprocess.run([ff, "-y", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=d=9:a=0.3", "-ac", "2", "-c:a", "libvorbis", "-b:a", "192k", besar], check=True)
    asli_run, jalan = P.subprocess.run, []
    P.subprocess.run = lambda c, *a, **k: (jalan.append(c), asli_run(c, *a, **k))[1]
    o, k = P.kompres_satu(besar, ".ogg", "kuat", alat, R)
    assert o and len(jalan) == 1, (k, jalan)                      # hanya pengodean; tanpa membaca info dan tanpa cek terpisah
    assert P.kompres_satu(jl("audio", "a0.ogg"), ".ogg", "kuat", alat, R)[1] == "efek suara pendek" and len(jalan) == 1
    palsu = open(besar, "rb").read()[:60000]                      # hasil terpotong harus ditolak
    P.subprocess.run = lambda c, *a, **k: (tulis(c[-1], palsu), types.SimpleNamespace(returncode=0, stderr=""))[1]
    assert P.kompres_satu(besar, ".ogg", "kuat", alat, R)[1] == "hasil tidak bisa dibuka"
    P.subprocess.run = asli_run
    ok(f"kepala {n} audio (ogg, opus, mp3, m4a) sama dengan ffmpeg; efek pendek dilewati tanpa ffmpeg; hasil terpotong ditolak")

# ---------- WebP di aplikasi: Pillow tanpa libwebp, dinilai kelas Android ----------
foto = jl("webp", "foto.png")
derau.resize((900, 780), Image.Resampling.BICUBIC).save(foto)
assert os.path.getsize(foto) > P.KOMPRES_WEBP_MIN
cek_asli, simpan_webp, selisih = features.check, Image.SAVE["WEBP"], [1.2]


class KG:
    @staticmethod
    def webpSelisih(masuk, keluar, mutu):
        im = Image.open(masuk).convert("RGB")
        im.encoderinfo, im.encoderconfig = {"quality": mutu}, ()
        with open(keluar, "wb") as f:
            simpan_webp(im, f, keluar)
        return selisih[0]


sys.modules["java"] = types.SimpleNamespace(jclass=lambda n: KG if n.endswith("KompresGambar") else None)
features.check, WebPImagePlugin.SUPPORTED = (lambda n: n != "webp" and cek_asli(n)), False
del os.environ["PENERJEMAH_TES"]
P._VIDEO_HW["k"] = None
o, k = P.kompres_satu(foto, ".png", "sedang", {}, R, webp=True)
assert k == "webp" and open(o, "rb").read(4) == b"RIFF", k       # dulu selalu dibuang karena Pillow tidak bisa membukanya
for s in (9.0, -1.0):                                            # terlalu beda / gagal: jatuh ke jalur PNG
    selisih[0] = s
    o, k = P.kompres_satu(foto, ".png", "sedang", {}, R, webp=True)
    assert k != "webp" and (o is None or open(o, "rb").read(4) != b"RIFF")
selisih[0] = 1.2
piksel = jl("webp", "piksel.png")                                # seni piksel sedikit warna: tetap PNG, persis sama
Image.frombytes("RGB", (300, 300), random.randbytes(270000)).quantize(50).convert("RGB").resize((900, 900), Image.Resampling.NEAREST).save(piksel, compress_level=1)
assert os.path.getsize(piksel) > P.KOMPRES_WEBP_MIN
o, k = P.kompres_satu(piksel, ".png", "kuat", {}, R, webp=True)
with Image.open(piksel) as x, Image.open(o) as y:
    assert k == "" and y.format == "PNG" and x.convert("RGB").tobytes() == y.convert("RGB").tobytes()
os.environ["PENERJEMAH_TES"] = "1"
features.check, WebPImagePlugin.SUPPORTED = cek_asli, True
del sys.modules["java"]
ok("WebP memakai pengode bawaan Android dan penilaiannya; yang terlalu beda ditolak")

# ---------- satu game: salinan persis, nama yang bertabrakan, audio kembar, file kecil ----------
g = jl("Game", "x")[:-2]
INTI = 'AudioManager.audioFileExt = function() {\n    return ".ogg";\n};\n'
for r, t in (("index.html", "<html></html>"), ("js/rmmz_core.js", ""), ("js/rmmz_managers.js", INTI), ("js/plugins.js", "var $plugins = [];"),
             ("data/System.json", json.dumps({"gameTitle": "Kompres", "switches": []}))):
    tulis(os.path.join(g, *r.split("/")), t)
gb = [derau.rotate(90 * i, expand=True).quantize(90 + i).convert("RGB") for i in range(3)]
for i, r in enumerate(("img/pictures/a b.png", "img/pictures/a_b.png", "img/titles1/judul.png")):
    os.makedirs(os.path.dirname(os.path.join(g, r)), exist_ok=True)
    gb[i].save(os.path.join(g, r), compress_level=1)
shutil.copyfile(os.path.join(g, "img/titles1/judul.png"), os.path.join(g, "img/pictures/judul2.png"))
Image.new("RGB", (20, 20)).save(os.path.join(g, "img/pictures/kecil.png"))
for e in ("ogg", "m4a"):
    tulis(os.path.join(g, "audio", "bgm", "Tema." + e), b"x" * 30000)
pr = P.siapkan_game(g)
asli_satu, dikerjakan = P.kompres_satu, []


def catat(src, *a, **k):
    dikerjakan.append(os.path.basename(src))
    return asli_satu(src, *a, **k)


P.kompres_satu = catat


def kompres(tingkat="sedang"):
    dikerjakan.clear()
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        h = P.jalankan_kompres(pr, tingkat)
    return h, b.getvalue()


h, log = kompres()
assert sorted(x for x in dikerjakan if x.endswith("png")) == sorted(["a b.png", "a_b.png"] + [x for x in dikerjakan if "judul" in x]) and \
    sum("judul" in x for x in dikerjakan) == 1, dikerjakan
assert "Tema.m4a" not in dikerjakan and "Tema.ogg" in dikerjakan
assert h["img/titles1/judul.png"] == h["img/pictures/judul2.png"] and len(h) == 4 and h["img/pictures/a b.png"] != h["img/pictures/a_b.png"]
for r, p in h.items():
    with Image.open(os.path.join(g, r)) as x, Image.open(p) as y:
        assert x.convert("RGBA").tobytes() == y.convert("RGBA").tobytes(), r     # dulu "a b.png" dan "a_b.png" berbagi satu file cache
assert "6/7" not in log.split("\r")[-1] and "7/7" in log, log
h2, log = kompres()
assert h2 == h and not [x for x in dikerjakan if x.endswith("png")] and "5 dari cache" in log, (dikerjakan, log)
ok("salinan persis dikerjakan sekali, nama yang bertabrakan dipisah, audio yang tidak diputar di HP dan file kecil dilewati, cache jalan")

# ---------- laju istirahat: naik bertahap sejak hangat, berhenti hanya saat sangat panas ----------
L = P.laju_istirahat
assert L({}) == L({"termal": 0, "suhu": 36.0}) == (0.0, False) and L({"suhu": 39.5})[0] < L({"suhu": 41.5})[0] < L({"suhu": 43.5})[0]
assert L({"termal": 2, "suhu": 37.0})[1] and not L({"termal": 1, "suhu": 37.0})[1]


def lambat(*a, **k):
    time.sleep(0.05)
    return None, "tidak lebih kecil"


P.kompres_satu, cek_asli_panas = lambat, P.PANAS_CEK
lama = {}
for nama, d in (("dingin", {"termal": 0, "suhu": 35.0}), ("hangat", {"termal": 2, "suhu": 41.0})):
    P.DAYA, P._HEMAT[:] = (lambda d=d: d), [time.time(), ""]
    shutil.rmtree(os.path.join(pr.kerja, "kompres"), ignore_errors=True)
    t0 = time.time()
    log = kompres()[1]
    lama[nama] = time.time() - t0
    assert "[Jeda]" not in log
P.DAYA, P.kompres_satu = None, asli_satu
assert lama["hangat"] > lama["dingin"] * 1.25, lama               # satu per satu + istirahat separuh lama kerja
ok("istirahat sebanding kerja saat HP hangat, tanpa berhenti lama")
print("tes_kompres LULUS")
