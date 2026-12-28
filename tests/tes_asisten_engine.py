"""Asisten perbaikan semua engine: seluruh simulasi (tests/sim_asisten.py) dijalankan dan angkanya tidak boleh turun, lalu
mode 'beritahu', ingatan uji gagal, dan batas aman diperiksa. Pakai: python tests/tes_asisten_engine.py <folder_kerja>"""
import json
import os
import shutil
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

R = os.path.abspath(sys.argv[1])
SINI = os.path.dirname(os.path.abspath(__file__))
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R)
N = 4


def ok(m):
    print("  ok: " + m)


def bagian(i):
    j = os.path.join(R, f"hasil{i}.json")
    r = subprocess.run([sys.executable, os.path.join(SINI, "sim_asisten.py"), os.path.join(R, f"kerja{i}"), "semua", "--json", j,
                        "--bagian", f"{i}/{N}"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, timeout=900, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    assert r.returncode == 0 and os.path.exists(j), (r.stdout + r.stderr)[-2000:]
    return json.load(open(j, encoding="utf-8"))


with ThreadPoolExecutor(N) as ex:
    semua = [x for b in ex.map(bagian, range(N)) for x in b]
sakit = [x for x in semua if x["sebab"] != "sehat"]
bisa = [x for x in sakit if x["bisa"]]
sehat = [x for x in semua if x["sebab"] == "sehat"]
nama = lambda L: [(x["engine"], x["id"]) for x in L]  # noqa: E731
# pembaca biasa sudah mengambil semuanya sendiri: tidak ada yang perlu ditebak
tebak = [x for x in sakit if not x["tebak_ok"] and not (x["perbaik_ok"] and not x["merusak"] and x.get("status") != "diperbaiki")]
gagal = [x for x in bisa if not x["perbaik_ok"]]
rusak = [x for x in sakit if x["merusak"]]
ganggu = [x for x in sehat if x["merusak"]]
print(f"  sebab {len(sakit) - len(tebak)}/{len(sakit)}, perbaikan {len(bisa) - len(gagal)}/{len(bisa)}, "
      f"sehat terganggu {len(ganggu)}/{len(sehat)}, merusak {len(rusak)}, AI {sum(x.get('ai') or 0 for x in semua)}")
assert len(semua) >= 220, len(semua)
assert not [x for x in semua if x.get("galat")], [x["galat"] for x in semua if x.get("galat")][:2]
assert len(tebak) <= 0.06 * len(sakit), nama(tebak)
assert len(gagal) <= 0.08 * len(bisa), nama(gagal)
assert len(rusak) <= 1, nama(rusak)
assert len(ganggu) <= 0.05 * len(sehat), nama(ganggu)
assert max(x.get("ai") or 0 for x in semua) <= 1, "AI paling banyak satu permintaan per game"
ok(f"simulasi {len(semua)} game buatan: sebab, perbaikan, game sehat, dan kuota AI sesuai ambang")
per = defaultdict(list)
for x in bisa:
    per[x["engine"]].append(bool(x["perbaik_ok"]))
nol = [e for e, v in per.items() if not any(v)]
assert len(per) >= 25 and not nol, (len(per), nol)
ok(f"{len(per)} engine punya perbaikan yang terbukti di simulasi")

# ---- mode beritahu, ingatan uji gagal, game asli tidak disentuh saat mencoba
sys.argv = ["sim", os.path.join(R, "akhir")]
sys.path.insert(0, SINI)
import sim_asisten as S  # noqa: E402
P = S.P
ks = next(k for k in S.KASUS if k["engine"] == "KIRIKIRI" and k["sebab"] == "tag_teks")


def siap(nm):
    g = os.path.join(R, "akhir", nm)
    ks["buat"](g)
    return g, P.siapkan_game(g)


def sidik(g):
    return {os.path.relpath(os.path.join(r, f), g): open(os.path.join(r, f), "rb").read() for r, _, fs in os.walk(g) for f in fs}


P.SET["asisten_mode"] = "beritahu"
g, pr = siap("beritahu")
awal = sidik(g)
P.aksi_ekstrak(pr)
n0 = len(P.muat_entries(pr)["entries"])
k = P.asisten_kartu_daftar()[0]
s = next(x for x in k["saran"] if x["kode"] == "tag_teks")
assert s["set"] and not P.resep_game(pr) and k["status"] == "perlu" and k.get("profil") is not None, k
P.SET["asisten_mode"] = "otomatis"
P.asisten_coba_resep(pr, "tag_teks")
assert len(P.muat_entries(pr)["entries"]) > n0 and [r["kode"] for r in P.resep_game(pr)] == ["tag_teks"]
assert {p: d for p, d in sidik(g).items() if p in awal} == awal, "file game berubah saat Ambil teks"
assert not os.path.isdir(os.path.join(P.ROOT, "_uji_asisten")) or not os.listdir(os.path.join(P.ROOT, "_uji_asisten"))
P.hapus_resep_game(pr)
assert not P.resep_game(pr)
ok("mode Hanya beri tahu: usulan tampil sebagai tombol, dicoba saat ditekan, bisa dikembalikan, file game utuh, salinan uji dihapus")

g, pr = siap("gagal")
asal, hitung = P.UjiSalinan.coba, [0]


def coba_gagal(self, *a, **k):
    hitung[0] += 1
    return dict(asal(self, *a, **k), ok=False, sebab="dibuat gagal")


P.UjiSalinan.coba = coba_gagal
try:
    P.aksi_ekstrak(pr)
    n1 = hitung[0]
    P.aksi_ekstrak(pr)
    assert n1 and hitung[0] == n1, hitung
    assert not P.resep_game(pr) and "dibuat gagal" in str(P.asisten_kartu_daftar()[0]["temuan"])
finally:
    P.UjiSalinan.coba = asal
ok("resep yang gagal di salinan tidak dipakai dan tidak diuji ulang selama gamenya sama")
assert "kunci" not in " ".join(P.RESEP_ENGINE) and not {"KUNCI", "kunci"} & set(P.RESEP_ENGINE)
ok("resep otomatis tidak menyentuh file terkunci")
