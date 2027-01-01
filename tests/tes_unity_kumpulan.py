"""Uji teks Unity: (1) objek MonoBehaviour berisi satu kalimat tidak lagi jadi satu file bagian per objek, melainkan
dikumpulkan ke file 'Kumpulan'; proyek lama dipindah otomatis beserta tanda editor, pilihan Inject, dan cakupan Uji main.
(2) baris Korea (dan aksara non-Latin lain) dihitung huruf: tidak lagi disalin apa adanya dan diulang di Terjemahkan.
Pakai: python tests/tes_unity_kumpulan.py <folder_kerja>"""
import os, sys, json, shutil
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def obj(bundle, pid, n, tl=""):
    return [{"file": f"bin/Data/{bundle}::{pid}", "path": f't/["m_Text", {i}]', "original": f"Line {pid}-{i} is here",
             "translation": tl, "kind": "dialog", "grup": f"Dialog{pid} ({bundle})"} for i in range(n)]


# 1) pengelompokan deterministik: 700 objek x 1 baris di satu aset + 1 objek besar di aset lain -> sedikit file,
#    objek besar tidak dipecah, objek dari aset berbeda tidak digabung
es = []
for k in range(700):
    es += obj("level1", k, 1)
es += obj("besar", 9999, 450)
P.kelompokkan_unity(es, "UNITY")
rels = {P.bagian_untuk(e, "UNITY")[0] for e in es}
assert len(rels) == 4, rels                                   # 300 + 300 + 100 + 450 (objek besar utuh)
besar = {P.bagian_untuk(e, "UNITY")[0] for e in es if "besar" in e["file"]}
assert len(besar) == 1, besar
assert all(r.startswith("dialog/bin_Data_level1_Kumpulan_") for r in rels if r not in besar), rels
assert besar == {"dialog/bin_Data_besar_Kumpulan_001.json"}, besar
assert P.kelompokkan_unity(es, "UNITY") == 0, "hasil sama bila dihitung ulang"
assert P.kelompokkan_unity(es, "GODOT") == 0 and all("kel" in e for e in es)
print("  ok: objek Unity dikumpulkan, objek besar tidak dipecah")

# 2) proyek lama: satu file per objek -> dipindah sekali, tanda & pilihan ikut
pr = P.Proyek(os.path.join(R, "GameUnity"))
pr.engine = "UNITY"
es = []
for k in range(12):
    es += obj("aa", k, 1, tl=f"Baris {k}" if k < 6 else "")
for e in es:
    e.pop("kel", None)
P.simpan_teks(pr, {"engine": "GODOT", "varian": "", "entries": es})     # tata letak lama: dialog/<objek>.json
lama = sorted(os.listdir(os.path.join(pr.dir_teks, "dialog")))
assert len(lama) == 12, lama
ind = json.load(open(pr.file_indeks, encoding="utf-8"))
ind["engine"] = "UNITY"
json.dump(ind, open(pr.file_indeks, "w", encoding="utf-8"))
rel_lama = ["dialog/" + f for f in lama]
tanda = {r: {"s": 1000 + i} for i, r in enumerate(rel_lama[:6])}           # 6 dari 12 selesai diperiksa
tanda[rel_lama[7]] = {"e": 5000}
json.dump(tanda, open(os.path.join(pr.kerja, "tanda_editor.json"), "w"))
json.dump({"aktif": [rel_lama[0], "menu.json"]}, open(os.path.join(pr.kerja, "status_inject.json"), "w"))
os.makedirs(os.path.dirname(P.file_cakupan(pr)), exist_ok=True)
json.dump({rel_lama[1]: ["x|1"], rel_lama[2]: ["x|2"]}, open(P.file_cakupan(pr), "w"))

