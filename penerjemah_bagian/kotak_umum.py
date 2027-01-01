# Bagian dari penerjemah.py (kotak_umum). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# KOTAK DIALOG UNTUK SEMUA ENGINE: terjemahan yang lebih panjang dari aslinya jangan sampai meluber keluar kotak.
#  - engine yang bisa memecah halaman/kotak: kelebihan baris dipindah ke halaman/kotak berikutnya
#    (RPG Maker MV/MZ/XP/VX/Ace/2000/2003: kotak baru; KiriKiri [p][er]; TyranoScript [p]; NScripter \)
#  - engine lain (membungkus sendiri atau tidak punya kode pindah halaman): dialog yang tidak muat ditandai
#    "Tidak muat di kotak dialog" (Cek mutu, Asisten, editor) dan bisa dipersingkat AI lewat QC terjemahan.
# Ukuran kotak selalu dibaca dari teks asli game itu sendiri (penulis game sudah menyesuaikan dengan kotaknya).
# ==========================================================

KOTAK_PECAH_RPGM = {"MV", "MZ", "RGSS", "RM2K"}          # pecah_kotak / bungkus per 4 baris
KOTAK_PECAH_KAG = {"KIRIKIRI": "[p][er]", "TYRANO": "[p]"}
VN_PISAH = {"NSCRIPTER": "\\"}                           # kode pindah halaman di tengah teks (tunggu klik + kosongkan)


def kotak_cara(engine):
    """'pecah' bila kelebihan baris dipindah ke halaman/kotak berikutnya saat Inject, selain itu 'cek'."""
    if engine in KOTAK_PECAH_RPGM or engine in KOTAK_PECAH_KAG or engine in VN_PISAH:
        return "pecah"
    return "cek"


def _pola_kotak(engine):
    if engine in VN_ENGINE:
        return VN_ENGINE[engine].get("pola")
    return {"RENPY": globals().get("KODE_RENPY"), "GODOT": globals().get("KODE_GODOT"),
            "UNITY": globals().get("KODE_UNITY"), "TYRANO": KODE_TYRANO, "KIRIKIRI": KODE_TYRANO}.get(engine) \
        or (KODE_RPGM if engine in ("MV", "MZ", "RGSS") else None)


def kolom_tampil(t, pola=None):
    """Lebar teks yang tampil dalam kolom (huruf Jepang/lebar = 2), tanpa kode kontrol."""
    return _lebar_vn(t or "", pola)


def _dialog_kotak(e):
    return e.get("kind") == "dialog" and not e.get("dilewati") and not e.get("lain") and (e.get("original") or "").strip()


def ukur_kotak(entries, pola):
    """Ukuran kotak dari dialog asli -> {"lebar": kolom per baris (0 bila game tidak memindah baris sendiri),
    "baris": baris per halaman, "kap": isi satu halaman dalam kolom} atau None bila contoh kurang dari 30."""
    lebar, tinggi, isi, kpl = [], [], [], kepala_game(entries)
    for e in entries:
        if not _dialog_kotak(e):
            continue
        brs = [b for b in e["original"].split("\n") if b.strip()]
        if not brs:
            continue
        tinggi.append(len(brs))
        isi.append(sum(kolom_tampil(b, pola) for b in brs))
        lebar += [kolom_tampil(b, pola) for b in [b for b in tanpa_kepala(e["original"], kpl).split("\n") if b.strip()][:-1]]   # baris terakhir sering pendek
    if len(isi) < 30:
        return None
    isi.sort()
    tinggi.sort()
    hasil = {"lebar": 0, "baris": max(1, tinggi[min(len(tinggi) - 1, int(len(tinggi) * 0.98))]),
             "kap": isi[min(len(isi) - 1, int(len(isi) * 0.99))], "lemah": len(lebar) < 20}
    if len(lebar) >= 20:
        lebar.sort()
        hasil["lebar"] = lebar[int(len(lebar) * 0.9)]
        hasil["kap"] = max(hasil["kap"], hasil["lebar"] * hasil["baris"])
    return hasil


def _isi_kolom(teks, pola):
    return sum(kolom_tampil(b, pola) for b in teks.split("\n") if b.strip())


