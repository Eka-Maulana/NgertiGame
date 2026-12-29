# Bagian dari penerjemah.py (vn_age_eushully). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- AGE / Eushully (SYS4 .BIN di dalam .ALF)
# Skrip "SYS4": kepala 0x3C byte (3 tabel alamat: jumlah + alamat), instruksi u32 + operand (tipe u32, nilai u32).
# Alamat = (offset - 0x3C) / 4. String: operand tipe 2 -> kolam string di ujung kode (byte XOR 0xFF, NUL,
# rata 4 byte). Pesan = rangkaian Print(0, str) / PrintNewline / PrintFurigana -> satu kalimat; nama langsung =
# Print(2, str); nama tokoh global di CHINIT.BIN (MovString). Tabel jumlah operand & operand alamat mengikuti
# riset VNTranslationTools (MIT, (c) arcusmaximus). Inject: grup pesan dirakit ulang, kolam string dibangun ulang,
# semua alamat (lompatan, panggilan, tabel alamat, array) dihitung ulang. Arsip .ALF: data baru ditambahkan di ujung,
# indeks SYS4INI/SYS5INI.BIN diperbarui (LZSS literal).
KODE_AGE = re.compile(r"\[[^\[\]/\n]+/[^\[\]/\n]+\]")
_AGE_TABEL = (
    "1:0 2:0 3:1 4:2 5:0 6:2 7:1 8:1 9:0 a:2 b:11 c:0 d:4 e:12 f:1 10:4 11:9 12:1 13:4 14:0 15:5 16:2 17:2 1e:8 "
    "1f:12 20:6 21:2 22:2 23:2 24:2 25:3 26:4 27:4 28:4 2a:4 2b:5 2c:5 2d:12 2e:5 2f:4 30:5 31:4 32:10 33:6 34:12 "
    "35:11 36:3 37:11 38:12 50:3 51:3 52:3 53:3 54:3 55:2 56:3 57:3 58:3 59:3 5a:3 5b:3 5c:3 5d:3 5e:3 5f:3 60:2 "
    "61:3 62:3 63:2 64:2 65:2 66:3 67:3 68:3 69:3 6a:3 6b:3 6c:2 6d:0 6e:2 6f:1 70:5 71:1 72:1 73:10 74:1 75:1 76:1 "
    "77:1 78:1 79:3 7a:3 7b:2 7c:0 7d:2 7e:1 7f:1 80:1 81:1 82:5 83:3 84:1 85:0 86:1 87:0 88:1 89:4 8a:6 8b:1 8c:1 "
    "8d:2 8e:1 8f:1 90:7 91:1 92:2 93:0 94:0 95:2 96:0 97:5 a0:3 a1:0 a2:2 a3:2 aa:2 ab:2 ac:9 ad:0 ae:0 af:0 b0:1 "
    "b1:1 b2:2 b3:0 b4:2 b5:1 b6:1 b7:1 b8:0 b9:1 ba:1 bb:1 bc:1 bd:1 be:1 bf:1 c0:1 c1:0 c2:2 c3:1 c4:1 c5:2 c6:2 "
    "c7:2 c8:1 c9:0 ca:0 cb:1 cc:2 cd:0 ce:3 cf:0 d0:1 d1:0 d2:1 d3:0 d4:4 d5:1 d6:6 d7:1 d8:2 d9:0 da:6 fa:0 fb:2 "
    "fc:0 fd:2 fe:1 ff:0 100:0 101:0 102:3 103:1 104:0 105:1 106:1 107:2 108:1 109:2 10a:2 10b:2 10c:2 10d:1 10e:2 "
    "10f:1 12c:5 12d:7 12e:8 12f:4 130:1 131:1 132:1 133:2 134:3 135:2 136:2 137:1 138:2 139:3 13a:6 13b:7 13c:1 "
    "13d:3 13e:2 13f:3 140:4 141:1 142:1 143:0 144:2 145:1 146:1 147:6 148:1 149:1 14a:7 14b:1 14c:2 14d:6 190:2 "
    "191:2 192:2 193:3 194:3 195:3 196:3 197:1 198:3 199:0 19a:1 19b:0 19c:0 19d:2 19e:2 19f:2 1a0:9 1a1:2 1a2:1 "
    "1a3:1 1a4:2 1a5:1 1a6:2 1a7:1 1a8:0 1a9:1 1aa:1 1ab:2 1ac:3 1ad:0 1ae:3 1af:3 1b0:3 1b1:1 1b2:1 1b3:0 1b4:0 "
    "1b5:1 1b6:1 1b7:1 1b8:2 1b9:2 1ba:2 1bb:1 1bc:0 1bd:1 1be:2 1bf:0 1c0:1 1c1:3 1c2:2 1c3:2 1c4:1 1c5:4 1c6:2 "
    "1c7:1 1c8:2 1c9:3 1ca:1 1cb:1 1cc:1 1cd:2 1ce:1 1cf:1 1d0:3 1d1:5 1d2:2 1d3:5 1d4:4 1d5:0 1d6:2 1d7:2 1d8:3 "
    "1d9:2 1f4:0 1f5:0 1f6:0 1f7:2 1f8:4 1f9:3 1fa:1 1fb:8 1fc:1 1fd:4 1fe:5 1ff:4 200:1 201:1 202:5 203:4 204:4 "
    "205:6 206:7 207:8 208:3 209:5 20a:1 20b:7 20c:0 20d:1 20e:0 20f:3 210:1 211:1 212:2 213:3 214:2 215:2 216:2 "
    "217:4 218:4 219:4 21a:4 21b:1 21c:0 21d:2 21e:6 21f:7 220:6 221:4 222:2 223:8 224:0 225:2 226:5 227:6 228:5 "
    "229:5 22a:3 22b:4 22c:3 22d:5 22e:6 22f:5 230:1 231:4 232:4 233:5 234:5 235:5 236:4 237:2 238:1 239:6 23a:2 "
    "23b:7 23c:0 23d:0 23e:2 23f:2 240:4 241:5 242:2 243:0 244:0 245:2 246:2 247:1 248:1 249:3 24a:3 24d:12 24e:1 "
    "24f:10 250:10 251:12 252:1 253:2 254:5 256:5 257:5 258:2 259:0 25a:1 25b:1 25c:8 25d:3 25e:5 25f:4 260:4 261:1 "
    "2bc:11 2bd:1 2be:1 2bf:3 2c0:3 2c1:1 2c2:6 2c3:2 2c4:0 2c5:2 2c6:2 2c7:4 2c8:4 2c9:3 2cc:1 2cd:1 2ce:1 2cf:1 "
    "2d0:3 2d1:3 2d2:3 2d3:3 2d5:2 2d7:2 2d8:3 2d9:2 2da:8 2db:1 2dc:1 2dd:2 2de:2 2df:3 2e0:3 2e1:3 2e2:3 2e3:3 "
    "2e4:3 2e5:1 2e6:2 2e7:2 2e8:1 2e9:1 2ea:1 2eb:1 2ec:2 2ee:1 2ef:11 2f0:9 2f1:7 2f2:6 2f3:6 2f4:3 2f5:4 2f6:1 "
    "2f7:1 2f8:2 2f9:7 2fa:1 2fb:1 2fc:5 2fd:6 2fe:1 2ff:2 300:3 301:1 302:2 303:3 304:0 305:0 306:1 307:1 308:1 "
    "30a:2 320:10 321:3 322:4 323:5 324:0 325:2 326:4 327:1 328:3 329:2 32a:1 32b:0 32c:6 32d:2 32e:11 32f:1 330:2 "
    "332:4 334:1 335:4 337:4 33b:4 33d:3 33e:5 33f:3 340:1 341:2 342:1 344:2 345:3 349:4 34d:6 34e:4 352:3 "
)
_AGE_N = {int(a, 16): int(b) for a, b in (x.split(":") for x in "".join(_AGE_TABEL).split())}
_AGE_ALAMAT = {0x64: (1,), 0x7B: (0, 1), 0x8C: (0,), 0x8D: (1,), 0x8F: (0,), 0x90: (4, 5, 6), 0x92: (1,), 0x95: (1,),
               0xA0: (1, 2), 0xA2: (1,), 0xA3: (1,), 0xCC: (1,), 0xCE: (1, 2), 0xD4: (2,), 0xD5: (0,), 0xD6: (4,),
               0xFB: (1,), 0x102: (2,)}
