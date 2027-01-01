# Bagian dari penerjemah.py (vn_hexenhaus). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- HexenHaus (NORI .bin, lepas atau di data.arc "ARCC")
# Skrip "NORI": seluruh isi XOR 0x53; teks dicari setelah "_beginrp" (+16) per unit 2 byte, dipisah byte 0.
# Panjang teks TETAP (tidak ada tabel alamat yang diketahui) -> terjemahan diisi spasi atau dipotong di batas
# kata bila lebih panjang. ARCC: data mentah, skrip ditimpa di tempat (ukuran sama).
KODE_HEXEN = re.compile(r"\\[A-Za-z]")


def hx_pindai(d):
    """d = isi NORI yang sudah di-XOR 0x53. -> [(pos, panjang, teks)]. Pemisah = unit 2 byte yang berisi 0x53
    (byte 0 sebelum XOR); bila di byte pertama, 2 byte terakhir dibuang kecuali tanda tutup 」。』."""
    a = d.find(b"_beginrp")
    if a < 0:
        return []
    pos = a + 16
    jp = enc_vn() == "cp932"                            # GBK/Big5/Korea: byte pertama huruf 0x81-0xFE, bukan hanya rentang Shift-JIS
    out, s, mulai = [], bytearray(), pos

    def simpan():
        if len(s) > 2:
            try:
                out.append((mulai, len(s), bytes(s).decode(enc_vn())))
            except UnicodeDecodeError:
                pass

    def buang_ekor():
        if len(s) > 2:
            try:
                c = bytes(s[-2:]).decode(enc_vn())
            except UnicodeDecodeError:
                c = ""
            if c not in ("」", "。", "』"):
                del s[-2:]
    while pos + 1 < len(d):
        p0, p1 = d[pos], d[pos + 1]
        pos += 2
        if p0 == 0x53:
            buang_ekor()
            simpan()
            mulai, s = pos, bytearray()
        elif p1 == 0x53 and not (0x81 <= p0 <= 0x9F or 0xE0 <= p0 <= 0xFC if jp else 0x81 <= p0 <= 0xFE):      # "４" dan beberapa kanji memang berakhiran 0x53
            simpan()
            mulai, s = pos, bytearray()
        else:
            s += bytes((p0, p1))
    if len(s) > 2:
        del s[-2:]
        simpan()
    return out


def hx_arcc(path):
    """-> [(nama, off_data, ukuran)] atau None."""
    try:
        d = _baca(path, "rb")
    except OSError:
        return None
    if d[:4] != b"ARCC" or len(d) < 0x40:
        return None
    try:
        n = _u32(d, 0x14)
        p = 0x2A
        if d[p:p + 4] != b"NAME":
            return None
        addr = struct.unpack_from("<Q", d, p + 4)[0]
        p += 0x0E
        p += 4 + 8 * n
        p += 4 + 8 * n
        if d[p:p + 4] != b"CINF":
            return None
        p += 4
        nama = []
        for _ in range(n):
            p += 6
            nl = struct.unpack_from("<H", d, p)[0]
            nama.append(bytes(c ^ 0x69 for c in d[p + 4:p + 4 + nl]).decode("cp932", "replace").replace("\\", "/"))
            p += 6 + nl
        if d[addr:addr + 4] != b"ADDR":
            return None
        addr += 4
        out = []
        for i in range(n):
            off = struct.unpack_from("<Q", d, addr + 2)[0]
            addr += 12
            if d[off:off + 4] == b"FILE":
                out.append((nama[i], off + 0x22, _u32(d, off + 0x18)))
        return out
    except (struct.error, IndexError):
        return None


def hx_cek(d, isi):
    for f in isi:
        p = os.path.join(d, f)
        if f.lower().endswith(".bin"):
            try:
                with open(p, "rb") as h:
                    if h.read(4) == b"NORI":
                        return True
            except OSError:
                pass
        if f.lower().endswith(".arc"):
            ent = hx_arcc(p)
            if ent:
                with open(p, "rb") as h:
                    for _n, off, uk in ent:
                        h.seek(off)
                        if h.read(4) == b"NORI":
                            return True
    return False


def hx_sumber(pr):
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if os.path.abspath(p) in dibuat or not os.path.isfile(p):
            continue
        if f.lower().endswith(".bin"):
            with open(p, "rb") as h:
                if h.read(4) == b"NORI":
                    src = pr.cadangkan(p)
                    out.append((f, p, src, None, bytes(c ^ 0x53 for c in _baca(src, "rb"))))
        elif f.lower().endswith(".arc") and hx_arcc(p):
            src = pr.cadangkan(p)
            with open(src, "rb") as h:
                for nm, off, uk in hx_arcc(src):
                    h.seek(off)
                    b = h.read(uk)
                    if b[:4] == b"NORI":
                        out.append((f"{f}/{nm}", p, src, off, bytes(c ^ 0x53 for c in b)))
    return out


