"""Uji core/external_tool_runner dengan CLI dummy (skrip Python kecil) dan profil TOML/JSON buatan tes.
Pakai: python tests/tes_external_tool_runner.py <folder_kerja>"""
import os, shutil, stat, sys, tempfile
R = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="tes_runner_"))
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R)
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import core.external_tool_runner as T


def tulis(p, isi):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(isi)


# CLI dummy: salin input ke output dengan huruf besar; mode khusus lewat nama file input
cli = os.path.join(R, "alat", "cli_dummy")
tulis(cli, """#!%s
import os, sys, time
args = sys.argv[1:]
if "cwd" in args[args.index("-i") + 1]:
    print("cwd=" + os.getcwd())
src, dst = args[args.index("-i") + 1], args[args.index("-o") + 1]
if "gagal" in src:
    print("ada masalah", file=sys.stderr); sys.exit(3)
if "lambat" in src:
    time.sleep(30)
data = open(src, encoding="utf-8").read()
open(dst, "w", encoding="utf-8").write(data.upper())
print("selesai:", len(data), "karakter")
""" % sys.executable)
os.chmod(cli, os.stat(cli).st_mode | stat.S_IXUSR)

prof_dir = os.path.join(R, "profiles")
tulis(os.path.join(prof_dir, "dummy.toml"), """
name = "dummy_besar"
category = "teks"
executable = %r
args_template = ["-i", "{input}", "-o", "{output}"]
extensions = [".txt", "MD"]
timeout_sec = 5
output_extension = ".out"
""" % cli)
tulis(os.path.join(prof_dir, "rusak.toml"), "name = [tidak sah")
tulis(os.path.join(prof_dir, "tanpa_input.toml"),
      'name = "x"\nexecutable = "x"\nargs_template = ["{output}"]\nextensions = [".a"]\n')
tulis(os.path.join(prof_dir, "tidak_ada.toml"),
      'name = "program_hilang"\nexecutable = "program-yang-pasti-tidak-ada-123"\n'
      'args_template = ["{input}"]\nextensions = ["*"]\n')

# 1. Muat profil: yang rusak dilewati, strict menimbulkan galat
profs = T.load_profiles(prof_dir)
assert sorted(p.name for p in profs) == ["dummy_besar", "program_hilang"], [p.name for p in profs]
try:
    T.load_profiles(prof_dir, strict=True)
    raise AssertionError("strict seharusnya galat")
except T.ProfileError:
    pass
p = T.get_profile("dummy_besar", profs)
assert p.category == "teks" and p.timeoutSec == 5 and p.extensions == [".txt", ".md"] and p.needs_output
assert p.executablePath == cli and p.argsTemplate == ["-i", "{input}", "-o", "{output}"]
assert T.get_profile("program_hilang", profs).category == "general"

# 2. Contoh skema fiktif di repo terbaca, tapi tidak ikut dimuat otomatis (.toml.example)
contoh = T.load_profile(os.path.join(REPO, "profiles", "external_tool_contoh.toml.example"))
assert contoh.name == "external_tool_contoh" and contoh.timeoutSec == 300 and contoh.extensions == [".xp3", ".arc"]
assert contoh.category == "vn_archive"
assert all(q.name != "external_tool_contoh" for q in T.load_profiles(os.path.join(REPO, "profiles")))

# 3. Pencocokan file
src = os.path.join(R, "masuk")
tulis(os.path.join(src, "a.txt"), "halo")
tulis(os.path.join(src, "sub", "b.MD"), "dunia")
tulis(os.path.join(src, "c.png"), "bukan teks")
cocok = [os.path.relpath(x, src).replace(os.sep, "/") for x in T.match_files(p, src)]
assert cocok == ["a.txt", "sub/b.MD"], cocok
assert [q.name for q in T.profiles_for("x.TXT", profs)] == ["dummy_besar", "program_hilang"]
assert [q.name for q in T.profiles_for("x.txt", profs, category="teks")] == ["dummy_besar"]

# 4. Jalankan satu file
out = os.path.join(R, "keluar", "a.hasil")
r = T.run(p, os.path.join(src, "a.txt"), out)
assert r.ok and r.exitCode == 0 and r.status == "ok", r
assert isinstance(r.elapsedMs, int) and r.elapsedMs >= 0
assert "selesai: 4 karakter" in r.log and open(out).read() == "HALO"
ok, exitCode, log, elapsedMs = r.ok, r.exitCode, r.log, r.elapsedMs
assert r.args[0].endswith("cli_dummy") and r.args[2] == os.path.join(src, "a.txt")

