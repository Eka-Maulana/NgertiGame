# Bagian dari penerjemah.py (godot_skrip). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace.
# ==========================================================
# SKRIP GODOT: .gd (teks) dan .gdc (token biner, tidak terenkripsi) dibaca jadi deretan token yang sama, lalu tiap string dilihat
# pemakaiannya (properti, argumen fungsi, isi kamus/larik, perbandingan). .gdc versi 12-13 = Godot 3, 100-101 = Godot 4.3 ke atas.
# Skrip terenkripsi (.gde, atau .gdc di PCK terenkripsi) tidak dibuka.
# ==========================================================
_GDC4 = ("Empty Annotation Identifier Literal < <= > >= == != and or not && || ! & | ~ ^ << >> + - * ** / % = += -= *= **= /= %= <<= >>= &= |= "
         "^= if elif else for while break continue pass return match when as assert await breakpoint class class_name const enum extends func in "
         "is namespace preload self signal static super trait var void yield [ ] { } ( ) , ; . .. : $ -> _ Newline Indent Dedent PI TAU INF NaN "
         "VCS ` ? Error EOF").split(" ")
_GDC4B = _GDC4[:_GDC4.index("..") + 1] + ["..."] + _GDC4[_GDC4.index("..") + 1:]
_GDC3 = ("Empty Identifier Literal self Type Func in == != < <= > >= and or not + - * / % << >> = += -= *= /= %= <<= >>= &= |= ^= & | ^ ~ if "
         "elif else for while break continue pass return match func class class_name extends is onready tool static export setget const var as "
         "void enum preload assert yield signal breakpoint rpc sync master puppet slave remotesync mastersync puppetsync [ ] { } ( ) , ; . ? : "
         "$ -> Newline PI TAU _ INF NAN Error EOF Cursor").split(" ")
_GDC3L = ("Empty Identifier Literal self Type Func in == != < <= > >= and or not + - * / % << >> = += -= *= /= %= <<= >>= &= |= ^= & | ^ ~ if "
          "elif else for do while switch case break continue pass return match func class extends is onready tool static export setget const var "
          "enum preload assert yield signal breakpoint rpc sync master slave [ ] { } ( ) , ; . ? : $ Newline PI TAU _ INF NAN Error EOF Cursor").split(" ")
_GDC3_FUNGSI = {                                          # nama fungsi bawaan yang argumennya bukan teks tampil, menurut versi Godot 3
    0: "sin cos tan sinh cosh tanh asin acos atan atan2 sqrt fmod fposmod floor ceil round abs sign pow log exp is_nan is_inf ease decimals stepify "
       "lerp inverse_lerp range_lerp dectime randomize randi randf rand_range seed rand_seed deg2rad rad2deg linear2db db2linear polar2cartesian "
       "cartesian2polar wrapi wrapf max min clamp nearest_po2 weakref funcref convert typeof type_exists char str print printt prints printerr "
       "printraw var2str str2var var2bytes bytes2var range load inst2dict dict2inst validate_json parse_json to_json hash Color8 ColorN print_stack "
       "instance_from_id len",
    1: "sin cos tan sinh cosh tanh asin acos atan atan2 sqrt fmod fposmod floor ceil round abs sign pow log exp is_nan is_inf ease decimals stepify "
       "lerp inverse_lerp range_lerp dectime randomize randi randf rand_range seed rand_seed deg2rad rad2deg linear2db db2linear polar2cartesian "
       "cartesian2polar wrapi wrapf max min clamp nearest_po2 weakref funcref convert typeof type_exists char str print printt prints printerr "
       "printraw print_debug push_error push_warning var2str str2var var2bytes bytes2var range load inst2dict dict2inst validate_json parse_json "
       "to_json hash Color8 ColorN print_stack get_stack instance_from_id len is_instance_valid",
    2: "sin cos tan sinh cosh tanh asin acos atan atan2 sqrt fmod fposmod posmod floor ceil round abs sign pow log exp is_nan is_inf is_equal_approx "
       "is_zero_approx ease decimals step_decimals stepify lerp lerp_angle inverse_lerp range_lerp smoothstep move_toward dectime randomize randi "
       "randf rand_range seed rand_seed deg2rad rad2deg linear2db db2linear polar2cartesian cartesian2polar wrapi wrapf max min clamp nearest_po2 "
       "weakref funcref convert typeof type_exists char ord str print printt prints printerr printraw print_debug push_error push_warning var2str "
       "str2var var2bytes bytes2var range load inst2dict dict2inst validate_json parse_json to_json hash Color8 ColorN print_stack get_stack "
       "instance_from_id len is_instance_valid deep_equal"}
