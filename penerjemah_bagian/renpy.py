# Bagian dari penerjemah.py (renpy). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# REN'PY  (.rpy / .rpyc / .rpa)
# Ekstrak: baca dialog & pilihan menu dari .rpyc (tanpa menjalankan kode apa pun) atau .rpy.
# Inject : TIDAK mengubah skrip game. Dibuat 2 file baru di folder game/ yang menukar teks saat
#          ditampilkan lewat config.say_menu_text_filter (fitur resmi Ren'Py).
# ==========================================================
KODE_RENPY = re.compile(r"\{[^{}\n]*\}|\[(?:[^\[\]\n]|\[[^\[\]\n]*\])*\]|%\([A-Za-z_]\w*\)[sdif]")
RPY_STR = r"""(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')"""
RPY_LOADER = "tl_indonesia_loader.rpy"
RPY_DATA = "tl_indonesia.json"
RPY_DATA_UI = "tl_indonesia_ui.json"
RPY_JENIS_UI = {"nama", "menu", "sistem"}     # teks di luar dialog: ditukar lewat config.replace_text

RPY_LOADER_ISI = '''# Dibuat otomatis oleh penerjemah.py.
# Untuk membatalkan terjemahan: hapus file ini dan tl_indonesia.json (atau pakai menu Pulihkan).
init -999 python:
    def _tl_pasang():
        import json as _tl_json
        _tl_f = renpy.file("tl_indonesia.json")
        try:
            _tl_raw = _tl_f.read()
        finally:
            _tl_f.close()
        if not isinstance(_tl_raw, type(u"")):
            _tl_raw = _tl_raw.decode("utf-8")
        _tl_data = _tl_json.loads(_tl_raw)
        _tl_prev = config.say_menu_text_filter

        def _tl_filter(s):
            if _tl_prev is not None:
                s = _tl_prev(s)
            try:
                return _tl_data.get(s, s)
            except Exception:
                return s

        config.say_menu_text_filter = _tl_filter

        # Teks UI (nama karakter, tombol & teks di screen, renpy.notify) ditukar saat ditampilkan.
        try:
            _tl_f = renpy.file("tl_indonesia_ui.json")
            try:
                _tl_raw = _tl_f.read()
            finally:
                _tl_f.close()
            if not isinstance(_tl_raw, type(u"")):
                _tl_raw = _tl_raw.decode("utf-8")
            _tl_ui = _tl_json.loads(_tl_raw)
        except Exception:
            _tl_ui = {}
        _tl_prev_rt = config.replace_text

        def _tl_ganti(s):
            if _tl_prev_rt is not None:
                s = _tl_prev_rt(s)
            try:
                return _tl_ui.get(s, s)
            except Exception:
                return s

        if _tl_ui:
            config.replace_text = _tl_ganti
            # Teks berisi [variabel] atau {tag} ditukar utuh sebelum nilainya diisi, di tempat yang sama dengan terjemahan resmi Ren'Py.
            try:
                _tl_prev_ts = renpy.translation.translate_string

                def _tl_string(s, *a, **k):
                    try:
                        n = _tl_ui.get(s)
                    except Exception:
                        n = None
                    return n if n is not None else _tl_prev_ts(s, *a, **k)

                renpy.translation.translate_string = _tl_string
            except Exception:
                pass

    try:
        _tl_pasang()
    except Exception:
        pass      # terjemahan gagal dimuat: game tetap jalan dengan teks asli
'''


RPY_MENU = "ngerti_menu.rpy"
# Menu NgertiGame untuk APK Ren'Py (Porting & APK hasil terjemahan): tombol kecil di pojok layar -> panel berisi
# Buka galeri (gambar CG, replay adegan, syarat Gallery) dan pindah letak tombol. Ditulis kompatibel Ren'Py 7
# (Python 2) dan 8 (Python 3); dikompilasi jadi .rpyc saat APK dibuat karena Ren'Py Android tidak membaca .rpy.
RPY_MENU_ISI = u"""# Dibuat otomatis oleh NgertiGame: menu kecil (Buka galeri). Hapus file ini untuk melepasnya.
init 999 python:
    _NGM_LETAK = [(1.0, 0.0), (0.0, 0.0), (1.0, 1.0), (0.0, 1.0), (0.5, 0.0)]
    _NGM_HURUF = "DejaVuSans.ttf"

    def _ngm_flag_galeri():
        # persistent.nama = True yang ditulis skrip game sendiri; hanya nama galeri/adegan, bukan pengaturan
        import re
        hasil = set()
        pola = re.compile(r"(?<![\\w.])persistent\\.([A-Za-z]\\w*)\\s*=\\s*True\\b")
        nama = re.compile(r"cg|galler|scene|recollect|replay|album|memor|unlock|omake|extra", re.I)
        bukan = re.compile(r"vol|speed|wait|skip|auto|config|font|window|alpha|size|pos|last|count|time|_x$|_y$|^now|^in_|^is_(in|re)|mode$", re.I)
        try:
            for simpul in list(renpy.game.script.namemap.values()):
                isi = getattr(getattr(simpul, "code", None), "source", None)
                if isinstance(isi, (str, type(u""))) and "persistent." in isi:
                    for n in pola.findall(isi):
                        if nama.search(n) and not bukan.search(n):
                            hasil.add(n)
        except Exception:
            pass
        return hasil

    def _ngm_buka_galeri():
        n = 0
        try:
            dilihat = renpy.game.persistent._seen_images
            for k in list(renpy.display.image.images.keys()):
                if not dilihat.get(k):
                    dilihat[k] = True
                    n += 1
        except Exception:
            pass
        try:
            label = renpy.game.persistent._seen_ever
            for l in renpy.get_all_labels():
                if isinstance(l, (str, type(u""))) and not label.get(l):
                    label[l] = True
        except Exception:
            pass
        g = 0
        try:
            for v in list(globals().values()):
                tombol = getattr(v, "buttons", None)
                if type(v).__name__ != "Gallery" or not isinstance(tombol, dict):
                    continue
                g += 1
                for b in tombol.values():
                    if isinstance(getattr(b, "conditions", None), list):
                        b.conditions = []
                    for i in getattr(b, "images", None) or []:
                        if isinstance(getattr(i, "conditions", None), list):
                            i.conditions = []
        except Exception:
            pass
        return n, g

    def _ngm_buka():
        n, g = _ngm_buka_galeri()
        f = 0
        for x in _ngm_flag_galeri():
            if getattr(persistent, x, None) in (None, False):
                setattr(persistent, x, True)
                f += 1
        persistent._ngm_galeri = True
        try:
            renpy.save_persistent()
        except Exception:
            pass
        renpy.notify(u"Galeri dibuka (%d gambar baru%s%s)" % (n, u", %d galeri" % g if g else u"", u", %d tanda" % f if f else u""))
        renpy.restart_interaction()

    def _ngm_pindah():
        persistent._ngm_letak = ((persistent._ngm_letak or 0) + 1) % len(_NGM_LETAK)
        renpy.restart_interaction()

    def _ngm_tombol_teks(teks, aksi, besar=26):
        ui.textbutton(teks, clicked=aksi, xminimum=360, xpadding=18, ypadding=10, background=Solid("#2a2a2aee"),
                      hover_background=Solid("#4a6ea8ee"), text_font=_NGM_HURUF, text_size=besar,
                      text_color="#ffffff", text_hover_color="#ffffff", text_xalign=0.5)

    def _ngm_layar_tombol(**kw):
        xa, ya = _NGM_LETAK[(persistent._ngm_letak or 0) % len(_NGM_LETAK)]
        ui.textbutton(u"\\u2261", clicked=Show("ngerti_panel"), xalign=xa, yalign=ya, xoffset=-8 if xa == 1.0 else 8,
                      yoffset=-8 if ya == 1.0 else 8, xpadding=14, ypadding=2, background=Solid("#00000077"),
                      hover_background=Solid("#4a6ea8aa"), text_font=_NGM_HURUF, text_size=30,
                      text_color="#ffffffcc", text_hover_color="#ffffff")

    def _ngm_layar_panel(**kw):
        ui.button(clicked=Hide("ngerti_panel"), background=Solid("#00000088"), hover_background=Solid("#00000088"),
                  xfill=True, yfill=True)
        ui.null()
        ui.frame(xalign=0.5, yalign=0.5, background=Solid("#111111f2"), xpadding=34, ypadding=26)
        ui.vbox(spacing=12)
        ui.text(u"Menu NgertiGame", font=_NGM_HURUF, size=30, color="#ffffff", xalign=0.5)
        if persistent._ngm_galeri:
            ui.text(u"Galeri sudah dibuka", font=_NGM_HURUF, size=18, color="#9fd49f", xalign=0.5)
        _ngm_tombol_teks(u"Buka galeri", Function(_ngm_buka))
        _ngm_tombol_teks(u"Pindah letak tombol \\u2261", Function(_ngm_pindah))
        _ngm_tombol_teks(u"Tutup", Hide("ngerti_panel"))
        ui.close()

    def _ngm_jaga():
        try:
            if not renpy.get_screen("ngerti_tombol"):
                renpy.show_screen("ngerti_tombol")
        except Exception:
            pass

    def _ngm_setelah_muat():
        if persistent._ngm_galeri:
            _ngm_buka_galeri()

    try:
        renpy.define_screen("ngerti_tombol", _ngm_layar_tombol, zorder="1000")
        renpy.define_screen("ngerti_panel", _ngm_layar_panel, modal="True", zorder="1001")
        if isinstance(getattr(config, "always_shown_screens", None), list):
            config.always_shown_screens.append("ngerti_tombol")
        else:
            config.interact_callbacks.append(_ngm_jaga)
        config.after_load_callbacks.append(_ngm_setelah_muat)
        _ngm_setelah_muat()
    except Exception:
        pass      # menu gagal dipasang: game tetap jalan tanpa menu
"""


