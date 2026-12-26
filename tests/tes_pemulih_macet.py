"""T3: pencatat log di APK hasil (provider + dex) dan pemulih game macet dari log.
Pakai: python tests/tes_pemulih_macet.py <folder_kerja>"""
import os, sys, shutil, io, contextlib, json, struct, zipfile
R = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ng_pemulih"); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
os.environ["EXTERNAL_STORAGE"] = os.path.join(R, "hp")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
NS = "http://schemas.android.com/apk/res/android"


def axml(paket, provider=False):
    """Manifest biner kecil tapi lengkap: namespace android, resource map, manifest/application/activity."""
    strings = ["name", "exported", "label"] + (["authorities"] if provider else []) + \
        ["android", NS, "manifest", "package", paket, "application", "Game", "activity", "Main"]
    rmap = [0x01010003, 0x01010010, 0x01010001] + ([0x01010018] if provider else [])
    if provider:
        strings += ["provider", "x.FileProvider", paket + ".fp"]
    S = strings.index
    isi, offs = bytearray(), []
    for s_ in strings:
        offs.append(len(isi))
        b = s_.encode()
        isi += bytes([len(s_), len(b)]) + b + b"\0"
    while len(isi) % 4:
        isi += b"\0"
    s_start = 28 + 4 * len(strings)
    pool = struct.pack("<HHIIIIII", 0x0001, 28, s_start + len(isi), len(strings), 0, 0x100, s_start, 0) + \
        struct.pack(f"<{len(strings)}I", *offs) + bytes(isi)
    res = struct.pack("<HHI", 0x0180, 8, 8 + 4 * len(rmap)) + struct.pack(f"<{len(rmap)}I", *rmap)

    def mulai(nama, attrs):
        ext = struct.pack("<IIHHHHHH", 0xFFFFFFFF, S(nama), 20, 20, len(attrs), 0, 0, 0)
        for ns, an, v in attrs:
            ext += struct.pack("<IIIHBBI", ns, S(an), S(v), 8, 0, 0x03, S(v))
        return struct.pack("<HHIII", 0x0102, 16, 16 + len(ext), 1, 0xFFFFFFFF) + ext

    def akhir(nama):
        return struct.pack("<HHIII", 0x0103, 16, 24, 1, 0xFFFFFFFF) + struct.pack("<II", 0xFFFFFFFF, S(nama))
    nsc = struct.pack("<HHIII", 0x0100, 16, 24, 1, 0xFFFFFFFF) + struct.pack("<II", S("android"), S(NS))
    nse = struct.pack("<HHIII", 0x0101, 16, 24, 1, 0xFFFFFFFF) + struct.pack("<II", S("android"), S(NS))
    badan = nsc + mulai("manifest", [(0xFFFFFFFF, "package", paket)]) + mulai("application", [(S(NS), "label", "Game")])
    if provider:
        badan += mulai("provider", [(S(NS), "name", "x.FileProvider"), (S(NS), "authorities", paket + ".fp")]) + akhir("provider")
    badan += mulai("activity", [(S(NS), "name", "Main")]) + akhir("activity") + akhir("application") + akhir("manifest") + nse
    return struct.pack("<HHI", 0x0003, 8, 8 + len(pool) + len(res) + len(badan)) + pool + res + badan


def elemen(man):
    d = P.axml_string(man)
    return [(n, {hex(k): (d[v[2]] if v[1] == 3 else v[2]) for k, v in a.items()}) for _p, _h, n, a, _k in P._axml_elemen(man)]


# 1) sisip provider: tanpa atribut authorities (indeks string digeser) dan dengan
for ada in (False, True):
    m0 = axml("com.contoh.game", provider=ada)
    m1 = P.axml_sisip_provider(m0, P.KELAS_PENCATAT, "com.contoh.game.ngertilog")
    el = elemen(m1)
    nama = [n for n, _ in el]
    assert nama == ["manifest", "application"] + (["provider"] if ada else []) + ["activity", "provider"], nama
    prov = el[-1][1]
    assert prov == {"0x1010003": P.KELAS_PENCATAT, "0x1010010": 0, "0x1010018": "com.contoh.game.ngertilog",
                    "0x101001a": 1000}, prov
    assert el[1][1] == {"0x1010001": "Game"} and el[-2 if not ada else 3][1]["0x1010003"] == "Main", el
    if ada:
        assert el[2][1]["0x1010018"] == "com.contoh.game.fp"
    assert P.axml_paket(m1) == "com.contoh.game" and struct.unpack_from("<I", m1, 4)[0] == len(m1)
