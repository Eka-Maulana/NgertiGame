"""Asisten perbaikan di RPG Maker MZ: satu uji memilah semua teks, teks utama tersimpan sebelum uji, uji berhenti sungguhan di
batas waktu / tombol Lewati uji, hasil gagal diingat, notetag dicek dengan regex plugin, dan error game dikenali.
Pakai: python tests/tes_asisten_rpgm.py <folder_kerja>"""
import contextlib, io, json, os, shutil, sys, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_TES"] = "1"
os.environ["PENERJEMAH_ROOT"] = R
import penerjemah as P  # noqa: E402
P.muat_pengaturan()
P.SET["ai_pilah"] = False
P.folder_log_hp = lambda: os.path.join(R, "log")
punya_regex = P.inti_rust(paksa=True) is not None and P.inti_rust().ada("js_regex")


def diam(fn, *a):
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        h = fn(*a)
    return h, b.getvalue()


# ---------------------------------------------------------------- 1. batas waktu & lewati
def muter():
    with P.timpa_set({"asisten_bahasa_lain": True}):
        while True:
            try:
                sum(range(500))
            except Exception:                      # pembaca engine sering menelan Exception: uji tetap harus berhenti
                pass


set0, t0 = dict(P.SET), time.time()
assert P.uji_berbatas(muter, time.time() + 0.4) == (None, "waktu")
assert time.time() - t0 < 2 and P.SET == set0 and not P._TIMPA_SET and P.uji_asisten_kini() is None
lihat = []
threading.Timer(0.3, lambda: lihat.append((P.uji_asisten_kini(), P.lewati_uji_asisten()))).start()
assert P.uji_berbatas(muter, time.time() + 30, {"no": 1, "dari": 3, "nama": "x"}) == (None, "lewati")
assert lihat == [({"no": 1, "dari": 3, "nama": "x"}, True)] and P.SET == set0
assert P.uji_berbatas(lambda: 7, time.time() + 5) == (7, "") and P.lewati_uji_asisten() is False
for _ in range(300):                               # selesai tepat saat dihentikan: pengecualian tidak bocor ke luar
    h = P.uji_berbatas(lambda: time.sleep(0.0005), time.time() + 0.0005)
    assert h in ((None, ""), (None, "waktu")), h
time.sleep(0.05)


def batal():
    P.BERHENTI.set()
    raise KeyboardInterrupt


try:
    P.uji_berbatas(batal, time.time() + 5)
    raise AssertionError("Hentikan tertelan")
except KeyboardInterrupt:
    P.BERHENTI.clear()
print("  ok: uji berhenti di batas waktu dan lewat tombol Lewati uji; pengaturan kembali, Hentikan tetap jalan")

# ---------------------------------------------------------------- 2. game MZ dengan notetag yang hanya dikenal pluginnya
KOSONG = {"switch1Valid": False, "switch1Id": 1, "switch2Valid": False, "switch2Id": 1, "variableValid": False, "variableId": 1,
          "variableValue": 0, "selfSwitchValid": False, "selfSwitchCh": "A", "itemValid": False, "itemId": 1, "actorValid": False, "actorId": 1}
PLUGIN = r"""/*:
 * @target MZ
 * @plugindesc keterangan
 */
(() => {
  const baca = function(item) {
    if (item.note.match(/<Catatan:([^>]+)>/i)) this.drawText(RegExp.$1, 0, 0);
    if (item.note.match(/<Khusus:(花[^>]*)>/)) this.drawText(RegExp.$1, 0, 0);
  };
  Window_Help.prototype.ambil = function(item) { baca.call(this, item); if (item.meta.Khusus) this.setText(item.meta.Khusus); };
})();
"""


