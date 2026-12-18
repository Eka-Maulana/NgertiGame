"""Uji teks di kode Unity: (1) heap #US Assembly-CSharp*.dll (Mono): ekstrak, saringan, inject di tempat dan di blok
baru, verifikasi & pengembalian ke asli; (3) kata UI pendek di string literal IL2CPP.
Pakai: python tests/tes_unity_kode.py <folder_kerja>"""
import os, sys, struct, io, contextlib, shutil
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
print("LULUS")
