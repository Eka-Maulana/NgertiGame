# Bagian dari penerjemah.py (vn_silkys). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- Silky's (.mes lepas atau di dalam .arc tanpa tanda)
# .mes dua varian: "Plus" (kepala u32 n, u32 sp, tabel (n+sp) alamat) dan "AI6WIN" (u32 n, tabel n alamat).
# Operand: B u8, I u32 big-endian, A alamat u32 big-endian (relatif awal kode), S/T string NUL.
# Pesan = rangkaian instruksi pesan (0x0A/0x0B), escape (baris baru / ruby), yield; nama tokoh = push_string
# sebelum syscall set-nama. Pesan ditulis ulang sebagai instruksi 0x0B; semua alamat dihitung ulang.
# .arc: u32 jumlah; entri = nama[0x20/0x1E/0x14] (XOR 1 byte) + 2 x u32 (ukuran/offset, urutan dicoba).
KODE_SILKY = re.compile(r"\[[^\[\]\n]*\]")
_SK_SIG = {0x0A: "S", 0x0B: "T", 0x14: "A", 0x15: "A", 0x16: "A", 0x19: "I", 0x1A: "I", 0x1B: "A", 0x1C: "B",
           0x32: "I", 0x33: "S"}
_SK_PLUS = dict(esc=0x1C, sig=_SK_SIG, sys=((29, 11), (29, 15)), plus=True)
_SK_AI6 = dict(esc=0x1B, sig={**{k: v for k, v in _SK_SIG.items() if k != 0x1C}, 0x0B: "S", 0x1A: "A", 0x1B: "B"},
               sys=((31, 15),), plus=False)


def silky_urai(d):
    """-> dict(varian, kode, teks [(awal, panjang, 'M'|'N')], le [pos], be [pos])"""
    if len(d) < 16:
        raise ValueError("bukan .mes Silky")
    n = _u32(d, 0)
    if n > 1000000 or 4 + n * 4 + 1 > len(d):
        raise ValueError("bukan .mes Silky")
    k6 = 4 + n * 4
    f = _u32(d, 4) + k6
    v = _SK_AI6 if f + 5 <= len(d) and d[f] == 0x19 and _u32(d, f + 1) == 0 else _SK_PLUS
    if v["plus"]:
        sp = _u32(d, 4)
        kode = 8 + (n + sp) * 4
        if sp > 1000000 or kode > len(d):
            raise ValueError("kepala Silky tidak valid")
        le = [8 + i * 4 for i in range(n + sp)]
    else:
        kode, le = k6, [4 + i * 4 for i in range(n)]
    sig, esc = v["sig"], v["esc"]
    be, teks, tumpuk = [], [], []
    pos, msg, ruby = kode, -1, False
    while pos < len(d):
        at = pos
        op = d[pos]
        pos += 1
        ops = []
        for c in sig.get(op, ""):
            if c == "B":
                ops.append(d[pos])
                pos += 1
            elif c in "IA":
                if pos + 4 > len(d):
                    raise ValueError("instruksi terpotong")
                if c == "A":
                    be.append(pos)
                ops.append(int.from_bytes(d[pos:pos + 4], "big"))
                pos += 4
            else:
                e = d.find(b"\0", pos)
                if e < 0:
                    raise ValueError("string terpotong")
                ops.append((pos, e - pos))
                pos = e + 1
        if op in (0x0A, 0x0B):
            if msg < 0:
                msg = at
        elif op == esc:
            if ops and ops[0] == 1:
                ruby = True
        elif op == 0x00 and ruby:
            ruby = False
        elif op == 0x32 and at + 5 < len(d) and d[at + 5] == 0xFF:
            pass
        elif op in (0xFF, 0xFC, 0xFD):
            pass
        else:
            if msg >= 0:
                teks.append((msg, at - msg, "M"))
            msg, ruby = -1, False
        if op in (0x32, 0x33):
            if ops:
                tumpuk.append(ops[0])
        elif op == 0x34 and len(tumpuk) >= 2:
            a, b = tumpuk.pop(), tumpuk.pop()
            if isinstance(a, int) and isinstance(b, int):
                tumpuk.append(a + b)
        elif op == 0x18 and len(tumpuk) >= 3:
            fn, ex, nm = tumpuk.pop(), tumpuk.pop(), tumpuk.pop()
            if isinstance(fn, int) and isinstance(ex, int) and isinstance(nm, tuple) and (fn, ex) in v["sys"]:
                teks.append((nm[0] - 1, nm[1] + 2, "N"))
            tumpuk.clear()
        else:
            tumpuk.clear()
    if msg >= 0:
        teks.append((msg, len(d) - msg, "M"))
    teks.sort()
    return {"v": v, "kode": kode, "teks": teks, "le": le, "be": be}


