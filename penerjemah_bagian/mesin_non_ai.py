# Bagian dari penerjemah.py (mesin_non_ai). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# MESIN TERJEMAHAN NON-AI (Google / DeepL) + PENGAMAN: cache, jeda acak, batas harian, mundur, pemutus otomatis.
# Tidak ada rotasi IP / proxy: bila dibatasi, mesin berhenti sementara lalu pindah ke AI.
# ==========================================================
MESIN_NAMA = {"google": "Google Translate (gratis, eksperimental)", "google_resmi": "Google Cloud Translation (key)",
              "deepl": "DeepL (key API)"}
MODE_MESIN = {"ai": "AI saja", "cadangan": "AI + cadangan Google/DeepL", "campur": "Campuran hemat"}
KODE_BHS = {"Indonesia": "id", "Inggris": "en", "Jepang": "ja", "Spanyol": "es", "Korea": "ko", "Mandarin": "zh-CN", "Rusia": "ru"}
DEEPL_TUJUAN = {"Indonesia": "ID", "Inggris": "EN-US"}
DEEPL_SUMBER = {"ja": "JA", "en": "EN", "es": "ES", "ko": "KO", "zh-CN": "ZH", "id": "ID"}   # kode bahasa asal versi DeepL
MAKS_KELOMPOK = {"google": (8, 700), "google_resmi": (40, 4000), "deepl": (50, 20000)}     # (teks, karakter) per permintaan
JENIS_PENDEK = ("database", "sistem", "nama", "ui", "menu", "tabel", "tombol")
_RE_DB_ISTILAH = re.compile(r"(?:^|/)(?:Actors|Classes|Enemies|Items|Weapons|Armors|Skills|States|Troops)\.(?:json|rvdata2?|rxdata)$", re.I)


def pendek_untuk_mesin(e):
    """Teks pendek yang boleh diisi Google/DeepL sebelum AI (mode Seimbang/Hemat): perintah & istilah sistem.
    Nama tokoh dan nama aktor/item/skill/musuh TIDAK: itu istilah game yang dipakai juga di dialog, jadi dibuat AI
    sesudah analisis (dulu hasil mesin 'Batu ajaib', 'Genji', 'He has strong pride' terkunci jadi ISTILAH WAJIB)."""
    if e.get("kind") == "nama" or e.get("pembicara_asli"):
        return False
    if e.get("kind") == "database" and _RE_DB_ISTILAH.search(str(e.get("file") or "")):
        return False
    return True


def _muat_kotak(e, t):
    """Hasil mesin untuk teks UI yang melebihi lebar kotaknya tidak dipakai: dibiarkan kosong untuk AI, yang menerima
    BATAS PANJANG di prompt (dulu dikembalikan ke teks asli sehingga menu tetap berbahasa Jepang/Korea)."""
    b = e.get("batas_ui")
    return not b or e.get("batas_lunak") or panjang_terlihat(t) <= b
JEDA_MESIN = {"google": (1.6, 1.4), "google_resmi": (0.25, 0.25), "deepl": (0.6, 0.4)}    # (minimum, tambahan acak) detik
MUNDUR_MESIN = (60, 300, 1800, 7200)                     # detik berhenti setelah dibatasi ke-1, 2, 3, 4+
BATAS_HARIAN = {"google": 150000, "google_resmi": 450000, "deepl": 450000}    # karakter per hari (bawaan)
MAKS_CACHE_MESIN = 20000
_MESIN_KUNCI = threading.Lock()
_MESIN_AKHIR = {}
_MESIN_CACHE = [None]


def _acak():
    return int.from_bytes(os.urandom(2), "big") / 65535


class MesinGagal(Exception):
    pass


def _file_mesin(nama):
    return os.path.join(KERJA, nama)


def _mesin_st():
    st = baca_json(_file_mesin("mesin_status.json")) if os.path.exists(_file_mesin("mesin_status.json")) else {}
    hari = time.strftime("%Y-%m-%d")
    if st.get("hari") != hari:
        st["hari"], st["karakter"], st["req"] = hari, {}, {}
    for k in ("karakter", "req", "blok", "mundur", "alasan"):
        st.setdefault(k, {})
    return st


def _mesin_simpan(st):
    try:
        os.makedirs(KERJA, exist_ok=True)
        simpan_json(_file_mesin("mesin_status.json"), st, ringan=True)
    except OSError:
        pass


def _cache_mesin():
    if _MESIN_CACHE[0] is None:
        p = _file_mesin("mesin_cache.json")
        try:
            _MESIN_CACHE[0] = baca_json(p) if os.path.exists(p) else {}
        except Exception:
            _MESIN_CACHE[0] = {}
    return _MESIN_CACHE[0]


def _cache_simpan():
    c = _MESIN_CACHE[0]
    if c is None:
        return
    if len(c) > MAKS_CACHE_MESIN:
        for k in list(c)[:len(c) - MAKS_CACHE_MESIN]:
            del c[k]
    try:
        os.makedirs(KERJA, exist_ok=True)
        simpan_json(_file_mesin("mesin_cache.json"), c, rapat=True, ringan=True)
    except OSError:
        pass


def _kunci_cache(m, sl, tl, t):
    return hashlib.sha1(f"{m}|{sl}|{tl}|{t}".encode("utf-8")).hexdigest()[:24]


def mesin_dipilih():
    m = SET.get("mesin_bantu") or "google"
    return m if m in MESIN_NAMA else "google"


def batas_harian(m):
    try:
        v = int((SET.get("mesin_batas_harian") or {}).get(m) or 0)
    except (TypeError, ValueError, AttributeError):
        v = 0
    return v if v > 0 else BATAS_HARIAN[m]


def mesin_siap(m):
    """-> '' bila siap, atau alasan belum bisa dipakai."""
    if m == "deepl" and not (SET.get("deepl_key") or "").strip():
        return "Key DeepL belum diisi (buat key API di deepl.com/pro-api; akun gratis punya batas karakter)."
    if m == "google_resmi" and not (SET.get("google_key") or "").strip():
        return "Key Google Cloud Translation belum diisi."
    return ""


def mesin_status():
    """Ringkasan untuk Pengaturan: mesin terpilih, mode, pemakaian hari ini, status dibatasi."""
    st = _mesin_st()
    now = time.time()
    out = {"mesin": mesin_dipilih(), "mode": SET.get("mode_mesin", "ai") if SET.get("mode_mesin") in MODE_MESIN else "ai",
           "tombol": bool(SET.get("tombol_mesin", True)), "hemat": bool(SET.get("mode_hemat_batch")),
           "batch_ditolak": bool(SET.get("mode_hemat_batch") and SET.get("gemini_keys") and not batch_hemat_aktif()), "ada_gemini": bool(SET.get("gemini_keys")), "deepl_key": samarkan(SET.get("deepl_key") or "") if SET.get("deepl_key") else "",
           "google_key": samarkan(SET.get("google_key") or "") if SET.get("google_key") else "", "daftar": []}
    akun = st.get("deepl_akun") or {}
    key = (SET.get("deepl_key") or "").strip()
    if key and akun.get("sidik") == hashlib.sha1(key.encode()).hexdigest()[:10]:
        out["deepl_akun"] = {k: akun.get(k) for k in ("ok", "jenis", "pakai", "batas", "pesan", "waktu")}
    for m, nama in MESIN_NAMA.items():
        sampai = float(st["blok"].get(m) or 0)
        out["daftar"].append({"id": m, "nama": nama, "siap": mesin_siap(m), "karakter": st["karakter"].get(m, 0),
                              "req": st["req"].get(m, 0), "batas": batas_harian(m),
                              "jeda_detik": max(0, int(sampai - now)) if sampai > now else 0, "alasan": st["alasan"].get(m, "")})
    return out


def _jaga_laju(m):
    """Jeda minimum + acak antar permintaan ke mesin yang sama (tidak berentetan seperti robot)."""
    a, b = JEDA_MESIN[m]
    with _MESIN_KUNCI:
        mulai = max(time.time(), _MESIN_AKHIR.get(m, 0) + a + _acak() * b)
        _MESIN_AKHIR[m] = mulai
    tunggu = mulai - time.time()
    if tunggu <= 0:
        return
    ev = BERHENTI
    if ev.is_set():                 # sisa tanda batal proses lama: cukup tidur
        time.sleep(tunggu)
    elif ev.wait(tunggu):
        raise KeyboardInterrupt


