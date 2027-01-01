# Bagian dari penerjemah.py (rgss_isi). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# RPG MAKER XP / VX / VX ACE: teks tampil di skrip Ruby
# ==========================================================
# Scripts.rvdata2/.rvdata/.rxdata (istilah Vocab, menu, buku misi) dan skrip event (355/655). Tiap literal dinilai dari tempat pemakaiannya
# (draw_text, add_command, raise, Cache.picture, pembanding, nama konstanta) seperti plugin MV/MZ di rpgm_isi.py. Saat Inject hanya isi literal
# yang berubah; kerangka kode di luar literal diperiksa tetap sama, dan skrip lain disalin apa adanya.
_RB_WADAH_KODE = re.compile(r"(?i)\b(Cache|RPG|Audio|Sound|File|Dir|IO|Win32API|Font|Graphics|Input|DataManager|FileTest|Regexp|Kernel|Thread|Marshal|JSON|Bitmap|Sprite|"
                            r"Tilemap|Color|Tone|ENV|Process|Net|URI|Zlib|Encoding|Object|Struct|Dl)\b(::\w+)?\s*\.\s*\w+[?!]?\s*$")
_RB_KODE = re.compile(r"(?i)^(raise|puts|p|print|pp|msgbox|msgbox_p|warn|abort|require|require_relative|load|load_data|save_data|eval|instance_eval|class_eval|send|define_method|"
                      r"method|respond_to|const_get|const_defined|instance_variable_get|instance_variable_set|attr_accessor|alias|include|sub!?|gsub!?|scan|match|index|rindex|"
                      r"split|start_with|end_with|delete|tr|unpack|pack|encode|force_encoding|to_sym|play\w*|show_picture|picture|system|battler|character|animation|windowskin|"
                      r"icon|face|open|read|exist|exists|exit|catch|throw|set_graphic|transfer\w*|font|parallax|panorama|tileset|title\d?|title|autotile|fog)$")
_RB_TAMPIL = re.compile(r"(?i)^(draw\w*text\w*|text_size|set_text|add_command|add_text|add_message|add_line|set_help\w*|show_text|draw_\w*(label|title|name|line|string|caption|message|item_name)|"
                        r"push_text|write_text|popup\w*|display_\w+|show_(message|notice|hint)|message|notify|telop|draw_font)$")


