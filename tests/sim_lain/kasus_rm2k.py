# Kasus simulasi RPG Maker 2000/2003: file LCF (RPG_RT.ldb, RPG_RT.lmt, MapXXXX.lmu) ditulis sendiri, dibaca lagi oleh pembaca kecil di sini.
import os
import random
import re
import unicodedata

from bangun_lain import Catat, periksa_baca, tulis
from sim_kalimat import kal


def ber(v):
    v &= 0xFFFFFFFF
    out = [v & 0x7F]
    while v > 0x7F:
        v >>= 7
        out.append(0x80 | v & 0x7F)
    return bytes(reversed(out))


def st(*c, tutup=True):
    """struct LCF dari pasangan (id, isi bytes)."""
    return b"".join(ber(i) + ber(len(b)) + b for i, b in c) + (b"\0" if tutup else b"")


def arr(items):
    return ber(len(items)) + b"".join(ber(i) + s for i, s in items)


class Buku:
    """Pembaca LCF terpisah: BER, struct, larik, daftar perintah."""

    def __init__(self, b):
        self.b, self.p = b, 0

    def n(self):
        v = 0
        while True:
            c = self.b[self.p]
            self.p += 1
            v = v << 7 | c & 0x7F
            if c < 0x80:
                return v

    def s(self, k):
        x = self.b[self.p:self.p + k]
        assert len(x) == k, "terpotong"
        self.p += k
        return x

    def struct(self):
        out = {}
        while self.p < len(self.b):
            i = self.n()
            if i == 0:
                break
            out[i] = self.s(self.n())
        return out

    def larik(self):
        return [(self.n(), self.struct()) for _ in range(self.n())]

    def cmds(self):
        out = []
        while self.b[self.p:self.p + 4] != b"\0\0\0\0":
            k, i = self.n(), self.n()
            t = self.s(self.n())
            out.append((k, i, t, [self.n() for _ in range(self.n())]))
        assert self.p + 4 == len(self.b), "ekor perintah"
        return out