print("  ok: <provider> pencatat disisipkan ke manifest biner (atribut lama & indeks string tetap benar)")

# 2) _bangun_wadah memasang pencatat ke APK utama; templat pembungkus hanya diganti authority-nya
pb = os.path.join(R, "pembungkus.apk")
with zipfile.ZipFile(pb, "w") as z:
    z.writestr("classes.dex", b"dex\n035\0" + b"Lcom/oneclick/pembungkus/Pencatat;" + b"\0" * 40)
os.environ["OCT_PEMBUNGKUS"] = pb
game = os.path.join(R, "game.apk")
with zipfile.ZipFile(game, "w") as z:
    z.writestr("AndroidManifest.xml", axml("com.contoh.game"))
    z.writestr("classes.dex", b"dex-asli")
    z.writestr("classes2.dex", b"dex-asli-2")
def bangun(out):
    with zipfile.ZipFile(game) as z, contextlib.redirect_stdout(io.StringIO()):
        P.zip_tulis_rapi(out, P._bangun_wadah(z, {}, {}))
    with zipfile.ZipFile(out) as z:
        return z.namelist(), z.read("AndroidManifest.xml")


nama, man = bangun(os.path.join(R, "hasil.apk"))
assert "classes3.dex" in nama and P.KELAS_PENCATAT in P.axml_string(man), nama
P.SET["pencatat_log"] = False
nama, man = bangun(os.path.join(R, "hasil2.apk"))
assert "classes3.dex" not in nama and P.KELAS_PENCATAT not in P.axml_string(man)
P.SET["pencatat_log"] = True
print("  ok: APK hasil diberi classes3.dex + provider pencatat; bisa dimatikan di pengaturan")

# 3) diagnosis log: ukuran bundle, kunci, Ren'Py
LOG = """12-26 03:40:17.510 23313 23331 E Unity   : IOException: Content unpack was incomplete
12-26 03:40:17.510 23313 23331 E Unity   :   at RH2BundleResourceProvider.EnsureBundle () [0x00000] in <000>:0
12-26 03:40:18.000 23313 23331 E Unity   : KeyNotFoundException: The given key 'Bawaan' was not present in the dictionary.
"""
d = P.diagnosa_macet(LOG)
assert [k for k, _j, _m in d] == ["ukuran"], d
es = [{"original": "Default", "translation": "Bawaan"}, {"original": "Settings", "translation": "Pengaturan"},
      {"original": "bg_1", "translation": "latar_1"}]
assert P._entri_dipakai_sebagai_kunci(es, LOG) == [0]
assert P._entri_dipakai_sebagai_kunci(es, "E/x: Failed to load: img/pictures/latar_1.png") == [2]
assert P.diagnosa_macet('  File "game/script.rpy", line 12, in script\nException: x')[0][0] == "renpy"
# pesan galat game yang ikut diterjemahkan tetap dikenali (log RH2: 'Ekstraksi konten tidak lengkap')
es_t = [{"original": "Content unpack was incomplete", "translation": "Ekstraksi konten tidak lengkap"}]
log_t = "E Unity   : IOException: Ekstraksi konten tidak lengkap\n  at RH2BundleResourceProvider.EnsureBundle ()"
assert not P.diagnosa_macet(log_t) and P.diagnosa_macet(P.log_ke_asli(log_t, es_t))[0][0] == "ukuran"
assert P.teks_kode_pesan_engine("Content unpack was incomplete")
log_n = ("E Unity   : UnobservedTaskException:System.NullReferenceException: Object reference not set to an instance of an object.\n"
         "E Unity   :   at Naninovel.CameraManager.LoadServiceStateAsync (Naninovel.SettingsStateMap stateMap) [0x00000]")
assert [k for k, _, _ in P.diagnosa_macet(log_n)] == ["unity_mulai"]
es_s = [{"file": "a", "path": "1", "original": "x", "translation": "y"}]
s1 = P._sidik_terjemahan(es_s); es_s[0]["translation"] = "z"
assert s1 != P._sidik_terjemahan(es_s)
assert P._bundle_berubah.__doc__
print("  ok: log dikenali (ukuran bundle, teks dipakai sebagai kunci, nama file, baris Ren'Py)")

