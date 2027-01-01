"""Uji penanda plugin di komentar event RPG Maker (108/408): penanda yang dibaca plugin/skrip dikenali dari game, tidak pernah
diterjemahkan, ditulis kembali persis saat Inject, dan terjemahan lama yang penandanya rusak diperbaiki tanpa AI.
Pakai: python tests/tes_penanda_plugin.py <folder_kerja>"""
import os, sys, json, shutil, io, contextlib, zlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()


def tulis(p, isi):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(isi if isinstance(isi, str) else json.dumps(isi, ensure_ascii=False))


def komentar(*blok):
    out = []
    for b in blok:
        br = b.split("\n")
        out += [{"code": 108, "indent": 1, "parameters": [br[0]]}] + [{"code": 408, "indent": 1, "parameters": [x]} for x in br[1:]]
        out.append({"code": 230, "indent": 0, "parameters": [1]})
    return out + [{"code": 0, "indent": 0, "parameters": []}]


def blok_mv(g):
    lst = json.load(open(os.path.join(g, "data", "CommonEvents.json"), encoding="utf-8"))[1]["list"]
    out = []
    for c in lst:
        if c["code"] == 108:
            out.append(c["parameters"][0])
        elif c["code"] == 408:
            out[-1] += "\n" + c["parameters"][0]
    return out


def diam(f, *a):
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        r = f(*a)
    return r, b.getvalue()


BLOK = ["選択肢ヘルプ\nサヤさんとお話します。\n※体力30消費",                       # 0 penanda dari parameter
        "選択肢ヘルプ\n目の前に大きな木がある。",                                   # 1
        "ChoiceHelp\n目の前に小さな川がある。",                                     # 2 penanda Latin di daftar yang sama
        "<選択肢ヘルプ>\n目の前に古い家がある。",                                   # 3 penanda bertag
        "字幕\n遠くから鐘の音が聞こえる。",                                         # 4 penanda dari === di kode
        "@吹き出し:今日はいい天気ですね。",                                         # 5 awalan dari startsWith
        "<説明文:この薬は体力を回復します。>",                                       # 6 regex /<説明文:(.+)>/
        "<対象スキル:ファイア>",                                                     # 7 tag berisi nama: seluruhnya dikunci
        "マッサージイベント　その一",                                               # 8 catatan pembuat game, tanpa penanda
        "回復したら次へ進むようにしておくこと。",                                   # 9 regex /回復/ biasa bukan penanda
        "選択肢ヘルプ\n設定\n設定を変更します。",                                   # 10 isi yang sama dengan nilai parameter lain
        "選択肢ヘルプ",                                                             # 11 penanda saja
        "字幕\n朝が来た。\n</字幕>",                                                # 12 tag penutup
        "選択肢ヘルプ\n一行目です。\n<対象スキル:ファイア>\n二行目です。"]          # 13 tag di antara teks
g = os.path.join(R, "Saya")
tulis(os.path.join(g, "data", "CommonEvents.json"), [None, {"id": 1, "name": "", "list": komentar(*BLOK)}])
tulis(os.path.join(g, "data", "System.json"), {"gameTitle": "テスト", "terms": {}, "advanced": {"screenWidth": 1280, "fontSize": 30}})
tulis(os.path.join(g, "js", "rmmz_core.js"), "Utils.RPGMAKER_NAME = 'MZ';")
tulis(os.path.join(g, "js", "plugins.js"), "var $plugins =\n" + json.dumps([
    {"name": "PilihanEX", "status": True, "description": "", "parameters": {
        "Choice Help Commands": json.dumps(["ChoiceHelp", "<ChoiceHelp>", "選択肢ヘルプ", "<選択肢ヘルプ>"], ensure_ascii=False), "Judul": "設定"}},
    {"name": "Lain", "status": True, "description": "", "parameters": {"Label Menu": "マッサージイベント　その一"}},
    {"name": "Mati", "status": False, "description": "", "parameters": {"Tag": "マッサージイベント　その一"}}], ensure_ascii=False) + ";\n")
