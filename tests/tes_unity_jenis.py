"""Uji aturan Unity pada tiga jenis game buatan sendiri (data uji kecil, tanpa aset game sungguhan):
(A) VN Naninovel: skrip cerita + aset tombol input + label menu, (B) IL2CPP: dialog di kode bercampur pesan pustaka
Unity/.NET, (C) UI biner: teks TMP, tombol UnityEvent dengan argumen nama scene, contoh angka prefab.
Pakai: python tests/tes_unity_jenis.py <folder_kerja>"""
import os, sys, shutil, struct
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
AT = P.urai_aturan_unity("")


def ok(m):
    print("  ok: " + m)


def ser(t):
    b = t.encode("utf-8")
    return struct.pack("<I", len(b)) + b + b"\0" * ((-len(b)) % 4)


def saring(entries):
    kx = P.aturan_unity_konteks(AT, entries)
    return [e for e in entries if not (P.aturan_unity_tolak(AT, e) or kx.get(id(e)))]


# ---------- (A) VN Naninovel ----------
def nani(kelas, *isi):
    return ser(kelas) + ser("Naninovel.Commands") + ser("Elringus.Naninovel.Runtime") + ser("bab1") + b"".join(ser(x) for x in isi)


raw_skrip = b"\0" * 28 + ser("bab1") + nani("PrintText", "Wait!") + nani("PrintText", "However...") + \
    nani("ModifyCharacter", "Queen.{q_default},BASE/FC>SAD") + nani("SetCustomVariable", "q_default=BASE+BD") + \
    nani("AddChoice", "Go to the castle") + nani("PrintText", "Tap to procced to the next variation")
semua = P.unity_pindai_biner(raw_skrip, saring=False)
assert P.naninovel_aset(semua)
dipilih = [t for _, t in P.naninovel_pilih(semua)[0]]
assert dipilih == ["Wait!", "However...", "Go to the castle", "Tap to procced to the next variation"], dipilih
es_a = [{"file": "data::10", "path": f"b/{i}", "original": t, "vn": 1} for i, t in enumerate(dipilih)]
es_a += [{"file": "data::20", "path": f"b/{i}", "original": t}
         for i, t in enumerate(["Continue", "Pause", "Skip", "ToggleUI", "ShowBacklog", "Rollback"])]
es_a += [{"file": f"data::{30 + i}", "path": "b/128", "original": t}
         for i, t in enumerate(["Font size:", "CG GALLERY", "Thanks for playing! See you next time!", "Printed text."])]
diambil_a = [e["original"] for e in saring(es_a)]
assert diambil_a == ["Wait!", "However...", "Go to the castle", "Thanks for playing! See you next time!"], diambil_a
ok("Game A (Naninovel): dialog & pilihan diambil; tombol input, label menu, petunjuk, teks contoh dilewati")

# Kalimat dialog berbyte aneh (ganti baris manual \v dari pengolah kata, kutip Windows-1252 0x92) dulu dilewati
# pemindai, sehingga satu baris tetap berbahasa asli di game ("There's still another one alive in here!").
def ser_b(b):
    return struct.pack("<I", len(b)) + b + b"\0" * ((-len(b)) % 4)


def nani_b(kelas, isi):
    return ser(kelas) + ser("Naninovel.Commands") + ser("Elringus.Naninovel.Runtime") + ser("bab1") + struct.pack("<ii", 7, 0) \
        + ser_b(isi) + b"\0" * 52 + ser("Guard")


raw_aneh = b"\0" * 28 + ser("bab1") + nani("Spawn", "ShakeCharacter", "Guard") \
    + nani_b("PrintText", b"There\x92s still another one alive in here!") \
    + nani_b("PrintText", b"Halt!\x0bWho goes there?") + nani_b("PrintText", "Your Highness!".encode()) \
    + b"\x05\0\0\0\x01\x02\x03\x04\x05\0\0\0"                                 # data biner: bukan teks
