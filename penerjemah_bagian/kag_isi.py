# ---------------------------------------------------------------------------
# KAG (TyranoScript dan KiriKiri): teks tampil yang tidak berdiri sebagai baris dialog.
# - Atribut macro buatan game: [macro name="mail"]...[ptext text="%judul"]...[endmacro] -> atribut judul pada [mail] tampil.
# - Literal di blok [iscript] dan di exp="...": diambil bila tempat pakainya memang tampil ([emb], ptext, alert, text/name/desc),
#   dan tidak pernah bila nilainya dibandingkan di skrip mana pun.
# - Teks di antara tag HTML pada blok [html].
# Jalur entri: S<baris awal blok>.<urutan literal> | E<baris>.<urutan literal> | H<baris>.<urutan potongan>
# ---------------------------------------------------------------------------
TAG_KAG_DASAR = {"ch": ("text",), "hch": ("text",), "button": ("hint",), "link": ("hint",)}
_RE_KAG_ATTR = re.compile(r"""([\w\u3040-\u9fff-]+)\s*=\s*("[^"]*"|'[^']*'|[^\s"'\]]+)""")
_RE_KAG_DEBUG = re.compile(r"\b(Debug\s*\.\s*\w+|dm|console\s*\.\s*\w+|Plugins\s*\.\s*link|Storages\s*\.\s*\w+|Scripts\s*\.\s*\w+)\s*\([^()]*$")
_KAG_KODE_TAG = {"eval", "emb", "if", "elsif", "elseif", "else", "endif", "jump", "call", "macro", "endmacro", "iscript", "endscript", "wait", "s", "l", "p", "r"}


def _kag_attr(isi):
    return [(m.group(1).lower(), m.group(2)[1:-1] if m.group(2)[:1] in "\"'" else m.group(2)) for m in _RE_KAG_ATTR.finditer(isi)]


def _kag_blok(baris, buka, tutup):
    """[(awal, akhir)] baris isi blok [iscript]/[html] (tanpa baris tag pembuka dan penutupnya)."""
    out, a = [], None
    for i, b in enumerate(baris):
        low = b.strip().lower()
        if a is None:
            if low.startswith(("[" + buka, "@" + buka)) and not tutup.search(low):
                a = i + 1
        elif tutup.search(low):
            out.append((a, i))
            a = None
    return out


def kag_pelajari(skrip, tag_dasar):
    """Baca semua skrip sekali: atribut macro yang tampil, nilai yang dibandingkan, dan variabel yang ditampilkan."""
    macro, banding, tampil = {}, set(), set()
    for baris in skrip:
        nm = None
        for i, b in enumerate(baris):
            if "[" not in b and "@" not in b or b.lstrip().startswith(";"):
                continue
            for nt, isi in tag_di_baris(b):
                at = _kag_attr(isi)
                if nt == "macro":
                    nm = next((v.lower() for a, v in at if a == "name"), None)
                    continue
                if nt == "endmacro":
                    nm = None
                    continue
                if nm and ("%" in isi or "*" in isi or nt == "emb"):
                    macro.setdefault(nm, []).append((nt, at, bool(re.search(r"(^|\s)\*(\s|$)", isi))))
                for a, v in at:
                    if a in ("exp", "cond") or v.startswith("&"):
                        kode = v[1:] if v.startswith("&") else v
                        if nt == "emb" or a not in ("exp", "cond"):
                            m = re.fullmatch(r"\s*[\w$.\[\]]*?([A-Za-z_$][\w$]*)\s*(?:\[[^\[\]]*\]\s*)*", kode)
                            if m and (nt == "emb" or a in tag_dasar.get(nt, ())):
                                tampil.add(m.group(1).lower())
                        if "==" in kode or "!=" in kode:
                            banding |= {m.group(2) for m in re.finditer(r"[!=]==?\s*(['\"])(.*?)\1|()(?!)", kode) if m.group(2)}
                            banding |= {m.group(2) for m in re.finditer(r"(['\"])([^'\"]*)\1\s*[!=]=", kode)}
        for a, z in _kag_blok(baris, "iscript", RE_TUTUP_SCRIPT):
            src = "\n".join(baris[a:z])
            if "==" in src or "case" in src or "!=" in src:
                lits = js_literals(src)
                tp = js_topeng(src, lits)
                banding |= {src[x:y] for x, y, _ in lits if js_konteks(tp, x, y)[0] == "banding"}
    tag = {k: tuple(v) for k, v in tag_dasar.items()}
    for _ in range(6):                                     # macro di dalam macro
        ubah = False
        for nm, isi in macro.items():
            baru = set(tag.get(nm, ()))
            for nt, at, bintang in isi:
                for a, v in at:
                    if nt == "emb" and a == "exp":
                        baru |= {m.lower() for m in re.findall(r"\bmp\s*\.\s*(\w+)", v)}
                    elif a in tag.get(nt, ()):
                        m = re.fullmatch(r"%([\w\u3040-\u9fff]+)(\|.*)?", v.strip()) or re.fullmatch(r"&?\s*mp\s*\.\s*(\w+)(.*)", v.strip())
                        if m:
                            baru.add(m.group(1).lower())
                if bintang:
                    baru |= {a for a in tag.get(nt, ()) if a not in dict(at)}
            if baru != set(tag.get(nm, ())):
                tag[nm], ubah = tuple(sorted(baru)), True
        if not ubah:
            break
    kata = Counter(x for baris in skrip for b in baris for x in re.findall(r"[A-Za-z_]\w*", b))
    return {"tag": tag, "banding": banding, "tampil": tampil, "kata": kata}


