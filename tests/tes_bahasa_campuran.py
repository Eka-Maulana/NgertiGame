"""Simulasi game campuran: bahasa lain tidak boleh ikut tercampur di bahasa asal yang dipilih, di semua tahap (Ambil teks,
editor, Terjemahkan, mesin, Cek mutu, QC, Poles), dan kalimat bahasa asal tidak boleh ikut terbuang.
Tanpa internet: AI tiruan. Pakai: python tests/tes_bahasa_campuran.py <folder_kerja>"""
import contextlib, io, os, random, re, shutil, sys
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
LOG = os.environ["PENERJEMAH_TES_LOG"] = os.path.join(R, "prompt.txt")
T = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(T), T]
import penerjemah as P
from korpus_bahasa import KALIMAT
P.muat_pengaturan()
SUMBER = P.BAHASA_SUMBER
TANPA = re.compile(r"(?!x)x")


def ok(t):
    print("  ok:", t)


def atur(b, tujuan=None):
    P.SET["bahasa_sumber"], P.SET["saring_bahasa"] = b, True
    P.SET["bahasa_tujuan"] = tujuan or ("Inggris" if b == "Indonesia" else "Indonesia")


# 1) kalimat sendirian (tanpa melihat tetangga): 7 bahasa asal x 13 bahasa
total = lolos = 0
for b in SUMBER:
    atur(b)
    buang = [x for x in KALIMAT[b] if P.jelas_bukan_sumber(x, b)]
    assert not buang, (b, "kalimat asal terbuang", buang)
    for l, v in KALIMAT.items():
        if l != b:
            total += len(v)
            lolos += sum(1 for x in v if not P.jelas_bukan_sumber(x, b))
assert lolos / total < 0.035, (lolos, total)
ok(f"kalimat sendirian: 0 kalimat asal terbuang, {lolos} dari {total} kalimat bahasa lain masih meragukan")


# 2) game campuran: blok dialog bahasa asal berselang-seling dengan blok bahasa lain; yang meragukan ikut tetangganya
def naskah(b, seed, n=1500):
    r, es, label = random.Random(seed), [], []
    lain = [x for x in KALIMAT if x != b]
    while len(es) < n:
        bhs = b if r.random() < 0.55 else r.choice(lain)
        for _ in range(r.choice((6, 12, 20))):
            i = len(es)
            es.append({"file": f"s{i // 300}.ks", "path": str(i), "kind": "dialog", "original": r.choice(KALIMAT[bhs]), "translation": ""})
            label.append(bhs)
    return es, label


for b in SUMBER:
    atur(b)
    es, label = naskah(b, 7)
    peta = P.peta_bahasa_lain(es, TANPA, b)
    buang = [es[i]["original"] for i, l in enumerate(label) if l == b and i in peta]
    bocor = [(l, es[i]["original"]) for i, l in enumerate(label) if l != b and i not in peta]
    nl = sum(1 for l in label if l != b)
    # kata yang ditulis persis sama di dua bahasa (Menu, Auto, 勝利) di pinggir blok boleh tersisa
    assert len(buang) <= 0.004 * len(label), (b, buang)
    assert len(bocor) <= 0.035 * nl, (b, len(bocor), nl, bocor[:20])
ok("game campuran 7 bahasa asal: baris meragukan ikut bahasa tetangganya")

# 3) satu kata bahasa lain di tengah dialog bahasa asal tetap diterjemahkan
atur("Inggris")
es = [{"file": "a", "path": str(i), "kind": "dialog", "original": o, "translation": ""} for i, o in enumerate(
    ["Good morning, the weather is nice today.", "Wait, I'm not finished talking yet.", "Who are you?", "Bonjour", "Hurry up, Minji!",
     "You obtained a sword.", "I met Señor Lopez at the café."])]
assert not P.peta_bahasa_lain(es, TANPA)
atur("Jepang")
es = [{"file": "a", "path": str(i), "kind": "dialog", "original": o, "translation": ""} for i, o in enumerate(
    ["早上好，今天天气真不错。", "你好", "我们走吧。", "勝利！", "谢谢你", "怎么办", "おはよう。", "待って！", "全滅", "うん。", "行くぞ！"])]
assert P.peta_bahasa_lain(es, TANPA) == {0, 1, 2, 3, 4, 5}, P.peta_bahasa_lain(es, TANPA)
es[3]["bukan_lain"] = True
assert 3 not in P.peta_bahasa_lain(es, TANPA), "pilihan pengguna di editor menang"
ok("konteks dua arah: kata serapan tetap bahasa asal, 勝利 di tengah dialog Mandarin = Mandarin, pilihan pengguna menang")

