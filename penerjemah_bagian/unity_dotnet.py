# Bagian dari penerjemah.py (unity_dotnet). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# UNITY MONO: TEKS DI KODE C# (heap #US di Assembly-CSharp.dll)
# ==========================================================
# String yang ditulis langsung di kode C# ("Start Game", "セーブ") disimpan di heap #US (user string) di metadata
# .NET dan dipakai lewat instruksi IL ldstr dengan token 0x70<offset>. Murni Python, mengikuti ECMA-335.
#
# Inject:
#  - terjemahan yang tidak lebih panjang dari asli ditulis di tempat (sisanya diisi spasi), file lain tidak bergeser;
#  - terjemahan yang lebih panjang ditaruh di "blok baru di ujung": seluruh metadata disalin ke ujung section
#    terakhir dengan heap #US yang diperpanjang (string lama tetap di offset yang sama), lalu setiap ldstr yang
#    menunjuk string itu di badan method diarahkan ke offset baru. Bila ada badan method yang tidak bisa dibaca
#    dengan pasti, mode ini tidak dipakai dan terjemahan yang lebih panjang dilewati dengan alasan.
MONO_GRUP = "Teks di kode (Mono)"
REL_KODE_MONO = "kode_mono.json"


class DotNetPE:
    """Struktur PE + metadata CLI yang diperlukan untuk #US dan badan method."""

    def __init__(self, data):
        self.d = data = bytes(data)
        if data[:2] != b"MZ":
            raise ValueError("bukan file PE (.dll)")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\0\0":
            raise ValueError("tanda PE tidak ada")
        self.n_sek = struct.unpack_from("<H", data, pe + 6)[0]
        opt_ukuran = struct.unpack_from("<H", data, pe + 20)[0]
        self.opt = pe + 24
        magic = struct.unpack_from("<H", data, self.opt)[0]
        dd = self.opt + (96 if magic == 0x10B else 112 if magic == 0x20B else -1)
        if dd < self.opt:
            raise ValueError("optional header PE tidak dikenal")
        self.sek_off = self.opt + opt_ukuran
        self.sek = []
        for i in range(self.n_sek):
            o = self.sek_off + 40 * i
            vsize, va, rsize, rptr = struct.unpack_from("<IIII", data, o + 8)
            self.sek.append([o, va, vsize, rptr, rsize])
        self.file_align = struct.unpack_from("<I", data, self.opt + 36)[0] or 0x200
        self.sek_align = struct.unpack_from("<I", data, self.opt + 32)[0] or 0x2000
        cli_rva, cli_size = struct.unpack_from("<II", data, dd + 14 * 8)
        if not cli_rva:
            raise ValueError("bukan assembly .NET (tanpa header CLI)")
        self.cli = self.off(cli_rva)
        self.md_rva_pos = self.cli + 8
        self.md_rva, self.md_size = struct.unpack_from("<II", data, self.md_rva_pos)
        self.md = self.off(self.md_rva)
        if data[self.md:self.md + 4] != b"BSJB":
            raise ValueError("metadata .NET (BSJB) tidak ditemukan")
        vlen = struct.unpack_from("<I", data, self.md + 12)[0]
        p = self.md + 16 + vlen + 2
        n = struct.unpack_from("<H", data, p)[0]
        p += 2
        self.stream = {}
        for _ in range(n):
            so, ss = struct.unpack_from("<II", data, p)
            akhir = data.index(b"\0", p + 8)
            nama = data[p + 8:akhir].decode("ascii", "replace")
            self.stream[nama] = [p, so, ss]          # posisi header, offset relatif metadata, ukuran
            p = (akhir + 4) & ~3
        if "#US" not in self.stream:
            self.stream["#US"] = [None, 0, 0]

    def off(self, rva):
        for _, va, vsize, rptr, rsize in self.sek:
            if va <= rva < va + max(vsize, rsize):
                return rva - va + rptr
        raise ValueError(f"RVA {rva:#x} di luar section")

    def heap(self, nama):
        _, so, ss = self.stream.get(nama, [None, 0, 0])
        return self.d[self.md + so:self.md + so + ss]

    # ---------- tabel metadata: cukup untuk menemukan RVA setiap MethodDef ----------
    def method_rva(self):
        tb = self.stream.get("#~") or self.stream.get("#-")
        if not tb or tb[0] is None:
            raise ValueError("tabel metadata (#~) tidak ada")
        d, p = self.d, self.md + tb[1]
        heapsz = d[p + 6]
        valid = struct.unpack_from("<Q", d, p + 8)[0]
        p += 24
        rows = {}
        for t in range(64):
            if valid >> t & 1:
                rows[t] = struct.unpack_from("<I", d, p)[0]
                p += 4
        if heapsz & 0x40:
            p += 4
        s_str, s_guid, s_blob = (4 if heapsz & 1 else 2), (4 if heapsz & 2 else 2), (4 if heapsz & 4 else 2)

        def idx(t):
            return 4 if rows.get(t, 0) >= 0x10000 else 2

        def coded(bits, ts):
            return 4 if max(rows.get(t, 0) for t in ts) >= (1 << (16 - bits)) else 2
        uk = {0: 2 + s_str + 3 * s_guid,
              1: coded(2, (0, 26, 35, 1)) + 2 * s_str,
              2: 4 + 2 * s_str + coded(2, (2, 1, 27)) + idx(4) + idx(6),
              3: idx(4), 4: 2 + s_str + s_blob, 5: idx(6)}
        for t in range(6):
            p += uk[t] * rows.get(t, 0)
        md_row = 4 + 2 + 2 + s_str + s_blob + idx(8)
        return [struct.unpack_from("<I", d, p + md_row * i)[0] for i in range(rows.get(6, 0))]

    def badan_method(self):
        """-> [(offset_kode_di_file, panjang_kode)] untuk setiap method ber-IL."""
        out, lihat = [], set()
        for rva in self.method_rva():
            if not rva or rva in lihat:
                continue
            lihat.add(rva)
            o = self.off(rva)
            h = self.d[o]
            if h & 3 == 2:
                out.append((o + 1, h >> 2))
            elif h & 3 == 3:
                flags = struct.unpack_from("<H", self.d, o)[0]
                ukuran = (flags >> 12) * 4
                out.append((o + ukuran, struct.unpack_from("<I", self.d, o + 4)[0]))
            else:
                raise ValueError(f"header badan method tidak dikenal di RVA {rva:#x}")
        return out


