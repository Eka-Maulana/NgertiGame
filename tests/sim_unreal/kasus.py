# Kasus simulasi Unreal (dijalankan sim_ekstraksi.py). Kalimat karangan sendiri.
import json as _json
import struct as _st
from bangun import ALAT, FT, Game, K, N, Nm, SIAP, T, crc_sumber, fs, locres_baca, repak_pack, semua_isi  # noqa: F401
from sim_kalimat import kal


def tt(bhs, a, n=1):
    v = kal(bhs, a, n)
    return T(v) if n == 1 else [T(x) for x in v]


def periksa_ue(gm):
    """Sesudah Inject: tiap FText dicari seperti engine (locres menurut namespace + kunci + hash sumber); FString dilihat di asetnya."""
    asal = dict(gm.berkas)

    def f(g, peta, tl_benar):
        h = {"tl": len(tl_benar), "masuk": 0, "rusak": []}
        try:
            isi = semua_isi(g)
        except Exception as ex:
            h["rusak"].append(repr(ex)[:300])
            return h
        lr = {}
        for k, b in isi.items():
            if k.endswith(".locres"):
                bud = k.split("/")[-2]
                try:
                    for ns, d in locres_baca(b).items():
                        lr.setdefault(bud, {}).setdefault(ns, {}).update(d)
                except Exception as ex:
                    h["rusak"].append(f"{k}: {ex!r}"[:200])
        masuk, balik = set(), {}
        for o, ts in peta.items():
            for t in ts:
                balik.setdefault(t, []).append(o)
        for (ns, k), s in gm.ft.items():
            for bud in ("en", "ja"):
                x = lr.get(bud, {}).get(ns, {}).get(k)
                if x and x[0] == crc_sumber(s):
                    masuk.update(balik.get(x[1], ()))
        lepas = "".join("" for _ in ())
        for p, t in gm.st:
            b = isi.get(p + ".uexp", b"") + isi.get("*.uexp", b"")
            for tl in peta.get(t, ()):
                if fs(tl) in b:
                    masuk.add(t)
        for k, b in isi.items():
            if k.endswith((".json", ".csv", ".txt", ".xml")) and k in asal and b != asal[k]:
                s = b.decode("utf-8-sig")
                if k.endswith(".json"):
                    try:
                        _json.loads(s)
                    except ValueError as ex:
                        h["rusak"].append(f"{k}: {ex}")
                for o, ts in peta.items():
                    if any(_json.dumps(t, ensure_ascii=False)[1:-1] in s or t in s for t in ts):
                        masuk.add(o)
        # aset yang ditulis ulang harus tetap paket yang sah menurut retoc (hanya bentuk 4.27/5.x)
        ubah = [k for k, b in isi.items() if k in asal and k.endswith((".uasset", ".uexp")) and b != asal[k]]
        if ubah and not gm.iostore:
            import tempfile
            import subprocess
            with tempfile.TemporaryDirectory() as td:
                for k in {x.rsplit(".", 1)[0] for x in ubah}:
                    for e in (".uasset", ".uexp"):
                        q = os.path.join(td, "a", *(k + e).split("/"))
                        os.makedirs(os.path.dirname(q), exist_ok=True)
                        open(q, "wb").write(isi[k + e])
                r = subprocess.run([os.path.join(ALAT, "retoc"), "to-zen", "--version", gm.uev, os.path.join(td, "a"), os.path.join(td, "o.utoc")], capture_output=True, text=True)
                if r.returncode:
                    h["rusak"].append("retoc menolak aset: " + (r.stdout + r.stderr)[-200:])
        for k, b in asal.items():
            if k not in isi and k.endswith((".locres", ".json", ".csv", ".txt")):
                h["rusak"].append("hilang: " + k)
        h["masuk"] = len(masuk & set(tl_benar))
        return h
    return f


