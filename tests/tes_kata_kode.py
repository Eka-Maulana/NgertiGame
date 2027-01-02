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
import tempfile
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
# 7. tabel skrip: pilihan di kolom argumen dan kalimat yang diawali tanda kutip ikut terambil utuh
def skrip(k, kepala=True):
    """k = koma di dalam kalimat ("\u201a" bila pembaca tabelnya tidak mengenal sel berkutip)."""
    br = ["cmd,name,text,bg,se,jump"] if kepala else []
    br += ["talk,Mia,Hey%s good morning!,,," % k, "talk,,I looked out of the window%s half asleep.,,," % k, "bg,,,room_day,,",
           "talk,Mia,What should we do today?,,,", "talk,,And what is your reason for coming here?,,,",
           "select,To see new places,I want to meet people,I want to eat good food,,", "talk,Ken,Let me think about it%s okay?,,," % k,
           "select,Yes,No,,,", "talk,,\"Of course%s to eat.\" ...There. Honestly%s that may work better.,,," % (k, k),
           "jump,,,,,After the trip", "label,,,,,After the trip", "talk,Mia,\"See you later.\",,,", "se,,,,door_open,",
           "talk,Ken,Alright%s let's go home now.,,," % k, "bg,,,room_night,,", "talk,,The day was over before I knew it.,,,"]
    return "\n".join(br) + "\n"


for kepala in (True, False):
    t7 = skrip(P.KOMA_TIRU, kepala)
    a7 = {v: (p, j) for p, v, j, _ in P._lepas_csv(t7, ",")}
    for v in ("To see new places", "I want to meet people", "I want to eat good food", "Yes", "No"):
        assert a7.get(v, ("", ""))[1] == "pilihan", (kepala, v, a7)
    q7 = f'"Of course{P.KOMA_TIRU} to eat." ...There. Honestly{P.KOMA_TIRU} that may work better.'
    assert a7[q7][1] == "dialog" and "See you later." in a7
    assert not set(a7) & {"After the trip", "Mia", "Ken", "room_day", "door_open", "talk", "select"}, a7
    isi7 = [({"path": P.LEPAS + p, "original": v}, tl) for v, (p, _) in a7.items() for tl in [
        {"To see new places": "Melihat tempat baru, jauh", "I want to eat good food": "Aku ingin makan enak", "Yes": "Ya", "No": "Tidak",
         q7: '"Tentu, untuk makan." ...Nah. Jujur, itu lebih baik.'}.get(v)] if tl]
    lap7 = P.Laporan(); baru7, n7 = P.lepas_ganti(t7, isi7, lap7)
    assert n7 == 5 and not lap7.dilewati, lap7.dilewati
    assert [b.count(",") for b in baru7.split("\n")] == [b.count(",") for b in t7.split("\n")], baru7
    assert f'talk,,"Tentu{P.KOMA_TIRU} untuk makan." ...Nah. Jujur{P.KOMA_TIRU} itu lebih baik.,,,' in baru7, baru7
    assert f"select,Melihat tempat baru{P.KOMA_TIRU} jauh,I want to meet people,Aku ingin makan enak,,\n" in baru7 and "select,Ya,Tidak,,,\n" in baru7
    for cmd in ("sel", "3", "選択肢", "", "EventBranch"):                 # nama perintah apa pun: kalimat pilihan tetap terambil
        ada7 = {v for _, v, _, _ in P._lepas_csv(t7.replace("select,", cmd + ","), ",")}
        assert {"To see new places", "I want to meet people", "I want to eat good food"} <= ada7, (cmd, kepala, ada7)
        assert not ada7 & {"Mia", "Ken", "room_day", "After the trip"}, (cmd, ada7)
