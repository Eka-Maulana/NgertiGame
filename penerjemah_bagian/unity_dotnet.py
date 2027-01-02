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
        pakai = il_pemakaian(pe.d) if SET.get("unity_mono_alur", True) else {}
        n_kode = 0
        for off, t in semua:
            pk = pakai.get(off, "")
            if pk == "kode":                               # Debug.Log, Find, PlayerPrefs, ...: tidak pernah tampil
                n_kode += teks_kode_layak(t)
                continue
            if teks_kode_layak(t) or (pk == "tampil" and HURUF.search(t) and not nilai_bukan_teks(t)):
                e = entri(f"{rel}::us", f"us/{off}", t, "dialog")
                e["grup"] = MONO_GRUP
                if pk:
                    e["pemakai"] = pk
                out.append(e)
        print(f"  Teks di kode (Mono, {os.path.basename(dll)}): {len(out) - n0} kalimat dari {len(semua)} string"
              + (f"; {n_kode} tidak diambil karena hanya dipakai kode (Debug.Log, Find, dsb.)." if n_kode else "."))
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
            mapping[off], per_off[off] = tepi_asli(e["original"], tl), e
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


# ==========================================================
# UNITY MONO: NAMA FIELD MonoBehaviour TANPA TYPETREE (tata letak dari DLL)
# ==========================================================
# Build tanpa typetree tidak menyimpan nama field. Pada game Mono, kelas skripnya ada di Managed/*.dll, jadi urutan
# dan jenis field yang diserialisasi Unity bisa disusun ulang dari metadata .NET (tabel TypeDef/Field/CustomAttribute)
# lalu dipakai membaca data biner objek. Hasilnya hanya dipakai bila pembacaan berakhir TEPAT di ujung data objek;
# bila tidak (jenis yang belum dikenali, versi Unity berbeda), dipakai pindai biner biasa tanpa nama field.

# kolom: 2/4 = angka, "s" #Strings, "g" #GUID, "b" #Blob, ("i", tabel) indeks, ("c", nama_coded)
_MD_KODE = {
    "TypeDefOrRef": (2, (2, 1, 0x1B)), "HasConstant": (2, (4, 8, 0x17)),
    "HasCustomAttribute": (5, (6, 4, 1, 2, 8, 9, 0x0A, 0, 0x0E, 0x17, 0x14, 0x11, 0x1A, 0x1B, 0x20, 0x23, 0x26, 0x27,
                               0x28, 0x2A, 0x2C, 0x2B)),
    "HasFieldMarshal": (1, (4, 8)), "HasDeclSecurity": (2, (2, 6, 0x20)),
    "MemberRefParent": (3, (2, 1, 0x1A, 6, 0x1B)), "HasSemantics": (1, (0x14, 0x17)),
    "MethodDefOrRef": (1, (6, 0x0A)), "MemberForwarded": (1, (4, 6)), "Implementation": (2, (0x26, 0x23, 0x27)),
    "CustomAttributeType": (3, (None, None, 6, 0x0A, None)), "ResolutionScope": (2, (0, 0x1A, 0x23, 1)),
    "TypeOrMethodDef": (1, (2, 6)),
}
_MD_SKEMA = {
    0x00: (2, "s", "g", "g", "g"), 0x01: (("c", "ResolutionScope"), "s", "s"),
    0x02: (4, "s", "s", ("c", "TypeDefOrRef"), ("i", 4), ("i", 6)), 0x03: (("i", 4),),
    0x04: (2, "s", "b"), 0x05: (("i", 6),), 0x06: (4, 2, 2, "s", "b", ("i", 8)), 0x07: (("i", 8),),
    0x08: (2, 2, "s"), 0x09: (("i", 2), ("c", "TypeDefOrRef")), 0x0A: (("c", "MemberRefParent"), "s", "b"),
    0x0B: (2, ("c", "HasConstant"), "b"), 0x0C: (("c", "HasCustomAttribute"), ("c", "CustomAttributeType"), "b"),
    0x0D: (("c", "HasFieldMarshal"), "b"), 0x0E: (2, ("c", "HasDeclSecurity"), "b"), 0x0F: (2, 4, ("i", 2)),
    0x10: (4, ("i", 4)), 0x11: ("b",), 0x12: (("i", 2), ("i", 0x14)), 0x13: (("i", 0x14),),
    0x14: (2, "s", ("c", "TypeDefOrRef")), 0x15: (("i", 2), ("i", 0x17)), 0x16: (("i", 0x17),), 0x17: (2, "s", "b"),
    0x18: (2, ("i", 6), ("c", "HasSemantics")), 0x19: (("i", 2), ("c", "MethodDefOrRef"), ("c", "MethodDefOrRef")),
    0x1A: ("s",), 0x1B: ("b",), 0x1C: (2, ("c", "MemberForwarded"), "s", ("i", 0x1A)), 0x1D: (4, ("i", 4)),
    0x1E: (4, 4), 0x1F: (4,), 0x20: (4, 2, 2, 2, 2, 4, "b", "s", "s"), 0x21: (4,), 0x22: (4, 4, 4),
    0x23: (2, 2, 2, 2, 4, "b", "s", "s", "b"), 0x24: (4, ("i", 0x23)), 0x25: (4, 4, 4, ("i", 0x23)),
    0x26: (4, "s", "b"), 0x27: (4, 4, "s", "s", ("c", "Implementation")), 0x28: (4, 4, "s", ("c", "Implementation")),
    0x29: (("i", 2), ("i", 2)), 0x2A: (2, 2, ("c", "TypeOrMethodDef"), "s"), 0x2B: (("c", "MethodDefOrRef"), "b"),
    0x2C: (("i", 0x2A), ("c", "TypeDefOrRef")),
}


