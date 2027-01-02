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
# AI menulis istilah di dalam daftar tokoh: dipecah jadi istilah biasa, bukan satu nama tokoh yang panjang
BARIS = "Istilah khusus: Covenant -> Perjanjian, Souls -> Jiwa, Bonfire -> Api Unggun, Madness Spirits -> Roh Kegilaan."
HARAP = [("Covenant", "Perjanjian"), ("Souls", "Jiwa"), ("Bonfire", "Api Unggun"), ("Madness Spirits", "Roh Kegilaan")]
c, tk = P._urai_balasan_analisis("CERITA: x.\nHUBUNGAN: y.\nTOKOH:\n" + BARIS + "\nGrimm -> Grimm | laki-laki | formal\n1. Alice -> =\nIstilah:\n- Node -> Simpul\nCatatan: Alice memanggil Grimm -> Tuan")
tk, ist, cat = P.pisah_istilah_tokoh(tk)
assert tk == [("Grimm", "Grimm", "laki-laki | formal"), ("Alice", "=", "")] and ist == HARAP + [("Node", "Simpul")] and len(cat) == 1, (tk, ist, cat)
assert P.pisah_istilah_tokoh([("Alice", "Alice, Bob -> Bob", "?")])[0] == [("Alice", "Alice", ""), ("Bob", "Bob", "?")]
for x in (("Term", "Term", ""), ("Mother Alice", "Mother Alice", "perempuan | lembut -> tegas"), ("Re: Zero", "Re: Zero", "")):
    assert P.pisah_istilah_tokoh([x]) == ([x], [], []), x


class Pr:
    kerja, file_indeks = os.path.join(R, "k"), os.path.join(R, "k", "x")


os.makedirs(Pr.kerja)
open(P.file_ringkas(Pr), "w", encoding="utf-8").write("CERITA: x.\n\nTOKOH:\n" + BARIS + "\nGrimm -> Grimm | laki-laki\n")
open(P.file_istilah(Pr), "w", encoding="utf-8").write("# catatan saya\nSouls = Arwah\nEscape = =\n\n" + P._AWAL + "\nIstilah khusus: Covenant = Perjanjian, Souls -> Jiwa, Bonfire -> Api Unggun, "
                                                     "Madness Spirits -> Roh Kegilaan.\nGrimm = Grimm\n" + P._AKHIR + "\n")
assert P.baca_ringkasan(Pr) == ("CERITA: x.", [("Grimm", "Grimm", "laki-laki")]), P.baca_ringkasan(Pr)
assert P.rapikan_istilah_tokoh(Pr) == 2 and P.rapikan_istilah_tokoh(Pr) == 0
d = {x["asli"]: (x["tl"], x["auto"]) for x in P.istilah_daftar(Pr)}
assert d == {"Souls": ("Arwah", False), "Escape": ("=", False), "Covenant": ("Perjanjian", False), "Bonfire": ("Api Unggun", False),
             "Madness Spirits": ("Roh Kegilaan", False), "Grimm": ("Grimm", True)}, d          # pilihan pengguna (Souls = Arwah) menang
assert "Istilah khusus" not in open(P.file_ringkas(Pr), encoding="utf-8").read() and "# catatan saya" in open(P.file_istilah(Pr), encoding="utf-8").read()
print("  ok: istilah yang tercampur di daftar tokoh dipecah jadi istilah biasa, pilihan pengguna tidak ditimpa")
print("LULUS tes_ringkasan")
