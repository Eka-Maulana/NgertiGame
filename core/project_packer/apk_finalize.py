"""APK milikmu sendiri: tulis ulang dengan perataan zipalign, lalu tanda tangani dengan keystore lokalmu.

- Di aplikasi Android: memakai penanda apksig bawaan NgertiGame (com.oneclick.translate.Penanda), yang
  menerima keystore PKCS12 (satu sandi untuk keystore dan kunci).
- Di PC/Termux: memakai program apksigner; sandi dikirim lewat variabel lingkungan, bukan argumen.

Modul ini hanya merapikan dan menandatangani; isi APK tidak dibaca selain untuk disalin apa adanya."""
from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib
from dataclasses import dataclass

from .manifest import PackError

# Entri yang disimpan tanpa kompresi: wajib untuk resources.arsc (Android 11+) dan .so (dimuat langsung),
# dan percuma dikompres untuk media yang sudah terkompresi.
EKS_SIMPAN = (".so", ".arsc", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ogg", ".mp3", ".m4a", ".aac", ".opus",
              ".mp4", ".webm", ".ogv", ".mkv", ".zip", ".7z", ".pck", ".obb", ".rpgmvp", ".rpgmvo", ".rpgmvm")
EKS_TANDA_LAMA = (".sf", ".rsa", ".dsa", ".ec")


def is_old_signature(name: str) -> bool:
    n = name.upper()
    if not n.startswith("META-INF/") or "/" in n[len("META-INF/"):]:
        return False
    return n == "META-INF/MANIFEST.MF" or n.lower().endswith(EKS_TANDA_LAMA)


def _waktu_dos(t: float):
    lt = time.localtime(max(t, 315532800))
    tanggal = ((lt.tm_year - 1980) << 9) | (lt.tm_mon << 5) | lt.tm_mday
    jam = (lt.tm_hour << 11) | (lt.tm_min << 5) | (lt.tm_sec // 2)
    return tanggal, jam


def write_aligned_zip(dst: str, entries) -> None:
    """entries: iterable (nama, metode 0/8, crc, ukuran_asli, sumber_data, (tanggal, jam)); sumber_data = bytes
    atau path file berisi data yang SUDAH dalam bentuk metode itu. Data STORED rata 4 byte (.so rata 4096),
    sama seperti zipalign -p."""
    with open(dst, "wb") as o:
        pusat = []
        for nama, metode, crc, uk, data, (tgl, jam) in entries:
            nb = nama.encode("utf-8")
            pos = o.tell()
            awal = pos + 30 + len(nb)
            rata = (4096 if nama.endswith(".so") else 4) if metode == 0 else 1
            ekstra = b""
            if rata > 1 and awal % rata:
                kurang = (rata - (awal + 6) % rata) % rata
                ekstra = struct.pack("<HHH", 0xD935, 2 + kurang, rata) + b"\0" * kurang
            flag = 0x0800 if any(c > 127 for c in nb) else 0
            n_data = os.path.getsize(data) if isinstance(data, str) else len(data)
            if n_data > 0xFFFFFFFF or uk > 0xFFFFFFFF:
                raise PackError("Entri terlalu besar untuk APK (lebih dari 4 GB): %s" % nama)
            o.write(struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, flag, metode, jam, tgl, crc, n_data, uk,
                                len(nb), len(ekstra)) + nb + ekstra)
            if isinstance(data, str):
                with open(data, "rb") as f:
                    shutil.copyfileobj(f, o, 1 << 20)
            else:
                o.write(data)
            pusat.append((nb, metode, crc, uk, n_data, tgl, jam, pos, flag))
        cd = o.tell()
        for nb, metode, crc, uk, cs, tgl, jam, pos, flag in pusat:
            o.write(struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 20, 20, flag, metode, jam, tgl, crc, cs, uk,
                                len(nb), 0, 0, 0, 0, 0, pos) + nb)
        akhir = o.tell()
        o.write(struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, len(pusat), len(pusat), akhir - cd, cd, 0))