semua = P.unity_pindai_biner(raw_aneh, saring=False)
dipilih = [t for _, t in P.naninovel_pilih(semua)[0]]
assert dipilih == ["There\u2019s still another one alive in here!", "Halt!\nWho goes there?", "Your Highness!"], dipilih
o_aneh = next(o for o, t in P.naninovel_pilih(semua)[0] if t.startswith("There"))
u_aneh = next(u for o, u, t in semua if o == o_aneh)
raw_baru = P.unity_ganti_biner(raw_aneh, {o_aneh: (u_aneh, "Masih ada satu yang hidup di sini!")})
dipilih2 = [t for _, t in P.naninovel_pilih(P.unity_pindai_biner(raw_baru, saring=False))[0]]
assert dipilih2 == ["Masih ada satu yang hidup di sini!", "Halt!\nWho goes there?", "Your Highness!"], dipilih2
assert P._teks_longgar(b"\x01\x02\x03ab\x04\x05\x06 c") is None and P._teks_longgar(b"Halo\0dunia ini") is None
ok("Naninovel: kalimat berbyte kendali/kutip Windows-1252 ikut diambil dan bisa disuntik")

# String yang mulai tidak di kelipatan 4 (field 1 byte tanpa perataan sebelumnya): pindai ketat melompatinya
def nani_tak_rata(kelas, isi):
    b_ = isi.encode()
    awal = ser(kelas) + ser("Naninovel.Commands") + ser("Elringus.Naninovel.Runtime") + ser("bab1") + struct.pack("<ii", 7, 0) + b"\x01"
    s_ = struct.pack("<I", len(b_)) + b_
    return awal + s_ + b"\0" * ((-(len(awal) + len(s_))) % 4) + b"\0" * 52 + ser("Guard")


raw_tr = b"\0" * 28 + ser("bab1") + nani("Spawn", "ShakeCharacter", "Guard") \
    + nani_tak_rata("PrintText", "There\u2019s still another one alive in here!") + nani_b("PrintText", "Your Highness!".encode())
assert len(raw_tr) % 4 == 0
semua = P.unity_pindai_biner(raw_tr, saring=False)
pilih_tr = P.naninovel_pilih(semua)[0]
assert [t for _, t in pilih_tr] == ["There\u2019s still another one alive in here!", "Your Highness!"], pilih_tr
o_tr, u_tr = next((o, u) for o, u, t in semua if t.startswith("There"))
assert o_tr % 4 == 1
for baru in ("Masih ada satu yang hidup di sini!", "Ada lagi!", "Masih ada satu lagi yang hidup!!"):
    raw_tr2 = P.unity_ganti_biner(raw_tr, {o_tr: (u_tr, baru)})
    assert len(raw_tr2) % 4 == 0
    assert [t for _, t in P.naninovel_pilih(P.unity_pindai_biner(raw_tr2, saring=False))[0]] == [baru, "Your Highness!"], baru
ok("Naninovel: kalimat yang mulai tidak di kelipatan 4 ikut diambil dan disuntik dengan perataan yang benar")

# catatan aset: parameter PrintText tanpa huruf ditulis apa adanya, dan PrintText tanpa kalimat diberi hex byte mentah
raw_d = b"\0" * 28 + ser("bab1") + nani_b("PrintText", "\u2026\u2026!?".encode()) + nani_b("PrintText", "Halo semua di sini".encode())
semua_d = P.unity_pindai_biner(raw_d, saring=False)
pilih_d, alasan_d = P.naninovel_pilih(semua_d)
isi_d = [(f"b/{o}", v, "dialog", "", "") for o, v in pilih_d]
log_d = []
P.catat_isi_aset(log_d, "data::7", raw_d, isi_d, None, alasan_d)
assert any("Naninovel PrintText: kode" in x and "\\u2026" in x for x in log_d), log_d
hex_d = [x for x in log_d if "periksa: PrintText tanpa kalimat" in x]
assert len(hex_d) == 1 and bytes.fromhex(hex_d[0].rsplit(" | ", 1)[1]).endswith(b"\0" * 52), hex_d
assert any("diambil | Halo semua di sini" in x for x in log_d), log_d
ok("catatan aset: PrintText tanpa kalimat ditulis beserta byte mentahnya")

