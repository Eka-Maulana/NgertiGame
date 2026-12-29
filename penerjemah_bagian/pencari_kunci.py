# ==========================================================================================
# PENCARI KUNCI: cari, pecahkan, dan uji kunci enkripsi game untuk semua engine yang didukung.
# Hanya membaca file game. Setiap kunci diuji dengan membuka datanya; yang lolos = "terverifikasi".
#   - kunci yang tersimpan (System.json, header arsip, resource exe, file kunci)
#   - kunci yang ditebak dari isi (teks-diketahui: kepala PNG, "UnityFS", indeks RPA, LZSS Siglus)
#   - mode mendalam: kunci AES-256 Godot (.pck) & Unreal (.pak) dicari di exe lalu diuji pada arsipnya
# Tidak membobol DRM, lisensi, atau perlindungan online.
# ==========================================================================================

# ---------- AES (murni Python, cukup untuk menguji kandidat kunci) ----------
def _aes_tabel():
    sbox = [0] * 256
    p = q = 1
    while True:
        p = (p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)) & 0xFF
        q ^= (q << 1) & 0xFF
        q ^= (q << 2) & 0xFF
        q ^= (q << 4) & 0xFF
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q ^ ((q << 1) | (q >> 7)) & 0xFF ^ ((q << 2) | (q >> 6)) & 0xFF ^ ((q << 3) | (q >> 5)) & 0xFF \
            ^ ((q << 4) | (q >> 4)) & 0xFF
        sbox[p] = (x ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63
    inv = [0] * 256
    for i, v in enumerate(sbox):
        inv[v] = i

    def xt(a):
        return ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF

    def mul(a, b):
        r = 0
        while b:
            if b & 1:
                r ^= a
            a, b = xt(a), b >> 1
        return r
    te = [(mul(s, 2) << 24) | (s << 16) | (s << 8) | mul(s, 3) for s in sbox]
    td = [(mul(s, 14) << 24) | (mul(s, 9) << 16) | (mul(s, 13) << 8) | mul(s, 11) for s in inv]
    return sbox, inv, te, td


_AES = None


def _aes():
    global _AES
    if _AES is None:
        sb, inv, te, td = _aes_tabel()
        r = lambda t, n: [((x >> n) | (x << (32 - n))) & 0xFFFFFFFF for x in t]
        _AES = (sb, inv, (te, r(te, 8), r(te, 16), r(te, 24)), (td, r(td, 8), r(td, 16), r(td, 24)))
    return _AES


def aes_kunci(k):
    """Jadwal kunci AES-128/192/256 -> daftar kata 32-bit."""
    sb = _aes()[0]
    nk = len(k) // 4
    nr = nk + 6
    w = [int.from_bytes(k[4 * i:4 * i + 4], "big") for i in range(nk)]
    rc = 1
    for i in range(nk, 4 * (nr + 1)):
        t = w[i - 1]
        if i % nk == 0:
            t = ((t << 8) | (t >> 24)) & 0xFFFFFFFF
            t = (sb[t >> 24] << 24) | (sb[(t >> 16) & 255] << 16) | (sb[(t >> 8) & 255] << 8) | sb[t & 255]
            t ^= rc << 24
            rc = ((rc << 1) ^ (0x1B if rc & 0x80 else 0)) & 0xFF
        elif nk > 6 and i % nk == 4:
            t = (sb[t >> 24] << 24) | (sb[(t >> 16) & 255] << 16) | (sb[(t >> 8) & 255] << 8) | sb[t & 255]
        w.append(w[i - nk] ^ t)
    return w


def aes_enkrip_blok(w, b):
    sb, _, (t0, t1, t2, t3), _ = _aes()
    nr = len(w) // 4 - 1
    s = [int.from_bytes(b[4 * i:4 * i + 4], "big") ^ w[i] for i in range(4)]
    for r in range(1, nr):
        k = 4 * r
        s = [t0[s[i] >> 24] ^ t1[(s[(i + 1) % 4] >> 16) & 255] ^ t2[(s[(i + 2) % 4] >> 8) & 255]
             ^ t3[s[(i + 3) % 4] & 255] ^ w[k + i] for i in range(4)]
    k = 4 * nr
    out = b""
    for i in range(4):
        v = (sb[s[i] >> 24] << 24) | (sb[(s[(i + 1) % 4] >> 16) & 255] << 16) | (sb[(s[(i + 2) % 4] >> 8) & 255] << 8) \
            | sb[s[(i + 3) % 4] & 255]
        out += (v ^ w[k + i]).to_bytes(4, "big")
    return out


def _aes_kunci_dekrip(w):
    _, _, _, (d0, d1, d2, d3) = _aes()
    sb = _aes()[0]
    nr = len(w) // 4 - 1
    dw = list(w[4 * nr:4 * nr + 4])
    for r in range(nr - 1, 0, -1):
        for i in range(4):
            x = w[4 * r + i]
            dw.append(d0[sb[x >> 24]] ^ d1[sb[(x >> 16) & 255]] ^ d2[sb[(x >> 8) & 255]] ^ d3[sb[x & 255]])
    dw += w[0:4]
    return dw


def aes_dekrip_blok(w, b):
    """Dekripsi satu blok (ECB). w = jadwal kunci dari aes_kunci."""
    _, inv, _, (d0, d1, d2, d3) = _aes()
    dw = _aes_kunci_dekrip(w)
    nr = len(w) // 4 - 1
    s = [int.from_bytes(b[4 * i:4 * i + 4], "big") ^ dw[i] for i in range(4)]
    for r in range(1, nr):
        k = 4 * r
        s = [d0[s[i] >> 24] ^ d1[(s[(i + 3) % 4] >> 16) & 255] ^ d2[(s[(i + 2) % 4] >> 8) & 255]
             ^ d3[s[(i + 1) % 4] & 255] ^ dw[k + i] for i in range(4)]
    k = 4 * nr
    out = b""
    for i in range(4):
        v = (inv[s[i] >> 24] << 24) | (inv[(s[(i + 3) % 4] >> 16) & 255] << 16) | (inv[(s[(i + 2) % 4] >> 8) & 255] << 8) \
            | inv[s[(i + 1) % 4] & 255]
        out += (v ^ dw[k + i]).to_bytes(4, "big")
    return out


def aes_cfb_dekrip(kunci, iv, data):
    """AES-CFB128 (dipakai FileAccessEncrypted Godot)."""
    w = aes_kunci(kunci)
    out, prev = bytearray(), iv
    for i in range(0, len(data), 16):
        c = data[i:i + 16]
        ks = aes_enkrip_blok(w, prev)
        out += bytes(a ^ b for a, b in zip(c, ks))
        prev = c if len(c) == 16 else prev
    return bytes(out)


# ---------- kandidat kunci dari exe ----------
def _pe_bagian(raw):
    """Bagian PE/ELF -> [(nama, awal, akhir)] di dalam berkas."""
    out = []
    try:
        if raw[:2] == b"MZ":
            pe = struct.unpack_from("<I", raw, 0x3C)[0]
            if raw[pe:pe + 4] == b"PE\0\0":
                n = struct.unpack_from("<H", raw, pe + 6)[0]
                opt = struct.unpack_from("<H", raw, pe + 20)[0]
                p = pe + 24 + opt
                for i in range(n):
                    nm = raw[p:p + 8].rstrip(b"\0").decode("latin-1")
                    uk, off = struct.unpack_from("<II", raw, p + 16)
                    out.append((nm, off, min(len(raw), off + uk)))
                    p += 40
        elif raw[:4] == b"\x7fELF" and raw[4] == 2:
            shoff = struct.unpack_from("<Q", raw, 0x28)[0]
            shent, shnum, shstr = struct.unpack_from("<HHH", raw, 0x3A)
            sh = [struct.unpack_from("<IIQQQQ", raw, shoff + i * shent) for i in range(shnum)]
            strtab = sh[shstr][4]
            for nmo, _t, _f, _a, off, uk in sh:
                e = raw.find(b"\0", strtab + nmo)
                out.append((raw[strtab + nmo:e].decode("latin-1"), off, min(len(raw), off + uk)))
    except (struct.error, IndexError):
        return []
    return out


def _pk_acak(w):
    return len(set(w)) >= 20 and w.count(0) <= 3


def kandidat_kunci_exe(raw, bagian=(".data", ".rdata", "data", ".rodata"), langkah=4, batas=400000):
    """Urutan 32 byte bernilai acak di bagian data exe (kunci yang ditanam apa adanya)."""
    sek = rentang_data_exe(raw, bagian)
    lihat, n = set(), 0
    for a, b in sek:
        for i in range(a - a % langkah, b - 32, langkah):
            w = raw[i:i + 32]
            if _pk_acak(w) and w not in lihat:
                lihat.add(w)
                yield w
                n += 1
                if n >= batas:
                    return


def rentang_data_exe(raw, bagian=(".data", ".rdata", "data", ".rodata")):
    return [(a, b) for n, a, b in _pe_bagian(raw) if n in bagian and b > a] or [(0, len(raw))]


def cari_kunci_aes_exe(raw, mode, blok, maju, label, langkah=4, batas=400000):
    """Kunci AES-256 di bagian data exe yang lolos uji `mode` (1 indeks Godot, 2 file Godot, 3 Unreal) -> bytes/None.
    Pakai inti Rust bila ada (ratusan kali lebih cepat); bila tidak, jalur Python dengan hasil sama."""
    rentang = rentang_data_exe(raw)
    if inti_rust() and inti_rust().ada("kunci_aes_cari"):
        maju(f"{label}: memindai exe (inti Rust)")
        try:
            pos, _ = inti_rust().kunci_aes_cari(raw, rentang, langkah, mode, blok, batas)
            return raw[pos:pos + 32] if pos is not None else None
        except ValueError:
            catat_galat_diam()
    uji = (lambda k: _ue_uji(blok, k)) if mode == 3 else \
        (lambda k: _gd_uji(("indeks" if mode == 1 else "file", blok[:16], blok[16:32]), k))
    for i, k in enumerate(kandidat_kunci_exe(raw, langkah=langkah, batas=batas)):
        if i % 2000 == 0:
            maju(f"{label}: menguji kandidat kunci {i}")
        if uji(k):
            return k
    return None


_RE_MOV_IMM = [  # kunci yang dirakit lewat instruksi mov [reg+off], imm32 (pola Unreal / alat AESKey)
    re.compile(rb"\xC7\x01(....)" + rb"".join(rb"\xC7\x41" + bytes([o]) + rb"(....)" for o in range(4, 32, 4)), re.S),
    re.compile(rb"(?:\xC7\x45([\x00-\xff])(....)){8}", re.S),
    re.compile(rb"(?:\xC7\x44\x24([\x00-\xff])(....)){8}", re.S),
]


def kandidat_kunci_kode(raw, batas=20000):
    out = []
    m0 = _RE_MOV_IMM[0]
    for m in m0.finditer(raw):
        out.append(b"".join(m.groups()))
        if len(out) >= batas:
            return out
    for pola, lebar in ((rb"\xC7\x45", 7), (rb"\xC7\x44\x24", 8)):
        for m in re.finditer(rb"(?:" + pola + rb"[\x00-\xff]....){8}", raw, re.S):
            blok = m.group(0)
            pot = [(blok[i + lebar - 5], blok[i + lebar - 4:i + lebar]) for i in range(0, len(blok), lebar)]
            offs = [o for o, _ in pot]
            if all((offs[i + 1] - offs[i]) & 0xFF == 4 for i in range(7)):
                out.append(b"".join(v for _, v in pot))
                if len(out) >= batas:
                    return out
    return [k for k in out if _pk_acak(k)]


# ---------- hasil ----------
STATUS_KUNCI = {"terverifikasi": "Terverifikasi", "kandidat": "Kandidat", "bawaan": "Kunci bawaan",
                "polos": "Tidak terenkripsi", "gagal": "Belum ditemukan"}


def _hasil(engine, jenis, kunci, status, sumber, catatan="", files=None, isian=""):
    files = list(files or [])
    return {"engine": engine, "jenis": jenis, "kunci": kunci, "status": status, "status_nama": STATUS_KUNCI[status],
            "sumber": sumber, "catatan": catatan, "jumlah_file": len(files), "file": files[:50], "isian": isian}


def _rel(root, p):
    try:
        return os.path.relpath(p, root).replace(os.sep, "/")
    except ValueError:
        return os.path.basename(p)


def _jalan(root, cocok, maks=20000):
    out = []
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if not d.startswith(("_", ".")) or d == "_Data"]
        for f in fs:
            if cocok(f.lower()):
                out.append(os.path.join(r, f))
                if len(out) >= maks:
                    return out
    return out


