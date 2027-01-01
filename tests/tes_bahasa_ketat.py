"""Filter ketat semua bahasa (nama variabel/path/kunci tidak diterjemahkan) + peringatan bahasa sumber keliru.
Pakai: python tests/tes_bahasa_ketat.py <folder_kerja>"""
import os, sys, shutil, io, contextlib, json
R = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ng_bahasa_ketat"); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()

KODE = ["UI/BacklogUI", "bg_01.png", "playerName", "BacklogUI", "Q.SAVE", "Map001", "$gold", "key=val", "UIManager",
        "a3f9c0d2e4b1", "Assets.Main", "btn_ok", "se/click", "Fonts/Default.ttf"]
KATA = ["Default", "Attack", "Hello!", "Hello world", "U.S.A.", "McDonald", "2nd", "Loading...", "HP", "SAVE", "don't",
        "Hi-Score", "{0}Potion{1}", "Hello{0}World", "おはよう", "确定", "Extra Large", "x2"]
for t in KODE:
    assert P.tampak_pengenal(t), t
for t in KATA:
    assert not P.tampak_pengenal(t), t
# berlaku untuk semua bahasa sumber, juga 'otomatis' tanpa penyaringan bahasa
for b in ("otomatis", "Inggris", "Jepang", "Mandarin", "Korea", "Spanyol"):
    P.SET.update(bahasa_sumber=b, saring_bahasa=b != "otomatis")
    assert P.bukan_bahasa_sumber("UI/BacklogUI") and P.bukan_bahasa_sumber("btn_ok"), b
P.SET["saring_pengenal"] = False
P.SET.update(bahasa_sumber="otomatis", saring_bahasa=False)
assert not P.bukan_bahasa_sumber("UI/BacklogUI")
P.SET["saring_pengenal"] = True
print("  ok: nama variabel/path/kunci dikenali di semua bahasa sumber; kata & kalimat biasa tidak")

# peringatan bahasa sumber
P.SET.update(bahasa_sumber="Inggris", saring_bahasa=True)
dlg = [{"original": "他走进了房间，看着窗外。", "kind": "dialog"}] * 30
kode = [{"original": t, "kind": "lain"} for t in KODE]
h = P.cek_bahasa_sumber(dlg + kode)
assert h and h["saran"] == "Mandarin" and "Mandarin" in h["pesan"], h
h = P.cek_bahasa_sumber(kode * 2 + [{"original": "Default", "kind": "lain"}] * 3)
assert h and h["saran"] is None and h["persen_kode"] >= 60, h
assert P.cek_bahasa_sumber([{"original": "Where are you going tonight with them?", "kind": "dialog"}] * 30 + kode) is None
P.SET.update(bahasa_sumber="Mandarin")
assert P.cek_bahasa_sumber(dlg + kode) is None
P.SET.update(bahasa_sumber="otomatis", saring_bahasa=False)
assert P.cek_bahasa_sumber(dlg + kode) is None
print("  ok: bahasa sumber keliru terdeteksi (dialog bahasa lain / sisa teks hanya kode); yang cocok tidak diganggu")

# alur game: Ambil teks menyimpan peringatan, Terjemahkan membiarkan kode asli tanpa AI
g = os.path.join(R, "KagGame"); os.makedirs(os.path.join(g, "scenario"))
open(os.path.join(g, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
baris = ["*start", "[cm]"] + [t + "[p]" for t in ["他走进了房间，看着窗外。", "你今天要去哪里？", "我不知道。"] * 8] + \
    ["UI/BacklogUI[p]", "bg_01.png[p]", "@cm"]
with open(os.path.join(g, "scenario", "first.ks"), "wb") as f:
    f.write(b"\xff\xfe" + "\r\n".join(baris).encode("utf-16-le"))
P.SET.update(bahasa_sumber="Inggris", saring_bahasa=True)
pr = P.siapkan_game(g)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    assert P.aksi_ekstrak(pr)
f_cek = os.path.join(pr.kerja, "cek_bahasa.json")
assert os.path.exists(f_cek) and json.load(open(f_cek))["saran"] == "Mandarin", buf.getvalue()[-800:]
assert "[Peringatan] Bahasa sumber diset Inggris" in buf.getvalue()
P.SET.update(bahasa_sumber="otomatis", saring_bahasa=False)      # tanpa penyaringan bahasa: hanya filter kode
data = P.muat_entries(pr)
for e in data["entries"]:
    e["translation"] = ""
P.simpan_teks(pr, data)
with contextlib.redirect_stdout(io.StringIO()):
    try:
        P.terjemah(pr)
    except SystemExit:
        pass
es = {e["original"]: e for e in P.muat_entries(pr)["entries"]}
assert all(es[k]["translation"] == k for k in ("UI/BacklogUI[p]", "bg_01.png[p]")), es
assert es["我不知道。[p]"]["translation"] != "我不知道。[p]"          # kalimat tetap menunggu AI
P.SET.update(bahasa_sumber="Mandarin")
with contextlib.redirect_stdout(io.StringIO()):
    P.simpan_cek_bahasa(pr)
assert not os.path.exists(f_cek)
print("  ok: Ambil teks memberi peringatan + saran; Terjemahkan membiarkan path/nama file asli")
# kurung/kutip Jepang yang hilang, diganti, atau tergeser huruf sampah oleh AI (laporan pengguna, game KAG)
for asli, tl, hasil in [
        ("[「]Ah…… that's…… itchy……but…… nfuuuuu」", "[「]Ah... itu... gatal... tapi... nfuuuuu", "[「]Ah... itu... gatal... tapi... nfuuuuu」"),
        ("[「]Hagieeeeee」", "[「]Hagieeeeee", "[「]Hagieeeeee」"),
        ("she cums softly…….", "dengan lembut…….KU", "dengan lembut……."),
        ("left the guest room as well…….", "keluar dari kamar tamu pula…….y", "keluar dari kamar tamu pula……."),
        ("「おはよう」[p]", "Selamat pagi」[p]", "「Selamat pagi」[p]"),
        ("「おはよう」[p]", "「Selamat pagi\"[p]", "「Selamat pagi」[p]"),
        ("「Hi.」[r]「Bye.」", "「Hai.」[r]「Dah.", "「Hai.」[r]「Dah.」"),
        ("Press OK", "Tekan OK", "Tekan OK"), ("Wow!", "Wah! Hm", "Wah! Hm"), ("I see…", "Begitu…ya", "Begitu…ya"),
        ("He said 「hi」 to me.", "Dia bilang 「hai」 padaku.", "Dia bilang 「hai」 padaku.")]:
    assert P.jaga_kurung_jp(asli, tl) == hasil, (asli, tl, P.jaga_kurung_jp(asli, tl))
lap = P.Laporan()
assert P.terjemahan_valid({"file": "a", "path": "1", "original": "[「]Hagieeee」", "translation": "[「]Hagieeee"},
                          P.pola_engine(pr), lap) == "[「]Hagieeee」"
print("  ok: 「」 yang hilang/diganti dan huruf sampah di ujung kalimat dipulihkan (Terjemahkan & Inject)")
print("LULUS tes_bahasa_ketat")
