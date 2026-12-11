"""Jembatan antara tampilan aplikasi (WebView) dan penerjemah.py.

Semua fungsi publik dipanggil lewat panggil(nama, args_json) dan mengembalikan JSON.
Pekerjaan panjang (ekstrak, terjemah, inject, ...) berjalan di thread sendiri: keluarannya ditampung,
dan setiap pertanyaan (input()) diteruskan ke tampilan lalu menunggu jawaban.
"""
import builtins
import ctypes
import io
import json
import os
import shutil
import sys
import threading
import time
import traceback
import zipfile

P = None                  # modul penerjemah (diimpor di siapkan)
_ROOT = ""
_DIR_PY = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- persiapan
def _pasang_cadangan():
    """Paket C yang mungkin tidak ada di Android diganti versi murni Python (lz4, brotli)."""
    cad = os.path.join(_DIR_PY, "_cadangan")
    for nama in ("lz4.block", "brotli"):
        try:
            __import__(nama)
        except Exception:
            if cad not in sys.path:
                sys.path.append(cad)
            for k in [k for k in sys.modules if k == nama.split(".")[0] or k.startswith(nama.split(".")[0] + ".")]:
                del sys.modules[k]
            __import__(nama)


def siapkan(root, dir_bin="", penanda=None):
    """Dipanggil sekali saat aplikasi dibuka (dan saat folder kerja diganti)."""
    global P, _ROOT
    _ROOT = os.path.abspath(root)
    os.makedirs(_ROOT, exist_ok=True)
    os.environ["PENERJEMAH_ROOT"] = _ROOT
    os.environ.setdefault("COLUMNS", "46")
    os.environ["PENERJEMAH_APLIKASI"] = "1"
    if dir_bin and dir_bin not in os.environ.get("PATH", ""):
        os.environ["PATH"] = dir_bin + os.pathsep + os.environ.get("PATH", "")
    _pasang_cadangan()
    if P is None:
        import penerjemah as modul
        P = modul
    else:
        import importlib
        P = importlib.reload(P)
    if penanda is not None:
        P.PENANDA = penanda
    os.makedirs(P.KERJA, exist_ok=True)
    P.muat_pengaturan()
    if not os.path.exists(P.FILE_SET):
        P.simpan_pengaturan()
    return {"versi": P.VERSI, "root": _ROOT}


# ---------------------------------------------------------------- panggilan cepat (sinkron)
def _dalam_root(path):
    p = os.path.realpath(path)
    r = os.path.realpath(_ROOT)
    if not (p == r or p.startswith(r + os.sep)):
        raise ValueError("Berkas di luar folder kerja tidak boleh dibuka.")
    return p


def info():
    alat = {k: bool(shutil.which(k)) for k in ("ffmpeg", "ffprobe", "pngquant", "optipng")}
    try:
        import UnityPy  # noqa: F401
        unity = bool(UnityPy)
    except Exception:
        unity = False
    return {"versi": P.VERSI, "root": _ROOT, "alat": alat, "unity": unity, "ruby": bool(shutil.which("ruby")),
            "ada_key": bool(P.SET.get("gemini_keys") or P.SET.get("groq_keys") or P.SET.get("penyedia_lain"))}


def _persen(pr):
    try:
        baris, sorot = P.status_game(pr)
    except Exception as e:
        return [f"Status tidak terbaca: {e}"], None, None
    c = P._CACHE_STATUS.get(pr.file_json)
    persen = None
    if c and P.ada_teks(pr):
        _, total, isi, _ = c
        persen = int(100 * isi / total) if total else 0
    return baris, sorot, persen


def daftar():
    games = []
    for nama, folder, d in P.daftar_game():
        g = {"nama": nama, "folder": folder, "engine": d["engine"], "varian": d.get("varian") or "",
             "mesin": P.NAMA_MESIN.get(d["engine"], d["engine"] if d["engine"] != "?" else "dalam kemasan"),
             "apk": os.path.isfile(os.path.join(folder, P.APK_INFO)), "persen": None, "diekstrak": False}
        try:
            pr = P.Proyek(folder)
            pr.engine, pr.varian, pr.root = d["engine"], d.get("varian"), d.get("root")
            if P.ada_teks(pr):
                g["diekstrak"] = True
                g["persen"] = _persen(pr)[2]
        except Exception:
            pass
        games.append(g)
    sudah = {os.path.normcase(os.path.abspath(g["folder"])) for g in games}
    apks = [{"nama": os.path.basename(a), "path": a, "ukuran": P.fmt_ukuran(os.path.getsize(a))}
            for a in P.daftar_apk() if os.path.normcase(os.path.abspath(P.folder_untuk_apk(a))) not in sudah]
    return {"games": games, "apks": apks, "root": _ROOT}


