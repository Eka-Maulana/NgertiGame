"""Uji simpan berkala yang hanya menyusun ulang bagian yang berubah, dan jurnal per batch yang memulihkan hasil
terjemahan bila proses mati sebelum simpan berkala.
Pakai: python tests/tes_simpan_jurnal.py <folder_kerja>"""
import os, sys, io, json, shutil, contextlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()

g = os.path.join(R, "GameUji")
os.makedirs(g)
with open(os.path.join(g, "0.txt"), "wb") as f:
    f.write("*start\r\n「こんにちは」\\\r\nend\r\n".encode("cp932"))
with open(os.path.join(g, "arc.nsa"), "wb") as f:
    f.write(b"\0" * 6)
pr = P.siapkan_game(g)

entries = []
for m in range(1, 6):
    for i in range(6):
        entries.append({"file": f"Map{m:03d}.json", "path": f"events/{i}", "original": f"台詞{m}-{i}",
                        "translation": "", "kind": "dialog"})
data = {"engine": "MV", "entries": entries}
P.simpan_teks(pr, data)
bagian = sorted(os.listdir(os.path.join(pr.dir_teks, "dialog")))
assert len(bagian) == 5, bagian

# ---------- hanya bagian yang berubah yang disusun ulang ----------
asli_dumps = json.dumps
dihitung = []


def hitung(obj, *a, **k):
    if isinstance(obj, dict) and "grup" in obj and "bagian" in obj:
        dihitung.append(obj["bagian"])
    return asli_dumps(obj, *a, **k)


json.dumps = hitung
try:
    data = P.muat_teks(pr)
    es = data["entries"]
    es[0]["translation"] = "Halo 1"
    P.simpan_teks(pr, data, rapat=True, ringan=True, ubah={es[0]["id"]})   # simpan berkala pertama: semua disusun
    dihitung.clear()
    sasaran = next(e for e in es if e["file"] == "Map003.json")
    sasaran["translation"] = "Halo 3"
    P.simpan_teks(pr, data, rapat=True, ringan=True, ubah={sasaran["id"]})
    assert len(dihitung) == 1 and "Map003" in dihitung[0], dihitung
    dihitung.clear()
    P.simpan_teks(pr, data, rapat=True, ringan=True, ubah=set())
    assert dihitung == [], dihitung
    dihitung.clear()
    P.simpan_teks(pr, data)                         # simpan penuh tetap menyusun semua bagian
    assert len(dihitung) == 5, dihitung
finally:
    json.dumps = asli_dumps
idx = P.baca_json(pr.file_indeks)
assert sum(b["selesai"] for b in idx["bagian"]) == 2, idx["bagian"]
ulang = P.muat_teks(pr)
assert {e["translation"] for e in ulang["entries"] if e["translation"]} == {"Halo 1", "Halo 3"}
print("  ok: simpan berkala hanya menyusun ulang bagian yang berubah; indeks tetap benar")

# ---------- jurnal: proses mati sebelum simpan berkala ----------
data = P.muat_teks(pr)
e5 = next(e for e in data["entries"] if e["file"] == "Map005.json")
e5["translation"], e5["sumber"] = "Dipulihkan", "ai"
P.jurnal_tambah(pr, [e5])
with open(P.file_jurnal(pr), "a", encoding="utf-8") as f:
    f.write(json.dumps({"id": data["entries"][1]["id"], "t": "Jurnal lama", "w": 1}) + "\n")   # lebih tua dari file
    f.write('{"id": "Map002.json|events/0", "t": "terpot')                                       # baris terakhir terpotong
pr2 = P.siapkan_game(g)                             # proses baru setelah "mati"
out = io.StringIO()
with contextlib.redirect_stdout(out):
    d2 = P.muat_teks(pr2)
assert "1 terjemahan" in out.getvalue(), out.getvalue()
peta = {e["id"]: e for e in d2["entries"]}
assert peta[e5["id"]]["translation"] == "Dipulihkan" and peta[e5["id"]]["sumber"] == "ai"
assert peta[data["entries"][1]["id"]]["translation"] == "", "baris jurnal yang lebih tua dari file tidak boleh menimpa"
assert os.path.exists(P.file_jurnal(pr2)), "jurnal baru dihapus setelah tersimpan"
P.simpan_teks(pr2, d2)
assert not os.path.exists(P.file_jurnal(pr2))
d3 = P.muat_teks(P.siapkan_game(g))
assert {e["id"]: e for e in d3["entries"]}[e5["id"]]["translation"] == "Dipulihkan"
import copy
bayang = copy.copy(pr2)
bayang._proxy = True
bayang.file_json = os.path.join(pr2.kerja, "tinjau_kerja.json")
P.jurnal_tambah(pr2, [e5])
P.jurnal_tambah(bayang, [e5])
P.simpan_teks(bayang, {"engine": "MV", "entries": []})
assert os.path.exists(P.file_jurnal(pr2)), "proyek bayangan tidak boleh menghapus jurnal proyek utama"
P.jurnal_hapus(pr2)
print("  ok: jurnal memulihkan hasil yang belum tersimpan, abaikan baris terpotong/usang, dihapus setelah simpan")
print("LULUS")