def _dibatasi(m, st, alasan):
    lv = min(int(st["mundur"].get(m, 0)), len(MUNDUR_MESIN) - 1)
    st["blok"][m] = time.time() + MUNDUR_MESIN[lv]
    st["mundur"][m] = lv + 1
    st["alasan"][m] = alasan
    _mesin_simpan(st)
    menit = max(1, MUNDUR_MESIN[lv] // 60)
    return MesinGagal(f"{MESIN_NAMA[m].split(' (')[0]} sedang membatasi permintaan ({alasan}). Dijeda otomatis "
                      f"{menit} menit; sementara itu pakai AI.")


def _kirim_mesin(m, teks_list, sl, tl, konteks=""):
    """Satu permintaan ke mesin. -> list hasil (urutan sama). MesinGagal bila ditolak/dibatasi.
    Google gratis: beberapa baris dikirim sekaligus, dipisah pindah baris; bila jumlah baris balasan tidak sama,
    -> (None, "pisah") dan pemanggil mengirim ulang satu per satu."""
    if os.environ.get("PENERJEMAH_TES"):
        if os.environ.get("PENERJEMAH_TES_MESIN_BLOK"):
            return None, "HTTP 429"
        if m == "google" and len(teks_list) > 1 and os.environ.get("PENERJEMAH_TES_MESIN_GABUNG_RUSAK"):
            return None, "pisah"
        TES_MESIN_KIRIM.append((m, list(teks_list), sl, konteks))
        return ["[MT] " + JP.sub("a", t) for t in teks_list], ""     # uji: huruf Jepang diganti (kode tetap)
    try:
        if m == "google":
            r = _http.get("https://translate.googleapis.com/translate_a/single",
                          params={"client": "gtx", "sl": sl, "tl": tl, "dt": "t", "q": "\n".join(teks_list)},
                          headers={"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36"},
                          timeout=20, allow_redirects=False)
            if r.status_code in (302, 429, 503) or "google.com/sorry" in (r.headers.get("Location") or "") or "/sorry/" in r.text[:600]:
                return None, f"HTTP {r.status_code}"
            if r.status_code != 200:
                return None, f"gagal HTTP {r.status_code}"
            j = r.json()
            utuh = "".join(seg[0] for seg in (j[0] or []) if seg and seg[0])
            if len(teks_list) == 1:
                return [utuh], ""
            bag = utuh.split("\n")
            return (bag, "") if len(bag) == len(teks_list) else (None, "pisah")
        if m == "google_resmi":
            r = _http.post("https://translation.googleapis.com/language/translate/v2",
                           params={"key": SET.get("google_key", "").strip()},
                           json={"q": teks_list, "target": tl, "format": "text", **({"source": sl} if sl != "auto" else {})}, timeout=30)
            if r.status_code in (403, 429):
                return None, f"HTTP {r.status_code}"
            if r.status_code != 200:
                return None, f"gagal HTTP {r.status_code}: {r.text[:120]}"
            return [x.get("translatedText", "") for x in r.json()["data"]["translations"]], ""
        key = SET.get("deepl_key", "").strip()
        base = "https://api-free.deepl.com" if key.endswith(":fx") else "https://api.deepl.com"
        body = {"text": teks_list, "target_lang": DEEPL_TUJUAN.get(bahasa_tujuan(), "ID"), "tag_handling": "xml",
                "ignore_tags": ["x"], "preserve_formatting": True}
        if sl != "auto" and sl in DEEPL_SUMBER:
            body["source_lang"] = DEEPL_SUMBER[sl]
        if konteks:
            body["context"] = konteks          # DeepL: petunjuk tambahan, tidak ikut diterjemahkan/dihitung karakter
        r = _http.post(base + "/v2/translate", json=body, headers={"Authorization": f"DeepL-Auth-Key {key}"}, timeout=30)
        if r.status_code == 456:
            return None, "kuota karakter akun DeepL habis"
        if r.status_code in (429, 529):
            return None, f"HTTP {r.status_code}"
        if r.status_code == 403:
            raise MesinGagal("Key DeepL ditolak. Periksa lagi key-nya di Pengaturan.")
        if r.status_code != 200:
            return None, f"gagal HTTP {r.status_code}: {r.text[:120]}"
        return [x.get("text", "") for x in r.json()["translations"]], ""
    except MesinGagal:
        raise
    except Exception as ex:
        return None, f"gagal: {ex.__class__.__name__}"


TES_MESIN_KIRIM = []      # uji: catatan permintaan tiruan (mesin, teks, bahasa asal, konteks)


def kode_sumber_mesin(sumber=None):
    """Nama bahasa asal ('Jepang', ..) -> kode mesin; 'auto' bila tidak diketahui. Teks pendek berhuruf kanji saja
    mudah dikira Mandarin oleh deteksi otomatis (手紙 = surat di Jepang, tisu toilet di Mandarin), jadi bahasa asal
    game selalu dikirim bila diketahui."""
    s = sumber or SET.get("bahasa_sumber") or ""
    s = "Jepang" if str(s).startswith("campuran") else s
    return KODE_BHS.get(s, "auto")


def mesin_terjemah(teks_list, mesin=None, sumber=None, konteks=""):
    """Terjemahkan daftar teks (sudah bertopeng) dengan mesin non-AI. Hasil disimpan di cache: teks sama tidak diminta 2x.
    -> list hasil. MesinGagal bila belum siap / dibatasi / batas harian tercapai."""
    m = mesin or mesin_dipilih()
    alasan = mesin_siap(m)
    if alasan:
        raise MesinGagal(alasan)
    sl = kode_sumber_mesin(sumber)
    tl = KODE_BHS[bahasa_tujuan()]
    cache = _cache_mesin()
    hasil = [None] * len(teks_list)
    perlu = []
    for i, t in enumerate(teks_list):
        if not str(t).strip():
            hasil[i] = t
            continue
        c = cache.get(_kunci_cache(m, sl, tl, t))
        if c is not None:
            hasil[i] = c
        else:
            perlu.append(i)
    if not perlu:
        return hasil
    st = _mesin_st()
    if float(st["blok"].get(m) or 0) > time.time():
        sisa = int(float(st["blok"][m]) - time.time())
        raise MesinGagal(f"{MESIN_NAMA[m].split(' (')[0]} masih dijeda {max(1, sisa // 60)} menit lagi "
                         f"({st['alasan'].get(m, 'dibatasi')}). Pakai AI dulu.")
    jml = sum(len(teks_list[i]) for i in perlu)
    if st["karakter"].get(m, 0) + jml > batas_harian(m):
        raise MesinGagal(f"Batas harian {MESIN_NAMA[m].split(' (')[0]} ({batas_harian(m):,} karakter) tercapai. "
                         "Lanjut besok, atau naikkan batasnya di Pengaturan.".replace(",", "."))
    # kelompokkan per permintaan (MAKS_KELOMPOK). Google gratis: hanya teks satu baris yang digabung (dipisah
    # pindah baris); teks berpindah baris dikirim sendiri agar baris balasan bisa dicocokkan.
    maks_n, maks_k = MAKS_KELOMPOK[m]
    kel, cur, n = [], [], 0
    for i in perlu:
        t = teks_list[i]
        sendiri = m == "google" and ("\n" in t or len(t) > maks_k)
        if cur and (sendiri or len(cur) >= maks_n or n + len(t) > maks_k):
            kel.append(cur)
            cur, n = [], 0
        cur.append(i)
        n += len(t)
        if sendiri:
            kel.append(cur)
            cur, n = [], 0
    if cur:
        kel.append(cur)
    try:
        antre = list(kel)
        while antre:
            g = antre.pop(0)
            _jaga_laju(m)
            out, gagal = _kirim_mesin(m, [teks_list[i] for i in g], sl, tl, konteks)
            st["req"][m] = st["req"].get(m, 0) + 1
            if out is None and gagal == "pisah":         # baris balasan tidak cocok: kirim ulang satu per satu
                antre[:0] = [[i] for i in g]
                continue
            if out is None:
                if m == "deepl" and "kuota" in gagal:      # 456: batas akun habis, mundur bertingkat tidak berguna
                    st["blok"][m] = time.time() + 24 * 3600
                    st["alasan"][m] = gagal
                    _mesin_simpan(st)
                    raise MesinGagal("Kuota karakter akun DeepL habis. Cek sisa kuota di akun DeepL-mu; sementara itu "
                                     "dipakai AI atau Google Translate.")
                if gagal.startswith("HTTP") or "kuota" in gagal:
                    raise _dibatasi(m, st, gagal)
                _mesin_simpan(st)
                raise MesinGagal(f"{MESIN_NAMA[m].split(' (')[0]} gagal ({gagal}). Coba lagi nanti atau pakai AI.")
            for i, t in zip(g, out):
                hasil[i] = t
                cache[_kunci_cache(m, sl, tl, teks_list[i])] = t
                st["karakter"][m] = st["karakter"].get(m, 0) + len(teks_list[i])
            st["mundur"][m] = max(0, int(st["mundur"].get(m, 0)) - 1)     # lancar: tingkat mundur turun pelan-pelan
    finally:
        _mesin_simpan(st)
        _cache_simpan()
    return hasil


def kunci_istilah(teks, daftar, ist, kind=None):
    """Istilah/nama tokoh yang muncul di teks diganti token {n} bernilai terjemahan wajibnya, jadi mesin tidak
    mengeja ulang nama dengan cara lain. Istilah panjang lebih dulu; istilah berupa angka/simbol saja dilewati.
    Kunci label di dialog (bukan sebutan menu): diganti padanannya yang pertama bila ada, kalau tidak dibiarkan
    diterjemahkan mesin."""
    if not ist:
        return teks
    for a, t in istilah_relevan(teks, ist, 40):
        if not HURUF.search(a) or not str(t).strip():
            continue
        if istilah_label(a, t) and istilah_cocok(a, teks) and not istilah_dipaksa(a, t, teks, kind):
            pd = padanan_istilah(a)
            if not pd:
                continue
            t = pd[0]
        r = pola_istilah(a, kurung=True) if re.search(r"[A-Za-z0-9]", a) else re.compile(re.escape(a))

        def ganti(_m, t=t):
            daftar.append(t)
            return "{%d}" % len(daftar)
        teks = r.sub(ganti, teks)
    return teks


def deepl_cek_key(key=None):
    """Periksa key DeepL lewat /v2/usage (tidak memakai kuota). Hasil disimpan di mesin_status.json (ditampilkan di
    kartu Mesin). -> {"ok", "jenis" Free/Pro, "pakai", "batas", "pesan", "waktu"}.
    Key berakhiran ':fx' = DeepL API Free (api-free.deepl.com), selain itu Pro (api.deepl.com). Batas akun bisa
    bulanan atau seumur akun (akun baru), jadi tidak disebut 'bulan ini'."""
    key = (key if key is not None else SET.get("deepl_key", "")).strip()
    if not key:
        return {"ok": False, "pesan": "Key DeepL belum diisi."}
    jenis = "Free" if key.endswith(":fx") else "Pro"
    base = "https://api-free.deepl.com" if jenis == "Free" else "https://api.deepl.com"
    if os.environ.get("PENERJEMAH_TES"):
        kode = int(os.environ.get("PENERJEMAH_TES_DEEPL_KODE") or 200)
        j = {"character_count": 1200, "character_limit": 500000}
    else:
        try:
            r = _http.get(base + "/v2/usage", headers={"Authorization": f"DeepL-Auth-Key {key}"}, timeout=10)
            kode = r.status_code
            j = r.json() if kode == 200 else {}
        except Exception as ex:
            kode, j = None, {"galat": ex.__class__.__name__}
    if kode == 200:
        pakai, batas = int(j.get("character_count") or 0), int(j.get("character_limit") or 0)
        sisa = max(0, batas - pakai)
        f = lambda n: f"{n:,}".replace(",", ".")
        h = {"ok": True, "jenis": jenis, "pakai": pakai, "batas": batas,
             "pesan": f"DeepL {jenis} aktif: terpakai {f(pakai)} dari {f(batas)} karakter, sisa {f(sisa)}."
             if batas else f"DeepL {jenis} aktif."}
        if batas and sisa <= 0:
            h.update(ok=False, pesan=f"Kuota karakter akun DeepL {jenis} habis ({f(pakai)} dari {f(batas)}).")
    elif kode == 403:
        salah = "Pro" if jenis == "Free" else "Free"
        h = {"ok": False, "jenis": jenis, "pesan": f"Key DeepL ditolak (403). Pastikan key-nya lengkap; key {jenis} "
                                                   f"tidak bisa dipakai di layanan {salah}."}
    elif kode == 456:
        h = {"ok": False, "jenis": jenis, "pesan": "Kuota karakter akun DeepL habis (456)."}
    elif kode is None:
        h = {"ok": False, "jenis": jenis, "pesan": f"DeepL belum bisa diperiksa ({j.get('galat')}); periksa internet lalu coba lagi."}
    else:
        h = {"ok": False, "jenis": jenis, "pesan": f"Pemeriksaan key DeepL gagal (HTTP {kode})."}
    h["waktu"] = int(time.time())
    try:
        st = _mesin_st()
        st["deepl_akun"] = dict(h, sidik=hashlib.sha1(key.encode()).hexdigest()[:10])
        _mesin_simpan(st)
    except Exception:
        pass
    return h


def _topeng_mesin(teks, pola, m, ist=None, kind=None):
    m_teks, daftar = topeng_ai(teks, pola)
    m_teks = kunci_istilah(m_teks, daftar, ist, kind)
    if m == "deepl":
        m_teks = re.sub(r"\{(\d+)\}", r'<x id="\1"/>', m_teks)
    return m_teks, daftar


def _buka_topeng_mesin(hasil, daftar, m):
    if m == "deepl":
        hasil = re.sub(r'<x\s+id="(\d+)"\s*/>', r"{\1}", hasil)
    hasil = html_lib.unescape(hasil) if m == "google_resmi" else hasil
    hasil = hasil.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    hasil = perbaiki_token(re.sub(r"[(（]\s*\{(\d+)\}\s*[)）]", r"{\1}", hasil))     # '({2})' -> '{2}'
    return pulihkan(hasil, daftar)


def _cjk(s):
    return bool(JP.search(s) or HANGUL.search(s))


def gabung_baris(teks):
    """Satu kalimat yang dipotong pindah baris (bungkus kotak pesan) disatukan sebelum dikirim ke mesin: mesin
    menerjemahkan per baris, jadi kalimat terpotong jadi kacau. -> (teks, jumlah_baris) atau (teks, 1) bila
    tidak disatukan (baris kosong di tengah = paragraf terpisah)."""
    if "\n" not in teks.strip("\n") or "\n\n" in teks.strip("\n"):
        return teks, 1
    baris = [b.strip() for b in teks.strip("\n").split("\n")]
    if any(not b for b in baris):
        return teks, 1
    sambung = "" if _cjk(teks) else " "
    return sambung.join(baris), len(baris)


def bagi_kata(teks, bobot):
    """Bagi teks hasil terjemahan menjadi len(bobot) potong di batas spasi, sebanding dengan panjang bagian aslinya.
    -> list atau None bila katanya kurang."""
    n = len(bobot)
    if n <= 1:
        return [teks]
    kata = teks.split()
    if len(kata) < n:
        return None
    pj = [len(w) + 1 for w in kata]
    total, tot_b = sum(pj), (sum(bobot) or n)
    out, mulai = [], 0
    for k in range(n - 1):
        target = total * sum(bobot[:k + 1]) / tot_b
        c, best = sum(pj[:mulai]), None
        for j in range(mulai + 1, len(kata) - (n - 1 - k) + 1):
            c += pj[j - 1]
            d = abs(c - target)
            if best is None or d < best[0]:
                best = (d, j)
        out.append(" ".join(kata[mulai:best[1]]))
        mulai = best[1]
    out.append(" ".join(kata[mulai:]))
    return out


def bungkus_ulang(asli, tl):
    """Terjemahan kalimat yang tadinya dipotong beberapa baris dibungkus lagi ke jumlah baris yang sama."""
    baris = asli.strip("\n").split("\n")
    bag = bagi_kata(tl.strip(), [max(1, len(b.strip())) for b in baris])
    return "\n".join(bag) if bag else tl


def _rapikan_pendek(asli, tl):
    """Menu/item pendek dari bahasa berhuruf kanji/hangul: huruf pertama kapital, tanpa titik di akhir bila
    aslinya tidak bertitik."""
    if not tl or not _cjk(asli):
        return tl
    if tl[0].islower():
        tl = tl[0].upper() + tl[1:]
    if tl.endswith(".") and not re.search(r"[。.．]\s*$", asli):
        tl = tl[:-1]
    return tl


def terjemah_mesin_teks(teks_list, pola, mesin=None, ist=None, sumber=None, jenis=None, konteks=""):
    """Teks asli (berkode game) -> [(terjemahan, kode_ok)] lewat mesin non-AI; kode game dilindungi, istilah wajib
    dikunci (ist), kalimat yang dibungkus beberapa baris disatukan lalu dibungkus lagi (bila tanpa kode game).
    jenis: daftar kind per teks (opsional) untuk merapikan menu/item pendek."""
    kpl = {k: n for k, t in enumerate(teks_list) for n in [kepala_dialog(t)] if n}        # nama di baris pertama: hanya kalimatnya yang dikirim
    if kpl:
        potong = [lepas_baris_kode(t)[1].split("\n", 1)[1] if k in kpl else t for k, t in enumerate(teks_list)]
        return [(_pasang_kepala(teks_list[k], t, kpl[k]), ok) if k in kpl else (t, ok)
                for k, (t, ok) in enumerate(_mesin_teks(potong, pola, mesin, ist, sumber, jenis, konteks))]
    return _mesin_teks(teks_list, pola, mesin, ist, sumber, jenis, konteks)


def _pasang_kepala(asli, tl, nama):
    awal, asli = lepas_baris_kode(asli)
    return awal + asli.split("\n", 1)[0].replace(nama, KEPALA["tl"].get(nama) or nama, 1) + "\n" + tl if (tl or "").strip() else tl


def _mesin_teks(teks_list, pola, mesin=None, ist=None, sumber=None, jenis=None, konteks=""):
    m = mesin or mesin_dipilih()
    kirim, info = [], []
    for k, t in enumerate(teks_list):
        mt, daftar = _topeng_mesin(t, pola, m, ist, (jenis or [None] * len(teks_list))[k])
        n_br = 1
        if not lindungi(t, pola)[1]:                     # tanpa kode game: aman disatukan & dibungkus ulang
            mt, n_br = gabung_baris(mt)
        kirim.append(mt)
        info.append((daftar, n_br))
    latin = [k for k, t in enumerate(teks_list) if baris_latin_di_cjk(t, sumber, pola)]
    if latin:
        # game Jepang/Korea/Mandarin dengan baris Inggris (rilis campuran): baris itu dikirim sebagai bahasa Inggris,
        # karena mesin yang diberi tahu "dari Jepang" sering mengembalikan kalimat Inggris apa adanya
        out = [None] * len(kirim)
        sisa = [k for k in range(len(kirim)) if k not in set(latin)]
        for idx, sb in ((sisa, sumber), (latin, "Inggris")):
            if idx:
                for k, h in zip(idx, mesin_terjemah([kirim[k] for k in idx], m, sb, konteks)):
                    out[k] = h
    else:
        out = mesin_terjemah(kirim, m, sumber, konteks)
    hasil = []
    for k, ((daftar, n_br), h, asli) in enumerate(zip(info, out, teks_list)):
        t, ok = _buka_topeng_mesin(h or "", daftar, m)
        if ok:
            t = betulkan_letak(asli, t, pola)[0] or t
        t = t.strip("\n") if not asli.endswith("\n") else t
        if n_br > 1:
            t = bungkus_ulang(asli, t)
        kd = (jenis or [None] * len(teks_list))[k]
        if kd in JENIS_PENDEK and "\n" not in asli.strip():
            t = _rapikan_pendek(asli, t)
        # diperiksa seperti hasil AI: istilah wajib yang muncul di asli harus ada di hasil (token istilah yang
        # dibuang/diubah mesin, atau istilah yang tidak terkunci karena terpotong kode) -> ditolak, baris diserahkan ke AI
        if ok and ist and istilah_mesin_hilang(asli, t, ist, kd):
            ok = False
        hasil.append((t, ok and tag_sama(asli, t, pola)))
    return hasil


def baris_latin_di_cjk(teks, sumber, pola=None):
    """True bila bahasa sumber Jepang/Korea/Mandarin tetapi baris ini berhuruf Latin saja (mis. "%1 takes %2 damage!")."""
    if sumber not in ("Jepang", "Korea", "Mandarin") or bahasa_tujuan() == "Inggris":
        return False
    t = lindungi(teks, pola)[0] if pola is not None else teks
    t = re.sub(r"\{\d+\}", " ", t)
    return not (JP.search(t) or HANGUL.search(t) or AKSARA_LAIN.search(t)) and len(re.findall(r"[A-Za-z]", t)) >= 2


def istilah_mesin_hilang(asli, tl, ist, kind=None):
    """Istilah wajib yang muncul di teks asli tetapi terjemahannya (atau teks aslinya bila 'tetap') tidak ada di hasil.
    Kunci label di dialog: yang diperiksa padanannya (bila ada)."""
    lo = (tl or "").lower()
    # istilah di dalam tag game ([nm t="優希"]) tidak diterjemahkan (tag dijaga apa adanya): bukan istilah yang hilang.
    # Dulu dialog KiriKiri bertag nama selalu gagal di sini, jadi hasil mesinnya dibuang dan baris tetap bahasa asli.
    asli = _RE_TAG_VIS.sub("", asli or "")
    for a, t in istilah_relevan(asli, ist, 40):
        t = (t or "").strip()
        if istilah_label(a, t) and istilah_cocok(a, asli) and not istilah_dipaksa(a, t, asli, kind):
            pd = padanan_istilah(a)
            if not pd:
                continue
            t = pd[0]
        if len(a.strip()) >= 2 and t and t.lower() not in lo:
            return a
    return None


_RE_TAG_VIS = re.compile(r"\[[^\]\n]*\]|" + tag_sudut(r"[^<>\n]*") + r"|\\[A-Za-z]+\[[^\]]*\]")


def hasil_mesin_layak(asli, tl, sumber):
    """Saringan hasil mesin sebelum disimpan: kosong, sama persis dengan asli, atau masih berhuruf Jepang/Korea
    (bahasa asal Jepang/Korea) = ditolak, baris dibiarkan untuk AI."""
    t = (tl or "").strip()
    if not t or (t == asli.strip() and HURUF.search(asli)):
        return False
    # huruf di dalam tag game ([nm t="翔太"], <ruby=…>) bukan sisa terjemahan: dulu dialog KiriKiri bertag nama selalu
    # ditolak di sini, jadi baris yang ditolak AI tetap bahasa asli walau mesin sudah menerjemahkannya
    tv = _RE_TAG_VIS.sub("", t)
    if sumber in ("Jepang", "Korea", "Mandarin") and (JP.search(tv) or HANGUL.search(tv)):
        return False
    return True


# ---- pola pelindung buatan pengguna (H2): bagian teks yang tidak boleh diterjemahkan ----
def file_pola_lindung(pr):
    return os.path.join(pr.kerja, "pola_lindung.txt")


def baca_pola_lindung(pr):
    """pola_lindung.txt: satu pola per baris. Teks biasa = dicari persis; diapit /.../ = regex. '#' = catatan."""
    p = file_pola_lindung(pr)
    out = []
    if pr is None or not os.path.exists(p):
        return out
    for b in _baca(p, encoding="utf-8-sig").splitlines():
        b = b.strip()
        if not b or b.startswith("#"):
            continue
        if len(b) > 2 and b.startswith("/") and b.endswith("/"):
            try:
                re.compile(b[1:-1])
                out.append(b[1:-1])
            except re.error:
                continue
        else:
            out.append(re.escape(b))
    return out


def pola_plus(pr, pola):
    """Pola kode engine + pola pelindung pengguna + alamat situs: dipakai saat menyembunyikan teks dari AI/mesin."""
    tambahan = baca_pola_lindung(pr) if pr is not None else []
    tambahan.append(r"\[(?:https?://)?[A-Za-z0-9.-]+\.(?:com|net|org|io|xyz|info|jp|me|gg|co|to|cc|site|online|games?)\]")
    try:
        return re.compile("|".join(f"(?:{x})" for x in [pola.pattern] + tambahan))
    except re.error:
        return pola


def periksa_pola_lindung(teks):
    """Untuk editor: pola yang tidak valid -> daftar pesan."""
    salah = []
    for n, b in enumerate(str(teks or "").splitlines(), 1):
        b = b.strip()
        if len(b) > 2 and b.startswith("/") and b.endswith("/"):
            try:
                re.compile(b[1:-1])
            except re.error as ex:
                salah.append(f"baris {n}: {ex}")
    return salah


# ---- bantu terjemah per baris (editor) ----
def bantu_mesin(pr, teks, mesin=None):
    """Tombol 🌐 di editor. -> {"t", "kode_ok", "mesin"}"""
    teks = str(teks or "")
    if not teks.strip():
        raise ValueError("Teks asli kosong.")
    m = mesin or mesin_dipilih()
    (t, ok), = terjemah_mesin_teks([teks], pola_plus(pr, pola_engine(pr)), m,
                                   ist=baca_istilah(pr) if pr is not None else None, sumber=bahasa_proyek_mesin(pr))
    return {"t": t, "kode_ok": ok, "mesin": MESIN_NAMA[m].split(" (")[0]}


_BAHASA_PROYEK = {}


def bahasa_proyek_mesin(pr):
    """Bahasa asal game (deteksi dari seluruh teks, disimpan sementara) untuk tombol 🌐 per baris."""
    if pr is None:
        return None
    if SET.get("bahasa_sumber") in KODE_BHS:
        return SET["bahasa_sumber"]
    if pr.kerja not in _BAHASA_PROYEK:
        try:
            data = muat_entries(pr)
            _BAHASA_PROYEK[pr.kerja] = deteksi_bahasa(data["entries"]) if data else None
        except Exception:
            _BAHASA_PROYEK[pr.kerja] = None
    return _BAHASA_PROYEK[pr.kerja]


def bantu_ai(pr, teks, konteks=None):
    """Tombol ✨ di editor: 2-3 pilihan terjemahan + penjelasan singkat arti. konteks: {sebelum: [..], sesudah: [..],
    pembicara, jenis, terjemahan}. -> {"pilihan": [{"t", "kode_ok"}], "arti": str}"""
    teks = str(teks or "")
    if not teks.strip():
        raise ValueError("Teks asli kosong.")
    konteks = konteks or {}
    pola = pola_engine(pr)
    pola_l = pola_plus(pr, pola)
    mt, daftar = topeng_ai(teks, pola_l)
    mt = ke_tanda(mt, daftar)
    bhs = nama_tujuan()
    ist = [f"{a} = {t}" for a, t in istilah_relevan(teks, baca_istilah(pr), 20)]
    cerita, tokoh = baca_ringkasan(pr) if pr is not None else ("", [])
    bag = []
    if cerita and cerita.strip() != "CERITA: -":
        bag.append("Ringkasan cerita:\n" + cerita[:600])
    if ist:
        bag.append("Istilah wajib:\n" + "\n".join(ist))
    if konteks.get("sebelum"):
        bag.append("Kalimat sebelumnya:\n" + "\n".join(str(x)[:200] for x in konteks["sebelum"][-3:]))
    if konteks.get("sesudah"):
        bag.append("Kalimat sesudahnya:\n" + "\n".join(str(x)[:200] for x in konteks["sesudah"][:2]))
    if konteks.get("pembicara"):
        bag.append(f"Pembicara: {konteks['pembicara']}")
    if konteks.get("terjemahan"):
        bag.append(f"Terjemahan sekarang (mungkin kurang pas): {konteks['terjemahan']}")
    jumlah_kode = len(daftar)
    sistem = (f"Kamu penerjemah game profesional ke {bhs}. Beri 2 atau 3 pilihan terjemahan alami untuk teks yang diminta, "
              "lalu jelaskan singkat (1-2 kalimat) arti teks aslinya dalam bahasa Indonesia, termasuk nuansa, ungkapan, "
              "atau permainan kata bila ada. " + (f"Token {{1}}..{{{jumlah_kode}}} adalah kode game: tulis persis, jangan diterjemahkan "
              "atau dihapus. " + ("<1>kata</1> = kata berwarna: bungkus terjemahan kata yang sama. " if "</" in mt else "") if jumlah_kode else "") + aturan_nama_kini() +
              ' Balas HANYA JSON: {"pilihan": ["...", "..."], "arti": "..."}')
    prompt = ("\n\n".join(bag) + "\n\n" if bag else "") + "Teks yang diterjemahkan:\n" + mt
    if os.environ.get("PENERJEMAH_TES"):
        balas = json.dumps({"pilihan": [f"(TL) {mt}", f"(TL2) {mt}"], "arti": "Arti uji."})
    else:
        global KOLAM
        if KOLAM is None:
            KOLAM = Kolam()
            KOLAM.bangun()
        balas, _, st = panggil_ai(prompt, sistem, suhu=0.5)
        if st != "OK" or not balas:
            raise RuntimeError("AI sedang tidak bisa dipakai (kuota habis atau ditolak). Coba lagi nanti atau pakai tombol 🌐.")
    j = None
    m = re.search(r"\{.*\}", balas, re.S)
    if m:
        try:
            j = json.loads(m.group(0))
        except ValueError:
            j = None
    if not isinstance(j, dict):
        j = {"pilihan": [x for x in balas.splitlines() if x.strip()][:3], "arti": ""}
    out = []
    for p in (j.get("pilihan") or [])[:3]:
        t, ok = pulihkan(perbaiki_token(dari_tanda(str(p), daftar)), daftar)
        t = rapikan_br(teks, t)
        if ok:
            t = betulkan_letak(teks, t, pola)[0] or t
        out.append({"t": t, "kode_ok": ok and tag_sama(teks, t, pola)})
    if not out:
        raise RuntimeError("Balasan AI tidak bisa dibaca. Coba lagi.")
    return {"pilihan": out, "arti": str(j.get("arti") or "").strip()}


def _bentuk_kode(teks_bertopeng):
    """Nama variabel/path/kunci: tidak dikirim ke mesin."""
    return SET.get("saring_pengenal", True) and tampak_pengenal(teks_bertopeng)


def isi_dengan_mesin(pr, kind_pendek=False, hanya_asli=None):
    """Mode 'cadangan' (sesudah AI) atau 'campur' (sebelum AI, teks pendek menu/item/skill):
    baris kosong diisi mesin non-AI, ditandai sumber 'mesin' agar mudah dicek di editor. -> jumlah"""
    data = muat_entries(pr)
    if not data:
        return 0
    es = data["entries"]
    pola = pola_engine(pr)
    pola_l = pola_plus(pr, pola)
    ist_utuh = baca_istilah(pr)
    peta_lain = peta_bahasa_lain(es, pola) if bahasa_disaring() else set()
    pilih = []
    for i, e in enumerate(es):
        o = e.get("original") or ""
        if hanya_asli is not None and o not in hanya_asli:
            continue                                 # hanya kalimat yang ditolak semua model AI
        tl = (e.get("translation") or "").strip()
        # baris yang AI salin apa adanya (belum diterjemahkan) juga diisi mesin pada mode cadangan
        salinan = not kind_pendek and tl and tl == o.strip() and (e.get("salin_ai") or hanya_asli is not None) \
            and perlu_ulang(e, pola)                 # ditolak AI: teks asli sempat dipakai sementara
        if not o.strip() or (tl and not salinan) or e.get("dilewati") or e.get("lain") \
                or e.get("tanda") == "kunci" or (e.get("dirujuk") and e.get("boleh") is not True) or bukan_teks(o) \
                or istilah_tetap_utuh(o, ist_utuh) or i in peta_lain or _bentuk_kode(lindungi(o, pola_l)[0]):
            continue
        if kind_pendek and (pesan_tempur_mv(e) or not pendek_untuk_mesin(e) or not (
                e.get("kind") in ("database", "sistem", "nama", "ui", "menu", "tabel", "tombol")
                and _vis_len(o) <= 24 and "\n" not in o.strip())):
            continue
        pilih.append(i)
    if not pilih:
        return 0
    m = mesin_dipilih()
    sumber = SET.get("bahasa_sumber") if SET.get("bahasa_sumber") in KODE_BHS else deteksi_bahasa(es)
    sumber = "Jepang" if str(sumber).startswith("campuran") else sumber
    if sumber == bahasa_tujuan():
        return 0
    ist = baca_istilah(pr)
    # kalimat yang dipecah ke beberapa entri berurutan (tanpa kode game) dikirim sebagai satu kalimat, lalu dibagi
    # lagi sebanding panjang tiap bagian aslinya
    lanjut = peta_lanjut(es, pr.engine) if not kind_pendek else set()
    unit = []
    grup = kelompok_lanjut(pilih, lanjut)            # semua baris terpilih, yang bersambung dijadikan satu kelompok
    for g in grup:
        if len(g) > 1 and all(not lindungi(es[i]["original"], pola_l)[1] and "\n" not in es[i]["original"].strip()
                              for i in g):
            unit.append(g)
        else:
            unit.extend([i] for i in g)
    sambung = "" if sumber in ("Jepang", "Mandarin") else " "
    UI.langkah("Mengisi menu pendek dengan mesin" if kind_pendek else "Mengisi sisa baris dengan mesin")
    print(f"{len(pilih)} baris {'pendek (menu/item/skill) ' if kind_pendek else 'yang belum diterjemahkan AI '}"
          f"diterjemahkan dengan {MESIN_NAMA[m].split(' (')[0]}...")
    n = tolak = 0
    bar = Progres(MESIN_NAMA[m].split(" (")[0], (len(unit) + 39) // 40, len(pilih)) if len(pilih) >= 20 else None
    if bar:
        bar.mulai()
    try:
        for k in range(0, len(unit), 40):
            us = unit[k:k + 40]
            teks = [sambung.join(es[i]["original"].strip() for i in u) if len(u) > 1 else es[u[0]]["original"] for u in us]
            jenis = [es[u[0]].get("kind") for u in us]
            konteks = "Short labels from a video game menu (items, skills, commands)." if kind_pendek else ""
            try:
                hasil = terjemah_mesin_teks(teks, pola_l, m, ist=ist, sumber=sumber, jenis=jenis, konteks=konteks)
            except MesinGagal as ex:
                print(f"  {ex}")
                break
            for u, src, (t, ok) in zip(us, teks, hasil):
                if not ok or not hasil_mesin_layak(src, t, sumber):
                    tolak += len(u)
                    continue
                bag = [t] if len(u) == 1 else bagi_kata(t, [max(1, len(es[i]["original"].strip())) for i in u])
                if not bag:
                    tolak += len(u)
                    continue
                if kind_pendek and not all(_muat_kotak(es[i], b) for i, b in zip(u, bag)):
                    tolak += len(u)
                    continue
                for i, b in zip(u, bag):
                    es[i]["translation"] = b
                    es[i]["sumber"] = "mesin"
                    es[i].pop("salin_ai", None)
                    n += 1
            if bar:
                bar.tambah(ok=sum(len(u) for u in us))
            if n and k % 400 == 0:
                simpan_teks(pr, data, ringan=True)
    finally:
        if bar:
            bar.selesai()
        simpan_teks(pr, data)
    if tolak:
        print(f"  {tolak} baris hasil mesin ditolak (kode game berubah, masih berhuruf asli, atau sama dengan aslinya); "
              "dibiarkan untuk AI.")
    print(f"  {n} baris diisi mesin (label '🌐 dari mesin' di editor; sebaiknya dicek).")
    return n

KEMBAR_PENDEK_MENU = 24        # lebar terlihat maks. teks menu/item/sistem yang dianggap pendek
KEMBAR_PENDEK_DIALOG = 30      # lebar terlihat maks. dialog pendek (huruf Jepang dihitung 2)


def kembar_dengan_mesin(pr):
    """Sebelum AI: kalimat pendek yang muncul lebih dari sekali (di file mana pun) diterjemahkan mesin SEKALI lalu
    disalin ke semua kembarannya.
    - menu/item/sistem/nama: hasil mesin dipakai langsung (sumber 'mesin').
    - dialog/pilihan pendek: hasil mesin hanya DRAF (draf_mesin): proses 2 memeriksa tiap salinan menurut konteks dan
      pembicaranya; salinan yang tidak cocok diterjemahkan ulang sendiri tanpa mengubah salinan lain.
    -> (jumlah menu, jumlah draf dialog)"""
    data = muat_entries(pr)
    if not data:
        return 0, 0
    es = data["entries"]
    pola = pola_engine(pr)
    pola_l = pola_plus(pr, pola)
    ist_utuh = baca_istilah(pr)
    peta_lain = peta_bahasa_lain(es, pola) if bahasa_disaring() else set()
    kel = {}
    for i, e in enumerate(es):
        o = e.get("original") or ""
        if not o.strip() or (e.get("translation") or "").strip() or e.get("dilewati") or e.get("lain") \
                or e.get("tanda") == "kunci" or (e.get("dirujuk") and e.get("boleh") is not True) or bukan_teks(o) \
                or "\n" in o.strip() or istilah_tetap_utuh(o, ist_utuh) or i in peta_lain or _bentuk_kode(lindungi(o, pola_l)[0]):
            continue
        kd = e.get("kind")
        if pesan_tempur_mv(e):           # pesan pertempuran butuh konteks (ditempel ke nama): dikerjakan AI
            continue
        if kd in JENIS_PENDEK and _vis_len(o) <= KEMBAR_PENDEK_MENU and pendek_untuk_mesin(e):
            jenis = "menu"
        else:
            # dialog/pilihan tidak lagi dibuat draf mesin: tanpa konteks & pembicara hasilnya kaku dan kata gantinya
            # bertabrakan dengan baris sekitarnya; AI sendiri sudah menerjemahkan kalimat kembar sekali lalu menyalinnya
            continue
        mt = lindungi(o, pola_l)[0]
        if not HURUF.search(re.sub(r"\{\d+\}", "", mt)):
            continue
        kel.setdefault((jenis, kunci_setara(o)), []).append(i)
    kel = {k: v for k, v in kel.items() if len(v) >= 2}
    if not kel:
        return 0, 0
    sumber = SET.get("bahasa_sumber") if SET.get("bahasa_sumber") in KODE_BHS else deteksi_bahasa(es)
    sumber = "Jepang" if str(sumber).startswith("campuran") else sumber
    if sumber == bahasa_tujuan():
        return 0, 0
    m = mesin_dipilih()
    ist = baca_istilah(pr)
    daftar = list(kel.items())
    n_baris = sum(len(v) for _k, v in daftar)
    print(f"{len(daftar)} kalimat pendek kembar ({n_baris} baris) diterjemahkan {MESIN_NAMA[m].split(' (')[0]} sekali "
          "lalu disalin ke kembarannya...")
    n_menu = n_draf = 0
    try:
        for k in range(0, len(daftar), 40):
            pot = daftar[k:k + 40]
            wakil = [v[0] for _k, v in pot]
            try:
                hasil = terjemah_mesin_teks([es[i]["original"] for i in wakil], pola_l, m, ist=ist, sumber=sumber,
                                            jenis=[es[i].get("kind") for i in wakil])
            except MesinGagal as ex:
                print(f"  {ex}")
                break
            for ((jenis, _ks), ids), w, (t, ok) in zip(pot, wakil, hasil):
                if not ok or not hasil_mesin_layak(es[w]["original"], t, sumber):
                    continue
                for i in ids:
                    x = es[i]
                    if (x.get("translation") or "").strip():
                        continue
                    tl = t if i == w else sesuaikan_akhir(t, x["original"], es[w]["original"])[0]
                    if not tag_sama(x["original"], tl, pola) or not _muat_kotak(x, tl):
                        continue
                    x["translation"], x["sumber"] = tl, "mesin"
                    if jenis == "dialog":
                        x["draf_mesin"] = True
                        n_draf += 1
                    else:
                        n_menu += 1
    finally:
        simpan_teks(pr, data)
    if n_menu or n_draf:
        print(f"  {n_menu} baris menu/item langsung dipakai, {n_draf} baris dialog jadi draf "
              "(disesuaikan dengan pembicara & konteks saat cek kualitas).")
    return n_menu, n_draf


# ---------- mode hemat: Gemini Batch API (biaya ±50%, hasil siap dalam hitungan menit s/d 24 jam) ----------
BATCH_SISA_BIASA = 3            # sisa sedikit setelah batch selesai -> dikerjakan langsung dengan cara biasa


BATCH_GAGAL_HARI = 7          # key yang menolak Batch API (mis. key gratis): Batch tidak dicoba lagi selama ini


def batch_hemat_aktif():
    if not (SET.get("mode_hemat_batch") and SET.get("gemini_keys")):
        return False
    g = SET.get("batch_gagal") or {}
    return not (g.get("keys") == _sidik_keys_gemini() and time.time() - float(g.get("waktu") or 0) < BATCH_GAGAL_HARI * 86400)


def _sidik_keys_gemini():
    return hashlib.sha1("|".join(SET.get("gemini_keys") or []).encode()).hexdigest()[:10]


def catat_batch_gagal(ex=None):
    """Key Gemini menolak Batch API: catat (per set key) agar mode Hemat kuota memakai cara biasa tanpa mencoba lagi
    tiap kali. Key baru = dicoba lagi."""
    SET["batch_gagal"] = {"keys": _sidik_keys_gemini(), "waktu": int(time.time()), "alasan": str(ex or "")[:160]}
    try:
        simpan_pengaturan()
    except Exception:
        pass


def file_batch(pr):
    return os.path.join(pr.kerja, "batch_ai.json")


def _model_batch():
    for m in SET.get("model_gemini") or []:
        if not str(m).startswith("gemma"):
            return m
    return "gemini-2.5-flash"


def _payload_batch(prompt, sistem, model):
    cfg = {"temperature": 0.3, "maxOutputTokens": 8192}
    if "2.5" in model and "pro" not in model:
        cfg["thinkingConfig"] = {"thinkingBudget": 0}
    return {"contents": [{"parts": [{"text": prompt}]}], "systemInstruction": {"parts": [{"text": sistem}]} if sistem else None,
            "generationConfig": cfg, "safetySettings": SAFETY}


def _batch_kirim(paket, sistem, nama):
    """-> (nama job, model, nomor key)."""
    model = _model_batch()
    if os.environ.get("PENERJEMAH_TES"):
        return "batches/tes-" + str(int(time.time())), model, 0
    req = []
    for k, pk in enumerate(paket):
        pl = _payload_batch(pk["prompt"], sistem, model)
        if pl["systemInstruction"] is None:
            del pl["systemInstruction"]
        req.append({"request": pl, "metadata": {"key": f"p{k}"}})
    body = {"batch": {"display_name": nama[:100], "input_config": {"requests": {"requests": req}}}}
    galat = ""
    for ki, key in enumerate(SET.get("gemini_keys") or []):
        r = _http.post(f"{BASE_GEMINI}/models/{model}:batchGenerateContent", json=body,
                       headers={"x-goog-api-key": key}, timeout=180)
        if r.status_code == 200 and (r.json() or {}).get("name"):
            return r.json()["name"], model, ki
        galat = f"HTTP {r.status_code}: {r.text[:300]}"
    raise RuntimeError("Batch tidak bisa dikirim (" + galat + "). Mode hemat butuh key Gemini yang mendukung Batch API.")


def _batch_cek(job):
    """-> (keadaan, {kunci: teks}) ; keadaan: tunggu | selesai | gagal."""
    if os.environ.get("PENERJEMAH_TES"):
        if os.environ.get("PENERJEMAH_TES_BATCH_TUNGGU"):
            return "tunggu", {}
        return "selesai", {f"p{k}": _tes_palsu(pk["prompt"]) for k, pk in enumerate(job["paket"])}
    keys = SET.get("gemini_keys") or []
    key = keys[job.get("key", 0)] if job.get("key", 0) < len(keys) else (keys[0] if keys else "")
    r = _http.get(f"{BASE_GEMINI}/{job['nama']}", headers={"x-goog-api-key": key}, timeout=60)
    if r.status_code == 404:
        return "gagal", {}
    if r.status_code != 200:
        return "tunggu", {}
    j = r.json() or {}
    keadaan = str((j.get("metadata") or {}).get("state") or j.get("state") or "")
    if not j.get("done") and not keadaan.endswith("SUCCEEDED"):
        return ("gagal" if keadaan.endswith(("FAILED", "CANCELLED", "EXPIRED")) else "tunggu"), {}
    resp = j.get("response") or (j.get("metadata") or {}).get("output") or {}
    daf = resp.get("inlinedResponses") or (resp.get("output") or {}).get("inlinedResponses") or []
    if isinstance(daf, dict):
        daf = daf.get("inlinedResponses") or []
    hasil = {}
    for k, x in enumerate(daf):
        kunci = ((x.get("metadata") or {}).get("key")) or f"p{k}"
        cands = ((x.get("response") or {}).get("candidates")) or []
        if cands and "content" in cands[0]:
            hasil[kunci] = "".join(p.get("text", "") for p in cands[0]["content"].get("parts", []) if not p.get("thought")).strip()
    return ("selesai" if hasil or j.get("done") else "tunggu"), hasil


BATCH_MODEL = ["gemini-batch"]


HEMAT_GELOMBANG = 4          # mode hemat: cerita dikirim ke Batch dalam 4 gelombang agar tiap bagian membawa terjemahan bagian sebelumnya


def gelombang_hemat(entries, batches, n=HEMAT_GELOMBANG):
    """Pilih batch untuk satu kiriman Gemini Batch tanpa kehilangan konteks: batch yang baris sebelumnya sudah
    diterjemahkan (atau awal file) selalu ikut, selebihnya hanya tiap ke-n batch berurutan (awal rantai). Kiriman
    berikutnya dibuat sesudah hasil ini diambil, jadi KONTEKS SEBELUMNYA & kata ganti tokoh sudah berisi terjemahan,
    seperti alur biasa. Seluruh cerita selesai dalam kira-kira n kiriman."""
    pilih, jeda = [], n
    for b in batches:
        p = b[0] - 1
        siap = p < 0 or entries[p].get("file") != entries[b[0]].get("file") or bool((entries[p].get("translation") or "").strip())
        if siap or jeda >= n - 1:
            pilih.append(b)
            jeda = 0
        else:
            jeda += 1
    return pilih


def batch_langkah(pr, paket, sistem, terapkan):
    """Satu langkah mode hemat. -> "kirim" (job baru dikirim) | "tunggu" | "diambil" (hasil job sebelumnya diterapkan)
    | "lanjut" (tidak ada yang dikirim: sisa dikerjakan biasa)."""
    f = file_batch(pr)
    job = None
    if os.path.exists(f):
        try:
            job = baca_json(f)
        except Exception:
            job = None
    if job:
        keadaan, hasil = _batch_cek(job)
        umur = (time.time() - job.get("dibuat", time.time())) / 3600
        if keadaan == "tunggu":
            print(f"Mode hemat: batch AI masih diproses Google ({umur:.1f} jam). Hasil biasanya siap dalam beberapa jam, paling lama 24 jam.")
            print("Jalankan Terjemahkan lagi nanti untuk mengambil hasilnya. Pilih mode Seimbang bila ingin cara biasa sekarang.")
            return "tunggu"
        os.remove(f)
        if keadaan == "gagal":
            print("Mode hemat: batch AI gagal/kedaluwarsa di server. Mengirim ulang...")
        else:
            BATCH_MODEL[0] = job.get("model") or "gemini-batch"     # dicatat per baris (statistik mutu model)
            n = terapkan([(pk, hasil.get(f"p{k}", "")) for k, pk in enumerate(job["paket"])])
            print(f"Mode hemat: hasil batch diambil, {n} teks diterjemahkan.")
            return "diambil"
    if len(paket) <= BATCH_SISA_BIASA:
        return "lanjut"
    try:
        nama, model, ki = _batch_kirim(paket, sistem, f"oct {pr.nama}")
    except RuntimeError as ex:
        # mis. HTTP 400 FAILED_PRECONDITION: key itu tidak bisa memakai Batch API. Terjemahan tidak berhenti.
        catat_batch_gagal(ex)
        print(f"[!] Gemini Batch tidak bisa dipakai: {str(ex).split('. Mode hemat')[0]}.")
        print(f"    Biasanya key Gemini gratis tidak bisa memakai Batch API. Terjemahan dilanjutkan dengan cara biasa, dan "
              f"Batch tidak dicoba lagi {BATCH_GAGAL_HARI} hari untuk key ini (mode Hemat kuota tetap memakai Google/DeepL).")
        return "lanjut"
    simpan_json(f, {"nama": nama, "model": model, "key": ki, "dibuat": time.time(),
                    "paket": [{"ids": p["ids"], "asli": p["asli"], "prompt": p["prompt"] if os.environ.get("PENERJEMAH_TES") else ""} for p in paket]})
    print(f"Mode hemat: {len(paket)} permintaan dikirim sekaligus ke Gemini Batch ({model}). Biaya ±50% dari cara biasa.")
    print("Hasil biasanya siap dalam beberapa jam (paling lama 24 jam). Jalankan Terjemahkan lagi nanti untuk mengambil hasilnya.")
    return "kirim"


# ---------- kolaborasi: ekspor/impor tabel (XLSX/CSV) & kamus global TMX ----------
KOLOM_TABEL = ["id", "bagian", "konteks", "pembicara", "asli", "terjemahan", "tanda", "catatan"]
KET_TANDA_TABEL = {"kunci": "jangan", "ulang": "ulang", "cek": "cek", "ok": "ok"}


def _xml_esc(s):
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(s if s is not None else ""))
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _kol_xlsx(n):
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def tulis_xlsx(path, header, baris, lebar=None):
    """XLSX sederhana tanpa pustaka luar (teks inline, baris judul tebal & dibekukan)."""
    rows = []
    for r, isi in enumerate([header] + list(baris), 1):
        tebal = ' s="1"' if r == 1 else ""
        sel = "".join(f'<c r="{_kol_xlsx(c)}{r}" t="inlineStr"{tebal}><is><t xml:space="preserve">{_xml_esc(v)}</t></is></c>'
                      for c, v in enumerate(isi))
        rows.append(f'<row r="{r}">{sel}</row>')
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in enumerate(lebar or []))
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
             + (f"<cols>{cols}</cols>" if cols else "") + "<sheetData>" + "".join(rows) + "</sheetData></worksheet>")
    gaya = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>'
            '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
    berkas = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                               '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                               '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                               '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                               '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                           'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Terjemahan" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                      '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
                                      '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": gaya,
        "xl/worksheets/sheet1.xml": sheet,
    }
    tmp = path + ".sementara"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n, isi in berkas.items():
            z.writestr(n, isi)
    os.replace(tmp, path)


