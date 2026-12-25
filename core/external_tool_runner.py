"""Menjalankan program CLI yang KAMU sediakan sendiri (biner ELF ARM64/ARM32 di Android, atau program biasa di
PC/Termux), berdasarkan profil TOML/JSON yang kamu tulis sendiri.

Runner ini hanya: mencocokkan file dengan profil (berdasarkan ekstensi), memastikan biner bisa dijalankan
(chmod 755 bila biner ada di folder bin privat aplikasi), memanggil subprocess dengan daftar argumen dari
profil (tanpa shell) dan batas waktu, menangkap stdout/stderr, lalu mengembalikan
Result(ok, exitCode, log, elapsedMs). Tidak ada logika kriptografi, dekripsi, atau parsing format file di
sini; semua pekerjaan dilakukan program yang ditunjuk profil. Di aplikasi Android modul ini berjalan lewat
Python bawaan aplikasi (subprocess berperan seperti ProcessBuilder).

Format profil (lihat profiles/README.md dan profiles/external_tool_contoh.toml.example):

    name = "nama_profil"
    category = "kelompok"                 # opsional, bebas
    executablePath = "/path/ke/program"   # atau "executable"
    argsTemplate = ["{input}", "{output}"]  # atau "args_template"
    extensions = [".abc"]                 # atau ["*"] untuk semua file
    timeoutSec = 300                      # atau "timeout_sec"; opsional
    workDir = "kerja"                     # opsional; relatif terhadap folder profil
    outputExtension = ".xyz"              # opsional: ekstensi {output} bila path keluaran tidak diberikan

Profil tidak disertakan di repo; tulis sendiri untuk program yang kamu sediakan.
"""
from __future__ import annotations

import errno
import glob
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore

PLACEHOLDERS = ("{input}", "{output}")
DEFAULT_TIMEOUT = 300.0
MAX_LOG = 20000
PROFILES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "profiles")


class ProfileError(ValueError):
    """Profil TOML tidak sah."""


def _di_android() -> bool:
    return sys.platform == "android" or bool(os.environ.get("ANDROID_DATA") and os.environ.get("ANDROID_ROOT"))


@dataclass
class RunnerConfig:
    """Di mana biner boleh berada. private_bin_dir: folder bin privat aplikasi (biner di sini boleh di-chmod 755).
    allowed_dirs: folder lain yang kamu izinkan. allow_path_lookup: boleh mencari nama program di PATH."""
    private_bin_dir: str | None = None
    allowed_dirs: list = field(default_factory=list)
    allow_path_lookup: bool = True

    @classmethod
    def default(cls) -> "RunnerConfig":
        if _di_android():  # Chaquopy: HOME = folder files privat aplikasi
            home = os.environ.get("HOME") or ""
            izin = []
            try:  # folder library native aplikasi: satu-satunya tempat biner bisa dijalankan di Android 10+
                from java import jclass
                app = jclass("com.chaquo.python.Python").getPlatform().getApplication()
                izin.append(str(app.getApplicationInfo().nativeLibraryDir))
            except Exception:
                pass
            return cls(private_bin_dir=os.path.join(home, "bin") if home else None, allowed_dirs=izin,
                       allow_path_lookup=False)
        return cls()


@dataclass
class ToolProfile:
    name: str
    executable: str
    args_template: list
    extensions: list
    category: str = "general"
    output_extension: str | None = None
    timeout_sec: float = DEFAULT_TIMEOUT
    work_dir: str | None = None
    source: str | None = None   # file profil asal

    # nama gaya Android/Kotlin
    @property
    def executablePath(self) -> str:
        return self.executable

    @property
    def argsTemplate(self) -> list:
        return self.args_template

    @property
    def timeoutSec(self) -> float:
        return self.timeout_sec

    @property
    def workDir(self):
        return self.work_dir

    @property
    def needs_output(self) -> bool:
        return any("{output}" in a for a in self.args_template)

    def matches(self, path: str) -> bool:
        if "*" in self.extensions:
            return True
        nama = os.path.basename(path).lower()
        return any(nama.endswith(e) for e in self.extensions)


@dataclass
class Result:
    ok: bool
    exitCode: int | None
    log: str
    elapsedMs: int = 0
    status: str = ""            # ok / failed / timeout / not_found / error
    profile: str = ""
    input: str | None = None
    output: str | None = None
    stdout: str = ""
    stderr: str = ""
    args: list = field(default_factory=list)

    @property
    def code(self):
        return self.exitCode

    @property
    def elapsed(self) -> float:
        return self.elapsedMs / 1000.0