_GDC3_FUNGSI = {k: v.split(" ") for k, v in _GDC3_FUNGSI.items()}


class GdcSkrip:
    """Skrip Godot terkompilasi (GDSC). Tetapannya bisa diganti: tetapan yang dipakai dua token (satu untuk perbandingan, satu
    tampil) dipecah, jadi hanya token yang diterjemahkan yang berubah."""

    def __init__(self, data, minor=5):
        if data[:4] != b"GDSC":
            raise ValueError("bukan skrip Godot terkompilasi")
        self.versi = struct.unpack_from("<I", data, 4)[0]
        self.kemas = 0
        if self.versi in (12, 13):
            self.g4, self.nama_token = False, _GDC3L if self.versi == 12 else _GDC3
            self.fungsi = _GDC3_FUNGSI[0 if self.versi == 12 else 1 if minor == 1 else 2]
            n_id, n_tet, n_baris, n_tok = struct.unpack_from("<4I", data, 8)
            b, p, self.kepala = data, 24, data[:8]
        elif self.versi in (100, 101):
            self.g4, self.nama_token = True, _GDC4B if self.versi >= 101 else _GDC4
            self.fungsi = ()
            self.kemas = struct.unpack_from("<I", data, 8)[0]
            b, self.kepala = _zstd_buka(data[12:], self.kemas) if self.kemas else data[12:], data[:8]
            if self.versi == 100:
                n_id, n_tet, n_baris, self.isian, n_tok = struct.unpack_from("<5I", b, 0)   # isian: byte tak terpakai
                p = 20
            else:
                n_id, n_tet, n_baris, n_tok = struct.unpack_from("<4I", b, 0)
                p = 16
        else:
            raise ValueError(f"skrip terkompilasi versi {self.versi} belum dikenal")
        if max(n_id, n_tet, n_baris, n_tok) > len(b):
            raise ValueError("skrip terkompilasi rusak")
        self.tengah_id = p
        self.nama = []
        for _ in range(n_id):
            u = struct.unpack_from("<I", b, p)[0]
            u = u * 4 if self.g4 else u
            s = bytes(x ^ 0xB6 for x in b[p + 4:p + 4 + u])
            if len(s) != u:
                raise ValueError("skrip terkompilasi terpotong")
            self.nama.append(s.decode("utf-32-le" if self.g4 else "utf-8", "replace").rstrip("\0"))
            p += 4 + u
        self.id_mentah = b[self.tengah_id:p]
        self.tetapan = []                                  # [(jenis, nilai, bytes)]
        for _ in range(n_tet):
            j, v, q = self._varian(b, p)
            self.tetapan.append((j, v, b[p:q]))
            p = q
        u = n_baris * 8 * (2 if self.g4 else 1)
        self.baris = b[p:p + u]
        self.n_baris = n_baris
        p += u
        self.token = []                                    # [[nilai u32 tanpa bit tanda, baris|None]]
        for _ in range(n_tok):
            if b[p] & 0x80:
                t = struct.unpack_from("<I", b, p)[0] & ~0x80
                p += 4
                tanda = True
            else:
                t = b[p]
                p += 1
                tanda = False
            br = None
            if self.g4:
                br = struct.unpack_from("<I", b, p)[0]
                p += 4
            self.token.append([t, br, tanda])
        self.ekor = b[p:]
        if len(self.ekor) > 3 or self._isi() != b:
            raise ValueError("susunan skrip terkompilasi tidak dikenal")

    @staticmethod
    def _varian(b, p):
        k = struct.unpack_from("<I", b, p)[0]
        j, q = k & 0xFF, p + 4
        if j == 0:
            return "nil", None, q
        if j == 1:
            return "bool", bool(struct.unpack_from("<I", b, q)[0]), q + 4
        if j == 2:
            return ("int", struct.unpack_from("<q", b, q)[0], q + 8) if k & 0x10000 else ("int", struct.unpack_from("<i", b, q)[0], q + 4)
        if j == 3:
            return ("real", 0.0, q + 8) if k & 0x10000 else ("real", 0.0, q + 4)

        def st(q):
            u = struct.unpack_from("<I", b, q)[0]
            s = b[q + 4:q + 4 + u]
            if len(s) != u:
                raise ValueError("tetapan skrip terpotong")
            return s, q + 4 + u + (4 - u % 4) % 4
        if j == 4 or j == 21:
            s, q = st(q)
            return "s" if j == 4 else "sn", s.decode("utf-8"), q
        if j in (15, 22):                                  # NodePath
            u = struct.unpack_from("<I", b, q)[0]
            if not u & 0x80000000:
                s, q = st(q)
                return "np", s.decode("utf-8", "replace"), q
            n = (u & 0x7FFFFFFF) + struct.unpack_from("<I", b, q + 4)[0]
            q += 12
            isi = []
            for _ in range(n):
                s, q = st(q)
                isi.append(s.decode("utf-8", "replace"))
            return "np", "/".join(isi), q
        raise ValueError(f"tetapan skrip jenis {j} belum dikenal")

    def _isi(self):
        o = bytearray()
        for t, br, tanda in self.token:
            if t & ~0x7F or tanda:
                o += struct.pack("<I", t | 0x80)
            else:
                o.append(t)
            if br is not None:
                o += struct.pack("<I", br)
        n = [len(self.nama), len(self.tetapan), self.n_baris]
        kep = struct.pack("<4I", *n, len(self.token)) if self.versi != 100 else struct.pack("<5I", *n, self.isian, len(self.token))
        badan = kep + self.id_mentah + b"".join(x[2] for x in self.tetapan) + self.baris + bytes(o) + self.ekor
        return badan if self.g4 else self.kepala + badan

    def tulis(self, ganti):
        """ganti: {nomor token: teks baru} -> bytes .gdc baru."""
        pakai = {}
        for i, (t, _, _) in enumerate(self.token):
            if self.nama_token[t & 0x7F] == "Literal":
                pakai.setdefault(t >> 8, []).append(i)
        baru = {}
        for i, s in ganti.items():
            baru.setdefault((self.token[i][0] >> 8, s), []).append(i)
        for (c, s), ix in baru.items():
            b = s.encode("utf-8")
            v = (self.tetapan[c][0], s, struct.pack("<II", 4, len(b)) + b + b"\0" * ((4 - len(b) % 4) % 4))
            if len(ix) == len(pakai[c]):
                self.tetapan[c] = v
            else:
                self.tetapan.append(v)
                for i in ix:
                    self.token[i][0] = (self.token[i][0] & 0x7F) | (len(self.tetapan) - 1) << 8
        b = self._isi()
        if not self.g4:
            return b
        if self.kemas:
            z = _zstd_kemas(b)
            if z is None:
                return self.kepala + struct.pack("<I", 0) + b    # ukuran 0 = isi tidak dikompres; sah untuk semua versi
            return self.kepala + struct.pack("<I", len(b)) + z
        return self.kepala + struct.pack("<I", 0) + b

    def deret(self):
        """-> [(jenis, nilai, nomor token, baris)] dalam bentuk yang sama dengan gd_token_teks."""
        out, br = [], 0
        batas = {}
        if self.g4:
            for i in range(self.n_baris):
                k, ln = struct.unpack_from("<II", self.baris, i * 8)
                batas[k] = ln
        for i, (t, b, _) in enumerate(self.token):
            nm, k = self.nama_token[t & 0x7F] if (t & 0x7F) < len(self.nama_token) else "?", t >> 8
            if self.g4:
                if i in batas:
                    out.append(("nl", "", i, br))
                    br = batas[i]
            elif nm == "Newline":
                br += 1
                out.append(("nl", "", i, br))
                continue
            if nm in ("Identifier", "Annotation"):
                s = self.nama[k] if k < len(self.nama) else "?"
                out.append(("id" if nm == "Identifier" else "an", s.lstrip("@"), i, br))
            elif nm == "Literal":
                j, v, _ = self.tetapan[k]
                out.append(("s" if j == "s" else "sn" if j in ("sn", "np") else "x", v, i, br))
            elif nm == "Func":
                out.append(("id", self.fungsi[k] if k < len(self.fungsi) else "?", i, br))
            elif nm == "Type":
                out.append(("id", "Type", i, br))
            elif nm in ("EOF", "Empty", "Indent", "Dedent"):
                continue
            else:
                out.append(("id" if nm in ("self", "super") else "op", nm, i, br))
        return out