# 4) satu game dijalankan dari Ambil teks sampai Poles
atur("Jepang")
g = os.path.join(R, "Campur"); os.makedirs(os.path.join(g, "scenario"))
open(os.path.join(g, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
JP = [x for x in KALIMAT["Jepang"] if P.KANA.search(x)]
LAIN = [x for x in KALIMAT["Mandarin"] if len(x) > 3] + KALIMAT["Korea"][:8]
baris = JP + LAIN + JP[::-1]
open(os.path.join(g, "scenario", "a.ks"), "wb").write(b"\xff\xfe" + "\r\n".join(x + "[p]" for x in baris).encode("utf-16-le"))
bisu = lambda: contextlib.redirect_stdout(io.StringIO())
pr = P.siapkan_game(g)
with bisu():
    assert P.aksi_ekstrak(pr)
bersih = lambda e: e["original"].replace("[p]", "").strip()
es = P.muat_entries(pr)["entries"]
asing = {x for x in LAIN}
ada = [e for e in es if bersih(e) in asing]
assert len(ada) >= 30, len(ada)
assert all(e.get("lain") and e["translation"] == e["original"] for e in ada), [bersih(e) for e in ada if not e.get("lain")]
assert not any(e.get("lain") for e in es if bersih(e) in set(JP)), [bersih(e) for e in es if e.get("lain") and bersih(e) in set(JP)]
ok("Ambil teks: baris bahasa lain langsung terpisah (Bahasa lain), baris bahasa asal utuh")

with bisu():
    P.terjemah(pr)
kirim = open(LOG, encoding="utf-8").read()
kirim_baris = {m.group(1).replace("{0}", "").strip() for m in re.finditer(r"^\d+\|(.*)$", kirim, re.M)}
assert not kirim_baris & asing, kirim_baris & asing
es = P.muat_entries(pr)["entries"]
assert all(e["translation"] == e["original"] for e in es if bersih(e) in asing)
jadi = [e for e in es if bersih(e) in set(JP) and e["translation"].strip()]
assert len(jadi) >= 0.9 * sum(1 for e in es if bersih(e) in set(JP)), "kalimat bahasa asal tetap diterjemahkan"
ok("Terjemahkan: tidak satu pun baris bahasa lain dikirim ke AI")

# hasil lama (sebelum saringan ini): baris bahasa lain terlanjur diterjemahkan -> tidak dibaca QC/Poles/Cek mutu
data = P.muat_entries(pr); es = data["entries"]
for e in es:
    if bersih(e) in asing:
        e.pop("lain", None); e["translation"], e["sumber"] = "Terjemahan lama yang salah tempat.[p]", "ai"
P.simpan_teks(pr, data)
es = P.muat_entries(pr)["entries"]
lama = [e for e in es if bersih(e) in asing]
P.ingat_lain(es, P.pola_engine(pr))
assert not any(P.baris_dicek(e) for e in lama), "QC"
assert not any(P.baris_dipoles(e, False) for e in lama), "Poles"
tanda = [i["asli"] if "asli" in i else i for k in P.mutu_kelompok(pr)["kelompok"] for i in k["item"]] if isinstance(P.mutu_kelompok(pr), dict) and "kelompok" in P.mutu_kelompok(pr) else []
assert not any(str(x).replace("[p]", "").strip() in asing for x in tanda), tanda
lama[0]["sumber"] = "manual"
assert not P.baris_bukan_sumber(lama[0]), "terjemahan buatan pengguna tetap diperiksa"
lama[0]["sumber"] = "ai"; lama[1]["bukan_lain"] = True
assert P.baris_dicek(lama[1]), "baris yang ditandai 'bukan bahasa lain' tetap diperiksa"
with bisu():
    P.terjemah(pr)
es = P.muat_entries(pr)["entries"]
assert all(e["translation"] == e["original"] and e.get("lain") for e in es if bersih(e) in asing), "kembali ke asli"
ok("QC, Poles, dan Cek mutu melewati baris bahasa lain; Terjemahkan mengembalikannya ke asli")

# 5) bahasa asal diganti di Pengaturan: editor menyesuaikan tanpa Ambil teks ulang
atur("Mandarin")
with bisu():
    n = P.rapikan_tanda_lain(pr)
es = P.muat_entries(pr)["entries"]
zh = {x for x in KALIMAT["Mandarin"]}
assert n and all(not e.get("lain") and not e["translation"] for e in es if bersih(e) in zh and bersih(e) in asing)
with bisu():
    assert P.rapikan_tanda_lain(pr) == 0, "kedua kalinya tidak ada yang berubah"
ok("ganti bahasa asal: tanda disesuaikan saat editor dibuka")
print("LULUS tes_bahasa_campuran")
