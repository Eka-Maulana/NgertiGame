"""Lanjutan bangun_vn.py: FVP, Circus, Silky's, QLIE, Majiro, Softpal, AGE, Escu:de, Itufuru, EntisGLS, NeXAS, HexenHaus, Artemis."""
import hashlib
import functools
import re
import struct
import zlib

from bangun_vn import K, Hasil, J, Rakit, U, u16, u32, xor, zs


# ---------------------------------------------------------------- FVP .hcb
def fvp_hcb(naskah):
    r = Rakit(4)

    def s(t):
        b = J(t) + b"\0"
        r.b(bytes([0x0E, len(b)]) + b)
    r.l("utama")
    r.b(b"\x01\0\0")
    for j, *x in naskah:
        if j in "NM":
            s(x[0]), r.b(b"\x03\7\0")
        elif j == "P":
            for t in x[0]:
                s(t)
            r.b(b"\x03\x09\0")
        elif j == "K":
            s(x[0]), r.b(b"\x03\2\0")
        elif j == "L":
            r.l(x[0])
        elif j == "J":
            r.b(b"\x06"), r.a(x[0])
    r.b(b"\x04")
    d = r.jadi()
    sis = [b"Text", b"ThreadStart", b"AudioLoad"]
    return U(4 + len(d)) + d + U(4) + bytes(6) + b"\x05Game\0" + struct.pack("<H", 3) + b"".join(bytes([2, len(n) + 1]) + n + b"\0" for n in sis)


def fvp_baca(b, nama="hcb"):
    h, p, sl = Hasil(nama), 4, u32(b)
    while p < sl:
        h.di(p)
        op = b[p]
        if op == 0x0E:
            n = b[p + 1]
            assert b[p + 1 + n] == 0
            h.t("S", b[p + 2:p + 1 + n].decode(K["enc"]))
            p += 2 + n
        elif op in (1, 3):
            h.t("O", b[p:p + 3].hex())
            p += 3
        elif op == 6:
            h.j(u32(b, p + 1))
            p += 5
        elif op == 4:
            h.t("O", "akhir")
            p += 1
        else:
            raise ValueError(f"opcode {op:x} di {p:x}")
    assert p == sl
    out = h.selesai()
    out[f"{nama}/ekor"] = b[sl:].hex()
    return out


# ---------------------------------------------------------------- Circus .mes
def circus_mes(naskah):
    code, offs = b"", []
    for j, *x in naskah:
        if j in "NM":
            offs.append(len(code))
            w = x[0]
            w = "".join("　" if c == " " else chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c for c in w)
            code += bytes([0x4B if j == "N" else 0x4C]) + bytes((c - 0x20) & 255 for c in J(w)) + b"\0" + b"\x02\x05"
        elif j == "K":
            offs.append(len(code))
            code += b"\x36" + bytes((c - 0x20) & 255 for c in J("v" + str(len(code)))) + b"\0"
    return U(len(offs)) + U(*offs) + code + b"\x01\x01"


def circus_baca(d, nama):
    n = u32(d)
    out, isi, awal = {}, 4 + 4 * n, 0
    for i in range(n):
        o = isi + u32(d, 4 + 4 * i)
        out[f"{nama}/{i}/sela"] = d[awal:o].hex() if i else ""
        t, awal = zs(d, o + 1)
        s = bytes((c + 0x20) & 255 for c in t).decode(K["enc"])
        out[f"{nama}/{i}/{d[o]:x}"] = "".join(" " if c == "　" else chr(ord(c) - 0xFEE0) if "！" <= c <= "～" else c for c in s)
    out[f"{nama}/ekor"] = d[awal:].hex()
    return out


def circus_pck(files):
    pas = tab = data = b""
    p = 4 + len(files) * 0x48
    for n, d in files:
        a = U(p + len(data), len(d))
        pas += a
        tab += J(n).ljust(0x38, b"\0") + a
        data += d
    return U(len(files)) + pas + tab + data


def circus_pck_baca(b):
    n, out = u32(b), {}
    for i in range(n):
        q = 4 + 8 * n + 0x40 * i
        assert b[q + 0x38:q + 0x40] == b[4 + 8 * i:12 + 8 * i], "dua tabel .pck berbeda"
        o, k = struct.unpack_from("<II", b, q + 0x38)
        out[zs(b, q)[0].decode()] = b[o:o + k]
    return out