data = P.muat_teks(pr)
baru = sorted(os.listdir(os.path.join(pr.dir_teks, "dialog")))
assert baru == ["bin_Data_aa_Kumpulan_001.json"], baru
rb = "dialog/bin_Data_aa_Kumpulan_001.json"
d = json.load(open(os.path.join(pr.dir_teks, "dialog", baru[0]), encoding="utf-8"))
assert d["jumlah"] == 12 and d["selesai"] == 6 and len(d["grup"]) == 12, (d["jumlah"], d["selesai"], len(d["grup"]))
assert d["bagian"] == "Dialog - bin/Data/aa Kumpulan 001"
t = json.load(open(os.path.join(pr.kerja, "tanda_editor.json")))
assert rb in t and "s" not in t[rb] and t[rb]["e"] == 5000, t       # belum semua selesai -> tidak ditandai selesai
assert not any(r in t for r in rel_lama), t
st = json.load(open(os.path.join(pr.kerja, "status_inject.json")))
assert st["aktif"] == sorted(["menu.json", rb]), st
cak = json.load(open(P.file_cakupan(pr)))
assert cak == {rb: ["x|1", "x|2"]}, cak
assert sum(1 for e in data["entries"] if e["translation"]) == 6
assert P.muat_teks(pr) and sorted(os.listdir(os.path.join(pr.dir_teks, "dialog"))) == baru   # tidak dipindah dua kali
print("  ok: proyek lama dipindah, terjemahan/tanda/pilihan Inject/cakupan ikut")

P.SET["bahasa_sumber"] = "otomatis"

# 3) aksara non-Latin: baris Korea dihitung huruf, diulang, dideteksi Korea
ko = "안녕하세요, 오늘은 날씨가 좋네요."
assert P.HURUF.search(ko) and P.AKSARA_LAIN.search(ko)
assert P.deteksi_bahasa_teks(ko) == "Korea"
assert P.deteksi_bahasa_teks("你们这是在说什么？") == "Mandarin"
assert P.deteksi_bahasa_teks("今日はいい天気ですね") == "Jepang"
assert P.deteksi_bahasa_teks("時間") == "Jepang"
assert P.deteksi_bahasa_teks("Привет, как дела?") == "Rusia"
assert P.deteksi_bahasa_teks("Γεια σου, τι κάνεις;") == "lain"
e = {"file": "bin/Data/x::1", "path": "t/0", "original": ko, "translation": ko, "kind": "dialog"}
assert P.perlu_ulang(e, P.KODE_UNITY), "baris Korea yang masih sama dengan asli harus diterjemahkan ulang"
assert P.sisa_jp(ko, "Halo, 오늘", P.KODE_UNITY) and not P.sisa_jp(ko, "Halo, cuacanya bagus.", P.KODE_UNITY)
P.SET["saring_bahasa"] = False
assert not P.adalah_bahasa_lain(ko, "Jepang"), "tanpa saring: baris Korea di game Jepang tetap diterjemahkan"
P.SET["saring_bahasa"] = True
assert P.adalah_bahasa_lain(ko, "Jepang"), "dengan saring: baris Korea di game Jepang dibiarkan (bahasa lain)"
assert not P.adalah_bahasa_lain(ko, "Korea")
P.SET["saring_bahasa"] = False
ents = [{"original": ko + str(i), "kind": "dialog"} for i in range(10)]
assert P.deteksi_bahasa(ents) == "Korea"
# baris tanpa huruf (mis. '……！') yang disalin apa adanya dihitung selesai, bukan 'sama dengan asli'
assert P.selesai_baris({"original": "……！", "translation": "……！"})
assert not P.selesai_baris({"original": "Hello there friend", "translation": "Hello there friend"})
print("  ok: huruf Korea/Mandarin/Kiril dikenali; baris tanpa huruf dihitung selesai")
# 4) nama tipe .NET dan teks bawaan Unity -> dilewati (terjemahan keliru lama dikembalikan ke asli);
#    kalimat sungguhan tetap diterjemahkan
for t in ("UnityEngine.Object, UnityEngine", "System.String, mscorlib", "MyGame.DialogData, Assembly-CSharp",
          "TMPro.TextMeshProUGUI, Unity.TextMeshPro", "UnityEngine.Object", "New Text", "Enter text..."):
    assert P.alasan_kode({"original": t, "kind": "dialog"}, "UNITY", P.KODE_UNITY) == "tipe", t
for t in ("Take care on your way home, both of you.", "System error, please restart", "St.Louis, Missouri", "Unity"):
    assert P.alasan_kode({"original": t, "kind": "dialog"}, "UNITY", P.KODE_UNITY) is None, t
assert P.alasan_kode({"original": "New Text", "kind": "dialog"}, "RENPY", None) is None, "khusus Unity"

