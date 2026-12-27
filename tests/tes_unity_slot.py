"""Uji game Unity berbahasa banyak: baca per bahasa, cadangan baris kosong, dan tulis ke slot bahasa lain
(I2 Localization, Unity Localization StringTable, TextAsset CSV/TSV).
Pakai: python tests/tes_unity_slot.py <folder_kerja>"""
import os, sys, shutil, json, copy
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def ok(n):
    print("  ok:", n)


assert P.kode_bahasa_unity("en-US") == "en" and P.kode_bahasa_unity("zh-Hans") == "zh" and \
    P.kode_bahasa_unity("Japanese") == "ja" and P.kode_bahasa_unity("fr_FR") == "fr"
ok("kode bahasa Unity dinormalkan (en-US, zh-Hans, Japanese, fr_FR)")

# ---------- 1) I2 Localization ----------
i2 = {"mSource": {"mLanguages": [{"Name": "English", "Code": "en"}, {"Name": "Japanese", "Code": "ja"},
                                 {"Name": "French", "Code": "fr"}],
                  "mTerms": [{"Term": "a", "TermType": 0, "Languages": ["Good morning, how are you?", "おはよう", "Bonjour"]},
                             {"Term": "b", "TermType": 0, "Languages": ["", "今日は雨が降っていますね。", ""]},
                             {"Term": "c", "TermType": 1, "Languages": ["Sprite", "", ""]}]}}
P.SET["unity_slot_bahasa"] = ""
j, isi = P.unity_teks_mb(i2, "en")
assert j == "i2:en", j
assert [(x[0][-1], x[1]) for x in isi] == [(0, "Good morning, how are you?"), (0, "今日は雨が降っていますね。")], isi
ok("I2: baris yang kosong di bahasa sumber diambil dari bahasa lain (ditulis ke slot sumber)")
j, isi = P.unity_teks_mb(i2, "en", "fr")
assert j == "i2:en>fr", j
assert [(x[0], x[1]) for x in isi] == [(["mSource", "mTerms", 0, "Languages", 2], "Good morning, how are you?"),
                                       (["mSource", "mTerms", 1, "Languages", 2], "今日は雨が降っていますね。")], isi
assert P._tree_ambil(i2, isi[0][0]) == "Bonjour"
j, isi = P.unity_teks_mb(i2, "en", "de")              # slot tidak ada di game: tetap slot sumber
assert j == "i2:en" and isi[0][0][-1] == 0
ok("I2: slot bahasa lain ditulisi, teks dibaca dari bahasa sumber; slot yang tidak ada -> slot sumber")


# ---------- 2) Unity Localization StringTable ----------
def tabel(nama, kode, isi, sd=7):
    return {"m_Name": nama, "m_LocaleId": {"m_Code": kode}, "m_SharedData": {"m_FileID": 0, "m_PathID": sd},
            "m_TableData": [{"m_Id": k, "m_Localized": v, "m_Metadata": {}} for k, v in isi]}


t_en = tabel("Dialog_en", "en", [(1, "Welcome back to the village."), (2, ""), (3, "See you tomorrow!")])
t_ja = tabel("Dialog_ja", "ja", [(1, "村へおかえり。"), (2, "また雨が降ってきた。"), (3, "また明日！")])
t_fr = tabel("Dialog_fr", "fr", [(3, "À demain !"), (1, "Bon retour au village.")])
t_ui = tabel("UI_en", "en", [(9, "Start the new game")], sd=8)
calon = [("en", "a::1", "Dialog_en", "a", t_en, "s"), ("ja", "a::2", "Dialog_ja", "a", t_ja, "s"),
         ("fr", "b::3", "Dialog_fr", "b", t_fr, "s"), ("en", "a::4", "UI_en", "a", t_ui, "s")]
P.SET["unity_slot_bahasa"] = ""
out, info = P.stringtable_entri(calon)
assert info["sumber"] == "en" and info["slot"] == "en" and info["cadangan"] == 1, info
assert info["baris"] == {"en": 3, "ja": 3, "fr": 2}, info
got = sorted((b, tuple(j), v, a) for b, j, v, n, k, l, sf, a in out)
assert got == [("a::1", ("m_TableData", 0, "m_Localized"), "Welcome back to the village.", None),
               ("a::1", ("m_TableData", 1, "m_Localized"), "また雨が降ってきた。", ""),
               ("a::1", ("m_TableData", 2, "m_Localized"), "See you tomorrow!", None),
               ("a::4", ("m_TableData", 0, "m_Localized"), "Start the new game", None)], got
ok("StringTable: koleksi per bahasa dipasangkan lewat m_Id; baris kosong diambil dari bahasa lain")

P.SET["unity_slot_bahasa"] = "fr"
out, info = P.stringtable_entri(calon)
assert info["slot"] == "fr" and info["tanpa_slot"] == 1, info      # tabel UI tidak punya slot fr -> ke en
got = sorted((b, tuple(j), v, a, l) for b, j, v, n, k, l, sf, a in out)
assert got == [("a::4", ("m_TableData", 0, "m_Localized"), "Start the new game", None, "en"),
               ("b::3", ("m_TableData", 0, "m_Localized"), "See you tomorrow!", "À demain !", "en>fr"),
               ("b::3", ("m_TableData", 1, "m_Localized"), "Welcome back to the village.", "Bon retour au village.", "en>fr")], got
ok("StringTable: terjemahan ditulis ke tabel slot fr (isi slot dicatat untuk dicek saat Inject); tabel tanpa slot -> en")

# ---------- 3) TextAsset CSV ----------
csv = ("key,English,Japanese,French\n"
       "greet,\"Hello, friend.\",こんにちは,Salut\n"
       "rain,,雨が降ってきた。,Il pleut\n"
       "bye,See you later.,またね,\n")
P.SET["unity_slot_bahasa"] = ""
lbl, h = P.ta_ambil(csv)
assert lbl == "TextAsset tabel [en]" and [v for _, v, *_ in h] == ["Hello, friend.", "雨が降ってきた。", "See you later."], (lbl, h)
P.SET["unity_slot_bahasa"] = "fr"
lbl, h = P.ta_ambil(csv)
assert lbl == "TextAsset tabel [en>fr]", lbl


class Lap:
    def lewati(self, e, alasan):
        raise AssertionError(alasan)


daftar = [({"path": p, "original": v}, "ID: " + v) for p, v, *_ in h]
baru, n = P.ta_ganti(csv, daftar, Lap())
assert n == 3, n
baris = baru.splitlines()
assert baris[1] == 'greet,"Hello, friend.",こんにちは,"ID: Hello, friend."', baris
assert baris[2] == "rain,,雨が降ってきた。,ID: 雨が降ってきた。" and baris[3] == "bye,See you later.,またね,ID: See you later.", baris
ok("CSV: kolom French ditulisi terjemahan dari kolom English (cadangan Jepang), kolom asli utuh")

# ---------- 4) Inject memeriksa isi slot, bukan teks sumber ----------
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "penerjemah_bagian", "unity.py"),
           encoding="utf-8").read()
assert 'e.get("asli_slot", e["original"])' in src and 'e["asli_slot"]' in src
P.SET["unity_slot_bahasa"] = ""
print("LULUS")