# ---------------------------------------------------------------- Silky's (AI6WIN Plus)
def silky_mes(naskah):
    BE = lambda v: struct.pack(">I", v)
    r, fungsi = Rakit(), []
    for j, *x in naskah:
        if j == "N":
            r.b(b"\x33" + J(x[0]) + b"\0", b"\x32" + BE(11), b"\x32" + BE(29), b"\x18")
        elif j == "M":
            for i, t in enumerate(x[0].split("\n")):
                r.b(b"\x1c\0" if i else b"", b"\x0b" + J(t) + b"\0")
            r.b(b"\x19", BE(7))
        elif j == "K":
            r.b(b"\x33" + J(x[0]) + b"\0", b"\x32" + BE(1), b"\x32" + BE(5), b"\x18")
        elif j == "P":
            for t in x[0]:
                r.b(b"\x0b" + J(t) + b"\0", b"\x1b")
                r.a(x[1], lambda tuj, pos: BE(tuj))
        elif j == "L":
            r.l(x[0])
            fungsi.append(x[0])
        elif j == "J":
            r.b(b"\x14")
            r.a(x[0], lambda tuj, pos: BE(tuj))
    r.b(b"\x13")
    d = r.jadi()
    return U(len(fungsi), 0) + U(*[r.lab[f] for f in fungsi]) + d


def silky_baca(d, nama):
    n = u32(d)
    k = 8 + 4 * n
    h, p = Hasil(nama), k
    while p < len(d):
        op = d[p]
        if op in (0x0B, 0x0A, 0x1C):
            h.di(p)
            t = ""
            while p < len(d) and d[p] in (0x0B, 0x1C):
                if d[p] == 0x1C:
                    assert d[p + 1] == 0
                    t += "\n"
                    p += 2
                else:
                    x, p = zs(d, p + 1)
                    t += x.decode(K["enc"])
            h.t("M", t)
            continue
        h.di(p)
        if op == 0x33:
            x, p = zs(d, p + 1)
            h.t("S", x.decode(K["enc"]))
        elif op in (0x32, 0x19):
            h.t("I", d[p:p + 5].hex())
            p += 5
        elif op in (0x14, 0x1B):
            h.j(k + struct.unpack_from(">I", d, p + 1)[0])
            p += 5
        elif op in (0x13, 0x18, 0xFF):
            h.t("O", str(op))
            p += 1
        else:
            raise ValueError(f"opcode {op:x}")
    for i in range(n):
        h.j(k + u32(d, 8 + 4 * i))
    return h.selesai()


def silky_arc(files, kunci=0x55, nl=0x20):
    idx, data, p = b"", b"", 4 + len(files) * (nl + 8)
    for n, d in files:
        idx += bytes(c ^ kunci for c in n.encode().ljust(nl, b"\0")) + U(len(d), p + len(data))
        data += d
    return U(len(files)) + idx + data


def silky_arc_baca(b, kunci=0x55, nl=0x20):
    out = {}
    for i in range(u32(b)):
        q = 4 + i * (nl + 8)
        k, o = struct.unpack_from("<II", b, q + nl)
        out[bytes(c ^ kunci for c in b[q:q + nl]).rstrip(b"\0").decode()] = b[o:o + k]
    return out


# ---------------------------------------------------------------- QLIE (pack 2.0, isi polos)
def qlie_naskah(naskah):
    o = ["@@@Library\\Avg\\header.s"]
    for j, *x in naskah:
        if j == "N":
            nama = x[0]
            o.append(f"【{nama}】")
        elif j == "M":
            o += [x[0].replace("\n", "[n]"), ""]
        elif j == "P":
            o.append("^select," + ",".join(x[0]))
        elif j == "K":
            o.append(f"^sound,play,{x[0]}")
        elif j == "L":
            o.append("@@" + x[0])
        elif j == "J":
            o.append("\\jmp,@@" + x[0])
    return "\r\n".join(o) + "\r\n"


def _q16(b):
    n = len(b) // 8 * 8
    h = k = 0
    M = 0xFFFF
    for i in range(0, n, 8):
        q = struct.unpack_from("<Q", b, i)[0]
        h = sum((((h >> s & M) + (0x0307030703070307 >> s & M)) & M) << s for s in (0, 16, 32, 48))
        y = q ^ h
        k = sum((((k >> s & M) + (y >> s & M)) & M) << s for s in (0, 16, 32, 48))
    return (k ^ k >> 32) & 0xFFFFFFFF


def qlie_pack(files):
    data, idx = b"", b""
    for n, d in files:
        q = bytearray(J(n))
        key = len(q) + (0xC4 ^ 0x3E)
        for k in range(len(q)):
            q[k] ^= (((k + 1) ^ key) + k + 1) & 255
        idx += struct.pack("<H", len(q)) + bytes(q) + struct.pack("<QIIIII", len(data), len(d), len(d), 0, 0, _q16(d))
        data += d
    return data + idx + b"FilePackVer2.0\0\0" + struct.pack("<IQ", len(files), len(data))