# 4) alur pemulih: log otomatis dari Download/NgertiGame -> aturan ketat + penanda bersama + teks kunci dikembalikan
SKRIP = ["*start", "[cm]", "【アリス】「おはよう」[p]", "@cm"]
g = os.path.join(R, "KagGame"); os.makedirs(os.path.join(g, "scenario"))
open(os.path.join(g, "krkr.exe"), "wb").write(b"MZ")
P.xp3_tulis(os.path.join(g, "data.xp3"), {"image/bg.png": b"\x89PNG..."})
with open(os.path.join(g, "scenario", "first.ks"), "wb") as f:
    f.write(b"\xff\xfe" + "\r\n".join(SKRIP).encode("utf-16-le"))
pr = P.siapkan_game(g)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr)
data = P.muat_entries(pr)
for e in data["entries"]:
    e["translation"] = e["original"].replace("おはよう", "Bawaan")
P.simpan_teks(pr, data)
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_inject(pr, None)
paket = P.paket_game(pr)[0]
os.makedirs(P.folder_log_hp())
with open(os.path.join(P.folder_log_hp(), f"log_{paket}.txt"), "w") as f:
    f.write(LOG.replace("'Bawaan'", "'【アリス】「Bawaan」'"))
assert P.cari_log_game(pr) == [os.path.join(P.folder_log_hp(), f"log_{paket}.txt")]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    h = P.pulihkan_dari_log(pr)
assert P.aturan_aman(pr).get("ukuran_ketat") is True, buf.getvalue()
assert "RH2BundleResourceProvider" in P.pustaka_macet().get("penanda_ukuran", [])
assert any("dipakai kode game" in t for t in h["tindakan"]), h
e = P.muat_entries(pr)["entries"][0]
assert e["translation"] == e["original"] and e["tanda"] == "kunci" and e["aman_asli"] == "kunci"
hasil = open(os.path.join(g, "scenario", "first.ks"), "rb").read()[2:].decode("utf-16-le")
assert "おはよう" in hasil and "Bawaan" not in hasil
# tanpa penyebab yang terbaca: langkah aman bertahap
with open(os.path.join(P.folder_log_hp(), f"log_{paket}.txt"), "w") as f:
    f.write("12-26 03:40:17.510 1 2 I Unity : loading...\n")
with contextlib.redirect_stdout(io.StringIO()):
    h2 = P.pulihkan_dari_log(pr)
assert P.aturan_aman(pr).get("langkah_aman") == len(P._LANGKAH_AMAN) and not h2["tindakan"], (h2, P.aturan_aman(pr))
with contextlib.redirect_stdout(io.StringIO()):
    assert P.batalkan_langkah_aman(pr) >= 1
e = P.muat_entries(pr)["entries"][0]
assert e.get("tanda") != "kunci" and "Bawaan" in e["translation"], e
# ukuran sudah dijaga tetapi game tetap menolak (RH2: pemuat memeriksa isi bundle): bundle + manifest memakai asli
b = os.path.join(g, "rh2", "rh2-native.bundle"); os.makedirs(os.path.dirname(b))
open(b, "wb").write(b"UnityFS\0asli-asli"); open(b + ".manifest", "w").write("CRC: 111\n")
pr.cadangkan(b); pr.cadangkan(b + ".manifest")
open(b, "wb").write(b"UnityFS\0ubah-ubah"); open(b + ".manifest", "w").write("CRC: 222\n")
assert P._bundle_berubah(pr) == ["rh2/rh2-native.bundle"]
with open(os.path.join(P.folder_log_hp(), f"log_{paket}.txt"), "w") as f:
    f.write("E Unity   : IOException: Content unpack was incomplete\n  at RH2BundleResourceProvider.EnsureBundle () [0x0]\n")
with contextlib.redirect_stdout(io.StringIO()):
    h3 = P.pulihkan_dari_log(pr)