# ukuran operand IL per opcode (ECMA-335 III); None = opcode tidak dikenal
_IL1 = {}
for _a, _b, _n in ((0x00, 0x0D, 0), (0x0E, 0x13, 1), (0x14, 0x1E, 0), (0x1F, 0x1F, 1), (0x20, 0x20, 4),
                   (0x21, 0x21, 8), (0x22, 0x22, 4), (0x23, 0x23, 8), (0x25, 0x26, 0), (0x27, 0x29, 4),
                   (0x2A, 0x2A, 0), (0x2B, 0x37, 1), (0x38, 0x44, 4), (0x46, 0x6E, 0), (0x6F, 0x75, 4),
                   (0x76, 0x76, 0), (0x79, 0x79, 4), (0x7A, 0x7A, 0), (0x7B, 0x81, 4), (0x82, 0x8B, 0),
                   (0x8C, 0x8D, 4), (0x8E, 0x8E, 0), (0x8F, 0x8F, 4), (0x90, 0xA2, 0), (0xA3, 0xA5, 4),
                   (0xB3, 0xBA, 0), (0xC2, 0xC2, 4), (0xC3, 0xC3, 0), (0xC6, 0xC6, 4), (0xD0, 0xD0, 4),
                   (0xD1, 0xDC, 0), (0xDD, 0xDD, 4), (0xDE, 0xDE, 1), (0xDF, 0xE0, 0)):
    for _o in range(_a, _b + 1):
        _IL1[_o] = _n
_IL2 = {0x00: 0, 0x01: 0, 0x02: 0, 0x03: 0, 0x04: 0, 0x05: 0, 0x06: 4, 0x07: 4, 0x09: 2, 0x0A: 2, 0x0B: 2,
        0x0C: 2, 0x0D: 2, 0x0E: 2, 0x0F: 0, 0x11: 0, 0x12: 1, 0x13: 0, 0x14: 0, 0x15: 4, 0x16: 4, 0x17: 0,
        0x18: 0, 0x19: 1, 0x1A: 0, 0x1C: 4, 0x1D: 0, 0x1E: 0}


