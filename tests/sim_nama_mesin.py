"""Simulasi penuh nama pembicara di baris pertama: file game dibuat, diambil teksnya, diterjemahkan AI tiruan yang suka menyambung
atau membuang nama, dimasukkan ke game, lalu teks hasilnya dibaca ulang dari file game.
Pakai: python tests/sim_nama_mesin.py <folder_kerja> [engine ...]"""
import contextlib, io, json, os, re, shutil, struct, sys
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()
P.SET.update({"analisis_awal": "mati", "cek_kualitas": "mati", "pengecek_awal": False, "bahasa_sumber": "Inggris", "saring_bahasa": False})
ANU = "Cuacanya cerah sekali, jadi ayo kita pergi ke pasar nomor %d sebelum hujan turun lagi lalu makan siang bersama di tepi danau."
N = 48


def baris_dialog(nama):
    """N dialog: (nama berkode, kalimat 1, kalimat 2)."""
    return [(nama[k % len(nama)], f"We should all go to the market number {k}", "before the rain starts again this afternoon.") for k in range(N)]


def w(g, rel, isi):
    f = os.path.join(g, rel); os.makedirs(os.path.dirname(f), exist_ok=True)
    open(f, "wb").write(isi if isinstance(isi, bytes) else isi.encode("utf-8"))


def mv(g, dlg):
    w(g, "Game.exe", b"MZ"); w(g, "www/js/rpg_core.js", "//")
    w(g, "www/data/System.json", json.dumps({"gameTitle": "Uji", "terms": {"basic": [], "commands": [], "params": [], "messages": {}}}))
    for f in ("Items", "Weapons", "Armors", "Enemies", "States", "Classes", "Skills", "Troops", "MapInfos", "Animations", "Tilesets", "Actors"):
        w(g, f"www/data/{f}.json", "[null]")
    lst = []
    for d in dlg:
        lst += [{"code": 101, "indent": 0, "parameters": ["", 0, 0, 2]}] + [{"code": 401, "indent": 0, "parameters": [b]} for b in d]
    w(g, "www/data/CommonEvents.json", json.dumps([None, {"id": 1, "name": "a", "list": lst + [{"code": 0, "indent": 0, "parameters": []}]}]))


def ace(g, dlg):
    shutil.copytree(os.path.join(D, "data", "rgss", "vxa"), os.path.join(g, "Data"))
    w(g, "Game.ini", "[Game]\nLibrary=System\\RGSS301.dll\nScripts=Data\\Scripts.rvdata2\n")
    f = os.path.join(g, "Data", "Map001.rvdata2"); m = P.rgss_muat(f)
    lst = next(iter(m.ivar["@events"].values())).ivar["@pages"][0].ivar["@list"]
    a, b, z = [next(c for c in lst if c.ivar["@code"] == kode) for kode in (101, 401, 0)]
    import copy
    def teks(c, t):
        c = copy.deepcopy(c); s = c.ivar["@parameters"][0]; s.b = t.encode("utf-8"); return c
    baru = [x for d in dlg for x in [copy.deepcopy(a)] + [teks(b, t) for t in d]]
    lst[:] = baru + [z]
    P.rgss_tulis(f, m)


def rm2k(g, dlg):
    B = P._ber_tulis
    st = lambda c, tutup=True: P.rm2k_struct_tulis({"c": [[i, d] for i, d in c], "tutup": tutup})
    arr = lambda items: B(len(items)) + b"".join(B(i) + st(c) for i, c in items)
    cmd = P.rm2k_tulis_isi({"cmd": [[10110 if not i else 20110, 0, t.encode("cp932"), []] for d in dlg for i, t in enumerate(d)], "ekor": b"\0\0\0\0"})
    hal = st([(0x15, b"chara1"), (0x33, B(len(cmd))), (0x34, cmd)])
    w(g, "Map0001.lmu", B(10) + b"LcfMapUnit" + st([(0x01, B(1)), (0x02, B(20)), (0x51, arr([(1, [(0x01, b"EV0001"), (0x05, B(1) + B(1) + hal)])])), (0x5B, B(3))]))
    w(g, "RPG_RT.ldb", B(11) + b"LcfDataBase" + st([(0x0B, arr([(1, [(0x01, b"Hero")])])), (0x16, st([(0x0B, b"system1")]))], False))
    w(g, "RPG_RT.lmt", B(10) + b"LcfMapTree" + b"\0"); w(g, "RPG_RT.ini", "[RPG_RT]\nGameTitle=Tes\n")


