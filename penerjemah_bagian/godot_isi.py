# Bagian dari penerjemah.py (godot_isi). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace.
# ==========================================================
# ISI SCENE DAN RESOURCE GODOT: bentuk biner (.scn/.res) dan teks (.tscn/.tres) dibaca jadi daftar pemilik (node atau resource)
# dengan properti yang sama susunannya, lalu string di properti buatan game dinilai per kelompok (skrip pemilik + jalur properti).
# Nilai: ("s", teks, awal, akhir, awal string) | ("sn", ...) | ("arr", [...]) | ("sarr", [...]) | ("dict", [(k, v)]) | ("np", jalur) | ("obj", rujukan) | ("x", ...)
# ==========================================================
_RE_GDV = re.compile(r"[ \t\r\n]+|;[^\n]*|(?P<s>[&^]?\"(?:[^\"\\]|\\.)*\")|(?P<id>[A-Za-z_]\w*)|(?P<n>[-+]?[\d.][\w.+-]*)|(?P<p>.)", re.S)
_RE_GD_BAGIAN = re.compile(r"^\[(\w+)([^\n]*)\]\s*$", re.M)
_RE_GD_ATR = re.compile(r'(\w+)\s*=\s*(?:"((?:[^"\\]|\\.)*)"|([\w.]+)|ExtResource\(\s*"?([^")\s]+)"?\s*\))')
_RE_GD_PROP = re.compile(r'[ \t]*(?:"((?:[^"\\]|\\.)+)"|([A-Za-z_][\w/:.\-]*))[ \t]*=[ \t]*')


def _gdv_baca(teks, p, luar, sub):
    """Satu nilai Variant dalam bentuk teks mulai p -> (nilai, posisi sesudahnya)"""
    def tk(p):
        while True:
            m = _RE_GDV.match(teks, p)
            if not m:
                raise ValueError("nilai resource teks terpotong")
            if m.lastgroup:
                return m, m.end()
            p = m.end()
    m, q = tk(p)
    a = m.start()
    if m.lastgroup == "s":
        t = m.group(0)
        if t[0] == '"':
            return ("s", gd_teks_buka(t[1:-1]), a, q, a), q
        return (("sn" if t[0] == "&" else "np"), gd_teks_buka(t[2:-1]), a, q, a), q
    if m.lastgroup == "n":
        return ("x", None, a, q), q
    if m.lastgroup == "id":
        nama = m.group(0)
        if nama in ("true", "false", "null", "nil", "inf", "nan", "inf_neg"):
            return ("x", None, a, q), q
        n, r = tk(q)
        if n.group(0) == "[":                               # Array[String]([...]), Dictionary[String, String]({...})
            dalam = 1
            while dalam:
                n, r = tk(r)
                dalam += {"[": 1, "]": -1}.get(n.group(0), 0)
            n, r = tk(r)
        if n.group(0) != "(":
            return ("x", None, a, q), q
        if nama == "Object":                                # Object(InputEventKey, "resource_local_to_scene": false, ...)
            dalam = 1
            while dalam:
                n, r = tk(r)
                dalam += {"(": 1, ")": -1}.get(n.group(0), 0)
            return ("x", None, a, r), r
        isi = []
        while True:
            n, r2 = tk(r)
            if n.group(0) == ")":
                r = r2
                break
            if n.group(0) == ",":
                r = r2
                continue
            v, r = _gdv_baca(teks, r, luar, sub)
            isi.append(v)
        if nama in ("PackedStringArray", "PoolStringArray", "StringArray"):
            return ("sarr", isi, a, r), r
        if nama in ("Array", "Dictionary") and len(isi) == 1:
            return isi[0], r
        if nama == "NodePath":
            return ("np", isi[0][1] if isi and isi[0][0] == "s" else "", a, r), r
        if nama == "StringName":
            return ("sn", isi[0][1] if isi else "", a, r, a), r
        if nama in ("ExtResource", "SubResource"):
            kid = isi[0][1] if isi and isi[0][0] == "s" else re.sub(r"\D", "", teks[a:r])
            return ("obj", luar.get(kid) if nama[0] == "E" else None, a, r), r
        return ("x", None, a, r), r
    c = m.group(0)
    if c == "[":
        isi = []
        while True:
            n, r = tk(q)
            if n.group(0) == "]":
                return ("arr", isi, a, r), r
            if n.group(0) == ",":
                q = r
                continue
            v, q = _gdv_baca(teks, q, luar, sub)
            isi.append(v)
    if c == "{":
        isi = []
        while True:
            n, r = tk(q)
            if n.group(0) == "}":
                return ("dict", isi, a, r), r
            if n.group(0) == ",":
                q = r
                continue
            k, q = _gdv_baca(teks, q, luar, sub)
            n, q = tk(q)
            if n.group(0) != ":":
                raise ValueError("kamus resource teks rusak")
            v, q = _gdv_baca(teks, q, luar, sub)
            isi.append((k, v))
    raise ValueError(f"nilai resource teks tidak dikenal: {c}")


