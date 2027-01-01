"""Pembungkus dan pemeriksa APK untuk sim_kemas.py: game buatan dibungkus jadi APK, APK pecahan (.apks/.xapk/.apkm), atau APK + OBB seperti
bentuk aslinya, lalu hasil kemas ulang diperiksa pembaca lain (zipfile, zipalign, apksigner), bukan pembaca NgertiGame."""
import hashlib
import os
import re
import struct
import subprocess
import zipfile
import zlib

PAKET = "com.sim.kota"
NS = "http://schemas.android.com/apk/res/android"
ATTR = {"minSdkVersion": 0x0101020C, "targetSdkVersion": 0x01010270, "versionCode": 0x0101021B, "extractNativeLibs": 0x010104EA, "name": 0x01010003,
        "label": 0x01010001, "isSplitRequired": 0x01010591, "value": 0x01010024}


def axml(paket=PAKET, versi=7, min_sdk=23, target=34, ekstrak=False, split=None, label="Kota", wajib_split=False):
    """AndroidManifest.xml biner (string pool UTF-8 + resource map + elemen)."""
    res = list(ATTR)
    pool = list(res)

    def s(t):
        if t not in pool[len(res):]:
            pool.append(t)
            return len(pool) - 1
        return pool.index(t, len(res))
    out = []

    def buka(nama, *attr):
        b = b""
        for k, v in attr:
            if k in ATTR:
                ns, i = s(NS), res.index(k)
            else:
                ns, i = 0xFFFFFFFF, s(k)
            if isinstance(v, bool):
                b += struct.pack("<IIIHBBI", ns, i, 0xFFFFFFFF, 8, 0, 0x12, 0xFFFFFFFF if v else 0)
            elif isinstance(v, int):
                b += struct.pack("<IIIHBBI", ns, i, 0xFFFFFFFF, 8, 0, 0x10, v)
            else:
                b += struct.pack("<IIIHBBI", ns, i, s(v), 8, 0, 3, s(v))
        out.append(struct.pack("<HHIII", 0x0102, 16, 36 + len(b), 1, 0xFFFFFFFF) + struct.pack("<IIHHHHHH", 0xFFFFFFFF, s(nama), 20, 20, len(b) // 20, 0, 0, 0) + b)

    def tutup(nama):
        out.append(struct.pack("<HHIIIII", 0x0103, 16, 24, 1, 0xFFFFFFFF, 0xFFFFFFFF, s(nama)))
    out.append(struct.pack("<HHIIIII", 0x0100, 16, 24, 1, 0xFFFFFFFF, s("android"), s(NS)))
    buka("manifest", ("versionCode", versi), *([("isSplitRequired", True)] if wajib_split else []), ("package", paket), *([("split", split)] if split else []))
    buka("uses-sdk", ("minSdkVersion", min_sdk), ("targetSdkVersion", target))
    tutup("uses-sdk")
    buka("application", ("extractNativeLibs", ekstrak), ("label", label))
    if not split:
        buka("activity", ("name", paket + ".Main"), ("label", label))
        tutup("activity")
    tutup("application")
    tutup("manifest")
    out.append(struct.pack("<HHIIIII", 0x0101, 16, 24, 1, 0xFFFFFFFF, s("android"), s(NS)))
    isi, off = bytearray(), []
    for t in pool:
        off.append(len(isi))
        b = t.encode()
        isi += bytes([len(t), len(b)]) + b + b"\0"
    isi += bytes(-len(isi) % 4)
    p = struct.pack("<HHIIIIII", 1, 28, 28 + 4 * len(pool) + len(isi), len(pool), 0, 0x100, 28 + 4 * len(pool), 0) + struct.pack(f"<{len(pool)}I", *off) + bytes(isi)
    rm = struct.pack("<HHI", 0x0180, 8, 8 + 4 * len(res)) + struct.pack(f"<{len(res)}I", *ATTR.values())
    b = p + rm + b"".join(out)
    return struct.pack("<HHI", 3, 8, 8 + len(b)) + b


def elf(n=3000, rata=0x4000):
    """Pustaka .so arm64 kecil dengan satu segmen LOAD."""
    k = b"\x7fELF\2\1\1" + bytes(9) + struct.pack("<HHIQQQIHHHHHH", 3, 183, 1, 0, 64, 0, 0, 64, 56, 1, 0, 0, 0)
    return k + struct.pack("<IIQQQQQQ", 1, 5, 0, 0, 0, n, n, rata) + bytes((i * 37 + 11) & 255 for i in range(n))


class ZI(zipfile.ZipInfo):
    """Nama ditulis UTF-8 tanpa tanda UTF-8 (seperti aapt lama)."""
    __slots__ = ()

    def _encodeFilenameFlags(self):
        return self.filename.encode("utf-8"), self.flag_bits & ~0x800


def tulis_zip(path, entri, rata_so=16384, tanpa_tanda=False):
    """entri: [(nama, bytes|path, metode)] ditulis seperti alat build: STORED rata 4 byte, .so rata `rata_so`."""
    with zipfile.ZipFile(path, "w") as z:
        for nama, b, m in entri:
            zi = (ZI if tanpa_tanda else zipfile.ZipInfo)(nama, (2024, 5, 6, 7, 8, 10))
            zi.compress_type = m
            if m == 0:
                r = rata_so if nama.endswith(".so") else 4
                a = z.fp.tell() + 30 + len(nama.encode("utf-8"))
                zi.extra = struct.pack("<HHH", 0xD935, 2 + (-(a + 6)) % r, r) + bytes((-(a + 6)) % r)
            z.writestr(zi, open(b, "rb").read() if isinstance(b, str) else b)


SIMPAN = (".png", ".jpg", ".ogg", ".m4a", ".mp3", ".resS", ".resource", ".bundle", ".unity3d", ".pak", ".utoc", ".ucas", ".pck", ".so", ".arsc", ".obb", ".rpa", ".webp")


def metode(n):
    return 0 if n.endswith(SIMPAN) or n == "resources.arsc" else 8


def md5_unity(path):
    """Tanda file OBB yang dicatat Unity di settings.xml: MD5 dari 65558 byte terakhir."""
    u = os.path.getsize(path)
    with open(path, "rb") as f:
        f.seek(max(0, u - 65558))
        return hashlib.md5(f.read()).hexdigest()


def inti_apk(nama_so="libmain.so", split=None, rata_elf=0x4000, **op):
    out = [("AndroidManifest.xml", axml(split=split, **op), 8), ("resources.arsc", b"\2\0\x0c\0" + bytes(400), 0)]
    if not split:
        out += [("classes.dex", b"dex\n035\0" + bytes(200), 8), ("res/ikon.png", b"\x89PNG\r\n\x1a\n" + bytes(50), 0),
                ("META-INF/services/kotlin.Uji", b"a.b.C\n", 8), ("META-INF/CERT.SF", b"sf", 8), ("META-INF/CERT.RSA", b"rsa", 8), ("META-INF/MANIFEST.MF", b"Manifest-Version: 1.0\n", 8)]
    if nama_so:
        out.append((f"lib/arm64-v8a/{nama_so}", elf(rata=rata_elf), 8 if op.get("ekstrak") else 0))
    return out


# ---------------------------------------------------------------- pemeriksa
def _data_awal(f, i):
    f.seek(i.header_offset + 26)
    a, b = struct.unpack("<HH", f.read(4))
    return i.header_offset + 30 + a + b


def nama_mentah(path):
    """{nama byte mentah: (crc, ukuran, metode, posisi data)} dibaca langsung dari direktori pusat; nama kembar dilaporkan."""
    out, kembar = {}, []
    with open(path, "rb") as f:
        f.seek(0, 2)
        u = f.tell()
        f.seek(max(0, u - 70000))
        e = f.read()
        p = e.rfind(b"PK\5\6")
        n, uk, cd = struct.unpack_from("<HII", e, p + 10)
        f.seek(cd)
        d = f.read(uk)
        i = 0
        for _ in range(n):
            m, crc, cs, us, nl, el, cl = struct.unpack_from("<H4xIIIHHH", d, i + 10)
            off = struct.unpack_from("<I", d, i + 42)[0]
            nm = d[i + 46:i + 46 + nl]
            f.seek(off + 26)
            a, b = struct.unpack("<HH", f.read(4))
            f.seek(off + 30)
            if f.read(nl) != nm:
                kembar.append(f"nama lokal beda: {nm!r}")
            if nm in out:
                kembar.append(f"nama kembar: {nm!r}")
            out[nm] = (crc, us, m, off + 30 + a + b)
            i += 46 + nl + el + cl
    return out, kembar


def periksa_wadah(asli, baru, boleh, apk=True, nama=""):
    """Bandingkan zip asli dan hasil. boleh(nama) -> True bila isi entri itu memang boleh berubah. -> [masalah]"""
    a, _ = nama_mentah(asli)
    b, h = nama_mentah(baru)
    h = [f"{nama}: {x}" for x in h]
    try:
        with zipfile.ZipFile(baru) as z:
            r = z.testzip()
            if r:
                h.append(f"{nama}: isi rusak {r}")
    except Exception as ex:
        return h + [f"{nama}: tidak bisa dibuka {ex!r}"]
    for n, (crc, us, m, pos) in a.items():
        t = n.decode("utf-8", "replace")
        if apk and re.match(r"META-INF/(.*\.(SF|RSA|DSA|EC)|MANIFEST\.MF)$", t):
            continue
        if n not in b:
            h.append(f"{nama}: hilang {t}")
            continue
        c2, u2, m2, p2 = b[n]
        if (c2, u2) != (crc, us) and not boleh(t):
            h.append(f"{nama}: berubah {t}")
        if m == 0 and m2 != 0:
            h.append(f"{nama}: tadinya tanpa kompresi, sekarang dikompres {t}")
        if m2 == 0:
            r = 1
            for k in (4, 4096, 16384):
                if pos % k == 0 and m == 0 and (k == 4 or t.endswith(".so")):
                    r = k
            if t.endswith(".so") and t.startswith("lib/"):
                r = max(r, 4096)
            if p2 % max(4, r):
                h.append(f"{nama}: tidak rata {max(4, r)} {t}")
    for n, (_, _, m2, p2) in b.items():
        t = n.decode("utf-8", "replace")
        if n in a:
            continue
        if not boleh(t) and not (apk and t.startswith("META-INF/")):
            h.append(f"{nama}: entri asing {t}")
        eks = os.path.splitext(t)[1].lower()
        sdr = [v[2] for k, v in a.items() if os.path.splitext(k.decode("utf-8", "replace"))[1].lower() == eks]
        if (sdr and all(x == 0 for x in sdr) or eks in (".pak", ".utoc", ".ucas", ".so")) and m2 != 0:
            h.append(f"{nama}: file baru dikompres padahal jenisnya tanpa kompresi {t}")
        if m2 == 0 and p2 % 4:
            h.append(f"{nama}: file baru tidak rata 4 {t}")
    return h


def tanda_sah(path, min_sdk=24):
    """-> (sidik sertifikat | None, pesan) menurut apksigner."""
    r = subprocess.run(["apksigner", "verify", "--min-sdk-version", str(min_sdk), "--print-certs", path], capture_output=True, text=True)
    m = re.search(r"certificate SHA-256 digest: (\w+)", r.stdout)
    return (m.group(1) if r.returncode == 0 and m else None), (r.stdout + r.stderr)[-400:]


def rata(path):
    r = subprocess.run(["zipalign", "-c", "-p", "4", path], capture_output=True, text=True)
    return r.returncode == 0