def qlie_baca(b, enc=None):
    n, io = struct.unpack_from("<IQ", b, len(b) - 12)
    out, p = {}, io
    for _ in range(n):
        ln = u16(b, p)
        q = bytearray(b[p + 2:p + 2 + ln])
        for k in range(ln):
            q[k] ^= (((k + 1) ^ (ln + (0xC4 ^ 0x3E))) + k + 1) & 255
        o, uk, asli, kom, met, hs = struct.unpack_from("<QIIIII", b, p + 2 + ln)
        d = b[o:o + uk]
        assert uk == asli and not kom and not met and _q16(d) == hs, "entri QLIE"
        nm = q.decode(K["enc"])
        if nm.endswith(".s"):
            for i, x in enumerate(d.decode(enc or K["enc"]).split("\r\n")):
                out[f"{nm}/{i}"] = x.replace("[n]", "\n")
        else:
            out[nm] = d.hex()
        p += 2 + ln + 28
    assert b[p:p + 14] == b"FilePackVer2.0"
    return out


# ---------------------------------------------------------------- Majiro .mjo
_KM = b"".join(U(functools.reduce(lambda c, _: c >> 1 ^ (0xEDB88320 if c & 1 else 0), range(8), n)) for n in range(256))


def mj_obj(naskah, x_=True):
    I = lambda op, t=None, raw=b"": struct.pack("<H", op) + (struct.pack("<H", len(J(t)) + 1) + J(t) + b"\0" if t is not None else b"") + raw
    r = Rakit()
    rel = lambda tuj, pos: struct.pack("<i", tuj - pos - 4)
    r.l("utama")
    r.b(I(0x829, raw=struct.pack("<H", 2) + b"\1\2"))
    baris, nama = 0, None
    for j, *x in naskah:
        if j == "N":
            nama = x[0]
        elif j == "M":
            baris += 1
            r.b(I(0x83A, raw=struct.pack("<H", baris)))
            t = (nama + x[0]) if nama else x[0]
            for i, b in enumerate(t.split("\n")):
                r.b(I(0x842, "n") if i else b"", I(0x840, b), I(0x841))
            r.b(I(0x842, "p"))
            nama = None
        elif j == "P":
            for t in x[0]:
                r.b(I(0x801, t))
            r.b(I(0x834, raw=struct.pack("<IH", 0x0A7A489C, len(x[0]))))
            r.b(I(0x850, raw=struct.pack("<H", 1)))
            r.a(x[1], rel)
        elif j == "K":
            r.b(I(0x801, x[0]), I(0x834, raw=struct.pack("<IH", 0x1234567, 1)))
        elif j == "L":
            r.l(x[0])
        elif j == "J":
            r.b(I(0x82C))
            r.a(x[0], rel)
    r.b(I(0x82B))
    d = r.jadi()
    f = [(0x1D128F30, 0)] + [(zlib.crc32(k.encode()), v) for k, v in r.lab.items() if k != "utama"][:1]
    return (b"MajiroObjX1.000\0" if x_ else b"MajiroObjV1.000\0") + U(0, baris, len(f)) + b"".join(U(*q) for q in f) + U(len(d)) + (xor(d, _KM) if x_ else d)


def mj_baca(b, nama):
    main, baris, nf = struct.unpack_from("<3I", b, 16)
    p = 28 + 8 * nf
    d = b[p + 4:]
    assert len(d) == u32(b, p)
    if b[9:10] == b"X":
        d = xor(d, _KM)
    h, q, kunci = Hasil(nama), 0, []
    while q < len(d):
        op = u16(d, q)
        if op == 0x840:
            h.di(q)
            t = ""
            while u16(d, q) in (0x840, 0x841) or u16(d, q) == 0x842 and d[q + 4:q + 6] == b"n\0":
                k = u16(d, q)
                if k == 0x841:
                    q += 2
                    continue
                n = u16(d, q + 2)
                t += "\n" if k == 0x842 else d[q + 4:q + 3 + n].decode(K["enc"])
                q += 4 + n
            h.t("M", t)
            continue
        h.di(q)
        if op in (0x801, 0x842, 0x829):
            n = u16(d, q + 2)
            h.t(f"S{op:x}", d[q + 4:q + 3 + n].decode(K["enc"]))
            q += 4 + n
        elif op == 0x83A:
            h.t("B", d[q + 2:q + 4].hex())
            q += 4
        elif op == 0x834:
            h.t("F", d[q + 2:q + 8].hex())
            q += 8
        elif op == 0x850:
            n = u16(d, q + 2)
            q += 4
            for _ in range(n):
                h.j(q + 4 + struct.unpack_from("<i", d, q)[0])
                q += 4
        elif op == 0x82C:
            h.j(q + 6 + struct.unpack_from("<i", d, q + 2)[0])
            q += 6
        elif op == 0x82B:
            h.t("O", "akhir")
            q += 2
        else:
            raise ValueError(f"opcode {op:x}")
    for i in range(nf):
        h.j(u32(b, 32 + 8 * i))
        h.t("H", b[28 + 8 * i:32 + 8 * i].hex())
    h.j(main)
    return h.selesai()


