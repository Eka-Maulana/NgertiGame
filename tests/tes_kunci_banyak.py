"""Uji kunci istilah beberapa sekaligus (kunci label / kunci utuh) dari Istilah dan Ringkasan, termasuk istilah yang
diterjemahkan. Tanpa internet. Pakai: python tests/tes_kunci_banyak.py <folder_kerja>"""
import os, shutil, sys
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
pr = P.Proyek(os.path.join(R, "Kunci")); pr.engine = "MV"; os.makedirs(pr.kerja, exist_ok=True)


def ok(t):
    print("  ok:", t)


P.istilah_tulis(pr, [{"asli": "勇者", "tl": "Pahlawan"}, {"asli": "Escape", "tl": "= [label] | kabur/lari"}, {"asli": "魔石", "tl": ""},
                     {"asli": "Ria", "tl": ""}, {"asli": "王都", "tl": "Ibu Kota"}, {"asli": "アリス", "tl": "Alice", "auto": True}])
isi = lambda: open(P.file_istilah(pr), encoding="utf-8").read()
cari = lambda a: next(x for x in P.istilah_daftar(pr) if x["asli"] == a)

h = P.istilah_kunci(pr, [{"asli": a} for a in ("勇者", "魔石", "Ria")], "label")
assert h == {"dikunci": 2, "baru": 0, "kosong": ["魔石"]}, h
assert "勇者 = Pahlawan [label]" in isi() and "Ria = = [label]" in isi() and "魔石 = \n" in isi()
x = cari("勇者")
assert x["tl"] == "Pahlawan" and x["kunci_tl"] == "label"
ist = P.baca_istilah(pr)
assert ("勇者", "Pahlawan") in ist, ist
assert P.istilah_dipaksa("勇者", "Pahlawan", "勇者の剣", "database"), "nama item: wajib"
assert not P.istilah_dipaksa("勇者", "Pahlawan", "あの人は勇者だ。", "dialog"), "dialog: menurut konteks"
assert P.istilah_dipaksa("王都", "Ibu Kota", "王都へ行こう。", "dialog"), "istilah biasa tetap wajib di mana pun"
pola = P.pola_engine(pr)
e = {"original": "あの人は勇者だと思います。", "translation": "Menurutku dia orang yang berani.", "kind": "dialog"}
assert not any(k.startswith("istilah:") for k in P.cek_mutu(e, ist, pola))
ok("kunci label: istilah terjemahan wajib di menu/nama item, bebas di dialog; yang belum diisi & beraksara Jepang dilewati")

h = P.istilah_kunci(pr, [{"asli": "勇者"}, {"asli": "アリス"}, {"asli": "カイ", "tl": "Kai"}, {"asli": "Priscilla", "tl": "="}], "penuh")
assert h["dikunci"] == 4 and h["baru"] == 2
ist = P.baca_istilah(pr)
assert P.istilah_dipaksa("勇者", "Pahlawan", "あの人は勇者だ。", "dialog") and ("カイ", "Kai") in ist and ("Priscilla", "Priscilla") in ist
assert any(k.startswith("istilah:") for k in P.cek_mutu(e, ist, pola))
P.tulis_istilah_tokoh(pr, [("アリス", "Alisu", ""), ("ボブ", "Bob", "")])
assert "アリス = Alice [penuh]" in isi() and "Alisu" not in isi(), "kunci pilihanmu tidak ditimpa ringkasan otomatis"
ok("kunci utuh: dipakai di mana pun, tokoh dari ringkasan ikut masuk istilah dan tidak ditimpa")

P.istilah_kunci(pr, [{"asli": "勇者"}, {"asli": "Escape"}], "penuh", pakai_asli=True)
assert "勇者 = = [penuh]" in isi() and "Escape = = [penuh]" in isi()
P.istilah_kunci(pr, [{"asli": "王都"}], "label", pakai_asli=True)
assert "王都 = = [label] | Ibu Kota" in isi(), "terjemahannya jadi padanan di kalimat"
P.istilah_kunci(pr, [{"asli": "王都"}, {"asli": "アリス"}], "")
assert "王都 = Ibu Kota\n" in isi() and "アリス = Alice\n" in isi()
P.istilah_tulis(pr, P.istilah_daftar(pr))
assert "カイ = Kai [penuh]" in isi(), "menyimpan daftar dari aplikasi tidak menghilangkan kunci"
ok("tulis seperti aslinya, lepas kunci, dan simpan ulang daftar")
print("LULUS tes_kunci_banyak")