def status(folder):
    d = P.deteksi_game(folder)
    if not d:
        raise ValueError("Game tidak dikenali lagi (folder dipindah atau dihapus?).")
    pr = P.Proyek(folder)
    pr.engine, pr.varian, pr.root = d["engine"], d.get("varian"), d.get("root")
    baris, sorot, persen = _persen(pr)
    hasil = []
    if os.path.isdir(P.DIR_APK_HASIL):
        stem = ""
        f_info = os.path.join(folder, P.APK_INFO)
        if os.path.exists(f_info):
            stem = os.path.splitext(os.path.basename(P.baca_json(f_info).get("apk", "")))[0]
        for f in sorted(os.listdir(P.DIR_APK_HASIL)):
            p = os.path.join(P.DIR_APK_HASIL, f)
            if stem and f.startswith(stem + "_id.") and os.path.isfile(p):
                hasil.append({"nama": f, "path": p, "ukuran": P.fmt_ukuran(os.path.getsize(p)),
                              "waktu": time.strftime("%d-%m %H:%M", time.localtime(os.path.getmtime(p)))})
    return {"nama": pr.nama, "folder": folder, "engine": pr.engine, "varian": pr.varian or "",
            "mesin": P.NAMA_MESIN.get(pr.engine, pr.engine), "apk": P.dari_apk(pr), "baris": baris,
            "sorot": sorot, "persen": persen, "diekstrak": bool(P.ada_teks(pr)), "teks": pr.dir_teks,
            "hasil_apk": hasil, "periksa": os.path.exists(pr.file_periksa)}


def daftar_teks(dir_teks):
    dir_teks = _dalam_root(dir_teks)
    if not os.path.isdir(dir_teks):
        return {"file": [], "indeks": None}
    judul = {}
    f_idx = os.path.join(dir_teks, "00_indeks.json")
    if os.path.exists(f_idx):
        try:
            for b in P.baca_json(f_idx).get("bagian", []):
                judul[b.get("file", "").replace("\\", "/")] = b
        except Exception:
            pass
    out = []
    for r, ds, fs in os.walk(dir_teks):
        ds.sort()
        for f in sorted(fs):
            if not f.endswith(".json") or f == "00_indeks.json":
                continue
            p = os.path.join(r, f)
            rel = os.path.relpath(p, dir_teks).replace(os.sep, "/")
            b = judul.get(rel, {})
            out.append({"rel": rel, "path": p, "judul": b.get("judul", ""), "jumlah": b.get("jumlah"),
                        "selesai": b.get("selesai")})
    return {"file": out, "indeks": f_idx if os.path.exists(f_idx) else None}


def baca(path):
    with open(_dalam_root(path), encoding="utf-8-sig") as f:
        return f.read()


def tulis(path, isi):
    p = _dalam_root(path)
    if p.lower().endswith(".json"):
        json.loads(isi)                               # jangan simpan JSON rusak
    elif not p.lower().endswith(".txt"):
        raise ValueError("Hanya file .json atau .txt yang boleh disimpan.")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(isi)
    os.replace(tmp, p)
    return {"path": p}


def impor(path):
    """Berkas yang dipilih dari penyimpanan (sudah disalin ke _impor/): APK dipindah ke folder kerja,
    ZIP berisi game diurai jadi folder game."""
    p = _dalam_root(path)
    nama = os.path.basename(p)
    low = nama.lower()
    if low.endswith(P.EKS_APK):
        tujuan = os.path.join(_ROOT, nama)
        os.replace(p, tujuan)
        return {"jenis": "apk", "path": tujuan, "pesan": f"{nama} siap dipilih di daftar APK."}
    if low.endswith(".zip"):
        stem = P.aman_nama(os.path.splitext(nama)[0])
        tujuan = os.path.join(_ROOT, stem)
        n = 1
        while os.path.exists(tujuan):
            n += 1
            tujuan = os.path.join(_ROOT, f"{stem}_{n}")
        with zipfile.ZipFile(p) as z:
            for info in z.infolist():
                target = os.path.realpath(os.path.join(tujuan, info.filename))
                if not target.startswith(os.path.realpath(tujuan) + os.sep) and target != os.path.realpath(tujuan):
                    continue                          # lindungi dari nama berkas berbahaya (../)
                if info.is_dir():
                    os.makedirs(target, exist_ok=True)
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with z.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst, 1 << 20)
        os.remove(p)
        # zip yang isinya satu folder: naikkan satu tingkat agar game langsung dikenali
        isi = [x for x in os.listdir(tujuan) if not x.startswith(".")]
        if len(isi) == 1 and os.path.isdir(os.path.join(tujuan, isi[0])) and not P.deteksi_game(tujuan):
            dalam = os.path.join(tujuan, isi[0])
            baru = os.path.join(_ROOT, P.aman_nama(isi[0]))
            if not os.path.exists(baru):
                os.replace(dalam, baru)
                shutil.rmtree(tujuan, ignore_errors=True)
                tujuan = baru
        ok = bool(P.deteksi_game(tujuan))
        return {"jenis": "folder", "path": tujuan,
                "pesan": (f"Game diurai ke folder {os.path.basename(tujuan)}." if ok else
                          f"Diurai ke {os.path.basename(tujuan)}, tapi engine-nya belum dikenali.")}
    return {"jenis": "lain", "path": p, "pesan": "Berkas disalin ke folder _impor (bukan APK/ZIP)."}


