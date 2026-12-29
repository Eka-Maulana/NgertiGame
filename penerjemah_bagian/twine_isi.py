# ---------------------------------------------------------------------------
# Twine: teks tampil di luar baris passage biasa, dan penyeragaman tautan supaya tujuannya tidak ikut berubah.
# - <<actions "A">>, <<choice "A" "teks">>, <<option "A">>, dan (click: "kata") memakai teks tampil sebagai tujuan/nilai:
#   diubah dulu ke bentuk setara yang memisahkan tampilan dari tujuannya, tanpa mengubah jumlah baris.
# - Teks di <<set>>, <<run>>, (set:), dan <script> cerita: diambil bila tempat pakainya tampil dan nilainya tidak dibandingkan.
# - Argumen widget buatan game yang isinya ditampilkan.
# - Twine 1 (<div tiddler="...">).
# Jalur entri: P<pid>:M<makro>.<literal> (literal di makro) | J<skrip>.<literal> (skrip cerita)
# ---------------------------------------------------------------------------
_TW_GAME = {"kunci": None, "makro": (), "banding": set(), "tampil": set()}
RE_TW_TIDDLER = re.compile(r"(<div\b(?=[^>]*\btiddler=)([^>]*)>)(.*?)(</div>)", re.S | re.I)
RE_TW_SKRIP = re.compile(r"(<script\b[^>]*(?:twine-user-script|twine-javascript)[^>]*>)(.*?)(</script>)", re.S | re.I)
_RE_TW_BUKA = re.compile(r"<<(set|run|script|print|remember|notify|=|-|capture|if|elseif|switch|case)(?=[\s$_\"'>])|\((set|put|print|if|else-if|unless|either|cond|nth|a|dm|datamap|array):", re.I)
_RE_TW_VAR = re.compile(r"[$_]([A-Za-z_]\w*)((?:\.[A-Za-z_]\w*|\[[^\]\n]*\]|'s\s+[a-z]\w*)*)")


def tw_makro_span(t):
    """Makro berisi ekspresi: [(awal isi, akhir isi, nama, harlowe?)], sadar tanda kutip, boleh lebih dari satu baris."""
    out, i = [], 0
    while True:
        m = _RE_TW_BUKA.search(t, i)
        if not m:
            return out
        har = bool(m.group(2))
        a = j = m.end()
        dalam, q = 1, ""
        while j < len(t):
            c = t[j]
            if q:
                if c == "\\":
                    j += 1
                elif c == q:
                    q = ""
            elif c in "\"'`" and not (c == "'" and har and re.match(r"'s\s", t[j:j + 3]) and re.search(r"[\w)]$", t[j - 1:j])):
                q = c
            elif har and c == "(":
                dalam += 1
            elif har and c == ")":
                dalam -= 1
                if not dalam:
                    break
            elif not har and c == ">" and t.startswith(">>", j):
                break
            j += 1
        if j >= len(t) or j - a > 200_000:
            i = m.end()
            continue
        out.append((a, j, (m.group(1) or m.group(2)).lower(), har))
        i = j


def _tw_js(s):
    """Operator kata Twine dijadikan operator JS dengan panjang tetap, supaya konteks literalnya bisa dibaca."""
    s = re.sub(r"(?<=\w)'s(?=\s+[a-z])", "_s", s)
    s = re.sub(r"\b(is not|isnot)\b", lambda m: "!=".ljust(len(m.group(0))), s)
    s = re.sub(r"\b(neq|eq|is|contains|includes)\b", lambda m: "==".ljust(len(m.group(0))), s)
    return re.sub(r"\bto\b", "= ", s)


def _tw_banding(s, out):
    j = _tw_js(s)
    lits = js_literals(j)
    if lits:
        tp = js_topeng(j, lits)
        out |= {js_buka(s[a:b]) for a, b, _ in lits if js_konteks(tp, a, b)[0] == "banding"
                or re.search(r"\.\s*(includes|indexOf|has|contains|count)\s*\($", tp[max(0, a - 20):a - 1].replace("==", "co"))}


