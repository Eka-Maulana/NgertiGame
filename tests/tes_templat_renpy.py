"""Uji alat alur Templat Ren'Py tanpa membangun APK:
1. templat/versi_ndk.sh membaca versi NDK yang diminta Gradle dari log build (tanpa titik akhir kalimat).
2. Langkah unggah di .github/workflows/templat-renpy.yml memberi pesan jelas bila tidak ada templat
   yang berhasil dibangun, dan tetap mengunggah bila ada APK (gh diganti tiruan).
Pakai: python tests/tes_templat_renpy.py <folder_kerja>"""
import os, re, sys, shutil, subprocess
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NDK_SH = os.path.join(AKAR, "templat", "versi_ndk.sh")
ALUR = os.path.join(AKAR, ".github", "workflows", "templat-renpy.yml")


def versi_ndk(isi_log):
    """Jalankan versi_ndk_diminta di bawah set -euo pipefail seperti di bangun_renpy.sh."""
    log = os.path.join(R, "log_bangun.txt")
    if isi_log is None:
        if os.path.exists(log):
            os.remove(log)
    else:
        with open(log, "w", encoding="utf-8") as f:
            f.write(isi_log)
    r = subprocess.run(["bash", "-c", 'set -euo pipefail; . "$1"; v=$(versi_ndk_diminta "$2"); printf "[%s]" "$v"',
                        "_", NDK_SH, log], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout[1:-1]


# 1) pembaca versi NDK
LOG_GAGAL = ("> Task :renpyandroid:stripReleaseDebugSymbols FAILED\n"
             "FAILURE: Build failed with an exception.\n"
             "Execution failed for task ':renpyandroid:stripReleaseDebugSymbols'.\n"
             "> No version of NDK matched the requested version 21.3.6528147. Versions available locally: "
             "27.3.13750724, 29.0.14206865, 30.0.16248370\n"
             "BUILD FAILED in 33s\n")
assert versi_ndk(LOG_GAGAL) == "21.3.6528147"                       # titik akhir kalimat tidak ikut
assert versi_ndk(LOG_GAGAL.replace("21.3.6528147.", "21.3.6528147")) == "21.3.6528147"
assert versi_ndk(LOG_GAGAL.replace("21.3.6528147", "25")) == "25"  # versi satu angka
assert versi_ndk(LOG_GAGAL + LOG_GAGAL.replace("21.3.6528147", "22.1.7171670")) == "21.3.6528147"  # yang pertama
assert versi_ndk("BUILD SUCCESSFUL in 2m 3s\n") == ""               # tidak diminta: kosong
assert versi_ndk("") == ""
assert versi_ndk(None) == ""                                         # log tidak ada: kosong, tidak gagal
sk = open(os.path.join(AKAR, "templat", "bangun_renpy.sh"), encoding="utf-8").read()
assert 'templat/versi_ndk.sh"' in sk and 'NDKV=$(versi_ndk_diminta "$KERJA/log_bangun.txt")' in sk
print("  ok: versi NDK dibaca dari log Gradle (titik akhir dibuang, kosong bila tidak diminta)")

# 2) langkah unggah: ambil blok run-nya dari berkas alur
alur = open(ALUR, encoding="utf-8").read()
m = re.search(r"- name: Unggah ke rilis templat-renpy\n(?:[ \t]+[^\n]*\n)*?([ \t]+)run: \|\n((?:\1[ \t]+[^\n]*\n|[ \t]*\n)+)", alur)
assert m, "langkah Unggah ke rilis templat-renpy tidak ditemukan"
ind = len(m.group(1)) + 2
skrip = "".join(b[ind:] if len(b) > ind else "\n" for b in m.group(2).splitlines(True))
skrip = skrip.replace("${{ needs.bangun.result }}", "failure")
assert "${{" not in skrip, "ekspresi alur yang tidak diganti: " + skrip

bin_tiruan = os.path.join(R, "bin")
os.makedirs(bin_tiruan)
catatan_gh = os.path.join(R, "gh.log")
with open(os.path.join(bin_tiruan, "gh"), "w") as f:
    f.write('#!/usr/bin/env bash\necho "$*" >> "%s"\nexit 0\n' % catatan_gh)
os.chmod(os.path.join(bin_tiruan, "gh"), 0o755)


def unggah(siapkan):
    d = os.path.join(R, "jalan_" + siapkan)
    os.makedirs(d)
    if siapkan in ("kosong", "ada"):
        os.makedirs(os.path.join(d, "keluar"))
    if siapkan == "ada":
        for n in ("renpy-8.3.7.apk", "renpy-8.3.7.apk.sha256"):
            open(os.path.join(d, "keluar", n), "w").write("x")
    if os.path.exists(catatan_gh):
        os.remove(catatan_gh)
    env = dict(os.environ, PATH=bin_tiruan + os.pathsep + os.environ.get("PATH", ""), GITHUB_SHA="abc123")
    r = subprocess.run(["bash", "-e", "-c", skrip], cwd=d, env=env, capture_output=True, text=True)
    gh = open(catatan_gh).read() if os.path.exists(catatan_gh) else ""
    return r.returncode, r.stdout + r.stderr, gh


for keadaan in ("tanpa_folder", "kosong"):
    kode, out, gh = unggah(keadaan)
    assert kode == 1, (keadaan, kode, out)
    assert "::error::Tidak ada templat yang berhasil dibangun (hasil job bangun: failure)" in out, out
    assert "No such file" not in out and "cannot access" not in out, out
    assert gh == "", "gh tidak boleh dipanggil bila tidak ada APK: " + gh
kode, out, gh = unggah("ada")
assert kode == 0, out
assert "release upload templat-renpy keluar/renpy-8.3.7.apk keluar/renpy-8.3.7.apk.sha256 --clobber" in gh, gh
print("  ok: unggah memberi pesan jelas bila semua versi gagal, dan tetap mengunggah bila ada APK")
print("LULUS")
