# Bagian dari penerjemah.py (vn_fvp). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- FVP / Favorite (.hcb)
# Skrip .hcb lepas di folder game: u32 panjang_kode, instruksi sampai panjang_kode, u32 alamat skrip utama, lalu data
# tambahan (judul, daftar syscall). Teks = operand pushstring (0x0E: u8 panjang termasuk NUL). Alamat call/jmp/jmpcond
# (0x02/0x06/0x07) mutlak dan dihitung ulang; begitu pula pushint (0x0A) tepat sebelum syscall ThreadStart.
KODE_FVP = re.compile(r"\\[nrt]|%[A-Za-z]")
_FVP_OPS = {0x00: "", 0x01: "BB", 0x02: "D", 0x03: "W", 0x04: "", 0x05: "", 0x06: "D", 0x07: "D", 0x08: "", 0x09: "",
            0x0A: "D", 0x0B: "W", 0x0C: "B", 0x0D: "D", 0x0E: "S", 0x0F: "W", 0x10: "B", 0x11: "W", 0x12: "B",
            0x13: "", 0x14: "", 0x15: "W", 0x16: "B", 0x17: "W", 0x18: "B"}
for _k in list(range(0x19, 0x28)) + [0x33, 0x3F, 0x40, 0xB3, 0xB8, 0xD8, 0xF0, 0x52, 0x9E]:
    _FVP_OPS[_k] = ""
RE_FVP_ID = re.compile(r"^[\x20-\x7e]*$")


def hcb_urai(b):
    """-> (instruksi [(pos, op, akhir, (awal_str, panjang)|None)], panjang_kode, id_ThreadStart)"""
    sl = _u32(b, 0)
    if sl < 5 or sl + 4 > len(b):
        raise ValueError("bukan skrip HCB")
    ins, p = [], 4
    while p < sl:
        op = b[p]
        sig = _FVP_OPS.get(op)
        if sig is None:
            raise ValueError(f"opcode HCB tidak dikenal 0x{op:02x} di 0x{p:x}")
        q, st = p + 1, None
        for c in sig:
            if c == "B":
                q += 1
            elif c == "W":
                q += 2
            elif c == "D":
                q += 4
            else:
                ln = b[q]
                if ln < 1 or q + 1 + ln > len(b) or b[q + ln] != 0:
                    raise ValueError(f"string HCB rusak di 0x{p:x}")
                st = (q + 1, ln - 1)
                q += 1 + ln
        if q > sl:
            raise ValueError("instruksi melewati batas kode")
        ins.append((p, op, q, st))
        p = q
    ts = -1
    try:
        off = sl + 10
        off += 1 + b[off]
        n = b[off] | (b[off + 1] << 8)
        off += 2
        for i in range(n):
            ln = b[off + 1]
            if b[off + 2:off + 1 + ln] == b"ThreadStart":
                ts = i
            off += 2 + ln
    except IndexError:
        pass
    return ins, sl, ts


def _fvp_teks(raw):
    s = raw.decode(enc_vn(), "replace")
    if not s.strip() or RE_FVP_ID.match(s) and not ucapan_latin(s) and not (" " in s.strip() and re.search(r"[A-Za-z]{2}", s)):
        return None                                # pengenal ASCII (nama file, label) dilewati
    return s


HCB_POTONG = []                                    # teks yang melewati batas 253 byte pada Inject terakhir