# 5) baris yang 2x disalin AI apa adanya tidak dikirim lagi tiap Terjemahkan (kuota habis untuk itu-itu saja)
P.SET["analisis_awal"] = "mati"; P.SET["bahasa_sumber"] = "Inggris"
kirim = []
def tiruan(p, sistem=None, **kw):
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"
    out = []
    for b in p.split("TERJEMAHKAN:\n", 1)[1].splitlines():
        if "|" in b:
            i, t = b.split("|", 1); kirim.append(t)
            out.append(i + "|" + (t if "Stubborn" in t else "ID " + t))
    return "\n".join(out), "tiruan", "OK"
P.panggil_ai = tiruan
g = os.path.join(R, "G2"); os.makedirs(g)
pr = P.Proyek(g); pr.engine = "UNITY"
es = [P.entri("bin/Data/level1::6289", "b/388", "UnityEngine.Object, UnityEngine", "dialog"),
      P.entri("bin/Data/x::1", "b/144", "New Text", "dialog"),
      P.entri("bin/Data/x::2", "b/8", "Stubborn line that the model keeps copying", "dialog"),
      P.entri("bin/Data/level4::414", "b/144", "Take care on your way home, both of you.\nI'm looking forward to it.", "dialog")]
es[0]["translation"], es[1]["translation"] = "UnityEngine.Objek, UnityEngine", "Teks Baru"
P.simpan_teks(pr, {"engine": "UNITY", "varian": "", "entries": es})
import io, contextlib
jml = []
for _ in range(3):
    kirim.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        P.terjemah(pr)
    jml.append(len(kirim))
assert jml[-1] == 0, jml
d = P.muat_teks(pr)["entries"]
assert d[0]["translation"] == d[0]["original"] and d[0]["dilewati"] and d[0]["tl_sebelum_kode"].startswith("UnityEngine.Objek")
assert d[1]["translation"] == "New Text" and d[1]["alasan_kode"] == "tipe"
assert d[2].get("salin_ai") == 2 and d[2]["translation"] == d[2]["original"]
assert d[3]["translation"].startswith("ID Take care")
print("  ok: nama tipe .NET & 'New Text' dilewati; baris yang terus disalin AI tidak menguras kuota")
# 6) proteksi dua lapis sintaks Unity
#    lapis 1: nama tipe di tengah kalimat disembunyikan dari AI seperti tag
m, daftar = P.lindungi("Drag the UnityEngine.UI.Text here, then press {0}.", P.KODE_UNITY)
assert "UnityEngine" not in m and len(daftar) == 2, (m, daftar)
#    lapis 2: saat Inject, baris sintaks yang terjemahannya berubah tidak disuntik; nama tipe di kalimat harus utuh
class _Src:
    def __init__(self, pr): self.daftar = []
P.unitypy, P.UnitySumber = (lambda: None), _Src
lap = P.Laporan()
es = [dict(P.entri("bin/Data/a::1", "b/8", "UnityEngine.Object, UnityEngine", "dialog"), translation="UnityEngine.Objek, UnityEngine"),
      dict(P.entri("bin/Data/a::1", "b/40", "New Text", "dialog"), translation="Teks Baru"),
      dict(P.entri("bin/Data/a::2", "b/8", "Use UnityEngine.UI.Text here.", "dialog"), translation="Pakai UnityEngine.UI.Teks di sini."),
      dict(P.entri("bin/Data/a::3", "b/8", "See you tomorrow.", "dialog"), translation="Sampai besok.")]
assert P.rapikan_kode_aset(es, "UNITY", P.KODE_UNITY) == 2           # lapis 1 (Ekstrak/Terjemahkan) menandai kode
assert es[0]["translation"] == es[0]["original"] and es[0]["tl_sebelum_kode"].startswith("UnityEngine.Objek")
for e in es[:2]:
    e["translation"] = e.pop("tl_sebelum_kode")                       # terjemahan keliru yang terlanjur ada
es2, n = P.jaga_sintaks(es, "UNITY", P.KODE_UNITY, lap)
assert n == 2 and es[0]["translation"].startswith("UnityEngine.Objek"), "data proyek tidak diubah, hanya salinan"
P.unity_inject(pr, es2, lap)
alasan = {f + "|" + p_: a for f, p_, a in lap.dilewati}
assert alasan["bin/Data/a::1|b/8"].startswith("sintaks/kode game"), alasan
assert alasan["bin/Data/a::1|b/40"].startswith("sintaks/kode game"), alasan
assert alasan["bin/Data/a::2|b/8"] == ("kode/tag game berbeda dari asli (nama tipe hilang: UnityEngine.UI.Text; "
                                          "nama tipe berlebih: UnityEngine.UI.Teks)"), alasan