_AGE_GANTI = {b"\xf0\x40": b"\x81\x63", b"\xf0\x41": b"\x81\x5c", b"\xf0\x42": b"\x81\x5c", b"\xf0\x43": b"\x81\x5c"}


def _age_off(a):
    return 0x3C + 4 * a


def age_baca(d):
    """-> dict(ins[(off, op, [(tipe, nilai, pos_nilai)])], kolam=(awal, akhir), tabel[(pos_jumlah, off, n)]) atau None."""
    if len(d) < 0x3C or d[:4] != b"SYS4" or _u32(d, 0x20) != 0x1C:
        return None
    tabel = []
    for k in range(3):
        n, a = struct.unpack_from("<Ii", d, 0x24 + 8 * k)
        tabel.append((0x24 + 8 * k, _age_off(a) if a >= 0 else -1, n))
    batas = tabel[0][1] if tabel[0][1] > 0 else len(d)
    ins, p, s_min, arr = [], 0x3C, batas, []
    while p < min(batas, s_min):
        op = _u32(d, p)
        if op not in _AGE_N:
            raise ValueError(f"opcode AGE tak dikenal 0x{op:x} di 0x{p:x}")
        n = _AGE_N[op]
        opr = [(_u32(d, p + 4 + 8 * k), struct.unpack_from("<i", d, p + 8 + 8 * k)[0], p + 8 + 8 * k) for k in range(n)]
        for k, (t, v, _q) in enumerate(opr):
            if t == 2 and v >= 0:
                s_min = min(s_min, _age_off(v))
            elif op == 0x64 and k == 1 and v >= 0:
                arr.append(_age_off(v))
        ins.append((p, op, opr))
        p += 4 + 8 * n
    akhir = min([batas] + [a for a in arr if a >= s_min])
    return {"d": d, "ins": ins, "kolam": (p, akhir), "tabel": tabel}