def baca_xlsx(path):
    """-> daftar baris (list teks) dari lembar pertama. Mendukung sharedStrings & inlineStr (hasil Excel/Sheets/LibreOffice)."""
    import xml.etree.ElementTree as ET
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as z:
        nama = z.namelist()
        bersama = []
        if "xl/sharedStrings.xml" in nama:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                bersama.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
        lembar = "xl/worksheets/sheet1.xml" if "xl/worksheets/sheet1.xml" in nama else sorted(x for x in nama if x.startswith("xl/worksheets/sheet"))[0]
        akar = ET.fromstring(z.read(lembar))
    out = []
    for row in akar.iter("{%s}row" % ns["m"]):
        isi = {}
        for c in row.findall("m:c", ns):
            ref = re.match(r"([A-Z]+)", c.get("r", "A"))
            kol = 0
            for ch in ref.group(1):
                kol = kol * 26 + ord(ch) - 64
            t = c.get("t")
            if t == "inlineStr":
                v = "".join(x.text or "" for x in c.iter("{%s}t" % ns["m"]))
            else:
                ve = c.find("m:v", ns)
                v = ve.text if ve is not None and ve.text is not None else ""
                if t == "s" and v.isdigit() and int(v) < len(bersama):
                    v = bersama[int(v)]
            isi[kol - 1] = v
        if isi:
            out.append([isi.get(k, "") for k in range(max(isi) + 1)])
    return out


