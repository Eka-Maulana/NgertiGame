# Bagian dari penerjemah.py (vn_softpal). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- Softpal / PAL (SCRIPT.SRC + TEXT.DAT [+ POINT.DAT])
# SCRIPT.SRC "Sv20": instruksi u32 (0x0001xxxx) + operand u32 (tipe di 4 bit atas: 0 literal, 4 variabel,
# 8 argumen). Teks dirujuk lewat literal = alamat entri di TEXT.DAT ("$TEXT_LIST__", u32 jumlah, lalu
# u32 nomor + string NUL; isi sejak 0x10 dienkripsi: XOR 0x084DF873^0xFF987DEE + putar byte pertama).
# Pesan/nama/pilihan dikenali dengan melacak push ke stack sampai instruksi teks / syscall pilihan
# (riset format msg-tool & GARbro). Inject: string asli tetap di tempatnya; terjemahan DITAMBAHKAN di ujung
# TEXT.DAT dan hanya operand yang dilacak yang dialihkan -> skrip lain yang memakai string sama aman.
# Berkas lepas di folder game atau di dalam arsip .pac (klasik tanpa tanda / "PAC " Amuse Craft).
KODE_SOFTPAL = re.compile(tag_sudut(r"[^<>\n]{1,30}"))
_SP_X = 0x084DF873 ^ 0xFF987DEE
_SP_OP2 = set(range(1, 9)) | {0x0A} | set(range(0x0C, 0x14)) | {0x17, 0x1A, 0x1B, 0x1C}
_SP_OP1 = {0x09, 0x0B, 0x14, 0x1D, 0x1E, 0x1F, 0x20, 0x21}
_SP_PESAN = {0x88, 0x95, 0x96, 0x97, 0x98, 0x99}
_SP_PESAN_SYS = {0x20002, 0x2000F, 0x20010, 0x20011, 0x20012, 0x20013}


def _sp_rol(b, n):
    n &= 7
    return ((b << n) | (b >> (8 - n))) & 0xFF


def sp_dek(d, mulai=0x10):
    """Dekripsi blok sejak `mulai` (u32 per u32)."""
    b = bytearray(d)
    geser = 4
    for p in range(mulai, len(b) - 3, 4):
        b[p] = _sp_rol(b[p], geser)
        geser = (geser + 1) % 8
        struct.pack_into("<I", b, p, _u32(b, p) ^ _SP_X)
    return bytes(b)


def sp_enk(d, mulai=0x10):
    b = bytearray(d)
    geser = 4
    for p in range(mulai, len(b) - 3, 4):
        struct.pack_into("<I", b, p, _u32(b, p) ^ _SP_X)
        b[p] = _sp_rol(b[p], 8 - geser)
        geser = (geser + 1) % 8
    return bytes(b)


def sp_teks_buka(d):
    """TEXT.DAT -> (polos, terenkripsi?, {alamat: (nomor, bytes)})."""
    if len(d) < 0x10 or not d[1:12] == b"TEXT_LIST__":
        return None
    enk = len(d) >= 0x14 and _u32(d, 0x10) != 0
    polos = sp_dek(d) if enk else d
    ent, p = {}, 0x10
    while p + 4 <= len(polos):
        z = polos.find(b"\0", p + 4)
        if z < 0:
            break
        ent[p] = (_u32(polos, p), polos[p + 4:z])
        p = z + 1
    return polos, enk, ent


def sp_titik(d):
    """POINT.DAT -> daftar offset label (urutan nomor label 1..n)."""
    if not d or d[:16] not in (b"$POINT_LIST_****", b"_POINT_LIST_****"):
        return []
    enk = d[0] == 0x24 and len(d) >= 20 and _u32(d, 16) & 0xFF000000
    b = sp_dek(d, 16) if enk else d
    v = [_u32(b, p) + 0xC for p in range(16, len(b) - 3, 4)]
    v.reverse()
    return v