KODE = ('const cmds = JSON.parse(PluginManager.parameters("PilihanEX")["Choice Help Commands"]);\n'
        'const teks = [];\nfor (const c of list) {\n  if (c.code === 108 && cmds.includes(c.parameters[0])) teks.push(1);\n'
        '  if (c.parameters[0] === "字幕") teks.push(2);\n  if (c.parameters[0].startsWith("@吹き出し:")) teks.push(3);\n'
        '  if (/<説明文:(.+)>/.test(c.parameters[0])) teks.push(4);\n  if (/回復/.test(c.parameters[0])) teks.push(5);\n}\n')
tulis(os.path.join(g, "js", "plugins", "PilihanEX.js"), KODE)
tulis(os.path.join(g, "js", "plugins", "Lain.js"), 'Window_X.prototype.a = function() { this.drawText("設定", 0, 0, 100); };\n')


def proyek(folder, engine, varian=""):
    p = P.Proyek(folder)
    p.root, p.engine, p.varian = folder, engine, varian
    return p


pr = proyek(g, "MZ")
kenal = P.penanda_kenal(pr)
assert P.penanda_bagi(BLOK[8], kenal)[0] == "" and not kenal.persis.get("マッサージイベント　その一"), "plugin yang tidak membaca komentar bukan sumber penanda"
for b in BLOK:
    a, i, z, t = P.penanda_bagi(b, kenal)
    assert a + i + z == b
assert [P.penanda_bagi(b, kenal)[1] for b in BLOK[:8]] == ["サヤさんとお話します。\n※体力30消費", "目の前に大きな木がある。", "目の前に小さな川がある。",
                                                          "目の前に古い家がある。", "遠くから鐘の音が聞こえる。", "今日はいい天気ですね。",
                                                          "この薬は体力を回復します。", ""]
assert P.penanda_bagi(BLOK[9], kenal)[:3] == ("", BLOK[9], "")
assert P.penanda_bagi(BLOK[10], kenal)[1] == "設定\n設定を変更します。" and P.penanda_bagi(BLOK[12], kenal)[2] == "\n</字幕>"
print("  ok: penanda dikenali dari parameter plugin, ===, startsWith, dan regex; catatan biasa dan plugin lain tidak ikut")

# ---------- Ambil teks ----------
_, out = diam(P.mv_ekstrak, pr)
kom = {e["path"]: e for e in pr.tinjau_baru if e["kind"] == "komentar"}
assert all("選択肢ヘルプ" not in e["original"] and "ChoiceHelp" not in e["original"] for e in kom.values() if "二行目" not in e["original"]), kom
assert len(kom) == 12, [e["original"] for e in kom.values()]                 # penanda saja dan tag berisi nama tidak ditawarkan
assert not [e for e in pr.tinjau_baru if e["original"].strip("<>") in ("選択肢ヘルプ", "字幕")], "parameter/kode penanda tidak ditawarkan"
assert "dikunci" in out, out
print("  ok: Ambil teks hanya menawarkan teks di bawah penanda; parameter dan kode penandanya tidak ditawarkan")

# ---------- Terjemahkan: AI tidak pernah melihat penanda ----------
diam(P.tulis_tinjau, pr, pr.tinjau_baru)
d = json.load(open(pr.file_tinjau, encoding="utf-8"))
for e in d["entries"]:
    e["boleh"] = e["kind"] == "komentar"
P.simpan_json(pr.file_tinjau, d)
dikirim = []


def mesin(p2):
    x = P.baca_json(p2.file_json)
    for e in x["entries"]:
        dikirim.append(e["original"])
        e["translation"] = "\n".join("Arti baris %d" % (i + 1) for i in range(e["original"].count("\n") + 1))
    P.simpan_json(p2.file_json, x)


