"""Uji terjemahan tulisan di gambar (AI tiruan): pilih gambar, hapus tulisan lama, tulis terjemahan, ukuran/mode tetap."""
import os, sys, json
R = os.path.abspath(sys.argv[1]); os.environ["PENERJEMAH_ROOT"] = R; os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw
g = os.path.join(R, "GambarMV")
for d in ("data", "img/titles1", "img/characters"):
    os.makedirs(os.path.join(g, d), exist_ok=True)
json.dump({"gameTitle": "x"}, open(os.path.join(g, "data", "System.json"), "w"))
im = Image.new("RGB", (816, 624), (30, 60, 120)); ImageDraw.Draw(im).text((330, 300), "TITLE TEXT", fill=(255, 255, 0))
im.save(os.path.join(g, "img/titles1/Title.png"))
im2 = Image.new("RGBA", (400, 100), (0, 0, 0, 0)); ImageDraw.Draw(im2).text((150, 40), "LOGO", fill=(255, 0, 0, 255))
im2.save(os.path.join(g, "img/titles1/Logo.png"))
Image.new("RGB", (144, 192), (1, 2, 3)).save(os.path.join(g, "img/characters/Actor.png"))
import penerjemah as P
P.muat_pengaturan()
pr = P.siapkan_game(g)
assert P.gambar_ai(pr) == 2
hasil = os.path.join(P.folder_gambar(pr), "img", "titles1")
t = Image.open(os.path.join(hasil, "Title.png")); l = Image.open(os.path.join(hasil, "Logo.png"))
assert t.size == (816, 624) and t.mode == "RGB" and l.size == (400, 100) and l.mode == "RGBA"
assert not any(px[0] > 200 and px[1] > 200 and px[2] < 100 for px in t.getdata())          # tulisan kuning lama hilang
assert any(px == (255, 255, 255) for px in t.crop((150, 240, 670, 380)).getdata())          # terjemahan putih tergambar
assert not os.path.exists(os.path.join(P.folder_gambar(pr), "img", "characters", "Actor.png"))
assert P.gambar_ai(pr) == 0                                                                  # yang selesai tidak diulang

# --- alur wizard: daftar folder -> pindai -> ubah (arah, matikan) -> buat ---
fl = {x["folder"]: x for x in P.gbr_folder_daftar(pr)}
assert fl["img/titles1"]["saran"] and fl["img/titles1"]["jumlah"] == 2 and not fl["img/characters"]["saran"]
assert P.gbr_pilih_otomatis(pr) == ["img/titles1"]
assert P.gbr_pindai(pr, folder=["img/characters"]) == 1                                     # pilih sendiri folder lain
d = P.gbr_daftar(pr)
assert {g["rel"] for g in d["gambar"]} == {"img/titles1/Title.png", "img/titles1/Logo.png", "img/characters/Actor.png"}
# editor per folder: folder yang terakhir dipindai tampil sendiri, suntingan folder lain tetap tersimpan
da = P.gbr_daftar(pr, folder="aktif")
assert [g["rel"] for g in da["gambar"]] == ["img/characters/Actor.png"] and da["tampil"] == ["img/characters"], da["tampil"]
assert [(x["folder"], x["jumlah"]) for x in da["per_folder"]] == [("img/characters", 1), ("img/titles1", 2)]
assert {g["rel"] for g in P.gbr_daftar(pr, folder=["img/titles1"])["gambar"]} == {"img/titles1/Title.png", "img/titles1/Logo.png"}
assert P.gbr_folder_dari("data.rpa::images/bg/a.png") == "data.rpa::images/bg" and P.gbr_folder_dari("x.rpa::a.png") == "x.rpa::"
assert P.gbr_folder_dari("img/titles1/Title.png") == "img/titles1" and P.gbr_folder_dari("a.png") == ""
assert not os.path.exists(os.path.join(P.folder_gambar(pr), "img", "characters", "Actor.png"))   # pindai belum mengubah gambar
P.gbr_ubah(pr, "img/titles1/Title.png", 0, terjemahan="Mulai", arah="menurun")
for arah in ("mendatar", "putar", "menurun"):
    P.gbr_ubah(pr, "img/titles1/Title.png", 0, arah=arah)
    im_h, _ = P.gbr_render(pr, "img/titles1/Title.png")
    assert im_h.size == (816, 624) and any(px == (255, 255, 255) for px in im_h.crop((150, 240, 670, 380)).getdata()), arah