def _awal(p, n):
    with open(p, "rb") as f:
        return f.read(n)


# ---------- RPG Maker MV/MZ ----------
KEPALA_PNG = bytes.fromhex("89504E470D0A1A0A0000000D49484452")


def _pk_mv(root, maju):
    out = []
    aset = _jalan(root, lambda f: f.endswith((".rpgmvp", ".png_", ".rpgmvo", ".ogg_", ".rpgmvm", ".m4a_")))
    data = ci(root, "data") or ci(ci(root, "www") or root, "data")
    sysf = ci(data, "System.json") if data else None
    k_sys = None
    if sysf:
        try:
            k_sys = baca_json(sysf).get("encryptionKey") or None
        except Exception:
            k_sys = None
    if not aset:
        out.append(_hasil("RPG Maker MV/MZ", "Kunci aset (encryptionKey)", k_sys or "", "polos", "System.json",
                          "Tidak ada gambar/suara terenkripsi; kunci tidak diperlukan."))
        return out
    png = [p for p in aset if p.lower().endswith((".rpgmvp", ".png_"))]
    tebak = None
    for p in png[:40]:
        b = _awal(p, 32)
        if len(b) == 32 and b[:5] == b"RPGMV":
            k = bytes(x ^ y for x, y in zip(b[16:32], KEPALA_PNG))
            tebak = tebak or k
    def cocok(k):
        n = 0
        for p in png[:40]:
            b = _awal(p, 32)
            if len(b) == 32 and bytes(x ^ y for x, y in zip(b[16:32], k)) == KEPALA_PNG:
                n += 1
        return n
    rel = [_rel(root, p) for p in aset]
    if k_sys and (not png or cocok(bytes.fromhex(k_sys)) > 0):
        out.append(_hasil("RPG Maker MV/MZ", "Kunci aset (encryptionKey)", k_sys,
                          "terverifikasi" if png else "kandidat", "data/System.json",
                          "Cocok dengan kepala PNG terenkripsi." if png else "Belum diuji: tidak ada gambar terenkripsi.",
                          rel, isian=k_sys))
    elif tebak:
        catat = "Dipulihkan dari kepala PNG terenkripsi (teks-diketahui)."
        if k_sys:
            catat += f" Kunci di System.json ({k_sys}) palsu atau salah."
        out.append(_hasil("RPG Maker MV/MZ", "Kunci aset (encryptionKey)", tebak.hex(),
                          "terverifikasi" if cocok(tebak) >= min(2, len(png)) else "kandidat", _rel(root, png[0]), catat,
                          rel, isian=tebak.hex()))
    else:
        out.append(_hasil("RPG Maker MV/MZ", "Kunci aset (encryptionKey)", "", "gagal", "",
                          "Hanya suara terenkripsi dan System.json tanpa kunci; kepala Ogg tidak cukup untuk 16 byte kunci.",
                          rel))
    return out


