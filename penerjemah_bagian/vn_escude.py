# Bagian dari penerjemah.py (vn_escude). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- Escu:de (ESCR1_00 di dalam *.bin "ESC-ARC2")
# Skrip: "ESCR1_00", u32 n, u32 offset[n], u32 ukuran VM, VM, u32 ?, n string NUL. Kode merujuk string lewat
# NOMOR -> panjang bebas. Byte 0xA0.. dipakai game sebagai glif (　。「」、…をぁ…ん゛゜). "<r>" = baris baru.
# Arsip: indeks u32 di-XOR aliran kunci; isi "acp" = LZW (9..24 bit, MSB). Inject: data baru (LZW literal)
# ditambahkan di ujung arsip, entri indeks dienkripsi ulang dengan aliran kunci yang sama.
KODE_ESCUDE = re.compile(tag_sudut(r"[^<>\n]{1,20}"))
_ESC_KANA = "！？　。「」、…をぁぃぅぇぉゃゅょっーあいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわん゛゜"
_ESC_MAJU = {0xA0 + i - 2: _ESC_KANA[i] for i in range(2, len(_ESC_KANA))}
_ESC_BALIK = {v: k for k, v in _ESC_MAJU.items()}


def esc_dek(b):
    if enc_vn() != "cp932":                         # tanda baca satu byte hanya dipakai rilis Jepang
        return b.decode(enc_vn(), "replace").replace("<r>", "\n")
    out, i = [], 0
    while i < len(b):
        v = b[i]
        if (0x81 <= v <= 0x9F or 0xE0 <= v <= 0xFC) and i + 1 < len(b):
            out.append(b[i:i + 2].decode(enc_vn(), "replace"))
            i += 2
        else:
            out.append(_ESC_MAJU.get(v) or b[i:i + 1].decode(enc_vn(), "replace"))
            i += 1
    return "".join(out).replace("<r>", "\n")


def esc_enk(s):
    s = teks_sjis_aman(s.replace("\r\n", "\n").replace("\n", "<r>"))
    if enc_vn() != "cp932":
        return s.encode(enc_vn(), "replace")
    return b"".join(bytes([_ESC_BALIK[c]]) if c in _ESC_BALIK else c.encode(enc_vn(), "replace") for c in s)


def esc_urai(d):
    if d[:8] != b"ESCR1_00":
        return None
    n = _u32(d, 8)
    p = 12 + 4 * n
    vm = _u32(d, p)
    p += 4
    kepala = d[p:p + vm + 4]
    p += vm + 4
    st = []
    for _ in range(n):
        z = d.index(b"\0", p)
        st.append(d[p:z])
        p = z + 1
    return kepala, st


def esc_tulis(kepala, st):
    out = bytearray(b"ESCR1_00" + struct.pack("<I", len(st)))
    o = 0
    for s in st:
        out += struct.pack("<I", o)
        o += len(s) + 1
    out += struct.pack("<I", len(kepala) - 4) + kepala
    for s in st:
        out += s + b"\0"
    return bytes(out)


def _esc_layak(s):
    return teks_sumber_vn(s) and not aset_jp(s) and not re.search(r"[A-Za-z0-9_]+[\\/][A-Za-z0-9_]|\.[A-Za-z0-9]{2,4}$", s)


class _EscKunci:
    def __init__(self, k):
        self.k = k & 0xFFFFFFFF

    def lanjut(self):
        k = self.k ^ 0x65AC9365
        k ^= ((((k >> 1) ^ k) >> 3) ^ ((((k << 1) & 0xFFFFFFFF) ^ k) << 3)) & 0xFFFFFFFF
        self.k = k & 0xFFFFFFFF
        return self.k


def esc_arc_indeks(path):
    """-> [(nama, off, ukuran, pos_off_di_indeks, kunci_off, kunci_ukuran)] atau None."""
    try:
        with open(path, "rb") as h:
            k = h.read(0x14)
            if k[:8] != b"ESC-ARC2":
                return None
            ks = _EscKunci(_u32(k, 8))
            n = _u32(k, 0xC) ^ ks.lanjut()
            if not 0 < n < 500000:
                return None
            ks.lanjut()
            h.seek(0x14)
            tb = h.read(12 * n)
            dasar = 0x14 + 12 * n
            h.seek(dasar)
            nb = h.read(1 << 20)
            out = []
            for i in range(n):
                no = _u32(tb, 12 * i) ^ ks.lanjut()
                k_off = ks.lanjut()
                off = _u32(tb, 12 * i + 4) ^ k_off
                k_uk = ks.lanjut()
                uk = _u32(tb, 12 * i + 8) ^ k_uk
                if no >= len(nb):
                    return None
                nm = nb[no:nb.index(b"\0", no)].decode("cp932", "replace").replace("\\", "/")
                out.append((nm, off, uk, 0x14 + 12 * i + 4, k_off, k_uk))
            return out
    except (OSError, ValueError, struct.error):
        return None


