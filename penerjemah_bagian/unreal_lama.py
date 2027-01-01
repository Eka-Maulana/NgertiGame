# Bagian dari penerjemah.py (unreal_lama). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace.
# ==========================================================
# UNREAL ENGINE 1-3: teks tampil ada di file bahasa berbentuk ini, bukan .locres:
#   <Nama>Game/Localization/<BAHASA>/<Paket>.<bahasa>   (INT = Inggris, JPN, ESN, ...), Unreal 1/2: System/<Paket>.int
#   Coalesced_<BAHASA>.bin: semua file itu digabung jadi satu (tanpa enkripsi)
# Inject: file bahasa sumber dan bahasa lain yang punya kunci sama ditulis ulang; daftar ukuran file (*TOC.txt) ikut disesuaikan.
# Paket .upk/.u hanya dikenali, tidak diubah.
# ==========================================================
_UE3_BUDAYA = {"int": "en", "jpn": "ja", "kor": "ko", "chn": "zh", "cht": "zh", "chi": "zh", "esn": "es", "esm": "es", "rus": "ru", "fra": "fr", "deu": "de",
               "ita": "it", "pol": "pl", "cze": "cs", "hun": "hu", "por": "pt", "ptb": "pt", "tur": "tr", "det": "de", "est": "es", "frt": "fr", "itt": "it"}
_RE_UE3_BERKAS = re.compile(r"(?i)(?:(?:^|/)localization/(?P<a>\w{3})/[^/]+\.(?P=a)|(?:^|/)system/[^/]+\.(?P<b>" + "|".join(_UE3_BUDAYA) + r")|(?:^|/)coalesced_(?P<c>\w{3})\.bin)$")
KODE_UE3 = re.compile(r"`(?:\{[^{}`\n]*\}|[A-Za-z~])|%[A-Za-z%]|" + tag_sudut(r"[A-Za-z/][^<>\n]*") + r"|\\[nrt\"'\\]")
_RE_UE3_KUNCI = re.compile(r"(?i)(?:file|path|package|class|url|sound|cue|image|texture|icon|font|name_?internal|tag|config|command|bind|key(?:name)?|sort\w*)(?:\[\d+\])?$")


def ue3_daftar(root):
    """-> {budaya: [path relatif]} file bahasa Unreal lama."""
    out = {}
    for a, _, fs in _jalan_dangkal(root, 6):
        rel = os.path.relpath(a, root).replace(os.sep, "/")
        if rel.startswith(("_kerja", "_asli")) or "/_asli" in rel:
            continue
        for f in fs:
            r = f if rel == "." else f"{rel}/{f}"
            m = _RE_UE3_BERKAS.search(r)
            if m:
                out.setdefault((m["a"] or m["b"] or m["c"]).lower(), []).append(r)
    return out


def ue3_cek(d, isi):
    low = {x.lower() for x in isi}
    if "system" in low and ci(d, "System"):
        fs = [f.lower() for f in os.listdir(ci(d, "System"))]
        if any(f.endswith(".u") for f in fs) and any(f.endswith(".int") for f in fs):
            return True
    for nm in isi:
        p = os.path.join(d, nm)
        if os.path.isdir(p) and nm.lower() not in ("engine", "_kerja", "binaries"):
            sub = [x.lower() for x in os.listdir(p)]
            if any(x.startswith("cooked") for x in sub) and ("localization" in sub or any(x.startswith("coalesced_") for x in sub)) and "content" not in sub or \
                    any(re.fullmatch(r"coalesced_\w{3}\.bin", x) for x in sub):
                return any(ue3_daftar(d).values())
    return False


def _ue3_nilai(v):
    """Satu nilai ini Unreal -> [(awal, akhir, teks)] bagian yang tampil: "teks", teks polos, atau string di dalam (A="..",B="..")."""
    s = v.strip()
    a0 = len(v) - len(v.lstrip())
    if s[:1] == "(" and s[-1:] == ")":
        return [(a0 + m.start(2), a0 + m.end(2), m[2]) for m in re.finditer(r'(\w+(?:\[\d+\])?)\s*=\s*"((?:[^"\\]|\\.)*)"', s) if not _RE_UE3_KUNCI.search(m[1])]
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        return [(a0 + 1, a0 + len(s) - 1, s[1:-1])]
    return [(a0, a0 + len(s), s)] if s else []


def _ue3_pilih(kunci, v):
    out = []
    if _RE_UE3_KUNCI.search(kunci):
        return out
    for a, z, t in _ue3_nilai(v):
        s = KODE_UE3.sub(" ", t).strip()
        if _ue_layak(t) and len(re.findall(r"[^\W\d_]", s)) > 1 and not re.search(r"^[\w.]+\.[\w.]+$|[\\/]\w+\.\w{2,4}$|^\w*[a-z]\w*_\w+$", s) and \
                not re.fullmatch(r"(?i)true|false|none|null|(?:left|right)?mouse\w*|xbox\w*", s):
            out.append((a, z, t))
    return out