def rb_literals(src, regex=None):
    """Isi literal '...' dan "..." di kode Ruby (komentar, =begin/=end, regex, heredoc, dan %w dilewati). -> [(awal, akhir, kutip)]
    Isi regex /.../ dicatat ke daftar `regex` [(awal, akhir)] bila diberikan."""
    out, i, n = [], 0, len(src)
    awal_baris, prev = True, ""
    while i < n:
        c = src[i]
        if awal_baris and src.startswith("=begin", i):
            j = re.compile(r"^=end[^\n]*", re.M).search(src, i)
            i = j.end() if j else n
            continue
        if c == "\n":
            awal_baris, prev = True, "\n"
            i += 1
            continue
        awal_baris = False
        if c == "#":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "?" and prev not in "\"')]" and i + 1 < n and src[i + 1] in "\"'#" and not src[i + 2:i + 3].isalnum() and not (i and (src[i - 1].isalnum() or src[i - 1].isspace() and re.search(r"[\w)\]]\s*$", src[max(0, i - 8):i]))):
            i += 2                                        # ?" = karakter
            continue
        if c == "<" and prev in "=(,\n" or c == "<" and src.startswith("<<", i):
            m = re.compile(r"<<[-~]?([\"'`]?)([A-Z_][A-Z_0-9]*)\1").match(src, i)
            if m:
                j = re.compile(r"^\s*" + m.group(2) + r"\b", re.M).search(src, m.end())
                nl = src.find("\n", m.end())
                if j and nl >= 0:
                    sisa = src[m.end():nl]
                    for a, b, q in rb_literals(sisa) if re.search(r"[\"']", sisa) else ():
                        out.append((a + m.end(), b + m.end(), q))
                    i, prev = j.end(), "x"
                    continue
        if c == "%" and prev in "=(,[\n{|&" and (m := re.compile(r"%[wWiIqQrsx]?([(\[{<|!/])").match(src, i)):
            buka = m.group(1)
            tutup = {"(": ")", "[": "]", "{": "}", "<": ">"}.get(buka, buka)
            d, j = 1, m.end()
            while j < n and d:
                if src[j] == "\\":
                    j += 1
                elif src[j] == tutup:
                    d -= 1
                elif src[j] == buka:
                    d += 1
                j += 1
            i, prev = j, "x"
            continue
        if c in "\"'`":
            j = i + 1
            while j < n and src[j] != c:
                if src[j] == "\\":
                    j += 2
                    continue
                if c == '"' and src.startswith("#{", j):   # isi #{...} boleh berisi kutip
                    d, j = 1, j + 2
                    while j < n and d:
                        if src[j] in "\"'":
                            q, j = src[j], j + 1
                            while j < n and src[j] != q:
                                j += 2 if src[j] == "\\" else 1
                        elif src[j] == "{":
                            d += 1
                        elif src[j] == "}":
                            d -= 1
                        j += 1
                    continue
                j += 1
            if j < n and c != "`":
                out.append((i + 1, j, c))
            i, prev = j + 1, c
            continue
        if c == "/":
            kiri = src[max(0, i - 12):i]
            if prev in "(,=:[!&|?{};+-*%<>~^\n" or re.search(r"\b(return|if|unless|when|and|or|not|while|until|split|gsub|sub|scan|match)\s*$", kiri):
                j, kelas = i + 1, False
                while j < n and src[j] != "\n":
                    if src[j] == "\\":
                        j += 2
                        continue
                    if src[j] == "[":
                        kelas = True
                    elif src[j] == "]":
                        kelas = False
                    elif src[j] == "/" and not kelas:
                        break
                    j += 1
                if j < n and src[j] == "/":
                    if regex is not None:
                        regex.append((i + 1, j))
                    i, prev = j + 1, "x"
                    continue
        if not c.isspace():
            prev = c
        i += 1
    return out


def rb_topeng(src, lits=None):
    """Kode Ruby dengan isi literal dan komentar dikosongkan (panjang tetap)."""
    b = list(src)
    for a, z, _ in lits if lits is not None else rb_literals(src):
        b[a:z] = "\x01" * (z - a)
    s = "".join(b)
    s = re.sub(r"^=begin.*?^=end[^\n]*", lambda m: re.sub(r"[^\n]", " ", m.group(0)), s, flags=re.S | re.M)
    return re.sub(r"(?<![\"'\x01?$])#(?!\{)[^\n]*", lambda m: " " * len(m.group(0)), s)


def rb_buka(raw, kutip):
    """Isi literal -> teks, atau None bila memakai escape yang tidak ditangani (\\x.., \\u.., \\e)."""
    if kutip == "'":
        return re.sub(r"\\([\\'])", r"\1", raw)
    if re.search(r"(?<!\\)(?:\\\\)*\\[xuUeabsvfcCM0-7]", raw):
        return None
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t", "r": "\r"}.get(m.group(1), m.group(1)), raw, flags=re.S)


def rb_tutup(teks, kutip):
    if kutip == "'":
        t = teks.replace("\\", "\\\\").replace("'", "\\'")
        return t.replace("\r", "").replace("\n", " ")
    out = []
    for i, x in enumerate(re.split(r"(#\{[^{}\n]*\})", teks.replace("\r", ""))):
        if i % 2:
            out.append(x)                                 # #{...} tetap kode
        else:
            x = x.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")
            out.append(re.sub(r"#(?=[$@])", r"\\#", x))
    return "".join(out)


_RE_ISIAN_RB = re.compile(r"#\{[^{}\n]*\}")