class GameRM2K:
    def __init__(self, enc="cp932", tahun=2000, ini=""):
        self.enc, self.tahun, self.ini, self.c = enc, tahun, ini, Catat()
        self.peta, self.umum, self.pasukan, self.db, self.istilah = {}, [], [], {}, []

    def e(self, t):
        return t.encode(self.enc)

    def cmd(self, kode, teks="", *par, ind=0):
        return ber(kode) + ber(ind) + ber(len(self.e(teks))) + self.e(teks) + ber(len(par)) + b"".join(ber(x) for x in par)

    def pesan(self, *baris, ind=0, catat=True):
        if catat:
            self.c.t("\n".join(baris))
        return b"".join(self.cmd(10110 if i == 0 else 20110, b, ind=ind) for i, b in enumerate(baris))

    def pilih(self, opsi, isi, batal=0, ind=0):
        self.c.t(opsi)
        out = self.cmd(10140, "/".join(opsi), batal, ind=ind)
        for i, o in enumerate(opsi):
            out += self.cmd(20140, o, i, ind=ind) + isi[i](ind + 1) + self.cmd(10, "", ind=ind + 1)
        if batal == len(opsi) + 1:
            out += self.cmd(20140, "", 4, ind=ind) + self.cmd(10, "", ind=ind + 1)
        return out + self.cmd(20141, "", ind=ind)

    def _cmds(self, b, uk, isi):
        b = b + bytes(4)
        return [(uk, ber(len(b))), (isi, b)]

    def lmu(self, evs):
        items = []
        for i, (nama, hal) in enumerate(evs, 1):
            hs = [(k, st((0x02, st((1, b"\x01"))), (0x15, self.e("主人公1") if self.enc == "cp932" else b"hero"), (0x21, b"\1"), *self._cmds(b, 0x33, 0x34))) for k, b in enumerate(hal, 1)]
            items.append((i, st((0x01, self.e(nama)), (0x02, ber(i)), (0x03, ber(9)), (0x05, arr(hs)))))
        return ber(10) + b"LcfMapUnit" + st((0x01, b"\x01"), (0x02, ber(20)), (0x47, bytes(300)), (0x48, bytes(300)), (0x51, arr(items)), (0x5B, ber(3)))

    def ldb(self):
        def daftar(k, *kol):
            return arr([(i, st(*[(kid, x if isinstance(x, bytes) else self.e(x)) for kid, x in zip(kol, baris) if x is not None])) for i, baris in enumerate(self.db.get(k, []), 1)])
        c = [(0x0B, daftar("aktor", 0x01, 0x02, 0x03, 0x43)), (0x0C, daftar("jurus", 0x01, 0x02, 0x03, 0x04, 0x07)), (0x0D, daftar("barang", 0x01, 0x02)), (0x0E, daftar("musuh", 0x01, 0x02)),
             (0x0F, arr([(i, st((0x01, self.e(n)), (0x0B, arr([(1, st((0x02, b"\0"), *self._cmds(b, 0x0B, 0x0C)))])))) for i, (n, b) in enumerate(self.pasukan, 1)])),
             (0x10, daftar("medan", 0x01)), (0x11, daftar("sifat", 0x01)), (0x12, daftar("status", 0x01, 0x33, 0x34, 0x35, 0x36, 0x37)), (0x13, daftar("animasi", 0x01, 0x02)), (0x14, daftar("ubin", 0x01, 0x02)),
             (0x15, st(*[(i, self.e(t)) for i, t in self.istilah])), (0x16, st((0x0B, self.e("title")), (0x15, b"\1"))), (0x17, daftar("saklar", 0x01)), (0x18, daftar("variabel", 0x01)),
             (0x19, arr([(i, st((0x01, self.e(n)), (0x0B, b"\5"), *self._cmds(b, 0x15, 0x16))) for i, (n, b) in enumerate(self.umum, 1)]))]
        if self.tahun == 2003:
            c += [(0x1D, st((0x02, b"\1"), (0x0A, daftar("perintah", 0x01, 0x02)))), (0x1E, daftar("kelas", 0x01))]
        return ber(11) + b"LcfDataBase" + st(*c, tutup=False)

    def hasil(self, g, acak=(), **op):
        for k, v in self.peta.items():
            tulis(g, f"Map{k:04d}.lmu", random.Random(k).randbytes(3000) if k in acak else self.lmu(v))
        tulis(g, "RPG_RT.ldb", self.ldb())
        tulis(g, "RPG_RT.lmt", ber(10) + b"LcfMapTree" + arr([(k, st((0x01, self.e(f"MAP{k:04d}")), (0x04, b"\1"))) for k in self.peta]) + ber(1) + ber(1) + st((1, b"\1")))
        tulis(g, "RPG_RT.exe", b"MZ" + bytes(99)), tulis(g, "RPG_RT.ini", "[RPG_RT]\r\nGameTitle=Game\r\n" + self.ini)
        enc, nama_kini = self.enc, set()

        def cmds(j, b, ind, k_uk, out):
            assert Buku(ind[k_uk]).n() == len(b), f"ukuran perintah salah {j}"
            no, pesan, awal, opsi = 0, [], None, {}
            nama_kini.update(t.decode(enc) for kode, _i, t, _p in Buku(b).cmds() if kode == 10610)

            def tutup():
                nonlocal pesan
                if pesan:
                    out[f"{j}/{no}/pesan"] = "\n".join(pesan)
                    pesan = []
            for kode, i, t, par in Buku(b).cmds():
                t = t.decode(enc)
                if kode in (10110, 20110):
                    if kode == 20110:
                        assert pesan, "baris lanjutan tanpa kotak"
                    awal = 1 if kode == 10110 else awal + 1
                    assert awal <= 4, "lebih dari 4 baris"
                    pesan.append(t)
                    continue
                tutup()
                no += 1
                if kode == 10140:
                    opsi[i] = t.split("/")
                    for q, o in enumerate(opsi[i]):
                        out[f"{j}/{no}/opsi{q}"] = o
                    t = ""
                elif kode == 20140 and par and par[0] < len(opsi.get(i, ())):
                    out[f"{j}/{no}/cabang"] = "cocok" if t == opsi[i][par[0]] else f"beda {t} / {opsi[i][par[0]]}"
                    t = ""
                elif kode == 12010 and par[0] == 5 and par[2] == 1:
                    out[f"{j}/{no}/syarat"] = "nama dikenal" if t in nama_kini else f"nama {t} tidak ada lagi"
                    t = ""
                out[f"{j}/{no}"] = f"{kode} {i} {par}"
                if t:
                    out[f"{j}/{no}/s"] = t
            tutup()

        def baca(gg):
            out = {}
            nama_kini.clear()
            for f in sorted(os.listdir(gg)):
                b = open(os.path.join(gg, f), "rb").read()
                if f.endswith(".lmu") and int(f[3:7]) not in acak:
                    u = Buku(b)
                    u.s(u.n())
                    akar = u.struct()
                    assert u.p == len(b)
                    for i, ev in Buku(akar.pop(0x51)).larik():
                        for h, hal in Buku(ev.pop(5)).larik():
                            cmds(f"{f}/{i}/{h}", hal.pop(0x34), hal, 0x33, out)
                            hal.pop(0x33)
                            out[f"{f}/{i}/{h}/lain"] = repr(hal)
                        out[f"{f}/{i}/lain"] = repr(ev)
                    out[f"{f}/lain"] = repr(akar)
                elif f == "RPG_RT.ldb":
                    u = Buku(b)
                    u.s(u.n())
                    akar = u.struct()
                    assert u.p == len(b)
                    for i, e in Buku(akar.pop(0x0F)).larik():
                        for h, hal in Buku(e.pop(0x0B)).larik():
                            cmds(f"pasukan/{i}/{h}", hal.pop(0x0C), hal, 0x0B, out)
                        out[f"pasukan/{i}"] = repr(e)
                    for i, e in Buku(akar.pop(0x19)).larik():
                        cmds(f"umum/{i}", e.pop(0x16), e, 0x15, out)
                        out[f"umum/{i}/nama"] = e[1].decode(enc)
                    if 0x1D in akar:
                        for i, e in Buku(Buku(akar.pop(0x1D)).struct()[0x0A]).larik():
                            out[f"perintah/{i}"] = e[1].decode(enc)
                    for k, x in Buku(akar.pop(0x15)).struct().items():
                        out[f"istilah/{k:x}"] = x.decode(enc)
                    akar.pop(0x16)
                    for k, x in akar.items():
                        for i, e in Buku(x).larik():
                            for q, y in e.items():
                                out[f"db/{k:x}/{i}/{q:x}"] = y.decode(enc) if y and (k, q) not in ((0xC, 7), (0xB, 3)) else repr(y)
            return out

        def longgar(t):
            return "".join(c for c in unicodedata.normalize("NFKD", t.replace("／", "/")) if not unicodedata.combining(c))
        return self.c.hasil(periksa_baca(baca, baca(g), longgar=longgar), **op)