def ue3_ini(teks):
    """Teks ini -> [(nomor baris, awal nilai, seksi, kunci, nilai)]"""
    seksi, out, n = "", [], Counter()
    for no, b in enumerate(teks.split("\n")):
        b = b.rstrip("\r")
        m = re.match(r"\s*\[(.+)\]\s*$", b)
        if m:
            seksi = m[1]
            continue
        m = re.match(r"\s*([+.\-!]?[\w.\[\]() ]+?)\s*=", b)
        if m and not b.lstrip().startswith(";"):
            k = (seksi.lower(), m[1].lower())
            out.append((no, m.end(), seksi, f"{m[1]}#{n[k]}" if n[k] else m[1], b[m.end():]))
            n[k] += 1
    return out


class Ue3Gabung:
    """Coalesced_<BAHASA>.bin: jumlah file, lalu tiap file: nama, seksi, pasangan kunci=nilai. ValueError bila tidak utuh terbaca."""

    def __init__(self, b):
        for e in "><":
            try:
                self.e, self.p, self.b = e, 0, b
                self.berkas = [(self._s(), [(self._s(), [(self._s(), self._s()) for _ in range(self._n(16))]) for _ in range(self._n(8))]) for _ in range(self._n(8))]
                if self.p == len(b) and self.berkas and self.tulis() == b:
                    return
            except (ValueError, struct.error, IndexError):
                continue
        raise ValueError("susunan Coalesced tidak dikenal")

    def _n(self, tiap):
        n, = struct.unpack_from(self.e + "i", self.b, self.p)
        self.p += 4
        if not 0 <= n <= (len(self.b) - self.p) // tiap + 1:
            raise ValueError("jumlah tidak masuk akal")
        return n

    def _s(self):
        n, = struct.unpack_from(self.e + "i", self.b, self.p)
        self.p += 4
        k = n if n >= 0 else -2 * n
        x = self.b[self.p:self.p + k]
        if len(x) != k:
            raise ValueError("terpotong")
        self.p += k
        if not n:
            return ("", 0)
        t = x.decode("latin-1") if n > 0 else x.decode("utf-16-le" if self.e == "<" else "utf-16-be")
        if t[-1:] != "\0":
            raise ValueError("bukan string")
        return (t[:-1], 1 if n > 0 else 2)

    def _t(self, s):
        t, j = s
        if not j and not t:
            return struct.pack(self.e + "i", 0)
        if j == 1 and all(ord(c) < 256 for c in t):
            return struct.pack(self.e + "i", len(t) + 1) + t.encode("latin-1") + b"\0"
        x = (t + "\0").encode("utf-16-le" if self.e == "<" else "utf-16-be")
        return struct.pack(self.e + "i", -(len(x) // 2)) + x

    def tulis(self):
        n = lambda x: struct.pack(self.e + "i", len(x))  # noqa: E731
        return n(self.berkas) + b"".join(self._t(f) + n(ss) + b"".join(self._t(s) + n(kv) + b"".join(self._t(k) + self._t(v) for k, v in kv) for s, kv in ss)
                                         for f, ss in self.berkas)


def _ue3_dekode(b):
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16"), "u16"
    if b[:3] == b"\xef\xbb\xbf":
        return b[3:].decode("utf-8"), "u8"
    try:
        return b.decode("cp1252"), "ansi"
    except UnicodeDecodeError:
        return b.decode("latin-1"), "latin"


def _ue3_enkode(t, enc):
    if enc == "u8":
        return b"\xef\xbb\xbf" + t.encode("utf-8")
    if enc != "u16":
        try:
            return t.encode("cp1252" if enc == "ansi" else "latin-1")
        except UnicodeEncodeError:
            pass                                           # huruf di luar ANSI: engine membaca UTF-16 bila ada penandanya
    return b"\xff\xfe" + t.encode("utf-16-le")


def _ue3_isi(rel, b):
    """-> (objek, [(lokasi, kunci unik, nilai)])"""
    if rel.lower().endswith(".bin"):
        g, out, n = Ue3Gabung(b), [], Counter()
        for i, (f, ss) in enumerate(g.berkas):
            nf = re.sub(r"(?i)\.\w{3}$", "", f[0].replace("\\", "/").rsplit("/", 1)[-1]).lower()
            for j, (s, kv) in enumerate(ss):
                for k, (kk, v) in enumerate(kv):
                    x = (nf, s[0].lower(), kk[0].lower())
                    out.append(((i, j, k), (*x, n[x]), v[0]))
                    n[x] += 1
        return g, out
    t, enc = _ue3_dekode(b)
    nf = os.path.splitext(os.path.basename(rel))[0].lower()
    return (t, enc), [((no, a), (nf, s.lower(), k.lower(), 0), v) for no, a, s, k, v in ue3_ini(t)]


def ue3_ekstrak(pr):
    ada = ue3_daftar(pr.root)
    mau = UE_BAHASA.get(SET.get("bahasa_sumber")) or "en"
    urut = sorted(ada, key=lambda x: (_UE3_BUDAYA.get(x) != mau, x != "int", x))
    out = []
    if not urut:
        return out
    bud = urut[0]
    for rel in sorted(ada[bud]):
        if re.search(r"(?i)(?:^|/)engine/localization/|/(?:editor\w*|unrealed|xwindow|\w*descriptions|properties|startup|setup|install\w*|\w*warnings)\.\w{3}$", rel):
            continue
        try:
            _, isi = _ue3_isi(rel, _baca(pr.cadangkan(os.path.join(pr.root, rel)), "rb"))
        except (ValueError, OSError) as ex:
            lewati_berkas(pr, rel, ex, "teks di file bahasa ini")
            continue
        for lok, k, v in isi:
            for a, _z, t in _ue3_pilih(k[2].split("#")[0], v):
                e = entri(rel, f"i3/{'.'.join(map(str, lok))}/{a}", t, "dialog")
                e["grup"], e["field"] = k[0], k[2]
                out.append(e)
    print(f"  Unreal Engine lama (1-3): {len(out)} teks dari file bahasa '{bud.upper()}' (tersedia: {', '.join(x.upper() for x in sorted(ada))})")
    lapor_tak_terbaca(pr, bool(out))
    return out


def _ue3_toc(pr, ubah):
    """Daftar isi game (*TOC.txt) mencatat ukuran tiap file; ukuran file bahasa yang berubah ikut diperbarui."""
    import hashlib
    for a, _, fs in _jalan_dangkal(pr.root, 3):
        for f in fs:
            if not re.search(r"(?i)toc\w*\.txt$", f):
                continue
            p = os.path.join(a, f)
            t, enc = _ue3_dekode(_baca(pr.cadangkan(p), "rb"))
            br, n = t.split("\n"), 0
            for i, b in enumerate(br):
                m = re.match(r"(\s*)(\d+)((?:\s+\d+)*\s+)(\S*[\\/]\S*)(.*)$", b)
                if not m:
                    continue
                nm = re.sub(r"^(?:\.+/)+", "", m[4].replace("\\", "/")).lower()
                for rel, (lama, baru) in ubah.items():
                    if rel.lower() == nm or rel.lower().endswith("/" + nm):
                        ekor = m[5].replace(hashlib.md5(lama).hexdigest(), hashlib.md5(baru).hexdigest())
                        br[i], n = f"{m[1]}{len(baru)}{m[3]}{m[4]}{ekor}", n + 1
            if n:
                tulis_atomik(p, _ue3_enkode("\n".join(br), enc))


def ue3_inject(pr, entries, lap):
    per = {}
    for e in entries:
        per.setdefault(e["file"], {})[e["path"]] = e
    ganti, ubah, n = {}, {}, 0                             # kunci -> {teks asli: terjemahan}
    bud = {(_RE_UE3_BERKAS.search(r)["a"] or _RE_UE3_BERKAS.search(r)["b"] or _RE_UE3_BERKAS.search(r)["c"]).lower() for r in per if _RE_UE3_BERKAS.search(r)}
    ada = ue3_daftar(pr.root)
    lain = [r for b, rs in sorted(ada.items()) if b not in bud for r in rs] if SET.get("ue_semua_budaya", True) else []
    for rel in [r for r in per] + lain:
        p = os.path.join(pr.root, rel)
        utama = rel in per
        if not os.path.exists(p):
            continue
        lama = _baca(pr.cadangkan(p), "rb")
        try:
            obj, isi = _ue3_isi(rel, lama)
        except (ValueError, OSError):
            continue
        baru_v = {}
        for lok, k, v in isi:
            bag = _ue3_nilai(v)
            hasil, beda = v, False
            for no in range(len(bag) - 1, -1, -1):
                a, z, t = bag[no]
                if utama:
                    e = per[rel].get(f"i3/{'.'.join(map(str, lok))}/{a}")
                    if not e:
                        continue
                    if e["original"] != t:
                        lap.lewati(e, "isi file berubah (ambil teks ulang)")
                        continue
                    tl = terjemahan_valid(e, KODE_UE3, lap)
                    if tl is None:
                        continue
                    tl = re.sub(r"\r?\n", r"\\n", tl)
                    tl = re.sub(r'(?<!\\)"', "'", tl)
                    ganti[k, no] = tl
                    lap.dipakai += 1
                else:
                    tl = ganti.get((k, no))
                    if tl is None or sorted(KODE_UE3.findall(tl)) != sorted(KODE_UE3.findall(t)):
                        continue
                hasil, beda = hasil[:a] + tl + hasil[z:], True
            if beda:
                baru_v[lok] = hasil
        if not baru_v:
            continue
        if isinstance(obj, Ue3Gabung):
            for (i, j, k), v in baru_v.items():
                kk, vv = obj.berkas[i][1][j][1][k]
                obj.berkas[i][1][j][1][k] = (kk, (v, vv[1]))
            b = obj.tulis()
            Ue3Gabung(b)
        else:
            br = obj[0].split("\n")
            for (no, a), v in baru_v.items():
                br[no] = br[no][:a] + v + ("\r" if br[no].endswith("\r") else "")
            b = _ue3_enkode("\n".join(br), obj[1])
        tulis_atomik(p, b)
        ubah[rel] = (lama, b)
        n += 1
    if ubah:
        _ue3_toc(pr, ubah)
    return n