# Byte asli The Queen (catatan aset uji.206): sesudah nama skrip ada int 61 dan int 1, lalu panjang 41 (byte 0x29 = ')')
# dan kalimatnya. Pindai lama membaca [1][')' + padding] sebagai string ")" sehingga panjang asli tertelan dan kalimat
# Guard tidak pernah diambil.
hx = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "the_queen_printtext_guard.hex")).read().strip()
asli_q = bytes.fromhex(hx)[4:]                       # mulai di panjang string "Guard" (parameter Spawn)
raw_q = b"\0" * 28 + ser("bab1") + ser("Spawn") + ser("Naninovel.Commands") + ser("Elringus.Naninovel.Runtime") \
    + ser("prince_chapter1") + ser("ShakeCharacter") + asli_q + ser("Guard")
semua_q = P.unity_pindai_biner(raw_q, saring=False)
pilih_q, alasan_q = P.naninovel_pilih(semua_q)
assert [t for _, t in pilih_q] == [" There's still another one alive in here!"], (pilih_q, alasan_q)
o_q, u_q = next((o, u) for o, u, t in semua_q if "alive" in t)
raw_q2 = P.unity_ganti_biner(raw_q, {o_q: (u_q, " Masih ada satu yang hidup di sini!")})
assert [t for _, t in P.naninovel_pilih(P.unity_pindai_biner(raw_q2, saring=False))[0]] == [" Masih ada satu yang hidup di sini!"]
assert raw_q2[o_q - 8:o_q] == raw_q[o_q - 8:o_q]                    # int 61 & 1 sebelum kalimat tidak tersentuh
# string satu huruf sungguhan tetap terbaca
assert [t for _, _, t in P.unity_pindai_biner(b"\0" * 28 + ser("A") + ser("Halo dunia ini"), saring=False)] == ["A", "Halo dunia ini"]
ok("Naninovel The Queen: kalimat sesudah angka kecil tidak lagi tertelan string palsu satu huruf")

# ---------- (B) IL2CPP: dialog di kode bercampur pesan pustaka ----------
def meta_buat(lits, versi=29):
    tbl, dat = b"", b""
    for t in lits:
        b = t.encode()
        tbl += struct.pack("<II", len(b), len(dat))
        dat += b
    H = 0x100
    h = struct.pack("<Ii", P.IL2CPP_MAGIC, versi) + struct.pack("<IIII", H, len(tbl), H + len(tbl), len(dat))
    return h + b"\0" * (H - len(h)) + tbl + dat


pustaka = ["' not found in type '", "Invalid Vector2 index!", "{0} is not blittable ({1})\n", ", PublicKeyToken=null",
           "A Unity Runtime error occurred!", "Sequence contains no elements", "Deferred Lighting Pass",
           "dddd, dd MMMM yyyy", "flex | none", "The operation has timed out.", "Universal Render Pipeline/Lit",
           "Assertion failed", "Texture '{0}' is not readable.", "page down"]
game = ["Good morning! Did you sleep well?", "Hey, \u25cb\u25cb! You there?\nCan you come here for a sec?",
        "Affection Lv[!v*0]", "[!v*0] days left", "Number of hugs: ", "Kyaa!!", "W-wait\u2026\u2026", "Living Room",
        "Not enough stamina!", "Thank you!"]
lits = sorted(pustaka + game)
pr = P.Proyek(os.path.join(R, "GameB"))
pr.engine = "UNITY"
md = os.path.join(pr.folder, "assets", "bin", "Data", "Managed", "Metadata")
os.makedirs(md)
open(os.path.join(md, "global-metadata.dat"), "wb").write(meta_buat(lits))
pr.root = os.path.join(pr.folder, "assets")
es_b = P.il2cpp_ekstrak(pr)
diambil_b = sorted(e["original"] for e in saring(es_b))
assert diambil_b == sorted(game), (sorted(set(game) - set(diambil_b)), sorted(set(diambil_b) - set(game)))
lolos = saring(es_b)
for e in lolos:
    e["translation"] = "ID: " + e["original"] if "[!v" not in e["original"] else e["original"].replace("Affection", "Kasih")