def rb_konteks(tp, a, b):
    """-> (jenis, nama, wadah): "banding" | "kunci" | "panggil" | "isi" | "balik" | "lain"."""
    kiri, kanan = tp[max(0, a - 2001):a - 1], tp[b + 1:b + 30].lstrip(" \t")
    if re.match(r"[!=]=|=~|=>", kanan) or re.match(r"\]\s*=[^=]", kanan) and re.search(r"[\w)\]]\[\s*$", kiri) is None and False:
        return ("kunci" if kanan.startswith("=>") else "banding"), "", ""
    if re.search(r"([!=]=~?|=~|<=>)\s*$", kiri):
        return "banding", "", ""
    if re.search(r"[\w)\]]\[\s*$", kiri) and kanan.startswith("]"):
        return "kunci", "", ""
    if re.match(r"\.\s*(to_sym|intern|unpack)\b", kanan):
        return "banding", "", ""
    d, i, dalam = 0, len(kiri) - 1, 0
    while i >= 0:
        c = kiri[i]
        if c in ")]}":
            d += 1
        elif c in "([{":
            if d:
                d -= 1
            elif c == "(":
                m = re.search(r"([\w$]+[?!]?)\s*$", kiri[:i])
                return "panggil", (m.group(1).rstrip("?!") if m else ""), kiri[max(0, i - 80):i]
            elif c == "[" and re.search(r"[\w)\]]$", kiri[:i]):
                return "kunci", "", ""
            else:
                dalam += 1
        elif not d:
            if c == ">" and kiri[i - 1:i] == "=" and dalam == 0:
                m = re.search(r":?[\"']?([A-Za-z_]\w*)[\"']?\s*$", kiri[:i - 1].replace("\x01", ""))
                return "isi", m.group(1) if m else "", ""
            if c == ":" and dalam == 0 and (m := re.search(r"([A-Za-z_]\w*)$", kiri[:i])) and kiri[i + 1:i + 2].isspace() and not re.search(r"\?[^?\n]*$", kiri[:i]):
                return "isi", m.group(1), ""
            if c == "=" and kiri[i - 1:i] not in ("=", "!", "<", ">") and kiri[i + 1:i + 2] not in ("=", ">", "~"):
                k2 = re.sub(r"(\|\||&&|[+<])$", "", kiri[:i])
                m = re.search(r"([\w$]+)\s*(\[[^\]\n]*\]\s*)?$", k2)
                return "isi", m.group(1) if m else "", k2[-80:]
            if c == "<" and kiri[i - 1:i] == "<" and re.search(r"(?i)(text|message|msg|line|log)s?\s*$", kiri[:i - 1]):
                return "panggil", "add_text", ""
            if c in "\n;" and not (c == "\n" and re.search(r"[,(\[{|+\\]\s*$", kiri[:i])):
                br = kiri[i + 1:].lstrip()
                m = re.match(r"((?:[\w$@]+(?:::|\.))*)([\w$]+[?!]?)[ \t]+(?![-+*/=<>&|?])", br)
                if m and m.group(2) in ("when",):
                    return "banding", "", ""
                if m and m.group(2) == "return":
                    return "balik", "", ""
                if m and m.group(2) not in ("if", "unless", "elsif", "while", "until", "and", "or", "not", "else", "then", "do", "case"):
                    return "panggil", m.group(2).rstrip("?!"), m.group(1) + m.group(2)
                return "lain", "", ""
        i -= 1
    m = re.match(r"\s*((?:[\w$@]+(?:::|\.))*)([\w$]+)[ \t]+(?![-+*/=<>&|?])", kiri)
    return ("panggil", m.group(2), m.group(1) + m.group(2)) if m and m.group(2) not in ("return", "when", "if", "unless") else ("lain", "", "")