def age_str(d, a):
    o = _age_off(a)
    z = o
    while z < len(d) and d[z] != 0xFF:
        z += 1
    b = bytes(c ^ 0xFF for c in d[o:z])
    for k, v in _AGE_GANTI.items():
        b = b.replace(k, v)
    return b.decode(enc_vn(), "replace")


def _age_cocok(o, t, v):
    return o[0] == t and o[1] == v


def age_teks(m):
    """-> [(kunci, jenis, teks, [indeks instruksi])]; jenis M=pesan, N=nama langsung, C=nama CHINIT, L=lainnya."""
    d, ins = m["d"], m["ins"]
    out, i = [], 0
    while i < len(ins):
        off, op, opr = ins[i]
        if (op == 0x6E and opr and _age_cocok(opr[0], 0, 0)) or op in (0x6F, 0x196):
            j, teks = i, ""
            while j < len(ins):
                _o, op2, o2 = ins[j]
                if op2 == 0x6E and o2 and _age_cocok(o2[0], 0, 0) and o2[1][0] == 2:
                    teks += age_str(d, o2[1][1])
                elif op2 == 0x6F:
                    teks += "\n"
                elif op2 == 0x196 and len(o2) >= 3 and o2[1][0] == 2 and o2[2][0] == 2:
                    teks += f"[{age_str(d, o2[1][1])}/{age_str(d, o2[2][1])}]"
                else:
                    break
                j += 1
            if j == i:
                j = i + 1
            if teks.strip("\n"):
                out.append((f"M{off:x}", "M", teks, list(range(i, j))))
            i = j
            continue
        if op == 0x6E and len(opr) >= 2 and _age_cocok(opr[0], 0, 2) and opr[1][0] == 2:
            out.append((f"N{off:x}", "N", age_str(d, opr[1][1]), [i]))
        elif op == 0x192 and len(opr) >= 2 and opr[0][0] == 5 and opr[1][0] == 2:
            out.append((f"C{off:x}", "C", age_str(d, opr[1][1]), [i]))
        else:
            for k, (t, v, _q) in enumerate(opr):
                if t == 2 and v >= 0:
                    s = age_str(d, v)
                    if (JP.search(s) and not aset_jp(s) and not re.search(r"[\\/:.]|_[A-Za-z0-9]", s)) or (not JP.search(s) and teks_sumber_vn(s)):
                        out.append((f"L{off:x}:{k}", "L", s, [i]))
        i += 1
    return out


