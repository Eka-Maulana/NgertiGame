"""Uji skrip KAG (KiriKiri .ks): perintah engine ([eval exp=...] berkutip ganjil, [if], potongan TJS) tidak ikut
diambil sebagai kalimat, tag tetap terlindungi saat Inject, pembicara 【nama】/[nm t=]/[アリス] dikenali, satu pesan
dikelompokkan sampai [p] (tanpa [p]: dipotong di akhir kalimat), dan nama pembicara dikunci sebagai istilah wajib.
Pakai: python tests/tes_kirikiri_kag.py <folder_kerja>"""
import os, sys, shutil, io, contextlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()

EVAL = '\t[eval exp="global.character_move_object[0].Destruction()""]'      # bentuk dari tangkapan layar pengguna
SKRIP = [
    "*start|始まり",
    "[cm]",
    EVAL,
    '\t[eval exp="global.character_move_object[1].Destruction()"]',
    '[if exp="f.flag[2]==1"]',
    '[eval exp="kag.fore.layers[0].visible = true"]',
    'exp="global.obj[3].Destruction()""]',                                  # ekor tag yang terbelah ke baris sendiri
    "【アリス】「おはよう[r]元気？」[p]",
    "ねえ、聞いてる？[l][r]",
    "[ア]「うん」[p]",
    '[nm t="ユキ"]「さようなら」[p]',
    "[endif]",
    "@cm",
    '[ruby text="かんじ"]漢字の[font color=0xff0000]テスト[resetfont]だよ。[p]',
]

# 1) klasifikasi: hanya kalimat, bukan perintah
items = P.klasifikasi_ks(SKRIP, hash_nama=False, tag_attr={}, kag=True)
grup = [SKRIP[a:b + 1] for k, a, b, *_ in [(it[0], it[1], it[2]) for it in items if it[0] == "teks"]]
semua = "\n".join("\n".join(g) for g in grup)
assert "eval" not in semua and "Destruction" not in semua and "if exp" not in semua, grup
assert len(grup) == 4, grup
assert grup[0] == ["【アリス】「おはよう[r]元気？」[p]"]
assert grup[1] == ["ねえ、聞いてる？[l][r]", "[ア]「うん」[p]"]

# 2) pembicara
pem = P.pembicara_per_baris(SKRIP)
assert pem[SKRIP.index("【アリス】「おはよう[r]元気？」[p]")] == "アリス"
assert pem[SKRIP.index("[ア]「うん」[p]")] == "ア"
assert pem[SKRIP.index('[nm t="ユキ"]「さようなら」[p]')] == "ユキ"
assert pem[SKRIP.index("ねえ、聞いてる？[l][r]")] == "", "narasi sesudah 【nama】 tidak boleh ikut ber-pembicara"

# 3) pola pelindung: seluruh tag [eval ...] jadi satu token, bukan [0] saja
m = [x.group(0) for x in P.KODE_TYRANO.finditer(EVAL)]
assert m == [EVAL.strip()], m
topeng, daftar = P.lindungi(EVAL.strip(), P.KODE_TYRANO)
assert not P.HURUF.search(topeng.replace("{1}", "")), topeng
# tag lama berkutip pasangan tetap dikenali sama persis seperti sebelumnya
for t in ('[glink text="Go [now]" target=*a]', "[ruby text='a]b']", '[font color="0xff0000"]', "[r]", "[p]"):
    assert [x.group(0) for x in P.KODE_TYRANO.finditer("x" + t + "y")] == [t], t
    assert [x.group(0) for x in P.RE_TAG.finditer("x" + t + "y")] == [t], t

# 4) kalimat biasa (termasuk Inggris berlambang) tidak dianggap kode
for t in ("Wait... what?!", "Is 1 + 1 = 2? Yes.", "Hello(world) haha", "I'm learning C++ now.", "「おはよう」",
          "Press [Z] to continue", "He said \"yes\"; she said \"no\".", "The end.", "Mr. Smith arrived."):
    assert P.teks_baris_ks(t), t
for t in ('exp="global.obj[3].Destruction()""]', "kag.fore.layers[0].visible = true", 'storage="bg01.png"]'):
    assert not P.teks_baris_ks(t), t

# 5) tanpa [p]: dipotong di akhir kalimat setelah 8 baris, bukan di baris ke-8 yang menggantung
panjang = [f"文{i}は、" + ("続く[r]" if i != 9 else "終わり。[l]") for i in range(12)]
it = [x for x in P.klasifikasi_ks(panjang, hash_nama=False, tag_attr={}, kag=True) if x[0] == "teks"]
assert it[0][1:] == (0, 9), it
# Tyrano (kag=False) tidak berubah: tetap per 8 baris
it2 = [x for x in P.klasifikasi_ks(panjang, hash_nama=False, tag_attr={}) if x[0] == "teks"]
assert it2[0][1:] == (0, 7), it2

