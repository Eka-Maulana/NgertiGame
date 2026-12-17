# Bagian dari penerjemah.py (vn_umum). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# ENGINE VISUAL NOVEL TAMBAHAN (tahap 1): NScripter/ONScripter, Artemis, BGI/Ethornell, WillPlus/AdvHD, SiglusEngine,
# KiriKiri Z .scn (PSB, dipakai engine KIRIKIRI).
# Ditulis sendiri. Tata letak arsip Artemis (.pfs) dan BGI (.arc, kompresi DSC) mengikuti dokumentasi format
# di GARbro (lisensi MIT, (c) morkt). Prinsip: sumber selalu dibaca dari salinan ASLI, hasil ditulis ke folder game.
# ==========================================================
KODE_NSCRIPTER = re.compile(r"!s\d+|!sd|!w\d+|!d\d+|#[0-9A-Fa-f]{6}|[@\\]|[%$](?:\d+|[A-Za-z_]\w*)|/$", re.M)
KODE_ARTEMIS = re.compile(r"<#\d+>")
KODE_BGI = re.compile(r"<[^<>\n]{1,40}>|\\[nrt]")


def tulis_atomik(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".sementara"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _u32(b, p):
    return int.from_bytes(b[p:p + 4], "little")


def teks_sjis_aman(s, enc="cp932"):
    """Huruf yang tidak ada di Shift-JIS diganti padanan ASCII-nya (é -> e), sisanya '?'."""
    out = []
    for ch in s:
        try:
            ch.encode(enc)
            out.append(ch)
        except UnicodeEncodeError:
            out.append(unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode() or "?")
    return "".join(out)


def _dekode_teks(raw):
    """-> (teks, encoding, bom). utf-8 bila valid (dan ada huruf non-ASCII), selain itu cp932. Byte aneh dipertahankan."""
    bom = raw.startswith(b"\xef\xbb\xbf")
    if bom:
        raw = raw[3:]
    if bom or any(b > 0x7f for b in raw[:65536]):
        try:
            return raw.decode("utf-8"), "utf-8", bom
        except UnicodeDecodeError:
            pass
    return raw.decode("cp932", "surrogateescape"), "cp932", bom


def _enkode_teks(teks, enc, bom):
    if enc == "cp932":
        return teks.encode("cp932", "surrogateescape")
    return (b"\xef\xbb\xbf" if bom else b"") + teks.encode("utf-8", "surrogateescape")


