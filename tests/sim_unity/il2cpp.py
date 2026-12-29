"""Pembuat build IL2CPP tiruan: global-metadata.dat v31 + libil2cpp.so (ELF64 dengan relokasi RELA) dari DLL game yang sudah
dikompilasi. Susunannya mengikuti build IL2CPP asli Unity 2022.3 (dibandingkan dengan game uji Cpp2IL). Daftar tipe dibaca dari DLL
lewat pembaca .NET aplikasi, jadi yang diuji di sini adalah pembacaan metadata + biner, bukan pembacaan DLL."""
import struct


def _rata(b, n=4):
    b += b"\0" * (-len(b) % n)
    return b


def bangun_il2cpp(P, folder_dll, literal, akar_kelas, versi=31):
    """-> (metadata, so). akar_kelas: [(assembly, ns, nama)] yang harus ada berikut semua tipe yang dipakainya."""
    jm = P.JenisMono(folder_dll)
    kelas, urut = {}, []                                  # kunci -> KelasTL

    def tambah(k, isi=None):
        if k in kelas:
            return
        kelas[k] = isi
        urut.append(k)
        if isi is None:
            return
        for T in [isi.induk] + [f[2] for f in isi.field()]:
            jelajah(T)
        nm = isi.nama
        if "/" in nm:
            jelajah(("kelas", jm.cari(k[0], isi.ns, nm.rpartition("/")[0]), ()))
        for f in isi.field():
            for a in f[3]:
                tambah(("at", a))

    def jelajah(T):
        if not T:
            return
        if T[0] == "kelas":
            tambah(T[1], jm.kelas(T[1]))
            for x in T[2]:
                jelajah(x)
        elif T[0] == "luar":
            tambah(T[:3])
            for x in T[3]:
                jelajah(x)
        elif T[0] == "larik":
            jelajah(T[1])
    tambah(("luar", "System", "Object"))
    for a, ns, nm in akar_kelas:
        r = jm.cari(a, ns, nm)
        if r:
            jelajah(("kelas", r, ()))

    def img(k):
        return "mscorlib" if k[0] == "luar" else "UnityEngine.CoreModule" if k[0] == "at" else k[0]
    urut.sort(key=img)
    idx = {k: i for i, k in enumerate(urut)}
    st, sti = bytearray(b"\0"), {"": 0}

    def s(t):
        if t not in sti:
            sti[t] = len(st)
            st.extend(t.encode() + b"\0")
        return sti[t]
    # ---- biner: segmen data mulai di alamat 0x10000 (file 0x1000)
    VA, FO = 0x10000, 0x1000
    data, rel, cache, tipe_va, tipe_i = bytearray(16), {}, {}, [], {}

    def taruh(b):
        _rata(data, 8)
        a = VA + len(data)
        data.extend(b)
        return a

    def penunjuk(di, ke):
        rel[di] = ke

    def tva(T, attr=0):
        k = (T, attr)
        if k in cache:
            return cache[k]
        j = T[0]
        e, isi, ke = {"prim": lambda: (T[1], 0, 0), "str": lambda: (0x0E, 0, 0), "lain": lambda: (0x18, 0, 0),
                      "var": lambda: (0x13, T[1], 0), "larik": lambda: (0x1D, 0, tva(T[1]))}.get(j, lambda: (None, 0, 0))()
        if e is None:
            args = T[2] if j == "kelas" else T[3]
            kk = T[1] if j == "kelas" else T[:3]
            if j == "luar" and T[1:3] == ("System", "Object"):
                e = 0x1C
            elif args:
                e = 0x15
                av = taruh(bytes(8 * len(args)))
                for i, x in enumerate(args):
                    penunjuk(av + 8 * i, tva(x))
                inst = taruh(struct.pack("<QQ", len(args), 0))
                penunjuk(inst + 8, av)
                ke = taruh(bytes(32))
                if versi < 27:
                    struct.pack_into("<Q", data, ke - VA, idx[kk])
                else:
                    penunjuk(ke, tva((j, T[1], ()) if j == "kelas" else T[:3] + ((),)))
                penunjuk(ke + 8, inst)
            else:
                c = kelas.get(kk)
                e, isi = (0x11 if c and c.nilai else 0x12), idx[kk]
        a = taruh(struct.pack("<QII", isi, attr | e << 16, 0))
        if ke:
            penunjuk(a, ke)
        cache[k] = a
        return a

    def ti(T, attr=0):
        if T is None:
            return -1
        a = tva(T, attr)
        if a not in tipe_i:
            tipe_i[a] = len(tipe_va)
            tipe_va.append(a)
        return tipe_i[a]
    typ, fld, met, atr, atrd, atrl = bytearray(), bytearray(), bytearray(), {}, bytearray(), bytearray()
    nf = 0
    metode = {}
    for k in urut:
        if k[0] == "at":
            if versi < 24:                                  # atribut menunjuk tipe, bukan method
                metode[k[1]] = ti(("kelas", k, ()))
                met += struct.pack("<14i", s(".ctor"), idx[k], *[0] * 12)
                continue
            metode[k[1]] = len(met) // 36
            met += struct.pack("<iiiiiiiIHHHH", s(".ctor"), idx[k], 0, 0, 0, -1, 0x06000001, 0, 0, 0, 0, 0)[:36]
    for i, k in enumerate(urut):
        c = kelas[k]
        ns, nm = (c.ns, c.nama) if c else ((k[1], k[2]) if k[0] == "luar" else ("UnityEngine", k[1] + "Attribute"))
        luar, _, nm = nm.rpartition("/")
        lt = ti(("kelas", jm.cari(k[0], ns, luar), ())) if luar and c else -1
        fs = c.field() if c else []
        me = ("kelas", k, ()) if c else ("luar", ns, nm, ()) if k[0] == "luar" else ("lain",)
        if versi < 24:                                      # Unity 5: atribut, byref, rgctx, dan (sampai v22) empat indeks pembungkus
            typ += struct.pack("<10i", s(nm), s("" if luar else ns), -1, ti(me), -1, lt, ti(c.induk) if c else -1, -1, 0, 0) + struct.pack("<i", -1)
            typ += (struct.pack("<4i", -1, -1, -1, -1) if versi < 23 else b"") + struct.pack("<I", c.flags if c else 1)
        else:
            typ += struct.pack("<iiiiiiiI", s(nm), s("" if luar else ns), ti(me), lt, ti(c.induk) if c else -1, -1, -1, c.flags if c else 1)
        typ += struct.pack("<iiiiiiii8HII",
                           nf, 0, 0, 0, 0, 0, 0, 0, 0, 0, len(fs), 0, 0, 0, 0, 0, (1 if c and c.nilai else 0) | (2 if c and c.enum else 0), 0x02000001 + i)
        for n, fl, T, at in fs:
            tok = 0x04000001 + nf
            if versi < 24:
                fld += struct.pack("<iiiI", s(n), ti(T, fl), len(atrl) // 8 if at else -1, tok)
                if at:
                    atrl += struct.pack("<ii", len(atrd) // 4, len(at))
                    atrd += b"".join(struct.pack("<i", metode[a]) for a in sorted(at))
            else:
                fld += struct.pack("<iiI", s(n), ti(T, fl), tok)
            if at and versi >= 24:
                atr.setdefault(img(k), []).append((tok, len(atrd)))
                atrd += bytes([len(at)]) + b"".join(struct.pack("<I", metode[a]) for a in sorted(at)) + bytes(2 * len(at))
            nf += 1
    im, at_t, mulai = bytearray(), bytearray(), 0
    nama_i = list(dict.fromkeys(img(k) for k in urut))
    for j, n in enumerate(nama_i):
        jml = sum(img(k) == n for k in urut)
        a = sorted(atr.get(n, []))
        im += struct.pack("<iiiIiIiIiI", s(n + ".dll"), j, mulai, jml, 0, 0, -1, 1, len(at_t) // 8, len(a)) if versi >= 24 else \
            struct.pack("<iiiIiI", s(n + ".dll"), j, mulai, jml, -1, 1)
        at_t += b"".join(struct.pack("<II", *x) for x in a)
        mulai += jml
    gp = b"".join(struct.pack("<iihhHH", 0, s("T"), 0, 0, n, 0) for n in range(4))
    lit, litd = bytearray(), bytearray()
    for t in literal:
        b = t.encode("utf-8", "replace")
        lit += struct.pack("<II", len(b), len(litd))
        litd += b
    asm = b"".join(struct.pack("<iIii", j, 0x20000001 + j, 0, 0) + struct.pack("<iiiIiIiiii8s", s(n), 0, 0, 0, 0, 0, 0, 0, 0, 0, b"")[:48] for j, n in enumerate(nama_i))
    nm = ["lit", "litd", "str", "event", "prop", "method", "pdef", "fdef", "fdat", "fmars", "param", "field", "gpar", "gcon", "gcont", "sarang",
          "iface", "vt", "ioff", "tipe", "image", "asm", "fref", "rasm", "atr", "atrt", "uvc", "uvr", "wrt", "wrs", "exp"]
    if versi < 24:
        nm = nm[:20] + ["rgctx", "image", "asm", "mul", "mup", "fref", "rasm", "atr", "atrt"] + ["uvc", "uvr"] * (versi > 21) + ["wrt"] * (versi > 22)
    isi = dict(lit=lit, litd=litd, str=st, method=met, field=fld, gpar=gp, gcont=bytes(16), tipe=typ, image=im, asm=asm, atr=atrd if versi >= 24 else atrl, atrt=at_t if versi >= 24 else atrd)
    md = bytearray(struct.pack("<Ii", 0xFAB11BAF, versi) + bytes(8 * len(nm)))
    for i, x in enumerate(nm):
        b = _rata(bytearray(isi.get(x, b"")))
        n = len(isi.get(x, b""))
        struct.pack_into("<ii", md, 8 + 8 * i, len(md), len(b) if x in ("lit", "litd", "str") else n)
        md += b
    # ---- registrasi: [numTypes, types, nMethodSpecs, ptr, n, ptr fieldOffsets, n, ptr typeDefSizes]
    tab = taruh(bytes(8 * len(tipe_va)))
    for i, a in enumerate(tipe_va):
        penunjuk(tab + 8 * i, a)
    fo = taruh(bytes(64))
    reg = taruh(struct.pack("<8Q", len(tipe_va), 0, 0, 0, len(urut), 0, len(urut), 0))
    for o, ke in ((8, tab), (24, fo), (40, fo), (56, fo)):
        penunjuk(reg + o, ke)
    ra = taruh(b"".join(struct.pack("<QQq", a, 0x403, rel[a]) for a in sorted(rel)))
    dy = taruh(b"".join(struct.pack("<QQ", *x) for x in ((7, ra), (8, 24 * len(rel)), (9, 24), (0x6FFFFFF9, len(rel)), (0, 0))))
    ph = struct.pack("<IIQQQQQQ", 1, 5, 0, 0, 0, FO, FO, 0x1000) + struct.pack("<IIQQQQQQ", 1, 6, FO, VA, VA, len(data), len(data), 0x1000) + \
        struct.pack("<IIQQQQQQ", 2, 6, FO + dy - VA, dy, dy, 80, 80, 8)
    eh = b"\x7fELF\x02\x01\x01" + bytes(9) + struct.pack("<HHIQQQIHHHHHH", 3, 183, 1, 0, 64, 0, 0, 64, 56, 3, 64, 0, 0)
    return bytes(md), (eh + ph).ljust(FO, b"\0") + bytes(data)


def utama(td):
    import json
    import os
    import penerjemah as P
    akar, asli = json.load(open(os.path.join(td, "spek.json")))
    lit = {t for _, t in P.il2cpp_literal_baca(open(asli, "rb").read())[1]}          # literal pustaka dari build asli
    dll = os.path.join(td, "m", "Assembly-CSharp.dll")
    if os.path.exists(dll):
        lit |= {t for _, t in P.us_heap_baca(P.DotNetPE(open(dll, "rb").read()).heap("#US"))}
    md, so = bangun_il2cpp(P, os.path.join(td, "m"), sorted(lit), akar, int(os.environ.get("SIM_IL2CPP_VERSI", 31)))
    open(os.path.join(td, "md"), "wb").write(md)
    open(os.path.join(td, "so"), "wb").write(so)


if __name__ == "__main__":
    import os
    import sys
    _akar = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # pembangun game selalu memakai kode terbaru, juga saat --repo
    for _p in (os.path.join(_akar, "android", "app", "src", "main", "python"), _akar):       # menunjuk kode lama yang diukur
        sys.path.insert(0, _p)
    utama(sys.argv.pop(1))
