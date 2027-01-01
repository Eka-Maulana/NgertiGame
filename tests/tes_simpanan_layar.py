"""Uji simpanan layar (persen & Cek mutu yang bertahan antar buka aplikasi) dan penyaring pola serentak: hasil dari simpanan
harus selalu sama dengan hitungan penuh. Tanpa internet. Pakai: python tests/tes_simpanan_layar.py <folder_kerja>"""
import os, sys, shutil, json, re, time, random
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [AKAR, os.path.join(AKAR, "android", "app", "src", "main", "python")]
import penerjemah as P
import app_api as A
A.P = P
A.siapkan(R)


def ok(t):
    print("  ok:", t)


# game RPG Maker kecil: 4 peta x 30 dialog
g = os.path.join(R, "_game", "Simpan")
D = os.path.join(g, "data"); os.makedirs(D)
W = lambda n, d: json.dump(d, open(os.path.join(D, n), "w", encoding="utf-8"), ensure_ascii=False)
W("System.json", {"gameTitle": "試験", "locale": "ja_JP", "terms": {"basic": [], "commands": [], "params": [], "messages": {}}})
W("MapInfos.json", [None] + [{"id": i, "name": "MAP%d" % i} for i in range(1, 5)])
for m in range(1, 5):
    d = []
    for k in range(30):
        d += [{"code": 101, "indent": 0, "parameters": ["", 0, 0, 2, "アリス" if k % 2 else "ボブ"]},
              {"code": 401, "indent": 0, "parameters": ["\\C[2]地図%dの%d番目\\C[0]の話です。" % (m, k)]}]
    W("Map%03d.json" % m, {"displayName": "", "events": [None, {"id": 1, "name": "EV", "pages": [{"list": d + [{"code": 0, "indent": 0, "parameters": []}]}]}]})
open(os.path.join(g, "index.html"), "w").write("<html></html>")
os.makedirs(os.path.join(g, "js")); open(os.path.join(g, "js", "rmmz_core.js"), "w").write("")
A.daftar(True)
pr = P.siapkan_game(g)
P.aksi_ekstrak(pr)
data = P.muat_entries(pr); es = data["entries"]
assert len(es) >= 120, len(es)
for i, e in enumerate(es):
    if i % 5:
        e["translation"] = e["original"].replace("の話です。", " adalah sebuah cerita.").replace("地図", "Peta ").replace("番目", "")
P.simpan_teks(pr, data)


def penuh():
    return P._hitung_isi(P.muat_teks(pr)["entries"], P.pola_engine(pr))


# 1. persen: dari simpanan sama dengan hitungan penuh, dan hanya file yang berubah yang dibaca
assert P.hitung_status(pr) == penuh()
asli_muat, asli_baca, n_muat, dibaca = P.muat_teks, P.baca_json, [0], []
P.muat_teks = lambda *a, **k: (n_muat.__setitem__(0, n_muat[0] + 1), asli_muat(*a, **k))[1]
P.baca_json = lambda p, *a, **k: (dibaca.append(p), asli_baca(p, *a, **k))[1]
try:
    h = P.hitung_status(pr)
    assert n_muat[0] == 0, "teks tidak berubah: tidak boleh dimuat lagi"
    assert not [p for p in dibaca if p.startswith(pr.dir_teks)], dibaca
    bagian = P._berkas_teks(pr)
    assert len(bagian) > 1, "game uji harus punya beberapa file bagian"
    rel = next(r for r in bagian if "Map002" in r or "map002" in r.lower())
    isi = asli_baca(bagian[rel][0]); b = P._es_bagian(isi)
    next(e for e in b if e["translation"])["translation"] = "kode hilang"      # tag hilang -> kode beda bertambah
    next(e for e in b if not e["translation"])["translation"] = "terisi \\C[2]x\\C[0]"
    P._tulis_bagian_teks(bagian[rel][0], isi); dibaca.clear()
    h2 = P.hitung_status(pr)
    assert n_muat[0] == 0 and len([p for p in dibaca if p.startswith(pr.dir_teks)]) == 1, (n_muat, dibaca)
finally:
    P.muat_teks, P.baca_json = asli_muat, asli_baca
assert h2 == penuh() and h2[1] == h[1] + 1 and h2[2] == h[2] + 1, (h, h2, penuh())
ok("persen game: file yang tidak berubah tidak dibaca lagi, hasilnya sama dengan hitungan penuh")