def _zstd_kemas(b):
    try:
        import zstandard
        return zstandard.ZstdCompressor(level=3).compress(b)
    except ImportError:
        pass
    inti = inti_rust()
    if inti and inti.ada("zstd_kemas"):
        return inti.zstd_kemas(b)
    return None


_RE_GD_TOKEN = re.compile(
    r"(?P<sp>[ \t\r]+|\\\r?\n)|(?P<kom>#[^\n]*)|(?P<nl>\n)|(?P<s>(?P<aw>[&^rR]?)(?:\"\"\"(?:[^\\]|\\.)*?\"\"\"|'''(?:[^\\]|\\.)*?'''|"
    r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'))|(?P<an>@[A-Za-z_]\w*)|(?P<id>[^\W\d]\w*)|(?P<x>\d[\w.]*|\.\d[\w.]*)|"
    r"(?P<op>\*\*=|<<=|>>=|\.\.\.|:=|->|==|!=|<=|>=|&&|\|\||\+=|-=|\*=|/=|%=|&=|\|=|\^=|<<|>>|\*\*|\.\.|.)", re.S)
_GD_KATA_OP = {"in", "is", "as", "and", "or", "not", "if", "elif", "else", "for", "while", "match", "return", "func", "var", "const", "signal",
               "enum", "extends", "class", "class_name", "static", "preload", "assert", "await", "yield", "export", "onready", "tool", "setget",
               "pass", "break", "continue", "void", "breakpoint", "when"}