P.gbr_ubah(pr, "img/titles1/Logo.png", 0, aktif=False)                                      # biarkan tulisan asli
assert P.gbr_buat(pr) == 2
assert os.path.exists(os.path.join(P.folder_gambar(pr), "img", "characters", "Actor.png"))
assert not os.path.exists(os.path.join(hasil, "Logo.png"))                                  # dimatikan -> pengganti dihapus
P.gbr_ubah(pr, "img/characters/Actor.png", lewati=True); P.gbr_buat(pr)
assert not os.path.exists(os.path.join(P.folder_gambar(pr), "img", "characters", "Actor.png"))
# file yang diganti sendiri tidak ditimpa / dihapus, KECUALI gambar itu diedit lagi di editor setelahnya
import time as _tm
t_path = os.path.join(hasil, "Title.png")
P.gbr_ubah(pr, "img/titles1/Title.png", 0, terjemahan="Judul")
_tm.sleep(0.02)
Image.new("RGB", (816, 624), (9, 9, 9)).save(t_path)
P.gbr_buat(pr)
assert Image.open(t_path).getpixel((5, 5)) == (9, 9, 9)                                  # ditaruh setelah edit: tetap
P.gbr_ubah(pr, "img/titles1/Title.png", lewati=True); P.gbr_buat(pr)
assert os.path.exists(t_path)                                                             # lewati: file sendiri tidak dihapus
P.gbr_ubah(pr, "img/titles1/Title.png", lewati=False)
_tm.sleep(0.02)
P.gbr_ubah(pr, "img/titles1/Title.png", 0, terjemahan="Judul baru")                      # diedit lagi setelah file ditaruh
assert P.gbr_buat(pr) == 1 and Image.open(t_path).getpixel((5, 5)) != (9, 9, 9)
assert os.path.isfile(os.path.join(P._gbr_dir(pr)[0], "cadangan_manual", "img", "titles1", "Title.png"))

# --- tombol kecil vertikal (50x200, gaya はじめから): tulisan ditumpuk, bukan mendatar kecil berantakan ---
blk = {"box_2d": [50, 100, 950, 900], "teks": "はじめから", "terjemahan": "DARI AWAL"}
assert P.arah_bawaan(blk, (50, 200)) == "menurun"
assert P.arah_bawaan(dict(blk, terjemahan="Mulai permainan dari awal sekali"), (50, 200)) == "putar"
assert P.arah_bawaan(blk, (400, 100)) == "mendatar"
assert P.arah_efektif(dict(blk, arah="mendatar"), (50, 200)) == "menurun"                     # hasil pindai lama
assert P.arah_efektif(dict(blk, arah="mendatar", arah_dipilih=True), (50, 200)) == "mendatar"  # pilihan sendiri menang
assert P._gbr_rapikan([dict(blk, arah="menurun")], (50, 200))[0]["arah"] == "menurun"
tombol = Image.new("RGB", (50, 200), (0, 0, 0))
hasil_t = P.gambar_tulis_ulang(tombol, [dict(blk, aktif=True, warna="#ffffff", arah="menurun")])
px = hasil_t.load()
kolom_isi = [x for x in range(50) if any(px[x, y] == (255, 255, 255) for y in range(200))]
baris_isi = [y for y in range(200) if any(px[x, y] == (255, 255, 255) for x in range(50))]
assert kolom_isi and max(kolom_isi) - min(kolom_isi) < 35, kolom_isi                       # satu kolom di tengah
assert baris_isi and max(baris_isi) - min(baris_isi) > 120, (min(baris_isi), max(baris_isi))   # memanjang ke bawah
f_jarak = sorted(set(baris_isi))
assert any(b - a >= 6 for a, b in zip(f_jarak, f_jarak[1:])), "celah antar kata"