# 5. Batch: struktur folder dipertahankan, ekstensi keluaran dari profil
hasil = T.run_batch(p, src, os.path.join(R, "batch"))
assert [x.ok for x in hasil] == [True, True]
assert open(os.path.join(R, "batch", "sub", "b.out")).read() == "DUNIA"
assert not os.path.exists(os.path.join(R, "batch", "c.out"))

# 6. Gagal (kode keluar bukan 0): stderr tertangkap
tulis(os.path.join(src, "gagal.txt"), "x")
r = T.run(p, os.path.join(src, "gagal.txt"), output_dir=os.path.join(R, "keluar"))
assert not r.ok and r.exitCode == 3 and r.status == "failed" and "ada masalah" in r.log and "ada masalah" in r.stderr

# 7. Timeout
tulis(os.path.join(src, "lambat.txt"), "x")
r = T.run(p, os.path.join(src, "lambat.txt"), output_dir=os.path.join(R, "keluar"), timeout=1)
assert not r.ok and r.status == "timeout" and "timeout" in r.log and r.elapsedMs < 20000, r

# 8. Program tidak ada, ekstensi tidak cocok, input tidak ada, output wajib
r = T.run(T.get_profile("program_hilang", profs), os.path.join(src, "a.txt"))
assert not r.ok and r.status == "not_found" and r.exitCode is None
r = T.run(p, os.path.join(src, "c.png"), output_dir=R)
assert not r.ok and r.status == "error"
r = T.run(p, os.path.join(src, "tidak_ada.txt"), output_dir=R)
assert not r.ok and r.status == "error"
r = T.run(p, os.path.join(src, "a.txt"))
assert not r.ok and r.status == "error" and "output" in r.log
r = T.run(p, os.path.join(src, "a.txt"), os.path.join(src, "a.txt"))
assert not r.ok and r.status == "error"

# 9. Tanpa shell: karakter shell dalam nama file diteruskan apa adanya
aneh = os.path.join(src, "x; echo bocor $(id).txt")
tulis(aneh, "aman")
r = T.run(p, aneh, os.path.join(R, "keluar", "aneh.out"))
assert r.ok and "bocor" not in r.stdout.replace(aneh, "") and open(os.path.join(R, "keluar", "aneh.out")).read() == "AMAN"

# 9b. Profil JSON gaya Android (camelCase), workDir, folder bin privat + chmod 755, folder yang diizinkan
bin_privat = os.path.join(R, "files", "bin")
os.makedirs(bin_privat)
cli_privat = os.path.join(bin_privat, "cli_dummy")
shutil.copy(cli, cli_privat)
os.chmod(cli_privat, 0o644)                       # belum bisa dijalankan
os.makedirs(os.path.join(R, "profil_json", "kerja"))
import json
json.dump({"name": "dummy_android", "category": "teks", "executablePath": cli_privat,
           "argsTemplate": ["-i", "{input}", "-o", "{output}"], "extensions": [".txt"], "timeoutSec": 7,
           "workDir": "kerja", "outputExtension": ".out"},
          open(os.path.join(R, "profil_json", "android.json"), "w"))
pj = T.load_profiles(os.path.join(R, "profil_json"), strict=True)
assert [q.name for q in pj] == ["dummy_android"] and pj[0].timeoutSec == 7
assert pj[0].workDir == os.path.join(R, "profil_json", "kerja")
cfg = T.RunnerConfig(private_bin_dir=bin_privat, allow_path_lookup=False)
tulis(os.path.join(src, "cwd.txt"), "x")
r = T.run(pj[0], os.path.join(src, "cwd.txt"), output_dir=os.path.join(R, "keluar_android"), config=cfg)
assert r.ok, r
assert os.stat(cli_privat).st_mode & 0o777 == 0o755, oct(os.stat(cli_privat).st_mode)
assert "cwd=" + os.path.realpath(os.path.join(R, "profil_json", "kerja")) in r.stdout, r.stdout
assert open(os.path.join(R, "keluar_android", "cwd.out")).read() == "X"
# nama program saja: dicari di folder bin privat, tidak di PATH
r = T.run(T.profile_from_dict({"name": "n", "executablePath": "cli_dummy", "argsTemplate": ["-i", "{input}", "-o",
          "{output}"], "extensions": [".txt"]}), os.path.join(src, "a.txt"), os.path.join(R, "keluar", "n.out"),
          config=cfg)
assert r.ok, r
r = T.run(T.profile_from_dict({"name": "n", "executablePath": "python3", "argsTemplate": ["{input}"],
          "extensions": [".txt"]}), os.path.join(src, "a.txt"), config=cfg)