# ---------- RPG Maker XP/VX/Ace ----------
def _pk_rgss(root, maju):
    out = []
    for p in _jalan(root, lambda f: f.endswith((".rgssad", ".rgss2a", ".rgss3a"))):
        with open(p, "rb") as f:
            buf = f.read()
        try:
            d = rgss_indeks(buf)
            ok = d and all(0 < len(n) < 512 and o + s <= len(buf) for n, o, s, _ in d)
        except Exception:
            ok, d = False, []
        if buf[7:8] == b"\x03":
            k = (struct.unpack_from("<I", buf, 8)[0] * 9 + 3) & M32
            jenis, sumber = "Kunci RGSS3A (dari header)", "header arsip"
        else:
            k, jenis, sumber = 0xDEADCAFE, "Kunci RGSSAD v1", "kunci bawaan RPG Maker"
        out.append(_hasil("RPG Maker XP/VX/Ace", jenis, f"{k:08X}", "terverifikasi" if ok else "gagal", sumber,
                          f"{len(d)} file di {_rel(root, p)} terbaca." if ok else "Indeks tidak terbaca: arsip diubah game.",
                          [n for n, *_ in d]))
    return out


# ---------- Ren'Py ----------
def _pk_renpy(root, maju):
    out, std = [], []
    for p in _jalan(root, lambda f: f.endswith(".rpa") or f.endswith(".rpi")):
        try:
            info = rpa_kepala_tebak(p)
        except Exception as e:
            out.append(_hasil("Ren'Py", "Kunci indeks RPA", "", "gagal", _rel(root, p),
                              f"Header tidak dikenal ({e}). Game ini kemungkinan memakai archive_handlers sendiri."))
            continue
        if info["standar"]:
            std.append(p)
            continue
        idx = rpa_indeks(p)
        out.append(_hasil("Ren'Py", "Kunci indeks RPA (header diubah)", f"{info['kunci']:08x}@{info['offset']:x}",
                          "terverifikasi", _rel(root, p),
                          f"Header '{info['magic']}' bukan RPA standar; kunci & offset indeks ditebak lalu diuji pada "
                          f"{len(idx)} entri. Ambil teks NgertiGame memakainya otomatis.", sorted(idx)))
    if std:
        out.insert(0, _hasil("Ren'Py", "Kunci indeks RPA (header standar)", "di header", "terverifikasi",
                             ", ".join(_rel(root, p) for p in std[:5]),
                             "Kunci tersimpan di header RPA dan dipakai otomatis; tidak ada yang perlu diisi.",
                             [_rel(root, p) for p in std]))
    return out


