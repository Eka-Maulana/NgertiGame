#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PENERJEMAH GAME TERPADU  (RPG Maker XP/VX/VX Ace/MV/MZ + TyranoScript + Ren'Py + KiriKiri + Godot + Unity, juga dari APK)

Cara pakai (Termux):
  1. Taruh file ini di satu folder (mis. ~/penerjemah), lalu letakkan FOLDER GAME di folder yang sama.
  2. python penerjemah.py
  3. Pilih game -> 1 Ekstrak -> 2 Terjemahkan -> 3 Inject (semua bagian, atau pilih bagian untuk mencoba).
Hasil ekstrak ada di _kerja/<game>/teks/ (dipecah per bagian: dialog per peta, database, menu, bahasa_lain, ...).
Folder game asli TIDAK diubah sebelum dicadangkan ke folder _asli/ (menu 4 = batalkan inject / riwayat / pulihkan).
Panduan lengkap: DOKUMENTASI.md
Perlu: pip install requests ; untuk RPG Maker XP/VX/VX Ace juga: pkg install ruby ; Unity: pip install UnityPy
APK: taruh file .apk/.xapk/.apks di folder ini -> pilih dari daftar game (dicek dulu bisa/tidak).
Membuat APK hasil: pkg install apksigner openjdk-17 ; kompres media: pkg install ffmpeg pngquant optipng
"""
import fnmatch, unicodedata
import html as html_lib
import os, sys, re, json, time, shutil, zipfile, struct, subprocess, threading, zlib, pickle, io, copyreg, textwrap, bisect, hashlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed, wait, FIRST_COMPLETED

import importlib.util as _ilu
if _ilu.find_spec("requests") is None:          # requests baru dimuat saat AI pertama dipanggil (lebih cepat terbuka)
    sys.exit("Pasang dulu: pip install requests")

VERSI = "2026.12.13-h"
ROOT = os.environ.get("PENERJEMAH_ROOT") or os.path.dirname(os.path.abspath(__file__))   # aplikasi Android: folder kerja di HP
KERJA = os.path.join(ROOT, "_kerja")      # teks/ (hasil ekstrak per bagian), glosarium, laporan tiap game
ASLI = os.path.join(ROOT, "_asli")        # salinan file asli sebelum diubah
FILE_SET = os.path.join(ROOT, "pengaturan.json")

# ==========================================================
# PENGATURAN
# ==========================================================
DEFAULT = {
    "gemini_keys": [],            # boleh banyak (akun berbeda = kuota terpisah)
    "groq_keys": [],
    "openrouter_keys": [],
    "penyedia_utama": "gemini",   # "gemini" | "groq" | "openrouter"
    "openrouter_gratis": True,    # OpenRouter: hanya model gratis (akhiran :free)
    "bahasa_sumber": "otomatis",  # "otomatis" | "Jepang" | "Inggris" | "Spanyol"
    "bahasa_tujuan": "Indonesia",  # "Indonesia" | "Inggris"
    "saring_bahasa": False,       # True = hanya terjemahkan bahasa_sumber; teks bahasa lain dibiarkan apa adanya
    "konfirmasi_mulai": True,     # tampilkan perkiraan pemakaian + tawaran uji 30 baris sebelum menerjemahkan
    "pakai_kamus": True,          # pakai ulang terjemahan yang sama persis (hemat AI)
    "kamus_global": True,         # bagikan teks pendek (menu/istilah) antar game
    "pekerja": 0,                 # request paralel; 0 = otomatis (3 per API key, maks 16)
    "hemat_daya": True,           # Android: kurangi pekerja saat baterai <= 20% (tidak dicas) atau HP panas (>= 42 C)
    "maks_karakter_batch": 6500,
    "maks_baris_batch": 75,
    "jumlah_konteks": 3,
    "rapikan_paragraf": True,     # RPG Maker: baris-baris satu dialog disatukan lalu diisi penuh sampai batas lebar sebelum pindah baris
    "faktor_px": 0.97,           # mode piksel (kotak dibaca dari file game): batas dikali faktor ini sebagai sisa aman
    "faktor_lebar": 0.8,         # mode otomatis: lebar batas = lebar baris asli x faktor ini (huruf Latin biasanya lebih lebar dari kolom kanji; turunkan bila teks masih melebar)
    "mode_bungkus": "otomatis",   # RPG Maker: "otomatis" (lebar dari teks asli game) | "tetap" | "mati"
    "lebar_bungkus": 44,          # dipakai bila mode_bungkus = "tetap" (kolom; huruf kanji/kana dihitung 2)
    "maks_baris_kotak": 4,        # RPG Maker: maks baris per kotak dialog (kelebihan dipecah ke kotak baru)
    "buat_patch_xp3": True,       # KiriKiri: selain file .ks lepas, buat juga patch.xp3
    "rgss_skrip_teks": False,  # RPG Maker VX/Ace/XP: ikut ambil teks Jepang di Comment (108) dan string di Script (355) pada event
    "analisis_awal": "tanya",  # ringkasan cerita + tokoh sebelum menerjemahkan: tanya (tunjukkan, boleh diedit) | otomatis | mati (pakai glosarium biasa)
    "ekstrak_tinjau": True,   # teks berisiko (komentar/script/plugin) diekstrak ke tinjau.json untuk disetujui dulu (boleh: true) sebelum diterjemahkan & disuntik
    "aturan_nama": "romaji",  # nama diri tidak diartikan; nama Jepang ditulis Romaji (alfabet Latin umum): romaji | bebas
    "pertahankan_sapaan": True,  # sapaan Jepang setelah nama dipertahankan: Sakura-chan, Tanaka-senpai (False = Kak/Pak/Bu)
    "lanjut_otomatis": True,      # aplikasi Android: kuota AI habis -> terjemahan dilanjutkan sendiri setelah kuota pulih
    "gambar_ukuran": "pad",  # gambar pengganti beda ukuran dari asli: pad (rasio tetap, bingkai transparan) | crop | resize/paksa (bisa melar) | otomatis (hanya bila rasio sama) | mati
    "penyedia_lain": [],          # penyedia kompatibel OpenAI: [{"nama":"openrouter","base":"https://openrouter.ai/api/v1","keys":["..."],"models":["..."]}]
    "fase_jeda": [0, 1.5, 3, 6, 12, 25], # jeda tambahan PER key+model; naik tiap kena limit, turun cepat bila lancar
    "jeda_min": 0.3,              # jarak minimum antar awal request (semua pekerja)
    "paralel_model": 2,           # request bersamaan per key+model (jarak antar awal request tetap dijaga)
    "tunggu_utama": 10,           # detik; penyedia utama sibuk/menjaga jarak sebentar -> ditunggu, bukan pindah ke penyedia lain
    "jeda_dasar_lain": 2.0,  # jarak minimum antar awal request (semua pekerja)
    "maks_tunggu": 1200,          # detik menunggu bila semua kombinasi cooldown, lalu berhenti (progres aman)
    "simpan_tiap": 15,            # detik; simpan hasil (folder teks/) berkala (bukan tiap batch) agar tidak lambat di HP
    "db_mode": "aman",        # RPG Maker database & System: "aman" (nama/istilah yang dipakai script/plugin ditahan) | "dialog" (hanya event) | "semua"
    "rgss_lewati": [],            # RPG Maker (semua versi): file data yang tidak disentuh sama sekali (boleh pola: map*)
    "riwayat_maks": 5,            # jumlah titik pulih Inject yang disimpan (game dalam kemasan besar: maks 2)
    "batas_mirip": 0.85,          # kamus: kalimat MIRIP (>= batas ini) dikirim ke AI sebagai referensi
    "batas_ui": True,             # RPG Maker: teks menu/nama yang terjemahannya terlalu lebar dikembalikan ke asli
    "toleransi_ui": 1.3,          # batas lebar UI = lebar teks asli x angka ini (minimal 8/10/14 kolom per jenis)
    "tingkat_kompres": "sedang",  # Kompres untuk Android: ringan | sedang (85%) | kuat (75%)
    "format_balasan": "otomatis",  # otomatis = minta balasan JSON terstruktur bila model mendukung | baris = 'ID|teks' saja
    "sertakan_js": True,          # RPG Maker MV/MZ: ikut ekstrak teks di plugins.js & js/plugins/*.js
    "model_gemini": ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite",
                     "gemini-3.1-flash-lite", "gemini-3.1-flash-lite-preview", "gemini-3-flash-preview",
                     "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemma-4-31b-it", "gemma-4-26b-a4b-it"],
    "model_groq": ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "qwen/qwen3-32b", "openai/gpt-oss-20b",
                   "meta-llama/llama-4-maverick-17b-128e-instruct", "meta-llama/llama-4-scout-17b-16e-instruct",
                   "llama-3.1-8b-instant"],
    # OpenRouter: urutan pilihan; daftar model gratis yang aktif diambil otomatis dari openrouter.ai/api/v1/models
    "model_openrouter": ["deepseek/deepseek-chat-v3.1:free", "deepseek/deepseek-chat-v3-0324:free",
                         "qwen/qwen3-235b-a22b:free", "openai/gpt-oss-120b:free",
                         "meta-llama/llama-3.3-70b-instruct:free", "google/gemma-3-27b-it:free",
                         "mistralai/mistral-small-3.2-24b-instruct:free", "openai/gpt-oss-20b:free"],
}
SET = {}


def muat_pengaturan():
    global SET
    SET = json.loads(json.dumps(DEFAULT))
    if os.path.exists(FILE_SET):
        try:
            with open(FILE_SET, encoding="utf-8") as f:
                SET.update(json.load(f))
        except Exception as e:
            print(f"[Peringatan] pengaturan.json rusak ({e}), memakai bawaan.")
    if SET.get("db_mode") in ("lewati", "nama"):       # pengaturan versi lama -> mode aman per kolom
        print(f"[Info] db_mode '{SET['db_mode']}' diganti 'aman': deskripsi & pesan diterjemahkan, nama yang dipakai "
              "script/plugin ditahan otomatis. Ubah di Pengaturan 17 bila perlu.")
        SET["db_mode"] = "aman"
        if [str(x).lower() for x in SET.get("rgss_lewati", [])] == ["system"]:
            SET["rgss_lewati"] = []
        simpan_json(FILE_SET, SET)
    for jenis in ("gemini_keys", "groq_keys", "openrouter_keys"):   # buang isian yang jelas bukan key (mis. "1")
        bersih = []                       # + buang karakter tak terlihat yang ikut tersalin (mis. U+200E, spasi lebar nol)
        for k in SET.get(jenis, []):
            k = bersihkan_key(k)
            if len(k) >= 20 and k not in bersih:
                bersih.append(k)
        if bersih != SET.get(jenis, []):
            SET[jenis] = bersih
            simpan_json(FILE_SET, SET)
    if not SET["gemini_keys"]:
        SET["gemini_keys"] = [bersihkan_key(v) for k, v in sorted(os.environ.items()) if k.startswith("GEMINI_API_KEY") and v.strip()]
    if not SET["groq_keys"]:
        SET["groq_keys"] = [bersihkan_key(v) for k, v in sorted(os.environ.items()) if k.startswith("GROQ_API_KEY") and v.strip()]
    if not SET.get("openrouter_keys"):
        SET["openrouter_keys"] = [bersihkan_key(v) for k, v in sorted(os.environ.items()) if k.startswith("OPENROUTER_API_KEY") and v.strip()]


def simpan_pengaturan():
    simpan_json(FILE_SET, SET)


# ==========================================================
# UTILITAS
# ==========================================================
def _baca(*a, **k):
    """Baca isi file lalu langsung tutup (hindari ResourceWarning: unclosed file)."""
    with open(*a, **k) as f:
        return f.read()


def baca_json_berkas(*a, **k):
    with open(*a, **k) as f:
        return json.load(f)


def simpan_json(path, data, rapat=False, ringan=False):
    """Atomik. ringan=True: tanpa fsync (untuk simpan berkala yang sering; lebih cepat di penyimpanan HP)."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        if rapat:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if not ringan:
            f.flush()
            os.fsync(f.fileno())
    os.replace(tmp, path)   # atomik: file tidak rusak kalau program mati mendadak


def baca_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def ci(folder, nama):
    """Cari berkas/folder tanpa peduli huruf besar-kecil (Android peka huruf)."""
    try:
        for x in os.listdir(folder):
            if x.lower() == nama.lower():
                return os.path.join(folder, x)
    except OSError:
        pass
    return None


def tanya(teks, default=""):
    try:
        j = input(f"{teks}" + (f" [{default}]" if default != "" else "") + ": ").strip()
    except EOFError:
        return default
    return j or default


def aman_nama(n):
    return re.sub(r"[^\w\-. ]", "_", n).strip() or "game"


JP = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff9f]")
HURUF = re.compile(r"[A-Za-z\u00c0-\u024f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff9f]")
# kode kontrol RPG Maker, placeholder %1, tag <...>
# <tag> sesudah \n / \nc / \nr adalah kotak nama (Yanfly/VisuStella: \n<Nama>): isinya teks tampilan, bukan kode,
# jadi tidak dihitung kode (\n<アリス> -> \n<Alice> bukan "kode berbeda").
KODE_RPGM = re.compile(r"\\[A-Za-z]+\[[^\]]*\]|\\[.|!^$<>{}\\]|\\[A-Za-z](?![A-Za-z])|\\[nN][cCrR](?=<)|%\d+|(?<!\\[nN])(?<!\\[nN][cCrR])<[A-Za-z/][^<>\n]{0,40}>")
KODE_TYRANO = re.compile(r"\[(?:[^\[\]\n\"']|\"[^\"\n]*\"|'[^'\n]*'|\[[^\[\]\n]*\])*\]|%[^%\s]+%|(?<![\w])&?(?:f|sf|tf|mp)\.[A-Za-z_][\w.]*")


def lindungi(teks, pola):
    """Ganti kode game dengan token {1} {2}.. agar AI tidak merusaknya."""
    daftar = []

    def r(m):
        daftar.append(m.group(0))
        return "{%d}" % len(daftar)
    return pola.sub(r, teks), daftar


RE_BR = re.compile(r"[ \t]*<\s*/?\s*br\s*/?\s*>[ \t]*", re.I)


def rapikan_br(ori, tl):
    """AI kadang menulis <br>, <Br>, <br/>, <BR /> (bukan <BR> persis). Semua diubah jadi pindah baris,
    kecuali teks asli memang memuat <br> (kode asli game). Tanpa ini, <br> terbaca sebagai tag game baru."""
    if not tl or RE_BR.search(ori) or not RE_BR.search(tl):
        return tl
    t = RE_BR.sub("\n", tl)
    if "\n\n" not in ori:
        t = re.sub(r"\n{2,}", "\n", t)
    return t.strip("\n") if not ori.startswith("\n") and not ori.endswith("\n") else t


def perbaiki_token(teks):
    """Perbaikan otomatis salah ketik AI pada token kode: '{ 2 }', '{2 }', '｛2｝' -> '{2}'."""
    return re.sub(r"[{｛]\s*(\d+)\s*[}｝]", r"{\1}", teks)


def pulihkan(teks, daftar):
    ada = sorted(int(x) for x in re.findall(r"\{(\d+)\}", teks))
    ok = ada == list(range(1, len(daftar) + 1))
    out = re.sub(r"\{(\d+)\}",
                 lambda m: daftar[int(m.group(1)) - 1] if 0 < int(m.group(1)) <= len(daftar) else m.group(0), teks)
    return out, ok


def panjang_terlihat(s):
    """Lebar tampilan dalam kolom: huruf lebar (kanji/kana) = 2, huruf Latin = 1, kode kontrol = 0."""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in KODE_RPGM.sub("", s))


# ---------- batas lebar teks UI (RPG Maker): menu, perintah, parameter, nama item/skill/aktor ----------
RE_UI_SISTEM = re.compile(r"terms/@?(basic|commands|params)|@words|elements|skill_?types|weapon_?types|armor_?types|"
                          r"equip_?types|etypes|currency", re.I)
RE_UI_NAMA = re.compile(r"(^|/)@?(name|nickname)$")
MIN_UI = {"perintah": 8, "aktor": 10, "nama_db": 14}


def jenis_ui(e, engine):
    """Jenis teks UI (kotaknya sempit) atau None. Dialog, deskripsi & pesan bukan UI."""
    if engine not in ("MV", "MZ", "RGSS") or e.get("kind") not in ("menu", "database", "nama", "sistem"):
        return None
    p = e.get("path", "")
    if RE_UI_SISTEM.search(p) and "messages" not in p.lower():
        return "perintah"
    if RE_UI_NAMA.search(p):
        return "aktor" if _stem(e.get("file", "")).lower() == "actors" else "nama_db"
    return None


def pasang_batas_ui(entries, engine):
    """Isi kolom batas_ui (lebar maksimum, huruf lebar = 2) untuk teks UI. -> jumlah entri UI."""
    aktif = SET.get("batas_ui", True)
    tol = float(SET.get("toleransi_ui", 1.3))
    n = 0
    for e in entries:
        j = jenis_ui(e, engine) if aktif else None
        o = e.get("original", "").strip()
        if j and o and "\n" not in o:
            e["batas_ui"] = max(MIN_UI[j], int(panjang_terlihat(o) * tol + 0.5))
            n += 1
        else:
            e.pop("batas_ui", None)
            e.pop("ui_kembali", None)
    return n


def terapkan_batas_ui(entries):
    """Terjemahan UI yang lebih lebar dari batasnya dikembalikan ke teks asli (terjemahan AI disimpan di tl_ai).
    Suntingan manual & baris yang sudah dinilai tidak disentuh. -> jumlah yang dikembalikan."""
    n = 0
    for e in entries:
        b = e.get("batas_ui")
        tl = (e.get("translation") or "").strip()
        if not b or not tl or tl == e["original"].strip() or e.get("kamus") or e.get("sumber") == "manual":
            continue
        if panjang_terlihat(tl) > b:
            e["tl_ai"] = e["translation"]
            e["translation"] = e["original"]
            e["ui_kembali"] = True
            n += 1
    return n


def sebar_nilai(entries, ubah=True):
    """Nilai kamus dari editor menular ke baris di FILE LAIN yang kalimat aslinya setara (tingkat 1) dan
    terjemahannya persis sama, selama baris itu belum dinilai. Bila sumbernya bernilai berbeda-beda -> tidak
    disebar (dicatat di periksa.txt). -> (jumlah_diberi_nilai, [(asli, terjemahan, {nilai: [file]})])"""
    grup = {}
    for e in entries:
        t = (e.get("translation") or "").strip()
        if not t or e.get("lain") or e.get("dilewati") or e.get("ui_kembali") or not e["original"].strip():
            continue
        grup.setdefault((kunci_setara(e["original"]), t), []).append(e)
    n, konflik = 0, []
    for (_, t), es in grup.items():
        dinilai = [e for e in es if e.get("kamus")]
        belum = [e for e in es if not e.get("kamus")]
        if not dinilai or len(es) < 2:
            continue
        nilai = {}
        for e in dinilai:
            nilai.setdefault(e["kamus"], set()).add(e["file"])
        if len(nilai) > 1:
            konflik.append((dinilai[0]["original"], t, {k: sorted(v) for k, v in nilai.items()}))
            continue
        if not belum:
            continue
        v, file_sumber = next(iter(nilai.items()))
        for e in belum:
            if e["file"] in file_sumber:            # file yang sama: diatur di editor (daftar kembar)
                continue
            if v == "setara" and t != e["original"].strip():
                continue
            if ubah:
                e["kamus"] = v
            n += 1
    return n, konflik


LEBAR = {"p90": 0, "maks": 0, "kotak": None}


def hitung_lebar(entries):
    """Perkirakan lebar kotak dialog dari teks asli game itu sendiri (otomatis)."""
    mode = SET.get("mode_bungkus", "otomatis")
    LEBAR["p90"] = LEBAR["maks"] = 0
    if mode == "tetap":
        LEBAR["p90"] = LEBAR["maks"] = max(0, int(SET.get("lebar_bungkus", 0)))
    elif mode == "otomatis":
        w = sorted(panjang_terlihat(b) for e in entries if e.get("kind") == "dialog"
                   for b in e["original"].split("\n") if b.strip())
        if len(w) >= 20:
            LEBAR["p90"] = w[int(len(w) * 0.90)]
            LEBAR["maks"] = w[-1]
    return LEBAR["p90"]


def lebar_untuk(e):
    """Lebar batas untuk satu dialog. Mode otomatis: ikut lebar baris asli dialog itu sendiri
    (penulis game sudah menyesuaikan dengan kotak/foto wajah), dengan batas bawah dan atas dari seluruh game."""
    if SET.get("mode_bungkus", "otomatis") != "otomatis":
        return LEBAR["p90"]
    k = LEBAR.get("kotak")
    if k:
        return Px(int((k["area_wajah"] if e.get("wajah") else k["area"]) * float(SET.get("faktor_px", 0.97))))
    if not LEBAR["p90"]:
        return 0
    baris = [panjang_terlihat(b) for b in e["original"].split("\n") if b.strip()]
    sendiri = max(baris) if baris else 0
    lebar = max(int(LEBAR["p90"] * 0.6), min(sendiri, LEBAR["maks"]))
    return max(8, int(lebar * float(SET.get("faktor_lebar", 0.8))))


def bungkus_gulir(teks, lebar):
    """Teks gulir (105/405): tiap baris dibungkus sendiri, baris kosong (jeda paragraf) dipertahankan."""
    if not lebar or lebar <= 0:
        return teks
    return "\n".join(bungkus(b, lebar, satukan=False) if b.strip() else "" for b in teks.split("\n"))


def bungkus(teks, lebar, satukan=None):
    """Potong baris panjang pada spasi. Kode kontrol tidak dihitung."""
    if lebar <= 0:
        return teks
    if isinstance(lebar, Px):
        ukur = lambda x: ukur_px(x, LEBAR["kotak"])
    else:
        ukur = panjang_terlihat
    hasil = []
    if satukan is None:
        satukan = SET.get("rapikan_paragraf", True)
    if satukan:
        teks = " ".join(b.strip() for b in teks.split("\n") if b.strip())      # satukan jadi satu paragraf, lalu isi tiap baris sampai batas
    else:
        teks = "\n".join(b.rstrip() for b in teks.split("\n") if b.strip())   # tanpa baris kosong / spasi di ujung (memicu baris ganda)
    for baris in teks.split("\n"):
        if ukur(baris) <= lebar:
            hasil.append(baris)
            continue
        cur = ""
        for kata in baris.split(" "):
            while ukur(kata) > lebar and len(kata) > 1:          # satu kata lebih panjang dari satu baris penuh: potong per huruf
                if cur:
                    hasil.append(cur)
                    cur = ""
                n = len(kata)
                while n > 1 and ukur(kata[:n]) > lebar:
                    n -= 1
                hasil.append(kata[:n])
                kata = kata[n:]
            kandidat = kata if not cur else cur + " " + kata
            if cur and ukur(kandidat) > lebar:
                hasil.append(cur)
                cur = kata
            else:
                cur = kandidat
        hasil.append(cur)
    return "\n".join(hasil)


def pecah_kotak(baris, maks):
    """Bagi daftar baris dialog menjadi kotak-kotak berisi maks baris."""
    if maks <= 0 or len(baris) <= maks:
        return [baris]
    return [baris[i:i + maks] for i in range(0, len(baris), maks)]


# ==========================================================
# CADANGAN FILE ASLI
# ==========================================================
class Proyek:
    def __init__(self, folder):
        self.folder = os.path.abspath(folder)     # folder game (absolut)
        self.nama = os.path.basename(folder.rstrip("/\\"))
        self.kerja = os.path.join(KERJA, aman_nama(self.nama))
        self.asli = os.path.join(ASLI, aman_nama(self.nama))
        self.file_json = os.path.join(self.kerja, "translate.json")
        self.file_glos = os.path.join(self.kerja, "glosarium.txt")
        self.file_periksa = os.path.join(self.kerja, "periksa.txt")
        self.dir_teks = os.path.join(self.kerja, "teks")                       # satu file per bagian
        self.file_indeks = os.path.join(self.dir_teks, "00_indeks.json")
        self.file_tinjau = os.path.join(self.dir_teks, *REL_TINJAU.split("/"))
        self.dir_riwayat = os.path.join(self.kerja, "riwayat")
        self._cache_teks = {}
        os.makedirs(self.kerja, exist_ok=True)
        lama = os.path.join(self.kerja, "tinjau.json")                          # migrasi tinjau.json versi lama
        if os.path.exists(lama) and not os.path.exists(self.file_tinjau):
            os.makedirs(os.path.dirname(self.file_tinjau), exist_ok=True)
            shutil.move(lama, self.file_tinjau)

    def rel(self, path):
        """Nama relatif terhadap folder isi game (dipakai sebagai nama 'file' di translate.json)."""
        return os.path.relpath(path, getattr(self, "root", self.folder)).replace("\\", "/")

    def _dest(self, path):
        ap = os.path.abspath(path)
        if ap.startswith(self.folder + os.sep):
            return os.path.join(self.asli, os.path.relpath(ap, self.folder))
        return os.path.join(self.asli, "_paket", os.path.relpath(ap, os.path.join(self.kerja, "paket")))

    def cadangkan(self, path):
        """Salin file ke _asli/ sekali saja. Mengembalikan path salinan asli (sumber yang selalu bersih)."""
        dest = self._dest(path)
        if not os.path.exists(dest) and os.path.exists(path):
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            sementara = dest + ".sementara"          # dibatalkan di tengah jalan: cadangan setengah jadi tidak dianggap asli
            shutil.copy2(path, sementara)
            os.replace(sementara, dest)
        return dest if os.path.exists(dest) else path

    def catat_baru(self, path):
        """Catat file BARU yang kita buat di folder game (akan dihapus saat Pulihkan)."""
        f = os.path.join(self.kerja, "_dibuat.json")
        daftar = baca_json(f) if os.path.exists(f) else []
        rel = os.path.relpath(os.path.abspath(path), self.folder)
        if rel not in daftar:
            daftar.append(rel)
            simpan_json(f, daftar)

    def daftar_dibuat(self):
        f = os.path.join(self.kerja, "_dibuat.json")
        return [os.path.join(self.folder, r) for r in baca_json(f)] if os.path.exists(f) else []

    def hapus_buatan(self):
        n = 0
        for p in self.daftar_dibuat():
            for q in (p, p + "c"):     # .rpy juga menghasilkan .rpyc saat game dijalankan
                if os.path.isfile(q):
                    os.remove(q)
                    n += 1
        f = os.path.join(self.kerja, "_dibuat.json")
        if os.path.exists(f):
            os.remove(f)
        return n

    def pulihkan_semua(self):
        n = 0
        n += self.hapus_buatan()
        if not os.path.isdir(self.asli):
            return n
        for r, _, fs in os.walk(self.asli):
            for f in fs:
                src = os.path.join(r, f)
                rel = os.path.relpath(src, self.asli)
                if rel.split(os.sep)[0] == "_paket":
                    dst = os.path.join(self.kerja, "paket", os.path.relpath(rel, "_paket"))
                else:
                    dst = os.path.join(self.folder, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                n += 1
        return n


# ==========================================================
# KEMASAN: arsip RGSS (.rgss3a/.rgssad), package.nw (zip), app.asar
# ==========================================================
M32 = 0xFFFFFFFF


def rgss_dekripsi(data, key):
    out = bytearray(data)
    for i in range(len(out)):
        out[i] ^= (key >> (8 * (i % 4))) & 0xFF
        if i % 4 == 3:
            key = (key * 7 + 3) & M32
    return bytes(out)


def rgss_indeks(buf):
    """Daftar isi arsip RGSS (buf: bytes atau mmap). -> [(nama, offset, ukuran, kunci)]"""
    if buf[:6] != b"RGSSAD":
        raise ValueError("Bukan arsip RGSS yang valid")
    ver = buf[7]
    daftar = []
    if ver == 3:
        key = (struct.unpack_from("<I", buf, 8)[0] * 9 + 3) & M32
        pos = 12
        while True:
            off = struct.unpack_from("<I", buf, pos)[0] ^ key
            if off == 0:
                break
            size = struct.unpack_from("<I", buf, pos + 4)[0] ^ key
            fkey = struct.unpack_from("<I", buf, pos + 8)[0] ^ key
            nl = struct.unpack_from("<I", buf, pos + 12)[0] ^ key
            nb = bytearray(buf[pos + 16:pos + 16 + nl])
            for i in range(nl):
                nb[i] ^= (key >> (8 * (i % 4))) & 0xFF
            pos += 16 + nl
            daftar.append((nb.decode("utf-8", "replace"), off, size, fkey))
    else:
        key = 0xDEADCAFE
        pos = 8
        while pos < len(buf):
            nl = struct.unpack_from("<I", buf, pos)[0] ^ key
            key = (key * 7 + 3) & M32
            pos += 4
            nb = bytearray(buf[pos:pos + nl])
            for i in range(nl):
                nb[i] ^= key & 0xFF
                key = (key * 7 + 3) & M32
            pos += nl
            size = struct.unpack_from("<I", buf, pos)[0] ^ key
            key = (key * 7 + 3) & M32
            pos += 4
            daftar.append((nb.decode("utf-8", "replace"), pos, size, key))
            pos += size
    return daftar


def buka_rgss_arsip(path, tujuan):
    """Ekstrak Game.rgss3a (VX Ace) atau Game.rgssad/.rgss2a (XP/VX) ke folder tujuan."""
    with open(path, "rb") as f:
        buf = f.read()
    n = 0
    for nama, off, size, fkey in rgss_indeks(buf):
        rel = nama.replace("\\", "/").lstrip("/")
        if ".." in rel.split("/"):
            continue
        dst = os.path.join(tujuan, *rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(rgss_dekripsi(buf[off:off + size], fkey))
        n += 1
    return n


def buka_zip(path, tujuan):
    with zipfile.ZipFile(path) as z:
        for m in z.infolist():
            alvo = os.path.normpath(os.path.join(tujuan, m.filename))
            if not alvo.startswith(os.path.abspath(tujuan)):
                continue   # cegah path berbahaya
            z.extract(m, tujuan)
    return True


def buat_zip(sumber, path):
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for r, _, fs in os.walk(sumber):
            for f in fs:
                full = os.path.join(r, f)
                z.write(full, os.path.relpath(full, sumber).replace("\\", "/"))
    os.replace(tmp, path)


def buka_asar(path, tujuan):
    with open(path, "rb") as f:
        head = f.read(16)
        jlen = struct.unpack("<I", head[12:16])[0]
        header = json.loads(f.read(jlen).decode("utf-8"))
        base = 16 + ((jlen + 3) & ~3)

        def walk(node, rel):
            for nama, v in node.get("files", {}).items():
                p = os.path.join(rel, nama)
                if "files" in v:
                    walk(v, p)
                elif not v.get("unpacked"):
                    f.seek(base + int(v["offset"]))
                    dst = os.path.join(tujuan, p)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as o:
                        o.write(f.read(int(v["size"])))
        walk(header, "")
    return True


def daftar_asar(path):
    """Daftar path relatif (pakai /) semua file di dalam sebuah .asar, tanpa mengekstrak."""
    with open(path, "rb") as f:
        head = f.read(16)
        jlen = struct.unpack("<I", head[12:16])[0]
        header = json.loads(f.read(jlen).decode("utf-8"))
    hasil = set()

    def walk(node, rel):
        for nama, v in node.get("files", {}).items():
            p = rel + "/" + nama if rel else nama
            if "files" in v:
                walk(v, p)
            else:
                hasil.add(p)
    walk(header, "")
    return hasil


def lengkapi_dari_asar(path, tujuan):
    """Ekstrak dari .asar HANYA file yang belum ada di folder tujuan (tidak menimpa apa pun). -> jumlah file."""
    n = 0
    with open(path, "rb") as f:
        head = f.read(16)
        jlen = struct.unpack("<I", head[12:16])[0]
        header = json.loads(f.read(jlen).decode("utf-8"))
        base = 16 + ((jlen + 3) & ~3)

        def walk(node, rel):
            nonlocal n
            for nama, v in node.get("files", {}).items():
                p = os.path.join(rel, nama)
                if "files" in v:
                    walk(v, p)
                elif not v.get("unpacked"):
                    dst = os.path.join(tujuan, p)
                    if os.path.exists(dst):
                        continue
                    f.seek(base + int(v["offset"]))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as o:
                        left = int(v["size"])
                        while left > 0:
                            b = f.read(min(left, 1 << 20))
                            if not b:
                                break
                            o.write(b)
                            left -= len(b)
                    n += 1
        walk(header, "")
    return n


def buat_asar(sumber, path):
    isi, offset = [], 0

    def scan(d):
        nonlocal offset
        node = {"files": {}}
        for nama in sorted(os.listdir(d)):
            full = os.path.join(d, nama)
            if os.path.isdir(full):
                node["files"][nama] = scan(full)
            else:
                size = os.path.getsize(full)
                node["files"][nama] = {"size": size, "offset": str(offset)}
                isi.append(full)
                offset += size
        return node
    hdr = json.dumps(scan(sumber), separators=(",", ":")).encode("utf-8")
    pad = (-len(hdr)) % 4
    tmp = path + ".tmp"
    with open(tmp, "wb") as o:
        o.write(struct.pack("<IIII", 4, len(hdr) + pad + 8, len(hdr) + pad + 4, len(hdr)))
        o.write(hdr + b"\0" * pad)
        for full in isi:
            with open(full, "rb") as f:
                shutil.copyfileobj(f, o)
    os.replace(tmp, path)


# ==========================================================
# DETEKSI ENGINE
# ==========================================================
EXT_RGSS = {".rvdata2": "VXAce", ".rvdata": "VX", ".rxdata": "XP"}
KEMASAN = [("package.nw", "zip"), ("app.nw", "zip"), (os.path.join("resources", "app.asar"), "asar"),
           (os.path.join("resources", "app.nw"), "zip"), ("app.asar", "asar")]
ARSIP_RGSS = ["Game.rgss3a", "Game.rgss2a", "Game.rgssad"]


def cek_root(d):
    """Mengembalikan (engine, varian, root) atau None untuk folder d."""
    if not d or not os.path.isdir(d):
        return None
    data = ci(d, "data")
    if data and ci(data, "System.json"):
        js = ci(d, "js")
        mz = js and ci(js, "rmmz_core.js")
        return ("MZ" if mz else "MV"), "", d
    www = ci(d, "www")
    if www:
        r = cek_root(www)
        if r:
            return r
    # Electron/NW.js: isi app.asar yang sudah dibongkar ke folder resources/app atau app
    for rel in (("resources", "app"), ("app",)):
        p = d
        for b in rel:
            p = ci(p, b) if p else None
        if p and os.path.isdir(p):
            r = cek_root(p)
            if r:
                return r
    if gd_folder_lepas(d) or gd_cari_pck(d):
        return "GODOT", "", d
    ur = unity_root(d)
    if ur:
        return "UNITY", "", ur
    game = ci(d, "game")
    if game and os.path.isdir(game):
        ada_rpy = any(f.lower().endswith((".rpy", ".rpyc", ".rpa")) for f in os.listdir(game))
        if not ada_rpy:
            for r, ds, fs in os.walk(game):
                if r[len(game):].count(os.sep) >= 2:
                    ds[:] = []
                if any(f.lower().endswith((".rpyc", ".rpy")) for f in fs):
                    ada_rpy = True
                    break
        if ada_rpy or ci(d, "renpy"):
            return "RENPY", "", d
    if not ci(d, "tyrano"):
        try:
            isi = os.listdir(d)
        except OSError:
            isi = []
        if any(f.lower().endswith(".xp3") for f in isi) or ci(d, "startup.tjs"):
            return "KIRIKIRI", "", d
    if data:
        try:
            ada = [x for x in os.listdir(data) if os.path.splitext(x)[1].lower() in EXT_RGSS]
        except OSError:
            ada = []
        if ada:
            cnt = Counter(os.path.splitext(x)[1].lower() for x in ada)
            return "RGSS", EXT_RGSS[cnt.most_common(1)[0][0]], d
        sc = ci(data, "scenario")
        if sc and any(x.lower().endswith(".ks") for x in os.listdir(sc)):
            return "TYRANO", "", d
    vn = vn_cek_root(d)
    if vn:
        return vn, "", d
    return None


def cari_root_paket(isi, maks=3):
    """Game di dalam kemasan bisa terbungkus satu-dua folder lagi (mis. paket/NamaGame/data/scenario)."""
    r = cek_root(isi)
    if r:
        return r
    for akar, ds, _ in os.walk(isi):
        if akar[len(isi):].count(os.sep) >= maks:
            ds[:] = []
            continue
        ds[:] = sorted(x for x in ds if not x.startswith(".") and x.lower() not in ("node_modules", "locales"))
        for x in ds:
            r = cek_root(os.path.join(akar, x))
            if r:
                return r
    return None


def cari_arsip_rgss(d):
    for n in ARSIP_RGSS:
        p = ci(d, n)
        if p:
            return p
    return None


def cari_kemasan(d):
    for rel, tipe in KEMASAN:
        p = d
        ok = True
        for bagian in rel.split(os.sep):
            p = ci(p, bagian) if p else None
            if not p:
                ok = False
                break
        if ok and os.path.isfile(p):
            return p, tipe
    return None


def cari_root_dalam(folder, maks=3):
    """Folder hasil bongkar APK: game bisa berada beberapa tingkat di bawahnya."""
    for r, ds, _ in os.walk(folder):
        if r[len(folder):].count(os.sep) >= maks:
            ds[:] = []
            continue
        ds.sort()
        for x in ds:
            h = cek_root(os.path.join(r, x))
            if h:
                return h
    return None


def deteksi_game(folder):
    """-> dict(engine, varian, root, kemasan) atau None. Tidak mengubah apa pun."""
    r = cek_root(folder)
    if not r and os.path.isfile(os.path.join(folder, APK_INFO)):
        r = cari_root_dalam(folder)
    if r:
        return {"engine": r[0], "varian": r[1], "root": r[2], "kemasan": None, "bayangan": cari_kemasan(folder)}
    ar = cari_arsip_rgss(folder)
    if ar:
        return {"engine": "RGSS", "varian": "ARSIP", "root": folder, "kemasan": (ar, "rgss")}
    k = cari_kemasan(folder)
    if k:
        return {"engine": "?", "varian": "KEMASAN", "root": folder, "kemasan": k}
    return None


def daftar_game():
    hasil = []
    for nama in sorted(os.listdir(ROOT)):
        p = os.path.join(ROOT, nama)
        if not os.path.isdir(p) or nama.startswith((".", "_")) or nama in ("__pycache__",):
            continue
        d = deteksi_game(p)
        if d:
            hasil.append((nama, p, d))
    return hasil


def siapkan_game(folder):
    """Buka kemasan/arsip bila perlu (arsip aslinya dicadangkan lebih dulu). Mengembalikan Proyek siap pakai."""
    pr = Proyek(folder)
    d = deteksi_game(folder)
    if not d:
        raise RuntimeError("Engine game tidak dikenali (bukan RPG Maker / Tyrano / Ren'Py / KiriKiri / Godot / Unity / "
                           "NScripter / Artemis / BGI / WillPlus / Siglus / CatSystem2 / Yu-Ris / FVP / Circus / Silky / QLIE / Majiro / Softpal / AGE / Escu:de / Itufuru / EntisGLS / NeXAS / HexenHaus / RPG Maker 2000/2003 / Wolf RPG / Twine / Unreal / GameMaker).")
    pr.bayangan = d.get("bayangan")     # kemasan (app.asar / package.nw) yang berdampingan dengan folder hasil bongkaran
    pr.kemasan = None
    pr.hasil_bukaan = None
    if d["kemasan"]:
        path, tipe = d["kemasan"]
        if tipe == "rgss":
            # arsip dibongkar ke folder game; arsip asli dicadangkan lalu dipindah agar game memakai file lepas
            print(f"Arsip RGSS ditemukan: {os.path.basename(path)}")
            pr.cadangkan(path)
            n = buka_rgss_arsip(path, folder)
            print(f"  {n} file dibongkar ke folder game.")
            os.replace(path, path + ".dibongkar")   # game kini memakai file lepas; asli juga ada di _asli/
            print(f"  Arsip asli dipindah jadi {os.path.basename(path)}.dibongkar (salinan juga ada di _asli).")
        else:
            isi = os.path.join(pr.kerja, "paket")
            tanda = isi + ".lengkap"             # dibuat hanya bila pembongkaran selesai utuh (di luar folder paket)
            if os.path.isdir(isi) and not os.path.exists(tanda) and not cari_root_paket(isi):
                print("Hasil bongkar kemasan sebelumnya tidak lengkap (mungkin dihentikan di tengah jalan). Dibongkar ulang...")
                shutil.rmtree(isi, ignore_errors=True)
            if not os.path.isdir(isi):
                print(f"Membuka kemasan {os.path.basename(path)} ... (jangan dihentikan sampai selesai)")
                pr.cadangkan(path)
                sementara = isi + ".sementara"
                shutil.rmtree(sementara, ignore_errors=True)
                os.makedirs(sementara, exist_ok=True)
                (buka_zip if tipe == "zip" else buka_asar)(path, sementara)
                os.replace(sementara, isi)
                with open(tanda, "w", encoding="utf-8") as f:
                    f.write(os.path.basename(path))
            pr.kemasan = (path, tipe, isi)
            d = cari_root_paket(isi)
            if not d:
                try:
                    atas = sorted(x for x in os.listdir(isi) if not x.startswith("."))
                except OSError:
                    atas = []
                raise RuntimeError(
                    f"Isi kemasan {os.path.basename(path)} tidak dikenali sebagai game yang didukung. Isinya: "
                    + (", ".join(atas[:8]) + (", ..." if len(atas) > 8 else "") if atas else "(kosong)")
                    + f". Bila tadi pembongkaran dihentikan, hapus folder {isi} lalu coba lagi.")
            d = {"engine": d[0], "varian": d[1], "root": d[2]}
        d2 = cek_root(folder) if tipe == "rgss" else None
        if d2:
            d = {"engine": d2[0], "varian": d2[1], "root": d2[2]}
    pr.engine, pr.varian, pr.root = d["engine"], d["varian"], d["root"]
    return pr


def selesai_inject_kemasan(pr):
    """Jika game dari kemasan, bungkus ulang ke package.nw / app.asar."""
    if not pr.kemasan:
        return
    path, tipe, isi = pr.kemasan
    (buat_zip if tipe == "zip" else buat_asar)(isi, path)
    print(f"Kemasan dibungkus ulang: {os.path.basename(path)} (asli aman di _asli/)")


# ==========================================================
# PENGAMAN UMUM SAAT INJECT
# ==========================================================
def tag_sama(ori, tl, pola):
    return Counter(pola.findall(ori)) == Counter(pola.findall(tl))


def entri(file, path, ori, kind=""):
    e = {"file": file, "path": path, "original": ori, "translation": ""}
    if kind:
        e["kind"] = kind
    return e


class Laporan:
    def __init__(self):
        self.dipakai = 0
        self.dilewati = []     # (file, path, alasan)

    def lewati(self, e, alasan):
        self.dilewati.append((e["file"], e["path"], alasan))


def terjemahan_valid(e, pola, lap):
    """Mengembalikan teks terjemahan yang aman dipakai, atau None."""
    tl = e.get("translation", "")
    if not tl.strip():
        return None
    if tl == e["original"]:
        return None
    if e.get("boleh_inject") is False or e.get("kind") in ("plugin_cmd", "script_rb"):
        lap.lewati(e, f"{e.get('kind', '')}: tidak boleh di-inject otomatis")
        return None
    if e.get("kind") == "script_manual" and e.get("path", "").endswith("/script") and not kurung_seimbang(tl):
        lap.lewati(e, "script: kurung/kutip tidak seimbang")
        return None
    if not tag_sama(e["original"], tl, pola):
        lap.lewati(e, "kode/tag game berbeda dari asli")
        return None
    if e.get("dirujuk") and e.get("boleh") is not True:
        lap.lewati(e, "dipakai script/plugin (" + "; ".join(e["dirujuk"][:2]) + "): belum disetujui")
        return None
    if e.get("kind") in ("database", "sistem", "nama"):
        o = e["original"]
        if berisiko(e) or e.get("kind") == "nama":
            tl = re.sub(r"\s*\n\s*", " ", tl)               # nama/istilah: satu baris
        tl = o[:len(o) - len(o.lstrip())] + tl.strip() + o[len(o.rstrip()):]   # spasi tepi asli dipertahankan
        if not tl.strip():
            lap.lewati(e, "terjemahan kosong")
            return None
        if e.get("id", f"{e.get('file')}|{e.get('path')}") in KEMBAR_DB:
            lap.lewati(e, "terjemahan sama dengan nama lain yang aslinya berbeda (" + KEMBAR_DB[e.get("id", f"{e.get('file')}|{e.get('path')}")] + ")")
            return None
    return tl


KEMBAR_DB = {}


def cek_kembar_db(entries):
    """Poin 13c. Dua nama/istilah asli BERBEDA dalam satu kategori yang diterjemahkan SAMA -> keduanya tidak disuntik
    (script yang mencari lewat nama bisa salah ambil). -> jumlah entri yang ditahan."""
    KEMBAR_DB.clear()
    grup = {}
    for e in entries:
        if not berisiko(e):
            continue
        tl = (e.get("translation") or "").strip()
        if not tl or tl == e["original"].strip():
            continue
        kat = (e["file"], re.sub(r"\d+", "#", e["path"]))
        grup.setdefault(kat, {}).setdefault(tl.lower(), []).append(e)
    for kat, per_tl in grup.items():
        for tl, es in per_tl.items():
            if len({x["original"].strip() for x in es}) > 1:
                for x in es:
                    KEMBAR_DB[x.get("id", f"{x.get('file')}|{x.get('path')}")] = " / ".join(sorted({y["original"].strip() for y in es}))[:60]
    return len(KEMBAR_DB)


# ==========================================================
# TYRANOSCRIPT
# ==========================================================
TAG_ATTR = {"glink": ("text",), "ptext": ("text",), "mtext": ("text",), "chara_new": ("jname",), "dialog": ("text",)}
RE_TAG = re.compile(r"\[(\w+)((?:[^\[\]\n\"']|\"[^\"\n]*\"|'[^'\n]*'|\[[^\[\]\n]*\])*)\]")
RE_TAG_AT = re.compile(r"^(\s*@)(\w+)(.*)$")
RE_AKHIR_P = re.compile(r"\[p(\s[^\]]*)?\]\s*$")
RE_TUTUP_SCRIPT = re.compile(r"\[(?:endscript|/iscript)\]|^@(?:endscript|/iscript)", re.I)
RE_TUTUP_HTML = re.compile(r"\[(?:endhtml|/html)\]|^@(?:endhtml|/html)", re.I)
_RE_ATTR_CACHE = {}


def RE_ATTR(a):
    """Regex atribut a="..." (di-cache: dulu di-compile ulang di setiap iterasi)."""
    r = _RE_ATTR_CACHE.get(a)
    if r is None:
        r = _RE_ATTR_CACHE[a] = re.compile(r"(\b%s\s*=\s*)([\"'])(.*?)\2" % a)
    return r


def tag_attr_efektif():
    """TAG_ATTR bawaan + tambahan pengguna (pengaturan 'tyrano_tag_ekstra': {"tag": ["atribut", ...]})."""
    t = dict(TAG_ATTR)
    for k, v in (SET.get("tyrano_tag_ekstra") or {}).items():
        t[str(k).lower()] = tuple(v) if isinstance(v, (list, tuple)) else (str(v),)
    return t


def tag_di_baris(b):
    """[(nama_tag, isi_atribut)] untuk bentuk [tag ...] maupun baris '@tag ...' (setara di TyranoScript)."""
    m = RE_TAG_AT.match(b)
    if m:
        return [(m.group(2).lower(), m.group(3))]
    return [(tm.group(1).lower(), tm.group(2)) for tm in RE_TAG.finditer(b)]


def _nilai_layak(v):
    """Nilai atribut yang layak diterjemahkan: ada huruf, dan bukan ekspresi (&...) / makro (%...)."""
    return bool(HURUF.search(v)) and not v.lstrip().startswith(("&", "%"))


def _ambil_chara_name(isi_tag):
    """Nilai name= pada chara_new, termasuk yang berspasi (name="Akari Koto")."""
    for pola in (r'\bname\s*=\s*"([^"]*)"', r"\bname\s*=\s*'([^']*)'", r"\bname\s*=\s*([^\s\]]+)"):
        m = re.search(pola, isi_tag)
        if m:
            return m.group(1)
    return None


def tyrano_files(pr):
    data = ci(pr.root, "data")
    sc = ci(data, "scenario") if data else None
    hasil = []
    if sc:
        for r, _, fs in os.walk(sc):
            for f in sorted(fs):
                if f.lower().endswith(".ks"):
                    hasil.append(os.path.join(r, f))
    return sorted(hasil)


def _bisa_utf8(b):
    try:
        b.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def deteksi_enc(raw):
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8", b"\xef\xbb\xbf"
    if raw.startswith(b"\xff\xfe"):
        return "utf-16-le", b"\xff\xfe"
    if raw.startswith(b"\xfe\xff"):
        return "utf-16-be", b"\xfe\xff"
    try:
        raw.decode("utf-8")
        return "utf-8", b""
    except UnicodeDecodeError:
        pass
    # satu-dua byte rusak tidak boleh membuat seluruh berkas dianggap Shift-JIS (jadi mojibake):
    # nilai hanya baris ber-non-ASCII (baris ASCII selalu 'valid' di keduanya)
    na = [b for b in raw.split(b"\n") if any(c >= 0x80 for c in b)]
    rusak = sum(1 for b in na if not _bisa_utf8(b))
    if na and rusak <= max(1, int(0.05 * len(na))) and len(na) - rusak >= 4 * rusak:
        return "utf-8", b""
    return "cp932", b""


_PERINGATAN_KS = set()


def _peringatan_sekali(kunci, pesan):
    if kunci not in _PERINGATAN_KS:
        _PERINGATAN_KS.add(kunci)
        print(pesan)


def baca_ks(path):
    """-> (daftar baris, meta=(encoding, bom), gaya baris baru). Mendukung UTF-8, UTF-16 dan Shift-JIS."""
    raw = _baca(path, "rb")
    enc, bom = deteksi_enc(raw)
    teks = raw[len(bom):].decode(enc, errors="replace")
    ada_crlf = "\r\n" in teks
    if ada_crlf and "\n" in teks.replace("\r\n", ""):
        _peringatan_sekali(("nl", path), f"  [!] {os.path.basename(path)}: akhir baris campuran (CRLF & LF); akan diseragamkan saat Inject")
    if enc == "utf-8" and "\ufffd" in teks and b"\xef\xbf\xbd" not in raw:
        _peringatan_sekali(("rusak", path), f"  [!] {os.path.basename(path)}: ada byte UTF-8 rusak (dibaca sebagai '?'); sisa berkas tetap UTF-8")
    nl = "\r\n" if ada_crlf else "\n"
    return teks.replace("\r\n", "\n").split("\n"), (enc, bom), nl


def _tak_bisa_encode(teks, enc):
    jumlah = 0
    for ch in set(teks):
        if ord(ch) < 128:
            continue
        try:
            ch.encode(enc)
        except UnicodeEncodeError:
            jumlah += teks.count(ch)
    return jumlah


def tulis_ks(path, baris, meta, nl):
    enc, bom = meta
    teks = nl.join(baris)
    if enc not in ("utf-8", "utf-16-le", "utf-16-be"):
        hilang = _tak_bisa_encode(teks, enc)
        if hilang:
            print(f"  [!] {os.path.basename(path)}: {hilang} karakter tidak ada di {enc} (mis. emoji) dan akan menjadi '?'. "
                  f"Hindari karakter itu di terjemahan.")
    with open(path, "wb") as f:
        f.write(bom + teks.encode(enc, errors="replace"))


def klasifikasi_ks(baris, hash_nama=True, tag_attr=None):
    tag_attr = tag_attr_efektif() if tag_attr is None else tag_attr
    """Menghasilkan daftar item: ('teks', a, b) | ('nama', i) | ('attr', i, tag, attr, k)."""
    item = []
    in_script = in_html = in_komen = False
    grup = []

    def flush():
        if grup:
            item.append(("teks", grup[0], grup[-1]))
            grup.clear()

    def atribut(i, raw):
        hitung = {}
        for nama_tag, isi in tag_di_baris(raw):
            for a in tag_attr.get(nama_tag, ()):
                for am in RE_ATTR(a).finditer(isi):
                    k = hitung.get((nama_tag, a), 0)
                    hitung[(nama_tag, a)] = k + 1
                    if _nilai_layak(am.group(3)):
                        item.append(("attr", i, nama_tag, a, k))

    for i, raw in enumerate(baris):
        s = raw.strip()
        low = s.lower()
        if in_komen:
            if "*/" in s:
                in_komen = False
            continue
        if s.startswith("/*"):
            flush()
            in_komen = "*/" not in s
            continue
        if in_script:
            if RE_TUTUP_SCRIPT.search(low):
                in_script = False
            continue
        if in_html:
            if RE_TUTUP_HTML.search(low):
                in_html = False
            continue
        if "[iscript]" in low or low.startswith("@iscript"):
            flush()
            in_script = not RE_TUTUP_SCRIPT.search(low)
            continue
        if "[html" in low or low.startswith("@html"):
            flush()
            in_html = not RE_TUTUP_HTML.search(low)
            continue
        if not s or s.startswith((";", "*")):
            flush()
            continue
        if s.startswith("@"):
            flush()
            atribut(i, raw)              # @glink/@ptext/... setara dengan [glink]/[ptext]/...
            continue
        if s.startswith("#") and hash_nama:
            flush()
            if HURUF.search(s[1:]):
                item.append(("nama", i))
            continue
        tanpa_tag = RE_TAG.sub("", s)
        atribut(i, raw)
        if HURUF.search(tanpa_tag):
            grup.append(i)
            if RE_AKHIR_P.search(s) or len(grup) >= 8:
                flush()
        else:
            flush()
    flush()
    return item


RE_PEM_KS = re.compile(r"""\[(?:chara_ptext|nm|name|ns)\s+(?:name|t|text)\s*=\s*["']?([^"'\]\s]+)""", re.I)
RE_PEM_KS_AT = re.compile(r"""^@(?:chara_ptext|nm|name|ns)\s+(?:name|t|text)\s*=\s*["']?([^"'\s]+)""", re.I)


def label_per_baris(baris):
    """Label adegan (*nama_label) yang berlaku di tiap baris .ks -> judul grup di file bagian."""
    out, cur = [], "(awal)"
    for raw in baris:
        s_ = raw.strip()
        if s_.startswith("*") and len(s_) > 1:
            cur = s_.split("|")[0]
        out.append(cur)
    return out


def pembicara_per_baris(baris):
    """Nama pembicara yang berlaku di tiap baris .ks: '#Nama' / '#Nama:ekspresi' (Tyrano), [chara_ptext name=..],
    [nm t=..] / @nm (KAG). '#' kosong = narasi. Hanya metadata untuk AI; teks game tidak diubah."""
    out, cur = [], ""
    for raw in baris:
        s_ = raw.strip()
        if s_.startswith("#"):
            cur = s_[1:].split(":")[0].strip()
        else:
            m = RE_PEM_KS.search(s_) or RE_PEM_KS_AT.match(s_)
            if m:
                cur = m.group(1).strip()
        out.append(cur)
    return out


def tyrano_ekstrak(pr):
    entries = []
    kunci_chara = set()
    tag_attr = tag_attr_efektif()
    for p in tyrano_files(pr):                 # satu kali baca per berkas (dulu dua kali)
        nama = pr.rel(p)
        if os.path.basename(p).lower() in ("macro.ks", "config.ks"):
            print(f"  [Info] {os.path.basename(p)} ikut diekstrak; periksa hasilnya, biasanya berisi logika, bukan teks pemain.")
        baris, _, _ = baca_ks(pr.cadangkan(p))
        for b in baris:
            if "chara_new" in b.lower():
                for nt, isi in tag_di_baris(b):
                    if nt == "chara_new":
                        nm = _ambil_chara_name(isi)
                        if nm:
                            kunci_chara.add(nm)
        pem = pembicara_per_baris(baris)
        lbl = label_per_baris(baris)
        n0 = len(entries)
        for it in klasifikasi_ks(baris, tag_attr=tag_attr):
            if it[0] == "teks":
                entries.append(entri(nama, f"L{it[1]}-{it[2]}", "\n".join(baris[it[1]:it[2] + 1]), "dialog"))
                if pem[it[1]]:
                    entries[-1]["pembicara"] = pem[it[1]]
            elif it[0] == "nama":
                entries.append(entri(nama, f"L{it[1]}#", baris[it[1]].strip()[1:], "nama"))
            else:
                _, i, tag, a, k = it
                # nilai atribut ke-k (urutan global di baris) pada tag bernama `tag`
                nilai = []
                for nt, isi in tag_di_baris(baris[i]):
                    if nt == tag:
                        nilai += [am.group(3) for am in RE_ATTR(a).finditer(isi)]
                if k < len(nilai):
                    entries.append(entri(nama, f"L{i}@{tag}.{a}.{k}", nilai[k], "atribut"))
        for e in entries[n0:]:
            m = re.match(r"L(\d+)", e["path"])
            if m:
                e["grup"] = f"{nama} {lbl[int(m.group(1))]}"
    # nama karakter yang merupakan kunci chara_new tidak boleh diterjemahkan (juga bila diikuti ekspresi: "アリス (kaget)")
    hasil = []
    for e in entries:
        if e.get("kind") == "nama":
            nm = e["original"].split(":")[0].strip()
            if any(nm == k or nm.startswith((k + " ", k + "（", k + "(")) for k in kunci_chara):
                continue
        hasil.append(e)
    return hasil


def ks_terapkan(baris, daftar, lap):
    """Terapkan terjemahan ke daftar baris .ks (TyranoScript / KAG). Mengembalikan baris baru."""
    ganti_grup = {}   # awal -> (akhir, [baris baru])
    ganti_nama = {}
    ganti_attr = {}   # i -> {(tag,attr,k): nilai}
    tag_efektif = tag_attr_efektif()
    for e in daftar:
        tl = terjemahan_valid(e, KODE_TYRANO, lap)
        if tl is None:
            continue
        p = e["path"]
        if p.endswith("#"):
            ganti_nama[int(p[1:-1])] = tl.replace("\n", " ")
        elif "@" in p:
            i, sisa = p[1:].split("@")
            tag, a, k = sisa.split(".")
            ganti_attr.setdefault(int(i), {})[(tag, a, int(k))] = tl.replace("\n", " ")
        else:
            a, b = p[1:].split("-")
            ganti_grup[int(a)] = (int(b), tl.split("\n"))
        lap.dipakai += 1
    hasil, i = [], 0
    while i < len(baris):
        if i in ganti_grup:
            akhir, baru = ganti_grup[i]
            hasil += baru
            i = akhir + 1
            continue
        b = baris[i]
        if i in ganti_nama:
            asli = b.strip()[1:]
            face = ":" + asli.split(":", 1)[1] if ":" in asli else ""
            b = "#" + ganti_nama[i] + face
        if i in ganti_attr:
            hitung = {}
            peta = ganti_attr[i]

            def ganti_isi(tag, isi, peta=peta, hitung=hitung):
                for a in tag_efektif.get(tag, ()):
                    def sub_attr(am, tag=tag, a=a):
                        k = hitung.get((tag, a), 0)
                        hitung[(tag, a)] = k + 1
                        nilai = peta.get((tag, a, k))
                        if nilai is None:
                            return am.group(0)
                        q = am.group(2)
                        return am.group(1) + q + nilai.replace(q, "") + q
                    isi = RE_ATTR(a).sub(sub_attr, isi)
                return isi
            mm = RE_TAG_AT.match(b)
            if mm:
                b = mm.group(1) + mm.group(2) + ganti_isi(mm.group(2).lower(), mm.group(3))
            else:
                b = RE_TAG.sub(lambda tm: "[" + tm.group(1) + ganti_isi(tm.group(1).lower(), tm.group(2)) + "]", b)
        hasil.append(b)
        i += 1
    return hasil


def tyrano_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], []).append(e)
    n_file = n_ubah = 0
    for nama, daftar in per_file.items():
        tujuan = os.path.join(pr.root, nama)
        sumber = pr.cadangkan(tujuan)
        if not os.path.exists(sumber):
            continue
        baris, meta, nl = baca_ks(sumber)
        hasil = ks_terapkan(baris, daftar, lap)
        os.makedirs(os.path.dirname(tujuan), exist_ok=True)
        tulis_ks(tujuan, hasil, meta, nl)
        n_file += 1
        if _baca(tujuan, "rb") != _baca(sumber, "rb"):
            n_ubah += 1
    print(f"  Folder tujuan : {pr.root}")
    print(f"  Diperiksa ulang: {n_ubah} dari {n_file} file .ks benar-benar berbeda dari aslinya.")
    if n_file and not n_ubah:
        print("  [!] Tidak ada file yang berubah. Cek: apakah terjemahan sudah terisi, dan apakah ada baris 'kode berbeda' (menu 10)?")
    return n_file


# ==========================================================
# RPG MAKER MV / MZ  (data/*.json)
# ==========================================================
ATTR_DB = ("name", "nickname", "profile", "description", "message1", "message2", "message3", "message4")
FILE_DB = ["Actors", "Classes", "Skills", "Items", "Weapons", "Armors", "Enemies", "States"]
ABAIKAN_JSON = {"animations.json", "mapinfos.json", "tilesets.json"}


def layak_teks(s):
    t = s.strip()
    return bool(t) and not t.isdigit() and bool(HURUF.search(t))


def mv_urutan_file(data_dir):
    semua = sorted(os.listdir(data_dir))
    low = {x.lower(): x for x in semua}
    urut = []
    if "system.json" in low:
        urut.append(low["system.json"])
    for n in FILE_DB:
        if n.lower() + ".json" in low:
            urut.append(low[n.lower() + ".json"])
    maps = [x for x in semua if re.fullmatch(r"map\d+\.json", x.lower())]
    urut += sorted(maps)
    for n in ("commonevents.json", "troops.json"):
        if n in low:
            urut.append(low[n])
    return urut


def mv_daftar_list(obj, path, hasil, nama, tinjau=None):
    """Ekstrak teks dari satu daftar perintah event. Teks berisiko (komentar/script/plugin) masuk `tinjau` bila diberikan."""
    i, n = 0, len(obj)
    while i < n:
        c = obj[i]
        if not isinstance(c, dict):
            i += 1
            continue
        kode, par = c.get("code"), c.get("parameters") or []
        if kode == 101:
            j, baris = i + 1, []
            while j < n and isinstance(obj[j], dict) and obj[j].get("code") == 401:
                baris.append((obj[j].get("parameters") or [""])[0])
                j += 1
            if baris and any(isinstance(b, str) and b.strip() for b in baris):
                hasil.append(entri(nama, f"{path}/{i}/dialogue", "\n".join(str(b) for b in baris), "dialog"))
                if par and isinstance(par[0], str) and par[0]:
                    hasil[-1]["wajah"] = 1
                if len(par) > 4 and isinstance(par[4], str) and par[4].strip():
                    hasil[-1]["pembicara"] = par[4].strip()
            if len(par) > 4 and isinstance(par[4], str) and layak_teks(par[4]):
                hasil.append(entri(nama, f"{path}/{i}/speaker", par[4], "nama"))
            i = j
            continue
        if kode == 105:
            j, baris = i + 1, []
            while j < n and isinstance(obj[j], dict) and obj[j].get("code") == 405:
                baris.append((obj[j].get("parameters") or [""])[0])
                j += 1
            if baris:
                hasil.append(entri(nama, f"{path}/{i}/scroll", "\n".join(str(b) for b in baris), "dialog"))
            i = j
            continue
        if kode == 102 and par and isinstance(par[0], list):
            for k, p in enumerate(par[0]):
                if isinstance(p, str) and layak_teks(p):
                    hasil.append(entri(nama, f"{path}/{i}/choices/{k}", p, "pilihan"))
        elif kode in (320, 324, 325) and len(par) > 1 and isinstance(par[1], str) and layak_teks(par[1]):
            hasil.append(entri(nama, f"{path}/{i}/name", par[1], "nama"))
        elif tinjau is not None and kode in (108, 355) and par and isinstance(par[0], str):
            kode_isi = 408 if kode == 108 else 655
            j, baris = i + 1, [par[0]]
            while j < n and isinstance(obj[j], dict) and obj[j].get("code") == kode_isi:
                baris.append(str((obj[j].get("parameters") or [""])[0]))
                j += 1
            gabung = "\n".join(baris)
            if kode == 108:
                if (_string_ber_jp(gabung) and not re.match(r"^\s*<[A-Za-z]", gabung) and not re.match(r"^\s*@[A-Za-z_]", gabung)
                        and not re.match(r"^\s*[\-=*#\\/]{3,}\s*$", gabung)):
                    tinjau.append(_entri_tinjau(nama, f"{path}/{i}/comment", gabung, "komentar"))
            elif _string_ber_jp(gabung):
                for m in SCRIPT_TEKS_AMAN_JS.finditer(gabung):
                    isi = js_buka(m.group(2))
                    if _string_ber_jp(isi):
                        tinjau.append(_entri_tinjau(nama, f"{path}/{i}/script_aman/{m.start()}", isi, "script_aman"))
                if _string_ber_jp(SCRIPT_TEKS_AMAN_JS.sub("", gabung)):
                    tinjau.append(_entri_tinjau(nama, f"{path}/{i}/script", gabung, "script_manual", alasan="script:355"))
            i = j
            continue
        elif tinjau is not None and kode in (356, 357) and par:
            teks = par[0] if kode == 356 else json.dumps(par[3] if len(par) > 3 else par, ensure_ascii=False)
            if isinstance(teks, str) and _string_ber_jp(teks):
                nm = (teks.split() or ["?"])[0] if kode == 356 else str(par[0])
                tinjau.append(_entri_tinjau(nama, f"{path}/{i}/plugin_cmd", teks, "plugin_cmd", alasan=f"plugin_cmd:{nm}"))
        i += 1


def _beri_grup(es, judul):
    for e in es:
        e.setdefault("grup", judul)


def mv_ekstrak_obj(nama, data, nama_saja_=False, tinjau=None):
    """-> daftar entri aman (translate.json). Entri berisiko ditambahkan ke list `tinjau` bila diberikan."""
    hasil = []
    base = nama.lower()
    if base == "system.json":
        for k in ("gameTitle", "currencyUnit"):
            if isinstance(data.get(k), str) and layak_teks(data[k]):
                hasil.append(entri(nama, k, data[k], "sistem"))
        for k in ("elements", "skillTypes", "weaponTypes", "armorTypes", "equipTypes"):
            for i, v in enumerate(data.get(k) or []):
                if isinstance(v, str) and layak_teks(v):
                    hasil.append(entri(nama, f"{k}/{i}", v, "sistem"))
        t = data.get("terms") or {}
        for k in ("basic", "commands", "params"):
            for i, v in enumerate(t.get(k) or []):
                if isinstance(v, str) and layak_teks(v):
                    hasil.append(entri(nama, f"terms/{k}/{i}", v, "sistem"))
        for k, v in (t.get("messages") or {}).items():
            if isinstance(v, str) and layak_teks(v):
                hasil.append(entri(nama, f"terms/messages/{k}", v, "sistem"))
    elif base in [x.lower() + ".json" for x in FILE_DB]:
        for i, o in enumerate(data):
            if isinstance(o, dict):
                for a in (("name",) if nama_saja_ else ATTR_DB):
                    v = o.get(a)
                    if isinstance(v, str) and layak_teks(v):
                        hasil.append(entri(nama, f"{i}/{a}", v, "database"))
    elif re.fullmatch(r"map\d+\.json", base):
        if isinstance(data.get("displayName"), str) and layak_teks(data["displayName"]):
            hasil.append(entri(nama, "displayName", data["displayName"], "sistem"))
        for ei, ev in enumerate(data.get("events") or []):
            for pi, pg in enumerate((ev or {}).get("pages") or []):
                n0, t0 = len(hasil), len(tinjau or [])
                mv_daftar_list(pg.get("list") or [], f"events/{ei}/pages/{pi}/list", hasil, nama, tinjau)
                _beri_grup(hasil[n0:] + (tinjau or [])[t0:], f"Event {ei} '{(ev or {}).get('name', '')}' • halaman {pi + 1}")
    elif base == "commonevents.json":
        for i, ce in enumerate(data):
            if isinstance(ce, dict):
                n0, t0 = len(hasil), len(tinjau or [])
                mv_daftar_list(ce.get("list") or [], f"{i}/list", hasil, nama, tinjau)
                _beri_grup(hasil[n0:] + (tinjau or [])[t0:], f"Event umum #{i} '{ce.get('name', '')}'")
    elif base == "troops.json":
        for i, tr in enumerate(data):
            for pi, pg in enumerate((tr or {}).get("pages") or []):
                n0, t0 = len(hasil), len(tinjau or [])
                mv_daftar_list(pg.get("list") or [], f"{i}/pages/{pi}/list", hasil, nama, tinjau)
                _beri_grup(hasil[n0:] + (tinjau or [])[t0:], f"Troop #{i} '{(tr or {}).get('name', '')}' • halaman {pi + 1}")
    return hasil


def resolve(data, tokens):
    cur = data
    for t in tokens:
        cur = cur[int(t)] if isinstance(cur, list) else cur[t]
    return cur


def mv_terapkan(data, daftar, lap):
    """Terapkan terjemahan ke objek JSON (salinan asli). daftar = entri yang sudah valid."""
    ubah_list = {}   # id(list) -> (list, [(i, jenis, tl)])
    for e, tl in daftar:
        tok = e["path"].split("/")
        kind = e.get("kind", "")
        try:
            if kind == "dialog":
                lst = resolve(data, tok[:-2])
                ubah_list.setdefault(id(lst), (lst, []))[1].append((int(tok[-2]), tok[-1], tl, lebar_untuk(e)))
            elif kind == "nama":
                lst = resolve(data, tok[:-2])
                idx_par = 4 if tok[-1] == "speaker" else 1
                lst[int(tok[-2])]["parameters"][idx_par] = tl.replace("\n", " ")
            elif kind in ("komentar", "script_manual"):
                lst = resolve(data, tok[:-2])
                ubah_list.setdefault(id(lst), (lst, []))[1].append((int(tok[-2]), "comment" if kind == "komentar" else "script", tl, None))
            elif kind == "script_aman":
                lst = resolve(data, tok[:-3])
                ubah_list.setdefault(id(lst), (lst, []))[1].append((int(tok[-3]), "script_aman", (e["original"], tl), None))
            elif kind == "pilihan":
                lst = resolve(data, tok[:-3])
                lst[int(tok[-3])]["parameters"][0][int(tok[-1])] = tl.replace("\n", " ")
            else:
                induk = resolve(data, tok[:-1])
                kunci = int(tok[-1]) if isinstance(induk, list) else tok[-1]
                induk[kunci] = tl if tok[-1] in ("description", "profile") else tl.replace("\n", " ")
            lap.dipakai += 1
        except (KeyError, IndexError, TypeError, ValueError):
            lap.lewati(e, "lokasi tidak ditemukan di file (game berubah?)")
    maks = SET["maks_baris_kotak"]
    for lst, mods in ubah_list.values():
        for i, jenis, tl, lebar in sorted(mods, key=lambda x: -x[0]):
            if jenis in ("comment", "script", "script_aman"):
                kode_kepala, kode_isi = (108, 408) if jenis == "comment" else (355, 655)
                j = i + 1
                while j < len(lst) and isinstance(lst[j], dict) and lst[j].get("code") == kode_isi:
                    j += 1
                kepala = lst[i]
                indent = kepala.get("indent", 0)
                if jenis == "script_aman":
                    kode_lama = "\n".join(str((x.get("parameters") or [""])[0]) for x in lst[i:j])
                    kode_baru = ganti_literal_js(kode_lama, tl[0], tl[1])
                    if kode_baru == kode_lama:
                        continue
                    baris = kode_baru.split("\n")
                else:
                    baris = tl.split("\n")
                kepala.setdefault("parameters", [""])[0] = baris[0]
                lst[i:j] = [kepala] + [{"code": kode_isi, "indent": indent, "parameters": [b]} for b in baris[1:]]
                continue
            kode_isi = 401 if jenis == "dialogue" else 405
            j = i + 1
            while j < len(lst) and isinstance(lst[j], dict) and lst[j].get("code") == kode_isi:
                j += 1
            kepala = lst[i]
            indent = kepala.get("indent", 0)
            baris = (bungkus(tl, lebar) if jenis == "dialogue" else bungkus_gulir(tl, lebar)).split("\n")
            kotak = pecah_kotak(baris, maks) if jenis == "dialogue" else [baris]
            baru = []
            for k, ck in enumerate(kotak):
                baru.append(kepala if k == 0 else json.loads(json.dumps(kepala)))
                for b in ck:
                    baru.append({"code": kode_isi, "indent": indent, "parameters": [b]})
            lst[i:j] = baru


# ---------- JavaScript (plugins.js & js/plugins/*.js) ----------
def js_literals(src):
    """Daftar (awal, akhir, kutip) isi literal string '...' dan "..." (komentar & regex dilewati)."""
    out, i, n, prev = [], 0, len(src), ""
    while i < n:
        c = src[i]
        if c == "/" and src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c in "\"'":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            if j < n and src[j] == c:
                out.append((i + 1, j, c))
            i, prev = j + 1, c
            continue
        if c == "`":
            j = i + 1
            while j < n and src[j] != "`":
                j += 2 if src[j] == "\\" else 1
            i, prev = j + 1, "`"
            continue
        if c == "/":
            tail = src[max(0, i - 8):i].rstrip()
            if prev == "" or prev in "(,=:[!&|?{};+-*%<>~^" or re.search(r"(return|typeof|case|in|of|else|do|void|delete|new|throw)$", tail):
                j, kelas = i + 1, False
                while j < n and src[j] != "\n":
                    ch = src[j]
                    if ch == "\\":
                        j += 2
                        continue
                    if ch == "[":
                        kelas = True
                    elif ch == "]":
                        kelas = False
                    elif ch == "/" and not kelas:
                        break
                    j += 1
                i, prev = j + 1, "x"
                continue
        if not c.isspace():
            prev = c
        i += 1
    return out


ESC_JS = {"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\", "/": "/"}


def js_buka(raw):
    return re.sub(r"\\(.)", lambda m: ESC_JS.get(m.group(1), m.group(0)), raw, flags=re.S)


def js_tutup(teks, kutip):
    t = teks.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "")
    return t.replace(kutip, "\\" + kutip)


def layak_js(s, bahasa):
    t = s.strip()
    if not t or "\\" in t and not JP.search(t):
        return False
    if JP.search(t):
        return True
    if bahasa == "Jepang":
        return False
    # Inggris: minimal dua kata, bukan jalur file/kode
    if " " not in t or len(t) < 5 or not re.match(r"^[A-Z\"'\\(\[]?[A-Za-z]", t):
        return False
    if re.search(r"[{};=<>$]|\.\w{2,4}\b|/|_\w", t) and not re.search(r"\s[a-z]{2,}\s", t):
        return False
    return True


def plugins_js_baca(path):
    src = _baca(path, encoding="utf-8-sig")
    a, b = src.find("["), src.rfind("]")
    return src[:a], json.loads(src[a:b + 1]), src[b + 1:]


def plugins_js_daun(obj, path, hasil, nama, bahasa):
    if isinstance(obj, dict):
        for k, v in obj.items():
            plugins_js_daun(v, f"{path}/{k}", hasil, nama, bahasa)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            plugins_js_daun(v, f"{path}/{i}", hasil, nama, bahasa)
    elif isinstance(obj, str):
        t = obj.strip()
        if t[:1] in "{[" and t[-1:] in "}]":
            try:
                plugins_js_daun(json.loads(t), path + "~", hasil, nama, bahasa)
                return
            except ValueError:
                pass
        if layak_js(obj, bahasa) and not re.search(r"\.(png|jpg|ogg|m4a|wav|js|json|webp)$", t, re.I):
            hasil.append(entri(nama, path, obj, "plugin"))


def mv_js_ekstrak(pr, bahasa, tinjau=None):
    """Parameter plugins.js & literal js/plugins/*.js. Dengan `tinjau`, hasilnya masuk tinjau.json (plugin_param / js_literal)."""
    hasil = []
    js = ci(pr.root, "js")
    if not js:
        return hasil
    aktif = None
    pj = ci(js, "plugins.js")
    if pj:
        try:
            _, arr, _ = plugins_js_baca(pr.cadangkan(pj))
            aktif = set()
            for idx, p in enumerate(arr):
                if p.get("status"):
                    aktif.add(p.get("name", "").lower())
                if p.get("status"):
                    if tinjau is None:
                        plugins_js_daun(p.get("parameters") or {}, f"{idx}", hasil, "js/plugins.js", bahasa)
                    else:
                        tmp = []
                        plugins_js_daun(p.get("parameters") or {}, f"{idx}", tmp, "js/plugins.js", bahasa)
                        for e in tmp:
                            tinjau.append(_entri_tinjau(e["file"], e["path"], e["original"], "plugin_param", alasan="plugin:" + str(p.get("name", ""))))
        except Exception as e:
            print(f"[Peringatan] plugins.js gagal dibaca: {e}")
    folder = ci(js, "plugins")
    if folder:
        for f in sorted(os.listdir(folder)):
            if not f.lower().endswith(".js") or (aktif is not None and f[:-3].lower() not in aktif):
                continue
            p = os.path.join(folder, f)
            try:
                src = _baca(pr.cadangkan(p), encoding="utf-8-sig")
            except Exception:
                continue
            for k, (a, b, q) in enumerate(js_literals(src)):
                t = js_buka(src[a:b])
                if layak_js(t, bahasa):
                    if tinjau is None:
                        hasil.append(entri(pr.rel(p), f"S{k}", t, "js"))
                    else:
                        tinjau.append(_entri_tinjau(pr.rel(p), f"S{k}", t, "js_literal", alasan="js:" + f))
    return hasil


def plugins_js_terapkan(obj, tokens, tl):
    """Ganti daun pada path (mendukung JSON bersarang bertanda ~)."""
    cur = obj
    for idx, t in enumerate(tokens):
        akhir = idx == len(tokens) - 1
        if t.endswith("~"):
            t = t[:-1]
            if isinstance(cur, dict):
                cur[t] = json.dumps(plugins_js_terapkan(json.loads(cur[t]), tokens[idx + 1:], tl), ensure_ascii=False, separators=(",", ":"))
            else:
                k = int(t)
                cur[k] = json.dumps(plugins_js_terapkan(json.loads(cur[k]), tokens[idx + 1:], tl), ensure_ascii=False, separators=(",", ":"))
            return obj
        key = int(t) if isinstance(cur, list) else t
        if akhir:
            cur[key] = tl
        else:
            cur = cur[key]
    return obj


def mv_js_inject(pr, daftar, lap):
    per_file = {}
    for e, tl in daftar:
        per_file.setdefault(e["file"], []).append((e, tl))
    for nama, lst in per_file.items():
        tujuan = os.path.join(pr.root, nama)
        sumber = pr.cadangkan(tujuan)
        if nama.endswith("plugins.js"):
            awal, arr, akhir = plugins_js_baca(sumber)
            for e, tl in lst:
                tok = e["path"].split("/")   # idx/key[~/sub...] ; ~ = JSON bersarang
                try:
                    plugins_js_terapkan(arr, [tok[0], "parameters"] + tok[1:], tl)
                    lap.dipakai += 1
                except Exception:
                    lap.lewati(e, "gagal menaruh di plugins.js")
            isi = ",\n".join(json.dumps(p, ensure_ascii=False, separators=(",", ":")) for p in arr)
            with open(tujuan, "w", encoding="utf-8") as f:
                f.write(awal + "[\n" + isi + "\n]" + akhir)
        else:
            src = _baca(sumber, encoding="utf-8-sig")
            lit = js_literals(src)
            peta = {int(e["path"][1:]): (e, tl) for e, tl in lst}
            potong, pos = [], 0
            for k, (a, b, q) in enumerate(lit):
                if k in peta and js_buka(src[a:b]) == peta[k][0]["original"]:
                    potong.append(src[pos:a])
                    potong.append(js_tutup(peta[k][1], q))
                    pos = b
                    lap.dipakai += 1
                elif k in peta:
                    lap.lewati(peta[k][0], "isi file .js berubah")
            potong.append(src[pos:])
            with open(tujuan, "w", encoding="utf-8") as f:
                f.write("".join(potong))


def mv_ekstrak(pr):
    data_dir = ci(pr.root, "data")
    entries = []
    tinjau = [] if SET.get("ekstrak_tinjau", True) else None
    lewati = rgss_lewati()
    if lewati:
        print("  File sensitif dilewati: " + ", ".join(sorted(lewati)) + "  (ubah di Pengaturan no. 14)")
    for nama in mv_urutan_file(data_dir):
        if file_dilewati(nama):
            continue
        p = os.path.join(data_dir, nama)
        try:
            entries += mv_ekstrak_obj(nama, baca_json(pr.cadangkan(p)), nama_saja(nama), tinjau)
        except Exception as e:
            print(f"[SKIP] {nama}: {e}")
    if SET["sertakan_js"]:
        entries += mv_js_ekstrak(pr, deteksi_bahasa(entries), tinjau)
    pr.tinjau_baru = tinjau            # ditulis (dengan restore boleh/terjemahan lama) oleh aksi_ekstrak
    return entries


def mv_inject(pr, entries, lap):
    data_dir = ci(pr.root, "data")
    per_file = {}
    js_daftar = []
    # file sensitif: kembalikan ke asli (bila pernah disuntik versi lama) dan jangan disentuh lagi
    for n in mv_urutan_file(data_dir):
        if file_dilewati(n):
            tujuan = os.path.join(data_dir, n)
            asli = pr._dest(tujuan)
            if os.path.exists(asli):
                shutil.copy2(asli, tujuan)
    for e in list(entries) + tinjau_siap_inject(pr, KODE_RPGM, lap):
        if not e["file"].startswith("js") and file_dilewati(e["file"]):
            continue
        tl = terjemahan_valid(e, KODE_RPGM, lap)
        if tl is None:
            continue
        if e["file"].startswith("js"):
            js_daftar.append((e, tl))
        else:
            per_file.setdefault(e["file"], []).append((e, tl))
    for nama, lst in per_file.items():
        tujuan = os.path.join(data_dir, nama)
        data = baca_json(pr.cadangkan(tujuan))
        mv_terapkan(data, lst, lap)
        simpan_json(tujuan, data, rapat=True)
    if js_daftar:
        mv_js_inject(pr, js_daftar, lap)
    return len(per_file) + len({e["file"] for e, _ in js_daftar})


# ==========================================================
# RPG MAKER XP / VX / VX ACE  (Marshal Ruby lewat Ruby asli)
# ==========================================================
RUBY_HELPER = r'''# -*- coding: utf-8 -*-
# Dibuat otomatis oleh penerjemah.py. Membaca/menulis file Marshal RPG Maker dengan aman.
require 'json'

UD = %w[Table Color Tone Rect]
class UDDasar
  def self._load(s); o = allocate; o.instance_variable_set(:@raw, s); o; end
  def _dump(_l); @raw; end
end

def pastikan_kelas(nama)
  induk = Object
  bagian = nama.split('::')
  bagian.each_with_index do |p, i|
    unless induk.const_defined?(p, false)
      if bagian.size == 1 && UD.include?(p)
        induk.const_set(p, Class.new(UDDasar))
      elsif i == 0 && p == 'RPG'
        induk.const_set(p, Module.new)
      else
        induk.const_set(p, Class.new)
      end
    end
    induk = induk.const_get(p, false)
  end
  induk
end

def muat(path)
  data = File.binread(path)
  begin
    Marshal.load(data)
  rescue ArgumentError => e
    if e.message =~ /undefined class\/module (\S+)/
      pastikan_kelas($1)
      retry
    end
    raise
  end
end

def ke_utf8(s)
  e = s.encoding
  return s if e == Encoding::UTF_8 && s.valid_encoding?
  if e == Encoding::ASCII_8BIT || e == Encoding::US_ASCII || e == Encoding::UTF_8
    b = s.dup.force_encoding('UTF-8')
    return b if b.valid_encoding?
    begin
      return s.dup.force_encoding('Shift_JIS').encode('UTF-8')
    rescue
      return b.scrub('?')
    end
  end
  s.encode('UTF-8', invalid: :replace, undef: :replace, replace: '?')
end

def dari_asli(asli, tl)
  e = asli.encoding
  if e == Encoding::UTF_8
    tl.dup.force_encoding('UTF-8')
  elsif e == Encoding::ASCII_8BIT || e == Encoding::US_ASCII
    if asli.dup.force_encoding('UTF-8').valid_encoding?
      tl.b
    else
      tl.encode('Shift_JIS', invalid: :replace, undef: :replace, replace: '?').b
    end
  else
    tl.encode(e, invalid: :replace, undef: :replace, replace: '?')
  end
end

ATTR = %w[@name @nickname @description @profile @message1 @message2 @message3 @message4 @game_title @currency_unit @display_name]
KONTEN = %w[@terms @words @elements @skill_types @weapon_types @armor_types @equip_types @basic @params @etypes @commands]
SKIP_NAMA = %w[RPG::Event RPG::Troop RPG::CommonEvent RPG::Tileset RPG::Animation RPG::MapInfo]
NAMA_OK = %w[RPG::Actor RPG::Class RPG::Skill RPG::Item RPG::Weapon RPG::Armor RPG::Enemy RPG::State]

class Pekerja
  attr_reader :keluar, :dipakai
  attr_accessor :hanya_nama, :ekstra, :wajah
  JP_RE = /[\u3040-\u30ff\u3400-\u9fff]/
  def initialize(mode, tl, xp, maks)
    @mode = mode; @tl = tl || {}; @xp = xp; @maks = maks; @ekstra = false
    @keluar = []; @dipakai = 0; @seen = {}
  end

  def layak?(s)
    t = s.strip
    return false if t.empty? || t =~ /\A\d+\z/
    return false if t =~ /[\x00-\x08\x0b\x0c\x0e-\x1f]/   # data biner (Table dsb), bukan teks
    return false unless t.valid_encoding?
    true
  end

  def cmd?(c)
    !c.nil? && !c.is_a?(String) && !c.is_a?(Numeric) && !c.is_a?(Symbol) && c != true && c != false &&
      c.instance_variable_defined?(:@code)
  end

  def kode(c); c.instance_variable_get(:@code); end
  def par(c); c.instance_variable_get(:@parameters); end

  def baru_cmd(contoh, kd, parameters)
    o = contoh.class.allocate
    o.instance_variable_set(:@code, kd)
    o.instance_variable_set(:@indent, contoh.instance_variable_get(:@indent))
    o.instance_variable_set(:@parameters, parameters)
    o
  end

  # ekstrak: kembalikan nil. inject: kembalikan string pengganti (atau nil bila tak ada)
  def teks(path, str)
    s = ke_utf8(str)
    return nil unless layak?(s)
    if @mode == :ekstrak
      h = { 'path' => path, 'original' => s }
      h['grup'] = @label if @label
      @keluar << h
      return nil
    end
    v = @tl[path]
    return nil if v.nil? || v[0] != s || v[1].to_s.strip.empty?
    @dipakai += 1
    dari_asli(str, v[1])
  end

  def teks_grup(path, mentah)
    s = mentah.map { |x| ke_utf8(x) }.join("\n")
    return nil unless layak?(s)
    if @mode == :ekstrak
      h = { 'path' => path, 'original' => s }
      h['wajah'] = 1 if @wajah
      h['grup'] = @label if @label
      @keluar << h
      return nil
    end
    v = @tl[path]
    return nil if v.nil? || v[0] != s || v[1].to_s.strip.empty?
    @dipakai += 1
    v[1]
  end

  def walk(obj, path, tm)
    return if obj.nil? || obj.is_a?(Numeric) || obj.is_a?(Symbol) || obj == true || obj == false || obj.is_a?(String)
    return if obj.is_a?(UDDasar)   # Table/Color/Tone/Rect = data biner, jangan disentuh
    return if @seen[obj.object_id]
    @seen[obj.object_id] = true
    case obj
    when Array
      awal = obj.compact.first
      if cmd?(awal)
        proses_list(obj, path)
      else
        obj.each_with_index do |x, i|
          if x.is_a?(String)
            if tm
              r = teks("#{path}/#{i}", x); obj[i] = r if r
            end
          else
            walk(x, "#{path}/#{i}", tm)
          end
        end
      end
    when Hash
      obj.keys.each do |k|
        x = obj[k]
        if x.is_a?(String)
          if tm
            r = teks("#{path}/#{k}", x); obj[k] = r if r
          end
        else
          walk(x, "#{path}/#{k}", tm)
        end
      end
    else
      lama_label = @label
      cn = obj.class.name.to_s
      if %w[RPG::Event RPG::CommonEvent RPG::Troop].include?(cn)
        jenis_ev = { 'RPG::Event' => 'Event', 'RPG::CommonEvent' => 'Event umum #', 'RPG::Troop' => 'Troop #' }[cn]
        @label = "#{jenis_ev}#{cn == 'RPG::Event' ? ' ' : ''}#{obj.instance_variable_get(:@id)} '#{ke_utf8(obj.instance_variable_get(:@name).to_s)}'"
      end
      obj.instance_variables.each do |iv|
        v = obj.instance_variable_get(iv); n = iv.to_s
        ok_nama = !(n == '@name' && (SKIP_NAMA.include?(obj.class.name) || !NAMA_OK.include?(obj.class.name)))
        tm2 = tm || (ATTR.include?(n) && ok_nama) || KONTEN.include?(n)
        tm2 = (n == '@name' && NAMA_OK.include?(obj.class.name)) if @hanya_nama   # database sensitif: hanya nama
        if v.is_a?(String)
          if tm2
            r = teks("#{path}/#{n}", v); obj.instance_variable_set(iv, r) if r
          end
        else
          walk(v, "#{path}/#{n}", tm2)
        end
      end
      @label = lama_label
    end
  end

  # Literal string ber-Jepang di dalam teks skrip (command 355/655). Pengganti dihitung per literal.
  def skrip_ganti(path, kode_teks)
    k = -1
    kode_teks.gsub(/"((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)'/) do
      m = Regexp.last_match
      dq = !m[1].nil?
      isi = dq ? m[1] : m[2]
      next m[0] unless isi =~ JP_RE
      k += 1
      aman = (m.pre_match =~ /\$game_message\.(?:texts|choices)\.push\s*\(\s*\z/) ? true : false
      r = teks("#{path}/#{aman ? 'script_aman' : 'script'}/#{k}", isi)
      if r.nil?
        m[0]
      else
        r = r.to_s.gsub("\n", " ").gsub("\r", "")
        if dq
          r = r.gsub(/(?<!\\)"/) { "\\\"" }
          "\"#{r}\""
        else
          r = r.gsub(/(?<!\\)'/) { "\\'" }
          "'#{r}'"
        end
      end
    end
  end

  def proses_list(list, path)
    baru = []; i = 0; n = list.size
    while i < n
      c = list[i]
      unless cmd?(c)
        baru << c; i += 1; next
      end
      kd = kode(c); p = par(c)
      if kd == 101
        j = i + 1; body = []
        while j < n && cmd?(list[j]) && kode(list[j]) == 401
          body << list[j]; j += 1
        end
        mentah = []
        mentah << p[0] if @xp && p[0].is_a?(String)
        body.each { |b| mentah << par(b)[0] if par(b)[0].is_a?(String) }
        if mentah.empty?
          baru << c; baru.concat(body)
        else
          @wajah = (!@xp && p[0].is_a?(String) && !p[0].empty?)
          tl = teks_grup("#{path}/#{i}/dialogue", mentah)
          @wajah = false
          if tl.nil?
            baru << c; baru.concat(body)
          else
            baris = tl.split("\n", -1)
            kotak = (@maks > 0 && baris.size > @maks) ? baris.each_slice(@maks).to_a : [baris]
            ref = mentah.first
            kotak.each_with_index do |ck, k|
              h = (k == 0) ? c : Marshal.load(Marshal.dump(c))
              if @xp
                h.instance_variable_get(:@parameters)[0] = dari_asli(ref, ck[0])
                isi = ck[1..-1] || []
              else
                isi = ck
              end
              baru << h
              isi.each { |b| baru << baru_cmd(c, 401, [dari_asli(ref, b)]) }
            end
          end
        end
        i = j; next
      elsif @ekstra && kd == 108 && p[0].is_a?(String)
        j = i + 1; body = []
        while j < n && cmd?(list[j]) && kode(list[j]) == 408
          body << list[j]; j += 1
        end
        mentah = [p[0]] + body.map { |b| par(b)[0] }.select { |x| x.is_a?(String) }
        gabung = mentah.map { |x| ke_utf8(x) }.join("\n")
        tl = (gabung =~ JP_RE && gabung !~ /\A\s*<[^>]*>\s*\z/) ? teks_grup("#{path}/#{i}/comment", mentah) : nil
        if tl.nil?
          baru << c; baru.concat(body)
        else
          baris = tl.split("\n", -1)
          c.instance_variable_get(:@parameters)[0] = dari_asli(mentah.first, baris[0].to_s)
          baru << c
          (baris[1..-1] || []).each { |b| baru << baru_cmd(c, 408, [dari_asli(mentah.first, b)]) }
        end
        i = j; next
      elsif @ekstra && kd == 355 && p[0].is_a?(String)
        j = i + 1; body = []
        while j < n && cmd?(list[j]) && kode(list[j]) == 655
          body << list[j]; j += 1
        end
        semua = ([p[0]] + body.map { |b| par(b)[0].to_s }).map { |x| ke_utf8(x) }
        gabung = semua.join("\n")
        if gabung =~ JP_RE
          baru_teks = skrip_ganti("#{path}/#{i}", gabung)
          if baru_teks != gabung
            bl = baru_teks.split("\n", -1)
            c.instance_variable_get(:@parameters)[0] = dari_asli(p[0], bl[0].to_s)
            baru << c
            bl[1..-1].to_a.each { |b| baru << baru_cmd(c, 655, [dari_asli(p[0], b)]) }
            i = j; next
          end
        end
        baru << c; baru.concat(body)
        i = j; next
      elsif kd == 105
        j = i + 1; body = []
        while j < n && cmd?(list[j]) && kode(list[j]) == 405
          body << list[j]; j += 1
        end
        mentah = body.map { |b| par(b)[0] }.select { |x| x.is_a?(String) }
        tl = mentah.empty? ? nil : teks_grup("#{path}/#{i}/scroll", mentah)
        baru << c
        if tl.nil?
          baru.concat(body)
        else
          tl.split("\n", -1).each { |b| baru << baru_cmd(c, 405, [dari_asli(mentah.first, b)]) }
        end
        i = j; next
      elsif kd == 102 && p[0].is_a?(Array)
        p[0].each_with_index do |x, k|
          next unless x.is_a?(String)
          r = teks("#{path}/#{i}/choices/#{k}", x); p[0][k] = r if r
        end
      elsif (kd == 320 || kd == 324) && p[1].is_a?(String)
        r = teks("#{path}/#{i}/name", p[1]); p[1] = r if r
      elsif kd == 325 && p[1].is_a?(String)
        r = teks("#{path}/#{i}/profile", p[1]); p[1] = r if r
      end
      baru << c; i += 1
    end
    list.replace(baru) if @mode == :inject
  end
end

spec = JSON.parse(File.read(ARGV[0], encoding: 'UTF-8'))
hasil = { 'entries' => [], 'errors' => [], 'dipakai' => 0 }
spec['jobs'].each do |job|
  begin
    data = muat(job['src'])
    w = Pekerja.new(spec['mode'].to_sym, job['tl'], spec['xp'], spec['maks'].to_i)
    w.hanya_nama = job['nama_saja'] ? true : false
    w.ekstra = spec['ekstra'] ? true : false
    w.walk(data, '', false)
    if spec['mode'] == 'ekstrak'
      w.keluar.each { |e| hasil['entries'] << e.merge('file' => File.basename(job['src'])) }
    else
      File.binwrite(job['dst'], Marshal.dump(data))
      hasil['dipakai'] += w.dipakai
    end
  rescue Exception => e
    hasil['errors'] << "#{File.basename(job['src'])}: #{e.class}: #{e.message[0, 120]}"
  end
end
File.write(ARGV[1], JSON.generate(hasil), encoding: 'UTF-8')
'''

ABAIKAN_RGSS = {"scripts", "animations", "mapinfos", "tilesets"}

RUBY_CAKUPAN = RUBY_HELPER.split("spec = JSON.parse")[0] + r'''
require 'zlib'
# Kumpulkan SEMUA string di setiap file data (+ literal di Scripts) untuk laporan cakupan ekstraksi.
def kumpul(obj, path, out, seen, d = 0)
  return if d > 80 || obj.nil? || obj.is_a?(Numeric) || obj.is_a?(Symbol) || obj == true || obj == false || obj.is_a?(UDDasar)
  if obj.is_a?(String)
    s = ke_utf8(obj)
    out << [path, s] if s.valid_encoding? && s =~ /[[:alpha:]]/
    return
  end
  return if seen[obj.object_id]
  seen[obj.object_id] = true
  return if obj.class.name.to_s =~ /\ARPG::(BGM|BGS|ME|SE|AudioFile|MoveRoute|MoveCommand)\z/   # nama file audio / rute gerak
  if obj.instance_variable_defined?(:@code) && LEWAT_CMD.include?(obj.instance_variable_get(:@code))
    return
  end
  case obj
  when Array then obj.each_with_index { |x, i| kumpul(x, "#{path}/#{seg(x, i)}", out, seen, d + 1) }
  when Hash then obj.each { |k, x| kumpul(x, "#{path}/#{k.is_a?(Integer) ? '#' : k}", out, seen, d + 1) }
  else
    obj.instance_variables.each do |iv|
      n = iv.to_s
      next if n =~ /_names?\z/ && n != '@display_name'          # nama file grafis (@face_name, @battler_name, ...)
      next if n == '@name' && obj.class.name.to_s =~ /\ARPG::(Event|CommonEvent|Troop|Tileset|Animation|MapInfo)\z/  # hanya tampil di editor
      kumpul(obj.instance_variable_get(iv), "#{path}/#{iv}", out, seen, d + 1)
    end
  end
end
# 402/403 = cabang pilihan (duplikat teks 102); 231 gambar; 241-250 audio; 261 video; 322/323 ganti grafis
LEWAT_CMD = [402, 403, 231, 241, 245, 249, 250, 261, 322, 323]

def seg(x, i)
  if !x.is_a?(String) && !x.is_a?(Numeric) && !x.nil? && x.instance_variable_defined?(:@code)
    "cmd#{x.instance_variable_get(:@code)}"
  else
    '#'
  end
end

data_dir, f_out = ARGV
hasil = { 'strings' => [], 'errors' => [] }
Dir.children(data_dir).sort.each do |f|
  next unless f =~ /\.(rvdata2|rvdata|rxdata)\z/i
  next if f =~ /\A(animations|tilesets|mapinfos)\./i
  begin
    obj = muat(File.join(data_dir, f))
    out = []
    if f =~ /\Ascripts\./i
      obj.each do |sc|
        next unless sc.is_a?(Array) && sc[2].is_a?(String)
        kode = ke_utf8(Zlib::Inflate.inflate(sc[2])) rescue next
        nama = ke_utf8(sc[1].to_s)
        kode.scan(/"((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)'/) { |a, b| out << ["/#{nama}", a || b] }
      end
    else
      kumpul(obj, '', out, {})
    end
    out.each { |p, t| hasil['strings'] << [f, p, t] }
  rescue Exception => e
    hasil['errors'] << "#{f}: #{e.class}: #{e.message[0, 120]}"
  end
end
File.write(f_out, JSON.generate(hasil), encoding: 'UTF-8')
'''


def _layak_cakupan(t, jepang):
    t = t.strip()
    if jepang:
        return bool(JP.search(t))
    if re.search(r"^[\w./\\-]+\.(png|ogg|wav|mp3|m4a|rb|txt|json)$", t, re.I) or re.fullmatch(r"[\w:.$@]+", t):
        return False                                   # nama file / pengenal kode
    return len(re.findall(r"[A-Za-z]{2,}", t)) >= 2 and len(re.findall(r"[A-Za-z]", t)) >= 8


def rgss_cakupan(pr):
    """Bandingkan semua string di folder Data (+ Scripts) dengan yang sudah diekstrak. Tulis cakupan.txt."""
    data_dir = ci(pr.root, "data")
    ruby = cari_ruby()
    if not data_dir or not ruby:
        print("Folder Data atau Ruby tidak ditemukan.")
        return
    helper = os.path.join(pr.kerja, "rgss_cakupan.rb")
    with open(helper, "w", encoding="utf-8") as f:
        f.write(RUBY_CAKUPAN)
    f_out = os.path.join(pr.kerja, "_cakupan.json")
    print("Memindai semua string di folder Data (bisa agak lama)...")
    r = subprocess.run([ruby, helper, data_dir, f_out], capture_output=True, text=True, encoding="utf-8")
    if not os.path.exists(f_out):
        print("Ruby gagal: " + (r.stderr or r.stdout)[:400])
        return
    hasil = baca_json(f_out)
    os.remove(f_out)
    entries = muat_teks(pr)["entries"] if ada_teks(pr) else []
    tj = muat_tinjau(pr) or {}
    sudah, di_tinjau = set(), set()
    for e in entries:
        for b in str(e.get("original", "")).split("\n"):
            if b.strip():
                sudah.add(b.strip())
    for e in tj.get("entries") or []:
        for b in str(e.get("original", "")).split("\n"):
            if b.strip():
                di_tinjau.add(b.strip())
    for e in entries:
        for b in str(e.get("translation", "")).split("\n"):   # file yang sudah di-inject
            if b.strip():
                sudah.add(b.strip())
    jepang = deteksi_bahasa(entries).startswith(("Jepang", "campuran")) if entries else True
    grup, total, lewat_file = {}, 0, set(rgss_lewati())
    for f, p, t in hasil["strings"]:
        if not _layak_cakupan(t, jepang):
            continue
        total += 1
        if t.strip() in sudah:
            continue
        pola_p = re.sub(r"/\d+", "/#", p)
        stem = os.path.splitext(f)[0]
        if t.strip() in di_tinjau or ((stem.lower().startswith("scripts") or re.search(r"cmd(355|655|108|408)", p))
                                      and any(x in t for x in di_tinjau if len(x) >= 2)):
            pola_p += "  [ada di perlu_tinjau/skrip_dan_komentar.json, belum disetujui/disuntik]"
        kunci = (re.sub(r"\d+$", "###", stem) if re.fullmatch(r"(?i)map\d+", stem) else stem, pola_p)
        g = grup.setdefault(kunci, {"n": 0, "contoh": [], "file": set()})
        g["n"] += 1
        g["file"].add(f)
        if len(g["contoh"]) < 3:
            g["contoh"].append(t.strip().replace("\n", " ")[:90])
    hilang = sum(g["n"] for g in grup.values())
    out = [f"LAPORAN CAKUPAN EKSTRAKSI  {pr.nama}  ({pr.varian})",
           f"String berteks di Data: {total}  |  sudah terekstrak: {total - hilang}  |  BELUM: {hilang}", "",
           "Penjelasan lokasi yang sering muncul:",
           "  Scripts/...          = teks di dalam skrip Ruby (menu/HUD/pesan buatan script). Tidak bisa di-inject otomatis.",
           "  .../cmd355, cmd655   = perintah Script di event  -> aktifkan Pengaturan 19 + setujui di menu 12",
           "  .../cmd108, cmd408   = Comment di event (sering dibaca script pesan) -> sama seperti di atas",
           "  .../cmd356           = Plugin/Script command",
           "  .../@note            = notetag database (sering dipakai script untuk teks)",
           "  Items/Skills/...     = database; diatur Pengaturan 17 (db_mode)",
           ""]
    for (stem, pp), g in sorted(grup.items(), key=lambda x: -x[1]["n"]):
        catatan = "  [file dilewati pengaturan]" if stem.lower() in lewat_file else ""
        out.append(f"{g['n']:>6}  {stem}{pp}{catatan}")
        for c in g["contoh"]:
            out.append(f"          contoh: {c}")
    if hasil["errors"]:
        out += ["", "File yang tidak terbaca:"] + [f"  {e}" for e in hasil["errors"]]
    f_lap = os.path.join(pr.kerja, "cakupan.txt")
    with open(f_lap, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    UI.kotak("Cakupan ekstraksi", [f"Total string berteks : {total}", f"Sudah terekstrak    : {total - hilang}",
                                   f"Belum terekstrak    : {hilang}"] +
             [f"{g['n']:>5}  {k[0]}{k[1]}"[:70] for k, g in sorted(grup.items(), key=lambda x: -x[1]["n"])[:8]] +
             [f"Rincian: {f_lap}"])


def cari_ruby():
    return shutil.which("ruby")


def rgss_urutan_file(data_dir, ext):
    semua = [x for x in os.listdir(data_dir) if x.lower().endswith(ext) and os.path.splitext(x)[0].lower() not in ABAIKAN_RGSS]
    low = {os.path.splitext(x)[0].lower(): x for x in semua}
    urut = []
    for n in ["system"] + [x.lower() for x in FILE_DB]:
        if n in low:
            urut.append(low.pop(n))
    peta = sorted([x for k, x in low.items() if re.fullmatch(r"map\d+", k)])
    for x in peta:
        low.pop(os.path.splitext(x)[0].lower())
    urut += peta
    for n in ("commonevents", "troops"):
        if n in low:
            urut.append(low.pop(n))
    urut += sorted(low.values())      # file data tambahan buatan script custom (dulu terlewat)
    return urut


def jalankan_ruby(pr, spec):
    ruby = cari_ruby()
    if not ruby:
        raise RuntimeError("Ruby belum terpasang. Di Termux jalankan: pkg install ruby")
    helper = os.path.join(pr.kerja, "rgss_helper.rb")
    with open(helper, "w", encoding="utf-8") as f:
        f.write(RUBY_HELPER)
    f_spec, f_out = os.path.join(pr.kerja, "_spec.json"), os.path.join(pr.kerja, "_hasil.json")
    simpan_json(f_spec, spec, rapat=True)
    if os.path.exists(f_out):
        os.remove(f_out)
    r = subprocess.run([ruby, helper, f_spec, f_out], capture_output=True, text=True, encoding="utf-8")
    if not os.path.exists(f_out):
        raise RuntimeError("Ruby gagal: " + (r.stderr or r.stdout)[:400])
    hasil = baca_json(f_out)
    for k in ("_spec.json", "_hasil.json"):
        try:
            os.remove(os.path.join(pr.kerja, k))
        except OSError:
            pass
    return hasil


SENSITIF_DB = ("items", "skills", "weapons", "armors", "states", "classes", "enemies")


def rgss_lewati():
    s = {str(x).strip().lower() for x in SET.get("rgss_lewati", [])}
    if SET.get("db_mode", "aman") == "dialog":
        s |= set(SENSITIF_DB) | {"system"}
    return s


def nama_saja(nama):
    """File database sensitif yang hanya diambil namanya (mode 'nama')."""
    return False                       # mode "nama" versi lama sudah diganti mode "aman" (poin 13)


def file_dilewati(nama):
    stem = os.path.splitext(os.path.basename(nama))[0].lower()
    return any(fnmatch.fnmatch(stem, p) for p in rgss_lewati())


def rgss_ekstrak(pr):
    data_dir = ci(pr.root, "data")
    ext = {"VXAce": ".rvdata2", "VX": ".rvdata", "XP": ".rxdata"}[pr.varian]
    lewati = rgss_lewati()
    jobs = [{"src": pr.cadangkan(os.path.join(data_dir, n)), "nama_saja": nama_saja(n)}
            for n in rgss_urutan_file(data_dir, ext) if not file_dilewati(n)]
    if SET.get("db_mode", "aman") == "aman":
        print("  Database & System: mode aman (nama/istilah yang dipakai script/plugin akan ditahan).")
    if lewati:
        print("  File sensitif dilewati: " + ", ".join(sorted(lewati)) + "  (ubah di Pengaturan no. 14)")
    # satu pekerjaan Ruby per grup file agar urutan file terjaga
    tinjau = [] if SET.get("ekstrak_tinjau", True) else None
    ekstra = bool(SET.get("rgss_skrip_teks")) or tinjau is not None
    hasil = jalankan_ruby(pr, {"mode": "ekstrak", "xp": pr.varian == "XP", "maks": 0, "jobs": jobs, "ekstra": ekstra})
    for er in hasil["errors"]:
        print(f"[SKIP] {er}")
    entries = []
    for e in hasil["entries"]:
        p = e["path"]
        if tinjau is not None and (p.endswith("/comment") or "/script/" in p or "/script_aman/" in p):
            if p.endswith("/comment"):
                tinjau.append(_entri_tinjau(e["file"], p, e["original"], "komentar"))
                if e.get("grup"):
                    tinjau[-1]["grup"] = e["grup"]
            elif "/script_aman/" in p:
                tinjau.append(_entri_tinjau(e["file"], p, e["original"], "script_aman"))
            else:
                tinjau.append(_entri_tinjau(e["file"], p, e["original"], "script_manual", alasan="script:355 (literal)"))
            continue
        kind = "dialog" if p.endswith(("/dialogue", "/scroll", "/comment", "/profile")) else "pilihan" if "/choices/" in p else \
            "sistem" if ("/script/" in p or "/script_aman/" in p) else "nama" if re.search(r"/\d+/name$", p) else "database"
        ent = entri(e["file"], p, e["original"], kind)
        if e.get("wajah"):
            ent["wajah"] = 1
        if e.get("grup"):
            ent["grup"] = e["grup"]
        entries.append(ent)
    if tinjau is not None:
        tinjau += rgss_tinjau_scripts(pr)
    pr.tinjau_baru = tinjau
    return entries


def rgss_inject(pr, entries, lap):
    data_dir = ci(pr.root, "data")
    per_file = {}
    # file sensitif: kembalikan ke asli (bila pernah disuntik versi lama) dan jangan disentuh lagi
    for n in rgss_urutan_file(data_dir, {"VXAce": ".rvdata2", "VX": ".rvdata", "XP": ".rxdata"}[pr.varian]):
        if file_dilewati(n):
            tujuan = os.path.join(data_dir, n)
            asli = pr._dest(tujuan)
            if os.path.exists(asli):
                shutil.copy2(asli, tujuan)
    for e in list(entries) + tinjau_siap_inject(pr, KODE_RPGM, lap):
        if file_dilewati(e["file"]) or e["file"].lower().startswith("scripts."):
            continue
        tl = terjemahan_valid(e, KODE_RPGM, lap)
        if tl is None:
            continue
        if e.get("kind") == "dialog" and e["path"].endswith("/dialogue"):
            tl = bungkus(tl, lebar_untuk(e))
        elif e.get("kind") == "dialog" and e["path"].endswith("/scroll"):
            tl = bungkus_gulir(tl, lebar_untuk(e))
        per_file.setdefault(e["file"], {})[e["path"]] = [e["original"], tl]
    jobs = []
    for nama, tl in per_file.items():
        tujuan = os.path.join(data_dir, nama)
        jobs.append({"src": pr.cadangkan(tujuan), "dst": tujuan, "tl": tl})
    if not jobs:
        return 0
    hasil = jalankan_ruby(pr, {"mode": "inject", "xp": pr.varian == "XP", "maks": SET["maks_baris_kotak"], "jobs": jobs, "ekstra": bool(SET.get("rgss_skrip_teks")) or SET.get("ekstrak_tinjau", True)})
    for er in hasil["errors"]:
        print(f"[GAGAL] {er}")
    lap.dipakai += hasil["dipakai"]
    return len(jobs) - len(hasil["errors"])


# ==========================================================
# LAPISAN AI  (banyak API key + banyak model, cooldown & RPM adaptif per kombinasi)
# ==========================================================
SAFETY = [{"category": c, "threshold": "BLOCK_NONE"} for c in
          ("HARM_CATEGORY_HARASSMENT", "HARM_CATEGORY_HATE_SPEECH",
           "HARM_CATEGORY_SEXUALLY_EXPLICIT", "HARM_CATEGORY_DANGEROUS_CONTENT")]
BASE_GEMINI = "https://generativelanguage.googleapis.com/v1beta"
BASE_GROQ = "https://api.groq.com/openai/v1"
BASE_OPENROUTER = "https://openrouter.ai/api/v1"
# penyedia bawaan: kunci pengaturan, awalan label key, nama tampilan
PENYEDIA = {"gemini": ("gemini_keys", "G", "Gemini"), "groq": ("groq_keys", "Q", "Groq"),
            "openrouter": ("openrouter_keys", "R", "OpenRouter")}
# urutan kesukaan model gratis OpenRouter (kualitas terjemahan JP/EN -> ID); sisanya diurutkan menurut konteks
_OR_SUKA = ("deepseek-chat", "deepseek-v3", "deepseek", "qwen3-235b", "kimi-k2", "glm-4", "gpt-oss-120b",
            "llama-4-maverick", "llama-3.3-70b", "gemma-4", "gemma-3-27b", "mistral-small", "qwen3", "gpt-oss",
            "nemotron", "gemma", "llama", "qwen", "mistral")
_OR_HINDARI = ("vision", "-vl", "coder", "math", "embed", "guard", "audio", "image", "tts", "ocr", "r1-distill",
               "toolcall", "tool-call", "function", "reasoning", "router", "auto")


def _or_layak(mid):
    """Model OpenRouter yang masuk akal untuk menerjemahkan: bukan alias (~...), bukan model khusus, bukan model mini."""
    low = mid.lower()
    if low.startswith("~") or "/" not in low or any(h in low for h in _OR_HINDARI):
        return False
    ukuran = [float(x) for x in re.findall(r"(?<![a-z0-9.])(\d+(?:\.\d+)?)b(?![a-z])", low.split("/", 1)[1])]
    return not ukuran or max(ukuran) >= 12          # "1.7b", "3b", "8b" terlalu kecil untuk terjemahan bermutu


def bersihkan_key(k):
    """API key hanya berisi huruf ASCII terlihat. Buang spasi & karakter tak terlihat yang ikut tersalin
    (U+200E/U+200F penanda arah, U+200B spasi lebar nol, U+FEFF, dsb.) agar header HTTP tidak gagal."""
    return "".join(c for c in str(k or "") if 33 <= ord(c) < 127)
BERBAYAR = ("argon", "carbon", "neon", "pro-preview", "image", "veo", "lyria", "tts", "audio", "live",
            "omni", "embedding", "robotics", "decision", "whisper", "guard", "orpheus", "vision", "aqa")
POLA_TOLAK = ("i cannot fulfill", "i can't fulfill", "i cannot translate", "i can't translate", "i am unable to",
              "i'm unable to", "i apologize, but i cannot", "i'm sorry, but i can't", "as an ai",
              "sexually explicit", "violates my safety", "maaf, saya tidak dapat", "saya tidak bisa menerjemahkan")

_kunci = threading.Lock()
class _SesiMalas:
    """requests.Session yang baru dibuat (dan requests baru diimpor) saat pertama dipakai."""
    _s = None
    _k = threading.Lock()

    def __getattr__(self, nama):
        if _SesiMalas._s is None:
            with _SesiMalas._k:
                if _SesiMalas._s is None:
                    import requests
                    _SesiMalas._s = requests.Session()
        return getattr(_SesiMalas._s, nama)


_http = _SesiMalas()


def jeda_dasar_model(prov, model):
    """Estimasi jarak aman (detik) antar request per key+model berdasarkan batas RPM umum."""
    m = model.lower()
    if prov == "gemini":
        if "gemma" in m:
            return 2.2   # ~27 RPM (batas gratis biasanya 30 RPM)
        if "lite" in m or "2.0-flash" in m:
            return 4.2   # ~14 RPM (batas gratis umumnya 15 RPM)
        if "flash" in m:
            return 6.2   # ~9-10 RPM (batas gratis umumnya 10 RPM)
        return 12.0      # model Pro / eksperimental (~5 RPM)
    if prov == "openrouter":
        return 3.2       # model gratis: 20 request/menit per akun
    if prov == "groq":
        if "8b" in m or "scout" in m:
            return 2.1   # ~28-30 RPM
        return 2.5       # ~24-30 RPM (70b / 120b / qwen)
    return float(SET.get("jeda_dasar_lain", 2.0))


class Kolam:
    """Kumpulan kombinasi (penyedia, key, model). Beban dibagi rata ke semua key & model siap pakai."""

    def __init__(self):
        self.kombinasi = []     # dict(id, prov, key, label, model, ...)
        self.cooldown = {}
        self.mati = set()
        self.putar = 0
        self.key_mati = set()
        self.laju = baca_json(FILE_LAJU) if os.path.exists(FILE_LAJU) else {}   # jeda hasil belajar per penyedia:model
        self._simpan_laju_t = 0.0

    def _simpan_laju(self, paksa=False):
        if paksa or time.time() - self._simpan_laju_t > 30:
            self._simpan_laju_t = time.time()
            try:
                simpan_json(FILE_LAJU, self.laju)
            except OSError:
                pass

    def bangun(self):
        gem, grq, orr = [], [], []
        for n, k in enumerate(SET["gemini_keys"], 1):
            gem.append((f"G{n}", k, self._model_gemini(k), None))
        for n, k in enumerate(SET["groq_keys"], 1):
            grq.append((f"Q{n}", k, self._model_groq(k), BASE_GROQ))
        if SET.get("openrouter_keys"):
            m_or = self._model_openrouter()
            for n, k in enumerate(SET["openrouter_keys"], 1):
                orr.append((f"R{n}", k, m_or, BASE_OPENROUTER))
        urut = [("gemini", gem), ("groq", grq), ("openrouter", orr)]
        utama_set = SET.get("penyedia_utama", "gemini")
        urut.sort(key=lambda x: x[0] != utama_set)          # penyedia utama di depan, sisanya urutan tetap
        for p in SET.get("penyedia_lain", []):           # penyedia kompatibel OpenAI (OpenRouter, Cerebras, Mistral, dst.)
            nm = re.sub(r"\W", "", p.get("nama", "lain")) or "lain"
            urut.append((f"oa:{nm}", [(f"{nm}{n}", k, list(p.get("models", [])), p.get("base", "").rstrip("/"))
                                      for n, k in enumerate(p.get("keys", []), 1)]))
        for rank, (prov, daftar) in enumerate(urut):
            if not daftar:
                continue
            semua_model = []
            for _, _, ms, _ in daftar:
                for m in ms:
                    if m not in semua_model:
                        semua_model.append(m)
            for idx_m, m in enumerate(semua_model):
                bawaan = jeda_dasar_model(prov, m)
                belajar = self.laju.get(f"{prov}:{m}")
                for label, key, ms, base in daftar:
                    if m in ms:
                        self.kombinasi.append({
                            "id": f"{label}:{m}",
                            "prov": prov,
                            "key": key,
                            "label": label,
                            "model": m,
                            "base": base,
                            "prio": rank * 1000 + idx_m,      # penyedia utama SELALU didahulukan
                            "jeda_dasar": max(bawaan * 0.7, min(60.0, float(belajar))) if belajar else bawaan,
                            "jeda_bawah": bawaan * 0.7,
                            "awal": [],                      # waktu awal request (60 dtk terakhir)
                            "limit_t": 0.0,
                            "fase": 0,
                            "lancar": 0,
                            "next": 0.0,
                            "last_used": 0.0,
                            "busy": 0,
                        })
        if MODE_TERBAIK and self.kombinasi:      # terjemahkan ulang dengan model terbaik: hanya 2 model teratas tiap penyedia
            atas = [c for c in self.kombinasi if c["prio"] % 1000 < 2]
            if atas:
                self.kombinasi = atas
        if not self.kombinasi:
            raise RuntimeError("Belum ada API key. Isi lewat menu Pengaturan (5).")
        print(f"Siap: {len(SET['gemini_keys'])} key Gemini, {len(SET['groq_keys'])} key Groq, "
              f"{len(SET.get('openrouter_keys', []))} key OpenRouter, "
              f"{len(SET.get('penyedia_lain', []))} penyedia lain, {len(self.kombinasi)} kombinasi model.")
        utama = next((pv for pv, d in urut if d), None)
        if utama:
            nama = PENYEDIA.get(utama, (0, 0, utama))[2]
            print(f"AI utama: {nama} (penyedia lain hanya dipakai bila {nama} sedang penuh/habis).")
        if utama and utama != utama_set and utama_set in PENYEDIA:
            print(f"  [Info] Penyedia utama {PENYEDIA[utama_set][2]}, tapi belum ada key-nya: memakai "
                  f"{PENYEDIA.get(utama, (0, 0, utama))[2]}.")

    def _model_gemini(self, key):
        pilihan = list(SET["model_gemini"])
        try:
            r = _http.get(f"{BASE_GEMINI}/models", params={"pageSize": 1000}, headers={"x-goog-api-key": key}, timeout=20)
            if r.status_code == 200:
                aktif = {m["name"].replace("models/", "") for m in r.json().get("models", [])
                         if "generateContent" in m.get("supportedGenerationMethods", [])}
                urut = [m for m in pilihan if m in aktif]
                urut += [m for m in sorted(aktif) if m not in urut and not any(b in m for b in BERBAYAR)
                         and ("flash" in m or "gemma" in m)]
                if urut:
                    return urut
            elif r.status_code in (400, 403):
                print(f"  [Peringatan] Key Gemini ditolak (HTTP {r.status_code}): {r.text[:80]}")
        except Exception as e:
            print(f"  [Info] Gagal cek model Gemini ({e.__class__.__name__}: {str(e)[:70]}), memakai daftar bawaan.")
        return pilihan

    def _model_groq(self, key):
        pilihan = list(SET["model_groq"])
        try:
            r = _http.get(f"{BASE_GROQ}/models", headers={"Authorization": f"Bearer {key}"}, timeout=20)
            if r.status_code == 200:
                aktif = {m["id"] for m in r.json().get("data", []) if m.get("id")}
                urut = [m for m in pilihan if m in aktif]
                urut += [m for m in sorted(aktif) if m not in urut and not any(b in m.lower() for b in BERBAYAR)]
                if urut:
                    return urut
        except Exception as e:
            print(f"  [Info] Gagal cek model Groq ({e.__class__.__name__}: {str(e)[:70]}), memakai daftar bawaan.")
        return pilihan

    def _model_openrouter(self):
        """Model OpenRouter: daftar publik (tanpa key). Mode gratis -> hanya id berakhiran ':free'."""
        pilihan = list(SET.get("model_openrouter") or [])
        gratis = SET.get("openrouter_gratis", True)
        try:
            r = _http.get(f"{BASE_OPENROUTER}/models", timeout=20)
            if r.status_code == 200:
                data = r.json().get("data", [])
                aktif = {}
                for m in data:
                    mid = m.get("id") or ""
                    if not mid or (gratis and not mid.endswith(":free")):
                        continue
                    io = (m.get("architecture") or {}).get("output_modalities") or ["text"]
                    if "text" not in io or not _or_layak(mid):
                        continue
                    aktif[mid] = int(m.get("context_length") or 0)
                urut = [m for m in pilihan if m in aktif]

                def skor(mid):
                    low = mid.lower()
                    i = next((k for k, s_ in enumerate(_OR_SUKA) if s_ in low), len(_OR_SUKA))
                    return (i, -aktif[mid])
                urut += sorted((m for m in aktif if m not in urut and aktif[m] >= 16000), key=skor)
                if urut:
                    return urut[:12]
        except Exception as e:
            print(f"  [Info] Gagal cek model OpenRouter ({e.__class__.__name__}: {str(e)[:70]}), memakai daftar bawaan.")
        return pilihan

    def pilih(self, hindari):
        """Ambil kombinasi yang SIAP dan paling lama menganggur (least-recently-used),
        agar beban menyebar rata ke seluruh key dan model cepat tanpa menumpuk di 1 model."""
        sekarang = time.time()
        fs = SET.get("fase_jeda", [0, 1.5, 3, 6, 12, 25])
        with _kunci:
            ada = [c for c in self.kombinasi if c["id"] not in self.mati and c["key"] not in self.key_mati
                   and c["prov"] not in hindari]
            if not ada:
                return None, None
            par = max(1, int(SET.get("paralel_model", 2) or 1))
            siap = [
                c for c in ada
                if c["busy"] < par and self.cooldown.get(c["id"], 0) <= sekarang and c["next"] <= sekarang
            ]
            utama = min(c["prio"] // 1000 for c in ada)
            if siap and min(c["prio"] // 1000 for c in siap) > utama:
                # penyedia utama hanya sedang menjaga jarak / sibuk sebentar: tunggu, jangan tumpah ke penyedia lain
                t_utama = min(max(self.cooldown.get(c["id"], 0), c["next"], sekarang + (0.3 if c["busy"] >= par else 0))
                              for c in ada if c["prio"] // 1000 == utama) - sekarang
                if t_utama <= float(SET.get("tunggu_utama", 10)):
                    return None, max(0.2, t_utama)
            if siap:
                # Penyedia utama dulu; di dalamnya beberapa model teratas bergiliran agar beban terbagi rata
                min_prio = min(c["prio"] for c in siap)
                kandidat = [c for c in siap if c["prio"] <= min_prio + 3]
                c = min(kandidat, key=lambda x: (x["fase"], x["busy"], x["last_used"]))
                c["busy"] += 1
                c["last_used"] = sekarang
                c["awal"] = [t for t in c["awal"] if t > sekarang - 60] + [sekarang]
                jeda = c["jeda_dasar"] + fs[min(c["fase"], len(fs) - 1)]
                c["next"] = max(c["next"], sekarang + jeda)
                return c, None
            tunggu = min(max(self.cooldown.get(c["id"], 0), c["next"], sekarang + (0.3 if c["busy"] >= par else 0))
                         for c in ada) - sekarang
            return None, max(0.2, tunggu)

    def lepas(self, c):
        with _kunci:
            c["busy"] = max(0, c["busy"] - 1)

    def sukses(self, c):
        """Lancar: fase turun cepat; lama tanpa limit: jeda dasar ikut dipersingkat sedikit demi sedikit."""
        with _kunci:
            c["lim_n"] = 0
            c["err_n"] = 0
            c["lancar"] += 1
            sejak = time.time() - c["limit_t"]
            if c["fase"] > 0 and (c["lancar"] >= 2 or sejak > 30):
                c["fase"] -= 1
                c["lancar"] = 0
            elif c["fase"] == 0 and c["lancar"] >= 4 and sejak > 60 and c["jeda_dasar"] > c["jeda_bawah"]:
                c["jeda_dasar"] = max(c["jeda_bawah"], c["jeda_dasar"] * 0.92)
                c["lancar"] = 0
                self.laju[f"{c['prov']}:{c['model']}"] = round(c["jeda_dasar"], 2)
                self._simpan_laju()

    def kena_limit(self, c):
        """Limit per menit: naikkan fase untuk kombinasi INI saja, dan pelajari laju sebenarnya
        dari jumlah request yang lolos dalam 60 detik terakhir (diingat untuk sesi berikutnya)."""
        with _kunci:
            sekarang = time.time()
            c["lancar"] = 0
            c["lim_n"] = c.get("lim_n", 0) + 1
            c["limit_t"] = sekarang
            c["fase"] = min(c["fase"] + 1, len(SET.get("fase_jeda", [0, 1.5, 3, 6, 12, 25])) - 1)
            lolos = len([t for t in c["awal"] if t > sekarang - 60]) - 1
            target = 60.0 / lolos if lolos >= 2 else c["jeda_dasar"] * 1.25
            c["jeda_dasar"] = min(60.0, max(c["jeda_dasar"] * 1.1, target))
            self.laju[f"{c['prov']}:{c['model']}"] = round(c["jeda_dasar"], 2)
            self._simpan_laju(paksa=True)
            return c["lim_n"]

    def batas_header(self, c, h, token=None):
        """Header batas dari server (Groq/OpenAI): tunggu SEBELUM kena 429, bukan sesudahnya."""
        with _kunci:
            if token:
                c["tok"] = max(int(token), int(c.get("tok", 0) * 0.7))
            sekarang = time.time()
            sisa_tok, sisa_req = _angka_f(h.get("x-ratelimit-remaining-tokens")), _angka_f(h.get("x-ratelimit-remaining-requests"))
            if sisa_tok is not None and c.get("tok") and sisa_tok < c["tok"] * 1.2:
                c["next"] = max(c["next"], sekarang + min(60.0, _durasi(h.get("x-ratelimit-reset-tokens")) + 0.3))
            if sisa_req is not None and sisa_req <= 0:
                self.cooldown[c["id"]] = max(self.cooldown.get(c["id"], 0),
                                             sekarang + max(5.0, _durasi(h.get("x-ratelimit-reset-requests"))))

    def dingin(self, c, detik):
        with _kunci:
            self.cooldown[c["id"]] = time.time() + detik

    def matikan(self, c):
        with _kunci:
            self.mati.add(c["id"])

    def matikan_key(self, c):
        with _kunci:
            self.key_mati.add(c["key"])


KOLAM = None
MODE_TERBAIK = False                # True selama 'terjemahkan ulang dengan model terbaik'
PEMAKAIAN = {"req": Counter(), "token": Counter(), "gagal": Counter()}   # per penyedia, direset tiap Terjemahkan
_kunci_pakai = threading.Lock()


# ---- pemakaian HARIAN per key (tersimpan; ditampilkan di Pengaturan aplikasi). Key tidak disimpan, hanya sidiknya.
_HARIAN = {"data": None, "t": 0.0, "kotor": False}


def hari_kuota():
    """Tanggal 'hari kuota': kuota harian Gemini/Groq direset tengah malam waktu Pasifik (UTC-8, ±15.00 WIB)."""
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() - 8 * 3600))


def waktu_reset_kuota(t=None):
    """Saat kuota harian pulih berikutnya (epoch): tengah malam Pasifik = 08.00 UTC (PST), +5 menit cadangan.
    Saat musim panas (PDT) reset sudah 07.00 UTC, jadi waktu ini tetap sesudahnya."""
    t = time.time() if t is None else t
    hari = int((t - 8 * 3600) // 86400) + 1
    return hari * 86400 + 8 * 3600 + 300


LANJUT_PILIHAN = [None]       # (folder, pilihan menu) proses yang sedang berjalan; diisi aplikasi Android


def file_lanjut_kuota():
    return os.path.join(KERJA, "lanjut_kuota.json")


def catat_lanjut_kuota(pr):
    """Kuota AI habis sebelum selesai: catat game ini agar dilanjutkan otomatis setelah kuota pulih."""
    kini = LANJUT_PILIHAN[0]
    pil = kini[1] if kini and kini[0] == pr.folder and kini[1] in ("A", "2") else "2"
    w = waktu_reset_kuota()
    try:
        os.makedirs(KERJA, exist_ok=True)
        tulis_atomik(file_lanjut_kuota(), json.dumps({"folder": pr.folder, "nama": pr.nama, "pilihan": pil, "waktu": w},
                                                     ensure_ascii=False).encode("utf-8"))
    except OSError:
        pass
    return w


def baca_lanjut_kuota():
    f = file_lanjut_kuota()
    try:
        d = json.loads(_baca(f, encoding="utf-8")) if os.path.exists(f) else None
    except (OSError, ValueError):
        d = None
    if d and not os.path.isdir(d.get("folder") or ""):
        hapus_lanjut_kuota()
        return None
    return d


def hapus_lanjut_kuota(pr=None):
    d = None
    if pr is not None:
        try:
            d = json.loads(_baca(file_lanjut_kuota(), encoding="utf-8"))
        except (OSError, ValueError):
            return
        if d.get("folder") != pr.folder:
            return
    try:
        os.remove(file_lanjut_kuota())
    except OSError:
        pass


def sidik_key(key):
    import hashlib
    return hashlib.sha1(str(key).encode("utf-8")).hexdigest()[:12]


def _file_harian():
    return os.path.join(KERJA, "pemakaian_harian.json")


def baca_pakai_harian():
    d = _HARIAN["data"]
    if d is None or d.get("tanggal") != hari_kuota():
        try:
            d = baca_json_berkas(_file_harian()) if os.path.exists(_file_harian()) else {}
        except Exception:
            d = {}
        if d.get("tanggal") != hari_kuota():
            d = {"tanggal": hari_kuota(), "key": {}}
        _HARIAN["data"] = d
    return d


def simpan_pakai_harian(paksa=False):
    with _kunci_pakai:
        if not _HARIAN["kotor"] or (not paksa and time.time() - _HARIAN["t"] < 5):
            return
        _HARIAN["kotor"], _HARIAN["t"] = False, time.time()
        teks = json.dumps(_HARIAN["data"], ensure_ascii=False)
    try:
        tmp = _file_harian() + ".sementara"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(teks)
        os.replace(tmp, _file_harian())
    except OSError:
        pass


def _catat_harian(c, **ubah):
    if not c.get("key"):
        return
    with _kunci_pakai:
        d = baca_pakai_harian()
        k = d["key"].setdefault(sidik_key(c["key"]), {"prov": c.get("prov", ""), "req": 0, "token": 0, "gagal": 0})
        for nama, v in ubah.items():
            if nama in ("req", "token", "gagal"):
                k[nama] = k.get(nama, 0) + int(v or 0)
            elif nama == "habis_model":
                k[nama] = sorted(set(k.get(nama) or []) | {v})
            else:
                k[nama] = v
        k["terakhir"] = time.strftime("%H:%M")
        _HARIAN["kotor"] = True
    simpan_pakai_harian()


def catat_pakai(c, token=None, ok=True):
    nama = PENYEDIA[c["prov"]][2] if c.get("prov") in PENYEDIA else str(c.get("prov", "lain")).replace("oa:", "")
    with _kunci_pakai:
        PEMAKAIAN["req"][nama] += 1
        if token:
            PEMAKAIAN["token"][nama] += int(token)
        if not ok:
            PEMAKAIAN["gagal"][nama] += 1
    _catat_harian(c, req=1, token=token or 0, gagal=0 if ok else 1)


def ringkas_pakai():
    """'85 request (Gemini 70, Groq 15), ~60 rb token, 9 ditolak/limit' atau ''"""
    with _kunci_pakai:
        req, tok, gg = PEMAKAIAN["req"], PEMAKAIAN["token"], PEMAKAIAN["gagal"]
        n = sum(req.values())
        if not n:
            return ""
        t = f"{n} request (" + ", ".join(f"{k} {v}" for k, v in req.most_common()) + ")"
        tt = sum(tok.values())
        if tt:
            t += f", ~{fmt_angka(tt)} token"
        if sum(gg.values()):
            t += f", {sum(gg.values())} gagal/kena limit"
        return t


FILE_LAJU = os.path.join(KERJA, "laju_ai.json")
BERHENTI = threading.Event()      # diset saat pengguna menekan Hentikan: semua pekerja AI berhenti menunggu


def _angka_f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _durasi(v):
    """'1m2.5s' / '350ms' / '7.66s' / '2h3m' -> detik."""
    if not v:
        return 0.0
    t = 0.0
    for n, sat in re.findall(r"(\d+(?:\.\d+)?)(ms|h|m|s)?", str(v)):
        t += float(n) * {"ms": 0.001, "h": 3600, "m": 60, "s": 1, "": 1}[sat]
    return t


class Jeda:
    """Jarak minimum kecil antar AWAL request (global) agar pekerja tidak menembak serentak."""

    def __init__(self):
        self.k = threading.Lock()
        self.berikut = 0.0

    def tunggu(self):
        gap = float(SET.get("jeda_min", 0.3))
        with self.k:
            now = time.time()
            slot = max(now, self.berikut)
            self.berikut = slot + gap
        if slot > now:
            time.sleep(slot - now)


JEDA = Jeda()


def tunggu_dari(low):
    """Detik tunggu yang diminta server (retry-after / retryDelay / 'try again in 7.5s'), atau None."""
    m = (re.search(r"retry-after=(\d+(?:\.\d+)?)", low) or re.search(r"retrydelay\"?:\s*\"?(\d+(?:\.\d+)?)", low)
         or re.search(r"retry in (\d+(?:\.\d+)?)\s*s", low))
    if m:
        return min(float(m.group(1)) + 1, 120)
    m = re.search(r"try again in (?:(\d+)m)?\s*(?:(\d+(?:\.\d+)?)(ms|s))?", low)
    if m and (m.group(1) or m.group(2)):
        t = int(m.group(1) or 0) * 60
        if m.group(2):
            t += float(m.group(2)) / (1000 if m.group(3) == "ms" else 1)
        return min(t + 1, 120)
    return None


def kebesaran(low):
    """429/413 karena PERMINTAAN terlalu besar untuk model itu (bukan sekadar sibuk): batch harus dibelah, bukan ditunggu."""
    if "request too large" in low or "reduce your message size" in low or "too many tokens in request" in low:
        return True
    m = re.search(r"limit (\d+).{0,80}?requested (\d+)", low, flags=re.S)
    return bool(m and int(m.group(2)) > int(m.group(1)))


def _ra(r):
    ra = r.headers.get("retry-after")
    return f"retry-after={ra} " if ra else ""


def _tolak(teks, jumlah_baris):
    if "|" not in teks and any(p in teks.lower() for p in POLA_TOLAK):
        return True
    return jumlah_baris >= 2 and "|" not in teks


POTONG = "\n@@POTONG@@"          # penanda: balasan terpotong karena batas token keluaran
TINGKAT_PIKIR = ("minimal", "low")  # Gemini 3+: mode "berpikir" dibuat seminimal mungkin (lebih cepat & hemat token)


def _tingkat_pikir(c):
    """thinkingLevel untuk Gemini 3+ ; None = jangan kirim thinkingConfig (model menolak / bukan Gemini 3+)."""
    m = c["model"].lower()
    if "gemma" in m or not re.match(r"gemini-([3-9]|\d{2})", m):
        return None
    i = (0 if ("flash" in m or "lite" in m) else 1) + c.get("pikir_mundur", 0)
    return TINGKAT_PIKIR[i] if i < len(TINGKAT_PIKIR) else None


INSTRUKSI_JSON = ("\n\nFORMAT BALASAN: kembalikan HANYA JSON berisi daftar objek {\"id\": nomor, \"t\": \"terjemahan\"}, "
                  "satu objek per nomor di atas, urut. Pindah baris di dalam terjemahan ditulis <BR>. Tanpa teks lain. "
                  "Untuk ID yang punya PILIHAN ARTI, tambahkan \"pilih\": \"A\"/\"B\"/\"C\"/\"D\" atau \"baru\".")
SKEMA_GEMINI = {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {"id": {"type": "INTEGER"}, "t": {"type": "STRING"},
                                                                         "pilih": {"type": "STRING"}},
                                           "required": ["id", "t"]}}
RE_OBJ_JSON = re.compile(r'\{\s*"id"\s*:\s*"?(\d+)"?\s*,\s*"t"\s*:\s*"((?:[^"\\]|\\.)*)"\s*\}')


def pakai_json(c):
    """Poin 9: balasan JSON terstruktur (bila model mendukung) agar tidak ada baris tanpa ID / komentar AI."""
    return (SET.get("format_balasan", "otomatis") == "otomatis" and not c.get("json_tolak")
            and not c["model"].lower().startswith("gemma"))


def json_ke_baris(teks):
    """JSON [{id,t}] (atau {"hasil":[...]}) -> 'ID|teks' per baris, agar parse_balasan tetap satu jalur.
    Balasan JSON yang terpotong dipulihkan dari objek yang sudah lengkap. None = bukan JSON."""
    t = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", teks.strip())
    def baris(items):
        out = []
        for it in items:
            if isinstance(it, dict) and str(it.get("id", "")).strip().isdigit() and isinstance(it.get("t"), str):
                pl = str(it.get("pilih") or "").strip()
                pl = (pl.upper() + "|") if pl.upper() in ("A", "B", "C", "D") else ("baru|" if pl.lower() == "baru" else "")
                out.append(f"{int(str(it['id']).strip())}|{pl}" + re.sub(r"\r?\n", "<BR>", it["t"]))
        return out
    try:
        j = json.loads(t)
        if isinstance(j, dict):
            j = next((v for v in j.values() if isinstance(v, list)), [j])
        if isinstance(j, list):
            out = baris(j)
            if out or not j:
                return "\n".join(out)
    except ValueError:
        pass
    if not t.startswith(("[", "{")):
        return None
    out = []
    for m in RE_OBJ_JSON.finditer(t):
        try:
            out.append(f"{m.group(1)}|" + re.sub(r"\r?\n", "<BR>", json.loads('"' + m.group(2) + '"')))
        except ValueError:
            pass
    return "\n".join(out) if out else None


def _kirim(c, prompt, sistem, suhu, terjemah=False):
    """Satu permintaan. -> (teks|None, status) ; status: OK | BLOK | HTTP_xxx:isi | ERR:nama
    Bila balasan terpotong karena batas token, teks diberi akhiran POTONG (baris terakhirnya tidak dipercaya).
    terjemah=True: permintaan terjemahan batch; balasan JSON (bila dipakai) diubah jadi baris 'ID|teks'."""
    js = terjemah and pakai_json(c)
    if js:
        prompt = prompt + INSTRUKSI_JSON
    teks, st = _kirim_mentah(c, prompt, sistem, suhu, js)
    if js and teks:
        potong = teks.endswith(POTONG)
        isi = teks[:-len(POTONG)] if potong else teks
        b = json_ke_baris(isi)
        if b is not None:
            teks = b if b.strip() else None
            if teks is None:
                return None, "KOSONG"
    return teks, st


def _kirim_mentah(c, prompt, sistem, suhu, js=False):
    if c["prov"] == "gemini":
        cfg = {"temperature": suhu, "maxOutputTokens": 8192}
        if "2.5" in c["model"] and "pro" not in c["model"]:
            cfg["thinkingConfig"] = {"thinkingBudget": 0}
        elif _tingkat_pikir(c):
            cfg["thinkingConfig"] = {"thinkingLevel": _tingkat_pikir(c)}
        if js:
            cfg["responseMimeType"] = "application/json"
            cfg["responseSchema"] = SKEMA_GEMINI
        payload = {"generationConfig": cfg, "safetySettings": SAFETY}
        if c["model"].startswith("gemma"):
            payload["contents"] = [{"parts": [{"text": f"{sistem}\n\n{prompt}" if sistem else prompt}]}]
        else:
            payload["contents"] = [{"parts": [{"text": prompt}]}]
            if sistem:
                payload["systemInstruction"] = {"parts": [{"text": sistem}]}
        try:
            r = _http.post(f"{BASE_GEMINI}/models/{c['model']}:generateContent", json=payload,
                           headers={"x-goog-api-key": c["key"]}, timeout=120)
        except Exception as e:
            catat_pakai(c, ok=False)
            return None, f"ERR:{e.__class__.__name__}" + (f": {str(e)[:70]}" if str(e) else "")
        if r.status_code != 200:
            catat_pakai(c, ok=False)
            return None, f"HTTP_{r.status_code}:{_ra(r)}{r.text[:2000]}"
        j = r.json()
        catat_pakai(c, (j.get("usageMetadata") or {}).get("totalTokenCount"))
        if j.get("promptFeedback", {}).get("blockReason"):
            return None, "BLOK"
        cands = j.get("candidates") or []
        if not cands:
            return None, "KOSONG"
        if "content" not in cands[0]:
            return None, "BLOK" if cands[0].get("finishReason") in ("PROHIBITED_CONTENT", "SAFETY", "OTHER", "RECITATION") else "KOSONG"
        teks = "".join(p.get("text", "") for p in cands[0]["content"].get("parts", []) if not p.get("thought")).strip()
        if cands[0].get("finishReason") == "MAX_TOKENS":
            return (teks + POTONG, "OK") if teks else (None, "HTTP_413:max_tokens")
        return (teks, "OK") if teks else (None, "KOSONG")
    msgs = ([{"role": "system", "content": sistem}] if sistem else []) + [{"role": "user", "content": prompt}]
    payload = {"model": c["model"], "messages": msgs, "temperature": suhu}
    if js:
        payload["response_format"] = {"type": "json_object"}
        msgs[-1]["content"] += ' Bungkus daftarnya dalam objek: {"hasil": [...]}.'
    if not c.get("pikir_mundur"):
        if "qwen3" in c["model"].lower():
            payload["reasoning_effort"] = "none"
        elif "gpt-oss" in c["model"].lower():
            payload["reasoning_effort"] = "low"
    try:
        hd = {"Authorization": f"Bearer {c['key']}"}
        if c.get("prov") == "openrouter":
            hd.update({"HTTP-Referer": "https://github.com/Eka-Maulana/One-Click-Translate-", "X-Title": "One Click Translate"})
        r = _http.post((c.get("base") or BASE_GROQ) + "/chat/completions", json=payload, headers=hd, timeout=120)
    except Exception as e:
        catat_pakai(c, ok=False)
        return None, f"ERR:{e.__class__.__name__}" + (f": {str(e)[:70]}" if str(e) else "")
    try:
        catat_pakai(c, ((r.json().get("usage") or {}).get("total_tokens") if r.status_code == 200 else None),
                    ok=r.status_code == 200)
    except ValueError:
        catat_pakai(c, ok=False)
    if KOLAM is not None and "id" in c:
        try:
            KOLAM.batas_header(c, r.headers, ((r.json().get("usage") or {}).get("total_tokens") if r.status_code == 200 else None))
        except ValueError:
            pass
    if r.status_code != 200:
        return None, f"HTTP_{r.status_code}:{_ra(r)}{r.text[:2000]}"
    pil = r.json().get("choices") or []
    if pil and pil[0].get("finish_reason") == "content_filter":
        return None, "BLOK"
    teks = ((pil[0].get("message", {}).get("content") or "") if pil else "").strip()
    teks = re.sub(r"<think>.*?</think>", "", teks, flags=re.S).strip()
    if pil and pil[0].get("finish_reason") == "length":
        return (teks + POTONG, "OK") if teks else (None, "HTTP_413:length")
    return (teks, "OK") if teks else (None, "KOSONG")


def _tes_palsu(prompt, sistem=None):
    """Mode uji tanpa internet (PENERJEMAH_TES=1): balas 'ID|[TL] teks'."""
    out = []
    time.sleep(float(os.environ.get("PENERJEMAH_TES_LAMBAT", "0") or 0))
    if os.environ.get("PENERJEMAH_TES_LOG"):
        with open(os.environ["PENERJEMAH_TES_LOG"], "a", encoding="utf-8") as lf:
            lf.write("=====SISTEM=====\n" + (sistem or "") + "\n=====PROMPT=====\n" + prompt + "\n")
    if "berkas analisis PADAT" in prompt:
        return "CERITA: Alice adalah gadis ceria.\nHUBUNGAN: Alice dan Bob bersahabat.\nTOKOH:\nアリス -> Alice | perempuan | aku-kamu, lembut\nボブ -> = | laki-laki | gue-lo"
    if "Perbarui analisisnya" in prompt:
        return ("CERITA: Alice dan Bob mulai berpetualang.\nTOKOH:\nアリス -> Alisu | perempuan | aku-kamu, lembut, pemalu\n"
                "ボブ -> = | laki-laki | gue-lo\nカイ -> Kai | laki-laki | formal")
    pilih = set(int(x) for x in re.findall(r"^#(\d+)$", prompt, re.M))
    for b in prompt.splitlines():
        m = re.match(r"^(\d+)\|(.*)$", b)
        if m:
            isi = m.group(2)
            if os.environ.get("PENERJEMAH_TES_LATIN"):       # uji: huruf Jepang diganti huruf Latin (tanda baca tetap)
                isi = JP.sub("a", isi)
            out.append(f"{m.group(1)}|" + ("A|" if int(m.group(1)) in pilih else "") + f"(TL) {isi}")
    return "\n".join(out) if out else "(TL) glosarium uji"


DAYA = None          # aplikasi Android mengisi: fungsi -> {"persen": int, "suhu": float, "cas": bool} atau None
_HEMAT = [0.0, ""]


def alasan_hemat():
    """"" bila normal; selain itu alasan mode hemat daya (baterai lemah / HP panas). Dicek paling sering 30 detik sekali."""
    if DAYA is None or not SET.get("hemat_daya", True):
        return ""
    if time.time() - _HEMAT[0] < 30:
        return _HEMAT[1]
    alasan = ""
    try:
        d = DAYA() or {}
        if d.get("suhu") is not None and d["suhu"] >= 42:
            alasan = f"HP panas ({d['suhu']:.0f} C)"
        elif d.get("persen") is not None and d["persen"] <= 20 and not d.get("cas"):
            alasan = f"baterai {d['persen']}%"
    except Exception:
        alasan = ""
    _HEMAT[:] = [time.time(), alasan]
    return alasan


def jumlah_pekerja():
    """Pekerja paralel. 0 = otomatis: 3 per API key (min 3, maks 16). Kolam tetap menahan laju per key+model,
    jadi pekerja tambahan hanya menunggu giliran, tidak membuat kena limit."""
    try:
        n = int(SET.get("pekerja", 0) or 0)
    except (TypeError, ValueError):
        n = 0
    if n <= 0:
        n = 3 if KOLAM is None or not KOLAM.kombinasi else max(3, min(16, 3 * len({c["key"] for c in KOLAM.kombinasi})))
    if alasan_hemat():
        n = min(n, 2)
    return n


def siapkan_kolam():
    """Pastikan kolam key/model AI sudah dibangun (dipakai menu di luar 'Terjemahkan')."""
    global KOLAM
    BERHENTI.clear()
    if KOLAM is None and not os.environ.get("PENERJEMAH_TES"):
        KOLAM = Kolam()
        KOLAM.bangun()


def panggil_ai(prompt, sistem=None, suhu=0.3, baris=1, hindari=None, tandai_potong=False):
    """-> (teks, label, status) ; status OK | BLOK | HABIS. Ganti key/model/penyedia otomatis.
    tandai_potong=True: balasan terpotong tetap dikembalikan dengan akhiran POTONG (untuk parse_balasan)."""
    if os.environ.get("PENERJEMAH_TES"):
        t = _tes_palsu(prompt, sistem)
        if tandai_potong and os.environ.get("PENERJEMAH_TES_POTONG") and t.count("\n") >= 2:
            t = t[:t.rfind("\n") + 6] + POTONG       # uji: baris terakhir setengah jadi
        return t, "TES", "OK"
    hindari = set(hindari or ())
    blok, percobaan, mulai_tunggu = False, 0, None
    henti = BERHENTI
    while percobaan < 40:
        if henti.is_set():
            raise KeyboardInterrupt
        c, tunggu = KOLAM.pilih(hindari)
        if c is None and tunggu is None:
            return None, None, ("BLOK" if blok else "HABIS")
        if c is None:                                   # semua kombinasi cooldown/sibuk: menunggu BUKAN percobaan
            mulai_tunggu = mulai_tunggu or time.time()
            if time.time() - mulai_tunggu > SET.get("maks_tunggu", 1200):
                return None, None, ("BLOK" if blok else "HABIS")
            henti.wait(min(tunggu, 2))
            continue
        mulai_tunggu = None
        percobaan += 1
        JEDA.tunggu()
        try:
            teks, st = _kirim(c, prompt, sistem, suhu, terjemah=tandai_potong)
        finally:
            KOLAM.lepas(c)
        if st == "OK":
            if _tolak(teks, baris):
                blok = True
                if c["prov"] == "gemini":
                    hindari.add("gemini")
                continue
            KOLAM.sukses(c)
            if teks.endswith(POTONG) and not tandai_potong:
                teks = teks[:-len(POTONG)]
            return teks, c["id"], "OK"
        if st == "BLOK":
            blok = True
            if c["prov"] == "gemini":
                hindari.add("gemini")
            continue
        if st == "KOSONG":
            KOLAM.dingin(c, 5)
        elif st.startswith("ERR:"):
            c["err_n"] = c.get("err_n", 0) + 1
            KOLAM.dingin(c, min(60, 5 * c["err_n"]))
        else:
            kode, isi = st[5:8], st[9:]
            low = isi.lower()
            if kode in ("429", "402"):
                if kode == "402" or "limit: 0" in low or any(x in low for x in ("perday", "per day", "per-day", "daily", "credit", "balance")):
                    UI.info(f"  [Kuota habis] {c['id']} dinonaktifkan untuk sesi ini; pindah ke model/AI berikutnya.")
                    KOLAM.matikan(c)
                    if c.get("prov") == "openrouter" and "free-models-per-day" in low:   # kuota gratis harian per akun
                        for c2 in KOLAM.kombinasi:
                            if c2["key"] == c["key"] and c2["model"].endswith(":free"):
                                KOLAM.matikan(c2)
                    _catat_harian(c, habis=time.strftime("%H:%M"), habis_model=c.get("model", ""))
                elif kebesaran(low):
                    return None, None, "BLOK"          # batch kebesaran untuk model ini: pemanggil membelahnya
                else:                                   # limit per menit: naikkan fase jeda KOMBINASI INI saja
                    n = KOLAM.kena_limit(c)
                    _catat_harian(c, limit_t=int(time.time()))
                    fs = SET.get("fase_jeda", [0, 1.5, 3, 6, 12, 25])
                    w = tunggu_dari(low) or max(4.0, c["jeda_dasar"] + fs[min(c["fase"], len(fs) - 1)])
                    if n >= 6:                          # limit berturut-turut: istirahatkan lebih lama
                        w = max(w, 90)
                    KOLAM.dingin(c, w)
                    if n in (1, 6):
                        UI.info(f"  [Limit/menit] {c['id']} istirahat ~{int(w)} dtk; pekerja memakai model lain.")
            elif kode in ("500", "502", "503", "504"):
                c["err_n"] = c.get("err_n", 0) + 1
                KOLAM.dingin(c, min(90, 8 * c["err_n"]))
            elif kode in ("401", "403") or "api key" in low or "api_key" in low or "leaked" in low:
                UI.info(f"  [Key ditolak] {c['label']} ({kode}): {isi[:90]}")
                KOLAM.matikan_key(c)
                _catat_harian(c, ditolak=time.strftime("%H:%M"))
            elif kode == "413":
                return None, None, "BLOK"
            elif kode in ("400", "404"):
                if "too long" in low or "context" in low or "reduce the length" in low:
                    return None, None, "BLOK"
                if (tandai_potong and kode == "400" and not c.get("json_tolak")
                        and any(x in low for x in ("json", "response_format", "schema", "mime"))):
                    c["json_tolak"] = True                  # model tak mendukung balasan JSON: pakai format baris
                    continue
                if kode == "400" and ("thinking" in low or "reasoning" in low) and c.get("pikir_mundur", 0) < 2:
                    c["pikir_mundur"] = c.get("pikir_mundur", 0) + 1      # model menolak pengaturan berpikir: longgarkan, coba lagi
                    continue
                KOLAM.matikan(c)
            else:
                KOLAM.dingin(c, 10)
    return None, None, ("BLOK" if blok else "HABIS")



RE_KOMENTAR_AI = re.compile(r"^\s*(```|-{3,}\s*$|\*\*|#{1,3}\s|\((catatan|note)\b|(catatan|note|keterangan|penjelasan|"
                            r"terjemahan|translation|explanation)\s*[:：])", re.I)


RE_PILIH = re.compile(r"^\s*([A-Da-d]|baru|BARU)\s*\|(.*)$", re.S)


def parse_balasan(teks, ids_valid, br=None, pilihan=None):
    """Urai balasan 'ID|terjemahan'. Baris tanpa ID dianggap lanjutan (<BR>) ID sebelumnya, KECUALI:
    - tampak seperti komentar/format AI (Catatan:, ```, **, ---) -> diabaikan sampai ID berikutnya;
    - jumlah barisnya jauh melebihi aslinya (br = {id: jumlah pindah baris di asli}) -> ID itu ditolak & diulang.
    Balasan terpotong (akhiran POTONG): ID terakhir ditolak karena kalimatnya mungkin setengah jadi."""
    potong = teks.endswith(POTONG)
    if potong:
        teks = teks[:-len(POTONG)]
    hasil, cur, tolak, urut = {}, None, set(), []
    for b in teks.splitlines():
        m = re.match(r"^\s*[-*\u2022]?\s*(\d+)\s*\|(.*)$", b)
        if m and int(m.group(1)) in ids_valid:
            cur = int(m.group(1))
            hasil[cur] = m.group(2).strip()
            urut.append(cur)
        elif cur is not None and b.strip():
            if RE_KOMENTAR_AI.match(b):
                cur = None
                continue
            hasil[cur] += "<BR>" + b.strip()
            if br is not None and hasil[cur].count("<BR>") > br.get(cur, 0) + 2:
                tolak.add(cur)
    if potong and urut:
        tolak.add(urut[-1])
    for k in list(hasil):                     # 'ID|A|teks' / 'ID|baru|teks' : pilihan arti tersimpan
        m = RE_PILIH.match(hasil[k])
        if m:
            hasil[k] = m.group(2).strip()
            if pilihan is not None:
                pilihan[k] = m.group(1).upper() if len(m.group(1)) == 1 else "baru"
    return {k: v for k, v in hasil.items() if v.strip() and k not in tolak}


# ==========================================================
# PENERJEMAHAN
# ==========================================================
def pola_engine(pr):
    if pr.engine in VN_ENGINE:
        return VN_ENGINE[pr.engine]["pola"]
    if pr.engine == "GODOT":
        return KODE_GODOT
    if pr.engine == "UNITY":
        return KODE_UNITY
    if pr.engine in ("TYRANO", "KIRIKIRI"):
        return KODE_TYRANO
    return KODE_RENPY if pr.engine == "RENPY" else KODE_RPGM


RE_NAMA_KOTAK = re.compile(r"\\n[cr]?<([^<>\n]{1,24})>", re.I)      # Yanfly/VisuStella: \n<Nama>
_ES = set("el la los las de que y en un una es por con para se su al lo como más pero sus le ya este sí porque esta entre "
          "cuando muy sin sobre también hasta hay donde quien desde todo nos durante todos uno les ni contra otros ese eso "
          "ante ellos esto antes algunos qué unos yo otro otra él tanto esa estos mucho nada ella estar estas algo tengo "
          "tiene quiero está estoy gracias hola vamos puedo eres soy aquí ahora bien puedes tu mi vida".split())
_EN = set("the and is are you to of in that it for on with as this was i we be have not but at my your what do can will "
          "he she they there here from his her our just so if yes get go all out up".split())


def terlihat_inggris(teks):
    """True bila teks (di luar kode) tampak berbahasa Inggris: >= 5 kata dan >= 35% kata umum Inggris."""
    t = re.sub(r"\[[^\]]*\]|\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z]+|\\.|<[A-Za-z/!][^>]*>|[<>]|\{\d+\}", " ", RE_NAMA_KOTAK.sub(r" \1 ", teks))
    kata = re.findall(r"[a-z']+", t.lower())
    return len(kata) >= 5 and sum(w in _EN for w in kata) / len(kata) >= 0.35


_ID = set("yang dan aku kamu tidak ini itu di ke dari dengan untuk apa ada sudah akan bisa saya kita kami mereka dia "
           "juga sangat tapi atau karena kalau jika belum lagi saja hanya harus mau ingin sini sana seperti oleh dalam "
           "pada lebih sedang masih begitu kenapa bagaimana siapa kapan mana ya kok sih dong lho deh nggak gak enggak "
           "aja banget sekarang nanti tadi terima kasih maaf tolong selamat".split())


def terlihat_indonesia(teks):
    """True bila teks (di luar kode) tampak berbahasa Indonesia: >= 4 kata dan >= 30% kata umum Indonesia."""
    t = re.sub(r"\[[^\]]*\]|\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z]+|\\.|<[A-Za-z/!][^>]*>|[<>]|\{\d+\}", " ", RE_NAMA_KOTAK.sub(r" \1 ", teks))
    kata = re.findall(r"[a-z']+", t.lower())
    return len(kata) >= 4 and sum(w in _ID for w in kata) / len(kata) >= 0.30


def salah_bahasa(teks):
    """Hasil AI tampak bukan bahasa tujuan (Inggris saat tujuan Indonesia, Indonesia saat tujuan Inggris)."""
    return terlihat_indonesia(teks) if tujuan_en() else terlihat_inggris(teks)


def deteksi_bahasa_teks(teks):
    """Perkiraan bahasa satu teks: Jepang (termasuk CJK/Korea) | Inggris | Spanyol | ? (tak jelas, mis. kata tunggal)."""
    t = re.sub(r"\[[^\]]*\]|\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z]+|\\.|<[A-Za-z/!][^>]*>|[<>]|\{\d+\}", " ", RE_NAMA_KOTAK.sub(r" \1 ", teks))
    if JP.search(t) or re.search(r"[\uac00-\ud7af]", t):
        return "Jepang"
    kata = re.findall(r"[A-Za-z\u00c0-\u00ff']+", t.lower())
    if not kata:
        return "?"
    es = sum(k in _ES for k in kata) + 3 * len(re.findall(r"[\u00f1\u00e1\u00e9\u00ed\u00f3\u00fa\u00fc\u00bf\u00a1]", t.lower()))
    en = sum(k in _EN for k in kata)
    return "Spanyol" if es > en else ("Inggris" if en > es else "?")


def bahasa_efektif(entries):
    """Bahasa sumber yang dipakai untuk menandai 'bahasa lain'. Campuran Jepang/Inggris dianggap Jepang."""
    b = deteksi_bahasa(entries)
    return "Jepang" if b.startswith("campuran") else b


def adalah_bahasa_lain(teks, bahasa):
    """True bila teks jelas BUKAN bahasa sumber (dicek lokal, tanpa token). Contoh: baris Inggris di game Jepang."""
    if bahasa not in ("Jepang", "Inggris", "Spanyol"):
        return False
    t = re.sub(r"\{\d+\}", " ", teks)
    if not HURUF.search(t):
        return False
    d = deteksi_bahasa_teks(t)
    if bahasa == "Jepang":
        # Kalimat Inggris di game Jepang tetap diterjemahkan ke Indonesia (kecuali saring_bahasa aktif).
        return d != "Jepang" and not (d == "Inggris" and not SET.get("saring_bahasa"))
    return d not in (bahasa, "?")


def tandai_lain(entries, pola, bahasa=None):
    """Tandai entri yang terjemahannya masih sama dengan asli DAN berbahasa lain (bukan bahasa sumber).
    Entri bertanda 'lain' tidak diulang di menu 2 dan tidak dihitung 'sama dengan asli'.
    Tanda lama yang ternyata keliru dilepas. -> jumlah entri yang berubah tandanya."""
    bahasa = bahasa or bahasa_efektif(entries)
    n = 0
    for e in entries:
        if e.get("lain") and not adalah_bahasa_lain(pola.sub(" ", e["original"]), bahasa):
            del e["lain"]          # tanda lama yang keliru (mis. kalimat Inggris berawalan kode \\C[2]): diterjemahkan lagi
            n += 1
            continue
        if e.get("lain") or e.get("kind") not in KIND_ULANG or e.get("bukan_lain") or e.get("kamus") == "setara":
            continue
        o, t = e["original"].strip(), e["translation"].strip()
        if o and t == o and adalah_bahasa_lain(pola.sub(" ", e["original"]), bahasa):
            e["lain"] = True
            n += 1
    return n


def deteksi_bahasa(entries):
    pilih = SET["bahasa_sumber"]
    if pilih in ("Jepang", "Inggris", "Spanyol"):
        return pilih
    teks = [e["original"] for e in entries if e.get("kind") in ("dialog", "database")][:400]
    if not teks:
        return "campuran"
    jp = sum(1 for t in teks if JP.search(t))
    return "Jepang" if jp / len(teks) > 0.3 else ("Inggris" if jp / len(teks) < 0.05 else "campuran Jepang/Inggris")


def buat_glosarium(pr, entries, bahasa):
    if os.path.exists(pr.file_glos):
        return _baca(pr.file_glos, encoding="utf-8").strip()
    print("Membuat glosarium (sekali saja, boleh Anda edit setelahnya)...")
    sampel = []
    for i, e in enumerate(entries):
        o = e["original"].replace("\n", " ").strip()
        if not o or not HURUF.search(o):
            continue
        if SET["saring_bahasa"] and bahasa in ("Jepang", "Inggris", "Spanyol") and deteksi_bahasa_teks(o) not in (bahasa, "?"):
            continue
        if e.get("kind") in ("nama", "database") or i < 100 or i % 7 == 0:
            sampel.append(f"[{e.get('kind', '')}] {o[:110]}")
    ringkasan = "\n".join(sampel)[:16000]
    prompt = (f"Dari cuplikan naskah game berbahasa {bahasa} ini, buat glosarium PADAT (maks 1800 karakter), format:\n"
              "NAMA: asli -> penulisan Latin/Romaji | gender | panggilan/gaya bicara (aku-kamu / gue-lo / formal)\n"
              f"Lalu 3 baris: hubungan antar tokoh, nuansa cerita, istilah khusus berulang beserta padanannya dalam {nama_tujuan()}.\n"
              "Tanpa basa-basi.\n\n" + ringkasan)
    teks, label, st = panggil_ai(prompt, suhu=0.2)
    if st != "OK":
        print("[Info] Glosarium dilewati (AI tidak tersedia). Anda bisa menulisnya manual di", pr.file_glos)
        return ""
    with open(pr.file_glos, "w", encoding="utf-8") as f:
        f.write(teks)
    print(f"Glosarium disimpan ({label}). Cek/edit: {pr.file_glos}")
    return teks


def taksir_token(s):
    """Perkiraan kasar jumlah token: huruf CJK ~1 token/huruf, huruf Latin ~0,27 token/huruf."""
    return int(sum(1.0 if ord(c) >= 0x2E80 else 0.27 for c in s))


def fmt_angka(n):
    return f"{n / 1000:.1f} rb".replace(".", ",") if n >= 1000 else str(n)


def _rapikan_jp(t):
    t = re.sub(r"[っッ]+", "", t)                   # jeda napas: tidak ada padanannya
    t = re.sub(r"(?<=[A-Za-z])ー+", "", t)           # pemanjang vokal di belakang huruf Latin
    t = re.sub(r"ー+", "—", t)
    for a, b in (("！", "!"), ("？", "?"), ("～", "~"), ("　", " ")):
        t = t.replace(a, b)
    return re.sub(r"[ \t]{2,}", " ", t)


def bersihkan_sisa_jp(ori, tl, pola=None):
    """Rapikan sisa aksara Jepang yang sering lolos (っ, ー, tanda baca lebar), di luar kode game."""
    if not JP.search(ori) or tl.strip() == ori.strip():
        return tl
    if pola is None:
        return _rapikan_jp(tl)
    hasil, akhir = [], 0
    for m in pola.finditer(tl):
        hasil.append(_rapikan_jp(tl[akhir:m.start()]))
        hasil.append(m.group(0))
        akhir = m.end()
    hasil.append(_rapikan_jp(tl[akhir:]))
    return "".join(hasil)


def sisa_jp(e_original, tl, pola):
    """True bila asli berbahasa Jepang tetapi terjemahan masih memuat kana/kanji (di luar kode game)."""
    return bool(JP.search(pola.sub("", e_original)) and JP.search(pola.sub("", tl)))


def buang_gema(ori, tl):
    """Model kadang membalas 'teks asli -> terjemahan'. Buang bagian asli di depan, sisakan terjemahannya."""
    o, t = ori.strip(), tl.strip()
    if len(o) < 2 or len(t) <= len(o) or not t.startswith(o):
        return tl
    sisa = t[len(o):]
    m = (re.match(r"^[ \t]*(?:->|=>|→|⇒|\|)[ \t]*", sisa) or re.match(r"^[ \t]*\n+[ \t]*", sisa)
         or re.match(r"^[ \t]+[=:/—–-][ \t]+", sisa))
    if not m:
        return tl
    r = sisa[m.end():].strip()
    return r if r else tl


def bersihkan_gema(entries, pola=None):
    n = 0
    for e in entries:
        tl = e.get("translation", "")
        if tl.strip():
            b = bersihkan_sisa_jp(e["original"], buang_gema(e["original"], rapikan_br(e["original"], tl)), pola)
            if b != tl:
                e["translation"] = b
                n += 1
    return n


ATURAN_NAMA = {
    "romaji": ("- NAMA (orang, tempat, kelompok, nama panggilan): JANGAN diartikan maknanya. Nama berhuruf Jepang ditulis "
               "dengan alfabet Latin (Romaji Hepburn, tanpa tanda makron: Ōta -> Ota, Yūki -> Yuki), mis. 桜 -> Sakura, 田中 -> Tanaka, "
               "agar pemain umum tahu cara memanggilnya. Nama yang sudah berhuruf Latin dibiarkan. @@SAPAAN@@ Ikuti glosarium/istilah wajib bila ada. "
               "Berlaku juga untuk nama BENDA & kemampuan (item, skill, sihir/magic, senjata, armor, status, kelas, jurusan): "
               "jangan diartikan; yang Jepang ditulis Romaji (ポーション -> Potion/Poshon sesuai lafal, 火炎 -> Kaen), yang sudah Latin dibiarkan. "
               "Gunakan penulisan yang SAMA setiap kali nama itu muncul. Kata umum (bukan nama) tetap diterjemahkan."),
    "bebas": "- Nama tokoh ditulis Latin/Romaji sesuai glosarium, jangan diartikan. @@SAPAAN@@",
}

SAPAAN_JP = {
    True: ("Sufiks sapaan setelah nama WAJIB dipertahankan agar tetap natural: さん -> -san, くん/君 -> -kun, ちゃん -> -chan, "
           "様 -> -sama, 殿 -> -dono, 先輩 -> -senpai, 先生 -> -sensei (mis. 桜ちゃん -> Sakura-chan, 田中先輩 -> Tanaka-senpai). "
           "Jangan diganti Kak/Bu/Pak/Tuan dan jangan dibuang. Sapaan keluarga tanpa nama (お兄ちゃん, お母さん) tetap diterjemahkan "
           "(Kakak, Ibu)."),
    False: "Sufiks sapaan (さん/くん/ちゃん/様/先輩/先生) diterjemahkan ke sapaan Indonesia yang sesuai (Kak, Pak, Bu, Tuan, Nona).",
}


ATURAN_NAMA_EN = {
    "romaji": ("- NAMES (people, places, groups, nicknames): do NOT translate their meaning. Japanese names are written in Latin "
               "letters (Hepburn romaji without macrons: Ōta -> Ota, Yūki -> Yuki), e.g. 桜 -> Sakura, 田中 -> Tanaka. Names already "
               "in Latin letters stay as they are. @@SAPAAN@@ Follow the glossary/required terms if given. "
               "The same applies to names of ITEMS & abilities (items, skills, magic, weapons, armor, states, classes): keep the "
               "established English game term when one exists (ポーション -> Potion), otherwise romaji. "
               "Use the SAME spelling every time a name appears. Ordinary words (not names) are translated."),
    "bebas": "- Character names are written in Latin letters/romaji following the glossary, never translated. @@SAPAAN@@",
}
SAPAAN_JP_EN = {
    True: ("Honorific suffixes after names MUST be kept so it stays natural: さん -> -san, くん/君 -> -kun, ちゃん -> -chan, "
           "様 -> -sama, 殿 -> -dono, 先輩 -> -senpai, 先生 -> -sensei (e.g. 桜ちゃん -> Sakura-chan, 田中先輩 -> Tanaka-senpai). "
           "Do not replace them with Mr./Miss and do not drop them. Family terms without a name (お兄ちゃん, お母さん) are "
           "translated (big brother, Mom)."),
    False: "Honorific suffixes (さん/くん/ちゃん/様/先輩/先生) are rendered as natural English (dropped, or Mr./Ms./Lord/Senpai when needed).",
}
NAMA_TUJUAN = {"Indonesia": "bahasa Indonesia", "Inggris": "bahasa Inggris"}


def bahasa_tujuan():
    """'Indonesia' (bawaan) atau 'Inggris'."""
    return "Inggris" if str(SET.get("bahasa_tujuan", "")).strip().lower() in ("inggris", "english", "en") else "Indonesia"


def tujuan_en():
    return bahasa_tujuan() == "Inggris"


def nama_tujuan():
    return NAMA_TUJUAN[bahasa_tujuan()]


def aturan_nama_kini():
    if tujuan_en():
        a = ATURAN_NAMA_EN.get(SET.get("aturan_nama", "romaji"), ATURAN_NAMA_EN["romaji"])
        return a.replace("@@SAPAAN@@", SAPAAN_JP_EN[bool(SET.get("pertahankan_sapaan", True))])
    a = ATURAN_NAMA.get(SET.get("aturan_nama", "romaji"), ATURAN_NAMA["romaji"])
    return a.replace("@@SAPAAN@@", SAPAAN_JP[bool(SET.get("pertahankan_sapaan", True))])


BAHASA_EN = {"Jepang": "Japanese", "Inggris": "English", "Spanyol": "Spanish"}


def sistem_inggris(mesin, bahasa, saring):
    """Instruksi sistem bila bahasa tujuan = Inggris (placeholder sama dengan versi Indonesia)."""
    src = BAHASA_EN.get(str(bahasa), "the original language" if "campuran" in str(bahasa) else str(bahasa))
    return (
        f"You are a professional game translator ({mesin}) from {src} into natural, fluent English (conversational, clean spelling).\n"
        "@@KONTEKS@@\n\n"
        "RULES:\n"
        "- Input is one line per item: 'ID|text'. Reply ONLY with 'ID|translation', one line per ID, no explanations/markdown.\n"
        "- <BR> = a line break inside one ID; you may move it, but keep it inside the same ID.\n"
        "- {1} {2} etc. are game codes. Copy them EXACTLY, same count, never translate them; their order may follow English grammar.\n"
        "- Translate whole sentences in context; natural English that fits each character's personality.\n"
        "- Convey meaning & nuance, not word for word. Sentence-final particles (よ/ね/な/ぞ/わ) become tone, not extra words.\n"
        "- Keep the tone, emotion, and politeness/rudeness of the original: do not censor, soften, summarize or add. "
        "Stutters & sounds (I-I, ugh, hmph) and … ! ? are kept.\n"
        "- Menus & system: short, standard English game terms (New Game, Continue, Save, Load, Options, Quit); "
        "abbreviations like HP/MP/EXP/ATK stay.\n"
        "@@ATURAN_NAMA@@\n"
        "- The whole result must be English; no hiragana/katakana/kanji left. Moans/onomatopoeia in Latin letters "
        "(ah, nngh, haa, *thump*), no small っ/ッ.\n"
        "- Reply ONLY with the translation. Do not repeat the original and do not use arrows or other separators.\n"
        "- Short texts (menus, item/skill names, terms): short and consistent.\n"
        "- Lines that start with or contain tokens {1} {2} are still normal sentences: translate the text, only copy the tokens.\n"
        "- Break lines only with <BR>; never <br>, <br/>, \\n or other HTML tags.\n"
        "- Sections like 'KONTEKS', 'PEMBICARA', 'TOKOH', 'ISTILAH' are reference only (written in Indonesian); "
        "never translate them into the reply."
        + (f"\n- ONLY translate {src} text. If a text (after 'ID|') is not {src}, rewrite it EXACTLY as is." if saring else
           "\n- Text in other languages is also translated into English.")
    )


# ---------- kata ganti per pasangan tokoh ----------
_RE_KG = re.compile(r"(?<![\w-])(aku|saya|gue|gua|kamu|anda|lo|lu|kau|engkau)(?![\w-])", re.I)
_KG = {"aku": (1, "aku"), "saya": (1, "saya"), "gue": (1, "gue"), "gua": (1, "gue"),
       "kamu": (2, "kamu"), "anda": (2, "Anda"), "lo": (2, "lo"), "lu": (2, "lo"), "kau": (2, "kau"), "engkau": (2, "engkau")}


def lawan_bicara(entries, i, jauh=6):
    """Tokoh yang kemungkinan diajak bicara: pembicara dialog sebelumnya (file sama) yang bukan dirinya."""
    e = entries[i]
    pem, f = e.get("pembicara"), e.get("file")
    if not pem:
        return None
    for j in range(i - 1, max(-1, i - 1 - jauh), -1):
        x = entries[j]
        if x.get("file") != f:
            break
        p = x.get("pembicara")
        if p and p != pem:
            return p
    return None


class GayaGanti:
    """Hitung kata ganti (aku/saya/gue + kamu/Anda/lo) yang sudah dipakai tiap pasangan pembicara -> lawan bicara,
    supaya batch berikutnya memakai gaya yang sama (Sakura ke Taro selalu aku-kamu, ke guru saya-Anda)."""

    def __init__(self, entries):
        self.entries = entries
        self.hit = {}
        for i, e in enumerate(entries):
            tl = e.get("translation") or ""
            if e.get("pembicara") and tl.strip() and tl != e.get("original"):
                self.tambah(i, tl)

    def tambah(self, i, tl):
        e = self.entries[i]
        pem = e.get("pembicara")
        if not pem or not tl:
            return
        kunci = (pem, lawan_bicara(self.entries, i) or "")
        for m in _RE_KG.finditer(tl):
            org, kata = _KG[m.group(1).lower()]
            c = self.hit.setdefault(kunci, ({}, {}))[org - 1]
            c[kata] = c.get(kata, 0) + 1

    def _dominan(self, c):
        if not c:
            return None
        kata, n = max(c.items(), key=lambda x: x[1])
        return kata if n >= 2 and n >= 0.6 * sum(c.values()) else None

    def ringkas(self, pem, lawan):
        h = self.hit.get((pem, lawan or "")) or self.hit.get((pem, ""))
        if not h:
            return None
        a, b = self._dominan(h[0]), self._dominan(h[1])
        if not a and not b:
            return None
        return f"{a or '?'}/{b or '?'}"

    def baris_prompt(self, ids):
        out, sudah = [], set()
        for i in ids:
            pem = self.entries[i].get("pembicara")
            if not pem:
                continue
            law = lawan_bicara(self.entries, i)
            k = (pem, law)
            if k in sudah:
                continue
            sudah.add(k)
            r = self.ringkas(pem, law)
            if r:
                out.append(f"{pem}" + (f" -> {law}" if law else "") + f": {r}")
        return out[:12]


# ---------- kamus onomatope bersama ----------
ONOMATOPE = {
    "ドキドキ": "deg-degan", "ドキッ": "deg!", "ワクワク": "tak sabar (senang)", "ニコニコ": "senyum-senyum",
    "ニヤニヤ": "nyengir", "ニヤッ": "nyengir", "イライラ": "kesal", "ムカムカ": "jengkel / mual", "ゴロゴロ": "gluduk (guruh) / bermalas-malasan",
    "ガタガタ": "gemetar / berderak", "ブルブル": "gemetar", "キラキラ": "berkilauan", "ピカピカ": "mengilap", "ザーザー": "(hujan) deras",
    "シーン": "(hening)", "ドーン": "DUAR", "ドカン": "DUAR", "バン": "BRAK / DOR", "ガシャン": "PRANG", "パチパチ": "plok-plok (tepuk tangan)",
    "ペコペコ": "keroncongan / membungkuk-bungkuk", "グーグー": "krok-krok (perut) / ngorok", "スヤスヤ": "(tidur) pulas", "フワフワ": "lembut, empuk",
    "モフモフ": "empuk berbulu", "プニプニ": "kenyal", "ベタベタ": "lengket / nempel terus", "ヒソヒソ": "bisik-bisik", "ゴクッ": "glek",
    "ゴクリ": "glek", "ギクッ": "deg! (kaget)", "ハッ": "ah! (tersadar)", "チッ": "cih", "フン": "hmph", "フフ": "hehe", "クスクス": "cekikikan",
    "ゲラゲラ": "terbahak-bahak", "ガーン": "jleb (syok)", "ジーッ": "(menatap lekat)", "グスッ": "hiks", "シクシク": "terisak-isak",
    "ポロポロ": "(air mata) berlinang", "ペロペロ": "jilat-jilat", "チュッ": "cup (cium)", "ギュッ": "(memeluk/menggenggam) erat",
    "ドタバタ": "hiruk-pikuk", "バタバタ": "tergesa-gesa", "テクテク": "(berjalan) santai", "トボトボ": "(berjalan) lunglai", "ザワザワ": "riuh",
    "ゾクゾク": "merinding", "ヒヤッ": "(ngeri) dingin", "ピンポーン": "ting-tong", "コンコン": "tok-tok", "ガチャ": "klek (pintu)",
    "バタン": "brak (pintu tertutup)", "ザクッ": "crak", "ズバッ": "syat (tebasan)", "シュッ": "wus", "ビリビリ": "zzt (setrum) / sobek",
    "ゴゴゴ": "(gemuruh)", "キャー": "kyaa! (jerit)", "ウフフ": "ufufu", "アハハ": "ahaha", "エヘヘ": "ehehe", "ムッ": "(cemberut)",
    "ポカーン": "(melongo)", "ウトウト": "terkantuk-kantuk", "ソワソワ": "gelisah", "モジモジ": "malu-malu", "ハラハラ": "cemas", "メラメラ": "berkobar",
    "ヘトヘト": "capek sekali", "クタクタ": "lemas", "ペラペラ": "lancar (bicara)", "ガブッ": "hap (gigit)", "モグモグ": "nyam-nyam", "パクッ": "hap",
    "ゴシゴシ": "(menggosok)", "サラサラ": "halus / gemericik", "ヌルヌル": "licin berlendir", "ゴホゴホ": "uhuk-uhuk", "ハァハァ": "hah-hah (terengah)",
}
_HIRA_KATA = {c: c + 0x60 for c in range(0x3041, 0x3097)}


def _ke_kata(t):
    return t.translate(_HIRA_KATA)


def muat_onomatope():
    """Bawaan + tambahan pengguna di _kerja/onomatope.txt ('asli = arti'; berlaku untuk semua game)."""
    d = dict(ONOMATOPE)
    f = os.path.join(KERJA, "onomatope.txt")
    if os.path.exists(f):
        try:
            for b in _baca(f, encoding="utf-8-sig").splitlines():
                if "=" in b and not b.lstrip().startswith("#"):
                    a, t = b.split("=", 1)
                    if a.strip() and t.strip():
                        d[_ke_kata(a.strip())] = t.strip()
        except OSError:
            pass
    return d


def onomatope_relevan(teks, kamus, maks=12):
    t = _ke_kata(teks)
    out = [(a, b) for a, b in kamus.items() if a in t]
    out.sort(key=lambda x: -len(x[0]))
    hasil, pakai = [], ""
    for a, b in out:
        if a in pakai:          # ドキ sudah tercakup ドキドキ
            continue
        hasil.append((a, b))
        pakai += a + "|"
        if len(hasil) >= maks:
            break
    return hasil

HINT_MUTU = {"halus": "perhalus agar lebih natural & tepat konteks",
             "jepang": "masih ada huruf Jepang; tulis 100% dalam bahasa tujuan",
             "pendek": "terlalu pendek / ada bagian hilang; terjemahkan lengkap",
             "panjang": "terlalu panjang; buat lebih ringkas",
             "terpotong": "akhir kalimat terpotong; selesaikan kalimatnya",
             "sisa_ai": "jangan menambah komentar, nomor, atau format",
             "sama": "belum diterjemahkan",
             "istilah": "pakai istilah wajib persis"}


def kunci_kembar(e):
    """Teks kembar (setara: beda kapital/spasi/titik-titik/tanda baca akhir saja) diterjemahkan sekali.
    Dialog dari tokoh berbeda dianggap berbeda (gaya bicara bisa lain)."""
    o = kunci_setara(e["original"])
    p = (e.get("pembicara") or "").strip() if e.get("kind") == "dialog" else ""
    return (p + "\x00" + o) if p else o


RIWAYAT_MAKS = 5


def catat_riwayat(e, lama, sumber=""):
    """Simpan terjemahan sebelumnya di e["riwayat"] (terbaru di depan, maks 5) agar bisa dikembalikan per kalimat."""
    lama = (lama or "").strip("\n")
    r = [x for x in (e.get("riwayat") or []) if isinstance(x, dict) and x.get("t") not in (lama, e.get("translation"))]
    if lama.strip() and lama != e.get("translation") and lama != e.get("original"):
        r.insert(0, {"t": lama, "s": sumber or "", "w": time.strftime("%Y-%m-%d %H:%M")})
    if r:
        e["riwayat"] = r[:RIWAYAT_MAKS]
    else:
        e.pop("riwayat", None)


def _lepas_meta(e):
    for k in ("sumber", "pilih_ai", "disesuaikan", "opsi_arti", "ui_kembali"):
        e.pop(k, None)


def terjemah(pr, paksa=None, alasan=None):
    """paksa=None: terjemahkan yang kosong (menu 2). paksa=set(id): terjemahkan ulang HANYA entri itu (pass kedua);
    bila gagal, terjemahan lama dipertahankan. alasan={id: [kode mutu]} dikirim sebagai petunjuk ke AI."""
    lama = {}
    try:
        _terjemah(pr, paksa, alasan, lama)
    finally:
        simpan_pakai_harian(paksa=True)
        if lama and ada_teks(pr):
            data = muat_teks(pr)
            es = data["entries"]
            for i, t in lama.items():
                if i < len(es) and not es[i]["translation"].strip():
                    es[i]["translation"] = t
            simpan_teks(pr, data)
            pola = pola_engine(pr)
            ist = baca_istilah(pr)
            tandai_lain(es, pola)
            masih = sum(1 for i in lama if i < len(es) and cek_mutu(es[i], ist, pola))
            ganti = sum(1 for i in lama if i < len(es) and es[i]["translation"] != lama[i])
            print(f"Pass kedua: {ganti} dari {len(lama)} baris berubah; {len(lama) - masih} tidak lagi bermasalah, {masih} masih ditandai.")
    if paksa is None and not getattr(pr, "_proxy", False):
        terjemah_tinjau(pr)            # entri tinjau.json yang sudah disetujui (boleh: true)


def _terjemah(pr, paksa, alasan, lama):
    global KOLAM
    lama_s = {}                    # sumber terjemahan lama (untuk riwayat per kalimat)
    if not ada_teks(pr):
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan menu 1 (Ekstrak) dulu.")
        return
    data = muat_teks(pr)
    entries = data["entries"]
    pola = pola_engine(pr)
    if bersihkan_gema(entries, pola):
        simpan_teks(pr, data)
    bahasa = deteksi_bahasa(entries)
    bahasa_ef = "Jepang" if bahasa.startswith("campuran") else bahasa
    if bahasa == bahasa_tujuan():
        print(f"Teks game ini sudah ber{nama_tujuan()}; tidak ada yang perlu diterjemahkan. "
              "Ganti 'Bahasa tujuan' di Pengaturan bila ingin menerjemahkan ke bahasa lain.")
        return
    f_tuj = os.path.join(pr.kerja, "bahasa_tujuan.txt")
    lama_tuj = _baca(f_tuj, encoding="utf-8").strip() if os.path.exists(f_tuj) else ""
    sudah = sum(1 for e in entries if e.get("translation", "").strip())
    if lama_tuj and lama_tuj != bahasa_tujuan() and sudah:
        print(f"Game ini sudah diterjemahkan ke {NAMA_TUJUAN.get(lama_tuj, lama_tuj)} ({sudah} baris), sedangkan bahasa "
              f"tujuan sekarang {nama_tujuan()}. Supaya tidak tercampur: kembalikan Bahasa tujuan di Pengaturan, atau "
              "hapus dulu terjemahan game ini (Pulihkan › Hapus semua terjemahan).")
        return
    if not sudah or not lama_tuj:
        tulis_atomik(f_tuj, bahasa_tujuan().encode("utf-8"))
    if tandai_lain(entries, pola, bahasa_ef):
        simpan_teks(pr, data)
    pasang_batas_ui(entries, pr.engine)
    n_sebar, konflik_nilai = sebar_nilai(entries)
    if n_sebar:
        simpan_teks(pr, data)
    t_awal = time.time()
    ringkas = [f"{'Game':<14}: {pr.nama} [{pr.engine}]", f"{'Total entri':<14}: {len(entries)}  |  bahasa sumber: {bahasa}"]
    if n_sebar or konflik_nilai:
        ringkas.append(f"{'Nilai menular':<14}: {n_sebar} baris di file lain ikut dinilai"
                       + (f" | {len(konflik_nilai)} kalimat nilainya bertentangan (lihat periksa.txt)" if konflik_nilai else ""))
    BERHENTI.clear()
    for v in PEMAKAIAN.values():
        v.clear()
    if not os.environ.get("PENERJEMAH_TES"):
        KOLAM = Kolam()
        KOLAM.bangun()
    mode_a = SET.get("analisis_awal", "tanya")
    if (paksa is None and mode_a != "mati" and not os.path.exists(file_ringkas(pr)) and not os.path.exists(pr.file_glos)):
        analisis_awal(pr, entries, bahasa, mode_a)
    cerita_ring, tokoh_ring = baca_ringkasan(pr)
    pakai_ring = bool(cerita_ring or tokoh_ring) and cerita_ring.strip() != "CERITA: -"
    glos = "" if pakai_ring else buat_glosarium(pr, entries, bahasa)[:2500]
    konteks = {"t": cerita_ring[:900] if pakai_ring else glos, "tokoh": tokoh_ring if pakai_ring else []}
    if pakai_ring:
        ringkas.append(f"{'Ringkasan':<14}: {len(tokoh_ring)} tokoh (nama terkunci, gaya bicara per tokoh)")
    global ISTILAH
    ISTILAH = baca_istilah(pr)
    if ISTILAH:
        ringkas.append(f"{'Istilah':<14}: {len(ISTILAH)} wajib (dikirim hanya bila muncul di batch)")
    kamus = Kamus(pr, pola, None if getattr(pr, "_proxy", False) else entries) if SET.get("pakai_kamus", True) else None
    if kamus:
        rk = kamus.ringkas().splitlines()
        ringkas.append(f"{'Kamus':<14}: {rk[0]}")
        ringkas.append(f"{'':<14}  {rk[1]}")
    opsi = {}             # id -> pilihan arti tersimpan (AI yang memilih sesuai konteks)
    diperbarui = 0

    # --- salin otomatis tanpa AI: tak ada huruf / kembar ---
    cache = {} if kamus else {kunci_kembar(e): e["translation"].strip() for e in entries
                              if e["original"].strip() and e["translation"].strip() and e["translation"].strip() != e["original"].strip()}
    auto = 0
    dibiarkan = 0
    dari_kamus = 0
    biner = 0
    topeng = {}
    saring = SET["saring_bahasa"] and bahasa in ("Jepang", "Inggris", "Spanyol")
    if SET["saring_bahasa"] and not saring:
        print("[Info] Penyaringan bahasa butuh bahasa sumber yang dipilih (Jepang/Inggris/Spanyol), bukan 'otomatis'. Dilewati.")
    diulang = 0
    lain_lewat = 0
    lain_baru = 0
    ditahan = 0
    for i, e in enumerate(entries):
        if not e["original"].strip():
            continue
        if e.get("dirujuk") and e.get("boleh") is not True:
            ditahan += 1                          # dipakai script/plugin: tunggu persetujuan (poin 13b)
            continue
        if e.get("kamus") in NILAI_KAMUS:           # sudah kamu nilai di editor: tidak pernah diubah otomatis
            if e["kamus"] == "setara" and e["translation"] != e["original"]:
                e["translation"] = e["original"]
            continue
        if e.get("ui_kembali") and paksa is None and e["translation"] == e["original"]:
            continue                                 # teks UI kepanjangan -> sengaja dibiarkan asli (isi sendiri di editor)
        if kamus and paksa is None and e["translation"].strip() and e.get("sumber") in SUMBER_KAMUS:
            slot = kamus.lokal.get(kunci_setara(e["original"]))
            kt = kunci_setara(e["translation"])
            if slot and kt in slot["ganti"]:      # versi ini digantikan suntinganmu (Netral) di baris lain
                baru = slot["ganti"][kt]
                a = slot["arti"].get(kunci_setara(baru))
                tl, ubah = sesuaikan_akhir(baru, e["original"], a["asli"] if a else e["original"])
                e["translation"], e["sumber"] = tl, "kembar"
                if ubah:
                    e["disesuaikan"] = True
                diperbarui += 1
                continue
        if e.get("dilewati"):
            if not e["translation"].strip():
                e["translation"] = e["original"]
                auto += 1
            continue
        if paksa is not None:
            if i not in paksa:
                continue
            lama[i] = e["translation"]
            lama_s[i] = e.get("sumber") or ("manual" if e.get("nilai") else "")
            e["translation"] = ""
            _lepas_meta(e)
            diulang += 1
            topeng[i] = lindungi(e["original"], pola)
            continue
        if e.get("lain") and e["translation"].strip():
            lain_lewat += 1
            continue
        if e["translation"].strip():
            # masih sama dengan asli padahal kalimat -> kemungkinan gagal/ditinggal; coba terjemahkan lagi
            sama_asli = e["translation"].strip() == e["original"].strip() and perlu_ulang(e, pola)
            masih_jp = e.get("kind") in KIND_ULANG and sisa_jp(e["original"], e["translation"], pola)
            if not (sama_asli or masih_jp):
                continue
            e["translation"] = ""
            _lepas_meta(e)
            diulang += 1
        if bukan_teks(e["original"]):
            e["translation"] = e["original"]      # data biner salah-ekstrak: jangan disentuh
            biner += 1
            continue
        m, daftar = lindungi(e["original"], pola)
        topeng[i] = (m, daftar)
        if not HURUF.search(re.sub(r"\{\d+\}", "", m)):
            e["translation"] = e["original"]
            auto += 1
        elif saring and not e.get("bukan_lain") and deteksi_bahasa_teks(m) not in (bahasa, "?"):
            e["translation"] = e["original"]
            if e.get("kind") in KIND_ULANG:
                e["lain"] = True
                lain_baru += 1
            dibiarkan += 1
        elif kamus and (kp := kamus.cari(e)):
            if kp[0] == "langsung":
                e["translation"], e["sumber"] = kp[1], kp[2]
                if kp[3]:
                    e["disesuaikan"] = True
                dari_kamus += 1
            else:
                opsi[i] = kp[1]
        elif kunci_kembar(e) in cache:
            e["translation"] = cache[kunci_kembar(e)]
            auto += 1
    if diperbarui:
        ringkas.append(f"{'Suntinganmu':<14}: {diperbarui} baris kembar ikut diperbarui (versi lama digantikan suntingan Netral)")
    if opsi:
        ringkas.append(f"{'Arti ganda':<14}: {len(opsi)} baris punya beberapa arti tersimpan; AI memilih sesuai konteks")
    n_ui = terapkan_batas_ui(entries)
    if n_ui:
        ringkas.append(f"{'UI kepanjangan':<14}: {n_ui} teks menu/nama dari kamus terlalu lebar -> dikembalikan ke asli")
    if auto or dibiarkan or dari_kamus or biner or diperbarui or n_ui:
        simpan_teks(pr, data)
        ringkas.append(f"{'Tanpa AI':<14}: {auto} otomatis (kode/angka/kembar), {dari_kamus} dari kamus")
        if biner:
            ringkas.append(f"{'Dilewati':<14}: {biner} data biner (bukan teks)")
        if dibiarkan:
            ringkas.append(f"{'Dibiarkan':<14}: {dibiarkan} bukan berbahasa {bahasa}")

    if ditahan:
        ringkas.append(f"{'Ditahan':<14}: {ditahan} nama dipakai script/plugin -> {REL_DIRUJUK} (setujui dulu)")
    if lain_lewat or lain_baru:
        ringkas.append(f"{'Bahasa lain':<14}: {lain_lewat + lain_baru} baris bukan bahasa {bahasa_ef}, dibiarkan & tidak diulang")
    if diulang and paksa is not None:
        ringkas.append(f"{'Pass kedua':<14}: {diulang} baris bermasalah diterjemahkan ulang (yang lain tidak disentuh)")
    elif diulang:
        ringkas.append(f"{'Diulang':<14}: {diulang} baris masih sama dengan asli / masih berhuruf Jepang, diterjemahkan lagi")
    kelompok = {}

    def kk(i):
        """Kunci kelompok kembar; baris dengan beberapa arti tersimpan dikerjakan sendiri-sendiri (konteks beda)."""
        return (kunci_kembar(entries[i]), i) if i in opsi else kunci_kembar(entries[i])

    for i, e in enumerate(entries):
        if paksa is not None and i not in paksa:
            continue
        if e.get("dirujuk") and e.get("boleh") is not True:
            continue
        if not e["translation"].strip() and e["original"].strip():
            kelompok.setdefault(kk(i), []).append(i)
    wakil = sorted(v[0] for v in kelompok.values())
    ringkas.append(f"{'Perlu AI':<14}: {len(wakil)} teks unik")
    if not wakil:
        UI.kotak("Terjemahkan", ringkas)
        print("Tidak ada yang perlu diterjemahkan.")
        return

    mesin = NAMA_MESIN.get(pr.engine, "game")
    sistem = sistem_inggris(mesin, bahasa, saring) if tujuan_en() else (
        f"Penerjemah game ({mesin}) dari bahasa {bahasa} ke bahasa Indonesia yang natural (gaya percakapan, ejaan rapi).\n"
        "@@KONTEKS@@\n\n"
        "ATURAN:\n"
        "- Input per baris 'ID|teks'. Balas HANYA 'ID|terjemahan', satu baris per ID, tanpa penjelasan/markdown.\n"
        "- <BR> = pergantian baris di dalam satu ID; boleh disesuaikan posisinya tetapi tetap di ID yang sama.\n"
        "- {1} {2} dst = kode game. Salin PERSIS, jumlahnya harus sama, jangan diterjemahkan; urutannya boleh "
        "menyesuaikan tata bahasa Indonesia.\n"
        "- Terjemahkan per kalimat utuh sesuai konteks; bahasa Indonesia natural, luwes, sesuai watak tokoh.\n"
        "- Alihkan makna & nuansa, bukan kata per kata: susunan kalimat Indonesia yang wajar (hindari pasif berlebihan dan "
        "'adalah'/'dari'/'yang' bertumpuk). Partikel akhir (よ/ね/な/ぞ/わ, dsb.) cukup jadi nuansa (kok, sih, ya, dong, lho, deh) secukupnya.\n"
        "- Kata ganti konsisten sesuai tokoh & hubungannya: aku-kamu (akrab/sebaya), saya-Anda (sopan: orang asing, pelanggan, atasan); "
        "gue-lo hanya untuk tokoh yang memang gaul/kasar. Sapaan keluarga/jabatan tanpa nama: Kakak, Ayah, Ibu, Tuan, Nona, dll.\n"
        "- Pertahankan nada, emosi, dan tingkat sopan/kasar aslinya: jangan disensor, diperhalus, diringkas, atau ditambah. "
        "Gagap & suara (a-aku, ugh, hmph) serta tanda … ! ? ikut dipertahankan.\n"
        "- Menu & sistem: istilah game Indonesia yang lazim & singkat (Mulai, Lanjutkan, Simpan, Muat, Pengaturan, Keluar); "
        "singkatan seperti HP/MP/EXP/ATK dibiarkan.\n"
        "@@ATURAN_NAMA@@\n"
        "- Seluruh hasil harus bahasa Indonesia; jangan menyisakan hiragana/katakana/kanji. Rintihan/onomatope ditulis huruf Latin (ah, ngh, haa), tanpa huruf kecil っ/ッ.\n"
        "- Balas HANYA terjemahannya. Jangan ulangi teks asli dan jangan pakai tanda panah atau pemisah lain.\n"
        "- Teks pendek (menu, nama item/skill, istilah) terjemahkan singkat dan konsisten.\n"
        "- Baris yang diawali/diselingi token {1} {2} tetap kalimat biasa: terjemahkan teksnya, tokennya saja yang disalin.\n"
        "- Ganti baris hanya dengan <BR>; jangan pakai <br>, <br/>, \\n atau tag HTML lain.\n"
        "- Bagian 'KONTEKS' dan 'PEMBICARA' hanya bacaan, jangan diterjemahkan dan jangan ditulis di balasan."
        + (f"\n- HANYA terjemahkan teks berbahasa {bahasa}. Jika teks (setelah 'ID|') bukan bahasa {bahasa}, "
           "tulis ulang PERSIS apa adanya tanpa diterjemahkan." if saring else
           "\n- Kalimat berbahasa Inggris (atau bahasa lain) juga diterjemahkan ke bahasa Indonesia.")
    )
    kunci_data = threading.Lock()

    def sistem_kini(ids=None):
        """ids kecil (perbaikan 1-3 baris): ringkasan cerita/glosarium dipangkas; istilah & tokoh yang relevan
        tetap dikirim lewat prompt per batch, jadi kalimat pendek tidak lagi membawa konteks penuh."""
        judul = "RINGKASAN CERITA (detail tokoh dikirim per batch bila muncul):" if pakai_ring else "GLOSARIUM:"
        isi = konteks["t"]
        if ids is not None and len(ids) <= 3 and len(isi) > 300:
            isi = isi[:300].rsplit("\n", 1)[0] + "\n(dipersingkat)"
        return (sistem.replace("@@ATURAN_NAMA@@", aturan_nama_kini())
                .replace("@@KONTEKS@@", f"{judul}\n{isi}"))

    def br_asli(ids):
        return {i: topeng_dari(i)[0].count("\n") for i in ids}

    def topeng_dari(i):
        if i not in topeng:
            topeng[i] = lindungi(entries[i]["original"], pola)
        return topeng[i]

    def baris_konteks(j, dengan_tl=True):
        e = entries[j]
        o = re.sub(r"\s+", " ", pola.sub("", e["original"])).strip()[:100]
        pem = f"{e['pembicara']}: " if e.get("pembicara") else ""
        tl = (e.get("translation") or "").strip()
        if dengan_tl and tl and tl != e["original"].strip():
            t = re.sub(r"\s+", " ", pola.sub("", tl)).strip()[:120]
            return f"{pem}{o} => {t}"
        return pem + o

    def prompt_untuk(ids):
        awal, akhir, set_ids = ids[0], ids[-1], set(ids)
        k = max(0, int(SET.get("jumlah_konteks", 3)))
        f_awal, f_akhir = entries[awal].get("file"), entries[akhir].get("file")
        ctx = [baris_konteks(j) for j in range(max(0, awal - k), awal)
               if entries[j].get("kind") == "dialog" and entries[j].get("file") == f_awal]
        sesudah = []
        j = akhir + 1
        while j < len(entries) and j <= akhir + 6 and len(sesudah) < min(2, k):
            if entries[j].get("file") != f_akhir:
                break
            if entries[j].get("kind") == "dialog" and j not in set_ids:
                sesudah.append(baris_konteks(j, dengan_tl=False))
            j += 1
        t = ""
        if ctx:
            t += ("KONTEKS SEBELUMNYA (jangan diterjemahkan; 'asli => terjemahan' = yang sudah dipakai, ikuti gaya & kata gantinya):\n"
                  + "\n".join(ctx) + "\n\n")
        if sesudah:
            t += "KONTEKS SESUDAHNYA (jangan diterjemahkan, hanya bacaan):\n" + "\n".join(sesudah) + "\n\n"
        pem = [(i, entries[i]["pembicara"]) for i in ids if entries[i].get("pembicara")]
        if pem:
            t += ("PEMBICARA (hanya info, jangan ditulis di balasan; sesuaikan gaya bicara):\n"
                  + ", ".join(f"{i}={p}" + (f" (ke {lw})" if (lw := lawan_bicara(entries, i)) else "") for i, p in pem) + "\n\n")
            kg = gaya_ganti.baris_prompt(ids)
            if kg:
                t += ("KATA GANTI YANG SUDAH DIPAKAI (pembicara -> lawan bicara: aku/kamu; pakai yang sama kecuali hubungan "
                      "jelas berubah):\n" + "\n".join(kg) + "\n\n")
        if "Jepang" in str(bahasa) and not tujuan_en():
            ono = onomatope_relevan(" ".join(entries[i]["original"] for i in ids), kamus_ono)
            if ono:
                t += ("ONOMATOPE (padanan Indonesia yang lazim; sesuaikan konteks, jangan ditulis Romaji):\n"
                      + "\n".join(f"{a} = {b}" for a, b in ono) + "\n\n")
        ist = istilah_relevan(" ".join(entries[i]["original"] for i in ids), ISTILAH)
        if ist:
            t += "ISTILAH WAJIB (pakai persis terjemahan ini):\n" + "\n".join(f"{a} = {tr}" for a, tr in ist) + "\n\n"
        if konteks["tokoh"]:
            tk = tokoh_relevan(" ".join(entries[i]["original"] for i in ids), konteks["tokoh"],
                               [entries[i].get("pembicara") for i in ids])
            if tk:
                t += "TOKOH DI BATCH INI (asli -> penulisan | gender | gaya bicara; patuhi):\n" + "\n".join(tk) + "\n\n"
        halus = [i for i in ids if alasan and alasan.get(i) == ["halus"]]
        if halus:
            t += ("PERHALUS: baris ini sudah pernah diterjemahkan. Terjemahkan ulang dengan lebih natural, tepat konteks, dan konsisten; "
                  "perbaiki yang salah arti. Terjemahan lama (acuan, boleh diubah):\n" +
                  "\n".join(f"{i}: " + re.sub(r"\s+", " ", lama[i]).strip()[:160] for i in halus if lama.get(i)) + "\n\n")
        if alasan and any(i in alasan and i not in halus for i in ids):
            t += ("TERJEMAHAN SEBELUMNYA BERMASALAH, perbaiki (ID: masalah):\n" +
                  "\n".join(f"{i}: " + "; ".join(HINT_MUTU.get(k.split(":")[0], k) for k in alasan[i])
                            for i in ids if i in alasan and i not in halus) + "\n\n")
        if any(entries[i].get("kind") in KIND_TINJAU_AI for i in ids):
            t += ("CATATAN: sebagian baris berasal dari komentar, kode skrip, atau parameter plugin. Terjemahkan HANYA kata yang tampil ke pemain; "
                  "jangan ubah nama fungsi/variabel, angka, tanda kurung, titik koma, atau tanda kutip.\n\n")
        if any(i in gagal_ing for i in ids):
            t += ("PERHATIAN: tulis hasilnya dalam BAHASA INGGRIS (English), bukan bahasa Indonesia.\n\n" if tujuan_en()
                  else "PERHATIAN: tulis hasilnya dalam BAHASA INDONESIA, bukan Inggris.\n\n")
        if any(i in gagal_jp for i in ids):
            t += (f"PERHATIAN: hasil harus 100% {nama_tujuan()}, tanpa hiragana/katakana/kanji. "
                  "Rintihan/onomatope ditulis huruf Latin (ah, ngh, haa), jangan pakai huruf kecil っ.\n\n")
        if any(i in gagal_sama for i in ids):
            t += f"PERHATIAN: terjemahkan SEMUA baris ke {nama_tujuan()}. Jangan menyalin teks asli apa adanya.\n\n"
        if any(i in gagal_token for i in ids):
            t += "PERHATIAN: token seperti {1} {2} adalah kode game. Salin persis, jumlah dan urutannya sama, jangan diubah, dihapus atau ditambah.\n\n"
        po = [i for i in ids if i in opsi]
        if po:
            t += ("PILIHAN ARTI TERSIMPAN (terjemahan kalimat yang sama dari kamus; arti bisa berbeda per konteks). Pilih yang cocok dengan "
                  "konteks sekarang dan balas 'ID|huruf|terjemahan' (boleh disesuaikan sedikit, token {1} tetap disalin); "
                  "bila tidak ada yang cocok balas 'ID|baru|terjemahan':\n")
            for i in po:
                t += f"#{i}\n" + "\n".join(teks_opsi(opsi[i], pola)) + "\n"
            t += "\n"
        if kamus:
            mir = []
            for i in ids:
                if i in opsi or len(mir) >= 20:
                    continue
                if i not in mirip_cache:
                    mirip_cache[i] = kamus.mirip(entries[i])
                for r, (_, asli_m, tl_m, asal) in mirip_cache[i]:
                    mir.append(f"{i}: {re.sub(chr(10), ' ', pola.sub('', asli_m))[:80]} => {re.sub(chr(10), ' ', pola.sub('', tl_m))[:100]}"
                               f"  [{int(r * 100)}% mirip, {asal}]")
            if mir:
                t += ("KALIMAT MIRIP YANG PERNAH DITERJEMAHKAN (hanya referensi; sesuaikan dengan kalimat sekarang, "
                      "perhatikan kata yang berbeda):\n" + "\n".join(mir[:20]) + "\n\n")
        bu = [f"{i}=maks {entries[i]['batas_ui']}" for i in ids if entries[i].get("batas_ui")]
        if bu:
            t += ("BATAS PANJANG (teks menu/nama di kotak sempit; huruf Latin = 1, pakai kata pendek yang tetap jelas; "
                  "terjemahan yang lebih panjang tidak dipakai):\n" + ", ".join(bu) + "\n\n")
        return t + "TERJEMAHKAN:\n" + "\n".join(f"{i}|{topeng_dari(i)[0].replace(chr(10), '<BR>')}" for i in ids)

    gagal_jp = set()
    mirip_cache = {}
    gaya_ganti = GayaGanti(entries)
    kamus_ono = muat_onomatope()

    gagal_ing = set()        # baris yang terjemahannya masih memuat huruf Jepang
    kandidat_jp = {}        # hasil AI terakhir untuk baris itu (dipakai bila tetap gagal)
    gagal_sama = set()      # baris yang dibalas AI persis sama dengan teks asli (dicoba ulang)
    gagal_token = set()     # baris yang kode/token-nya rusak di balasan AI (dicoba ulang, lalu per baris)

    simpan_t = [time.time()]

    def simpan_ringan():
        """Di dalam kunci_data: simpan berkala (tanpa fsync), bukan tiap batch; yang terakhir tetap disimpan penuh."""
        if time.time() - simpan_t[0] >= float(SET.get("simpan_tiap", 15)):
            simpan_teks(pr, data, rapat=True, ringan=True)   # rapat: jauh lebih cepat untuk file besar
            simpan_t[0] = time.time()

    def simpan_hasil(ids, hasil, pil=None):
        """Simpan balasan yang kodenya utuh. -> himpunan id yang diterima (sisanya dicoba ulang)."""
        pil = pil or {}
        diterima = set()
        with kunci_data:
            for i, tl in hasil.items():
                teks, daftar = topeng_dari(i)
                bersih = bersihkan_sisa_jp(teks, perbaiki_token(buang_gema(teks, rapikan_br(teks, tl))))
                jadi, ok = pulihkan(bersih, daftar)
                if not ok:
                    gagal_token.add(i)
                    continue
                lain = False
                if jadi.strip() == entries[i]["original"].strip() and entries[i].get("kind") in KIND_ULANG and adalah_bahasa_lain(teks, bahasa_ef):
                    lain = True            # bukan bahasa sumber: wajar kalau sama dengan asli, tidak perlu diulang
                elif jadi.strip() == entries[i]["original"].strip() and perlu_ulang(entries[i], pola):
                    gagal_sama.add(i)      # AI hanya menyalin teks asli: anggap belum diterjemahkan
                    continue
                if not lain and salah_bahasa(jadi) and not salah_bahasa(entries[i]["original"]):
                    gagal_ing.add(i)       # AI membalas bukan dalam bahasa tujuan: coba lagi dengan penegasan
                    continue
                if sisa_jp(entries[i]["original"], jadi, pola):
                    gagal_jp.add(i)        # masih ada kana/kanji: coba lagi; di percobaan terakhir hasil AI dipakai apa adanya
                    kandidat_jp[i] = jadi
                    continue
                gagal_token.discard(i)
                gagal_sama.discard(i)
                gagal_jp.discard(i)
                gagal_ing.discard(i)
                diterima.add(i)
                for k in kelompok[kk(i)]:
                    x = entries[k]
                    _lepas_meta(x)
                    if k == i:
                        x["translation"], x["sumber"] = jadi, "ai"
                        gaya_ganti.tambah(k, jadi)
                        if lama.get(k):
                            catat_riwayat(x, lama[k], lama_s.get(k))
                        if i in opsi:
                            x["opsi_arti"] = [{"h": h, "t": a["t"], "ket": baris.split("[", 1)[-1].rstrip("]")}
                                              for h, a, baris in zip("ABCD", opsi[i], teks_opsi(opsi[i], pola))]
                            if pil.get(i):
                                x["pilih_ai"] = pil[i]
                    else:
                        tl_k, ubah = sesuaikan_akhir(jadi, x["original"], entries[i]["original"])
                        x["translation"], x["sumber"] = tl_k, "kembar"
                        if lama.get(k):
                            catat_riwayat(x, lama[k], lama_s.get(k))
                        if ubah:
                            x["disesuaikan"] = True
                    if lain and not x.get("bukan_lain"):
                        x["lain"] = True
            simpan_ringan()
        return diterima

    def salin_asli(i, alasan):
        with kunci_data:
            for k in kelompok[kk(i)]:
                entries[k]["translation"] = lama.get(k) or entries[k]["original"]
            simpan_ringan()
        UI.info(f"  [Dilewati] #{i} {alasan}; " + ("terjemahan lama dipertahankan." if lama.get(i) else "teks asli dipakai."))

    def bermasalah(i):
        return i in gagal_token or i in gagal_sama or i in gagal_jp or i in gagal_ing

    def akhiri(i, label):
        """Baris yang tetap gagal setelah semua percobaan kelompok: TIDAK diulang per baris (boros kuota)."""
        if i in gagal_jp and i in kandidat_jp:
            with kunci_data:
                for k in kelompok[kk(i)]:
                    entries[k]["translation"] = kandidat_jp[i]
                    entries[k]["sumber"] = "ai" if k == i else "kembar"
                simpan_ringan()
            UI.info(f"  [Sisa Jepang] #{i} masih ada huruf Jepang setelah dicoba ulang; hasil AI dipakai, cek periksa.txt")
            return True
        salin_asli(i, "kode game rusak di balasan AI" if i in gagal_token else
                   "AI hanya menyalin teks asli (belum diterjemahkan, akan diulang di menu 2 berikutnya)" if i in gagal_sama
                   else "hasil AI masih bahasa Inggris" if i in gagal_ing
                   else "ditolak semua model / tak ada balasan")
        return False

    def kerjakan(ids, hindari=None, coba_lain=True):
        """Kelompok dicoba 2x. Sisa yang gagal karena ISI (kode rusak / huruf Jepang / menyalin asli / Inggris)
        dicoba 1x lagi BERSAMA di penyedia lain, lalu diakhiri, tanpa dipecah per baris.
        Dibelah dua hanya bila masalahnya di BATCH: ditolak/kebesaran, atau banyak baris tak ada di balasan."""
        sisa, label, st = list(ids), "-", "OK"
        for _ in range(2):
            teks, label, st = panggil_ai(prompt_untuk(sisa), sistem_kini(sisa), baris=len(sisa), hindari=hindari,
                                         tandai_potong=True)
            if st == "OK":
                pil = {}
                hasil = parse_balasan(teks, set(sisa), br_asli(sisa), pil)
                diterima = simpan_hasil(sisa, hasil, pil)
                sisa = [i for i in sisa if i not in diterima]
                if not sisa:
                    return len(ids), 0, label
                continue
            if st == "HABIS":
                raise RuntimeError("Semua kunci/model habis atau tak bisa dipakai")
            break
        if not sisa:
            return len(ids), 0, label
        hilang = [i for i in sisa if not bermasalah(i)]           # tidak ada di balasan (terpotong / dilewati AI)
        if len(sisa) > 1 and (st != "OK" or len(hilang) >= max(3, len(sisa) // 2)):
            tengah = len(sisa) // 2
            a = kerjakan(sisa[:tengah], hindari, coba_lain)
            b = kerjakan(sisa[tengah:], hindari, coba_lain)
            return len(ids) - (a[1] + b[1]), a[1] + b[1], b[2]
        ada_p = [p_ for p_, (kk, _, _) in PENYEDIA.items() if SET.get(kk)]
        if coba_lain and hindari is None and len(ada_p) >= 2:
            utama_p = SET.get("penyedia_utama") if SET.get("penyedia_utama") in ada_p else ada_p[0]
            a = kerjakan(sisa, {utama_p}, coba_lain=False)       # sekali lagi, bersama, di penyedia lain
            return len(ids) - a[1], a[1], a[2]
        gagal = sum(0 if akhiri(i, label) else 1 for i in sisa)
        return len(ids) - gagal, gagal, label

    def buat_batch(daftar=None):
        b, huruf = [], 0
        for i in (wakil if daftar is None else daftar):
            n = len(topeng_dari(i)[0])
            if b and (huruf + n > SET["maks_karakter_batch"] or len(b) >= SET["maks_baris_batch"]):
                yield b
                b, huruf = [], 0
            b.append(i)
            huruf += n
        if b:
            yield b

    # --- fase 0: nama item/skill/dll diterjemahkan dulu, lalu jadi istilah wajib untuk dialog ---
    nama_ids = [i for i in wakil if adalah_nama_db(entries[i])]
    if nama_ids:
        print(f"Menerjemahkan {len(nama_ids)} nama item/skill/tokoh dulu (jadi acuan agar nama di dialog sama)...")
        try:
            for k in range(0, len(nama_ids), 40):
                kerjakan(nama_ids[k:k + 40])
        except RuntimeError as ex:
            print(f"AI tidak bisa dipakai saat ini ({ex}). Cek lewat menu 11, lalu coba lagi.")
            return
        wakil = [i for i in wakil if not entries[i]["translation"].strip()]
    n_ist = istilah_dari_db(pr, entries)
    if n_ist:
        ISTILAH = baca_istilah(pr)
        ringkas.append(f"{'Istilah nama':<14}: {n_ist} nama database ditambahkan ke istilah wajib")
    if not wakil:
        simpan_teks(pr, data)
        UI.kotak("Terjemahkan", ringkas)
        print("Hanya nama database yang perlu diterjemahkan; sudah selesai.")
        return
    batches = list(buat_batch())
    ringkas.append(f"{'Pekerjaan':<14}: {len(batches)} batch, {jumlah_pekerja()} pekerja paralel"
                   + (" (otomatis)" if not SET.get("pekerja") else "")
                   + (f" (hemat daya: {alasan_hemat()})" if alasan_hemat() else ""))
    # --- perkiraan pemakaian (kasar) ---
    if not os.environ.get("PENERJEMAH_TES"):
        masuk = sum(taksir_token(sistem_kini()) + taksir_token(prompt_untuk(b)) for b in batches)
        isi = sum(taksir_token(topeng_dari(i)[0]) for i in wakil)
        keluar = int(isi * (0.9 if bahasa == "Jepang" else 1.15))
        menit = max(1, int(len(batches) / max(1, jumlah_pekerja()) * 8 / 60))
        ringkas.append(f"{'Perkiraan':<14}: ~{len(batches)} request, ~{fmt_angka(masuk)} token masuk, ~{fmt_angka(keluar)} keluar")
        ringkas.append(f"{'':<14}  waktu ~{menit} menit (kasar)")
    ringkas.append("Ctrl+C untuk berhenti (progres tersimpan)")
    UI.kotak("Terjemahkan", ringkas)
    if (SET.get("konfirmasi_mulai", True) and paksa is None and sys.stdin.isatty() and not os.environ.get("PENERJEMAH_TES")):
        print("Bandingkan jumlah request dengan sisa kuota harianmu (menu 11 = Cek AI).")
        pil = tanya("y = terjemahkan semua | s = uji 30 baris dulu | n = batal", "s" if len(wakil) > 100 else "y").lower()
        if pil.startswith("n"):
            print("Dibatalkan. Belum ada yang diterjemahkan.")
            return
        if pil.startswith("s"):
            sampel = pilih_sampel(wakil, entries, topeng_dari, 30)
            print(f"\nMenguji {len(sampel)} baris campuran (rata + berkode + terpanjang + terpendek)...")
            try:
                for k in range(0, len(sampel), 15):
                    kerjakan(sampel[k:k + 15])
            except RuntimeError as ex:
                print(f"AI tidak bisa dipakai saat ini ({ex}). Cek lewat menu 11, lalu coba lagi.")
                return
            tampil_sampel(entries, sampel, pola)
            print(f"Hasil uji sudah tertulis di {pr.dir_teks} (bisa diedit di editor.html).")
            if not tanya("Lanjutkan menerjemahkan sisanya? (y/n)", "y").lower().startswith("y"):
                print("Berhenti setelah uji. Jalankan menu 2 lagi bila sudah puas; baris yang diuji tidak diulang.")
                return
            wakil = [i for i in wakil if not entries[i]["translation"].strip()]
            batches = list(buat_batch())
            if not batches:
                print("Semua sudah selesai.")
                return
            print(f"Sisa: {len(wakil)} teks, {len(batches)} request.")
    stat = {"gagal": 0, "henti": False, "habis": False}
    tot = {"ok": 0, "miss": 0, "model": Counter()}
    rv = {"ok": False}

    def satu_kali(ids):
        """Satu permintaan saja. -> (berhasil, miss, label, [id yang belum lolos]). Sisanya dikumpulkan lalu diulang
        bersama di akhir (jauh lebih hemat request daripada mengulang tiap batch)."""
        teks, label, st = panggil_ai(prompt_untuk(ids), sistem_kini(), baris=len(ids), tandai_potong=True)
        if st == "OK":
            pil = {}
            dit = simpan_hasil(ids, parse_balasan(teks, set(ids), br_asli(ids), pil), pil)
            sisa = [i for i in ids if i not in dit]
            return len(ids) - len(sisa), 0, label, sisa
        if st == "HABIS":
            raise RuntimeError("Semua kunci/model habis atau tak bisa dipakai")
        return 0, 0, label, list(ids)

    def sampai_tuntas(ids):
        ok, miss, label = kerjakan(ids)
        return ok, miss, label, []

    def jalankan(judul, bs, fungsi):
        """Batch paralel. Hasil dipetakan per nomor baris, jadi urutan selesai tidak mempengaruhi urutan hasil."""
        global ISTILAH
        sisa_umum = []
        prog = Progres(judul, len(bs), sum(len(x) for x in bs))
        prog.mulai()
        pool = ThreadPoolExecutor(max_workers=max(1, jumlah_pekerja()))
        try:
            futs = {pool.submit(fungsi, b): b for b in bs}
            belum = set(futs)
            while belum:
                selesai_f, belum = wait(belum, timeout=1.0, return_when=FIRST_COMPLETED)
                for f in selesai_f:
                    try:
                        ok, miss, label, sisa = f.result()
                        prog.tambah(ok=ok, miss=miss, label=label)
                        sisa_umum.extend(sisa)
                    except Exception as ex:
                        stat["gagal"] += 1
                        import traceback
                        tb = traceback.format_exc()
                        try:
                            with open(os.path.join(pr.kerja, "error.log"), "a", encoding="utf-8") as lf:
                                lf.write(f"--- versi {VERSI} python {sys.version.split()[0]}\n{tb}\n")
                        except OSError:
                            pass
                        prog.tambah(miss=len(futs[f]), gagal=True)
                        UI.info(f"  [Batch gagal] {ex}")
                        if stat["gagal"] <= 2 and "habis" not in str(ex):
                            UI.info("     rincian: " + " | ".join(b.strip() for b in tb.strip().splitlines()[-6:]))
                        if "habis" in str(ex):                # semua AI habis: hentikan sisa antrean, progres aman
                            stat["habis"] = True
                            pool.shutdown(wait=False, cancel_futures=True)
                            belum = set()
                            break
                if (judul == "Menerjemahkan" and pakai_ring and not rv["ok"] and paksa is None
                        and prog.st >= max(1, int(0.15 * len(wakil)))):
                    rv["ok"] = True
                    with kunci_data:
                        ids_ok = [i for i in wakil if entries[i]["translation"].strip()]
                    try:
                        r = revisi_analisis(pr, entries, ids_ok, bahasa)
                    except Exception:
                        r = None
                    if r:
                        konteks["t"], konteks["tokoh"] = r[0][:900], r[1]
                        ISTILAH = baca_istilah(pr)
                        UI.info(f"  [Analisis diperbarui di ~15%] {len(r[1])} tokoh (nama lama tetap terkunci). Berkas: {file_ringkas(pr)}")
                if not selesai_f:
                    prog.gambar()
        except KeyboardInterrupt:
            stat["henti"] = True
            BERHENTI.set()                              # pekerja yang sedang menunggu AI ikut berhenti
            pool.shutdown(wait=False, cancel_futures=True)
        else:
            pool.shutdown(wait=not stat["habis"], cancel_futures=stat["habis"])
        prog.selesai()
        tot["ok"] += prog.st
        tot["miss"] += prog.terlewat
        tot["model"].update(prog.model)
        return sisa_umum

    gagal_batch = 0
    sisa1 = jalankan("Menerjemahkan", batches, satu_kali)
    if sisa1 and not stat["henti"] and not stat["habis"]:
        sisa1 = sorted(set(sisa1))
        sebab = Counter("masih ada huruf Jepang" if i in gagal_jp else "kode game rusak" if i in gagal_token
                        else "AI menyalin teks asli" if i in gagal_sama else "jawaban bahasa Inggris" if i in gagal_ing
                        else "tidak ada di balasan AI" for i in sisa1)
        print(f"Perbaikan: {len(sisa1)} baris belum lolos cek; diulang bersama (hemat request)...")
        print("  Sebab: " + " · ".join(f"{n} {k}" for k, n in sebab.most_common()))
        jalankan("Perbaikan", list(buat_batch(sisa1)), sampai_tuntas)
    dihentikan = stat["henti"]
    gagal_batch = stat["gagal"]
    if dihentikan:
        print("Dihentikan. Progres sudah tersimpan; jalankan lagi untuk melanjutkan.")
    with kunci_data:
        n_ui = terapkan_batas_ui(entries)
        simpan_teks(pr, data)
    laporan_periksa(pr, entries, pola)
    kosong = sum(1 for e in entries if e["original"].strip() and not e["translation"].strip()
                 and not (e.get("dirujuk") and not e.get("boleh")))
    akhir = [f"{'Durasi':<14}: {fmt_waktu(time.time() - t_awal)}",
             f"{'Diterjemahkan':<14}: {tot['ok']} teks" + (f"  |  terlewat: {tot['miss']}" if tot["miss"] else "")]
    if tot["model"]:
        akhir.append(f"{'Model':<14}: " + ", ".join(f"{m} ({n})" for m, n in tot["model"].most_common(3)))
    if ringkas_pakai():
        akhir.append(f"{'Pemakaian AI':<14}: {ringkas_pakai()}")
    if stat["habis"]:
        akhir.append("AI habis/tak bisa dipakai: progres aman. Tunggu reset kuota atau tambah key, lalu jalankan lagi.")
        if kosong and SET.get("lanjut_otomatis", True):
            w = catat_lanjut_kuota(pr)
            akhir.append(f"{'Lanjut nanti':<14}: otomatis setelah kuota pulih, ±{time.strftime('%H:%M', time.localtime(w))} "
                         "(aplikasi Android; bisa dimatikan di Pengaturan)")
    elif not kosong:
        hapus_lanjut_kuota(pr)
    if gagal_batch:
        akhir.append(f"{'Batch gagal':<14}: {gagal_batch} (lihat {os.path.join(pr.kerja, 'error.log')})")
    if n_ui:
        akhir.append(f"{'UI kepanjangan':<14}: {n_ui} teks menu/nama terlalu lebar -> teks asli dipakai "
                     "(terjemahan AI ada di editor, filter 'UI dikembalikan ke asli')")
    akhir.append(f"{'Belum selesai':<14}: {kosong}" + ("  -> jalankan menu 2 lagi" if kosong else "  (semua beres)"))
    UI.kotak("Selesai" if not dihentikan else "Dihentikan", akhir)


def pilih_sampel(wakil, entries, topeng_dari, n=30):
    """Cuplikan campuran: tersebar merata + beberapa berkode + terpanjang + terpendek."""
    if len(wakil) <= n:
        return list(wakil)
    pilih = []

    def tambah(i):
        if i not in pilih and len(pilih) < n:
            pilih.append(i)
    for i in [i for i in wakil if topeng_dari(i)[1]][:4]:
        tambah(i)
    urut = sorted(wakil, key=lambda i: len(entries[i]["original"]))
    for i in urut[-3:] + urut[:3]:
        tambah(i)
    sisa = n - len(pilih)
    langkah = len(wakil) / max(1, sisa)
    for k in range(sisa):
        tambah(wakil[int(k * langkah)])
    for i in wakil:
        tambah(i)
    return sorted(pilih)


def tampil_sampel(entries, ids, pola):
    print("\n" + "-" * 60)
    for i in ids:
        e = entries[i]
        o = e["original"].replace("\n", " / ")
        t = e["translation"].replace("\n", " / ")
        tanda = ""
        if t.strip() == e["original"].strip():
            tanda = "  [!] teks asli dipakai (AI gagal)"
        elif not tag_sama(e["original"], e["translation"], pola):
            tanda = "  [!] kode game berbeda"
        print(f"#{i} [{e.get('kind', '')}] {o[:70]}\n   -> {t[:90]}{tanda}")
    print("-" * 60)


def laporan_periksa(pr, entries, pola):
    kode, mutu = tulis_periksa(pr, entries, pola)
    if kode:
        print(f"{kode} entri kodenya berbeda dari asli -> DILEWATI saat Inject. Lihat {pr.file_periksa}")
    if mutu:
        print(f"{mutu} peringatan mutu (tetap disuntikkan, tapi sebaiknya dicek) -> lihat {pr.file_periksa}")

# ==========================================================
# REN'PY  (.rpy / .rpyc / .rpa)
# Ekstrak: baca dialog & pilihan menu dari .rpyc (tanpa menjalankan kode apa pun) atau .rpy.
# Inject : TIDAK mengubah skrip game. Dibuat 2 file baru di folder game/ yang menukar teks saat
#          ditampilkan lewat config.say_menu_text_filter (fitur resmi Ren'Py).
# ==========================================================
KODE_RENPY = re.compile(r"\{[^{}\n]*\}|\[[^\[\]\n]*\]|%\([A-Za-z_]\w*\)[sdif]")
RPY_LOADER = "tl_indonesia_loader.rpy"
RPY_DATA = "tl_indonesia.json"

RPY_LOADER_ISI = '''# Dibuat otomatis oleh penerjemah.py.
# Untuk membatalkan terjemahan: hapus file ini dan tl_indonesia.json (atau pakai menu Pulihkan).
init -999 python:
    import json as _tl_json
    _tl_f = renpy.file("tl_indonesia.json")
    try:
        _tl_raw = _tl_f.read()
    finally:
        _tl_f.close()
    if not isinstance(_tl_raw, type(u"")):
        _tl_raw = _tl_raw.decode("utf-8")
    _tl_data = _tl_json.loads(_tl_raw)
    _tl_prev = config.say_menu_text_filter

    def _tl_filter(s):
        if _tl_prev is not None:
            s = _tl_prev(s)
        try:
            return _tl_data.get(s, s)
        except Exception:
            return s

    config.say_menu_text_filter = _tl_filter
'''


# ---------- arsip RPA ----------
def _codecs_encode(s, enc="utf-8"):
    return s.encode(enc)


class _UnpickleRPA(pickle.Unpickler):
    """Hanya mengizinkan struktur data biasa (dict/list/tuple/angka/bytes) - tidak ada kode yang dijalankan."""

    def find_class(self, module, name):
        if (module, name) == ("_codecs", "encode"):
            return _codecs_encode
        if module in ("builtins", "__builtin__") and name in ("bytes", "str", "int", "tuple", "list", "dict"):
            return {"bytes": bytes, "str": str, "int": int, "tuple": tuple, "list": list, "dict": dict}[name]
        raise pickle.UnpicklingError(f"objek tak diizinkan di indeks RPA: {module}.{name}")


def rpa_indeks(path):
    with open(path, "rb") as f:
        kepala = f.readline().decode("latin1").split()
        if not kepala or not kepala[0].startswith("RPA-"):
            raise ValueError("bukan arsip RPA")
        off, key = int(kepala[1], 16), 0
        if kepala[0].startswith("RPA-3.2"):
            for k in kepala[3:]:
                key ^= int(k, 16)
        elif kepala[0].startswith("RPA-3"):
            key = int(kepala[2], 16)
        f.seek(off)
        idx = _UnpickleRPA(io.BytesIO(zlib.decompress(f.read())), encoding="bytes").load()
    hasil = {}
    for nama, ents in idx.items():
        if isinstance(nama, bytes):
            nama = nama.decode("utf-8", "replace")
        lst = []
        for e in ents:
            pre = e[2] if len(e) > 2 else b""
            if isinstance(pre, str):
                pre = pre.encode("latin1")
            lst.append((e[0] ^ key, e[1] ^ key, pre))
        hasil[nama] = lst
    return hasil


def rpa_ekstrak_skrip(path, tujuan):
    """Ekstrak hanya skrip (.rpyc/.rpy) dari satu arsip RPA. -> daftar nama"""
    hasil = []
    idx = rpa_indeks(path)
    with open(path, "rb") as f:
        for nama, ents in idx.items():
            low = nama.lower().replace("\\", "/")
            if not low.endswith((".rpyc", ".rpy")) or low.startswith("tl/") or "/tl/" in low:
                continue
            if ".." in low.split("/"):
                continue
            dst = os.path.join(tujuan, *nama.replace("\\", "/").split("/"))
            if not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                data = b""
                for o, l, pre in ents:
                    f.seek(o)
                    data += pre + f.read(l - len(pre))
                with open(dst, "wb") as g:
                    g.write(data)
            hasil.append(nama.replace("\\", "/"))
    return hasil


# ---------- baca .rpyc tanpa menjalankan apa pun ----------
class _Stub(object):
    """Pengganti objek Ren'Py saat membaca .rpyc: hanya menampung data."""

    def __new__(cls, *a, **k):
        return object.__new__(cls)

    def __init__(self, *a, **k):
        pass

    def append(self, x):
        self.__dict__.setdefault("_items", []).append(x)

    def extend(self, xs):
        self.__dict__.setdefault("_items", []).extend(xs)

    add = append

    def update(self, *a, **k):
        pass

    def __setitem__(self, k, v):
        self.__dict__.setdefault("_map", {})[k] = v

    def __setstate__(self, st):
        def norm(d):
            return {(k.decode("latin1") if isinstance(k, bytes) else k): v for k, v in d.items()}
        if isinstance(st, dict):
            self.__dict__.update(norm(st))
        elif isinstance(st, tuple):
            for x in st:
                if isinstance(x, dict):
                    self.__dict__.update(norm(x))
        else:
            self.__dict__["_state"] = st


def _reconstructor_stub(cls, base=None, state=None):
    return cls.__new__(cls)


def _newobj_stub(cls, *a):
    return cls.__new__(cls)


class _UnpickleRenpy(pickle.Unpickler):
    _cache = {}
    _aman = {"set": set, "frozenset": frozenset, "object": object, "list": list, "dict": dict, "tuple": tuple,
             "str": str, "unicode": str, "int": int, "long": int, "float": float, "bool": bool, "bytes": bytes,
             "complex": complex, "slice": slice, "bytearray": bytearray}

    def _stub(self, module, name):
        k = (module, name)
        if k not in self._cache:
            self._cache[k] = type(name, (_Stub,), {"__module__": module})
        return self._cache[k]

    def find_class(self, module, name):
        if isinstance(module, bytes):
            module = module.decode("latin1")
        if isinstance(name, bytes):
            name = name.decode("latin1")
        if module in ("builtins", "__builtin__") and name in self._aman:
            return self._aman[name]
        if module in ("copyreg", "copy_reg"):
            if name == "_reconstructor":
                return _reconstructor_stub
            if name == "__newobj__":
                return _newobj_stub
        if module == "_codecs" and name == "encode":
            return _codecs_encode
        if module == "sets":
            return set
        if module == "collections" and name in ("OrderedDict", "defaultdict"):
            return dict
        return self._stub(module, name)    # apa pun selain itu hanya jadi wadah data, tidak dijalankan


def rpyc_muat(path):
    raw = _baca(path, "rb")
    if raw[:10] == b"RENPY RPC2":
        pos, slot_data = 10, {}
        while True:
            slot, start, panjang = struct.unpack("<III", raw[pos:pos + 12])
            pos += 12
            if slot == 0:
                break
            slot_data[slot] = raw[start:start + panjang]
        raw = slot_data[1]
    return _UnpickleRenpy(io.BytesIO(zlib.decompress(raw)), encoding="bytes").load()


def _s(x):
    if isinstance(x, bytes):
        return x.decode("utf-8", "replace")
    return x if isinstance(x, str) else None


def rpyc_kumpulkan(obj, nama, hasil, seen):
    if isinstance(obj, (list, tuple)):
        for x in obj:
            rpyc_kumpulkan(x, nama, hasil, seen)
        return
    if not isinstance(obj, _Stub) or id(obj) in seen:
        return
    seen.add(id(obj))
    kelas = type(obj).__name__
    d = obj.__dict__
    baris = d.get("linenumber", 0) or 0
    if kelas == "Say":
        what = _s(d.get("what"))
        if what and layak_teks(what):
            e = entri(nama, f"L{baris}", what, "dialog")
            e["pembicara"] = _s(d.get("who")) or ""
            hasil.append(e)
        return
    if kelas == "Translate" and d.get("language") not in (None, b"None"):
        return
    if kelas == "Menu":
        for k, it in enumerate(d.get("items") or []):
            if isinstance(it, (tuple, list)) and it:
                label = _s(it[0])
                if label and layak_teks(label):
                    hasil.append(entri(nama, f"L{baris}m{k}", label, "pilihan"))
                if len(it) > 2:
                    rpyc_kumpulkan(it[2], nama, hasil, seen)
        return
    for kunci in ("block", "entries", "items", "_items"):
        if kunci in d:
            rpyc_kumpulkan(d[kunci], nama, hasil, seen)


# ---------- baca .rpy (sumber teks) ----------
RPY_KATA_KUNCI = {"define", "default", "image", "show", "hide", "scene", "play", "queue", "stop", "voice", "with", "jump",
                  "call", "return", "if", "elif", "else", "while", "for", "pass", "label", "init", "python", "screen",
                  "style", "transform", "translate", "window", "pause", "nvl", "menu", "camera", "renpy", "text", "add",
                  "use", "key", "action", "textbutton", "tooltip", "layeredimage", "define", "extend"}
RPY_BLOK_LEWAT = {"init", "python", "screen", "style", "transform", "image", "translate", "layeredimage", "define",
                  "default", "camera", "show", "scene", "hide", "early"}
RE_RPY = re.compile(
    r"""^(?:(?P<who>[A-Za-z_]\w*(?:\s+(?:@\s*)?[A-Za-z_]\w*)*)\s+)?(?P<s>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')"""
    r"""(?P<rest>(?:\s+(?:with\s+.+?|nointeract|if\s+.+?|id\s+\S+))?\s*(?:\(.*\))?\s*:?)\s*$""")


def rpy_buka(lit):
    """Meniru cara Ren'Py membaca string: spasi beruntun jadi satu, lalu escape dibuka."""
    s = re.sub(r"\s+", " ", lit)

    def deq(m):
        c = m.group(1)
        if c[0] == "u" and len(c) > 1:
            return chr(int(c[1:], 16))
        return "\n" if c == "n" else c
    return re.sub(r"\\(u[0-9a-fA-F]{1,4}|.)", deq, s)


def rpy_ekstrak_teks(teks, nama):
    hasil, skip_indent = [], None
    for no, raw in enumerate(teks.splitlines(), 1):
        s = raw.expandtabs(4)
        st = s.strip()
        if not st or st.startswith("#"):
            continue
        indent = len(s) - len(s.lstrip())
        if skip_indent is not None:
            if indent > skip_indent:
                continue
            skip_indent = None
        kata = re.match(r"[A-Za-z_]\w*", st)
        kw = kata.group(0).lower() if kata else ""
        if st.endswith(":") and kw in RPY_BLOK_LEWAT:
            skip_indent = indent
            continue
        if '"""' in st or kw in RPY_KATA_KUNCI and not st.startswith(("\"", "'")):
            continue
        m = RE_RPY.match(st)
        if not m:
            continue
        who = (m.group("who") or "").strip()
        if who and who.split()[0].lower() in RPY_KATA_KUNCI:
            continue
        asli = rpy_buka(m.group("s")[1:-1])
        if not layak_teks(asli):
            continue
        pil = m.group("rest").rstrip().endswith(":")
        e = entri(nama, f"L{no}", asli, "pilihan" if pil else "dialog")
        e["pembicara"] = who.split()[0] if who and not pil else ""
        hasil.append(e)
    return hasil


# ---------- penyusun ----------
def renpy_skrip(pr):
    """-> daftar (nama_relatif, path, jenis) skrip terbaik per file. Prioritas: rpyc lepas > rpyc dari rpa > rpy lepas > rpy dari rpa."""
    game = ci(pr.root, "game")
    ada = {}

    def tambah(rel, path, jenis, prio):
        kunci = os.path.splitext(rel.lower())[0]
        if kunci not in ada or prio < ada[kunci][0]:
            ada[kunci] = (prio, rel, path, jenis)
    arsip = []
    for r, ds, fs in os.walk(game):
        ds[:] = [d for d in ds if d.lower() not in ("tl", "saves", "cache") and not d.startswith(".")]
        for f in fs:
            full = os.path.join(r, f)
            rel = os.path.relpath(full, game).replace("\\", "/")
            low = f.lower()
            if low == RPY_LOADER or low == RPY_LOADER + "c":
                continue
            if low.endswith(".rpyc"):
                tambah(rel, full, "rpyc", 0)
            elif low.endswith(".rpy"):
                tambah(rel, full, "rpy", 2)
            elif low.endswith(".rpa"):
                arsip.append(full)
    for a in sorted(arsip):
        tujuan = os.path.join(pr.kerja, "rpa", os.path.basename(a))
        try:
            for rel in rpa_ekstrak_skrip(a, tujuan):
                p = os.path.join(tujuan, *rel.split("/"))
                tambah(rel, p, "rpyc" if rel.lower().endswith("c") else "rpy", 1 if rel.lower().endswith("c") else 3)
        except Exception as e:
            print(f"[SKIP] arsip {os.path.basename(a)}: {e}")
    return sorted(((v[1], v[2], v[3]) for v in ada.values()), key=lambda x: x[0].lower())


def renpy_ekstrak(pr):
    entries, gagal = [], 0
    for rel, path, jenis in renpy_skrip(pr):
        nama = rel
        try:
            if jenis == "rpyc":
                data = rpyc_muat(path)
                stmts = data[1] if isinstance(data, tuple) and len(data) > 1 else data
                hasil = []
                rpyc_kumpulkan(stmts, nama, hasil, set())
            else:
                hasil = rpy_ekstrak_teks(_baca(path, encoding="utf-8-sig", errors="replace"), nama)
        except Exception as e:
            print(f"[SKIP] {rel}: {e.__class__.__name__}: {str(e)[:80]}")
            gagal += 1
            continue
        entries += hasil
    if gagal:
        print(f"[Info] {gagal} skrip gagal dibaca. Bila game hanya berisi .rpyc yang tidak terbaca, "
              f"dekompilasi dulu dengan unrpyc lalu ekstrak lagi.")
    return entries


def renpy_inject(pr, entries, lap):
    game = ci(pr.root, "game")
    peta = {}
    for e in entries:
        tl = terjemahan_valid(e, KODE_RENPY, lap)
        if tl is None:
            continue
        peta.setdefault(e["original"], tl)
        lap.dipakai += 1
    if not peta:
        return 0
    f_json, f_rpy = os.path.join(game, RPY_DATA), os.path.join(game, RPY_LOADER)
    simpan_json(f_json, peta, rapat=True)
    with open(f_rpy, "w", encoding="utf-8") as f:
        f.write(RPY_LOADER_ISI)
    pr.catat_baru(f_json)
    pr.catat_baru(f_rpy)
    stale = f_rpy + "c"
    if os.path.exists(stale):
        os.remove(stale)     # paksa Ren'Py mengompilasi ulang loader
    print(f"  Ditulis: game/{RPY_LOADER} dan game/{RPY_DATA} ({len(peta)} teks unik). Skrip game tidak diubah.")
    return 2


# ==========================================================
# KIRIKIRI / KAG3  (.ks di folder atau di dalam .xp3)  -> berlaku juga untuk Kirikiroid2
# ==========================================================
XP3_MAGIC = b"XP3\r\n \n\x1a\x8b\x67\x01"


def xp3_indeks(f):
    f.seek(0)
    if f.read(11) != XP3_MAGIC:
        raise ValueError("bukan arsip XP3")
    off = struct.unpack("<Q", f.read(8))[0]
    if off == 0x17:
        _ver, _flag, _tsize, off = struct.unpack("<IBQQ", f.read(21))
    f.seek(off)
    flag = f.read(1)[0]
    if flag & 7 == 1:
        csize, _rsize = struct.unpack("<QQ", f.read(16))
        data = zlib.decompress(f.read(csize))
    else:
        data = f.read(struct.unpack("<Q", f.read(8))[0])
    files, pos = {}, 0
    while pos + 12 <= len(data):
        tag, size = data[pos:pos + 4], struct.unpack("<Q", data[pos + 4:pos + 12])[0]
        chunk = data[pos + 12:pos + 12 + size]
        pos += 12 + size
        if tag != b"File":
            continue
        nama, segs, prot, p = None, [], False, 0
        while p + 12 <= len(chunk):
            t2, s2 = chunk[p:p + 4], struct.unpack("<Q", chunk[p + 4:p + 12])[0]
            c2 = chunk[p + 12:p + 12 + s2]
            p += 12 + s2
            if t2 == b"info":
                fl, _o, _a, nl = struct.unpack("<IQQH", c2[:22])
                nama = c2[22:22 + nl * 2].decode("utf-16-le", "replace").replace("\\", "/")
                prot = bool(fl & 0x80000000)
            elif t2 == b"segm":
                for i in range(0, len(c2) - 27, 28):
                    segs.append(struct.unpack("<IQQQ", c2[i:i + 28]))
        if nama:
            files[nama] = (segs, prot)
    return files


def xp3_baca(f, segs):
    out = bytearray()
    for fl, o, _osz, asz in segs:
        f.seek(o)
        b = f.read(asz)
        out += zlib.decompress(b) if (fl & 7) == 1 else b
    return bytes(out)


def xp3_tulis(path, files):
    """Tulis arsip XP3 sederhana (tanpa enkripsi). files: {nama: bytes}"""
    tmp = path + ".tmp"
    with open(tmp, "wb") as o:
        o.write(XP3_MAGIC + b"\0" * 8)
        daftar = []
        for nama, data in files.items():
            off = o.tell()
            o.write(data)
            daftar.append((nama, off, len(data), zlib.adler32(data) & 0xFFFFFFFF))
        idx = b""
        for nama, off, n, ad in daftar:
            nb = nama.encode("utf-16-le")
            info = struct.pack("<IQQH", 0, n, n, len(nb) // 2) + nb
            segm = struct.pack("<IQQQ", 0, off, n, n)
            body = (b"info" + struct.pack("<Q", len(info)) + info + b"segm" + struct.pack("<Q", len(segm)) + segm +
                    b"adlr" + struct.pack("<Q", 4) + struct.pack("<I", ad))
            idx += b"File" + struct.pack("<Q", len(body)) + body
        zi = zlib.compress(idx)
        ioff = o.tell()
        o.write(b"\x01" + struct.pack("<QQ", len(zi), len(idx)) + zi)
        o.seek(11)
        o.write(struct.pack("<Q", ioff))
    os.replace(tmp, path)


def kiri_sumber(pr):
    """-> {nama_kecil: (nama_relatif, path_sumber_bersih)} untuk semua .ks. Loose asli > patch*.xp3 > xp3 lain."""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    hasil, terenkripsi = {}, 0
    xp3 = sorted((f for f in os.listdir(pr.root) if f.lower().endswith(".xp3")),
                 key=lambda f: (f.lower().startswith("patch"), f.lower()))
    for f in xp3:
        p = os.path.join(pr.root, f)
        if os.path.abspath(p) in dibuat:
            continue
        try:
            with open(p, "rb") as fh:
                for nama, (segs, prot) in xp3_indeks(fh).items():
                    if not nama.lower().endswith((".ks", ".scn")) or ".." in nama.split("/"):
                        continue
                    if prot:
                        terenkripsi += 1
                        continue
                    dst = os.path.join(pr.kerja, "xp3", *nama.split("/"))
                    if not os.path.exists(dst):
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        with open(dst, "wb") as g:
                            g.write(xp3_baca(fh, segs))
                    hasil[nama.lower()] = (nama, dst)
        except Exception as e:
            print(f"[SKIP] {f}: {e.__class__.__name__}: {str(e)[:80]}")
    for r, ds, fs in os.walk(pr.root):
        for f in fs:
            if f.lower().endswith((".ks", ".scn")):
                full = os.path.join(r, f)
                if os.path.abspath(full) in dibuat:
                    continue
                rel = os.path.relpath(full, pr.root).replace("\\", "/")
                hasil[rel.lower()] = (rel, pr.cadangkan(full))
    if terenkripsi:
        print(f"[Peringatan] {terenkripsi} file .ks di XP3 terenkripsi dan dilewati. Bongkar dulu dengan alat khusus "
              f"(mis. GARbro di PC), taruh hasilnya di folder game, lalu ulangi.")
    return hasil


def kiri_ekstrak(pr):
    entries, nama_ada = [], {}
    for key, (rel, src) in sorted(kiri_sumber(pr).items()):
        if key.endswith(".scn"):
            try:
                entries += scn_ekstrak_file(rel, _baca(src, "rb"), nama_ada)
            except Exception as e:
                print(f"[SKIP] {rel}: {e}")
            continue
        try:
            baris, _meta, _nl = baca_ks(src)
        except Exception as e:
            print(f"[SKIP] {rel}: {e}")
            continue
        pem = pembicara_per_baris(baris)
        lbl = label_per_baris(baris)
        for it in klasifikasi_ks(baris, hash_nama=False, tag_attr={}):
            if it[0] == "teks":
                entries.append(entri(rel, f"L{it[1]}-{it[2]}", "\n".join(baris[it[1]:it[2] + 1]), "dialog"))
                entries[-1]["grup"] = f"{rel} {lbl[it[1]]}"
                if pem[it[1]]:
                    entries[-1]["pembicara"] = pem[it[1]]
    return entries + list(nama_ada.values())


def kiri_inject(pr, entries, lap):
    sumber = kiri_sumber(pr)
    per_file, tl_nama = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_TYRANO, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
            continue
        per_file.setdefault(e["file"], []).append(e)
    if tl_nama:                                    # .scn tanpa entri teks tetap perlu nama tokoh diterjemahkan
        for key, (rel, _src) in sumber.items():
            if key.endswith(".scn"):
                per_file.setdefault(rel, [])
    ditulis = {}
    for rel, daftar in per_file.items():
        if rel.lower() not in sumber:
            continue
        _nama, src = sumber[rel.lower()]
        if rel.lower().endswith(".scn"):
            try:
                data = scn_inject_file(_baca(src, "rb"), {e["path"]: e for e in daftar}, tl_nama, lap, KODE_TYRANO)
            except Exception as e:
                print(f"[SKIP] {rel}: {e}")
                continue
            if data is None:
                continue
            tujuan = os.path.join(pr.root, *rel.split("/"))
            baru = not os.path.exists(tujuan)
            tulis_atomik(tujuan, data)
            if baru:
                pr.catat_baru(tujuan)
            ditulis[rel] = data
            continue
        baris, meta, nl = baca_ks(src)
        hasil = ks_terapkan(baris, daftar, lap)
        if hasil == baris:
            continue
        tujuan = os.path.join(pr.root, *rel.split("/"))
        baru = not os.path.exists(tujuan)
        os.makedirs(os.path.dirname(tujuan), exist_ok=True)
        tulis_ks(tujuan, hasil, meta, nl)
        if baru:
            pr.catat_baru(tujuan)
        ditulis[rel] = _baca(tujuan, "rb")
    patch = os.path.join(pr.root, "patch.xp3")
    if ditulis and SET["buat_patch_xp3"]:
        if os.path.exists(patch) and os.path.abspath(patch) not in {os.path.abspath(p) for p in pr.daftar_dibuat()}:
            print("  [Info] Game sudah punya patch.xp3 sendiri, jadi patch.xp3 baru tidak dibuat (file .ks lepas tetap ditulis).")
        else:
            xp3_tulis(patch, ditulis)
            pr.catat_baru(patch)
            print(f"  patch.xp3 dibuat ({len(ditulis)} file). File .ks lepas juga ditulis di folder game.")
    return len(ditulis)


# ==========================================================
# ENGINE VISUAL NOVEL TAMBAHAN (tahap 1): NScripter/ONScripter, Artemis, BGI/Ethornell, WillPlus/AdvHD, SiglusEngine,
# KiriKiri Z .scn (PSB, dipakai engine KIRIKIRI).
# Ditulis sendiri. Tata letak arsip Artemis (.pfs) dan BGI (.arc, kompresi DSC) mengikuti dokumentasi format
# di GARbro (lisensi MIT, (c) morkt). Prinsip: sumber selalu dibaca dari salinan ASLI, hasil ditulis ke folder game.
# ==========================================================
KODE_NSCRIPTER = re.compile(r"!s\d+|!sd|!w\d+|!d\d+|#[0-9A-Fa-f]{6}|[@\\]|[%$](?:\d+|[A-Za-z_]\w*)|/$", re.M)
KODE_ARTEMIS = re.compile(r"<#\d+>")
KODE_BGI = re.compile(r"<[^<>\n]{1,40}>|\\[nrt]")


def tulis_atomik(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".sementara"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _u32(b, p):
    return int.from_bytes(b[p:p + 4], "little")


def teks_sjis_aman(s, enc="cp932"):
    """Huruf yang tidak ada di Shift-JIS diganti padanan ASCII-nya (é -> e), sisanya '?'."""
    out = []
    for ch in s:
        try:
            ch.encode(enc)
            out.append(ch)
        except UnicodeEncodeError:
            out.append(unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode() or "?")
    return "".join(out)


def _dekode_teks(raw):
    """-> (teks, encoding, bom). utf-8 bila valid (dan ada huruf non-ASCII), selain itu cp932. Byte aneh dipertahankan."""
    bom = raw.startswith(b"\xef\xbb\xbf")
    if bom:
        raw = raw[3:]
    if bom or any(b > 0x7f for b in raw[:65536]):
        try:
            return raw.decode("utf-8"), "utf-8", bom
        except UnicodeDecodeError:
            pass
    return raw.decode("cp932", "surrogateescape"), "cp932", bom


def _enkode_teks(teks, enc, bom):
    if enc == "cp932":
        return teks.encode("cp932", "surrogateescape")
    return (b"\xef\xbb\xbf" if bom else b"") + teks.encode("utf-8", "surrogateescape")


# ---------------------------------------------------------- NScripter / ONScripter
# Skrip: nscript.dat (XOR 0x84) atau 0.txt..99.txt. Baris teks = diawali huruf non-ASCII atau ` (mode huruf latin).
# Satu kalimat = baris teks berurutan sampai tanda ganti halaman '\'. Kode di dalam teks (@ \ !w100 #ffffff $1 %2) dijaga.
NS_PERINTAH = {"caption": "sistem", "versionstr": "sistem", "rmenu": "sistem", "savename": "sistem", "strsp": "sistem",
               "mesbox": "sistem", "yesnobox": "sistem", "okcancelbox": "sistem", "select": "pilihan", "selgosub": "pilihan",
               "selnum": "pilihan", "csel": "pilihan", "lsp": "sprite", "lsph": "sprite", "lsp2": "sprite", "lsph2": "sprite"}
RE_NS_TXT = re.compile(r"\d{1,2}\.txt", re.I)
RE_NS_SPRITE = re.compile(r"^(:s[^;\"]*;(?:#[0-9A-Fa-f]{6})?)(.*)$", re.S)


def ns_cek(d, isi):
    low = {f.lower(): f for f in isi}
    if "nscript.dat" in low:
        return True
    txt = [f for f in low if RE_NS_TXT.fullmatch(f)]
    if not txt:
        return False
    if any(f.endswith((".nsa", ".sar", ".ns2")) for f in low):
        return True
    try:
        with open(os.path.join(d, low[sorted(txt)[0]]), "rb") as f:
            kepala = f.read(8192).lower()
        return b"*define" in kepala and b"*start" in kepala
    except OSError:
        return False


def ns_sumber(pr):
    """-> [(rel, path_bersih, jenis)] jenis 'dat' (XOR 0x84) atau 'txt'."""
    out = []
    for f in sorted(os.listdir(pr.root), key=lambda x: (len(x), x.lower())):
        low = f.lower()
        if low == "nscript.dat" or RE_NS_TXT.fullmatch(low):
            p = os.path.join(pr.root, f)
            if os.path.isfile(p):
                out.append((f, pr.cadangkan(p), "dat" if low.endswith(".dat") else "txt"))
    return out


def ns_baca(path, jenis):
    raw = _baca(path, "rb")
    if jenis == "dat":
        raw = bytes(b ^ 0x84 for b in raw)
    teks, enc, bom = _dekode_teks(raw)
    return teks.split("\n"), enc, bom


def ns_tulis(path, baris, jenis, enc, bom):
    teks = "\n".join(baris)
    raw = _enkode_teks(teks_sjis_aman(teks) if enc == "cp932" else teks, enc, bom)
    if jenis == "dat":
        raw = bytes(b ^ 0x84 for b in raw)
    tulis_atomik(path, raw)


def _ns_baris_teks(s):
    t = s.strip().rstrip("\r")
    return bool(t) and (ord(t[0]) > 0x7f or t[0] == "`")


def _ns_kutip(baris):
    """-> [(awal, akhir)] isi tiap "..." di satu baris perintah (di luar komentar ;)."""
    out, i, n = [], 0, len(baris)
    while i < n:
        c = baris[i]
        if c == ";":
            break
        if c == '"':
            j = baris.find('"', i + 1)
            if j < 0:
                break
            out.append((i + 1, j))
            i = j + 1
        else:
            i += 1
    return out


def _ns_perintah_di(baris, pos):
    """Nama perintah tempat posisi pos berada (perintah dipisah ':' di luar kutip)."""
    awal, dalam = 0, False
    for i, c in enumerate(baris[:pos]):
        if c == '"':
            dalam = not dalam
        elif c == ":" and not dalam:
            awal = i + 1
    m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)", baris[awal:])
    return m.group(1).lower() if m else ""


def ns_pindai(baris):
    """-> [('teks', a, b)] dan [('kutip', i, k, isi, jenis)]"""
    hasil, i, n = [], 0, len(baris)
    while i < n:
        s = baris[i]
        if _ns_baris_teks(s):
            a = i
            while i < n and _ns_baris_teks(baris[i]):
                if baris[i].rstrip("\r").rstrip().endswith("\\"):
                    break
                i += 1
            b = min(i, n - 1)
            if not _ns_baris_teks(baris[b]):
                b -= 1
            hasil.append(("teks", a, b))
            i = b + 1
            continue
        t = s.strip()
        if t and t[0] not in ";*~":
            for k, (x, y) in enumerate(_ns_kutip(s)):
                isi = s[x:y]
                if not any(ord(c) > 0x7f for c in isi):
                    continue
                cmd = _ns_perintah_di(s, x)
                jenis = NS_PERINTAH.get(cmd)
                if not jenis:
                    continue
                if jenis == "sprite":
                    m = RE_NS_SPRITE.match(isi)
                    if not m or not any(ord(c) > 0x7f for c in m.group(2)):
                        continue
                    isi = m.group(2)
                elif re.search(r"\.\w{2,4}$|[\\/]", isi):
                    continue
                hasil.append(("kutip", i, k, isi, "pilihan" if jenis == "pilihan" else "sistem"))
        i += 1
    return hasil


def _ns_bersih(s):
    t = s.strip().rstrip("\r")
    return t[1:] if t.startswith("`") else t


def ns_ekstrak(pr):
    entries = []
    for rel, src, jenis in ns_sumber(pr):
        baris, _enc, _bom = ns_baca(src, jenis)
        lbl = ""
        for it in ns_pindai(baris):
            if it[0] == "teks":
                _t, a, b = it
                for j in range(a, -1, -1):
                    if baris[j].lstrip().startswith("*"):
                        lbl = baris[j].strip().rstrip("\r")
                        break
                e = entri(rel, f"L{a}-{b}", "\n".join(_ns_bersih(baris[j]) for j in range(a, b + 1)), "dialog")
                e["grup"] = f"{rel} {lbl}".strip()
                entries.append(e)
            else:
                _t, i, k, isi, kind = it
                entries.append(entri(rel, f"Q{i}.{k}", isi, kind))
    return entries


def _ns_baris_keluar(t, indent):
    t = t.rstrip()
    c = t.lstrip()[:1]
    if c and ord(c) < 0x80 and c not in "@\\#!%$`":
        t = "`" + t
    return indent + t


def ns_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], []).append(e)
    n = 0
    for rel, src, jenis in ns_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        baris, enc, bom = ns_baca(src, jenis)
        ganti_teks, ganti_kutip = {}, {}
        for e in daftar:
            tl = terjemahan_valid(e, KODE_NSCRIPTER, lap)
            if tl is None:
                continue
            p = e["path"]
            if p.startswith("L"):
                a, b = map(int, p[1:].split("-"))
                ganti_teks[a] = (b, tl)
            else:
                i, k = map(int, p[1:].split("."))
                ganti_kutip.setdefault(i, {})[k] = tl.replace('"', "'").replace("\n", " ")
            lap.dipakai += 1
        for i in sorted(ganti_kutip, reverse=True):
            s = baris[i]
            for k, (x, y) in sorted(enumerate(_ns_kutip(s)), reverse=True):
                if k not in ganti_kutip[i]:
                    continue
                isi, baru = s[x:y], ganti_kutip[i][k]
                m = RE_NS_SPRITE.match(isi)
                if m and _ns_perintah_di(s, x) in ("lsp", "lsph", "lsp2", "lsph2"):
                    baru = m.group(1) + baru
                s = s[:x] + baru + s[y:]
            baris[i] = s
        for a in sorted(ganti_teks, reverse=True):
            b, tl = ganti_teks[a]
            awal = baris[a]
            indent = awal[:len(awal) - len(awal.lstrip())]
            cr = "\r" if baris[b].endswith("\r") else ""
            baris[a:b + 1] = [_ns_baris_keluar(t, indent) + cr for t in tl.split("\n")]
        if not ganti_teks and not ganti_kutip:
            continue
        ns_tulis(os.path.join(pr.root, rel), baris, jenis, enc, bom)
        n += 1
    return n


# ---------------------------------------------------------- Artemis: arsip .pfs (pf2 / pf6 / pf8)
def pfs_indeks(path):
    """-> (versi, [(nama, offset, ukuran)], kunci_xor atau None)"""
    import hashlib
    with open(path, "rb") as f:
        h = f.read(11)
        if len(h) < 11 or h[:2] != b"pf" or h[2:3] not in (b"2", b"6", b"8"):
            raise ValueError("bukan arsip PFS")
        ver = h[2:3].decode()
        isz = _u32(h, 3)
        f.seek(7)
        idx = f.read(isz)
    if len(idx) < isz:
        raise ValueError("indeks PFS terpotong")
    out = []
    if ver == "2":
        cnt, p = _u32(idx, 4), 8
        for _ in range(cnt):
            nl = _u32(idx, p)
            nama = idx[p + 4:p + 4 + nl].decode("cp932", "replace")
            p += 4 + nl + 0x0C
            out.append((nama.replace("\\", "/"), _u32(idx, p), _u32(idx, p + 4)))
            p += 8
        return ver, out, None
    cnt, p = _u32(idx, 0), 4
    for _ in range(cnt):
        nl = _u32(idx, p)
        nb = idx[p + 4:p + 4 + nl]
        try:
            nama = nb.decode("utf-8")
        except UnicodeDecodeError:
            nama = nb.decode("cp932", "replace")
        p += 4 + nl + 4
        out.append((nama.replace("\\", "/"), _u32(idx, p), _u32(idx, p + 4)))
        p += 8
    return ver, out, (hashlib.sha1(idx).digest() if ver == "8" else None)


def _xor_kunci(data, kunci):
    if not kunci:
        return data
    k = (kunci * (len(data) // len(kunci) + 1))[:len(data)]
    return (int.from_bytes(data, "little") ^ int.from_bytes(k, "little")).to_bytes(len(data), "little")


def pfs_baca(path, off, size, kunci):
    with open(path, "rb") as f:
        f.seek(off)
        return _xor_kunci(f.read(size), kunci)


def pfs_tulis(path, files, ver="8"):
    """files: {nama: bytes}. pf8 = data di-XOR dengan SHA-1 indeks; pf6 polos."""
    import hashlib
    names = [(k, k.replace("/", "\\").encode("utf-8" if ver == "8" else "cp932")) for k in files]
    isz = 4 + sum(4 + len(nb) + 12 for _, nb in names)
    pos, idx = 7 + isz, bytearray(struct.pack("<I", len(names)))
    for k, nb in names:
        idx += struct.pack("<I", len(nb)) + nb + struct.pack("<III", 0, pos, len(files[k]))
        pos += len(files[k])
    kunci = hashlib.sha1(bytes(idx)).digest() if ver == "8" else None
    tmp = path + ".sementara"
    with open(tmp, "wb") as o:
        o.write(b"pf" + ver.encode() + struct.pack("<I", isz) + bytes(idx))
        for k, _ in names:
            o.write(_xor_kunci(files[k], kunci))
    os.replace(tmp, path)


RE_PFS = re.compile(r"^(.+\.pfs)(?:\.(\d{3}))?$", re.I)


def art_cek(d, isi):
    return any(RE_PFS.match(f) for f in isi) and not any(f.lower().endswith(".xp3") for f in isi)


def art_arsip(pr):
    """Arsip PFS urut muat: X.pfs lalu X.pfs.000, .001 ... (yang belakangan menimpa). Arsip buatan kita dilewati."""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in os.listdir(pr.root):
        m = RE_PFS.match(f)
        p = os.path.join(pr.root, f)
        if m and os.path.isfile(p) and os.path.abspath(p) not in dibuat:
            out.append((m.group(1).lower(), -1 if m.group(2) is None else int(m.group(2)), f, p))
    return sorted(out)


def art_sumber(pr):
    """-> {nama_dalam_arsip: (dasar, path_arsip_bersih, off, size, kunci, versi)} untuk skrip .ast (versi terakhir menang)."""
    hasil = {}
    for dasar, _no, f, p in art_arsip(pr):
        try:
            ver, ents, kunci = pfs_indeks(p)
        except Exception as e:
            print(f"[SKIP] {f}: {e}")
            continue
        for nama, off, size in ents:
            if nama.lower().endswith(".ast"):
                hasil[nama] = (dasar, p, off, size, kunci, ver)
    if not hasil:                                   # tanpa arsip: skrip lepas (mode pengembang / versi tertentu)
        for r, _ds, fs in os.walk(pr.root):
            for x in fs:
                if x.lower().endswith(".ast"):
                    full = os.path.join(r, x)
                    hasil[os.path.relpath(full, pr.root).replace("\\", "/")] = ("", pr.cadangkan(full), 0, -1, None, "")
    return hasil


def art_baca(src):
    _d, p, off, size, kunci, _v = src
    raw = _baca(p, "rb") if size < 0 else pfs_baca(p, off, size, kunci)
    return _dekode_teks(raw)


# --- pengurai tabel Lua (.ast) yang mencatat posisi setiap nilai
class _LuaStr:
    __slots__ = ("nilai", "a", "b")

    def __init__(self, nilai, a, b):
        self.nilai, self.a, self.b = nilai, a, b


class _LuaTab:
    __slots__ = ("isi", "a", "b")          # isi: [(kunci atau None, nilai, awal_item)]

    def __init__(self, isi, a, b):
        self.isi, self.a, self.b = isi, a, b

    def get(self, k):
        for kk, v, _ in self.isi:
            if kk == k:
                return v
        return None

    def posisi(self):
        return [v for kk, v, _ in self.isi if kk is None]


class _LuaAtom:
    __slots__ = ("teks", "a", "b")

    def __init__(self, teks, a, b):
        self.teks, self.a, self.b = teks, a, b


class _LuaUrai:
    ESC = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}

    def __init__(self, s):
        self.s, self.i = s, 0

    def gagal(self):
        raise ValueError(f"format .ast tidak dikenali (posisi {self.i})")

    def spasi(self):
        s, n = self.s, len(self.s)
        while self.i < n:
            c = s[self.i]
            if c in " \t\r\n\ufeff":
                self.i += 1
            elif s.startswith("--", self.i):
                m = re.match(r"--\[(=*)\[", s[self.i:self.i + 8])
                if m:
                    j = s.find("]" + m.group(1) + "]", self.i)
                    self.i = n if j < 0 else j + len(m.group(1)) + 2
                else:
                    j = s.find("\n", self.i)
                    self.i = n if j < 0 else j + 1
            else:
                break

    def string(self):
        s, a = self.s, self.i
        q = s[a]
        if q == "[":
            m = re.match(r"\[(=*)\[", s[a:a + 8])
            tutup = "]" + m.group(1) + "]"
            j = s.find(tutup, a)
            if j < 0:
                self.gagal()
            isi = s[a + len(m.group(0)):j]
            self.i = j + len(tutup)
            return _LuaStr(isi[1:] if isi.startswith("\n") else isi, a, self.i)
        out, i = [], a + 1
        while i < len(s) and s[i] != q:
            if s[i] == "\\" and i + 1 < len(s):
                out.append(self.ESC.get(s[i + 1], s[i + 1]))
                i += 2
            else:
                out.append(s[i])
                i += 1
        if i >= len(s):
            self.gagal()
        self.i = i + 1
        return _LuaStr("".join(out), a, self.i)

    def nilai(self, dalam=0):
        self.spasi()
        if self.i >= len(self.s):
            self.gagal()
        c = self.s[self.i]
        if c == "{":
            return self.tabel(dalam + 1)
        if c in "\"'" or (c == "[" and re.match(r"\[=*\[", self.s[self.i:self.i + 8])):
            return self.string()
        m = re.compile(r"[^,;}\s]+").match(self.s, self.i)
        if not m:
            self.gagal()
        self.i = m.end()
        return _LuaAtom(m.group(0), m.start(), m.end())

    def tabel(self, dalam):
        if dalam > 80:
            self.gagal()
        a = self.i
        self.i += 1
        isi = []
        while True:
            self.spasi()
            if self.i >= len(self.s):
                self.gagal()
            if self.s[self.i] == "}":
                self.i += 1
                return _LuaTab(isi, a, self.i)
            awal, kunci = self.i, None
            m = re.compile(r"([A-Za-z_]\w*)\s*=(?!=)").match(self.s, self.i)
            if m:
                kunci = m.group(1)
                self.i = m.end()
            elif self.s[self.i] == "[" and not re.match(r"\[=*\[", self.s[self.i:self.i + 8]):
                self.i += 1
                k = self.nilai(dalam)
                self.spasi()
                if self.s[self.i:self.i + 1] != "]":
                    self.gagal()
                self.i += 1
                self.spasi()
                if self.s[self.i:self.i + 1] != "=":
                    self.gagal()
                self.i += 1
                kunci = k.nilai if isinstance(k, _LuaStr) else getattr(k, "teks", "")
            v = self.nilai(dalam)
            isi.append((kunci, v, awal))
            self.spasi()
            if self.s[self.i:self.i + 1] in (",", ";"):
                self.i += 1


def art_urai(teks):
    """-> tabel 'ast' atau None"""
    m = re.search(r"(?m)^\s*ast\s*=\s*\{", teks)
    if not m:
        return None
    u = _LuaUrai(teks)
    u.i = teks.index("{", m.start())
    return u.tabel(1)


ART_BUKAN_BAHASA = {"vo", "vl", "linemode", "pagebreak", "voice"}


def _art_tag(t):
    """Nama tag tabel {"rt2"} / {"ruby", text=...} -> 'rt2' / 'ruby' / ''"""
    p = t.posisi()
    return p[0].nilai if p and isinstance(p[0], _LuaStr) else ""


def _art_pesan(teks, msg):
    """Satu pesan -> (teks asli dengan \\n & <#n>, {n: sumber tag}, item_posisi) atau None."""
    item = msg.posisi()
    if not item or not any(isinstance(v, _LuaStr) for v in item):
        return None
    tags = [_art_tag(v) if isinstance(v, _LuaTab) else None for v in item]
    ada_tutup_ruby = "/ruby" in tags
    out, peta, n = [], {}, 0
    for v, tg in zip(item, tags):
        if isinstance(v, _LuaStr):
            out.append(v.nilai)
        elif isinstance(v, _LuaTab) and tg == "rt2":
            out.append("\n")
        elif isinstance(v, _LuaTab) and tg in ("ruby", "/ruby") and ada_tutup_ruby:
            continue                                   # bacaan furigana tidak diterjemahkan
        else:
            n += 1
            peta[n] = teks[v.a:v.b]
            out.append(f"<#{n}>")
    return "".join(out), peta, item


def _art_bahasa(tab):
    """Kunci bahasa yang dipakai di blok text/select: 'ja' bila ada, selain itu yang pertama."""
    kunci = [k for k, v, _ in tab.isi if k and k not in ART_BUKAN_BAHASA and isinstance(v, _LuaTab)]
    return "ja" if "ja" in kunci else (kunci[0] if kunci else None)


def art_jelajah(teks):
    """Hasilkan (jenis, path, data) untuk semua teks di satu .ast. jenis: 'pesan' | 'pilihan' | 'nama'"""
    ast = art_urai(teks)
    if ast is None:
        return
    for blok, bv, _ in ast.isi:
        if not isinstance(bv, _LuaTab):
            continue
        blok = blok or "?"
        tx = bv.get("text")
        if isinstance(tx, _LuaTab):
            lang = _art_bahasa(tx)
            arr = tx.get(lang) if lang else None
            if isinstance(arr, _LuaTab):
                for i, msg in enumerate(arr.posisi()):
                    if not isinstance(msg, _LuaTab):
                        continue
                    nm = msg.get("name")
                    nama = None
                    if isinstance(nm, _LuaTab):
                        ns = [v for v in nm.posisi() if isinstance(v, _LuaStr)]
                        if ns:
                            nama = ns[-1].nilai
                            yield "nama", None, (nm, ns)
                    yield "pesan", f"{blok}/{lang}/{i}", (msg, nama)
        for k, v, _ in bv.isi:                          # tag {"select", ja={...}} / select = {...}
            if isinstance(v, _LuaTab):
                cands = [v] if k == "select" else ([v] if _art_tag(v) == "select" else [])
                for c in cands:
                    lang = _art_bahasa(c)
                    arr = c.get(lang) if lang else None
                    if isinstance(arr, _LuaTab):
                        for j, s in enumerate(arr.posisi()):
                            if isinstance(s, _LuaStr) and s.nilai.strip():
                                yield "pilihan", f"{blok}/select/{lang}/{j}", s


def art_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, src in sorted(art_sumber(pr).items()):
        try:
            teks, _enc, _bom = art_baca(src)
            for jenis, path, data in art_jelajah(teks):
                if jenis == "nama":
                    nm = data[1][-1].nilai
                    if nm.strip() and nm not in nama_ada:
                        nama_ada[nm] = entri("nama tokoh", f"nama:{nm}", nm, "nama")
                elif jenis == "pesan":
                    msg, nama = data
                    r = _art_pesan(teks, msg)
                    if r and r[0].strip():
                        e = entri(rel, path, r[0], "dialog")
                        if nama:
                            e["pembicara"] = nama
                        e["grup"] = f"{rel} {path.split('/')[0]}"
                        entries.append(e)
                else:
                    entries.append(entri(rel, path, data.nilai, "pilihan"))
        except Exception as ex:
            print(f"[SKIP] {rel}: {ex.__class__.__name__}: {str(ex)[:100]}")
    return entries + list(nama_ada.values())


def _lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "").replace("\n", "\\n") + '"'


def _art_isi_baru(tl, peta):
    """Terjemahan -> isi pesan Lua: "baris", {"rt2"}, "baris" dengan tag asli di tempat <#n>."""
    bagian = []
    for i, baris in enumerate(tl.split("\n")):
        if i:
            bagian.append('{"rt2"}')
        for tok in re.split(r"(<#\d+>)", baris):
            m = re.fullmatch(r"<#(\d+)>", tok)
            if m:
                bagian.append(peta[int(m.group(1))])
            elif tok:
                bagian.append(_lua_str(tok))
    return ", ".join(bagian) if bagian else '""'


def art_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_ARTEMIS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    ganti_file, per_dasar = {}, {}
    for rel, src in art_sumber(pr).items():
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        teks, enc, bom = art_baca(src)
        ganti = []
        for jenis, path, data in art_jelajah(teks):
            if jenis == "nama":
                nm_tab, ns = data
                if ns[-1].nilai in tl_nama:
                    ganti.append((nm_tab.a, nm_tab.b, "{" + _lua_str(ns[0].nilai) + ", " + _lua_str(tl_nama[ns[-1].nilai]) + "}"))
                continue
            e = daftar.get(path)
            if not e:
                continue
            tl = terjemahan_valid(e, KODE_ARTEMIS, lap)
            if tl is None:
                continue
            if jenis == "pilihan":
                ganti.append((data.a, data.b, _lua_str(tl.replace("\n", " "))))
            else:
                msg, _nama = data
                r = _art_pesan(teks, msg)
                if not r:
                    continue
                _o, peta, item = r
                a, b = item[0].a, item[-1].b
                if any(k is not None and a <= pos < b for k, _v, pos in msg.isi):
                    lap.lewati(e, "susunan pesan .ast tidak biasa (kunci di tengah teks)")
                    continue
                ganti.append((a, b, _art_isi_baru(tl, peta)))
            lap.dipakai += 1
        if not ganti:
            continue
        for a, b, baru in sorted(ganti, reverse=True):
            teks = teks[:a] + baru + teks[b:]
        data_baru = _enkode_teks(teks, enc, bom)
        dasar, p_arsip = src[0], src[1]
        if not dasar:                                   # skrip lepas
            tujuan = os.path.join(pr.root, *rel.split("/"))
            tulis_atomik(tujuan, data_baru)
            ganti_file[rel] = None
            continue
        per_dasar.setdefault(dasar, {})[rel] = (data_baru, src[5])
    for dasar, files in per_dasar.items():
        nomor = [no for d, no, _f, _p in art_arsip(pr) if d == dasar]
        no = max(nomor + [-1]) + 1
        nama_patch = next(f for d, _n, f, _p in art_arsip(pr) if d == dasar).split(".pfs")[0] + f".pfs.{no:03d}"
        tujuan = os.path.join(pr.root, nama_patch)
        ver = "8" if any(v == "8" for _d, v in files.values()) else "6"
        pfs_tulis(tujuan, {k: v[0] for k, v in files.items()}, ver)
        pr.catat_baru(tujuan)
        print(f"  Arsip patch {nama_patch} dibuat ({len(files)} skrip). Arsip asli tidak diubah.")
        ganti_file.update(files)
    return len(ganti_file)


# ---------------------------------------------------------- BGI / Ethornell: arsip .arc + DSC + skrip biner
BGI_ARC1, BGI_ARC2 = b"PackFile    ", b"BURIKO ARC20"
BGI_SKRIP = b"BurikoCompiledScriptVer1.00\0"


def bgi_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".arc"):
            try:
                with open(os.path.join(d, f), "rb") as h:
                    if h.read(12) in (BGI_ARC1, BGI_ARC2):
                        return True
            except OSError:
                pass
    return False


def bgi_arc_indeks(path):
    """-> (jenis 1|2, base_data, [(nama, off_relatif, size, posisi_indeks)])"""
    with open(path, "rb") as f:
        h = f.read(16)
        if h[:12] == BGI_ARC1:
            jenis, lebar, nlen = 1, 0x20, 0x10
        elif h[:12] == BGI_ARC2:
            jenis, lebar, nlen = 2, 0x80, 0x60
        else:
            raise ValueError("bukan arsip BGI")
        cnt = _u32(h, 12)
        if cnt > 0xfffff:
            raise ValueError("jumlah entri arsip BGI tidak wajar")
        idx = f.read(lebar * cnt)
    out = []
    for i in range(cnt):
        p = i * lebar
        nama = idx[p:p + nlen].split(b"\0")[0].decode("cp932", "replace")
        out.append((nama, _u32(idx, p + nlen), _u32(idx, p + nlen + 4), 16 + p))
    return jenis, 16 + lebar * cnt, out


def dsc_buka(b):
    """Dekompresi 'DSC FORMAT 1.00' (Huffman + LZ, tabel kedalaman diacak dengan generator kunci)."""
    magic = (b[0] | (b[1] << 8)) << 16
    kunci, ukuran, jml = _u32(b, 0x10), _u32(b, 0x14), _u32(b, 0x18)
    kodes = []
    for i in range(512):
        v0 = (20021 * (kunci & 0xffff)) & 0xffffffff
        v1 = ((magic | (kunci >> 16)) * 20021 + kunci * 346) & 0xffffffff
        v1 = (v1 + (v0 >> 16)) & 0xffff
        kunci = ((v1 << 16) + (v0 & 0xffff) + 1) & 0xffffffff
        d = (b[0x20 + i] - (v1 & 0xff)) & 0xff
        if d:
            kodes.append((d, i))
    kodes.sort()
    simpul = {}                                  # indeks -> kode (daun) atau (kiri, kanan)
    letak = [[0], []]
    nxt, perlu, kedalaman, sisi, n = 1, 1, 0, 0, 0
    while n < len(kodes):
        cur, sisi = sisi, sisi ^ 1
        ada = 0
        while n < len(kodes) and kodes[n][0] == kedalaman:
            simpul[letak[cur][ada]] = kodes[n][1]
            ada += 1
            n += 1
        buat = perlu - ada
        letak[sisi] = [0] * (buat * 2)
        for i in range(buat):
            letak[sisi][2 * i], letak[sisi][2 * i + 1] = nxt, nxt + 1
            simpul[letak[cur][ada + i]] = (nxt, nxt + 1)
            nxt += 2
        kedalaman += 1
        perlu = buat * 2
    bits = int.from_bytes(b[0x220:], "big")
    nbit = (len(b) - 0x220) * 8
    pos, out = 0, bytearray()
    for _ in range(jml):
        node = simpul[0]
        while isinstance(node, tuple):
            if pos >= nbit:
                raise ValueError("data DSC terpotong")
            node = simpul[node[(bits >> (nbit - 1 - pos)) & 1]]
            pos += 1
        if node >= 256:
            if pos + 12 > nbit:
                break
            off = ((bits >> (nbit - 12 - pos)) & 0xfff) + 2
            pos += 12
            cnt = (node & 0xff) + 2
            src = len(out) - off
            for k in range(cnt):
                out.append(out[src + k])
        else:
            out.append(node)
    return bytes(out[:ukuran])


def bgi_isi(raw):
    return dsc_buka(raw) if raw[:16] == b"DSC FORMAT 1.00\0" else raw


def bgi_pindai(d):
    """Cari pointer teks di skrip 'BurikoCompiledScriptVer1.00'.
    Perintah push-string = dword 0x03 + alamat (relatif awal kode) yang menunjuk ke AWAL string di kolam string akhir file.
    -> (awal_kode, [(posisi_pointer, alamat, jenis 'M'|'N'|'P')])"""
    if not d.startswith(BGI_SKRIP) or len(d) < 0x24:
        return None, []
    co = 0x1C + _u32(d, 0x1C)
    n = len(d)
    calon = {}
    for p in range(co, n - 7, 4):
        if d[p] == 3 and d[p + 1:p + 4] == b"\0\0\0":
            a = _u32(d, p + 4)
            t = co + a
            if co < t < n and d[t - 1] == 0 and d.find(b"\0", t) > 0:
                calon[p] = a
    if not calon:
        return co, []
    kolam = min(a for p, a in calon.items() if co + a > p)
    push = {p: a for p, a in calon.items() if p < co + kolam and a >= kolam}

    def op(q):
        return _u32(d, q) if co <= q <= n - 4 else None

    def s(a):
        t = co + a
        return d[t:d.index(b"\0", t)]

    hasil = {}
    for p, a in sorted(push.items()):
        o = op(p + 8)
        if o in (0x140, 0x143):
            hasil[p] = "M"
            if p - 8 in push:
                hasil[p - 8] = "N"
        elif o == 0x145 and p - 8 in push:
            hasil[p] = "N"
            hasil[p - 8] = "M"
        elif o == 0x160 or (o == 0x1C and s(a) in (b"_SelectEx", b"_SelectExtend")):
            q = p if o == 0x160 else p - 8
            while q in push:
                hasil[q] = "P"
                q -= 8
    return co, [(p, push[p], j) for p, j in sorted(hasil.items()) if s(push[p]).strip()]


def bgi_sumber(pr):
    """-> [(nama_arsip, path_arsip_bersih, nama_entri, data_skrip)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".arc") or not os.path.isfile(p) or os.path.abspath(p) in dibuat:
            continue
        try:
            with open(p, "rb") as h:
                if h.read(12) not in (BGI_ARC1, BGI_ARC2):
                    continue
            src = pr.cadangkan(p)
            _j, base, ents = bgi_arc_indeks(src)
            with open(src, "rb") as h:
                for nama, off, size, _ip in ents:
                    h.seek(base + off)
                    kepala = h.read(min(size, 32))
                    if not (kepala.startswith(BGI_SKRIP) or kepala.startswith(b"DSC FORMAT 1.00\0")):
                        continue
                    h.seek(base + off)
                    try:
                        data = bgi_isi(h.read(size))
                    except Exception:
                        continue
                    if data.startswith(BGI_SKRIP):
                        out.append((f, src, nama, data))
        except Exception as e:
            print(f"[SKIP] {f}: {e.__class__.__name__}: {str(e)[:80]}")
    return out


def bgi_ekstrak(pr):
    entries, nama_ada = [], {}
    for arc, _src, nama, d in bgi_sumber(pr):
        co, ptr = bgi_pindai(d)
        rel = f"{arc}/{nama}"
        nm_aktif = None
        for p, a, j in ptr:
            t = co + a
            teks = d[t:d.index(b"\0", t)].decode("cp932", "replace")
            if j == "N":
                nm_aktif = teks
                if teks not in nama_ada:
                    nama_ada[teks] = entri("nama tokoh", f"nama:{teks}", teks, "nama")
                continue
            e = entri(rel, f"{j}{p:x}", teks, "dialog" if j == "M" else "pilihan")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def bgi_arc_tulis(src, dst, ganti):
    """Bangun ulang arsip BGI: entri di 'ganti' {nama: bytes} diganti (disimpan tanpa kompresi), sisanya disalin apa adanya."""
    jenis, base, ents = bgi_arc_indeks(src)
    with open(src, "rb") as f:
        kepala = bytearray(f.read(base))
    nlen = 0x10 if jenis == 1 else 0x60
    tmp = dst + ".sementara"
    with open(src, "rb") as f, open(tmp, "wb") as o:
        o.write(kepala)
        pos = 0
        for nama, off, size, ip in ents:
            if nama in ganti:
                data = ganti[nama]
                o.write(data)
                n = len(data)
            else:
                f.seek(base + off)
                sisa = size
                while sisa:
                    blok = f.read(min(sisa, 1 << 20))
                    if not blok:
                        break
                    o.write(blok)
                    sisa -= len(blok)
                n = size
            struct.pack_into("<II", kepala, ip + nlen, pos, n)
            pos += n
        o.seek(0)
        o.write(kepala)
    os.replace(tmp, dst)


def bgi_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_BGI, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for arc, src, nama, d in bgi_sumber(pr):
        rel = f"{arc}/{nama}"
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        co, ptr = bgi_pindai(d)
        out, ekor, sudah = bytearray(d), bytearray(), {}
        for p, a, j in ptr:
            t = co + a
            asli = d[t:d.index(b"\0", t)].decode("cp932", "replace")
            if j == "N":
                baru = tl_nama.get(asli)
            else:
                e = daftar.get(f"{j}{p:x}")
                baru = terjemahan_valid(e, KODE_BGI, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is None or baru == asli:
                continue
            raw = teks_sjis_aman(baru).encode("cp932", "replace")
            if raw not in sudah:
                sudah[raw] = len(d) + len(ekor) - co
                ekor += raw + b"\0"
            struct.pack_into("<I", out, p + 4, sudah[raw])
        if ekor:
            per_arc.setdefault((arc, src), {})[nama] = bytes(out + ekor)
    for (arc, src), ganti in per_arc.items():
        bgi_arc_tulis(src, os.path.join(pr.root, arc), ganti)
        print(f"  {arc}: {len(ganti)} skrip diperbarui (arsip dibangun ulang; asli aman di _asli/).")
    return sum(len(g) for g in per_arc.values())


# ---------------------------------------------------------- WillPlus / AdvHD (.ws2 di dalam .arc)
# Arsip .arc tanpa tanda: u32 jumlah_ekstensi; tiap ekstensi: ext[4] + u32 jumlah + u32 offset_tabel;
# tiap entri: nama[8 atau 12] + u32 ukuran + u32 offset (mutlak). Skrip .ws2 kadang diputar 2 bit per byte.
# Skrip dibaca dengan tabel operand per opcode (3 generasi mesin, dicoba berurutan): B=u8 H=u16 I=u32
# F=f32 A=alamat u32 S=string-NUL, huruf R = ulangi operand sebelumnya sebanyak u8.
# Teks boleh berubah panjang: semua operand alamat (A) dihitung ulang saat inject.
_WS2_SPEK = ("""
00 01=BHFAA 02=A 04=S 05 06=A 07=S 08=B 09=BHF 0a=HF 0b=HB 0c=HBHR 0d=HHF 0e=HHB 0f=B 11=SF 12=SBS 13
14=ISS 15=S 16=B 17 18=BS 19 1a=S 1b=B 1c=SSH 1d=H 1e=SSFFHHB 1f=SF 20=SFH 21=SHHH 22=SB
28=SSFFHHBHHB 29=SF 2a=SFH 2b=S 2c=S 2d=SB 2e 2f=SHF 32=S 33=SSBB 34=SSBB 35=SSBBB 36=SFFFFFFFBB 37=S
38=SB 39=SBBHR 3a=SBB 3b=SSHHHFFFFFFFF 3c=S 3d=H 3e 3f=SR 40=SSB 41=SB 42=SH 43=S 44=SSB 45=SHFFFF
46=SHBFFFF 47=SSHBBFFFFFHF 48=SSHBBS 49=SSS 4a=SS 4b=SHHFFFF 4c=SHHBFFFF 4d=SSHHBBFFFFFHF 4e=SSHHBBS
4f=SSHS 50=SSH 51=SSHFB 52=SSFHFBS 53=SS 54=SSS 55=SS 56=SBHFFFFFFFFFFFBFFFFBHSHSSF 57=SH 58=SS
59=SSH 5a=SHR 5b=SHB 5c=S 5d=SSB 5e=SFF 64=B 65=HBFFBS 66=S 67=BBHFFFFFB 68=B 6e=SS 6f=S 70=SH 71
72=SS 73=SSH fa fb=B fc=H fd fe=S ff""", """
1c=SSHB 5f=S 60=HHHH 61=BFFFF 62=S 63=SB 69=SBBFFFFFHF 6a=SHBBS 74=SS 75=SS 78=SSBB 79=SSF 7a=SSFBBS
7b=SS 7c=SSF 7d=SF 7e=S c8 c9=SSHHH ca=SS cb=SBB cc cd=SSSSSFB ce=B cf=SSF d0=SH d1=SH d2=S d3=S
d4=SHH f8 f9=BS""", """
11=SBF 14=ISSB 15=SB 16=BB 1e=SSFFHHBF 28=SSFFHHBHHBF 6b=SS 6c=SFF 78=SSBBB 7f=SFFFFF 80=S 81=SBSFFB
82=SSF 83=SSFF 84=SSSFHF 85=SSBF 86=SFFF 87=SF 88=SSSFHF 8c=SSSBB 8d=ISSBBS 8e=ISSBBS 8f=SS 90=S
96=HFFFF 97=HBFFFF 98=SHBBFFFFFHF 99=SHBBS 9a 9b=S 9c=SS 9d=S 9e=SB 9f=SB c9=SSHHHH e6=II e7 e8 f0=B""")


def _ws2_buat_tabel():
    out, cur = [], {}
    for blok in _WS2_SPEK:
        cur = dict(cur)
        for t in blok.split():
            op, _, sig = t.partition("=")
            cur[int(op, 16)] = sig
        out.append(cur)
    return out


WS2_OPS = _ws2_buat_tabel()
_ROR2 = bytes(((b >> 2) | (b << 6)) & 0xFF for b in range(256))
_ROL2 = bytes(((b << 2) | (b >> 6)) & 0xFF for b in range(256))
KODE_WILLPLUS = re.compile(r"%[A-Z]{1,3}\d*;?|\\[nrt]")
RE_WS2_EKOR = re.compile(r"(?:%[KP])+$")


class _Ws2Gagal(Exception):
    pass


def ws2_urai(d, ops):
    """Disassembler -> (teks [(off, panjang_tanpa_nul, jenis)], posisi_alamat). jenis: N nama, M pesan, P pilihan."""
    n, batas = len(d), len(d) - 8
    teks, alamat = [], []
    pos = 0

    def u8():
        nonlocal pos
        if pos >= n:
            raise _Ws2Gagal
        pos += 1
        return d[pos - 1]

    def operand(c, hasil):
        nonlocal pos
        if c == "B":
            hasil.append(u8())
        elif c in "HIFA":
            k = 2 if c == "H" else 4
            if pos + k > n:
                raise _Ws2Gagal
            if c == "A":
                alamat.append(pos)
            pos += k
            hasil.append(None)
        elif c == "S":
            e = d.find(b"\0", pos)
            if e < 0:
                raise _Ws2Gagal
            hasil.append((pos, e - pos))
            pos = e + 1
        else:
            raise _Ws2Gagal

    def operands(sig):
        hasil, i = [], 0
        while i < len(sig):
            if i + 1 < len(sig) and sig[i + 1] == "R":
                for _ in range(u8()):
                    operand(sig[i], hasil)
                i += 2
            else:
                operand(sig[i], hasil)
                i += 1
        return hasil

    def instruksi():
        op = u8()
        sig = ops.get(op)
        if sig is None:
            raise _Ws2Gagal
        return op, operands(sig)

    while pos < batas:
        op, o = instruksi()
        if op == 0x0F:                                 # pilihan: tiap opsi H S B H + 1 instruksi lompat
            for _ in range(o[0]):
                oo = operands("HSBH")
                if oo[1][1]:
                    teks.append((oo[1][0], oo[1][1], "P"))
                instruksi()
        elif op == 0x14 and len(o) >= 3 and o[2][1]:
            teks.append((o[2][0], o[2][1], "M"))
        elif op == 0x15 and o and o[0][1]:
            teks.append((o[0][0], o[0][1], "N"))
        elif op == 0x3F:
            tanda = False
            for s in o:
                if d[s[0]:s[0] + s[1]] == b"char":
                    tanda = True
                elif tanda and s[1]:
                    teks.append((s[0], s[1], "M"))
                    tanda = False
        elif op == 0x72 and len(o) >= 2 and o[1][1]:
            teks.append((o[1][0], o[1][1], "M"))
    teks.sort()
    return teks, alamat


def ws2_baca(raw):
    """-> (data_terdekripsi, terenkripsi?, teks, alamat) atau None bila bukan .ws2 yang dikenali."""
    if len(raw) < 16:
        return None
    for enc, d in ((False, raw), (True, raw.translate(_ROR2))):
        for ops in WS2_OPS:
            try:
                t, a = ws2_urai(d, ops)
                return d, enc, t, a
            except (_Ws2Gagal, IndexError):
                pass
    return None


def ws2_pecah(jenis, s):
    """-> (awalan, isi, akhiran) : %LC/%LF di depan nama, %K%P di belakang pesan disimpan utuh."""
    if jenis == "N":
        a = s[:3] if s[:3] in ("%LC", "%LF") else ""
        return a, s[len(a):], ""
    m = RE_WS2_EKOR.search(s)
    k = m.group(0) if m else ""
    return "", s[:len(s) - len(k)], k


def ws2_ganti(d, enc, alamat, ganti):
    """ganti {off: (panjang_lama_tanpa_nul, bytes_baru_tanpa_nul)} -> bytes skrip baru (dienkripsi lagi bila perlu)."""
    urut = sorted(ganti.items())
    out, cur, titik, geser = bytearray(), 0, [], 0
    for off, (lama, baru) in urut:
        out += d[cur:off] + baru
        cur = off + lama
        geser += len(baru) - lama
        titik.append((cur, geser))                 # posisi >= cur (lama) bergeser sebesar 'geser'
    out += d[cur:]
    kunci = [t for t, _ in titik]

    def peta(x):
        i = bisect.bisect_right(kunci, x)
        return x + (titik[i - 1][1] if i else 0)
    for p in alamat:
        np = peta(p)
        struct.pack_into("<I", out, np, peta(struct.unpack_from("<I", d, p)[0]))
    out = bytes(out)
    return out.translate(_ROL2) if enc else out


def will_arc_indeks(path):
    """-> [(nama, offset, ukuran, posisi_entri_di_indeks, panjang_nama)] atau None bila bukan arsip WillPlus."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            kepala = f.read(4)
            if len(kepala) < 4:
                return None
            ne = _u32(kepala, 0)
            if not 1 <= ne <= 64 or 4 + ne * 12 > size:
                return None
            dirs = f.read(ne * 12)
            for nlen in (8, 12):
                es = nlen + 8
                akhir_tabel = 4 + ne * 12
                for i in range(ne):
                    c, t = struct.unpack_from("<II", dirs, i * 12 + 4)
                    if c:
                        akhir_tabel = max(akhir_tabel, t + c * es)
                out, ok = [], True
                for i in range(ne):
                    ext = dirs[i * 12:i * 12 + 4].split(b"\0")[0]
                    c, t = struct.unpack_from("<II", dirs, i * 12 + 4)
                    if not ext or any(b < 0x21 or b > 0x7E for b in ext) or c > 500000 or t + c * es > size:
                        ok = False
                        break
                    f.seek(t)
                    tab = f.read(c * es)
                    for k in range(c):
                        nm = tab[k * es:k * es + nlen].split(b"\0")[0]
                        sz, off = struct.unpack_from("<II", tab, k * es + nlen)
                        if not nm or any(b < 0x20 for b in nm) or off < akhir_tabel or off + sz > size:
                            ok = False
                            break
                        out.append((nm.decode("cp932", "replace") + "." + ext.decode("ascii"), off, sz, t + k * es, nlen))
                    if not ok:
                        break
                if ok and out:
                    return out
    except OSError:
        pass
    return None


def will_cek(d, isi):
    low = [f.lower() for f in isi]
    if any(f.endswith(".ws2") for f in low):
        return True
    for f in isi:
        if f.lower().endswith(".arc") and os.path.isfile(os.path.join(d, f)):
            ent = will_arc_indeks(os.path.join(d, f))
            if ent and any(n.lower().endswith(".ws2") for n, *_ in ent):
                return True
    return False


def will_sumber(pr):
    """-> [(rel, jenis('arc'|'lepas'), path_bersih, nama_entri, raw)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not os.path.isfile(p) or os.path.abspath(p) in dibuat:
            continue
        fl = f.lower()
        try:
            if fl.endswith(".ws2"):
                src = pr.cadangkan(p)
                with open(src, "rb") as h:
                    out.append((f, "lepas", src, f, h.read()))
            elif fl.endswith(".arc"):
                ent = will_arc_indeks(p)
                if not ent or not any(n.lower().endswith(".ws2") for n, *_ in ent):
                    continue
                src = pr.cadangkan(p)
                with open(src, "rb") as h:
                    for nama, off, sz, _ip, _nl in will_arc_indeks(src):
                        if nama.lower().endswith(".ws2"):
                            h.seek(off)
                            out.append((f"{f}/{nama}", "arc", src, nama, h.read(sz)))
        except Exception as e:
            print(f"[SKIP] {f}: {e.__class__.__name__}: {str(e)[:80]}")
    return out


def will_ekstrak(pr):
    entries, nama_ada, gagal = [], {}, 0
    for rel, _j, _src, _nm, raw in will_sumber(pr):
        r = ws2_baca(raw)
        if not r:
            gagal += 1
            continue
        d, _enc, teks, _a = r
        nm_aktif = None
        for off, ln, j in teks:
            awal, isi, _akh = ws2_pecah(j, d[off:off + ln].decode("cp932", "replace"))
            if not isi.strip():
                continue
            if j == "N":
                nm_aktif = isi
                if isi not in nama_ada:
                    nama_ada[isi] = entri("nama tokoh", f"nama:{isi}", isi, "nama")
                continue
            e = entri(rel, f"{j}{off:x}", isi, "dialog" if j == "M" else "pilihan")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    if gagal:
        print(f"  [!] {gagal} skrip .ws2 tidak dikenali (versi mesin berbeda) dan dilewati.")
    return entries + list(nama_ada.values())


def will_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_WILLPLUS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc, n = {}, 0
    for rel, jenis, src, nama, raw in will_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        r = ws2_baca(raw)
        if not r:
            continue
        d, enc, teks, alamat = r
        ganti = {}
        for off, ln, j in teks:
            awal, isi, akh = ws2_pecah(j, d[off:off + ln].decode("cp932", "replace"))
            if j == "N":
                baru = tl_nama.get(isi)
            else:
                e = daftar.get(f"{j}{off:x}")
                baru = terjemahan_valid(e, KODE_WILLPLUS, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is None or baru == isi:
                continue
            ganti[off] = (ln, (awal + teks_sjis_aman(baru) + akh).encode("cp932", "replace").replace(b"\0", b" "))
        if not ganti:
            continue
        data = ws2_ganti(d, enc, alamat, ganti)
        if jenis == "lepas":
            tulis_atomik(os.path.join(pr.root, rel), data)
            n += 1
        else:
            per_arc.setdefault((rel.split("/", 1)[0], src), {})[nama] = data
    for (arc, src), gt in per_arc.items():
        will_arc_tulis(src, os.path.join(pr.root, arc), gt)
        print(f"  {arc}: {len(gt)} skrip diperbarui (arsip dibangun ulang; asli aman di _asli/).")
        n += len(gt)
    return n


def will_arc_tulis(src, dst, ganti):
    """Salin arsip asli lalu taruh skrip baru di ujung file; entri indeksnya diarahkan ke data baru."""
    ent = will_arc_indeks(src)
    tmp = dst + ".sementara"
    shutil.copyfile(src, tmp)
    with open(tmp, "r+b") as o:
        o.seek(0, 2)
        for nama, _off, _sz, ip, nlen in ent:
            if nama in ganti:
                pos = o.tell()
                o.write(ganti[nama])
                o.seek(ip + nlen)
                o.write(struct.pack("<II", len(ganti[nama]), pos))
                o.seek(0, 2)
    os.replace(tmp, dst)


# ---------------------------------------------------------- SiglusEngine (Scene.pck)
# Scene.pck: kepala 23 int32; [13..15] indeks+nama scene (UTF-16), [17..19] indeks+data scene, [21] = pakai kunci exe.
# Data scene: [XOR kunci exe 16 byte bila [21]!=0] -> XOR tabel tetap 256 byte -> LZSS (u32 packed, u32 asli, flag 8-bit:
# 1 = literal, 0 = token 16-bit: offset 12 bit, panjang 4 bit + 2). Isi = scene .dat: kepala 33 int32, string UTF-16LE
# di-XOR (0x7087 * nomor string). Tabel tetap & kunci dasar: dari riset format SiglusSceneScriptUtility (MIT).
SIG_MUDAH = bytes.fromhex(
    "70f8a6b0a1a5284fb52f48fae1e94bdeb74f62958be00380e7cf0f6b9201ebf8"
    "a288ce630438d26d8cd28876a792718f4eb68d017988830af9e92cdb67db9114"
    "d59a4e79172308960e1d15f9a5a06f5817c8a946da22fffd871242fba9b8676c"
    "916764f9d11ee450646ff20bde40e747f103cc2aad7f3421a06426986ced69f4"
    "b523086e7d92f6eb93f07a895ef9f87aafe8a948c2ac116b2b33a7400ddc7da7"
    "5bcfc831d177528d82ac41b873a54f267c0f39da5b374adea4490b7c17a343ae"
    "77066473c043a3185a0f9f024c7e8b019f2dae725413ff96ae0b3458cfe30078"
    "bee3f561e4877cfc80afc48d463a5dd036bce5607768084fbbabe27807e873bf")
SIG_EXE_DASAR = bytes.fromhex("3659c9732eb509bae44cf26aa234ec7c")
KODE_SIGLUS = re.compile(r"\\[nrt]|＠[A-Za-z0-9]+")
RE_SIG_JP = re.compile(r"[぀-ヿ㐀-鿿！-～「」『』]")
RE_SIG_KALIMAT = re.compile(r"[。、！？!?「」『』…―ー～,]")
RE_SIG_FONT = re.compile(r"(?i)ゴシック|明朝|ＭＳ|メイリオ|游|ヒラギノ|源ノ|gothic|mincho|meiryo|arial|sans|serif")


def _xor_ulang(data, kunci, mulai=0):
    """XOR berulang yang cepat (lewat int besar)."""
    n = len(data)
    if not n:
        return b""
    k = (kunci * (n // len(kunci) + 2))[mulai % len(kunci):][:n]
    return (int.from_bytes(data, "little") ^ int.from_bytes(k, "little")).to_bytes(n, "little")


def sig_kunci_teks(teks):
    """Kunci exe dari 16 byte hex (boleh '0x12, 0x34 ...' / 32 digit) atau dari teks 暗号 (cp932, min 8 byte)."""
    t = (teks or "").strip()
    if not t:
        return None
    hx = re.findall(r"0[xX]([0-9a-fA-F]{2})", t)
    if len(hx) >= 16:
        return bytes(int(h, 16) for h in hx[:16])
    polos = re.sub(r"[\s,;]", "", t)
    if re.fullmatch(r"[0-9a-fA-F]{32}", polos):
        return bytes.fromhex(polos)
    b = t.encode("cp932", "replace")
    if len(b) < 8:
        return None
    r = bytearray(SIG_EXE_DASAR)
    for i in range(max(16, len(b))):
        r[i % 16] ^= b[i % len(b)]
    return bytes(r)


def lzss_sig_buka(src, batas=None):
    """Dekompres LZSS Siglus. batas -> hanya sampai sekian byte keluaran (untuk cek cepat)."""
    if len(src) < 8:
        raise ValueError("LZSS terlalu pendek")
    asli = _u32(src, 4)
    if asli > 0x40000000:
        raise ValueError("ukuran LZSS tidak wajar")
    tuju = asli if batas is None else min(asli, batas)
    out = bytearray()
    si, n = 8, len(src)
    while len(out) < tuju:
        if si >= n:
            raise ValueError("LZSS: data habis")
        fl = src[si]
        si += 1
        for bit in range(8):
            if len(out) >= tuju:
                break
            if fl & (1 << bit):
                if si >= n:
                    raise ValueError("LZSS: data habis")
                out.append(src[si])
                si += 1
            else:
                if si + 2 > n:
                    raise ValueError("LZSS: data habis")
                tok = src[si] | (src[si + 1] << 8)
                si += 2
                off, ln = tok >> 4, (tok & 15) + 2
                o = len(out)
                if off == 0 or off > o:
                    raise ValueError("LZSS: referensi mundur salah")
                st = o - off
                if off >= ln:
                    out += out[st:st + ln]
                else:
                    for j in range(ln):
                        out.append(out[st + j])
    return bytes(out[:tuju])


def lzss_sig_kemas(data):
    """LZSS tanpa pencarian ulang (semua literal): cepat, sah bagi mesin, ukuran +12,5%."""
    out = bytearray(8)
    for i in range(0, len(data), 8):
        blok = data[i:i + 8]
        out.append((1 << len(blok)) - 1)
        out += blok
    struct.pack_into("<II", out, 0, len(out), len(data))
    return bytes(out)


def sig_pck_kepala(path):
    with open(path, "rb") as f:
        b = f.read(92)
    if len(b) < 92 or _u32(b, 0) != 92:
        return None
    h = struct.unpack("<23i", b)
    size = os.path.getsize(path)
    if h[21] not in (0, 1) or h[14] < 0 or h[14] != h[16] or h[14] != h[18]:
        return None
    o = (h[13], h[15], h[17], h[19])
    if any(x < 92 or x > size for x in o) or list(o) != sorted(o):
        return None
    return h


def sig_pck_baca(path):
    """-> (kepala, nama_scene[], blob_mentah[], bytes_sebelum_data)"""
    h = sig_pck_kepala(path)
    if not h:
        raise ValueError("Bukan Scene.pck Siglus")
    with open(path, "rb") as f:
        raw = f.read()
    n = h[14]
    nama = []
    for i in range(n):
        o, l = struct.unpack_from("<ii", raw, h[13] + i * 8)
        nama.append(raw[h[15] + o * 2:h[15] + (o + l) * 2].decode("utf-16-le", "replace"))
    blob = []
    for i in range(n):
        o, l = struct.unpack_from("<II", raw, h[17] + i * 8)
        blob.append(raw[h[19] + o:h[19] + o + l])
    return h, nama, blob, raw[:h[19]]


def _sig_buka_blob(b, kunci):
    if kunci:
        b = _xor_ulang(b, kunci)
    return lzss_sig_buka(_xor_ulang(b, SIG_MUDAH))


def _sig_cek_utuh(b, kunci):
    """Kunci benar bila LZSS habis tepat di ujung blob dan kepala scene = 132."""
    d = _xor_ulang(b, SIG_MUDAH)
    if kunci:
        d = _xor_ulang(d, kunci)
    if _u32(d, 0) != len(d):
        return False
    try:
        return _u32(lzss_sig_buka(d, 4), 0) == 132
    except Exception:
        return False


def _sig_maju(s, st, k, E=SIG_MUDAH):
    """Urai aliran LZSS terenkripsi sejauh kunci k diketahui. st = [si, o, flag, bit, keluaran_kepala].
    Teks diketahui: kepala scene = 33 int32 (int pertama 132; semua < 16 MB -> byte ke-4 tiap int = 0).
    -> -1 selesai, -2 mustahil, 0..15 = indeks kunci yang dibutuhkan."""
    n = len(s)
    si, o, fl, bit, kep = st

    def simpan():
        st[0], st[1], st[2], st[3] = si, o, fl, bit
    while True:
        if si >= n or (bit == 8 and si >= n - 1):
            simpan()
            return -1                      # selesai (sisa <= 1 byte pengisi)
        if bit == 8:
            kk = k[si & 15]
            if kk < 0:
                simpan()
                return si & 15
            fl = s[si] ^ E[si & 255] ^ kk
            si += 1
            bit = 0
            continue
        if (fl >> bit) & 1:
            if o < 132:                     # literal di kepala: dicek bila kuncinya sudah ada, selain itu "bebas"
                kk = k[si & 15]
                v = None if kk < 0 else s[si] ^ E[si & 255] ^ kk
                if v is not None and ((o < 4 and v != (0x84 if o == 0 else 0)) or (o & 3 == 3 and v)):
                    return -2
                kep.append(v)
            si += 1
            o += 1
            bit += 1
            continue
        if si + 2 > n:
            simpan()
            return -1
        k0, k1 = k[si & 15], k[(si + 1) & 15]
        if k0 < 0 or k1 < 0:                # satu byte token diketahui: offset tetap harus 1..o
            if k0 >= 0:
                lo = (s[si] ^ E[si & 255] ^ k0) >> 4
                if lo > o or (lo == 0 and o < 16):
                    return -2
            if k1 >= 0 and ((s[si + 1] ^ E[(si + 1) & 255] ^ k1) << 4) > o:
                return -2
            simpan()
            return si & 15 if k0 < 0 else (si + 1) & 15
        tok = (s[si] ^ E[si & 255] ^ k0) | ((s[si + 1] ^ E[(si + 1) & 255] ^ k1) << 8)
        off, ln = tok >> 4, (tok & 15) + 2
        if off == 0 or off > o:
            return -2
        for t in range(ln):
            q = o + t
            if q >= 132:
                break
            v = kep[q - off]
            if v is not None and ((q < 4 and v != (0x84 if q == 0 else 0)) or (q & 3 == 3 and v)):
                return -2
            kep.append(v)
        o += ln
        si += 2
        bit += 1


def _sig_salin(st):
    return [st[0], st[1], st[2], st[3], list(st[4])]


def sig_cari_kunci(blobs, batas_simpul=60000):
    """Pulihkan kunci exe 16 byte dari Scene.pck saja (serangan teks-diketahui + penelusuran batasan LZSS).
    Diketahui: u32 pertama tiap blob = ukurannya sendiri; kepala scene hasil dekompres selalu 84 00 00 00.
    Sisa byte kunci dicari dengan mengurai aliran LZSS beberapa scene kecil sekaligus: nilai yang membuat
    referensi mundur mustahil langsung gugur; kandidat yang lolos diverifikasi pada semua scene."""
    blobs = [b for b in blobs if len(b) >= 32]
    if not blobs:
        return None
    E = SIG_MUDAH
    kunci = [-1] * 16
    for j in range(4):
        c = Counter((b[j] ^ E[j] ^ ((len(b) >> (8 * j)) & 255)) for b in blobs)
        kunci[j] = c.most_common(1)[0][0]
    kecil = sorted(blobs, key=len)[:6]
    maju = _sig_maju

    simpul = [0]

    def telusur(k, sts):
        simpul[0] += 1
        if simpul[0] > batas_simpul:
            return None
        perlu = set()
        for s, st in zip(kecil, sts):
            r = maju(s, st, k)
            if r == -2:
                return None
            if r >= 0:
                perlu.add(r)
        if not perlu:                           # semua scene kecil selesai: ukuran asli & ujung blob harus cocok
            k2 = list(k)
            for j in range(4, 8):
                if k2[j] < 0:
                    s0, st0 = kecil[0], sts[0]
                    k2[j] = kecil[0][j] ^ E[j] ^ ((st0[1] >> (8 * (j - 4))) & 255)
            for s, st in zip(kecil, sts):
                asli = sum((s[4 + j] ^ E[4 + j] ^ k2[4 + j]) << (8 * j) for j in range(4))
                if asli != st[1] or not 0 <= len(s) - st[0] <= 2:
                    return None
            return k2
        pilih, terbaik = None, None
        for j in perlu:
            lolos = []
            for v in range(256):
                k[j] = v
                if all(maju(s, _sig_salin(st), k) != -2 for s, st in zip(kecil, sts)):
                    lolos.append(v)
            k[j] = -1
            if not lolos:
                return None
            if terbaik is None or len(lolos) < len(terbaik):
                pilih, terbaik = j, lolos
        for v in terbaik:
            k2 = list(k)
            k2[pilih] = v
            r = telusur(k2, [_sig_salin(st) for st in sts])
            if r is not None:
                return r
            if simpul[0] > batas_simpul:
                return None
        return None

    def modus(p, polos):
        return Counter(b[p] ^ E[p] ^ polos for b in blobs).most_common(1)[0][0]
    # hipotesis awal aliran: byte 7 = 0 (ukuran < 16 MB), byte 9..10 = literal 84 00, byte 11..12 = literal 00 00
    # atau token "salin 0 sebelumnya" (10 00, 11 00, ...) -> tergantung kompresor pembuat game.
    k = None
    for h11 in [0x10, 0] + list(range(0x11, 0x20)):
        kk = list(kunci)
        kk[7], kk[9], kk[10], kk[11], kk[12] = modus(7, 0), modus(9, 0x84), modus(10, 0), modus(11, h11), modus(12, 0)
        simpul[0] = 0
        k = telusur(kk, [[8, 0, 0, 8, []] for _ in kecil])
        if k is not None:
            kb = bytes(max(v, 0) for v in k)
            if sum(1 for b in blobs if _sig_cek_utuh(b, kb)) * 100 >= len(blobs) * 95:
                break
            k = None
    if k is None:
        return None
    kb = bytes(max(v, 0) for v in k)
    ok = sum(1 for b in blobs if _sig_cek_utuh(b, kb))
    return kb if ok * 100 >= len(blobs) * 95 else None


def sig_kunci_game(pr, h, blobs):
    """Kunci exe: file siglus_kunci.txt di folder game -> cache _proyek -> cari otomatis. None bila tidak perlu."""
    if not h[21]:
        return None
    for p in (os.path.join(pr.root, "siglus_kunci.txt"), os.path.join(pr.kerja, "siglus_kunci.txt")):
        if os.path.isfile(p):
            k = sig_kunci_teks(open(p, encoding="utf-8", errors="replace").read())
            if k and all(_sig_cek_utuh(b, k) for b in blobs[:20] if len(b) >= 32):
                return k
    print("  Scene.pck terkunci kunci exe — mencari kunci otomatis dari isi Scene.pck ...")
    k = sig_cari_kunci(blobs)
    if not k:
        raise RuntimeError("Kunci exe Siglus tidak ditemukan otomatis. Tulis kunci (16 byte hex atau teks 暗号) "
                           "ke file siglus_kunci.txt di folder game, lalu ulangi.")
    try:
        os.makedirs(pr.kerja, exist_ok=True)
        with open(os.path.join(pr.kerja, "siglus_kunci.txt"), "w", encoding="utf-8") as f:
            f.write(k.hex())
    except OSError:
        pass
    print(f"  Kunci exe ditemukan: {k.hex()}")
    return k


def sig_dat_urai(d):
    """Scene .dat -> (kepala[33], string[], (blob_awal, blob_akhir)) atau None."""
    if len(d) < 132 or _u32(d, 0) != 132:
        return None
    h = list(struct.unpack_from("<33i", d, 0))
    io_, n, bo = h[3], h[4], h[5]
    if n < 0 or n != h[6] or io_ + n * 8 > len(d) or bo > len(d):
        return None
    st, akhir = [], 0
    for i in range(n):
        o, l = struct.unpack_from("<ii", d, io_ + i * 8)
        if o < 0 or l < 0:
            return None
        a = bo + o * 2
        if a + l * 2 > len(d):
            return None
        k = (0x7087 * i) & 0xFFFF
        w = struct.unpack_from(f"<{l}H", d, a)
        st.append("".join(map(chr, (x ^ k for x in w))) if l else "")
        akhir = max(akhir, o + l)
    return h, st, (bo, bo + akhir * 2)


def sig_dat_tulis(d, h, st_baru, rentang):
    bo, be = rentang
    blob, idx = bytearray(), []
    for i, s in enumerate(st_baru):
        u = s.encode("utf-16-le", "surrogatepass")
        k = (0x7087 * i) & 0xFFFF
        idx.append((len(blob) // 2, len(u) // 2))
        if u:
            kb = struct.pack("<H", k) * (len(u) // 2)
            u = (int.from_bytes(u, "little") ^ int.from_bytes(kb, "little")).to_bytes(len(u), "little")
        blob += u
    geser = len(blob) - (be - bo)
    out = bytearray(d[:bo]) + blob + d[be:]
    for f in range(1, 33, 2):                     # semua offset bagian setelah blob lama ikut bergeser
        if h[f] >= be:
            struct.pack_into("<i", out, f * 4, h[f] + geser)
    io_ = h[3] + geser if h[3] >= be else h[3]
    for i, (o, l) in enumerate(idx):
        struct.pack_into("<ii", out, io_ + i * 8, o, l)
    return bytes(out)


def sig_layak(s):
    """String tampilan (dialog/nama/pilihan), bukan pengenal internal (nama scene, file, font, label)."""
    t = s.strip()
    if not t or not RE_SIG_JP.search(t):
        return False
    kal = bool(RE_SIG_KALIMAT.search(t))
    if re.match(r"^[0-9０-９]{1,4}[._．＿]\S*$", t) and not re.search(r"[。、！？!?「」『』]", t):
        return False                               # nama scene tujuan lompatan ("01.プロローグ")
    if not kal:
        if "\\" in t or "/" in t or "_" in t:
            return False
        if len(t) <= 32 and RE_SIG_FONT.search(t):
            return False
        if len(t) == 1:
            return False
    return True


def sig_cek(d, isi):
    return any(f.lower() == "scene.pck" for f in isi) and any(f.lower() in ("gameexe.dat", "siglusengine.exe") or
                                                             f.lower().endswith(".exe") for f in isi)


def _sig_pck_path(pr):
    for f in os.listdir(pr.root):
        if f.lower() == "scene.pck":
            return os.path.join(pr.root, f)
    raise RuntimeError("Scene.pck tidak ditemukan")


def sig_muat(pr):
    """-> (path_pck, path_bersih, kepala, nama[], blob[], kunci, dat[] (None bila gagal))"""
    p = _sig_pck_path(pr)
    src = pr.cadangkan(p)
    h, nama, blobs, awal = sig_pck_baca(src)
    k = sig_kunci_game(pr, h, blobs)
    dats = []
    for b in blobs:
        try:
            dats.append(_sig_buka_blob(b, k))
        except Exception:
            dats.append(None)
    return p, src, h, nama, blobs, k, dats, awal


def _sig_nama_scene(nama, i):
    return (nama[i] or f"_scene{i:04d}") + ".ss"


def sig_ekstrak(pr):
    _p, _s, _h, nama, _b, _k, dats, _a = sig_muat(pr)
    entries, nama_ada, gagal = [], {}, 0
    for i, d in enumerate(dats):
        r = sig_dat_urai(d) if d else None
        if not r:
            gagal += 1
            continue
        _hh, st, _rg = r
        rel = _sig_nama_scene(nama, i)
        nm_aktif = None
        for j, s in enumerate(st):
            if not sig_layak(s):
                continue
            nxt = st[j + 1] if j + 1 < len(st) else ""
            if (len(s) <= 16 and not RE_SIG_KALIMAT.search(s) and nxt[:1] and nxt[0] in "「『（(") or (s[:1] == "【" and s[-1:] == "】"):
                isi = s.strip("【】")
                nm_aktif = isi
                if isi not in nama_ada:
                    nama_ada[isi] = entri("nama tokoh", f"nama:{isi}", isi, "nama")
                continue
            e = entri(rel, f"S{j}", s, "dialog")
            if nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    if gagal:
        print(f"  [!] {gagal} scene tidak bisa dibaca dan dilewati.")
    return entries + list(nama_ada.values())


def sig_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_SIGLUS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    p, _src, h, nama, blobs, k, dats, awal = sig_muat(pr)
    baru_blob, n = list(blobs), 0
    for i, d in enumerate(dats):
        r = sig_dat_urai(d) if d else None
        if not r:
            continue
        hh, st, rg = r
        daftar = per_file.get(_sig_nama_scene(nama, i), {})
        st2, ubah = list(st), 0
        for j, s in enumerate(st):
            if s.strip("【】") in tl_nama and sig_layak(s):
                isi = s.strip("【】")
                st2[j] = s.replace(isi, tl_nama[isi], 1)
                ubah += st2[j] != s
                continue
            e = daftar.get(f"S{j}")
            if not e:
                continue
            tl = terjemahan_valid(e, KODE_SIGLUS, lap)
            if tl is None:
                continue
            lap.dipakai += 1
            if "\r\n" in s:
                tl = tl.replace("\r\n", "\n").replace("\n", "\r\n")
            if tl != s:
                st2[j] = tl
                ubah += 1
        if not ubah:
            continue
        dat = sig_dat_tulis(d, hh, st2, rg)
        b = _xor_ulang(lzss_sig_kemas(dat), SIG_MUDAH)
        baru_blob[i] = _xor_ulang(b, k) if k else b
        n += 1
    if not n:
        return 0
    out = bytearray(awal)
    pos = 0
    for i, b in enumerate(baru_blob):
        struct.pack_into("<II", out, h[17] + i * 8, pos, len(b))
        pos += len(b)
    tmp = p + ".sementara"
    with open(tmp, "wb") as f:
        f.write(out)
        for b in baru_blob:
            f.write(b)
    os.replace(tmp, p)
    print(f"  Scene.pck: {n} scene diperbarui (asli aman di _asli/).")
    return n


# ---------------------------------------------------------- KiriKiri Z .scn (PSB, kadang dibungkus "mdf" zlib)
# Kepala PSB v3/v4: "PSB\0", u16 versi, u16 enkripsi, u32 panjang kepala, lalu offset: nama, indeks string, data string,
# offset chunk, panjang chunk, data chunk, akar. Pohon nilai dibaca utuh lalu ditulis ulang (tabel string dibangun
# ulang); tabel nama & data chunk disalin apa adanya sehingga semua indeks tetap sama.
def _psb_u(d, p, n):
    return int.from_bytes(d[p:p + n], "little")


def _psb_arr(d, p):
    cs = d[p] - 0x0C
    if not 1 <= cs <= 4:
        raise ValueError("array PSB tidak valid")
    n = _psb_u(d, p + 1, cs)
    q = p + 1 + cs
    es = d[q] - 0x0C
    q += 1
    if n < 0 or not 0 <= es <= 8 or q + n * es > len(d):
        raise ValueError("array PSB tidak valid")
    return [_psb_u(d, q + i * es, es) for i in range(n)], q + n * es


def psb_baca(d):
    """-> dict(kepala, nama_mentah, chunk_mentah, nama[], akar). Node: ('nul',) ('b',v) ('i',v) ('f',tipe,raw) ('s',str)
    ('c',idx) ('ia',[..]) ('l',[..]) ('d',[kunci],[nilai])."""
    if d[:4] != b"PSB\0":
        raise ValueError("bukan PSB")
    ver, enk, hl = struct.unpack_from("<HHI", d, 4)
    if ver < 2 or not 40 <= hl <= 64:
        raise ValueError(f"PSB versi {ver} belum didukung")
    o_nama, o_str, o_sdat, o_cof, o_clen, o_cdat, o_akar = struct.unpack_from("<7I", d, 12)
    if not (hl <= o_nama < o_akar < o_str < o_sdat <= o_cof <= len(d)):
        raise ValueError("tata letak PSB tidak biasa" + (" (terenkripsi)" if enk else ""))
    a, p1 = _psb_arr(d, o_nama)
    b, p2 = _psb_arr(d, p1)
    c, _ = _psb_arr(d, p2)
    nama = []
    for idx in c:
        bs, i, jaga = [], idx, 0
        while True:
            par = b[i]
            bs.append((i - a[par]) & 0xFF)
            if par == 0:
                break
            i = par
            jaga += 1
            if jaga > 1024:
                raise ValueError("tabel nama PSB rusak")
        nama.append(bytes(x for x in reversed(bs) if x).decode("utf-8", "replace"))
    so, _ = _psb_arr(d, o_str)
    strs = []
    for o in so:
        a0 = o_sdat + o
        e = d.find(b"\0", a0)
        strs.append(d[a0:e if e >= 0 else len(d)].decode("utf-8", "surrogateescape"))

    def nilai(p, dalam):
        if dalam > 300:
            raise ValueError("PSB terlalu dalam")
        t = d[p]
        q = p + 1
        if t == 1:
            return ("nul",)
        if t in (2, 3):
            return ("b", t == 3)
        if t == 4:
            return ("i", 0)
        if 5 <= t <= 12:
            return ("i", int.from_bytes(d[q:q + t - 4], "little", signed=True))
        if 0x0D <= t <= 0x14:
            return ("ia", _psb_arr(d, p)[0])
        if 0x15 <= t <= 0x18:
            return ("s", strs[_psb_u(d, q, t - 0x14)])
        if 0x19 <= t <= 0x1C:
            return ("c", _psb_u(d, q, t - 0x18))
        if t == 0x1D:
            return ("f", t, b"")
        if t == 0x1E:
            return ("f", t, d[q:q + 4])
        if t == 0x1F:
            return ("f", t, d[q:q + 8])
        if t == 0x20:
            offs, e = _psb_arr(d, q)
            return ("l", [nilai(e + o, dalam + 1) for o in offs])
        if t == 0x21:
            ks, q2 = _psb_arr(d, q)
            offs, e = _psb_arr(d, q2)
            return ("d", ks, [nilai(e + o, dalam + 1) for o in offs])
        raise ValueError(f"tipe PSB tidak dikenal: {t}")
    return {"kepala": d[:hl], "nama_mentah": d[o_nama:o_akar], "chunk_mentah": d[o_cof:],
            "clen": o_clen - o_cof, "cdat": o_cdat - o_cof, "nama": nama, "akar": nilai(o_akar, 0)}


def _psb_n(v):
    n = 1
    while n < 8 and v >> (8 * n):
        n += 1
    return n


def _psb_tulis_arr(o, v):
    cs = min(_psb_n(len(v)), 4)
    o += bytes([0x0C + cs]) + len(v).to_bytes(cs, "little")
    es = _psb_n(max(v)) if v else 0
    o.append(0x0C + es)
    for x in v:
        o += x.to_bytes(es, "little")


def psb_tulis(doc):
    stri = {}

    def tulis(n, o):
        t = n[0]
        if t == "nul":
            o.append(1)
        elif t == "b":
            o.append(3 if n[1] else 2)
        elif t == "i":
            v = n[1]
            if v == 0:
                o.append(4)
            else:
                k = 1
                while k < 8 and not -(1 << (8 * k - 1)) <= v < (1 << (8 * k - 1)):
                    k += 1
                o.append(4 + k)
                o += v.to_bytes(k, "little", signed=True)
        elif t == "f":
            o.append(n[1])
            o += n[2]
        elif t == "s":
            i = stri.setdefault(n[1], len(stri))
            k = min(_psb_n(i), 4)
            o.append(0x14 + k)
            o += i.to_bytes(k, "little")
        elif t == "c":
            k = min(_psb_n(n[1]), 4)
            o.append(0x18 + k)
            o += n[1].to_bytes(k, "little")
        elif t == "ia":
            _psb_tulis_arr(o, n[1])
        else:
            anak = n[1] if t == "l" else n[2]
            blobs = []
            for x in anak:
                b = bytearray()
                tulis(x, b)
                blobs.append(bytes(b))
            sudah, offs, isi, acc = {}, [], bytearray(), 0
            for b in blobs:                      # isi kembar dipakai bersama (seperti file asli)
                if b not in sudah:
                    sudah[b] = acc
                    isi += b
                    acc += len(b)
                offs.append(sudah[b])
            o.append(0x20 if t == "l" else 0x21)
            if t == "d":
                _psb_tulis_arr(o, n[1])
            _psb_tulis_arr(o, offs)
            o += isi
    ent = bytearray()
    tulis(doc["akar"], ent)
    sd, offs = bytearray(), [0] * len(stri)
    for s, i in stri.items():
        offs[i] = len(sd)
        sd += s.encode("utf-8", "surrogateescape") + b"\0"
    so = bytearray()
    _psb_tulis_arr(so, offs)
    hl = len(doc["kepala"])
    o_akar = hl + len(doc["nama_mentah"])
    o_str = o_akar + len(ent)
    o_sdat = o_str + len(so)
    o_cof = o_sdat + len(sd)
    kep = bytearray(doc["kepala"])
    struct.pack_into("<7I", kep, 12, hl, o_str, o_sdat, o_cof, o_cof + doc["clen"], o_cof + doc["cdat"], o_akar)
    return bytes(kep) + doc["nama_mentah"] + bytes(ent) + bytes(so) + bytes(sd) + doc["chunk_mentah"]


def scn_buka(raw):
    """-> (doc, pakai_mdf)"""
    if raw[:4] == b"mdf\0":
        return psb_baca(zlib.decompress(raw[8:])), True
    return psb_baca(raw), False


def scn_simpan(doc, mdf):
    d = psb_tulis(doc)
    return b"mdf\0" + struct.pack("<I", len(d)) + zlib.compress(d, 9) if mdf else d


def _psb_ambil(doc, node, kunci):
    if not node or node[0] != "d":
        return None
    try:
        i = node[1].index(doc["nama"].index(kunci))
    except ValueError:
        return None
    return node[2][i]


def _psb_pasang(doc, node, kunci, nilai):
    try:
        i = node[1].index(doc["nama"].index(kunci))
    except ValueError:
        return False
    node[2][i] = nilai
    return True


def _scn_tampil(s):
    return s.replace("\r\n", "\n").replace("\\n", "\n")


def _scn_mentah(s):
    return s.replace("\r\n", "\n").replace("\r", "").replace("\n", "\\n")


def scn_titik(doc):
    """Semua teks di .scn -> [(jenis N/M/S, id, teks_tampil, pembicara, fungsi_ganti(teks_baru))]."""
    out = []
    akar = doc["akar"]
    scenes = _psb_ambil(doc, akar, "scenes")
    if not scenes or scenes[0] != "l":
        return out
    for si, sc in enumerate(scenes[1]):
        texts = _psb_ambil(doc, sc, "texts")
        if texts and texts[0] == "l":
            for ti, t in enumerate(texts[1]):
                if t[0] != "l" or len(t[1]) < 2:
                    continue
                it = t[1]
                nm = it[0][1] if it[0][0] == "s" and it[0][1] else None
                if it[1][0] == "l":                 # bentuk baru: [nama, [varian bahasa...], suara]
                    var = it[1][1]
                    if not var or var[0][0] != "l":
                        continue
                    v0 = var[0][1]
                    tambal = len(var) >= 2 and var[-1][0] == "l"
                    if nm:
                        def g_nama(baru, it=it, var=var, tambal=tambal):
                            if tambal and var[-1][1]:
                                var[-1][1][0] = ("s", baru)
                            else:
                                it[0] = ("s", baru)
                        out.append(("N", f"N{si}-{ti}", nm, None, g_nama))
                    if len(v0) < 2 or v0[1][0] != "s" or not v0[1][1]:
                        continue

                    def g_teks(baru, v0=v0, var=var, tambal=tambal):
                        r = _scn_mentah(baru)
                        if tambal:
                            vl = var[-1][1]
                            while len(vl) < 2:
                                vl.append(("s", ""))
                            vl[1] = ("s", r)
                            return
                        v0[1] = ("s", r)
                        if len(v0) > 2 and v0[2][0] == "i":
                            v0[2] = ("i", len(re.sub(r"\[[^\]]*\]", "", r.replace("\\n", ""))))
                        for k in range(3, len(v0)):
                            if v0[k][0] == "s":
                                v0[k] = ("s", r.replace("\\n", ""))
                    out.append(("M", f"T{si}-{ti}", _scn_tampil(v0[1][1]), nm, g_teks))
                elif len(it) >= 3 and it[2][0] == "s" and it[2][1]:   # bentuk lama: [nama, nama_tampil, teks, ...]
                    if nm:
                        def g_nama2(baru, it=it):
                            if it[1][0] == "s" and it[1][1]:
                                it[1] = ("s", baru)
                            else:
                                it[0] = ("s", baru)
                        out.append(("N", f"N{si}-{ti}", it[1][1] if it[1][0] == "s" and it[1][1] else nm, None, g_nama2))

                    def g_teks2(baru, it=it):
                        it[2] = ("s", _scn_mentah(baru))
                    out.append(("M", f"T{si}-{ti}", _scn_tampil(it[2][1]), nm, g_teks2))
        sels = _psb_ambil(doc, sc, "selects")
        if sels and sels[0] == "l":
            for ki, s in enumerate(sels[1]):
                tn = _psb_ambil(doc, s, "text")
                if not tn or tn[0] != "s" or not tn[1]:
                    continue

                def g_pil(baru, s=s):
                    r = ("s", _scn_mentah(baru))
                    lang = _psb_ambil(doc, s, "language")
                    akhir = lang[1][-1] if lang and lang[0] == "l" and len(lang[1]) >= 2 else None
                    if akhir and akhir[0] == "d":
                        _psb_pasang(doc, akhir, "text", r)
                        return
                    _psb_pasang(doc, s, "text", r)
                    if lang and lang[0] == "l" and lang[1] and lang[1][0][0] == "d":
                        _psb_pasang(doc, lang[1][0], "text", r)
                out.append(("S", f"S{si}-{ki}", _scn_tampil(tn[1]), None, g_pil))
    return out


def scn_ekstrak_file(rel, raw, nama_ada):
    doc, _m = scn_buka(raw)
    hasil = []
    for j, pid, teks, pem, _g in scn_titik(doc):
        if j == "N":
            if teks not in nama_ada:
                nama_ada[teks] = entri("nama tokoh", f"nama:{teks}", teks, "nama")
            continue
        e = entri(rel, pid, teks, "dialog" if j == "M" else "pilihan")
        if pem:
            e["pembicara"] = pem
        e["grup"] = rel
        hasil.append(e)
    return hasil


def scn_inject_file(raw, daftar, tl_nama, lap, pola):
    doc, mdf = scn_buka(raw)
    ubah = 0
    for j, pid, teks, _p, ganti in scn_titik(doc):
        if j == "N":
            baru = tl_nama.get(teks)
        else:
            e = daftar.get(pid)
            baru = terjemahan_valid(e, pola, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
        if baru is not None and baru != teks:
            ganti(baru)
            ubah += 1
    return scn_simpan(doc, mdf) if ubah else None


# ---------------------------------------------------------- CatSystem2 (.int berisi .cst)
# Arsip "KIF\0": u32 jumlah; entri = nama[0x40 atau 0x20] + u32 offset + u32 ukuran. Versi terenkripsi diawali entri
# "__key__.dat": nama diacak per entri (Mersenne Twister), offset/ukuran & isi dienkripsi Blowfish (kunci dari MT).
# Kunci utama = CRC32 (MSB-first) dari password game; password ada di resource exe DATA/V_CODE2 (Blowfish).
# Skrip .cst "CatScene": [u32 packed][u32 asli] + zlib -> kepala 0x10, tabel alamat, string (01 tipe teks 00).
# Referensi format: GARbro (MIT, (c) morkt) ArcINT.cs. Kode ditulis sendiri.
KODE_CATSYS = re.compile(r"\\f[a-z]|\\[@A-Za-z]|\[[^\[\]\n]*\]")
_BF_PI = None


def _bf_pi():
    """Digit heksadesimal pi untuk tabel awal Blowfish (18 P + 4x256 S), dihitung sekali dengan rumus Machin."""
    global _BF_PI
    if _BF_PI is None:
        n = 1042 * 8
        skala = 1 << (4 * (n + 16))

        def atan_inv(x):
            jml, t, k, x2 = 0, skala // x, 1, x * x
            while t:
                jml += t // k if (k // 2) % 2 == 0 else -(t // k)
                t //= x2
                k += 2
            return jml
        pi = 4 * (4 * atan_inv(5) - atan_inv(239))
        frac = (pi - 3 * skala) >> 64
        h = f"{frac:0{n}x}"[:n]
        _BF_PI = [int(h[i * 8:i * 8 + 8], 16) for i in range(1042)]
    return _BF_PI


class Blowfish:
    def __init__(self, kunci):
        w = _bf_pi()
        self.P = list(w[:18])
        self.S = [list(w[18 + 256 * i:18 + 256 * (i + 1)]) for i in range(4)]
        j = 0
        for i in range(18):
            d = 0
            for _ in range(4):
                d = ((d << 8) | kunci[j]) & 0xFFFFFFFF
                j = (j + 1) % len(kunci)
            self.P[i] ^= d
        l = r = 0
        for i in range(0, 18, 2):
            l, r = self.enk(l, r)
            self.P[i], self.P[i + 1] = l, r
        for s in self.S:
            for i in range(0, 256, 2):
                l, r = self.enk(l, r)
                s[i], s[i + 1] = l, r

    def _f(self, x):
        S = self.S
        return ((((S[0][x >> 24] + S[1][(x >> 16) & 255]) & 0xFFFFFFFF) ^ S[2][(x >> 8) & 255]) + S[3][x & 255]) & 0xFFFFFFFF

    def enk(self, l, r):
        P, f = self.P, self._f
        for i in range(16):
            l ^= P[i]
            r ^= f(l)
            l, r = r, l
        l, r = r, l
        return l ^ P[17], r ^ P[16]

    def dek(self, l, r):
        P, f = self.P, self._f
        for i in range(17, 1, -1):
            l ^= P[i]
            r ^= f(l)
            l, r = r, l
        l, r = r, l
        return l ^ P[0], r ^ P[1]

    def blok(self, data, buka=True):
        """Blok 8 byte (2 u32 little-endian); sisa < 8 byte dibiarkan."""
        n = len(data) // 8 * 8
        w = list(struct.unpack_from(f"<{n // 4}I", data))
        fn = self.dek if buka else self.enk
        for i in range(0, len(w), 2):
            w[i], w[i + 1] = fn(w[i], w[i + 1])
        return struct.pack(f"<{n // 4}I", *w) + bytes(data[n:])


class _MT:
    """Mersenne Twister dengan pengisian benih gaya lama (LCG 69069) seperti dipakai CatSystem2."""
    def __init__(self, benih):
        self.benih(benih)

    def benih(self, s):
        mt = []
        for _ in range(624):
            atas = s & 0xFFFF0000
            s = (69069 * s + 1) & 0xFFFFFFFF
            mt.append(atas | ((s & 0xFFFF0000) >> 16))
            s = (69069 * s + 1) & 0xFFFFFFFF
        self.mt, self.i = mt, 624

    def acak(self):
        mt = self.mt
        if self.i >= 624:
            for k in range(624):
                y = (mt[k] & 0x80000000) | (mt[(k + 1) % 624] & 0x7FFFFFFF)
                mt[k] = mt[(k + 397) % 624] ^ (y >> 1) ^ (0x9908B0DF if y & 1 else 0)
            self.i = 0
        y = mt[self.i]
        self.i += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9D2C5680
        y ^= (y << 15) & 0xEFC60000
        y ^= y >> 18
        return y & 0xFFFFFFFF


_CRC_MSB = None


def cs2_kunci_password(pw):
    global _CRC_MSB
    if _CRC_MSB is None:
        _CRC_MSB = []
        for i in range(256):
            c = i << 24
            for _ in range(8):
                c = ((c << 1) ^ 0x04C11DB7) if c & 0x80000000 else (c << 1)
            _CRC_MSB.append(c & 0xFFFFFFFF)
    k = 0xFFFFFFFF
    for c in pw.encode("cp932", "replace"):
        k = (~_CRC_MSB[(k >> 24) ^ c] ^ (k << 8)) & 0xFFFFFFFF
    return k


def pe_resource(path, tipe, nama):
    """Ambil resource bernama (tipe & nama berupa teks) dari file .exe Windows, atau None."""
    try:
        d = _baca(path, "rb")
        pe = _u32(d, 0x3C)
        if d[pe:pe + 4] != b"PE\0\0":
            return None
        nsek = struct.unpack_from("<H", d, pe + 6)[0]
        opt = struct.unpack_from("<H", d, pe + 20)[0]
        mag = struct.unpack_from("<H", d, pe + 24)[0]
        dd = pe + 24 + (96 if mag == 0x10B else 112)
        rva_res = _u32(d, dd + 2 * 8)
        sek = pe + 24 + opt
        peta = []
        for i in range(nsek):
            s = sek + i * 40
            vs, va, rs, rp = struct.unpack_from("<IIII", d, s + 8)
            peta.append((va, max(vs, rs), rp))

        def fo(rva):
            for va, sz, rp in peta:
                if va <= rva < va + sz:
                    return rva - va + rp
            return None
        akar = fo(rva_res)
        if akar is None:
            return None

        def entri_dir(off):
            nn, ni = struct.unpack_from("<HH", d, off + 12)
            for k in range(nn + ni):
                a, b = struct.unpack_from("<II", d, off + 16 + k * 8)
                if a & 0x80000000:
                    p = akar + (a & 0x7FFFFFFF)
                    ln = struct.unpack_from("<H", d, p)[0]
                    nm = d[p + 2:p + 2 + ln * 2].decode("utf-16-le", "replace")
                else:
                    nm = a
                yield nm, b

        def cari(off, kunci):
            for nm, b in entri_dir(off):
                if kunci is None or (isinstance(nm, str) and isinstance(kunci, str) and nm.upper() == kunci.upper()) \
                        or (isinstance(kunci, int) and nm == kunci):
                    return b
            return None
        b = cari(akar, tipe)
        if b is None or not b & 0x80000000:
            return None
        b = cari(akar + (b & 0x7FFFFFFF), nama)
        if b is None or not b & 0x80000000:
            return None
        b = cari(akar + (b & 0x7FFFFFFF), None)          # bahasa pertama
        if b is None or b & 0x80000000:
            return None
        rva, sz = struct.unpack_from("<II", d, akar + b)
        p = fo(rva)
        return d[p:p + sz] if p is not None else None
    except Exception:
        return None


def cs2_password_exe(path):
    kode = pe_resource(path, "DATA", "V_CODE2")
    if not kode or len(kode) < 8:
        return None
    kunci = pe_resource(path, "KEY", "KEY_CODE")
    kunci = bytes(b ^ 0xCD for b in kunci) if kunci else b"windmill"
    t = Blowfish(kunci).blok(kode)
    return t.split(b"\0")[0].decode("cp932", "replace")


_CS2_ABJAD = "zyxwvutsrqponmlkjihgfedcbaZYXWVUTSRQPONMLKJIHGFEDCBA"


def _cs2_nama(buf, kunci):
    k = ((kunci >> 24) + (kunci >> 16) + (kunci >> 8) + kunci) & 0xFF
    out = bytearray()
    for c in buf:
        if c == 0:
            break
        j = _CS2_ABJAD.find(chr(c))
        if j != -1:
            j -= k % 0x34
            if j < 0:
                j += 0x34
            c = ord(_CS2_ABJAD[0x33 - j])
        out.append(c)
        k += 1
    return out.decode("cp932", "replace")


def cs2_int_indeks(path, kunci_utama=None):
    """-> (bf atau None, [(nama, offset, ukuran, posisi_entri, nomor)]) ; ValueError bila tak terbaca / butuh kunci."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        kep = f.read(8)
        if kep[:4] != b"KIF\0":
            raise ValueError("bukan arsip KIF")
        n = _u32(kep, 4)
        if not 0 < n <= 500000:
            raise ValueError("jumlah entri KIF tidak wajar")
        if f.read(12) == b"__key__.dat\0":
            if kunci_utama is None:
                raise ValueError("terenkripsi")
            f.seek(8)
            idx = f.read(n * 0x48)
            mt = _MT(_u32(idx, 0x44))
            bf = Blowfish(struct.pack("<I", mt.acak()))
            out = []
            for i in range(1, n):
                p = i * 0x48
                o, s = struct.unpack_from("<II", idx, p + 0x40)
                o, s = bf.dek((o + i) & 0xFFFFFFFF, s)
                mt.benih((kunci_utama + i) & 0xFFFFFFFF)
                nm = _cs2_nama(idx[p:p + 0x40], mt.acak())
                if o + s > size or not nm or any(ord(c) < 0x20 for c in nm):
                    raise ValueError("kunci salah")
                out.append((nm, o, s, 8 + p, i))
            return bf, out
        for nl in (0x40, 0x20):
            f.seek(8)
            es = nl + 8
            idx = f.read(n * es)
            awal = 8 + n * es
            out, ok = [], True
            for i in range(n):
                nm = idx[i * es:i * es + nl].split(b"\0")[0]
                o, s = struct.unpack_from("<II", idx, i * es + nl) if len(idx) >= (i + 1) * es else (0, 0)
                if not nm or any(b < 0x20 for b in nm) or o < awal or o + s > size:
                    ok = False
                    break
                out.append((nm.decode("cp932", "replace"), o, s, 8 + i * es + nl - nl, i))
            if ok:
                return None, [(a, b, c, p + nl, i) for a, b, c, p, i in out]
        raise ValueError("indeks KIF tidak terbaca")


def cst_urai(raw):
    """-> (inner, terkompres?, [(nomor, tipe, teks_bytes, alamat, panjang_tempat)], off_alamat, off_string)"""
    if raw[:8] != b"CatScene":
        raise ValueError("bukan CatScene")
    kom, asli = _u32(raw, 8), _u32(raw, 12)
    inner = zlib.decompress(raw[16:]) if kom else raw[16:]
    oa, os_ = 0x10 + _u32(inner, 8), 0x10 + _u32(inner, 12)
    if not 0x10 <= oa <= os_ <= len(inner):
        raise ValueError("kepala CatScene tidak valid")
    st = []
    for i in range((os_ - oa) // 4):
        a = _u32(inner, oa + i * 4) + os_
        if a + 2 > len(inner) or inner[a] != 1:
            raise ValueError("penanda string tidak valid")
        e = inner.find(b"\0", a + 2)
        if e < 0:
            raise ValueError("string tak berujung")
        st.append((i, inner[a + 1], inner[a + 2:e], a, e - a + 1))
    return inner, bool(kom), st, oa, os_


RE_CS2_PERINTAH = re.compile(r"^(\d+\s+\w+\s+)(.+)$")


def cst_titik(st):
    """-> [(nomor, jenis N/M/P, teks_tampil)]"""
    out = []
    for i, t, b, _a, _l in st:
        s = b.decode("cp932", "replace")
        if t == 0x20 and s:
            out.append((i, "M", s.replace("\\n", "\n")))
        elif t == 0x21 and s:
            out.append((i, "N", s))
        elif t == 0x30:
            m = RE_CS2_PERINTAH.match(s)
            if m and JP.search(m.group(2)):
                out.append((i, "P", m.group(2)))
    return out


def cst_tulis(raw, ganti):
    """ganti {nomor: teks_baru_tampil}"""
    inner, kom, st, oa, os_ = cst_urai(raw)
    buf, ekor = bytearray(inner), bytearray()
    for i, t, b, a, ln in st:
        if i not in ganti:
            continue
        s = ganti[i]
        if t == 0x20:
            s = s.replace("\r\n", "\n").replace("\n", "\\n")
        elif t == 0x21:
            s = s.replace("\n", " ")
        else:
            m = RE_CS2_PERINTAH.match(b.decode("cp932", "replace"))
            s = m.group(1) + s.replace("\n", " ")
        data = bytes([1, t]) + teks_sjis_aman(s).encode("cp932", "replace") + b"\0"
        if len(data) <= ln:
            buf[a:a + len(data)] = data
        else:
            struct.pack_into("<I", buf, oa + i * 4, len(buf) + len(ekor) - os_)
            ekor += data
    inner = bytes(buf + ekor)
    inner = struct.pack("<I", len(inner) - 0x10) + inner[4:]
    if kom:
        z = zlib.compress(inner, 6)
        return b"CatScene" + struct.pack("<II", len(z), len(inner)) + z
    return b"CatScene" + struct.pack("<II", 0, len(inner)) + inner


def cs2_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".int"):
            try:
                with open(os.path.join(d, f), "rb") as h:
                    if h.read(4) == b"KIF\0" and f.lower().startswith(("scene", "script")):
                        return True
            except OSError:
                pass
    return False


def cs2_kunci_game(pr):
    """Password: cs2_password.txt di folder game -> resource exe. -> (kunci_utama, password) atau (None, None)."""
    for p in (os.path.join(pr.root, "cs2_password.txt"), os.path.join(pr.kerja, "cs2_password.txt")):
        if os.path.isfile(p):
            pw = _baca(p, encoding="utf-8", errors="replace").strip()
            if pw:
                return cs2_kunci_password(pw), pw
    for f in sorted(os.listdir(pr.root)):
        if f.lower().endswith(".exe"):
            pw = cs2_password_exe(os.path.join(pr.root, f))
            if pw:
                return cs2_kunci_password(pw), pw
    return None, None


def cs2_sumber(pr):
    """-> [(rel, nama_arsip, path_bersih, nama_entri, raw_cst, bf)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out, kunci = [], "?"
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".int") or os.path.abspath(p) in dibuat:
            continue
        try:
            with open(p, "rb") as h:
                if h.read(4) != b"KIF\0":
                    continue
            src = pr.cadangkan(p)
            try:
                bf, ent = cs2_int_indeks(src)
            except ValueError as e:
                if str(e) != "terenkripsi":
                    raise
                if kunci == "?":
                    kunci, _pw = cs2_kunci_game(pr)
                if kunci is None:
                    raise RuntimeError("arsip terenkripsi; password tidak ditemukan di exe. Tulis password game ke "
                                       "cs2_password.txt di folder game.")
                bf, ent = cs2_int_indeks(src, kunci)
            if not any(n.lower().endswith(".cst") for n, *_ in ent):
                continue
            with open(src, "rb") as h:
                for nm, o, s, _ip, _i in ent:
                    if nm.lower().endswith(".cst"):
                        h.seek(o)
                        raw = h.read(s)
                        out.append((f"{f}/{nm}", f, src, nm, bf.blok(raw) if bf else raw, bf))
        except Exception as e:
            print(f"[SKIP] {f}: {e.__class__.__name__}: {str(e)[:120]}")
    return out


def cs2_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _a, _s, _n, raw, _bf in cs2_sumber(pr):
        try:
            _in, _k, st, _oa, _os = cst_urai(raw)
        except Exception as e:
            print(f"[SKIP] {rel}: {e}")
            continue
        nm_aktif = None
        for i, j, teks in cst_titik(st):
            if j == "N":
                nm_aktif = teks
                if teks not in nama_ada:
                    nama_ada[teks] = entri("nama tokoh", f"nama:{teks}", teks, "nama")
                continue
            e = entri(rel, f"S{i}", teks, "dialog" if j == "M" else "pilihan")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def cs2_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_CATSYS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, arc, src, nm, raw, bf in cs2_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        try:
            _in, _k, st, _oa, _os = cst_urai(raw)
        except Exception:
            continue
        ganti = {}
        for i, j, teks in cst_titik(st):
            if j == "N":
                baru = tl_nama.get(teks)
            else:
                e = daftar.get(f"S{i}")
                baru = terjemahan_valid(e, KODE_CATSYS, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is not None and baru != teks:
                ganti[i] = baru
        if ganti:
            per_arc.setdefault((arc, src), {})[nm] = (cst_tulis(raw, ganti), bf)
    for (arc, src), gt in per_arc.items():
        bf = next(iter(gt.values()))[1]
        _b, ent = cs2_int_indeks(src, cs2_kunci_game(pr)[0] if bf else None)
        tmp = os.path.join(pr.root, arc) + ".sementara"
        shutil.copyfile(src, tmp)
        with open(tmp, "r+b") as o:
            o.seek(0, 2)
            for nama, _off, _sz, ip, i in ent:
                if nama not in gt:
                    continue
                data = gt[nama][0]
                pos = o.tell()
                o.write(bf.blok(data, buka=False) if bf else data)
                if bf:
                    eo, es = bf.enk(pos, len(data))
                    isi = struct.pack("<II", (eo - i) & 0xFFFFFFFF, es)
                else:
                    isi = struct.pack("<II", pos, len(data))
                o.seek(ip + 0x40 if bf else ip)
                o.write(isi)
                o.seek(0, 2)
        os.replace(tmp, os.path.join(pr.root, arc))
        print(f"  {arc}: {len(gt)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(g) for g in per_arc.values())


# ---------------------------------------------------------- Yu-Ris (.ypf berisi ysbin/*.ybn)
# Arsip "YPF\0": u32 versi, u32 jumlah, u32 panjang indeks. Entri: u32 hash nama, u8 panjang nama (dibalik + ditukar
# lewat tabel), nama (di-XOR), u8 jenis, u8 dikompres(zlib), u32 ukuran asli, u32 ukuran simpan, offset (u32/u64),
# [u32 checksum data]. Tabel penukar & lebar ekor entri dicoba otomatis sampai seluruh indeks masuk akal.
# Skrip "YSTB": kepala 0x20 + 4 bagian (perintah, argumen 12 byte, ekspresi, baris) yang di-XOR kunci 4 byte;
# kunci = 4 byte offset argumen pertama (selalu 0). Teks = argumen berisi teks mentah (perintah WORD) dan literal
# string ekspresi (op 'M' "..."). Referensi format: GARbro (MIT) ArcYPF.cs. Kode ditulis sendiri.
KODE_YURIS = re.compile(r"\\[nrt]|＠[A-Za-z0-9]+")
_YPF_TUKAR = [
    [3, 72, 6, 53, 12, 16, 17, 25, 28, 30, 9, 11, 13, 19, 21, 27, 32, 35, 38, 41, 44, 47, 46, 50],
    [12, 16, 17, 25, 28, 30, 9, 11, 13, 19, 21, 27, 32, 35, 38, 41, 44, 47, 46, 50],
    [9, 11, 13, 19, 21, 27, 32, 35, 38, 41, 44, 47, 46, 50],
    [3, 10, 6, 53, 9, 11, 12, 16, 13, 19, 17, 24, 20, 46, 21, 27, 28, 30, 32, 35, 38, 41, 44, 47],
]


def _ypf_tabel(pasangan):
    t = list(range(256))
    for i in range(0, len(pasangan), 2):
        a, b = pasangan[i], pasangan[i + 1]
        t[a], t[b] = b, a
    return t


def _murmur2(d):
    m, h, n = 0x5BD1E995, len(d) & 0xFFFFFFFF, len(d)
    i = 0
    while n - i >= 4:
        k = int.from_bytes(d[i:i + 4], "little")
        k = (k * m) & 0xFFFFFFFF
        k ^= k >> 24
        k = (k * m) & 0xFFFFFFFF
        h = ((h * m) & 0xFFFFFFFF) ^ k
        i += 4
    r = n - i
    if r == 3:
        h ^= d[i + 2] << 16
    if r >= 2:
        h ^= d[i + 1] << 8
    if r >= 1:
        h ^= d[i]
        h = (h * m) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * m) & 0xFFFFFFFF
    h ^= h >> 15
    return h


def _ypf_cek_fungsi(data, nilai):
    """Fungsi checksum yang dipakai arsip ini (dicocokkan dengan nilai tersimpan)."""
    for fn in (lambda b: zlib.adler32(b) & 0xFFFFFFFF, _murmur2, lambda b: zlib.crc32(b) & 0xFFFFFFFF):
        if fn(data) == nilai:
            return fn
    return None


def ypf_indeks(path):
    """-> [(nama, offset, ukuran_simpan, ukuran_asli, dikompres, posisi_ekor, lebar_offset, ada_hash)]"""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        kep = f.read(32)
        if kep[:4] != b"YPF\0":
            raise ValueError("bukan YPF")
        ver, n, ilen = struct.unpack_from("<III", kep, 4)
        idx = f.read(min(ilen, size - 32))
    if not 0 < n <= 500000:
        raise ValueError("jumlah entri YPF tidak wajar")
    for tukar in _YPF_TUKAR:
        tb = _ypf_tabel(tukar)
        for ekor in (18, 22, 14, 26):
            out, p, ok, kunci = [], 0, True, None
            for _ in range(n):
                if p + 5 > len(idx):
                    ok = False
                    break
                ln = tb[idx[p + 4] ^ 0xFF]
                q = p + 5 + ln
                if ln < 4 or q + ekor > len(idx):
                    ok = False
                    break
                raw = idx[p + 5:q]
                if kunci is None:
                    kunci = raw[-4] ^ 0x2E                  # nama diakhiri ".ext"
                nm = bytes(b ^ kunci for b in raw)
                if b"\0" in nm or any(b < 0x20 for b in nm):
                    ok = False
                    break
                pk = idx[q + 1]
                usz, psz = struct.unpack_from("<II", idx, q + 2)
                lw = 8 if ekor >= 22 else 4
                off = int.from_bytes(idx[q + 10:q + 10 + lw], "little")
                if pk > 1 or off + psz > size or off < 32:
                    ok = False
                    break
                out.append((nm.decode("cp932", "replace").replace("\\", "/"), off, psz, usz, bool(pk), 32 + q, lw, ekor >= 18))
                p = q + ekor
            if ok and out:
                return out
    raise ValueError("indeks YPF tidak terbaca")


def ystb_urai(d):
    """-> dict bagian (sudah di-XOR balik) atau ValueError."""
    if d[:4] != b"YSTB" or len(d) < 32:
        raise ValueError("bukan YSTB")
    cc, cs, a, es, ls = struct.unpack_from("<5I", d, 8)
    if cs != cc * 4 or a % 12 or a < 12 or 32 + cs + a + es + ls > len(d):
        raise ValueError("kepala YSTB versi ini belum didukung")
    kunci = d[32 + cs + 8:32 + cs + 12]

    def x(b):
        k = (kunci * (len(b) // 4 + 1))[:len(b)]
        return (int.from_bytes(b, "little") ^ int.from_bytes(k, "little")).to_bytes(len(b), "little") if b else b
    p = 32
    sek = []
    for n in (cs, a, es, ls):
        sek.append(x(d[p:p + n]))
        p += n
    return {"kepala": d[:32], "kunci": kunci, "cmd": sek[0], "arg": sek[1], "ex": sek[2], "ln": sek[3],
            "ekor": d[p:], "cc": cc, "x": x}


def _yu_ekspresi(ex, o, e):
    """Pecah [op u8][u16 panjang][isi] tepat menutupi o..e, atau None."""
    out, p = [], o
    while p < e:
        if p + 3 > e:
            return None
        ln = struct.unpack_from("<H", ex, p + 1)[0]
        if p + 3 + ln > e:
            return None
        out.append((p, ex[p], ln))
        p += 3 + ln
    return out


RE_YU_JALUR = re.compile(r"\.[A-Za-z0-9]{2,4}$|[\\/]")


def ystb_titik(s):
    """-> [(pos, panjang_lama, isi_bytes, mentah?)]  mentah = teks WORD; selain itu literal "..." ekspresi."""
    ex, out, ai = s["ex"], {}, 0
    narg = len(s["arg"]) // 12
    for i in range(s["cc"]):
        ac = s["cmd"][i * 4 + 1]
        for _ in range(ac):
            if ai >= narg:
                break
            esz, eoff = struct.unpack_from("<II", s["arg"], ai * 12 + 4)
            ai += 1
            o, e = eoff, eoff + esz
            if not esz or e > len(ex):
                continue
            pot = _yu_ekspresi(ex, o, e)
            if pot is None:
                if any(b >= 0x80 for b in ex[o:e]):
                    out[o] = (o, e - o, ex[o:e], True)
                continue
            for p, op, ln in pot:
                isi = ex[p + 3:p + 3 + ln]
                if op == 0x4D and ln >= 2 and isi[:1] == b'"' and isi[-1:] == b'"' and any(b >= 0x80 for b in isi):
                    t = isi[1:-1]
                    if not RE_YU_JALUR.search(t.decode("cp932", "replace")):
                        out[p] = (p, 3 + ln, t, False)
    return [out[k] for k in sorted(out)]


def ystb_tulis(s, ganti):
    """ganti {pos: teks_baru}"""
    ex = s["ex"]
    rep = []
    for p, lama, isi, mentah in ystb_titik(s):
        if p not in ganti:
            continue
        b = teks_sjis_aman(ganti[p].replace("\0", "")).encode("cp932", "replace")
        if mentah:
            nb = b
        else:
            b = b'"' + b.replace(b'"', "”".encode("cp932")) + b'"'
            if len(b) > 0xFFFF:
                continue
            nb = b"M" + struct.pack("<H", len(b)) + b
        rep.append((p, lama, nb))
    if not rep:
        return None
    out, cur = bytearray(), 0
    for p, lama, nb in rep:
        out += ex[cur:p] + nb
        cur = p + lama
    out += ex[cur:]
    arg = bytearray(s["arg"])
    for ai in range(len(arg) // 12):
        esz, eoff = struct.unpack_from("<II", arg, ai * 12 + 4)
        sebelum = sum(len(nb) - lama for p, lama, nb in rep if p + lama <= eoff)
        dalam = sum(len(nb) - lama for p, lama, nb in rep if p >= eoff and p + lama <= eoff + esz)
        struct.pack_into("<II", arg, ai * 12 + 4, esz + dalam, eoff + sebelum)
    kep = bytearray(s["kepala"])
    struct.pack_into("<I", kep, 20, len(out))
    x = s["x"]
    return bytes(kep) + x(s["cmd"]) + x(bytes(arg)) + x(bytes(out)) + x(s["ln"]) + s["ekor"]


def _yu_berkas_ypf(root):
    out = []
    for r, ds, fs in os.walk(root):
        if r[len(root):].count(os.sep) >= 2:
            ds[:] = []
        ds[:] = [x for x in ds if not x.startswith("_")]
        for f in fs:
            if f.lower().endswith(".ypf"):
                out.append(os.path.join(r, f))
    return sorted(out)


def yu_cek(d, isi):
    for p in _yu_berkas_ypf(d):
        try:
            if any(e[0].lower().endswith(".ybn") for e in ypf_indeks(p)):
                return True
        except Exception:
            pass
    return False


def yu_sumber(pr):
    """-> [(rel, path_arsip_game, path_bersih, nama, data_ybn)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for p in _yu_berkas_ypf(pr.root):
        if os.path.abspath(p) in dibuat:
            continue
        rel_arc = os.path.relpath(p, pr.root).replace("\\", "/")
        try:
            ent = ypf_indeks(p)
            if not any(e[0].lower().endswith(".ybn") for e in ent):
                continue
            src = pr.cadangkan(p)
            with open(src, "rb") as h:
                for nm, off, psz, usz, pk, _q, _lw, _hs in ypf_indeks(src):
                    if not nm.lower().endswith(".ybn"):
                        continue
                    h.seek(off)
                    d = h.read(psz)
                    if pk:
                        d = zlib.decompress(d)
                    if d[:4] == b"YSTB":
                        out.append((f"{rel_arc}/{nm}", p, src, nm, d))
        except Exception as e:
            print(f"[SKIP] {rel_arc}: {e.__class__.__name__}: {str(e)[:100]}")
    return out


def yu_ekstrak(pr):
    entries, gagal = [], 0
    for rel, _p, _s, _n, d in yu_sumber(pr):
        try:
            s = ystb_urai(d)
        except ValueError:
            gagal += 1
            continue
        for p, _l, isi, mentah in ystb_titik(s):
            t = isi.decode("cp932", "replace")
            if not t.strip():
                continue
            e = entri(rel, f"Y{p}", t, "dialog" if mentah else "lainnya")
            m = re.match(r"^【([^】]{1,16})】", t)
            if m:
                e["pembicara"] = m.group(1)
            e["grup"] = rel
            entries.append(e)
    if gagal:
        print(f"  [!] {gagal} skrip .ybn versi lama belum didukung dan dilewati.")
    return entries


def yu_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, p, src, nm, d in yu_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        try:
            s = ystb_urai(d)
        except ValueError:
            continue
        ganti = {}
        for pos, _l, isi, _m in ystb_titik(s):
            e = daftar.get(f"Y{pos}")
            tl = terjemahan_valid(e, KODE_YURIS, lap) if e else None
            if tl is not None:
                lap.dipakai += 1
                if tl != isi.decode("cp932", "replace"):
                    ganti[pos] = tl
        baru = ystb_tulis(s, ganti) if ganti else None
        if baru:
            per_arc.setdefault((p, src), {})[nm] = baru
    for (p, src), gt in per_arc.items():
        tmp = p + ".sementara"
        shutil.copyfile(src, tmp)
        with open(tmp, "r+b") as o:
            for nm, off, psz, usz, pk, q, lw, hs in ypf_indeks(src):
                if nm not in gt:
                    continue
                data = gt[nm]
                simpan = zlib.compress(data, 9) if pk else data
                fn = None
                if hs:
                    o.seek(off)
                    lama = o.read(psz)
                    o.seek(q + 10 + lw)
                    fn = _ypf_cek_fungsi(lama, struct.unpack("<I", o.read(4))[0])
                o.seek(0, 2)
                pos = o.tell()
                o.write(simpan)
                o.seek(q + 2)
                o.write(struct.pack("<II", len(data), len(simpan)) + pos.to_bytes(lw, "little"))
                if fn:
                    o.write(struct.pack("<I", fn(simpan)))
        os.replace(tmp, p)
        print(f"  {os.path.relpath(p, pr.root)}: {len(gt)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(g) for g in per_arc.values())


# ---------------------------------------------------------- FVP / Favorite (.hcb)
# Skrip .hcb lepas di folder game: u32 panjang_kode, instruksi sampai panjang_kode, u32 alamat skrip utama, lalu data
# tambahan (judul, daftar syscall). Teks = operand pushstring (0x0E: u8 panjang termasuk NUL). Alamat call/jmp/jmpcond
# (0x02/0x06/0x07) mutlak dan dihitung ulang; begitu pula pushint (0x0A) tepat sebelum syscall ThreadStart.
KODE_FVP = re.compile(r"\\[nrt]|%[A-Za-z]")
_FVP_OPS = {0x00: "", 0x01: "BB", 0x02: "D", 0x03: "W", 0x04: "", 0x05: "", 0x06: "D", 0x07: "D", 0x08: "", 0x09: "",
            0x0A: "D", 0x0B: "W", 0x0C: "B", 0x0D: "D", 0x0E: "S", 0x0F: "W", 0x10: "B", 0x11: "W", 0x12: "B",
            0x13: "", 0x14: "", 0x15: "W", 0x16: "B", 0x17: "W", 0x18: "B"}
for _k in list(range(0x19, 0x28)) + [0x33, 0x3F, 0x40, 0xB3, 0xB8, 0xD8, 0xF0, 0x52, 0x9E]:
    _FVP_OPS[_k] = ""
RE_FVP_ID = re.compile(r"^[\x20-\x7e]*$")


def hcb_urai(b):
    """-> (instruksi [(pos, op, akhir, (awal_str, panjang)|None)], panjang_kode, id_ThreadStart)"""
    sl = _u32(b, 0)
    if sl < 5 or sl + 4 > len(b):
        raise ValueError("bukan skrip HCB")
    ins, p = [], 4
    while p < sl:
        op = b[p]
        sig = _FVP_OPS.get(op)
        if sig is None:
            raise ValueError(f"opcode HCB tidak dikenal 0x{op:02x} di 0x{p:x}")
        q, st = p + 1, None
        for c in sig:
            if c == "B":
                q += 1
            elif c == "W":
                q += 2
            elif c == "D":
                q += 4
            else:
                ln = b[q]
                if ln < 1 or q + 1 + ln > len(b) or b[q + ln] != 0:
                    raise ValueError(f"string HCB rusak di 0x{p:x}")
                st = (q + 1, ln - 1)
                q += 1 + ln
        if q > sl:
            raise ValueError("instruksi melewati batas kode")
        ins.append((p, op, q, st))
        p = q
    ts = -1
    try:
        off = sl + 10
        off += 1 + b[off]
        n = b[off] | (b[off + 1] << 8)
        off += 2
        for i in range(n):
            ln = b[off + 1]
            if b[off + 2:off + 1 + ln] == b"ThreadStart":
                ts = i
            off += 2 + ln
    except IndexError:
        pass
    return ins, sl, ts


def _fvp_teks(raw):
    s = raw.decode("cp932", "replace")
    if not s.strip() or RE_FVP_ID.match(s) and not (" " in s.strip() and re.search(r"[A-Za-z]{2}", s)):
        return None                                # pengenal ASCII (nama file, label) dilewati
    return s


def hcb_tulis(b, ganti):
    """ganti {nomor_instruksi: teks_baru}"""
    ins, sl, ts = hcb_urai(b)
    kode, peta, perbaiki = bytearray(), {}, []
    for i, (p, op, q, st) in enumerate(ins):
        peta[p] = 4 + len(kode)
        if i in ganti:
            nb = teks_sjis_aman(ganti[i].replace("\r\n", "\n")).encode("cp932", "replace")[:253]
            kode += bytes([op, len(nb) + 1]) + nb + b"\0"
            continue
        if op in (0x02, 0x06, 0x07):
            perbaiki.append(4 + len(kode) + 1)
        if op == 0x03 and i and ts >= 0 and (b[p + 1] | (b[p + 2] << 8)) == ts and ins[i - 1][1] == 0x0A:
            perbaiki.append(peta[ins[i - 1][0]] + 1)
        kode += b[p:q]
    baru_sl = 4 + len(kode)
    peta[sl] = baru_sl
    out = bytearray(struct.pack("<I", baru_sl)) + kode + b[sl:]
    for pos in perbaiki:
        lama = _u32(out, pos)
        if lama not in peta:
            raise ValueError(f"alamat 0x{lama:x} tidak menuju awal instruksi")
        struct.pack_into("<I", out, pos, peta[lama])
    utama = _u32(out, baru_sl)
    if utama in peta:
        struct.pack_into("<I", out, baru_sl, peta[utama])
    return bytes(out)


def fvp_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".hcb"):
            try:
                hcb_urai(_baca(os.path.join(d, f), "rb"))
                return True
            except Exception:
                pass
    return False


def fvp_sumber(pr):
    out = []
    for f in sorted(os.listdir(pr.root)):
        if f.lower().endswith(".hcb") and os.path.isfile(os.path.join(pr.root, f)):
            out.append((f, _baca(pr.cadangkan(os.path.join(pr.root, f)), "rb")))
    return out


def fvp_ekstrak(pr):
    entries = []
    for rel, b in fvp_sumber(pr):
        ins, _sl, _ts = hcb_urai(b)
        nm_aktif = None
        for i, (p, op, q, st) in enumerate(ins):
            if not st:
                continue
            s = _fvp_teks(b[st[0]:st[0] + st[1]])
            if s is None:
                continue
            # nama tokoh: string pendek tanpa tanda baca yang langsung disusul kalimat
            if len(s) <= 12 and not re.search(r"[。、！？「」…]", s):
                nxt = next((ins[k][3] for k in range(i + 1, min(i + 4, len(ins))) if ins[k][3]), None)
                if nxt and b[nxt[0]:nxt[0] + 2].decode("cp932", "ignore")[:1] in "「『（":
                    nm_aktif = s
            e = entri(rel, f"S{i}", s.replace("\r\n", "\n"), "dialog")
            if nm_aktif and nm_aktif != s:
                e["pembicara"] = nm_aktif
                nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries


def fvp_inject(pr, entries, lap):
    per_file, n = {}, 0
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    for rel, b in fvp_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        ins, _sl, _ts = hcb_urai(b)
        ganti = {}
        for i, (p, op, q, st) in enumerate(ins):
            e = daftar.get(f"S{i}") if st else None
            tl = terjemahan_valid(e, KODE_FVP, lap) if e else None
            if tl is not None:
                lap.dipakai += 1
                if tl != e["original"]:
                    ganti[i] = tl
        if ganti:
            tulis_atomik(os.path.join(pr.root, rel), hcb_tulis(b, ganti))
            n += 1
            print(f"  {rel}: {len(ganti)} teks diganti, alamat lompatan dihitung ulang.")
    return n


# ---------------------------------------------------------- Circus / Adv32 (.mes lepas atau di dalam .pck)
# .mes: u32 N, N x u32 offset (relatif ke 4+4N) yang menunjuk awal tiap pesan/nama/suara, lalu kode.
# Op 0x4B = nama tokoh, 0x4C = pesan, disusul teks NUL; tiap byte = byte Shift-JIS - 0x20. Lompatan memakai label nama,
# jadi saat teks berubah panjang cukup tabel offset di kepala yang digeser. Huruf latin disimpan sebagai huruf lebar
# (font game tidak punya huruf latin biasa): diubah ke ASCII saat ekstrak dan dikembalikan ke huruf lebar saat inject.
# .pck: u32 jumlah, (offset,ukuran) x jumlah, lalu entri 0x40 = nama[0x38] + offset + ukuran.
KODE_CIRCUS = re.compile(r"\\[A-Za-z]")


def mes_urai(d):
    """-> (n, base, offs[], segmen [(pos_op, awal, akhir, op)]) ; ValueError bila bukan .mes"""
    if len(d) < 12:
        raise ValueError("bukan .mes")
    n = _u32(d, 0)
    base = 4 + 4 * n
    if not 1 <= n <= 1000000 or base >= len(d):
        raise ValueError("bukan .mes")
    offs = list(struct.unpack_from(f"<{n}I", d, 4))
    if any(b < a for a, b in zip(offs, offs[1:])) or base + offs[-1] >= len(d):
        raise ValueError("tabel offset .mes tidak valid")
    seg, akhir, teks, cocok = [], -1, 0, 0
    for o in offs:
        p = base + o
        if p == akhir:
            continue
        akhir = p
        op = d[p]
        if op in (0x4B, 0x4C, 0x36):
            cocok += 1
        if op not in (0x4B, 0x4C):
            continue
        e = d.find(b"\0", p + 1)
        if e < 0:
            raise ValueError("teks .mes tak berujung")
        seg.append((p, p + 1, e, op))
        teks += 1
    if not teks or cocok * 10 < len(set(offs)) * 9:
        raise ValueError("bukan .mes Circus yang dikenali")
    return n, base, offs, seg


def _mes_dek(b):
    s = bytes((c + 0x20) & 0xFF for c in b).decode("cp932", "replace")
    return "".join(" " if c == "　" else chr(ord(c) - 0xFEE0) if "！" <= c <= "～" else c for c in s)


def _mes_enk(t):
    out = []
    for c in t.replace("\r", ""):
        m = c if c == "\n" else "　" if c == " " else chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c
        try:
            m.encode("cp932")
        except UnicodeEncodeError:
            m = teks_sjis_aman(m) or "？"
            m = "".join(chr(ord(x) + 0xFEE0) if "!" <= x <= "~" else x for x in m)
        out.append(m)
    b = "".join(out).encode("cp932", "replace")
    return bytes((c - 0x20) & 0xFF for c in b)


def mes_tulis(d, ganti):
    """ganti {pos_op: teks_baru}"""
    n, base, offs, seg = mes_urai(d)
    out, cur, delta = bytearray(d[:base]), base, []
    for p, a, e, op in seg:
        if p not in ganti:
            continue
        nb = _mes_enk(ganti[p])
        if 0 in nb:
            continue
        out += d[cur:a] + nb
        cur = e
        delta.append((p, len(nb) - (e - a)))
    out += d[cur:]
    acc, j = 0, 0
    for i, o in enumerate(offs):
        while j < len(delta) and delta[j][0] < base + o:
            acc += delta[j][1]
            j += 1
        struct.pack_into("<I", out, 4 + 4 * i, o + acc)
    return bytes(out)


def circus_pck_indeks(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        n = _u32(f.read(4), 0)
        if not 0 < n <= 500000 or 4 + n * 0x48 > size:
            return None
        pas = f.read(n * 8)
        tab = f.read(n * 0x40)
    awal, out = 4 + n * 0x48, []
    for i in range(n):
        nm = tab[i * 0x40:i * 0x40 + 0x38].split(b"\0")[0]
        o, s = struct.unpack_from("<II", tab, i * 0x40 + 0x38)
        if not nm or o < awal or o + s > size or struct.unpack_from("<II", pas, i * 8) != (o, s):
            return None
        out.append((nm.decode("cp932", "replace"), o, s, i))
    return out


def circus_cek(d, isi):
    for r, ds, fs in os.walk(d):
        if r[len(d):].count(os.sep) >= 3:
            ds[:] = []
        for f in fs:
            p = os.path.join(r, f)
            fl = f.lower()
            try:
                if fl.endswith(".mes"):
                    mes_urai(_baca(p, "rb"))
                    return True
                if fl.endswith(".pck") and r == d:
                    ent = circus_pck_indeks(p)
                    if ent and any(e[0].lower().endswith(".mes") for e in ent):
                        return True
            except Exception:
                pass
    return False


def circus_sumber(pr):
    """-> [(rel, 'lepas'|'pck', path_game, path_bersih, nama_entri, data)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for r, ds, fs in os.walk(pr.root):
        if r[len(pr.root):].count(os.sep) >= 3:
            ds[:] = []
        ds[:] = sorted(x for x in ds if not x.startswith("_"))
        for f in sorted(fs):
            p = os.path.join(r, f)
            if os.path.abspath(p) in dibuat:
                continue
            rel = os.path.relpath(p, pr.root).replace("\\", "/")
            fl = f.lower()
            try:
                if fl.endswith(".mes"):
                    d = _baca(pr.cadangkan(p), "rb")
                    mes_urai(d)
                    out.append((rel, "lepas", p, None, f, d))
                elif fl.endswith(".pck") and r == pr.root:
                    ent = circus_pck_indeks(p)
                    if not ent or not any(e[0].lower().endswith(".mes") for e in ent):
                        continue
                    src = pr.cadangkan(p)
                    with open(src, "rb") as h:
                        for nm, o, s, _i in ent:
                            if nm.lower().endswith(".mes"):
                                h.seek(o)
                                d = h.read(s)
                                try:
                                    mes_urai(d)
                                except ValueError:
                                    continue
                                out.append((f"{rel}/{nm}", "pck", p, src, nm, d))
            except ValueError:
                pass
            except Exception as e:
                print(f"[SKIP] {rel}: {e.__class__.__name__}: {str(e)[:100]}")
    return out


def circus_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _j, _p, _s, _n, d in circus_sumber(pr):
        _n2, _b, _o, seg = mes_urai(d)
        nm_aktif = None
        for p, a, e, op in seg:
            t = _mes_dek(d[a:e])
            if not t.strip():
                continue
            if op == 0x4B:
                nm_aktif = t
                if t not in nama_ada:
                    nama_ada[t] = entri("nama tokoh", f"nama:{t}", t, "nama")
                continue
            en = entri(rel, f"M{p:x}", t, "dialog")
            if nm_aktif:
                en["pembicara"] = nm_aktif
            nm_aktif = None
            en["grup"] = rel
            entries.append(en)
    return entries + list(nama_ada.values())


def circus_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_CIRCUS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_pck, n = {}, 0
    for rel, jenis, p, src, nm, d in circus_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        _n2, _b, _o, seg = mes_urai(d)
        ganti = {}
        for pos, a, e, op in seg:
            t = _mes_dek(d[a:e])
            if op == 0x4B:
                baru = tl_nama.get(t)
            else:
                en = daftar.get(f"M{pos:x}")
                baru = terjemahan_valid(en, KODE_CIRCUS, lap) if en else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is not None and baru != t:
                ganti[pos] = baru
        if not ganti:
            continue
        data = mes_tulis(d, ganti)
        if jenis == "lepas":
            tulis_atomik(p, data)
            n += 1
        else:
            per_pck.setdefault((p, src), {})[nm] = data
    for (p, src), gt in per_pck.items():
        tmp = p + ".sementara"
        shutil.copyfile(src, tmp)
        gt_ent = circus_pck_indeks(src)
        with open(tmp, "r+b") as o:
            for nm, _off, _sz, i in gt_ent:
                if nm not in gt:
                    continue
                o.seek(0, 2)
                pos = o.tell()
                o.write(gt[nm])
                isi = struct.pack("<II", pos, len(gt[nm]))
                o.seek(4 + i * 8)
                o.write(isi)
                o.seek(4 + len(gt_ent) * 8 + i * 0x40 + 0x38)
                o.write(isi)
        os.replace(tmp, p)
        n += len(gt)
        print(f"  {os.path.basename(p)}: {len(gt)} skrip diperbarui (asli aman di _asli/).")
    return n


# ---------------------------------------------------------- Silky's (.mes lepas atau di dalam .arc tanpa tanda)
# .mes dua varian: "Plus" (kepala u32 n, u32 sp, tabel (n+sp) alamat) dan "AI6WIN" (u32 n, tabel n alamat).
# Operand: B u8, I u32 big-endian, A alamat u32 big-endian (relatif awal kode), S/T string NUL.
# Pesan = rangkaian instruksi pesan (0x0A/0x0B), escape (baris baru / ruby), yield; nama tokoh = push_string
# sebelum syscall set-nama. Pesan ditulis ulang sebagai instruksi 0x0B; semua alamat dihitung ulang.
# .arc: u32 jumlah; entri = nama[0x20/0x1E/0x14] (XOR 1 byte) + 2 x u32 (ukuran/offset, urutan dicoba).
KODE_SILKY = re.compile(r"\[[^\[\]\n]*\]")
_SK_SIG = {0x0A: "S", 0x0B: "T", 0x14: "A", 0x15: "A", 0x16: "A", 0x19: "I", 0x1A: "I", 0x1B: "A", 0x1C: "B",
           0x32: "I", 0x33: "S"}
_SK_PLUS = dict(esc=0x1C, sig=_SK_SIG, sys=((29, 11), (29, 15)), plus=True)
_SK_AI6 = dict(esc=0x1B, sig={**{k: v for k, v in _SK_SIG.items() if k != 0x1C}, 0x0B: "S", 0x1A: "A", 0x1B: "B"},
               sys=((31, 15),), plus=False)


def silky_urai(d):
    """-> dict(varian, kode, teks [(awal, panjang, 'M'|'N')], le [pos], be [pos])"""
    if len(d) < 16:
        raise ValueError("bukan .mes Silky")
    n = _u32(d, 0)
    if n > 1000000 or 4 + n * 4 + 1 > len(d):
        raise ValueError("bukan .mes Silky")
    k6 = 4 + n * 4
    f = _u32(d, 4) + k6
    v = _SK_AI6 if f + 5 <= len(d) and d[f] == 0x19 and _u32(d, f + 1) == 0 else _SK_PLUS
    if v["plus"]:
        sp = _u32(d, 4)
        kode = 8 + (n + sp) * 4
        if sp > 1000000 or kode > len(d):
            raise ValueError("kepala Silky tidak valid")
        le = [8 + i * 4 for i in range(n + sp)]
    else:
        kode, le = k6, [4 + i * 4 for i in range(n)]
    sig, esc = v["sig"], v["esc"]
    be, teks, tumpuk = [], [], []
    pos, msg, ruby = kode, -1, False
    while pos < len(d):
        at = pos
        op = d[pos]
        pos += 1
        ops = []
        for c in sig.get(op, ""):
            if c == "B":
                ops.append(d[pos])
                pos += 1
            elif c in "IA":
                if pos + 4 > len(d):
                    raise ValueError("instruksi terpotong")
                if c == "A":
                    be.append(pos)
                ops.append(int.from_bytes(d[pos:pos + 4], "big"))
                pos += 4
            else:
                e = d.find(b"\0", pos)
                if e < 0:
                    raise ValueError("string terpotong")
                ops.append((pos, e - pos))
                pos = e + 1
        if op in (0x0A, 0x0B):
            if msg < 0:
                msg = at
        elif op == esc:
            if ops and ops[0] == 1:
                ruby = True
        elif op == 0x00 and ruby:
            ruby = False
        elif op == 0x32 and at + 5 < len(d) and d[at + 5] == 0xFF:
            pass
        elif op in (0xFF, 0xFC, 0xFD):
            pass
        else:
            if msg >= 0:
                teks.append((msg, at - msg, "M"))
            msg, ruby = -1, False
        if op in (0x32, 0x33):
            if ops:
                tumpuk.append(ops[0])
        elif op == 0x34 and len(tumpuk) >= 2:
            a, b = tumpuk.pop(), tumpuk.pop()
            if isinstance(a, int) and isinstance(b, int):
                tumpuk.append(a + b)
        elif op == 0x18 and len(tumpuk) >= 3:
            fn, ex, nm = tumpuk.pop(), tumpuk.pop(), tumpuk.pop()
            if isinstance(fn, int) and isinstance(ex, int) and isinstance(nm, tuple) and (fn, ex) in v["sys"]:
                teks.append((nm[0] - 1, nm[1] + 2, "N"))
            tumpuk.clear()
        else:
            tumpuk.clear()
    if msg >= 0:
        teks.append((msg, len(d) - msg, "M"))
    teks.sort()
    return {"v": v, "kode": kode, "teks": teks, "le": le, "be": be}


def _sk_tampil(d, v, awal, ln):
    sig, esc = v["sig"], v["esc"]
    out, pos, akhir = [], awal, awal + ln
    while pos < akhir:
        op = d[pos]
        pos += 1
        s = e = None
        b = None
        for c in sig.get(op, ""):
            if c == "B":
                b = d[pos]
                pos += 1
            elif c in "IA":
                pos += 4
            else:
                e = d.find(b"\0", pos)
                s, pos = pos, e + 1
        if op in (0x33, 0x0B) or (op == 0x0A and not v["plus"]):
            if s is not None:
                out.append(d[s:e].decode("cp932", "replace"))
        elif op == 0x0A and s is not None:                   # varian Plus: huruf 1 byte = hiragana tersamar
            raw, i = bytearray(), s
            while i < e:
                c = d[i]
                if 0x81 <= c <= 0x9F or 0xE0 <= c <= 0xEF:
                    raw += d[i:i + 2]
                    i += 2
                else:
                    w = (c + 0x829E) & 0xFFFF
                    raw += bytes([w >> 8, w & 0xFF])
                    i += 1
            out.append(raw.decode("cp932", "replace"))
        elif op == esc:
            out.append("\n" if b == 0 else "[" if b == 1 else "")
        elif op == 0x00:
            out.append("]")
    return "".join(out)


def _sk_kode(v, jenis, s):
    enc = lambda t: teks_sjis_aman(t).encode("cp932", "replace")
    if jenis == "N":
        return bytes([0x33]) + enc(s.replace("\n", " ")) + b"\0"
    m, ruby, teks = bytearray(), False, False
    for c in s.replace("\r\n", "\n"):
        if c == "[" and not ruby:
            if teks:
                m.append(0)
                teks = False
            ruby = True
            m += bytes([v["esc"], 1, 0x0B])
        elif c == "]" and ruby:
            ruby = False
            m += b"\0\0"
        elif c == "\n" and not ruby:
            if teks:
                m.append(0)
                teks = False
            m += bytes([v["esc"], 0])
        else:
            if not ruby and not teks:
                teks = True
                m.append(0x0B)
            m += enc(c)
    if ruby:
        m += b"\0\0"
    if teks:
        m.append(0)
    return bytes(m)


def silky_tulis(d, ganti):
    """ganti {awal: teks_baru}"""
    u = silky_urai(d)
    rep = sorted((a, ln, _sk_kode(u["v"], j, ganti[a])) for a, ln, j in u["teks"] if a in ganti)
    out, cur, titik, geser = bytearray(), 0, [], 0
    for a, ln, nb in rep:
        out += d[cur:a] + nb
        cur = a + ln
        geser += len(nb) - ln
        titik.append((cur, geser))
    out += d[cur:]
    kunci = [t for t, _ in titik]

    def peta(x):
        i = bisect.bisect_right(kunci, x)
        return x + (titik[i - 1][1] if i else 0)
    k = u["kode"]
    for p in u["le"]:
        struct.pack_into("<I", out, peta(p), (peta(_u32(d, p) + k) - k) & 0xFFFFFFFF)
    for p in u["be"]:
        struct.pack_into(">I", out, peta(p), (peta(int.from_bytes(d[p:p + 4], "big") + k) - k) & 0xFFFFFFFF)
    return bytes(out)


def silky_arc_indeks(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        n = _u32(f.read(4), 0)
        if not 0 < n <= 100000:
            return None
        for nl in (0x20, 0x1E, 0x14):
            es = nl + 8
            if 4 + n * es > size:
                continue
            f.seek(4)
            idx = f.read(n * es)
            kunci = Counter(idx[i * es + nl - 1] for i in range(n)).most_common(1)[0][0]
            for ukuran_dulu in (True, False):
                out, ok = [], True
                for i in range(n):
                    nm = bytes(b ^ kunci for b in idx[i * es:i * es + nl]).split(b"\0")[0]
                    a, b = struct.unpack_from("<II", idx, i * es + nl)
                    sz, off = (a, b) if ukuran_dulu else (b, a)
                    if not nm or any(c < 0x20 or c > 0x7E for c in nm) or off < 4 + n * es or off + sz > size:
                        ok = False
                        break
                    out.append((nm.decode("ascii"), off, sz, 4 + i * es + nl, ukuran_dulu))
                if ok:
                    return out
    return None


def _sk_mes_ok(d):
    try:
        return any(j == "M" for _a, _l, j in silky_urai(d)["teks"])
    except Exception:
        return False


def silky_cek(d, isi):
    for f in isi:
        p = os.path.join(d, f)
        fl = f.lower()
        if fl.endswith(".arc") and os.path.isfile(p):
            ent = silky_arc_indeks(p)
            if ent:
                with open(p, "rb") as h:
                    for nm, o, s, _ip, _u in ent:
                        if nm.lower().endswith(".mes"):
                            h.seek(o)
                            if _sk_mes_ok(h.read(s)):
                                return True
    return False


def silky_sumber(pr):
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".arc") or os.path.abspath(p) in dibuat or not os.path.isfile(p):
            continue
        ent = silky_arc_indeks(p)
        if not ent or not any(e[0].lower().endswith(".mes") for e in ent):
            continue
        src = pr.cadangkan(p)
        with open(src, "rb") as h:
            for nm, o, s, _ip, _u in silky_arc_indeks(src):
                if nm.lower().endswith(".mes"):
                    h.seek(o)
                    d = h.read(s)
                    if _sk_mes_ok(d):
                        out.append((f"{f}/{nm}", p, src, nm, d))
    return out


def silky_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _p, _s, _n, d in silky_sumber(pr):
        u = silky_urai(d)
        nm_aktif = None
        for a, ln, j in u["teks"]:
            t = _sk_tampil(d, u["v"], a, ln)
            if not t.strip():
                continue
            if j == "N":
                nm_aktif = t
                if t not in nama_ada:
                    nama_ada[t] = entri("nama tokoh", f"nama:{t}", t, "nama")
                continue
            e = entri(rel, f"M{a:x}", t, "dialog")
            if nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def silky_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_SILKY, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, p, src, nm, d in silky_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        u = silky_urai(d)
        ganti = {}
        for a, ln, j in u["teks"]:
            t = _sk_tampil(d, u["v"], a, ln)
            if j == "N":
                baru = tl_nama.get(t)
            else:
                e = daftar.get(f"M{a:x}")
                baru = terjemahan_valid(e, KODE_SILKY, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is not None and baru != t:
                ganti[a] = baru
        if ganti:
            per_arc.setdefault((p, src), {})[nm] = silky_tulis(d, ganti)
    for (p, src), gt in per_arc.items():
        tmp = p + ".sementara"
        shutil.copyfile(src, tmp)
        with open(tmp, "r+b") as o:
            for nm, _off, _sz, ip, ukuran_dulu in silky_arc_indeks(src):
                if nm not in gt:
                    continue
                o.seek(0, 2)
                pos = o.tell()
                o.write(gt[nm])
                o.seek(ip)
                o.write(struct.pack("<II", *((len(gt[nm]), pos) if ukuran_dulu else (pos, len(gt[nm])))))
        os.replace(tmp, p)
        print(f"  {os.path.basename(p)}: {len(gt)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(g) for g in per_arc.values())


# ---------------------------------------------------------- QLIE (.s di dalam GameData/*.pack)
# Arsip "FilePackVer" X.Y (trailer 0x1C byte di akhir: magic[16], u32 jumlah, u64 offset indeks).
# Entri: u16 panjang nama, nama (XOR; v3.1 UTF-16), u64 offset, u32 ukuran, u32 ukuran asli, u32 packed,
# u32 metode enkripsi, [u32 hash]. Enkripsi v1/v2/v3.0/v3.1 (referensi format: GARbro, MIT), kompresi "1PC\xFF".
# Inject: skrip baru tidak dikompres, dienkripsi ulang dengan metode yang sama, ditaruh sebelum indeks;
# indeks + trailer + blok kunci ikut digeser apa adanya, hanya field offset/ukuran yang ditulis ulang.
KODE_QLIE = re.compile(r"\[[^\[\]\n]*\]|\\[A-Za-z]")
_M32, _M64 = 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF
_QL_LO = {8: 0x7F7F7F7F7F7F7F7F, 16: 0x7FFF7FFF7FFF7FFF, 32: 0x7FFFFFFF7FFFFFFF}
_QL_HI = {8: 0x8080808080808080, 16: 0x8000800080008000, 32: 0x8000000080000000}


def _ql_add(a, b, w):
    lo = _QL_LO[w]
    return ((a & lo) + (b & lo)) ^ ((a ^ b) & _QL_HI[w])


def _ql_q(data):
    n = len(data) // 8
    return list(struct.unpack_from(f"<{n}Q", data)), data[n * 8:]


def _ql_hash3(data):
    qs, _ = _ql_q(data)
    h = k = 0
    for q in qs:
        h = _ql_add(h, 0x0307030703070307, 16)
        k = _ql_add(k, q ^ h, 16)
    return (k ^ (k >> 32)) & _M32


def _ql_hash31(data):
    qs, _ = _ql_q(data)
    h = k = 0
    for q in qs:
        h = _ql_add(h, 0xA35793A7A35793A7, 16)
        k = _ql_add(k, q ^ h, 16)
        k = ((k << 3) & 0xFFFFFFF8FFFFFFF8) | ((k >> 29) & 0x0000000700000007)

    def s16(v):
        v &= 0xFFFF
        return v - 0x10000 if v & 0x8000 else v
    return (s16(k) * s16(k >> 32) + s16(k >> 16) * s16(k >> 48)) & _M32


class _QlMT:
    def __init__(self, seed):
        mt = [seed & _M32]
        for i in range(1, 64):
            mt.append((0x6611BC19 * (mt[-1] ^ (mt[-1] >> 30)) + i) & _M32)
        self.mt, self.i = mt, 64

    def xor(self, b):
        for i in range(min(len(b) // 4, 64)):
            self.mt[i] ^= _u32(b, i * 4)

    def r(self):
        mt = self.mt
        if self.i >= 64:
            mag = (0, 0x9908B0DF)
            for kk in range(63):
                y = (mt[kk] & 0x80000000) | (mt[kk + 1] & 0x7FFFFFFF) >> 1
                mt[kk] = mt[(kk + 39) % 64] ^ y ^ mag[mt[kk + 1] & 1]
            y = (mt[63] & 0x80000000) | (mt[0] & 0x7FFFFFFF) >> 1
            mt[63] = mt[38] ^ y ^ mag[mt[62] & 1]
            self.i = 0
        y = mt[self.i]
        self.i += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9C4F88E3
        y ^= (y << 15) & 0xE7F70000
        y ^= y >> 18
        return y & _M32

    def r64(self):
        a = self.r()
        return a | self.r() << 32


def _ql_tabel(n, seed, key=0x8DF21431):
    out = []
    for _ in range(n):
        x = key * ((seed ^ key) & _M32)
        seed = ((x >> 32) + x) & _M32
        out.append(seed)
    return out


def _ql_kunci_data(kf):
    kd = bytearray()
    for i in range(256):
        h = (i + 7) * (i + 3) * (-1 if i % 3 else 1)
        kd += struct.pack("<i", h)
    if kf and len(kf) >= 128:
        k, l = kf[49] % 73 + 128, kf[79] % 7 + 7
        for i in range(len(kd)):
            k = (k + l) % len(kf)
            kd[i] ^= kf[k]
    return bytes(kd)


def _ql_umpan(qs, h64, kunci, enkrip):
    """Rantai v3: hash64 = paddd(h ^ t, t); data ^= hash64; hash64 diperbarui dari teks polos."""
    for i, t in enumerate(kunci(len(qs))):
        h64 = _ql_add(h64 ^ t, t, 32)
        if enkrip:
            d = qs[i]
            qs[i] = d ^ h64
        else:
            d = qs[i] ^ h64
            qs[i] = d
        h64 = _ql_add(h64, d, 8) ^ d
        h64 = _ql_add((h64 << 1) & 0xFFFFFFFEFFFFFFFE, d, 16)


def ql_kripto(sk, e, data, enkrip=False):
    """Dekripsi/enkripsi satu entri sesuai skema arsip."""
    if not e["metode"] or len(data) < 8 and sk["mode"] in ("v3k", "v31"):
        return data
    qs, ekor = _ql_q(data)
    n = len(data)
    if sk["mode"] in ("v1", "v2", "v3") or (sk["mode"] == "v3k" and e.get("kf") is None):
        h = 0xA73C5F9DA73C5F9D
        x = ((sk["ak"] if sk["mode"] == "v1" else n + sk["ak"]) & _M32) ^ 0xFEC9753E
        x |= x << 32
        for i, q in enumerate(qs):
            h = _ql_add(h, 0xCE24F523CE24F523, 32) ^ x
            if enkrip:
                qs[i], x = q ^ h, q
            else:
                x = q ^ h
                qs[i] = x
    elif sk["mode"] == "v3k":
        hs, sd = 0x85F532, 0x33F641
        for i, b in enumerate(e["raw"]):
            hs = (hs + (i & 0xFF) * b) & _M32
            sd ^= hs
        sd = (sd + (sk["ak"] ^ ((7 * (n & 0xFFFFFF) + n + hs + (hs ^ n ^ 0x8F32DC)) & _M32))) & _M32
        sd = 9 * (sd & 0xFFFFFF) & _M32
        gk = sk.get("gk")
        if gk is not None:
            sd ^= 0x453A
        mt = _QlMT(sd)
        mt.xor(e["kf"])
        if gk is not None:
            mt.xor(gk)
        tb = [mt.r64() for _ in range(16)]
        for _ in range(9):
            mt.r()
        h64 = mt.r64()
        t0 = mt.r() & 0xF
        _ql_umpan(qs, h64, lambda m: (tb[(t0 + i) & 0xF] for i in range(m)), enkrip)
    else:                                                   # v3.1
        nm = e["nama"]
        dua = e["metode"] != 1
        hs, sd = (0x86F7E2, 0x4437F1) if dua else (0x85F532, 0x33F641)
        for i, c in enumerate(ord(ch) for ch in nm):
            hs = (hs + (c << (i & 7))) & _M32
            sd ^= hs
        if dua:
            sd = (sd + (sk["ak"] ^ ((13 * (n & 0xFFFFFF) + n + hs + (hs ^ n ^ 0x56E213)) & _M32))) & _M32
            tb = _ql_tabel(0x20, 13 * (sd & 0xFFFFFF) & _M32, 0x8A77F473)
            kd = struct.unpack("<128Q", _ql_kunci_data(e.get("kf")))
            k0 = (8 * (tb[8] & 0xD)) & 0x7F

            def kunci(m):
                for i in range(m):
                    k = (k0 + i) & 0x7F
                    j = 2 * (k & 0xF)
                    yield (tb[j] | tb[j + 1] << 32) ^ kd[k]
        else:
            sd = (sd + (sk["ak"] ^ ((7 * (n & 0xFFFFFF) + n + hs + (hs ^ n ^ 0x8F32DC)) & _M32))) & _M32
            tb = _ql_tabel(0x20, 9 * (sd & 0xFFFFFF) & _M32)
            k0 = 2 * (tb[0xD] & 0xF)

            def kunci(m):
                for i in range(m):
                    k = (k0 + 2 * i) & 0x1F
                    yield tb[k] | tb[k + 1] << 32
        _ql_umpan(qs, tb[6] | tb[7] << 32, kunci, enkrip)
    return struct.pack(f"<{len(qs)}Q", *qs) + ekor


def ql_dekompres(d):
    if d[:4] != b"1PC\xff":
        return d
    w16 = d[4] & 1
    out = bytearray()
    total = struct.unpack_from("<i", d, 8)[0]
    src = 12
    while src < len(d):
        n0, n1 = list(range(256)), [0] * 256
        i = 0
        while i < 256:
            c = d[src]
            src += 1
            if c > 127:
                i += c - 127
                c = 0
            if i > 255:
                break
            for _ in range(c + 1):
                n0[i] = d[src]
                src += 1
                if n0[i] != i:
                    n1[i] = d[src]
                    src += 1
                i += 1
        if w16:
            cnt = struct.unpack_from("<H", d, src)[0]
            src += 2
        else:
            cnt = struct.unpack_from("<i", d, src)[0]
            src += 4
        tumpuk = []
        for idx in d[src:src + cnt]:
            tumpuk.append(idx)
            while tumpuk:
                x = tumpuk.pop()
                if n0[x] == x:
                    out.append(x)
                else:
                    tumpuk.append(n1[x])
                    tumpuk.append(n0[x])
        src += cnt
    if len(out) != total:
        raise ValueError("dekompresi 1PC gagal")
    return bytes(out)


def _ql_trailer(h, ukuran):
    if ukuran <= 0x1C:
        return None
    h.seek(ukuran - 0x1C)
    t = h.read(0x1C)
    if not t.startswith(b"FilePackVer") or t[12:13] != b".":
        return None
    try:
        ver = (int(t[11:12]), int(t[13:14]))
    except ValueError:
        return None
    jml, io = struct.unpack_from("<IQ", t, 16)
    if not 0 < jml < 1000000 or not 0 <= io < ukuran - 0x1C:
        return None
    return ver, jml, io


def _ql_baca_indeks(buf, jml, io, ukuran, mode, pakai_hash, unic, nk):
    ent, p = [], 0
    for _ in range(jml):
        ln = struct.unpack_from("<H", buf, p)[0]
        if ln > 0x100:
            return None
        bl = ln * 2 if unic else ln
        nm = bytearray(buf[p + 2:p + 2 + bl])
        if len(nm) != bl:
            return None
        if unic:
            cc = bl // 2
            hs = ((cc * cc) ^ cc ^ 0x3E13 ^ (nk >> 16) ^ nk) & 0xFFFF
            k = hs
            for i in range(cc):
                k = (hs + i + 8 * k) & _M32
                nm[i * 2] ^= k & 0xFF
                nm[i * 2 + 1] ^= (k >> 8) & 0xFF
            try:
                nama = nm.decode("utf-16-le")
            except UnicodeDecodeError:
                return None
        else:
            key = (ln + (nk ^ 0x3E)) if mode != "v1" else (0xC4 ^ 0x3E)
            for k in range(bl):
                nm[k] ^= (((k + 1) ^ key) + k + 1) & 0xFF
            try:
                nama = nm.decode("cp932")
            except UnicodeDecodeError:
                return None
        p += 2 + bl
        pos = io + p
        lay = "<QIIIII" if pakai_hash else "<QIIII"
        if p + struct.calcsize(lay) > len(buf):
            return None
        v = struct.unpack_from(lay, buf, p)
        p += struct.calcsize(lay)
        if v[0] + v[1] > ukuran:
            return None
        ent.append({"nama": nama, "raw": bytes(nm), "off": v[0], "size": v[1], "usize": v[2], "packed": v[3],
                    "metode": v[4], "hash": v[5] if pakai_hash else None, "pos": pos})
    return ent


def _ql_cari_kunci_file(path):
    d = os.path.dirname(os.path.abspath(path))
    for sub in (".", "..", os.path.join("..", "DLL"), "DLL"):
        p = os.path.join(d, sub, "key.fkey")
        if os.path.isfile(p):
            return _baca(p, "rb")
    for root in (d, os.path.dirname(d)):
        for f in sorted(os.listdir(root)):
            if f.lower().endswith(".exe"):
                r = pe_resource(os.path.join(root, f), 10, "RESKEY")
                if r:
                    return r
    return None


def _ql_kunci_game(path):
    """Kunci game v3.0: qlie_kunci.bin (0x100 byte) atau IconKeyImage di form TFORM1 exe."""
    d = os.path.dirname(os.path.abspath(path))
    out = []
    for root in (d, os.path.dirname(d)):
        p = os.path.join(root, "qlie_kunci.bin")
        if os.path.isfile(p):
            out.append(_baca(p, "rb")[:0x100])
    for root in (d, os.path.dirname(d)):
        for f in sorted(os.listdir(root)):
            if f.lower().endswith(".exe"):
                r = pe_resource(os.path.join(root, f), 10, "TFORM1")
                if r and r.startswith(b"TPF0"):
                    a = r.find(b"IconKeyImage")
                    b = r.find(b"\x05TIcon", a) if a >= 0 else -1
                    if b >= 0 and len(r) >= b + 6 + 0x100:
                        out.append(r[b + 6:b + 6 + 0x100])
    return out


def _ql_teks_ok(d):
    if d[:4] == b"1PC\xff":
        return True
    if not d:
        return False
    try:
        d.decode("utf-16") if d[:2] == b"\xff\xfe" else d.decode("utf-8-sig" if d[:3] == b"\xef\xbb\xbf" else "cp932")
    except UnicodeDecodeError:
        return False
    return sum(1 for c in d[:4096] if c < 9 or 13 < c < 32) == 0


def ql_buka(path, dekat=None):
    """-> (skema, entri) atau None bila bukan pack QLIE. key.fkey/exe dicari di sekitar `dekat` (pack asli)."""
    ukuran = os.path.getsize(path)
    with open(path, "rb") as h:
        tr = _ql_trailer(h, ukuran)
        if not tr:
            return None
        ver, jml, io = tr
        h.seek(io)
        buf = h.read(ukuran - 0x1C - io)
        ak = 0
        if ver[0] >= 3 and ukuran >= 0x41C:
            h.seek(ukuran - 0x41C)
            kb = h.read(0x100)
            ak = ((_ql_hash31 if ver == (3, 1) else _ql_hash3)(kb)) & 0x0FFFFFFF
        if ver[0] == 1:
            calon = [("v1", False), ("v2", False), ("v2", True)]
        elif ver[0] == 2:
            calon = [("v2", True), ("v2", False)]
        elif ver == (3, 0):
            calon = [("v3", True)]
        elif ver == (3, 1):
            calon = [("v31", True)]
        else:
            raise ValueError(f"versi pack QLIE {ver[0]}.{ver[1]} belum didukung")
        for mode, hs in calon:
            ent = _ql_baca_indeks(buf, jml, io, ukuran, mode, hs, mode == "v31", ak if ver[0] >= 3 else 0xC4)
            if ent is not None:
                break
        else:
            return None
        sk = {"ver": ver, "mode": mode, "ak": ak, "hash": hs, "io": io}
        if ver[0] >= 3:
            kf0 = _ql_cari_kunci_file(dekat or path)
            if kf0 is not None:
                uji = next((e for e in ent if e["metode"] and e["nama"].lower().endswith(".s")
                            and "pack_keyfile" not in e["nama"]), None)
                gks = (_ql_kunci_game(dekat or path) + [None]) if mode == "v3" else [None]
                for gk in gks:
                    sk["gk"] = gk
                    if mode == "v3":
                        sk["mode"] = "v3k"
                    kf = kf0
                    for e in ent:
                        e["kf"] = kf
                        if "pack_keyfile" in e["nama"] and kf is kf0:
                            h.seek(e["off"])
                            kf = ql_baca_entri(sk, e, h.read(e["size"]))
                            e["kf_pack"] = True
                    if uji is None or mode != "v3":
                        break
                    h.seek(uji["off"])
                    try:
                        if _ql_teks_ok(ql_baca_entri(sk, uji, h.read(uji["size"]))):
                            break
                    except Exception:
                        pass
                else:
                    raise RuntimeError("kunci QLIE v3.0 tidak cocok. Taruh kunci game 256 byte di "
                                       "qlie_kunci.bin (folder game).")
        return sk, ent


def ql_baca_entri(sk, e, raw):
    d = ql_kripto(sk, e, raw)
    return ql_dekompres(d) if e["packed"] else d


# ----- naskah .s
_QL_PERINTAH = tuple("^\\@*;#%$&<{}％")


def _ql_enc(d):
    if d[:3] == b"\xef\xbb\xbf":
        return "utf-8-sig"
    if d[:2] == b"\xff\xfe":
        return "utf-16"
    if b"\0" in d:
        return "utf-16-le"                  # naskah QLIE Unicode tanpa BOM
    return "cp932"


def ql_urai(teks):
    """-> [(kunci, nilai, jenis, (i_baris, awal, akhir))]; jenis N=nama, M=pesan, P=pilihan."""
    out = []
    baris = teks.splitlines(keepends=True)
    for i, b in enumerate(baris):
        isi = b.rstrip("\r\n")
        s = isi.lstrip(" \t")
        if not s or s.startswith("//"):
            continue
        awal = len(isi) - len(s)
        if s.startswith("^select,"):
            pos = awal + len("^select,")
            for k, opsi in enumerate(s[len("^select,"):].split(",")):
                if JP.search(opsi):
                    out.append((f"L{i}:{k}", opsi, "P", (i, pos, pos + len(opsi))))
                pos += len(opsi) + 1
            continue
        if s.startswith(_QL_PERINTAH) or not JP.search(s):
            continue
        m = re.match(r"([A-Za-z0-9_]+),([^,]+),(.+)$", s)          # suara,nama,pesan
        if m:
            out.append((f"N{i}", m.group(2), "N", (i, awal + m.start(2), awal + m.end(2))))
            out.append((f"L{i}", m.group(3), "M", (i, awal + m.start(3), awal + m.end(3))))
            continue
        m = re.match(r"【([^【】]+)】", s)
        if m:
            out.append((f"N{i}", m.group(1), "N", (i, awal + 1, awal + 1 + len(m.group(1)))))
            awal += m.end()
            s = s[m.end():]
            if not s.strip():
                continue
        out.append((f"L{i}", s, "M", (i, awal, len(isi))))
    return out


def ql_tulis(teks, ganti):
    """ganti: {(i_baris, awal, akhir): baru} -> teks baru."""
    baris = teks.splitlines(keepends=True)
    for (i, a, b), baru in sorted(ganti.items(), key=lambda x: (x[0][0], -x[0][1])):
        baris[i] = baris[i][:a] + baru + baris[i][b:]
    return "".join(baris)


def ql_cek(d, isi):
    kand = [os.path.join(d, f) for f in isi if f.lower().endswith(".pack")]
    gd = os.path.join(d, "GameData")
    if os.path.isdir(gd):
        kand += [os.path.join(gd, f) for f in os.listdir(gd) if f.lower().endswith(".pack")]
    for p in kand:
        try:
            with open(p, "rb") as h:
                if _ql_trailer(h, os.path.getsize(p)):
                    return True
        except OSError:
            pass
    return False


def ql_sumber(pr):
    """-> [(rel, path_pack, path_bersih, skema, entri, teks, enc)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    kand = []
    for sub in ("", "GameData"):
        dd = os.path.join(pr.root, sub)
        if os.path.isdir(dd):
            kand += [os.path.join(dd, f) for f in sorted(os.listdir(dd)) if f.lower().endswith(".pack")]
    out = []
    for p in kand:
        if os.path.abspath(p) in dibuat or not os.path.isfile(p):
            continue
        rel_p = os.path.relpath(p, pr.root).replace(os.sep, "/")
        try:
            with open(p, "rb") as h:
                if not _ql_trailer(h, os.path.getsize(p)):
                    continue
            src = pr.cadangkan(p)
            r = ql_buka(src, p)
            if not r:
                continue
            sk, ent = r
            with open(src, "rb") as h:
                for e in ent:
                    if not e["nama"].lower().endswith(".s") or e.get("kf_pack"):
                        continue
                    h.seek(e["off"])
                    d = ql_baca_entri(sk, e, h.read(e["size"]))
                    enc = _ql_enc(d)
                    try:
                        t = d.decode(enc)
                    except UnicodeDecodeError:
                        continue
                    out.append((f"{rel_p}/{e['nama']}", p, src, sk, e, t, enc))
        except Exception as ex:
            print(f"[SKIP] {rel_p}: {ex.__class__.__name__}: {str(ex)[:120]}")
    return out


def ql_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _p, _s, _sk, _e, t, _enc in ql_sumber(pr):
        nm_aktif = None
        for k, v, j, _pos in ql_urai(t):
            if j == "N":
                nm_aktif = v
                if v not in nama_ada:
                    nama_ada[v] = entri("nama tokoh", f"nama:{v}", v, "nama")
                continue
            e = entri(rel, k, v.replace("[n]", "\n"), "pilihan" if j == "P" else "dialog")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            if j == "M":
                nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def _ql_aturan_hash(sk, ent, h):
    """Tebak isi field hash dari entri asli: hash data tersimpan / data polos / tidak dikenali (None)."""
    if not sk["hash"]:
        return None
    fn = _ql_hash31 if sk["ver"] == (3, 1) else _ql_hash3
    contoh = [e for e in ent if e["nama"].lower().endswith(".s") and not e.get("kf_pack")][:8]
    if not contoh:
        return None
    for aturan in ("simpan", "polos"):
        ok = True
        for e in contoh:
            h.seek(e["off"])
            raw = h.read(e["size"])
            d = raw if aturan == "simpan" else ql_baca_entri(sk, e, raw)
            if fn(d) != e["hash"]:
                ok = False
                break
        if ok:
            return aturan, fn
    return None


def ql_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_QLIE, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_pack = {}
    for rel, p, src, sk, ent, t, enc in ql_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        ganti = {}
        for k, v, j, pos in ql_urai(t):
            if j == "N":
                baru = tl_nama.get(v)
            else:
                e = daftar.get(k)
                baru = terjemahan_valid(e, KODE_QLIE, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
                    baru = baru.replace("\r", "").replace("\n", "[n]")
                    if j == "P":
                        baru = baru.replace(",", "，")
            if baru is not None and baru != v:
                ganti[pos] = baru
        if ganti:
            t2 = ql_tulis(t, ganti)
            b = t2.encode(enc) if enc != "cp932" else teks_sjis_aman(t2).encode("cp932", "replace")
            per_pack.setdefault((p, src), (sk, []))[1].append((ent, b))
    n = 0
    for (p, src), (sk, daftar) in per_pack.items():
        r = ql_buka(src, p)
        sk = r[0]
        with open(src, "rb") as h:
            aturan = _ql_aturan_hash(sk, r[1], h)
        io = sk["io"]
        ukuran = os.path.getsize(src)
        tmp = p + ".sementara"
        with open(src, "rb") as h, open(tmp, "wb") as o:
            sisa = io
            while sisa:
                blok = h.read(min(sisa, 1 << 20))
                if not blok:
                    break
                o.write(blok)
                sisa -= len(blok)
            ekor = bytearray(h.read())
            for e, polos in daftar:
                simpan = ql_kripto(sk, e, polos, enkrip=True)
                pos = o.tell()
                o.write(simpan)
                q = e["pos"] - io
                struct.pack_into("<QIII", ekor, q, pos, len(simpan), len(polos), 0)
                if sk["hash"] and aturan:
                    fn = aturan[1]
                    struct.pack_into("<I", ekor, q + 24, fn(simpan if aturan[0] == "simpan" else polos))
            geser = o.tell() - io
            struct.pack_into("<Q", ekor, len(ekor) - 8, io + geser)
            o.write(ekor)
        if sk["ver"][0] >= 3:
            with open(src, "rb") as a, open(tmp, "rb") as b2:
                a.seek(ukuran - 0x41C)
                b2.seek(os.path.getsize(tmp) - 0x41C)
                if a.read(0x100) != b2.read(0x100):
                    os.remove(tmp)
                    raise RuntimeError(f"{os.path.basename(p)}: blok kunci pack tumpang-tindih dengan indeks")
        os.replace(tmp, p)
        n += len(daftar)
        print(f"  {os.path.basename(p)}: {len(daftar)} skrip diperbarui (asli aman di _asli/).")
    return n


# ---------------------------------------------------------- Majiro (.mjo lepas atau di dalam scenario.arc)
# .mjo: "MajiroObjV1.000"/"MajiroObjX1.000" (X = bytecode di-XOR tabel CRC-32 sebagai 1024 byte),
# u32 main, u32 jumlah baris, u32 jumlah fungsi, (u32 hash, u32 offset) x n, u32 ukuran bytecode, bytecode.
# Instruksi: opcode u16 + operand menurut tabel encoding (riset format majiro-py, MIT). Teks = opcode 0x840,
# string = 0x801; lompatan relatif akhir instruksi (j), switch relatif akhir tiap kasus. Teks ditulis ulang,
# semua lompatan, switch, tabel fungsi dan main dihitung ulang.
# Arsip "MajiroArcV1/2/3.000": dibangun ulang (urutan, hash & nama tetap; offset/ukuran baru).
KODE_MAJIRO = re.compile(r"\[[^\[\]/\n]+/[^\[\]/\n]+\]")


def _mj_tabel_crc():
    out = bytearray()
    for n in range(256):
        c = n
        for _ in range(8):
            c = (c >> 1) ^ 0xEDB88320 if c & 1 else c >> 1
        out += struct.pack("<I", c)
    return bytes(out)


_MJ_KUNCI = _mj_tabel_crc()
_MJ_ENC = {0x800: "i", 0x801: "s", 0x802: "fho", 0x803: "r", 0x80F: "h0a", 0x810: "h0a", 0x829: "t", 0x82B: "",
           0x82F: "", 0x834: "ha", 0x835: "ha", 0x836: "t", 0x837: "fho", 0x83A: "l", 0x83E: "", 0x83F: "",
           0x840: "s", 0x841: "", 0x842: "s", 0x844: "", 0x846: "", 0x850: "c"}
for _o in (0x82C, 0x82D, 0x82E, 0x830, 0x831, 0x832, 0x833, 0x838, 0x839, 0x83B, 0x83C, 0x83D, 0x843, 0x845, 0x847):
    _MJ_ENC[_o] = "j"
_MJ_UK = {"i": 4, "r": 4, "f": 2, "h": 4, "o": 2, "0": 4, "a": 2, "j": 4, "l": 2}


def mj_xor(b):
    k = _MJ_KUNCI
    return bytes(x ^ k[i & 0x3FF] for i, x in enumerate(b))


def mj_baca(d):
    """-> dict(sig, main, baris, fungsi[(hash, off)], kode, ins[(off, op, ukuran, info)]) atau None."""
    if len(d) < 32 or d[:15] not in (b"MajiroObjV1.000", b"MajiroObjX1.000"):
        return None
    main, baris, nf = struct.unpack_from("<III", d, 16)
    p = 28
    fungsi = [struct.unpack_from("<II", d, p + i * 8) for i in range(nf)]
    p += nf * 8
    uk = _u32(d, p)
    kode = d[p + 4:p + 4 + uk]
    if len(kode) != uk:
        return None
    if d[:15] == b"MajiroObjX1.000":
        kode = mj_xor(kode)
    ins, i = [], 0
    while i < uk:
        op = struct.unpack_from("<H", kode, i)[0]
        if 0x100 <= op <= 0x1A9:
            enc = ""
        elif 0x1B0 <= op <= 0x327:
            enc = "fho"
        elif op in _MJ_ENC:
            enc = _MJ_ENC[op]
        else:
            raise ValueError(f"opcode Majiro tak dikenal 0x{op:x} di 0x{i:x}")
        q = i + 2
        info = {}
        for c in enc:
            if c in ("s", "t"):
                n = struct.unpack_from("<H", kode, q)[0]
                if c == "s":
                    info["s"] = (q + 2, n)
                q += 2 + n
            elif c == "c":
                n = struct.unpack_from("<H", kode, q)[0]
                info["c"] = [struct.unpack_from("<i", kode, q + 2 + k * 4)[0] for k in range(n)]
                q += 2 + 4 * n
            else:
                if c == "j":
                    info["j"] = (q, struct.unpack_from("<i", kode, q)[0])
                elif c == "h":
                    info["h"] = _u32(kode, q)
                elif c == "a":
                    info["a"] = struct.unpack_from("<H", kode, q)[0]
                q += _MJ_UK[c]
        ins.append((i, op, q - i, info))
        i = q
    if i != uk:
        raise ValueError("bytecode Majiro terpotong")
    return {"sig": d[:16], "main": main, "baris": baris, "fungsi": fungsi, "kode": kode, "ins": ins,
            "_op": {o: op for o, op, _u, _i in ins}}


_MJ_RUBY = 0x3198FD01
_MJ_PILIH = {0x0A7A489C: "s1", 0x57F252DB: "s2", 0x4B22CC66: "menu", (-0x18D260AE) & 0xFFFFFFFF: "1",
             (-0x105BC443) & 0xFFFFFFFF: "1"}


def _mj_str(m, info):
    a, n = info["s"]
    return m["kode"][a:a + n].rstrip(b"\0").decode("cp932", "replace")


def mj_teks(m):
    """-> [(off_awal, [offset instruksi grup], jenis, teks)]; jenis T = pesan (gabungan text/ctrl n/ruby),
    P = pilihan (ldstr argumen syscall pilihan / kotak pesan)."""
    ins = m["ins"]
    out, i, n = [], 0, len(ins)
    ldstr = []

    def ruby_di(k):
        return (k + 2 < n and ins[k][1] == 0x801 and ins[k + 1][1] == 0x801 and ins[k + 2][1] == 0x810
                and ins[k + 2][3].get("h") == _MJ_RUBY)

    while i < n:
        off, op, _uk, info = ins[i]
        if op == 0x840 or ruby_di(i):
            grp, teks, j = [], "", i
            while j < n:
                o2, op2, _u2, in2 = ins[j]
                if op2 == 0x840:
                    teks += _mj_str(m, in2)
                elif op2 in (0x841, 0x83A):
                    pass
                elif op2 == 0x842 and _mj_str(m, in2) == "n":
                    teks += "\n"
                elif ruby_di(j):
                    teks += f"[{_mj_str(m, ins[j][3])}/{_mj_str(m, ins[j + 1][3])}]"
                    grp += [ins[j][0], ins[j + 1][0]]
                    j += 2
                    o2 = ins[j][0]
                else:
                    break
                grp.append(o2)
                j += 1
            while grp and ins_op(m, grp[-1]) == 0x83A:     # penanda baris di ujung grup tetap dipakai
                grp.pop()
            if teks.strip():
                out.append((grp[0], grp, "T", teks.strip("\n")))
            ldstr = []
            i = j if j > i else i + 1
            continue
        if op == 0x801:
            ldstr.append((off, _mj_str(m, info)))
        elif op in (0x80F, 0x810, 0x834, 0x835) and info.get("h") in _MJ_PILIH:
            jenis, na = _MJ_PILIH[info["h"]], info.get("a", 0)
            if jenis == "s1":
                pil = ldstr[len(ldstr) - na:] if na <= len(ldstr) else []
            elif jenis == "s2":
                pil = ldstr[max(0, len(ldstr) - na):len(ldstr) - 2] if na >= 2 and na <= len(ldstr) else []
            elif jenis == "menu":
                pil = ldstr[len(ldstr) - na // 2:] if na // 2 <= len(ldstr) else []
            else:
                pil = ldstr[-1:]
            for o, t in pil:
                if JP.search(t):
                    out.append((o, [o], "P", t))
            ldstr = []
        elif op != 0x800:
            ldstr = []
        i += 1
    return out


def ins_op(m, off):
    return m["_op"].get(off)


def _mj_ins(op, *args):
    b = struct.pack("<H", op)
    for a in args:
        if isinstance(a, str):
            s = teks_sjis_aman(a).encode("cp932", "replace") + b"\0"
            b += struct.pack("<H", len(s)) + s
        else:
            b += a
    return b


def mj_rakit_pesan(teks):
    """Teks (baris dipisah \\n, ruby [dasar/baca]) -> rangkaian instruksi text/proc/ctrl n/ruby."""
    out = b""
    baris = teks.split("\n")
    for k, ln in enumerate(baris):
        pos = 0
        for r in re.finditer(r"\[([^\[\]/]+)/([^\[\]/]+)\]", ln):
            if pos < r.start():
                out += _mj_ins(0x840, ln[pos:r.start()]) + _mj_ins(0x841)
            out += _mj_ins(0x801, r.group(1)) + _mj_ins(0x801, r.group(2))
            out += _mj_ins(0x810, struct.pack("<III", _MJ_RUBY, 0, 0)[:8] + struct.pack("<H", 2))
            pos = r.end()
        if pos < len(ln):
            out += _mj_ins(0x840, ln[pos:]) + _mj_ins(0x841)
        if k < len(baris) - 1:
            out += _mj_ins(0x842, "n")
    return out


def mj_tulis(m, ganti):
    """ganti: {off_awal: (daftar_offset_grup, bytes_instruksi_baru)} -> file .mjo baru."""
    kode = m["kode"]
    hapus = {}
    for o0, (grp, b) in ganti.items():
        for o in grp:
            hapus[o] = o0
    baru = bytearray()
    peta = {}
    baris_hilang = 0
    for off, op, uk, info in m["ins"]:
        peta[off] = len(baru)
        if off in ganti:
            baru += ganti[off][1]
        elif off in hapus:
            if op == 0x83A:
                baris_hilang += 1
        else:
            baru += kode[off:off + uk]
    peta[len(kode)] = len(baru)
    # lompatan / switch: hanya instruksi yang disalin apa adanya (operand di posisi sama)
    for off, op, uk, info in m["ins"]:
        if off in hapus:
            continue
        no = peta[off]
        akhir_baru = no + uk
        if "j" in info:
            tujuan = peta.get(off + uk + info["j"][1])
            if tujuan is None:
                raise ValueError(f"lompatan Majiro ke tengah instruksi (0x{off:x})")
            struct.pack_into("<i", baru, akhir_baru - 4, tujuan - akhir_baru)
        if "c" in info:
            for k, rel in enumerate(info["c"]):
                tujuan = peta.get(off + 8 + 4 * k + rel)
                if tujuan is None:
                    raise ValueError(f"switch Majiro ke tengah instruksi (0x{off:x})")
                struct.pack_into("<i", baru, no + 4 + 4 * k, tujuan - (no + 8 + 4 * k))
    fungsi = [(h, peta[o]) for h, o in m["fungsi"]]
    kode2 = bytes(baru)
    if m["sig"].startswith(b"MajiroObjX"):
        kode2 = mj_xor(kode2)
    out = bytearray(m["sig"]) + struct.pack("<III", peta[m["main"]], max(0, m["baris"] - baris_hilang), len(fungsi))
    for h, o in fungsi:
        out += struct.pack("<II", h, o)
    return bytes(out + struct.pack("<I", len(kode2)) + kode2)


def mj_arc_indeks(path):
    """-> (versi, [(nama_bytes, hash_bytes, offset, ukuran)], ukuran_kepala) atau None."""
    try:
        with open(path, "rb") as h:
            k = h.read(0x1C)
            if len(k) < 0x1C or not k.startswith(b"MajiroArcV") or k[11:15] != b".000":
                return None
            ver = k[10] - 0x30
            if ver not in (1, 2, 3):
                return None
            n, o_nama, o_data = struct.unpack_from("<III", k, 16)
            es = 4 * (ver + 1)
            ts = (n + (1 if ver == 1 else 0)) * es
            if not 0 < n < 500000 or 0x1C + ts != o_nama or o_data < o_nama:
                return None
            tb = h.read(ts)
            nm = h.read(o_data - o_nama)
    except OSError:
        return None
    hs = 4 if ver < 3 else 8
    out, p = [], 0
    for i in range(n):
        z = nm.find(b"\0", p)
        if z < 0:
            return None
        off = _u32(tb, i * es + hs)
        uk = (_u32(tb, (i + 1) * es + hs) - off) if ver == 1 else _u32(tb, i * es + hs + 4)
        out.append((nm[p:z], tb[i * es:i * es + hs], off, uk))
        p = z + 1
    return ver, out, nm


def mj_arc_tulis(src, dst, ver, ent, nm_blok, baru):
    """Bangun ulang arsip Majiro: baru = {nama_bytes: data}."""
    n = len(ent)
    es = 4 * (ver + 1)
    ts = (n + (1 if ver == 1 else 0)) * es
    o_nama = 0x1C + ts
    o_data = o_nama + len(nm_blok)
    tb = bytearray(ts)
    with open(src, "rb") as h, open(dst, "wb") as o:
        o.write(b"MajiroArcV%d.000\0" % ver + struct.pack("<III", n, o_nama, o_data))
        o.write(bytes(ts) + nm_blok)
        pos = o_data
        for i, (nm, hs, off, uk) in enumerate(ent):
            if nm in baru:
                d = baru[nm]
            else:
                h.seek(off)
                d = h.read(uk)
            o.write(d)
            tb[i * es:i * es + len(hs)] = hs
            struct.pack_into("<I", tb, i * es + len(hs), pos)
            if ver > 1:
                struct.pack_into("<I", tb, i * es + len(hs) + 4, len(d))
            pos += len(d)
        if ver == 1:
            struct.pack_into("<I", tb, n * es + 4, pos)
        o.seek(0x1C)
        o.write(tb)


def mj_cek(d, isi):
    for f in isi:
        fl = f.lower()
        p = os.path.join(d, f)
        if fl.endswith(".arc") and mj_arc_indeks(p):
            r = mj_arc_indeks(p)
            if any(e[0].lower().endswith(b".mjo") for e in r[1]):
                return True
        if fl.endswith(".mjo"):
            try:
                with open(p, "rb") as h:
                    if h.read(9) == b"MajiroObj":
                        return True
            except OSError:
                pass
    return False


def mj_sumber(pr):
    """-> [(rel, path, path_bersih, nama_entri(None=lepas), data_mjo)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if os.path.abspath(p) in dibuat or not os.path.isfile(p):
            continue
        fl = f.lower()
        try:
            if fl.endswith(".mjo"):
                src = pr.cadangkan(p)
                out.append((f, p, src, None, _baca(src, "rb")))
            elif fl.endswith(".arc"):
                r = mj_arc_indeks(p)
                if not r or not any(e[0].lower().endswith(b".mjo") for e in r[1]):
                    continue
                src = pr.cadangkan(p)
                _v, ent, _nb = mj_arc_indeks(src)
                with open(src, "rb") as h:
                    for nm, _hs, off, uk in ent:
                        if nm.lower().endswith(b".mjo"):
                            h.seek(off)
                            out.append((f"{f}/{nm.decode('cp932', 'replace')}", p, src, nm, h.read(uk)))
        except Exception as ex:
            print(f"[SKIP] {f}: {ex.__class__.__name__}: {str(ex)[:120]}")
    return out


def _mj_pisah_nama(t):
    m = re.match(r"【([^【】\n]{1,30})】(.*)$", t, re.S) or re.match(r"([^「」『』\n【】]{1,24})([「『].*)$", t, re.S)
    return (m.group(1), m.group(2)) if m else (None, t)


def mj_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _p, _s, _n, d in mj_sumber(pr):
        try:
            m = mj_baca(d)
        except ValueError as ex:
            print(f"[SKIP] {rel}: {ex}")
            continue
        if not m:
            continue
        for off, _grp, j, t in mj_teks(m):
            nm, isi = _mj_pisah_nama(t) if j == "T" else (None, t)
            if nm and nm not in nama_ada:
                nama_ada[nm] = entri("nama tokoh", f"nama:{nm}", nm, "nama")
            if not isi.strip():
                continue
            e = entri(rel, f"{j}{off:x}", isi, "dialog" if j == "T" else "pilihan")
            if nm:
                e["pembicara"] = nm
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def mj_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_MAJIRO, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc, n = {}, 0
    for rel, p, src, nm_e, d in mj_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        try:
            m = mj_baca(d)
        except ValueError:
            continue
        if not m:
            continue
        ganti = {}
        for off, grp, j, t in mj_teks(m):
            nm, isi = _mj_pisah_nama(t) if j == "T" else (None, t)
            e = daftar.get(f"{j}{off:x}")
            baru = terjemahan_valid(e, KODE_MAJIRO, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
            if baru is None and not (nm and nm in tl_nama):
                continue
            isi2 = (isi if baru is None else baru).replace("\r", "")
            if j == "P":
                ganti[off] = (grp, _mj_ins(0x801, isi2.replace("\n", " ")))
                continue
            if nm:
                nm2 = tl_nama.get(nm, nm)
                isi2 = (f"【{nm2}】" if t.startswith("【") else nm2) + isi2
            if isi2 != t:
                ganti[off] = (grp, mj_rakit_pesan(isi2))
        if not ganti:
            continue
        try:
            data = mj_tulis(m, ganti)
        except ValueError as ex:
            print(f"[SKIP] {rel}: {ex}")
            continue
        if nm_e is None:
            tulis_atomik(p, data)
            n += 1
        else:
            per_arc.setdefault((p, src), {})[nm_e] = data
    for (p, src), baru in per_arc.items():
        ver, ent, nb = mj_arc_indeks(src)
        tmp = p + ".sementara"
        mj_arc_tulis(src, tmp, ver, ent, nb, baru)
        os.replace(tmp, p)
        n += len(baru)
        print(f"  {os.path.basename(p)}: {len(baru)} skrip diperbarui (arsip dibangun ulang; asli aman di _asli/).")
    return n

# ---------------------------------------------------------- Softpal / PAL (SCRIPT.SRC + TEXT.DAT [+ POINT.DAT])
# SCRIPT.SRC "Sv20": instruksi u32 (0x0001xxxx) + operand u32 (tipe di 4 bit atas: 0 literal, 4 variabel,
# 8 argumen). Teks dirujuk lewat literal = alamat entri di TEXT.DAT ("$TEXT_LIST__", u32 jumlah, lalu
# u32 nomor + string NUL; isi sejak 0x10 dienkripsi: XOR 0x084DF873^0xFF987DEE + putar byte pertama).
# Pesan/nama/pilihan dikenali dengan melacak push ke stack sampai instruksi teks / syscall pilihan
# (riset format msg-tool & GARbro). Inject: string asli tetap di tempatnya; terjemahan DITAMBAHKAN di ujung
# TEXT.DAT dan hanya operand yang dilacak yang dialihkan -> skrip lain yang memakai string sama aman.
# Berkas lepas di folder game atau di dalam arsip .pac (klasik tanpa tanda / "PAC " Amuse Craft).
KODE_SOFTPAL = re.compile(r"<[^<>\n]{1,30}>")
_SP_X = 0x084DF873 ^ 0xFF987DEE
_SP_OP2 = set(range(1, 9)) | {0x0A} | set(range(0x0C, 0x14)) | {0x17, 0x1A, 0x1B, 0x1C}
_SP_OP1 = {0x09, 0x0B, 0x14, 0x1D, 0x1E, 0x1F, 0x20, 0x21}
_SP_PESAN = {0x88, 0x95, 0x96, 0x97, 0x98, 0x99}
_SP_PESAN_SYS = {0x20002, 0x2000F, 0x20010, 0x20011, 0x20012, 0x20013}


def _sp_rol(b, n):
    n &= 7
    return ((b << n) | (b >> (8 - n))) & 0xFF


def sp_dek(d, mulai=0x10):
    """Dekripsi blok sejak `mulai` (u32 per u32)."""
    b = bytearray(d)
    geser = 4
    for p in range(mulai, len(b) - 3, 4):
        b[p] = _sp_rol(b[p], geser)
        geser = (geser + 1) % 8
        struct.pack_into("<I", b, p, _u32(b, p) ^ _SP_X)
    return bytes(b)


def sp_enk(d, mulai=0x10):
    b = bytearray(d)
    geser = 4
    for p in range(mulai, len(b) - 3, 4):
        struct.pack_into("<I", b, p, _u32(b, p) ^ _SP_X)
        b[p] = _sp_rol(b[p], 8 - geser)
        geser = (geser + 1) % 8
    return bytes(b)


def sp_teks_buka(d):
    """TEXT.DAT -> (polos, terenkripsi?, {alamat: (nomor, bytes)})."""
    if len(d) < 0x10 or not d[1:12] == b"TEXT_LIST__":
        return None
    enk = len(d) >= 0x14 and _u32(d, 0x10) != 0
    polos = sp_dek(d) if enk else d
    ent, p = {}, 0x10
    while p + 4 <= len(polos):
        z = polos.find(b"\0", p + 4)
        if z < 0:
            break
        ent[p] = (_u32(polos, p), polos[p + 4:z])
        p = z + 1
    return polos, enk, ent


def sp_titik(d):
    """POINT.DAT -> daftar offset label (urutan nomor label 1..n)."""
    if not d or d[:16] not in (b"$POINT_LIST_****", b"_POINT_LIST_****"):
        return []
    enk = d[0] == 0x24 and len(d) >= 20 and _u32(d, 16) & 0xFF000000
    b = sp_dek(d, 16) if enk else d
    v = [_u32(b, p) + 0xC for p in range(16, len(b) - 3, 4)]
    v.reverse()
    return v


def sp_urai(src):
    if src[:4] != b"Sv20":
        return None
    ins, p = [], 0xC
    while p + 4 <= len(src):
        w = _u32(src, p)
        if w >> 16 != 1:
            raise ValueError(f"instruksi Softpal rusak di 0x{p:x}")
        op = w & 0xFFFF
        n = 2 if op in _SP_OP2 else 1 if op in _SP_OP1 else 0
        opr = [(p + 4 + 4 * k, _u32(src, p + 4 + 4 * k)) for k in range(n)]
        ins.append((p, op, opr))
        p += 4 + 4 * n
    return ins


def _sp_lit(o):
    return o[1] >> 28 == 0


def sp_lacak(src, label):
    """-> [(offset_operand, jenis)] jenis N=nama, M=pesan, P=pilihan; urutan skrip."""
    ins = sp_urai(src)
    if ins is None:
        return []

    def pesan(i):
        op, opr = i[1], i[2]
        return op in _SP_PESAN or (op == 0x17 and opr and opr[0][1] in _SP_PESAN_SYS)

    # lintasan 1: fungsi buatan game yang meneruskan argumen ke instruksi pesan / pilihan
    f_pesan, f_pilih = {}, {}
    cur, st, var, pil = None, [], {}, []
    for i in ins:
        op, opr = i[1], i[2]
        if pesan(i):
            if cur and len(st) >= 4:
                nm, ms = st[-2], st[-3]
                if nm[1] >> 28 == 8 and ms[1] >> 28 == 8:
                    f_pesan[cur[0]] = (cur[1], (nm[1] & 0xFFFFFFF) - 1, (ms[1] & 0xFFFFFFF) - 1)
                    cur = None
            st = []
        elif op == 0x17 and opr[0][1] == 0x60002:
            if st and st[-1][1] >> 28 == 8:
                pil.append((st[-1][1] & 0xFFFFFFF) - 1)
            st = []
            if pil and cur:
                f_pilih[cur[0]] = (cur[1], list(pil))
        elif op == 0x20:
            cur, st, var, pil = (i[0], opr[0][1] & 0xFFFFFFF), [], {}, []
        elif op == 0x18:
            cur, st, var, pil = None, [], {}, []
        elif op == 0x01:
            if opr[0][1] >> 28 == 4:
                r = opr[1]
                if r[1] >> 28 == 4:
                    r = var.get(r[1], r)
                var[opr[0][1]] = r
        elif op == 0x1F:
            x = opr[0]
            st.append(var.get(x[1], x) if x[1] >> 28 == 4 else x)
        else:
            st = []
    # lintasan 2: kumpulkan operand string
    out, st, var = [], [], {}
    for i in ins:
        op, opr = i[1], i[2]
        if pesan(i):
            if len(st) >= 4 and _sp_lit(st[-2]) and _sp_lit(st[-3]):
                out += [(st[-2][0], "N"), (st[-3][0], "M")]
            st = []
        elif op == 0x01:
            if opr[0][1] >> 28 == 4:
                r = opr[1]
                if r[1] >> 28 == 4:
                    r = var.get(r[1], r)
                var[opr[0][1]] = r
        elif op == 0x1F:
            x = opr[0]
            st.append(var.get(x[1], x) if x[1] >> 28 == 4 else x)
        elif op == 0x0B:
            t = opr[0]
            if _sp_lit(t) and 0 < (t[1] & 0xFFFFFFF) <= len(label):
                tuj = label[(t[1] & 0xFFFFFFF) - 1]
                if tuj in f_pilih:
                    n, idx = f_pilih[tuj]
                    if len(st) >= n:
                        args = st[len(st) - n:]
                        out += [(args[k][0], "P") for k in idx if _sp_lit(args[k])]
                elif tuj in f_pesan:
                    n, ki, km = f_pesan[tuj]
                    if len(st) >= n:
                        args = st[len(st) - n:]
                        if _sp_lit(args[ki]) and _sp_lit(args[km]):
                            out += [(args[ki][0], "N"), (args[km][0], "M")]
            st = []
        elif op == 0x17 and opr[0][1] == 0x60002 or op == 0x3A:
            if st and _sp_lit(st[-1]):
                out.append((st[-1][0], "P"))
            st = []
        elif op == 0x17 and opr[0][1] == 0x20014:
            if len(st) >= 3 and _sp_lit(st[-2]) and _sp_lit(st[-3]):
                out += [(st[-2][0], "N"), (st[-3][0], "M")]
            st = []
        else:
            st = []
    return out


def _sp_dec(b):
    return b.decode("cp932", "replace").replace("<br>", "\n")


def sp_pac_indeks(path):
    """-> [(nama, offset, ukuran, posisi_field_ukuran)] atau None."""
    try:
        uk_f = os.path.getsize(path)
        with open(path, "rb") as h:
            k = h.read(12)
            amuse = k[:4] == b"PAC "
            n = _u32(k, 8 if amuse else 0)
            if not 0 < n < 500000:
                return None
            for io_, nl in (((0x804, 0x20),) if amuse else ((0x3FE, 0x20), (0x3FE, 0x10))):
                es = nl + 8
                if io_ + n * es > uk_f:
                    continue
                h.seek(io_)
                idx = h.read(n * es)
                if _u32(idx, nl + 4) != io_ + n * es:
                    continue
                out = []
                for i in range(n):
                    o = i * es
                    nm = idx[o:o + nl].split(b"\0")[0].decode("cp932", "replace")
                    s, off = struct.unpack_from("<II", idx, o + nl)
                    if off + s > uk_f or not nm:
                        out = None
                        break
                    out.append((nm, off, s, io_ + o + nl))
                if out:
                    return out
    except (OSError, struct.error):
        pass
    return None


def sp_cek(d, isi):
    low = {f.lower(): f for f in isi}
    if "script.src" in low and "text.dat" in low:
        return True
    for f in isi:
        if f.lower().endswith(".pac"):
            ent = sp_pac_indeks(os.path.join(d, f))
            if ent and {"script.src", "text.dat"} <= {e[0].lower() for e in ent}:
                return True
    return False


def sp_sumber(pr):
    """-> list sumber: dict(rel, wadah(None=lepas)/path pac, src_pac, file{nama: (path|None, data)})."""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    low = {f.lower(): f for f in os.listdir(pr.root)}
    if "script.src" in low and "text.dat" in low:
        fl = {}
        for k in ("script.src", "text.dat", "point.dat"):
            if k in low:
                p = os.path.join(pr.root, low[k])
                fl[k] = (p, _baca(pr.cadangkan(p), "rb"))
        out.append({"rel": "SCRIPT.SRC", "pac": None, "file": fl})
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".pac") or os.path.abspath(p) in dibuat:
            continue
        ent = sp_pac_indeks(p)
        if not ent or not {"script.src", "text.dat"} <= {e[0].lower() for e in ent}:
            continue
        src = pr.cadangkan(p)
        fl = {}
        with open(src, "rb") as h:
            for nm, off, s, pos in sp_pac_indeks(src):
                if nm.lower() in ("script.src", "text.dat", "point.dat"):
                    h.seek(off)
                    fl[nm.lower()] = (pos, h.read(s))
        out.append({"rel": f"{f}/SCRIPT.SRC", "pac": p, "src": src, "file": fl})
    return out


def _sp_siapkan(s):
    src = s["file"]["script.src"][1]
    tx = sp_teks_buka(s["file"]["text.dat"][1])
    if not tx:
        raise ValueError("TEXT.DAT tidak dikenali")
    label = sp_titik(s["file"].get("point.dat", (None, b""))[1])
    return src, tx, sp_lacak(src, label)


def sp_ekstrak(pr):
    entries, nama_ada = [], {}
    for s in sp_sumber(pr):
        try:
            src, (_pl, _e, ent), lok = _sp_siapkan(s)
        except Exception as ex:
            print(f"[SKIP] {s['rel']}: {ex}")
            continue
        nm_aktif = None
        for off, j in lok:
            a = _u32(src, off)
            if a not in ent:
                continue
            t = _sp_dec(ent[a][1])
            if j == "N":
                nm_aktif = t.strip() or None
                if nm_aktif and nm_aktif not in nama_ada:
                    nama_ada[nm_aktif] = entri("nama tokoh", f"nama:{nm_aktif}", nm_aktif, "nama")
                continue
            if not t.strip():
                continue
            e = entri(s["rel"], f"{j}{off:x}", t, "pilihan" if j == "P" else "dialog")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = s["rel"]
            entries.append(e)
    return entries + list(nama_ada.values())


def sp_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_SOFTPAL, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    n = 0
    for s in sp_sumber(pr):
        daftar = per_file.get(s["rel"], {})
        if not daftar and not tl_nama:
            continue
        try:
            src, (polos, enk, ent), lok = _sp_siapkan(s)
        except Exception:
            continue
        src2 = bytearray(src)
        tambah = bytearray()
        nomor = _u32(polos, 12)
        cache = {}
        for off, j in lok:
            a = _u32(src, off)
            if a not in ent:
                continue
            t = _sp_dec(ent[a][1])
            if j == "N":
                baru = tl_nama.get(t.strip())
            else:
                e = daftar.get(f"{j}{off:x}")
                baru = terjemahan_valid(e, KODE_SOFTPAL, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is None or baru == t:
                continue
            if baru not in cache:
                cache[baru] = len(polos) + len(tambah)
                tambah += struct.pack("<I", nomor) + teks_sjis_aman(baru.replace("\n", "<br>")).encode("cp932", "replace") + b"\0"
                nomor += 1
            struct.pack_into("<I", src2, off, (_u32(src, off) & 0xF0000000) | cache[baru])
        if not cache:
            continue
        tx = bytearray(polos + tambah)
        struct.pack_into("<I", tx, 12, nomor)
        tx = sp_enk(bytes(tx)) if enk else bytes(tx)
        baru_f = {"script.src": bytes(src2), "text.dat": tx}
        if s["pac"] is None:
            for k, d in baru_f.items():
                tulis_atomik(s["file"][k][0], d)
        else:
            tmp = s["pac"] + ".sementara"
            shutil.copyfile(s["src"], tmp)
            with open(tmp, "r+b") as o:
                for k, d in baru_f.items():
                    o.seek(0, 2)
                    pos = o.tell()
                    o.write(d)
                    o.seek(s["file"][k][0])
                    o.write(struct.pack("<II", len(d), pos))
            os.replace(tmp, s["pac"])
        n += 1
        print(f"  {s['rel']}: {len(cache)} string baru ditambahkan ke TEXT.DAT (asli aman di _asli/).")
    return n

# ---------------------------------------------------------- AGE / Eushully (SYS4 .BIN di dalam .ALF)
# Skrip "SYS4": kepala 0x3C byte (3 tabel alamat: jumlah + alamat), instruksi u32 + operand (tipe u32, nilai u32).
# Alamat = (offset - 0x3C) / 4. String: operand tipe 2 -> kolam string di ujung kode (byte XOR 0xFF, NUL,
# rata 4 byte). Pesan = rangkaian Print(0, str) / PrintNewline / PrintFurigana -> satu kalimat; nama langsung =
# Print(2, str); nama tokoh global di CHINIT.BIN (MovString). Tabel jumlah operand & operand alamat mengikuti
# riset VNTranslationTools (MIT, (c) arcusmaximus). Inject: grup pesan dirakit ulang, kolam string dibangun ulang,
# semua alamat (lompatan, panggilan, tabel alamat, array) dihitung ulang. Arsip .ALF: data baru ditambahkan di ujung,
# indeks SYS4INI/SYS5INI.BIN diperbarui (LZSS literal).
KODE_AGE = re.compile(r"\[[^\[\]/\n]+/[^\[\]/\n]+\]")
_AGE_TABEL = (
    "1:0 2:0 3:1 4:2 5:0 6:2 7:1 8:1 9:0 a:2 b:11 c:0 d:4 e:12 f:1 10:4 11:9 12:1 13:4 14:0 15:5 16:2 17:2 1e:8 "
    "1f:12 20:6 21:2 22:2 23:2 24:2 25:3 26:4 27:4 28:4 2a:4 2b:5 2c:5 2d:12 2e:5 2f:4 30:5 31:4 32:10 33:6 34:12 "
    "35:11 36:3 37:11 38:12 50:3 51:3 52:3 53:3 54:3 55:2 56:3 57:3 58:3 59:3 5a:3 5b:3 5c:3 5d:3 5e:3 5f:3 60:2 "
    "61:3 62:3 63:2 64:2 65:2 66:3 67:3 68:3 69:3 6a:3 6b:3 6c:2 6d:0 6e:2 6f:1 70:5 71:1 72:1 73:10 74:1 75:1 76:1 "
    "77:1 78:1 79:3 7a:3 7b:2 7c:0 7d:2 7e:1 7f:1 80:1 81:1 82:5 83:3 84:1 85:0 86:1 87:0 88:1 89:4 8a:6 8b:1 8c:1 "
    "8d:2 8e:1 8f:1 90:7 91:1 92:2 93:0 94:0 95:2 96:0 97:5 a0:3 a1:0 a2:2 a3:2 aa:2 ab:2 ac:9 ad:0 ae:0 af:0 b0:1 "
    "b1:1 b2:2 b3:0 b4:2 b5:1 b6:1 b7:1 b8:0 b9:1 ba:1 bb:1 bc:1 bd:1 be:1 bf:1 c0:1 c1:0 c2:2 c3:1 c4:1 c5:2 c6:2 "
    "c7:2 c8:1 c9:0 ca:0 cb:1 cc:2 cd:0 ce:3 cf:0 d0:1 d1:0 d2:1 d3:0 d4:4 d5:1 d6:6 d7:1 d8:2 d9:0 da:6 fa:0 fb:2 "
    "fc:0 fd:2 fe:1 ff:0 100:0 101:0 102:3 103:1 104:0 105:1 106:1 107:2 108:1 109:2 10a:2 10b:2 10c:2 10d:1 10e:2 "
    "10f:1 12c:5 12d:7 12e:8 12f:4 130:1 131:1 132:1 133:2 134:3 135:2 136:2 137:1 138:2 139:3 13a:6 13b:7 13c:1 "
    "13d:3 13e:2 13f:3 140:4 141:1 142:1 143:0 144:2 145:1 146:1 147:6 148:1 149:1 14a:7 14b:1 14c:2 14d:6 190:2 "
    "191:2 192:2 193:3 194:3 195:3 196:3 197:1 198:3 199:0 19a:1 19b:0 19c:0 19d:2 19e:2 19f:2 1a0:9 1a1:2 1a2:1 "
    "1a3:1 1a4:2 1a5:1 1a6:2 1a7:1 1a8:0 1a9:1 1aa:1 1ab:2 1ac:3 1ad:0 1ae:3 1af:3 1b0:3 1b1:1 1b2:1 1b3:0 1b4:0 "
    "1b5:1 1b6:1 1b7:1 1b8:2 1b9:2 1ba:2 1bb:1 1bc:0 1bd:1 1be:2 1bf:0 1c0:1 1c1:3 1c2:2 1c3:2 1c4:1 1c5:4 1c6:2 "
    "1c7:1 1c8:2 1c9:3 1ca:1 1cb:1 1cc:1 1cd:2 1ce:1 1cf:1 1d0:3 1d1:5 1d2:2 1d3:5 1d4:4 1d5:0 1d6:2 1d7:2 1d8:3 "
    "1d9:2 1f4:0 1f5:0 1f6:0 1f7:2 1f8:4 1f9:3 1fa:1 1fb:8 1fc:1 1fd:4 1fe:5 1ff:4 200:1 201:1 202:5 203:4 204:4 "
    "205:6 206:7 207:8 208:3 209:5 20a:1 20b:7 20c:0 20d:1 20e:0 20f:3 210:1 211:1 212:2 213:3 214:2 215:2 216:2 "
    "217:4 218:4 219:4 21a:4 21b:1 21c:0 21d:2 21e:6 21f:7 220:6 221:4 222:2 223:8 224:0 225:2 226:5 227:6 228:5 "
    "229:5 22a:3 22b:4 22c:3 22d:5 22e:6 22f:5 230:1 231:4 232:4 233:5 234:5 235:5 236:4 237:2 238:1 239:6 23a:2 "
    "23b:7 23c:0 23d:0 23e:2 23f:2 240:4 241:5 242:2 243:0 244:0 245:2 246:2 247:1 248:1 249:3 24a:3 24d:12 24e:1 "
    "24f:10 250:10 251:12 252:1 253:2 254:5 256:5 257:5 258:2 259:0 25a:1 25b:1 25c:8 25d:3 25e:5 25f:4 260:4 261:1 "
    "2bc:11 2bd:1 2be:1 2bf:3 2c0:3 2c1:1 2c2:6 2c3:2 2c4:0 2c5:2 2c6:2 2c7:4 2c8:4 2c9:3 2cc:1 2cd:1 2ce:1 2cf:1 "
    "2d0:3 2d1:3 2d2:3 2d3:3 2d5:2 2d7:2 2d8:3 2d9:2 2da:8 2db:1 2dc:1 2dd:2 2de:2 2df:3 2e0:3 2e1:3 2e2:3 2e3:3 "
    "2e4:3 2e5:1 2e6:2 2e7:2 2e8:1 2e9:1 2ea:1 2eb:1 2ec:2 2ee:1 2ef:11 2f0:9 2f1:7 2f2:6 2f3:6 2f4:3 2f5:4 2f6:1 "
    "2f7:1 2f8:2 2f9:7 2fa:1 2fb:1 2fc:5 2fd:6 2fe:1 2ff:2 300:3 301:1 302:2 303:3 304:0 305:0 306:1 307:1 308:1 "
    "30a:2 320:10 321:3 322:4 323:5 324:0 325:2 326:4 327:1 328:3 329:2 32a:1 32b:0 32c:6 32d:2 32e:11 32f:1 330:2 "
    "332:4 334:1 335:4 337:4 33b:4 33d:3 33e:5 33f:3 340:1 341:2 342:1 344:2 345:3 349:4 34d:6 34e:4 352:3 "
)
_AGE_N = {int(a, 16): int(b) for a, b in (x.split(":") for x in "".join(_AGE_TABEL).split())}
_AGE_ALAMAT = {0x64: (1,), 0x7B: (0, 1), 0x8C: (0,), 0x8D: (1,), 0x8F: (0,), 0x90: (4, 5, 6), 0x92: (1,), 0x95: (1,),
               0xA0: (1, 2), 0xA2: (1,), 0xA3: (1,), 0xCC: (1,), 0xCE: (1, 2), 0xD4: (2,), 0xD5: (0,), 0xD6: (4,),
               0xFB: (1,), 0x102: (2,)}
_AGE_GANTI = {b"\xf0\x40": b"\x81\x63", b"\xf0\x41": b"\x81\x5c", b"\xf0\x42": b"\x81\x5c", b"\xf0\x43": b"\x81\x5c"}


def _age_off(a):
    return 0x3C + 4 * a


def age_baca(d):
    """-> dict(ins[(off, op, [(tipe, nilai, pos_nilai)])], kolam=(awal, akhir), tabel[(pos_jumlah, off, n)]) atau None."""
    if len(d) < 0x3C or d[:4] != b"SYS4" or _u32(d, 0x20) != 0x1C:
        return None
    tabel = []
    for k in range(3):
        n, a = struct.unpack_from("<Ii", d, 0x24 + 8 * k)
        tabel.append((0x24 + 8 * k, _age_off(a) if a >= 0 else -1, n))
    batas = tabel[0][1] if tabel[0][1] > 0 else len(d)
    ins, p, s_min, arr = [], 0x3C, batas, []
    while p < min(batas, s_min):
        op = _u32(d, p)
        if op not in _AGE_N:
            raise ValueError(f"opcode AGE tak dikenal 0x{op:x} di 0x{p:x}")
        n = _AGE_N[op]
        opr = [(_u32(d, p + 4 + 8 * k), struct.unpack_from("<i", d, p + 8 + 8 * k)[0], p + 8 + 8 * k) for k in range(n)]
        for k, (t, v, _q) in enumerate(opr):
            if t == 2 and v >= 0:
                s_min = min(s_min, _age_off(v))
            elif op == 0x64 and k == 1 and v >= 0:
                arr.append(_age_off(v))
        ins.append((p, op, opr))
        p += 4 + 8 * n
    akhir = min([batas] + [a for a in arr if a >= s_min])
    return {"d": d, "ins": ins, "kolam": (p, akhir), "tabel": tabel}


def age_str(d, a):
    o = _age_off(a)
    z = o
    while z < len(d) and d[z] != 0xFF:
        z += 1
    b = bytes(c ^ 0xFF for c in d[o:z])
    for k, v in _AGE_GANTI.items():
        b = b.replace(k, v)
    return b.decode("cp932", "replace")


def _age_cocok(o, t, v):
    return o[0] == t and o[1] == v


def age_teks(m):
    """-> [(kunci, jenis, teks, [indeks instruksi])]; jenis M=pesan, N=nama langsung, C=nama CHINIT, L=lainnya."""
    d, ins = m["d"], m["ins"]
    out, i = [], 0
    while i < len(ins):
        off, op, opr = ins[i]
        if (op == 0x6E and opr and _age_cocok(opr[0], 0, 0)) or op in (0x6F, 0x196):
            j, teks = i, ""
            while j < len(ins):
                _o, op2, o2 = ins[j]
                if op2 == 0x6E and o2 and _age_cocok(o2[0], 0, 0) and o2[1][0] == 2:
                    teks += age_str(d, o2[1][1])
                elif op2 == 0x6F:
                    teks += "\n"
                elif op2 == 0x196 and len(o2) >= 3 and o2[1][0] == 2 and o2[2][0] == 2:
                    teks += f"[{age_str(d, o2[1][1])}/{age_str(d, o2[2][1])}]"
                else:
                    break
                j += 1
            if j == i:
                j = i + 1
            if teks.strip("\n"):
                out.append((f"M{off:x}", "M", teks, list(range(i, j))))
            i = j
            continue
        if op == 0x6E and len(opr) >= 2 and _age_cocok(opr[0], 0, 2) and opr[1][0] == 2:
            out.append((f"N{off:x}", "N", age_str(d, opr[1][1]), [i]))
        elif op == 0x192 and len(opr) >= 2 and opr[0][0] == 5 and opr[1][0] == 2:
            out.append((f"C{off:x}", "C", age_str(d, opr[1][1]), [i]))
        else:
            for k, (t, v, _q) in enumerate(opr):
                if t == 2 and v >= 0:
                    s = age_str(d, v)
                    if JP.search(s) and not re.search(r"[\\/:.]|_[A-Za-z0-9]", s):
                        out.append((f"L{off:x}:{k}", "L", s, [i]))
        i += 1
    return out


def _age_rakit(op, opr):
    return struct.pack("<I", op) + b"".join(struct.pack("<Ii", t, v) for t, v in opr)


def age_tulis(m, ganti):
    """ganti: {kunci: teks_baru} (kunci dari age_teks) -> skrip baru."""
    d, ins = m["d"], m["ins"]
    kolam0, kolam1 = m["kolam"]
    teks = {k: (j, t, idx) for k, j, t, idx in age_teks(m)}
    pengganti, hapus = {}, set()
    for k, baru in ganti.items():
        if k not in teks:
            continue
        j, _t, idx = teks[k]
        if j == "M":
            seq = []
            for b, ln in enumerate(baru.split("\n")):
                if b:
                    seq.append((0x6F, [(0, 0)]))
                pos = 0
                for r in re.finditer(r"\[([^\[\]/]+)/([^\[\]/]+)\]", ln):
                    if pos < r.start():
                        seq.append((0x6E, [(0, 0), (2, ln[pos:r.start()])]))
                    seq.append((0x196, [(0, 0), (2, r.group(1)), (2, r.group(2))]))
                    pos = r.end()
                if pos < len(ln):
                    seq.append((0x6E, [(0, 0), (2, ln[pos:])]))
            pengganti[idx[0]] = seq
            hapus.update(idx[1:])
        else:
            i0 = idx[0]
            _o, op, opr = ins[i0]
            cur = pengganti.get(i0) or [(op, [(t, age_str(d, v) if t == 2 and v >= 0 else v) for t, v, _q in opr])]
            kk = int(k.split(":")[1]) if j == "L" else 1
            cur[0][1][kk] = (2, baru)
            pengganti[i0] = cur
    # rakit kode baru
    out = bytearray(d[:0x3C])
    peta, str_pos, alamat_pos = {}, [], []
    for i, (off, op, opr) in enumerate(ins):
        peta[off] = len(out)
        if i in hapus:
            continue
        if i in pengganti:
            for op2, o2 in pengganti[i]:
                p0 = len(out)
                out += struct.pack("<I", op2)
                for k, (t, v) in enumerate(o2):
                    out += struct.pack("<I", t)
                    if t == 2:
                        str_pos.append((len(out), v if isinstance(v, str) else age_str(d, v)))
                        out += b"\0\0\0\0"
                    else:
                        out += struct.pack("<i", v)
                        if k in _AGE_ALAMAT.get(op2, ()) and v >= 0:
                            alamat_pos.append((len(out) - 4, v))
            continue
        out += d[off:off + 4 + 8 * len(opr)]
        for k, (t, v, q) in enumerate(opr):
            pos = peta[off] + (q - off)
            if t == 2 and v >= 0:
                str_pos.append((pos, age_str(d, v)))
            elif (k in _AGE_ALAMAT.get(op, ()) or (op == 0x64 and k == 1)) and v >= 0:
                alamat_pos.append((pos, v))
    peta[kolam0] = len(out)
    # kolam string baru
    kolam_baru, rel = bytearray(), {}
    for pos, s in str_pos:
        if s not in rel:
            b = teks_sjis_aman(s).encode("cp932", "replace") + b"\0"
            b += b"\0" * (-len(b) % 4)
            rel[s] = len(kolam_baru) // 4
            kolam_baru += bytes(c ^ 0xFF for c in b)
    dasar = (len(out) - 0x3C) // 4
    for pos, s in str_pos:
        struct.pack_into("<i", out, pos, dasar + rel[s])
    out += kolam_baru
    geser = len(out) - kolam1
    ekor0 = len(out)
    out += d[kolam1:]

    def pindah(a):
        o = _age_off(a)
        if o >= kolam1:
            return (o + geser - 0x3C) // 4
        if o in peta:
            return (peta[o] - 0x3C) // 4
        raise ValueError(f"alamat AGE ke tengah instruksi/kolam (0x{o:x})")
    for pos, v in alamat_pos:
        struct.pack_into("<i", out, pos, pindah(v))
    for pj, o, n in m["tabel"]:
        a = struct.unpack_from("<i", d, pj + 4)[0]
        if a >= 0:
            struct.pack_into("<i", out, pj + 4, pindah(a))
        if o >= kolam1:
            for k in range(n):
                q = o + 4 * k
                v = struct.unpack_from("<i", d, q)[0]
                if v >= 0:
                    struct.pack_into("<i", out, q + geser, pindah(v))
    return bytes(out)


# ----- arsip ALF + indeks SYS4INI.BIN / SYS5INI.BIN
def _age_lzss(d, off, n):
    out = bytearray()
    fr = bytearray(0x1000)
    fp = 0xFEE
    i, akhir = off, min(len(d), off + n)
    while i < akhir:
        c = d[i]
        i += 1
        for b in range(8):
            if i >= akhir:
                break
            if c >> b & 1:
                v = d[i]
                i += 1
                out.append(v)
                fr[fp & 0xFFF] = v
                fp += 1
            else:
                if i + 2 > akhir:
                    break
                lo, hi = d[i], d[i + 1]
                i += 2
                o, ln = lo | (hi & 0xF0) << 4, (hi & 0xF) + 3
                for k in range(ln):
                    v = fr[(o + k) & 0xFFF]
                    out.append(v)
                    fr[fp & 0xFFF] = v
                    fp += 1
    return bytes(out)


def _age_lzss_literal(d):
    out = bytearray()
    for i in range(0, len(d), 8):
        blk = d[i:i + 8]
        out.append((1 << len(blk)) - 1)
        out += blk
    return bytes(out)


def age_indeks(path):
    """-> (kepala_off, isi_indeks, arsip[], rekaman[(nama, id_arsip, off, ukuran, pos_rekaman)]) atau None."""
    try:
        d = _baca(path, "rb")
    except OSError:
        return None
    t = d[1:4]
    if d[:1] != b"S" or t not in (b"4IC", b"5IC", b"3IC", b"4AC", b"5AC"):
        return None
    ho = 0x114 if t in (b"4AC", b"5AC") else 0x134
    if len(d) < ho + 4:
        return None
    idx = _age_lzss(d, ho + 4, _u32(d, ho))
    try:
        na = _u32(idx, 0)
        arsip = [idx[4 + i * 0x100:4 + (i + 1) * 0x100].split(b"\0")[0].decode("cp932", "replace") for i in range(na)]
        p = 4 + na * 0x100
        fc = _u32(idx, p)
        p += 4
        rek = []
        for i in range(fc):
            r = p + i * 0x50
            nm = idx[r:r + 0x40].split(b"\0")[0].decode("cp932", "replace")
            aid, _no, off, uk = struct.unpack_from("<iiII", idx, r + 0x40)
            rek.append((nm, aid, off, uk, r))
    except (struct.error, IndexError):
        return None
    return ho, d, idx, arsip, rek


def age_cek(d, isi):
    low = {f.lower() for f in isi}
    if ({"sys4ini.bin", "sys5ini.bin"} & low) and any(f.endswith(".alf") for f in low):
        return True
    for f in isi:
        if f.lower().endswith(".bin") and f.lower() not in ("sys4ini.bin", "sys5ini.bin"):
            try:
                with open(os.path.join(d, f), "rb") as h:
                    if h.read(4) == b"SYS4":
                        return True
            except OSError:
                pass
    return False


def age_sumber(pr):
    """-> [(rel, jenis('lepas'|'alf'), path, path_bersih, nama, data)] + info indeks."""
    out = []
    low = {f.lower(): f for f in os.listdir(pr.root)}
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if f.lower().endswith(".bin") and f.lower() not in ("sys4ini.bin", "sys5ini.bin") and os.path.isfile(p):
            with open(p, "rb") as h:
                if h.read(4) != b"SYS4":
                    continue
            src = pr.cadangkan(p)
            out.append((f, "lepas", p, src, f, _baca(src, "rb")))
    nm_idx = low.get("sys5ini.bin") or low.get("sys4ini.bin")
    if nm_idx:
        pi = os.path.join(pr.root, nm_idx)
        r = age_indeks(pr.cadangkan(pi))
        if r:
            _ho, _d, _idx, arsip, rek = r
            buka = {}
            for nm, aid, off, uk, _r in rek:
                if nm == "@" or not nm.lower().endswith(".bin") or not 0 <= aid < len(arsip):
                    continue
                an = low.get(arsip[aid].lower())
                if not an:
                    continue
                pa = os.path.join(pr.root, an)
                if pa not in buka:
                    buka[pa] = pr.cadangkan(pa)
                with open(buka[pa], "rb") as h:
                    h.seek(off)
                    b = h.read(uk)
                if b[:4] == b"SYS4":
                    out.append((f"{an}/{nm}", "alf", pa, buka[pa], nm, b))
    return out


def age_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _j, _p, _s, _n, d in age_sumber(pr):
        try:
            m = age_baca(d)
        except ValueError as ex:
            print(f"[SKIP] {rel}: {ex}")
            continue
        if not m:
            continue
        nm_aktif = None
        chinit = rel.lower().endswith("chinit.bin")
        for k, j, t, _idx in age_teks(m):
            if j == "C" and not chinit:
                j = "L"
            if j in ("N", "C"):
                nm_aktif = t.strip() or None
                if nm_aktif and nm_aktif not in nama_ada and JP.search(nm_aktif):
                    nama_ada[nm_aktif] = entri("nama tokoh", f"nama:{nm_aktif}", nm_aktif, "nama")
                continue
            if not t.strip() or not JP.search(t):
                continue
            e = entri(rel, k, t.strip("\n"), "dialog" if j == "M" else "lainnya")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def age_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_AGE, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_alf, n = {}, 0
    for rel, jenis, p, src, nm, d in age_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        try:
            m = age_baca(d)
        except ValueError:
            continue
        if not m:
            continue
        ganti = {}
        chinit = rel.lower().endswith("chinit.bin")
        for k, j, t, _idx in age_teks(m):
            if j == "C" and not chinit:
                j = "L"
            if j in ("N", "C"):
                baru = tl_nama.get(t.strip())
            else:
                e = daftar.get(k)
                baru = terjemahan_valid(e, KODE_AGE, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
                    baru = baru.replace("\r", "")
            if baru is not None and baru != t:
                ganti[k] = baru
        if not ganti:
            continue
        try:
            data = age_tulis(m, ganti)
        except ValueError as ex:
            print(f"[SKIP] {rel}: {ex}")
            continue
        if jenis == "lepas":
            tulis_atomik(p, data)
            n += 1
        else:
            per_alf.setdefault((p, src), {})[nm] = data
    if per_alf:
        low = {f.lower(): f for f in os.listdir(pr.root)}
        pi = os.path.join(pr.root, low.get("sys5ini.bin") or low.get("sys4ini.bin"))
        ho, dk, idx, arsip, rek = age_indeks(pr.cadangkan(pi))
        idx = bytearray(idx)
        for (p, src), baru in per_alf.items():
            aid = [i for i, a in enumerate(arsip) if a.lower() == os.path.basename(p).lower()]
            tmp = p + ".sementara"
            shutil.copyfile(src, tmp)
            with open(tmp, "r+b") as o:
                for nm, a, _off, _uk, r in rek:
                    if a in aid and nm in baru:
                        o.seek(0, 2)
                        pos = o.tell()
                        o.write(baru[nm])
                        struct.pack_into("<II", idx, r + 0x48, pos, len(baru[nm]))
            os.replace(tmp, p)
            n += len(baru)
            print(f"  {os.path.basename(p)}: {len(baru)} skrip diperbarui (asli aman di _asli/).")
        pk = _age_lzss_literal(bytes(idx))
        tulis_atomik(pi, dk[:ho] + struct.pack("<I", len(pk)) + pk)
        print(f"  {os.path.basename(pi)}: indeks diperbarui.")
    return n

# ---------------------------------------------------------- Escu:de (ESCR1_00 di dalam *.bin "ESC-ARC2")
# Skrip: "ESCR1_00", u32 n, u32 offset[n], u32 ukuran VM, VM, u32 ?, n string NUL. Kode merujuk string lewat
# NOMOR -> panjang bebas. Byte 0xA0.. dipakai game sebagai glif (　。「」、…をぁ…ん゛゜). "<r>" = baris baru.
# Arsip: indeks u32 di-XOR aliran kunci; isi "acp" = LZW (9..24 bit, MSB). Inject: data baru (LZW literal)
# ditambahkan di ujung arsip, entri indeks dienkripsi ulang dengan aliran kunci yang sama.
KODE_ESCUDE = re.compile(r"<[^<>\n]{1,20}>")
_ESC_KANA = "！？　。「」、…をぁぃぅぇぉゃゅょっーあいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわん゛゜"
_ESC_MAJU = {0xA0 + i - 2: _ESC_KANA[i] for i in range(2, len(_ESC_KANA))}
_ESC_BALIK = {v: k for k, v in _ESC_MAJU.items()}


def esc_dek(b):
    out, i = [], 0
    while i < len(b):
        v = b[i]
        if (0x81 <= v <= 0x9F or 0xE0 <= v <= 0xFC) and i + 1 < len(b):
            out.append(b[i:i + 2].decode("cp932", "replace"))
            i += 2
        else:
            out.append(_ESC_MAJU.get(v) or b[i:i + 1].decode("cp932", "replace"))
            i += 1
    return "".join(out).replace("<r>", "\n")


def esc_enk(s):
    s = teks_sjis_aman(s.replace("\r\n", "\n").replace("\n", "<r>"))
    return b"".join(bytes([_ESC_BALIK[c]]) if c in _ESC_BALIK else c.encode("cp932", "replace") for c in s)


def esc_urai(d):
    if d[:8] != b"ESCR1_00":
        return None
    n = _u32(d, 8)
    p = 12 + 4 * n
    vm = _u32(d, p)
    p += 4
    kepala = d[p:p + vm + 4]
    p += vm + 4
    st = []
    for _ in range(n):
        z = d.index(b"\0", p)
        st.append(d[p:z])
        p = z + 1
    return kepala, st


def esc_tulis(kepala, st):
    out = bytearray(b"ESCR1_00" + struct.pack("<I", len(st)))
    o = 0
    for s in st:
        out += struct.pack("<I", o)
        o += len(s) + 1
    out += struct.pack("<I", len(kepala) - 4) + kepala
    for s in st:
        out += s + b"\0"
    return bytes(out)


def _esc_layak(s):
    return bool(JP.search(s)) and not re.search(r"[A-Za-z0-9_]+[\\/][A-Za-z0-9_]|\.[A-Za-z0-9]{2,4}$", s)


class _EscKunci:
    def __init__(self, k):
        self.k = k & 0xFFFFFFFF

    def lanjut(self):
        k = self.k ^ 0x65AC9365
        k ^= ((((k >> 1) ^ k) >> 3) ^ ((((k << 1) & 0xFFFFFFFF) ^ k) << 3)) & 0xFFFFFFFF
        self.k = k & 0xFFFFFFFF
        return self.k


def esc_arc_indeks(path):
    """-> [(nama, off, ukuran, pos_off_di_indeks, kunci_off, kunci_ukuran)] atau None."""
    try:
        with open(path, "rb") as h:
            k = h.read(0x14)
            if k[:8] != b"ESC-ARC2":
                return None
            ks = _EscKunci(_u32(k, 8))
            n = _u32(k, 0xC) ^ ks.lanjut()
            if not 0 < n < 500000:
                return None
            ks.lanjut()
            h.seek(0x14)
            tb = h.read(12 * n)
            dasar = 0x14 + 12 * n
            h.seek(dasar)
            nb = h.read(1 << 20)
            out = []
            for i in range(n):
                no = _u32(tb, 12 * i) ^ ks.lanjut()
                k_off = ks.lanjut()
                off = _u32(tb, 12 * i + 4) ^ k_off
                k_uk = ks.lanjut()
                uk = _u32(tb, 12 * i + 8) ^ k_uk
                if no >= len(nb):
                    return None
                nm = nb[no:nb.index(b"\0", no)].decode("cp932", "replace").replace("\\", "/")
                out.append((nm, off, uk, 0x14 + 12 * i + 4, k_off, k_uk))
            return out
    except (OSError, ValueError, struct.error):
        return None


def esc_lzw_buka(d):
    if d[:3] != b"acp":
        return d
    uk = int.from_bytes(d[4:8], "big")
    out = bytearray()
    bit = 64
    kamus = []
    lebar = 9
    total = len(d) * 8

    def ambil(n):
        nonlocal bit
        if bit + n > total:
            raise ValueError("data LZW habis")
        v = 0
        for _ in range(n):
            v = v << 1 | (d[bit >> 3] >> (7 - (bit & 7)) & 1)
            bit += 1
        return v
    while len(out) < uk:
        t = ambil(lebar)
        if t == 0x100:
            break
        if t == 0x101:
            lebar += 1
            continue
        if t == 0x102:
            lebar, kamus = 9, []
            continue
        kamus.append(len(out))
        if t < 0x100:
            out.append(t)
        else:
            t -= 0x103
            if t < 0 or t + 1 >= len(kamus):
                raise ValueError("token LZW rusak")
            s = kamus[t]
            n = min(uk - len(out), kamus[t + 1] - s + 1)
            for k in range(n):
                out.append(out[s + k])
    return bytes(out)


def esc_lzw_literal(d):
    bits, nb, out = 0, 0, bytearray()

    def taruh(v):
        nonlocal bits, nb
        bits = (bits << 9) | v
        nb += 9
        while nb >= 8:
            out.append((bits >> (nb - 8)) & 0xFF)
            nb -= 8
        bits &= (1 << nb) - 1
    for i, c in enumerate(d):
        if i and i % 0x4000 == 0:
            taruh(0x102)
        taruh(c)
    taruh(0x100)
    if nb:
        out.append((bits << (8 - nb)) & 0xFF)
    return b"acp\0" + len(d).to_bytes(4, "big") + bytes(out)


def esc_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".bin"):
            ent = esc_arc_indeks(os.path.join(d, f))
            if ent and any(e[0].lower().endswith(".bin") for e in ent):
                return True
    return False


def esc_sumber(pr):
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".bin") or os.path.abspath(p) in dibuat:
            continue
        if not esc_arc_indeks(p):
            continue
        src = pr.cadangkan(p)
        with open(src, "rb") as h:
            for nm, off, uk, *_ in esc_arc_indeks(src):
                h.seek(off)
                try:
                    b = esc_lzw_buka(h.read(uk))
                except ValueError:
                    continue
                if b[:8] == b"ESCR1_00":
                    out.append((f"{f}/{nm}", p, src, nm, b))
    return out


def esc_ekstrak(pr):
    entries = []
    for rel, _p, _s, _n, d in esc_sumber(pr):
        r = esc_urai(d)
        if not r:
            continue
        for i, b in enumerate(r[1]):
            t = esc_dek(b)
            if _esc_layak(t):
                e = entri(rel, f"S{i}", t, "dialog")
                e["grup"] = rel
                entries.append(e)
    return entries


def esc_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, p, src, nm, d in esc_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        kepala, st = esc_urai(d)
        ubah = 0
        for i, b in enumerate(st):
            e = daftar.get(f"S{i}")
            baru = terjemahan_valid(e, KODE_ESCUDE, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
                if baru != esc_dek(b):
                    st[i] = esc_enk(baru)
                    ubah += 1
        if ubah:
            per_arc.setdefault((p, src), {})[nm] = esc_lzw_literal(esc_tulis(kepala, st))
    for (p, src), baru in per_arc.items():
        tmp = p + ".sementara"
        shutil.copyfile(src, tmp)
        with open(tmp, "r+b") as o:
            for nm, _off, _uk, pos, k_off, k_uk in esc_arc_indeks(src):
                if nm in baru:
                    o.seek(0, 2)
                    at = o.tell()
                    o.write(baru[nm])
                    o.seek(pos)
                    o.write(struct.pack("<II", at ^ k_off, len(baru[nm]) ^ k_uk))
        os.replace(tmp, p)
        print(f"  {os.path.basename(p)}: {len(baru)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(b) for b in per_arc.values())


# ---------------------------------------------------------- Yaneurao Itufuru (.scd "SCR\0")
# Arsip: kepala 0x10, indeks 16 byte/entri (nama[12] + offset relatif), seluruh isi setelah kepala XOR 0xA5;
# ukuran = selisih offset -> arsip dibangun ulang. Skrip tanpa kepala: instruksi u16; teks = 0x02 (diakhiri
# "\n") dan 0x1E, diikuti u16 panjang + string NUL. Hanya panjang string yang ditulis ulang.
KODE_ITUFURU = re.compile(r"\\[A-Za-z]")


def itu_indeks(path):
    try:
        uk_f = os.path.getsize(path)
        with open(path, "rb") as h:
            k = h.read(0x10)
            if k[:4] != b"SCR\0":
                return None
            n, pertama = _u32(k, 4), _u32(k, 8)
            if not 0 < n < 500000 or pertama < 0x10 + 16 * n or pertama > uk_f:
                return None
            idx = bytes(c ^ 0xA5 for c in h.read(16 * n))
    except OSError:
        return None
    nm = [idx[16 * i:16 * i + 12].split(b"\0")[0].decode("cp932", "replace") for i in range(n)]
    of = [_u32(idx, 16 * i + 12) for i in range(n)]
    out = []
    for i in range(n):
        nx = of[i + 1] if i + 1 < n else uk_f - pertama
        if nx < of[i]:
            return None
        out.append((nm[i], pertama + of[i], nx - of[i], idx[16 * i:16 * i + 12]))
    return k, out


def itu_pindai(d):
    """-> [(op, pos_panjang, panjang)] untuk instruksi teks 0x02 / 0x1E."""
    out, pos = [], 0
    while pos + 1 < len(d):
        op = d[pos] | d[pos + 1] << 8
        pos += 2
        if op in (0x02, 0x1E, 0x01, 0x13, 0x27) and pos + 2 <= len(d):
            lp = pos
            ln = d[pos] | d[pos + 1] << 8
            z = d.find(b"\0", pos + 2)
            if z < 0 or z - (pos + 2) + 1 != ln or ln < 3 or (op == 0x02 and d[z - 1] != 0x0A):
                pos = lp
                continue
            pos = z + 1
            if op in (0x02, 0x1E):
                out.append((op, lp, ln))
    return out


def itu_cek(d, isi):
    return any(f.lower().endswith(".scd") and itu_indeks(os.path.join(d, f)) for f in isi)


def itu_sumber(pr):
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".scd") or os.path.abspath(p) in dibuat or not itu_indeks(p):
            continue
        src = pr.cadangkan(p)
        _k, ent = itu_indeks(src)
        with open(src, "rb") as h:
            for nm, off, uk, _raw in ent:
                h.seek(off)
                b = bytes(c ^ 0xA5 for c in h.read(uk))
                if itu_pindai(b):
                    out.append((f"{f}/{nm}", p, src, nm, b))
    return out


def itu_ekstrak(pr):
    entries = []
    for rel, _p, _s, _n, d in itu_sumber(pr):
        for op, lp, ln in itu_pindai(d):
            t = d[lp + 2:lp + 1 + ln].decode("cp932", "replace")
            if t.strip() and JP.search(t):
                e = entri(rel, f"S{lp:x}", t.rstrip("\n"), "dialog")
                e["grup"] = rel
                entries.append(e)
    return entries


def itu_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, p, src, nm, d in itu_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        out, lama, ubah = bytearray(), 0, 0
        for op, lp, ln in itu_pindai(d):
            e = daftar.get(f"S{lp:x}")
            baru = terjemahan_valid(e, KODE_ITUFURU, lap) if e else None
            if baru is None:
                continue
            lap.dipakai += 1
            if op == 0x02:
                baru = baru.rstrip("\n") + "\n"
            b = teks_sjis_aman(baru).encode("cp932", "replace")
            if len(b) + 1 > 0xFFFF or b == d[lp + 2:lp + 1 + ln]:
                continue
            out += d[lama:lp] + struct.pack("<H", len(b) + 1) + b + b"\0"
            lama = lp + 2 + ln
            ubah += 1
        if ubah:
            out += d[lama:]
            per_arc.setdefault((p, src), {})[nm] = bytes(out)
    for (p, src), baru in per_arc.items():
        k, ent = itu_indeks(src)
        n = len(ent)
        pertama = _u32(k, 8)
        idx, data, o = bytearray(), bytearray(), 0
        with open(src, "rb") as h:
            for nm, off, uk, raw in ent:
                if nm in baru:
                    b = bytes(c ^ 0xA5 for c in baru[nm])
                else:
                    h.seek(off)
                    b = h.read(uk)
                idx += raw + struct.pack("<I", o)
                data += b
                o += len(b)
            h.seek(0x10 + 16 * n)
            sela = h.read(pertama - 0x10 - 16 * n)
        tulis_atomik(p, k + bytes(c ^ 0xA5 for c in idx) + sela + data)
        print(f"  {os.path.basename(p)}: {len(baru)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(b) for b in per_arc.values())


# ---------------------------------------------------------- EntisGLS / Cotopha (.csx lepas)
# "Entis\x1a" + "Cotopha Image file"; rekaman [id 8 byte][u64 panjang][isi]. String tampilan ada di seksi
# "conststr" (u32 n; tiap entri u32 panjang + UTF-16LE + u32 jumlah rujukan + rujukan). Kode memakai NOMOR
# string -> panjang bebas; hanya seksi conststr yang ditulis ulang.
KODE_ENTIS = re.compile(r"\\[A-Za-z]|<[^<>\n]{1,20}>")


def csx_rekaman(d):
    if d[:5] != b"Entis" or d[5] != 0x1A or d[0x10:0x22] != b"Cotopha Image file":
        return None
    out, p = [], 0x40
    while p + 16 <= len(d):
        if d[p:p + 8] == b"\0" * 8:
            break
        ln = struct.unpack_from("<Q", d, p + 8)[0]
        if p + 16 + ln > len(d):
            return None
        out.append((d[p:p + 8].rstrip(b"\0 ").decode("latin-1"), p, p + 16, ln))
        p += 16 + ln
    return out


def csx_string(d, r):
    _id, _p, b, ln = r
    n = _u32(d, b)
    q, st = b + 4, []
    for _ in range(n):
        k = _u32(d, q)
        s = d[q + 4:q + 4 + 2 * k].decode("utf-16-le", "replace")
        q += 4 + 2 * k
        rc = _u32(d, q)
        st.append([s, d[q:q + 4 + 4 * rc]])
        q += 4 + 4 * rc
    return st


def _csx_layak(s):
    return bool(JP.search(s)) and not re.search(r"[A-Za-z0-9_]+[\\/][A-Za-z0-9_]|\.[A-Za-z0-9]{2,4}$", s)


def csx_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".csx"):
            try:
                with open(os.path.join(d, f), "rb") as h:
                    if h.read(6) == b"Entis\x1a":
                        return True
            except OSError:
                pass
    return False


def csx_sumber(pr):
    out = []
    for root, dirs, files in os.walk(pr.root):
        if os.path.relpath(root, pr.root).count(os.sep) >= 2 or "_asli" in root or "_kerja" in root:
            dirs[:] = []
            continue
        for f in sorted(files):
            if f.lower().endswith(".csx"):
                p = os.path.join(root, f)
                src = pr.cadangkan(p)
                d = _baca(src, "rb")
                rk = csx_rekaman(d)
                if rk and any(r[0] == "conststr" for r in rk):
                    out.append((os.path.relpath(p, pr.root).replace(os.sep, "/"), p, d, rk))
    return out


def csx_ekstrak(pr):
    entries = []
    for rel, _p, d, rk in csx_sumber(pr):
        r = next(r for r in rk if r[0] == "conststr")
        for i, (s, _ref) in enumerate(csx_string(d, r)):
            if _csx_layak(s):
                e = entri(rel, f"S{i}", s, "dialog")
                e["grup"] = rel
                entries.append(e)
    return entries


def csx_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    n = 0
    for rel, p, d, rk in csx_sumber(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        r = next(r for r in rk if r[0] == "conststr")
        st, ubah = csx_string(d, r), 0
        for i, it in enumerate(st):
            e = daftar.get(f"S{i}")
            baru = terjemahan_valid(e, KODE_ENTIS, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
                if baru != it[0]:
                    it[0] = baru
                    ubah += 1
        if not ubah:
            continue
        isi = bytearray(struct.pack("<I", len(st)))
        for s, ref in st:
            b = s.encode("utf-16-le")
            isi += struct.pack("<I", len(b) // 2) + b + ref
        _id, pos, b0, ln = r
        tulis_atomik(p, d[:pos + 8] + struct.pack("<Q", len(isi)) + isi + d[b0 + ln:])
        n += 1
    return n


# ---------------------------------------------------------- NeXAS (Script.pac / .bin)
# Skrip: [kepala "VER" opsional], u32 n_init + 8n, u32 n_kode + kode (u32 op, u32 arg), u32 n_string, string
# (u32 panjang termasuk NUL + byte), ekor. Kode memakai NOMOR string -> panjang bebas. Pembicara: pola
# (0, nama) (5, 1) (0, pesan). Arsip "PAC\0": n, jenis kompresi (0 polos, 1 LZSS, 2 Huffman, 3 zlib,
# 4 zlib-atau-polos); indeks polos di 0xC atau Huffman di ujung arsip (byte dibalik ~).
KODE_NEXAS = re.compile(r"@v[A-Za-z0-9_]*\d|@[A-Za-z]")


def nx_urai(d):
    p = 0
    if d[:3] == b"VER":
        p = 9
        p += 4 + 4 * _u32(d, p)
    elif len(d) > 8 and d[0] == 9 and d[4:7] == b"VER":
        p = 13
        p += 4 + 4 * _u32(d, p)
    ni = _u32(d, p)
    if ni > len(d) // 8:
        return None
    p += 4 + 8 * ni
    nk = _u32(d, p)
    if nk > len(d) // 8:
        return None
    p += 4
    kode = [struct.unpack_from("<II", d, p + 8 * i) for i in range(nk)]
    p += 8 * nk
    kepala = d[:p]
    ns = _u32(d, p)
    p += 4
    if ns > len(d):
        return None
    st = []
    for _ in range(ns):
        ln = _u32(d, p)
        if ln == 0 or p + 4 + ln > len(d):
            return None
        st.append(d[p + 4:p + 3 + ln])
        p += 4 + ln
    return kepala, kode, st, d[p:]


def nx_enc(st):
    try:
        for b in st:
            b.decode("utf-8")
        if any(max(b, default=0) >= 0x80 for b in st):
            return "utf-8"
    except UnicodeDecodeError:
        pass
    return "cp932"


def _nx_aset(s):
    c = s.strip()
    if not c or not JP.search(c):
        return True
    return bool(re.search(r"\.(png|ogg|opus|wav|jpg|bmp|bin|dat|csv|txt|spm|fnt|ttf|ttc)$", c, re.I))


def nx_teks(kode, st, enc):
    """-> ([(i, teks)], {i_pesan: i_nama})"""
    pembicara = {}
    for i in range(len(kode) - 2):
        if kode[i + 1] == (5, 1) and kode[i][0] == 0 and kode[i + 2][0] == 0:
            a, b = kode[i][1], kode[i + 2][1]
            if a < len(st) and b < len(st):
                nm = st[a].decode(enc, "replace").strip()
                if nm and len(nm) <= 20 and not nm.startswith("@") and JP.search(nm):
                    pembicara[b] = a
    nama_idx = set(pembicara.values())
    out = []
    for i, b in enumerate(st):
        s = b.decode(enc, "replace")
        if i in nama_idx and i not in pembicara or _nx_aset(s):
            continue
        out.append((i, s))
    return out, pembicara


def _nx_huff_buka(src, n):
    bit = [0]

    def b1():
        i = bit[0]
        bit[0] += 1
        return src[i >> 3] >> (7 - (i & 7)) & 1

    def bn(k):
        v = 0
        for _ in range(k):
            v = v << 1 | b1()
        return v
    kiri, kanan, tok = {}, {}, [256]

    def pohon():
        if b1():
            v = tok[0]
            tok[0] += 1
            kiri[v] = pohon()
            kanan[v] = pohon()
            return v
        return bn(8)
    akar = pohon()
    out = bytearray()
    while len(out) < n:
        s = akar
        while s >= 256:
            s = kanan[s] if b1() else kiri[s]
        out.append(s)
    return bytes(out)


def _nx_huff_kemas(d):
    import heapq
    frek = Counter(d) or Counter({0: 1})
    hp = [(c, i, ("d", s)) for i, (s, c) in enumerate(frek.items())]
    if len(hp) == 1:
        hp.append((0, len(hp), ("d", (hp[0][2][1] + 1) & 0xFF)))
    heapq.heapify(hp)
    k = len(hp)
    while len(hp) > 1:
        a, b = heapq.heappop(hp), heapq.heappop(hp)
        heapq.heappush(hp, (a[0] + b[0], k, ("n", a[2], b[2])))
        k += 1
    kode, bits = {}, []

    def tulis(nd, pref):
        if nd[0] == "d":
            bits.append("0" + format(nd[1], "08b"))
            kode[nd[1]] = pref or "0"
        else:
            bits.append("1")
            tulis(nd[1], pref + "0")
            tulis(nd[2], pref + "1")
    tulis(hp[0][2], "")
    s = "".join(bits) + "".join(kode[c] for c in d)
    s += "0" * (-len(s) % 8)
    return int(s, 2).to_bytes(len(s) // 8, "big") if s else b""


def nx_pac_indeks(path):
    """-> (jenis, posisi('polos', nama_len)|('huff', awal_indeks), [(nama, off, asli, simpan)])"""
    try:
        uk_f = os.path.getsize(path)
        with open(path, "rb") as h:
            k = h.read(12)
            if k[:3] != b"PAC" or k[3] not in (0, 0x4B):
                return None
            n, jenis = _u32(k, 4), _u32(k, 8)
            if not 0 < n < 2000000 or jenis not in (0, 1, 2, 3, 4):
                return None
            for nl in (0x20, 0x40):
                es = nl + 12
                if 12 + n * es <= uk_f:
                    h.seek(12)
                    idx = h.read(n * es)
                    ok, out = True, []
                    for i in range(n):
                        nm = idx[i * es:i * es + nl].split(b"\0")[0]
                        off, asli, simpan = struct.unpack_from("<III", idx, i * es + nl)
                        if not nm.strip() or off + simpan > uk_f:
                            ok = False
                            break
                        out.append((nm.decode("cp932", "replace"), off, asli, simpan))
                    if ok and out and min(e[1] for e in out) >= 12 + n * es:
                        return jenis, ("polos", nl), out
            h.seek(uk_f - 4)
            isz = _u32(h.read(4), 0)
            if isz >= uk_f or isz > n * 0x4C * 2:
                return None
            h.seek(uk_f - 4 - isz)
            idx = _nx_huff_buka(bytes(c ^ 0xFF for c in h.read(isz)), n * 0x4C)
            out = []
            for i in range(n):
                nm = idx[i * 0x4C:i * 0x4C + 0x40].split(b"\0")[0]
                off, asli, simpan = struct.unpack_from("<III", idx, i * 0x4C + 0x40)
                if not nm.strip() or off + simpan > uk_f:
                    return None
                out.append((nm.decode("cp932", "replace"), off, asli, simpan))
            return jenis, ("huff", uk_f - 4 - isz), out
    except (OSError, struct.error, IndexError, KeyError):
        return None


def _nx_buka(jenis, b, asli):
    if jenis == 0 or (jenis == 4 and len(b) == asli):
        return b
    if jenis == 1:
        return _age_lzss(b, 0, len(b))[:asli]
    if jenis == 2:
        return _nx_huff_buka(b, asli)
    return zlib.decompress(b)


def _nx_kemas(jenis, b):
    if jenis in (0, 4):
        return b
    if jenis == 1:
        return _age_lzss_literal(b)
    if jenis == 2:
        return _nx_huff_kemas(b)
    return zlib.compress(b, 9)


def nx_cek(d, isi):
    for f in isi:
        if f.lower().endswith(".pac"):
            r = nx_pac_indeks(os.path.join(d, f))
            if r and any(e[0].lower().endswith(".bin") for e in r[2]):
                return True
    return False


def nx_sumber(pr):
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not f.lower().endswith(".pac") or os.path.abspath(p) in dibuat:
            continue
        r = nx_pac_indeks(p)
        if not r or not any(e[0].lower().endswith(".bin") for e in r[2]):
            continue
        src = pr.cadangkan(p)
        jenis, _pos, ent = nx_pac_indeks(src)
        with open(src, "rb") as h:
            for nm, off, asli, simpan in ent:
                if not nm.lower().endswith(".bin"):
                    continue
                h.seek(off)
                try:
                    b = _nx_buka(jenis, h.read(simpan), asli)
                    u = nx_urai(b)
                except Exception:
                    continue
                if u and u[2]:
                    out.append((f"{f}/{nm}", p, src, nm, u))
    return out


def nx_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _p, _s, _n, (_k, kode, st, _e) in nx_sumber(pr):
        enc = nx_enc(st)
        daftar, pemb = nx_teks(kode, st, enc)
        for i, s in daftar:
            e = entri(rel, f"S{i}", s, "dialog")
            if i in pemb:
                nm = st[pemb[i]].decode(enc, "replace").strip()
                e["pembicara"] = nm
                if nm not in nama_ada:
                    nama_ada[nm] = entri("nama tokoh", f"nama:{nm}", nm, "nama")
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def nx_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_NEXAS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc = {}
    for rel, p, src, nm, (kepala, kode, st, ekor) in nx_sumber(pr):
        daftar = per_file.get(rel, {})
        enc = nx_enc(st)
        st2, ubah = list(st), 0
        daftar_t, pemb = nx_teks(kode, st, enc)
        for i, s in daftar_t:
            e = daftar.get(f"S{i}")
            baru = terjemahan_valid(e, KODE_NEXAS, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
                if baru != s:
                    st2[i] = (teks_sjis_aman(baru) if enc == "cp932" else baru).encode(enc, "replace")
                    ubah += 1
        for i_nama in set(pemb.values()):
            nm_t = st[i_nama].decode(enc, "replace").strip()
            if nm_t in tl_nama:
                st2[i_nama] = (teks_sjis_aman(tl_nama[nm_t]) if enc == "cp932" else tl_nama[nm_t]).encode(enc, "replace")
                ubah += 1
        if ubah:
            b = bytearray(kepala + struct.pack("<I", len(st2)))
            for s in st2:
                b += struct.pack("<I", len(s) + 1) + s + b"\0"
            per_arc.setdefault((p, src), {})[nm] = bytes(b + ekor)
    for (p, src), baru in per_arc.items():
        jenis, (bentuk, x), ent = nx_pac_indeks(src)
        tmp = p + ".sementara"
        rek = []
        with open(src, "rb") as h, open(tmp, "wb") as o:
            batas = x if bentuk == "huff" else os.path.getsize(src)
            sisa = batas
            while sisa:
                blk = h.read(min(sisa, 1 << 20))
                if not blk:
                    break
                o.write(blk)
                sisa -= len(blk)
            for nm, off, asli, simpan in ent:
                if nm in baru:
                    b = _nx_kemas(jenis, baru[nm])
                    at = o.tell()
                    o.write(b)
                    rek.append((nm, at, len(baru[nm]), len(b)))
                else:
                    rek.append((nm, off, asli, simpan))
            if bentuk == "huff":
                idx = b"".join(n.encode("cp932", "replace").ljust(0x40, b"\0")[:0x40] + struct.pack("<III", a, b_, c)
                               for n, a, b_, c in rek)
                hz = bytes(c ^ 0xFF for c in _nx_huff_kemas(idx))
                o.write(hz + struct.pack("<I", len(hz)))
        if bentuk == "polos":
            with open(tmp, "r+b") as o:
                for i, (nm, a, b_, c) in enumerate(rek):
                    o.seek(12 + i * (x + 12) + x)
                    o.write(struct.pack("<III", a, b_, c))
        os.replace(tmp, p)
        print(f"  {os.path.basename(p)}: {len(baru)} skrip diperbarui (asli aman di _asli/).")
    return sum(len(b) for b in per_arc.values())


# ---------------------------------------------------------- HexenHaus (NORI .bin, lepas atau di data.arc "ARCC")
# Skrip "NORI": seluruh isi XOR 0x53; teks dicari setelah "_beginrp" (+16) per unit 2 byte, dipisah byte 0.
# Panjang teks TETAP (tidak ada tabel alamat yang diketahui) -> terjemahan diisi spasi atau dipotong di batas
# kata bila lebih panjang. ARCC: data mentah, skrip ditimpa di tempat (ukuran sama).
KODE_HEXEN = re.compile(r"\\[A-Za-z]")


def hx_pindai(d):
    """d = isi NORI yang sudah di-XOR 0x53. -> [(pos, panjang, teks)]. Pemisah = unit 2 byte yang berisi 0x53
    (byte 0 sebelum XOR); bila di byte pertama, 2 byte terakhir dibuang kecuali tanda tutup 」。』."""
    a = d.find(b"_beginrp")
    if a < 0:
        return []
    pos = a + 16
    out, s, mulai = [], bytearray(), pos

    def simpan():
        if len(s) > 2:
            try:
                out.append((mulai, len(s), bytes(s).decode("cp932")))
            except UnicodeDecodeError:
                pass

    def buang_ekor():
        if len(s) > 2:
            try:
                c = bytes(s[-2:]).decode("cp932")
            except UnicodeDecodeError:
                c = ""
            if c not in ("」", "。", "』"):
                del s[-2:]
    while pos + 1 < len(d):
        p0, p1 = d[pos], d[pos + 1]
        pos += 2
        if p0 == 0x53:
            buang_ekor()
            simpan()
            mulai, s = pos, bytearray()
        elif p1 == 0x53:
            simpan()
            mulai, s = pos, bytearray()
        else:
            s += bytes((p0, p1))
    if len(s) > 2:
        del s[-2:]
        simpan()
    return out


def hx_arcc(path):
    """-> [(nama, off_data, ukuran)] atau None."""
    try:
        d = _baca(path, "rb")
    except OSError:
        return None
    if d[:4] != b"ARCC" or len(d) < 0x40:
        return None
    try:
        n = _u32(d, 0x14)
        p = 0x2A
        if d[p:p + 4] != b"NAME":
            return None
        addr = struct.unpack_from("<Q", d, p + 4)[0]
        p += 0x0E
        p += 4 + 8 * n
        p += 4 + 8 * n
        if d[p:p + 4] != b"CINF":
            return None
        p += 4
        nama = []
        for _ in range(n):
            p += 6
            nl = struct.unpack_from("<H", d, p)[0]
            nama.append(bytes(c ^ 0x69 for c in d[p + 4:p + 4 + nl]).decode("cp932", "replace").replace("\\", "/"))
            p += 6 + nl
        if d[addr:addr + 4] != b"ADDR":
            return None
        addr += 4
        out = []
        for i in range(n):
            off = struct.unpack_from("<Q", d, addr + 2)[0]
            addr += 12
            if d[off:off + 4] == b"FILE":
                out.append((nama[i], off + 0x22, _u32(d, off + 0x18)))
        return out
    except (struct.error, IndexError):
        return None


def hx_cek(d, isi):
    for f in isi:
        p = os.path.join(d, f)
        if f.lower().endswith(".bin"):
            try:
                with open(p, "rb") as h:
                    if h.read(4) == b"NORI":
                        return True
            except OSError:
                pass
        if f.lower().endswith(".arc"):
            ent = hx_arcc(p)
            if ent:
                with open(p, "rb") as h:
                    for _n, off, uk in ent:
                        h.seek(off)
                        if h.read(4) == b"NORI":
                            return True
    return False


def hx_sumber(pr):
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if os.path.abspath(p) in dibuat or not os.path.isfile(p):
            continue
        if f.lower().endswith(".bin"):
            with open(p, "rb") as h:
                if h.read(4) == b"NORI":
                    src = pr.cadangkan(p)
                    out.append((f, p, src, None, bytes(c ^ 0x53 for c in _baca(src, "rb"))))
        elif f.lower().endswith(".arc") and hx_arcc(p):
            src = pr.cadangkan(p)
            with open(src, "rb") as h:
                for nm, off, uk in hx_arcc(src):
                    h.seek(off)
                    b = h.read(uk)
                    if b[:4] == b"NORI":
                        out.append((f"{f}/{nm}", p, src, off, bytes(c ^ 0x53 for c in b)))
    return out


def _hx_pisah(t):
    i = t.find("「")
    return (t[:i], t[i:]) if 0 < i <= 24 else (None, t)


def hx_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _p, _s, _o, d in hx_sumber(pr):
        for pos, ln, t in hx_pindai(d):
            if not JP.search(t):
                continue
            nm, isi = _hx_pisah(t)
            if nm and nm not in nama_ada:
                nama_ada[nm] = entri("nama tokoh", f"nama:{nm}", nm, "nama")
            e = entri(rel, f"S{pos:x}", isi, "dialog")
            e["maks_byte"] = ln - (len(nm.encode("cp932", "replace")) if nm else 0)
            if nm:
                e["pembicara"] = nm
            e["grup"] = rel
            entries.append(e)
    return entries + list(nama_ada.values())


def _hx_muat(teks, n):
    b = teks_sjis_aman(teks).encode("cp932", "replace")
    if len(b) > n:
        b = b[:n]
        while b:
            try:
                b.decode("cp932")
                break
            except UnicodeDecodeError:
                b = b[:-1]
        sp = b.rfind(b" ")
        if sp > n * 0.6:
            b = b[:sp]
    return b + b" " * (n - len(b)), len(teks_sjis_aman(teks).encode("cp932", "replace")) > n


def hx_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_HEXEN, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    n, potong = 0, 0
    per_arc = {}
    for rel, p, src, off, d in hx_sumber(pr):
        daftar = per_file.get(rel, {})
        d2, ubah = bytearray(d), 0
        for pos, ln, t in hx_pindai(d):
            nm, isi = _hx_pisah(t)
            e = daftar.get(f"S{pos:x}")
            baru = terjemahan_valid(e, KODE_HEXEN, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
            if baru is None and not (nm and nm in tl_nama):
                continue
            gabung = (tl_nama.get(nm, nm) if nm else "") + (isi if baru is None else baru.replace("\n", " "))
            if gabung == t:
                continue
            b, kepanjangan = _hx_muat(gabung, ln)
            potong += kepanjangan
            d2[pos:pos + ln] = b
            ubah += 1
        if not ubah:
            continue
        enk = bytes(c ^ 0x53 for c in d2)
        if off is None:
            tulis_atomik(p, enk)
            n += 1
        else:
            per_arc.setdefault((p, src), []).append((off, enk))
    for (p, src), daftar in per_arc.items():
        tmp = p + ".sementara"
        shutil.copyfile(src, tmp)
        with open(tmp, "r+b") as o:
            for off, b in daftar:
                o.seek(off)
                o.write(b)
        os.replace(tmp, p)
        n += len(daftar)
        print(f"  {os.path.basename(p)}: {len(daftar)} skrip diperbarui di tempat (asli aman di _asli/).")
    if potong:
        print(f"  [!] HexenHaus: {potong} kalimat lebih panjang dari ruang aslinya dan dipotong. "
              f"Persingkat terjemahan di editor bila perlu.")
    return n


# ---------------------------------------------------------- registri
# ---------------------------------------------------------- Twine (SugarCube / Harlowe / Chapbook / Snowman)
# Satu file .html berisi <tw-storydata> dengan <tw-passagedata name=.. pid=..>teks ber-escape HTML</tw-passagedata>.
# Yang diterjemahkan: baris teks tiap passage, teks tampilan link [[tampil|tujuan]] dan teks tombol <<link "..">>.
# Tujuan link, makro, variabel, dan tag HTML dijaga sebagai kode.
RE_TW_STORY = re.compile(rb"<tw-storydata\b", re.I)
RE_TW_PASSAGE = re.compile(r"(<tw-passagedata\b([^>]*)>)(.*?)(</tw-passagedata>)", re.S | re.I)
KODE_TWINE = re.compile(
    r"<<(?:link|button|linkreplace|linkappend|linkprepend|click|choice|actions|cycle|option)\s+[\"']"   # awal tombol: teksnya diterjemahkan
    r"|[\"']\s*(?:\[\[[^\]]*\]\]|[\"'][^\"'\n]*[\"']|\$\w+|_\w+)?\s*>>"                                 # akhir tombol (tujuan dijaga)
    r"|<</?[^>]*>>"                                                                                     # makro SugarCube lain
    r"|\[\[|(?:\||->)[^\]\n]*\]\]|\]\]"                                                                 # link: [[ tampil |tujuan]]
    r"|\((?:[a-z0-9-]+):[^()\n]*(?:\([^()\n]*\)[^()\n]*)*\)"                                           # makro Harlowe (set: ...)
    r"|\|[\w-]+>|<[\w-]+\||\?[\w-]+"                                                                    # hook Harlowe bernama
    r"|<[^<>\n]+>"                                                                                      # tag HTML
    r"|[$_][A-Za-z_][\w.]*(?:\[[^\]\n]*\])?"                                                           # variabel
    r"|@@[^;\n]*;|@@|''|//|\{\{\{|\}\}\}|~~|\^\^|==|__", re.I)
TW_LEWATI_TAG = {"script", "stylesheet", "twine.private", "twine.image", "init", "widget-css"}
TW_LEWATI_NAMA = {"StoryInit", "StoryTitle", "StoryData", "StoryShare", "StoryInterface", "PassageReady", "PassageDone",
                  "StorySettings", "StoryBanner", "StoryAuthor", "StoryCaption", "StoryMenu", "StorySubtitle",
                  "PassageHeader", "PassageFooter", "Story JavaScript", "Story Stylesheet"}


def tw_cek(d, isi):
    for f in isi:
        if f.lower().endswith((".html", ".htm")):
            p = os.path.join(d, f)
            try:
                if os.path.getsize(p) > 200 * 1024 * 1024:
                    continue
                with open(p, "rb") as fh:
                    if RE_TW_STORY.search(fh.read(6 * 1024 * 1024)):
                        return True
            except OSError:
                pass
    return False


def tw_file(pr):
    out = []
    for f in sorted(os.listdir(pr.root)):
        if f.lower().endswith((".html", ".htm")):
            p = os.path.join(pr.root, f)
            if os.path.isfile(p) and RE_TW_STORY.search(_baca(p, "rb")):
                out.append(f)
    return out


def _tw_attr(attr, nama):
    m = re.search(r'\b' + nama + r'\s*=\s*"([^"]*)"', attr) or re.search(r"\b" + nama + r"\s*=\s*'([^']*)'", attr)
    return html_lib.unescape(m.group(1)) if m else ""


def _tw_escape(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")


def _tw_link_normal(baris):
    """[[tujuan]] -> [[tujuan|tujuan]] dan [[tujuan<-tampil]] -> [[tampil|tujuan]] agar tampilannya bisa diterjemahkan
    tanpa mengubah tujuan link."""
    def ganti(m):
        isi = m.group(1)
        if "|" in isi or "->" in isi:
            return m.group(0)
        if "<-" in isi:
            tuju, tampil = isi.split("<-", 1)
            return f"[[{tampil}|{tuju}]]"
        if "][" in isi:          # [[link][setter]] SugarCube: biarkan
            return m.group(0)
        return f"[[{isi}|{isi}]]"
    return re.sub(r"\[\[([^\]\n]+)\]\]", ganti, baris)


def _tw_ada_teks(s):
    sisa = KODE_TWINE.sub(" ", s)
    return bool(re.search(r"[^\W\d_]", sisa))


def tw_baris(teks):
    """-> [(no_baris, isi)] baris yang berisi teks tampil. Blok /* */, <!-- -->, <script>, <style> dilewati."""
    out, dalam = [], None
    for i, b in enumerate(teks.split("\n")):
        s = b.strip()
        if dalam:
            if dalam in s:
                dalam = None
            continue
        for buka, tutup in (("/*", "*/"), ("<!--", "-->"), ("<script", "</script>"), ("<style", "</style>"), ("/%", "%/")):
            if s.lower().startswith(buka) and tutup not in s[len(buka):].lower():
                dalam = tutup
                break
        if dalam or not s or s.startswith(("/*", "<!--", "<<set", "<<run", "<<script", "<<widget", "::")):
            continue
        if _tw_ada_teks(b):
            out.append((i, b))
    return out


def tw_ekstrak(pr):
    entries = []
    for rel in tw_file(pr):
        src = pr.cadangkan(os.path.join(pr.root, rel))
        isi = _baca(src, encoding="utf-8", errors="replace")
        for m in RE_TW_PASSAGE.finditer(isi):
            attr = m.group(2)
            nama, pid = _tw_attr(attr, "name"), _tw_attr(attr, "pid")
            tags = set(_tw_attr(attr, "tags").split())
            if tags & TW_LEWATI_TAG or nama in TW_LEWATI_NAMA:
                continue
            teks = html_lib.unescape(m.group(3))
            for i, b in tw_baris(teks):
                e = entri(rel, f"P{pid}:L{i}", _tw_link_normal(b.strip()), "dialog")
                e["grup"] = nama
                entries.append(e)
    return entries


def tw_inject(pr, entries, lap):
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], {})[e["path"]] = e
    n = 0
    for rel in tw_file(pr):
        daftar = per_file.get(rel)
        if not daftar:
            continue
        src = pr.cadangkan(os.path.join(pr.root, rel))
        isi = _baca(src, encoding="utf-8", errors="replace")
        ubah = [0]

        def ganti(m):
            pid = _tw_attr(m.group(2), "pid")
            teks = html_lib.unescape(m.group(3))
            baris = teks.split("\n")
            beda = False
            for i, b in enumerate(baris):
                e = daftar.get(f"P{pid}:L{i}")
                if not e:
                    continue
                tl = terjemahan_valid(e, KODE_TWINE, lap)
                if tl is None:
                    continue
                indent = b[:len(b) - len(b.lstrip())]
                baris[i] = indent + tl.replace("\n", " ").strip()
                lap.dipakai += 1
                beda = True
            if not beda:
                return m.group(0)
            ubah[0] += 1
            return m.group(1) + _tw_escape("\n".join(baris)) + m.group(4)
        baru = RE_TW_PASSAGE.sub(ganti, isi)
        if ubah[0]:
            tulis_atomik(os.path.join(pr.root, rel), baru.encode("utf-8"))
            n += 1
    return n

# ---------------------------------------------------------- RPG Maker 2000/2003 (format LCF: RPG_RT.ldb, MapXXXX.lmu)
# Struktur LCF: chunk = BER(id) BER(panjang) isi; struct diakhiri id 0 (kecuali Database di tingkat atas);
# array = BER(jumlah) lalu tiap elemen BER(id) + struct. Daftar perintah event: code, indent, string, parameter,
# diakhiri 4 byte nol, dengan chunk 'ukuran' (byte) di sebelahnya. Hanya cabang yang berisi teks yang diurai;
# selebihnya disalin apa adanya sehingga file hasil identik kecuali bagian yang diterjemahkan.
KODE_RM2K = re.compile(r"\\[CSNVTcsnvt]\[\d+\]|\\[$!.|^><_\\]")
RM2K_STR = "s"
RM2K_SKEMA_LDB = {
    0x0B: ("arr", {0x01: ("s", "nama"), 0x02: ("s", "nama")}),                                   # aktor: nama, gelar
    0x0C: ("arr", {0x01: ("s", "nama"), 0x02: ("s", "database"), 0x03: ("s", "database"),         # skill
                   0x04: ("s", "database"), 0x07: ("s", "database")}),
    0x0D: ("arr", {0x01: ("s", "nama"), 0x02: ("s", "database")}),                               # item
    0x0E: ("arr", {0x01: ("s", "nama")}),                                                         # musuh
    0x0F: ("arr", {0x0B: ("arr", {0x0C: ("cmd", 0x0B)})}),                                       # pasukan: halaman event
    0x11: ("arr", {0x01: ("s", "nama")}),                                                         # atribut
    0x12: ("arr", {0x01: ("s", "nama"), 0x33: ("s", "database"), 0x34: ("s", "database"),         # status
                   0x35: ("s", "database"), 0x36: ("s", "database"), 0x37: ("s", "database")}),
    0x15: ("struct", "semua_sistem"),                                                             # istilah (Terms)
    0x19: ("arr", {0x16: ("cmd", 0x15)}),                                                         # common event
    0x1D: ("struct", {0x0A: ("arr", {0x01: ("s", "nama")})}),                                    # perintah tempur (2003)
    0x1E: ("arr", {0x01: ("s", "nama")}),                                                         # kelas (2003)
}
RM2K_SKEMA_LMU = {0x51: ("arr", {0x05: ("arr", {0x34: ("cmd", 0x33)})})}                       # event -> halaman -> perintah
RM2K_PESAN, RM2K_PESAN2, RM2K_WAJAH, RM2K_PILIH, RM2K_OPSI, RM2K_OPSI_AKHIR = 10110, 20110, 10130, 10140, 20140, 20141
RM2K_NAMA_CMD = {10610: "nama", 10620: "nama"}       # ganti nama / gelar aktor


def _ber(b, p):
    v = 0
    for _ in range(6):
        c = b[p]
        p += 1
        v = (v << 7) | (c & 0x7F)
        if not c & 0x80:
            return v & 0xFFFFFFFF, p
    raise ValueError("BER rusak")


def _ber_tulis(v):
    v &= 0xFFFFFFFF
    out = [v & 0x7F]
    v >>= 7
    while v:
        out.append(0x80 | (v & 0x7F))
        v >>= 7
    return bytes(reversed(out))


def rm2k_struct(b, p, end, tutup=True):
    """-> ({'c': [[id, bytes]], 'tutup': bool}, posisi)"""
    ch = []
    while p < end:
        cid, p = _ber(b, p)
        if cid == 0:
            return {"c": ch, "tutup": True}, p
        n, p = _ber(b, p)
        ch.append([cid, b[p:p + n]])
        p += n
    return {"c": ch, "tutup": False}, p


def rm2k_struct_tulis(s):
    out = bytearray()
    for cid, isi in s["c"]:
        raw = rm2k_tulis_isi(isi)
        out += _ber_tulis(cid) + _ber_tulis(len(raw)) + raw
    if s["tutup"]:
        out += b"\0"
    return bytes(out)


def rm2k_arr(b):
    n, p = _ber(b, 0)
    items = []
    for _ in range(n):
        iid, p = _ber(b, p)
        s, p = rm2k_struct(b, p, len(b))
        items.append([iid, s])
    return {"a": items, "ekor": b[p:]}


def rm2k_cmd(b):
    cmds, p = [], 0
    while p < len(b):
        if b[p] == 0 and b[p:p + 4] == b"\0\0\0\0":
            return {"cmd": cmds, "ekor": b[p:]}
        code, p = _ber(b, p)
        ind, p = _ber(b, p)
        sl, p = _ber(b, p)
        st = b[p:p + sl]
        p += sl
        n, p = _ber(b, p)
        par = []
        for _ in range(n):
            v, p = _ber(b, p)
            par.append(v)
        cmds.append([code, ind, st, par])
    return {"cmd": cmds, "ekor": b""}


def rm2k_tulis_isi(isi):
    if isinstance(isi, (bytes, bytearray)):
        return bytes(isi)
    if "a" in isi:
        return _ber_tulis(len(isi["a"])) + b"".join(_ber_tulis(i) + rm2k_struct_tulis(s) for i, s in isi["a"]) + isi["ekor"]
    if "cmd" in isi:
        return b"".join(_ber_tulis(c) + _ber_tulis(ind) + _ber_tulis(len(st)) + st + _ber_tulis(len(par))
                        + b"".join(_ber_tulis(v) for v in par) for c, ind, st, par in isi["cmd"]) + isi["ekor"]
    return rm2k_struct_tulis(isi)


def rm2k_urai(b, skema, tutup_atas=True):
    """-> (kepala, struct tingkat atas) dengan cabang skema yang sudah diurai."""
    nl, p = _ber(b, 0)
    kepala = b[:p + nl]
    akar, _ = rm2k_struct(b, p + nl, len(b))
    if not tutup_atas:
        akar["tutup"] = False
    _rm2k_turun(akar, skema)
    return kepala, akar


def _rm2k_turun(s, skema):
    for ch in s["c"]:
        sk = skema.get(ch[0]) if isinstance(skema, dict) else None
        if sk is None and skema == "semua_sistem":
            sk = ("s", "sistem")
        if not sk:
            continue
        if sk[0] == "arr":
            ch[1] = rm2k_arr(ch[1])
            for _, el in ch[1]["a"]:
                _rm2k_turun(el, sk[1])
        elif sk[0] == "struct":
            ch[1], _ = rm2k_struct(ch[1], 0, len(ch[1]))
            _rm2k_turun(ch[1], sk[1])
        elif sk[0] == "cmd":
            ch[1] = rm2k_cmd(ch[1])


def rm2k_jelajah(s, skema, jalur=""):
    """Hasilkan (jalur, chunk, jenis_skema, struct_induk) untuk string dan daftar perintah."""
    for ch in s["c"]:
        sk = skema.get(ch[0]) if isinstance(skema, dict) else (("s", "sistem") if skema == "semua_sistem" else None)
        if not sk:
            continue
        j = f"{jalur}/{ch[0]:x}"
        if sk[0] == "s":
            yield j, ch, sk, s
        elif sk[0] == "arr":
            for iid, el in ch[1]["a"]:
                yield from rm2k_jelajah(el, sk[1], f"{j}.{iid}")
        elif sk[0] == "struct":
            yield from rm2k_jelajah(ch[1], sk[1], j)
        elif sk[0] == "cmd":
            yield j, ch, sk, s


def rm2k_enc(pr):
    if getattr(pr, "_rm2k_enc", None):
        return pr._rm2k_enc
    enc = None
    ini = ci(pr.root, "RPG_RT.ini")
    if ini:
        m = re.search(r"^\s*Encoding\s*=\s*(\d+|[\w-]+)", _baca(ini, encoding="latin-1"), re.M | re.I)
        if m:
            v = m.group(1)
            enc = {"932": "cp932", "936": "cp936", "949": "cp949", "950": "cp950", "1252": "cp1252",
                   "1251": "cp1251", "65001": "utf-8"}.get(v, v)
    if not enc:
        b = _baca(pr.cadangkan(ci(pr.root, "RPG_RT.ldb")), "rb")
        sampel = re.findall(rb"[\x80-\xff][\x20-\xff]+", b)[:400]
        for kand in ("utf-8", "cp932", "cp936", "cp949", "cp1252"):
            try:
                gagal = 0
                for s in sampel:
                    try:
                        s.decode(kand)
                    except UnicodeDecodeError:
                        gagal += 1
                if gagal <= len(sampel) // 20:
                    enc = kand
                    break
            except LookupError:
                continue
        enc = enc or "cp932"
    pr._rm2k_enc = enc
    return enc


def rm2k_cek(d, isi):
    low = {f.lower() for f in isi}
    return "rpg_rt.ldb" in low and "rpg_rt.lmt" in low


def rm2k_file(pr):
    out = []
    for f in sorted(os.listdir(pr.root)):
        low = f.lower()
        if low == "rpg_rt.ldb" or re.fullmatch(r"map\d{4}\.lmu", low):
            out.append(f)
    return out


def _rm2k_dek(b, enc):
    return b.decode(enc, "replace").replace("\r\n", "\n")


def _rm2k_enk(t, enc):
    if enc == "cp932":
        t = teks_sjis_aman(t)
    return t.encode(enc, "replace")


def _rm2k_ada_teks(t):
    return bool(t.strip()) and bool(re.search(r"[^\W\d_]", KODE_RM2K.sub("", t)))


def rm2k_cmd_entri(cmds, enc, pfx):
    """-> [(path, teks, kind, extra)] dari daftar perintah."""
    out, i, n = [], 0, len(cmds)
    while i < n:
        code, ind, st, par = cmds[i]
        if code == RM2K_PESAN:
            baris = [_rm2k_dek(st, enc)]
            j = i + 1
            while j < n and cmds[j][0] == RM2K_PESAN2:
                baris.append(_rm2k_dek(cmds[j][2], enc))
                j += 1
            t = "\n".join(baris)
            if _rm2k_ada_teks(t):
                out.append((f"{pfx}:M{i}-{j - 1}", t, "dialog"))
            i = j
            continue
        if code == RM2K_PILIH:
            for k, o in enumerate(_rm2k_dek(st, enc).split("/")):
                if _rm2k_ada_teks(o):
                    out.append((f"{pfx}:Q{i}.{k}", o, "pilihan"))
        elif code in RM2K_NAMA_CMD:
            t = _rm2k_dek(st, enc)
            if _rm2k_ada_teks(t):
                out.append((f"{pfx}:S{i}", t, RM2K_NAMA_CMD[code]))
        i += 1
    return out


def rm2k_buka(pr, rel):
    src = pr.cadangkan(os.path.join(pr.root, rel))
    b = _baca(src, "rb")
    if rel.lower().endswith(".ldb"):
        return rm2k_urai(b, RM2K_SKEMA_LDB, tutup_atas=False)
    return rm2k_urai(b, RM2K_SKEMA_LMU)


def rm2k_ekstrak(pr):
    enc = rm2k_enc(pr)
    entries = []
    for rel in rm2k_file(pr):
        try:
            _kepala, akar = rm2k_buka(pr, rel)
        except (ValueError, IndexError) as ex:
            print(f"  [!] {rel}: tidak bisa dibaca ({ex}), dilewati.")
            continue
        skema = RM2K_SKEMA_LDB if rel.lower().endswith(".ldb") else RM2K_SKEMA_LMU
        for j, ch, sk, _ in rm2k_jelajah(akar, skema):
            if sk[0] == "s":
                t = _rm2k_dek(ch[1], enc)
                if _rm2k_ada_teks(t):
                    entries.append(entri(rel, j, t, sk[1]))
            else:
                for path, t, kind in rm2k_cmd_entri(ch[1]["cmd"], enc, j):
                    e = entri(rel, path, t, kind)
                    e["grup"] = f"{rel} {j.split('/')[1] if rel.lower().endswith('.lmu') else j}"
                    entries.append(e)
    return entries


def rm2k_lebar(wajah):
    return int(SET.get("rm2k_lebar", 50)) - (12 if wajah else 0)


def rm2k_cmd_baru(cmds, ganti, enc, pfx, lap):
    """Bangun ulang daftar perintah dengan terjemahan. ganti: {path: teks}."""
    out, i, n, wajah = [], 0, len(cmds), False
    opsi_baru = {}                         # indeks 10140 -> [teks per opsi]
    while i < n:
        code, ind, st, par = cmds[i]
        if code == RM2K_WAJAH:
            wajah = bool(st)
        if code == RM2K_PESAN:
            j = i + 1
            while j < n and cmds[j][0] == RM2K_PESAN2:
                j += 1
            tl = ganti.get(f"{pfx}:M{i}-{j - 1}")
            if tl is None:
                out.extend(cmds[i:j])
            else:
                baris = []
                for b in tl.split("\n"):
                    baris.extend(bungkus(b, rm2k_lebar(wajah), satukan=False).split("\n") if b.strip() else [""])
                for k, b in enumerate(baris):
                    out.append([RM2K_PESAN if k % 4 == 0 else RM2K_PESAN2, ind, _rm2k_enk(b, enc), list(par) if k % 4 == 0 else []])
            i = j
            continue
        if code == RM2K_PILIH:
            asli = _rm2k_dek(st, enc).split("/")
            baru = [ganti.get(f"{pfx}:Q{i}.{k}", o).replace("/", "／" if enc in ("cp932", "utf-8") else "-") for k, o in enumerate(asli)]
            if baru != asli:
                opsi_baru = {"ind": ind, "teks": baru}
                out.append([code, ind, _rm2k_enk("/".join(baru), enc), par])
                i += 1
                continue
            opsi_baru = {}
        elif code == RM2K_OPSI and opsi_baru and ind == opsi_baru["ind"] and par and par[0] < len(opsi_baru["teks"]):
            out.append([code, ind, _rm2k_enk(opsi_baru["teks"][par[0]], enc), par])
            i += 1
            continue
        elif code == RM2K_OPSI_AKHIR and opsi_baru and ind == opsi_baru["ind"]:
            opsi_baru = {}
        elif code in RM2K_NAMA_CMD and f"{pfx}:S{i}" in ganti:
            out.append([code, ind, _rm2k_enk(ganti[f"{pfx}:S{i}"], enc), par])
            i += 1
            continue
        out.append(cmds[i])
        i += 1
    return out


def rm2k_inject(pr, entries, lap):
    enc = rm2k_enc(pr)
    per_file = {}
    for e in entries:
        tl = terjemahan_valid(e, KODE_RM2K, lap)
        if tl is not None:
            per_file.setdefault(e["file"], {})[e["path"]] = tl
            lap.dipakai += 1
    n = 0
    for rel in rm2k_file(pr):
        ganti = per_file.get(rel)
        if not ganti:
            continue
        kepala, akar = rm2k_buka(pr, rel)
        skema = RM2K_SKEMA_LDB if rel.lower().endswith(".ldb") else RM2K_SKEMA_LMU
        for j, ch, sk, induk in list(rm2k_jelajah(akar, skema)):
            if sk[0] == "s":
                if j in ganti:
                    ch[1] = _rm2k_enk(ganti[j], enc)
            elif any(p.startswith(j + ":") for p in ganti):
                ch[1]["cmd"] = rm2k_cmd_baru(ch[1]["cmd"], ganti, enc, j, lap)
                raw = rm2k_tulis_isi(ch[1])
                for c2 in induk["c"]:                      # chunk ukuran (byte) daftar perintah
                    if c2[0] == sk[1]:
                        c2[1] = _ber_tulis(len(raw))
        tulis_atomik(os.path.join(pr.root, rel), kepala + rm2k_struct_tulis(akar))
        n += 1
    return n

# ---------------------------------------------------------- Wolf RPG Editor (data lepas: Data/MapData/*.mps,
# Data/BasicData/CommonEvent.dat, *DataBase.dat). Struktur diurai hanya untuk MENCARI posisi string; string lalu
# diganti di tempat (panjang string tersimpan lokal, tidak ada offset global), sehingga bagian lain file utuh.
# Arsip .wolf (terkemas/terenkripsi) perlu dibongkar dulu dengan alat seperti UberWolf/WolfDec.
KODE_WOLF = re.compile(r"\\(?:cself|cdb|udb|sdb|self|sys|space|ax|ay|font|img|ruby|[a-zA-Z])\[[^\]\n]*\]"
                       r"|\\[-.^|!<>_EN]|<[CLR]>|\\\\")
WOLF_MAGIC_PETA = b"WOLFM"
WOLF_MAGIC_CE = bytes([0x00, 0x57, 0x00, 0x00, 0x4F, 0x4C, 0x00, 0x46, 0x43, 0x00, 0x8F])
WOLF_MAGIC_DB = bytes([0x57, 0x00, 0x00, 0x4F, 0x4C, 0x00, 0x46, 0x4D, 0x00, 0xC1])
WOLF_PESAN, WOLF_PILIH, WOLF_GAMBAR = 101, 102, 150


class _WolfBaca:
    def __init__(self, b, enc="cp932"):
        self.b, self.p, self.enc = b, 0, enc
        self.str = []                        # [(posisi_awal_int_panjang, panjang_total, teks, jenis)]

    def u8(self):
        v = self.b[self.p]
        self.p += 1
        return v

    def i32(self):
        v = struct.unpack_from("<i", self.b, self.p)[0]
        self.p += 4
        return v

    def lewat(self, n):
        if self.p + n > len(self.b):
            raise ValueError("data terpotong")
        self.p += n

    def cocok(self, data):
        if self.b[self.p:self.p + len(data)] != data:
            raise ValueError(f"penanda tidak cocok di {self.p:#x}")
        self.p += len(data)

    def s(self, catat=None):
        awal = self.p
        n = self.i32()
        if n < 0 or self.p + n > len(self.b):
            raise ValueError(f"string rusak di {awal:#x}")
        raw = self.b[self.p:self.p + n]
        self.p += n
        t = raw[:-1].decode(self.enc, "replace") if n else ""
        if catat:
            self.str.append((awal, 4 + n, t, catat))
        return t


def wolf_perintah(r, kumpul):
    """Satu perintah event. kumpul(cid, jenis) -> jenis string yang dicatat (atau None)."""
    nargs = r.u8() - 1
    cid = r.i32()
    args = [r.i32() for _ in range(max(0, nargs))]
    r.u8()                                   # indent
    nstr = r.u8()
    for k in range(nstr):
        jenis = None
        if cid == WOLF_PESAN and k == 0:
            jenis = "dialog"
        elif cid == WOLF_PILIH:
            jenis = "pilihan"
        elif cid == WOLF_GAMBAR and k == 0 and args and ((args[0] >> 4) & 7) == 2:
            jenis = "sistem"                 # gambar berupa teks
        r.s(kumpul(cid, jenis, k) if jenis else None)
    akhir = r.u8()
    if akhir == 1:                           # perintah gerak: rute
        r.lewat(6)
        for _ in range(r.i32()):
            r.u8()
            n = r.u8()
            r.lewat(4 * n)
            r.cocok(b"\x01\x00")
    elif akhir != 0:
        raise ValueError(f"akhir perintah tak dikenal ({akhir}) di {r.p:#x}")


def wolf_daftar_perintah(r, label):
    n = r.i32()
    if not 0 <= n < 1_000_000:
        raise ValueError("jumlah perintah tidak wajar")
    for i in range(n):
        wolf_perintah(r, lambda cid, jenis, k, i=i: (f"{label}.C{i}" + (f".{k}" if cid == WOLF_PILIH else ""), jenis))


def wolf_urai_peta(b, enc):
    r = _WolfBaca(b, enc)
    if b[10:15] != WOLF_MAGIC_PETA:
        raise ValueError("bukan peta Wolf")
    r.p = 0x14
    if r.i32() != 0x64:
        raise ValueError("versi peta tidak didukung")
    r.u8()
    r.s()                                    # string kepala
    r.i32()                                  # tileset
    w, h = r.i32(), r.i32()
    r.i32()
    r.lewat(w * h * 3 * 4)
    while (ind := r.u8()) == 0x6F:
        r.cocok(b"\x39\x30\x00\x00")
        eid = r.i32()
        r.s()                                # nama event
        r.lewat(8)
        r.i32()
        r.cocok(b"\x00\x00\x00\x00")
        hal = 0
        while (ih := r.u8()) == 0x79:
            r.i32()
            r.s()                            # grafis
            r.lewat(4 + 1 + 4 + 16 + 16 + 4 + 1 + 1)
            for _ in range(r.i32()):         # rute gerak halaman
                r.u8()
                n = r.u8()
                r.lewat(4 * n)
                r.cocok(b"\x01\x00")
            wolf_daftar_perintah(r, f"E{eid}.P{hal}")
            r.cocok(b"\x03\x00\x00\x00")
            r.lewat(3)
            if r.u8() != 0x7A:
                raise ValueError("akhir halaman event tidak cocok")
            hal += 1
        if ih != 0x70:
            raise ValueError("penanda halaman event tidak cocok")
    if ind != 0x66 or r.p != len(b):
        raise ValueError("peta tidak terbaca utuh")
    return r.str


def wolf_urai_ce(b, enc):
    r = _WolfBaca(b, enc)
    r.cocok(WOLF_MAGIC_CE)
    for _ in range(r.i32()):
        if r.u8() != 0x8E:
            raise ValueError("penanda common event tidak cocok")
        ceid = r.i32()
        r.i32()
        r.lewat(7)
        r.s()                                # nama
        wolf_daftar_perintah(r, f"CE{ceid}")
        r.s()
        r.s()                                # keterangan
        if r.u8() != 0x8F:
            raise ValueError("penanda data common event tidak cocok")
        m = b"\x0a\x00\x00\x00"
        r.cocok(m)
        for _ in range(10):
            r.s()
        r.cocok(m)
        r.lewat(10)
        r.cocok(m)
        for _ in range(10):
            for _ in range(r.i32()):
                r.s()
        r.cocok(m)
        for _ in range(10):
            r.lewat(4 * r.i32())
        r.lewat(0x1D)
        for _ in range(100):
            r.s()
        if r.u8() != 0x91:
            raise ValueError("penanda 0x91 tidak cocok")
        r.s()
        ind = r.u8()
        if ind == 0x92:
            r.s()
            r.i32()
            if r.u8() != 0x92:
                raise ValueError("penanda 0x92 tidak cocok")
        elif ind != 0x91:
            raise ValueError("penanda akhir common event tidak cocok")
    if r.u8() != 0x8F:
        raise ValueError("akhir CommonEvent.dat tidak cocok")
    return r.str


def wolf_crypt(data, seeds):
    d = bytearray(data)
    for s, seed in enumerate(seeds):
        for i in range(0, len(d), (1, 2, 5)[s]):
            seed = (seed * 0x343FD + 0x269EC3) & 0xFFFFFFFF
            d[i] ^= (seed >> 28) & 7
    return bytes(d)


def wolf_buka_db(raw):
    """-> (kepala, isi_terbuka, terenkripsi)"""
    if raw[0] == 0:
        return raw[:1], raw[1:], False
    kepala = raw[:10]
    return kepala, wolf_crypt(raw[10:], [kepala[i] for i in (0, 3, 9)]), True


def wolf_urai_db(isi, terenkripsi, enc, label):
    r = _WolfBaca(isi, enc)
    if terenkripsi:
        r.u8()
    else:
        r.cocok(WOLF_MAGIC_DB)
    for t in range(r.i32()):
        r.cocok(b"\xfe\xff\xff\xff")
        r.i32()
        info = [r.i32() for _ in range(r.i32())]
        n_int = sum(1 for x in info if x < 0x07D0)
        n_str = len(info) - n_int
        for d in range(r.i32()):
            r.lewat(4 * n_int)
            for k in range(n_str):
                r.s((f"{label}.T{t}.D{d}.S{k}", "database"))
    if r.p < len(isi) and r.u8() != 0xC1:
        raise ValueError("akhir database tidak cocok")
    return r.str


def wolf_dir(pr):
    data = ci(pr.root, "Data")
    return data


def wolf_cek(d, isi):
    data = ci(d, "Data")
    if not data or not os.path.isdir(data):
        return False
    basic = ci(data, "BasicData")
    return bool(basic and (ci(basic, "CommonEvent.dat") or ci(basic, "Game.dat")) and ci(data, "MapData"))


def wolf_file(pr):
    """-> [(rel, jenis)] jenis: peta | ce | db"""
    data = wolf_dir(pr)
    out = []
    basic, peta = ci(data, "BasicData"), ci(data, "MapData")
    if basic:
        for f in sorted(os.listdir(basic)):
            low = f.lower()
            rel = os.path.relpath(os.path.join(basic, f), pr.root).replace(os.sep, "/")
            if low == "commonevent.dat":
                out.append((rel, "ce"))
            elif low.endswith("database.dat"):
                out.append((rel, "db"))
    if peta:
        for f in sorted(os.listdir(peta)):
            if f.lower().endswith(".mps"):
                out.append((os.path.relpath(os.path.join(peta, f), pr.root).replace(os.sep, "/"), "peta"))
    return out


def _wolf_urai(pr, rel, jenis, enc):
    raw = _baca(pr.cadangkan(os.path.join(pr.root, rel)), "rb")
    if jenis == "db":
        kepala, isi, kunci = wolf_buka_db(raw)
        return wolf_urai_db(isi, kunci, enc, "DB"), (kepala, isi, kunci)
    return (wolf_urai_peta if jenis == "peta" else wolf_urai_ce)(raw, enc), (b"", raw, False)


def _wolf_teks(t):
    return t.replace("\r\n", "\n")


def _wolf_ada_teks(t):
    return bool(re.search(r"[^\W\d_]", KODE_WOLF.sub("", t))) and not re.fullmatch(r"[\w./\\ -]+\.\w{2,4}", t.strip())


def wolf_ekstrak(pr):
    enc = "cp932"
    entries, gagal = [], []
    for rel, jenis in wolf_file(pr):
        try:
            daftar, _ = _wolf_urai(pr, rel, jenis, enc)
        except (ValueError, IndexError, struct.error) as ex:
            gagal.append(f"{rel} ({ex})")
            continue
        for awal, uk, t, (path, kind) in daftar:
            t = _wolf_teks(t)
            if _wolf_ada_teks(t):
                e = entri(rel, path, t, kind)
                if jenis != "db":
                    e["grup"] = f"{os.path.basename(rel)} {path.split('.')[0]}"
                entries.append(e)
    if gagal:
        print(f"  [!] {len(gagal)} file Wolf tidak dikenali formatnya (versi editor lain?), dilewati: " + "; ".join(gagal[:4]))
    return entries


def wolf_inject(pr, entries, lap):
    enc = "cp932"
    per_file = {}
    for e in entries:
        tl = terjemahan_valid(e, KODE_WOLF, lap)
        if tl is not None:
            per_file.setdefault(e["file"], {})[e["path"]] = (tl, e.get("kind"))
            lap.dipakai += 1
    n = 0
    lebar = int(SET.get("wolf_lebar", 50))
    for rel, jenis in wolf_file(pr):
        ganti = per_file.get(rel)
        if not ganti:
            continue
        try:
            daftar, (kepala, isi, kunci) = _wolf_urai(pr, rel, jenis, enc)
        except (ValueError, IndexError, struct.error):
            continue
        out, last = bytearray(), 0
        for awal, uk, t, (path, kind) in daftar:
            if path not in ganti:
                continue
            tl, _k = ganti[path]
            if kind == "dialog" and lebar > 0:
                tl = "\n".join(bungkus(b, lebar, satukan=False) if b.strip() else b for b in tl.split("\n"))
            if "\r\n" in t:
                tl = tl.replace("\n", "\r\n")
            raw = teks_sjis_aman(tl).encode(enc, "replace") + b"\0"
            out += isi[last:awal] + struct.pack("<i", len(raw)) + raw
            last = awal + uk
        out += isi[last:]
        data = bytes(out)
        if jenis == "db":
            data = kepala + (wolf_crypt(data, [kepala[i] for i in (0, 3, 9)]) if kunci else data)
        tulis_atomik(os.path.join(pr.root, rel), data)
        n += 1
    return n


# ==========================================================
# UNREAL ENGINE 4/5: teks .locres (lepas atau di dalam .pak / OBB APK)
# ==========================================================
UE_LOCRES_MAGIC = bytes.fromhex("0E147475674A03FC4A15909DC3377F1B")
UE_LOCMETA_MAGIC = bytes.fromhex("4FEE4CA16802C94F9E2B11A4DD5E4D55")
UE_PAK_MAGIC = 0x5A6F12E1
UE_LEWATI_TARGET = {"engine", "editor", "editortutorials", "keywords", "category", "propertynames", "tooltips",
                    "toolbox", "enginefonts"}
UE_BAHASA = {"Jepang": "ja", "Inggris": "en", "Spanyol": "es"}
KODE_UE = re.compile(r"\{[^{}\n]*\}|<[^<>\n]*>|</>|\|(?:plural|gender|hpp|ordinal)\([^()]*\)|\\[nrt\"']")


class _UeBaca:
    def __init__(self, b, p=0):
        self.b, self.p = b, p

    def u8(self):
        self.p += 1
        return self.b[self.p - 1]

    def u32(self):
        self.p += 4
        return struct.unpack_from("<I", self.b, self.p - 4)[0]

    def i32(self):
        self.p += 4
        return struct.unpack_from("<i", self.b, self.p - 4)[0]

    def u64(self):
        self.p += 8
        return struct.unpack_from("<Q", self.b, self.p - 8)[0]

    def ambil(self, n):
        self.p += n
        if self.p > len(self.b):
            raise ValueError("data UE terpotong")
        return self.b[self.p - n:self.p]

    def fstr(self):
        n = self.i32()
        if n == 0:
            return ""
        if n > 0:
            if n > 1 << 24:
                raise ValueError("FString terlalu panjang")
            return self.ambil(n)[:-1].decode("latin-1")
        n = -n
        if n > 1 << 24:
            raise ValueError("FString terlalu panjang")
        return self.ambil(n * 2)[:-2].decode("utf-16-le", "surrogatepass")


def _ue_fstr(s):
    if not s:
        return b"\0\0\0\0"
    if all(ord(c) < 128 for c in s):
        b = s.encode("ascii") + b"\0"
        return struct.pack("<i", len(b)) + b
    b = s.encode("utf-16-le", "surrogatepass") + b"\0\0"
    return struct.pack("<i", -(len(b) // 2)) + b


def ue_locres_baca(b):
    """-> {"versi", "ns": [(nama, hash, [(kunci, hash, hash_sumber, teks)])]}"""
    r = _UeBaca(b)
    if b[:16] == UE_LOCRES_MAGIC:
        r.p = 16
        versi = r.u8()
        if versi > 3:
            raise ValueError(f"versi locres {versi} belum dikenal")
        off = r.u64()
        if versi >= 2:
            r.u32()                                        # jumlah entri
        r2 = _UeBaca(b, off)
        teks = []
        for _ in range(r2.u32()):
            teks.append(r2.fstr())
            if versi >= 2:
                r2.i32()                                   # refcount
        ns = []
        for _ in range(r.u32()):
            nh = r.u32() if versi >= 2 else 0
            nn = r.fstr()
            kunci = []
            for _ in range(r.u32()):
                kh = r.u32() if versi >= 2 else 0
                k = r.fstr()
                sh = r.u32()
                i = r.i32()
                kunci.append((k, kh, sh, teks[i] if 0 <= i < len(teks) else ""))
            ns.append((nn, nh, kunci))
        return {"versi": versi, "ns": ns}
    ns = []                                                # legacy tanpa magic
    for _ in range(r.u32()):
        nn = r.fstr()
        kunci = []
        for _ in range(r.u32()):
            k = r.fstr()
            sh = r.u32()
            kunci.append((k, 0, sh, r.fstr()))
        ns.append((nn, 0, kunci))
    if r.p != len(b):
        raise ValueError("bukan locres")
    return {"versi": -1, "ns": ns}


def ue_locres_tulis(lr):
    versi = lr["versi"]
    if versi < 0:
        out = [struct.pack("<I", len(lr["ns"]))]
        for nn, _, kunci in lr["ns"]:
            out += [_ue_fstr(nn), struct.pack("<I", len(kunci))]
            for k, _, sh, t in kunci:
                out += [_ue_fstr(k), struct.pack("<I", sh), _ue_fstr(t)]
        return b"".join(out)
    urut, idx, ref = [], {}, Counter()
    for _, _, kunci in lr["ns"]:
        for _, _, _, t in kunci:
            if t not in idx:
                idx[t] = len(urut)
                urut.append(t)
            ref[t] += 1
    badan = [struct.pack("<I", len(lr["ns"]))]
    total = 0
    for nn, nh, kunci in lr["ns"]:
        if versi >= 2:
            badan.append(struct.pack("<I", nh))
        badan += [_ue_fstr(nn), struct.pack("<I", len(kunci))]
        for k, kh, sh, t in kunci:
            if versi >= 2:
                badan.append(struct.pack("<I", kh))
            badan += [_ue_fstr(k), struct.pack("<Ii", sh, idx[t])]
            total += 1
    badan = b"".join(badan)
    kepala = UE_LOCRES_MAGIC + bytes([versi])
    pjg_kepala = len(kepala) + 8 + (4 if versi >= 2 else 0)
    tabel = [struct.pack("<I", len(urut))]
    for t in urut:
        tabel.append(_ue_fstr(t))
        if versi >= 2:
            tabel.append(struct.pack("<i", ref[t]))
    return (kepala + struct.pack("<Q", pjg_kepala + len(badan)) + (struct.pack("<I", total) if versi >= 2 else b"")
            + badan + b"".join(tabel))


def ue_locmeta_budaya(b):
    try:
        if b[:16] != UE_LOCMETA_MAGIC:
            return ""
        r = _UeBaca(b, 17)
        return r.fstr()
    except Exception:
        return ""


# ---------- .pak ----------
class _UeJendela:
    """Baca acak bagian sebuah berkas (mis. entri STORED di dalam OBB) tanpa menyalinnya."""
    def __init__(self, fp, awal, n):
        self.fp, self.a, self.n = fp, awal, n

    def baca(self, off, k):
        if off < 0 or off + k > self.n:
            raise ValueError("di luar berkas")
        self.fp.seek(self.a + off)
        b = self.fp.read(k)
        if len(b) != k:
            raise ValueError("berkas terpotong")
        return b


# (versi, versi_major, ukuran footer, jumlah nama kompresi, u8 kompresi)
_UE_FOOTER = [(11, 11, 0, 5, False), (10, 10, 0, 5, False), (9, 9, 1, 5, False), (8, 8, 0, 5, False),
              (8, 8, 0, 4, True), (7, 7, 0, 0, False), (6, 6, 0, 0, False), (5, 5, 0, 0, False), (4, 4, 0, 0, False),
              (3, 3, 0, 0, False), (2, 2, 0, 0, False), (1, 1, 0, 0, False)]


def _ue_ukuran_footer(v, beku, nkom):
    return 44 + (16 if v >= 7 else 0) + (1 if v >= 4 else 0) + beku + nkom * 32


class UePak:
    """Indeks .pak (v1–v11). entri: {path: dict(offset, ukuran, asli, kom, blok, enkrip)}"""
    def __init__(self, j, nama=""):
        self.j, self.nama = j, nama
        self.versi = self.mount = None
        self.entri, self.kompresi = {}, []
        self.enkrip_indeks = False
        for v, vm, beku, nkom, u8 in _UE_FOOTER:
            uk = _ue_ukuran_footer(v, beku, nkom)
            if uk > j.n:
                continue
            f = j.baca(j.n - uk, uk)
            p = 16 if v >= 7 else 0
            enk = bool(f[p]) if v >= 4 else False
            p += 1 if v >= 4 else 0
            mg, ver = struct.unpack_from("<II", f, p)
            if mg != UE_PAK_MAGIC or ver != vm:
                continue
            off, size = struct.unpack_from("<QQ", f, p + 8)
            p += 8 + 8 + 8 + 20 + beku
            nama_kom = [f[p + 32 * i:p + 32 * (i + 1)].split(b"\0")[0].decode("latin-1").lower() for i in range(nkom)]
            if vm < 8:
                nama_kom = ["zlib", "gzip", "oodle"]
            self.versi, self.u8kom, self.kompresi, self.enkrip_indeks = v, u8, nama_kom, enk
            self.idx_off, self.idx_size = off, size
            break
        if self.versi is None:
            raise ValueError("bukan .pak Unreal (footer tidak dikenal)")
        if self.enkrip_indeks:
            raise ValueError("indeks .pak dienkripsi (AES) oleh pembuat game")
        self._baca_indeks()

    def _entri(self, r):
        v = self.versi
        off, uk, asli = r.u64(), r.u64(), r.u64()
        kom = r.u8() if self.u8kom else r.u32()
        if v == 1:
            r.u64()
        r.ambil(20)
        blok, flag, ub = [], 0, 0
        if v >= 3:
            if kom:
                blok = [(r.u64(), r.u64()) for _ in range(r.u32())]
            flag = r.u8()
            ub = r.u32()
        return {"offset": off, "ukuran": uk, "asli": asli, "kom": kom, "blok": blok, "enkrip": bool(flag & 1),
                "hapus": bool(flag & 2), "relatif": v >= 5}

    def _ukuran_kepala(self, kom, nblok):
        v = self.versi
        n = 24 + (1 if self.u8kom else 4) + 20 + (8 if v == 1 else 0)
        if v >= 3:
            n += 5 + (4 + 16 * nblok if kom else 0)
        return n

    def _encoded(self, b, p):
        r = _UeBaca(b, p)
        bits = r.u32()
        kom = (bits >> 23) & 0x3f
        enk = bool(bits & (1 << 22))
        nblok = (bits >> 6) & 0xffff
        if bits & 0x3f == 0x3f:
            r.u32()
        off = r.u32() if bits & (1 << 31) else r.u64()
        asli = r.u32() if bits & (1 << 30) else r.u64()
        uk = (r.u32() if bits & (1 << 29) else r.u64()) if kom else asli
        blok = []
        if kom:
            dasar = self._ukuran_kepala(kom, nblok)
            if nblok == 1 and not enk:
                blok = [(dasar, dasar + uk)]
            else:
                i = dasar
                for _ in range(nblok):
                    s = r.u32()
                    blok.append((i, i + s))
                    i += (s + 15) & ~15 if enk else s
        return {"offset": off, "ukuran": uk, "asli": asli, "kom": kom, "blok": blok, "enkrip": enk,
                "hapus": False, "relatif": True}

    def _baca_indeks(self):
        if self.idx_size > 512 << 20:
            raise ValueError("indeks .pak terlalu besar")
        r = _UeBaca(self.j.baca(self.idx_off, self.idx_size))
        self.mount = r.fstr()
        n = r.u32()
        if self.versi < 10:
            for _ in range(n):
                path = r.fstr()
                self.entri[path] = self._entri(r)
            return
        r.u64()                                            # seed hash jalur
        if r.u32():
            r.ambil(36)
        if not r.u32():
            raise ValueError("pak tanpa direktori lengkap (dipangkas) belum didukung")
        fdi_off, fdi_size = r.u64(), r.u64()
        r.ambil(20)
        enc = r.ambil(r.u32())
        non = [self._entri(r) for _ in range(r.u32())]
        f = _UeBaca(self.j.baca(fdi_off, fdi_size))
        for _ in range(f.u32()):
            d = f.fstr()
            for _ in range(f.u32()):
                nm = f.fstr()
                o = f.i32()
                if o == -0x80000000:
                    continue
                e = self._encoded(enc, o) if o >= 0 else non[-o - 1]
                self.entri[(d[1:] if d.startswith("/") else d) + nm] = e

    def baca(self, path):
        e = self.entri[path]
        if e["enkrip"]:
            raise ValueError("berkas dienkripsi (AES)")
        if not e["kom"]:
            return self.j.baca(e["offset"] + self._ukuran_kepala(0, 0), e["asli"])
        nama = self.kompresi[e["kom"] - 1] if 0 < e["kom"] <= len(self.kompresi) else "?"
        if self.versi < 8:
            nama = {1: "zlib", 2: "gzip"}.get(e["kom"], "oodle")
        if nama not in ("zlib", "gzip"):
            raise ValueError(f"kompresi {nama or '?'} belum didukung (biasanya Oodle)")
        out = []
        for a, z in e["blok"]:
            if e["relatif"]:
                a, z = a + e["offset"], z + e["offset"]
            out.append(zlib.decompress(self.j.baca(a, z - a), 47 if nama == "gzip" else 15))
        return b"".join(out)[:e["asli"]]


def ue_pak_tulis(path, mount, berkas):
    """Patch pak v3 (tanpa kompresi) -> dibaca semua UE4/UE5 (pak versi lama tetap didukung engine)."""
    def kepala(off, data):
        return struct.pack("<QQQI", off, len(data), len(data), 0) + hashlib.sha1(data).digest() + b"\0" + \
            struct.pack("<I", 0)
    isi, idx = bytearray(), [_ue_fstr(mount), struct.pack("<I", len(berkas))]
    for nm, data in sorted(berkas.items()):
        off = len(isi)
        isi += kepala(0, data) + data
        idx += [_ue_fstr(nm), kepala(off, data)]
    idx = b"".join(idx)
    footer = struct.pack("<IIQQ", UE_PAK_MAGIC, 3, len(isi), len(idx)) + hashlib.sha1(idx).digest()
    tulis_atomik(path, bytes(isi) + idx + footer)


# ---------- game ----------
def ue_cek(d, isi):
    for nm in isi + ["."]:
        p = os.path.join(d, nm) if nm != "." else d
        if not os.path.isdir(p) or nm.lower() in ("engine", "_kerja"):
            continue
        c = ci(p, "Content")
        if c and (ci(c, "Paks") or ci(c, "Localization")):
            return True
    return False


def _ue_jalan(root):
    for akar, ds, fs in os.walk(root):
        if akar[len(root):].count(os.sep) >= 7:
            ds[:] = []
        ds[:] = [x for x in ds if not x.startswith(("_kerja", "_asli", ".")) and x.lower() not in ("binaries", "_uji_main")]
        for f in fs:
            yield akar, f


def _ue_buka(pr, p):
    """-> _UeJendela untuk .pak (lepas atau rujukan .octref ke isi APK/OBB). Pemanggil menutup fh di j.tutup."""
    if not p.endswith(".octref"):
        fh = open(p, "rb")
        j = _UeJendela(fh, 0, os.path.getsize(p))
        j.tutup = fh.close
        return j
    ref = baca_json(p)
    info = baca_json(os.path.join(pr.folder, APK_INFO))
    z_luar = zipfile.ZipFile(info["apk"])
    z = None
    for wn, zz, jenis in apk_wadah(info["apk"]):
        if wn == ref["wadah"]:
            z = _obb_zip(z_luar, wn) if jenis == "obb" else zz
            break
    if z is None:
        raise ValueError("wadah asal .pak tidak ditemukan di APK")
    zi = z.getinfo(ref["nama"])
    if zi.compress_type == 0:
        z.fp.seek(zi.header_offset)
        h = z.fp.read(30)
        nl, el = struct.unpack("<HH", h[26:30])
        j = _UeJendela(z.fp, zi.header_offset + 30 + nl + el, zi.file_size)
        j.pegang = (z, z_luar)                         # ZipFile harus tetap hidup selama dibaca

        def tutup():
            z.close()
            z_luar.close()
        j.tutup = tutup
        return j
    tmp = os.path.join(pr.kerja, "_ue_sementara")
    os.makedirs(tmp, exist_ok=True)
    t = os.path.join(tmp, f"{zi.CRC:08x}_{os.path.basename(ref['nama'])}")
    if not os.path.exists(t) or os.path.getsize(t) != zi.file_size:
        print(f"  Menyalin {os.path.basename(ref['nama'])} dari APK (terkompresi, sekali saja)...")
        with z.open(zi) as fi, open(t + ".tmp", "wb") as fo:
            shutil.copyfileobj(fi, fo, 1 << 20)
        os.replace(t + ".tmp", t)
    z_luar.close()
    fh = open(t, "rb")
    j = _UeJendela(fh, 0, zi.file_size)
    j.tutup = fh.close
    return j


def _ue_target(path):
    """'Game/Content/Localization/Game/ja/Game.locres' -> ('Game', 'ja') atau None."""
    b = path.replace("\\", "/").split("/")
    low = [x.lower() for x in b]
    if "localization" not in low or not low[-1].endswith(".locres") or len(b) < 3:
        return None
    return b[-3], b[-2]


def ue_kumpul(pr, baca_isi=True):
    """-> {target: {"budaya": {kode: sumber}, "asli": kode_native}}; sumber = dict(jenis, file, path, pak, mount)"""
    hasil, pak_err = {}, []
    paks = []
    for akar, f in _ue_jalan(pr.root):
        fl = f.lower()
        p = os.path.join(akar, f)
        rel = os.path.relpath(p, pr.root).replace(os.sep, "/")
        if fl.endswith(".locres"):
            t = _ue_target(rel)
            if t and t[0].lower() not in UE_LEWATI_TARGET:
                hasil.setdefault(t[0], {"budaya": {}, "asli": ""})["budaya"][t[1]] = {"jenis": "lepas", "file": rel}
        elif fl.endswith(".locmeta"):
            t = rel.split("/")
            if len(t) >= 2 and t[-2].lower() not in UE_LEWATI_TARGET:
                hasil.setdefault(t[-2], {"budaya": {}, "asli": ""})["asli"] = ue_locmeta_budaya(_baca(p, "rb"))
        elif (fl.endswith(".pak") or fl.endswith(".pak.octref")) and "_oct_p.pak" not in fl:
            paks.append((p, rel))
    # pak prioritas tinggi (_P) dibaca belakangan supaya menimpa
    paks.sort(key=lambda x: (x[1].lower().replace(".octref", "").endswith("_p.pak"), x[1].lower()))
    for p, rel in paks:
        try:
            j = _ue_buka(pr, p)
        except Exception as ex:
            pak_err.append(f"{rel}: {ex}")
            continue
        try:
            pk = UePak(j, rel)
            for path, e in pk.entri.items():
                pl = path.lower()
                if e["hapus"]:
                    continue
                if pl.endswith(".locres"):
                    t = _ue_target(path)
                    if t and t[0].lower() not in UE_LEWATI_TARGET:
                        hasil.setdefault(t[0], {"budaya": {}, "asli": ""})["budaya"][t[1]] = {
                            "jenis": "pak", "file": rel, "path": path, "mount": pk.mount}
                elif pl.endswith(".locmeta"):
                    t = path.split("/")
                    if len(t) >= 2 and t[-2].lower() not in UE_LEWATI_TARGET:
                        try:
                            hasil.setdefault(t[-2], {"budaya": {}, "asli": ""})["asli"] = ue_locmeta_budaya(pk.baca(path))
                        except Exception:
                            pass
        except Exception as ex:
            pak_err.append(f"{rel}: {ex}")
        finally:
            j.tutup()
    return {k: v for k, v in hasil.items() if v["budaya"]}, pak_err


def ue_baca_sumber(pr, s):
    if s["jenis"] == "lepas":
        return _baca(os.path.join(pr.root, s["file"]), "rb")
    j = _ue_buka(pr, os.path.join(pr.root, s["file"]))
    try:
        return UePak(j).baca(s["path"])
    finally:
        j.tutup()


def ue_pilih_budaya(info):
    bud = info["budaya"]
    low = {k.lower(): k for k in bud}
    ingin = str(SET.get("ue_budaya") or "").lower()
    if ingin and ingin in low:
        return low[ingin]
    kode = UE_BAHASA.get(SET.get("bahasa_sumber"))
    if kode:
        for k in bud:
            if k.lower().split("-")[0] == kode:
                return k
    if info["asli"] and info["asli"].lower() in low:
        return low[info["asli"].lower()]
    for c in ("en", "ja"):
        for k in bud:
            if k.lower().split("-")[0] == c:
                return k
    return sorted(bud)[0]


def _ue_layak(t):
    if not t or not t.strip():
        return False
    if not re.search(r"[^\W\d_]", t):
        return False
    if re.fullmatch(r"[\w./\\:-]+\.(png|jpg|wav|ogg|uasset|umap|json|txt|ini)", t.strip(), re.I):
        return False
    return True


def ue_ekstrak(pr):
    data, err = ue_kumpul(pr)
    for e in err:
        print(f"  [!] {e}")
    if not data:
        if err:
            print("  Teks Unreal tersimpan di .pak yang tidak bisa dibaca (lihat alasan di atas).")
        else:
            print("  Tidak ada file .locres (game ini tidak memakai sistem lokalisasi Unreal; teks ada di .uasset).")
        return []
    out, ket = [], {}
    for target in sorted(data):
        info = data[target]
        bud = ue_pilih_budaya(info)
        try:
            lr = ue_locres_baca(ue_baca_sumber(pr, info["budaya"][bud]))
        except Exception as ex:
            print(f"  [!] {target}/{bud}: {ex}")
            continue
        n = 0
        for nn, _, kunci in lr["ns"]:
            for k, _, _, t in kunci:
                if _ue_layak(t):
                    out.append(entri(target, f"{nn}::{k}", t, "dialog"))
                    n += 1
        ket[target] = (bud, n, sorted(info["budaya"]))
    for t, (bud, n, semua) in ket.items():
        print(f"  {t}: {n} teks dari bahasa '{bud}' (tersedia: {', '.join(semua)})")
    return out


def ue_inject(pr, entries, lap):
    data, err = ue_kumpul(pr)
    for e in err:
        print(f"  [!] {e}")
    per = {}
    for e in entries:
        per.setdefault(e["file"], {})[e["path"]] = e
    semua_budaya = SET.get("ue_semua_budaya", True)
    patch = {}                                             # (dir paks, mount, stem) -> {path: bytes}
    n = 0
    for target, info in data.items():
        daftar = per.get(target)
        if not daftar:
            continue
        bud_sumber = ue_pilih_budaya(info)
        pilih = sorted(info["budaya"]) if semua_budaya else [bud_sumber]
        for bud in pilih:
            s = info["budaya"][bud]
            try:
                if s["jenis"] == "lepas":
                    p = os.path.join(pr.root, s["file"])
                    lr = ue_locres_baca(_baca(pr.cadangkan(p), "rb"))
                else:
                    lr = ue_locres_baca(ue_baca_sumber(pr, s))
            except Exception as ex:
                print(f"  [!] {target}/{bud}: {ex}")
                continue
            beda = 0
            ns_baru = []
            for nn, nh, kunci in lr["ns"]:
                kb = []
                for k, kh, sh, t in kunci:
                    e = daftar.get(f"{nn}::{k}")
                    if e:
                        tl = terjemahan_valid(e, KODE_UE, lap) if bud == bud_sumber else (
                            e.get("translation") or "").strip() or None
                        if tl is not None and bud != bud_sumber:
                            # bahasa lain: hanya kalau kodenya cocok dengan teks bahasa itu sendiri
                            if sorted(KODE_UE.findall(tl)) != sorted(KODE_UE.findall(t)):
                                tl = None
                        if tl is not None and tl != t:
                            t = tl
                            beda += 1
                            if bud == bud_sumber:
                                lap.dipakai += 1
                    kb.append((k, kh, sh, t))
                ns_baru.append((nn, nh, kb))
            if not beda:
                continue
            lr["ns"] = ns_baru
            b = ue_locres_tulis(lr)
            if s["jenis"] == "lepas":
                tulis_atomik(os.path.join(pr.root, s["file"]), b)
            else:
                d = os.path.dirname(s["file"].replace(".octref", ""))
                stem = re.sub(r"(?i)\.pak(\.octref)?$", "", os.path.basename(s["file"]))
                stem = re.sub(r"(?i)_p$", "", stem)
                patch.setdefault((d, s["mount"], stem), {})[s["path"]] = b
            n += 1
    for (d, mount, stem), berkas in patch.items():
        out = os.path.join(pr.root, *d.split("/"), f"{stem}_OCT_P.pak") if d else os.path.join(pr.root, f"{stem}_OCT_P.pak")
        ue_pak_tulis(out, mount, berkas)
        pr.catat_baru(out)
        print(f"  Patch pak dibuat: {os.path.relpath(out, pr.root)} ({len(berkas)} locres)")
        if any(f.lower().endswith(".sig") for f in os.listdir(os.path.dirname(out))):
            print("  [!] Game ini memakai tanda tangan pak (.sig). Bila teks tidak berubah, game menolak pak tambahan.")
    return n


# ==========================================================
# GAMEMAKER (data.win / game.droid / game.unx / game.ios): tabel teks STRG
# ==========================================================
GM_NAMA_DATA = ("data.win", "game.droid", "game.unx", "game.ios", "data.droid")
KODE_GM = re.compile(r"\\[nrt#\"']|#|\[[^\[\]\n]{1,40}\]|%[sd0-9]|\{[0-9a-zA-Z_]{1,20}\}|\$[0-9]")
RE_GM_JEPANG = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\uff01-\uff9f]")
RE_GM_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*")
RE_GM_BUKAN = re.compile(r"(?i)^(gml_|spr_|obj_|snd_|rm_|scr_|bg_|fnt_|sh_|tl_|seq_|@@)|"
                         r"\.(png|jpg|ogg|wav|mp3|ini|json|txt|csv|sav|dat|ttf|otf|gml|yy)$|^[a-z]+://")
RE_GM_SHADER = re.compile(r"gl_|uniform\s|varying\s|attribute\s|precision\s|#define|#version|void\s+main|float\d")


def gm_file(root):
    for n in GM_NAMA_DATA:
        p = ci(root, n)
        if p and os.path.isfile(p):
            with open(p, "rb") as f:
                if f.read(4) == b"FORM":
                    return p
    return None


def gm_cek(d, isi):
    return any(f.lower() in GM_NAMA_DATA for f in isi) and gm_file(d) is not None


def gm_chunk(b):
    """-> {nama: (awal_data, ukuran)} dan urutan nama."""
    if b[:4] != b"FORM":
        raise ValueError("bukan data GameMaker (FORM)")
    akhir = 8 + struct.unpack_from("<I", b, 4)[0]
    p, out, urut = 8, {}, []
    while p + 8 <= min(akhir, len(b)):
        nm = b[p:p + 4].decode("latin-1")
        n = struct.unpack_from("<I", b, p + 4)[0]
        out[nm] = (p + 8, n)
        urut.append(nm)
        p += 8 + n
    if "STRG" not in out:
        raise ValueError("chunk STRG tidak ada")
    return out, urut


def gm_teks(b):
    """-> [(indeks, pointer_ke_panjang, teks)] dari STRG."""
    ch, _ = gm_chunk(b)
    a, _ = ch["STRG"]
    n = struct.unpack_from("<I", b, a)[0]
    out = []
    for i in range(n):
        ptr = struct.unpack_from("<I", b, a + 4 + 4 * i)[0]
        if ptr + 4 > len(b):
            continue
        ln = struct.unpack_from("<I", b, ptr)[0]
        raw = b[ptr + 4:ptr + 4 + ln]
        try:
            out.append((i, ptr, raw.decode("utf-8")))
        except UnicodeDecodeError:
            pass
    return out


def gm_layak(t):
    s = t.strip()
    if len(s) < 2 or "\0" in t:
        return False
    if RE_GM_SHADER.search(t) or RE_GM_BUKAN.search(s):
        return False
    if RE_GM_JEPANG.search(t):
        return not re.search(r"[/\\]\S*\.\w{2,4}$", s)
    if RE_GM_IDENT.fullmatch(s):
        return False                                        # nama aset/variabel/fungsi
    if not re.search(r"[A-Za-z]{2}", s):
        return False
    if re.search(r"[;{}=]|\)\s*\(|^\s*(var|if|return|function)\b", s):
        return False                                        # potongan kode
    return bool(re.search(r"\s|[.!?…,:]$|[.!?]\s", s))


def gm_ekstrak(pr):
    p = gm_file(pr.root)
    b = _baca(p, "rb")
    rel = pr.rel(p)
    out = []
    for i, _, t in gm_teks(b):
        if gm_layak(t):
            out.append(entri(rel, f"S{i}", t, "dialog"))
    if not out:
        print("  STRG tidak berisi teks cerita. Bila game dibuat dengan YYC, teks tersimpan di kode mesin (tidak bisa).")
    return out


def gm_inject(pr, entries, lap):
    p = gm_file(pr.root)
    rel = pr.rel(p)
    daftar = {e["path"]: e for e in entries if e["file"] == rel}
    if not daftar:
        return 0
    b = bytearray(_baca(pr.cadangkan(p), "rb"))
    ch, urut = gm_chunk(b)
    a, _ = ch["STRG"]
    tambahan = bytearray()
    dasar = len(b)
    pad = (-dasar) % 4
    dasar += pad
    tambahan += bytes(pad)
    for i, ptr, t in gm_teks(b):
        e = daftar.get(f"S{i}")
        if not e:
            continue
        tl = terjemahan_valid(e, KODE_GM, lap)
        if tl is None:
            continue
        baru = tl.encode("utf-8")
        lama = struct.unpack_from("<I", b, ptr)[0]
        if len(baru) <= lama:
            # muat di tempat: konten tetap di alamat yang sama (rujukan lain ke string ini tetap sah)
            b[ptr:ptr + 4] = struct.pack("<I", len(baru))
            b[ptr + 4:ptr + 4 + lama + 1] = baru + bytes(lama - len(baru) + 1)
        else:
            # lebih panjang: taruh di ujung file (di dalam chunk terakhir), pointer STRG diarahkan ke sana
            posisi = dasar + len(tambahan)
            tambahan += struct.pack("<I", len(baru)) + baru + b"\0"
            tambahan += bytes((-len(tambahan)) % 4)
            struct.pack_into("<I", b, a + 4 + 4 * i, posisi)
        lap.dipakai += 1
    if len(tambahan) > pad:
        terakhir = urut[-1]
        aw, uk = ch[terakhir]
        if aw + uk != len(b):
            raise ValueError("data GameMaker tidak berakhir di chunk terakhir; tidak aman ditambah")
        struct.pack_into("<I", b, aw - 4, uk + len(tambahan))
        b += tambahan
        struct.pack_into("<I", b, 4, len(b) - 8)
    tulis_atomik(p, bytes(b))
    return 1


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
            pass
    return None


# ==========================================================
# TEKS TERSTRUKTUR (dipakai Godot & Unity): JSON dengan posisi, file dialog, kunci teks
# ==========================================================
KUNCI_TEKS = {"text", "texts", "line", "lines", "dialog", "dialogue", "dialogs", "dialogues", "msg", "content", "body",
              "title", "caption", "subtitle", "subtitles", "description", "desc", "tooltip", "tooltip_text", "hint",
              "hint_tooltip", "label", "question", "answer", "choice", "choices", "option", "options", "prompt",
              "placeholder_text", "dialog_text", "bbcode_text", "window_title", "display_name", "displayname",
              "flavor", "flavor_text", "summary", "story", "narration", "info", "note", "speech", "sentence",
              "sentences", "m_text", "m_localized", "localized", "value_text", "button_text", "header", "footer"}
KUNCI_NAMA = {"speaker", "character", "name", "chara", "talker", "actor", "who", "m_speaker"}
KUNCI_BUKAN = {"id", "key", "keys", "type", "image", "img", "icon", "sound", "sfx", "bgm", "voice", "se", "path", "file",
               "anim", "animation", "portrait", "event", "event_id", "scene", "next", "flag", "var", "variable",
               "condition", "if", "script", "method", "signal", "target", "label_id", "jump", "font", "color",
               "uid", "guid", "url", "tag", "tags", "class", "node", "resource", "texture", "sprite", "music"}
RE_JALUR_FILE = re.compile(r"^(?:res|user|uid|https?|file)://|^[\w./\\-]+\.(?:png|jpe?g|webp|ogg|wav|mp3|tscn|scn|tres|res|gd|"
                           r"gdc|json|txt|csv|ttf|otf|shader|anim|prefab|asset|mat|cs)$", re.I)


def layak_teks_umum(s, kuat=False):
    """String yang wajar dianggap kalimat/teks tampilan (bukan id, jalur file, atau kode)."""
    t = (s or "").strip()
    if not t or not HURUF.search(t) or bukan_teks(t) or RE_JALUR_FILE.search(t):
        return False
    if JP.search(t):
        return True
    if " " not in t:
        if "_" in t or re.search(r"[a-z][A-Z]", t) or re.fullmatch(r"[A-Z0-9_.\-]+", t) and len(t) > 3:
            return False                       # id_biasa, camelCase, KUNCI_TERJEMAHAN
        return kuat and len(t) <= 40
    return True


class JsonPos:
    """Parser JSON kecil yang mencatat posisi setiap string -> isi bisa diganti tanpa mengubah format file."""

    def __init__(self, teks):
        self.t, self.i, self.str = teks, 0, []          # str: [(mulai, akhir, nilai, jalur(list))]
        self.akar = self._nilai([])
        self._ws()
        if self.i != len(self.t):
            raise ValueError("sisa data setelah JSON")

    def _ws(self):
        t, i = self.t, self.i
        while i < len(t) and t[i] in " \t\r\n\ufeff":
            i += 1
        self.i = i

    def _nilai(self, jalur):
        self._ws()
        c = self.t[self.i:self.i + 1]
        if c == "{":
            self.i += 1
            d = {}
            self._ws()
            if self.t[self.i] == "}":
                self.i += 1
                return d
            while True:
                self._ws()
                k = self._string(None)
                self._ws()
                if self.t[self.i] != ":":
                    raise ValueError("':' hilang")
                self.i += 1
                d[k] = self._nilai(jalur + [k])
                self._ws()
                c = self.t[self.i]
                self.i += 1
                if c == "}":
                    return d
                if c != ",":
                    raise ValueError("',' hilang")
        if c == "[":
            self.i += 1
            a = []
            self._ws()
            if self.t[self.i] == "]":
                self.i += 1
                return a
            while True:
                a.append(self._nilai(jalur + [len(a)]))
                self._ws()
                c = self.t[self.i]
                self.i += 1
                if c == "]":
                    return a
                if c != ",":
                    raise ValueError("',' hilang")
        if c == '"':
            return self._string(jalur)
        m = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|true|false|null").match(self.t, self.i)
        if not m:
            raise ValueError(f"karakter tak terduga di posisi {self.i}")
        self.i = m.end()
        return json.loads(m.group(0))

    def _string(self, jalur):
        a = self.i
        m = re.compile(r'"(?:[^"\\]|\\.)*"', re.S).match(self.t, a)
        if not m:
            raise ValueError("string tidak tertutup")
        self.i = m.end()
        v = json.loads(m.group(0))
        if jalur is not None:
            self.str.append((a, m.end(), v, jalur))
        return v


def json_tulis_str(s, ascii_=False):
    return json.dumps(s, ensure_ascii=ascii_)


def json_ambil(teks, nama_file=""):
    """-> [(mulai, akhir, teks_asli, jenis, pembicara, awalan)] string teks dalam JSON (kunci teks / Ink / huruf Jepang)."""
    jp = JsonPos(teks)
    ink = isinstance(jp.akar, dict) and "inkVersion" in jp.akar
    out = []
    for a, b, v, jalur in jp.str:
        if not isinstance(v, str) or not v.strip():
            continue
        kunci = next((str(x).lower() for x in reversed(jalur) if isinstance(x, str)), "")
        if ink:
            if v.startswith("^") and layak_teks_umum(v[1:], True):
                out.append((a, b, v[1:], "dialog", "", "^"))
            continue
        if kunci in KUNCI_BUKAN:
            continue
        jenis = None
        if kunci in KUNCI_TEKS:
            if layak_teks_umum(v, True):
                jenis = "pilihan" if kunci.startswith(("choice", "option", "answer")) else "dialog"
        elif kunci in ("display_name", "displayname"):
            jenis = "nama"
        elif JP.search(v) and kunci not in KUNCI_NAMA and layak_teks_umum(v):
            jenis = "dialog"
        if not jenis:
            continue
        pem = ""
        induk = jp.akar
        for x in jalur[:-1]:
            induk = induk[x]
        if isinstance(induk, list) and len(jalur) >= 2:
            induk = jp.akar
            for x in jalur[:-2]:
                induk = induk[x]
        if isinstance(induk, dict):
            for k in KUNCI_NAMA:
                for kk, vv in induk.items():
                    if kk.lower() == k and isinstance(vv, str) and vv.strip() and vv != v:
                        pem = vv.strip()
                        break
                if pem:
                    break
        out.append((a, b, v, jenis, pem, ""))
    return out


def json_ganti(teks, ganti):
    """ganti: {mulai: (akhir, teks_baru, awalan)} -> teks JSON baru (format lain tidak berubah)."""
    bagian, i = [], 0
    pakai_ascii = "\\u" in teks and not re.search(r"[^\x00-\x7f]", teks)
    for a in sorted(ganti):
        b, baru, awal = ganti[a]
        bagian.append(teks[i:a])
        bagian.append(json_tulis_str(awal + baru, pakai_ascii))
        i = b
    bagian.append(teks[i:])
    hasil = "".join(bagian)
    json.loads(hasil)                       # pastikan tetap JSON sah
    return hasil


# ---------- file dialog berbasis baris: Dialogic 2 (.dtl), Dialogue Manager (.dialogue) ----------
RE_DTL_LEWAT = re.compile(r"^\s*(?:#|\[|label\b|jump\b|return\b|if\b|elif\b|else\b|set\b|join\b|leave\b|update\b|do\b|"
                          r"await\b|wait\b|style\b|signal\b|history\b|end\b)|^\s*$")
RE_DLG_LEWAT = re.compile(r"^\s*(?:#|~|=>|<=|if\b|elif\b|else\b|while\b|match\b|when\b|do!?\b|set\b|import\b|using\b|"
                          r"\$>|%|\[\[|\[if\b|\[ID:)|^\s*$")
RE_BARIS_UCAP = re.compile(r"^(\s*)(?:([^\s:\[\]#\"{}\-][^:\[\]#\"{}]{0,40}?)(\s*\([^()\n]*\))?\s*:\s+)?(\S.*?)\s*$")


def baris_dialog_ambil(teks, jenis_file):
    """-> [(no_baris, mulai_kolom, akhir_kolom, teks, jenis, pembicara)]"""
    lewat = RE_DTL_LEWAT if jenis_file == "dtl" else RE_DLG_LEWAT
    out = []
    for no, baris in enumerate(teks.split("\n")):
        b = baris.rstrip("\r")
        if lewat.match(b):
            continue
        m = re.match(r"^(\s*)-\s+(.*)$", b)
        if m:
            isi = m.group(2)
            ekor = re.search(r"\s*(?:\|.*|=>.*|\[if\b.*\]|\[ID:[^\]]*\])\s*$", isi)
            badan = isi[:ekor.start()] if ekor else isi
            if badan.strip() and layak_teks_umum(badan, True):
                a = m.start(2)
                out.append((no, a, a + len(badan.rstrip()), badan.rstrip(), "pilihan", ""))
            continue
        m = RE_BARIS_UCAP.match(b)
        if not m or not m.group(4):
            continue
        isi = m.group(4)
        ekor = re.search(r"\s*\[ID:[^\]]*\]\s*$", isi)
        if ekor:
            isi = isi[:ekor.start()]
        if not layak_teks_umum(isi, True):
            continue
        a = m.start(4)
        out.append((no, a, a + len(isi), isi, "dialog", (m.group(2) or "").strip()))
    return out


def baris_dialog_ganti(teks, ganti):
    """ganti: {no_baris: (mulai, akhir, baru)}"""
    br = teks.split("\n")
    for no, (a, b, baru) in ganti.items():
        if 0 <= no < len(br):
            baru = re.sub(r"\s*\n\s*", " ", baru)
            br[no] = br[no][:a] + baru + br[no][b:]
    return "\n".join(br)


# ==========================================================
# GODOT 3.x / 4.x  (.pck, .pck di dalam .exe, atau file lepas di folder assets APK)
# Teks: tabel terjemahan bawaan (.translation), scene (.scn/.tscn), resource (.res/.tres), file dialog
# (Dialogic .dtl/.json, Dialogue Manager .dialogue, Ink .json, JSON lain). Skrip (.gd/.gdc) TIDAK disentuh.
# Inject: file pengganti dimasukkan ke .pck yang dibangun ulang dari salinan ASLI (atau file lepas ditimpa).
# ==========================================================
KODE_GODOT = re.compile(r"\[/?[A-Za-z_][^\[\]\n]{0,80}\]|\{\{?[^{}\n]{0,60}\}?\}|%[-+ 0-9.]*[sdifcxXo]|%%|\$\w+")
GD_MAGIC = b"GDPC"
PROP_UI_GODOT = {"text", "tooltip_text", "hint_tooltip", "placeholder_text", "dialog_text", "window_title", "title",
                 "bbcode_text", "ok_button_text", "cancel_button_text"}
EKS_DIALOG_GODOT = (".dtl", ".dialogue")

_SMAZ = (' |the|e|t|a|of|o|and|i|n|s|e |r| th| t|in|he|th|h|he |to|\r\n|l|s |d| a|an|er|c| o|d |on| of|re|of '
         '|t |, |is|u|at|   |n |or|which|f|m|as|it|that|\n|was|en|  | w|es| an| i|\r|f |g|p|nd| s|nd |ed |w|e'
         'd|http://|for|te|ing|y |The| c|ti|r |his|st| in|ar|nt|,| to|y|ng| h|with|le|al|to |b|ou|be|were| b|'
         'se|o |ent|ha|ng |their|"|hi|from| f|in |de|ion|me|v|.|ve|all|re |ri|ro|is |co|f t|are|ea|. |her| m|'
         'er | p|es |by|they|di|ra|ic|not|s, |d t|at |ce|la|h |ne|as |tio|on |n t|io|we| a |om|, a|s o|ur|li|'
         'll|ch|had|this|e t|g |e\r\n| wh|ere| co|e o|a |us| d|ss|\n\r\n|\r\n\r|="| be| e|s a|ma|one|t t|or |'
         'but|el|so|l |e s|s,|no|ter| wa|iv|ho|e a| r|hat|s t|ns|ch |wh|tr|ut|/|have|ly |ta| ha| on|tha|-| l|'
         'ati|en |pe| re|there|ass|si| fo|wa|ec|our|who|its|z|fo|rs|>|ot|un|<|im|th |nc|ate|><|ver|ad| we|ly|'
         'ee| n|id| cl|ac|il|</|rt| wi|div|e, | it|whi| ma|ge|x|e c|men|.com').split("|")
_SMAZ_B = [x.encode("latin-1") for x in _SMAZ]


def smaz_buka(b):
    out, i = bytearray(), 0
    while i < len(b):
        c = b[i]
        if c == 254:
            out.append(b[i + 1])
            i += 2
        elif c == 255:
            n = b[i + 1] + 1
            out += b[i + 2:i + 2 + n]
            i += 2 + n
        else:
            out += _SMAZ_B[c]
            i += 1
    return bytes(out)


def gd_hash(s, d=0):
    """Fungsi hash tabel terjemahan Godot (OptimizedTranslation / PHashTranslation)."""
    if d == 0:
        d = 0x1000193
    for ch in s.encode("utf-8"):
        if ch >= 0x80:
            ch = ch - 256           # char bertanda (signed) seperti di C++
        d = ((d * 0x1000193) & 0xFFFFFFFF) ^ (ch & 0xFFFFFFFF)
    return d & 0xFFFFFFFF


class Pck:
    """Arsip PCK Godot (berdiri sendiri, atau menempel di akhir .exe/.x86_64)."""

    def __init__(self, path):
        self.path, self.files, self.terenkripsi = path, {}, False
        with open(path, "rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(0)
            awal = 0
            if f.read(4) != GD_MAGIC:
                if n < 32:
                    raise ValueError("bukan PCK Godot")
                f.seek(n - 4)
                if f.read(4) != GD_MAGIC:
                    raise ValueError("bukan PCK Godot")
                f.seek(n - 12)
                ds = struct.unpack("<Q", f.read(8))[0]
                awal = n - 12 - ds
                if awal < 0:
                    raise ValueError("PCK tertanam rusak")
                f.seek(awal)
                if f.read(4) != GD_MAGIC:
                    raise ValueError("PCK tertanam tidak ditemukan")
            self.awal, self.ukuran_file = awal, n
            self.versi, mj, mn, pt = struct.unpack("<4I", f.read(16))
            self.godot = (mj, mn, pt)
            self.flags, self.base, self.dir_ofs = 0, 0, 0
            if self.versi not in (1, 2, 3):
                raise ValueError(f"format PCK versi {self.versi} belum didukung")
            if self.versi >= 2:
                self.flags, self.base = struct.unpack("<IQ", f.read(12))
            if self.versi == 3:
                self.dir_ofs = struct.unpack("<Q", f.read(8))[0]
            if self.flags & 1:
                self.terenkripsi = True
                return
            if self.versi == 3:
                f.seek(awal + self.dir_ofs)
            else:
                f.read(64)
            if self.versi >= 3 or (self.versi == 2 and (self.flags & 2)):
                dasar = awal + self.base
            elif self.versi == 2:
                dasar = self.base if self.base >= awal else awal + self.base
            else:
                dasar = 0
            jml = struct.unpack("<I", f.read(4))[0]
            for _ in range(jml):
                sl = struct.unpack("<I", f.read(4))[0]
                nama = f.read(sl).rstrip(b"\0").decode("utf-8", "replace")
                ofs, ukuran = struct.unpack("<QQ", f.read(16))
                md5 = f.read(16)
                fl = struct.unpack("<I", f.read(4))[0] if self.versi >= 2 else 0
                self.files[nama] = [dasar + ofs, ukuran, md5, fl]

    @staticmethod
    def rel(nama):
        return nama[6:] if nama.startswith("res://") else nama

    def daftar(self):
        return {self.rel(k): k for k, v in self.files.items() if not v[3] & 2}

    def baca(self, nama):
        ofs, ukuran, _, fl = self.files[nama]
        if fl & 1:
            raise ValueError("file terenkripsi")
        with open(self.path, "rb") as f:
            f.seek(ofs)
            return f.read(ukuran)

    def tulis_ulang(self, tujuan, ganti):
        """Bangun PCK baru: semua file disalin dari arsip ini, kecuali yang ada di 'ganti' {nama_asli: bytes}."""
        import hashlib
        tmp = tujuan + ".tmp"
        urut = list(self.files.items())
        ratakan = 32 if self.versi >= 2 else 16
        pad = lambda n, a: (a - n % a) % a
        with open(self.path, "rb") as src, open(tmp, "wb") as o:
            if self.awal:
                src.seek(0)
                sisa = self.awal
                while sisa:
                    blok = src.read(min(sisa, 1 << 20))
                    o.write(blok)
                    sisa -= len(blok)
            mulai = o.tell()
            ukuran_isi = {k: (len(ganti[k]) if k in ganti else v[1]) for k, v in urut}

            def tulis_dir(posisi):
                for k, v in urut:
                    b = k.encode("utf-8")
                    p = pad(len(b), 4)
                    o.write(struct.pack("<I", len(b) + p) + b + b"\0" * p)
                    o.write(struct.pack("<QQ", posisi[k], ukuran_isi[k]))
                    o.write(hashlib.md5(ganti[k]).digest() if k in ganti else v[2])
                    if self.versi >= 2:
                        o.write(struct.pack("<I", v[3]))

            def tulis_isi():
                for k, v in urut:
                    o.write(b"\0" * pad(o.tell() - mulai, ratakan))
                    if k in ganti:
                        o.write(ganti[k])
                    else:
                        src.seek(v[0])
                        sisa = v[1]
                        while sisa:
                            blok = src.read(min(sisa, 1 << 20))
                            if not blok:
                                raise ValueError("PCK asli terpotong")
                            o.write(blok)
                            sisa -= len(blok)

            def posisi_dari(dasar_isi):
                pos, p = {}, dasar_isi
                for k, _ in urut:
                    p += pad(p - mulai, ratakan)
                    pos[k] = p
                    p += ukuran_isi[k]
                return pos

            mj, mn, pt = self.godot
            o.write(GD_MAGIC + struct.pack("<4I", self.versi, mj, mn, pt))
            if self.versi == 3:
                pos_hdr = o.tell()
                o.write(struct.pack("<IQQ", self.flags, 0, 0) + b"\0" * 64)
                o.write(b"\0" * pad(o.tell() - mulai, ratakan))
                base = o.tell() - mulai
                pos = posisi_dari(o.tell())
                tulis_isi()
                o.write(b"\0" * pad(o.tell() - mulai, ratakan))
                dir_ofs = o.tell() - mulai
                o.write(struct.pack("<I", len(urut)))
                tulis_dir({k: pos[k] - mulai - base for k in pos})
                akhir = o.tell()
                o.seek(pos_hdr)
                o.write(struct.pack("<IQQ", self.flags, base, dir_ofs))
                o.seek(akhir)
            else:
                pos_hdr = o.tell()
                if self.versi == 2:
                    o.write(struct.pack("<IQ", self.flags, 0))
                o.write(b"\0" * 64 + struct.pack("<I", len(urut)))
                dir_awal = o.tell()
                tulis_dir({k: 0 for k, _ in urut})                 # ukur dulu, isi posisinya belakangan
                dir_akhir = o.tell()
                o.write(b"\0" * pad(o.tell() - mulai, ratakan))
                base_abs = o.tell()
                pos = posisi_dari(base_abs)
                tulis_isi()
                akhir = o.tell()
                if self.versi == 2:
                    rel = bool(self.flags & 2) or not self.awal
                    base_simpan = base_abs - mulai if rel else base_abs
                    o.seek(pos_hdr)
                    o.write(struct.pack("<IQ", self.flags, base_simpan))
                    posisi = {k: pos[k] - base_abs for k in pos}
                else:
                    posisi = pos                                   # Godot 3: posisi absolut di dalam file
                o.seek(dir_awal)
                tulis_dir(posisi)
                assert o.tell() == dir_akhir
                o.seek(akhir)
            if self.awal:
                o.write(b"\0" * pad(o.tell() - self.awal + 12, 8))
                o.write(struct.pack("<Q", o.tell() - mulai) + GD_MAGIC)
        os.replace(tmp, tujuan)


class GdRes:
    """Resource biner Godot (RSRC): dibaca utuh; string bisa diganti dengan menyambung ulang byte-nya,
    jadi bagian lain file tetap identik byte per byte."""
    TEKS_TIPE = {5: "s", 44: "sn"}

    def __init__(self, data):
        self.d = data
        if data[:4] == b"RSCC":
            raise ValueError("resource terkompresi (RSCC) belum didukung")
        if data[:4] != b"RSRC":
            raise ValueError("bukan resource biner Godot")
        self.p = 4
        if self._u32():
            raise ValueError("resource big-endian belum didukung")
        real64 = self._u32()
        self.major, self.minor, self.fmt = self._u32(), self._u32(), self._u32()
        self.tipe = self._ustr()[0]
        self.pos_md5 = self.p
        self.p += 8
        flags = 0
        if self.major >= 4:
            flags = self._u32()
            self.p += 8
            if flags & 8:
                self._ustr()
            self.p += 11 * 4
            self.real = 8 if flags & 4 else 4
            self.col = 4
        else:
            self.p += 14 * 4
            self.real = 8 if real64 else 4
            self.col = self.real
        self.nama = [self._ustr()[0] for _ in range(self._u32())]
        for _ in range(self._u32()):
            self._ustr()
            self._ustr()
            if self.major >= 4 and flags & 2:
                self.p += 8
        self.internal = []
        for _ in range(self._u32()):
            path = self._ustr()[0]
            pos = self.p
            self.internal.append([path, pos, self._u64()])
        self.res = []
        for path, _, ofs in self.internal:
            self.p = ofs
            tipe = self._ustr()[0]
            props = []
            for _ in range(self._u32()):
                nm = self._gstr()
                props.append((nm, self._var()))
            self.res.append((tipe, props, path))

    # --- pembaca dasar ---
    def _u32(self):
        v = struct.unpack_from("<I", self.d, self.p)[0]
        self.p += 4
        return v

    def _u64(self):
        v = struct.unpack_from("<Q", self.d, self.p)[0]
        self.p += 8
        return v

    def _ustr(self):
        a = self.p
        n = self._u32()
        if n > len(self.d) - self.p:
            raise ValueError("panjang string rusak")
        s = self.d[self.p:self.p + n].decode("utf-8", "replace").rstrip("\0")
        self.p += n
        return s, a, self.p

    def _gstr(self):
        i = self._u32()
        if i & 0x80000000:
            n = i & 0x7FFFFFFF
            s = self.d[self.p:self.p + n].decode("utf-8", "replace")
            self.p += n
            return s
        return self.nama[i]

    def _var(self):
        a = self.p
        t = self._u32()
        r, c = self.real, self.col
        tetap = {1: 0, 2: 4, 3: 4, 4: r, 10: 2 * r, 11: 4 * r, 12: 3 * r, 13: 4 * r, 14: 4 * r, 15: 6 * r, 16: 9 * r,
                 17: 12 * r, 18: 6 * r, 20: 4 * c, 23: 4, 40: 8, 41: 8, 42: 0, 43: 0, 45: 8, 46: 16, 47: 12, 50: 4 * r,
                 51: 16, 52: 16 * r}
        if t in tetap:
            if t == 3:
                v = struct.unpack_from("<i", self.d, self.p)[0]
                self.p += 4
                return ("int", v, a, self.p)
            self.p += tetap[t]
            return ("x", None, a, self.p)
        if t in (5, 44):
            s, sa, sb = self._ustr()
            return (self.TEKS_TIPE[t], s, a, sb, sa)
        if t == 22:
            nn = struct.unpack_from("<H", self.d, self.p)[0]
            ns = struct.unpack_from("<H", self.d, self.p + 2)[0] & 0x7FFF
            self.p += 4
            if self.fmt < 3:
                ns += 1
            for _ in range(nn + ns):
                self._gstr()
            return ("x", None, a, self.p)
        if t == 24:
            ot = self._u32()
            if ot == 1:
                self._ustr()
                self._ustr()
            elif ot in (2, 3):
                self.p += 4
            elif ot != 0:
                raise ValueError("objek resource tak dikenal")
            return ("x", None, a, self.p)
        if t == 26:
            n = self._u32() & 0x7FFFFFFF
            isi = [(self._var(), self._var()) for _ in range(n)]
            return ("dict", isi, a, self.p)
        if t == 30:
            n = self._u32() & 0x7FFFFFFF
            return ("arr", [self._var() for _ in range(n)], a, self.p)
        if t == 31:
            n = self._u32()
            isi = self.d[self.p:self.p + n]
            self.p += n + (4 - n % 4) % 4
            return ("bytes", isi, a, self.p)
        if t == 32:
            n = self._u32()
            isi = list(struct.unpack_from(f"<{n}i", self.d, self.p))
            self.p += 4 * n
            return ("ints", isi, a, self.p)
        if t == 34:
            n = self._u32()
            return ("sarr", self._sarr(n), a, self.p)
        lebar = {33: 4 if self.major >= 4 else r, 35: 3 * r, 36: 16, 37: 2 * r, 48: 8, 49: 8, 53: 4 * r}
        if t in lebar:
            n = self._u32()
            self.p += n * lebar[t]
            return ("x", None, a, self.p)
        raise ValueError(f"tipe data {t} belum didukung")

    def _sarr(self, n):
        out = []
        for _ in range(n):
            s, sa, sb = self._ustr()
            out.append(("s", s, sa, sb, sa))
        return out

    # --- penulis ---
    @staticmethod
    def ustr_baru(s):
        b = s.encode("utf-8")
        return struct.pack("<I", len(b) + 1) + b + b"\0"

    def sambung(self, ganti):
        """ganti: [(mulai, akhir, bytes_baru)] tidak tumpang tindih -> bytes resource baru (offset internal diperbarui)."""
        ganti = sorted(ganti)
        out, i = [], 0
        for a, b, baru in ganti:
            if a < i:
                raise ValueError("penggantian tumpang tindih")
            out.append(self.d[i:a])
            out.append(baru)
            i = b
        out.append(self.d[i:])
        data = bytearray(b"".join(out))

        def geser(pos):
            return pos + sum(len(baru) - (b - a) for a, b, baru in ganti if b <= pos)
        for _, pos, ofs in self.internal:
            struct.pack_into("<Q", data, geser(pos), geser(ofs))
        md5 = struct.unpack_from("<Q", self.d, self.pos_md5)[0]
        if md5:
            struct.pack_into("<Q", data, geser(self.pos_md5), geser(md5))
        return bytes(data)


def _gd_props(res):
    return {nm: v for nm, v in res[1]}


def gd_tabel_terjemahan(rs):
    """Resource Translation / OptimizedTranslation / PHashTranslation -> (locale, [(path, teks, kunci, info_ganti)])"""
    tipe, props = rs.res[-1][0], _gd_props(rs.res[-1])
    loc = props.get("locale")
    locale = loc[1] if loc and loc[0] == "s" else "en"
    out = []
    if tipe in ("OptimizedTranslation", "PHashTranslation"):
        ht, bt, st = props.get("hash_table"), props.get("bucket_table"), props.get("strings")
        if not (ht and bt and st) or ht[0] != "ints" or bt[0] != "ints" or st[0] != "bytes":
            return locale, out
        bts, sb = bt[1], st[1]
        j = 0
        for p in ht[1]:
            if p == -1 or p == 0xFFFFFFFF:
                continue
            ukuran = bts[p]
            for e in range(ukuran):
                k, so, cs, us = (x & 0xFFFFFFFF for x in bts[p + 2 + e * 4:p + 6 + e * 4])
                mentah = sb[so:so + cs]
                b = mentah if cs == us else smaz_buka(mentah)[:us]
                teks = b.split(b"\0")[0].decode("utf-8", "replace")
                out.append((f"msg/{j}", teks, "", (p + 2 + e * 4,)))
                j += 1
    elif tipe == "Translation":
        m = props.get("messages")
        if m and m[0] == "sarr":                         # Godot 3: [kunci, nilai, kunci, nilai, ...]
            for j in range(0, len(m[1]) - 1, 2):
                k, v = m[1][j], m[1][j + 1]
                out.append((f"msg/{j // 2}", v[1], k[1], (v[4], v[3])))
        elif m and m[0] == "dict":                       # Godot 4: {kunci: nilai}
            for j, (k, v) in enumerate(m[1]):
                if v[0] in ("s", "sn"):
                    out.append((f"msg/{j}", v[1], k[1] if k[0] in ("s", "sn") else "", (v[4], v[3], v[0])))
    return locale, out


def gd_tabel_tulis(rs, ganti):
    """ganti: {path: teks_baru} -> bytes resource baru."""
    tipe, props = rs.res[-1][0], _gd_props(rs.res[-1])
    _, isi = gd_tabel_terjemahan(rs)
    if tipe in ("OptimizedTranslation", "PHashTranslation"):
        bt, st = props["bucket_table"], props["strings"]
        bts, sb = list(bt[1]), st[1]
        baru = bytearray()
        for path, teks, _, (pos,) in isi:
            k, so, cs, us = (x & 0xFFFFFFFF for x in bts[pos:pos + 4])
            if path in ganti:
                b = ganti[path].encode("utf-8") + b"\0"
                cs = us = len(b)
            else:
                b = sb[so:so + cs]
            bts[pos + 1], bts[pos + 2], bts[pos + 3] = len(baru), cs, us
            baru += b
        bts = [x - (1 << 32) if x >= 1 << 31 else x for x in bts]
        b_bt = struct.pack("<II", 32, len(bts)) + struct.pack(f"<{len(bts)}i", *bts)
        pad = (4 - len(baru) % 4) % 4
        b_st = struct.pack("<II", 31, len(baru)) + bytes(baru) + b"\0" * pad
        return rs.sambung([(bt[2], bt[3], b_bt), (st[2], st[3], b_st)])
    gg = []
    for path, teks, _, info in isi:
        if path in ganti:
            gg.append((info[0], info[1], GdRes.ustr_baru(ganti[path])))
    return rs.sambung(gg)


def gd_kunci_ada(tabel_hash, s):
    """True bila s adalah KUNCI di salah satu tabel terjemahan (jangan diterjemahkan langsung di scene)."""
    for ht, bts in tabel_hash:
        if not ht:
            continue
        p = ht[gd_hash(s) % len(ht)]
        if p in (-1, 0xFFFFFFFF):
            continue
        h = gd_hash(s, bts[p + 1] & 0xFFFFFFFF)
        if any((bts[p + 2 + e * 4] & 0xFFFFFFFF) == h for e in range(bts[p])):
            return True
    return False


def gd_scene_teks(rs):
    """PackedScene biner -> [(mulai, akhir, teks, nama_node, prop)] untuk properti teks tampilan."""
    out = []
    for tipe, props, _ in rs.res:
        if tipe != "PackedScene":
            continue
        b = _gd_props((tipe, props)).get("_bundled")
        if not b or b[0] != "dict":
            continue
        d = {k[1]: v for k, v in b[1] if k[0] in ("s", "sn")}
        names = [x[1] for x in d.get("names", ("sarr", []))[1]] if d.get("names", ("",))[0] == "sarr" else []
        varian = d.get("variants", ("arr", []))[1]
        nodes = d.get("nodes", ("ints", []))[1]
        nc = d.get("node_count", ("int", 0))[1]
        idx, sudah = 0, set()
        try:
            for _ in range(nc):
                _, _, _, nm, _ = nodes[idx:idx + 5]
                idx += 5
                nama_node = names[nm & 0x3FFFF] if (nm & 0x3FFFF) < len(names) else "?"
                n_prop = nodes[idx]
                idx += 1
                for _ in range(n_prop):
                    pn, pv = nodes[idx] & 0x3FFFFFFF, nodes[idx + 1]
                    idx += 2
                    prop = names[pn] if pn < len(names) else ""
                    if prop in PROP_UI_GODOT and pv < len(varian) and varian[pv][0] == "s" and pv not in sudah:
                        v = varian[pv]
                        sudah.add(pv)
                        out.append((v[4], v[3], v[1], nama_node, prop))
                idx += 1 + nodes[idx]
        except (IndexError, ValueError):
            pass
    return out


def gd_res_teks(rs):
    """Resource biner lain -> string di properti/kunci kamus bernama teks. -> [(mulai, akhir, teks, konteks, jenis)]"""
    out = []

    def jelajah(v, kunci, ktx):
        if v[0] == "s":
            if (kunci or "").lower() in KUNCI_TEKS and layak_teks_umum(v[1], True):
                out.append((v[4], v[3], v[1], ktx, "dialog"))
            elif JP.search(v[1]) and (kunci or "").lower() not in KUNCI_BUKAN | KUNCI_NAMA and layak_teks_umum(v[1]):
                out.append((v[4], v[3], v[1], ktx, "dialog"))
        elif v[0] == "sarr" and (kunci or "").lower() in KUNCI_TEKS:
            for x in v[1]:
                if layak_teks_umum(x[1], True):
                    out.append((x[4], x[3], x[1], ktx, "dialog"))
        elif v[0] == "arr":
            for x in v[1]:
                jelajah(x, kunci, ktx)
        elif v[0] == "dict":
            for k, x in v[1]:
                jelajah(x, k[1] if k[0] in ("s", "sn") else kunci, ktx)
    for tipe, props, path in rs.res:
        if tipe in ("PackedScene", "Translation", "OptimizedTranslation", "PHashTranslation"):
            continue
        for nm, v in props:
            if nm in ("script", "resource_name", "resource_path", "metadata/_custom_type_script"):
                continue
            jelajah(v, nm, tipe)
    return out


# ---------- resource teks Godot (.tscn / .tres) ----------
RE_GD_STR = re.compile(r'([&^]?)"((?:[^"\\]|\\.)*)"', re.S)


def gd_teks_buka(s):
    peta = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", '"': '"', "\\": "\\", "'": "'"}
    return re.sub(r"\\(u[0-9a-fA-F]{4}|U[0-9a-fA-F]{6}|.)",
                  lambda m: chr(int(m.group(1)[1:], 16)) if m.group(1)[0] in "uU" and len(m.group(1)) > 1
                  else peta.get(m.group(1), m.group(1)), s, flags=re.S)


def gd_teks_tutup(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def gd_tscn_teks(teks):
    """-> [(mulai, akhir, nilai, bagian, prop, kunci_dict)] untuk string di resource teks Godot."""
    out = []
    bagian, prop = "", ""
    i, n = 0, len(teks)
    awal_baris = True
    kedalaman = 0
    sebelum = None              # (nilai, akhir) string terakhir di kedalaman yang sama, untuk kunci dict
    kunci = ""
    while i < n:
        c = teks[i]
        if awal_baris and kedalaman == 0:
            m = re.compile(r"\[([^\]\n]*)\]\s*$", re.M).match(teks, i)
            if m:
                bagian, prop = m.group(1), ""
                i = m.end()
                continue
            m = re.compile(r"([A-Za-z_][\w/:.\-]*)\s*=\s*").match(teks, i)
            if m:
                prop, kunci = m.group(1), ""
                i = m.end()
                awal_baris = False
                continue
        if c == "\n":
            awal_baris = True
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue
        awal_baris = False
        if c in "{[(":
            kedalaman += 1
        elif c in "}])":
            kedalaman = max(0, kedalaman - 1)
        elif c == ":" and sebelum is not None:
            kunci = sebelum
        elif c == ",":
            kunci = kunci if kedalaman else ""
        if c in "&^\"":
            m = RE_GD_STR.match(teks, i)
            if m:
                nilai = gd_teks_buka(m.group(2))
                j = m.end()
                while j < n and teks[j] in " \t\r\n":
                    j += 1
                adalah_kunci = j < n and teks[j] == ":" and kedalaman > 0
                if not m.group(1) and not adalah_kunci:
                    out.append((m.start(), m.end(), nilai, bagian, prop, kunci if kedalaman else ""))
                sebelum = nilai if adalah_kunci else None
                i = m.end()
                continue
        sebelum = None if c != ":" else sebelum
        i += 1
    return out


def gd_tscn_ambil(teks):
    """-> [(mulai, akhir, teks, konteks, jenis, prop)]"""
    out = []
    for a, b, v, bag, prop, kunci in gd_tscn_teks(teks):
        if bag.startswith("node"):
            m = re.search(r'name="([^"]*)"', bag)
            if prop in PROP_UI_GODOT and not kunci and layak_teks_umum(v, True):
                out.append((a, b, v, m.group(1) if m else "node", "ui", prop))
            continue
        if bag.startswith(("gd_scene", "ext_resource", "connection", "editable")):
            continue
        k = (kunci or prop).lower()
        if k in KUNCI_TEKS and layak_teks_umum(v, True):
            out.append((a, b, v, bag.split(" ")[0], "dialog", prop))
        elif JP.search(v) and k not in KUNCI_BUKAN | KUNCI_NAMA and layak_teks_umum(v):
            out.append((a, b, v, bag.split(" ")[0], "dialog", prop))
    return out


def gd_tscn_ganti(teks, ganti):
    bagian, i = [], 0
    for a in sorted(ganti):
        b, baru = ganti[a]
        bagian.append(teks[i:a])
        bagian.append(gd_teks_tutup(baru))
        i = b
    bagian.append(teks[i:])
    return "".join(bagian)


# ---------- sumber file Godot ----------
def gd_cari_pck(d):
    """Daftar arsip PCK di folder d: *.pck, atau PCK yang menempel di executable."""
    out = []
    try:
        isi = sorted(os.listdir(d))
    except OSError:
        return out
    for f in isi:
        p = os.path.join(d, f)
        if not os.path.isfile(p):
            continue
        low = f.lower()
        try:
            with open(p, "rb") as fh:
                if low.endswith(".pck"):
                    if fh.read(4) == GD_MAGIC:
                        out.append(p)
                elif low.endswith((".exe", ".x86_64", ".x86_32", ".64", ".32", ".arm64")) and os.path.getsize(p) > 64:
                    fh.seek(-4, 2)
                    if fh.read(4) == GD_MAGIC:
                        out.append(p)
        except OSError:
            pass
    return out


def gd_folder_lepas(d):
    return os.path.isfile(os.path.join(d, "project.binary")) or os.path.isfile(os.path.join(d, "engine.cfg"))


class GdSumber:
    """Semua file Godot yang bisa dibaca: dari PCK (salinan asli bersih) atau file lepas."""

    def __init__(self, pr, bersih=True):
        self.pr, self.peta, self.pck = pr, {}, []
        self.lepas = gd_folder_lepas(pr.root)
        for p in gd_cari_pck(pr.root):
            asli = pr._dest(p)
            sumber = asli if bersih and os.path.exists(asli) else p
            pk = Pck(sumber)
            pk.lokasi = p
            self.pck.append(pk)
            if pk.terenkripsi:
                continue
            for rel, nama in pk.daftar().items():
                self.peta.setdefault(rel, ("pck", pk, nama))
        if self.lepas:
            for r, ds, fs in os.walk(pr.root):
                ds[:] = [x for x in ds if not x.startswith("_")]
                for f in fs:
                    full = os.path.join(r, f)
                    rel = os.path.relpath(full, pr.root).replace(os.sep, "/")
                    self.peta.setdefault(rel, ("lepas", full, None))
        self.versi = self._versi()
        self.remap = {}
        for rel in list(self.peta):
            if rel.endswith(".remap"):
                try:
                    m = re.search(r'path="res://([^"]+)"', self.baca(rel).decode("utf-8", "replace"))
                    if m:
                        self.remap[m.group(1)] = rel[:-6]
                except Exception:
                    pass

    def _versi(self):
        for pk in self.pck:
            return pk.godot[0]
        if any(r.startswith(".godot/") for r in self.peta):
            return 4
        return 3

    def baca(self, rel):
        jenis, a, b = self.peta[rel]
        if jenis == "pck":
            return a.baca(b)
        asli = self.pr._dest(a)
        with open(asli if os.path.exists(asli) else a, "rb") as f:
            return f.read()

    def nama_tampil(self, rel):
        return self.remap.get(rel, rel)


def godot_ekstrak(pr):
    src = GdSumber(pr)
    pr.gd_info = {"versi": src.versi, "enkripsi": [os.path.basename(p.lokasi) for p in src.pck if p.terenkripsi]}
    for p in src.pck:
        if p.terenkripsi:
            print(f"  [!] {os.path.basename(p.lokasi)}: daftar file PCK terenkripsi -> tidak bisa dibaca tanpa kunci game.")
    entries = []
    tabel = {}                   # locale -> [(rel, rs, isi)]
    tabel_hash = []
    gagal = Counter()
    skrip = 0
    for rel in sorted(src.peta):
        low = rel.lower()
        if low.endswith((".gd", ".gdc", ".gde", ".cs")):
            skrip += 1
        if not low.endswith((".translation", ".res", ".scn", ".tres", ".tscn", ".json", ".dtl", ".dialogue")):
            continue
        if low.startswith((".godot/imported/", ".import/")) and not low.endswith((".translation", ".res", ".tres")):
            continue
        try:
            data = src.baca(rel)
        except Exception as ex:
            gagal[f"tidak terbaca ({ex.__class__.__name__})"] += 1
            continue
        tampil = src.nama_tampil(rel)
        try:
            if data[:4] in (b"RSRC", b"RSCC"):
                rs = GdRes(data)
                if rs.res and rs.res[-1][0] in ("Translation", "OptimizedTranslation", "PHashTranslation"):
                    loc, isi = gd_tabel_terjemahan(rs)
                    tabel.setdefault(loc, []).append((rel, isi))
                    p = _gd_props(rs.res[-1])
                    if p.get("hash_table") and p.get("bucket_table"):
                        tabel_hash.append((p["hash_table"][1], p["bucket_table"][1]))
                    continue
                for a, b, v, node, prop in gd_scene_teks(rs):
                    pr_e = entri(rel, f"o/{a}", v, "ui")
                    pr_e["grup"] = f"{tampil} • {node}" + ("" if prop == "text" else f" ({prop})")
                    entries.append(pr_e)
                for a, b, v, ktx, jenis in gd_res_teks(rs):
                    e = entri(rel, f"o/{a}", v, jenis)
                    e["grup"] = f"{tampil} • {ktx}"
                    entries.append(e)
            elif low.endswith((".tscn", ".tres")):
                teks = data.decode("utf-8-sig")
                for a, b, v, ktx, jenis, prop in gd_tscn_ambil(teks):
                    e = entri(rel, f"c/{a}", v, jenis)
                    e["grup"] = f"{tampil} • {ktx}" + ("" if prop in ("text", "") else f" ({prop})")
                    entries.append(e)
            elif low.endswith(".json"):
                teks = data.decode("utf-8-sig")
                for a, b, v, jenis, pem, _ in json_ambil(teks):
                    e = entri(rel, f"c/{a}", v, jenis)
                    if pem:
                        e["pembicara"] = pem
                    entries.append(e)
            elif low.endswith(EKS_DIALOG_GODOT):
                teks = data.decode("utf-8-sig")
                for no, a, b, v, jenis, pem in baris_dialog_ambil(teks, "dtl" if low.endswith(".dtl") else "dialogue"):
                    e = entri(rel, f"l/{no}/{a}", v, jenis)
                    if pem:
                        e["pembicara"] = pem
                    entries.append(e)
        except Exception as ex:
            gagal[f"{os.path.splitext(low)[1]}: {str(ex)[:60]}"] += 1
    # tabel terjemahan bawaan: terjemahkan SATU bahasa yang ada (bahasa itu lalu berisi bahasa Indonesia)
    if tabel:
        loc = pilih_locale_sumber(list(tabel))
        pr.gd_info["locale"] = loc
        pr.gd_info["semua_locale"] = sorted(tabel)
        for rel, isi in tabel[loc]:
            for path, teks, kunci, _ in isi:
                if not teks.strip():
                    continue
                e = entri(rel, path, teks, "tabel")
                e["grup"] = f"Tabel terjemahan [{loc}] {src.nama_tampil(rel)}"
                if kunci:
                    e["kunci"] = kunci
                entries.append(e)
        print(f"  Tabel terjemahan bawaan: bahasa {', '.join(sorted(tabel))} -> yang diterjemahkan: [{loc}] "
              f"(di dalam game pilih bahasa itu; isinya akan ber{nama_tujuan()}).")
    # teks scene yang sebenarnya KUNCI tabel terjemahan tidak diterjemahkan langsung
    if tabel_hash:
        sebelum = len(entries)
        entries = [e for e in entries if e.get("kind") != "ui" or not gd_kunci_ada(tabel_hash, e["original"])]
        if len(entries) < sebelum:
            print(f"  {sebelum - len(entries)} teks scene adalah kunci tabel terjemahan -> diterjemahkan lewat tabelnya.")
    if skrip:
        print(f"  {skrip} file skrip (.gd/.gdc) tidak disentuh; teks yang ditulis langsung di skrip tidak ikut.")
    for alasan, n in gagal.most_common(5):
        print(f"  [Dilewati] {n} file: {alasan}")
    return entries


def pilih_locale_sumber(locs):
    sumber = SET.get("bahasa_sumber", "otomatis")
    urutan = {"Jepang": ["ja", "jp", "ja_JP"], "Inggris": ["en", "en_US", "en_GB"], "Spanyol": ["es", "es_ES"]}
    pilihan = urutan.get(sumber, []) + ["en", "en_US", "en_GB", "ja", "ja_JP", "jp"]
    for p in pilihan:
        for l in locs:
            if l.lower() == p.lower():
                return l
    return sorted(locs)[0]


def godot_inject(pr, entries, lap):
    src = GdSumber(pr)
    pola = KODE_GODOT
    per_file = {}
    for e in entries:
        tl = terjemahan_valid(e, pola, lap)
        if tl is None:
            continue
        per_file.setdefault(e["file"], []).append((e, tl))
    hasil = {}
    for rel, daftar in per_file.items():
        if rel not in src.peta:
            for e, _ in daftar:
                lap.lewati(e, "file tidak ada lagi di game")
            continue
        data = src.baca(rel)
        low = rel.lower()
        try:
            if data[:4] == b"RSRC":
                rs = GdRes(data)
                if rs.res and rs.res[-1][0] in ("Translation", "OptimizedTranslation", "PHashTranslation"):
                    baru = gd_tabel_tulis(rs, {e["path"]: tl for e, tl in daftar})
                else:
                    posisi = {}
                    for x in gd_scene_teks(rs) + [(a, b, v, k, j) for a, b, v, k, j in gd_res_teks(rs)]:
                        posisi[x[0]] = x[1]
                    gg = []
                    for e, tl in daftar:
                        a = int(e["path"].split("/")[1])
                        if a not in posisi:
                            lap.lewati(e, "posisi teks berubah (ekstrak ulang)")
                            continue
                        gg.append((a, posisi[a], GdRes.ustr_baru(tl)))
                    baru = rs.sambung(gg)
                cek = GdRes(baru)
                if len(cek.res) != len(rs.res):
                    raise ValueError("jumlah resource berubah")
            elif low.endswith((".tscn", ".tres")):
                teks = data.decode("utf-8-sig")
                posisi = {a: b for a, b, *_ in gd_tscn_ambil(teks)}
                gg = {}
                for e, tl in daftar:
                    a = int(e["path"].split("/")[1])
                    if a in posisi:
                        gg[a] = (posisi[a], tl)
                    else:
                        lap.lewati(e, "posisi teks berubah (ekstrak ulang)")
                baru_t = gd_tscn_ganti(teks, gg)
                if len(gd_tscn_teks(baru_t)) != len(gd_tscn_teks(teks)):
                    raise ValueError("struktur resource teks berubah")
                baru = baru_t.encode("utf-8")
            elif low.endswith(".json"):
                teks = data.decode("utf-8-sig")
                posisi = {a: (b, aw) for a, b, v, j, p, aw in json_ambil(teks)}
                gg = {}
                for e, tl in daftar:
                    a = int(e["path"].split("/")[1])
                    if a in posisi:
                        gg[a] = (posisi[a][0], tl, posisi[a][1])
                    else:
                        lap.lewati(e, "posisi teks berubah (ekstrak ulang)")
                baru = json_ganti(teks, gg).encode("utf-8")
                if data[:3] == b"\xef\xbb\xbf":
                    baru = data[:3] + baru
            elif low.endswith(EKS_DIALOG_GODOT):
                teks = data.decode("utf-8-sig")
                ada = {(no, a): b for no, a, b, *_ in baris_dialog_ambil(teks, "dtl" if low.endswith(".dtl") else "dialogue")}
                gg = {}
                for e, tl in daftar:
                    _, no, a = e["path"].split("/")
                    no, a = int(no), int(a)
                    if (no, a) in ada:
                        gg[no] = (a, ada[(no, a)], tl)
                    else:
                        lap.lewati(e, "posisi teks berubah (ekstrak ulang)")
                baru = baris_dialog_ganti(teks, gg).encode("utf-8")
            else:
                continue
        except Exception as ex:
            for e, _ in daftar:
                lap.lewati(e, f"file {rel} gagal ditulis ulang ({str(ex)[:60]}) -> asli dipakai")
            continue
        hasil[rel] = baru
        lap.dipakai += sum(1 for e, _ in daftar)
    return gd_tulis(pr, src, hasil)


def gd_tulis(pr, src, hasil):
    """Tulis file hasil ke PCK (dibangun ulang dari salinan asli) / file lepas. -> jumlah file diubah."""
    per_pck = {}
    n = 0
    for rel, data in hasil.items():
        jenis, a, b = src.peta[rel]
        if jenis == "pck":
            per_pck.setdefault(id(a), (a, {}))[1][b] = data
        else:
            pr.cadangkan(a)
            with open(a, "wb") as f:
                f.write(data)
            n += 1
    for pk, ganti in per_pck.values():
        pr.cadangkan(pk.lokasi)
        bersih = Pck(pr._dest(pk.lokasi))
        print(f"  Membangun ulang {os.path.basename(pk.lokasi)} ({len(ganti)} file diganti) ...")
        bersih.tulis_ulang(pk.lokasi, ganti)
        cek = Pck(pk.lokasi)
        for nama, data in ganti.items():
            if cek.baca(nama) != data:
                raise RuntimeError(f"verifikasi PCK gagal pada {nama}")
        n += len(ganti)
    return n


# ==========================================================
# UNITY  (folder *_Data di PC, assets/bin/Data di APK)  -> perlu: pip install UnityPy
# Teks: TextAsset (JSON / CSV / TSV / Ink / teks baris), I2 Localization, Unity Localization (StringTable),
#       MonoBehaviour lain yang punya typetree (TextMeshPro m_text, ScriptableObject dialog, dll).
# TIDAK bisa: teks yang ditulis langsung di kode (Assembly-CSharp.dll / IL2CPP).
# Inject: file aset/bundle dibangun ulang dari salinan ASLI lewat UnityPy (kompresi bundle mengikuti asli).
# ==========================================================
KODE_UNITY = re.compile(r"</?[A-Za-z][^<>\n]{0,60}>|\{[^{}\n]{0,40}\}|%[-+ 0-9.]*[sdif]|\[[^\[\]\n]{0,40}\]|\\[nrt]")
TANDA_BUNDLE = (b"UnityFS", b"UnityWeb", b"UnityRaw", b"UnityArchive")
NAMA_DATA_UNITY = ("globalgamemanagers", "globalgamemanagers.split0", "data.unity3d", "mainData", "maindata")
KODE_BAHASA = {"en": "en", "english": "en", "eng": "en", "ja": "ja", "jp": "ja", "japanese": "ja", "日本語": "ja",
               "jpn": "ja", "zh": "zh", "cn": "zh", "chinese": "zh", "zh-cn": "zh", "zh-hans": "zh", "zh-tw": "zh",
               "ko": "ko", "kr": "ko", "korean": "ko", "es": "es", "spanish": "es", "fr": "fr", "french": "fr",
               "de": "de", "german": "de", "ru": "ru", "russian": "ru", "pt": "pt", "portuguese": "pt", "it": "it",
               "id": "id", "indonesian": "id", "th": "th", "vi": "vi", "en-us": "en", "en_us": "en", "ja-jp": "ja"}


def unitypy():
    try:
        import UnityPy
        return UnityPy
    except ImportError:
        raise RuntimeError("Game Unity perlu UnityPy. Pasang dulu: pip install UnityPy")


def unity_root(d):
    """Folder data Unity di d (d sendiri, <nama>_Data, atau bin/Data di APK) atau None."""
    def ada(x):
        return any(os.path.isfile(os.path.join(x, n)) for n in NAMA_DATA_UNITY)
    if ada(d):
        return d
    try:
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if f.endswith("_Data") and os.path.isdir(p) and ada(p):
                return d
    except OSError:
        return None
    b = os.path.join(d, "bin", "Data")
    if os.path.isdir(b) and ada(b):
        return d
    return None


def unity_backend(root):
    for r, ds, fs in os.walk(root):
        if "Assembly-CSharp.dll" in fs:
            return "Mono"
        if "global-metadata.dat" in fs:
            return "IL2CPP"
        if r[len(root):].count(os.sep) > 4:
            ds[:] = []
    return "?"


def _unity_kandidat(root):
    """-> [(rel_utama, [path_bagian...])] file yang mungkin aset/bundle Unity (file .splitN digabung)."""
    out, pecahan = [], {}
    for r, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in ("Managed", "il2cpp_data", "Plugins", "MonoBleedingEdge") and not x.startswith("_")]
        for f in fs:
            full = os.path.join(r, f)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            m = re.match(r"^(.*)\.split(\d+)$", rel)
            if m:
                pecahan.setdefault(m.group(1), []).append((int(m.group(2)), full))
                continue
            low = f.lower()
            if low.endswith((".dll", ".so", ".json", ".txt", ".xml", ".png", ".jpg", ".ogg", ".mp4", ".wav", ".resS",
                             ".ress", ".resource", ".config", ".info", ".dat", ".hash", ".bin", ".js", ".html")):
                continue
            try:
                if os.path.getsize(full) < 64:
                    continue
                with open(full, "rb") as fh:
                    kepala = fh.read(48)
            except OSError:
                continue
            if kepala.startswith(TANDA_BUNDLE) or _mirip_serialized(kepala, os.path.getsize(full)):
                out.append((rel, [full]))
    for rel, bag in pecahan.items():
        out.append((rel, [p for _, p in sorted(bag)]))
    return sorted(out)


def _mirip_serialized(h, ukuran):
    if len(h) < 20:
        return False
    v = struct.unpack(">I", h[8:12])[0]
    if 9 <= v <= 50:
        if v >= 22:
            return struct.unpack(">Q", h[24:32])[0] == ukuran
        return struct.unpack(">I", h[4:8])[0] == ukuran
    return False


def _gabung(bagian):
    if len(bagian) == 1:
        with open(bagian[0], "rb") as f:
            return f.read()
    out = bytearray()
    for p in bagian:
        with open(p, "rb") as f:
            out += f.read()
    return bytes(out)


def _csv_sel(teks, pemisah):
    """CSV/TSV -> [[(mulai, akhir, nilai, berkutip)]] per baris (posisi dipertahankan)."""
    baris, sel, i, n = [], [], 0, len(teks)
    while i <= n:
        if i < n and teks[i] == '"':
            j, buf = i + 1, []
            while j < n:
                if teks[j] == '"':
                    if j + 1 < n and teks[j + 1] == '"':
                        buf.append('"')
                        j += 2
                        continue
                    break
                buf.append(teks[j])
                j += 1
            sel.append((i, j + 1, "".join(buf), True))
            i = j + 1
        else:
            j = i
            while j < n and teks[j] not in (pemisah, "\n", "\r"):
                j += 1
            sel.append((i, j, teks[i:j], False))
            i = j
        if i >= n:
            baris.append(sel)
            break
        if teks[i] == pemisah:
            i += 1
            continue
        if teks[i] == "\r":
            i += 1
        if i < n and teks[i] == "\n":
            i += 1
        baris.append(sel)
        sel = []
    return [b for b in baris if any(s[2].strip() for s in b)]


def tabel_teks_ambil(teks):
    """TextAsset CSV/TSV berbahasa banyak -> (kolom_sumber, [(mulai, akhir, nilai, berkutip, kunci)]) atau None."""
    garis1 = teks.split("\n", 1)[0]
    pemisah = "\t" if garis1.count("\t") >= 1 else ("," if garis1.count(",") >= 1 else None)
    if not pemisah:
        return None
    br = _csv_sel(teks, pemisah)
    if len(br) < 2:
        return None
    kepala = [KODE_BAHASA.get(s[2].strip().lower()) for s in br[0]]
    kolom = {k: i for i, k in enumerate(kepala) if k}
    if not kolom:
        return None
    sumber = {"Jepang": "ja", "Inggris": "en", "Spanyol": "es"}.get(SET.get("bahasa_sumber"), "")
    pilih = sumber if sumber in kolom else ("en" if "en" in kolom else ("ja" if "ja" in kolom else sorted(kolom)[0]))
    ki = kolom[pilih]
    out = []
    for b in br[1:]:
        if ki < len(b) and layak_teks_umum(b[ki][2], True):
            out.append(b[ki] + (b[0][2] if b else "",))
    return pilih, out


def tabel_teks_ganti(teks, ganti):
    """ganti: {mulai: (akhir, baru, berkutip)}"""
    pemisah = "\t" if teks.split("\n", 1)[0].count("\t") else ","
    bagian, i = [], 0
    for a in sorted(ganti):
        b, baru, kutip = ganti[a]
        perlu = kutip or any(c in baru for c in (pemisah, '"', "\n", "\r"))
        bagian.append(teks[i:a])
        bagian.append('"' + baru.replace('"', '""') + '"' if perlu else baru)
        i = b
    bagian.append(teks[i:])
    return "".join(bagian)


RE_BARIS_PERINTAH = re.compile(r"^\s*(?:[@#/*;{}<\[=$&]|//|--|\w+\s*=|\w+\(|[\w.]+:\s*$)")


def baris_teks_ambil(teks):
    """TextAsset teks biasa: dipakai hanya bila sebagian besar barisnya kalimat. -> [(no, mulai, akhir, teks, pembicara)]"""
    br = teks.split("\n")
    isi = [(no, b.rstrip("\r")) for no, b in enumerate(br) if b.strip()]
    if len(isi) < 3:
        return []
    out = []
    for no, b in isi:
        if RE_BARIS_PERINTAH.match(b):
            continue
        m = re.match(r"^(\s*)(?:([^\s:：「]{1,20})\s*[:：]\s*)?(.+?)\s*$", b)
        if not m or not layak_teks_umum(m.group(3), True):
            continue
        out.append((no, m.start(3), m.end(3), m.group(3), m.group(2) or ""))
    return out if len(out) >= 0.6 * len(isi) else []


def _jelajah_tree(v, jalur, out, kunci=""):
    """MonoBehaviour typetree -> [(jalur, teks, jenis)] untuk string di kunci teks (atau berhuruf Jepang)."""
    if isinstance(v, str):
        k = kunci.lower().lstrip("_")
        k2 = k[2:] if k.startswith("m_") else k
        if k in KUNCI_BUKAN or k2 in KUNCI_BUKAN or k2 in KUNCI_NAMA:
            return
        if (k in KUNCI_TEKS or k2 in KUNCI_TEKS) and layak_teks_umum(v, True):
            out.append((jalur, v, "ui" if k == "m_text" else "dialog"))
        elif JP.search(v) and layak_teks_umum(v):
            out.append((jalur, v, "dialog"))
    elif isinstance(v, dict):
        for k, x in v.items():
            if k in ("m_Script", "m_GameObject", "m_PathID", "m_FileID", "m_Name", "m_EditorClassIdentifier"):
                continue
            _jelajah_tree(x, jalur + [k], out, k)
    elif isinstance(v, list):
        if len(v) > 20000:
            return
        for i, x in enumerate(v):
            _jelajah_tree(x, jalur + [i], out, kunci)


def _tree_ambil(tree, jalur):
    for k in jalur:
        tree = tree[k]
    return tree


def _tree_set(tree, jalur, nilai):
    for k in jalur[:-1]:
        tree = tree[k]
    tree[jalur[-1]] = nilai


def unity_teks_mb(tree, locale_pilih):
    """-> (jenis_sumber, [(jalur, teks, kind, pembicara)])"""
    out = []
    src = tree.get("mSource") if isinstance(tree, dict) else None
    if isinstance(src, dict) and isinstance(src.get("mTerms"), list) and isinstance(src.get("mLanguages"), list):
        kode = [KODE_BAHASA.get(str(l.get("Code") or l.get("Name") or "").lower(), str(l.get("Code", "")).lower())
                for l in src["mLanguages"]]
        if not kode:
            return "i2", out
        idx = kode.index(locale_pilih) if locale_pilih in kode else (kode.index("en") if "en" in kode else 0)
        for ti, t in enumerate(src["mTerms"]):
            if t.get("TermType", 0) != 0:
                continue
            bahasa = t.get("Languages") or []
            if idx < len(bahasa) and isinstance(bahasa[idx], str) and layak_teks_umum(bahasa[idx], True):
                out.append((["mSource", "mTerms", ti, "Languages", idx], bahasa[idx], "dialog", ""))
        return f"i2:{kode[idx]}", out
    if isinstance(tree, dict) and isinstance(tree.get("m_TableData"), list) and "m_LocaleId" in tree:
        loc = str((tree.get("m_LocaleId") or {}).get("m_Code", "")).lower()
        for i, x in enumerate(tree["m_TableData"]):
            s = x.get("m_Localized")
            if isinstance(s, str) and layak_teks_umum(s, True):
                out.append((["m_TableData", i, "m_Localized"], s, "dialog", ""))
        return f"stringtable:{loc}", out
    hasil = []
    _jelajah_tree(tree, [], hasil)
    return "mb", [(j, t, k, "") for j, t, k in hasil]


class UnitySumber:
    def __init__(self, pr, bersih=True):
        self.pr = pr
        self.daftar = _unity_kandidat(pr.root)
        self.bersih = bersih

    def bagian_bersih(self, bagian):
        out = []
        for p in bagian:
            a = self.pr._dest(p)
            out.append(a if self.bersih and os.path.exists(a) else p)
        return out


def _env_dari(data):
    U = unitypy()
    return U.load(data)


def _baca_obj(obj):
    try:
        return obj.read()
    except Exception:
        return None


def _skrip_ta(d):
    s = getattr(d, "m_Script", None)
    if s is None:
        s = getattr(d, "script", None)
    if isinstance(s, (bytes, bytearray)):
        try:
            return bytes(s).decode("utf-8-sig"), "bytes"
        except UnicodeDecodeError:
            return None, None
    if isinstance(s, str):
        try:
            s.encode("utf-8")
        except UnicodeEncodeError:
            return None, None          # data biner yang di-decode dengan surrogateescape
        return s.lstrip("﻿"), "str"
    return None, None


def _locale_unity(daftar_loc):
    s = {"Jepang": "ja", "Inggris": "en", "Spanyol": "es"}.get(SET.get("bahasa_sumber"), "")
    if s and s in daftar_loc:
        return s
    for x in ("en", "ja"):
        if x in daftar_loc:
            return x
    return sorted(daftar_loc)[0] if daftar_loc else "en"


def unity_ekstrak(pr):
    unitypy()
    src = UnitySumber(pr)
    pr.unity_info = {"backend": unity_backend(os.path.dirname(pr.root) if os.path.basename(pr.root) == "Data" else pr.root)}
    entries, gagal, statistik = [], Counter(), Counter()
    tanpa_tree = 0
    st_locale = set()
    calon_st = []                      # StringTable ditunda: hanya locale sumber yang diterjemahkan
    for rel, bagian in src.daftar:
        try:
            env = _env_dari(_gabung(src.bagian_bersih(bagian)))
        except Exception as ex:
            gagal[f"tidak terbaca UnityPy ({ex.__class__.__name__})"] += 1
            continue
        for obj in env.objects:
            tn = obj.type.name
            if tn not in ("TextAsset", "MonoBehaviour"):
                continue
            pid = obj.path_id
            berkas = f"{rel}::{pid}"
            if tn == "TextAsset":
                d = _baca_obj(obj)
                if d is None:
                    continue
                teks, _ = _skrip_ta(d)
                nama = getattr(d, "m_Name", "") or getattr(d, "name", "")
                if not teks or not teks.strip():
                    continue
                hasil = []
                t0 = teks.lstrip()
                try:
                    if t0[:1] in "{[":
                        for a, b, v, jenis, pem, _ in json_ambil(teks):
                            hasil.append((f"c/{a}", v, jenis, pem))
                        statistik["TextAsset JSON"] += 1 if hasil else 0
                    else:
                        tb = tabel_teks_ambil(teks)
                        if tb:
                            for a, b, v, kutip, kunci in tb[1]:
                                hasil.append((f"c/{a}", v, "dialog", ""))
                            statistik[f"TextAsset tabel [{tb[0]}]"] += 1 if hasil else 0
                        else:
                            for no, a, b, v, pem in baris_teks_ambil(teks):
                                hasil.append((f"l/{no}/{a}", v, "dialog", pem))
                            statistik["TextAsset teks"] += 1 if hasil else 0
                except Exception as ex:
                    gagal[f"TextAsset {nama}: {str(ex)[:40]}"] += 1
                    continue
                for path, v, jenis, pem in hasil:
                    e = entri(berkas, path, v, jenis)
                    e["grup"] = f"{nama} ({os.path.basename(rel)})"
                    if pem:
                        e["pembicara"] = pem
                    entries.append(e)
            else:
                try:
                    tree = obj.read_typetree()
                except Exception:
                    tanpa_tree += 1
                    continue
                if not isinstance(tree, dict):
                    continue
                nama = tree.get("m_Name") or ""
                if "m_TableData" in tree and "m_LocaleId" in tree:
                    loc = str((tree.get("m_LocaleId") or {}).get("m_Code", "")).lower()
                    st_locale.add(loc)
                    calon_st.append((loc, berkas, nama, rel, tree))
                    continue
                jenis_s, isi = unity_teks_mb(tree, _locale_unity(["en", "ja"]))
                if isi:
                    statistik["I2 Localization" if jenis_s.startswith("i2") else "MonoBehaviour"] += 1
                for jalur, v, kind, pem in isi:
                    e = entri(berkas, "t/" + json.dumps(jalur, ensure_ascii=False), v, kind)
                    e["grup"] = (f"I2 Localization [{jenis_s[3:]}]" if jenis_s.startswith("i2") else
                                 f"{nama or 'MonoBehaviour'} ({os.path.basename(rel)})")
                    entries.append(e)
    if calon_st:
        loc = _locale_unity(sorted(st_locale))
        for l, berkas, nama, rel, tree in calon_st:
            if l != loc:
                continue
            _, isi = unity_teks_mb(tree, loc)
            statistik[f"StringTable [{loc}]"] += 1
            for jalur, v, kind, _ in isi:
                e = entri(berkas, "t/" + json.dumps(jalur, ensure_ascii=False), v, kind)
                e["grup"] = f"Tabel {nama} [{loc}]"
                entries.append(e)
        print(f"  Unity Localization: bahasa {', '.join(sorted(st_locale))} -> yang diterjemahkan: [{loc}] "
              "(di dalam game pilih bahasa itu).")
    for k, n in statistik.most_common():
        if n:
            print(f"  {k}: {n} objek berisi teks")
    if tanpa_tree:
        print(f"  [Info] {tanpa_tree} MonoBehaviour tanpa typetree (struktur dihapus saat build) -> tidak bisa dibaca.")
    if pr.unity_info["backend"] == "IL2CPP":
        print("  [Info] Game IL2CPP: teks yang ditulis langsung di kode tidak bisa diterjemahkan (hanya teks di aset).")
    for alasan, n in gagal.most_common(5):
        print(f"  [Dilewati] {n} file: {alasan}")
    return entries


def _crc_nol(data, unicode_=False):
    """Ganti angka m_Crc di katalog Addressables jadi 0 (panjang byte tetap sama)."""
    if unicode_:
        pola = re.compile(rb'"\x00m\x00_\x00C\x00r\x00c\x00"\x00:\x00((?:[0-9]\x00)+)')
        return pola.sub(lambda m: m.group(0)[:-len(m.group(1))] + b"0\x00" + b" \x00" * (len(m.group(1)) // 2 - 1), data)
    pola = re.compile(rb'"m_Crc":([0-9]+)')
    return pola.sub(lambda m: b'"m_Crc":0' + b" " * (len(m.group(1)) - 1), data)


def unity_matikan_crc(pr, bundle_diubah):
    """Bundle Addressables yang diubah gagal dimuat bila katalog mengecek CRC -> CRC katalog dinolkan."""
    if not bundle_diubah:
        return
    n = 0
    for r, _, fs in os.walk(pr.root):
        for f in fs:
            if f != "catalog.json" and not re.fullmatch(r"catalog.*\.json", f):
                continue
            p = os.path.join(r, f)
            try:
                with open(pr.cadangkan(p), encoding="utf-8") as fh:
                    kat = json.load(fh)
            except Exception:
                continue
            ex = kat.get("m_ExtraDataString")
            if not ex:
                continue
            import base64
            raw = base64.b64decode(ex)
            baru = _crc_nol(_crc_nol(raw), True)
            if baru != raw:
                kat["m_ExtraDataString"] = base64.b64encode(baru).decode("ascii")
                with open(p, "w", encoding="utf-8") as fh:
                    json.dump(kat, fh, ensure_ascii=False, separators=(",", ":"))
                n += 1
    if n:
        print(f"  Pemeriksaan CRC bundle di {n} katalog Addressables dimatikan (bundle yang diubah tetap bisa dimuat).")
    elif any(re.search(r"catalog.*\.bin$", f) for _, _, fs in os.walk(pr.root) for f in fs):
        print("  [!] Katalog Addressables berformat .bin: bila game menolak bundle yang diubah, CRC belum bisa dimatikan.")


def _simpan_env(env):
    f = env.file
    try:
        return f.save(packer="original")
    except TypeError:
        return f.save()


def unity_inject(pr, entries, lap):
    unitypy()
    src = UnitySumber(pr)
    pola = KODE_UNITY
    per_berkas = {}
    for e in entries:
        tl = terjemahan_valid(e, pola, lap)
        if tl is None:
            continue
        rel, pid = e["file"].rsplit("::", 1)
        per_berkas.setdefault(rel, {}).setdefault(int(pid), []).append((e, tl))
    peta = dict(src.daftar)
    n_file, bundle_diubah = 0, False
    for rel, per_obj in per_berkas.items():
        if rel not in peta:
            for es in per_obj.values():
                for e, _ in es:
                    lap.lewati(e, "file aset tidak ada lagi")
            continue
        bagian = peta[rel]
        for p in bagian:
            pr.cadangkan(p)
        data = _gabung(src.bagian_bersih(bagian))
        env = _env_dari(data)
        dipakai = 0
        cek = {}
        for obj in env.objects:
            if obj.path_id not in per_obj:
                continue
            daftar = per_obj[obj.path_id]
            try:
                if obj.type.name == "TextAsset":
                    d = obj.read()
                    teks, cara = _skrip_ta(d)
                    if teks is None:
                        raise ValueError("isi TextAsset tidak terbaca")
                    t0 = teks.lstrip()
                    if t0[:1] in "{[":
                        posisi = {a: (b, aw) for a, b, v, j, p, aw in json_ambil(teks)}
                        gg = {}
                        for e, tl in daftar:
                            a = int(e["path"].split("/")[1])
                            if a in posisi:
                                gg[a] = (posisi[a][0], tl, posisi[a][1])
                        baru = json_ganti(teks, gg)
                    elif daftar[0][0]["path"].startswith("c/"):
                        tb = tabel_teks_ambil(teks)
                        posisi = {a: (b, kutip) for a, b, v, kutip, k in (tb[1] if tb else [])}
                        gg = {}
                        for e, tl in daftar:
                            a = int(e["path"].split("/")[1])
                            if a in posisi:
                                gg[a] = (posisi[a][0], tl, posisi[a][1])
                        baru = tabel_teks_ganti(teks, gg)
                    else:
                        ada = {(no, a): b for no, a, b, v, p in baris_teks_ambil(teks)}
                        gg = {}
                        for e, tl in daftar:
                            _, no, a = e["path"].split("/")
                            if (int(no), int(a)) in ada:
                                gg[int(no)] = (int(a), ada[(int(no), int(a))], tl)
                        baru = baris_dialog_ganti(teks, gg)
                    nilai = baru.encode("utf-8") if cara == "bytes" else baru
                    if hasattr(d, "m_Script"):
                        d.m_Script = nilai
                    else:
                        d.script = nilai
                    d.save()
                    cek[obj.path_id] = ("ta", baru)
                    dipakai += len(gg)
                else:
                    tree = obj.read_typetree()
                    n0 = 0
                    for e, tl in daftar:
                        jalur = json.loads(e["path"][2:])
                        if _tree_ambil(tree, jalur) != e["original"]:
                            lap.lewati(e, "isi aset berubah (ekstrak ulang)")
                            continue
                        _tree_set(tree, jalur, tl)
                        n0 += 1
                    obj.save_typetree(tree)
                    cek[obj.path_id] = ("tree", [(json.loads(e["path"][2:]), tl) for e, tl in daftar])
                    dipakai += n0
            except Exception as ex:
                for e, _ in daftar:
                    lap.lewati(e, f"objek Unity gagal diubah ({str(ex)[:60]})")
        if not cek:
            continue
        try:
            baru = _simpan_env(env)
            env2 = _env_dari(baru)                      # verifikasi: muat ulang & bandingkan isi
            for obj in env2.objects:
                if obj.path_id not in cek:
                    continue
                jenis, isi = cek[obj.path_id]
                if jenis == "ta":
                    if _skrip_ta(obj.read())[0] != isi.lstrip("﻿"):
                        raise ValueError("isi TextAsset tidak sama setelah disimpan")
                else:
                    t = obj.read_typetree()
                    for jalur, tl in isi:
                        if _tree_ambil(t, jalur) != tl:
                            raise ValueError("isi MonoBehaviour tidak sama setelah disimpan")
        except Exception as ex:
            for es in per_obj.values():
                for e, _ in es:
                    lap.lewati(e, f"{rel}: gagal disimpan/diverifikasi ({str(ex)[:60]}) -> asli dipakai")
            continue
        for p in _tulis_bagian(bagian, baru):
            if p not in bagian:
                pr.catat_baru(p)
        bundle_diubah = bundle_diubah or baru[:7] == b"UnityFS"
        lap.dipakai += dipakai
        n_file += 1
    unity_matikan_crc(pr, bundle_diubah)
    return n_file


def _tulis_bagian(bagian, data):
    """Tulis file aset; file .splitN dipecah lagi dengan ukuran potongan yang sama seperti asli."""
    if len(bagian) == 1:
        with open(bagian[0], "wb") as f:
            f.write(data)
        return list(bagian)
    ukuran = os.path.getsize(bagian[0]) or (1 << 20)
    dasar = re.sub(r"\.split\d+$", "", bagian[0])
    for p in bagian:
        os.remove(p)
    out = []
    for k in range(0, max(1, (len(data) + ukuran - 1) // ukuran)):
        out.append(f"{dasar}.split{k}")
        with open(out[-1], "wb") as f:
            f.write(data[k * ukuran:(k + 1) * ukuran])
    return out


# ==========================================================
# APK: cek -> bongkar -> (ekstrak, terjemah, inject seperti biasa) -> kemas ulang + tanda tangan
# Didukung: semua engine program ini yang datanya ada di dalam APK (MV/MZ, XP/VX/Ace, Tyrano, Ren'Py, KiriKiri,
# Godot, Unity), termasuk APK pecahan (.apks/.xapk/.apkm) dan OBB. Unreal/Cocos/Flutter/native: tidak.
# ==========================================================
APK_INFO = "apk_info.json"
EKS_APK = (".apk", ".xapk", ".apks", ".apkm")
DIR_APK_HASIL = os.path.join(ROOT, "_apk_hasil")
DIR_KUNCI = os.path.join(ROOT, "_kunci")
KUNCI_PASS = "penerjemah"
MESIN_LAIN = [("libUE4.so", "Unreal Engine"), ("libUnreal.so", "Unreal Engine"), ("libcocos2d", "Cocos2d-x"),
              ("libcocos", "Cocos Creator"), ("libflutter.so", "Flutter"), ("libgdx.so", "libGDX"),
              ("libmonogame", "MonoGame"), ("libyoyo.so", "GameMaker"), ("libGameMaker", "GameMaker"),
              ("libsdl2", "SDL (native)"), ("libdefold", "Defold"), ("libcorona.so", "Solar2D/Corona")]


def apk_wadah(path):
    """-> [(nama_dalam, ZipFile, jenis)] semua APK/OBB di dalam berkas (APK tunggal atau bundel pecahan)."""
    z = zipfile.ZipFile(path)
    nama = set(z.namelist())
    if "AndroidManifest.xml" in nama:
        return [("", z, "apk")]
    out = []
    for n in sorted(nama):
        low = n.lower()
        if low.endswith(".apk"):
            out.append((n, _zip_dalam(z, n), "apk"))
        elif low.endswith(".obb"):
            out.append((n, None, "obb"))
    return out


class _Potongan(io.RawIOBase):
    """Jendela baca-saja ke sebagian file (entri STORED di dalam zip) tanpa menyalinnya ke memori."""
    def __init__(self, path, awal, ukuran):
        self.f, self.a, self.n, self.p = open(path, "rb"), awal, ukuran, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def seek(self, off, dari=0):
        self.p = max(0, off if dari == 0 else self.p + off if dari == 1 else self.n + off)
        return self.p

    def tell(self):
        return self.p

    def read(self, k=-1):
        if k is None or k < 0:
            k = self.n - self.p
        k = max(0, min(k, self.n - self.p))
        self.f.seek(self.a + self.p)
        b = self.f.read(k)
        self.p += len(b)
        return b

    def readinto(self, buf):
        b = self.read(len(buf))
        buf[:len(b)] = b
        return len(b)

    def close(self):
        self.f.close()
        super().close()


def _zip_dalam(z_luar, n):
    """Buka zip (APK pecahan / OBB) yang ada di dalam zip lain. STORED: dibaca langsung dari berkas;
    terkompresi & besar: diurai sekali ke folder sementara di _kerja."""
    info = z_luar.getinfo(n)
    if info.compress_type == 0 and isinstance(z_luar.filename, str):
        z_luar.fp.seek(info.header_offset)
        h = z_luar.fp.read(30)
        nl, el = struct.unpack("<HH", h[26:30])
        return zipfile.ZipFile(_Potongan(z_luar.filename, info.header_offset + 30 + nl + el, info.file_size))
    if info.file_size < 64 << 20:
        return zipfile.ZipFile(io.BytesIO(z_luar.read(n)))
    tmp = os.path.join(KERJA, "_apk_sementara")
    os.makedirs(tmp, exist_ok=True)
    aman = re.sub(r"[^\w.]", "_", os.path.basename(n))
    p = os.path.join(tmp, f"{info.CRC:08x}_{info.file_size}_{aman}")
    if not os.path.exists(p) or os.path.getsize(p) != info.file_size:
        with z_luar.open(n) as fi, open(p + ".tmp", "wb") as fo:
            shutil.copyfileobj(fi, fo, 1 << 20)
        os.replace(p + ".tmp", p)
    return zipfile.ZipFile(p)


def _obb_zip(z_luar, n):
    try:
        return _zip_dalam(z_luar, n)
    except zipfile.BadZipFile:
        return None


def apk_cek(path):
    """Halaman cek: engine apa, bisa diterjemahkan atau tidak, dan alasannya. Tidak mengubah apa pun."""
    hasil = {"berkas": os.path.basename(path), "jenis": os.path.splitext(path)[1].lower().lstrip("."),
             "engine": "?", "status": "tidak", "alasan": [], "catatan": [], "pecahan": 0, "obb": 0}
    try:
        z_luar = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        hasil["alasan"].append("Berkas bukan APK/zip yang sah (rusak atau terenkripsi).")
        return hasil
    wadah = apk_wadah(path)
    semua = []                                      # (nama_wadah, nama_entri, ZipFile)
    for n, z, jenis in wadah:
        if jenis == "obb":
            hasil["obb"] += 1
            oz = _obb_zip(z_luar, n)
            if oz is None:
                hasil["catatan"].append(f"OBB {os.path.basename(n)} bukan zip (format khusus) -> isinya tidak bisa dibaca.")
                continue
            semua += [(n, x, oz) for x in oz.namelist()]
        else:
            if n:
                hasil["pecahan"] += 1
            semua += [(n, x, z) for x in z.namelist()]
    nama = [x for _, x, _ in semua]
    low = [x.lower() for x in nama]
    libs = [x for x in low if x.startswith("lib/") and x.endswith(".so")]

    def ada(pola):
        return [x for x in low if re.search(pola, x)]
    e, ket = "?", []
    if ada(r"(^|/)assets/x-game/") or ada(r"(^|/)assets/private\.mp3$") or any("librenpy" in x for x in libs):
        e = "RENPY"
        if ada(r"x-game/.*\.(rpyc|rpa|rpy)$") or ada(r"private\.mp3$"):
            hasil["status"] = "bisa"
        else:
            hasil["alasan"].append("Ren'Py terdeteksi, tetapi skrip (.rpyc/.rpa) tidak ditemukan di APK.")
    elif ada(r"(^|/)data/system\.json$"):
        e = "MZ" if ada(r"rmmz_core\.js$") else "MV"
        hasil["status"] = "bisa"
        if ada(r"data/.*\.json\.(rpgsave|enc)$") or ada(r"\.rpgmvp$|\.png_$"):
            ket.append("Aset gambar/audio terenkripsi (biasa di MV/MZ): tidak masalah, teks ada di data/*.json.")
    elif ada(r"data/scenario/.*\.ks$") and ada(r"(^|/)tyrano/"):
        e = "TYRANO"
        hasil["status"] = "bisa"
    elif ada(r"\.xp3$"):
        e = "KIRIKIRI"
        hasil["status"] = "bisa"
        ket.append("XP3 yang terenkripsi (umum di port resmi) baru ketahuan saat ekstrak; .ks di dalamnya akan dilewati.")
    elif ada(r"game\.rgss[23]?a?d?$") or ada(r"data/.*\.(rvdata2|rvdata|rxdata)$"):
        e = "RGSS"
        hasil["status"] = "bisa"
        ket.append("RPG Maker XP/VX/Ace perlu Ruby di Termux: pkg install ruby")
    elif ada(r"(^|/)assets/project\.binary$") or ada(r"(^|/)assets/.*\.pck$") or any("libgodot" in x for x in libs):
        e = "GODOT"
        enkrip = False
        for wn, x, z in semua:
            if x.lower().endswith(".pck") and x.lower().startswith("assets/"):
                try:
                    with z.open(x) as fh:
                        k = fh.read(64)
                    if k[:4] == GD_MAGIC and struct.unpack("<I", k[4:8])[0] >= 2 and struct.unpack("<I", k[20:24])[0] & 1:
                        enkrip = True
                except Exception:
                    pass
        if enkrip:
            hasil["alasan"].append("Isi PCK Godot dienkripsi pembuat game: tidak bisa dibaca tanpa kunci.")
        elif ada(r"(^|/)assets/project\.binary$") or ada(r"(^|/)assets/.*\.pck$"):
            hasil["status"] = "bisa"
            ket.append("Godot: yang bisa diterjemahkan = tabel terjemahan bawaan, teks scene, resource & file dialog. "
                       "Teks yang ditulis langsung di skrip (.gd/.gdc) tidak ikut.")
        else:
            hasil["alasan"].append("Library Godot ada, tetapi data game (project.binary / .pck) tidak ditemukan "
                                   "(mungkin di asset pack terpisah).")
    elif ada(r"(^|/)assets/bin/data/(globalgamemanagers|data\.unity3d)") or any("libunity.so" in x for x in libs):
        e = "UNITY"
        il2cpp = any("libil2cpp.so" in x for x in libs) or bool(ada(r"global-metadata\.dat$"))
        if not ada(r"(^|/)assets/bin/data/"):
            hasil["alasan"].append("Library Unity ada, tetapi data game tidak ada di berkas ini (biasanya di OBB atau "
                                   "asset pack). Pakai .xapk/.apks lengkap yang menyertakan OBB/asset pack.")
        else:
            try:
                unitypy()
                hasil["status"] = "mungkin"
            except RuntimeError:
                hasil["status"] = "mungkin"
                ket.append("Belum terpasang UnityPy: pip install UnityPy (wajib sebelum ekstrak).")
            ket.append(("IL2CPP" if il2cpp else "Mono") + ": teks di aset (TextAsset, I2 Localization, Unity Localization, "
                       "komponen ber-typetree) bisa; teks yang ditulis langsung di kode tidak.")
            ket.append("Kepastian baru diketahui saat ekstrak (laporan jumlah teks per jenis).")
    elif ada(r"(^|/)assets/(game\.droid|data\.win)$"):
        e = "GAMEMAKER"
        hasil["status"] = "mungkin"
        ket.append("GameMaker: teks di tabel string game.droid diterjemahkan langsung. Game yang dibuat dengan YYC "
                   "(kode mesin) menyimpan teks di library .so -> tidak bisa; kepastian diketahui saat ekstrak.")
    elif ada(r"(^|/)content/paks/[^/]+\.pak$"):
        e = "UNREAL"
        hasil["status"] = "mungkin"
        ket.append("Unreal Engine: yang diterjemahkan = teks lokalisasi (.locres) di dalam .pak. Hasil berupa patch pak "
                   "kecil (…_OCT_P.pak); arsip besar tidak disalin, jadi ringan di HP.")
        ket.append("Tidak bisa bila .pak dienkripsi (AES) atau dikompres Oodle, atau game tidak memakai .locres. "
                   "Kepastian baru diketahui saat ekstrak.")
    else:
        for lib, nm in MESIN_LAIN:
            if any(lib.lower() in x for x in libs):
                e = nm
                break
        if e == "?":
            hasil["alasan"].append("Engine tidak dikenali / data game tidak ada di APK (game native atau data diunduh "
                                   "saat pertama dibuka).")
        else:
            hasil["alasan"].append(f"Engine {e} belum didukung program ini.")
    hasil["engine"] = e
    hasil["catatan"] += ket
    if hasil["pecahan"]:
        hasil["catatan"].append(f"APK pecahan ({hasil['pecahan']} bagian): hasil berupa .apks, pasang dengan aplikasi SAI "
                                "(Split APKs Installer).")
    if hasil["obb"]:
        hasil["catatan"].append(f"{hasil['obb']} file OBB ikut diproses; salin hasilnya ke Android/obb/<nama paket>/.")
    alat = alat_tanda_tangan()
    if hasil["status"] != "tidak" and (not alat["apksigner"] or not alat["keytool"]):
        hasil["catatan"].append("Untuk membuat APK hasil nanti perlu: pkg install apksigner openjdk-17 "
                                "(boleh dipasang belakangan; terjemahan tetap bisa dikerjakan).")
    return hasil


def tampil_cek_apk(h):
    st = {"bisa": "BISA diterjemahkan", "mungkin": "KEMUNGKINAN BISA (dipastikan saat ekstrak)",
          "tidak": "TIDAK BISA diterjemahkan"}[h["status"]]
    baris = [f"Berkas  : {h['berkas']}", f"Engine  : {h['engine']}", f"Hasil   : {st}"]
    for a in h["alasan"]:
        baris.append("Alasan  : " + a)
    for c in h["catatan"]:
        baris.append("Catatan : " + c)
    UI.kotak("CEK APK", baris)


def _rel_tanpa_x(n):
    return "/".join(b[2:] if b.startswith("x-") else b for b in n.split("/"))


def apk_bongkar(path, tujuan):
    """Bongkar isi game (assets/ semua APK + isi OBB) ke folder tujuan. Peta asal setiap file disimpan di apk_info.json."""
    z_luar = zipfile.ZipFile(path)
    wadah = apk_wadah(path)
    peta, n = {}, 0
    os.makedirs(tujuan, exist_ok=True)
    awalan_x = False
    for wn, z, jenis in wadah:
        if jenis == "obb":
            z = _obb_zip(z_luar, wn)
            if z is None:
                continue
        for info in z.infolist():
            nm = info.filename
            if info.is_dir():
                continue
            if jenis == "apk" and not nm.startswith("assets/"):
                continue
            rel = nm[len("assets/"):] if nm.startswith("assets/") else nm
            if rel.split("/")[0].startswith("x-"):     # Ren'Py Android: setiap nama diberi awalan x-
                awalan_x = True
                rel = _rel_tanpa_x(rel)
            full = os.path.join(tujuan, *rel.split("/"))
            if rel in peta:
                continue                               # file sama di beberapa wadah: yang pertama dipakai
            if rel.lower().endswith((".pak", ".ucas", ".utoc")) and info.file_size > (8 << 20):
                # Unreal: arsip besar tidak disalin (hemat ruang); .pak dibaca langsung dari APK/OBB lewat rujukan
                if rel.lower().endswith(".pak"):
                    os.makedirs(os.path.dirname(full), exist_ok=True)
                    simpan_json(full + ".octref", {"wadah": wn, "nama": nm, "ukuran": info.file_size})
                peta[rel] = [wn, nm]
                n += 1
                continue
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with z.open(info) as src, open(full, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            peta[rel] = [wn, nm]
            n += 1
    info = {"apk": os.path.abspath(path), "ukuran": os.path.getsize(path), "mtime": int(os.path.getmtime(path)),
            "peta": peta, "awalan_x": awalan_x, "dibongkar": time.strftime("%Y-%m-%d %H:%M")}
    simpan_json(os.path.join(tujuan, APK_INFO), info, rapat=True)
    return n


PENANDA = None   # aplikasi Android: objek Java dengan buatKunci(ks, pass, alias, dname) & tandatangani(apk, ks, pass, alias)


def alat_tanda_tangan():
    if PENANDA is not None:
        return {"apksigner": "(aplikasi)", "keytool": "(aplikasi)"}
    return {"apksigner": shutil.which("apksigner"), "keytool": shutil.which("keytool")}


def _kunci_apk():
    """Satu kunci tanda tangan untuk semua game (update terjemahan bisa dipasang tanpa uninstall)."""
    ks = os.path.join(DIR_KUNCI, "penerjemah.keystore")
    if os.path.exists(ks):
        return ks
    alat = alat_tanda_tangan()
    if not alat["keytool"]:
        return None
    os.makedirs(DIR_KUNCI, exist_ok=True)
    if PENANDA is not None:
        err = str(PENANDA.buatKunci(ks, KUNCI_PASS, "penerjemah", "CN=Penerjemah Game, O=Pribadi, C=ID") or "")
        if err or not os.path.exists(ks):
            print("  [!] Gagal membuat kunci:", err[:200])
            return None
        print(f"  Kunci tanda tangan dibuat: {ks} (simpan baik-baik; dipakai untuk semua update).")
        return ks
    r = subprocess.run([alat["keytool"], "-genkeypair", "-keystore", ks, "-alias", "penerjemah", "-keyalg", "RSA",
                        "-keysize", "2048", "-validity", "10000", "-storepass", KUNCI_PASS, "-keypass", KUNCI_PASS,
                        "-dname", "CN=Penerjemah Game, O=Pribadi, C=ID"], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(ks):
        print("  [!] Gagal membuat kunci:", (r.stderr or r.stdout).strip()[:200])
        return None
    print(f"  Kunci tanda tangan dibuat: {ks} (simpan baik-baik; dipakai untuk semua update).")
    return ks


def _zip_entri_mentah(z, info):
    """Byte data terkompresi apa adanya (tanpa dekompresi ulang)."""
    f = z.fp
    f.seek(info.header_offset)
    h = f.read(30)
    nl, el = struct.unpack("<HH", h[26:30])
    f.seek(info.header_offset + 30 + nl + el)
    return f.read(info.compress_size)


def zip_tulis_rapi(tujuan, isi):
    """Tulis zip yang sudah 'zipalign': data entri STORED rata 4 byte (.so rata 4096).
    isi: [(nama, metode, crc, ukuran_asli, data_terkompresi, waktu_dos)] atau fungsi yang mengembalikan tuple itu
    (dibaca saat ditulis, jadi game besar tidak dimuat sekaligus ke memori)."""
    with open(tujuan, "wb") as o:
        pusat = []
        for x in isi:
            nama, metode, crc, uk, data, wkt = x() if callable(x) else x
            nb = nama.encode("utf-8")
            pos = o.tell()
            awal_data = pos + 30 + len(nb)
            ratakan = 4096 if (metode == 0 and nama.endswith(".so")) else (4 if metode == 0 else 1)
            ekstra = b""
            if ratakan > 1 and awal_data % ratakan:
                kurang = (ratakan - (awal_data + 6) % ratakan) % ratakan      # extra 0xD935 (penanda zipalign)
                ekstra = struct.pack("<HHH", 0xD935, 2 + kurang, ratakan) + b"\0" * kurang
            flag = 0x0800 if any(c > 127 for c in nb) else 0
            o.write(struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, flag, metode, wkt[1], wkt[0], crc, len(data), uk,
                                len(nb), len(ekstra)) + nb + ekstra)
            o.write(data)
            pusat.append((nb, metode, crc, uk, len(data), wkt, pos, flag))
        cd = o.tell()
        for nb, metode, crc, uk, cs, wkt, pos, flag in pusat:
            o.write(struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 20, 20, flag, metode, wkt[1], wkt[0], crc, cs, uk,
                                len(nb), 0, 0, 0, 0, 0, pos) + nb)
        akhir = o.tell()
        if akhir > 0xFFFFFFFF or len(pusat) > 0xFFFF:
            raise RuntimeError("Hasil lebih dari 4 GB / 65535 file: belum didukung.")
        o.write(struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, len(pusat), len(pusat), akhir - cd, cd, 0))


def _dos_waktu(info):
    y, mo, d, h, mi, s = info.date_time
    return ((max(y, 1980) - 1980) << 9 | mo << 5 | d, h << 11 | mi << 5 | s // 2)


def _bangun_wadah(z, ganti, tambah, buang_tanda=True, kompres=None):
    """Isi zip baru dari zip lama: entri di 'ganti' {nama: bytes} diganti, 'tambah' {nama: bytes} ditambahkan."""
    isi, sudah = [], set()
    for info in z.infolist():
        n = info.filename
        if info.is_dir():
            continue
        if buang_tanda and re.match(r"META-INF/(.*\.(SF|RSA|DSA|EC)|MANIFEST\.MF)$", n, re.I):
            continue
        wkt = _dos_waktu(info)
        metode = info.compress_type if info.compress_type in (0, 8) else 8
        if n in ganti:
            isi.append(_entri_baru(n, ganti[n], metode, wkt))
        elif kompres and n in kompres:                       # file media hasil kompres (path di cache)
            isi.append(lambda n=n, p=kompres[n], m=metode, w=wkt: _entri_baru(n, _baca_byte(p), m, w))
        else:
            isi.append(lambda n=n, i=info, w=wkt: (n, i.compress_type, i.CRC, i.file_size, _zip_entri_mentah(z, i), w))
        sudah.add(n)
    for n, data in tambah.items():
        if n not in sudah:
            isi.append(_entri_baru(n, data, 8, (33, 0)))
    return isi


def _baca_byte(p):
    with open(p, "rb") as f:
        return f.read()


def _entri_baru(n, data, metode, wkt):
    crc = zlib.crc32(data) & 0xFFFFFFFF
    if metode == 8:
        c = zlib.compressobj(6, zlib.DEFLATED, -15)
        kom = c.compress(data) + c.flush()
        return (n, 8, crc, len(data), kom, wkt)
    return (n, 0, crc, len(data), data, wkt)


def apk_berubah(pr, info):
    """File di folder game yang berbeda dari isi APK asli (berdasarkan salinan _asli) + file baru buatan program."""
    folder = pr.folder
    ubah = {}
    for src, dst, rel in _pasangan_asli(pr):
        if rel.split("/")[0] == "_paket" or not os.path.exists(dst) or _sama_file(src, dst):
            continue
        ubah[rel] = dst
    for p in pr.daftar_dibuat():
        if os.path.isfile(p):
            ubah[os.path.relpath(p, folder).replace(os.sep, "/")] = p
    return ubah


def aksi_kemas_apk(pr):
    """Bangun APK baru (atau .apks + OBB) dari APK asli + file yang diubah, lalu tanda tangani."""
    f_info = os.path.join(pr.folder, APK_INFO)
    if not os.path.exists(f_info):
        print("Game ini tidak berasal dari APK (apk_info.json tidak ada).")
        return False
    info = baca_json(f_info)
    apk = info["apk"]
    if not os.path.exists(apk):
        print(f"APK asli tidak ditemukan: {apk}. Taruh lagi APK itu di tempat semula.")
        return False
    ubah = apk_berubah(pr, info)
    kompres = getattr(pr, "kompres_apk", None)
    f_kom = os.path.join(pr.kerja, "kompres", "pakai_apk.json")
    if kompres is None and os.path.exists(f_kom):
        kompres = {r: p for r, p in baca_json(f_kom).get("hasil", {}).items() if os.path.exists(p)}
        if kompres:
            print(f"  Memakai {len(kompres)} file media hasil kompres sebelumnya.")
    kompres = kompres or {}
    if not ubah and not kompres:
        print("Belum ada file yang berubah. Jalankan Inject dulu (menu 3).")
        return False
    alat = alat_tanda_tangan()
    print(f"\n== KEMAS APK: {os.path.basename(apk)} ==  ({len(ubah)} file berubah/baru)")
    peta = info["peta"]
    per_wadah = {}
    for rel, p in ubah.items():
        with open(p, "rb") as f:
            data = f.read()
        if rel in peta:
            wn, nm = peta[rel]
            per_wadah.setdefault(wn, ({}, {}))[0][nm] = data
        else:
            wn, nm = _lokasi_baru(rel, peta, info.get("awalan_x"))
            per_wadah.setdefault(wn, ({}, {}))[1][nm] = data
    kom_wadah = {}
    for rel, p in kompres.items():                     # {rel: path hasil kompres}
        if rel in peta and rel not in ubah:
            wn, nm = peta[rel]
            kom_wadah.setdefault(wn, {})[nm] = p
    os.makedirs(DIR_APK_HASIL, exist_ok=True)
    stem = os.path.splitext(os.path.basename(apk))[0]
    z_luar = zipfile.ZipFile(apk)
    wadah = apk_wadah(apk)
    tmpdir = os.path.join(pr.kerja, "_kemas")
    shutil.rmtree(tmpdir, ignore_errors=True)
    os.makedirs(tmpdir)
    hasil_apk, hasil_obb = [], []
    for wn, z, jenis in wadah:
        g, t = per_wadah.get(wn, ({}, {}))
        kw = kom_wadah.get(wn, {})
        if jenis == "obb":
            if not g and not t and not kw:
                continue
            oz = _obb_zip(z_luar, wn)
            out = os.path.join(tmpdir, os.path.basename(wn))
            zip_tulis_rapi(out, _bangun_wadah(oz, g, t, buang_tanda=False, kompres=kw))
            hasil_obb.append((wn, out))
            continue
        nama = os.path.basename(wn) if wn else f"{stem}.apk"
        out = os.path.join(tmpdir, nama)
        zip_tulis_rapi(out, _bangun_wadah(z, g, t, kompres=kw))
        hasil_apk.append(out)
    ks = _kunci_apk()
    if not (alat["apksigner"] and ks):
        print("  [!] apksigner/keytool belum ada -> APK belum ditandatangani dan BELUM bisa dipasang.")
        print("      Pasang: pkg install apksigner openjdk-17   lalu jalankan menu Kemas APK lagi.")
    else:
        for p in hasil_apk:
            if PENANDA is not None:
                err = str(PENANDA.tandatangani(p, ks, KUNCI_PASS, "penerjemah") or "")
                if err:
                    print(f"  [!] Gagal menandatangani {os.path.basename(p)}: {err[:300]}")
                    return False
                continue
            r = subprocess.run([alat["apksigner"], "sign", "--ks", ks, "--ks-pass", f"pass:{KUNCI_PASS}",
                                "--key-pass", f"pass:{KUNCI_PASS}", "--ks-key-alias", "penerjemah", p],
                               capture_output=True, text=True)
            if r.returncode != 0:
                print(f"  [!] Gagal menandatangani {os.path.basename(p)}: {(r.stderr or r.stdout).strip()[:300]}")
                return False
            for sisa in (p + ".idsig",):
                if os.path.exists(sisa):
                    os.remove(sisa)
    if len(hasil_apk) == 1 and sum(1 for _, _, j in wadah if j == "apk") == 1:
        akhir = os.path.join(DIR_APK_HASIL, f"{stem}_id.apk")
        shutil.move(hasil_apk[0], akhir)
    else:
        akhir = os.path.join(DIR_APK_HASIL, f"{stem}_id.apks")
        with zipfile.ZipFile(akhir, "w", zipfile.ZIP_STORED) as zo:
            for p in hasil_apk:
                zo.write(p, os.path.basename(p))
    for wn, p in hasil_obb:
        dst = os.path.join(DIR_APK_HASIL, f"{stem}_obb", *wn.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(p, dst)
    shutil.rmtree(tmpdir, ignore_errors=True)
    print(f"Hasil: {akhir}")
    if hasil_obb:
        print(f"OBB  : {os.path.join(DIR_APK_HASIL, stem + '_obb')} -> salin isi folder Android/obb/... ke penyimpanan HP.")
    if akhir.endswith(".apks"):
        print("Pasang .apks dengan aplikasi SAI (Split APKs Installer).")
    print("Pemasangan pertama: uninstall dulu game aslinya (tanda tangan berbeda). Cadangkan save-nya bila perlu.")
    print("Update terjemahan berikutnya bisa langsung dipasang di atasnya (kunci yang sama).")
    return True


# ---------------- APK dari game PC: game HTML5 (RPG Maker MV/MZ, TyranoScript) ----------------
TEMPLAT_PEMBUNGKUS = ""              # aplikasi Android: path assets/pembungkus.apk yang sudah disalin (lihat app_api)
MESIN_WEB = ("MV", "MZ", "TYRANO")
PAKET_TEMPLAT = "com.oneclick.gamepembungkus"
LABEL_TEMPLAT = "Game Android One Click Translate"
_WEB_SIMPAN = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ogg", ".m4a", ".mp3", ".opus", ".webm", ".mp4", ".ogv",
               ".rpgmvp", ".rpgmvo", ".rpgmvm", ".png_", ".ogg_", ".m4a_", ".woff", ".woff2", ".zip", ".7z"}
_NWJS_EXT = (".exe", ".dll", ".pak", ".dat", ".bin", ".nexe", ".so", ".dylib", ".lnk")
_NWJS_DIR = {"locales", "swiftshader", "pnacl", "save", "lib", "__macosx"}
_NWJS_BERKAS = {"credits.html", "nw_100_percent.pak", "notification_helper.exe", "d3dcompiler_47.dll"}


def templat_pembungkus():
    """Templat APK pembungkus: dari aplikasi, atau pembungkus.apk di samping penerjemah.py / di folder kerja."""
    for p in (TEMPLAT_PEMBUNGKUS, os.environ.get("OCT_PEMBUNGKUS"),
              os.path.join(os.path.dirname(os.path.abspath(__file__)), "pembungkus.apk"),
              os.path.join(ROOT, "pembungkus.apk")):
        if p and os.path.isfile(p):
            return p
    return None


def _axml_pool(data):
    """Baca string pool AndroidManifest biner -> (offset chunk, ukuran chunk, flags, daftar string)."""
    if struct.unpack_from("<H", data, 0)[0] != 0x0003:
        raise ValueError("Bukan manifest biner (AXML).")
    t, hs, size, n, ns, flags, s_start, _ = struct.unpack_from("<HHIIIIII", data, 8)
    if t != 0x0001:
        raise ValueError("String pool manifest tidak ditemukan.")
    if ns:
        raise ValueError("String pool bergaya belum didukung.")
    offs = struct.unpack_from(f"<{n}I", data, 8 + hs)
    dasar, utf8, out = 8 + s_start, flags & 0x100, []
    for o in offs:
        p = dasar + o
        if utf8:
            p += 2 if data[p] & 0x80 else 1                  # panjang karakter (dilewati)
            nb = data[p]
            if nb & 0x80:
                nb = ((nb & 0x7F) << 8) | data[p + 1]
                p += 2
            else:
                p += 1
            out.append(data[p:p + nb].decode("utf-8", "replace"))
        else:
            nc = struct.unpack_from("<H", data, p)[0]
            p += 2
            if nc & 0x8000:
                nc = ((nc & 0x7FFF) << 16) | struct.unpack_from("<H", data, p)[0]
                p += 2
            out.append(data[p:p + nc * 2].decode("utf-16-le", "replace"))
    return 8, size, flags, hs, out


def axml_string(data):
    return _axml_pool(data)[4]


def axml_ganti_string(data, peta):
    """Ganti isi string di manifest biner (mis. nama paket & label). Indeks string tetap, jadi atribut yang
    merujuknya ikut berubah. String pool ditulis ulang lengkap (panjang boleh berbeda)."""
    awal, size, flags, hs, daftar = _axml_pool(data)
    daftar = [peta.get(s, s) for s in daftar]
    utf8 = flags & 0x100
    isi, offs = bytearray(), []
    for s in daftar:
        offs.append(len(isi))
        if utf8:
            b = s.encode("utf-8")
            for v in (len(s), len(b)):
                isi += bytes([v]) if v < 0x80 else bytes([0x80 | (v >> 8), v & 0xFF])
            isi += b + b"\0"
        else:
            b = s.encode("utf-16-le")
            nc = len(b) // 2
            isi += struct.pack("<H", nc) if nc < 0x8000 else struct.pack("<HH", 0x8000 | (nc >> 16), nc & 0xFFFF)
            isi += b + b"\0\0"
    while len(isi) % 4:
        isi += b"\0"
    tambahan_kepala = data[awal + 28:awal + hs]
    s_start = hs + 4 * len(daftar)
    baru_size = s_start + len(isi)
    chunk = struct.pack("<HHIIIIII", 0x0001, hs, baru_size, len(daftar), 0, flags & 0x100, s_start, 0) + \
        tambahan_kepala + struct.pack(f"<{len(daftar)}I", *offs) + bytes(isi)
    hasil = bytearray(data[:awal] + chunk + data[awal + size:])
    struct.pack_into("<I", hasil, 4, len(hasil))
    return bytes(hasil)


def nama_paket_game(nama):
    """Nama paket Android tetap per game (update APK bisa dipasang di atas versi sebelumnya)."""
    s = unicodedata.normalize("NFKD", nama).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]", "", s)[:20]
    if not s or not s[0].isalpha():
        s = "g" + s
    return f"com.oct.{s}.g{zlib.crc32(nama.encode('utf-8')) & 0xFFFFFF:06x}"


def _baca_teks(p):
    try:
        with open(p, "rb") as f:
            b = f.read()
    except OSError:
        return ""
    for enc in ("utf-8-sig", "utf-16", "cp932"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", "replace")


def info_game_web(root, engine):
    """-> (judul, lebar, tinggi) dari data game (untuk nama aplikasi & orientasi layar)."""
    judul, w, h = "", 816, 624
    if engine in ("MV", "MZ"):
        f = ci(ci(root, "data") or root, "System.json")
        try:
            sy = json.loads(_baca_teks(f)) if f else {}
        except ValueError:
            sy = {}
        judul = str(sy.get("gameTitle") or "").strip()
        adv = sy.get("advanced") or {}
        if adv.get("screenWidth") and adv.get("screenHeight"):
            w, h = int(adv["screenWidth"]), int(adv["screenHeight"])
        else:                                             # MV: plugin inti (mis. YEP_CoreEngine) bisa mengubah ukuran
            pj = _baca_teks(ci(ci(root, "js") or root, "plugins.js") or "")
            mw = re.search(r'"Screen Width"\s*:\s*"(\d+)"', pj)
            mh = re.search(r'"Screen Height"\s*:\s*"(\d+)"', pj)
            if mw and mh:
                w, h = int(mw.group(1)), int(mh.group(1))
    else:
        cfg = ci(ci(ci(root, "data") or root, "system") or root, "Config.tjs")
        t = _baca_teks(cfg) if cfg else ""
        m = re.search(r"^\s*;\s*System\.title\s*=\s*(.+?)\s*;?\s*$", t, re.M)
        judul = m.group(1).strip() if m else ""
        mw = re.search(r"^\s*;\s*scWidth\s*=\s*(\d+)", t, re.M)
        mh = re.search(r"^\s*;\s*scHeight\s*=\s*(\d+)", t, re.M)
        if mw and mh:
            w, h = int(mw.group(1)), int(mh.group(1))
    if not judul:
        m = re.search(r"<title>\s*([^<]+?)\s*</title>", _baca_teks(ci(root, "index.html") or ""), re.I)
        judul = m.group(1) if m else ""
    return judul, w, h


def _ikon_game_web(root, folder):
    """Path ikon game (icon/icon.png atau ikon jendela NW.js di package.json), atau None."""
    calon = [os.path.join(root, "icon", "icon.png"), os.path.join(folder, "icon", "icon.png")]
    for d in (root, os.path.dirname(root), folder):
        pj = ci(d, "package.json")
        if pj:
            try:
                ik = (json.loads(_baca_teks(pj)).get("window") or {}).get("icon")
                if ik:
                    calon.append(os.path.join(d, ik))
            except (ValueError, AttributeError):
                pass
    calon += [os.path.join(root, "favicon.ico"), os.path.join(root, "tyrano", "images", "system", "icon.png")]
    for p in calon:
        if p and os.path.isfile(p) and os.path.getsize(p) > 100:
            return p
    return None


def buat_ikon_apk(sumber, judul):
    """PNG 512x512 untuk ikon aplikasi. Tanpa Pillow: PNG asli dipakai apa adanya (None bila bukan PNG)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        if sumber and sumber.lower().endswith(".png"):
            return _baca_byte(sumber)
        return None
    W = 512
    try:
        if sumber:
            im = Image.open(sumber)
            im = im.convert("RGBA")
            im.thumbnail((W, W), Image.LANCZOS)
            if im.width < W * 0.6:                              # ikon kecil: perbesar halus
                k = W / max(im.width, im.height)
                im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
            kanvas = Image.new("RGBA", (W, W), (0, 0, 0, 0))
            kanvas.paste(im, ((W - im.width) // 2, (W - im.height) // 2), im)
            b = io.BytesIO()
            kanvas.save(b, "PNG", optimize=True)
            return b.getvalue()
    except Exception:
        pass
    # tanpa ikon: gradasi warna + huruf pertama judul
    h = zlib.crc32(judul.encode("utf-8"))
    a = ((h >> 16) & 0x7F) + 60, ((h >> 8) & 0x7F) + 60, (h & 0x7F) + 110
    c = (a[0] // 2, a[1] // 2, min(255, a[2] + 40))
    im = Image.new("RGBA", (W, W))
    d = ImageDraw.Draw(im)
    for y in range(W):
        t = y / W
        d.line([(0, y), (W, y)], fill=tuple(int(a[i] + (c[i] - a[i]) * t) for i in range(3)) + (255,))
    huruf = (re.sub(r"[^\w]", "", judul) or "G")[0].upper()
    font = None
    for nama in ("DejaVuSans-Bold.ttf", "/system/fonts/Roboto-Bold.ttf", "/system/fonts/NotoSansCJK-Regular.ttc"):
        try:
            font = ImageFont.truetype(nama, 300)
            break
        except Exception:
            continue
    if font is None:
        try:
            font = ImageFont.load_default(size=300)
        except Exception:
            font = None
    if font is not None:
        d.text((W / 2, W / 2), huruf, fill=(255, 255, 255, 240), font=font, anchor="mm")
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    return b.getvalue()


def _js_android(engine, ada_m4a):
    """Skrip kecil yang disisipkan ke index.html: penyesuaian game PC agar jalan di Android."""
    baris = ["/* One Click Translate: penyesuaian game PC untuk Android */", "(function(){"]
    if engine == "MV" and not ada_m4a:
        # MV di HP mencari audio .m4a; build PC biasanya hanya berisi .ogg (WebView Android bisa memutar ogg)
        baris.append("  if(window.AudioManager){AudioManager.audioFileExt=function(){return '.ogg';};}")
    baris.append("})();")
    return "\n".join(baris) + "\n"


def _sisip_skrip(html, nama_js):
    tag = f'<script type="text/javascript" src="{nama_js}"></script>\n'.encode()
    m = None
    for m in re.finditer(rb"</body\s*>", html, re.I):
        pass
    if m:
        return html[:m.start()] + tag + html[m.start():]
    return html + b"\n" + tag


def _tandatangani(p):
    """Tanda tangani APK dengan kunci bersama. -> True / False."""
    alat, ks = alat_tanda_tangan(), _kunci_apk()
    if not (alat["apksigner"] and ks):
        print("  [!] apksigner/keytool belum ada -> APK belum ditandatangani dan BELUM bisa dipasang.")
        print("      Pasang: pkg install apksigner openjdk-17   lalu ulangi.")
        return False
    if PENANDA is not None:
        err = str(PENANDA.tandatangani(p, ks, KUNCI_PASS, "penerjemah") or "")
        if err:
            print(f"  [!] Gagal menandatangani: {err[:300]}")
            return False
        return True
    r = subprocess.run([alat["apksigner"], "sign", "--ks", ks, "--ks-pass", f"pass:{KUNCI_PASS}",
                        "--key-pass", f"pass:{KUNCI_PASS}", "--ks-key-alias", "penerjemah", p],
                       capture_output=True, text=True)
    if os.path.exists(p + ".idsig"):
        os.remove(p + ".idsig")
    if r.returncode != 0:
        print(f"  [!] Gagal menandatangani: {(r.stderr or r.stdout).strip()[:300]}")
        return False
    return True


def file_apk_web(pr):
    return os.path.join(DIR_APK_HASIL, f"{aman_nama(pr.nama)}_android.apk")


def aksi_apk_web(pr, opsi=None):
    """Bangun APK Android dari game PC HTML5 (RPG Maker MV/MZ, TyranoScript) dengan templat pembungkus WebView.
    opsi (untuk uji/otomatis): {sumber: 'asli'|'kecil', nama, orientasi: landscape|portrait|sensor}."""
    opsi = opsi or {}
    if pr.engine not in MESIN_WEB:
        print("Fitur ini khusus RPG Maker MV/MZ dan TyranoScript (game HTML5).")
        if pr.engine == "RGSS":
            print("RPG Maker XP/VX/VX Ace adalah program Windows: mainkan lewat JoiPlay.")
        return False
    if dari_apk(pr):
        print("Game ini berasal dari APK: pakai menu K (Buat APK hasil terjemahan).")
        return False
    tpl = templat_pembungkus()
    if not tpl:
        print("Templat pembungkus (pembungkus.apk) tidak ditemukan. Di aplikasi Android templat sudah terpasang;")
        print("di Termux/PC, unduh pembungkus.apk dari halaman Releases dan taruh di samping penerjemah.py.")
        return False
    print(f"\n== BUAT APK DARI GAME PC: {pr.nama} ==")
    sumber = pr.folder
    kecil = os.path.join(DIR_ANDROID, pr.nama)
    if os.path.isdir(kecil) and cek_root(kecil):
        pakai = opsi.get("sumber")
        if pakai is None:
            pakai = "kecil" if tanya("Pakai salinan hasil Kecilkan ukuran (APK lebih kecil)? (y/n)", "y").lower().startswith("y") else "asli"
        if pakai == "kecil":
            sumber = kecil
            print(f"  Sumber: salinan yang sudah dikecilkan ({kecil})")
    else:
        print("  Tips: jalankan Kecilkan ukuran (menu 15, simpan ke _android) dulu agar APK jauh lebih kecil.")
    r = cek_root(sumber)
    root = r[2] if r and r[0] == pr.engine else None
    if not root or not ci(root, "index.html"):
        print("  [!] index.html game tidak ditemukan. Game ini mungkin terkemas (mis. app.asar / exe NW.js) dan perlu dibongkar dulu.")
        return False
    judul, w, h = info_game_web(root, pr.engine)
    judul = (judul or pr.nama).strip()[:50]
    nama_app = (opsi.get("nama") or tanya("Nama aplikasi di HP", judul)).strip()[:50] or judul
    bawaan = "2" if h > w * 1.05 else "1"
    o = opsi.get("orientasi")
    if not o:
        j = tanya(f"Orientasi layar (game {w}x{h}): 1 mendatar (landscape) | 2 tegak (portrait) | 3 ikut putaran HP", bawaan)
        o = {"2": "portrait", "3": "sensor"}.get(j.strip(), "landscape")
    paket = nama_paket_game(pr.nama)

    z = zipfile.ZipFile(tpl)
    try:
        man = axml_ganti_string(z.read("AndroidManifest.xml"), {PAKET_TEMPLAT: paket, LABEL_TEMPLAT: nama_app})
    except (KeyError, ValueError) as e:
        print(f"  [!] Templat pembungkus rusak: {e}")
        return False
    if paket not in axml_string(man):
        print("  [!] Templat pembungkus tidak cocok (nama paket templat tidak ditemukan).")
        return False
    ganti = {"AndroidManifest.xml": man}
    ikon = buat_ikon_apk(_ikon_game_web(root, sumber), nama_app)
    if ikon:
        png = [n for n in z.namelist() if n.startswith("res/") and n.lower().endswith(".png")]
        for n in [n for n in png if os.path.basename(n).lower() == "ikon.png"] or png:   # templat: res/drawable-nodpi*/ikon.png
            ganti[n] = ikon
    isi = _bangun_wadah(z, ganti, {})

    ada_m4a, n_file, total = False, 0, 0
    for akar, ds, fs in os.walk(root):
        rel_akar = os.path.relpath(akar, root).replace(os.sep, "/")
        atas = rel_akar == "."
        ds[:] = sorted(d for d in ds if not d.startswith(".") and not (atas and d.lower() in _NWJS_DIR))
        for f in sorted(fs):
            fl = f.lower()
            if atas and (fl.endswith(_NWJS_EXT) or fl in _NWJS_BERKAS):
                continue
            if fl in (APK_INFO.lower(), "thumbs.db", "desktop.ini") or fl.endswith((".bak", ".tmp")):
                continue
            p = os.path.join(akar, f)
            rel = f if atas else f"{rel_akar}/{f}"
            if fl.endswith((".m4a", ".m4a_", ".rpgmvm")):
                ada_m4a = True
            nama = "assets/www/" + rel
            wkt = _dos_waktu(zipfile.ZipInfo(date_time=time.localtime(os.path.getmtime(p))[:6]))
            if rel.lower() == "index.html":
                isi.append(_entri_baru(nama, _sisip_skrip(_baca_byte(p), "oct_android.js"), 8, wkt))
            else:
                m = 0 if os.path.splitext(fl)[1] in _WEB_SIMPAN else 8
                isi.append(lambda n=nama, p=p, m=m, w=wkt: _entri_baru(n, _baca_byte(p), m, w))
            n_file += 1
            total += os.path.getsize(p)
    isi.append(_entri_baru("assets/www/oct_android.js", _js_android(pr.engine, ada_m4a).encode(), 8, (33, 0)))
    atur = {"engine": pr.engine, "orientasi": o, "nama": nama_app, "paket": paket, "versi_penerjemah": VERSI}
    isi.append(_entri_baru("assets/oct_pembungkus.json", json.dumps(atur, ensure_ascii=False).encode("utf-8"), 8, (33, 0)))
    print(f"  {n_file} file game ({fmt_ukuran(total)}) · paket {paket} · layar {o}")

    os.makedirs(DIR_APK_HASIL, exist_ok=True)
    akhir = file_apk_web(pr)
    tmp = akhir + ".tmp"
    try:
        zip_tulis_rapi(tmp, isi)
        tanda_ok = _tandatangani(tmp)
    except RuntimeError as e:
        print(f"  [!] {e}")
        return False
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)                       # dihentikan: jangan tinggalkan APK setengah jadi
        raise
    finally:
        z.close()
    if not tanda_ok:
        os.replace(tmp, akhir[:-4] + "_belum_ditandatangani.apk")
        return False
    os.replace(tmp, akhir)
    print(f"Hasil: {akhir} ({fmt_ukuran(os.path.getsize(akhir))})")
    print(f"Nama aplikasi: {nama_app}. Data simpanan game tersimpan di dalam aplikasi ini (tidak ikut save versi PC).")
    print("Tombol kembali: RPG Maker = batal/menu (Esc); TyranoScript = tanya keluar.")
    print("Bila ada plugin khusus PC (Steam, akses file), sebagian fitur game bisa tidak jalan.")
    return True


def _wadah_obb(wn):
    return wn.lower().endswith(".obb")


def _lokasi_baru(rel, peta, awalan_x=False):
    """File baru (mis. loader Ren'Py, patch.xp3) ditaruh di wadah & folder yang sama dengan file lain di foldernya."""
    d, base = (rel.rsplit("/", 1) if "/" in rel else ("", rel))
    if awalan_x:
        base = "x-" + base
    for r, (wn, nm) in peta.items():
        if (r.rsplit("/", 1)[0] if "/" in r else "") == d:
            return wn, (nm.rsplit("/", 1)[0] + "/" + base) if "/" in nm else base
    wn = next((w for w, _ in peta.values() if not _wadah_obb(w)), "")
    jalur = "/".join(("x-" + b) if awalan_x else b for b in rel.split("/"))
    return wn, "assets/" + jalur


def daftar_apk():
    return [os.path.join(ROOT, f) for f in sorted(os.listdir(ROOT))
            if f.lower().endswith(EKS_APK) and os.path.isfile(os.path.join(ROOT, f))]


def folder_untuk_apk(path):
    return os.path.join(ROOT, aman_nama(os.path.splitext(os.path.basename(path))[0]) + "_apk")


def alur_apk(path):
    """Halaman awal APK: cek dulu; bila bisa -> bongkar -> kembalikan folder game. None bila batal/tidak bisa."""
    print(f"\nMemeriksa {os.path.basename(path)} ...")
    h = apk_cek(path)
    print()
    tampil_cek_apk(h)
    if h["status"] == "tidak":
        print("APK ini tidak diproses.")
        return None
    folder = folder_untuk_apk(path)
    if os.path.exists(os.path.join(folder, APK_INFO)):
        info = baca_json(os.path.join(folder, APK_INFO))
        if info.get("ukuran") == os.path.getsize(path):
            print(f"APK ini sudah dibongkar sebelumnya: {os.path.basename(folder)} (lanjutkan dari sana).")
            return folder
        print("[!] Folder hasil bongkaran sebelumnya berasal dari APK yang berbeda ukurannya.")
        if not tanya("Bongkar ulang? Terjemahan di _kerja tetap aman (y/n)", "n").lower().startswith("y"):
            return folder
        shutil.rmtree(folder)
    if not tanya("Bongkar APK dan lanjut ke penerjemahan? (y/n)", "y").lower().startswith("y"):
        return None
    print("Membongkar ...")
    n = apk_bongkar(path, folder)
    print(f"{n} file dibongkar ke {folder}")
    return folder


# ==========================================================
# KOMPRES UNTUK ANDROID: gambar/audio/video dikecilkan; saat disalin ke _android/ file khusus PC
# (runtime NW.js, program Python Ren'Py untuk Windows/Linux/Mac, file sampah sistem) boleh tidak diikutkan
# Kualitas turun paling banyak 25% dari asli: audio/video bitrate >= 75% asli, pngquant kualitas >= 75.
# Tingkat: ringan (PNG tanpa ubah tampilan saja) | sedang (85%) | kuat (75%).
# Hasil ke _android/<game>/ (folder game asli tidak disentuh), atau menimpa di tempat (dengan konfirmasi).
# ==========================================================
TINGKAT_KOMPRES = {"ringan": None, "sedang": 0.85, "kuat": 0.75}
EKS_AUDIO_K = (".ogg", ".m4a", ".mp3", ".opus")
EKS_VIDEO_K = (".webm", ".mp4", ".ogv", ".m4v")
EKS_PNG_K = (".png",)
EKS_ENKRIP_MV = {".rpgmvp": ".png", ".png_": ".png", ".rpgmvo": ".ogg", ".ogg_": ".ogg", ".rpgmvm": ".m4a", ".m4a_": ".m4a"}
DIR_ANDROID = os.path.join(ROOT, "_android")


def alat_kompres():
    return {k: shutil.which(k) for k in ("ffmpeg", "ffprobe", "pngquant", "optipng", "zip")}


def _kunci_mv(pr):
    """Kunci enkripsi aset RPG Maker MV/MZ (System.json -> encryptionKey) atau None."""
    try:
        sysf = ci(ci(pr.root, "data"), "System.json")
        k = baca_json(sysf).get("encryptionKey") if sysf else None
        return bytes.fromhex(k) if k else None
    except Exception:
        return None


def mv_buka_aset(data, kunci):
    isi = bytearray(data[16:])
    for i in range(min(16, len(isi))):
        isi[i] ^= kunci[i]
    return bytes(isi)


def mv_kunci_aset(data, kepala, kunci):
    isi = bytearray(data)
    for i in range(min(16, len(isi))):
        isi[i] ^= kunci[i]
    return kepala + bytes(isi)


def _bitrate_ffmpeg(path, alat):
    """Seperti _bitrate, tapi dibaca dari keluaran 'ffmpeg -i' (aplikasi Android tidak membawa ffprobe)."""
    if not alat.get("ffmpeg"):
        return None, None
    r = subprocess.run([alat["ffmpeg"], "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace")
    teks = r.stderr or ""
    total = None
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+).*?bitrate:\s*(\d+)\s*kb/s", teks)
    if m:
        total = int(m.group(4)) * 1000
    else:
        m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", teks)
        if m:
            dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
            if dur > 0:
                total = int(os.path.getsize(path) * 8 / dur)
    st = {}
    for jenis, br in re.findall(r"Stream #\S+.*?:\s*(Audio|Video):[^\n]*?(\d+)\s*kb/s", teks):
        st.setdefault(jenis.lower(), int(br) * 1000)
    return total, st


def _media_utuh(path, alat):
    """True bila file media hasil bisa dibuka & didekode (dua detik pertama)."""
    if alat.get("ffprobe"):
        return subprocess.run([alat["ffprobe"], "-v", "error", path], capture_output=True, text=True).returncode == 0
    r = subprocess.run([alat["ffmpeg"], "-v", "error", "-i", path, "-t", "2", "-f", "null", "-"], capture_output=True, text=True)
    return r.returncode == 0


def _bitrate(path, alat):
    """bit/detik audio atau video (perkiraan dari ffprobe, atau dari ffmpeg bila ffprobe tidak ada) atau None."""
    if not alat.get("ffprobe"):
        return _bitrate_ffmpeg(path, alat)
    r = subprocess.run([alat["ffprobe"], "-v", "error", "-show_entries", "format=bit_rate,duration:stream=codec_type,bit_rate",
                        "-of", "json", path], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout)
    except Exception:
        return None, None
    fm = j.get("format", {})
    total = int(float(fm.get("bit_rate") or 0)) or None
    dur = float(fm.get("duration") or 0)
    if not total and dur:
        total = int(os.path.getsize(path) * 8 / dur)
    st = {s.get("codec_type"): int(s["bit_rate"]) for s in j.get("streams", []) if str(s.get("bit_rate", "")).isdigit()}
    return total, st


def kompres_satu(src, ekst, tingkat, alat, tmpdir):
    """Kecilkan satu file media. -> (path_hasil atau None, keterangan). src = file biasa (bukan terenkripsi)."""
    faktor = TINGKAT_KOMPRES[tingkat]
    ukuran = os.path.getsize(src)
    keluar = os.path.join(tmpdir, f"k{threading.get_ident()}_{os.getpid()}{ekst}")
    if ekst in EKS_PNG_K:
        hasil = src
        if faktor and alat.get("pngquant"):
            q = int(faktor * 100)
            r = subprocess.run([alat["pngquant"], f"--quality={q}-100", "--skip-if-larger", "--strip", "--speed", "3",
                                "--force", "--output", keluar, src], capture_output=True)
            if r.returncode == 0 and os.path.exists(keluar):
                hasil = keluar
        if alat.get("optipng"):
            if hasil == src:
                shutil.copyfile(src, keluar)
                hasil = keluar
            subprocess.run([alat["optipng"], "-quiet", "-o2", "-strip", "all", hasil], capture_output=True)
        if hasil != src and os.path.exists(hasil) and os.path.getsize(hasil) < ukuran:
            return hasil, ""
        return None, "tidak lebih kecil"
    if not faktor:
        return None, "tingkat ringan: hanya PNG"
    if not alat.get("ffmpeg"):
        return None, "ffmpeg belum terpasang"
    total, per = _bitrate(src, alat)
    if ekst in EKS_AUDIO_K:
        br = (per or {}).get("audio") or total
        if not br:
            return None, "bitrate tidak terbaca"
        target = max(int(br * faktor / 1000), 32)
        kodek = {".ogg": ["-c:a", "libvorbis"], ".m4a": ["-c:a", "aac"], ".mp3": ["-c:a", "libmp3lame"],
                 ".opus": ["-c:a", "libopus"]}[ekst]
        cmd = [alat["ffmpeg"], "-y", "-v", "error", "-i", src, "-vn", "-map_metadata", "0"] + kodek + [
            "-b:a", f"{target}k", keluar]
        if ekst == ".ogg":
            cmd[-1:-1] = ["-f", "ogg"]
    else:
        vb = (per or {}).get("video") or (total and int(total * 0.9))
        if not vb:
            return None, "bitrate tidak terbaca"
        ab = (per or {}).get("audio")
        target = max(int(vb * faktor / 1000), 100)
        kodek = {".webm": ["-c:v", "libvpx", "-c:a", "libvorbis"], ".ogv": ["-c:v", "libtheora", "-c:a", "libvorbis"]}.get(
            ekst, ["-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac"])
        cmd = [alat["ffmpeg"], "-y", "-v", "error", "-i", src] + kodek + ["-b:v", f"{target}k"]
        if ab:
            cmd += ["-b:a", f"{max(int(ab * faktor / 1000), 32)}k"]
        cmd += [keluar]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(keluar) or os.path.getsize(keluar) == 0:
        return None, "ffmpeg gagal: " + (r.stderr or "").strip()[-80:]
    if not _media_utuh(keluar, alat):
        return None, "hasil tidak bisa dibuka"
    if os.path.getsize(keluar) >= ukuran:
        return None, "tidak lebih kecil"
    return keluar, ""


def daftar_media(pr):
    """-> [(rel, path, ekst_asli, ekst_media, terenkripsi)] file media lepas di folder game."""
    out = []
    for r, ds, fs in os.walk(pr.folder):
        ds[:] = [x for x in ds if not x.startswith((".", "_"))]
        for f in fs:
            low = f.lower()
            ek = os.path.splitext(low)[1]
            p = os.path.join(r, f)
            rel = os.path.relpath(p, pr.folder).replace(os.sep, "/")
            if ek in EKS_ENKRIP_MV:
                out.append((rel, p, ek, EKS_ENKRIP_MV[ek], True))
            elif ek in EKS_PNG_K + EKS_AUDIO_K + EKS_VIDEO_K:
                out.append((rel, p, ek, ek, False))
    return out


def jalankan_kompres(pr, tingkat):
    """Kompres semua media (dengan cache: file yang sudah dikompres tidak diulang). -> {rel: path_hasil}"""
    alat = alat_kompres()
    if not alat["pngquant"] and not alat["optipng"] and not alat["ffmpeg"]:
        print("Alat kompres belum ada. Pasang: pkg install ffmpeg pngquant optipng")
        return None
    kurang = [k for k in ("ffmpeg", "pngquant", "optipng") if not alat[k]]
    if kurang:
        print(f"  [Info] Belum terpasang: {', '.join(kurang)} -> jenis file terkait dilewati.")
    cache = os.path.join(pr.kerja, "kompres", tingkat)
    os.makedirs(cache, exist_ok=True)
    f_idx = os.path.join(cache, "indeks.json")
    idx = baca_json(f_idx) if os.path.exists(f_idx) else {}
    kunci = _kunci_mv(pr)
    f_timpa = os.path.join(pr.kerja, "kompres", "ditimpa.json")   # file game yang SUDAH berisi versi kecil
    timpa = baca_json(f_timpa) if os.path.exists(f_timpa) else {}
    media = daftar_media(pr)
    if not media:
        print("Tidak ada gambar/audio/video lepas yang bisa dikompres.")
        return {}
    tmpdir = os.path.join(cache, "_tmp")
    os.makedirs(tmpdir, exist_ok=True)
    hasil, kunci_idx = {}, threading.Lock()
    stat = Counter()
    t0 = time.time()
    henti = threading.Event()

    def kerja(item):
        rel, p, ek, em, enk = item
        if henti.is_set():
            return rel, None, "dihentikan"
        st = os.stat(p)
        tanda = f"{st.st_size}:{int(st.st_mtime)}"
        if timpa.get(rel) == tanda:
            return rel, None, "sudah kecil"          # jangan dikompres dua kali (kualitas turun lagi)
        with kunci_idx:
            lama = idx.get(rel)
        if lama and lama[0] == tanda:
            return rel, (os.path.join(cache, lama[1]) if lama[1] else None), "cache"
        src = p
        if enk:
            if not kunci:
                return rel, None, "terenkripsi tanpa kunci"
            with open(p, "rb") as f:
                raw = f.read()
            src = os.path.join(tmpdir, f"d{threading.get_ident()}{em}")
            with open(src, "wb") as f:
                f.write(mv_buka_aset(raw, kunci))
        out, ket = kompres_satu(src, em, tingkat, alat, tmpdir)
        simpan = ""
        if out:
            simpan = re.sub(r"[^\w.\-]", "_", rel)
            dst = os.path.join(cache, simpan)
            if enk:
                with open(out, "rb") as f:
                    data = f.read()
                with open(dst, "wb") as f:
                    f.write(mv_kunci_aset(data, raw[:16], kunci))
            else:
                shutil.move(out, dst)
        with kunci_idx:
            idx[rel] = [tanda, simpan]
        return rel, (os.path.join(cache, simpan) if simpan else None), ket or "ok"

    n_pekerja = max(1, min(4, (os.cpu_count() or 2) // 2))
    if alasan_hemat():
        n_pekerja = 1
        print(f"[Hemat daya] {alasan_hemat()}: kompres memakai 1 proses saja (lebih lambat, HP tidak makin panas).")
    print(f"Mengompres {len(media)} file media (tingkat {tingkat}, {n_pekerja} proses) ...")
    selesai = 0
    ex = ThreadPoolExecutor(n_pekerja)
    try:
        for rel, out, ket in ex.map(kerja, media):
            selesai += 1
            stat[ket if ket in ("ok", "cache", "sudah kecil") else "dilewati"] += 1
            if out:
                hasil[rel] = out
            if selesai % 25 == 0 or selesai == len(media):
                with kunci_idx:                  # pekerja lain sedang menambah idx: simpan salinannya
                    salin = dict(idx)
                simpan_json(f_idx, salin)
                print(f"  {selesai}/{len(media)}  ({fmt_waktu(time.time() - t0)})", end="\r")
    except KeyboardInterrupt:
        # Dihentikan: antrean dibatalkan, file yang sedang dikompres diselesaikan (beberapa detik), lalu
        # hasil yang sudah jadi dicatat di cache sehingga menjalankan ulang melanjutkan dari sini.
        henti.set()
        ex.shutdown(wait=True, cancel_futures=True)
        with kunci_idx:
            simpan_json(f_idx, dict(idx))
        shutil.rmtree(tmpdir, ignore_errors=True)
        print(f"\n  Dihentikan. {len(idx)} file sudah tercatat di cache; jalankan lagi untuk melanjutkan.")
        print("  File game tidak diubah (hasil baru ditulis setelah semua media selesai).")
        raise
    ex.shutdown(wait=True)
    print()
    simpan_json(f_idx, idx)
    shutil.rmtree(tmpdir, ignore_errors=True)
    sebelum = sum(os.path.getsize(os.path.join(pr.folder, r)) for r in hasil)
    sesudah = sum(os.path.getsize(p) for p in hasil.values())
    print(f"  Dikecilkan: {len(hasil)} file ({stat['cache']} dari cache), dilewati: {stat['dilewati']}"
          + (f", sudah versi kecil: {stat['sudah kecil']}" if stat["sudah kecil"] else ""))
    if hasil:
        print(f"  Ukuran file itu: {fmt_ukuran(sebelum)} -> {fmt_ukuran(sesudah)} (hemat {fmt_ukuran(sebelum - sesudah)})")
    return hasil


def fmt_ukuran(n):
    for s in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024 or s == "GB":
            return f"{n:.0f} {s}" if s == "B" else f"{n:.1f} {s}"
        n /= 1024


# ---- file khusus PC yang tidak dipakai di Android (JoiPlay / APK pembungkus) ----
_SAMPAH_OS = {"thumbs.db", "desktop.ini", ".ds_store", "ehthumbs.db"}
_NW_PENANDA = ("nw.dll", "nw.pak", "nw_elf.dll", "resources.pak", "icudtl.dat", "node.dll")
_RENPY_LIB_PC = re.compile(r"^(?:py\d-)?(?:windows|linux|mac|darwin)(?:-|$)", re.I)


def file_khusus_pc(pr):
    """File/folder yang hanya berguna di PC dan aman dibuang bila game dimainkan di Android (JoiPlay atau APK).
    -> (set rel file, set rel folder, total byte). Sengaja hati-hati: engine yang exe-nya bisa berisi data game
    (KiriKiri, Unity, Godot, engine VN) tidak disentuh, kecuali file sampah sistem."""
    berkas, folder = set(), set()
    akar = pr.folder
    try:
        atas = os.listdir(akar)
    except OSError:
        return berkas, folder, 0
    low = {x.lower(): x for x in atas}
    if pr.engine in ("MV", "MZ", "TYRANO") and any(n in low for n in _NW_PENANDA):
        # Runtime NW.js (Chromium untuk Windows): di Android game HTML5 jalan di WebView.
        for x in atas:
            xl, px = x.lower(), os.path.join(akar, x)
            if os.path.isdir(px):
                if xl in ("locales", "swiftshader", "pnacl"):
                    folder.add(x)
            elif xl in _NWJS_BERKAS or xl.endswith((".dll", ".pak", ".nexe", ".so", ".dylib", ".lnk")) or \
                    xl in ("icudtl.dat", "natives_blob.bin", "snapshot_blob.bin", "v8_context_snapshot.bin") or \
                    (xl.endswith(".exe") and os.path.getsize(px) > 3 * 1024 * 1024):
                berkas.add(x)        # exe kecil dibiarkan (tidak memakan tempat, beberapa pemutar mencarinya)
    elif pr.engine == "RENPY":
        lib = low.get("lib")
        if lib and os.path.isdir(os.path.join(akar, lib)):
            for x in os.listdir(os.path.join(akar, lib)):
                if os.path.isdir(os.path.join(akar, lib, x)) and _RENPY_LIB_PC.match(x):
                    folder.add(f"{lib}/{x}")       # program Python bawaan Windows/Linux/Mac; Android memakai miliknya sendiri
        for x in atas:
            if x.lower().endswith(".app") and os.path.isdir(os.path.join(akar, x)):
                folder.add(x)                      # paket aplikasi macOS
    for x in atas:
        if x.lower() == "__macosx" and os.path.isdir(os.path.join(akar, x)):
            folder.add(x)
    for r, ds, fs in os.walk(akar):
        ds[:] = [d for d in ds if not d.startswith("_")]
        for f in fs:
            if f.lower() in _SAMPAH_OS:
                berkas.add(os.path.relpath(os.path.join(r, f), akar).replace(os.sep, "/"))
    total = 0
    for b in berkas:
        try:
            total += os.path.getsize(os.path.join(akar, *b.split("/")))
        except OSError:
            pass
    for d in folder:
        for r, _, fs in os.walk(os.path.join(akar, *d.split("/"))):
            for f in fs:
                try:
                    total += os.path.getsize(os.path.join(r, f))
                except OSError:
                    pass
    return berkas, folder, total


def salin_aman(src, dst):
    """Salin lewat file sementara lalu ganti sekaligus: bila dihentikan di tengah, dst lama tetap utuh."""
    tmp = dst + ".oct_tmp"
    try:
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _zip_android(pr, tujuan, z):
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zo:
        for r, _, fs in os.walk(tujuan):
            for f in fs:
                if f.endswith(".oct_tmp"):
                    continue
                p = os.path.join(r, f)
                rel = os.path.relpath(p, tujuan)
                ek = os.path.splitext(f)[1].lower()
                zo.write(p, os.path.join(pr.nama, rel),
                         zipfile.ZIP_STORED if ek in EKS_PNG_K + EKS_AUDIO_K + EKS_VIDEO_K + tuple(EKS_ENKRIP_MV) else zipfile.ZIP_DEFLATED)


def _dibuang(rel, berkas, folder):
    return rel in berkas or any(rel == d or rel.startswith(d + "/") for d in folder)


def aksi_kompres(pr):
    """Menu: Kemas untuk Android (kompres media)."""
    print(f"\n== KOMPRES UNTUK ANDROID: {pr.nama} ==")
    if pr.engine in ("GODOT", "UNITY"):
        print("[Info] Godot/Unity: media ada di dalam .pck/aset Unity, jadi hanya file media lepas yang dikompres.")
    if pr.engine == "RENPY":
        print("[Info] Ren'Py: hanya file lepas di folder game; isi .rpa tidak dibongkar.")
    awal = {"ringan": "1", "sedang": "2", "kuat": "3"}.get(SET.get("tingkat_kompres"), "2")
    f_kom = os.path.join(pr.kerja, "kompres", "pakai_apk.json")
    pesan = " | 0 jangan kompres saat Kemas APK" if os.path.exists(f_kom) else ""
    t = tanya("Tingkat: 1 ringan (PNG saja, tanpa ubah tampilan) | 2 sedang (85%) | 3 kuat (75%)" + pesan, awal)
    if t == "0" and pesan:
        os.remove(f_kom)
        pr.kompres_apk = {}
        print("Kemas APK berikutnya memakai media asli.")
        return
    tingkat = {"1": "ringan", "2": "sedang", "3": "kuat"}.get(t, "sedang")
    apk = os.path.exists(os.path.join(pr.folder, APK_INFO))
    hasil = jalankan_kompres(pr, tingkat)
    if hasil is None or (not hasil and (apk or not any(file_khusus_pc(pr)[:2]))):
        return
    if apk:
        pr.kompres_apk = hasil
        simpan_json(os.path.join(pr.kerja, "kompres", "pakai_apk.json"), {"tingkat": tingkat, "hasil": hasil})
        print("Hasil kompres akan dipakai setiap Kemas APK (menu K). Hapus pilihan ini: menu 15 lalu 0.")
        if tanya("Kemas APK sekarang? (y/n)", "y").lower().startswith("y"):
            aksi_kemas_apk(pr)
        return
    m = tanya("Hasil: 1 salin ke _android/<game> (asli aman) | 2 timpa di folder game (TANPA cadangan media)", "1")
    buang_b, buang_d = set(), set()
    if m != "2":
        bb, bd, total = file_khusus_pc(pr)
        if bb or bd:
            contoh = sorted(bd)[:3] + sorted(bb)[:3]
            print(f"File khusus PC yang tidak dipakai di Android: {len(bb)} file + {len(bd)} folder ({fmt_ukuran(total)}),"
                  f" mis. {', '.join(contoh)}{' ...' if len(bb) + len(bd) > 6 else ''}")
            if tanya("Game hanya dimainkan di Android (JoiPlay/emulator atau APK)? Buang file itu dari salinan _android (y/n)",
                     "y").lower().startswith("y"):
                buang_b, buang_d = bb, bd
    if m == "2":
        if not tanya("Yakin menimpa file media asli? Tidak bisa dibatalkan. Ketik YA", "").strip().upper() == "YA":
            print("Dibatalkan.")
            return
        n = 0
        f_timpa = os.path.join(pr.kerja, "kompres", "ditimpa.json")
        timpa = baca_json(f_timpa) if os.path.exists(f_timpa) else {}
        try:
            for rel, p in hasil.items():
                dst = os.path.join(pr.folder, *rel.split("/"))
                salin_aman(p, dst)
                st = os.stat(dst)
                timpa[rel] = f"{st.st_size}:{int(st.st_mtime)}"
                n += 1
                if n % 25 == 0:
                    simpan_json(f_timpa, timpa)
        except KeyboardInterrupt:
            simpan_json(f_timpa, timpa)
            print(f"\nDihentikan: {n} dari {len(hasil)} file sudah ditimpa versi kecil, sisanya masih asli (tidak ada file rusak)."
                  " Jalankan lagi untuk menyelesaikan.")
            raise
        simpan_json(f_timpa, timpa)
        print(f"{len(hasil)} file media di folder game ditimpa versi kecil.")
        return
    tujuan = os.path.join(DIR_ANDROID, pr.nama)
    print(f"Menyalin game ke {tujuan} ...")
    n = hapus = 0
    for r, ds, fs in os.walk(pr.folder):
        ds[:] = [x for x in ds if not x.startswith("_")]
        for f in fs:
            p = os.path.join(r, f)
            rel = os.path.relpath(p, pr.folder).replace(os.sep, "/")
            dst = os.path.join(tujuan, *rel.split("/"))
            if f.endswith(".oct_tmp"):
                continue                         # sisa salinan yang terputus
            if _dibuang(rel, buang_b, buang_d):
                if os.path.exists(dst):          # sisa salinan lama
                    os.remove(dst)
                    hapus += 1
                continue
            src = hasil.get(rel, p)
            if os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src) and \
                    int(os.path.getmtime(dst)) >= int(os.path.getmtime(src)):
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            salin_aman(src, dst)
            n += 1
    for d in buang_d:
        shutil.rmtree(os.path.join(tujuan, *d.split("/")), ignore_errors=True)
    print(f"{n} file disalin/diperbarui (file yang sama dilewati)."
          + (f" File khusus PC tidak ikut: {len(buang_b)} file + {len(buang_d)} folder." if buang_b or buang_d else "")
          + (f" {hapus} sisa salinan lama dihapus." if hapus else ""))
    if tanya("Buat juga .zip? (y/n)", "n").lower().startswith("y"):
        z = tujuan + ".zip"
        zt = z + ".oct_tmp"
        try:
            _zip_android(pr, tujuan, zt)
            os.replace(zt, z)
        except BaseException:
            if os.path.exists(zt):
                os.remove(zt)
            raise
        print(f"Zip: {z} ({fmt_ukuran(os.path.getsize(z))})")
    print("Main di Android: salin folder itu ke HP lalu buka lewat JoiPlay (atau pemutar lain)"
          + (", pilih file index.html saat menambah game." if pr.engine in ("MV", "MZ", "TYRANO") and buang_b else "."))


# ==========================================================
# KAMUS v2 (translation memory)
#  - LOKAL  : dibangun ulang dari isi teks/ game ini (penilaian & suntinganmu tersimpan di sana), dipakai langsung.
#  - GLOBAL : _kerja/kamus_global.json, diisi saat INJECT (hanya baris yang benar-benar tersuntik aman),
#             mencatat kontribusi per game agar bisa ditarik kembali. Dipakai langsung hanya untuk kata sangat pendek;
#             selebihnya jadi pilihan/referensi untuk AI.
#  - Satu kalimat bisa punya beberapa ARTI (terjemahan berbeda + konteksnya); bila >= 2 arti, AI yang memilih.
#  - Pencocokan bertingkat: SETARA (beda kapital/lebar huruf/spasi/gaya titik-titik/kutip/tanda baca akhir, nada
#    ? ! tetap dibedakan) dan MIRIP (>= batas_mirip, hanya referensi AI).
#  - Penilaian per baris (kolom "kamus"): benar | netral | khusus | setara.
# ==========================================================
KAMUS_GLOBAL = os.path.join(KERJA, "kamus_global.json")          # tujuan Indonesia (nama lama dipertahankan)


def file_kamus_global():
    """Kamus global dipisah per bahasa tujuan supaya terjemahan Indonesia & Inggris tidak tercampur."""
    return os.path.join(KERJA, "kamus_global_en.json") if tujuan_en() else KAMUS_GLOBAL
BATAS_GLOBAL = 40        # panjang terlihat maksimum teks yang dibagi antar game (satu baris)
MAKS_ARTI = 4
RE_BINER = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f�]")
NILAI_KAMUS = ("benar", "netral", "khusus", "setara")
SUMBER_KAMUS = ("kamus_lokal", "kamus_global", "kembar")
TANDA_AKHIR = ".。…‥・~〜～!！?？,、♪"
_TUTUP = "」』）)\"”’'】〉》"
_RE_EKOR = re.compile(r"^(.*?)([" + re.escape(TANDA_AKHIR) + r"\s]*)([" + re.escape(_TUTUP) + r"\s]*)$", re.S)


def bukan_teks(s):
    """True bila string sebenarnya data biner (mis. Table RPG Maker), bukan kalimat."""
    return bool(RE_BINER.search(s))


def _kunci_teks(s):
    return s.strip()


_KODE_SEMUA = None


def _pola_semua():
    """Pola kode gabungan semua engine (kunci kamus sama untuk semua game)."""
    global _KODE_SEMUA
    if _KODE_SEMUA is None:
        _KODE_SEMUA = re.compile("|".join(f"(?:{p.pattern})" for p in (KODE_RPGM, KODE_TYRANO, KODE_RENPY)))
    return _KODE_SEMUA


def _potong_kode(s):
    """-> [(adalah_kode, teks)]"""
    out, i = [], 0
    for m in _pola_semua().finditer(s):
        if m.start() > i:
            out.append((False, s[i:m.start()]))
        if m.group(0):
            out.append((True, m.group(0)))
        i = m.end()
    if i < len(s):
        out.append((False, s[i:]))
    return out


def _seragam(t):
    """Teks (tanpa kode) -> bentuk seragam: lebar huruf, kapital, spasi, gaya titik-titik, kutip disamakan."""
    t = unicodedata.normalize("NFKC", t)
    t = t.replace("’", "'").replace("‘", "'").replace("。", ".").replace("、", ",").replace("〜", "~")
    t = re.sub(r"・{2,}|\.{2,}|‥+", "…", t)
    t = re.sub(r"…+", "…", t)
    t = re.sub(r"[「」『』“”\"〈〉《》【】()]", "", t)
    t = re.sub(r"[!?]{2,}", lambda m: "".join(sorted(set(m.group(0)))), t)
    t = re.sub(r"~+", "~", t)
    return re.sub(r"\s+", "", t).lower()


def _nada(tanda):
    t = unicodedata.normalize("NFKC", tanda)
    return ("!" if "!" in t else "") + ("?" if "?" in t else "")


def kunci_setara(s):
    """Kunci tingkat 1 (setara). Angka & kode game tetap harus sama; nada akhir (? !) ikut kunci."""
    bagian = _potong_kode((s or "").strip())
    ekor_kode = []
    while bagian and bagian[-1][0]:
        ekor_kode.insert(0, bagian.pop())
    nada = ""
    if bagian and not bagian[-1][0]:
        m = _RE_EKOR.match(bagian[-1][1])
        nada = _nada(m.group(2))
        bagian[-1] = (False, m.group(1))
    badan = "".join(("\x01" + x + "\x01") if k else _seragam(x) for k, x in bagian + ekor_kode)
    return nada + "\x02" + badan


def _badan_mirip(kunci):
    """Bentuk pembanding tingkat 2: tanpa kode dan tanpa tanda baca (hanya huruf & angka)."""
    return re.sub(r"[\W_]", "", re.sub(r"\x01[^\x01]*\x01", "", kunci.split("\x02", 1)[-1]))


def _pisah_ekor(s):
    """-> (inti, tanda_akhir, sisa) ; sisa = kutip penutup + kode di ujung (mis. [p], \\| )."""
    bagian = _potong_kode(s)
    sisa = ""
    while bagian and (bagian[-1][0] or not bagian[-1][1].strip()):
        sisa = bagian.pop()[1] + sisa
    if not bagian:
        return "", "", sisa
    m = _RE_EKOR.match(bagian[-1][1])
    inti = "".join(x for _, x in bagian[:-1]) + m.group(1)
    return inti, m.group(2), m.group(3) + sisa


def _tanda_latin(t):
    t = unicodedata.normalize("NFKC", t)
    t = t.replace("。", ".").replace("、", ",").replace("〜", "~").replace("・", ".")
    t = re.sub(r"\s+", "", t)
    t = re.sub(r"\.{2,}", "...", t)
    t = re.sub(r"!{2,}", "!", t)
    t = re.sub(r"\?{2,}", "?", t)
    return t


def sesuaikan_akhir(tl, asli_baru, asli_sumber):
    """Tanda baca akhir terjemahan disesuaikan dengan kalimat asli yang baru. -> (teks, berubah)"""
    tb, ts = _tanda_latin(_pisah_ekor(asli_baru)[1]), _tanda_latin(_pisah_ekor(asli_sumber)[1])
    if tb == ts:
        return tl, False
    inti, tanda, sisa = _pisah_ekor(tl)
    if not inti.strip():
        return tl, False
    if _nada(tanda) != _nada(tb):                 # nada berbeda: jangan diubah (seharusnya tidak terjadi; kunci memuat nada)
        return tl, False
    baru = inti.rstrip() + tb + sisa
    return baru, baru != tl


def sangat_pendek(s):
    """Kata/seruan sangat pendek (はい, いいえ, うん, Yes, No): boleh dipakai langsung dari kamus global."""
    v = _pola_semua().sub("", s or "")
    if JP.search(v):
        return 0 < len(re.sub(r"[\W_]", "", v)) <= 4
    kata = re.findall(r"[A-Za-zÀ-ɏ']+", v)
    return len(kata) == 1 and len(kata[0]) <= 12 and not re.search(r"\d", v)


def _vis_len(s):
    return len(re.sub(r"\s+", "", _pola_semua().sub("", s or "")))


def boleh_global(e):
    o = e["original"].strip()
    return "\n" not in o and _vis_len(o) <= BATAS_GLOBAL


def _layak_kamus(e, pola):
    """Entri yang boleh menyumbang ke kamus."""
    o, tl = e["original"].strip(), (e.get("translation") or "").strip()
    if not o or not tl or bukan_teks(o) or bukan_teks(tl):
        return False
    if e.get("lain") or e.get("dilewati") or (e.get("dirujuk") and e.get("boleh") is not True):
        return False
    if e.get("kind") in KIND_TINJAU_AI:
        return False
    if tl == o:
        return e.get("kamus") == "setara"
    return tag_sama(e["original"], e["translation"], pola)


def _konteks_entri(entries, i):
    e = entries[i]
    seb = ""
    for j in range(i - 1, max(-1, i - 4), -1):
        x = entries[j]
        if x.get("file") != e.get("file"):
            break
        if x.get("kind") == "dialog" and x["original"].strip():
            seb = re.sub(r"\s+", " ", _pola_semua().sub("", x["original"])).strip()[:60]
            break
    k = {"jenis": e.get("kind", "")}
    if seb:
        k["seb"] = seb
    if e.get("pembicara"):
        k["pem"] = e["pembicara"]
    return k


def _sumbangan(entries, pola, hanya_global=False):
    """Kumpulkan sumbangan kamus dari entri. -> {kunci: {"contoh", "arti": {kunci_tl: info}, "tdk": {}, "ganti": {}}}"""
    out = {}
    for i, e in enumerate(entries):
        if not _layak_kamus(e, pola):
            continue
        nilai = e.get("kamus")
        if hanya_global and (nilai == "khusus" or not boleh_global(e)):
            if nilai in ("khusus", "netral", "benar") and e.get("tl_ai") and boleh_global(e):
                k = kunci_setara(e["original"])
                slot = out.setdefault(k, {"contoh": e["original"].strip(), "arti": {}, "tdk": Counter(), "ganti": {}})
                slot["tdk"][kunci_setara(e["tl_ai"])] += 1
            continue
        k = kunci_setara(e["original"])
        slot = out.setdefault(k, {"contoh": e["original"].strip(), "arti": {}, "tdk": Counter(), "ganti": {}})
        tl = e["translation"].strip()
        kt = kunci_setara(tl)
        a = slot["arti"].get(kt)
        if a is None:
            a = slot["arti"][kt] = {"t": tl, "asli": e["original"].strip(), "konteks": _konteks_entri(entries, i),
                                    "n": 0, "benar": 0, "manual": 0, "setara": 0, "khusus": 0, "pem": set()}
        a["n"] += 1
        if e.get("pembicara"):
            a["pem"].add(e["pembicara"])
        if nilai == "benar":
            a["benar"] += 1
        elif nilai == "setara":
            a["setara"] += 1
        elif nilai == "khusus":
            a["khusus"] += 1
            a["konteks"] = _konteks_entri(entries, i)
        if nilai == "netral" or e.get("sumber") == "manual":
            a["manual"] += 1
        sumber_ai = e.get("tl_ai")
        if sumber_ai and nilai in ("khusus", "netral", "benar") and kunci_setara(sumber_ai) != kt:
            ks = kunci_setara(sumber_ai)
            if nilai == "netral":
                slot["ganti"][ks] = tl              # versi lama digantikan suntinganmu (arti sama)
            else:
                slot["tdk"][ks] += 1                # pilihan sebelumnya tidak cocok di konteks ini
    return out


def _status_lokal(a):
    if a["setara"]:
        return "setara"
    if a["benar"]:
        return "terkonfirmasi"
    if a["manual"]:
        return "manual"
    return "otomatis"


def _muat_global():
    d = {"versi": 2, "isi": {}}
    if not os.path.exists(file_kamus_global()):
        return d
    try:
        lama = baca_json(file_kamus_global())
    except Exception as ex:
        print(f"[Peringatan] kamus_global.json rusak ({ex}); kamus global kosong dipakai.")
        return d
    if lama.get("versi") == 2:
        lama.setdefault("isi", {})
        return lama
    # migrasi kamus v1: manual -> arti manual; otomatis -> arti "lama" (hanya referensi sampai dikonfirmasi lewat inject)
    n = 0
    for bagian in ("manual", "otomatis"):
        for asli, tl in (lama.get(bagian) or {}).items():
            if not isinstance(tl, str) or not tl.strip() or "\x00" in asli:
                continue
            k = kunci_setara(asli)
            slot = d["isi"].setdefault(k, {"contoh": asli.strip(), "arti": []})
            kt = kunci_setara(tl)
            if any(kunci_setara(a["t"]) == kt for a in slot["arti"]) or len(slot["arti"]) >= MAKS_ARTI:
                continue
            slot["arti"].append({"t": tl.strip(), "konteks": {}, "sumber": {"(lama)": {"n": 1, "manual": int(bagian == "manual")}},
                                 "lama": bagian == "otomatis"})
            n += 1
    if n:
        print(f"[Kamus] kamus_global.json versi lama diubah ke format baru ({n} isi; hasil AI lama hanya jadi referensi).")
    try:
        shutil.copy2(file_kamus_global(), file_kamus_global() + ".v1.bak")
        simpan_json(file_kamus_global(), d)
    except OSError:
        pass
    return d


def _info_global(a):
    games = [g for g in a.get("sumber", {}) if g != "(lama)"]
    konfirm = [g for g, s in a.get("sumber", {}).items() if s.get("benar") or s.get("manual") or s.get("setara")]
    st = ("setara" if any(s.get("setara") for s in a.get("sumber", {}).values())
          else "manual" if konfirm else "lama" if a.get("lama") and not games else "otomatis")
    aktif = not (a.get("diganti") and len([g for g in konfirm if g != "(lama)"]) < 2)
    return {"games": games, "konfirm": konfirm, "status": st, "aktif": aktif, "tdk": sum((a.get("tdk") or {}).values())}


def sinkron_global(pr, entries, pola, tampil=True):
    """Kontribusi game ini di kamus global = persis entri yang diberikan (hasil inject yang aktif & aman).
    Dipanggil saat Inject, Pulihkan, dan menu Kamus. -> (jumlah arti dari game ini)"""
    if not SET.get("kamus_global", True) or not SET.get("pakai_kamus", True):
        return 0
    g = _muat_global()
    nama = pr.nama
    for k in list(g["isi"]):                                   # tarik kontribusi lama game ini
        slot = g["isi"][k]
        for a in slot["arti"]:
            a.get("sumber", {}).pop(nama, None)
            (a.get("tdk") or {}).pop(nama, None)
            (a.get("diganti") or {}).pop(nama, None)
            for f in ("tdk", "diganti"):
                if f in a and not a[f]:
                    del a[f]
        slot["arti"] = [a for a in slot["arti"] if a.get("sumber")]
        if not slot["arti"]:
            del g["isi"][k]
    jml = 0
    tolak = g.get("tolak") or {}                               # arti yang kamu hapus/ganti lewat editor kamus global
    for k, s in _sumbangan(entries, pola, hanya_global=True).items():
        ditolak = set(tolak.get(k) or ())
        if ditolak and all(kt in ditolak for kt in s["arti"]) and k not in g["isi"]:
            continue
        slot = g["isi"].setdefault(k, {"contoh": s["contoh"], "arti": []})
        idx = {kunci_setara(a["t"]): a for a in slot["arti"]}
        for kt, a in s["arti"].items():
            if kt in ditolak:
                continue
            x = idx.get(kt)
            if x is None:
                x = {"t": a["t"], "konteks": dict(a["konteks"], game=nama), "sumber": {}}
                slot["arti"].append(x)
                idx[kt] = x
            x.pop("lama", None)
            x["sumber"][nama] = {k2: a[k2] for k2 in ("n", "benar", "manual", "setara") if a[k2]}
            jml += 1
        for kt, n in s["tdk"].items():
            if kt in idx:
                idx[kt].setdefault("tdk", {})[nama] = n
        for kt, baru in s["ganti"].items():
            if kt in idx:
                idx[kt].setdefault("diganti", {})[nama] = baru
        if len(slot["arti"]) > MAKS_ARTI:                     # simpan yang paling terbukti
            slot["arti"].sort(key=lambda a: (-len(_info_global(a)["konfirm"]), -len(a.get("sumber", {})),
                                             -sum(v.get("n", 0) for v in a.get("sumber", {}).values())))
            slot["arti"] = slot["arti"][:MAKS_ARTI]
        if not slot["arti"]:
            del g["isi"][k]
    simpan_json(file_kamus_global(), g)
    if tampil:
        print(f"[Kamus global] {jml} arti dari game ini tercatat (kontribusi sebelumnya diganti).")
    return jml


# ---- editor kamus global (aplikasi: Alat > Kamus global) ----
_LABEL_STATUS_G = {"manual": "dikonfirmasi", "setara": "sama dengan asli", "otomatis": "hasil AI", "lama": "referensi lama"}


def kamus_global_daftar(cari="", batas=200):
    """Isi kamus global untuk ditampilkan/disunting. cari = potongan teks asli atau terjemahan."""
    g = _muat_global()
    q = (cari or "").strip().lower()
    out = []
    for k, slot in g["isi"].items():
        asli = slot.get("contoh") or k
        arti = slot.get("arti") or []
        if q and q not in asli.lower() and not any(q in a.get("t", "").lower() for a in arti):
            continue
        item = []
        for a in arti:
            inf = _info_global(a)
            item.append({"t": a.get("t", ""), "status": inf["status"], "label": _LABEL_STATUS_G.get(inf["status"], inf["status"]),
                         "aktif": inf["aktif"], "games": [x for x in inf["games"] if not x.startswith("(")],
                         "kamu": "(manual)" in (a.get("sumber") or {})})
        out.append({"k": k, "asli": asli, "arti": item})
    out.sort(key=lambda x: x["asli"].lower())
    return {"total": len(g["isi"]), "cocok": len(out), "item": out[:max(1, int(batas))],
            "aktif": bool(SET.get("kamus_global", True) and SET.get("pakai_kamus", True)), "berkas": file_kamus_global()}


def kamus_global_simpan(k, daftar_t, asli=None):
    """Ganti daftar arti satu isi kamus global dengan daftar_t (urutan = prioritas). Arti yang tetap ada dipertahankan
    (riwayatnya tidak hilang); arti baru/diubah dicatat sebagai suntinganmu; arti yang dibuang tidak dimasukkan lagi
    saat Inject berikutnya. daftar kosong = hapus isi ini. k kosong + asli = tambah isi baru. -> jumlah arti tersimpan."""
    g = _muat_global()
    if not k:
        asli = (asli or "").strip()
        if not asli:
            raise ValueError("Teks asli belum diisi.")
        k = kunci_setara(asli)
    slot = g["isi"].get(k) or {"contoh": (asli or "").strip() or k, "arti": []}
    lama = {kunci_setara(a["t"]): a for a in slot.get("arti") or []}
    tolak = g.setdefault("tolak", {})
    baru, sudah = [], set()
    for t in daftar_t or []:
        t = str(t).strip()
        if not t:
            continue
        kt = kunci_setara(t)
        if kt in sudah:
            continue
        sudah.add(kt)
        a = lama.get(kt)
        if a is None:
            a = {"t": t, "konteks": {}, "sumber": {}}
        if a["t"] != t or kt not in lama:
            a["t"] = t
            a.pop("lama", None)
            a.pop("diganti", None)
            a.setdefault("sumber", {})["(manual)"] = {"n": 1, "manual": 1}
        baru.append(a)
    if len(baru) > MAKS_ARTI:
        raise ValueError(f"Paling banyak {MAKS_ARTI} terjemahan untuk satu teks.")
    buang = [kt for kt in lama if kt not in sudah]
    if buang:
        tolak[k] = sorted(set(tolak.get(k) or []) | set(buang))
    if k in tolak:
        tolak[k] = [x for x in tolak[k] if x not in sudah]
        if not tolak[k]:
            del tolak[k]
    if not tolak:
        g.pop("tolak", None)
    if baru:
        slot["arti"] = baru
        g["isi"][k] = slot
    else:
        g["isi"].pop(k, None)
    simpan_json(file_kamus_global(), g)
    return len(baru)


def entri_aktif_aman(pr, data, pola, aktif=False):
    """Entri pada bagian aktif yang terjemahannya layak dianggap tersuntik (dipakai saat menyinkronkan kamus global)."""
    if aktif is False:
        aktif = baca_status_inject(pr).get("aktif")
    if aktif == []:
        return []
    if pr.engine in ("MV", "MZ", "RGSS"):
        cek_kembar_db(data["entries"])
    peta = data.get("nama_peta") or {}
    return [e for e in data["entries"]
            if (aktif is None or bagian_untuk(e, pr.engine, peta)[0] in aktif) and _layak_kamus(e, pola)
            and e.get("id", "") not in KEMBAR_DB]


class Indeks2:
    """Indeks pecahan 2 huruf untuk mencari kalimat MIRIP dengan cepat."""

    def __init__(self):
        self.peta = {}
        self.data = []

    def tambah(self, badan, nilai):
        if len(badan) < 2:
            return
        n = len(self.data)
        self.data.append((badan, nilai))
        for bg in {badan[i:i + 2] for i in range(len(badan) - 1)}:
            self.peta.setdefault(bg, []).append(n)

    def cari(self, badan, batas, maks=3, kecuali=None):
        if len(badan) < 2 or not self.data:
            return []
        hit = Counter()
        bgs = {badan[i:i + 2] for i in range(len(badan) - 1)}
        for bg in bgs:
            lst = self.peta.get(bg)
            if lst and len(lst) < 5000:
                hit.update(lst)
        L = len(badan)
        hasil = []
        import difflib
        for n, c in hit.most_common(40):
            b, nilai = self.data[n]
            if nilai[0] == kecuali or not (0.7 * L <= len(b) <= 1.3 * L) or c < 0.4 * len(bgs):
                continue
            r = difflib.SequenceMatcher(None, badan, b).ratio()
            if r >= batas:
                hasil.append((r, nilai))
        hasil.sort(key=lambda x: -x[0])
        return hasil[:maks]


class Kamus:
    """Kamus lokal (dari teks/ game ini) + global. cari() -> ("langsung", tl, sumber) | ("pilihan", [opsi]) | None."""

    def __init__(self, pr, pola, entries=None):
        self.pr, self.pola = pr, pola
        self.dipakai = 0
        if entries is None:
            entries = self._entri_utama()
        self.lokal = _sumbangan(entries, pola)
        self.glob = _muat_global() if SET.get("kamus_global", True) else {"versi": 2, "isi": {}}
        self._mirip = None

    def _entri_utama(self):
        pr = self.pr
        if getattr(pr, "_proxy", False):
            import copy
            p2 = copy.copy(pr)
            p2._proxy = False
            p2._cache_teks = {}
            d = muat_teks(p2) if ada_teks(p2) else None
        else:
            d = muat_teks(pr) if ada_teks(pr) else None
        return d["entries"] if d else []

    @staticmethod
    def layak(e):
        return bool(e["original"].strip()) and not bukan_teks(e["original"])

    # ---- arti aktif ----
    def _arti_lokal(self, k):
        s = self.lokal.get(k)
        if not s:
            return []
        out = []
        for kt, a in s["arti"].items():
            if kt in s["ganti"] and not a["benar"]:
                continue                                  # sudah digantikan suntingan (Netral)
            out.append(dict(a, status=_status_lokal(a), tdk=s["tdk"].get(kt, 0),
                            khusus_saja=a["khusus"] == a["n"], asal="game ini"))
        out.sort(key=lambda a: ({"setara": 0, "terkonfirmasi": 0, "manual": 1, "otomatis": 2}[a["status"]], -a["n"]))
        return out

    def _arti_global(self, k):
        s = self.glob["isi"].get(k)
        if not s:
            return []
        out = []
        for a in s["arti"]:
            inf = _info_global(a)
            if not inf["aktif"] or (self.pr.nama in a.get("sumber", {}) and len(a["sumber"]) == 1):
                continue                                  # arti dari game ini sendiri sudah ada di kamus lokal
            out.append(dict(t=a["t"], asli=s["contoh"], konteks=a.get("konteks", {}), status=inf["status"],
                            games=inf["games"], tdk=inf["tdk"], asal="game lain"))
        out.sort(key=lambda a: ({"setara": 0, "manual": 0, "otomatis": 1, "lama": 2}[a["status"]], -len(a["games"])))
        return out

    def cari(self, e):
        """Keputusan kamus untuk satu entri yang belum diterjemahkan."""
        if not self.layak(e):
            return None
        k = kunci_setara(e["original"])
        lok = self._arti_lokal(k)
        glo = self._arti_global(k) if boleh_global(e) else []
        pem = (e.get("pembicara") or "").strip()
        if len(lok) == 1 and not glo_beda(lok, glo):
            a = lok[0]
            beda_pem = pem and a["pem"] and pem not in a["pem"] and _vis_len(e["original"]) > 6
            if not a["khusus_saja"] and a["tdk"] < 2 and not beda_pem and tag_sama(e["original"], a["t"] if a["status"] != "setara" else e["original"], self.pola):
                tl = e["original"] if a["status"] == "setara" else a["t"]
                tl, ubah = sesuaikan_akhir(tl, e["original"], a["asli"]) if a["status"] != "setara" else (tl, False)
                return ("langsung", tl, "kamus_lokal", ubah)
        if not lok and len(glo) == 1:
            a = glo[0]
            if (sangat_pendek(e["original"]) and a["status"] != "lama" and a["tdk"] < 2
                    and (a["status"] in ("manual", "setara") or len(a["games"]) >= 2)):
                tl = e["original"] if a["status"] == "setara" else a["t"]
                if a["status"] == "setara" or tag_sama(e["original"], tl, self.pola):
                    tl, ubah = sesuaikan_akhir(tl, e["original"], a["asli"]) if a["status"] != "setara" else (tl, False)
                    return ("langsung", tl, "kamus_global", ubah)
        opsi = (lok + [g for g in glo if kunci_setara(g["t"]) not in {kunci_setara(x["t"]) for x in lok}])[:MAKS_ARTI]
        return ("pilihan", opsi) if opsi else None

    # ---- kalimat mirip (tingkat 2) ----
    def _indeks(self):
        if self._mirip is None:
            ix = Indeks2()
            for k, s in self.lokal.items():
                a = self._arti_lokal(k)
                if a:
                    ix.tambah(_badan_mirip(k), (k, a[0]["asli"], a[0]["t"], "game ini"))
            for k, s in self.glob["isi"].items():
                if k in self.lokal:
                    continue
                a = self._arti_global(k)
                if a:
                    ix.tambah(_badan_mirip(k), (k, s["contoh"], a[0]["t"], "game lain"))
            self._mirip = ix
        return self._mirip

    def mirip(self, e, maks=2):
        try:
            batas = float(SET.get("batas_mirip", 0.85))
        except (TypeError, ValueError):
            batas = 0.85
        k = kunci_setara(e["original"])
        return [(r, v) for r, v in self._indeks().cari(_badan_mirip(k), batas, maks, kecuali=k)]

    def ringkas(self):
        n_lok = sum(len(s["arti"]) for s in self.lokal.values())
        multi = sum(1 for k in self.lokal if len(self._arti_lokal(k)) >= 2)
        g = self.glob["isi"]
        n_g = sum(len(s["arti"]) for s in g.values())
        dari_sini = sum(1 for s in g.values() for a in s["arti"] if self.pr.nama in a.get("sumber", {}))
        lama = sum(1 for s in g.values() for a in s["arti"] if a.get("lama"))
        return (f"lokal: {len(self.lokal)} kalimat, {n_lok} arti ({multi} kalimat ber-arti ganda)\n"
                f"global: {len(g)} kalimat, {n_g} arti ({dari_sini} dari game ini, {lama} hasil lama = referensi)")


def glo_beda(lok, glo):
    """Global punya arti lain (terkonfirmasi) di luar arti lokal -> biar AI yang memilih."""
    kl = {kunci_setara(a["t"]) for a in lok}
    return any(kunci_setara(g["t"]) not in kl and g["status"] in ("manual", "setara") for g in glo)


def teks_opsi(opsi, pola):
    """Baris pilihan arti untuk prompt."""
    baris = []
    ket_status = {"terkonfirmasi": "dikonfirmasi pengguna", "manual": "disunting pengguna", "setara": "sengaja sama dengan asli",
                  "otomatis": "hasil AI", "lama": "hasil AI lama"}
    for h, a in zip("ABCD", opsi):
        k = a.get("konteks") or {}
        ket = [ket_status.get(a["status"], a["status"])]
        if a.get("khusus_saja"):
            ket.append("khusus konteks ini")
        if a["asal"] == "game lain":
            ket.append(f"game lain ({len(a.get('games') or [])})")
        if k.get("seb"):
            ket.append(f"konteks: \"{k['seb']}\"" + (f" — {k['pem']}" if k.get("pem") else ""))
        elif k.get("pem"):
            ket.append(f"pembicara: {k['pem']}")
        t = re.sub(r"\s+", " ", pola.sub("", a["t"])).strip()[:140]
        baris.append(f"  {h}) {t}    [{' · '.join(ket)}]")
    return baris


def impor_kamus_tl():
    """kamus.json buatan TL_text.py -> kamus global (sebagai hasil lama: referensi)."""
    path = tanya("Lokasi kamus.json dari TL_text.py (mis. /storage/emulated/0/Translator/_kerja/NamaGame/kamus.json)").strip().strip("'\"")
    if not os.path.exists(path):
        print("Berkas tidak ditemukan.")
        return
    try:
        sumber = baca_json(path)
    except Exception as ex:
        print(f"Berkas tidak bisa dibaca: {ex}")
        return
    g = _muat_global()
    masuk = panjang = lewat = 0
    for kunci, tl in sumber.items():
        if not isinstance(tl, str) or not tl.strip():
            lewat += 1
            continue
        bagian = kunci.split("\x00")
        m, kode = bagian[0], bagian[1:]

        def pulih(t):
            return re.sub(r"\{(\d+)\}", lambda x: kode[int(x.group(1)) - 1] if 0 < int(x.group(1)) <= len(kode) else x.group(0), t)
        asli, hasil = pulih(m).strip(), pulih(tl).strip()
        if not asli or bukan_teks(asli) or bukan_teks(hasil) or asli == hasil:
            lewat += 1
        elif _vis_len(asli) > BATAS_GLOBAL or "\n" in asli:
            panjang += 1
        else:
            k = kunci_setara(asli)
            slot = g["isi"].setdefault(k, {"contoh": asli, "arti": []})
            if all(kunci_setara(a["t"]) != kunci_setara(hasil) for a in slot["arti"]) and len(slot["arti"]) < MAKS_ARTI:
                slot["arti"].append({"t": hasil, "konteks": {}, "sumber": {"(impor)": {"n": 1}}, "lama": True})
                masuk += 1
    simpan_json(file_kamus_global(), g)
    print(f"{masuk} pasangan masuk kamus global (sebagai referensi AI). Dilewati: {panjang} terlalu panjang, {lewat} tidak layak/kosong.")


def aksi_kamus(pr):
    pola = pola_engine(pr)
    while True:
        k = Kamus(pr, pola)
        print()
        UI.menu("Kamus", [(None, [
            ("1", "Kirim hasil game ini ke kamus global sekarang (bagian aktif, tanpa inject)"),
            ("2", "Hapus kontribusi game ini dari kamus global", "bahaya"),
            ("3", "Impor kamus.json dari TL_text.py ke kamus GLOBAL"),
            ("0", "Kembali")])],
            status=k.ringkas().splitlines() + ["Kamus lokal dibangun dari folder teks/ (penilaian & suntinganmu); global terisi saat Inject."])
        p = tanya("Pilih", "0")
        if p == "0":
            return
        if p == "1" and ada_teks(pr):
            d = muat_teks(pr)
            st = baca_status_inject(pr).get("aktif")
            sinkron_global(pr, entri_aktif_aman(pr, d, pola, None if st == [] else st), pola)
        elif p == "2":
            if tanya("Tarik semua kontribusi game ini dari kamus global? (y/n)", "n").lower().startswith("y"):
                sinkron_global(pr, [], pola, tampil=False)
                print("Kontribusi game ini dihapus dari kamus global.")
        elif p == "3":
            impor_kamus_tl()


# ==========================================================
# ISTILAH (glosarium wajib) + PEMERIKSAAN MUTU
# ==========================================================
PUNK_AKHIR = "。！？!?.」』）)…♪"
LABEL_MUTU = {
    "jepang": "masih ada aksara Jepang di terjemahan",
    "pendek": "terjemahan terlalu pendek dibanding asli (mungkin terpotong / ada yang hilang)",
    "panjang": "terjemahan terlalu panjang dibanding asli (mungkin kotak dialog tak muat)",
    "terpotong": "akhir kalimat mungkin terpotong",
    "sama": "masih sama dengan asli (belum diterjemahkan; menu 2 akan mengulanginya)",
    "inggris": "terjemahan bukan dalam bahasa tujuan (mis. masih Inggris padahal tujuannya Indonesia)",
    "sisa_ai": "ada sisa format/komentar AI (<br>/<BR>, nomor 'ID|', 'Berikut terjemahan', {n})",
}
ISTILAH = []


def file_istilah(pr):
    return os.path.join(pr.kerja, "istilah.txt")


KEPALA_ISTILAH = ("# ISTILAH WAJIB. Satu baris: asli = terjemahan\n"
                  "# Hanya istilah yang muncul di batch yang dikirim ke AI (hemat token), dan dicek ulang setelah terjemah.\n"
                  "# Baris yang terjemahannya masih kosong diabaikan. Hapus baris yang tidak perlu.\n")


def istilah_daftar(pr):
    """Semua baris istilah.txt (termasuk yang terjemahannya masih kosong) -> [{"asli", "tl", "auto"}].
    auto=True: baris di blok otomatis hasil analisis cerita (nama tokoh)."""
    f = file_istilah(pr)
    out, auto = [], False
    if not os.path.exists(f):
        return out
    for b in _baca(f, encoding="utf-8-sig").splitlines():
        s = b.strip()
        if s == _AWAL.strip():
            auto = True
            continue
        if s == _AKHIR.strip():
            auto = False
            continue
        if not s or s.startswith("#") or "=" not in s:
            continue
        a, t = s.split("=", 1)
        if a.strip():
            out.append({"asli": a.strip(), "tl": t.strip(), "auto": auto})
    return out


def istilah_tulis(pr, items):
    """Tulis ulang istilah.txt dari daftar [{"asli", "tl", "auto"}]. Komentar di luar blok otomatis dipertahankan."""
    f = file_istilah(pr)
    lama = _baca(f, encoding="utf-8-sig") if os.path.exists(f) else ""
    lama = re.sub(re.escape(_AWAL) + r".*?" + re.escape(_AKHIR) + r"\n?", "", lama, flags=re.S)
    kepala = [b for b in lama.splitlines() if b.strip().startswith("#")] or KEPALA_ISTILAH.rstrip("\n").split("\n")
    manual, auto, ada = [], [], set()
    for it in items:
        a = re.sub(r"\s+", " ", str(it.get("asli", ""))).strip()
        t = re.sub(r"\s+", " ", str(it.get("tl", ""))).strip()
        if not a or "=" in a or a.lower() in ada:
            continue
        ada.add(a.lower())
        (auto if it.get("auto") else manual).append(f"{a} = {t}")
    teks = "\n".join(kepala) + "\n\n" + "".join(x + "\n" for x in manual)
    if auto:
        teks += "\n" + _AWAL + "\n" + "\n".join(auto) + "\n" + _AKHIR + "\n"
    tmp = f + ".sementara"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(teks)
    os.replace(tmp, f)
    return len(manual) + len(auto)


def _nama_mirip(a, b):
    """Nama game yang kemungkinan satu seri: awalan sama (>= 5 huruf) atau sangat mirip."""
    import difflib
    a, b = re.sub(r"[\W_]+", "", a.lower()), re.sub(r"[\W_]+", "", b.lower())
    if not a or not b:
        return False
    n = len(os.path.commonprefix([a, b]))
    return n >= min(5, len(a), len(b)) or difflib.SequenceMatcher(None, a, b).ratio() >= 0.7


def istilah_game_lain(pr):
    """Game lain yang punya daftar istilah (untuk dipakai bersama satu seri). Yang namanya mirip didahulukan."""
    out = []
    if not os.path.isdir(KERJA):
        return out
    for d in sorted(os.listdir(KERJA)):
        f = os.path.join(KERJA, d, "istilah.txt")
        if os.path.realpath(os.path.join(KERJA, d)) == os.path.realpath(pr.kerja) or not os.path.isfile(f):
            continue
        q = Proyek.__new__(Proyek)
        q.kerja = os.path.join(KERJA, d)
        it = [x for x in istilah_daftar(q) if x["tl"]]
        if it:
            out.append({"nama": d, "jumlah": len(it), "mirip": _nama_mirip(d, pr.nama)})
    out.sort(key=lambda x: (not x["mirip"], -x["jumlah"]))
    return out


def istilah_ambil(pr, nama_lain):
    """Tambahkan istilah yang sudah terisi dari game lain; istilah yang sudah ada di game ini tidak ditimpa. -> jumlah"""
    if os.sep in nama_lain or "/" in nama_lain or nama_lain.startswith("."):
        raise ValueError("Nama game tidak sah.")
    q = Proyek.__new__(Proyek)
    q.kerja = os.path.join(KERJA, nama_lain)
    if not os.path.isfile(file_istilah(q)):
        raise ValueError("Daftar istilah game itu tidak ditemukan.")
    sekarang = istilah_daftar(pr)
    ada = {x["asli"].lower() for x in sekarang}
    baru = [{"asli": x["asli"], "tl": x["tl"], "auto": False} for x in istilah_daftar(q)
            if x["tl"] and x["asli"].lower() not in ada]
    # baris yang di game ini masih kosong ikut diisi dari game lain
    isi = {x["asli"].lower(): x["tl"] for x in istilah_daftar(q) if x["tl"]}
    n_isi = 0
    for x in sekarang:
        if not x["tl"] and isi.get(x["asli"].lower()):
            x["tl"] = isi[x["asli"].lower()]
            n_isi += 1
    if baru or n_isi:
        istilah_tulis(pr, sekarang + baru)
    return len(baru) + n_isi


JUDUL_MUTU = {   # judul singkat & penjelasan untuk orang awam (ruang Cek mutu di aplikasi)
    "kode": ("Kode game berbeda", "Baris ini DILEWATI saat dimasukkan ke game (teks asli tetap dipakai). "
             "Samakan kode seperti \\C[2], \\N[1], [r] atau {nama} dengan teks asli."),
    "istilah": ("Istilah wajib tidak dipakai", "Terjemahan memakai kata lain untuk nama/istilah yang sudah kamu tetapkan."),
    "jepang": ("Masih ada huruf Jepang", "Sebagian kalimat belum diterjemahkan."),
    "sama": ("Belum diterjemahkan", "Terjemahan masih sama persis dengan teks asli."),
    "inggris": ("Salah bahasa", "AI menjawab bukan dalam bahasa tujuan (Pengaturan › Bahasa tujuan)."),
    "pendek": ("Terlalu pendek", "Mungkin ada bagian kalimat yang hilang."),
    "terpotong": ("Akhir kalimat terpotong", "Kalimat asli selesai dengan tanda baca, terjemahannya berhenti di tengah."),
    "sisa_ai": ("Sisa format AI", "Ada tulisan tambahan dari AI seperti <br>, nomor 'ID|' atau 'Berikut terjemahan'."),
    "panjang": ("Terlalu panjang", "Bisa tidak muat di kotak dialog. Sering tidak apa-apa; cek sekilas saja."),
    "ui": ("Teks menu terlalu lebar", "Kata di menu/tombol lebih lebar dari kotaknya. Isi versi yang lebih pendek."),
}


_MEMO_MUTU = {}          # folder kerja -> (tanda istilah/pola, {kunci entri: (kode_beda, [peringatan])})


def _kunci_mutu(e):
    return (e["original"], e["translation"], e.get("kind"), e.get("lain"), e.get("kamus"), e.get("ui_kembali"),
            e.get("file", "")[-3:].lower(), e.get("maks_byte"))


def hasil_mutu_entri(pr, es, pola, ist):
    """[(kode_beda, [peringatan])] per entri. Hasil per kalimat diingat, jadi membuka Cek mutu lagi setelah
    membetulkan satu kalimat hanya memeriksa ulang kalimat yang berubah (game besar: puluhan ribu kalimat)."""
    tanda = (tuple(ist), pola.pattern, bahasa_efektif(es))
    lama = _MEMO_MUTU.get(pr.kerja)
    memo = lama[1] if lama and lama[0] == tanda else {}
    baru, out = {}, []
    for e in es:
        k = _kunci_mutu(e)
        h = memo.get(k) or baru.get(k)
        if h is None:
            o, t = e["original"], e["translation"]
            h = (bool(o.strip() and t.strip() and t != o and not tag_sama(o, t, pola)), cek_mutu(e, ist, pola))
        baru[k] = h
        out.append(h)
    _MEMO_MUTU[pr.kerja] = (tanda, baru)
    return out


_PERIKSA_ANTRE, _PERIKSA_KUNCI = {}, threading.Lock()


def _periksa_latar(pr, es, pola, hasil, ist):
    """Tulis periksa.txt di thread (game besar: beberapa detik). Bila masih menulis, permintaan baru menunggu
    giliran dan hanya yang terakhir yang dikerjakan."""
    with _PERIKSA_KUNCI:
        jalan = pr.kerja in _PERIKSA_ANTRE
        _PERIKSA_ANTRE[pr.kerja] = (pr, es, pola, hasil, ist)
    if jalan:
        return

    def kerja():
        while True:
            with _PERIKSA_KUNCI:
                arg = _PERIKSA_ANTRE.get(pr.kerja)
                _PERIKSA_ANTRE[pr.kerja] = None
                if arg is None:
                    del _PERIKSA_ANTRE[pr.kerja]
                    return
            try:
                tulis_periksa(arg[0], arg[1], arg[2], hasil=arg[3], istilah=arg[4])
            except Exception:
                pass
    threading.Thread(target=kerja, daemon=True, name="periksa").start()


def mutu_kelompok(pr, maks=300):
    """Hasil cek mutu per kategori untuk ditampilkan (ruang Cek mutu di aplikasi). periksa.txt diperbarui di latar."""
    data = muat_entries(pr)
    if not data:
        return None
    es = data["entries"]
    pola, ist = pola_engine(pr), baca_istilah(pr)
    tandai_lain(es, pola)
    hasil = hasil_mutu_entri(pr, es, pola, ist)
    asal = getattr(pr, "_asal", {}) or {}
    kel = {}

    def tambah(k, i, e, cat=""):
        g = kel.setdefault(k, {"kode": k, "judul": JUDUL_MUTU[k][0], "ket": JUDUL_MUTU[k][1], "jumlah": 0, "item": []})
        g["jumlah"] += 1
        if len(g["item"]) < maks:
            rel = asal.get(e.get("id")) or bagian_untuk(e, data.get("engine") or pr.engine, data.get("nama_peta") or {})[0]
            g["item"].append({"no": i, "id": e.get("id", ""), "rel": rel, "asli": e["original"][:2000],
                              "tl": e["translation"][:2000], "cat": cat, "pembicara": e.get("pembicara") or ""})

    bermasalah = set()
    for i, e in enumerate(es):
        o, t = e["original"], e["translation"]
        beda, ks = hasil[i]
        if beda:
            tambah("kode", i, e)
            bermasalah.add(i)
        for k in ks:
            if k.startswith("istilah:"):
                a = k[8:]
                tambah("istilah", i, e, f"{a} → {next((x for y, x in ist if y == a), '?')}")
            else:
                tambah(k, i, e)
            bermasalah.add(i)
        b = e.get("batas_ui")
        if b and t.strip() and t != o and panjang_terlihat(t) > b:
            tambah("ui", i, e, f"lebar {panjang_terlihat(t)}, muat {b}")
    _periksa_latar(pr, es, pola, hasil, ist)
    urut = list(JUDUL_MUTU)
    return {"kelompok": sorted(kel.values(), key=lambda g: urut.index(g["kode"])), "bermasalah": len(bermasalah),
            "jumlah": len(es), "istilah": len(ist)}


# ==========================================================
# EKSPOR / IMPOR PEKERJAAN & PATCH TERJEMAHAN
# ==========================================================
def _zip_aman(z, prefix, tujuan):
    """Urai entri berawalan 'prefix' ke folder tujuan, menolak nama berbahaya (../). -> daftar path tujuan."""
    akar = os.path.realpath(tujuan)
    out = []
    for info in z.infolist():
        if info.is_dir() or not info.filename.startswith(prefix):
            continue
        rel = info.filename[len(prefix):]
        t = os.path.realpath(os.path.join(tujuan, rel))
        if not rel or not t.startswith(akar + os.sep):
            continue
        out.append((info, t))
    return out


def ekspor_pekerjaan(pr):
    """ZIP kecil berisi hasil terjemahan (teks/, istilah, ringkasan, glosarium) untuk dipindah ke HP lain/dibagikan.
    File game TIDAK ikut. -> (path_zip, jumlah_file)"""
    if not os.path.isdir(pr.dir_teks):
        raise RuntimeError("Belum ada hasil terjemahan untuk diekspor. Jalankan Ambil teks dulu.")
    d = os.path.join(ROOT, "_ekspor")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, f"{aman_nama(pr.nama)}_terjemahan_{time.strftime('%Y%m%d-%H%M')}.zip")
    tmp, n = out + ".sementara", 0
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("oct_pekerjaan.json", json.dumps({"jenis": "pekerjaan", "nama": pr.nama, "engine": getattr(pr, "engine", ""),
                                                     "versi": VERSI, "waktu": time.strftime("%Y-%m-%d %H:%M")}, ensure_ascii=False))
        for r, ds, fs in os.walk(pr.kerja):
            rr = os.path.relpath(r, pr.kerja)
            if rr == ".":
                ds[:] = [x for x in ds if x == "teks"]
            for f in fs:
                if f.endswith((".sementara", ".tmp")) or (rr == "." and (not f.lower().endswith((".txt", ".json")) or f == "_dibuat.json")):
                    continue
                full = os.path.join(r, f)
                z.write(full, "kerja/" + os.path.relpath(full, pr.kerja).replace(os.sep, "/"))
                n += 1
    os.replace(tmp, out)
    return out, n


def baca_meta_zip(path):
    """-> meta (dict) bila ZIP ini hasil ekspor pekerjaan / patch One Click Translate, selain itu None."""
    try:
        with zipfile.ZipFile(path) as z:
            for nm in ("oct_pekerjaan.json", "oct_patch.json"):
                if nm in z.namelist():
                    m = json.loads(z.read(nm).decode("utf-8"))
                    m["jenis"] = "pekerjaan" if nm == "oct_pekerjaan.json" else "patch"
                    return m
    except (zipfile.BadZipFile, OSError, ValueError):
        return None
    return None


def _cek_engine(pr, meta):
    e = meta.get("engine") or ""
    if e and getattr(pr, "engine", "") and e != pr.engine:
        raise RuntimeError(f"Berkas ini untuk game {NAMA_MESIN.get(e, e)}, sedangkan game tujuan {NAMA_MESIN.get(pr.engine, pr.engine)}.")


def impor_pekerjaan(pr, path):
    """Pasang hasil ekspor pekerjaan ke game ini. Teks lama disimpan di teks_sebelum_impor/. -> jumlah file"""
    meta = baca_meta_zip(path)
    if not meta or meta["jenis"] != "pekerjaan":
        raise RuntimeError("Ini bukan berkas ekspor pekerjaan One Click Translate.")
    _cek_engine(pr, meta)
    with zipfile.ZipFile(path) as z:
        isi = _zip_aman(z, "kerja/", pr.kerja)
        if not isi:
            raise RuntimeError("Berkas ekspor kosong.")
        if os.path.isdir(pr.dir_teks):
            cad = os.path.join(pr.kerja, "teks_sebelum_impor")
            shutil.rmtree(cad, ignore_errors=True)
            os.replace(pr.dir_teks, cad)
        for info, t in isi:
            os.makedirs(os.path.dirname(t), exist_ok=True)
            with z.open(info) as src, open(t + ".sementara", "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            os.replace(t + ".sementara", t)
    return len(isi)


def file_diubah(pr):
    """File game yang berbeda dari aslinya (hasil Inject) + file baru yang dibuat penerjemah. -> [rel]"""
    import filecmp
    out = []
    if os.path.isdir(pr.asli):
        for r, _, fs in os.walk(pr.asli):
            for f in fs:
                if f.endswith(".sementara"):
                    continue
                rel = os.path.relpath(os.path.join(r, f), pr.asli)
                if rel.split(os.sep)[0] == "_paket":
                    continue
                cur = os.path.join(pr.folder, rel)
                if os.path.isfile(cur) and not filecmp.cmp(cur, os.path.join(r, f), shallow=False):
                    out.append(rel)
    for p in pr.daftar_dibuat():
        if os.path.isfile(p):
            out.append(os.path.relpath(p, pr.folder))
    return sorted(set(out))


def buat_patch(pr):
    """ZIP berisi HANYA file game yang diubah terjemahan. Pemilik game asli tinggal memasangnya. -> path"""
    files = file_diubah(pr)
    if not files:
        raise RuntimeError("Belum ada file game yang diubah. Jalankan langkah 3 (Masukkan ke game) dulu.")
    d = os.path.join(ROOT, "_ekspor")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, f"{aman_nama(pr.nama)}_patch_indonesia_{time.strftime('%Y%m%d-%H%M')}.zip")
    tmp = out + ".sementara"
    total = sum(os.path.getsize(os.path.join(pr.folder, f)) for f in files)
    print(f"Membuat patch: {len(files)} file ({fmt_ukuran(total)})...")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("oct_patch.json", json.dumps({"jenis": "patch", "nama": pr.nama, "engine": getattr(pr, "engine", ""),
                                                 "versi": VERSI, "waktu": time.strftime("%Y-%m-%d %H:%M"),
                                                 "file": [f.replace(os.sep, "/") for f in files]}, ensure_ascii=False, indent=1))
        z.writestr("BACA_SAYA.txt",
                   f"Patch terjemahan {nama_tujuan().capitalize()} untuk: {pr.nama}\n"
                   f"Dibuat dengan One Click Translate ({time.strftime('%Y-%m-%d')}).\n\n"
                   "Cara memasang:\n"
                   "- Dengan aplikasi One Click Translate: tambahkan dulu game aslinya, lalu Game > Lanjutan > "
                   "Impor pekerjaan / pasang patch, pilih berkas ini. File asli dicadangkan otomatis.\n"
                   "- Manual: salin isi folder 'game' ke folder game asli (timpa file lama). Cadangkan dulu file aslinya.\n")
        for i, f in enumerate(files, 1):
            z.write(os.path.join(pr.folder, f), "game/" + f.replace(os.sep, "/"))
            if i % 20 == 0:
                print(f"  {i}/{len(files)} file")
    os.replace(tmp, out)
    print(f"Patch selesai: {os.path.basename(out)} ({fmt_ukuran(os.path.getsize(out))})")
    return out


def pasang_patch(pr, path):
    """Pasang patch ke game ini; file yang ditimpa dicadangkan ke _asli/ (bisa dipulihkan). -> jumlah file"""
    meta = baca_meta_zip(path)
    if not meta or meta["jenis"] != "patch":
        raise RuntimeError("Ini bukan berkas patch One Click Translate.")
    _cek_engine(pr, meta)
    with zipfile.ZipFile(path) as z:
        isi = _zip_aman(z, "game/", pr.folder)
        if not isi:
            raise RuntimeError("Patch kosong.")
        print(f"Memasang patch '{meta.get('nama', '')}' ({len(isi)} file) ke {pr.nama}...")
        for n, (info, t) in enumerate(isi, 1):
            if os.path.exists(t):
                pr.cadangkan(t)
            else:
                pr.catat_baru(t)
            os.makedirs(os.path.dirname(t), exist_ok=True)
            with z.open(info) as src, open(t + ".sementara", "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            os.replace(t + ".sementara", t)
            if n % 20 == 0:
                print(f"  {n}/{len(isi)} file")
    print(f"Patch terpasang: {len(isi)} file. File asli aman di {pr.asli} (ruang Pulihkan untuk membatalkan).")
    return len(isi)


def ulang_terbaik(pr, rels):
    """Terjemahkan ulang file bagian terpilih dengan model terbaik + konteks lebih banyak; terjemahan lama jadi acuan.
    Kalau gagal, terjemahan lama tetap dipakai; yang lama masuk riwayat per kalimat."""
    global MODE_TERBAIK, KOLAM
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ambil teks dulu.")
        return 0
    rels, asal = set(rels or []), getattr(pr, "_asal", {}) or {}
    ids = {i for i, e in enumerate(data["entries"]) if asal.get(e.get("id")) in rels and e["original"].strip()
           and not e.get("dilewati") and not e.get("lain") and not (e.get("dirujuk") and e.get("boleh") is not True)}
    if not ids:
        print("Tidak ada kalimat di bagian yang dipilih.")
        return 0
    print(f"{len(ids)} kalimat di {len(rels)} bagian diterjemahkan ulang dengan model terbaik (konteks lebih panjang).")
    lama_k = SET.get("jumlah_konteks", 3)
    MODE_TERBAIK, KOLAM = True, None
    SET["jumlah_konteks"] = max(6, int(lama_k or 0))
    try:
        terjemah(pr, paksa=ids, alasan={i: ["halus"] for i in ids})
    finally:
        MODE_TERBAIK, KOLAM = False, None
        SET["jumlah_konteks"] = lama_k
    return len(ids)


def hitung_kode_beda(pr):
    """Jumlah baris yang kodenya berbeda dari asli (akan DILEWATI saat Inject)."""
    data = muat_entries(pr)
    if not data:
        return 0
    pola = pola_engine(pr)
    return sum(1 for e in data["entries"] if e["original"].strip() and e["translation"].strip()
               and e["translation"] != e["original"] and not tag_sama(e["original"], e["translation"], pola))


def ubah_terjemahan(pr, rel, eid, tl):
    """Ubah terjemahan SATU kalimat langsung di file bagiannya (edit cepat dari aplikasi). Terjemahan lama masuk riwayat.
    -> {"kode_ok": bool, "berubah": bool}"""
    f = os.path.realpath(os.path.join(pr.dir_teks, rel))
    if not f.startswith(os.path.realpath(pr.dir_teks) + os.sep) or not os.path.exists(f):
        raise ValueError("File bagian tidak ditemukan. Buka ulang daftar.")
    d = baca_json(f)
    es = [e for g in d["grup"] for e in g.get("entries") or []] if isinstance(d.get("grup"), list) else d.get("entries") or []
    e = next((x for x in es if (x.get("id") or f"{x.get('file')}|{x.get('path')}") == eid), None)
    if e is None:
        raise ValueError("Kalimat ini sudah tidak ada di file bagiannya (mungkin baru diterjemahkan ulang). Buka ulang daftar.")
    tl = str(tl).replace("\r\n", "\n")
    lama = e.get("translation", "")
    pola = pola_engine(pr)
    kode_ok = not tl.strip() or tl == e["original"] or tag_sama(e["original"], tl, pola)
    if tl == lama:
        return {"kode_ok": kode_ok, "berubah": False}
    sumber_lama = e.get("sumber") or ""
    if lama and lama != e["original"] and not e.get("tl_ai"):
        e["tl_ai"] = lama
    e["translation"] = tl
    catat_riwayat(e, lama, sumber_lama)
    for k in ("disesuaikan", "ui_kembali", "pilih_ai"):
        e.pop(k, None)
    e["sumber"] = "manual"
    d["selesai"] = sum(1 for x in es if (x.get("translation") or "").strip())
    tmp = f + ".sementara"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(d, ensure_ascii=False, indent=1))
    os.replace(tmp, f)
    return {"kode_ok": kode_ok, "berubah": True}


def ulang_bermasalah(pr, pilih=None):
    """Terjemahkan ulang HANYA baris bermasalah. pilih: kumpulan kode mutu (None = tanyakan)."""
    data = muat_entries(pr)
    es = data["entries"]
    hasil = ringkas_mutu(es, baca_istilah(pr), pola_engine(pr))
    per = Counter(k.split(":")[0] for v in hasil.values() for k in v)
    if not per:
        print("Tidak ada baris bermasalah. Tidak ada yang perlu diulang.")
        return 0
    if pilih is None:
        kode_list = [k for k, _ in per.most_common()]
        print("Baris bermasalah menurut pemeriksaan mutu:")
        for n, k in enumerate(kode_list, 1):
            print(f"  {n}. {LABEL_MUTU.get(k, 'istilah tidak dipakai')}: {per[k]}")
        bawaan = ",".join(str(n) for n, k in enumerate(kode_list, 1) if k != "panjang")
        v = tanya("Nomor yang diulang, pisah koma (0 = batal)", bawaan or "0").replace(" ", "")
        if v in ("0", ""):
            return 0
        pilih = {kode_list[int(x) - 1] for x in v.split(",") if x.isdigit() and 1 <= int(x) <= len(kode_list)}
    pilih = set(pilih)
    ids = {i: [k for k in ks if k.split(":")[0] in pilih] for i, ks in hasil.items()}
    ids = {i: ks for i, ks in ids.items() if ks}
    if not ids:
        print("Tidak ada baris terpilih.")
        return 0
    print(f"{len(ids)} baris akan diterjemahkan ulang; baris lain tidak disentuh. Kalau gagal, terjemahan lama tetap dipakai.")
    terjemah(pr, paksa=set(ids), alasan=ids)
    return len(ids)


def baca_istilah(pr):
    """istilah.txt: satu baris 'asli = terjemahan'. Baris berawalan # diabaikan. Istilah panjang diperiksa lebih dulu."""
    hasil = []
    p = file_istilah(pr)
    if not os.path.exists(p):
        return hasil
    with open(p, encoding="utf-8-sig") as f:
        for b in f.read().splitlines():
            b = b.strip()
            if not b or b.startswith("#") or "=" not in b:
                continue
            a, t = b.split("=", 1)
            a, t = a.strip(), t.strip()
            if t == "=":
                t = a                  # 'Alice = =' -> nama dibiarkan persis seperti aslinya
            if a and t:
                hasil.append((a, t))
    hasil.sort(key=lambda x: -len(x[0]))
    return hasil


_RE_ISTILAH = {}


def istilah_cocok(a, teks):
    """Poin 10. Istilah Latin dicocokkan per kata utuh ('Ken' tidak cocok di 'Kenji'); istilah Jepang 1 huruf
    (剣, 炎) dilewati karena muncul di mana-mana."""
    a = (a or "").strip()
    if not a or (len(a) == 1 and JP.search(a)):
        return False
    r = _RE_ISTILAH.get(a)
    if r is None:
        if re.search(r"[A-Za-z0-9]", a):
            r = re.compile(r"(?<![A-Za-z0-9])" + re.escape(a) + r"(?![A-Za-z0-9])", re.I)
        else:
            r = re.compile(re.escape(a), re.I)
        _RE_ISTILAH[a] = r
    return r.search(teks) is not None


def istilah_relevan(teks, daftar, maks=40):
    """Hanya istilah yang MUNCUL di teks batch ini yang dikirim ke AI (hemat token)."""
    out = []
    for a, t in daftar:
        if istilah_cocok(a, teks):
            out.append((a, t))
            if len(out) >= maks:
                break
    return out


def _terlihat(s, pola):
    return re.sub(r"\s+", "", pola.sub("", s))


def adalah_nama_db(e):
    return e.get("kind") == "database" and re.search(r"/(@name|name)$", e.get("path", "")) is not None


def istilah_dari_db(pr, entries):
    """Nama item/skill/dll yang sudah diterjemahkan -> istilah wajib otomatis (dialog memakai nama yang sama)."""
    pasang = {}
    for e in entries:
        if not adalah_nama_db(e):
            continue
        o, t = e["original"].strip(), (e.get("translation") or "").strip()
        if not t or t == o or not (2 <= len(o) <= 40) or "\n" in o or "\n" in t:
            continue
        pasang.setdefault(o, set()).add(t)
    f = file_istilah(pr)
    ada = set()
    if os.path.exists(f):
        for b in _baca(f, encoding="utf-8").splitlines():
            if "=" in b and not b.lstrip().startswith("#"):
                ada.add(b.split("=", 1)[0].strip())
    baru = [f"{o} = {next(iter(ts))}" for o, ts in pasang.items() if len(ts) == 1 and o not in ada]
    if baru:
        with open(f, "a", encoding="utf-8") as fh:
            if not ada and not os.path.exists(f):
                pass
            fh.write("\n# otomatis dari nama database (boleh diedit/dihapus)\n" + "\n".join(baru) + "\n")
    return len(baru)


KIND_ULANG = ("dialog", "pilihan", "database", "sistem", "ui", "tabel")


def perlu_ulang(e, pola):
    """Teks yang kalau masih sama dengan aslinya berarti BELUM diterjemahkan (kalimat, bukan nama/kode)."""
    if e.get("kind") not in KIND_ULANG or e.get("lain") or e.get("kamus") == "setara" or e.get("ui_kembali"):
        return False
    vo = pola.sub("", e["original"])
    if e.get("file", "").lower().endswith(".ks") and re.match(r"^\s*(?:\[|@)", e["original"]) and not re.search(r"[A-Za-z]{2,}\s+[A-Za-z]{2,}", vo):
        return False
    if JP.search(vo):
        return True
    return len(re.findall(r"[A-Za-z]{2,}", vo)) >= 2 and len(re.findall(r"[A-Za-z]", vo)) >= 8


def cek_mutu(e, istilah, pola):
    """Daftar peringatan mutu (tidak memblokir Inject). Kode: jepang, pendek, panjang, terpotong, sisa_ai, istilah:<asli>."""
    o, t = e["original"], e["translation"]
    if o.strip() and t.strip() and t.strip() == o.strip() and perlu_ulang(e, pola):
        return ["sama"]
    if not o.strip() or not t.strip() or t == o or not HURUF.search(o):
        return []
    f = []
    vo, vt = _terlihat(o, pola), _terlihat(t, pola)
    if JP.search(vt):
        f.append("jepang")
    if JP.search(vo):
        if len(vo) >= 8 and len(vt) < 0.5 * len(vo):
            f.append("pendek")
        elif len(vt) > 6 * len(vo):
            f.append("panjang")
    elif len(vo) >= 20:
        if len(vt) < 0.35 * len(vo):
            f.append("pendek")
        elif len(vt) > 3.5 * len(vo):
            f.append("panjang")
    if e.get("maks_byte") and "panjang" not in f:          # engine panjang tetap (HexenHaus): kelebihan akan dipotong
        try:
            if len(teks_sjis_aman(t.replace("\n", " ")).encode("cp932", "replace")) > int(e["maks_byte"]):
                f.append("panjang")
        except (TypeError, ValueError):
            pass
    if len(vo) >= 15 and vt and vo[-1] in PUNK_AKHIR and (vt[-1].isalnum() or vt[-1] == ","):
        f.append("terpotong")
    if ((re.search(r"(?i)<\s*/?\s*br\s*/?\s*>", t) and not re.search(r"(?i)<\s*/?\s*br\s*/?\s*>", o))
            or re.search(r"^\s*\d+\s*\|", t, re.M)
            or re.match(r"(?i)\s*(berikut|terjemahan\s*:|translation\s*:|here is)", t)
            or (re.search(r"\{\d+\}", t) and not re.search(r"\{\d+\}", o))):
        f.append("sisa_ai")
    so, st = pola.sub(" ", o), pola.sub(" ", t)                 # _terlihat membuang spasi: deteksi bahasa perlu spasi
    if tujuan_en():
        if terlihat_indonesia(st) and not terlihat_indonesia(so):
            f.append("inggris")
    elif terlihat_inggris(st) and not (terlihat_inggris(so) and not JP.search(so) and perlu_ulang(e, pola) is False):
        f.append("inggris")
    n = 0
    for a, tr in istilah:
        if istilah_cocok(a, o) and tr.strip() and not istilah_cocok(tr, t) and tr.strip().lower() not in t.lower():
            f.append("istilah:" + a)
            n += 1
            if n >= 3:
                break
    return f


def label_mutu(kode, istilah):
    if kode.startswith("istilah:"):
        a = kode[8:]
        tr = next((t for x, t in istilah if x == a), "?")
        return f"istilah '{a}' tidak dipakai (seharusnya '{tr}')"
    return LABEL_MUTU.get(kode, kode)


def ringkas_mutu(entries, istilah, pola):
    tandai_lain(entries, pola)
    hasil = {}
    for i, e in enumerate(entries):
        k = cek_mutu(e, istilah, pola)
        if k:
            hasil[i] = k
    return hasil


def usulkan_istilah(pr, entries, pola, pakai_ai=False):
    """Tambahkan usulan istilah (nama tokoh/item/skill, teks pendek) ke istilah.txt tanpa menghapus isi lama."""
    ada = {a.lower() for a, _ in baca_istilah(pr)}
    p = file_istilah(pr)
    lama = ""
    if os.path.exists(p):
        with open(p, encoding="utf-8-sig") as f:
            lama = f.read()
        for b in lama.splitlines():          # baris usulan yang masih kosong juga dianggap sudah ada
            if "=" in b and not b.strip().startswith("#"):
                ada.add(b.split("=", 1)[0].strip().lower())
    kandidat = {}
    for e in entries:
        o = e["original"].strip()
        if e.get("kind") not in ("nama", "database") or not o or "\n" in o or len(o) > 24:
            continue
        if not HURUF.search(o) or bukan_teks(o) or pola.sub("", o).strip() == "":
            continue
        if o.lower() in ada or o in kandidat:
            continue
        t = e["translation"].strip()
        kandidat[o] = t if (t and t != o and tag_sama(o, t, pola)) else ""
        if len(kandidat) >= 400:
            break
    if not kandidat:
        return 0, 0
    isi_ai = 0
    if pakai_ai:
        kosong = [o for o, t in kandidat.items() if not t]
        for mulai in range(0, len(kosong), 80):
            bagian = kosong[mulai:mulai + 80]
            ids = {n + 1: o for n, o in enumerate(bagian)}
            prompt = (f"Terjemahkan nama/istilah game berikut ke {nama_tujuan()} singkat. Nama orang ditulis Latin/Romaji, "
                      "jangan diartikan. Balas HANYA 'ID|terjemahan', satu baris per ID.\n\n"
                      + "\n".join(f"{n}|{o}" for n, o in ids.items()))
            siapkan_kolam()
            teks, _label, st = panggil_ai(prompt, suhu=0.2)
            if st != "OK":
                print("[Info] AI tidak tersedia; sisanya dibiarkan kosong untuk kamu isi.")
                break
            for n, tl in parse_balasan(teks, set(ids)).items():
                if tag_sama(ids[n], tl, pola):
                    kandidat[ids[n]] = tl
                    isi_ai += 1
    if not lama:
        lama = KEPALA_ISTILAH + "\n"
    with open(p, "w", encoding="utf-8") as f:
        f.write(lama.rstrip("\n") + "\n" + "".join(f"{o} = {t}\n" for o, t in kandidat.items()))
    return len(kandidat), isi_ai


_KUNCI_PERIKSA = threading.Lock()


def tulis_periksa(pr, entries, pola, hasil=None, istilah=None):
    """periksa.txt: (1) kode berbeda -> DILEWATI saat Inject, (2) peringatan mutu -> tidak memblokir. Mengembalikan (jml_kode, jml_mutu).
    hasil: [(kode_beda, [peringatan])] per entri yang sudah dihitung (dari hasil_mutu_entri), agar tidak dihitung dua kali."""
    if istilah is None:
        istilah = baca_istilah(pr)
    if hasil is None:
        tandai_lain(entries, pola)
    kode, mutu, ui = [], [], []
    for i, e in enumerate(entries):
        o, t = e["original"], e["translation"]
        if (hasil[i][0] if hasil is not None else (o.strip() and t.strip() and t != o and not tag_sama(o, t, pola))):
            kode.append(f"#{i} [{e['file']} {e['path']}]\n  ASLI : {o!r}\n  TERJ.: {t!r}")
        for k in (hasil[i][1] if hasil is not None else cek_mutu(e, istilah, pola)):
            mutu.append(f"#{i} [{e['file']} {e['path']}] {label_mutu(k, istilah)}\n  ASLI : {o!r}\n  TERJ.: {t!r}")
        b = e.get("batas_ui")
        if b and e.get("ui_kembali"):
            ui.append(f"#{i} [{e['file']} {e['path']}] DIKEMBALIKAN KE ASLI (batas lebar {b})\n  ASLI : {o!r}\n"
                      f"  AI   : {e.get('tl_ai', '')!r} (lebar {panjang_terlihat(e.get('tl_ai', ''))})")
        elif b and t.strip() and t != o and panjang_terlihat(t) > b:
            ui.append(f"#{i} [{e['file']} {e['path']}] KEPANJANGAN (lebar {panjang_terlihat(t)}/{b}, suntingan/nilai kamu: "
                      f"tetap disuntik)\n  ASLI : {o!r}\n  TERJ.: {t!r}")
    _, konflik = sebar_nilai(entries, ubah=False)
    with _KUNCI_PERIKSA:
        return _tulis_periksa_file(pr, kode, mutu, ui, konflik)


def _tulis_periksa_file(pr, kode, mutu, ui, konflik):
    if kode or mutu or ui or konflik:
        tmp = pr.file_periksa + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            if kode:
                f.write("== KODE BERBEDA: baris ini DILEWATI saat Inject (teks asli tetap dipakai) ==\n"
                        "Perbaiki 'translation'-nya di file bagian (folder teks/) lalu jalankan Inject lagi.\n\n" + "\n".join(kode) + "\n\n")
            if mutu:
                f.write("== PERHATIAN MUTU: tetap disuntikkan, tapi sebaiknya dicek ==\n\n" + "\n".join(mutu) + "\n\n")
            if ui:
                f.write("== TEKS MENU/NAMA (UI): terlalu lebar untuk kotaknya ==\n"
                        "Isi versi yang lebih pendek di editor (filter 'UI dikembalikan ke asli') bila mau diterjemahkan.\n\n"
                        + "\n".join(ui) + "\n\n")
            if konflik:
                f.write("== NILAI KAMUS BERTENTANGAN: kalimat & terjemahan sama, tapi nilainya berbeda di file lain ==\n"
                        "Nilai tidak disebar ke baris lain. Samakan nilainya di editor.\n\n")
                for o, t, nv in konflik:
                    f.write(f"  ASLI : {o!r}\n  TERJ.: {t!r}\n  NILAI: " +
                            "; ".join(f"{k} di {', '.join(v[:3])}{' ...' if len(v) > 3 else ''}" for k, v in nv.items()) + "\n")
        os.replace(tmp, pr.file_periksa)
    elif os.path.exists(pr.file_periksa):
        os.remove(pr.file_periksa)
    return len(kode), len(mutu)


def istilah_opsi(pr, p, data=None, pilih=None):
    """Satu pilihan menu Istilah & mutu (dipakai menu terminal dan tombol di aplikasi)."""
    data = data or muat_entries(pr)
    if not data:
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ekstrak dulu.")
        return
    es = data["entries"]
    pola = pola_engine(pr)
    if p == "4":
        n = bersihkan_gema(es, pola)
        if n:
            simpan_teks(pr, data)
        print(f"{n} entri dibersihkan." + (" Buka ulang file bagian di editor." if n else ""))
    elif p == "6":
        siapkan_kolam()
        if os.path.exists(file_ringkas(pr)) and not tanya("ringkasan.txt sudah ada (cadangan .bak dibuat). Analisis ulang? (y/n)", "n").lower().startswith("y"):
            return
        analisis_awal(pr, es, bahasa_efektif(es), "tanya")
    elif p == "5":
        ulang_bermasalah(pr, pilih)
    elif p in ("1", "2"):
        n, ai = usulkan_istilah(pr, es, pola, pakai_ai=(p == "2"))
        print(f"{n} usulan baru ditambahkan" + (f" ({ai} diisi AI)" if p == "2" else "") +
              (f". Isi/periksa terjemahannya di daftar istilah (atau di {file_istilah(pr)})." if n else
               ". Semua nama/item/skill sudah ada di daftar."))
    elif p == "3":
        ist = baca_istilah(pr)
        hasil = ringkas_mutu(es, ist, pola)
        per = Counter(k.split(":")[0] for v in hasil.values() for k in v)
        kode, mutu = tulis_periksa(pr, es, pola)
        print(f"Kode berbeda: {kode} entri | Peringatan mutu: {mutu} pada {len(hasil)} entri")
        for k, v in per.most_common():
            print(f"  - {LABEL_MUTU.get(k, 'istilah tidak dipakai')}: {v}")
        if kode or mutu:
            print(f"Rincian: {pr.file_periksa}")


def aksi_istilah(pr):
    if not muat_entries(pr):
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ekstrak dulu.")
        return
    while True:
        ist = baca_istilah(pr)
        print()
        UI.menu("Istilah & mutu", [(None, [
            ("1", "Usulkan istilah dari nama/item/skill (kosong, kamu isi sendiri)"),
            ("2", "Usulkan + isi terjemahannya dengan AI (hemat token)"),
            ("3", "Periksa mutu terjemahan sekarang (tulis periksa.txt)"),
            ("4", "Bersihkan terjemahan berisi salinan teks asli (asli -> terjemahan)"),
            ("5", "Terjemahkan ulang HANYA baris bermasalah (pass kedua, hemat token)"),
            ("6", "Analisis cerita & tokoh sekarang (buat/ulang ringkasan.txt, nama terkunci)"),
            ("0", "Kembali")])], status=[f"Istilah aktif: {len(ist)}", f"File: {file_istilah(pr)}"])
        p = tanya("Pilih", "0")
        if p == "0":
            return
        istilah_opsi(pr, p)


# ==========================================================
# TAMPILAN: progress bar, kotak ringkasan, penanda tahap
# ==========================================================
class _Tampilan:
    """Bar langsung 1 baris di terminal (Termux); di non-terminal otomatis jadi baris log per 10%."""

    def __init__(self):
        self.kunci = threading.RLock()
        self.tty = sys.stdout.isatty()
        enc = (getattr(sys.stdout, "encoding", "") or "").lower()
        self.unicode = "utf" in enc and not os.environ.get("PENERJEMAH_ASCII")
        self.warna = self.tty and not os.environ.get("NO_COLOR")
        self.bar = None
        self._ada_bar = False

    def c(self, kode, teks):
        return f"\033[{kode}m{teks}\033[0m" if self.warna else teks

    def lebar(self):
        return max(30, shutil.get_terminal_size((70, 24)).columns)

    def _hapus(self):
        if self.tty and self._ada_bar:
            sys.stdout.write("\r\033[2K")
            self._ada_bar = False

    def info(self, pesan):
        """Cetak pesan tanpa merusak bar (aman dipanggil dari thread pekerja)."""
        with self.kunci:
            self._hapus()
            print(pesan)
            sys.stdout.flush()
            if self.bar:
                self.bar.gambar(paksa=True)

    def tahap(self, no, total, nama):
        g = "━" if self.unicode else "="
        print("\n" + self.c("1;36", f"{g * 3} Tahap {no}/{total}: {nama} " + g * max(3, self.lebar() - len(nama) - 18)))

    def kotak(self, judul, baris):
        u = self.unicode
        tl, tr, bl, br, h, v = ("╭", "╮", "╰", "╯", "─", "│") if u else ("+", "+", "+", "+", "-", "|")
        maks = self.lebar() - 4
        isi = []
        for b in baris:
            ind = " " * ((b.index(": ") + 2) if ": " in b[:18] else 2)
            isi.extend(textwrap.wrap(b, maks, subsequent_indent=ind, break_long_words=True) or [""])
        w = max([len(x) for x in isi] + [len(judul) + 2, 24])
        print(self.c("36", f"{tl}{h} {judul} {h * (w - len(judul) - 1)}{tr}"))
        for x in isi:
            print(self.c("36", v) + " " + x.ljust(w) + " " + self.c("36", v))
        print(self.c("36", f"{bl}{h * (w + 2)}{br}"))

    @staticmethod
    def _lw(s):
        return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)

    def bar_teks(self, persen, sel=12):
        n = int(sel * persen / 100)
        a, b = ("█", "░") if self.unicode else ("#", "-")
        return a * n + b * (sel - n)

    def menu(self, judul, bagian, status=None, sorot=None, kaki=None):
        """Menu berkotak. bagian = [(judul|None, [(kunci, teks[, gaya])])]; gaya: '' | 'bahaya'.
        status = baris info di atas; sorot = kunci langkah yang disarankan; kaki = baris petunjuk di bawah."""
        u = self.unicode
        tl, tr, bl, br, h, v, kl, kr = ("╭", "╮", "╰", "╯", "─", "│", "├", "┤") if u else ("+",) * 2 + ("+",) * 2 + ("-", "|", "+", "+")
        maks = min(self.lebar() - 4, 62)
        baris = []     # (polos, berwarna)

        def tambah(polos, warna=None):
            baris.append((polos, warna if warna is not None else polos))

        def garis():
            baris.append(None)

        for s in (status or []):
            for x in textwrap.wrap(s, maks, subsequent_indent="  ") or [""]:
                tambah(x)
        if status:
            garis()
        for bi, (hj, items) in enumerate(bagian):
            if hj:
                tambah(hj.upper(), self.c("1;36", hj.upper()))
            for it in items:
                kunci, teks = it[0], it[1]
                gaya = it[2] if len(it) > 2 else ""
                ket = it[3] if len(it) > 3 else ""
                tanda = ("▶" if u else ">") if kunci == sorot else " "
                awal = f"{tanda}{kunci:>3}  "
                ck = self.c("1;32" if kunci == sorot else "31" if gaya == "bahaya" else "1;33", f"{kunci:>3}")
                pecah = textwrap.wrap(teks, max(10, maks - len(awal))) or [""]
                for k, x in enumerate(pecah):
                    if k == 0:
                        tambah(awal + x, self.c("1;32", tanda) + ck + "  " + x)
                    else:
                        tambah(" " * len(awal) + x)
                for x in textwrap.wrap(ket, max(10, maks - len(awal))) if ket else []:
                    tambah(" " * len(awal) + x, " " * len(awal) + self.c("2", x))
        if kaki:
            garis()
            for x in textwrap.wrap(kaki, maks):
                tambah(x, self.c("2", x))
        w = max([self._lw(p[0]) for p in baris if p] + [self._lw(judul) + 2, 28])
        print(self.c("36", f"{tl}{h} ") + self.c("1", judul) + self.c("36", f" {h * max(1, w - self._lw(judul) - 1)}{tr}"))
        for b in baris:
            if b is None:
                print(self.c("36", kl + h * (w + 2) + kr))
            else:
                print(self.c("36", v) + " " + b[1] + " " * (w - self._lw(b[0])) + " " + self.c("36", v))
        print(self.c("36", f"{bl}{h * (w + 2)}{br}"))


UI = _Tampilan()


def fmt_waktu(detik):
    detik = int(max(0, detik))
    j, sisa = divmod(detik, 3600)
    m, s = divmod(sisa, 60)
    return f"{j}:{m:02d}:{s:02d}" if j else f"{m:02d}:{s:02d}"


class Progres:
    def __init__(self, judul, total_batch, total_teks):
        self.judul = judul
        self.tb, self.tt = max(1, total_batch), max(1, total_teks)
        self.sb = self.st = self.terlewat = self.gagal = 0
        self.mulai_t = time.time()
        self.model = Counter()
        self._putar = 0
        self._persen_cetak = -1

    def mulai(self):
        UI.bar = self
        self.gambar(paksa=True)

    def tambah(self, ok=0, miss=0, label=None, gagal=False):
        with UI.kunci:
            self.sb += 1
            self.st += ok
            self.terlewat += miss
            if gagal:
                self.gagal += 1
            if label and label != "-":
                self.model[label.split("#")[0]] += ok
            self.gambar(paksa=True)

    @property
    def persen(self):
        return min(100, int(100 * (self.st + self.terlewat) / self.tt))

    def eta(self):
        selesai = self.st + self.terlewat
        dur = time.time() - self.mulai_t
        if selesai < 1 or dur < 3:
            return None
        return (self.tt - selesai) / (selesai / dur)

    def gambar(self, paksa=False):
        with UI.kunci:
            p = self.persen
            if not UI.tty:                      # log biasa: tiap 10% saja
                if p // 10 != self._persen_cetak // 10 or p == 100:
                    if p != self._persen_cetak:
                        print(f"{self.judul}: {p}% ({self.st + self.terlewat}/{self.tt} teks, {self.sb}/{self.tb} batch)")
                self._persen_cetak = p
                return
            self._putar = (self._putar + 1) % 4
            spin = "|/-\\"[self._putar] if not UI.unicode else "⠋⠙⠹⠸"[self._putar]
            e = self.eta()
            bagian = {
                "pct": f"{p}%", "batch": f"{self.sb}/{self.tb} batch",
                "teks": f"{self.st + self.terlewat}/{self.tt} teks",
                "waktu": f"⏱ {fmt_waktu(time.time() - self.mulai_t)}" if UI.unicode else fmt_waktu(time.time() - self.mulai_t),
                "sisa": f"sisa ~{fmt_waktu(e)}" if e is not None else "sisa ~--:--",
                "warn": f"⚠ {self.terlewat}" if (self.terlewat or self.gagal) else None,
            }
            urut = ["pct", "batch", "teks", "waktu", "sisa", "warn"]
            buang = ["teks", "batch", "waktu"]          # dibuang berurutan bila layar sempit
            lebar = UI.lebar() - 1
            kepala = f"{spin} {self.judul} "
            while True:
                sisa_teks = " · ".join(bagian[k] for k in urut if bagian.get(k))
                if len(kepala) + 10 + 1 + len(sisa_teks) <= lebar:
                    break
                if buang:
                    bagian[buang.pop(0)] = None
                elif kepala != f"{spin} ":
                    kepala = f"{spin} "
                else:
                    break
            panjang = max(6, min(30, lebar - len(kepala) - len(sisa_teks) - 1))
            isi = int(panjang * p / 100)
            bar = ("█" * isi + "░" * (panjang - isi)) if UI.unicode else ("#" * isi + "." * (panjang - isi))
            baris = kepala + UI.c("32", bar) + " " + sisa_teks
            if UI.warna:
                sys.stdout.write("\r\033[2K" + baris)
            else:
                sys.stdout.write("\r" + baris.ljust(lebar)[:lebar])
            sys.stdout.flush()
            UI._ada_bar = True

    def selesai(self):
        with UI.kunci:
            if UI.tty:
                self.gambar(paksa=True)
                sys.stdout.write("\n")
                UI._ada_bar = False
            UI.bar = None
# ==========================================================
# CEK AI: apakah key & model bisa dipakai, kuota masih ada?
# ==========================================================
def _klasifikasi(st):
    """status mentah dari _kirim -> (kode, keterangan singkat)"""
    if st == "OK":
        return "OK", "bisa dipakai"
    if st in ("BLOK", "KOSONG"):
        return "OK", "bisa dipakai (balasan tes kosong/diblok, tidak masalah)"
    if st.startswith("ERR:"):
        return "JARINGAN", f"gagal terhubung ({st[4:]})"
    kode, isi = st[5:8], st[9:]
    low = isi.lower()
    if kode == "429":
        if "perday" in low.replace(" ", "").replace("_", "").replace("-", "") or "daily" in low or "per day" in low:
            return "HARIAN", "kuota HARIAN habis (tunggu reset, kira-kira tengah malam waktu Pasifik)"
        m = re.search(r"retry(?:delay)?\D{0,12}(\d+(?:\.\d+)?)\s*s", low)
        return "LIMIT", "kena batas per menit/sementara" + (f", coba lagi ~{int(float(m.group(1)))} dtk" if m else "")
    if kode in ("400", "401", "403"):
        if "location" in low or "not supported" in low:
            return "WILAYAH", "tidak tersedia di wilayahmu / tidak diizinkan"
        return "KEY", f"key ditolak ({kode}): periksa key-nya"
    if kode == "404":
        return "MODEL", "model tidak tersedia untuk key ini"
    if kode.startswith("5") or kode == "503":
        return "SERVER", f"server penyedia sedang sibuk ({kode})"
    return "LAIN", f"HTTP {kode}: {isi[:60]}"


def cek_ai():
    if os.environ.get("PENERJEMAH_TES"):
        print("Mode uji (--tes): tidak ada permintaan sungguhan.")
        return
    if not any(SET.get(kk) for kk, _, _ in PENYEDIA.values()):
        print("Belum ada API key. Isi dulu di Pengaturan (5).")
        return
    k = Kolam()
    k.bangun()
    print(f"Menguji {len(k.kombinasi)} kombinasi key + model dengan permintaan sangat kecil "
          "(memakai sedikit sekali kuota)...")
    hasil = {}

    def uji(c):
        st = "ERR:Timeout"
        for _ in range(2):
            _t, st = _kirim(c, "Balas hanya dengan kata: OK", None, 0.0)
            if not st.startswith("ERR:"):
                break
        return c, st

    with ThreadPoolExecutor(max_workers=4) as pool:
        for c, st in pool.map(uji, k.kombinasi):
            hasil[c["id"]] = (c, *_klasifikasi(st))
    # laporan per key
    per_key = {}
    for c, kode, ket in hasil.values():
        per_key.setdefault(c["label"], []).append((c["model"], kode, ket))
    total_ok = 0
    for label in sorted(per_key):
        daftar = per_key[label]
        ok = [m for m, kd, _ in daftar if kd == "OK"]
        total_ok += len(ok)
        kk = next((v[0] for v in PENYEDIA.values() if v[1] == label[:1]), None)
        try:
            kunci = SET[kk][int(label[1:]) - 1]
        except (KeyError, ValueError, IndexError, TypeError):
            kunci = ""
        print(f"\n[{label}] key {samarkan(kunci)}: {len(ok)} dari {len(daftar)} model bisa dipakai")
        for m, kd, ket in daftar:
            print(f"   {'✓' if kd == 'OK' else '✗'} {m}: {ket}")
    kodes = Counter(kd for _, kd, _ in hasil.values())
    print("\n--- KESIMPULAN ---")
    if total_ok:
        print(f"AI BISA DIPAKAI: {total_ok} dari {len(hasil)} kombinasi siap. Silakan terjemahkan.")
        if total_ok <= 2:
            print("  Tapi tinggal sedikit; kurangi pekerja paralel ke 1-2 atau tambah key.")
    else:
        print("AI TIDAK BISA DIPAKAI sekarang.")
        if kodes.get("HARIAN"):
            print("  - Kuota harian habis: tunggu reset (kira-kira pukul 16.00 WITA) atau tambah key dari akun lain / key Groq.")
        if kodes.get("LIMIT"):
            print("  - Kena batas per menit: tunggu 1-2 menit lalu cek lagi.")
        if kodes.get("KEY"):
            print("  - Ada key ditolak: periksa/ganti key di Pengaturan (3).")
        if kodes.get("JARINGAN"):
            print("  - Gagal terhubung: periksa koneksi internet.")
        if kodes.get("WILAYAH"):
            print("  - Dibatasi wilayah: coba penyedia lain (Groq) atau VPN yang diizinkan.")
    print("(Hasil ini kondisi saat ini; kuota bisa berubah selama menerjemahkan.)")
# ==========================================================
# GAMBAR / BERKAS PENGGANTI (mis. gambar yang sudah kamu terjemahkan sendiri)
# ==========================================================
def folder_gambar(pr):
    return os.path.join(pr.kerja, "gambar")


def bersihkan_gambar(sp, tmpdir):
    """Pastikan gambar benar-benar PNG 8-bit RGB/RGBA bila Pillow tersedia. -> (path_dipakai, catatan|None)"""
    try:
        from PIL import Image
    except ImportError:
        return sp, "nopil"
    if not sp.lower().endswith(".png"):
        return sp, None
    try:
        with Image.open(sp) as im:
            fmt, mode = im.format, im.mode
            standar = fmt == "PNG" and mode in ("RGB", "RGBA") and not getattr(im, "is_animated", False)
            if standar:
                return sp, None
            im.load()
            if mode in ("I;16", "I;16L", "I;16B", "I"):
                im = im.point(lambda v: v * (1 / 256)).convert("L")
            im = im.convert("RGBA" if (mode in ("RGBA", "LA", "PA", "P", "La") or "transparency" in im.info) else "RGB")
            out = os.path.join(tmpdir, os.path.basename(sp))
            im.save(out, "PNG")
        return out, f"dikonversi dari {fmt}/{mode} ke PNG {im.mode}"
    except Exception as e:
        return sp, f"gagal diperiksa ({e.__class__.__name__}), disalin apa adanya"


def ukuran_gambar(path):
    """(lebar, tinggi) atau None bila bukan gambar yang terbaca / Pillow tidak ada."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def sesuaikan_ukuran(im, tw, th, mode, jpeg=False):
    """Kembalikan objek gambar berukuran (tw, th). mode: pad (rasio tetap, bingkai transparan; JPEG: hitam) | crop (potong tengah) | resize (paksa)."""
    from PIL import Image
    w, h = im.size
    if mode == "crop":
        k = max(tw / w, th / h)
        w2, h2 = max(tw, round(w * k)), max(th, round(h * k))
        b = im.resize((w2, h2), Image.LANCZOS)
        kiri, atas = (w2 - tw) // 2, (h2 - th) // 2
        return b.crop((kiri, atas, kiri + tw, atas + th))
    if mode == "pad":
        k = min(tw / w, th / h)
        w2, h2 = max(1, round(w * k)), max(1, round(h * k))
        b = im.resize((w2, h2), Image.LANCZOS).convert("RGBA")
        kanvas = Image.new("RGBA", (tw, th), (0, 0, 0, 255) if jpeg else (0, 0, 0, 0))
        kanvas.paste(b, ((tw - w2) // 2, (th - h2) // 2))
        return kanvas
    return im.resize((tw, th), Image.LANCZOS)


def samakan_ukuran(sp, tmpdir, target, mode):
    """Ubah ukuran gambar pengganti ke ukuran gambar asli (target=(w,h)).
    pad (standar): rasio tetap, sisanya dibingkai transparan (tanpa melar) | crop: potong tengah | resize / paksa: paksa (bisa melar)
    otomatis: hanya bila rasio sama (selisih <= 1%), selain itu hanya peringatan | mati: tidak diubah.
    -> (path_dipakai, catatan|None)"""
    if mode == "mati" or not target:
        return sp, None
    try:
        from PIL import Image
    except ImportError:
        return sp, None
    try:
        with Image.open(sp) as im:
            w, h = im.size
            if (w, h) == tuple(target):
                return sp, None
            tw, th = target
            sama_rasio = abs((w / h) - (tw / th)) / (tw / th) <= 0.01
            if mode == "otomatis" and not sama_rasio:
                return sp, f"UKURAN BEDA {w}x{h} (asli {tw}x{th}), rasio tidak sama sehingga tidak diubah; atur pengaturan 21 ke 'pad' atau sesuaikan di editor gambar"
            im.load()
            fmt = (im.format or "PNG").upper()
            jpeg = fmt in ("JPEG", "JPG")
            efektif = "resize" if mode in ("paksa", "otomatis", "resize") else mode
            baru = sesuaikan_ukuran(im, tw, th, efektif, jpeg=jpeg)
            out = os.path.join(tmpdir, "u_" + os.path.basename(sp))
            if jpeg:
                baru.convert("RGB").save(out, "JPEG", quality=95)
            else:
                if baru.mode not in ("RGB", "RGBA", "L", "LA"):
                    baru = baru.convert("RGBA" if "A" in baru.mode or "transparency" in baru.info else "RGB")
                baru.save(out, fmt if fmt in ("PNG", "WEBP", "GIF") else "PNG")
        ket = {"pad": "diberi bingkai transparan, tidak melar", "crop": "dipotong di tengah"}.get(efektif, "")
        return out, f"ukuran diubah {w}x{h} -> {tw}x{th}" + (f" ({ket})" if ket else ("" if sama_rasio else " (rasio berbeda, gambar bisa melar)"))
    except Exception as e:
        return sp, f"gagal mengubah ukuran ({e.__class__.__name__}), disalin apa adanya"


def salin_gambar(pr):
    """Salin semua berkas di _kerja/<game>/gambar/ ke dalam game, menimpa berkas lama (asli dicadangkan).
    Letak tujuan: (1) sesuai jalur relatif, mis. gambar/data/bgimage/title.png -> <game>/data/bgimage/title.png;
    (2) bila hanya nama berkas (tanpa folder) atau jalurnya tak ada: dicari berkas bernama sama di dalam game."""
    sumber = folder_gambar(pr)
    if not os.path.isdir(sumber):
        return 0, []
    root = getattr(pr, "root", pr.folder)
    indeks = {}
    for r, _, fs in os.walk(root):
        for f in fs:
            indeks.setdefault(f.lower(), []).append(os.path.join(r, f))
    n, masalah = 0, []
    import tempfile
    tmp = tempfile.mkdtemp(prefix="gbr_")
    tanpa_pil = False
    for r, _, fs in os.walk(sumber):
        for f in sorted(fs):
            sp = os.path.join(r, f)
            rel = os.path.relpath(sp, sumber).replace("\\", "/")
            if f.lower().endswith(EKS_VIDEO_GANTI):           # video: disesuaikan format & resolusinya dengan aslinya
                n_v, msl = pasang_video(pr, sp, rel, root, indeks)
                n += n_v
                masalah += msl
                continue
            tujuan, cur = None, root
            for bagian in rel.split("/"):
                cur = ci(cur, bagian) if cur else None
            if cur and os.path.isfile(cur):
                tujuan = cur
            else:
                cand = indeks.get(f.lower(), [])
                if len(cand) == 1:
                    tujuan = cand[0]
                elif len(cand) > 1:
                    masalah.append((rel, "ada %d berkas bernama sama di game; taruh dengan jalur lengkap, mis. gambar/%s"
                                    % (len(cand), os.path.relpath(cand[0], root).replace("\\", "/"))))
                    continue
                elif "/" in rel:
                    tujuan = os.path.join(root, rel)
                    os.makedirs(os.path.dirname(tujuan), exist_ok=True)
                    pr.catat_baru(tujuan)
                else:
                    masalah.append((rel, "tidak ada berkas bernama itu di game; taruh dengan jalur lengkap, mis. gambar/data/bgimage/" + f))
                    continue
            if os.path.exists(tujuan):
                pr.cadangkan(tujuan)
            pakai, cat = bersihkan_gambar(sp, tmp)
            if cat == "nopil":
                tanpa_pil = True
            elif cat:
                print(f"  [Gambar] {rel}: {cat}")
            if not tanpa_pil and f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                asli_p = pr._dest(tujuan)
                ukuran_asli = ukuran_gambar(asli_p if os.path.isfile(asli_p) else tujuan) if os.path.exists(tujuan) else None
                pakai, cat2 = samakan_ukuran(pakai, tmp, ukuran_asli, SET.get("gambar_ukuran", "pad"))
                if cat2:
                    print(f"  [Gambar] {rel}: {cat2}")
            shutil.copy2(pakai, tujuan)
            n += 1
    shutil.rmtree(tmp, ignore_errors=True)
    if tanpa_pil and any(f.lower().endswith(".png") for _, _, fs in os.walk(sumber) for f in fs):
        print("  (Pillow belum terpasang, PNG disalin apa adanya. Untuk pemeriksaan format otomatis: pip install pillow)")
    return n, masalah


# ---------- video pengganti: disamakan format & resolusinya dengan video asli ----------
EKS_VIDEO_GANTI = (".mp4", ".webm", ".ogv", ".mkv", ".mov", ".avi", ".m4v", ".wmv", ".mpg", ".mpeg", ".flv", ".3gp")
EKS_VIDEO_GAME = (".mp4", ".webm", ".ogv", ".m4v", ".mov", ".avi", ".wmv", ".mpg", ".mpeg")


def info_video(path, ffmpeg):
    """-> {"w", "h", "vkodek", "akodek", "durasi"} dari keluaran 'ffmpeg -i', atau None bila bukan video."""
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace")
    t = r.stderr or ""
    mv = re.search(r"Stream #\S+.*?: Video: (\w+)[^\n]*?, (\d{2,5})x(\d{2,5})", t)
    if not mv:
        return None
    ma = re.search(r"Stream #\S+.*?: Audio: (\w+)", t)
    md = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", t)
    return {"w": int(mv.group(2)), "h": int(mv.group(3)), "vkodek": mv.group(1).lower(),
            "akodek": ma.group(1).lower() if ma else None,
            "durasi": int(md.group(1)) * 3600 + int(md.group(2)) * 60 + float(md.group(3)) if md else 0}


def _cari_video_asli(rel, root, indeks):
    """Video di game yang akan diganti oleh berkas pengganti `rel` (nama sama, ekstensi video apa pun).
    -> ([path tujuan], pesan_masalah|None)"""
    stem = os.path.splitext(os.path.basename(rel))[0].lower()
    folder_rel = os.path.dirname(rel)
    if folder_rel:                                     # jalur lengkap: cari di folder itu saja
        cur = root
        for bagian in folder_rel.split("/"):
            cur = ci(cur, bagian) if cur else None
        if cur and os.path.isdir(cur):
            cocok = [os.path.join(cur, f) for f in sorted(os.listdir(cur))
                     if os.path.splitext(f)[0].lower() == stem and f.lower().endswith(EKS_VIDEO_GAME)]
            if cocok:
                return cocok, None
    cocok = [p for nama, ps in indeks.items() if os.path.splitext(nama)[0] == stem and nama.endswith(EKS_VIDEO_GAME)
             for p in ps]
    per_folder = {}
    for p in cocok:
        per_folder.setdefault(os.path.dirname(p), []).append(p)
    if len(per_folder) == 1:
        return sorted(cocok), None
    if len(per_folder) > 1:
        contoh = os.path.relpath(sorted(per_folder)[0], root).replace("\\", "/")
        return [], f"ada video bernama sama di {len(per_folder)} folder game; taruh dengan jalur lengkap, mis. gambar/{contoh}/{os.path.basename(rel)}"
    return [], None


_ENKODER = {}


def ada_enkoder(ffmpeg, nama):
    """True bila ffmpeg ini punya enkoder `nama` (ffmpeg di aplikasi Android hanya membawa sebagian)."""
    if ffmpeg not in _ENKODER:
        try:
            r = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True, errors="replace")
            _ENKODER[ffmpeg] = set(re.findall(r"^\s*[VAS][.\w]{5}\s+(\S+)", r.stdout or "", re.M))
        except OSError:
            _ENKODER[ffmpeg] = set()
    return nama in _ENKODER[ffmpeg]


def _perintah_video(ffmpeg, src, keluar, asli, mode):
    """Perintah ffmpeg untuk membuat video berformat & beresolusi seperti `asli` (dict info_video)."""
    w, h = asli["w"] - asli["w"] % 2, asli["h"] - asli["h"] % 2
    if mode == "crop":
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
    elif mode == "resize":
        vf = f"scale={w}:{h}"
    elif mode == "mati":
        vf = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    else:                                              # pad / otomatis: utuh di tengah, sisanya hitam
        vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black"
    ekst = os.path.splitext(keluar)[1].lower()
    if ekst == ".webm":
        if asli["vkodek"] == "vp9" and ada_enkoder(ffmpeg, "libvpx-vp9"):
            kv = ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-row-mt", "1", "-deadline", "good", "-cpu-used", "4"]
        else:
            kv = ["-c:v", "libvpx", "-crf", "10", "-b:v", "2M", "-deadline", "good", "-cpu-used", "4"]
        ka = ["-c:a", "libopus", "-b:a", "128k"] if asli["akodek"] == "opus" else ["-c:a", "libvorbis", "-q:a", "5"]
    elif ekst == ".ogv":
        kv, ka = ["-c:v", "libtheora", "-q:v", "7"], ["-c:a", "libvorbis", "-q:a", "5"]
    elif ekst in (".mp4", ".m4v", ".mov"):
        kv = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        ka = ["-c:a", "aac", "-b:a", "160k"]
    else:                                              # avi/wmv/mpg: biarkan ffmpeg memilih kodek bawaan wadahnya
        kv, ka = ["-q:v", "3"], []
    cmd = [ffmpeg, "-y", "-v", "error", "-i", src, "-map", "0:v:0", "-vf", vf + ",setsar=1", "-pix_fmt", "yuv420p"] + kv
    cmd += (["-map", "0:a:0?"] + ka) if asli["akodek"] else ["-an"]
    return cmd + [keluar]


def pasang_video(pr, sp, rel, root, indeks):
    """Video pengganti dari _kerja/<game>/gambar/: setiap video asli bernama sama (mis. Opening.webm DAN Opening.mp4)
    diganti dengan versi yang format, kodek, dan resolusinya disamakan dengan aslinya. -> (jumlah, [(rel, masalah)])"""
    tujuan, msl = _cari_video_asli(rel, root, indeks)
    if msl:
        return 0, [(rel, msl)]
    if not tujuan:
        if "/" in rel and rel.lower().endswith(EKS_VIDEO_GAME):  # video baru (tidak ada di game): disalin apa adanya
            t = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(t), exist_ok=True)
            pr.catat_baru(t)
            shutil.copy2(sp, t)
            return 1, []
        return 0, [(rel, "tidak ada video bernama itu di game; taruh dengan jalur lengkap, mis. gambar/movies/" + os.path.basename(rel))]
    import hashlib
    ffmpeg = shutil.which("ffmpeg")
    mode = SET.get("gambar_ukuran", "pad")
    cache = os.path.join(pr.kerja, "video")
    os.makedirs(cache, exist_ok=True)
    st = os.stat(sp)
    n, out = 0, []
    for t in tujuan:
        rel_t = os.path.relpath(t, root).replace("\\", "/")
        asli_p = pr._dest(t)
        asli_p = asli_p if os.path.isfile(asli_p) else t
        ekst = os.path.splitext(t)[1].lower()
        if not ffmpeg:
            if ekst == os.path.splitext(sp)[1].lower():
                pr.cadangkan(t)
                shutil.copy2(sp, t)
                n += 1
                print(f"  [Video] {rel_t}: ffmpeg tidak ada, disalin apa adanya (resolusi tidak disamakan).")
            else:
                out.append((rel, f"butuh ffmpeg untuk mengubahnya jadi {ekst} ({rel_t})"))
            continue
        asli = info_video(asli_p, ffmpeg)
        baru = info_video(sp, ffmpeg)
        if not baru:
            out.append((rel, "bukan video yang bisa dibaca ffmpeg"))
            break
        if not asli:
            out.append((rel, f"video asli {rel_t} tidak terbaca; tidak diganti"))
            continue
        sama = (ekst == os.path.splitext(sp)[1].lower() and (baru["w"], baru["h"]) == (asli["w"], asli["h"])
                and baru["vkodek"] == asli["vkodek"] and (baru["akodek"] is None) == (asli["akodek"] is None))
        if sama:
            hasil = sp
        else:
            kunci = hashlib.sha1(f"{os.path.abspath(sp)}|{st.st_size}|{st.st_mtime_ns}|{ekst}|{asli['w']}x{asli['h']}|"
                                 f"{asli['vkodek']}|{asli['akodek']}|{mode}".encode()).hexdigest()[:16]
            hasil = os.path.join(cache, kunci + ekst)
            if not os.path.exists(hasil):
                print(f"  [Video] {rel_t}: mengubah {os.path.basename(sp)} ({baru['w']}x{baru['h']} {baru['vkodek']}) "
                      f"-> {asli['w']}x{asli['h']} {ekst[1:]} ({asli['vkodek']}) ... ({baru['durasi']:.0f} detik video)")
                sementara = os.path.join(cache, kunci + ".oct_tmp" + ekst)
                t0 = time.time()
                try:
                    r = subprocess.run(_perintah_video(ffmpeg, sp, sementara, asli, mode), capture_output=True, text=True,
                                       errors="replace")
                except BaseException:
                    if os.path.exists(sementara):
                        os.remove(sementara)
                    raise
                if r.returncode != 0 or not os.path.exists(sementara) or not _media_utuh(sementara, {"ffmpeg": ffmpeg}):
                    if os.path.exists(sementara):
                        os.remove(sementara)
                    out.append((rel, f"gagal diubah jadi {rel_t}: " + (r.stderr or "").strip()[-100:]))
                    continue
                os.replace(sementara, hasil)
                print(f"          selesai dalam {time.time() - t0:.0f} detik ({fmt_ukuran(os.path.getsize(hasil))}).")
                if baru["w"] * asli["h"] != baru["h"] * asli["w"] and mode not in ("resize", "mati"):
                    print(f"          rasio layar berbeda dari aslinya: diberi {'potongan' if mode == 'crop' else 'bingkai hitam'} (mode {mode}).")
        pr.cadangkan(t)
        shutil.copy2(hasil, t)
        n += 1
    return n, out


# ---------- menu Gambar: pindai -> edit di kerja/ -> auto-pad -> inject ----------
EKSTENSI_GAMBAR = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
FOLDER_GAMBAR_ENGINE = {
    "TYRANO": ("data/bgimage", "data/fgimage", "data/image", "data/cg", "data/scenario/image", "tyrano/images"),
    "MV": ("img",), "MZ": ("img",),
    "RGSS": ("Graphics",), "RENPY": ("images", "gui"), "KIRIKIRI": ("image", "images", "bgimage", "fgimage"),
    "GODOT": (), "UNITY": (),
}


def _gbr_dir(pr):
    d = os.path.join(pr.kerja, "gambar_edit")
    return d, os.path.join(d, "kerja"), os.path.join(d, "daftar.json")


def _nama_datar(rel):
    return rel.replace("/", "__")


def _muat_daftar_gambar(pr):
    _, _, fd = _gbr_dir(pr)
    if os.path.exists(fd):
        try:
            return baca_json(fd).get("gambar", [])
        except Exception:
            pass
    return []


def pindai_gambar(pr, salin_ke_kerja=True):
    """Catat semua gambar game (jalur, ukuran asli) ke daftar.json; salin ke kerja/ dengan nama datar untuk diedit."""
    try:
        from PIL import Image
    except ImportError:
        print("  Pillow belum terpasang (Termux: pkg install python-pillow). Pemindaian butuh Pillow untuk membaca ukuran.")
        return 0
    d, kerja, fd = _gbr_dir(pr)
    os.makedirs(kerja, exist_ok=True)
    lama = {e["file"]: e for e in _muat_daftar_gambar(pr)}
    folder = FOLDER_GAMBAR_ENGINE[pr.engine] if pr.engine in FOLDER_GAMBAR_ENGINE else (".",)
    daftar = []
    for rel_f in folder:
        fa = pr.root
        for bag in ([] if rel_f == "." else rel_f.split("/")):
            fa = ci(fa, bag) if fa else None
        if not fa or not os.path.isdir(fa):
            continue
        for r, _, fs in os.walk(fa):
            for f in sorted(fs):
                if not f.lower().endswith(EKSTENSI_GAMBAR):
                    continue
                full = os.path.join(r, f)
                rel = os.path.relpath(full, pr.root).replace("\\", "/")
                try:
                    with Image.open(full) as im:
                        uk = list(im.size)
                except Exception:
                    continue
                e = lama.get(rel, {})
                daftar.append({"file": rel, "ukuran_asli": uk, "ada_teks": e.get("ada_teks"), "status": e.get("status", "belum_edit"),
                               "mtime_asli": os.path.getmtime(full), "bytes": os.path.getsize(full)})
    if not daftar:
        print("  Tidak ada gambar ditemukan di folder yang dikenali untuk engine ini.")
        return 0
    total = sum(e["bytes"] for e in daftar)
    simpan_json(fd, {"gambar": daftar})
    rata = (round(sum(e["ukuran_asli"][0] for e in daftar) / len(daftar)), round(sum(e["ukuran_asli"][1] for e in daftar) / len(daftar)))
    print(f"  {len(daftar)} gambar dipindai ({total / 1048576:.0f} MB), ukuran rata-rata {rata[0]}x{rata[1]}.")
    print(f"  Daftar: {fd}")
    salin = salin_ke_kerja
    if salin and total > 150 * 1048576:
        salin = tanya(f"Salin SEMUA ke kerja/ ({total / 1048576:.0f} MB, makan memori HP)? y = semua | n = hanya daftar (salin yang perlu dengan opsi 5)", "n").lower().startswith("y")
    n = 0
    if salin:
        for e in daftar:
            tj = os.path.join(kerja, _nama_datar(e["file"]))
            if not os.path.exists(tj):
                shutil.copy2(os.path.join(pr.root, *e["file"].split("/")), tj)
                n += 1
        print(f"  {n} gambar disalin ke {kerja}  (nama datar: data__bgimage__title.png)")
    return len(daftar)


def salin_gambar_pilihan(pr):
    daftar = _muat_daftar_gambar(pr)
    if not daftar:
        print("  Belum ada daftar. Pindai dulu (opsi 1).")
        return
    kata = tanya("Cari nama/jalur gambar (mis. title, cg01, bgimage)", "").strip().lower()
    if not kata:
        return
    _, kerja, _ = _gbr_dir(pr)
    os.makedirs(kerja, exist_ok=True)
    n = 0
    for e in daftar:
        if kata in e["file"].lower():
            tj = os.path.join(kerja, _nama_datar(e["file"]))
            if not os.path.exists(tj):
                shutil.copy2(os.path.join(pr.root, *e["file"].split("/")), tj)
                n += 1
    print(f"  {n} gambar disalin ke {kerja}.")


def auto_pad_semua(pr):
    """Gambar di kerja/ yang sudah diedit (lebih baru dari aslinya) disesuaikan ke ukuran asli lalu ditaruh di gambar/<jalur asli>,
    folder yang dipakai Inject. Yang tidak diedit diabaikan (tidak perlu disalin balik)."""
    try:
        from PIL import Image
    except ImportError:
        print("  Pillow belum terpasang (Termux: pkg install python-pillow).")
        return 0
    d, kerja, fd = _gbr_dir(pr)
    daftar = _muat_daftar_gambar(pr)
    if not daftar:
        print("  Belum ada daftar.json. Pindai dulu (opsi 1).")
        return 0
    mode = SET.get("gambar_ukuran", "pad")
    mode_pakai = "pad" if mode in ("otomatis", "mati") else mode
    n = skip = 0
    import tempfile
    tmp = tempfile.mkdtemp(prefix="pad_")
    for e in daftar:
        kp = os.path.join(kerja, _nama_datar(e["file"]))
        if not os.path.exists(kp) or os.path.getmtime(kp) <= e.get("mtime_asli", 0) + 1:
            continue
        try:
            tw, th = e["ukuran_asli"]
            tujuan = os.path.join(folder_gambar(pr), *e["file"].split("/"))
            os.makedirs(os.path.dirname(tujuan), exist_ok=True)
            with Image.open(kp) as im:
                im.load()
                jpeg = e["file"].lower().endswith((".jpg", ".jpeg"))
                if im.size == (tw, th):
                    hasil = im
                else:
                    hasil = sesuaikan_ukuran(im, tw, th, mode_pakai, jpeg=jpeg)
                if jpeg:
                    hasil.convert("RGB").save(tujuan, "JPEG", quality=95)
                elif e["file"].lower().endswith(".webp"):
                    hasil.save(tujuan, "WEBP")
                else:
                    hasil.save(tujuan, "PNG")
            e["status"] = "selesai"
            n += 1
        except Exception as ex:
            print(f"  [!] {e['file']}: {ex}")
            skip += 1
    shutil.rmtree(tmp, ignore_errors=True)
    simpan_json(fd, {"gambar": daftar})
    print(f"  Auto-{mode_pakai}: {n} gambar diedit dipakai ({skip} gagal). Hasil di {folder_gambar(pr)}  -> jalankan Inject (menu 3 / opsi 3 di sini).")
    return n


KET_GAMBAR = {
    "pad": "Mode pad: gambar dipasang utuh di tengah, sisanya bingkai transparan (tanpa melar, tanpa potong).",
    "crop": "Mode crop: gambar dibesarkan lalu dipotong di tengah agar pas.",
    "resize": "Mode resize: dipaksa ke ukuran asli (bisa melar).",
    "otomatis": "Mode otomatis: disamakan hanya bila rasio sama; selain itu hanya peringatan.",
    "mati": "Ukuran gambar tidak diubah (hanya format PNG yang diperiksa).",
}


# ==========================================================
# TEKS DI GAMBAR: Gemini Vision menemukan tulisan -> dihapus -> diganti terjemahan
# ==========================================================
GBR_AI_FOLDER = re.compile(r"(?i)(^|/)(titles?\d*|pictures?|system|gui|ui|menu|logo|title|cg|bgimage|image|images|"
                           r"ev|event|tutorial|help|manual|button|btn|text|banner|interface)(/|$)")
GBR_AI_LEWATI = re.compile(r"(?i)(^|/)(characters?|faces?|sv_actors|sv_enemies|enemies|tilesets?|parallaxes|"
                           r"animations?|battlebacks\d*|fgimage|chara|sprites?|effects?|particles?)(/|$)")
FONT_GAMBAR = ("/system/fonts/Roboto-Bold.ttf", "/system/fonts/NotoSans-Bold.ttf", "/system/fonts/Roboto-Regular.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
               "C:/Windows/Fonts/arialbd.ttf", "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf")

PROMPT_GAMBAR = """Gambar ini berasal dari sebuah game. Temukan SEMUA tulisan yang dibaca pemain (judul, tombol, papan, catatan, menu).
Abaikan tulisan yang hanya hiasan tak terbaca, angka saja, atau logo perusahaan.
Terjemahkan setiap tulisan ke {tujuan} yang alami dan PENDEK (harus muat di tempat aslinya).{istilah}
Balas HANYA JSON berupa daftar, satu objek per blok tulisan:
[{{"box_2d": [ymin, xmin, ymax, xmax], "teks": "tulisan asli", "terjemahan": "terjemahan", "warna": "#rrggbb", "tepi": "#rrggbb atau kosong", "tebal": true, "arah": "mendatar"}}]
box_2d memakai skala 0-1000 dan harus mengurung tulisan itu saja. "warna" = warna huruf, "tepi" = warna garis tepi huruf bila ada.
"arah" = "menurun" bila tulisan asli ditulis vertikal dari atas ke bawah (gaya Jepang), selain itu "mendatar".
Bila tidak ada tulisan, balas []."""


def _font_gambar(ukuran):
    from PIL import ImageFont
    for p in ([SET.get("font_gambar")] if SET.get("font_gambar") else []) + list(FONT_GAMBAR):
        if p and os.path.exists(p):
            try:
                return ImageFont.truetype(p, ukuran)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size=ukuran)
    except TypeError:
        return ImageFont.load_default()


def _warna(h, cadang):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(h or "").strip())
    if not m:
        return cadang
    v = int(m.group(1), 16)
    return (v >> 16 & 255, v >> 8 & 255, v & 255)


def _kontras(c):
    return (0, 0, 0) if (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) > 140 else (255, 255, 255)


def _bungkus_px(draw, teks, font, lebar):
    baris = []
    for par in teks.split("\n"):
        kini = ""
        for kata in par.split(" "):
            coba = (kini + " " + kata).strip()
            if not kini or draw.textlength(coba, font=font) <= lebar:
                kini = coba
            else:
                baris.append(kini)
                kini = kata
        baris.append(kini)
    return baris


ARAH_TULISAN = {"mendatar": "Mendatar", "putar": "Mendatar diputar (dibaca dari atas)", "menurun": "Menurun (huruf ditumpuk)"}


def arah_bawaan(b):
    """Arah tulisan terjemahan bila belum dipilih: tulisan asli menurun (Jepang vertikal) -> tetap ditulis mendatar."""
    return "mendatar"


def _teks_pas(d, tl, lw, lh, satu_boleh=True):
    """Cari ukuran huruf terbesar agar tl muat di kotak lw x lh. -> (font, baris, tinggi_baris, jarak, total)"""
    uk = max(8, int(lh * 0.85))
    satu = satu_boleh and "\n" not in tl and lw > 3 * lh                    # kotak lebar: utamakan satu baris
    while True:
        f = _font_gambar(uk)
        baris = [tl] if satu else _bungkus_px(d, tl, f, lw)
        if satu and d.textlength(tl, font=f) > lw and uk <= max(8, int(lh * 0.5)):
            satu = False                                      # terlalu kecil bila satu baris: boleh dibungkus
            uk = max(8, int(lh * 0.85))
            continue
        tinggi_b = (f.getbbox("Ag")[3] - f.getbbox("Ag")[1]) if hasattr(f, "getbbox") else uk
        jarak = int(tinggi_b * 1.2)
        total = jarak * (len(baris) - 1) + tinggi_b
        if uk <= 8 or (total <= lh and all(d.textlength(x, font=f) <= lw for x in baris)):
            return f, baris, tinggi_b, jarak, total, uk
        uk -= 1


def _lapis_mendatar(lebar, tinggi, tl, warna, tepi):
    """Lapisan transparan lebar x tinggi berisi tl mendatar, di tengah."""
    from PIL import Image, ImageDraw
    lap = Image.new("RGBA", (max(1, lebar), max(1, tinggi)), (0, 0, 0, 0))
    d = ImageDraw.Draw(lap)
    lw, lh = lebar - 2, tinggi - 2
    f, baris, _tb, jarak, total, uk = _teks_pas(d, tl, lw, lh)
    y = (tinggi - total) // 2 - (f.getbbox("Ag")[1] if hasattr(f, "getbbox") else 0)
    sw = max(1, uk // 12) if tepi else 0
    for x in baris:
        w = d.textlength(x, font=f)
        d.text(((lebar - w) / 2, y), x, font=f, fill=warna + (255,), stroke_width=sw,
               stroke_fill=(tepi + (255,)) if tepi else None)
        y += jarak
    return lap


def _lapis_menurun(lebar, tinggi, tl, warna, tepi):
    """Huruf ditumpuk dari atas ke bawah; kata-kata jadi kolom dari kanan ke kiri (gaya tulisan Jepang)."""
    from PIL import Image, ImageDraw
    lap = Image.new("RGBA", (max(1, lebar), max(1, tinggi)), (0, 0, 0, 0))
    d = ImageDraw.Draw(lap)
    kata = [k for k in tl.replace("\n", " ").split(" ") if k] or [tl]
    uk = max(8, min(lebar, tinggi))
    while True:
        f = _font_gambar(uk)
        tinggi_h = int(uk * 1.05)
        lebar_h = max(d.textlength(c, font=f) for k in kata for c in k)
        maks_baris = max(1, tinggi // max(1, tinggi_h))
        kolom = []
        for k in kata:                                   # kata panjang dipecah ke beberapa kolom
            for i in range(0, len(k), maks_baris):
                kolom.append(k[i:i + maks_baris])
        lebar_k = lebar_h * 1.25
        if uk <= 8 or (len(kolom) * lebar_k <= lebar and max(len(k) for k in kolom) * tinggi_h <= tinggi):
            break
        uk -= 1
    sw = max(1, uk // 12) if tepi else 0
    total_w = len(kolom) * lebar_k
    x_kanan = (lebar + total_w) / 2
    for i, k in enumerate(kolom):
        cx = x_kanan - lebar_k * (i + 0.5)
        y = (tinggi - len(k) * tinggi_h) / 2
        for c in k:
            w = d.textlength(c, font=f)
            d.text((cx - w / 2, y), c, font=f, fill=warna + (255,), stroke_width=sw,
                   stroke_fill=(tepi + (255,)) if tepi else None)
            y += tinggi_h
    return lap


def _gambar_teks(kerja, kotak, tl, warna, tepi, arah="mendatar"):
    x0, y0, x1, y1 = kotak
    lebar, tinggi = x1 - x0, y1 - y0
    if arah == "putar":
        lap = _lapis_mendatar(tinggi, lebar, tl, warna, tepi).rotate(-90, expand=True)
    elif arah == "menurun":
        lap = _lapis_menurun(lebar, tinggi, tl, warna, tepi)
    else:
        lap = _lapis_mendatar(lebar, tinggi, tl, warna, tepi)
    kerja.alpha_composite(lap, (x0, y0))


def gambar_tulis_ulang(im, blok):
    """Hapus tulisan asli di setiap kotak lalu gambar terjemahannya. im: PIL Image -> Image baru (mode sama)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageStat
    mode = im.mode
    kerja = im.convert("RGBA")
    W, H = kerja.size
    for b in blok:
        try:
            y0, x0, y1, x1 = [float(v) for v in b["box_2d"]]
        except Exception:
            continue
        tl = str(b.get("terjemahan") or "").strip()
        if not tl or b.get("aktif") is False:
            continue
        x0, x1 = sorted((int(x0 * W / 1000), int(x1 * W / 1000)))
        y0, y1 = sorted((int(y0 * H / 1000), int(y1 * H / 1000)))
        pad = max(2, (y1 - y0) // 10)
        x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
        if x1 - x0 < 4 or y1 - y0 < 4:
            continue
        kotak = (x0, y0, x1, y1)
        reg = kerja.crop(kotak)
        alpha = reg.getchannel("A")
        transparan = sum(1 for a in alpha.getdata() if a < 128) / max(1, reg.width * reg.height)
        if transparan > 0.3:
            isi = Image.new("RGBA", reg.size, (0, 0, 0, 0))                       # tulisan di atas latar transparan
        else:
            # cincin di luar kotak = warna latar; seragam -> isi rata, ramai -> kaburkan
            luar = kerja.crop((max(0, x0 - 4), max(0, y0 - 4), min(W, x1 + 4), min(H, y1 + 4))).convert("RGB")
            st = ImageStat.Stat(luar)
            if max(st.stddev) < 28:
                isi = Image.new("RGBA", reg.size, tuple(int(v) for v in st.median) + (255,))
            else:
                r = max(4, (y1 - y0) // 2)
                isi = kerja.crop((max(0, x0 - r), max(0, y0 - r), min(W, x1 + r), min(H, y1 + r))).filter(
                    ImageFilter.GaussianBlur(r)).crop((x0 - max(0, x0 - r), y0 - max(0, y0 - r),
                                                       x0 - max(0, x0 - r) + reg.width, y0 - max(0, y0 - r) + reg.height))
            isi.putalpha(alpha)
        kerja.paste(isi, kotak)
        latar = tuple(int(v) for v in ImageStat.Stat(isi.convert("RGB")).median)
        warna = _warna(b.get("warna"), _kontras(latar))
        tepi = _warna(b.get("tepi"), None) if b.get("tepi") else None
        _gambar_teks(kerja, kotak, tl, warna, tepi, b.get("arah") or arah_bawaan(b))
    if mode in ("RGBA", "LA", "PA") or (mode == "P" and "transparency" in im.info):
        return kerja
    return kerja.convert("RGB") if mode != "L" else kerja.convert("L")


def _vision_palsu(gambar_bytes):
    """Mode uji: satu blok di tengah gambar."""
    return [{"box_2d": [400, 200, 600, 800], "teks": "テスト", "terjemahan": "Mulai permainan baru", "warna": "#ffffff"}]


def panggil_gemini_gambar(gambar_bytes, mime, prompt):
    """-> (daftar_blok | None, status). Hanya penyedia Gemini (punya kemampuan melihat gambar)."""
    if os.environ.get("PENERJEMAH_TES"):
        return _vision_palsu(gambar_bytes), "OK"
    import base64
    siapkan_kolam()
    b64 = base64.b64encode(gambar_bytes).decode("ascii")
    hindari = {"groq", "openrouter"}
    for _ in range(12):
        if BERHENTI.is_set():
            raise KeyboardInterrupt
        c, tunggu = KOLAM.pilih(hindari)
        if c is None:
            if tunggu is None:
                return None, "HABIS"
            BERHENTI.wait(min(tunggu, 5))
            continue
        try:
            JEDA.tunggu()
            cfg = {"temperature": 0.2, "maxOutputTokens": 4096, "responseMimeType": "application/json"}
            if "2.5" in c["model"] and "pro" not in c["model"]:
                cfg["thinkingConfig"] = {"thinkingBudget": 0}
            payload = {"generationConfig": cfg, "safetySettings": SAFETY,
                       "contents": [{"parts": [{"inline_data": {"mime_type": mime, "data": b64}}, {"text": prompt}]}]}
            if c["model"].startswith("gemma"):
                payload["generationConfig"].pop("responseMimeType", None)
            r = _http.post(f"{BASE_GEMINI}/models/{c['model']}:generateContent", json=payload,
                           headers={"x-goog-api-key": c["key"]}, timeout=120)
        except Exception:
            KOLAM.dingin(c, 10)
            continue
        finally:
            KOLAM.lepas(c)
        if r.status_code == 200:
            j = r.json()
            catat_pakai(c, (j.get("usageMetadata") or {}).get("totalTokenCount"))
            try:
                teks = "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"] if not p.get("thought"))
                m = re.search(r"\[.*\]", teks, re.S)
                data = json.loads(m.group(0)) if m else []
                KOLAM.sukses(c)
                return [x for x in data if isinstance(x, dict)], "OK"
            except Exception:
                KOLAM.dingin(c, 5)
                continue
        low = r.text.lower()
        if r.status_code == 429 and any(x in low for x in ("perday", "per day", "daily", "limit: 0")):
            KOLAM.matikan(c)
        elif r.status_code in (400, 404) and ("image" in low or "modality" in low or "not supported" in low):
            KOLAM.matikan(c)                                   # model ini tidak bisa melihat gambar
        elif r.status_code in (401, 403):
            KOLAM.matikan_key(c)
        else:
            KOLAM.dingin(c, tunggu_dari(low) or 20)
    return None, "GAGAL"


def _istilah_gambar(pr):
    try:
        g = [b.strip() for b in _baca(pr.file_glos, encoding="utf-8-sig").splitlines() if "=" in b or "->" in b]
    except Exception:
        g = []
    if not g:
        return ""
    return "\nPakai istilah/nama ini secara konsisten:\n" + "\n".join(g[:40])


# ---------- Terjemahkan gambar: pilih folder -> pindai (AI) -> cek & edit -> buat ----------
def _gbr_w_file(pr):
    return os.path.join(_gbr_dir(pr)[0], "wizard.json")


def gbr_status(pr):
    f = _gbr_w_file(pr)
    try:
        st = baca_json(f) if os.path.exists(f) else {}
    except Exception:
        st = {}
    st.setdefault("folder", None)
    st.setdefault("hasil", {})
    return st


def gbr_simpan(pr, st):
    simpan_json(_gbr_w_file(pr), st)


def gbr_saran(folder):
    """Folder yang biasanya berisi gambar bertulisan."""
    f = folder.replace(PEMISAH_ARSIP, "/")
    return bool(GBR_AI_FOLDER.search(f)) and not GBR_AI_LEWATI.search(f)


def _gbr_semua(pr):
    """Semua gambar yang bisa diterjemahkan (berkas lepas + isi arsip RPA/RGSS). -> {folder: [rel, ...]}"""
    akar = _jelajah_akar(pr)
    out = {}
    for r, ds, fs in os.walk(akar):
        ds[:] = sorted(d for d in ds if not d.startswith(".") and d not in ("_asli", "_kerja", "__pycache__", "_android"))
        for f in sorted(fs):
            full = os.path.join(r, f)
            rel = os.path.relpath(full, akar).replace(os.sep, "/")
            j = jelajah_jenis(f)
            if j == "gambar" and not f.lower().endswith((".ico",)):
                out.setdefault(os.path.dirname(rel), []).append(rel)
            elif j == "arsip" and _tanda_arsip(full):
                try:
                    a = _arsip_j(full)
                except Exception:
                    continue
                if a.jenis not in ("RPA", "RGSS"):
                    continue
                for nama in sorted(a.isi):
                    if jelajah_jenis(nama) == "gambar":
                        d = nama.rsplit("/", 1)[0] if "/" in nama else ""
                        out.setdefault(rel + PEMISAH_ARSIP + d, []).append(rel + PEMISAH_ARSIP + nama)
    return out


def gbr_folder_daftar(pr):
    """Folder gambar untuk dipilih. -> [{"folder", "jumlah", "saran", "contoh": [rel x3], "dipindai", "bertulisan"}]"""
    st = gbr_status(pr)
    hasil = st["hasil"]
    out = []
    for d, fs in _gbr_semua(pr).items():
        out.append({"folder": d, "jumlah": len(fs), "saran": gbr_saran(d), "contoh": fs[:3],
                    "dipindai": sum(1 for f in fs if f in hasil),
                    "bertulisan": sum(1 for f in fs if hasil.get(f, {}).get("status") == "teks")})
    out.sort(key=lambda x: (not x["saran"], x["folder"].lower()))
    return out


def gbr_pilih_otomatis(pr):
    return [x["folder"] for x in gbr_folder_daftar(pr) if x["saran"]]


def _gbr_buka(pr, rel):
    """-> (bytes asli, hasil jelajah_urai) untuk gambar game."""
    asli = jelajah_data(pr, rel)
    h = jelajah_urai(pr, rel.rsplit("/", 1)[-1].split(PEMISAH_ARSIP)[-1], asli)
    if h.get("gambar") is None:
        raise ValueError(h.get("catatan") or "bukan gambar yang terbaca")
    return asli, h


def _gbr_rapikan(blok):
    out = []
    for b in blok or []:
        try:
            box = [float(v) for v in b["box_2d"]][:4]
        except Exception:
            continue
        if len(box) != 4:
            continue
        menurun = str(b.get("arah", "")).lower() in ("menurun", "vertikal", "vertical")
        tl = str(b.get("terjemahan") or "").strip()
        out.append({"box_2d": box, "teks": str(b.get("teks") or ""), "terjemahan": tl, "tl_ai": tl,
                    "warna": b.get("warna"), "tepi": b.get("tepi"), "tebal": b.get("tebal", True),
                    "asli_menurun": menurun, "arah": "mendatar", "aktif": bool(tl)})
    return out


def gbr_pindai(pr, folder=None, file=None, ulang=False):
    """Kirim gambar ke AI untuk dibaca tulisannya + diterjemahkan. Gambar BELUM diubah.
    folder: daftar folder (None = pilihan terakhir / otomatis); file: daftar rel tertentu. -> jumlah gambar bertulisan baru"""
    try:
        from PIL import Image
    except ImportError:
        print("  Pillow belum terpasang (Termux: pkg install python-pillow).")
        return 0
    st = gbr_status(pr)
    semua = _gbr_semua(pr)
    if file is None:
        if folder is None:
            folder = st.get("folder") or gbr_pilih_otomatis(pr)
        st["folder"] = list(folder)
        file = [f for d in folder for f in semua.get(d, [])]
    calon = [f for f in file if ulang or f not in st["hasil"] or st["hasil"][f].get("status") == "gagal"]
    gbr_simpan(pr, st)
    if not calon:
        print("  Semua gambar terpilih sudah dipindai. Lanjut ke Cek & edit.")
        return 0
    print(f"  {len(calon)} gambar dipindai AI (1 permintaan per gambar). Gambar belum diubah sampai kamu menekan Buat.")
    prompt = PROMPT_GAMBAR.format(istilah=_istilah_gambar(pr), tujuan=nama_tujuan())
    bar = Progres("Pindai tulisan", len(calon), len(calon))
    bar.mulai()
    n_teks = 0
    try:
        for i, rel in enumerate(calon, 1):
            try:
                asli, h = _gbr_buka(pr, rel)
                im = h["gambar"]
                if min(im.size) < 24:
                    st["hasil"][rel] = {"status": "kosong", "blok": [], "ukuran": list(im.size)}
                    bar.tambah(ok=1)
                    continue
                kirim = im.convert("RGB")
                if max(kirim.size) > 1536:
                    kirim.thumbnail((1536, 1536))
                buf = io.BytesIO()
                kirim.save(buf, "JPEG", quality=88)
                blok, status = panggil_gemini_gambar(buf.getvalue(), "image/jpeg", prompt)
                if blok is None:
                    print(f"  [!] AI gambar tidak tersedia ({status}). Perlu key Gemini dengan kuota tersisa. "
                          f"Jalankan lagi nanti untuk melanjutkan; yang sudah dipindai tersimpan.")
                    break
                blok = _gbr_rapikan(blok)
                lama = st["hasil"].get(rel, {})
                st["hasil"][rel] = {"status": "teks" if blok else "kosong", "blok": blok, "ukuran": list(im.size),
                                    "lewati": False, "dibuat": False, "tertulis": bool(lama.get("tertulis")),
                                    "waktu": int(time.time())}
                if blok:
                    n_teks += 1
                    print(f"  [{i}/{len(calon)}] {rel}: " + " | ".join(f"{b['teks']} -> {b['terjemahan']}" for b in blok)[:160])
                else:
                    print(f"  [{i}/{len(calon)}] {rel}: tidak ada tulisan")
            except KeyboardInterrupt:
                raise
            except Exception as ex:
                st["hasil"][rel] = {"status": "gagal", "blok": [], "galat": str(ex)}
                print(f"  [!] {rel}: {ex}")
            bar.tambah(ok=1)
            gbr_simpan(pr, st)
    finally:
        gbr_simpan(pr, st)
        bar.selesai()
    total = sum(1 for v in st["hasil"].values() if v.get("status") == "teks")
    print(f"  Selesai: {n_teks} gambar bertulisan ditemukan (total {total}). Cek & edit terjemahannya, lalu Buat gambar.")
    return n_teks


def gbr_daftar(pr):
    """Gambar bertulisan untuk dicek, dikelompokkan per folder (urut nama)."""
    st = gbr_status(pr)
    out = []
    for rel, v in sorted(st["hasil"].items()):
        if v.get("status") != "teks":
            continue
        out.append({"rel": rel, "folder": rel.rsplit("/", 1)[0] if "/" in rel else "", "blok": v["blok"],
                    "ukuran": v.get("ukuran"), "lewati": bool(v.get("lewati")), "dibuat": bool(v.get("dibuat")),
                    "siap": not v.get("lewati") and any(b.get("aktif") and b.get("terjemahan") for b in v["blok"])})
    kosong = sum(1 for v in st["hasil"].values() if v.get("status") == "kosong")
    gagal = sum(1 for v in st["hasil"].values() if v.get("status") == "gagal")
    return {"gambar": out, "kosong": kosong, "gagal": gagal, "folder": st.get("folder")}


def gbr_ubah(pr, rel, i=None, terjemahan=None, aktif=None, arah=None, lewati=None):
    """Ubah satu tulisan (i) atau satu gambar (lewati). Mengubah = gambar perlu dibuat ulang."""
    st = gbr_status(pr)
    v = st["hasil"].get(rel)
    if not v:
        raise ValueError("gambar belum dipindai")
    if lewati is not None:
        v["lewati"] = bool(lewati)
    if i is not None:
        b = v["blok"][int(i)]
        if terjemahan is not None:
            b["terjemahan"] = str(terjemahan).strip()
        if aktif is not None:
            b["aktif"] = bool(aktif)
        if arah is not None:
            if arah not in ARAH_TULISAN:
                raise ValueError("arah tidak dikenal")
            b["arah"] = arah
    v["dibuat"] = False
    gbr_simpan(pr, st)
    return v


def gbr_render(pr, rel, maks=None):
    """Gambar hasil (PIL) dari data terkini; maks = batas sisi untuk pratinjau."""
    st = gbr_status(pr)
    v = st["hasil"].get(rel)
    if not v:
        raise ValueError("gambar belum dipindai")
    _, h = _gbr_buka(pr, rel)
    im = h["gambar"]
    hasil = gambar_tulis_ulang(im, v["blok"]) if not v.get("lewati") else im
    if maks and max(hasil.size) > maks:
        hasil = hasil.copy()
        hasil.thumbnail((maks, maks))
    return hasil, h["gambar"]


def _gbr_sidik(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()
    except OSError:
        return None


def gbr_buat(pr, rel_pilih=None):
    """Tulis gambar hasil (format asli game) ke folder gambar pengganti; dipasang saat Inject. -> jumlah dibuat"""
    st = gbr_status(pr)
    n = n_hapus = n_manual = 0
    for rel, v in sorted(st["hasil"].items()):
        if v.get("status") != "teks" or (rel_pilih and rel not in rel_pilih):
            continue
        tujuan = os.path.join(folder_gambar(pr), *jelajah_tujuan_ganti(pr, rel).split("/"))
        pakai = not v.get("lewati") and any(b.get("aktif") and b.get("terjemahan") for b in v["blok"])
        # file pengganti yang ditaruh/diubah sendiri oleh pengguna (atau lewat Penjelajah › Ganti) tidak disentuh
        manual = os.path.isfile(tujuan) and (not v.get("tertulis") or (v.get("sidik") and v["sidik"] != _gbr_sidik(tujuan)))
        if manual:
            print(f"  [Gambar] {rel}: file pengganti sudah kamu ubah/taruh sendiri, tidak ditimpa. Hapus file itu bila ingin dibuat ulang.")
            v["dibuat"] = False
            n_manual += 1
            continue
        if not pakai:
            if v.get("tertulis") and os.path.isfile(tujuan):
                os.remove(tujuan)
                n_hapus += 1
            v["dibuat"] = v["tertulis"] = False
            v.pop("sidik", None)
            continue
        if v.get("dibuat") and os.path.isfile(tujuan):
            continue
        try:
            asli, h = _gbr_buka(pr, rel)
            data = kode_format_asli(pr, asli, h, gambar_tulis_ulang(h["gambar"], v["blok"]))
            os.makedirs(os.path.dirname(tujuan), exist_ok=True)
            tulis_atomik(tujuan, data)
            v["dibuat"] = v["tertulis"] = True
            v["sidik"] = hashlib.sha1(data).hexdigest()
            n += 1
        except Exception as ex:
            print(f"  [!] {rel}: {ex}")
    gbr_simpan(pr, st)
    print(f"  {n} gambar dibuat" + (f", {n_hapus} pengganti lama dihapus (dilewati)" if n_hapus else "") +
          (f", {n_manual} dilewati karena sudah kamu ganti sendiri" if n_manual else "") +
          f". Hasil di {folder_gambar(pr)}; dipasang ke game saat Inject.")
    return n


def gambar_ai(pr, kata=None, maks=None):
    """Sekali jalan: pilih otomatis (atau kata kunci nama file) -> pindai -> langsung buat. -> jumlah gambar dibuat"""
    st = gbr_status(pr)
    semua = _gbr_semua(pr)
    kata = (kata or "").strip().lower()
    if kata:
        file = [f for fs in semua.values() for f in fs if kata in f.lower()]
    else:
        file = [f for d in (st.get("folder") or gbr_pilih_otomatis(pr)) for f in semua.get(d, [])]
    if maks:
        file = file[:int(maks)]
    if not file:
        print("  Tidak ada gambar di folder judul/gambar/sistem. Pilih folder sendiri di menu Terjemahkan gambar.")
        return 0
    gbr_pindai(pr, file=file)
    st = gbr_status(pr)
    baru = [f for f in file if st["hasil"].get(f, {}).get("status") == "teks" and not st["hasil"][f].get("dibuat")]
    if not baru:
        print("  Tidak ada gambar baru yang perlu dibuat.")
        return 0
    return gbr_buat(pr, set(baru))


def aksi_gambar(pr):
    """Menu teks: pilih folder (nomor, bisa beberapa) -> pindai -> cek & edit -> buat."""
    while True:
        d = gbr_daftar(pr)
        siap = sum(1 for g in d["gambar"] if g["siap"])
        UI.menu("Terjemahkan gambar", [(None, [
            ("1", "Pilih folder (otomatis atau sendiri, bisa beberapa)"),
            ("2", "Pindai tulisan dengan AI (gambar belum diubah)"),
            ("3", f"Cek & edit hasil ({len(d['gambar'])} gambar bertulisan)"),
            ("4", f"Buat gambar ({siap} siap)"),
            ("5", "Masukkan ke game (Inject)"),
            ("6", f"Mode ukuran gambar pengganti: {SET.get('gambar_ukuran', 'pad')}"),
            ("0", "Kembali")])], status=[f"Folder dipilih: {', '.join(d['folder'] or []) or '(otomatis)'}"])
        p = tanya("Pilih", "0")
        if p == "0":
            return
        if p == "1":
            fl = gbr_folder_daftar(pr)
            for i, x in enumerate(fl, 1):
                print(f"  {i:3}. {'*' if x['saran'] else ' '} {x['folder'] or '(folder game)'}  ({x['jumlah']} gambar)")
            print("  * = disarankan (biasanya bertulisan)")
            j = tanya("Nomor folder, pisahkan koma (mis. 1,3,4) | Enter = otomatis", "").strip()
            if j:
                pil = [fl[int(x) - 1]["folder"] for x in re.split(r"[,\s]+", j) if x.isdigit() and 0 < int(x) <= len(fl)]
            else:
                pil = [x["folder"] for x in fl if x["saran"]]
            st = gbr_status(pr)
            st["folder"] = pil
            gbr_simpan(pr, st)
            print(f"  {len(pil)} folder dipilih.")
        elif p == "2":
            gbr_pindai(pr)
        elif p == "3":
            for gi, g in enumerate(d["gambar"], 1):
                print(f"\n  [{gi}] {g['rel']}" + ("  (dilewati)" if g["lewati"] else ""))
                for bi, b in enumerate(g["blok"], 1):
                    print(f"      {bi}. {'✓' if b['aktif'] else '✗'} {b['teks']}  ->  {b['terjemahan']}  [{b.get('arah', 'mendatar')}]")
            j = tanya("Ubah: nomor gambar.nomor tulisan (mis. 2.1) | L<n> = lewati/pakai gambar | Enter = kembali", "").strip()
            m = re.fullmatch(r"(\d+)\.(\d+)", j)
            if m:
                g = d["gambar"][int(m.group(1)) - 1]
                bi = int(m.group(2)) - 1
                tl = tanya("Terjemahan baru (- = biarkan tulisan asli, Enter = tetap)", "").strip()
                arah = tanya("Arah: 1 mendatar | 2 diputar | 3 menurun | Enter = tetap", "").strip()
                gbr_ubah(pr, g["rel"], bi, terjemahan=None if not tl or tl == "-" else tl, aktif=False if tl == "-" else (True if tl else None),
                         arah={"1": "mendatar", "2": "putar", "3": "menurun"}.get(arah))
            elif re.fullmatch(r"[lL]\d+", j):
                g = d["gambar"][int(j[1:]) - 1]
                gbr_ubah(pr, g["rel"], lewati=not g["lewati"])
        elif p == "4":
            gbr_buat(pr)
        elif p == "5":
            aksi_inject(pr)
        elif p == "6":
            urut = ["pad", "crop", "resize", "otomatis", "mati"]
            SET["gambar_ukuran"] = urut[(urut.index(SET["gambar_ukuran"]) + 1) % len(urut)] if SET["gambar_ukuran"] in urut else "pad"
            simpan_pengaturan()
            print(KET_GAMBAR[SET["gambar_ukuran"]])


# ==========================================================
# ANALISIS AWAL: ringkasan cerita + tokoh (nama terkunci, gaya bicara per tokoh)
# ==========================================================
def file_ringkas(pr):
    return os.path.join(pr.kerja, "ringkasan.txt")


_RE_TOKOH = re.compile(r"^\s*[-*•]?\s*(.+?)\s*(?:->|=>|=)\s*(.+?)\s*$")


def baca_ringkasan(pr):
    """-> (cerita:str, tokoh:[(asli, latin, sisa)]). 'latin' = '=' berarti nama dipertahankan persis seperti aslinya."""
    f = file_ringkas(pr)
    if not os.path.exists(f):
        return "", []
    cerita, tokoh, di_tokoh = [], [], False
    for b in _baca(f, encoding="utf-8-sig").splitlines():
        if re.match(r"^\s*TOKOH\s*:?\s*$", b, re.I):
            di_tokoh = True
            continue
        if not di_tokoh:
            if b.strip():
                cerita.append(b.strip())
            continue
        m = _RE_TOKOH.match(b)
        if not m or b.strip().startswith("#"):
            continue
        asli, sisa = m.group(1).strip(), m.group(2).strip()
        latin, _, rest = sisa.partition("|")
        latin = latin.strip()
        if asli and latin:
            tokoh.append((asli, latin, rest.strip()))
    return "\n".join(cerita), tokoh


def tulis_ringkasan(pr, cerita, tokoh):
    with open(file_ringkas(pr), "w", encoding="utf-8") as f:
        f.write(cerita.strip() + "\n\nTOKOH:\n")
        for asli, latin, sisa in tokoh:
            f.write(f"{asli} -> {latin}" + (f" | {sisa}" if sisa else "") + "\n")


def tokoh_relevan(teks, tokoh, pembicara=(), maks=12):
    """Hanya tokoh yang namanya MUNCUL di batch (atau jadi pembicara) yang dikirim ke AI."""
    out = []
    pem = {p for p in pembicara if p}
    for asli, latin, sisa in tokoh:
        if asli in teks or asli in pem:
            nama = asli if latin == "=" else latin
            out.append(f"{asli} -> {nama}" + (f" | {sisa}" if sisa else "") + (" (nama tidak diubah)" if latin == "=" else ""))
            if len(out) >= maks:
                break
    return out


_AWAL, _AKHIR = "# >>> otomatis dari analisis cerita (boleh diedit; baris di luar blok ini tidak disentuh)", "# <<< akhir blok analisis"


def tulis_istilah_tokoh(pr, tokoh):
    """Nama tokoh -> istilah wajib (terkunci). Menggantikan blok otomatis lama; istilah manual lain tidak disentuh."""
    f = file_istilah(pr)
    teks = _baca(f, encoding="utf-8-sig") if os.path.exists(f) else ""
    teks = re.sub(re.escape(_AWAL) + r".*?" + re.escape(_AKHIR) + r"\n?", "", teks, flags=re.S)
    manual = {b.split("=", 1)[0].strip() for b in teks.splitlines() if "=" in b and not b.lstrip().startswith("#")}
    baris = [f"{a} = {a if l == '=' else l}" for a, l, _ in tokoh if a not in manual and len(a) >= 2 and "\n" not in a]
    if baris:
        teks = teks.rstrip("\n") + ("\n\n" if teks.strip() else "") + _AWAL + "\n" + "\n".join(baris) + "\n" + _AKHIR + "\n"
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(teks)
    return len(baris)


def _sampel_naskah(entries, bahasa, n_maks=16000):
    sampel = []
    for i, e in enumerate(entries):
        o = e["original"].replace("\n", " ").strip()
        if not o or not HURUF.search(o):
            continue
        if SET["saring_bahasa"] and bahasa in ("Jepang", "Inggris", "Spanyol") and deteksi_bahasa_teks(o) not in (bahasa, "?"):
            continue
        if e.get("kind") in ("nama", "database") or i < 100 or i % 7 == 0:
            pem = f"({e['pembicara']}) " if e.get("pembicara") else ""
            sampel.append(f"[{e.get('kind', '')}] {pem}{o[:110]}")
    return "\n".join(sampel)[:n_maks]


def _urai_balasan_analisis(teks):
    """Ambil CERITA/HUBUNGAN dan TOKOH dari balasan AI. -> (cerita, tokoh) atau (None, None) bila bentuknya tak dikenali."""
    teks = re.sub(r"```\w*", "", teks).strip()
    if not re.search(r"^\s*TOKOH\s*:?\s*$", teks, re.I | re.M):
        return None, None
    awal, sisa = re.split(r"(?im)^\s*TOKOH\s*:?\s*$", teks, maxsplit=1)
    tokoh = []
    for b in sisa.splitlines():
        m = _RE_TOKOH.match(b)
        if not m:
            continue
        asli, rest = m.group(1).strip(), m.group(2).strip()
        latin, _, ket = rest.partition("|")
        if asli and latin.strip():
            tokoh.append((asli, latin.strip(), ket.strip()))
    cerita = "\n".join(x.strip() for x in awal.splitlines() if x.strip())
    return (cerita, tokoh) if (cerita or tokoh) else (None, None)


def analisis_awal(pr, entries, bahasa, mode="tanya"):
    """Satu kali per game: ringkasan cerita + daftar tokoh (ringkasan.txt). Nama tokoh jadi istilah wajib.
    mode: 'tanya' (tunjukkan hasil, tawarkan edit) | 'otomatis' (langsung pakai). -> True bila ringkasan.txt dibuat."""
    if mode == "tanya" and sys.stdin.isatty() and not os.environ.get("PENERJEMAH_TES"):
        pil = tanya("Analisis awal cerita & tokoh (1 request AI, membuat ringkasan.txt + nama terkunci). "
                    "y = jalankan | n = lewati kali ini | t = jangan tanya lagi (matikan)", "y").lower()
        if pil.startswith("t"):
            SET["analisis_awal"] = "mati"
            simpan_pengaturan()
            print("Analisis awal dimatikan (bisa dinyalakan lagi di pengaturan 18).")
            return False
        if not pil.startswith("y"):
            print("Analisis awal dilewati kali ini.")
            return False
    print("Analisis awal: membaca cuplikan naskah untuk ringkasan cerita & tokoh (1 request)...")
    ringkasan = _sampel_naskah(entries, bahasa)
    if not ringkasan:
        print("[Info] Tidak ada teks untuk dianalisis.")
        return False
    prompt = (f"Dari cuplikan naskah game berbahasa {bahasa} ini, buat berkas analisis PADAT dengan format PERSIS:\n"
              "CERITA: 3-5 kalimat ringkasan cerita dan nuansanya (bahasa Indonesia)\n"
              "HUBUNGAN: 1-4 baris hubungan antar tokoh (siapa memanggil siapa dengan sebutan apa: Kakak, Tuan, -senpai) "
              f"dan istilah khusus yang berulang beserta padanannya dalam {nama_tujuan()}\n"
              "TOKOH:\n"
              "nama asli -> penulisan Latin (Romaji Hepburn tanpa makron, JANGAN diartikan: 桜 -> Sakura) | gender | panggilan & gaya bicara (aku-kamu / gue-lo / formal; sifat singkat)\n"
              "(satu baris per tokoh bernama, maks 25. Bila nama sebaiknya dipertahankan persis, tulis '=' sebagai penulisan Latin.)\n"
              "Tanpa basa-basi, tanpa markdown.\n\n" + ringkasan)
    teks, label, st = panggil_ai(prompt, suhu=0.2)
    if st != "OK":
        print("[Info] Analisis awal dilewati (AI tidak tersedia). Glosarium biasa dipakai.")
        return False
    cerita, tokoh = _urai_balasan_analisis(teks)
    if cerita is None:
        print("[Info] Balasan analisis tak terbaca; dilewati. Glosarium biasa dipakai.")
        return False
    if os.path.exists(file_ringkas(pr)):
        shutil.copy2(file_ringkas(pr), file_ringkas(pr) + ".bak")
    tulis_ringkasan(pr, cerita, tokoh)
    print(f"Analisis disimpan ({label}): {len(tokoh)} tokoh. Berkas: {file_ringkas(pr)}")
    if mode == "tanya" and sys.stdin.isatty() and not os.environ.get("PENERJEMAH_TES"):
        print("\n" + cerita[:600])
        for a, l, k in tokoh[:15]:
            print(f"  {a} -> {'(tetap)' if l == '=' else l}" + (f" | {k[:60]}" if k else ""))
        if len(tokoh) > 15:
            print(f"  ... dan {len(tokoh) - 15} tokoh lain (lihat berkas)")
        print("Nama tokoh di sini akan DIKUNCI sebagai istilah wajib. Tulis 'Nama = =' untuk membiarkan nama persis seperti asli.")
        pil = tanya("y = pakai | e = saya edit dulu di berkas lalu Enter | n = abaikan analisis", "y").lower()
        if pil.startswith("n"):
            tulis_ringkasan(pr, "CERITA: -", [])
            print("Analisis diabaikan (tidak dipakai).")
            return True
        if pil.startswith("e"):
            print(f"Edit berkas ini (mis. lewat pengelola file / editor), simpan, lalu kembali ke sini:\n  {file_ringkas(pr)}")
            tanya("Tekan Enter bila sudah selesai")
            cerita, tokoh = baca_ringkasan(pr)
    tulis_istilah_tokoh(pr, tokoh)
    return True


def revisi_analisis(pr, entries, ids, bahasa):
    """Dipanggil sekali saat progres ~15%: perbarui ringkasan dengan cuplikan terjemahan yang sudah jadi.
    Penulisan Latin tokoh yang sudah ada TIDAK diubah (terkunci); tokoh baru ditambah; gender/gaya & cerita diperbarui.
    -> (cerita, tokoh) baru, atau None bila gagal."""
    cerita0, tokoh0 = baca_ringkasan(pr)
    if not ids or (not cerita0 and not tokoh0) or cerita0.strip() == "CERITA: -":
        return None
    pilih = ids if len(ids) <= 40 else [ids[k * len(ids) // 40] for k in range(40)]
    contoh = "\n".join(f"{entries[i]['original'].replace(chr(10), ' ')[:90]} => {entries[i]['translation'].replace(chr(10), ' ')[:90]}"
                       for i in pilih if entries[i].get("translation"))
    cur = _baca(file_ringkas(pr), encoding="utf-8-sig")
    prompt = ("Berikut analisis cerita/tokoh awal sebuah game, lalu cuplikan terjemahan yang sudah jadi (asli => terjemahan).\n"
              "Perbarui analisisnya: tambahkan tokoh bernama yang BARU muncul, koreksi gender / panggilan / gaya bicara bila cuplikan "
              "menunjukkan hal berbeda, dan perbarui CERITA/HUBUNGAN. Jangan hapus tokoh yang ada. "
              "Balas HANYA berkas lengkap dengan format yang sama (CERITA/HUBUNGAN lalu 'TOKOH:' dan baris 'asli -> Latin | gender | gaya').\n\n"
              f"=== ANALISIS SAAT INI ===\n{cur}\n\n=== CUPLIKAN TERJEMAHAN ===\n{contoh}")
    teks, label, st = panggil_ai(prompt, suhu=0.2)
    if st != "OK":
        return None
    cerita1, tokoh1 = _urai_balasan_analisis(teks)
    if cerita1 is None:
        return None
    lama = {a: (l, k) for a, l, k in tokoh0}
    gabung, terlihat = [], set()
    for a, l, k in tokoh1:
        if a in lama:
            gabung.append((a, lama[a][0], k or lama[a][1]))      # penulisan Latin lama dikunci
        else:
            gabung.append((a, l, k))
        terlihat.add(a)
    gabung += [(a, l, k) for a, (l, k) in lama.items() if a not in terlihat]
    shutil.copy2(file_ringkas(pr), file_ringkas(pr) + ".bak")
    tulis_ringkasan(pr, cerita1 or cerita0, gabung)
    tulis_istilah_tokoh(pr, gabung)
    return (cerita1 or cerita0), gabung


# ==========================================================
# UKURAN KOTAK DIALOG RPG MAKER: dibaca dari file game (layar, font, plugin) lalu diukur per piksel
# ==========================================================
class Px(int):
    """Lebar batas dalam PIKSEL (bukan kolom)."""


_FONT_CACHE = {}


def _muat_font(path, ukuran):
    k = (path, ukuran)
    if k not in _FONT_CACHE:
        try:
            from PIL import ImageFont
            _FONT_CACHE[k] = ImageFont.truetype(path, ukuran)
        except Exception:
            _FONT_CACHE[k] = None
    return _FONT_CACHE[k]


def _angka(v):
    m = re.match(r"\s*(\d+)", str(v))
    return int(m.group(1)) if m else None


def _param_plugin(pr):
    """Parameter plugin aktif yang relevan dengan kotak pesan -> {'lebar_layar':..,'lebar_pesan':..,'font':..}"""
    out = {}
    js = ci(pr.root, "js")
    pj = ci(js, "plugins.js") if js else None
    if not pj:
        return out
    try:
        _, arr, _ = plugins_js_baca(pj)
    except Exception:
        return out
    for p in arr:
        if not p.get("status"):
            continue
        nama = str(p.get("name", "")).lower()
        for k, v in (p.get("parameters") or {}).items():
            kk = re.sub(r"[\s_]", "", k.lower())
            n = _angka(v)
            if n is None:
                continue
            if kk in ("screenwidth", "gamewidth", "resolutionwidth") and "core" in nama:
                out["lebar_layar"] = n
            elif kk in ("messagewidth", "windowwidth") and "message" in nama:
                out["lebar_pesan"] = n
            elif kk in ("fontsize", "messagefontsize", "mainfontsize") and ("message" in nama or "core" in nama):
                out.setdefault("font", n)
    return out


def _cari_font_mv(pr, sistem):
    fonts = ci(pr.root, "fonts")
    if not fonts or not os.path.isdir(fonts):
        return None
    nama = (sistem.get("advanced") or {}).get("mainFontFilename") if sistem else None
    if not nama:
        css = ci(fonts, "gamefont.css")
        if css:
            m = re.search(r"url\(\s*[\"']?([^\"')]+)", _baca(css, encoding="utf-8", errors="ignore"))
            nama = m.group(1) if m else None
    if nama:
        f = ci(fonts, os.path.basename(nama))
        if f and os.path.isfile(f):
            return f
    for f in sorted(os.listdir(fonts)):
        if f.lower().endswith((".ttf", ".otf", ".woff")):
            return os.path.join(fonts, f)
    return None


def _skrip_rgss(pr):
    """Cari Graphics.resize_screen(w,h) dan Font.default_size di Scripts.rvdata2/.rvdata/.rxdata (zlib di dalam Marshal)."""
    data = ci(pr.root, "data")
    sc = None
    if data:
        for n in os.listdir(data):
            if n.lower() in ("scripts.rvdata2", "scripts.rvdata", "scripts.rxdata"):
                sc = os.path.join(data, n)
    out = {}
    if not sc:
        return out
    import zlib
    raw = _baca(sc, "rb")
    teks = []
    for m in re.finditer(rb"\x78[\x01\x5e\x9c\xda]", raw):
        try:
            d = zlib.decompressobj().decompress(raw[m.start():])
            teks.append(d.decode("utf-8", "ignore"))
        except Exception:
            pass
    s = "\n".join(teks)
    m = re.search(r"Graphics\.resize_screen\(\s*(\d+)\s*,\s*(\d+)", s)
    if m:
        out["lebar_layar"] = int(m.group(1))
    m = re.search(r"Font\.default_size\s*=\s*(\d+)", s)
    if m:
        out["font"] = int(m.group(1))
    return out


def deteksi_kotak(pr):
    """-> dict(sumber, area, area_wajah, ukuran_font, font_path) atau None bila tak bisa diperkirakan."""
    try:
        if pr.engine in ("MV", "MZ"):
            sistem = {}
            data = ci(pr.root, "data")
            sj = ci(data, "System.json") if data else None
            if sj:
                try:
                    sistem = baca_json_berkas(sj, encoding="utf-8-sig")
                except Exception:
                    sistem = {}
            adv = sistem.get("advanced") or {}
            mz = pr.engine == "MZ"
            layar = adv.get("screenWidth") or 816
            ukuran = adv.get("fontSize") or (26 if mz else 28)
            pad = 12 if mz else 18
            prm = _param_plugin(pr)
            layar = prm.get("lebar_layar", layar)
            ukuran = prm.get("font", ukuran)
            lebar = prm.get("lebar_pesan", layar)
            font = _cari_font_mv(pr, sistem)
            sumber = "System.json/plugins.js" if (sj or prm) else "bawaan " + pr.engine
            return {"sumber": sumber, "area": lebar - 2 * pad, "area_wajah": lebar - 2 * pad - 168,
                    "ukuran_font": int(ukuran), "font_path": font, "layar": layar}
        if pr.engine == "RGSS":
            v = pr.varian
            dasar = {"XP": (640, 22, 16, 480, 0), "VX": (544, 20, 16, 544, 112), "VXAce": (544, 24, 12, 544, 112)}[v]
            layar, ukuran, pad, lebar, wajah = dasar
            s = _skrip_rgss(pr)
            if "lebar_layar" in s and v == "VXAce":
                layar = lebar = s["lebar_layar"]
            ukuran = s.get("font", ukuran)
            return {"sumber": "Scripts" if s else f"bawaan {v}", "area": lebar - 2 * pad,
                    "area_wajah": lebar - 2 * pad - wajah, "ukuran_font": ukuran, "font_path": None, "layar": layar}
    except Exception:
        return None
    return None


def ukur_px(s, kotak):
    """Lebar teks dalam piksel. Kode kontrol tidak dihitung; \\N[1]/\\V[1] dihitung kira-kira 6 huruf."""
    s = re.sub(r"\\[NnVv]\[\d+\]", "XXXXXX", s)
    s = KODE_RPGM.sub("", s)
    f = _muat_font(kotak["font_path"], kotak["ukuran_font"]) if kotak.get("font_path") else None
    if f is not None:
        try:
            return f.getlength(s)
        except Exception:
            pass
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s) * kotak["ukuran_font"] / 2


def siapkan_kotak(pr, data):
    """Dipanggil saat Inject: tentukan LEBAR['kotak'] (mode piksel) bila bisa; None -> pakai perkiraan kolom dari teks asli."""
    LEBAR["kotak"] = None
    if SET.get("mode_bungkus", "otomatis") != "otomatis" or pr.engine not in ("MV", "MZ", "RGSS"):
        return None
    if not data.get("info_wajah"):
        return None           # translate.json lama (belum tahu dialog mana yang berfoto wajah): ekstrak ulang dulu
    k = deteksi_kotak(pr)
    if k:
        # Koreksi dari teks asli: penulis game tidak mungkin menulis baris yang melebihi kotak. Bila game memakai plugin
        # yang mengubah letak/lebar teks (margin kiri-kanan, nama pembicara, dll.), lebar kotak terbaca terlalu besar;
        # baris asli terpanjang (diukur dengan font yang sama) memberi batas yang sebenarnya.
        nf, wj = [], []
        for e in data["entries"]:
            if e.get("kind") != "dialog" or e["path"].endswith("/scroll"):
                continue
            for b in e["original"].split("\n"):
                if b.strip():
                    (wj if e.get("wajah") else nf).append(ukur_px(b, k))
        def p99(v):
            v = sorted(v)
            return v[min(len(v) - 1, int(len(v) * 0.99))] if len(v) >= 20 else None
        a_nf, a_wj = p99(nf), p99(wj)
        k["area_asli"] = k["area"]
        if a_nf and a_nf * 1.03 < k["area"]:
            k["area"] = int(a_nf * 1.03)
            k["dari_asli"] = True
        if a_wj and a_wj * 1.03 < k["area_wajah"]:
            k["area_wajah"] = int(a_wj * 1.03)
            k["dari_asli"] = True
        elif k.get("dari_asli") and not a_wj:
            k["area_wajah"] = min(k["area_wajah"], k["area"] - (k["area_asli"] - k["area_wajah"]))
        LEBAR["kotak"] = k
    return k
# ==========================================================
# TINJAU.JSON (Tier 2): teks berisiko diekstrak terpisah, AI & inject hanya untuk yang disetujui (boleh: true)
# ==========================================================
CATATAN_TINJAU = {
    "komentar": "Comment 108/408. AMAN diterjemahkan bila ini narasi atau credit. JANGAN isi jika baris berisi tag plugin <...> atau directive @...",
    "script_aman": "String argumen $gameMessage.* (RPG Maker MV/MZ) atau $game_message.* (VX Ace). AMAN diterjemahkan.",
    "script_manual": "Script 355 di luar whitelist. HATI-HATI: bisa berisi logika/nama variabel. Isi hanya jika ini teks dialog; jangan ubah nama variabel atau angka.",
    "plugin_cmd": "Plugin command 356/357. TIDAK di-inject otomatis. Parameter diurai plugin berdasar posisi; salah terjemah = plugin rusak.",
    "plugin_param": "Parameter plugin. AMAN bila ini teks yang tampil ke pemain. JANGAN isi jika nilainya nama file, path, atau JSON.",
    "js_literal": "Literal string di file .js. PERIKSA KONTEKS dulu: drawText/setText = aman; nama key/save/dataName = jangan.",
    "script_rb": "Skrip Ruby custom (Scripts.rvdata2). TIDAK di-inject otomatis. Referensi untuk edit manual.",
}
SARAN_TINJAU = {"komentar": "aman", "script_aman": "aman", "script_manual": "hati-hati", "plugin_cmd": "jangan",
                "plugin_param": "hati-hati", "js_literal": "hati-hati", "script_rb": "hati-hati"}
KIND_TINJAU_AI = ("komentar", "script_aman", "script_manual", "plugin_param", "js_literal")
SCRIPT_TEKS_AMAN_JS = re.compile(r'\$gameMessage\.(?:add|setChoices|setSpeakerName)\s*\(\s*(["\'])((?:(?!\1).|\\.)*)\1', re.S)
SCRIPT_TEKS_AMAN_RB = re.compile(r'\$game_message\.(?:texts|choices)\.push\s*\(\s*(["\'])((?:(?!\1).|\\.)*)\1', re.S)


def _string_ber_jp(teks):
    return bool(JP.search(teks))


def _entri_tinjau(nama, path, original, kind, alasan=None):
    return {"file": nama, "path": path, "original": original, "translation": "", "boleh": None, "kind": kind,
            "alasan": alasan or kind, "saran": SARAN_TINJAU.get(kind, "hati-hati"),
            "catatan": CATATAN_TINJAU.get(kind, "Periksa manual."), "boleh_inject": kind not in ("plugin_cmd", "script_rb")}


def _boleh(e):
    v = e.get("boleh")
    if v is True:
        return True
    if v is False or v is None:
        return False
    if isinstance(v, str):
        return v.strip().lower() in ("true", "1", "ya", "y", "boleh", "ok", "✓")
    if isinstance(v, (int, float)):
        return bool(v)
    return False


def kurung_seimbang(teks):
    """Kurung ()[]{} dan kutip '"` seimbang (kutip yang di-escape diabaikan)."""
    pasangan = {")": "(", "]": "[", "}": "{"}
    stack, kutip, i, n = [], None, 0, len(teks)
    while i < n:
        c = teks[i]
        if kutip:
            if c == "\\":
                i += 2
                continue
            if c == kutip:
                kutip = None
        elif c in "\"'`":
            kutip = c
        elif c in "([{":
            stack.append(c)
        elif c in ")]}":
            if not stack or stack.pop() != pasangan[c]:
                return False
        i += 1
    return not stack and kutip is None


def ganti_literal_js(kode, asli, baru, regex=None):
    """Ganti isi literal whitelist ($gameMessage.add("...")) yang nilainya == asli. Tanda kutip di baru di-escape."""
    rx = regex or SCRIPT_TEKS_AMAN_JS
    keluar, pos = [], 0
    for m in rx.finditer(kode):
        if js_buka(m.group(2)) != asli:
            continue
        keluar.append(kode[pos:m.start(2)])
        keluar.append(js_tutup(baru, m.group(1)))
        pos = m.end(2)
    keluar.append(kode[pos:])
    return "".join(keluar)


# ---------- baca / tulis tinjau.json ----------
def muat_tinjau(pr):
    if not os.path.exists(pr.file_tinjau):
        return None
    try:
        d = baca_json(pr.file_tinjau)
        d.setdefault("entries", [])
        return d
    except Exception as ex:
        print(f"[Peringatan] perlu_tinjau/skrip_dan_komentar.json rusak ({ex}).")
        return None


def tulis_tinjau(pr, tinjau_baru):
    """Dipanggil setelah Ekstrak. Pertahankan boleh & terjemahan lama (kunci: file+path+original), lalu simpan."""
    if tinjau_baru is None:                       # ekstrak_tinjau mati: tinjau.json lama tidak disentuh
        return 0
    lama_boleh, lama_tr = {}, {}
    if os.path.exists(pr.file_tinjau):
        shutil.copy2(pr.file_tinjau, pr.file_tinjau + ".bak")
        try:
            for e in baca_json(pr.file_tinjau + ".bak")["entries"]:
                k = (e["file"], e["path"], e["original"])
                if e.get("boleh") is not None:
                    lama_boleh[k] = e["boleh"]
                if (e.get("translation") or "").strip():
                    lama_tr[k] = e["translation"]
        except Exception:
            pass
    for e in tinjau_baru:
        k = (e["file"], e["path"], e["original"])
        if k in lama_boleh:
            e["boleh"] = lama_boleh[k]
        if k in lama_tr:
            e["translation"] = lama_tr[k]
    if not tinjau_baru:
        if os.path.exists(pr.file_tinjau):
            os.remove(pr.file_tinjau)
        return 0
    simpan_json(pr.file_tinjau, {"engine": pr.engine, "varian": pr.varian, "entries": tinjau_baru})
    per = Counter(e["kind"] for e in tinjau_baru)
    print(f"{len(tinjau_baru)} entri perlu ditinjau -> {pr.file_tinjau}  ({', '.join(f'{k}: {v}' for k, v in per.most_common())})")
    print("  Teks ini TIDAK ikut diterjemahkan/disuntik sebelum kamu setujui (menu 12 Tinjau, atau ubah \"boleh\": true di berkas).")
    return len(tinjau_baru)


def tinjau_siap_inject(pr, pola, lap):
    """Entri tinjau yang disetujui (boleh), sudah ada terjemahannya, dan jenisnya boleh di-inject."""
    d = muat_tinjau(pr)
    if not d or not SET.get("ekstrak_tinjau", True) or not INJEK["tinjau"]:
        return []
    out, skip = [], 0
    for e in d["entries"]:
        if not _boleh(e):
            continue
        if e.get("kind") in ("plugin_cmd", "script_rb") or e.get("boleh_inject") is False:
            lap.lewati(e, f"{e.get('kind')}: tidak pernah di-inject otomatis")
            skip += 1
            continue
        if not (e.get("translation") or "").strip():
            continue
        out.append(e)
    if out or skip:
        print(f"  Dari perlu_tinjau/skrip_dan_komentar.json: {len(out)} entri disetujui & siap disuntik" + (f", {skip} plugin_cmd/script_rb dilewati (tidak pernah di-inject)" if skip else ""))
    return out


# ---------- terjemahan AI untuk entri yang disetujui ----------
def terjemah_tinjau(pr):
    """Terjemahkan entri tinjau yang boleh=true dan belum punya terjemahan. Memakai mesin terjemah yang sama (kamus, istilah, kolam AI)."""
    d = muat_tinjau(pr)
    if not d or not SET.get("ekstrak_tinjau", True):
        return 0
    setuju = [e for e in d["entries"] if _boleh(e) and e.get("kind") in KIND_TINJAU_AI]
    antri = [e for e in setuju if not (e.get("translation") or "").strip() and e["original"].strip()]
    if not antri:
        print(f"[Tinjau] {len(setuju)} disetujui, 0 perlu diterjemahkan.")
        return 0
    print(f"[Tinjau] {len(setuju)} disetujui, {len(antri)} belum diterjemahkan.")
    import copy
    pr2 = copy.copy(pr)
    pr2._proxy = True
    pr2.file_json = os.path.join(pr.kerja, "tinjau_kerja.json")
    simpan_json(pr2.file_json, {"engine": pr.engine, "varian": pr.varian, "entries": [dict(e, translation="") for e in antri]})
    try:
        terjemah(pr2)
        hasil = baca_json(pr2.file_json)["entries"]
    finally:
        pass
    peta = {(e["file"], e["path"], e["original"]): e for e in hasil}
    sukses = 0
    for e in d["entries"]:
        r = peta.get((e["file"], e["path"], e["original"]))
        if not r:
            continue
        tl = (r.get("translation") or "").strip()
        if tl and tl != e["original"].strip():
            e["translation"] = r["translation"]
            e.pop("gagal", None)
            sukses += 1
        else:
            e["gagal"] = True
    simpan_json(pr.file_tinjau, d)
    try:
        os.remove(pr2.file_json)
    except OSError:
        pass
    print(f"[Tinjau] {sukses}/{len(antri)} berhasil diterjemahkan." + (" Yang gagal ditandai \"gagal\": true; jalankan lagi untuk mengulang." if sukses < len(antri) else ""))
    return sukses


# ---------- menu Tinjau ----------
def _status_boleh(e):
    return "✓" if _boleh(e) else ("✗" if e.get("boleh") is False else "?")


def tinjau_ringkasan(d):
    kelompok = {}
    for e in d["entries"]:
        kelompok.setdefault((e.get("saran", "hati-hati"), e["kind"]), []).append(e)
    baris = []
    for (saran, kind), es in sorted(kelompok.items(), key=lambda x: ({"aman": 0, "hati-hati": 1, "jangan": 2}.get(x[0][0], 3), x[0][1])):
        ya = sum(1 for e in es if _boleh(e))
        belum = sum(1 for e in es if e.get("boleh") is None)
        tanda = "  (!)" if saran == "hati-hati" else ("  (x)" if saran == "jangan" else "")
        baris.append(f"  [{saran}] {kind:<14}: {len(es)} entri ({ya} boleh=true, {belum} belum){tanda}")
    return baris


def tinjau_tampil(d, saran=None, kind=None, belum_saja=False):
    es = [e for e in d["entries"] if (saran is None or e.get("saran") == saran) and (kind is None or e["kind"] == kind)
          and (not belum_saja or e.get("boleh") is None)]
    if not es:
        print("Tidak ada entri yang cocok.")
        return
    for i in range(0, len(es), 10):
        blok = es[i:i + 10]
        print(f"--- {i + 1}-{i + len(blok)} dari {len(es)} ---")
        for e in blok:
            print(f"  [{_status_boleh(e)}] [{e.get('saran')}] {e['file']} : {e['path']}")
            print(f"       ASLI   : {e['original'][:100]!r}")
            print(f"       CATATAN: {e.get('catatan', '')[:120]}")
            if (e.get("translation") or "").strip():
                print(f"       HASIL  : {e['translation'][:100]!r}")
        if i + 10 < len(es) and tanya("Enter untuk lanjut, q = berhenti", "").lower().startswith("q"):
            return


def tinjau_bulk(d, nilai, saran=None, kind=None):
    n = 0
    for e in d["entries"]:
        if saran is not None and e.get("saran") != saran:
            continue
        if kind is not None and e["kind"] != kind:
            continue
        if e.get("kind") in ("plugin_cmd", "script_rb") and nilai is True:
            continue                                  # tidak pernah disuntik; jangan ditandai setuju
        if e.get("boleh") != nilai:
            e["boleh"] = nilai
            n += 1
    return n


def aksi_tinjau(pr):
    d = muat_tinjau(pr)
    if not d or not d["entries"]:
        print("Belum ada perlu_tinjau/skrip_dan_komentar.json (tidak ada teks berisiko, atau belum Ekstrak). Jalankan menu 1 (Ekstrak) dulu.")
        return
    while True:
        print(f"\n=== Tinjau: {len(d['entries'])} entri ===\n\nStatus persetujuan:")
        print("\n".join(tinjau_ringkasan(d)))
        UI.menu("Tinjau", [(None, [
            ("1", "Tampilkan per status (aman / hati-hati / jangan)"),
            ("2", "Setujui SEMUA yang saran \"aman\" (cepat)"),
            ("3", "Setujui SEMUA yang saran \"hati-hati\" (dengan konfirmasi)"),
            ("4", "Setujui per jenis (kind)"),
            ("5", "Reset semua persetujuan (boleh: belum diputuskan)"),
            ("6", "Minta AI sarankan terjemahan (draf; kamu tetap menyetujui)"),
            ("0", "Kembali")])], status=[f"Berkas: {pr.file_tinjau}", "Bisa juga di editor.html: centang Setujui"])
        p = tanya("Pilih", "0")
        if p == "0":
            return
        if p == "1":
            s = tanya("Saran: aman / hati-hati / jangan (kosong = semua)", "").strip().lower()
            tinjau_tampil(d, saran=s or None)
        elif p == "2":
            print(f"{tinjau_bulk(d, True, saran='aman')} entri disetujui.")
        elif p == "3":
            if tanya("Entri \"hati-hati\" bisa berisi logika/nama variabel. Yakin setujui semua? (y/n)", "n").lower().startswith("y"):
                print(f"{tinjau_bulk(d, True, saran='hati-hati')} entri disetujui.")
        elif p == "4":
            kinds = sorted({e["kind"] for e in d["entries"] if e["kind"] not in ("plugin_cmd", "script_rb")})
            k = tanya("Jenis: " + " / ".join(kinds), "").strip()
            if k in kinds:
                print(f"{tinjau_bulk(d, True, kind=k)} entri disetujui.")
        elif p == "5":
            print(f"{tinjau_bulk(d, None)} entri direset.")
        elif p == "6":
            simpan_json(pr.file_tinjau, d)
            siapkan_kolam()
            terjemah_tinjau_draf(pr, d)
            d = muat_tinjau(pr)
        simpan_json(pr.file_tinjau, d)


def terjemah_tinjau_draf(pr, d):
    """Isi kolom translation (draf) untuk entri yang BELUM diputuskan, kecuali plugin_cmd/script_rb. Tidak menyetujui apa pun."""
    sementara = [e for e in d["entries"] if e.get("boleh") is None and e["kind"] in KIND_TINJAU_AI and not (e.get("translation") or "").strip()]
    if not sementara:
        print("Tidak ada entri yang perlu didraf.")
        return
    print(f"Membuat draf untuk {len(sementara)} entri belum diputuskan (hanya terjemahan; persetujuan tetap di kamu).")
    for e in sementara:
        e["_draf"] = True
        e["boleh"] = True                                # sementara, agar ikut diterjemahkan
    simpan_json(pr.file_tinjau, d)
    try:
        terjemah_tinjau(pr)
    finally:
        d2 = muat_tinjau(pr)
        for e in d2["entries"]:
            if e.pop("_draf", None):
                e["boleh"] = None
        simpan_json(pr.file_tinjau, d2)
    print("Draf terisi di kolom translation. Setujui yang kamu anggap benar (boleh: true).")


def rgss_tinjau_scripts(pr, maks=300):
    """Scripts.rvdata2/.rvdata/.rxdata: literal string ber-Jepang di skrip custom -> script_rb (referensi, TIDAK pernah di-inject)."""
    out = []
    data = ci(pr.root, "data")
    if not data:
        return out
    sc = next((os.path.join(data, n) for n in os.listdir(data) if n.lower() in ("scripts.rvdata2", "scripts.rvdata", "scripts.rxdata")), None)
    if not sc:
        return out
    import zlib
    try:
        raw = _baca(pr.cadangkan(sc), "rb")
    except Exception:
        return out
    idx = -1
    for m in re.finditer(rb"\x78[\x01\x5e\x9c\xda]", raw):
        try:
            kode = zlib.decompressobj().decompress(raw[m.start():]).decode("utf-8", "ignore")
        except Exception:
            continue
        idx += 1
        if not JP.search(kode):
            continue
        k = -1
        for lm in re.finditer(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'', kode):
            isi = lm.group(1) if lm.group(1) is not None else lm.group(2)
            if not JP.search(isi):
                continue
            k += 1
            out.append(_entri_tinjau(os.path.basename(sc), f"scripts/{idx}/S{k}", isi, "script_rb", alasan=f"{os.path.basename(sc)}:{idx}"))
            if len(out) >= maks:
                return out
    return out


# ==========================================================
# PENYIMPANAN TEKS PER BAGIAN  (_kerja/<game>/teks/...)
# ==========================================================
NAMA_DB_INDO = {"actors": "aktor", "classes": "kelas", "skills": "skill", "items": "item", "weapons": "senjata",
                "armors": "armor", "enemies": "musuh", "states": "status"}
INFO_JENIS = {   # jenis -> (fitur untuk menu editor, keterangan)
    "dialog": (["grup", "pembicara", "bungkus", "wajah"],
               "Percakapan. Kolom 'pembicara' boleh dikoreksi (dipakai AI untuk gaya bicara)."),
    "pilihan": (["grup"], "Pilihan jawaban. Usahakan singkat agar muat di jendela pilihan."),
    "nama": (["grup", "batas_panjang"], "Nama tokoh/pembicara, Ubah Nama/Julukan/Profil."),
    "menu": (["grup", "batas_panjang", "cek_kembar"], "Istilah menu, perintah, parameter, pesan battle, nama peta, judul game."),
    "database": (["grup", "batas_panjang", "cek_kembar"],
                 "Database. Nama yang dipakai script/plugin dipindah ke perlu_tinjau/database_dirujuk.json."),
    "plugin": (["grup"], "Teks di plugin JavaScript yang aman diubah."),
    "bahasa_lain": (["grup", "kembalikan_ke_bagian"], "Baris yang bukan bahasa sumber; dibiarkan apa adanya."),
    "tinjau": (["grup", "setujui", "alasan", "lokasi_rujukan"],
               "Belum diterjemahkan/disuntik sampai disetujui (\"boleh\": true)."),
    "dilewati": (["grup"], "Hanya kode/angka/simbol atau data biner: disalin apa adanya, tidak dikirim ke AI."),
    "tabel": (["grup", "batas_panjang"], "Tabel terjemahan bawaan game: isi satu bahasa yang ada diganti bahasa Indonesia "
              "(di dalam game pilih bahasa itu)."),
    "lainnya": (["grup"], "Teks lain."),
}
REL_TINJAU = "perlu_tinjau/skrip_dan_komentar.json"
REL_DIRUJUK = "perlu_tinjau/database_dirujuk.json"
GRUP_SISTEM = [(r"game_?title", "Judul game"), (r"currency", "Mata uang"), (r"elements", "Elemen"),
               (r"skill_?types", "Tipe skill"), (r"weapon_?types", "Tipe senjata"), (r"armor_?types", "Tipe armor"),
               (r"equip_?types|etypes", "Tipe equip"), (r"commands", "Perintah menu"), (r"basic", "Istilah dasar"),
               (r"params", "Parameter"), (r"messages", "Pesan battle & sistem"), (r"words", "Istilah menu"),
               (r"display_?name", "Nama peta")]


def aman_file(n, maks=48):
    """Nama file yang aman & tetap terbaca (huruf Jepang boleh)."""
    n = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", str(n)).strip(" ._")
    n = re.sub(r"\s+", "_", n)
    return (n[:maks] or "tanpa_nama")


def _stem(f):
    return os.path.splitext(os.path.basename(f or ""))[0]


def grup_dari_path(e):
    """Judul grup bila ekstraktor tidak memberi: diturunkan dari path."""
    p, low = e.get("path", ""), _stem(e.get("file", "")).lower()
    if low == "system" or p.lstrip("/").startswith(("terms", "@terms", "@words")) or re.search(r"display_?name", p, re.I):
        for pola_, judul in GRUP_SISTEM:
            if re.search(pola_, p, re.I):
                return judul
        return "Sistem"
    m = re.search(r"events/(\d+)/@?pages/(\d+)", p)
    if m:
        return f"Event {m.group(1)} • halaman {int(m.group(2)) + 1}"
    m = re.match(r"^/?(\d+)/@?pages/(\d+)", p)
    if m and low == "troops":
        return f"Troop #{m.group(1)} • halaman {int(m.group(2)) + 1}"
    m = re.match(r"^/?(\d+)/", p)
    if m:
        return f"#{m.group(1)}"
    return "(umum)"


def tandai_dilewati(entries, pola, engine):
    """Poin 11b: teks event yang isinya hanya kode/angka/simbol ("---", "???", "1F", "\\C[2]\\C[0]") dan data biner
    -> bagian dilewati.json, disalin apa adanya tanpa AI. Database & System tidak disaring."""
    n = 0
    for e in entries:
        e.pop("dilewati", None)
        o = e.get("original", "")
        if bukan_teks(o):
            e["dilewati"] = True
        elif engine in ("MV", "MZ", "RGSS") and e.get("kind") in ("dialog", "pilihan", "nama"):
            v = re.sub(r"\s+", "", pola.sub("", o))
            if not HURUF.search(v) or re.fullmatch(r"[A-Za-z]?\d+[A-Za-z]{0,2}", v):
                e["dilewati"] = True
        n += bool(e.get("dilewati"))
    return n


def isi_grup(entries):
    """Lengkapi 'grup' (judul kelompok di file bagian). Database: '#12 Ramuan'. Event RGSS: + halaman."""
    nama_db = {}
    for e in entries:
        m = re.match(r"^/?(\d+)/@?name$", e.get("path", ""))
        if m and e.get("kind") in ("database", "nama"):
            nama_db[(e["file"], m.group(1))] = e["original"].strip()
    for e in entries:
        g = e.get("grup")
        p = e.get("path", "")
        if g and "halaman" not in g:
            m = re.search(r"@?pages/(\d+)", p)
            if m:
                g = f"{g} • halaman {int(m.group(1)) + 1}"
        if not g:
            g = grup_dari_path(e)
            m = re.match(r"^#(\d+)$", g)
            if m and (e["file"], m.group(1)) in nama_db:
                g = f"#{m.group(1)} {nama_db[(e['file'], m.group(1))]}"
        e["grup"] = g


def bagian_untuk(e, engine, peta=None):
    """-> (file relatif di teks/, judul, jenis). Penempatan dihitung ulang setiap simpan, jadi entri pindah otomatis."""
    kind, f, p = e.get("kind", ""), e.get("file", ""), e.get("path", "")
    st = _stem(f)
    low = st.lower()
    if e.get("dirujuk") and e.get("boleh") is not True:
        return REL_DIRUJUK, "Perlu tinjau - nama/istilah yang dipakai script/plugin", "tinjau"
    if e.get("lain"):
        return "bahasa_lain.json", "Bahasa lain (dibiarkan apa adanya)", "bahasa_lain"
    if e.get("dilewati"):
        return "dilewati.json", "Dilewati (kode/angka/simbol saja)", "dilewati"
    if engine in ("MV", "MZ", "RGSS"):
        if f.replace("\\", "/").startswith("js") or kind in ("plugin", "js"):
            return "plugin_js.json", "Teks plugin (JavaScript)", "plugin"
        if kind == "pilihan":
            return "pilihan.json", "Pilihan jawaban", "pilihan"
        if kind == "nama" or p.endswith("/profile"):
            return "nama_tokoh.json", "Nama tokoh & profil", "nama"
        m = re.fullmatch(r"map(\d+)", low)
        if m and kind == "dialog":
            nm = (peta or {}).get(str(int(m.group(1))), "")
            return (f"dialog/{aman_file(st + ('_' + nm if nm else ''))}.json", f"Dialog - {st}" + (f" {nm}" if nm else ""), "dialog")
        if low == "commonevents" and kind == "dialog":
            return "dialog/Event_Umum.json", "Dialog - Event umum (Common Events)", "dialog"
        if low == "troops" and kind == "dialog":
            return "dialog/Battle_Troops.json", "Dialog - Saat battle (Troops)", "dialog"
        if m or low in ("system", "commonevents", "troops"):
            return "menu_sistem.json", "Menu & sistem", "menu"
        if low in NAMA_DB_INDO:
            return f"database/{NAMA_DB_INDO[low]}.json", f"Database - {NAMA_DB_INDO[low].capitalize()}", "database"
        return "data_tambahan.json", "Data tambahan (file data custom)", "database"
    if kind == "tabel":
        return f"tabel_terjemahan/{aman_file(_stem(f.split('::')[0]), 60)}.json", f"Tabel terjemahan bawaan - {f}", "tabel"
    if kind == "ui":
        return "tampilan_ui.json", "Tampilan: tombol, label, menu (scene/komponen)", "menu"
    if kind == "dialog":
        nm = aman_file(os.path.splitext(f.replace("\\", "/"))[0].replace("/", "_").replace("::", "_"), 60)
        return f"dialog/{nm}.json", f"Dialog - {f}", "dialog"
    if kind == "nama":
        return "nama_tokoh.json", "Nama tokoh", "nama"
    if kind == "atribut":
        return "tombol_dan_teks_layar.json", "Tombol & teks layar (glink/ptext/mtext/dialog)", "pilihan"
    if kind == "pilihan":
        return "pilihan.json", "Pilihan jawaban", "pilihan"
    return "lainnya.json", "Teks lain", "lainnya"


def ada_teks(pr):
    if getattr(pr, "_proxy", False):
        return os.path.exists(pr.file_json)
    return os.path.exists(pr.file_indeks) or os.path.exists(pr.file_json)


def _baca_bagian(path):
    d = baca_json(path)
    if isinstance(d.get("grup"), list):
        out = []
        for g in d["grup"]:
            for e in g.get("entries") or []:
                e.setdefault("grup", g.get("judul") or "")
                out.append(e)
        return out
    return list(d.get("entries") or [])


def muat_teks(pr):
    """Seluruh entri sebagai satu dict {"engine", "varian", ..., "entries": [...]} (urut sesuai game).
    Migrasi otomatis dari translate.json versi lama."""
    if getattr(pr, "_proxy", False):
        return baca_json(pr.file_json) if os.path.exists(pr.file_json) else None
    if not os.path.exists(pr.file_indeks):
        if not os.path.exists(pr.file_json):
            return None
        return _migrasi_translate_json(pr)
    meta = baca_json(pr.file_indeks)
    semua, sumber, asal = {}, {}, {}
    pr._cache_teks = {}
    pr._asal = asal
    for r, _, fs in os.walk(pr.dir_teks):
        for f in fs:
            full = os.path.join(r, f)
            rel = os.path.relpath(full, pr.dir_teks).replace(os.sep, "/")
            if not f.endswith(".json") or rel in ("00_indeks.json", REL_TINJAU):
                continue
            try:
                teks = _baca(full, encoding="utf-8-sig")
                es = _baca_bagian(full)
            except Exception as ex:
                print(f"[Peringatan] {rel} tidak terbaca ({ex}); dilewati. Perbaiki atau hapus file itu.")
                continue
            pr._cache_teks[rel] = teks
            mt = os.path.getmtime(full)
            for e in es:
                k = e.get("id") or f"{e.get('file')}|{e.get('path')}"
                e["id"] = k
                if k not in semua or mt > sumber[k]:      # salinan ganda: file yang paling baru disunting menang
                    semua[k], sumber[k], asal[k] = e, mt, rel
    entries = sorted(semua.values(), key=lambda e: e.get("no", 0))
    data = {k: v for k, v in meta.items() if k not in ("bagian", "versi_program")}
    data["entries"] = entries
    return data


def simpan_teks(pr, data, ringan=False, rapat=False):
    """Tulis entri ke file-file bagian. Hanya file yang isinya berubah yang ditulis ulang."""
    if getattr(pr, "_proxy", False):
        simpan_json(pr.file_json, data, rapat=rapat, ringan=ringan)
        return
    entries = data["entries"]
    peta = data.get("nama_peta") or {}
    per = {}
    for no, e in enumerate(entries):
        e["no"] = no
        e["id"] = e.get("id") or f"{e.get('file')}|{e.get('path')}"
        rel, judul, jenis = bagian_untuk(e, data.get("engine") or pr.engine, peta)
        b = per.setdefault(rel, {"judul": judul, "jenis": jenis, "grup": {}})
        b["grup"].setdefault(e.get("grup") or "(umum)", []).append(e)
    os.makedirs(pr.dir_teks, exist_ok=True)
    ringkas = []
    for rel, b in sorted(per.items()):
        fitur, ket = INFO_JENIS.get(b["jenis"], INFO_JENIS["lainnya"])
        es = [e for g in b["grup"].values() for e in g]
        selesai = sum(1 for e in es if (e.get("translation") or "").strip())
        obj = {"bagian": b["judul"], "jenis": b["jenis"], "fitur": fitur, "keterangan": ket,
               "lokasi": "_kerja/" + os.path.basename(pr.kerja) + "/teks/" + rel,
               "engine": data.get("engine") or pr.engine, "jumlah": len(es), "selesai": selesai,
               "grup": [{"judul": g, "entries": [{k: v for k, v in e.items() if k != "grup"} for e in lst]}
                        for g, lst in b["grup"].items()]}
        teks = json.dumps(obj, ensure_ascii=False, separators=(",", ":")) if rapat else json.dumps(obj, ensure_ascii=False, indent=1)
        ringkas.append({"file": rel, "judul": b["judul"], "jenis": b["jenis"], "jumlah": len(es), "selesai": selesai})
        if pr._cache_teks.get(rel) == teks:
            continue
        full = os.path.join(pr.dir_teks, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        tmp = full + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(teks)
            if not ringan:
                f.flush()
                os.fsync(f.fileno())
        os.replace(tmp, full)
        pr._cache_teks[rel] = teks
    for rel in list(pr._cache_teks):                   # bagian yang kini kosong (semua entrinya pindah) -> hapus file
        if rel not in per:
            full = os.path.join(pr.dir_teks, *rel.split("/"))
            if os.path.exists(full):
                os.remove(full)
            del pr._cache_teks[rel]
    meta = {k: v for k, v in data.items() if k != "entries"}
    meta.update({"versi_program": VERSI, "bagian": ringkas})
    simpan_json(pr.file_indeks, meta, ringan=ringan)


def _migrasi_translate_json(pr):
    """translate.json (versi lama) -> folder teks/. Terjemahan, tanda 'lain', pembicara dipertahankan."""
    print(f"[Migrasi] translate.json diubah ke format per bagian: {pr.dir_teks}")
    data = baca_json(pr.file_json)
    es = data["entries"]
    for no, e in enumerate(es):
        e["no"] = no
        e["id"] = f"{e.get('file')}|{e.get('path')}"
    if pr.engine != "RENPY":
        isi_pembicara(es)
    isi_grup(es)
    tandai_dilewati(es, pola_engine(pr), pr.engine)
    if pr.engine in ("MV", "MZ", "RGSS") and not data.get("nama_peta"):
        try:
            data["nama_peta"] = nama_peta(pr)
        except Exception:
            data["nama_peta"] = {}
    data.setdefault("engine", pr.engine)
    data.setdefault("varian", pr.varian)
    simpan_teks(pr, data)
    tujuan = pr.file_json + ".lama"
    os.replace(pr.file_json, tujuan)
    print(f"  Selesai. File lama disimpan sebagai {os.path.basename(tujuan)}. Jalankan Ekstrak (menu 1) sekali agar")
    print("  nama event, pembicara & teks baru ikut terisi (terjemahan tetap dipertahankan).")
    return data


RE_BERISIKO = re.compile(r"(^/?\d+/@?name$)|elements|skill_?types|weapon_?types|armor_?types|equip_?types|etypes|"
                         r"terms/@?(basic|commands|params)|@words|currency", re.I)
KODE_RUJUKAN = {108, 408, 355, 655, 356, 357, 111, 122}


def berisiko(e):
    """Kolom yang mungkin dipakai script/plugin/notetag sebagai PENGENAL (bukan sekadar tampilan)."""
    return e.get("kind") in ("database", "sistem") and bool(RE_BERISIKO.search(e.get("path", "")))


def _korpus_mv(pr):
    out = []
    root = pr.root
    js = ci(root, "js")
    if js:
        for f in [ci(js, "plugins.js")] + [os.path.join(ci(js, "plugins") or "", x) for x in sorted(os.listdir(ci(js, "plugins") or "."))
                                           if ci(js, "plugins") and x.lower().endswith(".js")]:
            if f and os.path.isfile(f):
                try:
                    out.append((pr.rel(f), _baca(pr.cadangkan(f), encoding="utf-8", errors="ignore")))
                except OSError:
                    pass
    data_dir = ci(root, "data")

    def jalan(o, label, acc):
        if isinstance(o, dict):
            if isinstance(o.get("note"), str) and o["note"].strip():
                acc.append((f"{label} #{o.get('id', '?')} note", o["note"]))
            if o.get("code") in KODE_RUJUKAN:
                acc.append((f"{label} perintah {o['code']}", json.dumps(o.get("parameters"), ensure_ascii=False)))
                return
            for v in o.values():
                jalan(v, label, acc)
        elif isinstance(o, list):
            for v in o:
                jalan(v, label, acc)
    for n in sorted(os.listdir(data_dir)) if data_dir else []:
        if n.lower().endswith(".json") and n.lower() not in ("mapinfos.json", "animations.json", "tilesets.json"):
            try:
                jalan(baca_json(pr.cadangkan(os.path.join(data_dir, n))), os.path.splitext(n)[0], out)
            except Exception:
                pass
    return out


RUBY_RUJUKAN = r'''
require 'zlib'
KODE = [108, 408, 355, 655, 356, 357, 111, 122]
def str_dalam(o, acc, d = 0)
  return if d > 20
  case o
  when String then acc << ke_utf8(o)
  when Array then o.each { |x| str_dalam(x, acc, d + 1) }
  when Hash then o.each_value { |x| str_dalam(x, acc, d + 1) }
  end
end
def jalan(o, label, out, seen, d = 0)
  return if d > 80 || o.nil? || o.is_a?(String) || o.is_a?(Numeric) || o.is_a?(Symbol) || o == true || o == false || o.is_a?(UDDasar)
  return if seen[o.object_id]
  seen[o.object_id] = true
  case o
  when Array then o.each { |x| jalan(x, label, out, seen, d + 1) }
  when Hash then o.each_value { |x| jalan(x, label, out, seen, d + 1) }
  else
    if o.instance_variable_defined?(:@code) && KODE.include?(o.instance_variable_get(:@code))
      acc = []; str_dalam(o.instance_variable_get(:@parameters), acc)
      out << ["#{label} perintah #{o.instance_variable_get(:@code)}", acc.join("\n")] unless acc.empty?
      return
    end
    nt = o.instance_variable_get(:@note) if o.instance_variable_defined?(:@note)
    out << ["#{label} ##{o.instance_variable_get(:@id)} note", ke_utf8(nt)] if nt.is_a?(String) && !nt.strip.empty?
    o.instance_variables.each { |iv| jalan(o.instance_variable_get(iv), label, out, seen, d + 1) }
  end
end
data_dir, asli_dir, f_out = ARGV
out = []
Dir.children(data_dir).sort.each do |f|
  next unless f =~ /\.(rvdata2|rvdata|rxdata)\z/i
  next if f =~ /\A(animations|tilesets|mapinfos)\./i
  begin
    sumber = File.exist?(File.join(asli_dir, f)) ? File.join(asli_dir, f) : File.join(data_dir, f)
    obj = muat(sumber)
    if f =~ /\Ascripts\./i
      obj.each do |sc|
        next unless sc.is_a?(Array) && sc[2].is_a?(String)
        kode = ke_utf8(Zlib::Inflate.inflate(sc[2])) rescue next
        out << ["Scripts/#{ke_utf8(sc[1].to_s)}", kode]
      end
    else
      jalan(obj, File.basename(f, '.*'), out, {})
    end
  rescue Exception
  end
end
File.write(f_out, JSON.generate(out), encoding: 'UTF-8')
'''


def _korpus_rgss(pr):
    ruby = cari_ruby()
    data_dir = ci(pr.root, "data")
    if not ruby or not data_dir:
        return []
    helper = os.path.join(pr.kerja, "rgss_rujukan.rb")
    with open(helper, "w", encoding="utf-8") as f:
        f.write(RUBY_HELPER.split("spec = JSON.parse")[0] + RUBY_RUJUKAN)
    out = os.path.join(pr.kerja, "_rujukan.json")
    sumber = os.path.join(pr.asli, os.path.relpath(data_dir, pr.folder))   # baca dari salinan asli bila ada
    subprocess.run([ruby, helper, data_dir, sumber, out], capture_output=True, text=True)
    if not os.path.exists(out):
        return []
    hasil = [tuple(x) for x in baca_json(out)]
    os.remove(out)
    return hasil


def pindai_rujukan(pr, entries):
    """Poin 13b. Nama/istilah database & System yang ditemukan di script, plugin, notetag, atau perintah
    script/komentar event dianggap DIPAKAI sebagai pengenal: ditahan (dirujuk) dan tidak diterjemahkan/disuntik
    sampai disetujui ("boleh": true). Nama 1 huruf selalu ditahan (terlalu mudah cocok di mana saja)."""
    risk = [e for e in entries if berisiko(e)]
    for e in entries:
        e.pop("dirujuk", None)
    if not risk:
        return 0
    print(f"  Memindai rujukan {len(risk)} nama/istilah di script, plugin & notetag...")
    korpus = _korpus_rgss(pr) if pr.engine == "RGSS" else _korpus_mv(pr)
    gabung = "\x00".join(t for _, t in korpus)
    n = 0
    for e in risk:
        o = e["original"].strip()
        if len(re.sub(r"\s", "", o)) <= 1:
            e["dirujuk"] = ["nama 1 huruf: terlalu mudah cocok di kode, ditahan demi aman"]
        elif o in gabung:
            e["dirujuk"] = [lbl for lbl, t in korpus if o in t][:3]
        if e.get("dirujuk"):
            n += 1
    if n:
        print(f"  {n} dari {len(risk)} dipakai script/plugin/notetag -> ditahan di teks/{REL_DIRUJUK}")
        print("  (setujui satu per satu di editor bila yakin aman; lokasinya tercatat di kolom 'dirujuk')")
    return n


def nama_peta(pr):
    """{"3": "Desa Awal"} dari MapInfos (nama di editor) atau displayName."""
    data_dir = ci(pr.root, "data")
    if not data_dir:
        return {}
    if pr.engine in ("MV", "MZ"):
        f = ci(data_dir, "MapInfos.json")
        if not f:
            return {}
        return {str(m["id"]): str(m.get("name") or "") for m in baca_json(f) if isinstance(m, dict) and m.get("id")}
    if pr.engine == "RGSS" and cari_ruby():
        f = next((os.path.join(data_dir, n) for n in os.listdir(data_dir) if n.lower().startswith("mapinfos.")), None)
        if not f:
            return {}
        helper = os.path.join(pr.kerja, "rgss_peta.rb")
        with open(helper, "w", encoding="utf-8") as fh:
            fh.write(RUBY_HELPER.split("spec = JSON.parse")[0] + r'''
d = muat(ARGV[0]); h = {}
d.each { |k, v| h[k.to_s] = ke_utf8(v.instance_variable_get(:@name).to_s) rescue nil } if d.is_a?(Hash)
File.write(ARGV[1], JSON.generate(h), encoding: 'UTF-8')
''')
        out = os.path.join(pr.kerja, "_peta.json")
        subprocess.run([cari_ruby(), helper, pr.cadangkan(f), out], capture_output=True, text=True)
        if os.path.exists(out):
            h = baca_json(out)
            os.remove(out)
            return h
    return {}


# ==========================================================
# AKSI UTAMA: EKSTRAK / INJECT / PULIHKAN / STATUS
# ==========================================================
def muat_entries(pr):
    return muat_teks(pr)


RE_KODE_WARNA = re.compile(r"\\[A-Za-z]+\[[^\]]*\]|\\[{}|.!<>^$]")


def tebak_pembicara(teks):
    """Tebak nama pembicara dari pola umum di baris pertama dialog RPG Maker / KAG. '' bila tidak yakin."""
    baris = teks.split("\n")
    pertama = baris[0].strip()
    m = RE_NAMA_KOTAK.search(pertama)
    if m:
        return m.group(1).strip()
    m = re.fullmatch(r"\\[Nn]\[(\d+)\]\s*[:：]?", pertama)                 # baris pertama hanya \N[1]
    if m and len(baris) >= 2:
        return f"\\N[{m.group(1)}]"
    bersih = RE_KODE_WARNA.sub("", pertama).strip()
    if bersih.startswith(("[[", "<<")):                                   # link / makro Twine, bukan nama
        return ""
    m = re.match(r"^[【\[]([^】\]\n]{1,16})[】\]]", bersih)               # 【Nama】 / [Nama]
    if m and not re.fullmatch(r"[a-z_/][\w=,.:#-]*", m.group(1)):      # [c_red], [wave], [/c] = tag teks
        return m.group(1).strip()
    m = re.match(r"^([^\s「『（(\"“。、！？!?…]{1,12})[「『]", bersih)            # Nama「...」
    if m:
        return m.group(1)
    if len(baris) >= 2 and bersih and len(bersih) <= 12 and not re.search(r"[。、！？!?…,.「」『』]", bersih):
        b2 = RE_KODE_WARNA.sub("", baris[1]).strip()
        if b2[:1] in ("「", "『", "（", "(", '"', "“"):                    # nama sendirian, ucapan di baris berikutnya
            return bersih
    m = re.match(r"^([A-Z][A-Za-z'. -]{0,15}):\s+\S", bersih)            # Inggris: "Alice: Hello"
    if m and m.group(1).lower() not in ("note", "hint", "tip", "warning", "quest", "objective"):
        return m.group(1).strip()
    return ""


def isi_pembicara(entries):
    """Lengkapi 'pembicara' dialog yang belum punya (heuristik), dan ganti \\N[n] dengan nama aktor bila diketahui."""
    aktor = {}
    for e in entries:
        f = e.get("file", "").lower()
        m = re.search(r"(\d+)/@?name$", e.get("path", ""))
        if f.startswith("actors") and m:
            aktor[m.group(1)] = e["original"].strip()
    n = 0
    for e in entries:
        if e.get("kind") != "dialog":
            continue
        p = e.get("pembicara") or tebak_pembicara(e["original"])
        m = re.fullmatch(r"\\[Nn]\[(\d+)\]", p or "")
        if m and m.group(1) in aktor:
            p = aktor[m.group(1)]
        if p and p != e.get("pembicara"):
            e["pembicara"] = p
            n += 1
    return n


def aksi_ekstrak(pr):
    print(f"\n== EKSTRAK: {pr.nama} ({pr.engine}{' ' + pr.varian if pr.varian else ''}) ==")
    pr.tinjau_baru = None
    if pr.engine == "TYRANO":
        entries = tyrano_ekstrak(pr)
    elif pr.engine in ("MV", "MZ"):
        entries = mv_ekstrak(pr)
    elif pr.engine == "RGSS":
        entries = rgss_ekstrak(pr)
    elif pr.engine == "RENPY":
        entries = renpy_ekstrak(pr)
    elif pr.engine == "KIRIKIRI":
        entries = kiri_ekstrak(pr)
    elif pr.engine == "GODOT":
        entries = godot_ekstrak(pr)
    elif pr.engine == "UNITY":
        entries = unity_ekstrak(pr)
    elif pr.engine in VN_ENGINE:
        entries = VN_ENGINE[pr.engine]["ekstrak"](pr)
    else:
        print("Engine belum didukung.")
        return False
    if not entries:
        print("Tidak ada teks yang ditemukan.")
        return False
    if pr.engine != "RENPY":
        isi_pembicara(entries)
    isi_grup(entries)
    tandai_dilewati(entries, pola_engine(pr), pr.engine)
    pasang_batas_ui(entries, pr.engine)
    lama = muat_entries(pr)
    dipulihkan = 0

    def rasio_jp(es):
        t = [e for e in es if e.get("kind") == "dialog"]
        return (sum(1 for e in t if JP.search(e["original"])) / len(t)) if len(t) >= 20 else None
    rb = rasio_jp(entries)
    rl = rasio_jp(lama["entries"]) if lama else None
    if (rl is not None and rb is not None and rl > 0.3 and rb < rl - 0.3) or (rb is not None and rb < 0.1 and SET["bahasa_sumber"] == "Jepang"):
        print("  [!] PERINGATAN: teks hasil ekstrak tampak SUDAH BUKAN bahasa asli (kurang aksara Jepang).")
        print(f"      Kemungkinan cadangan {pr.asli} berisi file yang sudah diterjemahkan.")
        print("      Perbaikan: taruh file game ASLI yang bersih, hapus folder _asli/<game> tadi, lalu Ekstrak lagi.")
    if lama:
        if os.path.isdir(pr.dir_teks):
            bak = pr.dir_teks + ".bak"
            shutil.rmtree(bak, ignore_errors=True)
            shutil.copytree(pr.dir_teks, bak)
        peta = {(e["file"], e["path"], e["original"]): e for e in lama["entries"]}
        for e in entries:
            o = peta.get((e["file"], e["path"], e["original"]))
            if not o:
                continue
            if o.get("translation"):
                e["translation"] = o["translation"]
                dipulihkan += 1
            for k in ("lain", "boleh", "bukan_lain", "kamus", "sumber", "tl_ai", "pilih_ai", "disesuaikan", "opsi_arti",
                      "ui_kembali"):
                if o.get(k) is not None:
                    e[k] = o[k]
            if o.get("pembicara_manual"):                  # koreksi pembicara dari editor menang atas tebakan
                e["pembicara"], e["pembicara_manual"] = o.get("pembicara", ""), True
    data_baru = {"engine": pr.engine, "varian": pr.varian, "info_wajah": 1, "entries": entries}
    if pr.engine in ("MV", "MZ", "RGSS"):
        try:
            data_baru["nama_peta"] = nama_peta(pr)
        except Exception:
            data_baru["nama_peta"] = {}
        if SET.get("db_mode", "aman") == "aman":
            pindai_rujukan(pr, entries)
    pr._cache_teks = {}
    if os.path.isdir(pr.dir_teks):                       # susun ulang bersih (file bagian lama yang tak terpakai dihapus)
        for r, _, fs in os.walk(pr.dir_teks):
            for f in fs:
                rel = os.path.relpath(os.path.join(r, f), pr.dir_teks).replace(os.sep, "/")
                if f.endswith(".json") and rel not in ("00_indeks.json", REL_TINJAU):
                    os.remove(os.path.join(r, f))
    simpan_teks(pr, data_baru)
    if os.path.exists(pr.file_json):
        os.replace(pr.file_json, pr.file_json + ".lama")
    tulis_tinjau(pr, getattr(pr, "tinjau_baru", None))
    per_kind = Counter(e.get("kind", "?") for e in entries)
    print(f"{len(entries)} entri tersimpan ke {pr.dir_teks}  ({len(pr._cache_teks)} file bagian)")
    print("  " + ", ".join(f"{k}: {v}" for k, v in per_kind.most_common()))
    n_dlg = sum(1 for e in entries if e.get("kind") == "dialog")
    n_pem = sum(1 for e in entries if e.get("kind") == "dialog" and e.get("pembicara"))
    if n_dlg:
        print(f"  Pembicara dikenali: {n_pem} dari {n_dlg} dialog (dipakai AI untuk gaya bicara per tokoh)")
    if dipulihkan:
        print(f"  {dipulihkan} terjemahan lama dipertahankan (cadangan folder: teks.bak)")
    return True


# ---------- inject per bagian, verifikasi, riwayat titik pulih (poin 15 & 13d) ----------
INJEK = {"tinjau": True, "gambar": True}
EKS_ARSIP = (".rgss3a", ".rgss2a", ".rgssad")
LEWAT_CMD_VERIF = (101, 401, 405, 408, 655)       # perintah yang boleh bertambah saat kotak dialog dipecah / teks dibungkus


def baca_status_inject(pr):
    f = os.path.join(pr.kerja, "status_inject.json")
    try:
        return baca_json(f) if os.path.exists(f) else {"aktif": None}
    except Exception:
        return {"aktif": None}


def tulis_status_inject(pr, st):
    simpan_json(os.path.join(pr.kerja, "status_inject.json"), st)


def _sama_file(a, b):
    try:
        sa, sb = os.stat(a), os.stat(b)
    except OSError:
        return False
    return sa.st_size == sb.st_size and int(sa.st_mtime) == int(sb.st_mtime)


def _pasangan_asli(pr):
    """[(salinan_asli, lokasi_sekarang, rel)] untuk semua file yang pernah dicadangkan."""
    out = []
    if not os.path.isdir(pr.asli):
        return out
    for r, _, fs in os.walk(pr.asli):
        for f in fs:
            src = os.path.join(r, f)
            rel = os.path.relpath(src, pr.asli)
            if rel.split(os.sep)[0] == "_paket":
                dst = os.path.join(pr.kerja, "paket", os.path.relpath(rel, "_paket"))
            else:
                dst = os.path.join(pr.folder, rel)
            out.append((src, dst, rel.replace(os.sep, "/")))
    return out


def reset_ke_asli(pr):
    """Kembalikan file game yang berubah ke salinan asli (arsip RGSS yang sudah dibongkar tidak dikembalikan),
    dan hapus file buatan program. Dipakai sebelum Inject agar hasil selalu = asli + bagian aktif."""
    n = pr.hapus_buatan()
    for src, dst, rel in _pasangan_asli(pr):
        if rel.lower().endswith(EKS_ARSIP) or (os.path.exists(dst) and _sama_file(src, dst)):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        n += 1
    return n


def file_berubah(pr):
    """[(asli, sekarang, rel)] file game yang isinya kini berbeda dari asli."""
    return [(s_, d, r) for s_, d, r in _pasangan_asli(pr)
            if not r.lower().endswith(EKS_ARSIP) and os.path.exists(d) and not _sama_file(s_, d)]


def _sama_struktur(a, b):
    """Sama kecuali isi teks. Daftar perintah event boleh berbeda pada perintah teks (kotak dipecah ulang)."""
    if isinstance(a, str) and isinstance(b, str):
        return True
    if isinstance(a, bool) or isinstance(b, bool) or not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        if type(a) is not type(b):
            return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_sama_struktur(a[k], b[k]) for k in a)
    if isinstance(a, list):
        if any(isinstance(x, dict) and "code" in x for x in a[:3]):
            a = [x for x in a if not (isinstance(x, dict) and x.get("code") in LEWAT_CMD_VERIF)]
            b = [x for x in b if not (isinstance(x, dict) and x.get("code") in LEWAT_CMD_VERIF)]
        return len(a) == len(b) and all(_sama_struktur(x, y) for x, y in zip(a, b))
    return a == b


RUBY_VERIFIKASI = r'''
LEWAT = [101, 401, 405, 408, 655]
def cmd_v?(c); !c.nil? && !c.is_a?(String) && !c.is_a?(Numeric) && c.instance_variable_defined?(:@code); end
def sama(a, b, d = 0)
  return true if a.is_a?(String) && b.is_a?(String)
  return false unless a.class == b.class
  return true if d > 200
  case a
  when Numeric, Symbol, TrueClass, FalseClass, NilClass then a == b
  when UDDasar then a.instance_variable_get(:@raw) == b.instance_variable_get(:@raw)
  when Array
    if cmd_v?(a.compact.first) || cmd_v?(b.compact.first)
      a = a.reject { |x| cmd_v?(x) && LEWAT.include?(x.instance_variable_get(:@code)) }
      b = b.reject { |x| cmd_v?(x) && LEWAT.include?(x.instance_variable_get(:@code)) }
    end
    a.size == b.size && a.zip(b).all? { |x, y| sama(x, y, d + 1) }
  when Hash then a.keys == b.keys && a.keys.all? { |k| sama(a[k], b[k], d + 1) }
  else
    ia = a.instance_variables.sort; ib = b.instance_variables.sort
    ia == ib && ia.all? { |iv| sama(a.instance_variable_get(iv), b.instance_variable_get(iv), d + 1) }
  end
end
pasangan = JSON.parse(File.read(ARGV[0], encoding: 'UTF-8'))
buruk = []
pasangan.each do |asli, baru, rel|
  begin
    buruk << [rel, 'struktur data berbeda dari asli'] unless sama(muat(asli), muat(baru))
  rescue Exception => e
    buruk << [rel, "tidak bisa dibaca ulang (#{e.class})"]
  end
end
File.write(ARGV[1], JSON.generate(buruk), encoding: 'UTF-8')
'''


def verifikasi_inject(pr):
    """Poin 13d. Muat ulang setiap file data yang berubah; bila struktur (selain teks) beda dari asli atau tak terbaca,
    file itu dikembalikan ke asli. -> [(rel, alasan)]"""
    rusak, rb = [], []
    for src, dst, rel in file_berubah(pr):
        low = rel.lower()
        if low.endswith(".json") and "/data/" in "/" + low.replace("\\", "/"):
            try:
                if not _sama_struktur(baca_json(src), baca_json(dst)):
                    rusak.append((rel, "struktur data berbeda dari asli"))
            except Exception as ex:
                rusak.append((rel, f"tidak bisa dibaca ulang ({ex.__class__.__name__})"))
        elif low.endswith((".rvdata2", ".rvdata", ".rxdata")):
            rb.append([src, dst, rel])
    if rb and cari_ruby():
        helper = os.path.join(pr.kerja, "rgss_verifikasi.rb")
        with open(helper, "w", encoding="utf-8") as f:
            f.write(RUBY_HELPER.split("spec = JSON.parse")[0] + RUBY_VERIFIKASI)
        f_in, f_out = os.path.join(pr.kerja, "_verif.json"), os.path.join(pr.kerja, "_verif_hasil.json")
        simpan_json(f_in, rb, rapat=True)
        subprocess.run([cari_ruby(), helper, f_in, f_out], capture_output=True, text=True)
        if os.path.exists(f_out):
            rusak += [tuple(x) for x in baca_json(f_out)]
            os.remove(f_out)
        else:
            print("  [!] Verifikasi RGSS tidak berjalan (Ruby gagal); hasil inject tidak diperiksa.")
        os.remove(f_in)
    peta = {r: (s_, d) for s_, d, r in _pasangan_asli(pr)}
    for rel, _ in rusak:
        if rel in peta:
            shutil.copy2(*peta[rel])
    return rusak


def daftar_titik(pr):
    out = []
    if os.path.isdir(pr.dir_riwayat):
        for n in sorted(os.listdir(pr.dir_riwayat)):
            f = os.path.join(pr.dir_riwayat, n, "manifest.json")
            if os.path.exists(f):
                try:
                    out.append((n, baca_json(f)))
                except Exception:
                    pass
    return out


def simpan_titik_pulih(pr, aktif):
    """Salin semua file game yang kini berbeda dari asli (hasil inject ini) ke riwayat/<waktu>/."""
    ubah = [(d, r) for _, d, r in file_berubah(pr) if not r.startswith("_paket")]
    dibuat = [os.path.relpath(x, pr.folder).replace(os.sep, "/") for x in pr.daftar_dibuat() if os.path.isfile(x)]
    if not ubah and not dibuat:
        return None
    nama = time.strftime("%Y%m%d-%H%M%S")
    d = os.path.join(pr.dir_riwayat, nama)
    k = 1
    while os.path.exists(d):
        k += 1
        d = os.path.join(pr.dir_riwayat, f"{nama}-{k}")
    total = 0
    for src, rel in ubah + [(os.path.join(pr.folder, r), r) for r in dibuat]:
        tj = os.path.join(d, "file", *rel.split("/"))
        os.makedirs(os.path.dirname(tj), exist_ok=True)
        shutil.copy2(src, tj)
        total += os.path.getsize(src)
    simpan_json(os.path.join(d, "manifest.json"), {
        "waktu": time.strftime("%d-%m-%Y %H:%M:%S"), "aktif": aktif, "file": [r for _, r in ubah], "dibuat": dibuat,
        "ukuran_mb": round(total / 1048576, 1)})
    titik = daftar_titik(pr)
    maks = max(1, int(SET.get("riwayat_maks", 5) or 5))
    if total > 100 * 1048576:                        # kemasan besar (app.asar / package.nw / xp3): hemat memori
        maks = min(maks, 2)
    for n_, _ in titik[:-maks]:
        shutil.rmtree(os.path.join(pr.dir_riwayat, n_), ignore_errors=True)
    return os.path.basename(d)


def pulihkan_titik(pr, nama):
    """Game kembali persis seperti sesudah inject pada titik itu."""
    m = baca_json(os.path.join(pr.dir_riwayat, nama, "manifest.json"))
    reset_ke_asli(pr)
    n = 0
    for rel in m.get("file", []) + m.get("dibuat", []):
        src = os.path.join(pr.dir_riwayat, nama, "file", *rel.split("/"))
        if os.path.exists(src):
            dst = os.path.join(pr.folder, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            n += 1
    for rel in m.get("dibuat", []):
        pr.catat_baru(os.path.join(pr.folder, *rel.split("/")))
    st = baca_status_inject(pr)
    st["aktif"] = m.get("aktif")
    tulis_status_inject(pr, st)
    sinkron_dari_status(pr)
    return n


def daftar_bagian(pr, data):
    """[(rel, judul, jumlah, selesai)] semua bagian yang bisa di-inject (+ tinjau & gambar)."""
    per = {}
    peta = data.get("nama_peta") or {}
    for e in data["entries"]:
        rel, judul, _ = bagian_untuk(e, pr.engine, peta)
        b = per.setdefault(rel, [rel, judul, 0, 0])
        b[2] += 1
        b[3] += bool((e.get("translation") or "").strip()) and e["translation"] != e["original"]
    out = [tuple(v) for _, v in sorted(per.items())]
    d = muat_tinjau(pr)
    if d and d.get("entries"):
        es = d["entries"]
        out.append((REL_TINJAU, "Perlu tinjau - komentar, script & plugin (hanya yang disetujui)", len(es),
                    sum(1 for e in es if _boleh(e) and (e.get("translation") or "").strip())))
    if os.path.isdir(folder_gambar(pr)) and any(fs for _, _, fs in os.walk(folder_gambar(pr))):
        out.append(("gambar", "Gambar pengganti (folder gambar/)", 0, 0))
    return out


def _urai_pilihan(teks, bag):
    """'1,3,5-7' / 'dialog' (awalan nama file) / 'semua' -> daftar rel."""
    teks = teks.strip().lower()
    if teks in ("semua", "all", "*"):
        return [b[0] for b in bag]
    pilih = []
    for bagian_ in re.split(r"[,\s]+", teks):
        if not bagian_:
            continue
        m = re.fullmatch(r"(\d+)-(\d+)", bagian_)
        if m:
            pilih += [bag[i - 1][0] for i in range(int(m.group(1)), int(m.group(2)) + 1) if 1 <= i <= len(bag)]
        elif bagian_.isdigit():
            if 1 <= int(bagian_) <= len(bag):
                pilih.append(bag[int(bagian_) - 1][0])
        else:
            pilih += [b[0] for b in bag if b[0].lower().startswith(bagian_)]
    return list(dict.fromkeys(pilih))


def _tampil_bagian(bag, aktif):
    for i, (rel, judul, n, ok) in enumerate(bag, 1):
        tanda = "x" if aktif is None or rel in aktif else " "
        isi = f"{ok}/{n} diterjemahkan" if n else ""
        print(f"  [{tanda}] {i:>2}. {rel:<44} {isi}")


def menu_inject(pr):
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ekstrak dulu.")
        return
    while True:
        st = baca_status_inject(pr)
        aktif = st.get("aktif")
        bag = daftar_bagian(pr, data)
        print()
        UI.menu("Inject", [(None, [
            ("1", "Inject SEMUA bagian"),
            ("2", "Pilih bagian yang di-inject (bagian lain kembali ke asli) - untuk mencoba dulu"),
            ("3", "Tambah bagian ke yang aktif"),
            ("4", "Lepas bagian dari yang aktif"),
            ("5", "Inject ulang dengan pilihan sekarang (mis. setelah mengedit terjemahan)"),
            ("0", "Kembali")])],
            status=["Aktif sekarang: " + ("SEMUA bagian" if aktif is None else f"{len(aktif)} dari {len(bag)} bagian"),
                    "Setiap Inject = file asli + bagian aktif, lalu diverifikasi & dibuat titik pulih."])
        p = tanya("Pilih", "0")
        if p == "0":
            return
        if p == "1":
            aksi_inject(pr, None)
            return
        if p == "5":
            aksi_inject(pr)
            return
        if p in ("2", "3", "4"):
            _tampil_bagian(bag, aktif)
            print("Ketik nomor (1,3,5-7), awal nama (mis. dialog, database/item), atau 'semua'.")
            pil = _urai_pilihan(tanya("Bagian"), bag)
            if not pil:
                print("Tidak ada yang dipilih.")
                continue
            kini = [b[0] for b in bag] if aktif is None else list(aktif)
            if p == "2":
                baru = pil
            elif p == "3":
                baru = list(dict.fromkeys(kini + pil))
            else:
                baru = [x for x in kini if x not in pil]
            print(f"Akan di-inject {len(baru)} bagian: " + ", ".join(baru[:8]) + (" ..." if len(baru) > 8 else ""))
            if tanya("Lanjut? (y/n)", "y").lower().startswith("y"):
                aksi_inject(pr, None if set(baru) >= {b[0] for b in bag} else baru)
            return


def menu_pulihkan(pr):
    while True:
        titik = daftar_titik(pr)
        print()
        UI.menu("Pulihkan", [(None, [
            ("1", "Batalkan inject terakhir (kembali ke titik sebelumnya)"),
            ("2", "Pilih titik pulih dari riwayat"),
            ("3", "Lepas bagian tertentu (inject ulang tanpa bagian itu)"),
            ("4", "Kembalikan file game tertentu ke asli"),
            ("5", "Kembalikan SEMUA ke asli", "bahaya"),
            ("0", "Kembali")])], status=[f"Titik pulih tersimpan: {len(titik)} (maks {SET.get('riwayat_maks', 5)})"])
        p = tanya("Pilih", "0")
        if p == "0":
            return
        if p == "1":
            if not titik:
                print("Belum ada riwayat inject.")
                continue
            terakhir = titik[-1][0]
            if len(titik) >= 2:
                n = pulihkan_titik(pr, titik[-2][0])
                print(f"Kembali ke titik {titik[-2][0]} ({titik[-2][1].get('waktu')}): {n} file dipulihkan.")
            else:
                n = reset_ke_asli(pr)
                st = baca_status_inject(pr)
                st["aktif"] = []
                tulis_status_inject(pr, st)
                sinkron_dari_status(pr)
                print(f"Itu inject pertama: game dikembalikan ke asli ({n} file). Bagian aktif dikosongkan.")
            shutil.rmtree(os.path.join(pr.dir_riwayat, terakhir), ignore_errors=True)
        elif p == "2":
            if not titik:
                print("Belum ada riwayat inject.")
                continue
            for i, (n_, m) in enumerate(titik, 1):
                ak = m.get("aktif")
                print(f"  {i}. {m.get('waktu')}  | {len(m.get('file', []))} file, {m.get('ukuran_mb', 0)} MB | bagian: "
                      + ("semua" if ak is None else ", ".join(ak[:4]) + (" ..." if len(ak) > 4 else "")))
            v = tanya("Nomor titik", str(len(titik)))
            if v.isdigit() and 1 <= int(v) <= len(titik):
                n = pulihkan_titik(pr, titik[int(v) - 1][0])
                print(f"Game kini seperti sesudah inject {titik[int(v) - 1][1].get('waktu')} ({n} file).")
        elif p == "3":
            data = muat_entries(pr)
            if not data:
                continue
            bag = daftar_bagian(pr, data)
            aktif = baca_status_inject(pr).get("aktif")
            _tampil_bagian(bag, aktif)
            pil = _urai_pilihan(tanya("Bagian yang dilepas"), bag)
            if pil:
                kini = [b[0] for b in bag] if aktif is None else list(aktif)
                aksi_inject(pr, [x for x in kini if x not in pil])
        elif p == "4":
            ubah = file_berubah(pr)
            dibuat = pr.daftar_dibuat()
            daftar = [(r, s_, d) for s_, d, r in ubah] + [(os.path.relpath(x, pr.folder), None, x) for x in dibuat if os.path.exists(x)]
            if not daftar:
                print("Tidak ada file game yang berbeda dari asli.")
                continue
            for i, (r, s_, _) in enumerate(daftar, 1):
                print(f"  {i:>3}. {r}" + ("  (file buatan program, akan dihapus)" if s_ is None else ""))
            for k in [int(x) for x in re.findall(r"\d+", tanya("Nomor file (boleh beberapa: 1,4)"))]:
                if 1 <= k <= len(daftar):
                    r, s_, d = daftar[k - 1]
                    if s_ is None:
                        os.remove(d)
                    else:
                        shutil.copy2(s_, d)
                    print(f"  {r} dikembalikan.")
        elif p == "5":
            if tanya("Kembalikan SEMUA file game ke asli? (y/n)", "n").lower().startswith("y"):
                aksi_pulihkan(pr)


def aksi_inject(pr, aktif=False):
    """aktif: None = semua bagian, list = hanya bagian itu, False (bawaan) = pakai pilihan terakhir (status_inject.json).
    Setiap Inject membangun ulang file game dari salinan ASLI + semua bagian aktif, memverifikasi hasilnya,
    lalu menyimpan titik pulih."""
    print(f"\n== INJECT: {pr.nama} ({pr.engine}) ==")
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ekstrak dulu.")
        return False
    st = baca_status_inject(pr)
    if aktif is False:
        aktif = st.get("aktif")
    INJEK["tinjau"] = aktif is None or REL_TINJAU in aktif
    INJEK["gambar"] = aktif is None or "gambar" in aktif
    semua_entries = data["entries"]
    peta = data.get("nama_peta") or {}
    entries = [e for e in semua_entries if aktif is None or bagian_untuk(e, pr.engine, peta)[0] in aktif]
    if aktif is not None:
        print(f"Bagian aktif: {len(aktif)} ({', '.join(aktif[:6])}{' ...' if len(aktif) > 6 else ''})")
    n_reset = reset_ke_asli(pr)
    if n_reset:
        print(f"  {n_reset} file game dikembalikan ke asli dulu (dibangun ulang dari salinan asli).")
    if pr.engine in ("MV", "MZ", "RGSS"):
        nk = cek_kembar_db(entries)
        if nk:
            print(f"  [!] {nk} nama/istilah diterjemahkan SAMA padahal aslinya berbeda -> tidak disuntik (lihat inject_dilewati.txt)")
    nb = bersihkan_gema(entries, pola_engine(pr))
    if nb:
        simpan_teks(pr, data)
        print(f"{nb} terjemahan dirapikan otomatis (salinan teks asli / sisa huruf Jepang ringan).")
    sudah = sum(1 for e in entries if e["translation"].strip() and e["translation"] != e["original"])
    ada_gambar = os.path.isdir(folder_gambar(pr)) and any(fs for _, _, fs in os.walk(folder_gambar(pr)))
    if not sudah and not ada_gambar:
        if aktif is not None and any(x["translation"].strip() for x in semua_entries):
            print("Bagian yang dipilih belum berisi terjemahan. Game dibiarkan seperti aslinya.")
            st["aktif"] = aktif
            tulis_status_inject(pr, st)
        else:
            print("Belum ada terjemahan. Jalankan Terjemahkan dulu.")
        return False
    lap = Laporan()
    if pr.engine in ("MV", "MZ", "RGSS"):
        w = hitung_lebar(entries)
        k = siapkan_kotak(pr, data)
        if k:
            nw = sum(1 for e in entries if e.get("wajah"))
            if k.get("dari_asli"):
                print(f"Lebar kotak menurut pengaturan game {k['area_asli']}px, tetapi baris asli terpanjang hanya muat ~{k['area']}px "
                      f"(game memakai tata letak khusus); batas diturunkan mengikuti teks asli.")
            print(f"Kotak dialog dibaca dari game ({k['sumber']}): area teks {k['area']}px, dengan foto wajah {k['area_wajah']}px, "
                  f"font {k['ukuran_font']}px" + (f" ({os.path.basename(k['font_path'])}, diukur per piksel)" if k["font_path"] else " (lebar huruf diperkirakan)")
                  + f"; {nw} dialog berfoto wajah.")
        elif pr.engine in ("MV", "MZ", "RGSS") and SET.get("mode_bungkus", "otomatis") == "otomatis" and not data.get("info_wajah"):
            print("[Info] Hasil ekstrak ini dibuat versi lama (belum mencatat dialog berfoto wajah). Jalankan Ekstrak ulang (menu 1; terjemahan dipertahankan) agar lebar kotak dibaca dari game.")
        if k:
            pass
        elif w:
            print(f"Lebar baris dialog: {SET['mode_bungkus']} (acuan {w} kolom; tiap dialog mengikuti lebar teks aslinya)")
    if pr.engine == "TYRANO":
        n = tyrano_inject(pr, entries, lap)
    elif pr.engine in ("MV", "MZ"):
        n = mv_inject(pr, entries, lap)
    elif pr.engine == "RGSS":
        n = rgss_inject(pr, entries, lap)
    elif pr.engine == "RENPY":
        n = renpy_inject(pr, entries, lap)
    elif pr.engine == "KIRIKIRI":
        n = kiri_inject(pr, entries, lap)
    elif pr.engine == "GODOT":
        n = godot_inject(pr, entries, lap)
    elif pr.engine == "UNITY":
        n = unity_inject(pr, entries, lap)
    elif pr.engine in VN_ENGINE:
        n = VN_ENGINE[pr.engine]["inject"](pr, entries, lap)
    else:
        print("Engine belum didukung.")
        return False
    kb = getattr(pr, "bayangan", None)
    if pr.engine == "TYRANO" and kb and not pr.kemasan:
        path, tipe = kb
        if (os.path.isfile(os.path.join(pr.root, "index.html")) or os.path.isfile(os.path.join(pr.root, "package.json"))
                or ci(pr.root, "data") or ci(pr.root, "tyrano")):
            hilang = []
            if tipe == "asar":
                try:
                    ada = set()
                    for dp, dn, fn in os.walk(pr.root):
                        for x in fn:
                            ada.add(os.path.relpath(os.path.join(dp, x), pr.root).replace(os.sep, "/"))
                    hilang = sorted(daftar_asar(path) - ada)
                except Exception as ex:
                    hilang = [f"(gagal membaca {os.path.basename(path)}: {ex})"]
            if hilang and tipe == "asar" and not hilang[0].startswith("(gagal"):
                nb = os.path.basename(path)
                print(f"[!] Folder hasil bongkaran kurang {len(hilang)} file dibanding isi {nb}, mis. {', '.join(hilang[:3])}")
                print(f"    Folder yang tidak lengkap membuat game gagal jalan (mis. ERR_CONNECTION_REFUSED di emulator).")
                print(f"    Dilengkapi dari {nb}: hanya file yang belum ada yang disalin, file yang sudah ada tidak ditimpa.")
                if tanya("Lengkapi folder dari " + nb + " sekarang? (y/n)", "y").lower().startswith("y"):
                    nn = lengkapi_dari_asar(path, pr.root)
                    print(f"    {nn} file dilengkapi.")
                    hilang = []
            if hilang:
                print(f"[!] {os.path.basename(path)} TIDAK dibungkus ulang: folder hasil bongkaran kurang {len(hilang)} file dibanding isi {os.path.basename(path)}.")
                print(f"    Contoh yang hilang: {', '.join(hilang[:5])}")
                print(f"    Bungkus ulang akan merusak game, jadi dilewati. Bongkar ulang {os.path.basename(path)} utuh ke folder itu dulu.")
            else:
                pr.cadangkan(path)
                (buat_zip if tipe == "zip" else buat_asar)(pr.root, path)
                print(f"{os.path.basename(path)} ada di samping folder hasil bongkaran, dan engine memakai kemasan itu lebih dulu.")
                print(f"  -> sudah dibungkus ulang dari folder hasil bongkaran (asli aman di _asli/).")
        else:
            print(f"[!] Ada {os.path.basename(path)} di samping folder ini; engine bisa memakainya dan mengabaikan folder yang diubah.")
            print(f"    (folder {pr.root} tidak berisi index.html/package.json/data, jadi tidak dibungkus otomatis)")
    ng, masalah_g = salin_gambar(pr) if INJEK["gambar"] else (0, [])
    if ng or masalah_g:
        print(f"{ng} berkas gambar pengganti disalin dari {folder_gambar(pr)}")
        for rel, ket in masalah_g:
            print(f"  [Gambar dilewati] {rel}: {ket}")
    rusak = verifikasi_inject(pr)
    for rel, alasan in rusak:
        print(f"  [VERIFIKASI GAGAL] {rel}: {alasan} -> file ini dikembalikan ke asli.")
    if SET.get("pakai_kamus", True) and SET.get("kamus_global", True):
        # kamus global diisi dari hasil yang BENAR-BENAR tersuntik (bagian aktif, tidak dilewati, file lolos verifikasi)
        lewat = {(a, b) for a, b, _ in lap.dilewati}
        gagal_file = {os.path.basename(r) for r, _ in rusak}
        pola_k = pola_engine(pr)
        aman = [e for e in entri_aktif_aman(pr, data, pola_k, aktif)
                if (e.get("file"), e.get("path")) not in lewat and os.path.basename(e.get("file", "")) not in gagal_file]
        sinkron_global(pr, aman, pola_k)
    selesai_inject_kemasan(pr)
    print(f"{lap.dipakai} entri disuntikkan ke {n} file. File asli aman di: {pr.asli}")
    if lap.dilewati:
        f = os.path.join(pr.kerja, "inject_dilewati.txt")
        with open(f, "w", encoding="utf-8") as o:
            o.write("\n".join(f"{a} | {b} | {c}" for a, b, c in lap.dilewati))
        print(f"{len(lap.dilewati)} entri dilewati (teks asli dipakai). Rinciannya: {f}")
    titik = simpan_titik_pulih(pr, aktif)
    st["aktif"] = aktif
    tulis_status_inject(pr, st)
    if titik:
        print(f"Titik pulih dibuat: {titik} (menu 4 untuk membatalkan / kembali ke titik ini)")
    return True


def sinkron_dari_status(pr):
    """Kamus global mengikuti bagian yang sedang aktif di game (setelah Pulihkan / batal inject)."""
    if not (SET.get("pakai_kamus", True) and SET.get("kamus_global", True)) or not ada_teks(pr):
        return
    pola = pola_engine(pr)
    sinkron_global(pr, entri_aktif_aman(pr, muat_teks(pr), pola), pola, tampil=False)


def aksi_pulihkan(pr):
    n = pr.pulihkan_semua()
    st = baca_status_inject(pr)
    st["aktif"] = []
    tulis_status_inject(pr, st)
    sinkron_dari_status(pr)
    if n == 0:
        print("Tidak ada yang perlu dipulihkan (game belum diubah).")
    else:
        print(f"{n} file dikembalikan/dihapus ke kondisi asli. Hasil terjemahan (folder teks/) tetap ada; Inject lagi kapan saja.")


def aksi_status(pr):
    data = muat_entries(pr)
    print(f"\nGame   : {pr.nama}\nEngine : {pr.engine} {pr.varian}\nIsi    : {pr.root}")
    if pr.kemasan:
        print(f"Kemasan: {os.path.basename(pr.kemasan[0])} ({pr.kemasan[1]})")
    print(f"Cadangan asli: {'ada' if os.path.isdir(pr.asli) else 'belum'} ({pr.asli})")
    if os.path.isdir(pr.asli):
        sama = beda = hilang = 0
        for r, _, fs in os.walk(pr.asli):
            for f in fs:
                src = os.path.join(r, f)
                rel = os.path.relpath(src, pr.asli)
                if rel.split(os.sep)[0] == "_paket":
                    continue
                dst = os.path.join(pr.folder, rel)
                if not os.path.exists(dst):
                    hilang += 1
                elif os.path.getsize(src) == os.path.getsize(dst) and _baca(src, "rb") == _baca(dst, "rb"):
                    sama += 1
                else:
                    beda += 1
        print(f"  Dibanding game sekarang: {beda} file berbeda (sudah ter-Inject), {sama} sama dengan asli, {hilang} hilang")
    if getattr(pr, "bayangan", None):
        print(f"Kemasan berdampingan: {os.path.basename(pr.bayangan[0])} (ikut dibungkus ulang saat Inject)")
    if not data:
        print("Hasil ekstrak: belum ada")
        return
    es = data["entries"]
    ada = sum(1 for e in es if e["translation"].strip())
    sama = sum(1 for e in es if e["translation"].strip() and e["translation"] == e["original"])
    print(f"Entri  : {len(es)} | terisi {ada} ({sama} disalin apa adanya) | kosong {len(es) - ada}")
    per = Counter(e.get("kind", "?") for e in es if not e["translation"].strip())
    if per:
        print("  kosong per jenis: " + ", ".join(f"{k}={v}" for k, v in per.most_common()))
    ist = baca_istilah(pr)
    mutu = ringkas_mutu(es, ist, pola_engine(pr))
    if mutu:
        per = Counter(k.split(":")[0] for v in mutu.values() for k in v)
        print(f"Peringatan mutu: {len(mutu)} entri (" + ", ".join(f"{k}={v}" for k, v in per.most_common()) + ")")
    if os.path.exists(pr.file_periksa):
        print(f"Perlu dicek: {pr.file_periksa}")


def aksi_reset(pr):
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak belum ada.")
        return
    print("1. Kosongkan SEMUA terjemahan\n2. Kosongkan hanya yang bermasalah (kode berbeda)\n3. Kosongkan yang kena peringatan mutu (agar diterjemahkan ulang)\n0. Batal")
    p = tanya("Pilih", "0")
    pola = pola_engine(pr)
    n = 0
    ist = baca_istilah(pr)
    for e in data["entries"]:
        if p == "3" and e["translation"].strip() and cek_mutu(e, ist, pola):
            e["translation"] = ""
            n += 1
            continue
        if p == "1" or (p == "2" and e["translation"].strip() and e["translation"] != e["original"]
                        and not tag_sama(e["original"], e["translation"], pola)):
            if e["translation"]:
                e["translation"] = ""
                n += 1
    if p in ("1", "2", "3"):
        simpan_teks(pr, data)
        print(f"{n} terjemahan dikosongkan.")


# ==========================================================
# MENU
# ==========================================================
def samarkan(k):
    return k[:6] + "..." + k[-3:] if len(k) > 10 else "***"


def menu_pengaturan():
    while True:
        print()
        yt = lambda v: "ya" if v else "tidak"
        UI.menu("Pengaturan", [
            ("API & penyedia", [
                ("1", f"API key Gemini: {len(SET['gemini_keys'])} tersimpan", "", "Tambah key baru (gratis di aistudio.google.com)"),
                ("2", f"API key Groq: {len(SET['groq_keys'])} tersimpan", "", "Tambah key baru (gratis di console.groq.com)"),
                ("40", f"API key OpenRouter: {len(SET.get('openrouter_keys', []))} tersimpan", "", "Tambah key baru; hanya model gratis (:free) yang dipakai"),
                ("3", "Lihat / hapus API key"),
                ("6", f"Penyedia utama: {SET['penyedia_utama']}", "", "AI yang dicoba lebih dulu; yang lain jadi cadangan"),
                ("24", f"Penyedia lain (kompatibel OpenAI): {len(SET['penyedia_lain'])} terpasang"),
                ("15", "Cek AI", "", "Uji key, model yang bisa dipakai, dan sisa kuota")]),
            ("Penerjemahan", [
                ("5", f"Bahasa sumber: {SET['bahasa_sumber']}"),
                ("41", f"Bahasa tujuan: {bahasa_tujuan()}", "", "Indonesia | Inggris (hasil terjemahan)"),
                ("10", f"Hanya terjemahkan bahasa sumber: {yt(SET['saring_bahasa'])}", "", "Teks berbahasa lain dibiarkan apa adanya"),
                ("4", f"Pekerja paralel: {SET['pekerja'] or 'otomatis'}", "", "0 = otomatis; isi 1-2 bila sering kena limit"),
                ("16", f"Perkiraan + uji 30 baris: {yt(SET['konfirmasi_mulai'])}", "", "Tampilkan perkiraan waktu dan tawarkan uji coba sebelum mulai"),
                ("18", f"Analisis awal cerita & tokoh: {SET['analisis_awal']}", "", "tanya | otomatis | mati"),
                ("26", f"Format balasan AI: {SET['format_balasan']}", "", "otomatis = JSON bila model mendukung; baris = cara lama"),
                ("20", f"Nama diri: {SET['aturan_nama']}", "", "romaji = nama orang/tempat/item tidak diartikan, Jepang ditulis Romaji; bebas = ikut glosarium")]),
            ("Kamus & istilah", [
                ("12", f"Pakai kamus: {yt(SET['pakai_kamus'])}"),
                ("13", f"Kamus global antar game: {yt(SET['kamus_global'])}", "", "Diisi otomatis saat Inject, dipakai di game lain"),
                ("28", f"Batas kalimat mirip: {int(float(SET.get('batas_mirip', 0.85)) * 100)}%", "", "Kalimat semirip ini dijadikan referensi dari kamus")]),
            ("Baris & kotak teks (RPG Maker)", [
                ("7", f"Bungkus baris dialog: {SET['mode_bungkus']}{' ' + str(SET['lebar_bungkus']) if SET['mode_bungkus'] == 'tetap' else ''}", "", "otomatis | mati | angka huruf per baris"),
                ("22", f"Faktor lebar baris: {SET['faktor_lebar']}", "", "Untuk mode otomatis; makin kecil makin pendek"),
                ("8", f"Maks baris per kotak: {SET['maks_baris_kotak']}"),
                ("23", f"Isi baris penuh dulu: {yt(SET['rapikan_paragraf'])}", "", "tidak = pertahankan pindah baris dari AI"),
                ("29", f"Batasi lebar teks menu/nama: {yt(SET.get('batas_ui', True))}", "", "Teks yang kepanjangan kembali ke asli"),
                ("30", f"Toleransi lebar menu: {int(float(SET.get('toleransi_ui', 1.3)) * 100)}%", "", "Dari lebar teks asli")]),
            ("Ekstrak teks (RPG Maker)", [
                ("17", f"Database & System: {SET['db_mode']}", "", "aman | dialog | semua"),
                ("9", f"Ikut ekstrak teks .js (MV/MZ): {yt(SET['sertakan_js'])}"),
                ("25", f"Pisahkan teks berisiko: {yt(SET['ekstrak_tinjau'])}", "", "Komentar/script/plugin ke perlu_tinjau/skrip_dan_komentar.json"),
                ("19", f"Comment & Script event (VX/Ace/XP): {yt(SET['rgss_skrip_teks'])}"),
                ("14", f"File data yang dilewati: {len(SET['rgss_lewati'])} file", "", ", ".join(SET['rgss_lewati']) or "(tidak ada)")]),
            ("Lainnya", [
                ("21", f"Ukuran gambar pengganti: {SET['gambar_ukuran']}", "", "pad | crop | resize | otomatis | mati"),
                ("27", f"Titik pulih Inject disimpan: {SET['riwayat_maks']}"),
                ("31", f"Tingkat kompres Android: {SET.get('tingkat_kompres', 'sedang')}", "", "ringan | sedang 85% | kuat 75%"),
                ("11", f"Buat patch.xp3 (KiriKiri): {yt(SET['buat_patch_xp3'])}")]),
            (None, [("0", "Kembali")]),
        ])
        p = tanya("Pilih", "0")
        if p == "0":
            break
        if p in ("1", "2", "40"):
            k = bersihkan_key(tanya("Tempel API key (kosong = batal)"))
            if k and len(k) < 20:
                print("Itu bukan API key (terlalu pendek). Salin seluruh key dari situs penyedia lalu tempel.")
            elif k:
                SET.setdefault({"1": "gemini_keys", "2": "groq_keys"}.get(p, "openrouter_keys"), []).append(k)
                print("API key tersimpan.")
        elif p == "3":
            semua = [("gemini_keys", i, k) for i, k in enumerate(SET["gemini_keys"])] + \
                    [("groq_keys", i, k) for i, k in enumerate(SET["groq_keys"])] + \
                    [("openrouter_keys", i, k) for i, k in enumerate(SET.get("openrouter_keys", []))]
            for n, (jenis, i, k) in enumerate(semua, 1):
                print(f"  {n}. {jenis[:-5]:10s} {samarkan(k)}")
            h = tanya("Nomor yang dihapus (kosong = batal)")
            if h.isdigit() and 1 <= int(h) <= len(semua):
                jenis, i, _ = semua[int(h) - 1]
                SET[jenis].pop(i)
        elif p == "4":
            v = tanya("Jumlah pekerja (0 = otomatis)", str(SET["pekerja"]))
            SET["pekerja"] = max(0, int(v)) if v.isdigit() else SET["pekerja"]
        elif p == "5":
            v = tanya("otomatis / Jepang / Inggris / Spanyol", SET["bahasa_sumber"]).capitalize()
            SET["bahasa_sumber"] = v if v in ("Jepang", "Inggris", "Spanyol") else "otomatis"
            if SET["bahasa_sumber"] != "otomatis":
                SET["saring_bahasa"] = tanya(f"Bahasa selain {SET['bahasa_sumber']} dibiarkan apa adanya? (y/n)", "y").lower().startswith("y")
            else:
                SET["saring_bahasa"] = False
        elif p == "41":
            SET["bahasa_tujuan"] = "Inggris" if bahasa_tujuan() == "Indonesia" else "Indonesia"
            print(f"Bahasa tujuan: {nama_tujuan()}. Kamus global terpisah per bahasa tujuan.")
        elif p == "10":
            SET["saring_bahasa"] = not SET["saring_bahasa"]
        elif p == "12":
            SET["pakai_kamus"] = not SET["pakai_kamus"]
        elif p == "13":
            SET["kamus_global"] = not SET["kamus_global"]
        elif p == "11":
            SET["buat_patch_xp3"] = not SET["buat_patch_xp3"]
        elif p == "17":
            print("aman  : dialog + deskripsi/pesan + nama/istilah yang TIDAK dipakai script/plugin (disarankan)")
            print("dialog: hanya teks event; database & System tidak disentuh")
            print("semua : semua nama ikut diterjemahkan (berisiko: menu/item bisa rusak bila game mencari lewat nama)")
            v = tanya("Mode", SET["db_mode"]).strip().lower()
            SET["db_mode"] = v if v in ("aman", "dialog", "semua") else SET["db_mode"]
            print("Jalankan Ekstrak (menu 1) lagi agar mode baru berlaku.")
        elif p == "21":
            urut = ["pad", "crop", "resize", "otomatis", "mati"]
            SET["gambar_ukuran"] = urut[(urut.index(SET["gambar_ukuran"]) + 1) % len(urut)] if SET["gambar_ukuran"] in urut else "pad"
            print(KET_GAMBAR[SET["gambar_ukuran"]])
        elif p == "25":
            SET["ekstrak_tinjau"] = not SET["ekstrak_tinjau"]
            print("perlu_tinjau/skrip_dan_komentar.json: " + ("teks berisiko diekstrak terpisah; diterjemahkan & disuntik hanya bila kamu setujui (boleh: true)." if SET["ekstrak_tinjau"] else "mati (plugin/js masuk teks biasa seperti versi lama; komentar & script tidak diekstrak)."))
        elif p == "20":
            SET["aturan_nama"] = "bebas" if SET["aturan_nama"] == "romaji" else "romaji"
            print("Nama diri: " + ("tidak diartikan; nama Jepang ditulis Romaji (Sakura, Tanaka)." if SET["aturan_nama"] == "romaji" else "bebas, hanya ikut glosarium."))
        elif p == "18":
            urut = ["tanya", "otomatis", "mati"]
            SET["analisis_awal"] = urut[(urut.index(SET["analisis_awal"]) + 1) % 3] if SET["analisis_awal"] in urut else "tanya"
            print({"tanya": "Analisis awal: tampilkan hasilnya dan tawarkan edit sebelum dipakai.",
                   "otomatis": "Analisis awal: langsung dipakai tanpa bertanya.",
                   "mati": "Analisis awal dimatikan: glosarium biasa yang dipakai."}[SET["analisis_awal"]])
        elif p == "19":
            SET["rgss_skrip_teks"] = not SET["rgss_skrip_teks"]
            if SET["rgss_skrip_teks"]:
                print("Aktif. Ekstrak ulang (menu 1) untuk mengambilnya. Teks di Comment (108) dan string Jepang di Script (355) ikut terambil.")
                print("Berisiko kecil: string di Script kadang bukan teks tampilan. Periksa hasilnya di editor sebelum Inject.")
        elif p == "15":
            cek_ai()
        elif p == "16":
            SET["konfirmasi_mulai"] = not SET["konfirmasi_mulai"]
        elif p == "26":
            SET["format_balasan"] = "baris" if SET["format_balasan"] == "otomatis" else "otomatis"
            print("otomatis: AI diminta membalas JSON terstruktur (lebih rapi, tidak ada baris hilang/komentar); "
                  "model yang menolak otomatis kembali ke format baris." if SET["format_balasan"] == "otomatis"
                  else "baris: AI membalas 'ID|terjemahan' per baris (cara lama).")
        elif p == "28":
            v = tanya("Batas mirip dalam persen (70-98; makin tinggi makin ketat)", str(int(float(SET.get("batas_mirip", 0.85)) * 100)))
            if v.isdigit():
                SET["batas_mirip"] = max(70, min(98, int(v))) / 100
        elif p == "29":
            SET["batas_ui"] = not SET.get("batas_ui", True)
        elif p == "30":
            v = tanya("Toleransi lebar dalam persen dari teks asli (100-250)", str(int(float(SET.get("toleransi_ui", 1.3)) * 100)))
            if v.isdigit():
                SET["toleransi_ui"] = max(100, min(250, int(v))) / 100
        elif p == "31":
            v = tanya("Tingkat kompres: 1 ringan | 2 sedang | 3 kuat", "2")
            SET["tingkat_kompres"] = {"1": "ringan", "2": "sedang", "3": "kuat"}.get(v, "sedang")
        elif p == "27":
            v = tanya("Jumlah titik pulih (1-20)", str(SET["riwayat_maks"]))
            if v.isdigit():
                SET["riwayat_maks"] = max(1, min(20, int(v)))
        elif p == "14":
            v = tanya("Nama file dipisah koma ('tidak' = tak ada yang dilewati, 'bawaan' = daftar awal)", "bawaan").strip().lower()
            if v == "bawaan":
                SET["rgss_lewati"] = list(DEFAULT["rgss_lewati"])
            elif v in ("tidak", "kosong", "-"):
                SET["rgss_lewati"] = []
            else:
                SET["rgss_lewati"] = [x.strip() for x in v.replace(".rvdata2", "").split(",") if x.strip()]
        elif p == "6":
            v = tanya("gemini / groq / openrouter", SET["penyedia_utama"]).strip().lower()
            SET["penyedia_utama"] = v if v in PENYEDIA else "gemini"
        elif p == "7":
            print("Angka = jumlah huruf Latin yang muat dalam SATU baris kotak teks (hitung dari screenshot game, lalu kurangi 2-3 untuk aman).")
            v = tanya("otomatis / mati / angka (mis. 56)", "otomatis").strip().lower()
            if v.isdigit() and int(v) > 0:
                SET["mode_bungkus"], SET["lebar_bungkus"] = "tetap", int(v)
            elif v in ("mati", "0"):
                SET["mode_bungkus"] = "mati"
            else:
                SET["mode_bungkus"] = "otomatis"
        elif p == "24":
            pl = SET["penyedia_lain"]
            for n, x in enumerate(pl, 1):
                print(f"  {n}. {x.get('nama')}  {x.get('base')}  {len(x.get('keys', []))} key, {len(x.get('models', []))} model")
            if not pl:
                print("  (belum ada). Contoh: OpenRouter https://openrouter.ai/api/v1 | Cerebras https://api.cerebras.ai/v1 | Mistral https://api.mistral.ai/v1")
            a = tanya("t = tambah | nomor = hapus | kosong = batal").strip().lower()
            if a == "t":
                nm = tanya("Nama singkat (mis. openrouter)").strip()
                base = tanya("Alamat dasar API (berakhir /v1, tanpa /chat/completions)").strip().rstrip("/")
                ks = [x for x in re.split(r"[\s,]+", tanya("Key (pisah spasi/koma)")) if x]
                ms = [x for x in re.split(r"[\s,]+", tanya("Nama model (pisah spasi/koma)")) if x]
                if nm and base.startswith("http") and ks and ms:
                    pl.append({"nama": nm, "base": base, "keys": ks, "models": ms})
                    print("Ditambahkan. Cek dengan menu 11 (Cek AI).")
                else:
                    print("Data tidak lengkap; dibatalkan.")
            elif a.isdigit() and 1 <= int(a) <= len(pl):
                print("Dihapus:", pl.pop(int(a) - 1).get("nama"))
        elif p == "23":
            SET["rapikan_paragraf"] = not SET["rapikan_paragraf"]
        elif p == "22":
            v = tanya("Faktor lebar mode otomatis (0.5-1.2; makin kecil makin pendek barisnya)", str(SET["faktor_lebar"])).replace(",", ".")
            try:
                SET["faktor_lebar"] = min(1.2, max(0.5, float(v)))
            except ValueError:
                pass
        elif p == "8":
            v = tanya("Maks baris", str(SET["maks_baris_kotak"]))
            SET["maks_baris_kotak"] = int(v) if v.isdigit() else 4
        elif p == "9":
            SET["sertakan_js"] = not SET["sertakan_js"]
        simpan_pengaturan()
        try:
            os.chmod(FILE_SET, 0o600)
        except OSError:
            pass


_CACHE_STATUS = {}


def status_game(pr):
    """Baris ringkas kondisi game untuk header menu + langkah berikutnya yang disarankan."""
    if not ada_teks(pr):
        return ["Teks game belum diambil. Mulai dari langkah 1 (tanda ▶ = langkah yang disarankan)."], "1"
    mt = max([os.path.getmtime(os.path.join(r, f)) for r, _, fs in os.walk(pr.dir_teks) for f in fs] or
             [os.path.getmtime(pr.file_json) if os.path.exists(pr.file_json) else 0])
    f_cache = os.path.join(pr.kerja, "status_ringkas.json")     # bertahan antar buka aplikasi
    if _CACHE_STATUS.get(pr.file_json, (None,))[0] != mt:
        try:
            c = baca_json(f_cache)
            if c.get("mt") == mt and c.get("versi") == 1:
                _CACHE_STATUS[pr.file_json] = (mt, c["total"], c["isi"], c["beda"])
        except Exception:
            pass
    if _CACHE_STATUS.get(pr.file_json, (None,))[0] != mt:
        try:
            es = muat_teks(pr)["entries"]
            pola = pola_engine(pr)
            ada = [e for e in es if e["original"].strip()]
            isi = [e for e in ada if e["translation"].strip()]
            beda = sum(1 for e in isi if not tag_sama(e["original"], e["translation"], pola))
            _CACHE_STATUS[pr.file_json] = (mt, len(ada), len(isi), beda)
        except Exception:
            return ["Folder teks/ tidak terbaca."], None
        try:
            simpan_json(f_cache, {"versi": 1, "mt": mt, "total": len(ada), "isi": len(isi), "beda": beda})
        except OSError:
            pass
    _, total, isi, beda = _CACHE_STATUS[pr.file_json]
    persen = int(100 * isi / total) if total else 0
    baris = [f"Terjemahan  {UI.bar_teks(persen)} {persen}%  ({isi} dari {total} baris)"]
    if beda:
        baris.append(f"Perhatian   {beda} baris perlu diperbaiki (kode game beda), belum ikut masuk game. Cek di editor.")
    sorot = "2" if isi < total else "3"
    baris.append("Berikutnya  " + ("lanjutkan menerjemahkan (2)" if sorot == "2" else
                                   "terjemahan lengkap: masukkan ke game (3)"))
    return baris, sorot


def pilih_game():
    """-> (folder, baru_dibongkar) atau None. Daftar: folder game + berkas APK yang belum dibongkar."""
    ada = daftar_game()
    sudah = {os.path.normcase(os.path.abspath(p)) for _, p, _ in ada}
    apks = [a for a in daftar_apk() if os.path.normcase(os.path.abspath(folder_untuk_apk(a))) not in sudah]
    if not ada and not apks:
        print(f"\nTidak ada folder game atau berkas APK di {ROOT}")
        print("Pindahkan folder game (RPG Maker / Tyrano / Ren'Py / KiriKiri / Godot / Unity / NScripter / Artemis / BGI / WillPlus / Siglus / CatSystem2 / Yu-Ris / FVP / Circus / Silky / QLIE / Majiro / Softpal / AGE / Escu:de / Itufuru / EntisGLS / NeXAS / HexenHaus / RPG Maker 2000/2003 / Wolf RPG / Twine / Unreal / GameMaker) atau berkas")
        print(".apk / .apks / .xapk ke folder ini lalu jalankan lagi.")
        return None
    items, grup = [], []
    for n, (nama, p, d) in enumerate(ada, 1):
        tipe = d["engine"] if d["engine"] != "?" else "dalam kemasan"
        apk = " · dari APK" if os.path.isfile(os.path.join(p, APK_INFO)) else ""
        items.append((str(n), f"{nama}  [{tipe}{' ' + d['varian'] if d['varian'] else ''}{apk}]"))
    if items:
        grup.append(("Folder game", items))
    if apks:
        grup.append(("APK (dicek dulu sebelum diterjemahkan)",
                     [(str(len(ada) + k), f"{os.path.basename(a)}  ({fmt_ukuran(os.path.getsize(a))})")
                      for k, a in enumerate(apks, 1)]))
    print()
    UI.menu("Pilih game", grup, kaki="Ketik nomor game lalu Enter (Enter saja = 1, ketik 0 untuk keluar). "
                                     "Game baru? Salin foldernya (atau berkas .apk) ke folder program ini.")
    p = tanya("Pilih game", "1")
    if not p.isdigit() or not (1 <= int(p) <= len(ada) + len(apks)):
        return None
    k = int(p)
    if k <= len(ada):
        return ada[k - 1][1], False
    folder = alur_apk(apks[k - len(ada) - 1])
    return (folder, True) if folder else ("", False)


def dari_apk(pr):
    return os.path.isfile(os.path.join(pr.folder, APK_INFO))


def jalankan_semua(pr, tanya_kemas=True):
    t0 = time.time()
    apk = dari_apk(pr)
    n = 4 if apk else 3
    UI.tahap(1, n, "Ekstrak")
    if not aksi_ekstrak(pr):
        return
    UI.tahap(2, n, "Terjemahkan")
    terjemah(pr)
    if BERHENTI.is_set():                       # dihentikan pengguna: jangan lanjut Inject setengah jadi
        print("\nDihentikan sebelum Inject. Progres terjemahan tersimpan; jalankan lagi untuk melanjutkan.")
        return
    UI.tahap(3, n, "Inject")
    aksi_inject(pr)
    if apk:
        UI.tahap(4, n, "Kemas APK")
        if tanya_kemas and tanya("Cek hasil di editor dulu sebelum dikemas? (y = berhenti di sini, kemas nanti lewat menu K)",
                                 "n").lower().startswith("y"):
            print("Silakan cek di editor, lalu Inject (3) dan Kemas APK (K).")
        else:
            aksi_kemas_apk(pr)
    print(f"\nSemua tahap selesai dalam {fmt_waktu(time.time() - t0)}.")


NAMA_MESIN = {"TYRANO": "TyranoScript", "MV": "RPG Maker MV", "MZ": "RPG Maker MZ", "RGSS": "RPG Maker",
              "RENPY": "Ren'Py", "KIRIKIRI": "KiriKiri/KAG", "GODOT": "Godot", "UNITY": "Unity",
              "NSCRIPTER": "NScripter/ONScripter", "ARTEMIS": "Artemis", "BGI": "BGI/Ethornell", "WILLPLUS": "WillPlus/AdvHD", "SIGLUS": "SiglusEngine",
              "CATSYSTEM2": "CatSystem2", "YURIS": "Yu-Ris", "FVP": "FVP/Favorite", "CIRCUS": "Circus/Adv32",
              "SILKY": "Silky's/AI6WIN", "QLIE": "QLIE",
              "MAJIRO": "Majiro", "SOFTPAL": "Softpal/Unison", "AGE": "AGE/Eushully", "ESCUDE": "Escu:de",
              "ITUFURU": "Itufuru", "ENTIS": "EntisGLS/Cotopha", "NEXAS": "NeXAS", "HEXENHAUS": "HexenHaus",
              "TWINE": "Twine (SugarCube/Harlowe)", "RM2K": "RPG Maker 2000/2003", "WOLF": "Wolf RPG Editor",
              "UNREAL": "Unreal Engine", "GAMEMAKER": "GameMaker"}


def tampil_panduan(pr=None):
    print()
    UI.kotak("Panduan singkat", [
        "Program ini menerjemahkan game dalam 3 langkah:",
        "1. Ambil teks (menu 1): semua kalimat game dikumpulkan ke _kerja/<game>/teks/. Game belum diubah.",
        "2. Terjemahkan (menu 2): kalimat dikirim ke AI. Butuh API key (menu 5). Boleh dihentikan dengan Ctrl+C,"
        " nanti lanjut dari posisi terakhir.",
        "3. Masukkan ke game (menu 3, Inject): terjemahan ditulis ke file game. File asli dicadangkan di _asli/.",
        "",
        "Memperbaiki hasil: buka editor.html di peramban (Chrome), buka file di folder teks/, perbaiki,"
        " simpan, lalu jalankan menu 3 lagi. Lihat menu E.",
        "Ada yang rusak di game? Menu 4 mengembalikan game seperti semula. Terjemahanmu tetap aman.",
        "Game dari HP (APK): taruh berkas .apk di folder program, pilih di daftar game, lalu ikuti langkahnya."
        " Di akhir pilih K untuk membuat APK hasil.",
        "",
        "Istilah: Ekstrak = ambil teks | Inject = masukkan terjemahan | Kode game = potongan seperti \\C[2]"
        " atau [r] yang wajib disalin persis | Kamus = catatan terjemahan yang dipakai ulang."])
    tanya("Tekan Enter untuk kembali", "")


def tampil_panduan_editor(pr):
    print()
    UI.kotak("Memperbaiki terjemahan dengan editor.html", [
        "1. Buka editor.html di peramban (Chrome / Firefox). Di HP: buka lewat aplikasi file atau peramban.",
        "2. Tekan 'Buka file' lalu pilih file di folder:",
        f"   {pr.dir_teks}",
        "   Mulai dari 00_indeks.json untuk melihat daftar semua file.",
        "3. Baca teks asli (atas), perbaiki terjemahan (bawah). Kotak hijau = aman, merah = harus diperbaiki.",
        "4. Tekan 'Simpan': file terunduh. Pindahkan menimpa file lama di folder teks/ (lokasinya tertulis di editor).",
        "5. Kembali ke sini, pilih menu 3 agar perbaikan masuk ke game.",
        "Tombol 'Bantuan' di editor menjelaskan semua istilah dan warna."])
    tanya("Tekan Enter untuk kembali", "")


# ==========================================================
# PENJELAJAH FILE GAME: lihat isi folder & arsip game, buka format khusus (TLG, XYZ, aset MV/MZ terenkripsi,
# tekstur Godot, halaman tekstur GameMaker, ...), ekspor ke format umum, atau ganti dengan versi suntingan.
# ==========================================================
# ---------- gambar KiriKiri: TLG5 / TLG6 (dibaca saja) ----------
def _tlg_slide(inbuf, outlen, text, r):
    """Dekompresi LZSS TLG (jendela 4096). -> (bytearray, r baru)"""
    out = bytearray(outlen)
    o = i = 0
    flags = 0
    n = len(inbuf)
    while i < n and o < outlen:
        flags >>= 1
        if not flags & 256:
            flags = inbuf[i] | 0xff00
            i += 1
            if i >= n:
                break
        if flags & 1:
            mpos = inbuf[i] | ((inbuf[i + 1] & 0xf) << 8)
            mlen = ((inbuf[i + 1] & 0xf0) >> 4) + 3
            i += 2
            if mlen == 18:
                mlen += inbuf[i]
                i += 1
            for _ in range(mlen):
                c = text[mpos]
                if o < outlen:
                    out[o] = c
                o += 1
                text[r] = c
                mpos = (mpos + 1) & 4095
                r = (r + 1) & 4095
        else:
            c = inbuf[i]
            i += 1
            out[o] = c
            o += 1
            text[r] = c
            r = (r + 1) & 4095
    return out, r


def _tlg5(b, p, w, h, warna):
    tinggi_blok = struct.unpack_from("<i", b, p)[0]
    p += 4
    jml_blok = (h - 1) // tinggi_blok + 1
    p += 4 * jml_blok
    gambar = bytearray(w * h * 4)
    text = bytearray(4096)
    r = 0
    baris_atas = None
    for yb in range(0, h, tinggi_blok):
        ylim = min(h, yb + tinggi_blok)
        n = (ylim - yb) * w
        kanal = []
        for _c in range(warna):
            tanda = b[p]
            size = struct.unpack_from("<i", b, p + 1)[0]
            p += 5
            if tanda == 0:
                buf, r = _tlg_slide(b[p:p + size], n, text, r)
            else:
                buf = bytearray(b[p:p + size])
            p += size
            kanal.append(buf)
        for y in range(yb, ylim):
            o = (y - yb) * w
            dst = y * w * 4
            k0, k1, k2 = kanal[0], kanal[1], kanal[2]
            k3 = kanal[3] if warna == 4 else None
            p0 = p1 = p2 = p3 = 0
            for x in range(w):
                c1 = k1[o + x]
                c0 = (k0[o + x] + c1) & 255
                c2 = (k2[o + x] + c1) & 255
                p0 = (p0 + c0) & 255
                p1 = (p1 + c1) & 255
                p2 = (p2 + c2) & 255
                if k3 is not None:
                    p3 = (p3 + k3[o + x]) & 255
                d = dst + x * 4
                if baris_atas is None:
                    gambar[d], gambar[d + 1], gambar[d + 2] = p0, p1, p2
                    gambar[d + 3] = p3 if k3 is not None else 255
                else:
                    u = baris_atas + x * 4
                    gambar[d] = (p0 + gambar[u]) & 255
                    gambar[d + 1] = (p1 + gambar[u + 1]) & 255
                    gambar[d + 2] = (p2 + gambar[u + 2]) & 255
                    gambar[d + 3] = (p3 + gambar[u + 3]) & 255 if k3 is not None else 255
            baris_atas = dst
    return gambar


_TLG6_GOLOMB = [[3, 7, 15, 27, 63, 108, 223, 448, 130], [3, 5, 13, 24, 51, 95, 192, 384, 257],
                [2, 5, 12, 21, 39, 86, 155, 320, 384], [2, 3, 9, 18, 33, 61, 129, 258, 511]]
_TLG6_BL = None


def _tlg6_tabel():
    global _TLG6_BL
    if _TLG6_BL is None:
        t = [[0] * 4 for _ in range(4 * 2 * 128)]
        for n in range(4):
            a = 0
            for i in range(9):
                for _ in range(_TLG6_GOLOMB[n][i]):
                    t[a][n] = i
                    a += 1
        _TLG6_BL = t
    return _TLG6_BL


def _tlg6_golomb(bits, jml):
    """Urai nilai golomb TLG6 (tiruan persis TVPTLG6DecodeGolombValues) -> list byte."""
    tabel = _tlg6_tabel()
    bits = bytes(bits) + b"\0" * 16
    u32 = lambda i: int.from_bytes(bits[i:i + 4], "little")
    out = [0] * jml
    n, a = 3, 0
    bi, bp = 0, 1
    nol = (bits[0] & 1) == 0

    def gamma():
        nonlocal bi, bp
        hitung = 0
        while True:
            t = (u32(bi) >> bp) & 4095
            if t:
                b = (t & -t).bit_length()
                hitung += b
                break
            hitung += 12
            bp += 12
            bi += bp >> 3
            bp &= 7
        bp += b
        bi += bp >> 3
        bp &= 7
        return hitung - 1

    px = 0
    while px < jml:
        bc = gamma()
        count = (1 << bc) + ((u32(bi) >> bp) & ((1 << bc) - 1))
        bp += bc
        bi += bp >> 3
        bp &= 7
        if nol:
            px += count
        else:
            for _ in range(count):
                k = tabel[a][n]
                t = u32(bi) >> bp
                if t:
                    b = 0
                    bc = 0
                    while True:
                        tt = t & 4095
                        if tt:
                            b = (tt & -tt).bit_length()
                            bc += b
                            break
                        bc += 12
                        bp += 12
                        bi += bp >> 3
                        bp &= 7
                        t = u32(bi) >> bp
                    bc -= 1
                else:
                    bi += 5
                    bc = bits[bi - 1]
                    bp = 0
                    t = u32(bi)
                    b = 0
                v = (bc << k) + ((t >> b) & ((1 << k) - 1))
                sign = (v & 1) - 1
                v >>= 1
                a += v
                if px < jml:
                    out[px] = ((v ^ sign) + sign + 1) & 255
                px += 1
                bp += b + k
                bi += bp >> 3
                bp &= 7
                n -= 1
                if n < 0:
                    a >>= 1
                    n = 3
        nol = not nol
    return out


def _tlg_med(a, b, c, v):
    # per kanal: median edge detector lalu + v
    hasil = 0
    for s in (0, 8, 16, 24):
        x, y, z = (a >> s) & 255, (b >> s) & 255, (c >> s) & 255
        lo, hi = (x, y) if x < y else (y, x)
        if z >= hi:
            m = lo
        elif z <= lo:
            m = hi
        else:
            m = x + y - z
        hasil |= ((m + ((v >> s) & 255)) & 255) << s
    return hasil


def _tlg_avg(a, b, _c, v):
    hasil = 0
    for s in (0, 8, 16, 24):
        m = (((a >> s) & 255) + ((b >> s) & 255) + 1) >> 1
        hasil |= ((m + ((v >> s) & 255)) & 255) << s
    return hasil


# filter korelasi warna TLG6: (R, G, B) baru dari (R, G, B) mentah
_TLG6_KORELASI = [
    lambda R, G, B: (R, G, B),
    lambda R, G, B: (R + G, G, B + G),
    lambda R, G, B: (R + B + G, G + B, B),
    lambda R, G, B: (R, G + R, B + R + G),
    lambda R, G, B: (2 * R + B + G, G + B + R, B + R),
    lambda R, G, B: (R, G + B + R, B + R),
    lambda R, G, B: (R, G, B + G),
    lambda R, G, B: (R, G + B, B),
    lambda R, G, B: (R + G, G, B),
    lambda R, G, B: (R + B, G + R + B, B + G + R + B),
    lambda R, G, B: (R, G + R, B + R),
    lambda R, G, B: (R + B, G + B, B),
    lambda R, G, B: (R + B, G + R + B, B),
    lambda R, G, B: (R + B + G, G + R + B + G, B + G),
    lambda R, G, B: (2 * R + B + G, G + R, B + G + R),
    lambda R, G, B: (R + 2 * B, G + 2 * B, B),
]


def _tlg6_warna(v, kode):
    R, G, B = _TLG6_KORELASI[kode]((v >> 16) & 255, (v >> 8) & 255, v & 255)
    return (v & 0xff000000) | ((R & 255) << 16) | ((G & 255) << 8) | (B & 255)


def _tlg6(b, p, w, h, warna):
    p += 4                                          # max_bit_length
    xbc = (w - 1) // 8 + 1
    ybc = (h - 1) // 8 + 1
    main_count = w // 8
    fraction = w - main_count * 8
    text = bytearray(4096)
    q = 0
    for i in range(32):
        for j in range(16):
            for v in (i, i, i, i, j, j, j, j):
                text[q] = v
                q += 1
    n = struct.unpack_from("<i", b, p)[0]
    p += 4
    ft, _ = _tlg_slide(b[p:p + n], xbc * ybc, text, 0)
    p += n
    nol_warna = 0xff000000 if warna == 3 else 0
    img = [0] * (w * h)
    prev = [nol_warna] * w
    prev_i = 0
    prev_buf = prev
    for y in range(0, h, 8):
        ylim = min(h, y + 8)
        jml = (ylim - y) * w
        pix = [0] * (jml + 1)
        for c in range(warna):
            bl = struct.unpack_from("<i", b, p)[0]
            p += 4
            metode = (bl >> 30) & 3
            bl &= 0x3fffffff
            nb = (bl + 7) // 8
            bits = b[p:p + nb]
            p += nb
            if metode != 0:
                raise ValueError("metode entropi TLG6 belum didukung")
            nilai = _tlg6_golomb(bits, jml)
            if c == 0 and warna != 1:
                for i in range(jml):
                    pix[i] = nilai[i]
            else:
                geser = c * 8
                mask = ~(0xff << geser) & 0xffffffff
                for i in range(jml):
                    pix[i] = (pix[i] & mask) | (nilai[i] << geser)
        if warna == 1:
            pix = [v * 0x010101 for v in pix]
        ftb = (y // 8) * xbc
        skip = (ylim - y) * 8
        for yy in range(y, ylim):
            cur = yy * w
            arah = (yy & 1) ^ 1
            oddskip = (ylim - yy - 1) - (yy - y)
            for (sb, bl, lebar_awal) in ((0, main_count, min(w, 8)), (main_count, xbc, min(fraction, 8))):
                if sb >= bl:
                    continue
                inp = lebar_awal * (yy - y)
                if sb:
                    pi = prev_i + sb * 8
                    ci_ = cur + sb * 8
                    pp = img[ci_ - 1]
                    up = prev_buf[pi - 1]
                else:
                    pi, ci_ = prev_i, cur
                    pp = up = nol_warna
                inp += skip * sb
                langkah = 1 if arah & 1 else -1
                for i in range(sb, bl):
                    ww = min(8, w - i * 8)
                    if langkah == -1:
                        inp += ww - 1
                    if i & 1:
                        inp += oddskip * ww
                    kode = ft[ftb + i]
                    fn = _tlg_avg if kode & 1 else _tlg_med
                    kw = kode >> 1
                    for _ in range(ww):
                        u = prev_buf[pi]
                        v = _tlg6_warna(pix[inp], kw)
                        pp = fn(pp, u, up, v)
                        up = u
                        img[ci_] = pp
                        ci_ += 1
                        pi += 1
                        inp += langkah
                    if langkah == 1:
                        inp += skip - ww
                    else:
                        inp += skip + 1
                    if i & 1:
                        inp -= oddskip * ww
            prev_buf, prev_i = img, cur
    out = bytearray(w * h * 4)
    for i, v in enumerate(img):
        out[i * 4:i * 4 + 4] = v.to_bytes(4, "little")
    return out


def tlg_baca(b):
    """TLG5/TLG6 (atau dibungkus TLG0 'sds') -> PIL.Image RGBA."""
    from PIL import Image
    p = 0
    if b[:11] == b"TLG0.0\x00sds\x1a":
        p = 15
    kepala = b[p:p + 11]
    if kepala[6:11] != b"\x00raw\x1a":
        raise ValueError("bukan gambar TLG")
    versi = kepala[:6]
    if versi not in (b"TLG5.0", b"TLG6.0"):
        raise ValueError(f"TLG {versi!r} belum didukung (mungkin terenkripsi)")
    warna = b[p + 11]
    if versi == b"TLG6.0":
        w, h = struct.unpack_from("<II", b, p + 15)
        data = _tlg6(b, p + 23, w, h, warna)
    else:
        w, h = struct.unpack_from("<II", b, p + 12)
        data = _tlg5(b, p + 20, w, h, warna)
    im = Image.frombytes("RGBA", (w, h), bytes(data), "raw", "BGRA")
    return im if warna == 4 else im.convert("RGB")


def tlg5_tulis(im):
    """PIL.Image -> bytes TLG5 (blok tanpa kompresi, tetap dibaca KiriKiri apa adanya)."""
    alfa = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
    im = im.convert("RGBA")
    w, h = im.size
    warna = 4 if alfa else 3
    src = im.tobytes("raw", "BGRA")
    tinggi_blok = 4
    out = io.BytesIO()
    out.write(b"TLG5.0\x00raw\x1a" + bytes([warna]) + struct.pack("<III", w, h, tinggi_blok))
    blok = []
    for yb in range(0, h, tinggi_blok):
        ylim = min(h, yb + tinggi_blok)
        kanal = [bytearray() for _ in range(warna)]
        for y in range(yb, ylim):
            baris = y * w * 4
            atas = (y - 1) * w * 4
            sebelum = [0, 0, 0, 0]
            for x in range(w):
                d = baris + x * 4
                selisih = [(src[d + c] - (src[atas + x * 4 + c] if y else 0)) & 255 for c in range(4)]
                hz = [(selisih[c] - sebelum[c]) & 255 for c in range(4)]
                sebelum = selisih
                kanal[0].append((hz[0] - hz[1]) & 255)
                kanal[1].append(hz[1])
                kanal[2].append((hz[2] - hz[1]) & 255)
                if warna == 4:
                    kanal[3].append(hz[3])
        isi = b"".join(b"\x01" + struct.pack("<i", len(k)) + bytes(k) for k in kanal)
        blok.append(isi)
    out.write(b"".join(struct.pack("<i", len(b)) for b in blok))
    for b in blok:
        out.write(b)
    return out.getvalue()


# ---------- gambar RPG Maker 2000/2003: .xyz ----------
def xyz_baca(b):
    from PIL import Image
    if b[:4] != b"XYZ1":
        raise ValueError("bukan gambar XYZ")
    w, h = struct.unpack_from("<HH", b, 4)
    isi = zlib.decompress(b[8:])
    im = Image.frombytes("P", (w, h), isi[768:768 + w * h])
    im.putpalette(isi[:768])
    return im


def xyz_tulis(im):
    from PIL import Image
    if im.mode != "P":
        im = im.convert("RGB").quantize(256, method=Image.Quantize.MEDIANCUT)
    pal = (im.getpalette() or [])[:768]
    pal += [0] * (768 - len(pal))
    w, h = im.size
    return b"XYZ1" + struct.pack("<HH", w, h) + zlib.compress(bytes(pal) + im.tobytes(), 9)


# ---------- penjelajah ----------
PEMISAH_ARSIP = "::"
EKS_JELAJAH = {
    "gambar": (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tga", ".dds", ".tlg", ".xyz", ".rpgmvp", ".png_",
               ".ctex", ".stex", ".jng", ".eri", ".hg3", ".ico"),
    "audio": (".ogg", ".mp3", ".wav", ".m4a", ".opus", ".flac", ".aac", ".mid", ".midi", ".rpgmvo", ".ogg_", ".rpgmvm",
              ".m4a_", ".oggstr", ".sample"),
    "video": (".mp4", ".webm", ".ogv", ".m4v", ".mpg", ".mpeg", ".wmv", ".avi", ".mov"),
    "teks": (".txt", ".json", ".csv", ".tsv", ".ks", ".tjs", ".rpy", ".xml", ".ini", ".cfg", ".lua", ".js", ".html",
             ".htm", ".css", ".md", ".yml", ".yaml", ".nani", ".tres", ".tscn", ".gd", ".po", ".pot", ".scn.txt",
             ".twee", ".tw", ".asd", ".map", ".sql", ".bat", ".sh"),
}
EKS_ARSIP_J = (".rgss3a", ".rgssad", ".rgss2a", ".rpa", ".xp3", ".pck", ".zip", ".apk", ".obb", ".nw", ".win",
               ".droid", ".unx", ".ios", ".dibongkar")
_ARSIP_J = {}          # path -> (mtime, objek arsip)


def _tanda_arsip(path):
    """True bila berkas benar-benar arsip yang bisa dibuka penjelajah (dicek dari tanda tangannya)."""
    try:
        with open(path, "rb") as f:
            k = f.read(16)
    except OSError:
        return False
    return k[:6] == b"RGSSAD" or k[:4] in (b"RPA-", GD_MAGIC, b"PK\x03\x04", b"FORM") or k[:11] == XP3_MAGIC


def jelajah_jenis(nama):
    n = nama.lower()
    if n.endswith(EKS_ARSIP_J):
        return "arsip"
    for j, eks in EKS_JELAJAH.items():
        if n.endswith(eks):
            return j
    return "data"


class ArsipJelajah:
    """Isi arsip game yang bisa dilihat satu per satu: RGSS, RPA (Ren'Py), XP3 (KiriKiri), PCK (Godot), ZIP/APK,
    data.win (GameMaker: halaman tekstur & audio)."""

    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            kepala = f.read(16)
        self.isi = {}                  # nama -> ukuran
        self._baca = {}                # nama -> penunjuk baca
        if kepala[:6] == b"RGSSAD":
            self.jenis = "RGSS"
            import mmap
            with open(path, "rb") as f:
                mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
                try:
                    for nama, off, size, kunci in rgss_indeks(mm):
                        rel = nama.replace("\\", "/").lstrip("/")
                        self.isi[rel] = size
                        self._baca[rel] = (off, size, kunci)
                finally:
                    mm.close()
        elif kepala[:4] == b"RPA-":
            self.jenis = "RPA"
            for nama, ents in rpa_indeks(path).items():
                rel = nama.replace("\\", "/")
                self.isi[rel] = sum(e[1] for e in ents)
                self._baca[rel] = ents
        elif kepala[:11] == XP3_MAGIC:
            self.jenis = "XP3"
            with open(path, "rb") as f:
                for nama, (segs, prot) in xp3_indeks(f).items():
                    self.isi[nama] = sum(s[2] for s in segs)
                    self._baca[nama] = segs
        elif kepala[:4] == GD_MAGIC or path.lower().endswith(".pck"):
            self.jenis = "PCK"
            self.pck = Pck(path)
            if self.pck.terenkripsi:
                raise ValueError("arsip PCK ini terenkripsi")
            for rel, nama in self.pck.daftar().items():
                self.isi[rel] = self.pck.files[nama][1]
                self._baca[rel] = nama
        elif kepala[:4] == b"PK\x03\x04":
            self.jenis = "ZIP"
            with zipfile.ZipFile(path) as z:
                for m in z.infolist():
                    if not m.is_dir():
                        self.isi[m.filename] = m.file_size
                        self._baca[m.filename] = m.filename
        elif kepala[:4] == b"FORM":
            self.jenis = "GameMaker"
            with open(path, "rb") as f:
                b = f.read()
            ch, _ = gm_chunk(b)
            if "TXTR" in ch:
                a, n = ch["TXTR"]
                i, p = 0, a
                while True:
                    p = b.find(b"\x89PNG\r\n\x1a\n", p, a + n)
                    if p < 0:
                        break
                    e = b.find(b"IEND", p, a + n)
                    if e < 0:
                        break
                    nama = f"tekstur/halaman_{i:03d}.png"
                    self.isi[nama] = e + 8 - p
                    self._baca[nama] = (p, e + 8 - p)
                    i, p = i + 1, e + 8
            if "AUDO" in ch:
                a, n = ch["AUDO"]
                jml = struct.unpack_from("<I", b, a)[0]
                for i in range(min(jml, 100000)):
                    ptr = struct.unpack_from("<I", b, a + 4 + 4 * i)[0]
                    if ptr + 4 > len(b):
                        continue
                    ln = struct.unpack_from("<I", b, ptr)[0]
                    data = b[ptr + 4:ptr + 8]
                    eks = ".ogg" if data == b"OggS" else ".wav" if data == b"RIFF" else ".bin"
                    nama = f"audio/audio_{i:04d}{eks}"
                    self.isi[nama] = ln
                    self._baca[nama] = (ptr + 4, ln)
        else:
            raise ValueError("format arsip tidak dikenali")

    def baca(self, nama):
        info = self._baca[nama]
        if self.jenis == "RGSS":
            off, size, kunci = info
            with open(self.path, "rb") as f:
                f.seek(off)
                return rgss_dekripsi(f.read(size), kunci)
        if self.jenis == "RPA":
            data = b""
            with open(self.path, "rb") as f:
                for o, ln, pre in info:
                    f.seek(o)
                    data += pre + f.read(ln - len(pre))
            return data
        if self.jenis == "XP3":
            with open(self.path, "rb") as f:
                return xp3_baca(f, info)
        if self.jenis == "PCK":
            return self.pck.baca(info)
        if self.jenis == "ZIP":
            with zipfile.ZipFile(self.path) as z:
                return z.read(info)
        off, ln = info
        with open(self.path, "rb") as f:
            f.seek(off)
            return f.read(ln)


def _arsip_j(path):
    mt = os.path.getmtime(path)
    lama = _ARSIP_J.get(path)
    if lama and lama[0] == mt:
        return lama[1]
    a = ArsipJelajah(path)
    if len(_ARSIP_J) >= 4:
        _ARSIP_J.pop(next(iter(_ARSIP_J)))
    _ARSIP_J[path] = (mt, a)
    return a


def _jelajah_akar(pr):
    return getattr(pr, "root", None) or pr.folder


def _jelajah_path(pr, rel):
    """'a/b.xp3::image/x.tlg' -> (path asli di disk, nama di dalam arsip atau None). Tidak boleh keluar dari folder game."""
    akar = os.path.realpath(_jelajah_akar(pr))
    luar, _, dalam = rel.partition(PEMISAH_ARSIP)
    luar = luar.strip("/")
    p = os.path.realpath(os.path.join(akar, *[x for x in luar.split("/") if x])) if luar else akar
    if p != akar and not p.startswith(akar + os.sep):
        raise ValueError("jalur di luar folder game")
    return p, (dalam if PEMISAH_ARSIP in rel else None)


def jelajah_daftar(pr, rel=""):
    """Isi satu folder (atau folder di dalam arsip). -> {"jalur", "induk", "isi": [...], "arsip": jenis|None}"""
    p, dalam = _jelajah_path(pr, rel)
    isi, jenis_arsip = [], None
    if dalam is None and os.path.isdir(p):
        for nama in sorted(os.listdir(p), key=lambda s: (not os.path.isdir(os.path.join(p, s)), s.lower())):
            if nama.startswith(".") or nama in ("_asli", "_kerja", "__pycache__"):
                continue
            full = os.path.join(p, nama)
            r = (rel.strip("/") + "/" + nama).lstrip("/")
            if os.path.isdir(full):
                isi.append({"nama": nama, "rel": r, "jenis": "folder"})
            else:
                j = jelajah_jenis(nama)
                if j == "arsip" and not _tanda_arsip(full):
                    j = "data"
                isi.append({"nama": nama, "rel": r + (PEMISAH_ARSIP if j == "arsip" else ""), "jenis": j,
                            "ukuran": os.path.getsize(full)})
    else:
        if not os.path.isfile(p):
            raise ValueError("folder tidak ditemukan")
        a = _arsip_j(p)
        jenis_arsip = a.jenis
        awalan = (dalam or "").strip("/")
        awalan = awalan + "/" if awalan else ""
        folder, berkas = {}, []
        for nama, uk in a.isi.items():
            if not nama.startswith(awalan):
                continue
            sisa = nama[len(awalan):]
            if "/" in sisa:
                d = sisa.split("/", 1)[0]
                folder[d] = folder.get(d, 0) + 1
            else:
                berkas.append((sisa, uk))
        dasar = rel.split(PEMISAH_ARSIP)[0] + PEMISAH_ARSIP
        for d in sorted(folder, key=str.lower):
            isi.append({"nama": d, "rel": dasar + awalan + d, "jenis": "folder", "jumlah": folder[d]})
        for n, uk in sorted(berkas, key=lambda x: x[0].lower()):
            isi.append({"nama": n, "rel": dasar + awalan + n, "jenis": jelajah_jenis(n), "ukuran": uk})
    induk = None
    if rel.strip("/"):
        if PEMISAH_ARSIP in rel:
            luar, dalam = rel.split(PEMISAH_ARSIP, 1)
            dalam = dalam.strip("/")
            induk = (luar + PEMISAH_ARSIP + dalam.rsplit("/", 1)[0]) if "/" in dalam else (luar + PEMISAH_ARSIP if dalam else luar.rsplit("/", 1)[0] if "/" in luar else "")
        else:
            induk = rel.strip("/").rsplit("/", 1)[0] if "/" in rel.strip("/") else ""
    return {"jalur": rel, "induk": induk, "isi": isi, "arsip": jenis_arsip}


def jelajah_data(pr, rel):
    """Isi mentah berkas (dari disk atau dari dalam arsip)."""
    p, dalam = _jelajah_path(pr, rel)
    if dalam is None:
        with open(p, "rb") as f:
            return f.read()
    return _arsip_j(p).baca(dalam.strip("/"))


def _kunci_mv_tebak(pr):
    """Kunci MV/MZ dari System.json; bila tidak ada, ditebak dari kepala PNG terenkripsi mana pun."""
    k = _kunci_mv(pr)
    if k:
        return k
    kepala_png = bytes.fromhex("89504E470D0A1A0A0000000D49484452")
    for r, _, fs in os.walk(_jelajah_akar(pr)):
        for f in fs:
            if f.lower().endswith((".rpgmvp", ".png_")):
                with open(os.path.join(r, f), "rb") as g:
                    b = g.read(32)
                if len(b) == 32:
                    return bytes(x ^ y for x, y in zip(b[16:32], kepala_png))
    return None


def _jenis_isi(b):
    """Tebak isi dari tanda tangan biner -> (jenis, ekstensi, nama format) atau None."""
    tanda = [(b"\x89PNG", "gambar", ".png", "PNG"), (b"\xff\xd8\xff", "gambar", ".jpg", "JPEG"), (b"GIF8", "gambar", ".gif", "GIF"),
             (b"BM", "gambar", ".bmp", "BMP"), (b"DDS ", "gambar", ".dds", "DDS"), (b"XYZ1", "gambar", ".xyz", "XYZ (RPG Maker 2000/2003)"),
             (b"TLG", "gambar", ".tlg", "TLG (KiriKiri)"), (b"OggS", "audio", ".ogg", "Ogg"), (b"ID3", "audio", ".mp3", "MP3"),
             (b"\xff\xfb", "audio", ".mp3", "MP3"), (b"\xff\xf3", "audio", ".mp3", "MP3"), (b"fLaC", "audio", ".flac", "FLAC"),
             (b"MThd", "audio", ".mid", "MIDI"), (b"\x1aE\xdf\xa3", "video", ".webm", "WebM")]
    for t, j, e, n in tanda:
        if b.startswith(t):
            return j, e, n
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "gambar", ".webp", "WebP"
    if b[:4] == b"RIFF" and b[8:12] == b"WAVE":
        return "audio", ".wav", "WAV"
    if b[4:8] == b"ftyp":
        return ("audio", ".m4a", "M4A") if b[8:11] in (b"M4A", b"M4B") else ("video", ".mp4", "MP4")
    return None


def _teks_dari(b):
    if b.startswith(b"\xef\xbb\xbf"):
        return b[3:].decode("utf-8", "replace")
    if b.startswith((b"\xff\xfe", b"\xfe\xff")):
        return b.decode("utf-16", "replace")
    for enc in ("utf-8", "cp932", "gbk"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return None


def _mirip_teks(t):
    if t is None:
        return False
    s = t[:4000]
    if not s:
        return True
    buruk = sum(1 for c in s if (ord(c) < 32 and c not in "\r\n\t") or c == "�")
    return buruk / len(s) < 0.02


def jelajah_urai(pr, nama, b):
    """Ubah isi berkas game ke bentuk yang bisa dilihat. -> dict:
    {"jenis": gambar|audio|video|teks|data, "format", "gambar": PIL.Image?, "audio": (bytes, ekstensi)?, "teks"?, "catatan"?}"""
    n = nama.lower()
    # aset terenkripsi RPG Maker MV/MZ
    if b[:5] == b"RPGMV" or n.endswith(tuple(EKS_ENKRIP_MV)):
        kunci = _kunci_mv_tebak(pr)
        if not kunci:
            return {"jenis": "data", "format": "Aset RPG Maker MV/MZ terenkripsi", "catatan": "Kunci enkripsi tidak ditemukan."}
        isi = mv_buka_aset(b, kunci)
        hasil = jelajah_urai(pr, os.path.splitext(n)[0] + EKS_ENKRIP_MV.get(os.path.splitext(n)[1], ""), isi)
        hasil["format"] = "RPG Maker MV/MZ terenkripsi → " + hasil.get("format", "?")
        return hasil
    # tekstur Godot: PNG/WebP di dalam .ctex/.stex
    if b[:4] in (b"GST2", b"GDST") or n.endswith((".ctex", ".stex")):
        for tanda in (b"\x89PNG", b"RIFF"):
            i = b.find(tanda, 0, 512)
            if i >= 0:
                hasil = jelajah_urai(pr, n + ".bin", b[i:])
                hasil["format"] = "Tekstur Godot → " + hasil.get("format", "?")
                return hasil
        return {"jenis": "data", "format": "Tekstur Godot (terkompresi GPU)", "catatan": "Format tekstur ini belum bisa ditampilkan."}
    if b[:4] == b"TLG0" or b[:6] in (b"TLG5.0", b"TLG6.0"):
        return {"jenis": "gambar", "format": "TLG (KiriKiri)", "gambar": tlg_baca(b)}
    if b[:4] == b"XYZ1":
        return {"jenis": "gambar", "format": "XYZ (RPG Maker 2000/2003)", "gambar": xyz_baca(b)}
    t = _jenis_isi(b)
    if t and t[0] == "gambar":
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(b))
            im.load()
            return {"jenis": "gambar", "format": t[2], "gambar": im}
        except Exception as e:
            return {"jenis": "data", "format": t[2], "catatan": f"Gambar tidak terbaca ({e.__class__.__name__})."}
    if t:
        return {"jenis": t[0], "format": t[2], "audio": (b, t[1])}
    if n.endswith((".tga", ".ico")):
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(b))
            im.load()
            return {"jenis": "gambar", "format": im.format or "gambar", "gambar": im}
        except Exception:
            pass
    teks = None if n.endswith((".exe", ".dll", ".so", ".dylib", ".bin", ".dat", ".pak", ".pck")) else _teks_dari(b[:2_000_000])
    if _mirip_teks(teks):
        return {"jenis": "teks", "format": "Teks", "teks": teks}
    catatan = None
    if n.endswith((".tlg", ".png", ".jpg", ".ogg", ".txt", ".ks", ".tjs")):
        catatan = "Isinya tidak sesuai ekstensi; kemungkinan terenkripsi khusus oleh game ini."
    return {"jenis": "data", "format": "Biner", "catatan": catatan}


def _hex(b, n=512):
    baris = []
    for i in range(0, min(len(b), n), 16):
        p = b[i:i + 16]
        baris.append(f"{i:06x}  {p.hex(' '):<47}  " + "".join(chr(c) if 32 <= c < 127 else "." for c in p))
    return "\n".join(baris)


def _jelajah_cache(pr):
    d = os.path.join(pr.kerja, "_jelajah")
    os.makedirs(d, exist_ok=True)
    lama = sorted((os.path.getmtime(os.path.join(d, f)), f) for f in os.listdir(d))
    for _, f in lama[:-30]:
        try:
            os.remove(os.path.join(d, f))
        except OSError:
            pass
    return d


def _bisa_ganti(pr, rel, hasil):
    """Boleh diganti bila game membaca berkas lepas di jalur itu (berkas lepas, atau arsip RPA/RGSS)."""
    if hasil["jenis"] not in ("gambar", "audio"):
        return False
    if PEMISAH_ARSIP in rel:
        try:
            jenis = _arsip_j(_jelajah_path(pr, rel)[0]).jenis
        except Exception:
            return False
        return jenis in ("RPA", "RGSS")
    return True


def jelajah_tujuan_ganti(pr, rel):
    """Jalur relatif di dalam game tempat berkas pengganti dipasang saat Inject."""
    if PEMISAH_ARSIP not in rel:
        return rel.strip("/")
    luar, dalam = rel.split(PEMISAH_ARSIP, 1)
    p = _jelajah_path(pr, rel)[0]
    jenis = _arsip_j(p).jenis
    dasar = os.path.dirname(luar.strip("/")) if jenis == "RPA" else ""
    return (dasar + "/" + dalam.strip("/")).lstrip("/")


def jelajah_buka(pr, rel):
    """Buka satu berkas untuk dilihat. -> dict ringkas + "pratinjau" (path PNG/audio di cache) atau "teks"."""
    b = jelajah_data(pr, rel)
    nama = rel.rsplit("/", 1)[-1].split(PEMISAH_ARSIP)[-1]
    h = jelajah_urai(pr, nama, b)
    out = {"rel": rel, "nama": nama, "ukuran": len(b), "jenis": h["jenis"], "format": h.get("format", ""),
           "catatan": h.get("catatan"), "bisa_ganti": _bisa_ganti(pr, rel, h)}
    tanda = hashlib.md5(rel.encode("utf-8")).hexdigest()[:12]
    if h.get("gambar") is not None:
        im = h["gambar"]
        out["lebar"], out["tinggi"] = im.size
        cache = os.path.join(_jelajah_cache(pr), tanda + ".png")
        im2 = im if im.mode in ("RGB", "RGBA") else im.convert("RGBA")
        im2.save(cache, "PNG")
        out["pratinjau"] = cache
    elif h.get("audio"):
        data, eks = h["audio"]
        cache = os.path.join(_jelajah_cache(pr), tanda + eks)
        with open(cache, "wb") as f:
            f.write(data)
        out["pratinjau"] = cache
    elif h["jenis"] == "teks":
        t = h["teks"]
        out["teks"] = t[:200_000] + ("\n\n… (dipotong, ekspor untuk melihat semuanya)" if len(t) > 200_000 else "")
    else:
        out["hex"] = _hex(b)
    if out["bisa_ganti"]:
        dipasang = os.path.join(folder_gambar(pr), *jelajah_tujuan_ganti(pr, rel).split("/"))
        out["sudah_diganti"] = os.path.isfile(dipasang)
    return out


def jelajah_ekspor(pr, rel):
    """Simpan berkas dalam format umum (gambar -> PNG, audio/teks apa adanya) ke _kerja/<game>/ekspor/. -> path"""
    b = jelajah_data(pr, rel)
    nama = rel.rsplit("/", 1)[-1].split(PEMISAH_ARSIP)[-1]
    h = jelajah_urai(pr, nama, b)
    d = os.path.join(pr.kerja, "ekspor")
    os.makedirs(d, exist_ok=True)
    dasar = os.path.splitext(nama)[0] or "berkas"
    if h.get("gambar") is not None:
        out = os.path.join(d, dasar + ".png")
        im = h["gambar"]
        (im if im.mode in ("RGB", "RGBA") else im.convert("RGBA")).save(out, "PNG")
    elif h.get("audio"):
        data, eks = h["audio"]
        out = os.path.join(d, dasar + eks)
        with open(out, "wb") as f:
            f.write(data)
    elif h["jenis"] == "teks":
        out = os.path.join(d, dasar + ".txt")
        with open(out, "w", encoding="utf-8") as f:
            f.write(h["teks"])
    else:
        out = os.path.join(d, nama)
        with open(out, "wb") as f:
            f.write(b)
    return out


def jelajah_ekspor_folder(pr, rel, batas=3000):
    """Ekspor semua berkas yang bisa dibuka di satu folder (termasuk subfolder) ke satu ZIP. -> (path, jumlah)"""
    antre, hasil = [rel], []
    while antre and len(hasil) < batas:
        d = jelajah_daftar(pr, antre.pop(0))
        for x in d["isi"]:
            if x["jenis"] == "folder":
                antre.append(x["rel"])
            elif x["jenis"] in ("gambar", "audio", "teks"):
                hasil.append(x["rel"])
    nama = (rel.replace(PEMISAH_ARSIP, "_").strip("/").replace("/", "_") or os.path.basename(_jelajah_akar(pr))) or "game"
    dz = os.path.join(pr.kerja, "ekspor")
    os.makedirs(dz, exist_ok=True)
    path = os.path.join(dz, re.sub(r"[^\w.-]+", "_", nama) + ".zip")
    n = 0
    with zipfile.ZipFile(path + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
        for r in hasil[:batas]:
            try:
                b = jelajah_data(pr, r)
                h = jelajah_urai(pr, r.rsplit("/", 1)[-1].split(PEMISAH_ARSIP)[-1], b)
            except Exception:
                continue
            dalam = r[len(rel):].replace(PEMISAH_ARSIP, "/").strip("/") or r.rsplit("/", 1)[-1]
            akar_n = os.path.splitext(dalam)[0]
            if h.get("gambar") is not None:
                buf = io.BytesIO()
                im = h["gambar"]
                (im if im.mode in ("RGB", "RGBA") else im.convert("RGBA")).save(buf, "PNG")
                z.writestr(akar_n + ".png", buf.getvalue())
            elif h.get("audio"):
                z.writestr(akar_n + h["audio"][1], h["audio"][0])
            elif h["jenis"] == "teks":
                z.writestr(akar_n + ".txt", h["teks"].encode("utf-8"))
            else:
                continue
            n += 1
    os.replace(path + ".tmp", path)
    return path, n


def kode_format_asli(pr, asli, h, im, catatan=None):
    """Gambar baru (PIL) -> bytes berformat sama dengan berkas asli game (ukuran disamakan, MV dienkripsi ulang,
    TLG5, XYZ, JPEG/WebP/BMP/PNG). h = hasil jelajah_urai(berkas asli)."""
    catatan = catatan if catatan is not None else []
    uk = h["gambar"].size
    if im.size != uk:
        mode = SET.get("gambar_ukuran", "pad")
        im = sesuaikan_ukuran(im, uk[0], uk[1], "resize" if mode in ("paksa", "otomatis", "resize") else ("pad" if mode == "mati" else mode))
        catatan.append(f"ukuran disamakan ke {uk[0]}x{uk[1]}")
    fmt = h.get("format", "")
    buf = io.BytesIO()
    if "TLG" in fmt:
        data = tlg5_tulis(im)
    elif "XYZ" in fmt:
        data = xyz_tulis(im)
    elif "JPEG" in fmt:
        im.convert("RGB").save(buf, "JPEG", quality=95)
        data = buf.getvalue()
    elif "WebP" in fmt:
        im.save(buf, "WEBP", lossless=True)
        data = buf.getvalue()
    elif "BMP" in fmt:
        im.convert("RGB").save(buf, "BMP")
        data = buf.getvalue()
    else:
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA")
        im.save(buf, "PNG")
        data = buf.getvalue()
    if asli[:5] == b"RPGMV":
        data = mv_kunci_aset(data, asli[:16], _kunci_mv_tebak(pr))
        catatan.append("dienkripsi ulang seperti aslinya")
    return data


def jelajah_ganti(pr, rel, sumber):
    """Pasang berkas suntingan (PNG/JPG/OGG biasa) menggantikan berkas game: diubah ke format aslinya
    (dienkripsi ulang MV/MZ, XYZ, TLG, dsb), disamakan ukurannya, lalu ditaruh di folder gambar pengganti
    sehingga ikut dipasang saat Inject. -> {"tujuan", "catatan"}"""
    from PIL import Image
    asli = jelajah_data(pr, rel)
    nama = rel.rsplit("/", 1)[-1].split(PEMISAH_ARSIP)[-1]
    h = jelajah_urai(pr, nama, asli)
    if not _bisa_ganti(pr, rel, h):
        raise ValueError("Berkas ini tidak bisa diganti (game tidak membaca berkas lepas untuk arsip ini, atau jenisnya bukan gambar/audio).")
    with open(sumber, "rb") as f:
        baru = f.read()
    catatan = []
    if h["jenis"] == "gambar":
        im = Image.open(io.BytesIO(baru))
        im.load()
        data = kode_format_asli(pr, asli, h, im, catatan)
    else:
        t = _jenis_isi(baru)
        harus = h["audio"][1] if h.get("audio") else None
        if not t or t[1] != harus:
            raise ValueError(f"Berkas pengganti harus berformat sama dengan aslinya ({(harus or '?').lstrip('.').upper()}).")
        data = baru
        if asli[:5] == b"RPGMV":
            data = mv_kunci_aset(data, asli[:16], _kunci_mv_tebak(pr))
            catatan.append("dienkripsi ulang seperti aslinya")
    tujuan = os.path.join(folder_gambar(pr), *jelajah_tujuan_ganti(pr, rel).split("/"))
    os.makedirs(os.path.dirname(tujuan), exist_ok=True)
    tulis_atomik(tujuan, data)
    return {"tujuan": tujuan, "catatan": catatan}


def jelajah_batal_ganti(pr, rel):
    tujuan = os.path.join(folder_gambar(pr), *jelajah_tujuan_ganti(pr, rel).split("/"))
    if os.path.isfile(tujuan):
        os.remove(tujuan)
        return True
    return False


def aksi_jelajah(pr):
    """Penjelajah berkas versi teks: masuk folder/arsip, buka berkas -> simpan ke ekspor/ atau ganti."""
    rel = ""
    while True:
        try:
            d = jelajah_daftar(pr, rel)
        except Exception as e:
            print(f"  Tidak bisa dibuka: {e}")
            rel = ""
            continue
        print(f"\n== {rel or '(folder game)'} ==" + (f"  [arsip {d['arsip']}]" if d["arsip"] else ""))
        isi = d["isi"][:300]
        for i, x in enumerate(isi, 1):
            ket = "folder" if x["jenis"] == "folder" else f"{x['jenis']}, {fmt_ukuran(x.get('ukuran', 0))}"
            print(f"  {i:3}. {x['nama']}  ({ket})")
        if len(d["isi"]) > len(isi):
            print(f"  ... {len(d['isi']) - len(isi)} lainnya tidak ditampilkan")
        p = tanya("Nomor | .. = naik | z = simpan semua isi folder ini (ZIP) | 0 = selesai", "0").strip().lower()
        if p in ("0", ""):
            return
        if p == "..":
            rel = d["induk"] or ""
            continue
        if p == "z":
            path, n = jelajah_ekspor_folder(pr, rel)
            print(f"  {n} berkas disimpan ke {path}")
            continue
        if not p.isdigit() or not 1 <= int(p) <= len(isi):
            continue
        x = isi[int(p) - 1]
        if x["jenis"] in ("folder", "arsip"):
            rel = x["rel"]
            continue
        try:
            h = jelajah_buka(pr, x["rel"])
        except Exception as e:
            print(f"  Tidak bisa dibuka: {e}")
            continue
        print(f"  {h['nama']}: {h['format']}, {fmt_ukuran(h['ukuran'])}" + (f", {h['lebar']}x{h['tinggi']} px" if h.get("lebar") else ""))
        if h.get("catatan"):
            print("  " + h["catatan"])
        if h.get("teks"):
            print(textwrap.indent(h["teks"][:1500], "    | "))
        pil = tanya("s = simpan ke format umum" + (" | g = ganti dengan berkas suntingan" if h["bisa_ganti"] else "") + " | Enter = kembali", "").strip().lower()
        if pil == "s":
            print(f"  Disimpan: {jelajah_ekspor(pr, x['rel'])}")
        elif pil == "g" and h["bisa_ganti"]:
            src = tanya("Path berkas pengganti (PNG/JPG, atau audio berformat sama)", "").strip().strip('"')
            if src and os.path.isfile(src):
                r = jelajah_ganti(pr, x["rel"], src)
                print(f"  Pengganti siap di {r['tujuan']}" + (f" ({', '.join(r['catatan'])})" if r["catatan"] else "") + ". Jalankan Inject (3).")
            else:
                print("  Berkas tidak ditemukan.")


def jalankan_pilihan(pr, p):
    """Jalankan satu pilihan menu game. -> 'ganti' / 'keluar' / None. Dipakai menu teks & aplikasi Android."""
    p = p.strip().upper()
    if p == "1":
        aksi_ekstrak(pr)
    elif p == "2":
        terjemah(pr)
    elif p == "3":
        menu_inject(pr)
        if dari_apk(pr) and tanya("Kemas APK sekarang? (y/n)", "n").lower().startswith("y"):
            aksi_kemas_apk(pr)
    elif p == "K" and dari_apk(pr):
        aksi_kemas_apk(pr)
    elif p == "W" and pr.engine in MESIN_WEB and not dari_apk(pr):
        aksi_apk_web(pr)
    elif p == "15":
        aksi_kompres(pr)
    elif p in ("?", "H"):
        tampil_panduan(pr)
    elif p == "E":
        tampil_panduan_editor(pr)
    elif p == "A":
        jalankan_semua(pr)
    elif p == "4":
        menu_pulihkan(pr)
    elif p == "5":
        menu_pengaturan()
    elif p == "6":
        aksi_status(pr)
    elif p == "7":
        aksi_reset(pr)
    elif p == "8":
        return "ganti"
    elif p == "9":
        aksi_kamus(pr)
    elif p == "10":
        aksi_istilah(pr)
    elif p == "11":
        cek_ai()
    elif p == "12":
        aksi_tinjau(pr)
    elif p == "13":
        aksi_gambar(pr)
    elif p == "13a":
        gambar_ai(pr)
    elif p == "14":
        if pr.engine == "RGSS":
            rgss_cakupan(pr)
        else:
            print("Cek cakupan saat ini khusus RPG Maker XP/VX/VX Ace.")
    elif p == "16":
        aksi_jelajah(pr)
    elif p == "0":
        return "keluar"
    return None


def jalankan_menu(pr):
    while True:
        st, sorot = status_game(pr)
        print()
        apk = dari_apk(pr)
        UI.menu(f"{pr.nama}  [{NAMA_MESIN.get(pr.engine, pr.engine)}{' ' + pr.varian if pr.varian else ''}]", [
            ("Langkah utama", [
                ("1", "Ambil teks dari game (Ekstrak)", "", "Membaca semua kalimat game ke folder teks/. Aman, game belum diubah."),
                ("2", "Terjemahkan dengan AI", "", "Bisa dihentikan kapan saja (Ctrl+C); lanjut lagi dari posisi terakhir."),
                ("3", "Masukkan terjemahan ke game (Inject)", "", "File asli dicadangkan dulu; bisa dibatalkan lewat menu 4."),
                ("A", "Kerjakan semua otomatis (1 -> 2 -> 3" + (" -> K)" if apk else ")"))]),
            ("Periksa hasil", [
                ("6", "Lihat kemajuan & hasil"),
                ("E", "Cara memperbaiki terjemahan dengan editor.html"),
                ("10", "Istilah wajib & cek mutu terjemahan"),
                ("9", "Kamus (terjemahan yang dipakai ulang)"),
                ("12", "Tinjau teks berisiko (komentar/script/plugin)"),
                ("13", "Terjemahkan tulisan di gambar: pilih folder, pindai AI, cek & edit, buat"),
                ("14", "Cari kalimat yang belum terambil (RPG Maker XP/VX/Ace)"),
                ("16", "Penjelajah berkas game (TLG, XYZ, MV terenkripsi, arsip XP3/RPA/RGSS/PCK)")]),
            ("Android", ([("K", "Buat APK hasil terjemahan", "", "APK baru + tanda tangan, siap dipasang.")] if apk else []) +
                        ([("W", "Buat APK Android dari game PC", "", "Game HTML5 jadi aplikasi Android sendiri, siap dipasang.")]
                         if pr.engine in MESIN_WEB and not apk else []) +
                        [("15", "Kecilkan ukuran game (gambar/audio/video)", "", "Tanpa menghapus file; kualitas turun maks 25%.")]),
            ("Kalau ada masalah", [
                ("4", "Pulihkan / batalkan perubahan pada game", "bahaya", "Kembalikan game ke sebelum Inject, sebagian atau semua."),
                ("7", "Hapus semua terjemahan (mulai ulang)", "bahaya")]),
            ("Lainnya", [("5", "Pengaturan (API key AI, dll)"), ("11", "Cek koneksi AI (key, model, kuota)"),
                         ("?", "Panduan singkat untuk pemula"), ("8", "Ganti game"), ("0", "Keluar")]),
        ], status=st, sorot=sorot, kaki="Ketik nomor/huruf lalu Enter. Langkah yang disarankan ditandai ▶.")
        p = tanya("Pilih", "6").upper()
        try:
            h = jalankan_pilihan(pr, p)
            if h:
                return h
        except KeyboardInterrupt:
            print("\n(dibatalkan)")
        except Exception as e:
            print(f"\n[ERROR] {e.__class__.__name__}: {e}")
            if os.environ.get("PENERJEMAH_DEBUG"):
                raise


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Penerjemah game terpadu")
    ap.add_argument("--game", help="nama folder game (tanpa menu)")
    ap.add_argument("--aksi", choices=["ekstrak", "terjemah", "inject", "semua", "pulihkan", "status", "kemas", "cek_apk"])
    ap.add_argument("--tes", action="store_true", help="mode uji tanpa internet (terjemahan palsu)")
    a = ap.parse_args()
    if a.tes:
        os.environ["PENERJEMAH_TES"] = "1"
    os.makedirs(KERJA, exist_ok=True)
    muat_pengaturan()
    if not os.path.exists(FILE_SET):
        simpan_pengaturan()
    UI.kotak("PENERJEMAH GAME TERPADU", [f"versi {VERSI} | python {sys.version.split()[0]}", "RPG Maker | TyranoScript | Ren'Py | KiriKiri | Godot | Unity | APK"])
    if a.game and a.aksi:
        g = os.path.join(ROOT, a.game)
        if a.aksi == "cek_apk":
            tampil_cek_apk(apk_cek(g))
            return
        if os.path.isfile(g) and g.lower().endswith(EKS_APK):
            g = alur_apk(g)
            if not g:
                return
        pr = siapkan_game(g)
        if a.aksi == "semua":
            jalankan_semua(pr, tanya_kemas=False)
            return
        {"ekstrak": aksi_ekstrak, "terjemah": terjemah, "inject": aksi_inject, "pulihkan": aksi_pulihkan,
         "status": aksi_status, "kemas": aksi_kemas_apk}.get(a.aksi, jalankan_semua)(pr)
        return
    while True:
        h = pilih_game()
        if not h:
            return
        folder, baru = h
        if not folder:
            continue
        try:
            pr = siapkan_game(folder)
        except Exception as e:
            print(f"[ERROR] {e}")
            continue
        if baru and tanya("Jalankan semua sekarang (ekstrak -> terjemah -> inject -> kemas APK)? (y/n)",
                          "n").lower().startswith("y"):
            try:
                jalankan_semua(pr)
            except KeyboardInterrupt:
                print("\n(dibatalkan)")
        if jalankan_menu(pr) == "keluar":
            return


if __name__ == "__main__":
    main()