lap = P.Laporan()
assert P.il2cpp_inject(pr, lolos, lap) == 1, lap.dilewati
_, hasil = P.il2cpp_literal_baca(open(os.path.join(md, "global-metadata.dat"), "rb").read())
d = dict(hasil)
assert all(d[i] == t for i, t in enumerate(lits) if t in pustaka), "pesan pustaka tidak boleh berubah"
assert d[lits.index("Good morning! Did you sleep well?")].startswith("ID: ")
ok("Game B (IL2CPP): %d dialog diambil, %d pesan pustaka Unity/.NET tidak tersentuh" % (len(game), len(pustaka)))

# ---------- (C) UI biner: TMP, tombol UnityEvent, contoh angka prefab ----------
raw_tmp = b"\0" * 28 + ser("") + b"\0" * 96 + ser("Open the shop")
panggil = ser("shopctrl, Assembly-CSharp") + ser("LoadScene") + struct.pack("<i", 5) + struct.pack("<iq", 0, 0) + \
    ser("UnityEngine.Object, UnityEngine") + struct.pack("<if", 0, 0.0) + ser("Living Room") + struct.pack("<ii", 0, 2)
raw_btn = b"\0" * 28 + ser("") + b"\0" * 8 + struct.pack("<i", 1) + panggil
semua_btn = P.unity_pindai_biner(raw_btn, saring=False)
arg = P.unity_event_argumen(raw_btn, semua_btn)
o_scene = [o for o, _, t in semua_btn if t == "Living Room"][0]
assert arg == {o_scene}, (arg, semua_btn)
lap_c = P.Laporan()
baru, n = P.mb_biner_ganti(raw_btn, [({"file": "l1::7", "path": f"b/{o_scene}", "original": "Living Room"}, "Ruang Tamu")], lap_c)
assert n == 0 and baru == raw_btn and "UnityEvent" in lap_c.dilewati[0][2], lap_c.dilewati
o_tmp = [o for o, _, t in P.unity_pindai_biner(raw_tmp) if t == "Open the shop"][0]
baru, n = P.mb_biner_ganti(raw_tmp, [({"file": "l1::6", "path": f"b/{o_tmp}", "original": "Open the shop"}, "Buka toko")], P.Laporan())
assert n == 1 and b"Buka toko" in baru
es_c = [{"file": "l1::6", "path": f"b/{o_tmp}", "original": "Open the shop"},
        {"file": "l1::8", "path": "b/60", "original": "Affection Lv\u00a03"},
        {"file": "l1::9", "path": "b/60", "original": "2 days left"},
        {"file": "l1::11", "path": "b/60", "original": "Room 2"},
        {"file": "l1::12", "path": "b/40", "original": "shopctrl, Assembly-CSharp"},
        {"file": "l1::13", "path": "b/40", "original": "Vector4\n"},
        {"file": "m::lit", "path": "s/1", "original": "Affection Lv[!v*0]"},
        {"file": "m::lit", "path": "s/2", "original": " days left"}]
diambil_c = [e["original"] for e in saring(es_c)]
assert diambil_c == ["Open the shop", "Room 2", "Affection Lv[!v*0]"], diambil_c
ok("Game C (UI biner): teks TMP diambil; argumen UnityEvent (nama scene), nama tipe, contoh angka prefab dilewati")

# ---------- kalimat pendek yang dulu terlewat ----------
for t in ["B-but...", "M-mother...", "Hmm....", "However...", "Done."]:
    assert P._teks_layak_biner(t), t
for t in ["x-axis", "level_2", "Y-yes", "OnClick"]:
    assert not P._teks_layak_biner(t), t
for t in ["Um\u2026\u2026", "Kyaa!!", "W-wait\u2026\u2026", "Hiya!", "B-but..."]:
    assert P.teks_kode_layak(t), t
assert "Text" in P.KELAS_TEKS_UI and "TextMeshProUGUI" in P.KELAS_TEKS_UI
ok("Kalimat pendek: gagap & seruan satu kata (B-but..., Kyaa!!, Um……) diambil, id satu kata tetap dilewati")
print("LULUS tes_unity_jenis")
