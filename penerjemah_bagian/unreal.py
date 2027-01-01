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
KODE_UE = re.compile(r"\{[^{}\n]*\}|" + tag_sudut(r"[^<>\n]*") + r"|</>|\|(?:plural|gender|hpp|ordinal)\([^()]*\)|\\[nrt\"']")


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


class UePakTerkunci(ValueError):
    """.pak / isinya dienkripsi pembuat game: dikenali saja, tidak dibuka."""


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
            raise UePakTerkunci("daftar isi .pak dienkripsi (AES) oleh pembuat game")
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
                "hapus": bool(flag & 2), "relatif": v >= 5, "ub": ub}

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
        ub = r.u32() if bits & 0x3f == 0x3f else (bits & 0x3f) << 11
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
                "hapus": False, "relatif": True, "ub": ub or 65536}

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
            raise UePakTerkunci("file ini dienkripsi (AES) oleh pembuat game")
        if not e["kom"]:
            return self.j.baca(e["offset"] + self._ukuran_kepala(0, 0), e["asli"])
        nama = self.kompresi[e["kom"] - 1] if 0 < e["kom"] <= len(self.kompresi) else "?"
        if self.versi < 8:
            nama = {1: "zlib", 2: "gzip"}.get(e["kom"], "oodle")
        out, sisa = [], e["asli"]
        for a, z in e["blok"]:
            if e["relatif"]:
                a, z = a + e["offset"], z + e["offset"]
            n = min(sisa, e.get("ub") or 65536)
            out.append(ue_buka_blok(nama, self.j.baca(a, z - a), n))
            sisa -= len(out[-1])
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
def _jalan_dangkal(root, dalam):
    for a, ds, fs in os.walk(root):
        if a[len(root):].count(os.sep) >= dalam:
            ds[:] = []
        yield a, ds, fs


def ue_cek(d, isi):
    for nm in isi + ["."]:
        p = os.path.join(d, nm) if nm != "." else d
        if not os.path.isdir(p) or nm.lower() in ("engine", "_kerja"):
            continue
        c = ci(p, "Content")
        if c and (ci(c, "Paks") or ci(c, "Localization")):
            return True
        if c and any(f.endswith((".uasset", ".umap")) for a, ds, fs in _jalan_dangkal(c, 3) for f in fs):
            return True                                    # isi game sudah dibongkar jadi file lepas
    return ue3_cek(d, isi)


def _ue_jalan(root, dalam=7):
    for akar, ds, fs in os.walk(root):
        if akar[len(root):].count(os.sep) >= dalam:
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
            z = zz or _obb_zip(z_luar, wn)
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
            catat_tak_terbaca(pr, rel, "rusak", str(ex)[:120], "semua isi pak ini")
            continue
        try:
            pk = UePak(j, rel)
            _ue_catat_locres_terkunci(pr, rel, pk)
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
            _ue_catat_gagal(pr, rel, ex, "semua isi pak ini")
        finally:
            j.tutup()
    return {k: v for k, v in hasil.items() if v["budaya"]}, pak_err


def _ue_catat_gagal(pr, rel, ex, bagian):
    jenis = "terkunci" if isinstance(ex, UePakTerkunci) else "kompres" if isinstance(ex, UeKompresiBelumAda) else \
        "baru" if "belum dikenal" in str(ex) or "belum didukung" in str(ex) else "rusak"
    alasan = str(ex)[:160]
    if jenis == "rusak" and "footer tidak dikenal" in alasan:
        try:
            p = os.path.join(pr.root, *rel.split("::")[0].split("/"))
            j2, a2 = nilai_tak_dikenal(_baca(p, "rb")[:16] if os.path.getsize(p) < 64 else open(p, "rb").read(64), contoh_berkas(p))
            if j2 == "terkunci":
                jenis, alasan = "terkunci", "isi dan penutup .pak teracak seluruhnya: dienkripsi atau diubah formatnya oleh pembuat game"
            else:
                alasan = "penutup .pak tidak ada: salinannya tidak lengkap atau formatnya diubah"
        except OSError:
            pass
    catat_tak_terbaca(pr, rel, jenis, alasan, bagian)