def _baris_tabel(pr, hanya_belum=False):
    for rel, full in _bagian_semua(pr):
        if rel.startswith("perlu_tinjau/") or rel in ("dilewati.json",):
            continue
        try:
            with open(full, encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError):
            continue
        for e in _es_bagian(d):
            if not (e.get("original") or "").strip() or e.get("dilewati"):
                continue
            if hanya_belum and (e.get("translation") or "").strip():
                continue
            eid = e.get("id") or f"{e.get('file')}|{e.get('path')}"
            yield [f"{rel}::{eid}", rel.replace(".json", ""), konteks_baris(e), e.get("pembicara") or "", e["original"],
                   e.get("translation") or "", KET_TANDA_TABEL.get(e.get("tanda"), ""), ""]


def ekspor_tabel(pr, fmt="xlsx", hanya_belum=False):
    """Semua baris (atau yang belum diterjemahkan) ke XLSX/CSV untuk dikerjakan di Excel/Google Sheets. -> (path, jumlah)."""
    if not ada_teks(pr):
        raise RuntimeError("Teks belum diambil. Jalankan Ambil teks dulu.")
    baris = list(_baris_tabel(pr, hanya_belum))
    d = os.path.join(ROOT, "_ekspor")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, f"{aman_nama(pr.nama)}_tabel_{time.strftime('%Y%m%d-%H%M')}.{'csv' if fmt == 'csv' else 'xlsx'}")
    if fmt == "csv":
        import csv
        with open(out, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(KOLOM_TABEL)
            w.writerows(baris)
    else:
        tulis_xlsx(out, KOLOM_TABEL, baris, [14, 18, 30, 12, 50, 50, 8, 20])
    return out, len(baris)


def baca_tabel(path):
    if path.lower().endswith(".csv"):
        import csv
        with open(path, encoding="utf-8-sig", newline="") as fh:
            contoh = fh.read(4096)
            fh.seek(0)
            try:
                dialek = csv.Sniffer().sniff(contoh, delimiters=",;\t")
            except csv.Error:
                dialek = csv.excel
            return [r for r in csv.reader(fh, dialek)]
    return baca_xlsx(path)


def impor_tabel(pr, path):
    """Terjemahan dari XLSX/CSV hasil ekspor (boleh sudah diedit di Excel/Sheets) kembali ke file bagian.
    Dicocokkan lewat kolom id; baris yang kode gamenya berbeda dari asli tidak dipakai. -> ringkasan."""
    rows = baca_tabel(path)
    if not rows:
        raise RuntimeError("Tabel kosong.")
    kepala = [str(x).strip().lower() for x in rows[0]]
    if "id" not in kepala or "terjemahan" not in kepala:
        raise RuntimeError("Kolom 'id' dan 'terjemahan' tidak ditemukan. Pakai tabel hasil Ekspor ke Excel/CSV dari aplikasi ini.")
    ki, kt = kepala.index("id"), kepala.index("terjemahan")
    kd = kepala.index("tanda") if "tanda" in kepala else None
    balik = {v: k for k, v in KET_TANDA_TABEL.items()}
    per_rel = defaultdict(dict)
    for r in rows[1:]:
        if len(r) <= max(ki, kt) or "::" not in str(r[ki]):
            continue
        rel, eid = str(r[ki]).split("::", 1)
        tanda = balik.get(str(r[kd]).strip().lower()) if kd is not None and kd < len(r) else None
        per_rel[rel][eid] = (str(r[kt]).replace("\r\n", "\n"), tanda)
    pola = pola_engine(pr)
    hasil = {"diubah": 0, "sama": 0, "kode": 0, "tidak_cocok": 0, "contoh_kode": []}
    dikenal = dict(_bagian_semua(pr))
    for rel, isi in per_rel.items():
        full = dikenal.get(rel)
        if not full:
            hasil["tidak_cocok"] += len(isi)
            continue
        with open(full, encoding="utf-8") as fh:
            d = json.load(fh)
        ubah = False
        ada = set()
        for e in _es_bagian(d):
            eid = e.get("id") or f"{e.get('file')}|{e.get('path')}"
            if eid not in isi:
                continue
            ada.add(eid)
            tl, tanda = isi[eid]
            if tanda and tanda != e.get("tanda"):
                pasang_tanda(e, tanda)
                ubah = True
            if e.get("tanda") == "kunci" or tl == (e.get("translation") or ""):
                hasil["sama"] += 1
                continue
            if tl.strip() and not tag_sama(e["original"], tl, pola):
                hasil["kode"] += 1
                if len(hasil["contoh_kode"]) < 5:
                    hasil["contoh_kode"].append(f"{rel}: {e['original'][:60]}")
                continue
            lama, sumber = e.get("translation"), e.get("sumber")
            e["translation"], e["sumber"] = tl, "manual"
            catat_riwayat(e, lama, sumber)
            hasil["diubah"] += 1
            ubah = True
        hasil["tidak_cocok"] += len(set(isi) - ada)
        if ubah:
            _tulis_bagian_teks(full, d)
    pr._cache_teks = {}
    return hasil


def _bahasa_tmx():
    return "en" if tujuan_en() else "id"


def ekspor_tmx():
    """Kamus global -> TMX 1.4 (dibuka di Translator++, OmegaT, Trados, dll). -> (path, jumlah)."""
    g = _muat_global()
    d = os.path.join(ROOT, "_ekspor")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, f"kamus_global_{_bahasa_tmx()}_{time.strftime('%Y%m%d-%H%M')}.tmx")
    tl_lang = _bahasa_tmx()
    tu, n = [], 0
    for k, slot in g.get("isi", {}).items():
        asli = slot.get("contoh") or k
        for a in slot.get("arti", []):
            if not (a.get("t") or "").strip() or not _info_global(a)["aktif"]:
                continue
            tu.append(f'<tu><tuv xml:lang="ja"><seg>{_xml_esc(asli)}</seg></tuv><tuv xml:lang="{tl_lang}"><seg>{_xml_esc(a["t"])}</seg></tuv></tu>')
            n += 1
    isi = ('<?xml version="1.0" encoding="UTF-8"?>\n<tmx version="1.4"><header creationtool="NgertiGame" creationtoolversion="'
           + _xml_esc(VERSI) + '" segtype="sentence" o-tmf="oct" adminlang="en" srclang="ja" datatype="plaintext"/>\n<body>\n'
           + "\n".join(tu) + "\n</body></tmx>\n")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(isi)
    return out, n


