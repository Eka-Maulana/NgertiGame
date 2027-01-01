"""Uji logika mutu terjemahan hasil simulasi L1/L2 (tanpa internet, AI tiruan): placeholder literal, kalimat
bersambung lintas kotak, lawan bicara, kunci kembar, invarian Poles, saran ejaan istilah naskah, deteksi bahasa salah.
Pakai: python tests/tes_mutu_alur.py <folder_kerja>"""
import os, sys, shutil, re, types
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()


def ok(t):
    print("  ok:", t)


# 1. placeholder format literal ikut dilindungi, urutan token mengikuti teks
pola = re.compile(r"\\[A-Z]\[\d+\]")
m, d = P.lindungi("\\C[2]{0}\\C[0]を手に入れた！", pola)
assert m == "{1}{2}{3}を手に入れた！" and d == ["\\C[2]", "{0}", "\\C[0]"], (m, d)
assert P.pulihkan("Mendapat {1}{2}{3}!", d) == ("Mendapat \\C[2]{0}\\C[0]!", True)
m, d = P.lindungi("%sが仲間になった。50%の確率", pola)
assert d == ["%s"] and "50%" in m, (m, d)
ok("placeholder {0}/%s dilindungi sebagai token; 50% biasa tidak")

# 2. kalimat bersambung lintas kotak (RPG Maker: entri nama kotak di antaranya)
E = lambda k, p, o: {"file": "Map001.json", "kind": k, "pembicara": p, "original": o}
es = [E("nama", None, "アリス"), E("dialog", "アリス", "今日は町を"), E("nama", None, "アリス"),
      E("dialog", "アリス", "歩こう。"), E("dialog", "阿丽", "我们明天去"), E("dialog", "阿丽", "城里吧。"),
      E("dialog", "ボブ", "待って"), E("dialog", "ボブ", "行くよ。")]
lj = P.peta_lanjut(es, "MV")
assert sorted(lj) == [3, 5] and lj.dari(3) == 1 and lj.lanjutan(1) == 3, (sorted(lj), lj.asal)
assert P.rantai_lanjut(list(range(len(es))), lj) == [[1, 3], [4, 5]]
assert 7 not in lj                     # 待って (ucapan santai tanpa 。) bukan kalimat bersambung
ok("kotak berakhir partikel/tanpa tanda akhir (zh) ditandai bersambung melewati entri nama")

# 3. lawan bicara: nama yang disebut di kalimat menang, juga di adegan ramai
es = [{"file": "a", "kind": "dialog", "pembicara": p, "original": o} for p, o in
      [("A", "…"), ("B", "…"), ("C", "…"), ("D", "リンさん、行こう"), ("リン", "うん"), ("B", "…")]]
assert P.lawan_bicara(es, 3) == "リン"
assert P.lawan_bicara(es, 1) is None                    # ramai & tidak menyebut nama: tidak ditebak
# kunci kembar memuat lawan bicara hanya bila kalimatnya bergantung pada lawan bicara
es2 = [{"file": "a", "kind": "dialog", "pembicara": p, "original": o} for p, o in
       [("X", "…"), ("A", "あなたは誰？"), ("Y", "…"), ("A", "あなたは誰？"), ("X", "…"), ("A", "そうか。"), ("Y", "…"), ("A", "そうか。")]]
assert P.kunci_kembar(es2[1], es2, 1) != P.kunci_kembar(es2[3], es2, 3)
# tujuan Indonesia: aku/saya bergantung lawan bicara walau kalimat asli tanpa kata ganti
assert P.kunci_kembar(es2[5], es2, 5) != P.kunci_kembar(es2[7], es2, 7)
P.SET["bahasa_tujuan"] = "Inggris"
try:
    assert P.kunci_kembar(es2[5], es2, 5) == P.kunci_kembar(es2[7], es2, 7)
finally:
    P.SET["bahasa_tujuan"] = "Indonesia"
# giliran bicara A -> B -> A di adegan ramai
es3 = [{"file": "a", "kind": "dialog", "pembicara": p, "original": "…"} for p in ["C", "D", "A", "B", "A", "E"]]
assert P.lawan_bicara(es3, 4) == "B"
ok("lawan bicara dari nama yang disebut & giliran bicara; kunci kembar ikut lawan bicara (tujuan Indonesia)")

