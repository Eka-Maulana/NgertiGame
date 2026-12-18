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
for versi in (35, 99, 12):
    f = os.path.join(R, f"meta{versi}.dat")
    open(f, "wb").write(meta_buat(versi, lits, 0x100)[0])
    try:
        P.baca_metadata(f)
        raise AssertionError("versi tak dikenal harus ditolak")
    except ValueError as ex:
        assert str(ex) == f"IL2CPP metadata versi {versi} belum didukung", ex
g4 = os.path.join(R, "GameIL"); os.makedirs(os.path.join(g4, "Game_Data", "il2cpp_data", "Metadata"))
shutil.copy(os.path.join(R, "meta35.dat"), os.path.join(g4, "Game_Data", "il2cpp_data", "Metadata", "global-metadata.dat"))
pr4 = P.Proyek(g4); pr4.root = g4
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    assert P.il2cpp_ekstrak(pr4) == []
assert "IL2CPP metadata versi 35 belum didukung" in buf.getvalue()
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
print("LULUS")