def impor_tmx(path):
    """TMX -> kamus global (sebagai arti manual dari sumber '(tmx)'). -> jumlah arti baru."""
    import xml.etree.ElementTree as ET
    akar = ET.parse(path).getroot()
    XL = "{http://www.w3.org/XML/1998/namespace}lang"
    hdr = akar.find("header")
    src = ((hdr.get("srclang") if hdr is not None else "") or "ja").lower()
    tl_lang = _bahasa_tmx()
    g = _muat_global()
    n = 0
    for tu in akar.iter("tu"):
        seg = {}
        for tuv in tu.findall("tuv"):
            lang = (tuv.get(XL) or tuv.get("lang") or "").lower()
            s = tuv.find("seg")
            if s is not None:
                seg[lang] = "".join(s.itertext())
        asli = next((v for k, v in seg.items() if k.split("-")[0] == src.split("-")[0]), None)
        tl = next((v for k, v in seg.items() if k.split("-")[0] == tl_lang), None)
        if not asli or not tl or not asli.strip() or not tl.strip() or bukan_teks(asli):
            continue
        k = kunci_setara(asli)
        slot = g["isi"].setdefault(k, {"contoh": asli.strip(), "arti": []})
        kt = kunci_setara(tl)
        if any(kunci_setara(a["t"]) == kt for a in slot["arti"]) or len(slot["arti"]) >= MAKS_ARTI:
            continue
        slot["arti"].append({"t": tl.strip(), "konteks": {}, "sumber": {"(tmx)": {"n": 1, "manual": 1}}})
        n += 1
    if n:
        simpan_json(file_kamus_global(), g)
    return n

