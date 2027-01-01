# Bagian dari penerjemah.py (vn_nscripter). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- NScripter / ONScripter
# Skrip: nscript.dat (XOR 0x84) atau 0.txt..99.txt. Baris teks = diawali huruf non-ASCII atau ` (mode huruf latin).
# Satu kalimat = baris teks berurutan sampai tanda ganti halaman '\'. Kode di dalam teks (@ \ !w100 #ffffff $1 %2) dijaga.
NS_PERINTAH = {"caption": "sistem", "versionstr": "sistem", "rmenu": "sistem", "savename": "sistem", "strsp": "sistem",
               "mesbox": "sistem", "yesnobox": "sistem", "okcancelbox": "sistem", "select": "pilihan", "selgosub": "pilihan",
               "selnum": "pilihan", "csel": "pilihan", "lsp": "sprite", "lsph": "sprite", "lsp2": "sprite", "lsph2": "sprite",
               "puttext": "sistem", "savetitle": "sistem", "logsp": "sistem", "logsp2": "sistem", "menuselect": "pilihan"}
NS_TERKUNCI = ("nscr_sec.dat", "nscript.___", "onscript.nt2", "onscript.nt3")
_NS_GAME = {"var": set(), "banding": set(), "param": {}}
_NS_AWALAN = r"(?:!s\d+|!sd|!w\d+|!d\d+|#[0-9A-Fa-f]{6}|@)+"
RE_NS_TXT = re.compile(r"\d{1,2}\.txt", re.I)
RE_NS_SPRITE = re.compile(r"^(:s[^;\"]*;(?:#[0-9A-Fa-f]{6})?)(.*)$", re.S)


def ns_cek(d, isi):
    low = {f.lower(): f for f in isi}
    if "nscript.dat" in low or any(f in low for f in NS_TERKUNCI):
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
    if t[:1] in ("$", "%"):                                 # $5さんが来た。: isi variabel lalu kalimat
        t = re.sub(r"^(?:[$%](?:\d+|[A-Za-z_][A-Za-z0-9_]*))+(?=[^\x00-\x7f])", "", t)
    if t[:1] in ("!", "#", "@"):                            # kode warna/kecepatan di depan kalimat: #FF0000危ない！
        t = re.sub("^" + _NS_AWALAN, "", t)
    return bool(t) and (ord(t[0]) > 0x7f or t[0] == "`")


def _ns_kutip(baris):
    """-> [(awal, akhir)] isi tiap "..." atau `...` di satu baris perintah (di luar komentar ;)."""
    out, i, n = [], 0, len(baris)
    while i < n:
        c = baris[i]
        if c == ";":
            break
        if c in '"`':
            j = baris.find(c, i + 1)
            if j < 0:
                break
            out.append((i + 1, j))
            i = j + 1
        else:
            i += 1
    return out


def _ns_perintah_di(baris, pos):
    """Nama perintah tempat posisi pos berada (perintah dipisah ':' di luar kutip)."""
    return _ns_perintah_arg(baris, pos)[0]


def _ns_perintah_arg(baris, pos, sambung=("", 0)):
    """-> (nama perintah, nomor argumen) di posisi pos. sambung: perintah baris sebelumnya yang belum selesai (berakhir koma)."""
    awal, dalam, koma, kurung, lanjut = 0, "", 0, 0, True
    for i, c in enumerate(baris[:pos - 1] if pos else ""):
        if dalam:
            dalam = "" if c == dalam else dalam
        elif c in '"`':
            dalam = c
        elif c == ":":
            awal, koma, lanjut = i + 1, 0, False
        elif c in "([":
            kurung += 1
        elif c in ")]":
            kurung -= 1
        elif c == "," and not kurung:
            koma += 1
    s = baris[awal:pos - 1] if pos else baris[awal:]
    m = re.match(r"\s*(?:if\b|notif\b)", s, re.I)
    if m:                                                   # if $1="x" mov $2,"teks": perintah sesudah syarat
        x = list(re.finditer(r"(?:^|[\s\"`)\d])([A-Za-z_]\w*)\s+(?=[$%\"`:\w]|$)", s))
        if len(x) > 1:
            return x[-1].group(1).lower(), s[x[-1].end():].count(",")
        return "if", koma
    m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)", s)
    if m:
        return m.group(1).lower(), koma
    return (sambung[0], sambung[1] + koma) if lanjut and sambung[0] else ("", koma)


