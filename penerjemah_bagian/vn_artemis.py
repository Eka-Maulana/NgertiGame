# Bagian dari penerjemah.py (vn_artemis). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- Artemis: arsip .pfs (pf2 / pf6 / pf8)
def pfs_indeks(path):
    """-> (versi, [(nama, offset, ukuran)], kunci_xor atau None)"""
    import hashlib
    with open(path, "rb") as f:
        h = f.read(11)
        if len(h) < 11 or h[:2] != b"pf" or h[2:3] not in (b"2", b"6", b"8"):
            raise ValueError("bukan arsip PFS")
        ver = h[2:3].decode()
        isz = _u32(h, 3)
        f.seek(7)
        idx = f.read(isz)
    if len(idx) < isz:
        raise ValueError("indeks PFS terpotong")
    out = []
    if ver == "2":
        cnt, p = _u32(idx, 4), 8
        for _ in range(cnt):
            nl = _u32(idx, p)
            nama = idx[p + 4:p + 4 + nl].decode("cp932", "replace")
            p += 4 + nl + 0x0C
            out.append((nama.replace("\\", "/"), _u32(idx, p), _u32(idx, p + 4)))
            p += 8
        return ver, out, None
    cnt, p = _u32(idx, 0), 4
    for _ in range(cnt):
        nl = _u32(idx, p)
        nb = idx[p + 4:p + 4 + nl]
        try:
            nama = nb.decode("utf-8")
        except UnicodeDecodeError:
            nama = nb.decode("cp932", "replace")
        p += 4 + nl + 4
        out.append((nama.replace("\\", "/"), _u32(idx, p), _u32(idx, p + 4)))
        p += 8
    return ver, out, (hashlib.sha1(idx).digest() if ver == "8" else None)