def mj_arc(files, versi=3):
    """v1: hash u32 + offset, ukuran dari selisih (ada entri penutup); v2: hash u32, offset, ukuran; v3: hash u64."""
    n, nb = len(files), b"".join(J(f) + b"\0" for f, _ in files)
    lb = {1: 8 * n + 8, 2: 12 * n, 3: 16 * n}[versi]
    od = 0x1C + lb + len(nb)
    tb = data = b""
    for f, d in files:
        tb += {1: U(zlib.crc32(J(f)), od + len(data)), 2: U(zlib.crc32(J(f)), od + len(data), len(d)), 3: struct.pack("<QII", zlib.crc32(J(f)), od + len(data), len(d))}[versi]
        data += d
    tb += U(0, od + len(data)) if versi == 1 else b""
    return b"MajiroArcV%d.000\0" % versi + U(n, 0x1C + lb, od) + tb + nb + data


def mj_arc_baca(b):
    n, on, od = struct.unpack_from("<3I", b, 16)
    versi = b[10] - 48
    out, p = {}, on
    for i in range(n):
        nm, p = zs(b, p)
        if versi == 3:
            h, o, uk = struct.unpack_from("<QII", b, 0x1C + 16 * i)
        elif versi == 2:
            h, o, uk = struct.unpack_from("<3I", b, 0x1C + 12 * i)
        else:
            h, o, _h, uk = struct.unpack_from("<4I", b, 0x1C + 8 * i)
            uk -= o
        assert h == zlib.crc32(nm)
        out[nm.decode(K["enc"])] = b[o:o + uk]
    assert p == od
    return out


# ---------------------------------------------------------------- Softpal
def _sp_kripto(b, enk):
    b, g = bytearray(b), 4
    for p in range(16, len(b) - 3, 4):
        x = 0x084DF873 ^ 0xFF987DEE
        if enk:
            b[p:p + 4] = U(u32(b, p) ^ x)
            b[p] = (b[p] >> g | b[p] << 8 - g) & 255
        else:
            b[p] = (b[p] << g | b[p] >> 8 - g) & 255
            b[p:p + 4] = U(u32(b, p) ^ x)
        g = (g + 1) % 8
    return bytes(b)


def sp_skrip(naskah, enk=True):
    I = lambda op, *a: U(0x10000 | op, *a)
    tx, adr = bytearray(), []

    def s(t):
        adr.append(16 + len(tx))
        tx.extend(U(len(adr) - 1) + J(t.replace("\n", "<br>")) + b"\0")
        return adr[-1]
    src, lab, nama = bytearray(b"Sv20" + bytes(8)), [], None
    kosong = s("")
    for j, *x in naskah:
        if j == "N":
            nama = s(x[0])
        elif j == "M":
            src += I(0x1F, 0) + I(0x1F, s(x[0])) + I(0x1F, nama or kosong) + I(0x1F, 1) + I(0x17, 0x20002, 0)
            nama = None
        elif j == "P":
            for t in x[0]:
                src += I(0x1F, s(t)) + I(0x17, 0x60002, 0)
        elif j == "K":
            src += I(0x1F, s(x[0])) + I(0x17, 0x30001, 0)
        elif j == "L":
            lab.append(len(src))
        elif j == "J":
            src += I(0x09, 1)
    src += I(0x18)
    b = b"$TEXT_LIST__" + U(len(adr)) + bytes(tx)
    if enk:
        b = _sp_kripto(b, True)
    return {"SCRIPT.SRC": bytes(src), "TEXT.DAT": b, "POINT.DAT": b"_POINT_LIST_****" + b"".join(U(p - 12) for p in reversed(lab))}


def sp_baca(f, enk=True):
    tx = _sp_kripto(f["TEXT.DAT"], False) if enk else f["TEXT.DAT"]
    src, out, p, k, adr = f["SCRIPT.SRC"], {}, 12, 0, {}
    q = 16
    while q < len(tx):
        adr[q], n = tx[q + 4:tx.index(b"\0", q + 4)], tx.index(b"\0", q + 4) + 1
        q = n
    assert len(adr) == u32(tx, 12), "jumlah TEXT.DAT"
    while p < len(src):
        op = u32(src, p) & 0xFFFF
        n = {0x1F: 1, 0x17: 2, 0x09: 1, 0x18: 0}[op]
        v = [u32(src, p + 4 + 4 * i) for i in range(n)]
        out[f"src/{k}"] = f"{op} {v if op != 0x1F or v[0] < 16 else 'teks'}"
        if op == 0x1F and v[0] >= 16:
            out[f"src/{k}/s"] = adr[v[0]].decode(K["enc"]).replace("<br>", "\n")
        p += 4 + 4 * n
        k += 1
    out["point"] = f["POINT.DAT"].hex()
    return out


