# Bagian dari penerjemah.py (unreal_aset). Jangan diimpor sendiri (lihat BAGIAN di penerjemah.py).
# ==========================================================
# UNREAL: teks di dalam aset (.uasset/.uexp/.umap) dan wadah IoStore (.utoc/.ucas)
#   FText  = tanda (u32) + jenis riwayat (u8, 0 = dasar) + namespace + kunci + teks sumber. Saat game jalan teksnya dicari di
#            .locres menurut namespace + kunci, jadi terjemahannya cukup ditaruh di .locres tambahan; asetnya tidak disentuh.
#   StringTable = namespace + jumlah + (kunci, teks)...; ikut .locres juga.
#   FString (StrProperty) tidak lewat lokalisasi: asetnya ditulis ulang (hanya untuk aset .pak / lepas).
# Bentuknya sama dari UE 4.12 sampai 5.7, dengan atau tanpa nama properti (unversioned).
# ==========================================================
UE_ASET_MAGIC = 0x9E2A83C1
_UE_LEWATI_NAMA = re.compile(r"(?i)(?:^|/)(?:T|TX|SM|SK|SKM|SKEL|M|MI|MF|MM|MPC|A|AM|AS|ABP|BS|AO|PHYS|PA|NS|NE|P|PS|S|SC|SW|FX|HDR|LS|RT|CT|IMC|IA|GA|"
                             r"Tex|Mat|Anim|Mesh)_[^/]*\.(?:uasset|uexp|umap)$|/(?:Textures?|Materials?|Meshes|Animations?|Sounds?|Audio|Effects|"
                             r"Particles|Niagara|WwiseAudio)/[^/]*$|(?:^|/)Engine/|_BuiltData\.")
_UE_KELAS_LEWATI = {b"Texture2D", b"TextureCube", b"StaticMesh", b"SkeletalMesh", b"AnimSequence", b"SoundWave", b"Material", b"MaterialInstanceConstant",
                    b"PhysicsAsset", b"Skeleton", b"NiagaraSystem", b"ParticleSystem", b"ShaderCodeLibrary", b"MapBuildDataRegistry", b"FontFace"}
_UE_CONTOH = {"text block", "button", "rich text block", "text", "new text", "label", "enter text", "enter text...", "hello world", "lorem ipsum",
              "placeholder", "default", "none", "null", "title", "string", "debug"}


def ue_fstr_di(b, p):
    """FString di p -> (teks, posisi sesudahnya) atau None bila bukan FString yang sah."""
    if p < 0 or p + 4 > len(b):
        return None
    n = struct.unpack_from("<i", b, p)[0]
    if n == 0:
        return "", p + 4
    if 0 < n <= 1 << 20:
        q = p + 4 + n
        if q > len(b) or b[q - 1] or b.find(0, p + 4, q - 1) >= 0:
            return None
        return bytes(b[p + 4:q - 1]).decode("latin-1"), q
    if -(1 << 20) <= n < 0:
        q = p + 4 - 2 * n
        if q > len(b) or b[q - 2:q] != b"\0\0":
            return None
        try:
            t = bytes(b[p + 4:q - 2]).decode("utf-16-le", "surrogatepass")
        except UnicodeDecodeError:
            return None
        return (t, q) if "\0" not in t else None
    return None


_RE_UE_FTEXT = re.compile(rb"\x00(?:\x00{4}|\x01\x00{4}|[\x02-\x7f]\x00{3}[\x20-\x7e]{1,126}\x00)[\x02-\x7f]\x00{3}[\x21-\x7e][\x20-\x7e]{0,125}\x00")
_RE_UE_KISMET = re.compile(rb"\x29\x01(?:\x1f([^\x00]{1,4000})\x00|\x34((?:(?!\x00\x00)[\s\S]{2}){1,4000})\x00\x00)\x1f([\x21-\x7e][\x20-\x7e]{0,120})\x00\x1f([\x20-\x7e]{0,120})\x00")


def ue_teks_ftext(b):
    """Semua FText berkunci di data aset -> [(namespace, kunci, teks, mulai, akhir)]. Termasuk teks di kode Blueprint."""
    out = []
    p = 0
    while True:
        m = _RE_UE_FTEXT.search(b, p)
        if not m:
            break
        p = m.start() + 1
        a = ue_fstr_di(b, m.start() + 1)
        k = a and ue_fstr_di(b, a[1])
        if not k or k[1] != m.end() or m.start() < 4 or struct.unpack_from("<I", b, m.start() - 4)[0] > 0x1F or b[m.start() - 4] == 0x0B:      # 0x0B: rujukan StringTable
            continue
        s = ue_fstr_di(b, k[1])
        if not s or not s[0]:
            continue
        out.append((a[0], k[0], s[0], m.start() - 4, s[1]))
        p = s[1]
    if b"\x29\x01" in b:
        for m in _RE_UE_KISMET.finditer(b):
            t = m.group(1).decode("latin-1") if m.group(1) is not None else m.group(2).decode("utf-16-le", "replace")
            out.append((m.group(4).decode(), m.group(3).decode(), t, m.start(), m.end()))
    return out


