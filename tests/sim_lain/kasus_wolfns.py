# Kasus simulasi Wolf RPG Editor dan NScripter: data ditulis sendiri dari susunan format yang diketahui.
import os
import re
import struct

from bangun_lain import Catat, periksa_baca, random_bytes, teks_buka, tulis
from sim_kalimat import kal


# ---------------------------------------------------------------- Wolf
def _ws(t, enc="cp932"):
    b = t.encode(enc) + b"\0"
    return struct.pack("<i", len(b)) + b


def _wi(*v):
    return struct.pack("<" + "i" * len(v), *v)


class GameWolf:
    def __init__(self):
        self.c, self.peta, self.ce, self.db = Catat(), {}, {}, []

    @staticmethod
    def cmd(cid, args=(), strs=(), ind=0):
        return bytes([len(args) + 1]) + _wi(cid, *args) + bytes([ind, len(strs)]) + b"".join(_ws(x) for x in strs) + b"\0"

    def _daftar(self, cmds):
        cmds = cmds + [self.cmd(0)]
        return _wi(len(cmds)) + b"".join(cmds)

    def mps(self, cmds):
        hal = _wi(0) + _ws("chara.png") + bytes(4 + 1 + 4 + 32 + 4 + 2) + _wi(0) + self._daftar(cmds) + b"\x03\0\0\0" + bytes(3) + b"\x7a"
        ev = b"\x6f\x39\x30\0\0" + _wi(0) + _ws("EV0") + _wi(1, 2) + _wi(1) + bytes(4) + b"\x79" + hal + b"\x70"
        return bytes(10) + b"WOLFM\0" + bytes(4) + _wi(0x64) + b"\x65" + _ws("なし") + _wi(0, 2, 2, 1) + bytes(48) + ev + b"\x66"

    def ce_dat(self):
        m, out = _wi(10), b""
        for i, cmds in self.ce.items():
            out += (b"\x8e" + _wi(i, 0) + bytes(7) + _ws(f"共通{i}") + self._daftar(cmds) + _ws("") + _ws("説明メモ") + b"\x8f" + m + _ws("") * 10
                    + m + bytes(10) + m + _wi(0) * 10 + m + _wi(0) * 10 + bytes(0x1D) + _ws("") * 100 + b"\x91" + _ws("") + b"\x91")
        return bytes([0, 0x57, 0, 0, 0x4F, 0x4C, 0, 0x46, 0x43, 0, 0x8F]) + _wi(len(self.ce)) + out + b"\x8f"

    def db_dat(self):
        out = b"\0" + bytes([0x57, 0, 0, 0x4F, 0x4C, 0, 0x46, 0x4D, 0, 0xC1]) + _wi(len(self.db))
        pro = _wi(len(self.db))
        for nama, kolom, baris in self.db:
            out += b"\xfe\xff\xff\xff" + _wi(0) + _wi(len(kolom), *[2000 + i for i in range(len(kolom))]) + _wi(len(baris)) + b"".join(_ws(x) for b in baris for x in b)
            pro += (_ws(nama) + _wi(len(kolom)) + b"".join(_ws(k) for k in kolom) + _wi(len(baris)) + b"".join(_ws(b[0]) for b in baris) + _ws("メモ")
                    + _wi(len(kolom)) + bytes(len(kolom)) + _wi(len(kolom)) + _ws("") * len(kolom) + _wi(len(kolom)) + _wi(0) * len(kolom)
                    + _wi(len(kolom)) + _wi(0) * len(kolom) + _wi(len(kolom)) + _wi(0) * len(kolom))
        return out + b"\xc1", pro

    def hasil(self, g, acak=(), **op):
        d = g + "/Data"
        for k, v in self.peta.items():
            tulis(g, f"Data/MapData/{k}.mps", random_bytes(4000, 7) if k in acak else self.mps(v))
        tulis(g, "Data/BasicData/CommonEvent.dat", self.ce_dat())
        a, b = self.db_dat()
        tulis(g, "Data/BasicData/DataBase.dat", a), tulis(g, "Data/BasicData/DataBase.project", b)
        tulis(g, "Data/BasicData/Game.dat", bytes(8)), tulis(g, "Game.exe", b"MZ" + bytes(99))

        def baca(_g):
            out = {}
            for r, _, fs in os.walk(d):
                for f in sorted(fs):
                    x = open(os.path.join(r, f), "rb").read()
                    if f[:-4] in acak:
                        continue
                    i, p, n = 0, 0, 0                         # semua string berpanjang: dicari dari bentuknya sendiri, sisanya harus tetap
                    sisa = b""
                    while i < len(x):
                        k = struct.unpack_from("<i", x, i)[0] if i + 4 <= len(x) else 0
                        s = x[i + 4:i + 4 + k]
                        if 3 <= k < 4000 and len(s) == k and s[-1] == 0 and 0 not in s[:-1] and all(c >= 32 or c in (10, 13) for c in s[:-1]):
                            out[f"{f}/{n}"] = s[:-1].decode("cp932", "replace").replace("\r\n", "\n")
                            sisa += x[p:i] + b"@"
                            i = p = i + 4 + k
                            n += 1
                        else:
                            i += 1
                    out[f"{f}/sisa"] = (sisa + x[p:]).hex()
            return out
        import unicodedata

        def longgar(t):                                        # Inject membungkus baris dan mengganti huruf yang tidak ada di Shift-JIS
            return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
        return self.c.hasil(periksa_baca(baca, baca(g), longgar=longgar), **op)