# --- hapus dari daftar: tidak dipindai, tidak dibuat, pengganti buatan kita dihapus; bisa dikembalikan ---
P.gbr_ubah(pr, "img/titles1/Title.png", 0, terjemahan="Judul lagi"); assert P.gbr_buat(pr) >= 1
assert os.path.exists(t_path)
assert P.gbr_hapus(pr, ["img/titles1/Title.png"]) == 1
assert not os.path.exists(t_path)                                                           # Inject berikutnya: gambar asli
d = P.gbr_daftar(pr)
assert "img/titles1/Title.png" not in {x["rel"] for x in d["gambar"]} and d["dihapus"] == ["img/titles1/Title.png"]
assert P.gbr_buat(pr) == 0 and not os.path.exists(t_path)
assert P.gbr_pindai(pr, file=["img/titles1/Title.png"], ulang=True) == 0                     # tidak dipindai ulang
assert all(x["jumlah"] == 1 for x in P.gbr_folder_daftar(pr) if x["folder"] == "img/titles1")
assert P.gbr_hapus(pr, ["img/titles1/Title.png"], hapus=False) == 1
assert "img/titles1/Title.png" in {x["rel"] for x in P.gbr_daftar(pr)["gambar"]}
assert P.gbr_buat(pr) == 1 and os.path.exists(t_path)
# setelah Inject: gambar di folder game sudah terjemahan; editor tetap membaca gambar ASLI dari cadangan
asli_t = open(os.path.join(g, "img/titles1/Title.png"), "rb").read()
import contextlib as _cl, io as _io
with _cl.redirect_stdout(_io.StringIO()):
    P.inject_gambar(pr)
assert open(os.path.join(g, "img/titles1/Title.png"), "rb").read() != asli_t      # game sudah memakai gambar terjemahan
assert P._gbr_data_asli(pr, "img/titles1/Title.png") == asli_t
_, h_ = P._gbr_buka(pr, "img/titles1/Title.png")
assert any(px[0] > 200 and px[1] > 200 and px[2] < 100 for px in h_["gambar"].convert("RGB").getdata())   # tulisan asli
# warna huruf, warna latar, ukuran huruf per tulisan
P.gbr_ubah(pr, "img/titles1/Title.png", 0, terjemahan="Mulai", aktif=True, arah="mendatar")
P.gbr_ubah(pr, "img/titles1/Title.png", 0, warna="#ff0000", latar="00ff00", skala=60)
b0 = P.gbr_status(pr)["hasil"]["img/titles1/Title.png"]["blok"][0]
assert b0["warna"] == "#ff0000" and b0["latar"] == "#00ff00" and b0["skala"] == 60
im_c, _ = P.gbr_render(pr, "img/titles1/Title.png")
px_ = list(im_c.convert("RGB").getdata())
assert (0, 255, 0) in px_ and any(p_[0] > 200 and p_[1] < 60 and p_[2] < 60 for p_ in px_)      # latar hijau, huruf merah
def lebar_merah(im_):
    xs = [i % im_.width for i, p_ in enumerate(im_.convert("RGB").getdata()) if p_[0] > 200 and p_[1] < 60 and p_[2] < 60]
    return max(xs) - min(xs)
w60 = lebar_merah(im_c)
P.gbr_ubah(pr, "img/titles1/Title.png", 0, skala=150)
w150 = lebar_merah(P.gbr_render(pr, "img/titles1/Title.png")[0])
assert w150 > w60 * 1.5, (w60, w150)                                                          # huruf membesar
P.gbr_ubah(pr, "img/titles1/Title.png", 0, skala=999)
assert P.gbr_status(pr)["hasil"]["img/titles1/Title.png"]["blok"][0]["skala"] == 200            # dibatasi 200%
P.gbr_ubah(pr, "img/titles1/Title.png", 0, warna="", latar="", skala=100)
b0 = P.gbr_status(pr)["hasil"]["img/titles1/Title.png"]["blok"][0]
assert b0["warna"] == b0.get("warna_ai") and b0["latar"] is None and b0["skala"] == 100        # kembali ke asli/otomatis
try:
    P.gbr_ubah(pr, "img/titles1/Title.png", 0, warna="merah")
    raise AssertionError("warna tidak sah diterima")
except ValueError:
    pass
# pindai ulang satu folder: folder itu saja yang dipindai lagi (hasil edit diganti), folder lain tetap
P.gbr_ubah(pr, "img/characters/Actor.png", 0, terjemahan="Tokoh")
P.gbr_ubah(pr, "img/titles1/Title.png", 0, terjemahan="Judul saya")
with _cl.redirect_stdout(_io.StringIO()):
    P.gbr_pindai(pr, folder=["img/titles1"], ulang=True)