def rb_putus(teks, konteks, vocab=False):
    """Literal Ruby ini tampil ke pemain? True | False | None (ragu)."""
    polos = _RE_ISIAN_RB.sub(" 1 ", teks)
    polos = re.sub(r"%[-+0-9.]*[sdif](?![A-Za-z])", " 1 ", polos)
    k = kuat_teks(polos)
    ada_huruf = bool(re.search(r"[^\W\d_]{2}|[\u3040-\u9fff]", re.sub(r"\\\w+", "", polos)))
    if not ada_huruf or RE_JALUR_FILE.search(teks) or re.match(r"(Audio|Graphics|Data|Fonts|System)/", teks):
        return False
    jenis, nm, wadah = konteks
    if jenis in ("banding", "kunci"):
        return False
    if vocab and jenis in ("isi", "balik"):
        return True
    if jenis == "panggil":
        if _RB_WADAH_KODE.search(wadah or "") or nm.lower() == "new" and re.search(r"(?i)(RPG::|\bFont|\bWin32API|\bBitmap|\bRegexp|\bThread|\bColor)", wadah or ""):
            return False
        if _RB_TAMPIL.match(nm) or nm == "new" and re.search(r"Window_\w*(Command|Choice|Select|Help|Menu)\w*\s*\.\s*new\s*$", wadah or "") or \
                nm in ("add", "push") and re.search(r"(?i)(message|text)\w*\s*\.\s*(add|push)\s*$", wadah or ""):
            return True
        if _RB_KODE.match(nm):
            return False
        return True if k == 2 else None
    if jenis == "isi":
        if re.search(r"(?i)\bfont\s*\.\s*name\s*$", wadah or "") or re.search(r"(?i)\b(windowskin|bitmap|picture|bgm|se|name)\s*$", nm) and k < 2:
            return False if not re.search(r"(?i)name$", nm) else None
        jk = jenis_kunci(nm) or jenis_kunci(re.sub(r"s$", "", nm))
        if jk == "kode":
            return False
        if jk == "tampil":
            return True if k or re.search(r"[A-Za-z]{2}", polos) else None
        return True if k == 2 else None
    return True if k == 2 else None


def rb_tampil(src):
    """Literal kode Ruby yang jelas tampil ke pemain. -> [(nomor, teks)]"""
    lits = rb_literals(src)
    if not lits:
        return []
    tp, out = rb_topeng(src, lits), []
    vocab = []
    for m in re.finditer(r"^module\s+(Vocab|VOCAB|Term|Terms|Words?|\w*Vocab)\b", tp, re.M):
        e = re.compile(r"^end\b", re.M).search(tp, m.end())
        vocab.append((m.end(), e.start() if e else len(tp)))
    nama, tampil_kunci, semua_nama, baris = {}, set(), {}, {}
    for k, (a, b, q) in enumerate(lits):
        t = rb_buka(src[a:b], q)
        if t is None or not t.strip():
            continue
        kt = rb_konteks(tp, a, b)
        ya = rb_putus(t, kt, any(x <= a < y for x, y in vocab))
        x, d = a - 2, 0                                    # kurung siku terdekat yang memuat literal ini
        while x >= 0 and a - x < 1500:
            if tp[x] in ")]}":
                d += 1
            elif tp[x] in "([{":
                if not d:
                    break
                d -= 1
            x -= 1
        if x >= 0 and tp[x] == "[" and kt[0] not in ("banding", "kunci"):
            baris.setdefault(x, []).append((k, t, ya))
        if kt[0] == "isi" and kt[1].lower() in ("name", "title", "nama"):
            semua_nama.setdefault(kt[1].lower(), []).append(t)
        if ya:
            out.append((k, t))
            if kt[0] == "isi":
                tampil_kunci.add(kt[1].lower())
        elif ya is None and kt[0] == "isi" and kt[1].lower() in ("name", "title", "nama"):
            nama.setdefault(kt[1].lower(), []).append((k, t))
    for kn, isi in nama.items():                          # :name => "..." di samping :desc => "...": nama misi/barang di tabel skrip
        if nama_benda(kn, tampil_kunci, semua_nama[kn]):
            out += isi
    # tabel [["Teh hijau", 3, "Kalimat keterangan."], ...]: isi pertama tiap baris adalah namanya
    tabel = [v for v in baris.values() if len(v) > 1 and any(x[2] and kuat_teks(x[1]) == 2 for x in v[1:]) and kuat_teks(v[0][1])]
    if len(tabel) >= 2 and len({v[0][1] for v in tabel}) >= 0.7 * len(tabel):
        out += [v[0][:2] for v in tabel if not v[0][2]]
    return sorted(set(out))


def rb_ganti(src, daftar):
    """daftar: {nomor: (asli, terjemahan)} -> (kode baru, nomor yang berhasil). Kerangka kode harus tetap sama."""
    out, pos, ok = [], 0, set()
    for k, (a, b, q) in enumerate(rb_literals(src)):
        if k in daftar and rb_buka(src[a:b], q) == daftar[k][0]:
            asli, tl = daftar[k]
            isian = lambda t: sorted(_RE_ISIAN_RB.findall(t)) + sorted(re.findall(r"%[-+0-9.]*[sdif]", t))
            if isian(asli) != isian(tl):
                continue
            out += [src[pos:a], rb_tutup(tl, q)]
            pos = b
            ok.add(k)
    baru = "".join(out) + src[pos:]
    if ok:
        def kerangka(s):
            p, ks = 0, []
            for a, b, _ in rb_literals(s):
                ks.append(s[p:a])
                p = b
            return ks + [s[p:]]
        if kerangka(baru) != kerangka(src):
            return src, set()
    return baru, ok