def wolf(g, dlg):
    ws = lambda t: struct.pack("<i", len(t.encode("cp932")) + 1) + t.encode("cp932") + b"\0"
    wi = lambda *v: struct.pack("<" + "i" * len(v), *v)
    wcmd = lambda cid, strs=(): bytes([1]) + wi(cid) + bytes([0, len(strs)]) + b"".join(map(ws, strs)) + b"\x00"
    cmds = [wcmd(101, ["@1\r\n" + "\r\n".join(d)]) for d in dlg] + [wcmd(0)]
    hal = wi(0) + ws("chara.png") + bytes(47) + wi(1) + b"\x05\x00\x01\x00" + wi(len(cmds)) + b"".join(cmds) + b"\x03\x00\x00\x00" + bytes(3) + b"\x7a"
    ev = b"\x6f\x39\x30\x00\x00" + wi(0) + ws("EV0") + wi(1, 2) + wi(1) + bytes(4) + b"\x79" + hal + b"\x70"
    w(g, "Data/MapData/Map001.mps", bytes(10) + b"WOLFM\0" + bytes(4) + wi(0x64) + b"\x65" + ws("none") + wi(0, 2, 2, 1) + bytes(48) + ev + b"\x66")
    w(g, "Data/BasicData/Game.dat", b"\0" * 8); w(g, "Game.exe", b"MZ")


def nscripter(g, dlg):
    # halaman teks beberapa baris; '\' = tunggu klik + ganti halaman
    w(g, "0.txt", ("*define\r\ngame\r\n*start\r\n" + "".join("\r\n".join("`" + b for b in d) + "\\\r\n" for d in dlg) + "end\r\n").encode("cp932")); w(g, "arc.nsa", b"\0" * 6)


def kag(g, dlg, folder="scenario"):
    w(g, folder + "/first.ks", ("\ufeff*start\r\n" + "".join("[r]\r\n".join(d) + "[p][cm]\r\n" for d in dlg)).encode("utf-16-le"))
    w(g, "startup.tjs", "//")


def tyrano(g, dlg):
    w(g, "index.html", "<html></html>"); w(g, "tyrano/tyrano.js", "//"); w(g, "data/system/Config.tjs", ";")
    w(g, "data/scenario/first.ks", "*start\n" + "".join("[r]\n".join(d) + "[p]\n" for d in dlg))


def renpy(g, dlg):
    w(g, "renpy/__init__.py", ""); w(g, "Game.exe", b"MZ")
    w(g, "game/script.rpy", "label start:\n" + "".join('    "' + "\\n".join(d) + '"\n' for d in dlg) + "    return\n")


KASUS = {
    "MV": (mv, ["\\F[m1_c]\\n[2]", "\\n[1]", "\\c[2]Robert\\c[0]", "【Shopkeeper】"]),
    "RGSS": (ace, ["\\af[1]Mashiro", "\\n[1]", "\\c[2]Robert\\c[0]", "【Shopkeeper】"]),
    "RM2K": (rm2k, ["\\s[3]Mashiro", "\\n[1]", "\\c[2]Robert\\c[0]", "Shopkeeper"]),
    "WOLF": (wolf, ["\\f[20]Mashiro\\f[18]", "\\cself[5]", "\\c[2]Robert\\c[0]", "【Shopkeeper】"]),
    "NSCRIPTER": (nscripter, ["#FF0000Mashiro#FFFFFF", "!s0Robert!sd", "Shopkeeper"]),
    "KIRIKIRI": (kag, ["[font color=0xff0000]Mashiro[resetfont]", "Robert", "【Shopkeeper】"]),
    "TYRANO": (tyrano, ["[font color=0xff0000]Mashiro[resetfont]", "Robert", "【Shopkeeper】"]),
    "RENPY": (renpy, ["{color=#f00}Mashiro{/color}", "Robert", "{b}Shopkeeper{/b}"]),
}
RE_NO = re.compile(r"number (\d+)")
TKN = re.compile(r"(?:\{\d+\})+")


