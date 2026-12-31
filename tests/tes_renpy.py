"""Uji Ren'Py: ekstrak .rpy (extend, pembicara berupa string, string multi-baris) dan teks UI
(nama Character, renpy.notify, _(), text/textbutton di screen) dari .rpy dan .rpyc, lalu inject.
Pakai: python tests/tes_renpy.py <folder_kerja>"""
import os, sys, io, json, types, pickle, zlib, struct, shutil
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()

# ---------- .rpy: dialog ----------
RPY = '''define e = Character("Eileen", color="#c8ffc8")
define m = Character(_("Ibu"))

screen hud():
    text "Skor kamu"
    textbutton _("Lanjutkan") action Return()
    textbutton "Simpan" action ShowMenu("save")
    text "[nilai] poin"
    add "gambar/latar.png"

label start:
    e "Halo semua, apa kabar?"
    extend " Semoga baik."
    e -senyum marah "Aku menolak."
    "Narator" "Hari mulai gelap."
    e "Kalimat ini panjang
       dan berlanjut ke baris berikutnya."
    $ renpy.notify("Permainan disimpan")
    $ renpy.notify(_("Bab baru terbuka"))
    menu:
        "Pilihan pertama":
            pass
    return
'''
hasil = P.rpy_ekstrak_teks(RPY, "script.rpy")
per_teks = {e["original"]: e for e in hasil}
dialog = [e["original"] for e in hasil if e.get("kind") == "dialog"]
for t in ("Halo semua, apa kabar?", " Semoga baik.", "Hari mulai gelap.",
          "Kalimat ini panjang dan berlanjut ke baris berikutnya.", "Aku menolak."):
    assert t in dialog, (t, dialog)
assert per_teks["Hari mulai gelap."]["pembicara"] == "Narator", per_teks["Hari mulai gelap."]
assert per_teks[" Semoga baik."]["pembicara"] == "", per_teks[" Semoga baik."]
assert per_teks["Pilihan pertama"]["kind"] == "pilihan"
print("  ok: .rpy extend, pembicara string, dialog multi-baris")

# ---------- .rpy: teks UI ----------
ui = {e["original"]: e.get("kind") for e in hasil if e.get("kind") in P.RPY_JENIS_UI}
harap = {"Eileen": "nama", "Ibu": "nama", "Narator": "nama", "Skor kamu": "menu", "Lanjutkan": "menu", "[nilai] poin": "menu",
         "Simpan": "menu", "Permainan disimpan": "sistem", "Bab baru terbuka": "sistem"}
for t, k in harap.items():
    assert ui.get(t) == k, (t, k, ui)
assert "gambar/latar.png" not in ui, ui
assert len([e for e in hasil if e["original"] == "Lanjutkan"]) == 1, "duplikat _() di textbutton"
print("  ok: .rpy nama Character, notify, _(), text/textbutton (interpolasi & berkas dilewati)")


# ---------- .rpyc tiruan ----------
def kelas(modul, nama, atribut):
    mod = sys.modules.get(modul)
    if mod is None:
        mod = types.ModuleType(modul)
        sys.modules[modul] = mod
        induk, _, anak = modul.rpartition(".")
        if induk:
            kelas_induk = sys.modules.get(induk) or types.ModuleType(induk)
            sys.modules.setdefault(induk, kelas_induk)
            setattr(kelas_induk, anak, mod)
    k = type(nama, (object,), {"__module__": modul})
    setattr(mod, nama, k)

    def buat(**kw):
        o = k()
        o.__dict__.update(atribut)
        o.__dict__.update(kw)
        return o
    return k, buat


class PyCode(object):
    def __getstate__(self):
        return (1, self.source, ("game/script.rpy", 1), "exec")

    def __setstate__(self, st):
        self.source = st[1]


PyCode.__module__ = "renpy.ast"
sys.modules.setdefault("renpy", types.ModuleType("renpy"))
sys.modules.setdefault("renpy.ast", types.ModuleType("renpy.ast"))
sys.modules["renpy.ast"].PyCode = PyCode


def pycode(src):
    p = PyCode()
    p.source = src
    return p