def sp_urai(src):
    if src[:4] != b"Sv20":
        return None
    ins, p = [], 0xC
    while p + 4 <= len(src):
        w = _u32(src, p)
        if w >> 16 != 1:
            raise ValueError(f"instruksi Softpal rusak di 0x{p:x}")
        op = w & 0xFFFF
        n = 2 if op in _SP_OP2 else 1 if op in _SP_OP1 else 0
        opr = [(p + 4 + 4 * k, _u32(src, p + 4 + 4 * k)) for k in range(n)]
        ins.append((p, op, opr))
        p += 4 + 4 * n
    return ins


def _sp_lit(o):
    return o[1] >> 28 == 0


def sp_lacak(src, label):
    """-> [(offset_operand, jenis)] jenis N=nama, M=pesan, P=pilihan; urutan skrip."""
    ins = sp_urai(src)
    if ins is None:
        return []

    def pesan(i):
        op, opr = i[1], i[2]
        return op in _SP_PESAN or (op == 0x17 and opr and opr[0][1] in _SP_PESAN_SYS)

    # lintasan 1: fungsi buatan game yang meneruskan argumen ke instruksi pesan / pilihan
    f_pesan, f_pilih = {}, {}
    cur, st, var, pil = None, [], {}, []
    for i in ins:
        op, opr = i[1], i[2]
        if pesan(i):
            if cur and len(st) >= 4:
                nm, ms = st[-2], st[-3]
                if nm[1] >> 28 == 8 and ms[1] >> 28 == 8:
                    f_pesan[cur[0]] = (cur[1], (nm[1] & 0xFFFFFFF) - 1, (ms[1] & 0xFFFFFFF) - 1)
                    cur = None
            st = []
        elif op == 0x17 and opr[0][1] == 0x60002:
            if st and st[-1][1] >> 28 == 8:
                pil.append((st[-1][1] & 0xFFFFFFF) - 1)
            st = []
            if pil and cur:
                f_pilih[cur[0]] = (cur[1], list(pil))
        elif op == 0x20:
            cur, st, var, pil = (i[0], opr[0][1] & 0xFFFFFFF), [], {}, []
        elif op == 0x18:
            cur, st, var, pil = None, [], {}, []
        elif op == 0x01:
            if opr[0][1] >> 28 == 4:
                r = opr[1]
                if r[1] >> 28 == 4:
                    r = var.get(r[1], r)
                var[opr[0][1]] = r
        elif op == 0x1F:
            x = opr[0]
            st.append(var.get(x[1], x) if x[1] >> 28 == 4 else x)
        else:
            st = []
    # lintasan 2: kumpulkan operand string
    out, st, var = [], [], {}
    for i in ins:
        op, opr = i[1], i[2]
        if pesan(i):
            if len(st) >= 4 and _sp_lit(st[-2]) and _sp_lit(st[-3]):
                out += [(st[-2][0], "N"), (st[-3][0], "M")]
            st = []
        elif op == 0x01:
            if opr[0][1] >> 28 == 4:
                r = opr[1]
                if r[1] >> 28 == 4:
                    r = var.get(r[1], r)
                var[opr[0][1]] = r
        elif op == 0x1F:
            x = opr[0]
            st.append(var.get(x[1], x) if x[1] >> 28 == 4 else x)
        elif op == 0x0B:
            t = opr[0]
            if _sp_lit(t) and 0 < (t[1] & 0xFFFFFFF) <= len(label):
                tuj = label[(t[1] & 0xFFFFFFF) - 1]
                if tuj in f_pilih:
                    n, idx = f_pilih[tuj]
                    if len(st) >= n:
                        args = st[len(st) - n:]
                        out += [(args[k][0], "P") for k in idx if _sp_lit(args[k])]
                elif tuj in f_pesan:
                    n, ki, km = f_pesan[tuj]
                    if len(st) >= n:
                        args = st[len(st) - n:]
                        if _sp_lit(args[ki]) and _sp_lit(args[km]):
                            out += [(args[ki][0], "N"), (args[km][0], "M")]
            st = []
        elif op == 0x17 and opr[0][1] == 0x60002 or op == 0x3A:
            if st and _sp_lit(st[-1]):
                out.append((st[-1][0], "P"))
            st = []
        elif op == 0x17 and opr[0][1] == 0x20014:
            if len(st) >= 3 and _sp_lit(st[-2]) and _sp_lit(st[-3]):
                out += [(st[-2][0], "N"), (st[-3][0], "M")]
            st = []
        else:
            st = []
    return out