def ue(grup, id_, bentuk):
    def bungkus(fn):
        for nm, ver, bg in bentuk:
            def buat(g, fn=fn, ver=ver, bg=bg):
                if not SIAP:
                    return None
                gm = Game()
                gm.iostore = bg.get("iostore")
                gm.uev = "UE5_3" if ver.startswith("5") else "UE4_27"
                r = fn(gm, ver) or {}
                gm.bangun(g, **bg)
                for a in r.get("sesudah", ()):
                    a(g, gm)
                out = {"benar": gm.benar, "salah": gm.salah, "netral": gm.netral, "periksa": periksa_ue(gm)}
                out.update({k: r[k] for k in ("terkunci", "pesan", "benar", "salah") if k in r})
                return out
            kasus("UNREAL", grup, id_ + "-" + nm)(buat)
        return fn
    return bungkus


PAK4 = ("ue4", "4.27", dict(versi="V11", komp="Zlib"))
PAK4L = ("ue4-lz4", "4.27", dict(versi="V8B", komp="LZ4"))
PAK4U = ("ue4-unv", "4.27u", dict(versi="V11", komp="Zstd"))
IO5 = ("ue5-iostore", "5.3u", dict(versi="V11", iostore="UE5_3"))
IO_SEMUA = [IO5, ("ue4-iostore", "4.27", dict(versi="V11", iostore="UE4_27")), ("ue4-iostore-unv", "4.27u", dict(versi="V11", iostore="UE4_27"))] + [
    (f"ue{v[2:].replace('_', '')}-iostore", v[2:].replace("_", ".") + "u", dict(versi="V11", iostore=v)) for v in ("UE5_0", "UE5_1", "UE5_4", "UE5_5", "UE5_6")]
PAK5 = ("ue5-pak", "5.3u", dict(versi="V11"))

# ================================================================ latih
@ue("latih", "locres", [("v3", "4.27", dict(versi="V11", komp="Zlib")), ("lz4", "4.27", dict(versi="V9", komp="LZ4")), ("zstd", "5.3u", dict(versi="V11", komp="Zstd")), ("v3lama", "4.27", dict(versi="V3", komp="Zlib")), ("lepas", "4.27", dict(lepas=True))])
def _(g, ver):
    a = tt("en", 0, 24)
    d = {"": {}, "Quests": {}}
    for i, t in enumerate(a):
        d["Quests" if i % 3 else ""][f"KEY_{i}"] = (t, t)
    g.locres("en", d, 3 if "5" in ver else 2)
    g.locres("ja", {ns: {k: (s, kal("ja", int(k[4:]))) for k, (s, _) in x.items()} for ns, x in d.items()}, 3 if "5" in ver else 2, benar=False)
    g.netral += [kal("ja", i) for i in range(24)]


@ue("latih", "datatable-text", [PAK4, PAK4L, PAK4U, IO5, PAK5])
def _(g, ver):
    a = tt("en", 30, 20)
    g.aset("Data", ver, "datatable", "DT_Dialog", {f"Row{i}": dict(Speaker=FT(N("Mira" if i % 2 else "Hadi")), Line=FT(t), Portrait=Nm("mira_smile"), Voice=K("VO_Line_Take " + str(i)), Delay=1.5) for i, t in enumerate(a)})
    g.aset("Data", ver, "datatable", "DT_Items", {f"Item{i}": dict(Name=FT(T(n)), Desc=FT(t), Price=i * 10) for i, (n, t) in enumerate(zip(("Copper Lantern", "Old Compass", "Glass Bottle"), tt("en", 60, 3)))})


@ue("latih", "datatable-string", [PAK4, PAK4U, PAK5, ("lepas", "4.27", dict(lepas=True))])
def _(g, ver):
    a = tt("en", 70, 24)
    g.aset("Data", ver, "datatable", "DT_Story", {f"L{i}": dict(Id=K(f"story_{i:03d}"), Who=N("Mira"), Body=t, Bg=K("BG Harbor Night"), Next=i + 1) for i, t in enumerate(a)})


