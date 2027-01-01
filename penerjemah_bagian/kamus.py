# Bagian dari penerjemah.py (kamus). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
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
import array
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


_RE_AWAL_KODE = re.compile(r"[\\%#<\[{&.]")          # semua pola kode memuat salah satu huruf ini


def _potong_kode(s):
    """-> [(adalah_kode, teks)]"""
    out, i = [], 0
    if not _RE_AWAL_KODE.search(s):
        return [(False, s)] if s else []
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
    if t.isalnum() and t.isascii():
        return t.lower()
    t = unicodedata.normalize("NFKC", t).translate(_TR_SERAGAM)
    if ".." in t or "・" in t or "‥" in t or "…" in t:
        t = _RE_SG_TITIK.sub("…", t)
        t = _RE_SG_ELIPSIS.sub("…", t)
    t = _RE_SG_KURUNG.sub("", t)
    if "!" in t or "?" in t:
        t = _RE_SG_SERU.sub(lambda m: "".join(sorted(set(m.group(0)))), t)
    if "~~" in t:
        t = _RE_SG_TILDE.sub("~", t)
    return "".join(t.split()).lower()


_TR_SERAGAM = str.maketrans({"’": "'", "‘": "'", "。": ".", "、": ",", "〜": "~"})
_RE_SG_TITIK, _RE_SG_ELIPSIS, _RE_SG_TILDE = re.compile(r"・{2,}|\.{2,}|‥+"), re.compile(r"…+"), re.compile(r"~+")
_RE_SG_KURUNG, _RE_SG_SERU = re.compile(r"[「」『』“”\"〈〉《》【】()]"), re.compile(r"[!?]{2,}")


def _nada(tanda):
    t = unicodedata.normalize("NFKC", tanda)
    return ("!" if "!" in t else "") + ("?" if "?" in t else "")


def kunci_setara(s):
    """Kunci tingkat 1 (setara). Angka & kode game tetap harus sama; nada akhir (? !) ikut kunci."""
    s = s or ""
    k = _KUNCI_SETARA.get(s)
    if k is None:
        if len(_KUNCI_SETARA) >= 6000:            # satu batch/adegan menanyakan kalimat yang sama berkali-kali; cukup yang terbaru
            _KUNCI_SETARA.clear()
        k = _KUNCI_SETARA[s] = _kunci_setara(s)
    return k


_KUNCI_SETARA = {}


def _kunci_setara(s):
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
        self.peta = {}                 # 2 huruf -> array nomor kalimat (4 byte per isi; daftar Python 8 kali lebih boros)
        self.data = []

    def tambah(self, badan, nilai):
        if len(badan) < 2:
            return
        n = len(self.data)
        self.data.append((badan, nilai))
        peta = self.peta
        for bg in {badan[i:i + 2] for i in range(len(badan) - 1)}:
            a = peta.get(bg)
            if a is None:
                a = peta[bg] = array.array("I")
            if len(a) <= 5000:         # lebih dari itu tidak pernah dipakai mencari (terlalu umum)
                a.append(n)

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
        perlu = 0.4 * len(bgs)
        cukup = [x for x in hit.items() if x[1] >= perlu]            # disaring dulu: mengurutkan puluhan ribu calon itu mahal
        cukup.sort(key=lambda x: -x[1])
        for n, c in cukup[:40]:
            b, nilai = self.data[n]
            if nilai[0] == kecuali or not (0.7 * L <= len(b) <= 1.3 * L):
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
        self._kunci_mirip = threading.Lock()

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
            beda_pem = pem and a["pem"] and pem not in a["pem"]   # tokoh lain: gaya bicara bisa beda, biar AI yang memilih
            if not a["khusus_saja"] and a["tdk"] < 2 and not beda_pem and tag_sama(e["original"], a["t"] if a["status"] != "setara" else e["original"], self.pola):
                tl = e["original"] if a["status"] == "setara" else a["t"]
                tl, ubah = sesuaikan_akhir(tl, e["original"], a["asli"]) if a["status"] != "setara" else (tl, False)
                return ("langsung", tl, "kamus_lokal", ubah)
        if not lok and len(glo) == 1 and (not pem or glo[0]["status"] == "setara"):
            a = glo[0]                                    # dialog bertokoh tidak pernah langsung dari game lain (tokohnya beda)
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
            with self._kunci_mirip:                   # pekerja paralel menanyakan bersamaan: dulu masing-masing membangun indeksnya sendiri
                self._bangun_indeks()
        return self._mirip

    def _bangun_indeks(self):
        if self._mirip is None:
            ix = Indeks2()
            for k, s in self.lokal.items():
                a = self._arti_lokal(k)
                if a:
                    ix.tambah(_badan_mirip(k), (k, a[0]["asli"], a[0]["t"], "game ini", frozenset(a[0].get("pem") or ())))
            for k, s in self.glob["isi"].items():
                if k in self.lokal:
                    continue
                a = self._arti_global(k)
                if a:
                    ix.tambah(_badan_mirip(k), (k, s["contoh"], a[0]["t"], "game lain", frozenset()))
            self._mirip = ix

    def mirip(self, e, maks=2):
        try:
            batas = float(SET.get("batas_mirip", 0.85))
        except (TypeError, ValueError):
            batas = 0.85
        k = kunci_setara(e["original"])
        hasil = self._indeks().cari(_badan_mirip(k), batas, maks * 4, kecuali=k)
        pem = (e.get("pembicara") or "").strip()
        if pem:      # pembicara sama dulu, lalu tokoh lain di game ini, terakhir game lain (tokohnya beda)
            hasil.sort(key=lambda h: (0 if pem in h[1][4] else 1 if h[1][3] == "game ini" else 2, -h[0]))
        return hasil[:maks]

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
        lain = a["asal"] == "game lain"
        pems = sorted(a.get("pem") or ()) if not lain else []
        if lain:
            ket.append("tokoh di game lain, gaya bicaranya bisa beda")
        elif pems:
            ket.append("diucapkan " + ", ".join(pems[:3]) + (f" +{len(pems) - 3}" if len(pems) > 3 else ""))
        if k.get("seb"):
            ket.append(f"konteks: \"{k['seb']}\"" + (f" — {k['pem']}" if k.get("pem") and not lain and not pems else ""))
        elif k.get("pem") and not lain and not pems:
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