def _sp_dec(b):
    return b.decode(enc_vn(), "replace").replace("<br>", "\n")


def sp_pac_indeks(path):
    """-> [(nama, offset, ukuran, posisi_field_ukuran)] atau None."""
    try:
        uk_f = os.path.getsize(path)
        with open(path, "rb") as h:
            k = h.read(12)
            amuse = k[:4] == b"PAC "
            n = _u32(k, 8 if amuse else 0)
            if not 0 < n < 500000:
                return None
            for io_, nl in (((0x804, 0x20),) if amuse else ((0x3FE, 0x20), (0x3FE, 0x10))):
                es = nl + 8
                if io_ + n * es > uk_f:
                    continue
                h.seek(io_)
                idx = h.read(n * es)
                akhir = io_ + n * es
                rapat = _u32(idx, nl + 4) == akhir        # arsip asli: data pertama tepat sesudah indeks
                out = []
                for i in range(n):
                    o = i * es
                    nm = idx[o:o + nl].split(b"\0")[0].decode("cp932", "replace")
                    s, off = struct.unpack_from("<II", idx, o + nl)
                    # arsip hasil Inject: data yang diganti pindah ke akhir file, jadi semua letak & nama diperiksa
                    if off + s > uk_f or not nm or (not rapat and (off < akhir or not re.fullmatch(r"[^\x00-\x1f\ufffd]+\.\w{1,4}", nm))):
                        out = None
                        break
                    out.append((nm, off, s, io_ + o + nl))
                if out:
                    return out
    except (OSError, struct.error):
        pass
    return None


def sp_cek(d, isi):
    low = {f.lower(): f for f in isi}
    if "script.src" in low and "text.dat" in low:
        return True
    for f in isi:
        if f.lower().endswith(".pac"):
            ent = sp_pac_indeks(os.path.join(d, f))
            if ent and {"script.src", "text.dat"} <= {e[0].lower() for e in ent}:
                return True
    return False


def sp_sumber(pr):
    """-> list sumber: dict(rel, wadah(None=lepas)/path pac, src_pac, file{nama: (path|None, data)})."""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    low = {f.lower(): f for f in os.listdir(pr.root)}
    if "script.src" in low and "text.dat" in low:
        fl = {}
        for k in ("script.src", "text.dat", "point.dat"):
            if k in low:
                p = os.path.join(pr.root, low[k])
                fl[k] = (p, _baca(pr.cadangkan(p), "rb"))
        out.append({"rel": "SCRIPT.SRC", "pac": None, "file": fl})
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".pac") or os.path.abspath(p) in dibuat:
            continue
        ent = sp_pac_indeks(p)
        if not ent or not {"script.src", "text.dat"} <= {e[0].lower() for e in ent}:
            continue
        src = pr.cadangkan(p)
        fl = {}
        with open(src, "rb") as h:
            for nm, off, s, pos in sp_pac_indeks(src):
                if nm.lower() in ("script.src", "text.dat", "point.dat"):
                    h.seek(off)
                    fl[nm.lower()] = (pos, h.read(s))
        out.append({"rel": f"{f}/SCRIPT.SRC", "pac": p, "src": src, "file": fl})
    return out