@ue("latih", "iostore-string", IO_SEMUA)
def _(g, ver):
    """Teks biasa (FString) di wadah IoStore: tabel, aset data bersarang, dan paket berisi beberapa ekspor."""
    a = tt("en", 300, 30)
    g.aset("Data", ver, "datatable", "DT_Story", {f"L{i}": dict(Id=K(f"story_{i:03d}"), Who=N("Mira"), Body=t, Bg=K("BG Harbor Night"), Next=i + 1) for i, t in enumerate(a[:20])})
    g.aset("Story", ver, "objek", "DA_Chapter1", "PrimaryDataAsset", ChapterTitle=FT(T("The Rainy Station")), Pages=[{"$struct": "Page", "Body": t, "Bgm": K("bgm rain loop soft")} for t in a[20:26]])
    from bangun import Aset
    b = Aset("/Game/Maps/L_Harbor", ver)
    for i, t in enumerate(a[26:]):
        b.objek(f"Sign_{i}", "Actor", Message=t, Sound=K("Sign Read Cue"), Order=i)
        g._catat(t, "")
        g.st.append(("Kota/Content/Maps/L_Harbor", str(t)))
    g.salah.append("Sign Read Cue")
    g.berkas["Kota/Content/Maps/L_Harbor.uasset"], g.berkas["Kota/Content/Maps/L_Harbor.uexp"] = b.tulis()


@ue("latih", "stringtable", [PAK4, PAK4U, IO5])
def _(g, ver):
    a = tt("en", 100, 14)
    g.aset("Strings", ver, "stringtable", "ST_UI", dict({f"line_{i}": t for i, t in enumerate(a)}, btn_start=T("Start Game"), btn_quit=T("Quit")))
    g.aset("UI", ver, "objek", "WBP_Main", "TextBlock", paket="/Script/UMG", Text=FT("", kunci="btn_start", tabel="/Game/Strings/ST_UI.ST_UI"))


@ue("latih", "widget-blueprint", [PAK4, PAK4U, IO5, PAK5])
def _(g, ver):
    for i, t in enumerate(("Resume", "Main Menu", "Are you sure you want to quit?", "Controls")):
        g.aset("UI", ver, "objek", f"WBP_Item{i}", "TextBlock", paket="/Script/UMG", Text=FT(T(t)), ToolTipText=FT(K("Text Block")), Tag=Nm("ui"))
    from bangun import Aset
    a = Aset("/Game/Blueprints/BP_Door", ver)
    ts = [FT(T("The door is locked. Find the brass key.")), FT(T("鍵がかかっている。")), K("Door BeginPlay reached"), FT(T("You found the brass key!"))]
    a.objek("Default__BP_Door_C", "Actor", Prompt=FT(T("Open the door")), Debug=K("door debug line"))
    a.fungsi("ExecuteUbergraph_BP_Door", ts)
    for x in ts + [FT(T("Open the door"))]:
        g._catat(x, "")
    g.salah.append("door debug line")
    p = "Kota/Content/Blueprints/BP_Door"
    g.berkas[p + ".uasset"], g.berkas[p + ".uexp"] = a.tulis()


@ue("latih", "dataasset-bersarang", [PAK4, PAK4U, PAK5])
def _(g, ver):
    a = tt("ja", 20, 18)
    g.aset("Story", ver, "objek", "DA_Chapter1", "PrimaryDataAsset", ChapterTitle=FT(T("雨の夜の駅")), Pages=[{"$struct": "Page", "Body": t, "Bgm": K("bgm rain loop soft"), "Choices": [T("先へ進む"), T("引き返す")]} for t in a])


@ue("latih", "json-di-pak", [PAK4, IO5])
def _(g, ver):
    a = tt("en", 130, 16)
    g.aset("UI", ver, "objek", "WBP_Kosong", "TextBlock", paket="/Script/UMG", Tag=Nm("ui"))
    g.file("Content/Data/dialogue.json", _json.dumps({"scenes": [{"id": f"s{i}", "speaker": "Mira", "text": str(t), "camera": "cam_close"} for i, t in enumerate(a[:8])]}, indent=1), a[:8], ["cam_close"])
    g.file("Content/Data/quests.csv", "id,title,description\n" + "".join(f'q{i},"Quest {i}","{t}"\n' for i, t in enumerate(a[8:])), a[8:])