assert "rh2/rh2-native.bundle" in P.aturan_aman(pr).get("file_asli", []), (h3, P.aturan_aman(pr))
assert open(b, "rb").read() == b"UnityFS\0asli-asli" and open(b + ".manifest").read() == "CRC: 111\n"
print("  ok: tombol Game macet membaca log sendiri, menjaga ukuran, menyimpan penanda, mengembalikan teks kunci & Inject ulang")

# 5) game lain dengan pemuat yang sama otomatis 'ketat'
g2 = os.path.join(R, "Lain"); os.makedirs(os.path.join(g2, "Data", "Managed"))
open(os.path.join(g2, "Data", "Managed", "Assembly-CSharp.dll"), "wb").write(b"MZ..RH2BundleResourceProvider..")
pr2 = P.Proyek(g2)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.unity_penanda_ketat(pr2) is True
assert P.aturan_aman(pr2)["ukuran_ketat"] is True
assert "RH2BundleResourceProvider" in P.pustaka_macet().get("penanda_cek_isi", [])
g3 = os.path.join(R, "Lain2"); os.makedirs(os.path.join(g3, "Data", "Managed"))
open(os.path.join(g3, "Data", "Managed", "Assembly-CSharp.dll"), "wb").write(b"MZ..RH2BundleResourceProvider..")
pr3 = P.Proyek(g3)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.unity_penanda_cek_isi(pr3) is True
b3 = os.path.join(g3, "Bundles", "ui.bundle"); os.makedirs(os.path.dirname(b3))
open(b3, "wb").write(b"UnityFS\0asli"); pr3.cadangkan(b3); open(b3, "wb").write(b"UnityFS\0ubah")
pr3.engine = "UNITY"
with contextlib.redirect_stdout(io.StringIO()):
    assert P.terapkan_file_asli(pr3) == 1
assert open(b3, "rb").read() == b"UnityFS\0asli" and "Bundles/ui.bundle" in P.aturan_aman(pr3)["file_asli"]
print("  ok: pemuat yang memeriksa isi bundle dikenali di game lain -> bundle terpisah otomatis memakai asli")

# 6) galat yang tidak dikenal aturan bawaan: AI memilih tindakan dari daftar -> dijalankan; terbukti berhasil
#    (pola galat hilang di log berikutnya) -> disimpan di pustaka, game lain langsung diperbaiki tanpa AI
LOG_AI = "E Unity   : InvalidDataException: Hash128 does not match for ui_assets.bundle\n  at Foo.Loader.Check ()\n"
ub = os.path.join(g, "aa", "ui_assets.bundle"); os.makedirs(os.path.dirname(ub))
open(ub, "wb").write(b"UnityFS\0asli"); pr.cadangkan(ub); open(ub, "wb").write(b"UnityFS\0ubah")
f_log = os.path.join(P.folder_log_hp(), f"log_{paket}.txt")
open(f_log, "w").write(LOG_AI)
os.environ["PENERJEMAH_TES_MACET"] = ("PENYEBAB: Game memeriksa hash bundle UI.\nTINDAKAN: FILE_ASLI\nARGUMEN: aa/ui_assets.bundle\n"
                                      "POLA: Hash128 does not match for ui_assets.bundle\nPENJELASAN: Pakai bundle asli.")
with contextlib.redirect_stdout(io.StringIO()):
    h4 = P.pulihkan_dari_log(pr)
assert h4["ai"] and h4["ai"]["tindakan"] == "FILE_ASLI", h4
assert "aa/ui_assets.bundle" in P.aturan_aman(pr)["file_asli"] and open(ub, "rb").read() == b"UnityFS\0asli"
assert P.aturan_aman(pr)["riwayat_ai"][-1]["hasil"] == "dicoba"
open(f_log, "w").write("I Unity : loading...\n")                    # game jalan lagi: galat itu hilang
os.environ["PENERJEMAH_TES_MACET"] = ""
with contextlib.redirect_stdout(io.StringIO()):
    P.pulihkan_dari_log(pr)