def _xor_kunci(data, kunci):
    if not kunci:
        return data
    k = (kunci * (len(data) // len(kunci) + 1))[:len(data)]
    return (int.from_bytes(data, "little") ^ int.from_bytes(k, "little")).to_bytes(len(data), "little")


def pfs_baca(path, off, size, kunci):
    with open(path, "rb") as f:
        f.seek(off)
        return _xor_kunci(f.read(size), kunci)


def pfs_tulis(path, files, ver="8"):
    """files: {nama: bytes}. pf8 = data di-XOR dengan SHA-1 indeks; pf6 polos."""
    import hashlib
    names = [(k, k.replace("/", "\\").encode("utf-8" if ver == "8" else "cp932")) for k in files]
    isz = 4 + sum(4 + len(nb) + 12 for _, nb in names)
    pos, idx = 7 + isz, bytearray(struct.pack("<I", len(names)))
    for k, nb in names:
        idx += struct.pack("<I", len(nb)) + nb + struct.pack("<III", 0, pos, len(files[k]))
        pos += len(files[k])
    kunci = hashlib.sha1(bytes(idx)).digest() if ver == "8" else None
    tmp = path + ".sementara"
    with open(tmp, "wb") as o:
        o.write(b"pf" + ver.encode() + struct.pack("<I", isz) + bytes(idx))
        for k, _ in names:
            o.write(_xor_kunci(files[k], kunci))
    os.replace(tmp, path)


RE_PFS = re.compile(r"^(.+\.pfs)(?:\.(\d{3}))?$", re.I)


def art_cek(d, isi):
    return any(RE_PFS.match(f) for f in isi) and not any(f.lower().endswith(".xp3") for f in isi)


def art_arsip(pr):
    """Arsip PFS urut muat: X.pfs lalu X.pfs.000, .001 ... (yang belakangan menimpa). Arsip buatan kita dilewati."""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in os.listdir(pr.root):
        m = RE_PFS.match(f)
        p = os.path.join(pr.root, f)
        if m and os.path.isfile(p) and os.path.abspath(p) not in dibuat:
            out.append((m.group(1).lower(), -1 if m.group(2) is None else int(m.group(2)), f, p))
    return sorted(out)


def art_sumber(pr):
    """-> {nama_dalam_arsip: (dasar, path_arsip_bersih, off, size, kunci, versi)} untuk skrip .ast (versi terakhir menang)."""
    hasil = {}
    for dasar, _no, f, p in art_arsip(pr):
        try:
            ver, ents, kunci = pfs_indeks(p)
        except Exception as e:
            print(f"[SKIP] {f}: {e}")
            continue
        for nama, off, size in ents:
            if nama.lower().endswith(".ast"):
                hasil[nama] = (dasar, p, off, size, kunci, ver)
    if not hasil:                                   # tanpa arsip: skrip lepas (mode pengembang / versi tertentu)
        for r, _ds, fs in os.walk(pr.root):
            for x in fs:
                if x.lower().endswith(".ast"):
                    full = os.path.join(r, x)
                    hasil[os.path.relpath(full, pr.root).replace("\\", "/")] = ("", pr.cadangkan(full), 0, -1, None, "")
    return hasil


def art_baca(src):
    _d, p, off, size, kunci, _v = src
    raw = _baca(p, "rb") if size < 0 else pfs_baca(p, off, size, kunci)
    return _dekode_teks(raw)


# --- pengurai tabel Lua (.ast) yang mencatat posisi setiap nilai
class _LuaStr:
    __slots__ = ("nilai", "a", "b")

    def __init__(self, nilai, a, b):
        self.nilai, self.a, self.b = nilai, a, b


class _LuaTab:
    __slots__ = ("isi", "a", "b")          # isi: [(kunci atau None, nilai, awal_item)]

    def __init__(self, isi, a, b):
        self.isi, self.a, self.b = isi, a, b

    def get(self, k):
        for kk, v, _ in self.isi:
            if kk == k:
                return v
        return None

    def posisi(self):
        return [v for kk, v, _ in self.isi if kk is None]


class _LuaAtom:
    __slots__ = ("teks", "a", "b")

    def __init__(self, teks, a, b):
        self.teks, self.a, self.b = teks, a, b


class _LuaUrai:
    ESC = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}

    def __init__(self, s):
        self.s, self.i = s, 0

    def gagal(self):
        raise ValueError(f"format .ast tidak dikenali (posisi {self.i})")

    def spasi(self):
        s, n = self.s, len(self.s)
        while self.i < n:
            c = s[self.i]
            if c in " \t\r\n\ufeff":
                self.i += 1
            elif s.startswith("--", self.i):
                m = re.match(r"--\[(=*)\[", s[self.i:self.i + 8])
                if m:
                    j = s.find("]" + m.group(1) + "]", self.i)
                    self.i = n if j < 0 else j + len(m.group(1)) + 2
                else:
                    j = s.find("\n", self.i)
                    self.i = n if j < 0 else j + 1
            else:
                break

    def string(self):
        s, a = self.s, self.i
        q = s[a]
        if q == "[":
            m = re.match(r"\[(=*)\[", s[a:a + 8])
            tutup = "]" + m.group(1) + "]"
            j = s.find(tutup, a)
            if j < 0:
                self.gagal()
            isi = s[a + len(m.group(0)):j]
            self.i = j + len(tutup)
            return _LuaStr(isi[1:] if isi.startswith("\n") else isi, a, self.i)
        out, i = [], a + 1
        while i < len(s) and s[i] != q:
            if s[i] == "\\" and i + 1 < len(s):
                out.append(self.ESC.get(s[i + 1], s[i + 1]))
                i += 2
            else:
                out.append(s[i])
                i += 1
        if i >= len(s):
            self.gagal()
        self.i = i + 1
        return _LuaStr("".join(out), a, self.i)

    def nilai(self, dalam=0):
        self.spasi()
        if self.i >= len(self.s):
            self.gagal()
        c = self.s[self.i]
        if c == "{":
            return self.tabel(dalam + 1)
        if c in "\"'" or (c == "[" and re.match(r"\[=*\[", self.s[self.i:self.i + 8])):
            return self.string()
        m = re.compile(r"[^,;}\s]+").match(self.s, self.i)
        if not m:
            self.gagal()
        self.i = m.end()
        return _LuaAtom(m.group(0), m.start(), m.end())

    def tabel(self, dalam):
        if dalam > 80:
            self.gagal()
        a = self.i
        self.i += 1
        isi = []
        while True:
            self.spasi()
            if self.i >= len(self.s):
                self.gagal()
            if self.s[self.i] == "}":
                self.i += 1
                return _LuaTab(isi, a, self.i)
            awal, kunci = self.i, None
            m = re.compile(r"([A-Za-z_]\w*)\s*=(?!=)").match(self.s, self.i)
            if m:
                kunci = m.group(1)
                self.i = m.end()
            elif self.s[self.i] == "[" and not re.match(r"\[=*\[", self.s[self.i:self.i + 8]):
                self.i += 1
                k = self.nilai(dalam)
                self.spasi()
                if self.s[self.i:self.i + 1] != "]":
                    self.gagal()
                self.i += 1
                self.spasi()
                if self.s[self.i:self.i + 1] != "=":
                    self.gagal()
                self.i += 1
                kunci = k.nilai if isinstance(k, _LuaStr) else getattr(k, "teks", "")
            v = self.nilai(dalam)
            isi.append((kunci, v, awal))
            self.spasi()
            if self.s[self.i:self.i + 1] in (",", ";"):
                self.i += 1


def art_urai(teks):
    """-> tabel 'ast' atau None"""
    m = re.search(r"(?m)^\s*ast\s*=\s*\{", teks)
    if not m:
        return None
    u = _LuaUrai(teks)
    u.i = teks.index("{", m.start())
    return u.tabel(1)


ART_BUKAN_BAHASA = {"vo", "vl", "linemode", "pagebreak", "voice"}


def _art_tag(t):
    """Nama tag tabel {"rt2"} / {"ruby", text=...} -> 'rt2' / 'ruby' / ''"""
    p = t.posisi()
    return p[0].nilai if p and isinstance(p[0], _LuaStr) else ""


def _art_pesan(teks, msg):
    """Satu pesan -> (teks asli dengan \\n & <#n>, {n: sumber tag}, item_posisi) atau None."""
    item = msg.posisi()
    if not item or not any(isinstance(v, _LuaStr) for v in item):
        return None
    tags = [_art_tag(v) if isinstance(v, _LuaTab) else None for v in item]
    ada_tutup_ruby = "/ruby" in tags
    out, peta, n = [], {}, 0
    for v, tg in zip(item, tags):
        if isinstance(v, _LuaStr):
            out.append(v.nilai)
        elif isinstance(v, _LuaTab) and tg == "rt2":
            out.append("\n")
        elif isinstance(v, _LuaTab) and tg in ("ruby", "/ruby") and ada_tutup_ruby:
            continue                                   # bacaan furigana tidak diterjemahkan
        else:
            n += 1
            peta[n] = teks[v.a:v.b]
            out.append(f"<#{n}>")
    return "".join(out), peta, item


def _art_bahasa(tab):
    """Kunci bahasa yang dipakai di blok text/select: 'ja' bila ada, selain itu yang pertama."""
    kunci = [k for k, v, _ in tab.isi if k and k not in ART_BUKAN_BAHASA and isinstance(v, _LuaTab)]
    return "ja" if "ja" in kunci else (kunci[0] if kunci else None)


def art_jelajah(teks):
    """Hasilkan (jenis, path, data) untuk semua teks di satu .ast. jenis: 'pesan' | 'pilihan' | 'nama'"""
    ast = art_urai(teks)
    if ast is None:
        return
    for blok, bv, _ in ast.isi:
        if not isinstance(bv, _LuaTab):
            continue
        blok = blok or "?"
        tx = bv.get("text")
        if isinstance(tx, _LuaTab):
            lang = _art_bahasa(tx)
            arr = tx.get(lang) if lang else None
            if isinstance(arr, _LuaTab):
                for i, msg in enumerate(arr.posisi()):
                    if not isinstance(msg, _LuaTab):
                        continue
                    nm = msg.get("name")
                    nama = None
                    if isinstance(nm, _LuaTab):
                        ns = [v for v in nm.posisi() if isinstance(v, _LuaStr)]
                        if ns:
                            nama = ns[-1].nilai
                            yield "nama", None, (nm, ns)
                    yield "pesan", f"{blok}/{lang}/{i}", (msg, nama)
        for k, v, _ in bv.isi:                          # tag {"select", ja={...}} / select = {...}
            if isinstance(v, _LuaTab):
                cands = [v] if k == "select" else ([v] if _art_tag(v) == "select" else [])
                for c in cands:
                    lang = _art_bahasa(c)
                    arr = c.get(lang) if lang else None
                    if isinstance(arr, _LuaTab):
                        for j, s in enumerate(arr.posisi()):
                            if isinstance(s, _LuaStr) and s.nilai.strip():
                                yield "pilihan", f"{blok}/select/{lang}/{j}", s


def art_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, src in sorted(art_sumber(pr).items()):
        try:
            teks, _enc, _bom = art_baca(src)
            for jenis, path, data in art_jelajah(teks):
                if jenis == "nama":
                    nm = data[1][-1].nilai
                    if nm.strip() and nm not in nama_ada:
                        nama_ada[nm] = entri("nama tokoh", f"nama:{nm}", nm, "nama")
                elif jenis == "pesan":
                    msg, nama = data
                    r = _art_pesan(teks, msg)
                    if r and r[0].strip():
                        e = entri(rel, path, r[0], "dialog")
                        if nama:
                            e["pembicara"] = nama
                        e["grup"] = f"{rel} {path.split('/')[0]}"
                        entries.append(e)
                else:
                    entries.append(entri(rel, path, data.nilai, "pilihan"))
        except Exception as ex:
            print(f"[SKIP] {rel}: {ex.__class__.__name__}: {str(ex)[:100]}")
    return entries + list(nama_ada.values())


def _lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "").replace("\n", "\\n") + '"'