def buat(nama, khusus=3):
    g = os.path.join(R, nama)

    def t(p, o):
        p = os.path.join(g, p); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(o if isinstance(o, str) else json.dumps(o, ensure_ascii=False))
    teks = lambda i: f"これは{'一二三四五六七八九十'[i % 10]}{'甲乙丙丁'[i // 10]}番目の道具の説明です。"
    daf = [{"code": 101, "indent": 0, "parameters": ["", 0, 0, 2, "花子"]}]
    for i in range(12):
        daf.append({"code": 401, "indent": 0, "parameters": [f"今日はいい天気ですね。{'一二三四五六七八九十百千'[i]}"]})
    t("data/Map001.json", {"displayName": "", "data": [0] * 54, "width": 3, "height": 3, "note": "",
                           "events": [None, {"id": 1, "name": "EV1", "note": "", "x": 0, "y": 0, "pages": [
                               {"conditions": KOSONG, "list": daf + [{"code": 0, "indent": 0, "parameters": []}], "trigger": 0, "image": {}}]}]})
    t("data/MapInfos.json", [None, {"id": 1, "name": "MAP1"}])
    t("data/CommonEvents.json", [None])
    t("data/Items.json", [None] + [{"id": i + 1, "name": f"品{i}", "description": "", "note": f"<Catatan:{teks(i)}>"} for i in range(20)]
      + [{"id": 21 + i, "name": f"花{i}", "description": "", "note": f"<Khusus:花の{teks(30 + i)}>"} for i in range(khusus)])
    for f in ("Actors", "Classes", "Skills", "Weapons", "Armors", "Enemies", "States", "Troops", "Animations", "Tilesets"):
        t(f"data/{f}.json", [None])
    t("data/System.json", {"gameTitle": "uji", "switches": [""], "variables": [""], "terms": {"basic": [], "commands": [], "params": [], "messages": {}},
                           "locale": "ja_JP", "armorTypes": [], "elements": [], "equipTypes": [], "skillTypes": [], "weaponTypes": [], "currencyUnit": "G"})
    t("js/plugins/Keterangan.js", PLUGIN)
    t("js/plugins/Menu.js", "(() => {\n  const judul = PluginManager.parameters('Menu')['Judul'];\n  Scene_Menu.prototype.x = function() { return judul.y.z; };\n})();\n")
    t("js/plugins.js", "var $plugins =\n" + json.dumps([
        {"name": "Keterangan", "status": True, "description": "", "parameters": {}},
        {"name": "Menu", "status": True, "description": "", "parameters": {"Judul": "これはメニューの題名です。"}}], ensure_ascii=False) + ";")
    for f in ("rmmz_core", "rmmz_managers", "rmmz_objects", "rmmz_scenes", "rmmz_sprites", "rmmz_windows", "main"):
        t(f"js/{f}.js", "// inti\n")
    t("img/pictures/Foo.png", "x")
    t("index.html", "<html><body><script src='js/main.js'></script></body></html>"); t("package.json", {"name": "x"})
    return P.siapkan_game(g)


asli_coba, hitung = P.UjiSalinan.coba, []


def coba(s, a, b):
    hitung.append(b)
    teks = P.muat_entries(pr)
    assert teks and len([e for e in teks["entries"] if e["kind"] == "dialog"]) >= 1, "teks utama belum tersimpan saat uji"
    return asli_coba(s, a, b)


P.UjiSalinan.coba = coba
pr = buat("Uji1")
_, log = diam(P.aksi_ekstrak, pr)
es = P.muat_entries(pr)["entries"]
note = [e for e in es if P.NOTE_SEP in e["path"]]
assert "Uji 1 dari" in log and len(hitung) == 1, (len(hitung), log[-1500:])
assert sum("@@Catatan@@" in e["path"] for e in note) == 20, (len(note), log[-1500:])
if punya_regex:
    assert not [e for e in note if "@@Khusus@@" in e["path"]], [e["path"] for e in note]
    assert len(P.resep_set_game(pr)["asisten_kecuali"]) == 3 and "3 teks yang tidak terbaca lagi" in log
    print("  ok: satu uji memilah 23 notetag: 20 dipakai, 3 yang tidak akan dikenali plugin disisihkan; teks utama sudah tersimpan sebelum uji")