def _age_rakit(op, opr):
    return struct.pack("<I", op) + b"".join(struct.pack("<Ii", t, v) for t, v in opr)


def age_tulis(m, ganti):
    """ganti: {kunci: teks_baru} (kunci dari age_teks) -> skrip baru."""
    d, ins = m["d"], m["ins"]
    kolam0, kolam1 = m["kolam"]
    teks = {k: (j, t, idx) for k, j, t, idx in age_teks(m)}
    pengganti, hapus = {}, set()
    for k, baru in ganti.items():
        if k not in teks:
            continue
        j, _t, idx = teks[k]
        if j == "M":
            seq = []
            for b, ln in enumerate(baru.split("\n")):
                if b:
                    seq.append((0x6F, [(0, 0)]))
                pos = 0
                for r in re.finditer(r"\[([^\[\]/]+)/([^\[\]/]+)\]", ln):
                    if pos < r.start():
                        seq.append((0x6E, [(0, 0), (2, ln[pos:r.start()])]))
                    seq.append((0x196, [(0, 0), (2, r.group(1)), (2, r.group(2))]))
                    pos = r.end()
                if pos < len(ln):
                    seq.append((0x6E, [(0, 0), (2, ln[pos:])]))
            pengganti[idx[0]] = seq
            hapus.update(idx[1:])
        else:
            i0 = idx[0]
            _o, op, opr = ins[i0]
            cur = pengganti.get(i0) or [(op, [(t, age_str(d, v) if t == 2 and v >= 0 else v) for t, v, _q in opr])]
            kk = int(k.split(":")[1]) if j == "L" else 1
            cur[0][1][kk] = (2, baru)
            pengganti[i0] = cur
    # rakit kode baru
    out = bytearray(d[:0x3C])
    peta, str_pos, alamat_pos = {}, [], []
    for i, (off, op, opr) in enumerate(ins):
        peta[off] = len(out)
        if i in hapus:
            continue
        if i in pengganti:
            for op2, o2 in pengganti[i]:
                p0 = len(out)
                out += struct.pack("<I", op2)
                for k, (t, v) in enumerate(o2):
                    out += struct.pack("<I", t)
                    if t == 2:
                        str_pos.append((len(out), v if isinstance(v, str) else age_str(d, v)))
                        out += b"\0\0\0\0"
                    else:
                        out += struct.pack("<i", v)
                        if k in _AGE_ALAMAT.get(op2, ()) and v >= 0:
                            alamat_pos.append((len(out) - 4, v))
            continue
        out += d[off:off + 4 + 8 * len(opr)]
        for k, (t, v, q) in enumerate(opr):
            pos = peta[off] + (q - off)
            if t == 2 and v >= 0:
                str_pos.append((pos, age_str(d, v)))
            elif (k in _AGE_ALAMAT.get(op, ()) or (op == 0x64 and k == 1)) and v >= 0:
                alamat_pos.append((pos, v))
    peta[kolam0] = len(out)
    # kolam string baru
    kolam_baru, rel = bytearray(), {}
    for pos, s in str_pos:
        if s not in rel:
            b = teks_sjis_aman(s).encode(enc_vn(), "replace") + b"\0"
            b += b"\0" * (-len(b) % 4)
            rel[s] = len(kolam_baru) // 4
            kolam_baru += bytes(c ^ 0xFF for c in b)
    dasar = (len(out) - 0x3C) // 4
    for pos, s in str_pos:
        struct.pack_into("<i", out, pos, dasar + rel[s])
    out += kolam_baru
    geser = len(out) - kolam1
    ekor0 = len(out)
    out += d[kolam1:]

    def pindah(a):
        o = _age_off(a)
        if o >= kolam1:
            return (o + geser - 0x3C) // 4
        if o in peta:
            return (peta[o] - 0x3C) // 4
        raise ValueError(f"alamat AGE ke tengah instruksi/kolam (0x{o:x})")
    for pos, v in alamat_pos:
        struct.pack_into("<i", out, pos, pindah(v))
    for pj, o, n in m["tabel"]:
        a = struct.unpack_from("<i", d, pj + 4)[0]
        if a >= 0:
            struct.pack_into("<i", out, pj + 4, pindah(a))
        if o >= kolam1:
            for k in range(n):
                q = o + 4 * k
                v = struct.unpack_from("<i", d, q)[0]
                if v >= 0:
                    struct.pack_into("<i", out, q + geser, pindah(v))
    return bytes(out)


