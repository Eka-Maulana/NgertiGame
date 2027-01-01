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


def art_gambar_pengganti(pr):
    """Gambar pengganti yang aslinya ada di dalam arsip .pfs -> [(dasar, nama_dalam_arsip, isi, versi)]. Arsip patch
    bernomor (root.pfs.001) dimuat sesudah arsip asli, jadi isinya menimpa gambar lama tanpa mengubah arsip asli."""
    src = folder_gambar(pr)
    if not os.path.isdir(src):
        return []
    berkas = {}
    for r, _ds, fs in os.walk(src):
        for f in fs:
            p = os.path.join(r, f)
            berkas[os.path.relpath(p, src).replace("\\", "/").lower()] = p
    hasil = {}
    for dasar, _no, f, p in art_arsip(pr):
        try:
            ver, ents, _k = pfs_indeks(p)
        except Exception:
            continue
        for nama, _off, _size in ents:
            if nama.lower() in berkas:
                hasil[nama.lower()] = (dasar, nama, ver)
    return [(d, n, _baca(berkas[k], "rb"), v) for k, (d, n, v) in sorted(hasil.items())]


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
            lewati_berkas(pr, f, e, "skrip di arsip itu")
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


def _art_isi_mentah(src):
    try:
        dasar, p, off, size, kunci, _v = src
        return _baca(p, "rb") if size < 0 else pfs_baca(p, off, size, kunci)
    except Exception:
        return b""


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


def art_tag_lain(bv):
    """Teks di tag selain text/select dalam satu blok -> [(kunci 'tag.atribut', _LuaStr)]."""
    out = []
    for k, v, _ in bv.isi:
        if not isinstance(v, _LuaTab) or k in ("text", "select"):
            continue
        tag = _art_tag(v) or k or ""
        if not tag or tag in ("select", "text"):
            continue
        for kk, x, _ in v.isi:
            if isinstance(x, _LuaStr) and kk:
                out.append((f"{tag}.{kk}", x))
            elif isinstance(x, _LuaTab) and kk and kk not in ART_BUKAN_BAHASA:
                for y in x.posisi():
                    if isinstance(y, _LuaStr):
                        out.append((f"{tag}.{kk}[]", y))
    return out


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
        if SET.get("asisten_art_tag"):
            mau, hitung = set(SET["asisten_art_tag"]), Counter()
            for kunci, s in art_tag_lain(bv):
                hitung[kunci] += 1
                if kunci in mau and kuat_teks(s.nilai):
                    yield "pilihan", f"{blok}/@{kunci}/{hitung[kunci]}", s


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
            lewati_berkas(pr, rel, ex, data=_art_isi_mentah(src))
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


ART_TAMBAHAN = {}                 # {nama di arsip: (dasar, bytes, versi)}; diisi lepas_inject tepat sebelum art_inject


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
        try:
            bagian = list(art_jelajah(teks))
        except ValueError as ex:                        # skrip yang rusak sudah dilaporkan saat Ambil teks: dibiarkan apa adanya
            print(f"[SKIP] {rel}: {ex}")
            continue
        for jenis, path, data in bagian:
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
    for nama, (dasar, data, ver) in ART_TAMBAHAN.items():            # file teks dari resep Asisten (berkas_teks)
        per_dasar.setdefault(dasar, {})[nama] = (data, ver)
    if per_dasar and SET.get("artemis_gamepad", True):
        try:
            pad, dasar_pad = art_pad_berkas(pr)
        except Exception as e:
            pad, dasar_pad = {}, None
            print(f"  [i] Gamepad layar Artemis dilewati: {e}")
        if pad:
            per_dasar.setdefault(dasar_pad, {}).update(pad)
            print("  Gamepad layar NgertiGame ikut dipasang (panah, OK, batal, lewati; ketuk pojok kiri atas = sembunyikan).")
    gbr = art_gambar_pengganti(pr)
    for dasar, nama, data, ver in gbr:
        per_dasar.setdefault(dasar, {})[nama] = (data, ver)
    nama_gbr = {g[1] for g in gbr}
    if gbr:
        print(f"  {len(gbr)} gambar pengganti ikut masuk arsip patch Artemis.")
    for dasar, files in per_dasar.items():
        nomor = [no for d, no, _f, _p in art_arsip(pr) if d == dasar]
        no = max(nomor + [-1]) + 1
        nama_patch = next(f for d, _n, f, _p in art_arsip(pr) if d == dasar).split(".pfs")[0] + f".pfs.{no:03d}"
        tujuan = os.path.join(pr.root, nama_patch)
        ver = "8" if any(v == "8" for _d, v in files.values()) else "6"
        pfs_tulis(tujuan, {k: v[0] for k, v in files.items()}, ver)
        pr.catat_baru(tujuan)
        print(f"  Arsip patch {nama_patch} dibuat ({len(files)} skrip). Arsip asli tidak diubah.")
        ganti_file.update({k: v for k, v in files.items()
                           if not (k.startswith("system/ngerti_pad/") or k == "system/init.lua" or k in nama_gbr)})
    return len(ganti_file)