def ue_teks_stringtable(b, mulai=0):
    """StringTable di data ekspor -> (namespace, [(kunci, teks)], akhir) atau None. Letaknya sesudah properti kosong, jadi dicari."""
    for p in range(mulai, min(len(b) - 12, mulai + 256)):
        ns = ue_fstr_di(b, p)
        if not ns or not ns[0] or len(ns[0]) > 200 or not ns[0].isprintable() or ns[1] + 4 > len(b):
            continue
        n = struct.unpack_from("<i", b, ns[1])[0]
        if not 0 < n < 500000:
            continue
        q, isi = ns[1] + 4, []
        for _ in range(n):
            k = ue_fstr_di(b, q)
            v = k and ue_fstr_di(b, k[1])
            if not v or not k[0]:
                break
            isi.append((k[0], v[0]))
            q = v[1]
        if len(isi) == n:
            return ns[0], isi, q
    return None


class UeAset:
    """Kepala paket .uasset (UE 4.12–5.7, matang/cooked): nama, impor, ekspor. Dipakai untuk memilih aset dan menulis ulang FString."""

    def __init__(self, b, panjang_uexp=0):
        self.b = b
        if len(b) < 64 or struct.unpack_from("<I", b)[0] != UE_ASET_MAGIC:
            raise ValueError("bukan .uasset")
        lf = struct.unpack_from("<i", b, 4)[0]
        if not -9 <= lf <= -5:
            raise ValueError(f"kepala .uasset versi {lf} belum dikenal")
        self.legacy, u4 = lf, struct.unpack_from("<i", b, 12)[0]
        r = _UeBaca(b, 16)
        self.ue5 = r.i32() if lf <= -8 else 0
        r.i32()                                            # lisensi
        self.bernama = u4 != 0                             # versi tertulis: nama properti tersimpan
        for hash_dulu in ((True, False) if lf <= -9 else (False,)):
            r2 = _UeBaca(b, r.p)
            try:
                if hash_dulu:
                    r2.ambil(20)
                    self.kepala = r2.i32()
                nv = r2.i32()
                if not 0 <= nv < 2000:
                    continue
                r2.ambil(20 * nv)
                if not hash_dulu:
                    self.kepala = r2.i32()
                if not 64 <= self.kepala <= len(b):
                    continue
                r2.fstr()
                self.bendera = r2.u32()
                if self._bagian(r2.p):
                    break
            except (ValueError, struct.error, IndexError):
                continue
        else:
            raise ValueError("susunan kepala .uasset tidak dikenal")
        self.unversioned = bool(self.bendera & 0x2000)
        self._nama()
        self._ekspor()

    def _bagian(self, p):
        """Letak tabel sesudah PackageFlags; bagian tambahan UE5 dicoba satu per satu sampai urutannya masuk akal."""
        b = self.b
        for soft in ((0, 1) if self.legacy <= -8 else (0,)):
            for lok in (0, 1):
                for sel in ((0, 1) if soft else (0,)):
                    for meta in ((0, 1) if soft else (0,)):
                        r = _UeBaca(b, p)
                        try:
                            nn, no = r.i32(), r.i32()
                            if soft:
                                r.ambil(8)
                            if lok:
                                r.fstr()
                            r.ambil(8)
                            ne, eo, ni, io_ = r.i32(), r.i32(), r.i32(), r.i32()
                            if sel:
                                r.ambil(16)
                            if meta:
                                r.i32()
                            dep = r.i32()
                        except (ValueError, struct.error):
                            continue
                        if not (0 < nn < 1 << 22 and 0 < no < io_ < eo < self.kepala and (not dep or eo < dep <= self.kepala) and 0 < ne < 1 << 20 and 0 < ni < 1 << 20):
                            continue
                        if (eo - io_) % ni or not 28 <= (eo - io_) // ni <= 48:
                            continue
                        eks = self._tabel_ekspor(eo, ne, (dep - eo) // ne if dep and not (dep - eo) % ne else 0)
                        if not eks:
                            continue
                        self.n_nama, self.o_nama, self.n_eks, self.o_eks, self.n_imp, self.o_imp = nn, no, ne, eo, ni, io_
                        self.u_eks, self.d_eks, self.f_eks = eks
                        self.u_imp, self.akhir_ringkas = (eo - io_) // ni, no
                        return True
        return False

    def _tabel_ekspor(self, eo, ne, u):
        """(ukuran baris, letak ukuran+offset data, bentuknya). Data ekspor harus berurutan tanpa celah mulai dari ujung kepala."""
        for uk in ((u,) if 72 <= u <= 128 else ()) + (104, 100, 96, 92, 112, 72, 76, 80, 88, 108, 116, 120):
            for d, f in ((28, "<qq"), (28, "<ii"), (24, "<ii")):
                if eo + uk * ne > len(self.b):
                    continue
                v = [struct.unpack_from(f, self.b, eo + uk * i + d) for i in range(ne)]
                if all(0 <= n < 1 << 32 and self.kepala - 4 <= o < 1 << 33 for n, o in v) and min(o for _, o in v) <= self.kepala + 4 and \
                        (ne < 2 or sum(1 for (n, o), (_, o2) in zip(sorted(v, key=lambda x: x[1]), sorted(v, key=lambda x: x[1])[1:]) if o + n == o2) >= 0.8 * (ne - 1)):
                    return uk, d, f
        return None

    def _nama(self):
        r = _UeBaca(self.b, self.o_nama)
        self.nama = []
        for _ in range(self.n_nama):
            self.nama.append(r.fstr())
            r.ambil(4)                                     # dua hash 16 bit

    def nm(self, p, b=None):
        i, n = struct.unpack_from("<ii", b if b is not None else self.b, p)
        if not 0 <= i < len(self.nama) or n < 0:
            raise ValueError("nama di luar daftar")
        return self.nama[i] + (f"_{n - 1}" if n else "")

    def _ekspor(self):
        self.impor = [self.nm(self.o_imp + self.u_imp * i + 20) for i in range(self.n_imp)]
        self.ekspor = []
        for i in range(self.n_eks):
            p = self.o_eks + self.u_eks * i
            kls = struct.unpack_from("<i", self.b, p)[0]
            uk, off = struct.unpack_from(self.f_eks, self.b, p + self.d_eks)
            self.ekspor.append({"kelas": self.impor[-kls - 1] if kls < 0 and -kls <= len(self.impor) else "", "ukuran": uk, "offset": off,
                                "nama": self.nm(p + (16 if self.d_eks == 28 else 12)), "p": p + self.d_eks})


# ---------- properti bernama (versioned): FString di dalamnya beserta letak ukuran yang membungkusnya
_UE_STRUCT_BINER = {"Vector", "Vector2D", "Vector4", "Rotator", "Quat", "Guid", "Color", "LinearColor", "IntPoint", "IntVector", "Box", "Box2D", "Transform",
                    "DateTime", "Timespan", "FrameNumber", "SoftObjectPath", "SoftClassPath", "GameplayTagContainer", "Plane", "Matrix", "RichCurveKey",
                    "MovieSceneFrameRange", "PerPlatformFloat", "PerPlatformInt", "PerPlatformBool", "SkeletalMeshSamplingLODBuiltData", "ColorMaterialInput",
                    "ExpressionInput", "ScalarMaterialInput", "VectorMaterialInput", "SimpleCurveKey", "NavAgentSelector", "MovieSceneEvaluationFieldEntityTree"}


class _UeTag:
    """Jalan di atas FPropertyTag; daf = [(jalur, posisi FString, akhir, teks, [posisi ukuran])]."""

    def __init__(self, aset, b):
        self.a, self.b, self.daf = aset, b, []

    def props(self, p, akhir, jalur, uk, n=0):
        a, b = self.a, self.b
        while True:
            if p + 8 > akhir or n > 24:
                raise ValueError("properti terpotong")
            nama = a.nm(p, b)
            if nama == "None":
                return p + 8
            tipe = a.nm(p + 8, b)
            ukuran = struct.unpack_from("<i", b, p + 16)[0]
            pu, p = p + 16, p + 24
            extra = None
            if tipe == "StructProperty":
                extra = a.nm(p, b)
                p += 24
            elif tipe == "BoolProperty":
                p += 1
            elif tipe in ("ByteProperty", "EnumProperty", "ArrayProperty", "SetProperty"):
                extra = a.nm(p, b)
                p += 8
            elif tipe == "MapProperty":
                extra = (a.nm(p, b), a.nm(p + 8, b))
                p += 16
            p += 17 if b[p] else 1
            if ukuran < 0 or p + ukuran > akhir:
                raise ValueError("ukuran properti tidak cocok")
            self.nilai(tipe, extra, p, p + ukuran, jalur + "." + re.sub(r"_\d+_[0-9A-F]{32}$", "", nama) if jalur else nama, uk + [pu], n)
            p += ukuran

    def _str(self, p, akhir, jalur, uk):
        s = ue_fstr_di(self.b, p)
        if not s or s[1] > akhir:
            raise ValueError("FString tidak sah")
        if s[0].strip():
            self.daf.append((jalur, p, s[1], s[0], tuple(uk)))
        return s[1]

    def nilai(self, tipe, extra, p, akhir, jalur, uk, n):
        b = self.b
        if tipe == "StrProperty":
            self._str(p, akhir, jalur, uk)
        elif tipe == "TextProperty":
            # tanpa kunci (culture invariant): riwayat -1 + ada (u32) + FString
            if akhir - p > 9 and b[p + 4] == 0xFF and struct.unpack_from("<I", b, p + 5)[0] == 1:
                self._str(p + 9, akhir, jalur + "<teks>", uk)
        elif tipe == "StructProperty":
            if extra not in _UE_STRUCT_BINER and akhir - p >= 8:
                k = len(self.daf)
                try:
                    if self.props(p, akhir, jalur, uk, n + 1) != akhir:
                        del self.daf[k:]
                except (ValueError, struct.error, IndexError):
                    del self.daf[k:]
        elif tipe in ("ArrayProperty", "SetProperty"):
            q = p
            if tipe == "SetProperty":
                q += 4                                     # elemen yang dihapus
            jml = struct.unpack_from("<i", b, q)[0]
            q += 4
            if extra == "StrProperty":
                for _ in range(jml):
                    q = self._str(q, akhir, jalur + "[]", uk)
            elif extra == "StructProperty" and tipe == "ArrayProperty" and jml:
                st = self.a.nm(q + 24, b)
                pu = q + 16
                q += 24 + 24
                q += 17 if b[q] else 1
                if st not in _UE_STRUCT_BINER:
                    k = len(self.daf)
                    try:
                        for _ in range(jml):
                            q = self.props(q, akhir, jalur + "[]", uk + [pu], n + 1)
                    except (ValueError, struct.error, IndexError):
                        del self.daf[k:]
        elif tipe == "MapProperty":
            q = p + 4
            jml = struct.unpack_from("<i", b, q)[0]
            q += 4
            kt, vt = extra
            if kt in ("StrProperty", "NameProperty", "IntProperty") and vt in ("StrProperty", "NameProperty", "IntProperty"):
                for _ in range(jml):
                    for t, j in ((kt, "{kunci}"), (vt, "{}")):
                        q = self._str(q, akhir, jalur + j, uk) if t == "StrProperty" else q + (8 if t == "NameProperty" else 4)


def ue_str_bernama(aset, uexp, i):
    """FString di ekspor ke-i (aset bernama). -> [(jalur, posisi di uexp, akhir, teks, posisi ukuran)]"""
    e = aset.ekspor[i]
    a = e["offset"] - aset.kepala
    z = a + e["ukuran"]
    t = _UeTag(aset, uexp)
    if e["kelas"] in ("Function", "StringTable") or e["kelas"].encode() in _UE_KELAS_LEWATI:
        return []
    p = t.props(a, z, "", [])
    if e["kelas"].endswith("DataTable") and p + 8 <= z:
        p += 4 if not struct.unpack_from("<i", uexp, p)[0] else 20                     # penanda Guid objek
        n = struct.unpack_from("<i", uexp, p)[0]
        p += 4
        if 0 <= n < 1 << 20:
            for _ in range(n):
                p = t.props(p + 8, z, "baris", [])
    return t.daf


def ue_str_mentah(aset, uexp, i, tutup):
    """Aset tanpa nama properti: FString dicari dari bentuknya di luar rentang `tutup` (FText). Tidak ada ukuran bersarang di bentuk ini,
    jadi panjangnya boleh berubah asal tabel ekspor ikut diperbarui."""
    e = aset.ekspor[i]
    a = e["offset"] - aset.kepala
    z = a + e["ukuran"]
    if e["kelas"] in ("Function", "StringTable", "BlueprintGeneratedClass", "WidgetBlueprintGeneratedClass") or e["kelas"].encode() in _UE_KELAS_LEWATI:
        return []
    out = []
    for m in re.finditer(rb"(?=[\x04-\xff][\x00-\x07]\x00\x00[\x20-\x7e\xa0-\xff\r\n]{3}|[\x00-\xff][\xf8-\xff]\xff\xff[\s\S]{4})", uexp[a:z]):
        p = a + m.start()
        s = ue_fstr_di(uexp, p)
        if not s or s[1] > z or len(s[0]) < 2 or not all(c.isprintable() or c in "\r\n\t" for c in s[0]):
            continue
        if any(x <= p < y or x < s[1] <= y for x, y in tutup) or (out and p < out[-1][2]):
            continue
        out.append(("<teks>" if p >= 5 and uexp[p - 5:p] == b"\xff\1\0\0\0" else "", p, s[1], s[0], ()))
    return out


def ue_aset_ganti(uasset, uexp, ganti):
    """ganti: {indeks ekspor: {posisi: (akhir, teks baru, posisi ukuran)}} -> (uasset, uexp) baru. Ukuran properti yang membungkus,
    ukuran & letak ekspor, dan letak data curah (bulk) ikut diperbarui; bagian lain disalin utuh."""
    a = UeAset(uasset)
    semua, tambah_uk = [], {}
    beda_eks = [0] * len(a.ekspor)
    for i, g in ganti.items():
        for p, (z, t, uk) in g.items():
            baru = _ue_fstr(t)
            semua.append((p, z, baru))
            d = len(baru) - (z - p)
            beda_eks[i] += d
            for q in uk:
                tambah_uk[q] = tambah_uk.get(q, 0) + d
    isi = bytearray(uexp)
    for q, d in tambah_uk.items():
        struct.pack_into("<i", isi, q, struct.unpack_from("<i", isi, q)[0] + d)
    out, i0 = [], 0
    for p, z, baru in sorted(semua):
        out += [bytes(isi[i0:p]), baru]
        i0 = z
    out.append(bytes(isi[i0:]))
    hasil = b"".join(out)
    kep = bytearray(uasset)
    tepi = sorted((p, len(b) - (z - p)) for p, z, b in semua)
    for i, e in enumerate(a.ekspor):
        geser = sum(d for p, d in tepi if p + a.kepala < e["offset"])
        struct.pack_into(a.f_eks, kep, e["p"], e["ukuran"] + beda_eks[i], e["offset"] + geser)
    total = sum(d for _, d in tepi)
    if total:
        akhir = max(e["offset"] + e["ukuran"] for e in a.ekspor)
        for q in range(24, a.akhir_ringkas - 8):           # BulkDataStartOffset = akhir data ekspor
            if struct.unpack_from("<q", kep, q)[0] == akhir:
                struct.pack_into("<q", kep, q, akhir + total)
                break
    return bytes(kep), hasil


# ============================================================ IoStore (.utoc + .ucas)
UE_TOC_MAGIC = b"-==--==--==--==-"


class UeToc:
    """Daftar isi .utoc. berkas: {path: indeks chunk}. ValueError bila dienkripsi/format baru; self.metode = nama kompresi."""

    def __init__(self, path, buka=None):
        self._buka, self._jendela = buka, {}                 # buka(path): .ucas besar yang tetap di dalam APK/OBB
        with open(path, "rb") as f:
            b = f.read()
        if b[:16] != UE_TOC_MAGIC:
            raise ValueError("bukan .utoc Unreal")
        self.versi = b[16]
        (kep, n, nb, ub, nm, lm, self.blok, dirn, self.n_bagian) = struct.unpack_from("<9I", b, 20)
        self.bendera = b[80]
        benih, = struct.unpack_from("<I", b, 84)
        self.u_bagian = struct.unpack_from("<Q", b, 88)[0] or 1 << 62
        tanpa = struct.unpack_from("<I", b, 96)[0] if self.versi >= 5 else 0
        if self.versi > 9 or ub != 12:
            raise ValueError(f"format .utoc versi {self.versi} belum dikenal")
        p = kep
        self.id = [b[p + 12 * i:p + 12 * i + 12] for i in range(n)]
        p += 12 * n
        self.ol = [(int.from_bytes(b[p + 10 * i:p + 10 * i + 5], "big"), int.from_bytes(b[p + 10 * i + 5:p + 10 * i + 10], "big")) for i in range(n)]
        p += 10 * n
        if self.versi >= 4:
            p += 4 * benih
        if self.versi >= 5:
            p += 4 * tanpa
        self._blok = b[p:p + 12 * nb]
        p += 12 * nb
        self.metode = [""] + [b[p + lm * i:p + lm * i + lm].split(b"\0")[0].decode("latin-1").lower() for i in range(nm)]
        p += lm * nm
        if self.bendera & 4:
            h = struct.unpack_from("<i", b, p)[0]
            p += 4 + 2 * h + 20 * nb
        self.berkas, self.mount = {}, ""
        self.terkunci = bool(self.bendera & 2)
        if self.bendera & 8 and dirn and not self.terkunci:
            self._direktori(b[p:p + dirn])
        self.ucas = path[:-5] + ".ucas"

    def _direktori(self, d):
        r = _UeBaca(d)
        self.mount = r.fstr()
        dr = [struct.unpack("<4I", r.ambil(16)) for _ in range(r.u32())]
        fl = [struct.unpack("<3I", r.ambil(12)) for _ in range(r.u32())]
        st = [r.fstr() for _ in range(r.u32())]
        X = 0xFFFFFFFF
        tumpuk = [(0, "")] if dr else []
        while tumpuk:
            i, akar = tumpuk.pop()
            nm, anak, sdr, f = dr[i]
            j = akar + (st[nm] + "/" if nm != X else "")
            while f != X:
                self.berkas[j + st[fl[f][0]]] = fl[f][2]
                f = fl[f][1]
            if sdr != X:
                tumpuk.append((sdr, akar))
            if anak != X:
                tumpuk.append((anak, j))

    def bagian(self, i):
        return self.ucas if not i else f"{self.ucas[:-5]}_s{i}.ucas"

    def _baca_ucas(self, p, o, n):
        if not os.path.exists(p) and self._buka and os.path.exists(p + ".octref"):
            f = self._jendela.get(p)
            if f is None:
                f = self._jendela[p] = self._buka(p)
            return f.baca(o, n)
        with open(p, "rb") as f:
            f.seek(o)
            return f.read(n)

    def baca(self, i, buka=None):
        off, n = self.ol[i]
        a, z = off // self.blok, (off + max(n, 1) - 1) // self.blok
        out = []
        for k in range(a, z + 1):
            q = self._blok[12 * k:12 * k + 12]
            o, uk, asli, met = int.from_bytes(q[:5], "little"), int.from_bytes(q[5:8], "little"), int.from_bytes(q[8:11], "little"), q[11]
            b = self._baca_ucas(self.bagian(o // self.u_bagian), o % self.u_bagian, uk)
            if len(b) != uk:
                raise ValueError("berkas .ucas terpotong")
            out.append(ue_buka_blok(self.metode[met] if met < len(self.metode) else "?", b, asli) if met else b[:asli])
        s = b"".join(out)
        return s[off - a * self.blok:off - a * self.blok + n]


class UeKompresiBelumAda(ValueError):
    """Kompresi sah yang pembukanya belum ada di aplikasi (bukan terkunci)."""


def ue_buka_blok(nama, b, asli):
    nama = (nama or "").lower()
    if nama in ("zlib", "gzip"):
        return zlib.decompress(b, 47)
    inti = inti_rust()
    if nama == "lz4":
        if inti and inti.ada("lz4_buka_ke"):
            t = bytearray(asli)
            if inti.lz4_buka_ke(b, t) != asli:
                raise ValueError("blok LZ4 rusak")
            return bytes(t)
        import lz4.block
        return bytes(lz4.block.decompress(b, uncompressed_size=asli))
    if nama == "zstd":
        if inti and inti.ada("zstd_buka"):
            return bytes(inti.zstd_buka(b, asli))
        raise UeKompresiBelumAda("kompresi Zstd butuh inti Rust aplikasi")
    if nama.startswith("oodle") and inti and inti.ada("oodle_buka"):
        try:
            return bytes(inti.oodle_buka(b, asli))
        except ValueError:
            raise ValueError("blok Oodle rusak") from None
    raise UeKompresiBelumAda(f"dikemas dengan kompresi {'Oodle' if nama.startswith('oodle') else nama or '?'} yang pembukanya belum ada di NgertiGame")


# ---------- paket di dalam wadah IoStore: kepalanya ringkas ("zen"), tanpa tabel impor .uasset biasa
class UeZen:
    """Kepala paket IoStore (UE 4.26-5.7). ekspor/kepala/unversioned berisi hal yang sama dengan UeAset, jadi pencari FString yang
    sama dipakai. vk = versi kepala wadah (0 = UE4, 1 = 5.0, 2 = 5.1-5.2, 3 = 5.3-5.4, 4-5 = 5.5 ke atas)."""

    def __init__(self, b, vk, kelas=None):
        self.b, self.vk = b, vk
        u = lambda p: struct.unpack_from("<i", b, p)[0]
        if vk <= 0:
            nm = u(0)
            bendera, _ck, no, nn = struct.unpack_from("<IIii", b, 16)
            io_, eo, bo, go, gn = struct.unpack_from("<5i", b, 40)
            self.kepala, akhir_eks = go + gn, bo
            r = _UeBaca(b, no)
            self.nama = []
            while r.p < no + nn:
                self.nama.append(self._nama1(r, r.ambil(2), True))
        else:
            bervers, self.kepala, nm = struct.unpack_from("<IIi", b, 0)
            bendera, _ck, _ho, io_, eo, bo, go = struct.unpack_from("<II5i", b, 16)
            p = 44 + (8 if vk >= 3 else 0)
            if bervers:
                p += 16
                p += 4 + 20 * u(p)
            akhir_eks = bo
            if vk >= 5:
                akhir_eks = u(p)
                p += 8
            r = _UeBaca(b, p)
            n = r.u32()
            if n > 1 << 20:
                raise ValueError("daftar nama paket rusak")
            r.ambil(12 + 8 * n if n else 0)
            kep = [r.ambil(2) for _ in range(n)]
            self.nama = [self._nama1(r, k) for k in kep]
        if not 40 < self.kepala <= len(b) or not 0 < io_ <= eo <= akhir_eks <= self.kepala or (akhir_eks - eo) % 72:
            raise ValueError("kepala paket IoStore tidak dikenal")
        self.o_eks, self.n_eks, self.bendera, self.berversi = eo, (akhir_eks - eo) // 72, bendera, bool(vk > 0 and bervers)
        self.unversioned = bool(bendera & 0x2000)
        self.bernama = not self.unversioned
        self.paket = self.nama[nm & 0x3FFFFFFF] if (nm & 0x3FFFFFFF) < len(self.nama) else ""
        self.berkas_bagian = []                            # (letak SerialOffset, entri awal, jumlah)
        q = bo
        if vk <= 0:
            jml = 0
            while jml < 2 * self.n_eks:
                a, n = struct.unpack_from("<II", b, q)
                if a != jml or not n or n > 2 * self.n_eks - jml:
                    raise ValueError("susunan bundel ekspor tidak dikenal")
                jml += n
                q += 8
        elif vk < 3:
            jml, g = 0, go
            while jml < 2 * self.n_eks:
                so, a, n = struct.unpack_from("<QII", b, g)
                if a != jml or not n or n > 2 * self.n_eks - jml:
                    raise ValueError("susunan bundel ekspor tidak dikenal")
                self.berkas_bagian.append((g, so))
                jml += n
                g += 16
        baris = [struct.unpack_from("<QQII4Q", b, eo + 72 * i) for i in range(self.n_eks)]
        letak = [None] * self.n_eks
        if vk >= 3:
            letak = [self.kepala + x[0] for x in baris]
        else:                                              # data berurutan menurut perintah Serialize
            pos = self.kepala
            for i in range(2 * self.n_eks):
                no, jenis = struct.unpack_from("<II", b, q + 8 * i)
                if jenis == 1:
                    if no >= self.n_eks:
                        raise ValueError("susunan bundel ekspor tidak dikenal")
                    letak[no] = pos
                    pos += baris[no][1]
        self.ekspor = []
        for i, x in enumerate(baris):
            if letak[i] is None or letak[i] + x[1] > len(b):
                raise ValueError("data ekspor di luar paket")
            k = x[5]
            self.ekspor.append({"kelas": (kelas or {}).get(k) or f"kelas-{k:x}", "ukuran": x[1], "offset": letak[i], "p": eo + 72 * i, "matang": x[0],
                                "nama": self.nama[x[2] & 0x3FFFFFFF] if (x[2] & 0x3FFFFFFF) < len(self.nama) else ""})

    @staticmethod
    def _nama1(r, k, rata=False):
        n = int.from_bytes(k, "big")
        if n & 0x8000:
            if rata and r.p & 1:
                r.ambil(1)
            return r.ambil(2 * (n & 0x7FFF)).decode("utf-16-le", "replace")
        return r.ambil(n).decode("latin-1")

    def nm(self, p, b=None):
        i, n = struct.unpack_from("<ii", b if b is not None else self.b, p)
        if not 0 <= i < len(self.nama) or n < 0:
            raise ValueError("nama di luar daftar")
        return self.nama[i] + (f"_{n - 1}" if n else "")


def ue_zen_ganti(z, ganti):
    """Seperti ue_aset_ganti, untuk paket IoStore: -> isi chunk baru. Ukuran dan letak semua ekspor (dan bundelnya) ikut digeser."""
    semua, tambah_uk, beda_eks = [], {}, [0] * len(z.ekspor)
    for i, g in ganti.items():
        for p, (a, t, uk) in g.items():
            baru = _ue_fstr(t)
            semua.append((p + z.kepala, a + z.kepala, baru))
            beda_eks[i] += len(baru) - (a - p)
            for q in uk:
                tambah_uk[q + z.kepala] = tambah_uk.get(q + z.kepala, 0) + len(baru) - (a - p)
    isi = bytearray(z.b)
    for q, d in tambah_uk.items():
        struct.pack_into("<i", isi, q, struct.unpack_from("<i", isi, q)[0] + d)
    for i, e in enumerate(z.ekspor):
        geser = sum(d for x, d in zip(z.ekspor, beda_eks) if x["matang"] < e["matang"])
        struct.pack_into("<QQ", isi, e["p"], e["matang"] + geser, e["ukuran"] + beda_eks[i])
    for g, so in z.berkas_bagian:
        struct.pack_into("<Q", isi, g, so + sum(d for x, d in zip(z.ekspor, beda_eks) if x["offset"] < z.kepala + so))
    out, i0 = [], 0
    for p, a, baru in sorted(semua):
        out += [bytes(isi[i0:p]), baru]
        i0 = a
    return b"".join(out) + bytes(isi[i0:])


UE_KEPALA_WADAH = 0x496F436E


class UeKepalaWadah:
    """Chunk ContainerHeader: daftar paket + catatan pemuatannya. Dibaca untuk menyalin catatan paket yang diganti ke wadah patch."""
    _BENTUK = {0: (24, 32), 1: (8, 24), 2: (8, 24)}

    def __init__(self, b):
        r = _UeBaca(b)
        self.versi = 0
        if struct.unpack_from("<I", b)[0] == UE_KEPALA_WADAH:
            r.u32()
            self.versi = r.u32()
            if self.versi > 5:
                raise ValueError(f"kepala wadah IoStore versi {self.versi} belum dikenal")
        r.ambil(8)
        if self.versi < 2:
            r.u32()
        if self.versi <= 0:
            r.ambil(r.u32())
            r.ambil(r.u32())
        ids = [r.ambil(8) for _ in range(r.u32())]
        s = r.ambil(r.u32())
        dalam, uk = self._BENTUK.get(self.versi, (0, 16))
        self.entri = {}
        for i, x in enumerate(ids):
            o = i * uk
            n, j = struct.unpack_from("<II", s, o + dalam)
            impor = s[o + dalam + j:o + dalam + j + 8 * n] if n else b""
            sh = b""
            if self.versi > 0:
                n, j = struct.unpack_from("<II", s, o + dalam + 8)
                sh = s[o + dalam + 8 + j:o + dalam + 8 + j + 20 * n] if n else b""
            self.entri[x] = [s[o:o + dalam], impor, sh]

    def tulis(self, id_wadah, ids, beda):
        """Kepala wadah patch: hanya paket di `ids`. beda: {id: selisih ukuran} (UE4 mencatat ukuran data ekspor)."""
        dalam, uk = self._BENTUK.get(self.versi, (0, 16))
        urut = sorted(ids, key=lambda x: int.from_bytes(x, "little"))
        tetap, ekor = b"", b""
        for i, x in enumerate(urut):
            kep, impor, sh = self.entri[x]
            if self.versi <= 0:
                kep = struct.pack("<Q", struct.unpack_from("<Q", kep)[0] + beda.get(x, 0)) + kep[8:]
            o = i * uk + dalam
            pos = len(urut) * uk + len(ekor)
            tetap += kep + (struct.pack("<II", len(impor) // 8, pos - o) if impor else bytes(8))
            if self.versi > 0:
                pos += len(impor)
                tetap += struct.pack("<II", len(sh) // 20, pos - o - 8) if sh else bytes(8)
            ekor += impor + sh
        out = struct.pack("<II", UE_KEPALA_WADAH, self.versi) if self.versi > 0 else b""
        out += id_wadah
        if self.versi < 2:
            out += struct.pack("<I", len(urut))
        if self.versi <= 0:
            out += bytes(4) + struct.pack("<IQ", 8, 0xC1640000)
        out += struct.pack("<I", len(urut)) + b"".join(urut) + struct.pack("<I", len(tetap + ekor)) + tetap + ekor
        if self.versi <= 0:
            out += bytes(8)
        else:
            if self.versi >= 2:
                out += bytes(8)
            out += bytes(4) + bytes(8)                     # daftar nama pengalihan kosong, tanpa pelokalan/pengalihan
            if self.versi >= 5:
                out += struct.pack("<qq", len(out) + 16, 1) + b"\0"
            elif self.versi == 4:
                out += b"\0"
        return out + bytes(-len(out) % 16)


def ue_toc_jenis(t, nama):
    """Nomor jenis chunk di wadah ini (UE4 dan UE5 memakai nomor yang berbeda)."""
    return {"paket": (2, 1), "kepala": (10, 6), "skrip": (7, 5), "nama": (8, -1)}[nama][t.versi >= 4]


def ue_toc_kepala(t):
    """UeKepalaWadah milik wadah ini, atau None."""
    if not hasattr(t, "_kepala"):
        t._kepala = None
        for i, x in enumerate(t.id):
            if x[11] == ue_toc_jenis(t, "kepala"):
                t._kepala = UeKepalaWadah(t.baca(i))
                break
    return t._kepala


def ue_kelas_skrip(folder):
    """{nomor objek skrip: nama kelas} dari global.utoc di folder Paks ({} bila tidak ada)."""
    p = ci(folder, "global.utoc")
    if not p or not os.path.isfile(p):
        return {}
    try:
        t = UeToc(p)
        if t.terkunci:
            return {}
        i = next(i for i, x in enumerate(t.id) if x[11] == ue_toc_jenis(t, "skrip"))
        r = _UeBaca(t.baca(i))
        if t.versi >= 4:
            n = r.u32()
            r.ambil(12 + 8 * n if n else 0)
            kep = [r.ambil(2) for _ in range(n)]
            nama = [UeZen._nama1(r, k) for k in kep]
        else:
            j = next(i for i, x in enumerate(t.id) if x[11] == ue_toc_jenis(t, "nama"))
            q, nama = _UeBaca(t.baca(j)), []
            while q.p < len(q.b):
                nama.append(UeZen._nama1(q, q.ambil(2), True))
        out = {}
        for _ in range(r.u32()):
            a, no, gi, _luar, _cdo = struct.unpack("<II3Q", r.ambil(32))
            a &= 0x3FFFFFFF
            if a < len(nama):
                out[gi] = nama[a] + (f"_{no - 1}" if no else "")
        return out
    except (ValueError, struct.error, IndexError, OSError, StopIteration):
        catat_galat_diam()
        return {}


def ue_toc_nama_isi(t):
    """Wadah tanpa daftar nama file: nama diambil dari kepala tiap paket."""
    kep = ue_toc_kepala(t)
    out = {}
    for i, x in enumerate(t.id):
        if x[11] == ue_toc_jenis(t, "paket"):
            try:
                n = UeZen(t.baca(i), kep.versi if kep else (0 if t.versi < 4 else 3)).paket
            except (ValueError, struct.error, IndexError, zlib.error):
                n = ""
            out[f"{n.strip('/') or x.hex()}.uasset"] = i
    return out


def ue_toc_tulis(path, t, isi):
    """Wadah patch berisi paket di `isi` ({path: (nomor chunk di t, isi baru)}), tanpa kompresi, bersama kepala wadahnya."""
    import hashlib
    kep = ue_toc_kepala(t)
    if t.versi < 3 or not kep:
        raise ValueError("wadah IoStore versi lama tanpa kepala wadah")
    idw = hashlib.sha256(os.path.basename(path).lower().encode()).digest()[:8]
    ids, beda, chunk = [], {}, []
    for q, (i, b) in sorted(isi.items()):
        x = t.id[i][:8]
        if x not in kep.entri:
            raise ValueError("paket tidak tercatat di kepala wadah")
        ids.append(x)
        beda[x] = len(b) - t.ol[i][1]
        chunk.append((t.id[i], q, b))
    chunk.append((idw + bytes(3) + bytes([ue_toc_jenis(t, "kepala")]), None, kep.tulis(idw, ids, beda)))
    data, blok, letak = bytearray(), [], []
    BL = 0x10000
    for _, _, b in chunk:
        letak.append((len(blok) * BL, len(b)))
        for a in range(0, len(b), BL):
            s = b[a:a + BL]
            data += bytes(-len(data) % 16)
            blok.append(len(data).to_bytes(5, "little") + len(s).to_bytes(3, "little") + len(s).to_bytes(3, "little") + b"\0")
            data += s
    X = 0xFFFFFFFF
    st, dr, fl, nst = [], [[X, X, X, X]], [], {}

    def tek(s):
        if s not in nst:
            nst[s] = len(st)
            st.append(s)
        return nst[s]
    anak = {}
    for no, (_, q, _) in enumerate(chunk):
        if q is None:
            continue
        d = 0
        for b in q.split("/")[:-1]:
            if (d, b) not in anak:
                anak[d, b] = len(dr)
                dr.append([tek(b), X, dr[d][1], X])
                dr[d][1] = len(dr) - 1
            d = anak[d, b]
        fl.append((tek(q.split("/")[-1]), dr[d][3], no))
        dr[d][3] = len(fl) - 1
    direk = (_ue_fstr(t.mount or "../../../") + struct.pack("<I", len(dr)) + b"".join(struct.pack("<4I", *x) for x in dr) + struct.pack("<I", len(fl)) +
             b"".join(struct.pack("<3I", *x) for x in fl) + struct.pack("<I", len(st)) + b"".join(_ue_fstr(s) for s in st))
    k = bytearray(144)
    k[:16] = UE_TOC_MAGIC
    k[16] = t.versi
    struct.pack_into("<9I", k, 20, 144, len(chunk), len(blok), 12, 0, 32, BL, len(direk), 1)
    k[56:64] = idw
    k[80] = 8
    struct.pack_into("<Q", k, 88, (1 << 64) - 1)
    toc = bytes(k) + b"".join(x[0] for x in chunk) + b"".join(o.to_bytes(5, "big") + n.to_bytes(5, "big") for o, n in letak) + b"".join(blok) + direk
    for _, _, b in chunk:
        h = hashlib.sha1(b).digest()
        toc += h + bytes(4) if t.versi >= 8 else h + bytes(13)
    tulis_atomik(path[:-5] + ".ucas", bytes(data))
    tulis_atomik(path, toc)