# ---------- KiriKiri ----------
def _pk_xp3(root, maju):
    out, kunci, polos, gagal, idx_gagal = [], Counter(), [], [], []
    for p in _jalan(root, lambda f: f.endswith(".xp3")):
        try:
            with open(p, "rb") as f:
                files = xp3_indeks(f)
                for nama, (segs, prot) in files.items():
                    if not nama.lower().endswith((".ks", ".tjs", ".csv", ".txt")) or not segs:
                        continue
                    if sum(s[3] for s in segs) > 4 << 20:
                        continue
                    data = xp3_baca(f, segs)
                    r = kiri_coba_buka(data)
                    lbl = _rel(root, p) + "/" + nama
                    if r is None:
                        gagal.append(lbl)
                    elif r[1] is not None:
                        kunci[r[1]] += 1
                        polos.append(lbl)
        except Exception:
            idx_gagal.append(_rel(root, p))
    for k, n in kunci.most_common():
        out.append(_hasil("KiriKiri/KAG", "Kunci XOR 1 byte (entri protected)", f"{k:02x}", "terverifikasi",
                          "isi skrip", f"{n} skrip menjadi teks KAG yang sah setelah di-XOR. Dibuka otomatis saat Ambil teks.",
                          polos))
    if gagal:
        out.append(_hasil("KiriKiri/KAG", "Enkripsi khusus (cxdec / plugin .dll)", "", "gagal", "isi skrip",
                          "Skrip dienkripsi dengan rutin buatan pembuat game di exe/.dll. Kuncinya baru ada saat game berjalan, "
                          "jadi tidak bisa dipecah dari file. Pakai skrip yang sudah terbuka (patch.xp3 / folder polos).",
                          gagal))
    if idx_gagal:
        out.append(_hasil("KiriKiri/KAG", "Indeks XP3 terenkripsi", "", "gagal", ", ".join(idx_gagal[:5]),
                          "Indeks arsip tidak terbaca (format XP3 yang diubah)."))
    if not out:
        out.append(_hasil("KiriKiri/KAG", "Arsip XP3", "", "polos", "", "Skrip tidak terenkripsi."))
    return out


# ---------- Unity ----------
_UNITY_POLOS = b"UnityFS\0"


def unity_tebak_kunci(head):
    """Bundle UnityFS yang di-XOR berulang (1..12 byte) dan/atau diawali byte sampah.
    -> (kunci bytes, awal) ; (b"", n) = hanya sampah ; None bila tidak ditemukan."""
    i = head.find(_UNITY_POLOS, 1)
    if 0 < i:
        return b"", i
    for ver in (7, 6, 8):
        polos = _UNITY_POLOS + bytes([0, 0, 0, ver])
        for n in range(1, 13):
            k = bytes(head[j] ^ polos[j] for j in range(n))
            if any(k) and all(head[j] ^ k[j % n] == polos[j] for j in range(min(len(polos), len(head)))):
                d = xor_terapkan(head[:64], k)
                if re.match(rb"UnityFS\0\0\0\0[\x06-\x08][0-9]\.x\.x\0[0-9]{1,4}\.", d):
                    return k, 0
    for awal in range(1, min(len(head) - 16, 65536)):
        k = head[awal] ^ _UNITY_POLOS[0]
        if k and all(head[awal + j] ^ k == _UNITY_POLOS[j] for j in range(8)):
            return bytes([k]), awal
    return None