SAKLAR = {"ja": ["扉が開いた", "村長と話した"], "en": ["Door Opened", "Talked To Elder"], "ru": ["Дверь открыта", "Говорил со старостой"]}


def isi_rm2k(gm, bhs="ja", a=0, kata=None, kalimat=None):
    """Game kecil lengkap: dialog, wajah, pilihan bercabang, ganti nama, syarat nama, pertempuran, database, istilah."""
    k = kalimat or kal(bhs, a, 40)
    w = kata or {"ja": ["春香", "勇者", "薬草", "炎の剣", "スライム", "毒", "はい", "いいえ", "海へ行く", "町に戻る", "火", "漁師の娘", "攻撃", "防御"],
                 "en": ["Haruka", "Hero", "Healing Herb", "Flame Sword", "Slime", "Poison", "Yes", "No", "Go to the sea", "Return to town", "Fire", "Fisher Girl", "Attack", "Defend"]}[bhs]
    M, C = gm.pesan, gm.cmd
    aset = "主人公" if gm.enc == "cp932" else "Hero"
    ev1 = (C(12410, k[30]) + C(22410, k[31]) + C(10130, aset + "1", 2, 0, 0) + M(k[0]) + M(w[0] + (":" if bhs != "ja" else "「") + k[1], k[2])
           + C(10130, "", 0, 0, 0) + gm.pilih([w[8], w[9]], [lambda i: M(k[3], ind=i), lambda i: M(k[4], ind=i) + gm.pilih([w[6], w[7]], [lambda q: M(k[5], ind=q), lambda q: b""], batal=2, ind=i)], batal=3)
           + C(11110, aset + "2", 1, 0, 160, 120) + C(10610, w[1], 1) + C(12010, w[1], 5, 1, 1, ind=0) + M(k[6], ind=1) + C(10, "", ind=1) + C(22011, ""))
    ev2 = M("\\C[2]" + k[7] + "\\C[0]", "\\N[1]" + k[8], k[9], k[10]) + M(k[11] + "\\!\\." + k[12][:6] + "\\^") + C(10620, w[11], 1) + C(11510, "Town", 100) + C(12330, "", 5)
    gm.peta[1] = [("EV0001", [ev1, M(k[13])]), (w[0], [ev2])]
    gm.peta[2] = [("EV0001", [M(k[14], k[15])])]
    gm.umum = [(k[32][:8], M(k[16]) + C(11550, "Bell", 90)), ("menu", b"")]
    gm.pasukan = [(w[4] + "x2", C(10110, k[17]) + C(13310, "", 1))]
    gm.db = {"aktor": [[w[0], w[1], b"\1", None], [w[11], "", b"\1", w[3] + "2"]], "jurus": [[w[10], k[18], k[19], None, b"\2"], [w[13] + "2", k[20], "", "", b"\0"]],
             "barang": [[w[2], k[21]], [w[3], k[22]]], "musuh": [[w[4], aset + "敵" if gm.enc == "cp932" else "Slime01"]], "sifat": [[w[10] + "1"]],
             "status": [[w[5], k[23], k[24], k[25], k[26], k[27]]], "medan": [["草原" if gm.enc == "cp932" else "Grass_1"]], "animasi": [["斬撃A" if gm.enc == "cp932" else "Slash A", aset]],
             "ubin": [["基本" if gm.enc == "cp932" else "Basis", "basis"]], "saklar": [[x] for x in SAKLAR.get(bhs, SAKLAR["en"])], "variabel": [["クエスト段階" if gm.enc == "cp932" else "Quest Stage"]],
             "perintah": [[w[12], b"\0"], [w[13], b"\3"]], "kelas": [[w[11] + "3"]]}
    gm.istilah = [(0x01, k[28]), (0x03, k[29]), (0x65, w[12] + "1"), (0x7C, w[2] + "!"), (0x88, "HP"), (0x91, "Lv")]
    gm.c.benar += [w[0] + (":" if bhs != "ja" else "「") + k[1] + "\n" + k[2]][:0]
    gm.c.t(k[17:30], w[0], w[1], w[11], w[3] + "2", w[10], w[13] + "2", w[2], w[3], w[4], w[10] + "1", w[5], w[12] + "1", w[2] + "!")
    if gm.tahun == 2003:
        gm.c.t(w[12], w[13], w[11] + "3")
    gm.c.k(k[30], k[31], k[32][:8], "クエスト段階", "Quest Stage", "草原", "斬撃A", "Slash A", "EV0001", w[4] + "x2", *SAKLAR.get(bhs, SAKLAR["en"]))
    gm.c.netral += ["HP", "Lv", "基本", "Basis", aset, w[12], w[13], w[11] + "3"]
    return gm