# ---------------------------------------------------------- Artemis: gamepad layar (ikut arsip patch saat Inject)
# Mesin Artemis memuat system/init.lua lebih dulu. Skrip ngerti_pad.lua dipasang di awal init.lua (di arsip patch,
# arsip asli tidak diubah): ia menggambar tombol sebagai layer, membaca sentuhan tiap frame (onEnterFrame milik game
# tetap dipanggil), lalu meniru tombol keyboard lewat e:overrideKey (fungsi resmi mesin; berlaku satu frame).
# Kode tombol = kode keyboard Windows: Enter 13, panah 37-40, Ctrl 17 (lewati); mouse kanan 2 (batal/menu).
ART_PAD_LUA = r'''-- NgertiGame: gamepad layar (dipasang saat Inject; hapus arsip patch untuk melepasnya)
do
  local ok_ngpad, galat_ngpad = pcall(function()
    local W, H, R = __W__, __H__, __R__
    local TOMBOL = __TOMBOL__
    local asli_e = e
    if asli_e == nil then return end
    local pad = {tampil = true, aktif = nil, tahan_tap = false, dibuat = false, nama_frame = nil}

    local function tag(t) pcall(function() asli_e:tag(t) end) end
    local function override(k, s) pcall(function() asli_e:overrideKey{key = k, status = s} end) end
    local function lid(i) return "9999.ngpad." .. i end

    local function gambar()
      for i, b in ipairs(TOMBOL) do
        if not pad.dibuat then tag({"lyc", id = lid(i), file = b.file}) end
        tag({"lyprop", id = lid(i), left = tostring(math.floor(b.x - R)), top = tostring(math.floor(b.y - R)),
             alpha = pad.tampil and (pad.aktif == i and "235" or "150") or "0", visible = pad.tampil and "1" or "0"})
      end
      pad.dibuat = true
    end

    local function titik()
      local a, b = asli_e:getMousePoint()
      if type(a) == "table" then return tonumber(a.x or a[1]) or -1, tonumber(a.y or a[2]) or -1 end
      return tonumber(a) or -1, tonumber(b) or -1
    end

    local function kena(x, y)
      for i, b in ipairs(TOMBOL) do
        local dx, dy = x - b.x, y - b.y
        if dx * dx + dy * dy <= (R * 1.25) ^ 2 then return i end
      end
    end

    local function bingkai()
      local turun = asli_e:isDown(1)
      local awal = asli_e:isDownEdge(1)
      local x, y = titik()
      local ubah = not pad.dibuat
      if awal then
        if x >= 0 and x < W * 0.08 and y >= 0 and y < H * 0.1 then
          pad.tampil = not pad.tampil
          pad.tahan_tap, ubah = true, true
        elseif pad.tampil then
          local i = kena(x, y)
          if i then
            pad.aktif, pad.tahan_tap, ubah = i, true, true
            override(TOMBOL[i].key, 2 + 4 + 8 + 32)
          end
        end
      elseif turun and pad.aktif then
        override(TOMBOL[pad.aktif].key, 2 + 4)
      end
      if not turun and pad.aktif then
        override(TOMBOL[pad.aktif].key, 16)
        pad.aktif, ubah = nil, true
      end
      if pad.tahan_tap then                     -- sentuhan di tombol tidak ikut jadi klik di game
        override(1, 0)
        override(138, 0)
        if not turun then pad.tahan_tap = false end
      end
      if ubah then gambar() end
    end

    local function cari(nama)
      local v = _G
      for bagian in string.gmatch(nama, "[^%.]+") do
        if type(v) ~= "table" then return nil end
        v = v[bagian]
      end
      return v
    end

    _G.ngerti_pad_bingkai = function(...)
      pcall(bingkai)
      if pad.nama_frame then
        local f = cari(pad.nama_frame)
        if type(f) == "function" then return f(...) end
      end
    end

    local wakil = setmetatable({}, {__index = function(_, k)
      local v = asli_e[k]
      if type(v) == "function" or type(v) == "userdata" then
        return function(self, ...)
          if self == _G.e then return asli_e[k](asli_e, ...) end
          return v(self, ...)
        end
      end
      return v
    end})
    rawset(wakil, "setEventHandler", function(self, t)
      if type(t) == "table" and t.onEnterFrame and t.onEnterFrame ~= "ngerti_pad_bingkai" then
        pad.nama_frame = t.onEnterFrame
        t.onEnterFrame = "ngerti_pad_bingkai"
      end
      return asli_e:setEventHandler(t)
    end)
    asli_e:setEventHandler{onEnterFrame = "ngerti_pad_bingkai"}
    e = wakil
  end)
  if not ok_ngpad then pcall(function() e:debug("ngerti_pad: " .. tostring(galat_ngpad)) end) end
end
'''