_, Say = kelas("renpy.ast", "Say", {"who": None, "what": "", "linenumber": 0})
_, Define = kelas("renpy.ast", "Define", {"linenumber": 0})
_, TranslateSay = kelas("renpy.ast", "TranslateSay", {"who": None, "what": "", "linenumber": 0, "language": None})
_, Translate = kelas("renpy.ast", "Translate", {"linenumber": 0, "language": None})
_, Python = kelas("renpy.ast", "Python", {"linenumber": 0})
_, Screen = kelas("renpy.ast", "Screen", {"linenumber": 0})
_, Label = kelas("renpy.ast", "Label", {"linenumber": 0})
_, SLScreen = kelas("renpy.sl2.slast", "SLScreen", {})
_, SLDisplayable = kelas("renpy.sl2.slast", "SLDisplayable", {})
TextKls, _ = kelas("renpy.text.text", "Text", {})
TbKls, _ = kelas("renpy.ui", "_textbutton", {})

stmts = [
    Define(linenumber=1, varname="e", code=pycode('Character("Eileen", color="#fff")')),
    Screen(linenumber=3, screen=SLScreen(name="hud", children=[
        SLDisplayable(displayable=TextKls, style="text", positional=['"Skor kamu"'], children=[]),
        SLDisplayable(displayable=TbKls, style="button", positional=['_("Lanjutkan")'], children=[]),
        SLDisplayable(displayable=TextKls, style="text", positional=['"[nilai] poin"'], children=[]),
    ])),
    Label(linenumber=10, name="start", block=[
        Say(linenumber=11, who="e", what="Halo dari rpyc"),
        TranslateSay(linenumber=13, who="mc", what="I refuse.", identifier="start_abc"),       # Ren'Py 8.1+
        TranslateSay(linenumber=14, who="mc", what="Aku menolak.", language="indonesian"),     # tl bawaan game
        Translate(linenumber=15, block=[Say(linenumber=15, who="e", what="Dengan suara")]),
        Python(linenumber=12, code=pycode('renpy.notify("Tersimpan")')),
    ]),
]
isi = zlib.compress(pickle.dumps(({"version": 5}, stmts), 2))
game = os.path.join(R, "GameRenpy", "game")
os.makedirs(game)
kepala = b"RENPY RPC2" + struct.pack("<III", 1, 10 + 24, len(isi)) + struct.pack("<III", 0, 0, 0)
with open(os.path.join(game, "script.rpyc"), "wb") as f:
    f.write(kepala + isi)
data = P.rpyc_muat(os.path.join(game, "script.rpyc"))
hasil_c = []
P.rpyc_kumpulkan(data[1], "script.rpy", hasil_c, set())
P.rpyc_kumpulkan_ui(data[1], "script.rpy", hasil_c)
k_c = {e["original"]: e.get("kind") for e in hasil_c}
assert "Aku menolak." not in k_c, k_c
for t, k in {"I refuse.": "dialog", "Dengan suara": "dialog", "Halo dari rpyc": "dialog", "Eileen": "nama", "Skor kamu": "menu", "Lanjutkan": "menu", "[nilai] poin": "menu", "Tersimpan": "sistem"}.items():
    assert k_c.get(t) == k, (t, k, k_c)
print("  ok: .rpyc nama Character, notify, text/textbutton di screen")

# ---------- inject: dialog lewat filter, UI lewat config.replace_text ----------
with open(os.path.join(game, "script.rpy"), "w", encoding="utf-8") as f:
    f.write(RPY)
pr = P.siapkan_game(os.path.join(R, "GameRenpy"))
assert pr.engine == "RENPY", pr.engine
lap = P.Laporan()
entries = P.renpy_ekstrak(pr)
for e in entries:
    e["translation"] = "ID:" + e["original"].strip()
P.renpy_inject(pr, entries, lap)
dlg = json.load(open(os.path.join(game, P.RPY_DATA), encoding="utf-8"))
uij = json.load(open(os.path.join(game, P.RPY_DATA_UI), encoding="utf-8"))
assert dlg.get("Halo dari rpyc") == "ID:Halo dari rpyc" and "Eileen" not in dlg, dlg
assert uij.get("Eileen") == "ID:Eileen" and uij.get("Tersimpan") == "ID:Tersimpan", uij
loader = open(os.path.join(game, P.RPY_LOADER), encoding="utf-8").read()
assert "config.replace_text" in loader and P.RPY_DATA_UI in loader
import textwrap
kode_loader = textwrap.dedent(loader.split("init -999 python:\n", 1)[1])