def il_ldstr(d, mulai, panjang):
    """-> [(posisi_token_di_file, offset_us)] semua ldstr di satu badan method. ValueError bila opcode tak dikenal."""
    out, p, akhir = [], mulai, mulai + panjang
    while p < akhir:
        op = d[p]
        if op == 0xFE:
            n = _IL2.get(d[p + 1])
            if n is None:
                raise ValueError(f"opcode IL FE {d[p + 1]:02X} tidak dikenal")
            p += 2 + n
            continue
        if op == 0x45:                                         # switch
            k = struct.unpack_from("<I", d, p + 1)[0]
            p += 5 + 4 * k
            continue
        n = _IL1.get(op)
        if n is None:
            raise ValueError(f"opcode IL {op:02X} tidak dikenal")
        if op == 0x72:
            tok = struct.unpack_from("<I", d, p + 1)[0]
            if tok >> 24 != 0x70:
                raise ValueError("operand ldstr bukan token string")
            out.append((p + 1, tok & 0xFFFFFF))
        p += 1 + n
    if p != akhir:
        raise ValueError("badan method tidak berakhir di batas instruksi")
    return out


def _us_len(h, p):
    """Panjang terkompresi (ECMA-335 II.23.2) -> (panjang, jumlah byte prefiks)."""
    b = h[p]
    if b & 0x80 == 0:
        return b, 1
    if b & 0xC0 == 0x80:
        return ((b & 0x3F) << 8) | h[p + 1], 2
    if b & 0xE0 == 0xC0:
        return ((b & 0x1F) << 24) | (h[p + 1] << 16) | (h[p + 2] << 8) | h[p + 3], 4
    raise ValueError("panjang terkompresi #US tidak sah")


def _us_len_tulis(n):
    if n < 0x80:
        return bytes([n])
    if n < 0x4000:
        return bytes([0x80 | n >> 8, n & 0xFF])
    return bytes([0xC0 | n >> 24, n >> 16 & 0xFF, n >> 8 & 0xFF, n & 0xFF])


def _us_terminal(t):
    """Byte terminal #US: 1 bila ada karakter yang butuh penanganan khusus (ECMA-335 II.24.2.4)."""
    for c in t:
        o = ord(c)
        if o > 0xFF or 0x01 <= o <= 0x08 or 0x0E <= o <= 0x1F or o in (0x27, 0x2D, 0x7F):
            return 1
    return 0


def _us_entri(t):
    b = t.encode("utf-16-le", "surrogatepass")
    return _us_len_tulis(len(b) + 1) + b + bytes([_us_terminal(t)])


def us_heap_baca(h):
    """Isi heap #US -> [(offset, teks)] semua string tidak kosong."""
    out, p = [], 1 if h[:1] == b"\0" else 0
    while p < len(h):
        try:
            n, k = _us_len(h, p)
        except (ValueError, IndexError):
            break
        if n == 0:
            p += 1
            continue
        b = h[p + k:p + k + n - 1]
        if len(b) % 2 == 0 and b:
            try:
                out.append((p, b.decode("utf-16-le")))
            except UnicodeDecodeError:
                pass
        p += k + n
    return out


def baca_dotnet_us_heap(path_dll):
    """Daftar string tidak kosong di heap #US assembly .NET."""
    with open(path_dll, "rb") as f:
        pe = DotNetPE(f.read())
    return [t for _, t in us_heap_baca(pe.heap("#US"))]