def _pk_unity(root, maju):
    out, grup, aneh, polos = [], {}, [], 0
    for p in _jalan(root, lambda f: f.endswith((".bundle", ".unity3d", ".ab", ".assetbundle", ".assets", ".asset", ".bytes", ".dat"))
                     or "." not in f):
        if "streamingassets" not in p.lower() and not p.lower().endswith((".bundle", ".unity3d", ".ab", ".assetbundle")):
            continue
        try:
            head = _awal(p, 65536 + 64)
        except OSError:
            continue
        if len(head) < 64 or head.startswith(TANDA_BUNDLE) or _mirip_serialized(head, os.path.getsize(p)):
            polos += head.startswith(TANDA_BUNDLE)
            continue
        t = unity_tebak_kunci(head)
        if t:
            grup.setdefault((t[0].hex(), t[1]), []).append(_rel(root, p))
        elif p.lower().endswith((".bundle", ".unity3d", ".ab", ".assetbundle")):
            aneh.append(_rel(root, p))
    for (k, awal), fs in sorted(grup.items(), key=lambda x: -len(x[1])):
        isi = (k or "") + (f"@{awal}" if awal else "")
        jenis = (f"Kunci XOR {len(k) // 2} byte" if k else "Byte sampah di depan bundle") + \
                (f" (setelah {awal} byte sampah)" if k and awal else "")
        out.append(_hasil("Unity", jenis, isi, "terverifikasi", fs[0],
                          "Kepala UnityFS utuh setelah dibuka. Ambil teks NgertiGame membukanya otomatis.", fs, isian=isi))
    if aneh:
        out.append(_hasil("Unity", "Enkripsi khusus bundle", "", "gagal", aneh[0],
                          "Bukan XOR berulang/sampah: kemungkinan AES atau rutin game sendiri (kuncinya di kode game).", aneh))
    meta = _jalan(root, lambda f: f == "global-metadata.dat", 3)
    for p in meta:
        h = _awal(p, 8)
        if not h.startswith(b"\xaf\x1b\xb1\xfa"):
            k = xor_cari_kunci(h, b"\xaf\x1b\xb1\xfa")
            out.append(_hasil("Unity", "global-metadata.dat (IL2CPP)", k.hex() if k else "",
                              "kandidat" if k else "gagal", _rel(root, p),
                              "XOR ringan; dicoba otomatis saat Ambil teks." if k else
                              "Metadata IL2CPP dienkripsi rutin khusus (dibuka oleh kode game saat berjalan)."))
    if not out:
        out.append(_hasil("Unity", "Bundle", "", "polos", "", f"{polos} bundle tidak terenkripsi."))
    return out


# ---------- Godot ----------
def _gd_blok_cocok(p0):
    n, sl = struct.unpack_from("<II", p0, 0)
    return 0 < n < 2000000 and 6 < sl < 4096 and p0[8:14] == b"res://"


def _gd_target(pck):
    """-> (jenis, iv, blok_sandi_pertama, posisi) bagian terenkripsi pertama di PCK."""
    with open(pck.path, "rb") as f:
        if pck.terenkripsi:
            pos = pck.awal + (pck.dir_ofs if pck.versi == 3 else 32 + 64)
            f.seek(pos)
            b = f.read(16 + 8 + 16 + 16)
            return "indeks", b[24:40], b[40:56], pos
        for nama, (ofs, uk, md5, fl) in pck.files.items():
            if fl & 1:
                f.seek(ofs)
                b = f.read(56)
                return nama, b[24:40], b[40:56], ofs
    return None


def _gd_uji(t, k):
    w = aes_kunci(k)
    p0 = bytes(a ^ b for a, b in zip(aes_enkrip_blok(w, t[1]), t[2]))
    if t[0] == "indeks":
        return _gd_blok_cocok(p0)
    return p0[:4] in (b"RSRC", b"RSCC", b"GDSC", b"GDST", b"[gd_", b"[gd ", b"[rem", b"[res", b"GST2", b"OggS", b"\x89PNG") or \
        all(0x20 <= c < 0x7F for c in p0[:16])


def _pk_godot(root, maju, mendalam):
    out = []
    for p in [x for x in [gd_cari_pck(root)] if x] + _jalan(root, lambda f: f.endswith(".pck"), 10):
        try:
            pck = Pck(p)
        except Exception:
            continue
        t = _gd_target(pck)
        if not t:
            out.append(_hasil("Godot", "Kunci AES PCK", "", "polos", _rel(root, p), "PCK tidak terenkripsi."))
            break
        sumber = "indeks PCK" if t[0] == "indeks" else f"file {t[0]}"
        if not mendalam:
            out.append(_hasil("Godot", "Kunci AES-256 PCK", "", "gagal", _rel(root, p),
                              f"PCK terenkripsi ({sumber}). Jalankan Mode mendalam untuk mencari kuncinya di exe."))
            break
        exe = [x for x in _jalan(root, lambda f: f.endswith((".exe", ".x86_64", ".x86_32", ".so")), 30)
               if os.path.getsize(x) > 1 << 20]
        ketemu = None
        for e in sorted(exe, key=lambda x: -os.path.getsize(x)):
            with open(e, "rb") as f:
                raw = f.read()
            k = cari_kunci_aes_exe(raw, 1 if t[0] == "indeks" else 2, t[1] + t[2], maju, f"Godot {os.path.basename(e)}")
            if k:
                ketemu = (k, e)
                break
        if ketemu:
            out.append(_hasil("Godot", "Kunci AES-256 PCK (script_encryption_key)", ketemu[0].hex(), "terverifikasi",
                              _rel(root, ketemu[1]),
                              f"Ditemukan di exe dan berhasil membuka {sumber}. Simpan sebagai godot_kunci.txt bila perlu "
                              "membongkar dengan alat lain (gdsdecomp: --key).", [_rel(root, p)], isian=ketemu[0].hex()))
        else:
            out.append(_hasil("Godot", "Kunci AES-256 PCK", "", "gagal", _rel(root, p),
                              "Kunci tidak ditemukan sebagai 32 byte utuh di exe (mungkin disamarkan atau exe dikemas)."))
        break
    return out