def _ue_catat_locres_terkunci(pr, rel, pk):
    """Pak yang daftar isinya terbuka tetapi file-file di dalamnya dienkripsi satu per satu."""
    n = sum(1 for e in pk.entri.values() if e["enkrip"])
    if n and any(e["enkrip"] and p.lower().endswith((".locres", ".uasset", ".uexp", ".json", ".csv")) for p, e in pk.entri.items()):
        catat_tak_terbaca(pr, rel, "terkunci", f"{n} file di dalamnya dienkripsi (AES) oleh pembuat game", "teks di file yang terkunci itu")


# ---------- teks di dalam aset
UE_ASET = "Teks aset"
_RE_UE_KUNCI_ENUM = re.compile(r"(?i)(?:^|/)E(?:num)?_[^/]*$")


def _ue_wadah_isi(pr):
    """Semua wadah aset game -> [(rel, jenis, mount, {path: ...}, fungsi_baca, tutup)]. Yang terkunci/rusak dicatat lalu dilewati."""
    lepas, paks, tocs = {}, [], []
    buatan = {os.path.abspath(x) for x in pr.daftar_dibuat()}
    for akar, f in _ue_jalan(pr.root, 16):
        fl, p = f.lower(), os.path.join(akar, f)
        rel = os.path.relpath(p, pr.root).replace(os.sep, "/")
        if os.path.abspath(p) in buatan or "_oct_p." in fl or "_octb_p." in fl:
            continue
        if fl.endswith((".uasset", ".umap", ".uexp")):
            lepas[rel] = p
        elif fl.endswith((".pak", ".pak.octref")):
            paks.append((p, rel))
        elif fl.endswith(".utoc") and fl != "global.utoc":
            tocs.append((p, rel))
    if lepas:
        yield "", "lepas", "", lepas, lambda x: _baca(pr._dest(lepas[x]) if os.path.exists(pr._dest(lepas[x])) else lepas[x], "rb"), None
    for p, rel in sorted(paks, key=lambda x: (x[1].lower().replace(".octref", "").endswith("_p.pak"), x[1].lower()), reverse=True):
        try:
            j = _ue_buka(pr, p)
        except Exception:
            continue
        try:
            pk = UePak(j, rel)
            yield rel, "pak", pk.mount, {k: e for k, e in pk.entri.items() if not e["enkrip"] and not e["hapus"]}, pk.baca, None
        except (ValueError, struct.error, IndexError, OSError):
            continue                                       # sudah dicatat ue_kumpul
        finally:
            j.tutup()
    for p, rel in sorted(tocs, key=lambda x: x[1].lower(), reverse=True):
        try:
            t = UeToc(p, lambda q: _ue_buka(pr, q + ".octref"))
            if t.terkunci:
                raise UePakTerkunci("wadah IoStore (.ucas) dienkripsi (AES) oleh pembuat game")
            if not t.berkas:
                t.berkas = ue_toc_nama_isi(t)              # daftar nama file dihapus pembuat game: nama dari isi paketnya
            if not t.berkas:
                continue
            yield rel, "ucas", t.mount, t.berkas, lambda x, t=t: t.baca(t.berkas[x]), t
        except (ValueError, struct.error, IndexError, OSError) as ex:
            _ue_catat_gagal(pr, rel, ex, "teks di aset dalam wadah ini")


def _ue_teks_layak_aset(t, enum):
    s = t.strip()
    if not _ue_layak(t) or s.lower() in _UE_CONTOH or re.fullmatch(r"[\d\W_]*[A-Za-z]?[\d\W_]*", s) and not JP.search(s):
        return False
    if not re.search(r"\s", s) and re.search(r"[_$]|[a-z]\d{2,}|\d[A-Z]{2}", s) or len(re.findall(r"[^\W\d_]", s)) < 2 and not _RE_CJK_AS.search(s):
        return False                                       # kunci tabel ("m03ENT_019", "$*Info_local")
    if enum:                                               # nama pilihan enum: yang tampak sebagai nama internal dilewati
        return bool(re.search(r"\s", s)) and not re.search(r"(?i)\b(?:anim|state|pose|mesh|blend|sync|debug|socket|lod)\b", s)
    return not teks_kode_unity(s)