hs = P.gbr_status(pr)["hasil"]
assert hs["img/titles1/Title.png"]["blok"][0]["terjemahan"] != "Judul saya"
assert hs["img/characters/Actor.png"]["blok"][0]["terjemahan"] == "Tokoh"
# gabung dua baris tulisan yang dipecah pindai, lalu pisahkan lagi
st_ = P.gbr_status(pr)
v_ = st_["hasil"]["img/titles1/Title.png"]
b_a = dict(v_["blok"][0], box_2d=[400, 200, 450, 800], teks="テスト", terjemahan="Mulai", tl_ai="Mulai", aktif=True)
b_b = dict(v_["blok"][0], box_2d=[460, 220, 520, 780], teks="ゲーム", terjemahan="permainan", tl_ai="permainan", aktif=True)
v_["blok"] = [b_a, b_b]
P.gbr_simpan(pr, st_)
vg = P.gbr_gabung(pr, "img/titles1/Title.png", 0)
assert len(vg["blok"]) == 1 and vg["blok"][0]["teks"] == "テストゲーム" and vg["blok"][0]["terjemahan"] == "Mulai permainan"
assert vg["blok"][0]["box_2d"] == [400, 200, 520, 800] and len(vg["blok"][0]["asal"]) == 2 and not vg["dibuat"]
P.gbr_render(pr, "img/titles1/Title.png")
try:
    P.gbr_gabung(pr, "img/titles1/Title.png", 0)
    raise AssertionError("tulisan terakhir tidak boleh digabung")
except ValueError:
    pass
vp = P.gbr_pisah(pr, "img/titles1/Title.png", 0)
assert [b["teks"] for b in vp["blok"]] == ["テスト", "ゲーム"] and "asal" not in vp["blok"][0]
assert P._gabung_teks("Start", "game") == "Start game"
# balasan AI pindai gambar: terpotong/rusak bukan berarti "tanpa tulisan"
assert P.urai_blok_gambar("[]") == []
assert P.urai_blok_gambar('```json\n[{"box_2d": [1, 2, 3, 4], "teks": "A"}]\n```')[0]["teks"] == "A"
assert P.urai_blok_gambar('{"blok": [{"box_2d": [1, 2, 3, 4]}]}') == [{"box_2d": [1, 2, 3, 4]}]
potong = '[{"box_2d": [1, 2, 3, 4], "teks": "A", "terjemahan": "a"}, {"box_2d": [5, 6, 7, 8], "teks": "B", "terj'
assert [b["teks"] for b in P.urai_blok_gambar(potong)] == ["A"]                      # objek lengkap diselamatkan
assert P.urai_blok_gambar("") is None and P.urai_blok_gambar("Tidak ada tulisan.") is None
# folder 4 gambar bertulisan: model kuat dulu; model ringan hanya bila yang kuat habis, dan "tanpa tulisan" darinya
# tidak pasti; satu gambar gagal -> pindai lanjut; pindai ulang tidak menghapus hasil yang tadinya bertulisan
os.makedirs(os.path.join(g, "img/pictures"), exist_ok=True)
for n in range(4):
    Image.new("RGB", (300, 200), (10 * n, 40, 90)).save(os.path.join(g, "img/pictures", f"s{n}.png"))
B_ = lambda t: [{"box_2d": [100, 100, 300, 900], "teks": t, "terjemahan": t.upper()}]
antre, dipanggil, tanpa_l, prompt_l = [], [], [], []
def ai_urut(b, m, pr_, kuat=False, tanpa=()):
    model, hasil_ = antre.pop(0)
    dipanggil.append(kuat)
    tanpa_l.append(list(tanpa))
    prompt_l.append(pr_)
    if hasil_ == "HABIS":
        return None, "HABIS"
    if hasil_ == "GAGAL":
        return None, "GAGAL"
    P._GBR_MODEL["id"] = "G1:" + model
    return hasil_, "OK"