def tw_pelajari(isi):
    """isi: [(nama, tag, teks)] semua passage; skrip JS sebagai ("", "script", src). -> makro, banding, tampil."""
    banding, tampil, makro = set(), set(), {}
    for nama, tags, t in isi:
        if "script" in tags:
            _tw_banding(t, banding)
            continue
        polos = []
        akhir = 0
        for a, b, nm, har in tw_makro_span(t):
            s = t[a:b]
            if nm == "case":
                banding |= {x[1:-1] for x in re.findall(r"\"[^\"]*\"|'[^']*'", s)}
            elif nm in ("if", "elseif", "else-if", "unless", "switch"):
                _tw_banding(s, banding)
            elif nm in ("print", "=", "-") or nm in ("either", "cond", "nth") and har:
                for v in _RE_TW_VAR.finditer(s):
                    tampil.add(v.group(1).lower())
                    tampil |= {x.lower() for x in re.findall(r"[.\s]([A-Za-z_]\w*)", v.group(2))}
                _tw_banding(s, banding)
            else:
                _tw_banding(s, banding)
            polos.append(t[akhir:a])
            akhir = b
        polos.append(t[akhir:])
        for x in re.finditer(r"\((?:is|contains|matches)\s*:?\s*[\"']([^\"'\n]*)|\bis (?:a |an )?[\"']([^\"'\n]*)", t):
            banding.add(x.group(1) or x.group(2) or "")
        p = re.sub(r"<<[^<>]*>>|\[\[[^\]]*\]\](?:\[[^\]]*\])?|\([a-z-]+:[^()]*\)", " ", " ".join(polos))
        for v in _RE_TW_VAR.finditer(p):
            tampil.add(v.group(1).lower())
            tampil |= {x.lower() for x in re.findall(r"[.\s]([A-Za-z_]\w*)", v.group(2))}
        for m in re.finditer(r"<<widget\s+[\"']?([\w-]+)[^>]*>>(.*?)<</widget>>", t, re.S):
            badan = m.group(2)
            tanpa = re.sub(r"<<(?:if|elseif|switch|set|run|goto|link|button)\b[^>]*>>", " ", badan)
            for x in re.findall(r"[$_]args\[(\d+)\]", tanpa):
                if not re.search(r"(src|class|id|href)\s*=\s*[\"'][^\"']*[$_]args\[%s\]|\[img\[[^\]]*[$_]args\[%s\]" % (x, x), tanpa):
                    makro.setdefault(m.group(1).lower(), set()).add(int(x))
            for x in re.finditer(r"<<set\s+[$_]([\w.]+)\s*(?:to|=)\s*[$_]args\[(\d+)\]\s*>>", badan):
                if x.group(1).lower() in tampil or re.search(r"(?<!set )[$_]%s\b" % re.escape(x.group(1)), tanpa):
                    makro.setdefault(m.group(1).lower(), set()).add(int(x.group(2)))
    _TW_GAME["kata"] = Counter(x for _, _, t in isi for x in re.findall(r"[A-Za-z_]\w*", t))
    return tuple(sorted(f"{k}:{n}" for k, v in makro.items() for n in v)), banding, tampil


