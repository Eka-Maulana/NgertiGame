"""Uji aturan mutu terjemahan: sapaan Jepang, kata ganti per pasangan tokoh, onomatope, dan isi prompt AI
(panggil_ai diganti tiruan, tidak memakai kuota). Pakai: python tests/tes_mutu.py <folder_sampel>"""
import os, sys, re, io, json, contextlib
R = os.path.abspath(sys.argv[1])
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
P.SET["analisis_awal"] = "mati"

# 1. sapaan
assert "-chan" in P.aturan_nama_kini() and "WAJIB dipertahankan" in P.aturan_nama_kini()
P.SET["pertahankan_sapaan"] = False
assert "Kak" in P.aturan_nama_kini() and "@@" not in P.aturan_nama_kini()
P.SET["pertahankan_sapaan"] = True
P.SET["aturan_nama"] = "bebas"
assert "-chan" in P.aturan_nama_kini()
P.SET["aturan_nama"] = "romaji"

# 2. kata ganti per pasangan
es = [{"file": "a", "pembicara": "Taro", "original": "x", "translation": "Halo."},
      {"file": "a", "pembicara": "Sakura", "original": "x", "translation": "Aku tahu kamu datang."},
      {"file": "a", "pembicara": "Taro", "original": "x", "translation": "y"},
      {"file": "a", "pembicara": "Sakura", "original": "x", "translation": "Aku juga, kamu kan teman."},
      {"file": "a", "pembicara": "Guru", "original": "x", "translation": "z"},
      {"file": "a", "pembicara": "Sakura", "original": "x", "translation": "Saya minta maaf, Anda benar."},
      {"file": "a", "pembicara": "Sakura", "original": "x", "translation": ""}]
assert P.lawan_bicara(es, 1) == "Taro" and P.lawan_bicara(es, 5) == "Guru"
g = P.GayaGanti(es)
assert g.ringkas("Sakura", "Taro") == "aku/kamu", g.hit
assert g.ringkas("Sakura", "Guru") is None          # baru 1 kali: belum dianggap pola
g.tambah(5, "Saya rasa Anda lelah.")
assert g.ringkas("Sakura", "Guru") == "saya/Anda"
assert g.baris_prompt([6]) == ["Sakura -> Guru: saya/Anda"], g.baris_prompt([6])

# 3. onomatope (hiragana & katakana)
k = P.muat_onomatope()
o = dict(P.onomatope_relevan("胸がどきどきする。ドキッとした", k))
assert o.get("ドキドキ") == "deg-degan" and "ドキッ" in o, o

# 4. prompt nyata lewat panggil_ai tiruan
prompt = []
def tiruan(p, sistem=None, **kw):
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"            # glosarium / analisis
    prompt.append((p, sistem))
    isi = p.split("TERJEMAHKAN:\n", 1)[1]
    out = []
    for b in isi.splitlines():
        i, t = b.split("|", 1)
        out.append(i + "|" + re.sub(r"[^\x00-\x7f{}<>]+", "aku bilang ke kamu ", t).strip())
    return "\n".join(out), "tiruan", "OK"
P.panggil_ai = tiruan
diuji = 0
for nama in sorted(os.listdir(R)):
    d = os.path.join(R, nama)
    if not os.path.isdir(d) or nama.startswith("_"):
        continue
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            pr = P.siapkan_game(d)
            if not P.ada_teks(pr) and not P.aksi_ekstrak(pr):
                continue
            data = P.muat_entries(pr)
            if not any(e.get("pembicara") for e in data["entries"]):
                continue
            for e in data["entries"]:
                e["translation"] = ""
            P.simpan_teks(pr, data)
            P.terjemah(pr)
        except SystemExit:
            continue
    if prompt:
        diuji += 1
        break
assert prompt, "tidak ada game sampel berpembicara"
p, s = prompt[0]
assert "Sakura-chan" in s and "@@" not in s, s[:400]
assert "PEMBICARA" in p, p[:600]
print("Contoh prompt (%s):\n%s" % (nama, p[:700]))