# 4. invarian Poles: isi (angka, negasi, nama, kata ganti, teks berwarna) tidak boleh berubah
f = P.invarian_rusak
assert f("Aku punya 3 apel.", "Aku punya 4 apel.") == "angka berubah"
assert f("Aku tidak akan pergi.", "Aku akan pergi.") == "penyangkalan berubah"
assert f("Aku tidak mau.", "Aku nggak mau.") is None
assert f("Kamu siapa?", "Anda siapa?") == "kata ganti berubah"
assert f("Kita bertemu di Pelabuhan Lute besok.", "Kita bertemu di Kota Pelabuhan Ryuuto besok.")
assert f("Dapat \\C[2]Pedang Api\\C[0]!", "Mendapat \\C[2]Pedang Bara\\C[0]!")
assert f("Hei, kamu mau ke mana?", "Hei, mau ke mana kamu?") is None
assert f("Ayo, Syouta, cepat.", "Ayo, Shouta, cepat.", nama=["Shouta"]) is None     # dibetulkan ke ejaan resmi
ok("invarian Poles menolak perubahan isi, meloloskan penghalusan")

# 5. saran ejaan istilah naskah: rentang utuh, potongan & kata umum dibuang, bukan istilah wajib
assert P._calon_jp("港町リュートへ行こう、白銀の森を抜けて。スタート！") == {"港町リュート", "白銀の森"}
pr = types.SimpleNamespace(kerja=os.path.join(R, "k"), nama="uji", engine="MV", folder=R)
os.makedirs(pr.kerja)
es = [{"file": "a", "kind": "dialog", "pembicara": "アリス", "original": o} for o in
      ["港町リュートへ行こう。", "港町リュートは遠い。", "港町リュートに着いた！", "白銀の森は危険だ。", "白銀の森を抜けた。",
       "白銀の森で休もう。", "スタートだ！", "スタートしよう。", "スタート！"]]
dikirim = []


def ai(prompt, sistem=None, suhu=None, baris=None, **k):
    dikirim.append(prompt)
    out = []
    for ln in prompt.splitlines():
        mm = re.match(r"^(\d+)\|(\S+)", ln)
        if mm:
            out.append(f"{mm.group(1)}|" + {"港町リュート": "Kota Pelabuhan Lute", "白銀の森": "Hutan Perak"}.get(mm.group(2), "-"))
    return "\n".join(out), "TES", "OK"


asli = P.panggil_ai
P.panggil_ai = ai
try:
    n = P.istilah_dari_naskah(pr, es, (), "Jepang")
finally:
    P.panggil_ai = asli
assert n == 2 and "スタート" not in dikirim[0] and "リュート|" not in dikirim[0].replace("港町リュート|", ""), dikirim
assert dict(P.baca_istilah_saran(pr)) == {"港町リュート": "Kota Pelabuhan Lute", "白銀の森": "Hutan Perak"}
assert not P.baca_istilah(pr)                            # tidak masuk istilah wajib (tidak memicu ulang/validasi)
ok("istilah naskah: 1 permintaan, rentang utuh, disimpan sebagai saran ejaan (bukan wajib)")
zh = [{"kind": "dialog", "original": o} for o in ["我们去港口城鲁特吧。", "从港口城鲁特出发。", "穿过港口城鲁特就到了。",
                                                 "白银森林很危险。", "去白银森林。", "在白银森林里休息。", "守住大门！",
                                                 "红叶村的传闻。", "红叶村的传闻？", "红叶村的传闻是真的", "白银森林等你。",
                                                 "白银森林等你！", "港口城鲁特等着。"]]
c = P._calon_zh(zh)
assert "港口城鲁特" in c and "白银森林" in c and "红叶村" in c and not any(x.startswith(("去", "从", "穿过")) for x in c), c
assert not any(ch in x for x in c for ch in "的等你"), c
ok("calon istilah Mandarin: nama utuh tanpa kata depan/kerja")

# 6. hasil berbahasa Latin lain (penolakan/campur bahasa) dikenali; pinyin & nama tidak
B = P.bahasa_asing_latin
assert B("Lo siento, no puedo traducir esto.", "ごめん")
assert not B("Ayo pergi ke Lingyun Ge bersama Zhang Wei.", "走吧")
assert not B("Kamu yakin? Aku tidak tahu.", "本当？")
ok("deteksi bahasa Latin salah (Spanyol/Portugis/Prancis) tanpa salah tanda pada nama/pinyin")