_HX_SEMPIT = {**{c: c - 0xFEE0 for c in range(0xFF01, 0xFF5F)}, 0x3000: 0x20}


def _hx_pisah(t):
    """(nama, ucapan). Rilis berbahasa Eropa menyimpan hurufnya sebagai huruf lebar: dibaca sebagai huruf biasa."""
    return pisah_nama_ucapan(t if HURUF_CJK.search(t) else t.translate(_HX_SEMPIT))


HURUF_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7a3\uff66-\uff9f]")


def hx_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _p, _s, _o, d in hx_sumber(pr):
        for pos, ln, t in hx_pindai(d):
            nm, isi = _hx_pisah(t)
            if not teks_sumber_vn((nm or "") + isi):
                continue
            if nm and nm not in nama_ada:
                nama_ada[nm] = entri("nama tokoh", f"nama:{nm}", nm, "nama")
            e = entri(rel, f"S{pos:x}", isi, "dialog")
            e["maks_byte"] = ln - (len(nm.encode(enc_vn(), "replace")) if nm else 0)
            if nm:
                e["pembicara"] = nm
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def _hx_muat(teks, n, tutup=""):
    """Terjemahan sepanjang ruang aslinya (n byte) -> (byte, terpotong). tutup: tanda penutup kalimat asli. Kalimat seperti itu tidak
    punya kode penutup sendiri, jadi dua byte terakhirnya harus tanda itu (pas di satuan 2 byte) atau spasi."""
    # skrip di-XOR 0x53, jadi huruf 'S' tersimpan sebagai byte 0 = akhir teks: dipakai bentuk lebarnya
    enk = lambda t: teks_sjis_aman(t).replace("S", "\uff33").encode(enc_vn(), "replace")
    semua, akhir = enk(teks), b""
    if tutup and n > 12 and (teks.endswith(tutup) or len(semua) > n - 2):
        akhir, semua = enk(tutup), enk(teks[:-1] if teks.endswith(tutup) else teks)
    b, ruang = semua, n - len(akhir)
    if len(b) > ruang:
        b = b[:ruang]
        while b:
            try:
                b.decode(enc_vn())
                break
            except UnicodeDecodeError:
                b = b[:-1]
        sp = b.rfind(b" ")
        if sp > n * 0.6 and semua[len(b):len(b) + 1] != b" ":      # kata terakhir terpotong di tengah: dibuang
            b = b[:sp]
    if akhir:
        b += b" " * (len(b) % 2) + akhir
    return b + b" " * (n - len(b)), len(semua) > ruang


def hx_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_HEXEN, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    n, potong = 0, 0
    per_arc = {}
    for rel, p, src, off, d in hx_sumber(pr):
        daftar = per_file.get(rel, {})
        d2, ubah = bytearray(d), 0
        for pos, ln, t in hx_pindai(d):
            nm, isi = _hx_pisah(t)
            e = daftar.get(f"S{pos:x}")
            baru = terjemahan_valid(e, KODE_HEXEN, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
            if baru is None and not (nm and nm in tl_nama):
                continue
            gabung = (tl_nama.get(nm, nm) if nm else "") + (isi if baru is None else baru.replace("\n", " "))
            if gabung == t:
                continue
            b, kepanjangan = _hx_muat(gabung, ln, t[-1:] if t[-1:] in "」』。" else "")
            potong += kepanjangan
            d2[pos:pos + ln] = b
            ubah += 1
        if not ubah:
            continue
        enk = bytes(c ^ 0x53 for c in d2)
        if off is None:
            tulis_atomik(p, enk)
            n += 1
        else:
            per_arc.setdefault((p, src), []).append((off, enk))
    for (p, src), daftar in per_arc.items():
        tmp = p + ".sementara"
        shutil.copyfile(src, tmp)
        with open(tmp, "r+b") as o:
            for off, b in daftar:
                o.seek(off)
                o.write(b)
        os.replace(tmp, p)
        n += len(daftar)
        print(f"  {os.path.basename(p)}: {len(daftar)} skrip diperbarui di tempat (asli aman di _asli/).")
    if potong:
        print(f"  [!] HexenHaus: {potong} kalimat lebih panjang dari ruang aslinya dan dipotong. "
              f"Persingkat terjemahan di editor bila perlu.")
    return n