class _Cfg(object):
    say_menu_text_filter = None
    replace_text = None


cfg = _Cfg()
renpy_tiruan = types.SimpleNamespace(file=lambda n: open(os.path.join(game, n), "rb"))
exec(compile(kode_loader, "loader", "exec"), {"renpy": renpy_tiruan, "config": cfg})
assert cfg.say_menu_text_filter("Halo dari rpyc") == "ID:Halo dari rpyc"
assert cfg.replace_text("Eileen") == "ID:Eileen" and cfg.replace_text("lain") == "lain"
print("  ok: inject menulis peta dialog dan peta UI, loader memasang config.replace_text")
# ---------- Kemas APK: loader .rpy dikompilasi jadi .rpyc (Ren'Py Android tidak menjalankan .rpy) ----------
_, Init = kelas("renpy.ast", "Init", {"linenumber": 0})


def tulis_rpyc(path, stmts, data=None):
    isi = zlib.compress(pickle.dumps((data or {"version": 5003000, "key": "unlocked"}, stmts), 2))
    with open(path, "wb") as f:
        f.write(b"RENPY RPC2" + struct.pack("<III", 1, 34, len(isi)) + struct.pack("<III", 0, 0, 0) + isi)


def cek_loader_rpyc(isi, KInit, KPython):
    assert isi[:10] == b"RENPY RPC2", isi[:10]
    slot, mulai, panjang = struct.unpack("<III", isi[10:22])
    data, st = pickle.loads(zlib.decompress(isi[mulai:mulai + panjang]))
    assert data == {"version": 5003000, "key": "unlocked"}, data
    assert len(st) == 1 and type(st[0]) is KInit and st[0].priority == -999, st
    py = st[0].block[0]
    assert type(py) is KPython and py.filename == "game/" + P.RPY_LOADER and py.next is None
    assert st[0].name != py.name and st[0].name[0] == "game/" + P.RPY_LOADER, (st[0].name, py.name)
    assert py.store == "store" and py.hide is False
    c2 = _Cfg()
    exec(compile(py.code.source, "loader", "exec"), {"renpy": renpy_tiruan, "config": c2})
    assert c2.say_menu_text_filter("Halo dari rpyc") == "ID:Halo dari rpyc"
    return py


templat = os.path.join(R, "templat.rpyc")
tulis_rpyc(templat, [Init(linenumber=1, priority=0, name=("game/gui.rpy", 1, 1), filename="game/gui.rpy", next=None,
                          block=[Python(linenumber=2, name=("game/gui.rpy", 1, 2), filename="game/gui.rpy", hide=False,
                                        store="store", code=pycode("gui.init(1280, 720)"), next=None)])])
isi = P.renpy_buat_rpyc(templat, loader, P.RPY_LOADER)
py = cek_loader_rpyc(isi, sys.modules["renpy.ast"].Init, sys.modules["renpy.ast"].Python)
with open(os.path.join(R, "baca.rpyc"), "wb") as f:
    f.write(isi)
assert type(P.rpyc_muat(os.path.join(R, "baca.rpyc"))[1][0]).__name__ == "Init"
print("  ok: loader dikompilasi jadi .rpyc dengan format & versi dari .rpyc game")

# node ber-__slots__ (Ren'Py 7.4+/8): state (None, {...}) ikut ditiru
mod = sys.modules["renpy.ast"]
lama = (mod.Init, mod.Python)


class InitS(object):
    __slots__ = ["name", "filename", "linenumber", "next", "statement_start", "priority", "block"]


class PythonS(object):
    __slots__ = ["name", "filename", "linenumber", "next", "statement_start", "hide", "code", "store"]


for k, nm in ((InitS, "Init"), (PythonS, "Python")):
    k.__module__, k.__name__, k.__qualname__ = "renpy.ast", nm, nm
    setattr(mod, nm, k)
pyS, inS = PythonS(), InitS()
for o, kv in ((pyS, dict(name=("game/a.rpy", 1, 2), filename="game/a.rpy", linenumber=2, next=None, hide=False,
                         code=pycode("x = 1"), store="store")),
              (inS, dict(name=("game/a.rpy", 1, 1), filename="game/a.rpy", linenumber=1, next=None, priority=0,
                         block=[pyS]))):
    for a, v in kv.items():
        setattr(o, a, v)