def gd_token_teks(teks):
    """GDScript teks -> [(jenis, nilai, mulai, baris, akhir)]; jenis: s string biasa, sn StringName/NodePath, id, an, op, x, nl."""
    out, br = [], 1
    for m in _RE_GD_TOKEN.finditer(teks):
        j, v = m.lastgroup, m.group(0)
        if j in ("sp", "kom"):
            br += v.count("\n")
            continue
        if j == "nl":
            out.append(("nl", "", m.start(), br, m.end()))
            br += 1
            continue
        if j == "s" or m.group("s"):
            aw = m.group("aw")
            isi = v[len(aw):]
            isi = isi[3:-3] if isi[:3] in ('"""', "'''") and len(isi) >= 6 else isi[1:-1]
            out.append(("sn" if aw in ("&", "^") and aw else "s", isi if aw in ("r", "R") and aw else gd_teks_buka(isi.replace("\\\n", "")), m.start(), br, m.end()))
            br += v.count("\n")
            continue
        if j == "id" and v in _GD_KATA_OP:
            j = "op"
        out.append((j, v.lstrip("@") if j == "an" else v, m.start(), br, m.end()))
    return out


GD_PANGGIL_LEWATI = {
    "preload", "load", "get_node", "get_node_or_null", "has_node", "find_node", "find_child", "find_children", "connect", "disconnect", "emit_signal", "is_connected",
    "has_signal", "has_method", "add_user_signal", "call", "call_deferred", "callv", "get", "set", "set_deferred", "set_meta", "get_meta", "has_meta",
    "print", "prints", "printt", "printerr", "printraw", "print_debug", "print_rich", "print_verbose", "push_error", "push_warning", "assert",
    "change_scene", "change_scene_to_file", "play", "play_backwards", "queue", "is_action", "is_action_pressed", "is_action_just_pressed", "is_action_just_released",
    "is_action_released", "action_press", "action_release", "get_action_strength", "get_axis", "get_vector", "is_in_group", "add_to_group", "remove_from_group", "get_nodes_in_group", "get_first_node_in_group",
    "call_group", "notify_group", "str2var", "str_to_var", "parse_json", "parse_string", "get_setting", "set_setting", "has_setting", "tween_property", "interpolate_property", "interpolate_method",
    "set_animation", "get_animation", "has_animation", "travel", "start", "compile", "search", "search_all", "sub", "split", "rsplit", "begins_with", "ends_with", "find", "rfind", "count",
    "contains", "matchn", "is_subsequence_of", "trim_prefix", "trim_suffix", "lstrip", "rstrip", "strip_edges", "get_slice", "nocasecmp_to", "casecmp_to", "has", "erase", "has_section_key", "get_value", "set_value",
    "file_exists", "dir_exists", "open", "exists", "make_dir", "make_dir_recursive", "remove", "rename", "copy", "list_dir_begin", "set_shader_param", "set_shader_parameter", "get_shader_param",
    "get_bus_index", "get_environment", "has_feature", "shell_open", "execute", "set_locale", "set_script", "set_name", "add_theme_color_override", "add_theme_font_override", "add_theme_constant_override", "add_theme_stylebox_override",
    "add_color_override", "add_font_override", "add_constant_override", "add_stylebox_override", "get_theme_color", "get_color", "get_font", "get_stylebox", "instance_from_id", "rpc", "rpc_id", "rset",
    "get_resource", "get_singleton", "has_singleton", "class_exists", "instantiate", "store_line", "store_string", "request", "export", "export_enum", "export_file", "export_dir", "export_group", "export_category", "export_subgroup",
    "export_node_path", "export_placeholder", "export_flags", "export_range", "warning_ignore", "icon", "Color", "ColorN", "NodePath", "StringName", "get_string_from_utf8", "to_int", "add_property_info", "log", "debug", "info", "warn", "error"}