t7b = skrip(P.KOMA_TIRU) + "".join(f"pick,Go to the old harbor {c},Stay here and wait for {c},,,\npick,Yes,No,,,\ntalk,Mia,Then we should leave before {c}.,,,\n" for c in "ABCD")
ada7 = [v for _, v, j, _ in P._lepas_csv(t7b, ",") if j == "pilihan"]
assert ada7.count("Yes") == 5 and ada7.count("No") == 5 and "Mia" not in ada7, ada7
# sel berkutip yang sah (koma, baris baru, kutip ganda) tetap dibaca seperti biasa
b7 = P._csv_sel('a,"x, ""y""",c\n1,"baris\nbaru",3\n', ",")
assert [[s_[2] for s_ in b] for b in b7] == [["a", 'x, "y"', "c"], ["1", "baris\nbaru", "3"]] and b7[0][1][3]
assert [s_[2] for s_ in P._csv_sel('1,"Ya, tentu" katanya,2', ",")[0]] == ["1", '"Ya, tentu" katanya', "2"]
# tabel data biasa: nama pembicara, kode, dan kolom memo tidak ikut
db7 = "id,name,desc,icon,memo\n" + "".join(f"{i},Item {c},A very useful thing for the long trip number {c}.,ic_{i},Ask the team about this one later.\n" for i, c in enumerate("ABCDEF"))
assert all("Ask the team" not in v and not v.startswith("ic_") for _, v, _, _ in P._lepas_csv(db7, ","))
print("  ok: pilihan di kolom argumen dan kalimat berawalan kutip terambil utuh dan terpasang tanpa menggeser kolom")
# 8. tabel skrip & tabel data acak: pilihan, nomor baris, kolom kosong di ujung dibuang, perintah panggung, kolom "id"
r8 = random.Random(8)
KAL = [f"{a} {b} {c}." for a in ("I saw", "They need", "We lost") for b in ("the old harbor", "a strange letter", "my red umbrella") for c in ("last night", "before dinner", "near the station")]
for no8 in range(60):
    cmd, cp = r8.choice(["talk", "msg", ""]), r8.choice(["select", "ChoiceStart", "sel", "pick", "選択"])
    buang, nomor, kep = r8.random() < .5, r8.random() < .5, r8.random() < .5
    br8, harus, larang8 = ["cmd,name,text,a1,a2"] if kep else [], [], {"Mia", "Ken", "Left", "Right", "Smile", "Town", "Forest", "Fade"}
    for _ in range(50):
        z, k = r8.random(), r8.sample(KAL, 3)
        if z < .6:
            x = [cmd, r8.choice(["Mia", "Ken"]), k[0], "", ""]; harus.append(k[0])
        elif z < .75:
            x = [cp] + k + [""]; harus += k
        elif z < .87:
            x = ["show", r8.choice(["Mia", "Ken"]), r8.choice(["Left", "Right"]), "Smile", ""]
        else:
            x = ["bg", r8.choice(["Town", "Forest"]), "Fade", "", ""]
        br8.append(",".join(x))
    br8 = [b.rstrip(",") if buang else b for b in br8]
    if nomor:
        br8 = [("id" if kep and i == 0 else f"L{i:03d}") + "," + b for i, b in enumerate(br8)]
    ada8 = [x[1] for x in P.ta_ambil("\n".join(br8), "talk.csv")[1]]
    assert sorted(ada8) == sorted(harus), (no8, cmd, cp, buang, nomor, kep, set(ada8) ^ set(harus), larang8 & set(ada8))
db8 = "\n".join(["id,type,name,explain,icon"] + [f"{i},{'key' if i % 3 == 0 else 'weapon'},Blue Lamp {i},{'' if i % 3 == 0 else KAL[i % 27]},ic_{i}" for i in range(30)])
ada8 = [x[1] for x in P.ta_ambil(db8, "db.csv")[1]]
assert sum(v.startswith("Blue Lamp") for v in ada8) == 30 and len(ada8) == 50, ada8     # "id" = nomor, bukan kolom bahasa Indonesia
assert P.ta_ambil("key,ja,en,id\na,こんにちは,Hello there,\nb,さようなら,See you later,\n", "l.csv")[0].startswith("TextAsset tabel [")
print("  ok: 60 tabel skrip acak terambil utuh tanpa nama/perintah panggung, tabel berkolom id tidak hilang")
# 9. pilihan satu kata: dikenali dari kosakata, pasangan ya/tidak, tabel lain di game yang sama, atau penilai AI
def tabel9(*baris, nama="Mia"):
    b9 = []
    for i, k in enumerate(KAL[:12]):
        b9.append(f"msg,{nama},{k},,")
        b9.append(baris[i % len(baris)])
    return "\n".join(b9) + "\n"


def pil9(t):
    return {v for _, v, j, _ in P.ta_ambil(t, "a.csv")[1] if j == "pilihan"}