# 5. bahasa tujuan Inggris: game yang sama sudah berbahasa Indonesia -> ditolak; game baru -> instruksi Inggris
assert os.path.exists(os.path.join(pr.kerja, "bahasa_tujuan.txt"))
P.SET["bahasa_tujuan"] = "Inggris"
assert P.tujuan_en() and "-chan" in P.aturan_nama_kini() and "MUST be kept" in P.aturan_nama_kini()
assert P.file_kamus_global().endswith("kamus_global_en.json")
assert P.salah_bahasa("Aku tidak tahu apa yang terjadi di sini.") and not P.salah_bahasa("I don't know what is going on here.")
n_awal = len(prompt)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.terjemah(pr)
assert len(prompt) == n_awal and "sudah diterjemahkan ke bahasa Indonesia" in buf.getvalue(), buf.getvalue()[-400:]
data = P.muat_entries(pr)
for e in data["entries"]:
    e["translation"] = ""
P.simpan_teks(pr, data)
def tiruan_en(p, sistem=None, **kw):
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"
    prompt.append((p, sistem))
    isi = p.split("TERJEMAHKAN:\n", 1)[1]
    return "\n".join(b.split("|", 1)[0] + "|" + re.sub(r"[^\x00-\x7f{}<>]+", "I told you ", b.split("|", 1)[1]).strip()
                     for b in isi.splitlines()), "tiruan", "OK"
P.panggil_ai = tiruan_en
with contextlib.redirect_stdout(io.StringIO()):
    P.terjemah(pr)
p, s = prompt[-1]
assert "natural, fluent English" in s and "Sakura-chan" in s and "ke bahasa Indonesia" not in s, s[:500]
assert "ONOMATOPE (padanan Indonesia" not in p
data = P.muat_entries(pr)
assert any("I told you" in e["translation"] for e in data["entries"])
assert open(os.path.join(pr.kerja, "bahasa_tujuan.txt")).read().strip() == "Inggris"
e = {"original": "おはよう、みんな元気？", "translation": "Selamat pagi, apa kamu sudah makan di sini?", "kind": "dialog"}
assert "inggris" in P.cek_mutu(e, [], P.pola_engine(pr)), P.cek_mutu(e, [], P.pola_engine(pr))
P.SET["bahasa_tujuan"] = "Indonesia"
# 6. gerbang validasi batch: balasan rusak beruntun -> berhenti (fail-fast) + titik aman; mode ketat berurutan
def kosongkan():
    data = P.muat_entries(pr)
    contoh = next(e for e in data["entries"] if e.get("kind", "dialog") == "dialog" and e["original"].strip())
    while len(data["entries"]) < 24:
        e2 = dict(contoh, original=f"これはテスト文{len(data['entries'])}番です。", path=contoh.get("path", "") + f"/x{len(data['entries'])}")
        e2.pop("id", None)
        data["entries"].append(e2)
    for e in data["entries"]:
        e["translation"] = ""
    P.simpan_teks(pr, data)
    data = P.muat_entries(pr)
    return sum(1 for e in data["entries"] if e["original"].strip())
panggil = []
def rusak(p, sistem=None, **kw):
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"
    panggil.append(p)
    return "maaf|aku tidak bisa\nini|bukan format", "tiruan", "OK"
lama_set = {k: P.SET.get(k) for k in ("maks_baris_batch", "pekerja", "gerbang_batch", "gerbang_gagal_beruntun")}
P.SET.update({"maks_baris_batch": 2, "pekerja": 1, "gerbang_batch": "longgar", "gerbang_gagal_beruntun": 3})
n_baris = kosongkan()
P.panggil_ai = rusak
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.terjemah(pr)
assert len(panggil) == 3 and n_baris > 8, (len(panggil), n_baris, buf.getvalue()[-1500:])
assert "Gerbang batch" in buf.getvalue() and os.path.exists(os.path.join(pr.kerja, "gerbang_batch.json"))
# mode ketat: batch 1 lolos, batch 2 rusak -> batch 3 dst. tidak dikirim
panggil.clear()
def separuh(p, sistem=None, **kw):
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"
    panggil.append(p)
    if len(panggil) == 1:
        isi = p.split("TERJEMAHKAN:\n", 1)[1]
        return "\n".join(b.split("|", 1)[0] + "|" + re.sub(r"[^\x00-\x7f{}<>]+", "kata ", b.split("|", 1)[1]).strip()
                         for b in isi.splitlines() if "|" in b), "tiruan", "OK"
    return "maaf|tidak\nx|y", "tiruan", "OK"