def _ue_zen(toc, b, kelas=None):
    kep = ue_toc_kepala(toc)
    return UeZen(b, kep.versi if kep else (0 if toc.versi < 4 else 3), kelas)


def ue_ekstrak_aset(pr, ada_kunci):
    """FText & StringTable di aset yang belum punya entri .locres, dan FString di aset yang bisa ditulis ulang."""
    out, sudah, str_kel, kel_ftext = [], {}, {}, set()
    n_aset = n_str_beku = 0
    proyek = Counter()
    for rel, jenis, mount, isi, baca, toc in _ue_wadah_isi(pr):
        gagal = None
        kelas = ue_kelas_skrip(os.path.dirname(os.path.join(pr.root, rel))) if toc else None
        for path in sorted(isi):
            pl = path.lower()
            m = re.match(r"(?:\.\./)*([^/]+)/Content/", (mount or "") .replace("../../../", "") + path)
            if m and m.group(1) != "Engine":
                proyek[m.group(1)] += 1
            if not pl.endswith((".uasset", ".umap")) or _UE_LEWATI_NAMA.search("/" + path) or gagal and jenis != "lepas":
                continue
            try:
                kep = baca(path)
                if jenis == "ucas":
                    data, aset, enum = kep, None, b"DisplayNameMap" in kep[:8192] or bool(_RE_UE_KUNCI_ENUM.search(path.rsplit(".", 1)[0]))
                    st = b"StringTable" in kep[:65536] or bool(re.search(r"(?i)string_?table|(?:^|/)ST_", path))
                    try:
                        aset = _ue_zen(toc, kep, kelas)
                        data = kep[aset.kepala:]
                        kls = {e["kelas"] for e in aset.ekspor}
                        if kls and all(k.encode() in _UE_KELAS_LEWATI for k in kls):
                            continue
                        enum, st = enum or "UserDefinedEnum" in kls, st or "StringTable" in kls
                    except (ValueError, struct.error, IndexError):
                        catat_galat_diam()                 # susunan kepala paket belum dikenal: hanya FText yang dicari
                else:
                    if kep[:4] != b"\xc1\x83*\x9e":
                        j2, a2 = nilai_tak_dikenal(kep[:64], kep[:32768])
                        if j2 == "terkunci" or kep[:3] == b"ACE":
                            catat_tak_terbaca(pr, (rel + "::" if rel else "") + path, "terkunci", "kepala aset diganti/diacak oleh pembuat game", "teks di aset ini")
                        continue
                    aset = UeAset(kep)
                    kls = {e["kelas"] for e in aset.ekspor}
                    if kls and all(k.encode() in _UE_KELAS_LEWATI for k in kls):
                        continue
                    ux = re.sub(r"(?i)\.(uasset|umap)$", ".uexp", path)
                    if ux in isi:
                        data = baca(ux)
                    else:
                        data, kep = kep[aset.kepala:], kep[:aset.kepala]
                    enum, st = "UserDefinedEnum" in kls, "StringTable" in kls
            except (UePakTerkunci, UeKompresiBelumAda) as ex:
                gagal = ex
                _ue_catat_gagal(pr, rel or path, ex, "teks di aset dalam wadah ini")
                continue
            except (ValueError, struct.error, IndexError, KeyError, OSError, zlib.error):
                catat_galat_diam()
                continue
            n_aset += 1
            tutup = []
            grup = os.path.basename(path).rsplit(".", 1)[0]
            daf = []
            if st:
                r = ue_teks_stringtable(data, 0 if aset is not None else max(0, len(data) // 2 and 0))
                if r is None and jenis == "ucas":
                    r = _ue_cari_stringtable(data)
                if r:
                    daf = [(r[0], k, t) for k, t in r[1]]
            if not daf:
                ft = ue_teks_ftext(data)
                daf = [x[:3] for x in ft]
                tutup = [(x[3], x[4]) for x in ft]
            for ns, k, t in daf:
                kk = f"{ns}::{k}"
                if kk in ada_kunci or kk in sudah:
                    continue
                if _ue_teks_layak_aset(t, enum):
                    sudah[kk] = 1
                    e = entri(UE_ASET, kk, t, "dialog")
                    e["ue"] = [ns, k]
                    e["grup"] = grup
                    out.append(e)
            if aset is None:
                continue
            for i, x in enumerate(aset.ekspor):
                try:
                    ls = ue_str_mentah(aset, data, i, tutup) if aset.unversioned or not aset.bernama and not _ue_bertag(aset, data, i) else ue_str_bernama(aset, data, i)
                except (ValueError, struct.error, IndexError):
                    continue
                for no, (jalur, a, z, t, uk) in enumerate(ls):
                    letak = jalur or "#" + _ue_tanda(ls, no, tutup) + ("c" if _RE_CJK_AS.search(t) else "")
                    if daf:
                        kel_ftext.add(x["kelas"] if x["kelas"] != "DataTable" else grup)
                    str_kel.setdefault((x["kelas"] if x["kelas"] != "DataTable" else grup, letak), []).append((rel, path, i, a, t, grup))
    n_str, punya_kalimat = 0, {}
    for (k2, _), v in str_kel.items():
        punya_kalimat[k2] = punya_kalimat.get(k2) or k2 in kel_ftext or wadah_tampil("", [y[4] for y in v[:400]])
    saudara = {}
    for kls, letak in str_kel:
        saudara.setdefault(kls, set()).add(re.split(r"[.\]}]", re.sub(r"(?:\[\]|<teks>|\{kunci\})+$", "", letak))[-1])
    for (kls, letak), es in str_kel.items():
        ulang = Counter(x[4] for x in es)                  # frasa sama persis di banyak baris ("BG Harbor Night"): kode
        es = [x for x in es if ulang[x[4]] < 4 or len(_RE_KATA_AS.findall(x[4])) < 3 or kuat_teks(x[4]) == 2 or _RE_CJK_AS.search(x[4])]
        if not es:
            continue
        nilai = [x[4] for x in es]
        teks = letak.endswith("<teks>")                    # FText tanpa kunci: pasti teks tampilan
        letak = letak.replace("<teks>", "")
        nama = "" if letak.startswith("#") else re.sub(r"[\[\]{}]|kunci", "", letak).split(".")[-1]
        kana = all(re.search(r"[\u3041-\u3096]", y) for y in nilai)          # berhiragana semua: kalimat/pilihan, nama teknis tidak ditulis begitu
        if letak.endswith("{kunci}") or not (teks or kana or wadah_tampil(nama, nilai) or label_beragam(nama, nilai, punya_kalimat[kls]) and (nama or not any(re.search(r"[_\d]", y) for y in nilai)) or
                                               nama and nama_benda(nama, saudara[kls], nilai)):
            continue
        for rel, path, i, a, t, grup in es:
            if (kuat_teks(t) or layak_teks_umum(t, True)) and _ue_teks_layak_aset(t, False):
                e = entri(f"{rel}::{path}", f"s/{i}/{a}", t, "dialog")
                e["grup"] = grup
                if nama:
                    e["field"] = nama
                out.append(e)
                n_str += 1
    pr.ue_proyek = proyek.most_common(1)[0][0] if proyek else ""
    if n_aset:
        print(f"  Teks di dalam aset: {len(out) - n_str} teks berkunci dan {n_str} teks biasa dari {n_aset} aset yang diperiksa.")
    return out


def _ue_bertag(aset, uexp, i):
    """Aset tanpa tanda versi tetapi propertinya bernama (UE4 cooked biasa)."""
    e = aset.ekspor[i]
    a = e["offset"] - aset.kepala
    try:
        n = aset.nm(a, uexp)
        return n == "None" or aset.nm(a + 8, uexp).endswith("Property")
    except (ValueError, struct.error):
        return False


def _ue_jarak(x, y, tutup):
    """Jarak antara dua FString tanpa menghitung FText di antaranya (panjangnya berubah-ubah). -> (jarak, jumlah FText)"""
    k = bisect.bisect_left(tutup, (x[2], 0))
    d, n = y[1] - x[2], 0
    while k < len(tutup) and tutup[k][1] <= y[1] and n < 50:
        d -= tutup[k][1] - tutup[k][0]
        k += 1
        n += 1
    return d, n


def _ue_tanda(ls, i, tutup):
    """Aset tanpa nama properti: jarak ke FString berikutnya dan sebelumnya mengenali field yang sama antar baris."""
    lompat = (-1, 0)
    a = _ue_jarak(ls[i - 1], ls[i], tutup) if i else lompat
    z = _ue_jarak(ls[i], ls[i + 1], tutup) if i + 1 < len(ls) else lompat
    if not 0 <= a[0] < 200:                                # baris pertama: samakan dengan baris lain yang jarak sesudahnya sama
        c = [_ue_jarak(ls[j - 1], ls[j], tutup) for j in range(max(1, i), min(len(ls) - 1, i + 60)) if _ue_jarak(ls[j], ls[j + 1], tutup) == z]
        a = max((x for x in c if 0 <= x[0] < 200), default=a)
    if 0 <= a[0] < 200:
        return f"{a[0]}" + (f"t{a[1]}" if a[1] else "")
    return f"z{min(z[0], 200)}"


def _ue_cari_stringtable(b):
    """Aset IoStore: data ekspor berada sesudah kepala paket yang panjangnya tidak tetap -> cari namespace + jumlah + pasangan."""
    for m in re.finditer(rb"[\x02-\xc8]\x00{3}[\x20-\x7e]{1,199}\x00(?=[\x01-\xff][\x00-\xff]{2}\x00[\x02-\xff])", b):
        r = ue_teks_stringtable(b, m.start())
        if r and len(r[1]) and r[2] - m.start() > 16:
            s = ue_fstr_di(b, m.start())
            if s and r[0] == s[0]:
                return r
    return None


def ue_hash_sumber(t):
    """FCrc::StrCrc32: tiap huruf UTF-16 dihitung 4 byte. Dipakai engine untuk memastikan teks sumbernya masih sama."""
    u = t.encode("utf-16-le", "surrogatepass")
    return zlib.crc32(b"".join(u[i:i + 2] + b"\0\0" for i in range(0, len(u), 2)))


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
    pr.tak_terbaca = {}
    if ue3_cek(pr.root, os.listdir(pr.root)):
        return ue3_ekstrak(pr)
    data, err = ue_kumpul(pr)
    out, ket, ada_kunci = [], {}, set()
    for target in sorted(data):
        info = data[target]
        bud = ue_pilih_budaya(info)
        try:
            lr = ue_locres_baca(ue_baca_sumber(pr, info["budaya"][bud]))
        except Exception as ex:
            print(f"  [!] {target}/{bud}: {ex}")
            _ue_catat_gagal(pr, info["budaya"][bud]["file"] + "::" + target, ex, f"teks {target}/{bud}")
            continue
        n = 0
        for nn, _, kunci in lr["ns"]:
            for k, _, _, t in kunci:
                ada_kunci.add(f"{nn}::{k}")
                if _ue_layak(t):
                    out.append(entri(target, f"{nn}::{k}", t, "dialog"))
                    n += 1
        ket[target] = (bud, n, sorted(info["budaya"]))
    for t, (bud, n, semua) in ket.items():
        print(f"  {t}: {n} teks dari bahasa '{bud}' (tersedia: {', '.join(semua)})")
    if SET.get("ue_teks_aset", True):
        try:
            out += ue_ekstrak_aset(pr, ada_kunci)
        except MemoryError:
            print("  [!] Memori tidak cukup untuk membaca semua aset; teks .locres tetap diambil.")
        sudah, dalam = {e["original"] for e in out}, None
        for h in lepas_cari(pr, out):                      # JSON/CSV/TXT di dalam pak
            if h["rel"].startswith("arsip::"):
                dalam = dict(_arsip_teks(pr)) if dalam is None else dalam      # pak dibuka sekali saja, bukan per file
                teks = dekode_teks(dalam.get(h["rel"][7:], b""))[0]
                out += [e for e in lepas_entri(h["rel"], teks or "") if e["original"] not in sudah]
                print(f"  {h['rel'][7:]}: {h['n']} teks dari file data di dalam pak.")
    lapor_tak_terbaca(pr, bool(out))
    if not out and not pr.tak_terbaca:
        print("  Tidak ada teks yang ditemukan di .locres maupun di aset.")
    return out


def ue_inject(pr, entries, lap):
    if any(e["path"].startswith("i3/") for e in entries):
        return ue3_inject(pr, entries, lap)
    data, err = ue_kumpul(pr)
    per, baru_kunci, per_str = {}, {}, {}
    for e in entries:
        if e["path"].startswith("s/"):
            per_str.setdefault(e["file"], []).append(e)
        elif e["file"] == UE_ASET:
            tl = terjemahan_valid(e, KODE_UE, lap)
            if tl is not None:
                ns, k = e.get("ue") or e["path"].split("::", 1)
                baru_kunci.setdefault(ns, []).append((k, 0, ue_hash_sumber(e["original"]), tl))
                lap.dipakai += 1
        else:
            per.setdefault(e["file"], {})[e["path"]] = e
    semua_budaya = SET.get("ue_semua_budaya", True)
    patch = {}                                             # (dir paks, mount, stem) -> {path: bytes}
    n = 0
    utama = next((t for t in data if t.lower() == "game"), None) or next(iter(sorted(data)), None) if baru_kunci else None
    for target, info in data.items():
        daftar = per.get(target) or ({} if target == utama else None)
        if daftar is None:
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
            if not beda and target != utama:
                continue
            if target == utama:                            # teks aset ditambahkan ke tabel yang sudah ada (bentuk 1: hash dihitung engine)
                ns_baru, lr = _ue_gabung_ns(ns_baru, baru_kunci), dict(lr, versi=1)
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
    if baru_kunci and utama is None:
        n += _ue_locres_baru(pr, baru_kunci, patch)
    n += _ue_inject_str(pr, per_str, lap, patch)
    for (d, mount, stem), berkas in patch.items():
        out = os.path.join(pr.root, *d.split("/"), f"{stem}_OCT_P.pak") if d else os.path.join(pr.root, f"{stem}_OCT_P.pak")
        ue_pak_tulis(out, mount, berkas)
        pr.catat_baru(out)
        print(f"  Patch pak dibuat: {os.path.relpath(out, pr.root)} ({len(berkas)} file)")
        if any(f.lower().endswith(".sig") for f in os.listdir(os.path.dirname(out))):
            print("  [!] Game ini memakai tanda tangan pak (.sig). Bila teks tidak berubah, game menolak pak tambahan.")
    return n


def _ue_gabung_ns(ns_lama, baru):
    """Kunci baru masuk ke namespace-nya; kunci yang sudah ada tidak digandakan."""
    ns = [(nn, nh, list(k)) for nn, nh, k in ns_lama]
    peta = {nn: k for nn, _, k in ns}
    for nn, ks in baru.items():
        if nn not in peta:
            peta[nn] = []
            ns.append((nn, 0, peta[nn]))
        ada = {k[0] for k in peta[nn]}
        peta[nn] += [k for k in ks if k[0] not in ada]
    return ns


def _ue_tempat_pak(pr):
    """-> (folder relatif, stem) pak utama game, atau None bila game tanpa .pak (Content lepas)."""
    c = []
    for akar, f in _ue_jalan(pr.root):
        fl = f.lower()
        if fl.endswith((".pak", ".pak.octref")) and "_oct" not in fl:
            p = os.path.join(akar, f)
            c.append((fl.startswith("pakchunk0"), os.path.getsize(p), os.path.relpath(akar, pr.root).replace(os.sep, "/"),
                      re.sub(r"(?i)(_p)?\.pak(\.octref)?$", "", f)))
    return ("" if max(c)[2] == "." else max(c)[2], max(c)[3]) if c else None


def _ue_nama_proyek(pr):
    """Folder proyek ("MyGame" di MyGame/Content/...), dari isi pak atau dari folder game."""
    if getattr(pr, "ue_proyek", ""):
        return pr.ue_proyek
    c = Counter()
    for rel, jenis, mount, isi, _, _ in _ue_wadah_isi(pr):
        for path in isi:
            m = re.match(r"(?:\.\./)*([^/]+)/Content/", (mount or "").replace("../../../", "") + path)
            if m and m.group(1) != "Engine":
                c[m.group(1)] += 1
    if c:
        return c.most_common(1)[0][0]
    for akar, _ in _ue_jalan(pr.root):
        b = os.path.relpath(akar, pr.root).replace(os.sep, "/").split("/")
        if "Content" in b and b.index("Content") > 0:
            return b[b.index("Content") - 1]
    return ""


def _ue_locres_baru(pr, baru, patch):
    """Game tanpa .locres: tabel baru untuk bahasa yang biasa aktif. Engine memuat semua Localization/Game/<bahasa>/*.locres."""
    proyek = _ue_nama_proyek(pr)
    if not proyek:
        print("  [!] Nama proyek Unreal tidak ditemukan; teks aset tidak bisa dimasukkan.")
        return 0
    b = ue_locres_tulis({"versi": 1, "ns": _ue_gabung_ns([], baru)})
    kultur = list(dict.fromkeys(["en", UE_BAHASA.get(SET.get("bahasa_sumber")) or "en", "id"]))
    t = _ue_tempat_pak(pr)
    for k in kultur:
        path = f"{proyek}/Content/Localization/Game/{k}/Game.locres"
        if t:
            patch.setdefault((t[0], "../../../", t[1]), {})[path] = b
        else:
            c = next((a for a, _ in _ue_jalan(pr.root) if os.path.basename(a) == "Content"), None) or os.path.join(pr.root, proyek, "Content")
            p = os.path.join(c, "Localization", "Game", k, "Game.locres")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            tulis_atomik(p, b)
            pr.catat_baru(p)
    return len(kultur)


def _ue_inject_str(pr, per_str, lap, patch):
    """FString di aset: aset ditulis ulang utuh (kepala + data) ke pak patch, atau di tempat bila asetnya lepas."""
    n = 0
    if not per_str:
        return 0
    for rel, jenis, mount, isi, baca, toc in _ue_wadah_isi(pr):
        baru_toc = {}
        kelas = ue_kelas_skrip(os.path.dirname(os.path.join(pr.root, rel))) if toc else None
        for path in [f.split("::", 1)[1] for f in per_str if f.split("::", 1)[0] == rel]:
            es = per_str[f"{rel}::{path}"]
            try:
                kep = baca(path)
                aset = _ue_zen(toc, kep, kelas) if toc else UeAset(kep)
                ux = re.sub(r"(?i)\.(uasset|umap)$", ".uexp", path)
                pisah = ux in isi and not toc
                data = baca(ux) if pisah else kep[aset.kepala:]
                utuh, kep = kep, kep if pisah else kep[:aset.kepala]
                tutup = [(x[3], x[4]) for x in ue_teks_ftext(data)]
                ganti, dipakai = {}, []
                for e in es:
                    tl = terjemahan_valid(e, KODE_UE, lap)
                    if tl is None:
                        continue
                    i, a = (int(x) for x in e["path"].split("/")[1:])
                    ada = ganti.setdefault(i, {"_": None})
                    if ada["_"] is None:
                        ls = ue_str_mentah(aset, data, i, tutup) if aset.unversioned or not aset.bernama and not _ue_bertag(aset, data, i) else ue_str_bernama(aset, data, i)
                        ada["_"] = {x[1]: x for x in ls}
                    x = ada["_"].get(a)
                    if not x or x[3] != e["original"]:
                        lap.lewati(e, "isi aset berubah (ekstrak ulang)")
                        continue
                    ada[a] = (x[2], tl, x[4])
                    dipakai.append((i, a, tl))
                ganti = {i: {k: v for k, v in g.items() if k != "_"} for i, g in ganti.items()}
                if not dipakai:
                    continue
                if toc:
                    k2 = ue_zen_ganti(aset, ganti)
                    cek, geser = _ue_zen(toc, k2, kelas), 0
                    k2, d2 = k2[:cek.kepala], k2[cek.kepala:]
                else:
                    k2, d2 = ue_aset_ganti(kep, data, ganti)
                    cek, geser = UeAset(k2), 0
                if len(d2) + cek.kepala < max(x["offset"] + x["ukuran"] for x in cek.ekspor):
                    raise ValueError("ukuran aset baru tidak cocok")
                for i, a, tl in sorted(dipakai, key=lambda x: x[1]):
                    s = ue_fstr_di(d2, a + geser)
                    if not s or s[0] != tl:
                        raise ValueError("teks baru tidak terbaca ulang")
                    geser += len(_ue_fstr(tl)) - (ganti[i][a][0] - a)
                if toc and len(k2 + d2) - len(utuh) != geser:
                    raise ValueError("ukuran paket baru tidak cocok")
            except (ValueError, struct.error, IndexError, KeyError, OSError, zlib.error) as ex:
                for e in es:
                    lap.lewati(e, f"aset gagal ditulis ulang ({str(ex)[:60]}) -> asli dipakai")
                continue
            if toc:
                baru_toc[path] = (isi[path], k2 + d2, es, dipakai)
                continue
            berkas = {path: k2, ux: d2} if pisah else {path: k2 + d2}
            if jenis == "lepas":
                for q, b in berkas.items():
                    p = os.path.join(pr.root, *q.split("/"))
                    pr.cadangkan(p)
                    tulis_atomik(p, b)
            else:
                d, stem = os.path.dirname(rel.replace(".octref", "")), re.sub(r"(?i)(_p)?\.pak(\.octref)?$", "", os.path.basename(rel))
                patch.setdefault((d, mount, stem), {}).update(berkas)
            lap.dipakai += len(dipakai)
            n += 1
        if baru_toc:
            n += _ue_tulis_wadah(pr, rel, toc, baru_toc, lap, patch)
    return n


def _ue_tulis_wadah(pr, rel, toc, baru, lap, patch):
    """Paket IoStore yang teksnya diganti masuk wadah patch <nama>_OCT_P.utoc/.ucas; wadah asli tidak disentuh. Engine hanya
    memasang .utoc yang punya .pak bernama sama, jadi .pak kecil ikut dibuat bila belum ada."""
    d, stem = os.path.dirname(rel), re.sub(r"(?i)(_p)?\.utoc$", "", os.path.basename(rel))
    tuj = os.path.join(pr.root, *([*d.split("/")] if d else []), f"{stem}_OCT_P.utoc")
    try:
        ue_toc_tulis(tuj, toc, {q: v[:2] for q, v in baru.items()})
        cek = UeToc(tuj)
        if any(cek.baca(cek.berkas[q]) != v[1] for q, v in baru.items()):
            raise ValueError("wadah patch tidak terbaca ulang")
    except (ValueError, struct.error, IndexError, KeyError, OSError) as ex:
        for p in (tuj, tuj[:-5] + ".ucas"):
            if os.path.exists(p):
                os.remove(p)
        for v in baru.values():
            for e in v[2]:
                lap.lewati(e, f"wadah IoStore gagal ditulis ({str(ex)[:60]}) -> asli dipakai")
        return 0
    pr.catat_baru(tuj)
    pr.catat_baru(tuj[:-5] + ".ucas")
    if not any(k[0] == d and k[2] == stem for k in patch):
        patch[d, "../../../", stem] = {"Engine/ngertigame.txt": b"terjemahan\n"}
    lap.dipakai += sum(len(v[3]) for v in baru.values())
    print(f"  Wadah patch dibuat: {os.path.relpath(tuj, pr.root)} ({len(baru)} paket)")
    return len(baru)