# (id, kode tombol, x, y relatif, bentuk)
ART_PAD_TOMBOL = [("up", 38, 0.12, 0.62, "atas"), ("down", 40, 0.12, 0.88, "bawah"), ("left", 37, 0.05, 0.75, "kiri"),
                  ("right", 39, 0.19, 0.75, "kanan"), ("ok", 13, 0.90, 0.78, "ok"), ("batal", 2, 0.80, 0.88, "silang"),
                  ("lewati", 17, 0.93, 0.56, "lewati")]


def _png_rgba(w, h, piksel):
    """PNG RGBA tanpa pustaka gambar. piksel: bytes/bytearray panjang w*h*4."""
    baris = b"".join(b"\x00" + bytes(piksel[y * w * 4:(y + 1) * w * 4]) for y in range(h))

    def potong(jenis, data):
        return struct.pack(">I", len(data)) + jenis + data + struct.pack(">I", zlib.crc32(jenis + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + potong(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + potong(b"IDAT", zlib.compress(baris, 9)) + potong(b"IEND", b""))


def _di_segitiga(px, py, a, b, c):
    def s(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
    d1, d2, d3 = s((px, py), a, b), s((px, py), b, c), s((px, py), c, a)
    neg = d1 < 0 or d2 < 0 or d3 < 0
    pos = d1 > 0 or d2 > 0 or d3 > 0
    return not (neg and pos)


def _art_bentuk(bentuk, u, v):
    """Titik (u, v) di -1..1 masuk simbol tombol?"""
    k = 0.42
    tri = {"atas": ((0, -k), (k, k * 0.7), (-k, k * 0.7)), "bawah": ((0, k), (-k, -k * 0.7), (k, -k * 0.7)),
           "kiri": ((-k, 0), (k * 0.7, -k), (k * 0.7, k)), "kanan": ((k, 0), (-k * 0.7, k), (-k * 0.7, -k))}
    if bentuk in tri:
        return _di_segitiga(u, v, *tri[bentuk])
    if bentuk == "ok":
        r = (u * u + v * v) ** 0.5
        return 0.24 <= r <= 0.40
    if bentuk == "silang":
        return (abs(u - v) < 0.11 or abs(u + v) < 0.11) and abs(u) < 0.36 and abs(v) < 0.36
    if bentuk == "lewati":
        return (_di_segitiga(u, v, (-0.05, 0), (-0.45, -0.32), (-0.45, 0.32))
                or _di_segitiga(u, v, (0.40, 0), (0.0, -0.32), (0.0, 0.32)))
    return False


def art_png_tombol(bentuk, d):
    """Gambar tombol bulat putih tembus pandang dengan simbol gelap, d x d piksel (dihaluskan 3x3)."""
    px = bytearray(d * d * 4)
    for y in range(d):
        for x in range(d):
            luar = simbol = 0
            for sy in (0.17, 0.5, 0.83):
                for sx in (0.17, 0.5, 0.83):
                    u, v = (x + sx) / d * 2 - 1, (y + sy) / d * 2 - 1
                    if u * u + v * v <= 0.94:
                        luar += 1
                        if _art_bentuk(bentuk, u, v):
                            simbol += 1
            if luar:
                i = (y * d + x) * 4
                g = 255 - int(215 * simbol / luar)
                px[i:i + 4] = bytes((g, g, g, int(210 * luar / 9)))
    return _png_rgba(d, d, px)


def _art_baca_file(pr, nama):
    """Isi berkas di arsip PFS (versi terakhir menang) -> (bytes, dasar, versi_pfs) atau (None, None, None)."""
    hasil = (None, None, None)
    for dasar, _no, f, p in art_arsip(pr):
        try:
            ver, ents, kunci = pfs_indeks(p)
        except Exception:
            continue
        for n, off, size in ents:
            if n.lower() == nama.lower():
                hasil = (pfs_baca(p, off, size, kunci), dasar, ver)
    return hasil


def art_ukuran_layar(pr):
    """(lebar, tinggi) dari system.ini (WIDTH / HEIGHT); bawaan 1280x720."""
    raw, _d, _v = _art_baca_file(pr, "system.ini")
    w = h = None
    if raw:
        teks = raw.decode("utf-8", "replace") if raw[:3] != b"\xef\xbb\xbf" else raw[3:].decode("utf-8", "replace")
        for baris in teks.splitlines():
            m = re.match(r"\s*(WIDTH|HEIGHT)\s*=\s*(\d+)", baris, re.I)
            if m:
                if m.group(1).upper() == "WIDTH":
                    w = int(m.group(2))
                else:
                    h = int(m.group(2))
    return (w or 1280, h or 720)


def art_pad_berkas(pr):
    """Berkas gamepad untuk arsip patch: {nama: (bytes, versi_pfs)}, dasar arsip init.lua. ({}, None) bila tidak bisa."""
    raw, dasar, ver = _art_baca_file(pr, "system/init.lua")
    if raw is None:
        return {}, None
    if raw[:4] == b"\x1bLua":
        print("  [i] system/init.lua game ini berbentuk bytecode Lua: gamepad layar tidak bisa disisipkan.")
        return {}, None
    if b"ngerti_pad_bingkai" in raw:
        return {}, None                          # sudah terpasang (arsip lama buatan pengguna)
    w, h = art_ukuran_layar(pr)
    r = max(24, int(min(w, h) * 0.065))
    tombol, files = [], {}
    for tid, kunci, x, y, bentuk in ART_PAD_TOMBOL:
        nama = f"system/ngerti_pad/{tid}.png"
        files[nama] = (art_png_tombol(bentuk, 2 * r), ver)
        tombol.append('{key = %d, x = %d, y = %d, file = "%s"}' % (kunci, int(x * w), int(y * h), nama))
    lua = (ART_PAD_LUA.replace("__W__", str(w)).replace("__H__", str(h)).replace("__R__", str(r))
           .replace("__TOMBOL__", "{" + ", ".join(tombol) + "}"))
    bom = b"\xef\xbb\xbf" if raw[:3] == b"\xef\xbb\xbf" else b""
    isi = raw[len(bom):]
    files["system/init.lua"] = (bom + lua.encode("ascii") + b"\n" + isi, ver)
    return files, dasar