# ----- arsip ALF + indeks SYS4INI.BIN / SYS5INI.BIN
def _age_lzss(d, off, n):
    h = pakai_inti("age_lzss", d, off, n)
    return h if h is not None else _age_lzss_py(d, off, n)


def _age_lzss_py(d, off, n):
    out = bytearray()
    fr = bytearray(0x1000)
    fp = 0xFEE
    i, akhir = off, min(len(d), off + n)
    while i < akhir:
        c = d[i]
        i += 1
        for b in range(8):
            if i >= akhir:
                break
            if c >> b & 1:
                v = d[i]
                i += 1
                out.append(v)
                fr[fp & 0xFFF] = v
                fp += 1
            else:
                if i + 2 > akhir:
                    break
                lo, hi = d[i], d[i + 1]
                i += 2
                o, ln = lo | (hi & 0xF0) << 4, (hi & 0xF) + 3
                for k in range(ln):
                    v = fr[(o + k) & 0xFFF]
                    out.append(v)
                    fr[fp & 0xFFF] = v
                    fp += 1
    return bytes(out)


def _age_lzss_literal(d):
    out = bytearray()
    for i in range(0, len(d), 8):
        blk = d[i:i + 8]
        out.append((1 << len(blk)) - 1)
        out += blk
    return bytes(out)


def age_indeks(path):
    """-> (kepala_off, isi_indeks, arsip[], rekaman[(nama, id_arsip, off, ukuran, pos_rekaman)]) atau None."""
    try:
        d = _baca(path, "rb")
    except OSError:
        return None
    t = d[1:4]
    if d[:1] != b"S" or t not in (b"4IC", b"5IC", b"3IC", b"4AC", b"5AC"):
        return None
    ho = 0x114 if t in (b"4AC", b"5AC") else 0x134
    if len(d) < ho + 4:
        return None
    idx = _age_lzss(d, ho + 4, _u32(d, ho))
    try:
        na = _u32(idx, 0)
        arsip = [idx[4 + i * 0x100:4 + (i + 1) * 0x100].split(b"\0")[0].decode("cp932", "replace") for i in range(na)]
        p = 4 + na * 0x100
        fc = _u32(idx, p)
        p += 4
        rek = []
        for i in range(fc):
            r = p + i * 0x50
            nm = idx[r:r + 0x40].split(b"\0")[0].decode("cp932", "replace")
            aid, _no, off, uk = struct.unpack_from("<iiII", idx, r + 0x40)
            rek.append((nm, aid, off, uk, r))
    except (struct.error, IndexError):
        return None
    return ho, d, idx, arsip, rek


def age_cek(d, isi):
    low = {f.lower() for f in isi}
    if ({"sys4ini.bin", "sys5ini.bin"} & low) and any(f.endswith(".alf") for f in low):
        return True
    for f in isi:
        if f.lower().endswith(".bin") and f.lower() not in ("sys4ini.bin", "sys5ini.bin"):
            try:
                with open(os.path.join(d, f), "rb") as h:
                    if h.read(4) == b"SYS4":
                        return True
            except OSError:
                pass
    return False