def ai(p, sistem=None, **kw):
    """AI tiruan: nama dibiarkan / disambung ke kalimat / dibuang (kodenya tetap), bergantian."""
    if "TERJEMAHKAN:\n" not in p:
        return "-", "tiruan", "OK"
    out = []
    for b in p.split("TERJEMAHKAN:\n", 1)[1].splitlines():
        if "|" not in b:
            continue
        i, t = b.split("|", 1); no = RE_NO.search(t)
        if no:
            k = int(no.group(1)); awal = re.split(r"(?=We should)", t, maxsplit=1)[0]; kal = ANU % k
            br = re.search(r"<BR>", t[len(awal):]); ekor = re.search(r"afternoon\.(.*)$", t); ekor = ekor.group(1) if ekor else ""
            tok_dalam = TKN.findall(t[len(awal):len(t) - len(ekor)])
            if k % 3 == 1:
                awal = re.sub(r"<BR>$", " ", awal)
            elif k % 3 == 2 and re.search(r"[A-Za-z]", TKN.sub("", awal).replace("<BR>", "")):
                awal = re.sub(r"[^{}<>]*[A-Za-z】][^{}<>]*(?=\{|<BR>)", "", re.sub(r"【[^】]*】", "", awal), count=1) if "Robert" in awal else awal
            t = awal + kal + ("".join(tok_dalam)) + ekor
        out.append(i + "|" + t)
    return "\n".join(out), "tiruan", "OK"


def tampil(eng, teks):
    """Baris yang terlihat pemain (tanpa kode game)."""
    if eng in ("KIRIKIRI", "TYRANO"):
        teks = re.sub(r"\[[^\[\]]*\]", "", teks)
    teks = re.sub(r"\\[A-Za-z]+\[[^\]]*\]|#[0-9A-Fa-f]{6}|!s\d+|!sd|\{/?[a-z][^{}]*\}", lambda m: m.group(0) if re.fullmatch(r"\\n\[\d+\]|\\cself\[\d+\]", m.group(0)) else "", teks)
    b = [x.strip() for x in teks.split("\n") if x.strip()]
    return b[1:] if b and b[0].startswith("@") else b


P.panggil_ai = ai
ok = True
for eng, (buat, nama) in KASUS.items():
    if sys.argv[2:] and eng not in sys.argv[2:]:
        continue
    g = os.path.join(R, "Game" + eng); os.makedirs(g)
    dlg = baris_dialog(nama); buat(g, dlg)
    pr = P.siapkan_game(g); buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert P.aksi_ekstrak(pr) is not False, buf.getvalue()[-900:]
        n = sum(1 for e in P.muat_entries(pr)["entries"] if RE_NO.search(e["original"]))
        P.terjemah(pr)
        assert P.aksi_inject(pr) is not False, buf.getvalue()[-900:]
    assert pr.engine == eng and n == N, (eng, pr.engine, n, [e["original"] for e in P.muat_entries(pr)["entries"]][:4])
    # baca ulang dari file game hasil Inject, sebagai game baru
    g2 = os.path.join(R, "Hasil" + eng)
    if eng == "RENPY":
        hasil = [e["translation"] for e in P.muat_entries(pr)["entries"] if RE_NO.search(e["original"])]      # Ren'Py: kamus terjemahan, bukan naskahnya
    else:
        shutil.copytree(g, g2)
        pr2 = P.siapkan_game(g2)
        with contextlib.redirect_stdout(io.StringIO()):
            P.aksi_ekstrak(pr2)
        hasil = [e["original"] for e in P.muat_entries(pr2)["entries"] if e.get("kind") == "dialog"]
    hasil = [b for h in hasil for b in [tampil(eng, h)] if b and not P.JP.search(h)]      # dialog contoh bawaan (Jepang) bukan bagian simulasi
    nm = {tampil(eng, x)[0] for x in nama}
    salah = [b for b in hasil if b[0] not in nm or len(b) < 2 or b[1] in nm]
    isi = " ".join(x for b in hasil for x in b[1:])
    hilang = [k for k in range(N) if f"nomor {k} " not in isi.replace("  ", " ")]
    print(f"  {eng:10} {n} dialog -> {len(hasil)} kotak/halaman; nama menyatu/hilang/dobel: {len(salah)}; kalimat hilang: {len(hilang)}")
    if salah or hilang:
        ok = False; print("     contoh:", salah[:3], hilang[:5])
print("LULUS sim_nama_mesin" if ok else "GAGAL sim_nama_mesin"); sys.exit(0 if ok else 1)