# 6) alur penuh: Ekstrak -> isi terjemahan -> Inject; perintah engine di file hasil persis sama
g = os.path.join(R, "KagGame"); os.makedirs(os.path.join(g, "scenario"))
open(os.path.join(g, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
with open(os.path.join(g, "scenario", "first.ks"), "wb") as f:
    f.write(b"\xff\xfe" + "\r\n".join(SKRIP).encode("utf-16-le"))
pr = P.siapkan_game(g)
assert pr.engine == "KIRIKIRI", pr.engine
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr)
data = P.muat_entries(pr)
dlg = [e for e in data["entries"] if e.get("kind") == "dialog"]
assert all("eval" not in e["original"] and "Destruction" not in e["original"] for e in dlg), [e["original"] for e in dlg]
assert {e.get("pembicara") for e in dlg} >= {"アリス", "ア", "ユキ"}, [e.get("pembicara") for e in dlg]
for e in dlg:
    e["translation"] = e["original"].replace("おはよう", "selamat pagi").replace("さようなら", "sampai jumpa") \
        .replace("うん", "iya").replace("ねえ、聞いてる？", "Hei, dengar?").replace("元気？", "sehat?")
# entri lama dari versi sebelumnya (hanya perintah) yang "diterjemahkan" AI: tidak boleh ditulis ke game
i_eval = SKRIP.index(EVAL)
data["entries"].append({"file": dlg[0]["file"], "path": f"L{i_eval}-{i_eval}", "original": EVAL,
                        "translation": EVAL.replace("Destruction", "Penghancuran"), "kind": "dialog"})
P.simpan_teks(pr, data)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.aksi_inject(pr, None)
hasil = open(os.path.join(g, "scenario", "first.ks"), "rb").read()
teks = hasil[2:].decode("utf-16-le").split("\r\n")
assert teks[i_eval] == EVAL, teks[i_eval]
for b in SKRIP:
    if "eval" in b or "if exp" in b or b.startswith(("*", "@", "[cm]", "[endif]")):
        assert b in teks, b
assert "【アリス】「selamat pagi[r]sehat?」[p]" in teks, teks
assert '[nm t="ユキ"]「sampai jumpa」[p]' in teks, teks

# 7) nama pembicara dikunci sekali sebagai istilah wajib
asli = P.panggil_ai
P.panggil_ai = lambda prompt, *a, **k: ("\n".join(f"{n}|" + {"アリス": "Arisu", "ユキ": "Yuki", "ア": "A"}.get(x, "?")
                                                  for n, x in (l.split("|", 1) for l in prompt.splitlines()
                                                               if "|" in l and l.split("|", 1)[0].isdigit())), "TES", "OK")
try:
    es = [{"kind": "dialog", "pembicara": p, "original": "x"} for p in ("アリス", "アリス", "ユキ", "Bob", "ア")]
    with open(P.file_istilah(pr), "w", encoding="utf-8") as f:
        f.write("ユキ = Yukki\n")                            # suntingan pengguna tidak ditimpa
    n = P.istilah_dari_pembicara(pr, es, tokoh_ring=[("ア", "=", "")])
    ist = dict(P.baca_istilah(pr))
    assert n == 1 and ist.get("アリス") == "Arisu" and ist.get("ユキ") == "Yukki" and "Bob" not in ist and "ア" not in ist, ist
    assert P.istilah_dari_pembicara(pr, es) == 1      # 'ア' (tidak ada di profil lagi) baru sekarang ditambahkan
    assert P.istilah_dari_pembicara(pr, es) == 0      # sudah semua: tidak ada permintaan AI baru yang berguna
finally:
    P.panggil_ai = asli

# 8) game yang sudah punya patch milik sendiri (mis. terjemahan Inggris dari penggemar): sumber teks bisa dipilih,
#    patch itu tidak diubah, hasil ditulis ke patch2.xp3, dan Pulihkan hanya menghapus patch buatan kita
g2 = os.path.join(R, "KagPatch"); os.makedirs(g2)
open(os.path.join(g2, "krkr.exe"), "wb").write(b"MZ")
ks = lambda baris: b"\xff\xfe" + "\r\n".join(baris).encode("utf-16-le")
P.xp3_tulis(os.path.join(g2, "data.xp3"), {"scenario/first.ks": ks(["*start", "「おはよう」[p]"]), "image/bg.png": b"\x89PNG"})
P.xp3_tulis(os.path.join(g2, "patch.xp3"), {"scenario/first.ks": ks(["*start", "\"Good morning.\"[p]"])})
patch_asli = open(os.path.join(g2, "patch.xp3"), "rb").read()
pr2 = P.siapkan_game(g2)
assert pr2.engine == "KIRIKIRI" and P.kiri_patch_luar(pr2) == ["patch.xp3"]
jawab, ditanya = ["1"], []
tanya_asli = P.tanya
def _tanya(t, d=""):
    ditanya.append(t)
    return jawab[0]
P.tanya = _tanya
try:
    with contextlib.redirect_stdout(io.StringIO()):
        assert P.aksi_ekstrak(pr2)
    org = [e["original"] for e in P.muat_entries(pr2)["entries"] if e.get("kind") == "dialog"]
    assert org == ['"Good morning."[p]'], org            # patch dibaca sesudah data.xp3 (dulu salinan data.xp3 menutupinya)
    assert len(ditanya) == 1 and P.kiri_baca_pilihan_sumber(pr2) == "patch"
    jawab[0] = "2"
    with contextlib.redirect_stdout(io.StringIO()):
        assert P.aksi_ekstrak(pr2)
    data2 = P.muat_entries(pr2)
    org = [e["original"] for e in data2["entries"] if e.get("kind") == "dialog"]
    assert org == ["「おはよう」[p]"], org                 # sumber asli: patch milik game diabaikan
    assert P.kiri_baca_pilihan_sumber(pr2) == "asli"
    pr2._otomatis = True                                  # Terjemahkan otomatis: pilihan yang tersimpan dipakai tanpa bertanya
    n_tanya = len(ditanya)
    with contextlib.redirect_stdout(io.StringIO()):
        assert P.aksi_ekstrak(pr2)
    assert len(ditanya) == n_tanya
    pr2._otomatis = False
finally:
    P.tanya = tanya_asli
data2 = P.muat_entries(pr2)
for e in data2["entries"]:
    if e.get("kind") == "dialog":
        e["translation"] = e["original"].replace("おはよう", "Selamat pagi")
P.simpan_teks(pr2, data2)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.aksi_inject(pr2, None)
assert open(os.path.join(g2, "patch.xp3"), "rb").read() == patch_asli, "patch milik game tidak boleh diubah"
p2 = os.path.join(g2, "patch2.xp3")
assert os.path.exists(p2) and "patch2.xp3 dibuat" in buf.getvalue(), buf.getvalue()[-800:]
with open(p2, "rb") as fh:
    idx = P.xp3_indeks(fh)
    isi = P.xp3_baca(fh, idx["scenario/first.ks"][0]).decode("utf-16-le", "replace")
assert "Selamat pagi" in isi, isi
assert P.kiri_nama_patch(pr2) == "patch2.xp3"             # Inject ulang menulis ke patch yang sama
pr2.hapus_buatan()
assert not os.path.exists(p2) and open(os.path.join(g2, "patch.xp3"), "rb").read() == patch_asli
# rantai patch KAG3: patch2.xp3 dst. dimuat berurutan sampai nomor pertama yang hilang -> patch kita di nomor kosong pertama
open(os.path.join(g2, "patch3.xp3"), "wb").write(open(os.path.join(g2, "patch.xp3"), "rb").read())
assert P.kiri_nama_patch(pr2) == "patch2.xp3"             # patch3.xp3 (sesudah celah) tidak dimuat game
os.remove(os.path.join(g2, "patch3.xp3"))
# skrip awal game: memuat patch2.xp3 dst.?
assert P.kiri_muat_patch_bernomor(pr2) is None            # tidak ada Initialize.tjs/startup.tjs yang terbaca
os.makedirs(os.path.join(g2, "system"), exist_ok=True)
with open(os.path.join(g2, "system", "Initialize.tjs"), "w", encoding="utf-8") as f:
    f.write('useArchiveIfExists("patch.xp3");\n')
assert P.kiri_muat_patch_bernomor(pr2) is False
with open(os.path.join(g2, "system", "Initialize.tjs"), "a", encoding="utf-8") as f:
    f.write('for(var i = 2; ; i++) { if(Storages.isExistentStorage(System.exePath + "patch" + i + ".xp3")) break; }\n')
assert P.kiri_muat_patch_bernomor(pr2) is True
shutil.rmtree(os.path.join(g2, "system"))
# enkoding: KiriKiri membaca teks tanpa BOM sebagai Shift-JIS
assert P.kiri_enc_tulis(("utf-8", b""), ["Hello."], ["Halo."]) == ("utf-8", b"")              # ASCII saja: tetap
assert P.kiri_enc_tulis(("utf-8", b""), ["Hello."], ["Halo…"]) == ("cp932", b"")             # dulu UTF-8 tanpa BOM
assert P.kiri_enc_tulis(("utf-8", b""), ["Hello."], ["Café"]) == ("utf-16-le", b"\xff\xfe")  # tak ada di Shift-JIS
assert P.kiri_enc_tulis(("cp932", b""), ["こんにちは"], ["Hai, Café"]) == ("utf-16-le", b"\xff\xfe")   # dulu jadi '?'
assert P.kiri_enc_tulis(("cp932", b""), ["こんにちは"], ["Hai…"]) == ("cp932", b"")
assert P.kiri_enc_tulis(("utf-8", b""), ["你好"], ["Halo…"]) == ("utf-8", b"")               # game memang UTF-8
assert P.kiri_enc_tulis(("utf-16-le", b"\xff\xfe"), ["x"], ["é"]) == ("utf-16-le", b"\xff\xfe")
g3 = os.path.join(R, "KagSjis"); os.makedirs(os.path.join(g3, "scenario"))
open(os.path.join(g3, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g3, "data.xp3"), {"image/bg.png": b"\x89PNG"})
open(os.path.join(g3, "scenario", "a.ks"), "wb").write("*start\r\n\"Hello there.\"[p]\r\n".encode("ascii"))
pr3 = P.siapkan_game(g3)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr3)
d3 = P.muat_entries(pr3)
for e in d3["entries"]:
    if e.get("kind") == "dialog":
        e["translation"] = '"Halo, Café…"[p]'