# proses kedua: resep dipakai langsung, tanpa uji lagi
hitung.clear()
pr = P.siapkan_game(pr.folder)
_, log = diam(P.aksi_ekstrak, pr)
assert not hitung and len(P.muat_entries(pr)["entries"]) == len(es), (len(hitung), log[-800:])

# Inject: terjemahan yang membuat plugin tidak membaca tagnya dilewati, yang lain masuk
if punya_regex:
    pn = P.pola_note_mv(pr)
    lama = "<Kind:3>\n<Nama:花子>"
    cek = lambda pola, lama, isi, tl: P.note_cek_plugin([P._POLA_META, (pola, "gi", "")], lama, lama.replace(isi, tl), isi, tl)
    assert any(x[2] == "catatan" for x in pn), pn
    assert cek(r"<Nama:\s*(.+?)>", lama, "花子", "Hanako Mori") == ""
    assert cek(r"<Nama:([^\s>]+)>", lama, "花子", "Hanako Mori") != ""
    assert cek(r"<(\w+):(\w+)>", lama, "花子", "Hanako") == ""              # pola umum yang tadinya tidak membaca tag ini
    assert cek(r"<Nama:(.+?),(\d+)>", "<Nama:花子,3>", "花子,3", "Hanako,3") == ""
    assert cek(r"<Nama:(.+?),(\d+)>", "<Nama:花子,3>", "花子,3", "Hanako,4") != ""
    data = [None, {"note": "<Nama:花子>"}]
    lap = P.Laporan()
    P.mv_terapkan(data, [(P.entri("Items.json", "1/note@@Nama@@0", "花子", "database"), "Hanako Mori")], lap, [(r"<Nama:([^\s>]+)>", "", "nama")])
    assert data[1]["note"] == "<Nama:花子>" and "plugin game" in lap.dilewati[0][2], lap.dilewati
    print("  ok: notetag hasil terjemahan dicek dengan regex plugin sebelum ditulis")

# ---------------------------------------------------------------- 3. waktu habis / Hentikan: teks utama tetap ada
pr = buat("Uji2")
P.UjiSalinan.coba = lambda s, a, b: muter()
P.SET["asisten_batas_detik"] = 1.0
t0 = time.time()
_, log = diam(P.aksi_ekstrak, pr)
assert time.time() - t0 < 12 and "batas waktunya habis" in log, log[-900:]
assert sum(e["kind"] == "dialog" for e in P.muat_entries(pr)["entries"]) >= 1
k = [k for k in P._kartu_semua() if k.get("folder") == pr.folder]
assert k and any(s.get("kode") == "note_teks" for s in k[0]["saran"]), k
assert not P._json_aman(os.path.join(P.dir_asisten(pr), "uji_gagal.json"), {})        # kehabisan waktu bukan berarti resepnya gagal
assert not os.path.exists(os.path.join(R, "_uji_asisten"))
P.SET["asisten_batas_detik"] = 150


def henti(s, a, b):
    raise KeyboardInterrupt


pr = buat("Uji3")
P.UjiSalinan.coba = henti
try:
    diam(P.aksi_ekstrak, pr)
    raise AssertionError("tidak berhenti")
except KeyboardInterrupt:
    pass
assert sum(e["kind"] == "dialog" for e in P.muat_entries(pr)["entries"]) >= 1 and P.alasan_ambil_ulang(pr)
print("  ok: waktu uji habis atau dihentikan -> teks utama tetap tersimpan, sisanya menjadi saran")

# ---------------------------------------------------------------- 4. hasil gagal diingat walau aplikasi diperbarui
pr, hitung = buat("Uji4"), []
P.UjiSalinan.coba = lambda s, a, b: hitung.append(1) or {"ok": False, "sebab": "sengaja", "baru": []}
diam(P.aksi_ekstrak, pr)
n, versi = len(hitung), P.VERSI
assert n >= 1
P.VERSI = "9999.01.01-z"
diam(P.aksi_ekstrak, P.siapkan_game(pr.folder))
assert len(hitung) == n, "diuji ulang padahal game dan cara kerjanya sama"
P.VERSI_UJI_ASISTEN += 1
diam(P.aksi_ekstrak, P.siapkan_game(pr.folder))
assert len(hitung) > n
P.VERSI, P.UjiSalinan.coba = versi, asli_coba
print("  ok: uji yang gagal tidak diulang walau aplikasi diperbarui, kecuali cara kerja asisten berubah")