# ---------- Unreal ----------
def _ue_footer_mentah(path):
    with open(path, "rb") as f:
        f.seek(0, 2)
        n = f.tell()
        for v, vm, beku, nkom, u8 in _UE_FOOTER:
            uk = _ue_ukuran_footer(v, beku, nkom)
            if uk > n:
                continue
            f.seek(n - uk)
            b = f.read(uk)
            p = 16 if v >= 7 else 0
            enk = bool(b[p]) if v >= 4 else False
            p += 1 if v >= 4 else 0
            mg, ver = struct.unpack_from("<II", b, p)
            if mg == UE_PAK_MAGIC and ver == vm:
                off = struct.unpack_from("<Q", b, p + 8)[0]
                f.seek(off)
                return {"versi": v, "enkrip": enk, "blok": f.read(16)}
    return None


def _ue_uji(blok, k):
    w = aes_kunci(k)
    for varian in (blok, b"".join(blok[i:i + 4][::-1] for i in range(0, 16, 4))):
        p0 = aes_dekrip_blok(w, varian)
        if varian is not blok:
            p0 = b"".join(p0[i:i + 4][::-1] for i in range(0, 16, 4))
        n = struct.unpack_from("<i", p0, 0)[0]
        if 0 < n < 1024 and p0[4:13] == b"../../../" or -1024 < n < 0 and p0[4:10] == b".\0.\0/\0":
            return True
    return False


def _pk_unreal(root, maju, mendalam):
    out = []
    paks = _jalan(root, lambda f: f.endswith(".pak"), 200)
    enk = []
    for p in paks:
        try:
            ft = _ue_footer_mentah(p)
        except Exception:
            ft = None
        if ft and ft["enkrip"]:
            enk.append((p, ft))
    if not paks:
        return out
    if not enk:
        out.append(_hasil("Unreal Engine", "Kunci AES .pak", "", "polos", "", "Indeks .pak tidak terenkripsi."))
        return out
    p, ft = enk[0]
    if not mendalam:
        out.append(_hasil("Unreal Engine", "Kunci AES-256 .pak", "", "gagal", _rel(root, p),
                          f"{len(enk)} .pak terenkripsi. Jalankan Mode mendalam untuk mencari kuncinya di exe."))
        return out
    exe = [x for x in _jalan(root, lambda f: f.endswith(".exe"), 30) if os.path.getsize(x) > 8 << 20]
    ketemu = None
    for e in sorted(exe, key=lambda x: -os.path.getsize(x)):
        maju(f"Unreal: membaca {os.path.basename(e)}")
        with open(e, "rb") as f:
            raw = f.read()
        calon = kandidat_kunci_kode(raw)
        for i, k in enumerate(calon + [None]):
            if k is None:
                break
            if _ue_uji(ft["blok"], k):
                ketemu = (k, e)
                break
        if not ketemu:
            k = cari_kunci_aes_exe(raw, 3, ft["blok"], maju, f"Unreal {os.path.basename(e)}")
            if k:
                ketemu = (k, e)
        if ketemu:
            break
    if ketemu:
        out.append(_hasil("Unreal Engine", "Kunci AES-256 .pak", "0x" + ketemu[0].hex().upper(), "terverifikasi",
                          _rel(root, ketemu[1]),
                          "Berhasil membuka indeks .pak. Bisa dipakai di FModel/UnrealPak/repak (format 0x...).",
                          [_rel(root, x) for x, _ in enk], isian="0x" + ketemu[0].hex().upper()))
    else:
        out.append(_hasil("Unreal Engine", "Kunci AES-256 .pak", "", "gagal", _rel(root, p),
                          "Kunci tidak ditemukan di exe (disamarkan, exe dikemas/terlindungi, atau ada di DLL lain)."))
    return out