P.simpan_teks(pr3, d3)
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_inject(pr3, None)
raw = open(os.path.join(g3, "scenario", "a.ks"), "rb").read()
assert raw.startswith(b"\xff\xfe") and '"Halo, Café…"[p]' in raw[2:].decode("utf-16-le"), raw[:80]
# tanpa patch milik game: tetap patch.xp3 seperti dulu
assert P.kiri_nama_patch(pr) == "patch.xp3" and P.kiri_patch_luar(pr) == []
# 9) gambar pengganti ikut masuk patch buatan kita (KiriKiri/Kirikiroid2 membaca patch lebih dulu daripada berkas lepas)
os.makedirs(os.path.join(g3, "bgimage"))
open(os.path.join(g3, "bgimage", "judul.png"), "wb").write(b"\x89PNG-asli")
gb = os.path.join(P.folder_gambar(pr3), "bgimage"); os.makedirs(gb, exist_ok=True)
open(os.path.join(gb, "judul.png"), "wb").write(b"\x89PNG-terjemahan")
with contextlib.redirect_stdout(io.StringIO()) as o9:
    P.inject_gambar(pr3)
with open(os.path.join(g3, "patch.xp3"), "rb") as f:
    idx9 = P.xp3_indeks(f)
    assert P.xp3_baca(f, idx9["bgimage/judul.png"][0]) == b"\x89PNG-terjemahan", sorted(idx9)
    assert "scenario/a.ks" in idx9 and P.xp3_baca(f, idx9["scenario/a.ks"][0]).startswith(b"\xff\xfe")   # skrip tetap ada