def daftar_meluber(engine, entries, uk=None, pola=None):
    """{indeks: (nilai, batas, satuan)} dialog yang terjemahannya tidak muat di kotak, untuk engine yang tidak memecah
    halaman sendiri saat Inject. Game yang memindah baris sendiri (lebar diketahui): dihitung jumlah baris setelah
    dibungkus. Engine yang membungkus sendiri: isi kolom dibanding dialog asli terpanjang game (dengan kelonggaran),
    dan hanya bila terjemahan juga jauh lebih panjang dari aslinya sendiri."""
    if not SET.get("cek_kotak", True) or kotak_cara(engine) != "cek" or SET.get("mode_bungkus", "otomatis") == "mati":
        return {}
    pola = pola if pola is not None else _pola_kotak(engine)
    uk = uk or ukur_kotak(entries, pola)
    if not uk:
        return {}
    out = {}
    longgar = float(SET.get("toleransi_kotak", 1.15))
    if uk.get("lemah"):
        # dialog asli tidak pernah dipindah barisnya (Unity dsb. membungkus sendiri): kalimat asli terpanjang hanya batas
        # bawah isi kotak, bukan ukurannya. Di RH2 kotak memuat ±2 baris x 69 huruf, padahal tebakannya ±53 kolom,
        # jadi hampir semua peringatan palsu dan QC memendekkan kalimat yang sebenarnya muat (kuota terbuang).
        longgar = max(longgar, float(SET.get("toleransi_kotak_lemah", 2.0)))
    for i, e in enumerate(entries):
        tl = e.get("translation") or ""
        if not _dialog_kotak(e) or not tl.strip() or tl == e["original"]:
            continue
        if uk["lebar"] and engine in VN_ENGINE and engine not in VN_TANPA_BUNGKUS:
            n = len([b for b in bungkus_vn_dialog(e["original"], tl, uk["lebar"], pola)[0].split("\n") if b.strip()])
            if n > uk["baris"]:
                out[i] = (n, uk["baris"], "baris")
            continue
        kol = _isi_kolom(tl, pola)
        if kol > uk["kap"] * longgar and kol > _isi_kolom(e["original"], pola) * 1.3:
            out[i] = (kol, uk["kap"], "kolom")
    return out


def tandai_meluber(engine, entries):
    """Tanda 'kotak' di entri (dipakai Cek mutu & editor): {"n": nilai, "maks": batas, "satuan": ...}. -> jumlah."""
    for e in entries:
        e.pop("kotak", None)
    hasil = daftar_meluber(engine, entries)
    for i, (n, maks, satuan) in hasil.items():
        entries[i]["kotak"] = {"n": n, "maks": maks, "satuan": satuan}
    return len(hasil)


def alasan_persingkat(e):
    k = e.get("kotak") or {}
    if k.get("satuan") == "baris":
        batas = f"paling banyak {k['maks']} baris (sekarang {k['n']} baris)"
    else:
        batas = f"paling banyak ±{k.get('maks', 0)} kolom huruf (sekarang {k.get('n', 0)})"
    return ("terjemahan tidak muat di kotak dialog game: persingkat menjadi " + batas
            + ", isi & nada tetap sama, jangan membuang informasi penting, kode/tag tetap persis")


def persingkat_meluber(pr, maks=400):
    """Dialog yang tidak muat di kotak diterjemahkan ulang lebih ringkas (QC terjemahan). -> jumlah yang dipersingkat."""
    data = muat_entries(pr)
    if not data:
        return 0
    es = data["entries"]
    hasil = daftar_meluber(pr.engine, es)
    if not hasil:
        return 0
    ids = sorted(hasil)[:maks]
    lama = {i: es[i]["translation"] for i in ids}
    for i in ids:
        n, b, s = hasil[i]
        es[i]["kotak"] = {"n": n, "maks": b, "satuan": s}
    alasan = {i: [alasan_persingkat(es[i])] for i in ids}
    print(f"  [Kotak dialog] {len(ids)} dialog tidak muat di kotak: diterjemahkan ulang lebih ringkas.")
    terjemah(pr, paksa=set(ids), alasan=alasan)
    d2 = muat_entries(pr)
    baru = d2["entries"]
    sisa = daftar_meluber(pr.engine, baru)
    kembali = 0
    for i in ids:                             # hasil ulang malah lebih panjang/kosong: terjemahan lama dipakai lagi
        t = baru[i].get("translation") or ""
        if not t.strip() or _isi_kolom(t, _pola_kotak(pr.engine)) > _isi_kolom(lama[i], _pola_kotak(pr.engine)):
            baru[i]["translation"] = lama[i]
            kembali += 1
    tandai_meluber(pr.engine, baru)
    simpan_teks(pr, d2)
    beres = sum(1 for i in ids if i not in sisa)
    print(f"  [Kotak dialog] {beres} dari {len(ids)} sekarang muat" + (f"; {kembali} tetap memakai terjemahan lama" if kembali else "")
          + (f"; {len(ids) - beres} masih kepanjangan (persingkat sendiri di editor › Cek mutu › Tidak muat di kotak)."
             if len(ids) - beres else "."))
    return beres


# ---------------------------------------------------------------- NScripter (dan engine VN lain yang punya kode halaman)
def lebar_baris_vn(entries, pola):
    """(lebar kolom, baris per halaman) dari dialog asli, atau (0, 0)."""
    lebar = lebar_vn(entries, pola)
    tinggi = sorted(len([b for b in e["original"].split("\n") if b.strip()]) for e in entries if _dialog_kotak(e))
    if not lebar or len(tinggi) < 20:
        return lebar, 0
    return lebar, max(2, tinggi[min(len(tinggi) - 1, int(len(tinggi) * 0.98))])


