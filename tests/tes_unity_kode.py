"""Uji teks di kode Unity: (1) heap #US Assembly-CSharp*.dll (Mono): ekstrak, saringan, inject di tempat dan di blok
baru, verifikasi & pengembalian ke asli; (3) kata UI pendek di string literal IL2CPP.
Pakai: python tests/tes_unity_kode.py <folder_kerja>"""
import os, sys, struct, io, contextlib, shutil, json
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import penerjemah as P
from dll_dotnet_sintetis import buat_dll
P.muat_pengaturan()


def ok(n):
    print("  ok:", n)


# ---------- 1) Mono: heap #US ----------
g = os.path.join(R, "GameMono")
man = os.path.join(g, "Game_Data", "Managed")
os.makedirs(man)
metode = {"M0": ["Start Game", "OK", "playerName", "Cancel"], "M1": ["セーブしますか？", "Assets/Data/foo.png", "Start Game"],
          "M2": ["Hello there, traveler. Welcome!", "1F", "spr_0001", "UnityEngine.UI.Text", "{0}/{1}"],
          "M3": ["0123456789abcdef0123456789abcdef", "SELECT * FROM save", "v1.2.3", "m_Name", "Back to title"]}
open(os.path.join(man, "Assembly-CSharp.dll"), "wb").write(buat_dll(metode))
open(os.path.join(man, "Assembly-CSharp-firstpass.dll"), "wb").write(buat_dll({"F0": ["Press any key to start"]}))
open(os.path.join(man, "UnityEngine.UI.dll"), "wb").write(buat_dll({"U0": ["Should not be taken"]}))
assert P.baca_dotnet_us_heap(os.path.join(man, "Assembly-CSharp.dll"))[:2] == ["Start Game", "OK"]
pr = P.Proyek(g)
pr.engine, pr.root, pr.kemasan = "UNITY", g, None
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    es = P.mono_ekstrak(pr)
asli = sorted(e["original"] for e in es)
assert asli == sorted(["Start Game", "OK", "Cancel", "セーブしますか？", "Hello there, traveler. Welcome!", "Back to title",
                       "Press any key to start"]), asli
assert all(e["grup"] == P.MONO_GRUP and e["file"].endswith("::us") for e in es)
assert {P.bagian_untuk(e, "UNITY")[0] for e in es} == {"kode_mono.json"}
P.SET["unity_mono_kode"] = False
assert P.mono_ekstrak(pr) == []
P.SET["unity_mono_kode"] = True
ok("Mono: string UI di Assembly-CSharp*.dll diambil, kunci/jalur/GUID/SQL/versi/format dilewati, DLL lain tidak")

tl = {"Start Game": "Mulai Permainan Baru", "OK": "Ya", "Cancel": "Batal", "セーブしますか？": "Simpan sekarang?",
      "Hello there, traveler. Welcome!": "Halo, pengembara. Selamat datang!", "Press any key to start": "Tekan tombol"}
for e in es:
    e["translation"] = tl.get(e["original"], "")
lap = P.Laporan()
n = P.mono_inject(pr, es, lap)
assert n == 2 and not lap.dilewati and lap.dipakai == 6, (n, lap.dilewati, lap.dipakai)
dll = os.path.join(man, "Assembly-CSharp.dll")
baru = open(dll, "rb").read()
asli_b = open(pr._dest(dll), "rb").read()
assert asli_b == buat_dll(metode) and len(baru) > len(asli_b)
pe = P.DotNetPE(baru)
h = dict(P.us_heap_baca(pe.heap("#US")))
dipakai = {}
for o, n_ in pe.badan_method():
    for _, off in P.il_ldstr(baru, o, n_):
        dipakai.setdefault(h[off].rstrip(" "), 0)
        dipakai[h[off].rstrip(" ")] += 1
assert dipakai["Mulai Permainan Baru"] == 2 and "Start Game" not in dipakai, dipakai     # lebih panjang: blok baru
assert dipakai["Ya"] == 1 and dipakai["Batal"] == 1 and "Simpan sekarang?" in dipakai     # Ya & Batal di tempat, lainnya blok baru
assert dipakai["playerName"] == 1 and dipakai["Assets/Data/foo.png"] == 1                  # lainnya utuh
ok("Mono: inject di tempat (spasi pengisi) dan di blok baru (ldstr diarahkan ulang), firstpass ikut")

# mode blok baru dimatikan: yang lebih panjang dilewati dengan alasan, yang lain tetap masuk
P.SET["unity_mono_blok_baru"] = False
lap = P.Laporan()
P.mono_inject(pr, es, lap)
alasan = {f + "|" + p: a for f, p, a in lap.dilewati}
assert len(alasan) == 3 and all("lebih panjang" in a for a in alasan.values()), alasan
P.SET["unity_mono_blok_baru"] = True
# verifikasi gagal -> DLL dikembalikan ke asli dan dicatat
lama = P.dotnet_verifikasi
P.dotnet_verifikasi = lambda *a: [1]
lap = P.Laporan()
buf = io.StringIO()
try:
    with contextlib.redirect_stdout(buf):
        P.mono_inject(pr, es, lap)
finally:
    P.dotnet_verifikasi = lama
assert "[VERIFIKASI GAGAL]" in buf.getvalue() and open(dll, "rb").read() == asli_b
assert all("verifikasi DLL gagal" in a for _, _, a in lap.dilewati if _.startswith("Game_Data/Managed/Assembly-CSharp.dll"))
ok("Mono: blok baru bisa dimatikan; verifikasi gagal mengembalikan DLL ke asli dengan [VERIFIKASI GAGAL]")

# ---------- 3) kata UI pendek di string literal IL2CPP ----------
calon = ["OK", "playerName", "Assets/Data/foo", "Start Game", "セーブ", "1F", "spr_0001", "Cancel", "[Back]",
         "UnityEngine.Object", "m_TagString", "Settings", "SHOP", "Lorem"]
ambil = [t for t in calon if P.teks_kode_layak(t)]
assert ambil == ["OK", "Start Game", "セーブ", "Cancel", "[Back]", "Settings", "SHOP"], ambil
assert len(P.KATA_UI) >= 300
P.SET["unity_il2cpp_kata_pendek"] = False
assert [t for t in calon if P.teks_kode_layak(t)] == ["Start Game", "セーブ"]
P.SET["unity_il2cpp_kata_pendek"] = True
ok("IL2CPP: kata UI pendek (OK, Cancel, [Back]) diambil, string internal dilewati; bisa dimatikan")

