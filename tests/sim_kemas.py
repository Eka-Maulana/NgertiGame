"""Simulasi kemas ulang APK: game buatan dari sim_ekstraksi.py dibungkus jadi APK / APK pecahan / APK + OBB (sim_apk/), lalu lewat alur aplikasi:
bongkar APK -> Ambil teks -> Inject -> Kemas APK. Hasilnya dibuka lagi pembaca lain dan dicek: bisa dibuka, isi yang tidak diterjemahkan sama
persis, kompresi & penyelarasan, tanda tangan (apksigner), semua bagian ada, terjemahan ada di dalamnya, dan game Godot dijalankan Godot asli.
Tidak ada HP di sini: pemasangan dan game Android lain hanya diperiksa strukturnya.
Pakai: python tests/sim_kemas.py <folder_kerja> [latih|sisihan|akhir|besar|semua] [--repo folder] [--json hasil.json] [--hanya regex] [--rinci] [--alur]
--alur: lewat 'Jalankan semua' aplikasi dengan AI tiruan (sim_apk/ai_tiruan.py): istilah, terjemahan, Cek kualitas, Inject, Kemas APK."""
import contextlib
import io
import json
import multiprocessing as mp
import os
import re
import shutil
import sys
import time
import traceback
import zipfile

SINI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SINI)
import sim_ekstraksi as SE  # noqa: E402
from sim_apk import bungkus as B  # noqa: E402

GRUP = SE.ARG[1] if len(SE.ARG) > 1 else "latih"
R, opsi, KASUS = SE.R, SE.opsi, []


def muat_game():
    """Semua game buatan sim_ekstraksi: {(engine, id): buat}"""
    SE.jalur_app()
    glob = SE.__dict__
    for nm in ("sim_unity", "sim_unreal", "sim_godot"):
        sys.path.insert(0, os.path.join(SINI, nm))
        for m in ("bangun", "il2cpp"):
            sys.modules.pop(m, None)
        f = os.path.join(SINI, nm, "kasus.py")
        ruang = dict(glob)
        exec(compile(open(f, encoding="utf-8").read(), f, "exec"), ruang)
        RUANG[nm[4:]] = ruang
        MODUL[nm[4:].upper()] = {m: sys.modules[m] for m in ("bangun", "il2cpp") if m in sys.modules}
        sys.path.pop(0)
    lain = os.path.join(SINI, "sim_lain")
    sys.path.insert(0, lain)
    for nm in ("rpgm", "rgss", "kag", "gm", "renpy", "akhir"):
        exec(compile(open(os.path.join(lain, f"kasus_{nm}.py"), encoding="utf-8").read(), nm, "exec"), dict(glob))
    import bangun_lain
    RUANG_RGSS["rgss_arsip"], RUANG_RGSS["buka"] = bangun_lain.rgss_arsip, bangun_lain.rgss_arsip_buka
    return {(k["engine"], k["id"]): k["buat"] for k in SE.KASUS}


RUANG, MODUL, RUANG_RGSS = {}, {}, {}


def kemas(grup, id_, engine, game, pola, **op):
    KASUS.append(dict(grup=grup, id=id_, engine=engine, game=game, pola=pola, **op))


