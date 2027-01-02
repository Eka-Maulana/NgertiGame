# Bagian dari penerjemah.py (unity). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# UNITY  (folder *_Data di PC, assets/bin/Data di APK)  -> perlu: pip install UnityPy
# Teks: TextAsset (JSON / CSV / TSV / Ink / teks baris), I2 Localization, Unity Localization (StringTable),
#       MonoBehaviour lain yang punya typetree (TextMeshPro m_text, ScriptableObject dialog, dll).
# IL2CPP: teks yang ditulis langsung di kode ada di global-metadata.dat (tabel string literal) dan ikut diambil
#         bila berupa kalimat; Inject menulis ulang tabel itu (data baru di ujung file, bagian lain tidak bergeser).
# Mono: string di kode Assembly-CSharp.dll (unity_dotnet.py, unity_il.py). TIDAK bisa: global-metadata.dat yang dienkripsi.
# Inject: file aset/bundle dibangun ulang dari salinan ASLI lewat UnityPy (kompresi bundle mengikuti asli).
# ==========================================================
# Nama tipe .NET di tengah kalimat ("... UnityEngine.UI.Text ...") ikut dijaga seperti tag: disembunyikan dari AI
# saat Terjemahkan dan harus tetap sama persis saat Inject (lapis kedua).
# <<wait 2>> = perintah Yarn Spinner (huruf kecil, tanpa tanda akhir kalimat); <<Where are you?>> = dialog
KODE_UNITY = re.compile(r"<<[a-z_/][^<>\n]{0,60}(?<![.!?~\u2026])>>|" + tag_sudut(r"/?[A-Za-z][^<>\n]{0,60}") + r"|\{[^{}\n]{0,40}\}|%[-+ 0-9.]*[sdif]|\[[^\[\]\n]{0,40}\]|\\[nrt]"
                        r"|\b(?:UnityEngine|UnityEditor|System|TMPro)(?:\.[A-Za-z_][\w`]*)+")
TANDA_BUNDLE = (b"UnityFS", b"UnityWeb", b"UnityRaw", b"UnityArchive")
NAMA_DATA_UNITY = ("globalgamemanagers", "globalgamemanagers.split0", "data.unity3d", "mainData", "maindata")
KODE_BAHASA = {"en": "en", "english": "en", "eng": "en", "ja": "ja", "jp": "ja", "japanese": "ja", "日本語": "ja",
               "jpn": "ja", "zh": "zh", "cn": "zh", "chinese": "zh", "zh-cn": "zh", "zh-hans": "zh", "zh-tw": "zh",
               "ko": "ko", "kr": "ko", "korean": "ko", "es": "es", "spanish": "es", "fr": "fr", "french": "fr",
               "de": "de", "german": "de", "ru": "ru", "russian": "ru", "pt": "pt", "portuguese": "pt", "it": "it",
               "id": "id", "indonesian": "id", "th": "th", "vi": "vi", "en-us": "en", "en_us": "en", "ja-jp": "ja"}


def unitypy():
    try:
        import UnityPy
    except ImportError:
        raise RuntimeError("Game Unity perlu UnityPy. Pasang dulu: pip install UnityPy")
    _pasang_lz4_rust()
    try:
        from UnityPy.helpers import CompressionHelper as ch
        ch.DECOMPRESSION_MAP.setdefault(5, _zstd_unity)
    except Exception:
        catat_galat_diam()
    return UnityPy


def _zstd_unity(data, ukuran):
    """Blok Zstd (content directory Unity 6.6+), dibuka lewat inti Rust."""
    r = inti_rust()
    if not r or not r.ada("zstd_buka"):
        raise WebGLLewati("kompresi Zstd butuh inti Rust terbaru; perbarui aplikasi")
    return r.zstd_buka(bytes(data), ukuran)


# Nomor versi SerializedFile -> versi Unity tertua yang wajar; dipakai bila versi dihapus pembuat game ("0.0.0") dan
# tidak satu pun file lain di game menyebutnya.
_VERSI_DARI_FORMAT = ((26, "6000.7.0f1"), (23, "6000.5.0f1"), (22, "2022.3.0f1"), (21, "2019.4.0f1"), (20, "2019.3.0f1"), (18, "2019.1.0f1"),
                      (17, "2018.4.0f1"), (15, "5.6.0f1"), (9, "5.0.0f1"))
_RE_VERSI_U = re.compile(rb"(?<![\d.])((?:20[12]\d|6\d{3}|[45])\.\d{1,2}\.\d{1,3}[abfpx]\d{1,3})")


def versi_unity_game(pr):
    """Versi Unity game ini dari kepala file datanya, atau ''."""
    v = getattr(pr, "_versi_unity", None)
    if v is not None:
        return v
    v, fmt = "", 0
    calon = []
    for r, ds, fs in os.walk(pr.root):
        ds[:] = [d for d in ds if d not in ("Managed", "il2cpp_data", "Plugins", "MonoBleedingEdge")]
        for f in fs:
            if f in NAMA_DATA_UNITY or f in ("level0", "resources.assets") or f.endswith((".bundle", ".unity3d", ".assets", ".data")) or "." not in f:
                calon.append((0 if f in NAMA_DATA_UNITY else 1, os.path.join(r, f)))
        if len(calon) > 400:
            break
    for _, p in sorted(calon)[:400]:
        try:
            with open(p, "rb") as fh:
                k = fh.read(256)
        except OSError:
            continue
        m = _RE_VERSI_U.search(k)
        if m:
            v = m.group(1).decode()
            break
        if len(k) >= 12 and not k.startswith(b"Unity"):
            n = struct.unpack_from(">I", k, 8)[0]
            fmt = max(fmt, n if 9 <= n <= 40 else 0)
    if not v and fmt:
        v = next((x for n, x in _VERSI_DARI_FORMAT if fmt >= n), "")
    pr._versi_unity = v
    return v


def siapkan_unitypy(pr):
    U = unitypy()
    c = getattr(U, "config", None)
    if c is not None and getattr(pr, "root", None):
        c.FALLBACK_UNITY_VERSION = versi_unity_game(pr) or "2022.3.0f1"
    return U


def _pasang_lz4_rust():
    """LZ4 cadangan murni Python (aplikasi Android) dibantu inti Rust: blok dibuka langsung ke penampungnya."""
    try:
        import lz4.block as b
    except ImportError:
        return
    if not hasattr(b, "PEMBUKA_KE"):            # lz4 versi C (PC/Termux): sudah cepat
        return
    r = inti_rust()
    b.PEMBUKA_KE = r.lz4_buka_ke if r is not None and "ng_lz4_buka_ke" in getattr(r, "_ada", ()) else None
    b.PENGEMAS = r.lz4_kompres if r is not None and "ng_lz4_kompres" in getattr(r, "_ada", ()) else None


def unity_ukuran_isi(path):
    """Ukuran isi bundle UnityFS setelah dibuka (jumlah ukuran blok tak terkompresi) dari kepala & block info, tanpa
    membuka datanya. None bila bukan UnityFS / tidak terbaca."""
    try:
        with open(path, "rb") as fh:
            kepala = fh.read(256)
            if not kepala.startswith(b"UnityFS\0"):
                return None
            ver = struct.unpack_from(">I", kepala, 8)[0]
            if ver < 6:
                return None
            p = 12
            _, p = _cstr(kepala, p)
            _, p = _cstr(kepala, p)
            _, c_sz, u_sz, flags = struct.unpack_from(">qIII", kepala, p)
            p += 20
            if ver >= 7:
                p = (p + 15) & ~15
            if flags & 0x80:
                fh.seek(0, 2)
                fh.seek(fh.tell() - c_sz)
            else:
                fh.seek(p)
            info = _dekompres_unity(fh.read(c_sz), flags & 0x3F, u_sz)
            nb = struct.unpack_from(">i", info, 16)[0]
            return sum(struct.unpack_from(">I", info, 20 + 10 * k)[0] for k in range(nb))
    except Exception:
        return None


