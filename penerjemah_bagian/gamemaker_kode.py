# ---------------------------------------------------------------------------
# GameMaker: tempat pakai tiap string STRG, dibaca dari bytecode di chunk CODE (GMS1 bytecode 15 ke atas dan GMS2).
# Yang dilihat hanya siapa yang memakai string itu: digambar (draw_text, show_message, ...), masuk variabel/daftar yang
# akhirnya digambar, dikirim ke script pembuat game yang menggambarnya, atau hanya kunci, nama aset, dan catatan debug.
# Kode game tidak diubah. Game YYC tidak punya bytecode: aturan lama (bentuk kalimat) yang dipakai.
# ---------------------------------------------------------------------------
_GM_EKSTRA = {0: 8, 1: 4, 2: 4, 3: 8, 4: 4, 5: 4, 6: 4}
_RE_GM_GAMBAR = re.compile(r"draw_text\w*$")
_GM_TAMPIL_ARG = {"show_message": (0,), "show_message_async": (0,), "show_question": (0,), "show_question_async": (0,), "get_string": (0, 1),
                  "get_string_async": (0, 1), "get_integer": (0,), "get_integer_async": (0,), "scribble": (0,), "scribble_draw": (2,),
                  "window_set_caption": (0,), "layer_text_text": (1,), "draw_highscore": (), "typist": (0,), "clipboard_set_text": (),
                  "show_error": ()}
_GM_ISI_DAFTAR = {"ds_list_add": 1, "ds_list_insert": 2, "ds_list_set": 2, "ds_list_replace": 2, "ds_queue_enqueue": 1, "ds_stack_push": 1,
                  "ds_priority_add": 1, "ds_grid_set": 3, "ds_grid_add": 3, "array_push": 1, "array_insert": 2, "array_set": 2}
_GM_ISI_KUNCI = {"ds_map_add": (0, 1, 2), "ds_map_set": (0, 1, 2), "ds_map_replace": (0, 1, 2), "variable_struct_set": (0, 1, 2), "struct_set": (0, 1, 2),
                 "variable_instance_set": (0, 1, 2), "variable_global_set": (None, 0, 1)}
_GM_AMBIL = {"ds_map_find_value": 0, "ds_list_find_value": 0, "ds_grid_get": 0, "array_get": 0, "ds_queue_dequeue": 0, "ds_stack_pop": 0,
             "variable_struct_get": 0, "struct_get": 0, "ds_queue_head": 0, "ds_stack_top": 0, "ds_priority_find_min": 0, "ds_priority_find_max": 0}
_RE_GM_TERUS = re.compile(r"(string(_upper|_lower|_replace(_all)?|_copy|_delete|_insert|_hash_to_newline|_trim|_repeat|_concat|_join|_format|_wrap\w*)?|"
                          r"choose|@@NewGMLArray@@|array_create|real|is_undefined)$")
_RE_GM_KODE = re.compile(r"(show_debug|asset_|ini_|file_|directory_|buffer_|json_|sprite_|room_|object_|instance_|layer_|audio_|sound_|font_|path_|"
                         r"shader_|texture|surface_|url_|http_|network_|steam_|psn_|xboxlive|variable_|struct_|environment_|parameter_|keyboard_|gamepad_|"
                         r"gml_pragma|external_|os_|event_|script_|tag_|static_|code_|debug|trace|log\b|dbg|window_|part_|timeline_|skeleton_|"
                         r"achievement_|analytics|ds_|string_(pos|count|char|digits|letters|split|starts|ends)|md5|sha1|base64|@@)", re.I)
_RE_GM_SCRIPT = re.compile(r"^(?:gml_(?:Global)?Script_)+")
_RE_GM_FN_TAMPIL = re.compile(r"(?i)(^|_)(text|txt|say|says|speak|talk|dialog(ue)?|msg|message|caption|title|label|choice|option|menu|toast|notify|notif|popup|tooltip|"
                              r"narrate|line|subtitle|quote|hint|announce)s?(_|$|\d)|(?i:dialog|textbox|message)")


