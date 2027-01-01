# Bagian dari penerjemah.py (kunci_selaras). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# RPG MAKER MV/MZ: teks yang dicocokkan persis oleh plugin atau event
# ==========================================================
# Plugin sering memakai teks sebagai kunci: warna kotak nama per tokoh ("サヤ"), misi menurut judulnya, pilihan yang disembunyikan,
# isi variabel yang diperiksa lagi. Bila satu tempat diterjemahkan dan tempat lain tidak, fiturnya mati tanpa pesan galat.
# Aturannya: (1) literal pembanding di kode tidak pernah diterjemahkan sendiri-sendiri; (2) nama yang tampil dan juga dipakai sebagai
# kunci diganti dengan terjemahan yang SAMA di semua tempatnya (kode, parameter, perintah plugin, note, syarat); (3) nama yang juga
# nama file, nama perintah plugin, atau penanda komentar tidak disentuh; (4) penanda berkurung di awal/akhir teks ditulis kembali.
_JS_CARI = re.compile(r"^(includes|indexOf|lastIndexOf|startsWith|endsWith|match|matchAll|test|exec|search|split|replace|replaceAll|RegExp|has|get|"
                      r"parameters|registerCommand|setHandler|callHandler|isHandled|findSymbol|selectSymbol|find\w*|loadPicture|loadFace|loadBitmap|loadSystem|reserve\w+)$")
_JS_SEBAGIAN = re.compile(r"^(includes|indexOf|startsWith|endsWith|match|search|split|replace|replaceAll|RegExp)$")
_KURUNG_PENANDA = r"[\[【（(＜<〈《]\s*[^\[\]【】（）()＜＞<>〈〉《》\n]{1,30}\s*[\]】）)＞>〉》]"
_RE_KURUNG_AWAL = re.compile(r"^((?:\\\w+(?:\[[^\]\n]*\])?|\s)*)(" + _KURUNG_PENANDA + ")")
_RE_KURUNG_AKHIR = re.compile(r"(" + _KURUNG_PENANDA + r")(\s*)$")
_RE_NAMA_PESAN = re.compile(r"^((?:\\\w+(?:\[[^\]\n]*\])?)*[【\[＜<〈《])([^\[\]【】＜＞<>〈〉《》\n]{1,24})([】\]＞>〉》])")
_RE_GAMBAR_KUNCI = re.compile(r"(?i)image|img|picture|pict|file|face|bitmap|sprite|parallax|battleback|character|background|画像|ファイル|背景|顔|立ち絵|ピクチャ|BGM|BGS|SE$|\bME\b")
_EDITOR = "nama common event/switch/peta"
_RE_KODE_EVENT = re.compile(r'\{\s*"code"\s*:\s*(?:108|408|111|122|355|655|356|357)\b')
_RE_NOTE_JSON = re.compile(r'"note"\s*:\s*("(?:[^"\\]|\\.)+")')
_RE_JP_KENAL = re.compile(r"[\w$]*[\u3040-\u30ff\u3400-\u9fff々ー][\w$\u30fb]*")


_RE_NAMA_PETIK = re.compile(r"^((?:\\\w+(?:\[[^\]\n]*\])?)*)([^\s「『（(\"“\n【】\[\]][^「『（(\"“\n【】\[\]]{0,30}?)([ 　]*\n?[「『（(\"“])")


def nama_pesan(teks):
    """Nama tokoh di awal pesan: "【サヤ】..." atau "サヤ「...」". -> match (kepala, nama, sisa) atau None"""
    return _RE_NAMA_PESAN.match(teks) or _RE_NAMA_PETIK.match(teks)


def js_nilai(raw):
    """Isi literal JS dengan \\uXXXX dan \\xXX ikut dibuka (js_buka sengaja membiarkannya supaya bisa ditulis ulang persis)."""
    if "\\u" in raw or "\\x" in raw:
        raw = re.sub(r"\\u\{([0-9a-fA-F]{1,6})\}|\\u([0-9a-fA-F]{4})|\\x([0-9a-fA-F]{2})",
                     lambda m: chr(min(int(next(x for x in m.groups() if x), 16), 0x10ffff)), raw)
    return js_buka(raw)


def js_pembanding(src, lits=None, tp=None):
    """Nomor literal yang dipakai kode sebagai kunci/pembanding (bukan teks tampil). -> {nomor: "persis" | "sebagian"}"""
    s = js_sumber(src)
    if s is None or lits is not None and lits != s.lits:
        return _js_pembanding(src, js_literals(src) if lits is None else lits, tp)
    if s.banding is None:
        out = _js_pembanding(src, s.lits, s.topeng)
        pohon = set(pakai_inti("js_pembanding_ast", src) or ())     # pohon kode: daftar yang dicari lewat nama variabelnya, dll.
        for k, (a, b, _) in enumerate(s.lits) if pohon else ():
            if (a, b) in pohon and b - a <= 200:
                out.setdefault(k, "persis")
        s.banding = out
    return dict(s.banding)


