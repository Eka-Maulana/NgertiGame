"""Ukuran beban Kompres untuk Android (menu 15) di game buatan sendiri, dengan alat yang sama seperti di aplikasi: Pillow TANPA libwebp dan
libimagequant (begitu paket Pillow Chaquopy), pngkecil (pngquant + optipng), ffmpeg tanpa ffprobe, dan pengode WebP Android tiruan.
Yang dicatat: waktu, waktu CPU (proses ini + program luar), memori puncak, ukuran hasil, lalu tiap hasil dibuka lagi dan dibandingkan.
Waktu CPU dipakai sebagai pengganti panas: panas sungguhan hanya bisa dilihat di HP.
Pakai: python tests/sim_kompres.py <folder_kerja> <folder_alat> [--repo folder] [--game a,b] [--tingkat sedang] [--json f] [--hemat] [--rinci]
folder_alat berisi pngquant, optipng (pngkecil bangunan host) dan ffmpeg."""
import argparse
import io
import json
import math
import os
import random
import resource
import shutil
import subprocess
import sys
import threading
import time
import types

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

INTI_MZ = "Utils.RPGMAKER_NAME = 'MZ';\nAudioManager.audioFileExt = function() {\n    return \".ogg\";\n};\n"
KUNCI = "d41d8cd98f00b204e9800998ecf8427e"