assert alasan["bin/Data/a::3|b/8"] == "file aset tidak ada lagi", alasan      # kalimat biasa lolos pengaman
# engine lain yang teksnya dari biner/bercampur kode ikut dijaga; dialog tidak tersentuh; engine per kotak pesan tidak diubah
g = [dict(P.entri("scenes/a.tscn", "n/1", "player_name_label", "dialog"), translation="label_nama_pemain"),
     dict(P.entri("scenes/a.tscn", "n/2", "Good morning, everyone.", "dialog"), translation="Selamat pagi, semuanya.")]
g2, n = P.jaga_sintaks(g, "GODOT", P.KODE_GODOT, P.Laporan())
assert n == 1 and g2[0]["translation"] == "player_name_label" and g2[1]["translation"] == "Selamat pagi, semuanya."
g2, n = P.jaga_sintaks(g, "RENPY", P.KODE_RENPY, P.Laporan())
assert n == 0 and g2[0]["translation"] == "label_nama_pemain"
assert "BGI" in P.SINTAKS_DIJAGA and "GAMEMAKER" in P.SINTAKS_DIJAGA and not (P.SINTAKS_DIJAGA & P.MESIN_SUDAH_PER_PESAN)
print("  ok: proteksi dua lapis sintaks Unity (disembunyikan dari AI, dicek ulang saat Inject)")
# 7) MonoBehaviour biner: verifikasi setelah simpan membandingkan byte, bukan pindai ulang. Pindai ulang bisa membaca
#    bilangan di depan string sebagai string (mis. 8) sehingga terjemahan yang tertulis benar tampak hilang, dan dulu
#    satu objek seperti itu membatalkan SEMUA terjemahan di file aset yang sama (laporan: 0 entri tersuntik).
import struct
def us(t):
    b = t.encode("utf-8"); return struct.pack("<I", len(b)) + b + b"\0" * ((4 - len(b) % 4) % 4)
raw = b"\0" * 28 + us("Obj") + struct.pack("<I", 8) + us("日本語のテキストです")
P._INTI["cek"], P._INTI["obj"] = True, None                 # pakai pemindai Python (sama dengan inti Rust)
ada = {o: (u, t) for o, u, t in P.unity_pindai_biner(raw)}
o = [k for k, v in ada.items() if v[1] == "日本語のテキストです"][0]
baru = P.unity_ganti_biner(raw, {o: (ada[o][0], "Ini teks.")})
assert baru[o:o + 4] == struct.pack("<I", 9) and baru[o + 4:o + 13] == b"Ini teks."
# (sejak string berbyte kendali ditolak, contoh ini terbaca benar; verifikasi tetap membandingkan byte)
assert "Ini teks." in [t for _, _, t in P.unity_pindai_biner(baru, saring=False)]
class Obj:
    def __init__(s, pid, data): s.path_id, s.data = pid, data
    def get_raw_data(s): return s.data
class Env:
    def __init__(s, objs): s.objects = objs
assert P._verifikasi_unity(Env([Obj(1, baru)]), {("", 1): ("raw", baru)}) == {}
g = P._verifikasi_unity(Env([Obj(1, raw)]), {("", 1): ("raw", baru), ("", 2): ("raw", baru)})
assert set(g) == {("", 1), ("", 2)} and "tidak sama" in g[("", 1)] and "hilang" in g[("", 2)], g
print("  ok: MonoBehaviour biner diverifikasi per objek dengan perbandingan byte")
# 8) IL2CPP: kalimat di string literal global-metadata.dat diambil dan disuntik (data baru di ujung file)
def meta_buat(lits, versi=29):
    tbl, dat = b"", b""
    for t in lits:
        b = t.encode(); tbl += struct.pack("<II", len(b), len(dat)); dat += b
    lain = b"Assembly-CSharp\0MainMenu\0" * 3
    H = 0x100; o_t = H; o_d = o_t + len(tbl); o_l = o_d + len(dat); o_l += (-o_l) % 4
    h = struct.pack("<Ii", P.IL2CPP_MAGIC, versi) + struct.pack("<IIIIII", o_t, len(tbl), o_d, len(dat), o_l, len(lain))
    blob = h + b"\0" * (H - len(h)) + tbl + dat
    return blob + b"\0" * (o_l - len(blob)) + lain, o_l, lain