def renpy_menu_rpyc(templat_list):
    """Kompilasi RPY_MENU_ISI jadi .rpyc dengan format salah satu .rpyc game. -> (bytes, rel_contoh) atau (None, galat)."""
    galat = []
    for rel, path in templat_list:
        try:
            return renpy_buat_rpyc(path, RPY_MENU_ISI, RPY_MENU, prioritas=999), rel
        except Exception as e:
            galat.append(f"{rel}: {e}")
    return None, "; ".join(galat[:3]) or "tidak ada .rpyc game"


# ---------- arsip RPA ----------
def _codecs_encode(s, enc="utf-8"):
    return s.encode(enc)


class _UnpickleRPA(pickle.Unpickler):
    """Hanya mengizinkan struktur data biasa (dict/list/tuple/angka/bytes) - tidak ada kode yang dijalankan."""

    def find_class(self, module, name):
        if (module, name) == ("_codecs", "encode"):
            return _codecs_encode
        if module in ("builtins", "__builtin__") and name in ("bytes", "str", "int", "tuple", "list", "dict"):
            return {"bytes": bytes, "str": str, "int": int, "tuple": tuple, "list": list, "dict": dict}[name]
        raise pickle.UnpicklingError(f"objek tak diizinkan di indeks RPA: {module}.{name}")


RPA_ALT_XOR = 0xDABE8DF0


def _rpa_indeks_di(f, off, ukuran):
    if not 0 < off < ukuran:
        return None
    f.seek(off)
    if f.read(1) != b"\x78":
        return None
    f.seek(off)
    try:
        idx = _UnpickleRPA(io.BytesIO(zlib.decompress(f.read())), encoding="bytes").load()
    except Exception:
        return None
    return idx if isinstance(idx, dict) else None


def _rpa_masuk_akal(idx, key, awal, akhir):
    n = 0
    for ents in idx.values():
        for e in ents:
            if not isinstance(e, (tuple, list)) or len(e) < 2 or not isinstance(e[0], int) or not isinstance(e[1], int):
                return False
            o, l = e[0] ^ key, e[1] ^ key
            if o < awal or l < 0 or o + l > akhir:
                return False
            n += 1
    return n > 0


def rpa_kepala_tebak(path):
    """Offset indeks & kunci arsip RPA, termasuk header yang diubah game (ALT-1.0, magic diganti, urutan kolom lain).
    -> {"magic", "offset", "kunci", "standar"} ; ValueError bila tidak bisa ditebak. Kunci non-standar diuji: semua
    entri harus berada di antara header dan indeks."""
    ukuran = os.path.getsize(path)
    rpi = re.sub(r"(?i)\.rpa$", ".rpi", path)              # RPA-1.0: daftar isinya di file .rpi terpisah, tanpa kunci
    if rpi != path and os.path.isfile(rpi):
        idx = _rpa_indeks_di(io.BytesIO(b"\0" + _baca(rpi, "rb")), 1, os.path.getsize(rpi) + 1)
        if idx is not None and _rpa_masuk_akal(idx, 0, 0, ukuran):
            return {"magic": "RPA-1.0", "offset": ukuran, "kunci": 0, "standar": True, "_idx": idx}
    with open(path, "rb") as f:
        baris = f.readline(512)
        kep = baris.decode("latin1").split()
        if not kep:
            raise ValueError("bukan arsip RPA")
        magic = kep[0]
        hexs = []
        for t in kep[1:]:
            try:
                hexs.append(int(t, 16))
            except ValueError:
                pass
        std = None
        if magic.startswith("RPA-3.2") and len(kep) >= 4:
            key = 0
            for k in kep[3:]:
                key ^= int(k, 16)
            std = (int(kep[1], 16), key)
        elif magic.startswith("RPA-3") and len(kep) >= 3:
            std = (int(kep[1], 16), int(kep[2], 16))
        elif magic.startswith("RPA-2") and len(kep) >= 2:
            std = (int(kep[1], 16), 0)
        if std:
            idx = _rpa_indeks_di(f, std[0], ukuran)
            if idx is not None:
                return {"magic": magic, "offset": std[0], "kunci": std[1], "standar": True, "_idx": idx}
        for i, off in enumerate(hexs):
            idx = _rpa_indeks_di(f, off, ukuran)
            if idx is None:
                continue
            lain = hexs[:i] + hexs[i + 1:]
            x = 0
            for v in lain:
                x ^= v
            calon = [0, x] + lain
            for k in list(calon):
                calon.append(k ^ RPA_ALT_XOR)
            for k in dict.fromkeys(calon):
                if _rpa_masuk_akal(idx, k & 0xFFFFFFFFFFFFFFFF, len(baris), off):
                    return {"magic": magic, "offset": off, "kunci": k, "standar": False, "_idx": idx}
    raise ValueError(f"header '{magic[:16]}' tidak dikenal")


def rpa_indeks(path):
    info = rpa_kepala_tebak(path)
    idx, key = info["_idx"], info["kunci"]
    hasil = {}
    for nama, ents in idx.items():
        if isinstance(nama, bytes):
            nama = nama.decode("utf-8", "replace")
        lst = []
        for e in ents:
            pre = e[2] if len(e) > 2 else b""
            if isinstance(pre, str):
                pre = pre.encode("latin1")
            lst.append((e[0] ^ key, e[1] ^ key, pre))
        hasil[nama] = lst
    return hasil


def rpa_ekstrak_skrip(path, tujuan):
    """Ekstrak hanya skrip (.rpyc/.rpy) dari satu arsip RPA. -> daftar nama"""
    hasil = []
    idx = rpa_indeks(path)
    with open(path, "rb") as f:
        for nama, ents in idx.items():
            low = nama.lower().replace("\\", "/")
            if not low.endswith((".rpyc", ".rpy")) or low.startswith("tl/") or "/tl/" in low:
                continue
            if ".." in low.split("/"):
                continue
            dst = os.path.join(tujuan, *nama.replace("\\", "/").split("/"))
            if not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                data = b""
                for o, l, pre in ents:
                    f.seek(o)
                    data += pre + f.read(l - len(pre))
                with open(dst, "wb") as g:
                    g.write(data)
            hasil.append(nama.replace("\\", "/"))
    return hasil