asli_v = P.panggil_gemini_gambar
P.panggil_gemini_gambar = ai_urut
try:
    antre[:] = [("x", "HABIS"), ("gemini-3.1-flash-lite", []),          # s0: kuat habis -> lite bilang kosong
                ("x", "GAGAL"),                                        # s1: gagal dibaca
                ("gemini-3.8-flash", B_("い")), ("gemini-3.8-flash", B_("う"))]
    with _cl.redirect_stdout(_io.StringIO()) as o_:
        P.gbr_pindai(pr, folder=["img/pictures"])
    hs = P.gbr_status(pr)["hasil"]
    assert [hs[f"img/pictures/s{n}.png"]["status"] for n in range(4)] == ["kosong", "gagal", "teks", "teks"], o_.getvalue()[-600:]
    assert dipanggil == [True, False, True, True, True] and hs["img/pictures/s0.png"]["lemah"]
    assert hs["img/pictures/s2.png"]["model"] == "gemini-3.8-flash" and "1 gagal" in o_.getvalue()
    assert "model ringan" in o_.getvalue()
    # Pindai berikutnya: hanya yang belum pasti (kosong dari model ringan) dan yang gagal
    antre[:] = [("gemini-3.8-flash", B_("あ")), ("gemini-3.8-flash", B_("え"))]
    with _cl.redirect_stdout(_io.StringIO()) as o_:
        P.gbr_pindai(pr, folder=["img/pictures"])
    hs = P.gbr_status(pr)["hasil"]
    assert all(hs[f"img/pictures/s{n}.png"]["status"] == "teks" for n in range(4)) and not antre
    # pindai ulang folder dengan model yang tidak menemukan tulisan: hasil bertulisan tetap
    P.gbr_ubah(pr, "img/pictures/s3.png", 0, terjemahan="Suntingan")
    antre[:] = [("gemini-3.8-flash", [])] * 2 + [("gemini-3.8-flash", B_("新"))] * 2
    with _cl.redirect_stdout(_io.StringIO()) as o_:
        P.gbr_pindai(pr, folder=["img/pictures"], ulang=True)
    hs = P.gbr_status(pr)["hasil"]
    assert all(hs[f"img/pictures/s{n}.png"]["status"] == "teks" for n in range(4)), o_.getvalue()[-500:]
    assert hs["img/pictures/s0.png"]["blok"][0]["teks"] == "あ" and "tetap dipakai" in o_.getvalue()
    assert hs["img/pictures/s3.png"]["blok"][0]["teks"] == "新"                   # pindai ulang yang menemukan tulisan: diganti
    # gambar yang "tanpa tulisan": pindai berikutnya memakai model LAIN dan perintah memeriksa lebih teliti
    st_ = P.gbr_status(pr)
    st_["hasil"]["img/pictures/s1.png"] = {"status": "kosong", "blok": [], "v": P.GBR_VERSI_HASIL,
                                           "model": "gemini-3.8-flash", "dicoba": ["gemini-3.8-flash"]}
    P.gbr_simpan(pr, st_)
    antre[:] = [("gemini-3.6-flash", [])]
    tanpa_l.clear(); prompt_l.clear()
    with _cl.redirect_stdout(_io.StringIO()):
        P.gbr_pindai(pr, file=["img/pictures/s1.png"], ulang=True)
    assert tanpa_l == [["gemini-3.8-flash"]] and P.PROMPT_GAMBAR_TELITI in prompt_l[0]
    assert P.gbr_status(pr)["hasil"]["img/pictures/s1.png"]["dicoba"] == ["gemini-3.8-flash", "gemini-3.6-flash"]
    # daftar diagnosa untuk tampilan: gambar tanpa tulisan / gagal dengan modelnya
    st_ = P.gbr_status(pr)
    st_["hasil"]["img/pictures/s1.png"] = {"status": "kosong", "blok": [], "v": P.GBR_VERSI_HASIL, "model": "gemma-4-31b-it",
                                           "lemah": True}
    P.gbr_simpan(pr, st_)
    tn = P.gbr_daftar(pr, folder=["img/pictures"])["tanpa"]
    assert tn == [{"rel": "img/pictures/s1.png", "status": "kosong", "model": "gemma-4-31b-it", "lemah": True, "galat": "",
                  "dicoba": []}]
    # hasil "tanpa tulisan" versi lama dipindai lagi otomatis, yang baru (model kuat) tidak
    st_ = P.gbr_status(pr)
    st_["hasil"]["img/pictures/s1.png"] = {"status": "kosong", "blok": []}
    st_["hasil"]["img/pictures/s2.png"] = {"status": "kosong", "blok": [], "v": P.GBR_VERSI_HASIL, "model": "gemini-3.8-flash"}
    P.gbr_simpan(pr, st_)
    antre[:] = [("gemini-3.8-flash", B_("お"))]
    with _cl.redirect_stdout(_io.StringIO()) as o_:
        P.gbr_pindai(pr, folder=["img/pictures"])
    assert "1 gambar dipindai" in o_.getvalue() and not antre, o_.getvalue()[-400:]
finally:
    P.panggil_gemini_gambar = asli_v
