"""Ukuran beban (waktu, memori puncak, tulisan ke penyimpanan, ruang sementara) tiap tahap di game BESAR buatan sendiri, karena HP jauh
lebih lambat dan memorinya terbatas. Yang diukur jalur aplikasi (app_api): buka game, Ambil teks, layar game, editor, terjemahan (AI tiruan
tanpa jeda), Cek kualitas, Inject, Inject ulang satu baris, Kemas APK. Hasil teksnya juga dicatat supaya dua versi kode bisa dibandingkan.
Pakai: python tests/sim_beban.py <folder_kerja> [regex nama] [--repo folder] [--json hasil.json] [--tahap a,b] [--kali 1] [--profil tahap] [--apk]
Angka komputer; HP kelas menengah kira-kira 3-6 kali lebih lambat."""
import cProfile
import hashlib
import io
import json
import multiprocessing as mp
import os
import pstats
import random
import re
import shutil
import sys
import threading
import time
import traceback

SINI = os.path.dirname(os.path.abspath(__file__))
for _p in (SINI, os.path.join(SINI, "sim_lain")):
    sys.path.insert(0, _p)
import sim_ekstraksi as SE  # noqa: E402
from sim_kalimat import kal  # noqa: E402

R, opsi = SE.R, SE.opsi
BESAR = {}
NAMA = {"ja": ["春香", "先輩", "みなと", "店長", "ユキ"], "en": ["Haruka", "Captain Reed", "Mina", "Shopkeeper", "Yuki"]}


def besar(nama, **op):
    def f(fn):
        BESAR[nama] = dict(buat=fn, **op)
        return fn
    return f


def naskah(bhs, a, n):
    """n kalimat unik (sepersepuluhnya kembar seperti di game asli)."""
    k = kal(bhs, 0, 60)
    out = []
    for i in range(a, a + n):
        t = k[i % len(k)]
        if i % 10:
            t = (f"第{i}夜、" if bhs == "ja" else f"Night {i}: ") + t
        out.append(t)
    return out