# ---------------------------------------------------------------- AGE (Eushully)
def age_bin(naskah):
    ins, lab, st = [], {}, {}
    for j, *x in naskah:
        if j == "N":
            ins.append((0x6E, [(0, 2), (2, x[0])]))
        elif j == "M":
            for i, t in enumerate(x[0].split("\n")):
                if i:
                    ins.append((0x6F, [(0, 0)]))
                ins.append((0x6E, [(0, 0), (2, t)]))
            ins.append((0x71, [(0, 0)]))
        elif j == "P":
            for t in x[0]:
                ins.append((0x12C, [(0, 1), (2, t), (0, 2), (0, 3), (0, 4)]))
        elif j == "K":
            ins.append((0x10, [(2, x[0]), (0, 0), (0, 1), (0, 0)]))
        elif j == "L":
            lab[x[0]] = len(ins)
        elif j == "J":
            ins.append((0x8C, [(0, ("L", x[0]))]))
    ins.append((1, []))
    pos = [0]
    for _, o in ins:
        pos.append(pos[-1] + 1 + 2 * len(o))
    pool, kode = b"", b""
    for op, o in ins:
        kode += U(op)
        for t, v in o:
            if t == 2:
                if v not in st:
                    b = J(v) + b"\0"
                    b += bytes(-len(b) % 4)
                    st[v] = pos[-1] + len(pool) // 4
                    pool += bytes(c ^ 255 for c in b)
                v = st[v]
            elif isinstance(v, tuple):
                v = pos[lab[v[1]]]
            kode += U(t, v)
    ujung = pos[-1] + len(pool) // 4
    tab = [pos[i] for i in list(lab.values())[:2]]
    kep = b"SYS4\x35\0\0\0" + bytes(0x18) + U(0x1C) + U(len(tab), ujung) + struct.pack("<IiIi", 0, -1, 0, -1)
    return kep + kode + pool + U(*tab)


_AGE_N = {0x6E: 2, 0x6F: 1, 0x71: 1, 0x12C: 5, 0x10: 4, 0x8C: 1, 1: 0}


def age_baca(d, nama):
    h, p = Hasil(nama), 0x3C
    S = lambda a: bytes(c ^ 255 for c in d[0x3C + 4 * a:d.index(b"\xff", 0x3C + 4 * a)]).decode(K["enc"])
    while True:
        op = u32(d, p)
        if op == 0x6E and u32(d, p + 8) == 0:
            h.di(p)
            t = ""
            while u32(d, p) in (0x6E, 0x6F):
                if u32(d, p) == 0x6F:
                    t += "\n"
                    p += 12
                else:
                    t += S(u32(d, p + 16))
                    p += 20
            h.t("M", t)
            continue
        h.di(p)
        o = [struct.unpack_from("<II", d, p + 4 + 8 * k) for k in range(_AGE_N[op])]
        if op == 0x8C:
            h.j(0x3C + 4 * o[0][1])
        else:
            h.t("O", f"{op:x} {[x for x in o if x[0] != 2]}")
            for x in o:
                if x[0] == 2:
                    h.t("S", S(x[1]))
        p += 4 + 8 * len(o)
        if op == 1:
            break
    n, a = struct.unpack_from("<II", d, 0x24)
    for i in range(n):
        h.j(0x3C + 4 * u32(d, 0x3C + 4 * a + 4 * i))
    assert 0x3C + 4 * a + 4 * n == len(d)
    return h.selesai()


# ---------------------------------------------------------------- Escu:de ESCR1
def esc_skrip(naskah):
    st, kode = [], b""
    for j, *x in naskah:
        for t in (x[0] if j == "P" else x[:1] if j in "NMK" else []):
            kode += U(5, len(st))
            st.append(J(t.replace("\n", "<r>")))
    idx = blob = b""
    for s in st:
        idx += U(len(blob))
        blob += s + b"\0"
    return b"ESCR1_00" + U(len(st)) + idx + U(len(kode)) + kode + U(len(blob)) + blob


def esc_buka(d):
    """acp LZW (token 9 bit naik) -> isi; dipakai membaca hasil."""
    if d[:4] != b"acp\0":
        return d
    n, bit = struct.unpack(">I", d[4:8])[0], [64]

    def ambil(k):
        v = 0
        for _ in range(k):
            v = v << 1 | d[bit[0] >> 3] >> 7 - (bit[0] & 7) & 1
            bit[0] += 1
        return v
    out, kamus, lebar = bytearray(), [], 9
    while True:
        t = ambil(lebar)
        if t == 0x100:
            break
        if t == 0x101:
            lebar += 1
        elif t == 0x102:
            lebar, kamus = 9, []
        else:
            kamus.append(len(out))
            if t < 0x100:
                out.append(t)
            else:
                a = kamus[t - 0x103]
                for k in range(kamus[t - 0x103 + 1] - a + 1):
                    out.append(out[a + k])
    assert len(out) == n
    return bytes(out)