def _ms(t0: float) -> int:
    return int(round((time.monotonic() - t0) * 1000))


def _ambil(d: dict, *kunci, bawaan=None):
    for k in kunci:
        if k in d:
            return d[k]
    return bawaan


def _norm_ext(e) -> str:
    if not isinstance(e, str) or not e.strip():
        raise ProfileError("isi extensions harus teks, mis. \".wav\"")
    e = e.strip().lower()
    return e if e == "*" or e.startswith(".") else "." + e


def profile_from_dict(d: dict, source: str | None = None) -> ToolProfile:
    asal = " (%s)" % source if source else ""
    if not isinstance(d, dict):
        raise ProfileError("profil%s harus berupa tabel/objek" % asal)
    nama = d.get("name")
    exe = _ambil(d, "executablePath", "executable_path", "executable")
    args = _ambil(d, "argsTemplate", "args_template")
    ext = _ambil(d, "extensions", "supported_extensions")
    for k, v in (("name", nama), ("executablePath", exe), ("argsTemplate", args), ("extensions", ext)):
        if v is None:
            raise ProfileError("profil%s tidak punya '%s'" % (asal, k))
    if not isinstance(nama, str) or not nama.strip():
        raise ProfileError("name%s harus teks" % asal)
    if not isinstance(exe, str) or not exe.strip() or "{" in exe:
        raise ProfileError("executablePath%s harus path/nama program tanpa placeholder" % asal)
    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
        raise ProfileError("argsTemplate%s harus daftar teks" % asal)
    if not any("{input}" in a for a in args):
        raise ProfileError("argsTemplate%s harus memuat {input}" % asal)
    if not isinstance(ext, list) or not ext:
        raise ProfileError("extensions%s harus daftar yang tidak kosong" % asal)
    out_ext = _ambil(d, "outputExtension", "output_extension")
    if out_ext is not None:
        out_ext = _norm_ext(out_ext)
    timeout = _ambil(d, "timeoutSec", "timeout_sec", "timeout", bawaan=DEFAULT_TIMEOUT)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ProfileError("timeoutSec%s harus angka > 0" % asal)
    kategori = d.get("category", "general")
    if not isinstance(kategori, str):
        raise ProfileError("category%s harus teks" % asal)
    kerja = _ambil(d, "workDir", "work_dir")
    if kerja is not None and (not isinstance(kerja, str) or not kerja.strip()):
        raise ProfileError("workDir%s harus teks" % asal)
    if kerja and not os.path.isabs(kerja) and source:
        kerja = os.path.join(os.path.dirname(os.path.abspath(source)), kerja)
    return ToolProfile(name=nama.strip(), executable=exe.strip(), args_template=list(args),
                       extensions=[_norm_ext(e) for e in ext], category=kategori.strip() or "general",
                       output_extension=out_ext, timeout_sec=float(timeout), work_dir=kerja, source=source)