# 7. KiriKiri: dialog dengan tag pembicara di depan tetap dianggap kalimat (boleh diisi mesin bila ditolak AI)
e = {"file": "a.ks", "kind": "dialog", "original": '[nm t="アリス"]「おはよう」', "translation": ""}
assert P.perlu_ulang(e, re.compile(r"\[[^\]]*\]"))
assert not P.perlu_ulang({"file": "a.ks", "kind": "dialog", "original": '[bg storage="bg01"]'}, re.compile(r"\[[^\]]*\]"))
assert P.hasil_mesin_layak('[nm t="翔太"]「おはよう」[p]', '[nm t="翔太"]「Selamat pagi」[p]', "Jepang")
assert P.istilah_mesin_hilang('[nm t="優希"]「おはよう」', '[nm t="優希"]「Selamat pagi」', [("優希", "Yuuki")]) is None
assert P.istilah_mesin_hilang('優希、おはよう', 'Selamat pagi', [("優希", "Yuuki")]) == "優希"
assert not P.hasil_mesin_layak("おはよう", "おはよう pagi", "Jepang")
ok("KiriKiri: [nm]「…」 dialog, [bg ...] perintah")
# 8. teks menu/item kepanjangan dipendekkan AI (1 permintaan) sebelum dikembalikan ke asli
es = [{"original": "翡翠の欠片", "translation": "Pecahan Batu Giok", "kind": "database", "batas_ui": 14},
      {"original": "回復薬", "translation": "Obat", "kind": "database", "batas_ui": 14}]
P.panggil_ai = lambda prompt, *a, **k: ("0|Serpih Giok", "TES", "OK")
try:
    assert P.pendekkan_ui(es) == 1 and es[0]["translation"] == "Serpih Giok" and es[1]["translation"] == "Obat"
finally:
    P.panggil_ai = asli
ok("menu/item kepanjangan dipendekkan, bukan langsung dikembalikan ke huruf asli")

# 9. cek selektif membaca paling sedikit 20% dialog, plus idiom & sapaan di adegan ramai
es = [{"file": "a", "kind": "dialog", "pembicara": "A", "original": f"文{i}です。", "translation": f"Kalimat {i}."}
      for i in range(50)]
es[10]["original"], es[10]["translation"] = "対牛弾琴だな。", "Main kecapi untuk sapi."
u = P.unit_cek(es, True)
dibaca = {i for _k, ids in u for i in ids}
assert 10 in dibaca and len(dibaca) >= 10, sorted(dibaca)
ok("cek selektif: sampel minimum 20% dialog + baris idiom")
# 10. idiom/peribahasa & sebutan: makna dikirim ke AI; adegan ramai: kandidat lawan bicara; ejaan julukan
bi = P.blok_idiom("急がば回れって言うだろ。坊主、行くぞ。")
assert "急がば回れ = biar lambat asal selamat" in bi and "坊主 = " in bi, bi
assert P.blok_idiom("식은 죽 먹기지!") and P.blok_idiom("真是对牛弹琴。") and not P.blok_idiom("おはよう。")
assert P.blok_idiom("一触即発だ！")                    # 4 huruf Han berdiri sendiri: instruksi umum tetap dikirim
es = [{"file": "a", "kind": "dialog", "pembicara": p, "original": "…"} for p in ["C", "D", "A", "E", "F"]]
assert P.lawan_bicara(es, 2) is None and P.keterangan_lawan(es, 2).startswith(" (mungkin ke ")
assert not P.ejaan_nama_wajar("ゲンじい", "Genji") and P.ejaan_nama_wajar("ゲンじい", "Kakek Gen")
assert P.ejaan_nama_wajar("ゲンじい", "Gen-jii") and P.ejaan_nama_wajar("リン", "Rin")
assert not P.ejaan_nama_wajar("李师父", "Li Shifu") and P.ejaan_nama_wajar("李师父", "Guru Li")
assert not P.ejaan_nama_wajar("할아버지", "Harabeoji") and not P.ejaan_nama_wajar("坊主", "Bouzu")
assert P.ejaan_nama_wajar("ミンジュン", "Minjun")
assert not P.cek_selaras_batch({1: ("ミンジュン、待って", "Minjun, tunggu!")}, [("ミンジュン", "Min-jun")], {1: "dialog"})
es = [{"file": "a", "kind": "dialog", "pembicara": "Ryuu", "original": "…", "translation": t}
      for t in ["Gue pergi.", "Gue lapar.", "Gue tahu.", "Gue di sini.", "Saya pergi dulu.", "Ayo."]]