class _K:
    def __init__(self, k):
        self.k = k

    def __call__(self):
        k = self.k ^ 0x65AC9365
        k ^= (((k >> 1 ^ k) >> 3) ^ (((k << 1 & 0xFFFFFFFF) ^ k) << 3)) & 0xFFFFFFFF
        self.k = k & 0xFFFFFFFF
        return self.k


def esc_arc(files, kunci=0x2468ACE0):
    k, nb = _K(kunci), b"".join(n.encode() + b"\0" for n, _ in files)
    out = b"ESC-ARC2" + U(kunci, len(files) ^ k(), len(nb) ^ k())
    no, p, data = 0, 0x14 + 12 * len(files) + len(nb), b""
    for n, d in files:
        out += U(no ^ k(), (p + len(data)) ^ k(), len(d) ^ k())
        no += len(n) + 1
        data += d
    return out + nb + data


def esc_baca(b, lewati="//"):
    k, out = _K(u32(b, 8)), {}
    n = u32(b, 12) ^ k()
    k()
    for i in range(n):
        no, o, uk = (u32(b, 0x14 + 12 * i + 4 * q) ^ k() for q in range(3))
        nama = zs(b, 0x14 + 12 * n + no)[0].decode()
        d = b[o:o + uk]
        if not nama.endswith(".bin") or nama.startswith(lewati):
            out[nama] = d.hex()
            continue
        d = esc_buka(d)
        ns = u32(d, 8)
        p = 12 + 4 * ns
        vm = u32(d, p)
        out[f"{nama}/vm"] = d[p + 4:p + 4 + vm].hex()
        p += 8 + vm
        for q in range(ns):
            s = zs(d, p + u32(d, 12 + 4 * q))[0]
            t, r = "", 0
            KANA = "。「」、…をぁぃぅぇぉゃゅょっーあいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわん゛゜"
            while r < len(s):
                if 0x81 <= s[r] <= 0x9F or s[r] >= 0xE0 or s[r] > 0x80 and K["enc"] != "cp932":
                    t += s[r:r + 2].decode(K["enc"])
                    r += 2
                else:
                    t += KANA[s[r] - 0xA1] if s[r] >= 0xA1 else chr(s[r])
                    r += 1
            out[f"{nama}/{q}"] = t.replace("<r>", "\n")
    return out


# ---------------------------------------------------------------- Itufuru
def itu_skrip(naskah):
    S = lambda op, t: struct.pack("<HH", op, len(J(t)) + 1) + J(t) + b"\0"
    d, nama = b"\x10\0", None
    for j, *x in naskah:
        if j == "N":
            nama = x[0]
        elif j == "M":
            for i, t in enumerate(x[0].split("\n")):
                d += S(2, (nama or "") * (i == 0) + t + "\n")
            d += b"\x03\0"
            nama = None
        elif j == "P":
            d += b"".join(S(0x1E, t) for t in x[0]) + b"\x1f\0"
        elif j == "K":
            d += S(0x13, x[0])
    return d + b"\x7f\0"


def itu_scd(files):
    idx = data = b""
    for n, d in files:
        idx += n.encode().ljust(12, b"\0") + U(len(data))
        data += d
    x = lambda b: bytes(c ^ 0xA5 for c in b)
    return b"SCR\0" + U(len(files), 0x10 + len(idx) + 8, 0) + x(idx) + b"\xa5" * 8 + x(data)


def itu_baca(b):
    n, awal, _ = struct.unpack_from("<3I", b, 4)
    x = lambda q: bytes(c ^ 0xA5 for c in q)
    idx, out = x(b[16:16 + 16 * n]), {}
    of = [u32(idx, 16 * i + 12) for i in range(n)] + [len(b) - awal]
    for i in range(n):
        nama, d = zs(idx[16 * i:16 * i + 12] + b"\0", 0)[0].decode(), x(b[awal + of[i]:awal + of[i + 1]])
        p, k = 0, 0
        while p < len(d):
            op = u16(d, p)
            if op in (2, 0x1E, 0x13):
                ln = u16(d, p + 2)
                assert d[p + 3 + ln] == 0
                out[f"{nama}/{k}/{op:x}"] = d[p + 4:p + 3 + ln].decode(K["enc"])
                p += 4 + ln
            else:
                out[f"{nama}/{k}"] = str(op)
                p += 2
            k += 1
    return out