lits = ["MainMenu", "Start Game", "こんにちは、世界！", "Assets/Prefabs/Player.prefab", "{0} HP", "Are you sure you want to quit?",
        "UnityEngine.Object", "SELECT * FROM save", "PlayerPrefsKey"]
pr = P.Proyek(os.path.join(R, "GameIl2cpp")); pr.engine = "UNITY"
md = os.path.join(pr.folder, "assets", "bin", "Data", "Managed", "Metadata")
os.makedirs(md)
blob, o_lain, lain = meta_buat(lits)
open(os.path.join(md, "global-metadata.dat"), "wb").write(blob)
pr.root = os.path.join(pr.folder, "assets")
es = P.il2cpp_ekstrak(pr)
assert sorted(e["original"] for e in es) == sorted(["Start Game", "こんにちは、世界！", "Are you sure you want to quit?"]), [e["original"] for e in es]
assert all(e["file"] == "bin/Data/Managed/Metadata/global-metadata.dat::lit" and e["grup"] == P.IL2CPP_GRUP for e in es)
tl = {"Start Game": "Mulai Permainan Baru Sekarang", "こんにちは、世界！": "Halo, dunia!", "Are you sure you want to quit?": "Yakin mau keluar?"}
for e in es:
    e["translation"] = tl[e["original"]]
lap = P.Laporan()
assert P.il2cpp_inject(pr, es, lap) == 1 and lap.dipakai == 3 and not lap.dilewati, lap.dilewati
baru = open(os.path.join(md, "global-metadata.dat"), "rb").read()
v, hasil = P.il2cpp_literal_baca(baru)
d = dict(hasil)
assert [d[i] for i in range(len(lits))] == [tl.get(t, t) for t in lits], d
o_l2, n_l2 = struct.unpack_from("<II", baru, 24)
assert baru[o_l2:o_l2 + n_l2] == lain and o_l2 == o_lain, "bagian metadata lain tidak boleh bergeser"
assert os.path.exists(pr._dest(os.path.join(md, "global-metadata.dat"))), "asli dicadangkan"
# inject ulang memakai salinan asli (bukan hasil inject sebelumnya)
es[0]["translation"] = "Lagi"
lap = P.Laporan()
assert P.il2cpp_inject(pr, es, lap) == 1 and lap.dipakai == 3
# metadata terenkripsi: tidak diambil, tidak dirusak
open(os.path.join(md, "global-metadata.dat"), "wb").write(b"\x12\x34" * 300)
P.shutil.rmtree(pr.asli, ignore_errors=True)
assert P.il2cpp_ekstrak(pr) == []
print("  ok: IL2CPP: kalimat di global-metadata.dat diambil & disuntik, bagian lain tidak bergeser, terenkripsi dilewati")
# 9) baris yang sudah diterjemahkan harus ikut di-inject: (a) Kumpulan tidak bergeser saat jumlah baris berubah,
#    sehingga pilihan bagian Inject tetap mencakupnya; (b) baris di bagian yang tidak dipilih dilaporkan;
#    (c) objek yang tidak ditemukan dicatat; (d) inject_dilewati.txt lama tidak tertinggal.
es = []
for k in range(6):
    es += obj("st", k, 100)
P.kelompokkan_unity(es, "UNITY")
awal = {e["file"]: e["kel"] for e in es}
es = [e for e in es if not (e["file"].endswith("::0") and e["path"].endswith(" 5]"))]    # objek pertama berkurang 1 baris
es += obj("st", 50, 120)                                                                 # objek baru
P.kelompokkan_unity(es, "UNITY")
assert all(e["kel"] == awal[e["file"]] for e in es if e["file"] in awal), "Kumpulan bergeser"
baru = {e["kel"] for e in es if e["file"].endswith("::50")}
assert len(baru) == 1 and baru.isdisjoint(awal.values()), baru
lit = [{"file": "bin/Data/il2cpp::lit", "path": "s/1", "original": "Hello there friend", "kind": "dialog", "translation": ""}]
P.kelompokkan_unity(lit, "UNITY")
assert "kel" not in lit[0] and "Kumpulan" not in P.bagian_untuk(lit[0], "UNITY")[0]