def gm_kode_pakai(b, ch=None):
    """-> (pakai, rujuk) | None bila game tidak punya bytecode yang dikenal.
    pakai: {indeks STRG: set(konteks)}, konteks = "tampil" | "kode" | "banding" | "aset" | ("var", nama) | ("fn", nama) | "lain".
    rujuk: indeks STRG yang isinya ditunjuk langsung oleh chunk nama (aset, variabel, fungsi)."""
    ch = ch or gm_chunk(b)[0]
    versi = b[ch["GEN8"][0] + 1] if "GEN8" in ch and ch["GEN8"][1] > 8 else 0
    a, n = ch["STRG"]
    jml = struct.unpack_from("<I", b, a)[0]
    alamat = {struct.unpack_from("<I", b, a + 4 + 4 * i)[0] + 4: i for i in range(jml)}
    if versi < 15 or versi > 17 or "CODE" not in ch or ch["CODE"][1] < 12 or "VARI" not in ch or "FUNC" not in ch:
        return None
    u32 = struct.Struct("<I").unpack_from

    def nama_di(p):
        i = alamat.get(p)
        if i is None:
            return ""
        q = p - 4
        return b[p:p + u32(b, q)[0]].decode("utf-8", "replace")

    # ---- nama variabel dan fungsi di tiap instruksi (rantai rujukan)
    nama_ref = {}

    def rantai(nm, kali, p, fungsi):
        if kali == 0 or kali > 5_000_000 or p <= 0 or p + 8 > len(b):
            return
        if fungsi and b[p + 3] not in (0xD9, 0xFF, 0xC0):
            p -= 4                                   # GMS 2.3 ke atas menunjuk ke operand, bukan awal instruksi
        for _ in range(kali):
            if p < 0 or p + 8 > len(b) or p in nama_ref:
                return
            nama_ref[p] = nm
            p += u32(b, p + 4)[0] & 0x7FFFFFF
    va, vn = ch["VARI"]
    for p in range(va + 12, va + vn - 19, 20):
        nm, _i, _v, kali, awal = struct.unpack_from("<IiiIi", b, p)
        rantai(nama_di(nm), kali, awal, False)
    fa, fn = ch["FUNC"]
    for k in range(min(u32(b, fa)[0], max(0, fn - 4) // 12)):
        nm, kali, awal = struct.unpack_from("<IIi", b, fa + 4 + 12 * k)
        rantai(nama_di(nm), kali, awal, True)

    pakai, gambar_v, balik, isi_var, param, isi_arg = {}, set(), {}, [], {}, []

    class _Tetap:
        """tetapkan.append((variabel, nilai)): hanya hubungan dan string yang disimpan, bukan tiap penugasan."""
        @staticmethod
        def append(p):
            nm, x = p
            if x[1]:
                balik.setdefault(nm, set()).update(x[1])
            if x[0]:
                isi_var.append(p)

    class _Panggil:
        """panggil_v.append((script, nomor argumen, nilai)): sama, untuk argumen script buatan game."""
        @staticmethod
        def append(p):
            if p[2][1]:
                param.setdefault(f"{p[0]}:argument{p[1]}", set()).update(p[2][1])
            if p[2][0]:
                isi_arg.append(p)
    tetapkan, panggil_v = _Tetap, _Panggil

    def catat(item, ket):
        if item:
            for i in item[0]:
                pakai.setdefault(i, set()).add(ket)

    kosong = frozenset()

    def gabung(x, y):
        return (x[0] | y[0], x[1] | y[1]) if x and y else x or y

    ca = ch["CODE"][0]
    for k in range(min(u32(b, ca)[0], ch["CODE"][1] // 4)):
        e = u32(b, ca + 4 + 4 * k)[0]
        if e + 20 > len(b):
            continue
        nm_kode, panjang = struct.unpack_from("<II", b, e)
        rel, geser = struct.unpack_from("<iI", b, e + 12)
        if geser and panjang and k:                  # fungsi di dalam script (2.3): isinya sudah terbaca bersama induknya
            pass
        nm_kode = _RE_GM_SCRIPT.sub("", nama_di(nm_kode))
        p = e + 12 + rel + geser
        akhir = min(p + panjang - geser if panjang > geser else p + panjang, len(b))
        st, tunda = [], {}
        while p + 4 <= akhir:
            w = u32(b, p)[0]
            op, t, rendah = w >> 24, (w >> 16) & 0xFF, w & 0xFFFF
            if tunda and p in tunda:
                x = tunda.pop(p)
                if st:
                    st[-1] = gabung(st[-1], x)
                else:
                    st.append(x)
            q = p + 4
            if op in (0xC0, 0xC1, 0xC2, 0xC3):
                t1 = t & 0xF
                q += _GM_EKSTRA.get(t1, 0)
                if t1 == 6:
                    st.append((frozenset((u32(b, p + 4)[0],)), kosong))
                elif t1 == 5:
                    jr = (u32(b, p + 4)[0] >> 24) & 0xF8
                    if jr in (0, 0x10, 0x90):
                        del st[-2:]
                    elif jr == 0x80 and st:
                        st.pop()
                    nm = nama_ref.get(p, "")
                    st.append((kosong, frozenset((f"{nm_kode}:{nm}" if re.fullmatch(r"argument\d*", nm) else nm,)) if nm else kosong))
                else:
                    st.append(None)
            elif op == 0x84:
                st.append(None)
            elif op == 0x45:
                t1 = t & 0xF
                if t1 != 0xF:
                    q += 4
                    jr = (u32(b, p + 4)[0] >> 24) & 0xF8
                    lepas = 2 if jr == 0 else 1 if jr == 0x80 else 0
                    if lepas and t1 == 5:
                        del st[-lepas:]
                        lepas = 0
                    x = st.pop() if st else None
                    if lepas:
                        del st[-lepas:]
                    nm = nama_ref.get(p, "")
                    if x and nm:
                        tetapkan.append((nm, x))
                        catat(x, ("var", nm))
            elif op == 0xD9:
                q += 4
                nm, arg = nama_ref.get(p, ""), []
                for _ in range(rendah):
                    arg.append(st.pop() if st else None)
                st.append(_gm_panggil(nm, arg, catat, tetapkan, panggil_v, gambar_v, b, a, alamat))
            elif op == 0x99:
                m = w & 0xFF
                arg = [st.pop() if st else None for _ in range(m + 2)]
                for x in arg:
                    catat(x, "lain")
                st.append(None)
            elif op == 0x15:
                x, y = (st.pop() if st else None), (st.pop() if st else None)
                if (rendah >> 8) in (3, 4):
                    catat(x, "banding")
                    catat(y, "banding")
                st.append(None)
            elif 0x08 <= op <= 0x14 and op not in (0x11, 0x12):
                x, y = (st.pop() if st else None), (st.pop() if st else None)
                st.append(gabung(y, x) if op == 0x0C else None)
            elif op == 0x9E or op in (0xB7, 0xB8, 0xBA):
                if st:
                    st.pop()
            elif op == 0x9C:
                x = st.pop() if st else None
                if x:
                    catat(x, ("fn", nm_kode))
                    tetapkan.append(("()" + nm_kode, x))
            elif op == 0x86:
                if not (rendah >> 8) & 0x80:
                    m = (rendah & 0xFF) + 1
                    st.extend(st[-m:])
            elif op == 0xB6:
                g = w & 0x7FFFFF
                if g & 0x400000:
                    g -= 0x800000
                if st and g > 1:
                    x = st.pop()
                    y = tunda.get(p + 4 * g)
                    tunda[p + 4 * g] = gabung(x, y)
            elif op == 0xFF:
                if t == 2:
                    q += 4
                s = rendah - 65536
                if s in (-2, -4):
                    del st[-1:]                      # indeks; array tetap di puncak
                elif s == -3:
                    ix, ar, x = [st.pop() if st else None for _ in range(3)]
                    if x and ar:
                        for nm in ar[1]:
                            tetapkan.append((nm, x))
                            catat(x, ("var", nm))
                elif s == -5:
                    del st[-1:]
                elif s in (-6, -10, -11):
                    st.append(None)
            if len(st) > 400:
                del st[:-100]
            p = q

    # ---- variabel yang isinya akhirnya digambar (mundur sampai tetap)
    antre, tampil_v = list(gambar_v), set(gambar_v)
    while antre:
        v = antre.pop()
        for y in balik.get(v, ()) | param.get(v, set()) if v in balik else param.get(v, ()):
            if y not in tampil_v:
                tampil_v.add(y)
                antre.append(y)
    for nm, x in isi_var:
        if nm in tampil_v:
            catat(x, "tampil")
    fn_gambar = {v.rsplit(":argument", 1)[0] for v in tampil_v if ":argument" in v}
    for fnm, i, x in isi_arg:
        if f"{fnm}:argument{i}" in tampil_v:
            catat(x, "tampil")
        else:                                        # script yang argumen lainnya terlihat digambar: argumen ini bukan teks
            catat(x, "lain" if fnm in fn_gambar else ("fn", fnm))
    # ---- string yang ditunjuk langsung oleh chunk data (nama aset, variabel, fungsi, font)
    rujuk = set()
    for nm, (x, y) in ch.items():
        if nm in ("STRG", "TXTR", "AUDO", "CODE", "TPAG", "GLOB") or y < 4 or y > 64 << 20:
            continue
        x += (-x) % 4
        for v in set(memoryview(bytes(b[x:x + (y // 4) * 4])).cast("I")):
            i = alamat.get(v)
            if i is not None:
                rujuk.add(i)
    for k in range(min(u32(b, ca)[0], ch["CODE"][1] // 4)):
        i = alamat.get(u32(b, u32(b, ca + 4 + 4 * k)[0])[0])
        if i is not None:
            rujuk.add(i)
    return pakai, rujuk


def _gm_panggil(nm, arg, catat, tetapkan, panggil_v, gambar_v, b, a, alamat):
    """Catat pemakaian argumen satu panggilan fungsi; hasilnya nilai simbolik yang dikembalikan."""
    pend = _RE_GM_SCRIPT.sub("", nm)
    if _RE_GM_GAMBAR.match(pend) or pend in _GM_TAMPIL_ARG:
        for i in ((2,) if pend not in _GM_TAMPIL_ARG else _GM_TAMPIL_ARG[pend]):
            if i < len(arg) and arg[i]:
                catat(arg[i], "tampil")
                gambar_v.update(arg[i][1])
        return None
    if _RE_GM_TERUS.match(pend):
        s, v = frozenset(), frozenset()
        for x in arg:
            if x:
                s, v = s | x[0], v | x[1]
        return (s, v) if s or v else None
    if pend in _GM_AMBIL:
        for x in arg[1:]:
            catat(x, "kode")
        return (frozenset(), arg[0][1]) if arg and arg[0] else None
    if pend in _GM_ISI_DAFTAR and arg:
        for x in arg[_GM_ISI_DAFTAR[pend]:]:
            for v in (arg[0][1] if arg[0] else ()):
                if x:
                    tetapkan.append((v, x))
                    catat(x, ("var", v))
        return None
    if pend in _GM_ISI_KUNCI:
        w, k, i = _GM_ISI_KUNCI[pend]
        if i < len(arg) and arg[i]:
            tuju = set(arg[w][1]) if w is not None and w < len(arg) and arg[w] else set()
            for j in (arg[k][0] if arg[k] else ()):
                p = struct.unpack_from("<I", b, a + 4 + 4 * j)[0]
                tuju.add(b[p + 4:p + 4 + struct.unpack_from("<I", b, p)[0]].decode("utf-8", "replace"))
            for v in tuju:
                tetapkan.append((v, arg[i]))
                catat(arg[i], ("var", v))
        catat(arg[k] if k < len(arg) else None, "kode")
        return None
    if _RE_GM_KODE.match(pend):
        for x in arg:
            catat(x, "aset" if re.match(r"asset_|ini_|file_|json_|variable_|url_", pend) else "kode")
        return None
    v = frozenset(("()" + pend,))
    for i, x in enumerate(arg):
        if x:
            panggil_v.append((pend, i, x))
    return (frozenset(), v)


def gm_putus(i, t, info):
    """String STRG ke-i tampil ke pemain?"""
    if info is None:
        return gm_layak_asisten(t)
    pakai, rujuk = info
    s = t.strip()
    if "\0" in t or not HURUF.search(t) or RE_GM_SHADER.search(t) or RE_GM_BUKAN.search(s):
        return False
    u = pakai.get(i)
    if not u:
        return i not in rujuk and gm_layak_asisten(t)
    bersih = KODE_GM_LONGGAR.sub(" ", s)
    k = kuat_teks(bersih)
    if "tampil" in u:
        if "aset" in u or i in rujuk and k < 1:
            return k == 2 and "aset" not in u
        return k >= 1 or bool(RE_GM_JEPANG.search(t)) or bool(re.search(r"[A-Za-z]{2}", bersih)) and not re.fullmatch(r"[a-z0-9_]+", s)
    nama = [x for x in u if isinstance(x, tuple)]
    if not nama and not u & {"lain"}:
        return False                                  # hanya pembanding, kunci, nama aset, atau catatan debug
    jk = {jenis_kunci(n) for j, n in nama if j == "var"}
    if "tampil" in jk and k >= 1 and "aset" not in u:
        return True
    if jk == {"kode"} and all(j == "var" for j, _ in nama):
        return False
    if k >= 1 and any(j == "fn" and _RE_GM_FN_TAMPIL.search(n) and not _RE_GM_KODE.match(n) for j, n in nama) and "aset" not in u:
        return k == 2 or bool(re.search(r"[A-Z\s]", s) or RE_GM_JEPANG.search(t))
    # tidak terlihat jalurnya sampai ke layar: cukup aman hanya untuk kalimat utuh
    return i not in rujuk and gm_layak_asisten(t) and (k == 2 or bool(RE_GM_JEPANG.search(t)) and "banding" not in u and "kode" not in jk)