C = GameWolf.cmd


def wolf(gm, a=0):
    k = kal("ja", a, 12)
    gm.peta["Map001"] = [C(101, (), [f"春香\r\n{k[0]}\r\n{k[1]}"]), C(102, (2,), ["海へ行く", "家に帰る"]), C(103, (), ["開発メモ：ここを直す"]),
                         C(150, (0x20, 1), [k[2]]), C(150, (0, 2), ["Picture/umi.png"]), C(106, (), ["デバッグの文字です"]),
                         C(122, (3000005, 0), [k[3]]), C(101, (), ["\\s[5]と書いてある。"]), C(122, (3000009, 0), ["待機"]),
                         C(112, (1, 3000009), ["待機"]), C(140, (0,), ["Sound/波の音.ogg"]), C(212, (), ["ループ開始"]), C(213, (), ["ループ開始"]),
                         C(210, (500001, 0x11), ["", k[4]]), C(210, (500001, 0x11), ["", "漁師"]), C(210, (500002, 0x11), ["", "顔_笑顔"])]
    gm.ce[1] = [C(101, (), ["\\cself[5]は笑った。"])]
    gm.ce[2] = [C(150, (0, 2), ["\\cself[5].png"]), C(101, (), [k[5]])]
    gm.ce[3] = [C(300, (0,), ["共通1", k[6]]), C(250, (1, 2, 3), [k[7], "技能", "", "説明"])]
    gm.db += [("アイテム", ["名前", "説明", "使用時アニメ"], [["薬草", k[8], "光の輪"], ["古い鍵", k[9], "なし"], ["ランプ", k[10], "火の粉"]])]
    gm.c.t(k[0], k[1], k[2], k[3], k[4], k[5], k[6], k[7], k[8], k[9], k[10], "海へ行く", "家に帰る", "と書いてある。", "漁師", "は笑った。", "薬草", "古い鍵", "ランプ")
    gm.c.k("開発メモ：ここを直す", "Picture/umi.png", "デバッグの文字です", "待機", "Sound/波の音.ogg", "ループ開始", "顔_笑顔", "共通1", "光の輪", "火の粉", "技能")
    gm.c.netral += ["なし", "春香"]
    return gm


@kasus("WOLFNS", "latih", "wolf-dasar")
def _(g):
    return wolf(GameWolf()).hasil(g)


@kasus("WOLFNS", "latih", "wolf-satu-peta-terkunci")
def _(g):
    gm = wolf(GameWolf(), 4)
    gm.peta["Map002"] = []
    return gm.hasil(g, acak=("Map002",), terkunci=["Map002.mps"])