def gd_pemilik_teks(teks):
    """.tscn/.tres -> [(tipe, nama, jalur skrip, [(properti, nilai)])]"""
    luar, out, utama, p = {}, [], "Resource", 0
    n = len(teks)
    while p < n:
        m = _RE_GD_BAGIAN.match(teks, p)
        if not m:
            q = teks.find("\n", p)
            p = n if q < 0 else q + 1
            continue
        atr = {x.group(1): x.group(2) if x.group(2) is not None else x.group(3) or x.group(4) for x in _RE_GD_ATR.finditer(m.group(2))}
        jenis, p = m.group(1), m.end()
        if jenis == "ext_resource":
            luar[str(atr.get("id"))] = atr.get("path") or ""
        elif jenis == "gd_resource":
            utama = atr.get("script_class") or atr.get("type") or "Resource"
        props = []
        while p < n:
            while p < n and teks[p] in " \t\r\n":
                p += 1
            if p >= n or teks[p] == "[" and _RE_GD_BAGIAN.match(teks, p):
                break
            if teks[p] == ";":
                q = teks.find("\n", p)
                p = n if q < 0 else q + 1
                continue
            m = _RE_GD_PROP.match(teks, p)
            if not m:
                q = teks.find("\n", p)
                p = n if q < 0 else q + 1
                continue
            try:
                v, p = _gdv_baca(teks, m.end(), luar, None)
                props.append((m.group(1) or m.group(2), v))
            except (ValueError, RecursionError):
                q = teks.find("\n", p)
                p = n if q < 0 else q + 1
        if jenis in ("node", "sub_resource", "resource"):
            skrip = next((v[1] for k, v in props if k == "script" and v[0] == "obj"), None) or ""
            tipe = utama if jenis == "resource" else atr.get("type") or "?"
            out.append((tipe, atr.get("name") or "", skrip, props))
    return out


def gd_pemilik_biner(rs):
    """GdRes -> [(tipe, nama, jalur skrip, [(properti, nilai)])]; node scene dan resource disamakan bentuknya."""
    out = []
    for tipe, props, _ in rs.res:
        if tipe in ("Translation", "OptimizedTranslation", "PHashTranslation"):
            continue
        if tipe != "PackedScene":
            out.append((tipe, "", next((v[1] for k, v in props if k == "script" and v[0] == "obj"), None) or "", props))
            continue
        b = _gd_props((tipe, props)).get("_bundled")
        if not b or b[0] != "dict":
            continue
        d = {k[1]: v for k, v in b[1] if k[0] in ("s", "sn")}
        names = [x[1] for x in d["names"][1]] if d.get("names", ("",))[0] == "sarr" else []
        varian = d.get("variants", ("arr", []))[1]
        nodes = d.get("nodes", ("ints", []))[1]
        idx, sudah = 0, set()
        try:
            for _ in range(d.get("node_count", ("int", 0))[1]):
                _, _, tp, nm, _ = nodes[idx:idx + 5]
                n_prop = nodes[idx + 5]
                idx += 6
                pr_n = []
                for _ in range(n_prop):
                    pn, pv = nodes[idx] & 0x3FFFFFFF, nodes[idx + 1]
                    idx += 2
                    if pn < len(names) and pv < len(varian):
                        pr_n.append((names[pn], varian[pv], pv))
                idx += 1 + nodes[idx]
                skrip = next((v[1] for k, v, _ in pr_n if k == "script" and v[0] == "obj"), None) or ""
                out.append((names[tp] if 0 <= tp < len(names) else "?", names[nm & 0x3FFFF] if (nm & 0x3FFFF) < len(names) else "", skrip,
                            [(k, v) for k, v, pv in pr_n if pv not in sudah or k == "script"]))
                sudah |= {pv for *_, pv in pr_n}
        except (IndexError, ValueError, TypeError):
            pass
    return out