def daftar_kasus():
    U = RUANG["unity"]
    V22, V21, V6 = U["V22"], U["V21"], U["V6"]
    babak = U["PAKAI"] + """
[Serializable] public class Baris { public int no; public string penutur; public string naskah; public string ekspresi; }
public class Babak : ScriptableObject { public string judulBabak; public Baris[] baris; }
"""

    def unity_apk(nm, arg, bg, a=0, bhs="en", n=3, kunci=False):
        def isi(g):
            g.skrip = babak
            for b in range(n):
                g.objek("Babak", f"babak{b}", f"level{b}", judulBabak=U["N"](f"Chapter {b + 1}: The Empty Station"), baris=[dict(no=i, penutur=U["N"]("Mira"), naskah=t, ekspresi=U["K"]("smile soft")) for i, t in enumerate(U["tt"](bhs, a + b * 12, 12))])
            if kunci:
                g.file("StreamingAssets/rahasia.bundle", b"UnityFS\0" + os.urandom(4000))
        U["unity"]("apk", nm, bentuk=[("", arg, dict(bg, apk=True))])(isi)

    unity_apk("u-mono", dict(unity=V22), {})
    unity_apk("u-il2cpp", dict(unity=V22, il2cpp=True), {}, 40)
    unity_apk("u-data", dict(unity=V6, mono=False), dict(wadah="data"), 80)
    unity_apk("u-split", dict(unity=V22), dict(split=1 << 12), 10)
    unity_apk("u-obb", dict(unity=V21), {}, 30)
    unity_apk("u-obb2", dict(unity=V22, il2cpp=True), {}, 130, "ja")
    unity_apk("u-bundle", dict(unity=V21, typetree=True, mono=False), dict(wadah="bundle"), 60, "ja")
    unity_apk("u-akhir", dict(unity=V22), dict(split=1 << 13), 210, "ja", 4)
    unity_apk("u-akhir-data", dict(unity=V21, il2cpp=True), dict(wadah="data"), 250)
    X = RUANG["unreal"]

    @X["ue"]("apk", "pak-gemuk", [("ue4", "4.27", dict(versi="V11"))])
    def _(g, ver):
        g.aset("Data", ver, "datatable", "DT_Story", {f"L{i}": dict(Who=X["N"]("Mira"), Body=t, Bg=X["K"]("BG Harbor Night")) for i, t in enumerate(X["tt"]("en", 400, 20))})
        g.file("Content/Movies/pembuka.mp4", os.urandom(9 << 20))
    Gd = RUANG["godot"]

    def naskah(a, bhs="en"):
        def isi(g):
            t = Gd["tt"](bhs, a, 8)
            g.scene("ui/menu.tscn", [("Menu", "Control", None, {}), ("Mulai", "Button", ".", {"text": Gd["T"]("Start Game")}),
                                     ("Cerita", "RichTextLabel", ".", {"bbcode_enabled": True, "text" if g.g4 else "bbcode_text": t[1]})] +
                    [(f"L{i}", "Label", ".", {"text": x}) for i, x in enumerate(t) if i != 1])
        return isi
    Gd["gd"]("apk", "lepas", ("3.6", "4.3"), bentuk="zip")(naskah(500))
    Gd["gd"]("apk", "renggang", ("4.7",), bentuk="sparse")(naskah(510, "ja"))
    Gd["gd"]("apk", "renggang2", ("4.7",), bentuk="sparse")(naskah(520))
    Gd["gd"]("apk", "lepas2", ("3.5", "4.4"), bentuk="zip")(naskah(530, "ja"))
    Gd["gd"]("apk", "pck", ("3.6", "4.2"))(naskah(540))
    Gd["gd"]("apk", "akhir-renggang", ("4.7",), bentuk="sparse")(naskah(550, "ja"))
    Gd["gd"]("apk", "akhir-lepas", ("4.7",), bentuk="zip")(naskah(560))
    Gd["gd"]("apk", "akhir-pck", ("4.4",))(naskah(570, "ja"))
    L, S, A = "latih", "sisihan", "akhir"
    # ---- latih
    kemas(L, "mv-apk", "RPGM", "mv-lengkap", "www")
    kemas(L, "mv-apk-nama-jepang", "RPGM", "mv-skrip-event", "www", jepang=True, tanpa_tanda=True)
    kemas(L, "mz-apks-pecahan", "RPGM", "mz-lengkap-www", "www", bentuk="apks")
    kemas(L, "tyrano-apk", "KAG", "tyrano-jepang", "www")
    kemas(L, "godot36-apk", "GODOT", "lepas-3.6", "godot-lepas")
    kemas(L, "godot43-apk", "GODOT", "lepas-4.3", "godot-lepas")
    kemas(L, "godot47-sparsepck", "GODOT", "renggang-4.7", "godot-sparse")
    kemas(L, "unity-mono-apk", "UNITY", "u-mono", "unity")
    kemas(L, "unity-split-apk-lama", "UNITY", "u-split", "unity", inti=dict(ekstrak=True, min_sdk=21, target=29))
    kemas(L, "unity-obb-xapk", "UNITY", "u-obb", "unity-obb", bentuk="xapk")
    kemas(L, "unreal-obb-xapk", "UNREAL", "locres-v3", "unreal-obb", bentuk="xapk")
    kemas(L, "unreal-obb-di-apk", "UNREAL", "datatable-string-ue4", "unreal-obb-png")
    kemas(L, "unreal-iostore-xapk", "UNREAL", "datatable-text-ue5-iostore", "unreal-obb", bentuk="xapk")
    kemas(L, "unreal-iostore-besar", "UNREAL", "iostore-string-ue5-iostore", "unreal-obb", bentuk="xapk", besar=True)
    kemas(L, "renpy-rpyc-apk", "RENPY", "rpyc-saja", "renpy")
    kemas(L, "kiri-xp3-apk", "KAG", "kiri-xp3-utf16", "assets")
    kemas(L, "gm-apk", "GM", "gms1-dasar", "gm")
    kemas(L, "rgss-ace-lepas-apk", "RGSS", "ace-lengkap", "assets")
    kemas(L, "rgss-ace-arsip-apk", "RGSS", "ace-skrip-menu", "assets", arsip=3)
    kemas(L, "rgss-vx-arsip-xapk", "RGSS", "vx-lengkap", "assets", arsip=1, bentuk="xapk")
    kemas(L, "rgss-xp-arsip-apks", "RGSS", "xp-lengkap", "assets", arsip=1, bentuk="apks")
    kemas(L, "rgss-ace-obb-xapk", "RGSS", "ace-notetag", "rgss-obb", bentuk="xapk")
    # ---- sisihan
    kemas(S, "mv-apks-bundletool", "RPGM", "mv-parameter-plugin", "www", bentuk="bundletool")
    kemas(S, "mv-terkunci-apk", "RPGM", "mv-terkunci", "www")
    kemas(S, "mz-asset-pack", "RPGM", "mz-argumen-plugin", "www", bentuk="assetpack")
    kemas(S, "tyrano-nama-jepang", "KAG", "tyrano-daftar-kode", "www", jepang=True, tanpa_tanda=True)
    kemas(S, "godot36-obb-pck", "GODOT", "pck-3.6", "godot-obb", bentuk="xapk")
    kemas(S, "godot47-sparse-apks", "GODOT", "renggang2-4.7", "godot-sparse", bentuk="apks")
    kemas(S, "godot44-lepas-xapk", "GODOT", "lepas2-4.4", "godot-lepas", bentuk="xapk")
    kemas(S, "godot42-pck-di-apk", "GODOT", "pck-4.2", "godot-lepas")
    kemas(S, "unity-il2cpp-apkm", "UNITY", "u-il2cpp", "unity", bentuk="apkm")
    kemas(S, "unity-obb-patch", "UNITY", "u-obb2", "unity-obb", bentuk="xapk", obb2=True)
    kemas(S, "unity-bundle-assetpack", "UNITY", "u-bundle", "unity", bentuk="assetpack")
    kemas(S, "unreal-apks-obb-png", "UNREAL", "iostore-novel-ue5-iostore", "unreal-obb-png", bentuk="apks")
    kemas(S, "unreal-pak-besar", "UNREAL", "pak-gemuk-ue4", "unreal-obb", bentuk="xapk")
    kemas(S, "renpy-rpa-apks", "RENPY", "rpa3-jepang", "renpy", bentuk="apks")
    kemas(S, "kiri-lanjut-xapk", "KAG", "kiri-xp3-lanjut", "assets", bentuk="xapk")
    kemas(S, "gm-jepang-apks", "GM", "gms23-jepang", "gm", bentuk="apks")
    kemas(S, "rgss-xp-lepas-xapk", "RGSS", "xp-skrip", "assets", bentuk="xapk")
    kemas(S, "rgss-ace-arsip-bundletool", "RGSS", "ace-tabel-skrip", "assets", arsip=3, bentuk="bundletool")
    kemas(S, "rgss-vx-arsip-obb", "RGSS", "vx-skrip-jepang", "rgss-obb", arsip=1, bentuk="xapk")
    # ---- akhir
    kemas(A, "mz-kedai-xapk", "AKHIR-RPGM", "mz-kedai", "www", bentuk="xapk", jepang=True, tanpa_tanda=True)
    kemas(A, "tyrano-kedai-bundletool", "KAG", "tyrano-variabel-teks", "www", bentuk="bundletool")
    kemas(A, "kiri-kedai-apk", "AKHIR-KAG", "kiri-kedai", "assets")
    kemas(A, "gm-kedai-assetpack", "AKHIR-GM", "gms2-kedai", "gm", bentuk="assetpack")
    kemas(A, "godot-kedai-sparse", "GODOT", "akhir-renggang-4.7", "godot-sparse", bentuk="xapk")
    kemas(A, "godot-kedai-lepas", "GODOT", "akhir-lepas-4.7", "godot-lepas", bentuk="apks")
    kemas(A, "godot-kedai-obb-pck", "GODOT", "akhir-pck-4.4", "godot-obb", bentuk="xapk")
    kemas(A, "unity-akhir-obb", "UNITY", "u-akhir", "unity-obb", bentuk="xapk")
    kemas(A, "unity-akhir-data", "UNITY", "u-akhir-data", "unity", bentuk="bundletool", inti=dict(ekstrak=True, min_sdk=22, target=30))
    kemas(A, "unreal-akhir-iostore", "UNREAL", "berkas-teks-ue5-iostore", "unreal-obb-png", besar=True)
    kemas(A, "unreal-akhir-terkunci", "UNREAL", "campur-terkunci-ue4", "unreal-obb", bentuk="xapk")
    kemas(A, "unreal-akhir-pak", "UNREAL", "naskah-string-ue5-pak", "unreal-obb", bentuk="xapk", obb2=True)
    kemas(A, "rgss-akhir-ace-arsip", "RGSS", "ace-skrip-event", "assets", arsip=3, bentuk="xapk")
    kemas(A, "rgss-akhir-xp-jepang", "RGSS", "xp-jepang", "assets", arsip=1)
    kemas(A, "rgss-akhir-ace-nama", "RGSS", "ace-nama-dirujuk", "rgss-obb", arsip=3, bentuk="xapk")
    # ---- paket game PC (dikemas ulang saat Inject)
    kemas(L, "paket-asar-unpacked", "RPGM", "mz-asar", "paket", isi="unpacked")
    kemas(L, "paket-nw", "RPGM", "mv-jepang-nw", "paket", isi="media")
    kemas(S, "paket-asar-integritas", "KAG", "tyrano-inggris-asar", "paket", isi="integritas")
    kemas(S, "paket-exe-nw", "KAG", "tyrano-exe-nw", "paket", isi="media")
    kemas(A, "paket-akhir-asar", "AKHIR-RPGM", "mv-jepang-asar", "paket", isi="integritas")
    kemas("besar", "mv-video-besar", "RPGM", "mv-lengkap", "www", mb=400)
    kemas("besar", "unity-obb-besar", "UNITY", "u-obb", "unity-obb", bentuk="xapk", mb=400)