# ---------------------------------------------------------------- NScripter
class GameNS:
    def __init__(self, dat=False, enc="cp932"):
        self.dat, self.enc, self.c, self.t = dat, enc, Catat(), []

    def b(self, teks, benar=(), salah=()):
        self.t.append(teks)
        self.c.t(list(benar)), self.c.k(list(salah))

    def hasil(self, g, **op):
        raw = "\n".join(self.t).replace("\n", "\r\n").encode(self.enc)
        tulis(g, "nscript.dat" if self.dat else "0.txt", bytes(x ^ 0x84 for x in raw) if self.dat else raw)
        tulis(g, "arc.nsa", bytes(8))
        if not self.dat:
            tulis(g, "default.ttf", bytes(8))

        def baca(d):
            p = os.path.join(d, "nscript.dat" if self.dat else "0.txt")
            x = open(p, "rb").read()
            t = (bytes(y ^ 0x84 for y in x) if self.dat else x).decode(self.enc, "replace").replace("\r\n", "\n")
            out, kum = {}, []
            for s in t.split("\n") + [";"]:                    # baris teks berurutan = satu blok
                u = re.sub(r"^(!\w+|#[0-9A-Fa-f]{6}|[$%]\d+)+", "", s.strip())
                if u and (ord(u[0]) > 127 or u[0] == "`"):
                    kum.append(s.replace("`", ""))
                    continue
                if kum:
                    out[f"b{len(out)}"], kum = "\n".join(kum), []
                if s.strip():
                    out[f"b{len(out)}"] = s
            return out

        def longgar(t):
            import unicodedata
            t = t.replace("？", "?").replace("！", "!").replace("`", "").replace('"', "")
            return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
        return self.c.hasil(periksa_baca(baca, baca(g), longgar=longgar), **op)


def ns(gm, a=0):
    k = kal("ja", a, 14)
    gm.b(f'''*define
caption "港の朝"
savename "セーブ","ロード","しおり"
versionstr "港の朝 1.0","2024"
defsub namae
defsub kaisetu
defsub oto
numalias bgm_umi,5
game
*start
; 開発メモ
bg "image\\umi.jpg",1
bgm "bgm\\波の音.ogg"
mov $5,"春香"
mov $7,"夜の道"
if $7="夜の道" goto *yoru
oto "鐘の音"
namae "漁師"
{k[0]}@
{k[1]}\\
!s50{k[2]}\\
#FF0000{k[3]}@
$5さんが来た。\\
`「{k[4]}」\\
select "海へ行く",*umi,
       "家に帰る",*ie
*umi
lsp 5,":s26,26,0;#FFFFFF{k[5]}",10,20
lsp 6,":a/2,300,3;image\\花.png",10,20
kaisetu "{k[6]}",3
if %1=1 mov $8,"{k[7]}"
strsp 9,$8,10,10
mesbox "{k[8]}","確認"
end
*namae
getparam $20
lsp 30,":s20,20,0;#FFFFFF"+$20,0,0
return
*kaisetu
getparam $21,%21
mov $22,$21
puttext $22
return
*oto
getparam $23
dwave 0,"se\\"+$23+".wav"
return''', ["港の朝", "セーブ", "ロード", "しおり", k[0], k[1], k[2], k[3], k[4], k[5], k[6], k[7], k[8], "確認", "春香", "漁師", "海へ行く", "家に帰る", "さんが来た。"],
         ["開発メモ", "夜の道", "鐘の音", "bgm\\波の音.ogg"])
    return gm


@kasus("WOLFNS", "latih", "ns-teks-biasa")
def _(g):
    return ns(GameNS()).hasil(g)


@kasus("WOLFNS", "latih", "ns-dat")
def _(g):
    return ns(GameNS(True), 6).hasil(g)


@kasus("WOLFNS", "latih", "ns-inggris")
def _(g):
    k = kal("en", 3, 8)
    gm = GameNS(enc="utf-8")
    gm.b(f'''*define
caption "Harbor Morning"
defsub talker
game
*start
mov $1,"day one"
talker `Mira`
`{k[0]}@
`{k[1]}\\
select `Go to the sea`,*a,`Go home`,*b
*a
lsp 2,":s26,26,0;#FFFFFFNew chapter",0,0
if $1="day one" goto *b
*b
`"{k[2]}"\\
goto *start
*talker
getparam $2
lsp 9,":s20,20,0;"+$2,0,0
return''', ["Harbor Morning", "Mira", k[0], k[1], k[2], "Go to the sea", "Go home", "New chapter"], ["day one"])
    return gm.hasil(g)


@kasus("WOLFNS", "latih", "ns-terkunci")
def _(g):
    tulis(g, "nscr_sec.dat", random_bytes(9000)), tulis(g, "arc.nsa", bytes(8))
    return Catat().hasil(lambda *_: dict(tl=0, masuk=0, rusak=[]), terkunci=["nscr_sec.dat"])