pyS.statement_start = pyS
inS.statement_start = inS
del inS.priority                                   # Ren'Py 8 tidak menyimpan nilai bawaan (priority 0)
templat2 = os.path.join(R, "templat2.rpyc")
PyCode.__getstate__ = lambda self: (1, self.source, ("game/a.rpy", 1), "exec", 3, 12345, 4)   # Ren'Py 8 baru
tulis_rpyc(templat2, [inS], {"version": 5003000, "key": "unlocked", "deferred_parse_errors": {"x": ["galat"]},
                              "expressions": [("1 + 1", "eval")]})
isi2 = P.renpy_buat_rpyc(templat2, loader, P.RPY_LOADER)
PyCode.__getstate__ = lambda self: (1, self.source, ("game/script.rpy", 1), "exec")
py2 = cek_loader_rpyc(isi2, InitS, PythonS)
assert py2.statement_start is py2
_, _, panjang2 = struct.unpack("<III", isi2[10:22])
teks_pickle = zlib.decompress(isi2[34:34 + panjang2])
assert P._hash32(py2.code.source).to_bytes(4, "little") in teks_pickle, "hashcode harus dihitung ulang dari kode loader"
assert b"12345" not in teks_pickle and (12345).to_bytes(2, "little") + b"\x00\x00" not in teks_pickle
assert P._hash32("") == 0x811c9dc5 and P._hash32("a") == 0xe40c292c
mod.Init, mod.Python = lama
print("  ok: node __slots__ (Ren'Py 8) tetap berbentuk sama; priority bawaan diisi, hashcode dihitung ulang, data contoh tidak ikut")

# alur Kemas APK: loader .rpyc ditambahkan ke daftar file yang dikemas
for f in os.listdir(game):
    if f.endswith(".rpyc"):
        os.remove(os.path.join(game, f))
shutil.copy(templat, os.path.join(game, "gui.rpyc"))
ubah = {"game/" + P.RPY_LOADER: os.path.join(game, P.RPY_LOADER), "game/" + P.RPY_DATA: os.path.join(game, P.RPY_DATA)}
assert P.renpy_loader_rpyc_apk(pr, ubah)
assert ("game/" + P.RPY_LOADER + "c") in ubah, ubah
cek_loader_rpyc(open(ubah["game/" + P.RPY_LOADER + "c"], "rb").read(), sys.modules["renpy.ast"].Init, sys.modules["renpy.ast"].Python)
os.remove(os.path.join(game, "gui.rpyc"))
ubah = {"game/" + P.RPY_LOADER: os.path.join(game, P.RPY_LOADER)}
assert not P.renpy_loader_rpyc_apk(pr, ubah)      # tanpa .rpyc game sebagai contoh: Kemas APK dibatalkan
assert P.renpy_loader_rpyc_apk(pr, {"game/" + P.RPY_DATA: "x"})   # tanpa loader: tidak ada yang perlu dikompilasi
print("  ok: Kemas APK menambah loader .rpyc, dibatalkan bila tidak bisa")

# ---------- menu NgertiGame (Buka galeri) ----------
isi_m = P.renpy_buat_rpyc(templat, P.RPY_MENU_ISI, P.RPY_MENU, prioritas=999)
_, _, pj = struct.unpack("<III", isi_m[10:22])
_, st_m = pickle.loads(zlib.decompress(isi_m[34:34 + pj]))
pym = st_m[0].block[0]
assert st_m[0].priority == 999 and pym.filename == "game/" + P.RPY_MENU and st_m[0].name[0] == "game/" + P.RPY_MENU
kode_menu = pym.code.source
compile(kode_menu, "menu", "exec")


class _Pers(object):
    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        return None


class _Kat(dict):
    pass