def dotnet_us_tulis(data, mapping, blok_baru=True, pindah=None):
    """mapping {offset_us: teks_baru} -> (data_baru, {offset: alasan_dilewati}). pindah (dict) diisi
    {offset_lama: offset_baru} untuk string yang ditaruh di blok baru.
    Tidak lebih panjang -> ditulis di tempat (sisa diisi spasi). Lebih panjang -> blok metadata baru di ujung section
    terakhir dan token ldstr diarahkan ulang (bila blok_baru dan semua badan method terbaca)."""
    pe = DotNetPE(data)
    _, so, ss = pe.stream["#US"]
    h0 = pe.md + so
    out = bytearray(data)
    lewat, panjang = {}, {}
    for off, t in mapping.items():
        n, k = _us_len(data, h0 + off)
        lama = (n - 1) // 2
        if len(t) <= lama:
            isi = t + " " * (lama - len(t))
            b = isi.encode("utf-16-le", "surrogatepass")
            out[h0 + off + k:h0 + off + k + n] = b + bytes([_us_terminal(isi)])
        else:
            panjang[off] = t
    if not panjang:
        return bytes(out), lewat
    if not blok_baru:
        return bytes(out), {o: "terjemahan lebih panjang dari teks asli di DLL" for o in panjang}
    try:
        ldstr = [x for o, n in pe.badan_method() for x in il_ldstr(data, o, n)]
    except (ValueError, IndexError, struct.error) as ex:
        return bytes(out), {o: f"lebih panjang dari asli dan kode IL tidak bisa dibaca pasti ({str(ex)[:50]})"
                            for o in panjang}
    # metadata baru = salinan metadata (yang sudah diubah di tempat) + heap #US yang diperpanjang
    md_lama = bytes(out[pe.md:pe.md + pe.md_size])
    us_lama = md_lama[so:so + ss]
    tambah, baru_off = bytearray(), {}
    for off, t in panjang.items():
        baru_off[off] = ss + len(tambah)
        tambah += _us_entri(t)
    tambah += b"\0" * ((-(ss + len(tambah))) % 4)
    if ss + len(tambah) >= 1 << 24:
        return bytes(out), {o: "heap #US melebihi 16 MB" for o in panjang}
    akhir_md = len(md_lama)
    md_baru = bytearray(md_lama) + us_lama + tambah            # #US baru ditaruh di ujung metadata yang disalin
    hp = pe.stream["#US"][0] - pe.md
    if hp < 0:
        return bytes(out), {o: "heap #US tidak ada di metadata" for o in panjang}
    struct.pack_into("<II", md_baru, hp, akhir_md, ss + len(tambah))
    md_baru += b"\0" * ((-len(md_baru)) % 4)
    # perpanjang section terakhir (menurut file) dengan blok metadata baru
    sek = max(pe.sek, key=lambda s: s[3])
    so_h, va, vsize, rptr, rsize = sek
    akhir_data = rptr + max(rsize, 0)
    out = out[:akhir_data] + b"\0" * max(0, akhir_data - len(out))
    pos = akhir_data + ((-akhir_data) % 4)
    out += b"\0" * (pos - len(out))
    md_rva_baru = va + (pos - rptr)
    out += md_baru
    rsize_baru = len(out) - rptr
    rsize_baru += (-rsize_baru) % pe.file_align
    out += b"\0" * (rptr + rsize_baru - len(out))
    vsize_baru = max(vsize, len(md_baru) + (pos - rptr))
    struct.pack_into("<I", out, so_h + 8, vsize_baru)
    struct.pack_into("<I", out, so_h + 16, rsize_baru)
    ukuran_img = va + vsize_baru
    ukuran_img += (-ukuran_img) % pe.sek_align
    struct.pack_into("<I", out, pe.opt + 56, max(struct.unpack_from("<I", out, pe.opt + 56)[0], ukuran_img))
    struct.pack_into("<II", out, pe.md_rva_pos, md_rva_baru, len(md_baru))
    for p, o in ldstr:
        if o in baru_off:
            struct.pack_into("<I", out, p, 0x70000000 | baru_off[o])
    if pindah is not None:
        pindah.update(baru_off)
    return bytes(out), lewat


def tulis_dotnet_us_heap(path_dll, mapping, path_baru=None):
    """Tulis mapping {offset_us: teks} ke DLL -> path hasil (bawaan: menimpa path_dll)."""
    with open(path_dll, "rb") as f:
        data = f.read()
    baru, lewat = dotnet_us_tulis(data, mapping, SET.get("unity_mono_blok_baru", True))
    tujuan = path_baru or path_dll
    with open(tujuan, "wb") as f:
        f.write(baru)
    return tujuan


def dotnet_verifikasi(data_lama, data_baru, mapping, pindah):
    """-> [offset yang gagal]. String di tempat: isi heap sama (spasi pengisi diabaikan). String di blok baru: isi di
    offset baru sama, tidak ada ldstr yang masih menunjuk offset lama, dan string lain tidak berubah."""
    pe2 = DotNetPE(data_baru)
    h2 = dict(us_heap_baca(pe2.heap("#US")))
    gagal = [o for o, t in mapping.items() if o not in pindah and h2.get(o, "").rstrip(" ") != t.rstrip(" ")]
    gagal += [o for o, t in mapping.items() if o in pindah and h2.get(pindah[o]) != t]
    if pindah:
        dipakai = {off for o, n in pe2.badan_method() for _, off in il_ldstr(pe2.d, o, n)}
        gagal += [o for o in pindah if o in dipakai or pindah[o] not in dipakai]
    h1 = dict(us_heap_baca(DotNetPE(data_lama).heap("#US")))
    gagal += [o for o, t in h1.items() if o not in mapping and h2.get(o) != t]
    return sorted(set(gagal))