def tw_seragam(teks, tanda="n"):
    """Bentuk yang memakai teks tampil sebagai tujuan/nilai diubah ke bentuk setara; jumlah baris tetap."""
    S = r"(?:\"([^\"\n]*)\"|'([^'\n]*)')"

    def aksi(m):
        isi = re.findall(r"\"([^\"\n]*)\"|'([^'\n]*)'", m.group(2))
        if not isi or re.search(r"[$_`\[]", re.sub(r"\"[^\"\n]*\"|'[^'\n]*'", "", m.group(2))):
            return m.group(0)
        isi = [a or b for a, b in isi]
        if m.group(1).lower() == "choice":
            return f"<<{m.group(1)} [[{isi[1] if len(isi) > 1 else isi[0]}|{isi[0]}]]>>"
        return f"<<{m.group(1)} " + " ".join(f"[[{x}|{x}]]" for x in isi) + ">>"
    teks = re.sub(r"<<(actions|choice)\s+([^<>\n]*?)\s*>>", aksi, teks, flags=re.I)

    def opsi(m):
        t = m.group(2) or m.group(3) or ""
        return f'<<option {m.group(1)}{t}{m.group(1)} {m.group(1)}{t}{m.group(1)}>>' if t else m.group(0)
    teks = re.sub(r"<<option\s+(?=([\"']))" + S + r"\s*>>", opsi, teks, flags=re.I)
    n = [0]

    def klik(m):
        kata = m.group(3) or m.group(4) or ""
        sisa = teks_[0]
        pola = re.compile(r"(?<![\w\[>])" + re.escape(kata) + r"(?!\w)")
        for x in pola.finditer(sisa):
            kiri = sisa[:x.start()].rsplit("\n", 1)[-1]
            if x.start() >= m.start() and x.end() <= m.end() or kiri.count("(") > kiri.count(")") or kiri.count("[[") > kiri.count("]]"):
                continue
            n[0] += 1
            kait = f"tl{tanda}{n[0]}"
            ganti_.append((x.start(), x.end(), f"|{kait}>[{kata}]"))
            ganti_.append((m.start(), m.end(), f"({m.group(1)}{m.group(2)}?{kait}"))
            return m.group(0)
        return m.group(0)
    teks_, ganti_ = [teks], []
    for m in re.finditer(r"\((click|click-replace|click-append|click-prepend|mouseover|mouseout|mouseover-replace|mouseover-append|replace|append|prepend|enchant)(:\s*)" + S, teks, re.I):
        klik(m)
    pakai = []
    for a, b, x in sorted(ganti_):
        if not pakai or a >= pakai[-1][1]:
            pakai.append((a, b, x))
    if len(pakai) == len(ganti_):
        for a, b, x in reversed(pakai):
            teks = teks[:a] + x + teks[b:]
    return teks


def _tw_kunci(pr):
    out = []
    for rel in tw_file(pr):
        st = os.stat(pr.cadangkan(os.path.join(pr.root, rel)))
        out.append((rel, st.st_size, st.st_mtime_ns))
    return (pr.root, tuple(out))


def tw_passage(isi):
    """Semua passage satu file: [(cocok regex, nama, pid, tag, teks, twine1?)]"""
    out = []
    for m in RE_TW_PASSAGE.finditer(isi):
        at = m.group(2)
        out.append((m, _tw_attr(at, "name"), _tw_attr(at, "pid"), set(_tw_attr(at, "tags").split()), html_lib.unescape(m.group(3)), False))
    if not out:
        for i, m in enumerate(RE_TW_TIDDLER.finditer(isi)):
            at = m.group(2)
            t = re.sub(r"\\(n|t|s)", lambda x: {"n": "\n", "t": "\t", "s": "\\"}[x.group(1)], html_lib.unescape(m.group(3)))
            out.append((m, _tw_attr(at, "tiddler"), f"t{i}", {("script" if x.lower() == "script" else x) for x in _tw_attr(at, "tags").split()}, t, True))
    return out


def tw_escape1(t):
    return _tw_escape(t).replace("&#39;", "'").replace("\\", "\\s").replace("\t", "\\t").replace("\n", "\\n")


def tw_siapkan(pr):
    """Pelajari game sekali (dicatat per ukuran dan waktu ubah file)."""
    k = _tw_kunci(pr)
    if _TW_GAME["kunci"] == k:
        return
    semua = []
    for rel in tw_file(pr):
        isi = _baca(pr.cadangkan(os.path.join(pr.root, rel)), encoding="utf-8", errors="replace")
        semua += [(nm, tg, t) for _, nm, _, tg, t, _ in tw_passage(isi)]
        semua += [("", {"script"}, m.group(2)) for m in RE_TW_SKRIP.finditer(isi)]
    mk, bd, tp = tw_pelajari(semua)
    _TW_GAME.update(kunci=k, makro=mk, banding=bd, tampil=tp)