def load_profile(path: str) -> ToolProfile:
    """Muat satu profil .toml atau .json (juga contoh .toml.example)."""
    nama = path.lower()
    try:
        if nama.endswith(".json"):
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        else:
            with open(path, "rb") as f:
                data = tomllib.load(f)
    except (tomllib.TOMLDecodeError, json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ProfileError("profil tidak sah di %s: %s" % (path, e))
    return profile_from_dict(data, source=path)


def load_profiles(directory: str | None = None, strict: bool = False) -> list:
    """Muat semua *.toml dan *.json di folder profil. Profil rusak dilewati (strict=False) atau menimbulkan
    ProfileError."""
    hasil, nama = [], set()
    folder = directory or PROFILES_DIR
    berkas = sorted(glob.glob(os.path.join(folder, "*.toml")) + glob.glob(os.path.join(folder, "*.json")))
    for p in berkas:
        try:
            prof = load_profile(p)
        except ProfileError:
            if strict:
                raise
            continue
        if prof.name in nama:
            if strict:
                raise ProfileError("nama profil ganda: %s" % prof.name)
            continue
        nama.add(prof.name)
        hasil.append(prof)
    return hasil


def get_profile(name: str, profiles) -> ToolProfile | None:
    return next((p for p in profiles if p.name == name), None)


def profiles_for(path: str, profiles, category: str | None = None) -> list:
    return [p for p in profiles if p.matches(path) and (category is None or p.category == category)]


def match_files(profile: ToolProfile, root: str) -> list:
    """Semua file di bawah root (atau root itu sendiri bila berupa file) yang cocok dengan profil."""
    if os.path.isfile(root):
        return [os.path.abspath(root)] if profile.matches(root) else []
    hasil = []
    for akar, dirs, files in os.walk(root):
        dirs.sort()
        for n in sorted(files):
            p = os.path.join(akar, n)
            if profile.matches(p) and os.path.isfile(p):
                hasil.append(os.path.abspath(p))
    return hasil


def build_args(profile: ToolProfile, executable: str, input_path: str, output_path: str | None) -> list:
    args = [executable]
    for a in profile.args_template:
        if "{output}" in a and output_path is None:
            raise ValueError("profil %s butuh {output}" % profile.name)
        args.append(a.replace("{input}", input_path).replace("{output}", output_path or ""))
    return args


def _di_dalam(path: str, folder: str) -> bool:
    p, f = os.path.realpath(path), os.path.realpath(folder)
    return p == f or p.startswith(f.rstrip(os.sep) + os.sep)


def resolve_executable(exe: str, config: RunnerConfig):
    """-> (path, pesan_galat, status). Biner harus ada di folder bin privat / folder yang diizinkan, atau
    (bila boleh) di PATH. Biner di folder bin privat yang belum bisa dijalankan di-chmod 755."""
    if os.path.dirname(exe):
        path = os.path.abspath(exe)
    else:
        path = None
        if config.private_bin_dir and os.path.isfile(os.path.join(config.private_bin_dir, exe)):
            path = os.path.join(config.private_bin_dir, exe)
        elif config.allow_path_lookup:
            path = shutil.which(exe) or None
        if not path:
            return None, "program tidak ditemukan: %s" % exe, "not_found"
    if not os.path.isfile(path):
        return None, "program tidak ditemukan: %s" % exe, "not_found"
    batasan = [d for d in [config.private_bin_dir] + list(config.allowed_dirs or []) if d]
    if os.path.dirname(exe) and batasan and not any(_di_dalam(path, d) for d in batasan):
        return None, "program di luar folder yang diizinkan: %s" % path, "not_allowed"
    if not config.allow_path_lookup and not batasan:
        return None, "belum ada folder program yang diizinkan", "not_allowed"
    if not os.access(path, os.X_OK):
        if config.private_bin_dir and _di_dalam(path, config.private_bin_dir):
            try:
                os.chmod(path, 0o755)
            except OSError as e:
                return None, "chmod 755 gagal untuk %s: %s" % (path, e.strerror), "not_executable"
        if not os.access(path, os.X_OK):
            return None, "program tidak bisa dijalankan (izin eksekusi tidak ada): %s" % path, "not_executable"
    return path, "", ""


PESAN_EXEC_ANDROID = ("Android menolak menjalankan program dari folder data aplikasi yang bisa ditulisi "
                      "(aturan Android 10 ke atas). Program bawaan aplikasi dijalankan dari folder library "
                      "native aplikasi.")


def _potong(teks: str, n: int = MAX_LOG) -> str:
    return teks if len(teks) <= n else "...(dipotong)...\n" + teks[-n:]


def _gabung_log(stdout: str, stderr: str) -> str:
    bagian = []
    if stdout.strip():
        bagian.append(stdout.rstrip())
    if stderr.strip():
        bagian.append("[stderr]\n" + stderr.rstrip())
    return _potong("\n".join(bagian))


def default_output(profile: ToolProfile, input_path: str, output_dir: str, input_root: str | None = None) -> str:
    rel = os.path.relpath(input_path, input_root) if input_root else os.path.basename(input_path)
    if profile.output_extension:
        rel = os.path.splitext(rel)[0] + profile.output_extension
    return os.path.join(output_dir, rel)


def run(profile: ToolProfile, input_path: str, output_path: str | None = None, output_dir: str | None = None,
        timeout: float | None = None, cwd: str | None = None, env: dict | None = None,
        config: RunnerConfig | None = None) -> Result:
    """Jalankan profil untuk satu file. Tidak pernah memakai shell."""
    t0 = time.monotonic()
    config = config or RunnerConfig.default()
    input_path = os.path.abspath(input_path)  # path absolut: nama file tidak bisa terbaca sebagai opsi "-..."
    base = dict(profile=profile.name, input=input_path)

    def gagal(pesan, status="error", **lain):
        return Result(False, None, pesan, _ms(t0), status=status, **base, **lain)

    if not os.path.exists(input_path):
        return gagal("input tidak ada: %s" % input_path)
    if not profile.matches(input_path):
        return gagal("ekstensi tidak cocok dengan profil %s" % profile.name)
    if output_path is None and profile.needs_output:
        if not output_dir:
            return gagal("profil %s butuh output_path atau output_dir" % profile.name)
        output_path = default_output(profile, input_path, output_dir)
    if output_path:
        output_path = os.path.abspath(output_path)
        if output_path == input_path:
            return gagal("output tidak boleh sama dengan input", output=output_path)
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    base["output"] = output_path
    kerja = cwd or profile.work_dir
    if kerja and not os.path.isdir(kerja):
        return gagal("workDir tidak ada: %s" % kerja)
    exe, pesan, status = resolve_executable(profile.executable, config)
    if not exe:
        return gagal(pesan, status)
    args = build_args(profile, exe, input_path, output_path)
    batas = timeout if timeout is not None else profile.timeout_sec
    posix = os.name == "posix"
    try:
        proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                cwd=kerja, env=env, start_new_session=posix)
    except OSError as e:
        pesan = "gagal menjalankan %s: %s" % (profile.executable, e.strerror or e)
        if e.errno == errno.EACCES and _di_android():
            pesan += ". " + PESAN_EXEC_ANDROID
        return gagal(pesan, args=args)
    try:
        out_b, err_b = proc.communicate(timeout=batas)
        status = None
    except subprocess.TimeoutExpired:
        try:
            if posix:
                os.killpg(proc.pid, signal.SIGKILL)  # hentikan juga proses anak
            else:  # pragma: no cover
                proc.kill()
        except (ProcessLookupError, PermissionError):
            proc.kill()
        out_b, err_b = proc.communicate()
        status = "timeout"
    out = out_b.decode("utf-8", errors="replace")
    err = err_b.decode("utf-8", errors="replace")
    log = _gabung_log(out, err)
    if status == "timeout":
        log = (log + "\n" if log else "") + "[timeout] dihentikan setelah %s detik" % batas
        ok = False
    else:
        status = "ok" if proc.returncode == 0 else "failed"
        ok = proc.returncode == 0
    return Result(ok, proc.returncode, log, _ms(t0), status=status, stdout=_potong(out), stderr=_potong(err),
                  args=args, **base)