@kasus("RM2K", "latih", "dasar-jepang")
def _(g):
    return isi_rm2k(GameRM2K()).hasil(g)


@kasus("RM2K", "latih", "rm2003-inggris")
def _(g):
    return isi_rm2k(GameRM2K("cp1252", 2003), "en", 3).hasil(g)


RU = ("Привет, путник! Добро пожаловать в нашу деревню.|Старый маяк снова светит каждую ночь.|Ты слышал этот звук за дверью?|Я потерял ключ возле колодца.|Завтра мы пойдём к морю.|Не бойся, я помогу тебе.|"
      "Лес сегодня очень тихий.|Мой брат строит новую лодку.|Возьми эту траву, она лечит раны.|Кузнец уехал в город.|Здесь пахнет свежим хлебом.|Осторожно, мост совсем старый.|Кто оставил письмо на столе?|"
      "Дождь закончится к утру.|Девочка ждёт у ворот.|Мы нашли старую карту.|Рыбаки вернулись поздно.|Чудовище появилось из воды!|Восстанавливает немного здоровья.|Герой поднял факел!|Защищает от холода.|"
      "Горькая трава с северных гор.|Меч, выкованный из красной стали.|Герой отравлен!|Враг отравлен!|Яд уже действует.|Яд отнимает силы.|Яд прошёл.|Начать новую игру|Выйти из игры|потом исправить этот диалог|"
      "проверить сцену ещё раз|событие двери один|запас|запас|запас|запас|запас|запас|запас").split("|")