# PNG transparan dengan tulisan gelap: dikirim di atas latar terang (dulu jadi hitam di atas hitam)
tr = Image.new("RGBA", (200, 80), (0, 0, 0, 0)); ImageDraw.Draw(tr).rectangle((20, 20, 180, 60), fill=(10, 10, 10, 255))
k_ = P._gbr_siapkan_kirim(tr)
assert k_.mode == "RGB" and k_.getpixel((5, 5)) == (255, 255, 255) and k_.getpixel((100, 40)) == (10, 10, 10)
tr2 = Image.new("RGBA", (200, 80), (0, 0, 0, 0)); ImageDraw.Draw(tr2).rectangle((20, 20, 180, 60), fill=(250, 250, 250, 255))
assert P._gbr_siapkan_kirim(tr2).getpixel((5, 5)) == (40, 40, 40)                         # tulisan terang: latar gelap
# gambar sangat tinggi dipotong; kotak dari potongan dipetakan kembali ke gambar utuh
pot = P._gbr_potongan((800, 6000))
assert len(pot) > 3 and pot[0][1] == 0 and pot[-1][3] == 6000 and all(b[1] < a[3] for a, b in zip(pot, pot[1:]))
assert P._gbr_potongan((816, 624)) == [(0, 0, 816, 624)]
tinggi = Image.new("RGB", (800, 6000), (90, 90, 90))
def ai_pot(b, m, pr_, kuat=False, tanpa=()):
    P._GBR_MODEL["id"] = "G1:gemini-3.8-flash"
    return [{"box_2d": [0, 0, 1000, 1000], "teks": "x" + str(len(b)), "terjemahan": "y"}], "OK"
asli_v = P.panggil_gemini_gambar
P.panggil_gemini_gambar = ai_pot
try:
    bk, stt, mdl = P.gbr_pindai_gambar(tinggi, "p")
finally:
    P.panggil_gemini_gambar = asli_v
assert stt == "OK" and mdl == "gemini-3.8-flash" and len(bk) >= 1
assert abs(bk[0]["box_2d"][0]) < 1e-6 and bk[0]["box_2d"][2] < 1000 and bk[0]["box_2d"][3] == 1000.0
# huruf diperbesar: latar pilihan ikut melebar menutup tulisannya; mode baris; arah tidak berubah sendiri
P.gbr_ubah(pr, "img/titles1/Title.png", 0, terjemahan="Mulai", aktif=True, arah="mendatar", latar="#00ff00", skala=100)
im100, _ = P.gbr_render(pr, "img/titles1/Title.png")
P.gbr_ubah(pr, "img/titles1/Title.png", 0, skala=180)
im180, _ = P.gbr_render(pr, "img/titles1/Title.png")
hijau = lambda im_: sum(1 for p_ in im_.convert("RGB").getdata() if p_ == (0, 255, 0))
assert hijau(im180) > hijau(im100) * 1.5, (hijau(im100), hijau(im180))
P.gbr_ubah(pr, "img/titles1/Title.png", 0, baris="satu", skala=100, latar="")
assert P.gbr_status(pr)["hasil"]["img/titles1/Title.png"]["blok"][0]["baris"] == "satu"
P.gbr_render(pr, "img/titles1/Title.png")
try:
    P.gbr_ubah(pr, "img/titles1/Title.png", 0, baris="acak")
    raise AssertionError("mode baris tidak sah diterima")
except ValueError:
    pass
bt = {"box_2d": [50, 100, 950, 900], "teks": "はじめから", "terjemahan": "DARI AWAL", "arah": "mendatar", "arah_tetap": True}
assert P.arah_efektif(bt, (50, 200)) == "mendatar"                    # arah tetap: tidak berubah sendiri
assert P.arah_efektif(dict(bt, arah_tetap=False), (50, 200)) == "menurun"   # data lama: dihitung dari kotak
# Inject gambar saja: editan yang belum dibuat (Buat belum ditekan) ikut dibuat dan terpasang
P.gbr_ubah(pr, "img/pictures/s0.png", 0, terjemahan="Diedit lagi", aktif=True)
assert "img/pictures/s0.png" in P.gbr_perlu_dibuat(pr)
with _cl.redirect_stdout(_io.StringIO()) as o_:
    P.inject_gambar(pr)
assert "belum dibuat: dibuat dulu" in o_.getvalue() and "img/pictures/s0.png" not in P.gbr_perlu_dibuat(pr)
assert open(os.path.join(g, "img/pictures/s0.png"), "rb").read() != P._gbr_data_asli(pr, "img/pictures/s0.png")   # terpasang
print("LULUS tes_gambar")