def _tw_mubazir(kt):
    """Diisi ke variabel yang tidak pernah dibaca lagi di seluruh cerita."""
    nm = kt[1].lstrip("$_")
    return kt[0] == "isi" and not jenis_kunci(re.sub(r"s$", "", nm)) and _TW_GAME.get("kata") is not None and _TW_GAME["kata"][nm] <= 1


def tw_js_tampil(src):
    """js_tampil tanpa nilai pembanding dan variabel yang tidak pernah dibaca lagi."""
    lits = js_literals(src)
    tp = js_topeng(src, lits)
    return [(k, t) for k, t in js_tampil(src) if t not in _TW_GAME["banding"]
            and not (k[0] == "S" and _tw_mubazir(js_konteks(tp, *lits[int(k[1:])][:2])))]


def tw_literal_makro(t):
    """Literal tampil di makro <<set>>/<<run>>/(set:)/<<print>> -> [(makro ke-, literal ke-, awal, akhir, kutip, teks)]"""
    out = []
    for k, (a, b, nm, har) in enumerate(tw_makro_span(t)):
        if nm in ("if", "elseif", "else-if", "unless", "switch", "case"):
            continue
        s = _tw_js(t[a:b])
        lits = js_literals(s)
        if not lits:
            continue
        tp = js_topeng(s, lits)
        for n, (x, y, q) in enumerate(lits):
            v = js_buka(t[a + x:a + y])
            if not HURUF.search(v) or v in _TW_GAME["banding"] or not kuat_teks(v):
                continue
            kt = js_konteks(tp, x, y)
            kt = (kt[0], kt[1].lstrip("$_"), kt[2])
            if har and nm in ("a", "array", "dm", "datamap"):
                continue
            if nm in ("print", "=", "-", "notify", "either") and kt[0] not in ("banding", "kunci", "panggil"):
                ya = True
            elif har and nm in ("set", "put"):
                ya = _tw_harlowe_tampil(tp, x, y, v)
            elif kt[0] == "isi" and kt[1].lower() in _TW_GAME["tampil"]:
                ya = True
            else:
                ya = js_putus(v, kt) is True and not _tw_mubazir(kt)
            if ya:
                out.append((k, n, a + x, a + y, q, v))
    return out


def _tw_harlowe_tampil(tp, x, y, v):
    """Literal di (set: ...): isi variabel yang ditampilkan, atau nilai (dm: "nama", nilai) dengan nama yang tampil."""
    kiri = tp[:x - 1]
    m = re.search(r"[$_]([A-Za-z]\w*?)(?:_s\s+(\w+))?\s*=\s*$", kiri)
    if m:
        nm = (m.group(2) or m.group(1)).lower()
        return nm in _TW_GAME["tampil"] or jenis_kunci(nm) == "tampil" or kuat_teks(v) == 2 and jenis_kunci(nm) != "kode"
    m = re.search(r"\((dm|datamap|a|array|ds|dataset|either)\s*:[^()]*$", kiri)
    if not m:
        return kuat_teks(v) == 2
    if m.group(1) in ("dm", "datamap"):
        return kiri[m.start():].count(",") % 2 == 1 and kuat_teks(v) == 2
    n = re.search(r"[$_]([A-Za-z_]\w*)\s*=\s*\((?:a|array|either)\s*:[^()]*$", kiri)
    return kuat_teks(v) == 2 or bool(n and n.group(1).lower() in _TW_GAME["tampil"])


def tw_ganti_literal(t, daftar):
    """daftar: {(makro, literal): (asli, terjemahan)}. Literal yang isinya sudah berubah dilewati."""
    ganti = []
    for k, (a, b, _nm, _har) in enumerate(tw_makro_span(t)):
        if not any(x[0] == k for x in daftar):
            continue
        for n, (x, y, q) in enumerate(js_literals(_tw_js(t[a:b]))):
            d = daftar.get((k, n))
            if d and js_buka(t[a + x:a + y]) == d[0]:
                ganti.append((a + x, a + y, js_tutup(d[1].replace(">>", "››"), q)))
    for x, y, v in reversed(ganti):
        t = t[:x] + v + t[y:]
    return t