pr9 = P.Proyek(os.path.join(R, "GameUnity9"))
pr9.engine, pr9.kemasan, pr9.root = "UNITY", None, pr9.folder
es = obj("cc", 1, 3, tl="Satu") + obj("cc", 2, 3, tl="Dua")
P.kelompokkan_unity(es, "UNITY")
for e in es:
    e["id"] = e["file"] + "|" + e["path"]
es[3]["kel"] = es[4]["kel"] = es[5]["kel"] = "bin/Data/cc Kumpulan 099"
P.simpan_teks(pr9, {"entries": es})
aktif = [P.bagian_untuk(es[0], "UNITY")[0]]
P.tulis_status_inject(pr9, {"aktif": aktif})
open(os.path.join(pr9.kerja, "inject_dilewati.txt"), "w").write("sisa laporan lama")
dipanggil = []
P.reset_ke_asli = lambda pr: 0
P.ringkas_qa_sebelum_inject = lambda pr: None
P.verifikasi_inject = lambda pr: []
P.simpan_titik_pulih = lambda pr, a: None
asli_unity = P.unity_inject
P.unity_inject = lambda pr, entries, lap: dipanggil.append([e["file"] for e in entries]) or 1
import io, contextlib
buf = io.StringIO()
try:
    with contextlib.redirect_stdout(buf):
        P.aksi_inject(pr9)
finally:
    P.unity_inject = asli_unity
out = buf.getvalue()
assert dipanggil and all(f.endswith("::1") for f in dipanggil[0]), dipanggil
assert "3 baris yang sudah diterjemahkan TIDAK di-inject" in out and "Kumpulan 099" in out.replace("_", " "), out
assert pr9.hasil_inject["tidak_aktif"] == 3
assert not os.path.exists(os.path.join(pr9.kerja, "inject_dilewati.txt")), "laporan lama tertinggal"
print("  ok: Kumpulan tidak bergeser, baris di bagian tak terpilih dilaporkan, laporan Inject lama dihapus")
# 10) satu sumber saringan + aturan_unity.txt + Kumpulan per wadah
#  a) 'bukan kode' dari editor tidak pernah ditolak lagi saat Inject; Inject Unity tidak menyaring ulang dengan regex
lap = P.Laporan()
bk = [dict(P.entri("bin/Data/a::5", "b/8", "UnityEngine.Object, UnityEngine", "dialog"), translation="Objek Unity", bukan_kode=True),
      dict(P.entri("bin/Data/a::5", "b/40", "player_hp_max", "dialog"), translation="hp_maks_pemain")]
assert P.rapikan_kode_aset(bk, "UNITY", P.KODE_UNITY) == 1 and not bk[0].get("dilewati") and bk[1]["kode_aset"]
bk[1]["translation"] = "hp_maks_pemain"                                   # terlanjur diterjemahkan
bk.append(dict(P.entri("bin/Data/a::5", "b/80", "next_scene_id", "dialog"), translation="id_adegan"))   # belum ditandai
out, n = P.jaga_sintaks(bk, "UNITY", P.KODE_UNITY, lap)
assert n == 1 and out[0]["translation"] == "Objek Unity" and out[2]["translation"] == "id_adegan", (n, out)
assert [a for _, p_, a in lap.dilewati] == ["sintaks/kode game: teks asli dipakai"] and lap.dilewati[0][1] == "b/40"
assert P.terjemahan_valid(dict(P.entri("x::1", "b/1", "Drag UnityEngine.UI.Text, then {0}.", "dialog"),
                               translation="Seret UnityEngine. UI.Text, lalu {0}."), P.KODE_UNITY, lap) == \
    "Seret UnityEngine.UI.Text, lalu {0}.", "spasi di nama tipe dipulihkan"
assert P.terjemahan_valid(dict(P.entri("x::1", "b/2", "Press {0} to <b>start</b>", "dialog"),
                               translation="Tekan untuk mulai"), P.KODE_UNITY, lap) is None
assert "placeholder hilang: {0}" in lap.dilewati[-1][2] and "tag hilang: <b>, </b>" in lap.dilewati[-1][2], lap.dilewati[-1]

#  b) aturan_unity.txt: ignore_field/ignore_asset/allow_field/ignore_text saat Ekstrak dan Inject
class _Tipe:
    def __init__(s, n): s.name = n
