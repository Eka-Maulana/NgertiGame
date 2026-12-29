# Bagian dari penerjemah.py (vn_qlie). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- QLIE (.s di dalam GameData/*.pack)
# Arsip "FilePackVer" X.Y (trailer 0x1C byte di akhir: magic[16], u32 jumlah, u64 offset indeks).
# Entri: u16 panjang nama, nama (XOR; v3.1 UTF-16), u64 offset, u32 ukuran, u32 ukuran asli, u32 packed,
# u32 metode enkripsi, [u32 hash]. Enkripsi v1/v2/v3.0/v3.1 (referensi format: GARbro, MIT), kompresi "1PC\xFF".
# Inject: skrip baru tidak dikompres, dienkripsi ulang dengan metode yang sama, ditaruh sebelum indeks;
# indeks + trailer + blok kunci ikut digeser apa adanya, hanya field offset/ukuran yang ditulis ulang.
KODE_QLIE = re.compile(r"\[[^\[\]\n]*\]|\\[A-Za-z]")
_M32, _M64 = 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF
_QL_LO = {8: 0x7F7F7F7F7F7F7F7F, 16: 0x7FFF7FFF7FFF7FFF, 32: 0x7FFFFFFF7FFFFFFF}
_QL_HI = {8: 0x8080808080808080, 16: 0x8000800080008000, 32: 0x8000000080000000}


def _ql_add(a, b, w):
    lo = _QL_LO[w]
    return ((a & lo) + (b & lo)) ^ ((a ^ b) & _QL_HI[w])


def _ql_q(data):
    n = len(data) // 8
    return list(struct.unpack_from(f"<{n}Q", data)), data[n * 8:]


def _ql_hash3(data):
    qs, _ = _ql_q(data)
    h = k = 0
    for q in qs:
        h = _ql_add(h, 0x0307030703070307, 16)
        k = _ql_add(k, q ^ h, 16)
    return (k ^ (k >> 32)) & _M32


def _ql_hash31(data):
    qs, _ = _ql_q(data)
    h = k = 0
    for q in qs:
        h = _ql_add(h, 0xA35793A7A35793A7, 16)
        k = _ql_add(k, q ^ h, 16)
        k = ((k << 3) & 0xFFFFFFF8FFFFFFF8) | ((k >> 29) & 0x0000000700000007)

    def s16(v):
        v &= 0xFFFF
        return v - 0x10000 if v & 0x8000 else v
    return (s16(k) * s16(k >> 32) + s16(k >> 16) * s16(k >> 48)) & _M32