RU_K = ["Алина", "Герой", "Целебная трава", "Огненный меч", "Слизень", "Отравление", "Да", "Нет", "Идти к морю", "Вернуться в город", "Огонь", "Дочь рыбака", "Атака", "Защита"]
FR = ("Bonjour étranger, bienvenue chez nous !|Le phare éclaire à nouveau la côte.|As-tu entendu ce bruit derrière la porte ?|J'ai perdu ma clé près du puits.|Demain, nous irons à la mer.|N'aie pas peur, je t'aiderai.|"
      "La forêt est très calme aujourd'hui.|Mon frère répare son vieux bateau.|Prends cette herbe, elle soigne les blessés.|Le forgeron est allé à la ville.|Ça sent le pain grillé ici.|Méfie-toi, le pont est abîmé.|"
      "Qui a laissé cette lettre là ?|La pluie cessera à l'aube.|La fillette attend près du portail.|Nous avons trouvé une carte déchirée.|Les pêcheurs sont rentrés très tard.|Un monstre a surgi de l'eau !|"
      "Rend un peu de santé.|a levé sa torche !|Protège du froid de l'hiver.|Une herbe amère venue des forêts.|Une épée forgée dans l'acier.|est empoisonné !|a été empoisonné !|est déjà empoisonné.|souffre du poison.|"
      "n'est plus empoisonné.|Nouvelle partie déjà prête|Arrêter de jouer|à corriger plus tard|vérifier la scène|évènement porte|x|x|x|x|x|x|x").split("|")
FR_K = ["Élodie", "Héros", "Herbe médicinale", "Épée de feu", "Gelée", "Empoisonné", "Oui", "Non", "Aller à la mer", "Rentrer au village", "Feu", "Fille du pêcheur", "Attaquer", "Défendre"]


@kasus("RM2K", "latih", "rusia-cp1251")
def _(g):
    return isi_rm2k(GameRM2K("cp1251", 2003), "ru", kata=RU_K, kalimat=RU).hasil(g)


@kasus("RM2K", "latih", "prancis-cp1252")
def _(g):
    return isi_rm2k(GameRM2K("cp1252"), "fr", kata=FR_K, kalimat=FR).hasil(g)


@kasus("RM2K", "latih", "jepang-satu-peta-terkunci")
def _(g):
    gm = isi_rm2k(GameRM2K(), a=5)
    gm.peta[3] = []
    return gm.hasil(g, acak=(3,), terkunci=["Map0003.lmu"])


