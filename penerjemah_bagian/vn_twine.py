# Bagian dari penerjemah.py (vn_twine). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- registri
# ---------------------------------------------------------- Twine (SugarCube / Harlowe / Chapbook / Snowman)
# Satu file .html berisi <tw-storydata> dengan <tw-passagedata name=.. pid=..>teks ber-escape HTML</tw-passagedata>.
# Yang diterjemahkan: baris teks tiap passage, teks tampilan link [[tampil|tujuan]] dan teks tombol <<link "..">>.
# Tujuan link, makro, variabel, dan tag HTML dijaga sebagai kode.
RE_TW_STORY = re.compile(rb"<tw-storydata\b", re.I)
RE_TW_PASSAGE = re.compile(r"(<tw-passagedata\b([^>]*)>)(.*?)(</tw-passagedata>)", re.S | re.I)
KODE_TWINE = re.compile(
    r"<<(?:link|button|linkreplace|linkappend|linkprepend|click|choice|actions|cycle|option)\s+[\"']"   # awal tombol: teksnya diterjemahkan
    r"|[\"']\s*(?:\[\[[^\]]*\]\]|[\"'][^\"'\n]*[\"']|\$\w+|_\w+)?\s*>>"                                 # akhir tombol (tujuan dijaga)
    r"|<</?[^>]*>>"                                                                                     # makro SugarCube lain
    r"|\[\[|(?:\||->)[^\]\n]*\]\]|\]\]"                                                                 # link: [[ tampil |tujuan]]
    r"|\((?:[a-z0-9-]+):[^()\n]*(?:\([^()\n]*\)[^()\n]*)*\)"                                           # makro Harlowe (set: ...)
    r"|\|[\w-]+>|<[\w-]+\||\?[\w-]+"                                                                    # hook Harlowe bernama
    r"|<[^<>\n]+>"                                                                                      # tag HTML
    r"|[$_][A-Za-z_][\w.]*(?:\[[^\]\n]*\])?"                                                           # variabel
    r"|@@[^;\n]*;|@@|''|//|\{\{\{|\}\}\}|~~|\^\^|==|__", re.I)
_KODE_TWINE_AS = {}
_TW_ARG = r"(?:\"[^\"\n]*\"|'[^'\n]*'|[^\s\"'<>]+)"


def kode_twine():
    """KODE_TWINE + makro buatan game yang dikenali Asisten. Isi asisten_tw_makro: 'nama:n' (argumen ke-n makro
    <<nama ...>>), 'h:nama:n' (makro Harlowe (nama: ...)), 'set' (teks di <<set $x to "...">>)."""
    mk = tuple(SET.get("asisten_tw_makro") or ())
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
TW_LEWATI_NAMA = {"StoryInit", "StoryTitle", "StoryData", "StoryShare", "StoryInterface", "PassageReady", "PassageDone",
                  "StorySettings", "StoryBanner", "StoryAuthor", "StoryCaption", "StoryMenu", "StorySubtitle",
                  "PassageHeader", "PassageFooter", "Story JavaScript", "Story Stylesheet"}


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
        isi = m.group(1)
        if "|" in isi or "->" in isi:
            return m.group(0)
        if "<-" in isi:
            tuju, tampil = isi.split("<-", 1)
            return f"[[{tampil}|{tuju}]]"
        if "][" in isi:          # [[link][setter]] SugarCube: biarkan
            return m.group(0)
        return f"[[{isi}|{isi}]]"
    return re.sub(r"\[\[([^\]\n]+)\]\]", ganti, baris)


def _tw_ada_teks(s):
    sisa = kode_twine().sub(" ", s)
    return bool(re.search(r"[^\W\d_]", sisa))


def tw_baris(teks):
    """-> [(no_baris, isi)] baris yang berisi teks tampil. Blok /* */, <!-- -->, <script>, <style> dilewati."""
    out, dalam = [], None
    for i, b in enumerate(teks.split("\n")):
        s = b.strip()
        if dalam:
            if dalam in s:
                dalam = None
            continue
        for buka, tutup in (("/*", "*/"), ("<!--", "-->"), ("<script", "</script>"), ("<style", "</style>"), ("/%", "%/")):
            if s.lower().startswith(buka) and tutup not in s[len(buka):].lower():
                dalam = tutup
                break
        if dalam or not s or s.startswith("<<set") and "set" not in (SET.get("asisten_tw_makro") or ()) or \
                s.startswith(("/*", "<!--", "<<run", "<<script", "<<widget", "::")):
            continue
        if _tw_ada_teks(b):
            out.append((i, b))
    return out


def tw_ekstrak(pr):
    entries = []
    for rel in tw_file(pr):
        src = pr.cadangkan(os.path.join(pr.root, rel))
        isi = _baca(src, encoding="utf-8", errors="replace")
        for m in RE_TW_PASSAGE.finditer(isi):
            attr = m.group(2)
            nama, pid = _tw_attr(attr, "name"), _tw_attr(attr, "pid")
            tags = set(_tw_attr(attr, "tags").split())
            if tags & TW_LEWATI_TAG or nama in TW_LEWATI_NAMA:
                continue
            teks = html_lib.unescape(m.group(3))
            for i, b in tw_baris(teks):
                e = entri(rel, f"P{pid}:L{i}", _tw_link_normal(b.strip()), "dialog")
                e["grup"] = nama
                entries.append(e)
    return entries


def tw_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    n = 0
    for rel in tw_file(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        src = pr.cadangkan(os.path.join(pr.root, rel))
        isi = _baca(src, encoding="utf-8", errors="replace")
        ubah = [0]

        def ganti(m):
            pid = _tw_attr(m.group(2), "pid")
            teks = html_lib.unescape(m.group(3))
            baris = teks.split("\n")
            beda = False
            for i, b in enumerate(baris):
                e = daftar.get(f"P{pid}:L{i}")
                if not e:
                    continue
                tl = terjemahan_valid(e, kode_twine(), lap)
                if tl is None:
                    continue
                if SET.get("asisten_tw_makro"):
                    tl = _tw_kutip_aman(tl, kode_twine())
                indent = b[:len(b) - len(b.lstrip())]
                baris[i] = indent + tl.replace("\n", " ").strip()
                lap.dipakai += 1
                beda = True
            if not beda:
                return m.group(0)
            ubah[0] += 1
            return m.group(1) + _tw_escape("\n".join(baris)) + m.group(4)
        baru = RE_TW_PASSAGE.sub(ganti, isi)
        if ubah[0]:
            tulis_atomik(os.path.join(pr.root, rel), baru.encode("utf-8"))
            n += 1
    return n