def kag_putus(src, tp, a, b, ctx, tampil_pasti=False):
    """Literal di skrip KAG tampil ke pemain?"""
    t = src[a:b]
    if not HURUF.search(t) or t in ctx["banding"] or t.startswith(("*", "&", "%")) or not (kuat_teks(t) or tampil_pasti and re.search(r"[:：,、 ]$", t)):
        return False
    if _RE_KAG_DEBUG.search(src[max(0, a - 300):a - 1].rsplit("\n", 1)[-1]):
        return False
    if re.search(r"\.(ks|tjs|js|png|jpe?g|webp|ogg|wav|mp3|m4a|tlg|scn|mp4|webm|ttf|otf|css|html?|json|csv|bmp|asd|ma|xp3)\s*$", t, re.I):
        return False
    k = js_konteks(tp, a, b)
    if k[0] == "isi" and k[1].lower() in ctx["tampil"]:
        return True
    if k[0] == "isi" and not jenis_kunci(re.sub(r"s$", "", k[1])) and ctx.get("kata") and ctx["kata"][k[1].lstrip("$_")] <= 1:
        return False                                      # variabel yang tidak pernah dibaca lagi: catatan pembuat game
    if tampil_pasti and k[0] not in ("banding", "kunci", "panggil"):
        return True
    return js_putus(t, k) is True


def kag_literal_blok(baris, a, z, ctx):
    src = "\n".join(baris[a:z])
    lits = js_literals(src)
    if not lits:
        return []
    tp = js_topeng(src, lits)
    return [(n, src[x:y], q) for n, (x, y, q) in enumerate(lits) if kag_putus(src, tp, x, y, ctx)]


def _kag_exp(b):
    """[(awal, akhir, kutip luar, nama tag)] isi exp="..." di satu baris."""
    out = []
    for m in re.finditer(r"""\bexp\s*=\s*(?:"([^"]*)"|'([^']*)')""", b):
        g = 1 if m.group(1) is not None else 2
        kiri = re.search(r"[\[@](\w+)[^\[\]]*$", b[:m.start()])
        out.append((m.start(g), m.end(g), '"' if g == 1 else "'", kiri.group(1).lower() if kiri else ""))
    return out


def kag_literal_exp(b, ctx=None):
    """Literal di semua exp="..." baris ini -> [(urutan, awal, akhir, kutip literal, kutip luar, tampil?)]"""
    out, n = [], 0
    for x, y, luar, tag in _kag_exp(b):
        src = b[x:y]
        lits = js_literals(src)
        tp = js_topeng(src, lits) if ctx is not None else ""
        for a, z, q in lits:
            ya = ctx is not None and tag not in ("if", "elsif", "elseif", "ignore") and kag_putus(src, tp, a, z, ctx, tag == "emb")
            out.append((n, x + a, x + z, q, luar, ya))
            n += 1
    return out