GD_PANGGIL_TEKS = {"set_text", "add_item", "add_check_item", "add_radio_check_item", "add_icon_item", "add_icon_check_item", "add_submenu_item", "set_item_text", "set_item_tooltip", "set_tab_title",
                   "set_tooltip", "set_tooltip_text", "add_tab", "set_title", "add_button", "set_placeholder", "append_text", "append_bbcode", "add_text", "parse_bbcode", "set_bbcode", "set_dialog_text", "set_hint_tooltip"}
GD_PANGGIL_TR = {"tr", "tr_n", "atr", "atr_n", "translate", "translate_plural"}
_GD_BANDING = {"==", "!=", "in", "is", "<", ">", "<=", ">=", "match", "extends", "class_name", "signal", "preload", "assert"}
_GD_TAK_LANGSUNG = {"emit_signal": 0, "call": 0, "call_deferred": 0, "rpc": 0, "rpc_id": 1, "call_group": 1, "notify_group": 9}


def gd_pakai_string(tok, banding=None):
    """Pemakaian tiap string di skrip -> [(nomor di tok, cara, nama, tempat)] untuk string yang bisa jadi teks (tempat = kurung panggilan
    atau kamusnya). banding: larik penampung nomor string yang dibandingkan (==, in, pola match, kunci kamus, indeks).
    cara: 'tr' | 'prop' (properti/fungsi teks) | 'panggil' (nama = fungsi#nomor argumen) | 'kunci' | 'isi' (larik) | 'var' | 'balik'.
    String di perbandingan, pola match, kunci kamus, indeks [..], dan fungsi teknis tidak dikembalikan."""
    out, tumpuk, fungsi = [], [], ""
    banding = [] if banding is None else banding
    kunci_kamus = {}                                        # nomor kurung { -> kunci-kuncinya
    n = len(tok)
    awal = 0                                                # token pertama baris pernyataan ini
    for i, t in enumerate(tok):
        j, v = t[0], t[1]
        if j == "nl":
            if not tumpuk:
                awal = i + 1
            continue
        seb = tok[i - 1] if i else ("nl", "")
        if j == "op":
            if v == ";" and not tumpuk:
                awal = i + 1
            if v == "func":
                k = next((x for x in tok[i + 1:i + 3] if x[0] == "id"), None)
                fungsi = k[1] if k else ""
            if v in ("(", "[", "{"):
                if seb[0] in ("id", "an") or seb[0] == "op" and seb[1] in (")", "]", "preload", "assert", "yield", "export", "await") and v != "{":
                    nama = seb[1] if v != "[" else "[]"
                    if v == "(" and seb[0] == "op" and seb[1] in (")", "]"):
                        nama = "?"
                    tumpuk.append([v, nama, 0, "", True, i])
                else:
                    tumpuk.append([v, "", 0, "", False, i])
            elif v in (")", "]", "}"):
                if tumpuk:
                    tumpuk.pop()
            elif v == "," and tumpuk:
                tumpuk[-1][2] += 1
                tumpuk[-1][3] = ""
            elif (v == ":" and seb[0] in ("s", "id", "x", "sn") or v == "=" and seb[0] == "id") and tumpuk and tumpuk[-1][0] == "{" and not tumpuk[-1][3]:
                tumpuk[-1][3] = str(seb[1])
                kunci_kamus.setdefault(tumpuk[-1][5], []).append(str(seb[1]))
            continue
        if j != "s" or not str(v).strip():
            continue
        k = i + 1
        while k < n and tok[k][0] == "nl":
            k += 1
        ses = tok[k] if k < n else ("nl", "")
        s0 = i - 1
        while s0 >= 0 and tok[s0][0] == "nl":
            s0 -= 1
        seb = tok[s0] if s0 >= 0 else ("nl", "")
        if seb[0] == "op" and seb[1] in _GD_BANDING or ses[0] == "op" and ses[1] in ("==", "!=", "in", "is"):
            banding.append(i)
            continue
        if tok[awal][0] == "op" and tok[awal][1] in ("extends", "class_name", "signal", "enum") or tok[awal][0] == "an" and \
                (tok[awal][1].startswith("export_") and tok[awal][1] != "export_multiline" and i < awal + 40 and tumpuk and tumpuk[0][1] == tok[awal][1]):
            continue
        if not tumpuk and awal == i and seb[0] != "op":     # pola match, atau string bebas (komentar)
            banding.append(i)
            continue
        if not tumpuk:
            if seb[0] == "op" and seb[1] == "," and tok[awal][0] == "s":
                banding.append(i)
                continue                                    # pola match "a", "b":
            out.append(_gd_sasaran(tok, awal, i, fungsi) + (i, -1))
            continue
        # string di dalam kurung: kurung pengelompok dilewati ke luar
        hasil, tempat = None, -1
        for d in range(len(tumpuk) - 1, -1, -1):
            buka, nama, arg, kunci, panggil, pos = tumpuk[d]
            tempat = pos
            if buka == "{":
                if d == len(tumpuk) - 1 and not kunci and ses[0] == "op" and ses[1] in (":", "="):
                    hasil = 0                               # kunci kamus
                    banding.append(i)
                elif kunci:
                    hasil = ("kunci", kunci)
                break
            if buka == "[" and panggil:
                hasil = 0                                   # x["kunci"]
                banding.append(i)
                break
            if buka == "[":
                luar = [x for x in tumpuk[:d]]
                nm = next((x[3] for x in reversed(luar) if x[0] == "{" and x[3]), "")
                if not nm:
                    p = next((x for x in reversed(luar) if x[4] and x[0] == "("), None)
                    if p:
                        if p[1] in GD_PANGGIL_LEWATI and p[1] not in ("append",):
                            hasil = 0
                            break
                        nm = p[1] + "#" + str(p[2])
                if not nm:
                    nm = _gd_sasaran(tok, awal, tumpuk[0][5], fungsi)[1]
                kedalaman = sum(1 for x in tumpuk if x[0] == "[" and not x[4])
                hasil = ("isi", nm + (f".{arg}" if kedalaman > 1 and arg < 8 else ""))
                break
            if buka == "(" and panggil:
                if nama in GD_PANGGIL_TR:
                    hasil = ("tr", nama) if arg <= (1 if nama in ("tr_n", "atr_n", "translate_plural") else 0) else 0
                elif nama in GD_PANGGIL_TEKS:
                    hasil = ("prop", nama)
                elif nama in ("append", "push_back", "append_array", "push_front", "insert") and pos >= 2:
                    q = pos - 2
                    nm = tok[q - 1][1] if q >= 1 and tok[q][1] == "." and tok[q - 1][0] == "id" else ""
                    hasil = ("isi", nm or "?")
                elif nama in ("format", "replace", "str", "String", "wrap_text", "Type"):
                    continue
                elif nama in _GD_TAK_LANGSUNG and arg > _GD_TAK_LANGSUNG[nama]:
                    # call("bicara", "..."), emit_signal("tampil", "..."): dinilai sebagai argumen fungsi/sinyal tujuannya
                    a0 = [x for x in tok[pos + 1:i] if x[0] != "nl"]
                    tj = next((x[1] for x in a0 if x[0] in ("s", "sn")), "?")
                    hasil = ("panggil", f"{'sinyal:' if nama == 'emit_signal' else ''}{tj}#{arg - _GD_TAK_LANGSUNG[nama] - 1}")
                elif nama == "emit":
                    sn = tok[pos - 3][1] if pos >= 3 and tok[pos - 3][0] == "id" else "?"
                    hasil = ("panggil", f"sinyal:{sn}#{arg}")
                elif nama in GD_PANGGIL_LEWATI:
                    hasil = 0
                    if nama in ("has", "find", "count", "erase", "get"):
                        banding.append(i)
                else:
                    hasil = ("panggil", f"{nama}#{arg}")
                break
        if hasil == 0:
            continue
        if hasil is None:
            hasil = _gd_sasaran(tok, awal, i, fungsi)
        out.append(hasil + (i, tempat))
    # "name" di kamus yang juga punya uraian = nama barang, dinilai terpisah dari "name" pembicara
    return [(i, "benda" if c == "kunci" and nama_benda(nm, kunci_kamus.get(t, ()), ["Lampu", "Perahu"]) else c, nm, t) for c, nm, i, t in out]