assert "1 gambar" in o9.getvalue(), o9.getvalue()[-300:]
with contextlib.redirect_stdout(io.StringIO()):                 # Inject lengkap berikutnya: skrip + gambar tetap di patch
    P.aksi_inject(pr3, None)
with open(os.path.join(g3, "patch.xp3"), "rb") as f:
    idx9 = P.xp3_indeks(f)
assert "bgimage/judul.png" in idx9 and "scenario/a.ks" in idx9, sorted(idx9)
# 9b) gambar DI DALAM XP3 (kebanyakan game KiriKiri/Kirikiroid2) ikut terdaftar di Terjemahkan gambar & Penjelajah,
#     penggantinya masuk patch buatan kita. Dulu hanya arsip RPA/RGSS yang dibuka: "tidak ada gambar ditemukan".
from PIL import Image as _Im9
def _png9(w):
    b = io.BytesIO(); _Im9.new("RGB", (w, 20), (200, 30, 30)).save(b, "PNG"); return b.getvalue()
g5 = os.path.join(R, "KagXp3Gbr"); os.makedirs(g5)
open(os.path.join(g5, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g5, "data.xp3"), {"bgimage/judul.png": _png9(40), "scenario/first.ks": "*start\nこんにちは[p]\n".encode("utf-16")})
P.xp3_tulis(os.path.join(g5, "image.xp3"), {"logo.png": _png9(30)})
pr5 = P.siapkan_game(g5)
assert pr5.engine == "KIRIKIRI", pr5.engine
sm = P._gbr_semua(pr5)
assert sm.get("data.xp3::bgimage") == ["data.xp3::bgimage/judul.png"] and sm.get("image.xp3::") == ["image.xp3::logo.png"], sm
assert P.gbr_saran("data.xp3::bgimage") and P.gbr_saran("image.xp3::")
assert P.jelajah_buka(pr5, "data.xp3::bgimage/judul.png")["bisa_ganti"]
assert P.jelajah_tujuan_ganti(pr5, "data.xp3::bgimage/judul.png") == "bgimage/judul.png"
assert P.jelajah_tujuan_ganti(pr5, "image.xp3::logo.png") == "image/logo.png"
sun = os.path.join(R, "sunting9.png"); _Im9.new("RGB", (40, 20), (0, 0, 255)).save(sun)
sun2 = os.path.join(R, "sunting9b.png"); _Im9.new("RGB", (30, 20), (0, 255, 0)).save(sun2)
with contextlib.redirect_stdout(io.StringIO()):
    P.jelajah_ganti(pr5, "data.xp3::bgimage/judul.png", sun)
    P.jelajah_ganti(pr5, "image.xp3::logo.png", sun2)
    P.inject_gambar(pr5)