# ---------- Scripts.rvdata2 / .rvdata / .rxdata ----------
def rgss_file_skrip(pr):
    d = ci(pr.root, "data")
    for n in sorted(os.listdir(d)) if d else ():
        if n.lower() in ("scripts.rvdata2", "scripts.rvdata", "scripts.rxdata"):
            return os.path.join(d, n)
    return None


def rgss_skrip_isi(path):
    """-> (objek Marshal, [(nomor, nama, kode)])"""
    obj, out = rgss_muat(path), []
    for i, s in enumerate(obj if isinstance(obj, list) else ()):
        if isinstance(s, list) and len(s) > 2 and isinstance(s[2], RStr) and s[2].b:
            try:
                out.append((i, rg_utf8(s[1]) if isinstance(s[1], RStr) else "", zlib.decompress(s[2].b).decode("utf-8")))
            except (zlib.error, UnicodeDecodeError):
                continue
    return obj, out


def rgss_skrip_ekstrak(pr):
    f = rgss_file_skrip(pr)
    if not f or file_dilewati(os.path.basename(f)):
        return []
    try:
        _, sk = rgss_skrip_isi(pr.cadangkan(f))
    except Exception as ex:
        mv_catat_gagal(pr, f, os.path.basename(f), ex)
        return []
    out = []
    for i, nm, kode in sk:
        if max(map(len, kode.split("\n")), default=0) > 20000:
            continue
        for k, t in rb_tampil(kode.replace("\r\n", "\n")):
            out.append(dict(entri(os.path.basename(f), f"skrip/{i}/S{k}", t, "sistem"), grup=f"Skrip '{nm.strip('▼■ ') or i}'", lokal=1))
    return out


def rgss_skrip_inject(pr, daftar, lap, ikut=None):
    f = rgss_file_skrip(pr)
    if not f or not daftar and not ikut:
        return 0
    per = {}
    for x in (kunci_kode_rgss(pr)["semua"].get(s, ()) for s in ikut or ()):     # nama yang dicocokkan di kode ikut terjemahannya
        for i in x:
            per.setdefault(i, {})
    for e, tl in daftar:
        _, i, k = e["path"].split("/")
        per.setdefault(int(i), {})[int(k[1:])] = (e, tl)
    obj, sk = rgss_skrip_isi(pr.cadangkan(f))
    n = 0
    for i, _, kode in sk:
        if i not in per:
            continue
        crlf = "\r\n" in kode
        kode = kode.replace("\r\n", "\n")
        ganti = {k: (e["original"], tl) for k, (e, tl) in per[i].items()}
        lits = rb_literals(kode) if ikut else ()
        aset = pr.__dict__.get("_selaras_aset") or ()
        kunci = rb_pembanding(kode, lits) if aset and ikut else {}
        for k, (a, b, q) in enumerate(lits):
            t = rb_buka(kode[a:b], q)
            if t in ikut and k not in ganti and (t not in aset or k in kunci):
                ganti[k] = (t, ikut[t])
        baru, ok = rb_ganti(kode, ganti)
        n += any(k not in per[i] for k in ok)
        kata = rb_ganti_kata(baru, ikut) if ikut else baru
        if kata != baru:
            baru, n, ok = kata, n + 1, ok or {-1}
        for k, (e, _) in per[i].items():
            if k in ok:
                n += 1
            else:
                lap.lewati(e, "isian %s/#{...} berbeda dari asli atau skripnya berubah: teks asli dipakai")
        if ok:
            obj[i][2] = RStr(zlib.compress((baru.replace("\n", "\r\n") if crlf else baru).encode("utf-8")), obj[i][2].ivar)
    if n:
        rgss_tulis(f, obj)
        lap.dipakai += n
    return n


