"""Uji alat alur Templat Ren'Py tanpa membangun APK:
1. templat/versi_ndk.sh membaca versi NDK yang diminta Gradle dari log build (tanpa titik akhir kalimat).
Pakai: python tests/tes_templat_renpy.py <folder_kerja>"""
import os, re, sys, shutil, subprocess
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NDK_SH = os.path.join(AKAR, "templat", "versi_ndk.sh")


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

print("LULUS")