def mono_cari_dll(root):
    """Assembly-CSharp*.dll di folder Managed (PC: <Game>_Data/Managed, Android: assets/bin/Data/Managed)."""
    out = []
    for r, ds, fs in os.walk(root):
        for f in sorted(fs):
            if f.lower().startswith("assembly-csharp") and f.lower().endswith(".dll"):
                out.append(os.path.join(r, f))
        if r[len(root):].count(os.sep) >= 6:
            ds[:] = []
    return out


def mono_ekstrak(pr):
    if not SET.get("unity_mono_kode", True):
        return []
    out = []
    for dll in mono_cari_dll(pr.root):
        asli = pr._dest(dll)
        try:
            with open(asli if os.path.exists(asli) else dll, "rb") as f:
                pe = DotNetPE(f.read())
            semua = us_heap_baca(pe.heap("#US"))
        except (OSError, ValueError, struct.error) as ex:
            print(f"  [Info] Teks di kode Mono ({os.path.basename(dll)}) tidak diambil: {ex}.")
            continue
        rel = os.path.relpath(dll, pr.root).replace(os.sep, "/")
        n0 = len(out)
        for off, t in semua:
            if teks_kode_layak(t):
                e = entri(f"{rel}::us", f"us/{off}", t, "dialog")
                e["grup"] = MONO_GRUP
                out.append(e)
        print(f"  Teks di kode (Mono, {os.path.basename(dll)}): {len(out) - n0} kalimat dari {len(semua)} string.")
    return out


def mono_inject(pr, entries, lap):
    """Suntik entri 'us/<offset>' ke Assembly-CSharp*.dll, lalu verifikasi lewat ldstr. -> jumlah DLL diubah."""
    per = {}
    for e in entries:
        tl = terjemahan_valid(e, KODE_UNITY, lap)
        if tl is not None:
            per.setdefault(e["file"].rsplit("::", 1)[0], []).append((e, tl))
    n = 0
    for rel, daftar in per.items():
        dll = os.path.join(pr.root, *rel.split("/"))
        if not os.path.exists(dll):
            for e, _ in daftar:
                lap.lewati(e, "DLL tidak ada lagi")
            continue
        pr.cadangkan(dll)
        asli = pr._dest(dll)
        with open(asli if os.path.exists(asli) else dll, "rb") as f:
            data = f.read()
        try:
            ada = dict(us_heap_baca(DotNetPE(data).heap("#US")))
        except (ValueError, struct.error) as ex:
            for e, _ in daftar:
                lap.lewati(e, f"{os.path.basename(dll)}: {ex}")
            continue
        mapping, per_off = {}, {}
        for e, tl in daftar:
            off = int(e["path"][3:])
            if ada.get(off) != e["original"]:
                lap.lewati(e, "isi DLL berubah (ekstrak ulang)")
                continue
            mapping[off], per_off[off] = tl, e
        if not mapping:
            continue
        pindah = {}
        try:
            baru, lewat = dotnet_us_tulis(data, mapping, SET.get("unity_mono_blok_baru", True), pindah)
        except (ValueError, struct.error) as ex:
            for e in per_off.values():
                lap.lewati(e, f"{os.path.basename(dll)} gagal ditulis ({str(ex)[:60]})")
            continue
        for off, alasan in lewat.items():
            lap.lewati(per_off.pop(off), alasan + " -> asli dipakai")
            mapping.pop(off)
        if not mapping:
            continue
        try:
            gagal = dotnet_verifikasi(data, baru, mapping, pindah)
        except (ValueError, IndexError, struct.error) as ex:
            gagal = list(mapping)
            print(f"  [VERIFIKASI GAGAL] {rel}: tidak bisa dibaca ulang ({str(ex)[:60]})")
        if gagal:
            with open(dll, "wb") as f:
                f.write(data)
            print(f"  [VERIFIKASI GAGAL] {rel}: {len(gagal)} string tidak terbaca sama setelah ditulis -> DLL dikembalikan ke asli.")
            for e in per_off.values():
                lap.lewati(e, "verifikasi DLL gagal -> asli dipakai")
            continue
        with open(dll, "wb") as f:
            f.write(baru)
        lap.dipakai += len(mapping)
        n += 1
    return n