def _js_pembanding(src, lits, tp=None):
    tp = js_topeng(src, lits) if tp is None else tp
    out, wadah = {}, {}
    for k, (a, b, _) in enumerate(lits):
        if b - a > 200 or b <= a:
            continue
        jenis, nm, arg = js_konteks(tp, a, b)
        if jenis in ("banding", "kunci"):
            out[k] = "persis"
            continue
        if jenis == "panggil" and _JS_CARI.match(nm) and (arg == 0 or nm in ("registerCommand", "parameters")):
            out[k] = "sebagian" if _JS_SEBAGIAN.match(nm) else "persis"
            continue
        i = a - 2                                           # ["左", "右"].indexOf(x): daftar yang langsung dicari
        while i >= 0 and (tp[i] in "\x01\"',\n\r\t " or tp[i] == "\u3000"):
            i -= 1
        if i >= 0 and tp[i] == "[":
            j = b + 1
            while j < len(tp) and (tp[j] in "\x01\"',\n\r\t "):
                j += 1
            if tp[j:j + 1] == "]" and re.match(r"\]\s*\.\s*(indexOf|includes|lastIndexOf)\b", tp[j:j + 40]):
                out[k] = "persis"
                continue
        if jenis == "isi" and re.fullmatch(r"[A-Za-z_$][\w$]*", nm or "") and nm != "name" and jenis_kunci(nm) != "tampil" and \
                (kuat_teks(js_nilai(src[a:b])) < 2 or re.search(r"(?i)tag|mark|key|command|cmd|prefix|suffix|keyword|trigger", nm)):
            if nm not in wadah:                             # const TAG = "..."; lalu x === TAG / x.startsWith(TAG) / TAG.includes(x)
                n = re.escape(nm)
                s = re.search(r"\b(?:startsWith|endsWith|indexOf|includes|split|RegExp|match)\s*\(\s*(?:[\w$]+\s*\.\s*)*" + n + r"\s*[,)+]", tp)
                p = re.search(r"[!=]==?\s*(?:[\w$]+\s*\.\s*)*" + n + r"\b(?!\s*[.(\[])|(?<![\w$])" + n + r"\s*[!=]==?|(?<![\w$])" + n + r"\s*\.\s*(?:includes|indexOf|has)\s*\(", tp)
                wadah[nm] = "sebagian" if s else "persis" if p else ""
            if wadah[nm]:
                out[k] = wadah[nm]
    return out


