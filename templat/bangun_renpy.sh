#!/usr/bin/env bash
# NgertiGame: bangun APK templat Ren'Py (proyek kosong) untuk satu versi Ren'Py, tanpa launcher GUI.
#
#   bash templat/bangun_renpy.sh <versi> <folder_keluar>
#
# Hasil: <folder_keluar>/renpy-<versi>.apk
#
# Butuh: curl, tar, unzip, python3, Android SDK (ANDROID_HOME/ANDROID_SDK_ROOT berisi
# cmdline-tools/latest), JDK yang diminta RAPT versi itu (JAVA_HOME_<n>_X64 seperti di runner
# GitHub, atau JAVA_HOME). Ren'Py SDK dan RAPT diunduh dari www.renpy.org.
#
# Isi templat: mesin Ren'Py + game kosong + tl_indonesia_loader.rpyc (loader terjemahan NgertiGame
# yang sudah dikompilasi, karena Ren'Py di Android hanya memuat .rpyc). Aplikasi mengganti
# assets/x-game/ dengan folder game/ milik game saat membuat APK.
set -euo pipefail

VERSI="${1:?versi Ren\'Py, mis. 8.3.7}"
KELUAR="$(mkdir -p "${2:?folder keluar}" && cd "$2" && pwd)"
[[ "$VERSI" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ ]] || { echo "Versi Ren'Py tidak sah: $VERSI" >&2; exit 2; }
REPO="$(cd "$(dirname "$0")/.." && pwd)"
KERJA="${KERJA:-$(mktemp -d)}"
mkdir -p "$KERJA"
cd "$KERJA"

unduh() {  # url tujuan
  local i
  for i in 1 2 3 4; do
    curl -fsSL --retry 3 -o "$2" "$1" && return 0
    sleep $((i * 5))
  done
  echo "Gagal mengunduh $1" >&2
  return 1
}

DL="https://www.renpy.org/dl/$VERSI"
SDK="$KERJA/renpy-$VERSI-sdk"
if [ ! -d "$SDK/rapt" ]; then
  echo "== Mengunduh Ren'Py $VERSI SDK + RAPT"
  unduh "$DL/renpy-$VERSI-sdk.tar.bz2" sdk.tar.bz2
  unduh "$DL/renpy-$VERSI-rapt.zip" rapt.zip
  tar xjf sdk.tar.bz2
  (cd "$SDK" && unzip -q -o ../rapt.zip)
  rm -f sdk.tar.bz2 rapt.zip
fi
RAPT="$SDK/rapt"
[ -f "$RAPT/buildlib/rapt/build.py" ] || { echo "RAPT tidak ditemukan di $RAPT" >&2; exit 1; }

# ---- JDK yang diminta RAPT ----
JDK=$(grep -oE '^jdk_requirement *= *[0-9]+' "$RAPT/buildlib/rapt/plat.py" | grep -oE '[0-9]+$' || true)
[ -n "$JDK" ] || JDK=8          # RAPT lama (7.x): CheckJDK8
var="JAVA_HOME_${JDK}_X64"
if [ -n "${!var:-}" ]; then
  export JAVA_HOME="${!var}"
elif [ -d "/usr/lib/jvm/java-$JDK-openjdk-amd64" ]; then
  export JAVA_HOME="/usr/lib/jvm/java-$JDK-openjdk-amd64"
else
  # Gradle lama di RAPT tidak jalan dengan Java yang jauh lebih baru: jangan pakai JDK lain diam-diam.
  echo "JDK $JDK tidak ditemukan (JAVA_HOME_${JDK}_X64 atau /usr/lib/jvm/java-$JDK-openjdk-amd64); RAPT versi ini butuh JDK $JDK." >&2
  exit 1
fi
echo "== JDK diminta: $JDK · JAVA_HOME=${JAVA_HOME:-(tidak diatur)}"
"${JAVA_HOME:+$JAVA_HOME/bin/}java" -version 2>&1 | grep -i version || true

