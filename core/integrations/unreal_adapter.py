"""Unreal Engine 4/5: .pak polos (v1–v11) dan .locres, parser Python sendiri (tanpa repak/CUE4Parse/subprocess).

- Indeks .pak terenkripsi (AES) atau entri terenkripsi -> ENCRYPTED_UNSUPPORTED (tidak ada opsi kunci).
- Entri berkompresi Oodle tidak bisa dibuka tanpa pustaka Oodle -> dilewati dan dilaporkan.
- .locres: baca, ekspor ke CSV/PO, impor terjemahan dari CSV/PO, tulis .locres baru.
"""
from __future__ import annotations

import csv
import os
import re
import struct
import zlib
from collections import Counter
from dataclasses import dataclass, field

from ..models import Status
from .base import IntegrationResult, ToolIntegration

LOCRES_MAGIC = bytes.fromhex("0E147475674A03FC4A15909DC3377F1B")
PAK_MAGIC = 0x5A6F12E1
_FOOTERS = [(11, 11, 0, 5, False), (10, 10, 0, 5, False), (9, 9, 1, 5, False), (8, 8, 0, 5, False),
            (8, 8, 0, 4, True), (7, 7, 0, 0, False), (6, 6, 0, 0, False), (5, 5, 0, 0, False), (4, 4, 0, 0, False),
            (3, 3, 0, 0, False), (2, 2, 0, 0, False), (1, 1, 0, 0, False)]


class PakEncrypted(Exception):
    pass


class _R:
    def __init__(self, b: bytes, p: int = 0):
        self.b, self.p = b, p

    def take(self, n: int) -> bytes:
        self.p += n
        if self.p > len(self.b):
            raise ValueError("data terpotong")
        return self.b[self.p - n:self.p]

    def u8(self):
        return self.take(1)[0]

    def u32(self):
        return struct.unpack("<I", self.take(4))[0]

    def i32(self):
        return struct.unpack("<i", self.take(4))[0]

    def u64(self):
        return struct.unpack("<Q", self.take(8))[0]

    def fstr(self) -> str:
        n = self.i32()
        if n == 0:
            return ""
        if abs(n) > 1 << 24:
            raise ValueError("FString terlalu panjang")
        if n > 0:
            return self.take(n)[:-1].decode("latin-1")
        return self.take(-n * 2)[:-2].decode("utf-16-le", "surrogatepass")


