# Bagian dari penerjemah.py (vn_yaneurao). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- Yaneurao Itufuru (.scd "SCR\0")
# Arsip: kepala 0x10, indeks 16 byte/entri (nama[12] + offset relatif), seluruh isi setelah kepala XOR 0xA5;
# ukuran = selisih offset -> arsip dibangun ulang. Skrip tanpa kepala: instruksi u16; teks = 0x02 (diakhiri
# "\n") dan 0x1E, diikuti u16 panjang + string NUL. Hanya panjang string yang ditulis ulang.
KODE_ITUFURU = re.compile(r"\\[A-Za-z]")


def itu_indeks(path):
    try:
        uk_f = os.path.getsize(path)
        with open(path, "rb") as h:
            k = h.read(0x10)
            if k[:4] != b"SCR\0":
                return None
            n, pertama = _u32(k, 4), _u32(k, 8)
            if not 0 < n < 500000 or pertama < 0x10 + 16 * n or pertama > uk_f:
                return None
            idx = bytes(c ^ 0xA5 for c in h.read(16 * n))
    except OSError:
        return None
    nm = [idx[16 * i:16 * i + 12].split(b"\0")[0].decode("cp932", "replace") for i in range(n)]
    of = [_u32(idx, 16 * i + 12) for i in range(n)]
    out = []
    for i in range(n):
        nx = of[i + 1] if i + 1 < n else uk_f - pertama
        if nx < of[i]:
            return None
        out.append((nm[i], pertama + of[i], nx - of[i], idx[16 * i:16 * i + 12]))
    return k, out


def itu_pindai(d):
    """-> [(op, pos_panjang, panjang)] untuk instruksi teks 0x02 / 0x1E."""
    out, pos = [], 0
    while pos + 1 < len(d):
        op = d[pos] | d[pos + 1] << 8
        pos += 2
        if op in (0x02, 0x1E, 0x01, 0x13, 0x27) and pos + 2 <= len(d):
            lp = pos
            ln = d[pos] | d[pos + 1] << 8
            z = d.find(b"\0", pos + 2)
            if z < 0 or z - (pos + 2) + 1 != ln or ln < 3 or (op == 0x02 and d[z - 1] != 0x0A):
                pos = lp
                continue
            pos = z + 1
            if op in (0x02, 0x1E):
                out.append((op, lp, ln))
    return out


def itu_cek(d, isi):
    return any(f.lower().endswith(".scd") and itu_indeks(os.path.join(d, f)) for f in isi)


def itu_sumber(pr):
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".scd") or os.path.abspath(p) in dibuat or not itu_indeks(p):
            continue
        src = pr.cadangkan(p)
        _k, ent = itu_indeks(src)
        with open(src, "rb") as h:
            for nm, off, uk, _raw in ent:
                h.seek(off)
                b = bytes(c ^ 0xA5 for c in h.read(uk))
                if itu_pindai(b):
                    out.append((f"{f}/{nm}", p, src, nm, b))
    return out


def itu_ekstrak(pr):
    entries = []
    for rel, _p, _s, _n, d in itu_sumber(pr):
        for op, lp, ln in itu_pindai(d):
            t = d[lp + 2:lp + 1 + ln].decode(enc_vn(), "replace")
            if t.strip() and teks_sumber_vn(t):
                e = entri(rel, f"S{lp:x}", t.rstrip("\n"), "dialog")
                e["grup"] = rel
                entries.append(e)
    return entries


def itu_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, p, src, nm, d in itu_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        out, lama, ubah = bytearray(), 0, 0
        for op, lp, ln in itu_pindai(d):
            e = daftar.get(f"S{lp:x}")
            baru = terjemahan_valid(e, KODE_ITUFURU, lap) if e else None
            if baru is None:
                continue
            lap.dipakai += 1
            if op == 0x02:
                baru = baru.rstrip("\n") + "\n"
            b = teks_sjis_aman(baru).encode(enc_vn(), "replace")
            if len(b) + 1 > 0xFFFF or b == d[lp + 2:lp + 1 + ln]:
                continue
            out += d[lama:lp] + struct.pack("<H", len(b) + 1) + b + b"\0"
            lama = lp + 2 + ln
            ubah += 1
        if ubah:
            out += d[lama:]
            per_arc.setdefault((p, src), {})[nm] = bytes(out)
    for (p, src), baru in per_arc.items():
        k, ent = itu_indeks(src)
        n = len(ent)
        pertama = _u32(k, 8)
        idx, data, o = bytearray(), bytearray(), 0
        with open(src, "rb") as h:
            for nm, off, uk, raw in ent:
                if nm in baru:
                    b = bytes(c ^ 0xA5 for c in baru[nm])
                else:
                    h.seek(off)
                    b = h.read(uk)
                idx += raw + struct.pack("<I", o)
                data += b
                o += len(b)
            h.seek(0x10 + 16 * n)
            sela = h.read(pertama - 0x10 - 16 * n)
        tulis_atomik(p, k + bytes(c ^ 0xA5 for c in idx) + sela + data)
        print(f"  {os.path.basename(p)}: {len(baru)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(b) for b in per_arc.values())