# ---------------------------------------------------------------- 5. error RPG Maker di Game macet
pr = buat("Uji5")
pr.__dict__["_asisten_coba"] = None
diam(P.aksi_ekstrak, pr)


def isi(pr, ubah):
    d = P.muat_entries(pr)
    for e in d["entries"]:
        e["translation"] = ubah(e) or e.get("translation") or ""
    P.simpan_teks(pr, d)
    diam(P.aksi_inject, pr, None)


def macet(teks):
    p = os.path.join(R, "log.txt")
    open(p, "w", encoding="utf-8").write(teks)
    return diam(P.pulihkan_dari_log, pr, p)


tl = {"n": 0}
isi(pr, lambda e: "Foto Bunga" if e["original"] == "品1" else "Ini kalimat hasil terjemahan." if P.NOTE_SEP in e["path"] or e["kind"] == "dialog" else "")
assert "Ini kalimat hasil terjemahan." in open(os.path.join(pr.root, "data", "Items.json"), encoding="utf-8").read()
h, _ = macet("Error: Failed to load: img/pictures/Foto%20Bunga.png\n    at Function.ImageManager.isReady (js/rmmz_managers.js:1)\n")
assert any("nama file" in x for x in h["tindakan"]), h
assert next(e for e in P.muat_entries(pr)["entries"] if e["original"] == "品1")["translation"] == "品1"
h, _ = macet("gagal memuat IMG https://localhost/img/pictures/foo.png\n")
assert not h["tindakan"] and h["saran"] == "TIDAK_BISA" and "Foo.png" in h["luar"], h
h, _ = macet("LoadError: img/pictures/x\nFailed to load: img/pictures/TidakAda.png\n")
assert not h["tindakan"] and "tidak ada di folder game" in h["luar"], h
n_note = lambda: sum(P.NOTE_SEP in e["path"] and e["translation"] not in ("", e["original"]) for e in P.muat_entries(pr)["entries"])
assert n_note() >= 20
h, _ = macet("TypeError: Cannot read properties of undefined (reading 'x')\n    at baca (https://localhost/js/plugins/Keterangan.js:8:12)\n")
assert any("Keterangan" in x and "notetag" in x for x in h["tindakan"]) and n_note() == 0, h
# parameter plugin yang diterjemahkan
d = P.muat_entries(pr)
next(e for e in d["entries"] if e["file"] == "js/plugins.js" and e["path"] == "1/Judul")["translation"] = "Judul menu"
P.simpan_teks(pr, d)
h, _ = macet("Uncaught TypeError: Cannot read property 'z' of undefined\n    at Scene_Menu.x (js/plugins/Menu.js:3:60)\n")
assert any("Menu" in x and "parameter" in x for x in h["tindakan"]), h
# skrip yang rusak
if P.js_cek("var a = ;"):
    rusak = os.path.join(pr.root, "js", "plugins", "Menu.js")
    pr.cadangkan(rusak)
    open(rusak, "w", encoding="utf-8").write("(() => {\n  const a = 'x'y';\n})();\n")
    h = {"tindakan": []}
    P._pulih_rpgm_sintaks(pr, h)
    assert ("Menu.js rusak (baris 2:" if punya_regex else "Menu.js rusak") in h["tindakan"][0], h
assert [x[0] for x in P.diagnosa_macet("SyntaxError: Unexpected token u in JSON at position 0\n at JSON.parse\n at js/plugins/Menu.js:2:3")][0] == "rpgm_plugin"
print("  ok: Game macet mengenali file gagal dimuat, galat di plugin, dan skrip rusak RPG Maker")
print("LULUS tes_asisten_rpgm")