assert P.aturan_aman(pr)["riwayat_ai"][-1]["hasil"] == "berhasil"
bel = P.pustaka_macet()["aturan_belajar"]
assert bel[-1]["pola"] == "Hash128 does not match for ui_assets.bundle" and bel[-1]["tindakan"] == "FILE_ASLI", bel
g4 = os.path.join(R, "Lain3"); os.makedirs(os.path.join(g4, "aa"))
pr4 = P.Proyek(g4); pr4.engine = pr.engine
u4 = os.path.join(g4, "aa", "ui_assets.bundle")
open(u4, "wb").write(b"UnityFS\0asli"); pr4.cadangkan(u4); open(u4, "wb").write(b"UnityFS\0ubah")
h5 = {"temuan": [], "tindakan": []}
with contextlib.redirect_stdout(io.StringIO()):
    assert P._diagnosa_belajar(pr4, [], LOG_AI, h5) is True       # tanpa AI (jawaban AI kosong)
assert P.aturan_aman(pr4)["file_asli"] == ["aa/ui_assets.bundle"], P.aturan_aman(pr4)
# tindakan yang gagal (pola masih ada) tidak diulang; saran tanpa mengubah file tidak Inject ulang
h6 = {"temuan": [], "tindakan": []}
with contextlib.redirect_stdout(io.StringIO()):
    P._diagnosa_belajar(pr4, [], LOG_AI, h6)
assert P.aturan_aman(pr4)["riwayat_ai"][-1]["hasil"] == "gagal"
os.environ["PENERJEMAH_TES_MACET"] = "PENYEBAB: Simpanan lama rusak.\nTINDAKAN: HAPUS_DATA\nARGUMEN: -\nPOLA: -\nPENJELASAN: -"
with contextlib.redirect_stdout(io.StringIO()):
    assert P._diagnosa_belajar(pr4, [], "E Unity : SerializationException: save corrupted xyz\n", {"temuan": [], "tindakan": []}) is False
assert P._parse_ai_macet("TINDAKAN: rm -rf /\nARGUMEN: x")["TINDAKAN"] == ""
assert P._pola_layak("0x0000007a 0x00ff12", "0x0000007a 0x00ff12") is None and P._pola_layak("tidak ada di log sama sekali", "x") is None
os.environ.pop("PENERJEMAH_TES_MACET")
print("  ok: AI memilih tindakan aman dari log tak dikenal; perbaikan yang terbukti dipakai ulang di game lain tanpa AI")

# 7) peringatan file terkunci + saran bahasa sumber (Unity, pemuat memeriksa isi bundle)
g5 = os.path.join(R, "Multi"); os.makedirs(g5)
pr5 = P.Proyek(g5); pr5.engine = "UNITY"
P.aturan_aman_ubah(pr5, cek_isi=True, cek_isi_dicek=True)
en = [{"file": "Bundles/story.bundle::5", "path": f"s{i}", "kind": "dialog",
       "original": f"Another day, another pile of paperwork number {i}."} for i in range(30)]
en += [{"file": "bin/Data/data.unity3d::1", "path": f"m{i}", "kind": "dialog", "original": f"Open the main menu now {i}"}
       for i in range(5)]
jp = [{"file": "bin/Data/data.unity3d::2", "path": f"j{i}", "kind": "dialog", "original": f"また書類の山だ…その{i}"}
      for i in range(40)]
P.SET["bahasa_sumber"] = "Inggris"
with contextlib.redirect_stdout(io.StringIO()):
    h7 = P.cek_file_terkunci(pr5, en + jp)
assert h7 and h7["saran"] == "Jepang" and h7["terkunci"] == 30 and h7["bisa"] == 5, h7
assert "日本語" in h7["pesan"] and h7["judul"] and h7["pilih"] == "Inggris"
with contextlib.redirect_stdout(io.StringIO()):
    h8 = P.cek_file_terkunci(pr5, en)                                 # game satu bahasa
assert h8 and h8["saran"] is None and "tidak punya bahasa lain" in h8["pesan"], h8
with contextlib.redirect_stdout(io.StringIO()):
    P.simpan_cek_bahasa(pr5, en + jp)
assert P.baca_json(os.path.join(pr5.kerja, "cek_bahasa.json"))["saran"] == "Jepang"
P.SET["bahasa_sumber"] = "Jepang"
with contextlib.redirect_stdout(io.StringIO()):
    assert P.cek_file_terkunci(pr5, en + jp) is None                  # sumber sudah di file aman
P.SET["bahasa_sumber"] = "otomatis"
print("  ok: teks sumber di bundle yang dikunci game -> peringatan + saran slot bahasa lain yang aman")
print("LULUS tes_pemulih_macet")
