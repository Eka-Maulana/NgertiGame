# Bagian dari penerjemah.py (rpgm_isi). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# RPG MAKER MV / MZ: teks tampil di luar kotak dialog
# ==========================================================
# Yang dinilai di sini: parameter plugin, literal di js/plugins, skrip event (355/655, isi variabel 122), dan perintah plugin 356.
# Putusannya lokal dari tiga bukti: keterangan parameter di kepala plugin (@type/@desc), tempat teks dipakai di kode (drawText, addCommand,
# console.log, pembanding), dan bentuk semua isi satu wadah. Yang meragukan tetap masuk Tinjau seperti semula.
_JS_TAMPIL = re.compile(r"(?i)^(addcommand|drawitemtext|alert|confirm|prompt|notify|settext|addtext|setchoices|setspeakername|"
                        r"(draw|set|add|show|display|push|write|print|make|create|open|start|change|update)\w*(text(ex)?|texts|message|msg|label|title|caption|notice|line|hint|tooltip|popup|dialog(ue)?|"
                        r"subtitle|description|speech|balloontext|toast|telop))$")
_JS_KODE = re.compile(r"(?i)^(log|warn|error|info|debug|assert|trace|\w*error|parameters|registercommand|require|import|regexp|loadscript|"
                      r"(load|reserve|request|play|preload|stop|get|has|remove|find|query|is|register|fetch|import|parse|replay|save|read|delete|clear)\w*|"
                      r"createelement|addeventlistener|setattribute|setproperty|indexof|includes|match|matchall|replace|replaceall|split|join|startswith|endswith|search|test|exec|"
                      r"hasownproperty|defineproperty|sethandler|callhandler|callsymbol|selectsymbol|setfont|loadfont|erasepicture|showpicture|symbol|tostring|"
                      r"addloadlistener|on|off|once|emit|use|define|bitmap|blt|setitem|concat|padstart|padend|eval|function|setfaceimage|setimage|setweather|gotoscene|goto|push|unshift)$")
_JS_ARG_TAMPIL = {"addcommand": (0,), "alert": (0,), "confirm": (0,), "prompt": (0, 1)}
_TIPE_KODE = {"file", "number", "boolean", "select", "combo", "variable", "switch", "actor", "class", "skill", "item", "weapon", "armor", "enemy", "troop",
              "state", "animation", "tileset", "common_event", "icon", "color", "hidden", "location", "map", "dir"}
_RE_DESC_TAMPIL = re.compile(r"(?i)\b(text|label|caption|words?|title|message|vocab\w*|term|phrase|string|name)\b[^.\n]{0,60}\b(display(ed)?|shown?|appears?|drawn?|used (for|as)|for the|of the|when|on the)\b|"
                             r"\b(display(ed)?|shown?|appears?)\b[^.\n]{0,40}\b(text|label|name|message|title|word)|表示(する|される|名|テキスト|文字)|(文字列|テキスト|文章|名称|用語|メッセージ|説明文)")
_RE_DESC_KODE = re.compile(r"(?i)\b(file ?name|filename|path|folder|symbol|scene|formula|eval|code|javascript|css|colou?r|font|ids?|regexp?|key|notetag|tag|plugin command|"
                           r"variable|switch|url|separat\w+|comma)\b|ファイル|フォント|色|シンボル|識別|数式|スクリプト|タグ|キー")
_RE_NILAI_KODE = re.compile(r"\breturn\b[^.!?]*;|=>|\$(game|data)\w+|\bthis\.|\bfunction\s*\(|^\s*(rgba?|hsla?)\(|^#[0-9a-fA-F]{3,8}$|&&|\|\||\w\(\w*\);?$|^\s*(true|false|null)\s*$|"
                            r"^[\w./\\-]+\.(png|jpe?g|ogg|m4a|wav|js|json|webp|webm|mp4|ttf|otf|woff2?|css)$|^(img|audio|fonts?|data|js|movies)/")
# nama kunci boleh berisi "/" atau "~" ("Text/Color"); di jalur entri keduanya disamarkan supaya jalurnya tidak terpotong
_JALUR_MASUK, _JALUR_KELUAR = str.maketrans({"/": "\ue02f", "~": "\ue07e"}), str.maketrans({"\ue02f": "/", "\ue07e": "~"})


def js_topeng(src, lits=None):
    """Sumber JS yang isi string, template, dan komentarnya dikosongkan (panjang tetap), supaya kurung bisa dihitung."""
    s = js_sumber(src)
    return s.topeng if s is not None and (lits is None or lits == s.lits) else js_topeng_py(src, lits)


