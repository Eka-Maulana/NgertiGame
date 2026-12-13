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
# file yang diganti sendiri tidak ditimpa / dihapus
t_path = os.path.join(hasil, "Title.png")
Image.new("RGB", (816, 624), (9, 9, 9)).save(t_path)
P.gbr_ubah(pr, "img/titles1/Title.png", 0, terjemahan="Judul baru")
P.gbr_buat(pr)
assert Image.open(t_path).getpixel((5, 5)) == (9, 9, 9)
P.gbr_ubah(pr, "img/titles1/Title.png", lewati=True); P.gbr_buat(pr)
assert os.path.exists(t_path)
os.remove(t_path); P.gbr_ubah(pr, "img/titles1/Title.png", lewati=False)
assert P.gbr_buat(pr) == 1 and Image.open(t_path).getpixel((5, 5)) != (9, 9, 9)
print("LULUS tes_gambar")