def _gd_sasaran(tok, awal, i, fungsi):
    """Pernyataan tanpa kurung: string ini masuk ke properti/variabel mana, atau nilai balik fungsi. -> (cara, nama)"""
    for q in range(i - 1, awal - 1, -1):
        t = tok[q]
        if t[0] != "op":
            continue
        if t[1] in ("=", ":=", "+="):
            nm = ""
            for p in range(awal, q):
                if tok[p][0] == "op" and tok[p][1] in ("var", "const"):
                    nm = tok[p + 1][1] if tok[p + 1][0] == "id" else ""
                    break
            if not nm:
                if tok[q - 1][1] == "]" and tok[q - 2][0] == "s":     # data["text"] = "..."
                    return "kunci", str(tok[q - 2][1])
                nm = next((tok[p][1] for p in range(q - 1, awal - 1, -1) if tok[p][0] == "id"), "?")
            return ("prop" if nm in PROP_UI_GODOT else "var"), nm
        if t[1] == "return":
            return "balik", fungsi
    return "var", "?"


GD_VAR_LEWATI = re.compile(r"(?i)(?:^|_)(?:path|file|dir|scene|anim(?:ation)?|sound|audio|music|bgm|sfx|group|signal|method|action|input|shader|url|key|id|uid|tag|state|bus|locale|"
                           r"regex|pattern|version|date|time|format|ext|node|icon|texture|sprite|font|theme|layer|mode|type|class|event|flag)s?$")