# ---------- 2) UI Toolkit: UXML & USS ----------
g2 = os.path.join(R, "GameUITK")
sa = os.path.join(g2, "Game_Data", "StreamingAssets", "ui")
os.makedirs(sa)
uxml = ('<ui:UXML xmlns:ui="UnityEngine.UIElements">\n'
        '  <ui:Label name="judulLabel" class="judul" text="Welcome &amp; enjoy" />\n'
        '  <ui:Button name="btnMulai" text="Start Game" tooltip="Begin a new adventure" />\n'
        "  <ui:TextField label='Player name' placeholder-text=\"Type here\" />\n"
        '  <ui:Label text="playerName" style="color: red" />\n'
        '  <ui:Label text="セーブしました" />\n</ui:UXML>\n')
uss = ('.judul {\n  font-size: 20px;\n  -unity-font: resource("Fonts/Main");\n  color: #ffffff;\n}\n'
       '.hint::before {\n  content: "Press any key";\n  --unity-custom: "ignore me";\n}\n')
open(os.path.join(sa, "menu.uxml"), "w").write(uxml)
open(os.path.join(sa, "gaya.uss"), "w").write(uss)
pr2 = P.Proyek(g2)
pr2.engine, pr2.root, pr2.kemasan = "UNITY", g2, None
with contextlib.redirect_stdout(io.StringIO()):
    ui = P.uitk_ekstrak_lepas(pr2)
assert sorted(e["original"] for e in ui) == sorted(["Welcome & enjoy", "Start Game", "Begin a new adventure", "Player name",
                                                    "Type here", "セーブしました", "Press any key"]), [e["original"] for e in ui]
assert {P.bagian_untuk(e, "UNITY")[0] for e in ui} == {"tampilan_ui.json"}
assert next(e for e in ui if e["original"] == "Welcome & enjoy")["path"] == "uxml:Game_Data/StreamingAssets/ui/menu.uxml:2:0"
tl = {"Welcome & enjoy": 'Selamat datang & "nikmati" <3', "Start Game": "Mulai", "Player name": "Nama pemain",
      "Press any key": 'Tekan "tombol" apa saja'}
for e in ui:
    e["translation"] = tl.get(e["original"], "")
lap = P.Laporan()
assert P.uitk_inject_lepas(pr2, ui, lap) == 2 and lap.dipakai == 4 and not lap.dilewati, lap.dilewati
hasil = open(os.path.join(sa, "menu.uxml")).read()
assert 'text="Selamat datang &amp; &quot;nikmati&quot; &lt;3"' in hasil and "label='Nama pemain'" in hasil, hasil
assert 'name="btnMulai" text="Mulai"' in hasil and 'tooltip="Begin a new adventure"' in hasil
import xml.dom.minidom
xml.dom.minidom.parseString(hasil)                                       # tetap XML yang sah
assert 'content: "Tekan \\"tombol\\" apa saja";' in open(os.path.join(sa, "gaya.uss")).read()
# UXML di TextAsset & VisualTreeAsset (UXML yang sudah diimpor)
assert P.uitk_jenis(uxml) == "uxml" and P.uitk_jenis(uss) == "uss" and P.uitk_jenis('{"a": 1}') is None
vta = {"m_Name": "Menu", "m_VisualElementAssets": [{"m_Properties": ["name", "judul", "text", "Open the door"]},
                                                     {"m_Properties": ["text", "btn_ok", "tooltip", "Close window"]}]}
jenis, isi = P.unity_teks_mb(vta, "en")
assert jenis == "uxml" and [(j, t) for j, t, _, _ in isi] == [(["m_VisualElementAssets", 0, "m_Properties", 3], "Open the door"),
                                                             (["m_VisualElementAssets", 1, "m_Properties", 3], "Close window")]
P.SET["unity_ui_toolkit"] = False
assert P.uitk_ekstrak_lepas(pr2) == []
P.SET["unity_ui_toolkit"] = True
ok("UI Toolkit: atribut teks UXML & string USS diambil (nama/kelas/style/font tidak), inject ber-escape XML")

# ---------- 4) IL2CPP metadata v24/27/29/31 ----------
def meta_buat(versi, lits, ukuran_header):
    lain_a, lain_b = b"Assembly-CSharp\0UnityEngine\0" * 4, b"\x11\x22\x33\x44" * 16
    tbl, dat = b"", b""
    for t in lits:
        b = t.encode(); tbl += struct.pack("<II", len(b), len(dat)); dat += b
    o_a = ukuran_header
    o_tbl = o_a + len(lain_a)
    o_dat = o_tbl + len(tbl)
    o_b = o_dat + len(dat) + (-(o_dat + len(dat)) % 4)
    h = bytearray(ukuran_header)
    struct.pack_into("<IiIIII", h, 0, P.IL2CPP_MAGIC, versi, o_tbl, len(tbl), o_dat, len(dat))
    struct.pack_into("<II", h, 24, o_a, len(lain_a))                     # bagian lain (mis. string identifier)
    struct.pack_into("<II", h, ukuran_header - 8, o_b, len(lain_b))      # bagian lain di ujung header
    d = bytes(h) + lain_a + tbl + dat
    return d + b"\0" * (o_b - len(d)) + lain_b, o_b, lain_b


lits = ["OK", "playerName", "Assets/Data/foo", "Start Game", "セーブ", "1F", "spr_0001"]
for versi, uh in ((24, 0x110), (27, 0x108), (29, 0x100), (31, 0x108)):
    f = os.path.join(R, f"meta{versi}.dat")
    d, o_b, lain_b = meta_buat(versi, lits, uh)
    open(f, "wb").write(d)
    m = P.baca_metadata(f)
    assert m["versi"] == versi and [x["string"] for x in m["list_literal"]] == lits, m
    assert [x["string"] for x in m["list_literal"] if P.teks_kode_layak(x["string"])] == ["OK", "Start Game", "セーブ"]
    P.tulis_metadata(f, {0: "Ya", 3: "Mulai Permainan", 4: "Simpan"})
    m2 = P.baca_metadata(f)
    hasil = [x["string"] for x in m2["list_literal"]]
    assert hasil == ["Ya", "playerName", "Assets/Data/foo", "Mulai Permainan", "Simpan", "1F", "spr_0001"], hasil
    b2 = open(f, "rb").read()
    assert b2[:8] == d[:8] and b2[24:uh] == d[24:uh] and b2[o_b:o_b + len(lain_b)] == lain_b, "bagian lain bergeser"
    assert m2["layout_header"]["data"] >= len(d)                        # blok literal baru di ujung file