_RE_HTML_ISI = re.compile(r"(?:^|(?<=>))([^<>]+)(?=<|$)")


def kag_isi_ekstrak(rel, baris, dipakai):
    """Entri tambahan satu file .ks. dipakai: nomor baris yang sudah masuk entri dialog."""
    ctx, out = _KAG_GAME, []
    dalam = set()
    for a, z in _kag_blok(baris, "iscript", RE_TUTUP_SCRIPT):
        dalam |= set(range(a - 1, z + 1))
        for n, t, _q in kag_literal_blok(baris, a, z, ctx):
            out.append((a, entri(rel, f"S{a}.{n}", js_unesc(t), "atribut")))
    for a, z in _kag_blok(baris, "html", RE_TUTUP_HTML):
        dalam |= set(range(a - 1, z + 1))
        kode = False
        for i in range(a, z):
            low = baris[i].lower()
            kode = kode or "<script" in low or "<style" in low
            if not kode:
                for n, m in enumerate(_RE_HTML_ISI.finditer(baris[i])):
                    if HURUF.search(m.group(1)) and kuat_teks(m.group(1)) and not re.search(r"[{};=]\s*$", m.group(1)):
                        out.append((i, entri(rel, f"H{i}.{n}", m.group(1), "atribut")))
            if "</script" in low or "</style" in low:
                kode = False
    for i, b in enumerate(baris):
        if i in dalam or i in dipakai or "exp" not in b or b.lstrip().startswith(";"):
            continue
        for n, x, y, _q, _l, ya in kag_literal_exp(b, ctx):
            if ya:
                out.append((i, entri(rel, f"E{i}.{n}", js_unesc(b[x:y]), "atribut")))
    return out


def js_unesc(t):
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(0) if m.group(1) in "ux0" else m.group(1)), t)


def js_esc(t, q):
    return re.sub(r"\\(?![nt]|u[0-9a-fA-F]{4})", r"\\\\", t).replace("\r", "").replace("\n", "\\n").replace(q, "\\" + q)


def kag_isi_terapkan(baris, isi):
    """isi: {jalur: terjemahan}. Mengubah baris di tempat (jumlah baris tetap)."""
    blok, satu, html = {}, {}, {}
    for p, tl in isi.items():
        a, n = p[1:].split(".")
        {"S": blok, "E": satu, "H": html}[p[0]].setdefault(int(a), {})[int(n)] = tl
    batas = dict(_kag_blok(baris, "iscript", RE_TUTUP_SCRIPT))
    for a, d in blok.items():
        if a not in batas:
            continue
        src = "\n".join(baris[a:batas[a]])
        for n, (x, y, q) in reversed(list(enumerate(js_literals(src)))):
            if n in d:
                src = src[:x] + js_esc(d[n], q) + src[y:]
        baris[a:batas[a]] = src.split("\n")
    for i, d in satu.items():
        b = baris[i]
        for n, x, y, q, luar, _ in reversed(kag_literal_exp(b)):
            if n in d:
                tl = js_esc(d[n].replace(luar, "'" if luar == '"' else "’"), q)
                b = b[:x] + tl + b[y:]
        baris[i] = b
    for i, d in html.items():
        b = baris[i]
        for n, m in reversed(list(enumerate(_RE_HTML_ISI.finditer(b)))):
            if n in d:
                b = b[:m.start(1)] + d[n].replace("\n", " ").replace("<", "&lt;").replace(">", "&gt;") + b[m.end(1):]
        baris[i] = b


def kag_siapkan(pr, daftar_path=None):
    """Isi _KAG_GAME untuk game ini (dipanggil di awal Ambil teks dan Inject)."""
    skrip = []
    for p in daftar_path if daftar_path is not None else [pr.cadangkan(x) for x in tyrano_files(pr)]:
        try:
            skrip.append(baca_ks(p)[0])
        except Exception:
            continue
    _KAG_GAME.update({"tag": {}, "banding": set(), "tampil": set()})
    _KAG_GAME.update(kag_pelajari(skrip, tag_attr_efektif() if pr.engine == "TYRANO" else {**TAG_KAG_DASAR, **{k: tuple(v) for k, v in (SET.get("asisten_tag_teks") or {}).items()}}))
