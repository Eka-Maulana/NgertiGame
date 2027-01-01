"""LZ4 block (murni Python): cukup untuk membuka & menyimpan bundle Unity. Lebih lambat dari versi C."""


class LZ4BlockError(Exception):
    pass


# Diisi penerjemah (unitypy()) dengan inti Rust bila ada: f(src, dst, mulai, ukuran) -> jumlah byte. Jauh lebih cepat
# (HP tidak panas) dan hasil ditulis langsung ke penampung seukuran hasil, tanpa bytearray yang terus membesar.
PEMBUKA_KE = None
# Sama untuk menyimpan: f(data) -> blok LZ4, atau None bila gagal (dilanjutkan jalur Python di bawah).
PENGEMAS = None


def decompress_ke(src, dst, mulai, ukuran):
    """Buka ke dst[mulai:mulai+ukuran]. -> True bila berhasil lewat inti Rust (False: pakai decompress biasa)."""
    if PEMBUKA_KE is None or ukuran <= 0:
        return False
    try:
        return PEMBUKA_KE(src, dst, mulai, ukuran) == ukuran
    except ValueError:
        return False


def decompress(src, uncompressed_size=-1, return_bytearray=False, dict=None):
    if PEMBUKA_KE is not None and uncompressed_size and uncompressed_size > 0:
        out = bytearray(uncompressed_size)
        if decompress_ke(src, out, 0, uncompressed_size):
            return out if return_bytearray else bytes(out)
        out = None
    src = memoryview(src if isinstance(src, (bytes, bytearray)) else bytes(src))
    n = len(src)
    if uncompressed_size is None or uncompressed_size < 0:
        if n < 4:
            raise LZ4BlockError("data terlalu pendek")
        uncompressed_size = int.from_bytes(src[:4], "little")
        src = src[4:]
        n -= 4
    out = bytearray()
    i = 0
    while i < n:
        tok = src[i]
        i += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                b = src[i]
                i += 1
                lit += b
                if b != 255:
                    break
        out += src[i:i + lit]
        i += lit
        if i >= n:
            break
        off = src[i] | (src[i + 1] << 8)
        i += 2
        if off == 0:
            raise LZ4BlockError("offset 0")
        ml = tok & 15
        if ml == 15:
            while True:
                b = src[i]
                i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        start = len(out) - off
        if start < 0:
            raise LZ4BlockError("offset di luar data")
        if off >= ml:
            out += out[start:start + ml]
        else:
            for k in range(ml):
                out.append(out[start + k])
    if uncompressed_size and len(out) != uncompressed_size:
        raise LZ4BlockError(f"ukuran hasil {len(out)} != {uncompressed_size}")
    return out if return_bytearray else bytes(out)


def _panjang(n):
    out = bytearray()
    while n >= 255:
        out.append(255)
        n -= 255
    out.append(n)
    return out


def compress(source, mode="default", acceleration=1, compression=0, store_size=True, return_bytearray=False):
    data = bytes(source)
    n = len(data)
    out = bytearray()
    if store_size:
        out += n.to_bytes(4, "little")
    if PENGEMAS is not None and n:
        k = PENGEMAS(data)
        if k:
            out += k
            return out if return_bytearray else bytes(out)
    tabel = {}
    anchor = i = 0
    batas = n - 12          # 5 byte terakhir wajib literal, match terakhir mulai <= n-12
    while i < batas:
        k = data[i:i + 4]
        j = tabel.get(k)
        tabel[k] = i
        if j is None or i - j > 65535:
            i += 1
            continue
        ml = 4
        while i + ml < n - 5 and data[j + ml] == data[i + ml]:
            ml += 1
        lit = i - anchor
        tok = (min(lit, 15) << 4) | min(ml - 4, 15)
        out.append(tok)
        if lit >= 15:
            out += _panjang(lit - 15)
        out += data[anchor:i]
        off = i - j
        out += bytes((off & 255, off >> 8))
        if ml - 4 >= 15:
            out += _panjang(ml - 4 - 15)
        i += ml
        anchor = i
    lit = n - anchor
    out.append(min(lit, 15) << 4)
    if lit >= 15:
        out += _panjang(lit - 15)
    out += data[anchor:]
    return out if return_bytearray else bytes(out)
