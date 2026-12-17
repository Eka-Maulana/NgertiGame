# NgertiGame: baca versi NDK yang diminta Gradle dari log build.
#
#   . templat/versi_ndk.sh; versi_ndk_diminta <log_bangun.txt>
#
# Gradle Android lama di RAPT (7.x, 8.0, 8.1) gagal dengan pesan seperti
#   No version of NDK matched the requested version 21.3.6528147. Versions available locally: 27.3...
# Fungsi ini mencetak 21.3.6528147 saja (tanpa titik akhir kalimat), atau tidak mencetak apa pun
# bila pesan itu tidak ada. Selalu keluar 0 agar aman di bawah set -euo pipefail.
versi_ndk_diminta() {
  grep -oE 'No version of NDK matched the requested version [0-9]+(\.[0-9]+)*' "$1" 2>/dev/null \
    | head -1 | grep -oE '[0-9]+(\.[0-9]+)*$' || true
}
