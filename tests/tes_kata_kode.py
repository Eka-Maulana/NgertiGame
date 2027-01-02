"""Uji kata_kode.py: teks yang dipakai kode game (pemisah kolom, nama kolom, string kode asli di game tambalan, perintah tombol Unity) tetap
asli, supaya game tidak berhenti di layar kosong sesudah Inject. Tanpa internet.
Pakai: python tests/tes_kata_kode.py <folder_kerja>"""
import contextlib
import io
import os
import random
import shutil
import struct
import sys
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.argv = sys.argv[:1]
import penerjemah as P
P.muat_pengaturan()
K = "\u201a"


def diam(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


def polos(t):                                               # pembaca tabel sederhana di dalam game: Split('\n') lalu Split(',')
    return [b.split(",") for b in t.strip("\n").split("\n")]


# 1. tabel yang memakai koma tiruan: terjemahan tidak memecah kolom, nama kolom tetap asli
kepala = "id,who,explain,favorite,chara,flag\n"
tabel = kepala + "".join(f"{i},Sara,Good morning{K} number {i}. Did you sleep well?,Flowers and sweets {i},Kind girl{K} a bit shy {i},0\n" for i in range(8))
br = P._csv_sel(tabel, ",")
kunci = P.csv_baris_kunci(br)
assert {s[2] for b in br for s in b if s[0] in kunci} == {"id", "who", "explain", "favorite", "chara", "flag"}
ambil = P.lepas_ambil(tabel, "db_chara.csv")
assert ambil and not {x[1] for x in ambil} & {"explain", "favorite", "chara"}, ambil[:5]
tl = {"explain": "menjelaskan", "favorite": "favorit", "chara": "karakter"}
daftar = []
for b in br:
    for s in b:
        o = s[2]
        t = tl.get(o) or (o.replace("Good morning" + K, "Selamat pagi,").replace("sleep well?", "tidur, kan?") if "morning" in o
                          else o.replace("girl" + K, "gadis,") if "girl" in o else None)
        if t:
            daftar.append(({"file": "a.bundle::1", "path": f"al/k/{s[0]}", "original": o, "translation": t}, t))
lap = P.Laporan()
baru, n = P.lepas_ganti(tabel, daftar, lap)
assert [len(b) for b in polos(baru)] == [6] * 9 and '"' not in baru, baru[:400]
assert baru.startswith(kepala) and n == 16 and len(lap.dilewati) == 3, (n, lap.dilewati)
assert f"Selamat pagi{K} number 3. Did you tidur{K} kan?" in baru
# tabel biasa (pembacanya mengenal tanda kutip): tetap cara CSV baku
biasa = 'id,text,note\n1,"Hello, you there. How are you?",aa\n2,Nothing at all happened today.,bb\n3,We should go back home now.,cc\n'
isi = P.lepas_ambil(biasa, "talk.csv")
baru, _ = P.lepas_ganti(biasa, [({"path": "al/" + p, "original": v}, "Ya, tentu saja, ayo.") for p, v, *_ in isi], P.Laporan())
assert baru.count('"Ya, tentu saja, ayo."') == 3 and K not in baru, baru
# kutip dalam Jerman bukan bukti koma tiruan
assert not P.koma_ditiru("1,Er sagte \u201aja\u2018 und ging.\n" * 5)
# baris berkoma yang tersimpan utuh
o = "1,1,,Aya & Niko chat event triggered,0,0,-1"
assert P.jaga_koma(o, "1,1,,Obrolan Aya, Niko terpicu,0,0,-1") == f"1,1,,Obrolan Aya{K} Niko terpicu,0,0,-1"
assert P.jaga_koma(o, "1,1,,Obrolan Aya,Niko terpicu,0,0,-1") == o
print("  ok: koma di terjemahan tidak memecah kolom tabel, nama kolom tetap asli, tabel biasa tidak berubah")

# 2. game tambalan: string kode asli tetap, kalimat hasil patch diterjemahkan
H = 0x100


def meta(lits):
    tbl, dat = b"", b""
    for t in lits:
        b = t.encode()
        tbl += struct.pack("<II", len(b), len(dat))
        dat += b
    h = struct.pack("<Ii", P.IL2CPP_MAGIC, 29) + struct.pack("<IIII", H, len(tbl), H + len(tbl), len(dat))
    return h + b"\0" * (H - len(h)) + tbl + dat


acak = random.Random(5)
kode = ["Map", "Open", "Close", "Character", "Clear", "ON", "OFF", "Graphics", "{0} has no subsystems!"]
latin = sorted(kode + [f"key_{i:03d}" for i in range(500)])
patch = ["Pet", "Craft", "Sleep", "Day  ", "Never mind"] + [f"I wonder what number {i} will do today." for i in range(60)]
acak.shuffle(patch)
jepang = sorted(f"朝の挨拶その{i:02d}" for i in range(20))


def proyek(nama, lits):
    pr = P.Proyek(os.path.join(R, nama))
    pr.engine = "UNITY"
    md = os.path.join(pr.folder, "assets", "bin", "Data", "Managed", "Metadata")
    os.makedirs(md)
    open(os.path.join(md, "global-metadata.dat"), "wb").write(meta(lits))
    pr.root = os.path.join(pr.folder, "assets")
    return pr, os.path.join(md, "global-metadata.dat")


lits = latin + patch[:40] + jepang + patch[40:]
pr, fm = proyek("Tambalan", lits)
es = diam(P.il2cpp_ekstrak, pr)
asl = {e["original"] for e in es}
assert not asl & set(kode) and {"Pet", "Craft", "Sleep"} <= asl, sorted(asl & set(kode))
# proyek lama: kata kode sudah telanjur diterjemahkan -> Inject memakai aslinya, spasi tepi dipulihkan
rel = es[0]["file"]
lama = [{"file": rel, "path": f"s/{i}", "original": t, "translation": {"Map": "Peta", "Open": "Buka", "Day  ": "hari", "Pet": "Peliharaan"}[t], "kind": "dialog"}
        for i, t in enumerate(lits) if t in ("Map", "Open", "Day  ", "Pet")]
lap = P.Laporan()
assert diam(P.il2cpp_inject, pr, lama, lap) == 1 and len(lap.dilewati) == 2, lap.dilewati
h = dict(P.il2cpp_literal_baca(open(fm, "rb").read())[1])
assert all(h[i] == {"Day  ": "hari  ", "Pet": "Peliharaan"}.get(t, t) for i, t in enumerate(lits))
# bisa dimatikan pengguna; game tanpa patch tidak terpengaruh
with open(P.file_aturan_unity(pr) if os.makedirs(pr.kerja, exist_ok=True) is None else "", "w") as f:
    f.write("ambil: kata_kode\n")
P.aturan_aman_ubah(pr)
assert "Map" in {e["original"] for e in diam(P.il2cpp_ekstrak, pr)}
pr2, _ = proyek("Biasa", sorted(latin + patch))
assert "Map" in {e["original"] for e in diam(P.il2cpp_ekstrak, pr2)}
campur = latin + patch
acak.shuffle(campur)
assert not P.literal_kode_asli(list(enumerate(campur)))
print("  ok: kata kode asli di game tambalan tidak diterjemahkan, kalimat patch tetap, game biasa tidak berubah")

# 3. aset mesin Unity
at = P.urai_aturan_unity("")
for kelas, path, t in (("InputActionAsset", 't/["m_ActionMaps", 0, "m_Bindings", 35, "m_Interactions"]', "Press"), ("TMP_SpriteAsset", "b/316", "Grinning face")):
    assert "pengaturan_engine" in (P.aturan_unity_tolak(at, {"file": "a::1", "path": path, "kelas": kelas, "original": t}) or ""), kelas
assert not P.aturan_unity_tolak(at, {"file": "a::1", "path": 't/["m_text"]', "kelas": "TextMeshProUGUI", "original": "Press"})
print("  ok: perintah tombol dan nama emoji tidak diterjemahkan, tombol di layar tetap")

# 4. pemulih: galat saat mulai dikenali, pesan GPU diabaikan, teks kode dikembalikan bertahap
LOG = ("01-02 21:51:44.1 1 2 E GED     : GED_ERROR_FAIL eErr = 0, -2\n"
       "01-02 21:51:49.157 1 2 E Unity   : NullReferenceException: Object reference not set to an instance of an object.\n"
       "01-02 21:51:49.157 1 2 E Unity   :   at GameController.OnEnable () [0x00000] in <0>:0 \n")
assert [x[0] for x in P.diagnosa_macet(LOG)] == ["unity_kunci"]
assert "GED" not in P.buang_derau_log(LOG) and "GameController" in P.buang_derau_log(LOG)
assert not P.diagnosa_macet("E Unity : NullReferenceException: x\nE Unity :   at UnityEngine.UI.Text.OnEnable () [0x0]\n")
pr3, _ = proyek("Macet", sorted(latin + patch))
es = [{"file": rel, "path": "s/1", "original": "Map", "translation": "Peta", "kind": "dialog"},
      {"file": rel, "path": "s/2", "original": "I wonder what you will do.", "translation": "Entah apa yang akan kamu lakukan.", "kind": "dialog"},
      {"file": "a.bundle::3", "path": "al/k/9", "original": "Let us go home.", "translation": "Ayo, pulang.", "kind": "dialog"}]
ubah = lambda: [e["original"] for e in es if e["translation"] == e["original"]]
for harap, lanjut in ((["Map"], True), (["Map", "I wonder what you will do."], True), (["Map", "I wonder what you will do."], False)):
    hs = {"tindakan": []}
    assert P.pulih_unity_mulai(pr3, es, hs) is lanjut and bool(hs["tindakan"]) is lanjut and ubah() == harap, (ubah(), hs)
assert P.aturan_aman(pr3)["koma_tabel"] is True
P.siapkan_koma(pr3, es)
t = "1,Let us go home.,0\n2,Nothing happened at all.,0\n3,We are all fine now.,0\n"
baru, _ = P.lepas_ganti(t, [({"path": "al/k/2", "original": "Let us go home."}, "Ayo, pulang.")], P.Laporan())
assert baru.startswith(f"1,Ayo{K} pulang.,0\n"), baru
P.siapkan_koma(pr2, [])
assert not P.koma_ditiru(t), "keadaan game sebelumnya tidak terbawa"
print("  ok: layar kosong saat mulai dikenali dari log, pesan GPU diabaikan, teks kode dikembalikan bertahap")
# 5. semua engine: daftar berpemisah yang dipecah kode game
pola = [getattr(P, k) for k in dir(P) if k.startswith("KODE_") and hasattr(getattr(P, k), "pattern")]
assert len(pola) >= 25
for o, t, harap in (("Sword,Shield,Potion", "Pedang, Perisai, Ramuan", "Pedang,Perisai,Ramuan"), ("Sword,Shield,Potion", "Pedang, Perisai, Ramuan, kecil", None),
                    ("Yes|No|Maybe", "Ya | Tidak | Mungkin", "Ya|Tidak|Mungkin"), ("Yes|No|Maybe", "Ya|Tidak|Mungkin|saja", None),
                    ("Attack;Defend;Run away", "Serang; Bertahan; Kabur", "Serang;Bertahan;Kabur"),
                    ("It costs 1,000,000 gold", "Harganya 1.000.000 emas", "Harganya 1.000.000 emas"),
                    ("Well,that is it,right?", "Yah, begitulah, ya, kan?", "Yah, begitulah, ya, kan?"),
                    ("Hi, Sara, good morning", "Hai Sara, pagi", "Hai Sara, pagi"), ("Save | Load", "Simpan | Muat", "Simpan | Muat")):
    for pl in pola:
        assert P.terjemahan_valid({"file": "x", "path": "y", "original": o, "translation": t, "kind": "dialog"}, pl, P.Laporan()) == harap, (o, t)
print(f"  ok: daftar berpemisah tetap utuh di {len(pola)} pola engine, kalimat biasa tidak disentuh")
# 6. katalog Addressables biner: CRC bundle yang diubah dimatikan walau rekaman tidak rata 4 byte / ukuran & namanya lain
import random, struct, zlib
acak6 = random.Random(6)


def ufs(isi):                                               # UnityFS paling sederhana: satu blok tanpa kompresi
    info = (b"\0" * 16 + struct.pack(">I", 1) + struct.pack(">IIH", len(isi), len(isi), 0) + struct.pack(">I", 1)
            + struct.pack(">qqI", 0, len(isi), 4) + b"CAB-x\0")
    kep = b"UnityFS\0" + struct.pack(">I", 6) + b"5.x.x\0" + b"2022.3.1f1\0"
    return kep + struct.pack(">qIII", len(kep) + 20 + len(info) + len(isi), len(info), len(info), 0x40) + info + isi


g = os.path.join(R, "Katalog", "aa"); plat = os.path.join(g, "Android"); os.makedirs(plat)
nm = [f"{i:x}" * 32 for i in range(1, 5)]                   # 0: cocok, 1: tidak rata, 2: ukuran & nama lain, 3: tidak diubah
isi = [acak6.randbytes(3000 + 7 * i) for i in range(4)]
for n_, d_ in zip(nm, isi):
    open(os.path.join(plat, n_ + ".bundle"), "wb").write(ufs(d_))
crc, uk = [zlib.crc32(d_) for d_ in isi], [len(ufs(d_)) for d_ in isi]
buf, rek = bytearray(b"ADDR" + b"\0" * 60), []
for i in range(4):
    p = len(buf); buf += struct.pack("<I", 32) + ("f" * 32 if i == 2 else nm[i]).encode()
    while len(buf) % 4 != (1 if i == 1 else 0):
        buf += b"\0"
    rek.append(len(buf)); buf += acak6.randbytes(16) + struct.pack("<4I", p, crc[i], uk[i] + (999 if i == 2 else 0), 4)
    buf += b"\0" * (-len(buf) % 4)
kat6 = os.path.join(g, "catalog.bin"); open(kat6, "wb").write(buf)
pk = P.Proyek(os.path.join(R, "Katalog")); pk.root = pk.folder
bd = [os.path.join(plat, n_ + ".bundle") for n_ in nm]
for i in range(3):
    pk.cadangkan(bd[i]); open(bd[i], "wb").write(ufs(isi[i] + b"baru"))
assert P.ufs_crc_aliran(pk._dest(bd[2])) == crc[2]
aneh = os.path.join(plat, "aneh.bundle"); open(aneh, "wb").write(b"bukan bundle"); pk.cadangkan(aneh); open(aneh, "ab").write(b"!")
diam(P.unity_matikan_crc, pk, True)
h = open(kat6, "rb").read()
harap = bytearray(buf)
for r in rek:
    harap[r + 20:r + 24] = b"\0" * 4
assert h == bytes(harap), "hanya angka crc yang berubah"
# angka dari pesan Unity: pertama dimatikan di katalog, bila masih ditolak bundle itu memakai file asli
asing = bytearray(buf); asing[rek[3] + 16:rek[3] + 28] = struct.pack("<3I", 2 ** 31 - 1, 0xCAFEF00D, 7)   # susunan tak dikenal
os.remove(pk._dest(kat6)); open(kat6, "wb").write(asing)
pk.cadangkan(bd[3]); open(bd[3], "wb").write(ufs(isi[3] + b"baru"))
log = f"E Unity : CRC Mismatch. Provided cafef00d, calculated 1a2b3c4d from data. Will not load AssetBundle '{nm[3]}.bundle'\n"
diam(P.unity_matikan_crc, pk, True)
assert struct.unpack_from("<I", open(kat6, "rb").read(), rek[3] + 20)[0] == 0xCAFEF00D
open(kat6, "wb").write(asing)
hs = {"tindakan": []}
assert P._pulih_crc_unity(pk, log, hs) and P.aturan_aman(pk)["crc_katalog"] == {nm[3] + ".bundle": 0xCAFEF00D}, hs
assert not P.aturan_aman(pk).get("file_asli")
diam(P.unity_matikan_crc, pk, True)
assert struct.unpack_from("<I", open(kat6, "rb").read(), rek[3] + 20)[0] == 0
assert P._pulih_crc_unity(pk, log, hs) and P.aturan_aman(pk)["file_asli"] == [f"aa/Android/{nm[3]}.bundle"], hs
assert not P._pulih_crc_unity(pk, "CRC check failed", hs)
# ukuran kecil kebetulan sama dengan angka di tabel huruf font: tidak boleh diganti
f = os.path.join(pk.root, "data.json"); open(f, "w").write('{"glyph": 5061, "besar": 73400320}')
diam(P.unity_sesuaikan_ukuran, pk, None, {}, [("a.bundle", 5061, 5190)])
assert open(f).read() == '{"glyph": 5061, "besar": 73400320}'
diam(P.unity_sesuaikan_ukuran, pk, None, {}, [("a.bundle", 5061, 5190), ("b.bundle", 73400320, 73400999)])
assert open(f).read() == '{"glyph": 5061, "besar": 73400999}'
print("  ok: sidik jari semua bundle yang diubah dimatikan di katalog, angka kecil di tabel font tidak tersentuh")
print("LULUS tes_kata_kode")