asal, P.terjemah = P.terjemah, mesin
diam(P.terjemah_tinjau, pr)
assert len(dikirim) == 12 and sum("選択肢ヘルプ" in x for x in dikirim) == 1      # hanya blok 13 (tag di antara teks)
lap = P.Laporan()
_, out = diam(P.mv_inject, pr, [], lap)
b = blok_mv(g)
assert b[:7] == ["選択肢ヘルプ\nArti baris 1\nArti baris 2", "選択肢ヘルプ\nArti baris 1", "ChoiceHelp\nArti baris 1", "<選択肢ヘルプ>\nArti baris 1",
                 "字幕\nArti baris 1", "@吹き出し:Arti baris 1", "<説明文:Arti baris 1>"], b
assert b[7] == BLOK[7] and b[11] == BLOK[11] and b[12] == "字幕\nArti baris 1\n</字幕>"
assert b[13] == "選択肢ヘルプ\nArti baris 2\n<対象スキル:ファイア>\nArti baris 4", b[13]
print("  ok: Terjemahkan tidak mengirim penanda ke AI; Inject menulisnya kembali persis, juga tag di tengah dan penutup")

# ---------- berkas lama: penanda ikut diterjemahkan ----------
LAMA = {0: "Berbicara dengan Saya-san.\n※Mengonsumsi 30 Stamina.",           # penandanya dibuang AI
        1: "Bantuan Pilihan\nAda pohon besar di depanmu.", 2: "Bantuan Pilihan\nAda sungai kecil di depanmu.",
        3: "Opsi Bantuan \nAda rumah tua di depanmu.", 4: "Takarir\nTerdengar lonceng dari jauh.",
        5: "@Balon:Cuacanya bagus hari ini.", 6: "<Keterangan:Obat ini memulihkan stamina.>",
        8: "Bantuan Pilihan\nEvent pijat bagian satu", 9: "Lanjut setelah pulih.", 10: "Bantuan Pilihan: Pengaturan\nMengubah pengaturan.",
        12: "Takarir\nPagi pun tiba.\n</Takarir>", 13: "Bantuan Pilihan\nBaris satu."}
idx, k = {}, 0
for n, x in enumerate(BLOK):
    idx[n] = k
    k += x.count("\n") + 2
lama = [dict(P._entri_tinjau("CommonEvents.json", f"1/list/{idx[n]}/comment", BLOK[n], "komentar"), translation=t, boleh=True) for n, t in LAMA.items()]
par = dict(P._entri_tinjau("js/plugins.js", "0/Choice Help Commands~/2", "選択肢ヘルプ", "plugin_param"), translation="Bantuan Pilihan", boleh=True)
P.simpan_json(pr.file_tinjau, {"engine": "MZ", "varian": "", "entries": lama + [par]})
lap = P.Laporan()
_, out = diam(P.mv_inject, pr, [], lap)
b = blok_mv(g)
HARAP = {0: "選択肢ヘルプ\nBerbicara dengan Saya-san.\n※Mengonsumsi 30 Stamina.", 1: "選択肢ヘルプ\nAda pohon besar di depanmu.",
         2: "ChoiceHelp\nAda sungai kecil di depanmu.", 3: "<選択肢ヘルプ>\nAda rumah tua di depanmu.", 4: "字幕\nTerdengar lonceng dari jauh.",
         5: "@吹き出し:Cuacanya bagus hari ini.", 6: "<説明文:Obat ini memulihkan stamina.>", 7: BLOK[7], 8: "Event pijat bagian satu",
         9: "Lanjut setelah pulih.", 10: "選択肢ヘルプ\nPengaturan\nMengubah pengaturan.", 11: BLOK[11], 12: "字幕\nPagi pun tiba.\n</字幕>",
         13: BLOK[13]}                                                                 # tidak bisa dipastikan: komentar asli
for n, x in HARAP.items():
    assert b[n] == x, (n, b[n], x)
