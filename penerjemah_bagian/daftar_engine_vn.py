# Bagian dari penerjemah.py (daftar_engine_vn). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
VN_ENGINE = {
    "NSCRIPTER": {"nama": "NScripter/ONScripter", "cek": ns_cek, "ekstrak": ns_ekstrak, "inject": ns_inject, "pola": KODE_NSCRIPTER},
    "ARTEMIS": {"nama": "Artemis", "cek": art_cek, "ekstrak": art_ekstrak, "inject": art_inject, "pola": KODE_ARTEMIS},
    "BGI": {"nama": "BGI/Ethornell", "cek": bgi_cek, "ekstrak": bgi_ekstrak, "inject": bgi_inject, "pola": KODE_BGI},
    "WILLPLUS": {"nama": "WillPlus/AdvHD", "cek": will_cek, "ekstrak": will_ekstrak, "inject": will_inject, "pola": KODE_WILLPLUS},
    "SIGLUS": {"nama": "SiglusEngine", "cek": sig_cek, "ekstrak": sig_ekstrak, "inject": sig_inject, "pola": KODE_SIGLUS},
    "CATSYSTEM2": {"nama": "CatSystem2", "cek": cs2_cek, "ekstrak": cs2_ekstrak, "inject": cs2_inject, "pola": KODE_CATSYS},
    "YURIS": {"nama": "Yu-Ris", "cek": yu_cek, "ekstrak": yu_ekstrak, "inject": yu_inject, "pola": KODE_YURIS},
    "FVP": {"nama": "FVP/Favorite", "cek": fvp_cek, "ekstrak": fvp_ekstrak, "inject": fvp_inject, "pola": KODE_FVP},
    "CIRCUS": {"nama": "Circus/Adv32", "cek": circus_cek, "ekstrak": circus_ekstrak, "inject": circus_inject, "pola": KODE_CIRCUS},
    "SILKY": {"nama": "Silky's/AI6WIN", "cek": silky_cek, "ekstrak": silky_ekstrak, "inject": silky_inject, "pola": KODE_SILKY},
    "QLIE": {"nama": "QLIE", "cek": ql_cek, "ekstrak": ql_ekstrak, "inject": ql_inject, "pola": KODE_QLIE},
    "MAJIRO": {"nama": "Majiro", "cek": mj_cek, "ekstrak": mj_ekstrak, "inject": mj_inject, "pola": KODE_MAJIRO},
    "SOFTPAL": {"nama": "Softpal/Unison", "cek": sp_cek, "ekstrak": sp_ekstrak, "inject": sp_inject, "pola": KODE_SOFTPAL},
    "AGE": {"nama": "AGE/Eushully", "cek": age_cek, "ekstrak": age_ekstrak, "inject": age_inject, "pola": KODE_AGE},
    "ESCUDE": {"nama": "Escu:de", "cek": esc_cek, "ekstrak": esc_ekstrak, "inject": esc_inject, "pola": KODE_ESCUDE},
    "ITUFURU": {"nama": "Itufuru", "cek": itu_cek, "ekstrak": itu_ekstrak, "inject": itu_inject, "pola": KODE_ITUFURU},
    "ENTIS": {"nama": "EntisGLS/Cotopha", "cek": csx_cek, "ekstrak": csx_ekstrak, "inject": csx_inject, "pola": KODE_ENTIS},
    "NEXAS": {"nama": "NeXAS", "cek": nx_cek, "ekstrak": nx_ekstrak, "inject": nx_inject, "pola": KODE_NEXAS},
    "HEXENHAUS": {"nama": "HexenHaus", "cek": hx_cek, "ekstrak": hx_ekstrak, "inject": hx_inject, "pola": KODE_HEXEN},
    "RM2K": {"nama": "RPG Maker 2000/2003", "cek": rm2k_cek, "ekstrak": rm2k_ekstrak, "inject": rm2k_inject, "pola": KODE_RM2K},
    "WOLF": {"nama": "Wolf RPG Editor", "cek": wolf_cek, "ekstrak": wolf_ekstrak, "inject": wolf_inject, "pola": KODE_WOLF},
    "TWINE": {"nama": "Twine (SugarCube/Harlowe)", "cek": tw_cek, "ekstrak": tw_ekstrak, "inject": tw_inject, "pola": KODE_TWINE},
    "GAMEMAKER": {"nama": "GameMaker (data.win)", "cek": gm_cek, "ekstrak": gm_ekstrak, "inject": gm_inject, "pola": KODE_GM},
    "UNREAL": {"nama": "Unreal Engine (.locres)", "cek": ue_cek, "ekstrak": ue_ekstrak, "inject": ue_inject, "pola": KODE_UE},
}