def atur_lebar(kolom):
    os.environ["COLUMNS"] = str(max(30, min(int(kolom), 120)))
    return True


# ---------------------------------------------------------------- pekerjaan panjang
class _Kerja:
    def __init__(self):
        self.kunci = threading.Lock()
        self.keluaran = []
        self.thread = None
        self.tanya = None              # {"teks":..., "id": n}
        self.jawaban = None
        self.ada_jawaban = threading.Event()
        self.selesai = True
        self.hasil = None
        self.galat = None
        self.batal = False
        self.no_tanya = 0


K = _Kerja()


class _Tulis(io.TextIOBase):
    def writable(self):
        return True

    def write(self, s):
        if s:
            with K.kunci:
                K.keluaran.append(str(s))
        return len(s)

    def flush(self):
        pass

    def isatty(self):
        return False

    @property
    def encoding(self):
        return "utf-8"


def _input(prompt=""):
    if threading.current_thread() is not K.thread:
        return ""
    if prompt:
        sys.stdout.write(str(prompt))
    with K.kunci:
        K.no_tanya += 1
        K.tanya = {"teks": str(prompt), "id": K.no_tanya}
        K.ada_jawaban.clear()
    while not K.ada_jawaban.wait(0.2):
        if K.batal:
            raise KeyboardInterrupt
    with K.kunci:
        j = K.jawaban or ""
        K.tanya = None
    sys.stdout.write(j + "\n")
    return j


def _jalankan(fn, *args):
    lama_out, lama_err, lama_in = sys.stdout, sys.stderr, builtins.input
    sys.stdout = sys.stderr = _Tulis()
    builtins.input = _input
    try:
        K.hasil = fn(*args)
    except KeyboardInterrupt:
        K.galat = "dibatalkan"
        print("\n(dibatalkan)")
    except SystemExit as e:
        K.galat = str(e) or "berhenti"
    except Exception as e:
        K.galat = f"{e.__class__.__name__}: {e}"
        print(f"\n[ERROR] {e.__class__.__name__}: {e}")
        print("".join(traceback.format_exc().splitlines(True)[-6:]))
    finally:
        sys.stdout, sys.stderr, builtins.input = lama_out, lama_err, lama_in
        with K.kunci:
            K.selesai = True
            K.tanya = None


def _pr(folder):
    return P.siapkan_game(folder)


def _tugas(jenis, arg):
    if jenis == "pilihan":
        folder, p = arg
        pr = _pr(folder)
        P.jalankan_pilihan(pr, p)
        return {"folder": folder}
    if jenis == "apk":
        folder = P.alur_apk(arg)
        return {"folder": folder or ""}
    if jenis == "pengaturan":
        P.menu_pengaturan()
        return {}
    if jenis == "cek_ai":
        P.cek_ai()
        return {}
    if jenis == "panduan":
        P.tampil_panduan()
        return {}
    raise ValueError(f"Pekerjaan tidak dikenal: {jenis}")


def mulai(jenis, arg=None):
    if not K.selesai:
        raise RuntimeError("Masih ada proses yang berjalan.")
    with K.kunci:
        K.keluaran, K.tanya, K.jawaban, K.hasil, K.galat, K.batal = [], None, None, None, None, False
        K.selesai = False
    K.thread = threading.Thread(target=_jalankan, args=(_tugas, jenis, arg), daemon=True, name="kerja")
    K.thread.start()
    return True


def ambil():
    with K.kunci:
        teks = "".join(K.keluaran)
        K.keluaran = []
        return {"teks": teks, "tanya": K.tanya, "selesai": K.selesai, "hasil": K.hasil if K.selesai else None,
                "galat": K.galat if K.selesai else None}


def jawab(teks):
    with K.kunci:
        K.jawaban = str(teks)
    K.ada_jawaban.set()
    return True


def batal():
    if K.selesai or not K.thread:
        return False
    K.batal = True
    tid = K.thread.ident
    if tid:
        ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(tid), ctypes.py_object(KeyboardInterrupt))
    return True


# ---------------------------------------------------------------- pintu masuk dari Kotlin
_BOLEH = {"info": info, "daftar": daftar, "status": status, "daftar_teks": daftar_teks, "baca": baca, "tulis": tulis,
          "impor": impor, "atur_lebar": atur_lebar, "mulai": mulai, "ambil": ambil, "jawab": jawab, "batal": batal}


def panggil(nama, args_json="[]"):
    try:
        fn = _BOLEH.get(nama)
        if fn is None:
            raise ValueError(f"Fungsi tidak dikenal: {nama}")
        args = json.loads(args_json or "[]")
        return json.dumps({"ok": True, "hasil": fn(*args)}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "galat": f"{e}"}, ensure_ascii=False)
