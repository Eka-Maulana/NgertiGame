"""Uji aturan mutu terjemahan: sapaan Jepang, kata ganti per pasangan tokoh, onomatope, dan isi prompt AI
(panggil_ai diganti tiruan, tidak memakai kuota). Pakai: python tests/tes_mutu.py <folder_sampel>"""
import os, sys, re, io, contextlib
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
print("LULUS tes_mutu")