def _siapkan_file(nama: str, src: str, kerja: str, idx: int):
    """-> (metode, crc, ukuran_asli, sumber_data). Kompresi deflate ditulis ke file sementara (hemat memori)."""
    uk = os.path.getsize(src)
    crc = 0
    with open(src, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            crc = zlib.crc32(blok, crc)
    if nama.lower().endswith(EKS_SIMPAN) or nama == "resources.arsc" or uk == 0:
        return 0, crc & 0xFFFFFFFF, uk, src
    tmp = os.path.join(kerja, "d%06d" % idx)
    kom = zlib.compressobj(6, zlib.DEFLATED, -15)
    with open(src, "rb") as f, open(tmp, "wb") as o:
        for blok in iter(lambda: f.read(1 << 20), b""):
            o.write(kom.compress(blok))
        o.write(kom.flush())
    if os.path.getsize(tmp) >= uk:  # tidak mengecil: simpan saja
        os.remove(tmp)
        return 0, crc & 0xFFFFFFFF, uk, src
    return 8, crc & 0xFFFFFFFF, uk, tmp


def build_apk_from_dir(files, dst: str) -> int:
    """files: [(nama_di_apk, path_sumber)] dari folder APK yang sudah dibongkar. Tanda tangan lama dibuang.
    -> jumlah entri."""
    kerja = tempfile.mkdtemp(prefix=".apk_isi_", dir=os.path.dirname(os.path.abspath(dst)) or ".")
    try:
        daftar = [(n, s) for n, s in files if not is_old_signature(n)]
        # AndroidManifest.xml dan resources.arsc di depan (lebih cepat dibaca sistem)
        daftar.sort(key=lambda x: (x[0] not in ("AndroidManifest.xml", "resources.arsc"), x[0]))

        def entri():
            for i, (nama, src) in enumerate(daftar):
                metode, crc, uk, data = _siapkan_file(nama, src, kerja, i)
                yield nama, metode, crc, uk, data, _waktu_dos(os.path.getmtime(src))
        write_aligned_zip(dst, entri())
        return len(daftar)
    finally:
        shutil.rmtree(kerja, ignore_errors=True)


def _data_mentah(z: zipfile.ZipFile, info: zipfile.ZipInfo) -> bytes:
    f = z.fp
    f.seek(info.header_offset)
    h = f.read(30)
    nl, el = struct.unpack("<HH", h[26:30])
    f.seek(info.header_offset + 30 + nl + el)
    return f.read(info.compress_size)


def align_apk(src: str, dst: str) -> int:
    """Salin APK ke dst dengan perataan zipalign; data entri tidak dikompres ulang. Tanda tangan lama dibuang
    (akan diganti saat ditandatangani). -> jumlah entri."""
    with zipfile.ZipFile(src) as z:
        infos = [i for i in z.infolist() if not i.is_dir() and not is_old_signature(i.filename)]
        for i in infos:
            if i.compress_type not in (0, 8):
                raise PackError("Metode kompresi tidak didukung di %s: %s" % (i.filename, i.compress_type))
            if i.flag_bits & 0x1:
                raise PackError("Entri zip terkunci tidak didukung: %s" % i.filename)

        def entri():
            for i in infos:
                y, m, d, hh, mm, ss = i.date_time
                tgl = ((max(y, 1980) - 1980) << 9) | (m << 5) | d
                jam = (hh << 11) | (mm << 5) | (ss // 2)
                yield i.filename, i.compress_type, i.CRC, i.file_size, _data_mentah(z, i), (tgl, jam)
        write_aligned_zip(dst, entri())
        return len(infos)


def check_alignment(apk: str) -> list:
    """Daftar masalah perataan (kosong = rapi)."""
    masalah = []
    with zipfile.ZipFile(apk) as z:
        for i in z.infolist():
            if i.compress_type != 0 or i.is_dir():
                continue
            z.fp.seek(i.header_offset)
            h = z.fp.read(30)
            nl, el = struct.unpack("<HH", h[26:30])
            awal = i.header_offset + 30 + nl + el
            rata = 4096 if i.filename.endswith(".so") else 4
            if awal % rata:
                masalah.append("%s tidak rata %d byte" % (i.filename, rata))
    return masalah


@dataclass
class SignConfig:
    keystore: str                       # path keystore lokalmu (PKCS12 untuk penanda di aplikasi)
    alias: str
    password: str | None = None         # sandi keystore & kunci; atau pakai password_env
    password_env: str | None = None     # nama variabel lingkungan berisi sandi
    key_password: str | None = None     # bila sandi kunci berbeda (khusus apksigner di PC/Termux)
    v1: bool = False                    # skema JAR, hanya perlu untuk Android 5 dan 6
    apksigner: str = "apksigner"
    signer: object = None               # objek dengan tandatangani(apk, ks, pass, alias, v1); None = otomatis

    def resolve_password(self) -> str:
        if self.password:
            return self.password
        if self.password_env and os.environ.get(self.password_env):
            return os.environ[self.password_env]
        raise PackError("Sandi keystore belum diisi (password atau password_env)")


def _penanda_aplikasi():
    """Penanda apksig milik aplikasi NgertiGame bila berjalan di dalamnya; None di PC/Termux."""
    for nama in ("penerjemah", "__main__"):
        mod = sys.modules.get(nama)
        if mod is not None and getattr(mod, "PENANDA", None) is not None:
            return mod.PENANDA
    try:
        from java import jclass  # tersedia di Chaquopy
        return jclass("com.oneclick.translate.Penanda")
    except Exception:
        return None


def sign_apk(apk: str, cfg: SignConfig) -> str:
    """Tanda tangani apk di tempat. -> "" bila berhasil, atau pesan galat (sandi tidak pernah ikut ditampilkan)."""
    if not os.path.isfile(cfg.keystore):
        return "keystore tidak ditemukan: %s" % cfg.keystore
    try:
        sandi = cfg.resolve_password()
    except PackError as e:
        return str(e)
    penanda = cfg.signer if cfg.signer is not None else _penanda_aplikasi()
    if penanda is not None:
        err = str(penanda.tandatangani(apk, cfg.keystore, sandi, cfg.alias, bool(cfg.v1)) or "")
        return err.replace(sandi, "***") if sandi else err
    alat = shutil.which(cfg.apksigner) if not os.path.dirname(cfg.apksigner) else cfg.apksigner
    if not alat or not os.path.isfile(alat):
        return "apksigner tidak ditemukan (Termux: pkg install apksigner)"
    env = dict(os.environ, NGERTI_KS_PASS=sandi, NGERTI_KEY_PASS=cfg.key_password or sandi)
    args = [alat, "sign", "--ks", cfg.keystore, "--ks-key-alias", cfg.alias, "--ks-pass", "env:NGERTI_KS_PASS",
            "--key-pass", "env:NGERTI_KEY_PASS", "--v1-signing-enabled", "true" if cfg.v1 else "false",
            "--v2-signing-enabled", "true", "--v3-signing-enabled", "true", apk]
    try:
        r = subprocess.run(args, capture_output=True, text=True, errors="replace", env=env, timeout=600)
    except subprocess.TimeoutExpired:
        return "apksigner tidak selesai dalam 600 detik"
    if os.path.exists(apk + ".idsig"):
        os.remove(apk + ".idsig")
    if r.returncode != 0:
        return ((r.stderr or r.stdout).strip() or "apksigner keluar dengan kode %d" % r.returncode).replace(sandi, "***")
    return ""


def sign_config_from(opt) -> SignConfig | None:
    if not opt.keystore:
        return None
    return SignConfig(keystore=opt.keystore, alias=opt.key_alias or "", password=opt.keystore_password,
                      password_env=opt.keystore_password_env, key_password=opt.key_password, v1=opt.sign_v1,
                      apksigner=opt.apksigner, signer=opt.signer)


def finalize_apk(apk_in: str, apk_out: str, options=None) -> dict:
    """APK milikmu: zipalign lalu tanda tangan ulang dengan keystore lokalmu. options: PackOptions/dict."""
    from .options import PackOptions
    opt = PackOptions.from_any(options)
    cfg = sign_config_from(opt)
    if cfg is None and opt.require_signature:
        raise PackError("Isi keystore (dan key_alias, sandi) untuk menandatangani APK")
    apk_out = os.path.abspath(apk_out)
    induk = os.path.dirname(apk_out) or "."
    os.makedirs(induk, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".pack_", suffix=".apk", dir=induk)
    os.close(fd)
    try:
        n = align_apk(apk_in, tmp)
        return _tutup_apk(tmp, apk_out, cfg, n)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _tutup_apk(tmp: str, apk_out: str, cfg, n: int) -> dict:
    masalah = check_alignment(tmp)
    if masalah:
        raise PackError("Perataan zip gagal: " + "; ".join(masalah[:5]))
    signed = False
    if cfg is not None:
        if not cfg.alias:
            raise PackError("key_alias belum diisi")
        err = sign_apk(tmp, cfg)
        if err:
            raise PackError("Tanda tangan gagal: " + err[:500])
        signed = True
    os.replace(tmp, apk_out)
    return {"entries": n, "aligned": True, "signed": signed}