def age_sumber(pr):
    """-> [(rel, jenis('lepas'|'alf'), path, path_bersih, nama, data)] + info indeks."""
    out = []
    low = {f.lower(): f for f in os.listdir(pr.root)}
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if f.lower().endswith(".bin") and f.lower() not in ("sys4ini.bin", "sys5ini.bin") and os.path.isfile(p):
            with open(p, "rb") as h:
                if h.read(4) != b"SYS4":
                    continue
            src = pr.cadangkan(p)
            out.append((f, "lepas", p, src, f, _baca(src, "rb")))
    nm_idx = low.get("sys5ini.bin") or low.get("sys4ini.bin")
    if nm_idx:
        pi = os.path.join(pr.root, nm_idx)
        r = age_indeks(pr.cadangkan(pi))
        if r:
            _ho, _d, _idx, arsip, rek = r
            buka = {}
            for nm, aid, off, uk, _r in rek:
                if nm == "@" or not nm.lower().endswith(".bin") or not 0 <= aid < len(arsip):
                    continue
                an = low.get(arsip[aid].lower())
                if not an:
                    continue
                pa = os.path.join(pr.root, an)
                if pa not in buka:
                    buka[pa] = pr.cadangkan(pa)
                with open(buka[pa], "rb") as h:
                    h.seek(off)
                    b = h.read(uk)
                if b[:4] == b"SYS4":
                    out.append((f"{an}/{nm}", "alf", pa, buka[pa], nm, b))
    return out


def age_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _j, _p, _s, _n, d in age_sumber(pr):
        try:
            m = age_baca(d)
        except (ValueError, struct.error, IndexError) as ex:
            lewati_berkas(pr, rel, ex, data=d)
            continue
        if not m:
            continue
        nm_aktif = None
        chinit = rel.lower().endswith("chinit.bin")
        for k, j, t, _idx in age_teks(m):
            if j == "C" and not chinit:
                j = "L"
            if j in ("N", "C"):
                nm_aktif = t.strip() or None
                if nm_aktif and nm_aktif not in nama_ada and HURUF.search(nm_aktif):
                    nama_ada[nm_aktif] = entri("nama tokoh", f"nama:{nm_aktif}", nm_aktif, "nama")
                continue
            if not t.strip() or not teks_sumber_vn(t):
                continue
            e = entri(rel, k, t.strip("\n"), "dialog" if j == "M" else "lainnya")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def age_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_AGE, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_alf, n = {}, 0
    for rel, jenis, p, src, nm, d in age_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        try:
            m = age_baca(d)
        except (ValueError, struct.error, IndexError):
            continue
        if not m:
            continue
        ganti = {}
        chinit = rel.lower().endswith("chinit.bin")
        for k, j, t, _idx in age_teks(m):
            if j == "C" and not chinit:
                j = "L"
            if j in ("N", "C"):
                baru = tl_nama.get(t.strip())
            else:
                e = daftar.get(k)
                baru = terjemahan_valid(e, KODE_AGE, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
                    baru = baru.replace("\r", "")
            if baru is not None and baru != t:
                ganti[k] = baru
        if not ganti:
            continue
        try:
            data = age_tulis(m, ganti)
        except (ValueError, struct.error, IndexError) as ex:
            print(f"[SKIP] {rel}: {ex}")
            continue
        if jenis == "lepas":
            tulis_atomik(p, data)
            n += 1
        else:
            per_alf.setdefault((p, src), {})[nm] = data
    if per_alf:
        low = {f.lower(): f for f in os.listdir(pr.root)}
        pi = os.path.join(pr.root, low.get("sys5ini.bin") or low.get("sys4ini.bin"))
        ho, dk, idx, arsip, rek = age_indeks(pr.cadangkan(pi))
        idx = bytearray(idx)
        for (p, src), baru in per_alf.items():
            aid = [i for i, a in enumerate(arsip) if a.lower() == os.path.basename(p).lower()]
            tmp = p + ".sementara"
            shutil.copyfile(src, tmp)
            with open(tmp, "r+b") as o:
                for nm, a, _off, _uk, r in rek:
                    if a in aid and nm in baru:
                        o.seek(0, 2)
                        pos = o.tell()
                        o.write(baru[nm])
                        struct.pack_into("<II", idx, r + 0x48, pos, len(baru[nm]))
            os.replace(tmp, p)
            n += len(baru)
            print(f"  {os.path.basename(p)}: {len(baru)} skrip diperbarui (asli aman di _asli/).")
        pk = _age_lzss_literal(bytes(idx))
        tulis_atomik(pi, dk[:ho] + struct.pack("<I", len(pk)) + pk)
        print(f"  {os.path.basename(pi)}: indeks diperbarui.")
    return n