def isi_media(g, mb, eks=(".png", ".ogg", ".rpgmvp"), sub="img", per=700 << 10):
    r = random.Random(5)
    blok = r.randbytes(4 << 20)
    kep = {".png": b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\x02\0\0\0\x02\0\x08\6\0\0\0", ".ogg": b"OggS\0\2" + bytes(22), ".rpgmvp": b"RPGMV\0\0\0\0\3\1\0\0\0\0\0"}
    n = 0
    while n < (mb << 20):
        i = n // per
        p = os.path.join(g, sub, f"f{i % 20:02d}")
        os.makedirs(p, exist_ok=True)
        e = eks[i % len(eks)]
        a = r.randrange(len(blok) - per)
        with open(os.path.join(p, f"aset_{i:05d}{e}"), "wb") as f:
            f.write(kep.get(e, b"") + blok[a:a + per])
        n += per


@besar("rpgm-mz")
def _(g):
    from bangun_lain import GameMV, cmd
    gm = GameMV(mz=True)
    gm.sistem["gameTitle"] = "Harbor of Lanterns"
    n = 0
    for peta in range(200):
        for e in range(25):
            t = naskah("ja", n, 8)
            gm.acara(gm.dialog(t[0], t[1], nama=NAMA["ja"][e % 5]), cmd(230, 60), gm.dialog(*t[2:4], nama=NAMA["ja"][(e + 1) % 5]), gm.pilihan("はい", "いいえ"),
                     gm.dialog(t[4], t[5]), cmd(250, {"name": "Door1", "volume": 90}), gm.dialog(t[6]), *[cmd(355 if j % 9 == 0 else 121, 1, 1, 0) if j % 9 else cmd(230, j) for j in range(30)], nama=f"EV{e:03d}", peta=peta)
            n += 8
    for i in range(900):
        gm.item(("Items", "Weapons", "Skills", "Armors")[i % 4], f"道具{i}", description=naskah("ja", 900000 + i, 1)[0], note="<Tag: 5>\n<Icon: 3>" * 3)
    gm.bangun(g)
    isi_media(g, 300)


@besar("tyrano")
def _(g):
    from bangun_lain import tulis
    tulis(g, "index.html", "<html><head><title>Kota</title></head><body></body></html>")
    tulis(g, "tyrano/tyrano.js", "/*tyrano*/" + "var a=1;\n" * 5000)
    tulis(g, "data/system/Config.tjs", ";System.title = Kota\n;scWidth = 1280\n")
    n = 0
    for s in range(120):
        b = ["*start|港の朝"]
        for i, t in enumerate(naskah("ja", n, 250)):
            b += [f"#{NAMA['ja'][i % 5]}", t + "[l][r]" if i % 3 else t + "[p]"] + (['[bg storage="room.jpg" time="100"]', "[playse storage=se1.ogg]"] if i % 6 == 0 else [])
        n += 250
        tulis(g, f"data/scenario/s{s:03d}.ks", "\n".join(b) + "\n")
    isi_media(g, 250, (".png", ".ogg"), "data/fgimage")


@besar("kirikiri-xp3")
def _(g):
    from bangun_lain import tulis, xp3_buat
    f, n = {"startup.tjs": 'Scripts.execStorage("system/Initialize.tjs");\n', "system/Initialize.tjs": "// init\n" * 200}, 0
    for s in range(120):
        b = ["*start|港の朝"]
        for i, t in enumerate(naskah("ja", n, 250)):
            b += [f"【{NAMA['ja'][i % 5]}】" if i % 2 else ";", t + "[l][r]" if i % 3 else t + "[p]"] + (['[image storage="room" layer=base]'] if i % 6 == 0 else [])
        n += 250
        f[f"scenario/s{s:03d}.ks"] = "\r\n".join(b) + "\r\n"
    f = {k: v.encode("cp932" if k.endswith(".ks") else "utf-8") for k, v in f.items()}
    blok = random.Random(3).randbytes(5 << 20)
    for i in range(400):
        f[f"image/a{i:04d}.png"] = b"\x89PNG\r\n\x1a\n" + blok[i * 1000:i * 1000 + (700 << 10)]
    xp3_buat(os.path.join(g, "data.xp3"), f, kompres=[k for k in f if k.endswith(".ks")])
    tulis(g, "Kota.exe", b"MZ" + bytes(100) + b"KiriKiri")


@besar("renpy")
def _(g):
    from bangun_lain import tulis
    tulis(g, "game/options.rpy", 'define config.name = _("Harbor of Lanterns")\ndefine config.version = "1.0"\n')
    tulis(g, "renpy/vc_version.py", "version = u'8.1.3.23091805'\nofficial = True\n")
    n = 0
    for s in range(80):
        b = ['define m%d = Character(_("Mira"))' % s, f"label bab{s}:"]
        for i, t in enumerate(naskah("en", n, 500)):
            t = t.replace('"', "'")
            b.append(f'    m{s} "{t}"' if i % 2 else f'    "{t}"')
            if i % 40 == 0:
                b += ["    menu:", f'        "Go to the pier {i}":', '            "Waves."', f'        "Stay here {i}" if coins > 2:', "            pass"]
        n += 500
        tulis(g, f"game/bab{s:02d}.rpy", "\n".join(b) + "\n    return\n")
    isi_media(g, 250, (".png", ".ogg"), "game/images")


@besar("gamemaker")
def _(g):
    from bangun_lain import tulis
    import struct
    import kasus_gm_besar as KG
    b = KG.buat(naskah("en", 0, 20000))
    # aset gambar: ditambahkan di ujung chunk AUDO supaya ukuran seperti game asli
    blok = random.Random(3).randbytes(4 << 20)
    with open(_jalan(g, "data.win"), "wb") as f:
        tambah = 200 << 20
        i = b.rindex(b"AUDO")
        b = bytearray(b)
        struct.pack_into("<I", b, i + 4, struct.unpack_from("<I", b, i + 4)[0] + tambah)
        struct.pack_into("<I", b, 4, len(b) - 8 + tambah)
        f.write(b)
        for _ in range(tambah // len(blok)):
            f.write(blok)
    tulis(g, "Kota.exe", b"MZ" + bytes(99))


def _jalan(g, rel):
    p = os.path.join(g, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


@besar("rgss-ace")
def _(g):
    from bangun_lain import GameRGSS, cmd
    gm = GameRGSS()
    gm.sistem["gameTitle"] = "Harbor of Lanterns"
    n = 0
    for peta in range(200):
        for e in range(20):
            t = naskah("ja", n, 8)
            gm.acara(gm.dialog(t[0], t[1]), cmd(230, 60), gm.dialog(*t[2:4]), gm.pilihan("はい", "いいえ"), gm.dialog(t[4], t[5]), gm.dialog(t[6]),
                     *[cmd(121, 1, 1, 0)] * 25, nama=f"EV{e:03d}", peta=peta)
            n += 8
    for i in range(800):
        gm.item(("Items", "Weapons", "Skills", "Armors")[i % 4], f"道具{i}", description=naskah("ja", 900000 + i, 1)[0])
    gm.hasil(g)
    isi_media(g, 150, (".png", ".ogg"), "Graphics/Pictures")


def _ruang(nm):
    d = os.path.join(SINI, "sim_" + nm)
    sys.path.insert(0, d)
    f = os.path.join(d, "kasus.py")
    r = dict(SE.__dict__)
    exec(compile(open(f, encoding="utf-8").read(), f, "exec"), r)
    return r


def _unity(g, wadah, bundel=1, **op):
    U = _ruang("unity")
    N, T, K = U["N"], U["T"], U["K"]
    gm = U["Game"](**{"unity": U["V22"], "mono": True, **op.pop("gm", {})})
    gm.skrip = U["PAKAI"] + """
[Serializable] public class Baris { public int no; public string penutur; public string naskah; public string ekspresi; }
public class Babak : ScriptableObject { public string judulBabak; public Baris[] baris; }
public class Papan : MonoBehaviour { public string label; public string kunciSuara; public int harga; }
"""
    n = 0
    for b in range(300):
        gm.objek("Babak", f"babak{b}", f"level{b % bundel}", judulBabak=N(f"Chapter {b}"),
                 baris=[dict(no=i, penutur=N(NAMA["en"][i % 5]), naskah=T(t), ekspresi=K("smile_soft")) for i, t in enumerate(naskah("en", n, 80))])
        n += 80
    for i in range(6000):
        gm.objek("Papan", f"papan{i}", f"level{i % bundel}", label=T(f"Sign number {i}, read it well."), kunciSuara=K(f"sfx/door_{i}"), harga=i)
    for i in range(40):
        gm.teks(f"cerita{i}", "\n".join(f"{NAMA['en'][j % 5]}: {t}" for j, t in enumerate(naskah("en", 500000 + i * 200, 200))))
    blok = random.Random(3).randbytes(1 << 20)
    for i in range(op.pop("mb", 200)):                        # objek besar seperti tekstur/suara
        gm.ta.append((f"gambar{i}", bytes([137, 80, 78, 71, i % 256]) + blok[i:] + blok[:i], f"level{i % bundel}"))
    gm.bangun(g, wadah, **op)


@besar("unity-lepas")
def _(g):
    _unity(g, "lepas", 8)


@besar("unity-bundle")
def _(g):
    _unity(g, "bundle", 40, komp="lz4")


@besar("unity-data-il2cpp")
def _(g):
    _unity(g, "data", 8, gm=dict(il2cpp=True, mono=False), mb=120)


def _unreal(g, **op):
    U = _ruang("unreal")
    T = U["T"]
    gm = U["Game"]()
    gm.iostore = op.get("iostore")
    ver = "5.3" if op.get("iostore") else "4.27"
    d = {}
    n = 0
    for b in range(60):
        for i, t in enumerate(naskah("en", n, 400)):
            d.setdefault(f"Bab{b}", {})[f"K{i}"] = (T(t), T(t))
        n += 400
    gm.locres("en", d)
    for i in range(1500):
        gm.file(f"Content/Data/t{i}.json", json.dumps({"rows": [{"id": j, "path": f"/Game/A/B{j}", "Text": naskah("en", 700000 + i * 3 + j, 1)[0]} for j in range(3)]}))
    blok = random.Random(3).randbytes(2 << 20)
    for i in range(op.pop("mb", 250)):
        gm.file(f"Content/Movies/m{i}.bin", bytes([i % 256]) * 7 + blok[i:i + (1 << 20)])
    gm.bangun(g, **op)


@besar("unreal-pak")
def _(g):
    _unreal(g, versi="V11")


@besar("unreal-pak-zlib")
def _(g):
    _unreal(g, versi="V11", komp="Zlib", mb=120)


@besar("godot")
def _(g):
    G = _ruang("godot")
    T = G["T"]
    gm = G["Game"]("4.3", 2)
    n = 0
    for s in range(120):
        b = ["extends Resource", "@export var baris = ["]
        for t in naskah("en", n, 100):
            b.append("\t" + json.dumps(t) + ",")
        b.append("]")
        n += 100
        gm.gd(f"cerita/bab{s}.gd", "\n".join(b) + "\n")
        gm.scene(f"layar/l{s}.tscn", [("Akar", "Control", None, {})] + [(f"L{i}", "Label", ".", {"text": T(t)}) for i, t in enumerate(naskah("en", 300000 + s * 60, 60))])
    gm.tabel("bahasa.csv", ["en", "ja"], {f"K_{i}": [T(t), t] for i, t in enumerate(naskah("en", 400000, 6000))})
    for i in range(400):
        gm.berkas[f"data/d{i}.json"] = json.dumps({"dialog": [{"speaker": NAMA["en"][j % 5], "text": t, "sprite": "a/b.png"} for j, t in enumerate(naskah("en", 600000 + i * 20, 20))]})
    gm.bangun(g)
    # aset media di ujung wadah: ditulis langsung ke PCK oleh pembaca sendiri
    G["tambah_media"](os.path.join(g, "Kota.pck"), 250) if "tambah_media" in G else None


@besar("bgi-arc")
def _(g):
    _vn(g, "bgi")


@besar("siglus")
def _(g):
    _vn(g, "siglus")


def _vn(g, jenis):
    import bangun_vn as B
    ns = []
    n = 0
    for s in range(100):
        o = [("L", "awal")]
        for i, t in enumerate(naskah("ja", n, 250)):
            if i % 2:
                o.append(("N", NAMA["ja"][i % 5]))
                t = f"「{t}」"
            o += [("M", t), ("K", f"bg_{i % 9:02d}")]
        n += 250
        ns.append(o + [("L", "akhir")])
    blok = random.Random(3).randbytes(3 << 20)
    from bangun_lain import tulis
    if jenis == "bgi":
        tulis(g, "data01000.arc", B.bgi_arc([(f"s{i:03d}", B.bgi_skrip(o)) for i, o in enumerate(ns)]))
        tulis(g, "BGI.exe", b"MZ" + bytes(99))
        for i in range(6):
            tulis(g, f"data0{2 + i}000.arc", B.bgi_arc([(f"g{j:03d}", blok[j * 7:j * 7 + (900 << 10)]) for j in range(35)]))
    else:
        tulis(g, "Scene.pck", B.sig_pck([(f"s{i:03d}", B.sig_dat(o)) for i, o in enumerate(ns)]))
        tulis(g, "SiglusEngine.exe", b"MZ" + bytes(99))
        isi_media(g, 200, (".g00", ".owp"), "g00")


# ---------------------------------------------------------------- pengukuran
def _hwm(reset=False):
    if reset:
        open("/proc/self/clear_refs", "w").write("5")
    s = open("/proc/self/status").read()
    return int(re.search(r"VmHWM:\s+(\d+)", s).group(1)) / 1024, int(re.search(r"VmRSS:\s+(\d+)", s).group(1)) / 1024


def _io():
    return int(re.search(r"\nwchar: (\d+)", "\n" + open("/proc/self/io").read()).group(1)), int(re.search(r"\nrchar: (\d+)", "\n" + open("/proc/self/io").read()).group(1))


AI_CPU = [0.0]


class Ukur:
    def __init__(self, root):
        self.root, self.h, self.log = root, {}, io.StringIO()

    def __call__(self, nama, fn, *a, **k):
        import gc
        gc.collect()
        hen, ruang = threading.Event(), [0]
        prof = cProfile.Profile() if opsi("--profil") == nama else None
        tm = None
        if opsi("--memori") == nama:                          # rincian memori di titik puncak
            import tracemalloc
            tracemalloc.start(1)
            tm = [0, None]

        def pantau():
            st = lambda: (lambda s: (s.f_blocks - s.f_bfree) * s.f_frsize)(os.statvfs(self.root))
            a0 = st()
            while not hen.wait(0.05):
                ruang[0] = max(ruang[0], st() - a0)
                if tm:
                    import tracemalloc
                    kini = tracemalloc.get_traced_memory()[0]
                    if kini > tm[0] * 1.3:
                        tm[0], tm[1] = kini, tracemalloc.take_snapshot()
        w = threading.Thread(target=pantau, daemon=True)
        if not prof:
            w.start()
        rss0 = _hwm(True)[1]
        tl0, tb0 = _io()
        lo, le = sys.stdout, sys.stderr
        sys.stdout = sys.stderr = self.log
        n0 = self.log.tell()
        ai0 = AI_CPU[0]
        c0, t0 = time.process_time(), time.time()
        galat = None
        try:
            hasil = prof.runcall(fn, *a, **k) if prof else fn(*a, **k)
        except (Exception, SystemExit) as ex:
            hasil, galat = None, repr(ex)[:300] + traceback.format_exc()[-700:]
        t, c = time.time() - t0, time.process_time() - c0
        if tm:
            snap = tm[1]
            tracemalloc.stop()
            for st in snap.statistics("lineno")[:25]:
                print(f"{st.size / 1048576:7.1f}MB {st.count:>8} {st.traceback}", file=lo)
        t, c = t - (AI_CPU[0] - ai0), c - (AI_CPU[0] - ai0)                # tanpa kerja AI tiruan
        sys.stdout, sys.stderr = lo, le
        hen.set()
        if not prof:
            w.join()
        tl1, tb1 = _io()
        x = dict(t=round(t, 2), cpu=round(c, 2), mb=round(_hwm()[0] - self.dasar), naik=round(_hwm()[0] - rss0), tulis=round((tl1 - tl0) / 1048576, 1), baca=round((tb1 - tb0) / 1048576, 1),
                 ruang=round(ruang[0] / 1048576), log=self.log.tell() - n0)
        if galat:
            x["galat"] = galat
        self.h[nama] = x
        if prof:
            s = io.StringIO()
            pstats.Stats(prof, stream=s).sort_stats(opsi("--urut", "cumtime")).print_stats(int(opsi("--baris", 60)))
            print(s.getvalue(), file=lo)
            if opsi("--pemanggil"):
                s = io.StringIO()
                pstats.Stats(prof, stream=s).sort_stats("ncalls").print_callers(opsi("--pemanggil"))
                print(s.getvalue(), file=lo)
        return hasil


def sidik_folder(g):
    h = hashlib.md5()
    for r, ds, fs in os.walk(g):
        ds.sort()
        for f in sorted(fs):
            p = os.path.join(r, f)
            h.update(os.path.relpath(p, g).encode())
            with open(p, "rb") as b:
                while x := b.read(1 << 22):
                    h.update(x)
    return h.hexdigest()


APK_KS = os.path.join(R, "asal.ks")


def jadikan_apk(nama, g, tuj):
    """Folder game besar -> APK seperti buatan pembuatnya (ditandatangani). Hanya engine yang susunan APK-nya sederhana."""
    import subprocess
    from sim_apk import bungkus as B
    if not os.path.exists(APK_KS):
        subprocess.run(["keytool", "-genkeypair", "-keystore", APK_KS, "-alias", "asal", "-keyalg", "RSA", "-keysize", "2048", "-validity", "9000", "-storepass",
                        "kuncilain", "-keypass", "kuncilain", "-dname", "CN=Pembuat Game"], capture_output=True, check=True)
    entri = []
    for r, ds, fs in os.walk(g):
        for f in sorted(fs):
            p = os.path.join(r, f)
            rel = os.path.relpath(p, g).replace(os.sep, "/")
            if rel.endswith(".exe"):
                continue
            if rel == "libil2cpp.so":
                n = "lib/arm64-v8a/libil2cpp.so"
            elif nama.startswith("unity"):
                x = rel.split("/", 1)[-1]
                n = "assets/" + x[16:] if x.startswith("StreamingAssets/") else "assets/bin/Data/" + x.replace("il2cpp_data/", "Managed/")
            elif nama in ("rpgm-mz", "tyrano"):
                n = "assets/www/" + rel
            elif nama == "gamemaker":
                n = "assets/" + ("game.droid" if rel == "data.win" else rel)
            elif nama == "renpy":
                if not rel.startswith("game/"):
                    continue
                n = "assets/x-game/" + "/".join("x-" + y for y in rel.split("/")[1:])
            else:
                n = "assets/" + rel
            entri.append((n, p, B.metode(n)))
    apk = os.path.join(tuj, "Game.apk")
    B.tulis_zip(apk, B.inti_apk("libunity.so" if nama.startswith("unity") else "librenpython.so" if nama == "renpy" else "libmain.so") + entri, 16384, False)
    subprocess.run(["apksigner", "sign", "--ks", APK_KS, "--ks-pass", "pass:kuncilain", "--v1-signing-enabled", "false", "--v2-signing-enabled", "true", apk], check=True)
    shutil.rmtree(g)
    return apk


def ukur_game(nama, q):
    import subprocess
    kerja = os.path.join(R, "jalan_" + nama + ("_lama" if "--repo" in sys.argv else "") + (opsi("--profil") or ""))
    subprocess.run(["umount", "-q", kerja], stderr=subprocess.DEVNULL)
    shutil.rmtree(kerja, ignore_errors=True)
    os.makedirs(kerja)
    subprocess.run(["mount", "-t", "tmpfs", "none", kerja])              # ruang sementara tiap game terukur sendiri
    os.makedirs(os.path.join(kerja, "_game"))
    g = os.path.join(kerja, "_game", "Game")
    shutil.copytree(os.path.join(R, "asal", nama), g)
    h = {"nama": nama}
    try:
        from sim_apk import ai_tiruan
        P = SE.siapkan_app(kerja)
        import app_api as A
        A.P = P
        A.siapkan(kerja)
        P.SET.update(ai_pilah=False, asisten_mode="otomatis", qa_sebelum_inject=False)
        U = Ukur(kerja)
        U.dasar = _hwm()[1]
        h["dasar"] = round(U.dasar)
        pakai = (opsi("--tahap") or "").split(",") if opsi("--tahap") else None
        boleh = lambda x: not pakai or x in pakai
        if "--apk" in sys.argv:
            apk = jadikan_apk(nama, g, kerja)
            h["apk_mb"] = round(os.path.getsize(apk) / 1048576)
            g = P.folder_untuk_apk(apk)
            U("bongkar", P.apk_bongkar, apk, g)
        pr = U("buka", P.siapkan_game, g)
        U("ambil", P.aksi_ekstrak, pr)
        data = P.muat_entries(pr) or {"entries": []}
        es = data["entries"]
        h["n"] = len(es)
        h["sidik_teks"] = hashlib.md5("\0".join(str(e.get("original")) + str(e.get("path")) for e in es).encode("utf-8", "replace")).hexdigest()
        if boleh("layar"):
            U("daftar", A.daftar, True)
            P._CACHE_STATUS.clear()
            U("layar1", A.status, g)
            U("layar2", A.status, g)
        if boleh("editor"):
            U("ed_info", A.ed_info, g)
            U("ed_daftar", A.daftar_kalimat, g, "", "", 0, 50)
            U("ed_cari", A.ed_cari, g, "Night 12" if any("Night" in str(e.get("original")) for e in es[:200]) else "第12")
        ai = ai_tiruan.AI(P)
        asli_ai = P.panggil_ai

        def hitung(*a, **k):
            c = time.thread_time()
            try:
                return asli_ai(*a, **k)
            finally:
                AI_CPU[0] += time.thread_time() - c
        P.panggil_ai = hitung
        type(pr)._tes_cek = True
        P.SET.update(cek_kualitas="otomatis")
        if boleh("tl") and es:
            del data, es
            U("terjemah", P.jalankan_pilihan, pr, "2")
            h["n_ai"] = dict(ai.n)
        else:
            SE.isi_terjemahan([e for e in es if not e.get("dilewati")], P.pola_engine(pr))
            P.simpan_teks(pr, data)
        data = es = None
        U("inject", P.aksi_inject, pr, None)
        h["sidik_game"] = sidik_folder(g)
        data = P.muat_entries(pr)
        e = next((e for e in data["entries"] if e.get("translation") and not e.get("dilewati") and len(e["translation"]) > 12), None) if data else None
        if e and boleh("ulang"):
            if hasattr(P, "ubah_entri_uji"):
                pass
            U("simpan1", A.ubah_entri, g, e.get("file") or "", e.get("path"), e["translation"][:-3] + "abc") if False else None
            e["translation"] = e["translation"] + " ya"
            U("simpan", P.simpan_teks, pr, data)
            del data, e
            U("inject2", P.aksi_inject, pr, None)
        if "--apk" in sys.argv:
            h["kemas_jadi"] = bool(U("kemas", P.aksi_kemas_apk, pr))
        h["tahap"] = U.h
        if "--log" in sys.argv:
            h["log"] = U.log.getvalue()[-6000:]
    except Exception:
        h["galat"] = traceback.format_exc()[-1500:]
    if "--simpan" not in sys.argv:
        os.chdir("/")
        shutil.rmtree(kerja, ignore_errors=True)
        subprocess.run(["umount", "-q", kerja], stderr=subprocess.DEVNULL)
        shutil.rmtree(kerja, ignore_errors=True)
    q.put(h)


def siapkan_asal(nama):
    d = os.path.join(R, "asal", nama)
    if os.path.isdir(d):
        return
    t = d + ".tmp"
    shutil.rmtree(t, ignore_errors=True)
    os.makedirs(t)
    BESAR[nama]["buat"](t)
    os.rename(t, d)


def tampil(h):
    th = h.get("tahap", {})
    o = [f"== {h['nama']} teks {h.get('n')} dasar {h.get('dasar')}MB total {sum(x['t'] for x in th.values()):.1f}s puncak +{max([x['mb'] for x in th.values()] or [0])}MB ruang +{max([x['ruang'] for x in th.values()] or [0])}MB {h.get('galat', '')}"]
    for k, x in th.items():
        o.append(f"   {k:<9} {x['t']:>7.2f}s cpu {x['cpu']:>6.2f} | puncak +{x['mb']:>4}MB (naik {x['naik']:>4}) | tulis {x['tulis']:>7}MB baca {x['baca']:>7}MB ruang +{x['ruang']}MB | log {x['log']}" + (" GALAT " + x["galat"] if x.get("galat") else ""))
    return "\n".join(o + ([h["log"]] if h.get("log") else []))


def satu(nama):
    ctx = mp.get_context("fork")
    if not os.path.isdir(os.path.join(R, "asal", nama)):
        p = ctx.Process(target=siapkan_asal, args=(nama,))
        p.start()
        p.join()
        if not os.path.isdir(os.path.join(R, "asal", nama)):
            return {"nama": nama, "galat": "tidak bisa dibuat"}
    q = ctx.Queue()
    p = ctx.Process(target=ukur_game, args=(nama, q))
    p.start()
    try:
        h = q.get(timeout=int(opsi("--batas", 900)))
    except Exception:
        h = {"nama": nama, "galat": "tidak selesai"}
        p.kill()
    p.join()
    return h


if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor
    SE.jalur_app()
    pola = SE.ARG[1] if len(SE.ARG) > 1 else "."
    out = []
    with ThreadPoolExecutor(int(opsi("--pekerja", 3))) as ex:
        for h in ex.map(satu, [n for n in BESAR if re.search(pola, n)]):
            out.append(h)
            print(tampil(h), flush=True)
    if opsi("--json"):
        json.dump(out, open(opsi("--json"), "w"), ensure_ascii=False, indent=1)
