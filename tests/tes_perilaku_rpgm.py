"""Uji perilaku game RPG Maker sebelum dan sesudah Inject: tiap game sintetis punya plugin (buatan tes ini) yang mencocokkan teks
persis di komentar, note, parameter, skrip, perintah plugin, pilihan, atau nama. Semua teks diterjemahkan, di-Inject, lalu game
dijalankan lagi di mesin tiruan: yang terjadi harus sama seperti sebelum diterjemahkan.
Pakai: python tests/tes_perilaku_rpgm.py <folder_kerja> [nama kasus ...]   (butuh node; tanpa node dilewati)"""
import os, sys, re, json, shutil, io, contextlib, subprocess
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("NGERTI_UJI") or os.path.dirname(D))     # NGERTI_UJI: ukur versi lain dengan kasus yang sama
import penerjemah as P
P.muat_pengaturan()
NODE = shutil.which("node")
JP = re.compile(r"[\u3040-\u30ff\u3400-\u9fff々ー、。！？…]+")


def terjemah(t):
    """Terjemahan tiruan: tiap deret huruf Jepang jadi dua kata Latin, tanda dan kode lain utuh. Nama sendirian atau di 【】 selalu sama;
    kata di dalam teks yang lebih panjang diterjemahkan lain menurut teksnya, seperti AI yang mengikuti konteks."""
    utuh = len(JP.findall(t)) == 1

    def kata(m):
        nama = utuh or t[m.start() - 1:m.start()] == "【"
        n = sum(ord(c) * (i + 7) for i, c in enumerate(m.group(0))) + (0 if nama else sum(map(ord, t)) * 31)
        s = "".join("abcdefghijklmnoprstuvwy"[(n // 23 ** k) % 23] for k in range(5))
        return "Kata " + s
    return JP.sub(kata, t)


KASUS = []


def kasus(nama, kode, param=None, event=(), engine="MZ", plugin="Uji", data=None, gambar=(), lain=()):
    KASUS.append(dict(nama=nama, kode=kode, param=param or {}, event=list(event), engine=engine, plugin=plugin, data=data or {}, gambar=gambar, lain=lain))


def kom(t):
    b = t.split("\n")
    return [{"code": 108, "indent": 0, "parameters": [b[0]]}] + [{"code": 408, "indent": 0, "parameters": [x]} for x in b[1:]]


def pesan(t, nama=""):
    return [{"code": 101, "indent": 0, "parameters": ["", 0, 0, 2, nama]}] + [{"code": 401, "indent": 0, "parameters": [x]} for x in t.split("\n")]


def c(kode, *par):
    return [{"code": kode, "indent": 0, "parameters": list(par)}]


def js(x):
    return json.dumps(x, ensure_ascii=False)


ALIAS = ("const _c108 = Game_Interpreter.prototype.command108;\nGame_Interpreter.prototype.command108 = function(p) {\n"
         "  _c108.call(this, p);\n  const k = this._comments;\n%s\n};\n")
PAR = 'const param = PluginManager.parameters("Uji");\n'
KET = "目の前に大きな木がある。"

# ---------- komentar event ----------
kasus("komentar: daftar penanda di parameter", PAR + "const cmds = JSON.parse(param['Help Commands']);\n" + ALIAS % "  if (cmds.includes(k[0])) catat('kotak', k.length - 1);",
      {"Help Commands": js(["ChoiceHelp", "選択肢ヘルプ"])}, kom("選択肢ヘルプ\n" + KET + "\n体力を使う。"))
kasus("komentar: literal ===", ALIAS % "  if (k[0] === '字幕開始') catat('kotak', k.length - 1);", {}, kom("字幕開始\n" + KET))
kasus("komentar: awalan startsWith", ALIAS % "  if (k[0].startsWith('吹き出し：')) catat('balon');", {}, kom("吹き出し：今日はいい天気ですね。"))
kasus("komentar: regex satu baris", ALIAS % "  const m = k.join('\\n').match(/<字幕:(.+?)>/);\n  if (m) catat('kotak');", {}, kom("<字幕:遠くから鐘の音が聞こえる。>"))
kasus("komentar: pasangan tag", ALIAS % "  const m = k.join('\\n').match(/<説明文>([\\s\\S]*?)<\\/説明文>/);\n  if (m) catat('kotak');", {}, kom("<説明文>\n" + KET + "\n</説明文>"))
kasus("komentar: switch/case", ALIAS % "  switch (k[0]) {\n    case '会話開始': catat('mulai'); break;\n    case '会話終了': catat('selesai'); break;\n  }", {}, kom("会話開始") + pesan(KET) + kom("会話終了"))
kasus("komentar: kunci objek", "const cmd = {'会話開始': 1, '会話終了': 2};\n" + ALIAS % "  if (cmd[k[0]]) catat('cmd', cmd[k[0]]);", {}, kom("会話開始") + kom("会話終了"))
kasus("komentar: kode dimampatkan", "/*! a */" + "var z=0;" * 3000 + "var _c=Game_Interpreter.prototype.command108;Game_Interpreter.prototype.command108=function(p){_c.call(this,p);var k=this._comments;"
      "if(\"字幕開始\"===k[0])catat(\"kotak\",k.length-1)};", {}, kom("字幕開始\n" + KET))
kasus("komentar: penanda \\u di kode", ALIAS % "  if (k[0] === '\\u5b57\\u5e55\\u958b\\u59cb') catat('kotak');", {}, kom("字幕開始\n" + KET))
kasus("komentar: perintah dan argumen", ALIAS % "  const a = k[0].split(' ');\n  if (a[0] === '立ち絵表示') catat('gambar', ['左', '右'].indexOf(a[1]) + ':' + ada('pictures', a[2]));", {},
      kom("立ち絵表示 左 笑顔") + kom("立ち絵表示 右 笑顔"), gambar=[("pictures", "笑顔")])
kasus("komentar: awalan dari parameter", PAR + ALIAS % "  if (k[0].indexOf(param['Tag']) === 0) catat('kotak');", {"Tag": "実績解除"}, kom("実績解除 森の探検家になった。"))
kasus("komentar: regex dirakit dari parameter", PAR + "const rx = new RegExp('<' + param['Tag'] + ':(.+)>');\n" + ALIAS % "  if (rx.test(k[0])) catat('kotak');", {"Tag": "吹き出し"}, kom("<吹き出し:今日はいい天気ですね。>"))
kasus("komentar: dibaca langsung dari halaman", "for (const e of $dataMap.events) if (e) for (const c of e.pages[0].list)\n  if (c.code === 108 && c.parameters[0].match(/^接触範囲[:：](\\d+)/)) catat('jarak', Number(RegExp.$1));", {}, kom("接触範囲：3"))
kasus("komentar: parameter boolean berkata Jepang", PAR + ALIAS % "  const m = k[0].match(/^影表示[ 　](する|しない)$/);\n  if (m) catat('bayang', m[1] === 'する');", {}, kom("影表示 しない") + kom("影表示　する"))
kasus("komentar: penanda di baris kedua", ALIAS % "  for (const b of k) if (b.trim() === '自動会話') catat('auto');", {}, kom("作者のメモ、消さないで。\n自動会話"))
kasus("komentar MV: comments.some", ALIAS % "  if (k.some(function(x) { return x === '◆影なし'; })) catat('bayang', 0);", {}, kom("◆影なし"), engine="MV")

# ---------- note ----------
ITEM = {"id": 1, "name": "鉄の剣", "description": "丈夫な剣です。", "note": ""}
kasus("note: isi tag dibandingkan di kode", "for (const i of $dataItems) if (i && i.meta['分類'] === '武器') catat('barang', i.id);", {}, data={"Items.json": [None, dict(ITEM, note="<分類:武器>")]})
kasus("note: kategori dari parameter", PAR + "const kat = JSON.parse(param['カテゴリ一覧']);\nfor (const i of $dataItems) if (i) catat('kategori', kat.indexOf(i.meta['カテゴリ']));",
      {"カテゴリ一覧": js(["素材", "貴重品"])}, data={"Items.json": [None, dict(ITEM, note="<カテゴリ:貴重品>")]})
kasus("note: kategori struct dengan nama tampil", PAR + "const kat = JSON.parse(param['Categories']).map(JSON.parse);\nfor (const i of $dataItems) if (i) catat('kategori', kat.findIndex(x => x.name === i.meta['Category']));",
      {"Categories": js([js({"name": "素材", "icon": "1"}), js({"name": "貴重品", "icon": "2"})])}, data={"Items.json": [None, dict(ITEM, note="<Category:貴重品>")]})
kasus("note: nama barang jadi rujukan", "for (const i of $dataItems) if (i && i.meta['合成']) catat('resep', $dataItems.findIndex(x => x && x.name === i.meta['合成']));", {},
      data={"Items.json": [None, dict(ITEM, note="<合成:回復薬>"), dict(ITEM, id=2, name="回復薬")]})
kasus("note: elemen sistem", "for (const i of $dataItems) if (i && i.meta['耐性']) catat('elemen', $dataSystem.elements.indexOf(i.meta['耐性']));", {},
      data={"Items.json": [None, dict(ITEM, note="<耐性:火炎>")]})
kasus("note: event peta", "for (const e of $dataMap.events) if (e) catat('event', e.meta['種類'] === '宝箱');", {}, kom("宝箱"), data={"_note": "<種類:宝箱>"})

# ---------- skrip event dan syarat ----------
kasus("skrip: cari barang menurut nama", "", {}, c(355, "catat('barang', $dataItems.findIndex(i => i && i.name === '回復薬'));"), data={"Items.json": [None, ITEM, dict(ITEM, id=2, name="回復薬")]})
kasus("skrip: cari switch menurut nama", "", {}, c(355, "$gameSwitches.setValue($dataSystem.switches.indexOf('扉が開いた'), true);"))
kasus("syarat: isi variabel teks", "", {}, c(355, "$gameVariables.setValue(5, '赤い鍵');") + c(111, 12, "$gameVariables.value(5) === '赤い鍵'"))
kasus("syarat: isi variabel diperiksa di skrip", "", {}, c(355, "$gameVariables.setValue(5, '赤い鍵');") + pesan("\\V[5]を手に入れた。") + c(355, "if ($gameVariables.value(5) == '赤い鍵') catat('pintu');"))
kasus("syarat: isi variabel 122 diperiksa di skrip", "", {}, c(122, 5, 5, 0, 4, "'森の奥の古い鍵'") + pesan("\\V[5]を手に入れた。") + c(355, "if ($gameVariables.value(5) == '森の奥の古い鍵') catat('pintu');"))
kasus("syarat: isi variabel diperiksa plugin", "window.selesai = function() { catat('pintu', $gameVariables.value(5) === '赤い鍵'); };", {}, c(355, "$gameVariables.setValue(5, '赤い鍵');") + pesan("\\V[5]を手に入れた。"))
kasus("syarat: nama tokoh (111)", "", {}, c(111, 4, 1, 1, "アキラ"))
kasus("syarat: ganti nama lalu diperiksa", "", {}, c(320, 1, "勇者アキラ") + c(111, 4, 1, 1, "勇者アキラ"))
kasus("skrip: nama tokoh dibandingkan", "", {}, c(355, "if ($gameActors.actor(1).name() === 'アキラ') catat('tokoh');"))

# ---------- perintah plugin ----------
Q = [js({"title": "薬草集め", "desc": "森で薬草を三つ集めてください。"}), js({"title": "迷子の猫", "desc": "村で迷子の猫を探してください。"})]
kasus("356: kunci misi dari parameter", PAR + "const q = JSON.parse(param['Quests']).map(JSON.parse);\nGame_Interpreter.prototype.pluginCommand = function(command, args) {\n  if (command === 'クエスト追加') catat('misi', q.findIndex(x => x.title === args[0]));\n};",
      {"Quests": js(Q)}, c(356, "クエスト追加 迷子の猫") + c(356, "クエスト追加 薬草集め"), engine="MV")
kasus("356: kata kunci di argumen", "Game_Interpreter.prototype.pluginCommand = function(command, args) {\n  if (command === '立ち絵') catat('posisi', args[0] === '左側' ? 1 : args[0] === '右側' ? 2 : 0);\n};", {},
      c(356, "立ち絵 左側 1") + c(356, "立ち絵 右側 2"), engine="MV")
kasus("356: teks lalu waktu", "Game_Interpreter.prototype.pluginCommand = function(command, args) {\n  if (command === '通知') catat('notif', args.length + ':' + args[1]);\n};", {},
      c(356, "通知 新しい依頼が届きました。 120") + c(356, "通知 宝箱を見つけました。 60"), engine="MV")
kasus("357: kunci misi dari parameter", PAR + "const q = JSON.parse(param['Quests']).map(JSON.parse);\nPluginManager.registerCommand('Uji', 'add', function(a) { catat('misi', q.findIndex(x => x.title === a.quest)); });",
      {"Quests": js(Q)}, c(357, "Uji", "add", "", {"quest": "迷子の猫"}))
kasus("357: pilihan tetap di kode", "PluginManager.registerCommand('Uji', 'pos', function(a) { catat('posisi', { '左側': 1, '右側': 2 }[a.position] || 0); });", {}, c(357, "Uji", "pos", "", {"position": "右側"}))
kasus("357: gambar menurut nama", "PluginManager.registerCommand('Uji', 'show', function(a) { catat('gambar', ada('pictures', a.picture)); });", {}, c(357, "Uji", "show", "", {"picture": "森の背景", "text": "静かな森に着きました。"}), gambar=[("pictures", "森の背景")])
kasus("357: nama label dipakai dua kali", "const tugas = {};\nPluginManager.registerCommand('Uji', 'set', function(a) { tugas[a.name] = a.text; });\nPluginManager.registerCommand('Uji', 'show', function(a) { catat('tugas', !!tugas[a.label]); });", {},
      c(357, "Uji", "set", "", {"name": "朝の会話", "text": "おはようございます、今日も頑張りましょう。"}) + c(357, "Uji", "show", "", {"label": "朝の会話"}))

# ---------- parameter plugin ----------
kasus("parameter: gambar latar", PAR + "catat('gambar', ada('titles1', param['背景画像']));", {"背景画像": "夜の学校の風景写真"}, gambar=[("titles1", "夜の学校の風景写真")])
kasus("parameter: nama jadi simbol", PAR + "const m = JSON.parse(param['Menu Commands']);\nconst h = { '図鑑': 1, '設定': 2 };\nfor (const n of m) catat('menu', h[n] || 0);", {"Menu Commands": js(["図鑑", "設定"])})
kasus("parameter: simbol di struct", PAR + "const m = JSON.parse(param['Menu']).map(JSON.parse);\nconst h = { '図鑑': 1 };\nfor (const n of m) catat('menu', h[n.symbol] || 0);", {"Menu": js([js({"name": "図鑑を開く", "symbol": "図鑑"})])})
kasus("parameter: nama peta tampil", PAR + "catat('peta', $gameMap.displayName() === param['Dark Map']);", {"Dark Map": "迷いの森"})
kasus("kode: nama peta tampil", "catat('peta', $gameMap.displayName() === '迷いの森');")
kasus("kode: nama peta di MapInfos", "catat('peta', $dataMapInfos.findIndex(m => m && m.name === '迷いの森'));")
kasus("kode: istilah jenis jurus", "catat('jenis', $dataSystem.skillTypes.indexOf('必殺技'));")
kasus("kode: nama common event", PAR + "catat('ce', $dataCommonEvents.findIndex(m => m && m.name === param['開始イベント']));", {"開始イベント": "オープニング処理"})

# ---------- nama pembicara, pesan, pilihan ----------
W = "$gameMessage.pesan = function(t, n) { catat('wajah', wajah(n, t)); };\n"
kasus("pembicara: warna dari parameter", PAR + "const w = JSON.parse(param['Speakers']).map(JSON.parse);\nconst wajah = n => w.findIndex(x => x.name === n);\n" + W,
      {"Speakers": js([js({"name": "サヤ", "color": "3"}), js({"name": "村長", "color": "5"})])}, pesan("おはようございます。", "村長") + pesan("今日はいい天気ですね。", "サヤ"))
kasus("pembicara: peta di kode", "const muka = { 'サヤ': 1, '村長': 2 };\nconst wajah = n => muka[n] || 0;\n" + W, {}, pesan("おはようございます。", "村長") + pesan("今日はいい天気ですね。", "サヤ"))
kasus("pembicara: 【nama】 di pesan", "const muka = { 'サヤ': 1, '村長': 2 };\nconst wajah = (n, t) => { const m = t.match(/^【(.+?)】/); return m ? muka[m[1]] || 0 : -1; };\n" + W, {}, pesan("【村長】\nおはようございます。") + pesan("【サヤ】\n今日はいい天気ですね。"), engine="MV")
kasus("pembicara: nama di parameter, 【nama】 di pesan", PAR + "const w = JSON.parse(param['Voice List']).map(JSON.parse);\nconst wajah = (n, t) => { const m = t.match(/^【(.+?)】/); return m ? w.findIndex(x => x.speaker === m[1]) : -1; };\n" + W,
      {"Voice List": js([js({"speaker": "サヤ", "file": "saya"}), js({"speaker": "村長", "file": "son"})])}, pesan("【村長】\nおはようございます。") + pesan("【サヤ】\n今日はいい天気ですね。"), engine="MV")
kasus("pilihan: dibandingkan di kode", "$gameMessage.setChoices = function(p) { catat('batal', p.indexOf('やめる')); };", {}, pesan("どうしますか？") + c(102, ["入ってみる", "やめる"], 1, 0, 2, 0))
kasus("pilihan: penanda kunci", "$gameMessage.setChoices = function(p) { catat('kunci', p.map(x => x.includes('（不可）')).join()); };", {}, pesan("どうしますか？") + c(102, ["入ってみる", "扉を開ける（不可）"], 1, 0, 2, 0))
kasus("pilihan: syarat di teks", "$gameMessage.setChoices = function(p) { catat('syarat', p.map(x => (x.match(/if\\((.+?)\\)/) || [])[1]).join()); };", {}, pesan("どうしますか？") + c(102, ["入ってみるif(s[1])", "やめる"], 1, 0, 2, 0))
kasus("pilihan: disembunyikan menurut parameter", PAR + "$gameMessage.setChoices = function(p) { catat('sembunyi', p.indexOf(param['Hidden Choice'])); };", {"Hidden Choice": "秘密の部屋"}, pesan("どこへ行きますか？") + c(102, ["食堂", "秘密の部屋"], 1, 0, 2, 0))
kasus("pesan: penanda efek", "$gameMessage.pesan = function(t) { catat('efek', t.startsWith('[回想]')); };", {}, pesan("[回想]\nあの日のことを思い出した。"))

# ---------- gabungan: tampil dalam bahasa Indonesia dan tetap berfungsi ----------
G356 = "Game_Interpreter.prototype.pluginCommand = function(command, args) {\n%s\n};"
kasus("gabungan: jendela misi", PAR + "const q = JSON.parse(param['Quest List']).map(JSON.parse);\nconst kat = JSON.parse(param['Categories']);\n"
      "for (const x of q) { catat('kategori', kat.indexOf(x.category)); tampil(x.title); tampil(x.description); }\nkat.forEach(tampil);\n" + G356 % "  if (command === 'QuestAdd') catat('misi', q.findIndex(x => x.title === args.join(' ')));",
      {"Quest List": js([js({"title": "消えた指輪", "category": "メイン", "description": "指輪を探して村長に届けてください。"}), js({"title": "薬草集め", "category": "サブ", "description": "森で薬草を三つ集めてください。"})]), "Categories": js(["メイン", "サブ"])},
      c(356, "QuestAdd 薬草集め"), engine="MV")
kasus("gabungan: nama tokoh dan suara", PAR + "const s = JSON.parse(param['Voices']).map(JSON.parse);\n$gameMessage.pesan = function(t, n) { const v = s.find(x => x['名前'] === n); catat('suara', v ? v.file : ''); tampil(n); tampil(t); };",
      {"Voices": js([js({"名前": "サヤ", "file": "saya01"}), js({"名前": "村の人", "file": "mura"})])}, pesan("おはようございます。", "サヤ") + pesan("いらっしゃい。", "村の人"))
kasus("gabungan: kamus istilah", PAR + "const d = JSON.parse(param['Glossary']).map(JSON.parse);\nPluginManager.registerCommand('Uji', 'open', function(a) { const x = d.find(y => y.word === a.word); catat('istilah', !!x); if (x) { tampil(x.word); tampil(x.text); } });",
      {"Glossary": js([js({"word": "魔導石", "text": "魔力が込められた不思議な石です。"}), js({"word": "聖域", "text": "魔物が入れない場所のことです。"})])}, c(357, "Uji", "open", "", {"word": "聖域"}))
kasus("gabungan: menu dan syaratnya", "const daftar = [{ name: '図鑑', ok: true }, { name: '回想部屋', ok: false }];\nfor (const d of daftar) { this_draw(d.name); if (d.name === '回想部屋') catat('kunci', d.ok); }\nfunction this_draw(t) { tampil(t); }\nfunction addCommand(n, s) { tampil(n); catat('simbol', s); }\naddCommand('設定を開く', 'config');")
kasus("gabungan: warna pilihan", "$gameMessage.setChoices = function(p) { for (const x of p) { tampil(x); catat('warna', x === 'はい' ? 3 : x === 'いいえ' ? 2 : 0); } };", {}, pesan("本当によろしいですか？") + c(102, ["はい", "いいえ"], 1, 0, 2, 0))
kasus("baru: komentar JSON", ALIAS % "  if (k[0] === '設定' && k[1]) { const o = JSON.parse(k.slice(1).join('')); catat('set', o.x); tampil(o['文章']); }", {}, kom('設定\n{"x": 3, "文章": "静かな夜が続いている。"}'))
kasus("baru: komentar toLowerCase dan trim", ALIAS % "  const t = k[0].trim();\n  if (/^\\[自動\\]/.test(t)) catat('auto', t.length > 4 ? 1 : 0);", {}, kom("[自動]ドアを開ける処理"))
kasus("baru: tag note tanpa isi", "for (const i of $dataItems) if (i) { catat('khusus', !!i.meta['特別な道具']); tampil(i.name); }", {}, data={"Items.json": [None, dict(ITEM, note="<特別な道具>")]})
kasus("baru: note beberapa baris", "for (const i of $dataItems) if (i) { const m = i.note.match(/<追加説明>\\s*([\\s\\S]*?)\\s*<\\/追加説明>/); catat('note', !!m); }", {}, data={"Items.json": [None, dict(ITEM, note="<追加説明>\n古い時代に作られた剣です。\n</追加説明>")]})
kasus("baru: note daftar dipisah koma", PAR + "for (const i of $dataItems) if (i && i.meta['職業']) catat('job', i.meta['職業'].split(',').map(x => JSON.parse(param['Jobs']).indexOf(x)).join('/'));", {"Jobs": js(["戦士", "魔法使い", "盗賊"])},
      data={"Items.json": [None, dict(ITEM, note="<職業:戦士,盗賊>")]})
kasus("baru: variabel dari pilihan", "", {}, pesan("どこへ行きますか？") + c(102, ["港町", "王都"], 1, 0, 2, 0) + c(122, 7, 7, 0, 4, "'港町'") + pesan("\\V[7]へ向かいます。") + c(111, 12, "$gameVariables.value(7) == \"港町\"") + c(355, "tampil($gameVariables.value(7));"))
kasus("baru: switch dalam skrip", "", {}, c(355, "switch ($gameActors.actor(1).name()) {") + c(655, "case 'アキラ': catat('tokoh', 1); break;") + c(655, "default: catat('tokoh', 0); }"))
kasus("baru: parameter regex", PAR + "const rx = new RegExp(param['Name Pattern']);\n$gameMessage.pesan = function(t) { catat('nama', rx.test(t)); };", {"Name Pattern": "^【(.+)】"}, pesan("【サヤ】\nおはようございます。"), engine="MV")
kasus("baru: berkas CG dan judul", PAR + "for (const x of JSON.parse(param['CG List']).map(JSON.parse)) { catat('cg', ada('pictures', x.picture)); tampil(x.title); }", {"CG List": js([js({"title": "夕焼けの海辺で", "picture": "海辺の夕焼け風景"})])}, gambar=[("pictures", "海辺の夕焼け風景")])
kasus("baru: tokoh sama dengan nama gambar", PAR + "const w = JSON.parse(param['Stand']).map(JSON.parse);\n$gameMessage.pesan = function(t, n) { const x = w.find(y => y.name === n); catat('berdiri', x ? ada('pictures', x.image) : -1); tampil(n); };",
      {"Stand": js([js({"name": "サヤ", "image": "サヤ"}), js({"name": "村長", "image": "村長"})])}, pesan("おはようございます。", "サヤ") + pesan("いらっしゃい。", "村長"), gambar=[("pictures", "サヤ"), ("pictures", "村長")])
kasus("baru: tokoh sama dengan nama gambar di kode", "const w = { 'サヤ': 'サヤ' };\n$gameMessage.pesan = function(t, n) { catat('berdiri', w[n] ? ada('pictures', w[n]) : -1); tampil(n); };", {}, pesan("おはようございます。", "サヤ"), gambar=[("pictures", "サヤ")])
kasus("baru: nama di 「」", "const w = { 'サヤ': 1 };\n$gameMessage.pesan = function(t) { const m = t.match(/^(.+?)「/); catat('suara', m ? w[m[1]] || 0 : -1); };", {}, pesan("サヤ「おはようございます。」"), engine="MV")
kasus("baru: nama event dicari", "Game_Interpreter.prototype.dekat = function() { catat('event', $dataMap.events.findIndex(e => e && e.name === '村長')); };", {}, pesan("いらっしゃい。", "村長") + c(355, "this.dekat();"), data={"_nama": "村長"})
kasus("baru: jenis senjata di note", "for (const i of $dataItems) if (i && i.meta['WeaponType']) catat('jenis', $dataSystem.weaponTypes.indexOf(i.meta['WeaponType']));", {}, data={"Items.json": [None, dict(ITEM, note="<WeaponType:両手剣>")]})
kasus("baru: status menurut nama", PAR + "catat('status', $dataStates.findIndex(s => s && s.name === param['Poison State']));", {"Poison State": "猛毒"}, data={"States.json": [None, {"id": 1, "name": "戦闘不能", "note": ""}, {"id": 2, "name": "猛毒", "note": ""}]})


def tulis(p, isi):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(isi if isinstance(isi, str) else json.dumps(isi, ensure_ascii=False))


def buat(k, g):
    d = {"Items.json": [None, ITEM], "Actors.json": [None, {"id": 1, "name": "アキラ", "nickname": "", "profile": "", "note": ""}],
         "MapInfos.json": [None, {"id": 1, "name": "迷いの森"}], "CommonEvents.json": [None, {"id": 1, "name": "オープニング処理", "list": pesan("物語が始まります。") + c(0)}],
         "System.json": {"gameTitle": "森の物語", "elements": ["", "火炎", "氷結"], "skillTypes": ["", "魔法", "必殺技"], "weaponTypes": ["", "短剣", "両手剣"], "switches": ["", "扉が開いた"], "variables": [""] * 9,
                         "terms": {"basic": ["レベル"], "commands": ["戦う"], "params": ["最大体力"], "messages": {}}, "advanced": {"screenWidth": 1280, "fontSize": 28}}}
    d.update({n: v for n, v in k["data"].items() if n[0] != "_"})
    ev = {"id": 1, "name": k["data"].get("_nama", "EV001"), "note": k["data"].get("_note", ""), "pages": [{"list": pesan("静かな森に着きました。") + k["event"] + c(0)}]}
    d["Map001.json"] = {"displayName": "迷いの森", "note": "", "events": [None, ev]}
    for n, v in d.items():
        tulis(os.path.join(g, "data", n), v)
    mv = k["engine"] == "MV"
    tulis(os.path.join(g, "index.html"), "<html></html>")
    tulis(os.path.join(g, "js", "rpg_core.js" if mv else "rmmz_core.js"), "Utils.RPGMAKER_NAME = '%s';" % k["engine"])
    tulis(os.path.join(g, "js", "rpg_managers.js" if mv else "rmmz_managers.js"), "")
    tulis(os.path.join(g, "js", "plugins.js"), "var $plugins =\n[\n" + js({"name": k["plugin"], "status": True, "description": "", "parameters": k["param"]}) + "\n];\n")
    tulis(os.path.join(g, "js", "plugins", k["plugin"] + ".js"), k["kode"])
    for f, n in k["gambar"]:
        tulis(os.path.join(g, "img", f, n + ".png"), "x")


def jalan(g):
    r = subprocess.run([NODE, os.path.join(D, "perilaku_mv.js"), g], capture_output=True, text=True, timeout=30)
    return r.stdout.strip() if r.returncode == 0 else "GALAT " + r.stderr[-300:]


def satu(k, no, setuju):
    """-> (sama?, sebelum, sesudah, jumlah teks yang diterjemahkan). setuju: teks di Tinjau juga disetujui pengguna."""
    g = os.path.join(R, "input", f"g{no}{'b' if setuju else 'a'}")
    buat(k, g)
    awal = jalan(g)
    with contextlib.redirect_stdout(io.StringIO()):
        pr = P.siapkan_game(g)
        P.aksi_ekstrak(pr)
        x = P.muat_entries(pr)
        for e in x["entries"]:
            e["translation"] = terjemah(e["original"])
        P.simpan_teks(pr, x)
        if setuju and os.path.exists(pr.file_tinjau):
            t = P.baca_json(pr.file_tinjau)
            for e in t["entries"]:
                e.update(translation=terjemah(e["original"]), boleh=True)
            P.simpan_json(pr.file_tinjau, t)
        P.aksi_inject(pr, None)
    pesan_id = json.load(open(os.path.join(pr.root, "data", "Map001.json"), encoding="utf-8"))["events"][1]["pages"][0]["list"][1]["parameters"][0]
    assert not JP.search(pesan_id), "dialog biasa harus tetap diterjemahkan: " + pesan_id
    akhir = jalan(pr.root)
    if awal.startswith("GALAT") or akhir.startswith("GALAT"):
        return False, awal, akhir
    x, y = json.loads(awal), json.loads(akhir)
    laku = [[b for b in z if b[0] != "tampil"] for z in (x, y)]
    return laku[0] == laku[1] and len(x) == len(y) and not (setuju and any(b[1] for b in y if b[0] == "tampil")), awal, akhir


if __name__ == "__main__":
    if not NODE:
        print("  dilewati: node tidak ada"); print("LULUS"); sys.exit(0)
    pilih, gagal = sys.argv[2:], []
    for no, k in enumerate(KASUS):
        if pilih and not any(p in k["nama"] for p in pilih):
            continue
        for setuju in (False, True):
            try:
                sama, a, z = satu(k, no, setuju)
            except Exception as ex:
                sama, a, z = False, "", f"{type(ex).__name__}: {ex}"
            if not sama:
                gagal.append(k["nama"])
                print(f"  BEDA [{'semua disetujui' if setuju else 'biasa'}] {k['nama']}\n      sebelum {a}\n      sesudah {z}")
    n = len({x for x in gagal})
    print(f"  {len(KASUS)} game sintetis, {len(KASUS) - n} berperilaku sama setelah Inject, {n} berbeda")
    print("GAGAL" if gagal else "LULUS")
    sys.exit(1 if gagal else 0)