# ---------- baca .rpyc tanpa menjalankan apa pun ----------
class _Stub(object):
    """Pengganti objek Ren'Py saat membaca .rpyc: hanya menampung data."""

    def __new__(cls, *a, **k):
        return object.__new__(cls)

    def __init__(self, *a, **k):
        pass

    def append(self, x):
        self.__dict__.setdefault("_items", []).append(x)

    def extend(self, xs):
        self.__dict__.setdefault("_items", []).extend(xs)

    add = append

    def update(self, *a, **k):
        pass

    def __setitem__(self, k, v):
        self.__dict__.setdefault("_map", {})[k] = v

    def __setstate__(self, st):
        def norm(d):
            return {(k.decode("latin1") if isinstance(k, bytes) else k): v for k, v in d.items()}
        if isinstance(st, dict):
            self.__dict__.update(norm(st))
        elif isinstance(st, tuple):
            ada_dict = False
            for x in st:
                if isinstance(x, dict):
                    self.__dict__.update(norm(x))
                    ada_dict = True
            if not ada_dict:
                self.__dict__["_state"] = st
                if type(self).__name__ == "PyCode" and len(st) >= 4:
                    self.__dict__["source"] = st[1]         # (versi, sumber, letak, mode, ...)
        else:
            self.__dict__["_state"] = st


def _reconstructor_stub(cls, base=None, state=None):
    return cls(state) if cls is _PyExprTeks else cls.__new__(cls)


def _newobj_stub(cls, *a):
    return cls(*a) if cls is _PyExprTeks else cls.__new__(cls)


class _DictPickle(dict):
    """Pengganti OrderedDict/defaultdict saat membaca .rpyc. defaultdict dipickle sebagai defaultdict(list):
    kalau dipetakan ke dict biasa jadinya dict(list) -> "TypeError: 'type' object is not iterable"."""

    def __init__(self, *a, **k):
        dict.__init__(self)
        if a and not isinstance(a[0], type) and not callable(a[0]):
            try:
                self.update(a[0])
            except (TypeError, ValueError):
                pass
        if k:
            self.update(k)

    def __setstate__(self, st):
        if isinstance(st, dict):
            self.update(st)


class _PyExprTeks(str):
    """renpy.ast.PyExpr: potongan kode Python (str) dengan nama file dan baris. Isinya dipertahankan sebagai teks biasa."""

    def __new__(cls, s="", *a, **k):
        return str.__new__(cls, s.decode("utf-8", "replace") if isinstance(s, bytes) else s if isinstance(s, str) else "")

    def __setstate__(self, st):
        pass


class _UnpickleRenpy(pickle.Unpickler):
    _cache = {}
    _pyexpr_teks = True
    _aman = {"set": set, "frozenset": frozenset, "object": object, "list": list, "dict": dict, "tuple": tuple,
             "str": str, "unicode": str, "int": int, "long": int, "float": float, "bool": bool, "bytes": bytes,
             "complex": complex, "slice": slice, "bytearray": bytearray}

    def _stub(self, module, name):
        k = (module, name)
        if k not in self._cache:
            self._cache[k] = type(name, (_Stub,), {"__module__": module})
        return self._cache[k]

    def find_class(self, module, name):
        if isinstance(module, bytes):
            module = module.decode("latin1")
        if isinstance(name, bytes):
            name = name.decode("latin1")
        if module in ("builtins", "__builtin__") and name in self._aman:
            return self._aman[name]
        if module in ("copyreg", "copy_reg"):
            if name == "_reconstructor":
                return _reconstructor_stub
            if name == "__newobj__":
                return _newobj_stub
        if module == "_codecs" and name == "encode":
            return _codecs_encode
        if name == "PyExpr" and self._pyexpr_teks:
            return _PyExprTeks
        if module == "sets":
            return set
        if module == "collections" and name in ("OrderedDict", "defaultdict"):
            return _DictPickle
        if module == "collections" and name == "deque":
            return lambda *a: list(a[0]) if a and isinstance(a[0], (list, tuple)) else []
        return self._stub(module, name)    # apa pun selain itu hanya jadi wadah data, tidak dijalankan


def rpyc_muat(path):
    raw = _baca(path, "rb")
    if raw[:10] == b"RENPY RPC2":
        pos, slot_data = 10, {}
        while True:
            slot, start, panjang = struct.unpack("<III", raw[pos:pos + 12])
            pos += 12
            if slot == 0:
                break
            slot_data[slot] = raw[start:start + panjang]
        raw = slot_data[1]
    return _UnpickleRenpy(io.BytesIO(zlib.decompress(raw)), encoding="bytes").load()


def _s(x):
    if isinstance(x, bytes):
        return x.decode("utf-8", "replace")
    return x if isinstance(x, str) else None


def rpyc_kumpulkan(obj, nama, hasil, seen):
    if isinstance(obj, (list, tuple)):
        for x in obj:
            rpyc_kumpulkan(x, nama, hasil, seen)
        return
    if not isinstance(obj, _Stub) or id(obj) in seen:
        return
    seen.add(id(obj))
    kelas = type(obj).__name__
    d = obj.__dict__
    baris = d.get("linenumber", 0) or 0
    if kelas in ("Say", "TranslateSay"):     # Ren'Py 8.1+/7.6+: baris tanpa suara/perintah lain disimpan sebagai TranslateSay
        if kelas == "TranslateSay" and d.get("language") not in (None, b"None"):
            return                              # terjemahan bahasa lain bawaan game
        what = _s(d.get("what"))
        if what and layak_teks(what):
            e = entri(nama, f"L{baris}", what, "dialog")
            e["pembicara"] = _s(d.get("who")) or ""
            nm = rpy_literal(e["pembicara"]) if e["pembicara"][:1] in "\"'" else None
            if nm:                                          # "Kapten Vale" "..." : nama pembicara ditulis langsung
                e["pembicara"] = nm
            hasil.append(e)
            if nm and rpy_layak_ui(nm) and not any(x["original"] == nm and x["kind"] == "nama" for x in hasil):
                hasil.append(entri(nama, f"L{baris}n", nm, "nama"))
        return
    if kelas == "Translate" and d.get("language") not in (None, b"None"):
        return
    if kelas == "Menu":
        for k, it in enumerate(d.get("items") or []):
            if isinstance(it, (tuple, list)) and it:
                label = _s(it[0])
                if label and layak_teks(label):
                    hasil.append(entri(nama, f"L{baris}m{k}", label, "pilihan"))
                if len(it) > 2:
                    rpyc_kumpulkan(it[2], nama, hasil, seen)
        return
    for kunci in ("block", "entries", "items", "_items", "code_block"):
        if kunci in d:
            rpyc_kumpulkan(d[kunci], nama, hasil, seen)


# ---------- teks UI: nama Character, renpy.notify, _(), text/textbutton/label di screen ----------
RPY_SL_TEKS = {"Text", "_text", "_textbutton", "_label"}


def rpy_literal(src):
    """Isi literal string Python ("..." atau _("...")) -> str, atau None bila bukan literal sederhana."""
    import ast as _ast
    m = re.match(r"^\s*(?:_\(\s*)?(" + RPY_STR + r")\s*\)?\s*$", src or "", re.S)
    if not m or (src.strip().startswith("_(") != src.strip().endswith(")")):
        return None
    try:
        v = _ast.literal_eval(m.group(1))
    except Exception:
        return None
    return v if isinstance(v, str) else None


def rpy_layak_ui(t):
    """Teks UI yang ditukar utuh (sebelum [..] diisi): ada huruf di luar [..]/{..}, bukan nama berkas/jalur."""
    if not t or not layak_teks(KODE_RENPY.sub("", t)):
        return False
    return not re.search(r"^[^\s\[{]*[/\\][^\s\]}]*$|\.(?:png|jpe?g|webp|ogg|mp3|wav|opus|ttf|otf|rpy|webm|mp4)$", t, re.I)


RE_RPY_UI = (
    (re.compile(r"\bCharacter\s*\(\s*(?:_\(\s*)?(" + RPY_STR + ")"), "nama"),
    (re.compile(r"(?:^|[\n;:])\s*show\s+(?:screen\s+\w+\s*\(\s*|text\s+)(?:_\(\s*)?(" + RPY_STR + ")"), "menu"),
    (re.compile(r"\brenpy\.input\s*\(\s*(?:prompt\s*=\s*)?(?:_\(\s*)?(" + RPY_STR + ")"), "sistem"),
    (re.compile(r"\brenpy\.notify\s*\(\s*(?:_\(\s*)?(" + RPY_STR + ")"), "sistem"),
    (re.compile(r"(?<![\w.])__?\(\s*(" + RPY_STR + r")\s*\)"), "menu"),
)
RE_RPY_SL = re.compile(r"^(?:text|textbutton|label)\s+(?:_\(\s*)?(" + RPY_STR + ")")


