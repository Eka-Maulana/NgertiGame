# Bagian dari penerjemah.py (vn_majiro). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- Majiro (.mjo lepas atau di dalam scenario.arc)
# .mjo: "MajiroObjV1.000"/"MajiroObjX1.000" (X = bytecode di-XOR tabel CRC-32 sebagai 1024 byte),
# u32 main, u32 jumlah baris, u32 jumlah fungsi, (u32 hash, u32 offset) x n, u32 ukuran bytecode, bytecode.
# Instruksi: opcode u16 + operand menurut tabel encoding (riset format majiro-py, MIT). Teks = opcode 0x840,
# string = 0x801; lompatan relatif akhir instruksi (j), switch relatif akhir tiap kasus. Teks ditulis ulang,
# semua lompatan, switch, tabel fungsi dan main dihitung ulang.
# Arsip "MajiroArcV1/2/3.000": dibangun ulang (urutan, hash & nama tetap; offset/ukuran baru).
KODE_MAJIRO = re.compile(r"\[[^\[\]/\n]+/[^\[\]/\n]+\]")


def _mj_tabel_crc():
    out = bytearray()
    for n in range(256):
        c = n
        for _ in range(8):
            c = (c >> 1) ^ 0xEDB88320 if c & 1 else c >> 1
        out += struct.pack("<I", c)
    return bytes(out)


_MJ_KUNCI = _mj_tabel_crc()
_MJ_ENC = {0x800: "i", 0x801: "s", 0x802: "fho", 0x803: "r", 0x80F: "h0a", 0x810: "h0a", 0x829: "t", 0x82B: "",
           0x82F: "", 0x834: "ha", 0x835: "ha", 0x836: "t", 0x837: "fho", 0x83A: "l", 0x83E: "", 0x83F: "",
           0x840: "s", 0x841: "", 0x842: "s", 0x844: "", 0x846: "", 0x850: "c"}
for _o in (0x82C, 0x82D, 0x82E, 0x830, 0x831, 0x832, 0x833, 0x838, 0x839, 0x83B, 0x83C, 0x83D, 0x843, 0x845, 0x847):
    _MJ_ENC[_o] = "j"
_MJ_UK = {"i": 4, "r": 4, "f": 2, "h": 4, "o": 2, "0": 4, "a": 2, "j": 4, "l": 2}


def mj_xor(b):
    k = _MJ_KUNCI
    return bytes(x ^ k[i & 0x3FF] for i, x in enumerate(b))


def mj_baca(d):
    """-> dict(sig, main, baris, fungsi[(hash, off)], kode, ins[(off, op, ukuran, info)]) atau None."""
    if len(d) < 32 or d[:15] not in (b"MajiroObjV1.000", b"MajiroObjX1.000"):
        return None
    main, baris, nf = struct.unpack_from("<III", d, 16)
    p = 28
    fungsi = [struct.unpack_from("<II", d, p + i * 8) for i in range(nf)]
    p += nf * 8
    uk = _u32(d, p)
    kode = d[p + 4:p + 4 + uk]
    if len(kode) != uk:
        return None
    if d[:15] == b"MajiroObjX1.000":
        kode = mj_xor(kode)
    ins, i = [], 0
    while i < uk:
        op = struct.unpack_from("<H", kode, i)[0]
        if 0x100 <= op <= 0x1A9:
            enc = ""
        elif 0x1B0 <= op <= 0x327:
            enc = "fho"
        elif op in _MJ_ENC:
            enc = _MJ_ENC[op]
        else:
            raise ValueError(f"opcode Majiro tak dikenal 0x{op:x} di 0x{i:x}")
        q = i + 2
        info = {}
        for c in enc:
            if c in ("s", "t"):
                n = struct.unpack_from("<H", kode, q)[0]
                if c == "s":
                    info["s"] = (q + 2, n)
                q += 2 + n
            elif c == "c":
                n = struct.unpack_from("<H", kode, q)[0]
                info["c"] = [struct.unpack_from("<i", kode, q + 2 + k * 4)[0] for k in range(n)]
                q += 2 + 4 * n
            else:
                if c == "j":
                    info["j"] = (q, struct.unpack_from("<i", kode, q)[0])
                elif c == "h":
                    info["h"] = _u32(kode, q)
                elif c == "a":
                    info["a"] = struct.unpack_from("<H", kode, q)[0]
                q += _MJ_UK[c]
        ins.append((i, op, q - i, info))
        i = q
    if i != uk:
        raise ValueError("bytecode Majiro terpotong")
    return {"sig": d[:16], "main": main, "baris": baris, "fungsi": fungsi, "kode": kode, "ins": ins,
            "_op": {o: op for o, op, _u, _i in ins}}