P.SET["gerbang_batch"] = "ketat"
kosongkan()
P.panggil_ai = separuh
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.terjemah(pr)
data = P.muat_entries(pr)
jadi = sum(1 for e in data["entries"] if "kata" in e["translation"])
assert jadi >= 1 and "Gerbang batch" in buf.getvalue() and "Batch berikutnya ditahan" in buf.getvalue(), buf.getvalue()[-800:]
titik = json.load(open(os.path.join(pr.kerja, "gerbang_batch.json")))
assert titik["mode"] == "ketat" and titik["batch_lolos"] == 1, titik
# mode ketat lebih cepat: batch pertama diuji sendirian, setelah lolos sisanya paralel (maks PEKERJA_KETAT)
import threading, time as _t
jejak = {"aktif": 0, "puncak": 0, "puncak_uji": 0, "n": 0}
kunci_j = threading.Lock()
def baik(p, sistem=None, **kw):
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"
    with kunci_j:
        jejak["n"] += 1
        pertama = jejak["n"] == 1
        jejak["aktif"] += 1
        jejak["puncak"] = max(jejak["puncak"], jejak["aktif"])
    _t.sleep(0.15)
    with kunci_j:
        if pertama:
            jejak["puncak_uji"] = jejak["puncak"]
        jejak["aktif"] -= 1
    isi = p.split("TERJEMAHKAN:\n", 1)[1]
    return "\n".join(b.split("|", 1)[0] + "|" + re.sub(r"[^\x00-\x7f{}<>]+", "kata ", b.split("|", 1)[1]).strip()
                     for b in isi.splitlines() if "|" in b), "tiruan", "OK"
P.SET.update({"gerbang_batch": "ketat", "pekerja": 6})
kosongkan()
P.panggil_ai = baik
with contextlib.redirect_stdout(io.StringIO()):
    P.terjemah(pr)
assert jejak["puncak_uji"] == 1, "batch uji jalan sendirian"
assert 2 <= jejak["puncak"] <= P.PEKERJA_KETAT, jejak
data = P.muat_entries(pr)
assert all("kata" in e["translation"] for e in data["entries"] if e["original"].strip() and e.get("kind", "dialog") == "dialog"
           and not e.get("dilewati")), "semua baris tetap diterjemahkan"
# batch uji gagal -> tidak ada batch lain yang dikirim walau pekerja banyak
panggil.clear()
def rusak2(p, sistem=None, **kw):
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"
    panggil.append(p)
    return "maaf|tidak\nx|y", "tiruan", "OK"
kosongkan()
P.panggil_ai = rusak2
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.terjemah(pr)
assert "Batch berikutnya ditahan" in buf.getvalue()
n_uji = len(panggil)
assert n_uji <= 3, n_uji                            # batch uji + pengulangan tertargetnya saja
P.SET.update(lama_set)
print("gerbang batch: longgar berhenti setelah 3 balasan rusak; ketat menahan batch berikutnya, uji dulu lalu paralel")
# 7. Cek mutu: semua kode peringatan punya judul (dulu tag_timpang/kode_rusak/sjis membuat ruang Cek mutu gagal)
assert set(P.LABEL_MUTU) <= set(P.JUDUL_MUTU), set(P.LABEL_MUTU) - set(P.JUDUL_MUTU)
data = P.muat_entries(pr)
es = [e for e in data["entries"] if e["original"].strip()]
es[0]["original"], es[0]["translation"] = "<b>強い</b>", "<b>kuat"
es[1]["original"], es[1]["translation"] = "\\C[2]赤\\C[0]", "\\ C[2]merah\\C[0]"
P.simpan_teks(pr, data)
with contextlib.redirect_stdout(io.StringIO()):
    h = P.mutu_kelompok(pr, maks=80)
kode = {g["kode"]: g for g in h["kelompok"]}
assert "tag_timpang" in kode and "kode_rusak" in kode, list(kode)
assert kode["tag_timpang"]["judul"] == "Tag tidak berpasangan" and kode["tag_timpang"]["jumlah"] >= 1
print("cek mutu: tag tidak berpasangan & kode kontrol rusak tampil sebagai kelompok")
print("LULUS tes_mutu")
