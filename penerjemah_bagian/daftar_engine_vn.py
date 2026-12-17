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


