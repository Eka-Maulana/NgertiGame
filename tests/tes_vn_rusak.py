"""Uji regresi engine VN biner: file game yang terpotong dijelaskan, satu skrip rusak tidak menghentikan game, dan 180 game
yang byte-nya diacak (tests/sim_lain/fuzz_vnb.py) tidak pernah menghentikan Ambil teks atau Inject."""
import os
import subprocess
import sys
import tempfile

D = os.path.dirname(os.path.abspath(__file__))
R = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
r = subprocess.run([sys.executable, os.path.join(D, "sim_lain", "fuzz_vnb.py"), os.path.join(R, "acak"), "semua", "10"], capture_output=True, text=True, timeout=500)
print("  " + r.stdout.strip().split("\n")[0])
assert "180 game rusak dicoba, 0 menghentikan" in r.stdout, r.stdout[-3000:] + r.stderr[-2000:]
kode = r'''
import builtins, os, sys
D, R = sys.argv[1:3]
sys.argv = ["x", R, "--asisten"]
sys.path[:0] = [os.path.join(D, "sim_lain"), D]
builtins.kasus = lambda *a: (lambda f: f)
import kasus_vnb as KV
import sim_ekstraksi as SE
SE.jalur_app()
P = SE.siapkan_app(R)
for e, rel in (("BGI", "data01000.arc"), ("CATSYSTEM2", "scene.int"), ("YURIS", "pac/ysbin.ypf"), ("FVP", "game.hcb"), ("CIRCUS", "Script.pck"),
               ("MAJIRO", "scenario.arc"), ("ENTIS", "main.csx"), ("NEXAS", "Script.pac")):
    g = os.path.join(R, e, "Game")
    os.makedirs(g)
    KV.buat(e)(g)
    assert not P.berkas_terpotong(g), (e, "utuh disangka terpotong", P.berkas_terpotong(g))
    p = os.path.join(g, rel)
    os.truncate(p, os.path.getsize(p) * 7 // 10)
    assert [x[0] for x in P.berkas_terpotong(g)] == [rel], (e, P.berkas_terpotong(g))
print("  8 bentuk arsip: yang terpotong dikenali, yang utuh tidak")
'''
r = subprocess.run([sys.executable, "-c", kode, D, os.path.join(R, "potong")], capture_output=True, text=True, timeout=300)
assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-3000:]
print(r.stdout.strip("\n").split("\n")[-1])
print("LULUS tes_vn_rusak")