def _kunci_indeks(nama):
    """Pak lain yang daftar isinya dienkripsi: bendera di penutup menyala dan indeksnya teracak (isi asli tidak dipakai)."""
    def f(g, gm):
        import random
        r = random.Random(9)
        p = os.path.join(gm.paks, nama)
        isi = bytes(r.getrandbits(8) for _ in range(40000))
        idx = bytes(r.getrandbits(8) for _ in range(2048))
        ft = bytes(16) + b"\1" + _st.pack("<IIQQ", 0x5A6F12E1, 11, len(isi), len(idx)) + bytes(20) + b"Zlib".ljust(32, b"\0") + bytes(128)
        open(p, "wb").write(isi + idx + ft)
    return f


@ue("latih", "terkunci-sebagian", [PAK4])
def _(g, ver):
    g.aset("Data", ver, "datatable", "DT_Dialog", {f"Row{i}": dict(Line=FT(t)) for i, t in enumerate(tt("en", 30, 10))})
    return {"sesudah": [_kunci_indeks("pakchunk1-WindowsNoEditor.pak")], "terkunci": ["Kota/Content/Paks/pakchunk1-WindowsNoEditor.pak"]}


# ================================================================ sisihan (dibuat sesudah latihan 100%)
@ue("sisihan", "campur-locres-aset", [PAK4, PAK4U, IO5])
def _(g, ver):
    """Sebagian teks sudah ada di .locres, sebagian hanya di aset; kunci bernama dan namespace berisi."""
    a = tt("en", 150, 20)
    d = {"Dialogue": {f"NPC_{i}": (t, t) for i, t in enumerate(a[:8])}}
    g.locres("en", d, 2)
    g.aset("Data", ver, "datatable", "DT_Npc", {f"N{i}": dict(Greeting=FT(t, ns="Dialogue", kunci=f"NPC_{i}"), Rank=i) for i, t in enumerate(a[:14])})
    g.aset("Maps", ver, "objek", "BP_Sign_12", "Actor", Message=FT(T("Danger! Falling rocks ahead.")), Sound=K("Sign Read Cue"))


@ue("sisihan", "subtitle-string", [PAK4, PAK4U, PAK5])
def _(g, ver):
    a = tt("ja", 60, 20)
    g.aset("Subs", ver, "datatable", "DT_Subtitles", {f"S{i}": dict(StartTime=float(i), EndTime=float(i) + 1.5, Subtitle=t, WaveFile=K(f"/Game/Voice/line_{i:02d}.wav"), Emotion=K("Sad Eyes Closed")) for i, t in enumerate(a)})
    g.aset("Subs", ver, "datatable", "DT_Places", {f"P{i}": dict(PlaceName=T(n), LevelName=K(f"L_{n.replace(' ', '')}"), Tip=t) for i, (n, t) in enumerate(zip(("Old Harbor", "Glass Forest", "Clock Tower", "Quiet Village"), tt("en", 170, 4)))})


@ue("sisihan", "invarian-dan-struct", [PAK4, PAK4U, PAK5])
def _(g, ver):
    g.aset("Quests", ver, "objek", "DA_Quest_Bread", "PrimaryDataAsset", QuestName=FT(T("Fresh Bread"), kunci=None), Steps=[{"$struct": "QuestStep", "Goal": FT(t), "Marker": Nm("mk_1"), "Count": 2} for t in tt("en", 180, 5)],
           Reward={"$struct": "Reward", "Item": K("item_bread_01"), "Note": FT(T("The baker waves at you from the window."), kunci=None)}, Tags=[K("quest_main"), K("day_one")])


