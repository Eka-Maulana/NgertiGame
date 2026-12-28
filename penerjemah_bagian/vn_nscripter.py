# Bagian dari penerjemah.py (vn_nscripter). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- NScripter / ONScripter
# Skrip: nscript.dat (XOR 0x84) atau 0.txt..99.txt. Baris teks = diawali huruf non-ASCII atau ` (mode huruf latin).
# Satu kalimat = baris teks berurutan sampai tanda ganti halaman '\'. Kode di dalam teks (@ \ !w100 #ffffff $1 %2) dijaga.
NS_PERINTAH = {"caption": "sistem", "versionstr": "sistem", "rmenu": "sistem", "savename": "sistem", "strsp": "sistem",
               "mesbox": "sistem", "yesnobox": "sistem", "okcancelbox": "sistem", "select": "pilihan", "selgosub": "pilihan",
               "selnum": "pilihan", "csel": "pilihan", "lsp": "sprite", "lsph": "sprite", "lsp2": "sprite", "lsph2": "sprite"}
RE_NS_TXT = re.compile(r"\d{1,2}\.txt", re.I)
RE_NS_SPRITE = re.compile(r"^(:s[^;\"]*;(?:#[0-9A-Fa-f]{6})?)(.*)$", re.S)


def ns_cek(d, isi):
    low = {f.lower(): f for f in isi}
    if "nscript.dat" in low:
        return True
    txt = [f for f in low if RE_NS_TXT.fullmatch(f)]
    if not txt:
        return False
    if any(f.endswith((".nsa", ".sar", ".ns2")) for f in low):
        return True
    try:
        with open(os.path.join(d, low[sorted(txt)[0]]), "rb") as f:
            kepala = f.read(8192).lower()
        return b"*define" in kepala and b"*start" in kepala
    except OSError:
        return False


def ns_sumber(pr):
    """-> [(rel, path_bersih, jenis)] jenis 'dat' (XOR 0x84) atau 'txt'."""
    out = []
    for f in sorted(os.listdir(pr.root), key=lambda x: (len(x), x.lower())):
        low = f.lower()
        if low == "nscript.dat" or RE_NS_TXT.fullmatch(low):
            p = os.path.join(pr.root, f)
            if os.path.isfile(p):
                out.append((f, pr.cadangkan(p), "dat" if low.endswith(".dat") else "txt"))
    return out


def ns_baca(path, jenis):
    raw = _baca(path, "rb")
    if jenis == "dat":
        raw = bytes(b ^ 0x84 for b in raw)
    teks, enc, bom = _dekode_teks(raw)
    return teks.split("\n"), enc, bom


def ns_tulis(path, baris, jenis, enc, bom):
    teks = "\n".join(baris)
    raw = _enkode_teks(teks_sjis_aman(teks) if enc != "utf-8" else teks, enc, bom)
    if jenis == "dat":
        raw = bytes(b ^ 0x84 for b in raw)
    tulis_atomik(path, raw)


def _ns_baris_teks(s):
    t = s.strip().rstrip("\r")
    return bool(t) and (ord(t[0]) > 0x7f or t[0] == "`")


def _ns_kutip(baris):
    """-> [(awal, akhir)] isi tiap "..." di satu baris perintah (di luar komentar ;)."""
    out, i, n = [], 0, len(baris)
    while i < n:
        c = baris[i]
        if c == ";":
            break
        if c == '"':
            j = baris.find('"', i + 1)
            if j < 0:
                break
            out.append((i + 1, j))
            i = j + 1
        else:
            i += 1
    return out


def _ns_perintah_di(baris, pos):
    """Nama perintah tempat posisi pos berada (perintah dipisah ':' di luar kutip)."""
    awal, dalam = 0, False
    for i, c in enumerate(baris[:pos]):
        if c == '"':
            dalam = not dalam
        elif c == ":" and not dalam:
            awal = i + 1
    m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)", baris[awal:])
    return m.group(1).lower() if m else ""