def _sk_tampil(d, v, awal, ln):
    sig, esc = v["sig"], v["esc"]
    out, pos, akhir = [], awal, awal + ln
    while pos < akhir:
        op = d[pos]
        pos += 1
        s = e = None
        b = None
        for c in sig.get(op, ""):
            if c == "B":
                b = d[pos]
                pos += 1
            elif c in "IA":
                pos += 4
            else:
                e = d.find(b"\0", pos)
                s, pos = pos, e + 1
        if op in (0x33, 0x0B) or (op == 0x0A and not v["plus"]):
            if s is not None:
                out.append(d[s:e].decode(enc_vn(), "replace"))
        elif op == 0x0A and s is not None:                   # varian Plus: huruf 1 byte = hiragana tersamar
            raw, i = bytearray(), s
            while i < e:
                c = d[i]
                if 0x81 <= c <= 0x9F or 0xE0 <= c <= 0xEF:
                    raw += d[i:i + 2]
                    i += 2
                else:
                    w = (c + 0x829E) & 0xFFFF
                    raw += bytes([w >> 8, w & 0xFF])
                    i += 1
            out.append(raw.decode("cp932", "replace"))
        elif op == esc:
            out.append("\n" if b == 0 else "[" if b == 1 else "")
        elif op == 0x00:
            out.append("]")
    return "".join(out)


def _sk_kode(v, jenis, s):
    enc = lambda t: teks_sjis_aman(t).encode(enc_vn(), "replace")
    if jenis == "N":
        return bytes([0x33]) + enc(s.replace("\n", " ")) + b"\0"
    m, ruby, teks = bytearray(), False, False
    for c in s.replace("\r\n", "\n"):
        if c == "[" and not ruby:
            if teks:
                m.append(0)
                teks = False
            ruby = True
            m += bytes([v["esc"], 1, 0x0B])
        elif c == "]" and ruby:
            ruby = False
            m += b"\0\0"
        elif c == "\n" and not ruby:
            if teks:
                m.append(0)
                teks = False
            m += bytes([v["esc"], 0])
        else:
            if not ruby and not teks:
                teks = True
                m.append(0x0B)
            m += enc(c)
    if ruby:
        m += b"\0\0"
    if teks:
        m.append(0)
    return bytes(m)


def silky_tulis(d, ganti):
    """ganti {awal: teks_baru}"""
    u = silky_urai(d)
    rep = sorted((a, ln, _sk_kode(u["v"], j, ganti[a])) for a, ln, j in u["teks"] if a in ganti)
    out, cur, titik, geser = bytearray(), 0, [], 0
    for a, ln, nb in rep:
        out += d[cur:a] + nb
        cur = a + ln
        geser += len(nb) - ln
        titik.append((cur, geser))
    out += d[cur:]
    kunci = [t for t, _ in titik]

    def peta(x):
        i = bisect.bisect_right(kunci, x)
        return x + (titik[i - 1][1] if i else 0)
    k = u["kode"]
    for p in u["le"]:
        struct.pack_into("<I", out, peta(p), (peta(_u32(d, p) + k) - k) & 0xFFFFFFFF)
    for p in u["be"]:
        struct.pack_into(">I", out, peta(p), (peta(int.from_bytes(d[p:p + 4], "big") + k) - k) & 0xFFFFFFFF)
    return bytes(out)


