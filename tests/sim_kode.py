"""Simulasi letak kode game di dalam kalimat, bertingkat, untuk semua pola kode engine. Tanpa internet: AI tiruan menerjemahkan dengan benar
lalu membuat kesalahan token yang nyata (melewatkan kode awal lalu menomori ulang, menumpuk kode di ujung, menukar, menghilangkan,
menyatukan baris), makin sering bila tokennya makin banyak. Hasil dibandingkan dengan kunci jawaban huruf demi huruf.
Pakai: python tests/sim_kode.py [--repo <folder kode lain>] [--tingkat 1-6] [--ulang 3] [--engine RPGMAKER,RENPY] [--contoh 5] [--json x.json]
  TEPAT = tiap warna/jeda persis di kata yang benar; AMAN = teks bersih tetapi warnanya lepas / jeda bergeser sedikit;
  GESER = teks bersih, warnanya kena kata sebelahnya; SALAH = nama/angka/jeda tercabut atau kode mengganggu kalimat;
  GAGAL = baris ditolak dua kali (teks asli dipakai). Angkanya untuk membandingkan dua versi kode, bukan meramal AI asli."""
import collections
import json
import os
import random
import re
import sys

SINI = os.path.dirname(os.path.abspath(__file__))


def opsi(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


REPO = os.path.abspath(opsi("--repo", os.path.dirname(SINI)))
sys.path.insert(0, REPO)
import penerjemah as P      # noqa: E402

# ⟦1:kata⟧ = kata berwarna, ◆1 = nama/angka dari game, ‖ = jeda di tengah kalimat
KALIMAT = {
    1: [("I'll give you my ⟦1:treasure⟧!", "Akan kuberi ⟦1:harta karun⟧ milikku!"),
        ("You found the ⟦1:Silver Key⟧ in the old well.", "Kamu menemukan ⟦1:Kunci Perak⟧ di sumur tua."),
        ("I'll be waiting here at ⟦1:night⟧.", "Aku akan menunggu di sini pada ⟦1:malam hari⟧."),
        ("Do you want any ⟦1:gacha items⟧ today?", "Apa kamu mau ⟦1:barang gacha⟧ hari ini?"),
        ("The ⟦1:north gate⟧ is closed until morning.", "⟦1:Gerbang utara⟧ ditutup sampai pagi."),
        ("⟦1:鍵⟧がないと開かないみたいだ。", "Sepertinya tidak bisa dibuka tanpa ⟦1:kunci⟧."),
        ("村長は⟦1:北の洞窟⟧にいるらしい。", "Katanya kepala desa ada di ⟦1:gua utara⟧.")],
    2: [("Old Man:\nBring me ⟦1:three herbs⟧ and I will help you.", "Kakek:\nBawakan aku ⟦1:tiga tanaman obat⟧ dan aku akan membantumu."),
        ("Merchant:\nThis ⟦1:Magic Lamp⟧ is not for sale!", "Pedagang:\n⟦1:Lampu Ajaib⟧ ini tidak dijual!"),
        ("Guard:\nOnly people with a ⟦1:pass⟧ may enter.", "Penjaga:\nHanya orang yang punya ⟦1:surat izin⟧ yang boleh masuk."),
        ("少年:\n⟦1:赤い本⟧を探しているんだ。", "Anak laki-laki:\nAku sedang mencari ⟦1:buku merah⟧."),
        ("Fisherman:\nThe big ones only come out when it ⟦1:rains⟧.", "Nelayan:\nYang besar hanya muncul saat ⟦1:hujan⟧.")],
    3: [("Old Man:\nTake the ⟦1:blue stone⟧ to the ⟦2:tower⟧.‖ Please hurry.", "Kakek:\nBawa ⟦1:batu biru⟧ itu ke ⟦2:menara⟧.‖ Tolong cepat."),
        ("Merchant:\nHmm...‖ a ⟦1:Silver Key⟧ for ⟦2:200 gold⟧, how about it?", "Pedagang:\nHmm...‖ ⟦1:Kunci Perak⟧ seharga ⟦2:200 emas⟧, bagaimana?"),
        ("Nurse:\nRest here until ⟦1:morning⟧.‖ Then go see the ⟦2:doctor⟧.", "Perawat:\nIstirahatlah di sini sampai ⟦1:pagi⟧.‖ Lalu temui ⟦2:dokter⟧."),
        ("店主:\n⟦1:薬草⟧なら⟦2:東の森⟧にあるよ。‖気をつけて。", "Penjaga toko:\nKalau ⟦1:tanaman obat⟧, ada di ⟦2:hutan timur⟧.‖ Hati-hati."),
        ("Girl:\nMy ⟦1:little brother⟧ went into the ⟦2:cave⟧...‖ alone.", "Gadis:\n⟦1:Adik laki-lakiku⟧ masuk ke ⟦2:gua⟧...‖ sendirian.")],
    4: [("Old Man:\nIn the ⟦1:cave⟧ there is a ⟦2:sleeping dragon⟧,‖\nso ◆1 must bring the ⟦3:music box⟧.\nDo not forget it!",
         "Kakek:\nAda ⟦2:naga yang tertidur⟧ di dalam ⟦1:gua⟧,‖\njadi ◆1 harus membawa ⟦3:kotak musik⟧.\nJangan sampai lupa!"),
        ("Merchant:\n◆1, the ⟦1:map⟧ of the ⟦2:old harbor⟧ costs ◆2 gold.\nThe ⟦3:captain⟧ wants it too.‖ Decide fast.",
         "Pedagang:\n◆1, ⟦1:peta⟧ ⟦2:pelabuhan lama⟧ harganya ◆2 emas.\n⟦3:Kapten⟧ juga menginginkannya.‖ Cepat putuskan."),
        ("Guard:\nThe ⟦1:queen⟧ gave her ⟦2:crown⟧ to ◆1.\nWithout it,‖ the ⟦3:east wing⟧ stays locked.",
         "Penjaga:\n⟦2:Mahkota⟧ itu diberikan ⟦1:ratu⟧ kepada ◆1.\nTanpa itu,‖ ⟦3:sayap timur⟧ tetap terkunci."),
        ("先生:\n⟦1:明日⟧の⟦2:試験⟧は◆1も受けるんだよね？\n‖じゃあ、⟦3:図書室⟧で待ってるよ。",
         "Guru:\n⟦2:Ujian⟧ ⟦1:besok⟧ juga diikuti ◆1, kan?\n‖Kalau begitu, kutunggu di ⟦3:perpustakaan⟧.")],
    5: [("Captain:\n⟦1:Listen, the ⟦2:storm⟧ is coming⟧!\n◆1◆2 and ◆3,‖ take the ⟦3:rope⟧ and the ⟦4:lantern⟧\nto the ⟦5:lower deck⟧ right now.",
         "Kapten:\n⟦1:Dengar, ⟦2:badai⟧ akan datang⟧!\n◆1◆2 dan ◆3,‖ bawa ⟦3:tali⟧ dan ⟦4:lentera⟧\nke ⟦5:dek bawah⟧ sekarang juga."),
        ("Witch:\nMix ⟦1:moon dust⟧ with ⟦2:river water⟧,‖ wait ◆1 minutes,‖\nthen add ⟦3:one drop⟧ of ⟦4:honey⟧.\n◆2 will wake up⟦5:...⟧ maybe.",
         "Penyihir:\nCampur ⟦1:debu bulan⟧ dengan ⟦2:air sungai⟧,‖ tunggu ◆1 menit,‖\nlalu tambahkan ⟦3:setetes⟧ ⟦4:madu⟧.\n◆2 akan bangun⟦5:...⟧ mungkin."),
        ("Detective:\nThe ⟦1:gardener⟧ left the ⟦2:house⟧ at ◆1:◆2.\nThe ⟦3:cook⟧ saw him near the ⟦4:fountain⟧.‖\nSo who took the ⟦5:letter⟧?",
         "Detektif:\nPukul ◆1:◆2 ⟦1:tukang kebun⟧ meninggalkan ⟦2:rumah⟧.\nDi dekat ⟦4:air mancur⟧ ⟦3:juru masak⟧ melihatnya.‖\nJadi siapa yang mengambil ⟦5:surat⟧ itu?")],
}
# engine: pola, gaya [(buka, tutup)], jeda, isi, tepi depan/belakang
B = "\\"
E = {
    "RPGMAKER": ("KODE_RPGM", [(r"\C[14]", r"\C[0]"), (r"\C[2]", r"\C[0]"), (r"\C[6]", r"\C[0]")], [r"\.", r"\|", r"\.\."], [r"\N[1]", r"\V[12]", r"\N[3]"],
                 [r"\t\<", r"\>", r"\FS[24]", r"\t\<\AF[2]"], [r"\!", r"\|\^", ""]),
    "RPGMAKER_TAG": ("KODE_RPGM", [("<b>", "</b>"), ("<i>", "</i>"), ("<color=#ff0000>", "</color>")], [r"\w[20]", r"\|"], ["%1", "%2", "%3"], [r"\>", r"\SE[3]"], [r"\<", r"\!"]),
    "WOLF": ("KODE_WOLF", [(r"\c[14]", r"\c[0]"), (r"\c[2]", r"\c[0]")], [r"\.", r"\|"], [r"\cself[1]", r"\udb[0:1:2]", r"\self[3]"], [r"\f[24]", r"\E"], [r"\^", ""]),
    "RENPY": ("KODE_RENPY", [("{b}", "{/b}"), ("{color=#f00}", "{/color}"), ("{i}", "{/i}"), ("{size=+4}", "{/size}")], ["{w}", "{w=0.5}"], ["[name]", "[gold]", "[pov.nick]"],
              ["{cps=20}", "{fast}"], ["{nw}", "{p}", ""]),
    "KAG": ("KODE_TYRANO", [("[font color=0xff0000]", "[resetfont]"), ("[font size=30]", "[resetfont]")], ["[l]", "[wait time=200]"], ["%name%", "%emas%", "[emb exp=\"f.n\"]"],
            ["[cm]", "[playse storage=\"a.ogg\"]"], ["[p]", "[l][r]"]),
    "UNITY": ("KODE_UNITY", [("<color=#FF0>", "</color>"), ("<b>", "</b>"), ("<size=120%>", "</size>")], ["<pause=1>", "<br>"], ["{0}", "{player}", "<sprite=3>"],
              ["<align=left>", ""], ["<wait>", ""]),
    "GODOT": ("KODE_GODOT", [("[color=red]", "[/color]"), ("[wave amp=50]", "[/wave]"), ("[b]", "[/b]")], ["[wait=1]", "[br]"], ["{name}", "%d", "$gold"], ["[speed=2]", ""], ["[pause]", ""]),
    "UNREAL": ("KODE_UE", [("<Red>", "</>"), ("<Bold>", "</>")], [], ["{Name}", "{0}", "{Gold}"], [""], [""]),
    "GAMEMAKER": ("KODE_GM", [("[c_red]", "[/c]"), ("[wave]", "[/wave]")], ["[delay]"], ["{0}", "%s", "$1"], [""], [""]),
    "NSCRIPTER": ("KODE_NSCRIPTER", [("#FF0000", "#FFFFFF")], ["!w200", "@"], ["%10", "$5", "%name"], ["!s20"], ["@", B]),
    "CATSYSTEM2": ("KODE_CATSYS", [(r"\c2;", r"\c0;")], [r"\w5;", r"\@"], ["[Aya]", "[Rin]", "[Mio]"], [r"\pc", r"\fn"], [r"\@", ""]),
}
TINGKAT = {1: (1, .06, 0), 2: (2, .06, .9), 3: (3, .06, .9), 4: (4, .06, .9), 5: (5, .08, 1), 6: (5, .16, 1)}      # (kalimat, salah per token, tepi)
RE_TANDA = re.compile(r"⟦(\d):|⟧|◆(\d)|‖")


def hias(teks, engine, rng_kunci, tepi):
    """Teks bertanda -> teks berkode engine itu. Kunci acak sama untuk asli & jawaban."""
    _, gaya, jeda, isi, dp, bl = E[engine]
    r = random.Random(rng_kunci)
    pg = {str(k): r.choice(gaya) for k in range(1, 6)}
    pj, pd = [r.choice(jeda) if jeda else "" for _ in range(4)], [r.choice(dp) if r.random() < tepi else "" for _ in range(6)]
    pb = [r.choice(bl) if r.random() < tepi else "" for _ in range(6)]
    if r.random() < .5:
        pd = [pd[0]] * 6                       # plugin yang menaruh kode yang sama di tiap baris
    tumpuk, nj = [], [0]

    def g(m):
        if m.group(1):
            tumpuk.append(m.group(1))
            return pg[m.group(1)][0]
        if m.group(2):
            return isi[int(m.group(2)) - 1]
        if m.group(0) == "‖":
            nj[0] += 1
            return pj[nj[0] - 1]
        k = tumpuk.pop()
        t = pg[k][1]
        if tumpuk and re.match(r"\\[Cc]\[|\\c\d|#", t):
            return pg[tumpuk[-1]][0]           # warna bersarang: kembali ke warna luarnya
        return t
    bs = RE_TANDA.sub(g, teks).split("\n")
    return "\n".join(pd[k] + b + (pb[k] if k or len(bs) == 1 else "") for k, b in enumerate(bs))


def semua_kode(engine):
    _, gaya, jeda, isi, dp, bl = E[engine]
    return sorted(({x for g in gaya for x in g} | set(jeda) | set(isi) | set(dp) | set(bl) | {r"\C[0]", r"\t", r"\<", r"\AF[2]", r"\|", r"\^", r"\.", "[l]", "[r]"}) - {""}, key=len, reverse=True)


def gambar(teks, engine):
    """-> (huruf tampil, gaya per huruf, [(kode tunggal, letak huruf, di tepi baris?)]). Pembaca sendiri, bukan memakai kode aplikasi."""
    _, gaya, *_ , isi, dp, bl = E[engine]
    kode = semua_kode(engine)
    if engine not in ("RPGMAKER", "RPGMAKER_TAG"):
        kode = [k for k in kode if k not in (r"\C[0]", r"\t", r"\<", r"\AF[2]", r"\|", r"\^", r"\.") or k in str(E[engine]).replace("\\\\", "\\")]
    pemb, ptp = {g[0] for g in gaya}, {g[1] for g in gaya}
    atur = engine in ("RPGMAKER", "WOLF", "NSCRIPTER", "CATSYSTEM2")
    re_k = re.compile("|".join(map(re.escape, kode)))
    huruf, gy, tunggal, aktif = [], [], [], []
    for b in teks.split("\n"):
        mulai, kini, pos = len(huruf), [], 0
        while pos < len(b):
            m = re_k.match(b, pos)
            if m:
                k = m.group(0)
                if k in pemb:
                    aktif[:] = [k] if atur else aktif + [k]
                elif k in ptp:
                    if aktif:
                        aktif.pop()
                elif k in isi:
                    huruf.append(k)
                    gy.append(tuple(aktif))
                else:
                    kini.append((k, len(huruf)))
                pos = m.end()
                continue
            if not b[pos].isspace():
                huruf.append(b[pos])
                gy.append(tuple(aktif))
            pos += 1
        tunggal += [(k, p, "a" if p == mulai else "z" if p == len(huruf) else "") for k, p in kini]
    return huruf, gy, tunggal


def nilai(hasil, kunci, engine):
    h, g, s = gambar(hasil, engine)
    h2, g2, s2 = gambar(kunci, engine)
    if h != h2:
        return "SALAH"
    def urut(x):
        return sorted((k, t) for k, _, t in x)
    jauh = 0
    sisa = list(s2)
    for k, p, t in s:
        cocok = min((y for y in sisa if y[0] == k), key=lambda y: (abs(y[1] - p), y[2] != t), default=None)
        if cocok is None:
            return "SALAH"
        sisa.remove(cocok)
        if cocok[1] != p:
            jauh = max(jauh, 1 if (abs(cocok[1] - p) <= 15 or (t and cocok[2])) else 2)      # jeda sedikit bergeser: tidak mengganggu
    if jauh == 2:
        return "SALAH"
    if g == g2:
        return "TEPAT" if not jauh else "AMAN"
    if all(not x or x == y for x, y in zip(g, g2)):
        return "AMAN"
    # teks & jeda benar, semua warna menempel ke kata dan ditutup di baris yang sama, hanya kata sebelahnya yang kena
    def warna(x):
        return collections.Counter(a for i, a in enumerate(x) if a and (i == 0 or x[i - 1] != a))
    return "GESER" if warna(g) == warna(g2) else "SALAH"


def jadi_token(kunci, daftar):
    """Jawaban benar dalam bentuk yang dilihat AI: kode tepi dibuang (bila memang tidak dikirim), sisanya jadi token."""
    tepi = getattr(daftar, "tepi", None)
    if tepi:
        bs = kunci.split("\n")
        for k, (a, b) in enumerate(tepi):
            if k < len(bs):
                for x in (a,):
                    bs[k] = _buang(bs[k], a, True)
                bs[k] = _buang(bs[k], b, False)
        kunci = "\n".join(bs)
    for b, _, _, k in getattr(daftar, "jeda", ()):               # jeda yang dipasang aplikasi: tidak dilihat AI
        bs = kunci.split("\n")
        b = b if b < len(bs) and k in bs[b] else next((i for i, x in enumerate(bs) if k in x), 0)
        bs[b] = bs[b].replace(k, "", 1)
        kunci = "\n".join(bs)
    sisa, out, pos = list(enumerate(daftar, 1)), "", 0
    while pos < len(kunci):
        c = [x for x in sisa if x[1] and kunci.startswith(x[1], pos)]
        if c:
            x = max(c, key=lambda y: (len(y[1]), -y[0]))
            sisa.remove(x)
            out += "{%d}" % x[0]
            pos += len(x[1])
        else:
            out += kunci[pos]
            pos += 1
    return out if not sisa else None


def _buang(baris, kode, depan):
    """Kode tepi (bisa beberapa, tersela kode warna yang tetap dikirim) dibuang dari ujung baris."""
    if not kode:
        return baris
    if depan and baris.startswith(kode):
        return baris[len(kode):]
    if not depan and baris.endswith(kode):
        return baris[:-len(kode)]
    p = baris.find(kode) if depan else baris.rfind(kode)
    return baris[:p] + baris[p + len(kode):] if p >= 0 else baris


def ai_salah(t, r, q):
    """Kesalahan token ala model kecil. Peluangnya naik bersama jumlah token."""
    tok = re.findall(r"\{\d+\}", t)
    n = len(tok)
    if not n or r.random() > 1 - (1 - q) ** n:
        return t
    jenis = r.choice(["geser"] * 4 + ["tumpuk", "tukar", "hilang", "tutup_ujung", "pindah", "gabung_baris", "satu_awal"])
    if jenis == "geser" and n >= 2:
        k = min(r.choice([1, 2, 2, 3]), n - 1)
        potong = re.sub(r"\{\d+\}", "", t, count=k)
        c = iter(range(1, n + 1))
        u = re.sub(r"\{\d+\}", lambda m: "{%d}" % next(c), potong)
        return u + "".join("{%d}" % x for x in range(n - k + 1, n + 1))
    if jenis == "tumpuk":
        return re.sub(r"\{\d+\}", "", t) + "".join(sorted(tok, key=lambda x: int(x[1:-1])))
    if jenis == "tukar" and n >= 2:
        a, b = r.sample(range(n), 2)
        x = re.split(r"(\{\d+\})", t)
        x[2 * a + 1], x[2 * b + 1] = x[2 * b + 1], x[2 * a + 1]
        return "".join(x)
    if jenis == "hilang":
        return t.replace(r.choice(tok), "", 1)
    if jenis == "tutup_ujung":
        x = r.choice(tok)
        return t.replace(x, "", 1) + x
    if jenis == "satu_awal":
        x = r.choice(tok)
        return x + t.replace(x, "", 1)
    if jenis == "gabung_baris" and "\n" in t:
        a, b = t.rsplit("\n", 1)
        return a + " " + b
    if jenis == "pindah":
        x = r.choice(tok)
        s = t.replace(x, "", 1)
        p = r.choice([m.start() for m in re.finditer(" ", s)] or [0])
        return s[:p] + x + s[p:]
    return t


def ai_salah_tanda(t, r, q):
    """Kesalahan yang sama untuk kode berbentuk <1>kata</1>: satuannya pasangan (nomornya tidak bisa tertukar buka/tutup)."""
    tok = re.findall(r"</?\d+>|\{\d+\}", t)
    n = len(tok)
    if not n or r.random() > 1 - (1 - q) ** n:
        return t
    sat = list(dict.fromkeys(re.sub(r"\D", "", x) for x in tok))
    def lepas(s, u):
        return re.sub(r"</?%s>|\{%s\}" % (u, u), "", s)
    def ekor(u):
        return "{%s}" % u if "{%s}" % u in t else f"<{u}></{u}>"
    jenis = r.choice(["geser"] * 4 + ["tumpuk", "tukar", "hilang", "tutup_ujung", "pindah", "gabung_baris", "satu_awal"])
    if jenis == "geser":
        k = min(r.choice([1, 1, 2]), len(sat))
        s = t
        for u in sat[:k]:
            s = lepas(s, u)
        for a, b in zip(sat[k:], sat):
            s = re.sub(r"(</?|\{)%s(?=[>}])" % a, lambda m: m.group(1) + b, s)
        return s + "".join(ekor(u) for u in sat[len(sat) - k:])
    if jenis == "tumpuk":
        s = t
        for u in sat:
            s = lepas(s, u)
        return s + "".join(map(ekor, sat))
    if jenis == "tukar" and len(sat) >= 2:
        a, b = r.sample(sat, 2)
        return re.sub(r"(</?|\{)(%s|%s)(?=[>}])" % (a, b), lambda m: m.group(1) + (a if m.group(2) == b else b), t)
    x = r.choice(tok)
    s = t.replace(x, "", 1)
    if jenis == "hilang":
        return s
    if jenis == "tutup_ujung":
        return s + x
    if jenis == "satu_awal":
        return x + s
    if jenis == "gabung_baris" and "\n" in t:
        a, b = t.rsplit("\n", 1)
        return a + " " + b
    p = r.choice([m.start() for m in re.finditer(" ", s)] or [0])
    return s[:p] + x + s[p:]


def ai_jawab_letak(soal, kunci_s, ks, r, q):
    """AI ditanya letak tiap tanda di terjemahan yang sudah jadi. Tiap jawaban bisa salah sendiri-sendiri dengan peluang q: kata sebelahnya,
    kelebihan/kekurangan kata, tertukar dengan tanda lain, tidak dijawab, atau ditulis dengan kata yang tidak ada di kalimat."""
    sisa = {j: {k: list(v) for k, v in kunci_s.kini[j].items()} for j in kunci_s.kini}
    benar = [sisa[j][kunci_s.a.daftar[(x[0] if j == "gaya" else x) - 1]].pop(0) for j, x, _ in kunci_s.butir]
    batas, c = [0], 0                                         # letak awal/akhir kata (dihitung tanpa spasi) -> letak di teks
    peta = []
    for i, h in enumerate(kunci_s.polos):
        if h in " \t":
            batas.append(c)
        else:
            if h == "\n":
                batas += [c, c + 1]
            peta.append(i)
            c += 1
    batas = sorted({*batas, c})
    teks = lambda p, z: kunci_s.polos[peta[p]:peta[z - 1] + 1] if z > p else ""
    sebelah = lambda p, d: batas[max(0, min(len(batas) - 1, min(range(len(batas)), key=lambda i: abs(batas[i] - p)) + d))]
    out = []
    for k in ks:
        jenis = kunci_s.butir[k][0]
        v = benar[k]
        if BANDEL and r.random() < BANDEL:                    # AI keras kepala: kalimat & tanda yang sama dijawab (salah) sama terus
            r = random.Random(f"{kunci_s.asli}|{k}")
        salah = r.choice(["geser", "geser", "lebih", "kurang", "tukar", "kosong", "karang"]) if r.random() < q else ""
        if salah == "tukar":
            lain = [benar[i] for i in range(len(benar)) if i != k and kunci_s.butir[i][0] == jenis]
            v = r.choice(lain) if lain else v
        if salah == "kosong":
            continue
        if salah == "karang":
            out.append(f"{k + 1}=kata yang tidak ada")
            continue
        if jenis == "gaya":
            p, z = v
            d = r.choice([-1, 1])
            if salah == "geser":
                p, z = sebelah(p, d), sebelah(z, d)
            elif salah == "lebih":
                p, z = (sebelah(p, -1), z) if d < 0 else (p, sebelah(z, 1))
            elif salah == "kurang":
                p, z = (sebelah(p, 1), z) if d < 0 else (p, sebelah(z, -1))
            if z > p:
                out.append(f"{k + 1}={teks(p, z)}")
            continue
        p, kiri, kanan = v
        if salah in ("geser", "lebih", "kurang"):
            p, kiri, kanan = sebelah(p, r.choice([-2, -1, 1, 2])), True, True
        a, b = [x for x in batas if x < p], [x for x in batas if x > p]
        a, b = teks(a[-1], p).strip("\n") if a else "", teks(p, b[0]).strip("\n") if b else ""
        out.append(f"{k + 1}={a}{' ' if kiri and a else ''}{{{k + 1}}}{' ' if kanan and b else ''}{b}")
    return out


ULANG_TL = int(opsi("--ulang-tl", "2"))
BANDEL = float(opsi("--bandel", "0"))
PUTARAN_LETAK = int(opsi("--putaran", "4"))


def cocokkan(asli, kunci, hasil, pola, r, q):
    """Langkah sesudah terjemahan jadi: letak kode di kalimat rumit/janggal dicocokkan. -> (teks, permintaan)"""
    s = hasattr(P, "perlu_dicocokkan") and PUTARAN_LETAK and P.perlu_dicocokkan(asli, hasil, pola)
    if not s:
        return hasil, 0
    ks = P.soal_letak(asli, kunci, pola)
    if not ks or ks.padat != s.padat:
        return hasil, 0
    jawaban, belum = [], list(range(len(s.butir)))
    for ke in range(PUTARAN_LETAK):
        jwb = "\n".join("1." + x for x in ai_jawab_letak(s, ks, belum, r, q))
        jawaban.append(P.urai_jawaban_letak(jwb, [(1, s, belum)]).get(1, {}))
        belum = P.putuskan_letak(s, jawaban)[1]
        if not belum:
            break
    return P.pilih_letak(s, jawaban)[0], len(jawaban)


def satu(asli, kunci, pola, r, q):
    h, n = satu_terjemah(asli, kunci, pola, r, q)
    if h is None:
        return h, n
    h, m = cocokkan(asli, kunci, h, pola, r, q)
    return h, n + m


def satu_terjemah(asli, kunci, pola, r, q):
    """-> (hasil, permintaan ke AI)"""
    topeng, daftar = P.topeng_ai(asli, pola) if hasattr(P, "topeng_ai") else P.lindungi_tl(asli, pola)
    benar = jadi_token(kunci, daftar)
    assert benar is not None, (asli, kunci, topeng, daftar, getattr(daftar, "tepi", None))
    sebelum, baru, cad = None, hasattr(P, "terima_letak"), None
    for ke in range(3 if baru else 2):                            # aplikasi: dua kali, lalu sekali di penyedia lain
        if baru and daftar.tanda:
            jwb = P.dari_tanda(ai_salah_tanda(P.ke_tanda(benar, daftar), r, q).replace("\n", "<BR>"), daftar)
        else:
            jwb = ai_salah(benar, r, q).replace("\n", "<BR>")
        bersih = P.perbaiki_token(P.rapikan_br(topeng, jwb))
        t, ok = P.pulihkan(bersih, daftar)
        if not ok:
            cad = bersih
            if sebelum and ke:
                return sebelum[0], ke + 1
            if ke == 0 or not baru:
                continue
            t = P.lengkapi_kode(bersih, daftar)                   # dua kali kodenya hilang: dilengkapi sendiri
            t, ok = P.pulihkan(t, daftar) if t else ("", False)
            if not ok:
                continue
        if not baru:
            return t, ke + 1
        t, n, lagi = P.terima_letak(asli, t, pola, sebelum)
        if not lagi or ke + 1 >= ULANG_TL:
            return t, ke + 1
        sebelum = (t, n, ke + 1)
    return sebelum and sebelum[0], ke + 1


def jalankan(tingkat, engine, ulang=3, benih=7):
    lv, q, tepi = TINGKAT[tingkat]
    pola = getattr(P, E[engine][0])
    hit, contoh, minta = collections.Counter(), [], 0
    lama = []
    for u in range(ulang):
        for k, (o, t) in enumerate(KALIMAT[lv]):
            kn = f"{benih}-{tingkat}-{engine}-{u}-{k}"
            asli, kunci = hias(o, engine, kn, tepi), hias(t, engine, kn, tepi)
            r = random.Random("ai" + kn)
            h, n = satu(asli, kunci, pola, r, q)
            minta += n
            v = "GAGAL" if h is None else nilai(h, kunci, engine)
            hit[v] += 1
            lama.append({"original": asli, "translation": h or asli, "kunci": kunci, "nilai": v})
            if v != "TEPAT":
                contoh.append((v, asli, h, kunci))
    return hit, contoh, minta, lama


def terjemahan_lama(tingkat, engine, ulang=10, benih=11):
    """Game yang sudah diterjemahkan versi lama (semua kode dikirim ke AI, letaknya tidak diperiksa) -> dirapikan tanpa AI.
    -> (sebelum, sesudah, jumlah terjemahan benar yang ikut berubah)"""
    lv, q, tepi = TINGKAT[tingkat]
    pola = getattr(P, E[engine][0])
    es = []
    for u in range(ulang):
        for k, (o, t) in enumerate(KALIMAT[lv]):
            kn = f"{benih}-{tingkat}-{engine}-{u}-{k}"
            asli, kunci = hias(o, engine, kn, tepi), hias(t, engine, kn, tepi)
            m, daftar = P.lindungi_tl(asli, pola)
            r = random.Random("ai" + kn)
            for _ in range(2):
                h, ok = P.pulihkan(P.rapikan_br(m, ai_salah(jadi_token(kunci, daftar), r, q)), daftar)
                if ok:
                    break
            es.append({"original": asli, "translation": h if ok else asli, "kunci": kunci, "sumber": "ai"})
    awal = [nilai(e["translation"], e["kunci"], engine) for e in es]
    P.rapikan_letak_semua(es, pola)
    akhir = [nilai(e["translation"], e["kunci"], engine) for e in es]
    return collections.Counter(awal), collections.Counter(akhir), sum(a == "TEPAT" != b for a, b in zip(awal, akhir)), \
        [(a, b, e["original"], e.get("riwayat"), e["translation"]) for a, b, e in zip(awal, akhir, es) if a == "TEPAT" != b]


if __name__ == "__main__" and "--lama" in sys.argv:
    KL = ("TEPAT", "AMAN", "GESER", "SALAH")
    for t in TINGKAT:
        a, b, rusak, n = collections.Counter(), collections.Counter(), 0, 0
        for e in (opsi("--engine") or ",".join(E)).split(","):
            x, y, r, c = terjemahan_lama(t, e, int(opsi("--ulang", "10")))
            a, b, rusak = a + x, b + y, rusak + r
            for z in c[:2]:
                print("  RUSAK", e, z)
        n = sum(a.values())
        print(f"Tingkat {t}: " + " -> ".join(", ".join(f"{k.lower()} {100 * v[k] / n:.1f}%" for k in KL) for v in (a, b)) + f"; terjemahan benar yang ikut berubah: {rusak}")
    sys.exit()

if __name__ == "__main__":
    tk = opsi("--tingkat", "1-6").split("-")
    tk = range(int(tk[0]), int(tk[-1]) + 1)
    ul = int(opsi("--ulang", "40"))
    mesin = (opsi("--engine") or ",".join(E)).split(",")
    hasil = {}
    print(f"{'':14}" + "".join(f"   Tingkat {t}: tepat/aman/geser/salah/gagal " for t in tk))
    for e in mesin:
        s = f"{e:14}"
        for t in tk:
            h, c, m, lama = jalankan(t, e, ul)
            n = sum(h.values())
            hasil[f"{e}-{t}"] = {**{k: round(100 * h[k] / n, 1) for k in ("TEPAT", "AMAN", "GESER", "SALAH", "GAGAL")}, "minta": round(m / n, 3)}
            s += "   " + " ".join(f"{100 * h[k] / n:5.1f}" for k in ("TEPAT", "AMAN", "GESER", "SALAH", "GAGAL")) + f" ({m / n:.2f}x)   "
            for v, a, b, k in c[:int(opsi("--contoh", "0"))]:
                print(f"--- {v} {e} T{t}\n  ASLI  {a!r}\n  HASIL {b!r}\n  KUNCI {k!r}")
        print(s)
    if opsi("--json"):
        json.dump(hasil, open(opsi("--json"), "w"), indent=1)
    for t in tk:
        x = [hasil[f"{e}-{t}"] for e in mesin]
        print(f"Tingkat {t}: " + ", ".join(f"{k.lower()} {sum(y[k] for y in x) / len(x):.1f}%" for k in ("TEPAT", "AMAN", "GESER", "SALAH", "GAGAL"))
              + f", permintaan {sum(y['minta'] for y in x) / len(x):.2f}x")