def _fstr(s: str) -> bytes:
    if not s:
        return b"\0\0\0\0"
    if all(ord(c) < 128 for c in s):
        b = s.encode("ascii") + b"\0"
        return struct.pack("<i", len(b)) + b
    b = s.encode("utf-16-le", "surrogatepass") + b"\0\0"
    return struct.pack("<i", -(len(b) // 2)) + b


# ====================================================================== locres
@dataclass
class LocRes:
    version: int                                                        # -1 = format lama tanpa magic
    namespaces: list[tuple[str, int, list[list]]] = field(default_factory=list)   # (nama, hash, [[kunci, hash, hash_sumber, teks]])

    def entries(self):
        for ns, _h, keys in self.namespaces:
            for k in keys:
                yield ns, k


def read_locres(b: bytes) -> LocRes:
    r = _R(b)
    if b[:16] == LOCRES_MAGIC:
        r.p = 16
        ver = r.u8()
        if ver > 3:
            raise ValueError(f"versi locres {ver} belum dikenal")
        off = r.u64()
        if ver >= 2:
            r.u32()
        r2 = _R(b, off)
        table = []
        for _ in range(r2.u32()):
            table.append(r2.fstr())
            if ver >= 2:
                r2.i32()
        ns = []
        for _ in range(r.u32()):
            nh = r.u32() if ver >= 2 else 0
            nn = r.fstr()
            keys = []
            for _ in range(r.u32()):
                kh = r.u32() if ver >= 2 else 0
                k = r.fstr()
                sh = r.u32()
                i = r.i32()
                keys.append([k, kh, sh, table[i] if 0 <= i < len(table) else ""])
            ns.append((nn, nh, keys))
        return LocRes(ver, ns)
    ns = []
    for _ in range(r.u32()):
        nn = r.fstr()
        keys = []
        for _ in range(r.u32()):
            k = r.fstr()
            sh = r.u32()
            keys.append([k, 0, sh, r.fstr()])
        ns.append((nn, 0, keys))
    if r.p != len(b):
        raise ValueError("bukan file .locres")
    return LocRes(-1, ns)


def write_locres(lr: LocRes) -> bytes:
    if lr.version < 0:
        out = [struct.pack("<I", len(lr.namespaces))]
        for nn, _, keys in lr.namespaces:
            out += [_fstr(nn), struct.pack("<I", len(keys))]
            for k, _, sh, t in keys:
                out += [_fstr(k), struct.pack("<I", sh), _fstr(t)]
        return b"".join(out)
    order, idx, ref = [], {}, Counter()
    for _, _, keys in lr.namespaces:
        for *_x, t in keys:
            if t not in idx:
                idx[t] = len(order)
                order.append(t)
            ref[t] += 1
    body = [struct.pack("<I", len(lr.namespaces))]
    total = 0
    for nn, nh, keys in lr.namespaces:
        if lr.version >= 2:
            body.append(struct.pack("<I", nh))
        body += [_fstr(nn), struct.pack("<I", len(keys))]
        for k, kh, sh, t in keys:
            if lr.version >= 2:
                body.append(struct.pack("<I", kh))
            body += [_fstr(k), struct.pack("<Ii", sh, idx[t])]
            total += 1
    body_b = b"".join(body)
    head = LOCRES_MAGIC + bytes([lr.version])
    head_len = len(head) + 8 + (4 if lr.version >= 2 else 0)
    table = [struct.pack("<I", len(order))]
    for t in order:
        table.append(_fstr(t))
        if lr.version >= 2:
            table.append(struct.pack("<i", ref[t]))
    return (head + struct.pack("<Q", head_len + len(body_b)) + (struct.pack("<I", total) if lr.version >= 2 else b"")
            + body_b + b"".join(table))


def export_locres_csv(lr: LocRes, path: str) -> int:
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["namespace", "key", "source", "translation"])
        n = 0
        for ns, (k, _kh, _sh, t) in lr.entries():
            w.writerow([ns, k, t, ""])
            n += 1
    return n


def import_locres_csv(lr: LocRes, path: str) -> int:
    """Isi teks dari kolom 'translation' (yang tidak kosong). -> jumlah entri diganti."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = {(r["namespace"], r["key"]): r.get("translation", "") for r in csv.DictReader(f)}
    return _import(lr, rows)


def _po_q(t: str) -> str:
    return t.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")


def _po_unq(t: str) -> str:
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), t)


def export_locres_po(lr: LocRes, path: str) -> int:
    n = 0
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write('msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n\n')
        for ns, (k, _kh, _sh, t) in lr.entries():
            f.write(f'msgctxt "{_po_q(ns)},{_po_q(k)}"\nmsgid "{_po_q(t)}"\nmsgstr ""\n\n')
            n += 1
    return n


def import_locres_po(lr: LocRes, path: str) -> int:
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    rows = {}
    for m in re.finditer(r'msgctxt "((?:[^"\\]|\\.)*)"\s*\nmsgid "(?:[^"\\]|\\.)*"\s*\nmsgstr "((?:[^"\\]|\\.)*)"',
                         text):
        ctx = _po_unq(m.group(1))
        ns, _, k = ctx.partition(",")
        rows[(ns, k)] = _po_unq(m.group(2))
    return _import(lr, rows)


def _import(lr: LocRes, rows: dict) -> int:
    n = 0
    for ns, keys in ((ns, keys) for ns, _h, keys in lr.namespaces):
        for e in keys:
            tl = rows.get((ns, e[0]))
            if tl:
                e[3] = tl
                n += 1
    return n


# ====================================================================== pak
class _Win:
    def __init__(self, path: str):
        self.f = open(path, "rb")
        self.f.seek(0, 2)
        self.n = self.f.tell()

    def read(self, off: int, k: int) -> bytes:
        if off < 0 or off + k > self.n:
            raise ValueError("di luar berkas")
        self.f.seek(off)
        return self.f.read(k)

    def close(self):
        self.f.close()


class Pak:
    """Indeks .pak. entries: {path: dict(offset, size, raw, comp, blocks, encrypted, relative)}"""

    def __init__(self, path: str):
        self.w = _Win(path)
        self.version = None
        self.entries: dict[str, dict] = {}
        try:
            self._footer()
            self._index()
        except Exception:
            self.w.close()
            raise

    def close(self):
        self.w.close()

    def _footer(self):
        j = self.w
        for v, vm, frozen, ncomp, u8 in _FOOTERS:
            size = 44 + (16 if v >= 7 else 0) + (1 if v >= 4 else 0) + frozen + ncomp * 32
            if size > j.n:
                continue
            f = j.read(j.n - size, size)
            p = 16 if v >= 7 else 0
            enc = bool(f[p]) if v >= 4 else False
            p += 1 if v >= 4 else 0
            mg, ver = struct.unpack_from("<II", f, p)
            if mg != PAK_MAGIC or ver != vm:
                continue
            off, sz = struct.unpack_from("<QQ", f, p + 8)
            p += 8 + 8 + 8 + 20 + frozen
            names = [f[p + 32 * i:p + 32 * (i + 1)].split(b"\0")[0].decode("latin-1").lower() for i in range(ncomp)]
            if vm < 8:
                names = ["zlib", "gzip", "oodle"]
            self.version, self.u8comp, self.comp_names = v, u8, names
            self.idx_off, self.idx_size = off, sz
            if enc:
                raise PakEncrypted("indeks .pak dienkripsi (AES) oleh pembuat game; tidak diproses")
            return
        raise ValueError("bukan .pak Unreal (footer tidak dikenal)")

    def _entry(self, r):
        v = self.version
        off, size, raw = r.u64(), r.u64(), r.u64()
        comp = r.u8() if self.u8comp else r.u32()
        if v == 1:
            r.u64()
        r.take(20)
        blocks, flag = [], 0
        if v >= 3:
            if comp:
                blocks = [(r.u64(), r.u64()) for _ in range(r.u32())]
            flag = r.u8()
            r.u32()
        return {"offset": off, "size": size, "raw": raw, "comp": comp, "blocks": blocks, "encrypted": bool(flag & 1),
                "deleted": bool(flag & 2), "relative": v >= 5}

    def _head_size(self, comp, nblocks):
        n = 24 + (1 if self.u8comp else 4) + 20 + (8 if self.version == 1 else 0)
        if self.version >= 3:
            n += 5 + (4 + 16 * nblocks if comp else 0)
        return n

    def _encoded(self, b, p):
        r = _R(b, p)
        bits = r.u32()
        comp = (bits >> 23) & 0x3f
        enc = bool(bits & (1 << 22))
        nblocks = (bits >> 6) & 0xffff
        if bits & 0x3f == 0x3f:
            r.u32()
        off = r.u32() if bits & (1 << 31) else r.u64()
        raw = r.u32() if bits & (1 << 30) else r.u64()
        size = (r.u32() if bits & (1 << 29) else r.u64()) if comp else raw
        blocks = []
        if comp:
            base = self._head_size(comp, nblocks)
            if nblocks == 1 and not enc:
                blocks = [(base, base + size)]
            else:
                i = base
                for _ in range(nblocks):
                    s = r.u32()
                    blocks.append((i, i + s))
                    i += (s + 15) & ~15 if enc else s
        return {"offset": off, "size": size, "raw": raw, "comp": comp, "blocks": blocks, "encrypted": enc,
                "deleted": False, "relative": True}

    def _index(self):
        if self.idx_size > 512 << 20:
            raise ValueError("indeks .pak terlalu besar")
        r = _R(self.w.read(self.idx_off, self.idx_size))
        self.mount = r.fstr()
        n = r.u32()
        if self.version < 10:
            for _ in range(n):
                p = r.fstr()
                self.entries[p] = self._entry(r)
            return
        r.u64()
        if r.u32():
            r.take(36)
        if not r.u32():
            raise ValueError("pak tanpa direktori lengkap belum didukung")
        fdi_off, fdi_size = r.u64(), r.u64()
        r.take(20)
        enc = r.take(r.u32())
        non = [self._entry(r) for _ in range(r.u32())]
        f = _R(self.w.read(fdi_off, fdi_size))
        for _ in range(f.u32()):
            d = f.fstr()
            for _ in range(f.u32()):
                nm = f.fstr()
                o = f.i32()
                if o == -0x80000000:
                    continue
                e = self._encoded(enc, o) if o >= 0 else non[-o - 1]
                self.entries[(d[1:] if d.startswith("/") else d) + nm] = e

    def compression(self, e) -> str:
        if not e["comp"]:
            return ""
        if self.version < 8:
            return {1: "zlib", 2: "gzip"}.get(e["comp"], "oodle")
        return self.comp_names[e["comp"] - 1] if 0 < e["comp"] <= len(self.comp_names) else "?"

    def read(self, path: str) -> bytes:
        e = self.entries[path]
        if e["encrypted"]:
            raise PakEncrypted(f"{path} terenkripsi")
        name = self.compression(e)
        if not name:
            return self.w.read(e["offset"] + self._head_size(0, 0), e["raw"])
        if name not in ("zlib", "gzip"):
            raise LookupError(f"kompresi {name} belum didukung")
        out = []
        for a, z in e["blocks"]:
            if e["relative"]:
                a, z = a + e["offset"], z + e["offset"]
            out.append(zlib.decompress(self.w.read(a, z - a), 47 if name == "gzip" else 15))
        return b"".join(out)[:e["raw"]]


# ====================================================================== integrasi
class UnrealIntegration(ToolIntegration):
    name = "unreal"
    defaults = {"culture": "", "only_locres": False, "export_format": "csv"}

    def can_handle(self, path):
        low = path.lower()
        if low.endswith(".locres"):
            return True
        if not low.endswith(".pak"):
            return False
        try:
            Pak(path).close()
            return True
        except PakEncrypted:
            return True
        except (ValueError, OSError, struct.error):
            return False

    def _want(self, name: str) -> bool:
        low = name.lower()
        if self.config["only_locres"] and not low.endswith(".locres"):
            return False
        cul = self.config["culture"]
        if cul and low.endswith(".locres") and f"/{cul.lower()}/" not in "/" + low:
            return False
        return True

    def list(self, path):
        if path.lower().endswith(".locres"):
            try:
                with open(path, "rb") as f:
                    lr = read_locres(f.read())
            except (ValueError, struct.error) as e:
                return IntegrationResult(Status.CORRUPT, self.name, message=str(e))
            items = [{"namespace": ns, "key": k[0], "text": k[3]} for ns, k in lr.entries()]
            return IntegrationResult(Status.OK, self.name, items)
        try:
            pak = Pak(path)
        except PakEncrypted as e:
            return IntegrationResult(Status.ENCRYPTED_UNSUPPORTED, self.name, message=str(e))
        except (ValueError, OSError, struct.error) as e:
            return IntegrationResult(Status.CORRUPT, self.name, message=str(e))
        try:
            if any(e["encrypted"] for e in pak.entries.values()):
                return IntegrationResult(Status.ENCRYPTED_UNSUPPORTED, self.name,
                                         message="sebagian isi .pak terenkripsi; tidak diproses")
            items = [{"name": p, "size": e["raw"], "compression": pak.compression(e) or "none"}
                     for p, e in pak.entries.items() if not e["deleted"] and self._want(p)]
            return IntegrationResult(Status.OK, self.name, items)
        finally:
            pak.close()

    def extract(self, path, out_dir):
        from ..archive_plain import safe_join
        os.makedirs(out_dir, exist_ok=True)
        if path.lower().endswith(".locres"):
            with open(path, "rb") as f:
                try:
                    lr = read_locres(f.read())
                except (ValueError, struct.error) as e:
                    return IntegrationResult(Status.CORRUPT, self.name, message=str(e))
            base = os.path.splitext(os.path.basename(path))[0]
            if self.config["export_format"] == "po":
                dst = os.path.join(out_dir, base + ".po")
                export_locres_po(lr, dst)
            else:
                dst = os.path.join(out_dir, base + ".csv")
                export_locres_csv(lr, dst)
            return IntegrationResult(Status.OK, self.name, files=[dst])
        lst = self.list(path)
        if not lst.ok:
            return lst
        pak = Pak(path)
        files, skipped = [], []
        try:
            for it in lst.items:
                try:
                    data = pak.read(it["name"])
                except LookupError as e:
                    skipped.append(f"{it['name']}: {e}")
                    continue
                dst = safe_join(out_dir, it["name"])
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as o:
                    o.write(data)
                files.append(it["name"])
        finally:
            pak.close()
        st = Status.OK if not skipped else Status.PARTIAL
        msg = f"{len(skipped)} file dilewati (kompresi Oodle/lainnya belum didukung)" if skipped else ""
        return IntegrationResult(st, self.name, files=files, message=msg)


def write_pak_v3(path: str, mount: str, files: dict[str, bytes]) -> None:
    """Patch .pak v3 tanpa kompresi/enkripsi (untuk uji dan untuk menempatkan .locres terjemahan)."""
    import hashlib

    def head(off, data):
        return struct.pack("<QQQI", off, len(data), len(data), 0) + hashlib.sha1(data).digest() + b"\0" + \
            struct.pack("<I", 0)
    body, idx = bytearray(), [_fstr(mount), struct.pack("<I", len(files))]
    for nm, data in sorted(files.items()):
        off = len(body)
        body += head(0, data) + data
        idx += [_fstr(nm), head(off, data)]
    idx_b = b"".join(idx)
    footer = struct.pack("<IIQQ", PAK_MAGIC, 3, len(body), len(idx_b)) + hashlib.sha1(idx_b).digest()
    with open(path, "wb") as f:
        f.write(bytes(body) + idx_b + footer)