assert P.ganti_menyimpang(es) == {4}
assert P.romanisasi_ko("김민지") == "Kim Minji" and P.romanisasi_ko("영철") == "Yeongcheol" and P.romanisasi_ko("지우") == "Jiu"
assert P.ejaan_ko("지우", "Jiwoo") == "Jiwoo" and P.ejaan_ko("영철", "Youngchul") == "Youngchul"
assert P.ejaan_ko("서윤", "Seoul") == "Seoyun" and P.ejaan_ko("リン", "Rin") == "Rin"
# nama tokoh ketiga yang dibicarakan bukan lawan bicara; sapaan langsung tetap
es = [{"file": "a", "kind": "dialog", "pembicara": p, "original": o} for p, o in
      [("A", "…"), ("B", "リンが言ってたよ"), ("リン", "…")]]
assert P.lawan_bicara(es, 1) != "リン"
es[1]["original"] = "リン、聞いて"
assert P.lawan_bicara(es, 1) == "リン"
assert P.blok_idiom("가는 날이 장날이라는 말이 있잖아")
assert P.ejaan_jp("ミツキ", "Mizuki") == "Mitsuki" and P.ejaan_jp("マリー", "Marie") == "Marie" and P.ejaan_jp("ショウ", "Sho") == "Sho" and P.ejaan_jp("ユウキ", "Yuki") == "Yuki"
assert P.ejaan_jp("翔太", "Syouta") == "Shouta" and P.ejaan_jp("健二", "Kenzi") == "Kenji"
assert P.ejaan_jp("美咲", "Misaki") == "Misaki" and P.ejaan_jp("リン", "Rin") == "Rin" and P.ejaan_jp("ミツキ", "Mitsuki") == "Mitsuki"
assert P.ejaan_jp("アリス", "Alice") == "Alice" and P.ejaan_jp("アンドリュー", "Andrew") == "Andrew" and P.ejaan_jp("北斗", "Hokuto") == "Hokuto"
assert P.blok_idiom("白银森林里有星之碎片", ["白银森林", "星之碎片"]) == ""
P.SET["bahasa_sumber"] = "Mandarin"
assert P.ejaan_jp("胖虎", "Pang Hu") == "Pang Hu" and P.ejaan_jp("阿花", "A Hua") == "A Hua"
P.SET["bahasa_sumber"] = "otomatis"
assert P.ejaan_jp("周婷", "Zhou Ting") == "Zhou Ting" and P.ejaan_jp("翔太", "Syouta") == "Shouta"
assert P.ejaan_jp("胖虎", "Pang Hu", "Mandarin") == "Pang Hu"
P.SET["bahasa_sumber"] = "Jepang"
assert any("Genji" not in x for x in P.tokoh_relevan("ゲンじい", [("ゲンじい", "Genji", "laki-laki")]))
es = [{"file": "a", "kind": "dialog", "pembicara": "リュウ", "original": "…", "translation": t}
      for t in ["Saya pergi.", "Aku lapar.", "Gue tahu."]]
assert P.ganti_menyimpang(es, [("リュウ", "Ryu", "laki-laki | gue-lo, kasar")]) == {0, 1}
assert P.baris_berisiko([{"kind": "dialog", "pembicara": "R", "original": "俺がやる", "translation": "Saya yang lakukan."}], 0)
assert not P.baris_berisiko([{"kind": "dialog", "pembicara": "R", "original": "俺がやる", "translation": "Biar aku saja."}], 0)
assert P.ganti_menyimpang([{"kind": "dialog", "pembicara": "R", "original": "俺がやる", "translation": "Saya saja."}]) == {0}
assert P.romaji_saja("提灯", "Chouchin") and P.romaji_saja("光苔", "Hikarigoke") and not P.romaji_saja("応援", "Dukungan")
assert not P.romaji_saja("ゲン", "Gen", True) and not P.romaji_saja("回復薬", "Ramuan")
assert P.makna_sebutan("할아버지") == "Kakek" and P.makna_sebutan("リン") is None
assert P.baris_berisiko([{"kind": "dialog", "pembicara": "A", "original": "先生も手伝ってくれるんですか",
                          "translation": "Apakah kamu juga membantu?"}], 0)
assert len(P.idiom_relevan("".join(list(P.IDIOM)[:30]))) == 20
ok("julukan/sebutan ZH/KO tidak dikunci keliru; ejaan beda tanda hubung diterima; kata ganti tokoh yang menyimpang ditandai")
ok("idiom & sebutan bermakna, kandidat lawan bicara di adegan ramai, ejaan julukan tidak dikunci keliru")
print("LULUS tes_mutu_alur")
