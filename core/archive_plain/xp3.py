"""KiriKiri .xp3 tanpa filter enkripsi.

Tanda enkripsi/proteksi yang membuat arsip TIDAK diproses (ENCRYPTED_UNSUPPORTED):
- flag 'protected' (bit 31) di chunk info: pembuat game meminta file tidak diekstrak
- chunk tabel nama ter-hash (hnfn/eliF/Yuzu/neko) yang dipakai skema enkripsi
- checksum adler32 isi tidak cocok setelah dibuka: isi sudah melewati filter enkripsi
"""
from __future__ import annotations

import struct
import zlib

from .base import ArchiveEntry, EncryptedArchive, PlainArchiveAdapter, read_head

MAGIC = b"XP3\r\n \n\x1a\x8b\x67\x01"
NAME_HASH_CHUNKS = {b"hnfn", b"eliF", b"Yuzu", b"neko", b"Hnfn"}
SAMPLE_CHECK = 3


class Xp3Adapter(PlainArchiveAdapter):
    name = "xp3"
    extensions = (".xp3",)

    def can_handle(self, path):
        return read_head(path, 11) == MAGIC

    def _index(self, path):
        with open(path, "rb") as f:
            if f.read(11) != MAGIC:
                raise ValueError("bukan arsip XP3")
            off = struct.unpack("<Q", f.read(8))[0]
            if off == 0x17:
                f.seek(0x17)
                _ver, _flag, _tsize, off = struct.unpack("<IBQQ", f.read(21))
            f.seek(off)
            flag = f.read(1)
            if not flag:
                raise ValueError("indeks XP3 terpotong")
            if flag[0] & 7 == 1:
                csize, _rsize = struct.unpack("<QQ", f.read(16))
                try:
                    data = zlib.decompress(f.read(csize))
                except zlib.error:
                    raise EncryptedArchive("indeks XP3 tidak bisa dibuka (kemungkinan terenkripsi)") from None
            elif flag[0] & 7 == 0:
                data = f.read(struct.unpack("<Q", f.read(8))[0])
            else:
                raise EncryptedArchive("jenis indeks XP3 tidak standar; tidak diproses")
        entries, pos = [], 0
        while pos + 12 <= len(data):
            tag, size = data[pos:pos + 4], struct.unpack("<Q", data[pos + 4:pos + 12])[0]
            chunk = data[pos + 12:pos + 12 + size]
            pos += 12 + size
            if tag in NAME_HASH_CHUNKS:
                raise EncryptedArchive(f"XP3 memakai tabel nama ter-hash ({tag.decode('latin-1')}), tanda skema "
                                       "enkripsi; tidak diproses")
            if tag != b"File":
                continue
            name, segs, prot, adler, p = None, [], False, None, 0
            while p + 12 <= len(chunk):
                t2, s2 = chunk[p:p + 4], struct.unpack("<Q", chunk[p + 4:p + 12])[0]
                c2 = chunk[p + 12:p + 12 + s2]
                p += 12 + s2
                if t2 == b"info":
                    fl, osz, _psz, nl = struct.unpack("<IQQH", c2[:22])
                    name = c2[22:22 + nl * 2].decode("utf-16-le", "replace").replace("\\", "/")
                    prot = bool(fl & 0x80000000)
                elif t2 == b"segm":
                    for i in range(0, len(c2) - 27, 28):
                        segs.append(struct.unpack("<IQQQ", c2[i:i + 28]))
                elif t2 == b"adlr":
                    adler = struct.unpack("<I", c2[:4])[0]
            if name is None:
                continue
            ent = ArchiveEntry(name, sum(s[2] for s in segs), sum(s[3] for s in segs),
                               segs[0][1] if segs else 0, any(s[0] & 7 == 1 for s in segs), prot)
            ent.segs, ent.adler = segs, adler  # type: ignore[attr-defined]
            entries.append(ent)
        if not entries:
            raise ValueError("XP3 tanpa daftar file")
        # contoh beberapa file kecil: isi harus cocok checksum-nya (kalau tidak, ada filter enkripsi)
        with open(path, "rb") as f:
            checked = 0
            for e in entries:
                if checked >= SAMPLE_CHECK:
                    break
                if 0 < e.size <= 1 << 20 and getattr(e, "adler", None) is not None:
                    self._read(path, e, f)
                    checked += 1
        return entries

    def _read(self, path, entry, fh):
        out = bytearray()
        for fl, o, _osz, psz in entry.segs:  # type: ignore[attr-defined]
            fh.seek(o)
            b = fh.read(psz)
            if fl & 7 == 1:
                try:
                    b = zlib.decompress(b)
                except zlib.error:
                    raise EncryptedArchive(f"{entry.name}: isi tidak bisa dibuka (kemungkinan terenkripsi)") from None
            out += b
        adler = getattr(entry, "adler", None)
        if adler is not None and (zlib.adler32(bytes(out)) & 0xFFFFFFFF) != adler:
            raise EncryptedArchive(f"{entry.name}: checksum tidak cocok, isi melewati filter enkripsi; "
                                   "arsip tidak diproses")
        return bytes(out)