# ---------- pembuat gambar, suara, video ----------
def lukisan(b, w, h, butir=2.0):
    """Latar seperti lukisan: gradasi, awan halus, bentuk, dan butiran tipis."""
    r = np.random.default_rng(b)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    a = np.zeros((h, w, 3), np.float32)
    for c in range(3):
        a[..., c] = 60 + 120 * r.random() + 50 * np.sin(x / w * 6 * r.random() + r.random() * 6) + 40 * np.cos(y / h * 5 * r.random() + 2)
        for s in (64, 24, 8):
            n = Image.fromarray((r.random((h // s + 2, w // s + 2)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
            a[..., c] += (np.asarray(n, np.float32) - 127) * s / 200
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for _ in range(25):
        x0, y0 = r.integers(0, w), r.integers(0, h)
        d.polygon([(int(x0 + r.integers(-90, 90)), int(y0 + r.integers(-90, 90))) for _ in range(5)], fill=tuple(int(v) for v in r.integers(0, 255, 3)))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(0.8)), np.float32) + r.normal(0, butir, (h, w, 1)).astype(np.float32)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def tokoh(b, w, h, halus=True):
    """Tokoh berdiri: bidang warna bergradasi, garis tepi, tepi transparan halus."""
    r = random.Random(b)
    im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(40):
        cx, cy = w + r.randint(-w // 2, w // 2), int(h * 2 * (i + 1) / 42)
        rx, ry = r.randint(w // 8, w // 2), r.randint(h // 20, h // 7)
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=tuple(r.randint(30, 240) for _ in range(3)) + (255,), outline=(40, 20, 30, 255), width=5)
    im = im.resize((w, h), Image.LANCZOS)
    if halus:
        a = np.asarray(im).astype(np.float32)
        y, x = np.mgrid[0:h, 0:w]
        a[..., :3] *= (0.75 + 0.25 * np.sin(x / 60.0 + y / 90.0))[..., None]
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    return im


def petak(b, w, h, sel=48):
    """Tileset: tiap sel corak warna terbatas, sebagian sel kosong."""
    r = np.random.default_rng(b)
    out = np.zeros((h, w, 4), np.uint8)
    for y in range(0, h, sel):
        for x in range(0, w, sel):
            if r.random() < 0.2:
                continue
            dasar = r.integers(30, 220, 3)
            t = np.clip(dasar + r.integers(-24, 24, (sel // 2, sel // 2, 1)) // 6 * 6, 0, 255).astype(np.uint8)
            t = np.repeat(np.repeat(t, 2, 0), 2, 1)[:min(sel, h - y), :min(sel, w - x)]
            out[y:y + t.shape[0], x:x + t.shape[1], :3] = t
            out[y:y + t.shape[0], x:x + t.shape[1], 3] = 255
    return Image.fromarray(out, "RGBA")


def antarmuka(b, w, h):
    r = random.Random(b)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(30):
        x, y = r.randint(0, w - 80), r.randint(0, h - 40)
        d.rounded_rectangle([x, y, x + r.randint(60, 300), y + r.randint(20, 80)], 10, fill=r.choice([(20, 30, 60, 200), (240, 240, 250, 255), (180, 40, 60, 255)]),
                            outline=(255, 220, 120, 255), width=3)
    return im


def ff(*a, masuk=None):
    subprocess.run([shutil.which("ffmpeg"), "-y", "-v", "error", *a], check=True, input=masuk)


def suara(p, b, detik, kbps):
    """Musik/suara buatan: beberapa nada berubah-ubah + desis, stereo 44,1 kHz."""
    r = np.random.default_rng(b)
    n = int(44100 * detik)
    t = np.arange(n, dtype=np.float32) / 44100
    k = np.zeros((n, 2), np.float32)
    for i in range(7):
        f = 110 * 2 ** (r.integers(0, 40) / 12)
        amp = (0.5 + 0.5 * np.sin(t * r.random() * 6 + i)) ** 3
        s = np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t) + 0.2 * np.sin(6 * np.pi * f * t)
        k[:, 0] += s * amp * r.random()
        k[:, 1] += s * amp * r.random()
    k += r.normal(0, 0.12, k.shape).astype(np.float32) * (0.5 + 0.5 * np.sin(t * 12))[:, None]
    pcm = (np.clip(k / 6, -1, 1) * 30000).astype("<i2").tobytes()
    kod = {".ogg": ["-c:a", "libvorbis"], ".m4a": ["-c:a", "aac"], ".mp3": ["-c:a", "libmp3lame"], ".opus": ["-c:a", "libopus"]}[os.path.splitext(p)[1]]
    ff("-f", "s16le", "-ar", "44100", "-ac", "2", "-i", "-", *kod, "-b:a", f"{kbps}k", p, masuk=pcm)


def video(p, b, w, h, detik, kbps, kodek):
    lat = lukisan(b, w + 200, h + 100, 0)
    tk = tokoh(b, w // 4, h * 3 // 4)
    fr = io.BytesIO()
    for i in range(int(24 * detik)):
        im = lat.crop((i % 200, i % 100, i % 200 + w, i % 100 + h))
        im.paste(tk, (int(w / 2 + w / 3 * math.sin(i / 15)), h // 5), tk)
        fr.write(im.tobytes())
    ff("-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", "24", "-i", "-", "-f", "lavfi", "-t", str(detik), "-i", "sine=f=330",
       *{"vp8": ["-c:v", "libvpx", "-cpu-used", "4", "-c:a", "libvorbis"], "vp9": ["-c:v", "libvpx-vp9", "-cpu-used", "6", "-row-mt", "1", "-c:a", "libopus"],
         "h264": ["-c:v", "libx264", "-preset", "medium", "-c:a", "aac"], "theora": ["-c:v", "libtheora", "-c:a", "libvorbis"]}[kodek],
       "-pix_fmt", "yuv420p", "-b:v", f"{kbps}k", p, masuk=fr.getvalue())


def _mv(g, *b):
    p = os.path.join(g, *b)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def kerangka_mz(g, kunci=False):
    for r, t in (("index.html", "<html></html>"), ("js/rmmz_core.js", INTI_MZ), ("js/rmmz_managers.js", INTI_MZ), ("js/plugins.js", "var $plugins = [];"),
                 ("data/System.json", json.dumps({"gameTitle": "Sim", "switches": [], **({"encryptionKey": KUNCI, "hasEncryptedImages": True} if kunci else {})}))):
        open(_mv(g, *r.split("/")), "w", encoding="utf-8").write(t)


def isi_mz(g):
    kerangka_mz(g)
    for i in range(10):
        lukisan(i, 1280, 720).save(_mv(g, "img", "pictures", f"cg_{i:02d}.png"))
    for i in range(12):
        tokoh(i, 500, 700).save(_mv(g, "img", "pictures", f"tokoh_{i:02d}.png"))
    for i in range(4):
        antarmuka(i, 1280, 720).save(_mv(g, "img", "pictures", f"menu_{i:02d}.png"))
    shutil.copyfile(_mv(g, "img", "pictures", "cg_00.png"), _mv(g, "img", "titles1", "judul.png"))         # salinan persis
    for i in range(6):
        petak(i, 768, 768).save(_mv(g, "img", "tilesets", f"t{i}.png"))
    for i in range(8):
        petak(50 + i, 576, 384).save(_mv(g, "img", "characters", f"k{i}.png"))
    for i in range(120):
        tokoh(200 + i, 60, 80, False).save(_mv(g, "img", "pictures", "ikon", f"i{i:03d}.png"))              # < 20 KB
    for i in range(6):
        lukisan(70 + i, 1280, 720).quantize(256).save(_mv(g, "img", "parallaxes2", f"palet{i}.png"))          # sudah berpalet
    for i in range(8):
        suara(_mv(g, "audio", "bgm", f"b{i}.ogg"), i, 100, 160)
        suara(_mv(g, "audio", "bgm", f"b{i}.m4a"), i, 100, 160)
    for i in range(60):
        suara(_mv(g, "audio", "se", f"s{i:03d}.ogg"), 100 + i, 0.4 + i % 4 * 0.4, 128)
        suara(_mv(g, "audio", "se", f"s{i:03d}.m4a"), 100 + i, 0.4 + i % 4 * 0.4, 128)
    video(_mv(g, "movies", "op.webm"), 1, 1280, 720, 12, 3000, "vp9")
    video(_mv(g, "movies", "ev.webm"), 2, 816, 624, 10, 1500, "vp8")


def isi_mz_kunci(g):
    """MZ dengan gambar dan suara terkunci memakai kunci di System.json (seperti hasil ekspor RPG Maker)."""
    kerangka_mz(g, True)
    k = bytes.fromhex(KUNCI)

    def kunci(p, ke):
        d = bytearray(open(p, "rb").read())
        for i in range(16):
            d[i] ^= k[i]
        open(ke, "wb").write(b"RPGMV\0\0\0\0\3\1\0\0\0\0\0" + d)
        os.remove(p)
    for i in range(6):
        p = _mv(g, "img", "pictures", f"cg{i}.png")
        (lukisan(300 + i, 1280, 720) if i % 2 else tokoh(300 + i, 600, 720)).save(p)
        kunci(p, p + "_")
    for i in range(150):
        p = _mv(g, "img", "pictures", f"kecil{i:03d}.png")
        tokoh(400 + i, 60, 80, False).save(p)
        kunci(p, p + "_")
    for i in range(50):
        p = _mv(g, "audio", "se", f"s{i:03d}.ogg")
        suara(p, 500 + i, 0.5 + i % 3 * 0.5, 128)
        kunci(p, p + "_")
    for i in range(3):
        p = _mv(g, "audio", "bgm", f"b{i}.ogg")
        suara(p, 600 + i, 80, 160)
        kunci(p, p + "_")


def isi_vn(g):
    """VN Ren'Py dengan media lepas (bukan engine web: tidak boleh WebP bernama .png)."""
    open(_mv(g, "game", "script.rpy"), "w").write('label start:\n    "Halo."\n')
    open(_mv(g, "renpy", "__init__.py"), "w").write("version_tuple = (8, 1, 3, 1)\n")
    for i in range(10):
        lukisan(700 + i, 1280, 720).save(_mv(g, "game", "images", f"bg{i}.png"))
    for i in range(12):
        tokoh(700 + i, 500, 700).save(_mv(g, "game", "images", f"t{i}.png"))
    for i in range(150):
        suara(_mv(g, "game", "voice", f"v{i:03d}.ogg"), 700 + i, 2.5 + i % 4, 96 if i % 2 else 80)
    for i in range(5):
        suara(_mv(g, "game", "bgm", f"b{i}.mp3"), 900 + i, 90, 192)
    video(_mv(g, "game", "op.ogv"), 5, 640, 480, 8, 1200, "theora")
    video(_mv(g, "game", "ed.mp4"), 6, 1280, 720, 10, 2500, "h264")


GAME = {"mz": isi_mz, "mz-kunci": isi_mz_kunci, "vn": isi_vn}


# ---------- lingkungan aplikasi tiruan ----------
def tiru_aplikasi(alat):
    """Pillow tanpa libwebp/libimagequant (membuka WebP gagal, seperti di aplikasi) dan kelas Android KompresGambar tiruan."""
    from PIL import WebPImagePlugin, features
    Image.init()
    simpan_webp, muat_webp = Image.SAVE["WEBP"], WebPImagePlugin
    cek, cek_f = features.check, features.check_feature
    features.check = lambda n: False if n == "webp" else cek(n)
    features.check_feature = lambda n: False if n == "libimagequant" else cek_f(n)
    muat_webp.SUPPORTED = False
    Image.SAVE.pop("WEBP")

    class KompresGambar:
        @staticmethod
        def _buat(src, keluar, mutu):
            im = Image.open(src)
            im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info else "RGB")
            im.encoderinfo, im.encoderconfig = {"quality": mutu, "method": 4, "alpha_quality": 100}, ()
            with open(keluar, "wb") as f:
                simpan_webp(im, f, keluar)
            return im

        @classmethod
        def webp(cls, src, keluar, mutu):
            cls._buat(src, keluar, mutu)
            return True

        @classmethod
        def webpSelisih(cls, src, keluar, mutu):
            """Tiruan KompresGambar.webpSelisih: rata-rata selisih kanal tiap baris ke-8, warna dikali alfa."""
            a = np.asarray(cls._buat(src, keluar, mutu).convert("RGBA"), np.float32)[::8]
            b = np.asarray(buka_webp(keluar).convert("RGBA"), np.float32)[::8]
            if a.shape != b.shape:
                return -1.0
            for z in (a, b):
                z[..., :3] *= z[..., 3:] / 255
            return float(np.abs(a - b).mean())

    def jclass(n):
        if n.endswith("KompresGambar") and not os.environ.get("SIM_TANPA_SELISIH"):
            return KompresGambar
        if n.endswith("KompresGambar"):
            return types.SimpleNamespace(webp=KompresGambar.webp)
        raise ImportError(n)
    sys.modules["java"] = types.SimpleNamespace(jclass=jclass)
    os.environ["PATH"] = alat
    os.environ.pop("PENERJEMAH_TES", None)


def buka_webp(p):
    from PIL import WebPImagePlugin
    WebPImagePlugin.SUPPORTED = True
    try:
        im = Image.open(p)
        im.load()
        return im
    finally:
        WebPImagePlugin.SUPPORTED = False


def cpu():
    a, b = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime + a.ru_stime, b.ru_utime + b.ru_stime


def buka_media(p, em, kunci):
    d = open(p, "rb").read()
    if d[:5] == b"RPGMV":
        d = bytearray(d[16:])
        for i in range(16):
            d[i] ^= kunci[i]
        d = bytes(d)
    return d


def periksa(asli, hasil, em, ffmpeg, kunci, tmp):
    """-> (masalah atau "", mutu). Gambar: rata-rata selisih piksel yang terlihat; suara/video: lama putar sama dan terbaca sampai akhir."""
    a, b = buka_media(asli, em, kunci), buka_media(hasil, em, kunci)
    if em == ".png":
        x = Image.open(io.BytesIO(a)).convert("RGBA")
        open(tmp, "wb").write(b)
        y = buka_webp(tmp).convert("RGBA") if b[:4] == b"RIFF" else Image.open(io.BytesIO(b)).convert("RGBA")
        if x.size != y.size:
            return "ukuran gambar berubah", None
        m, n = np.asarray(x, np.float32).copy(), np.asarray(y, np.float32).copy()
        for z in (m, n):
            z[..., :3] *= z[..., 3:] / 255
        return "", float(np.abs(m - n).mean())
    lama = []
    for i, d in enumerate((a, b)):
        t = f"{tmp}{i}{em}"
        open(t, "wb").write(d)
        r = subprocess.run([ffmpeg, "-v", "error", "-stats", "-i", t, "-f", "null", "-"], capture_output=True, text=True)
        os.remove(t)
        if i and (r.returncode or [x for x in r.stderr.splitlines() if "rror" in x]):
            return "tidak terbaca: " + r.stderr[-120:], None
        w = [x for x in r.stderr.replace("\r", "\n").split("time=")[1:]]
        j, k, s = w[-1].split()[0].split(":")
        lama.append(int(j) * 3600 + int(k) * 60 + float(s))
    return ("" if abs(lama[0] - lama[1]) < 0.15 else f"lama putar {lama[0]:.2f} -> {lama[1]:.2f}"), None


def ukur(a, nama):
    g = os.path.join(a.kerja, "game", nama)
    if not os.path.exists(os.path.join(g, ".jadi")):
        shutil.rmtree(g, ignore_errors=True)
        os.makedirs(g)
        GAME[nama](g)
        open(os.path.join(g, ".jadi"), "w").close()
    ffmpeg = os.path.join(a.alat, "ffmpeg")
    root = os.path.join(a.kerja, "root")
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    os.environ["PENERJEMAH_ROOT"] = root
    sys.path.insert(0, a.repo)
    sys.argv = ["penerjemah.py"]
    tiru_aplikasi(a.alat)
    import penerjemah as P
    P.SET["kompres_hemat"] = a.hemat
    P.SET["kompres_mode"] = a.mode
    jenis, kunci_j, asli_satu = {}, threading.Lock(), P.kompres_satu

    def satu(src, ekst, *x, **k):                         # CPU per jenis: hanya tepat dengan 1 pekerja (--pekerja 1)
        c0, t0 = cpu(), time.time()
        h = asli_satu(src, ekst, *x, **k)
        c1 = cpu()
        with kunci_j:
            kel = ekst + (" petak" if k.get("lossless") else "")
            e = jenis.setdefault(kel, [0, 0.0, 0.0, 0.0])
            e[0] += 1
            e[1] += time.time() - t0
            e[2] += c1[0] - c0[0]
            e[3] += c1[1] - c0[1]
        return h
    if a.pekerja:
        P.kompres_satu = satu
        P.os.cpu_count = lambda: 2 * a.pekerja
    else:
        P.os.cpu_count = lambda: 8
    pr = P.siapkan_game(g)
    luar = io.StringIO()
    asli_out, c0, t0 = sys.stdout, cpu(), time.time()
    sys.stdout = luar
    try:
        hasil = P.jalankan_kompres(pr, a.tingkat)
    finally:
        sys.stdout = asli_out
    t1, c1 = time.time(), cpu()
    kunci = P._kunci_mv(pr)
    rss = (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024)
    media = P.daftar_media(pr)
    per, masalah = {}, []
    for rel, p, ek, em, enk in media:
        e = per.setdefault(em, {"file": 0, "asli": 0, "hasil": 0, "dikecilkan": 0, "webp": 0, "mutu": []})
        e["file"] += 1
        e["asli"] += os.path.getsize(p)
        h = hasil.get(rel)
        e["hasil"] += os.path.getsize(h or p)
        if h:
            e["dikecilkan"] += 1
            m, mutu = periksa(p, h, em, ffmpeg, kunci, os.path.join(root, "cek"))
            e["webp"] += em == ".png" and buka_media(h, em, kunci)[:4] == b"RIFF"
            if m:
                masalah.append((rel, m))
            if mutu is not None:
                e["mutu"].append(mutu)
    for e in per.values():
        m = e.pop("mutu")
        e["selisih_rata"], e["selisih_maks"] = (round(sum(m) / len(m), 2), round(max(m), 2)) if m else (None, None)
    t2 = time.time()
    sys.stdout = io.StringIO()
    try:
        P.jalankan_kompres(pr, a.tingkat)
    finally:
        sys.stdout = asli_out
    return {"game": nama, "waktu": round(t1 - t0, 1), "cpu_sendiri": round(c1[0] - c0[0], 1), "cpu_program": round(c1[1] - c0[1], 1),
            "cpu": round(sum(c1) - sum(c0), 1), "mem_mb": rss, "ulang": round(time.time() - t2, 2), "per": per, "masalah": masalah,
            "jenis": {k: [v[0]] + [round(x, 2) for x in v[1:]] for k, v in jenis.items()}, "log": luar.getvalue()[-1500:]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("kerja"), ap.add_argument("alat")
    ap.add_argument("--repo", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    ap.add_argument("--game", default=",".join(GAME))
    ap.add_argument("--tingkat", default="sedang")
    ap.add_argument("--json"), ap.add_argument("--hemat", action="store_true"), ap.add_argument("--rinci", action="store_true")
    ap.add_argument("--pekerja", type=int, default=0)
    ap.add_argument("--mode", default="cepat", choices=("cepat", "lengkap"))
    ap.add_argument("--satu", help=argparse.SUPPRESS)
    a = ap.parse_args()
    a.kerja, a.alat, a.repo = map(os.path.abspath, (a.kerja, a.alat, a.repo))
    if a.satu:                                            # tiap game di proses sendiri: memori puncak tidak tercampur
        r = ukur(a, a.satu)
        open(a.json, "w").write(json.dumps(r))
        sys.exit()
    semua = []
    for n in a.game.split(","):
        f = os.path.join(a.kerja, f"_{n}.json")
        os.makedirs(a.kerja, exist_ok=True)
        subprocess.run([sys.executable, os.path.abspath(__file__), a.kerja, a.alat, "--repo", a.repo, "--tingkat", a.tingkat, "--json", f, "--satu", n,
                        "--pekerja", str(a.pekerja), "--mode", a.mode] + (["--hemat"] if a.hemat else []), check=True)
        r = json.load(open(f))
        semua.append(r)
        print(f"{n}: waktu {r['waktu']} dtk | CPU {r['cpu']} (sendiri {r['cpu_sendiri']}, program {r['cpu_program']}) | memori {r['mem_mb']} MB | ulang {r['ulang']} dtk")
        for k, e in sorted(r["per"].items()):
            print(f"   {k:6} {e['file']:4} file, {e['dikecilkan']:3} dikecilkan ({e['webp']} webp)  {e['asli'] / 1e6:7.2f} -> {e['hasil'] / 1e6:7.2f} MB"
                  f"  selisih {e['selisih_rata']} / {e['selisih_maks']}")
        for k, v in r["jenis"].items():
            print(f"   [{k}] {v[0]} panggilan, {v[1]} dtk, CPU sendiri {v[2]}, program {v[3]}")
        if r["masalah"]:
            print("   MASALAH:", r["masalah"][:8])
        if a.rinci:
            print(r["log"])
    if a.json:
        json.dump(semua, open(a.json, "w"), indent=1)