assert "diperbaiki tanpa AI" in out and any("tidak bisa dipastikan" in a for *_, a in lap.dilewati), (out, lap.dilewati)
assert "選択肢ヘルプ" in open(os.path.join(g, "js", "plugins.js"), encoding="utf-8").read() and any("tidak diterjemahkan" in a for *_, a in lap.dilewati)
print("  ok: terjemahan lama yang penandanya rusak, hilang, atau palsu diperbaiki saat Inject tanpa AI; yang meragukan memakai komentar asli")

diam(P.mv_ekstrak, pr)
diam(P.tulis_tinjau, pr, pr.tinjau_baru)
d = {e["path"]: e for e in json.load(open(pr.file_tinjau, encoding="utf-8"))["entries"] if e["kind"] == "komentar"}
for n in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 12):
    e = d[f"1/list/{idx[n]}/comment"]
    assert e["boleh"] is True and P.komentar_utuh(e, e["translation"]) == HARAP[n], (n, e)
P.terjemah = lambda p2: (_ for _ in ()).throw(AssertionError("tidak boleh memanggil AI"))
diam(P.terjemah_tinjau, pr)
P.terjemah = asal
diam(P.mv_inject, pr, [], P.Laporan())
assert blok_mv(g) == b
print("  ok: Ambil teks ulang mempertahankan persetujuan dan terjemahan lama, tanpa permintaan AI baru")

# penanda ditulis tangan di terjemahan, dan entri yang sampai ke penulis tanpa disiapkan
e = dict(d[f"1/list/{idx[1]}/comment"], translation="選択肢ヘルプ\nPohon.")
assert P.komentar_rapi(e, kenal)["translation"] == "Pohon."
data = {"list": komentar(BLOK[1])}
_, out = diam(P.mv_terapkan, data, [({"file": "x", "path": "list/0/comment", "kind": "komentar", "original": BLOK[1]}, "Bantuan Pilihan\nPohon.")], P.Laporan())
assert [c["parameters"][0] for c in data["list"][:2]] == ["選択肢ヘルプ", "Pohon."] and "dikembalikan" in out
print("  ok: pemeriksaan terakhir mengembalikan penanda dan mencatatnya di log")

# ---------- lebar baris ----------
P.LEBAR["kotak"] = {"area": 600, "area_asli": 640, "area_wajah": 500, "ukuran_font": 20, "font_path": None}
panjang = "Obat yang bereaksi pada retina untuk melihat tembus pandang untuk sementara waktu saja"
for x in lama:
    if x["original"] == BLOK[1]:
        x["translation"] = "Bantuan Pilihan\n" + panjang
P.simpan_json(pr.file_tinjau, {"engine": "MZ", "varian": "", "entries": lama})
diam(P.mv_inject, pr, [], P.Laporan())
b = blok_mv(g)[1].split("\n")
assert b[0] == "選択肢ヘルプ" and " ".join(b[1:]) == panjang and 2 <= len(b) - 1 <= 4 and all(P.ukur_px(x, P.LEBAR["kotak"]) <= 640 for x in b[1:]), b
P.LEBAR["kotak"] = None
print("  ok: keterangan yang lebih lebar dari kotaknya dipecah per kata")

# ---------- VX Ace: penanda di skrip Ruby ----------
g2 = os.path.join(R, "Ace")
shutil.copytree(os.path.join(D, "data", "rgss", "vxa"), os.path.join(g2, "Data"))
pa = proyek(g2, "RGSS", "VXAce")
f_ev, f_sk = os.path.join(g2, "Data", "CommonEvents.rvdata2"), os.path.join(g2, "Data", "Scripts.rvdata2")
RUBY = ('module PilihanEX\n  CHOICE_HELP = ["ChoiceHelp", "選択肢ヘルプ"]\nend\nclass Game_Interpreter\n  def command_108\n'
        '    @comments = [@params[0]]\n    if PilihanEX::CHOICE_HELP.include?(@params[0])\n    end\n    if @params[0] =~ /^字幕:(.+)$/\n    end\n  end\nend\n')
