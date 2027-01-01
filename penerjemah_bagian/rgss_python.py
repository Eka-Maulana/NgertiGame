# Bagian dari penerjemah.py (rgss_python). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# RPG MAKER XP / VX / VX ACE TANPA RUBY
# ==========================================================
# Padanan Python dari skrip Ruby di rpgm_xp_vx_ace.py (RUBY_HELPER, RUBY_VERIFIKASI, RUBY_CAKUPAN, RUBY_RUJUKAN),
# di atas pembaca/penulis Marshal 4.8 di save_helper.py. Dipakai bila Ruby tidak ada (aplikasi Android selalu)
# atau bila Pengaturan "rgss_mesin" = "python". Hasil (path, teks asli, file keluaran) dibuat sama dengan versi Ruby,
# jadi proyek lama tetap cocok. Bagian file yang tidak disentuh ditulis ulang persis seperti aslinya.
import codecs as _rg_codecs

RG_ATTR = ("@name", "@nickname", "@description", "@profile", "@message1", "@message2", "@message3", "@message4",
           "@game_title", "@currency_unit", "@display_name")
RG_KONTEN = ("@terms", "@words", "@elements", "@skill_types", "@weapon_types", "@armor_types", "@equip_types",
             "@basic", "@params", "@etypes", "@commands")
RG_SKIP_NAMA = ("RPG::Event", "RPG::Troop", "RPG::CommonEvent", "RPG::Tileset", "RPG::Animation", "RPG::MapInfo")
RG_NAMA_OK = ("RPG::Actor", "RPG::Class", "RPG::Skill", "RPG::Item", "RPG::Weapon", "RPG::Armor", "RPG::Enemy",
              "RPG::State")
RG_JP = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
RG_SPASI = " \t\n\v\f\r\0"                       # String#strip Ruby (tidak membuang spasi Jepang U+3000)
RG_LITERAL = re.compile(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'')


def _rg_tanya(e):
    return "?", e.end


_rg_codecs.register_error("rg_tanya", _rg_tanya)