# ---------- skrip event, komentar bertag, dan rujukan nama di file data ----------
def rgss_daftar_event(obj):
    """Semua daftar perintah event di satu file data, dengan jalur yang sama seperti RgPekerja. -> [(jalur, daftar, judul)]"""
    out, seen = [], set()

    def jalan(o, path, label):
        if not isinstance(o, (list, RHash, RObj)) or id(o) in seen:
            return
        seen.add(id(o))
        if isinstance(o, list):
            if rg_cmd(next((x for x in o if x is not None), None)):
                out.append((path, o, label))
                return
            for i, x in enumerate(o):
                jalan(x, f"{path}/{i}", label)
        elif isinstance(o, RHash):
            for k in list(o.keys()):
                jalan(o[k], f"{path}/{_rg_ke_teks(k.v)}", label)
        else:
            jenis = {"RPG::Event": "Event ", "RPG::CommonEvent": "Event umum #", "RPG::Troop": "Troop #"}.get(str(o.kelas))
            if jenis:
                label = f"{jenis}{_rg_ke_teks(o.ivar.get('@id'))} '{_rg_ke_teks(o.ivar.get('@name'))}'"
            for iv in _rg_iv(o):
                jalan(o.ivar[iv], f"{path}/{iv}", label)
    jalan(obj, "", None)
    return out


def _rg_par(c):
    p = c.ivar.get("@parameters") if rg_cmd(c) else None
    return p if isinstance(p, list) else []


def _rg_blok(lst, i, kode_isi):
    j = i + 1
    while j < len(lst) and rg_cmd(lst[j]) and lst[j].ivar.get("@code") == kode_isi:
        j += 1
    return j, [rg_utf8(_rg_par(c)[0]) if _rg_par(c) and isinstance(_rg_par(c)[0], RStr) else "" for c in lst[i:j]]


def rgss_isi_event(pr, nama_file):
    """Literal tampil di skrip event dan variabel teks. -> entri"""
    data_dir, out, semua = ci(pr.root, "data"), [], {}
    for n in nama_file:
        try:
            semua[n] = rgss_daftar_event(rgss_muat(pr.cadangkan(os.path.join(data_dir, n))))
        except Exception:
            continue
    var, banding = set(), set()
    for dft in semua.values():
        for _, lst, _ in dft:
            for c in lst:
                p = _rg_par(c)
                for x in p:
                    if isinstance(x, RStr) and b"[" in x.b:
                        var |= {int(m) for m in re.findall(r"\\[vV]\[(\d+)\]", rg_utf8(x))}
                if rg_cmd(c) and c.ivar.get("@code") == 111 and len(p) > 1 and p[0] == 12 and isinstance(p[1], RStr):
                    s = rg_utf8(p[1])
                    banding |= {rb_buka(s[a:b], q) for a, b, q in rb_literals(s)}
    for n, dft in semua.items():
        for path, lst, label in dft:
            i = 0
            while i < len(lst):
                c = lst[i]
                if rg_cmd(c) and c.ivar.get("@code") == 355:
                    j, br = _rg_blok(lst, i, 655)
                    kode = "\n".join(br)
                    lits = rb_literals(kode)
                    tp = rb_topeng(kode, lits) if lits else ""
                    for k, (a, b, q) in enumerate(lits):
                        t = rb_buka(kode[a:b], q)
                        if t is None:
                            continue
                        m = re.search(r"\$game_variables\[(\d+)\]\s*=\s*$", tp[:a - 1])
                        kt = kuat_teks(t)
                        ya = kt and t not in banding and (int(m.group(1)) in var or kt == 2) if m else rb_putus(t, rb_konteks(tp, a, b))
                        if ya:
                            e = dict(entri(n, f"{path}/{i}/script_lit/{k}", t, "script_aman"), lokal=1)
                            if label:
                                e["grup"] = label
                            out.append(e)
                    i = j
                    continue
                i += 1
    return out


