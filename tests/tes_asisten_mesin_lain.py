"""Uji Asisten yang macet di engine selain RPG Maker MV/MZ (Ren'Py, KiriKiri, TyranoScript, RGSS, Godot, NScripter, Artemis, Twine):
batas waktu dan tombol Lewati uji harus menghentikannya, teks utama tetap tersimpan, dan file game tidak berubah."""
import contextlib
import hashlib
import io
import os
import shutil
import sys
import tempfile
import threading
import time

R = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="asisten_lain_")
sys.argv = [sys.argv[0], R]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_asisten as SA  # noqa: E402

P = SA.P
# engine -> (contoh game, resep). Godot sudah dibaca penuh oleh pembacanya sendiri, jadi uji resepnya hanya jalan bila pengguna
# menekan "Terapkan & coba" (paksa).
MESIN = {"RENPY": ("naskah json", "berkas_teks", None), "KIRIKIRI": ("tag", "tag_teks", None), "TYRANO": ("nama pembicara di macro", "tag_teks", None),
         "RGSS": ("notetag Ace", "note_teks", None), "GODOT": ("properti skrip buatan", "gd_properti", {"asisten_gd_kunci": ["judul"]}),
         "NSCRIPTER": ("perintah judul bab", "ns_perintah", None), "ARTEMIS": ("tag telop", "art_tag", None),
         "TWINE": ("makro say", "tw_makro", None), "GAMEMAKER": ("kode tag sudut", "gm_longgar", None),
         "BGI": ("BgiGame GBK", "enkoding", None)}


def sidik(g):
    h = {}
    for a, _, fs in os.walk(g):
        for f in fs:
            h[os.path.relpath(os.path.join(a, f), g)] = hashlib.sha1(open(os.path.join(a, f), "rb").read()).hexdigest()
    return h


def macet(*_a, **_k):
    while True:
        try:
            sum(range(500))
        except Exception:                              # pembaca engine sering menelan Exception
            pass


def jalan(k, no, cara, paksa):
    g = os.path.join(R, f"g{no}_{cara}")
    k["buat"](g)
    pr = P.siapkan_game(g)
    if paksa:
        pr._asisten_coba = [paksa]
    asli = P.ekstrak_engine
    dicoba = []

    def ekstrak(p, *a):
        if "_uji_asisten" in os.path.abspath(p.folder) or "_uji_asisten" in os.path.abspath(p.root):
            dicoba.append(1)
            macet()
        return asli(p, *a)
    b, stop = io.StringIO(), threading.Event()

    def penekan():
        while not stop.wait(0.05):
            if dicoba and P.uji_asisten_kini():
                time.sleep(0.2)
                P.lewati_uji_asisten()
                return
    P.SET["asisten_batas_detik"] = 1.5 if cara == "waktu" else 60
    if cara == "lewati":
        threading.Thread(target=penekan, daemon=True).start()
    awal, t0 = sidik(g), time.time()
    P.ekstrak_engine = ekstrak
    try:
        with contextlib.redirect_stdout(b):
            P.aksi_ekstrak(pr)
    finally:
        P.ekstrak_engine = asli
        stop.set()
    return pr, P.muat_entries(pr)["entries"], b.getvalue(), time.time() - t0, awal == sidik(g), len(dicoba)


def skrip_hexen(teks):
    isi = bytes(12) + b"_beginrp" + bytes(8)
    for t in teks:
        isi += t + b"SS"
    return isi + b"\5\0" * 4


def cek_hexenhaus():
    """Ruang teks tetap: huruf S tidak boleh menjadi pemisah baris, tanda penutup tidak ikut terpotong, GBK/Big5 tidak terbelah."""
    b, _ = P._hx_muat("「Selamat siang, Sakura!」", 40)
    d = skrip_hexen([b, "学校へ行く".encode("cp932") + b"\1\2"])
    t = [x[2].rstrip() for x in P.hx_pindai(d)]
    assert t[:2] == ["「Ｓelamat siang, Ｓakura!」", "学校へ行く"], t
    b, panjang = P._hx_muat("「Aku akan pergi ke sekolah Besok」", 24, "」")
    assert panjang and len(b) == 24 and b.decode("cp932").rstrip().endswith("」"), b
    b, panjang = P._hx_muat("Halo", 24, "」")
    assert not panjang and b.decode("cp932").rstrip() == "Halo", b
    for teks in ("「Halo!」", "「Selamat pagi」", "「Kita bertemu di depan toko」", "Kita bertemu di depan toko besok", "「Ya"):
        for n in range(14, 46, 2):                      # apa pun panjangnya, kalimatnya terbaca lagi dan tandanya utuh
            b, _ = P._hx_muat(teks, n, "」")
            t = P.hx_pindai(skrip_hexen([b, "「次」".encode("cp932")]))
            assert len(b) == n and len(t) == 3 and t[1][2] == "「次」", (teks, n, b, t)
            assert t[0][2].rstrip().endswith("」") == (teks.endswith("」") or len(teks.encode("cp932")) > n - 2), (teks, n, t)
    for enc, teks in (("gbk", ["你有没有听到外面的声音？", "村子就在山的后面。"]), ("big5", ["你有沒有聽到外面的聲音？", "村子就在山的後面。"])):
        with P.timpa_set({"asisten_enkoding": enc}):
            d = skrip_hexen([x.encode(enc) + (b"" if x[-1] in "」。" else b"\1\2") for x in teks])
            assert [x[2] for x in P.hx_pindai(d)][:2] == teks, (enc, P.hx_pindai(d))
    assert P._hx_pisah("Ｈｅｌｌｏ　ｔｈｅｒｅ．")[1] == "Hello there."
    print("  ok: HexenHaus huruf S, tanda penutup, GBK/Big5, dan huruf lebar")


if __name__ == "__main__":
    cek_hexenhaus()
    lama = P.SET.get("asisten_batas_detik")
    try:
        for no, (mesin, (nama, resep, set_k)) in enumerate(MESIN.items()):
            k = next(x for x in SA.KASUS if x["engine"] == mesin and x["sebab"] == resep and (x["id"] == nama or nama == "tag"))
            for cara in ("waktu", "lewati"):
                pr, es, log, t, sama, n = jalan(k, no, cara, (resep, set_k) if set_k else None)
                kata = "batas waktunya habis" if cara == "waktu" else "dilewati"
                assert pr.engine == mesin, (pr.engine, mesin)
                assert n, (mesin, cara, "uji salinan tidak berjalan", log[-900:])
                assert f"Uji {kata}" in log or f"dihentikan: {kata}" in log, (mesin, cara, log[-900:])
                assert t < 15 and len(es) >= 1 and sama, (mesin, cara, t, len(es), sama)
                assert P.uji_asisten_kini() is None and not P._TIMPA_SET and not P.ASISTEN_JALAN[0], (mesin, cara)
                assert not os.path.exists(os.path.join(R, "_uji_asisten")), (mesin, cara)
                kartu = [x for x in P._kartu_semua() if x.get("folder") == pr.folder]
                assert kartu and (resep == "enkoding" or any(s.get("kode") == resep for s in kartu[0]["saran"])), (mesin, cara, kartu)
                print(f"  ok: {mesin:<10} {cara:<7} {len(es)} teks utama tersimpan, {t:.1f} dtk")
    finally:
        P.SET["asisten_batas_detik"] = lama
        shutil.rmtree(R, ignore_errors=True)
    print("LULUS: uji Asisten yang macet berhenti di engine lain, teks utama aman")
