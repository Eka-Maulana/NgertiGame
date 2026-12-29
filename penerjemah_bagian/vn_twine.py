# Bagian dari penerjemah.py (vn_twine). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- registri
# ---------------------------------------------------------- Twine (SugarCube / Harlowe / Chapbook / Snowman)
# Satu file .html berisi <tw-storydata> dengan <tw-passagedata name=.. pid=..>teks ber-escape HTML</tw-passagedata>.
# Yang diterjemahkan: baris teks tiap passage, teks tampilan link [[tampil|tujuan]] dan teks tombol <<link "..">>.
# Tujuan link, makro, variabel, dan tag HTML dijaga sebagai kode.
RE_TW_STORY = re.compile(rb"<tw-storydata\b|<div\b[^>]{0,200}\btiddler=[\"']", re.I)
RE_TW_PASSAGE = re.compile(r"(<tw-passagedata\b([^>]*)>)(.*?)(</tw-passagedata>)", re.S | re.I)
KODE_TWINE = re.compile(
    r"<<(?:link|button|linkreplace|linkappend|linkprepend|click|choice|cycle|option|back|return)\s+[\"']"   # awal tombol: teksnya diterjemahkan
    r"|[\"']\s*(?:\[\[[^\]]*\]\]|[\"'][^\"'\n]*[\"']|\$\w+|_\w+)?\s*>>"                                 # akhir tombol (tujuan dijaga)
    r"|<<(?:link|button|click|choice|actions|back|return)\s+(?=\[\[)"                                    # <<link [[teks|tujuan]]>>
    r"|<</?[^>]*>>"                                                                                     # makro SugarCube lain
    r"|\((?:link(?!-storylet|-show)[a-z-]*|alert|confirm|prompt|dialog):\s*[\"']|[\"'](?:\s*,\s*(?:[\"'][^\"'\n]*[\"']|[$_]\w+))?\s*\)(?:\[(?!\[))?"   # Harlowe (link: "..")
    r"|\{reveal link:\s*'|',\s*(?:text:\s*'|passage:\s*'[^'\n]*'\})|'\}|\{(?:[\w.]+|[a-z][\w ]*:[^{}\n]*|\w+\([^{}\n]*\))\}"   # Chapbook
    r"|\[\[|(?:\||->)[^\]\n]*\](?:\[[^\]\n]*\])?\](?:\s*>>)?|\](?:\[[^\]\n]*\])?\](?:\s*>>)?"                                                                 # link: [[ tampil |tujuan]]
    r"|\((?:[a-z0-9-]+):[^()\n]*(?:\([^()\n]*\)[^()\n]*)*\)"                                           # makro Harlowe (set: ...)
    r"|\|[\w-]+>|<[\w-]+\||\?[\w-]+"                                                                    # hook Harlowe bernama
    r"|<[^<>\n]+>"                                                                                      # tag HTML
    r"|[$_][A-Za-z_]\w*(?:\.[A-Za-z_]\w*|\[[^\]\n]*\])*"                                                           # variabel
    r"|@@[^;\n]*;|@@|''|//|\{\{\{|\}\}\}|~~|\^\^|==|__", re.I)
_KODE_TWINE_AS = {}
_TW_ARG = r"(?:\"[^\"\n]*\"|'[^'\n]*'|[^\s\"'<>]+)"


def kode_twine():
    """KODE_TWINE + makro buatan game yang dikenali Asisten. Isi asisten_tw_makro: 'nama:n' (argumen ke-n makro
    <<nama ...>>), 'h:nama:n' (makro Harlowe (nama: ...)), 'set' (teks di <<set $x to "...">>)."""
    mk = tuple(dict.fromkeys(tuple(SET.get("asisten_tw_makro") or ()) + _TW_GAME["makro"]))
    if not mk:
        return KODE_TWINE
    if mk not in _KODE_TWINE_AS:
        awal, harlowe, sugar = [], False, False
        for x in mk:
            if x == "set":
                awal.append(r"<<set\s+[$_][\w.]+\s*(?:to\b|=)\s*[\"']")
                sugar = True
            elif x.startswith("h:"):
                _, nm, n = x.split(":")
                awal.append(r"\(%s:\s*(?:%s\s*,\s*){%d}[\"']" % (re.escape(nm), _TW_ARG, int(n)))
                harlowe = True
            else:
                nm, n = x.rsplit(":", 1)
                awal.append(r"<<%s\s+(?:%s\s+){%d}[\"']" % (re.escape(nm), _TW_ARG, int(n)))
                sugar = True
        if sugar:
            awal.append(r"[\"'](?:\s+%s)*\s*>>" % _TW_ARG)
        if harlowe:
            awal.append(r"[\"']\s*(?:,[^()\n]*)?\)(?:\[(?!\[))?")
        _KODE_TWINE_AS[mk] = re.compile("|".join(awal) + "|" + KODE_TWINE.pattern, re.I)
    return _KODE_TWINE_AS[mk]