# ---------------------------------------------------------------- sisihan
@kasus("WOLFNS", "sisihan", "wolf-toko")
def _(g):
    """Database musuh dan toko, teks lewat variabel dan pilihan banyak, kalimat Inggris."""
    gm = GameWolf()
    k = kal("ja", 60, 10)
    e = kal("en", 60, 3)
    gm.peta["町"] = [C(101, (), [f"@1\r\n店主\r\n「{k[0]}」"]), C(102, (3,), ["買う", "売る", "やめる"]), C(101, (), [e[0]]),
                    C(122, (3000001, 0), ["銀の剣"]), C(101, (), ["\\s[1]を手に入れた！"]), C(122, (3000002, 0), ["町の広場"]), C(112, (1, 3000002), ["町の広場"]),
                    C(210, (500007, 0x21), ["", k[1], "決定音"]), C(210, (500007, 0x21), ["", "はい", "決定音"])]
    gm.ce[7] = [C(101, (), ["\\cself[5]"]), C(140, (0,), ["\\cself[6]"]), C(122, (1600010, 0), ["勝利"]), C(150, (0x20, 1), ["\\cself[10]！"])]
    gm.db += [("敵", ["敵の名前", "画像ファイル", "図鑑の文"], [["森の狼", "敵/狼", k[2]], ["石の番人", "敵/番人", k[3]]]),
              ("町の人", ["名前", "セリフ1", "セリフ2", "歩行グラフィック"], [["少年", k[4], k[5], "少年歩き"], ["Baker", e[1], e[2], "パン屋歩き"]])]
    gm.c.t(k[:6], e, "買う", "売る", "やめる", "銀の剣", "を手に入れた！", "はい", "勝利", "森の狼", "石の番人", "少年", "Baker")
    gm.c.k("町の広場", "決定音", "敵/狼", "敵/番人", "少年歩き", "パン屋歩き")
    gm.c.netral += ["店主", "！"]
    return gm.hasil(g)


@kasus("WOLFNS", "sisihan", "ns-rpg")
def _(g):
    """Gaya lain: ':' beruntun, csel, stralias, if bertingkat, tanda baca di awal, komentar di ujung, nama lewat perintah beruntun."""
    k = kal("ja", 70, 12)
    gm = GameNS(True)
    gm.b(f"""*define
defsub say
defsub bgset
stralias ttl,"旅の終わり"
stralias pth,"画像の場所"
rmenu "セーブ",save,"終わる",end
game
*start
bg black,1:lsp 1,":s24,24,0;#FFFFFF{k[0]}",5,5:print 1 ;「説明」
caption ttl
say "旅人","{k[1]}"
say "少女","{k[2]}"
bgset "夜の町",5
……{k[3]}@
（{k[4]}）\\
if $3="剣士" && %2>5 mov $4,"強い剣士" : goto *b
mov $3,"剣士"
$4と$4の友。\\
csel "北へ",*n,"南へ",*s
*b
selgosub "はい",*y,
 "いいえ",*n
!w500{k[5]}!w300{k[6]}\\
br
end
*say
getparam $30,$31
strsp 3,$30,0,0,10,1,20,20,0,0,1,1
strsp 4,$31,0,0,10,1,20,20,0,0,1,1
return
*bgset
getparam $40,%40
bg $40,%40
return""", ["セーブ", "終わる", k[0], k[1], k[2], k[3], k[4], k[5], k[6], "旅人", "少女", "強い剣士", "の友。", "北へ", "南へ", "はい", "いいえ", "旅の終わり"],
         ["画像の場所", "夜の町", "剣士", "「説明」"])
    return gm.hasil(g)


@kasus("WOLFNS", "sisihan", "wolf-arsip-asing")
def _(g):
    """Arsip .wolf yang berkunci sendiri: dikenali, dijelaskan, tidak disentuh."""
    tulis(g, "Data.wolf", b"DX\x08\0" + random_bytes(60000, 5)), tulis(g, "Game.exe", b"MZ" + bytes(99))
    return Catat().hasil(lambda *_: dict(tl=0, masuk=0, rusak=[]), terkunci=["Data.wolf"])