def _blob_int(b, p):
    """Bilangan terkompresi ECMA-335 -> (nilai, posisi_berikut)."""
    x = b[p]
    if x < 0x80:
        return x, p + 1
    if x < 0xC0:
        return (x & 0x3F) << 8 | b[p + 1], p + 2
    return (x & 0x1F) << 24 | b[p + 1] << 16 | b[p + 2] << 8 | b[p + 3], p + 4


class DotNetMeta(DotNetPE):
    """DotNetPE + semua tabel metadata (baris sebagai tuple angka)."""

    def __init__(self, data, nama=""):
        super().__init__(data)
        self.nama = nama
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
        if any(t not in _MD_SKEMA for t in rows):
            raise ValueError("tabel metadata tidak dikenal")
        self.rows = rows
        uk = {"s": 4 if heapsz & 1 else 2, "g": 4 if heapsz & 2 else 2, "b": 4 if heapsz & 4 else 2}

        def lebar(k):
            if isinstance(k, int):
                return k
            if isinstance(k, str):
                return uk[k]
            if k[0] == "i":
                return 4 if rows.get(k[1], 0) >= 0x10000 else 2
            bits, ts = _MD_KODE[k[1]]
            return 4 if max(rows.get(t, 0) for t in ts if t is not None) >= (1 << (16 - bits)) else 2
        self.tabel, self.posisi_tabel = {}, {}
        for t in sorted(rows):
            kol = [lebar(k) for k in _MD_SKEMA[t]]
            fmt = "<" + "".join("H" if w == 2 else "I" for w in kol)
            n = struct.calcsize(fmt)
            self.tabel[t] = [struct.unpack_from(fmt, d, p + n * i) for i in range(rows[t])]
            self.posisi_tabel[t] = (p, n, kol)
            p += n * rows[t]
        self.h_str, self.h_blob = self.heap("#Strings"), self.heap("#Blob")
        self.heapsz = heapsz

    def s(self, i):
        e = self.h_str.find(b"\0", i)
        return self.h_str[i:e].decode("utf-8", "replace")

    def blob(self, i):
        n, p = _blob_int(self.h_blob, i)
        return self.h_blob[p:p + n]

    def baris(self, t, i):
        """Baris ke-i (mulai 1) tabel t, atau None."""
        b = self.tabel.get(t) or []
        return b[i - 1] if 1 <= i <= len(b) else None

    @staticmethod
    def kode(nama, v):
        bits, ts = _MD_KODE[nama]
        return ts[v & ((1 << bits) - 1)], v >> bits

    def nama_tipe(self, t, i):
        """TypeDef/TypeRef -> (namespace, nama); kelas bersarang memakai namespace kelas luarnya."""
        r = self.baris(t, i)
        if r is None:
            return "", ""
        if t == 2:
            ns, nm = self.s(r[2]), self.s(r[1])
            if not ns:
                luar = next((e for n_, e in self.tabel.get(0x29, []) if n_ == i), None)
                if luar:
                    lns, lnm = self.nama_tipe(2, luar)
                    return lns, f"{lnm}/{nm}"
            return ns, nm
        return self.s(r[2]), self.s(r[1])

    def field_tipe(self, ti):
        """Indeks Field (mulai 1) milik TypeDef ti."""
        td = self.tabel.get(2, [])
        a = td[ti - 1][4]
        b = td[ti][4] if ti < len(td) else len(self.tabel.get(4, [])) + 1
        return range(a, b)

    def atribut_field(self):
        """-> {indeks_field: {nama_atribut}} dari tabel CustomAttribute (mis. SerializeField, SerializeReference)."""
        if hasattr(self, "_atr"):
            return self._atr
        out, awal_m = {}, None
        for parent, tipe, _ in self.tabel.get(0x0C, []):
            t, i = self.kode("HasCustomAttribute", parent)
            if t != 4:
                continue
            tt, ti = self.kode("CustomAttributeType", tipe)
            nm = ""
            if tt == 0x0A:
                mr = self.baris(0x0A, ti)
                if mr:
                    ct, ci = self.kode("MemberRefParent", mr[0])
                    nm = self.nama_tipe(ct, ci)[1] if ct in (1, 2) else ""
            elif tt == 6:
                if awal_m is None:                              # konstruktor atribut di assembly ini
                    awal_m = [r[5] for r in self.tabel.get(2, [])]
                k = bisect.bisect_right(awal_m, ti) - 1
                nm = self.s(self.tabel[2][k][1]) if k >= 0 else ""
            out.setdefault(i, set()).add(nm)
        self._atr = out
        return out