def _tw_kutip_aman(tl, pola):
    """Tanda kutip di dalam isi argumen makro diganti ’ supaya makronya tidak terputus."""
    out, i, q = [], 0, ""
    for m in pola.finditer(tl):
        isi = tl[i:m.start()]
        t = m.group(0)
        out += [isi.replace(q, "’" if q == "'" else "”") if q else isi, t]
        q = t[-1] if t[-1:] in "\"'" and (t.startswith("<<") or t.startswith("(")) else ""
        i = m.end()
    return "".join(out) + tl[i:]


TW_LEWATI_TAG = {"script", "stylesheet", "twine.private", "twine.image", "init", "widget-css"}
TW_LEWATI_NAMA = {"StoryInit", "StoryTitle", "StoryData", "StoryInterface", "PassageReady", "PassageDone",
                  "StorySettings", "StorySettings", "StoryIncludes", "Story JavaScript", "Story Stylesheet"}
TW_ISI_SAJA = {"StoryInit", "PassageReady", "PassageDone"}       # tidak tampil sendiri: hanya literal di makronya yang dibaca


def tw_cek(d, isi):
    for f in isi:
        if f.lower().endswith((".html", ".htm")):
            p = os.path.join(d, f)
            try:
                if os.path.getsize(p) > 200 * 1024 * 1024:
                    continue
                with open(p, "rb") as fh:
                    if RE_TW_STORY.search(fh.read(6 * 1024 * 1024)):
                        return True
            except OSError:
                pass
    return False


def tw_file(pr):
    out = []
    for f in sorted(os.listdir(pr.root)):
        if f.lower().endswith((".html", ".htm")):
            p = os.path.join(pr.root, f)
            if os.path.isfile(p) and RE_TW_STORY.search(_baca(p, "rb")):
                out.append(f)
    return out


def _tw_attr(attr, nama):
    m = re.search(r'\b' + nama + r'\s*=\s*"([^"]*)"', attr) or re.search(r"\b" + nama + r"\s*=\s*'([^']*)'", attr)
    return html_lib.unescape(m.group(1)) if m else ""