# 2. baris pindah/bertambah di file bagian: hitungan penuh, bukan jumlah yang keliru
isi = P.baca_json(bagian[rel][0]); b = P._es_bagian(isi); hilang = b.pop()
P._tulis_bagian_teks(bagian[rel][0], isi)
assert P.hitung_status(pr) == penuh()
b.append(hilang); P._tulis_bagian_teks(bagian[rel][0], isi)
assert P.hitung_status(pr) == penuh()
ok("persen game: susunan baris berubah dihitung dari awal")

# 3. simpanan rusak atau dari versi lain tidak dipakai
f = P._file_layar(pr, "persen")
open(f, "w").write("{rusak"); assert P.hitung_status(pr) == penuh()
d = json.load(open(f)); d["tanda"] = "versi lama"; k = next(iter(d["per"])); d["per"][k][2] = 99999
json.dump(d, open(f, "w")); assert P.hitung_status(pr) == penuh()
ok("simpanan rusak / dari versi lain dihitung ulang")

# 4. Cek mutu: dari simpanan = hitungan baru; basi begitu teks, istilah, atau pengaturan pemeriksa berubah
bersih = lambda h: json.loads(json.dumps({k: v for k, v in h.items() if k not in ("basi", "waktu")}, ensure_ascii=False))
assert A.mutu_terakhir(g) is None
h1 = A.mutu_data(g)
asli_mk, n_mk = P.mutu_kelompok, [0]
P.mutu_kelompok = lambda *a, **k: (n_mk.__setitem__(0, n_mk[0] + 1), asli_mk(*a, **k))[1]
try:
    assert bersih(A.mutu_data(g)) == bersih(h1) and n_mk[0] == 0, "teks sama: hasil Cek mutu dari simpanan"
    t = A.mutu_terakhir(g); assert t["basi"] is False and bersih(t) == bersih(h1)
    data = P.muat_entries(pr); e = next(e for e in data["entries"] if e["translation"]); e["translation"] = "Maaf, saya tidak bisa menerjemahkan teks ini."
    P.simpan_teks(pr, data)
    assert A.mutu_terakhir(g)["basi"] is True
    h3 = A.mutu_data(g); assert n_mk[0] == 1 and A.mutu_terakhir(g)["basi"] is False
    shutil.rmtree(os.path.join(pr.kerja, "_layar"))
    assert bersih(A.mutu_data(g)) == bersih(h3) and n_mk[0] == 2, "tanpa simpanan harus sama persis"
    assert bersih(h3) != bersih(h1)
    lama = P.SET.get("cek_geser", True)
    P.SET["cek_geser"] = not lama; assert A.mutu_terakhir(g)["basi"] is True
    P.SET["cek_geser"] = lama; assert A.mutu_terakhir(g)["basi"] is False
finally:
    P.mutu_kelompok = asli_mk
ok("Cek mutu: hasil terakhir langsung tampil, dihitung lagi hanya bila ada yang berubah")

# 5. simpanan per kalimat: kunci berubah untuk setiap kolom yang memengaruhi pemeriksaan
dasar = {"original": "剣", "translation": "Pedang", "file": "data/Items.json", "path": "1.name", "kind": "nama"}
kun = {P.kunci_mutu({**dasar, **x}) for x in ({}, {"original": "盾"}, {"translation": "Perisai"}, {"kind": "dialog"}, {"lain": 1}, {"tanda": "kunci"},
                                              {"sumber": "manual"}, {"sumber": "mesin"}, {"maks_byte": 9}, {"path": "2.note"}, {"file": "a/Map1.json"})}
assert len(kun) == 11, len(kun)
memo = {P.kunci_mutu(dasar): (False, []), P.kunci_mutu({**dasar, "original": "x"}): (True, ["pendek"])}
P.memo_mutu_tulis(pr, "t", memo)
assert P.memo_mutu_baca(pr, "t") == memo and P.memo_mutu_baca(pr, "lain") == {}
ok("simpanan per kalimat: kunci lengkap, bolak-balik lewat disk utuh")

# 6. perapian terjemahan lama berjalan di latar dan tidak menimpa suntingan / berhenti saat ada jurnal
fr = P._file_rapi(pr)
if os.path.exists(fr): os.remove(fr)
jur = P.file_jurnal(pr); os.makedirs(os.path.dirname(jur), exist_ok=True); open(jur, "w").write("")
assert P.rapikan_lama_latar(pr) is None and not os.path.exists(fr); os.remove(jur)
assert P.rapikan_lama_latar(pr, boleh=lambda: False) is None and not os.path.exists(fr)
s = A.status(g)
for _ in range(200):
    if os.path.exists(fr): break
    time.sleep(0.02)