GD_PROP_TEKNIS = re.compile(r"(?:.*/)?(?:script|resource_\w+|metadata/_.*|bus|autoplay|animation|current_animation|assigned_animation|theme_type_variation|editor_description|language|"
                            r"structured_text_\w+|custom_effects|shortcut\w*|code|source_code|uniform_name|parameter_name|node_path|root_node|next/\w+|blend_times|anim_player|"
                            r"_custom_type_script|groups|unique_name_in_owner|title_alignment|font_data|library|libraries|method|signal|input_name|action)$")
GD_TIPE_TEKNIS = re.compile(r"(?:Shader|VisualShader\w*|\w*Font\w*|FontFile|\w*Texture\w*|StyleBox\w*|Theme|TileSet|\w*Mesh\w*|\w*Material\w*|Environment|AudioStream\w*|AnimationNode\w*|Input\w*|GDScript|"
                            r"SpriteFrames|Curve\w*|Gradient\w*|Image\w*|\w*Shape\w*|CryptoKey|X509Certificate|AnimationLibrary|SyntaxHighlighter|CodeHighlighter)$")


def _gd_bintang(isi):
    """Kamus yang kuncinya bebas (id baris, nama entri): semua nilainya kamus/larik, atau nilainya kebanyakan teks tampil."""
    if len(isi) < 2:
        return False
    if all(v[0] in ("dict", "arr", "sarr") for _, v in isi):
        return sum(1 for k, _ in isi if k[0] in ("s", "sn") and jenis_kunci(k[1])) <= 0.3 * len(isi)
    s = [(k, v) for k, v in isi if v[0] == "s" and v[1].strip()]
    if len(isi) < 3 or len(s) < 0.8 * len(isi):
        return False
    k = [str(k[1]) for k, _ in s]
    return sum(1 for x in k if jenis_kunci(x)) <= 0.4 * len(k) and sum(1 for _, v in s if kuat_teks(v[1])) >= 0.7 * len(s) and \
        any(kuat_teks(v[1]) == 2 for _, v in s)


