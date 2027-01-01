"""Seperti tes_perilaku_rpgm.py, untuk RPG Maker XP, VX, dan VX Ace: skrip Ruby (buatan tes ini) mencocokkan teks persis di komentar,
note, skrip event, pilihan, dan nama. Setelah semua teks diterjemahkan dan di-Inject, yang terjadi harus sama.
Pakai: python tests/tes_perilaku_rgss.py <folder_kerja> [nama kasus ...]   (butuh ruby untuk mesin tiruannya; tanpa ruby dilewati)"""
import os, sys, re, json, shutil, io, contextlib, subprocess
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("NGERTI_UJI") or os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()
RUBY = shutil.which("ruby")
JP = re.compile(r"[\u3040-\u30ff\u3400-\u9fff々ー、。！？…]+")
SEMUA = ("VXAce", "VX", "XP")
KASUS = []


def terjemah(t):
    utuh = len(JP.findall(t)) == 1

    def kata(m):
        nama = utuh or t[m.start() - 1:m.start()] == "【"
        n = sum(ord(c) * (i + 7) for i, c in enumerate(m.group(0))) + (0 if nama else sum(map(ord, t)) * 31)
        return "Kata " + "".join("abcdefghijklmnoprstuvwy"[(n // 23 ** k) % 23] for k in range(5))
    return JP.sub(kata, t)


def kasus(nama, kode, event=(), barang=(("鉄の剣", "丈夫な剣です。", ""),), varian=SEMUA, gambar=()):
    for v in varian:
        KASUS.append(dict(nama=f"{v} {nama}", kode="# coding: utf-8\n" + kode + "\n", event=event, barang=barang, varian=v, gambar=gambar))


def kom(t):
    b = t.split("\n")
    return [[108, [b[0]]]] + [[408, [x]] for x in b[1:]]


def skrip(t):
    b = t.split("\n")
    return [[355, [b[0]]]] + [[655, [x]] for x in b[1:]]


def pesan(t):
    return lambda v: ([[101, [t.split("\n")[0]]]] + [[401, [x]] for x in t.split("\n")[1:]]) if v == "XP" else [[101, ["", 0, 0, 2]]] + [[401, [x]] for x in t.split("\n")]


GI = "class Game_Interpreter\n%s\nend"
KET = "目の前に大きな木がある。"
kasus("komentar: daftar penanda", "module HelpEX\n  MARK = ['ChoiceHelp', '選択肢ヘルプ']\nend\n" + GI % "  def komentar\n    catat('kotak', @comments.size - 1) if HelpEX::MARK.include?(@comments[0])\n  end", kom("選択肢ヘルプ\n" + KET))
kasus("komentar: when", GI % "  def komentar\n    case @comments[0]\n    when '会話開始' then catat('mulai')\n    when '会話終了' then catat('selesai')\n    end\n  end", kom("会話開始") + kom("会話終了"))
kasus("komentar: regex", GI % "  def komentar\n    catat('kotak') if @comments[0] =~ /^<字幕:(.+)>$/\n  end", kom("<字幕:遠くから鐘の音が聞こえる。>"))
kasus("komentar: perintah dan argumen", GI % "  def komentar\n    a = @comments[0].split(' ')\n    catat('gambar', [['左', '右'].index(a[1]), ada('Pictures', a[2])]) if a[0] == '立ち絵表示'\n  end", kom("立ち絵表示 右 笑顔"), gambar=[("Pictures", "笑顔")])
kasus("note: isi tag dibandingkan", "$data_items.each { |i| catat('barang', i.id) if i && i.note[/<分類:(.+?)>/] && $1 == '武器' }", barang=(("鉄の剣", "丈夫な剣です。", "<分類:武器>"),), varian=SEMUA[:2])
kasus("note: nama barang jadi rujukan", "$data_items.each { |i| catat('resep', $data_items.index { |x| x && x.name == $1 }) if i && i.note =~ /<合成:(.+?)>/ }", barang=(("鉄の剣", "丈夫な剣です。", "<合成:回復薬>"), ("回復薬", "体力を回復する薬です。", "")), varian=SEMUA[:2])
kasus("skrip: barang menurut nama", "", skrip("catat('barang', $data_items.index { |i| i && i.name == '回復薬' })"), barang=(("鉄の剣", "丈夫な剣です。", ""), ("回復薬", "体力を回復する薬です。", "")))
kasus("skrip: switch menurut nama", "", skrip("catat('switch', $data_system.switches.index('扉が開いた'))"))
kasus("kode: tabel toko menurut nama", "TOKO = [['回復薬', 3], ['鉄の剣', 1]]\nTOKO.each { |n, h| catat('toko', $data_items.index { |i| i && i.name == n }) }", barang=(("鉄の剣", "丈夫な剣です。", ""), ("回復薬", "体力を回復する薬です。", "")))
kasus("syarat: variabel teks", "", skrip("$game_variables[5] = '赤い鍵'") + [[111, [12, "$game_variables[5] == '赤い鍵'"]]])
kasus("syarat: variabel teks diperiksa skrip", "", lambda v: skrip("$game_variables[5] = '赤い鍵'") + pesan("\\V[5]を手に入れた。")(v) + skrip("catat('pintu') if $game_variables[5] == '赤い鍵'"))
kasus("syarat: variabel teks diperiksa kode", GI % "  def periksa\n    catat('pintu', $game_variables[5] == '赤い鍵')\n  end", lambda v: skrip("$game_variables[5] = '赤い鍵'") + pesan("\\V[5]を手に入れた。")(v) + skrip("periksa"))
kasus("syarat: nama tokoh (111)", "", [[111, [4, 1, 1, "アキラ"]]])
kasus("syarat: ganti nama lalu diperiksa", "", [[320, [1, "勇者アキラ"]], [111, [4, 1, 1, "勇者アキラ"]]])
kasus("kode: nama tokoh dibandingkan", "catat('tokoh', $game_actors[1].name == 'アキラ')")
kasus("kode: nama peta", "catat('peta', $data_mapinfos[1].name == '迷いの森')")
kasus("kode: nama peta tampil", "catat('peta', $map.display_name == '迷いの森')", varian=SEMUA[:1])
kasus("kode: elemen menurut nama", "catat('elemen', $data_system.elements.index('火炎'))")
kasus("kode: jenis jurus menurut nama", "catat('jenis', $data_system.skill_types.index('必殺技'))", varian=SEMUA[:1])
kasus("kode: common event menurut nama", "catat('ce', $data_common_events.index { |x| x && x.name == 'オープニング処理' })")
kasus("pesan: wajah menurut 【nama】", "MUKA = { 'サヤ' => 1, '村長' => 2 }\n" + GI % "  def pesan(t)\n    catat('wajah', t =~ /^【(.+?)】/ ? MUKA[$1] : -1)\n  end", lambda v: pesan("【村長】\nおはようございます。")(v) + pesan("【サヤ】\n今日はいい天気ですね。")(v))
kasus("pesan: penanda efek", GI % "  def pesan(t)\n    catat('efek', t.start_with?('[回想]'))\n  end", lambda v: pesan("[回想]\nあの日のことを思い出した。")(v))
kasus("pilihan: dibandingkan di kode", GI % "  def pilihan(p)\n    catat('batal', p.index('やめる'))\n  end", lambda v: pesan("どうしますか？")(v) + [[102, [["入ってみる", "やめる"], 2]]])
kasus("pilihan: warna dari tabel", "WARNA = { 'はい' => 3, 'いいえ' => 2 }\n" + GI % "  def pilihan(p)\n    p.each { |x| catat('warna', WARNA[x] || 0); tampil(x) }\n  end", lambda v: pesan("どうしますか？")(v) + [[102, [["はい", "いいえ"], 2]]])
kasus("kode: gambar menurut nama", "GAMBAR = { :file => '夜の学校の風景写真', :text => '静かな夜の学校です。' }\ncatat('gambar', ada('Pictures', GAMBAR[:file]))\ntampil(GAMBAR[:text])", gambar=[("Pictures", "夜の学校の風景写真")])
kasus("kode: misi dicari menurut judul", "MISI = [{ :title => '薬草集め', :desc => '森で薬草を三つ集めてください。' }, { :title => '迷子の猫', :desc => '村で迷子の猫を探してください。' }]\n"
      "def misi(t)\n  catat('misi', MISI.index { |m| m[:title] == t })\nend\nMISI.each { |m| tampil(m[:desc]) }", skrip("misi('迷子の猫')"))

# ---------- kasus kedua: gaya skrip lain ----------
kasus("baru: tag note beberapa baris", "$data_items.each { |i| catat('note', !!(i.note =~ /<追加説明>(.*?)<\\/追加説明>/m)) if i }", barang=(("鉄の剣", "丈夫な剣です。", "<追加説明>\n古い時代に作られた剣です。\n</追加説明>"),), varian=SEMUA[:2])
kasus("baru: daftar kategori", "KATEGORI = ['素材', '貴重品']\n$data_items.each { |i| catat('kategori', KATEGORI.index(i.note[/<カテゴリ:(.+?)>/, 1])) if i }\nKATEGORI.each { |x| tampil(x) if false }", barang=(("鉄の剣", "丈夫な剣です。", "<カテゴリ:貴重品>"),), varian=SEMUA[:2])
kasus("baru: konstanta penanda", "TANDA = '◆会話'\n" + GI % "  def komentar\n    catat('mulai') if @comments[0].index(TANDA) == 0\n  end", kom("◆会話 静かな夜の部屋"))
kasus("baru: nama di 「」", "SUARA = { 'サヤ' => 'saya' }\n" + GI % "  def pesan(t)\n    catat('suara', t =~ /\\A(.+?)「/ ? SUARA[$1] : -1)\n  end", lambda v: pesan("サヤ「おはようございます。」")(v))
kasus("baru: tokoh dan nama gambar sama", "BERDIRI = { 'サヤ' => 'サヤ' }\n" + GI % "  def pesan(t)\n    catat('berdiri', t =~ /^【(.+?)】/ ? ada('Pictures', BERDIRI[$1].to_s) : -1)\n  end", lambda v: pesan("【サヤ】\nおはようございます。")(v), gambar=[("Pictures", "サヤ")])
kasus("baru: %w", "WARNA = %w[はい いいえ]\n" + GI % "  def pilihan(p)\n    catat('warna', p.map { |x| WARNA.index(x) })\n  end", lambda v: pesan("どうしますか？")(v) + [[102, [["はい", "いいえ"], 2]]])
kasus("baru: simbol", "POSISI = { :左側 => 1, :右側 => 2 }\ncatat('posisi', POSISI[:右側])\ndef cari(n) $data_items.find { |i| i && i.name == n }; end", skrip("catat('barang', cari('鉄の剣').id)"))
kasus("baru: when di skrip event", "", skrip("case $game_actors[1].name\nwhen 'アキラ' then catat('tokoh', 1)\nelse catat('tokoh', 0)\nend"))


def jalan(daftar):
    r = subprocess.run([RUBY, os.path.join(D, "perilaku_rgss.rb"), "jalan"] + daftar, capture_output=True, text=True, timeout=60, encoding="utf-8")
    return r.stdout.strip().split("\n") if r.returncode == 0 else ["GALAT " + r.stderr[-300:]] * len(daftar)


def olah(g):
    with contextlib.redirect_stdout(io.StringIO()) as log:
        pr = P.siapkan_game(g)
        P.aksi_ekstrak(pr)
        x = P.muat_entries(pr) or {"entries": []}
        for e in x["entries"]:
            e["translation"] = terjemah(e["original"])
        P.simpan_teks(pr, x)
        if os.path.exists(pr.file_tinjau):
            t = P.baca_json(pr.file_tinjau)
            for e in t["entries"]:
                e.update(translation=terjemah(e["original"]), boleh=True)
            P.simpan_json(pr.file_tinjau, t)
        P.aksi_inject(pr, None)
    return log.getvalue()


if __name__ == "__main__":
    if not RUBY:
        print("  dilewati: ruby tidak ada"); print("LULUS"); sys.exit(0)
    pilih = [k for k in KASUS if not sys.argv[2:] or any(p in k["nama"] for p in sys.argv[2:])]
    spek = []
    for no, k in enumerate(pilih):
        g = k["dir"] = os.path.join(R, "input", f"g{no}")
        os.makedirs(os.path.join(g, "Data"))
        open(os.path.join(g, "Game.exe"), "wb").close()
        for f, n in k["gambar"]:
            os.makedirs(os.path.join(g, "Graphics", f), exist_ok=True)
            open(os.path.join(g, "Graphics", f, n + ".png"), "wb").close()
        ev = k["event"](k["varian"]) if callable(k["event"]) else list(k["event"])
        spek.append(dict(dir=os.path.join(g, "Data"), varian=k["varian"], kode=k["kode"], barang=k["barang"], event=pesan("静かな森に着きました。")(k["varian"]) + ev + [[0, []]]))
    P.simpan_json(os.path.join(R, "spek.json"), spek)
    subprocess.run([RUBY, os.path.join(D, "perilaku_rgss.rb"), "buat", os.path.join(R, "spek.json")], check=True, timeout=60)
    awal = jalan([k["dir"] for k in pilih])
    galat = {}
    for no, k in enumerate(pilih):
        try:
            olah(k["dir"])
        except Exception as ex:
            galat[no] = f"GALAT {type(ex).__name__}: {ex}"
    akhir, gagal = jalan([k["dir"] for k in pilih]), 0
    for no, (k, a, z) in enumerate(zip(pilih, awal, akhir)):
        z = galat.get(no, z)
        ok = not (a.startswith("GALAT") or z.startswith("GALAT"))
        if ok:
            x, y = json.loads(a), json.loads(z)
            ok = [b for b in x if b[0] != "tampil"] == [b for b in y if b[0] != "tampil"] and len(x) == len(y) and not any(b[1] for b in y if b[0] == "tampil")
        if not ok:
            gagal += 1
            print(f"  BEDA {k['nama']}\n      sebelum {a}\n      sesudah {z}")
    print(f"  {len(pilih)} game sintetis, {len(pilih) - gagal} berperilaku sama setelah Inject, {gagal} berbeda")
    print("GAGAL" if gagal else "LULUS")
    sys.exit(1 if gagal else 0)