assert pil9(tabel9("q,Leave,Wait,,", "q,Yes,No,,")) == {"Leave", "Wait", "Yes", "No"}
assert pil9(tabel9("3,話す,逃げる,,", "3,周りを見る,帰る,,")) == {"話す", "逃げる", "周りを見る", "帰る"}
assert pil9(tabel9("12,是,不是,,", "12,离开,等待,,")) == {"是", "不是", "离开", "等待"}
assert pil9(tabel9("q,Who knows,Go home,,", "q,I will tell you everything about it.,Leave,,")) >= {"Who knows", "Go home", "Leave"}   # jawaban pendek di samping yang panjang
for jebak in (("mv,Left,Fast,,", "mv,Right,Slow,,"), ("pose,Ken,Sleep,,", "pose,Mia,Run,,"), ("swap,Mia,Old Man,,", "swap,Old Man,Mia,,"),
              ("tr,フェード,黒,,", "tr,ワイプ,白,,"), ("fx,Rain,Start,,", "fx,Snow,Stop,,")):
    assert {v for _, v, _, _ in P.ta_ambil(tabel9(*jebak), "a.csv")[1]} == set(KAL[:12]), jebak
ragu9 = tabel9("q,Snooze,Tea,,", "q,Coffee,Rooftop,,")
assert not pil9(ragu9) and {c for _, _, c in P.CSV_CATATAN["ragu"]} == {"q"}
calon9 = [dict(e, grup="g") for e in P.entri_ragu("a::1")]
assert {e["ai_contoh"] for e in calon9} == {"Snooze | Tea", "Coffee | Rooftop"} and all(P.kunci_ai(e) == "TabelSkrip:q" for e in calon9)
assert not P.entri_ragu("a::1", [e["path"] for e in calon9])                         # sel yang sudah terambil tidak masuk dua kali
dasar9 = [P.entri("a::1", p, v, j) for p, v, j, _ in P.ta_ambil(ragu9, "a.csv")[1]]
P.ta_ambil(tabel9("q,Leave,Wait,,", "q,Yes,No,,"), "b.csv")
p9 = [x for x in P.ta_ambil(tabel9("q,Leave,Wait,,", "q,Yes,No,,"), "b.csv")[1]]
lain9 = [P.tandai_perintah(P.entri("b::1", p, v, j), p[len(P.LEPAS):]) for p, v, j, _ in p9]
semua9, sisa9 = P.pilihan_antar_tabel(dasar9 + lain9, [dict(e) for e in calon9])
a9 = [e for e in semua9 if e["file"] == "a::1"]
assert not sisa9 and {"Snooze", "Tea", "Coffee", "Rooftop"} <= {e["original"] for e in a9} and not any("ai_contoh" in e for e in a9)
assert [int(e["path"].split("/")[-1]) for e in a9] == sorted(int(e["path"].split("/")[-1]) for e in a9), "urutan baris harus tetap"
assert P.pilihan_antar_tabel(dasar9, [dict(e) for e in calon9])[1]                 # tanpa bukti: tidak diambil diam-diam
lap9 = P.Laporan(); baru9, n9 = P.lepas_ganti(ragu9, [(e, "Kopi") for e in a9 if e["original"] == "Coffee"], lap9)
assert n9 == 6 and baru9.count("q,Kopi,Rooftop,,") == 6 and not lap9.dilewati
# penilai AI (ditiru): jawaban pemain diambil, argumen perintah tidak
class Pr9:
    nama, folder, kerja = "tes9", "tes9", tempfile.mkdtemp()
P.ta_ambil(tabel9("fx,Rain,Crowd,,", "fx,Snow,Thunder,,"), "c.csv")
fx9 = P.entri_ragu("c::1")
asli9, lihat9 = P.nilai_kelompok_ai, []
P.nilai_kelompok_ai = lambda kel, *a, **k: (lihat9.extend(kel), ({x[0]: ("kalimat" if x[0].endswith(":q") else "teknis", 95, "m") for x in kel}, {"m"}))[1]
try:
    h9 = P.ai_pilah(Pr9, list(dasar9), [dict(e) for e in calon9] + fx9)
finally:
    P.nilai_kelompok_ai = asli9
assert fx9 and {"Snooze", "Tea"} <= {e["original"] for e in h9} and not {"Rain", "Crowd", "Snow"} & {e["original"] for e in h9}
assert any("Snooze | Tea" in x[2] for x in lihat9) and not any("ai_pilah" in e or "ai_contoh" in e for e in h9)
# skrip tanpa kolom perintah, ujung baris dipotong
t9 = "\n".join(f",,{k}" if i % 3 else f",,{k},{KAL[(i + 7) % 27]}" for i, k in enumerate(KAL)) + "\n"
ada9 = {v for _, v, _, _ in P.ta_ambil(t9, "a.csv")[1]}
assert set(KAL) <= ada9, set(KAL) - ada9
print("  ok: pilihan satu kata dikenali tanpa mengambil argumen panggung; yang tidak pasti dicocokkan antar tabel atau dinilai AI")
print("LULUS tes_kata_kode")
