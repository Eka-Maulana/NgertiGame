# Bagian dari penerjemah.py (unreal). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# UNREAL ENGINE 4/5: teks .locres (lepas atau di dalam .pak / OBB APK)
# ==========================================================
UE_LOCRES_MAGIC = bytes.fromhex("0E147475674A03FC4A15909DC3377F1B")
UE_LOCMETA_MAGIC = bytes.fromhex("4FEE4CA16802C94F9E2B11A4DD5E4D55")
UE_PAK_MAGIC = 0x5A6F12E1
UE_LEWATI_TARGET = {"engine", "editor", "editortutorials", "keywords", "category", "propertynames", "tooltips",
                    "toolbox", "enginefonts"}
UE_BAHASA = {"Jepang": "ja", "Inggris": "en", "Spanyol": "es", "Korea": "ko", "Mandarin": "zh", "Rusia": "ru"}
KODE_UE = re.compile(r"\{[^{}\n]*\}|<[^<>\n]*>|</>|\|(?:plural|gender|hpp|ordinal)\([^()]*\)|\\[nrt\"']")


class _UeBaca:
    def __init__(self, b, p=0):
        self.b, self.p = b, p

    def u8(self):
        self.p += 1
        return self.b[self.p - 1]

    def u32(self):
        self.p += 4
        return struct.unpack_from("<I", self.b, self.p - 4)[0]

    def i32(self):
        self.p += 4
        return struct.unpack_from("<i", self.b, self.p - 4)[0]

    def u64(self):
        self.p += 8
        return struct.unpack_from("<Q", self.b, self.p - 8)[0]

    def ambil(self, n):
        self.p += n
        if self.p > len(self.b):
            raise ValueError("data UE terpotong")
        return self.b[self.p - n:self.p]

    def fstr(self):
        n = self.i32()
        if n == 0:
            return ""
        if n > 0:
            if n > 1 << 24:
                raise ValueError("FString terlalu panjang")
            return self.ambil(n)[:-1].decode("latin-1")
        n = -n
        if n > 1 << 24:
            raise ValueError("FString terlalu panjang")
        return self.ambil(n * 2)[:-2].decode("utf-16-le", "surrogatepass")