# ---------------------------------------------------------------- EntisGLS .csx
def csx(naskah):
    rek = lambda i, b: i.ljust(8).encode() + struct.pack("<Q", len(b)) + b
    st = [t for j, *x in naskah for t in (x[0] if j == "P" else x[:1] if j in "NMK" else [])]
    cs = U(len(st)) + b"".join(U(len(s.encode("utf-16-le")) // 2) + s.encode("utf-16-le") + U(1, 0x20 * k) for k, s in enumerate(st))
    return (b"Entis\x1a\0\0" + U(0x04000100, 0) + b"Cotopha Image file".ljust(48, b"\0") + rek("header", bytes(16)) + rek("image", bytes(range(200))) + rek("function", b"\3" * 40)
            + rek("conststr", cs) + rek("linkinf", b"\7" * 20))


def csx_baca(b):
    out, p = {"kepala": b[:0x40].hex()}, 0x40
    while p < len(b):
        i, n = b[p:p + 8].decode().strip(), struct.unpack_from("<Q", b, p + 8)[0]
        d = b[p + 16:p + 16 + n]
        assert len(d) == n
        if i == "conststr":
            q = 4
            for k in range(u32(d)):
                ln = u32(d, q)
                out[f"cs/{k}"] = d[q + 4:q + 4 + 2 * ln].decode("utf-16-le")
                q += 4 + 2 * ln
                out[f"cs/{k}/ref"] = d[q:q + 4 + 4 * u32(d, q)].hex()
                q += 4 + 4 * u32(d, q)
            assert q == len(d)
        else:
            out[i] = d.hex()
        p += 16 + n
    return out


# ---------------------------------------------------------------- NeXAS
def nx_bin(naskah, enc=None):
    enc = enc or K["enc"]
    st, kode = [], []

    def s(t):
        st.append(t)
        return len(st) - 1
    nama = None
    for j, *x in naskah:
        if j == "N":
            nama = s(x[0])
        elif j == "M":
            if nama is not None:
                kode += [(0, nama), (5, 1)]
            kode += [(0, s(x[0])), (9, 0)]
            nama = None
        elif j == "P":
            kode += [(0, s(t)) for t in x[0]] + [(9, 1)]
        elif j == "K":
            kode += [(0, s(x[0])), (9, 2)]
    return U(1, 7, 8) + U(len(kode)) + b"".join(U(*k) for k in kode) + U(len(st)) + b"".join(U(len(t.encode(enc)) + 1) + t.encode(enc) + b"\0" for t in st) + b"\1\2\3\4"


def nx_pac(files, jenis=3, nl=0x40):
    """jenis 0 polos, 3 zlib, 4 zlib kecuali yang disimpan polos."""
    out, idx = b"PAC\0" + U(len(files), jenis) + bytes(len(files) * (nl + 12)), b""
    for i, (n, d) in enumerate(files):
        z = d if jenis == 0 or jenis == 4 and i % 2 else zlib.compress(d)
        idx += J(n).ljust(nl, b"\0") + U(len(out), len(d), len(z))
        out += z
    return out[:12] + idx + out[12 + len(idx):]


def nx_baca(b, enc=None, nl=0x40):
    enc = enc or K["enc"]
    out = {}
    for i in range(u32(b, 4)):
        q = 12 + (nl + 12) * i
        nama = zs(b, q)[0].decode(K["enc"])
        o, asli, uk = struct.unpack_from("<3I", b, q + nl)
        d = b[o:o + uk] if u32(b, 8) == 0 or uk == asli else zlib.decompress(b[o:o + uk])
        assert len(d) == asli
        if not nama.endswith(".bin"):
            out[nama] = d.hex()
            continue
        p = 12
        n = u32(d, p)
        out[f"{nama}/kode"] = d[p:p + 4 + 8 * n].hex()
        p += 4 + 8 * n
        n = u32(d, p)
        p += 4
        for k in range(n):
            ln = u32(d, p)
            assert d[p + 3 + ln] == 0
            out[f"{nama}/{k}"] = d[p + 4:p + 3 + ln].decode(enc)
            p += 4 + ln
        out[f"{nama}/ekor"] = d[p:].hex()
    return out


# ---------------------------------------------------------------- HexenHaus NORI (panjang teks tetap)
def hx_nori(naskah):
    lebar = lambda t: "".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else "\u3000" if c == " " else c for c in t)      # teks format ini satuan 2 byte
    naskah = [(j, *[[lebar(y) for y in q] if isinstance(q, list) else lebar(q) if j in "NM" else q for q in x]) for j, *x in naskah]
    isi, nama = bytes(12) + b"_beginrp" + bytes(8), ""
    for j, *x in naskah:
        if j == "N":
            nama = x[0]
        elif j in "MP":
            for t in (x[0] if j == "P" else [x[0].replace("\n", "")]):
                b = J(nama + t)
                isi += b + (b"" if t[-1] in "」。" else b"\1\2") + b"SS"
            nama = ""
    isi += b"\5\0" * 4
    return b"NORI" + bytes(c ^ 0x53 for c in isi)


def _hx_ruas(d):
    out, a, p = [], 0, 0
    while p + 1 < len(d):
        if d[p:p + 2] == b"SS":
            out.append(d[a:p])
            a = p + 2
        p += 2
    return out + [d[a:]]


def hx_baca(b):
    assert b[:4] == b"NORI"
    d = bytes(c ^ 0x53 for c in b[4:])
    out, i = {}, d.index(b"_beginrp") + 16
    out["kepala"] = d[:i].hex()
    for k, x in enumerate(_hx_ruas(d[i:])):
        if x[-2:] == b"\1\2":
            x = x[:-2]
        try:
            out[f"t{k}"] = x.decode(K["enc"]).rstrip(" ")
        except UnicodeDecodeError:
            out[f"t{k}"] = "rusak " + x.hex()
    out["ukuran"] = str(len(b))
    return out


# ---------------------------------------------------------------- Artemis .ast dalam .pfs
def lua(t):
    return '"' + t.replace("\\", "\\\\").replace('"', '\\"') + '"'


def art_ast(naskah, bhs="ja"):
    o, n, nama = [], 0, None
    for j, *x in naskah:
        k = f"block_{n:05d}"
        if j == "N":
            nama = x[0]
            continue
        n += 1
        ekor = f'\t\tlinknext = "block_{n:05d}",\n\t\tline = {n * 3},\n\t}},\n'
        if j == "M":
            isi = ", ".join(('{"rt2"}, ' if i else "") + lua(t) for i, t in enumerate(x[0].split("\n")))
            o.append(f'\t{k} = {{\n\t\t{{"fg", id=1, file="fg_{n}"}},\n\t\ttext = {{\n\t\t\tvo = {{{{"vo", file="v{n}"}}}},\n\t\t\t{bhs} = {{\n\t\t\t\t{{' + (f"name = {{{lua(nama)}}}, " if nama else "") + isi + "},\n\t\t\t},\n\t\t},\n" + ekor)
            nama = None
        elif j == "P":
            o.append(f'\t{k} = {{\n\t\t{{"select", {bhs}={{' + ", ".join(map(lua, x[0])) + '}, label={"a", "b"}},\n' + ekor)
        elif j == "K":
            o.append(f'\t{k} = {{\n\t\t{{"bg", file={lua(x[0])}}},\n' + ekor)
    return "astver = 2.0\nastname = \"ast\"\nast = {\n" + "".join(o) + "}\n"


def pf8(files):
    nm = [(n.replace("/", "\\").encode(), d) for n, d in files]
    isz = 4 + sum(16 + len(n) for n, _ in nm)
    idx, p = U(len(nm)), 7 + isz
    for n, d in nm:
        idx += U(len(n)) + n + U(0, p, len(d))
        p += len(d)
    k = hashlib.sha1(idx).digest()
    return b"pf8" + U(isz) + idx + b"".join(xor(d, k) for _, d in nm)


def pf8_baca(b):
    isz = u32(b, 3)
    idx, out, p = b[7:7 + isz], {}, 4
    k = hashlib.sha1(idx).digest()
    for _ in range(u32(idx)):
        n = u32(idx, p)
        nm = idx[p + 4:p + 4 + n].decode().replace("\\", "/")
        o, uk = struct.unpack_from("<II", idx, p + 8 + n)
        out[nm] = xor(b[o:o + uk], k)
        p += 16 + n
    return out


def ast_baca(t):
    """Blok demi blok: nama (string terakhir di name), pesan (potongan digabung, rt2 = baris baru), lalu sisanya apa adanya."""
    out, STR = {}, r'"(?:[^"\\]|\\.)*"'
    lepas = lambda x: re.sub(r"\\(.)", r"\1", x[1:-1])
    for i, b in enumerate(re.split(r"(?=\n\tblock_\d+ = )", t)):
        m = re.search(r"\n\t\t\t\w\w = \{\n\t\t\t\t\{(.*)\},\n\t\t\t\},", b)
        if m:
            isi = m.group(1)
            n = re.match(r"name = \{((?:%s(?:, )?)+)\}, " % STR, isi)
            if n:
                out[f"{i}/nama"] = lepas(re.findall(STR, n.group(1))[-1])
                isi = isi[n.end():]
            assert re.fullmatch(r'(?:(?:%s|\{"rt2"\})(?:, |$))+' % STR, isi), "susunan pesan .ast: " + isi[:80]
            out[f"{i}/pesan"] = "".join("\n" if x.startswith("{") else lepas(x) for x in re.findall(r'\{"rt2"\}|' + STR, isi))
            b = b[:m.start()] + b[m.end():]
        for k, x in enumerate(re.findall(STR + r'|[^"]+', b)):
            out[f"{i}/{k}"] = lepas(x) if x[0] == '"' else x
    return out