def meta_baru(versi, teks):
    """v35+: entri literal hanya indeks (4 byte) + 1 penutup; v38+: tiap bagian header punya jumlah."""
    blok = [t.encode("utf-8") for t in teks]
    pos = [0]
    for b in blok:
        pos.append(pos[-1] + len(b))
    tab, isi, o = struct.pack(f"<{len(pos)}i", *pos), b"".join(blok), 0x180
    k = struct.pack("<Ii", P.IL2CPP_MAGIC, versi)
    k += struct.pack("<6i", o, len(tab), len(pos), o + len(tab), len(isi), len(blok)) if versi >= 38 else struct.pack("<4i", o, len(tab), o + len(tab), len(isi))
    return k.ljust(o, b"\0") + tab + isi
for versi in (35, 39, 106):
    d0 = meta_baru(versi, ["Buka pintu itu.", "", "kunci_1", "Selesai"])
    b0 = P.il2cpp_literal_tulis(d0, {0: "Bukalah pintu itu sekarang juga.", 3: "Ya"})
    assert [t for _, t in P.il2cpp_literal_baca(b0)[1]] == ["Bukalah pintu itu sekarang juga.", "", "kunci_1", "Ya"], versi
print("  ok: literal IL2CPP metadata v35/v39/v106 dibaca & ditulis")
for versi in (36, 99, 12):
    f = os.path.join(R, f"meta{versi}.dat")
    open(f, "wb").write(meta_buat(versi, lits, 0x100)[0])
    try:
        P.baca_metadata(f)
        raise AssertionError("versi tak dikenal harus ditolak")
    except ValueError as ex:
        assert str(ex) == f"IL2CPP metadata versi {versi} belum didukung", ex
g4 = os.path.join(R, "GameIL"); os.makedirs(os.path.join(g4, "Game_Data", "il2cpp_data", "Metadata"))
shutil.copy(os.path.join(R, "meta36.dat"), os.path.join(g4, "Game_Data", "il2cpp_data", "Metadata", "global-metadata.dat"))
pr4 = P.Proyek(g4); pr4.root = g4
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    assert P.il2cpp_ekstrak(pr4) == []
assert "IL2CPP metadata versi 36 belum didukung" in buf.getvalue()
ok("IL2CPP metadata v24/27/29/31: ekstrak, tulis blok baru, verifikasi; versi lain dilewati dengan pesan jelas")

# ---------- 5) XOR ringan ----------
d29, _, _ = meta_buat(29, lits, 0x100)
assert P.xor_cari_kunci(P.xor_terapkan(d29, b"abc"), b"\xaf\x1b\xb1\xfa") in (b"abc", b"abca")
g5 = os.path.join(R, "GameXOR"); md = os.path.join(g5, "Game_Data", "il2cpp_data", "Metadata"); os.makedirs(md)
fm = os.path.join(md, "global-metadata.dat")
open(fm, "wb").write(P.xor_terapkan(d29, b"abc"))
pr5 = P.Proyek(g5); pr5.root, pr5.engine, pr5.kemasan = g5, "UNITY", None
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    es5 = P.il2cpp_ekstrak(pr5)
assert [e["original"] for e in es5] == ["OK", "Start Game", "セーブ"], es5
enk = json.load(open(os.path.join(pr5.kerja, "enkripsi.json")))
assert enk == {"Game_Data/il2cpp_data/Metadata/global-metadata.dat": {"jenis": "penuh", "kunci": "616263"}}, enk
for e in es5:
    e["translation"] = {"OK": "Ya", "Start Game": "Mulai Permainan", "セーブ": "Simpan"}[e["original"]]
P.XOR_SESI.clear()                                                       # Inject di sesi baru: kunci dari enkripsi.json
lap = P.Laporan()
assert P.il2cpp_inject(pr5, es5, lap) == 1 and lap.dipakai == 3, lap.dilewati
hasil = open(fm, "rb").read()
assert not hasil.startswith(b"\xaf\x1b\xb1\xfa"), "file tetap terenkripsi di disk"
_, lit5 = P.il2cpp_literal_baca(P.xor_terapkan(hasil, b"abc"))
assert dict(lit5)[3] == "Mulai Permainan" and dict(lit5)[1] == "playerName"
assert not any(f.endswith((".tmp", ".dec")) for _, _, fs in os.walk(g5) for f in fs), "tidak ada file terdekripsi"
# hanya header 4..8 yang di-XOR 1 byte
d_h = d29[:4] + bytes(b ^ 0x5A for b in d29[4:8]) + d29[8:]
fh = os.path.join(R, "meta_h.dat"); open(fh, "wb").write(d_h)
assert P.baca_metadata(fh)["versi"] == 29 and P.XOR_SESI[os.path.abspath(fh)] == {"jenis": "header48", "kunci": "5a"}
P.tulis_metadata(fh, {3: "Mulai"})
d_h2 = open(fh, "rb").read()
assert d_h2[4:8] == d_h[4:8] and P.baca_metadata(fh)["list_literal"][3]["string"] == "Mulai"
# bundle UnityFS di-XOR 1 byte: dikenali sebagai kandidat, dibuka di memori, ditutup lagi sama persis
bundle = b"UnityFS\0" + struct.pack(">I", 8) + b"5.x.x\0" + b"2021.3.1f1\0" + bytes(range(256)) * 4
gb = os.path.join(R, "GameBundle", "Game_Data", "StreamingAssets"); os.makedirs(gb)
fb = os.path.join(gb, "teks.bundle")
open(fb, "wb").write(P.xor_terapkan(bundle, b"\x37"))
assert any(r.endswith("teks.bundle") for r, _ in P._unity_kandidat(os.path.join(R, "GameBundle")))
prb = P.Proyek(os.path.join(R, "GameBundle")); prb.root = prb.folder
dec = P.xor_buka(open(fb, "rb").read(), fb, "bundle", prb)
assert dec == bundle and P.xor_tutup(dec, fb, prb) == open(fb, "rb").read()
P.SET["unity_deteksi_xor"] = False
assert P.xor_buka(open(fb, "rb").read(), fb, "bundle") != bundle
P.SET["unity_deteksi_xor"] = True
ok("XOR ringan: metadata (kunci 'abc', header saja) & bundle (1 byte) dibuka di memori, dienkripsi lagi saat Inject")
# ---------- 6) TextAsset .bytes & StreamingAssets ----------
teks_jp = "勇者よ、目を覚ませ。\nここはどこだ？\n"
for enc_uji, data in (("utf-8", teks_jp.encode()), ("utf-8-sig", b"\xef\xbb\xbf" + teks_jp.encode()),
                      ("utf-16-le-bom", b"\xff\xfe" + teks_jp.encode("utf-16-le")),
                      ("utf-16-be-bom", b"\xfe\xff" + teks_jp.encode("utf-16-be")),
                      ("utf-16-le", "Hello there, traveler.\nWelcome home.\n".encode("utf-16-le")),
                      ("utf-16-le", teks_jp.encode("utf-16-le")), ("cp932", teks_jp.encode("cp932"))):
    t, e = P.dekode_teks(data)
    assert e == enc_uji and P.enkode_teks(t, e) == data, (enc_uji, e, t)