def rgss_terapkan_isi(obj, daftar, lap, ikut=None):
    """Inject literal skrip event dan rujukan nama. Jumlah perintah tidak berubah. -> jumlah perubahan"""
    n, per = 0, {}
    for e, tl in daftar:
        p, k = e["path"].rsplit("/script_lit/", 1)
        path, i = p.rsplit("/", 1)
        per.setdefault((path, int(i)), {})[int(k)] = (e, tl)
    pola = [(_re_utuh(o), tl) for o, tl in sorted((ikut or {}).items(), key=lambda x: -len(x[0]))]

    def set_str(c, no, baru):
        p = _rg_par(c)
        if rg_utf8(p[no]) != baru:
            p[no] = rg_dari_asli(p[no], baru)
            return 1
        return 0

    def ikut_lit(s):
        g = {k: (t, ikut[t]) for k, (a, b, q) in enumerate(rb_literals(s)) for t in [rb_buka(s[a:b], q)] if t in ikut}
        return rb_ganti(s, g)[0] if g else s
    for path, lst, _ in rgss_daftar_event(obj):
        i = 0
        while i < len(lst):
            c = lst[i]
            kd, p = (c.ivar.get("@code"), _rg_par(c)) if rg_cmd(c) else (None, [])
            if kd in (355, 108) and p and isinstance(p[0], RStr):
                j, br = _rg_blok(lst, i, 655 if kd == 355 else 408)
                kode = baru = "\n".join(br)
                isi = per.get((path, i)) if kd == 355 else None
                if isi:
                    baru, ok = rb_ganti(kode, {k: (e["original"], tl) for k, (e, tl) in isi.items()})
                    for k, (e, _) in isi.items():
                        if k in ok:
                            lap.dipakai += 1
                        else:
                            lap.lewati(e, "literal skrip tidak ditemukan lagi (game berubah?)")
                if ikut:
                    baru = ikut_lit(baru) if kd == 355 else _note_ikut(baru, ikut, pola, ikut_lit)
                if baru != kode and baru.count("\n") == kode.count("\n"):
                    for x, y in zip(lst[i:j], baru.split("\n")):
                        if _rg_par(x) and isinstance(_rg_par(x)[0], RStr):
                            n += set_str(x, 0, y)
                i = j
                continue
            if ikut and kd == 111 and len(p) > 1 and p[0] == 12 and isinstance(p[1], RStr):
                n += set_str(c, 1, ikut_lit(rg_utf8(p[1])))
            if ikut and kd == 122 and len(p) > 4 and p[3] == 4 and isinstance(p[4], RStr):
                n += set_str(c, 4, ikut_lit(rg_utf8(p[4])))
            i += 1
    if ikut:
        seen = set()

        def catatan(o):
            nonlocal n
            if not isinstance(o, (list, RHash, RObj)) or id(o) in seen:
                return
            seen.add(id(o))
            if isinstance(o, RObj):
                v = o.ivar.get("@note")
                if isinstance(v, RStr) and v.b:
                    s = rg_utf8(v)
                    b = _note_ikut(s, ikut, pola, ikut_lit)
                    if b != s:
                        k = next(x for x in o.ivar if str(x) == "@note")
                        o.ivar[k] = rg_dari_asli(v, b)
                        n += 1
                for k in _rg_iv(o):
                    catatan(o.ivar[k])
            else:
                for x in (o if isinstance(o, list) else [o[k] for k in o.keys()]):
                    catatan(x)
        catatan(obj)
    return n


def rgss_rujukan_ikut(pr, calon):
    """Seperti mv_rujukan_ikut: {nama: None (rujukannya bisa ikut berubah) | alasan ditahan}; nama yang tidak dirujuk tidak dimuat."""
    aset, lit = _nama_aset(pr), {}
    f = rgss_file_skrip(pr)
    for i, nm, kode in rgss_skrip_isi(pr.cadangkan(f))[1] if f else ():
        kode = kode.replace("\r\n", "\n")
        tampil = {k for k, _ in rb_tampil(kode)}
        for k, (a, b, q) in enumerate(rb_literals(kode)):
            if k not in tampil:
                lit.setdefault(rb_buka(kode[a:b], q), f"Scripts/{nm}")
    gabung = "\x00".join(t for lb, t in korpus_rujukan(pr) if not str(lb).startswith("Scripts/"))
    out = {}
    for o in calon:
        if o in lit:
            out[o] = lit[o] + " (dipakai di kode skrip)"
        elif o not in gabung:
            continue
        elif o in aset:
            out[o] = "sama dengan nama file gambar/suara"
        else:
            out[o] = None
    return out