KO_K = ["하루카", "용사", "약초", "불꽃의 검", "슬라임", "독", "네", "아니요", "바다로 간다", "마을로 돌아간다", "불", "어부의 딸", "공격", "방어"]
KO = ("안녕하세요, 우리 마을에 잘 오셨습니다.|오래된 등대가 다시 빛나고 있어요.|문 뒤에서 나는 소리 들었어?|우물 근처에서 열쇠를 잃어버렸어.|내일 우리는 바다에 갈 거야.|걱정 마, 내가 도와줄게.|오늘 숲은 아주 조용하다.|"
      "형은 새 배를 만들고 있어.|이 약초를 가져가, 상처에 좋아.|대장장이는 도시로 떠났다.|여기서 갓 구운 빵 냄새가 난다.|조심해, 다리가 낡았어.|누가 편지를 두고 갔지?|비는 아침까지 그칠 거야.|소녀가 문 앞에서 기다린다.|"
      "우리는 낡은 지도를 찾았다.|어부들이 늦게 돌아왔다.|괴물이 물에서 나타났다!|체력을 조금 회복한다.|횃불을 들었다!|추위를 막아 준다.|북쪽 산의 쓴 약초.|붉은 강철로 만든 검.|독에 걸렸다!|적이 독에 걸렸다!|"
      "이미 독에 걸려 있다.|독이 몸을 해친다.|독이 사라졌다.|새로운 게임을 시작|게임 끝내기|나중에 고칠 대사|장면 다시 확인|문 이벤트 하나|x|x|x|x|x|x|x").split("|")
ZH_K = ["春香", "勇士", "药草", "火焰之剑", "史莱姆", "中毒", "是的", "不要", "去海边", "回到镇上", "火焰", "渔夫的女儿", "攻击", "防御"]
ZH = ("你好，欢迎来到我们的村子。|旧灯塔每天晚上又亮起来了。|你听见门后面的声音了吗？|我把钥匙丢在水井旁边。|明天我们一起去海边吧。|别怕，我会帮助你的。|今天的森林特别安静。|哥哥正在造一条新船。|拿着这株药草，它能治伤。|"
      "铁匠已经到城里去了。|这里有刚烤好的面包香味。|小心，这座桥太旧了。|是谁把信留在桌子上？|雨到早上就会停。|小女孩在门口等着。|我们找到了一张旧地图。|渔夫们很晚才回来。|怪物从水里出现了！|恢复少量体力。|举起了火把！|"
      "可以抵挡寒冷。|来自北方山里的苦草。|用红钢打造的剑。|中毒了！|敌人中毒了！|已经中毒了。|毒正在侵蚀身体。|毒消失了。|开始新的游戏|结束游戏吧|以后修改这段对话|再检查一次场景|门的事件一|x|x|x|x|x|x|x").split("|")
ES = ("¡Hola, viajero! Bienvenido a nuestra aldea.|El faro volvió a brillar anoche.|¿Oíste ese ruido detrás de la puerta?|Perdí la llave cerca del pozo.|Mañana iremos al mar.|No temas, yo te ayudaré.|El bosque está muy tranquilo hoy.|"
      "Mi hermano construyó un bote pequeño.|Toma esta hierba, curará tus heridas.|El herrero viajó a la ciudad.|Aquí huele a pan recién hecho.|Cuidado, el puente está dañado.|¿Quién dejó una carta aquí?|La lluvia parará al amanecer.|"
      "La niña espera junto al portón.|Encontramos un mapa muy antiguo.|Los pescadores volvieron tardísimo.|¡Un monstruo salió del agua!|Recupera un poco de salud.|¡alzó la antorcha!|Protege del frío.|Hierba amarga de las montañas.|"
      "Espada forjada en acero rojo.|¡está envenenado!|¡fue envenenado!|ya está envenenado.|sufre por el veneno.|se curó del veneno.|Empezar otra aventura|Salir del juego|corregir este diálogo después|revisar la escena|evento número uno|x|x|x|x|x|x|x").split("|")