def gemukkan(g):
    """Wadah .ucas dibuat besar (>8 MB) seperti game asli: isi tambahan di ujung tidak dirujuk daftar isinya."""
    for rel, p in berkas(g).items():
        if rel.endswith(".ucas") and "global" not in rel:
            with open(p, "ab") as f:
                f.write(os.urandom(9 << 20))


# ---------------------------------------------------------------- bungkus: folder game -> APK
def berkas(g):
    out = {}
    for r, ds, fs in os.walk(g):
        for f in fs:
            p = os.path.join(r, f)
            out[os.path.relpath(p, g).replace(os.sep, "/")] = p
    return out


def letak(ks, rel):
    """rel di folder game -> (bagian 'aset'|'obb'|'obb2'|'png'|None, nama entri)"""
    p, low = ks["pola"], rel.lower()
    if low.endswith((".exe", ".dll")) and p != "unity" and p != "unity-obb":
        return None, rel
    if p == "www":
        return "aset", "assets/www/" + (rel[4:] if low.startswith("www/") else rel)
    if p == "renpy":
        if not low.startswith("game/"):
            return None, rel
        return "aset", "assets/x-game/" + "/".join("x-" + x for x in rel.split("/")[1:])
    if p == "gm":
        return "aset", "assets/" + ("game.droid" if low == "data.win" else rel)
    if p.startswith("unreal"):
        return ("png" if p.endswith("png") else "obb"), rel
    if p.startswith("unity"):
        if rel.startswith("lib/"):
            return "pustaka", rel
        if p == "unity-obb" and re.search(r"/(level[1-9]|resources\.assets|sharedassets)", rel):
            return ("obb2" if ks.get("obb2") and re.search(r"/level2", rel) else "obb"), rel
        return "aset", rel
    if p in ("godot-obb", "rgss-obb"):
        return "obb", rel
    return "aset", "assets/" + rel


