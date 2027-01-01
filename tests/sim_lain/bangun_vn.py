"""Pembangun dan pembaca kecil untuk engine VN biner, ditulis terpisah dari pembaca NgertiGame. Sebuah naskah = daftar butir:
("N", nama) ("M", teks) ("P", [pilihan]) ("K", string teknis) ("L", label) ("J", label). Pembaca mengembalikan {letak: isi}; tujuan lompatan
ditulis sebagai nomor butir, jadi lompatan yang salah hitung sesudah teks berubah panjang langsung terlihat."""
import struct
import zlib

K = {"enc": "cp932"}                 # enkoding teks game yang sedang dibuat
J = lambda t: t.encode(K["enc"])
U = lambda *v: struct.pack("<%dI" % len(v), *v)


def u32(b, p=0):
    return struct.unpack_from("<I", b, p)[0]


def u16(b, p=0):
    return struct.unpack_from("<H", b, p)[0]


def zs(b, p):
    e = b.index(b"\0", p)
    return b[p:e], e + 1


def xor(b, k):
    return bytes(x ^ k[i % len(k)] for i, x in enumerate(b))


class Rakit:
    """Rakit kode dengan label: r.b(bytes), r.alamat(label, fungsi_isi), r.l(label)."""

    def __init__(self, awal=0):
        self.o, self.lab, self.fix, self.awal = bytearray(), {}, [], awal

    def b(self, *x):
        for y in x:
            self.o += y
        return self

    def l(self, nama):
        self.lab[nama] = self.awal + len(self.o)

    def a(self, nama, isi=lambda tuj, pos: U(tuj)):
        self.fix.append((len(self.o), nama, isi))
        self.o += b"\0\0\0\0"

    def jadi(self):
        for p, n, isi in self.fix:
            self.o[p:p + 4] = isi(self.lab[n], self.awal + p)
        return bytes(self.o)


class Hasil:
    """Pengumpul bacaan: butir berurut, posisi tiap butir, dan lompatan yang diselesaikan di akhir."""

    def __init__(self, nama):
        self.nama, self.butir, self.pos, self.lompat = nama, [], {}, []

    def di(self, pos):
        self.pos.setdefault(pos, len(self.butir))

    def t(self, jenis, isi):
        self.butir.append((jenis, isi))

    def j(self, pos):
        self.lompat.append((len(self.butir), pos))
        self.butir.append(("J", None))

    def selesai(self):
        for i, p in self.lompat:
            self.butir[i] = ("J", f"butir {self.pos[p]}" if p in self.pos else f"lompatan rusak ke {p}")
        return {f"{self.nama}/{i:04d}{j}": x for i, (j, x) in enumerate(self.butir)}


# ---------------------------------------------------------------- Siglus
SIG_T = None


def _sig_t():
    global SIG_T
    if SIG_T is None:                                  # tabel tetap format (data, bukan kode)
        import os
        import re
        s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "penerjemah_bagian", "vn_siglus.py"), encoding="utf-8").read()
        SIG_T = bytes.fromhex("".join(re.findall(r'"([0-9a-f]{64})"', s)[:8]))
    return SIG_T


def lz_literal(d):
    o = bytearray(8)
    for i in range(0, len(d), 8):
        x = d[i:i + 8]
        o += bytes([(1 << len(x)) - 1]) + x
    struct.pack_into("<II", o, 0, len(o), len(d))
    return bytes(o)


def lz_buka(s):
    n, out, p = u32(s, 4), bytearray(), 8
    assert u32(s, 0) == len(s), "ukuran LZSS salah"
    while len(out) < n:
        f = s[p]
        p += 1
        for b in range(8):
            if len(out) >= n:
                break
            if f >> b & 1:
                out.append(s[p])
                p += 1
            else:
                k = u16(s, p)
                p += 2
                for _ in range((k & 15) + 2):
                    out.append(out[-(k >> 4)])
    return bytes(out)


