#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PENERJEMAH GAME TERPADU  (RPG Maker XP/VX/VX Ace/MV/MZ + TyranoScript + Ren'Py + KiriKiri + Godot + Unity, juga dari APK)

Cara pakai (Termux):
  1. Taruh file ini dan folder penerjemah_bagian/ di satu folder (mis. ~/penerjemah), lalu letakkan FOLDER GAME di folder yang sama.
  2. python penerjemah.py
  3. Pilih game -> 1 Ekstrak -> 2 Terjemahkan -> 3 Inject (semua bagian, atau pilih bagian untuk mencoba).
Hasil ekstrak ada di _kerja/<game>/teks/ (dipecah per bagian: dialog per peta, database, menu, bahasa_lain, ...).
Folder game asli TIDAK diubah sebelum dicadangkan ke folder _asli/ (menu 4 = batalkan inject / riwayat / pulihkan).
Panduan lengkap: DOKUMENTASI.md
Perlu: pip install requests ; Unity: pip install UnityPy (RPG Maker XP/VX/VX Ace tidak perlu Ruby lagi)
APK: taruh file .apk/.xapk/.apks di folder ini -> pilih dari daftar game (dicek dulu bisa/tidak).
Membuat APK hasil: pkg install apksigner openjdk-17 ; kompres media: pkg install ffmpeg pngquant optipng
"""
import fnmatch, unicodedata
import html as html_lib
import os, sys, re, json, time, shutil, zipfile, struct, subprocess, threading, zlib, pickle, io, copyreg, textwrap, bisect, hashlib, math, gc, functools, itertools
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed, wait, FIRST_COMPLETED

import importlib.util as _ilu
if _ilu.find_spec("requests") is None:          # requests baru dimuat saat AI pertama dipanggil (lebih cepat terbuka)
    sys.exit("Pasang dulu: pip install requests")

VERSI = "2027.01.02-h"
ROOT = os.environ.get("PENERJEMAH_ROOT") or os.path.dirname(os.path.abspath(__file__))   # aplikasi Android: folder kerja di HP
KERJA = os.path.join(ROOT, "_kerja")      # teks/ (hasil ekstrak per bagian), glosarium, laporan tiap game
ASLI = os.path.join(ROOT, "_asli")        # salinan file asli sebelum diubah
FILE_SET = os.path.join(ROOT, "pengaturan.json")

# ==========================================================
# Isi program ada di folder penerjemah_bagian/: satu berkas per engine atau per fitur.
# Semua bagian dijalankan berurutan di namespace modul ini, jadi hasilnya sama dengan satu berkas besar:
# P.nama, `global`, dan penggantian fungsi dari luar (tests/, app_api.py) tetap berlaku untuk semua bagian.
# Termux/PC: taruh folder penerjemah_bagian/ di samping penerjemah.py.
# ==========================================================
BAGIAN = (
    "pengaturan",
    "utilitas",
    "proyek",
    "kemasan_arsip",
    "deteksi_engine",
    "folder_game",
    "pengaman_inject",
    "berkas_terkunci",
    "tyrano",
    "rpgm_mv_mz",
    "rpgm_isi",
    "rpgm_xp_vx_ace",
    "rgss_python",
    "rgss_isi",
    "penanda_plugin",
    "kunci_selaras",
    "ai",
    "penerjemahan",
    "letak_kode", "tanya_letak",
    "baris_nama",
    "bahasa_pola_huruf",
    "bahasa_baris",
    "renpy",
    "kirikiri",
    "kag_isi",
    "vn_umum",
    "vn_nscripter",
    "vn_artemis",
    "vn_bgi",
    "vn_willplus",
    "vn_siglus",
    "vn_kirikiri_scn",
    "vn_catsystem2",
    "vn_yuris",
    "vn_fvp",
    "vn_circus",
    "vn_silkys",
    "vn_qlie",
    "vn_majiro",
    "vn_softpal",
    "vn_age_eushully",
    "vn_escude",
    "vn_yaneurao",
    "vn_entis",
    "vn_nexas",
    "vn_hexenhaus",
    "vn_twine",
    "twine_isi",
    "rpgm_2000_2003",
    "wolf_rpg",
    "unreal_aset",
    "unreal_lama",
    "unreal",
    "gamemaker",
    "gamemaker_kode",
    "daftar_engine_vn",
    "teks_terstruktur",
    "godot",
    "godot_skrip",
    "godot_isi",
    "unity",
    "unity_dotnet",
    "unity_tata_letak",
    "unity_il",
    "ai_pilah",
    "baca_menyeluruh",
    "alat_berkas",
    "kata_kode",
    "pemulih_macet",
    "jaga_otomatis",
    "apk",
    "menu_ringan_apk",
    "lancar_apk",
    "teks_jelas",
    "plugin_runtime",
    "porting",
    "kompres",
    "kamus",
    "istilah_mutu",
    "penyimpanan",
    "ekspor_impor",
    "editor_lanjut",
    "mesin_non_ai",
    "tampilan",
    "cek_ai",
    "gambar_pengganti",
    "teks_di_gambar",
    "analisis_awal",
    "pelajaran",
    "kotak_dialog_rpgm",
    "tinjau",
    "teks_per_bagian",
    "aksi_utama",
    "qa_lokal",
    "cek_kualitas",
    "poles",
    "save_helper",
    "pencari_kunci",
    "kotak_umum",
    "asisten_engine",
    "asisten",
    "menu",
    "penjelajah",
    "simpanan_layar",
    "percepat",
)


def _muat_bagian():
    import importlib.machinery
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "penerjemah_bagian")
    for nama in BAGIAN:
        berkas = os.path.join(folder, nama + ".py")
        if os.path.isfile(berkas):
            pemuat = importlib.machinery.SourceFileLoader("penerjemah_bagian." + nama, berkas)
            kode = pemuat.get_code(pemuat.name)
        else:                           # aplikasi Android (Chaquopy): bagian dibaca dari dalam APK lewat importlib
            try:
                spec = _ilu.find_spec("penerjemah_bagian." + nama)
            except ImportError:
                spec = None
            if spec is None:
                sys.exit(f"Berkas penerjemah_bagian/{nama}.py tidak ditemukan. "
                         "Taruh folder penerjemah_bagian/ di samping penerjemah.py.")
            kode = spec.loader.get_code(spec.name)
        try:
            _SIDIK.update(marshal.dumps(kode))
        except Exception:
            pass
        exec(kode, globals())


import marshal
_SIDIK = hashlib.sha1(VERSI.encode())       # hanya sidiknya yang disimpan, objek kode bagian tidak ditahan di memori


def sidik_kode():
    """Sidik isi program (semua bagian): berubah bila kode berubah walau VERSI sama. Untuk cache hasil baca."""
    return _SIDIK_KODE


_muat_bagian()
_SIDIK_KODE = _SIDIK.hexdigest()[:16]
del _SIDIK
del _muat_bagian


if __name__ == "__main__":
    main()