def rpy_ui_dari_kode(src, layar=False):
    """-> [(teks, jenis)] dari sepotong kode Ren'Py/Python. `layar`: baris ada di dalam blok screen."""
    out = []
    if layar:
        m = RE_RPY_SL.match(src.strip())
        if m:
            out.append((m.group(1), "menu"))
    for pola, jenis in RE_RPY_UI:
        for m in pola.finditer(src):
            out.append((m.group(1), jenis))
    for m in re.finditer(r"\b(?:renpy\.)?display_menu\s*\(\s*\[(.*?)\]\s*[,)]", src, re.S):     # [("label", nilai), ...]
        out += [(x.group(1), "menu") for x in re.finditer(r"\(\s*(?:_\(\s*)?(" + RPY_STR + r")\s*\)?\s*,", m.group(1))]
    hasil, sudah = [], set()
    for lit, jenis in out:
        t = rpy_literal(lit)
        if t is not None and t not in sudah and rpy_layak_ui(t):
            sudah.add(t)
            hasil.append((t, jenis))
    return hasil


def rpy_ekspresi_tampil(eks):
    """Literal di ekspresi teks layar, selain pembanding, kunci, dan format angka."""
    out = []
    for a, b, v, pre, _ in gd_skrip_str(eks):
        if re.search(r"(?:==|!=|\bin|\[|\bget\()\s*$", pre) or re.match(r"\s*(?:==|!=|\]|in\b)", eks[b:]):
            continue
        if kuat_teks(KODE_RENPY.sub(" ", v)):
            out.append(v)
    return out


RE_RPY_VAR_TAMPIL = re.compile(r"^\s*(?:text|textbutton|label)\s+([A-Za-z_][\w.]*(?:\[[\"']\w+[\"']\])?)\s*(?::|$|\s[a-z_]+\s)")
RE_RPY_ULANG = re.compile(r"^\s*for\s+(\w+)\s+in\s+(?:sorted\(|enumerate\()?([A-Za-z_][\w.]*)")


def rpy_nama_tampil(baris=(), root=None):
    """Nama variabel/kunci yang ditampilkan langsung oleh layar: 'text title', 'text q["desc"]', 'for i in bag: text i'. -> himpunan nama"""
    tampil, ulang = set(), []

    def catat(x):
        m = re.fullmatch(r"([A-Za-z_][\w.]*?)(?:\[[\"'](\w+)[\"']\])?", x.strip())
        if m:
            tampil.add(m.group(2) or m.group(1).split(".")[-1])
    for b in baris:
        m = RE_RPY_VAR_TAMPIL.match(b)
        if m:
            catat(m.group(1))
        m = RE_RPY_ULANG.match(b)
        if m:
            ulang.append((m.group(1), m.group(2)))
    tumpuk, dilihat = [root] if root is not None else [], set()
    while tumpuk:
        o = tumpuk.pop()
        if isinstance(o, (list, tuple)):
            tumpuk.extend(o)
        elif isinstance(o, dict):
            tumpuk.extend(o.values())
        elif isinstance(o, _Stub) and id(o) not in dilihat:
            dilihat.add(id(o))
            d, kelas = o.__dict__, type(o).__name__
            if kelas == "SLDisplayable" and (d.get("name") in ("text", "textbutton", "label") or getattr(d.get("displayable"), "__name__", "") in RPY_SL_TEKS) and d.get("positional"):
                catat(_s(d["positional"][0]) or "")
            elif kelas == "SLFor":
                m = re.match(r"(?:sorted\(|enumerate\()?([A-Za-z_][\w.]*)", _s(d.get("expression")) or "")
                if m:
                    ulang.append((_s(d.get("variable")) or "", m.group(1)))
            tumpuk.extend(d.values())
    for v, sumber in ulang:
        if v in tampil:
            tampil.add(sumber.split(".")[-1])
    return tampil


def rpyc_kumpulkan_ui(root, nama, hasil):
    """Kumpulkan teks UI dari pohon .rpyc: kode Python (Character/notify/_()) dan teks di screen (SL2)."""
    sudah, dilihat, k = {(e.get("kind"), e["original"]) for e in hasil if e.get("kind") in RPY_JENIS_UI}, set(), 0
    tumpuk = [root]

    def tambah(t, jenis):
        nonlocal k
        if (jenis, t) in sudah or not rpy_layak_ui(t):
            return
        sudah.add((jenis, t))
        hasil.append(entri(nama, f"U{k}", t, jenis))
        k += 1
    while tumpuk:
        o = tumpuk.pop()
        if isinstance(o, (list, tuple)):
            tumpuk.extend(reversed(o))
        elif isinstance(o, dict):
            tumpuk.extend(reversed(list(o.values())))
        elif isinstance(o, (str, bytes)):
            s = _s(o)
            if s and ("(" in s):
                for t, jenis in rpy_ui_dari_kode(s):
                    tambah(t, jenis)
        elif isinstance(o, _Stub) and id(o) not in dilihat:
            dilihat.add(id(o))
            kelas, d = type(o).__name__, o.__dict__
            if kelas in ("Say", "TranslateSay"):
                continue
            if kelas in ("Show", "Scene") and isinstance(d.get("imspec"), (list, tuple)) and d["imspec"]:
                im = d["imspec"][0]                         # show text "...": gambar berisi teks
                if isinstance(im, (list, tuple)) and len(im) > 1 and _s(im[0]) == "text":
                    t = rpy_literal(_s(im[1]) or "")
                    if t is not None:
                        tambah(t, "menu")
            if kelas == "SLDisplayable":
                nm = getattr(d.get("displayable"), "__name__", "")
                pos = d.get("positional") or []
                if (nm in RPY_SL_TEKS or d.get("name") in ("text", "textbutton", "label")) and pos:
                    t = rpy_literal(_s(pos[0]) or "")
                    if t is not None:
                        tambah(t, "menu")
                    else:                                   # ("Ada tempat" if len(x) < 3 else "Penuh")
                        for x in rpy_ekspresi_tampil(_s(pos[0]) or ""):
                            tambah(x, "menu")
            tumpuk.extend(reversed(list(d.values())))


# ---------- baca .rpy (sumber teks) ----------
RPY_KATA_KUNCI = {"define", "default", "image", "show", "hide", "scene", "play", "queue", "stop", "voice", "with", "jump",
                  "call", "return", "if", "elif", "else", "while", "for", "pass", "label", "init", "python", "screen",
                  "style", "transform", "translate", "window", "pause", "nvl", "menu", "camera", "renpy", "text", "add",
                  "use", "key", "action", "textbutton", "tooltip", "layeredimage", "define"}
RPY_BLOK_LEWAT = {"init", "python", "screen", "style", "transform", "image", "translate", "layeredimage", "define",
                  "default", "camera", "show", "scene", "hide", "early"}
RE_RPY = re.compile(
    r"""^(?:(?P<who>[A-Za-z_]\w*(?:\s+(?:@\s*)?-?[A-Za-z_][\w-]*)*)\s+|(?P<whos>""" + RPY_STR + r""")\s+)?(?P<s>""" + RPY_STR + r""")"""
    r"""(?P<rest>(?:\s+(?:with\s+.+?|nointeract|if\s+.+?|id\s+\S+))?\s*(?:\(.*\))?\s*:?)\s*$""", re.S)