_RE_NS_VAR = re.compile(r"\$(\d+|[A-Za-z_][A-Za-z0-9_]*)")


def ns_pelajari(semua):
    """Variabel teks yang ditampilkan, nilai yang dibandingkan, dan argumen perintah buatan game (defsub) yang ditampilkan."""
    tampil, banding, alir, label, defsub, blok = set(), set(), {}, {}, set(), None
    for baris in semua:
        for s in baris:
            t = s.strip()
            if not t or t[0] == ";":
                continue
            if t[0] == "*":
                blok = t[1:].split()[0].lower() if t[1:].strip() else None
                continue
            if _ns_baris_teks(s):
                tampil |= {x.lower() for x in _RE_NS_VAR.findall(t)}
                continue
            if t[0] == "$":
                tampil |= {x.lower() for x in _RE_NS_VAR.findall(t)}
            for c in re.split(r':(?=(?:[^"`]*["`][^"`]*["`])*[^"`]*$)', t):
                c = c.strip()
                m = re.match(r"defsub\s+(\w+)", c, re.I)
                if m:
                    defsub.add(m.group(1).lower())
                    continue
                m = re.match(r"getparam\s+(.*)", c, re.I)
                if m and blok:
                    label[blok] = [x.strip().lstrip("$%is ").lower() if "$" in x else "" for x in m.group(1).split(",")]
                    continue
                banding |= {x for a, b in re.findall(r"""(?:=|<>|!=)\s*(?:"([^"]*)"|`([^`]*)`)""", c) for x in (a, b) if x and re.match(r"(?:not)?if\b", c, re.I)}
                c = re.sub(r"^(?:not)?if\b.*?(?=\b(?:mov|add|lsp\w*|strsp\w*|puttext|caption|mesbox)\b)", "", c, flags=re.I)
                m = re.match(r"(?:mov|add|stralias)\s+\$?(\w+)\s*,(.*)", c, re.I)
                if m:
                    alir.setdefault(m.group(1).lower(), set()).update(x.lower() for x in _RE_NS_VAR.findall(m.group(2)))
                    continue
                m = re.match(r"([A-Za-z_]\w*)", c)
                if m and m.group(1).lower() in NS_PERINTAH:
                    kosong = re.sub(r":s[^;\"]*;", "", c)
                    if NS_PERINTAH[m.group(1).lower()] != "sprite" or ":s" in c:
                        tampil |= {x.lower() for x in _RE_NS_VAR.findall(kosong)}
                        tampil |= {x.lower() for x in re.findall(r"[A-Za-z_]\w*", re.sub(r"\"[^\"]*\"|`[^`]*`|\*\w+", " ", c[m.end():]))}   # stralias
    antre = list(tampil)
    while antre:
        for y in alir.get(antre.pop(), ()):
            if y not in tampil:
                tampil.add(y)
                antre.append(y)
    param = {d: {i for i, v in enumerate(label.get(d, ())) if v and v in tampil} for d in defsub}
    return {"var": tampil, "banding": banding, "param": {k: v for k, v in param.items() if v}}


def _ns_jenis(s, x, sambung):
    """Jenis teks literal di posisi x: 'pilihan' | 'sistem' | 'sprite' | None."""
    cmd, arg = _ns_perintah_arg(s, x, sambung)
    j = NS_PERINTAH.get(cmd)
    if j or cmd in (SET.get("asisten_ns_perintah") or ()):
        return j or "sistem", True
    if arg in _NS_GAME["param"].get(cmd, ()):
        return "sistem", True
    if cmd in ("mov", "add", "stralias") and arg == 1:
        v = re.search(r"(?:mov|add|stralias)\s+\$?(\w+)\s*,\s*[\"`]?$", s[:x], re.I)
        if v and v.group(1).lower() in _NS_GAME["var"]:
            return "sistem", True
    return None, False


