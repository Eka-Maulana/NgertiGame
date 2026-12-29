"""Pembangun & pemeriksa game contoh untuk engine selain Unity/Unreal/Godot. Pemeriksanya pembaca lain (JSON biasa, Ruby asli, Ren'Py asli,
pembaca kecil di sini), bukan pembaca NgertiGame: tiap teks dicatat (letak, isi) sebelum dan sesudah Inject lalu dibandingkan satu per satu."""
import json
import os
import re
import struct
import subprocess
import zlib


def rapat(t):
    return re.sub(r"\s+", "", t or "")


def tulis(g, rel, isi, enc="utf-8"):
    p = os.path.join(g, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(isi if isinstance(isi, (bytes, bytearray)) else isi.encode(enc))
    return p


def isi_berkas(g, rel):
    with open(os.path.join(g, *rel.split("/")), "rb") as f:
        return f.read()


class Catat:
    """Kumpulan teks sebuah game: tampil (harus terambil) dan teknis (tidak boleh)."""

    def __init__(self):
        self.benar, self.salah, self.netral = [], [], []

    def t(self, *x):
        for y in x:
            self.benar.extend(y if isinstance(y, (list, tuple)) else [y])
        return x[0] if len(x) == 1 else x

    def k(self, *x):
        for y in x:
            self.salah.extend(y if isinstance(y, (list, tuple)) else [y])
        return x[0] if len(x) == 1 else x

    def hasil(self, periksa, **op):
        b = {rapat(x) for x in self.benar}
        return dict(benar=self.benar, salah=[x for x in self.salah if rapat(x) not in b], netral=self.netral, periksa=periksa, **op)


def tukar(a, peta_r):
    """Isi yang diharapkan sesudah Inject: potongan asli diganti terjemahannya (terpanjang dulu), semuanya tanpa spasi."""
    if a in peta_r:
        return peta_r[a], {a}
    out, pakai, i = [], set(), 0
    kunci = sorted((k for k in peta_r if k and k in a), key=len, reverse=True)
    while i < len(a):
        k = next((k for k in kunci if a.startswith(k, i)), None)
        if k:
            out.append(sorted(peta_r[k])[0])
            pakai.add(k)
            i += len(k)
        else:
            out.append(a[i])
            i += 1
    return {"".join(out)}, pakai


def periksa_baca(baca, sebelum, ikut=None, longgar=None):
    """baca(g) -> {letak: teks}. Letak yang teksnya diterjemahkan harus berisi terjemahannya, letak lain harus tetap.
    ikut: letak yang boleh ikut berubah menjadi terjemahan (mis. pembanding di skrip). longgar(teks) dipakai pada kedua sisi."""
    lg = longgar or (lambda t: t)

    def f(g, peta, tl_benar):
        h = {"tl": len(tl_benar), "masuk": 0, "rusak": []}
        try:
            baru = baca(g)
        except Exception as ex:
            h["rusak"].append("tidak terbaca lagi: " + repr(ex)[:300])
            return h
        pr = {}
        for k, v in peta.items():
            pr.setdefault(rapat(lg(k)), set()).update(rapat(lg(x)) for x in v)
        masuk = set()
        for lt, a in sebelum.items():
            if lt not in baru:
                h["rusak"].append(f"hilang {lt}: {a[:60]}")
                continue
            ra, rb = rapat(lg(a)), rapat(lg(baru[lt]))
            harap, pakai = tukar(ra, pr)
            if ra != rb:
                if rb in harap or any(rb == x for x in harap):
                    masuk |= pakai
                elif len(pakai) and _sebagian(ra, rb, pr, pakai):
                    masuk |= {k for k in pakai if any(x in rb for x in pr[k])}
                elif not (ikut and ikut(lt, a, baru[lt])):
                    h["rusak"].append(f"berubah {lt}: {a[:60]!r} -> {baru[lt][:90]!r}")
        for lt in baru:
            if lt not in sebelum:
                h["rusak"].append(f"muncul {lt}: {baru[lt][:60]!r}")
        h["belum"] = [k for k in tl_benar if rapat(lg(k)) not in masuk]
        h["masuk"] = len(tl_benar) - len(h["belum"])
        return h
    return f


def _sebagian(ra, rb, pr, pakai):
    """Sebagian potongan sengaja tidak diganti: sisa di luar potongan tetap harus sama."""
    pola = "|".join(re.escape(k) for k in sorted(pakai, key=len, reverse=True))
    out, i = "", 0
    for m in re.finditer(pola, ra):
        k = m.group(0)
        out += re.escape(ra[i:m.start()]) + "(?:" + "|".join(re.escape(x) for x in sorted(pr[k]) + [k]) + ")"
        i = m.end()
    return re.fullmatch(out + re.escape(ra[i:]), rb) is not None


# ---------------------------------------------------------------- RPG Maker MV / MZ
def cmd(kode, *par, ind=0):
    return {"code": kode, "indent": ind, "parameters": list(par)}


class GameMV:
    def __init__(self, mz=False, akar=""):
        self.mz, self.akar, self.c = mz, akar, Catat()
        self.peta, self.umum, self.pasukan, self.plugin, self.berkas = [], [None], [None], [], {}
        self.db = {k: [None] for k in ("Actors", "Classes", "Skills", "Items", "Weapons", "Armors", "Enemies", "States")}
        self.sistem = {"gameTitle": "", "currencyUnit": "", "elements": [""], "skillTypes": [""], "weaponTypes": [""], "armorTypes": [""],
                       "equipTypes": [""], "switches": ["", "DoorOpened", "Talked To Baker"], "variables": ["", "Quest Stage", "GoldTotal"],
                       "titleBgm": {"name": "Theme1", "volume": 90}, "title1Name": "Castle", "locale": "en_US",
                       "terms": {"basic": [], "commands": [], "params": [], "messages": {}}}
        self.c.k("DoorOpened", "Talked To Baker", "Quest Stage", "GoldTotal", "Theme1", "Castle", "en_US")

    def dialog(self, *baris, nama="", muka=""):
        """Satu kotak dialog."""
        a = [cmd(101, muka, 0, 0, 2, *([nama] if self.mz else []))]
        if nama and self.mz:
            self.c.t(nama)
        self.c.t("\n".join(baris))
        return a + [cmd(401, b) for b in baris]

    def pilihan(self, *p):
        self.c.t(list(p))
        out = [cmd(102, list(p), 1, 0, 2, 0)]
        for i, x in enumerate(p):
            out += [cmd(402, i, x), cmd(0, ind=1)]
        return out + [cmd(404)]

    def gulir(self, *b):
        self.c.t("\n".join(b))
        return [cmd(105, 2, False)] + [cmd(405, x) for x in b]

    def acara(self, *daftar, nama="EV001", catatan="", peta=0):
        while len(self.peta) <= peta:
            self.peta.append([])
        self.peta[peta].append((nama, catatan, [x for d in daftar for x in (d if isinstance(d, list) else [d])] + [cmd(0)]))

    def item(self, tabel, nama, tl_nama=True, **f):
        o = {"id": len(self.db[tabel]), "name": nama, "note": f.pop("note", ""), "iconIndex": 5}
        self.c.t(nama)
        for k, v in f.items():
            o[k] = v
            if isinstance(v, str) and v:
                self.c.t(v)
        self.db[tabel].append(o)
        return o

    def bangun(self, g):
        s, A = self.sistem, self.akar
        for k in ("gameTitle", "currencyUnit"):
            if s[k]:
                self.c.t(s[k])
        for k in ("elements", "skillTypes", "weaponTypes", "armorTypes", "equipTypes"):
            self.c.t([x for x in s[k] if x])
        t = s["terms"]
        self.c.t([x for k in ("basic", "commands", "params") for x in t[k] if x], list(t["messages"].values()))
        w = lambda rel, o: tulis(g, A + rel, json.dumps(o, ensure_ascii=False, separators=(",", ":")))
        inti = "js/rmmz_core.js" if self.mz else "js/rpg_core.js"
        tulis(g, A + inti, 'Utils.RPGMAKER_NAME = "%s";\nUtils.RPGMAKER_VERSION = "%s";\n' % (("MZ", "1.8.0") if self.mz else ("MV", "1.6.2")))
        tulis(g, A + "index.html", "<!DOCTYPE html><html><head><title></title></head><body></body></html>")
        tulis(g, A + "js/plugins.js", "// Generated by RPG Maker.\n// Do not edit this file directly.\nvar $plugins =\n[\n" + ",\n".join(
            json.dumps({"name": n, "status": st, "description": ds, "parameters": pa}, ensure_ascii=False, separators=(",", ":")) for n, st, ds, pa in self.plugin) + "\n];\n")
        info = [None]
        for i, ev in enumerate(self.peta or [[]]):
            evs = [None] + [{"id": j + 1, "name": n, "note": c, "x": j, "y": 1, "pages": [
                {"list": ls, "image": {"characterName": "People1"}, "conditions": {}}]} for j, (n, c, ls) in enumerate(ev)]
            w(f"data/Map{i + 1:03d}.json", {"displayName": self.nama_peta.get(i, "") if hasattr(self, "nama_peta") else "", "note": "", "events": evs,
                                            "bgm": {"name": "Field1"}, "data": [0] * 20})
            info.append({"id": i + 1, "name": f"MAP{i + 1:03d}", "order": i + 1, "parentId": 0})
        self.c.k("People1", "Field1")
        w("data/MapInfos.json", info)
        w("data/System.json", s)
        for k, v in self.db.items():
            w(f"data/{k}.json", v)
        w("data/CommonEvents.json", self.umum)
        w("data/Troops.json", self.pasukan)
        w("data/Tilesets.json", [None, {"id": 1, "name": "Overworld Tiles", "note": ""}])
        w("data/Animations.json", [None, {"id": 1, "name": "Hit Physical"}])
        self.c.k("Overworld Tiles", "Hit Physical")
        for k, v in self.berkas.items():
            tulis(g, A + k, v)

    def hasil(self, g, kemas=None, **op):
        self.bangun(g)
        baca = lambda d: mv_baca(d, self.akar)
        if kemas:
            kemas(g)
            baca = lambda d: mv_baca(buka_kemas(d), self.akar)
        return self.c.hasil(periksa_baca(baca, baca(g), **op.pop("pr", {})), **op)


def _json_daun(o, j, out, dalam=True):
    if isinstance(o, dict):
        for k, v in o.items():
            _json_daun(v, f"{j}/{k}", out)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            _json_daun(v, f"{j}/{i}", out)
    elif isinstance(o, str):
        s = o.strip()
        if s[:1] in "{[" and s[-1:] in "}]":
            try:
                return _json_daun(json.loads(s), j + "~", out)
            except ValueError:
                pass
        out[j] = o
    else:
        out[j] = json.dumps(o)


def mv_perintah(lst, j, out):
    """Daftar perintah event: kotak teks dan blok skrip disatukan (Inject boleh memecah kotak/baris)."""
    i, n = 0, 0
    lanjut = {101: 401, 105: 405, 108: 408, 355: 655}
    while i < len(lst):
        c = lst[i]
        k, p = c["code"], c["parameters"]
        if k in lanjut:
            b = [] if k in (101, 105) else [p[0]]
            kepala = json.dumps(p, ensure_ascii=False) if k in (101, 105) else ""
            i += 1
            while i < len(lst) and (lst[i]["code"] == lanjut[k] or k == 101 and b and lst[i]["code"] == 101 and lst[i]["parameters"] == p):
                if lst[i]["code"] == lanjut[k]:
                    b.append(lst[i]["parameters"][0])
                i += 1
            if k == 101 and len(p) > 4:
                out[f"{j}/{n}/pembicara"] = p[4]
                kepala = json.dumps(p[:4])
            if kepala:
                out[f"{j}/{n}/kepala"] = kepala
            out[f"{j}/{n}/isi"] = "\n".join(b)
        else:
            _json_daun([k] + p, f"{j}/{n}", out)
            i += 1
        n += 1


def mv_baca(g, akar=""):
    out, A = {}, os.path.join(g, akar) if akar else g
    for r, ds, fs in os.walk(A):
        ds.sort()
        for f in sorted(fs):
            p = os.path.join(r, f)
            rel = os.path.relpath(p, A).replace(os.sep, "/")
            b = open(p, "rb").read()
            if rel.startswith("data/") and rel.endswith(".json"):
                try:
                    o = json.loads(b.decode("utf-8-sig"))
                except ValueError:
                    out[rel] = repr(b[:4000])
                    continue
                if re.match(r"data/(Map\d+|CommonEvents|Troops)\.json", rel):
                    ls = [o] if isinstance(o, dict) else o
                    for a, x in enumerate(ls):
                        for eb, ev in enumerate((x or {}).get("events") or [x]):
                            for pb, pg in enumerate((ev or {}).get("pages") or ([ev] if ev and "list" in ev else [])):
                                mv_perintah(pg.pop("list"), f"{rel}/{a}/{eb}/{pb}", out)
                _json_daun(o, rel, out)
            elif rel == "js/plugins.js":
                s = b.decode("utf-8-sig")
                _json_daun(json.loads(s[s.index("["):s.rindex("]") + 1]), rel, out)
            elif rel.startswith("js/plugins/"):
                s = b.decode("utf-8-sig")
                for i, m in enumerate(re.finditer(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`[^`]*`|//[^\n]*|/\*.*?\*/", s, re.S)):
                    out[f"{rel}/{i}"] = re.sub(r"\\(.)", lambda x: {"n": "\n"}.get(x.group(1), x.group(1)), m.group(0)[1:-1])
                out[rel + "/kode"] = re.sub(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`[^`]*`|//[^\n]*|/\*.*?\*/", "S", s, flags=re.S)
            elif rel.endswith((".json", ".csv", ".txt", ".html")):
                s = b.decode("utf-8-sig")
                try:
                    _json_daun(json.loads(s), rel, out)
                except ValueError:
                    for i, x in enumerate(s.split("\n")):
                        out[f"{rel}/{i}"] = x
    return out


# ---------------------------------------------------------------- kemasan (NW.js, Electron)
def kemas_nw(nama="package.nw", exe=False, sub=""):
    import zipfile

    def f(g):
        import shutil
        import tempfile
        t = tempfile.mkdtemp()
        p = os.path.join(t, "x.zip")
        with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
            for r, _, fs in os.walk(g):
                for x in fs:
                    q = os.path.join(r, x)
                    z.write(q, (sub + os.path.relpath(q, g)).replace(os.sep, "/"))
            z.writestr("package.json", '{"name":"kota","main":"%s","window":{"title":"Kota"}}' % ("www/index.html" if os.path.isdir(os.path.join(g, "www")) else "index.html"))
        shutil.rmtree(g)
        os.makedirs(g)
        b = open(p, "rb").read()
        shutil.rmtree(t)
        tulis(g, nama, (b"MZ" + bytes(5000) if exe else b"") + b)
        tulis(g, "nw.dll", b"MZ" + bytes(100))
    return f


def kemas_asar(sub=""):
    def f(g):
        import shutil
        pohon, badan = {"files": {}}, bytearray()
        for r, ds, fs in os.walk(g):
            ds.sort()
            for x in sorted(fs):
                q = os.path.join(r, x)
                bg = (sub + os.path.relpath(q, g)).replace(os.sep, "/").split("/")
                cur = pohon
                for y in bg[:-1]:
                    cur = cur["files"].setdefault(y, {"files": {}})
                b = open(q, "rb").read()
                cur["files"][bg[-1]] = {"size": len(b), "offset": str(len(badan))}
                badan += b
        j = json.dumps(pohon).encode()
        pad = (-len(j)) % 4
        kep = struct.pack("<IIII", 4, 8 + len(j) + pad, 4 + len(j) + pad, len(j)) + j + bytes(pad)
        shutil.rmtree(g)
        tulis(g, "resources/app.asar", kep + bytes(badan))
        tulis(g, "Kota.exe", b"MZ" + bytes(100))
    return f


def buka_kemas(g):
    """Buka paket apa pun di g ke folder sementara dengan pembaca lain (zipfile, urai asar sendiri)."""
    import tempfile
    import zipfile
    t = tempfile.mkdtemp()
    for r, _, fs in os.walk(g):
        for f in fs:
            p = os.path.join(r, f)
            if f.endswith(".asar"):
                b = open(p, "rb").read()
                n = struct.unpack_from("<I", b, 12)[0]
                j, dasar = json.loads(b[16:16 + n]), 8 + struct.unpack_from("<I", b, 4)[0]

                def jalan(o, rel):
                    for k, v in o["files"].items():
                        if "files" in v:
                            jalan(v, rel + k + "/")
                        else:
                            a = dasar + int(v["offset"])
                            tulis(t, rel + k, b[a:a + v["size"]])
                jalan(j, "")
                return t
            if zipfile.is_zipfile(p):
                with zipfile.ZipFile(p) as z:
                    if z.testzip():
                        raise ValueError("zip rusak")
                    z.extractall(t)
                return t
    raise ValueError("kemasan tidak ada")


# ---------------------------------------------------------------- RPG Maker XP / VX / VX Ace (Marshal ditulis Ruby asli)
RB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rgss.rb")


def _hash(d):
    return {"#h": [[k, v] for k, v in d.items()]}


class GameRGSS(GameMV):
    """Memakai pencatat dan perintah GameMV, tetapi ditulis sebagai data RGSS."""

    def __init__(self, varian="VXAce", enc="UTF-8"):
        super().__init__()
        self.var, self.enc, self.skrip = varian, enc, []
        self.c.salah.clear()
        self.eks = {"VXAce": ".rvdata2", "VX": ".rvdata", "XP": ".rxdata"}[varian]
        self.kata = {}

    def dialog(self, *baris, nama="", muka=""):
        self.c.t("\n".join(baris))
        if self.var == "XP":
            return [cmd(101, baris[0])] + [cmd(401, b) for b in baris[1:]]
        return [cmd(101, muka, 0, 0, 2)] + [cmd(401, b) for b in baris]

    def gulir(self, *b):
        self.c.t("\n".join(b))
        return [cmd(105, 2, False)] + [cmd(405, x) for x in b]

    def _obj(self, k, **iv):
        return dict({"#k": k}, **iv)

    def _cmd(self, ls):
        return [self._obj("RPG::EventCommand", code=c["code"], indent=c["indent"], parameters=[self._par(p) for p in c["parameters"]]) for c in ls]

    def _par(self, p):
        if isinstance(p, dict):
            return self._obj("RPG::SE", **p)
        return p

    def hasil(self, g, **op):
        d = os.path.join(g, "Data")
        os.makedirs(d)
        o, e = self._obj, self.eks
        br, info = {}, {}
        for i, ev in enumerate(self.peta or [[]]):
            evs = {}
            for j, (n, c, ls) in enumerate(ev):
                hal = o("RPG::Event::Page", list=self._cmd(ls), graphic=o("RPG::Event::Page::Graphic", character_name="People1"), condition=o("RPG::Event::Page::Condition", switch1_id=1))
                evs[j + 1] = o("RPG::Event", id=j + 1, name=n, x=j, y=1, pages=[hal])
            m = dict(events=_hash(evs), data={"#t": "03000000020000000200000003000000" + "0100" * 12}, bgm=o("RPG::BGM", name="Field1", volume=80), width=20, height=15)
            if self.var == "VXAce":
                m.update(display_name=getattr(self, "nama_peta", {}).get(i, ""), note="")
            br[f"Map{i + 1:03d}{e}"] = o("RPG::Map", **m)
            info[i + 1] = o("RPG::MapInfo", name=f"MAP{i + 1:03d}", order=i + 1, parent_id=0)
        br["MapInfos" + e] = _hash(info)
        for k, v in self.db.items():
            br[k + e] = [x and o("RPG::" + {"Armors": "Armor", "Enemies": "Enemy", "Classes": "Class", "States": "State"}.get(k, k[:-1]), **{a: b for a, b in x.items() if a != "iconIndex"}) for x in v]
        br["CommonEvents" + e] = [None] + [o("RPG::CommonEvent", id=i + 1, name=x["name"], list=self._cmd(x["list"]), trigger=0) for i, x in enumerate(self.umum[1:])]
        br["Troops" + e] = [None]
        s = self.sistem
        judul = s["gameTitle"]
        if self.var == "VXAce":
            t = s["terms"]
            kt = o("RPG::System::Terms", basic=t["basic"], params=t["params"], etypes=[x for x in s["equipTypes"] if x], commands=t["commands"])
            br["System" + e] = o("RPG::System", game_title=judul, currency_unit=s["currencyUnit"], elements=s["elements"], skill_types=s["skillTypes"], weapon_types=s["weaponTypes"],
                                 armor_types=s["armorTypes"], terms=kt, switches=[None, "DoorOpened"], variables=[None, "GoldTotal"], title1_name="Castle")
            self.c.t(t["basic"], t["params"], [x for x in t["commands"] if x], [x for k in ("elements", "skillTypes", "weaponTypes", "armorTypes", "equipTypes") for x in s[k] if x])
            self.c.t([x for x in (judul, s["currencyUnit"]) if x])
        else:
            kt = o("RPG::System::Words" if self.var == "XP" else "RPG::System::Terms", **self.kata)
            br["System" + e] = o("RPG::System", elements=s["elements"], switches=[None, "DoorOpened"], variables=[None, "GoldTotal"], title_name="Castle",
                                 **({"words": kt} if self.var == "XP" else {"terms": kt, "game_title": judul}))
            self.c.t(list(self.kata.values()), [x for x in s["elements"] if x])
            if self.var == "VX" and judul:
                self.c.t(judul)
        self.c.k("DoorOpened", "GoldTotal", "Castle", "Field1", "People1")
        br["Scripts" + e] = {"#skrip": self.skrip or [("Main", "rgss_main { SceneManager.run }\n")]}
        json.dump({"enc": self.enc, "berkas": br}, open(os.path.join(g, "s.json"), "w", encoding="utf-8"), ensure_ascii=False)
        subprocess.run(["ruby", RB, "buat", os.path.join(g, "s.json"), d], check=True)
        os.remove(os.path.join(g, "s.json"))
        dll = {"VXAce": "RGSS301.dll", "VX": "RGSS202E.dll", "XP": "RGSS104E.dll"}[self.var]
        tulis(g, "Game.ini", f"[Game]\r\nRTP=\r\nLibrary=System\\{dll}\r\nScripts=Data\\Scripts{e}\r\nTitle=Kota\r\n")
        tulis(g, "Game.exe", b"MZ" + bytes(100))
        for k, v in self.berkas.items():
            tulis(g, k, v)
        return self.c.hasil(periksa_baca(rgss_baca, rgss_baca(g), longgar=lambda t: t.replace("\\\\", "\\").replace('\\"', '"'), **op.pop("pr", {})), **op)


def rgss_baca(g):
    import tempfile
    d = next(os.path.join(g, x) for x in os.listdir(g) if x.lower() == "data")
    fd, t = tempfile.mkstemp()
    os.close(fd)
    r = subprocess.run(["ruby", RB, "baca", d, t], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("ruby: " + r.stderr[:300])
    out = json.load(open(t, encoding="utf-8"))
    os.remove(t)
    for r, _, fs in os.walk(g):
        for f in fs:
            if f.endswith((".txt", ".csv", ".json", ".ini")):
                p = os.path.join(r, f)
                for i, x in enumerate(open(p, "rb").read().decode("utf-8-sig", "replace").split("\n")):
                    out[f"{os.path.relpath(p, g)}/{i}"] = x
    return out


# ---------------------------------------------------------------- Ren'Py (dikompilasi dan dijalankan Ren'Py asli)
RENPY = "/usr/games/renpy"


def rpa_tulis(path, files, versi="3.0", kunci=0xDEADBEEF, awalan=b""):
    import pickle
    kep = {"3.0": b"RPA-3.0 %016x %08x\n", "2.0": b"RPA-2.0 %016x\n", "3.2": b"RPA-3.2 %016x 0000000a %08x\n"}[versi]
    n = len(kep % ((0, 0) if versi != "2.0" else (0,)))
    if versi == "2.0":
        kunci = 0
    pos, badan, idx = n, bytearray(), {}
    for k, b in files.items():
        badan += b"Made with Ren'Py."
        pos += 17
        idx[k] = [(pos ^ kunci, len(b) ^ kunci, "")] if versi != "2.0" else [(pos, len(b))]
        badan += b
        pos += len(b)
    with open(path, "wb") as f:
        f.write((kep % ((pos, kunci) if versi != "2.0" else (pos,))) + badan + zlib.compress(pickle.dumps(idx, 2)))


class GameRenpy:
    OPSI = '''define config.name = _("Harbor of Lanterns")
define config.version = "1.0"
define config.save_directory = "uji_kota-1"
define config.window_title = "Harbor of Lanterns"
define config.has_sound = False
define config.has_music = False
define config.has_voice = False
define config.performance_test = False
define config.gl2 = False
init python:
    config.keymap["director"] = []
'''

    def __init__(self):
        self.c, self.rpy, self.lain = Catat(), {}, {}
        self.layar, self.kode = [], []

    def file(self, nama, isi, benar=(), salah=()):
        self.rpy[nama] = isi
        self.c.t(list(benar)), self.c.k(list(salah))

    def hasil(self, g, bentuk="rpy", rpa="3.0", **op):
        """bentuk: rpy | rpyc | rpa (hanya .rpyc) | rpa+rpy"""
        import shutil
        if not os.path.exists(RENPY):
            return None
        d = os.path.join(g, "game")
        for k, v in dict({"options.rpy": self.OPSI}, **self.rpy).items():
            tulis(d, k, v)
        for k, v in self.lain.items():
            tulis(d, k, v)
        tulis(g, "renpy/vc_version.py", "version = u'8.1.3.23091805'\nofficial = True\n")
        self.jalankan(g, {}, cek=False)
        buang = [".rpyc"] if bentuk == "rpy" else [".rpy"]
        for r, _, fs in os.walk(d):
            for f in fs:
                if os.path.splitext(f)[1] in buang:
                    os.remove(os.path.join(r, f))
        for x in ("cache", "saves"):
            shutil.rmtree(os.path.join(d, x), ignore_errors=True)
        asal = self.jalankan(g, {})["tampil"]
        if bentuk.startswith("rpa"):
            isi = {}
            for r, _, fs in os.walk(d):
                for f in fs:
                    p = os.path.join(r, f)
                    isi[os.path.relpath(p, d).replace(os.sep, "/")] = open(p, "rb").read()
                    os.remove(p)
            for r, ds, fs in os.walk(d, topdown=False):
                if r != d:
                    os.rmdir(r)
            rpa_tulis(os.path.join(d, "archive.rpa"), isi, rpa)
        if getattr(self, "sesudah", None):
            self.sesudah(d)

        def periksa(g2, peta, tl_benar):
            tl_benar = {k for k in tl_benar if k not in self.c.netral}
            h = {"tl": len(tl_benar), "masuk": 0, "rusak": []}
            try:
                x = self.jalankan(g2, {k: sorted(v) for k, v in peta.items()})
            except Exception as ex:
                h["rusak"].append(str(ex)[-400:])
                return h
            harap, masuk = x["harap"], set()
            for lt, a in asal.items():
                b = x["tampil"].get(lt)
                if b == a:
                    continue
                if b in harap.get(a, ()):
                    masuk.add(a)
                else:
                    p = {rapat(k): {rapat(y) for y in v} for k, v in harap.items() if k.strip()}
                    ok, pakai = tukar(rapat(a), p)
                    if b is not None and rapat(b) in ok:
                        masuk |= {k for k in harap if rapat(k) in pakai}
                    else:
                        h["rusak"].append(f"{lt}: {a[:70]!r} -> {str(b)[:90]!r}")
            ada = {rapat(v) for v in asal.values()}
            polos = {k: rapat(re.sub(r"\{[^{}]*\}", "", k)) for k in tl_benar}
            tampak = {}
            for k in tl_benar:
                a = next((o for o in harap if set(harap[o]) and self._sama(o, k)), None)
                tampak[k] = a
            h["belum"] = [k for k, a in tampak.items() if not (a in masuk)]
            h["masuk"] = len(tl_benar) - len(h["belum"])
            return h
        return self.c.hasil(periksa, **op)

    @staticmethod
    def _sama(tampil, kunci):
        """Teks tampil berasal dari kunci ini? [..] sudah terisi nilainya, {..} hilang."""
        k = re.sub(r"\{[^{}]*\}", "", kunci).replace("[[", "\x01").replace("%%", "%")
        k = re.sub(r"\[(?:[^\[\]]|\[[^\[\]]*\])*\]", "\x02", k)
        pola = re.escape(k).replace("\x02", ".*?").replace("\x01", r"\[")
        return re.fullmatch(pola, tampil, re.S) is not None

    def jalankan(self, g, peta, cek=True):
        import shutil
        import tempfile
        t = tempfile.mkdtemp()
        g2 = os.path.join(t, "g")
        shutil.copytree(g, g2)
        shutil.rmtree(os.path.join(g2, "renpy"), ignore_errors=True)
        hs = os.path.join(t, "h.json")
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "zz_uji.txt"), encoding="utf-8").read()
        kep = f"init -1500 python:\n    import json as _uji_json\n    config.label_overrides['_gl_test'] = 'uji_kosong'\n    UJI_LAYAR = {self.layar!r}\n    UJI_KODE = {self.kode!r}\n    UJI_HASIL = {hs!r}\n    UJI_PETA = _uji_json.loads({json.dumps(peta)!r})\n\n"
        env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", RENPY_RENDERER="sw", RENPY_LESS_UPDATES="1", HOME=t, RENPY_LESS_MOUSE="1")
        try:
            tulis(g2, "game/zz_uji.rpy", kep.replace("    UJI_LAYAR", f"    UJI_KOMPILASI = {not cek}\n    UJI_LAYAR", 1) + src)
            r = subprocess.run(["/usr/bin/python3.12", RENPY, g2, "--savedir", os.path.join(t, "s")], capture_output=True, text=True, env=env, timeout=60)
            if not os.path.exists(hs):
                tb = ""
                for f in ("traceback.txt", "errors.txt", "log.txt"):
                    p = os.path.join(g2, f)
                    if os.path.exists(p):
                        tb += open(p, encoding="utf-8", errors="replace").read()[-900:]
                raise RuntimeError("Ren'Py: " + r.stdout[-500:] + r.stderr[-900:] + tb)
            if cek:
                return json.load(open(hs, encoding="utf-8"))
            for r_, _, fs in os.walk(os.path.join(g2, "game")):
                for f in fs:
                    if f.endswith(".rpyc") and not f.startswith("zz_uji"):
                        p = os.path.join(r_, f)
                        shutil.copy(p, os.path.join(g, os.path.relpath(p, g2)))
        finally:
            shutil.rmtree(t, ignore_errors=True)


# ---------------------------------------------------------------- KAG: TyranoScript dan KiriKiri
_TAG_JEDA = re.compile(r"\[(?:r|l|p|cm|er|lr|pcm|np|plc|wp)\]|\[(?:pg|page|lr)\s*\]|^\s*_", re.I | re.M)


def kag_polos(t):
    return _TAG_JEDA.sub("", t).replace("？", "?").replace("！", "!").replace('"', "").replace("'", "")


def kag_blok(nama, teks, out):
    """Satu file .ks -> blok teks di antara baris struktur. Baris struktur (label, komentar, @tag, #nama) masuk sendiri-sendiri."""
    kum, n, skrip, komen = [], 0, None, False

    def tutup():
        nonlocal n, kum
        if kum:
            out[f"{nama}/{n}"] = "\n".join(kum)
            n += 1
            kum = []
    for b in teks.replace("\r\n", "\n").split("\n"):
        s = b.strip()
        if skrip is not None:
            skrip.append(b)
            if re.search(r"\[?@?end(script|html)\]?", s, re.I):
                out[f"{nama}/{n}"] = "\n".join(skrip)
                n, skrip = n + 1, None
            continue
        if komen or s.startswith("/*"):
            komen = "*/" not in s
            out[f"{nama}/{n}"] = "K " + b
            n += 1
            continue
        if re.match(r"(\[|@)(iscript|html)\b", s, re.I):
            tutup()
            skrip = [b]
            continue
        if not s:
            continue
        if s[0] in ";*@#":
            tutup()
            out[f"{nama}/{n}"] = b
            n += 1
        else:
            kum.append(b)
    tutup()


def teks_buka(b):
    for bom, e in ((b"\xff\xfe", "utf-16-le"), (b"\xef\xbb\xbf", "utf-8")):
        if b.startswith(bom):
            return b[len(bom):].decode(e)
    for e in ("utf-8", "cp932"):
        try:
            return b.decode(e)
        except UnicodeDecodeError:
            pass
    return b.decode("latin-1")


def xp3_buat(path, files, indeks="zlib", kompres=(), lanjut=False, awal=b"", potong=0):
    """XP3 ditulis di sini sendiri. indeks: zlib|polos; lanjut: kepala KrkrZ (0x17 + penunjuk 0x80); potong: isi dibagi beberapa segmen."""
    magic = b"XP3\r\n \n\x1a\x8bg\x01"
    kep = magic + (struct.pack("<QI", 0x17, 1) + b"\x80" + struct.pack("<Q", 0) if lanjut else b"")
    badan = bytearray(kep + bytes(8))
    entri = b""
    for nm, b in files.items():
        seg = b""
        bag = [b[i:i + potong] for i in range(0, len(b), potong)] if potong and len(b) > potong else [b]
        tot = 0
        for x in bag:
            c = zlib.compress(x) if kompres is True or nm in (kompres or ()) else x
            seg += struct.pack("<IQQQ", 1 if c is not x else 0, len(badan), len(x), len(c))
            badan += c
            tot += len(c)
        n16 = nm.encode("utf-16-le")
        info = struct.pack("<IQQH", 0, len(b), tot, len(nm)) + n16 + b"\0\0"
        ch = lambda k, d: k + struct.pack("<Q", len(d)) + d
        isi = ch(b"info", info) + ch(b"segm", seg) + ch(b"adlr", struct.pack("<I", zlib.adler32(b)))
        entri += ch(b"File", isi)
    pos = len(badan)
    if indeks == "zlib":
        c = zlib.compress(entri)
        badan += b"\x01" + struct.pack("<QQ", len(c), len(entri)) + c
    else:
        badan += b"\x00" + struct.pack("<Q", len(entri)) + entri
    struct.pack_into("<Q", badan, len(kep) if lanjut else 11, pos)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(awal + bytes(badan))


def xp3_isi(path):
    b = open(path, "rb").read()
    d0 = b.find(b"XP3\r\n \n\x1a\x8bg\x01")
    if d0 < 0:
        return {}
    p = d0 + struct.unpack_from("<Q", b, d0 + 11)[0]
    out = {}
    while True:
        fl = b[p]
        if fl & 7 == 1:
            c, _ = struct.unpack_from("<QQ", b, p + 1)
            ix, akhir = zlib.decompress(b[p + 17:p + 17 + c]), p + 17 + c
        else:
            n = struct.unpack_from("<Q", b, p + 1)[0]
            ix, akhir = b[p + 9:p + 9 + n] if not fl & 0x80 else b"", p + 9 + (0 if fl & 0x80 else n)
        i = 0
        while i + 12 <= len(ix):
            n = struct.unpack_from("<Q", ix, i + 4)[0]
            f, j, nm, segs = ix[i + 12:i + 12 + n], 0, "", []
            while ix[i:i + 4] == b"File" and j + 12 <= len(f):
                m = struct.unpack_from("<Q", f, j + 4)[0]
                d = f[j + 12:j + 12 + m]
                if f[j:j + 4] == b"info":
                    nm = d[22:22 + 2 * struct.unpack_from("<H", d, 20)[0]].decode("utf-16-le")
                elif f[j:j + 4] == b"segm":
                    segs = [struct.unpack_from("<IQQQ", d, k) for k in range(0, m, 28)]
                j += 12 + m
            if nm:
                out[nm.replace("\\", "/")] = b"".join(zlib.decompress(b[d0 + o:d0 + o + c]) if fl2 & 7 else b[d0 + o:d0 + o + c] for fl2, o, _, c in segs)
            i += 12 + n
        if not fl & 0x80:
            return out
        p = d0 + struct.unpack_from("<Q", b, akhir if fl & 7 else p + 9)[0]


def kag_baca(g, paket=False):
    """Semua teks game KAG; arsip patch menang atas data.xp3, dicocokkan lewat nama file tanpa folder (seperti KiriKiri)."""
    if paket:
        g = buka_kemas(g)
    out, isi = {}, {}
    arsip = sorted((f for f in os.listdir(g) if f.lower().endswith((".xp3", ".exe"))), key=lambda f: ("patch" in f.lower(), f.lower()))
    for f in arsip:
        try:
            x = xp3_isi(os.path.join(g, f))
        except (zlib.error, struct.error):
            continue
        for k, b in x.items():
            isi[k.lower().split("/")[-1]] = b
    for r, _, fs in os.walk(g):
        for f in fs:
            if f.lower().endswith((".ks", ".tjs", ".js", ".csv", ".json", ".txt", ".html")):
                isi[os.path.relpath(os.path.join(r, f), g).replace(os.sep, "/").lower() if not arsip else f.lower()] = open(os.path.join(r, f), "rb").read()
    for k, b in sorted(isi.items()):
        if k.endswith(".ks"):
            kag_blok(k, teks_buka(b), out)
        elif k.endswith((".tjs", ".js", ".csv", ".json", ".txt", ".html")):
            for i, x in enumerate(teks_buka(b).replace("\r\n", "\n").split("\n")):
                out[f"{k}/{i}"] = x
    return out


class GameKag:
    def __init__(self):
        self.c, self.f = Catat(), {}

    def ks(self, nama, isi, benar=(), salah=(), enc="utf-8"):
        self.f[nama] = isi if isinstance(isi, bytes) else (b"\xff\xfe" + isi.encode("utf-16-le") if enc == "utf-16" else isi.encode(enc))
        self.c.t(list(benar)), self.c.k(list(salah))

    def hasil(self, g, kemas=None, buat=None, **op):
        if buat:
            os.makedirs(g, exist_ok=True)
            buat(g, self.f)
        else:
            for k, v in self.f.items():
                tulis(g, k, v)
        if kemas:
            kemas(g)
        baca = lambda d: kag_baca(d, bool(kemas))
        return self.c.hasil(periksa_baca(baca, baca(g), longgar=kag_polos, **op.pop("pr", {})), **op)