def _rpy_kutip_terbuka(s):
    """True bila baris berakhir di dalam string "..." / '...' (Ren'Py membolehkan string berlanjut ke baris berikutnya).
    String tiga kutip tidak dihitung."""
    if '"""' in s or "'''" in s:
        return False
    q, i, n = None, 0, len(s)
    while i < n:
        c = s[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == "#":
            break
        i += 1
    return q is not None


def rpy_baris_logis(teks, maks_gabung=40):
    """-> [(nomor_baris_awal, baris)]: baris fisik digabung selama string belum ditutup."""
    fisik, hasil, i = teks.splitlines(), [], 0
    while i < len(fisik):
        no, s, k = i + 1, fisik[i], 0
        while _rpy_kutip_terbuka(s) and i + 1 < len(fisik) and k < maks_gabung:
            i += 1
            k += 1
            s += "\n" + fisik[i]
        hasil.append((no, s))
        i += 1
    return hasil


def rpy_buka(lit):
    """Meniru cara Ren'Py membaca string: spasi beruntun jadi satu, lalu escape dibuka."""
    s = re.sub(r"\s+", " ", lit)

    def deq(m):
        c = m.group(1)
        if c[0] == "u" and len(c) > 1:
            return chr(int(c[1:], 16))
        return "\n" if c == "n" else c
    return re.sub(r"\\(u[0-9a-fA-F]{1,4}|.)", deq, s)


def rpy_ekstrak_teks(teks, nama):
    hasil, skip_indent, layar, ui_sudah = [], None, None, set()

    def tambah_ui(no, k, t, jenis):
        if (jenis, t) not in ui_sudah:
            ui_sudah.add((jenis, t))
            hasil.append(entri(nama, f"L{no}u{k}", t, jenis))
    for no, raw in rpy_baris_logis(teks):
        s = raw.expandtabs(4)
        st = s.strip()
        if not st or st.startswith("#"):
            continue
        indent = len(s) - len(s.lstrip())
        if layar is not None and indent <= layar:
            layar = None
        if re.match(r"screen\b", st) and st.endswith(":"):
            layar = indent
        for k, (t, jenis) in enumerate(rpy_ui_dari_kode(st, layar is not None and indent > layar)):
            tambah_ui(no, k, t, jenis)
        if skip_indent is not None:
            if indent > skip_indent:
                continue
            skip_indent = None
        kata = re.match(r"[A-Za-z_]\w*", st)
        kw = kata.group(0).lower() if kata else ""
        if st.endswith(":") and kw in RPY_BLOK_LEWAT:
            skip_indent = indent
            continue
        if '"""' in st or kw in RPY_KATA_KUNCI and not st.startswith(("\"", "'")):
            continue
        m = RE_RPY.match(st)
        if not m:
            continue
        who = (m.group("who") or "").strip()
        if who and who.split()[0].lower() in RPY_KATA_KUNCI:
            continue
        asli = rpy_buka(m.group("s")[1:-1])
        if not layak_teks(asli):
            continue
        pil = m.group("rest").rstrip().endswith(":")
        e = entri(nama, f"L{no}", asli, "pilihan" if pil else "dialog")
        if m.group("whos") and not pil:
            e["pembicara"] = rpy_buka(m.group("whos")[1:-1])
            if rpy_layak_ui(e["pembicara"]):
                tambah_ui(no, "n", e["pembicara"], "nama")
        else:
            e["pembicara"] = who.split()[0] if who and not pil and who.split()[0] != "extend" else ""
        hasil.append(e)
    return hasil


# ---------- teks di fungsi/variabel/layar buatan game (dikenali Asisten) ----------
def _rpy_dalam_python(baris, i):
    """Baris ke-i ada di dalam blok python/init/def/class/screen (dilihat dari indentasi induknya)."""
    ind = len(baris[i]) - len(baris[i].lstrip())
    for j in range(i - 1, -1, -1):
        b = baris[j]
        if not b.strip() or b.lstrip().startswith("#"):
            continue
        k = len(b) - len(b.lstrip())
        if k < ind:
            if re.match(r"(?:init\b.*|python\b.*|def\b.*|class\b.*|screen\b.*|style\b.*|transform\b.*)", b.lstrip()):
                return True
            ind = k
        if ind == 0:
            break
    return False


def rpy_blok_tiga(teks):
    """Dialog tiga kutip di .rpy (mode monolog): tiap paragraf = satu dialog. -> [(baris, paragraf)]"""
    out, baris = [], teks.split("\n")
    for m in re.finditer(r'(?ms)^[ \t]*(?:[A-Za-z_]\w*(?:[ \t]+[A-Za-z_][\w-]*)*[ \t]+)?("""|\'\'\')(.*?)(?<!\\)\1[ \t]*$', teks):
        awal = teks[m.start():m.start(1)].split()
        if awal and awal[0].lower() in RPY_KATA_KUNCI:
            continue
        no = teks.count("\n", 0, m.start()) + 1
        if _rpy_dalam_python(baris, no - 1):               # docstring / string kode, bukan dialog
            continue
        for p in re.split(r"\n[ \t]*\n", m.group(2)):
            p = rpy_buka(p.strip())
            if p and layak_teks(p) and p not in ("{clear}",):
                out.append((no, p))
    return out


def _rpy_wadah_kode(kode, dasar=0):
    """String di sepotong kode Python/Ren'Py -> [(kunci_wadah, nilai, baris)]. Kunci: 'panggil:fungsi',
    'arg:fungsi.nama', 'var:nama', 'kunci:nama', 'isi:nama', 'layar:perintah'."""
    out = []
    for a, b, v, pre, terbuka in gd_skrip_str(kode):
        p = pre.rstrip()
        if not v.strip() or re.search(r"(?:==|!=|\bin|\bis)\s*$", p) or \
                re.match(r"\s*(?:image|play|queue|voice|jump|call|show|scene|hide|style|transform|key|add|import|from|elif|if|while)\b", pre):
            continue
        mk = re.search(r"[\"']([A-Za-z_][\w ]*)[\"']\s*:\s*$", pre)
        ma = re.search(r"([A-Za-z_][\w.]*)\s*\((?:[^()]*,)?\s*([A-Za-z_]\w*)\s*=\s*(?:_\()?$", pre)
        mc = re.search(r"([A-Za-z_][\w.]*)\s*\((?:[^()]*,)?\s*(?:_\()?$", pre)
        mv = re.search(r"([A-Za-z_][\w.]*)\s*\+?=\s*(?:_\()?$", pre)
        ml = re.match(r"\s*(text|textbutton|label|tooltip|title|caption|use)\b", pre)
        if mk:
            k = "kunci:" + mk.group(1)
        elif ma:
            k = f"arg:{ma.group(1).split('.')[-1]}.{ma.group(2)}"
        elif mc and mc.group(1) not in ("_", "__"):
            k = "panggil:" + mc.group(1).split(".")[-1]
        elif mv:
            k = "var:" + mv.group(1).split(".")[-1]
        elif ml:
            k = "layar:" + ml.group(1)
        elif terbuka:
            k = "isi:" + terbuka.split(".")[-1]
        else:
            continue
        out.append((k, v, dasar + kode.count("\n", 0, a) + 1))
    return out


RPY_PANGGIL_LEWAT = {"print", "log", "debug", "info", "warning", "warn", "error", "exception", "write_log", "trace", "getLogger",
                     "documentation", "classify", "call_in_new_context", "register", "compile", "getattr", "setattr", "hasattr",
                     "open", "Character", "notify", "DynamicCharacter", "Image", "Jump", "Call", "Show", "Hide", "ShowMenu", "Play",
                     "Transform", "Style", "loadable", "file", "movie_cutscene", "register_channel", "input", "config"}


def _rpy_teknis(kunci):
    """Fungsi yang tulisannya tidak tampil ke pemain: catatan proses, galat, pendaftaran, dan fungsi bawaan Ren'Py."""
    nm = kunci.split(":", 1)[1].split(".")[0]
    return nm in RPY_PANGGIL_LEWAT or nm.endswith(("Error", "Exception", "Warning")) or nm.startswith("__")


def rpy_wadah_teks(teks):
    """Wadah string di .rpy, di luar baris dialog biasa. -> [(kunci, nilai, baris)]"""
    out = [x for x in _rpy_wadah_kode(teks) if not _rpy_teknis(x[0])]
    return out + [("blok:monolog", p, no) for no, p in rpy_blok_tiga(teks)]


def rpy_wadah_rpyc(root):
    """Wadah string di pohon .rpyc: semua potongan kode Python dan ekspresi layar."""
    out, dilihat, tumpuk = [], set(), [(root, 0)]
    while tumpuk:
        o, no = tumpuk.pop()
        if isinstance(o, (list, tuple)):
            tumpuk.extend((x, no) for x in reversed(o))
        elif isinstance(o, dict):
            tumpuk.extend((x, no) for x in reversed(list(o.values())))
        elif isinstance(o, (str, bytes)):
            s = _s(o)
            if s and ('"' in s or "'" in s) and ("(" in s or "=" in s or ":" in s):
                out += _rpy_wadah_kode(s, no)
        elif isinstance(o, _Stub) and id(o) not in dilihat:
            dilihat.add(id(o))
            kelas, d = type(o).__name__, o.__dict__
            if kelas in ("Say", "TranslateSay"):
                continue
            no = d.get("linenumber", no) or no
            if kelas in ("ParameterInfo", "Signature"):      # nilai bawaan parameter layar/label: screen bag(title="Tasmu")
                for pr_ in [x for x in d.get("parameters") or () if isinstance(x, (list, tuple)) and len(x) > 1]:
                    if _s(pr_[1]):
                        out += _rpy_wadah_kode(f"{_s(pr_[0])} = {_s(pr_[1])}", no)
                continue
            if kelas in ("Define", "Default") and isinstance(d.get("code"), _Stub):
                src = _s(d["code"].__dict__.get("source")) or ""
                nm = _s(d.get("varname")) or ""
                if src:
                    out += _rpy_wadah_kode(f"{nm} = {src}", no)
                    continue
            tumpuk.extend((x, no) for x in reversed(list(d.values())))
    return [x for x in out if not _rpy_teknis(x[0])]


def rpy_potong_tampil(t):
    """Potongan di antara tag {..} (config.replace_text dipanggil per potongan). Dipakai untuk menilai isi wadah."""
    if "[" in t.replace("[[", ""):
        return []
    return [x for x in re.split(r"\{[^{}\n]*\}", t) if x.strip() and HURUF.search(x)]


def rpy_pilih_wadah(semua, tampil=()):
    """semua: {kunci_wadah: [nilai]} dari seluruh skrip game. -> himpunan kunci yang isinya jelas tampil ke pemain.
    Salah ambil tidak merusak game (teks hanya ditukar saat tampil), tetapi membuang kuota terjemahan."""
    out, saudara = set(), {k.split(":", 1)[1] for k in semua if k.startswith("kunci:")}
    for k, v in semua.items():
        jk, nm = k.split(":", 1)
        if jk == "blok":
            out.add(k)
            continue
        polos = [KODE_RENPY.sub(" ", x) for x in v]
        nama = nm.split(".")[-1]
        if terima_wadah({"resep": "rpy_fungsi", "nama": nama, "nilai": polos})[0] == "ambil" or \
                jk == "kunci" and nama_benda(nama, saudara, polos):
            out.add(k)
        elif jk == "panggil" and jenis_kunci(nama) != "kode" and not re.search(r"(?i)debug|log\b|print|trace|assert|jump|call_in", nm) and \
                sum(1 for x in polos if kuat_teks(x) == 2 and re.search(r"[.!?…。！？][\"'”’)]*$", x.strip())) >= 0.4 * len(polos) and \
                all(kuat_teks(x) == 2 or not re.search(r"\s", x.strip()) for x in polos):
            out.add(k)                                      # telepon("mira", "Kalimat utuh."): argumen pendeknya hanya pengenal
        elif jk == "layar" and any(kuat_teks(x) for x in polos):
            out.add(k)
        elif jk != "panggil" and nama in tampil and sum(1 for x in polos if kuat_teks(x)) >= 0.6 * len(polos):
            out.add(k)                                      # variabel/kunci ini ditampilkan langsung oleh layar
        elif jk in ("var", "panggil", "arg", "isi", "kunci") and polos and \
                (jenis_kunci(nama) not in ("kode", "orang") or jk == "panggil" and re.match(r"(?i)(add|append|push|show|display|send|post|write)_?[a-z]", nama)) and \
                all(kuat_teks(x) == 2 and re.search(r"[.!?…。！？][\"'”’)]*$", x.strip()) for x in polos):
            out.add(k)
    return out


def rpy_tambah_wadah(hasil, nama, wadah, lokal=()):
    """Tambahkan entri untuk wadah yang dipilih (rpy_pilih_wadah atau resep asisten_rpy)."""
    mau = {f"{k}:{n}" for k, ns in (SET.get("asisten_rpy") or {}).items() for n in ns} | set(lokal)
    sudah, k = {e["original"] for e in hasil}, 0
    for kunci, v, no in wadah:
        if kunci not in mau:
            continue
        jenis = "dialog" if kunci.startswith("blok:") else "sistem"
        if v in sudah or jenis == "sistem" and not (kuat_teks(KODE_RENPY.sub(" ", v)) and rpy_layak_ui(v)):
            continue
        sudah.add(v)
        hasil.append(entri(nama, f"L{no}w{k}", v, jenis))
        k += 1


# ---------- penyusun ----------
def renpy_skrip(pr):
    """-> daftar (nama_relatif, path, jenis) skrip terbaik per file. Prioritas: rpyc lepas > rpyc dari rpa > rpy lepas > rpy dari rpa."""
    game = ci(pr.root, "game")
    ada = {}

    def tambah(rel, path, jenis, prio):
        kunci = os.path.splitext(rel.lower())[0]
        if kunci not in ada or prio < ada[kunci][0]:
            ada[kunci] = (prio, rel, path, jenis)
    arsip = []
    for r, ds, fs in os.walk(game):
        ds[:] = [d for d in ds if d.lower() not in ("tl", "saves", "cache") and not d.startswith(".")]
        for f in fs:
            full = os.path.join(r, f)
            rel = os.path.relpath(full, game).replace("\\", "/")
            low = f.lower()
            if low == RPY_LOADER or low == RPY_LOADER + "c":
                continue
            if low.endswith(".rpyc"):
                tambah(rel, full, "rpyc", 0)
            elif low.endswith(".rpy"):
                tambah(rel, full, "rpy", 2)
            elif low.endswith(".rpa"):
                arsip.append(full)
    for a in sorted(arsip):
        tujuan = os.path.join(pr.kerja, "rpa", os.path.basename(a))
        try:
            for rel in rpa_ekstrak_skrip(a, tujuan):
                p = os.path.join(tujuan, *rel.split("/"))
                tambah(rel, p, "rpyc" if rel.lower().endswith("c") else "rpy", 1 if rel.lower().endswith("c") else 3)
        except Exception as e:
            try:
                b = contoh_berkas(a)
                acak = tampak_acak(b[len(b) - 16384:] if len(b) > 32768 else b[64:])
            except OSError:
                acak = False
            catat_tak_terbaca(pr, os.path.basename(a), "terkunci" if acak and not b.startswith(b"RPA-") or "tidak dikenal" in str(e) and acak else "rusak",
                              "daftar isi arsipnya diacak pembuat game" if acak else f"arsipnya tidak utuh ({str(e)[:80]})", "skrip di dalam arsip itu")
    return sorted(((v[1], v[2], v[3]) for v in ada.values()), key=lambda x: x[0].lower())


def renpy_ekstrak(pr):
    entries, gagal, isi, semua, tampil = [], 0, [], {}, set()
    for rel, path, jenis in renpy_skrip(pr):
        nama = rel
        try:
            if jenis == "rpyc":
                data = rpyc_muat(path)
                stmts = data[1] if isinstance(data, tuple) and len(data) > 1 else data
                hasil = []
                rpyc_kumpulkan(stmts, nama, hasil, set())
                rpyc_kumpulkan_ui(stmts, nama, hasil)
                wadah = rpy_wadah_rpyc(stmts)
                tampil |= rpy_nama_tampil(root=stmts)
            else:
                sumber = _baca(path, encoding="utf-8-sig", errors="replace")
                hasil = rpy_ekstrak_teks(sumber, nama)
                wadah = rpy_wadah_teks(sumber)
                tampil |= rpy_nama_tampil(sumber.split("\n"))
        except Exception as e:
            renpy_catat_gagal(pr, rel, path, e)
            gagal += 1
            continue
        isi.append((nama, hasil, wadah))
        if SET.get("rpy_pilah_lokal", True) and not _RE_RPY_BAWAAN.search(rel):
            for k, v, _ in wadah:
                semua.setdefault(k, []).append(v)
    lokal = rpy_pilih_wadah(semua, tampil) if semua else ()
    for nama, hasil, wadah in isi:
        rpy_tambah_wadah(hasil, nama, wadah, () if _RE_RPY_BAWAAN.search(nama) else lokal)
        entries += hasil
    if gagal and not getattr(pr, "tak_terbaca", None):
        print(f"[Info] {gagal} skrip gagal dibaca. Bila game hanya berisi .rpyc yang tidak terbaca, "
              f"dekompilasi dulu dengan unrpyc lalu ekstrak lagi.")
    return entries


def renpy_catat_gagal(pr, rel, path, ex):
    """Skrip yang tidak bisa dibaca: terkunci (isinya diacak pembuat game), rusak/terpotong, atau format baru."""
    try:
        b = contoh_berkas(path)
    except OSError:
        b = b""
    jenis, ket = nilai_tak_dikenal(b[:64], b)
    if b[:10] == b"RENPY RPC2":
        # kepalanya resmi tetapi isinya bukan zlib/pickle Ren'Py: diacak; zlib yang putus di tengah: rusak
        slot = struct.unpack("<III", b[10:22]) if len(b) > 22 else (0, 0, 0)
        rusak = (isinstance(ex, zlib.error) and "incomplete" in str(ex) or isinstance(ex, (struct.error, EOFError))) and slot[0] == 1 and slot[1] < 4096
        jenis, ket = ("rusak", "isinya terpotong") if rusak else ("terkunci", "isi skripnya diacak pembuat game")
    elif jenis in ("lain", "teks", "kosong", "media"):
        jenis, ket = ("rusak", ket) if jenis == "kosong" else ("baru", f"bukan .rpyc yang dikenal ({ex.__class__.__name__})")
    catat_tak_terbaca(pr, rel, jenis, ket, "dialog di skrip itu")


def renpy_inject(pr, entries, lap):
    game = ci(pr.root, "game")
    peta, peta_ui = {}, {}
    for e in entries:
        tl = terjemahan_valid(e, KODE_RENPY, lap)
        if tl is None:
            continue
        (peta_ui if e.get("kind") in RPY_JENIS_UI else peta).setdefault(e["original"], tl)
        lap.dipakai += 1
    if not peta and not peta_ui:
        return 0
    f_json, f_ui, f_rpy = os.path.join(game, RPY_DATA), os.path.join(game, RPY_DATA_UI), os.path.join(game, RPY_LOADER)
    simpan_json(f_json, peta, rapat=True)
    pr.catat_baru(f_json)
    if peta_ui:
        simpan_json(f_ui, peta_ui, rapat=True)
        pr.catat_baru(f_ui)
    elif os.path.exists(f_ui):
        os.remove(f_ui)      # sisa inject lama
    with open(f_rpy, "w", encoding="utf-8") as f:
        f.write(RPY_LOADER_ISI)
    pr.catat_baru(f_rpy)
    stale = f_rpy + "c"
    if os.path.exists(stale):
        os.remove(stale)     # paksa Ren'Py mengompilasi ulang loader
    print(f"  Ditulis: game/{RPY_LOADER}, game/{RPY_DATA} ({len(peta)} dialog unik)"
          + (f" dan game/{RPY_DATA_UI} ({len(peta_ui)} teks UI)" if peta_ui else "") + ". Skrip game tidak diubah.")
    return 3 if peta_ui else 2


# ---------- loader .rpyc untuk APK ----------
# Ren'Py di Android hanya memuat skrip .rpyc dari dalam APK: .rpy yang ada di assets dilewati (tidak dikompilasi),
# sama seperti .rpy di dalam arsip .rpa. Loader terjemahan (.rpy) yang ikut dikemas jadi tidak pernah jalan.
# Karena itu saat Kemas APK loader "dikompilasi" sendiri jadi .rpyc: bentuk node (Init + Python + PyCode) dan
# data versinya disalin dari .rpyc milik game itu sendiri, jadi cocok dengan versi Ren'Py game tersebut.
class _RekStub(_Stub):
    """_Stub yang juga menyimpan state mentah (untuk ditiru saat membuat .rpyc baru)."""

    def __setstate__(self, st):
        self.__dict__["_rek_st"] = st
        _Stub.__setstate__(self, st)


class _DaftarRek(list):
    """RevertableList di .rpyc."""


class _UnpickleRek(_UnpickleRenpy):
    _cache = {}
    _pyexpr_teks = False

    def find_class(self, module, name):
        n = name.decode("latin1") if isinstance(name, bytes) else name
        if n == "RevertableDict":                       # Ren'Py yang menyimpan data berkasnya dengan dict/list miliknya sendiri
            return _DictPickle
        if n == "RevertableList":
            return _DaftarRek
        return _UnpickleRenpy.find_class(self, module, name)

    def _stub(self, module, name):
        k = (module, name)
        if k not in self._cache:
            self._cache[k] = type(name, (_RekStub,), {"__module__": module, "_rpyc_global": (module, name)})
        return self._cache[k]


def _rpyc_muat_rek(path):
    raw = _baca(path, "rb")
    if raw[:10] == b"RENPY RPC2":
        pos, slot_data = 10, {}
        while True:
            slot, start, panjang = struct.unpack("<III", raw[pos:pos + 12])
            pos += 12
            if slot == 0:
                break
            slot_data[slot] = raw[start:start + panjang]
        raw = slot_data[1]
    return _UnpickleRek(io.BytesIO(zlib.decompress(raw)), encoding="bytes").load()


class _KeluarRpyc(object):
    """Objek tiruan yang dipickle persis seperti node Ren'Py: NEWOBJ kelas modul.nama lalu BUILD state."""

    def __reduce_ex__(self, proto):
        return (copyreg.__newobj__, (type(self),), self._st)


class _PicklerRpyc(pickle._Pickler):
    def save_global(self, obj, name=None):
        info = getattr(obj, "_rpyc_global", None) if isinstance(obj, type) else None
        if info:
            self.write(pickle.GLOBAL + (info[0] + "\n" + info[1] + "\n").encode("utf-8"))
            self.memoize(obj)
            return
        return pickle._Pickler.save_global(self, obj, name)


def _kelas_keluar(stub):
    mod, nama = type(stub)._rpyc_global
    return type(nama, (_KeluarRpyc,), {"_rpyc_global": (mod, nama)})


def _cari_templat_rpyc(root):
    """-> (node Init, node Python, PyCode) pertama di pohon .rpyc, atau None untuk yang tidak ada."""
    init = py = None
    tumpuk, dilihat = [root], set()
    while tumpuk and not (init and py):
        o = tumpuk.pop()
        if isinstance(o, (list, tuple)):
            tumpuk.extend(reversed(o))
        elif isinstance(o, dict):
            tumpuk.extend(reversed(list(o.values())))
        elif isinstance(o, _RekStub) and id(o) not in dilihat:
            dilihat.add(id(o))
            kelas, d = type(o).__name__, o.__dict__
            mod = type(o)._rpyc_global[0]
            if mod == "renpy.ast" and "_rek_st" in d:
                if kelas == "Init" and init is None and isinstance(d.get("block"), list):
                    init = o
                elif kelas == "Python" and py is None and isinstance(d.get("code"), _RekStub) \
                        and isinstance(d["code"].__dict__.get("_rek_st"), tuple) and len(d["code"]._rek_st) >= 4:
                    py = o
            tumpuk.extend(reversed(list(d.values())))
    return init, py


def _hash32(s):
    """hash32 Ren'Py (FNV-1a 32-bit per code point): kunci cache bytecode PyCode di Ren'Py 8 baru."""
    rv = 0x811c9dc5
    for c in s:
        rv = ((rv ^ ord(c)) * 0x01000193) & 0xFFFFFFFF
    return rv


def _ganti_state(st, ganti, diri, wajib=()):
    """Salin state node (dict atau tuple berisi dict) dengan nilai kunci tertentu diganti. Kunci bytes (Ren'Py 7)
    tetap bytes. Objek lain di state (node tetangga dsb.) dikosongkan agar tidak ikut terbawa. Kunci di `wajib`
    ditambahkan bila tidak ada di contoh (Ren'Py 8 tidak menyimpan nilai bawaan, mis. priority 0)."""
    def satu(d):
        baru = {}
        pakai_bytes = bool(d) and all(isinstance(k, bytes) for k in d)
        ada = {(k.decode("latin1") if isinstance(k, bytes) else k) for k in d}
        for kk in wajib:
            if kk not in ada:
                baru[kk.encode("latin1") if pakai_bytes else kk] = ganti[kk]
        for k, v in d.items():
            kk = k.decode("latin1") if isinstance(k, bytes) else k
            if kk in ganti:
                v = ganti[kk]
            elif kk == "statement_start":
                v = diri
            elif isinstance(v, _Stub) or (isinstance(v, (list, tuple, dict)) and kk not in ("name",)):
                v = None if not isinstance(v, (list, tuple, dict)) else ({} if isinstance(v, dict) else [] if isinstance(v, list) else ())
            baru[k] = v
        return baru
    if isinstance(st, dict):
        return satu(st)
    if isinstance(st, tuple) and any(isinstance(x, dict) for x in st):
        return tuple(satu(x) if isinstance(x, dict) else x for x in st)
    raise ValueError("bentuk state node tidak dikenal")


def _seperti(contoh, teks):
    """Teks dengan jenis yang sama dengan contoh (bytes untuk Ren'Py 7 lama, str untuk lainnya)."""
    return teks.encode("utf-8") if isinstance(contoh, bytes) else teks


def renpy_buat_rpyc(templat_rpyc, sumber_rpy, nama_rpy, prioritas=-999):
    """Buat isi .rpyc berisi `init <prioritas> python:` + kode Python dari sumber_rpy (teks .rpy yang hanya berisi
    satu blok init python). Bentuk node & data versi ditiru dari templat_rpyc (salah satu .rpyc game). -> bytes"""
    data = _rpyc_muat_rek(templat_rpyc)
    if not (isinstance(data, tuple) and len(data) >= 2 and isinstance(data[0], dict)):
        raise ValueError("format .rpyc game tidak dikenal")
    t_init, t_py = _cari_templat_rpyc(data[1])
    if t_init is None or t_py is None:
        raise ValueError("tidak ada blok 'init python' di skrip game untuk dijadikan contoh")
    kepala = "init %d python:\n" % prioritas
    if kepala not in sumber_rpy:
        kepala = sumber_rpy.split("\n", 1)[0] + "\n"
    kode = textwrap.dedent(sumber_rpy.split(kepala, 1)[1])
    baris_kode = sumber_rpy.split(kepala, 1)[0].count("\n") + 2
    contoh_fn = t_init.__dict__.get("filename") or t_py.__dict__.get("filename") or "game/x.rpy"
    fn = _seperti(contoh_fn, "game/" + nama_rpy)
    stamp = int(time.time())

    pc_st = list(t_py.__dict__["code"]._rek_st)
    lok = pc_st[2] if isinstance(pc_st[2], tuple) and len(pc_st[2]) >= 2 else (contoh_fn, 1)
    pc_st[1] = kode
    pc_st[2] = (_seperti(lok[0], "game/" + nama_rpy), baris_kode) + tuple(lok[2:])
    if len(pc_st) >= 6:
        pc_st[5] = _hash32(kode)       # hashcode milik contoh -> Ren'Py bisa memakai bytecode kode contoh (salah)
    if len(pc_st) >= 7:
        pc_st[6] = 0                   # col_offset
    pc = _kelas_keluar(t_py.__dict__["code"])()
    pc._st = tuple(pc_st)

    nama_contoh = t_py.__dict__.get("name")

    def nama_node(n):
        if isinstance(nama_contoh, tuple) and nama_contoh:
            return (fn, stamp, n)
        return _seperti(contoh_fn, "%s_%d_%d" % (os.path.splitext(nama_rpy)[0], stamp, n))

    py = _kelas_keluar(t_py)()
    py._st = _ganti_state(t_py._rek_st, {"code": pc, "filename": fn, "linenumber": baris_kode - 1,
                                         "name": nama_node(2), "next": None}, py,
                          wajib=("code", "filename", "name"))
    ini = _kelas_keluar(t_init)()
    ini._st = _ganti_state(t_init._rek_st, {"block": [py], "priority": prioritas, "filename": fn,
                                            "linenumber": baris_kode - 1, "name": nama_node(1), "next": None}, ini,
                           wajib=("block", "priority", "filename", "name"))
    # Data file: hanya versi & kunci. Isi lain milik file contoh (galat parse tertunda, daftar ekspresi) tidak boleh
    # ikut: Ren'Py mengompilasi ekspresi itu saat memuat skrip ini, dan bentuk tiruannya membuat game tertutup paksa.
    data_baru = {k: v for k, v in data[0].items() if (k.decode("latin1") if isinstance(k, bytes) else k) in ("version", "key")}
    if not any((k.decode("latin1") if isinstance(k, bytes) else k) == "version" for k in data_baru):
        raise ValueError("versi skrip tidak ada di .rpyc game")
    buf = io.BytesIO()
    _PicklerRpyc(buf, 2).dump((data_baru, [ini]))
    isi = zlib.compress(buf.getvalue(), 9)
    kepala_rpc = b"RENPY RPC2" + struct.pack("<III", 1, 10 + 24, len(isi)) + struct.pack("<III", 0, 0, 0)
    return kepala_rpc + isi + hashlib.md5(sumber_rpy.encode("utf-8")).digest()


def renpy_loader_rpyc_apk(pr, ubah):
    """Kemas APK Ren'Py: tambahkan tl_indonesia_loader.rpyc di samping loader .rpy (lihat catatan di atas).
    -> True bila tidak perlu atau berhasil, False bila gagal (APK tanpa loader .rpyc tidak akan menampilkan terjemahan)."""
    rel_rpy = next((r for r in ubah if r.rsplit("/", 1)[-1].lower() == RPY_LOADER), None)
    if rel_rpy is None:
        return True
    sumber = _baca(ubah[rel_rpy], encoding="utf-8")
    galat = []
    for rel, path, jenis in renpy_skrip(pr):
        if jenis != "rpyc":
            continue
        try:
            isi = renpy_buat_rpyc(path, sumber, RPY_LOADER)
        except Exception as e:
            galat.append(f"{rel}: {e}")
            continue
        out = os.path.join(pr.kerja, "_rpyc_apk", RPY_LOADER + "c")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as f:
            f.write(isi)
        ubah[rel_rpy + "c"] = out
        print(f"  Ren'Py di Android hanya menjalankan skrip .rpyc: loader terjemahan dikompilasi jadi "
              f"{RPY_LOADER}c (meniru format {rel}).")
        return True
    print("  [!] Loader terjemahan Ren'Py tidak bisa dikompilasi jadi .rpyc, padahal Ren'Py di Android tidak "
          "menjalankan file .rpy. APK tidak dibuat karena terjemahannya tidak akan tampil.")
    for g in galat[:3]:
        print("      " + g[:200])
    return False


def renpy_menu_apk(pr, ubah, opsi=None):
    """Kemas APK Ren'Py: tambahkan menu NgertiGame (Buka galeri) sebagai ngerti_menu.rpyc di folder game/.
    Ditanya sekali (bawaan ya). Gagal dikompilasi = APK tetap dibuat tanpa menu."""
    opsi = opsi or {}
    pasang = opsi.get("menu_renpy")
    if pasang is None:
        pasang = tanya("Pasang menu NgertiGame (Buka galeri) di APK? (y/n)", "y").lower().startswith("y")
    if not pasang:
        return False
    contoh = [(rel, path) for rel, path, jenis in renpy_skrip(pr) if jenis == "rpyc"]
    isi, ket = renpy_menu_rpyc(contoh)
    if isi is None:
        print(f"  [!] Menu NgertiGame tidak bisa dikompilasi ({ket[:200]}); APK dibuat tanpa menu.")
        return False
    game = ci(pr.root, "game")
    rel_game = os.path.relpath(game, pr.folder).replace(os.sep, "/")
    out = os.path.join(pr.kerja, "_rpyc_apk", RPY_MENU + "c")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as f:
        f.write(isi)
    ubah[rel_game + "/" + RPY_MENU + "c"] = out
    print(f"  Menu NgertiGame dipasang: tombol ≡ di pojok layar, isi Buka galeri (format {ket}).")
    return True
