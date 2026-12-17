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

# Berkas lisensi Personal tidak terikat versi. Terbukti berhasil (Des 2026): Unity Licensing Client di editor 2022.3
# dengan --activate-ulf --username --password. Editor versi game & versi lain dicoba bila itu gagal.
KANDIDAT="ubuntu-2022.3.50f1-base-3 ubuntu-$VERSI-base-3 ubuntu-6000.0.30f1-base-3.1.0 ubuntu-2021.3.45f1-base-3"

coba_image() {
  local IMAGE="$1" N="$2"
  lapor "== Image: $IMAGE =="
  docker run --rm -e UNITY_EMAIL -e UNITY_PASSWORD -e N="$N" -e DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 \
      -v "$HASIL:/hasil" "$IMAGE" bash -c '
    set +e
    touch /tmp/mulai_aktivasi
    lapor() { echo "$*" >> /hasil/laporan.txt; }
    cari_ulf() {
      for d in /root/.local/share/unity3d/Unity /root/.local/share/unity3d /root/.config/unity3d; do
        if [ -f "$d/Unity_lic.ulf" ]; then cp "$d/Unity_lic.ulf" /hasil/Unity_lic.ulf; return 0; fi
      done
      f=$(find / -xdev -name "*.ulf" -newer /tmp/mulai_aktivasi 2>/dev/null | head -1)
      if [ -n "$f" ]; then cp "$f" /hasil/Unity_lic.ulf; return 0; fi
      return 1
    }
    EDITOR=$(command -v unity-editor || echo /opt/unity/Editor/Unity)

    lapor "-- Cara 1: editor dengan email+sandi, tanpa serial --"
    timeout 600 "$EDITOR" -batchmode -nographics -quit -username "$UNITY_EMAIL" -password "$UNITY_PASSWORD" \
        -logFile /hasil/log_editor_$N.log > /dev/null 2>&1
    lapor "kode keluar: $?"
    if cari_ulf; then lapor "BERHASIL (cara 1)"; exit 0; fi

    ULC=$(find /opt/unity -type f -name "Unity.Licensing.Client" 2>/dev/null | head -1)
    if [ -z "$ULC" ]; then lapor "Unity Licensing Client tidak ada di image ini."; exit 1; fi
    lapor "-- Unity Licensing Client: bantuan --"
    timeout 60 "$ULC" --help > /hasil/ulc_bantuan_$N.txt 2>&1
    lapor "kode keluar bantuan: $?"
    head -80 /hasil/ulc_bantuan_$N.txt >> /hasil/laporan.txt
    for opsi in --activate-personal --acquire-personal --activate-personal-license --activate-ulf; do
      if grep -q -- "$opsi" /hasil/ulc_bantuan_$N.txt; then
        lapor "-- Cara 2: ULC $opsi --"
        timeout 300 "$ULC" $opsi --username "$UNITY_EMAIL" --password "$UNITY_PASSWORD" > /hasil/log_ulc_$N.log 2>&1
        lapor "kode keluar: $?"
        if cari_ulf; then lapor "BERHASIL (cara 2: $opsi)"; exit 0; fi
      fi
    done
    exit 1
  '
  local k=$?
  sudo chown -R "$(id -u):$(id -g)" "$HASIL" 2>/dev/null || true
  return $k
}

kode=1
n=0
for tag in $KANDIDAT; do
  if ! docker pull -q "unityci/editor:$tag" >/dev/null 2>&1; then
    lapor "(image unityci/editor:$tag tidak ada / gagal diunduh)"
    continue
  fi
  n=$((n + 1))
  coba_image "unityci/editor:$tag" "$n"
  kode=$?
  docker rmi -f "unityci/editor:$tag" >/dev/null 2>&1 || true     # hemat disk sebelum image berikutnya
  [ "$kode" -eq 0 ] && [ -s "$HASIL/Unity_lic.ulf" ] && break
  [ "$n" -ge 3 ] && break
done

# Ringkasan aman dari log editor: hanya baris lisensi; email & kata sandi diganti (penggantian teks biasa, bukan regex).
for f in "$HASIL"/log_*.log; do
  [ -f "$f" ] || continue
  lapor "-- $(basename "$f") (baris lisensi) --"
  python3 - "$f" >> "$LAPORAN" <<'PY'
import os, re, sys
e, p = os.environ.get("UNITY_EMAIL", ""), os.environ.get("UNITY_PASSWORD", "")
pola = re.compile(r"(?i)licens|activat|entitle|personal|seat|login|token|error|timeout|cancelling|dialog|2fa|verif|terms")
n = 0
for b in open(sys.argv[1], encoding="utf-8", errors="replace"):
    if pola.search(b):
        b = re.sub(r"(?i)(access ?token|token)([^A-Za-z0-9]+)[A-Za-z0-9._-]{6,}", r"\1\2<disembunyikan>", b)
        if e: b = b.replace(e, "<email>")
        if p: b = b.replace(p, "<sandi>")
        print(b.rstrip()[:300]); n += 1
        if n >= 60: break
PY
done
tail -150 "$LAPORAN"
rm -f "$HASIL"/log_*.log "$HASIL"/ulc_bantuan_*.txt

if [ "$kode" -eq 0 ] && [ -s "$HASIL/Unity_lic.ulf" ]; then
  lapor "Aktivasi tanpa Unity Hub BERHASIL."
  exit 0
fi
lapor "Aktivasi tanpa Unity Hub GAGAL. Pakai cara Unity Hub di komputer (DOKUMENTASI.md bagian 20)."
exit 1