def silky_arc_indeks(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        n = _u32(f.read(4), 0)
        if not 0 < n <= 100000:
            return None
        for nl in (0x20, 0x1E, 0x14):
            es = nl + 8
            if 4 + n * es > size:
                continue
            f.seek(4)
            idx = f.read(n * es)
            kunci = Counter(idx[i * es + nl - 1] for i in range(n)).most_common(1)[0][0]
            for ukuran_dulu in (True, False):
                out, ok = [], True
                for i in range(n):
                    nm = bytes(b ^ kunci for b in idx[i * es:i * es + nl]).split(b"\0")[0]
                    a, b = struct.unpack_from("<II", idx, i * es + nl)
                    sz, off = (a, b) if ukuran_dulu else (b, a)
                    if not nm or any(c < 0x20 or c > 0x7E for c in nm) or off < 4 + n * es or off + sz > size:
                        ok = False
                        break
                    out.append((nm.decode("ascii"), off, sz, 4 + i * es + nl, ukuran_dulu))
                if ok:
                    return out
    return None


def _sk_mes_ok(d):
    try:
        return any(j == "M" for _a, _l, j in silky_urai(d)["teks"])
    except Exception:
        return False


def silky_cek(d, isi):
    for f in isi:
        p = os.path.join(d, f)
        fl = f.lower()
        if fl.endswith(".arc") and os.path.isfile(p):
            ent = silky_arc_indeks(p)
            if ent:
                with open(p, "rb") as h:
                    for nm, o, s, _ip, _u in ent:
                        if nm.lower().endswith(".mes"):
                            h.seek(o)
                            if _sk_mes_ok(h.read(s)):
                                return True
    return False


def silky_sumber(pr):
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".arc") or os.path.abspath(p) in dibuat or not os.path.isfile(p):
            continue
        ent = silky_arc_indeks(p)
        if not ent or not any(e[0].lower().endswith(".mes") for e in ent):
            continue
        src = pr.cadangkan(p)
        with open(src, "rb") as h:
            for nm, o, s, _ip, _u in silky_arc_indeks(src):
                if nm.lower().endswith(".mes"):
                    h.seek(o)
                    d = h.read(s)
                    if _sk_mes_ok(d):
                        out.append((f"{f}/{nm}", p, src, nm, d))
    return out


def silky_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _p, _s, _n, d in silky_sumber(pr):
        u = silky_urai(d)
        nm_aktif = None
        for a, ln, j in u["teks"]:
            t = _sk_tampil(d, u["v"], a, ln)
            if not t.strip():
                continue
            if j == "N":
                nm_aktif = t
                if t not in nama_ada:
                    nama_ada[t] = entri("nama tokoh", f"nama:{t}", t, "nama")
                continue
            e = entri(rel, f"M{a:x}", t, "dialog")
            if nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def silky_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_SILKY, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, p, src, nm, d in silky_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        u = silky_urai(d)
        ganti = {}
        for a, ln, j in u["teks"]:
            t = _sk_tampil(d, u["v"], a, ln)
            if j == "N":
                baru = tl_nama.get(t)
            else:
                e = daftar.get(f"M{a:x}")
                baru = terjemahan_valid(e, KODE_SILKY, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is not None and baru != t:
                ganti[a] = baru
        if ganti:
            per_arc.setdefault((p, src), {})[nm] = silky_tulis(d, ganti)
    for (p, src), gt in per_arc.items():
        tmp = p + ".sementara"
        shutil.copyfile(src, tmp)
        with open(tmp, "r+b") as o:
            for nm, _off, _sz, ip, ukuran_dulu in silky_arc_indeks(src):
                if nm not in gt:
                    continue
                o.seek(0, 2)
                pos = o.tell()
                o.write(gt[nm])
                o.seek(ip)
                o.write(struct.pack("<II", *((len(gt[nm]), pos) if ukuran_dulu else (pos, len(gt[nm])))))
        os.replace(tmp, p)
        print(f"  {os.path.basename(p)}: {len(gt)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(g) for g in per_arc.values())