# ---- Android SDK: pakai yang sudah ada (sdk.txt didukung RAPT 7.4+) ----
ASDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
[ -n "$ASDK" ] && [ -d "$ASDK" ] || { echo "ANDROID_HOME belum diatur" >&2; exit 1; }
echo "$ASDK" > "$RAPT/sdk.txt"
[ -e "$RAPT/Sdk" ] || ln -s "$ASDK" "$RAPT/Sdk"
SM="$ASDK/cmdline-tools/latest/bin/sdkmanager"
[ -x "$SM" ] || SM=$(ls -d "$ASDK"/cmdline-tools/*/bin/sdkmanager 2>/dev/null | head -1)
paket=$(grep -oE '"(platforms;android-[0-9]+|build-tools;[0-9.]+|platform-tools|ndk;[0-9.]+)"' \
          "$RAPT/buildlib/rapt/install_sdk.py" | tr -d '"' | sort -u | tr '\n' ' ')
echo "== Paket Android SDK: $paket"
# sdkmanager baru butuh Java 17+, sedangkan RAPT 7.x butuh JDK 8: jalankan dengan Java terbaru yang ada.
JAVA_SM="${JAVA_HOME_21_X64:-${JAVA_HOME_17_X64:-}}"
[ -n "$JAVA_SM" ] || JAVA_SM=$(ls -d /usr/lib/jvm/java-2[1-9]-openjdk-amd64 /usr/lib/jvm/java-17-openjdk-amd64 2>/dev/null | head -1 || true)
yes | JAVA_HOME="${JAVA_SM:-${JAVA_HOME:-}}" "$SM" --sdk_root="$ASDK" --licenses >/dev/null 2>&1 || true
# shellcheck disable=SC2086
JAVA_HOME="${JAVA_SM:-${JAVA_HOME:-}}" "$SM" --sdk_root="$ASDK" $paket > /dev/null

# ---- Proyek kosong ----
P="$KERJA/ngerti_templat"
rm -rf "$P"
mkdir -p "$P/game"
python3 - "$REPO" "$P" <<'PY'
import json, os, sys
repo, p = sys.argv[1], sys.argv[2]
sys.path.insert(0, repo)
import penerjemah as T
g = os.path.join(p, "game")
open(os.path.join(g, "script.rpy"), "w", encoding="utf-8").write(
    'label start:\n    "NgertiGame: templat Ren\'Py (isi game belum dipasang)."\n    return\n')
open(os.path.join(g, "options.rpy"), "w", encoding="utf-8").write(
    'define config.name = "NgertiRenPy"\ndefine build.name = "NgertiRenPy"\ndefine config.version = "1.0"\n')
# Loader terjemahan NgertiGame: isi sama persis dengan yang ditulis aplikasi (renpy_inject).
open(os.path.join(g, T.RPY_LOADER), "w", encoding="utf-8").write(T.RPY_LOADER_ISI)
open(os.path.join(g, T.RPY_DATA), "w", encoding="utf-8").write("{}")
konf = {"package": "com.ngertigame.templatrenpy", "name": "NgertiRenPy", "icon_name": "NgertiRenPy",
        "version": "1.0", "numeric_version": 1, "orientation": "sensorLandscape", "permissions": ["VIBRATE"],
        "store": "none", "update_icons": True, "update_always": True, "update_keystores": True,
        "expansion": False, "layout": None, "source": False, "include_pil": False, "include_sqlite": False,
        "heap_size": None, "google_play_key": None, "google_play_salt": None}
for nm in ("android.json", ".android.json"):
    json.dump(konf, open(os.path.join(p, nm), "w"), indent=4, sort_keys=True)
PY

# ---- Kunci tanda tangan (templat saja: aplikasi menandatangani ulang APK hasil) ----
buat_kunci() {
  [ -f "$1" ] || "${JAVA_HOME:+$JAVA_HOME/bin/}keytool" -genkey -keystore "$1" -alias android -keyalg RSA \
    -keysize 2048 -keypass android -storepass android -dname "CN=NgertiGame" -validity 20000 >/dev/null 2>&1
}
for k in android bundle; do
  # RAPT 8.x (ada rapt/keys.py) mencari kunci di folder proyek; RAPT lama di folder rapt. Jangan taruh
  # kunci di proyek untuk RAPT lama: launcher 7.x ikut mengemasnya ke assets.
  [ -f "$RAPT/buildlib/rapt/keys.py" ] && buat_kunci "$P/$k.keystore"
  buat_kunci "$RAPT/$k.keystore"
done
mkdir -p "$RAPT/project"
for f in local bundle; do
  ks=android; [ "$f" = bundle ] && ks=bundle
  {
    echo "key.alias=android"
    echo "key.store.password=android"
    echo "key.alias.password=android"
    echo "key.store=$RAPT/$ks.keystore"
  } > "$RAPT/project/$f.properties"
done

# ---- Bangun ----
echo "== Membangun APK Ren'Py $VERSI"
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy RAPT_NO_TERMS=1
# Runner GitHub menyetel ANDROID_NDK_HOME ke NDK baru; Gradle Android lama di RAPT (7.x, 8.0, 8.1) lalu
# meminta NDK persis versinya untuk strip simbol dan gagal. Tanpa NDK, strip dilewati (pustaka RAPT sudah jadi).
unset ANDROID_NDK_HOME ANDROID_NDK_ROOT ANDROID_NDK ANDROID_NDK_LATEST_HOME NDK_HOME
HASIL="$KERJA/hasil_apk"
# APK sisa build sebelumnya (KERJA dipakai ulang) jangan sampai dianggap hasil build ini.
rm -rf "$HASIL"; rm -f "$RAPT"/bin/*.apk
# Maven Central lewat cermin Google (lihat templat/gradle/cermin_maven.gradle). Init script dipasang di
# GRADLE_USER_HOME selama build lalu dihapus lagi. Matikan dengan NGERTI_CERMIN_MAVEN=0.
if [ "${NGERTI_CERMIN_MAVEN:-1}" != 0 ]; then
  INIT_CERMIN="${GRADLE_USER_HOME:-$HOME/.gradle}/init.d/ngerti_cermin_maven.gradle"
  mkdir -p "$(dirname "$INIT_CERMIN")"
  cp "$REPO/templat/gradle/cermin_maven.gradle" "$INIT_CERMIN"
  trap 'rm -f "$INIT_CERMIN"' EXIT
  echo "== Maven Central lewat cermin Google"
fi
bangun() {
  set +e
  (cd "$SDK" && ./renpy.sh launcher android_build "$P" --destination "$HASIL") 2>&1 \
    | tr '\r' '\n' | grep -v -E '^(Writing|Building|Scanning|Copying) .* - [0-9]+ of [0-9]+' | tee "$KERJA/log_bangun.txt" | tail -60
  set -e
}
bangun
# Android SDK runner berisi folder ndk/ versi baru; Gradle lama lalu meminta NDK persis versinya
# (mis. 21.3.6528147) untuk strip simbol. Pasang versi yang diminta, lalu bangun ulang sekali.
# Pembacanya ada di templat/versi_ndk.sh (diuji di tests/tes_templat_renpy.py).
. "$REPO/templat/versi_ndk.sh"
NDKV=$(versi_ndk_diminta "$KERJA/log_bangun.txt")
if [ -n "$NDKV" ]; then
  echo "== Memasang NDK $NDKV yang diminta Gradle, lalu bangun ulang"
  JAVA_HOME="${JAVA_SM:-${JAVA_HOME:-}}" "$SM" --sdk_root="$ASDK" "ndk;$NDKV" > /dev/null
  rm -rf "$HASIL"; rm -f "$RAPT"/bin/*.apk
  bangun
fi
grep -q "BUILD SUCCESSFUL" "$KERJA/log_bangun.txt" || { echo "Gradle gagal (lihat $KERJA/log_bangun.txt)" >&2; exit 1; }
APK=$(ls -S "$HASIL"/*.apk "$RAPT"/bin/*.apk 2>/dev/null | grep -v -- '-debug' | head -1 || true)
[ -n "$APK" ] || { echo "APK tidak dihasilkan (lihat $KERJA/log_bangun.txt)" >&2; exit 1; }
python3 - "$APK" "$VERSI" <<'PY'
import json, sys, time, zipfile
# Penanda templat (dibaca aplikasi). Tanda tangan bawaan jadi tidak berlaku: aplikasi selalu
# menandatangani ulang APK hasil porting.
with zipfile.ZipFile(sys.argv[1], "a") as z:
    z.writestr("assets/ngerti_templat.json", json.dumps({"engine": "renpy", "versi": sys.argv[2],
               "dibuat": time.strftime("%Y-%m-%d")}))
nm = zipfile.ZipFile(sys.argv[1]).namelist()
bocor = [n for n in nm if n.startswith("assets/") and n.endswith(".keystore")]
assert not bocor, "kunci ikut terkemas: %s" % bocor
assert "assets/x-game/x-tl_indonesia_loader.rpyc" in nm, "loader terjemahan belum terkompilasi"
assert "assets/private.mp3" in nm
print("Isi templat OK:", len(nm), "berkas")
PY
cp "$APK" "$KELUAR/renpy-$VERSI.apk"
echo "== Selesai: $KELUAR/renpy-$VERSI.apk ($(du -h "$KELUAR/renpy-$VERSI.apk" | cut -f1))"
