# Bagian dari penerjemah.py (vn_siglus). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- SiglusEngine (Scene.pck)
# Scene.pck: kepala 23 int32; [13..15] indeks+nama scene (UTF-16), [17..19] indeks+data scene, [21] = pakai kunci exe.
# Data scene: [XOR kunci exe 16 byte bila [21]!=0] -> XOR tabel tetap 256 byte -> LZSS (u32 packed, u32 asli, flag 8-bit:
# 1 = literal, 0 = token 16-bit: offset 12 bit, panjang 4 bit + 2). Isi = scene .dat: kepala 33 int32, string UTF-16LE
# di-XOR (0x7087 * nomor string). Tabel tetap & kunci dasar: dari riset format SiglusSceneScriptUtility (MIT).
SIG_MUDAH = bytes.fromhex(
    "70f8a6b0a1a5284fb52f48fae1e94bdeb74f62958be00380e7cf0f6b9201ebf8"
    "a288ce630438d26d8cd28876a792718f4eb68d017988830af9e92cdb67db9114"
    "d59a4e79172308960e1d15f9a5a06f5817c8a946da22fffd871242fba9b8676c"
    "916764f9d11ee450646ff20bde40e747f103cc2aad7f3421a06426986ced69f4"
    "b523086e7d92f6eb93f07a895ef9f87aafe8a948c2ac116b2b33a7400ddc7da7"
    "5bcfc831d177528d82ac41b873a54f267c0f39da5b374adea4490b7c17a343ae"
    "77066473c043a3185a0f9f024c7e8b019f2dae725413ff96ae0b3458cfe30078"
    "bee3f561e4877cfc80afc48d463a5dd036bce5607768084fbbabe27807e873bf")
SIG_EXE_DASAR = bytes.fromhex("3659c9732eb509bae44cf26aa234ec7c")
KODE_SIGLUS = re.compile(r"\\[nrt]|＠[A-Za-z0-9]+")
RE_SIG_JP = re.compile(r"[぀-ヿ㐀-鿿！-～「」『』]")
RE_SIG_KALIMAT = re.compile(r"[。、！？!?「」『』…―ー～,]")
RE_SIG_FONT = re.compile(r"(?i)ゴシック|明朝|ＭＳ|メイリオ|游|ヒラギノ|源ノ|gothic|mincho|meiryo|arial|sans|serif")