def _art_isi_baru(tl, peta):
    """Terjemahan -> isi pesan Lua: "baris", {"rt2"}, "baris" dengan tag asli di tempat <#n>."""
    bagian = []
    for i, baris in enumerate(tl.split("\n")):
        if i:
            bagian.append('{"rt2"}')
        for tok in re.split(r"(<#\d+>)", baris):
            m = re.fullmatch(r"<#(\d+)>", tok)
            if m:
                bagian.append(peta[int(m.group(1))])
            elif tok:
                bagian.append(_lua_str(tok))
    return ", ".join(bagian) if bagian else '""'


def art_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_ARTEMIS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    ganti_file, per_dasar = {}, {}
    for rel, src in art_sumber(pr).items():
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        teks, enc, bom = art_baca(src)
        ganti = []
        for jenis, path, data in art_jelajah(teks):
            if jenis == "nama":
                nm_tab, ns = data
                if ns[-1].nilai in tl_nama:
                    ganti.append((nm_tab.a, nm_tab.b, "{" + _lua_str(ns[0].nilai) + ", " + _lua_str(tl_nama[ns[-1].nilai]) + "}"))
                continue
            e = daftar.get(path)
            if not e:
                continue
            tl = terjemahan_valid(e, KODE_ARTEMIS, lap)
            if tl is None:
                continue
            if jenis == "pilihan":
                ganti.append((data.a, data.b, _lua_str(tl.replace("\n", " "))))
            else:
                msg, _nama = data
                r = _art_pesan(teks, msg)
                if not r:
                    continue
                _o, peta, item = r
                a, b = item[0].a, item[-1].b
                if any(k is not None and a <= pos < b for k, _v, pos in msg.isi):
                    lap.lewati(e, "susunan pesan .ast tidak biasa (kunci di tengah teks)")
                    continue
                ganti.append((a, b, _art_isi_baru(tl, peta)))
            lap.dipakai += 1
        if not ganti:
            continue
        for a, b, baru in sorted(ganti, reverse=True):
            teks = teks[:a] + baru + teks[b:]
        data_baru = _enkode_teks(teks, enc, bom)
        dasar, p_arsip = src[0], src[1]
        if not dasar:                                   # skrip lepas
            tujuan = os.path.join(pr.root, *rel.split("/"))
            tulis_atomik(tujuan, data_baru)
            ganti_file[rel] = None
            continue
        per_dasar.setdefault(dasar, {})[rel] = (data_baru, src[5])
    for dasar, files in per_dasar.items():
        nomor = [no for d, no, _f, _p in art_arsip(pr) if d == dasar]
        no = max(nomor + [-1]) + 1
        nama_patch = next(f for d, _n, f, _p in art_arsip(pr) if d == dasar).split(".pfs")[0] + f".pfs.{no:03d}"
        tujuan = os.path.join(pr.root, nama_patch)
        ver = "8" if any(v == "8" for _d, v in files.values()) else "6"
        pfs_tulis(tujuan, {k: v[0] for k, v in files.items()}, ver)
        pr.catat_baru(tujuan)
        print(f"  Arsip patch {nama_patch} dibuat ({len(files)} skrip). Arsip asli tidak diubah.")
        ganti_file.update(files)
    return len(ganti_file)