def kunci_kode_mv(pr):
    """Kunci di kode plugin aktif (dibaca sekali per proses dari salinan asli).
    -> {"file": {rel: {nomor literal: jenis}}, "persis": {teks}, "sebagian": {teks}, "kurung": {penanda berkurung}, "kenal": {nama Jepang tanpa kutip},
        "tutup": teks kode yang tidak bisa diurai, "semua": {semua literal}, "arr": plugins.js, "perintah": {nama perintah/plugin/parameter}}"""
    simpan = pr.__dict__.get("_kunci_kode")
    if simpan is not None:
        return simpan
    out = {"file": {}, "persis": set(), "sebagian": set(), "kurung": set(), "kenal": set(), "tutup": "", "semua": {}, "arr": [], "perintah": set()}
    pr.__dict__["_kunci_kode"] = out
    js = ci(pr.root, "js")
    pj = ci(js, "plugins.js") if js else None
    if not pj:
        return out
    try:
        out["arr"] = plugins_js_baca(pr.cadangkan(pj))[1]
    except Exception:
        return out
    for p in out["arr"]:
        if not isinstance(p, dict) or not p.get("status"):
            continue
        out["perintah"].add(str(p.get("name") or ""))
        out["perintah"].update(map(str, (p.get("parameters") or {})))
        f = _js_berkas_plugin(pr, p.get("name") or "")
        try:
            if not f:
                continue
            src = _baca(pr.cadangkan(f), encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        if not JP.search(src) and not re.search(r"\\u[3-9][0-9a-fA-F]{3}", src):
            continue
        if len(src) > 3 * 1048576:
            out["tutup"] += "\n" + src
            continue
        rx = []
        lits = js_literals(src, rx)
        tp = js_topeng(src, lits)
        banding = js_pembanding(src, lits, tp)
        out["file"][pr.rel(f)] = banding
        for k, (a, b, _) in enumerate(lits):
            if b - a > 200 or b <= a:
                continue
            t = js_nilai(src[a:b])
            if not JP.search(t):
                continue
            out["semua"].setdefault(t, set()).add(pr.rel(f))
            if k in banding:
                out[banding[k]].add(t)
                if banding[k] == "sebagian" and re.fullmatch(_KURUNG_PENANDA, t.strip()):
                    out["kurung"].add(t.strip())
                if re.search(r"registerCommand\s*\([^()]*$", tp[max(0, a - 200):a - 1]):
                    out["perintah"].add(t)
        for a, b in rx:
            r = re.sub(r"\\([\[\]()<>/])", r"\1", src[a:b])
            out["kurung"].update(m for m in re.findall(_KURUNG_PENANDA, r) if JP.search(m) and not re.search(r"[.*+?\\|^$]", m))
        for a, b in js_template(src):
            if JP.search(src[a:b]):
                out["tutup"] += "\n" + src[a:b]
        polos = tp                                          # nama Jepang tanpa kutip: {サヤ: 1}, meta.分類
        for a, b in rx:
            polos = polos[:a] + " " * (b - a) + polos[b:] if len(rx) < 400 else polos
        out["kenal"].update(m for m in _RE_JP_KENAL.findall(polos))
    return out


def _isi_mentah(pr):
    """[(nama, jalur)] file data yang dibaca (peta, event, database, dan daftar nama di editor)."""
    d = ci(pr.root, "data")
    ada = mv_urutan_file(d) if d else []
    low = {x.lower() for x in ada}
    return [(n, os.path.join(d, n)) for n in ada + [x for x in sorted(os.listdir(d) if d else ()) if x.lower() == "mapinfos.json" and x.lower() not in low]]


def _baris_tag(teks):
    """Tag di note/komentar -> ({nama tag}, {isi utuh dan isi per koma})."""
    nama, isi = set(), set()
    for m in re.finditer(r"<\s*/?\s*([^<>:：\n]+?)\s*(?:[:：]\s*([^<>\n]*?)\s*)?>", teks):
        nama.add(m.group(1))
        if m.group(2):
            isi.add(m.group(2))
            isi.update(x.strip() for x in re.split(r"[,、]", m.group(2)))
    for m in re.finditer(r"<([^<>:/\n]+)>\s*\n(.*?)\n\s*</\1>", teks, re.S):
        isi.update(x.strip() for x in m.group(2).split("\n"))
    return nama, isi


def pemakai_mv(pr, calon, skrip=()):
    """Tempat di data game yang memakai nama `calon` sebagai nilai utuh (skrip: skrip event yang ikut diterjemahkan). -> {"nilai": {S}, "token": {S di perintah 356}, "tahan": {S}, "skrip": {S},
    "tag": {semua nama tag}, "banding": {literal yang dibandingkan di skrip event}}"""
    out = {"nilai": set(), "token": set(), "tahan": set(), "skrip": set(), "tag": set(), "banding": set()}
    if not calon and not skrip:
        return out
    kode = kunci_kode_mv(pr)
    luar = kode["persis"] | kode["sebagian"]
    dec = json.JSONDecoder()
    for nama, p in _isi_mentah(pr):
        try:
            with open(pr.cadangkan(p), encoding="utf-8-sig", errors="replace") as f:
                src = f.read()
        except OSError:
            continue
        for m in _RE_NOTE_JSON.finditer(src):
            try:
                nm, isi = _baris_tag(json.loads(m.group(1)))
            except ValueError:
                continue
            out["tag"] |= nm
            out["nilai"] |= isi & calon
        for m in _RE_KODE_EVENT.finditer(src):
            try:
                c = dec.raw_decode(src, m.start())[0]
            except ValueError:
                continue
            k, par = c.get("code"), c.get("parameters") or []
            if not par:
                continue
            if k in (108, 408):
                t = str(par[0])
                if "<" in t:
                    nm, isi = _baris_tag(t)
                    out["tag"] |= nm
                    out["nilai"] |= isi & calon
                tok = [x for x in re.split(r"[\s:：,、]+", t.strip()) if x]
                if tok and tok[0] in luar:                  # komentar yang dibaca plugin sebagai perintah
                    out["tahan"].update(x for x in tok if x in calon)
            elif k in (355, 655) or k == 111 and par[0] == 12 or k == 122 and len(par) > 4 and par[3] == 4:
                s = str(par[0] if k in (355, 655) else par[1] if k == 111 else par[4])
                if not JP.search(s):
                    continue
                lits = js_literals(s)
                isi = [js_nilai(s[a:b]) for a, b, _ in lits]
                out["skrip"].update(x for x in isi if x in calon)
                if any(JP.search(x) for x in isi):
                    out["banding"].update(isi[i] for i in js_pembanding(s, lits))
            elif k == 111 and par[0] == 4 and len(par) > 3 and par[2] == 1 and par[3] in calon:
                out["nilai"].add(par[3])
            elif k == 356:
                tok = str(par[0]).split()
                out["tahan"].update(tok[:1])
                out["token"].update(x for x in tok[1:] if x in calon)
            elif k == 357 and len(par) > 3:
                out["tahan"].update(map(str, par[:2]))
                out["nilai"].update(v for _, _, v in mv_arg_daun(par[3]) if v in calon)
    return out


def _wadah_aset(kunci, isi, aset, orang=()):
    """Semua isi satu parameter adalah nama file gambar/suara game ini (kunci "name" berisi nama tokoh tidak dihitung)."""
    v = [os.path.splitext(str(x).replace("\\", "/").rsplit("/", 1)[-1])[0] for x in isi if str(x).strip()]
    return bool(v) and all(x in aset for x in v) and (bool(_RE_GAMBAR_KUNCI.search(str(kunci))) or not any(x in orang for x in v) and jenis_kunci(kunci) not in ("tampil", "orang"))


def _nama_editor(pr):
    """Nama common event, switch, variabel, dan peta: hanya tampak di editor, dipakai plugin untuk mencari nomornya."""
    simpan = pr.__dict__.get("_nama_editor")
    if simpan is None:
        simpan = set()
        d = ci(pr.root, "data")
        for n in ("CommonEvents.json", "System.json", "MapInfos.json"):
            p = ci(d, n) if d else None
            try:
                o = baca_json(pr.cadangkan(p)) if p else None
            except Exception:
                continue
            if isinstance(o, dict):
                simpan |= {x for k in ("switches", "variables") for x in o.get(k) or () if isinstance(x, str)}
            elif isinstance(o, list):
                simpan |= {x["name"] for x in o if isinstance(x, dict) and isinstance(x.get("name"), str)}
        simpan = {x for x in simpan if x.strip()}
        pr.__dict__["_nama_editor"] = simpan
    return simpan


def _aset_game(pr):
    if "_aset_game" not in pr.__dict__:
        pr.__dict__["_aset_game"] = {x for x in _nama_aset(pr) if JP.search(x)}
    return pr.__dict__["_aset_game"]


def param_kunci_mv(pr, orang=()):
    """Jalur parameter plugin yang isinya nama file, nama di editor, atau nama tag: diterjemahkan = plugin tidak menemukannya. -> {jalur: alasan}"""
    out, aset, editor, tag = {}, _aset_game(pr), _nama_editor(pr), pemakai_mv(pr, {"\0"})
    kode = kunci_kode_mv(pr)
    for (no, plug, dasar), w in mv_param_kumpul(pr, kode["arr"]).items():
        isi = [t.strip() for _, t in w["isi"]]
        alasan = ""
        if not any(JP.search(t) for t in isi):
            continue
        if _wadah_aset(w["kunci"], isi, aset, orang):
            alasan = "nama file gambar/suara"
        elif jenis_kunci(w["kunci"]) not in ("tampil", "orang") and all(t in editor for t in isi):
            alasan = _EDITOR
        for p, t in w["isi"]:
            if alasan or t.strip() in tag["tag"] or t.strip() in tag["tahan"]:
                out[p] = alasan or "nama tag/perintah yang dibaca plugin"
    return out


def arg_kunci_mv(pr, semua, orang=()):
    """{(nama plugin, kunci argumen)} perintah plugin MZ yang isinya nama file."""
    aset, per = _aset_game(pr), {}
    if not aset:
        return set()
    for _n, _p, lst, _j in _mv_semua_daftar(semua):
        for c in lst:
            par = (c.get("parameters") or []) if isinstance(c, dict) and c.get("code") == 357 else []
            if len(par) > 3 and isinstance(par[3], dict):
                for _, k, v in mv_arg_daun(par[3]):
                    if v.strip():
                        per.setdefault((str(par[0]), k), set()).add(v.strip())
    return {k for k, v in per.items() if _wadah_aset(k[1].rsplit("/", 1)[-1], v, aset, orang)}


def arg_kunci_berkas(pr, orang=()):
    """arg_kunci_mv dari file asli (saat Inject). Kosong bila game tidak punya nama file Jepang."""
    if not _aset_game(pr):
        return set()
    per, dec = {}, json.JSONDecoder()
    for _n, p in _isi_mentah(pr):
        with open(pr.cadangkan(p), encoding="utf-8-sig", errors="replace") as f:
            src = f.read()
        for m in re.finditer(r'\{\s*"code"\s*:\s*357\b', src):
            try:
                par = dec.raw_decode(src, m.start())[0].get("parameters") or []
            except ValueError:
                continue
            if len(par) > 3 and isinstance(par[3], dict):
                for _, k, v in mv_arg_daun(par[3]):
                    if v.strip():
                        per.setdefault((str(par[0]), k), set()).add(v.strip())
    return {k for k, v in per.items() if _wadah_aset(k[1].rsplit("/", 1)[-1], v, _aset_game(pr), orang)}


def kunci_saring_mv(pr, entries, tinjau, semua):
    """Saat Ambil teks: literal pembanding, nama file, dan nama tag tidak ditawarkan untuk diterjemahkan. -> entries"""
    kode = kunci_kode_mv(pr)
    orang = {e["original"].strip() for e in entries if e.get("kind") == "nama"}
    par, arg = param_kunci_mv(pr, orang), arg_kunci_mv(pr, semua, orang)

    def buang(e):
        f, p = str(e.get("file") or ""), e.get("path") or ""
        if e.get("dari_aturan"):
            return False                                    # aturan ekstrak yang ditulis pengguna menang
        if f == "js/plugins.js":
            return p in par
        if f in kode["file"] and re.fullmatch(r"S\d+", p):
            return int(p[1:]) in kode["file"][f]
        m = re.search(r"/(\d+)/parameters/3/(.+)$", p) if arg else None
        if m:
            try:
                c = resolve(semua[f], p[:m.end(1)].split("/"))
                for jalur, k, _ in mv_arg_daun(c["parameters"][3]):
                    if jalur == m.group(2):
                        return (str(c["parameters"][0]), k) in arg
            except (KeyError, IndexError, TypeError, ValueError):
                pass
        return False
    n0 = len(entries) + len(tinjau or ())
    entries = [e for e in entries if not buang(e)]
    if tinjau is not None:
        tinjau[:] = [e for e in tinjau if not buang(e)]
    n = n0 - len(entries) - len(tinjau or ())
    if n:
        print(f"  {n} teks yang dicocokkan persis oleh plugin (kunci, nama file, nama tag) dibiarkan asli, tidak perlu diterjemahkan.")
    return entries


# ---------- Inject ----------
def _jenis_nama(e):
    """Urutan percaya untuk satu nama yang diterjemahkan di beberapa tempat. 0 = bukan nama."""
    p, k = e.get("path") or "", e.get("kind")
    o = e.get("original") or ""
    if "\n" in o or not 2 <= len(o.strip()) <= 40 or not JP.search(o) or NOTE_SEP in p or k in ("dialog", "komentar", "script_manual"):
        return 0
    if k == "nama":
        return 5
    if k == "database":
        return 4 if re.search(r"/@?(name|nickname|display_name)$|/@(elements|skill_types|weapon_types|armor_types)/\d+$", p) else 0
    if k in ("sistem", "pilihan"):
        return 3
    return 2 if k in ("plugin", "plugin_param", "script_aman") else 1 if k in ("js", "js_literal") else 0


def skrip_jaga(asli, tl, tahan=()):
    """Skrip event yang diterjemahkan utuh: literal pembanding dan nama di `tahan` dikembalikan ke aslinya. -> teks"""
    a, b = js_literals(asli), js_literals(tl)
    if len(a) != len(b):
        return tl
    banding, out, pos = js_pembanding(asli, a), [], 0
    for k, ((x, y, _), (u, v, q)) in enumerate(zip(a, b)):
        lama = js_nilai(asli[x:y])
        if lama != js_nilai(tl[u:v]) and (k in banding or lama in tahan):
            out += [tl[pos:u], js_tutup(js_buka(asli[x:y]), q)]
            pos = v
    return "".join(out) + tl[pos:]


def penanda_kurung(asli, tl, kurung):
    """Penanda berkurung yang dicari kode plugin di awal/akhir teks ("[回想]", "（不可）") ditulis kembali."""
    m = _RE_KURUNG_AWAL.match(asli)
    if m and m.group(2) in kurung and m.group(2) not in tl:
        t = _RE_KURUNG_AWAL.match(tl)
        tl = t.group(1) + m.group(2) + tl[t.end():] if t else m.group(0) + tl.lstrip()
    m = _RE_KURUNG_AKHIR.search(asli)
    if m and m.group(1) in kurung and m.group(1) not in tl:
        t = _RE_KURUNG_AKHIR.search(tl)
        tl = (tl[:t.start()] if t else tl.rstrip()) + m.group(1) + m.group(2)
    return tl


def selaras_peta(pr, semua, kode, nilai_par, pemakai):
    """Nama yang tampil dan juga dipakai sebagai kunci -> satu terjemahan untuk semua tempatnya.
    semua: [(entri, terjemahan)]; nilai_par(calon) -> {nama: [jalur parameter]}; pemakai(calon) seperti pemakai_mv.
    -> {"peta": {asli: terjemahan}, "batal": {asli: alasan}, "pakai", "par", "orang"}"""
    suara, pesan = {}, {}
    for e, tl in semua:
        w = _jenis_nama(e)
        if w and tl.strip():
            suara.setdefault(e["original"].strip(), Counter())[re.sub(r"\s+", " ", tl.strip())] += 10 ** w
        elif e.get("kind") == "dialog" and not e.get("path", "").endswith("/scroll"):
            m, t = nama_pesan(e["original"]), nama_pesan(tl)     # 【サヤ】 di awal pesan: nama diambil dari pesannya
            if m and t and JP.search(m.group(2)):
                pesan.setdefault(m.group(2).strip(), Counter())[t.group(2).strip()] += 1
    for s, x in pesan.items():
        if s not in suara and len(s) >= 2 and (s in kode["semua"] or sum(x.values()) > 1 or len(s) <= 12):
            suara[s] = x
    calon = {s for s in suara if len(s) >= 2}
    par, pakai = nilai_par(calon), pemakai(pr, calon, {e["original"] for e, _ in semua if e.get("kind") == "script_manual"})
    tahan = pakai["tahan"] | pakai["tag"] | kode["perintah"] | kode["kenal"]
    aset, orang = _aset_game(pr), {e["original"].strip() for e, _ in semua if e.get("kind") == "nama"} | set(pesan)
    peta, batal = {}, {}
    panjang = {e["original"] for e, _ in semua if e.get("kind") in ("pilihan", "nama") or _jenis_nama(e) >= 3} if kode["sebagian"] & calon else ()
    for s in calon:
        di_kode = s in kode["semua"]
        if not (di_kode or s in par or s in pakai["nilai"] or s in pakai["token"] or s in pakai["skrip"]):
            continue
        if s in tahan or di_kode and s in aset and not (s in orang and s in kode["persis"]) or kode["tutup"] and s in kode["tutup"]:
            continue
        if s in kode["sebagian"] and any(s in x and s != x for x in panjang):
            continue                                        # x.includes("鍵") juga cocok dengan "赤い鍵": tidak bisa disamakan
        tl = suara[s].most_common(1)[0][0]
        if s in pakai["token"]:
            tl = tl.replace(" ", "\u00a0")                  # perintah plugin lama dipecah di spasi
        if re.search(r"[<>:;,|\n\"\\]", tl) and not re.search(r"[<>:;,|\n\"\\]", s) and (s in pakai["nilai"] or s in pakai["token"]):
            batal[s] = "nama ini dipakai plugin/skrip sebagai kunci dan terjemahannya berisi tanda yang dibaca plugin: nama asli dipakai"
            continue
        peta[s] = tl
    if peta:
        print(f"  {len(peta)} nama yang juga dipakai plugin/skrip/event sebagai kunci diganti serentak di semua tempatnya ({', '.join(list(peta)[:3])}{' ...' if len(peta) > 3 else ''}).")
    pr.__dict__["_selaras_aset"] = {s for s in peta if s in aset}      # juga nama file: di kode hanya kuncinya yang diganti, bukan nilainya
    return {"peta": peta, "batal": batal, "pakai": pakai, "par": par, "orang": orang}


def selaras_teks(e, tl, h, kode, lap):
    """Terjemahan satu entri setelah nama kunci dan penanda berkurungnya disamakan. None = dibiarkan asli."""
    o, peta = e["original"].strip(), h["peta"]
    if e.get("kind") == "script_manual" and e.get("path", "").endswith("/script"):
        return skrip_jaga(e["original"], tl, kode["persis"] | h["pakai"]["banding"])
    if e.get("kind") == "script_manual":                    # RGSS: satu literal di skrip event
        return peta.get(o, None if e["original"] in kode["persis"] | h["pakai"]["banding"] else tl)
    if _jenis_nama(e):
        if o in h["batal"]:
            lap.lewati(e, h["batal"][o])
            return None
        if o in peta:
            return e["original"].replace(o, peta[o])
    if e.get("kind") == "dialog":
        m, t = nama_pesan(e["original"]), nama_pesan(tl)
        if m and t and m.group(2).strip() in peta:
            tl = t.group(1) + peta[m.group(2).strip()] + t.group(3) + tl[t.end():]
    if kode["kurung"] and e.get("kind") in ("dialog", "pilihan", "nama"):
        tl = penanda_kurung(e["original"], tl, kode["kurung"])
    return tl


def kunci_selaras(pr, per_file, js_daftar, lap):
    """per_file: {file: [(entri, terjemahan)]}. -> (per_file, js_daftar, peta {asli: terjemahan} untuk tempat yang bukan entri)"""
    kode = kunci_kode_mv(pr)

    def nilai_par(calon):
        out = {}
        for w in mv_param_kumpul(pr, kode["arr"]).values():
            for p, t in w["isi"]:
                if t.strip() in calon:
                    out.setdefault(t.strip(), []).append(p)
        return out
    h = selaras_peta(pr, [x for v in per_file.values() for x in v] + js_daftar, kode, nilai_par, pemakai_mv)
    peta, par_kunci = h["peta"], param_kunci_mv(pr, h["orang"])
    ikut_par = {p for s, v in h["par"].items() if s in peta for p in v if par_kunci.get(p, _EDITOR) == _EDITOR}

    def satu(e, tl):
        o, f, p = e["original"].strip(), str(e.get("file") or ""), e.get("path") or ""
        if f == "js/plugins.js" and p in par_kunci and not e.get("dari_aturan") and not (o in peta and p in ikut_par):
            lap.lewati(e, par_kunci[p] + " yang dicari plugin: dibiarkan asli")
            return None
        if f in kode["file"] and re.fullmatch(r"S\d+", p) and int(p[1:]) in kode["file"][f] and o not in peta:
            lap.lewati(e, "pembanding di kode plugin, bukan teks tampil: dibiarkan asli")
            return None
        if f in kode["file"] and e.get("kind") == "js_literal" and o in _aset_game(pr) and re.fullmatch(r"S\d+", p) and int(p[1:]) not in kode["file"][f]:
            lap.lewati(e, "nama file gambar/suara di kode plugin: dibiarkan asli")
            return None
        return selaras_teks(e, tl, h, kode, lap)

    def jalan(lst):
        return [(e, t) for e, t in ((e, satu(e, tl)) for e, tl in lst) if t is not None]
    pr.__dict__["_selaras_par"] = ikut_par
    return {k: jalan(v) for k, v in per_file.items()}, jalan(js_daftar), peta


def _selaras_tag(teks, peta):
    def isi(m):
        v = m.group(2)
        b = peta.get(v.strip())
        if b is None and re.search(r"[,、]", v):
            b = re.sub(r"[^,、]+", lambda x: x.group(0).replace(x.group(0).strip(), peta.get(x.group(0).strip(), x.group(0).strip())) if x.group(0).strip() else x.group(0), v)
            return m.group(1) + b + m.group(3)
        return m.group(1) + (v if b is None else v.replace(v.strip(), b)) + m.group(3)
    if "<" not in teks:
        return teks
    teks = re.sub(r"(<[^<>:：\n]+[:：])([^<>\n]*)(>)", isi, teks)
    return re.sub(r"(<([^<>:/\n]+)>\s*\n)(.*?)(\n\s*</\2>)", lambda m: m.group(1) + "\n".join(peta.get(x.strip(), x) for x in m.group(3).split("\n")) + m.group(4), teks, flags=re.S)


def selaras_data(data, nama, peta, kode):
    """Terapkan peta ke tempat yang bukan entri: note, syarat, skrip, perintah plugin, nama di editor. -> jumlah perubahan"""
    n = 0
    base = nama.lower()

    def tukar(o, k):
        nonlocal n
        v = o[k]
        if isinstance(v, str) and v.strip() in peta:
            o[k] = v.replace(v.strip(), peta[v.strip()])
            n += 1

    def jalan(o):
        nonlocal n
        if isinstance(o, list):
            for x in o:
                jalan(x)
            return
        if not isinstance(o, dict):
            return
        if isinstance(o.get("note"), str) and o["note"]:
            b = _selaras_tag(o["note"], peta)
            n += b != o["note"]
            o["note"] = b
        k, par = o.get("code"), o.get("parameters")
        if not isinstance(k, int) or not isinstance(par, list):
            for x in o.values():
                if isinstance(x, (dict, list)):
                    jalan(x)
            return
        if not par:
            return
        if k in (108, 408):
            b = _selaras_tag(str(par[0]), peta)
            n += b != par[0]
            par[0] = b
        elif k in (355, 655) or k == 111 and par[0] == 12 and len(par) > 1 or k == 122 and len(par) > 4 and par[3] == 4:
            i = 0 if k in (355, 655) else 1 if k == 111 else 4
            b = _ikut_literal(str(par[i]), peta)
            n += b != par[i]
            par[i] = b
        elif k == 111 and par[0] == 4 and len(par) > 3 and par[2] == 1:
            tukar(par, 3)
        elif k in (320, 324) and len(par) > 1:
            tukar(par, 1)
        elif k == 101 and len(par) > 4:
            tukar(par, 4)
        elif k == 102 and isinstance(par[0], list):
            for i in range(len(par[0])):
                tukar(par[0], i)
        elif k == 356:
            b = re.sub(r"(?<=\s)\S+", lambda m: peta.get(m.group(0), m.group(0)), str(par[0]))
            n += b != par[0]
            par[0] = b
        elif k == 357 and len(par) > 3:
            for jalur, kn, v in mv_arg_daun(par[3]):
                if v.strip() in peta and (str(par[0]), kn) not in kode["arg"]:
                    plugins_js_terapkan(par[3], jalur.split("/"), peta[v.strip()])
                    n += 1
    jalan(data)
    if base == "system.json":
        for k in ("switches", "variables", "elements", "skillTypes", "weaponTypes", "armorTypes", "equipTypes"):
            for i in range(len(data.get(k) or ())):
                tukar(data[k], i)
    elif isinstance(data, list):
        for o in data:                                      # nama database, common event, dan peta di editor
            if isinstance(o, dict) and isinstance(o.get("name"), str):
                tukar(o, "name")
    elif isinstance(data, dict):
        if isinstance(data.get("displayName"), str):
            tukar(data, "displayName")
        for o in data.get("events") or ():                  # nama event tidak tampil, tetapi bisa dicari kode plugin
            if isinstance(o, dict) and isinstance(o.get("name"), str) and o["name"].strip() in kode["semua"]:
                tukar(o, "name")
    return n


# ---------- XP / VX / VX Ace ----------
_RB_CARI = re.compile(r"^(include|index|rindex|key|has_key|member|start_with|end_with|match|scan|split|sub!?|gsub!?|delete|count|find\w*|detect|assoc|rassoc|fetch|values_at|call_\w+)$")
_RB_SEBAGIAN = re.compile(r"^(include|index|rindex|start_with|end_with|match|scan|split|sub!?|gsub!?|delete)$")


def rb_pembanding(src, lits=None, tp=None):
    """Seperti js_pembanding, untuk Ruby. -> {nomor literal: "persis" | "sebagian"}"""
    lits = rb_literals(src) if lits is None else lits
    tp = rb_topeng(src, lits) if tp is None else tp
    out = {}
    for k, (a, b, _) in enumerate(lits):
        if b <= a or b - a > 200:
            continue
        jenis, nm, _w = rb_konteks(tp, a, b)
        if jenis in ("banding", "kunci"):
            out[k] = "persis"
        elif jenis == "panggil" and _RB_CARI.match(nm):
            out[k] = "sebagian" if _RB_SEBAGIAN.match(nm) else "persis"
    return out


def rb_daftar_kata(src, tp=None):
    """Daftar %w[...] di kode Ruby. -> [(awal, akhir, [kata])]"""
    tp = rb_topeng(src) if tp is None else tp
    out = []
    for m in re.finditer(r"%[wW]([\[({<|!/])", tp):
        tutup = {"[": "]", "(": ")", "{": "}", "<": ">"}.get(m.group(1), m.group(1))
        j = src.find(tutup, m.end())
        if j > 0 and j - m.end() < 4000:
            out.append((m.end(), j, [x.replace("\\ ", " ") for x in re.findall(r"(?:\\.|\S)+", src[m.end():j])]))
    return out


def rb_ganti_kata(src, peta):
    """Ganti kata di daftar %w[...]; spasi di terjemahan ditulis "\\ " supaya tetap satu kata."""
    for a, b, isi in reversed(rb_daftar_kata(src)):
        if any(x in peta for x in isi):
            src = src[:a] + re.sub(r"(?:\\.|\S)+", lambda m: peta[m.group(0)].replace(" ", "\\ ") if m.group(0) in peta else m.group(0), src[a:b]) + src[b:]
    return src


def kunci_kode_rgss(pr):
    """Kunci di skrip Ruby game; bentuknya sama dengan kunci_kode_mv ("semua": {teks: {nomor skrip}})."""
    simpan = pr.__dict__.get("_kunci_kode")
    if simpan is not None:
        return simpan
    out = {"persis": set(), "sebagian": set(), "kurung": set(), "kenal": set(), "tutup": "", "semua": {}, "perintah": set()}
    pr.__dict__["_kunci_kode"] = out
    f = rgss_file_skrip(pr)
    try:
        sk = rgss_skrip_isi(pr.cadangkan(f))[1] if f else []
    except Exception:
        return out
    for i, _nm, kode in sk:
        if not JP.search(kode):
            continue
        kode = kode.replace("\r\n", "\n")
        rx = []
        lits = rb_literals(kode, rx)
        tp = rb_topeng(kode, lits)
        banding = rb_pembanding(kode, lits, tp)
        for k, (a, b, q) in enumerate(lits):
            t = rb_buka(kode[a:b], q) if b - a <= 200 else None
            if not t or not JP.search(t):
                if t is None and JP.search(kode[a:b]):
                    out["tutup"] += "\n" + kode[a:b]
                continue
            out["semua"].setdefault(t, set()).add(i)
            if k in banding:
                out[banding[k]].add(t)
                if re.fullmatch(_KURUNG_PENANDA, t.strip()):
                    out["kurung"].add(t.strip())
        polos = list(tp)
        for a, b, isi in rb_daftar_kata(kode, tp):          # %w[はい いいえ]
            polos[a:b] = " " * (b - a)
            for t in isi:
                if JP.search(t):
                    out["semua"].setdefault(t, set()).add(i)
                    out["persis"].add(t)
        for a, b in rx:
            r = re.sub(r"\\([\[\]()<>/])", r"\1", kode[a:b])
            out["kurung"].update(m for m in re.findall(_KURUNG_PENANDA, r) if JP.search(m) and not re.search(r"[.*+?\\|^$]", m))
            polos[a:b] = " " * (b - a)
        out["kenal"].update(_RE_JP_KENAL.findall("".join(polos)))       # {サヤ: 1}, :サヤ, %w[...]
    return out


def _rgss_berkas_data(pr):
    """[(nama, jalur)] file data selain Scripts, termasuk MapInfos."""
    d = ci(pr.root, "data")
    return [(n, os.path.join(d, n)) for n in sorted(os.listdir(d) if d else ())
            if re.search(r"\.(rvdata2|rvdata|rxdata)\Z", n, re.I) and not re.match(r"(?i)(scripts|animations|tilesets|areas)\.", n)]


def _rgss_deret(b):
    return set(re.findall(rb"[\x80-\xff]+", b))


def _rgss_mungkin(mentah, nama):
    """File ini mungkin memuat salah satu nama (dicek dari byte mentah supaya file lain tidak perlu dibaca utuh)."""
    ada = _rgss_deret(mentah)
    for s in nama:
        for enc in ("utf-8", "cp932"):
            try:
                if _rgss_deret(s.encode(enc)) <= ada:
                    return True
            except UnicodeEncodeError:
                pass
    return False


def _rgss_objek(obj):
    """Semua RObj di satu file (sekali tiap objek)."""
    seen, tumpuk = set(), [obj]
    while tumpuk:
        o = tumpuk.pop()
        if not isinstance(o, (list, RHash, RObj)) or id(o) in seen:
            continue
        seen.add(id(o))
        if isinstance(o, list):
            tumpuk += o
        elif isinstance(o, RHash):
            tumpuk += list(o.values())
        else:
            yield o
            tumpuk += list(o.ivar.values())


def pemakai_rgss(pr, calon, skrip=()):
    out = {"nilai": set(), "token": set(), "tahan": set(), "skrip": set(), "tag": set(), "banding": set()}
    if not calon and not skrip:
        return out
    kode = kunci_kode_rgss(pr)
    luar = kode["persis"] | kode["sebagian"]
    for _n, p in _rgss_berkas_data(pr):
        try:
            with open(pr.cadangkan(p), "rb") as f:
                if not _rgss_mungkin(f.read(), calon | luar | set(skrip)):
                    continue
            obj = rgss_muat(pr.cadangkan(p))
        except Exception:
            continue
        for o in _rgss_objek(obj):
            nt = o.ivar.get("@note")
            if isinstance(nt, RStr) and b"<" in nt.b:
                nm, isi = _baris_tag(rg_utf8(nt))
                out["tag"] |= nm
                out["nilai"] |= isi & calon
            if not rg_cmd(o):
                continue
            k, par = o.ivar.get("@code"), _rg_par(o)
            if not par:
                continue
            if k in (108, 408) and isinstance(par[0], RStr):
                t = rg_utf8(par[0])
                if "<" in t:
                    nm, isi = _baris_tag(t)
                    out["tag"] |= nm
                    out["nilai"] |= isi & calon
                tok = [x for x in re.split(r"[\s:：,、]+", t.strip()) if x]
                if tok and tok[0] in luar:
                    out["tahan"].update(x for x in tok if x in calon)
            elif k in (355, 655) or k == 111 and par[0] == 12 or k == 122 and len(par) > 4 and par[3] == 4:
                v = par[0] if k in (355, 655) else par[1] if k == 111 else par[4]
                s = rg_utf8(v) if isinstance(v, RStr) else ""
                if JP.search(s):
                    lits = rb_literals(s)
                    isi = [rb_buka(s[a:b], q) for a, b, q in lits]
                    out["skrip"].update(x for x in isi if x in calon)
                    out["banding"].update(isi[i] for i in rb_pembanding(s, lits) if isi[i])
            elif k == 111 and par[0] == 4 and len(par) > 3 and par[2] == 1 and isinstance(par[3], RStr) and rg_utf8(par[3]) in calon:
                out["nilai"].add(rg_utf8(par[3]))
    return out


def kunci_selaras_rgss(pr, daftar, lap):
    """daftar: [(entri, terjemahan)] -> (daftar baru, peta)"""
    kode = kunci_kode_rgss(pr)
    h = selaras_peta(pr, daftar, kode, lambda calon: {}, pemakai_rgss)
    return [(e, t) for e, t in ((e, selaras_teks(e, tl, h, kode, lap)) for e, tl in daftar) if t is not None], h["peta"]


def selaras_data_rgss(obj, peta):
    """Terapkan peta ke note, komentar bertag, skrip event, syarat, pilihan, dan nama di satu file. -> jumlah perubahan"""
    n = 0

    def set_str(wadah, k, baru):
        nonlocal n
        if rg_utf8(wadah[k]) != baru:
            wadah[k] = rg_dari_asli(wadah[k], baru)
            n += 1

    def tukar(wadah, k):
        if isinstance(wadah[k], RStr) and rg_utf8(wadah[k]).strip() in peta:
            v = rg_utf8(wadah[k])
            set_str(wadah, k, v.replace(v.strip(), peta[v.strip()]))

    def lit(s):
        g = {k: (t, peta[t]) for k, (a, b, q) in enumerate(rb_literals(s)) for t in [rb_buka(s[a:b], q)] if t in peta}
        return rb_ganti(s, g)[0] if g else s
    for o in _rgss_objek(obj):
        if rg_cmd(o):
            k, par = o.ivar.get("@code"), _rg_par(o)
            if not par:
                continue
            if k in (108, 408) and isinstance(par[0], RStr):
                set_str(par, 0, _selaras_tag(rg_utf8(par[0]), peta))
            elif k in (355, 655) and isinstance(par[0], RStr):
                set_str(par, 0, lit(rg_utf8(par[0])))
            elif k == 111 and par[0] == 12 and len(par) > 1 and isinstance(par[1], RStr):
                set_str(par, 1, lit(rg_utf8(par[1])))
            elif k == 122 and len(par) > 4 and par[3] == 4 and isinstance(par[4], RStr):
                set_str(par, 4, lit(rg_utf8(par[4])))
            elif k == 111 and par[0] == 4 and len(par) > 3 and par[2] == 1:
                tukar(par, 3)
            elif k in (320, 324) and len(par) > 1:
                tukar(par, 1)
            elif k == 102 and isinstance(par[0], list):
                for i in range(len(par[0])):
                    tukar(par[0], i)
            continue
        for kn in list(o.ivar):
            nm, v = str(kn), o.ivar[kn]
            if nm == "@note" and isinstance(v, RStr) and v.b:
                set_str(o.ivar, kn, _selaras_tag(rg_utf8(v), peta))
            elif nm in ("@name", "@display_name", "@nickname") and not str(o.kelas).startswith(("RPG::BG", "RPG::ME", "RPG::SE", "RPG::Audio")):
                tukar(o.ivar, kn)
            elif nm in ("@elements", "@skill_types", "@weapon_types", "@armor_types", "@switches", "@variables") and isinstance(v, list):
                for i in range(len(v)):
                    tukar(v, i)
    return n


def rgss_selaras_berkas(pr, peta, sudah=()):
    """Sesudah terjemahan dipasang: rujukan nama di semua file data disamakan. sudah: file yang baru ditulis Inject. -> jumlah file"""
    n = 0
    for nama, p in _rgss_berkas_data(pr):
        if file_dilewati(nama):
            continue
        asal = p if p in sudah else pr.cadangkan(p)
        try:
            with open(asal, "rb") as f:
                if not _rgss_mungkin(f.read(), peta):
                    continue
            obj = rgss_muat(asal)
            if selaras_data_rgss(obj, peta):
                rgss_tulis(p, obj)
                n += 1
        except Exception:
            catat_galat_diam()
    return n
