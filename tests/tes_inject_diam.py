"""Inject yang berakhir diam-diam: hasil tercatat di status_inject.json, Inject tanpa satu pun terjemahan masuk ditandai
gagal, game dari APK diingatkan untuk Kemas APK, dan tabel terjemahan Godot bahasa lain ikut diisi.
Pakai: python tests/tes_inject_diam.py <folder_kerja>"""
import os, sys, json, shutil, io, contextlib, struct
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
P.SET["qa_sebelum_inject"] = False


def ok(n):
    print("  ok:", n)


def jalan(fn, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        hasil = fn(*a)
    return hasil, buf.getvalue()


# 1) Godot (file lepas, dari APK): Inject berhasil -> status_inject.json mencatat hasil, pengingat Kemas APK
g = os.path.join(R, "GameGd_apk", "assets")
os.makedirs(os.path.join(g, "data"))
open(os.path.join(g, "project.binary"), "wb").write(b"ECFG\0\0\0\0")
open(os.path.join(g, "data", "cerita.json"), "w", encoding="utf-8").write(
    json.dumps({"lines": [{"name": "Rina", "text": "Good morning, everyone."}, {"text": "The bridge is gone now."}]}))
pr = P.Proyek(os.path.join(R, "GameGd_apk"))
pr.engine, pr.root, pr.kemasan = "GODOT", g, None
open(os.path.join(pr.folder, P.APK_INFO), "w").write("{}")
es = P.godot_ekstrak(pr)
assert {e["original"] for e in es} >= {"Good morning, everyone.", "The bridge is gone now."}, es
for e in es:
    e["translation"] = {"Good morning, everyone.": "Selamat pagi, semuanya.",
                        "The bridge is gone now.": "Jembatannya sudah hilang."}.get(e["original"], "")
P.simpan_teks(pr, {"engine": "GODOT", "varian": "", "entries": es})
hasil, out = jalan(P.aksi_inject, pr, None)
assert hasil is True and "Selamat pagi" in open(os.path.join(g, "data", "cerita.json"), encoding="utf-8").read()
st = P.baca_status_inject(pr)
assert st["aktif"] is None and st["terakhir"]["dipakai"] == 2 and st["terakhir"]["file"] == 1, st
assert "Jalankan Kemas APK (menu K)" in out, out
assert P.masalah_inject(pr, hasil) is None
ok("status_inject.json mencatat hasil Inject terakhir; game dari APK diingatkan Kemas APK")

# 2) Inject yang tidak memasukkan apa pun (file game sudah tidak ada) -> masalah jelas, aplikasi menandai gagal
os.remove(os.path.join(g, "data", "cerita.json"))
shutil.rmtree(pr.asli, ignore_errors=True)
pr.hasil_inject = None
hasil, out = jalan(P.aksi_inject, pr, None)
m = P.masalah_inject(pr, hasil)
assert m and "0 terjemahan" in m, (m, out)
os.environ["PENERJEMAH_APLIKASI"] = "1"
try:
    jalan(P.lapor_inject, pr, hasil)
    raise AssertionError("aplikasi harus menandai gagal")
except RuntimeError as ex:
    assert "0 terjemahan" in str(ex)
finally:
    os.environ.pop("PENERJEMAH_APLIKASI", None)
ok("Inject tanpa satu pun terjemahan masuk tidak lagi terlihat selesai; aplikasi menandai proses gagal")


# 3) Godot: tabel terjemahan bahasa lain diisi per kunci (Translation & OptimizedTranslation)
class _Rs:
    def __init__(s, tipe, props):
        s.res = [(tipe, list(props.items()))]


def tabel_dict(loc, pasangan):
    return _Rs("Translation", {"locale": ("s", loc), "messages": ("dict", [(("s", k), ("s", v, None, j * 10, j * 10 + 5))
                                                                          for j, (k, v) in enumerate(pasangan)])})


en = tabel_dict("en", [("MENU_START", "Start"), ("MENU_QUIT", "Quit"), ("HELLO", "Hello")])
ja = tabel_dict("ja", [("HELLO", "こんにちは"), ("MENU_START", "はじめる"), ("ONLY_JA", "日本語だけ")])
_, isi_en = P.gd_tabel_terjemahan(en)
ganti_en = {p: {"Start": "Mulai", "Hello": "Halo"}[t] for p, t, k, _ in isi_en if t in ("Start", "Hello")}
g_ja = P.gd_tabel_ikut(en, ganti_en, ja)
_, isi_ja = P.gd_tabel_terjemahan(ja)
per_kunci = {k: g_ja.get(p) for p, t, k, _ in isi_ja}
assert per_kunci == {"HELLO": "Halo", "MENU_START": "Mulai", "ONLY_JA": None}, per_kunci


def tabel_hash(loc, teks):
    bts, sb = [len(teks), 7], b""
    for i, t in enumerate(teks):
        b = t.encode() + b"\0"
        bts += [1000 + i, len(sb), len(b), len(b)]
        sb += b
    return _Rs("OptimizedTranslation", {"locale": ("s", loc), "hash_table": ("ints", [0]), "bucket_table": ("ints", bts),
                                        "strings": ("bytes", sb)})


h_en, h_zh = tabel_hash("en", ["Start", "Quit"]), tabel_hash("zh", ["开始", "退出"])
_, isi_h = P.gd_tabel_terjemahan(h_en)
g_zh = P.gd_tabel_ikut(h_en, {isi_h[0][0]: "Mulai"}, h_zh)
_, isi_hz = P.gd_tabel_terjemahan(h_zh)
assert g_zh == {isi_hz[0][0]: "Mulai"}, g_zh
ok("Godot: tabel bahasa lain diisi terjemahan yang sama per kunci (game ikut bahasa HP tetap tampil terjemahan)")


# 4) Godot: setelan bahasa dibaca dari project.binary dan dilaporkan saat Inject
def var_str(t):
    b = t.encode()
    return struct.pack("<II", 4, len(b)) + b + b"\0" * ((-len(b)) % 4)


def entri_cfg(k, v):
    kb, vb = k.encode(), var_str(v)
    return struct.pack("<I", len(kb)) + kb + struct.pack("<I", len(vb)) + vb


class _Src:
    def __init__(s, isi):
        s.peta = {k: None for k in isi}
        s.isi = isi

    def baca(s, rel):
        return s.isi[rel]


pb = b"ECFG" + struct.pack("<I", 2) + entri_cfg("application/config/name", "Game") + \
    entri_cfg("internationalization/locale/fallback", "es")
src4 = _Src({"project.binary": pb, "skrip/menu.gdc": b"\0\0set_locale\0es"})
assert P.gd_setelan_proyek(src4, "internationalization/locale/fallback") == "es"
assert P.gd_setelan_proyek(src4, "internationalization/locale/test") is None
_, out = jalan(P.gd_lapor_bahasa, src4, {"a.en.translation": (en, {})}, ["es (2)"])
assert "tabel yang kamu terjemahkan [en], ikut diisi [es (2)]; bahasa cadangan proyek: es" in out, out
assert "Skrip game mengatur bahasanya sendiri" in out and "menu.gdc" in out, out
ok("Godot: bahasa cadangan/uji proyek dan set_locale di skrip dilaporkan saat Inject")
# 7) Baris yang belum diterjemahkan tidak lagi diam-diam tampil dalam bahasa asli: dilaporkan saat Inject
g2 = os.path.join(R, "GameGd2", "assets")
os.makedirs(os.path.join(g2, "data"))
open(os.path.join(g2, "project.binary"), "wb").write(b"ECFG\0\0\0\0")
open(os.path.join(g2, "data", "cerita.json"), "w", encoding="utf-8").write(
    json.dumps({"lines": [{"text": "However, the peace did not last."}, {"text": "The bridge is gone now."},
                          {"text": "This peace was shattered by a sudden conflict..."}]}))
pr2 = P.Proyek(os.path.join(R, "GameGd2"))
pr2.engine, pr2.root, pr2.kemasan = "GODOT", g2, None
es2 = P.godot_ekstrak(pr2)
for e in es2:
    e["translation"] = {"The bridge is gone now.": "Jembatannya sudah hilang.",
                        "This peace was shattered by a sudden conflict...":
                            "This peace was shattered by a sudden conflict..."}.get(e["original"], "")
P.simpan_teks(pr2, {"engine": "GODOT", "varian": "", "entries": es2})
hasil, out = jalan(P.aksi_inject, pr2, None)
f_b = os.path.join(pr2.kerja, "inject_belum_diterjemahkan.txt")
assert hasil is True and "2 baris belum diterjemahkan" in out and os.path.exists(f_b), out
isi_b = open(f_b, encoding="utf-8").read()
assert "However, the peace" in isi_b and "This peace was shattered" in isi_b and "bridge" not in isi_b, isi_b
assert P.baca_status_inject(pr2)["terakhir"]["belum_diterjemahkan"] == 2
for e in es2:
    e["translation"] = e["translation"] if e["translation"] and e["translation"] != e["original"] else "ID " + e["original"]
P.simpan_teks(pr2, {"engine": "GODOT", "varian": "", "entries": es2})
hasil, out = jalan(P.aksi_inject, pr2, None)
assert "belum diterjemahkan" not in out and not os.path.exists(f_b), out
ok("baris yang belum diterjemahkan dilaporkan saat Inject (inject_belum_diterjemahkan.txt)")

# 8) Unity: kalimat di field yang namanya tidak dikenal dilaporkan dengan saran allow_field
tree = {"m_Name": "Bab1", "text": "Hello there, my good friend.",
        "rows": [{"strings": ["Text", "", "However, this peace was shattered by a sudden conflict."]},
                 {"strings": ["Text", "", "Soon after the king heard about it."]}],
        "speaker": "The Golden King of the realm", "voicePath": "voice/bab1/a01.ogg"}
_, isi_t = P.unity_teks_mb(tree, "en")
diambil = {json.dumps(j, ensure_ascii=False) for j, *_ in isi_t}
lain = P.kalimat_field_lain(tree, diambil)
assert [f for f, _ in lain] == ["strings", "strings"], lain
fl = {}
for f, t in lain:
    fl.setdefault(f, [0, t])[0] += 1
_, out = jalan(P.lapor_field_lain, fl)
assert "2 kalimat tidak diambil" in out and "allow_field: strings" in out and "However, this peace" in out, out
lain_b = {}
P.mb_entri_bernama("x::1", ([(40, 48, "This peace was shattered by a sudden conflict...", "commands[0].sentence"),
                             (96, 20, "Hello there my friend", "text")], []), (), lain_b)
assert list(lain_b) == ["sentence"] and lain_b["sentence"][0] == 1, lain_b
ok("Unity: kalimat di field yang tidak dikenal dilaporkan dengan saran allow_field")
# 9) Unity: kode skrip VN, nama tipe .NET, Lorem ipsum & sumbu input tidak diambil
for t in ("@showUI titleNotif", "@set selectedClip=\"cg_invite\" @goto _CLIPS", "@goto credits",
          "Naninovel.ProjectResourceProvider, Elringus.Naninovel.Runtime, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null",
          "Lorem ipsum dolor sit amet, consectetur adipiscing elit.", "Mouse X", "Mouse Y"):
    assert P.teks_kode_unity(t) and not P._teks_layak_biner(t), t
for t in ("However...", "This peace was shattered by a sudden conflict...", "Hehehe~", "Email me @ home later"):
    assert not P.teks_kode_unity(t), t
lain_c = {}
hasil_c = P.mb_entri_bernama("x::2", ([(40, 48, "@goto credits", "commands[0].text"), (96, 40, "Open Sans", "m_FamilyName"),
                                       (140, 30, "This peace was shattered.", "text")], []), (), lain_c)
assert [h[1] for h in hasil_c] == ["This peace was shattered."], hasil_c
ok("Unity: perintah skrip VN, nama tipe .NET, Lorem ipsum, nama font & sumbu input tidak diambil")

# 10) Panel debug Uji main menampilkan ukuran layar yang dilihat game
js_dbg = P._js_debug_uji("MV")
assert "infoLayar" in js_dbg and "Penjaga:" in js_dbg
if shutil.which("node"):
    import subprocess, tempfile
    fj = os.path.join(R, "dbg.js")
    open(fj, "w", encoding="utf-8").write("function __cek(){\n" + js_dbg + "\n}")
    r = subprocess.run(["node", "--check", fj], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
ok("panel debug Uji main menampilkan ukuran layar & skala game")
# 11) Unity: semua teks di MonoBehaviour biner dicatat dengan status (diambil / dilewati + alasan)
import struct as _st


def ser(t):
    b = t.encode("utf-8")
    return _st.pack("<I", len(b)) + b + b"\0" * ((4 - len(b) % 4) % 4)


raw = b"\0" * 28 + ser("Bab1") + ser("@goto credits") + ser("This peace was shattered.") + ser("However...")
isi_b = [(f"b/{o}", v, "dialog", "", "") for o, u, v in P.unity_pindai_biner(raw)]
catat = []
P.catat_isi_aset(catat, "data.unity3d::7", raw, isi_b)
st_map = {b.split(" | ")[3]: b.split(" | ")[2] for b in catat}
assert st_map["This peace was shattered."] == "diambil" and st_map["However..."] == "diambil", catat
assert st_map["@goto credits"].startswith("dilewati: kode") and "Bab1" not in st_map, catat
pr_u = P.Proyek(os.path.join(R, "GameU"))
_, out = jalan(P.tulis_isi_aset, pr_u, catat)
f_isi = os.path.join(pr_u.kerja, "unity_isi_aset.txt")
assert os.path.exists(f_isi) and "This peace was shattered." in open(f_isi, encoding="utf-8").read() and "unity_isi_aset.txt" in out
ok("Unity: semua teks aset biner dicatat di unity_isi_aset.txt beserta alasan dilewati")
# 12) Uji main: meta viewport bawaan MV (tanpa width) diganti -> halaman selebar layar, bukan 980 px
h = b'<html><head><meta charset="utf-8">\n<meta name="viewport" content="user-scalable=no">\n<title>x</title></head><body></body></html>'
h2 = P.pasang_meta_viewport(h)
assert h2.count(b'name="viewport"') == 1 and b"width=device-width" in h2 and b'content="user-scalable=no"' not in h2, h2
assert h2.index(b"width=device-width") < h2.index(b"</head>")
assert P.pasang_meta_viewport(b"<html><body></body></html>").startswith(P.META_VIEWPORT)
assert P.pasang_meta_viewport(h2) == h2
ok("Uji main: meta viewport MV (tanpa width, lebar 980 px) diganti lebar layar HP")
# 13) Naninovel: ekspresi skrip & rupa karakter tidak diambil (menerjemahkannya membuat cerita macet)
for t in ('q_default="BASE+BD,BASE-ATTR_VGNT,BASE+TTS,BASE/HD+CROWN,BASE/B_EXTRA-"', "viewMode==1", "viewMode=0",
          'selectedClip=="cg_hug"', "correct=correct+1", "G_titjob=1", 'chapterName="Day XVI"', "{q_default}",
          "King.{k_base},BASE/HD/FC/M>AH,BASE/HD/FC/E>ANGRY",
          "Queen.{q_default},BASE/HD/FC+NOSE,BASE/HD/FC/EYE>SAD,BASE/HD/FC/MOUTH>HUH,BASE/HD/FC/EXTRA+SWEAT",
          "Goblin.{o_base},BASE/FC+NOSE,BASE/FC/MOUTH>SAD_IDLE,BASE/FC/EYE>SAD,BASE-SHACKLES", "BASE+BD,BASE/FC-",
          "Queen.{q_default},BASE/HD/FC+NOSE,BASE/HD/FC/EYE>SMUG,BASE/HD/FC/MOUTH>AH,BASE/HD/FC/EXTRA+BLUSH,"):
    assert P.teks_kode_unity(t), t
for t in ("I want him to feel like one of us..", "The Home of the Royal Antlers, <color=#FFBB53>Hydensberg</color>...",
          "Rape? I don’t know what that word means though", "Once upon a time...", "A few days later...",
          "AH-HA!", "OK", "Yes, no-one knows", "HP/MP", "Reset global variables"):
    assert not P.teks_kode_unity(t), t
# panjang palsu di depan data biner tidak lagi menelan string asli di dalamnya
raw = b"\1" * 28 + _st.pack("<I", 24) + b"\0\0\0\0\2\0\0\0" + ser("Once upon a time...") + ser("There was once a Great Kingdom")
temu = [t for o, u, t in P.unity_pindai_biner(raw)]
assert "Once upon a time..." in temu and "There was once a Great Kingdom" in temu, temu
ok("Naninovel: ekspresi @set/kondisi & rupa karakter dilewati; string asli tidak lagi tertelan panjang palsu")
# 14) Inject Unity biner: entri lama yang ternyata kode skrip tidak disuntik walau sudah "diterjemahkan"
raw = b"\1" * 28 + ser("viewMode==1") + ser("Hello there my friend.")
lap6 = P.Laporan()
es6 = [{"file": "x::1", "path": "b/28", "original": "viewMode==1"}, {"file": "x::1", "path": "b/44", "original": "Hello there my friend."}]
baru, n6 = P.mb_biner_ganti(raw, [(es6[0], "modeTampilan==1"), (es6[1], "Halo temanku.")], lap6)
assert n6 == 1 and b"viewMode==1" in baru and b"Halo temanku." in baru and "kode skrip" in lap6.dilewati[0][2], (n6, lap6.dilewati)
lap7 = P.Laporan()
e7 = {"file": "x::1", "path": "b/44", "original": "Hello there my friend."}
baru7, n7 = P.mb_biner_ganti(raw, [(e7, "Halo {teman}ku.")], lap7)
assert n7 == 0 and "{ }" in lap7.dilewati[0][2], lap7.dilewati
ok("Inject Unity biner: entri lama berisi kode skrip dan { } yang berubah tidak disuntik")
# 15) Naninovel: teks dipilih menurut jenis baris/perintah skrip
ASM = "Elringus.Naninovel.Runtime"


def kls(nama, ns="Naninovel.Commands"):
    return ser(nama) + ser(ns) + ser(ASM) + _st.pack("<I", 7)


raw_n = (b"\1" * 28 + ser("prince_chapter1")
         + kls("CommentScriptLine", "Naninovel") + ser("prince_chapter1") + ser("Close up on the Queen avoiding eye contact.")
         + kls("PrintText") + ser("prince_chapter1") + ser("However...")
         + kls("PrintText") + ser("prince_chapter1") + ser("Your Majesty, We have arrived..") + ser("Guard")
         + kls("ModifyCharacter") + ser("prince_chapter1") + ser("Guard") + ser("BASE+BD,BASE/FC-")
         + kls("SetCustomVariable") + ser("prince_chapter1") + ser('chapterName="Day I"')
         + kls("AddChoice") + ser("prince_chapter1") + ser("Return to menu") + ser("prince_chapter1.Menu")
         + kls("PrintText") + ser("prince_chapter1") + ser("Yes"))
semua_n = P.unity_pindai_biner(raw_n, saring=False)
assert P.naninovel_aset(semua_n)
pilih_n, alasan_n = P.naninovel_pilih(semua_n)
assert [t for _, t in pilih_n] == ["However...", "Your Majesty, We have arrived..", "Return to menu", "Yes"], pilih_n
assert any("CommentScriptLine" in a for a in alasan_n.values()) and any("ModifyCharacter" in a for a in alasan_n.values())
# Inject: entri lama dari baris komentar/perintah ditolak, teks dialog disuntik
off = {t: o for o, u, t in semua_n}
lap8 = P.Laporan()
es8 = [({"file": "x::9", "path": f"b/{off['Close up on the Queen avoiding eye contact.']}",
         "original": "Close up on the Queen avoiding eye contact."}, "Sorot dekat Ratu."),
       ({"file": "x::9", "path": f"b/{off['Your Majesty, We have arrived..']}", "original": "Your Majesty, We have arrived.."},
        "Yang Mulia, kita sudah tiba.."),
       ({"file": "x::9", "path": f"b/{off['However...']}", "original": "However..."}, "Namun... [i]")]
baru8, n8 = P.mb_biner_ganti(raw_n, es8, lap8)
alasan8 = [a for _, _, a in lap8.dilewati]
assert n8 == 1 and b"Yang Mulia" in baru8 and b"Sorot dekat" not in baru8, (n8, alasan8)
assert any("Naninovel" in a for a in alasan8) and any("tanda skrip" in a for a in alasan8), alasan8
catat_n = []
P.catat_isi_aset(catat_n, "x::9", raw_n, [(f"b/{o}", t, "dialog", "", "") for o, t in pilih_n], None, alasan_n)
assert any("CommentScriptLine" in b for b in catat_n), catat_n
ok("Naninovel: hanya teks PrintText/AddChoice diambil (termasuk 'Yes'); komentar, perintah & id pembicara tidak")
# 16) Bundle besar: Inject hemat memori (hanya node yang berisi objek terjemahan dibuka; blok asli disalin apa adanya)
def ufs_buat(path, node_isi, versi=7, info_di_akhir=False, pad=True, blok=7):
    aliran = b"".join(d for _, d in node_isi)
    bl = [(len(aliran[k:k + blok]), len(aliran[k:k + blok]), 0x40) for k in range(0, len(aliran), blok)]
    info = b"\0" * 16 + _st.pack(">i", len(bl)) + b"".join(_st.pack(">IIH", u, c, f) for u, c, f in bl)
    off, nodes = 0, b""
    for nama, d in node_isi:
        nodes += _st.pack(">qqI", off, len(d), 4 if not nama.endswith(".resS") else 0) + nama.encode() + b"\0"
        off += len(d)
    info += _st.pack(">i", len(node_isi)) + nodes
    flags = (0x80 if info_di_akhir else 0) | (0x200 if pad else 0)
    k = b"UnityFS\0" + _st.pack(">I", versi) + b"5.x.x\0" + b"2021.3.1f1\0"
    k += _st.pack(">qIII", 0, len(info), len(info), flags)
    if versi >= 7:
        k += b"\0" * ((-len(k)) % 16)
    if not info_di_akhir:
        k += info
    if pad:
        k += b"\0" * ((-len(k)) % 16)
    isi = k + aliran + (info if info_di_akhir else b"")
    open(path, "wb").write(isi)


for akhir in (False, True):
    fb = os.path.join(R, f"data{int(akhir)}.unity3d")
    ufs_buat(fb, [("CAB-1", b"SERIAL-ASLI-111"), ("CAB-1.resS", b"TEKSTUR" * 9), ("CAB-2", b"SERIAL-DUA")],
             info_di_akhir=akhir)
    ub = P.UfsBundle(fb)
    assert [n[3] for n in ub.node] == ["CAB-1", "CAB-1.resS", "CAB-2"] and ub.node_serial() == [0, 2]
    assert ub.baca_node(0) == b"SERIAL-ASLI-111" and ub.baca_node(1) == b"TEKSTUR" * 9 and ub.baca_node(2) == b"SERIAL-DUA"
    fb2 = fb + ".baru"
    ub.tulis(fb2, {0: b"SERIAL-BARU-YANG-LEBIH-PANJANG-" * 3})
    ub2 = P.UfsBundle(fb2)
    assert ub2.baca_node(0) == b"SERIAL-BARU-YANG-LEBIH-PANJANG-" * 3 and ub2.baca_node(1) == b"TEKSTUR" * 9
    assert ub2.baca_node(2) == b"SERIAL-DUA" and os.path.getsize(fb2) == _st.unpack_from(">q", open(fb2, "rb").read(), 29)[0]


class _ObjR:
    def __init__(s, pid, raw): s.path_id, s.raw, s.type = pid, raw, type("T", (), {"name": "MonoBehaviour"})()
    def get_raw_data(s): return s.raw
    def set_raw_data(s, b): s.raw = b
    def read_typetree(s): raise ValueError("tanpa typetree")


class _FileR:
    def __init__(s, env): s.env = env
    def save(s, packer=None): return b"OBJ" + b"".join(_st.pack("<qI", o.path_id, len(o.raw)) + o.raw for o in s.env.objects)


class _EnvR:
    def __init__(s, data):
        assert data.startswith(b"OBJ")
        s.objects, p = [], 3
        while p < len(data):
            pid, n = _st.unpack_from("<qI", data, p)
            s.objects.append(_ObjR(pid, data[p + 12:p + 12 + n]))
            p += 12 + n
        s.file = _FileR(s)


def ser_env(objs):
    return b"OBJ" + b"".join(_st.pack("<qI", pid, len(r)) + r for pid, r in objs)


raw_mb = b"\1" * 28 + ser("Bab1") + ser("Hello there, my friend.")
fb = os.path.join(R, "besar.unity3d")
ufs_buat(fb, [("CAB-a", ser_env([(5, b"\1" * 40)])), ("CAB-a.resS", b"X" * 64), ("CAB-b", ser_env([(9, raw_mb)]))])
lama_u = P.unitypy
P.unitypy = lambda: type("U", (), {"load": staticmethod(lambda d: _EnvR(bytes(d)))})
try:
    o_kal = [o for o, u, t in P.unity_pindai_biner(raw_mb) if t == "Hello there, my friend."][0]
    lap9 = P.Laporan()
    tujuan = fb + ".kerja"
    shutil.copyfile(fb, tujuan)
    n9 = P.inject_bundle_ringan(fb, tujuan, {9: [({"file": "x::9", "path": f"b/{o_kal}", "original": "Hello there, my friend."},
                                                  "Halo, temanku.")],
                                              77: [({"file": "x::77", "path": "b/32", "original": "Hilang"}, "H")]},
                                lap9, "besar.unity3d")
finally:
    P.unitypy = lama_u
assert n9 == 1, (n9, lap9.dilewati)
ub9 = P.UfsBundle(tujuan)
assert b"Halo, temanku." in ub9.baca_node(2) and ub9.baca_node(1) == b"X" * 64 and ub9.baca_node(0) == ser_env([(5, b"\1" * 40)])
assert any("path_id 77" in a for _, _, a in lap9.dilewati), lap9.dilewati
ok("Unity: bundle besar diinject hemat memori (node per node, blok asli disalin, node baru di akhir)")

# 16a) Ambil teks: bundle yang lebih besar dari memori HP dibaca per file aset di dalamnya (bukan dilewati)
class _TipeP:
    def __init__(s, n): s.name = n
class _MBP:
    def __init__(s, pid, tree): s.path_id, s.tree, s.type = pid, tree, _TipeP("MonoBehaviour")
    def read_typetree(s): return s.tree
class _EnvP:
    def __init__(s, objs): s.objects = objs
dimuat = []
def _muat_p(d):
    d = bytes(d)
    dimuat.append(d[:6])
    assert d.startswith(b"OBJ"), "node .resS tidak dibuka"
    pid = _st.unpack_from("<q", d, 3)[0]
    return _EnvP([_MBP(pid, {"m_Name": f"Bab{pid}", "text": f"Line number {pid} of the story."})])
class _SrcP:
    def __init__(s, pr): s.daftar = [("assets/android.ab", [fb])]
    def bagian_bersih(s, b): return b
lama_p = (P.UnitySumber, P.unitypy, P.cek_memori_bundle, P.memori_tersedia)
P.UnitySumber = _SrcP
P.unitypy = lambda: type("U", (), {"load": staticmethod(_muat_p)})
P.cek_memori_bundle = lambda paths: (5 << 30, 3 << 30)
P.memori_tersedia = lambda: 4 << 30
pp = P.Proyek(os.path.join(R, "GamePerNode"))
pp.engine, pp.root, pp.kemasan = "UNITY", R, None
os.makedirs(pp.folder, exist_ok=True)
try:
    with contextlib.redirect_stdout(io.StringIO()) as kel:
        hasil_p = P.unity_ekstrak(pp)
    asli_p = {e["original"]: e["file"] for e in hasil_p}
    assert asli_p.get("Line number 9 of the story.") == "assets/android.ab::9", asli_p
    assert asli_p.get("Line number 5 of the story.") == "assets/android.ab::5", asli_p
    assert dimuat[:2] == [b"OBJ\x05\0\0", b"OBJ\t\0\0"] and "dibaca per bagian (2 file aset" in kel.getvalue(), dimuat
    #   satu node yang sendiri pun melebihi memori dilewati dengan keterangan; node lain tetap dibaca
    P.memori_tersedia = lambda: 60
    g = __import__("collections").Counter()
    ep = P._env_per_node([fb], "assets/android.ab", g)
    assert list(ep.objects) == [] and ep.terlewat == 2 and all("bagian ini sendiri terlalu besar" in k for k in g), g
    P.SET["unity_baca_per_bagian"] = False
    assert P._env_per_node([fb], "x", g) is None
finally:
    P.SET["unity_baca_per_bagian"] = True
    P.UnitySumber, P.unitypy, P.cek_memori_bundle, P.memori_tersedia = lama_p
ok("Unity: Ambil teks membaca bundle yang lebih besar dari memori HP per file aset di dalamnya (gambar/suara tidak dibuka)")

# 16b) CRC di <bundle>.manifest ikut diperbarui: hemat memori = CRC asli dilanjutkan dengan data tambahan
class _PrCrc:
    def __init__(s, asli): s.asli = asli
    def cadangkan(s, p): return s.asli.get(p, p)


fa = os.path.join(R, "crc_asli.bundle")
ufs_buat(fa, [("CAB-c", b"SERIAL-CRC-" * 40), ("CAB-c.resS", b"R" * 50)], blok=64)
crc_a = P.ufs_crc_aliran(fa)
assert crc_a == (__import__("zlib").crc32(b"SERIAL-CRC-" * 40 + b"R" * 50) & 0xFFFFFFFF), crc_a
fk = os.path.join(R, "kerja", "rh.bundle")
os.makedirs(os.path.dirname(fk), exist_ok=True)
man = "ManifestFileVersion: 0\r\nCRC: %d\r\nHashes:\r\n  AssetFileHash:\r\n" % crc_a
open(fa + ".manifest", "w", newline="").write(man)
open(fk + ".manifest", "w", newline="").write(man)
ub_c = P.UfsBundle(fa)
ub_c.tulis(fk, {0: b"SERIAL-BARU-" * 50})
P._UFS_TAMBAHAN[fk] = ub_c.awal_tambahan
prc = _PrCrc({fk: fa, fk + ".manifest": fa + ".manifest"})
with contextlib.redirect_stdout(io.StringIO()):
    assert P.unity_perbarui_crc_manifest(prc, [fk]) == 1
m_baru = open(fk + ".manifest", newline="").read()
assert m_baru == man.replace(str(crc_a), str(P.ufs_crc_aliran(fk))) and P.ufs_crc_aliran(fk) != crc_a, m_baru
# bundle kecil lewat cara biasa: dihitung penuh, dan manifest yang CRC-nya tidak cocok dengan bundle asli dibiarkan
P._UFS_TAMBAHAN.pop(fk, None)
open(fk + ".manifest", "w", newline="").write(man.replace(str(crc_a), "123"))
open(fa + ".manifest", "w", newline="").write(man.replace(str(crc_a), "123"))
with contextlib.redirect_stdout(io.StringIO()):
    assert P.unity_perbarui_crc_manifest(prc, [fk]) == 0
assert "CRC: 123" in open(fk + ".manifest").read()
open(fa + ".manifest", "w", newline="").write(man)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.unity_perbarui_crc_manifest(prc, [fk]) == 1
assert ("CRC: %d" % P.ufs_crc_aliran(fk)) in open(fk + ".manifest").read()
ok("Unity: CRC di berkas .manifest bundle diperbarui setelah Inject (dicek dulu dengan bundle asli)")


# 16c) objek bertypetree yang tidak bisa disimpan ulang persis seperti aslinya tidak diubah
class _ObjT:
    def __init__(s, pid, raw, ubah):
        s.path_id, s.raw, s.ubah, s.disetel = pid, raw, ubah, None
        s.type = type("T", (), {"name": "MonoBehaviour"})()
        s.assets_file = type("F", (), {"name": "CAB-t"})()
    def get_raw_data(s): return s.raw
    def set_raw_data(s, b): s.disetel = b
    def read_typetree(s): return {"m_Text": "Halo dunia yang luas."}
    def save_typetree(s, t):
        d = (s.raw + b"!" if s.ubah else s.raw) if t["m_Text"] == "Halo dunia yang luas." else t["m_Text"].encode()
        s.disetel = d
        return d


for ubah in (True, False):
    lap_t = P.Laporan()
    o_t = _ObjT(3, b"ASLI", ubah)
    et = {"file": "x::3", "path": "t/" + json.dumps(["m_Text"]), "original": "Halo dunia yang luas.", "sf": "CAB-t"}
    cek_t = P._ubah_objek_unity([o_t], {3: [(et, "Hello wide world.")]}, lap_t)[0]
    if ubah:
        assert not cek_t and o_t.disetel == b"ASLI" and any("persis" in a for _, _, a in lap_t.dilewati), lap_t.dilewati
    else:
        assert cek_t and o_t.disetel == b"Hello wide world." and not lap_t.dilewati, lap_t.dilewati
ok("Unity: objek yang tidak bisa disimpan ulang persis seperti aslinya dibiarkan (asli dipakai)")

# 16d) bundle yang berubah ukuran: angka ukuran asli di data game diganti; kode game hanya dilaporkan
raw_u = b"\0" * 4 + _st.pack("<q", 519725416) + b"\1" * 4 + _st.pack("<i", 519725416) + b"\2" * 3 + _st.pack("<i", 519725416)
baru_u, n_u = P.ganti_ukuran_biner(raw_u, [(519725416, 519800000)])
assert n_u == 2 and baru_u[4:12] == _st.pack("<q", 519800000) and baru_u[16:20] == _st.pack("<i", 519800000), n_u
assert baru_u[23:27] == _st.pack("<i", 519725416)            # tidak rata 4 byte: bukan angka, dibiarkan
kode = (_st.pack("<I", 0xD2800000 | (0x6168 << 5) | 3) + _st.pack("<I", 0xF2A00000 | (0x1EFA << 5) | 3)
        + _st.pack("<I", 0x52800000 | (0x6168 << 5) | 1) + b"\0" * 4)
assert P.hitung_movz_movk(b"\0" * 64 + kode, 519725416) == 1
kerja_u = os.path.join(R, "ukuran_game")
os.makedirs(os.path.join(kerja_u, "aa"), exist_ok=True)
open(os.path.join(kerja_u, "aa", "info.json"), "w").write('{"size": 519725416, "lain": 1519725416}')


class _PrU:
    root = folder = kerja_u
    def __init__(s): s.asli = {}
    def cadangkan(s, p):
        d = p + ".asli"
        if not os.path.exists(d):
            shutil.copyfile(p, d)
        return d


with contextlib.redirect_stdout(io.StringIO()) as out_u:
    assert P.unity_sesuaikan_ukuran(_PrU(), None, {}, [("rh2-native.bundle", 519725416, 519800000)]) == 1
assert open(os.path.join(kerja_u, "aa", "info.json")).read() == '{"size": 519800000, "lain": 1519725416}'
assert "519.725.416 -> 519.800.000" in out_u.getvalue(), out_u.getvalue()
os.remove(os.path.join(kerja_u, "aa", "info.json"))
with contextlib.redirect_stdout(io.StringIO()) as out_u:
    assert P.unity_sesuaikan_ukuran(_PrU(), None, {}, [("rh2-native.bundle", 519725416, 519800000)]) == 0
assert "tidak ditemukan di data game" in out_u.getvalue(), out_u.getvalue()
ok("Unity: angka ukuran asli bundle di data game ikut diganti; bila tidak ada, laporan menyebut kode game")

# 17) Unity: kunci/variabel engine dibedakan dari kalimat (kelompok aturan bawaan yang bisa diubah)
at0 = P.urai_aturan_unity("")
assert {"pengaturan_engine", "id_engine", "skrip_debug", "templat", "petunjuk", "label_ui", "kredit"} <= at0["kategori"]
assert "seruan" not in at0["kategori"]
at1 = P.urai_aturan_unity("skip: seruan\nambil: petunjuk\nskip: entah\n")
assert "seruan" in at1["kategori"] and "petunjuk" not in at1["kategori"] and at1["salah"] == ["skip: entah"], at1
assert P.periksa_aturan_unity("skip: seruan\nambil: templat\n") == (2, [])
kat_semua = set(P.KATEGORI_UNITY)
for t, k in [("ShowBacklog", "id_engine"), ("CameraLookX", "id_engine"), ("ToggleUI", "id_engine"),
             ("Reset global variables", "skrip_debug"), ("SCRIPT NAVIGATOR", "skrip_debug"),
             ("Printed text.", "templat"), ("Author Name", "templat"), ("1. Lorem Ipsum", "templat"), ("Day X", "templat"),
             ("Tap to procced to the next variation", "petunjuk"), ("Dismiss Prompt", "petunjuk"),
             ("Hmmff~\u2764!", "seruan"), ("*SLURP* *SLURP*", "seruan"), ("H-hmm...", "seruan"),
             ("Special Thanks", "kredit"), ("For Adults Only / \u00a9 Copyright 2021", "kredit")]:
    r = P.kategori_teks_unity(kat_semua, t)
    assert r and r.startswith(k), (t, r)
for t in ["However...", "Wait!", "Yes", "No", "Oh no.", "Deren?", "Lysa!!", "I'm here.", "Test the waters", "Tap",
          "Press on, soldier!", "Continue", "Font size:", "Voice volume:"]:
    assert P.kategori_teks_unity(kat_semua, t) is None, t
assert P.kategori_teks_unity(at0["kategori"], "Hmm...") is None          # seruan tidak bawaan
assert P.aturan_unity_tolak(at0, {"file": "a::1", "path": "b/40", "original": "ShowBacklog"}).startswith("id_engine")
assert P.aturan_unity_tolak(P.urai_aturan_unity("ambil: id_engine"), {"file": "a::1", "path": "b/40", "original": "ShowBacklog"}) is None
# aset tombol input: semua satu katanya nama aksi, kalimat di aset lain tetap diambil
es = [{"file": "d::5723", "path": f"b/{i}", "original": t} for i, t in enumerate(["Continue", "Pause", "Skip", "Rollback", "Submit"])]
es += [{"file": "d::5689", "path": "b/9", "original": "Continue"}, {"file": "d::5689", "path": "b/10", "original": "Skip"}]
kx = P.aturan_unity_konteks(at0, es)
assert all(id(e) in kx for e in es[:5]) and id(es[5]) not in kx and id(es[6]) not in kx, kx
assert P.aturan_unity_konteks(P.urai_aturan_unity("ambil: id_engine"), es) == {}
# game Naninovel: label menu pendek di luar skrip dilewati; kalimat UI & nama tokoh tetap diambil
ev = [{"file": "d::5689", "path": "b/9", "original": "Font size:", "vn": 1}]
for i, t in enumerate(["Font size:", "CG GALLERY", "Q. LOAD", "Voice ( Queen Priscilla )", "Unlocked via Prince's POV",
                       "Return to Title", "Thanks for playing! \nAnd to everyone", "You have unlocked the <b>Queen's POV</b>",
                       "Prince Deren"]):
    ev.append({"file": f"d::{6000 + i}", "path": "b/128", "original": t})
ev.append({"file": "d::5719", "path": "b/1764", "original": "Prince Deren", "kelas": "CharactersConfiguration"})
kv = P.aturan_unity_konteks(at0, ev)
lewat = {e["original"] for e in ev if id(e) in kv}
assert lewat == {"Font size:", "CG GALLERY", "Q. LOAD", "Voice ( Queen Priscilla )", "Unlocked via Prince's POV",
                 "Return to Title"}, lewat
assert id(ev[0]) not in kv                                                   # teks skrip cerita tetap diambil
assert not [e for e in ev if id(e) in P.aturan_unity_konteks(P.urai_aturan_unity("ambil: label_ui"), ev)]
assert not P.aturan_unity_konteks(at0, ev[1:])                              # bukan game Naninovel: label diambil
# letak: kelas skrip & nama aset
assert P.mb_letak_engine(None, "InputConfiguration", "Naninovel", "").startswith("pengaturan_engine")
assert P.mb_letak_engine(None, "AudioConfiguration", "Naninovel", "")
assert P.mb_letak_engine(None, "ManagedTextSetter", "Naninovel.UI", "")
assert P.mb_letak_engine(None, "TextMeshProUGUI", "TMPro", "") is None
assert P.mb_letak_engine(None, "CharactersConfiguration", "Naninovel", "") is None
assert P.mb_letak_engine(None, "RevealableTMProText", "Naninovel.UI", "") is None
assert P.mb_letak_engine(None, "Script", "Naninovel", "bab1", skrip_vn=True) is None
assert P.mb_letak_engine(None, "Script", "Naninovel", "debug", skrip_vn=True).startswith("skrip_debug")
assert P.mb_letak_engine(None, "", "", "chapter_test") and P.mb_letak_engine(None, "", "", "contest") is None
assert P.mb_letak_engine(set(), "InputConfiguration", "Naninovel", "debug") is None
raw_dbg = b"\0" * 28 + ser("debug") + ser("Return to menu")
assert P.mb_skrip_info(None, raw_dbg)[2] == "debug"


class _ObjD:
    path_id = 3
    type = type("T", (), {"name": "MonoBehaviour"})

    def __init__(s, raw):
        s.raw = raw

    def get_raw_data(s):
        return s.raw

    def set_raw_data(s, r):
        s.raw = r


od = _ObjD(raw_dbg)
o_m = [o for o, u, t in P.unity_pindai_biner(raw_dbg, saring=False) if t == "Return to menu"][0]
lap17 = P.Laporan()
P._ATURAN_INJECT[0] = at0
hasil17 = P._ubah_objek_unity([od], {3: [({"file": "x::3", "path": f"b/{o_m}", "original": "Return to menu"}, "Kembali")]}, lap17)
assert hasil17[3] == 0 and od.raw == raw_dbg and "skrip_debug" in lap17.dilewati[0][2], (hasil17, lap17.dilewati)
ok("Unity: kunci engine (tombol input, pengaturan, debug, templat) dibedakan dari kalimat; aturan bisa diubah")

# 18) Unity IL2CPP: pesan pustaka vs dialog game; Tipe, Assembly; contoh angka prefab; seruan satu kata
for t in ["' not found in type '", "Invalid Vector2 index!", "{0} is not blittable ({1})\n", ", PublicKeyToken=null",
          "A Unity Runtime error occurred!", "Deferred Pass", "page down", "Sequence contains no elements",
          "dddd, dd MMMM yyyy", "flex | none", "You must specify bindItem if makeItem is specified."]:
    assert P.teks_kode_pesan_engine(t), t
for t in ["I'm taking the train today to go see a friend.", "Hey, \u25cb\u25cb! You there?\nCan you come here?",
          "Affection Lv[!v*0]", "[!v*0] days left", "Number of creampies: ", "Come visit again!", "Living Room",
          "If you rest a bit, you'll feel better again!", "Height: [!v*0]cm", "Huh?"]:
    assert P.teks_kode_pesan_engine(t) is None, t
for t in ["Um\u2026\u2026", "Kyaa!!", "W-wait\u2026\u2026", "Hiya!"]:
    assert P.teks_kode_layak(t), t
assert not P.teks_kode_layak("null")
for t in ["gamectrl, Assembly-CSharp", "Door1, Assembly-CSharp", "Vector4\n", "Fonts & Materials/", "Liberation Sans",
          "Multiply with Mask"]:
    assert P.kategori_teks_unity(at0["kategori"], t), t
for t in ["Hello, World", "Yes, no-one knows", "Wait, Deren!"]:
    assert P.kategori_teks_unity(at0["kategori"], t) is None, t
e_lit = {"file": "m/global-metadata.dat::lit", "path": "s/9", "original": "Invalid index!"}
assert P.aturan_unity_tolak(at0, e_lit).startswith("pesan_engine")
assert P.aturan_unity_tolak(P.urai_aturan_unity("ambil: pesan_engine"), e_lit) is None
assert P.aturan_unity_tolak(at0, {"file": "x::5", "path": "b/40", "original": "Invalid index!"}) is None
en = [{"file": "m::lit", "path": "s/1", "original": "Affection Lv[!v*0]"},
      {"file": "m::lit", "path": "s/2", "original": " days left"},
      {"file": "l1::5", "path": "b/60", "original": "Affection Lv\u00a03"},
      {"file": "l1::6", "path": "b/60", "original": "2 days left"},
      {"file": "l1::7", "path": "b/60", "original": "Room 2"}]
kn = P.aturan_unity_konteks(at0, en)
assert id(en[2]) in kn and id(en[3]) in kn and id(en[4]) not in kn and id(en[0]) not in kn, kn
ok("Unity IL2CPP: pesan pustaka dilewati, dialog & seruan satu kata diambil; nama tipe & contoh angka prefab dilewati")
print("LULUS tes_inject_diam")
