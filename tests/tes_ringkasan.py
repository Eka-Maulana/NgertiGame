"""Uji cuplikan naskah untuk ringkasan cerita/glosarium: mencakup seluruh game (bukan hanya bab awal), tanpa baris
kembar/kode/dilewati, dan muat dalam batas huruf. Pakai: python tests/tes_ringkasan.py <folder_kerja>"""
import os, sys, shutil
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
P.SET["saring_bahasa"] = True

es = [{"original": "春香", "kind": "nama"}, {"original": "聖剣", "kind": "database"}]
for i in range(40000):
    es.append({"original": f"第{i // 1000}章の台詞、その{i}。", "kind": "dialog", "pembicara": "春香" if i % 3 == 0 else ""})
    es.append({"original": "Queen.{q_default},BASE/HD/FC+NOSE,BASE/HD/FC/EYE>SAD", "kind": "dialog", "dilewati": True})
    es.append({"original": "はい", "kind": "dialog"})                       # kembar: cukup sekali
s = P._sampel_naskah(es, "Jepang")
baris = s.splitlines()
assert len(s) <= P.SAMPEL_MAKS and len(s) > P.SAMPEL_MAKS * 0.7, len(s)
assert baris[0] == "[nama] 春香" and baris[1] == "[database] 聖剣"
assert sum("はい" in b for b in baris) == 1 and not any("BASE/HD" in b for b in baris)
assert "(春香) 第0章の台詞、その0。" in s
assert "第39章" in s and "第20章" in s, "cuplikan mencakup sampai akhir game"
assert "(春香)" not in P._sampel_naskah(es, "Jepang", pembicara=False)
assert P._sampel_naskah([], "Jepang") == ""
kecil = [{"original": f"台詞{i}です。", "kind": "dialog"} for i in range(30)]
assert len(P._sampel_naskah(kecil, "Jepang").splitlines()) == 30, "game kecil: semua baris dipakai"
print("LULUS tes_ringkasan")