class TidakDidukung(Exception):
    pass


_UNITY_NILAI = {("UnityEngine", n): u for n, u in (
    ("Vector2", 8), ("Vector3", 12), ("Vector4", 16), ("Quaternion", 16), ("Color", 16), ("Color32", 4), ("Rect", 16),
    ("RectInt", 16), ("Bounds", 24), ("BoundsInt", 24), ("Vector2Int", 8), ("Vector3Int", 12), ("LayerMask", 4),
    ("Matrix4x4", 64), ("Hash128", 16))}
_UNITY_RUMIT = {("UnityEngine", n) for n in ("AnimationCurve", "Gradient", "GUIStyle", "RectOffset", "ExposedReference`1")}
_PRIM = {0x02: (1, True), 0x03: (2, True), 0x04: (1, True), 0x05: (1, True), 0x06: (2, True), 0x07: (2, True),
         0x08: (4, False), 0x09: (4, False), 0x0A: (8, False), 0x0B: (8, False), 0x0C: (4, False), 0x0D: (8, False)}


class TataLetakMono:
    """Susun ulang field yang diserialisasi Unity untuk kelas skrip dari DLL di folder Managed."""

    def __init__(self, folder_managed):
        self.meta, self.indeks, self.cache = {}, {}, {}
        for f in sorted(os.listdir(folder_managed)):
            low = f.lower()
            if not low.endswith(".dll") or low.startswith(("system", "mscorlib", "mono.", "netstandard", "microsoft.")):
                continue
            try:
                with open(os.path.join(folder_managed, f), "rb") as fh:
                    m = DotNetMeta(fh.read(), f)
            except (OSError, ValueError, struct.error, IndexError):
                continue
            self.meta[low] = m
            for ti in range(1, len(m.tabel.get(2, [])) + 1):
                self.indeks.setdefault(m.nama_tipe(2, ti), (m, ti))

    def cari(self, assembly, ns, kelas):
        m = self.meta.get((assembly or "").lower()) or self.meta.get((assembly or "").lower() + ".dll")
        if m:
            for ti in range(1, len(m.tabel.get(2, [])) + 1):
                if m.nama_tipe(2, ti) == (ns or "", kelas):
                    return m, ti
        return self.indeks.get((ns or "", kelas))

    def _resolve(self, m, kode):
        t, i = DotNetMeta.kode("TypeDefOrRef", kode)
        if t == 0x1B:
            raise TidakDidukung("TypeSpec")
        nm = m.nama_tipe(t, i)
        if t == 2:
            return nm, (m, i)
        return nm, self.indeks.get(nm)

    def _turunan(self, ref, sampai=12):
        """Rantai nama tipe induk mulai dari ref (m, ti)."""
        out = []
        while ref and sampai:
            m, ti = ref
            r = m.baris(2, ti)
            if not r or not r[3]:
                break
            nm, ref = self._resolve(m, r[3])
            out.append(nm)
            sampai -= 1
        return out

    def letak_kelas(self, assembly, ns, kelas):
        """Field skrip MonoBehaviour/ScriptableObject (setelah header m_Name). TidakDidukung bila tak bisa."""
        k = (assembly, ns, kelas)
        if k not in self.cache:
            ref = self.cari(assembly, ns, kelas)
            if not ref:
                self.cache[k] = TidakDidukung(f"kelas {ns}.{kelas} tidak ada di DLL")
            else:
                try:
                    self.cache[k] = self._field(ref, set(), induk_unity=True)
                except TidakDidukung as ex:
                    self.cache[k] = ex
        if isinstance(self.cache[k], Exception):
            raise self.cache[k]
        return self.cache[k]

    def _field(self, ref, jejak, induk_unity=False):
        m, ti = ref
        if ref in jejak or len(jejak) > 10:
            raise TidakDidukung("tipe berulang")
        jejak = jejak | {ref}
        out = []
        r = m.baris(2, ti)
        if r and r[3]:
            nm, induk = self._resolve(m, r[3])
            if nm not in (("UnityEngine", "MonoBehaviour"), ("UnityEngine", "ScriptableObject"), ("System", "Object"),
                          ("System", "ValueType"), ("UnityEngine", "Object")):
                if not induk:
                    raise TidakDidukung(f"kelas induk {nm[0]}.{nm[1]} tidak ditemukan")
                out += self._field(induk, jejak)
        atr = m.atribut_field()
        for fi in m.field_tipe(ti):
            flags, n_nama, sig = m.tabel[4][fi - 1]
            akses = flags & 7
            if flags & (0x10 | 0x20 | 0x40 | 0x80):          # static, readonly, const, NonSerialized
                continue
            a = atr.get(fi, set())
            if a & {"SerializeReference", "SerializeReferenceAttribute"}:
                raise TidakDidukung("SerializeReference")
            if akses != 6 and not a & {"SerializeField", "SerializeFieldAttribute"}:
                continue
            b = m.blob(sig)
            if not b or b[0] != 0x06:
                raise TidakDidukung("tanda field")
            node = self._tipe(m, b, 1, jejak)[0]
            if node is not None:
                out.append((m.s(n_nama), node))
        return out

    def _tipe(self, m, b, p, jejak, dalam_array=False):
        """-> (node, posisi). node None = tidak diserialisasi Unity."""
        while b[p] in (0x1F, 0x20):                           # modifier opsional/wajib
            _, p = _blob_int(b, p + 1)
        e = b[p]
        p += 1
        if e in _PRIM:
            return ("p",) + _PRIM[e], p
        if e == 0x0E:
            return ("s",), p
        if e == 0x1D:                                         # T[]
            if dalam_array:
                return None, self._lewati(b, p)
            el, p = self._tipe(m, b, p, jejak, True)
            return (("a", el) if el is not None else None), p
        if e in (0x11, 0x12):
            kode, p = _blob_int(b, p)
            nm, ref = self._resolve(m, kode)
            return self._nama_ke_node(nm, ref, e == 0x11, jejak), p
        if e == 0x15:                                         # GENERICINST: hanya List<T>
            _, p = _blob_int(b, p + 1)
            t, i = DotNetMeta.kode("TypeDefOrRef", _)
            nm = m.nama_tipe(t, i) if t in (1, 2) else ("", "")
            n, p = _blob_int(b, p)
            if nm != ("System.Collections.Generic", "List`1") or n != 1:
                raise TidakDidukung(f"generik {nm[1]}")
            if dalam_array:
                return None, self._lewati(b, p)
            el, p = self._tipe(m, b, p, jejak, True)
            return (("a", el) if el is not None else None), p
        if e in (0x18, 0x19, 0x1C, 0x0F, 0x10, 0x1B, 0x14, 0x13, 0x1E, 0x16):
            if e in (0x18, 0x19, 0x1C):
                return None, p                               # IntPtr/object: tidak diserialisasi
            raise TidakDidukung(f"jenis 0x{e:02x}")
        raise TidakDidukung(f"jenis 0x{e:02x}")

    def _lewati(self, b, p):
        raise TidakDidukung("array bersarang")

    def _nama_ke_node(self, nm, ref, nilai, jejak):
        if nm in _UNITY_NILAI:
            return ("f", _UNITY_NILAI[nm])
        if nm in _UNITY_RUMIT:
            raise TidakDidukung(f"{nm[1]}")
        if nm[0] == "System" and nm[1] in ("String",):
            return ("s",)
        if not ref:
            raise TidakDidukung(f"tipe {nm[0]}.{nm[1]} tidak ditemukan")
        rantai = self._turunan(ref)
        if ("System", "Enum") in rantai:
            m, ti = ref
            for fi in m.field_tipe(ti):
                flags, n_nama, sig = m.tabel[4][fi - 1]
                if not flags & 0x10:
                    b = m.blob(sig)
                    return ("p",) + _PRIM.get(b[1], (4, False))
            return ("p", 4, False)
        if ("UnityEngine", "Object") in rantai or nm == ("UnityEngine", "Object"):
            return ("r",)                                     # PPtr: FileID 4 + PathID 8
        if nm[0] == "System" or nm[0].startswith("System."):
            if nm[1] in ("Delegate", "MulticastDelegate", "Action", "Func`1"):
                return None
            raise TidakDidukung(f"tipe {nm[0]}.{nm[1]}")
        if ("System", "MulticastDelegate") in rantai:
            return None
        m, ti = ref
        flags = m.baris(2, ti)[0]
        if ("System", "ValueType") not in rantai and not flags & 0x2000:
            return None                                       # kelas tanpa [Serializable]: tidak diserialisasi
        if flags & 0x80 or (flags & 0x20 and ("System", "ValueType") not in rantai):
            return None                                       # abstract/interface
        return ("o", self._field(ref, jejak))