def hcb_tulis(b, ganti):
    """ganti {nomor_instruksi: teks_baru}"""
    ins, sl, ts = hcb_urai(b)
    kode, peta, perbaiki = bytearray(), {}, []
    for i, (p, op, q, st) in enumerate(ins):
        peta[p] = 4 + len(kode)
        if i in ganti:
            nb = teks_sjis_aman(ganti[i].replace("\r\n", "\n")).encode(enc_vn(), "replace")
            if len(nb) > 253:                       # panjang string HCB satu byte
                HCB_POTONG.append(ganti[i])
                nb = potong_byte(nb, 253, enc_vn())
            kode += bytes([op, len(nb) + 1]) + nb + b"\0"
            continue
        if op in (0x02, 0x06, 0x07):
            perbaiki.append(4 + len(kode) + 1)
        if op == 0x03 and i and ts >= 0 and (b[p + 1] | (b[p + 2] << 8)) == ts and ins[i - 1][1] == 0x0A:
            perbaiki.append(peta[ins[i - 1][0]] + 1)
        kode += b[p:q]
    baru_sl = 4 + len(kode)
    peta[sl] = baru_sl
    out = bytearray(struct.pack("<I", baru_sl)) + kode + b[sl:]
    for pos in perbaiki:
        lama = _u32(out, pos)
        if lama not in peta:
            raise ValueError(f"alamat 0x{lama:x} tidak menuju awal instruksi")
        struct.pack_into("<I", out, pos, peta[lama])
    utama = _u32(out, baru_sl)
    if utama in peta:
        struct.pack_into("<I", out, baru_sl, peta[utama])
    return bytes(out)


def fvp_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".hcb"):
            try:
                hcb_urai(_baca(os.path.join(d, f), "rb"))
                return True
            except Exception:
                catat_galat_diam()
    return False


def fvp_sumber(pr):
    out = []
    for f in sorted(os.listdir(pr.root)):
        if f.lower().endswith(".hcb") and os.path.isfile(os.path.join(pr.root, f)):
            out.append((f, _baca(pr.cadangkan(os.path.join(pr.root, f)), "rb")))
    return out


def fvp_ekstrak(pr):
    entries = []
    for rel, b in fvp_sumber(pr):
        ins, _sl, _ts = hcb_urai(b)
        nm_aktif = None
        nama = nama_sebelum_dialog([(i, b[x[3][0]:x[3][0] + x[3][1]].decode(enc_vn(), "replace")) for i, x in enumerate(ins) if x[3]])
        for i, (p, op, q, st) in enumerate(ins):
            if not st:
                continue
            s = _fvp_teks(b[st[0]:st[0] + st[1]])
            if i in nama:
                s = nm_aktif = b[st[0]:st[0] + st[1]].decode(enc_vn(), "replace")
            if s is None or aset_jp(s):
                continue
            # nama tokoh: string pendek tanpa tanda baca yang langsung disusul kalimat
            if len(s) <= 12 and not re.search(r"[。、！？「」…]", s):
                nxt = next((ins[k][3] for k in range(i + 1, min(i + 4, len(ins))) if ins[k][3]), None)
                if nxt and b[nxt[0]:nxt[0] + 2].decode(enc_vn(), "ignore")[:1] in "「『（":
                    nm_aktif = s
            e = entri(rel, f"S{i}", s.replace("\r\n", "\n"), "dialog")
            if nm_aktif and nm_aktif != s:
                e["pembicara"] = nm_aktif
                nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries


def fvp_inject(pr, entries, lap):
    per_file, n = {}, 0
    HCB_POTONG.clear()
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    for rel, b in fvp_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        ins, _sl, _ts = hcb_urai(b)
        ganti = {}
        for i, (p, op, q, st) in enumerate(ins):
            e = daftar.get(f"S{i}") if st else None
            tl = terjemahan_valid(e, KODE_FVP, lap) if e else None
            if tl is not None:
                lap.dipakai += 1
                if tl != e["original"]:
                    ganti[i] = tl
        if ganti:
            try:
                baru = hcb_tulis(b, ganti)
            except (ValueError, struct.error) as ex:        # skrip rusak: dibiarkan apa adanya
                print(f"[SKIP] {rel}: {ex}")
                continue
            tulis_atomik(os.path.join(pr.root, rel), baru)
            n += 1
            print(f"  {rel}: {len(ganti)} teks diganti, alamat lompatan dihitung ulang.")
    if HCB_POTONG:
        print(f"  [!] FVP: {len(HCB_POTONG)} teks melewati batas 253 byte mesin ini dan dipotong di batas kata, mis. "
              f"\"{HCB_POTONG[0][:60]}\". Persingkat terjemahannya di editor.")
    return n