def gd_skrip_kumpul(tok, awalan="Godot:skrip:", banding=None):
    """-> [(nomor token, teks, cara, nama, kunci_ai, tempat)] calon teks satu skrip; keputusan akhir di gd_skrip_putuskan (per game)."""
    out = []
    for i, c, nm, t in gd_pakai_string(tok, banding):
        v = tok[i][1]
        if not HURUF.search(v):
            continue
        k = {"tr": "tr", "prop": nm, "panggil": "panggil:" + nm.split("#")[0], "kunci": "kunci:" + nm, "benda": "kunci:" + nm, "isi": "isi:" + nm.split("#")[0].split(".")[0],
             "var": "var:" + nm, "balik": "balik:" + nm}[c]
        out.append((i, v, c, nm, awalan + k, t))
    return out


def _gd_nama_tampil(nm):
    """'judul_surat', 'intro_text': salah satu katanya kata teks."""
    t = token_kunci(nm)
    return "tampil" if any(jenis_kunci(x) == "tampil" for x in t) and not (t and _RE_KUNCI_TEKNIS_LABEL.match(t[-1])) else jenis_kunci(nm)


def gd_skrip_putuskan(daftar):
    """daftar: [(id skrip, cara, nama, teks)] seluruh game -> set indeks yang diambil. Kelompok = cara + nama (fungsi yang sama dinilai
    dari semua skrip), jadi bicara("Mira", "...") mengambil argumen kedua saja."""
    kel, ambil = {}, set()
    for x, (sk, c, nm, v) in enumerate(daftar):
        if c == "tr":
            if layak_teks_umum(v):
                ambil.add(x)
        elif c == "prop":
            if layak_teks_umum(v, True):
                ambil.add(x)
        else:
            luas = "" if c in ("panggil", "kunci", "benda") else sk
            kel.setdefault((c, nm, luas), []).append(x)
    if not SET.get("unity_pilah_lokal", True):              # hanya aturan nama + AI
        return ambil | {x for (c, nm, _), ix in kel.items() if c == "kunci" and nm.lower() in KUNCI_TEKS for x in ix if layak_teks_umum(daftar[x][3], True)}
    kalimat = set()
    for k, ix in kel.items():
        if wadah_tampil("", [daftar[x][3] for x in ix]):
            kalimat.add(k[1].split("#")[0] + "#" if k[0] == "panggil" else k[2] if k[2] else "kunci")
    for (c, nm, luas), ix in kel.items():
        nilai = [daftar[x][3] for x in ix]
        dasar = re.sub(r"(?:[#.]\d+)+$", "", nm)
        jk = _gd_nama_tampil(dasar)
        kuat = any(kuat_teks(v) == 2 and (_RE_TANDA_AS.search(v) or _RE_CJK_AS.search(v)) for v in nilai)
        if c == "benda":
            ok = nama_benda(nm, ("description",), nilai)
        elif c == "kunci":
            ok = dasar.lower() not in KUNCI_BUKAN | KUNCI_NAMA and wadah_tampil(dasar, nilai) or dasar.lower() in KUNCI_TEKS and jk != "kode"
        elif c == "panggil":
            ok = wadah_tampil("", nilai)
            if not ok and jk == "tampil" and dasar + "#" not in kalimat:
                ok = wadah_tampil(dasar, nilai)
            if not ok and dasar + "#" in kalimat:            # argumen lain fungsi ini kalimatnya; argumen ini nama/pose/warna
                continue
        else:
            if GD_VAR_LEWATI.search(dasar) and not kuat:
                continue
            ok = wadah_tampil("text" if jk == "tampil" else "" if jk == "orang" else dasar, nilai)
        if not ok and c != "benda":
            ok = label_beragam(dasar if c != "panggil" else "", nilai, luas in kalimat if luas else c == "kunci" and "kunci" in kalimat)
        if ok:
            ambil.update(x for x in ix if kuat_teks(daftar[x][3]) or c == "kunci" and jk == "tampil" and layak_teks_umum(daftar[x][3], True))
    return ambil


