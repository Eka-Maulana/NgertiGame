"""Membuat ikon kecil notifikasi (drawable-*/ic_notif.png) dari logo_asli.png.

Hasilnya siluet putih berlatar transparan: Android hanya memakai bentuknya
dan mewarnainya sendiri (putih di bar gelap, abu di bar terang). Garis logo
ditebalkan supaya tetap jelas di ukuran 24 dp.

Jalankan dari folder android:  python3 ikon/buat_ikon_notif.py
"""
import os
from PIL import Image, ImageFilter

DI_SINI = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(DI_SINI, "..", "app", "src", "main", "res")
UKURAN = {"mdpi": 24, "hdpi": 36, "xhdpi": 48, "xxhdpi": 72, "xxxhdpi": 96}
TEBAL = 11  # piksel pada logo 500 px


def siluet():
    lg = Image.open(os.path.join(DI_SINI, "logo_asli.png")).convert("RGBA")
    dasar = Image.new("RGBA", lg.size, (0, 0, 0, 255))
    dasar.alpha_composite(lg)
    terang = dasar.convert("L")
    a = terang.point(lambda v: 0 if v < 60 else (255 if v > 190 else int((v - 60) * 255 / 130)))
    x0, y0, x1, y1 = a.getbbox()
    # tebalkan dengan ujung membulat: blur lalu ambang
    a = a.filter(ImageFilter.GaussianBlur(TEBAL / 2)).point(
        lambda v: 0 if v < 45 else (255 if v > 75 else int((v - 45) * 255 / 30)))
    a = a.crop((x0 - TEBAL, y0 - TEBAL, x1 + TEBAL, y1 + TEBAL))
    w, h = a.size
    s = max(w, h)
    pad = int(s * 0.06)
    kanvas = Image.new("L", (s + 2 * pad, s + 2 * pad), 0)
    kanvas.paste(a, ((s + 2 * pad - w) // 2, (s + 2 * pad - h) // 2))
    return kanvas


def main():
    al = siluet()
    for nama, px in UKURAN.items():
        m = al.resize((px, px), Image.LANCZOS)
        im = Image.new("RGBA", (px, px), (255, 255, 255, 0))
        im.putalpha(m)
        folder = os.path.join(RES, "drawable-" + nama)
        os.makedirs(folder, exist_ok=True)
        im.save(os.path.join(folder, "ic_notif.png"), optimize=True)
        print(nama, px)


if __name__ == "__main__":
    main()
