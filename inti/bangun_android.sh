#!/usr/bin/env bash
# Membangun inti Rust (libngerti_core.so) untuk Android dengan linker NDK (dipakai GitHub Actions).
#   bash inti/bangun_android.sh <abi> <folder_keluaran>
#   abi: arm64-v8a | armeabi-v7a | host (uji lokal di PC/Termux: cukup 'cargo build --release')
# Variabel: ANDROID_NDK_HOME (atau ANDROID_NDK_LATEST_HOME), API (bawaan 24).
set -euo pipefail
ABI="${1:?abi}"
KELUAR="$(mkdir -p "${2:?folder keluaran}" && cd "$2" && pwd)"
API="${API:-24}"
SINI="$(cd "$(dirname "$0")" && pwd)"
if [ "$ABI" = host ]; then
  (cd "$SINI" && cargo build --release)
  cp "$SINI/target/release/libngerti_core.so" "$KELUAR/"
  exit 0
fi
NDK="${ANDROID_NDK_HOME:-${ANDROID_NDK_LATEST_HOME:-}}"
[ -d "$NDK" ] || { echo "ANDROID_NDK_HOME belum diatur"; exit 1; }
TC="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
case "$ABI" in
  arm64-v8a)   T=aarch64-linux-android;     CC="$TC/aarch64-linux-android$API-clang" ;;
  armeabi-v7a) T=armv7-linux-androideabi;   CC="$TC/armv7a-linux-androideabi$API-clang" ;;
  *) echo "abi tidak dikenal: $ABI"; exit 1 ;;
esac
rustup target add "$T"
VAR="CARGO_TARGET_$(echo "$T" | tr 'a-z-' 'A-Z_')_LINKER"
export "$VAR=$CC"
export "CC_${T//-/_}=$CC" "AR_${T//-/_}=$TC/llvm-ar"
(cd "$SINI" && cargo build --release --target "$T")
cp "$SINI/target/$T/release/libngerti_core.so" "$KELUAR/"
ls -l "$KELUAR"