def _xor_ulang(data, kunci, mulai=0):
    """XOR berulang yang cepat (lewat int besar)."""
    n = len(data)
    if not n:
        return b""
    k = (kunci * (n // len(kunci) + 2))[mulai % len(kunci):][:n]
    return (int.from_bytes(data, "little") ^ int.from_bytes(k, "little")).to_bytes(n, "little")


def sig_kunci_teks(teks):
    """Kunci exe dari 16 byte hex (boleh '0x12, 0x34 ...' / 32 digit) atau dari teks 暗号 (cp932, min 8 byte)."""
    t = (teks or "").strip()
    if not t:
        return None
    hx = re.findall(r"0[xX]([0-9a-fA-F]{2})", t)
    if len(hx) >= 16:
        return bytes(int(h, 16) for h in hx[:16])
    polos = re.sub(r"[\s,;]", "", t)
    if re.fullmatch(r"[0-9a-fA-F]{32}", polos):
        return bytes.fromhex(polos)
    b = t.encode("cp932", "replace")
    if len(b) < 8:
        return None
    r = bytearray(SIG_EXE_DASAR)
    for i in range(max(16, len(b))):
        r[i % 16] ^= b[i % len(b)]
    return bytes(r)


def lzss_sig_buka(src, batas=None):
    """Dekompres LZSS Siglus. batas -> hanya sampai sekian byte keluaran (untuk cek cepat).
    Memakai inti Rust bila ada (hasil identik), selain itu jalur Python."""
    h = pakai_inti("sig_lzss_buka", src, batas) if len(src) >= 8 else None
    return h if h is not None else _lzss_sig_buka_py(src, batas)


def _lzss_sig_buka_py(src, batas=None):
    if len(src) < 8:
        raise ValueError("LZSS terlalu pendek")
    asli = _u32(src, 4)
    if asli > 0x40000000:
        raise ValueError("ukuran LZSS tidak wajar")
    tuju = asli if batas is None else min(asli, batas)
    out = bytearray()
    si, n = 8, len(src)
    while len(out) < tuju:
        if si >= n:
            raise ValueError("LZSS: data habis")
        fl = src[si]
        si += 1
        for bit in range(8):
            if len(out) >= tuju:
                break
            if fl & (1 << bit):
                if si >= n:
                    raise ValueError("LZSS: data habis")
                out.append(src[si])
                si += 1
            else:
                if si + 2 > n:
                    raise ValueError("LZSS: data habis")
                tok = src[si] | (src[si + 1] << 8)
                si += 2
                off, ln = tok >> 4, (tok & 15) + 2
                o = len(out)
                if off == 0 or off > o:
                    raise ValueError("LZSS: referensi mundur salah")
                st = o - off
                if off >= ln:
                    out += out[st:st + ln]
                else:
                    for j in range(ln):
                        out.append(out[st + j])
    return bytes(out[:tuju])


SIG_LZSS_JENDELA, SIG_LZSS_MAKS, SIG_LZSS_RANTAI = 4095, 17, 64


def lzss_sig_kemas(data):
    """Kompres LZSS Siglus sungguhan (cocokan terpanjang dalam jendela 4095 byte, panjang 2..17): Scene.pck
    hasil inject tidak lagi membengkak. Inti Rust dipakai bila ada; jalur Python menghasilkan byte yang sama."""
    h = pakai_inti("sig_lzss_kemas", data)
    return h if h is not None else _lzss_sig_kemas_py(data)


def _lzss_sig_kemas_py(d):
    """Rakus: di tiap posisi ambil cocokan terpanjang (seri -> jarak terdekat) dari rantai hash 2 byte,
    paling banyak SIG_LZSS_RANTAI calon. Harus sama persis dengan vn::sig_lzss_kemas di inti Rust."""
    d = bytes(d)
    n = len(d)
    out = bytearray(8)
    kepala, sebelum = {}, [-1] * n
    jendela, maks, rantai = SIG_LZSS_JENDELA, SIG_LZSS_MAKS, SIG_LZSS_RANTAI

    def masuk(p):
        if p + 1 < n:
            k = d[p] | d[p + 1] << 8
            sebelum[p] = kepala.get(k, -1)
            kepala[k] = p
    i = 0
    while i < n:
        pt = len(out)
        out.append(0)
        tanda = 0
        for bit in range(8):
            if i >= n:
                break
            panjang = jarak = 0
            if i + 1 < n:
                batas = min(maks, n - i)
                j = kepala.get(d[i] | d[i + 1] << 8, -1)
                coba = 0
                while j >= 0 and i - j <= jendela and coba < rantai:
                    if d[j + panjang] == d[i + panjang]:
                        ln = 2
                        while ln < batas and d[j + ln] == d[i + ln]:
                            ln += 1
                        if ln > panjang:
                            panjang, jarak = ln, i - j
                            if ln == batas:
                                break
                    j = sebelum[j]
                    coba += 1
            if panjang >= 2:
                tok = jarak << 4 | (panjang - 2)
                out += bytes((tok & 255, tok >> 8))
                for k in range(panjang):
                    masuk(i + k)
                i += panjang
            else:
                tanda |= 1 << bit
                out.append(d[i])
                masuk(i)
                i += 1
        out[pt] = tanda
    struct.pack_into("<II", out, 0, len(out), n)
    return bytes(out)


def lzss_sig_literal(data):
    """LZSS tanpa pencarian (semua literal): cepat, sah bagi mesin, ukuran +12,5%."""
    out = bytearray(8)
    for i in range(0, len(data), 8):
        blok = data[i:i + 8]
        out.append((1 << len(blok)) - 1)
        out += blok
    struct.pack_into("<II", out, 0, len(out), len(data))
    return bytes(out)


def sig_pck_kepala(path):
    with open(path, "rb") as f:
        b = f.read(92)
    if len(b) < 92 or _u32(b, 0) != 92:
        return None
    h = struct.unpack("<23i", b)
    size = os.path.getsize(path)
    if h[21] not in (0, 1) or h[14] < 0 or h[14] != h[16] or h[14] != h[18]:
        return None
    o = (h[13], h[15], h[17], h[19])
    if any(x < 92 or x > size for x in o) or list(o) != sorted(o):
        return None
    return h


def sig_pck_baca(path):
    """-> (kepala, nama_scene[], blob_mentah[], bytes_sebelum_data)"""
    h = sig_pck_kepala(path)
    if not h:
        raise ValueError("Bukan Scene.pck Siglus")
    with open(path, "rb") as f:
        raw = f.read()
    n = h[14]
    nama = []
    for i in range(n):
        o, l = struct.unpack_from("<ii", raw, h[13] + i * 8)
        nama.append(raw[h[15] + o * 2:h[15] + (o + l) * 2].decode("utf-16-le", "replace"))
    blob = []
    for i in range(n):
        o, l = struct.unpack_from("<II", raw, h[17] + i * 8)
        blob.append(raw[h[19] + o:h[19] + o + l])
    return h, nama, blob, raw[:h[19]]


def _sig_buka_blob(b, kunci):
    if kunci:
        b = _xor_ulang(b, kunci)
    return lzss_sig_buka(_xor_ulang(b, SIG_MUDAH))


def _sig_cek_utuh(b, kunci):
    """Kunci benar bila LZSS habis tepat di ujung blob dan kepala scene = 132."""
    d = _xor_ulang(b, SIG_MUDAH)
    if kunci:
        d = _xor_ulang(d, kunci)
    if _u32(d, 0) != len(d):
        return False
    try:
        return _u32(lzss_sig_buka(d, 4), 0) == 132
    except Exception:
        return False


def _sig_maju(s, st, k, E=SIG_MUDAH):
    """Urai aliran LZSS terenkripsi sejauh kunci k diketahui. st = [si, o, flag, bit, keluaran_kepala].
    Teks diketahui: kepala scene = 33 int32 (int pertama 132; semua < 16 MB -> byte ke-4 tiap int = 0).
    -> -1 selesai, -2 mustahil, 0..15 = indeks kunci yang dibutuhkan."""
    n = len(s)
    si, o, fl, bit, kep = st

    def simpan():
        st[0], st[1], st[2], st[3] = si, o, fl, bit
    while True:
        if si >= n or (bit == 8 and si >= n - 1):
            simpan()
            return -1                      # selesai (sisa <= 1 byte pengisi)
        if bit == 8:
            kk = k[si & 15]
            if kk < 0:
                simpan()
                return si & 15
            fl = s[si] ^ E[si & 255] ^ kk
            si += 1
            bit = 0
            continue
        if (fl >> bit) & 1:
            if o < 132:                     # literal di kepala: dicek bila kuncinya sudah ada, selain itu "bebas"
                kk = k[si & 15]
                v = None if kk < 0 else s[si] ^ E[si & 255] ^ kk
                if v is not None and ((o < 4 and v != (0x84 if o == 0 else 0)) or (o & 3 == 3 and v)):
                    return -2
                kep.append(v)
            si += 1
            o += 1
            bit += 1
            continue
        if si + 2 > n:
            simpan()
            return -1
        k0, k1 = k[si & 15], k[(si + 1) & 15]
        if k0 < 0 or k1 < 0:                # satu byte token diketahui: offset tetap harus 1..o
            if k0 >= 0:
                lo = (s[si] ^ E[si & 255] ^ k0) >> 4
                if lo > o or (lo == 0 and o < 16):
                    return -2
            if k1 >= 0 and ((s[si + 1] ^ E[(si + 1) & 255] ^ k1) << 4) > o:
                return -2
            simpan()
            return si & 15 if k0 < 0 else (si + 1) & 15
        tok = (s[si] ^ E[si & 255] ^ k0) | ((s[si + 1] ^ E[(si + 1) & 255] ^ k1) << 8)
        off, ln = tok >> 4, (tok & 15) + 2
        if off == 0 or off > o:
            return -2
        for t in range(ln):
            q = o + t
            if q >= 132:
                break
            v = kep[q - off]
            if v is not None and ((q < 4 and v != (0x84 if q == 0 else 0)) or (q & 3 == 3 and v)):
                return -2
            kep.append(v)
        o += ln
        si += 2
        bit += 1


def _sig_salin(st):
    return [st[0], st[1], st[2], st[3], list(st[4])]


def sig_cari_kunci(blobs, batas_simpul=60000):
    """Pulihkan kunci exe 16 byte dari Scene.pck saja (serangan teks-diketahui + penelusuran batasan LZSS).
    Diketahui: u32 pertama tiap blob = ukurannya sendiri; kepala scene hasil dekompres selalu 84 00 00 00.
    Sisa byte kunci dicari dengan mengurai aliran LZSS beberapa scene kecil sekaligus: nilai yang membuat
    referensi mundur mustahil langsung gugur; kandidat yang lolos diverifikasi pada semua scene."""
    blobs = [b for b in blobs if len(b) >= 32]
    if not blobs:
        return None
    E = SIG_MUDAH
    kunci = [-1] * 16
    for j in range(4):
        c = Counter((b[j] ^ E[j] ^ ((len(b) >> (8 * j)) & 255)) for b in blobs)
        kunci[j] = c.most_common(1)[0][0]
    kecil = sorted(blobs, key=len)[:6]
    maju = _sig_maju

    simpul = [0]

    def telusur(k, sts):
        simpul[0] += 1
        if simpul[0] > batas_simpul:
            return None
        perlu = set()
        for s, st in zip(kecil, sts):
            r = maju(s, st, k)
            if r == -2:
                return None
            if r >= 0:
                perlu.add(r)
        if not perlu:                           # semua scene kecil selesai: ukuran asli & ujung blob harus cocok
            k2 = list(k)
            for j in range(4, 8):
                if k2[j] < 0:
                    s0, st0 = kecil[0], sts[0]
                    k2[j] = kecil[0][j] ^ E[j] ^ ((st0[1] >> (8 * (j - 4))) & 255)
            for s, st in zip(kecil, sts):
                asli = sum((s[4 + j] ^ E[4 + j] ^ k2[4 + j]) << (8 * j) for j in range(4))
                if asli != st[1] or not 0 <= len(s) - st[0] <= 2:
                    return None
            return k2
        pilih, terbaik = None, None
        for j in perlu:
            lolos = []
            for v in range(256):
                k[j] = v
                if all(maju(s, _sig_salin(st), k) != -2 for s, st in zip(kecil, sts)):
                    lolos.append(v)
            k[j] = -1
            if not lolos:
                return None
            if terbaik is None or len(lolos) < len(terbaik):
                pilih, terbaik = j, lolos
        for v in terbaik:
            k2 = list(k)
            k2[pilih] = v
            r = telusur(k2, [_sig_salin(st) for st in sts])
            if r is not None:
                return r
            if simpul[0] > batas_simpul:
                return None
        return None

    def modus(p, polos):
        return Counter(b[p] ^ E[p] ^ polos for b in blobs).most_common(1)[0][0]
    # hipotesis awal aliran: byte 7 = 0 (ukuran < 16 MB), byte 9..10 = literal 84 00, byte 11..12 = literal 00 00
    # atau token "salin 0 sebelumnya" (10 00, 11 00, ...) -> tergantung kompresor pembuat game.
    k = None
    for h11 in [0x10, 0] + list(range(0x11, 0x20)):
        kk = list(kunci)
        kk[7], kk[9], kk[10], kk[11], kk[12] = modus(7, 0), modus(9, 0x84), modus(10, 0), modus(11, h11), modus(12, 0)
        simpul[0] = 0
        k = telusur(kk, [[8, 0, 0, 8, []] for _ in kecil])
        if k is not None:
            kb = bytes(max(v, 0) for v in k)
            if sum(1 for b in blobs if _sig_cek_utuh(b, kb)) * 100 >= len(blobs) * 95:
                break
            k = None
    if k is None:
        return None
    kb = bytes(max(v, 0) for v in k)
    ok = sum(1 for b in blobs if _sig_cek_utuh(b, kb))
    return kb if ok * 100 >= len(blobs) * 95 else None


def sig_kunci_game(pr, h, blobs):
    """Kunci exe: file siglus_kunci.txt di folder game -> cache _proyek -> cari otomatis. None bila tidak perlu."""
    if not h[21]:
        return None
    for p in (os.path.join(pr.root, "siglus_kunci.txt"), os.path.join(pr.kerja, "siglus_kunci.txt")):
        if os.path.isfile(p):
            k = sig_kunci_teks(open(p, encoding="utf-8", errors="replace").read())
            if k and all(_sig_cek_utuh(b, k) for b in blobs[:20] if len(b) >= 32):
                return k
    print("  Scene.pck terkunci kunci exe — mencari kunci otomatis dari isi Scene.pck ...")
    k = sig_cari_kunci(blobs)
    if not k:
        raise RuntimeError("Kunci exe Siglus tidak ditemukan otomatis. Tulis kunci (16 byte hex atau teks 暗号) "
                           "ke file siglus_kunci.txt di folder game, lalu ulangi.")
    try:
        os.makedirs(pr.kerja, exist_ok=True)
        with open(os.path.join(pr.kerja, "siglus_kunci.txt"), "w", encoding="utf-8") as f:
            f.write(k.hex())
    except OSError:
        pass
    print(f"  Kunci exe ditemukan: {k.hex()}")
    return k


def sig_dat_urai(d):
    """Scene .dat -> (kepala[33], string[], (blob_awal, blob_akhir)) atau None."""
    if len(d) < 132 or _u32(d, 0) != 132:
        return None
    h = list(struct.unpack_from("<33i", d, 0))
    io_, n, bo = h[3], h[4], h[5]
    if n < 0 or n != h[6] or io_ + n * 8 > len(d) or bo > len(d):
        return None
    st, akhir = [], 0
    for i in range(n):
        o, l = struct.unpack_from("<ii", d, io_ + i * 8)
        if o < 0 or l < 0:
            return None
        a = bo + o * 2
        if a + l * 2 > len(d):
            return None
        k = (0x7087 * i) & 0xFFFF
        w = struct.unpack_from(f"<{l}H", d, a)
        st.append("".join(map(chr, (x ^ k for x in w))) if l else "")
        akhir = max(akhir, o + l)
    return h, st, (bo, bo + akhir * 2)


def sig_dat_tulis(d, h, st_baru, rentang):
    bo, be = rentang
    blob, idx = bytearray(), []
    for i, s in enumerate(st_baru):
        u = s.encode("utf-16-le", "surrogatepass")
        k = (0x7087 * i) & 0xFFFF
        idx.append((len(blob) // 2, len(u) // 2))
        if u:
            kb = struct.pack("<H", k) * (len(u) // 2)
            u = (int.from_bytes(u, "little") ^ int.from_bytes(kb, "little")).to_bytes(len(u), "little")
        blob += u
    geser = len(blob) - (be - bo)
    out = bytearray(d[:bo]) + blob + d[be:]
    for f in range(1, 33, 2):                     # semua offset bagian setelah blob lama ikut bergeser
        if h[f] >= be:
            struct.pack_into("<i", out, f * 4, h[f] + geser)
    io_ = h[3] + geser if h[3] >= be else h[3]
    for i, (o, l) in enumerate(idx):
        struct.pack_into("<ii", out, io_ + i * 8, o, l)
    return bytes(out)


_RE_SIG_DORONG = re.compile(b"\\x02\\x14\\0\\0\\0(....)([\\x31\\x32])", re.S)


def sig_jenis(d, h, n):
    """Kode adegan: string yang didorong lalu dipakai perintah teks (0x31) atau nama (0x32). -> ({indeks teks}, {indeks nama})"""
    a, uk = h[1], h[2]
    if a < 132 or uk <= 0 or a + uk > len(d):
        return set(), set()
    teks, nama = set(), set()
    for m in _RE_SIG_DORONG.finditer(d, a, a + uk):
        i = _u32(m.group(1), 0)
        if i < n:
            (teks if m.group(2) == b"\x31" else nama).add(i)
    return teks, nama


def sig_pilah(d, h, st):
    """-> {indeks: "T" teks | "N" nama}. Bila kode adegan memuat perintah teks, itulah penentunya; string lain (pilihan,
    judul) tetap dinilai dari isinya. Adegan tanpa perintah teks yang dikenali dinilai dari isinya seluruhnya."""
    teks, nama = sig_jenis(d, h, len(st))
    out = {}
    latin = sum(1 for j in teks if (not JP.search(st[j]) or re.search(r"[\uac00-\ud7af]", st[j])) and " " in st[j].strip())
    latin = latin * 2 > len(teks)                   # adegan berbahasa Latin: pilihannya juga
    for j, s in enumerate(st):
        if j in teks:
            if HURUF.search(s):
                out[j] = "T"
        elif j in nama:
            if s.strip():
                out[j] = "N"
        elif (sig_layak(s) or latin and "_" not in s and (re.match(r"[A-Z][\w'’,-]* [\w'’,.!?\"-]", s) or not s.isascii() and HURUF.search(s))) and not (aset_jp(s) or teks and s.isascii() and " " not in s.strip()):
            nxt = st[j + 1] if j + 1 < len(st) else ""
            pendek = len(s) <= 16 and not RE_SIG_KALIMAT.search(s) and nxt[:1] and nxt[0] in "「『（("
            out[j] = "N" if (not teks and pendek) or (s[:1] == "【" and s[-1:] == "】") else "T"
    return out


def sig_layak(s):
    """String tampilan (dialog/nama/pilihan), bukan pengenal internal (nama scene, file, font, label)."""
    t = s.strip()
    if not t or not RE_SIG_JP.search(t):
        return bool(t) and teks_lain_vn(t)
    kal = bool(RE_SIG_KALIMAT.search(t))
    if re.match(r"^[0-9０-９]{1,4}[._．＿]\S*$", t) and not re.search(r"[。、！？!?「」『』]", t):
        return False                               # nama scene tujuan lompatan ("01.プロローグ")
    if not kal:
        if "\\" in t or "/" in t or "_" in t:
            return False
        if len(t) <= 32 and RE_SIG_FONT.search(t):
            return False
        if len(t) == 1:
            return False
    return True


def sig_cek(d, isi):
    return any(f.lower() == "scene.pck" for f in isi) and any(f.lower() in ("gameexe.dat", "siglusengine.exe") or
                                                             f.lower().endswith(".exe") for f in isi)


def _sig_pck_path(pr):
    for f in os.listdir(pr.root):
        if f.lower() == "scene.pck":
            return os.path.join(pr.root, f)
    raise RuntimeError("Scene.pck tidak ditemukan")


def sig_muat(pr):
    """-> (path_pck, path_bersih, kepala, nama[], blob[], kunci, dat[] (None bila gagal))"""
    p = _sig_pck_path(pr)
    src = pr.cadangkan(p)
    h, nama, blobs, awal = sig_pck_baca(src)
    k = sig_kunci_game(pr, h, blobs)
    dats = []
    for b in blobs:
        try:
            dats.append(_sig_buka_blob(b, k))
        except Exception:
            dats.append(None)
    return p, src, h, nama, blobs, k, dats, awal


def _sig_nama_scene(nama, i):
    return (nama[i] or f"_scene{i:04d}") + ".ss"


def sig_ekstrak(pr):
    try:
        _p, _s, _h, nama, _b, _k, dats, _a = sig_muat(pr)
    except (ValueError, struct.error, IndexError) as ex:
        lewati_berkas(pr, os.path.basename(_sig_pck_path(pr)), ex, "semua dialog")
        return []
    entries, nama_ada, gagal = [], {}, 0
    for i, d in enumerate(dats):
        r = sig_dat_urai(d) if d else None
        if not r:
            gagal += 1
            continue
        hh, st, _rg = r
        pilah = sig_pilah(d, hh, st)
        rel = _sig_nama_scene(nama, i)
        nm_aktif = None
        for j, s in enumerate(st):
            if j not in pilah:
                continue
            if pilah[j] == "N":
                isi = s.strip("【】")
                nm_aktif = isi
                if isi not in nama_ada:
                    nama_ada[isi] = entri("nama tokoh", f"nama:{isi}", isi, "nama")
                continue
            e = entri(rel, f"S{j}", s, "dialog")
            if nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    if gagal:
        print(f"  [!] {gagal} scene tidak bisa dibaca dan dilewati.")
    return entries + list(nama_ada.values())


def sig_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_SIGLUS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    p, _src, h, nama, blobs, k, dats, awal = sig_muat(pr)
    baru_blob, n = list(blobs), 0
    for i, d in enumerate(dats):
        r = sig_dat_urai(d) if d else None
        if not r:
            continue
        hh, st, rg = r
        daftar = per_file.get(_sig_nama_scene(nama, i), {})
        pilah = sig_pilah(d, hh, st)
        st2, ubah = list(st), 0
        for j, s in enumerate(st):
            if s.strip("【】") in tl_nama and j in pilah and (pilah[j] == "N" or f"S{j}" not in daftar):
                isi = s.strip("【】")
                st2[j] = s.replace(isi, tl_nama[isi], 1)
                ubah += st2[j] != s
                continue
            e = daftar.get(f"S{j}")
            if not e:
                continue
            tl = terjemahan_valid(e, KODE_SIGLUS, lap)
            if tl is None:
                continue
            lap.dipakai += 1
            if "\r\n" in s:
                tl = tl.replace("\r\n", "\n").replace("\n", "\r\n")
            if tl != s:
                st2[j] = tl
                ubah += 1
        if not ubah:
            continue
        dat = sig_dat_tulis(d, hh, st2, rg)
        b = _xor_ulang(lzss_sig_kemas(dat), SIG_MUDAH)
        baru_blob[i] = _xor_ulang(b, k) if k else b
        n += 1
    if not n:
        return 0
    out = bytearray(awal)
    pos = 0
    for i, b in enumerate(baru_blob):
        struct.pack_into("<II", out, h[17] + i * 8, pos, len(b))
        pos += len(b)
    tmp = p + ".sementara"
    with open(tmp, "wb") as f:
        f.write(out)
        for b in baru_blob:
            f.write(b)
    os.replace(tmp, p)
    print(f"  Scene.pck: {n} scene diperbarui (asli aman di _asli/).")
    return n