@ue("sisihan", "txt-dan-xml", [PAK4])
def _(g, ver):
    a = tt("en", 190, 18)
    g.file("Content/Dialogues/chapter1.txt", "\r\n".join(f"Mira: {t}" for t in a[:9]), a[:9])
    g.file("Content/Text/notes.xml", "<notes>" + "".join(f'<note id="n{i}"><body>{t}</body></note>' for i, t in enumerate(a[9:])) + "</notes>", a[9:])


@ue("sisihan", "pak-lama-gzip", [("v4", "4.27", dict(versi="V4", komp="Gzip")), ("v7", "4.27", dict(versi="V7", komp="Zlib")), ("v8a", "4.27", dict(versi="V8A", komp="Zlib"))])
def _(g, ver):
    g.aset("Data", ver, "datatable", "DT_Talk", {f"Row{i}": dict(Line=FT(t), Anim=Nm("idle")) for i, t in enumerate(tt("en", 210, 90))})


def _acak_file(gm, nama, awal=0):
    import random
    r = random.Random(4)
    p = os.path.join(gm.paks, nama)
    b = open(os.path.join(gm.paks, "Kota-Windows.utoc" if nama.endswith(".utoc") else "Kota-WindowsNoEditor.pak"), "rb").read() if awal else b""
    open(p, "wb").write((b[:awal] + bytes(r.getrandbits(8) for _ in range(30000))) if not callable(awal) else awal(b))


def _toc_terkunci(g, gm):
    b = bytearray(open(os.path.join(gm.paks, "Kota-Windows.utoc"), "rb").read())
    b[80] |= 2
    open(os.path.join(gm.paks, "pakchunk2-Windows.utoc"), "wb").write(bytes(b))
    open(os.path.join(gm.paks, "pakchunk2-Windows.ucas"), "wb").write(os.urandom(4096))


@ue("sisihan", "toc-terkunci", [IO5])
def _(g, ver):
    g.aset("Data", ver, "datatable", "DT_Dialog", {f"Row{i}": dict(Line=FT(t)) for i, t in enumerate(tt("en", 30, 10))})
    return {"sesudah": [_toc_terkunci], "terkunci": ["Kota/Content/Paks/pakchunk2-Windows.utoc"]}