class _MB:
    def __init__(s, pid, tree, wadah=None): s.path_id, s.tree, s.type, s.container = pid, tree, _Tipe("MonoBehaviour"), wadah
    def read_typetree(s): return s.tree
class _Env:
    def __init__(s, objs): s.objects = objs
envs = {"L": _Env([_MB(1, {"m_Name": "Bab1", "lines": [{"speakerId": "勇者たち", "text": "Hello there, traveler."}],
                         "memo": "Remember the old bridge."}, "assets/dialog/bab1.asset"),
                   _MB(2, {"m_Name": "Bab2", "lines": [{"text": "The bridge is gone now."}, {"text": "NOTE: placeholder line for testing."}]},
                       "assets/dialog/bab2.asset")]),
        "C": _Env([_MB(3, {"m_Name": "GameConfig", "text": "Difficulty settings for the game."})])}
class _SrcE:
    def __init__(s, pr): s.daftar = [("bin/Data/level1", ["L"]), ("bin/Data/config_data", ["C"])]
    def bagian_bersih(s, b): return b
lama = (P.UnitySumber, P._gabung, P._env_dari)
P.UnitySumber, P._gabung, P._env_dari = _SrcE, (lambda b: b[0]), (lambda d: envs[d])
pa = P.Proyek(os.path.join(R, "GameAturan"))
pa.engine, pa.root, pa.kemasan = "UNITY", pa.folder, None
os.makedirs(pa.folder, exist_ok=True)
try:
    tanpa = P.unity_ekstrak(pa)
    assert os.path.exists(P.file_aturan_unity(pa)), "templat dibuat"
    assert P.baca_aturan_unity(pa)["ignore_asset"] == [], "templat hanya berisi contoh dalam komentar"
    asli_t = {e["original"] for e in tanpa}
    assert {"勇者たち", "Difficulty settings for the game.", "Hello there, traveler.", "NOTE: placeholder line for testing."} <= asli_t
    assert "Remember the old bridge." not in asli_t
    with open(P.file_aturan_unity(pa), "a", encoding="utf-8") as f:
        f.write("ignore_asset: *config*\nignore_field: speakerId\nallow_field: memo\nignore_text: ^NOTE:\nsalah ketik\n")
    assert P.periksa_aturan_unity(open(P.file_aturan_unity(pa), encoding="utf-8").read()) == (4, ["salah ketik"])
    dengan = P.unity_ekstrak(pa)
finally:
    P.UnitySumber, P._gabung, P._env_dari = lama
asli_d = {e["original"] for e in dengan}
assert asli_d == {"Hello there, traveler.", "Remember the old bridge.", "The bridge is gone now."}, asli_d
assert {e.get("wadah") for e in dengan} == {"assets/dialog/bab1.asset", "assets/dialog/bab2.asset"}
#    Inject: entri dari ekstrak lama yang kini ditolak aturan dicatat dengan alasan, teks asli dipakai
for e in tanpa:
    e["translation"] = "TL " + e["original"]
lap = P.Laporan()
P.unitypy, P.UnitySumber = (lambda: None), _Src
P.unity_inject(pa, tanpa, lap)
alasan = {a.split(" (")[1].split(")")[0] for _, _, a in lap.dilewati if a.startswith("diblokir aturan_unity.txt")}
assert alasan == {"ignore_asset: *config*", "ignore_field: speakerid", "ignore_text: ^NOTE:"}, lap.dilewati

#  c) objek dari wadah berbeda tidak digabung ke Kumpulan yang sama; format Kumpulan lama disusun ulang per wadah
P.kelompokkan_unity(dengan, "UNITY")
kel = {e["wadah"]: e["kel"] for e in dengan}
assert len(set(kel.values())) == 2 and kel["assets/dialog/bab1.asset"] == "bin/Data/bab1 Kumpulan 001", kel
for e in dengan:
    e["kel"] = "bin/Data/Kumpulan 001"                                    # proyek dari 1.3.6e
assert P.kelompokkan_unity(dengan, "UNITY") == len(dengan)
assert {e["kel"] for e in dengan} == {"bin/Data/bab1 Kumpulan 001", "bin/Data/bab2 Kumpulan 001"}
print("  ok: bukan_kode tidak ditolak, Inject hanya cek tag; aturan_unity.txt di Ekstrak & Inject; Kumpulan per wadah")
print("LULUS")