def gd_kumpul_letak(pemilik):
    """-> [(awal, akhir, teks, kunci_ai, kelompok, pasti)] semua string di properti (tanpa properti teknis bawaan engine).
    kelompok = (skrip atau tipe pemilik, jalur properti); pasti = teks tampil menurut engine (properti teks, trek animasi Label:text)."""
    out = []

    def jelajah(v, jalur, kunci, tipe, sk, pasti):
        if v[0] == "s":
            out.append((v[4], v[3], v[1], f"Godot:{tipe}:{kunci}", (sk or tipe, jalur), pasti))
        elif v[0] == "sarr":
            for x in v[1]:
                if x[0] == "s":
                    out.append((x[4], x[3], x[1], f"Godot:{tipe}:{kunci}[]", (sk or tipe, jalur + "[]"), pasti))
        elif v[0] == "arr":
            for x in v[1]:
                jelajah(x, jalur + "[]", kunci + "[]", tipe, sk, pasti)
        elif v[0] == "dict":
            bebas = _gd_bintang(v[1])
            for k, x in v[1]:
                nm = str(k[1]) if k[0] in ("s", "sn") else "?"
                jelajah(x, jalur + "." + ("*" if bebas else nm), kunci + "." + nm, tipe, sk, pasti)
    for tipe, nama, sk, props in pemilik:
        if GD_TIPE_TEKNIS.match(tipe) and not sk:
            continue
        trek, metode = {}, set()
        if tipe == "Animation":
            metode = {k.rsplit("/", 1)[0] for k, v in props if k.endswith("/type") and v[0] in ("s", "sn") and v[1] == "method"}
            trek = {k.rsplit("/", 1)[0]: v[1] for k, v in props if k.endswith("/path") and v[0] in ("np", "s")}
        for k, v in props:
            if k in GD_PROP_LEWATI_AI or GD_PROP_TEKNIS.match(k):
                continue
            pasti = False
            if trek:
                p = trek.get(k.rsplit("/", 1)[0])
                pasti = bool(p and k.endswith("/keys") and gd_prop_ui(p.rsplit(":", 1)[-1]) and ":" in p)
                if not pasti and k.startswith("tracks/"):
                    if k.rsplit("/", 1)[0] not in metode:
                        continue                            # trek nilai selain teks: warna, posisi, nama pose
                    k = "tracks/" + k.rsplit("/", 1)[-1]
            elif not sk and gd_prop_ui(k):
                pasti = v[0] == "s"
            jelajah(v, re.sub(r"\d+", "#", k), k, tipe, sk, pasti)
    return out


def gd_putuskan_letak(letak):
    """letak: [(.., teks di [4], kunci di [5], kelompok di [6], sudah di [7])] seluruh game -> set indeks yang diambil."""
    if not SET.get("unity_pilah_lokal", True):              # sakelar yang sama dengan Unity: hanya aturan nama + AI
        return set()
    kel, punya = {}, set()
    for i, x in enumerate(letak):
        if x[4].strip():
            kel.setdefault(x[6], []).append(i)
    for k, ix in kel.items():
        if wadah_tampil("", [letak[i][4] for i in ix[:400]]) or any(letak[i][7] and kuat_teks(letak[i][4]) == 2 for i in ix[:400]):
            punya.add(k[0])
    ambil, saudara = set(), {}
    for sk, jalur in kel:
        i, _, d = jalur.rpartition(".")
        saudara.setdefault((sk, i), set()).add(d)
    for (sk, jalur), ix in kel.items():
        ulang = Counter(letak[i][4] for i in ix)
        ix = [i for i in ix if not letak[i][7] and (ulang[letak[i][4]] < 4 or len(_RE_KATA_AS.findall(letak[i][4])) < 3 or kuat_teks(letak[i][4]) == 2 or _RE_CJK_AS.search(letak[i][4]))]
        if not ix:
            continue
        nama = re.sub(r"(?:\[\]|\.\*|\.\?)+$", "", jalur)
        nama = re.split(r"[./]", nama)[-1]
        nilai = [letak[i][4] for i in ix]
        induk, _, daun = jalur.rpartition(".")
        if wadah_tampil(nama, nilai) or label_beragam(nama, nilai, sk in punya) or nama_benda(daun, saudara[sk, induk], nilai):
            ambil.update(i for i in ix if kuat_teks(letak[i][4]) or layak_teks_umum(letak[i][4], True))
    return ambil


GD_ADDON = re.compile(r"(?i)^addons/|^ngerti_pad\.gd$")          # tombol layar buatan NgertiGame sendiri juga dilewati
_RE_GD_LEWATI_FILE = re.compile(r"(?i)^(?:\.godot|\.import|addons|\.mono)/|\.import$|\.remap$|(?:^|/)(?:project\.|export_|default_bus|override\.)")


def gd_file_teks(rel):
    """File teks buatan game di paket Godot yang boleh dibaca pembaca umum (csv, txt, xml, dlg, po, ...)."""
    return rel.lower().endswith(EKS_LEPAS) and not _RE_GD_LEWATI_FILE.search(rel) and not _RE_LEPAS_LEWATI.search(rel)
