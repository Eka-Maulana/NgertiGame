# Bagian dari penerjemah.py (percepat). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# JALAN PINTAS untuk pemeriksa yang dijalankan di tiap baris (terakhir dimuat, membungkus fungsi yang sudah ada).
# Aturannya tetap di fungsi asalnya: di sini hanya jawaban "tidak" yang sudah pasti dari pemeriksaan murah, atau jawaban
# yang sama untuk teks yang sama. tests/tes_percepat.py membandingkan hasilnya dengan fungsi asal.
# ==========================================================
_ASAL_CEPAT = {n: globals()[n] for n in ("bahasa_asing_latin", "bukan_aksara_tujuan", "deteksi_bahasa_teks", "cek_selaras_batch",
                                         "terlihat_inggris", "terlihat_indonesia", "_terjemah", "penolakan_ai")}
_RE_KATA_UTUH = re.compile(r"[^\W\d_]+")
_RE_ADA_KODE_UMUM = re.compile(r"[\[\\<>{]")
_RE_KATA_ASCII = re.compile(r"[a-z']+")


def _terjemah(pr, paksa, alasan, lama):
    try:
        return _ASAL_CEPAT["_terjemah"](pr, paksa, alasan, lama)
    finally:
        gc.collect()                       # fungsi-fungsi di dalamnya saling memegang: tanpa ini seluruh teks game menunggu di memori


def bahasa_asing_latin(tl, asli=""):
    # syaratnya memuat sedikitnya satu kata fungsi Spanyol dkk.; terjemahan Indonesia biasa tidak memuatnya
    if not tl or _KATA_FUNGSI_ES.isdisjoint(_RE_KATA_UTUH.findall(tl.lower())):
        return False
    return _ASAL_CEPAT["bahasa_asing_latin"](tl, asli)


def bukan_aksara_tujuan(tl, asli=""):
    if not tl or tl.isascii() or not (_RE_INTI_CJK.search(tl) or AKSARA_LAIN.search(tl)):
        return False
    return _ASAL_CEPAT["bukan_aksara_tujuan"](tl, asli)


_BUKAN_TOLAK, _BUKAN_TOLAK_MAKS = set(), 120000


def penolakan_ai(tl, asli):
    # pasangan yang sama dinilai lagi oleh cek mutu, QC, laporan, dan Inject; yang diingat hanya sidik pasangan yang lolos
    k = hash((tl, asli))
    if k in _BUKAN_TOLAK:
        return False
    if _ASAL_CEPAT["penolakan_ai"](tl, asli):
        return True
    if len(_BUKAN_TOLAK) >= _BUKAN_TOLAK_MAKS:
        _BUKAN_TOLAK.clear()
    _BUKAN_TOLAK.add(k)
    return False


def deteksi_bahasa_teks(teks):
    if teks.isascii() and not _RE_ADA_KODE_UMUM.search(teks):      # tanpa aksara lain dan tanpa kode: tinggal menghitung kata umum
        kata = _RE_KATA_ASCII.findall(teks.lower())
        en, es = sum(map(_EN.__contains__, kata)), sum(map(_ES.__contains__, kata))
        return ("Spanyol" if es >= 2 else "?") if es > en else "Inggris" if en > es else "?"
    return _ASAL_CEPAT["deteksi_bahasa_teks"](teks)


def _bagian_kata(teks, umum, kurang, asal):
    if _RE_ADA_KODE_UMUM.search(teks):
        return asal(teks)
    kata = _RE_KATA_ASCII.findall(teks.lower())
    return len(kata) >= kurang[0] and sum(map(umum.__contains__, kata)) / len(kata) >= kurang[1]


def terlihat_inggris(teks):
    return _bagian_kata(teks, _EN, (5, 0.35), _ASAL_CEPAT["terlihat_inggris"])


def terlihat_indonesia(teks):
    return _bagian_kata(teks, _ID, (4, 0.30), _ASAL_CEPAT["terlihat_indonesia"])


def cek_selaras_batch(pasangan, istilah=(), kinds=None):
    if istilah:                            # istilah yang tidak ada di satu pun kalimat batch ini tidak perlu ditanyakan per baris
        istilah = istilah_mungkin(istilah, "\n".join(o for o, _t in pasangan.values()))
    return _ASAL_CEPAT["cek_selaras_batch"](pasangan, istilah, kinds)
