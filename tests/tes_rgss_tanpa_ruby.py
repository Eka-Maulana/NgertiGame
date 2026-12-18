"""Uji RPG Maker XP/VX/VX Ace tanpa Ruby (rgss_python.py).
Data contoh di tests/data/rgss dibuat dengan Ruby asli (VX Ace UTF-8, XP biner UTF-8, XP Shift_JIS), dan
harapan_ruby.json berisi hasil skrip Ruby lama untuk data itu (data dibuat ulang dengan tests/data/rgss/buat.rb). Jalur Python wajib memberi hasil yang sama,
menulis ulang file yang tidak disentuh persis byte demi byte, dan alur aplikasi (ekstrak -> inject -> verifikasi)
harus jalan tanpa Ruby. Bila Ruby terpasang, hasilnya juga dibandingkan langsung dengan skrip Ruby.
Pakai: python tests/tes_rgss_tanpa_ruby.py <folder_kerja>"""
import os, sys, json, shutil, io, contextlib, subprocess

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "rgss")


def FILE(d):
    return sorted(f for f in os.listdir(d) if not f.startswith(("Scripts", "MapInfos")))


def terjemah_uji(e):
    t = "TL " + e["original"].replace("こんにちは", "halo")
    if e["path"].endswith("/dialogue"):
        t += "\nbaris2\nbaris3\nbaris4\nbaris5"
    return t