class SpTerkunci(ValueError):
    """Daftar teks tetap acak sesudah sandi bawaan mesin dibuka: dienkripsi lagi oleh pembuat game."""


def _sp_siapkan(s):
    src = s["file"]["script.src"][1]
    tx = sp_teks_buka(s["file"]["text.dat"][1])
    if not tx:
        raise ValueError("TEXT.DAT tidak dikenali")
    if tampak_acak(tx[0][0x14:0x4014]):
        raise SpTerkunci("TEXT.DAT")
    label = sp_titik(s["file"].get("point.dat", (None, b""))[1])
    return src, tx, sp_lacak(src, label)


def sp_ekstrak(pr):
    entries, nama_ada = [], {}
    for s in sp_sumber(pr):
        try:
            src, (_pl, _e, ent), lok = _sp_siapkan(s)
        except SpTerkunci:
            catat_tak_terbaca(pr, s["rel"].replace("SCRIPT.SRC", "TEXT.DAT"), "terkunci", "isinya acak: dienkripsi pembuat game", "semua dialog")
            continue
        except Exception as ex:
            lewati_berkas(pr, s["rel"], ex)
            continue
        nm_aktif = None
        for off, j in lok:
            a = _u32(src, off)
            if a not in ent:
                continue
            t = _sp_dec(ent[a][1])
            if j == "N":
                nm_aktif = t.strip() or None
                if nm_aktif and nm_aktif not in nama_ada:
                    nama_ada[nm_aktif] = entri("nama tokoh", f"nama:{nm_aktif}", nm_aktif, "nama")
                continue
            if not t.strip():
                continue
            e = entri(s["rel"], f"{j}{off:x}", t, "pilihan" if j == "P" else "dialog")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = s["rel"]
            entries.append(e)
    return entries + list(nama_ada.values())


def sp_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_SOFTPAL, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    n = 0
    for s in sp_sumber(pr):
        daftar = per_file.get(s["rel"], {})
        if not daftar and not tl_nama:
            continue
        try:
            src, (polos, enk, ent), lok = _sp_siapkan(s)
        except Exception:
            continue
        src2 = bytearray(src)
        tambah = bytearray()
        nomor = _u32(polos, 12)
        cache = {}
        for off, j in lok:
            a = _u32(src, off)
            if a not in ent:
                continue
            t = _sp_dec(ent[a][1])
            if j == "N":
                baru = tl_nama.get(t.strip())
            else:
                e = daftar.get(f"{j}{off:x}")
                baru = terjemahan_valid(e, KODE_SOFTPAL, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is None or baru == t:
                continue
            if baru not in cache:
                cache[baru] = len(polos) + len(tambah)
                tambah += struct.pack("<I", nomor) + teks_sjis_aman(baru.replace("\n", "<br>")).encode(enc_vn(), "replace") + b"\0"
                nomor += 1
            struct.pack_into("<I", src2, off, (_u32(src, off) & 0xF0000000) | cache[baru])
        if not cache:
            continue
        tx = bytearray(polos + tambah)
        struct.pack_into("<I", tx, 12, nomor)
        tx = sp_enk(bytes(tx)) if enk else bytes(tx)
        baru_f = {"script.src": bytes(src2), "text.dat": tx}
        if s["pac"] is None:
            for k, d in baru_f.items():
                tulis_atomik(s["file"][k][0], d)
        else:
            tmp = s["pac"] + ".sementara"
            shutil.copyfile(s["src"], tmp)
            with open(tmp, "r+b") as o:
                for k, d in baru_f.items():
                    o.seek(0, 2)
                    pos = o.tell()
                    o.write(d)
                    o.seek(s["file"][k][0])
                    o.write(struct.pack("<II", len(d), pos))
            os.replace(tmp, s["pac"])
        n += 1
        print(f"  {s['rel']}: {len(cache)} string baru ditambahkan ke TEXT.DAT (asli aman di _asli/).")
    return n