assert P.dekode_teks(bytes(range(256)) * 3) == (None, None), "biner dilewati"
class _TA:
    def __init__(s, v): s.m_Script = v
t, cara = P._skrip_ta(_TA(teks_jp.encode("utf-16-le")))
assert t == teks_jp and cara == "bytes:utf-16-le" and P._skrip_nilai(t, cara) == teks_jp.encode("utf-16-le")
sur = teks_jp.encode("cp932").decode("utf-8", "surrogateescape")             # bentuk str UnityPy untuk byte non-UTF-8
t, cara = P._skrip_ta(_TA(sur))
assert t == teks_jp and cara == "sur:cp932" and P._skrip_nilai("Bangun!\n", cara) == "Bangun!\n"
assert P._skrip_ta(_TA("Hello there.\nGood day."))[1] == "str"

g6 = os.path.join(R, "GameSA"); sa = os.path.join(g6, "Game_Data", "StreamingAssets")
os.makedirs(os.path.join(sa, "aa")); os.makedirs(os.path.join(sa, "teks"))
open(os.path.join(g6, "Game_Data", "globalgamemanagers"), "wb").write(b"\0" * 64)
open(os.path.join(sa, "teks", "cerita.json"), "w", encoding="utf-8").write(
    '{"lines": [{"name": "Rina", "text": "Good morning, everyone."}, {"id": "ev_01", "text": "The bridge is gone now."}]}')
open(os.path.join(sa, "dialog.bytes"), "wb").write(b"\xff\xfe" + "ここはどこだ？\n誰かいるの？\n静かな夜だね。\n".encode("utf-16-le"))
open(os.path.join(sa, "menu.csv"), "wb").write("key,ja\nstart,ゲームを始める\nquit,ゲームを終わる\n".encode("cp932"))
open(os.path.join(sa, "ui.xml"), "w", encoding="utf-8").write(
    '<?xml version="1.0"?>\n<menu><!-- Hidden note here -->\n<item label="Open the map">Look around the room carefully.</item>\n</menu>\n')
open(os.path.join(sa, "data.dat"), "wb").write(bytes(range(256)) * 4)
open(os.path.join(sa, "aa", "catalog.json"), "w").write('{"m_InternalIds": ["Hello there friend"]}')
pr6 = P.Proyek(g6); pr6.root = pr6.folder
ent = P.sa_ekstrak(pr6)
asli6 = {(e["file"].split("/")[-1], e["original"]) for e in ent}
assert ("cerita.json", "Good morning, everyone.") in asli6 and ("dialog.bytes", "誰かいるの？") in asli6, asli6
assert ("menu.csv", "ゲームを始める") in asli6 and ("ui.xml", "Look around the room carefully.") in asli6
assert ("ui.xml", "Open the map") in asli6 and not any(f in ("catalog.json", "data.dat") for f, _ in asli6)
assert not any("Hidden note" in o for _, o in asli6) and all(P.sa_entri(e) for e in ent)
assert {P.bagian_untuk(e, "UNITY")[0] for e in ent if e["file"].endswith("cerita.json")} == {"dialog/Game_Data_StreamingAssets_teks_cerita.json"}
tl6 = {"Good morning, everyone.": "Selamat pagi, semuanya.", "誰かいるの？": "Ada orang di sana?",
       "ゲームを始める": "Mulai permainan", "ゲームを終わる": "Keluar 😀", "Look around the room carefully.": "Lihat sekeliling kamar & teliti.",
       "Open the map": 'Buka "peta"'}
for e in ent:
    e["translation"] = tl6.get(e["original"], e["original"])
lap6 = P.Laporan()
assert P.sa_inject(pr6, ent, lap6) == 4
assert open(os.path.join(sa, "dialog.bytes"), "rb").read().decode("utf-16") == "ここはどこだ？\nAda orang di sana?\n静かな夜だね。\n"
assert open(os.path.join(sa, "dialog.bytes"), "rb").read()[:2] == b"\xff\xfe"
assert open(os.path.join(sa, "menu.csv"), "rb").read().decode("cp932") == "key,ja\nstart,Mulai permainan\nquit,ゲームを終わる\n"
assert any("encoding cp932" in a for _, _, a in lap6.dilewati), lap6.dilewati
assert json.load(open(os.path.join(sa, "teks", "cerita.json")))["lines"][0]["text"] == "Selamat pagi, semuanya."
x = open(os.path.join(sa, "ui.xml"), encoding="utf-8").read()
assert 'label="Buka &quot;peta&quot;"' in x and ">Lihat sekeliling kamar &amp; teliti.<" in x and "Hidden note" in x
assert os.path.exists(pr6._dest(os.path.join(sa, "menu.csv"))), "asli dicadangkan"
assert {e["original"] for e in P.sa_ekstrak(pr6)} == {e["original"] for e in ent}, "Ekstrak ulang membaca file asli"
P.SET["unity_streaming_assets"] = False
assert P.sa_ekstrak(pr6) == []
P.SET["unity_streaming_assets"] = True
# APK: isi StreamingAssets ada langsung di assets/ (bin/Data dan aa/ tidak ikut)
ga = os.path.join(R, "GameApk", "assets"); os.makedirs(os.path.join(ga, "bin", "Data")); os.makedirs(os.path.join(ga, "aa"))
open(os.path.join(ga, "bin", "Data", "data.json"), "w").write('{"text": "Should not be taken here."}')
open(os.path.join(ga, "aa", "settings.json"), "w").write('{"text": "Should not be taken either."}')
open(os.path.join(ga, "story.json"), "w").write('{"text": "Welcome to the village."}')
pra = P.Proyek(os.path.join(R, "GameApk")); pra.root = ga
assert [e["original"] for e in P.sa_ekstrak(pra)] == ["Welcome to the village."]
ok("TextAsset .bytes (UTF-8/UTF-16/Shift-JIS) & StreamingAssets: diambil, ditulis balik dengan encoding yang sama")
# ---------- 7) MonoBehaviour tanpa typetree: nama field dari DLL Mono ----------
from dll_dotnet_sintetis import buat_dll_kelas
TR = [("UnityEngine", "MonoBehaviour"), ("UnityEngine", "SerializeField"), ("System.Collections.Generic", "List`1"),
      ("UnityEngine", "Vector3"), ("UnityEngine", "Object"), ("System", "Enum"), ("System", "Object"),
      ("System.Collections.Generic", "Dictionary`2")]