if __name__ == "__main__":
    R = os.path.abspath(sys.argv[1]); os.environ["PENERJEMAH_ROOT"] = R; os.environ["PENERJEMAH_TES"] = "1"
    os.makedirs(R, exist_ok=True)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import penerjemah as P
    P.muat_pengaturan()
    assert P.SET.get("rgss_mesin") == "python"
    lulus = []

    def ok(nama):
        lulus.append(nama)
        print("  ok:", nama)

    har = json.load(open(os.path.join(D, "harapan_ruby.json"), encoding="utf-8"))
    tmp = os.path.join(R, "_tmp")
    os.makedirs(tmp, exist_ok=True)

    # 1. bolak-balik Marshal: file yang tidak disentuh ditulis ulang persis sama
    for v in ("vxa", "xp", "sj"):
        for f in os.listdir(os.path.join(D, v)):
            src = os.path.join(D, v, f)
            P.rgss_tulis(os.path.join(tmp, "rt"), P.rgss_muat(src))
            assert open(os.path.join(tmp, "rt"), "rb").read() == open(src, "rb").read(), (v, f)
    ok("Marshal dibaca & ditulis ulang identik byte demi byte (VX Ace, XP, Shift_JIS)")

    # 2. ekstrak & inject sama dengan skrip Ruby lama
    for v in ("vxa", "xp", "sj"):
        xp, d = v != "vxa", os.path.join(D, v)
        files = FILE(d)
        for ek in (False, True):
            h = P.rgss_jalankan_python({"mode": "ekstrak", "xp": xp, "maks": 0, "ekstra": ek,
                                        "jobs": [{"src": os.path.join(d, f)} for f in files]})
            assert not h["errors"], h["errors"]
            assert h["entries"] == har[f"{v}/ekstrak/{ek}"], (v, ek)
            per = {}
            for e in h["entries"]:
                per.setdefault(e["file"], {})[e["path"]] = [e["original"], terjemah_uji(e)]
            jobs = [{"src": os.path.join(d, f), "dst": os.path.join(tmp, f), "tl": per.get(f, {})} for f in files]
            b = P.rgss_jalankan_python({"mode": "inject", "xp": xp, "maks": 4, "ekstra": ek, "jobs": jobs})
            assert not b["errors"] and b["dipakai"] == har[f"{v}/inject/{ek}"]["dipakai"], (v, ek, b)
            c = P.rgss_jalankan_python({"mode": "ekstrak", "xp": xp, "maks": 0, "ekstra": ek,
                                        "jobs": [{"src": os.path.join(tmp, f)} for f in files]})
            assert [{k: x for k, x in e.items() if k != "file"} for e in c["entries"]] == har[f"{v}/inject/{ek}"]["ulang"], (v, ek)
            assert P.rgss_verifikasi_python([[os.path.join(d, f), os.path.join(tmp, f), f] for f in files]) == []
    ok("ekstrak, inject (kotak dipecah 4 baris), Comment & Script event: hasil sama dengan Ruby")
    ent = har["vxa/ekstrak/True"]
    assert any(e["path"].endswith("/dialogue") and e.get("wajah") for e in ent)
    assert any("/script_aman/" in e["path"] for e in ent) and any(e["path"].endswith("/comment") for e in ent)
    assert not any(e["original"] == "<タグ>" for e in ent)
    sj = har["sj/ekstrak/False"]
    assert any("こんにちは、旅人さん。" in e["original"] for e in sj)          # Shift_JIS dibaca sebagai teks
    ok("wajah, Comment, Script aman, tag <...> dilewati, Shift_JIS terbaca")

    # 3. verifikasi menolak struktur yang berubah
    d = os.path.join(D, "vxa")
    peta = P.rgss_muat(os.path.join(d, "Map001.rvdata2"))
    peta.ivar[P.RSym("@width")] = 99
    P.rgss_tulis(os.path.join(tmp, "rusak.rvdata2"), peta)
    open(os.path.join(tmp, "patah.rvdata2"), "wb").write(open(os.path.join(d, "Map001.rvdata2"), "rb").read()[:40])
    buruk = P.rgss_verifikasi_python([[os.path.join(d, "Map001.rvdata2"), os.path.join(tmp, "rusak.rvdata2"), "a"],
                                      [os.path.join(d, "Map001.rvdata2"), os.path.join(tmp, "patah.rvdata2"), "b"]])
    assert [x[0] for x in buruk] == ["a", "b"] and "struktur" in buruk[0][1] and "dibaca ulang" in buruk[1][1], buruk
    ok("verifikasi menolak angka yang berubah dan file terpotong")

    # 4. cek cakupan, rujukan nama, dan nama peta tanpa Ruby
    for v in ("vxa", "xp", "sj"):
        d = os.path.join(D, v)
        ca = P.rgss_cakupan_python(d)
        assert not ca["errors"] and ca["strings"] == har[f"{v}/cakupan"], v
        assert P.rgss_rujukan_python(d, os.path.join(tmp, "tidak_ada")) == har[f"{v}/rujukan"], v
        mi = next(f for f in os.listdir(d) if f.startswith("MapInfos"))
        assert P.rgss_nama_peta_python(os.path.join(d, mi)) == {"1": "村"}
    ok("cek cakupan, rujukan nama di script/notetag, nama peta: sama dengan Ruby")

    # 5. alur aplikasi lengkap tanpa Ruby (Ruby disembunyikan)
    P.cari_ruby = lambda: None
    g = os.path.join(R, "VXAceGame")
    shutil.rmtree(g, ignore_errors=True)
    os.makedirs(g)
    shutil.copytree(os.path.join(D, "vxa"), os.path.join(g, "Data"))
    open(os.path.join(g, "Game.ini"), "w").write("[Game]\nLibrary=System\\RGSS301.dll\nScripts=Data\\Scripts.rvdata2\n")
    pr = P.siapkan_game(g)
    assert pr.engine == "RGSS" and pr.varian == "VXAce"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert P.aksi_ekstrak(pr) is not False
    assert "Ruby" not in buf.getvalue(), buf.getvalue()
    data = P.muat_entries(pr)
    assert len(data["entries"]) >= 15
    for e in data["entries"]:
        if not e.get("dilewati"):
            e["translation"] = "Terjemahan " + e["original"].replace("こんにちは", "halo")
    P.simpan_teks(pr, data)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        P.aksi_inject(pr, None)
    out = buf.getvalue()
    assert "Ruby" not in out and "VERIFIKASI GAGAL" not in out and "[GAGAL]" not in out, out
    hasil = P.rgss_jalankan_python({"mode": "ekstrak", "xp": False, "maks": 0, "ekstra": False,
                                    "jobs": [{"src": os.path.join(g, "Data", "Map001.rvdata2")}]})
    assert any(e["original"].startswith("Terjemahan ") for e in hasil["entries"]), hasil["entries"][:3]
    assert P.verifikasi_inject(pr) == []
    ok("alur aplikasi VX Ace tanpa Ruby: ekstrak, inject, verifikasi")

    # 6. bila Ruby ada: bandingkan langsung dengan skrip Ruby (memastikan harapan_ruby.json masih benar)
    ruby = shutil.which("ruby")
    if ruby:
        f_rb, f_spec, f_out = (os.path.join(tmp, x) for x in ("h.rb", "spec.json", "out.json"))
        open(f_rb, "w", encoding="utf-8").write(P.RUBY_HELPER)
        for v in ("vxa", "sj"):
            d = os.path.join(D, v)
            spec = {"mode": "ekstrak", "xp": v != "vxa", "maks": 0, "ekstra": True,
                    "jobs": [{"src": os.path.join(d, f)} for f in FILE(d)]}
            json.dump(spec, open(f_spec, "w"))
            subprocess.run([ruby, f_rb, f_spec, f_out], check=True)
            assert json.load(open(f_out, encoding="utf-8")) == P.rgss_jalankan_python(spec)
        ok("dibandingkan langsung dengan Ruby yang terpasang")
    print(f"LULUS {len(lulus)} uji")