@ue("sisihan", "pak-acak-dan-putus", [PAK4])
def _(g, ver):
    g.aset("Data", ver, "datatable", "DT_Dialog", {f"Row{i}": dict(Line=FT(t)) for i, t in enumerate(tt("en", 30, 10))})

    def putus(d, gm):
        b = open(os.path.join(gm.paks, "Kota-WindowsNoEditor.pak"), "rb").read()
        open(os.path.join(gm.paks, "pakchunk1b-WindowsNoEditor.pak"), "wb").write(b[:len(b) // 2])
    return {"sesudah": [lambda d, gm: _acak_file(gm, "pakchunk1-WindowsNoEditor.pak"), putus], "terkunci": ["Kota/Content/Paks/pakchunk1-WindowsNoEditor.pak"]}


def _tanpa_nama(g, gm):
    """Wadah yang daftar nama filenya dihapus pembuat game (bendera Indexed mati, daftar kosong)."""
    p = os.path.join(gm.paks, "Kota-Windows.utoc")
    b = bytearray(open(p, "rb").read())
    n, = _st.unpack_from("<I", b, 48)
    k, = _st.unpack_from("<I", b, 24)
    ekor = k * (33 if b[16] < 8 else 24)
    b[len(b) - ekor - n:len(b) - ekor] = b""
    _st.pack_into("<I", b, 48, 0)
    b[80] &= ~8 & 255
    open(p, "wb").write(bytes(b))


@ue("sisihan", "iostore-tanpa-nama", [IO5])
def _(g, ver):
    g.aset("Data", ver, "datatable", "DT_Dialog", {f"Row{i}": dict(Line=FT(t)) for i, t in enumerate(tt("en", 340, 10))})
    g.aset("Data", ver, "datatable", "DT_Lore", {f"Row{i}": dict(Lore=t, Icon=K(f"/Game/Icons/T_{i}.T_{i}")) for i, t in enumerate(tt("en", 360, 12))})
    return {"sesudah": [_tanpa_nama]}


@ue("sisihan", "iostore-novel", IO_SEMUA + [PAK4U])
def _(g, ver):
    a = tt("ja", 260, 24)
    g.aset("Novel", ver, "datatable", "DT_Novel", {f"N{i}": dict(Serif=t, Face=K("smile soft left"), VoiceId=K(f"vo_{i:03d}"), Wait=0.5, Choices=[T("先へ進む"), T("引き返す")]) for i, t in enumerate(a)})
    g.aset("Novel", ver, "datatable", "DT_Relics", {f"I{i}": dict(ItemName=T(n), Description=FT(t), IconPath=K(f"/Game/Icons/T_{i}.T_{i}")) for i, (n, t) in enumerate(zip(("Blue Umbrella", "Pocket Radio", "Wool Gloves", "Paper Map", "Tin Medal"), tt("en", 380, 5)))})


@ue("besar", "banyak-aset", [PAK4, IO5])
def _(g, ver):
    for k in range(60):
        g.aset(f"Data{k % 5}", ver, "datatable", f"DT_Bab{k}", {f"Row{i}": dict(Line=FT(t), Note=K(f"n_{i}")) for i, t in enumerate(tt("en", 40 * k, 40))})
        g.aset("Tex", ver, "objek", f"T_Batu{k}", "Texture2D", ekor=os.urandom(200000))


# ================================================================ akhir: dibuka sekali sesudah semua putaran selesai
@ue("akhir", "resep-dan-surat", [PAK4, PAK4L, PAK4U, IO5, PAK5])
def _(g, ver):
    a = tt("en", 900, 24)
    g.aset("Shop", ver, "datatable", "DT_Recipes", {f"R{i}": dict(Name=FT(T(n)), HowTo=FT(a[i]), CookTime=1.5, Mesh=Nm("sm_pot")) for i, n in enumerate(("Honey Bread", "Ginger Tea", "Plum Jam"))})
    g.aset("Mail", ver, "objek", "DA_Letters", "PrimaryDataAsset", Letters=[{"$struct": "Letter", "Sender": FT(N("Mira")), "Paragraphs": [FT(x) for x in a[3 + 3 * i:6 + 3 * i]], "Stamp": Nm("stamp_a"), "Day": i} for i in range(5)])
    g.aset("UI", ver, "stringtable", "ST_Mail", {f"mail_{i}": t for i, t in enumerate(a[18:24])})


@ue("akhir", "naskah-string", [PAK4, PAK4U, PAK5])
def _(g, ver):
    a = tt("ja", 220, 16)
    g.aset("Novel", ver, "datatable", "DT_Novel", {f"N{i}": dict(Serif=t, Face=K("smile soft left"), VoiceId=K(f"vo_{i:03d}"), Wait=0.5) for i, t in enumerate(a)})
    b = tt("en", 930, 5)
    g.aset("Novel", ver, "datatable", "DT_Relics", {f"I{i}": dict(ItemName=T(n), Description=t, IconPath=K(f"/Game/Icons/T_{i}.T_{i}")) for i, (n, t) in enumerate(zip(("Blue Umbrella", "Pocket Radio", "Wool Gloves", "Paper Map", "Tin Medal"), b))})


@ue("akhir", "berkas-teks", [PAK4, IO5])
def _(g, ver):
    a = tt("en", 950, 20)
    g.aset("UI", ver, "objek", "WBP_K", "TextBlock", paket="/Script/UMG", Text=FT(T("Tap anywhere to open the letter.")))
    g.file("Content/Story/ch1.json", _json.dumps({"nodes": [{"uid": f"n{i}", "npc": "Hadi", "line": str(t), "pose": "arms crossed"} for i, t in enumerate(a[:10])]}), a[:10], ["arms crossed"])
    g.file("Content/Story/names.csv", "Key,SourceString\n" + "".join(f'k{i},"{t}"\n' for i, t in enumerate(a[10:])), a[10:])


@ue("akhir", "campur-terkunci", [PAK4])
def _(g, ver):
    g.aset("Data", ver, "datatable", "DT_Dialog", {f"Row{i}": dict(Line=FT(t)) for i, t in enumerate(tt("en", 980, 10))})
    return {"sesudah": [_kunci_indeks("pakchunk1-WindowsNoEditor.pak")], "terkunci": ["Kota/Content/Paks/pakchunk1-WindowsNoEditor.pak"]}


# ================================================================ Unreal Engine 1-3: file bahasa ini / Coalesced
def _ini(seksi, akhir="\r\n"):
    return akhir.join(x for s, kv in seksi for x in (f"[{s}]", *(f"{k}={v}" for k, v in kv), "")) + akhir


def _coalesced(berkas, e=">"):
    s = lambda t: _st.pack(e + "i", 0) if not t else _st.pack(e + "i", len(t) + 1) + t.encode("latin-1") + b"\0" if all(ord(c) < 256 for c in t) else \
        _st.pack(e + "i", -(len(t) + 1)) + (t + "\0").encode("utf-16-be" if e == ">" else "utf-16-le")  # noqa: E731
    n = lambda x: _st.pack(e + "i", len(x))  # noqa: E731
    return n(berkas) + b"".join(s(f) + n(ss) + b"".join(s(a) + n(kv) + b"".join(s(k) + s(v) for k, v in kv) for a, kv in ss) for f, ss in berkas)


def ue3(grup, id_, bentuk=("ini",)):
    def bungkus(fn):
        for bt in bentuk:
            def buat(g, fn=fn, bt=bt):
                r = fn()
                akar = os.path.join(g, "KotaGame")
                bin_ = os.path.join(g, "Binaries", "Win32")
                os.makedirs(os.path.join(akar, "CookedPC"))
                os.makedirs(bin_)
                open(os.path.join(bin_, "KotaGame.exe"), "wb").write(b"MZ" + bytes(64))
                open(os.path.join(akar, "CookedPC", "Entry.upk"), "wb").write(_st.pack("<IHH", 0x9E2A83C1, 868, 0) + os.urandom(3000))
                toc, asal = [], {}
                for bhs, berkas in r["bahasa"].items():
                    if bt.startswith("bin"):
                        fs_ = {f"KotaGame/Localization/Coalesced_{bhs}.bin": _coalesced([(f"..\\..\\KotaGame\\Localization\\{bhs}\\{nm}.{bhs.lower()}", ss) for nm, ss in berkas], ">" if bt == "binbe" else "<")}
                    else:
                        fs_ = {f"KotaGame/Localization/{bhs}/{nm}.{bhs.lower()}": b"\xff\xfe" + _ini(ss).encode("utf-16-le") if bt == "ini" else _ini(ss).encode("cp1252", "replace") for nm, ss in berkas}
                    for f, b in fs_.items():
                        p = os.path.join(g, *f.split("/"))
                        os.makedirs(os.path.dirname(p), exist_ok=True)
                        open(p, "wb").write(b)
                        asal[f] = b
                        toc.append(f"{len(b)} 0 ..\\{f.replace('/', chr(92))} 0")
                open(os.path.join(akar, "PCConsoleTOC.txt"), "w").write("\r\n".join(toc))

                def periksa(g, peta, tl_benar):
                    h = {"tl": len(tl_benar), "masuk": 0, "rusak": []}
                    masuk, semua = set(), ""
                    dt = open(os.path.join(akar, "PCConsoleTOC.txt"), encoding="latin-1").read()
                    for f, b0 in asal.items():
                        b = open(os.path.join(g, *f.split("/")), "rb").read()
                        if f"{len(b)} 0 ..\\{f.replace('/', chr(92))} 0" not in dt:
                            h["rusak"].append("ukuran di TOC salah: " + f)
                        if bt.startswith("bin"):
                            enc = "utf-16-be" if bt == "binbe" else "utf-16-le"      # string dicari persis sesuai sandi dan panjang tercatatnya
                            ada = []
                            for x in [y.replace("\n", "\\n").replace('"', "'") for ts in peta.values() for y in ts] + r["salah"]:
                                if x.encode("latin-1", "replace") in b or x.encode(enc) in b:
                                    ada.append(x)
                            t = "\n".join(ada)
                        else:
                            t = b.decode("utf-16") if b[:2] == b"\xff\xfe" else b.decode("cp1252")
                            n0 = b0.count(b"\n")
                            if b[:2] == b0[:2] and b.count(b"\n") != n0:
                                h["rusak"].append("jumlah baris berubah: " + f)
                        for o, ts in peta.items():
                            if any(x.replace("\n", "\\n").replace('"', "'") in t for x in ts):
                                masuk.add(o)
                        semua += t + "\n"
                    h["rusak"] += ["nilai teknis hilang: " + x for x in r["salah"] if x not in semua]
                    h["masuk"] = len(masuk & set(tl_benar))
                    return h
                return {"benar": r["benar"], "salah": r["salah"], "netral": r.get("netral", []), "periksa": periksa}
            kasus("UNREAL", grup, f"{id_}-{bt}")(buat)
        return fn
    return bungkus


import os  # noqa: E402


@ue3("latih", "ue3-dialog", ("ini", "ansi", "binle", "binbe"))
def _():
    a = [str(x) for x in tt("en", 400, 18)]
    dlg = [("KotaDialog", [(f"Line{i}", f'"{t}"') for i, t in enumerate(a[:12])]), ("KotaHUD WeaponLantern", [("ItemName", '"Copper Lantern"'), ("PickupMessage", f'"{a[12]}"'), ("IconPath", '"KotaUI.Icons.lantern"')])]
    ui = [("MainMenu", [("Start", "New Game"), ("Quit", "Quit Game"), ("Hint", a[13]), ("KeyBind", "LeftMouseButton")]), ("Subtitles", [(f"Subtitles[{i}]", f'(Text="{t}",Time=0.{i}00000)') for i, t in enumerate(a[14:])])]
    esn = [("KotaGame", [(s, [(k, v if "KotaUI" in v else v.replace("e", "é")) for k, v in kv]) for s, kv in dlg]), ("KotaMenu", ui)]
    return {"bahasa": {"INT": [("KotaGame", dlg), ("KotaMenu", ui)], "ESN": esn}, "benar": a + ["Copper Lantern", "New Game", "Quit Game"], "salah": ["KotaUI.Icons.lantern", "LeftMouseButton"]}


@ue3("sisihan", "ue3-misi", ("ini", "binle"))
def _():
    a = [str(x) for x in tt("en", 430, 14)]
    mis = [("Mission01", [("MissionTitle", '"The Long Bridge"'), ("Briefing", f'"{a[0]}\\n{a[1]}"'), ("ObjectiveList", f'(ObjectiveText="{a[2]}",CompleteText="{a[3]}",ClassName="KotaObjective_Reach")')])]
    chat = [("Barks", [("Greeting", f'"{t}"') for t in a[4:10]]), ("Prompts", [("UsePrompt", '"Press <Strings:KotaGame.Keys.Use> to open the door"'), ("Money", '"You have %d coins left."'), ("SoundCue", "Kota_VO.Mira.greet_01")])]
    tip = [("LoadingTips", [(f"Tips[{i}]", t) for i, t in enumerate(a[10:])])]
    return {"bahasa": {"INT": [("Missions", mis), ("Chatter", chat), ("Tips", tip)]}, "benar": ["The Long Bridge", *a, "to open the door", "You have %d coins left."],
            "salah": ["KotaObjective_Reach", "Kota_VO.Mira.greet_01"]}