assert r.status == "not_found", r
# biner di luar folder yang diizinkan ditolak; di folder yang diizinkan tapi bukan bin privat: tidak di-chmod
r = T.run(p, os.path.join(src, "a.txt"), os.path.join(R, "keluar", "luar.out"), config=cfg)
assert not r.ok and r.status == "not_allowed", r
izin = os.path.join(R, "izin")
os.makedirs(izin)
cli_izin = os.path.join(izin, "cli_dummy")
shutil.copy(cli, cli_izin)
os.chmod(cli_izin, 0o644)
prof_izin = T.profile_from_dict({"name": "i", "executablePath": cli_izin, "argsTemplate": ["-i", "{input}", "-o",
                                 "{output}"], "extensions": [".txt"]})
cfg2 = T.RunnerConfig(private_bin_dir=bin_privat, allowed_dirs=[izin], allow_path_lookup=False)
r = T.run(prof_izin, os.path.join(src, "a.txt"), os.path.join(R, "keluar", "izin.out"), config=cfg2)
assert not r.ok and r.status == "not_executable" and os.stat(cli_izin).st_mode & 0o777 == 0o644, r
os.chmod(cli_izin, 0o755)
assert T.run(prof_izin, os.path.join(src, "a.txt"), os.path.join(R, "keluar", "izin.out"), config=cfg2).ok
r = T.run(T.profile_from_dict({"name": "w", "executablePath": cli_privat, "argsTemplate": ["{input}"],
          "extensions": [".txt"], "workDir": os.path.join(R, "tidak_ada")}), os.path.join(src, "a.txt"), config=cfg)
assert not r.ok and "workDir" in r.log

# 9c. CLI dummy native (ELF) bila ada compiler C: dikompilasi ke bin privat tanpa izin eksekusi
cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
if cc:
    import subprocess
    c_src = os.path.join(R, "elf_dummy.c")
    tulis(c_src, """#include <stdio.h>
int main(int argc, char **argv) {
    if (argc < 3) return 2;
    FILE *i = fopen(argv[1], "rb"), *o = fopen(argv[2], "wb");
    if (!i || !o) return 4;
    int c, n = 0;
    while ((c = fgetc(i)) != EOF) { fputc(c, o); n++; }
    printf("salin %d byte\\n", n);
    return 0;
}
""")
    elf = os.path.join(bin_privat, "elf_dummy")
    if subprocess.run([cc, "-O1", "-o", elf, c_src], capture_output=True).returncode == 0:
        os.chmod(elf, 0o600)
        assert open(elf, "rb").read(4) == b"\x7fELF"
        pe = T.profile_from_dict({"name": "elf", "category": "uji", "executablePath": elf,
                                  "argsTemplate": ["{input}", "{output}"], "extensions": [".txt"], "timeoutSec": 10})
        r = T.run(pe, os.path.join(src, "a.txt"), os.path.join(R, "keluar", "elf.out"), config=cfg)
        assert r.ok and r.exitCode == 0 and "salin 4 byte" in r.log, r
        assert open(os.path.join(R, "keluar", "elf.out")).read() == "halo"
        print("CLI ELF dummy diuji")

# 10. Profil tidak sah ditolak
for d in ({"name": "a", "executable": "{input}", "args_template": ["{input}"], "extensions": [".a"]},
          {"name": "a", "executable": "x", "args_template": "{input}", "extensions": [".a"]},
          {"name": "a", "executable": "x", "args_template": ["{input}"], "extensions": []},
          {"name": "a", "executable": "x", "args_template": ["{input}"], "extensions": [".a"], "timeout_sec": 0}):
    try:
        T.profile_from_dict(d)
        raise AssertionError("seharusnya ditolak: %r" % d)
    except T.ProfileError:
        pass

# 11. CLI modul
assert T.main(["--profiles", prof_dir, "--list"]) == 0
assert T.main(["--profiles", prof_dir, "--profile", "dummy_besar", "--input", os.path.join(src, "a.txt"),
               "--output", os.path.join(R, "keluar", "cli.out")]) == 0
assert open(os.path.join(R, "keluar", "cli.out")).read() == "HALO"

# 12. Tidak ada logika kripto/dekripsi di runner
teks = open(T.__file__, encoding="utf-8").read().lower()
for kata in ("import hashlib", "import cryptography", "from cryptography", "crypto import", "def decrypt", "def dekrip", "shell=true", " ^= "):
    assert kata not in teks, kata
print("LULUS tes_external_tool_runner")