S_, I_, B_ = b"\x0e", b"\x08", b"\x02"
kelas7 = [
    ("Game", "DialogData", 0x100001, ("r", 1), [
        ("m_text", 6, S_, False), ("count", 6, I_, False), ("aktif", 6, B_, False), ("m_ClassName", 1, S_, True),
        ("secret", 1, S_, False), ("S", 0x16, S_, False), ("pos", 6, b"\x11" + bytes([4 << 2 | 1]), False),
        ("face", 6, b"\x12" + bytes([3 << 2]), False), ("lines", 6, b"\x15\x12" + bytes([3 << 2 | 1]) + b"\x01\x12" + bytes([4 << 2]), False),
        ("description", 6, b"\x1d\x0e", False), ("tabel", 6, b"\x1d\x05", False), ("body", 6, S_, False),
        ("content", 6, S_, False), ("ns", 6, b"\x12" + bytes([5 << 2]), False), ("mood", 6, b"\x11" + bytes([6 << 2]), False),
        ("titleGuid", 6, S_, False), ("speakerName", 6, S_, False)]),
    ("Game", "Portrait", 0x100001, ("r", 5), []),
    ("Game", "Line", 0x102001, ("r", 7), [("text", 6, S_, False), ("voice", 6, I_, False), ("flag", 6, B_, False)]),
    ("Game", "NotSer", 0x100001, ("r", 7), [("text", 6, S_, False)]),
    ("Game", "Mood", 0x101, ("r", 6), [("value__", 0x606, I_, False), ("Happy", 0x8056, b"\x11" + bytes([6 << 2]), False)]),
    ("Game", "Broken", 0x100001, ("r", 1), [("d", 6, b"\x15\x12" + bytes([8 << 2 | 1]) + b"\x02\x0e\x0e", False)]),
]
g7 = os.path.join(R, "GameMB", "Game_Data", "Managed"); os.makedirs(g7)
open(os.path.join(g7, "Assembly-CSharp.dll"), "wb").write(buat_dll_kelas(kelas7, TR))
m7 = P.DotNetMeta(open(os.path.join(g7, "Assembly-CSharp.dll"), "rb").read())
assert m7.nama_tipe(2, 2) == ("Game", "DialogData") and m7.atribut_field() == {4: {"SerializeField"}}
tl7 = P.TataLetakMono(g7)
letak = tl7.letak_kelas("Assembly-CSharp.dll", "Game", "DialogData")
assert [n for n, _ in letak] == ["m_text", "count", "aktif", "m_ClassName", "pos", "face", "lines", "description",
                                 "tabel", "body", "content", "mood", "titleGuid", "speakerName"], [n for n, _ in letak]
try:
    tl7.letak_kelas("Assembly-CSharp.dll", "Game", "Broken")
    raise AssertionError("Dictionary tidak didukung")
except P.TidakDidukung:
    pass


def _s(t):
    b = t.encode("utf-8")
    return struct.pack("<I", len(b)) + b + b"\0" * ((-len(b)) % 4)


panjang = ("勇者の旅は続く。The road north is long and cold, and the old bridge has fallen. " * 4 + "\n\n"
           + "村に戻ろう。We should rest in the village before the storm. " * 4 + "\n\n" + "終わり。The end of chapter one.")
data_json = json.dumps({"rows": [{"id": i, "text": f"Line number {i}, spoken softly."} for i in range(60)]})
tabel_b = json.dumps({"menu": "Open the shop"}).encode()
raw7 = (b"\0" * 12 + b"\x01\0\0\0" + struct.pack("<iq", 0, 7) + _s("DialogBab1")
        + _s("Press any key to continue") + struct.pack("<i", 3) + b"\x01\0\0\0" + _s("Internal.ClassName")
        + struct.pack("<3f", 1, 2, 3) + struct.pack("<iq", 0, 99)
        + struct.pack("<I", 2) + _s("Hello there, traveler.") + struct.pack("<i", 5) + b"\0\0\0\0"
        + _s("セーブしますか？") + struct.pack("<i", 6) + b"\x01\0\0\0"
        + struct.pack("<I", 2) + _s("A quiet morning in town.") + _s("Assets/UI/icon.png")
        + struct.pack("<I", len(tabel_b)) + tabel_b + b"\0" * ((-len(tabel_b)) % 4)
        + _s(panjang) + _s(data_json) + struct.pack("<i", 2) + _s("0123456789abcdef0123456789abcdef") + _s("Rina"))
teks7, barr7 = P.mb_baca_bernama(raw7, letak)
assert [j for *_, j in teks7] == ["m_text", "m_ClassName", "lines[0].text", "lines[1].text", "description[0]",
                                  "description[1]", "body", "content", "titleGuid", "speakerName"], [j for *_, j in teks7]
ent7 = P.mb_entri_bernama("x::5", (teks7, barr7))
peta7 = {f: (p, t, r) for p, t, k, f, r in ent7 if not p.count("/") > 1}
assert "m_text" in peta7 and "m_ClassName" not in peta7 and "speakerName" in peta7, sorted(peta7)
assert "titleGuid" not in peta7 and "description[1]" not in peta7 and peta7["lines[0].text"][1] == "Hello there, traveler."
assert peta7["content"][2].startswith("data besar") and peta7["tabel"][0].startswith("bb/") and peta7["tabel"][2]
paragraf = [(p, t) for p, t, k, f, r in ent7 if f == "body"]
assert len(paragraf) == 3 and all(p.count("/") == 2 for p, _ in paragraf), paragraf
# m_Name di header tetap dilewati; data yang tak berakhir tepat di ujung -> pindai biner biasa
try:
    P.mb_baca_bernama(raw7 + b"\0\0\0\0", letak)
    raise AssertionError("harus gagal")