# Istilah 'tetap seperti aslinya' ('X = =') punya dua jenis kunci:
#   penuh = selalu ditulis persis (nama tokoh/pembicara), di mana pun;
#   label = hanya teks sistem (menu, perintah, nama item) dan sebutan menu dalam kalimat ('pilih [Escape]') yang tetap
#           asli; di dialog/monolog kata itu diterjemahkan sesuai konteks, memakai padanan bila ada.
# Format istilah.txt (lama tetap berlaku):  'X = ='  |  'X = = [penuh]'  |  'X = = [label]'  |  'X = = | kabur/lari'
# Istilah yang diterjemahkan juga bisa dikunci: 'X = Y [penuh]' (= 'X = Y', Y dipakai di mana pun) dan 'X = Y [label]'
# (Y dipakai di menu, perintah, nama item; di dialog boleh disesuaikan konteks).
ISTILAH_INFO = {}             # asli -> {"jenis": "penuh"|"label"|None (otomatis), "padanan": [..]}
NAMA_KUNCI_PENUH = set()      # nama tokoh/pembicara/aktor (otomatis jadi kunci penuh)
KIND_KALIMAT = ("dialog", "pilihan")
_RE_KUNCI_JENIS = re.compile(r"\[(penuh|label)\]", re.I)


def urai_istilah_tetap(t):
    """Bagian kanan baris istilah yang diawali '=' -> (jenis|None, [padanan]) atau None bila bukan istilah tetap."""
    t = t.strip()
    if not t.startswith("="):
        return None
    sisa = t[1:].strip()
    m = _RE_KUNCI_JENIS.search(sisa)
    jenis = m.group(1).lower() if m else None
    sisa = _RE_KUNCI_JENIS.sub("", sisa).strip()
    if sisa and not sisa.startswith("|"):
        return None                       # '= sesuatu' bukan format istilah tetap
    padanan = [x.strip() for x in sisa.lstrip("|").split("/") if x.strip()]
    if padanan and not jenis:
        jenis = "label"                   # punya padanan untuk kalimat = kunci label
    return jenis, padanan


_RE_KUNCI_AKHIR = re.compile(r"\s*\[(penuh|label)\]\s*$", re.I)


def pisah_kunci(t):
    """'Pahlawan [label]' -> ('Pahlawan', 'label'); tanpa penanda (atau istilah tetap '= ...') -> (t, "")."""
    m = None if t.lstrip().startswith("=") else _RE_KUNCI_AKHIR.search(t)
    return (t[:m.start()].strip(), m.group(1).lower()) if m and t[:m.start()].strip() else (t, "")


def file_nama_kunci(pr):
    return os.path.join(pr.kerja, "nama_kunci_penuh.json")


def catat_nama_kunci(pr, entries, tokoh=()):
    """Nama pembicara, nama aktor database, dan tokoh ringkasan -> kunci penuh otomatis (disimpan untuk editor/cek)."""
    nama = {(e.get("pembicara") or "").strip() for e in entries if e.get("kind") in KIND_KALIMAT} - {""}
    for e in entries:
        if re.search(r"(^|/)actors?(\.json)?$", os.path.splitext(e.get("file") or "")[0], re.I) \
                and re.search(r"(^|/)@?(name|nickname)$", e.get("path") or ""):
            nama.add(e["original"].strip())
    for t in tokoh or ():
        for x in t[:2]:
            if x and x != "=":
                nama.add(str(x).strip())
    nama = {n for n in nama if n and len(n) <= 40}
    NAMA_KUNCI_PENUH.clear()
    NAMA_KUNCI_PENUH.update(nama)
    try:
        simpan_json(file_nama_kunci(pr), sorted(nama))
    except Exception:
        pass
    return nama


def jenis_istilah(a):
    """'penuh' | 'label' untuk istilah tetap; pilihan di istilah.txt menang, selain itu nama tokoh = penuh."""
    info = ISTILAH_INFO.get(a) or {}
    if info.get("jenis"):
        return info["jenis"]
    if a in NAMA_KUNCI_PENUH:
        return "penuh"
    if not re.search(r"[A-Za-z]", a):
        return "penuh"                    # istilah Jepang/Han tetap (jarang): tetap dikunci penuh seperti dulu
    return "label"


_RE_SEBUT_BUKA = r"[\[【「『\"“'‘<(（《]"
_RE_SEBUT_TUTUP = r"[\]】」』\"”'’>)）》]"


def disebut_sebagai_label(a, teks):
    """'Escape' disebut sebagai nama menu/perintah di dalam kalimat: dalam kurung/kutip ('pilih [Escape]')."""
    r = pola_istilah(a)
    for m in r.finditer(teks):
        kiri, kanan = teks[:m.start()].rstrip(), teks[m.end():].lstrip()
        if kiri and kanan and re.search(_RE_SEBUT_BUKA + "$", kiri) and re.match(_RE_SEBUT_TUTUP, kanan):
            return True
    return False


# tokoh yang namanya kata umum ("Old Man"): "Pervy Old Man" di dalam kalimat adalah ejekan, bukan nama yang harus ditulis persis
_SEBUTAN_UMUM = re.compile(r"(?:^|\s)(?:man|men|woman|women|girl|girls|boy|boys|guy|guys|lady|ladies|kid|kids|child|children|baby|guard|guards"
                           r"|soldier|villager|teacher|student|doctor|nurse|clerk|merchant|master|boss|chief|stranger|customer)$", re.I)


def hanya_dalam_julukan(a, teks):
    """Semua kemunculan a di teks menempel pada kata berhuruf besar di depannya ('Pervy Old Man'); baris nama tidak termasuk."""
    ada = False
    for m in pola_istilah(a).finditer(teks):
        ada = True
        if not re.search(r"\b(?!(?:Hey|Hi|Hello|The|A|An|My|Your|Oh|Mr|Mrs|Ms|Miss|Dear|And|But)\b)[A-Z][a-z]+(?:-[A-Za-z]+)?[^\S\n]+$", teks[:m.start()]):
            return False
    return ada


def istilah_dipaksa(a, t, teks, kind=None):
    """Apakah istilah a wajib ditulis t pada terjemahan teks ini. Istilah biasa (X = Y) dan kunci penuh: selalu.
    Kunci label: di teks sistem/menu selalu; di dialog hanya bila disebut sebagai menu/perintah."""
    if not istilah_cocok(a, teks):
        return False
    if t == a and kind in KIND_KALIMAT and _SEBUTAN_UMUM.search(a) and hanya_dalam_julukan(a, teks):
        return False
    if not istilah_label(a, t) or kind not in KIND_KALIMAT:
        return True
    return disebut_sebagai_label(a, teks)


def istilah_label(a, t):
    """Kunci label: istilah tetap (t == a) menurut jenis_istilah, istilah terjemahan hanya bila kamu memilihnya."""
    if t != a:
        return (ISTILAH_INFO.get(a) or {}).get("jenis") == "label"
    return jenis_istilah(a) == "label"


def padanan_istilah(a):
    return list((ISTILAH_INFO.get(a) or {}).get("padanan") or [])


def baca_istilah(pr):
    """istilah.txt: satu baris 'asli = terjemahan'. Baris berawalan # diabaikan. Istilah panjang diperiksa lebih dulu.
    'X = =' (boleh dengan [penuh]/[label] dan '| padanan/lain') = dibiarkan seperti aslinya; jenis kuncinya dicatat
    di ISTILAH_INFO."""
    hasil = []
    p = file_istilah(pr)
    ISTILAH_INFO.clear()
    try:
        fn = file_nama_kunci(pr)
        if os.path.exists(fn):
            NAMA_KUNCI_PENUH.clear()
            NAMA_KUNCI_PENUH.update(baca_json(fn) or [])
    except Exception:
        pass
    if not os.path.exists(p):
        return hasil
    with open(p, encoding="utf-8-sig") as f:
        for b in f.read().splitlines():
            b = b.strip()
            if not b or b.startswith("#") or "=" not in b:
                continue
            a, t = b.split("=", 1)
            a, t = a.strip(), t.strip()
            tetap = urai_istilah_tetap(t)
            if tetap is not None:
                ISTILAH_INFO[a] = {"jenis": tetap[0], "padanan": tetap[1]}
                t = a                  # 'Alice = =' -> nama dibiarkan persis seperti aslinya
            else:
                t, jenis = pisah_kunci(t)
                if jenis:
                    ISTILAH_INFO[a] = {"jenis": jenis, "padanan": []}
            if a and t:
                hasil.append((a, t))
    hasil.sort(key=lambda x: -len(x[0]))
    return hasil


_RE_ISTILAH = {}


