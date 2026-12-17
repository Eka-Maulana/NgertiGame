"""Uji pembungkus baris engine VN: lebar dari dialog asli, bungkus di spasi, kode kontrol tidak dipecah,
lalu alur lengkap NScripter (0.txt) ekstrak -> inject dengan terjemahan panjang.
Pakai: python tests/tes_bungkus_vn.py <folder_kerja>"""
import os, sys, io, re, shutil, contextlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()

pola = P.KODE_NSCRIPTER
# ---------- bungkus_vn_teks ----------
t = "Selamat pagi senpai, hari ini cuacanya sangat cerah sekali ya"
b = P.bungkus_vn_teks(t, 20, pola)
assert all(len(x) <= 20 for x in b.split("\n")), b
assert b.replace("\n", " ") == t, b
assert P.bungkus_vn_teks("Pendek saja", 20, pola) == "Pendek saja"
assert P.bungkus_vn_teks("Baris satu\nbaris dua", 20, pola) == "Baris satu\nbaris dua", "baris yang sudah muat diubah"
k = P.bungkus_vn_teks("Hari ini #ff0000sangat#ffffff cerah dan aku ingin jalan-jalan!w500@", 20, pola)
assert "#ff0000sangat#ffffff" in k and k.endswith("!w500@"), k
assert all(P._lebar_vn(x, pola) <= 20 for x in k.split("\n")), k
print("  ok: bungkus di spasi, kode kontrol utuh dan tidak dihitung")

# ---------- lebar_vn ----------
contoh = [{"kind": "dialog", "original": "あいうえおかきくけこさしすせそ\nたちつてと"} for _ in range(25)]
assert P.lebar_vn(contoh, pola) == 30, P.lebar_vn(contoh, pola)
assert P.lebar_vn(contoh[:5], pola) == 0, "contoh terlalu sedikit harus 0"
assert P.lebar_vn([{"kind": "dialog", "original": "あいう"}] * 30, pola) == 0, "tanpa pindah baris tidak dibungkus"
P.SET["mode_bungkus"] = "mati"
assert P.lebar_vn(contoh, pola) == 0
P.SET["mode_bungkus"] = "otomatis"
es, w = P.bungkus_vn([dict(e, translation="kata " * 12) for e in contoh], "NSCRIPTER")
assert w == 30 and all(max(len(x) for x in e["translation"].split("\n")) <= 30 for e in es)
assert contoh[0].get("translation") is None, "entri asli tidak boleh diubah"
assert P.bungkus_vn(contoh, "TWINE")[1] == 0
print("  ok: lebar dari baris penuh dialog asli; mode mati; engine HTML dilewati")

# ---------- alur lengkap NScripter ----------
g = os.path.join(R, "NsTeks")
os.makedirs(g)
baris = [";mode800", "*define", "game", "*start"]
for i in range(24):
    baris += ["春香「おはよう、先輩！今日はいい天気ですね。", "どこへ行きますか」\\"]
with open(os.path.join(g, "0.txt"), "wb") as f:
    f.write("\r\n".join(baris + ["end", ""]).encode("cp932"))
with open(os.path.join(g, "arc.nsa"), "wb") as f:
    f.write(b"\0" * 6)
pr = P.siapkan_game(g)
assert pr.engine == "NSCRIPTER", pr.engine
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr)
data = P.muat_entries(pr)
dialog = [e for e in data["entries"] if e.get("kind") == "dialog"]
assert len(dialog) >= 20, len(dialog)
panjang = "Selamat pagi senpai, hari ini cuacanya sangat cerah sekali ya. Kita mau pergi ke mana hari ini?"
for e in dialog:
    e["translation"] = panjang + ("\\" if e["original"].endswith("\\") else "")
P.simpan_teks(pr, data)
out = io.StringIO()
with contextlib.redirect_stdout(out):
    P.aksi_inject(pr, None)
assert "Lebar baris dialog" in out.getvalue(), out.getvalue()
hasil = open(os.path.join(g, "0.txt"), "rb").read().decode("cp932").split("\r\n")
teks = [x.lstrip("`") for x in hasil if x.startswith("`")]       # baris Latin NScripter diawali `
assert teks, hasil[:12]
lebar = P.lebar_vn(dialog, pola)
assert lebar and all(P._lebar_vn(x, pola) <= lebar for x in teks), (lebar, teks[:4])
assert any(x.startswith("Selamat pagi") for x in teks) and not any(panjang in x for x in teks), teks[:4]
assert P.muat_entries(pr)["entries"][0]["translation"].count("\n") == 0, "terjemahan tersimpan ikut diubah"
print("  ok: NScripter: terjemahan panjang dipecah sesuai lebar baris asli")
print("LULUS")