except P.TidakDidukung:
    pass
assert P.field_teks_layak("dialogText") and P.field_teks_layak("TooltipText") and not P.field_teks_layak("m_Script")
assert not P.field_teks_layak("m_Name") and not P.field_teks_layak("spriteId")
# Inject: kalimat utuh dan satu paragraf, sisanya tetap; byte[] tidak disuntik
lap7 = P.Laporan()
e_m = dict(P.entri("x::5", peta7["m_text"][0], "Press any key to continue", "dialog"))
e_p = dict(P.entri("x::5", paragraf[1][0], paragraf[1][1], "dialog"))
e_b = dict(P.entri("x::5", peta7["tabel"][0], peta7["tabel"][1], "dialog"))
baru7, n7 = P.mb_biner_ganti(raw7, [(e_m, "Tekan tombol apa saja"), (e_p, "Ayo istirahat di desa."), (e_b, "x")], lap7)
assert n7 == 2 and lap7.dilewati and "byte[]" in lap7.dilewati[0][2]
t2, _ = P.mb_baca_bernama(baru7, letak)
isi2 = {j: t for _, _, t, j in t2}
assert isi2["m_text"] == "Tekan tombol apa saja" and isi2["body"].split("\n\n")[1] == "Ayo istirahat di desa."
assert isi2["body"].split("\n\n")[0] == panjang.split("\n\n")[0] and isi2["speakerName"] == "Rina"
# aturan_unity.txt ignore_field juga berlaku untuk nama field dari DLL
at7 = P.urai_aturan_unity("ignore_field: speakerName\n")
e_n = dict(P.entri("x::5", peta7["speakerName"][0], "Rina", "dialog"), field="speakerName")
assert P.aturan_unity_tolak(at7, e_n).lower() == "ignore_field: speakername"
assert P.bagian_untuk(dict(e_b, dirujuk=[peta7["tabel"][2]]), "UNITY")[0] == "perlu_tinjau/database_dirujuk.json"
ok("MonoBehaviour tanpa typetree: nama field dari DLL Mono, m_text diambil, m_Name/m_ClassName/GUID/jalur dilewati, paragraf panjang dipecah")
# ---------- 8) CRC katalog Addressables (.json, varian, .bin, .hash) ----------
import base64, hashlib
g8 = os.path.join(R, "GameAA", "Game_Data", "StreamingAssets", "aa"); plat = os.path.join(g8, "StandaloneWindows64")
os.makedirs(plat)
nama_b = "defaultlocalgroup_assets_all_0123456789abcdef0123456789abcdef.bundle"
open(os.path.join(plat, nama_b), "wb").write(b"UnityFS\0" + b"\1" * 300)
opsi = (b'\x07' + b'{"m_Hash":"aa","m_Crc":3735928559,"m_Timeout":0}' + b'\x07'
        + '{"m_Hash":"bb","m_Crc":42,"m_BundleSize":9}'.encode("utf-16-le"))
kat = {"m_LocatorId": "AddressablesMainContentCatalog", "m_InternalIds": ["{UnityEngine.AddressableAssets.Addressables.RuntimePath}/x"],
       "m_KeyDataString": "AQAAAA==", "m_BucketDataString": "AQAAAA==", "m_EntryDataString": "AgAAAA==",
       "m_ExtraDataString": base64.b64encode(opsi).decode()}
for nm in ("catalog.json", "catalog_2024.01.01.json"):
    t = json.dumps(kat, separators=(",", ":")).encode()
    open(os.path.join(g8, nm), "wb").write(t)
open(os.path.join(g8, "catalog.hash"), "w").write(hashlib.md5(open(os.path.join(g8, "catalog.json"), "rb").read()).hexdigest())
# katalog biner: [hash][nama][crc][ukuran][umum] menunjuk ke nama bundle di buffer
ukuran = os.path.getsize(os.path.join(plat, nama_b))
buf = bytearray(b"ADDR" + b"\0" * 60)
p_nama = len(buf); buf += struct.pack("<I", len(nama_b) - 7) + nama_b[:-7].encode(); buf += b"\0" * ((-len(buf)) % 4)
p_hash = len(buf); buf += b"0123456789abcdef0123456789abcdef"
rek = len(buf); buf += struct.pack("<5I", p_hash, p_nama, 0xCAFEBABE, ukuran, 4) + struct.pack("<5I", p_hash, 12345, 777, ukuran, 4)
open(os.path.join(g8, "catalog.bin"), "wb").write(bytes(buf))
open(os.path.join(g8, "catalog_lain.bin"), "wb").write(b"\0" * 64)
pr8 = P.Proyek(os.path.join(R, "GameAA")); pr8.root = pr8.folder
buf8 = io.StringIO()
with contextlib.redirect_stdout(buf8):
    P.unity_matikan_crc(pr8, {"x"})
out8 = buf8.getvalue()
for nm in ("catalog.json", "catalog_2024.01.01.json"):
    k2 = json.load(open(os.path.join(g8, nm)))
    ex = base64.b64decode(k2["m_ExtraDataString"])
    assert len(ex) == len(opsi) and b'"m_Crc":0' in ex and "\"m_Crc\":0 ".encode("utf-16-le") in ex, ex
    assert all(k2[k] == kat[k] for k in ("m_KeyDataString", "m_BucketDataString", "m_EntryDataString", "m_InternalIds"))