def ns_pindai(baris):
    """-> [('teks', a, b)] dan [('kutip', i, k, isi, jenis)]"""
    hasil, i, n, sambung = [], 0, len(baris), ("", 0)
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
                jenis, _pasti = _ns_jenis(s, x, sambung)
                if not jenis or isi in _NS_GAME["banding"]:
                    continue
                if jenis != "sprite" and not _ns_layak(isi):
                    continue
                if jenis == "sprite":
                    m = RE_NS_SPRITE.match(isi)
                    if not m or not _ns_layak(m.group(2)):
                        continue
                    isi = m.group(2)
                elif re.search(r"\.\w{2,4}$|[\\/]", isi):
                    continue
                hasil.append(("kutip", i, k, isi, "pilihan" if jenis == "pilihan" else "sistem"))
            if re.sub(r"\s*;.*$", "", t).endswith(","):
                sambung = _ns_perintah_arg(s.rstrip() + " ", len(s.rstrip()) + 1, sambung)
            else:
                sambung = ("", 0)
        i += 1
    return hasil


def _ns_layak(t):
    """Literal di perintah yang memang menampilkan teks: aksara lain, atau kata Latin yang wajar (rilis Inggris)."""
    if any(ord(c) > 0x7f for c in t):
        return True
    return teks_lain_vn(t) or bool(re.search(r"[A-Za-z]{2}", t)) and kuat_teks(t) >= 1 and not re.search(r"[\\/]|\.\w{2,4}$|^:", t)


def ns_siapkan(pr):
    semua = []
    for _rel, src, jenis in ns_sumber(pr):
        try:
            semua.append(ns_baca(src, jenis)[0])
        except Exception:
            continue
    _NS_GAME.update(ns_pelajari(semua))


def _ns_bersih(s):
    t = s.strip().rstrip("\r")
    return t[1:] if t.startswith("`") else t


def ns_ekstrak(pr):
    entries = []
    ns_siapkan(pr)
    for f in sorted(os.listdir(pr.root)):
        if f.lower() in NS_TERKUNCI:
            catat_tak_terbaca(pr, f, "terkunci", "skrip NScripter ini dienkripsi pembuat game dengan sandi khusus", "semua dialog di skrip itu")
    for rel, src, jenis in ns_sumber(pr):
        with open(src, "rb") as fh:
            awal = fh.read(65536)
        if tampak_acak(awal) or jenis == "dat" and len(awal) > 64 and sum(1 for b in awal if (b ^ 0x84) in (10, 13)) < len(awal) / 4000:
            catat_gagal(pr, rel, src, "semua dialog di skrip itu", ValueError("bukan skrip NScripter biasa"))
            continue
        baris, _enc, _bom = ns_baca(src, jenis)
        lbl, sampai = "", 0
        for it in ns_pindai(baris):
            if it[0] == "teks":
                _t, a, b = it
                for j in range(sampai, a + 1):
                    if baris[j].lstrip().startswith("*"):
                        lbl = baris[j].strip().rstrip("\r")
                sampai = a + 1
                e = entri(rel, f"L{a}-{b}", "\n".join(_ns_bersih(baris[j]) for j in range(a, b + 1)), "dialog")
                e["grup"] = f"{rel} {lbl}".strip()
                entries.append(e)
            else:
                _t, i, k, isi, kind = it
                entries.append(entri(rel, f"Q{i}.{k}", isi, kind))
    return entries


def _ns_baris_keluar(t, indent):
    t = t.rstrip()
    m = re.match(r"\s*(?:[$%](?:\d+|[A-Za-z_][A-Za-z0-9_]*))+", t)
    if m and t[m.end():].strip() and ord(t[m.end()]) < 0x80 and t[m.end()] not in "@\\#!%$`":
        return indent + t[:m.end()].lstrip() + "`" + t[m.end():]
    m = re.match(r"\s*" + _NS_AWALAN, t)
    if m and t[m.end():m.end() + 1] and ord(t[m.end()]) < 0x80 and t[m.end()] not in "@\\#!%$`":
        return indent + "`" + t.lstrip()                    # kode di depan huruf Latin: tetap mode teks
    c = t.lstrip()[:1]
    if c and ord(c) < 0x80 and c not in "@\\#!%$`":
        t = "`" + t
    return indent + t


def ns_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], []).append(e)
    n = 0
    ns_siapkan(pr)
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
                ganti_kutip.setdefault(i, {})[k] = tl.replace('"', "'").replace("`", "'").replace("\n", " ")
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