def _ue_fstr(s):
    if not s:
        return b"\0\0\0\0"
    if all(ord(c) < 128 for c in s):
        b = s.encode("ascii") + b"\0"
        return struct.pack("<i", len(b)) + b
    b = s.encode("utf-16-le", "surrogatepass") + b"\0\0"
    return struct.pack("<i", -(len(b) // 2)) + b


def ue_locres_baca(b):
    """-> {"versi", "ns": [(nama, hash, [(kunci, hash, hash_sumber, teks)])]}"""
    r = _UeBaca(b)
    if b[:16] == UE_LOCRES_MAGIC:
        r.p = 16
        versi = r.u8()
        if versi > 3:
            raise ValueError(f"versi locres {versi} belum dikenal")
        off = r.u64()
        if versi >= 2:
            r.u32()                                        # jumlah entri
        r2 = _UeBaca(b, off)
        teks = []
        for _ in range(r2.u32()):
            teks.append(r2.fstr())
            if versi >= 2:
                r2.i32()                                   # refcount
        ns = []
        for _ in range(r.u32()):
            nh = r.u32() if versi >= 2 else 0
            nn = r.fstr()
            kunci = []
            for _ in range(r.u32()):
                kh = r.u32() if versi >= 2 else 0
                k = r.fstr()
                sh = r.u32()
                i = r.i32()
                kunci.append((k, kh, sh, teks[i] if 0 <= i < len(teks) else ""))
            ns.append((nn, nh, kunci))
        return {"versi": versi, "ns": ns}
    ns = []                                                # legacy tanpa magic
    for _ in range(r.u32()):
        nn = r.fstr()
        kunci = []
        for _ in range(r.u32()):
            k = r.fstr()
            sh = r.u32()
            kunci.append((k, 0, sh, r.fstr()))
        ns.append((nn, 0, kunci))
    if r.p != len(b):
        raise ValueError("bukan locres")
    return {"versi": -1, "ns": ns}


def ue_locres_tulis(lr):
    versi = lr["versi"]
    if versi < 0:
        out = [struct.pack("<I", len(lr["ns"]))]
        for nn, _, kunci in lr["ns"]:
            out += [_ue_fstr(nn), struct.pack("<I", len(kunci))]
            for k, _, sh, t in kunci:
                out += [_ue_fstr(k), struct.pack("<I", sh), _ue_fstr(t)]
        return b"".join(out)
    urut, idx, ref = [], {}, Counter()
    for _, _, kunci in lr["ns"]:
        for _, _, _, t in kunci:
            if t not in idx:
                idx[t] = len(urut)
                urut.append(t)
            ref[t] += 1
    badan = [struct.pack("<I", len(lr["ns"]))]
    total = 0
    for nn, nh, kunci in lr["ns"]:
        if versi >= 2:
            badan.append(struct.pack("<I", nh))
        badan += [_ue_fstr(nn), struct.pack("<I", len(kunci))]
        for k, kh, sh, t in kunci:
            if versi >= 2:
                badan.append(struct.pack("<I", kh))
            badan += [_ue_fstr(k), struct.pack("<Ii", sh, idx[t])]
            total += 1
    badan = b"".join(badan)
    kepala = UE_LOCRES_MAGIC + bytes([versi])
    pjg_kepala = len(kepala) + 8 + (4 if versi >= 2 else 0)
    tabel = [struct.pack("<I", len(urut))]
    for t in urut:
        tabel.append(_ue_fstr(t))
        if versi >= 2:
            tabel.append(struct.pack("<i", ref[t]))
    return (kepala + struct.pack("<Q", pjg_kepala + len(badan)) + (struct.pack("<I", total) if versi >= 2 else b"")
            + badan + b"".join(tabel))


def ue_locmeta_budaya(b):
    try:
        if b[:16] != UE_LOCMETA_MAGIC:
            return ""
        r = _UeBaca(b, 17)
        return r.fstr()
    except Exception:
        return ""


# ---------- .pak ----------
class _UeJendela:
    """Baca acak bagian sebuah berkas (mis. entri STORED di dalam OBB) tanpa menyalinnya."""
    def __init__(self, fp, awal, n):
        self.fp, self.a, self.n = fp, awal, n

    def baca(self, off, k):
        if off < 0 or off + k > self.n:
            raise ValueError("di luar berkas")
        self.fp.seek(self.a + off)
        b = self.fp.read(k)
        if len(b) != k:
            raise ValueError("berkas terpotong")
        return b


# (versi, versi_major, ukuran footer, jumlah nama kompresi, u8 kompresi)
_UE_FOOTER = [(11, 11, 0, 5, False), (10, 10, 0, 5, False), (9, 9, 1, 5, False), (8, 8, 0, 5, False),
              (8, 8, 0, 4, True), (7, 7, 0, 0, False), (6, 6, 0, 0, False), (5, 5, 0, 0, False), (4, 4, 0, 0, False),
              (3, 3, 0, 0, False), (2, 2, 0, 0, False), (1, 1, 0, 0, False)]


def _ue_ukuran_footer(v, beku, nkom):
    return 44 + (16 if v >= 7 else 0) + (1 if v >= 4 else 0) + beku + nkom * 32


class UePak:
    """Indeks .pak (v1–v11). entri: {path: dict(offset, ukuran, asli, kom, blok, enkrip)}"""
    def __init__(self, j, nama=""):
        self.j, self.nama = j, nama
        self.versi = self.mount = None
        self.entri, self.kompresi = {}, []
        self.enkrip_indeks = False
        for v, vm, beku, nkom, u8 in _UE_FOOTER:
            uk = _ue_ukuran_footer(v, beku, nkom)
            if uk > j.n:
                continue
            f = j.baca(j.n - uk, uk)
            p = 16 if v >= 7 else 0
            enk = bool(f[p]) if v >= 4 else False
            p += 1 if v >= 4 else 0
            mg, ver = struct.unpack_from("<II", f, p)
            if mg != UE_PAK_MAGIC or ver != vm:
                continue
            off, size = struct.unpack_from("<QQ", f, p + 8)
            p += 8 + 8 + 8 + 20 + beku
            nama_kom = [f[p + 32 * i:p + 32 * (i + 1)].split(b"\0")[0].decode("latin-1").lower() for i in range(nkom)]
            if vm < 8:
                nama_kom = ["zlib", "gzip", "oodle"]
            self.versi, self.u8kom, self.kompresi, self.enkrip_indeks = v, u8, nama_kom, enk
            self.idx_off, self.idx_size = off, size
            break
        if self.versi is None:
            raise ValueError("bukan .pak Unreal (footer tidak dikenal)")
        if self.enkrip_indeks:
            raise ValueError("indeks .pak dienkripsi (AES) oleh pembuat game")
        self._baca_indeks()

    def _entri(self, r):
        v = self.versi
        off, uk, asli = r.u64(), r.u64(), r.u64()
        kom = r.u8() if self.u8kom else r.u32()
        if v == 1:
            r.u64()
        r.ambil(20)
        blok, flag, ub = [], 0, 0
        if v >= 3:
            if kom:
                blok = [(r.u64(), r.u64()) for _ in range(r.u32())]
            flag = r.u8()
            ub = r.u32()
        return {"offset": off, "ukuran": uk, "asli": asli, "kom": kom, "blok": blok, "enkrip": bool(flag & 1),
                "hapus": bool(flag & 2), "relatif": v >= 5}

    def _ukuran_kepala(self, kom, nblok):
        v = self.versi
        n = 24 + (1 if self.u8kom else 4) + 20 + (8 if v == 1 else 0)
        if v >= 3:
            n += 5 + (4 + 16 * nblok if kom else 0)
        return n

    def _encoded(self, b, p):
        r = _UeBaca(b, p)
        bits = r.u32()
        kom = (bits >> 23) & 0x3f
        enk = bool(bits & (1 << 22))
        nblok = (bits >> 6) & 0xffff
        if bits & 0x3f == 0x3f:
            r.u32()
        off = r.u32() if bits & (1 << 31) else r.u64()
        asli = r.u32() if bits & (1 << 30) else r.u64()
        uk = (r.u32() if bits & (1 << 29) else r.u64()) if kom else asli
        blok = []
        if kom:
            dasar = self._ukuran_kepala(kom, nblok)
            if nblok == 1 and not enk:
                blok = [(dasar, dasar + uk)]
            else:
                i = dasar
                for _ in range(nblok):
                    s = r.u32()
                    blok.append((i, i + s))
                    i += (s + 15) & ~15 if enk else s
        return {"offset": off, "ukuran": uk, "asli": asli, "kom": kom, "blok": blok, "enkrip": enk,
                "hapus": False, "relatif": True}

    def _baca_indeks(self):
        if self.idx_size > 512 << 20:
            raise ValueError("indeks .pak terlalu besar")
        r = _UeBaca(self.j.baca(self.idx_off, self.idx_size))
        self.mount = r.fstr()
        n = r.u32()
        if self.versi < 10:
            for _ in range(n):
                path = r.fstr()
                self.entri[path] = self._entri(r)
            return
        r.u64()                                            # seed hash jalur
        if r.u32():
            r.ambil(36)
        if not r.u32():
            raise ValueError("pak tanpa direktori lengkap (dipangkas) belum didukung")
        fdi_off, fdi_size = r.u64(), r.u64()
        r.ambil(20)
        enc = r.ambil(r.u32())
        non = [self._entri(r) for _ in range(r.u32())]
        f = _UeBaca(self.j.baca(fdi_off, fdi_size))
        for _ in range(f.u32()):
            d = f.fstr()
            for _ in range(f.u32()):
                nm = f.fstr()
                o = f.i32()
                if o == -0x80000000:
                    continue
                e = self._encoded(enc, o) if o >= 0 else non[-o - 1]
                self.entri[(d[1:] if d.startswith("/") else d) + nm] = e

    def baca(self, path):
        e = self.entri[path]
        if e["enkrip"]:
            raise ValueError("berkas dienkripsi (AES)")
        if not e["kom"]:
            return self.j.baca(e["offset"] + self._ukuran_kepala(0, 0), e["asli"])
        nama = self.kompresi[e["kom"] - 1] if 0 < e["kom"] <= len(self.kompresi) else "?"
        if self.versi < 8:
            nama = {1: "zlib", 2: "gzip"}.get(e["kom"], "oodle")
        if nama not in ("zlib", "gzip"):
            raise ValueError(f"kompresi {nama or '?'} belum didukung (biasanya Oodle)")
        out = []
        for a, z in e["blok"]:
            if e["relatif"]:
                a, z = a + e["offset"], z + e["offset"]
            out.append(zlib.decompress(self.j.baca(a, z - a), 47 if nama == "gzip" else 15))
        return b"".join(out)[:e["asli"]]


def ue_pak_tulis(path, mount, berkas):
    """Patch pak v3 (tanpa kompresi) -> dibaca semua UE4/UE5 (pak versi lama tetap didukung engine)."""
    def kepala(off, data):
        return struct.pack("<QQQI", off, len(data), len(data), 0) + hashlib.sha1(data).digest() + b"\0" + \
            struct.pack("<I", 0)
    isi, idx = bytearray(), [_ue_fstr(mount), struct.pack("<I", len(berkas))]
    for nm, data in sorted(berkas.items()):
        off = len(isi)
        isi += kepala(0, data) + data
        idx += [_ue_fstr(nm), kepala(off, data)]
    idx = b"".join(idx)
    footer = struct.pack("<IIQQ", UE_PAK_MAGIC, 3, len(isi), len(idx)) + hashlib.sha1(idx).digest()
    tulis_atomik(path, bytes(isi) + idx + footer)


# ---------- game ----------
def ue_cek(d, isi):
    for nm in isi + ["."]:
        p = os.path.join(d, nm) if nm != "." else d
        if not os.path.isdir(p) or nm.lower() in ("engine", "_kerja"):
            continue
        c = ci(p, "Content")
        if c and (ci(c, "Paks") or ci(c, "Localization")):
            return True
    return False


def _ue_jalan(root):
    for akar, ds, fs in os.walk(root):
        if akar[len(root):].count(os.sep) >= 7:
            ds[:] = []
        ds[:] = [x for x in ds if not x.startswith(("_kerja", "_asli", ".")) and x.lower() not in ("binaries", "_uji_main")]
        for f in fs:
            yield akar, f


def _ue_buka(pr, p):
    """-> _UeJendela untuk .pak (lepas atau rujukan .octref ke isi APK/OBB). Pemanggil menutup fh di j.tutup."""
    if not p.endswith(".octref"):
        fh = open(p, "rb")
        j = _UeJendela(fh, 0, os.path.getsize(p))
        j.tutup = fh.close
        return j
    ref = baca_json(p)
    info = baca_json(os.path.join(pr.folder, APK_INFO))
    z_luar = zipfile.ZipFile(info["apk"])
    z = None
    for wn, zz, jenis in apk_wadah(info["apk"]):
        if wn == ref["wadah"]:
            z = _obb_zip(z_luar, wn) if jenis == "obb" else zz
            break
    if z is None:
        raise ValueError("wadah asal .pak tidak ditemukan di APK")
    zi = z.getinfo(ref["nama"])
    if zi.compress_type == 0:
        z.fp.seek(zi.header_offset)
        h = z.fp.read(30)
        nl, el = struct.unpack("<HH", h[26:30])
        j = _UeJendela(z.fp, zi.header_offset + 30 + nl + el, zi.file_size)
        j.pegang = (z, z_luar)                         # ZipFile harus tetap hidup selama dibaca

        def tutup():
            z.close()
            z_luar.close()
        j.tutup = tutup
        return j
    tmp = os.path.join(pr.kerja, "_ue_sementara")
    os.makedirs(tmp, exist_ok=True)
    t = os.path.join(tmp, f"{zi.CRC:08x}_{os.path.basename(ref['nama'])}")
    if not os.path.exists(t) or os.path.getsize(t) != zi.file_size:
        print(f"  Menyalin {os.path.basename(ref['nama'])} dari APK (terkompresi, sekali saja)...")
        with z.open(zi) as fi, open(t + ".tmp", "wb") as fo:
            shutil.copyfileobj(fi, fo, 1 << 20)
        os.replace(t + ".tmp", t)
    z_luar.close()
    fh = open(t, "rb")
    j = _UeJendela(fh, 0, zi.file_size)
    j.tutup = fh.close
    return j


def _ue_target(path):
    """'Game/Content/Localization/Game/ja/Game.locres' -> ('Game', 'ja') atau None."""
    b = path.replace("\\", "/").split("/")
    low = [x.lower() for x in b]
    if "localization" not in low or not low[-1].endswith(".locres") or len(b) < 3:
        return None
    return b[-3], b[-2]


def ue_kumpul(pr, baca_isi=True):
    """-> {target: {"budaya": {kode: sumber}, "asli": kode_native}}; sumber = dict(jenis, file, path, pak, mount)"""
    hasil, pak_err = {}, []
    paks = []
    for akar, f in _ue_jalan(pr.root):
        fl = f.lower()
        p = os.path.join(akar, f)
        rel = os.path.relpath(p, pr.root).replace(os.sep, "/")
        if fl.endswith(".locres"):
            t = _ue_target(rel)
            if t and t[0].lower() not in UE_LEWATI_TARGET:
                hasil.setdefault(t[0], {"budaya": {}, "asli": ""})["budaya"][t[1]] = {"jenis": "lepas", "file": rel}
        elif fl.endswith(".locmeta"):
            t = rel.split("/")
            if len(t) >= 2 and t[-2].lower() not in UE_LEWATI_TARGET:
                hasil.setdefault(t[-2], {"budaya": {}, "asli": ""})["asli"] = ue_locmeta_budaya(_baca(p, "rb"))
        elif (fl.endswith(".pak") or fl.endswith(".pak.octref")) and "_oct_p.pak" not in fl:
            paks.append((p, rel))
    # pak prioritas tinggi (_P) dibaca belakangan supaya menimpa
    paks.sort(key=lambda x: (x[1].lower().replace(".octref", "").endswith("_p.pak"), x[1].lower()))
    for p, rel in paks:
        try:
            j = _ue_buka(pr, p)
        except Exception as ex:
            pak_err.append(f"{rel}: {ex}")
            continue
        try:
            pk = UePak(j, rel)
            for path, e in pk.entri.items():
                pl = path.lower()
                if e["hapus"]:
                    continue
                if pl.endswith(".locres"):
                    t = _ue_target(path)
                    if t and t[0].lower() not in UE_LEWATI_TARGET:
                        hasil.setdefault(t[0], {"budaya": {}, "asli": ""})["budaya"][t[1]] = {
                            "jenis": "pak", "file": rel, "path": path, "mount": pk.mount}
                elif pl.endswith(".locmeta"):
                    t = path.split("/")
                    if len(t) >= 2 and t[-2].lower() not in UE_LEWATI_TARGET:
                        try:
                            hasil.setdefault(t[-2], {"budaya": {}, "asli": ""})["asli"] = ue_locmeta_budaya(pk.baca(path))
                        except Exception:
                            catat_galat_diam()
        except Exception as ex:
            pak_err.append(f"{rel}: {ex}")
        finally:
            j.tutup()
    return {k: v for k, v in hasil.items() if v["budaya"]}, pak_err


def ue_baca_sumber(pr, s):
    if s["jenis"] == "lepas":
        return _baca(os.path.join(pr.root, s["file"]), "rb")
    j = _ue_buka(pr, os.path.join(pr.root, s["file"]))
    try:
        return UePak(j).baca(s["path"])
    finally:
        j.tutup()


def ue_pilih_budaya(info):
    bud = info["budaya"]
    low = {k.lower(): k for k in bud}
    ingin = str(SET.get("ue_budaya") or "").lower()
    if ingin and ingin in low:
        return low[ingin]
    kode = UE_BAHASA.get(SET.get("bahasa_sumber"))
    if kode:
        for k in bud:
            if k.lower().split("-")[0] == kode:
                return k
    if info["asli"] and info["asli"].lower() in low:
        return low[info["asli"].lower()]
    for c in ("en", "ja"):
        for k in bud:
            if k.lower().split("-")[0] == c:
                return k
    return sorted(bud)[0]


def _ue_layak(t):
    if not t or not t.strip():
        return False
    if not re.search(r"[^\W\d_]", t):
        return False
    if re.fullmatch(r"[\w./\\:-]+\.(png|jpg|wav|ogg|uasset|umap|json|txt|ini)", t.strip(), re.I):
        return False
    return True


def ue_ekstrak(pr):
    data, err = ue_kumpul(pr)
    for e in err:
        print(f"  [!] {e}")
    if not data:
        if err:
            print("  Teks Unreal tersimpan di .pak yang tidak bisa dibaca (lihat alasan di atas).")
        else:
            print("  Tidak ada file .locres (game ini tidak memakai sistem lokalisasi Unreal; teks ada di .uasset).")
        return []
    out, ket = [], {}
    for target in sorted(data):
        info = data[target]
        bud = ue_pilih_budaya(info)
        try:
            lr = ue_locres_baca(ue_baca_sumber(pr, info["budaya"][bud]))
        except Exception as ex:
            print(f"  [!] {target}/{bud}: {ex}")
            continue
        n = 0
        for nn, _, kunci in lr["ns"]:
            for k, _, _, t in kunci:
                if _ue_layak(t):
                    out.append(entri(target, f"{nn}::{k}", t, "dialog"))
                    n += 1
        ket[target] = (bud, n, sorted(info["budaya"]))
    for t, (bud, n, semua) in ket.items():
        print(f"  {t}: {n} teks dari bahasa '{bud}' (tersedia: {', '.join(semua)})")
    return out


def ue_inject(pr, entries, lap):
    data, err = ue_kumpul(pr)
    for e in err:
        print(f"  [!] {e}")
    per = {}
    for e in entries:
        per.setdefault(e["file"], {})[e["path"]] = e
    semua_budaya = SET.get("ue_semua_budaya", True)
    patch = {}                                             # (dir paks, mount, stem) -> {path: bytes}
    n = 0
    for target, info in data.items():
        daftar = per.get(target)
        if not daftar:
            continue
        bud_sumber = ue_pilih_budaya(info)
        pilih = sorted(info["budaya"]) if semua_budaya else [bud_sumber]
        for bud in pilih:
            s = info["budaya"][bud]
            try:
                if s["jenis"] == "lepas":
                    p = os.path.join(pr.root, s["file"])
                    lr = ue_locres_baca(_baca(pr.cadangkan(p), "rb"))
                else:
                    lr = ue_locres_baca(ue_baca_sumber(pr, s))
            except Exception as ex:
                print(f"  [!] {target}/{bud}: {ex}")
                continue
            beda = 0
            ns_baru = []
            for nn, nh, kunci in lr["ns"]:
                kb = []
                for k, kh, sh, t in kunci:
                    e = daftar.get(f"{nn}::{k}")
                    if e:
                        tl = terjemahan_valid(e, KODE_UE, lap) if bud == bud_sumber else (
                            e.get("translation") or "").strip() or None
                        if tl is not None and bud != bud_sumber:
                            # bahasa lain: hanya kalau kodenya cocok dengan teks bahasa itu sendiri
                            if sorted(KODE_UE.findall(tl)) != sorted(KODE_UE.findall(t)):
                                tl = None
                        if tl is not None and tl != t:
                            t = tl
                            beda += 1
                            if bud == bud_sumber:
                                lap.dipakai += 1
                    kb.append((k, kh, sh, t))
                ns_baru.append((nn, nh, kb))
            if not beda:
                continue
            lr["ns"] = ns_baru
            b = ue_locres_tulis(lr)
            if s["jenis"] == "lepas":
                tulis_atomik(os.path.join(pr.root, s["file"]), b)
            else:
                d = os.path.dirname(s["file"].replace(".octref", ""))
                stem = re.sub(r"(?i)\.pak(\.octref)?$", "", os.path.basename(s["file"]))
                stem = re.sub(r"(?i)_p$", "", stem)
                patch.setdefault((d, s["mount"], stem), {})[s["path"]] = b
            n += 1
    for (d, mount, stem), berkas in patch.items():
        out = os.path.join(pr.root, *d.split("/"), f"{stem}_OCT_P.pak") if d else os.path.join(pr.root, f"{stem}_OCT_P.pak")
        ue_pak_tulis(out, mount, berkas)
        pr.catat_baru(out)
        print(f"  Patch pak dibuat: {os.path.relpath(out, pr.root)} ({len(berkas)} locres)")
        if any(f.lower().endswith(".sig") for f in os.listdir(os.path.dirname(out))):
            print("  [!] Game ini memakai tanda tangan pak (.sig). Bila teks tidak berubah, game menolak pak tambahan.")
    return n