def ns_pindai(baris):
    """-> [('teks', a, b)] dan [('kutip', i, k, isi, jenis)]"""
    hasil, i, n = [], 0, len(baris)
    while i < n:
        s = baris[i]
        if _ns_baris_teks(s):
            a = i
            while i < n and _ns_baris_teks(baris[i]):
                if baris[i].rstrip("\r").rstrip().endswith("\\"):
                    break
                i += 1
            b = min(i, n - 1)
            if not _ns_baris_teks(baris[b]):
                b -= 1
            hasil.append(("teks", a, b))
            i = b + 1
            continue
        t = s.strip()
        if t and t[0] not in ";*~":
            for k, (x, y) in enumerate(_ns_kutip(s)):
                isi = s[x:y]
                cmd = _ns_perintah_di(s, x)
                jenis = NS_PERINTAH.get(cmd) or ("sistem" if cmd in (SET.get("asisten_ns_perintah") or ()) else None)
                if not any(ord(c) > 0x7f for c in isi) and not teks_lain_vn(isi):
                    continue
                if not jenis:
                    continue
                if jenis == "sprite":
                    m = RE_NS_SPRITE.match(isi)
                    if not m or not (any(ord(c) > 0x7f for c in m.group(2)) or teks_lain_vn(m.group(2))):
                        continue
                    isi = m.group(2)
                elif re.search(r"\.\w{2,4}$|[\\/]", isi):
                    continue
                hasil.append(("kutip", i, k, isi, "pilihan" if jenis == "pilihan" else "sistem"))
        i += 1
    return hasil


def _ns_bersih(s):
    t = s.strip().rstrip("\r")
    return t[1:] if t.startswith("`") else t


def ns_ekstrak(pr):
    entries = []
    for rel, src, jenis in ns_sumber(pr):
        baris, _enc, _bom = ns_baca(src, jenis)
        lbl = ""
        for it in ns_pindai(baris):
            if it[0] == "teks":
                _t, a, b = it
                for j in range(a, -1, -1):
                    if baris[j].lstrip().startswith("*"):
                        lbl = baris[j].strip().rstrip("\r")
                        break
                e = entri(rel, f"L{a}-{b}", "\n".join(_ns_bersih(baris[j]) for j in range(a, b + 1)), "dialog")
                e["grup"] = f"{rel} {lbl}".strip()
                entries.append(e)
            else:
                _t, i, k, isi, kind = it
                entries.append(entri(rel, f"Q{i}.{k}", isi, kind))
    return entries


def _ns_baris_keluar(t, indent):
    t = t.rstrip()
    c = t.lstrip()[:1]
    if c and ord(c) < 0x80 and c not in "@\\#!%$`":
        t = "`" + t
    return indent + t


def ns_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], []).append(e)
    n = 0
    for rel, src, jenis in ns_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        baris, enc, bom = ns_baca(src, jenis)
        ganti_teks, ganti_kutip = {}, {}
        for e in daftar:
            tl = terjemahan_valid(e, KODE_NSCRIPTER, lap)
            if tl is None:
                continue
            p = e["path"]
            if p.startswith("L"):
                a, b = map(int, p[1:].split("-"))
                ganti_teks[a] = (b, tl)
            else:
                i, k = map(int, p[1:].split("."))
                ganti_kutip.setdefault(i, {})[k] = tl.replace('"', "'").replace("\n", " ")
            lap.dipakai += 1
        for i in sorted(ganti_kutip, reverse=True):
            s = baris[i]
            for k, (x, y) in sorted(enumerate(_ns_kutip(s)), reverse=True):
                if k not in ganti_kutip[i]:
                    continue
                isi, baru = s[x:y], ganti_kutip[i][k]
                m = RE_NS_SPRITE.match(isi)
                if m and _ns_perintah_di(s, x) in ("lsp", "lsph", "lsp2", "lsph2"):
                    baru = m.group(1) + baru
                s = s[:x] + baru + s[y:]
            baris[i] = s
        for a in sorted(ganti_teks, reverse=True):
            b, tl = ganti_teks[a]
            awal = baris[a]
            indent = awal[:len(awal) - len(awal.lstrip())]
            cr = "\r" if baris[b].endswith("\r") else ""
            baris[a:b + 1] = [_ns_baris_keluar(t, indent) + cr for t in tl.split("\n")]
        if not ganti_teks and not ganti_kutip:
            continue
        ns_tulis(os.path.join(pr.root, rel), baris, jenis, enc, bom)
        n += 1
    return n