def vn_cek_root(d):
    try:
        isi = os.listdir(d)
    except OSError:
        return None
    for kode, v in VN_ENGINE.items():
        try:
            if v["cek"](d, isi):
                return kode
        except Exception:
            catat_galat_diam()
    return None




# ---------- pembungkus baris untuk engine VN ----------
# Engine VN Jepang membungkus teks per huruf, jadi kalimat Latin yang panjang terpotong di tengah kata. Bila teks asli
# game sendiri memakai pindah baris di dialog (artinya engine menerima "\n" dan kita tahu lebar kotaknya), terjemahan
# dibungkus di spasi sebelum batas itu. Kode kontrol engine dihitung 0 kolom dan tidak pernah dipotong.
VN_TANPA_BUNGKUS = {"TWINE", "UNREAL", "GAMEMAKER"}      # tampilan HTML/mesin modern: bungkus sendiri per kata


def _lebar_vn(s, pola):
    return kolom_teks(pola.sub("", s) if pola is not None else s)


def lebar_vn(entries, pola):
    """Lebar kotak (kolom, huruf lebar = 2) menurut baris-baris penuh di dialog asli, atau 0 bila contoh kurang dari 20."""
    mode = SET.get("mode_bungkus", "otomatis")
    if mode == "mati":
        return 0
    if mode == "tetap":
        return max(0, int(SET.get("lebar_bungkus", 0) or 0))
    w, kpl = [], kepala_game(entries)
    for e in entries:
        if e.get("kind") != "dialog":
            continue
        baris = [b for b in tanpa_kepala(e["original"], kpl).split("\n") if b.strip()]     # baris nama pendek: bukan acuan lebar
        w += [_lebar_vn(b, pola) for b in baris[:-1]]          # baris terakhir sering pendek: bukan acuan lebar
    if len(w) < 20:
        return 0
    w.sort()
    return w[int(len(w) * 0.9)]


def bungkus_vn_teks(teks, lebar, pola):
    """Bungkus di spasi; baris yang sudah muat dibiarkan. Kode kontrol tidak dipecah dan tidak dihitung."""
    if lebar <= 0 or all(_lebar_vn(b, pola) <= lebar for b in teks.split("\n")):
        return teks
    lindung = {}

    def simpan(m):
        k = "\x00%d\x00" % len(lindung)
        lindung[k] = m.group(0)
        return k
    t = pola.sub(simpan, teks) if pola is not None else teks
    t = " ".join(b.strip() for b in t.split("\n") if b.strip())

    def ukur(x):
        for k, v in lindung.items():
            x = x.replace(k, "")
        return _lebar_vn(x, None)
    hasil, cur = [], ""
    for kata in t.split(" "):
        kandidat = kata if not cur else cur + " " + kata
        if cur and ukur(kandidat) > lebar:
            hasil.append(cur)
            cur = kata
        else:
            cur = kandidat
    if cur:
        hasil.append(cur)
    out = "\n".join(hasil)
    for k, v in lindung.items():
        out = out.replace(k, v)
    return out


def bungkus_vn_dialog(asli, tl, lebar, pola):
    """bungkus_vn_teks yang membiarkan nama di baris pertama tetap sendirian. -> (teks, baris nama atau '')"""
    b1, isi = pisah_kepala(asli, tl)
    return (b1 + "\n" + bungkus_vn_teks(isi, lebar, pola), b1) if b1 else (bungkus_vn_teks(tl, lebar, pola), "")


def bungkus_vn(entries, engine):
    """-> (entries, lebar). Salinan entri dialog yang terjemahannya dibungkus; data terjemahan asli tidak diubah."""
    BUNGKUS_VN_INFO.clear()
    if engine in VN_TANPA_BUNGKUS or engine not in VN_ENGINE:
        return entries, 0
    pola = VN_ENGINE[engine].get("pola")
    lebar = lebar_vn(entries, pola)
    if not lebar:
        return entries, 0
    pisah = VN_PISAH.get(engine) if SET.get("kag_pisah_bawaan", "[p][er]") else None
    maks = lebar_baris_vn(entries, pola)[1] if pisah else 0
    out, n_hal = [], 0
    for e in entries:
        tl = e.get("translation") or ""
        if e.get("kind") == "dialog" and tl.strip() and tl != e["original"]:
            baru, kpl = bungkus_vn_dialog(e["original"], tl, lebar, pola)
            if baru != tl:
                e = dict(e, translation=baru)
            if maks and len(baru.split("\n")) > maks:
                # kode pindah halaman ditambah SESUDAH diperiksa (terjemahan_valid): tidak ada di teks asli
                e = dict(e, _vn_pecah=(maks, pisah, kpl))
                n_hal += 1
        out.append(e)
    BUNGKUS_VN_INFO.update({"lebar": lebar, "baris": maks, "pisah": pisah, "dipecah": n_hal})
    return out, lebar


BUNGKUS_VN_INFO = {}