ES_K = ["Lucía", "Héroe", "Hierba curativa", "Espada ígnea", "Limo", "Envenenado", "Sí", "No", "Ir al mar", "Volver al pueblo", "Fuego", "Hija del pescador", "Atacar", "Defender"]


@kasus("RM2K", "sisihan", "korea-cp949")
def _(g):
    return isi_rm2k(GameRM2K("cp949", 2003), "ko", kata=KO_K, kalimat=KO).hasil(g)


@kasus("RM2K", "sisihan", "mandarin-gbk")
def _(g):
    return isi_rm2k(GameRM2K("gbk"), "zh", kata=ZH_K, kalimat=ZH).hasil(g)


@kasus("RM2K", "sisihan", "spanyol-cp1252")
def _(g):
    return isi_rm2k(GameRM2K("cp1252", 2003), "es", kata=ES_K, kalimat=ES).hasil(g)


@kasus("RM2K", "sisihan", "easyrpg-utf8")
def _(g):
    return isi_rm2k(GameRM2K("utf-8", 2003, ini="[EasyRPG]\r\nEncoding=65001\r\n"), "ja", 9).hasil(g)


@kasus("RM2K", "sisihan", "inggris-polos")
def _(g):
    return isi_rm2k(GameRM2K("ascii"), "en", 11).hasil(g)


PL = ("Witaj, wędrowcze! Zapraszamy do naszej wioski.|Stara latarnia znów świeci każdej nocy.|Czy słyszałeś ten dźwięk za drzwiami?|Zgubiłem klucz obok studni.|Jutro pójdziemy nad morze.|Nie bój się, pomogę ci.|Las jest dziś bardzo cichy.|"
      "Mój brat buduje nową łódź.|Weź to zioło, leczy rany.|Kowal wyjechał do miasta.|Pachnie tu świeżym chlebem.|Uważaj, most jest zniszczony.|Kto zostawił tę wiadomość?|Deszcz ustąpi o świcie.|Dziewczynka czeka przy bramie.|"
      "Znaleźliśmy bardzo starą mapę.|Rybacy wrócili późno.|Potwór wyszedł z wody!|Przywraca trochę życia.|podniósł pochodnię!|Chroni przed chłodem.|Gorzkie zioło z północy.|Miecz wykuty z czerwonej stali.|został zatruty!|jest zatruty!|"
      "już jest zatruty.|cierpi od trucizny.|wyzdrowiał z zatrucia.|Rozpocznij nową przygodę|Zakończ grę|poprawić później ten dialog|sprawdzić scenę|zdarzenie drzwi|x|x|x|x|x|x|x").split("|")
PL_K = ["Łucja", "Bohater", "Zioło lecznicze", "Płonący miecz", "Śluz", "Zatrucie", "Tak", "Nie", "Idź nad morze", "Wróć do miasta", "Ogień", "Córka rybaka", "Atak", "Obrona"]


@kasus("RM2K", "akhir", "polandia-cp1250")
def _(g):
    return isi_rm2k(GameRM2K("cp1250"), "pl", kata=PL_K, kalimat=PL).hasil(g)


@kasus("RM2K", "akhir", "jepang-akhir")
def _(g):
    gm = isi_rm2k(GameRM2K(tahun=2003), "ja", 17)
    k = kal("ja", 60, 8)
    gm.peta[7] = [("宿屋", [gm.pesan("宿屋の主人「" + k[0] + "」") + gm.pilih(["泊まる", "話を聞く", "やめる"], [lambda i: gm.pesan(k[1], ind=i), lambda i: gm.pesan(k[2], k[3], k[4], k[5], ind=i), lambda i: b""], batal=4)
                          + gm.cmd(10150, "", 3, 5) + gm.cmd(10740, "", 1, 0, 1) + gm.pesan(k[6]) + gm.pesan(k[7])])]
    return gm.hasil(g)