def js_topeng_py(src, lits=None, templat=None):
    b = list(src)
    for a, z, _ in lits if lits is not None else js_literals(src):
        b[a:z] = "\x01" * (z - a)
    for a, z in templat if templat is not None else js_template(src):
        b[a:z] = "\x01" * (z - a)
    s = "".join(b)
    return re.sub(r"//[^\n]*|/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), s, flags=re.S)


def js_konteks(topeng, a, b):
    """Tempat sebuah literal [a, b) dipakai. -> ("banding"|"kunci"|"panggil"|"isi"|"balik"|"lain", nama, nomor argumen)"""
    s = _JS_TOPENG.get(topeng) if len(topeng) >= JS_SIMPAN_MIN else None
    if s is None:
        return js_konteks_py(topeng, a, b)
    h = s.konteks.get((a, b))
    if h is None:
        h = s.konteks[a, b] = js_konteks_py(topeng, a, b)
    return h


def js_konteks_py(topeng, a, b):
    kiri, kanan = topeng[max(0, a - 1201):a - 1], topeng[b + 1:b + 40].lstrip()
    if re.match(r"[!=]==?|in\b", kanan) or re.search(r"([!=]==?|\bcase)\s*$", kiri):
        return "banding", "", 0
    if re.match(r":(?!:)", kanan) and re.search(r"[{,]\s*$", kiri):
        return "kunci", "", 0
    if re.search(r"\[\s*$", kiri) and kanan.startswith("]") and re.search(r"[\w$)\]]\s*\[\s*$", kiri):
        return "kunci", "", 0
    d, koma, i, dalam = 0, 0, len(kiri) - 1, 0
    while i >= 0:
        c = kiri[i]
        if c in ")]}":
            d += 1
        elif c in "([{":
            if d:
                d -= 1
            elif c == "(":
                m = re.search(r"([\w$]+)\s*$", kiri[:i])
                nm = m.group(1) if m else ""
                if nm in ("if", "while", "for", "switch", "return", ""):
                    if nm == "return":
                        return "balik", "", 0
                    koma = 0
                else:
                    if nm == "add" and re.search(r"(?i)message\s*\.\s*add\s*$", kiri[:i]):
                        nm = "addText"
                    if nm == "push" and re.search(r"(?i)(text|message|line|log)s?\s*\.\s*push\s*$", kiri[:i]):
                        nm = "addText"
                    if nm in ("text", "innerText") and re.search(r"\.\s*text\s*$", kiri[:i]):
                        nm = "addText"                       # $(...).text("...")
                    if nm in ("setup", "create") and re.search(r"\bDialog\s*\.\s*\w+\s*$", kiri[:i]):
                        nm = "addText"                       # SugarCube: judul jendela
                    if re.search(r"(?i)\bconsole\s*\.\s*\w+\s*$|\bnew\s+\w*Error\s*$", kiri[:i]):
                        nm = "log"
                    return "panggil", nm, koma
            elif c == "[":
                koma, dalam = 0, dalam + 1
            else:
                koma, dalam = 0, dalam + 1
        elif not d:
            if c == ",":
                koma += 1
            elif c == ";":
                break
            elif c == ":" and dalam == 0:
                m = re.search(r"[\"']?([\w$]+)[\"']?\s*$", kiri[:i].replace("\x01", ""))
                if m and not re.search(r"\?[^?:]*$", kiri[:i]) and re.search(r"[{,]\s*[\"']?[\w$]+[\"']?\s*$", kiri[:i].replace("\x01", "")):
                    nm = m.group(1)
                    if not jenis_kunci(nm):                  # labels = {yes: "...", no: "..."}: nama wadahnya yang menentukan
                        w = re.search(r"([\w$]+)\s*[=:]\s*\{[^{}]*$", kiri[:i])
                        if w and jenis_kunci(re.sub(r"s$", "", w.group(1))) == "tampil":
                            nm = w.group(1)
                    return "isi", nm, 0
            elif c == "=" and kiri[i - 1:i] not in ("=", "!", "<", ">") and kiri[i + 1:i + 2] not in ("=", ">"):
                m = re.search(r"([\w$]+)\s*(?:\[[^\]]*\]\s*)?[+]?$", kiri[:i])
                if re.search(r"\bTextManager\s*\.\s*[\w$]+\s*$", kiri[:i]):
                    return "isi", "text", 0
                return "isi", m.group(1) if m else "", 0
            elif c == "n" and re.search(r"\breturn$", kiri[:i + 1]):
                return "balik", "", 0
        i -= 1
    return "lain", "", 0


def js_putus(teks, konteks):
    """Literal kode ini tampil ke pemain? True | False | None (ragu)."""
    k = kuat_teks(teks)
    if not k or _RE_NILAI_KODE.search(teks.strip()):
        return False
    jenis, nm, arg = konteks
    if jenis in ("banding", "kunci"):
        return False
    if jenis == "panggil":
        rendah = nm.lower()
        if _JS_TAMPIL.match(nm):
            return arg in _JS_ARG_TAMPIL.get(rendah, (0,)) if k == 1 or rendah in _JS_ARG_TAMPIL else True
        if _JS_KODE.match(nm):
            return False
        return True if k == 2 else None
    if jenis == "isi":
        jk = jenis_kunci(nm) or jenis_kunci(re.sub(r"s$", "", nm))
        if jk == "kode":
            return False
        if jk == "tampil":
            return True
        return True if k == 2 else None
    return True if k == 2 else None


# ---------- kepala plugin: @param / @arg / struct ----------
def js_kepala_plugin(src):
    """-> {nama_param_kecil: {"tipe": set, "desc": str, "opsi": set}} dari blok /*: ... */ dan /*~struct~...*/ (semua bahasa)."""
    out = {}
    for m in re.finditer(r"/\*[:~](.*?)\*/", src, re.S):
        cur, kunci = None, ""
        for br in m.group(1).split("\n"):
            br = re.sub(r"^\s*\*?\s?", "", br).rstrip()
            t = re.match(r"@(\w+)\s*(.*)$", br)
            if not t:
                if cur is not None and kunci in ("desc", "text") and br.strip():
                    cur["desc"] += " " + br.strip()
                continue
            kunci, isi = t.group(1).lower(), t.group(2).strip()
            if kunci in ("param", "arg"):
                cur = out.setdefault(isi.lower(), {"tipe": set(), "desc": "", "opsi": set()})
            elif kunci in ("command", "help", "plugindesc", "author", "target", "base", "orderafter", "url"):
                cur = None
            elif cur is not None:
                if kunci == "type":
                    cur["tipe"].add(re.sub(r"(\[\])+$", "", isi.split("<")[0].strip().lower()))
                elif kunci in ("desc", "text"):
                    cur["desc"] += " " + isi
                elif kunci in ("option", "value"):
                    cur["opsi"].add(isi)
    return out


def _js_kepala(pr, nama):
    """Kepala + kode satu plugin (sekali baca per proses)."""
    simpan = pr.__dict__.setdefault("_kepala_plugin", {})
    if nama not in simpan:
        simpan[nama] = {}
        d = ci(ci(pr.root, "js") or "", "plugins") if ci(pr.root, "js") else None
        p = d
        for b in str(nama).split("/"):
            p = ci(p, b) if p and b != str(nama).split("/")[-1] else p and ci(p, b + ".js")
        if p and os.path.isfile(p):
            try:
                simpan[nama] = js_kepala_plugin(_baca(pr.cadangkan(p), encoding="utf-8-sig", errors="replace"))
            except Exception:
                catat_galat_diam()
    return simpan[nama]


def param_putus(kunci, nilai, ket, saudara=()):
    """Semua isi satu parameter (atau satu field struct) -> True (tampil) | False (teknis) | None (ragu)."""
    v = [str(x) for x in nilai if str(x or "").strip()]
    if not v or any(_RE_NILAI_KODE.search(x.strip()) for x in v):
        return False
    k = [kuat_teks(x) for x in v]
    n, s2, s1 = len(v), k.count(2), k.count(1)
    ket = ket or {}
    if ket.get("tipe") and ket["tipe"] <= _TIPE_KODE or ket.get("opsi") and all(x in ket["opsi"] for x in v):
        return False
    if s2 + s1 < 0.6 * n and not (ket.get("desc") and _RE_DESC_TAMPIL.search(ket["desc"])):
        return False
    tok = token_kunci(kunci)
    jk = jenis_kunci(kunci)
    if jk == "" and nama_benda(kunci, [x for x in saudara if jenis_kunci(x) == "tampil"] and ("description",), v) and len(v) >= 2:
        return True
    if jk == "tampil":
        return True
    if jk == "" and re.search(r"表示|テキスト|文字列|文章|名称|用語|メッセージ|説明|ヘルプ|タイトル|見出し|ラベル|コマンド名", str(kunci)):
        return True
    ds = ket.get("desc") or ""
    if ds and _RE_DESC_TAMPIL.search(ds) and not _RE_DESC_KODE.search(ds) and jk != "kode":
        return True
    if jk == "kode":
        return False
    if s2 >= 0.5 * n:
        return True
    if tok and (tok[0] in ("text", "vocab", "word", "label", "term", "message", "msg", "caption") or tok[-1] in ("name", "vocab", "term", "command", "nama")):
        # "Name" di samping "Symbol"/"Key"/"Id": label perintah; sendirian dan pendek: bisa nama aset
        teman = {t for s in saudara for t in token_kunci(s)[-1:]}
        if tok[0] in ("text", "vocab", "word", "label", "term", "message", "msg", "caption") or tok[-1] in ("vocab", "term") or \
                teman & {"symbol", "key", "id", "icon", "ext", "desc", "description", "enable", "show", "code", "switch", "text", "help"}:
            return True
    return None


def mv_param_kumpul(pr, arr):
    """Semua string parameter plugin aktif per wadah. -> {(no, plugin, jalur tanpa nomor): {"kunci", "isi": [(path, teks)], "saudara"}}"""
    wadah = {}

    def jalan(v, path, dasar, kunci, saudara, no, nama, dalam):
        if isinstance(v, dict):
            for k, x in v.items():
                jalan(x, f"{path}/{str(k).translate(_JALUR_MASUK)}", dasar + (str(k),), str(k), tuple(v), no, nama, dalam)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                jalan(x, f"{path}/{i}", dasar, kunci, saudara, no, nama, dalam)
        elif isinstance(v, str):
            t = v.strip()
            if t[:1] in "{[\"" and t[-1:] in "}]\"" and len(t) > 1 and dalam < 6:
                try:
                    isi = json.loads(t)
                except ValueError:
                    isi = None
                if isinstance(isi, (dict, list)) or isinstance(isi, str) and t[0] == '"':
                    jalan(isi, path + "~", dasar, kunci, saudara, no, nama, dalam + 1)
                    return
            if t:
                w = wadah.setdefault((no, nama, dasar), {"kunci": kunci, "isi": [], "saudara": saudara})
                w["isi"].append((path, v))
    for no, p in enumerate(arr):
        if p.get("status"):
            jalan(p.get("parameters") or {}, str(no), (), "", (), no, str(p.get("name") or ""), 0)
    return wadah


def mv_param_tampil(pr, arr):
    """-> [(path, teks)] parameter plugin yang jelas tampil ke pemain."""
    out = []
    for (no, nama, dasar), w in mv_param_kumpul(pr, arr).items():
        ket = _js_kepala(pr, nama).get(w["kunci"].lower())
        if param_putus(w["kunci"], [t for _, t in w["isi"]], ket, w["saudara"]):
            out += [(p, t) for p, t in w["isi"] if kuat_teks(t) or ket and layak_teks(t)]
    return out


# ---------- skrip & perintah event ----------
def _mv_var_tampil(data):
    """Nomor variabel yang ditampilkan lewat \\V[n] di teks game (semua peta)."""
    out = set()
    for d in data.values():
        for m in re.finditer(r"\\\\*[vV]\[(\d+)\]", json.dumps(d, ensure_ascii=False)):
            out.add(int(m.group(1)))
    return out


def mv_skrip_literal(kode, var_tampil=(), banding=()):
    """Literal yang tampil ke pemain di skrip event. -> [(nomor literal, teks)]"""
    lits = js_literals(kode)
    if not lits:
        return []
    tp, out = js_topeng(kode, lits), []
    for k, (a, b, _) in enumerate(lits):
        t = js_buka(kode[a:b])
        kt = js_konteks(tp, a, b)
        if kt[0] == "panggil" and kt[1] == "setValue" and kt[2] == 1 and kuat_teks(t):
            m = re.search(r"gameVariables\s*\.\s*setValue\s*\(\s*(\d+)\s*,\s*$", tp[:a - 1])
            if m and int(m.group(1)) in var_tampil and t not in banding or m and kuat_teks(t) == 2 and t not in banding:
                out.append((k, t))
            continue
        if js_putus(t, kt):
            out.append((k, t))
    return out


def _mv_semua_daftar(data):
    """-> (file, path daftar, daftar perintah, judul) untuk semua event."""
    for nama, d in data.items():
        base = nama.lower()
        if isinstance(d, dict):
            for ei, ev in enumerate(d.get("events") or []):
                for pi, pg in enumerate((ev or {}).get("pages") or []):
                    yield nama, f"events/{ei}/pages/{pi}/list", pg.get("list") or [], f"Event {ei} '{(ev or {}).get('name', '')}' • halaman {pi + 1}"
        elif isinstance(d, list) and base == "commonevents.json":
            for i, ce in enumerate(d):
                if isinstance(ce, dict):
                    yield nama, f"{i}/list", ce.get("list") or [], f"Event umum #{i} '{ce.get('name', '')}'"
        elif isinstance(d, list) and base == "troops.json":
            for i, tr in enumerate(d):
                for pi, pg in enumerate((tr or {}).get("pages") or []):
                    yield nama, f"{i}/pages/{pi}/list", pg.get("list") or [], f"Troop #{i} '{(tr or {}).get('name', '')}' • halaman {pi + 1}"


def _potong_perintah(s):
    """'D_TEXT The gate opens 24' -> (awal, akhir) bagian teksnya: tanpa nama perintah dan angka/penanda di kedua ujung."""
    m = re.match(r"\s*\S+\s+", s)
    if not m:
        return None
    a, b = m.end(), len(s.rstrip())
    while True:
        k = re.match(r"(?:-?\d+(?:\.\d+)?|true|false|on|off|#[0-9a-fA-F]{6})\s+", s[a:b])
        if not k:
            break
        a += k.end()
    while True:
        k = re.search(r"\s+(?:-?\d+(?:\.\d+)?|true|false|on|off|#[0-9a-fA-F]{6})$", s[a:b])
        if not k:
            break
        b = a + k.start()
    if s[a:a + 1] in "\"'" and s[b - 1:b] == s[a] and b - a > 2:
        a, b = a + 1, b - 1
    return (a, b) if b > a else None


def mv_isi_event(data, sudah, pr=None):
    """Teks tampil di skrip event, isi variabel, dan perintah plugin lama. data: {file: objek json}. -> entri"""
    out = []
    var = _mv_var_tampil(data)
    semua = list(_mv_semua_daftar(data))
    banding, per_cmd = set(), {}
    for nama, path, lst, judul in semua:
        for i, c in enumerate(lst):
            if not isinstance(c, dict):
                continue
            kode, par = c.get("code"), c.get("parameters") or []
            if kode == 111 and len(par) > 1 and par[0] == 12 and isinstance(par[1], str):
                banding |= {js_buka(par[1][a:b]) for a, b, _ in js_literals(par[1])}
            elif kode == 356 and par and isinstance(par[0], str):
                pt = _potong_perintah(par[0])
                if pt:
                    per_cmd.setdefault(par[0].split()[0].lower(), []).append((nama, path, i, par[0], pt, judul))

    def tambah(nama, path, teks, kind, judul):
        if (nama, path) not in sudah:
            out.append(dict(entri(nama, path, teks, kind), grup=judul, lokal=1))
    arg = {}                                              # argumen perintah plugin MZ (357), dinilai per argumen di semua event
    for nama, path, lst, judul in semua if pr is not None else ():
        for i, c in enumerate(lst):
            par = c.get("parameters") or [] if isinstance(c, dict) and c.get("code") == 357 else []
            if len(par) > 3 and isinstance(par[3], dict):
                for jalur, k, v in mv_arg_daun(par[3]):
                    if v.strip():
                        arg.setdefault((str(par[0]), k), []).append((nama, f"{path}/{i}/parameters/3/{jalur}", v, judul, tuple(par[3])))
    for (plug, k), isi in arg.items():
        kn = k.rsplit("/", 1)[-1]
        if param_putus(kn, [x[2] for x in isi], _js_kepala(pr, plug).get(kn.lower()), isi[0][4]):
            for nama, jalur, v, judul, _s in isi:
                if kuat_teks(v):
                    tambah(nama, jalur, v, "sistem", judul)
    for cmd, isi in per_cmd.items():
        v = [s[a:b] for _, _, _, s, (a, b), _ in isi]
        k = [kuat_teks(x) for x in v]
        if k.count(2) and k.count(2) + k.count(1) >= 0.7 * len(k) and k.count(2) >= 0.4 * len(k):
            spasi = any(" " in x for x in v)
            for nama, path, i, s, (a, b), judul in isi:
                if kuat_teks(s[a:b]):
                    tambah(nama, f"{path}/{i}/cmd/{a}/{len(s) - b}/{int(spasi)}", s[a:b], "sistem", judul)
    for nama, path, lst, judul in semua:
        i = 0
        while i < len(lst):
            c = lst[i]
            kode, par = (c.get("code"), c.get("parameters") or []) if isinstance(c, dict) else (0, [])
            if kode == 355 and par:
                j, baris = i + 1, [str(par[0])]
                while j < len(lst) and isinstance(lst[j], dict) and lst[j].get("code") == 655:
                    baris.append(str((lst[j].get("parameters") or [""])[0]))
                    j += 1
                for k, t in mv_skrip_literal("\n".join(baris), var, banding):
                    tambah(nama, f"{path}/{i}/script_lit/{k}", t, "script_aman", judul)
                i = j
                continue
            if kode == 122 and len(par) > 4 and par[3] == 4 and isinstance(par[4], str):
                dilihat = any(x in var for x in range(int(par[0]), int(par[1]) + 1)) if str(par[0]).isdigit() and str(par[1]).isdigit() else False
                lits = js_literals(par[4])
                tp = js_topeng(par[4], lits)
                for k, (a, b, _) in enumerate(lits):
                    t = js_buka(par[4][a:b])
                    if kuat_teks(t) >= (1 if dilihat else 2) and t not in banding and js_konteks(tp, a, b)[0] in ("lain", "isi"):
                        tambah(nama, f"{path}/{i}/var_lit/{k}", t, "script_aman", judul)
            i += 1
    return out


def mv_ganti_literal(kode, daftar):
    """daftar: {nomor literal: (asli, terjemahan)}. -> (kode baru, nomor yang berhasil)"""
    out, pos, ok = [], 0, set()
    for k, (a, b, q) in enumerate(js_literals(kode)):
        if k in daftar and js_buka(kode[a:b]) == daftar[k][0]:
            out += [kode[pos:a], js_tutup(daftar[k][1], q)]
            pos = b
            ok.add(k)
    out.append(kode[pos:])
    return "".join(out), ok


def mv_terapkan_isi(data, daftar, lap):
    """Inject entri script_lit / var_lit / cmd. Harus dijalankan sebelum mv_terapkan mengubah panjang daftar perintah."""
    kel = {}
    for e, tl in daftar:
        t = e["path"].split("/")
        jenis = next(x for x in ("script_lit", "var_lit", "cmd") if x in t)
        p = t.index(jenis)
        kel.setdefault((jenis, "/".join(t[:p - 1]), int(t[p - 1])), []).append((t[p + 1:], e, tl))
    for (jenis, dasar, i), isi in sorted(kel.items(), key=lambda x: -x[0][2]):
        try:
            lst = resolve(data, dasar.split("/"))
            c = lst[i]
            if jenis == "cmd":
                for (a, z, sp), e, tl in isi:
                    s = c["parameters"][0]
                    a, z = int(a), len(s) - int(z)
                    if s[a:z] != e["original"]:
                        raise KeyError(i)
                    tl = re.sub(r"\s*\n\s*", " ", tl).strip()
                    # perintah yang isinya tak pernah berspasi: plugin memecah di spasi, jadi dipakai spasi tak terputus
                    c["parameters"][0] = s[:a] + (tl if sp == "1" else tl.replace(" ", "\u00a0")) + s[z:]
                    lap.dipakai += 1
                continue
            if jenis == "var_lit":
                c["parameters"][4], ok = mv_ganti_literal(c["parameters"][4], {int(x[0]): (e["original"], tl) for x, e, tl in isi})
            else:
                j = i + 1
                while j < len(lst) and isinstance(lst[j], dict) and lst[j].get("code") == 655:
                    j += 1
                lama = "\n".join(str((x.get("parameters") or [""])[0]) for x in lst[i:j])
                baru, ok = mv_ganti_literal(lama, {int(x[0]): (e["original"], tl) for x, e, tl in isi})
                br = baru.split("\n")                       # jumlah barisnya tetap: terjemahan di literal memakai \\n
                for x, y in zip(lst[i:j], br):
                    x.setdefault("parameters", [""])[0] = y
            for x, e, _ in isi:
                if int(x[0]) in ok:
                    lap.dipakai += 1
                else:
                    lap.lewati(e, "literal skrip tidak ditemukan lagi (game berubah?)")
        except (KeyError, IndexError, TypeError, ValueError, StopIteration):
            for _, e, _ in isi:
                lap.lewati(e, "lokasi tidak ditemukan di file (game berubah?)")


# ---------- js/plugins/*.js ----------
def js_tampil(src):
    """Literal & template yang jelas tampil ke pemain. -> [(kode S/T, teks)]"""
    s = js_sumber(src)
    if s is None:
        return _js_tampil(src)
    if s.tampil is None:
        s.tampil = _js_tampil(src)
    return list(s.tampil)


def _js_tampil(src):
    lits = js_literals(src)
    tp, out = js_topeng(src, lits), []
    for k, (a, b, _) in enumerate(lits):
        t = js_buka(src[a:b])
        if t.strip() and js_putus(t, js_konteks(tp, a, b)):
            out.append((f"S{k}", t))
    for k, (a, b) in enumerate(js_template(src)):
        t = js_buka_tpl(src[a:b])
        if re.search(r"[^\W\d_]{2}", t) and not re.search(r"</?\w+[^>]*>|[{};]", t):
            aw = src.rfind("`", 0, a)
            ak = src.find("`", b)
            kt = js_konteks(tp, aw + 1, ak if ak > 0 else b)
            # potongan pendek di sekitar ${...} (" coins") hanya diambil bila jelas digambar ke layar
            if js_putus(t, kt) or kt[0] == "panggil" and _JS_TAMPIL.match(kt[1]) and kt[2] == 0 and re.search(r"(^|\s)[^\W\d_]{3,}", t):
                out.append((f"T{k}", t))
    return out


def mv_isi_plugin(pr):
    """Entri parameter plugin dan literal kode plugin aktif yang jelas tampil."""
    out = []
    js = ci(pr.root, "js")
    pj = ci(js, "plugins.js") if js else None
    if not pj:
        return out
    try:
        _, arr, _ = plugins_js_baca(pr.cadangkan(pj))
    except Exception:
        return out
    for path, t in mv_param_tampil(pr, arr):
        out.append(dict(entri("js/plugins.js", path, t, "plugin"), lokal=1))
    folder = ci(js, "plugins")
    aktif = {str(p.get("name") or "").lower() for p in arr if p.get("status")}
    for f in sorted(os.listdir(folder)) if folder else ():
        if f.lower().endswith(".js") and f[:-3].lower() in aktif:
            p = os.path.join(folder, f)
            try:
                if os.path.getsize(p) > 3 * 1048576:
                    continue
                src = _baca(pr.cadangkan(p), encoding="utf-8-sig")
            except Exception:
                continue
            if max(map(len, src.split("\n")), default=0) > 20000:
                continue                                  # pustaka yang dimampatkan jadi satu baris
            out += [dict(entri(pr.rel(p), kode, t, "js"), lokal=1) for kode, t in js_tampil(src)]
    return out


# ---------- nama barang/jurus/istilah yang dipakai plugin & skrip sebagai pengenal ----------
# Nama yang dirujuk di notetag, skrip event, perintah plugin, atau parameter boleh diterjemahkan asalkan semua rujukannya ikut berubah.
# Yang tetap ditahan (Tinjau): nama yang juga dipakai sebagai literal di kode plugin, atau sama dengan nama file gambar/suara.
def _re_utuh(o):
    """Nama utuh, bukan bagian dari kata lain."""
    return re.compile((r"(?<![\w$])" if re.match(r"\w", o) and o[0].isascii() else "") + re.escape(o) + (r"(?![\w$])" if re.search(r"\w$", o) and o[-1].isascii() else ""))


def _nama_aset(pr):
    out = set()
    for d in ("img", "audio", "movies", "Graphics", "Audio"):
        p = ci(pr.root, d)
        for _, _, fs in os.walk(p) if p else ():
            out.update(os.path.splitext(f)[0] for f in fs)
    return out


def mv_rujukan_ikut(pr, calon):
    """calon: {nama}. -> {nama: None (aman, rujukannya bisa ikut) | alasan ditahan}. Nama yang tidak dirujuk sama sekali tidak dimuat."""
    aset = _nama_aset(pr)
    js = ci(pr.root, "js")
    kode, komentar = [], []                                   # literal kode plugin yang bukan teks tampil
    folder = ci(js, "plugins") if js else None
    for f in sorted(os.listdir(folder)) if folder else ():
        if f.lower().endswith(".js"):
            try:
                src = _baca(pr.cadangkan(os.path.join(folder, f)), encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            tampil = {t for _, t in js_tampil(src)}
            kode += [(pr.rel(os.path.join(folder, f)), t) for t in {js_buka(src[a:b]) for a, b, _ in js_literals(src)} - tampil if t.strip()]
    lit = {}
    for f, t in kode:
        lit.setdefault(t, f)
    ruj = [(lb, t) for lb, t in korpus_rujukan(pr) if not lb.startswith("js/plugins/")]
    gabung = "\x00".join(t for _, t in ruj)
    del komentar
    out = {}
    for o in calon:
        if o in lit:
            out[o] = lit[o] + " (dipakai di kode plugin)"
        elif o not in gabung and json.dumps(o, ensure_ascii=False)[1:-1] not in gabung:
            continue
        elif o in aset:
            out[o] = "sama dengan nama file gambar/suara"
        else:
            out[o] = None
    return out


def _ikut_literal(kode, peta):
    ganti = {}
    for k, (a, b, _) in enumerate(js_literals(kode)):
        t = js_buka(kode[a:b])
        if t in peta:
            ganti[k] = (t, peta[t])
    return mv_ganti_literal(kode, ganti)[0] if ganti else kode


def _note_ikut(s, peta, pola, literal):
    """Ganti nama yang dirujuk di notetag atau komentar bertag: hanya di dalam tag/isi tag, bukan kalimat bebas."""
    if not isinstance(s, str) or not any(o in s for o in peta):
        return s
    out, buka = [], ""
    for br in s.split("\n"):
        m = re.match(r"\s*<(/?)([^<>:]+)>\s*$", br)
        if m:
            buka = "" if m.group(1) else m.group(2)
        elif "<" in br:
            br = re.sub(r"(<[^<>:]+:)([^<>]*)(>)", lambda x: x.group(1) + _ganti_nama(x.group(2), pola) + x.group(3) if kuat_teks(x.group(2)) < 2 else x.group(0), br)
        elif buka and re.search(r"[;{}=]", br):
            br = literal(br)
        elif buka and kuat_teks(br) < 2:
            br = _ganti_nama(br, pola)
        out.append(br)
    return "\n".join(out)


def mv_terapkan_ikut(data, peta):
    """Ganti rujukan nama di note, komentar bertag, skrip, syarat, isi variabel, dan argumen perintah plugin. -> jumlah perubahan"""
    pola = [(_re_utuh(o), tl) for o, tl in sorted(peta.items(), key=lambda x: -len(x[0]))]
    n = 0

    def catatan(s):
        return _note_ikut(s, peta, pola, lambda br: _ikut_literal(br, peta))

    def nilai(v):
        if isinstance(v, str):
            t = v.strip()
            if t[:1] in "{[" and t[-1:] in "}]":
                try:
                    o = json.loads(t)
                except ValueError:
                    return v
                b = nilai(o)
                return json.dumps(b, ensure_ascii=False, separators=(",", ":")) if b != o else v
            return peta.get(v, v)
        if isinstance(v, list):
            return [nilai(x) for x in v]
        if isinstance(v, dict):
            return {k: nilai(x) for k, x in v.items()}
        return v

    def jalan(o):
        nonlocal n
        if isinstance(o, dict):
            if isinstance(o.get("note"), str):
                b = catatan(o["note"])
                n += b != o["note"]
                o["note"] = b
            kode, par = o.get("code"), o.get("parameters")
            if isinstance(kode, int) and isinstance(par, list):
                lama = json.dumps(par)
                if kode in (355, 655) and par and isinstance(par[0], str):
                    par[0] = _ikut_literal(par[0], peta)
                elif kode == 111 and len(par) > 1 and par[0] == 12 and isinstance(par[1], str):
                    par[1] = _ikut_literal(par[1], peta)
                elif kode == 122 and len(par) > 4 and par[3] == 4 and isinstance(par[4], str):
                    par[4] = _ikut_literal(par[4], peta)
                elif kode in (108, 408) and par:
                    par[0] = catatan(par[0])
                elif kode == 357 and len(par) > 3:
                    par[3] = nilai(par[3])
                elif kode == 356 and par and isinstance(par[0], str):
                    m = re.match(r"\s*\S+\s*", par[0])
                    if m and kuat_teks(par[0][m.end():]) < 2:
                        par[0] = m.group(0) + _ganti_nama(par[0][m.end():], pola)
                n += json.dumps(par) != lama
                return
            for v in o.values():
                jalan(v)
        elif isinstance(o, list):
            for v in o:
                jalan(v)
    jalan(data)
    return n


def _ganti_nama(s, pola):
    """Ganti sekali jalan (hasil gantian tidak diganti lagi)."""
    sisa, out = [(s, True)], []
    for rx, tl in pola:
        baru = []
        for t, boleh in sisa:
            if not boleh:
                baru.append((t, False))
                continue
            pos = 0
            for m in rx.finditer(t):
                baru += [(t[pos:m.start()], True), (tl, False)]
                pos = m.end()
            baru.append((t[pos:], True))
        sisa = baru
    out = "".join(t for t, _ in sisa)
    return out


def peta_ikut(daftar, lap):
    """daftar: [(entri, terjemahan)] yang bertanda "ikut". -> ({nama: terjemahan}, entri yang harus batal)"""
    per, batal = {}, []
    for e, tl in daftar:
        per.setdefault(e["original"].strip(), []).append((e, tl.strip()))
    peta = {}
    for o, isi in per.items():
        beda = {tl for _, tl in isi}
        tl = isi[0][1]
        if len(beda) > 1 or re.search(r"[<>:;,|\n\"\\]", tl) and not re.search(r"[<>:;,|\n\"\\]", o):
            alasan = "nama ini dipakai plugin/skrip dan terjemahannya " + ("tidak seragam" if len(beda) > 1 else "berisi tanda yang dibaca plugin")
            for e, _ in isi:
                lap.lewati(e, alasan + ": nama asli dipakai")
                batal.append(id(e))
        else:
            peta[o] = tl
    return peta, set(batal)
