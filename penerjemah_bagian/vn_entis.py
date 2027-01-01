# Bagian dari penerjemah.py (vn_entis). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- EntisGLS / Cotopha (.csx lepas)
# "Entis\x1a" + "Cotopha Image file"; rekaman [id 8 byte][u64 panjang][isi]. String tampilan ada di seksi
# "conststr" (u32 n; tiap entri u32 panjang + UTF-16LE + u32 jumlah rujukan + rujukan). Kode memakai NOMOR
# string -> panjang bebas; hanya seksi conststr yang ditulis ulang.
KODE_ENTIS = re.compile(r"\\[A-Za-z]|" + tag_sudut(r"[^<>\n]{1,20}"))


def csx_rekaman(d):
    if d[:5] != b"Entis" or d[5] != 0x1A or d[0x10:0x22] != b"Cotopha Image file":
        return None
    out, p = [], 0x40
    while p + 16 <= len(d):
        if d[p:p + 8] == b"\0" * 8:
            break
        ln = struct.unpack_from("<Q", d, p + 8)[0]
        if p + 16 + ln > len(d):
            return None
        out.append((d[p:p + 8].rstrip(b"\0 ").decode("latin-1"), p, p + 16, ln))
        p += 16 + ln
    return out


def csx_string(d, r):
    _id, _p, b, ln = r
    n = _u32(d, b)
    q, st = b + 4, []
    for _ in range(n):
        k = _u32(d, q)
        s = d[q + 4:q + 4 + 2 * k].decode("utf-16-le", "replace")
        q += 4 + 2 * k
        rc = _u32(d, q)
        st.append([s, d[q:q + 4 + 4 * rc]])
        q += 4 + 4 * rc
    return st


def _csx_layak(s):
    return teks_sumber_vn(s) and not aset_jp(s) and not re.search(r"[A-Za-z0-9_]+[\\/][A-Za-z0-9_]|\.[A-Za-z0-9]{2,4}$", s)


def csx_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".csx"):
            try:
                with open(os.path.join(d, f), "rb") as h:
                    if h.read(6) == b"Entis\x1a":
                        return True
            except OSError:
                pass
    return False


def csx_sumber(pr):
    out = []
    for root, dirs, files in os.walk(pr.root):
        if os.path.relpath(root, pr.root).count(os.sep) >= 2 or "_asli" in root or "_kerja" in root:
            dirs[:] = []
            continue
        for f in sorted(files):
            if f.lower().endswith(".csx"):
                p = os.path.join(root, f)
                src = pr.cadangkan(p)
                d = _baca(src, "rb")
                rk = csx_rekaman(d)
                if rk and any(r[0] == "conststr" for r in rk):
                    out.append((os.path.relpath(p, pr.root).replace(os.sep, "/"), p, d, rk))
    return out


def csx_ekstrak(pr):
    entries = []
    for rel, _p, d, rk in csx_sumber(pr):
        r = next(r for r in rk if r[0] == "conststr")
        st = csx_string(d, r)
        nama = nama_sebelum_dialog([(i, x[0]) for i, x in enumerate(st)])
        for i, (s, _ref) in enumerate(st):
            if _csx_layak(s) or i in nama:
                e = entri(rel, f"S{i}", s, "dialog")
                e["grup"] = rel
                entries.append(e)
    return entries


def csx_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    n = 0
    for rel, p, d, rk in csx_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        r = next(r for r in rk if r[0] == "conststr")
        st, ubah = csx_string(d, r), 0
        for i, it in enumerate(st):
            e = daftar.get(f"S{i}")
            baru = terjemahan_valid(e, KODE_ENTIS, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
                if baru != it[0]:
                    it[0] = baru
                    ubah += 1
        if not ubah:
            continue
        isi = bytearray(struct.pack("<I", len(st)))
        for s, ref in st:
            b = s.encode("utf-16-le")
            isi += struct.pack("<I", len(b) // 2) + b + ref
        _id, pos, b0, ln = r
        tulis_atomik(p, d[:pos + 8] + struct.pack("<Q", len(isi)) + isi + d[b0 + ln:])
        n += 1
    return n