def _env(always):
    gp = types.SimpleNamespace(_seen_images={("bg", "kamar"): True}, _seen_ever={"start": True})
    layar, catat = {}, []
    rp = types.SimpleNamespace(
        game=types.SimpleNamespace(persistent=gp, script=types.SimpleNamespace(namemap={1: types.SimpleNamespace(code=types.SimpleNamespace(
            source="persistent.cg_taman = True\npersistent.scene_speed = True\npersistent.gallery_mode = True")), 2: types.SimpleNamespace(name="x")})),
        display=types.SimpleNamespace(image=types.SimpleNamespace(images={("bg", "kamar"): 1, ("cg", "satu"): 1, ("cg", "dua"): 1})),
        get_all_labels=lambda: ["start", "cg_satu_replay", "akhir"],
        define_screen=lambda nama, f, **kw: layar.__setitem__(nama, (f, kw)),
        get_screen=lambda n: n in catat, show_screen=lambda n: catat.append(n),
        notify=lambda s: catat.append(("notify", s)), restart_interaction=lambda: None, save_persistent=lambda: None)
    cfg = types.SimpleNamespace(interact_callbacks=[], after_load_callbacks=[])
    if always:
        cfg.always_shown_screens = []
    panggil = []

    class UI(object):
        def __getattr__(self, n):
            return lambda *a, **k: panggil.append((n, a, k))
    Gallery = type("Gallery", (object,), {})
    g = Gallery()
    img = types.SimpleNamespace(conditions=["persistent.cg1"])
    g.buttons = {"cg1": types.SimpleNamespace(conditions=["x"], images=[img])}
    env = {"renpy": rp, "config": cfg, "persistent": _Pers(), "ui": UI(), "Solid": lambda c: ("solid", c),
           "Show": lambda n: ("show", n), "Hide": lambda n: ("hide", n), "Function": lambda f: ("fn", f), "g_galeri": g}
    return env, rp, cfg, layar, catat, panggil, g, img


for always in (False, True):
    env, rp, cfg, layar, catat, panggil, g, img = _env(always)
    exec(compile(kode_menu, "menu", "exec"), env)
    assert set(layar) == {"ngerti_tombol", "ngerti_panel"} and layar["ngerti_panel"][1]["modal"] == "True"
    if always:
        assert cfg.always_shown_screens == ["ngerti_tombol"] and not cfg.interact_callbacks
    else:
        cfg.interact_callbacks[0]()
        assert catat == ["ngerti_tombol"]
    assert len(cfg.after_load_callbacks) == 1 and g.buttons["cg1"].conditions == ["x"]   # belum dibuka: galeri utuh
    layar["ngerti_tombol"][0]()
    layar["ngerti_panel"][0]()
    teks = [c[1][0] for c in panggil if c[0] in ("textbutton", "text")]
    assert "Buka galeri" in teks and "Menu NgertiGame" in teks and "\u2261" in teks, teks
    buka = next(c[2]["clicked"][1] for c in panggil if c[0] == "textbutton" and c[1][0] == "Buka galeri")
    buka()
    assert rp.game.persistent._seen_images == {("bg", "kamar"): True, ("cg", "satu"): True, ("cg", "dua"): True}
    assert all(rp.game.persistent._seen_ever.get(l) for l in ("start", "cg_satu_replay", "akhir"))
    assert g.buttons["cg1"].conditions == [] and img.conditions == []
    assert env["persistent"]._ngm_galeri is True and env["persistent"].cg_taman is True
    assert env["persistent"].scene_speed is None and env["persistent"].gallery_mode is None       # pengaturan tidak ikut
    assert any(isinstance(c, tuple) and "2 gambar baru, 1 galeri" in c[1] for c in catat), catat
    pindah = next(c[2]["clicked"][1] for c in panggil if c[0] == "textbutton" and c[1][0].startswith("Pindah"))
    pindah()
    assert env["persistent"]._ngm_letak == 1
# setelah dibuka, galeri yang dibuat ulang ikut terbuka saat memuat save
img.conditions = ["y"]
cfg.after_load_callbacks[0]()
assert img.conditions == []
# kode menu yang rusak tidak menghentikan game
env, *_ = _env(False)
env["renpy"].define_screen = None
exec(compile(kode_menu, "menu", "exec"), env)
# Kemas APK: ngerti_menu.rpyc ikut, tanpa .rpyc contoh dilewati tanpa membatalkan
shutil.copy(templat, os.path.join(game, "gui.rpyc"))
ubah = {}
assert P.renpy_menu_apk(pr, ubah, {"menu_renpy": True}) and ubah.get("game/" + P.RPY_MENU + "c"), ubah
assert not P.renpy_menu_apk(pr, {}, {"menu_renpy": False})
os.remove(os.path.join(game, "gui.rpyc"))
assert not P.renpy_menu_apk(pr, {}, {"menu_renpy": True})
print("  ok: menu NgertiGame (Buka galeri) dikompilasi .rpyc, membuka gambar, replay & syarat Gallery")
print("LULUS")
