#!/usr/bin/env bash
# PERCOBAAN: aktivasi lisensi Unity Personal tanpa Unity Hub (hanya email + kata sandi), di dalam image unityci/editor.
# Dipanggil alur templat-unity.yml bila secret UNITY_LICENSE kosong.
#   aktivasi_unity.sh <versi_unity> <folder_hasil>
# Butuh env UNITY_EMAIL, UNITY_PASSWORD. Bila berhasil: <folder_hasil>/Unity_lic.ulf dibuat (tidak pernah dicetak ke log).
# Semua yang dicoba & hasilnya ditulis ke <folder_hasil>/laporan.txt (tanpa kata sandi).
set -u
VERSI="$1"
HASIL="$(cd "$2" && pwd)"
LAPORAN="$HASIL/laporan.txt"
: > "$LAPORAN"
lapor() { echo "$*" | tee -a "$LAPORAN"; }

IMAGE=""
for tag in "ubuntu-$VERSI-android-3" "ubuntu-$VERSI-base-3"; do
  if docker pull -q "unityci/editor:$tag" >/dev/null 2>&1; then IMAGE="unityci/editor:$tag"; break; fi
done
if [ -z "$IMAGE" ]; then
  lapor "Image Unity $VERSI tidak ditemukan di Docker Hub (unityci/editor). Versi ini tidak bisa dibangun di CI."
  exit 2
fi
lapor "Image: $IMAGE"

# Di dalam kontainer: coba beberapa cara, salin berkas lisensi bila muncul. Kata sandi hanya lewat env.
docker run --rm -e UNITY_EMAIL -e UNITY_PASSWORD -v "$HASIL:/hasil" "$IMAGE" bash -c '
  set +e
  touch /tmp/mulai_aktivasi
  lapor() { echo "$*" >> /hasil/laporan.txt; }
  ULF_DIRS="/root/.local/share/unity3d/Unity /root/.local/share/unity3d"
  cari_ulf() {
    for d in $ULF_DIRS; do
      if [ -f "$d/Unity_lic.ulf" ]; then cp "$d/Unity_lic.ulf" /hasil/Unity_lic.ulf; return 0; fi
    done
    f=$(find / -xdev -name "*.ulf" -newer /tmp/mulai_aktivasi 2>/dev/null | head -1)
    if [ -n "$f" ]; then cp "$f" /hasil/Unity_lic.ulf; return 0; fi
    return 1
  }
  EDITOR=$(command -v unity-editor || echo /opt/unity/Editor/Unity)

  lapor "== Cara 1: editor -username -password (tanpa -serial) =="
  timeout 600 "$EDITOR" -batchmode -nographics -quit -username "$UNITY_EMAIL" -password "$UNITY_PASSWORD" \
      -logFile /hasil/editor_cara1.log > /dev/null 2>&1
  lapor "kode keluar: $?"
  if cari_ulf; then lapor "BERHASIL (cara 1)"; exit 0; fi

  ULC=$(find /opt/unity -type f -name "Unity.Licensing.Client" 2>/dev/null | head -1)
  if [ -n "$ULC" ]; then
    lapor "== Unity Licensing Client: $ULC =="
    "$ULC" --help > /hasil/ulc_bantuan.txt 2>&1
    grep -iE "personal|activat|entitle|ulf|login|sign" /hasil/ulc_bantuan.txt | head -40 >> /hasil/laporan.txt
    for opsi in "--activate-personal" "--acquire-personal" "--activate-personal-license"; do
      if grep -q -- "$opsi" /hasil/ulc_bantuan.txt; then
        lapor "== Cara 2: ULC $opsi =="
        timeout 300 "$ULC" $opsi --username "$UNITY_EMAIL" --password "$UNITY_PASSWORD" > /hasil/ulc_cara2.log 2>&1
        lapor "kode keluar: $?"
        if cari_ulf; then lapor "BERHASIL (cara 2: $opsi)"; exit 0; fi
      fi
    done
  else
    lapor "Unity Licensing Client tidak ada di image ini (versi Unity lama)."
  fi
  exit 1
'
kode=$?
# berkas dari kontainer milik root: ambil alih agar bisa dibaca/dihapus di runner
sudo chown -R "$(id -u):$(id -g)" "$HASIL" 2>/dev/null || true

# Ringkasan aman dari log editor: hanya baris lisensi; email & kata sandi diganti (penggantian teks biasa, bukan regex).
for f in "$HASIL"/editor_cara1.log "$HASIL"/ulc_cara2.log; do
  [ -f "$f" ] || continue
  lapor "-- $(basename "$f") (baris lisensi) --"
  python3 - "$f" >> "$LAPORAN" <<'PY'
import os, re, sys
e, p = os.environ.get("UNITY_EMAIL", ""), os.environ.get("UNITY_PASSWORD", "")
pola = re.compile(r"(?i)licens|activat|entitle|personal|seat|login|token|error")
n = 0
for b in open(sys.argv[1], encoding="utf-8", errors="replace"):
    if pola.search(b):
        if e: b = b.replace(e, "<email>")
        if p: b = b.replace(p, "<sandi>")
        print(b.rstrip()[:300]); n += 1
        if n >= 60: break
PY
done
tail -n +1 "$LAPORAN" | tail -80
rm -f "$HASIL"/editor_cara1.log "$HASIL"/ulc_cara2.log

if [ "$kode" -eq 0 ] && [ -s "$HASIL/Unity_lic.ulf" ]; then
  lapor "Aktivasi tanpa Unity Hub BERHASIL."
  exit 0
fi
lapor "Aktivasi tanpa Unity Hub GAGAL. Pakai cara Unity Hub di komputer (DOKUMENTASI.md bagian 20)."
exit 1