def sig_dat(naskah):
    kode, st = Rakit(), []

    def push(t):
        st.append(t)
        kode.b(b"\2", U(20, len(st) - 1))
    for no, (j, *x) in enumerate(naskah):
        kode.b(b"\1", U(no))
        if j == "N":
            push(x[0]), kode.b(b"\x32")
        elif j == "M":
            push(x[0]), kode.b(b"\x31", U(no))
        elif j == "P":
            kode.b(b"\x08", b"\2", U(10, 19))
            for t in x[0]:
                push(t)
            kode.b(b"\x30", U(0, len(x[0])), *[U(20)] * len(x[0]), U(0, 10))
        elif j == "K":
            kode.b(b"\x08", b"\2", U(10, 37))
            push(x[0]), kode.b(b"\x30", U(0, 1, 20, 0, 0))
    kode.b(b"\x16")
    kode = kode.jadi()
    idx, blob, n = b"", b"", 0
    for i, t in enumerate(st):
        k = 0x7087 * i & 0xFFFF
        w = t.encode("utf-16-le")
        idx += struct.pack("<ii", n, len(w) // 2)
        n += len(w) // 2
        blob += b"".join(struct.pack("<H", c ^ k) for c in struct.unpack("<%dH" % (len(w) // 2), w))
    h, p, out = [132] + [0] * 32, 132, b""
    for f, isi, jml in ((3, idx, len(st)), (5, blob, len(st)), (1, kode, len(kode)), (7, struct.pack("<3i", 0, 5, 9), 3), (9, struct.pack("<2i", 0, 5), 2), (31, b"\1\2\3\4", 1)):
        h[f], h[f + 1] = p, jml
        out += isi
        p += len(isi)
    return struct.pack("<33i", *h) + out


def sig_pck(scn):
    T, h = _sig_t(), [92] + [0] * 22
    nidx = nm = didx = data = b""
    for n, d in scn:
        nidx += U(len(nm) // 2, len(n))
        nm += n.encode("utf-16-le")
        b = xor(lz_literal(d), T)
        didx += U(len(data), len(b))
        data += b
    p = 92
    for f, x, c in ((13, nidx, len(scn)), (15, nm, len(scn)), (17, didx, len(scn)), (19, data, len(scn))):
        h[f], h[f + 1] = p, c
        p += len(x)
    return struct.pack("<23i", *h) + nidx + nm + didx + data


def sig_baca(b):
    T, h, out = _sig_t(), struct.unpack_from("<23i", b), {}
    for i in range(h[14]):
        o, n = struct.unpack_from("<II", b, h[13] + 8 * i)
        nama = b[h[15] + 2 * o:h[15] + 2 * (o + n)].decode("utf-16-le")
        o, n = struct.unpack_from("<II", b, h[17] + 8 * i)
        d = lz_buka(xor(b[h[19] + o:h[19] + o + n], T))
        q = struct.unpack_from("<33i", d)
        for k in range(q[4]):
            o, n = struct.unpack_from("<ii", d, q[3] + 8 * k)
            w = struct.unpack_from("<%dH" % n, d, q[5] + 2 * o)
            out[f"{nama}/{k}"] = b"".join(struct.pack("<H", c ^ (0x7087 * k & 0xFFFF)) for c in w).decode("utf-16-le")
        out[f"{nama}/kode"] = d[q[1]:q[1] + q[2]].hex() + repr([struct.unpack_from("<%di" % q[c + 1], d, q[c]) for c in (7, 9, 31)])
    return out


# ---------------------------------------------------------------- BGI / Ethornell
def bgi_skrip(naskah, ruas=b""):
    ops, st, r = [], [], Rakit()

    def s(t):
        st.append(t)
        r.b(U(3))
        r.a(("s", len(st) - 1))
    nama = None
    for no, (j, *x) in enumerate(naskah):
        r.b(U(0x7F))
        st.append("naskah.txt")
        r.a(("s", len(st) - 1))
        r.b(U(no))
        if j == "N":
            nama = x[0]
        elif j == "M":
            if nama:
                s(nama)
            s(x[0])
            r.b(U(0x140 if no % 2 else 0x143))
            nama = None
        elif j == "P":
            for t in x[0]:
                s(t)
            s("_SelectEx")
            r.b(U(0x1C))
        elif j == "K":
            s(x[0]), r.b(U(0, 3)), s("_PlayBgm"), r.b(U(0x1C))
        elif j == "L":
            r.l(x[0])
        elif j == "J":
            r.b(U(0x11))
            r.a(x[0])
            r.b(U(0x18))
    r.b(U(0x1B))
    for i, t in enumerate(st):
        r.l(("s", i))
        r.b(J(t) + b"\0")
    return b"BurikoCompiledScriptVer1.00\0" + U(4 + len(ruas)) + ruas + r.jadi()


def bgi_arc(files, versi=2):
    nl, lebar = (0x60, 0x80) if versi == 2 else (0x10, 0x20)
    idx = data = b""
    for n, d in files:
        idx += (J(n).ljust(nl, b"\0") + U(len(data), len(d))).ljust(lebar, b"\7")
        data += d
    return (b"BURIKO ARC20" if versi == 2 else b"PackFile    ") + U(len(files)) + idx + data


def bgi_baca(b, naskah_per):
    out = {}
    nl, lebar = (0x60, 0x80) if b[:6] == b"BURIKO" else (0x10, 0x20)
    n = u32(b, 12)
    for i in range(n):
        e = b[16 + lebar * i:16 + lebar * (i + 1)]
        nama = zs(e, 0)[0].decode(K["enc"])
        o, uk = struct.unpack_from("<II", e, nl)
        d = b[16 + lebar * n + o:][:uk]
        out[f"{nama}/ekor"] = e[nl + 8:].hex()
        if not d.startswith(b"Buriko"):
            out[nama] = d.hex()
            continue
        co = 0x1C + u32(d, 0x1C)
        p, k = co, 0
        while True:
            op = u32(d, p)
            if op == 3 or op == 0x7F:
                out[f"{nama}/{k}"] = zs(d, co + u32(d, p + 4))[0].decode(K["enc"])
                p += 8 if op == 3 else 12
            else:
                w = 8 if op in (0, 0x11) else 4
                out[f"{nama}/{k}"] = d[p:p + w].hex()
                p += w
            k += 1
            if op == 0x1B:
                break
    return out


# ---------------------------------------------------------------- CatSystem2 (KIF tanpa kunci)
def cs2_cst(naskah, kompres=True):
    st = []
    for j, *x in naskah:
        if j == "N":
            st.append((0x21, x[0]))
        elif j == "M":
            st += [(0x20, x[0].replace("\n", "\\n")), (2, "")]
        elif j == "P":
            st += [(0x30, "fselect")] + [(0x30, f"{i} label{i} {t}") for i, t in enumerate(x[0])]
        elif j == "K":
            st.append((0x30, x[0]))
        elif j == "J":
            st.append((0x30, "next " + x[0]))
    tab, isi = b"", b""
    for t, s in st:
        tab += U(len(isi))
        isi += bytes([1, t]) + J(s) + b"\0"
    d = U(0x20 + len(tab) + len(isi) - 0x10, 1, 0x10, 0x10 + len(tab)) + U(len(st), 0, len(st), 0) + tab + isi
    z = zlib.compress(d) if kompres else d
    return b"CatScene" + U(len(z) if kompres else 0, len(d)) + z


def cs2_int(files, nl=0x40):
    idx, data, awal = b"", b"", 8 + len(files) * (nl + 8)
    for n, d in files:
        idx += J(n).ljust(nl, b"\0") + U(awal + len(data), len(d))
        data += d
    return b"KIF\0" + U(len(files)) + idx + data


def cs2_baca(b, nl=0x40):
    out = {}
    for i in range(u32(b, 4)):
        e = 8 + i * (nl + 8)
        nama = zs(b, e)[0].decode(K["enc"])
        o, n = struct.unpack_from("<II", b, e + nl)
        d = b[o:o + n]
        if d[:8] != b"CatScene":
            out[nama] = d.hex()
            continue
        d = zlib.decompress(d[16:]) if u32(d, 8) else d[16:]
        a, s = 0x10 + u32(d, 8), 0x10 + u32(d, 12)
        for k in range((s - a) // 4):
            q = s + u32(d, a + 4 * k)
            assert d[q] == 1
            out[f"{nama}/{k}/{d[q + 1]:x}"] = zs(d, q + 2)[0].decode(K["enc"]).replace("\\n", "\n")
        assert u32(d, 0) == len(d) - 0x10
    return out


# ---------------------------------------------------------------- Yu-Ris
def yu_ybn(naskah, kunci=b"\x96\xac\x6f\xd3"):
    cmd, arg, ex = bytearray(), bytearray(), bytearray()

    def a(isi, tipe=3):
        arg.extend(struct.pack("<HBBII", 0, tipe, 0, len(isi), len(ex)))
        ex.extend(isi)

    def M(t):
        q = b'"' + J(t) + b'"'
        return b"M" + struct.pack("<H", len(q)) + q
    H = lambda v: b"H\x04\0" + struct.pack("<i", v)
    cmd += bytes([20, 1, 0, 0])
    a(H(1))
    for j, *x in naskah:
        if j == "N":
            nama = x[0]
            cmd += bytes([30, 2, 0, 0])
            a(H(4)), a(M(nama))
        elif j == "M":
            cmd += bytes([107, 1, 0, 0])
            a(J(x[0]), 0)
        elif j == "P":
            cmd += bytes([30, len(x[0]) + 1, 0, 0])
            a(H(len(x[0])))
            for t in x[0]:
                a(M(t))
        elif j == "K":
            cmd += bytes([31, 1, 0, 0])
            a(M(x[0]) + H(2) + b"+\0\0")
        elif j in "LJ":
            cmd += bytes([12, 1, 0, 0])
            a(M("#" + x[0]))
    baris = U(*range(len(cmd) // 4))
    return b"YSTB" + U(494, len(cmd) // 4, len(cmd), len(arg), len(ex), len(baris), 0) + b"".join(xor(x, kunci) for x in (cmd, arg, ex, baris))


def yu_ypf(files, versi=494, lebar=8):
    tukar = {3: 72, 6: 53, 12: 16, 17: 25, 28: 30, 9: 11, 13: 19, 21: 27, 32: 35, 38: 41, 44: 47, 46: 50}
    tukar.update({v: k for k, v in tukar.items()})
    idx, data = b"", b""
    awal = 32 + sum(5 + len(J(n)) + 10 + lebar + 4 for n, _ in files)
    for n, d in files:
        z = zlib.compress(d)
        q = J(n)
        idx += U(zlib.crc32(q)) + bytes([tukar.get(len(q), len(q)) ^ 0xFF]) + bytes(c ^ 0xFF for c in q) + b"\0\1" + U(len(d), len(z)) + (awal + len(data)).to_bytes(lebar, "little") + U(zlib.adler32(z))
        data += z
    return b"YPF\0" + U(versi, len(files), len(idx)) + bytes(16) + idx + data


def yu_baca(b, files, lebar=8, kunci=b"\x96\xac\x6f\xd3"):
    p, out = 32, {}
    for n, _d in files:
        q = p + 5 + len(J(n))
        asli, uk = struct.unpack_from("<II", b, q + 2)
        o = int.from_bytes(b[q + 10:q + 10 + lebar], "little")
        z = b[o:o + uk]
        assert u32(b, q + 10 + lebar) == zlib.adler32(z), "checksum YPF"
        d = zlib.decompress(z)
        assert len(d) == asli
        p = q + 14 + lebar
        if d[:4] != b"YSTB":
            out[n] = d.hex()
            continue
        _v, nc, cs, ars, es, ls = struct.unpack_from("<6I", d, 4)
        s, r = [], 32
        for k in (cs, ars, es, ls):
            s.append(xor(d[r:r + k], kunci))
            r += k
        assert r == len(d)
        out[f"{n}/cmd"] = s[0].hex() + s[3].hex()
        for i in range(ars // 12):
            tipe, uk, o = u16(s[1], 12 * i + 2), *struct.unpack_from("<II", s[1], 12 * i + 4)
            isi = s[2][o:o + uk]
            assert len(isi) == uk
            if not tipe & 0xFF:
                out[f"{n}/{i}"] = isi.decode(K["enc"])
                continue
            q, k = 0, 0
            while q < len(isi):
                ln = u16(isi, q + 1)
                v = isi[q + 3:q + 3 + ln]
                out[f"{n}/{i}/{k}"] = v[1:-1].decode(K["enc"]) if isi[q] == 0x4D else f"{isi[q]} {v.hex()}"
                q += 3 + ln
                k += 1
            assert q == len(isi), "ekspresi Yu-Ris rusak"
    return out


# ---------------------------------------------------------------- WillPlus / AdvHD .ws2
def will_ws2(naskah, versi=3, enk=True):
    S = lambda t: J(t) + b"\0"
    r = Rakit()
    b1 = b"\1" if versi == 3 else b""
    for no, (j, *x) in enumerate(naskah):
        if j == "N":
            r.b(b"\x15", S("%LC" + x[0]), b"\0" if versi == 3 else b"")
        elif j == "M":
            r.b(b"\x14", U(no), S("char"), S(x[0] + "%K%P"), b1)
        elif j == "P":
            r.b(b"\x0f", bytes([len(x[0])]))
            for i, t in enumerate(x[0]):
                r.b(struct.pack("<H", i + 1), S(t), b"\0", b"\0\0", b"\x06")
                r.a(x[1])
        elif j == "K":
            r.b(b"\x33", S("bg"), S(x[0]), b"\0\1")
        elif j == "L":
            r.l(x[0])
        elif j == "J":
            r.b(b"\x02")
            r.a(x[0])
    r.b(b"\xff", bytes(8))
    d = r.jadi()
    return bytes((c << 2 | c >> 6) & 255 for c in d) if enk else d


def will_ws2_baca(d, nama, versi=3, enk=True):
    d = bytes((c >> 2 | c << 6) & 255 for c in d) if enk else d
    h, p = Hasil(nama), 0

    def s():
        nonlocal p
        x, p = zs(d, p)
        return x.decode(K["enc"])
    while True:
        h.di(p)
        op = d[p]
        p += 1
        if op == 0x15:
            h.t("N", s().replace("%LC", ""))
            p += versi == 3
        elif op == 0x14:
            no = u32(d, p)
            p += 4
            s()
            t = s()
            assert t.endswith("%K%P"), "akhiran %K%P hilang"
            h.t(f"M{no}", t[:-4])
            p += versi == 3
        elif op == 0x0F:
            n = d[p]
            p += 1
            for _ in range(n):
                i = u16(d, p)
                p += 2
                h.t(f"P{i}", s())
                p += 4
                h.j(u32(d, p))
                p += 4
        elif op == 0x33:
            h.t("K", s() + "|" + s())
            p += 2
        elif op == 2:
            h.j(u32(d, p))
            p += 4
        elif op == 0xFF:
            break
        else:
            raise ValueError(f"opcode {op:x}")
    assert d[p:] == bytes(8)
    return h.selesai()


def will_arc(files, nl=12):
    grup = {}
    for n, d in files:
        a, e = n.rsplit(".", 1)
        grup.setdefault(e, []).append((a, d))
    pos = 4 + 12 * len(grup)
    data0 = pos + len(files) * (nl + 8)
    kep = tab = data = b""
    for e, fs in grup.items():
        kep += e.encode().ljust(4, b"\0") + U(len(fs), pos + len(tab))
        for n, d in fs:
            tab += J(n).ljust(nl, b"\0") + U(len(d), data0 + len(data))
            data += d
    return U(len(grup)) + kep + tab + data


def will_arc_baca(b, nl=12):
    out = {}
    for i in range(u32(b, 0)):
        e = zs(b[4 + 12 * i:8 + 12 * i] + b"\0", 0)[0].decode()
        n, t = struct.unpack_from("<II", b, 8 + 12 * i)
        for k in range(n):
            q = t + k * (nl + 8)
            uk, o = struct.unpack_from("<II", b, q + nl)
            out[zs(b[q:q + nl] + b"\0", 0)[0].decode(K["enc"]) + "." + e] = b[o:o + uk]
    return out
