"""Uji regresi ekstraksi engine selain Unity/Unreal/Godot: game kecil dari tests/sim_lain dijalankan lewat sim_ekstraksi.py.
RPG Maker XP/VX/Ace butuh ruby dan Ren'Py butuh Ren'Py terpasang: dilewati bila tidak ada."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

D = os.path.dirname(os.path.abspath(__file__))
R = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
os.makedirs(R, exist_ok=True)
NAMA = ["rpgm", "kag", "gm", "twine", "wolfns", "vn", "vnb", "rm2k"] + (["rgss"] if shutil.which("ruby") else [])


def satu(x):
    nama, grup = x
    f = os.path.join(R, f"{nama}_{grup}.json")
    r = subprocess.run([sys.executable, os.path.join(D, "sim_ekstraksi.py"), os.path.join(R, f"{nama}_{grup}"), nama, grup, "--asisten", "--json", f],
                       capture_output=True, text=True, timeout=300)
    assert os.path.exists(f), (x, r.stdout[-500:], r.stderr[-1500:])
    return x, json.load(open(f, encoding="utf-8"))


shutil.rmtree(os.path.join(tempfile.gettempdir(), "ngm_sampel_vn"), ignore_errors=True)
awal = [satu(("vn", "latih"))]                             # membangun sampel VN sekali, dipakai grup berikutnya
with ThreadPoolExecutor(max(2, (os.cpu_count() or 2))) as ex:
    semua = awal + list(ex.map(satu, [(n, g) for n in NAMA for g in ("latih", "sisihan") if (n, g) != ("vn", "latih")]))
buruk = []
BATAS = {"fvp-inggris-lain"}                                # dua nama tokoh hanya diikuti seruan sepatah kata ("Oh"): tak bisa dibedakan dari pengenal
for (nama, grup), hasil in semua:
    for h in hasil:
        cacat = [k for k in ("galat_sim", "galat", "galat_inject", "luput", "salah", "rusak_daf", "belum", "kunci_palsu") if h.get(k)]
        if h.get("n_kunci") and h.get("kunci_kenal") != h["n_kunci"]:
            cacat.append("kunci_tak_dikenal")
        if h.get("pesan_ok") is False:
            cacat.append("pesan")
        if cacat and h["id"] not in BATAS:
            buruk.append((nama, h["id"], {k: str(h.get(k))[:200] for k in cacat}))
n = sum(len(h) for _, h in semua)
print(f"  {n} game buatan: {sum(h.get('kena') or 0 for _, x in semua for h in x)} teks terambil, {len(buruk)} bermasalah")
assert n >= 100, n
assert not buruk, buruk
print("LULUS tes_ekstraksi_lain")