with open(os.path.join(g5, "patch.xp3"), "rb") as f:
    idx5 = P.xp3_indeks(f)
    nm5 = {n.lower(): n for n in idx5}
    assert "judul.png" in nm5 and "logo.png" in nm5, sorted(idx5)
    assert _Im9.open(io.BytesIO(P.xp3_baca(f, idx5[nm5["judul.png"]][0]))).getpixel((1, 1)) == (0, 0, 255)
    assert _Im9.open(io.BytesIO(P.xp3_baca(f, idx5[nm5["logo.png"]][0]))).getpixel((1, 1)) == (0, 255, 0)
assert not any(k.startswith("patch.xp3") for k in P._gbr_semua(pr5)), "patch buatan kita tidak ikut didaftar"
# game bukan KiriKiri: isi XP3 tetap tidak bisa diganti (tidak ada patch yang membacanya)
pr5.engine = "RENPY"
assert not P.jelajah_buka(pr5, "data.xp3::bgimage/judul.png")["bisa_ganti"]
pr5.engine = "KIRIKIRI"
# arsip disamarkan XOR (tercatat saat Ambil teks): gambar di dalamnya dibuka supaya bisa dilihat & dipindai
P.xp3_tulis(os.path.join(g5, "image.xp3"), {"logo.png": bytes(x ^ 0x5A for x in _png9(30))})
P.simpan_json(os.path.join(pr5.kerja, "xp3_kunci.json"), {"scenario/first.ks": 0x5A})
h5 = P.jelajah_buka(pr5, "image.xp3::logo.png")
assert h5["jenis"] == "gambar" and h5["lebar"] == 30, h5
print("  ok: gambar di dalam XP3 KiriKiri terdaftar untuk diterjemahkan, penggantinya masuk patch.xp3")