def bungkus(ks, g, tuj):
    """-> (path berkas APK, daftar wadah [(nama wadah, path zip sementara, jenis)], balik {(nama wadah, entri): rel})"""
    bagian = {"aset": [], "obb": [], "obb2": [], "png": [], "pustaka": []}
    balik = {}
    for rel, p in sorted(berkas(g).items()):
        b, n = letak(ks, rel)
        if b:
            bagian[b].append((n, p, B.metode(n)))
            balik[(b, n)] = rel
    if ks.get("jepang"):
        for n in ("assets/www/img/pictures/背景_夜.png", "assets/www/audio/bgm/港の歌.ogg", "assets/www/img/pictures/Été.png"):
            bagian["aset"].append((n, b"\x89PNG" + n.encode() * 20, 0))
    if ks["pola"] == "www" and any("/scenario/" in n for n, _, _ in bagian["aset"]):
        bagian["aset"].append(("assets/www/tyrano/tyrano.js", b"// tyrano\n", 8))
    if ks.get("mb"):
        f = os.path.join(tuj, "besar.bin")
        with open(f, "wb") as fh:
            for _ in range(ks["mb"]):
                fh.write(os.urandom(1 << 20))
        t = ("assets/www/movies/pembuka.webm", f, 0) if ks["pola"] == "www" else ("assets/bin/Data/sharedassets9.resource", f, 0)
        bagian["obb" if "obb" in ks["pola"] else "aset"].append(t)
    engine_so = {"godot": "libgodot_android.so", "unity": "libunity.so", "unreal": "libUE4.so", "renpy": "librenpython.so"}.get(ks["pola"].split("-")[0], "libmain.so")
    tt, bentuk, inti = ks.get("tanpa_tanda", False), ks.get("bentuk", "apk"), ks.get("inti", {})
    rs = 4096 if inti.get("ekstrak") else 16384
    wadah = []

    def zipkan(nama, entri, jenis="apk"):
        p = os.path.join(tuj, "bagian_" + re.sub(r"\W", "_", nama or "tunggal"))
        B.tulis_zip(p, entri, rs, tt)
        if jenis == "apk":
            r = __import__("subprocess").run(["apksigner", "sign", "--ks", KS, "--ks-pass", "pass:kuncilain", "--v1-signing-enabled", "false", "--v2-signing-enabled", "true", p], capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError("tanda asal: " + r.stderr[-300:])
        wadah.append((nama, p, jenis))
        return p
    nobb = f"Android/obb/{B.PAKET}/main.7.{B.PAKET}.obb"
    aset = bagian["aset"]
    if bagian["png"]:
        p = os.path.join(tuj, "obb_dalam")
        B.tulis_zip(p, bagian["png"], rs)
        aset = aset + [("assets/main.obb.png", p, 0), ("assets/UE4CommandLine.txt", b"../../../Kota/Kota.uproject", 8)]
    if ks["pola"] == "godot-obb":                            # ekspansi APK Godot: OBB-nya berkas PCK mentah, bukan zip
        n, p, _ = next(x for x in bagian["obb"] if x[0].endswith(".pck"))
        wadah.append((nobb, p, "pck"))
    elif bagian["obb"]:
        p = zipkan(nobb, bagian["obb"], "obb")
        if bagian["obb2"] or ks.get("obb2") and ks["pola"].startswith("unreal"):
            p2 = zipkan(nobb.replace("main.", "patch."), bagian["obb2"] or [("Kota/Content/Movies/tambahan.mp4", b"film" * 500, 0)], "obb")
        if ks["pola"] == "unity-obb":
            tanda = [B.md5_unity(p)] + ([B.md5_unity(p2)] if bagian["obb2"] else [])
            x = '<?xml version="1.0" encoding="utf-8"?>\n<settings>\n    <integer name="splash_mode">0</integer>\n    <bool name="useObb">True</bool>\n' + "".join(f'    <bool name="{t}">True</bool>\n' for t in tanda) + "</settings>\n"
            aset = aset + [("assets/bin/Data/settings.xml", x.encode(), 8)]
    pust = bagian["pustaka"]
    if bentuk in ("apk", "xapk"):
        zipkan({"apk": "", "xapk": f"{B.PAKET}.apk"}[bentuk], B.inti_apk(engine_so, **inti) + pust + aset)
    else:
        n = {"apks": ("base.apk", "split_config.arm64_v8a.apk", "split_config.xhdpi.apk"), "apkm": ("base.apk", "split_config.arm64_v8a.apk", "split_config.xhdpi.apk"),
             "bundletool": ("splits/base-master.apk", "splits/base-arm64_v8a.apk", "splits/base-xhdpi.apk"), "assetpack": ("base.apk", "split_config.arm64_v8a.apk", "split_paket_aset.apk")}[bentuk]
        so = [e for e in B.inti_apk(engine_so, split="config.arm64_v8a", **inti) if e[0] != "resources.arsc"] + pust
        dasar = B.inti_apk(None, wajib_split=True, **inti)
        gbr = B.inti_apk(None, split="config.xhdpi" if bentuk != "assetpack" else "paket_aset", **inti)
        if bentuk == "assetpack":
            kunci = [a for a in aset if re.search(r"(index\.html|globalgamemanagers|settings\.xml|\.js|\.dll)$", a[0])]
            zipkan(n[0], dasar + kunci)
            zipkan(n[1], so)
            zipkan(n[2], [e for e in gbr if e[0] != "resources.arsc"] + [a for a in aset if a not in kunci])
        else:
            zipkan(n[0], dasar + aset)
            zipkan(n[1], so)
            zipkan(n[2], gbr + [("res/drawable-xhdpi/latar.png", b"\x89PNG" + bytes(90), 0)])
            if bentuk == "bundletool":                       # APK utuh untuk Android lama: isi aset sama dengan base
                zipkan("standalones/standalone-arm64_v8a_xhdpi.apk", B.inti_apk(engine_so, **dict(inti, min_sdk=21)) + pust + aset)
    if bentuk == "apk":
        akhir = os.path.join(tuj, "Kota.apk")
        shutil.copy(wadah[-1][1], akhir)
    else:
        akhir = os.path.join(tuj, "Kota." + {"bundletool": "apks", "assetpack": "apks"}.get(bentuk, bentuk))
        with zipfile.ZipFile(akhir, "w") as z:
            for n, p, j in wadah:
                z.write(p, n, zipfile.ZIP_DEFLATED if bentuk == "apkm" else 0)
            if bentuk == "xapk":
                z.writestr("manifest.json", json.dumps({"xapk_version": 2, "package_name": B.PAKET, "name": "Kota", "version_code": "7", "min_sdk_version": "23",
                                                        "split_apks": [{"file": n, "id": "base"} for n, _, j in wadah if j == "apk"],
                                                        "expansions": [{"file": n, "install_location": "EXTERNAL_STORAGE", "install_path": n} for n, _, j in wadah if j != "apk"],
                                                        "total_size": sum(os.path.getsize(p) for _, p, _ in wadah)}))
                z.writestr("icon.png", b"\x89PNG")
            if bentuk in ("bundletool",):
                z.writestr("toc.pb", b"\x0a\x04sim1")
            if bentuk == "apkm":
                z.writestr("info.json", '{"app_name":"Kota"}')
    return akhir, wadah, balik


# ---------------------------------------------------------------- hasil kemas -> dibuka lagi
def buka_hasil(P, stem, tuj):
    """Cari semua yang harus dipasang pemain: {nama dasar: path zip} dari .apk/.apks/.xapk hasil + folder OBB."""
    out, d = {}, P.DIR_APK_HASIL
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        p = os.path.join(d, f)
        if f.lower().endswith(".apk"):
            out["(utama)"] = p
        elif f.lower().endswith((".apks", ".xapk")):
            with zipfile.ZipFile(p) as z:
                for n in z.namelist():
                    if n.lower().endswith((".apk", ".obb")):
                        q = os.path.join(tuj, "hasil_" + re.sub(r"\W", "_", n))
                        with z.open(n) as a, open(q, "wb") as b:
                            shutil.copyfileobj(a, b, 1 << 20)
                        out[n] = q
        elif os.path.isdir(p):
            for rel, q in berkas(p).items():
                if rel.lower().endswith(".obb"):
                    out[rel] = q
    return out


def asar_urai(p):
    """Pembaca .asar sendiri -> {nama: (catatan, isi|None)}"""
    import struct
    b = open(p, "rb").read()
    n = struct.unpack_from("<I", b, 12)[0]
    dasar, out = 8 + struct.unpack_from("<I", b, 4)[0], {}

    def jalan(o, rel):
        for k, v in o["files"].items():
            if "files" in v:
                jalan(v, rel + k + "/")
            else:
                a = dasar + int(v.get("offset", 0))
                out[rel + k] = (v, None if "link" in v or v.get("unpacked") else b[a:a + v["size"]])
    jalan(json.loads(b[16:16 + n]), "")
    return out


def zip_urai(p):
    with zipfile.ZipFile(p) as z:
        return {m.filename: ({}, z.read(m)) for m in z.infolist() if not m.is_dir()}


def perkaya(p, isi):
    """Paket PC ditambah hal yang ada di game nyata: media biner, modul di luar arsip, tautan, catatan integritas."""
    import hashlib
    import struct
    if not p.endswith(".asar"):
        with zipfile.ZipFile(p, "a", zipfile.ZIP_DEFLATED) as z:
            z.writestr("img/pictures/背景.png", b"\x89PNG" + os.urandom(3000), zipfile.ZIP_STORED)
            z.writestr("audio/bgm/tema.ogg", b"OggS" + os.urandom(3000))
            z.writestr("kosong.txt", b"")
        return
    u, pohon, badan = asar_urai(p), {"files": {}}, bytearray()
    tambah = {"img/pictures/背景.png": b"\x89PNG" + os.urandom(3000), "bin/alat.sh": b"#!/bin/sh\n", "kosong.txt": b""}
    for k, b in [(k, v[1]) for k, v in u.items()] + list(tambah.items()):
        cur = pohon
        for y in k.split("/")[:-1]:
            cur = cur["files"].setdefault(y, {"files": {}})
        e = cur["files"][k.split("/")[-1]] = {"size": len(b), "offset": str(len(badan))}
        if k.endswith(".sh"):
            e["executable"] = True
        if isi == "integritas":
            h = hashlib.sha256(b).hexdigest()
            e["integrity"] = {"algorithm": "SHA256", "hash": h, "blockSize": 4194304, "blocks": [h]}
        badan += b
    pohon["files"]["node_modules"] = {"files": {"greenworks": {"files": {"lib.node": {"size": 900, "unpacked": True}}, "unpacked": True}, "tautan": {"link": "bin/alat.sh"}}}
    q = os.path.join(p + ".unpacked", "node_modules", "greenworks", "lib.node")
    os.makedirs(os.path.dirname(q), exist_ok=True)
    open(q, "wb").write(bytes(900))
    j = json.dumps(pohon).encode()
    pad = -len(j) % 4
    open(p, "wb").write(struct.pack("<IIII", 4, 8 + len(j) + pad, 4 + len(j) + pad, len(j)) + j + bytes(pad) + bytes(badan))


def jalankan_paket(ks, h, kerja, log):
    import hashlib
    root = os.path.join(kerja, "app")
    g = os.path.join(root, "Kota")
    os.makedirs(root)
    b = GAME[(ks["engine"], ks["game"])](g)
    if b is None:
        return dict(h, dilewati=True)
    paket = max((p for p in berkas(g).values() if p.endswith((".asar", ".nw", ".exe"))), key=os.path.getsize)
    perkaya(paket, ks["isi"])
    urai = asar_urai if paket.endswith(".asar") else zip_urai
    awal = urai(paket)
    lain = {k: v for k, v in SE.potret(g).items() if not paket.endswith(k)}
    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(io.StringIO()):
        P = SE.siapkan_app(root)
        pr = P.siapkan_game(g)
        P.aksi_ekstrak(pr)
        data = P.muat_entries(pr) or {"entries": []}
        es = [e for e in data["entries"] if not e.get("dilewati")]
        semua = SE.rapat("\n".join(e["original"] for e in es))
        benar = list(dict.fromkeys(str(x) for x in b.get("benar", ())))
        kena = [t for t in benar if SE.rapat(t) in semua]
        h.update(benar=len(benar), kena=len(kena), luput=[t for t in benar if t not in kena][:20])
        peta = SE.isi_terjemahan(es, P.pola_engine(pr))
        P.simpan_teks(pr, data)
        t0 = time.time()
        P.aksi_inject(pr, None)
        h.update(jadi=True, t_kemas=round(time.time() - t0, 2))
    akhir = urai(paket)
    ubah = {os.path.relpath(d, pr.kemasan[2]).replace(os.sep, "/") for _, d, r in P.file_berubah(pr) if r.startswith("_paket")} \
        | {os.path.relpath(x, pr.kemasan[2]).replace(os.sep, "/") for x in pr.daftar_dibuat()}
    for k, (c, isi) in awal.items():
        if k not in akhir:
            h["masalah"].append(f"hilang dari paket: {k}" + (" (di luar arsip)" if c.get("unpacked") else " (tautan)" if "link" in c else ""))
            continue
        c2, isi2 = akhir[k]
        if isi2 != isi and k not in ubah:
            h["masalah"].append(f"berubah: {k}")
        if any(c.get(x) != c2.get(x) for x in ("executable", "unpacked", "link")):
            h["masalah"].append(f"catatan berubah: {k}")
        if "integrity" in c and (c2.get("integrity") or {}).get("hash") != hashlib.sha256(isi2).hexdigest():
            h["masalah"].append(f"integritas tidak ada/salah: {k}")
    for k in akhir:
        if k not in awal and k not in ubah:
            h["masalah"].append(f"entri asing: {k}")
    if any(SE.potret(g).get(k) != v for k, v in lain.items()):
        h["masalah"].append("berkas lain di folder game berubah")
    tl_benar = {k: v for k, v in peta.items() if any(SE.rapat(t) in SE.rapat(k) or SE.rapat(k) in SE.rapat(t) for t in benar)}
    if paket.endswith(".asar"):                               # pemeriksa teks tidak mengenal berkas di luar arsip dan tautan
        shutil.rmtree(paket + ".unpacked")
        shutil.rmtree(g)
        for k, (c, isi) in akhir.items():
            if isi is not None and k in awal and (k not in ("img/pictures/背景.png", "bin/alat.sh", "kosong.txt")) or k in ubah:
                os.makedirs(os.path.dirname(os.path.join(g, "isi", k)) or g, exist_ok=True)
                open(os.path.join(g, "isi", k), "wb").write(isi)
        import bangun_lain as BL
        BL.kemas_asar()(g + "/isi")
        paket = g
    r = b["periksa"](g, peta, set(tl_benar))
    h.update(tl=r["tl"], masuk=r["masuk"], belum=(r.get("belum") or [])[:8])
    h["masalah"] += ["game: " + str(x)[:200] for x in r["rusak"] if not re.search(r"背景|tema\.ogg|kosong\.txt", str(x))][:6]
    return h


def jalankan(i):
    import resource
    import tracemalloc
    ks = KASUS[i]
    kerja = os.path.join(R, re.sub(r"[^A-Za-z0-9]+", "_", f"{ks['grup']}_{ks['id']}"))
    shutil.rmtree(kerja, ignore_errors=True)
    os.makedirs(os.path.join(kerja, "asal"))
    h = {k: ks[k] for k in ("engine", "grup", "id")}
    h["masalah"] = []
    log = io.StringIO()
    try:
        if ks["pola"] == "paket":
            sys.modules.update(MODUL.get(ks["engine"], {}))
            return jalankan_paket(ks, h, kerja, log)
        g = os.path.join(kerja, "asal", "Game")
        sys.modules.update(MODUL.get(ks["engine"], {}))
        b = GAME[(ks["engine"], ks["game"])](g)
        if b is None:
            return dict(h, dilewati=True)
        if ks.get("besar"):
            gemukkan(g)
        if ks.get("arsip"):
            RUANG_RGSS["rgss_arsip"](g, ks["arsip"])
        cerita = []
        if "--alur" in sys.argv:
            from sim_apk import ai_tiruan
            cerita = ai_tiruan.panjangkan(g)
        apk, wadah, balik = bungkus(ks, g, os.path.join(kerja, "asal"))
        root = os.path.join(kerja, "app")
        os.makedirs(root)
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(io.StringIO()):
            P = SE.siapkan_app(root)
            P.SET.update(verifikasi_pasca_kompilasi=True)
            os.environ["OCT_PEMBUNGKUS"] = TEMPLAT
            apk2 = os.path.join(root, os.path.basename(apk))
            shutil.move(apk, apk2)
            m0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            cek = P.apk_cek(apk2)
            h["cek"] = [cek["engine"], cek["status"]] + cek["alasan"]
            folder = P.folder_untuk_apk(apk2)
            t0 = time.time()
            P.apk_bongkar(apk2, folder)
            h["t_bongkar"] = round(time.time() - t0, 2)
            pr = P.siapkan_game(folder)
            if "--alur" in sys.argv:
                h["alur"] = ai_tiruan.jalankan_semua(P, root, folder)
                pr = P.siapkan_game(folder)
            else:
                P.aksi_ekstrak(pr)
            data = P.muat_entries(pr) or {"entries": []}
            es = [e for e in data["entries"] if not e.get("dilewati")]
            semua = SE.rapat("\n".join(e["original"] for e in es))
            benar = list(dict.fromkeys(str(x) for x in list(b.get("benar", ())) + cerita))
            kena = [t for t in benar if SE.rapat(t) in semua]
            h.update(benar=len(benar), kena=len(kena), luput=[t for t in benar if t not in kena][:20])
            if "--alur" in sys.argv:
                peta = {}
                for e in es:
                    if e.get("translation"):
                        peta.setdefault(e["original"], set()).add(e["translation"])
                teliti = "--teliti" in sys.argv                     # mode Seimbang hanya membaca baris curiga; di luar dialog memang tidak dicek
                salah = [f"{e.get('kind')} {e.get('sumber')} {e['original'][:40]!r} -> {e['translation'][:40]!r} {sorted(k for k in e if k.startswith(('cek', 'belum', 'tanda', 'lama')))}" for e in es
                         if ai_tiruan.SALAH in (e.get("translation") or "") and teliti and e.get("kind") in ("dialog", "pilihan") and len(es) > 30]
                kecil = sum(1 for e in es if P.baris_dicek(e)) < 30   # aplikasi melewati Cek kualitas di game yang dialognya sangat sedikit
                for t in [e["original"] for e in es if e.get("tanda") == "kunci"]:      # judul game: dikunci aplikasi, tetap asli
                    peta.pop(t, None)
                kosong = [e["original"] for e in es if e.get("kind") in ("dialog", "pilihan") and not e.get("translation")]
                h["masalah"] += [f"alur: {x}" for x in ([h["alur"]["galat"]] if h["alur"].get("galat") else [])]
                h["masalah"] += [f"terjemahan salah lolos ke game: {x}" for x in salah[:3]] + [f"belum diterjemahkan: {x[:60]}" for x in kosong[:3]]
                h["masalah"] += [f"tahap {x.get('nama')}: {x.get('st')} {x.get('ket', '')}" for x in (h["alur"].get("alur") or {}).get("tahap", []) if x.get("st") != "ok" and not (kecil and x["kunci"] == "cek")]
                h["jadi"] = bool((P.baca_alur(pr).get("apk") or {}).get("st") == "ok")
                t0 = time.time()
            else:
                peta = SE.isi_terjemahan(es, P.pola_engine(pr))
                P.simpan_teks(pr, data)
                P.aksi_inject(pr, None)
                if ks["grup"] == "besar":
                    tracemalloc.start()
                t0 = time.time()
                h["jadi"] = bool(P.aksi_kemas_apk(pr))
            h["t_kemas"] = round(time.time() - t0, 2)
            h["mb_kemas"] = round(tracemalloc.get_traced_memory()[1] / 1048576) if ks["grup"] == "besar" else "-"
            h["mb"] = round((resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - m0) / 1024)
        if cek["status"] == "tidak":
            h["masalah"].append("halaman cek menolak APK ini")
        if not h["jadi"]:
            h["masalah"].append("APK tidak jadi")
        out = buka_hasil(P, "Kota", os.path.join(kerja, "asal"))
        ubah = {r for _, d, r in P.file_berubah(pr)} | {os.path.relpath(x, pr.folder).replace(os.sep, "/") for x in pr.daftar_dibuat()}
        info = json.load(open(os.path.join(folder, P.APK_INFO), encoding="utf-8"))
        boleh_nm = {}
        for rel in ubah:
            if rel in info["peta"]:
                boleh_nm.setdefault(info["peta"][rel][1], 1)
        sidik = set()
        isi_baru = {}
        for n, p, j in wadah:
            cari = [k for k in out if os.path.basename(k) == os.path.basename(n)] if n else ["(utama)"] if "(utama)" in out else []
            if n.startswith("standalones/"):                   # APK utuh dan pecahannya tidak boleh dipasang bersamaan
                if cari:
                    h["masalah"].append("standalone ikut bersama splits: pemasang akan menolak")
                continue
            if not cari and j == "apk" and sum(1 for w in wadah if w[2] == "apk") == 1 and "(utama)" in out:
                cari = ["(utama)"]
            if not cari:
                h["masalah"].append(f"bagian tidak ikut di hasil: {n}")
                continue
            q = out[cari[0]]
            if j == "pck":
                shutil.copy(q, os.path.join(kerja, "obb.pck"))
                continue

            def boleh(t):
                d = t.rsplit("/", 1)[-1].lower()
                return t in boleh_nm or d in ("ocg_gamepad.js", "ocg_menu.js", "ocg_lancar.js", "ngerti_pad.gd", "oct_font.js") or re.search(r"(^|/)(x-)?(tl_indonesia_loader|ngerti_menu)\.rpyc?$", t) is not None \
                    or d in ("game.rgss3a", "game.rgss2a", "game.rgssad") or t in ("AndroidManifest.xml", "assets/main.obb.png") or bool(re.fullmatch(r"classes\d+\.dex", t)) or d in ("index.html", "project.binary", "settings.xml", "assets.sparsepck") \
                    or "_OCT_P." in t or t.startswith("assets/") and re.sub(r"(^|/)x-", r"\1", t[7:]) in ubah or t in ubah
            h["masalah"] += B.periksa_wadah(p, q, boleh, j == "apk", os.path.basename(n) or "apk")
            if j == "apk":
                s, pesan = B.tanda_sah(q, 24)
                sidik.add(s)
                if not s:
                    h["masalah"].append(f"tanda tangan ditolak {os.path.basename(n)}: {pesan[-160:]}")
                if not B.rata(q):
                    h["masalah"].append(f"zipalign menolak {os.path.basename(n)}")
            with zipfile.ZipFile(q) as z:
                for m in z.infolist():
                    isi_baru[(n, j, m.filename)] = (q, m.filename)
        if len(sidik) > 1:
            h["masalah"].append("sertifikat antar bagian berbeda")
        if ks["pola"] == "unity-obb":
            x = b"".join(zipfile.ZipFile(q).read(f) for (n, j, f), (q, _) in isi_baru.items() if f.endswith("Data/settings.xml")).decode()
            for n, p, j in wadah:
                if j == "obb":
                    q = next((v for k, v in out.items() if os.path.basename(k) == os.path.basename(n)), None)
                    if q and B.md5_unity(q) not in x:
                        h["masalah"].append(f"tanda OBB di settings.xml tidak cocok: {os.path.basename(n)} (Unity tidak akan memuatnya)")
        # ---- game disusun lagi dari hasil lalu diperiksa pembaca lain (Godot: dijalankan Godot asli)
        os.rename(g, g + "_asli")
        for rel, p in berkas(g + "_asli").items():
            if letak(ks, rel)[0] is None or letak(ks, rel)[0] == "pustaka":
                os.makedirs(os.path.dirname(os.path.join(g, rel)), exist_ok=True)
                shutil.copy(p, os.path.join(g, rel))
        beda = {}
        if os.path.exists(os.path.join(kerja, "obb.pck")):
            shutil.copy(os.path.join(kerja, "obb.pck"), os.path.join(g, "Kota.pck"))

        def taruh(rel, data):
            if rel in beda and beda[rel] != data:
                h["masalah"].append(f"isi berbeda antar bagian: {rel}")
            beda.setdefault(rel, data)
            t = os.path.join(g, *rel.split("/"))
            if not os.path.exists(t):
                os.makedirs(os.path.dirname(t), exist_ok=True)
                open(t, "wb").write(data)
        for (n, j, f), (q, _) in isi_baru.items():
            z = zipfile.ZipFile(q)
            if z.getinfo(f).file_size > 100 << 20:
                continue
            if f == "assets/main.obb.png":
                with zipfile.ZipFile(io.BytesIO(z.read(f))) as z2:
                    for m in z2.infolist():
                        if m.compress_type and m.filename.endswith((".pak", ".ucas", ".utoc")):
                            h["masalah"].append(f"paket di obb.png dikompres: {m.filename}")
                        taruh(m.filename, z2.read(m))
                continue
            for bg in ("aset", "obb", "obb2"):
                if (bg, f) in balik:
                    taruh(balik[(bg, f)], z.read(f))
                    break
            else:
                if j == "obb":
                    taruh(f, z.read(f))
                elif f.startswith("assets/"):
                    r = f[7:]
                    if ks["pola"] == "www" and r.startswith("www/"):
                        r = ("www/" if any(v.startswith("www/") for v in balik.values()) else "") + r[4:]
                    elif ks["pola"] == "renpy":
                        r = re.sub(r"(^|/)x-", r"\1", r)
                    elif ks["pola"].startswith("unity"):
                        r = f
                    taruh(r, z.read(f))
        if ks["engine"] == "RGSS" and RUANG_RGSS["buka"](g):
            h["masalah"].append("terjemahan ditaruh lepas di samping arsip lama: pemutar membaca arsip lebih dulu, jadi terjemahannya tidak tampil")
        tl_benar = {k: v for k, v in peta.items() if any(SE.rapat(t) in SE.rapat(k) or SE.rapat(k) in SE.rapat(t) for t in benar if t not in cerita)}
        r = b["periksa"](g, peta, set(tl_benar))
        if cerita:                                            # cerita tambahan tidak dikenal pemeriksa game: dicek langsung di berkasnya
            isi = "".join(open(p, "rb").read().decode("utf-8", "ignore") for p in berkas(g).values() if p.endswith((".json", ".ks")))
            sisa = [t for t in cerita if t in isi]
            h["masalah"] += [f"cerita belum masuk {len(sisa)}/{len(cerita)}: {sisa[0]}"] if sisa else []
            r["rusak"] = [x for x in r["rusak"] if not str(x).startswith("muncul ") or "#" not in str(x) and not re.search(r"cerita_sim|CommonEvents|\.ks/\d", str(x))]
        h.update(tl=r["tl"], masuk=r["masuk"], belum=(r.get("belum") or [])[:8])
        rusak = [x for x in r["rusak"] if not re.search(r"(berubah: (project\.binary|index\.html)|(berubah|muncul) [\w/]*index\.html|ngerti_pad|ocg_|muncul .*(ocg_|ngerti|tyrano/tyrano)|daftar berkas berubah)", str(x))]
        if ks["engine"] == "RGSS":
            rusak = [x for x in rusak if not re.search(r"(berubah: |muncul )[\w./]*dibongkar", str(x))]
        h["masalah"] += ["game: " + str(x)[:200] for x in rusak[:6]]
    except Exception as ex:
        h["galat"] = " | ".join(x.strip() for x in traceback.format_exc().split("\n")[-6:] if "^^" not in x)[-400:]
        h["masalah"].append("galat: " + repr(ex)[:120])
    if "--log" in sys.argv:
        h["log"] = log.getvalue()[-6000:]
    if "--simpan" not in sys.argv:
        shutil.rmtree(kerja, ignore_errors=True)
    return h


def lulus(h):
    return bool(h.get("jadi")) and not h["masalah"] and h.get("masuk") == h.get("tl") and h.get("tl")


if __name__ == "__main__":
    os.makedirs(R, exist_ok=True)
    if not shutil.which("apksigner") or not shutil.which("zipalign"):
        sys.exit("apksigner / zipalign tidak ada: simulasi ini dilewati.")
    KS, TEMPLAT = os.path.join(R, "asal.ks"), os.path.join(R, "pembungkus.apk")
    if not os.path.exists(KS):
        __import__("subprocess").run(["keytool", "-genkeypair", "-keystore", KS, "-alias", "asal", "-keyalg", "RSA", "-keysize", "2048", "-validity", "9000", "-storepass", "kuncilain",
                                      "-keypass", "kuncilain", "-dname", "CN=Pembuat Game"], capture_output=True, check=True)
    B.tulis_zip(TEMPLAT, [("AndroidManifest.xml", B.axml("com.oneclick.gamepembungkus"), 8), ("classes.dex", b"dex\n035\0Lcom/oneclick/pembungkus/Pencatat;", 8)])
    GAME = muat_game()
    daftar_kasus()
    GAME = {(k["engine"], k["id"]): k["buat"] for k in SE.KASUS}
    pilih = [i for i, k in enumerate(KASUS) if (k["grup"] == GRUP or GRUP == "semua" and k["grup"] != "besar") and (not opsi("--hanya") or re.search(opsi("--hanya"), k["id"]))]
    with mp.get_context("fork").Pool(int(opsi("--pekerja", 4)), maxtasksperchild=1) as pool:
        hasil = [h for h in pool.imap(jalankan, pilih, chunksize=1)]
    for h in hasil:
        if h.get("dilewati"):
            print(f"-- {h['id']} dilewati (alat pembuat game tidak terpasang)")
            continue
        print(f"{'OK' if lulus(h) else 'XX'} {h['grup']:<8}{h['id']:<28} teks {h.get('kena')}/{h.get('benar')} masuk {h.get('masuk')}/{h.get('tl')} masalah={len(h['masalah'])} bongkar {h.get('t_bongkar')}s kemas {h.get('t_kemas')}s {h.get('mb_kemas')}MB")
        if "--rinci" in sys.argv:
            for k in ("cek", "luput", "belum", "galat", "log"):
                if h.get(k) and not (k == "cek" and lulus(h)):
                    print(f"      {k}: {h[k] if isinstance(h[k], str) else json.dumps(h[k], ensure_ascii=False)[:500]}")
            for m in h["masalah"][:8]:
                print("      ! " + m[:260])
    for gr in ("latih", "sisihan", "akhir", "besar"):
        hs = [h for h in hasil if h["grup"] == gr and not h.get("dilewati")]
        if hs:
            j = lambda k: sum(h.get(k) or 0 for h in hs)
            print(f"== {gr}: paket lulus semua cek {sum(map(bool, map(lulus, hs)))}/{len(hs)} | APK jadi {sum(bool(h.get('jadi')) for h in hs)} | teks {j('kena')}/{j('benar')} masuk {j('masuk')}/{j('tl')} | masalah {sum(len(h['masalah']) for h in hs)}")
    if opsi("--json"):
        json.dump(hasil, open(opsi("--json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