def esc_lzw_buka(d):
    if d[:3] != b"acp":
        return d
    h = pakai_inti("esc_lzw_buka", d) if len(d) >= 8 else None
    return h if h is not None else _esc_lzw_buka_py(d)


def _esc_lzw_buka_py(d):
    uk = int.from_bytes(d[4:8], "big")
    out = bytearray()
    bit = 64
    kamus = []
    lebar = 9
    total = len(d) * 8

    def ambil(n):
        nonlocal bit
        if bit + n > total:
            raise ValueError("data LZW habis")
        v = 0
        for _ in range(n):
            v = v << 1 | (d[bit >> 3] >> (7 - (bit & 7)) & 1)
            bit += 1
        return v
    while len(out) < uk:
        t = ambil(lebar)
        if t == 0x100:
            break
        if t == 0x101:
            lebar += 1
            continue
        if t == 0x102:
            lebar, kamus = 9, []
            continue
        kamus.append(len(out))
        if t < 0x100:
            out.append(t)
        else:
            t -= 0x103
            if t < 0 or t + 1 >= len(kamus):
                raise ValueError("token LZW rusak")
            s = kamus[t]
            n = min(uk - len(out), kamus[t + 1] - s + 1)
            for k in range(n):
                out.append(out[s + k])
    return bytes(out)


def esc_lzw_literal(d):
    bits, nb, out = 0, 0, bytearray()

    def taruh(v):
        nonlocal bits, nb
        bits = (bits << 9) | v
        nb += 9
        while nb >= 8:
            out.append((bits >> (nb - 8)) & 0xFF)
            nb -= 8
        bits &= (1 << nb) - 1
    for i, c in enumerate(d):
        if i and i % 0x4000 == 0:
            taruh(0x102)
        taruh(c)
    taruh(0x100)
    if nb:
        out.append((bits << (8 - nb)) & 0xFF)
    return b"acp\0" + len(d).to_bytes(4, "big") + bytes(out)


def esc_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".bin"):
            ent = esc_arc_indeks(os.path.join(d, f))
            if ent and any(e[0].lower().endswith(".bin") for e in ent):
                return True
    return False


def esc_sumber(pr):
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".bin") or os.path.abspath(p) in dibuat:
            continue
        if not esc_arc_indeks(p):
            continue
        src = pr.cadangkan(p)
        with open(src, "rb") as h:
            for nm, off, uk, *_ in esc_arc_indeks(src):
                h.seek(off)
                try:
                    b = esc_lzw_buka(h.read(uk))
                except ValueError:
                    continue
                if b[:8] == b"ESCR1_00":
                    out.append((f"{f}/{nm}", p, src, nm, b))
    return out


def esc_ekstrak(pr):
    entries = []
    for rel, _p, _s, _n, d in esc_sumber(pr):
        try:
            r = esc_urai(d)
        except (ValueError, struct.error, IndexError) as ex:
            lewati_berkas(pr, rel, ex, data=d)
            continue
        if not r:
            continue
        teks = [esc_dek(b) for b in r[1]]
        nama = nama_sebelum_dialog(list(enumerate(teks)))
        for i, t in enumerate(teks):
            if _esc_layak(t) or i in nama:
                e = entri(rel, f"S{i}", t, "dialog")
                e["grup"] = rel
                entries.append(e)
    return entries


def esc_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, p, src, nm, d in esc_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        kepala, st = esc_urai(d)
        ubah = 0
        for i, b in enumerate(st):
            e = daftar.get(f"S{i}")
            baru = terjemahan_valid(e, KODE_ESCUDE, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
                if baru != esc_dek(b):
                    st[i] = esc_enk(baru)
                    ubah += 1
        if ubah:
            per_arc.setdefault((p, src), {})[nm] = esc_lzw_literal(esc_tulis(kepala, st))
    for (p, src), baru in per_arc.items():
        tmp = p + ".sementara"
        shutil.copyfile(src, tmp)
        with open(tmp, "r+b") as o:
            for nm, _off, _uk, pos, k_off, k_uk in esc_arc_indeks(src):
                if nm in baru:
                    o.seek(0, 2)
                    at = o.tell()
                    o.write(baru[nm])
                    o.seek(pos)
                    o.write(struct.pack("<II", at ^ k_off, len(baru[nm]) ^ k_uk))
        os.replace(tmp, p)
        print(f"  {os.path.basename(p)}: {len(baru)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(b) for b in per_arc.values())