sk = P.rgss_muat(f_sk)
sk.append([99, P.RStr("PilihanEX".encode(), {P.RSym("E"): True}), P.RStr(zlib.compress(RUBY.encode("utf-8")))])
P.rgss_tulis(f_sk, sk)
obj = P.rgss_muat(f_ev)
jalur, lst, _ = next(x for x in P.rgss_daftar_event(obj))
contoh = next(c for c in lst if P.rg_cmd(c))


def cmd(kode, teks):
    c = P._rg_salin(contoh)
    c.ivar[next(k for k in c.ivar if str(k) == "@code")] = kode
    c.ivar[next(k for k in c.ivar if str(k) == "@parameters")] = [P.RStr(teks.encode("utf-8"), {P.RSym("E"): True})]
    return c


lst[0:0] = [cmd(108, "選択肢ヘルプ"), cmd(408, "目の前に大きな木がある。"), cmd(108, "字幕:遠くから鐘の音が聞こえる。"), cmd(108, "作者のメモ、消さないで。")]
P.rgss_tulis(f_ev, obj)


def blok_ace():
    ls = next(x for x in P.rgss_daftar_event(P.rgss_muat(f_ev)))[1]
    return [P.rg_utf8(P._rg_par(c)[0]) for c in ls[:4]]


assert "選択肢ヘルプ" in [t for _, t in P.rb_tampil(RUBY)], "tanpa pengaman, daftar penanda di skrip dianggap teks tampil"
ent, _ = diam(P.rgss_ekstrak, pa)
assert not [e for e in ent + pa.tinjau_baru if e["file"].startswith("Scripts") and e["original"] in ("選択肢ヘルプ", "ChoiceHelp")]
k3 = [e for e in pa.tinjau_baru if e["kind"] == "komentar" and e["file"] == "CommonEvents.rvdata2"][:3]
assert [(e["original"], e.get("penanda")) for e in k3] == [("目の前に大きな木がある。", ["選択肢ヘルプ\n", ""]), ("遠くから鐘の音が聞こえる。", ["字幕:", ""]),
                                                          ("作者のメモ、消さないで。", None)], k3
for e, t in zip(k3, ("Ada pohon besar.", "Terdengar lonceng.", "Catatan.")):
    e.update(translation=t, boleh=True)
diam(P.tulis_tinjau, pa, pa.tinjau_baru)
_, out = diam(P.rgss_inject, pa, [], P.Laporan())
assert blok_ace() == ["選択肢ヘルプ", "Ada pohon besar.", "字幕:Terdengar lonceng.", "Catatan."], (blok_ace(), out)
lama = [dict(P._entri_tinjau("CommonEvents.rvdata2", f"{jalur}/0/comment", "選択肢ヘルプ\n目の前に大きな木がある。", "komentar"), translation="Bantuan Pilihan\nPohon.", boleh=True),
        dict(P.entri("Scripts.rvdata2", f"skrip/{len(sk) - 1}/S1", "選択肢ヘルプ", "sistem"), translation="Bantuan Pilihan")]
P.simpan_json(pa.file_tinjau, {"engine": "RGSS", "varian": "VXAce", "entries": lama[:1]})
lap = P.Laporan()
diam(P.rgss_inject, pa, lama[1:], lap)
assert blok_ace()[:2] == ["選択肢ヘルプ", "Pohon."] and any("tidak diterjemahkan" in a for *_, a in lap.dilewati), (blok_ace(), lap.dilewati)
assert "選択肢ヘルプ" in P.rgss_skrip_isi(f_sk)[1][-1][2]
print("  ok: VX Ace: penanda di komentar dan di skrip Ruby tetap asli, berkas lama diperbaiki")
print("LULUS")