def rgss_muat(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"\x04\x08":
        raise ValueError("bukan file Marshal 4.8")
    return _MarshalBaca(data, 2).baca()


def rgss_tulis(path, obj):
    w = _MarshalTulis()
    w.tulis(obj)
    with open(path, "wb") as f:
        f.write(b"\x04\x08" + bytes(w.out))


def _rg_enc(s):
    """Nama encoding string Ruby menurut ivar-nya: utf-8, us-ascii, binary, atau nama lain (mis. Shift_JIS)."""
    for k, v in (s.ivar or {}).items():
        if k == "E":
            return "utf-8" if v is True else "us-ascii"
        if k == "encoding":
            return v.b.decode("ascii", "replace") if isinstance(v, RStr) else str(v)
    return "binary"


def _rg_codec(nama):
    n = nama.lower()
    n = {"windows-31j": "cp932", "sjis": "shift_jis", "ascii-8bit": "latin-1"}.get(n, n)
    try:
        _rg_codecs.lookup(n)
        return n
    except LookupError:
        return "utf-8"


def rg_utf8(s):
    """ke_utf8 versi Python: teks str dari string Ruby (RStr)."""
    if not isinstance(s, RStr):
        return "" if s is None else str(s)
    enc, b = _rg_enc(s), s.b
    if enc in ("utf-8", "us-ascii", "binary"):
        try:
            return b.decode("utf-8")
        except UnicodeDecodeError:
            pass
        try:
            return b.decode("shift_jis")
        except UnicodeDecodeError:
            return b.decode("utf-8", "rg_tanya")
    return b.decode(_rg_codec(enc), "rg_tanya")


def _rg_polos(tl, codec):
    """Huruf beraksen yang tidak ada di enkoding game ditulis polos (é -> e), bukan jadi tanda tanya."""
    import unicodedata
    out = []
    for c in tl:
        try:
            c.encode(codec)
        except UnicodeEncodeError:
            d = "".join(x for x in unicodedata.normalize("NFD", c) if x.isascii())
            c = d or c
        out.append(c)
    return "".join(out)


def rg_dari_asli(asli, tl):
    """String Ruby baru berisi tl dengan encoding seperti string asli."""
    if not isinstance(asli, RStr):
        return tl
    enc = _rg_enc(asli)
    if enc == "utf-8":
        return RStr(tl.encode("utf-8"), {RSym("E"): True})
    if enc in ("us-ascii", "binary"):
        try:
            asli.b.decode("utf-8")
            return RStr(tl.encode("utf-8"))
        except UnicodeDecodeError:
            return RStr(_rg_polos(tl, "shift_jis").encode("shift_jis", "replace"))
    return RStr(_rg_polos(tl, _rg_codec(enc)).encode(_rg_codec(enc), "replace"), {RSym("encoding"): RStr(enc.encode("ascii", "replace"))})


def _rg_ke_teks(x):
    """to_s Ruby untuk kunci hash / nilai di label."""
    if isinstance(x, RStr):
        return rg_utf8(x)
    if x is None:
        return ""
    if x is True or x is False:
        return "true" if x else "false"
    return str(x)


def rg_cmd(c):
    return isinstance(c, RObj) and "@code" in c.ivar


def _rg_iv(o):
    """Instance variable objek Ruby (Struct tidak punya ivar, sama seperti di Ruby)."""
    return [] if getattr(o, "struct", False) else list(o.ivar.keys())


def _rg_salin(o):
    w = _MarshalTulis()
    w.tulis(o)
    return _MarshalBaca(bytes(w.out), 0).baca()


class RgPekerja:
    def __init__(self, mode, tl, xp, maks, ekstra=False, hanya_nama=False):
        self.mode, self.tl, self.xp, self.maks = mode, tl or {}, xp, maks
        self.ekstra, self.hanya_nama = ekstra, hanya_nama
        self.keluar, self.dipakai, self.seen, self.label, self.wajah = [], 0, set(), None, False

    @staticmethod
    def layak(s):
        t = s.strip(RG_SPASI)
        if not t or re.fullmatch(r"[0-9]+", t):
            return False
        return not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", t)   # data biner (Table dsb), bukan teks

    def teks(self, path, asli):
        """Ekstrak: catat, kembalikan None. Inject: string pengganti (encoding seperti asli) atau None."""
        s = asli if isinstance(asli, str) else rg_utf8(asli)
        if not self.layak(s):
            return None
        if self.mode == "ekstrak":
            h = {"path": path, "original": s}
            if self.label:
                h["grup"] = self.label
            self.keluar.append(h)
            return None
        v = self.tl.get(path)
        if not v or v[0] != s or not str(v[1] if v[1] is not None else "").strip(RG_SPASI):
            return None
        self.dipakai += 1
        return rg_dari_asli(asli, str(v[1]))

    def teks_grup(self, path, mentah):
        s = "\n".join(rg_utf8(x) for x in mentah)
        if not self.layak(s):
            return None
        if self.mode == "ekstrak":
            h = {"path": path, "original": s}
            if self.wajah:
                h["wajah"] = 1
            if self.label:
                h["grup"] = self.label
            self.keluar.append(h)
            return None
        v = self.tl.get(path)
        if not v or v[0] != s or not str(v[1] if v[1] is not None else "").strip(RG_SPASI):
            return None
        self.dipakai += 1
        return str(v[1])

    def walk(self, obj, path, tm):
        if not isinstance(obj, (list, RHash, RObj)) or id(obj) in self.seen:
            return
        self.seen.add(id(obj))
        if isinstance(obj, list):
            awal = next((x for x in obj if x is not None), None)
            if rg_cmd(awal):
                self.proses_list(obj, path)
                return
            for i, x in enumerate(obj):
                if isinstance(x, RStr):
                    if tm:
                        r = self.teks(f"{path}/{i}", x)
                        if r is not None:
                            obj[i] = r
                else:
                    self.walk(x, f"{path}/{i}", tm)
            return
        if isinstance(obj, RHash):
            for k in list(obj.keys()):
                x = obj[k]
                p = f"{path}/{_rg_ke_teks(k.v)}"
                if isinstance(x, RStr):
                    if tm:
                        r = self.teks(p, x)
                        if r is not None:
                            obj[k] = r
                else:
                    self.walk(x, p, tm)
            return
        lama_label, cn = self.label, str(obj.kelas)
        jenis = {"RPG::Event": "Event ", "RPG::CommonEvent": "Event umum #", "RPG::Troop": "Troop #"}.get(cn)
        if jenis:
            self.label = f"{jenis}{_rg_ke_teks(obj.ivar.get('@id'))} '{_rg_ke_teks(obj.ivar.get('@name'))}'"
        for iv in _rg_iv(obj):
            v, n = obj.ivar[iv], str(iv)
            ok_nama = not (n == "@name" and (cn in RG_SKIP_NAMA or cn not in RG_NAMA_OK))
            tm2 = tm or (n in RG_ATTR and ok_nama) or n in RG_KONTEN
            if self.hanya_nama:
                tm2 = n == "@name" and cn in RG_NAMA_OK
            if n == "@note" and isinstance(v, RStr) and SET.get("asisten_note_tag") and not self.hanya_nama:
                self.notetag(obj, iv, v, f"{path}/@note")
            elif isinstance(v, RStr):
                if tm2:
                    r = self.teks(f"{path}/{n}", v)
                    if r is not None:
                        obj.ivar[iv] = r
            else:
                self.walk(v, f"{path}/{n}", tm2)
        self.label = lama_label

    def notetag(self, obj, iv, v, path):
        """Isi notetag yang dikenali Asisten sebagai kalimat tampil (<Lore: ...>)."""
        note = rg_utf8(v)
        ganti = []
        for tag in SET.get("asisten_note_tag") or ():
            for k, (a, b, isi) in enumerate(_note_cocok(note, tag)):
                if isi.strip():
                    r = self.teks(f"{path}{NOTE_SEP}{tag}{NOTE_SEP}{k}", isi)
                    if r is not None:
                        r = r if "\n" in isi else r.replace("\n", " ")
                        ganti.append((a, b, r.replace("<", "＜").replace(">", "＞")))
        for a, b, r in sorted(ganti, reverse=True):
            note = note[:a] + r + note[b:]
        if ganti:
            obj.ivar[iv] = rg_dari_asli(v, note)

    def skrip_ganti(self, path, kode_teks):
        """Literal string ber-Jepang di teks skrip (command 355/655). Pengganti dihitung per literal."""
        k = -1

        def ganti(m):
            nonlocal k
            dq = m.group(1) is not None
            isi = m.group(1) if dq else m.group(2)
            if not RG_JP.search(isi):
                return m.group(0)
            k += 1
            aman = bool(re.search(r"\$game_message\.(?:texts|choices)\.push[ \t\r\n\f\v]*\([ \t\r\n\f\v]*\Z",
                                  m.string[:m.start()]))
            r = self.teks(f"{path}/{'script_aman' if aman else 'script'}/{k}", isi)
            if r is None:
                return m.group(0)
            r = r.replace("\n", " ").replace("\r", "")
            if dq:
                return '"' + re.sub(r'(?<!\\)"', r'\\"', r) + '"'
            return "'" + re.sub(r"(?<!\\)'", r"\\'", r) + "'"
        return RG_LITERAL.sub(ganti, kode_teks)

    @staticmethod
    def baru_cmd(contoh, kd, parameters):
        return RObj(contoh.kelas, {RSym("@code"): kd, RSym("@indent"): contoh.ivar.get("@indent"),
                                   RSym("@parameters"): parameters})

    def _badan(self, lst, j, kode):
        body = []
        while j < len(lst) and rg_cmd(lst[j]) and lst[j].ivar.get("@code") == kode:
            body.append(lst[j])
            j += 1
        return body, j

    def proses_list(self, lst, path):
        baru, i, n = [], 0, len(lst)

        def par(c):
            p = c.ivar.get("@parameters")
            return p if isinstance(p, list) else []

        def p0(c):
            p = par(c)
            return p[0] if p else None

        def set0(c, nilai):
            p = c.ivar.get("@parameters")
            if isinstance(p, list) and p:
                p[0] = nilai

        while i < n:
            c = lst[i]
            if not rg_cmd(c):
                baru.append(c)
                i += 1
                continue
            kd, p = c.ivar.get("@code"), par(c)
            if kd == 101:
                body, j = self._badan(lst, i + 1, 401)
                mentah = []
                if self.xp and p and isinstance(p[0], RStr):
                    mentah.append(p[0])
                mentah += [p0(b) for b in body if isinstance(p0(b), RStr)]
                if not mentah:
                    baru.append(c)
                    baru += body
                else:
                    self.wajah = (not self.xp and bool(p) and isinstance(p[0], RStr) and bool(p[0].b))
                    tl = self.teks_grup(f"{path}/{i}/dialogue", mentah)
                    self.wajah = False
                    if tl is None:
                        baru.append(c)
                        baru += body
                    else:
                        baris = tl.split("\n")
                        kotak = [baris[x:x + self.maks] for x in range(0, len(baris), self.maks)] \
                            if self.maks > 0 and len(baris) > self.maks else [baris]
                        ref = mentah[0]
                        for k, ck in enumerate(kotak):
                            h = c if k == 0 else _rg_salin(c)
                            if self.xp:
                                set0(h, rg_dari_asli(ref, ck[0]))
                                isi = ck[1:]
                            else:
                                isi = ck
                            baru.append(h)
                            baru += [self.baru_cmd(c, 401, [rg_dari_asli(ref, b)]) for b in isi]
                i = j
                continue
            if self.ekstra and kd == 108 and p and isinstance(p[0], RStr):
                body, j = self._badan(lst, i + 1, 408)
                mentah = [p[0]] + [p0(b) for b in body if isinstance(p0(b), RStr)]
                gabung = "\n".join(rg_utf8(x) for x in mentah)
                tl = None
                if RG_JP.search(gabung) and not re.fullmatch(r"[ \t\r\n\f\v]*<[^>]*>[ \t\r\n\f\v]*", gabung):
                    tl = self.teks_grup(f"{path}/{i}/comment", mentah)
                if tl is None:
                    baru.append(c)
                    baru += body
                else:
                    baris = tl.split("\n")
                    if baris[0] != rg_utf8(mentah[0]):       # penanda yang dibaca skrip: byte aslinya tidak disentuh
                        set0(c, rg_dari_asli(mentah[0], baris[0]))
                    baru.append(c)
                    baru += [self.baru_cmd(c, 408, [rg_dari_asli(mentah[0], b)]) for b in baris[1:]]
                i = j
                continue
            if self.ekstra and kd == 355 and p and isinstance(p[0], RStr):
                body, j = self._badan(lst, i + 1, 655)
                semua = [rg_utf8(p[0])] + [rg_utf8(p0(b)) if isinstance(p0(b), RStr) else _rg_ke_teks(p0(b))
                                           for b in body]
                gabung = "\n".join(semua)
                if RG_JP.search(gabung):
                    baru_teks = self.skrip_ganti(f"{path}/{i}", gabung)
                    if baru_teks != gabung:
                        bl = baru_teks.split("\n")
                        ref = p[0]
                        set0(c, rg_dari_asli(ref, bl[0]))
                        baru.append(c)
                        baru += [self.baru_cmd(c, 655, [rg_dari_asli(ref, b)]) for b in bl[1:]]
                        i = j
                        continue
                baru.append(c)
                baru += body
                i = j
                continue
            if kd == 105:
                body, j = self._badan(lst, i + 1, 405)
                mentah = [p0(b) for b in body if isinstance(p0(b), RStr)]
                tl = self.teks_grup(f"{path}/{i}/scroll", mentah) if mentah else None
                baru.append(c)
                if tl is None:
                    baru += body
                else:
                    baru += [self.baru_cmd(c, 405, [rg_dari_asli(mentah[0], b)]) for b in tl.split("\n")]
                i = j
                continue
            if kd == 102 and p and isinstance(p[0], list):
                for k, x in enumerate(p[0]):
                    if isinstance(x, RStr):
                        r = self.teks(f"{path}/{i}/choices/{k}", x)
                        if r is not None:
                            p[0][k] = r
            elif kd in (320, 324) and len(p) > 1 and isinstance(p[1], RStr):
                r = self.teks(f"{path}/{i}/name", p[1])
                if r is not None:
                    p[1] = r
            elif kd == 325 and len(p) > 1 and isinstance(p[1], RStr):
                r = self.teks(f"{path}/{i}/profile", p[1])
                if r is not None:
                    p[1] = r
            baru.append(c)
            i += 1
        if self.mode == "inject":
            lst[:] = baru


def rgss_jalankan_python(spec):
    """Sama dengan RUBY_HELPER: spec {"mode","xp","maks","jobs","ekstra"} -> {"entries","errors","dipakai"}."""
    hasil = {"entries": [], "errors": [], "dipakai": 0}
    for job in spec["jobs"]:
        try:
            data = rgss_muat(job["src"])
            w = RgPekerja(spec["mode"], job.get("tl"), bool(spec.get("xp")), int(spec.get("maks") or 0),
                          ekstra=bool(spec.get("ekstra")), hanya_nama=bool(job.get("nama_saja")))
            w.walk(data, "", False)
            if spec["mode"] == "ekstrak":
                nama = os.path.basename(job["src"])
                hasil["entries"] += [dict(e, file=nama) for e in w.keluar]
            else:
                rgss_tulis(job["dst"], data)
                hasil["dipakai"] += w.dipakai
        except Exception as ex:
            hasil["errors"].append(f"{os.path.basename(job['src'])}: {ex.__class__.__name__}: {str(ex)[:120]}")
    return hasil


# ---------- verifikasi setelah Inject (padanan RUBY_VERIFIKASI) ----------
RG_LEWAT_VERIF = (101, 401, 405, 408, 655)


def _rg_jenis(x):
    if isinstance(x, RStr):
        return "str"
    if x is True or x is False:
        return x
    if isinstance(x, RSym):
        return "sym"
    if isinstance(x, int):
        return "int"
    if isinstance(x, float):
        return "float"
    if isinstance(x, RObj):
        return "obj", str(x.kelas)
    if isinstance(x, RRaw):
        return "raw", x.tipe, str(x.kelas)
    return type(x).__name__


def rgss_sama(a, b, d=0):
    """Sama kecuali isi teks; daftar perintah event boleh beda pada perintah teks (kotak dipecah ulang)."""
    if isinstance(a, RStr) and isinstance(b, RStr):
        return True
    if _rg_jenis(a) != _rg_jenis(b):
        return False
    if d > 200:
        return True
    if isinstance(a, RRaw):
        if a.tipe in "UeC":
            return rgss_sama(a.data, b.data, d + 1)
        return a.data == b.data                     # Table/Color/Tone/Rect: isi biner harus sama persis
    if isinstance(a, list):
        if rg_cmd(next((x for x in a if x is not None), None)) or rg_cmd(next((x for x in b if x is not None), None)):
            a = [x for x in a if not (rg_cmd(x) and x.ivar.get("@code") in RG_LEWAT_VERIF)]
            b = [x for x in b if not (rg_cmd(x) and x.ivar.get("@code") in RG_LEWAT_VERIF)]
        return len(a) == len(b) and all(rgss_sama(x, y, d + 1) for x, y in zip(a, b))
    if isinstance(a, RHash):
        ka, kb = [_rg_ke_kunci(k.v) for k in a], [_rg_ke_kunci(k.v) for k in b]
        return ka == kb and all(rgss_sama(a[k1], b[k2], d + 1) for k1, k2 in zip(a, b))
    if isinstance(a, RObj):
        ia, ib = sorted(map(str, _rg_iv(a))), sorted(map(str, _rg_iv(b)))
        return ia == ib and all(rgss_sama(a.ivar[RSym(k)], b.ivar[RSym(k)], d + 1) for k in ia)
    return a == b


def _rg_ke_kunci(v):
    return ("s", v.b) if isinstance(v, RStr) else (type(v).__name__, v) if isinstance(v, (int, float, str, bool)) \
        or v is None else ("o", id(v))


def rgss_verifikasi_python(pasangan):
    buruk = []
    for asli, baru, rel in pasangan:
        try:
            if not rgss_sama(rgss_muat(asli), rgss_muat(baru)):
                buruk.append([rel, "struktur data berbeda dari asli"])
        except Exception as ex:
            buruk.append([rel, f"tidak bisa dibaca ulang ({ex.__class__.__name__})"])
    return buruk


# ---------- cek cakupan (padanan RUBY_CAKUPAN) ----------
RG_LEWAT_CMD = (402, 403, 231, 241, 245, 249, 250, 261, 322, 323)
RG_ALPHA = re.compile(r"[^\W\d_]")


def _rg_kumpul(obj, path, out, seen, d=0):
    if d > 80 or obj is None or obj is True or obj is False or isinstance(obj, (int, float, RSym, RRaw)):
        return
    if isinstance(obj, RStr):
        s = rg_utf8(obj)
        if RG_ALPHA.search(s):
            out.append([path, s])
        return
    if id(obj) in seen:
        return
    seen.add(id(obj))
    if isinstance(obj, RObj):
        cn = str(obj.kelas)
        if re.fullmatch(r"RPG::(BGM|BGS|ME|SE|AudioFile|MoveRoute|MoveCommand)", cn):
            return
        if "@code" in obj.ivar and obj.ivar.get("@code") in RG_LEWAT_CMD:
            return
        for iv in _rg_iv(obj):
            n = str(iv)
            if re.search(r"_names?\Z", n) and n != "@display_name":
                continue
            if n == "@name" and re.fullmatch(r"RPG::(Event|CommonEvent|Troop|Tileset|Animation|MapInfo)", cn):
                continue
            _rg_kumpul(obj.ivar[iv], f"{path}/{n}", out, seen, d + 1)
    elif isinstance(obj, list):
        for x in obj:
            seg = f"cmd{x.ivar.get('@code')}" if rg_cmd(x) else "#"
            _rg_kumpul(x, f"{path}/{seg}", out, seen, d + 1)
    elif isinstance(obj, RHash):
        for k, x in obj.items():
            _rg_kumpul(x, f"{path}/{'#' if isinstance(k.v, int) and not isinstance(k.v, bool) else _rg_ke_teks(k.v)}",
                       out, seen, d + 1)


def _rg_skrip(obj):
    """[(nama, kode)] dari Scripts.rvdata2/.rvdata/.rxdata yang sudah dimuat."""
    import zlib
    out = []
    for sc in obj if isinstance(obj, list) else []:
        if not (isinstance(sc, list) and len(sc) > 2 and isinstance(sc[2], RStr)):
            continue
        try:
            kode = rg_utf8(RStr(zlib.decompress(sc[2].b)))
        except Exception:
            continue
        out.append((_rg_ke_teks(sc[1]), kode))
    return out


def rgss_cakupan_python(data_dir):
    hasil = {"strings": [], "errors": []}
    for f in sorted(os.listdir(data_dir)):
        if not re.search(r"\.(rvdata2|rvdata|rxdata)\Z", f, re.I) or re.match(r"(animations|tilesets|mapinfos)\.", f, re.I):
            continue
        try:
            obj = rgss_muat(os.path.join(data_dir, f))
            out = []
            if re.match(r"scripts\.", f, re.I):
                for nama, kode in _rg_skrip(obj):
                    out += [[f"/{nama}", m.group(1) if m.group(1) is not None else m.group(2)]
                            for m in RG_LITERAL.finditer(kode)]
            else:
                _rg_kumpul(obj, "", out, set())
            hasil["strings"] += [[f, p, t] for p, t in out]
        except Exception as ex:
            hasil["errors"].append(f"{f}: {ex.__class__.__name__}: {str(ex)[:120]}")
    return hasil


# ---------- rujukan nama di script/notetag (padanan RUBY_RUJUKAN) ----------
RG_KODE_RUJUKAN = (108, 408, 355, 655, 356, 357, 111, 122)


def _rg_str_dalam(o, acc, d=0):
    if d > 20:
        return
    if isinstance(o, RStr):
        acc.append(rg_utf8(o))
    elif isinstance(o, list):
        for x in o:
            _rg_str_dalam(x, acc, d + 1)
    elif isinstance(o, RHash):
        for x in o.values():
            _rg_str_dalam(x, acc, d + 1)


def _rg_jalan_rujukan(o, label, out, seen, d=0):
    if d > 80 or not isinstance(o, (list, RHash, RObj)) or id(o) in seen:
        return
    seen.add(id(o))
    if isinstance(o, list):
        for x in o:
            _rg_jalan_rujukan(x, label, out, seen, d + 1)
    elif isinstance(o, RHash):
        for x in o.values():
            _rg_jalan_rujukan(x, label, out, seen, d + 1)
    else:
        if "@code" in o.ivar and o.ivar.get("@code") in RG_KODE_RUJUKAN:
            acc = []
            _rg_str_dalam(o.ivar.get("@parameters"), acc)
            if acc:
                out.append([f"{label} perintah {o.ivar.get('@code')}", "\n".join(acc)])
            return
        nt = o.ivar.get("@note")
        if isinstance(nt, RStr) and rg_utf8(nt).strip(RG_SPASI):
            out.append([f"{label} #{_rg_ke_teks(o.ivar.get('@id'))} note", rg_utf8(nt)])
        for iv in _rg_iv(o):
            _rg_jalan_rujukan(o.ivar[iv], label, out, seen, d + 1)


def rgss_rujukan_python(data_dir, asli_dir):
    out = []
    for f in sorted(os.listdir(data_dir)):
        if not re.search(r"\.(rvdata2|rvdata|rxdata)\Z", f, re.I) or re.match(r"(animations|tilesets|mapinfos)\.", f, re.I):
            continue
        try:
            sumber = os.path.join(asli_dir, f) if os.path.exists(os.path.join(asli_dir, f)) else os.path.join(data_dir, f)
            obj = rgss_muat(sumber)
            if re.match(r"scripts\.", f, re.I):
                out += [[f"Scripts/{nama}", kode] for nama, kode in _rg_skrip(obj)]
            else:
                _rg_jalan_rujukan(obj, os.path.splitext(f)[0], out, set())
        except Exception:
            pass
    return out


def rgss_nama_peta_python(path):
    d, h = rgss_muat(path), {}
    if isinstance(d, RHash):
        for k, v in d.items():
            if isinstance(v, RObj):
                h[_rg_ke_teks(k.v)] = _rg_ke_teks(v.ivar.get("@name"))
    return h


def rgss_pakai_ruby():
    """Ruby hanya dipakai bila ada dan Pengaturan rgss_mesin = "ruby". Bawaan: Python (tanpa Ruby)."""
    return SET.get("rgss_mesin", "python") == "ruby" and not SET.get("asisten_note_tag") and bool(cari_ruby())