def mb_baca_bernama(raw, letak, mulai=28, tl=None, varian=0, fmt=22):
    """Baca data biner MonoBehaviour sesuai tata letak. -> (string, byte_array) dengan
    string: [(offset, panjang_total, teks, jalur_field)], byte_array: [(offset_isi, isi, jalur_field)];
    TidakDidukung bila pembacaan tidak berakhir tepat di ujung data. tl: TataLetak, dipakai mencari susunan objek
    [SerializeReference]; fmt: versi SerializedFile (menentukan bentuk daftar objek itu)."""
    n = len(raw)
    if mulai + 4 > n:
        raise TidakDidukung("data terlalu pendek")
    ln = struct.unpack_from("<I", raw, mulai)[0]
    p = mulai + 4 + ln
    p += (-p) % 4
    teks, byte_arr = [], []
    ada_ref, dalam = [False], [0]

    def u32():
        nonlocal p
        butuh(4)
        p += 4
        return struct.unpack_from("<I", raw, p - 4)[0]

    def str_():
        nonlocal p
        k = u32()
        butuh(k)
        t = bytes(raw[p:p + k]).decode("utf-8")
        p += k + -k % 4
        return t

    def objek_ref(kls, ns, asm, jalur):
        if tl is None:
            raise TidakDidukung("SerializeReference")
        for nama, sub in tl.letak(asm, ns, kls, varian):
            baca(sub, f"{jalur}.{nama}")

    def registri():
        """Daftar objek [SerializeReference] di ujung data (versi 1 dan 2)."""
        nonlocal p
        v = u32()
        if v == 2:
            k = u32()
            if k > n:
                raise TidakDidukung("registri rusak")
            for i in range(k):
                butuh(8)
                p += 8
                c, s_, a = str_(), str_(), str_()
                if c:
                    objek_ref(c, s_, a, f"references.{c.split('/')[-1]}[{i}]")
        elif v == 1:
            for i in range(n):
                c, s_, a = str_(), str_(), str_()
                if (c, s_, a) == ("Terminus", "UnityEngine.DMAT", "FAKE_ASM"):
                    break
                if c:
                    objek_ref(c, s_, a, f"references.{c.split('/')[-1]}[{i}]")
        else:
            raise TidakDidukung("registri SerializeReference tidak dikenal")

    def rangka():
        """Unity 6.7+: rangka registri versi 3 mendahului field skrip."""
        nonlocal p
        if u32() != 3:
            raise TidakDidukung("rangka SerializeReference")
        akhir = p + 4 + u32()
        tipe = [(str_(), str_(), str_()) for _ in range(u32())]
        cat = []
        for _ in range(u32()):
            butuh(16)
            cat.append(struct.unpack_from("<iI", raw, p + 8))
            p += 16
        for i, (t, k) in enumerate(cat):
            a = p
            if t >= 0:
                c, s_, m_ = tipe[t]
                objek_ref(c, s_, m_, f"references.{c.split('/')[-1]}[{i}]")
            if p != a + k:
                raise TidakDidukung("isi rangka tidak pas")
        if p != akhir:
            raise TidakDidukung("rangka tidak pas")

    def butuh(k):
        if p + k > n:
            raise TidakDidukung("melewati ujung data")

    def baca(node, jalur):
        nonlocal p
        jenis = node[0]
        if jenis == "p":
            butuh(node[1])
            p += node[1]
            if node[2]:
                p += (-p) % 4
        elif jenis == "f":
            butuh(node[1])
            p += node[1]
        elif jenis == "r":
            butuh(12)
            p += 12
        elif jenis == "ref":
            k = 4 if fmt < 22 or (tl is not None and tl.versi < (2021, 1)) else 8
            butuh(k)
            p += k
            ada_ref[0] = True
        elif jenis == "s":
            butuh(4)
            k = struct.unpack_from("<I", raw, p)[0]
            butuh(4 + k)
            try:
                t = bytes(raw[p + 4:p + 4 + k]).decode("utf-8")
            except UnicodeDecodeError:
                raise TidakDidukung("string bukan UTF-8")
            total = 4 + k + (-(4 + k)) % 4
            butuh(total)
            teks.append((p, total, t, jalur))
            p += total
        elif jenis == "a":
            butuh(4)
            k = struct.unpack_from("<I", raw, p)[0]
            p += 4
            el = node[1]
            if el[0] == "p" and el[1] == 1:                   # byte[]/bool[]: satu blok lalu rata 4
                butuh(k)
                byte_arr.append((p, bytes(raw[p:p + k]), jalur))
                p += k
            elif el[0] in ("p", "f", "r"):
                lebar = 12 if el[0] == "r" else el[1]
                butuh(k * lebar)
                p += k * lebar
            else:
                if k > n:
                    raise TidakDidukung("jumlah elemen mustahil")
                for i in range(k):
                    baca(el, f"{jalur}[{i}]")
            p += (-p) % 4
        elif jenis == "o":
            dalam[0] += 1
            if dalam[0] <= 10:                                 # batas kedalaman serialisasi Unity
                for nama, sub in node[1]:
                    baca(sub, f"{jalur}.{nama}" if jalur else nama)
            dalam[0] -= 1
    try:
        if fmt >= 25 and any(_node_ref_ada(x) for _, x in letak):
            rangka()
        for nama, node in letak:
            baca(node, nama)
        if fmt < 25 and ada_ref[0]:
            registri()
        elif fmt < 25 and p != n and any(_node_ref_ada(x) for _, x in letak):
            registri()                                         # daftar rujukan kosong: registrinya tetap ditulis
    except UnicodeDecodeError:
        raise TidakDidukung("string bukan UTF-8")
    if p != n:
        raise TidakDidukung(f"pembacaan berhenti di {p}, data {n} byte")
    return teks, byte_arr


def _node_ref_ada(node, lihat=None):
    lihat = lihat if lihat is not None else set()
    if node[0] == "ref":
        return True
    if node[0] == "a":
        return _node_ref_ada(node[1], lihat)
    if node[0] == "o" and id(node[1]) not in lihat:
        lihat.add(id(node[1]))
        return any(_node_ref_ada(x, lihat) for _, x in node[1])
    return False


TATA_LETAK_SESI = {}


def tata_letak_mono(pr):
    """TataLetakMono untuk game ini (Mono saja), di-cache per folder Managed; None bila tidak tersedia."""
    if not SET.get("unity_pindai_bernama", True):
        return None
    dll = mono_cari_dll(pr.root)
    if not dll:
        return None
    folder = os.path.dirname(dll[0])
    asli = pr._dest(folder)
    folder = asli if os.path.isdir(asli) else folder
    if folder not in TATA_LETAK_SESI:
        try:
            TATA_LETAK_SESI[folder] = TataLetakMono(folder)
        except OSError:
            TATA_LETAK_SESI[folder] = None
    return TATA_LETAK_SESI[folder]