def memori_tersedia():
    """Perkiraan memori yang masih bisa dipakai (byte, MemAvailable Linux/Android) atau None."""
    try:
        with open("/proc/meminfo", encoding="ascii") as f:
            for b in f:
                if b.startswith("MemAvailable:"):
                    return int(b.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def cek_memori_bundle(paths):
    """-> (butuh, tersedia) bila membuka bundle ini jelas melebihi memori HP saat ini, selain itu None. Dibuka paksa
    seperti itu, alokasi besar bisa gagal di dalam pustaka native dan seluruh proses tertutup (bukan MemoryError)."""
    if not SET.get("unity_cek_memori", True):
        return None
    try:
        sz = sum(os.path.getsize(p) for p in paths)
    except OSError:
        return None
    try:
        with open(paths[0], "rb") as fh:
            bundle = fh.read(16).startswith(TANDA_BUNDLE)
    except OSError:
        bundle = True
    if not bundle:                     # file aset biasa (sharedassets, resources.assets, level1): tidak dibuka/diurai
        butuh = sz + sz // 4           # ulang, cukup isi file + sedikit untuk objek; dulu x4 -> salah dilewati
    else:
        isi = unity_ukuran_isi(paths[0]) if len(paths) == 1 else None
        butuh = sz + (isi if isi is not None else sz * 3)      # file + isi yang dibuka (tanpa kepala: perkiraan)
    if butuh < 64 << 20:
        return None
    ada = memori_tersedia()
    if ada is None:
        return None
    if butuh > ada:
        gc.collect()
        ada = memori_tersedia() or ada
    return (butuh, ada) if butuh > ada else None


class _EnvPerNode:
    """Pengganti Environment UnityPy untuk bundle yang lebih besar dari memori HP: file aset (node serial) di dalam
    bundle dibuka satu per satu dari blok-bloknya (UfsBundle), node .resS/.resource (gambar, suara) tidak dibuka.
    Objek dari node yang sudah lewat dilepas sebelum node berikutnya dibaca. Inject memakai jalur yang sama
    (inject_bundle_ringan), jadi kunci entri (rel::path_id) cocok."""
    def __init__(self, ub, rel, gagal):
        self.ub, self.rel, self.gagal, self.terlewat = ub, rel, gagal, 0
        self.serial = ub.node_serial()
        self.n_node = len(self.serial)

    @property
    def objects(self):
        U = unitypy()
        for i in self.serial:
            sz = self.ub.node[i][1]
            gc.collect()
            ada = memori_tersedia() if SET.get("unity_cek_memori", True) else None
            if ada is not None and sz * 2 + (16 << 20) > ada:
                self.terlewat += 1
                self.gagal[f"{os.path.basename(self.rel)}/{self.ub.node[i][3]}: bagian ini sendiri terlalu besar untuk "
                           f"memori HP saat ini (butuh ±{fmt_ukuran(sz * 2)}, tersedia ±{fmt_ukuran(ada)})"] += 1
                continue
            try:
                env = U.load(self.ub.baca_node(i))
                objs = list(env.objects)
            except MemoryError:
                env = objs = None
                gc.collect()
                self.terlewat += 1
                self.gagal[f"{os.path.basename(self.rel)}/{self.ub.node[i][3]}: memori HP tidak cukup untuk membuka "
                           "bagian ini; tutup aplikasi lain lalu Ambil teks lagi"] += 1
                continue
            except Exception as ex:
                env = objs = None
                self.gagal[f"tidak terbaca UnityPy ({ex.__class__.__name__})"] += 1
                continue
            yield from objs
            env = objs = None


def _env_per_node(paths, rel, gagal):
    """-> _EnvPerNode bila bundle UnityFS polos satu file bisa dibaca per node, selain itu None."""
    if len(paths) != 1 or not SET.get("unity_baca_per_bagian", True):
        return None
    try:
        ub = UfsBundle(paths[0])
    except Exception:
        return None
    return _EnvPerNode(ub, rel, gagal) if ub.node_serial() else None


def unity_root(d):
    """Folder data Unity di d (d sendiri, <nama>_Data, atau bin/Data di APK) atau None."""
    def ada(x):
        return any(os.path.isfile(os.path.join(x, n)) for n in NAMA_DATA_UNITY)
    if ada(d):
        return d
    try:
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if f.endswith("_Data") and os.path.isdir(p) and ada(p):
                return d
    except OSError:
        return None
    b = os.path.join(d, "bin", "Data")
    if os.path.isdir(b) and ada(b):
        return d
    if ada(os.path.join(d, "assets", "bin", "Data")):    # APK yang dibongkar utuh
        return os.path.join(d, "assets")
    if webgl_data(d):
        return d
    return None


def webgl_data(d):
    """File data game Unity WebGL (Build/*.data, .data.gz, .data.br, .unityweb) di folder d."""
    out = []
    for sub in ("Build", "build", ""):
        f = os.path.join(d, sub)
        try:
            isi = os.listdir(f)
        except OSError:
            continue
        for x in sorted(isi):
            if not re.search(r"(?i)(?:\.data(?:\.gz|\.br)?|\.unityweb)$", x):
                continue
            p = os.path.join(f, x)
            try:
                with open(p, "rb") as fh:
                    k = fh.read(65536)
            except OSError:
                continue
            if _RE_WEBDATA.match(k) or brotli_unity(k) or (k[:2] == b"\x1f\x8b" and _RE_WEBDATA.match(_gzip_awal(k))):
                out.append(p)
        if out:
            break
    return out


_RE_WEBDATA = re.compile(rb"(?:Unity|Tuanjie)WebData1\.")


def _gzip_awal(k):
    try:
        return zlib.decompressobj(31).decompress(k, 64)
    except zlib.error:
        return b""


def unity_backend(root):
    for r, ds, fs in os.walk(root):
        if "Assembly-CSharp.dll" in fs:
            return "Mono"
        if "global-metadata.dat" in fs:
            return "IL2CPP"
        if r[len(root):].count(os.sep) > 4:
            ds[:] = []
    return "?"


# ---------- XOR ringan (kunci 1..4 byte) pada metadata IL2CPP & bundle ----------
XOR_MAGIC = {"metadata": [b"\xaf\x1b\xb1\xfa"], "bundle": [b"UnityFS\0", b"UnityWeb\0", b"UnityRaw\0", b"UnityArchive\0"]}
XOR_SESI = {}                                   # path game (abs) -> {"jenis": "penuh"|"header48", "kunci": hex}


def xor_cari_kunci(data, magic, panjang_kunci_maks=4):
    """Kunci XOR berulang 1..4 byte yang mengubah awal data menjadi magic -> bytes, atau None."""
    if len(data) < len(magic):
        return None
    for n in range(1, panjang_kunci_maks + 1):
        k = bytes(data[i] ^ magic[i] for i in range(n))
        if all(data[i] ^ k[i % n] == magic[i] for i in range(len(magic))) and any(k):
            return k
    return None


def xor_terapkan(data, kunci, mulai=0, akhir=None):
    """XOR berulang (posisi kunci dihitung dari awal file). Cepat untuk file besar lewat bilangan bulat Python."""
    akhir = len(data) if akhir is None else min(akhir, len(data))
    if not kunci or akhir <= mulai:
        return bytes(data)
    n = akhir - mulai
    rep = (kunci * (n // len(kunci) + 2))[mulai % len(kunci):][:n]
    x = (int.from_bytes(data[mulai:akhir], "little") ^ int.from_bytes(rep, "little")).to_bytes(n, "little")
    return bytes(data[:mulai]) + x + bytes(data[akhir:])


def _file_enkripsi(pr):
    return os.path.join(pr.kerja, "enkripsi.json")


def _rel_game(pr, path):
    try:
        return os.path.relpath(os.path.abspath(path), os.path.abspath(pr.root)).replace(os.sep, "/")
    except (ValueError, AttributeError):
        return os.path.basename(path)


def _il2cpp_valid(d):
    try:
        il2cpp_literal_baca(d)
        return True
    except (ValueError, struct.error):
        return False


def xor_buka(data, path, jenis, pr=None):
    """Bila magic tidak cocok, cari kunci XOR ringan; data terdekripsi hanya di memori. Kunci dicatat di sesi dan,
    bila pr ada, di _kerja/<game>/enkripsi.json (per file) agar Inject berikutnya konsisten."""
    if not SET.get("unity_deteksi_xor", True) or not isinstance(data, (bytes, bytearray)) or not data:
        return data
    if jenis == "bundle" and (data[:2] == b"\x1f\x8b" or _RE_WEBDATA.match(data) or _mirip_serialized(bytes(data[:48]), len(data))):
        return data                                    # bentuknya sudah dikenal: tidak perlu menebak kunci
    valid = _il2cpp_valid if jenis == "metadata" else (lambda d: d.startswith(tuple(XOR_MAGIC["bundle"])))
    if any(data.startswith(m) for m in XOR_MAGIC[jenis]):
        if jenis != "metadata" or valid(data) or len(data) < 8:
            return data
        for k in range(1, 256):                       # magic benar tetapi versi aneh: hanya header 4..8 yang di-XOR
            d2 = bytes(data[:4]) + bytes(b ^ k for b in data[4:8]) + bytes(data[8:])
            if valid(d2):
                _xor_catat(pr, path, {"jenis": "header48", "kunci": f"{k:02x}"})
                return d2
        return data
    for m in XOR_MAGIC[jenis]:
        k = xor_cari_kunci(data, m)
        if k:
            d2 = xor_terapkan(data, k)
            if valid(d2):
                _xor_catat(pr, path, {"jenis": "penuh", "kunci": k.hex()})
                return d2
    if jenis == "bundle":                             # kunci 5..12 byte dan/atau byte sampah sebelum UnityFS
        t = unity_tebak_kunci(bytes(data[:65600]))
        if t:
            k, awal = t
            d2 = xor_terapkan(bytes(data[awal:]), k) if k else bytes(data[awal:])
            if valid(d2):
                _xor_catat(pr, path, {"jenis": "awal" if awal else "penuh", "kunci": k.hex(), "awal": awal,
                                      "sampah": bytes(data[:awal]).hex()} if awal else {"jenis": "penuh", "kunci": k.hex()})
                return d2
    return data


def _xor_catat(pr, path, info):
    XOR_SESI[os.path.abspath(path)] = info
    if pr is None:
        return
    f = _file_enkripsi(pr)
    try:
        semua = baca_json(f) if os.path.exists(f) else {}
    except Exception:
        semua = {}
    rel = _rel_game(pr, path)
    if semua.get(rel) != info:
        semua[rel] = info
        os.makedirs(pr.kerja, exist_ok=True)
        simpan_json(f, semua)
        print(f"  [Info] {rel} di-XOR ringan oleh game (kunci {len(bytes.fromhex(info['kunci']))} byte); "
              "dibuka di memori dan dienkripsi lagi saat Inject.")


def xor_tutup(data, path, pr=None):
    """Enkripsi ulang dengan kunci yang sama sebelum ditulis (kebalikan xor_buka)."""
    info = XOR_SESI.get(os.path.abspath(path))
    if info is None and pr is not None:
        try:
            info = (baca_json(_file_enkripsi(pr)) or {}).get(_rel_game(pr, path))
        except Exception:
            info = None
    if not info:
        return data
    k = bytes.fromhex(info["kunci"])
    if info["jenis"] == "awal":
        return bytes.fromhex(info["sampah"]) + (xor_terapkan(data, k) if k else bytes(data))
    if info["jenis"] == "header48":
        return bytes(data[:4]) + bytes(b ^ k[0] for b in data[4:8]) + bytes(data[8:])
    return xor_terapkan(data, k)


def _unity_kandidat(root):
    """-> [(rel_utama, [path_bagian...])] file yang mungkin aset/bundle Unity (file .splitN digabung)."""
    out, pecahan = [], {}
    for r, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in ("Managed", "il2cpp_data", "Plugins", "MonoBleedingEdge") and not x.startswith("_")]
        for f in fs:
            full = os.path.join(r, f)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            m = re.match(r"^(.*)\.split(\d+)$", rel)
            if m:
                pecahan.setdefault(m.group(1), []).append((int(m.group(2)), full))
                continue
            low = f.lower()
            if low.endswith((".dll", ".so", ".xml", ".png", ".jpg", ".ogg", ".mp4", ".wav", ".ress", ".resource", ".config", ".js", ".html", ".exe")):
                continue
            try:
                if os.path.getsize(full) < 64:
                    continue
                with open(full, "rb") as fh:
                    kepala = fh.read(48)
                    if low.endswith((".unityweb", ".br", ".gz", ".data")) and SET.get("unity_webgl_brotli", True) and \
                            (brotli_unity(kepala) or _RE_WEBDATA.match(kepala)
                             or (kepala[:2] == b"\x1f\x8b" and _RE_WEBDATA.match(_gzip_awal(kepala + fh.read(65536))))):
                        out.append((rel, [full]))
                        continue
            except OSError:
                continue
            if low.endswith((".json", ".txt", ".info", ".dat", ".hash", ".bin", ".bytes")):
                if kepala.startswith(TANDA_BUNDLE):          # bundle yang disamarkan dengan ekstensi lain
                    out.append((rel, [full]))
                continue
            if kepala.startswith(TANDA_BUNDLE) or _mirip_serialized(kepala, os.path.getsize(full)) or \
                    (SET.get("unity_deteksi_xor", True) and any(xor_cari_kunci(kepala, m) for m in XOR_MAGIC["bundle"])):
                out.append((rel, [full]))
                continue
            if SET.get("unity_deteksi_xor", True) and (low.endswith((".bundle", ".unity3d", ".ab", ".assetbundle"))
                                                       or "streamingassets/" in rel.lower()):
                with open(full, "rb") as fh:
                    if unity_tebak_kunci(fh.read(65600)):
                        out.append((rel, [full]))
    for rel, bag in pecahan.items():
        out.append((rel, [p for _, p in sorted(bag)]))
    return sorted(out)


def _mirip_serialized(h, ukuran):
    if len(h) < 20:
        return False
    v = struct.unpack(">I", h[8:12])[0]
    if 9 <= v <= 50:
        if v >= 22:
            return len(h) >= 32 and struct.unpack(">Q", h[24:32])[0] == ukuran
        return struct.unpack(">I", h[4:8])[0] == ukuran
    return False


def _gabung(bagian):
    if len(bagian) == 1:
        with open(bagian[0], "rb") as f:
            return f.read()
    out = bytearray()
    for p in bagian:
        with open(p, "rb") as f:
            out += f.read()
    return bytes(out)


def _csv_sel(teks, pemisah):
    """CSV/TSV -> [[(mulai, akhir, nilai, berkutip)]] per baris (posisi dipertahankan).
    Kutip di awal sel hanya pembungkus bila penutupnya tepat di ujung sel. '"Halo." ...katanya' = kutip kalimat biasa:
    seluruh selnya satu teks (dulu hanya isi kutipnya yang terbaca dan sisanya hilang)."""
    baris, sel, i, n = [], [], 0, len(teks)
    polos = '"' in teks and len(_RE_KOMA_TIRU.findall(teks)) >= 3      # pembaca tabel game ini tidak mengenal sel berkutip
    while i <= n:
        if i < n and teks[i] == '"':
            j, buf = i + 1, []
            while j < n:
                if teks[j] == '"':
                    if j + 1 < n and teks[j + 1] == '"':
                        buf.append('"')
                        j += 2
                        continue
                    break
                buf.append(teks[j])
                j += 1
            nilai = "".join(buf)
            pecah = pemisah in nilai or "\n" in nilai
            if j < n and (j + 1 >= n or teks[j + 1] in (pemisah, "\n", "\r")) and not (polos and pecah):
                sel.append((i, j + 1, nilai, True))
                i = j + 1
            else:
                k = j + 1 if j < n and "\n" not in nilai and not polos else i
                while k < n and teks[k] not in (pemisah, "\n", "\r"):
                    k += 1
                sel.append((i, k, teks[i:k], False))
                i = k
        else:
            j = i
            while j < n and teks[j] not in (pemisah, "\n", "\r"):
                j += 1
            sel.append((i, j, teks[i:j], False))
            i = j
        if i >= n:
            baris.append(sel)
            break
        if teks[i] == pemisah:
            i += 1
            continue
        if teks[i] == "\r":
            i += 1
        if i < n and teks[i] == "\n":
            i += 1
        baris.append(sel)
        sel = []
    return [b for b in baris if any(s[2].strip() for s in b)]


def kolom_bahasa(br):
    """Kolom per bahasa menurut baris judulnya -> {nomor kolom: kode bahasa}. Isinya ikut diperiksa: "id" hampir selalu nomor
    baris (bukan Indonesia), "no" nomor, "it"/"de" bisa singkatan lain. Kolom kosong di samping bahasa lain = slot bahasa."""
    calon = {i: KODE_BAHASA.get(s[2].strip().lower()) for i, s in enumerate(br[0])}
    calon = {i: k for i, k in calon.items() if k}
    out = {}
    for i, k in calon.items():
        isi = [b[i][2] for b in br[1:400] if i < len(b) and b[i][2].strip()]
        teks = sum(1 for x in isi if layak_teks_umum(x, True) and (kuat_teks(x) or JP.search(x)))
        if teks >= 0.3 * len(isi) and isi or not isi and i > 0 and len(calon) > 1:
            out[i] = k
    return out


def tabel_teks_ambil(teks):
    """TextAsset CSV/TSV berbahasa banyak -> (kolom_sumber, [(mulai, akhir, nilai, berkutip, kunci)]) atau None."""
    garis1 = teks.split("\n", 1)[0]
    pemisah = "\t" if garis1.count("\t") >= 1 else ("," if garis1.count(",") >= 1 else None)
    if not pemisah:
        return None
    br = _csv_sel(teks, pemisah)
    if len(br) < 2:
        return None
    kolom = {k: i for i, k in kolom_bahasa(br).items()}
    if not kolom:
        return None
    sumber = KODE_SUMBER.get(SET.get("bahasa_sumber"), "")
    pilih = sumber if sumber in kolom else ("en" if "en" in kolom else ("ja" if "ja" in kolom else sorted(kolom)[0]))
    slot = unity_slot(pilih, kolom)
    kt = kolom[slot]                                     # kolom yang ditulisi (bawaan = kolom sumber)
    cad = [kolom[x] for x in urut_cadangan(pilih, kolom)]
    out = []
    for b in br[1:]:
        if kt >= len(b):
            continue
        ki = next((i for i in cad if i < len(b) and b[i][2].strip()), None)
        if ki is not None and layak_teks_umum(b[ki][2], True):
            out.append(b[kt][:2] + (b[ki][2], b[kt][3]) + (b[0][2] if b else "",))
    return pilih + (f">{slot}" if slot != pilih else ""), out


def tabel_teks_ganti(teks, ganti):
    """ganti: {mulai: (akhir, baru, berkutip)}"""
    pemisah = "\t" if teks.split("\n", 1)[0].count("\t") else ","
    bagian, i = [], 0
    for a in sorted(ganti):
        b, baru, kutip = ganti[a]
        perlu = kutip or any(c in baru for c in (pemisah, '"', "\n", "\r"))
        bagian.append(teks[i:a])
        bagian.append('"' + baru.replace('"', '""') + '"' if perlu else baru)
        i = b
    bagian.append(teks[i:])
    return "".join(bagian)


RE_BARIS_PERINTAH = re.compile(r"^\s*(?:[@#/*;{}<\[=$&]|//|--|\w+\s*=|\w+\(|[\w.]+:\s*$)")


_RE_WAKTU_LRC = re.compile(r"\s*(?:\[\d{1,3}:\d\d(?:[.:]\d{1,3})?\]\s*)+")


def baris_teks_ambil(teks):
    """TextAsset teks biasa: dipakai hanya bila sebagian besar barisnya kalimat. -> [(no, mulai, akhir, teks, pembicara)]"""
    br = teks.split("\n")
    isi = [(no, b.rstrip("\r")) for no, b in enumerate(br) if b.strip()]
    if len(isi) < 3:
        return []
    out = []
    for no, b in isi:
        if RE_BARIS_PERINTAH.match(b) and not _RE_WAKTU_LRC.match(b):
            continue
        w = _RE_WAKTU_LRC.match(b)
        if w:
            if w.end() < len(b) and layak_teks_umum(b[w.end():], True):
                out.append((no, w.end(), len(b.rstrip()), b[w.end():].rstrip(), ""))
            continue
        m = re.match(r"^(\s*)(?:([^\s:：「]{1,20})\s*[:：]\s*)?(.+?)\s*$", b)
        if not m or not layak_teks_umum(m.group(3), True):
            continue
        out.append((no, m.start(3), m.end(3), m.group(3), m.group(2) or ""))
    return out if len(out) >= 0.6 * len(isi) else []


def _jelajah_tree(v, jalur, out, kunci=""):
    """MonoBehaviour typetree -> [(jalur, teks, jenis)] untuk string di kunci teks (atau berhuruf Jepang)."""
    if isinstance(v, str):
        k = kunci.lower().lstrip("_")
        k2 = k[2:] if k.startswith("m_") else k
        if k in KUNCI_BUKAN or k2 in KUNCI_BUKAN or k2 in KUNCI_NAMA or kunci.lower() in FIELD_LEWATI:
            return
        if (k in KUNCI_TEKS or k2 in KUNCI_TEKS) and layak_teks_umum(v, True):
            out.append((jalur, v, "ui" if k == "m_text" else "dialog"))
        elif JP.search(v) and layak_teks_umum(v):
            out.append((jalur, v, "dialog"))
    elif isinstance(v, dict):
        for k, x in v.items():
            if k in ("m_Script", "m_GameObject", "m_PathID", "m_FileID", "m_Name", "m_EditorClassIdentifier"):
                continue
            _jelajah_tree(x, jalur + [k], out, k)
    elif isinstance(v, list):
        if len(v) > 20000:
            return
        for i, x in enumerate(v):
            _jelajah_tree(x, jalur + [i], out, kunci)


def mirip_kalimat(t):
    """String yang jelas kalimat tampilan (>= 3 kata berhuruf, bukan id/jalur): dipakai untuk melaporkan teks
    yang tidak diambil karena nama field-nya tidak dikenal."""
    s = (t or "").strip()
    if len(s) < 8 or nilai_bukan_teks(s) or RE_JALUR_FILE.search(s) or s[:1] in "{[<":
        return False
    kata = re.findall(r"[^\W\d_]{2,}", s)
    return len(kata) >= 3 and sum(c.isalpha() for c in s) >= 0.5 * len(s.replace(" ", ""))


def kalimat_field_lain(tree, diambil):
    """MonoBehaviour typetree: kalimat di field yang tidak diambil -> [(nama_field, teks)]. diambil: set jalur json."""
    out = []

    def jalan(v, jalur, kunci):
        if isinstance(v, str):
            k = kunci.lower()
            if k in FIELD_LEWATI or k in ("m_name", "m_script") or kunci.lower().lstrip("_") in KUNCI_NAMA:
                return
            if json.dumps(jalur, ensure_ascii=False) not in diambil and mirip_kalimat(v):
                out.append((kunci or "?", v))
        elif isinstance(v, dict):
            for k, x in v.items():
                if k not in ("m_Script", "m_GameObject", "m_PathID", "m_FileID", "m_Name"):
                    jalan(x, jalur + [k], k)
        elif isinstance(v, list) and len(v) <= 20000:
            for i, x in enumerate(v):
                jalan(x, jalur + [i], kunci)
    jalan(tree, [], "")
    return out


ISI_ASET_MAKS = 4 << 20

# ---------- Naninovel: pilih teks menurut jenis baris/perintah skrip (bukan menebak dari bentuk teks) ----------
# Aset skrip Naninovel (SerializeReference) menyimpan tiap baris & perintah sebagai: nama kelas, namespace
# ("Naninovel..."), assembly ("Elringus.Naninovel.Runtime"), lalu datanya. String pertama data = nama skrip
# (posisi putar), lalu parameter. Hanya teks yang tampil ke pemain yang diambil:
#   PrintText (isi baris dialog/narasi), AddChoice (teks pilihan). Parameter pertama selalu diambil (juga kalimat
#   satu kata seperti "Yes", "Wait!"); parameter berikutnya hanya bila kalimat berspasi (mis. label nama tampil),
#   sehingga id pembicara ("Guard"), target lompat, rupa karakter, dsb. tidak tersentuh.
# Baris perintah lain (ModifyCharacter, SetCustomVariable, Goto, ...), label dan komentar dilewati seluruhnya.
NANI_ASSEMBLY = "Elringus.Naninovel.Runtime"
NANI_TEKS = {"PrintText", "AddChoice"}
_RE_ID_NANI = re.compile(r"[\w.\-]+")


def naninovel_aset(semua):
    return any(t == NANI_ASSEMBLY for _, _, t in semua)


def naninovel_pilih(semua, pembicara=None):
    """semua: hasil unity_pindai_biner(saring=False) dari satu aset skrip Naninovel.
    -> (daftar (offset, teks) yang diambil, {offset: alasan dilewati})
    pembicara (dict, opsional) diisi {offset kalimat PrintText: id pembicara} (parameter id sesudah kalimatnya)."""
    ambil, alasan = [], {}
    konteks, ke, nama_skrip_dilewati = None, 0, False
    teks_kini = None
    i, n = 0, len(semua)
    while i < n:
        o, u, t = semua[i]
        if i + 2 < n and semua[i + 2][2] == NANI_ASSEMBLY and semua[i + 1][2].startswith("Naninovel") \
                and re.fullmatch(r"[A-Za-z_]\w*", t):
            konteks, ke, nama_skrip_dilewati = t, 0, False
            i += 3
            continue
        i += 1
        if konteks is None:
            continue
        if not nama_skrip_dilewati and _RE_ID_NANI.fullmatch(t):
            nama_skrip_dilewati = True                  # nama skrip / posisi putar
            continue
        nama_skrip_dilewati = True
        if konteks not in NANI_TEKS:
            if re.search(r"[^\W\d_]", t):
                alasan[o] = f"Naninovel {konteks}: bukan teks tampilan"
            continue
        pertama = ke == 0
        ke += 1
        if not re.search(r"[^\W\d_]", t) or teks_kode_unity(t):
            alasan[o] = f"Naninovel {konteks}: kode"
        elif pertama or (" " in t.strip() and _teks_layak_biner(t)):
            ambil.append((o, t))
            teks_kini = o if pertama and konteks == "PrintText" else None
        else:
            alasan[o] = f"Naninovel {konteks}: id/parameter"
            if pembicara is not None and teks_kini is not None and ke == 2 and _RE_ID_NANI.fullmatch(t):
                pembicara[teks_kini] = t                 # id pembicara: dipakai sebagai konteks & istilah, tidak diubah
                teks_kini = None
    return ambil, alasan


def catat_isi_aset(daftar, berkas, raw, isi_b, bernama=None, alasan_lain=None):
    """Catat SEMUA string serialisasi di MonoBehaviour biner beserta statusnya (diambil / dilewati + alasan), untuk
    melacak teks yang tampil di game tapi tidak ikut diterjemahkan."""
    try:
        diambil = {p.split("/")[1] for p, *_ in isi_b}
        field = {}
        if bernama:
            for o, u, t, jalur in bernama[0]:
                field[str(o)] = jalur
        semua = unity_pindai_biner(raw, saring=False)
        for o, u, t in semua:
            if not re.search(r"[^\W\d_]", t):
                if alasan_lain and o in alasan_lain and alasan_lain[o].startswith("Naninovel P"):
                    # parameter PrintText/AddChoice tanpa huruf: ditulis lengkap (byte kendali terlihat) untuk dilacak
                    daftar.append(f"{berkas} | b/{o}{'*' if o % 4 else ''} | dilewati: {alasan_lain[o]} | "
                                  + json.dumps(t, ensure_ascii=True)[1:-1][:300])
                continue
            if str(o) in diambil:
                st = "diambil"
            elif alasan_lain and o in alasan_lain:
                st = "dilewati: " + alasan_lain[o]
            elif o == 28:
                continue              # nama objek (m_Name)
            elif teks_kode_unity(t):
                st = "dilewati: kode/teks contoh"
            elif str(o) in field:
                st = f"dilewati: field {field[str(o)]}"
            elif not _teks_layak_biner(t):
                if " " not in t.strip():
                    continue          # satu kata/id (nama kelas, hash, nama skrip): derau, tidak ditulis
                st = "dilewati: bukan kalimat (id/jalur)"
            else:
                st = "dilewati: field tidak dikenal" if bernama else "dilewati"
            daftar.append(f"{berkas} | b/{o}{'*' if o % 4 else ''} | {st} | " + re.sub(r"\s+", " ", t)[:300])
        # PrintText yang pembicaranya terbaca tetapi kalimatnya tidak ditemukan: tulis byte mentah sebelumnya (hex)
        # supaya bentuk penyimpanan kalimat itu bisa dilihat.
        if alasan_lain:
            ambil_o = sorted(int(x) for x in diambil if x.isdigit())
            n_hex = 0
            for o in sorted(alasan_lain):
                if alasan_lain[o] != "Naninovel PrintText: id/parameter" or n_hex >= 30:
                    continue
                awal = max(0, o - 300)
                if any(awal <= a_ < o for a_ in ambil_o):
                    continue
                n_hex += 1
                daftar.append(f"{berkas} | b/{o} | periksa: PrintText tanpa kalimat, hex {o - awal} byte sebelumnya | "
                              + bytes(raw[awal:o]).hex())
    except Exception:
        pass


def tulis_isi_aset(pr, daftar):
    f = os.path.join(pr.kerja, "unity_isi_aset.txt")
    if not daftar:
        if os.path.exists(f):
            os.remove(f)
        return
    try:
        os.makedirs(pr.kerja, exist_ok=True)
        tulis, n = [], 0
        for b in daftar:
            n += len(b.encode("utf-8")) + 1
            if n > ISI_ASET_MAKS:
                tulis.append(f"... dipotong: {len(daftar) - len(tulis)} baris lagi")
                break
            tulis.append(b)
        with open(f, "w", encoding="utf-8") as o:
            o.write("Peta teks: semua string di MonoBehaviour, bertypetree (posisi t/jalur) maupun tanpa typetree "
                    "(posisi b/offset): file aset::id | posisi | status | teks [| kelas].\n"
                    "Cari kalimat yang tampil di game tapi tidak terjemah untuk melihat alasannya.\n"
                    f"Ditulis NgertiGame {VERSI} saat Ambil teks, {time.strftime('%Y-%m-%d %H:%M:%S')}. "
                    "Posisi bertanda * = kalimat yang mulai tidak di kelipatan 4 byte.\n\n")
            o.write("\n".join(tulis))
        print(f"  Daftar semua teks yang ditemukan di aset (diambil/dilewati): {f}")
    except OSError:
        pass


def lapor_field_lain(lain):
    """lain: Counter {field: [jumlah, contoh]} -> cetak saran allow_field."""
    if not lain:
        return
    urut = sorted(lain.items(), key=lambda x: -x[1][0])
    bagian = []
    for f, (n, contoh) in urut[:4]:
        bagian.append('%s (%dx, mis. "%s")' % (f, n, re.sub(r"\s+", " ", contoh).strip()[:50]))
    print(f"  [Info] {sum(v[0] for _, v in urut)} kalimat tidak diambil karena nama field-nya tidak dikenal sebagai teks: "
          + "; ".join(bagian))
    print(f"         Bila itu teks yang tampil di game, tambahkan 'allow_field: {urut[0][0]}' di aturan_unity.txt "
          "(folder kerja game) lalu Ambil teks lagi.")


def _tree_ambil(tree, jalur):
    for k in jalur:
        tree = tree[k]
    return tree


def _tree_set(tree, jalur, nilai):
    for k in jalur[:-1]:
        tree = tree[k]
    tree[jalur[-1]] = nilai


# ---------- UI Toolkit (Unity 2021+): UXML & USS ----------
_UXML_ATTR = ("text", "title", "tooltip", "label", "placeholder-text")
_RE_UXML = re.compile(r"(?<![\w-])(text|title|tooltip|label|placeholder-text)\s*=\s*(\"([^\"]*)\"|'([^']*)')")
_RE_USS = re.compile(r"(?m)^\s*([-\w]+)\s*:\s*\"((?:[^\"\\\n]|\\.)*)\"")
_XML_ESC = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&apos;": "'", "&#39;": "'", "&#10;": "\n"}


def _xml_buka(t):
    return re.sub(r"&(amp|lt|gt|quot|apos|#39|#10);", lambda m: _XML_ESC[m.group(0)], t)


def _xml_tutup(t, kutip='"'):
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "&#10;")
    return t.replace('"', "&quot;") if kutip == '"' else t.replace("'", "&apos;")


def uitk_layak(t):
    t = t.strip()
    if not t or not re.search(r"[^\W\d_]", t):
        return False
    if re.fullmatch(r"[a-z]+[A-Z][\w]*|[\w]*_[\w]*|[\w.-]+\.(png|uss|uxml|ttf|asset|json)|#[0-9a-fA-F]{3,8}", t):
        return False
    return True


def uxml_ambil(teks):
    """-> [(k, baris, atribut, nilai)] atribut teks di UXML (nama/kelas/style/id tidak diambil)."""
    out = []
    for k, m in enumerate(_RE_UXML.finditer(teks)):
        v = _xml_buka(m.group(3) if m.group(3) is not None else m.group(4))
        if uitk_layak(v):
            out.append((k, teks.count("\n", 0, m.start()) + 1, m.group(1), v))
    return out


def uxml_ganti(teks, ganti):
    """ganti {k: teks_baru} -> UXML baru (escaping XML sesuai jenis kutip)."""
    def f(m, c=[-1]):
        c[0] += 1
        if c[0] not in ganti:
            return m.group(0)
        kutip = '"' if m.group(3) is not None else "'"
        return f"{m.group(1)}={kutip}{_xml_tutup(ganti[c[0]], kutip)}{kutip}"
    return _RE_UXML.sub(lambda m, c=[-1]: f(m, c), teks)


def uss_ambil(teks):
    """-> [(k, baris, properti, nilai)] nilai string di USS yang jelas teks (bukan url/resource/font/--unity-*)."""
    out = []
    for k, m in enumerate(_RE_USS.finditer(teks)):
        prop, v = m.group(1), m.group(2).replace('\\"', '"')
        if prop.startswith(("--", "-unity-")) or "font" in prop or prop in ("background-image", "cursor") or \
                re.match(r"(?i)(url|resource)\(", v) or not uitk_layak(v):
            continue
        out.append((k, teks.count("\n", 0, m.start()) + 1, prop, v))
    return out


def uss_ganti(teks, ganti):
    def f(m, c=[-1]):
        c[0] += 1
        if c[0] not in ganti:
            return m.group(0)
        v = ganti[c[0]].replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
        return m.group(0)[:m.start(2) - m.start(0)] + v + '"'
    return _RE_USS.sub(lambda m, c=[-1]: f(m, c), teks)


def uitk_jenis(teks):
    t = teks.lstrip("\ufeff \r\n\t")
    if re.match(r"<(\?xml[^>]*>\s*)?<?(ui:)?UXML\b", t) or re.search(r"<(ui:)?UXML[\s>]", t[:400]):
        return "uxml"
    if re.search(r"(?m)^\s*[.#:\w-][^{]*\{[^}]*:[^}]*\}", t[:4000]) and not t.startswith(("{", "[")):
        return "uss"
    return None


def uitk_ekstrak_lepas(pr):
    """File .uxml/.uss lepas (StreamingAssets, folder proyek) -> entri tampilan_ui."""
    if not SET.get("unity_ui_toolkit", True):
        return []
    out = []
    for r, ds, fs in os.walk(pr.root):
        for f in sorted(fs):
            low = f.lower()
            if not low.endswith((".uxml", ".uss")):
                continue
            p = os.path.join(r, f)
            asli = pr._dest(p)
            try:
                with open(asli if os.path.exists(asli) else p, encoding="utf-8-sig") as fh:
                    teks = fh.read()
            except (OSError, UnicodeDecodeError):
                continue
            rel = os.path.relpath(p, pr.root).replace(os.sep, "/")
            jenis = "uxml" if low.endswith(".uxml") else "uss"
            for k, baris, at, v in (uxml_ambil if jenis == "uxml" else uss_ambil)(teks):
                e = entri(rel, f"{jenis}:{rel}:{baris}:{k}", v, "ui")
                e["grup"] = f"UI Toolkit {os.path.basename(rel)} ({at})"
                out.append(e)
        if r[len(pr.root):].count(os.sep) >= 8:
            ds[:] = []
    if out:
        print(f"  UI Toolkit: {len(out)} teks dari file .uxml/.uss lepas.")
    return out


def uitk_inject_lepas(pr, entries, lap):
    per = {}
    for e in entries:
        tl = terjemahan_valid(e, KODE_UNITY, lap)
        if tl is not None:
            per.setdefault(e["file"], []).append((e, tl))
    n = 0
    for rel, daftar in per.items():
        p = os.path.join(pr.root, *rel.split("/"))
        if not os.path.exists(p):
            for e, _ in daftar:
                lap.lewati(e, "file UI Toolkit tidak ada lagi")
            continue
        pr.cadangkan(p)
        asli = pr._dest(p)
        with open(asli if os.path.exists(asli) else p, encoding="utf-8-sig") as fh:
            teks = fh.read()
        jenis = "uxml" if rel.lower().endswith(".uxml") else "uss"
        ada = {k: v for k, _, _, v in (uxml_ambil if jenis == "uxml" else uss_ambil)(teks)}
        gg = {}
        for e, tl in daftar:
            k = int(e["path"].rsplit(":", 1)[1])
            if ada.get(k) != e["original"]:
                lap.lewati(e, "isi file UI Toolkit berubah (ekstrak ulang)")
                continue
            gg[k] = tl
        if not gg:
            continue
        baru = (uxml_ganti if jenis == "uxml" else uss_ganti)(teks, gg)
        cek = {k: v for k, _, _, v in (uxml_ambil if jenis == "uxml" else uss_ambil)(baru)}
        if any(cek.get(k) != (t if jenis == "uxml" else t.replace("\n", " ")) for k, t in gg.items()):
            for e, _ in daftar:
                lap.lewati(e, f"{rel}: verifikasi UI Toolkit gagal -> asli dipakai")
            continue
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(baru)
        lap.dipakai += len(gg)
        n += 1
    return n


SA_EKSTENSI = (".txt", ".json", ".csv", ".xml", ".tsv", ".ini", ".bytes", ".dat")
_SA_LEWATI = re.compile(r"(?i)(^|/)(aa|bin|il2cpp|managed|metadata)(/|$)|(^|/)(catalog[^/]*|settings|link|"
                        r"buildinfo|runtimeinitializeonloads|scriptingassemblies|boot)\.(json|xml|txt|bin|hash)$|\.hash$")


def sa_berkas(pr):
    """-> [(rel, path)] file teks di StreamingAssets: PC di <nama>_Data/StreamingAssets, APK langsung di assets/
    (kecuali bin/ dan aa/ Addressables). Dipakai Ekstrak dan Inject."""
    if not SET.get("unity_streaming_assets", True):
        return []
    akar = []
    for r, ds, fs in os.walk(pr.root):
        for x in ds:
            if x == "StreamingAssets":
                akar.append(os.path.join(r, x))
        ds[:] = [x for x in ds if x != "StreamingAssets" and not x.startswith("_")]
        if r[len(pr.root):].count(os.sep) >= 2:
            ds[:] = []
    if not akar and os.path.isdir(os.path.join(pr.root, "bin", "Data")):
        akar.append(pr.root)                                   # APK: isi StreamingAssets ada di assets/
    out = []
    for a in akar:
        for r, ds, fs in os.walk(a):
            ds.sort()
            for f in sorted(fs):
                p = os.path.join(r, f)
                rel = os.path.relpath(p, pr.root).replace(os.sep, "/")
                dalam = os.path.relpath(p, a).replace(os.sep, "/")
                if not f.lower().endswith(SA_EKSTENSI) or _SA_LEWATI.search(dalam):
                    continue
                try:
                    if os.path.getsize(p) > 20 * 1024 * 1024:
                        continue
                except OSError:
                    continue
                out.append((rel, p))
            if r[len(a):].count(os.sep) >= 8:
                ds[:] = []
    return out


def _sa_baca(pr, p):
    asli = pr._dest(p)
    with open(asli if os.path.exists(asli) else p, "rb") as fh:
        return dekode_teks(fh.read())


def sa_ekstrak(pr):
    """StreamingAssets -> entri (JSON/CSV/XML/teks, encoding terdeteksi). File biner dilewati diam-diam."""
    out, n_file, enc_dipakai = [], 0, Counter()
    rel_sa = set()
    for rel, p in sa_berkas(pr):
        try:
            teks, enc = _sa_baca(pr, p)
        except OSError:
            continue
        if not teks or not teks.strip():
            continue
        try:
            _, hasil = ta_ambil(teks, rel)
        except Exception:
            continue
        if not hasil:
            continue
        n_file += 1
        enc_dipakai[enc] += 1
        rel_sa.add(rel)
        for path, v, jenis, pem in hasil:
            e = entri(rel, f"s/{path}", v, jenis)
            e["grup"] = f"StreamingAssets {os.path.basename(rel)}"
            if pem:
                e["pembicara"] = pem
            out.append(e)
    if out:
        print(f"  StreamingAssets: {len(out)} teks dari {n_file} file (encoding: "
              + ", ".join(f"{k} {n}" for k, n in enc_dipakai.most_common()) + ").")
    return out


def sa_entri(e):
    return "::" not in e["file"] and e.get("path", "").startswith("s/")


def sa_inject(pr, entries, lap):
    per = {}
    for e in entries:
        tl = terjemahan_valid(e, KODE_UNITY, lap)
        if tl is not None:
            per.setdefault(e["file"], []).append((dict(e, path=e["path"][2:]), tl))
    n = 0
    for rel, daftar in per.items():
        p = os.path.join(pr.root, *rel.split("/"))
        if not os.path.exists(p):
            for e, _ in daftar:
                lap.lewati(e, "file StreamingAssets tidak ada lagi")
            continue
        try:
            teks, enc = _sa_baca(pr, p)
        except OSError as ex:
            for e, _ in daftar:
                lap.lewati(e, f"file StreamingAssets tak terbaca ({ex})")
            continue
        if teks is None:
            for e, _ in daftar:
                lap.lewati(e, "isi file StreamingAssets bukan teks lagi (ekstrak ulang)")
            continue
        baru, k = ta_ganti(teks, daftar, lap, enc)
        if not k:
            continue
        try:
            data = enkode_teks(baru, enc)
            ok = dekode_teks(data)[0] == baru
            if ok and baru.lstrip()[:1] in "{[" and teks.lstrip()[:1] in "{[":
                json.loads(baru)
        except (UnicodeEncodeError, ValueError):
            ok = False
        if not ok:
            for e, _ in daftar:
                lap.lewati(e, f"{rel}: verifikasi StreamingAssets gagal -> asli dipakai")
            continue
        pr.cadangkan(p)
        with open(p, "wb") as fh:
            fh.write(data)
        lap.dipakai += k
        n += 1
    return n


def unity_teks_mb(tree, locale_pilih, slot=None):
    """-> (jenis_sumber, [(jalur, teks, kind, pembicara)]). I2: jalur menunjuk slot bahasa yang DITULISI (slot, bawaan
    = bahasa sumber); teksnya dari bahasa sumber, atau dari bahasa lain bila baris itu kosong di bahasa sumber."""
    out = []
    src = tree.get("mSource") if isinstance(tree, dict) else None
    if isinstance(src, dict) and isinstance(src.get("mTerms"), list) and isinstance(src.get("mLanguages"), list):
        kode = [KODE_BAHASA.get(str(l.get("Code") or l.get("Name") or "").lower(), str(l.get("Code", "")).lower())
                for l in src["mLanguages"]]
        if not kode:
            return "i2", out
        idx = kode.index(locale_pilih) if locale_pilih in kode else (kode.index("en") if "en" in kode else 0)
        tulis = kode.index(slot) if slot and slot in kode else idx
        cad = [kode.index(x) for x in urut_cadangan(kode[idx], kode)]
        for ti, t in enumerate(src["mTerms"]):
            if t.get("TermType", 0) != 0:
                continue
            bahasa = t.get("Languages") or []
            j = next((j for j in cad if j < len(bahasa) and isinstance(bahasa[j], str) and bahasa[j].strip()), None)
            if j is None or tulis >= len(bahasa):
                continue
            if layak_teks_umum(bahasa[j], True):
                out.append((["mSource", "mTerms", ti, "Languages", tulis], bahasa[j], "dialog", ""))
        return f"i2:{kode[idx]}" + (f">{kode[tulis]}" if tulis != idx else ""), out
    if isinstance(tree, dict) and isinstance(tree.get("m_TableData"), list) and "m_LocaleId" in tree:
        loc = str((tree.get("m_LocaleId") or {}).get("m_Code", "")).lower()
        for i, x in enumerate(tree["m_TableData"]):
            s = x.get("m_Localized")
            if isinstance(s, str) and layak_teks_umum(s, True):
                out.append((["m_TableData", i, "m_Localized"], s, "dialog", ""))
        return f"stringtable:{loc}", out
    if isinstance(tree, dict) and isinstance(tree.get("m_VisualElementAssets"), list) and \
            SET.get("unity_ui_toolkit", True):                      # UXML yang sudah diimpor (VisualTreeAsset)
        for kunci in ("m_VisualElementAssets", "m_TemplateAssets"):
            for i, el in enumerate(tree.get(kunci) or []):
                props = el.get("m_Properties") if isinstance(el, dict) else None
                if not isinstance(props, list):
                    continue
                for j in range(0, len(props) - 1, 2):
                    if props[j] in _UXML_ATTR and isinstance(props[j + 1], str) and uitk_layak(props[j + 1]):
                        out.append(([kunci, i, "m_Properties", j + 1], props[j + 1], "ui", ""))
        return "uxml", out
    hasil = []
    _jelajah_tree(tree, [], hasil)
    return "mb", [(j, t, k, "") for j, t, k in hasil]


def stringtable_entri(calon_st):
    """Tabel Unity Localization per bahasa -> entri. Tabel satu koleksi (nama "<koleksi>_<kode>", atau SharedTableData
    yang sama) dipasangkan lewat m_Id: teks dari bahasa sumber (cadangan bahasa lain bila kosong), ditulis ke slot
    unity_slot (bawaan = bahasa sumber).
    -> ([(berkas, jalur, teks, nama, koleksi, label, sf, asli_slot|None)], info)"""
    koleksi, baris = {}, Counter()
    for l, berkas, nama, rel, tree, sfn in calon_st:
        kb = kode_bahasa_unity(l)
        n_l = str(nama or "")
        if l and n_l.lower().endswith("_" + l.lower()):
            kol = n_l[:-len(l) - 1]
        else:
            sd = tree.get("m_SharedData") or {}
            kol = f"{n_l or 'tabel'}#{sd.get('m_PathID', '')}" if isinstance(sd, dict) else n_l
        isi = {}
        for i, x in enumerate(tree.get("m_TableData") or []):
            if isinstance(x, dict) and "m_Id" in x:
                isi[x["m_Id"]] = (i, x.get("m_Localized"))
        baris[kb] += sum(1 for _, v in isi.values() if isinstance(v, str) and v.strip())
        koleksi.setdefault(kol, {}).setdefault(kb, (berkas, nama, isi, sfn))
    ada = set(baris)
    sumber = _locale_unity(sorted(ada))
    slot = unity_slot(sumber, ada)
    info = {"sumber": sumber, "slot": slot, "slot_minta": kode_bahasa_unity(SET.get("unity_slot_bahasa") or ""), "baris": dict(baris), "tabel": Counter(),
            "cadangan": 0, "tanpa_slot": 0}
    out = []
    for kol, per in koleksi.items():
        tulis = slot if slot in per else (sumber if sumber in per else None)
        if tulis is None:
            continue
        if tulis != slot:
            info["tanpa_slot"] += 1
        urut = [x for x in urut_cadangan(sumber, set(per)) if x in per]
        berkas, nama, isi_t, sfn = per[tulis]
        label = sumber + (f">{tulis}" if tulis != sumber else "")
        n = 0
        for mid, (i, kini) in isi_t.items():
            v = None
            for k in urut:
                c = per[k][2].get(mid)
                if c and isinstance(c[1], str) and c[1].strip():
                    v = c[1]
                    if k != sumber:
                        info["cadangan"] += 1
                    break
            if v is None or not layak_teks_umum(v, True):
                continue
            out.append((berkas, ["m_TableData", i, "m_Localized"], v, nama, kol, label, sfn,
                        None if kini == v else (kini if isinstance(kini, str) else "")))
            n += 1
        if n:
            info["tabel"][label] += 1
    return out, info


class UnitySumber:
    def __init__(self, pr, bersih=True):
        self.pr = pr
        self.daftar = _unity_kandidat(pr.root)
        self.bersih = bersih

    def bagian_bersih(self, bagian):
        out = []
        for p in bagian:
            a = self.pr._dest(p)
            out.append(a if self.bersih and os.path.exists(a) else p)
        return out


def _env_dari(data):
    U = unitypy()
    return U.load(data)


def _baca_obj(obj):
    try:
        return obj.read()
    except MemoryError:                  # memori penuh: dicoba sekali lagi setelah dilepas, lalu dilaporkan (bukan None)
        gc.collect()
        return obj.read()
    except Exception:
        return None


# --- Teks dalam berkas: deteksi encoding & ambil/ganti satu sumber (TextAsset, .bytes, StreamingAssets) ---
_RENTANG_WAJAR = re.compile("[\t\n\r\x20-\x7e\u00a0-\u024f\u0370-\u04ff\u2000-\u206f\u2190-\u27bf\u3000-\u30ff"
                            "\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]")

_TAK_WAJAR = re.compile("[^" + _RENTANG_WAJAR.pattern[1:] + "+")       # dihitung per deretan: jauh lebih ringan
_BYTE_TINGGI = bytes(range(0x80, 0x100))


def _teks_wajar(t):
    """Hasil decode terlihat seperti teks (bukan data biner yang kebetulan lolos decode)."""
    if not t or "\x00" in t:
        return False
    return len(t) - sum(map(len, _TAK_WAJAR.findall(t))) >= 0.97 * len(t)


def dekode_teks(b):
    """bytes -> (teks, encoding) atau (None, None) bila biner. Urutan: BOM UTF-8/UTF-16, UTF-16 tanpa BOM (pola byte
    nol), UTF-8, UTF-16 LE/BE, lalu Shift-JIS (cp932) / GBK bila banyak byte 0x80-0xFF. Encoding dipakai lagi saat
    Inject agar file ditulis balik persis dalam encoding yang sama."""
    b = bytes(b)
    if not b:
        return "", "utf-8"
    calon = []
    if b.startswith(b"\xef\xbb\xbf"):
        calon.append("utf-8-sig")
    elif b.startswith((b"\xff\xfe", b"\xfe\xff")):
        calon.append("utf-16-bom")
    else:
        n = len(b) // 2
        if len(b) >= 4 and len(b) % 2 == 0:
            nol_g, nol_p = b[1::2].count(0), b[0::2].count(0)
            if nol_g > n * 0.3 and nol_p < n * 0.05:
                calon.append("utf-16-le")
            elif nol_p > n * 0.3 and nol_g < n * 0.05:
                calon.append("utf-16-be")
        calon.append("utf-8")
        if len(b) >= 8 and len(b) % 2 == 0:
            # UTF-16 tanpa BOM dan tanpa ASCII: byte tinggi tiap huruf berulang (blok kana/kanji), byte rendah beragam
            for enc, i in (("utf-16-le", 1), ("utf-16-be", 0)):
                # jenis byte paling banyak 256: awal data yang sudah > 128 jenis byte tinggi pasti tidak lolos
                if len(set(b[i:4096:2])) <= 128 and len(set(b[i::2])) * 2 <= len(set(b[1 - i::2])):
                    calon.append(enc)
        if len(b) - len(b.translate(None, _BYTE_TINGGI)) > len(b) * 0.05:
            calon += ["cp932", "gbk"]
    for enc in calon:
        try:
            if enc == "utf-16-bom":
                t = b[2:].decode("utf-16-le" if b[:2] == b"\xff\xfe" else "utf-16-be")
                enc = "utf-16-le-bom" if b[:2] == b"\xff\xfe" else "utf-16-be-bom"
            else:
                t = b.decode(enc)
        except UnicodeDecodeError:
            continue
        if enc == "utf-8-sig":
            t = t.lstrip("\ufeff")
        if _teks_wajar(t):
            return t, enc
    return None, None


def enkode_teks(t, enc):
    """Kebalikan dekode_teks. UnicodeEncodeError bila ada huruf yang tidak ada di encoding itu (mis. cp932)."""
    if enc == "utf-16-le-bom":
        return b"\xff\xfe" + t.encode("utf-16-le")
    if enc == "utf-16-be-bom":
        return b"\xfe\xff" + t.encode("utf-16-be")
    if enc == "utf-8-sig":
        return b"\xef\xbb\xbf" + t.encode("utf-8")
    return t.encode(enc or "utf-8")


def bisa_dienkode(t, enc):
    try:
        enkode_teks(t, enc)
        return True
    except (UnicodeEncodeError, LookupError):
        return False


_RE_XML_TEKS = re.compile(r">([^<>]+)<")
_RE_XML_ATTR = re.compile(r"(?<![\w-])(text|title|label|caption|message|description|tooltip|placeholder|value)"
                          r"\s*=\s*(\"([^\"]*)\"|'([^']*)')", re.I)
_RE_XML_LEWATI = re.compile(r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<!DOCTYPE[^>]*>", re.S)


def _xml_layak(v):
    s = v.strip()
    return bool(s) and (bool(_RE_CJK.search(s)) or teks_kode_layak(s))


def xml_ambil(teks):
    """XML umum (StreamingAssets/TextAsset): isi elemen dan atribut teks. -> [(mulai, akhir, nilai, atribut)]"""
    tutup = [(m.start(), m.end()) for m in _RE_XML_LEWATI.finditer(teks)]
    def dalam_lewati(i):
        return any(a <= i < b for a, b in tutup)
    out = []
    for m in _RE_XML_TEKS.finditer(teks):
        a, b = m.start(1), m.end(1)
        isi = m.group(1)
        if dalam_lewati(a) or not isi.strip():
            continue
        kiri = len(isi) - len(isi.lstrip())
        kanan = len(isi.rstrip())
        v = _xml_buka(isi[kiri:kanan])
        if _xml_layak(v):
            out.append((a + kiri, a + kanan, v, ""))
    for m in _RE_XML_ATTR.finditer(teks):
        g = 3 if m.group(3) is not None else 4
        if dalam_lewati(m.start()):
            continue
        v = _xml_buka(m.group(g))
        if _xml_layak(v):
            out.append((m.start(g), m.end(g), v, m.group(1)))
    return sorted(out)


def xml_ganti(teks, ganti):
    """ganti: {mulai: (akhir, baru, atribut)}"""
    bagian, i = [], 0
    for a in sorted(ganti):
        b, baru, at = ganti[a]
        bagian.append(teks[i:a])
        bagian.append(_xml_tutup(baru, teks[a - 1]) if at else _xml_tutup(baru).replace("&quot;", '"').replace("&#10;", "\n"))
        i = b
    bagian.append(teks[i:])
    return "".join(bagian)


_LRC = r"\[(?:ar|ti|al|by|offset|length|re|ve|la):|\[\d{1,3}:\d\d(?:[.:]\d{1,3})?\]"        # lirik/subtitle berwaktu [00:12.00]


def tabel_angka(teks, pm):
    """True bila CSV ini tabel data (>= 3 baris, ada kolom angka): barisnya tidak boleh dianggap kalimat."""
    b = _csv_sel(teks, pm)
    if len(b) < 3:
        return False
    return any(sum(1 for x in b[1:] if i < len(x) and re.fullmatch(r"\s*-?[\d.]+%?\s*", x[i][2])) >= 0.8 * (len(b) - 1) for i in range(len(b[0])))


def ta_ambil(teks, nama=""):
    """Isi teks (TextAsset/StreamingAssets) -> (label_statistik, [(path, nilai, jenis, pembicara)]). Satu sumber
    untuk Ekstrak dan ta_ganti saat Inject."""
    CSV_CATATAN.update(ragu=[], pilihan={}, baris={})
    t0 = teks.lstrip()
    low = nama.lower()
    hasil = []
    jenis_ui = uitk_jenis(teks) if SET.get("unity_ui_toolkit", True) else None
    if jenis_ui:
        for k, baris, at, v in (uxml_ambil if jenis_ui == "uxml" else uss_ambil)(teks):
            hasil.append((f"{'x' if jenis_ui == 'uxml' else 'y'}/{k}", v, "ui", ""))
        return f"UI Toolkit {jenis_ui.upper()}", hasil
    if t0[:1] in ("{", "[") and not re.match(r"\[[\w .\-]+\]\s*\n|" + _LRC, t0):
        try:
            isi_j = json_ambil(teks)
        except ValueError:
            if t0[:1] == "{" or t0[1:2] in "[{\"":
                raise                                         # memang JSON, tetapi rusak
            isi_j = None
    else:
        isi_j = None
    if isi_j is not None:
        for a, b, v, jenis, pem, _ in isi_j:
            hasil.append((f"c/{a}", v, jenis, pem))
        ada = {x[0] for x in hasil}                          # field yang namanya tidak dikenal dinilai dari semua isinya
        hasil += [(f"c/{q[2:]}", v, jenis, pem) for q, v, jenis, pem in _lepas_json(teks) if f"c/{q[2:]}" not in ada]
        return "TextAsset JSON", sorted(hasil, key=lambda x: int(x[0][2:]))
    if t0.startswith("<") or low.endswith(".xml"):
        for a, b, v, at in xml_pilah(teks):
            hasil.append((f"m/{a}", v, "ui" if at in ("label", "title", "tooltip", "placeholder", "caption") else "dialog", ""))
        return "TextAsset XML", hasil
    tb = tabel_teks_ambil(teks)
    if tb:
        for a, b, v, kutip, kunci in tb[1]:
            hasil.append((f"c/{a}", v, "dialog", ""))
        return f"TextAsset tabel [{tb[0]}]", hasil
    if _RE_YARN.search(teks):
        return "Yarn Spinner", [(f"l/{no}/{a}", v, jenis, pem) for no, a, b, v, jenis, pem in yarn_ambil(teks)]
    pm = _pemisah_csv(teks)
    sel = _csv_sel(teks, pm) if pm else []
    if sel and (len({len(b) for b in sel[:40]}) == 1                     # tabel dengan jumlah kolom tetap
                or csv_skrip_longgar(sel)):   # tabel skrip: kolom kosong di ujung baris dibuang
        r = _lepas_csv(teks, pm)
        if r or tabel_angka(teks, pm):
            return "TextAsset tabel", [(LEPAS + q, v, jenis, pem) for q, v, jenis, pem in r]
    r = _lepas_kv(teks)
    if r:
        return "TextAsset kunci=teks", [(LEPAS + q, v, jenis, pem) for q, v, jenis, pem in r]
    for no, a, b, v, pem in baris_teks_ambil(teks):
        hasil.append((f"l/{no}/{a}", v, "dialog", pem))
    if not hasil:                                            # naskah yang separuhnya baris perintah (*label, @bg ...)
        hasil = [(LEPAS + q, v, jenis, pem) for q, v, jenis, pem in _lepas_baris(teks)]
    return "TextAsset teks", hasil


_RE_YARN = re.compile(r"(?m)^title:[^\n]*\n(?:[^\n]*\n){0,12}?---[ \t]*\r?$")


def yarn_ambil(teks):
    """Yarn Spinner (.yarn): baris ucapan dan pilihan di antara '---' dan '==='. -> [(no, mulai, akhir, teks, jenis, pembicara)]"""
    out, badan = [], False
    for no, b in enumerate(teks.split("\n")):
        b = b.rstrip("\r")
        t = b.strip()
        if t == "---":
            badan = True
            continue
        if t == "===":
            badan = False
            continue
        if not badan or not t or t.startswith(("//", "<<", "#")):
            continue
        m = re.match(r"^(\s*(?:->|=>)?\s*)(?:([^\s:<{\[][^:<{\[\n]{0,30}?)\s*:\s*)?(\S.*?)((?:\s*<<[^>]*>>|\s+#[\w:.\-]+|\s*//.*)*)\s*$", b)
        if m and layak_teks_umum(m.group(3), True):
            out.append((no, m.start(3), m.end(3), m.group(3), "pilihan" if t.startswith("->") else "dialog", m.group(2) or ""))
    return out


def xml_pilah(teks):
    """xml_ambil, lalu tiap kelompok (nama elemen atau atribut) dinilai dari semua isinya: kelompok kode dibuang dan
    elemen yang namanya tidak dikenal tetapi berisi kalimat ikut."""
    kel = {}
    for a, b, v, at in xml_ambil(teks):
        nm = at
        if not nm:
            m = re.search(r"<([\w:.\-]+)[^<>]*>\s*$", teks[max(0, a - 400):a])
            nm = m.group(1).split(":")[-1] if m else ""
        kel.setdefault((nm, bool(at)), []).append((a, b, v, at))
    out = []
    for (nm, _), isi in kel.items():
        nilai = [x[2] for x in isi]
        if jenis_kunci(nm) == "kode" and nm.lower() not in ("value", "entry", "string") and not any(kuat_teks(v) == 2 for v in nilai):
            continue
        if len(isi) >= 3 and nm and jenis_kunci(nm) == "" and not any(kuat_teks(v) == 2 for v in nilai) and len(set(nilai)) < 0.5 * len(nilai):
            continue
        out += isi
    return sorted(out)


def ta_ganti(teks, daftar, lap, enc=None):
    """daftar: [(entri, terjemahan)] dengan path dari ta_ambil -> (teks_baru, jumlah_diganti). Baris yang isinya
    sudah berubah, atau terjemahannya punya huruf yang tak ada di encoding file (mis. Shift-JIS), dilewati."""
    sah = []
    for e, tl in daftar:
        if enc and not bisa_dienkode(tl, enc):
            lap.lewati(e, f"ada huruf yang tidak bisa ditulis dalam encoding {enc} -> asli dipakai")
        else:
            sah.append((e, tl))
    daftar = sah
    if not daftar:
        return teks, 0
    p0 = daftar[0][0]["path"]
    if not p0.startswith(LEPAS) and koma_ditiru(teks):
        daftar = [(e, jaga_koma(e["original"], tl)) for e, tl in daftar]
    if p0.startswith(LEPAS):
        return lepas_ganti(teks, daftar, lap, enc)
    if p0.startswith(("x/", "y/")):
        uxml = p0.startswith("x/")
        ada = {k: v for k, _, _, v in (uxml_ambil if uxml else uss_ambil)(teks)}
        gg = {}
        for e, tl in daftar:
            k = int(e["path"][2:])
            if ada.get(k) == e["original"]:
                gg[k] = tl
            else:
                lap.lewati(e, "isi aset berubah (ekstrak ulang)")
        return (uxml_ganti if uxml else uss_ganti)(teks, gg), len(gg)
    if p0.startswith("m/"):
        posisi = {a: (b, v, at) for a, b, v, at in xml_ambil(teks)}
        gg = {}
        for e, tl in daftar:
            a = int(e["path"][2:])
            if a in posisi and posisi[a][1] == e["original"]:
                gg[a] = (posisi[a][0], tl, posisi[a][2])
            else:
                lap.lewati(e, "isi aset berubah (ekstrak ulang)")
        return xml_ganti(teks, gg), len(gg)
    if p0.startswith("c/") and teks.lstrip()[:1] in "{[":
        posisi = {a: (b, aw, v) for a, b, v, j, p, aw in json_ambil(teks)}
        for a, b, v, _ in JsonPos(teks).str:
            posisi.setdefault(a, (b, "", v))
        gg = {}
        for e, tl in daftar:
            a = int(e["path"].split("/")[1])
            if a in posisi and posisi[a][2] == e["original"]:
                gg[a] = (posisi[a][0], tl, posisi[a][1])
            else:
                lap.lewati(e, "isi aset berubah (ekstrak ulang)")
        return json_ganti(teks, gg), len(gg)
    if p0.startswith("c/"):
        tb = tabel_teks_ambil(teks)
        posisi = {a: (b, kutip) for a, b, v, kutip, k in (tb[1] if tb else [])}
        gg = {}
        for e, tl in daftar:
            a = int(e["path"].split("/")[1])
            if a in posisi:
                gg[a] = (posisi[a][0], tl, posisi[a][1])
        return tabel_teks_ganti(teks, gg), len(gg)
    ada = {(x[0], x[1]): x[2] for x in (yarn_ambil(teks) if _RE_YARN.search(teks) else baris_teks_ambil(teks))}
    gg = {}
    for e, tl in daftar:
        _, no, a = e["path"].split("/")
        if (int(no), int(a)) in ada:
            gg[int(no)] = (int(a), ada[(int(no), int(a))], tl)
    return baris_dialog_ganti(teks, gg), len(gg)


def _skrip_ta(d):
    """-> (teks, cara). cara 'str' (UTF-8 biasa), 'bytes:<enc>' (m_Script bytes) atau 'sur:<enc>' (str dari UnityPy
    yang menyimpan byte non-UTF-8 lewat surrogateescape). (None, None) bila isinya biner."""
    s = getattr(d, "m_Script", None)
    if s is None:
        s = getattr(d, "script", None)
    if isinstance(s, (bytes, bytearray)):
        t, enc = dekode_teks(s)
        return (t, f"bytes:{enc}") if t is not None else (None, None)
    if isinstance(s, str):
        try:
            raw = s.encode("utf-8", "surrogateescape")
        except UnicodeEncodeError:
            return None, None
        t, enc = dekode_teks(raw)
        if t is None:
            return None, None
        return (t, "str") if enc in ("utf-8", "utf-8-sig") and t == s.lstrip("\ufeff") else (t, f"sur:{enc}")
    return None, None


def _skrip_nilai(baru, cara):
    """Teks hasil Inject -> nilai m_Script dalam bentuk dan encoding yang sama seperti saat dibaca."""
    if cara.startswith("bytes:"):
        return enkode_teks(baru, cara[6:])
    if cara.startswith("sur:"):
        return enkode_teks(baru, cara[4:]).decode("utf-8", "surrogateescape")
    return baru


def _enc_ta(cara):
    return cara.split(":", 1)[1] if cara and ":" in cara else "utf-8"


def _locale_unity(daftar_loc):
    s = KODE_SUMBER.get(SET.get("bahasa_sumber"), "")
    if s and s in daftar_loc:
        return s
    for x in ("en", "ja"):
        if x in daftar_loc:
            return x
    return sorted(daftar_loc)[0] if daftar_loc else "en"


def kode_bahasa_unity(k):
    """Kode bahasa Unity/I2/CSV (en-US, zh-Hans, English, 日本語) -> kode pendek (en, zh, ja)."""
    k = str(k or "").strip().lower()
    return KODE_BAHASA.get(k) or KODE_BAHASA.get(k.replace("_", "-").split("-")[0]) or k.replace("_", "-").split("-")[0]


def unity_slot(sumber, ada):
    """Slot bahasa yang ditulisi terjemahan di game berbahasa banyak: pengaturan unity_slot_bahasa bila bahasa itu
    ada di game, selain itu slot bahasa sumber (bawaan, seperti dulu)."""
    s = kode_bahasa_unity(SET.get("unity_slot_bahasa") or "")
    return s if s and s in ada else sumber


def urut_cadangan(sumber, ada):
    """Urutan bahasa pembaca per baris: bahasa sumber dulu; baris yang kosong di sana diambil dari bahasa lain."""
    return [sumber] + [x for x in ("en", "ja", "zh", "ko") if x in ada and x != sumber]


def _teks_layak_biner(t):
    """Saring string hasil pindai biner: hanya kalimat/label, bukan nama variabel, path aset, shader, GUID."""
    if not t or len(t) < 2 or "\x00" in t:
        return False
    if any(ord(c) < 32 and c not in "\n\r\t" for c in t):
        return False
    if re.fullmatch(r"[\w.\-/\\:]+", t) and not re.search(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]", t) \
            and not re.fullmatch(r"(?:[^\W\d_]-)?[^\W\d_]{2,}(?:\.+|…+)", t):
        return False          # satu kata tanpa spasi (nama objek, path, id) -> lewati, kecuali huruf CJK/Hangul
                              # atau satu kata ber-titik/elipsis seperti "However...", "B-but..." (kalimat pendek)
    if re.match(r"(?i)(assets/|packages/|res://|https?://|shader|hidden/)", t):
        return False
    if re.fullmatch(r"[0-9a-fA-F\-]{16,}", t):
        return False
    if teks_kode_unity(t):
        return False
    huruf = sum(c.isalpha() for c in t)
    return huruf >= 2 and huruf >= len(t) * 0.4


_RE_KONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


_KONTROL_JADI = {"\x0b": "\n", "\x0c": "\n"}


import codecs


def _galat_cp1252(e):
    return e.object[e.start:e.end].decode("cp1252", "replace"), e.end


codecs.register_error("ngerti_cp1252", _galat_cp1252)


def _teks_longgar(isi):
    """Isi string yang ditolak pindai ketat (byte kendali / UTF-8 rusak) -> teks bila jelas kalimat, atau None.
    Kalimat yang ditempel dari pengolah kata sering membawa \v (ganti baris manual) atau tanda kutip Windows-1252:
    pemindai ketat melewatinya, sehingga satu baris dialog tidak ikut diterjemahkan."""
    if b"\0" in isi:
        return None
    t = isi.decode("utf-8", "ngerti_cp1252")              # byte rusak dibaca sebagai Windows-1252 (kutip 0x92, ...)
    kendali = sum(1 for c in t if ord(c) < 32 and c not in "\n\r\t")
    rusak = t.count("\ufffd")
    if kendali + rusak > max(2, len(t) // 20):
        return None
    t = "".join(_KONTROL_JADI.get(c, " ") if ord(c) < 32 and c not in "\n\r\t" else c for c in t)
    return t if _kalimat_longgar(t) else None


def _string_sah(raw, q):
    """String serialisasi sah yang mulai di q -> (panjang_total, teks) atau None."""
    if q + 4 > len(raw):
        return None
    ln = int.from_bytes(raw[q:q + 4], "little")
    pad = (4 - ln % 4) % 4
    if not 1 <= ln <= 16384 or q + 4 + ln + pad > len(raw) or any(raw[q + 4 + ln:q + 4 + ln + pad]):
        return None
    try:
        t = bytes(raw[q + 4:q + 4 + ln]).decode("utf-8")
    except UnicodeDecodeError:
        return None
    return None if _RE_KONTROL.search(t) else (4 + ln + pad, t)


def _betulkan_string_pendek(raw, hasil):
    """Angka kecil (mis. jumlah = 1) tepat sebelum panjang string yang bytenya huruf (')' = 41) terbaca sebagai string
    1-3 huruf, lalu panjang aslinya tertelan dan kalimat sesudahnya hilang ("There's still another one alive in here!"
    di The Queen). Bila tepat sesudah string pendek itu ada string sah yang lebih panjang, string itulah yang benar."""
    out, lewati_sampai = [], -1
    for o, u, t in hasil:
        if o < lewati_sampai:
            continue
        if len(t.encode("utf-8")) <= 3 and u == 8:
            s2 = _string_sah(raw, o + 4)
            if s2 and o + 4 + s2[0] > o + 8 and len(s2[1].encode("utf-8")) >= 4:
                out.append((o + 4, s2[0], s2[1]))
                lewati_sampai = o + 4 + s2[0]
                continue
        out.append((o, u, t))
    return out


def _pindai_biner_longgar(raw, hasil):
    """Celah di antara string hasil pindai ketat: cari kalimat yang pindai ketat lewatkan, yaitu
    (1) string yang mulai TIDAK di kelipatan 4 (field 1 byte sebelumnya, mis. bool, tanpa perataan; padding tetap
        meratakan akhirnya ke kelipatan 4 dari awal data), atau
    (2) string berbyte kendali / UTF-8 rusak.
    Hanya kalimat yang jelas (berspasi, cukup huruf) yang diambil; string yang sudah ditemukan tidak pernah ditimpa."""
    if len(raw) > (8 << 20):
        return hasil
    tambah, p, celah = [], 0, sorted((o, o + u) for o, u, _t in hasil) + [(len(raw), len(raw))]
    for a, b in celah:
        q = p
        while q + 4 <= a:
            if raw[q + 3] or raw[q + 2] > 0x0f:               # panjang > 4095: bukan kalimat yang dicari
                q += 1
                continue
            ln = raw[q] | (raw[q + 1] << 8) | (raw[q + 2] << 16)
            akhir_isi = q + 4 + ln
            akhir = akhir_isi + (-akhir_isi) % 4
            if 8 <= ln and akhir <= a and not any(raw[akhir_isi:akhir]):
                isi = bytes(raw[q + 4:akhir_isi])
                try:
                    t = isi.decode("utf-8")
                    if _RE_KONTROL.search(t):
                        t = _teks_longgar(isi)
                    elif q % 4 == 0 or not _kalimat_longgar(t):
                        t = None                                  # rata & bersih: pindai ketat sudah menilainya
                except UnicodeDecodeError:
                    t = _teks_longgar(isi)
                if t is not None:
                    tambah.append((q, akhir - q, t))
                    q = akhir
                    continue
            q += 1
        p = max(p, b)
    if not tambah:
        return hasil
    return sorted(list(hasil) + tambah)


def _kalimat_longgar(t):
    huruf = sum(c.isalpha() for c in t)
    return " " in t.strip() and huruf >= 4 and (huruf + t.count(" ")) >= len(t) * 0.6


def unity_pindai_biner(raw, mulai=None, saring=True):
    """MonoBehaviour TANPA typetree: cari string serialisasi Unity [u32 panjang][UTF-8][padding 0 ke kelipatan 4].
    -> [(offset, panjang_byte_total, teks)]. String pertama (m_Name) dilewati. Pakai modul Rust bila ada."""
    inti = inti_rust()
    if inti and inti.ada("unity_pindai"):
        hasil = inti.unity_pindai(raw)
    else:
        hasil, n, p = [], len(raw), 0
        while p + 4 <= n:
            ln = int.from_bytes(raw[p:p + 4], "little")
            if 1 <= ln <= 16384 and p + 4 + ln <= n:
                isi = raw[p + 4:p + 4 + ln]
                pad = (4 - ln % 4) % 4
                if raw[p + 4 + ln:p + 4 + ln + pad] == b"\0" * pad and p + 4 + ln + pad <= n:
                    try:
                        t = isi.decode("utf-8")
                    except UnicodeDecodeError:
                        t = None
                    if t is not None and not _RE_KONTROL.search(t):
                        hasil.append((p, 4 + ln + pad, t))
                        p += 4 + ln + pad
                        continue
            p += 4
    hasil = _pindai_biner_longgar(raw, _betulkan_string_pendek(raw, hasil))
    awal = 28 if mulai is None else mulai               # PPtr GameObject(12) + enabled(4) + PPtr Script(12) = m_Name
    if not saring:
        return list(hasil)
    return [(o, u, t) for o, u, t in hasil if o != awal and _teks_layak_biner(t)]


def unity_ganti_biner(raw, ganti):
    """ganti: {offset: (panjang_lama_total, teks_baru)} -> raw baru; panjang & padding 4-byte ditulis ulang."""
    out, p = bytearray(), 0
    for o in sorted(ganti):
        u, tl = ganti[o]
        b = tl.encode("utf-8")
        out += raw[p:o] + struct.pack("<I", len(b)) + b
        out += b"\0" * ((-len(out)) % 4)              # rata ke kelipatan 4 dari awal data (juga string yang mulai tak rata)
        p = o + u
    out += raw[p:]
    return bytes(out)


# ---------- aturan_unity.txt: aturan ambil teks Unity per game (dipakai saat Ekstrak DAN Inject) ----------
TEMPLAT_ATURAN_UNITY = """# Aturan ambil teks Unity untuk game ini. Satu aturan per baris, '#' = catatan, baris kosong diabaikan.
# Berlaku saat Ambil teks (Ekstrak) dan saat Inject. Jalankan Ambil teks lagi setelah mengubahnya.
#
#   ignore_asset: <pola>   lewati aset yang namanya cocok (pola * dan ?, huruf besar/kecil sama saja).
#                          Dicocokkan ke nama file aset (mis. level3, sharedassets0.assets), jalur container
#                          (mis. assets/dialog/bab1.asset) dan nama objek (m_Name).
#   allow_asset: <pola>    izinkan aset ini walau cocok dengan ignore_asset.
#   ignore_field: <nama>   MonoBehaviour bertypetree: jangan ambil field ini (mis. speakerId, key, m_Name).
#   allow_field: <nama>    MonoBehaviour bertypetree: ambil semua teks di field ini walau biasanya dilewati.
#   ignore_text: <regex>   abaikan baris yang cocok dengan regex (Python), mis. ^[A-Z0-9_]+$
#   skip: <kelompok>       lewati satu kelompok bawaan di bawah ini.
#   ambil: <kelompok>      ambil lagi kelompok yang biasanya dilewati.
#
# Kelompok bawaan (tanda [x] = dilewati tanpa perlu ditulis; tulis 'ambil: <kelompok>' untuk mematikannya):
#   [x] pengaturan_engine  isi aset pengaturan engine dan komponen engine yang bukan teks tampilan: nama tombol
#                          input (Continue, Skip, ToggleUI, CameraLookX), grup suara, folder simpanan, kunci teks UI.
#                          Ditentukan dari kelas skrip aset (mis. InputConfiguration), bukan dari bentuk teksnya.
#   [x] id_engine          satu kata gabungan tanpa spasi (ToggleUI, ShowBacklog, AutoPlay), dan semua satu kata
#                          di aset yang berisi 3+ nama tombol input Naninovel.
#   [x] skrip_debug        skrip/aset uji pengembang (nama aset debug, test, prototype) dan menu debug engine
#                          (Reset global variables, SCRIPT NAVIGATOR, Select a script to play).
#   [x] templat            teks contoh bawaan engine yang diganti saat main (Printed text., Choice text, Author Name,
#                          Lorem Ipsum, Day X, Test, Memory usage text).
#   [x] petunjuk           petunjuk ketuk/klik dan tombol prompt (Tap to proceed..., Click anywhere to..., Dismiss Prompt).
#   [x] label_ui           khusus game Naninovel: label pendek (<= 4 kata) di luar skrip cerita, mis. "Font size:",
#                          "CG GALLERY", "Toggle UI". Kalimat UI dan nama tokoh tetap diambil. Tulis
#                          'ambil: label_ui' untuk menerjemahkan label menu juga.
#   [x] pesan_engine       teks kode (IL2CPP/Mono): pesan galat, istilah teknis, format & potongan pesan dari pustaka
#                          Unity/.NET ("' not found", "Invalid index!", "{0} must be..."). Dialog game tetap diambil.
#   [x] kata_kode          game yang sudah ditambal bahasa lain: string kode asli yang tidak disentuh pembuat patch
#                          (Map, Open, Character, pesan pustaka). Dipakai kode sebagai nama; diterjemahkan = game macet.
#   [x] nilai_ui           contoh angka di prefab UI yang diisi kode saat main ("Affection Lv 3", "2 days left"),
#                          bila teks bervariabelnya ada di kode ("Affection Lv[!v*0]").
#   [ ] seruan             seruan/desahan saja (Hmm..., Ahh~, Grrr..., *SLURP*). Aktifkan dengan 'skip: seruan'.
#   [x] kredit             kredit dan hak cipta (Special Thanks, Project Coordinator, (c) Copyright).
#
# Contoh (hapus '#' di depan untuk memakainya):
# skip: seruan
# ambil: petunjuk
# ignore_asset: *_config*
# ignore_asset: UnityEngine.*
# allow_asset: dialog_config
# ignore_field: speakerId
# ignore_field: key
# allow_field: description
# ignore_text: ^SE_[0-9]+$
"""


# --- MonoBehaviour tanpa typetree: saringan per nama field (satu sumber untuk pindai biner bernama) ---
FIELD_TEKS = ("m_text", "text", "displaytext", "dialogtext", "message", "labeltext", "localizedtext", "caption", "title",
              "description", "body", "content", "subtitle", "name", "label", "header", "placeholdertext", "tooltip",
              "tooltiptext", "info", "help", "hint", "note")
FIELD_LEWATI = {x.lower() for x in (
    "m_Name", "m_TagString", "m_Shader", "m_MethodName", "m_ClassName", "m_Script", "m_EditorClassIdentifier",
    "m_EditorHideFlags", "m_ObjectHideFlags", "m_CorrespondingSourceObject", "m_PrefabInstance", "m_PrefabAsset",
    "m_GameObject", "m_FileID", "m_PathID", "m_LocalID", "m_guid", "m_AssemblyName", "m_Namespace", "m_TypeName",
    "m_FamilyName", "m_StyleName", "familyName", "styleName", "fontName", "m_FontName")}


_RE_KODE_UNITY_TEKS = re.compile(
    r"^@[A-Za-z_]\w*(?:\s|$)"                                          # perintah skrip VN (Naninovel @goto, @set, ...)
    r"|^[\w.`+\[\]]+,\s*[\w.]+,\s*Version=\d"                     # nama tipe .NET lengkap (assembly-qualified)
    r"|^[\w.`+\[\]]+,\s*(?:Assembly-CSharp(?:-firstpass)?|Assembly-UnityScript\w*|UnityEngine[\w.]*|Unity\.[\w.]+"
    r"|System[\w.]*|mscorlib|netstandard|Elringus[\w.]*|\w+(?:\.\w+)+|\w+-[\w-]+)$"               # Tipe, Assembly
    r"|^[\w &]+/$"                                                          # folder pengaturan (Fonts & Materials/)
    r"|^(?:Liberation Sans|Open Sans|Roboto|Arial|Lucida Grande|Noto Sans(?: \w+)?)$"     # nama font
    r"|^(?:Multiply|Additive|Screen|Overlay|Alpha) with Mask$"                           # mode campur shader
    r"|^Lorem ipsum\b"                                                    # teks contoh
    r"|^(?:Mouse [XY]|Mouse ScrollWheel|Horizontal|Vertical|Fire[123]|Submit|Cancel|Jump)$"   # sumbu input Unity
    r"|^[A-Za-z_][\w.]*(?:==|!=|<=|>=|\+=|-=|=)[^=\s]"                 # ekspresi skrip: x=1, a==b, q="BASE+BD"
    r"|^\{[\w.]+\}$"                                                      # variabel saja: {q_default}
    r"|^\w+(?:\.\{\w+\}|\.\w+)?(?:,[A-Z0-9_]+(?:/[A-Z0-9_]+)*(?:[>+\-][A-Z0-9_]*)?)+,?$"  # rupa karakter VN
    r"|^(?-i:(?=[^ ]*[,/])(?=[^ ]*[+>\-])[A-Z0-9_]+(?:/[A-Z0-9_]+)*(?:[>+\-][A-Z0-9_]*)?"  # rupa tanpa nama:
    r"(?:,[A-Z0-9_]+(?:/[A-Z0-9_]+)*(?:[>+\-][A-Z0-9_]*)?)*,?)$",                        # BASE+BD,BASE/FC-
    re.I)


def teks_kode_unity(t):
    """Teks yang jelas kode/contoh, bukan teks tampilan game: perintah skrip VN (@...), nama tipe .NET, Lorem ipsum,
    nama sumbu input Unity. Tidak diambil saat Ekstrak (terjemahannya hanya bisa merusak game)."""
    if re.fullmatch(r"(?-i:[A-Z][A-Za-z0-9]*)\r?\n", t or ""):
        return True                                       # nama kontrol editor + baris baru (Vector4\n, Foldout\n)
    return bool(_RE_KODE_UNITY_TEKS.search((t or "").strip()))


def field_teks_layak(nama):
    """Nama field (daun jalur) yang boleh diambil dari MonoBehaviour biner: mengandung salah satu FIELD_TEKS
    (tanpa beda huruf besar/kecil) dan bukan field internal Unity di FIELD_LEWATI."""
    n = (nama or "").lower()
    if n in FIELD_LEWATI or n.lstrip("_") in FIELD_LEWATI:
        return False
    return any(x in n for x in FIELD_TEKS)


def nilai_bukan_teks(t):
    """GUID 32-hex, jalur file atau pengenal (snake_case, camelCase, nama.dengan.titik) -> True."""
    s = t.strip()
    if re.fullmatch(r"[0-9a-fA-F]{32}|[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", s):
        return True
    if _RE_CJK.search(s) or re.search(r"\s", s):
        return bool(re.fullmatch(r"(?i)(assets|packages)/\S.*", s))
    if re.search(r"[/\\]", s) or re.search(r"\.(png|jpe?g|wav|ogg|mp3|prefab|asset|unity|mat|anim|json|txt|bytes)$", s, re.I):
        return True
    return bool(re.fullmatch(r"[A-Za-z_][\w]*([.:][\w]+)+|[a-z0-9]+(_[a-z0-9]+)+|[A-Za-z0-9]*_[\w]*|[a-z]+[A-Z][A-Za-z0-9]*|\d[\w.-]*", s))


def _pecah_paragraf(t):
    """Teks panjang -> potongan per paragraf (pemisah ikut disimpan) agar bisa digabung lagi persis."""
    return re.split(r"(\n[ \t]*\n+)", t)


def _campur_jp_latin(t):
    return bool(_RE_CJK.search(t)) and bool(re.search(r"[A-Za-z]{3,}", t))


def _tampak_data(t):
    s = t.lstrip()
    return s[:1] in "{[<" or t.count("\n") >= 10 and (t.count(",") + t.count("\t")) >= t.count("\n") * 2


def _biner_baca_di(raw, o):
    """String serialisasi Unity tepat di offset o -> (panjang_total, teks) atau None."""
    n = len(raw)
    if o < 0 or o + 4 > n:
        return None
    ln = int.from_bytes(raw[o:o + 4], "little")
    if o + 4 + ln > n:
        return None
    pad = (4 - ln % 4) % 4
    if raw[o + 4 + ln:o + 4 + ln + pad] != b"\0" * pad:
        return None
    try:
        return 4 + ln + pad, bytes(raw[o + 4:o + 4 + ln]).decode("utf-8")
    except UnicodeDecodeError:
        return None


def mb_biner_bernama(obj, raw, letak_mono):
    """MonoBehaviour tanpa typetree pada game Mono -> (string, byte_array) dari mb_baca_bernama, atau None bila
    kelas skripnya tidak bisa disusun ulang (dipakai pindai biner biasa)."""
    if letak_mono is None:
        return None
    try:
        sk = skrip_objek(obj, raw)
        return letak_mono.baca(raw, *sk, 28, obj.assets_file.header.version) if sk else None
    except Exception:
        return None


def mb_entri_bernama(berkas, hasil, paksa=(), lain=None, calon=None):
    """(string, byte_array) bernama -> [(path, teks, jenis, field, dirujuk)]. lain: dict field -> [jumlah, contoh]
    untuk kalimat yang tidak diambil karena nama field-nya tidak dikenal. calon: list penampung (path, teks, field)
    string di field yang tidak diambil, untuk dinilai AI per jalur field (unity_ai_pilah)."""
    teks, byte_arr = hasil
    out = []
    for o, u, t, jalur in teks:
        daun = re.sub(r"\[\d+\]", "", jalur).split(".")[-1]
        dipaksa = bool(_nama_field(daun) & set(paksa))
        if not t.strip() or not (dipaksa or field_teks_layak(daun)):
            if calon is not None and daun.lower() not in FIELD_LEWATI and (nilai_calon_layak(t) or calon_kecil_layak(t)):
                calon.append((f"b/{o}", t, jalur))
            if lain is not None and t.strip() and daun.lower() not in FIELD_LEWATI \
                    and daun.lower().lstrip("_") not in KUNCI_NAMA and mirip_kalimat(t):
                if lain.setdefault(daun, [0, t])[1] != t or not lain[daun][0]:       # nilai yang sama terus = penanda, bukan kalimat
                    lain[daun][0] += 1
            continue
        if not dipaksa and (nilai_bukan_teks(t) or not re.search(r"[^\W\d_]", t) or teks_kode_unity(t)):
            continue
        if len(t) > 2000 and _tampak_data(t):
            if len(t.encode("utf-8")) <= 50 * 1024:
                out.append((f"b/{o}", t, "dialog", jalur, f"data besar di field {jalur}: tinjau dulu, tidak disuntik otomatis"))
            continue
        if len(t) > 500 and _campur_jp_latin(t):
            bag = _pecah_paragraf(t)
            for k in range(0, len(bag), 2):
                if bag[k].strip():
                    out.append((f"b/{o}/{k}", bag[k], "dialog", jalur, ""))
            continue
        out.append((f"b/{o}", t, "dialog", jalur, ""))
    for o, isi, jalur in byte_arr:
        if not 16 <= len(isi) <= 50 * 1024:
            continue
        t, enc = dekode_teks(isi)
        if t and sum(c.isalpha() for c in t) >= len(t) * 0.3:
            out.append((f"bb/{o}", t, "dialog", jalur, f"byte[] berisi teks ({enc}) di field {jalur}: hanya untuk ditinjau"))
    return out


def mb_biner_ganti(raw, daftar, lap):
    """Inject MonoBehaviour biner: path b/<offset> atau b/<offset>/<paragraf>. -> (raw_baru, jumlah)."""
    per = {}
    nani_boleh = None
    arg_ev = set()
    if daftar and any(e["path"].startswith("b/") for e, _ in daftar):
        semua = unity_pindai_biner(raw, saring=False)
        if naninovel_aset(semua):
            nani_boleh = {o for o, _ in naninovel_pilih(semua)[0]}   # entri lama dari bagian perintah ditolak
        else:
            arg_ev = unity_event_argumen(raw, semua)
    for e, tl in daftar:
        if e["path"].startswith("bb/"):
            lap.lewati(e, "isi byte[] hanya untuk ditinjau; tidak disuntik otomatis")
            continue
        if teks_kode_unity(e["original"]):
            lap.lewati(e, "kode skrip (perintah/ekspresi/rupa karakter), bukan teks tampilan: tidak disuntik")
            continue
        if arg_ev and e["path"].startswith("b/") and int(e["path"][2:].split("/")[0]) in arg_ev:
            lap.lewati(e, "argumen UnityEvent (dipakai kode, mis. nama scene): tidak disuntik")
            continue
        if nani_boleh is not None and e["path"].startswith("b/") and int(e["path"][2:].split("/")[0]) not in nani_boleh:
            lap.lewati(e, "Naninovel: bukan teks dialog/pilihan (baris perintah/komentar): tidak disuntik")
            continue
        beda = [c for c in ("{", "}", "[", "]", "@", "#", "\\n") if e["original"].count(c) != tl.count(c)]
        if beda:
            # skrip VN (mis. Naninovel) membaca {ekspresi}, [tag], @perintah, #label dan \n di teks saat tampil:
            # tanda yang berubah bisa membuat cerita berhenti
            lap.lewati(e, "tanda skrip berbeda dari asli (" + " ".join(beda) + "): tidak disuntik")
            continue
        bag = e["path"][2:].split("/")
        o = int(bag[0])
        cur = _biner_baca_di(raw, o)
        if cur is None:
            lap.lewati(e, "isi aset berubah (ekstrak ulang)")
            continue
        if o not in per:
            per[o] = [cur[0], _pecah_paragraf(cur[1]), cur[1], 0]
        if len(bag) > 1:
            k = int(bag[1])
            if k >= len(per[o][1]) or per[o][1][k] != e["original"]:
                lap.lewati(e, "isi aset berubah (ekstrak ulang)")
                continue
            per[o][1][k] = tl
        else:
            if per[o][2] != e["original"]:
                lap.lewati(e, "isi aset berubah (ekstrak ulang)")
                continue
            per[o][1] = [tl]
        per[o][3] += 1
    gg = {o: (u, "".join(bag)) for o, (u, bag, _, n) in per.items() if n}
    return (unity_ganti_biner(raw, gg) if gg else raw), sum(n for *_, n in per.values())


# ---------- Kunci/variabel engine vs kalimat tampilan ----------
# Dasar utamanya LETAK teks: kelas skrip MonoBehaviour (dari m_Script -> MonoScript), nama aset, dan isi aset yang
# sama. Bentuk teks hanya dipakai untuk kelompok yang memang hanya bisa dikenali dari bentuknya (templat, seruan).
KATEGORI_UNITY = {
    "pengaturan_engine": (True, "aset pengaturan & komponen engine yang bukan teks tampilan"),
    "id_engine": (True, "satu kata gabungan tanpa spasi / isi aset tombol input"),
    "skrip_debug": (True, "skrip/aset uji pengembang dan menu debug engine"),
    "templat": (True, "teks contoh bawaan engine"),
    "petunjuk": (True, "petunjuk ketuk/klik dan tombol prompt"),
    "label_ui": (True, "game Naninovel: label menu pendek di luar skrip cerita"),
    "pesan_engine": (True, "teks kode (IL2CPP/Mono): pesan galat, istilah teknis & potongan pesan pustaka"),
    "nilai_ui": (True, "contoh angka di prefab UI yang diisi kode saat main (Affection Lv 3, 2 days left)"),
    "kata_kode": (True, "string kode asli di game yang sudah ditambal bahasa lain"),
    "seruan": (False, "seruan/desahan saja"),
    "kredit": (True, "kredit dan hak cipta"),
    "nama_scene": (True, "teks kode yang sama dengan nama scene / alamat Addressables (dipakai sebagai kunci)"),
}
KATEGORI_AKTIF_BAWAAN = frozenset(k for k, (b, _) in KATEGORI_UNITY.items() if b)

# nama tombol/aksi input bawaan Naninovel (InputConfiguration)
NANI_INPUT = {"Submit", "Cancel", "Delete", "Continue", "Pause", "Skip", "ToggleSkip", "SkipMovie", "AutoPlay",
              "ToggleUI", "ShowBacklog", "Rollback", "CameraLookX", "CameraLookY", "ToggleConsole", "NavigateX",
              "NavigateY", "ScrollY", "Page", "QuickSave", "QuickLoad", "Load", "Save"}
# kelas pengaturan yang isinya nama tampil tokoh (ditampilkan, jadi diambil)
KELAS_NAMA_TAMPIL = {"CharactersConfiguration"}
# kelas skrip yang isinya teks tampilan biasa (diambil seperti biasa)
KELAS_TEKS_UI = {"TextMeshProUGUI", "TextMeshPro", "TMP_Text", "Text", "TextMesh"}
_RE_KELAS_PENGATURAN = re.compile(r"(?:Configuration|Config|Settings?|Preferences|Bindings?|Input\w*|Mixer\w*)$")
# aset mesin yang isinya selalu nama/perintah, juga bila field-nya bernama (typetree): "Press"/"Hold" di InputActionAsset
# adalah nama interaksi, nama emoji di TMP_SpriteAsset dicari lewat <sprite name=...>
_RE_KELAS_MESIN = re.compile(r"InputAction\w*|PlayerInput|InputSystemUIInputModule|(?:TMP_)?SpriteAsset|(?:TMP_)?StyleSheet|"
                             r"(?:TMP_)?FontAsset")
_RE_NAMA_DEV = re.compile(r"^(?:debug|test|tests|dev|sandbox|playground|prototype)(?:[\s_\-.].*)?$"
                          r"|[\s_\-.](?:debug|test|prototype)$", re.I)
_RE_ID_GABUNG = re.compile(r"(?-i:[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]*)+|[A-Z][a-z0-9]+[A-Z]{2,}[a-z0-9]*)")
_RE_DEBUG_TEKS = re.compile(
    r"^(?:Reset global variables|Character Render test|Select a script to play|External scripts|Script navigator"
    r"|Play script button prototype|Memory usage text|Debug(?:\s+\w+)*|\w+(?:\s+\w+)*\s+prototype)\.?$", re.I)
_RE_TEMPLAT = re.compile(
    r"^(?:Printed text|Choice text|Author name|Actor name|Character name|Confirmation message|Tip title|Tip category"
    r"|Item slot|Day X|Test|Sample text|New text|Placeholder|Enter text|Logged text|Lorem ipsum.*|\d+\.\s*Lorem ipsum.*"
    r"|Novel engine v.*|Text printer|Message text|Panel title|Button|New text|Label)\W*$"
    r"|^<i>\s*0 Logged text", re.I)
_RE_PETUNJUK = re.compile(r"^(?:Tap|Click|Press|Touch)\b.{0,60}?\b(?:to|anywhere|here)\b|^Dismiss prompt$", re.I)
_SERUAN = (r"(?:[a-z]-)?(?:[ao]+[hg]+[hg]*|u+[hg]+|e+h+|h+m+[mpfgh]*|h+n+[ngh]*|h+[aeiou]+h*[aeiou]*h*|m+"
           r"|(?:he)+h?|(?:ha)+h?|(?:fu)+|g+r+|pwa+h+|humu|slurp+|plop|s?-?sh+|ugh+)")
_RE_SERUAN = re.compile(r"^(?:" + _SERUAN + r")(?:\s+" + _SERUAN + r")*$", re.I)
_RE_KREDIT = re.compile(r"\u00a9|\bcopyright\b|\ball rights reserved\b|^special thanks\b|^project coordinator$"
                        r"|^(?:art|co-writing|writing|scripting|ui|programming|music|sound|story)"
                        r"(?:\s*/\s*(?:art|co-writing|writing|scripting|ui|programming|music|sound|story))+$", re.I)


def kategori_teks_unity(kat, t):
    """Kelompok yang dikenali dari teksnya saja -> alasan, atau None."""
    if kat and "id_engine" in kat and t and teks_kode_unity(t):
        return "id_engine: kode/nama tipe engine"
    t = re.sub(r"\s+", " ", t or "").strip()
    if not t or not kat:
        return None
    if "id_engine" in kat and _RE_ID_GABUNG.fullmatch(t):
        return "id_engine: satu kata gabungan (nama aksi/kunci engine)"
    if "skrip_debug" in kat and _RE_DEBUG_TEKS.match(t):
        return "skrip_debug: menu debug engine"
    if "skrip_debug" in kat and _RE_CATATAN_DEV.match(t):
        return "skrip_debug: catatan pembuat game (TODO)"
    if "templat" in kat and _RE_TEMPLAT.match(t):
        return "templat: teks contoh bawaan engine"
    if "petunjuk" in kat and _RE_PETUNJUK.match(t) and not (len(t.split()) >= 7 and re.search(r"[,.!?{<]", t)):   # kalimat tutorial ikut
        return "petunjuk: petunjuk ketuk/klik"
    if "seruan" in kat and _RE_SERUAN.match(re.sub(r"[^\w\s\-]+", " ", t).strip() or "-"):
        return "seruan: seruan/desahan saja"
    if "kredit" in kat and _RE_KREDIT.search(t):
        return "kredit: kredit/hak cipta"
    return None


_ATURAN_INJECT = [None]


def label_pendek(t):
    """Label menu/tombol: <= 4 kata dan bukan kalimat (tidak berakhir ! atau ?, tidak ada kalimat kedua)."""
    t = re.sub(r"<[^>]+>", "", t or "").strip()
    if not t or len(re.findall(r"[^\W_]+(?:['\u2019][^\W_]+)?", t)) > 4 or re.search(r"[!?][\s\W]*$", t) \
            or re.search(r"[^\W\d_]{2,}[.!?]\s+\w", t):
        return False
    return True


def mb_skrip_info(obj, raw):
    """MonoBehaviour biner -> (kelas skrip, namespace, m_Name). Kelas dibaca dari m_Script (offset 16) lewat MonoScript;
    kosong bila tidak bisa dibaca."""
    nama = ""
    c = _biner_baca_di(raw, 28) if raw is not None and len(raw) >= 32 else None
    if c:
        nama = c[1]
    kelas = ns = ""
    try:
        sk = skrip_objek(obj, raw)
        if sk:
            kelas, ns = sk[2], sk[1]
    except Exception:
        pass
    return kelas, ns, nama


_RE_HURUF_APA = re.compile(r"[^\W\d_]")
_RE_TIPE_ASSEMBLY = re.compile(r"[\w.`+\[\]]+,\s*[\w.\-]+(?:,\s*Version=.*)?")


def unity_event_argumen(raw, semua):
    """MonoBehaviour biner: offset m_StringArgument tiap panggilan UnityEvent (tombol, dsb.). Urutan datanya:
    m_TargetAssemblyTypeName, m_MethodName, m_Mode, m_ObjectArgument (PPtr), m_ObjectArgumentAssemblyTypeName,
    m_IntArgument, m_FloatArgument, m_StringArgument. Argumen teks dipakai kode (mis. nama scene untuk
    LoadScene), jadi tidak boleh diterjemahkan."""
    out = set()
    for o, _, t in semua:
        if not _RE_TIPE_ASSEMBLY.fullmatch(t or ""):
            continue
        try:
            # m_ObjectArgumentAssemblyTypeName selalu didahului m_Mode (0..6) + PPtr 12 byte; berlaku juga untuk
            # Unity lama yang belum punya m_TargetAssemblyTypeName
            if o < 20 or not 0 <= struct.unpack_from("<i", raw, o - 16)[0] <= 6:
                continue
            q = o + _biner_baca_di(raw, o)[0] + 8
            arg = _biner_baca_di(raw, q)
            if arg and arg[1].strip():
                out.add(q)
        except (TypeError, IndexError, struct.error):
            continue
    return out


def dropdown_pilihan(raw):
    """Dropdown / TMP_Dropdown tanpa nama field: larik OptionData = [jumlah] lalu (teks, PPtr gambar 12 byte[, warna 16
    byte]) per pilihan. -> [(offset, teks)]"""
    for o in range(32, len(raw) - 12, 4):
        n = struct.unpack_from("<i", raw, o)[0]
        if not 1 <= n <= 500:
            continue
        for ekor in (12, 28):
            q, isi = o + 4, []
            for _ in range(n):
                a = _biner_baca_di(raw, q) if q + 4 <= len(raw) else None
                if not a or not a[1].strip() or len(a[1]) > 200 or q + a[0] + ekor > len(raw):
                    break
                fid = struct.unpack_from("<i", raw, q + a[0])[0]
                if not 0 <= fid < 4096:
                    break
                isi.append((q, a[1]))
                q += a[0] + ekor
            if len(isi) == n and any(_RE_HURUF_APA.search(t) for _, t in isi) and \
                    not any(_RE_TIPE_ASSEMBLY.fullmatch(t) for _, t in isi):
                if n > 1 or ekor == 12:
                    return isi
    return []


def mb_letak_engine(kat, kelas, ns, nama, skrip_vn=False):
    """Seluruh isi MonoBehaviour ini kunci/pengaturan engine (bukan teks tampilan)? -> alasan atau None.
    skrip_vn: aset skrip cerita (Naninovel) -> hanya dicek namanya (skrip debug/uji)."""
    kat = KATEGORI_AKTIF_BAWAAN if kat is None else kat
    if kelas and not skrip_vn and kelas not in KELAS_TEKS_UI | KELAS_NAMA_TAMPIL and "pengaturan_engine" in kat:
        if _RE_KELAS_PENGATURAN.search(kelas) or _RE_KELAS_MESIN.fullmatch(kelas):
            return f"pengaturan_engine: aset {kelas}"
        if ns.startswith(("Naninovel", "Elringus")) and not kelas.endswith("Text"):
            return f"pengaturan_engine: komponen {kelas}"
    if nama and "skrip_debug" in kat and _RE_NAMA_DEV.search(nama):
        return f"skrip_debug: aset {nama}"
    return None


def aturan_unity_konteks(at, entries):
    """Aturan yang butuh isi satu aset sekaligus -> {id(entri): alasan}. Aset berisi 3+ nama tombol input Naninovel
    adalah daftar input: semua satu katanya nama aksi, bukan teks."""
    kat = at.get("kategori", KATEGORI_AKTIF_BAWAAN) if at else KATEGORI_AKTIF_BAWAAN
    out = {}
    kunci = (at or {}).get("nama_kunci") or set()
    scene = (at or {}).get("nama_scene") or set()
    if "nama_scene" in kat and (kunci or scene):
        for e in entries:
            t = (e.get("original") or "").strip()
            if t in scene:
                # nama scene juga dipakai sebagai isi field komponen (mis. scene berikutnya setelah logo)
                out[id(e)] = "nama_scene: nama scene yang dipakai game sebagai kunci"
            elif t in kunci and str(e.get("file", "")).endswith(("::lit", "::us")):
                out[id(e)] = "nama_scene: alamat Addressables yang dipakai kode sebagai kunci"
    if "label_ui" in kat and any(e.get("vn") for e in entries):
        # game Naninovel: teks cerita ada di skrip; label pendek di luar skrip = label prefab UI yang diganti engine
        # saat main atau isi komponen engine yang dipakai sebagai kunci. Kalimat UI (5+ kata / berakhir ! ?) dan nama
        # tokoh (dari CharactersConfiguration) tetap diambil.
        nama_tokoh = {(e.get("original") or "").strip() for e in entries if e.get("kelas") in KELAS_NAMA_TAMPIL}
        for e in entries:
            t = (e.get("original") or "").strip()
            if not e.get("vn") and str(e.get("path", "")).startswith("b/") and \
                    e.get("kelas") not in KELAS_NAMA_TAMPIL and t not in nama_tokoh and label_pendek(t):
                out[id(e)] = "label_ui: label menu di luar skrip cerita Naninovel"
    if "nilai_ui" in kat:
        # contoh angka di prefab ("Affection Lv 3", "2 days left") untuk teks yang disusun kode dari literal
        # bervariabel ("Affection Lv[!v*0]", " days left"): yang tampil adalah hasil kode, salinan prefab hanya contoh
        def inti(t):
            return re.sub(r"\[!?[a-z]\*\d+\]|\{\d+[^}]*\}|[\d\s\u00a0+:%]+", "", t or "", flags=re.I).lower()
        pola = {inti(e.get("original")) for e in entries if str(e.get("file", "")).endswith(("::lit", "::us"))
                and re.search(r"\[!?[a-z]\*\d+\]|\{\d+[^}]*\}|[\s\u00a0:]$|^\s", e.get("original") or "", re.I)}
        pola.discard("")
        for e in entries:
            t = e.get("original") or ""
            if str(e.get("path", "")).startswith(("b/", "t/")) and re.search(r"\d", t) and inti(t) in pola:
                out[id(e)] = "nilai_ui: contoh angka di prefab, teksnya disusun kode"
    if "id_engine" not in kat:
        return out
    per = {}
    for e in entries:
        per.setdefault(e.get("file", ""), []).append(e)
    for es in per.values():
        if sum(1 for e in es if (e.get("original") or "").strip() in NANI_INPUT) >= 3:
            for e in es:
                if " " not in (e.get("original") or "").strip():
                    out[id(e)] = "id_engine: aset tombol input"
    return out


def file_aturan_unity(pr):
    return os.path.join(pr.kerja, "aturan_unity.txt")


def buat_templat_aturan_unity(pr):
    """Buat aturan_unity.txt berisi contoh (semua dalam komentar) bila belum ada. -> jalur file."""
    f = file_aturan_unity(pr)
    if not os.path.exists(f):
        os.makedirs(pr.kerja, exist_ok=True)
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(TEMPLAT_ATURAN_UNITY)
    return f


def urai_aturan_unity(teks):
    """-> {"ignore_asset", "allow_asset", "ignore_field", "allow_field": [str], "ignore_text": [(pola, regex)],
    "skip", "ambil": [kelompok], "kategori": set kelompok aktif, "salah": [baris yang tidak dikenali / regex rusak]}"""
    a = {k: [] for k in ("ignore_asset", "allow_asset", "ignore_field", "allow_field", "ignore_text", "skip", "ambil",
                         "salah")}
    for b in (teks or "").splitlines():
        b = b.strip()
        if not b or b.startswith("#"):
            continue
        m = re.match(r"(ignore_asset|allow_asset|ignore_field|allow_field|ignore_text|skip|ambil)\s*:\s*(.+)$", b, re.I)
        if not m:
            a["salah"].append(b)
            continue
        jenis, isi = m.group(1).lower(), m.group(2).strip()
        if jenis == "ignore_text":
            try:
                a[jenis].append((isi, re.compile(isi)))
            except re.error:
                a["salah"].append(b)
        elif jenis in ("skip", "ambil"):
            if isi.lower() in KATEGORI_UNITY:
                a[jenis].append(isi.lower())
            else:
                a["salah"].append(b)
        else:
            a[jenis].append(isi.lower())
    a["kategori"] = ({k for k, (bawaan, _) in KATEGORI_UNITY.items() if bawaan} | set(a["skip"])) - set(a["ambil"])
    return a


def baca_aturan_unity(pr):
    try:
        with open(file_aturan_unity(pr), encoding="utf-8-sig") as f:
            at = urai_aturan_unity(f.read())
    except OSError:
        at = urai_aturan_unity("")
    try:
        at["nama_kunci"], at["nama_scene"] = unity_nama_kunci(pr.root, dengan_scene=True)
    except Exception:
        catat_galat_diam()
        at["nama_kunci"], at["nama_scene"] = set(), set()
    for f in SET.get("unity_field_tambahan") or ():   # resep Asisten perbaikan: field berisi kalimat yang ikut diambil
        if isinstance(f, str) and f.strip() and f.strip().lower() not in at["allow_field"]:
            at["allow_field"].append(f.strip().lower())
    return at


def _scene_buildsettings(data):
    """BuildSettings.scenes (kolom pertama: daftar path scene) dari globalgamemanagers -> [path]."""
    out = []
    obj = unity_objek_serial(data)
    if not obj:
        return out
    en = unity_letak_target(data[:256], len(data))[2]
    for cid, awal, uk in obj.values():
        if cid != 141:
            continue
        p, akhir = awal, awal + uk
        n = struct.unpack_from(en + "i", data, p)[0]
        p += 4
        if not 0 <= n <= 4096:
            return out
        for _ in range(n):
            k = struct.unpack_from(en + "i", data, p)[0]
            if not 0 <= k <= 1024 or p + 4 + k > akhir:
                return out
            out.append(data[p + 4:p + 4 + k].decode("utf-8", "replace"))
            p += 4 + k
            p += (-(p - awal)) % 4
    return out


def unity_nama_kunci(root, dengan_scene=False):
    """Nama yang dipakai kode Unity sebagai kunci, bukan teks tampilan: nama scene (BuildSettings & katalog
    Addressables, dengan dan tanpa path/.unity) dan alamat Addressables. SceneManager.LoadScene("Title") gagal bila
    "Title" di kode ikut diterjemahkan ("Scene 'Judul' couldn't be loaded")."""
    import base64
    out, scene = set(), set()

    def tambah_scene(pth):
        pth = pth.replace("\\", "/")
        dasar = pth.rsplit("/", 1)[-1]
        calon = {pth, dasar}
        if dasar.lower().endswith(".unity"):
            calon |= {dasar[:-6], pth[:-6]}
        scene.update(calon)
        out.update(calon)
    for r, ds, fs in os.walk(root):
        if r[len(root):].count(os.sep) >= 6:
            ds[:] = []
        for f in fs:
            p = os.path.join(r, f)
            if f == "globalgamemanagers":
                try:
                    with open(p, "rb") as fh:
                        for sc in _scene_buildsettings(fh.read(64 * 1048576)):
                            tambah_scene(sc)
                except (OSError, struct.error, IndexError, ValueError):
                    pass
            elif re.fullmatch(r"(?i)catalog[^/]*\.json", f):
                try:
                    with open(p, encoding="utf-8-sig", errors="replace") as fh:
                        kat = json.load(fh)
                    for s_ in kat.get("m_InternalIds") or []:
                        if isinstance(s_, str) and s_.lower().endswith(".unity"):
                            tambah_scene(re.sub(r"^\d+#", "", s_))
                    raw = base64.b64decode(kat.get("m_KeyDataString") or "")
                    for m in re.finditer(rb"[\x20-\x7e]{2,}", raw):
                        k = m.group().decode()
                        if not re.fullmatch(r"[0-9a-f]{32}", k):
                            out.add(k)
                except (OSError, ValueError, AttributeError):
                    pass
    out = {x for x in out if x.strip()}
    return (out, {x for x in scene if x.strip()}) if dengan_scene else out


def periksa_aturan_unity(teks):
    """Untuk aplikasi: -> (jumlah aturan sah, [baris salah])."""
    a = urai_aturan_unity(teks)
    return sum(len(v) for k, v in a.items() if k not in ("salah", "kategori")), a["salah"]


def _nama_field(k):
    k = str(k).lower()
    return {k, k[2:] if k.startswith("m_") else k, k.lstrip("_")}


def aturan_unity_tolak(at, e):
    """Satu sumber untuk Ekstrak & Inject: alasan entri ditolak aturan_unity.txt, atau None."""
    if not at:
        return None
    kat_e = at.get("kategori", KATEGORI_AKTIF_BAWAAN)
    if "pengaturan_engine" in kat_e and _RE_KELAS_MESIN.fullmatch(e.get("kelas") or ""):
        return f"pengaturan_engine: aset {e['kelas']}"
    tampil = e.get("pemakai") == "tampil"                # alur kode menunjukkan string ini dipasang ke label/teks UI
    r = None if tampil else kategori_teks_unity(kat_e, e.get("original") or "")
    if r:
        return r
    if not tampil and "pesan_engine" in kat_e and str(e.get("file", "")).endswith(("::lit", "::us")):
        r = teks_kode_pesan_engine(e.get("original") or "")
        if r:
            return "pesan_engine: " + r
    if not any(at[k] for k in ("ignore_asset", "ignore_field", "ignore_text")):
        return None
    if at["ignore_asset"]:
        rel = e.get("file", "").split("::")[0].replace("\\", "/")
        calon = {rel.lower(), os.path.basename(rel).lower()}
        for x in (e.get("wadah"), e.get("nama_aset")):
            if x:
                calon |= {str(x).lower(), os.path.basename(str(x)).lower()}
        kena = next((p for p in at["ignore_asset"] if any(fnmatch.fnmatchcase(c, p) for c in calon)), None)
        if kena and not any(fnmatch.fnmatchcase(c, p) for p in at["allow_asset"] for c in calon):
            return f"ignore_asset: {kena}"
    if at["ignore_field"] and (str(e.get("path", "")).startswith("t/") or e.get("field")):
        try:
            if e.get("field"):
                bag = re.sub(r"\[\d+\]", "", e["field"]).split(".")
            else:
                bag = [k for k in json.loads(e["path"][2:]) if isinstance(k, str)]
            kunci = set().union(*[_nama_field(k) for k in bag] or [set()])
        except ValueError:
            kunci = set()
        if not (kunci & set(at["allow_field"])):
            kena = next((f for f in at["ignore_field"] if _nama_field(f) & kunci), None)
            if kena:
                return f"ignore_field: {kena}"
    for pola, rx in at["ignore_text"]:
        if rx.search(e.get("original") or ""):
            return f"ignore_text: {pola}"
    return None


def _tree_field_paksa(tree, nama, jalur=None, out=None):
    """String di field yang dipaksa allow_field -> [(jalur, teks)]."""
    out = [] if out is None else out
    jalur = jalur or []
    if isinstance(tree, dict):
        for k, v in tree.items():
            if isinstance(v, str):
                if _nama_field(k) & nama and v.strip() and not re.fullmatch(r"[0-9.\s-]*", v):
                    out.append((jalur + [k], v))
            else:
                _tree_field_paksa(v, nama, jalur + [k], out)
    elif isinstance(tree, list) and len(tree) <= 20000:
        for i, v in enumerate(tree):
            if isinstance(v, str):
                if _nama_field(jalur[-1] if jalur else "") & nama and v.strip():
                    out.append((jalur + [i], v))
            else:
                _tree_field_paksa(v, nama, jalur + [i], out)
    return out


def _wadah_obj(obj):
    """Jalur container aset (bundle/Addressables/Resources) milik objek, atau '' (scene/level tanpa container)."""
    try:
        c = obj.container
        return c if isinstance(c, str) else ""
    except Exception:
        return ""


# --- TextMeshPro: cek glyph font (tidak memblokir Inject) ---
def cek_glyph_tmp(sumber):
    """Font asset TMP (typetree dict, atau path ke dump JSON-nya) -> set codepoint dari m_CharacterTable[].m_Unicode
    (TMP lama: m_glyphInfoList[].id)."""
    if isinstance(sumber, str):
        try:
            with open(sumber, encoding="utf-8") as fh:
                sumber = json.load(fh)
        except (OSError, ValueError):
            return set()
    if not isinstance(sumber, dict):
        return set()
    out = set()
    for kunci, f in (("m_CharacterTable", "m_Unicode"), ("m_glyphInfoList", "id")):
        for x in sumber.get(kunci) or []:
            if isinstance(x, dict) and isinstance(x.get(f), int) and x[f] > 0:
                out.add(x[f])
    return out


def _rentang(kode):
    out = []
    for k in sorted(kode):
        if out and out[-1][1] == k - 1:
            out[-1][1] = k
        else:
            out.append([k, k])
    return out


def _dari_rentang(r):
    return {k for a, b in r for k in range(a, b + 1)}


def font_tmp_info(tree, rel):
    """Ringkasan font asset TMP untuk font_tmp.json."""
    fb = []
    for x in tree.get("m_FallbackFontAssetTable") or tree.get("fallbackFontAssets") or []:
        if isinstance(x, dict) and x.get("m_PathID") and not x.get("m_FileID"):
            fb.append(f"{rel}::{x['m_PathID']}")
    return {"nama": tree.get("m_Name") or "font", "kode": _rentang(cek_glyph_tmp(tree)),
            "dinamis": tree.get("m_AtlasPopulationMode") == 1, "fallback": fb}


def file_font_tmp(pr):
    return os.path.join(pr.kerja, "font_tmp.json")


def glyph_hilang(pr, entries):
    """-> [(entri, nama_font, [huruf])] terjemahan yang hurufnya tidak ada di font TMP-nya (atau di semua font TMP
    statis bila font komponennya tidak diketahui). Font dinamis dianggap bisa menambah huruf sendiri."""
    if not SET.get("unity_cek_glyph_tmp", True):
        return []
    try:
        with open(file_font_tmp(pr), encoding="utf-8") as fh:
            fonts = json.load(fh).get("fonts") or {}
    except (OSError, ValueError):
        return []
    if not fonts:
        return []
    kode = {k: _dari_rentang(v.get("kode") or []) for k, v in fonts.items()}

    def punya(k, c, jejak=()):
        f = fonts.get(k)
        if not f or k in jejak:
            return False
        if f.get("dinamis") or c in kode[k]:
            return True
        return any(punya(x, c, jejak + (k,)) for x in f.get("fallback") or [])
    statis = [k for k, f in fonts.items() if not f.get("dinamis")]
    ada_dinamis = len(statis) < len(fonts)
    out = []
    for e in entries:
        tl = (e.get("translation") or "").strip()
        if not tl or tl == e.get("original"):
            continue
        teks = re.sub(tag_sudut(r"[^<>]{1,60}") + r"|\{\d+\}", "", tl)
        calon = {c for c in teks if not c.isspace() and ord(c) >= 32 and c not in (e.get("original") or "")}
        if not calon:
            continue
        k = e.get("font")
        if k in fonts:
            kurang = sorted(c for c in calon if not punya(k, ord(c)))
            nama = fonts[k]["nama"]
        elif statis and not ada_dinamis:
            kurang = sorted(c for c in calon if not any(punya(x, ord(c)) for x in statis))
            nama = "TMP (semua font game)"
        else:
            continue
        if kurang:
            out.append((e, nama, kurang))
    return out


def tandai_glyph_tmp(pr, hilang):
    """Tandai baris 'cek' di editor dengan catatan huruf yang tidak ada di font. -> jumlah baris."""
    peta = {(e.get("id") or f"{e.get('file')}|{e.get('path')}"): (nama, kurang) for e, nama, kurang in hilang}
    n = 0
    for rel, full in _bagian_semua(pr):
        try:
            d = baca_json(full)
        except Exception:
            continue
        ubah = False
        for e in _es_bagian(d):
            x = peta.get(e.get("id") or f"{e.get('file')}|{e.get('path')}")
            if not x:
                continue
            ket = f"🔤 Font {x[0]} tidak punya glyph untuk: {''.join(x[1][:20])}"
            cat = re.sub(r"🔤 Font [^:]*tidak punya glyph untuk: \S*\s*", "", e.get("catatan") or "").strip()
            e["catatan"] = (ket + (" " + cat if cat else "")).strip()
            if e.get("tanda") not in ("kunci",):
                e["tanda"] = "cek"
            n += 1
            ubah = True
        if ubah:
            _tulis_bagian_teks(full, d)
    if n:
        pr._cache_teks = {}
    return n


def laporkan_glyph_tmp(pr, entries):
    hilang = glyph_hilang(pr, entries)
    if not hilang:
        return 0
    per = defaultdict(set)
    for _, nama, kurang in hilang:
        per[nama].update(kurang)
    for nama, huruf in sorted(per.items()):
        print(f"  [!] font {nama} tidak punya glyph untuk: {' '.join(sorted(huruf)[:40])}"
              + (" ..." if len(huruf) > 40 else ""))
    n = tandai_glyph_tmp(pr, hilang)
    print(f"  {len(hilang)} baris ditandai 'cek' di editor (huruf bisa tampil kotak di game). Inject tetap jalan.")
    return n


# --- Unity ForceText (YAML teks): .prefab/.unity/.asset yang diawali %YAML. Murni Python, tanpa PyYAML ---
# Diurai per baris: hanya nilai string yang diganti, baris lain (termasuk komentar) tidak disentuh.
_RE_YAML_KEY = re.compile(r"^(\s*(?:-\s+)?)([A-Za-z_][\w.]*)\s*:(?:\s+(.*))?$")
_RE_YAML_DOK = re.compile(r"^--- !u!(\d+) &(-?\d+)")
YAML_EKSTENSI = (".prefab", ".unity", ".asset", ".assets")


def _yaml_dq(s):
    out, i = [], 0
    esc = {"n": "\n", "t": "\t", "\\": "\\", '"': '"', "/": "/", "r": "\r", "0": "\0", " ": " "}
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            d = s[i + 1]
            if d in esc:
                out.append(esc[d])
                i += 2
                continue
            if d in "xuU":
                n = {"x": 2, "u": 4, "U": 8}[d]
                out.append(chr(int(s[i + 2:i + 2 + n], 16)))
                i += 2 + n
                continue
        out.append(c)
        i += 1
    return "".join(out)


def _yaml_lipat(br):
    """Baris lanjutan YAML -> teks: pindah baris jadi spasi, baris kosong jadi pindah baris."""
    out = ""
    for k, b in enumerate(br):
        b = b.strip() if k else b.rstrip()
        if not b:
            out += "\n"
        elif out and not out.endswith("\n"):
            out += " " + b
        else:
            out += b
    return out


def _yaml_akhir_kutip(s, q):
    """Posisi kutip penutup skalar berkutip (isi tanpa kutip pembuka) atau -1."""
    i = 0
    while i < len(s):
        c = s[i]
        if q == "'" and c == "'":
            if s[i + 1:i + 2] == "'":
                i += 2
                continue
            return i
        if q == '"':
            if c == "\\":
                i += 2
                continue
            if c == '"':
                return i
        i += 1
    return -1


def yaml_unity_ambil(teks):
    """-> [(baris_awal, baris_akhir, nilai, jalur_field, kelas_unity)] nilai string skalar di YAML ForceText."""
    br = teks.split("\n")
    out, tumpuk, kelas, i = [], [], 0, 0
    while i < len(br):
        b = br[i].rstrip("\r")
        m = _RE_YAML_DOK.match(b)
        if m:
            kelas, tumpuk = int(m.group(1)), []
            i += 1
            continue
        m = _RE_YAML_KEY.match(b)
        if not m or b.lstrip().startswith("#"):
            i += 1
            continue
        lekuk = len(m.group(1))
        while tumpuk and tumpuk[-1][0] >= lekuk:
            tumpuk.pop()
        kunci, nilai = m.group(2), m.group(3)
        jalur = ".".join([k for _, k in tumpuk] + [kunci])
        if nilai is None or nilai == "":
            tumpuk.append((lekuk, kunci))
            i += 1
            continue
        akhir = i
        v = nilai
        if v.startswith(("'", '"')):
            q = v[0]
            isi = [v[1:]]
            while _yaml_akhir_kutip("\n".join(isi), q) < 0 and akhir + 1 < len(br):
                akhir += 1
                isi.append(br[akhir].rstrip("\r"))
            gabung = "\n".join(isi)
            k = _yaml_akhir_kutip(gabung, q)
            if k < 0:
                i += 1
                continue
            v = _yaml_lipat(gabung[:k].split("\n"))
            v = v.replace("''", "'") if q == "'" else _yaml_dq(v)
        elif v.startswith(("{", "[", "|", ">", "&", "*", "!")):
            i += 1
            continue
        else:
            isi = [v]
            while akhir + 1 < len(br):
                nx = br[akhir + 1].rstrip("\r")
                if nx.strip() and (len(nx) - len(nx.lstrip()) <= lekuk or _RE_YAML_KEY.match(nx) or
                                   nx.lstrip().startswith(("- ", "#", "---"))):
                    break
                if not nx.strip() and (akhir + 2 >= len(br) or not br[akhir + 2].strip()):
                    break
                akhir += 1
                isi.append(nx)
            while len(isi) > 1 and not isi[-1].strip():
                isi.pop()
                akhir -= 1
            v = _yaml_lipat(isi)
            if re.search(r"\s#", v):
                v = re.split(r"\s+#", v, 1)[0]
        out.append((i, akhir, v, jalur, kelas))
        i = akhir + 1
    return out


def _yaml_tulis_nilai(t):
    s = t.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
    return '"' + "".join(c if ord(c) >= 32 else f"\\x{ord(c):02x}" for c in s) + '"'


def yaml_unity_ganti(teks, ganti):
    """ganti: {baris_awal: teks_baru} -> teks YAML baru (nilai ditulis sebagai string berkutip ganda satu baris)."""
    br = teks.split("\n")
    posisi = {a: (a, b) for a, b, *_ in yaml_unity_ambil(teks)}
    for a in sorted(ganti, reverse=True):
        a0, b0 = posisi[a]
        m = _RE_YAML_KEY.match(br[a0].rstrip("\r"))
        cr = "\r" if br[b0].endswith("\r") else ""
        br[a0:b0 + 1] = [f"{m.group(1)}{m.group(2)}: {_yaml_tulis_nilai(ganti[a])}{cr}"]
    return "\n".join(br)


def yaml_layak(v, jalur):
    daun = re.sub(r"\[\d+\]", "", jalur).split(".")[-1]
    return field_teks_layak(daun) and bool(v.strip()) and not nilai_bukan_teks(v) and bool(re.search(r"[^\W\d_]", v))


def yaml_berkas(pr):
    if not SET.get("unity_force_text", True):
        return []
    out = []
    for r, ds, fs in os.walk(pr.root):
        ds[:] = [x for x in ds if not x.startswith(("_", "."))]
        for f in sorted(fs):
            if not f.lower().endswith(YAML_EKSTENSI):
                continue
            p = os.path.join(r, f)
            try:
                with open(p, "rb") as fh:
                    if fh.read(5) != b"%YAML":
                        continue
            except OSError:
                continue
            out.append((os.path.relpath(p, pr.root).replace(os.sep, "/"), p))
    return out


def _yaml_baca(pr, p):
    asli = pr._dest(p)
    with open(asli if os.path.exists(asli) else p, encoding="utf-8-sig", newline="") as fh:
        return fh.read()


def yaml_ekstrak(pr):
    """YAML ForceText -> entri; dikumpulkan ke dialog/<file> Kumpulan NNN."""
    out = []
    for rel, p in yaml_berkas(pr):
        try:
            teks = _yaml_baca(pr, p)
        except (OSError, UnicodeDecodeError):
            continue
        n = 0
        dasar = os.path.basename(rel)
        folder = os.path.dirname(rel)
        for a, b, v, jalur, kelas in yaml_unity_ambil(teks):
            if not yaml_layak(v, jalur):
                continue
            e = entri(rel, f"ym/{a}", v, "dialog")
            e["field"] = jalur
            e["grup"] = f"{dasar} ({jalur.split('.')[-1]})"
            e["kel"] = (folder + "/" if folder else "") + f"{dasar} Kumpulan {n // MAKS_KUMPULAN_UNITY + 1:03d}"
            out.append(e)
            n += 1
    if out:
        print(f"  Unity ForceText (YAML): {len(out)} teks dari file .prefab/.unity/.asset berformat teks.")
    return out


def yaml_entri(e):
    return "::" not in e["file"] and str(e.get("path", "")).startswith("ym/")


def yaml_inject(pr, entries, lap):
    per = {}
    for e in entries:
        tl = terjemahan_valid(e, KODE_UNITY, lap)
        if tl is not None:
            per.setdefault(e["file"], []).append((e, tl))
    n = 0
    for rel, daftar in per.items():
        p = os.path.join(pr.root, *rel.split("/"))
        if not os.path.exists(p):
            for e, _ in daftar:
                lap.lewati(e, "file YAML tidak ada lagi")
            continue
        teks = _yaml_baca(pr, p)
        ada = {a: v for a, b, v, *_ in yaml_unity_ambil(teks)}
        gg = {}
        for e, tl in daftar:
            a = int(e["path"][3:])
            if ada.get(a) != e["original"]:
                lap.lewati(e, "isi file YAML berubah (ekstrak ulang)")
                continue
            gg[a] = tl
        if not gg:
            continue
        baru = yaml_unity_ganti(teks, gg)
        hasil = [(j, v) for a, b, v, j, k in yaml_unity_ambil(baru)]
        harap = [(j, gg.get(a, v)) for a, b, v, j, k in yaml_unity_ambil(teks)]
        if hasil != harap:
            for e, _ in daftar:
                lap.lewati(e, f"{rel}: verifikasi YAML gagal -> asli dipakai")
            continue
        pr.cadangkan(p)
        with open(p, "w", encoding="utf-8", newline="") as fh:
            fh.write(baru)
        lap.dipakai += len(gg)
        n += 1
    return n


# --- Lewati bundle tanpa teks: baca header UnityFS + block info + daftar tipe SerializedFile saja ---
_KELAS_TANPA_TEKS = {28, 329, 83, 48, 43, 142}      # Texture2D, VideoClip, AudioClip, Shader, Mesh (+ AssetBundle)


def _lz4_blok(src, ukuran):
    """Dekompresi blok LZ4 (tanpa frame) murni Python."""
    out, i, n = bytearray(), 0, len(src)
    while i < n:
        tok = src[i]
        i += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                b = src[i]
                i += 1
                lit += b
                if b != 255:
                    break
        out += src[i:i + lit]
        i += lit
        if i >= n or len(out) >= ukuran:
            break
        off = src[i] | src[i + 1] << 8
        i += 2
        ml = tok & 15
        if ml == 15:
            while True:
                b = src[i]
                i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        if off == 0 or off > len(out):
            raise ValueError("LZ4 rusak")
        for _ in range(ml):
            out.append(out[-off])
    return bytes(out[:ukuran])


def _dekompres_unity(data, jenis, ukuran):
    if jenis == 0:
        return bytes(data[:ukuran])
    if jenis in (2, 3):
        return _lz4_blok(data, ukuran)
    if jenis == 1:
        import lzma
        props, dsz = data[0], struct.unpack_from("<I", data, 1)[0]
        lc, sisa = props % 9, props // 9
        dec = lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=[
            {"id": lzma.FILTER_LZMA1, "dict_size": dsz, "lc": lc, "lp": sisa % 5, "pb": sisa // 5}])
        return dec.decompress(bytes(data[5:]), ukuran)
    raise ValueError(f"kompresi {jenis}")


def _cstr(d, p):
    e = d.index(b"\0", p)
    return d[p:e].decode("utf-8", "replace"), e + 1


def _kelas_serialized(d):
    """Kepala + metadata SerializedFile (v>=17) -> set classID tipe yang dipakai, atau None bila tak pasti."""
    if len(d) < 20:
        return None
    meta_sz, _, ver, _ = struct.unpack_from(">IIII", d, 0)
    if ver < 17 or ver > 22:                                     # 23+ memakai awalan ukuran sebelum typetree
        return None
    endian = "<" if d[16] == 0 else ">"
    p = 20
    if ver >= 22:
        meta_sz = struct.unpack_from(">I", d, 20)[0]
        p = 48
    if len(d) < p + meta_sz:
        return None
    _, p = _cstr(d, p)
    p += 4
    tt = d[p] != 0
    p += 1
    n = struct.unpack_from(endian + "i", d, p)[0]
    p += 4
    if not 0 < n < 10000:
        return None
    kelas = set()
    for _ in range(n):
        cid = struct.unpack_from(endian + "i", d, p)[0]
        p += 4 + 1 + 2
        if cid == 114:
            p += 16
        p += 16
        if tt:
            nn, sb = struct.unpack_from(endian + "ii", d, p)
            p += 8 + nn * (32 if ver >= 19 else 24) + sb
            if ver >= 21:
                k = struct.unpack_from(endian + "i", d, p)[0]
                p += 4 + 4 * k
        kelas.add(cid)
        if p > len(d):
            return None
    return kelas


def bundle_punya_teks(path):
    """False hanya bila SEMUA aset di bundle UnityFS (v>=6) adalah Texture2D/VideoClip/AudioClip/Shader/Mesh.
    Hanya kepala, block info dan metadata SerializedFile yang dibaca/didekompresi. True bila ragu."""
    try:
        with open(path, "rb") as fh:
            kepala = fh.read(256)
            if not kepala.startswith(b"UnityFS\0"):
                return True
            ver = struct.unpack_from(">I", kepala, 8)[0]
            if ver < 6:
                return True
            p = 12
            _, p = _cstr(kepala, p)
            _, p = _cstr(kepala, p)
            _, c_sz, u_sz, flags = struct.unpack_from(">qIII", kepala, p)
            p += 20
            if ver >= 7:
                p = (p + 15) & ~15
            fh.seek(0, 2)
            akhir = fh.tell()
            fh.seek(akhir - c_sz if flags & 0x80 else p)
            info = _dekompres_unity(fh.read(c_sz), flags & 0x3F, u_sz)
            data_mulai = p + (0 if flags & 0x80 else c_sz)
            if flags & 0x200:
                data_mulai = (data_mulai + 15) & ~15
            q = 16
            nb = struct.unpack_from(">i", info, q)[0]
            q += 4
            blok = []
            for _ in range(nb):
                u, c, f = struct.unpack_from(">IIH", info, q)
                blok.append((u, c, f))
                q += 18 if ver >= 9 else 10
            nn = struct.unpack_from(">i", info, q)[0]
            q += 4
            node = []
            for _ in range(nn):
                off, sz, f = struct.unpack_from(">qqI", info, q)
                q += 20
                nama, q = _cstr(info, q)
                node.append((off, sz, nama))
            serial = [x for x in node if not x[2].lower().endswith((".ress", ".resource"))]
            if not serial:
                return True
            fh.seek(data_mulai)
            data, pos, butuh = bytearray(), 0, None
            kelas_semua = set()
            for off, sz, nama in sorted(serial):
                while True:
                    while pos < off + (butuh or 64) and blok:
                        u, c, f = blok.pop(0)
                        data += _dekompres_unity(fh.read(c), f & 0x3F, u)
                        pos += u
                    seg = bytes(data[off:off + sz])
                    if len(seg) < 64 and pos < off + sz:
                        return True
                    meta = struct.unpack_from(">I", seg, 0)[0]
                    ver_s = struct.unpack_from(">I", seg, 8)[0]
                    if ver_s >= 22:
                        meta = struct.unpack_from(">I", seg, 20)[0]
                    perlu = (48 if ver_s >= 22 else 20) + meta
                    if len(seg) >= perlu or not blok:
                        break
                    butuh = perlu
                k = _kelas_serialized(seg)
                if k is None:
                    return True
                kelas_semua |= k
                butuh = None
            return not kelas_semua <= _KELAS_TANPA_TEKS
    except Exception:
        return True


# --- WebGL: .unityweb berkompresi Brotli, dibuka & dikemas ulang lewat inti Rust (ngerti_core) ---
PESAN_BROTLI_INTI = "Brotli WebGL butuh inti Rust terbaru; perbarui aplikasi"


class WebGLLewati(Exception):
    pass


def brotli_unity(data):
    """Kepala aliran Brotli buatan Unity (.unityweb): 1E 9B / CE B2 CF 81, atau komentar '...(brotli)' di 0x20."""
    d = bytes(data[:64])
    return d[:2] == b"\x1e\x9b" or d[:4] == b"\xce\xb2\xcf\x81" or d[0x20:0x26] == b"brotli"


class _Bit:
    """Pembaca bit LSB-dulu (urutan bit Brotli)."""
    def __init__(s, d):
        s.d, s.p = d, 0

    def baca(s, n):
        v = 0
        for i in range(n):
            v |= (s.d[s.p >> 3] >> (s.p & 7) & 1) << i
            s.p += 1
        return v


def brotli_kepala(data):
    """-> (lgwin, metadata) dengan metadata = isi meta-blok metadata pertama (komentar Unity) atau b''.
    None bila kepala tak dikenali."""
    b = _Bit(bytes(data[:4096]))
    try:
        if b.baca(1) == 0:
            lg = 16
        else:
            x = b.baca(3)
            if x:
                lg = 17 + x
            else:
                y = b.baca(3)
                if y == 1:
                    return None                      # jendela besar (bukan buatan Unity)
                lg = 8 + y if y else 17
        if b.baca(1) or b.baca(2) != 3:              # ISLAST, atau bukan meta-blok metadata
            return lg, b""
        if b.baca(1):
            return None
        nskip = b.baca(2)
        panjang = (b.baca(8 * nskip) + 1) if nskip else 0
        b.p = (b.p + 7) & ~7
        return lg, bytes(b.d[b.p >> 3:(b.p >> 3) + panjang])
    except IndexError:
        return None


def _inti_brotli():
    inti = inti_rust()
    if not inti or not (inti.ada("brotli_dekompres") and inti.ada("brotli_kompres")):
        raise WebGLLewati(PESAN_BROTLI_INTI)
    return inti


def webgl_buka(data):
    """Data .unityweb -> (data_terbuka, info) ; info None bila bukan Brotli Unity. WebGLLewati bila tak bisa."""
    if not SET.get("unity_webgl_brotli", True) or not isinstance(data, (bytes, bytearray)):
        return data, None
    if data[:2] == b"\x1f\x8b":
        try:
            buka = zlib.decompress(data, 31)
        except zlib.error as ex:
            raise WebGLLewati(f"gzip rusak ({ex})")
        return buka, {"gzip": _gzip_kepala(data)}
    if not brotli_unity(data):
        return data, None
    inti = _inti_brotli()
    kep = brotli_kepala(data)
    if kep is None:
        raise WebGLLewati("kepala Brotli .unityweb tidak dikenali")
    try:
        buka = inti.brotli_dekompres(data)
    except ValueError as ex:
        raise WebGLLewati(f"Brotli rusak ({ex})")
    return buka, {"lgwin": kep[0], "metadata": kep[1]}


def _gzip_kepala(d):
    """Kepala gzip asli (termasuk nama file dan komentar Unity yang dibaca loader WebGL)."""
    f, p = d[3], 10
    if f & 4:
        p += 2 + struct.unpack_from("<H", d, p)[0]
    for bit in (8, 16):
        if f & bit:
            p = d.index(b"\0", p) + 1
    return bytes(d[:p + (2 if f & 2 else 0)])


def webgl_tutup(data, info):
    """Kemas lagi dengan Brotli kualitas 5, jendela yang sama, dan meta-blok komentar Unity yang sama di awal
    (dipakai loader WebGL untuk mengenali isi terkompresi). Diverifikasi dengan membuka ulang."""
    if not info:
        return data
    if "gzip" in info:
        c = zlib.compressobj(6, zlib.DEFLATED, -15)
        baru = info["gzip"] + c.compress(data) + c.flush() + struct.pack("<II", zlib.crc32(data), len(data) & 0xFFFFFFFF)
        if zlib.decompress(baru, 31) != bytes(data):
            raise WebGLLewati("verifikasi gzip gagal")
        return baru
    inti = _inti_brotli()
    baru = inti.brotli_kompres(data, 5, info["lgwin"], info.get("metadata") or b"")
    if inti.brotli_dekompres(baru) != bytes(data) or (brotli_kepala(baru) or (0, b""))[1] != (info.get("metadata") or b""):
        raise WebGLLewati("verifikasi Brotli gagal")
    return baru


# ---------- cache hasil baca per bundle: Ambil teks ulang (mis. setelah terhenti karena HP kehabisan memori atau
# aplikasi tertutup) tidak membuka lagi bundle yang sudah dibaca. Kunci: isi program, pengaturan, aturan, kunci XOR,
# dan ukuran + waktu ubah file bundle; salah satu berubah = dibaca ulang. ----------
_SET_BUKAN_CACHE = re.compile(r"key|token|penyedia|tema|warna|notif|kuota|terakhir|upd|daya|lanjut", re.I)


def dir_cache_unity(pr):
    return os.path.join(pr.kerja, "_cache_unity")


UNITY_CACHE_VERSI = "3"          # naikkan bila isi cache lama tidak boleh dipakai (2: cache 2026.12.27-g bisa berisi
                                 # hasil pindai biner dari objek yang gagal dibaca karena memori penuh)


def unity_cache_dasar(pr, letak_mono):
    """Bagian kunci cache yang sama untuk semua bundle satu kali Ambil teks."""
    aman = {k: v for k, v in SET.items() if not _SET_BUKAN_CACHE.search(k)}
    h = hashlib.sha1((UNITY_CACHE_VERSI + sidik_kode()).encode())
    h.update(json.dumps(aman, sort_keys=True, default=str, ensure_ascii=False).encode("utf-8"))
    for f in ("aturan_unity.txt", "enkripsi.json"):
        for d in (pr.kerja, pr.root):
            p = os.path.join(d, f)
            if os.path.isfile(p):
                try:
                    h.update(f.encode() + open(p, "rb").read())
                except OSError:
                    pass
    h.update(letak_mono.j.__class__.__name__.encode() + str(letak_mono.versi).encode() if letak_mono else b"-")
    return h.hexdigest()


def unity_cache_kunci(dasar, rel, files):
    h = hashlib.sha1((dasar + "|" + rel).encode("utf-8"))
    for p in files:
        try:
            st = os.stat(p)
            h.update(f"{p}|{st.st_size}|{int(st.st_mtime)}".encode("utf-8"))
        except OSError:
            return None
    return h.hexdigest()


def _file_cache_unity(pr, rel):
    return os.path.join(dir_cache_unity(pr), hashlib.sha1(rel.encode("utf-8")).hexdigest()[:20] + ".json")


def unity_cache_baca(pr, rel, kunci):
    if not kunci or not SET.get("unity_cache_baca", True):
        return None
    f = _file_cache_unity(pr, rel)
    try:
        d = json.loads(_baca(f, encoding="utf-8")) if os.path.exists(f) else None
    except (OSError, ValueError):
        return None
    return d["isi"] if d and d.get("kunci") == kunci else None


UNITY_CACHE_MIN_DETIK = 1.5     # hanya bundle yang lama dibaca yang disimpan: bundle kecil lebih murah dibuka ulang


def unity_cache_tulis(pr, rel, kunci, isi):
    """Ditulis langsung ke file (tanpa menyusun seluruh JSON di memori dulu) agar tidak membebani HP."""
    if not kunci or not SET.get("unity_cache_baca", True):
        return
    f = _file_cache_unity(pr, rel)
    tmp = f + ".sementara"
    try:
        os.makedirs(dir_cache_unity(pr), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"kunci": kunci, "rel": rel, "isi": isi}, fh, ensure_ascii=False, default=str,
                      separators=(",", ":"), check_circular=False)
        os.replace(tmp, f)
    except (OSError, TypeError, ValueError, MemoryError):
        try:
            os.remove(tmp)
        except OSError:
            pass
        catat_galat_diam()


def _st_ringkas(tree):
    """StringTable untuk cache: hanya bagian yang dipakai stringtable_entri."""
    return {"m_TableData": tree.get("m_TableData") or [], "m_SharedData": tree.get("m_SharedData") or {}}


def unity_ekstrak(pr):
    pr._tahap = "cari"                 # tahap yang sedang jalan (Asisten perbaikan: letak galat bila proses berhenti)
    siapkan_unitypy(pr)
    pr.tak_terbaca = {}
    src = UnitySumber(pr)
    pr.unity_info = {"backend": unity_backend(os.path.dirname(pr.root) if os.path.basename(pr.root) == "Data" else pr.root)}
    entries, gagal, statistik = [], Counter(), Counter()
    jj = {"berkas": len(src.daftar), "kunci": 0, "dibuka": 0, "per_bagian": 0, "cache": 0, "obj_baca": 0}
    pr._jejak_unity = jj               # dibaca Asisten perbaikan (juga bila proses berhenti di tengah)
    tanpa_tree, tanpa_tree_ok = 0, [0]
    pindai_b = SET.get("unity_pindai_biner", True)
    letak_mono = tata_letak_unity(pr) if pindai_b and pr.unity_info.get("backend") in ("Mono", "IL2CPP") else None
    calon_kecil = []                   # string pendek di field yang belum dikenal: ikut diambil bila fieldnya berisi kalimat
    st_locale = set()
    calon_st = []                      # StringTable ditunda: hanya locale sumber yang diterjemahkan
    buat_templat_aturan_unity(pr)
    at = baca_aturan_unity(pr)
    if at["salah"]:
        print(f"  [!] aturan_unity.txt: {len(at['salah'])} baris tidak dikenali, diabaikan: " + "; ".join(at["salah"][:3]))
    ditolak = Counter()
    PETA_SKRIP[0] = PetaSkrip(src)
    field_lain = {}
    isi_aset = []                      # semua string di MonoBehaviour biner + status (unity_isi_aset.txt)
    ai_pilah_on = bool(SET.get("ai_pilah", True))
    calon_ai = []                      # string di field yang tidak diambil: dinilai AI per jalur field

    def tambah_calon(e, obj, nama=""):
        k = e.get("ai_kunci") or unity_kunci_field(e)
        if not k:
            return
        e["ai_kunci"] = k
        sfn = nama_sf(obj)
        if sfn and not sfn.isdigit():
            e["sf"] = sfn
        w = _wadah_obj(obj)
        if w:
            e["wadah"] = w
        if nama:
            e["nama_aset"] = nama
        if not aturan_unity_tolak(at, e):
            (calon_ai if k.startswith(AWAL_TABEL) or nilai_calon_layak(e["original"]) else calon_kecil).append(e)

    def tambah(e, obj, nama=""):
        sfn = nama_sf(obj)
        if sfn and not sfn.isdigit():                  # nama node bundle (stabil); nama hash berkas lepas tidak disimpan
            e["sf"] = sfn
        w = _wadah_obj(obj)
        if w:
            e["wadah"] = w
        if nama:
            e["nama_aset"] = nama
        r = aturan_unity_tolak(at, e)
        if r:
            ditolak[r] += 1
            return
        entries.append(e)

    fonts_tmp, tanpa_teks = {}, []
    dasar_c = unity_cache_dasar(pr, letak_mono)
    tertunda, n_cache = [None], [0]

    def potret():
        return {"e": len(entries), "c": len(calon_ai), "k": len(calon_kecil), "i": len(isi_aset), "s": len(calon_st),
                "st": Counter(statistik), "g": Counter(gagal), "d": Counter(ditolak),
                "f": {k: v[0] for k, v in field_lain.items()}, "fo": set(fonts_tmp), "tt": tanpa_tree,
                "to": tanpa_tree_ok[0], "t": time.monotonic()}

    def simpan_tertunda():
        if not tertunda[0]:
            return
        rel_t, kunci_t, a = tertunda[0]
        tertunda[0] = None
        if time.monotonic() - a["t"] < UNITY_CACHE_MIN_DETIK:
            return
        isi = {"entries": entries[a["e"]:], "calon_ai": calon_ai[a["c"]:], "calon_kecil": calon_kecil[a["k"]:], "isi_aset": isi_aset[a["i"]:],
               "calon_st": [[l, b, n, r, _st_ringkas(t), f] for l, b, n, r, t, f in calon_st[a["s"]:]],
               "statistik": dict(statistik - a["st"]), "gagal": dict(gagal - a["g"]), "ditolak": dict(ditolak - a["d"]),
               "field_lain": {k: [v[0] - a["f"].get(k, 0), v[1]] for k, v in field_lain.items() if v[0] != a["f"].get(k)},
               "fonts_tmp": {k: v for k, v in fonts_tmp.items() if k not in a["fo"]},
               "tanpa_tree": tanpa_tree - a["tt"], "tanpa_tree_ok": tanpa_tree_ok[0] - a["to"]}
        unity_cache_tulis(pr, rel_t, kunci_t, isi)

    def pakai_cache(isi):
        nonlocal tanpa_tree
        entries.extend(isi["entries"])
        calon_ai.extend(isi["calon_ai"])
        calon_kecil.extend(isi.get("calon_kecil", ()))
        isi_aset.extend(isi["isi_aset"])
        for l, b, n, r, t, f in isi["calon_st"]:
            st_locale.add(l)
            calon_st.append((l, b, n, r, t, f))
        statistik.update(isi["statistik"])
        gagal.update(isi["gagal"])
        ditolak.update(isi["ditolak"])
        for k, (n, contoh) in isi["field_lain"].items():
            field_lain.setdefault(k, [0, contoh])[0] += n
        fonts_tmp.update(isi["fonts_tmp"])
        tanpa_tree += isi["tanpa_tree"]
        tanpa_tree_ok[0] += isi["tanpa_tree_ok"]

    obj = tree = d = raw_b = isi_c = data_x = None
    for rel, bagian in src.daftar:
        # bundle sebelumnya dilepas dulu (variabel objek terakhirnya ikut menahannya), baru cache-nya ditulis
        env = data_b = data_x = obj = tree = d = raw_b = isi_c = None
        simpan_tertunda()
        pr._tahap = "bungkus"
        if SET.get("unity_lewati_bundle_tanpa_teks", True) and len(bagian) == 1:
            p_b = src.bagian_bersih(bagian)[0]
            if not bundle_punya_teks(p_b):
                tanpa_teks.append(rel)
                continue
        t_buka = time.monotonic()
        kunci_c = unity_cache_kunci(dasar_c, rel, src.bagian_bersih(bagian))
        isi_c = unity_cache_baca(pr, rel, kunci_c)
        if isi_c is not None:
            try:
                pakai_cache(isi_c)
                n_cache[0] += 1
                continue
            except Exception:                          # cache rusak: dibaca ulang dari bundle
                catat_galat_diam()
        isi_c = None
        gc.collect()
        kurang = cek_memori_bundle(src.bagian_bersih(bagian))
        if not kurang and SET.get("unity_paksa_per_bagian") and len(bagian) == 1:
            try:                                       # resep Asisten: bundle besar selalu dibaca per bagian
                ukuran_b = os.path.getsize(src.bagian_bersih(bagian)[0])
            except OSError:
                ukuran_b = 0
            if ukuran_b > 128 << 20:
                kurang = (ukuran_b, memori_tersedia() or 0)
        per_node = None
        if kurang:
            per_node = _env_per_node(src.bagian_bersih(bagian), rel, gagal)
            if per_node is None:
                gagal[f"{os.path.basename(rel)}: terlalu besar untuk memori HP saat ini (butuh ±{fmt_ukuran(kurang[0])}, "
                      f"tersedia ±{fmt_ukuran(kurang[1])}); tutup aplikasi lain lalu Ambil teks lagi"] += 1
                jj.setdefault("gagal_berkas", []).append([rel, "memori", "bungkus"])
                continue
            print(f"  [Info] {os.path.basename(rel)} ({fmt_ukuran(kurang[0])} bila dibuka utuh) lebih besar dari memori HP: "
                  f"dibaca per bagian ({per_node.n_node} file aset di dalamnya), gambar & suara tidak dibuka.")
        try:
            if per_node is not None:
                env = per_node
                jj["per_bagian"] += 1
            else:
                pr._tahap = "kunci"
                data_b = _gabung(src.bagian_bersih(bagian))
                data_x = xor_buka(data_b, os.path.join(pr.root, rel), "bundle", pr)
                if data_x is not data_b:
                    jj["kunci"] += 1
                data_x, _ = webgl_buka(data_x)
                pr._tahap = "bungkus"
                data_b = None
                env = _env_dari(data_x)
                data_x = None
            data_b = per_node = None
            jj["dibuka"] += 1
        except WebGLLewati as ex:
            gagal[f"{os.path.basename(rel)}: {ex}"] += 1
            jj.setdefault("gagal_berkas", []).append([rel, "webgl", pr._tahap])
            continue
        except MemoryError:
            env = data_b = data_x = None
            gc.collect()
            gagal[f"{os.path.basename(rel)}: memori HP tidak cukup untuk membuka file ini; tutup aplikasi lain lalu coba lagi"] += 1
            jj.setdefault("gagal_berkas", []).append([rel, "memori", pr._tahap])
            continue
        except Exception as ex:
            gagal[f"tidak terbaca UnityPy ({ex.__class__.__name__})"] += 1
            j_g, a_g = unity_nilai_gagal(src.bagian_bersih(bagian), ex)
            catat_tak_terbaca(pr, rel, j_g if j_g != "lain" else "rusak", a_g, "semua teks di dalam file ini")
            jj.setdefault("gagal_berkas", []).append([rel, ex.__class__.__name__, pr._tahap])
            continue
        tertunda[0] = (rel, kunci_c, dict(potret(), t=t_buka))
        kurang_mem = False
        pr._tahap = "isi"
        try:
            for obj in env.objects:
                tn = obj.type.name
                if tn not in ("TextAsset", "MonoBehaviour"):
                    continue
                pid = obj.path_id
                berkas = f"{rel}::{pid}"
                if tn == "TextAsset":
                    d = _baca_obj(obj)
                    if d is None:
                        continue
                    teks, _ = _skrip_ta(d)
                    nama = getattr(d, "m_Name", "") or getattr(d, "name", "")
                    jj["ta"] = jj.get("ta", 0) + 1
                    if not teks or not teks.strip():
                        if teks is None:               # isi biner (bukan teks): dicatat untuk Asisten perbaikan
                            isi_s = getattr(d, "m_Script", None) or getattr(d, "script", None) or b""
                            jj.setdefault("ta_biner", []).append([nama or berkas, len(isi_s)])
                        continue
                    try:
                        label_st, hasil = ta_ambil(teks, _wadah_obj(obj) or nama)
                        statistik[label_st] += 1 if hasil else 0
                    except Exception as ex:
                        gagal[f"TextAsset {nama}: {str(ex)[:40]}"] += 1
                        continue
                    for e in entri_ragu(berkas, {x[0] for x in hasil}):           # sel tabel yang belum pasti pilihan: dicocokkan antar tabel / dinilai AI
                        e["grup"] = f"{nama} ({os.path.basename(rel)})"
                        tambah_calon(e, obj, nama)
                    for path, v, jenis, pem in hasil:
                        e = tandai_perintah(entri(berkas, path, v, jenis), path[len(LEPAS):])
                        e["grup"] = f"{nama} ({os.path.basename(rel)})"
                        if pem:
                            e["pembicara"] = pem
                        tambah(e, obj, nama)
                else:
                    try:
                        tree = obj.read_typetree()
                        jj["obj_baca"] += 1
                    except MemoryError:
                        # memori penuh BUKAN berarti tanpa typetree: dulu jatuh ke pindai biner dan yang terambil
                        # hanya string kode. Lepas memori lalu coba sekali lagi; gagal lagi = bundle ditandai kurang memori
                        tree = None
                        gc.collect()
                        tree = obj.read_typetree()
                    except Exception:
                        tanpa_tree += 1
                        if not pindai_b:
                            continue
                        alasan_n, letak_b = None, {}
                        try:
                            raw_b = obj.get_raw_data()
                            kelas_b, ns_b, nama_b = mb_skrip_info(obj, raw_b)
                            bernama = mb_biner_bernama(obj, raw_b, letak_mono)
                            skrip_vn = False
                            if bernama is not None:
                                calon_b = []
                                isi_b = mb_entri_bernama(berkas, bernama, at["allow_field"], field_lain, calon_b)
                                for path_c, v_c, field_c in calon_b or ():
                                    e_c = entri(berkas, path_c, v_c, "dialog")
                                    e_c["grup"] = f"MonoBehaviour biner ({os.path.basename(rel)})"
                                    e_c["field"] = field_c
                                    if kelas_b:
                                        e_c["kelas"] = kelas_b
                                    tambah_calon(e_c, obj)
                                statistik["MonoBehaviour tanpa typetree (nama field dari DLL)"] += 1 if isi_b else 0
                            else:
                                semua_b = unity_pindai_biner(raw_b, saring=False)
                                if naninovel_aset(semua_b):
                                    skrip_vn = True
                                    pem_n = {}
                                    pilih_n, alasan_n = naninovel_pilih(semua_b, pem_n)
                                    isi_b = [(f"b/{o}", v, "dialog", "", "") for o, v in pilih_n]
                                    statistik["Skrip Naninovel (per jenis baris)"] += 1 if isi_b else 0
                                elif kelas_b in KELAS_TEKS_UI:
                                    # komponen teks UI (TextMeshPro, UI.Text): string selain m_Name adalah teks tampilan,
                                    # jadi label satu kata ("Start", "Options") juga diambil
                                    isi_b = [(f"b/{o}", v, "dialog", "", "") for o, u, v in semua_b
                                             if o != 28 and re.search(r"[^\W\d_]", v) and not teks_kode_unity(v)
                                             and not _RE_KONTROL.search(v)]
                                    statistik["Teks UI tanpa typetree (TextMeshPro/UI.Text)"] += 1 if isi_b else 0
                                else:
                                    arg_ev = unity_event_argumen(raw_b, semua_b)
                                    isi_b = [(f"b/{o}", v, "dialog", "", "") for o, u, v in unity_pindai_biner(raw_b)
                                             if o not in arg_ev]
                                    if kelas_b in ("Dropdown", "TMP_Dropdown"):
                                        ada_b = {x[0] for x in isi_b}
                                        isi_b += [(f"b/{o}", v, "dialog", "", "") for o, v in dropdown_pilihan(raw_b)
                                                  if f"b/{o}" not in ada_b and re.search(r"[^\W\d_]", v)]
                                    if arg_ev:
                                        alasan_n = {o: "argumen UnityEvent (dipakai kode, mis. nama scene)" for o in arg_ev}
                                    statistik["MonoBehaviour tanpa typetree (pindai biner)"] += 1 if isi_b else 0
                                    letak_b = {o: tanda_letak(semua_b, i) for i, (o, _, _) in enumerate(semua_b)}
                            r_letak = mb_letak_engine(at["kategori"], kelas_b, ns_b, nama_b, skrip_vn)
                            if r_letak and isi_b:
                                alasan_n = dict(alasan_n or {})
                                for p_l, *_ in isi_b:
                                    alasan_n[int(p_l.split("/")[1])] = r_letak
                                ditolak[r_letak] += len(isi_b)
                                isi_b = []
                        except MemoryError:
                            raise
                        except Exception:
                            continue
                        catat_isi_aset(isi_aset, berkas, raw_b, isi_b, bernama, alasan_n)
                        if isi_b:
                            tanpa_tree_ok[0] += 1
                        for path_b, v, jenis_b, field_b, rujuk in isi_b:
                            e = entri(berkas, path_b, v, jenis_b)
                            e["grup"] = f"MonoBehaviour biner ({os.path.basename(rel)})"
                            if kelas_b:
                                e["kelas"] = kelas_b
                            if skrip_vn:
                                e["vn"] = 1
                                pem = pem_n.get(int(path_b.split("/")[1]))
                                if pem:
                                    e["pembicara"] = pem
                            if field_b:
                                e["field"] = field_b
                            elif letak_b:
                                e["letak"] = letak_b.get(int(path_b.split("/")[1]))
                            if rujuk:
                                e["dirujuk"] = [rujuk]
                            tambah(e, obj)
                        continue
                    if not isinstance(tree, dict):
                        continue
                    nama = tree.get("m_Name") or ""
                    if isinstance(tree.get("m_CharacterTable") or tree.get("m_glyphInfoList"), list) and \
                            "m_text" not in tree:
                        if SET.get("unity_cek_glyph_tmp", True):
                            fonts_tmp[berkas] = font_tmp_info(tree, rel)
                        continue
                    fa = tree.get("m_fontAsset")
                    font_ref = f"{rel}::{fa['m_PathID']}" if isinstance(fa, dict) and fa.get("m_PathID") and \
                        not fa.get("m_FileID") else None
                    if "m_TableData" in tree and "m_LocaleId" in tree:
                        loc = str((tree.get("m_LocaleId") or {}).get("m_Code", "")).lower()
                        st_locale.add(loc)
                        calon_st.append((loc, berkas, nama, rel, tree, nama_sf(obj)))
                        continue
                    jenis_s, isi = unity_teks_mb(tree, _locale_unity(["en", "ja"]), kode_bahasa_unity(SET.get("unity_slot_bahasa")))
                    if at["allow_field"] and jenis_s == "mb":
                        sudah = {json.dumps(j) for j, *_ in isi}
                        isi += [(j, v, "dialog", "") for j, v in _tree_field_paksa(tree, set(at["allow_field"]))
                                if json.dumps(j) not in sudah]
                    kelas_t = kelas_tree(obj, tree) if jenis_s == "mb" else ""
                    if jenis_s == "mb":
                        diambil = {json.dumps(j, ensure_ascii=False) for j, *_ in isi}
                        for f_l, t_l in kalimat_field_lain(tree, diambil):
                            if field_lain.setdefault(f_l, [0, t_l])[1] != t_l or not field_lain[f_l][0]:
                                field_lain[f_l][0] += 1
                        calon_j = set()
                        if True:
                            for jalur_c, v_c in calon_tree(tree, diambil, True):
                                calon_j.add(json.dumps(jalur_c, ensure_ascii=False))
                                e_c = entri(berkas, "t/" + json.dumps(jalur_c, ensure_ascii=False), v_c, "dialog")
                                e_c["grup"] = f"{nama or 'MonoBehaviour'} ({os.path.basename(rel)})"
                                if kelas_t:
                                    e_c["kelas"] = kelas_t
                                e_c["ai_kunci"] = kunci_tree(kelas_t, tree, jalur_c)
                                tambah_calon(e_c, obj, nama)
                        if SET.get("unity_peta_lengkap", True):
                            catat_tree_aset(isi_aset, berkas, tree, diambil, calon_j, kelas_t or nama)
                    if isi:
                        statistik["I2 Localization" if jenis_s.startswith("i2") else "MonoBehaviour"] += 1
                    for jalur, v, kind, pem in isi:
                        e = entri(berkas, "t/" + json.dumps(jalur, ensure_ascii=False), v, kind)
                        e["grup"] = (f"I2 Localization [{jenis_s[3:]}]" if jenis_s.startswith("i2") else
                                     f"{nama or 'MonoBehaviour'} ({os.path.basename(rel)})")
                        if font_ref and "m_text" in jalur:
                            e["font"] = font_ref
                        if kelas_t:
                            e["kelas"] = kelas_t
                        if jenis_s == "mb":
                            e["ai_kunci"] = kunci_tree(kelas_t, tree, jalur)
                        if jenis_s.startswith("i2"):
                            a_s = _tree_ambil(tree, jalur)          # isi slot tujuan sekarang (dicek saat Inject)
                            if a_s != v:
                                e["asli_slot"] = a_s if isinstance(a_s, str) else ""
                        tambah(e, obj, nama)
        except MemoryError:                            # objek tetap tidak terbaca walau memori sudah dilepas sekali
            kurang_mem = True
            obj = tree = d = raw_b = None
            gc.collect()
            gagal[f"{os.path.basename(rel)}: memori HP tidak cukup untuk membaca isinya; sebagian teks bundle ini "
                  "tidak terambil. Tutup aplikasi lain lalu Ambil teks lagi"] += 1
        if kurang_mem or getattr(env, "terlewat", 0):
            tertunda[0] = None                          # hasil tidak lengkap: tidak disimpan ke cache
    simpan_tertunda()
    pr._tahap = "teks"
    jj["cache"] = n_cache[0]
    if n_cache[0]:
        print(f"  [Info] {n_cache[0]} bundle tidak berubah sejak Ambil teks sebelumnya: hasilnya dipakai ulang (tidak dibuka lagi).")
    if calon_st:
        st_baru, st_info = stringtable_entri(calon_st)
        for berkas, jalur, v, nama, kol, label, sfn, a_s in st_baru:
            e = entri(berkas, "t/" + json.dumps(jalur, ensure_ascii=False), v, "dialog")
            e["grup"] = f"Tabel {kol} [{label}]"
            if nama:
                e["nama_aset"] = nama
            if sfn and not sfn.isdigit():
                e["sf"] = sfn
            if a_s is not None:
                e["asli_slot"] = a_s
            r = aturan_unity_tolak(at, e)
            if r:
                ditolak[r] += 1
            else:
                entries.append(e)
        for k, n in st_info["tabel"].items():
            statistik[f"StringTable [{k}]"] += n
        print("  Unity Localization: bahasa " + ", ".join(f"{k} ({n} baris)" for k, n in sorted(st_info["baris"].items())) +
              f" -> dibaca dari [{st_info['sumber']}]" +
              (f", ditulis ke slot [{st_info['slot']}] (di dalam game pilih bahasa itu; bahasa "
               f"[{st_info['sumber']}] tetap asli)." if st_info["slot"] != st_info["sumber"] else
               " (di dalam game pilih bahasa itu)."))
        if st_info["cadangan"]:
            print(f"  [Info] {st_info['cadangan']} baris kosong di [{st_info['sumber']}] diambil dari bahasa lain.")
        if st_info["slot_minta"] and st_info["slot_minta"] not in st_info["baris"]:
            print(f"  [Info] Slot bahasa [{st_info['slot_minta']}] tidak ada di game ini: terjemahan ditulis ke "
                  f"[{st_info['sumber']}].")
        if st_info["tanpa_slot"]:
            print(f"  [Info] {st_info['tanpa_slot']} tabel tidak punya slot [{st_info['slot_minta']}]: ditulis ke "
                  f"[{st_info['sumber']}].")
    for k, n in statistik.most_common():
        if n:
            print(f"  {k}: {n} objek berisi teks")
    if tanpa_tree:
        print(f"  [Info] {tanpa_tree} MonoBehaviour tanpa typetree (struktur dihapus saat build); "
              f"{tanpa_tree_ok[0]} di antaranya berisi teks yang ditemukan lewat pindai biner "
              "(panjang & padding 4-byte ditulis ulang saat Inject).")
    kode = il2cpp_ekstrak(pr) if pr.unity_info["backend"] == "IL2CPP" and SET.get("unity_teks_kode", True) else []
    kode += mono_ekstrak(pr) + uitk_ekstrak_lepas(pr) + sa_ekstrak(pr) + yaml_ekstrak(pr)
    if kode:
        for e in kode:
            r = aturan_unity_tolak(at, e)
            if r:
                ditolak[r] += 1
            else:
                entries.append(e)
    konteks = aturan_unity_konteks(at, entries)
    if konteks:
        for e in entries:
            if id(e) in konteks:
                ditolak[konteks[id(e)]] += 1
        entries = [e for e in entries if id(e) not in konteks]
    entries, n_letak = saring_letak_biner(entries)
    if n_letak:
        print(f"  [Info] {n_letak} string tanpa nama field dilewati: isinya selalu sama di setiap elemen (kode, bukan teks).")
    calon_ai, calon_kecil = ([e for e in x if not _RE_KELAS_MESIN.fullmatch(e.get("kelas") or "")] for x in (calon_ai, calon_kecil))
    ragu_tabel = [e for e in calon_ai if str(e.get("ai_kunci", "")).startswith(AWAL_TABEL)]
    entries, calon_ai, dinilai = pilah_wadah_lokal(entries, [e for e in calon_ai if not str(e.get("ai_kunci", "")).startswith(AWAL_TABEL)], calon_kecil)
    calon_kecil = None
    if ragu_tabel:
        n_lama = len(entries)
        entries, ragu_tabel = pilihan_antar_tabel(entries, ragu_tabel)
        if len(entries) > n_lama:
            print(f"  Pilihan di tabel skrip: {len(entries) - n_lama} teks pendek dikenali dari perintah yang sama di tabel lain.")
        calon_ai += ragu_tabel
    if dinilai:
        print(f"  Field dinilai dari isinya: {sum(dinilai.values())} teks dari {len(dinilai)} field yang namanya tidak dikenal ("
              + ", ".join(f"{k.split(':', 1)[-1]} {n}" for k, n in sorted(dinilai.items(), key=lambda x: -x[1])[:4]) + (" ..." if len(dinilai) > 4 else "") + ")")
        for k in dinilai:
            field_lain.pop(daun_field(k), None)
    if ai_pilah_on:
        try:
            entries = urut_tabel(unity_ai_pilah(pr, entries, calon_ai))
        except KeyboardInterrupt:
            raise
        except Exception as ex:
            catat_galat_diam()
            print(f"  [AI pilah] dilewati ({ex.__class__.__name__}); hasil memakai aturan lama.")
            for e in entries:
                e.pop("ai_kunci", None)
        for d in getattr(pr, "_ai_pilah_daun", ()):     # field yang sudah diputuskan AI tidak disarankan lagi
            field_lain.pop(d, None)
    lapor_field_lain(field_lain)
    tulis_isi_aset(pr, isi_aset)
    n_peta, st_peta = ringkas_peta(isi_aset)
    if n_peta:
        print(f"  Pembacaan menyeluruh: {n_peta} string berhuruf di MonoBehaviour; diambil {st_peta['diambil']}, "
              f"calon AI {st_peta['calon AI']}, dilewati {st_peta['dilewati']} (alasannya di unity_isi_aset.txt).")
    env = per_node = data_b = data_x = obj = tree = d = raw_b = isi_c = None      # bundle terakhir tidak ikut ditahan selama pemeriksaan di bawah
    gc.collect()
    try:
        cek_integritas_unity(pr, src)
    except Exception as ex:
        catat_galat_diam()
        print(f"  [Info] Pemeriksaan bawaan game dilewati ({ex.__class__.__name__}).")
    try:
        rel_teks = list(dict.fromkeys(e["file"].split("::")[0] for e in entries if "::" in e["file"]
                                      and not e["file"].endswith(("::lit", "::us"))))
        simpan_json(os.path.join(pr.kerja, "uji_kemas_ulang.json"), uji_kemas_ulang_unity(pr, src, rel_teks))
    except Exception as ex:
        catat_galat_diam()
        print(f"  [Info] Uji kemas ulang dilewati ({ex.__class__.__name__}).")
    if ditolak:
        print(f"  aturan_unity.txt: {sum(ditolak.values())} baris tidak diambil ("
              + ", ".join(f"{n}x {a}" for a, n in ditolak.most_common(4)) + ")")
    for alasan, n in [x for x in gagal.most_common() if not x[0].startswith("tidak terbaca UnityPy")][:5]:
        print(f"  [Dilewati] {n} file: {alasan}")
    try:
        unity_cari_tak_terbaca(pr, src)
    except OSError:
        catat_galat_diam()
    lapor_tak_terbaca(pr, bool(entries))
    if tanpa_teks:
        print(f"  [Info] {len(tanpa_teks)} bundle dilewati (tanpa teks: hanya gambar/suara/video/shader/mesh): "
              + ", ".join(os.path.basename(x) for x in tanpa_teks[:3]) + (" ..." if len(tanpa_teks) > 3 else ""))
    jj.update(gagal=dict(gagal), tanpa_teks=list(tanpa_teks), tanpa_tree=tanpa_tree, tanpa_tree_ok=tanpa_tree_ok[0],
              statistik=dict(statistik), field_lain={k: v for k, v in sorted(field_lain.items(), key=lambda x: -x[1][0])[:8]},
              n_kode=len(kode), backend=pr.unity_info.get("backend"), ditolak=sum(ditolak.values()))
    pr._jejak_unity = jj                 # ringkasan per tahap untuk Asisten perbaikan (dibaca asisten_jalankan_ekstrak)
    if fonts_tmp:
        try:
            os.makedirs(pr.kerja, exist_ok=True)
            with open(file_font_tmp(pr), "w", encoding="utf-8") as fh:
                json.dump({"fonts": fonts_tmp}, fh, ensure_ascii=False)
            print(f"  Font TextMeshPro: {len(fonts_tmp)} font dicatat untuk cek huruf saat Inject.")
        except OSError:
            pass
    return entries


# ---------------- IL2CPP: string literal di global-metadata.dat ----------------
IL2CPP_MAGIC = 0xFAB11BAF
IL2CPP_GRUP = "Teks di kode (IL2CPP)"
_RE_LIT_KODE = re.compile(r"^[\w.\-/\\:#$@%&*+=|<>(){}\[\],;]+$")


def il2cpp_cari_metadata(root):
    """-> path global-metadata.dat di bawah root (PC: *_Data/il2cpp_data/Metadata, APK: bin/Data/Managed/Metadata)."""
    for r, ds, fs in os.walk(root):
        if "global-metadata.dat" in fs:
            return os.path.join(r, "global-metadata.dat")
        if r[len(root):].count(os.sep) >= 6:
            ds[:] = []
    return None


# Versi metadata yang tata letaknya dikenal. Header selalu diawali sanity, version, lalu bagian stringLiteral dan
# stringLiteralData. 24 = Unity 2019 (24.0-24.5), 27 = 2020, 29 = 2021-2022, 31 = 2022.3/2023/6000.0,
# 35-39 = 6000.1-6000.3, 104-108 = 6000.5-6000.6.
#   s.d. 31 : bagian = (offset, ukuran), entri = {uint32 panjang; int32 indeks}
#   35-37   : bagian = (offset, ukuran), entri = {int32 indeks}, panjang = selisih ke entri berikutnya, 1 entri penutup
#   38 ke atas: bagian = (offset, ukuran, jumlah), entri sama dengan 35
IL2CPP_VERSI_DIKENAL = {16: "5.3", 19: "5.4", 20: "5.5", 21: "5.6", 22: "2017.1", 23: "2017/2018", 24: "2019",
                        27: "2020", 29: "2021", 31: "2022.3/2023", 35: "6000.1", 38: "6000.3", 39: "6000.3",
                        **{v: "6000.5" if v < 107 else "6000.6" for v in range(104, 109)}}
IL2CPP_TATA_LETAK = {"tabel_offset": 8, "tabel_ukuran": 12, "data_offset": 16, "data_ukuran": 20, "entri": 8}


def _il2cpp_tabel(data):
    """-> (versi, gaya, offset header data, o_tbl, o_dat, n_dat, [(panjang, indeks)])."""
    versi = struct.unpack_from("<i", data, 4)[0]
    if versi not in IL2CPP_VERSI_DIKENAL:
        raise ValueError(f"IL2CPP metadata versi {versi} belum didukung")
    baru = versi >= 38
    hd = 20 if baru else 16
    o_tbl, n_tbl = struct.unpack_from("<II", data, 8)
    o_dat, n_dat = struct.unpack_from("<II", data, hd)
    u = 4 if versi >= 35 else 8
    if n_tbl % u or o_tbl + n_tbl > len(data) or o_dat + n_dat > len(data) or o_tbl < 24 or o_dat < 24:
        raise ValueError(f"tata letak global-metadata.dat versi {versi} tidak cocok (kemungkinan dimodifikasi)")
    if u == 8:
        isi = list(struct.iter_unpack("<II", data[o_tbl:o_tbl + n_tbl]))
    else:
        a = [x[0] for x in struct.iter_unpack("<I", data[o_tbl:o_tbl + n_tbl])]
        if baru and struct.unpack_from("<I", data, 16)[0] != len(a):
            raise ValueError(f"tata letak global-metadata.dat versi {versi} tidak cocok (kemungkinan dimodifikasi)")
        isi = [(b - x, x) for x, b in zip(a, a[1:])]
    if any(ln < 0 or x + ln > n_dat for ln, x in isi):
        raise ValueError(f"tabel string literal tidak cocok dengan datanya (versi {versi})")
    return versi, u, hd, o_tbl, o_dat, n_dat, isi


def il2cpp_literal_baca(data):
    """global-metadata.dat -> (versi, [(indeks, teks)]). ValueError bila bukan metadata IL2CPP yang bisa dibaca
    (mis. dienkripsi game, atau versinya belum didukung). Literal yang bukan UTF-8 sah dilewati."""
    if len(data) < 32 or struct.unpack_from("<I", data, 0)[0] != IL2CPP_MAGIC:
        raise ValueError("global-metadata.dat tidak dikenali (kemungkinan dienkripsi oleh game)")
    versi, _, _, _, o_dat, _, isi = _il2cpp_tabel(data)
    out = []
    for i, (ln, idx) in enumerate(isi):
        try:
            out.append((i, data[o_dat + idx:o_dat + idx + ln].decode("utf-8")))
        except UnicodeDecodeError:
            continue
    return versi, out


def il2cpp_literal_tulis(data, ganti):
    """ganti: {indeks: teks_baru} -> metadata baru. Semua literal ditulis ulang ke blok data baru di ujung file
    (rata 4 byte); offset & ukuran di header serta tabel diperbarui. Bagian lain tidak bergeser."""
    _, u, hd, o_tbl, o_dat, _, isi = _il2cpp_tabel(data)
    out = bytearray(data)
    out += b"\0" * ((-len(out)) % 4)
    mulai = len(out)
    blok = bytearray()
    for i, (ln, idx) in enumerate(isi):
        b = ganti[i].encode("utf-8") if i in ganti else data[o_dat + idx:o_dat + idx + ln]
        if u == 8:
            struct.pack_into("<II", out, o_tbl + 8 * i, len(b), len(blok))
        else:
            struct.pack_into("<I", out, o_tbl + 4 * i, len(blok))
        blok += b
    if u == 4:
        struct.pack_into("<I", out, o_tbl + 4 * len(isi), len(blok))
    out += blok
    out += b"\0" * ((-len(out)) % 4)
    struct.pack_into("<II", out, hd, mulai, len(blok))
    return bytes(out)


# Kata UI umum satu/dua kata yang tetap diambil dari teks di kode (IL2CPP & Mono) walau bukan kalimat.
KATA_UI = set("""
ok yes no cancel back next prev previous close open save load start continue quit exit shop menu settings setting
option options help about credits credit title new delete confirm apply reset default auto skip log history play
stop pause resume retry return name level gold coin coins item items weapon weapons armor armour skill skills magic
hp mp sp exp atk def spd luk agi int str vit dex max min all none easy normal hard sound music voice volume language
english japanese chinese korean indonesian text speed window full fullscreen display battle map enemy enemies player
players boss win lose victory defeat chapter episode stage quest quests mission missions reward rewards buy sell use
equip unequip remove drop data info information status friend friends party member members card cards deck leader on
off male female save point accept decline ok! yes! submit send receive gallery album extra extras bonus achievement
achievements trophy trophies ranking rankings rank score scores time timer best record records new game load game
main menu title screen controls control keyboard gamepad mouse sensitivity graphics quality low medium high ultra
resolution brightness gamma vsync shadow shadows texture textures effects bgm se sfx master voice volume text speed
message speed auto mode skip mode backlog quick save quick load q.save q.load config configuration system profile
account login logout sign in sign out register username password email guest online offline connect disconnect
loading saving saved loaded complete completed clear cleared failed fail success error warning notice ok? sure
equipment inventory bag storage materials material crafting craft upgrade enhance evolve fuse sell all buy all
use all discard sort filter search select deselect select all back to title return to title to title retry stage
next stage previous stage world area zone dungeon floor town village castle forest cave field home base camp
hero heroine character characters chara unit units team teams squad formation lineup partner partners pet pets
attack defend guard escape run flee item use skill use magic use special ultimate burst combo critical miss
damage heal recover revive cure poison sleep stun paralysis burn freeze silence curse blind confuse charm
strength defense speed luck intelligence wisdom vitality agility dexterity charisma stamina mana health energy
level up lv lvl exp up gold up new record clear time play time total time day night morning evening noon today
yesterday tomorrow week month year mon tue wed thu fri sat sun
""".split()) | {"save point", "game over", "skip all", "save all", "load all", "yes/no", "new game", "load game",
                 "main menu", "back to title", "return to title", "quick save", "quick load", "level up",
                 "sign in", "sign out", "select all", "next stage", "play time", "auto mode", "skip mode"}
_RE_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\uff66-\uff9f]")
_KUNCI_INTERNAL = {"playername", "m_name", "m_tagstring", "m_shader", "m_methodname", "m_classname", "unityengine",
                   "system", "untagged", "default", "maincamera", "editoronly"}


def teks_kode_layak(t, kata_pendek=None):
    """Saringan teks yang ditulis di kode game (string literal IL2CPP, heap #US Mono): kalimat atau label untuk
    pemain, bukan kunci, nama file, format, GUID, SQL, versi atau nama variabel. kata_pendek: ambil juga kata UI
    umum satu kata (OK, Cancel, Shop) dari daftar KATA_UI (bawaan SET unity_il2cpp_kata_pendek)."""
    s = t.strip()
    if not s or len(s) > 4000 or "\x00" in s or any(ord(c) < 32 and c not in "\n\r\t" for c in s):
        return False
    if kata_pendek is None:
        kata_pendek = SET.get("unity_il2cpp_kata_pendek", True)
    tanpa_tag = re.sub(tag_sudut(r"/?[A-Za-z][^<>]{0,60}"), " ", s)
    if re.search(r"\.(dll|png|jpe?g|prefab|unity|asset|wav|ogg|mp3|mp4|json|txt|bytes|anim|mat|shader|cs|xml|csv)\b", s, re.I) \
            or re.match(r"(?i)(https?:|file:|[a-z]+://|select |insert |update |delete |create |drop )", s) \
            or re.fullmatch(r"[0-9a-fA-F]{32}|[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", s) \
            or re.fullmatch(r"v?\d+(\.\d+)+[\w.-]*", s) or s.lower() in _KUNCI_INTERNAL \
            or s.startswith(("m_", "UnityEngine", "System.", "Assets/", "Packages/")):
        return False
    if _RE_CJK.search(s):
        return not re.fullmatch(r"[\w./\\:-]+", s) or not re.search(r"[_/\\]", s)
    if re.search(r"[/\\]", s) and " " not in s:
        return False                                             # jalur
    if re.search(r"[;{}]\s*$|=>|&&|\|\||\w\(.*\)\s*;?$|^\w+\s*=[^=]", tanpa_tag) and not re.search(r"[.!?]$", s):
        return False                                             # potongan kode
    sisa = re.sub(r"\{[^{}]*\}|%[-+ 0-9.]*[sdifx]", " ", tanpa_tag)
    kata = re.findall(r"[A-Za-z][A-Za-z'’-]*", sisa)
    if len(kata) >= 2 and re.search(r"\s", sisa.strip()):
        return True
    if len(kata) == 1 and re.fullmatch(r"[\s\u2026.\-~*]*[A-Z][A-Za-z'\u2019\-]*(?:[!?\u2026~]|\.{2,})[\s!?.\u2026~\u2764]*", s) \
            and not teks_kode_pesan_engine(s) \
            and not re.match(r"(?i)\W*(?:error|warning|assert\w*|exception|failed|failure|null|debug|todo|test)\b", s):
        return True                                  # seruan/dialog satu kata: Um..., Kyaa!!, W-wait..., Hiya!
    if not kata_pendek:
        return False
    if 2 <= len(s) <= 16 and s.lower() in KATA_UI:
        return True
    m = re.fullmatch(r"[\s\[(<「『【\-~*•・]*([A-Za-z][A-Za-z/' -]*?)[\s\])>」』】!?.:…\-~*]*", tanpa_tag.strip())
    return bool(m) and m.group(1).strip().lower() in KATA_UI and len(m.group(1).strip()) <= 16


def baca_metadata(path_dat):
    """-> {"versi", "list_literal": [{"index", "offset_di_data", "length", "string"}], "layout_header"}."""
    with open(path_dat, "rb") as f:
        data = il2cpp_buka(f.read(), path_dat)
    versi, lits = il2cpp_literal_baca(data)
    _, _, _, o_tbl, o_dat, _, isi = _il2cpp_tabel(data)
    teks = dict(lits)
    out = []
    for i in sorted(teks):
        ln, idx = isi[i]
        out.append({"index": i, "offset_di_data": idx, "length": ln, "string": teks[i]})
    return {"versi": versi, "unity": IL2CPP_VERSI_DIKENAL.get(versi, "?"), "list_literal": out,
            "layout_header": dict(IL2CPP_TATA_LETAK, tabel=o_tbl, data=o_dat)}


def tulis_metadata(path_dat, mapping, path_baru=None):
    """mapping {index: teks} -> tulis blok literal baru di ujung file, perbarui header & tabel, lalu verifikasi
    literal demi literal. ValueError bila verifikasi gagal (file tidak ditulis). -> path hasil."""
    with open(path_dat, "rb") as f:
        mentah = f.read()
    data = il2cpp_buka(mentah, path_dat)
    _, lits = il2cpp_literal_baca(data)
    baru = il2cpp_literal_tulis(data, mapping)
    _, cek = il2cpp_literal_baca(baru)
    cek = dict(cek)
    salah = [i for i, t in mapping.items() if cek.get(i) != t] + [i for i, t in lits if i not in mapping and cek.get(i) != t]
    if salah:
        raise ValueError(f"verifikasi gagal: {len(salah)} literal tidak cocok")
    with open(path_baru or path_dat, "wb") as f:
        f.write(il2cpp_tutup(baru, path_dat))
    return path_baru or path_dat


def il2cpp_buka(data, path=None):
    return xor_buka(data, path or "", "metadata")


def il2cpp_tutup(data, path=None):
    return xor_tutup(data, path or "")


# ---------- Teks kode IL2CPP/Mono: pesan engine & pustaka vs teks game ----------
# global-metadata.dat menyimpan literal SEMUA assembly (mscorlib, UnityEngine, URP, TMP, UI Toolkit dan kode game)
# dalam satu tabel urut abjad, tanpa keterangan assembly pemakainya. Pesan galat, nama profiler, sintaks USS, format
# tanggal, nama tipe dsb. tidak pernah tampil ke pemain; sebagian dipakai sebagai kunci (", PublicKeyToken=null").
_RE_TAG_GAME = re.compile(r"\[!?[a-z]\*\d+\]|\u25cb\u25cb|\[[a-z]+\d*\]", re.I)        # [!v*0], ○○ (nama pemain)
_RE_DIALOG = re.compile(r"\b(?:I|I'm|I'll|I've|I'd|you|you're|you'll|your|we|we're|we'll|let's|my|me|us)\b"
                        r"|[!?…]\s*$|\n|\u2026", re.I)
_KATA_TEKNIS = (
    r"null|nullable|typeof|method|methods|parameters?|arguments?|buffers?|shaders?|textures?|texture[23]d\w*|"
    r"render(?:er|ing|ers|graph|target|texture)?\w*|mesh(?:es)?|vert(?:ex|ices|exes)|uvs?|passes|culling|cull|"
    r"stencil|atlas|materials?|sprites?|glyphs?|assembl(?:y|ies)|streams?|encoding|encoder|decoder|regex|"
    r"exceptions?|indices|arrays?|generic|enums?|propert(?:y|ies)|interface|attributes?|serializ\w*|deserializ\w*|"
    r"marshal\w*|unmarshal\w*|uri|oid|cert\w*|appdomains?|int16|int32|int64|uint\w*|datetime|timespan|timeout|jni|"
    r"uss|uxml|callbacks?|delegates?|threads?|sockets?|http|xml|json|unity|il2cpp|constructors?|overflow|capacity|"
    r"dictionary|pipeline|urp|hdrp|srp|tmp|toolkit|profiler|gpu|cpu|bytes|pointer|native|managed|runtime|compute|"
    r"kernel|quaternion|matrix|vector[234]?|rect|canvas|gameobject|assets?|bundles?|addressables?|remoting|proxy|"
    r"culture|calendar|utf-?\d+|ascii|unicode|struct|namespace|tokens?|syntax|quantifier|bones?|animator|keywords?|"
    r"variants?|cookies?|probes?|reflection|lightmaps?|shadows?|dispatch\w*|instanc(?:e|es|ing)|batch(?:ing|es)?|"
    r"hdr|ldr|msaa|mip\w*|srgb|sampler\w*|semaphore|mutex|async|enumerat\w*|iterator|comparer|binary|deflate|gzip|"
    r"zlib|crypt\w*|cipher|rsa|aes|sha\d*|md5|x509|asn\.?1|base64|hexadecimal|binder|invoke|invocation|signature|"
    r"vararg|posix|utc|gmt|ticks|blit\w*|gbuffer|dbuffer|decal|lut|luminance|albedo|metallic|frame(?:s|buffer)?|"
    r"fps|xr|vr|oculus|adreno|mali|vulkan|opengl|gles|metal|directx|d3d\d*|wireframe|overdraw|subdivision|bricks?|"
    r"anti-?aliasing|taa|fxaa|smaa|post[- ]?processing|bloom|tonemapping|volume profile|subsystem|descriptor|"
    r"registry|hive|subkey|surrogate|digest|crl|smime|ssl|tls|dns|ip address|triangles|xform\w*|opacity|"
    r"repaint|dirty|scheduled?|coroutine|rebind|raycast|wrapper|mono|blittable|rthandles?|cells?|pass|"
    r"shadowmaps?|cameras?|gizmos|skybox|depth|scrollbar|guid|hashtable|era|tzif|handles?|collection|sequence|"
    r"columns?|rows?|index|virtualization|offscreen|overlay|upscale|vfx|setup|debug|validation|preset|lighting|"
    r"lights?|key usage|encipher\w*|decipher\w*|pkcs|tty|uielements|obsolete|readonly|persistent|module|"
    r"virtual offset|tolerance|blending|transform count|iteration"
)
_RE_KATA_TEKNIS = re.compile(r"\b(?:" + _KATA_TEKNIS + r")\b", re.I)
_RE_KATA_GALAT = re.compile(
    r"\b(?:invalid|failed|failure|errors?|cannot|can't|could not|couldn't|not found|not supported|not allowed|"
    r"incomplete|corrupt(?:ed)?|mismatch(?:ed)?|missing|unable|timed out|timeout|denied|exception|aborted|"
    r"not implemented|required|must|should not|unexpected|expected|illegal|malformed|unrecognized|unterminated|"
    r"insufficient|attempted|attempting|specified|disposed|initialized|registered|ambiguous|assertion|"
    r"unimplemented|is empty|cannot be empty|too large|too short|out of range|was not|does not|is not|are not|"
    r"timed out|canceled|cancelled|denied|corrupt(?:ed)?|overrun|exceeded|unknown|incompatible|unsupported)\b",
    re.I)


def _kalimat_format(st):
    """"Day {0}: {1} visitors came.": kalimat game berisi {0}, bukan pesan galat engine berformat."""
    if re.search(r"!\s*$", st):
        return True
    kata = re.findall(r"[^\W\d_]{2,}", re.sub(r"\{[^{}]*\}", " ", st))
    return bool(re.match(r"[A-Z{]", st) and re.search(r"[.?\u2026]\s*$", st) and len(kata) >= 3 and "'{" not in st and '"{' not in st
                and not _RE_KATA_GALAT.search(st))


def teks_kode_pesan_engine(t):
    """Literal kode (IL2CPP/Mono) yang pesan engine/pustaka, bukan teks game -> alasan, atau None."""
    s = t or ""
    st = s.strip()
    if not st:
        return None
    if _RE_TAG_GAME.search(s):
        return None                                                     # tag variabel game: teks game
    teknis = _RE_KATA_TEKNIS.search(st)
    dialog = _RE_DIALOG.search(st)
    if re.search(r"\{\d+(?::[^}]*)?\}|%[-+ 0-9.]*[sdifx]\b", s) and (teknis or not _kalimat_format(st)):
        return "format pesan engine ({0})"
    if re.match(r"[\s'\"`(\[\]),.;:\-=|<]", s) and not re.match(r"\s*(?:\.{2,}|\u2026)", s):
        return "potongan pesan engine"
    if re.match(r"[a-z]", st) and not dialog:
        return "pesan engine (huruf kecil)"
    if re.search(r"['\"`(=|\t]\s*$|\t", s) or re.search(r"\s\|\s", s):
        return "potongan/sintaks engine"
    if re.search(r"\b\w+(?:\.|::)[A-Za-z]\w*\(|\b[a-z]+[A-Z]\w*\b|\b[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*\b|\w_\w|"
                 r"\w/\w|\\\\|\w=\s*$|^[A-Z]+ [A-Z]+$", st):
        return "nama tipe/variabel engine"
    if teknis:
        return "istilah teknis engine (" + teknis.group(0) + ")"
    if _RE_KATA_GALAT.search(st) and not (dialog and re.search(r"[!?…]|\n", st)):
        return "pesan galat engine"
    if re.fullmatch(r"[dhmsyMHtfgzK':.,/ \-]+", st) and len(re.findall(r"dd|MM|yy|HH|hh|mm|ss|tt", st)) >= 2:
        return "format tanggal"
    return None


def il2cpp_teks_layak(t):
    """Literal yang tampak sebagai kalimat/label untuk pemain (bukan kunci, nama file, format, atau kode)."""
    return teks_kode_layak(t)


# Literal pustaka bawaan (mscorlib, UnityEngine, TextMeshPro, Input System, URP) yang lolos saringan teks padahal ada di
# setiap game IL2CPP. Diambil dari dua proyek kosong Unity 2019-6000; disimpan sebagai CRC32 terurut (zlib + base85).
_LITERAL_PUSTAKA = """
c-jH92ut_%Zyo>;vX%kg>ZJkm`Y{4I6j%aOsJsG|RLcUN(WnFP+xG({lKcZYE;Iz1fvW|4>+A()!o3G_!1xE6w2KI3T+awo%KZpr+8YT>;d}|C
aEA$HcX|qEvIq;cx;qO_4U-IuW{M46T)_<u=j06(Yzz*PMI#P5PR|bZZ6gmMCMXZhf%XrcO280G<VX=LZ-^0u9M%z%lS>n0fT0s$)T|Ts`P&m;
1Wpthi&YgUoqiP@67Us@ue}!58W|UiODY%oi)k0`*83M=!Y~*IS2!4If|VGExnvo@f_@n#O{N)QJHHwBHHR8v6TKS{Bv>4MNQoTeMdlo-0_z;h
K$stRhr%Cz2L&LTaU38`UM3)j2NWTkfbt=@wL~J<6=ottM6DvNFvuclBu^ulD|I6u549r+Ex9AN#m^(1pX(zrgsCKxRO2LfgcT;zZ7C)nusbHR
_<JVp!T2Z0ETkyqniDB0gnKC(or)<09H}W9tNAGqB7`dT!6hp|d6_GOiQ+7w<R>lKe0wd1UW_h^W#BIUnH(@qHdrv8J$5jN?|Lvd-=Hui;^QzE
ZC)`27SS=rEx$6W0?abB!e%pPUGy_f&<Zp#D?2nj<rXzm(JwWrNpv-Ct@1Tsp++{IJO?-K?nO7<a*a1O9_BZud~7&%ww*X+w6r-|^lm!XRoFV2
J*Yc)kaIk(sGB^*!}UC?_*^}%Z;U+<!<0R-dA>cWI72_-v|K;tgML8VYK=g2hMPcxOyxjh7E(b)g*`$*$Q?sq@Q6e6Jd{I6s?kHtgX}}ex=TdX
m6k-Ea7sn>hKNPA#SKP@IW9)X282dvsT)Uy4<$$eKnY2nUsg#6c(X}2Di2DTU@%JTyHiV+jbTg1O1n()!SqZBB~nc*^l(iHJ9SOv<atfG_W@31
e=JV=q^M2;KX*^~*yvD+fILw|z`9W^Ysyh*(q2;e9c5Ciuvb$yi1t(aEBsRd33pUN)`C=|trAt@dRJAfIImWQ^wd@t{tH)7BOF(`ZwFXFcfeS6
NcC7I`+-?m`S)3zuSr{zZ;xB(oSs{FE>2u+^uk=XTM%9JiV|LziH2UqZ?j&DdbnPO7%N|xpe<j8i8^1JQ%zqdfsS7@j>%sgH6UWmbuD6PS*&6f
2pwbrXjo(~T~TEn&~9Z$)QDv;WoTwa5R_)r4hCoNnuKRFAFyYVsVr!*c0y@Bc<gBxi1}&L)d^~ARwZhkvL|c=ySZ#&1%Pb;y=87LvgvN=ne=W`
p%HL2xAAboS37bHv8-|*AG&izfY@^h;jeUN>+p2vA})2yOh9!M4svz&seyGM++=p=Mm~3Cr(t(`edu>4aSV9l2>^Ks=VN&&RD*fhKb(2Zr|Wsc
;sSc10d{)SJ{Wr~mv?*bRbG9DO9p;}a2kF&Zg+l|g0p_??>v9=Y{-8?L*jps*wKK7j4Oc`WuSrA@$rE)xjlmU34DV%Z?%KOL$`z2+17;Yu^@+;
T{nn55VnZk8LNp)k!p>(9nX!RQu>YLL;#Or=W&m5DPoYgdRdWgQr?k~4kD7SY(|o}*UXZ7)C`lca1xUnuVs^F!Htv4YQB?}C^wXUZMc-&BZHMi
a2=My)}oduxw4iskR6x2fUuVZk1d$I0A85SlZu$m$26HRTQ-@FPdS-M848<=TQ-|@_k5d2MwFZR2)UavEy0_$`RAKz4KkdknwXs0rl*`RUMZaf
%SN3MNW7i-YV@5q4hNn<d&r(sf3=@3=DnbE?j)hvg!iHO75$;;>M^1)PsO5}n(v}hWACE^za69wLs6tl8oZ>lRoJ9yWILst-AASUbp53c3uLCp
*}ta!O&+JFB_pSu6gH=_fXAl~|LLdd;0CCiZ562Ty)&qTCS0igubZensbi@naz(1D8e6LHn0>0m7!<3WNpPzn2b-$_lX|Ri$E&Q#AQi1{+sLlB
|L(4OoCL33Mq{t-HWRRM#zwHA3VW~;!=11PPmi%lcRaJlJy^4id|k5weyg)xY233=@ffs(1Us~DqG`0&RVcMV*Fv^AFcG(LB|x}L3IVz1OjWtb
{s6ij0U^3LrZu|MqJ6r{R;jv+3FNwcS!KH=;IX^BdvUx19@V^$$>F@TkN>>iHWa<FGE%*sBOboL3TnQx;FG@Yf~>wEiYdS2-TS}6IH17I`N6=}
Y~;Yau;{=7<CDQ+)_TH+X8poHOKihmA;!aiqpie*+vmhPRA$9r)N92o=`_au1FFVQ*7C*xe*MP96z0d^|N6%>(KX0~=0nH|MTp1&%#6r=#zM&_
?N7?lDRj!ZK9b5ndC|(#COgZg1&zxbg$T?%`%lblcP7mN$Uw~rZv4$KDk9F-;zG`oF_zA@{A|z180yb%d^^yt>u}KeWPH%ibk5LBYx>acqvX-h
3=Y!Rl@Zbk?LgB1gt5{G#=X)#)$!6wDkjr<SSr*gPg2yOAP?21f5O$$$`IC$VK&x{r#sf&@E_XsRzcbpTwU5q{%_h45(3-%62;qg@&Mhfl{ek8
#(LdwZ|&XI5&+(_rp(^)ucF_}Q{dkm_*3BNM{eL3W3S+XzsTV1Z`$C8d}-mniM8Q1+qU6u)X?GPQ;y>BPNU+2*|+09jQ-<6zd_}Y30vm*V%g@d
zI^8r1)=A3Bs1t523_c=Sc&LU3wh~U;-u;3@&D?|FKg?<oq_COI|1z*-5c$s?<DPPsi5uR3@`5BY&h<}nb_`MrW^5S?4$9$3@-8sa-i}(nc4F4
{!#NP{1Nnx*SGX*S>E)Q*njnhnws_W9x(P~&DZt-{Z{uRp11chJS_Rp{%rXTn0fi1www7g_p<qgOBDJVM`Zi{#%TMB|GE2Vq6__dhCclbl2ZLV
D$e~l(GmW$oh<%*U6%g7G0Fajk4gWl%T@oS0)hXlAhG`wVo}@
"""
_literal_pustaka = [None]


def il2cpp_nama_objek(t):
    """"Enemy Spawner Root": frasa Tiap Kata Kapital >= 3 kata tanpa tanda baca di literal kode hampir selalu nama objek/animasi
    (GameObject.Find, Animator.Play). Diterjemahkan = game rusak. Label menu ("Return To Title") tetap diambil."""
    k = re.findall(r"[^\W\d_]+(?:['\u2019][^\W\d_]+)?", t)
    return len(k) >= 3 and t.isascii() and not re.search(r"[^\w\s\-()]", t) and all(x[:1].isupper() for x in k) and \
        not all(x.lower() in KATA_UI or x.lower() in _KATA_TUGAS for x in k)


def il2cpp_literal_pustaka(t):
    """True bila teks ini literal bawaan engine/pustaka (bukan tulisan pembuat game)."""
    if "\x7f" in t or "\ufffe" in t:                              # tabel rentang huruf TextMeshPro
        return True
    if _literal_pustaka[0] is None:
        import base64
        b = zlib.decompress(base64.b85decode("".join(_LITERAL_PUSTAKA.split())))
        _literal_pustaka[0] = frozenset(struct.unpack(f"<{len(b) // 4}I", b))
    return zlib.crc32(t.encode("utf-8", "replace")) in _literal_pustaka[0]


def il2cpp_ekstrak(pr):
    """-> entri dari string literal global-metadata.dat (salinan asli bila ada)."""
    meta = il2cpp_cari_metadata(pr.root)
    if not meta:
        return []
    asli = pr._dest(meta)
    try:
        with open(asli if os.path.exists(asli) else meta, "rb") as f:
            versi, lits = il2cpp_literal_baca(xor_buka(f.read(), meta, "metadata", pr))
    except (OSError, ValueError) as ex:
        print(f"  [Info] Teks di kode IL2CPP tidak diambil: {ex}.")
        return []
    rel = os.path.relpath(meta, pr.root).replace(os.sep, "/")
    out, n_kode = [], 0
    asli_kode = literal_kode_asli(lits) if "kata_kode" in baca_aturan_unity(pr)["kategori"] else ()
    for i, t in lits:
        if i in asli_kode:
            n_kode += 1 if il2cpp_teks_layak(t) and not il2cpp_literal_pustaka(t) else 0
            continue
        if il2cpp_teks_layak(t) and not il2cpp_nama_objek(t) and not il2cpp_literal_pustaka(t):
            e = entri(f"{rel}::lit", f"s/{i}", t, "dialog")
            e["grup"] = IL2CPP_GRUP
            out.append(e)
    if n_kode:
        print(f"  Game ini sudah ditambal bahasa lain: {n_kode} kata asli di kode (mis. nama menu internal) tidak diambil "
              "karena dipakai kode game.")
    print(f"  Teks di kode (IL2CPP, metadata v{versi}): {len(out)} kalimat dari {len(lits)} string literal. "
          f"String yang dipakai game sebagai kunci bisa ikut terambil; bila game berubah perilaku, "
          f"lepas bagian '{IL2CPP_GRUP}' dari Inject.")
    return out


def il2cpp_inject(pr, entries, lap):
    """Suntik entri 's/<indeks>' ke global-metadata.dat. -> jumlah file yang diubah (0/1)."""
    meta = il2cpp_cari_metadata(pr.root)
    ganti, daftar = {}, []
    for e in entries:
        tl = terjemahan_valid(e, KODE_UNITY, lap)
        if tl is None:
            continue
        if not meta:
            lap.lewati(e, "global-metadata.dat tidak ada lagi")
            continue
        daftar.append((e, tl))
    if not daftar:
        return 0
    pr.cadangkan(meta)
    asli = pr._dest(meta)
    with open(asli if os.path.exists(asli) else meta, "rb") as f:
        data = xor_buka(f.read(), meta, "metadata", pr)
    try:
        _, lits = il2cpp_literal_baca(data)
    except ValueError as ex:
        for e, _ in daftar:
            lap.lewati(e, f"global-metadata.dat: {ex}")
        return 0
    lit = dict(lits)
    asli_kode = literal_kode_asli(lits) if "kata_kode" in baca_aturan_unity(pr)["kategori"] else ()
    for e, tl in daftar:
        i = int(e["path"][2:])
        if i in asli_kode and e.get("pemakai") != "tampil" and lit.get(i) == e["original"]:
            lap.lewati(e, "kata_kode: string asli di kode game yang sudah ditambal, dipakai sebagai nama -> asli dipakai")
            continue
        if lit.get(i) != e["original"]:
            lap.lewati(e, "isi global-metadata.dat berubah (ekstrak ulang)")
            continue
        ganti[i] = tepi_asli(e["original"], tl)
    if not ganti:
        return 0
    baru = il2cpp_literal_tulis(data, ganti)
    _, cek = il2cpp_literal_baca(baru)                # verifikasi: semua literal terbaca, yang diganti sama persis
    cek = dict(cek)
    salah = [i for i, t in ganti.items() if cek.get(i) != t] + \
            [i for i, t in lits if i not in ganti and cek.get(i) != t]
    if salah:
        for e, _ in daftar:
            lap.lewati(e, f"global-metadata.dat: verifikasi gagal ({len(salah)} literal tidak cocok) -> asli dipakai")
        return 0
    with open(meta, "wb") as f:
        f.write(xor_tutup(baru, meta, pr))
    lap.dipakai += len(ganti)
    return 1


def _crc_nol(data, unicode_=False):
    """Ganti angka m_Crc di katalog Addressables jadi 0 (panjang byte tetap sama, jadi offset di
    m_EntryDataString/m_BucketDataString/m_KeyDataString tetap benar)."""
    if unicode_:
        pola = re.compile(rb'"\x00m\x00_\x00C\x00r\x00c\x00"\x00:\x00((?:[0-9]\x00)+)')
        return pola.sub(lambda m: m.group(0)[:-len(m.group(1))] + b"0\x00" + b" \x00" * (len(m.group(1)) // 2 - 1), data)
    pola = re.compile(rb'"m_Crc":([0-9]+)')
    return pola.sub(lambda m: b'"m_Crc":0' + b" " * (len(m.group(1)) - 1), data)


def _crc_tersisa(data):
    return bool(re.search(rb'"m_Crc":[1-9]', data) or re.search(rb'"\x00m\x00_\x00C\x00r\x00c\x00"\x00:\x00[1-9]\x00', data))


def _bundle_katalog(pr, folder):
    """Bundle di folder katalog (dan subfoldernya) -> [(calon_nama_bytes, ukuran_asli)]."""
    out = []
    for r, _, fs in os.walk(folder):
        for f in fs:
            if not f.lower().endswith(".bundle"):
                continue
            p = os.path.join(r, f)
            asli = pr._dest(p)
            try:
                uk = os.path.getsize(asli if os.path.exists(asli) else p)
            except OSError:
                continue
            dasar = f[:-7]
            calon = {f, dasar, re.sub(r"_[0-9a-f]{32}$", "", dasar)}
            out.append(({c.encode("utf-8") for c in calon if c}, uk))
    return out


def crc_katalog_bin_nol(data, bundle, kena=None):
    """Katalog biner Addressables 2.x (catalog.bin): data AssetBundleRequestOptions disimpan sebagai rangkaian u32
    [hash][nama_bundle][crc][ukuran][umum]. Sebuah crc hanya dinolkan bila u32 sesudahnya sama dengan ukuran asli
    sebuah bundle dan u32 sebelumnya menunjuk ke nama bundle itu di dalam katalog. Rekaman tidak selalu rata 4 byte
    (string di depannya bisa berapa pun panjangnya). kena: set yang diisi nomor bundle yang rekamannya ditemukan.
    -> (data_baru, jumlah)."""
    d = bytearray(data)
    n_d, n = len(d), 0
    for no, (calon, uk) in enumerate(bundle):
        kunci = struct.pack("<I", uk)
        i = d.find(kunci, 8)
        while i != -1:
            ptr = struct.unpack_from("<I", d, i - 8)[0] & 0x3FFFFFFF          # 2 bit teratas = tanda jenis string
            if 0 < ptr < n_d and any(bytes(d[ptr + g:ptr + g + len(c)]) == c for c in calon for g in (0, 4)):
                if kena is not None:
                    kena.add(no)
                if struct.unpack_from("<I", d, i - 4)[0]:
                    struct.pack_into("<I", d, i - 4, 0)
                    n += 1
            i = d.find(kunci, i + 1)
    return bytes(d), n


def crc_katalog_bin_nilai(data, crc):
    """Cara kedua, untuk bundle yang ukuran atau namanya di katalog berbeda dari berkasnya (mis. sudah diganti pembuat patch,
    atau nama di katalog berupa hash lain): cari ANGKA crc isi aslinya. Hanya dinolkan bila u32 sebelumnya menunjuk ke
    dalam katalog dan u32 sesudahnya masuk akal sebagai ukuran. -> (data_baru, jumlah)."""
    d, n, n_d = bytearray(data), 0, len(data)
    if not crc:
        return data, 0
    kunci = struct.pack("<I", crc)
    i = d.find(kunci, 4)
    while i != -1 and i + 8 <= n_d:
        ptr = struct.unpack_from("<I", d, i - 4)[0] & 0x3FFFFFFF
        if 0 < ptr < n_d and 200 <= struct.unpack_from("<I", d, i + 4)[0] < 2 ** 31:
            struct.pack_into("<I", d, i, 0)
            n += 1
        i = d.find(kunci, i + 4)
    if not n and crc > 0xFFFF and data.count(kunci) == 1:          # susunan katalog lain, tetapi angkanya khas dan hanya satu
        return data.replace(kunci, b"\0" * 4), 1
    return bytes(d), n


def _perbarui_hash(pr, path_kat, lama, baru):
    """catalog.hash berisi MD5 katalog: diperbarui hanya bila isinya memang MD5 katalog lama."""
    ph = os.path.splitext(path_kat)[0] + ".hash"
    if not os.path.exists(ph):
        return
    try:
        with open(pr.cadangkan(ph), encoding="utf-8", errors="replace") as fh:
            isi = fh.read().strip().lower()
    except OSError:
        return
    if isi == hashlib.md5(lama).hexdigest():
        with open(ph, "w", encoding="utf-8") as fh:
            fh.write(hashlib.md5(baru).hexdigest())
    else:
        print(f"  [Info] {os.path.basename(ph)} tidak berisi MD5 katalog; dibiarkan.")


def ufs_crc_aliran(path):
    """CRC-32 isi bundle UnityFS yang belum terkompres (seluruh aliran blok setelah dibuka), dihitung blok per
    blok supaya bundle ratusan MB tidak dimuat utuh ke memori. -> int, atau None bila bukan UnityFS biasa."""
    try:
        ub = UfsBundle(path)
    except (ValueError, OSError, struct.error):
        return None
    crc = 0
    with open(path, "rb") as fh:
        for u, c, f, pos, _ in ub.blok:
            fh.seek(pos)
            crc = zlib.crc32(_dekompres_unity(fh.read(c), f & 0x3F, u), crc)
    return crc & 0xFFFFFFFF


_RE_CRC_MANIFEST = re.compile(r"^(CRC:[ \t]*)(\d+)[ \t]*\r?$", re.M)
_UFS_TAMBAHAN = {}          # bundle hasil Inject hemat memori -> posisi awal data tambahan (tanpa kompresi) di akhir file
UFS_CRC_PENUH_MAKS = 64 * 2 ** 20


def _crc_ekor(path, mulai, crc):
    with open(path, "rb") as fh:
        fh.seek(mulai)
        while True:
            b = fh.read(8 << 20)
            if not b:
                break
            crc = zlib.crc32(b, crc)
    return crc & 0xFFFFFFFF


def unity_perbarui_crc_manifest(pr, berkas):
    """Bundle yang diubah dan punya <bundle>.manifest (berkas teks hasil build Unity berisi 'CRC: n'): game yang
    memuat bundle dengan CRC dari berkas itu menolak bundle hasil Inject, lalu macet di layar memuat.
    CRC Unity dihitung dari isi bundle yang sudah dibuka (seluruh aliran blok). Inject hemat memori tidak mengubah
    blok asli dan hanya menambah blok tanpa kompresi di akhir, jadi CRC baru = CRC asli dilanjutkan dengan data
    tambahan itu (tanpa membuka ratusan MB lagi). Bundle kecil dihitung penuh, dan hanya ditulis bila CRC bundle
    ASLI terbukti sama dengan angka di manifest. -> jumlah manifest diperbarui."""
    if not SET.get("unity_crc_manifest", True):
        return 0
    n = 0
    for p in dict.fromkeys(berkas):
        m = p + ".manifest"
        if not os.path.isfile(m):
            continue
        try:
            with open(pr.cadangkan(m), encoding="utf-8", errors="strict", newline="") as fh:
                teks = fh.read()
        except (OSError, UnicodeDecodeError):
            continue
        cocok = _RE_CRC_MANIFEST.search(teks)
        if not cocok:
            continue
        nama = os.path.basename(p)
        crc_tulis = int(cocok.group(2))
        if p in _UFS_TAMBAHAN:
            crc_baru = _crc_ekor(p, _UFS_TAMBAHAN[p], crc_tulis)
        else:
            asli = pr.cadangkan(p)
            if max(os.path.getsize(asli), os.path.getsize(p)) > UFS_CRC_PENUH_MAKS:
                continue
            if ufs_crc_aliran(asli) != crc_tulis:
                print(f"  [Info] {nama}.manifest: CRC di manifest tidak cocok dengan bundle aslinya; dibiarkan.")
                continue
            crc_baru = ufs_crc_aliran(p)
            if crc_baru is None:
                continue
        baru = teks[:cocok.start(2)] + str(crc_baru) + teks[cocok.end(2):]
        if baru != teks:
            sementara = m + ".ngerti_tmp"
            with open(sementara, "w", encoding="utf-8", newline="") as fh:
                fh.write(baru)
            os.replace(sementara, m)
        n += 1
        print(f"  {nama}.manifest: CRC bundle diperbarui (game yang mengecek CRC tetap bisa memuat bundle ini).")
    return n


def ganti_ukuran_biner(raw, pasangan):
    """Ganti angka ukuran lama -> baru di data biner (int64 lalu int32, little-endian, rata 4 byte). -> (data, n)."""
    b, n = bytearray(raw), 0
    for lama, baru in pasangan:
        pola = [(struct.pack("<q", lama), struct.pack("<q", baru))]
        if lama < 2 ** 31 and baru < 2 ** 31:
            pola.append((struct.pack("<i", lama), struct.pack("<i", baru)))
        for cari, isi in pola:
            i = b.find(cari)
            while i >= 0:
                if i % 4 == 0:
                    b[i:i + len(isi)] = isi
                    n += 1
                i = b.find(cari, i + 1)
    return bytes(b), n


def hitung_movz_movk(data, nilai, akhir=True):
    """Jumlah pasangan instruksi ARM64 MOVZ/MOVK (register X atau W) yang membentuk `nilai` 32 bit di `data`.
    Bila akhir=False, cocokan di 32 byte terakhir tidak dihitung (dibaca lagi di potongan berikutnya)."""
    if nilai >> 32:
        return 0
    lo, hi = nilai & 0xFFFF, (nilai >> 16) & 0xFFFF
    batas = len(data) if akhir else len(data) - 32
    n = 0
    for movz, movk in ((0xD2800000, 0xF2A00000), (0x52800000, 0x72A00000)):
        for rd in range(31):
            cari = struct.pack("<I", movz | (lo << 5) | rd)
            k = struct.pack("<I", movk | (hi << 5) | rd)
            i = data.find(cari)
            while 0 <= i < batas:
                if i % 4 == 0 and k in data[max(0, i - 16):i + 24]:
                    n += 1
                i = data.find(cari, i + 1)
    return n


def _hitung_movz_movk(path_zip, nama, nilai):
    """Laporan saja: angka ukuran yang tertanam di kode game (.so di dalam APK) tidak diubah."""
    n, sisa = 0, b""
    with zipfile.ZipFile(path_zip) as z, z.open(nama) as fh:
        while True:
            blok = fh.read(8 << 20)
            data = sisa + blok
            n += hitung_movz_movk(data, nilai, akhir=not blok)
            if not blok:
                break
            sisa = data[-32:]
    return n


UKURAN_KHAS = 2 ** 20


def unity_sesuaikan_ukuran(pr, src, peta, ukuran, dilewati=()):
    """Bundle yang ukurannya berubah: sebagian game menyalin bundle dari APK lalu membandingkan hasil salinannya dengan
    ukuran aslinya (mis. 'Content unpack was incomplete') dan macet di layar memuat. Angka ukuran asli dicari di
    data game (MonoBehaviour di file aset kecil, berkas teks) dan diganti dengan ukuran baru. Kode game
    (global-metadata.dat, libil2cpp.so) hanya diperiksa untuk laporan. -> jumlah angka yang diganti."""
    if not ukuran or not SET.get("unity_sesuaikan_ukuran", True):
        return 0
    # angka kecil (mis. 5061) juga kebetulan ada di tabel huruf font, koordinat, dan data lain: menggantinya merusak
    # aset yang tidak ada hubungannya. Hanya ukuran yang cukup khas yang dicari.
    pasangan = [(lama, baru) for _, lama, baru in ukuran if lama >= UKURAN_KHAS]
    for nama, lama, baru in ukuran:
        print(f"  {nama}: ukuran berubah {lama:,} -> {baru:,} byte.".replace(",", "."))
    if not pasangan:
        return 0
    n_data, n_teks = 0, 0
    U = unitypy() if peta else None
    for rel, bagian in peta.items():
        if any(p in dilewati for p in bagian):
            continue
        try:
            if sum(os.path.getsize(p) for p in bagian) > 64 * 2 ** 20:
                continue
            data = xor_buka(_gabung(bagian), os.path.join(pr.root, rel), "bundle", pr)
            env = U.load(data)
            ubah = {}
            for obj in env.objects:
                if getattr(obj.type, "name", "") != "MonoBehaviour":
                    continue
                raw = obj.get_raw_data()
                baru_raw, k = ganti_ukuran_biner(raw, pasangan)
                if k:
                    obj.set_raw_data(baru_raw)
                    ubah[(nama_sf(obj), obj.path_id)] = (baru_raw, k)
            if not ubah:
                continue
            simpan = _simpan_env(env)
            cek = {(nama_sf(o), o.path_id): o.get_raw_data() for o in U.load(simpan).objects}
            if any(cek.get(kk) != v[0] for kk, v in ubah.items()):
                print(f"  [!] {rel}: angka ukuran bundle tidak bisa diganti (verifikasi gagal); dibiarkan.")
                continue
            for p in bagian:
                pr.cadangkan(p)
            simpan = xor_tutup(simpan, os.path.join(pr.root, rel), pr)
            for p in _tulis_bagian(bagian, simpan):
                if p not in bagian:
                    pr.catat_baru(p)
            k = sum(v[1] for v in ubah.values())
            n_data += k
            print(f"  {rel}: {k} angka ukuran bundle di data game diperbarui.")
        except Exception as ex:
            catat_galat_diam()
            print(f"  [Info] {rel}: pemeriksaan angka ukuran dilewati ({ex.__class__.__name__}).")
    for r, _, fs in os.walk(pr.root):
        for f in fs:
            if not f.lower().endswith((".json", ".txt", ".xml", ".cfg", ".ini", ".yaml", ".yml", ".csv")):
                continue
            pf = os.path.join(r, f)
            try:
                if os.path.getsize(pf) > 2 ** 20:
                    continue
                with open(pf, "rb") as fh:
                    isi = fh.read()
                isi2 = isi
                for lama, baru in pasangan:
                    isi2 = re.sub(rb"(?<![0-9])%d(?![0-9])" % lama, str(baru).encode(), isi2)
                if isi2 != isi and f != APK_INFO:
                    with open(pr.cadangkan(pf), "rb") as fh:
                        if fh.read() != isi:
                            continue                  # berkas sudah diubah hal lain; jangan ditimpa
                    with open(pf, "wb") as fh:
                        fh.write(isi2)
                    n_teks += 1
                    print(f"  {os.path.relpath(pf, pr.root)}: angka ukuran bundle diperbarui.")
            except OSError:
                continue
    if n_data or n_teks:
        return n_data + n_teks
    lapor = []
    for r, _, fs in os.walk(pr.root):
        if "global-metadata.dat" in fs:
            try:
                with open(os.path.join(r, "global-metadata.dat"), "rb") as fh:
                    meta = fh.read()
                k = sum(meta.count(struct.pack("<q", lama)) + meta.count(str(lama).encode()) for lama, _ in pasangan)
                lapor.append(f"global-metadata.dat {k}x")
            except OSError:
                pass
            break
    try:
        info = baca_json(os.path.join(pr.folder, APK_INFO)) if os.path.exists(os.path.join(pr.folder, APK_INFO)) else None
        apk = info.get("apk") if info else None
        if apk and os.path.exists(apk) and zipfile.is_zipfile(apk):
            with zipfile.ZipFile(apk) as z:
                so = sorted((n for n in z.namelist() if n.endswith("/libil2cpp.so")), key=lambda n: "arm64" not in n)
            if so:
                k = sum(_hitung_movz_movk(apk, so[0], lama) for lama, _ in pasangan)
                lapor.append(f"kode game (libil2cpp.so) {k}x")
    except Exception as ex:
        catat_galat_diam()
        lapor.append(f"kode game tidak terbaca ({ex.__class__.__name__})")
    print("  [!] Angka ukuran asli bundle tidak ditemukan di data game" + (f" (diperiksa: {', '.join(lapor)})" if lapor else "")
          + ". Bila game macet di layar memuat, game itu memeriksa ukuran bundle di kodenya sendiri.")
    return 0


def unity_matikan_crc(pr, bundle_diubah):
    """Bundle Addressables yang diubah gagal dimuat bila katalog mengecek CRC -> CRC di semua katalog dinolkan
    (catalog*.json termasuk varian & katalog rujukan di StreamingAssets/aa, dan catalog*.bin Addressables 2.x).
    Setiap katalog diverifikasi ulang setelah ditulis; bila gagal, katalog asli dipakai lagi."""
    if not bundle_diubah or not SET.get("unity_addressables_crc", True):
        return
    import base64
    n, n_bin, gagal_bin, crc_asli = 0, 0, [], {}
    berubah = {os.path.basename(p): a for p, a in berkas_diubah(pr, (".bundle",))}
    for r, _, fs in os.walk(pr.root):
        for f in sorted(fs):
            low = f.lower()
            if not re.fullmatch(r"catalog.*\.(json|bin)", low):
                continue
            p = os.path.join(r, f)
            with open(pr.cadangkan(p), "rb") as fh:
                lama = fh.read()
            if low.endswith(".json"):
                try:
                    kat = json.loads(lama.decode("utf-8-sig"))
                    ex = kat.get("m_ExtraDataString") if isinstance(kat, dict) else None
                    raw = base64.b64decode(ex) if ex else b""
                except (ValueError, UnicodeDecodeError):
                    continue
                kat_baru = dict(kat)
                if raw:
                    raw2 = _crc_nol(_crc_nol(raw), True)
                    kat_baru["m_ExtraDataString"] = base64.b64encode(raw2).decode("ascii")
                teks = json.dumps(kat_baru, ensure_ascii=False, separators=(",", ":"))
                teks = _crc_nol(teks.encode("utf-8")).decode("utf-8")          # m_Crc langsung di JSON (2.x)
                if teks.encode("utf-8") == lama or kat_baru == kat and not _crc_tersisa(lama):
                    continue
                cek = json.loads(teks)
                raw_cek = base64.b64decode(cek.get("m_ExtraDataString") or "")
                sah = (len(raw_cek) == len(raw) and not _crc_tersisa(raw_cek) and not _crc_tersisa(teks.encode())
                       and all(cek.get(k) == kat.get(k) for k in ("m_BucketDataString", "m_KeyDataString",
                                                                  "m_EntryDataString", "m_InternalIds")))
                if not sah:
                    print(f"  [!] {f}: verifikasi katalog gagal, katalog asli dipakai.")
                    continue
                baru = teks.encode("utf-8")
                with open(p, "wb") as fh:
                    fh.write(baru)
                _perbarui_hash(pr, p, lama, baru)
                n += 1
            else:
                daftar, kena = _bundle_katalog(pr, r), set()
                baru, k = crc_katalog_bin_nol(lama, daftar, kena)
                sudah = {c for no in kena for c in daftar[no][0]}
                for nm, asli in berubah.items():
                    if nm.encode("utf-8") in sudah:
                        continue
                    if nm not in crc_asli:
                        try:
                            crc_asli[nm] = ufs_crc_aliran(asli)
                        except Exception:                          # bundle terkunci / kompresi tak dikenal
                            catat_galat_diam()
                            crc_asli[nm] = 0
                    baru, k2 = crc_katalog_bin_nilai(baru, crc_asli[nm])
                    k += k2
                for c in (aturan_aman(pr).get("crc_katalog") or {}).values():      # angka yang disebut log game
                    baru, k2 = crc_katalog_bin_nilai(baru, c)
                    k += k2
                if not k:
                    gagal_bin.append(f)
                    continue
                if len(baru) != len(lama) or sum(a != b for a, b in zip(lama, baru)) > 4 * k:
                    gagal_bin.append(f)
                    continue
                with open(p, "wb") as fh:
                    fh.write(baru)
                _perbarui_hash(pr, p, lama, baru)
                n_bin += 1
    if n or n_bin:
        print(f"  Pemeriksaan CRC bundle di {n + n_bin} katalog Addressables dimatikan (bundle yang diubah tetap bisa dimuat).")
    for f in gagal_bin:
        print(f"  [!] {f}: katalog biner Addressables tidak bisa diurai, CRC tidak diubah. Bila game menolak bundle "
              "yang diubah, matikan CRC lewat file katalog .json bila ada.")


def _simpan_env(env):
    f = env.file
    try:
        return f.save(packer="original")
    except TypeError:
        return f.save()


# ---------- Bundle besar (mis. data.unity3d ratusan MB di APK): Inject hemat memori ----------
# UnityPy membuka bundle dengan mendekompresi SEMUA blok sekaligus, lalu Inject menyimpan dan memverifikasi
# ulang: beberapa salinan utuh di memori -> MemoryError di HP. Jalur ini hanya membuka file serial (node) yang
# berisi objek yang diterjemahkan, satu per satu. Bundle baru ditulis langsung ke disk: semua blok asli disalin
# apa adanya (tanpa dekompresi), node yang diubah ditambahkan di akhir aliran data, dan direktori node menunjuk ke
# sana. Data node lama tetap ada tetapi tidak dirujuk lagi.
UFS_BLOK = 0x20000
UFS_FLAG_SERIAL = 4


class UfsBundle:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as fh:
            kepala = fh.read(512)
            if not kepala.startswith(b"UnityFS\0"):
                raise ValueError("bukan UnityFS")
            self.versi = struct.unpack_from(">I", kepala, 8)[0]
            if self.versi < 6:
                raise ValueError("versi UnityFS lama")
            p = 12
            self.pemain, p = _cstr(kepala, p)
            self.mesin, p = _cstr(kepala, p)
            self.ukuran, c_sz, u_sz, self.flags = struct.unpack_from(">qIII", kepala, p)
            p += 20
            if self.flags & 0x400 or self.flags & 0x1000:
                raise ValueError("bundle terenkripsi")
            if self.versi >= 7:
                p = (p + 15) & ~15
            fh.seek(0, 2)
            akhir = fh.tell()
            fh.seek(akhir - c_sz if self.flags & 0x80 else p)
            info = _dekompres_unity(fh.read(c_sz), self.flags & 0x3F, u_sz)
            mulai = p + (0 if self.flags & 0x80 else c_sz)
            if self.flags & 0x200:
                mulai = (mulai + 15) & ~15
        self.hash = info[:16]
        q = 16
        nb = struct.unpack_from(">i", info, q)[0]
        q += 4
        self.blok, posisi, uoff = [], mulai, 0
        for _ in range(nb):
            u, c, f = struct.unpack_from(">IIH", info, q)
            q += 10
            if self.versi >= 9:                                  # format 9: letak tiap blok dicatat sendiri
                posisi = mulai + struct.unpack_from(">Q", info, q)[0]
                q += 8
            self.blok.append((u, c, f, posisi, uoff))      # ukuran asli, terkompres, flag, posisi file, offset aliran
            posisi += c
            uoff += u
        self.akhir_data, self.total_u = posisi, uoff
        nn = struct.unpack_from(">i", info, q)[0]
        q += 4
        self.node = []
        for _ in range(nn):
            off, sz, f = struct.unpack_from(">qqI", info, q)
            q += 20
            nama, q = _cstr(info, q)
            self.node.append([off, sz, f, nama])
        self.mulai_data = mulai

    def node_serial(self):
        return [i for i, n in enumerate(self.node)
                if (n[2] & UFS_FLAG_SERIAL or not n[3].lower().endswith((".ress", ".resource"))) and n[1] > 0]

    def baca_node(self, i):
        off, sz = self.node[i][0], self.node[i][1]
        out = bytearray()
        with open(self.path, "rb") as fh:
            for u, c, f, pos, uo in self.blok:
                if uo + u <= off:
                    continue
                if uo >= off + sz:
                    break
                fh.seek(pos)
                isi = _dekompres_unity(fh.read(c), f & 0x3F, u)
                a, b = max(off - uo, 0), min(off + sz - uo, u)
                out += isi[a:b]
        return bytes(out)

    def tulis(self, tujuan, ganti):
        """ganti: {indeks node: bytes baru}. Tulis bundle baru ke `tujuan` (file sementara lalu diganti)."""
        blok = [(u, c, f) for u, c, f, _, _ in self.blok]
        node = [list(n) for n in self.node]
        uoff = self.total_u
        tambahan = []
        for i in sorted(ganti):
            data = ganti[i]
            node[i][0], node[i][1] = uoff, len(data)
            for k in range(0, len(data), UFS_BLOK):
                potong = data[k:k + UFS_BLOK]
                blok.append((len(potong), len(potong), 0))       # tanpa kompresi: aman & cepat di HP
                tambahan.append(potong)
            uoff += len(data)
        info = bytearray(self.hash)
        info += struct.pack(">i", len(blok))
        for u, c, f in blok:
            info += struct.pack(">IIH", u, c, f)
        info += struct.pack(">i", len(node))
        for off, sz, f, nama in node:
            info += struct.pack(">qqI", off, sz, f) + nama.encode("utf-8") + b"\0"
        flags = (self.flags & ~0x3F & ~0x80)                      # info blok tanpa kompresi, tepat setelah kepala
        kepala = bytearray(b"UnityFS\0" + struct.pack(">I", self.versi) + self.pemain.encode() + b"\0"
                           + self.mesin.encode() + b"\0")
        posisi_ukuran = len(kepala)
        kepala += struct.pack(">qIII", 0, len(info), len(info), flags)
        if self.versi >= 7:
            kepala += b"\0" * ((-len(kepala)) % 16)
        kepala += info
        if flags & 0x200:
            kepala += b"\0" * ((-len(kepala)) % 16)
        total = len(kepala) + (self.akhir_data - self.mulai_data) + sum(len(x) for x in tambahan)
        struct.pack_into(">q", kepala, posisi_ukuran, total)
        self.awal_tambahan = len(kepala) + (self.akhir_data - self.mulai_data)
        sementara = tujuan + ".ngerti_tmp"
        with open(sementara, "wb") as out, open(self.path, "rb") as fh:
            out.write(kepala)
            fh.seek(self.mulai_data)
            sisa = self.akhir_data - self.mulai_data
            while sisa > 0:
                b = fh.read(min(sisa, 8 << 20))
                if not b:
                    raise ValueError("bundle asli terpotong")
                out.write(b)
                sisa -= len(b)
            for x in tambahan:
                out.write(x)
        os.replace(sementara, tujuan)
        return total

    # ---- ukuran sama persis (T1): sebagian game menyalin bundle dari APK lalu membandingkan ukurannya dengan
    # angka yang tertanam di kodenya ('Content unpack was incomplete') dan macet di layar memuat. Bundle baru dibuat
    # dengan ukuran file yang sama persis: blok yang tidak menyentuh node yang diganti disalin apa adanya, data lama
    # node yang diganti dinolkan (nol hampir tidak memakan tempat setelah dikompres), node baru dikompres dengan
    # codec bundle itu sendiri, lalu sisa ruang diisi blok pengisi yang tidak dirujuk node mana pun.
    def _kepala(self, blok, node, flags, total):
        info = bytearray(self.hash)
        info += struct.pack(">i", len(blok))
        for u, c, f in blok:
            info += struct.pack(">IIH", u, c, f)
        info += struct.pack(">i", len(node))
        for off, sz, f, nama in node:
            info += struct.pack(">qqI", off, sz, f) + nama.encode("utf-8") + b"\0"
        kepala = bytearray(b"UnityFS\0" + struct.pack(">I", self.versi) + self.pemain.encode() + b"\0"
                           + self.mesin.encode() + b"\0")
        kepala += struct.pack(">qIII", total, len(info), len(info), flags)
        if self.versi >= 7:
            kepala += b"\0" * ((-len(kepala)) % 16)
        kepala += info
        if flags & 0x200:
            kepala += b"\0" * ((-len(kepala)) % 16)
        return kepala

    def codec_utama(self):
        hitung = {}
        for u, c, f, _, _ in self.blok:
            hitung[f & 0x3F] = hitung.get(f & 0x3F, 0) + u
        return max(hitung, key=hitung.get) if hitung else 0

    def tulis_padat(self, tujuan, ganti, target=None, codec=None):
        """ganti: {indeks node: bytes baru}. Tulis bundle ke `tujuan`; dengan `target` ukuran file dibuat persis
        sama (blok pengisi). -> ukuran file, atau None bila tidak muat dalam `target` (tidak ada yang ditulis)."""
        codec = self.codec_utama() if codec is None else codec
        mati = []                                      # rentang aliran milik node yang diganti: dibuang
        for a, b in sorted((self.node[i][0], self.node[i][0] + self.node[i][1]) for i in ganti):
            if mati and a <= mati[-1][1]:
                mati[-1][1] = max(mati[-1][1], b)
            else:
                mati.append([a, b])
        flags = self.flags & ~0x3F & ~0x80
        sementara = tujuan + ".ngerti_data"
        blok, node = [], [list(n) for n in self.node]
        for i, n in enumerate(node):                   # node lain bergeser sebanyak data mati di depannya
            if i not in ganti:
                if any(a < n[0] + n[1] and b > n[0] for a, b in mati if n[1]):
                    raise ValueError("node bertumpang tindih dengan node yang diganti")
                n[0] -= sum(b - a for a, b in mati if b <= n[0])
        try:
            with open(sementara, "wb") as out, open(self.path, "rb") as fh:
                for u, c, f, pos, uo in self.blok:
                    kena = [(max(a, uo) - uo, min(b, uo + u) - uo) for a, b in mati if a < uo + u and b > uo]
                    if not kena:
                        fh.seek(pos)
                        mentah = fh.read(c)
                        if len(mentah) != c:
                            raise ValueError("bundle asli terpotong")
                        out.write(mentah)
                        blok.append((u, c, f))
                        continue
                    if sum(b - a for a, b in kena) == u:
                        continue                       # blok seluruhnya milik node lama: dibuang
                    fh.seek(pos)
                    isi = _dekompres_unity(fh.read(c), f & 0x3F, u)
                    hidup, p0 = bytearray(), 0
                    for a, b in kena:
                        hidup += isi[p0:a]
                        p0 = b
                    hidup += isi[p0:]
                    k, ff = _kompres_unity(bytes(hidup), codec)
                    out.write(k)
                    blok.append((len(hidup), len(k), ff))
                uoff = sum(x[0] for x in blok)
                for i in sorted(ganti):
                    data = ganti[i]
                    node[i][0], node[i][1] = uoff, len(data)
                    for j in range(0, len(data), UFS_BLOK):
                        potong = data[j:j + UFS_BLOK]
                        k, ff = _kompres_unity(potong, codec)
                        out.write(k)
                        blok.append((len(potong), len(k), ff))
                    uoff += len(data)
            n_data = os.path.getsize(sementara)
            isi_pad = []
            if target is not None:
                isi_pad = _bagi_pengisi(lambda nb: len(self._kepala(blok + [(1, 1, 0)] * nb, node, flags, 0)),
                                        target - n_data)
                if isi_pad is None:
                    return None
            blok_akhir = blok + [(n, n, 0) for n in isi_pad]
            total = len(self._kepala(blok_akhir, node, flags, 0)) + n_data + sum(isi_pad)
            kepala = self._kepala(blok_akhir, node, flags, total)
            akhir = tujuan + ".ngerti_tmp"
            with open(akhir, "wb") as out, open(sementara, "rb") as src:
                out.write(kepala)
                shutil.copyfileobj(src, out, 8 << 20)
                for n in isi_pad:
                    out.write(bytes(n))
            os.replace(akhir, tujuan)
            return total
        finally:
            if os.path.exists(sementara):
                os.remove(sementara)


def _kompres_unity(data, codec):
    """-> (bytes terkompres, flag blok). LZ4: pustaka C (mode HC) bila ada, lalu inti Rust, lalu cadangan Python.
    Hasil yang tidak lebih kecil disimpan tanpa kompresi."""
    k = None
    if codec in (2, 3):
        try:
            import lz4.block as _l
            cadangan = "_cadangan" in (getattr(_l, "__file__", "") or "")    # versi murni Python (Android): lambat
        except ImportError:
            _l, cadangan = None, True
        if _l is not None and not cadangan:
            try:
                k = _l.compress(data, mode="high_compression", compression=12, store_size=False)
            except TypeError:
                k = _l.compress(data, store_size=False)
        if k is None and inti_rust() is not None and hasattr(inti_rust(), "lz4_kompres"):
            k = inti_rust().lz4_kompres(data)
        if k is None and _l is not None:
            k = _l.compress(data, store_size=False)
    elif codec == 1:
        import lzma
        dsz = 1 << 21
        k = struct.pack("<BI", (2 * 5 + 0) * 9 + 3, dsz) + lzma.compress(data, format=lzma.FORMAT_RAW, filters=[
            {"id": lzma.FILTER_LZMA1, "dict_size": dsz, "lc": 3, "lp": 0, "pb": 2, "preset": 6}])
    if k is None or len(k) >= len(data):
        return bytes(data), 0
    return k, codec


def _bagi_pengisi(len_kepala, sisa):
    """Ukuran blok pengisi agar kepala + data + pengisi = target. len_kepala(nb) = panjang kepala dengan nb blok
    pengisi; sisa = target - panjang data. -> daftar ukuran blok (bisa kosong) atau None bila tidak muat."""
    if sisa < len_kepala(0):
        return None
    kira = max(0, (sisa - len_kepala(0)) // UFS_BLOK)
    for nb in range(max(0, kira - 2), kira + 4):
        pad = sisa - len_kepala(nb)
        if (nb == 0 and pad == 0) or (nb > 0 and nb <= pad <= nb * UFS_BLOK):
            return [pad // nb + (1 if j < pad % nb else 0) for j in range(nb)]
    return None


def ufs_samakan_ukuran(asli, baru, target=None, codec=None):
    """Bundle `baru` (hasil simpan) dibuat ulang dari bundle `asli` (UnityFS polos, satu file) dengan ukuran file
    sama persis dengan `target` (bawaan: ukuran `asli`). Hanya node yang isinya berubah yang diganti.
    codec: daftar codec yang dicoba (bawaan: codec bundle itu sendiri saja; LZMA=1 lebih rapat tetapi lebih lambat).
    -> True bila `baru` sekarang berukuran target, False bila tidak muat (file `baru` tidak diubah)."""
    target = os.path.getsize(asli) if target is None else target
    if os.path.getsize(baru) == target:
        return True
    ua, ub = UfsBundle(asli), UfsBundle(baru)
    nama_a = {n[3]: i for i, n in enumerate(ua.node)}
    serial_b = set(ub.node_serial())
    ganti = {}
    for j, n in enumerate(ub.node):
        i = nama_a.get(n[3])
        if i is None:
            raise ValueError(f"node {n[3]} tidak ada di bundle asli")
        if ua.node[i][1] != n[1] or (j in serial_b and ua.baca_node(i) != ub.baca_node(j)):
            ganti[i] = ub.baca_node(j)
    if len(ganti) == 0 and len(ub.node) == len(ua.node):
        shutil.copyfile(asli, baru)
        return True
    for c in dict.fromkeys(codec or (ua.codec_utama(),)):
        if ua.tulis_padat(baru + ".ngerti_sama", ganti, target, c) is not None:
            cek = UfsBundle(baru + ".ngerti_sama")
            nama_c = {n[3]: i for i, n in enumerate(cek.node)}
            for i, isi in ganti.items():
                if cek.baca_node(nama_c[ua.node[i][3]]) != isi:
                    os.remove(baru + ".ngerti_sama")
                    raise ValueError("bundle ukuran sama tidak cocok saat dibaca ulang")
            os.replace(baru + ".ngerti_sama", baru)
            return True
    return False


def bundle_ringan_cocok(bagian):
    """Bundle UnityFS satu file, tanpa XOR/terenkripsi, cukup besar untuk butuh jalur hemat memori."""
    if len(bagian) != 1 or not SET.get("unity_inject_hemat_memori", True):
        return False
    try:
        if os.path.getsize(bagian[0]) < SET.get("unity_hemat_memori_mb", 48) * 2 ** 20:
            return False
        with open(bagian[0], "rb") as fh:
            return fh.read(8) == b"UnityFS\0"
    except OSError:
        return False


def inject_bundle_ringan(sumber, tujuan, per_obj, lap, rel):
    """-> jumlah entri tersuntik, atau None bila jalur ini tidak bisa dipakai (Inject biasa yang dipakai).
    Catatan dilewati hanya masuk ke `lap` bila jalur ini berhasil."""
    U = unitypy()
    ub = UfsBundle(sumber)
    if ub.versi >= 9:
        return None
    lap_r = Laporan()
    sisa = dict(per_obj)
    ganti, total = {}, 0
    for i in ub.node_serial():
        if not sisa:
            break
        data = ub.baca_node(i)
        try:
            env = U.load(data)
            ids = {o.path_id for o in env.objects}
        except Exception:
            data = env = None
            gc.collect()
            continue
        sub = {pid: v for pid, v in sisa.items() if pid in ids}
        if not sub:
            data = env = None
            gc.collect()
            continue
        nama_node = ub.node[i][3]
        cek, asli_raw, dipakai_obj, dipakai, ketemu, dipasang = _ubah_objek_unity(env.objects, sub, lap_r, nama_node)
        for pid in ketemu:
            sisa.pop(pid, None)
        baru = None
        for _ in range(3):
            if not cek:
                break
            gc.collect()
            baru = _simpan_env(env)
            gagal = _verifikasi_unity(U.load(baru), cek, nama_node)
            if not gagal:
                break
            for kunci, alasan in gagal.items():
                for e, _ in dipasang.get(kunci, []):
                    lap_r.lewati(e, f"objek Unity gagal diverifikasi setelah disimpan ({alasan}) -> asli dipakai")
                dipakai -= dipakai_obj.pop(kunci, 0)
                cek.pop(kunci, None)
                _kembalikan_objek(env.objects, kunci, asli_raw, nama_node)
            baru = None
        else:
            return None
        if cek and baru is not None:
            ganti[i] = baru
            total += dipakai
        data = env = baru = None
        gc.collect()
    for pid, es in sisa.items():
        for e, _ in es:
            lap_r.lewati(e, f"objek Unity tidak ditemukan di file aset (path_id {pid}); ekstrak ulang")
    _UFS_TAMBAHAN.pop(tujuan, None)
    if ganti:
        ub.tulis(tujuan, ganti)
        _UFS_TAMBAHAN[tujuan] = ub.awal_tambahan
        cek_ub = UfsBundle(tujuan)                     # baca ulang: node yang diganti harus persis sama
        for i, isi in ganti.items():
            if cek_ub.baca_node(i) != isi:
                raise ValueError("bundle hasil tulis tidak cocok")
        print(f"  {rel}: disimpan dengan cara hemat memori ({len(ganti)} file serial diubah, "
              f"{os.path.getsize(tujuan) / 2**20:.0f} MB).")
    lap.dilewati.extend(lap_r.dilewati)
    return total


_PATH_TA = ("l/", "c/", "m/", "x/", "y/", "al/")


def nama_sf(obj, tetap=None):
    """Nama file serial pemilik objek (di dalam bundle = nama node, stabil). path_id hanya unik PER file serial:
    satu bundle (mis. data.unity3d Android) bisa berisi beberapa file dengan path_id yang sama."""
    if tetap:
        return tetap
    try:
        n = str(getattr(obj.assets_file, "name", "") or "")
    except Exception:
        return ""
    # Berkas lepas (level0, sharedassets0.assets) dimuat dari memori: UnityPy menamainya dengan hash isinya, yang berubah
    # begitu isinya diterjemahkan, sehingga tiap objek dikira hilang saat verifikasi. Berkas itu hanya berisi satu file serial.
    return "" if re.fullmatch(r"-?\d{6,}", n) and getattr(obj.assets_file.parent, "file", None) is obj.assets_file else n


def _jenis_cocok(obj, e):
    p = str(e.get("path", ""))
    tn = getattr(obj.type, "name", "")
    if tn == "TextAsset":
        return p.startswith(_PATH_TA)
    if tn == "MonoBehaviour":
        return p.startswith(("t/", "b/", "bb/"))
    return False


def _pasangkan_objek(objek, per_obj, lap, sf_tetap=None):
    """-> [(obj, kunci (file_serial, path_id), daftar)] tanpa salah pasang antar file serial yang path_id-nya sama.
    Entri lama tanpa nama file serial ('sf') di path_id ganda dipakai hanya bila tepat satu objek cocok jenisnya;
    selain itu dilewati (Ambil teks ulang) supaya tidak ada objek lain yang tertimpa."""
    per_pid = {}
    for obj in objek:
        if obj.path_id in per_obj:
            per_pid.setdefault(obj.path_id, []).append(obj)
    out, terpakai = [], set()
    for pid, objs in per_pid.items():
        semua = per_obj[pid]
        for obj in objs:
            sfn = nama_sf(obj, sf_tetap)
            cocok = [x for x in semua if _jenis_cocok(obj, x[0])]
            if len(objs) > 1:
                pilih = []
                for x in cocok:
                    sf_e = x[0].get("sf")
                    if sf_e:
                        if sf_e == sfn:
                            pilih.append(x)
                    elif sum(1 for o in objs if _jenis_cocok(o, x[0])) == 1:
                        pilih.append(x)
                cocok = pilih
            elif cocok and any(x[0].get("sf") and x[0]["sf"] != sfn for x in cocok) and sf_tetap is None:
                cocok = [x for x in cocok if not x[0].get("sf") or x[0]["sf"] == sfn] or cocok
            if cocok:
                out.append((obj, (sfn, pid), cocok))
                terpakai |= {id(x[0]) for x in cocok}
        for e, _ in semua:
            if id(e) not in terpakai:
                lap.lewati(e, f"path_id {pid} dipakai beberapa objek di file aset ini dan baris ini tidak bisa "
                              "dipastikan pemiliknya; Ambil teks ulang lalu Inject lagi")
    return out


def _ubah_objek_unity(objek, per_obj, lap, sf_tetap=None):
    """Terapkan terjemahan ke objek Unity (TextAsset / MonoBehaviour biner / typetree).
    Semua kunci hasil = (nama file serial, path_id). -> (cek, asli_raw, dipakai_obj, dipakai, ketemu, dipasang)"""
    dipakai = 0
    cek, asli_raw, dipakai_obj, dipasang = {}, {}, {}, {}
    ketemu = set()
    for obj in objek:
        if obj.path_id in per_obj:
            ketemu.add(obj.path_id)
    for obj, kunci, daftar in _pasangkan_objek(objek, per_obj, lap, sf_tetap):
        dipasang[kunci] = daftar
        try:
            if not daftar[0][0]["path"].startswith("b/"):
                asli_raw[kunci] = obj.get_raw_data()
            if obj.type.name == "TextAsset":
                d = obj.read()
                teks, cara = _skrip_ta(d)
                if teks is None:
                    raise ValueError("isi TextAsset tidak terbaca")
                baru, n_ta = ta_ganti(teks, daftar, lap, _enc_ta(cara))
                gg = range(n_ta)
                nilai = _skrip_nilai(baru, cara)
                if hasattr(d, "m_Script"):
                    d.m_Script = nilai
                else:
                    d.script = nilai
                d.save()
                cek[kunci] = ("ta", baru)
                dipakai_obj[kunci] = len(gg)
                dipakai += len(gg)
            elif daftar[0][0]["path"].startswith(("b/", "bb/")):
                raw = obj.get_raw_data()
                at_i = _ATURAN_INJECT[0]
                kelas_i, ns_i, nama_i = mb_skrip_info(obj, raw)
                vn_i = bool(kelas_i) and kelas_i not in KELAS_TEKS_UI and \
                    naninovel_aset(unity_pindai_biner(raw, saring=False))
                r_letak = mb_letak_engine(at_i["kategori"] if at_i else None, kelas_i, ns_i, nama_i, vn_i)
                if r_letak:
                    for e, tl in daftar:
                        if tl != e["original"]:
                            lap.lewati(e, f"{r_letak}: kunci engine, bukan teks tampilan -> asli dipakai")
                    continue
                baru_raw, n_b = mb_biner_ganti(raw, daftar, lap)
                gg = range(n_b)
                if gg:
                    asli_raw[kunci] = raw
                    obj.set_raw_data(baru_raw)
                    cek[kunci] = ("raw", baru_raw)
                    dipakai_obj[kunci] = len(gg)
                dipakai += len(gg)
            else:
                d0 = obj.save_typetree(obj.read_typetree())   # simpan ulang tanpa perubahan harus sama persis
                if isinstance(d0, (bytes, bytearray)) and kunci in asli_raw and bytes(d0) != asli_raw[kunci]:
                    obj.set_raw_data(asli_raw[kunci])
                    for e, _ in daftar:
                        lap.lewati(e, "objek Unity tidak bisa disimpan ulang persis seperti aslinya (struktur "
                                      "tidak didukung) -> asli dipakai")
                    continue
                tree = obj.read_typetree()
                n0 = 0
                for e, tl in daftar:
                    jalur = json.loads(e["path"][2:])
                    if _tree_ambil(tree, jalur) != e.get("asli_slot", e["original"]):
                        lap.lewati(e, "isi aset berubah (ekstrak ulang)")
                        continue
                    _tree_set(tree, jalur, tl)
                    n0 += 1
                obj.save_typetree(tree)
                cek[kunci] = ("tree", [(json.loads(e["path"][2:]), tl) for e, tl in daftar])
                dipakai_obj[kunci] = n0
                dipakai += n0
        except Exception as ex:
            if kunci in asli_raw:                       # objek setengah diubah: kembalikan ke isi aslinya
                try:
                    obj.set_raw_data(asli_raw[kunci])
                except Exception:
                    pass
            cek.pop(kunci, None)
            dipakai_obj.pop(kunci, None)
            for e, _ in daftar:
                lap.lewati(e, f"objek Unity gagal diubah ({str(ex)[:60]})")
    return cek, asli_raw, dipakai_obj, dipakai, ketemu, dipasang


def _kembalikan_objek(objek, kunci, asli_raw, sf_tetap=None):
    """Kembalikan SATU objek (file serial + path_id) ke isi aslinya."""
    for obj in objek:
        if obj.path_id == kunci[1] and nama_sf(obj, sf_tetap) == kunci[0] and kunci in asli_raw:
            obj.set_raw_data(asli_raw[kunci])


def unity_inject(pr, entries, lap, _uji_muat=True):
    siapkan_unitypy(pr)
    siapkan_koma(pr, entries)
    src = UnitySumber(pr)
    pola = KODE_UNITY
    at = baca_aturan_unity(pr)
    _ATURAN_INJECT[0] = at
    PETA_SKRIP[0] = PetaSkrip(src)
    sah = []
    konteks = aturan_unity_konteks(at, entries)
    jt = baca_jangan_terjemah(pr)
    kunci_macet = set(pustaka_macet().get("field_kunci", []))
    for e in entries:
        r = aturan_unity_tolak(at, e) or konteks.get(id(e)) or jangan_terjemah_tolak(jt, e) or \
            ("pernah membuat game lain macet" if e.get("path") and e["path"] in kunci_macet else None)
        if r and (e.get("translation") or "").strip() and e["translation"] != e["original"]:
            lap.lewati(e, f"diblokir aturan_unity.txt ({r}) -> asli dipakai")
        elif not r:
            sah.append(e)
    entries = sah
    try:
        laporkan_glyph_tmp(pr, entries)
    except Exception as ex:
        print(f"  [Info] Cek glyph font TMP dilewati ({ex.__class__.__name__}).")
    lit = [e for e in entries if e["file"].endswith("::lit")]
    us = [e for e in entries if e["file"].endswith("::us")]
    sa = [e for e in entries if sa_entri(e)]
    ym = [e for e in entries if yaml_entri(e)]
    ui = [e for e in entries if "::" not in e["file"] and e["file"].lower().endswith((".uxml", ".uss")) and not sa_entri(e)]
    id_ui = {id(e) for e in ui + sa + ym}
    entries = [e for e in entries if not e["file"].endswith(("::lit", "::us")) and id(e) not in id_ui]
    n_lit = (il2cpp_inject(pr, lit, lap) if lit else 0) + (mono_inject(pr, us, lap) if us else 0) + \
        (uitk_inject_lepas(pr, ui, lap) if ui else 0) + (sa_inject(pr, sa, lap) if sa else 0) + (yaml_inject(pr, ym, lap) if ym else 0)
    per_berkas = {}
    for e in entries:
        tl = terjemahan_valid(e, pola, lap)
        if tl is None:
            continue
        rel, pid = e["file"].rsplit("::", 1)
        per_berkas.setdefault(rel, {}).setdefault(int(pid), []).append((e, tl))
    peta = dict(src.daftar)
    n_file, bundle_diubah, bundle_tulis, entri_bundle = 0, False, [], {}
    try:
        f_uji = os.path.join(pr.kerja, "uji_kemas_ulang.json")
        uji_gagal = baca_json(f_uji) if os.path.exists(f_uji) else {}
    except Exception:
        uji_gagal = {}
    for rel in per_berkas:
        if rel in (uji_gagal or {}):
            print(f"  [!] {rel}: saat Ambil teks file ini tidak bisa dibuka-simpan tanpa perubahan ({uji_gagal[rel]}); "
                  "objek yang tidak lolos verifikasi tetap memakai isi asli.")
    for rel, per_obj in per_berkas.items():
        if rel not in peta:
            for es in per_obj.values():
                for e, _ in es:
                    lap.lewati(e, "file aset tidak ada lagi")
            continue
        bagian = peta[rel]
        for p in bagian:
            pr.cadangkan(p)
            _UFS_TAMBAHAN.pop(p, None)
        bersih = src.bagian_bersih(bagian)
        if bundle_ringan_cocok(bersih):
            try:
                n_r = inject_bundle_ringan(bersih[0], bagian[0], per_obj, lap, rel)
            except Exception as ex:
                n_r = None
                if os.path.exists(bagian[0] + ".ngerti_tmp"):
                    os.remove(bagian[0] + ".ngerti_tmp")
                print(f"  [Info] {rel}: cara hemat memori gagal ({ex.__class__.__name__}: {str(ex)[:60]}); "
                      "memakai cara biasa.")
                if bersih[0] != bagian[0]:
                    shutil.copyfile(bersih[0], bagian[0])     # tulisan setengah jadi dibuang
            gc.collect()
            if n_r is not None:
                if n_r:
                    lap.dipakai += n_r
                    n_file += 1
                    bundle_diubah = True
                    bundle_tulis.append(bagian[0])
                    entri_bundle[bagian[0]] = [e for es in per_obj.values() for e, _ in es]
                continue
        pr._tahap = "kunci"
        data = xor_buka(_gabung(src.bagian_bersih(bagian)), os.path.join(pr.root, rel), "bundle", pr)
        try:
            data, info_web = webgl_buka(data)
        except WebGLLewati as ex:
            print(f"  [!] {rel}: {ex}. File ini dilewati.")
            for es in per_obj.values():
                for e, _ in es:
                    lap.lewati(e, f"{ex} -> asli dipakai")
            continue
        pr._tahap = "bungkus"
        try:
            env = _env_dari(data)
        except MemoryError:
            data = None
            gc.collect()
            print(f"  [!] {rel}: memori HP tidak cukup untuk membuka file ini "
                  f"({os.path.getsize(src.bagian_bersih(bagian)[0]) / 2**20:.0f} MB). Tutup aplikasi lain lalu coba lagi.")
            for es in per_obj.values():
                for e, _ in es:
                    lap.lewati(e, f"{rel}: memori HP tidak cukup untuk membuka file aset -> asli dipakai")
            continue
        data = None                                    # salinan terkompres tidak dipakai lagi: lepaskan memorinya
        pr._tahap = "masuk"
        cek, asli_raw, dipakai_obj, dipakai, ketemu, dipasang = _ubah_objek_unity(env.objects, per_obj, lap)
        for pid in set(per_obj) - ketemu:              # dulu terlewat diam-diam: tidak tersuntik dan tidak tercatat
            for e, _ in per_obj[pid]:
                lap.lewati(e, f"objek Unity tidak ditemukan di file aset (path_id {pid}); ekstrak ulang")
        if not cek:
            continue
        # Simpan lalu verifikasi per objek. Objek yang gagal diverifikasi dikembalikan ke isi aslinya dan disimpan
        # ulang, jadi satu objek bermasalah tidak lagi membatalkan semua terjemahan di file aset yang sama.
        baru, galat_file = None, None
        pr._tahap = "kemas"
        for _ in range(3):
            try:
                gc.collect()
                baru = _simpan_env(env)
                gagal_obj = _verifikasi_unity(_env_dari(baru), cek)
            except MemoryError:
                baru = None
                gc.collect()
                galat_file = "memori HP tidak cukup untuk menyimpan file aset sebesar ini"
                break
            except Exception as ex:
                galat_file = str(ex)[:60]
                break
            if not gagal_obj:
                break
            for kunci, alasan in gagal_obj.items():
                for e, _ in dipasang.get(kunci, []):
                    lap.lewati(e, f"objek Unity gagal diverifikasi setelah disimpan ({alasan}) -> asli dipakai")
                dipakai -= dipakai_obj.pop(kunci, 0)
                cek.pop(kunci, None)
                _kembalikan_objek(env.objects, kunci, asli_raw)
            if not cek:
                break
        else:
            galat_file = "verifikasi tetap gagal setelah objek bermasalah dikembalikan"
        if galat_file or not cek:
            if galat_file:
                for kunci in cek:
                    for e, _ in dipasang.get(kunci, []):
                        lap.lewati(e, f"{rel}: gagal disimpan/diverifikasi ({galat_file}) -> asli dipakai")
            continue
        bundle_diubah = bundle_diubah or baru[:7] == b"UnityFS"
        try:
            baru = webgl_tutup(baru, info_web)
        except WebGLLewati as ex:
            for pid, es in per_obj.items():
                for e, _ in es:
                    lap.lewati(e, f"{rel}: {ex} -> asli dipakai")
            continue
        polos = baru[:8] == b"UnityFS\0"
        baru = xor_tutup(baru, os.path.join(pr.root, rel), pr)
        for p in _tulis_bagian(bagian, baru):
            if p not in bagian:
                pr.catat_baru(p)
        if polos and len(bagian) == 1 and baru[:8] == b"UnityFS\0":
            bundle_tulis.append(bagian[0])
            entri_bundle[bagian[0]] = [e for es in per_obj.values() for e, _ in es]
        baru = None
        lap.dipakai += dipakai
        n_file += 1
    pr._tahap = "kemas"
    unity_matikan_crc(pr, bundle_diubah)
    try:
        unity_ukuran_sama(pr, bundle_tulis, entri_bundle, lap)
    except Exception as ex:
        catat_galat_diam()
        print(f"  [Info] Penyamaan ukuran bundle dilewati ({ex.__class__.__name__}: {str(ex)[:60]}).")
    try:
        ukuran = []
        for p in dict.fromkeys(bundle_tulis):
            asli = pr.cadangkan(p)
            if asli != p and os.path.getsize(asli) != os.path.getsize(p):
                ukuran.append((os.path.basename(p), os.path.getsize(asli), os.path.getsize(p)))
        if unity_sesuaikan_ukuran(pr, src, peta, ukuran, set(bundle_tulis)):
            unity_matikan_crc(pr, True)                    # bundle lain ikut berubah: CRC-nya juga
    except Exception as ex:
        catat_galat_diam()
        print(f"  [Info] Pemeriksaan ukuran bundle dilewati ({ex.__class__.__name__}).")
    try:
        unity_perbarui_crc_manifest(pr, bundle_tulis)
    except Exception as ex:
        catat_galat_diam()
        print(f"  [Info] CRC manifest bundle tidak diperbarui ({ex.__class__.__name__}).")
    if _uji_muat and any(e.get("ai_pilah") for e in entries):
        try:
            n_batal, lolos = unity_uji_muat(pr, entries, lap, lambda es, lp: unity_inject(pr, es, lp, _uji_muat=False))
            if lolos:
                pustaka_terbukti(pr, lolos)
            if not n_batal:
                print("  Uji muat: file aset berisi teks tambahan AI terbaca normal.")
        except KeyboardInterrupt:
            raise
        except Exception as ex:
            catat_galat_diam()
            print(f"  [Info] Uji muat dilewati ({ex.__class__.__name__}).")
    return n_file + n_lit


def unity_ukuran_sama(pr, bundle_tulis, entri_bundle, lap):
    """T1: bundle hasil Inject dibuat berukuran sama persis dengan aslinya (bawaan; lihat UfsBundle.tulis_padat).
    Bila tidak muat dan proyek ini tahu gamenya memeriksa ukuran (aturan aman 'ukuran_ketat', mis. dari pembaca log
    macet), bundle dikembalikan ke asli dan barisnya dilaporkan; bila tidak, bundle yang lebih besar tetap dipakai.
    -> jumlah bundle yang disamakan."""
    if not SET.get("unity_ukuran_sama", True):
        return 0
    ketat = aturan_aman(pr).get("ukuran_ketat")
    if not ketat and bundle_tulis:
        try:
            ketat = unity_penanda_ketat(pr)
        except Exception:
            catat_galat_diam()
    n = 0
    for p in dict.fromkeys(bundle_tulis):
        asli = pr.cadangkan(p)
        if asli == p or not os.path.exists(asli):
            continue
        ua, ub = os.path.getsize(asli), os.path.getsize(p)
        if ua == ub:
            continue
        with open(asli, "rb") as fh:
            if fh.read(8) != b"UnityFS\0":
                continue
        nama = os.path.basename(p)
        try:
            ok = ufs_samakan_ukuran(asli, p)
            if not ok and ketat:                       # game terbukti memeriksa ukuran: coba kompresi LZMA yang lebih rapat
                ok = ufs_samakan_ukuran(asli, p, codec=(1,))
        except Exception as ex:
            catat_galat_diam()
            ok = None
            print(f"  [Info] {nama}: ukuran tidak bisa disamakan ({ex.__class__.__name__}: {str(ex)[:50]}).")
        if ok:
            _UFS_TAMBAHAN.pop(p, None)
            n += 1
            print(f"  {nama}: ukuran disamakan dengan aslinya ({ua:,} byte).".replace(",", "."))
            continue
        if ketat:
            shutil.copyfile(asli, p)
            _UFS_TAMBAHAN.pop(p, None)
            es = entri_bundle.get(p, [])
            for e in es:
                lap.lewati(e, f"{nama}: game ini memeriksa ukuran bundle dan terjemahan tidak muat -> asli dipakai")
            lap.dipakai = max(0, lap.dipakai - len(es))
            print(f"  [!] {nama}: terjemahan tidak muat dalam ukuran aslinya; game ini memeriksa ukuran, jadi file "
                  "ini dikembalikan ke asli.")
        else:
            print(f"  [Info] {nama}: terjemahan tidak muat dalam ukuran aslinya ({ua:,} -> {ub:,} byte); bundle yang "
                  "lebih besar dipakai.".replace(",", "."))
    return n


def _verifikasi_unity(env2, cek, sf_tetap=None):
    """Muat ulang hasil simpan dan bandingkan isi tiap objek yang diubah -> {path_id: alasan} untuk yang tidak cocok.
    MonoBehaviour biner dibandingkan byte demi byte dengan data yang ditulis (pindai ulang bisa salah membaca
    bilangan di depan string sebagai string, sehingga terjemahan yang benar tampak hilang)."""
    gagal = {}
    ada = set()
    for obj in env2.objects:
        kunci = (nama_sf(obj, sf_tetap), obj.path_id)
        if kunci not in cek:
            continue
        ada.add(kunci)
        jenis, isi = cek[kunci]
        try:
            if jenis == "ta":
                if _skrip_ta(obj.read())[0] != isi.lstrip("\ufeff"):
                    gagal[kunci] = "isi TextAsset tidak sama"
            elif jenis == "raw":
                if obj.get_raw_data() != isi:
                    gagal[kunci] = "isi MonoBehaviour biner tidak sama"
            else:
                t = obj.read_typetree()
                if any(_tree_ambil(t, jalur) != tl for jalur, tl in isi):
                    gagal[kunci] = "isi MonoBehaviour tidak sama"
        except Exception as ex:
            gagal[kunci] = f"tidak terbaca: {str(ex)[:40]}"
    for kunci in set(cek) - ada:
        gagal[kunci] = "objek hilang setelah disimpan"
    return gagal


def _tulis_bagian(bagian, data):
    """Tulis file aset; file .splitN dipecah lagi dengan ukuran potongan yang sama seperti asli."""
    if len(bagian) == 1:
        with open(bagian[0], "wb") as f:
            f.write(data)
        return list(bagian)
    ukuran = os.path.getsize(bagian[0]) or (1 << 20)
    dasar = re.sub(r"\.split\d+$", "", bagian[0])
    for p in bagian:
        os.remove(p)
    out = []
    for k in range(0, max(1, (len(data) + ukuran - 1) // ukuran)):
        out.append(f"{dasar}.split{k}")
        with open(out[-1], "wb") as f:
            f.write(data[k * ukuran:(k + 1) * ukuran])
    return out


