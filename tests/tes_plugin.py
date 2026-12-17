"""Uji plugin engine: daftar & gabungan daftar jauh, peta ganti paket, dan (bila templat tersedia) APK EasyRPG nyata.
Pakai: python tests/tes_plugin.py <folder_kerja>
  NGERTI_TES_EASYRPG=<path easyrpg.apk>  pakai berkas lokal
  NGERTI_TES_UNDUH=1                     unduh dari alamat resmi (dicek SHA-256) - dipakai CI"""
import os, sys, io, json, zipfile, shutil, subprocess, contextlib
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
unduh = os.environ.get("NGERTI_TES_UNDUH") == "1"
if not unduh:
    os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
subprocess.run([sys.executable, os.path.join(D, "buat_sampel.py"), R], capture_output=True, check=True)
import penerjemah as P
P.muat_pengaturan()

# daftar: bawaan + plugin/daftar.json (format jauh) digabung; id aneh ditolak
dj = json.load(open(os.path.join(os.path.dirname(D), "plugin", "daftar.json"), encoding="utf-8"))
assert dj["plugin"]["easyrpg"]["sha256"] == P.PLUGIN_BAWAAN["easyrpg"]["sha256"], "daftar.json & bawaan harus sama"
os.makedirs(P.DIR_PLUGIN, exist_ok=True)
P.simpan_json(os.path.join(P.DIR_PLUGIN, "daftar.json"), {"plugin": {"baru": {"nama": "Baru", "jenis": "pemutar_luar", "engine": ["X"], "paket": "a.b"},
                                                                     "../jahat": {"nama": "x"}}})
d = P.daftar_plugin(segarkan=not unduh)
assert "baru" in d and "../jahat" not in d and d["easyrpg"]["jenis"] == "templat_apk" and not d["easyrpg"]["terpasang"]
assert [v["id"] for v in P.plugin_untuk("KIRIKIRI", "pemutar_luar")] == ["kirikiroid2"]
os.remove(os.path.join(P.DIR_PLUGIN, "daftar.json")); P._PLUGIN_CACHE["data"] = None
pt = P.peta_ganti_paket(["org.e.p", "org.e.p.InitActivity", "org.e.p.fileprovider", "org.e.p.androidx-startup",
                         "org.e.p.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION", "org.e.p.sub.Kelas", ".app.Kelas", ".png"], "org.e.p", "com.oct.x")
assert pt == {"org.e.p": "com.oct.x", "org.e.p.fileprovider": "com.oct.x.fileprovider", "org.e.p.androidx-startup": "com.oct.x.androidx-startup",
              "org.e.p.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION": "com.oct.x.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION",
              ".app.Kelas": "org.e.p.app.Kelas"}, pt
try:
    P.pasang_plugin("joiplay"); raise SystemExit("pemutar luar tidak boleh diunduh")
except ValueError:
    pass
print("  ok: daftar plugin, gabungan daftar jauh, peta paket")

src = os.environ.get("NGERTI_TES_EASYRPG")
if not unduh and not (src and os.path.isfile(src)):
    print("LULUS tes_plugin (tanpa templat EasyRPG: uji APK dilewati)")
    sys.exit(0)
tpl = P.pasang_plugin("easyrpg", None if unduh else src)
assert P.plugin_terpasang("easyrpg") == tpl
pr = P.siapkan_game(os.path.join(R, "Rm2kGame"))
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    P.aksi_apk_easyrpg(pr, {"nama": "Petualangan Uji", "rtp": ""})
print(buf.getvalue()[-500:])
hasil = P.file_apk_easyrpg(pr)
if not os.path.exists(hasil):
    hasil = hasil[:-4] + "_belum_ditandatangani.apk"          # CI tanpa apksigner
assert os.path.exists(hasil), "APK tidak dibuat"
with zipfile.ZipFile(hasil) as z:
    nama = set(z.namelist())
    man = z.read("AndroidManifest.xml")
    st = P.axml_string(man)
    paket = P.nama_paket_game(pr.nama)
    assert paket in st and "org.easyrpg.player" not in st and "Petualangan Uji" in st
    assert paket + ".fileprovider" in st and "org.easyrpg.player.player.EasyRpgPlayerActivity" in st
    assert not any(n.startswith("lib/x86") for n in nama) and any(n.startswith("lib/arm64-v8a/") for n in nama)
    g = zipfile.ZipFile(io.BytesIO(z.read("assets/game.zip")))
    assert "RPG_RT.ldb" in g.namelist() and b"Encoding=" in g.read("RPG_RT.ini")
    ik = P.ganti_ikon_apk(z, man, b"")
    assert ik and all(z.read(p)[:8] == b"\x89PNG\r\n\x1a\n" for p in ik)
ok, masalah, _r = P.verifikasi_apk(hasil, harus_bertanda=hasil == P.file_apk_easyrpg(pr))
assert ok, masalah
assert P.hapus_plugin("easyrpg") > 0 and P.plugin_terpasang("easyrpg") is None
print("LULUS tes_plugin (APK EasyRPG: paket, label, game.zip, ikon, ARM saja)")