# bungkus baris KAG per kata (KiriKiri memotong di tengah kata) + pecah halaman bila melebihi tinggi kotak
g4 = os.path.join(R, "KagWrap"); os.makedirs(os.path.join(g4, "scenario"))
open(os.path.join(g4, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g4, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
jp = "この部屋はとても静かで、窓の外には青い空が広がっている。"          # 28 huruf lebar per baris
skrip = ["*start", "[cm]"]
for i in range(30):
    skrip += [f"【マナミ】{jp}[r]", f"{jp}[r]", f"{jp}[p]", "[cm]"]
with open(os.path.join(g4, "scenario", "first.ks"), "wb") as f:
    f.write(b"\xff\xfe" + "\r\n".join(skrip).encode("utf-16-le"))
pr4 = P.siapkan_game(g4)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr4)
d4 = P.muat_entries(pr4)
uk = P.kag_ukuran_kotak(d4["entries"])
assert uk and abs(uk[0] - 28) < 0.5 and uk[1] == 3, uk
panjang = ("Usianya tiga tahun lebih muda dariku, genap dua puluh empat tahun ini. Paras cantik Manami selalu mencuri[r]"
           "perhatian orang sejak masa kuliah. Entah apa yang disukainya dariku, tapi dia memilihku dan kami "
           "menikah dua tahun lalu, lalu pindah ke kota ini bersama-sama untuk memulai hidup baru.[p]")
for e in d4["entries"]:
    if e["kind"] == "dialog":
        e["translation"] = "【マナミ】" + panjang
P.simpan_teks(pr4, d4)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.aksi_inject(pr4, None)
assert "dibungkus per kata" in buf.getvalue() and "[p][cm]" in buf.getvalue(), buf.getvalue()[-800:]
hasil = open(os.path.join(g4, "scenario", "first.ks"), "rb").read()[2:].decode("utf-16-le")
blok = hasil.split("[p]")[0]
for b in P.re.split(r"\[r\]", P.re.sub(r"【[^】]*】", "", blok.split("[cm]", 1)[1])):
    b = b.strip()
    assert b and P._em_latin(b) <= 28 * 0.9 + 0.01 and not b.endswith("-"), b      # tidak terpotong di tengah kata
assert "[p][cm]" in hasil.replace("\r\n", "").replace("\n", "")                # kelebihan baris -> halaman baru
assert "selalu mencuri perhatian" in hasil.replace("[r]\r\n", " ").replace("[r]\n", " ")
pendek = "【マナミ】Halo.[r]\nApa kabar?[p]"
assert P.kag_bungkus_teks(pendek, 25, 3, "[p][cm]") == pendek                      # sudah muat: tidak diubah
_bm = P.kag_bungkus_teks("Satu\n@bgm play\nDua dan tiga[p]", 3, 3, None)     # perintah di tengah: tetap di barisnya sendiri
assert "\n@bgm play\n" in _bm and _bm.replace("[r]", "").split() == ["Satu", "@bgm", "play", "Dua", "dan", "tiga[p]"], _bm
print("  ok: dialog KAG dibungkus per kata menurut lebar kotak; kelebihan baris dipecah [p][cm] seperti game")
tl_p = "Ini kalimat yang cukup panjang untuk dibungkus ulang karena melewati lebar kotak dialog game ini."
assert "[r]" in P.kag_bungkus_teks(tl_p, 12, 3, None) and "[p]" not in P.kag_bungkus_teks(tl_p, 12, 3, None)
print("  ok: game tanpa pemisah halaman: dibungkus tanpa galat, tidak dipecah halaman")
# tag halaman yang SUDAH ada di tengah kalimat: teks sesudahnya mulai dari baris pertama lagi (dulu dibungkus seolah masih
# satu halaman, jadi tampil "kali" sendirian lalu "dua atau tiga kali ..." di baris berikutnya)
def hal_(t):
    return [[b.strip() for b in h] for h in P._halaman_tampil_kag(t)]


asal = ("Belakangan ini, setiap kali selesai bekerja, badanku terasa pegal dan akhirnya kupijat sendiri. Bukan hanya satu[p][er]"
        " kali dua atau tiga kali. Kadang-kadang, aku bahkan terus melakukannya sampai menjelang kepulangan Takahiko-san.[p]")
b1 = P.kag_bungkus_teks(asal, 28.4, 3, "[p][er]", None, 1.1)
h1 = hal_(b1)
assert b1.count("[p][er]") == 1 and "satu[p][er]" in b1 and b1.endswith("[p]") and "[er][r]" not in b1, b1
assert h1[1][0].startswith("kali dua atau tiga kali. Kadang-kadang"), h1
assert P.kag_bungkus_teks(b1, 28.4, 3, "[p][er]", None, 1.1) == b1                      # dibungkus lagi: tidak berubah
# pindah halaman: dipotong di akhir kalimat, tidak menyisakan satu-dua kata; sisa sedikit ditampung di halaman yang sama
kal = "Kami berjalan pulang bersama sore itu sambil bercerita panjang lebar tentang pekerjaan. Hujan turun deras sekali dan kami berteduh di warung kecil. "
h2 = hal_(P.kag_bungkus_teks((kal * 2).strip(), 28.4, 3, "[p][er]", None, 1.1))
assert all(len(h) <= 3 and len(" ".join(h).split()) >= 8 and h[-1].endswith(".") for h in h2), h2
for n in range(8, 60):
    h = hal_(P.kag_bungkus_teks(" ".join(["katakata"] * n), 20, 3, "[p][er]", None, 1.1))
    assert all(len(x) <= 3 and all(P._em_latin(b) <= 22.01 for b in x) for x in h) and sum(len(" ".join(x).split()) for x in h) == n, h
    assert len(h) == 1 or min(len(" ".join(x).split()) for x in h) >= 4, (n, h)
# patah baris janggal dari AI dirapikan; dialog yang memang berbaris pendek tetap
assert hal_(P.kag_bungkus_teks("Bukan hanya satu kali[r]\ndua atau tiga kali.", 38, 3, "[p][er]")) == [["Bukan hanya satu kali dua atau tiga kali."]]
assert P.kag_bungkus_teks("Halo.[r]\nApa kabar?[r]\nBaik.", 38, 3, "[p][er]") == "Halo.[r]\nApa kabar?[r]\nBaik."
# tag berspasi tidak terbelah, dan baris berkas tidak pernah diawali * ; @ (dibaca KAG sebagai label/komentar/perintah)
b3 = P.kag_bungkus_teks("Dia menatapku lama [hati tx=merah besar sekali] lalu *menghela napas* pelan dan pergi begitu saja tanpa pamit.", 12, 3, "[p][er]")
assert "[hati tx=merah besar sekali]" in b3 and not any(x[:1] in "*;@" for x in b3.split("\n")), b3
# perintah di tengah pesan (@se, [voice ...]): tetap dibungkus, perintah tetap di barisnya sendiri di antara kata yang sama
tm = "Teh[r]\n@se storage=tuang\nitu dituangkan ke salah satu cangkir yang kami beli bersama dulu sekali di pasar.[p]"
bm = P.kag_bungkus_teks(tm, 38, 3, "[p][er]")
assert "\n@se storage=tuang\n" in bm and hal_(bm)[0][0].startswith("Teh itu dituangkan") and P.kag_bungkus_teks(bm, 38, 3, "[p][er]") == bm, bm
assert P.kag_bungkus_teks("Halo.[r]\n@wait time=200\nApa kabar?[p]", 38, 3, "[p][er]") == "Halo.[r]\n@wait time=200\nApa kabar?[p]"
assert P.kag_bungkus_teks("Teh[r]\n*label\nitu dingin.", 38, 3, "[p][er]") == "Teh[r]\n*label\nitu dingin."
print("  ok: tag halaman di tengah kalimat dihormati; halaman dipotong di akhir kalimat tanpa sisa satu kata; tag & *aksi* aman")
# baris asli dipotong jauh lebih pendek dari kotak (mis. versi Inggris yang dipotong penerjemahnya di ±68 huruf):
# lebar kotak diambil dari [position layer=message0] skrip & ukuran huruf, paling jauh 1,4 kali baris asli
import types as _ty
g5 = os.path.join(R, "kotak_skrip")
os.makedirs(os.path.join(g5, "scenario"))
kal = "The morning was quiet and we walked slowly along the river bank[r]"
es5 = [{"kind": "dialog", "file": "scenario/a.ks", "path": f"L{i}-{i + 1}", "original": kal + "\nuntil the sun was high.[p]"}
       for i in range(0, 60, 2)]
uk5 = P.kag_ukuran_kotak(es5)
pr5 = _ty.SimpleNamespace(engine="KIRIKIRI", root=g5, kerja=os.path.join(R, "_kerja_ks"))
os.makedirs(pr5.kerja)
assert P._kag_ukuran(pr5, es5, None)[:3] == uk5 + ("baris asli game",)   # tanpa pengaturan kotak: dari baris asli
with open(os.path.join(g5, "scenario", "first.ks"), "w", encoding="utf-8") as f:
    f.write("*start\n[position layer=message0 left=0 top=0 width=1280 height=720 marginl=40 marginr=40]\n"   # layar penuh
            "[position layer=message0 left=60 top=500 width=900 height=200 marginl=30 marginr=30]\n[deffont size=20]\n")
w5 = P.kag_kotak_skrip(pr5)
assert w5 == 42.0, w5                                                # yang paling sempit: (900-30-30)/20 em
uk_s = P._kag_ukuran(pr5, es5, None)
assert uk_s[0] == w5 and uk_s[1] == uk5[1] and uk_s[2] == "[position] di first.ks", (uk5, uk_s)
tl5 = ("Pagi itu sunyi dan kami berjalan pelan menyusuri tepi sungai sambil bercerita tentang banyak hal sampai "
       "matahari sudah tinggi di atas kepala.[p]")
b_lama = P.kag_bungkus_teks(tl5, uk5[0] * 0.9, uk5[1], "[p][er]")
b_baru = P.kag_bungkus_teks(tl5, uk_s[0] * 0.9, uk_s[1], "[p][er]")
assert b_baru.count("[r]") < b_lama.count("[r]") and all(P._em_latin(x) <= w5 * 0.9 + 0.01 for x in P._baris_tampil_kag(b_baru))
with open(os.path.join(g5, "scenario", "first.ks"), "w", encoding="utf-8") as f:
    f.write("[position layer=message0 width=1600 marginl=0 marginr=0]\n[deffont size=20]\n")          # terlalu lebar: abaikan
u_t = P._kag_ukuran(pr5, es5, None)
assert u_t[:3] == uk5 + ("baris asli game",) and "ditolak" in u_t[3], u_t
# Config.tjs (di dalam data.xp3 pun) & [position frame=] dengan lebar dari kepala gambar PNG
os.remove(os.path.join(g5, "scenario", "first.ks"))
with open(os.path.join(g5, "Config.tjs"), "w", encoding="utf-8") as f:
    f.write(";scWidth = 1280;\n;marginL = 20;\n;marginR = 20;\n;ml = 40;\n;mw = scWidth - 300;\n;defaultFontSize = 22;\n")
u_c = P._kag_ukuran(pr5, es5, None)
assert u_c[0] == round((980 - 40) / 22.0, 2) and u_c[2].startswith("Config.tjs"), u_c
import struct as _st, zlib as _zl
png = b"\x89PNG\r\n\x1a\n" + _st.pack(">I", 13) + b"IHDR" + _st.pack(">IIBBBBB", 900, 200, 8, 6, 0, 0, 0)
png += _st.pack(">I", _zl.crc32(png[12:29]))
with open(os.path.join(g5, "bingkai.png"), "wb") as f:
    f.write(png)
with open(os.path.join(g5, "scenario", "first.ks"), "w", encoding="utf-8") as f:
    f.write("[position layer=message0 frame=bingkai marginl=30 marginr=30 left=0 top=500]\n[deffont size=20]\n")
u_f = P._kag_ukuran(pr5, es5, None)
assert u_f[0] == 42.0 and u_f[2] == "[position] di first.ks", u_f
assert P._lebar_gambar(b"TLG5.0\x00raw\x1a" + b"\x04" + _st.pack("<II", 1100, 300)) == 1100
print("  ok: lebar kotak dibaca dari game (Config.tjs, [position] width=/frame=), tebakan dari baris asli hanya cadangan")
# game yang tidak memakai [p][cm]/[p][er] di tengah teks: kelebihan baris tetap dipecah dengan tag bawaan KAG
# (dulu ditumpuk di satu halaman -> baris bawah meluber keluar kotak, tidak terbaca di Kirikiroid)
es_t = [{"kind": "dialog", "file": "a.ks", "path": f"L{i}", "original": "あいうえおかきくけこさしすせそ[r]\nたちつてと[p]",
         "translation": ""} for i in range(30)]
es_t[0]["translation"] = tl_p * 3 + "[p]"
hasil_t, info_t = P.kag_bungkus(es_t, {}, None)
assert info_t and info_t["pisah"] == "[p][er]", info_t
tl_b = P.pasang_bungkus_kag(hasil_t[0]) if hasattr(P, "pasang_bungkus_kag") else \
    P.kag_bungkus_teks(es_t[0]["translation"], *hasil_t[0]["_kag_bungkus"])
assert "[p][er]" in tl_b and all(len(P._baris_tampil_kag(h)) <= info_t["baris"] for h in tl_b.split("[p][er]")), tl_b
P.SET["kag_pisah_bawaan"] = ""
assert P.kag_bungkus(es_t, {}, None)[1]["pisah"] is None
P.SET["kag_pisah_bawaan"] = "[p][er]"
print("  ok: game tanpa pemisah halaman di skrip: kelebihan baris dipecah [p][er] (bisa dimatikan)")
# KiriKiri versi Inggris: ["] = makro kutip pembuka. Tepi yang dirusak AI dipulihkan, dan '[\"]kalimat[\"]' /
# '[ kalimat ]' tidak lagi terbaca sebagai satu tag (dulu lolos cek kode & tertandai "Terlalu pendek")
K = P.KODE_TYRANO
A = '["]Three times a year we give[r]thanks to Kagachi-sama."'
for rusak in ('[\\"]Tiga kali setahun kami bersyukur[r]kepada Kagachi-sama.[\\"]', '[]Tiga kali setahun kami bersyukur[r]kepada Kagachi-sama.',
              '[ Tiga kali setahun kami bersyukur[r]kepada Kagachi-sama. ]', '[antilink]"Tiga kali setahun kami bersyukur[r]kepada Kagachi-sama."'):
    assert not P.tag_sama(A, rusak, K), rusak
    assert P.jaga_kurung_jp(A, rusak) == '["]Tiga kali setahun kami bersyukur[r]kepada Kagachi-sama."', P.jaga_kurung_jp(A, rusak)
assert P.jaga_kurung_jp('["]Hello."[p]', 'Halo.[p]') == '["]Halo."[p]'
assert P.jaga_kurung_jp('[antilink]["]Hi."', '[antilink]["]Hai."') == '[antilink]["]Hai."'   # tidak berawalan ["]: dibiarkan
assert K.findall('[\\"]kalimat utuh[\\"]') == [] and K.findall("[ kalimat utuh ]") == []
for tag in ('[font color="0xff0000"]', '[link target="*a" text="Go [now]"]', '[eval exp="f.a[1]=2"]', "[ruby text='かん']", '[「]', '["]'):
    assert K.findall(tag) == [tag], tag
v = P.cek_mutu({"original": A, "translation": '[\\"]Tiga kali setahun kami bersyukur[r]kepada Kagachi-sama.[\\"]', "kind": "dialog"}, [], K)
assert "pendek" not in v, v
assert P.tebak_pembicara('["]Hello there."') == "" and P.tebak_pembicara("【アリス】こんにちは") == "アリス"   # ["] bukan nama
assert not P._cek_saring("kode", '=== Chapter 7: What Must Not Be Said ===', P.KODE_TYRANO, "KIRIKIRI")   # judul berbingkai
assert P._cek_saring("kode", 'if (a == 1) { b = 2; }', P.KODE_TYRANO, "KIRIKIRI")
_e = {"file": "scenario/a.ks", "kind": "dialog", "original": '["]你好，今天天气很好。[p]', "translation": '["]你好，今天天气很好。[p]'}
assert P.perlu_ulang(_e, P.KODE_TYRANO), "dialog KAG berawalan [\"] berhuruf Mandarin harus bisa diisi cadangan mesin"
assert not P.perlu_ulang(dict(_e, original="[jump storage=\"第一章.ks\"]"), P.KODE_TYRANO)
print("  ok: tag kutip [\"] KiriKiri: tepi rusak dipulihkan, kalimat berkurung tidak dianggap tag, tidak 'Terlalu pendek'")
# tag berspasi sesudah "[" (bentuk dari tangkapan layar pengguna): baris perintah tidak diambil sebagai kalimat
SPASI = ['[ playbgm loop=true storage=&f.FILE cond="mp.style==\'通常\'"]',
         '[ xchgbgm loop=true time=&mp.time overlap=&mp.over storage=&f.FILE cond="mp.style==\'クロス\'"]',
         '\t[ 待ち time=1000]', '\t[ backlay]', '\t[ 背景 trans=false file=タイトル]', '\t[ 1000trans]',
         '\t[ playse buf=&global.SSE_BUF loop=false storage=&tf.SystemCallNum cond="!tf.タイトル"]',
         '\t[ 上下 time=3000 dir=上]', '[ cm]「おはよう」[ p]', '[\tnm t="ユキ"]「またね」[ p]']
_it = [x for x in P.klasifikasi_ks(SPASI, hash_nama=False, tag_attr={}, kag=True) if x[0] == "teks"]
assert _it == [("teks", 8, 8), ("teks", 9, 9)], _it
assert P.teks_baris_ks('[ cm]「おはよう」[ p]') == "「おはよう」"
print("  ok: tag KAG dengan spasi sesudah '[' ([ playbgm ...], [ 待ち time=1000]) tidak diambil sebagai kalimat")
print("LULUS tes_kirikiri_kag")