class _QlMT:
    def __init__(self, seed):
        mt = [seed & _M32]
        for i in range(1, 64):
            mt.append((0x6611BC19 * (mt[-1] ^ (mt[-1] >> 30)) + i) & _M32)
        self.mt, self.i = mt, 64

    def xor(self, b):
        for i in range(min(len(b) // 4, 64)):
            self.mt[i] ^= _u32(b, i * 4)

    def r(self):
        mt = self.mt
        if self.i >= 64:
            mag = (0, 0x9908B0DF)
            for kk in range(63):
                y = (mt[kk] & 0x80000000) | (mt[kk + 1] & 0x7FFFFFFF) >> 1
                mt[kk] = mt[(kk + 39) % 64] ^ y ^ mag[mt[kk + 1] & 1]
            y = (mt[63] & 0x80000000) | (mt[0] & 0x7FFFFFFF) >> 1
            mt[63] = mt[38] ^ y ^ mag[mt[62] & 1]
            self.i = 0
        y = mt[self.i]
        self.i += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9C4F88E3
        y ^= (y << 15) & 0xE7F70000
        y ^= y >> 18
        return y & _M32

    def r64(self):
        a = self.r()
        return a | self.r() << 32


def _ql_tabel(n, seed, key=0x8DF21431):
    out = []
    for _ in range(n):
        x = key * ((seed ^ key) & _M32)
        seed = ((x >> 32) + x) & _M32
        out.append(seed)
    return out


def _ql_kunci_data(kf):
    kd = bytearray()
    for i in range(256):
        h = (i + 7) * (i + 3) * (-1 if i % 3 else 1)
        kd += struct.pack("<i", h)
    if kf and len(kf) >= 128:
        k, l = kf[49] % 73 + 128, kf[79] % 7 + 7
        for i in range(len(kd)):
            k = (k + l) % len(kf)
            kd[i] ^= kf[k]
    return bytes(kd)


def _ql_umpan(qs, h64, kunci, enkrip):
    """Rantai v3: hash64 = paddd(h ^ t, t); data ^= hash64; hash64 diperbarui dari teks polos."""
    for i, t in enumerate(kunci(len(qs))):
        h64 = _ql_add(h64 ^ t, t, 32)
        if enkrip:
            d = qs[i]
            qs[i] = d ^ h64
        else:
            d = qs[i] ^ h64
            qs[i] = d
        h64 = _ql_add(h64, d, 8) ^ d
        h64 = _ql_add((h64 << 1) & 0xFFFFFFFEFFFFFFFE, d, 16)


def ql_kripto(sk, e, data, enkrip=False):
    """Dekripsi/enkripsi satu entri sesuai skema arsip."""
    if not e["metode"] or len(data) < 8 and sk["mode"] in ("v3k", "v31"):
        return data
    qs, ekor = _ql_q(data)
    n = len(data)
    if sk["mode"] in ("v1", "v2", "v3") or (sk["mode"] == "v3k" and e.get("kf") is None):
        h = 0xA73C5F9DA73C5F9D
        x = ((sk["ak"] if sk["mode"] == "v1" else n + sk["ak"]) & _M32) ^ 0xFEC9753E
        x |= x << 32
        for i, q in enumerate(qs):
            h = _ql_add(h, 0xCE24F523CE24F523, 32) ^ x
            if enkrip:
                qs[i], x = q ^ h, q
            else:
                x = q ^ h
                qs[i] = x
    elif sk["mode"] == "v3k":
        hs, sd = 0x85F532, 0x33F641
        for i, b in enumerate(e["raw"]):
            hs = (hs + (i & 0xFF) * b) & _M32
            sd ^= hs
        sd = (sd + (sk["ak"] ^ ((7 * (n & 0xFFFFFF) + n + hs + (hs ^ n ^ 0x8F32DC)) & _M32))) & _M32
        sd = 9 * (sd & 0xFFFFFF) & _M32
        gk = sk.get("gk")
        if gk is not None:
            sd ^= 0x453A
        mt = _QlMT(sd)
        mt.xor(e["kf"])
        if gk is not None:
            mt.xor(gk)
        tb = [mt.r64() for _ in range(16)]
        for _ in range(9):
            mt.r()
        h64 = mt.r64()
        t0 = mt.r() & 0xF
        _ql_umpan(qs, h64, lambda m: (tb[(t0 + i) & 0xF] for i in range(m)), enkrip)
    else:                                                   # v3.1
        nm = e["nama"]
        dua = e["metode"] != 1
        hs, sd = (0x86F7E2, 0x4437F1) if dua else (0x85F532, 0x33F641)
        for i, c in enumerate(ord(ch) for ch in nm):
            hs = (hs + (c << (i & 7))) & _M32
            sd ^= hs
        if dua:
            sd = (sd + (sk["ak"] ^ ((13 * (n & 0xFFFFFF) + n + hs + (hs ^ n ^ 0x56E213)) & _M32))) & _M32
            tb = _ql_tabel(0x20, 13 * (sd & 0xFFFFFF) & _M32, 0x8A77F473)
            kd = struct.unpack("<128Q", _ql_kunci_data(e.get("kf")))
            k0 = (8 * (tb[8] & 0xD)) & 0x7F

            def kunci(m):
                for i in range(m):
                    k = (k0 + i) & 0x7F
                    j = 2 * (k & 0xF)
                    yield (tb[j] | tb[j + 1] << 32) ^ kd[k]
        else:
            sd = (sd + (sk["ak"] ^ ((7 * (n & 0xFFFFFF) + n + hs + (hs ^ n ^ 0x8F32DC)) & _M32))) & _M32
            tb = _ql_tabel(0x20, 9 * (sd & 0xFFFFFF) & _M32)
            k0 = 2 * (tb[0xD] & 0xF)

            def kunci(m):
                for i in range(m):
                    k = (k0 + 2 * i) & 0x1F
                    yield tb[k] | tb[k + 1] << 32
        _ql_umpan(qs, tb[6] | tb[7] << 32, kunci, enkrip)
    return struct.pack(f"<{len(qs)}Q", *qs) + ekor


def ql_dekompres(d):
    if d[:4] != b"1PC\xff":
        return d
    w16 = d[4] & 1
    out = bytearray()
    total = struct.unpack_from("<i", d, 8)[0]
    src = 12
    while src < len(d):
        n0, n1 = list(range(256)), [0] * 256
        i = 0
        while i < 256:
            c = d[src]
            src += 1
            if c > 127:
                i += c - 127
                c = 0
            if i > 255:
                break
            for _ in range(c + 1):
                n0[i] = d[src]
                src += 1
                if n0[i] != i:
                    n1[i] = d[src]
                    src += 1
                i += 1
        if w16:
            cnt = struct.unpack_from("<H", d, src)[0]
            src += 2
        else:
            cnt = struct.unpack_from("<i", d, src)[0]
            src += 4
        tumpuk = []
        for idx in d[src:src + cnt]:
            tumpuk.append(idx)
            while tumpuk:
                x = tumpuk.pop()
                if n0[x] == x:
                    out.append(x)
                else:
                    tumpuk.append(n1[x])
                    tumpuk.append(n0[x])
        src += cnt
    if len(out) != total:
        raise ValueError("dekompresi 1PC gagal")
    return bytes(out)


def _ql_trailer(h, ukuran):
    if ukuran <= 0x1C:
        return None
    h.seek(ukuran - 0x1C)
    t = h.read(0x1C)
    if not t.startswith(b"FilePackVer") or t[12:13] != b".":
        return None
    try:
        ver = (int(t[11:12]), int(t[13:14]))
    except ValueError:
        return None
    jml, io = struct.unpack_from("<IQ", t, 16)
    if not 0 < jml < 1000000 or not 0 <= io < ukuran - 0x1C:
        return None
    return ver, jml, io


def _ql_baca_indeks(buf, jml, io, ukuran, mode, pakai_hash, unic, nk):
    ent, p = [], 0
    for _ in range(jml):
        ln = struct.unpack_from("<H", buf, p)[0]
        if ln > 0x100:
            return None
        bl = ln * 2 if unic else ln
        nm = bytearray(buf[p + 2:p + 2 + bl])
        if len(nm) != bl:
            return None
        if unic:
            cc = bl // 2
            hs = ((cc * cc) ^ cc ^ 0x3E13 ^ (nk >> 16) ^ nk) & 0xFFFF
            k = hs
            for i in range(cc):
                k = (hs + i + 8 * k) & _M32
                nm[i * 2] ^= k & 0xFF
                nm[i * 2 + 1] ^= (k >> 8) & 0xFF
            try:
                nama = nm.decode("utf-16-le")
            except UnicodeDecodeError:
                return None
        else:
            key = (ln + (nk ^ 0x3E)) if mode != "v1" else (0xC4 ^ 0x3E)
            for k in range(bl):
                nm[k] ^= (((k + 1) ^ key) + k + 1) & 0xFF
            try:
                nama = nm.decode("cp932")
            except UnicodeDecodeError:
                return None
        p += 2 + bl
        pos = io + p
        lay = "<QIIIII" if pakai_hash else "<QIIII"
        if p + struct.calcsize(lay) > len(buf):
            return None
        v = struct.unpack_from(lay, buf, p)
        p += struct.calcsize(lay)
        if v[0] + v[1] > ukuran:
            return None
        ent.append({"nama": nama, "raw": bytes(nm), "off": v[0], "size": v[1], "usize": v[2], "packed": v[3],
                    "metode": v[4], "hash": v[5] if pakai_hash else None, "pos": pos})
    return ent


def _ql_cari_kunci_file(path):
    d = os.path.dirname(os.path.abspath(path))
    for sub in (".", "..", os.path.join("..", "DLL"), "DLL"):
        p = os.path.join(d, sub, "key.fkey")
        if os.path.isfile(p):
            return _baca(p, "rb")
    for root in (d, os.path.dirname(d)):
        for f in sorted(os.listdir(root)):
            if f.lower().endswith(".exe"):
                r = pe_resource(os.path.join(root, f), 10, "RESKEY")
                if r:
                    return r
    return None


def _ql_kunci_game(path):
    """Kunci game v3.0: qlie_kunci.bin (0x100 byte) atau IconKeyImage di form TFORM1 exe."""
    d = os.path.dirname(os.path.abspath(path))
    out = []
    for root in (d, os.path.dirname(d)):
        p = os.path.join(root, "qlie_kunci.bin")
        if os.path.isfile(p):
            out.append(_baca(p, "rb")[:0x100])
    for root in (d, os.path.dirname(d)):
        for f in sorted(os.listdir(root)):
            if f.lower().endswith(".exe"):
                r = pe_resource(os.path.join(root, f), 10, "TFORM1")
                if r and r.startswith(b"TPF0"):
                    a = r.find(b"IconKeyImage")
                    b = r.find(b"\x05TIcon", a) if a >= 0 else -1
                    if b >= 0 and len(r) >= b + 6 + 0x100:
                        out.append(r[b + 6:b + 6 + 0x100])
    return out


def _ql_teks_ok(d):
    if d[:4] == b"1PC\xff":
        return True
    if not d:
        return False
    try:
        d.decode("utf-16") if d[:2] == b"\xff\xfe" else d.decode("utf-8-sig" if d[:3] == b"\xef\xbb\xbf" else "cp932")
    except UnicodeDecodeError:
        return False
    return sum(1 for c in d[:4096] if c < 9 or 13 < c < 32) == 0


def ql_buka(path, dekat=None):
    """-> (skema, entri) atau None bila bukan pack QLIE. key.fkey/exe dicari di sekitar `dekat` (pack asli)."""
    ukuran = os.path.getsize(path)
    with open(path, "rb") as h:
        tr = _ql_trailer(h, ukuran)
        if not tr:
            return None
        ver, jml, io = tr
        h.seek(io)
        buf = h.read(ukuran - 0x1C - io)
        ak = 0
        if ver[0] >= 3 and ukuran >= 0x41C:
            h.seek(ukuran - 0x41C)
            kb = h.read(0x100)
            ak = ((_ql_hash31 if ver == (3, 1) else _ql_hash3)(kb)) & 0x0FFFFFFF
        if ver[0] == 1:
            calon = [("v1", False), ("v2", False), ("v2", True)]
        elif ver[0] == 2:
            calon = [("v2", True), ("v2", False)]
        elif ver == (3, 0):
            calon = [("v3", True)]
        elif ver == (3, 1):
            calon = [("v31", True)]
        else:
            raise ValueError(f"versi pack QLIE {ver[0]}.{ver[1]} belum didukung")
        for mode, hs in calon:
            ent = _ql_baca_indeks(buf, jml, io, ukuran, mode, hs, mode == "v31", ak if ver[0] >= 3 else 0xC4)
            if ent is not None:
                break
        else:
            return None
        sk = {"ver": ver, "mode": mode, "ak": ak, "hash": hs, "io": io}
        if ver[0] >= 3:
            kf0 = _ql_cari_kunci_file(dekat or path)
            if kf0 is not None:
                uji = next((e for e in ent if e["metode"] and e["nama"].lower().endswith(".s")
                            and "pack_keyfile" not in e["nama"]), None)
                gks = (_ql_kunci_game(dekat or path) + [None]) if mode == "v3" else [None]
                for gk in gks:
                    sk["gk"] = gk
                    if mode == "v3":
                        sk["mode"] = "v3k"
                    kf = kf0
                    for e in ent:
                        e["kf"] = kf
                        if "pack_keyfile" in e["nama"] and kf is kf0:
                            h.seek(e["off"])
                            kf = ql_baca_entri(sk, e, h.read(e["size"]))
                            e["kf_pack"] = True
                    if uji is None or mode != "v3":
                        break
                    h.seek(uji["off"])
                    try:
                        if _ql_teks_ok(ql_baca_entri(sk, uji, h.read(uji["size"]))):
                            break
                    except Exception:
                        catat_galat_diam()
                else:
                    raise RuntimeError("kunci QLIE v3.0 tidak cocok. Taruh kunci game 256 byte di "
                                       "qlie_kunci.bin (folder game).")
        return sk, ent


def ql_baca_entri(sk, e, raw):
    d = ql_kripto(sk, e, raw)
    return ql_dekompres(d) if e["packed"] else d


# ----- naskah .s
_QL_PERINTAH = tuple("^\\@*;#%$&<{}％")


def _ql_enc(d):
    if d[:3] == b"\xef\xbb\xbf":
        return "utf-8-sig"
    if d[:2] == b"\xff\xfe":
        return "utf-16"
    if b"\0" in d:
        return "utf-16-le"                  # naskah QLIE Unicode tanpa BOM
    return enc_vn()


def ql_urai(teks):
    """-> [(kunci, nilai, jenis, (i_baris, awal, akhir))]; jenis N=nama, M=pesan, P=pilihan."""
    out = []
    baris = teks.splitlines(keepends=True)
    for i, b in enumerate(baris):
        isi = b.rstrip("\r\n")
        s = isi.lstrip(" \t")
        if not s or s.startswith("//"):
            continue
        awal = len(isi) - len(s)
        if s.startswith("^select,"):
            pos = awal + len("^select,")
            for k, opsi in enumerate(s[len("^select,"):].split(",")):
                if HURUF.search(opsi) and not aset_jp(opsi):       # pilihan selalu tampil ke pemain
                    out.append((f"L{i}:{k}", opsi, "P", (i, pos, pos + len(opsi))))
                pos += len(opsi) + 1
            continue
        m = re.match(r"【([^【】]+)】", s)
        if s.startswith(_QL_PERINTAH) or not (teks_vn(s) or m and HURUF.search(s)):
            continue
        m = re.match(r"([A-Za-z0-9_]+),([^,]+),(.+)$", s)          # suara,nama,pesan
        if m:
            out.append((f"N{i}", m.group(2), "N", (i, awal + m.start(2), awal + m.end(2))))
            out.append((f"L{i}", m.group(3), "M", (i, awal + m.start(3), awal + m.end(3))))
            continue
        m = re.match(r"【([^【】]+)】", s)
        if m:
            out.append((f"N{i}", m.group(1), "N", (i, awal + 1, awal + 1 + len(m.group(1)))))
            awal += m.end()
            s = s[m.end():]
            if not s.strip():
                continue
        out.append((f"L{i}", s, "M", (i, awal, len(isi))))
    return out


def ql_tulis(teks, ganti):
    """ganti: {(i_baris, awal, akhir): baru} -> teks baru."""
    baris = teks.splitlines(keepends=True)
    for (i, a, b), baru in sorted(ganti.items(), key=lambda x: (x[0][0], -x[0][1])):
        baris[i] = baris[i][:a] + baru + baris[i][b:]
    return "".join(baris)


def ql_cek(d, isi):
    kand = [os.path.join(d, f) for f in isi if f.lower().endswith(".pack")]
    gd = os.path.join(d, "GameData")
    if os.path.isdir(gd):
        kand += [os.path.join(gd, f) for f in os.listdir(gd) if f.lower().endswith(".pack")]
    for p in kand:
        try:
            with open(p, "rb") as h:
                if _ql_trailer(h, os.path.getsize(p)):
                    return True
        except OSError:
            pass
    return False


def ql_sumber(pr):
    """-> [(rel, path_pack, path_bersih, skema, entri, teks, enc)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    kand = []
    for sub in ("", "GameData"):
        dd = os.path.join(pr.root, sub)
        if os.path.isdir(dd):
            kand += [os.path.join(dd, f) for f in sorted(os.listdir(dd)) if f.lower().endswith(".pack")]
    out = []
    for p in kand:
        if os.path.abspath(p) in dibuat or not os.path.isfile(p):
            continue
        rel_p = os.path.relpath(p, pr.root).replace(os.sep, "/")
        try:
            with open(p, "rb") as h:
                if not _ql_trailer(h, os.path.getsize(p)):
                    continue
            src = pr.cadangkan(p)
            r = ql_buka(src, p)
            if not r:
                continue
            sk, ent = r
            with open(src, "rb") as h:
                for e in ent:
                    if not e["nama"].lower().endswith(".s") or e.get("kf_pack"):
                        continue
                    h.seek(e["off"])
                    d = ql_baca_entri(sk, e, h.read(e["size"]))
                    enc = _ql_enc(d)
                    try:
                        t = d.decode(enc)
                    except UnicodeDecodeError:
                        continue
                    out.append((f"{rel_p}/{e['nama']}", p, src, sk, e, t, enc))
        except Exception as ex:
            lewati_berkas(pr, rel_p, ex, "skrip di arsip itu")
    return out


def ql_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _p, _s, _sk, _e, t, _enc in ql_sumber(pr):
        nm_aktif = None
        for k, v, j, _pos in ql_urai(t):
            if j == "N":
                nm_aktif = v
                if v not in nama_ada:
                    nama_ada[v] = entri("nama tokoh", f"nama:{v}", v, "nama")
                continue
            e = entri(rel, k, v.replace("[n]", "\n"), "pilihan" if j == "P" else "dialog")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            if j == "M":
                nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def _ql_aturan_hash(sk, ent, h):
    """Tebak isi field hash dari entri asli: hash data tersimpan / data polos / tidak dikenali (None)."""
    if not sk["hash"]:
        return None
    fn = _ql_hash31 if sk["ver"] == (3, 1) else _ql_hash3
    contoh = [e for e in ent if e["nama"].lower().endswith(".s") and not e.get("kf_pack")][:8]
    if not contoh:
        return None
    for aturan in ("simpan", "polos"):
        ok = True
        for e in contoh:
            h.seek(e["off"])
            raw = h.read(e["size"])
            d = raw if aturan == "simpan" else ql_baca_entri(sk, e, raw)
            if fn(d) != e["hash"]:
                ok = False
                break
        if ok:
            return aturan, fn
    return None


def ql_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_QLIE, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_pack = {}
    for rel, p, src, sk, ent, t, enc in ql_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        ganti = {}
        for k, v, j, pos in ql_urai(t):
            if j == "N":
                baru = tl_nama.get(v)
            else:
                e = daftar.get(k)
                baru = terjemahan_valid(e, KODE_QLIE, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
                    baru = baru.replace("\r", "").replace("\n", "[n]")
                    if j == "P":
                        baru = baru.replace(",", "，")
            if baru is not None and baru != v:
                ganti[pos] = baru
        if ganti:
            t2 = ql_tulis(t, ganti)
            b = t2.encode(enc) if enc.startswith("utf") else teks_sjis_aman(t2).encode(enc, "replace")
            per_pack.setdefault((p, src), (sk, []))[1].append((ent, b))
    n = 0
    for (p, src), (sk, daftar) in per_pack.items():
        r = ql_buka(src, p)
        sk = r[0]
        with open(src, "rb") as h:
            aturan = _ql_aturan_hash(sk, r[1], h)
        io = sk["io"]
        ukuran = os.path.getsize(src)
        tmp = p + ".sementara"
        with open(src, "rb") as h, open(tmp, "wb") as o:
            sisa = io
            while sisa:
                blok = h.read(min(sisa, 1 << 20))
                if not blok:
                    break
                o.write(blok)
                sisa -= len(blok)
            ekor = bytearray(h.read())
            for e, polos in daftar:
                simpan = ql_kripto(sk, e, polos, enkrip=True)
                pos = o.tell()
                o.write(simpan)
                q = e["pos"] - io
                struct.pack_into("<QIII", ekor, q, pos, len(simpan), len(polos), 0)
                if sk["hash"] and aturan:
                    fn = aturan[1]
                    struct.pack_into("<I", ekor, q + 24, fn(simpan if aturan[0] == "simpan" else polos))
            geser = o.tell() - io
            struct.pack_into("<Q", ekor, len(ekor) - 8, io + geser)
            o.write(ekor)
        if sk["ver"][0] >= 3:
            with open(src, "rb") as a, open(tmp, "rb") as b2:
                a.seek(ukuran - 0x41C)
                b2.seek(os.path.getsize(tmp) - 0x41C)
                if a.read(0x100) != b2.read(0x100):
                    os.remove(tmp)
                    raise RuntimeError(f"{os.path.basename(p)}: blok kunci pack tumpang-tindih dengan indeks")
        os.replace(tmp, p)
        n += len(daftar)
        print(f"  {os.path.basename(p)}: {len(daftar)} skrip diperbarui (asli aman di _asli/).")
    return n