_MJ_RUBY = 0x3198FD01
_MJ_PILIH = {0x0A7A489C: "s1", 0x57F252DB: "s2", 0x4B22CC66: "menu", (-0x18D260AE) & 0xFFFFFFFF: "1",
             (-0x105BC443) & 0xFFFFFFFF: "1"}


def _mj_str(m, info):
    a, n = info["s"]
    return m["kode"][a:a + n].rstrip(b"\0").decode(enc_vn(), "replace")


def mj_teks(m):
    """-> [(off_awal, [offset instruksi grup], jenis, teks)]; jenis T = pesan (gabungan text/ctrl n/ruby),
    P = pilihan (ldstr argumen syscall pilihan / kotak pesan)."""
    ins = m["ins"]
    out, i, n = [], 0, len(ins)
    ldstr = []

    def ruby_di(k):
        return (k + 2 < n and ins[k][1] == 0x801 and ins[k + 1][1] == 0x801 and ins[k + 2][1] == 0x810
                and ins[k + 2][3].get("h") == _MJ_RUBY)

    while i < n:
        off, op, _uk, info = ins[i]
        if op == 0x840 or ruby_di(i):
            grp, teks, j = [], "", i
            while j < n:
                o2, op2, _u2, in2 = ins[j]
                if op2 == 0x840:
                    teks += _mj_str(m, in2)
                elif op2 in (0x841, 0x83A):
                    pass
                elif op2 == 0x842 and _mj_str(m, in2) == "n":
                    teks += "\n"
                elif ruby_di(j):
                    teks += f"[{_mj_str(m, ins[j][3])}/{_mj_str(m, ins[j + 1][3])}]"
                    grp += [ins[j][0], ins[j + 1][0]]
                    j += 2
                    o2 = ins[j][0]
                else:
                    break
                grp.append(o2)
                j += 1
            while grp and ins_op(m, grp[-1]) == 0x83A:     # penanda baris di ujung grup tetap dipakai
                grp.pop()
            if teks.strip():
                out.append((grp[0], grp, "T", teks.strip("\n")))
            ldstr = []
            i = j if j > i else i + 1
            continue
        if op == 0x801:
            ldstr.append((off, _mj_str(m, info)))
        elif op in (0x80F, 0x810, 0x834, 0x835) and info.get("h") in _MJ_PILIH:
            jenis, na = _MJ_PILIH[info["h"]], info.get("a", 0)
            if jenis == "s1":
                pil = ldstr[len(ldstr) - na:] if na <= len(ldstr) else []
            elif jenis == "s2":
                pil = ldstr[max(0, len(ldstr) - na):len(ldstr) - 2] if na >= 2 and na <= len(ldstr) else []
            elif jenis == "menu":
                pil = ldstr[len(ldstr) - na // 2:] if na // 2 <= len(ldstr) else []
            else:
                pil = ldstr[-1:]
            for o, t in pil:
                if HURUF.search(t) and not aset_jp(t):          # argumen perintah pilihan: selalu tampil ke pemain
                    out.append((o, [o], "P", t))
            ldstr = []
        elif op != 0x800:
            ldstr = []
        i += 1
    return out


def ins_op(m, off):
    return m["_op"].get(off)


def _mj_ins(op, *args):
    b = struct.pack("<H", op)
    for a in args:
        if isinstance(a, str):
            s = teks_sjis_aman(a).encode(enc_vn(), "replace") + b"\0"
            b += struct.pack("<H", len(s)) + s
        else:
            b += a
    return b


def mj_rakit_pesan(teks):
    """Teks (baris dipisah \\n, ruby [dasar/baca]) -> rangkaian instruksi text/proc/ctrl n/ruby."""
    out = b""
    baris = teks.split("\n")
    for k, ln in enumerate(baris):
        pos = 0
        for r in re.finditer(r"\[([^\[\]/]+)/([^\[\]/]+)\]", ln):
            if pos < r.start():
                out += _mj_ins(0x840, ln[pos:r.start()]) + _mj_ins(0x841)
            out += _mj_ins(0x801, r.group(1)) + _mj_ins(0x801, r.group(2))
            out += _mj_ins(0x810, struct.pack("<III", _MJ_RUBY, 0, 0)[:8] + struct.pack("<H", 2))
            pos = r.end()
        if pos < len(ln):
            out += _mj_ins(0x840, ln[pos:]) + _mj_ins(0x841)
        if k < len(baris) - 1:
            out += _mj_ins(0x842, "n")
    return out


def mj_tulis(m, ganti):
    """ganti: {off_awal: (daftar_offset_grup, bytes_instruksi_baru)} -> file .mjo baru."""
    kode = m["kode"]
    hapus = {}
    for o0, (grp, b) in ganti.items():
        for o in grp:
            hapus[o] = o0
    baru = bytearray()
    peta = {}
    baris_hilang = 0
    for off, op, uk, info in m["ins"]:
        peta[off] = len(baru)
        if off in ganti:
            baru += ganti[off][1]
        elif off in hapus:
            if op == 0x83A:
                baris_hilang += 1
        else:
            baru += kode[off:off + uk]
    peta[len(kode)] = len(baru)
    # lompatan / switch: hanya instruksi yang disalin apa adanya (operand di posisi sama)
    for off, op, uk, info in m["ins"]:
        if off in hapus:
            continue
        no = peta[off]
        akhir_baru = no + uk
        if "j" in info:
            tujuan = peta.get(off + uk + info["j"][1])
            if tujuan is None:
                raise ValueError(f"lompatan Majiro ke tengah instruksi (0x{off:x})")
            struct.pack_into("<i", baru, akhir_baru - 4, tujuan - akhir_baru)
        if "c" in info:
            for k, rel in enumerate(info["c"]):
                tujuan = peta.get(off + 8 + 4 * k + rel)
                if tujuan is None:
                    raise ValueError(f"switch Majiro ke tengah instruksi (0x{off:x})")
                struct.pack_into("<i", baru, no + 4 + 4 * k, tujuan - (no + 8 + 4 * k))
    fungsi = [(h, peta[o]) for h, o in m["fungsi"]]
    kode2 = bytes(baru)
    if m["sig"].startswith(b"MajiroObjX"):
        kode2 = mj_xor(kode2)
    out = bytearray(m["sig"]) + struct.pack("<III", peta[m["main"]], max(0, m["baris"] - baris_hilang), len(fungsi))
    for h, o in fungsi:
        out += struct.pack("<II", h, o)
    return bytes(out + struct.pack("<I", len(kode2)) + kode2)


def mj_arc_indeks(path):
    """-> (versi, [(nama_bytes, hash_bytes, offset, ukuran)], ukuran_kepala) atau None."""
    try:
        with open(path, "rb") as h:
            k = h.read(0x1C)
            if len(k) < 0x1C or not k.startswith(b"MajiroArcV") or k[11:15] != b".000":
                return None
            ver = k[10] - 0x30
            if ver not in (1, 2, 3):
                return None
            n, o_nama, o_data = struct.unpack_from("<III", k, 16)
            es = 4 * (ver + 1)
            ts = (n + (1 if ver == 1 else 0)) * es
            if not 0 < n < 500000 or 0x1C + ts != o_nama or o_data < o_nama:
                return None
            tb = h.read(ts)
            nm = h.read(o_data - o_nama)
    except OSError:
        return None
    hs = 4 if ver < 3 else 8
    out, p = [], 0
    for i in range(n):
        z = nm.find(b"\0", p)
        if z < 0:
            return None
        off = _u32(tb, i * es + hs)
        uk = (_u32(tb, (i + 1) * es + hs) - off) if ver == 1 else _u32(tb, i * es + hs + 4)
        out.append((nm[p:z], tb[i * es:i * es + hs], off, uk))
        p = z + 1
    return ver, out, nm


def mj_arc_tulis(src, dst, ver, ent, nm_blok, baru):
    """Bangun ulang arsip Majiro: baru = {nama_bytes: data}."""
    n = len(ent)
    es = 4 * (ver + 1)
    ts = (n + (1 if ver == 1 else 0)) * es
    o_nama = 0x1C + ts
    o_data = o_nama + len(nm_blok)
    tb = bytearray(ts)
    with open(src, "rb") as h, open(dst, "wb") as o:
        o.write(b"MajiroArcV%d.000\0" % ver + struct.pack("<III", n, o_nama, o_data))
        o.write(bytes(ts) + nm_blok)
        pos = o_data
        for i, (nm, hs, off, uk) in enumerate(ent):
            if nm in baru:
                d = baru[nm]
            else:
                h.seek(off)
                d = h.read(uk)
            o.write(d)
            tb[i * es:i * es + len(hs)] = hs
            struct.pack_into("<I", tb, i * es + len(hs), pos)
            if ver > 1:
                struct.pack_into("<I", tb, i * es + len(hs) + 4, len(d))
            pos += len(d)
        if ver == 1:
            struct.pack_into("<I", tb, n * es + 4, pos)
        o.seek(0x1C)
        o.write(tb)


def mj_cek(d, isi):
    for f in isi:
        fl = f.lower()
        p = os.path.join(d, f)
        if fl.endswith(".arc") and mj_arc_indeks(p):
            r = mj_arc_indeks(p)
            if any(e[0].lower().endswith(b".mjo") for e in r[1]):
                return True
        if fl.endswith(".mjo"):
            try:
                with open(p, "rb") as h:
                    if h.read(9) == b"MajiroObj":
                        return True
            except OSError:
                pass
    return False


def mj_sumber(pr):
    """-> [(rel, path, path_bersih, nama_entri(None=lepas), data_mjo)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if os.path.abspath(p) in dibuat or not os.path.isfile(p):
            continue
        fl = f.lower()
        try:
            if fl.endswith(".mjo"):
                src = pr.cadangkan(p)
                out.append((f, p, src, None, _baca(src, "rb")))
            elif fl.endswith(".arc"):
                r = mj_arc_indeks(p)
                if not r or not any(e[0].lower().endswith(b".mjo") for e in r[1]):
                    continue
                src = pr.cadangkan(p)
                _v, ent, _nb = mj_arc_indeks(src)
                with open(src, "rb") as h:
                    for nm, _hs, off, uk in ent:
                        if nm.lower().endswith(b".mjo"):
                            h.seek(off)
                            out.append((f"{f}/{nm.decode('cp932', 'replace')}", p, src, nm, h.read(uk)))
        except Exception as ex:
            lewati_berkas(pr, f, ex, "skrip di arsip itu")
    return out


def _mj_pisah_nama(t):
    m = re.match(r"【([^【】\n]{1,30})】(.*)$", t, re.S)
    return (m.group(1), m.group(2)) if m else pisah_nama_ucapan(t)


def mj_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _p, _s, _n, d in mj_sumber(pr):
        try:
            m = mj_baca(d)
        except (ValueError, struct.error, IndexError) as ex:
            lewati_berkas(pr, rel, ex, data=d)
            continue
        if not m:
            continue
        for off, _grp, j, t in mj_teks(m):
            nm, isi = _mj_pisah_nama(t) if j == "T" else (None, t)
            if nm and nm not in nama_ada:
                nama_ada[nm] = entri("nama tokoh", f"nama:{nm}", nm, "nama")
            if not isi.strip():
                continue
            e = entri(rel, f"{j}{off:x}", isi, "dialog" if j == "T" else "pilihan")
            if nm:
                e["pembicara"] = nm
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def mj_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_MAJIRO, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc, n = {}, 0
    for rel, p, src, nm_e, d in mj_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        try:
            m = mj_baca(d)
        except (ValueError, struct.error, IndexError):
            continue
        if not m:
            continue
        ganti = {}
        for off, grp, j, t in mj_teks(m):
            nm, isi = _mj_pisah_nama(t) if j == "T" else (None, t)
            e = daftar.get(f"{j}{off:x}")
            baru = terjemahan_valid(e, KODE_MAJIRO, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
            if baru is None and not (nm and nm in tl_nama):
                continue
            isi2 = (isi if baru is None else baru).replace("\r", "")
            if j == "P":
                ganti[off] = (grp, _mj_ins(0x801, isi2.replace("\n", " ")))
                continue
            if nm:
                nm2 = tl_nama.get(nm, nm)
                isi2 = (f"【{nm2}】" if t.startswith("【") else nm2) + isi2
            if isi2 != t:
                ganti[off] = (grp, mj_rakit_pesan(isi2))
        if not ganti:
            continue
        try:
            data = mj_tulis(m, ganti)
        except (ValueError, struct.error, IndexError) as ex:
            print(f"[SKIP] {rel}: {ex}")
            continue
        if nm_e is None:
            tulis_atomik(p, data)
            n += 1
        else:
            per_arc.setdefault((p, src), {})[nm_e] = data
    for (p, src), baru in per_arc.items():
        ver, ent, nb = mj_arc_indeks(src)
        tmp = p + ".sementara"
        mj_arc_tulis(src, tmp, ver, ent, nb, baru)
        os.replace(tmp, p)
        n += len(baru)
        print(f"  {os.path.basename(p)}: {len(baru)} skrip diperbarui (arsip dibangun ulang; asli aman di _asli/).")
    return n