def istilah_cocok(a, teks):
    """Poin 10. Istilah Latin dicocokkan per kata utuh ('Ken' tidak cocok di 'Kenji'); istilah Jepang 1 huruf
    (剣, 炎) dilewati karena muncul di mana-mana."""
    d = _ISTILAH_KECIL.get(a)
    if d is None:
        x = (a or "").strip()
        kecil = x.lower()
        d = _ISTILAH_KECIL[a] = (x if x and not (len(x) == 1 and JP.search(x)) else "", kecil if _huruf_ascii_saja(x) else "")
    if not d[0]:
        return False
    if d[1]:                              # hampir semua istilah tidak ada di kalimat ini: cukup dicari sebagai potongan huruf kecil
        k = teks_kecil(teks)
        if k is not None and d[1] not in k:
            return False
    return pola_istilah(d[0]).search(teks) is not None


_ISTILAH_KECIL = {}                       # istilah -> (rapi atau "" bila dilewati, huruf kecilnya atau "" bila tak bisa disaring)


def _huruf_ascii_saja(x):
    """Huruf besar/kecilnya hanya A-Z (Jepang, Korea, angka tidak punya huruf besar): pembandingan huruf kecil sama dengan re.I."""
    y = re.sub(r"[ -~]", "", x)
    return y.lower() == y.upper()


_INDEKS_ISTILAH = {}                      # id daftar -> (salinan daftar, {2 huruf pertama: [nomor]}, [nomor yang selalu diperiksa])


def istilah_mungkin(daftar, teks):
    """Bagian daftar [(asli, terjemahan)] yang aslinya mungkin ada di teks, urutannya tetap. Cek mutu ribuan baris dengan ratusan
    istilah (nama item/skill) dulu mencari setiap istilah di setiap baris."""
    if not daftar or len(daftar) < 12:
        return daftar or ()
    k = teks_kecil(teks)
    if k is None:
        return daftar
    ix = _INDEKS_ISTILAH.get(id(daftar))
    if ix is None or ix[0] != daftar:
        dua, selalu = {}, []
        for i, (a, _t) in enumerate(daftar):
            x = (a or "").strip()
            if len(x) < 2 or not _huruf_ascii_saja(x):
                selalu.append(i)
            else:
                dua.setdefault(x.lower()[:2], []).append((i, x.lower()))
        if len(_INDEKS_ISTILAH) > 6:
            _INDEKS_ISTILAH.clear()
        ix = _INDEKS_ISTILAH[id(daftar)] = (list(daftar), dua, selalu)
    dua, kena = ix[1], list(ix[2])
    for h in {k[i:i + 2] for i in range(len(k) - 1)}:
        for i, x in dua.get(h, ()):
            if x in k:
                kena.append(i)
    kena.sort()
    return [daftar[i] for i in kena]


def pola_istilah(a, kurung=False):
    """Regex satu istilah. Istilah Latin berhuruf besar di depan (nama, item, skill: 'Escape', 'Attack') hanya cocok
    bila ditulis berhuruf besar juga ('Escape'/'ESCAPE'), bukan kata biasa di tengah kalimat ('wanted to escape'):
    dulu dicocokkan tanpa memedulikan huruf besar, jadi kata biasa ikut dipaksa 'tetap seperti aslinya' atau diganti
    terjemahan istilah. kurung=True: '{'/'}' juga dianggap batas (token mesin)."""
    k = (a, kurung)
    r = _RE_ISTILAH.get(k)
    if r is None:
        if re.search(r"[A-Za-z0-9]", a):
            kiri, kanan = ("(?<![A-Za-z0-9{])", "(?![A-Za-z0-9}])") if kurung else ("(?<![A-Za-z0-9])", "(?![A-Za-z0-9])")
            if re.match(r"[A-Z]", a) and not a.isupper():
                inti = "(?:" + re.escape(a[0]) + "(?i:" + re.escape(a[1:]) + ")|" + re.escape(a.upper()) + ")"
                r = re.compile(kiri + inti + kanan)
            else:
                r = re.compile(kiri + re.escape(a) + kanan, re.I)
        else:
            r = re.compile(re.escape(a), re.I)
        _RE_ISTILAH[k] = r
    return r


_AC_CACHE = {}


def _calon_istilah(teks, daftar):
    """Daftar istilah panjang: saring dulu dengan Aho-Corasick (inti Rust, satu lintasan) lalu cek aturan kata utuh.
    Hasil identik dengan memeriksa satu per satu; hanya lebih cepat untuk ratusan istilah."""
    inti = inti_rust() if len(daftar) >= 60 else None
    if not inti or not inti.ada("ac_cari"):
        return daftar
    kunci = tuple(a for a, _ in daftar)
    cocok = _AC_CACHE.get(kunci)
    if cocok is None:
        try:
            cocok = inti.pencocok([(a or "").strip().lower() for a in kunci])
        except Exception:
            return daftar
        if len(_AC_CACHE) > 8:
            _AC_CACHE.clear()
        _AC_CACHE[kunci] = cocok
    try:
        return [daftar[i] for i in sorted(cocok(teks.lower()))]
    except Exception:
        return daftar


def istilah_relevan(teks, daftar, maks=40):
    """Hanya istilah yang MUNCUL di teks batch ini yang dikirim ke AI (hemat token)."""
    out = []
    for a, t in _calon_istilah(teks, daftar):
        if istilah_cocok(a, teks):
            out.append((a, t))
            if len(out) >= maks:
                break
    return out


def _terlihat(s, pola):
    return re.sub(r"\s+", "", pola.sub("", s))


def adalah_nama_db(e):
    return e.get("kind") == "database" and re.search(r"/(@name|name)$", e.get("path", "")) is not None


_RE_ROMAJI = re.compile(r"(?:(?:[kgsztdnhbpmrfjw]|sh|ch|ts|ky|gy|ny|hy|by|py|my|ry|j|y)?[aiueo]|n(?![aiueoy])|"
                        r"[kstp](?=[kstpc]))+")
_RE_KHAS_JP = re.compile(r"ou|uu|ii|sh|ch|ts|ky|ry|ny|kk|tt|pp|ss|zu|ji|(?:ke|ki|ko|chi|shi|tsu|ji)$")


def romaji_saja(asli, tl, aktor=False):
    """True bila nama benda/tempat berhuruf kanji 'diterjemahkan' hanya dengan dibaca Romaji (提灯 -> Chouchin,
    光苔 -> Hikarigoke). Nama tokoh (aktor) memang Romaji, jadi tidak dihitung."""
    if aktor or not re.search(r"[\u4e00-\u9fff]", asli or ""):
        return False
    w = (tl or "").strip().lower()
    return (re.fullmatch(r"[a-z\-]{4,20}", w) is not None and _RE_ROMAJI.fullmatch(w.replace("-", "")) is not None
            and _RE_KHAS_JP.search(w) is not None)


def istilah_dari_db(pr, entries):
    """Nama item/skill/dll yang sudah diterjemahkan -> istilah wajib otomatis (dialog memakai nama yang sama)."""
    pasang, nama_aktor = {}, {}
    for e in entries:
        if not adalah_nama_db(e):
            continue
        nama_aktor[e["original"].strip()] = bool(re.search(r"(?i)actors?|enem|tokoh|chara", e.get("file", "") + e.get("path", "")))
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
    # tebakan yang jelas keliru tidak dikunci (dulu model lemah mengunci ゲンじい = Genji, 提灯 = Chouchin di semua dialog):
    # sebutan yang dilebur ke nama, atau benda/tempat berhuruf kanji yang hanya dibaca Romaji
    baru = [f"{o} = {t}" for o, ts in pasang.items() if len(ts) == 1 and o not in ada
            for t in ts if ejaan_nama_wajar(o, t) and not romaji_saja(o, t, nama_aktor.get(o, False))]
    if baru:
        with open(f, "a", encoding="utf-8") as fh:
            if not ada and not os.path.exists(f):
                pass
            fh.write("\n# otomatis dari nama database (boleh diedit/dihapus)\n" + "\n".join(baru) + "\n")
    return len(baru)


KIND_ULANG = ("dialog", "pilihan", "database", "sistem", "ui", "tabel")


def perlu_ulang(e, pola):
    """Teks yang kalau masih sama dengan aslinya berarti BELUM diterjemahkan (kalimat, bukan nama/kode)."""
    if e.get("kind") not in KIND_ULANG or e.get("lain") or e.get("kamus") == "setara" or e.get("ui_kembali") \
            or e.get("tanda") == "kunci":
        return False
    vo = pola.sub("", e["original"])
    o_ks = re.sub(r"^\s*(?:\[[\"'“”‘’「」『』]\]\s*)+", "", e["original"])     # tag kutip ["] di depan dialog bukan perintah
    if e.get("file", "").lower().endswith(".ks") and re.match(r"^\s*(?:\[|@)", o_ks) and not re.search(r"[A-Za-z]{2,}\s+[A-Za-z]{2,}", vo):
        # [nm t="..."]「…」: tag pembicara di depan dialog, bukan perintah. Dulu seluruh baris dianggap perintah, jadi
        # dialog KiriKiri yang ditolak AI tidak pernah diisi mesin dan tetap bahasa asli
        sisa = re.sub(r"\[[^\]]*\]|^\s*@.*$", "", vo, flags=re.M)
        if not (JP.search(sisa) or AKSARA_LAIN.search(sisa)):
            return False
    if JP.search(vo) or AKSARA_LAIN.search(vo):
        return True              # Jepang/Han, Hangul, Kiril, Thai, dsb.: kalau sama dengan asli berarti belum diterjemahkan
    if re.search(r"%\d", e["original"]) and re.search(r"[A-Za-z]{3,}", re.sub(r"%\d", " ", vo)):
        return True              # pesan berpola ("Obtained %1!", "%1 wins!"): kalimat walau hanya satu kata
    return len(re.findall(r"[A-Za-z]{2,}", vo)) >= 2 and len(re.findall(r"[A-Za-z]", vo)) >= 8


MESIN_SJIS = {"RM2K", "NSCRIPTER", "BGI", "WILLPLUS", "CATSYSTEM2", "YURIS", "FVP", "CIRCUS", "SILKY", "QLIE", "MAJIRO",
              "SOFTPAL", "AGE", "ESCUDE", "ITUFURU", "ENTIS", "NEXAS", "HEXENHAUS", "WOLF"}
RE_KODE_RUSAK = re.compile(r"\\\s+[A-Za-z]{1,2}\s*\[|[\\￥¥]\s*[A-Za-z]{1,2}\s+\[|(?<![\\A-Za-z])[CINVPG]\[\d+\]|[￥¥][A-Za-z]{1,2}\[|＼[A-Za-z]{1,2}\[")
# tag satu huruf hanya bila bentuknya memang tag (<i>, {a=..}): "<<I would love..>>" dan "[I think so]" itu kalimat
def _tag_gaya(pendek, panjang):
    return rf"\s*((?:{pendek})(?=\s*/?\s*[>}}\]]|\s*[=#]|\s+[\w-]+\s*=)|(?:{panjang})\b)"


_PASANG_TAG = (re.compile("(?i)" + tag_sudut(_tag_gaya("b|i|u|s|em|strong", "color|size|font|ruby") + "[^<>]*")),
               re.compile(r"(?i)<\s*/\s*(b|i|u|s|color|size|font|ruby|em|strong)\s*>"),
               re.compile(r"(?i)\{" + _tag_gaya("b|i|u|s|a|k", "color|size|font|alpha") + r"[^}]*\}"),
               re.compile(r"(?i)\{\s*/\s*(b|i|u|s|color|size|font|a|alpha|k)\s*\}"),
               re.compile(r"(?i)\[" + _tag_gaya("b|i|u|s", "color|size|font|ruby") + r"[^\]]*\]"),
               re.compile(r"(?i)\[\s*/\s*(b|i|u|s|color|size|font|ruby)\s*\]"))


def _imbang_tag(x):
    """Selisih tag buka/tutup per jenis (<b></b>, {i}{/i}, [color][/color])."""
    hasil = Counter()
    if "<" not in x and "{" not in x and "[" not in x:
        return {}
    for i in range(0, len(_PASANG_TAG), 2):
        for m in _PASANG_TAG[i].finditer(x):
            hasil[(i, m.group(m.lastindex).lower())] += 1
        for m in _PASANG_TAG[i + 1].finditer(x):
            hasil[(i, m.group(1).lower())] -= 1
    return {k: v for k, v in hasil.items() if v}


def cek_ketat(o, t, sjis=False):
    """Pemeriksa ketat (peringatan): kode RPG Maker yang rusak (spasi setelah \\, \\ hilang, yen/backslash lebar),
    tag buka/tutup yang tidak seimbang padahal di asli seimbang, dan huruf yang hilang di engine Shift-JIS."""
    f = []
    if len(RE_KODE_RUSAK.findall(t)) > len(RE_KODE_RUSAK.findall(o)):
        f.append("kode_rusak")
    if _imbang_tag(t) != _imbang_tag(o):
        f.append("tag_timpang")
    if sjis:
        try:
            if teks_sjis_aman(t).count("?") > t.count("?") or teks_sjis_aman(t).encode("cp932", "replace").count(b"?") > t.count("?"):
                f.append("sjis")
        except (UnicodeError, ValueError):
            pass
    return f