# ---------- engine VN dengan kunci tersimpan / turunan ----------
def _pk_siglus(root, maju):
    p = ci(root, "Scene.pck")
    if not p:
        return []
    h, nama, blobs, _ = sig_pck_baca(p)
    if not h[21]:
        return [_hasil("SiglusEngine", "Kunci exe Scene.pck", "", "polos", "Scene.pck",
                       "Scene.pck hanya memakai kunci bawaan; kunci exe tidak diperlukan.")]
    for f in ("siglus_kunci.txt",):
        q = ci(root, f)
        if q:
            k = sig_kunci_teks(_baca(q, encoding="utf-8", errors="replace"))
            if k and all(_sig_cek_utuh(b, k) for b in blobs[:20] if len(b) >= 32):
                return [_hasil("SiglusEngine", "Kunci exe Scene.pck (16 byte)", k.hex(), "terverifikasi", f,
                               "Kunci dari file kunci cocok dengan Scene.pck.", nama, isian=k.hex())]
    maju("Siglus: memulihkan kunci exe dari Scene.pck")
    k = sig_cari_kunci(blobs)
    if k:
        return [_hasil("SiglusEngine", "Kunci exe Scene.pck (16 byte)", k.hex(), "terverifikasi", "Scene.pck",
                       "Dipulihkan dari isi Scene.pck (teks-diketahui + LZSS) dan diuji pada semua scene.", nama,
                       isian=k.hex())]
    return [_hasil("SiglusEngine", "Kunci exe Scene.pck", "", "gagal", "Scene.pck",
                   "Tidak bisa dipulihkan; tulis kunci (hex 16 byte) ke siglus_kunci.txt di folder game.", nama)]


def _pk_cs2(root, maju):
    ints = _jalan(root, lambda f: f.endswith(".int"), 100)
    if not ints:
        return []
    terkunci = []
    for p in ints:
        try:
            cs2_int_indeks(p)
        except ValueError as e:
            if "terenkripsi" in str(e):
                terkunci.append(p)
    if not terkunci:
        return [_hasil("CatSystem2", "Password arsip .int", "", "polos", "", "Arsip .int tidak terenkripsi.")]
    calon = []
    q = ci(root, "cs2_password.txt")
    if q:
        calon.append((_baca(q, encoding="utf-8", errors="replace").strip(), "cs2_password.txt"))
    for f in sorted(os.listdir(root)):
        if f.lower().endswith(".exe"):
            try:
                pw = cs2_password_exe(os.path.join(root, f))
            except Exception:
                pw = None
            if pw:
                calon.append((pw, f"{f} (resource V_CODE2)"))
    for pw, sumber in calon:
        try:
            n = sum(len(cs2_int_indeks(p, cs2_kunci_password(pw))[1]) for p in terkunci)
        except Exception:
            continue
        return [_hasil("CatSystem2", "Password arsip .int", pw, "terverifikasi", sumber,
                       f"Nama file di {len(terkunci)} arsip terbaca dengan password ini ({n} entri).",
                       [_rel(root, p) for p in terkunci], isian=pw)]
    return [_hasil("CatSystem2", "Password arsip .int", "", "gagal", "",
                   "Password tidak ada di resource exe; tulis ke cs2_password.txt di folder game.",
                   [_rel(root, p) for p in terkunci])]


def _pk_qlie(root, maju):
    out = []
    for p in _jalan(root, lambda f: f.endswith(".pack"), 50):
        try:
            r = ql_buka(p)
        except Exception as e:
            out.append(_hasil("QLIE", "Kunci pack", "", "gagal", _rel(root, p), f"Pack tidak terbuka: {e}"))
            continue
        if r:
            sk, ent = r
            ada = _ql_cari_kunci_file(p)
            out.append(_hasil("QLIE", "Kunci pack",
                              ada.hex()[:64] + ("…" if ada and len(ada) > 32 else "") if ada else "dari header pack",
                              "terverifikasi", "key.fkey / resource exe" if ada else "header pack",
                              f"{len(ent)} entri terbaca; kunci dipakai otomatis.", [e["nama"] for e in ent]))
    return out


def _pk_artemis(root, maju):
    out = []
    for p in _jalan(root, lambda f: RE_PFS.match(f) is not None, 50):
        try:
            ver, ent, k = pfs_indeks(p)
        except Exception:
            continue
        out.append(_hasil("Artemis", f"Kunci XOR pf{ver}", k.hex() if k else "", "terverifikasi" if k else "polos",
                          _rel(root, p), "SHA-1 dari indeks arsip; dihitung otomatis." if k else "Arsip tidak terenkripsi.",
                          [n for n, *_ in ent]))
    return out


def _pk_yuris(root, maju):
    out = []
    for p in _jalan(root, lambda f: f.endswith(".ypf"), 50):
        try:
            ent = ypf_indeks(p)
        except Exception as e:
            out.append(_hasil("Yu-Ris", "Kunci nama YPF", "", "gagal", _rel(root, p), str(e)))
            continue
        out.append(_hasil("Yu-Ris", "Kunci nama YPF + kunci YSTB", "otomatis", "terverifikasi", _rel(root, p),
                          "Kunci nama ditebak dari akhiran '.ext'; kunci skrip YSTB dibaca dari tiap file.",
                          [str(e[0]) if isinstance(e, (tuple, list)) else str(e.get("nama", "")) for e in ent]))
    return out