def vn_pecah_halaman(tl, maks_baris, pisah, kepala=""):
    """Baris lebih dari maks_baris -> halaman baru: kode pisah ditaruh di ujung baris terakhir tiap halaman.
    kepala: nama di baris pertama, diulang di halaman lanjutannya."""
    if kepala and maks_baris > 1 and pisah and tl.startswith(kepala + "\n") and tl.count("\n") >= maks_baris:
        isi = vn_pecah_halaman(tl[len(kepala) + 1:], maks_baris - 1, pisah).split("\n")
        n = maks_baris - 1
        return "\n".join(b for k in range(0, len(isi), n) for b in [kepala] + isi[k:k + n])
    brs = tl.split("\n")
    if not maks_baris or not pisah or len(brs) <= maks_baris:
        return tl
    out = []
    for k in range(0, len(brs), maks_baris):
        hal = brs[k:k + maks_baris]
        if k + maks_baris < len(brs) and not hal[-1].rstrip().endswith(pisah):
            hal = hal[:-1] + [hal[-1].rstrip() + pisah]
        out += hal
    return "\n".join(out)


# ---------------------------------------------------------------- TyranoScript: ukuran kotak dari [position]/Config.tjs
_RE_POSISI_TY = re.compile(r"\[position\b([^\]]*)\]|^@position\b(.*)$", re.I | re.M)
_RE_ATR_TY = re.compile(r"(\w+)\s*=\s*[\"']?([^\"'\s\]]+)")


def tyrano_ukuran_skrip(pr):
    """(lebar dalam em, baris per halaman) dari [position layer=message0 width= height= margin*] dan ukuran huruf
    ([deffont size=] / Config.tjs defaultFontSize), atau None. Untuk game yang dialog aslinya tidak memakai [r]."""
    posisi, ukuran = None, None
    for p in tyrano_files(pr)[:60]:
        try:
            t = _baca(p, encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in _RE_POSISI_TY.finditer(t):
            a = {k.lower(): v for k, v in _RE_ATR_TY.findall(m.group(1) or m.group(2) or "")}
            if a.get("layer", "message0").lower() in ("message0", "message") and "width" in a and "height" in a:
                posisi = posisi or a
        m = re.search(r"\[deffont\b[^\]]*\bsize\s*=\s*[\"']?(\d+)", t, re.I)
        if m and not ukuran:
            ukuran = int(m.group(1))
    jarak = 10
    data = ci(pr.root, "data")
    cfg = os.path.join(ci(data, "system") or "", "Config.tjs") if data and ci(data, "system") else ""
    if cfg and os.path.isfile(cfg):
        try:
            t = _baca(cfg, encoding="utf-8", errors="replace")
            m = re.search(r";\s*defaultFontSize\s*=\s*(\d+)", t)
            ukuran = ukuran or (int(m.group(1)) if m else None)
            m = re.search(r";\s*defaultLineSpacing\s*=\s*(\d+)", t)
            jarak = int(m.group(1)) if m else jarak
        except (OSError, ValueError):
            pass
    if not posisi or not ukuran:
        return None
    try:
        num = lambda k: int(float(posisi.get(k, 0) or 0))
        w = num("width") - num("marginl") - num("marginr")
        h = num("height") - num("margint") - num("marginb")
    except ValueError:
        return None
    if w <= ukuran * 4 or h < ukuran:
        return None
    return round(w / float(ukuran), 2), max(1, int((h + jarak) // (ukuran + jarak)))


# ---------------------------------------------------------------- pemeriksaan sesudah Inject (semua engine)
def file_kotak(pr):
    return os.path.join(pr.kerja, "kotak_dialog.json")


def periksa_kotak_inject(pr, entries, info_pecah=None):
    """Ringkasan kotak dialog sesudah Inject untuk Asisten & Cek mutu: berapa dialog dipecah ke halaman/kotak
    berikutnya, berapa yang tidak muat (engine tanpa pemecah halaman). -> dict."""
    cara = kotak_cara(pr.engine)
    hasil = {"engine": pr.engine, "cara": cara, "dipecah": 0, "meluber": 0, "contoh": []}
    if info_pecah:
        hasil.update({k: v for k, v in info_pecah.items() if k in ("dipecah", "pisah", "baris", "lebar")})
    if cara == "cek":
        m = daftar_meluber(pr.engine, entries)
        hasil["meluber"] = len(m)
        hasil["contoh"] = [{"file": entries[i].get("file"), "path": entries[i].get("path"),
                            "asli": entries[i]["original"][:80], "n": v[0], "maks": v[1], "satuan": v[2]}
                           for i, v in sorted(m.items())[:8]]
        if m:
            print(f"[Kotak dialog] {len(m)} dialog kemungkinan tidak muat di kotak dialog game (engine ini tidak bisa "
                  "dipecah ke halaman berikutnya). Persingkat lewat QC terjemahan atau Cek mutu › Tidak muat di kotak.")
    try:
        simpan_json(file_kotak(pr), dict(hasil, t=int(time.time())))
    except OSError:
        pass
    return hasil