MUTU_TETAP = ("kode", "kode_rusak", "tag_timpang")      # bisa merusak game: tetap dilaporkan walau ditandai 'Sudah oke'


def cek_mutu(e, istilah, pola, sjis=False):
    """Peringatan mutu satu baris. Baris bertanda 'Sudah oke' (kamu periksa sendiri) hanya melaporkan kode yang rusak."""
    f = _cek_mutu_isi(e, istilah, pola, sjis)
    return [k for k in f if k in MUTU_TETAP] if f and e.get("tanda") == "ok" else f


def _cek_mutu_isi(e, istilah, pola, sjis=False):
    """Daftar peringatan mutu (tidak memblokir Inject). Kode: jepang, pendek, panjang, terpotong, sisa_ai, kode_rusak,
    tag_timpang, sjis (huruf hilang di engine Shift-JIS), istilah:<asli>."""
    o, t = e["original"], e["translation"]
    if o.strip() and t.strip() and t.strip() == o.strip() and perlu_ulang(e, pola):
        return ["sama"]
    if not o.strip() or not t.strip() or t == o or not HURUF.search(o):
        return []
    f = []
    vo, vt = _terlihat(o, pola), _terlihat(t, pola)
    if JP.search(vt) and not jp_asing_utuh(vo, vt):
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
    io, it = _inti_teks(o), None
    if (("<" in t and re.search(r"(?i)<\s*/?\s*br\s*/?\s*>", t) and not re.search(r"(?i)<\s*/?\s*br\s*/?\s*>", o))
            or ("|" in t and re.search(r"^\s*\d+\s*\|", t, re.M))
            or ("|" in t and "|" not in o)                     # salinan format baris AI: 'nama | asli | terjemahan'
            or (len(io) >= 12 and not JP.search(o) and io in (it := _inti_teks(t))
                and len(it) > len(io) * 1.3)      # teks asli ikut tersalin di terjemahan
            or re.match(r"(?i)\s*(berikut|terjemahan\s*:|translation\s*:|here is)", t)
            or ("{" in t and re.search(r"\{\d+\}", t) and not re.search(r"\{\d+\}", o))):
        f.append("sisa_ai")
    if penolakan_ai(t, o) and e.get("sumber") not in ("manual", "mesin"):
        f.append("tolak")                                      # AI menolak & menulis alasannya sebagai terjemahan
    f += cek_ketat(o, t, sjis or bool(e.get("maks_byte")))
    if e.get("sumber") != "manual" and "tag_timpang" not in f and pola.search(o) and nilai_letak(o, t, pola):
        f.append("letak_kode")
    so, st = pola.sub(" ", o), pola.sub(" ", t)                 # _terlihat membuang spasi: deteksi bahasa perlu spasi
    if tujuan_en():
        if terlihat_indonesia(st) and not terlihat_indonesia(so):
            f.append("inggris")
    elif terlihat_inggris(st) and not (terlihat_inggris(so) and not JP.search(so) and perlu_ulang(e, pola) is False):
        f.append("inggris")
    if pesan_tempur_mv(e) == "tempel" and re.match(r"\s*[A-ZÀ-Ý]", t):
        f.append("pesan_tempel")
    if e.get("sumber") == "mesin" and e.get("kind") in KIND_KALIMAT and any(
            tr == a and istilah_cocok(a, o) and not istilah_dipaksa(a, tr, o, e.get("kind")) and not padanan_istilah(a)
            for a, tr in istilah_mungkin(istilah, o)):
        f.append("istilah_label")
    n = 0
    for a, tr in istilah_mungkin(istilah, o):
        if tr.strip() and istilah_dipaksa(a, tr, o, e.get("kind")) and not istilah_cocok(tr, t) \
                and tr.strip().lower() not in t.lower():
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


def ringkas_mutu(entries, istilah, pola, sjis=False):
    tandai_lain(entries, pola)
    hasil = {}
    for i, e in enumerate(entries):
        k = cek_mutu(e, istilah, pola, sjis)
        if k:
            hasil[i] = k
    for i in baris_bergeser(entries):
        hasil.setdefault(i, []).append("geser")
    return hasil


def istilah_kosong(pr):
    """Istilah di istilah.txt yang terjemahannya belum diisi (baris 'asli =' kosong)."""
    p = file_istilah(pr)
    if not os.path.exists(p):
        return []
    out = []
    with open(p, encoding="utf-8-sig") as f:
        for b in f.read().splitlines():
            if "=" in b and not b.strip().startswith("#"):
                a, t = b.split("=", 1)
                if a.strip() and not t.strip():
                    out.append(a.strip())
    return out


def _file_istilah_dicoba(pr):
    return os.path.join(pr.kerja, "istilah_dicoba.json")


def istilah_belum_dicoba(pr):
    """Istilah kosong yang belum pernah dijawab AI. Yang sudah dijawab tetapi tetap kosong (AI menyalin aslinya, kode
    rusak) tidak dikirim lagi setiap kali Lanjutkan; tombol di Istilah wajib tetap mencobanya."""
    try:
        dicoba = set(baca_json(_file_istilah_dicoba(pr))) if os.path.exists(_file_istilah_dicoba(pr)) else set()
    except Exception:
        dicoba = set()
    return [x for x in istilah_kosong(pr) if x not in dicoba]


def terjemahkan_istilah_kosong(pr, pola, cerita=""):
    """Isi istilah yang masih kosong dengan AI, memakai ringkasan cerita & tokoh sebagai konteks (siapa tokoh perempuan,
    apa sebuah item), lalu tulis ke istilah.txt (baris lain tidak diubah). -> jumlah yang terisi."""
    kosong = istilah_kosong(pr)
    if not kosong:
        return 0
    isi, dijawab = {}, []
    for mulai in range(0, len(kosong), 80):
        bagian = kosong[mulai:mulai + 80]
        ids = {n + 1: o for n, o in enumerate(bagian)}
        prompt = ((("RINGKASAN CERITA & TOKOH (konteks):\n" + cerita[:1500] + "\n\n") if cerita else "")
                  + f"Terjemahkan nama/istilah game berikut ke {nama_tujuan()} singkat. Nama orang ditulis Latin/Romaji, "
                  "jangan diartikan; nama yang memang dibiarkan persis seperti aslinya ditulis '='. Kata biasa, nama "
                  "item, skill, status, dan menu (mis. Attack, Defense, Poison) DITERJEMAHKAN, jangan disalin. "
                  "Balas HANYA 'ID|terjemahan', satu baris per ID.\n\n"
                  + "\n".join(f"{n}|{o}" for n, o in ids.items()))
        siapkan_kolam()
        teks, _label, st = panggil_ai(prompt, suhu=0.2)
        if st != "OK":
            print("[Info] AI tidak tersedia; istilah yang belum terisi dibiarkan kosong untuk kamu isi.")
            break
        for n, tl in parse_balasan(teks, set(ids)).items():
            tl = tl.strip()
            if tl == "=" or (tl and tl != ids[n].strip() and tag_sama(ids[n], tl, pola)):
                isi[ids[n]] = tl
        dijawab += bagian
    gagal = [x for x in dijawab if x not in isi]
    if gagal:
        try:
            lama = baca_json(_file_istilah_dicoba(pr)) if os.path.exists(_file_istilah_dicoba(pr)) else []
            simpan_json(_file_istilah_dicoba(pr), sorted(set(lama) | set(gagal)))
        except Exception:
            catat_galat_diam()
    if not isi:
        return 0
    p = file_istilah(pr)
    with open(p, encoding="utf-8-sig") as f:
        baris = f.read().splitlines()
    for k, b in enumerate(baris):
        if "=" in b and not b.strip().startswith("#"):
            a, t = b.split("=", 1)
            if a.strip() in isi and not t.strip():
                baris[k] = f"{a.strip()} = {isi[a.strip()]}"
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(baris) + "\n")
    return len(isi)


def siapkan_istilah_ringkasan(pr):
    """Alur otomatis (Jalankan semua): sebelum menerjemahkan,
    1) daftar istilah diambil (teks asli saja), 2) ringkasan cerita & tokoh dibuat dengan daftar itu sebagai bahan,
    3) istilah diterjemahkan dengan ringkasan sebagai konteks lalu dikunci (atau dibiarkan seperti aslinya).
    Langkah yang sudah ada dilewati: ringkasan yang sudah dibuat tidak diulang, istilah yang sudah terisi tidak diubah.
    Bila ringkasan sudah ada dan semua istilah sudah terisi, langsung ke terjemahan. -> ringkasan teks per langkah."""
    data = muat_entries(pr)
    if not data:
        return []
    es, pola = data["entries"], pola_engine(pr)
    bahasa = bahasa_efektif(es)
    if bahasa == bahasa_tujuan():
        return []                                      # bahasa asal = tujuan (cukup dipoles): tidak ada istilah/ringkasan
    try:
        bersihkan_ringkasan_tolak(pr)
    except Exception:
        catat_galat_diam()
    ada_ring = os.path.exists(file_ringkas(pr))
    if ada_ring and os.path.exists(file_istilah(pr)) and baca_istilah(pr) and not istilah_belum_dicoba(pr):
        n_k = len(istilah_kosong(pr))
        print("Ringkasan cerita & istilah wajib sudah lengkap: langsung menerjemahkan." if not n_k else
              f"Ringkasan & istilah sudah dibuat: langsung menerjemahkan ({n_k} istilah tidak terisi AI; isi sendiri di Istilah wajib).")
        return ["ringkasan & istilah sudah lengkap, dilewati"]
    hasil = []
    n_usul, _ = usulkan_istilah(pr, es, pola, pakai_ai=False)
    if n_usul:
        print(f"Istilah: {n_usul} nama/item/skill dicatat (teks asli; diterjemahkan setelah ringkasan).")
        hasil.append(f"{n_usul} istilah baru dicatat")
    if not ada_ring and SET.get("analisis_awal", "tanya") != "mati":
        siapkan_kolam()
        bahan = [a for a, _t in baca_istilah(pr)] + istilah_kosong(pr)
        if analisis_awal(pr, es, bahasa, "otomatis", istilah_bahan=bahan):
            hasil.append("ringkasan cerita & tokoh dibuat")
    elif ada_ring:
        hasil.append("ringkasan sudah ada, dipakai")
    if istilah_belum_dicoba(pr):
        siapkan_kolam()
        cerita, _tokoh = baca_ringkasan(pr)
        n = terjemahkan_istilah_kosong(pr, pola, "" if (cerita or "").strip() == "CERITA: -" else cerita)
        sisa = len(istilah_kosong(pr))
        print(f"Istilah: {n} diterjemahkan dengan konteks ringkasan dan dikunci"
              + (f"; {sisa} belum terisi (isi sendiri di Istilah wajib)." if sisa else "."))
        if n:
            hasil.append(f"{n} istilah diterjemahkan & dikunci")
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
        # bukan istilah: pesan/kalimat (berkode %1, \\V[1], berakhiran tanda seru/titik/tanya) atau teks berbahasa lain
        # (mis. sisa pesan Jepang 'は%1を唱えた！' di game Inggris). Dulu ikut diusulkan lalu dikunci seluruh barisnya.
        if re.search(r"%\d|\\[A-Za-z]+\[|[!！?？。]\s*$|\.\s*$", o) or bukan_bahasa_sumber(pola.sub(" ", o)):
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
                      "jangan diartikan; nama yang memang dibiarkan persis seperti aslinya ditulis '='. Kata biasa, nama "
                      "item, skill, status, dan menu (mis. Attack, Defense, Poison) DITERJEMAHKAN, jangan disalin. "
                      "Balas HANYA 'ID|terjemahan', satu baris per ID.\n\n"
                      + "\n".join(f"{n}|{o}" for n, o in ids.items()))
            siapkan_kolam()
            teks, _label, st = panggil_ai(prompt, suhu=0.2)
            if st != "OK":
                print("[Info] AI tidak tersedia; sisanya dibiarkan kosong untuk kamu isi.")
                break
            for n, tl in parse_balasan(teks, set(ids)).items():
                tl = tl.strip()
                if tl == "=":
                    kandidat[ids[n]] = "="               # AI sengaja membiarkan nama ini
                    isi_ai += 1
                elif tl and tl != ids[n].strip() and tag_sama(ids[n], tl, pola):
                    kandidat[ids[n]] = tl
                    isi_ai += 1
                # salinan persis teks asli (model cadangan yang hanya menyalin) tidak dianggap 'tetap seperti aslinya':
                # dibiarkan kosong agar kata biasa tidak ikut terkunci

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
        for k in (hasil[i][1] if hasil is not None else cek_mutu(e, istilah, pola, pr.engine in MESIN_SJIS)):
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
        n = bersihkan_gema(es, pola, nama_tokoh(pr, es))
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
        hasil = ringkas_mutu(es, ist, pola, pr.engine in MESIN_SJIS)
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