assert open(os.path.join(g8, "catalog.hash")).read() == hashlib.md5(open(os.path.join(g8, "catalog.json"), "rb").read()).hexdigest()
b2 = open(os.path.join(g8, "catalog.bin"), "rb").read()
assert struct.unpack_from("<5I", b2, rek) == (p_hash, p_nama, 0, ukuran, 4), "crc rekaman yang menunjuk nama bundle dinolkan"
assert struct.unpack_from("<5I", b2, rek + 20)[2] == 777, "rekaman yang tidak terverifikasi tidak disentuh"
assert "Pemeriksaan CRC bundle di 3 katalog" in out8 and "catalog_lain.bin: katalog biner Addressables tidak bisa diurai" in out8, out8
P.SET["unity_addressables_crc"] = False
open(os.path.join(g8, "catalog.json"), "wb").write(open(pr8._dest(os.path.join(g8, "catalog.json")), "rb").read())
P.unity_matikan_crc(pr8, {"x"})
assert b"3735928559" in base64.b64decode(json.load(open(os.path.join(g8, "catalog.json")))["m_ExtraDataString"])
P.SET["unity_addressables_crc"] = True
ok("Addressables: CRC dinolkan di catalog*.json (ASCII & UTF-16, varian), catalog.bin terverifikasi, catalog.hash ikut")
# ---------- 9) Cek glyph font TextMeshPro ----------
font_a = {"m_Name": "Pixel SDF", "m_AtlasPopulationMode": 0,
          "m_CharacterTable": [{"m_Unicode": ord(c), "m_GlyphIndex": i} for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz .,!?")],
          "m_FallbackFontAssetTable": [{"m_FileID": 0, "m_PathID": 21}]}
font_b = {"m_Name": "Simbol SDF", "m_AtlasPopulationMode": 0, "m_glyphInfoList": [{"id": ord("é")}, {"id": ord("ñ")}]}
open(os.path.join(R, "font.json"), "w").write(json.dumps(font_a))
assert P.cek_glyph_tmp(os.path.join(R, "font.json")) == {ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz .,!?"}
assert P.cek_glyph_tmp(font_b) == {ord("é"), ord("ñ")} and P.cek_glyph_tmp(os.path.join(R, "tidak_ada.json")) == set()
g9 = os.path.join(R, "GameTMP"); os.makedirs(g9)
pr9 = P.Proyek(g9); pr9.engine, pr9.root = "UNITY", pr9.folder
os.makedirs(pr9.kerja, exist_ok=True)
json.dump({"fonts": {"lv::20": P.font_tmp_info(font_a, "lv"), "lv::21": P.font_tmp_info(font_b, "lv")}},
          open(P.file_font_tmp(pr9), "w"))
es9 = [dict(P.entri("lv::5", "t/[\"m_text\"]", "Start", "ui"), translation="Mulai — café!", font="lv::20"),
       dict(P.entri("lv::6", "t/[\"m_text\"]", "Hello", "ui"), translation="Halo", font="lv::20"),
       dict(P.entri("lv::7", "t/[\"m_text\"]", "Bye", "ui"), translation="Dah ★", font="lv::99")]
P.simpan_teks(pr9, {"engine": "UNITY", "varian": "", "entries": es9})
hilang = P.glyph_hilang(pr9, es9)
assert [(e["path"] and e["file"], n, k) for e, n, k in hilang] == [("lv::5", "Pixel SDF", ["—"]), ("lv::7", "TMP (semua font game)", ["★"])], hilang
buf9 = io.StringIO()
with contextlib.redirect_stdout(buf9):
    P.laporkan_glyph_tmp(pr9, es9)
assert "font Pixel SDF tidak punya glyph untuk: —" in buf9.getvalue(), buf9.getvalue()
semua = {e["file"]: e for _, f in P._bagian_semua(pr9) for e in P._es_bagian(P.baca_json(f))}
assert semua["lv::5"]["tanda"] == "cek" and "tidak punya glyph untuk: —" in semua["lv::5"]["catatan"] and not semua["lv::6"].get("tanda")
# font dinamis: tidak dilaporkan; tanpa font_tmp.json: diam
json.dump({"fonts": {"lv::20": dict(P.font_tmp_info(font_a, "lv"), dinamis=True)}}, open(P.file_font_tmp(pr9), "w"))
assert P.glyph_hilang(pr9, es9) == []
os.remove(P.file_font_tmp(pr9))
assert P.glyph_hilang(pr9, es9) == []
ok("TMP: huruf yang tidak ada di font (termasuk fallback) dilaporkan dan ditandai 'cek', font dinamis/tak ada dilewati")
# ---------- 10) ForceText YAML (tanpa PyYAML) ----------
yaml_prefab = """%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!1 &100
GameObject:
  m_Name: TitleCanvas
  m_TagString: Untagged
--- !u!114 &200
MonoBehaviour:
  m_GameObject: {fileID: 100}
  m_Script: {fileID: 11500000, guid: 0123456789abcdef0123456789abcdef, type: 3}
  m_Name:
  m_text: Start a new adventure
  # komentar penulis tetap ada
  dialogText: 'It''s a long road,

    but we keep going.'
  description: "Line one\\nLine two \\u00e9"
  tooltip: Press the button
    to begin the game
  spriteName: hero_idle_01
  lines:
  - speaker: Rina
    text: Good morning!
  - speaker: Ken
    text: "Morning."
"""
g10 = os.path.join(R, "GameYAML", "Game_Data", "Scenes"); os.makedirs(g10)
open(os.path.join(g10, "Title.prefab"), "w", newline="").write(yaml_prefab)
open(os.path.join(g10, "biner.prefab"), "wb").write(b"UnityFS\0" + b"\0" * 40)
nilai = {j: v for a, b, v, j, k in P.yaml_unity_ambil(yaml_prefab)}
assert nilai["MonoBehaviour.dialogText"] == "It's a long road,\nbut we keep going." and nilai["MonoBehaviour.description"] == "Line one\nLine two é"
assert nilai["MonoBehaviour.tooltip"] == "Press the button to begin the game" and [v for a, b, v, j, k in P.yaml_unity_ambil(yaml_prefab) if j.endswith("lines.text")] == ["Good morning!", "Morning."]
pr10 = P.Proyek(os.path.join(R, "GameYAML")); pr10.root = pr10.folder
ent10 = P.yaml_ekstrak(pr10)
asli10 = [e["original"] for e in ent10]
assert asli10 == ["Start a new adventure", "It's a long road,\nbut we keep going.", "Line one\nLine two é",
                  "Press the button to begin the game", "Good morning!", "Morning."], asli10
assert all(P.yaml_entri(e) for e in ent10) and P.bagian_untuk(ent10[0], "UNITY")[0] == "dialog/Game_Data_Scenes_Title.prefab_Kumpulan_001.json"
tl10 = {"Start a new adventure": "Mulai petualangan baru", "It's a long road,\nbut we keep going.": "Jalannya panjang,\n\"tapi\" kita terus.",
        "Good morning!": "Selamat pagi!"}
for e in ent10:
    e["translation"] = tl10.get(e["original"], e["original"])
lap10 = P.Laporan()
assert P.yaml_inject(pr10, ent10, lap10) == 1 and lap10.dipakai == 3
baru10 = open(os.path.join(g10, "Title.prefab"), newline="").read()
assert "# komentar penulis tetap ada" in baru10 and "  - speaker: Rina\n    text: \"Selamat pagi!\"" in baru10
assert {j: v for a, b, v, j, k in P.yaml_unity_ambil(baru10)}["MonoBehaviour.dialogText"] == 'Jalannya panjang,\n"tapi" kita terus.'
assert "m_Script: {fileID: 11500000, guid: 0123456789abcdef0123456789abcdef, type: 3}" in baru10 and "spriteName: hero_idle_01" in baru10
assert [e["original"] for e in P.yaml_ekstrak(pr10)] == asli10, "Ekstrak ulang membaca file asli"
P.SET["unity_force_text"] = False
assert P.yaml_ekstrak(pr10) == []
P.SET["unity_force_text"] = True
ok("ForceText YAML: teks diambil per nama field, disuntik per baris (komentar & baris lain utuh), tanpa PyYAML")
# ---------- 11) Lewati bundle tanpa teks ----------
def _serialized(kelas, ver=21):
    meta = b"2021.3.1f1\0" + struct.pack("<i", 19) + b"\0" + struct.pack("<i", len(kelas))
    for c in kelas:
        meta += struct.pack("<ibh", c, 0, -1) + (bytes(16) if c == 114 else b"") + bytes(16)
    meta += bytes(40)
    if ver >= 22:
        kep = struct.pack(">IIII", 0, 0, ver, 0) + b"\0\0\0\0" + struct.pack(">Iqqq", len(meta), 48 + len(meta) + 64, 48 + len(meta), 0)
    else:
        kep = struct.pack(">IIII", len(meta), 20 + len(meta) + 64, ver, 20 + len(meta)) + b"\0\0\0\0"
    return kep + meta + bytes(64)


def _lz4_literal(b):
    n = len(b)
    tok = bytes([min(n, 15) << 4])
    ext = b""
    if n >= 15:
        r = n - 15
        while r >= 255:
            ext += b"\xff"
            r -= 255
        ext += bytes([r])
    return tok + ext + b


def _bundle(sf, kompres=0, ekstra_res=False):
    data = _lz4_literal(sf) if kompres == 2 else sf
    node = struct.pack(">qqI", 0, len(sf), 4) + b"CAB-abc\0"
    if ekstra_res:
        node += struct.pack(">qqI", len(sf), 0, 0) + b"CAB-abc.resS\0"
    info = bytes(16) + struct.pack(">i", 1) + struct.pack(">IIH", len(sf), len(data), kompres) + \
        struct.pack(">i", 2 if ekstra_res else 1) + node
    kep = b"UnityFS\0" + struct.pack(">I", 7) + b"5.x.x\0" + b"2021.3.1f1\0"
    kep += struct.pack(">qIII", 0, len(info), len(info), 0)
    kep += b"\0" * ((-len(kep)) % 16)
    return kep + info + data


assert P._lz4_blok(bytes([0x32]) + b"abc" + b"\x03\x00" + b"\x10z", 10) == b"abcabcabcz"
g11 = os.path.join(R, "GameBdl"); os.makedirs(g11)
kasus = {"gambar.bundle": (_bundle(_serialized([28, 142])), False), "gambar_lz4.bundle": (_bundle(_serialized([28, 83, 142], 22), 2, True), False),
         "teks.bundle": (_bundle(_serialized([28, 114, 142])), True), "ta.bundle": (_bundle(_serialized([49, 142], 22), 2), True),
         "lama.bundle": (_bundle(_serialized([28], 15)), True), "rusak.bundle": (b"UnityFS\0" + b"\xff" * 40, True)}
for nm, (d, harap) in kasus.items():
    open(os.path.join(g11, nm), "wb").write(d)
    assert P.bundle_punya_teks(os.path.join(g11, nm)) is harap, nm
assert P.bundle_punya_teks(os.path.join(R, "font.json")) is True, "bukan bundle -> True (ragu)"
ok("bundle_punya_teks: bundle berisi gambar/suara saja dilewati (LZ4 & tanpa kompresi), ragu/rusak/MonoBehaviour/TextAsset -> dibuka")
# ---------- 12) Brotli WebGL lewat inti Rust ----------
inti12 = P.inti_rust()
if inti12 and inti12.ada("brotli_dekompres") and inti12.ada("brotli_kompres"):
    komentar = b"UnityWeb Compressed Content (brotli)"
    isi12 = b"UnityWebData1.0\0" + bytes(range(256)) * 200 + "セーブしますか？".encode() * 50
    unityweb = inti12.brotli_kompres(isi12, 5, 22, komentar)          # sama seperti keluaran build WebGL Unity
    assert P.brotli_kepala(unityweb) == (22, komentar) and P.brotli_kepala(inti12.brotli_kompres(isi12, 5, 20)) == (20, b"")
    assert unityweb[0x20:0x26] == b"brotli" and P.brotli_unity(unityweb) and inti12.brotli_dekompres(unityweb) == isi12
    buka, info12 = P.webgl_buka(unityweb)
    assert buka == isi12 and info12 == {"lgwin": 22, "metadata": komentar}
    isi_baru = isi12.replace("セーブしますか？".encode(), "Simpan sekarang?!!!!!!!".encode()[:24])
    tutup = P.webgl_tutup(isi_baru, info12)
    assert tutup[0x20:0x26] == b"brotli" and inti12.brotli_dekompres(tutup) == isi_baru and P.brotli_kepala(tutup) == (22, komentar)
    g12 = os.path.join(R, "GameWeb", "Build"); os.makedirs(g12)
    open(os.path.join(g12, "game.data.unityweb"), "wb").write(unityweb)
    assert any(r.endswith("game.data.unityweb") for r, _ in P._unity_kandidat(os.path.join(R, "GameWeb")))
    asli_inti = P.inti_rust
    P.inti_rust = lambda paksa=False: None
    try:
        P.webgl_buka(unityweb)
        raise AssertionError("tanpa inti harus dilewati")
    except P.WebGLLewati as ex:
        assert str(ex) == "Brotli WebGL butuh inti Rust terbaru; perbarui aplikasi"
    finally:
        P.inti_rust = asli_inti
    P.SET["unity_webgl_brotli"] = False
    assert P.webgl_buka(unityweb) == (unityweb, None)
    P.SET["unity_webgl_brotli"] = True
    ok("Brotli WebGL: .unityweb dibuka & dikemas ulang (kualitas 5, jendela & komentar Unity sama) lewat inti Rust")
else:
    print("  dilewati: inti Rust dengan Brotli tidak ada (uji Brotli WebGL)")
print("LULUS")