def _pk_wolf(root, maju):
    arsip = wolf_arsip(root)
    if not arsip:
        return []
    inti = inti_rust()
    if not (inti and inti.ada("wolf_arsip_buka")):
        return [_hasil("Wolf RPG Editor", "Kunci arsip .wolf (DXA)", "bawaan", "bawaan", "",
                       "Kunci DXA bawaan Wolf dikenal; pengujian butuh inti Rust.")]
    kecil = min(arsip, key=os.path.getsize)
    try:
        isi = inti.wolf_arsip_buka(_baca(kecil, "rb"))
        return [_hasil("Wolf RPG Editor", "Kunci arsip .wolf (DXA)", "bawaan", "terverifikasi", _rel(root, kecil),
                       f"Terbuka dengan kunci bawaan Wolf ({len(isi)} file).", [_rel(root, a) for a in arsip])]
    except Exception as e:
        return [_hasil("Wolf RPG Editor", "Kunci arsip .wolf", "", "gagal", _rel(root, kecil),
                       f"Tidak terbuka dengan kunci bawaan ({e}); kemungkinan Wolf Pro dengan kunci khusus.",
                       [_rel(root, a) for a in arsip])]


_PK_ENGINE = {"MV": _pk_mv, "MZ": _pk_mv, "RGSS": _pk_rgss, "RENPY": _pk_renpy, "KIRIKIRI": _pk_xp3, "UNITY": _pk_unity,
              "SIGLUS": _pk_siglus, "CATSYSTEM2": _pk_cs2, "QLIE": _pk_qlie, "ARTEMIS": _pk_artemis, "YURIS": _pk_yuris,
              "WOLF": _pk_wolf}
_PK_DALAM = {"GODOT": _pk_godot, "UNREAL": _pk_unreal}
_PK_BAWAAN = {"NSCRIPTER", "BGI", "WILLPLUS", "FVP", "CIRCUS", "SILKY", "MAJIRO", "SOFTPAL", "AGE", "ESCUDE", "ITUFURU",
              "ENTIS", "NEXAS", "HEXENHAUS"}
_PK_POLOS = {"TYRANO", "TWINE", "RM2K", "GAMEMAKER", "LOVE"}


def cari_kunci(folder, mendalam=False, maju=None):
    """Analisis kunci enkripsi satu folder game. -> {"engine", "nama_engine", "hasil": [...], "catatan": [...]}"""
    maju = maju or (lambda t: None)
    if not folder or not os.path.isdir(folder):
        raise ValueError("Folder game tidak ditemukan.")
    r = cek_root(folder) or cari_root_dalam(folder)
    engine, root = (r[0], r[2]) if r else ("?", folder)
    nama = NAMA_MESIN.get(engine, engine if engine != "?" else "Belum dikenali")
    hasil, catatan = [], []
    fns = []
    if engine in _PK_ENGINE:
        fns.append(_PK_ENGINE[engine])
    elif engine in _PK_DALAM:
        fns.append(lambda rt, mj, f=_PK_DALAM[engine]: f(rt, mj, mendalam))
    elif engine in _PK_BAWAAN:
        hasil.append(_hasil(nama, "Kunci bawaan engine", "bawaan", "bawaan", "",
                            "Engine ini memakai kunci/sandi tetap yang sudah dikenal NgertiGame; tidak ada yang perlu diisi."))
    elif engine in _PK_POLOS:
        hasil.append(_hasil(nama, "Enkripsi", "", "polos", "", "Engine ini tidak mengenkripsi teks game."))
    else:  # tidak dikenali: coba semua pemeriksa yang murah
        fns += [_pk_mv, _pk_rgss, _pk_renpy, _pk_xp3, _pk_unity]
        fns += [lambda rt, mj: _pk_godot(rt, mj, mendalam), lambda rt, mj: _pk_unreal(rt, mj, mendalam)]
    for fn in fns:
        try:
            hasil += fn(root, maju)
        except Exception as e:
            catat_galat_diam()
            catatan.append(f"Pemeriksaan gagal: {e}")
    perjelas_hasil_kunci(root, engine, hasil, mendalam)
    if hasil and all(h["status"] == "polos" for h in hasil):
        catatan.append("Tidak ada yang terkunci di sini. Bila ada teks yang tidak terambil, sebabnya bukan kunci: jalankan Ambil teks, lalu lihat Tinjau atau Asisten.")
    if any(h["status"] == "gagal" for h in hasil) and not mendalam and engine in _PK_DALAM:
        catatan.append("Mode mendalam memindai exe game (bisa beberapa menit di HP).")
    return {"engine": engine, "nama_engine": nama, "root": root, "hasil": hasil, "catatan": catatan}


def laporan_kunci_teks(lap):
    baris = [f"Pencari Kunci NgertiGame — {lap['nama_engine']}", ""]
    for h in lap["hasil"]:
        baris.append(f"[{h['status_nama']}] {h['engine']}: {h['jenis']}")
        if h["kunci"]:
            baris.append(f"  Kunci  : {h['kunci']}")
        if h["sumber"]:
            baris.append(f"  Sumber : {h['sumber']}")
        if h["catatan"]:
            baris.append(f"  {h['catatan']}")
        if h["jumlah_file"]:
            baris.append(f"  File   : {h['jumlah_file']} (" + ", ".join(h["file"][:5]) + (", …" if h["jumlah_file"] > 5 else "") + ")")
        baris.append("")
    baris += lap["catatan"]
    return "\n".join(baris)


def menu_pencari_kunci():
    """Menu CLI: pilih folder game lalu tampilkan kunci."""
    folder = input("  Folder game (kosong = batal): ").strip().strip('"')
    if not folder:
        return
    dalam = input("  Mode mendalam (pindai exe untuk kunci AES Godot/Unreal)? (y/N): ").strip().lower() == "y"
    lap = cari_kunci(folder, dalam, lambda t: print("  " + t))
    print()
    print(laporan_kunci_teks(lap))