def _tw_escape(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")


def _tw_link_normal(baris):
    """[[tujuan]] -> [[tujuan|tujuan]] dan [[tujuan<-tampil]] -> [[tampil|tujuan]] agar tampilannya bisa diterjemahkan
    tanpa mengubah tujuan link."""
    def ganti(m):
        isi, setel = m.group(1), m.group(2) or ""
        if "|" in isi or "->" in isi:
            return m.group(0)
        if "<-" in isi:
            tuju, tampil = isi.split("<-", 1)
            return f"[[{tampil}|{tuju}]{setel}]"
        return f"[[{isi}|{isi}]{setel}]"
    return re.sub(r"\[\[([^\]\n]+)\](\[[^\]\n]*\])?\]", ganti, baris)


def _tw_ada_teks(s):
    sisa = kode_twine().sub(" ", s)
    return bool(re.search(r"[^\W\d_]", sisa))


def tw_baris(teks):
    """-> [(no_baris, isi)] baris yang berisi teks tampil. Blok /* */, <!-- -->, <script>, <style> dilewati."""
    out, dalam = [], None
    br = teks.split("\n")
    kepala = next((i for i, b in enumerate(br) if b.strip() == "--"), -1)       # Chapbook: variabel di atas garis --
    if kepala > 0 and not all(re.match(r"\s*[\w.]+(\s*\([^)]*\))?\s*:|\s*$", b) for b in br[:kepala]):
        kepala = -1
    for i, b in enumerate(br):
        s = b.strip()
        if i <= kepala or re.fullmatch(r"\[(?!\[)[a-zA-Z][^\[\]]*\]", s):      # pengubah Chapbook [if ...], [cont], [align center]
            continue
        if dalam:
            if dalam in s:
                dalam = None
            continue
        for buka, tutup in (("/*", "*/"), ("<!--", "-->"), ("<script", "</script>"), ("<style", "</style>"), ("/%", "%/")):
            if s.lower().startswith(buka) and tutup not in s[len(buka):].lower():
                dalam = tutup
                break
        if dalam or not s or s.startswith("<<set") and "set" not in (SET.get("asisten_tw_makro") or ()) or \
                re.match(r"<<run\b[^>]*>>$|<<script\b|<<widget\b[^>]*>>$|/\*|<!--|::|/%.*%/$", s):
            continue
        if _tw_ada_teks(b):
            out.append((i, b))
    return out


def _tw_lewati(nama, tags):
    return bool(tags & TW_LEWATI_TAG) or nama in TW_LEWATI_NAMA


def tw_ekstrak(pr):
    entries = []
    tw_siapkan(pr)
    for rel in tw_file(pr):
        src = pr.cadangkan(os.path.join(pr.root, rel))
        isi = _baca(src, encoding="utf-8", errors="replace")
        ada = False
        for _m, nama, pid, tags, teks, _lama in tw_passage(isi):
            ada = True
            if "script" in tags:
                for kode, t in js_tampil(teks):
                    if t not in _TW_GAME["banding"]:
                        entries.append(dict(entri(rel, f"P{pid}:{kode}", t, "atribut"), grup=nama))
                continue
            isi_saja = nama in TW_ISI_SAJA
            if _tw_lewati(nama, tags) and not isi_saja:
                continue
            teks = tw_seragam(teks, re.sub(r"\W", "", pid))
            lit = tw_literal_makro(teks)
            span = tw_makro_span(teks)
            banyak = {j for a, b, _n, _h in span if "\n" in teks[a:b] for j in range(teks.count("\n", 0, a), teks.count("\n", 0, b) + 1)}
            if not isi_saja:
                for i, b in tw_baris(teks):
                    if i in banyak:
                        continue
                    e = entri(rel, f"P{pid}:L{i}", _tw_link_normal(b.strip()), "dialog")
                    e["grup"] = nama
                    entries.append(e)
            for k, n, _a, _b, _q, v in lit:
                entries.append(dict(entri(rel, f"P{pid}:M{k}.{n}", v, "atribut"), grup=nama))
        for j, m in enumerate(RE_TW_SKRIP.finditer(isi)):
            for kode, t in js_tampil(m.group(2)):
                if t not in _TW_GAME["banding"]:
                    entries.append(dict(entri(rel, f"J{j}:{kode}", t, "atribut"), grup="skrip cerita"))
        if not ada:
            catat_gagal(pr, rel, re.sub(r"(?s)^.*?<tw-storydata[^>]*>|</tw-storydata>.*$", "", isi)[:60000].encode("utf-8", "replace"), "semua teks cerita", EOFError("tidak ada passage"))
    return entries


def tw_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    n = 0
    tw_siapkan(pr)
    for rel in tw_file(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        src = pr.cadangkan(os.path.join(pr.root, rel))
        isi = _baca(src, encoding="utf-8", errors="replace")
        per_pid, per_js = {}, {}
        for p, e in daftar.items():
            kep, _, ekor = p.partition(":")
            (per_js if kep[:1] == "J" else per_pid).setdefault(kep[1:], []).append((ekor, e))
        ganti = []
        for m, _nama, pid, tags, asal, lama in tw_passage(isi):
            punya = per_pid.get(pid)
            if not punya:
                continue
            kode_e = [(k, e) for k, e in punya if k[:1] in "ST"]
            if kode_e:
                teks = _tw_js_ganti(asal, kode_e, lap)
            else:
                teks = tw_seragam(asal, re.sub(r"\W", "", pid))
                baris = teks.split("\n")
                beda, lit = False, {}
                for k, e in punya:
                    if k[:1] == "M":
                        tl = terjemahan_valid(e, kode_twine(), lap)
                        if tl is not None:
                            a, b = k[1:].split(".")
                            lit[(int(a), int(b))] = (e["original"], tl)
                            lap.dipakai += 1
                        continue
                    i = int(k[1:])
                    tl = terjemahan_valid(e, kode_twine(), lap) if i < len(baris) else None
                    if tl is None:
                        continue
                    tl = _tw_kutip_aman(tl, kode_twine())
                    b = baris[i]
                    baris[i] = b[:len(b) - len(b.lstrip())] + tl.replace("\n", " ").strip()
                    lap.dipakai += 1
                    beda = True
                teks = "\n".join(baris)
                if lit:
                    teks = tw_ganti_literal(teks, lit)
                if not beda and not lit:
                    continue
            if teks != asal:
                ganti.append((m.start(3), m.end(3), tw_escape1(teks) if lama else _tw_escape(teks)))
        for j, m in enumerate(RE_TW_SKRIP.finditer(isi)):
            if str(j) in per_js:
                x = _tw_js_ganti(m.group(2), per_js[str(j)], lap)
                if x != m.group(2):
                    ganti.append((m.start(2), m.end(2), re.sub(r"</(?=script)", r"<\\/", x, flags=re.I)))
        if ganti:
            for a, b, x in sorted(ganti, reverse=True):
                isi = isi[:a] + x + isi[b:]
            tulis_atomik(os.path.join(pr.root, rel), isi.encode("utf-8"))
            n += 1
    return n


def _tw_js_ganti(src, daftar, lap):
    peta = {}
    for k, e in daftar:
        tl = terjemahan_valid(e, kode_twine(), lap)
        if tl is not None:
            peta[k] = tl
            lap.dipakai += 1
    ubah = [(a, b, js_tutup(peta[f"S{k}"], q)) for k, (a, b, q) in enumerate(js_literals(src)) if f"S{k}" in peta]
    ubah += [(a, b, js_tutup(peta[f"T{k}"], "`")) for k, (a, b) in enumerate(js_template(src)) if f"T{k}" in peta]
    for a, b, x in sorted(ubah, reverse=True):
        src = src[:a] + x + src[b:]
    return src