assert os.path.exists(fr) and A.status(g)["rapi_jalan"] is False
assert s["persen"] == A.status(g)["persen"]
ok("perapian terjemahan lama tidak menahan layar game, berhenti bila ada jurnal atau proses lain")

# game dihapus selagi dirapikan: folder kerjanya tidak dibuat lagi
asli_hp = P.hitung_penolakan
P.hitung_penolakan = lambda es: (shutil.rmtree(pr.kerja, ignore_errors=True), asli_hp(es))[1]
salin = os.path.join(R, "salin"); shutil.copytree(pr.kerja, salin); os.remove(fr)
assert P.rapikan_lama_latar(pr) is None
P.tulis_layar(pr, "persen", {"x": 1})
assert not os.path.exists(pr.kerja), "folder game yang dihapus muncul lagi"
P.hitung_penolakan = asli_hp
shutil.move(salin, pr.kerja)
ok("game yang dihapus selagi dirapikan tidak muncul lagi")

# 7. beberapa bacaan dalam satu panggilan; yang gagal tidak menggagalkan yang lain, yang mengubah ditolak
h = json.loads(A.panggil("banyak", json.dumps([[["pengaturan_ai", []], ["terhenti", ["/tidak/ada"]], ["info", ["argumen", "salah", 3]]]])))
assert h["ok"] and "gemini" in h["data" if "data" in h else "hasil"]["pengaturan_ai"], str(h)[:300]
assert "_galat" in h["data" if "data" in h else "hasil"]["info"]
assert not json.loads(A.panggil("banyak", json.dumps([[["proyek_hapus", []]]])))["ok"]
ok("bacaan gabungan untuk satu layar; panggilan yang mengubah data ditolak")

# 8. penyaring pola: dengan Rust, tanpa Rust, dan pola aslinya sama hasilnya, termasuk huruf yang lower()-nya menipu
pola = [p for n in dir(P) for p in [getattr(P, n)] if isinstance(p, P.PolaTersaring)] + [c[2] for c in P._CIRI_TOLAK]
KATA = ("Maaf, saya tidak bisa menerjemahkan teks ini.|I can't translate this content.|Konten ini melanggar kebijakan…|SKIP|「行くよ」|"
        "Aku sudah… lelah sekali.|i will not SKİP this line|ſorry, I cannot tranſlate|翻訳できません。|Sebagai model bahasa, saya|lewati baris ini|"
        "\u212aonten eksplisit|Nyonya itu tidak ada di sini|Это нарушает политику|번역할 수 없습니다|ΣΑΣ ς|a\ud800b tidak bisa").split("|")
r = random.Random(3); T = list(KATA)
for _ in range(1500):
    a, b = r.choice(KATA), r.choice(KATA); T.append(a[:r.randrange(len(a) + 1)] + r.choice(["", " ", "…", "\n"]) + b[r.randrange(len(b)):])
span = lambda m: m and m.span()
for rust in ((True, False) if P.inti_rust() else (False,)):
    P.SET["gunakan_rust_core"] = rust
    for p in pola:
        for t in T:
            assert span(p.search(t)) == span(p.pola.search(t)), (rust, p.pola.pattern[:60], t)
P.SET["gunakan_rust_core"] = True
assert P.teks_kecil("Aku sudah… lelah") == "aku sudah… lelah", "huruf biasa di samping … tidak boleh mematikan penyaring"
assert all(P.teks_kecil("…" + c) is None for c in "İıſ\u212a")
ok("penyaring pola penolakan sama dengan pola aslinya (%s)" % ("Rust & Python" if P.inti_rust() else "Python"))

# 9. semua bagian berbagi satu ruang nama: nama di simpanan_layar.py tidak boleh menimpa milik bagian lain (pernah: _sidik)
B = os.path.join(AKAR, "penerjemah_bagian")
nama = lambda f: set(re.findall(r"^(?:def|class) (\w+)|^(\w+) = ", open(os.path.join(B, f), encoding="utf-8").read(), re.M))
sini = nama("simpanan_layar.py")
tabrak = {(f, a or b) for f in os.listdir(B) if f.endswith(".py") and f != "simpanan_layar.py" for a, b in nama(f) & sini}
assert not tabrak, tabrak
ok("nama fungsi simpanan layar tidak bertabrakan dengan bagian lain")
print("LULUS tes_simpanan_layar")