def run_batch(profile: ToolProfile, input_root: str, output_dir: str | None = None, timeout: float | None = None,
              stop_on_error: bool = False, config: RunnerConfig | None = None) -> list:
    """Jalankan profil untuk semua file cocok di input_root; struktur subfolder dipertahankan di output_dir."""
    hasil = []
    akar = input_root if os.path.isdir(input_root) else os.path.dirname(os.path.abspath(input_root))
    for p in match_files(profile, input_root):
        out = default_output(profile, p, output_dir, akar) if (output_dir and profile.needs_output) else None
        r = run(profile, p, output_path=out, timeout=timeout, config=config)
        hasil.append(r)
        if stop_on_error and not r.ok:
            break
    return hasil


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Jalankan tool CLI eksternal berdasarkan profil TOML.")
    ap.add_argument("--profiles", default=PROFILES_DIR)
    ap.add_argument("--list", action="store_true", help="tampilkan profil yang tersedia")
    ap.add_argument("--profile")
    ap.add_argument("--input")
    ap.add_argument("--output")
    ap.add_argument("--output-dir")
    ap.add_argument("--timeout", type=float)
    ap.add_argument("--bin-dir", help="folder bin privat (biner di sini boleh di-chmod 755)")
    ap.add_argument("--allow-dir", action="append", default=[], help="folder program lain yang diizinkan")
    a = ap.parse_args(argv)
    cfg = RunnerConfig.default()
    if a.bin_dir:
        cfg.private_bin_dir = a.bin_dir
    if a.allow_dir:
        cfg.allowed_dirs = list(a.allow_dir)
    profs = load_profiles(a.profiles)
    if a.list or not a.profile:
        for p in profs:
            print("%-20s %-10s %s  %s" % (p.name, p.category, p.executable, " ".join(p.extensions)))
        return 0
    prof = get_profile(a.profile, profs)
    if not prof:
        print("profil tidak ditemukan: %s" % a.profile, file=sys.stderr)
        return 2
    if not a.input:
        print("--input wajib", file=sys.stderr)
        return 2
    if os.path.isdir(a.input):
        hasil = run_batch(prof, a.input, a.output_dir, a.timeout, config=cfg)
    else:
        hasil = [run(prof, a.input, a.output, a.output_dir, a.timeout, config=cfg)]
    for r in hasil:
        print("[%s] %s -> %s" % (r.status, r.input, r.output or "-"))
        if not r.ok and r.log:
            print(r.log)
    return 0 if hasil and all(r.ok for r in hasil) else 1


if __name__ == "__main__":
    sys.exit(main())
