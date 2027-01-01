"""Buat 3 game sintetis (NScripter, Artemis, BGI) di folder argv[1]."""
import os, sys, struct, hashlib, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PENERJEMAH_ROOT", sys.argv[1])
import penerjemah as P

R = os.path.abspath(sys.argv[1])
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R)

# ---------------- NScripter (nscript.dat)
ns = """;mode800
*define
caption "テストゲーム　第一章"
rmenu "セーブ",save,"ロード",load,"終了",end
savenumber 9
game
*start
bg "bg\\room.png",1
春香「おはよう、先輩！@
今日は#ff0000いい天気#ffffffですね」\\
`(already english line)\\
mov $1,"変数文字列"
select "学校へ行く",*school,"家にいる",*home
lsp 5,":s/24,24,0;#ffffffセーブ画面",10,10
*school
;コメント「無視」
ここは学校だ。!w500@
誰もいない……\\
goto *end
*home
家で$1を待つ。\\
*end
end
"""
g = os.path.join(R, "NsGame"); os.makedirs(g)
open(os.path.join(g, "nscript.dat"), "wb").write(bytes(b ^ 0x84 for b in ns.replace("\n", "\r\n").encode("cp932")))
open(os.path.join(g, "arc.nsa"), "wb").write(b"\0\0\0\0\0\0")

# ---------------- Artemis (root.pfs pf8 + root.pfs.000 override)
def pf8(files):
    names = [(k, k.replace("/", "\\").encode()) for k in files]
    isz = 4 + sum(4 + len(n) + 12 for _, n in names)
    pos, idx = 7 + isz, bytearray(struct.pack("<I", len(names)))
    for k, n in names:
        idx += struct.pack("<I", len(n)) + n + struct.pack("<III", 0, pos, len(files[k])); pos += len(files[k])
    key = hashlib.sha1(bytes(idx)).digest()
    out = bytearray(b"pf8" + struct.pack("<I", isz) + idx)
    for k, _ in names:
        out += bytes(b ^ key[i % 20] for i, b in enumerate(files[k]))
    return bytes(out)

ast_lama = 'astver = 2.0\nast = {\n\tblock_00000 = {\n\t\ttext = { ja = { { "古い版" } } },\n\t},\n}\n'
ast = '''astver = 2.0
-- komentar
ast = {
	block_00000 = {
		{"bg", file="bg01"},
		text = {
			vo = {{"vo", file="v001", ch="har"}},
			ja = {
				{
					name = {"春香"},
					"「おはよう、",
					{"rt2"},
					"先輩！」",
				},
			},
		},
		linknext = "block_00001",
	},
	block_00001 = {
		text = {
			ja = {
				{
					name = {"har", "春香"},
					{"ruby", text="せんぱい"}, "先輩", {"/ruby"}, "は",
					{"exfont", size=40}, "大きい", {"/exfont"},
					"です。",
				},
				{ "地の文\\"引用\\"です。" },
			},
		},
		{"select", ja={"右へ行く", "左へ行く"}},
	},
}
'''
g = os.path.join(R, "ArtGame"); os.makedirs(g)
open(os.path.join(g, "root.pfs"), "wb").write(pf8({"script/main.ast": ast_lama.encode(), "system/ui.lua": b"x=1"}))
open(os.path.join(g, "root.pfs.000"), "wb").write(pf8({"script/main.ast": ast.encode()}))
open(os.path.join(g, "Artemis.exe"), "wb").write(b"MZ")

# ---------------- BGI (ARC20, satu skrip polos, satu skrip DSC)
def skrip_bgi():
    strs, code = [], bytearray()
    def S(t):
        strs.append(t); return len(strs) - 1
    ops = []
    def push(i): ops.append(("p", i))
    def op(o, *args): ops.append(("o", o, args))
    nm, m1 = S("春香"), S("「おはよう、先輩」")
    push(nm); push(m1); op(0x140)
    op(0x00, 3); op(0x08, 0)                       # push int 3 (jebakan) lalu opcode lain
    push(S("静かな朝だった。")); op(0x140)
    push(S("学校へ")); push(S("家へ")); push(S("_SelectEx")); op(0x1C)
    push(S("bg01")); push(S("_LoadBg")); op(0x1C)    # nama berkas & fungsi: bukan teks
    push(nm); push(S("「行こう」")); op(0x143)
    op(0x1B)
    # tata letak: kode lalu kolam string
    clen = sum(8 if o[0] == "p" else 4 + 4 * len(o[2]) for o in ops)
    pool, alamat = bytearray(), []
    for t in strs:
        alamat.append(clen + len(pool)); pool += t.encode("cp932") + b"\0"
    for o in ops:
        if o[0] == "p":
            code += struct.pack("<II", 3, alamat[o[1]])
        else:
            code += struct.pack("<I", o[1]) + b"".join(struct.pack("<I", a) for a in o[2])
    return P.BGI_SKRIP + struct.pack("<I", 4) + bytes(code) + bytes(pool)