def gd_pembicara_skrip(daftar, ambil):
    """Pembicara tiap kalimat yang diambil: argumen/kunci lain di panggilan atau kamus yang sama. -> {indeks: nama}
    daftar: [(id skrip, cara, nama, teks, tempat)]"""
    per = {}
    for x, (sk, c, nm, v, t) in enumerate(daftar):
        if t >= 0 and c in ("panggil", "kunci") and x not in ambil and 0 < len(v.strip()) <= 30 and "_" not in v and "/" not in v:
            if c == "panggil" and nm.endswith("#0") or c == "kunci" and jenis_kunci(nm) == "orang":
                per[sk, t] = v.strip()
    return {x: per[d[0], d[4]] for x, d in enumerate(daftar) if x in ambil and (d[0], d[4]) in per}


# ---------------------------------------------------------------- tabel .po (dibaca Godot 3 dan 4 langsung dari paket)
_RE_PO = re.compile(r"[ \t]*(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?)[ \t]+((?:[ \t]*\"(?:[^\"\\\n]|\\.)*\"[ \t]*\r?\n?)+)|[ \t]*#,([^\n]*)\n|[^\n]*\n?")


def gd_po_baca(teks):
    """-> (locale, [(path, teks, kunci, (awal, akhir))])"""
    out, kunci, loc, p, kabur, ktx = [], "", "", 0, False, ""
    while p < len(teks):
        m = _RE_PO.match(teks, p)
        if m.end() == p:
            break
        p = m.end()
        if m.group(3) is not None:
            kabur = "fuzzy" in m.group(3)
            continue
        if not m.group(1):
            continue
        blok = m.group(2)
        v = "".join(gd_teks_buka(x) for x in re.findall(r"\"((?:[^\"\\\n]|\\.)*)\"", blok))
        if m.group(1) == "msgctxt":
            ktx = v + "\x04"
        elif m.group(1) == "msgid":
            kunci = ktx + v
            ktx = ""
        elif m.group(1).startswith("msgstr"):
            if not kunci:
                x = re.search(r"(?mi)^Language:\s*([\w@.\-]+)", v)
                loc = x.group(1) if x else loc
            elif v and not kabur:
                a = m.start(2)
                out.append((f"p/{len(out)}", v, kunci + m.group(1)[6:], (a, a + len(blok.rstrip(" \t\r\n")))))
            if not re.match(r"[ \t]*msgstr", teks[p:p + 40]):
                kabur = False
    return loc, out


def gd_po_tulis(teks, ganti):
    """ganti: {path: teks baru} -> isi .po baru."""
    out, i = [], 0
    for path, _, _, (a, b) in gd_po_baca(teks)[1]:
        if path in ganti:
            out += [teks[i:a], gd_skrip_tutup(ganti[path])]
            i = b
    return "".join(out + [teks[i:]])