def dsc_kemas(data):
    """Encoder uji: 255 literal kedalaman 8 + literal 255 & kode cocok (panjang 3) kedalaman 9."""
    depth = {i: 8 for i in range(255)}; depth[255] = 9; depth[256 + 1] = 9
    magic = 0x5344 << 16; key0 = key = 0x12345678
    enc = bytearray()
    for i in range(512):
        v0 = (20021 * (key & 0xffff)) & 0xffffffff
        v1 = ((magic | (key >> 16)) * 20021 + key * 346) & 0xffffffff
        v1 = (v1 + (v0 >> 16)) & 0xffff
        key = ((v1 << 16) + (v0 & 0xffff) + 1) & 0xffffffff
        enc.append((depth.get(i, 0) + (v1 & 0xff)) & 0xff)
    # jalur bit tiap kode: bangun pohon yang sama dengan dekoder (uraikan header palsu)
    kodes = sorted((d, c) for c, d in depth.items())
    simpul, letak, nxt, perlu, kd, sisi, n = {}, [[0], []], 1, 1, 0, 0, 0
    while n < len(kodes):
        cur, sisi = sisi, sisi ^ 1; ada = 0
        while n < len(kodes) and kodes[n][0] == kd:
            simpul[letak[cur][ada]] = kodes[n][1]; ada += 1; n += 1
        buat = perlu - ada; letak[sisi] = [0] * (buat * 2)
        for i in range(buat):
            letak[sisi][2*i], letak[sisi][2*i+1] = nxt, nxt + 1; simpul[letak[cur][ada+i]] = (nxt, nxt + 1); nxt += 2
        kd += 1; perlu = buat * 2
    jalur = {}
    def dfs(i, b):
        v = simpul[i]
        if isinstance(v, tuple): dfs(v[0], b + "0"); dfs(v[1], b + "1")
        else: jalur[v] = b
    dfs(0, "")
    bits, tok, i = [], 0, 0
    while i < len(data):
        m = None
        if i >= 2:
            for off in range(2, min(i, 4097) + 1):
                if data[i - off:i - off + 3] == data[i:i + 3] and i + 3 <= len(data):
                    m = off; break
        if m:
            bits.append(jalur[257] + format(m - 2, "012b")); i += 3
        else:
            bits.append(jalur[data[i]]); i += 1
        tok += 1
    s = "".join(bits); s += "0" * (-len(s) % 8)
    body = int(s, 2).to_bytes(len(s) // 8, "big") if s else b""
    return b"DSC FORMAT 1.00\0" + struct.pack("<IIII", key0, len(data), tok, 0) + bytes(enc) + body

def arc20(files):
    idx, data = bytearray(), bytearray()
    for nama, b in files:
        e = bytearray(0x80); nb = nama.encode("cp932"); e[:len(nb)] = nb
        struct.pack_into("<II", e, 0x60, len(data), len(b)); e[0x70:0x74] = b"\x11\x22\x33\x44"
        idx += e; data += b
    return P.BGI_ARC2 + struct.pack("<I", len(files)) + bytes(idx) + bytes(data)

s1 = skrip_bgi()
s2 = skrip_bgi().replace("静かな朝だった。".encode("cp932"), "賑やかな夜だった".encode("cp932"))
g = os.path.join(R, "BgiGame"); os.makedirs(g)
open(os.path.join(g, "data01000.arc"), "wb").write(arc20([("s01", s1), ("s02", dsc_kemas(s2)), ("bg01", b"CompressedBG___" + b"\x99" * 50)]))
open(os.path.join(g, "sysgrp.arc"), "wb").write(arc20([("sys", b"\x00" * 40)]))
open(os.path.join(g, "BGI.exe"), "wb").write(b"MZ")


# ---------------- WillPlus (Rio.arc nama 12 byte: s01 V1 polos, s02 V3 terenkripsi + 1 .ws2 lepas)
def ws2(v3):
    S = lambda t: t.encode("cp932") + b"\0"
    I = lambda *a: [("op",) + a]
    prog = [
        ("i", 0x15, [S("%LC春香")] + ([b"\0"] if v3 else [])),
        ("i", 0x14, [struct.pack("<I", 1), S("char"), S("「おはよう、先輩」%K%P")] + ([b"\1"] if v3 else [])),
        ("i", 0x02, [("A", "L1")]),
        ("i", 0x14, [struct.pack("<I", 2), S(""), S("静かな朝。\\n二行目%K%P")] + ([b"\1"] if v3 else [])),
        ("L", "L1"),
        ("i", 0x0F, [b"\2", b"\1\0", S("学校へ"), b"\0", b"\0\0", bytes([0x06]), ("A", "L2"),
                     b"\2\0", S("家へ"), b"\0", b"\0\0", bytes([0x06]), ("A", "L3")]),
        ("L", "L2"),
        ("i", 0x14, [struct.pack("<I", 3), S(""), S("学校に着いた%K%P")] + ([b"\1"] if v3 else [])),
        ("L", "L3"),
        ("i", 0x01, [b"\1", b"\0\0", b"\0\0\0\0", ("A", "L1"), ("A", "L2")]),
        ("i", 0x15, [S("%LF春香")] + ([b"\0"] if v3 else [])),
        ("i", 0x14, [struct.pack("<I", 4), S(""), S("「行こう」%K%P")] + ([b"\1"] if v3 else [])),
        ("i", 0x07, [S("bgm01")]),
        ("i", 0xFF, []),
    ]
    out, lab, fix = bytearray(), {}, []
    for it in prog:
        if it[0] == "L":
            lab[it[1]] = len(out); continue
        out.append(it[1])
        for x in it[2]:
            if isinstance(x, tuple):
                fix.append((len(out), x[1])); out += b"\0\0\0\0"
            else:
                out += x
    for p, l in fix:
        struct.pack_into("<I", out, p, lab[l])
    out += b"\0" * 8
    return bytes(out), lab

def will_arc(groups, nlen):
    hdr = struct.pack("<I", len(groups)); tabs = []; pos = 4 + 12 * len(groups)
    tablen = sum(len(fs) for _, fs in groups) * (nlen + 8)
    data_pos = pos + tablen; data = bytearray(); tab = bytearray()
    for ext, fs in groups:
        hdr += ext.encode().ljust(4, b"\0") + struct.pack("<II", len(fs), pos + len(tab))
        for nm, b in fs:
            tab += nm.encode().ljust(nlen, b"\0") + struct.pack("<II", len(b), data_pos + len(data)); data += b
    return hdr + tab + data

g = os.path.join(R, "WillGame"); os.makedirs(g)
w1, _ = ws2(False); w3, _ = ws2(True)
w3e = w3.translate(P._ROL2)
open(os.path.join(g, "Rio.arc"), "wb").write(will_arc([("WS2", [("s01", w1), ("s02", w3e)]), ("OGG", [("bgm01", b"OggS" + b"\5" * 30)])], 12))
open(os.path.join(g, "extra.ws2"), "wb").write(ws2(False)[0].replace("静かな朝".encode("cp932"), "暗い夜だ".encode("cp932")))
open(os.path.join(g, "AdvHD.exe"), "wb").write(b"MZ")


# ---------------- Siglus (Scene.pck, kunci exe, LZSS asli dengan referensi mundur)
def lz_kemas(src):
    out = bytearray(8); i = 0; n = len(src)
    while i < n:
        fl = 0; grp = bytearray()
        for b in range(8):
            if i >= n: break
            best = (0, 0)
            for off in range(1, min(i, 0xfff) + 1):
                l = 0
                while l < 17 and i + l < n and src[i - off + l] == src[i + l]: l += 1
                if l > best[0]: best = (l, off)
                if l == 17: break
            if best[0] >= 2:
                tok = (best[1] << 4) | (best[0] - 2); grp += struct.pack("<H", tok); i += best[0]
            else:
                fl |= 1 << b; grp.append(src[i]); i += 1
        out.append(fl); out += grp
    struct.pack_into("<II", out, 0, len(out), n)
    return bytes(out)

def sig_dat(strs, seed):
    import random
    rnd = random.Random(seed)
    kode = bytes(rnd.randrange(4) for _ in range(200 + seed * 37))
    blob = bytearray(); idx = bytearray(); pos = 0
    for i, s in enumerate(strs):
        k = (0x7087 * i) & 0xffff
        idx += struct.pack("<ii", pos, len(s)); pos += len(s)
        for ch in s: blob += struct.pack("<H", ord(ch) ^ k)
    h = [0] * 33; h[0] = 132
    p = 132
    h[1], h[2] = p, len(kode); p += len(kode)
    h[3], h[4] = p, len(strs); p += len(idx)
    h[5], h[6] = p, len(strs); p += len(blob)
    lab = struct.pack("<3i", 10, 20, 30)
    h[7], h[8] = p, 3; p += len(lab)
    h[29], h[30] = p, 0
    return struct.pack("<33i", *h) + kode + idx + bytes(blob) + lab

def sig_pck(scenes, kunci):
    nama = [n for n, _ in scenes]
    blobs = []
    for _, d in scenes:
        b = P._xor_ulang(lz_kemas(d), P.SIG_MUDAH)
        if kunci: b = P._xor_ulang(b, kunci)
        blobs.append(b)
    h = [0] * 23; h[0] = 92
    p = 92 + 16
    nidx = bytearray(); nblob = bytearray(); u = 0
    for n in nama: nidx += struct.pack("<ii", u, len(n)); u += len(n); nblob += n.encode("utf-16-le")
    h[13], h[14] = p, len(nama); p += len(nidx)
    h[15], h[16] = p, len(nama); p += len(nblob)
    didx = bytearray(); q = 0
    for b in blobs: didx += struct.pack("<II", q, len(b)); q += len(b)
    h[17], h[18] = p, len(nama); p += len(didx)
    h[19] = p; h[20] = len(nama); h[21] = 1 if kunci else 0
    return struct.pack("<23i", *h) + b"\0" * 16 + nidx + nblob + didx + b"".join(blobs)

def siglus_game(folder, kunci):
    g = os.path.join(R, folder); os.makedirs(g)
    sc = []
    for i in range(8):
        strs = ["bg_school", "01.プロローグ", "春香", f"「おはよう、先輩！第{i}話」", "ＭＳ ゴシック",
                "静かな朝だった。\r\n鳥が鳴いている。", "【春香】", "「行こう」", "選択肢一", "ui_button_ok", "学校へ行く"]
        sc.append((f"{i:02d}_scene", sig_dat(strs * (1 + i % 3), i)))
    open(os.path.join(g, "Scene.pck"), "wb").write(sig_pck(sc, kunci))
    open(os.path.join(g, "Gameexe.dat"), "wb").write(b"\0" * 16)
    open(os.path.join(g, "SiglusEngine.exe"), "wb").write(b"MZ")

siglus_game("SigGame", bytes.fromhex("a1b2c3d4e5f60718293a4b5c6d7e8f90"))
siglus_game("SigPolos", None)


# ---------------- KiriKiri Z .scn (PSB) di data.xp3 (mdf) + .scn lepas
def psb_nama_mentah(names):
    names = sorted(names)
    # trie larik ganda: anak = a[induk] + byte, b[anak] = induk, c[k] = simpul ujung (byte 0)
    a, b = {0: 0}, {0: 0}; terpakai = {0}; anak = {}
    import collections
    tree = collections.OrderedDict()
    def ins(path):
        node = tree
        for ch in path: node = node.setdefault(ch, {})
    for n in names: ins(list(n.encode()) + [0])
    ujung = {}
    def susun(node, idx, prefix):
        kids = sorted(node)
        base = 1
        while any((base + k) in terpakai for k in kids): base += 1
        a[idx] = base
        for k in kids:
            terpakai.add(base + k); b[base + k] = idx
        for k in kids:
            if k == 0: ujung[bytes(prefix)] = base + k; a[base + k] = 0
            else: susun(node[k], base + k, prefix + [k])
    susun(tree, 0, [])
    n = max(terpakai) + 1
    A = [a.get(i, 0) for i in range(n)]; B = [b.get(i, 0) for i in range(n)]
    C = [ujung[x.encode()] for x in names]
    o = bytearray()
    for arr in (A, B, C): P._psb_tulis_arr(o, arr)
    return names, bytes(o)

def scn_buat(old=False):
    names, nm_raw = psb_nama_mentah(["scenes", "texts", "selects", "text", "language", "label", "speed"])
    K = lambda k: names.index(k)
    S = lambda s: ("s", s)
    if old:
        texts = [("l", [S("春香"), S("ハルカ"), S("「古い形式」"), ("i", 1)]), ("l", [("nul",), ("nul",), S("地の文です。")])]
    else:
        texts = [("l", [S("春香"), ("l", [("l", [("nul",), S("「おはよう」\\n二行目"), ("i", 9), S("「おはよう」二行目")])]), ("nul",)]),
                 ("l", [("nul",), ("l", [("l", [("nul",), S("静かな朝。"), ("i", 5), S("静かな朝。")])]), ("nul",)]),
                 ("l", [S("春香"), ("l", [("l", [("nul",), S("「行こう」"), ("i", 5), S("「行こう」")])]), ("nul",)])]
    sc = ("d", [K("label"), K("selects"), K("speed"), K("texts")],
          [S("*start"), ("l", [("d", [K("language"), K("text")], [("l", [("d", [K("text")], [S("学校へ")])]), S("学校へ")])]),
           ("f", 0x1e, struct.pack("<f", 1.5)), ("l", texts)])
    root = ("d", [K("scenes")], [("l", [sc])])
    kep = bytearray(b"PSB\0" + struct.pack("<HHI", 3, 0, 44) + b"\0" * 28 + b"\xaa\xbb\xcc\xdd")
    chunk = bytearray(); P._psb_tulis_arr(chunk, [0]); clen = len(chunk); P._psb_tulis_arr(chunk, [9]); cd = len(chunk); chunk += b"CHUNKDATA"
    doc = {"kepala": bytes(kep), "nama_mentah": nm_raw, "chunk_mentah": bytes(chunk), "clen": clen, "cdat": cd, "nama": names, "akar": root}
    return P.psb_tulis(doc)

g = os.path.join(R, "KrScnGame"); os.makedirs(g)
s1 = scn_buat(); s2 = scn_buat(old=True)
assert P.psb_tulis(P.psb_baca(s1)) == s1, "PSB pulang-pergi tidak identik"
mdf = b"mdf\0" + struct.pack("<I", len(s1)) + __import__("zlib").compress(s1)
P.xp3_tulis(os.path.join(g, "data.xp3"), {"scenario/first.ks.scn": mdf, "image/bg.png": b"\x89PNG...",
    "scenario/kag.ks": "*start|開始\r\n[cm]\r\n【春香】\r\n「こんにちは」[l][r]\r\n今日はいい天気だ。[p]\r\n".encode("cp932")})
os.makedirs(os.path.join(g, "scenario"))
open(os.path.join(g, "scenario", "old.ks.scn"), "wb").write(s2)
open(os.path.join(g, "krkr.exe"), "wb").write(b"MZ")


# ---------------- CatSystem2 (scene.int terenkripsi + exe dengan resource password)
def cst_buat(strs, kom=True):
    addr = bytearray(); blob = bytearray()
    for t, s in strs:
        addr += struct.pack("<I", len(blob)); blob += bytes([1, t]) + s.encode("cp932") + b"\0"
    inner = bytearray(16) + addr + blob
    struct.pack_into("<IIII", inner, 0, len(inner) - 16, 0, 0, len(addr))
    inner = bytes(inner)
    if kom:
        import zlib; z = zlib.compress(inner)
        return b"CatScene" + struct.pack("<II", len(z), len(inner)) + z
    return b"CatScene" + struct.pack("<II", 0, len(inner)) + inner

def pe_buat(res):  # res: {(tipe, nama): data}
    tipe = sorted({t for t, _ in res}, key=str)
    # susun direktori resource
    dirs = bytearray(); strs = bytearray(); data = bytearray()
    # tata letak: root dir, dir tipe, dir nama, data entry, string nama, data
    n_t = len(tipe)
    root_sz = 16 + 8 * n_t
    lvl2 = []; off = root_sz
    for t in tipe:
        nms = sorted(n for tt, n in res if tt == t); lvl2.append((t, nms, off)); off += 16 + 8 * len(nms)
    lvl3 = {}; 
    for t, nms, _ in lvl2:
        for n in nms: lvl3[(t, n)] = off; off += 16 + 8
    dent = {}
    for k in lvl3: dent[k] = off; off += 16
    sofs = {}
    for w in tipe + [n for _, n in res]:
        if w not in sofs and isinstance(w, str): sofs[w] = off; off += 2 + 2 * len(w)
    dofs = {}
    for k, v in res.items():
        off = (off + 3) & ~3; dofs[k] = off; off += len(v)
    sec = bytearray(off)
    def dirh(p, nn, ni): struct.pack_into("<IIHHHH", sec, p, 0, 0, 0, 0, nn, ni)
    dirh(0, n_t, 0)
    for i, (t, nms, o) in enumerate(lvl2):
        struct.pack_into("<II", sec, 16 + 8 * i, t if isinstance(t, int) else 0x80000000 | sofs[t], 0x80000000 | o)
        dirh(o, len(nms), 0)
        for j, n in enumerate(nms):
            struct.pack_into("<II", sec, o + 16 + 8 * j, 0x80000000 | sofs[n], 0x80000000 | lvl3[(t, n)])
    RVA = 0x1000
    for k, o in lvl3.items():
        dirh(o, 0, 1); struct.pack_into("<II", sec, o + 16, 0x411, dent[k])
        struct.pack_into("<IIII", sec, dent[k], RVA + dofs[k], len(res[k]), 0, 0)
    for w, o in sofs.items():
        struct.pack_into("<H", sec, o, len(w)); sec[o + 2:o + 2 + 2 * len(w)] = w.encode("utf-16-le")
    for k, o in dofs.items(): sec[o:o + len(res[k])] = res[k]
    hdr = bytearray(0x200)
    hdr[0:2] = b"MZ"; struct.pack_into("<I", hdr, 0x3C, 0x40)
    hdr[0x40:0x44] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", hdr, 0x44, 0x14C, 1, 0, 0, 0, 224, 0x102)
    opt = 0x58; struct.pack_into("<H", hdr, opt, 0x10B)
    struct.pack_into("<II", hdr, opt + 96 + 16, RVA, len(sec))
    sh = opt + 224
    hdr[sh:sh + 8] = b".rsrc\0\0\0"
    struct.pack_into("<IIII", hdr, sh + 8, len(sec), RVA, len(sec), 0x200)
    return bytes(hdr) + bytes(sec)

def kif_enk(files, pw):
    kunci = P.cs2_kunci_password(pw)
    n = len(files) + 1
    idx = bytearray(n * 0x48)
    idx[0:12] = b"__key__.dat\0"
    seed = 0x12345678; struct.pack_into("<I", idx, 0x44, seed)
    mt = P._MT(seed); bf = P.Blowfish(struct.pack("<I", mt.acak()))
    pos = 8 + n * 0x48; data = bytearray()
    for i, (nm, b) in enumerate(files, 1):
        mt.benih((kunci + i) & 0xffffffff); nk = mt.acak()
        # acak nama: kebalikan _cs2_nama
        k = ((nk >> 24) + (nk >> 16) + (nk >> 8) + nk) & 0xff; enc = bytearray()
        for c in nm.encode("cp932"):
            j = P._CS2_ABJAD.find(chr(c))
            if j != -1:
                # cari karakter asal yang setelah dekripsi menjadi c
                for cand in range(52):
                    jj = cand - k % 0x34
                    if jj < 0: jj += 0x34
                    if P._CS2_ABJAD[0x33 - jj] == chr(c): c = ord(P._CS2_ABJAD[cand]); break
            enc.append(c); k += 1
        p = i * 0x48; idx[p:p + len(enc)] = enc
        eo, es = bf.enk(pos + len(data), len(b))
        struct.pack_into("<II", idx, p + 0x40, (eo - i) & 0xffffffff, es)
        data += bf.blok(b, buka=False)
    return b"KIF\0" + struct.pack("<I", n) + bytes(idx) + bytes(data)

g = os.path.join(R, "Cs2Game"); os.makedirs(g)
c1 = cst_buat([(0x21, "春香"), (0x20, "「おはよう、先輩」\\n二行目"), (0x20, "静かな朝。"), (0x30, "1 fselect 学校へ行く"),
               (0x30, "10 bg 01"), (0x21, "春香"), (0x20, "「行こう」")])
c2 = cst_buat([(0x20, "短い"), (0x20, "二つ目の文章です。")], kom=False)
open(os.path.join(g, "scene.int"), "wb").write(kif_enk([("op.cst", c1), ("ed.cst", c2), ("bgm.ogg", b"OggS" + b"\1" * 21)], "テストpass"))
kc = b"blowkey!"
vc = "テストpass".encode("cp932") + b"\0"; vc += b"\0" * (-len(vc) % 8)
vc = P.Blowfish(kc).blok(vc, buka=False)
open(os.path.join(g, "cs2.exe"), "wb").write(pe_buat({("DATA", "V_CODE2"): vc, ("KEY", "KEY_CODE"): bytes(b ^ 0xCD for b in kc)}))


# ---------------- Yu-Ris (pac/data.ypf berisi ysbin/yst00001.ybn terenkripsi XOR)
def ystb_buat(kunci):
    J = lambda s: s.encode("cp932")
    ex = bytearray(); args = bytearray(); cmds = bytearray()
    def arg(isi):
        args.extend(struct.pack("<HBBII", 0, 0, 0, len(isi), len(ex))); ex.extend(isi)
    def M(s): b = b'"' + J(s) + b'"'; return b"M" + struct.pack("<H", len(b)) + b
    def H(v): return b"H" + struct.pack("<H", 4) + struct.pack("<i", v)
    cmds += bytes([106, 1, 0, 0]); arg(J("「おはよう、先輩」\\n二行目"))
    cmds += bytes([50, 2, 0, 0]); arg(H(1)); arg(M("春香"))
    cmds += bytes([106, 1, 0, 0]); arg(J("【春香】「行こう」"))
    cmds += bytes([60, 2, 0, 0]); arg(M("学校へ") + H(3) + M("家へ")); arg(M("背景.png"))
    cmds += bytes([106, 1, 0, 0]); arg(J("narration only"))
    ln = struct.pack("<5I", 1, 2, 3, 4, 5)
    x = lambda b: bytes(c ^ kunci[i & 3] for i, c in enumerate(b))
    kep = b"YSTB" + struct.pack("<7I", 0x1D0, len(cmds) // 4, len(cmds), len(args), len(ex), len(ln), 0)
    return kep + x(cmds) + x(args) + x(ex) + x(ln)

def ypf_buat(files, ver=494):
    tb = P._ypf_tabel(P._YPF_TUKAR[0])
    idx = bytearray(); data = bytearray(); ents = []
    for nm, b, pk in files:
        st = __import__("zlib").compress(b) if pk else b
        ents.append((nm.encode("cp932"), b, st, pk))
    isz = sum(5 + len(n) + 22 for n, *_ in ents)
    pos = 32 + isz
    for n, b, st, pk in ents:
        idx += struct.pack("<I", 0) + bytes([tb[len(n)] ^ 0xFF]) + bytes(c ^ 0xFF for c in n)
        idx += bytes([0, 1 if pk else 0]) + struct.pack("<IIQI", len(b), len(st), pos + len(data), __import__("zlib").adler32(st))
        data += st
    return b"YPF\0" + struct.pack("<III", ver, len(ents), len(idx)) + b"\0" * 16 + bytes(idx) + bytes(data)

g = os.path.join(R, "YuGame"); os.makedirs(os.path.join(g, "pac"))
open(os.path.join(g, "pac", "ysbin.ypf"), "wb").write(ypf_buat([("ysbin\\yst00001.ybn", ystb_buat(b"\x96\xac\x6f\xd3"), True),
     ("ysbin\\yst00002.ybn", ystb_buat(b"\0\0\0\0"), False), ("bg\\bg01.png", b"\x89PNG" * 5, False)]))
open(os.path.join(g, "yu-ris.exe"), "wb").write(b"MZ")


# ---------------- FVP (.hcb lepas)
def hcb_buat():
    J = lambda s: s.encode("cp932")
    prog = [("L", "main"), (0x0A, ("A", "thr")), (0x03, struct.pack("<H", 1)), (0x0E, "春香"), (0x0E, "「おはよう、先輩」"),
            (0x02, ("A", "sub")), (0x06, ("A", "end")), ("L", "sub"), (0x0E, "静かな朝だった。"), (0x0E, "bg01"),
            (0x0E, "選択肢 A"), (0x04, b""), ("L", "end"), (0x07, ("A", "main")), (0x00, b""), ("L", "thr"), (0x0E, "スレッド文"), (0x05, b"")]
    code = bytearray(); lab = {}; fix = []
    for it in prog:
        if it[0] == "L": lab[it[1]] = 4 + len(code); continue
        op, a = it; code.append(op)
        if isinstance(a, tuple): fix.append((len(code), a[1])); code += b"\0" * 4
        elif isinstance(a, str): b = J(a); code += bytes([len(b) + 1]) + b + b"\0"
        else: code += a
    for p, l in fix: struct.pack_into("<I", code, p, lab[l])
    sl = 4 + len(code)
    extra = struct.pack("<I", lab["main"]) + b"\0" * 6 + bytes([6]) + b"Title\0"
    sys_ = [b"Print", b"ThreadStart"]
    extra += struct.pack("<H", len(sys_)) + b"".join(bytes([1, len(n) + 1]) + n + b"\0" for n in sys_)
    return struct.pack("<I", sl) + bytes(code) + extra, lab

g = os.path.join(R, "FvpGame"); os.makedirs(g)
open(os.path.join(g, "game.hcb"), "wb").write(hcb_buat()[0])
open(os.path.join(g, "fvp.exe"), "wb").write(b"MZ")


# ---------------- Circus (.mes lepas + Script.pck)
def mes_buat(items):
    code = bytearray(); offs = []
    for op, t in items:
        if op in (0x4B, 0x4C, 0x36):
            offs.append(len(code)); code.append(op)
            code += bytes((c - 0x20) & 0xff for c in t.encode("cp932")) + b"\0"
        else:
            code += t
    return struct.pack("<I", len(offs)) + struct.pack(f"<{len(offs)}I", *offs) + bytes(code)

def circus_pck(files):
    n = len(files); pos = 4 + n * 0x48; pas = bytearray(); tab = bytearray(); data = bytearray()
    for nm, b in files:
        pas += struct.pack("<II", pos + len(data), len(b))
        tab += nm.encode().ljust(0x38, b"\0") + struct.pack("<II", pos + len(data), len(b)); data += b
    return struct.pack("<I", n) + pas + tab + data

m1 = mes_buat([(0x10, b"\x01\x02"), (0x36, "v0001"), (0x4B, "春香"), (0x4C, "「おはよう、先輩」\n二行目"), (0x20, b"\x05label01\0"),
               (0x4C, "静かな朝だった。"), (0x4B, "ＡＢＣ"), (0x4C, "Ｈｅｌｌｏ　ｗｏｒｌｄ"), (0x30, b"\x07\x08")])
g = os.path.join(R, "CircusGame"); os.makedirs(os.path.join(g, "Advdata", "MES"))
open(os.path.join(g, "Advdata", "MES", "s001.mes"), "wb").write(m1)
open(os.path.join(g, "Script.pck"), "wb").write(circus_pck([("s002.mes", m1), ("a.crx", b"CRXG" * 4)]))
open(os.path.join(g, "circus.exe"), "wb").write(b"MZ")


# ---------------- Silky (MES.ARC, varian Plus)
def silky_mes():
    J = lambda s: s.encode("cp932") + b"\0"
    BE = lambda v: struct.pack(">I", v)
    prog = [("L", "m0"), (0x33, J("春香")), (0x32, BE(11)), (0x32, BE(29)), (0x18, b""),
            (0x0B, J("「おはよう、先輩」")), (0x1C, b"\0"), (0x0A, J("二行目の")), (0x1C, b"\1"), (0x0B, J("漢字")), (0x00, b""), (0x0B, J("です。")),
            (0xFF, b""), (0x14, ("A", "m1")), ("L", "m1"), (0x0B, J("静かな朝だった。")), (0x15, ("A", "m0")), (0x1B, ("A", "end")),
            (0x33, J("bg01")), (0x32, BE(1)), (0x32, BE(5)), (0x18, b""), ("L", "end"), (0x13, b"")]
    code = bytearray(); lab = {}; fix = []
    for it in prog:
        if it[0] == "L": lab[it[1]] = len(code); continue
        op, a = it; code.append(op)
        if isinstance(a, tuple): fix.append((len(code), a[1])); code += b"\0" * 4
        else: code += a
    for p, l in fix: struct.pack_into(">I", code, p, lab[l])
    return struct.pack("<II", 2, 0) + struct.pack("<II", lab["m0"], lab["m1"]) + bytes(code)

def silky_arc(files, key=0x55):
    n = len(files); es = 0x20 + 8; pos = 4 + n * es; idx = bytearray(); data = bytearray()
    for nm, b in files:
        idx += bytes(c ^ key for c in nm.encode().ljust(0x20, b"\0")) + struct.pack("<II", len(b), pos + len(data)); data += b
    return struct.pack("<I", n) + idx + data

g = os.path.join(R, "SilkyGame"); os.makedirs(g)
open(os.path.join(g, "MES.ARC"), "wb").write(silky_arc([("start.mes", silky_mes()), ("logo.grp", b"\x07" * 30)]))
open(os.path.join(g, "silky.exe"), "wb").write(b"MZ")

# ---------------- QLIE (GameData/*.pack)
def ql_kompres(d):
    # tabel per node: [0, node0(, node1)]; 0xF0 dipakai sebagai pasangan 0x82 0xA9 ("か") bila tak terpakai
    pakai = 0xF0 not in d
    tb = bytearray()
    for i in range(256):
        tb += bytes([0, 0x82, 0xA9]) if (i == 0xF0 and pakai) else bytes([0, i])
    isi = d.replace(b"\x82\xa9", b"\xf0") if pakai else d
    h = len(isi) // 2
    blok = bytes(tb) + struct.pack("<i", h) + isi[:h] + bytes(tb) + struct.pack("<i", len(isi) - h) + isi[h:]
    return b"1PC\xff" + struct.pack("<ii", 0, len(d)) + blok

def ql_pack(files, ver, kf=None, gk=None, dataku=None):
    # files: [(nama, polos, kompres, metode)]
    ver_s = f"{ver[0]}.{ver[1]}"
    blok_kunci = bytes((i * 37 + 11) & 0xFF for i in range(0x440))
    # ArcKey = hash 0x100 byte di (ukuran - 0x41C) = awal blok_kunci + (0x440 - 0x400)
    kb = blok_kunci[0x440 - 0x400:0x440 - 0x400 + 0x100]
    ak = ((P._ql_hash31 if ver == (3, 1) else P._ql_hash3)(kb) & 0x0FFFFFFF) if ver[0] >= 3 else 0
    mode = {1: "v1", 2: "v2"}.get(ver[0], "v31" if ver == (3, 1) else ("v3k" if kf else "v3"))
    sk = {"ver": ver, "mode": mode, "ak": ak, "hash": True, "gk": gk}
    data = bytearray(); idx = bytearray(); kfa = kf
    for nm, polos, kom, met in files:
        simpan = ql_kompres(polos) if kom else polos
        rawn = nm.encode("utf-16-le" if mode == "v31" else "cp932")
        e = {"nama": nm, "raw": rawn, "metode": met, "packed": kom, "kf": kfa}
        enk = P.ql_kripto(sk, e, simpan, enkrip=True)
        nb = bytearray(rawn)
        if mode == "v31":
            cc = len(nb) // 2; hs = ((cc * cc) ^ cc ^ 0x3E13 ^ (ak >> 16) ^ ak) & 0xFFFF; k = hs
            for i in range(cc):
                k = (hs + i + 8 * k) & 0xFFFFFFFF; nb[2 * i] ^= k & 0xFF; nb[2 * i + 1] ^= (k >> 8) & 0xFF
        else:
            nk = ak if ver[0] >= 3 else 0xC4
            key = (len(nb) + (nk ^ 0x3E)) if mode != "v1" else 0xC4 ^ 0x3E
            for k in range(len(nb)): nb[k] ^= (((k + 1) ^ key) + k + 1) & 0xFF
        fn = P._ql_hash31 if ver == (3, 1) else P._ql_hash3
        idx += struct.pack("<H", len(nb) // (2 if mode == "v31" else 1)) + nb + struct.pack("<QIIIII", 0, len(enk), len(polos), kom, met, fn(enk))
        posf = len(idx) - 28
        data += b""; e["_pos"] = posf; e["_enk"] = enk
        files_out.append(e)
        if "pack_keyfile" in nm: kfa = polos
    body = bytearray(b"\0" * 16); 
    for e in files_out:
        struct.pack_into("<Q", idx, e["_pos"], len(body)); body += e["_enk"]
    files_out.clear()
    io_ = len(body)
    return bytes(body) + bytes(idx) + blok_kunci + b"FilePackVer" + ver_s.encode() + b"\0\0" + struct.pack("<IQ", len(files), io_)

files_out = []
S1 = "*start\r\n^bg,bg01\r\n【春香】\r\n「おはよう、先輩。今日は[rb,早,はや]いですね」\r\n静かな朝だった。\r\n【先輩】「うん、おはよう」\r\n^select,学校へ行く,家に帰る\r\n@voice,haruka_001\r\n// コメント\r\n".encode("cp932")
S2 = (("*s2\n【春香】\n二つ目の場面かな？　これは圧縮されている。\n" * 3) + "haru_002,春香,声付きの台詞です。[n]二行目。\n").encode("cp932")
for nm, ver, kf, gk in (("QlieV2Game", (2, 0), None, None), ("QlieV3Game", (3, 0), None, None),
                        ("QlieV3KGame", (3, 0), bytes(range(200)), bytes((i * 7) & 0xFF for i in range(256))),
                        ("QlieV31Game", (3, 1), None, None)):
    g = os.path.join(R, nm); os.makedirs(os.path.join(g, "GameData"))
    fl = []
    if kf:
        fl.append(("pack_keyfile_kfueheish15538fa9or.key", bytes((i * 13 + 5) & 0xFF for i in range(0x400)), 0, 1))
        open(os.path.join(g, "GameData", "key.fkey"), "wb").write(kf)
    fl += [("scenario\\s001.s", S1, 0, 1), ("scenario\\s002.s", S2, 1, 1 if ver != (3, 1) else 2),
           ("bgm\\bgm01.ogg", b"OggS" + b"\x01" * 40, 0, 0)]
    open(os.path.join(g, "GameData", "data0.pack"), "wb").write(ql_pack(fl, ver, kf, gk))
    res = {}
    if gk:
        res[(10, "TFORM1")] = b"TPF0\x06TForm1\x05Form1" + b"IconKeyImage" + b"\x0cPicture.Data\x0a" + struct.pack("<I", 0x106) + b"\x05TIcon" + gk + b"\0"
    open(os.path.join(g, "game.exe"), "wb").write(pe_buat(res) if res else b"MZ")


# ================= Tahap 3 =================
def sj(t): return t.encode("cp932")

# ---------------- QLIE: baris suara + [n] (tambahan pada game V3)
# (game QLIE dibuat di atas; tambah satu naskah ber-baris suara ke V2)

# ---------------- Majiro
def mjs(op, s=None, raw=b""):
    b = struct.pack("<H", op)
    if s is not None:
        e = sj(s) + b"\0"; b += struct.pack("<H", len(e)) + e
    return b + raw
def mj_buat(x=False):
    k = []
    k.append(mjs(0x83A, raw=struct.pack("<H", 1)))
    k.append(mjs(0x840, "春香「おはよう、先輩！")); k.append(mjs(0x841)); k.append(mjs(0x842, "n"))
    k.append(mjs(0x840, "今日は")); k.append(mjs(0x841))
    k.append(mjs(0x801, "早")); k.append(mjs(0x801, "はや")); k.append(mjs(0x810, raw=struct.pack("<IIH", 0x3198FD01, 0, 2)))
    k.append(mjs(0x840, "いですね」")); k.append(mjs(0x841)); k.append(mjs(0x842, "p"))
    k.append(mjs(0x83A, raw=struct.pack("<H", 2)))
    k.append(mjs(0x840, "【先輩】うん、おはよう。")); k.append(mjs(0x841))
    k.append(mjs(0x83A, raw=struct.pack("<H", 3)))
    k.append(mjs(0x800, raw=struct.pack("<i", 7)))
    k.append(mjs(0x801, "学校へ行く")); k.append(mjs(0x801, "家に帰る"))
    k.append(mjs(0x834, raw=struct.pack("<IH", 0x0A7A489C, 2)))
    k.append(mjs(0x801, "bg01"))
    # lompatan mundur ke grup teks kedua (indeks 12)
    awal = [0]
    for b in k: awal.append(awal[-1] + len(b))
    tuj = awal[12]
    pos = awal[-1]
    k.append(mjs(0x82C, raw=struct.pack("<i", tuj - (pos + 6))))
    # switch 1 kasus -> grup teks pertama (indeks 1)
    pos = pos + 6
    k.append(mjs(0x850, raw=struct.pack("<H", 1) + struct.pack("<i", awal[1] - (pos + 8))))
    k.append(mjs(0x82B))
    kode = b"".join(k)
    if x: kode = P.mj_xor(kode)
    sig = b"MajiroObjX1.000\0" if x else b"MajiroObjV1.000\0"
    return sig + struct.pack("<III", awal[12], 3, 2) + struct.pack("<IIII", 0x1111, 0, 0x2222, awal[12]) + struct.pack("<I", len(kode)) + kode
def mj_arc(files, ver=3):
    n = len(files); es = 4 * (ver + 1); ts = (n + (1 if ver == 1 else 0)) * es
    nb = b"".join(sj(f) + b"\0" for f, _ in files)
    on = 0x1C + ts; od = on + len(nb)
    tb = bytearray(ts); data = b""; pos = od
    hs = 4 if ver < 3 else 8
    for i, (f, d) in enumerate(files):
        struct.pack_into("<I", tb, i * es, 0x1000 + i)
        struct.pack_into("<I", tb, i * es + hs, pos)
        if ver > 1: struct.pack_into("<I", tb, i * es + hs + 4, len(d))
        data += d; pos += len(d)
    if ver == 1: struct.pack_into("<I", tb, n * es + 4, pos)
    return b"MajiroArcV%d.000\0" % ver + struct.pack("<III", n, on, od) + bytes(tb) + nb + data
g = os.path.join(R, "MajiroGame"); os.makedirs(g)
open(os.path.join(g, "scenario.arc"), "wb").write(mj_arc([("s001.mjo", mj_buat(True)), ("bg.png", b"\x89PNG" + b"\0" * 20)]))
g = os.path.join(R, "MajiroLooseGame"); os.makedirs(g)
open(os.path.join(g, "start.mjo"), "wb").write(mj_buat(False))

# ---------------- Softpal
def sp_ins(op, *opr): return struct.pack("<I", 0x10000 | op) + b"".join(struct.pack("<I", o) for o in opr)
def sp_buat(enk, pac):
    teks = ["春香", "おはよう、先輩！<br>今日も早いですね。", "先輩", "うん、おはよう。", "学校へ行く", "家に帰る", "bg01"]
    tx = bytearray(b"$TEXT_LIST__" + struct.pack("<I", len(teks)))
    alamat = []
    for i, t in enumerate(teks):
        alamat.append(len(tx)); tx += struct.pack("<I", i) + sj(t) + b"\0"
    src = bytearray(b"Sv20" + b"\0" * 8)
    def pesan(nm, ms):
        nonlocal src
        src += sp_ins(0x1F, 0) + sp_ins(0x1F, alamat[ms]) + sp_ins(0x1F, alamat[nm]) + sp_ins(0x1F, 1) + sp_ins(0x17, 0x20002, 0)
    pesan(0, 1); pesan(2, 3)
    for c in (4, 5):
        src += sp_ins(0x1F, alamat[c]) + sp_ins(0x17, 0x60002, 0)
    src += sp_ins(0x1F, alamat[6]) + sp_ins(0x17, 0x30001, 0) + sp_ins(0x18)
    tx = bytes(tx)
    if enk: tx = P.sp_enk(tx)
    pt = b"$POINT_LIST_****"
    return {"SCRIPT.SRC": bytes(src), "TEXT.DAT": tx, "POINT.DAT": pt}
g = os.path.join(R, "SoftpalGame"); os.makedirs(g)
for k, v in sp_buat(True, False).items(): open(os.path.join(g, k), "wb").write(v)
def sp_pac(files):
    n = len(files); io_ = 0x3FE; es = 0x28
    out = bytearray(struct.pack("<I", n) + b"\0" * (io_ - 4) + b"\0" * (n * es))
    for i, (nm, d) in enumerate(files):
        o = io_ + i * es
        out[o:o + 0x20] = nm.encode().ljust(0x20, b"\0")
        struct.pack_into("<II", out, o + 0x20, len(d), len(out)); out += d
    return bytes(out)
g = os.path.join(R, "SoftpalPacGame"); os.makedirs(g)
open(os.path.join(g, "data.pac"), "wb").write(sp_pac(list(sp_buat(False, True).items()) + [("BG01.PGD", b"GE" + b"\0" * 30)]))

# ---------------- AGE (Eushully)
def age_buat():
    pool, adr = bytearray(), {}
    ins = [(0x6E, [(0, 2), (2, "春香")]), (0x6E, [(0, 0), (2, "おはよう、先輩。")]), (0x6F, [(0, 0)]),
           (0x6E, [(0, 0), (2, "今日は")]), (0x196, [(0, 0), (2, "早"), (2, "はや")]), (0x6E, [(0, 0), (2, "いですね。")]),
           (0x8C, [(0, "J")]), (0x6E, [(0, 0), (2, "二つ目の文です。")]), (0x1, [])]
    kode_n = sum(4 + 8 * len(o) for _, o in ins)
    awal_pool = 0x3C + kode_n
    for _, o in ins:
        for t, v in o:
            if t == 2 and v not in adr:
                b = sj(v) + b"\0"; b += b"\0" * (-len(b) % 4)
                adr[v] = (awal_pool + len(pool) - 0x3C) // 4; pool += bytes(c ^ 0xFF for c in b)
    pos = [0x3C]
    for _, o in ins: pos.append(pos[-1] + 4 + 8 * len(o))
    kode = bytearray()
    for op, o in ins:
        kode += struct.pack("<I", op)
        for t, v in o:
            if v == "J": v = (pos[1] - 0x3C) // 4
            elif t == 2: v = adr[v]
            kode += struct.pack("<Ii", t, v)
    tab_off = awal_pool + len(pool)
    tab = struct.pack("<i", (pos[7] - 0x3C) // 4)
    hd = bytearray(b"SYS4" + b"\0" * 0x1C) + struct.pack("<I", 0x1C)
    hd += struct.pack("<Ii", 1, (tab_off - 0x3C) // 4) + struct.pack("<Ii", 0, -1) + struct.pack("<Ii", 0, -1)
    return bytes(hd + kode + pool + tab)
def age_game():
    g = os.path.join(R, "AgeGame"); os.makedirs(g)
    files = [("S001.BIN", age_buat()), ("BG01.AGF", b"ACGF" + b"\0" * 20)]
    alf, rek = b"", b""
    for i, (nm, d) in enumerate(files):
        rek += nm.encode().ljust(0x40, b"\0") + struct.pack("<iiII", 0, i, len(alf), len(d)); alf += d
    idx = struct.pack("<I", 1) + b"DATA1.ALF".ljust(0x100, b"\0") + struct.pack("<I", len(files)) + rek
    pk = P._age_lzss_literal(idx)
    open(os.path.join(g, "SYS4INI.BIN"), "wb").write(b"S4IC".ljust(0x134, b"\0") + struct.pack("<I", len(pk)) + pk)
    open(os.path.join(g, "DATA1.ALF"), "wb").write(alf)
age_game()

# ---------------- Escu:de
def esc_skrip():
    st = [sj("春香"), b"\xa2" + sj("おはよう、先輩！<r>今日も早いですね") + b"\xa3", sj("学校へ行く"), b"bg01.png", sj("おはようおはようおはよう、繰り返しの文。")]
    vm = bytes(range(40))
    out = bytearray(b"ESCR1_00" + struct.pack("<I", len(st)))
    o = 0
    for s in st: out += struct.pack("<I", o); o += len(s) + 1
    out += struct.pack("<I", len(vm)) + vm + struct.pack("<I", 0x1234)
    for s in st: out += s + b"\0"
    return bytes(out)
def esc_lzw(d):
    """LZW penuh (kamus) agar dekoder diuji di jalur token kamus."""
    toks, kamus, i, lebar = [], {}, 0, 9
    nkode = 0
    while i < len(d):
        w = d[i:i + 1]; kd = d[i]
        j = i + 1
        while j < len(d) and d[i:j + 1] in kamus:
            j += 1; w = d[i:j]; kd = kamus[w]
        while (0x103 + nkode) >= (1 << lebar) or kd >= (1 << lebar):
            toks.append((0x101, lebar)); lebar += 1
        toks.append((kd, lebar))
        if j < len(d): kamus[d[i:j + 1]] = 0x103 + nkode
        nkode += 1
        i = j
    toks.append((0x100, lebar))
    bits = "".join(format(t, "0%db" % w) for t, w in toks)
    bits += "0" * (-len(bits) % 8)
    return b"acp\0" + len(d).to_bytes(4, "big") + int(bits, 2).to_bytes(len(bits) // 8, "big")
def esc_arc(files, key=0x1234ABCD):
    ks = P._EscKunci(key)
    nb = b"".join(f.encode() + b"\0" for f, _ in files)
    n = len(files)
    hd = bytearray(b"ESC-ARC2" + struct.pack("<I", key))
    hd += struct.pack("<I", n ^ ks.lanjut()) + struct.pack("<I", len(nb) ^ ks.lanjut())
    pos = 0x14 + 12 * n + len(nb); no = 0; data = b""
    for f, d in files:
        hd += struct.pack("<III", no ^ ks.lanjut(), pos ^ ks.lanjut(), len(d) ^ ks.lanjut())
        no += len(f) + 1; pos += len(d); data += d
    return bytes(hd) + nb + data
g = os.path.join(R, "EscudeGame"); os.makedirs(g)
sk = esc_skrip()
assert P.esc_lzw_buka(esc_lzw(sk)) == sk and P.esc_lzw_buka(P.esc_lzw_literal(sk)) == sk
open(os.path.join(g, "script.bin"), "wb").write(esc_arc([("001.bin", esc_lzw(sk)), ("002.bin", esc_skrip()), ("dummy.txt", b"abc")]))

# ---------------- Itufuru
def itu_s(op, t):
    b = sj(t) + b"\0"; return struct.pack("<HH", op, len(b)) + b
def itu_scd(files):
    n = len(files); pertama = 0x10 + 16 * n + 4
    idx, data = b"", b""
    for nm, d in files:
        idx += nm.encode().ljust(12, b"\0") + struct.pack("<I", len(data)); data += d
    return b"SCR\0" + struct.pack("<III", n, pertama, 0) + bytes(c ^ 0xA5 for c in idx) + b"\xa5" * 4 + bytes(c ^ 0xA5 for c in data)
skr = struct.pack("<H", 0x10) + itu_s(0x02, "春香「おはよう、先輩！」\n") + itu_s(0x1E, "学校へ行く") + struct.pack("<HH", 0x05, 3) + itu_s(0x02, "静かな朝だった。\n") + itu_s(0x13, "bg01")
g = os.path.join(R, "ItufuruGame"); os.makedirs(g)
open(os.path.join(g, "script.scd"), "wb").write(itu_scd([("s001", skr), ("s002", skr[::-1][:10] + skr)]))

# ---------------- EntisGLS
def csx_buat():
    def rek(i, b): return i.ljust(8).encode() + struct.pack("<Q", len(b)) + b
    st = ["おはよう、先輩！", "system.png", "学校へ行く", "今日も早い\\nですね"]
    cs = struct.pack("<I", len(st))
    for k, s in enumerate(st):
        e = s.encode("utf-16-le"); cs += struct.pack("<I", len(s)) + e + struct.pack("<II", 1, 0x10 * k)
    hd = b"Entis\x1a\0\0" + struct.pack("<II", 0x04000100, 0) + b"Cotopha Image file".ljust(48, b"\0")
    return hd + rek("header", b"\x03\0\0\0" * 4) + rek("image", bytes(64)) + rek("conststr", cs) + rek("linkinf", bytes(8)) + bytes(16)
g = os.path.join(R, "EntisGame"); os.makedirs(g)
open(os.path.join(g, "main.csx"), "wb").write(csx_buat())

# ---------------- NeXAS
def nx_bin():
    st = ["春香", "おはよう、先輩！@n今日も早いですね。", "先輩", "うん、おはよう。", "bg01.png", "学校へ行く", "@v0001静かな朝だった。"]
    kode = [(0, 0), (5, 1), (0, 1), (9, 0), (0, 2), (5, 1), (0, 3), (0, 4), (0, 5), (0, 6)]
    b = struct.pack("<I", 1) + struct.pack("<II", 7, 8)
    b += struct.pack("<I", len(kode)) + b"".join(struct.pack("<II", *k) for k in kode)
    b += struct.pack("<I", len(st))
    for s in st:
        e = sj(s); b += struct.pack("<I", len(e) + 1) + e + b"\0"
    return b + b"\x01\x02\x03\x04"
def nx_pac(files, jenis, huff):
    out = bytearray(b"PAC\0" + struct.pack("<II", len(files), jenis))
    nl = 0x40
    if not huff: out += bytes(len(files) * (nl + 12))
    rek = []
    for nm, d in files:
        pk = P._nx_kemas(jenis, d) if jenis else d
        rek.append((nm, len(out), len(d), len(pk))); out += pk
    idx = b"".join(n.encode().ljust(nl, b"\0") + struct.pack("<III", a, b_, c) for n, a, b_, c in rek)
    if huff:
        hz = bytes(c ^ 0xFF for c in P._nx_huff_kemas(idx)); out += hz + struct.pack("<I", len(hz))
    else:
        out[12:12 + len(idx)] = idx
    return bytes(out)
for nm, jenis, huff in (("NexasGame", 3, True), ("NexasHuffGame", 2, True), ("NexasPlainGame", 1, False)):
    g = os.path.join(R, nm); os.makedirs(g)
    open(os.path.join(g, "Script.pac"), "wb").write(nx_pac([("s001.bin", nx_bin()), ("s002.bin", nx_bin()[:-4] + b"\x09\x09\x09\x09")], jenis, huff))
    assert P._nx_huff_buka(P._nx_huff_kemas(nx_bin()), len(nx_bin())) == nx_bin()

# ---------------- HexenHaus
def nori():
    isi = bytes(12) + b"_beginrp" + bytes(8)
    for t in ("春香「おはよう、先輩！」", "静かな朝だった。", "学校へ行く"):
        t = "".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else "\u3000" if c == " " else c for c in t)      # teks format ini satuan 2 byte
        isi += sj(t) + (b"" if t[-1] in "」。" else b"\x01\x02") + b"\x53\x53"
    isi += b"\x05\x00" * 4
    return b"NORI" + bytes(c ^ 0x53 for c in isi)
def arcc(files):
    n = len(files)
    hd = bytearray(b"ARCC" + bytes(0x10) + struct.pack("<I", n) + bytes(0x2A - 0x18))
    nidx = b"NIDX" + bytes(8 * n); eidx = b"EIDX" + bytes(8 * n)
    cinf = b"CINF" + b"".join(bytes(6) + struct.pack("<H", len(nm)) + bytes(2) + bytes(c ^ 0x69 for c in nm.encode()) + bytes(2) for nm, _ in files)
    # NAME blok: "NAME" + u64 addr + 2 byte
    awal = 0x2A + 0x0E + len(nidx) + len(eidx) + len(cinf)
    data, offs = b"", []
    for nm, d in files:
        offs.append(awal + len(data))
        data += b"FILE" + bytes(0x14) + struct.pack("<I", len(d)) + bytes(6) + d
    addr = awal + len(data)
    ad = b"ADDR" + b"".join(bytes(2) + struct.pack("<Q", o) + bytes(2) for o in offs)
    return bytes(hd) + b"NAME" + struct.pack("<Q", addr) + bytes(2) + nidx + eidx + cinf + data + ad
g = os.path.join(R, "HexenGame"); os.makedirs(g)
open(os.path.join(g, "data.arc"), "wb").write(arcc([("scr\\s001.bin", nori()), ("bg.png", b"\x89PNG" + bytes(10))]))

# ---------------- Twine (SugarCube)
import html as _h
def tw_passage(pid, nama, teks, tags=""):
    return f'<tw-passagedata pid="{pid}" name="{_h.escape(nama)}" tags="{tags}" position="0,0" size="100,100">{_h.escape(teks)}</tw-passagedata>'
tw = ('<!DOCTYPE html><html><head><title>テスト</title><script>/* engine SugarCube */ var x="<tw-x>";</script></head><body>'
      '<tw-storydata name="テスト物語" startnode="1" creator="Twine" format="SugarCube" format-version="2.36.1" ifid="ABC">'
      + tw_passage(1, "Start", "<<set $nama to \"春香\">>\n春香「おはよう、<<print $nama>>先輩！」\n\n[[学校へ行く|School]]\n[[家]]\n<<link \"ドアを開ける\" \"School\">><<set $pintu to true>><</link>>\n/* コメント */\n<span class=\"merah\">静かな朝だった。</span>")
      + tw_passage(2, "School", "''教室''には誰もいない……\n[[Start<-戻る]]\n(if: $pintu)[ドアは開いている。]")
      + tw_passage(3, "家", "家でゆっくり休む。")
      + tw_passage(4, "StoryInit", "<<set $uang to 0>>")
      + tw_passage(5, "Skrip", "Config.x = '日本語';", "script")
      + '</tw-storydata></body></html>')
g = os.path.join(R, "TwineGame"); os.makedirs(g)
open(os.path.join(g, "game.html"), "w", encoding="utf-8").write(tw)

# ---------------- RPG Maker 2000/2003 (LCF)
B = P._ber_tulis
def lcf_struct(chunks, tutup=True):
    return P.rm2k_struct_tulis({"c": [[i, d] for i, d in chunks], "tutup": tutup})
def lcf_arr(items):
    return B(len(items)) + b"".join(B(i) + lcf_struct(ch) for i, ch in items)
def lcf_cmd(cmds):
    return P.rm2k_tulis_isi({"cmd": [[c, ind, sj(t), par] for c, ind, t, par in cmds], "ekor": b"\0\0\0\0"})
cmd_peta = lcf_cmd([(10130, 0, "face1", [0, 0]), (10110, 0, "春香「おはよう、先輩！", []), (20110, 0, "今日は\\C[2]いい天気\\C[0]ですね」", []),
                   (10140, 0, "学校へ行く/家にいる", [2]), (20140, 0, "学校へ行く", [0]), (10110, 1, "学校だ。", []), (20140, 0, "家にいる", [1]),
                   (20141, 0, "", []), (10610, 0, "ハルカ", [1]), (11410, 0, "", [5]), (10110, 0, "\\N[1]は眠った。", [])])
halaman = lcf_struct([(0x15, sj("chara1")), (0x33, B(len(cmd_peta))), (0x34, cmd_peta)])
peta = sj_hdr = B(10) + b"LcfMapUnit" + lcf_struct([(0x01, B(1)), (0x02, B(20)), (0x51, lcf_arr([(1, [(0x01, sj("EV0001")), (0x05, B(1) + B(1) + halaman)])])), (0x5B, B(3))])
cmd_ce = lcf_cmd([(10110, 0, "共通イベントの文章です。", [])])
ldb = B(11) + b"LcfDataBase" + lcf_struct([
    (0x0B, lcf_arr([(1, [(0x01, sj("春香")), (0x02, sj("学生")), (0x03, sj("actor1"))])])),
    (0x0C, lcf_arr([(1, [(0x01, sj("ファイア")), (0x02, sj("炎で攻撃する")), (0x03, sj("は炎を放った！"))])])),
    (0x0D, lcf_arr([(1, [(0x01, sj("ポーション")), (0x02, sj("HPを回復"))])])),
    (0x15, lcf_struct([(0x01, sj("が出現！")), (0x72, sj("ニューゲーム")), (0x73, sj("ロード"))])),
    (0x16, lcf_struct([(0x0B, sj("system1"))])),
    (0x19, lcf_arr([(1, [(0x01, sj("CE名")), (0x15, B(len(cmd_ce))), (0x16, cmd_ce)])])),
], tutup=False)
g = os.path.join(R, "Rm2kGame"); os.makedirs(g)
open(os.path.join(g, "RPG_RT.ldb"), "wb").write(ldb)
open(os.path.join(g, "RPG_RT.lmt"), "wb").write(B(10) + b"LcfMapTree" + b"\0")
open(os.path.join(g, "Map0001.lmu"), "wb").write(peta)
open(os.path.join(g, "RPG_RT.ini"), "w").write("[RPG_RT]\nGameTitle=Tes\n")
# file utuh setelah urai -> tulis ulang (tanpa terjemahan)
for f, sk, tt in (("RPG_RT.ldb", P.RM2K_SKEMA_LDB, False), ("Map0001.lmu", P.RM2K_SKEMA_LMU, True)):
    raw = open(os.path.join(g, f), "rb").read(); k, a = P.rm2k_urai(raw, sk, tt)
    assert k + P.rm2k_struct_tulis(a) == raw, f

# ---------------- Wolf RPG Editor (data lepas)
def ws(t): b = sj(t) + b"\0"; return struct.pack("<i", len(b)) + b
def wi(*v): return struct.pack("<" + "i" * len(v), *v)
def wcmd(cid, args=(), strs=(), ind=0, gerak=False):
    b = bytes([len(args) + 1]) + wi(cid, *args) + bytes([ind, len(strs)]) + b"".join(ws(x) for x in strs)
    return b + (b"\x01" + bytes(5) + b"\x00" + wi(1) + b"\x03\x01" + wi(9) + b"\x01\x00" if gerak else b"\x00")
cmds = [wcmd(101, (), ["春香「おはよう、先輩！\r\n今日は\\c[2]いい天気\\c[0]ですね」"]), wcmd(102, (2,), ["学校へ行く", "家にいる"]),
        wcmd(150, (0x20, 1), ["画面の文字"]), wcmd(150, (0x00, 2), ["Picture/abc.png"]), wcmd(201, (0,), [], gerak=True), wcmd(0)]
halaman = wi(0) + ws("chara.png") + bytes(4 + 37 + 4 + 2) + wi(1) + b"\x05\x00\x01\x00" + wi(len(cmds)) + b"".join(cmds) + b"\x03\x00\x00\x00" + bytes(3) + b"\x7a"
event = b"\x6f" + b"\x39\x30\x00\x00" + wi(0) + ws("EV0") + wi(1, 2) + wi(1) + bytes(4) + b"\x79" + halaman + b"\x70"
mps = bytes(10) + b"WOLFM\0" + bytes(4) + wi(0x64) + b"\x65" + ws("なし") + wi(0, 2, 2, 1) + bytes(2 * 2 * 12) + event + b"\x66"
ce_cmd = [wcmd(101, (), ["共通イベントの文章。"]), wcmd(0)]
m = wi(10)
ce1 = (b"\x8e" + wi(0, 0) + bytes(7) + ws("CE名") + wi(len(ce_cmd)) + b"".join(ce_cmd) + ws("") + ws("説明") + b"\x8f" + m + b"".join(ws("") for _ in range(10))
       + m + bytes(10) + m + b"".join(wi(0) for _ in range(10)) + m + b"".join(wi(0) for _ in range(10)) + bytes(0x1D) + b"".join(ws("") for _ in range(100)) + b"\x91" + ws("") + b"\x91")
ce = P.WOLF_MAGIC_CE + wi(1) + ce1 + b"\x8f"
db_isi = P.WOLF_MAGIC_DB + wi(1) + b"\xfe\xff\xff\xff" + wi(0) + wi(3, 0x3E8, 0x7D0, 0x7D1) + wi(2) + wi(100) + ws("ポーション") + ws("HPを回復する") + wi(200) + ws("エーテル") + ws("SPを回復")
g = os.path.join(R, "WolfGame"); os.makedirs(os.path.join(g, "Data", "BasicData")); os.makedirs(os.path.join(g, "Data", "MapData"))
open(os.path.join(g, "Data", "MapData", "Map001.mps"), "wb").write(mps)
open(os.path.join(g, "Data", "BasicData", "CommonEvent.dat"), "wb").write(ce)
open(os.path.join(g, "Data", "BasicData", "DataBase.dat"), "wb").write(b"\0" + db_isi)
kp = bytes([7, 1, 2, 9, 4, 5, 6, 7, 8, 3])                       # database terenkripsi
open(os.path.join(g, "Data", "BasicData", "CDataBase.dat"), "wb").write(kp + P.wolf_crypt(b"\x00" + db_isi[len(P.WOLF_MAGIC_DB):], [kp[0], kp[3], kp[9]]))
open(os.path.join(g, "Data", "BasicData", "Game.dat"), "wb").write(b"\0" * 8)
open(os.path.join(g, "Game.exe"), "wb").write(b"MZ")


# Wolf terkemas: isi Data/ yang sama dalam Data.wolf (DXA v8, kunci bawaan) lewat inti Rust (fenriir)
_inti = P.inti_rust()
if _inti and _inti.ada("wolf_arsip_buat"):
    g2 = os.path.join(R, "WolfArsip"); os.makedirs(g2)
    shutil.copy(os.path.join(g, "Game.exe"), g2)
    _f = {}
    for _r, _, _fs in os.walk(os.path.join(g, "Data")):
        for _x in _fs:
            _p = os.path.join(_r, _x)
            _f[os.path.relpath(_p, os.path.join(g, "Data")).replace(os.sep, "/").encode()] = open(_p, "rb").read()
    open(os.path.join(g2, "Data.wolf"), "wb").write(_inti.wolf_arsip_buat(_f, 8))
# ---------------- Unreal Engine (.locres lepas + .pak v11 terkompres zlib)
import hashlib as _hl, zlib
def ue_lr(versi, isi):
    return P.ue_locres_tulis({"versi": versi, "ns": [(ns, 0x1234, [(k, 0x55, 0x9999, t) for k, t in kv]) for ns, kv in isi]})
UE_JA = [("Dialog", [("D001", "おはよう、{Nama}さん！"), ("D002", "<Bold>危ない</>！逃げて！"), ("D003", "100")]),
         ("", [("Menu_Start", "ゲームを始める"), ("Menu_Exit", "終了")])]
UE_EN = [("Dialog", [("D001", "Good morning, {Nama}!"), ("D002", "<Bold>Danger</>! Run!"), ("D003", "100")]),
         ("", [("Menu_Start", "Start Game"), ("Menu_Exit", "Quit")])]
meta = P.UE_LOCMETA_MAGIC + b"\x01" + P._ue_fstr("ja") + P._ue_fstr("ja/Game.locres")
g = os.path.join(R, "UeLepas"); L = os.path.join(g, "Game", "Content", "Localization", "Game")
for bud, isi in (("ja", UE_JA), ("en", UE_EN)):
    os.makedirs(os.path.join(L, bud))
    open(os.path.join(L, bud, "Game.locres"), "wb").write(ue_lr(2, isi))
open(os.path.join(L, "Game.locmeta"), "wb").write(meta)
os.makedirs(os.path.join(g, "Engine", "Content", "Localization", "Engine", "ja"))
open(os.path.join(g, "Engine", "Content", "Localization", "Engine", "ja", "Engine.locres"), "wb").write(ue_lr(2, [("E", [("x", "エンジン")])]))
assert P.ue_locres_tulis(P.ue_locres_baca(ue_lr(2, UE_JA))) == ue_lr(2, UE_JA)
assert P.ue_locres_tulis(P.ue_locres_baca(ue_lr(-1, UE_JA))) == ue_lr(-1, UE_JA)

def ue_pak11(mount, berkas, blok=64):
    data, enc, fdi = bytearray(), bytearray(), {}
    for path, isi in berkas.items():
        pot = [zlib.compress(isi[i:i + blok]) for i in range(0, len(isi), blok)]
        kepala = 24 + 4 + 20 + 4 + 16 * len(pot) + 5
        off, rel, bl = len(data), kepala, []
        for c in pot:
            bl.append((rel, rel + len(c))); rel += len(c)
        uk = sum(len(c) for c in pot)
        data += struct.pack("<QQQI", 0, uk, len(isi), 1) + _hl.sha1(isi).digest() + struct.pack("<I", len(pot))
        data += b"".join(struct.pack("<QQ", a, z) for a, z in bl) + b"\0" + struct.pack("<I", blok) + b"".join(pot)
        d, nm = path.rsplit("/", 1)
        fdi.setdefault("/" + d + "/", []).append((nm, len(enc)))
        bits = 0x3f | (len(pot) << 6) | (1 << 23) | (7 << 29)
        enc += struct.pack("<IIIII", bits, blok, off, len(isi), uk) + b"".join(struct.pack("<I", z - a) for a, z in bl)
    f = struct.pack("<I", len(fdi)) + b"".join(P._ue_fstr(d) + struct.pack("<I", len(x)) + b"".join(P._ue_fstr(n) + struct.pack("<i", o) for n, o in x) for d, x in fdi.items())
    idx_off = len(data)
    kepala_idx = P._ue_fstr(mount) + struct.pack("<IQ", len(berkas), 0x77) + struct.pack("<I", 0) + struct.pack("<I", 1)
    pjg = len(kepala_idx) + 8 + 8 + 20 + 4 + len(enc) + 4
    idx = kepala_idx + struct.pack("<QQ", idx_off + pjg, len(f)) + _hl.sha1(f).digest() + struct.pack("<I", len(enc)) + bytes(enc) + struct.pack("<I", 0)
    assert len(idx) == pjg
    nama = b"Zlib".ljust(32, b"\0") + bytes(32 * 4)
    return bytes(data) + idx + f + bytes(16) + b"\0" + struct.pack("<IIQQ", P.UE_PAK_MAGIC, 11, idx_off, len(idx)) + _hl.sha1(idx).digest() + nama
g = os.path.join(R, "UePak"); pk = os.path.join(g, "Game", "Content", "Paks"); os.makedirs(pk)
os.makedirs(os.path.join(g, "Engine", "Binaries"))
open(os.path.join(pk, "Game-WindowsNoEditor.pak"), "wb").write(ue_pak11("../../../", {
    "Game/Content/Localization/Game/ja/Game.locres": ue_lr(3, UE_JA),
    "Game/Content/Localization/Game/en/Game.locres": ue_lr(1, UE_EN),
    "Game/Content/Localization/Game/Game.locmeta": meta,
    "Game/Content/Maps/Map.umap": b"\0" * 300}))
open(os.path.join(pk, "Game-WindowsNoEditor.sig"), "wb").write(b"x")
_pk = P.UePak(P._UeJendela(open(os.path.join(pk, "Game-WindowsNoEditor.pak"), "rb"), 0, os.path.getsize(os.path.join(pk, "Game-WindowsNoEditor.pak"))))
assert _pk.baca("Game/Content/Localization/Game/ja/Game.locres") == ue_lr(3, UE_JA) and _pk.versi == 11

# ---------------- GameMaker (data.win, tabel STRG)
def gm_data(teks):
    gen8_isi = bytearray(8)
    strg_awal = 8 + 8 + len(gen8_isi) + 8                   # FORM hdr + GEN8 + STRG hdr
    tabel = struct.pack("<I", len(teks))
    pos = strg_awal + 4 + 4 * len(teks)
    ptr, badan = [], bytearray()
    for t in teks:
        raw = t.encode("utf-8")
        ptr.append(pos + len(badan)); badan += struct.pack("<I", len(raw)) + raw + b"\0"; badan += bytes((-len(badan)) % 4)
    strg = tabel + b"".join(struct.pack("<I", x) for x in ptr) + bytes(badan)
    struct.pack_into("<I", gen8_isi, 0, ptr[0] + 4)          # GEN8 merujuk isi string pertama (nama game)
    ch = b"GEN8" + struct.pack("<I", len(gen8_isi)) + bytes(gen8_isi) + b"STRG" + struct.pack("<I", len(strg)) + strg
    ch += b"TXTR" + struct.pack("<I", 16) + bytes(16) + b"AUDO" + struct.pack("<I", 4) + bytes(4)
    return b"FORM" + struct.pack("<I", len(ch)) + ch
GM_TEKS = ["MyGame", "obj_player", "はい", "今日はとても良い天気ですね。散歩に行きましょう！", "Hello there, friend!",
           "体力が#回復した。", "gl_FragColor = vec4(1.0);", "save.ini", "spr_ハート", "[c_red]危険[/c]だ！"]
g = os.path.join(R, "GmGame"); os.makedirs(g)
open(os.path.join(g, "data.win"), "wb").write(gm_data(GM_TEKS))
open(os.path.join(g, "Game.exe"), "wb").write(b"MZ")

print("sampel dibuat di", R)
