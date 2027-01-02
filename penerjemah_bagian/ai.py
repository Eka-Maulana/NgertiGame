# Bagian dari penerjemah.py (ai). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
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
_OR_SUKA = ("deepseek-chat", "deepseek-v3", "deepseek", "qwen3-235b", "kimi-k2", "glm-5", "glm-4", "gpt-oss-120b",
            "qwen3.8", "gemma-4-31b", "nemotron-3-ultra", "nemotron-3-super", "inkling", "llama-4-maverick", "llama-3.3-70b", "gemma-4", "gemma-3-27b", "mistral-small", "qwen3", "gpt-oss",
            "nemotron", "gemma", "llama", "qwen", "mistral")
_OR_HINDARI = ("vision", "-vl", "coder", "math", "embed", "guard", "audio", "image", "tts", "ocr", "r1-distill",
               "toolcall", "tool-call", "function", "reasoning", "router", "auto", "safety")
# Groq: aturan yang sama dengan OpenRouter (kualitas dulu) untuk model yang ditemukan otomatis di luar daftar pengaturan.
# Urutan kesukaan untuk terjemahan JP/EN -> ID; model yang tidak dikenal diurutkan menurut konteks.
_GROQ_SUKA = ("kimi-k2", "gpt-oss-120b", "qwen3.8", "llama-3.3-70b", "minimax-m2", "muse-spark", "qwen3-32b", "llama-4-maverick", "deepseek", "qwen3",
              "gpt-oss-20b", "llama-4-scout", "gpt-oss", "llama", "qwen", "gemma", "mistral")
# compound = sistem agen dengan pencarian web & alat (teks game bisa ikut dicari keluar), allam/saba = khusus bahasa Arab,
# safeguard/prompt-guard = pengklasifikasi, playai/distil = suara
_GROQ_HINDARI = ("compound", "allam", "saba", "safeguard", "prompt-guard", "playai", "distil")
# Penyedia lain (kompatibel OpenAI: Z.ai, Cloudflare Workers AI, Cerebras, Mistral, NVIDIA, dst.): model yang diisi
# pengguna diurutkan menurut kualitas terjemahan JP/EN -> ID seperti Groq/OpenRouter. Urutan isian pengguna dipakai
# sebagai penentu bila setara. Model khusus (penglihatan, kode, embedding, dsb.) tetap dipakai tapi paling belakang.
_LAIN_SUKA = ("deepseek-v3", "deepseek-chat", "kimi-k2", "qwen3-235b", "glm-5", "glm-4.7", "glm-4.6", "glm-4.5", "gpt-oss-120b",
              "qwen3.8", "llama-4-maverick", "llama-3.3-70b", "mistral-large", "mistral-medium", "sea-lion", "gemma-3-27b",
              "gemma-4", "mistral-small", "qwen3", "glm", "deepseek", "gpt-oss", "gemma", "llama", "qwen", "mistral")
_LAIN_KHUSUS = re.compile(r"vision|-vl\b|ocr|embed|coder|guard|tts|audio|whisper|rerank|image|\d(?:\.\d+)?v(?:-|$)", re.I)


def urut_model_lain(models):
    """Model penyedia lain: kualitas dulu, model khusus paling belakang, urutan isian pengguna bila setara."""
    asal = {}
    for i, m in enumerate(models):
        asal.setdefault(m, i)

    def skor(m):
        low = m.lower()
        i = next((k for k, s_ in enumerate(_LAIN_SUKA) if s_ in low), len(_LAIN_SUKA))
        return (bool(_LAIN_KHUSUS.search(low.rsplit("/", 1)[-1])), i, asal[m])
    return sorted(dict.fromkeys(models), key=skor)


def _host(base):
    m = re.match(r"^[a-z]+://([^/:]+)", (base or "").strip().lower())
    return m.group(1) if m else ""


def rapikan_penyedia_lain(base, models):
    """Betulkan alamat & nama model yang sering salah isi. -> (base, [model])
    Cloudflare Workers AI: alamat kompatibel OpenAI adalah .../accounts/<id>/ai/v1 dan nama model berawalan @cf/."""
    base = (base or "").strip().rstrip("/")
    models = [str(m).strip() for m in models or [] if str(m).strip()]
    if _host(base) == "api.cloudflare.com":
        m = re.match(r"^(https?://api\.cloudflare\.com/client/v4/accounts/[^/]+)(?:/.*)?$", base, re.I)
        if m:
            base = m.group(1) + "/ai/v1"
        models = [x if x.startswith("@") else "@cf/" + x for x in models]
    return base, models


def _zai(base):
    return _host(base) in ("api.z.ai", "open.bigmodel.cn")


KONTEKS_MIN = 16000                 # model berkonteks lebih kecil tidak muat prompt + batch + konteks cerita
MAKS_MODEL_OTOMATIS = 12


def _ukuran_cukup(nama):
    """Ukuran model dari namanya ("8b", "1.7b", "70b"). Tanpa angka ukuran dianggap cukup."""
    ukuran = [float(x) for x in re.findall(r"(?<![a-z0-9.])(\d+(?:\.\d+)?)b(?![a-z])", nama.lower())]
    return not ukuran or max(ukuran) >= 12          # "1.7b", "3b", "8b" terlalu kecil untuk terjemahan bermutu


def _or_layak(mid):
    """Model OpenRouter yang masuk akal untuk menerjemahkan: bukan alias (~...), bukan model khusus, bukan model mini."""
    low = mid.lower()
    if low.startswith("~") or "/" not in low or any(h in low for h in _OR_HINDARI):
        return False
    return _ukuran_cukup(low.split("/", 1)[1])


def _groq_layak(mid):
    """Model Groq yang masuk akal untuk menerjemahkan: aturan OpenRouter ditambah sistem agen & model khusus Groq."""
    low = mid.lower()
    if not low or low.startswith("~") or any(h in low for h in _OR_HINDARI + _GROQ_HINDARI + BERBAYAR):
        return False
    return _ukuran_cukup(low.rsplit("/", 1)[-1])


def _urut_suka(mids, suka, konteks):
    """Urutkan menurut daftar kesukaan (kualitas), lalu konteks terbesar."""
    def skor(mid):
        low = mid.lower()
        i = next((k for k, s_ in enumerate(suka) if s_ in low), len(suka))
        return (i, -konteks.get(mid, 0))
    return sorted(mids, key=skor)


def bersihkan_key(k):
    """API key hanya berisi huruf ASCII terlihat. Buang spasi & karakter tak terlihat yang ikut tersalin
    (U+200E/U+200F penanda arah, U+200B spasi lebar nol, U+FEFF, dsb.) agar header HTTP tidak gagal."""
    return "".join(c for c in str(k or "") if 33 <= ord(c) < 127)
BERBAYAR = ("argon", "carbon", "neon", "pro-preview", "image", "veo", "lyria", "tts", "audio", "live",
            "omni", "embedding", "robotics", "decision", "whisper", "guard", "orpheus", "vision", "aqa")
POLA_TOLAK = ("i cannot fulfill", "i can't fulfill", "i cannot translate", "i can't translate", "i am unable to",
              "i'm unable to", "i apologize, but i cannot", "i'm sorry, but i can't", "as an ai",
              "sexually explicit", "violates my safety", "maaf, saya tidak dapat", "saya tidak bisa menerjemahkan",
              "i can't help with", "i cannot help with", "i can’t help with", "against my guidelines",
              "batasan keamanan", "pedoman keamanan", "kebijakan keamanan", "kebijakan konten",
              "tidak dapat memenuhi permintaan", "tidak dapat membantu dengan", "saya tidak dapat membantu",
              "saya tidak bisa membantu", "tidak dapat memproses permintaan", "saya tidak dapat membuat")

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


def _ambil_daftar(url, **kw):
    """GET ringan (daftar model). Koneksi simpanan yang sudah ditutup server/jaringan ("Remote end closed connection") diganti
    koneksi baru lalu diulang sekali. Batas waktu habis tidak diulang, supaya mulai terjemahan tidak tertahan lama."""
    try:
        return _http.get(url, **kw)
    except Exception as e:
        n = e.__class__.__name__.lower()
        if "connection" not in n and "protocol" not in n and "chunked" not in n:
            raise
        tutup = getattr(_http, "close", None)
        if tutup:
            tutup()                            # buang semua koneksi menganggur; permintaan lain yang sedang jalan tidak terganggu
        time.sleep(1)
        return _http.get(url, **kw)


def sebab_koneksi(e):
    """Penyebab gagal terhubung dalam kalimat yang mudah dimengerti."""
    n, t = e.__class__.__name__.lower(), str(e).lower()
    if "timeout" in n or "timed out" in t:
        return "tidak menjawab"
    if "ssl" in n or "certificate" in t:
        return "sambungan aman ditolak; periksa tanggal HP atau VPN"
    if re.search(r"name resolution|resolve|getaddrinfo|no address|unreachable", t):
        return "internet tidak tersambung"
    return "koneksi terputus" if "connection" in n or "protocol" in n else "balasannya tidak terbaca"


def sebab_putus(e):
    """Kenapa permintaan ke server AI gagal sebelum ada jawaban, singkat, untuk pesan di layar proses."""
    n, t = e.__class__.__name__, str(e).lower()
    if re.search(r"name resolution|resolve|getaddrinfo|no address", t):
        k = "alamat server tidak ditemukan"
    elif "unreachable" in t:
        k = "jaringan tidak terjangkau"
    elif "ssl" in n.lower() or "certificate" in t:
        k = "sambungan aman ditolak"
    elif re.search(r"reset|aborted|closed|disconnected|broken pipe|eof|chunked|incomplete", n.lower() + " " + t):
        k = "server menutup sambungan"
    elif "timeout" in n.lower() or "timed out" in t:
        k = "server tidak bisa dihubungi"
    else:
        k = "tidak tersambung"
    return f"{k}, {n}"


_INTERNET = [0.0, False, 0.0]      # [terakhir diperiksa, hasilnya, terakhir ada jawaban dari server mana pun]


def internet_hidup():
    """Apakah HP benar-benar tersambung ke internet: ada server yang baru saja menjawab, atau salah satu alamat umum bisa
    dihubungi. Sambungan ke satu penyedia AI yang gagal belum berarti internetnya mati."""
    import socket
    kini = time.time()
    if kini - _INTERNET[2] < 30:
        return True
    if kini - _INTERNET[0] > 15:
        hidup = False
        for host in ("www.google.com", "api.groq.com", "1.1.1.1"):
            try:
                socket.create_connection((host, 443), timeout=3).close()
                hidup = True
                break
            except OSError:
                continue
        _INTERNET[:2] = [time.time(), hidup]
    return _INTERNET[1]


# jarak aman awal untuk penyedia lain yang dikenal (batas gratis umum); selebihnya dipelajari dari balasan 429
_JEDA_HOST = {"api.z.ai": 3.0, "open.bigmodel.cn": 3.0, "api.cloudflare.com": 1.5, "api.cerebras.ai": 2.1,
              "api.mistral.ai": 1.2, "integrate.api.nvidia.com": 1.6, "api.sambanova.ai": 3.2}


def jeda_dasar_model(prov, model, base=None):
    """Estimasi jarak aman (detik) antar request per key+model berdasarkan batas RPM umum."""
    m = model.lower()
    if str(prov).startswith("oa:") and _host(base) in _JEDA_HOST:
        return _JEDA_HOST[_host(base)]
    if prov == "gemini":
        # batas gratis per MODEL per project Google (laporan Okt 2026): Gemma 30, 3.x Flash-Lite 15,
        # 2.5 Flash-Lite 10, Flash (3.8/3.6/3/2.5) 5 permintaan per menit
        if "gemma" in m:
            return 2.2   # ~27 RPM
        if "2.5-flash-lite" in m:
            return 6.2   # ~9-10 RPM
        if "lite" in m:
            return 4.2   # ~14 RPM
        if "flash" in m:
            return 12.5  # ~4-5 RPM
        return 12.5      # model Pro / eksperimental (~5 RPM)
    if prov == "openrouter":
        return 3.2       # model gratis: 20 request/menit per akun
    if prov == "groq":
        if "8b" in m or "scout" in m:
            return 2.1   # ~28-30 RPM
        return 2.5       # ~24-30 RPM (70b / 120b / qwen)
    return float(SET.get("jeda_dasar_lain", 2.0))


def tpm_dasar(prov, model):
    """Batas token per menit (TPM) tingkat gratis yang umum, atau None bila longgar/tidak diketahui. Angka dari server
    (header x-ratelimit-limit-tokens atau pesan 429 'Limit N') menggantikannya dan diingat untuk sesi berikutnya."""
    m = (model or "").lower()
    if prov == "gemini":
        return 15000 if "gemma" in m else 250000
    if prov == "groq":
        for kunci, n in (("scout", 30000), ("70b", 12000), ("kimi", 10000), ("gpt-oss", 8000), ("compound", 70000),
                         ("8b", 6000), ("qwen", 6000), ("maverick", 6000)):
            if kunci in m:
                return n
        return 6000
    return None


def taksir_token_kirim(*teks):
    """Perkiraan kasar jumlah token: huruf Latin ±3,6 per token, huruf Jepang/Tionghoa/Korea ±1 per token."""
    n = 0.0
    for t in teks:
        if not t:
            continue
        t = str(t)
        lain = sum(1 for ch in t if ord(ch) > 0x2E7F)
        n += (len(t) - lain) / 3.6 + lain
    return int(n) + 1


# Batas per AKUN (semua model satu key berbagi): OpenRouter :free 20 permintaan/menit per akun, Z.ai model gratis
# membatasi permintaan serentak, Cloudflare membagi jatah neuron per akun.
_JEDA_AKUN = {"openrouter": 3.1}
_JEDA_AKUN_HOST = {"api.z.ai": 1.5, "open.bigmodel.cn": 1.5, "api.cloudflare.com": 0.8}


def jeda_akun(prov, base=None):
    """Jarak minimal (detik) antar permintaan ke SATU key, lintas model. 0 = tidak dibatasi per akun."""
    if prov in _JEDA_AKUN:
        return _JEDA_AKUN[prov]
    if str(prov).startswith("oa:"):
        return _JEDA_AKUN_HOST.get(_host(base), 0.0)
    return 0.0


class Kolam:
    """Kumpulan kombinasi (penyedia, key, model). Beban dibagi rata ke semua key & model siap pakai."""

    def __init__(self):
        self.kombinasi = []     # dict(id, prov, key, label, model, ...)
        self.cooldown = {}
        self.mati = set()
        self.putar = 0
        self.key_mati = set()
        self.key_next = {}          # jarak per akun (lintas model satu key), lihat jeda_akun()
        self.cadangan_cek = set()   # "prov:model" yang disisihkan untuk cek kualitas (proses 2), tidak dipakai menerjemahkan
        self.sisa_cek = {}          # "prov:model" -> permintaan yang disisakan untuk cek kualitas (model tetap menerjemahkan)
        self.prov_gagal = {}        # penyedia -> [gagal beruntun, waktu gagal terakhir]: penyedia macet tidak ditunggu
        self.lancar_t = {}          # "prov:model" -> kapan terakhir menjawab dengan baik (lihat model_lancar)
        self.prov_putus = {}        # penyedia -> [sambungan putus beruntun, dilewati sampai]: lihat _lewati_putus
        self.uji_macet = {}         # penyedia macet -> kapan terakhir dicoba lagi (lihat _lewati_macet)
        self.model_sibuk, self.model_istirahat = {}, {}     # (prov, model) -> gagal server beruntun; istirahat sampai
        self.laju = baca_json(FILE_LAJU) if os.path.exists(FILE_LAJU) else {}   # jeda hasil belajar per penyedia:model
        self._simpan_laju_t = 0.0
        self._sebab_model = {}                     # penyedia -> kenapa daftar modelnya tidak bisa dicek
        self._lok = threading.local()

    def _simpan_laju(self, paksa=False):
        if paksa or time.time() - self._simpan_laju_t > 30:
            self._simpan_laju_t = time.time()
            try:
                simpan_json(FILE_LAJU, self.laju)
            except OSError:
                pass

    def _daftar_model(self):
        """Cek daftar model semua key sekaligus (paralel, bukan satu per satu) dan simpan 30 menit di memori,
        jadi memulai terjemahan/ringkasan berikutnya tidak menunggu belasan request /models lagi. Penyedia yang tidak bisa
        dihubungi memakai daftar terakhir yang berhasil (FILE_MODEL_TERAKHIR), baru kemudian daftar bawaan."""
        kerja = [("gemini", k, self._model_gemini, (k,), tuple(SET["model_gemini"])) for k in SET["gemini_keys"]]
        kerja += [("groq", k, self._model_groq, (k,), tuple(SET["model_groq"])) for k in SET["groq_keys"]]
        if SET.get("openrouter_keys"):
            kerja.append(("openrouter", "", self._model_openrouter, (),
                          (tuple(SET.get("model_openrouter") or []), bool(SET.get("openrouter_gratis", True)))))
        hasil, perlu, kini = {}, [], time.time()
        for prov, k, fn, arg, pilihan in kerja:
            kunci = (prov, hashlib.sha1(k.encode()).hexdigest()[:16], pilihan)
            simpan = _CACHE_MODEL.get(kunci)
            if simpan and kini - simpan[0] < CACHE_MODEL_DETIK:
                hasil[(prov, k)] = list(simpan[1])
            else:
                perlu.append((prov, k, fn, arg, kunci))
        if perlu:
            with ThreadPoolExecutor(max_workers=min(8, len(perlu))) as ex:
                futs = {ex.submit(fn, *arg): (prov, k, kunci) for prov, k, fn, arg, kunci in perlu}
                ingat, baru, putus = _model_terakhir(), {}, {}
                for f, (prov, k, kunci) in futs.items():
                    ms, berhasil = f.result()
                    sidik = f"{prov}:" + hashlib.sha1(repr(kunci).encode()).hexdigest()[:16]
                    if berhasil:
                        _CACHE_MODEL[kunci] = (kini, list(ms))
                        baru[sidik] = [int(kini), list(ms)]
                    elif berhasil is None:             # tidak bisa dihubungi / server sibuk (bukan key ditolak)
                        lama = ingat.get(sidik)
                        putus[prov] = putus.get(prov, True) and bool(lama)
                        ms = list(lama[1]) if lama else ms
                    hasil[(prov, k)] = ms
            if baru:
                _simpan_model_terakhir(dict(ingat, **baru))
            for prov, ada in putus.items():
                print(f"  [Info] Daftar model {PENYEDIA.get(prov, (0, 0, prov))[2]} belum bisa dicek "
                      f"({self._sebab_model.get(prov, 'koneksi terputus')}). Dipakai daftar "
                      f"{'terakhir yang berhasil' if ada else 'bawaan'}; proses tetap jalan.")
        return hasil

    def bangun(self):
        gem, grq, orr = [], [], []
        dm = self._daftar_model()
        for n, k in enumerate(SET["gemini_keys"], 1):
            gem.append((f"G{n}", k, dm[("gemini", k)], None))
        for n, k in enumerate(SET["groq_keys"], 1):
            grq.append((f"Q{n}", k, dm[("groq", k)], BASE_GROQ))
        if SET.get("openrouter_keys"):
            m_or = dm[("openrouter", "")]
            for n, k in enumerate(SET["openrouter_keys"], 1):
                orr.append((f"R{n}", k, m_or, BASE_OPENROUTER))
        urut = [("gemini", gem), ("groq", grq), ("openrouter", orr)]
        utama_set = SET.get("penyedia_utama", "gemini")
        urut.sort(key=lambda x: x[0] != utama_set)          # penyedia utama di depan, sisanya urutan tetap
        for p in SET.get("penyedia_lain", []):           # penyedia kompatibel OpenAI (OpenRouter, Cerebras, Mistral, dst.)
            nm = re.sub(r"\W", "", p.get("nama", "lain")) or "lain"
            base, ms = rapikan_penyedia_lain(p.get("base", ""), list(p.get("models", [])))
            ms = urut_model_lain(ms)                         # kualitas dulu, seperti Groq/OpenRouter
            urut.append((f"oa:{nm}", [(f"{nm}{n}", k, ms, base) for n, k in enumerate(p.get("keys", []), 1)]))
        for rank, (prov, daftar) in enumerate(urut):
            if not daftar:
                continue
            semua_model = []
            for _, _, ms, _ in daftar:
                for m in ms:
                    if m not in semua_model:
                        semua_model.append(m)
            for idx_m, m in enumerate(semua_model):
                bawaan = jeda_dasar_model(prov, m, daftar[0][3])
                bawah = bawaan * (1.0 if prov == "gemini" else 0.85 if prov == "groq" else 0.7)
                belajar = self.laju.get(f"{prov}:{m}")
                tpm = self.laju.get(f"tpm:{prov}:{m}") or tpm_dasar(prov, m)
                for label, key, ms, base in daftar:
                    if m in ms:
                        self.kombinasi.append({
                            "id": f"{label}:{m}",
                            "prov": prov,
                            "key": key,
                            "label": label,
                            "model": m,
                            "base": base,
                            # OpenRouter: model cadangan di array "models" (fallback di sisi server, satu request)
                            "cadangan": [x for x in semua_model if x != m][:2] if prov == "openrouter" else [],
                            "prio": rank * 1000 + idx_m,      # penyedia utama SELALU didahulukan
                            # Gemini: batas per menit tetap (5 RPM untuk Flash), jadi jeda tidak dipercepat di bawah
                            # batas itu; dulu bisa turun ke 70% lalu kena limit lagi berulang-ulang
                            "jeda_dasar": max(bawah, min(60.0, float(belajar))) if belajar else bawaan,
                            "jeda_bawah": bawah,
                            "tpm": tpm,                      # batas token per menit (None = tidak dijaga)
                            "tokw": [],                      # [waktu, token] permintaan 60 dtk terakhir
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
        self.tandai_habis_hari_ini()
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
            r = _ambil_daftar(f"{BASE_GEMINI}/models", params={"pageSize": 1000}, headers={"x-goog-api-key": key}, timeout=20)
            if r.status_code == 200:
                aktif = {m["name"].replace("models/", "") for m in r.json().get("models", [])
                         if "generateContent" in m.get("supportedGenerationMethods", [])}
                urut = [m for m in pilihan if m in aktif]
                urut += [m for m in sorted(aktif) if m not in urut and not any(b in m for b in BERBAYAR)
                         and ("flash" in m or "gemma" in m)]
                if urut:
                    return urut, True
            elif r.status_code in (400, 403):
                print(f"  [Peringatan] Key Gemini ditolak (HTTP {r.status_code}): {r.text[:80]}")
        except Exception as e:
            self._sebab_model["gemini"] = sebab_koneksi(e)
            return pilihan, None
        if r.status_code == 429 or r.status_code >= 500:
            self._sebab_model["gemini"] = "server sibuk"
            return pilihan, None
        return pilihan, False

    def _model_groq(self, key):
        pilihan = list(SET["model_groq"])
        try:
            r = _ambil_daftar(f"{BASE_GROQ}/models", headers={"Authorization": f"Bearer {key}"}, timeout=20)
            if r.status_code == 200:
                aktif = {}
                for m in r.json().get("data", []):
                    mid = m.get("id") or ""
                    if mid and m.get("active", True) is not False:
                        aktif[mid] = int(m.get("context_window") or 0)
                urut = [m for m in pilihan if m in aktif]
                # model baru di luar daftar: hanya yang layak & berkonteks cukup, diurutkan menurut kualitas (seperti OpenRouter)
                urut += _urut_suka([m for m in aktif if m not in urut and _groq_layak(m)
                                    and (not aktif[m] or aktif[m] >= KONTEKS_MIN)], _GROQ_SUKA, aktif)
                if urut:
                    return urut[:max(MAKS_MODEL_OTOMATIS, len(pilihan))], True
        except Exception as e:
            self._sebab_model["groq"] = sebab_koneksi(e)
            return pilihan, None
        if r.status_code == 429 or r.status_code >= 500:
            self._sebab_model["groq"] = "server sibuk"
            return pilihan, None
        return pilihan, False

    def _model_openrouter(self):
        """Model OpenRouter: daftar publik (tanpa key). Mode gratis -> hanya id berakhiran ':free'."""
        pilihan = list(SET.get("model_openrouter") or [])
        gratis = SET.get("openrouter_gratis", True)
        try:
            r = _ambil_daftar(f"{BASE_OPENROUTER}/models", timeout=20)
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
                urut += _urut_suka([m for m in aktif if m not in urut and aktif[m] >= KONTEKS_MIN], _OR_SUKA, aktif)
                if urut:
                    return urut[:MAKS_MODEL_OTOMATIS], True
        except Exception as e:
            self._sebab_model["openrouter"] = sebab_koneksi(e)
            return pilihan, None
        if r.status_code == 429 or r.status_code >= 500:
            self._sebab_model["openrouter"] = "server sibuk"
            return pilihan, None
        return pilihan, False

    def model_utama(self):
        """(penyedia, model) teratas di kolam ini (penyedia utama, model pertama), atau None."""
        ks = [x for x in self.kombinasi if f"{x['prov']}:{x['model']}" not in self.cadangan_cek] or self.kombinasi
        if not ks:
            return None
        c = min(ks, key=lambda x: x["prio"])
        return c["prov"], c["model"]

    def server_gagal(self, c, detik):
        """Server sibuk (5xx), tidak menjawab, atau balasan kosong: masalah MODEL, bukan key. Gagal pertama: key lain boleh
        mencoba sekali lagi; gagal beruntun: model itu istirahat di SEMUA key (20, 40, 80, 160 dtk) dan sesudahnya dicoba
        satu permintaan dulu (lihat pilih). Dulu hanya key itu yang istirahat, jadi permintaan yang sama dikirim lewat key
        berikutnya, padahal tiap kegagalan memotong kuota harian. -> berapa kali beruntun"""
        k = (c["prov"], c["model"])
        self.dingin(c, detik)                           # dulu, supaya tidak menimpa istirahat model yang lebih lama
        with _kunci:
            sekarang = time.time()
            n = self.model_sibuk.get(k, 0) + 1
            if n > 1 and sekarang < self.model_istirahat.get(k, 0):
                n -= 1                                  # permintaan lain yang dikirim bersamaan: satu gelombang yang sama
            self.model_sibuk[k] = n
            if n >= 2:
                t = sekarang + min(160.0, 20.0 * 2 ** (n - 2))
                self.model_istirahat[k] = max(self.model_istirahat.get(k, 0), t)
                for x in self.kombinasi:
                    if (x["prov"], x["model"]) == k:
                        self.cooldown[x["id"]] = max(self.cooldown.get(x["id"], 0), t)
        return n

    def gagal_prov(self, c):
        with _kunci:
            g = self.prov_gagal.setdefault(c["prov"], [0, 0.0, set()])
            g[0] += 1
            g[1] = time.time()
            g[2].add(c["model"])

    def prov_macet(self, prov):
        """Penyedia yang gagal >= PROV_MACET kali beruntun (limit, sibuk, galat) tanpa satu pun berhasil, dalam
        5 menit terakhir: jangan ditunggu lagi, biarkan penyedia/model lain bekerja. Sebelumnya aplikasi terus
        menunggu penyedia utama yang selalu 'hampir siap' dan tidak pernah pindah ke Groq/OpenRouter."""
        g = self.prov_gagal.get(prov)
        return bool(g) and g[0] >= PROV_MACET and time.time() - g[1] < 300

    def _lewati_macet(self, ada, sekarang, siap_t):
        """Penyedia yang SEMUA modelnya terus gagal (>= 3 model berbeda, tanpa satu pun berhasil) tidak ditanya model demi
        model lagi selama penyedia lain siap: tiap permintaan gagal tetap memotong kuota harian. Tiap 45 detik satu
        permintaan mencobanya lagi, jadi begitu pulih penyedia utama langsung dipakai kembali."""
        macet = {p for p, g in self.prov_gagal.items() if self.prov_macet(p) and len(g) > 2 and len(g[2]) >= 3}
        lain = [c for c in ada if c["prov"] not in macet and siap_t(c) <= sekarang + 20] if macet else []
        if not lain or len(lain) == len(ada):
            return ada
        for p in macet:
            uji = [c for c in ada if c["prov"] == p and siap_t(c) <= sekarang and not c["busy"]]
            if uji and sekarang - self.uji_macet.get(p, 0) >= 45:
                self.uji_macet[p] = sekarang
                return uji
        return lain

    def model_lancar(self, kecuali=(), detik=1800):
        """Model yang belum lama ini menjawab dengan baik dan masih punya kuota: {"prov:model"}. Aplikasi baru dibuka (belum ada
        catatan): model yang paling sering berhasil di game ini."""
        t = time.time() - detik
        hidup = {f"{c['prov']}:{c['model']}" for c in self.kombinasi if c["id"] not in self.mati and c["key"] not in self.key_mati}
        baru = {p for p, w in list(self.lancar_t.items()) if w > t and p in hidup and p not in kecuali}
        if baru or self.lancar_t:
            return baru
        biasa = {p: v[1] for p, v in list(TOLAK_MODEL.items()) if v[1] >= 3 and v[0] < v[1] and p in hidup and p not in kecuali}
        return {p for p, n in biasa.items() if n * 3 >= max(biasa.values())}

    def sambungan_putus(self, c):
        """Sambungan ke penyedia ini putus. Dua kali beruntun: dilewati dulu selama penyedia lain siap."""
        with _kunci:
            g = self.prov_putus.setdefault(c["prov"], [0, 0.0])
            g[0] += 1
            g[1] = time.time() + min(180, 45 * max(1, g[0] - 1))

    def _lewati_putus(self, ada, sekarang, siap_t):
        """Penyedia yang sambungannya putus tidak ditunggu selama penyedia lain siap (dulu aplikasi terus menunggu penyedia utama
        dan tidak pernah pindah). Sesudah waktunya lewat, satu permintaan mencobanya lagi; berhasil = langsung dipakai kembali."""
        putus = {p for p, g in self.prov_putus.items() if g[0] >= 2}
        lain = [c for c in ada if c["prov"] not in putus and siap_t(c) <= sekarang + 30] if putus else []
        if not lain or len(lain) == len(ada):
            return ada
        for p in putus:
            if sekarang >= self.prov_putus[p][1]:
                uji = [c for c in ada if c["prov"] == p and siap_t(c) <= sekarang and not c["busy"]]
                if uji:
                    self.prov_putus[p][1] = sekarang + 45
                    return uji
        return lain

    def dingin_jaringan(self, c, detik):
        """Sambungan ke server penyedia ini gagal (internet HP putus): semua key & model penyedia itu menunggu, supaya
        puluhan percobaan tidak habis dalam beberapa detik."""
        with _kunci:
            t = time.time() + detik
            for x in self.kombinasi:
                if x["prov"] == c["prov"]:
                    self.cooldown[x["id"]] = max(self.cooldown.get(x["id"], 0), t)

    def semua_macet(self, hanya=None, kecuali=()):
        """True bila setiap penyedia yang masih hidup sedang macet (gagal beruntun): menunggu lama tidak ada gunanya.
        kecuali = model ("prov:model") yang memang tidak boleh dipakai pemanggil."""
        prov = {c["prov"] for c in self.kombinasi if c["id"] not in self.mati and c["key"] not in self.key_mati
                and (hanya is None or f"{c['prov']}:{c['model']}" in hanya) and f"{c['prov']}:{c['model']}" not in kecuali}
        return bool(prov) and all(self.prov_macet(p) for p in prov)

    @staticmethod
    def _siap_token(c, token, sekarang):
        """Detik sampai jatah token per menit kombinasi ini cukup untuk permintaan sebesar `token` (0 = siap)."""
        tpm = c.get("tpm")
        if not tpm or not token:
            return 0.0
        w = [x for x in c.get("tokw") or [] if x[0] > sekarang - 60]
        c["tokw"] = w
        batas = tpm * 0.9
        pakai = sum(x[1] for x in w)
        if not w or pakai + token <= batas:
            return 0.0                    # jendela kosong: permintaan besar tetap boleh jalan sendirian
        for t, n in sorted(w, key=lambda x: x[0]):
            pakai -= n
            if pakai + token <= batas or pakai <= 0:
                return max(0.0, t + 60.2 - sekarang)
        return 0.0

    def pilih(self, hindari, hanya=None, token=0, dulu=None):
        """Ambil kombinasi yang SIAP dan paling lama menganggur (least-recently-used).
        satu_model (bawaan): model yang sama di semua key dipakai dulu; model berikutnya hanya bila model itu habis
        kuotanya atau terlalu lama menunggu. kuota_habis="tunggu": tidak pernah pindah model, kuota habis = berhenti
        (dilanjutkan otomatis setelah pulih). hanya={"prov:model"}: pakai model itu saja (pengecek proses 2).
        dulu={"prov:model"}: dahulukan model ini bila bisa dipakai dalam beberapa detik (yang mau menerima isi sensitif)."""
        sekarang = time.time()
        fs = SET.get("fase_jeda", [0, 1.5, 3, 6, 12, 25])
        kn = self.key_next

        def nx(c):
            return max(c["next"], kn.get(c["key"], 0.0), sekarang + self._siap_token(c, token, sekarang))
        with _kunci:
            ada = [c for c in self.kombinasi if c["id"] not in self.mati and c["key"] not in self.key_mati
                   and c["prov"] not in hindari and f"{c['prov']}:{c['model']}" not in hindari
                   and not ("kecil" in hindari and model_kecil(c["model"]))]
            if hanya is not None:
                ada = [c for c in ada if f"{c['prov']}:{c['model']}" in hanya]
            elif self.cadangan_cek:
                ada = [c for c in ada if f"{c['prov']}:{c['model']}" not in self.cadangan_cek]
            elif SET.get("kuota_habis", "pindah") == "tunggu" and self.model_utama():
                pu, mu = self.model_utama()
                ada = [c for c in ada if c["prov"] == pu and c["model"] == mu]
            if hanya is None and self.sisa_cek and globals().get("jatah_model"):
                # model pengecek yang sisa jatah hari ininya tinggal bagian cek: tidak dipakai menerjemahkan selama
                # model lain masih ada (bila tidak ada, tetap dipakai agar terjemahan tidak macet)
                tahan = {p for p, n in self.sisa_cek.items() if n and jatah_model(p) <= n}
                if tahan:
                    ada = [c for c in ada if f"{c['prov']}:{c['model']}" not in tahan] or ada
            if hanya is None and self.prov_gagal and SET.get("kuota_habis", "pindah") != "tunggu":
                ada = self._lewati_macet(ada, sekarang, lambda c: max(self.cooldown.get(c["id"], 0), nx(c)))
            if self.prov_putus:
                ada = self._lewati_putus(ada, sekarang, lambda c: max(self.cooldown.get(c["id"], 0), nx(c)))
            if dulu:
                ada = [c for c in ada if f"{c['prov']}:{c['model']}" in dulu
                       and max(self.cooldown.get(c["id"], 0), nx(c)) <= sekarang + 15] or ada
            if not ada:
                return None, None
            par = max(1, int(SET.get("paralel_model", 2) or 1))
            siap = [
                c for c in ada
                if c["busy"] < par and self.cooldown.get(c["id"], 0) <= sekarang and nx(c) <= sekarang
                and not (self.model_sibuk and self._coba_dulu(c))
            ]
            utama = min(c["prio"] // 1000 for c in ada)
            siap_top = []
            if hanya is None and SET.get("satu_model", True):
                c0 = min(ada, key=_prio_tolak)          # model yang sering menolak di game ini: paling belakang
                top = (c0["prov"], c0["model"])
                siap_top = [c for c in siap if (c["prov"], c["model"]) == top]
                if not siap_top and not self.prov_macet(c0["prov"]) and self.model_sibuk.get(top, 0) < 3:
                    # model teratas masih punya kuota (di key mana pun), hanya menjaga jarak/limit per menit:
                    # tunggu sebentar, jangan langsung pindah model (gaya terjemahan tetap sama)
                    t_top = min(max(self.cooldown.get(c["id"], 0), nx(c), sekarang + (0.3 if c["busy"] >= par else 0))
                                for c in ada if (c["prov"], c["model"]) == top) - sekarang
                    if t_top <= float(SET.get("tunggu_model", 30)):
                        return None, max(0.2, t_top)
            prov_utama = next(c["prov"] for c in ada if c["prio"] // 1000 == utama)
            if siap and min(c["prio"] // 1000 for c in siap) > utama and not self.prov_macet(prov_utama):
                # penyedia utama hanya sedang menjaga jarak / sibuk sebentar: tunggu, jangan tumpah ke penyedia lain
                t_utama = min(max(self.cooldown.get(c["id"], 0), nx(c), sekarang + (0.3 if c["busy"] >= par else 0))
                              for c in ada if c["prio"] // 1000 == utama) - sekarang
                if t_utama <= float(SET.get("tunggu_utama", 10)):
                    return None, max(0.2, t_utama)
            if siap:
                # Penyedia utama dulu; di dalamnya beberapa model teratas bergiliran agar beban terbagi rata
                min_prio = min(_prio_tolak(c) for c in siap)
                kandidat = siap_top or [c for c in siap if _prio_tolak(c) <= min_prio + 3]
                c = min(kandidat, key=lambda x: (x["fase"], x["busy"], x["last_used"]))
                c["busy"] += 1
                c["last_used"] = sekarang
                c["awal"] = [t for t in c["awal"] if t > sekarang - 60] + [sekarang]
                if c.get("tpm") and token:
                    rek = [sekarang, int(token)]
                    c.setdefault("tokw", []).append(rek)
                    if getattr(self, "_lok", None) is not None:
                        self._lok.rek = rek   # dikoreksi dengan ukuran balasan sebenarnya (token_nyata)
                jeda = c["jeda_dasar"] + fs[min(c["fase"], len(fs) - 1)]
                c["next"] = max(c["next"], sekarang + jeda)
                ja = jeda_akun(c["prov"], c.get("base"))
                if ja:
                    kn[c["key"]] = max(kn.get(c["key"], 0.0), sekarang + ja)
                return c, None
            tunggu = min(max(self.cooldown.get(c["id"], 0), nx(c), sekarang + (0.3 if c["busy"] >= par else 0))
                         for c in ada) - sekarang
            return None, max(0.2, tunggu)

    def lepas(self, c):
        with _kunci:
            c["busy"] = max(0, c["busy"] - 1)

    def _coba_dulu(self, c):
        """True bila model ini baru saja sibuk beruntun dan satu permintaan percobaannya masih berjalan."""
        k = (c["prov"], c["model"])
        return self.model_sibuk.get(k, 0) >= 2 and any(x["busy"] for x in self.kombinasi if (x["prov"], x["model"]) == k)

    def sukses(self, c):
        """Lancar: fase turun cepat; lama tanpa limit: jeda dasar ikut dipersingkat sedikit demi sedikit."""
        with _kunci:
            self.prov_gagal.pop(c["prov"], None)
            self.prov_putus.pop(c["prov"], None)
            self.lancar_t[f"{c['prov']}:{c['model']}"] = time.time()
            self.model_sibuk.pop((c["prov"], c["model"]), None)
            self.model_istirahat.pop((c["prov"], c["model"]), None)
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

    def token_nyata(self, n):
        """Ganti perkiraan token permintaan terakhir di thread ini dengan angka sebenarnya."""
        lok = getattr(self, "_lok", None)
        rek = getattr(lok, "rek", None) if lok is not None else None
        if rek is not None and n:
            with _kunci:
                rek[1] = int(n)
        if lok is not None:
            lok.rek = None

    def ajari_tpm(self, c, tpm):
        """Batas token per menit dari server: dipakai semua key model itu dan diingat untuk sesi berikutnya."""
        try:
            tpm = int(tpm)
        except (TypeError, ValueError):
            return
        if tpm < 500:
            return
        with _kunci:
            for x in self.kombinasi:
                if x["prov"] == c["prov"] and x["model"] == c["model"]:
                    x["tpm"] = tpm
            k = f"tpm:{c['prov']}:{c['model']}"
            if self.laju.get(k) != tpm:
                self.laju[k] = tpm
                self._simpan_laju(paksa=True)

    def kena_limit(self, c, token=False):
        """Limit per menit: naikkan fase untuk kombinasi INI saja, dan pelajari laju sebenarnya
        dari jumlah request yang lolos dalam 60 detik terakhir (diingat untuk sesi berikutnya).
        token=True: yang habis jatah TOKEN per menit (permintaan besar seperti Poles/cek kualitas), bukan jumlah
        permintaan: jendela token dianggap penuh, tapi jeda antar permintaan tidak diperlambat untuk seterusnya."""
        with _kunci:
            sekarang = time.time()
            c["lancar"] = 0
            c["lim_n"] = c.get("lim_n", 0) + 1
            c["limit_t"] = sekarang
            if token:
                if c.get("tpm"):
                    c.setdefault("tokw", []).append([sekarang, int(c["tpm"])])
                return c["lim_n"]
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
            lim_tok = _angka_f(h.get("x-ratelimit-limit-tokens"))
            if lim_tok and lim_tok >= 500 and c.get("tpm") != int(lim_tok):
                c["tpm"] = int(lim_tok)
                self.laju[f"tpm:{c['prov']}:{c['model']}"] = int(lim_tok)
            if sisa_tok is not None and c.get("tok") and sisa_tok < c["tok"] * 1.2:
                c["next"] = max(c["next"], sekarang + min(60.0, _durasi(h.get("x-ratelimit-reset-tokens")) + 0.3))
            if sisa_req is not None and sisa_req <= 0:
                self.cooldown[c["id"]] = max(self.cooldown.get(c["id"], 0),
                                             sekarang + max(5.0, _durasi(h.get("x-ratelimit-reset-requests"))))

    def dingin_or(self, c, lingkup, detik):
        """OpenRouter: 'model' = model ini di semua key istirahat (hulunya penuh); 'akun' = semua model key ini."""
        with _kunci:
            t = time.time() + detik
            for x in self.kombinasi:
                if x["prov"] == c["prov"] and ((lingkup == "model" and x["model"] == c["model"])
                                               or (lingkup == "akun" and x["key"] == c["key"])):
                    self.cooldown[x["id"]] = max(self.cooldown.get(x["id"], 0), t)
            if lingkup == "akun":
                self.key_next[c["key"]] = max(self.key_next.get(c["key"], 0.0), t)

    def tandai_habis_hari_ini(self):
        """Key/model Gemini & Groq yang kuota hariannya sudah tercatat habis hari ini (pemakaian_harian.json) tidak
        dicoba lagi sampai kuota pulih. Dulu tiap proses baru mencobanya ulang: Cek kualitas menguji 4 model teratas
        (semuanya Gemini yang sudah habis), semua gagal, lalu menunggu kuota pulih walau key Groq masih siap."""
        try:
            hr = baca_pakai_harian().get("key", {})
        except Exception:
            return 0
        n = 0
        for c in self.kombinasi:
            if c.get("prov") in ("gemini", "groq") and c["model"] in ((hr.get(sidik_key(c["key"])) or {}).get("habis_model") or ()):
                self.mati.add(c["id"])
                n += 1
        if n:
            sisa = sum(1 for c in self.kombinasi if c["id"] not in self.mati)
            print(f"  [Kuota] {n} kombinasi key/model sudah habis kuota hariannya; tidak dicoba lagi sampai pulih "
                  f"({sisa} kombinasi lain siap).")
        return n

    def dingin(self, c, detik):
        with _kunci:
            self.cooldown[c["id"]] = time.time() + detik

    def matikan(self, c):
        with _kunci:
            self.mati.add(c["id"])

    def matikan_key(self, c):
        with _kunci:
            self.key_mati.add(c["key"])


def model_kecil(m):
    """Model kecil/cepat (mis. llama-3.1-8b-instant) yang sering merusak kode game: baris berkode rusak diulang di model besar."""
    m = (m or "").lower()
    return bool(re.search(r"(?:^|[-/_])(?:[1-9]|1[0-4])b\b|instant|\bnano\b", m))


def ada_model_besar():
    if KOLAM is None:
        return False
    with _kunci:
        return any(not model_kecil(c["model"]) for c in KOLAM.kombinasi
                   if c["id"] not in KOLAM.mati and c["key"] not in KOLAM.key_mati)


KOLAM = None
MODE_TERBAIK = False                # True selama 'terjemahkan ulang dengan model terbaik'
PEMAKAIAN = {"req": Counter(), "token": Counter(), "gagal": Counter(), "jenis": Counter()}   # per penyedia, direset tiap Terjemahkan
_kunci_pakai = threading.Lock()


# ---- pemakaian HARIAN per key (tersimpan; ditampilkan di Pengaturan aplikasi). Key tidak disimpan, hanya sidiknya.
_HARIAN = {"data": None, "t": 0.0, "kotor": False}


def _awal_musim_panas_as(tahun):
    """Awal & akhir jam musim panas AS (epoch UTC): Minggu ke-2 Maret 02.00 PST (10.00 UTC) sampai Minggu
    pertama November 02.00 PDT (09.00 UTC). Dihitung sendiri: Python di Android belum tentu membawa data zona."""
    import calendar
    def minggu_ke(bulan, ke):
        hari1 = calendar.weekday(tahun, bulan, 1)                 # Senin = 0 ... Minggu = 6
        return 1 + (6 - hari1) % 7 + 7 * (ke - 1)
    mulai = calendar.timegm((tahun, 3, minggu_ke(3, 2), 10, 0, 0))
    akhir = calendar.timegm((tahun, 11, minggu_ke(11, 1), 9, 0, 0))
    return mulai, akhir


def selisih_pasifik(t=None):
    """Selisih jam Pasifik dari UTC (detik) pada saat t: 7 jam saat musim panas (PDT), selain itu 8 jam (PST)."""
    t = time.time() if t is None else t
    mulai, akhir = _awal_musim_panas_as(time.gmtime(t).tm_year)
    return 7 * 3600 if mulai <= t < akhir else 8 * 3600


def hari_kuota(t=None):
    """Tanggal 'hari kuota': kuota harian Gemini/Groq direset tengah malam waktu Pasifik (15.00 WIB, atau 14.00 WIB
    saat jam musim panas AS Maret-November)."""
    t = time.time() if t is None else t
    return time.strftime("%Y-%m-%d", time.gmtime(t - selisih_pasifik(t)))


def waktu_reset_kuota(t=None):
    """Saat kuota harian pulih berikutnya (epoch): tengah malam Pasifik berikutnya (PST/PDT), +5 menit cadangan.
    Tengah malam selalu sebelum pergantian jam (02.00), jadi selisih jamnya diambil dari 8 jam sesudah tengah malam
    UTC hari itu."""
    t = time.time() if t is None else t
    lokal = t - selisih_pasifik(t)
    tengah = (int(lokal // 86400) + 1) * 86400                  # tengah malam Pasifik berikutnya, dalam 'jam lokal'
    return tengah + selisih_pasifik(tengah + 8 * 3600) + 300


LANJUT_PILIHAN = [None]       # (folder, pilihan menu) proses yang sedang berjalan; diisi aplikasi Android


def file_lanjut_kuota():
    return os.path.join(KERJA, "lanjut_kuota.json")


def catat_lanjut_kuota(pr):
    """Kuota AI habis sebelum selesai: catat game ini agar dilanjutkan otomatis setelah kuota pulih."""
    kini = LANJUT_PILIHAN[0]
    pil = kini[1] if kini and kini[0] == pr.folder and kini[1] in ("A", "2") else "2"
    w, n = waktu_reset_kuota(), 0
    if jaringan_putus():                 # bukan kuota: coba lagi 10 menit lagi, paling banyak 3 kali berturut-turut
        n = int((baca_lanjut_kuota() or {}).get("jaringan") or 0) + 1
        w = int(time.time()) + 600 if n <= 3 else w
    try:
        os.makedirs(KERJA, exist_ok=True)
        tulis_atomik(file_lanjut_kuota(), json.dumps({"folder": pr.folder, "nama": pr.nama, "pilihan": pil, "waktu": w,
                                                      **({"jaringan": n} if n else {})},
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
            elif nama == "req_model":                # permintaan hari ini per model (sisa jatah pengecek QC)
                if v:
                    pm = k.setdefault("per_model", {})
                    pm[v] = pm.get(v, 0) + 1
            else:
                k[nama] = v
        k["terakhir"] = time.strftime("%H:%M")
        _HARIAN["kotor"] = True
    simpan_pakai_harian()


def catat_pakai(c, token=None, ok=True, potong_kuota=None):
    """potong_kuota: permintaan ini ikut mengurangi jatah harian modelnya. Bawaan: ya, kecuali ditolak karena limit (429).
    Permintaan yang gagal karena server sibuk / tidak menjawab tetap dihitung Google, jadi sisa jatah ikut dikurangi."""
    potong_kuota = ok if potong_kuota is None else potong_kuota
    nama = PENYEDIA[c["prov"]][2] if c.get("prov") in PENYEDIA else str(c.get("prov", "lain")).replace("oa:", "")
    with _kunci_pakai:
        PEMAKAIAN["req"][nama] += 1
        if token:
            PEMAKAIAN["token"][nama] += int(token)
        if not ok:
            PEMAKAIAN["gagal"][nama] += 1
    _catat_harian(c, req=1, token=token or 0, gagal=0 if ok else 1, req_model=c.get("model") if potong_kuota else None)


def catat_galat(c, jenis):
    """Jenis kegagalan per penyedia (dibatasi per menit, server sibuk, kuota harian habis, ...) untuk ringkasan akhir."""
    nama = PENYEDIA[c["prov"]][2] if c.get("prov") in PENYEDIA else str(c.get("prov", "lain")).replace("oa:", "")
    with _kunci_pakai:
        PEMAKAIAN["jenis"][(nama, jenis)] += 1


def ringkas_galat(maks=4):
    """'Gemini: 40 dibatasi per menit, 21 server sibuk; Groq: 2 kuota harian habis' atau ''"""
    with _kunci_pakai:
        per = {}
        for (nama, jenis), n in PEMAKAIAN["jenis"].most_common():
            per.setdefault(nama, []).append(f"{n} {jenis}")
    return "; ".join(f"{nama}: {', '.join(x[:maks])}" for nama, x in per.items())


def galat_utama():
    with _kunci_pakai:
        c = Counter()
        for (_nama, jenis), n in PEMAKAIAN["jenis"].items():
            c[jenis] += n
    return c.most_common(1)[0][0] if c else ""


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
FILE_MODEL_TERAKHIR = os.path.join(KERJA, "model_terakhir.json")      # penyedia:sidik -> [waktu, model]; key tidak ikut disimpan
MODEL_TERAKHIR_HARI = 14


def _model_terakhir():
    """Daftar model yang terakhir berhasil dicek, paling lama MODEL_TERAKHIR_HARI hari."""
    try:
        d = baca_json(FILE_MODEL_TERAKHIR) if os.path.exists(FILE_MODEL_TERAKHIR) else {}
    except (OSError, ValueError):
        return {}
    batas = time.time() - MODEL_TERAKHIR_HARI * 86400
    return {k: v for k, v in d.items() if isinstance(v, list) and len(v) == 2 and isinstance(v[0], (int, float)) and v[0] > batas
            and isinstance(v[1], list) and v[1] and all(isinstance(m, str) for m in v[1])} if isinstance(d, dict) else {}


def _simpan_model_terakhir(d):
    try:
        simpan_json(FILE_MODEL_TERAKHIR, d, ringan=True)
    except OSError:
        pass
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


def _tolak(teks, jumlah_baris, berskema=False, bentuk=None):
    """Balasan berupa penolakan AI. berskema=True: permintaan berskema JSON sendiri (Poles, cek kualitas): balasannya memang
    tidak memakai format 'id|teks', jadi hanya kalimat penolakan di luar JSON yang dihitung. Dulu balasan JSON yang
    benar ({"perbaikan": []}) dianggap menolak, sehingga sebagian besar permintaan Poles/cek gagal dan harus diulang."""
    if bentuk is not None and bentuk.search(teks or ""):
        return False                # ada baris jawaban berformat sendiri (mis. '3.1=kata', tanpa '|'): bukan penolakan
    if berskema:
        t = (teks or "").strip()
        if t.startswith(("{", "[", "```")):
            return False
        return any(p in t.lower() for p in POLA_TOLAK)
    if "|" not in teks and (any(p in teks.lower() for p in POLA_TOLAK) or baris_penolakan(teks)):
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
    return (SET.get("format_balasan", "otomatis") == "otomatis" and not c.get("json_tolak") and c.get("json_gagal", 0) < 3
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


def _kirim(c, prompt, sistem, suhu, terjemah=False, skema=None):
    """Satu permintaan. -> (teks|None, status) ; status: OK | BLOK | HTTP_xxx:isi | ERR:nama
    Bila balasan terpotong karena batas token, teks diberi akhiran POTONG (baris terakhirnya tidak dipercaya).
    terjemah=True: permintaan terjemahan batch; balasan JSON (bila dipakai) diubah jadi baris 'ID|teks'."""
    if skema is not None:                        # balasan JSON dengan skema sendiri (mis. pengecek proses 2)
        return _kirim_mentah(c, prompt, sistem, suhu, skema if pakai_json(c) else False)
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


# ---------- Routing per penyedia (Gemini / OpenRouter / Groq): payload & validasi balasan dipisah tegas ----------
GEMINI_SELESAI_OK = ("STOP",)
GEMINI_BLOK = ("PROHIBITED_CONTENT", "SAFETY", "OTHER", "RECITATION", "BLOCKLIST", "SPII", "IMAGE_SAFETY", "LANGUAGE")
OAI_SELESAI_OK = (None, "stop", "eos", "end_turn", "stop_sequence")
_CACHE_MODEL = {}                  # (penyedia, sidik key, daftar pilihan) -> (waktu, model aktif)
CACHE_MODEL_DETIK = 1800
MAKS_KELUAR = 8192                  # batas token keluaran eksplisit (Gemini, OpenRouter, Groq)
GROQ_SUHU_MAKS = 0.2                # Groq: suhu 0-0.2 agar struktur balasan konsisten
CONTOH_JSON_OAI = (' Balas sebagai JSON, contoh: {"hasil": [{"id": 1, "t": "terjemahan baris 1"}, '
                   '{"id": 2, "t": "terjemahan baris 2"}]}')
AKHIR_TL = {}   # hasil Terjemahkan terakhir untuk notifikasi akhir: {"ok", "kosong", "tanpa_hasil", "sebab", "habis"}
RUTE = {"model": Counter(), "provider": Counter(), "turun": Counter()}     # OpenRouter: model & provider yang SEBENARNYA melayani
_kunci_rute = threading.Lock()


TUNGGU_TEGAS = 45     # detik menunggu satu jawaban untuk pekerjaan tambahan (panggil_ai tegas=True)
BACA_LAMA = 240       # detik menunggu jawaban permintaan berskema (cek kualitas, Poles: 100 baris sekaligus)


def _batas_kirim(js):
    """(sambung, baca) detik. Permintaan berskema besar ditunggu lebih lama: memutusnya di 120 dtk berarti jawaban yang
    sudah dikerjakan (dan dihitung) server terbuang, lalu dikirim ulang dari nol."""
    return (20, BACA_LAMA if isinstance(js, dict) else 180)


def _galat_kirim(c, e):
    nama = e.__class__.__name__
    if "connect" in nama.lower() and "read timed out" in str(e).lower():
        nama = "ReadTimeout"                             # jawaban lama yang dibungkus ConnectionError: bukan sambungan putus
    n = nama.lower()
    catat_pakai(c, ok=False, potong_kuota="timeout" in n and "connect" not in n)
    c["sebab_putus"] = sebab_putus(e)
    return None, f"ERR:{nama}" + (f": {str(e)[:70]}" if str(e) else "")


def _payload_gemini(c, prompt, sistem, suhu, js):
    m = c["model"].lower()
    cfg = {"temperature": suhu, "maxOutputTokens": MAKS_KELUAR}
    if "2.5" in m and not c.get("pikir_mundur"):
        # kalibrasi thinkingBudget: flash/lite = 0 (tanpa berpikir), pro = minimum 128 agar token keluaran tak habis dipakai berpikir
        cfg["thinkingConfig"] = {"thinkingBudget": 128 if "pro" in m else 0}
    elif _tingkat_pikir(c):
        cfg["thinkingConfig"] = {"thinkingLevel": _tingkat_pikir(c)}
    if js:
        cfg["responseMimeType"] = "application/json"
        cfg["responseSchema"] = js if isinstance(js, dict) else SKEMA_GEMINI
    payload = {"generationConfig": cfg, "safetySettings": SAFETY}
    if m.startswith("gemma"):                       # Gemma tidak mengenal systemInstruction
        payload["contents"] = [{"role": "user", "parts": [{"text": f"{sistem}\n\n{prompt}" if sistem else prompt}]}]
    else:
        payload["contents"] = [{"role": "user", "parts": [{"text": prompt}]}]
        if sistem:
            payload["systemInstruction"] = {"parts": [{"text": sistem}]}
    return payload


def _kirim_gemini(c, prompt, sistem, suhu, js):
    payload = _payload_gemini(c, prompt, sistem, suhu, js)
    try:
        r = _http.post(f"{BASE_GEMINI}/models/{c['model']}:generateContent", json=payload,
                       headers={"x-goog-api-key": c["key"]}, timeout=_batas_kirim(js))
    except Exception as e:
        return _galat_kirim(c, e)
    if r.status_code != 200:
        catat_pakai(c, ok=False, potong_kuota=r.status_code >= 500)
        return None, f"HTTP_{r.status_code}:{_ra(r)}{r.text[:2000]}"
    try:
        j = r.json()
    except ValueError:
        catat_pakai(c, ok=False)
        return None, "KOSONG"
    catat_pakai(c, (j.get("usageMetadata") or {}).get("totalTokenCount"))
    if (j.get("promptFeedback") or {}).get("blockReason"):
        return None, "BLOK"
    cands = j.get("candidates") or []
    if not cands:
        return None, "KOSONG"
    fr = cands[0].get("finishReason")
    teks = "".join(p.get("text", "") for p in (cands[0].get("content") or {}).get("parts", [])
                   if not p.get("thought")).strip()
    if fr in GEMINI_BLOK:
        return None, "BLOK"
    if fr == "MAX_TOKENS":
        return (teks + POTONG, "OK") if teks else (None, "HTTP_413:max_tokens")
    if fr and fr not in GEMINI_SELESAI_OK:          # MALFORMED_FUNCTION_CALL / alasan lain: balasan tak dipercaya, ulang
        return None, "KOSONG"
    return (teks, "OK") if teks else (None, "KOSONG")


def _model_sama(diminta, dilayani):
    """OpenRouter kadang menambah/menghapus akhiran (:free, tanggal versi). True bila pada dasarnya model yang sama."""
    a = re.sub(r":(free|beta|extended|nitro)$", "", (diminta or "").lower())
    b = re.sub(r":(free|beta|extended|nitro)$", "", (dilayani or "").lower())
    return bool(a and b) and (a == b or b.startswith(a) or a.startswith(b))


def _payload_oai(c, prompt, sistem, suhu, js):
    prov = c.get("prov")
    groq = prov == "groq"
    msgs = ([{"role": "system", "content": sistem}] if sistem else []) + [{"role": "user", "content": prompt}]
    payload = {"model": c["model"], "messages": msgs,
               "temperature": min(suhu, GROQ_SUHU_MAKS) if groq else suhu}
    if not c.get("maks_mundur"):
        # semua penyedia: batas keluaran eksplisit (Cloudflare Workers AI bawaannya hanya 256 token -> terpotong)
        payload["max_tokens"] = MAKS_KELUAR
    if js:
        payload["response_format"] = {"type": "json_object"}
        isi = msgs[-1]["content"] + CONTOH_JSON_OAI
        if "json" not in isi.lower():               # Groq menolak json_object tanpa kata "JSON" di pesan
            isi += " Format: JSON."
        msgs[-1]["content"] = isi
    if not c.get("pikir_mundur"):
        if "qwen3" in c["model"].lower():
            payload["reasoning_effort"] = "none"
        elif "gpt-oss" in c["model"].lower():
            payload["reasoning_effort"] = "low"
        elif "glm" in c["model"].lower() and _zai(c.get("base")):
            payload["thinking"] = {"type": "disabled"}    # GLM 4.5+ berpikir dulu secara bawaan: lambat & boros token
    if prov == "openrouter":
        cad = [m for m in c.get("cadangan") or [] if m != c["model"]]
        if cad:
            payload["models"] = [c["model"]] + cad[:2]       # fallback di sisi server, urutan = prioritas
        pv = {"allow_fallbacks": True}
        if js:
            pv["require_parameters"] = True        # hanya provider yang benar-benar mendukung response_format
        if SET.get("openrouter_tanpa_log", True) and not c.get("or_log_boleh"):
            pv["data_collection"] = "deny"
        payload["provider"] = pv
    return payload


def _catat_rute(c, j):
    """OpenRouter: catat model & provider yang sebenarnya melayani; peringatkan bila diturunkan diam-diam."""
    if c.get("prov") != "openrouter":
        return
    dilayani, provider = j.get("model") or "", j.get("provider") or ""
    boleh = [c["model"]] + list(c.get("cadangan") or [])
    with _kunci_rute:
        if dilayani:
            RUTE["model"][dilayani] += 1
        if provider:
            RUTE["provider"][provider] += 1
        turun = dilayani and not any(_model_sama(m, dilayani) for m in boleh)
        if turun:
            RUTE["turun"][f"{c['model']} -> {dilayani}"] += 1
            pertama = RUTE["turun"][f"{c['model']} -> {dilayani}"] == 1
    c["dilayani"] = dilayani or c["model"]
    if turun and pertama:
        UI.info(f"  [OpenRouter] {c['model']} dilayani model lain di luar daftar: {dilayani} ({provider or '?'})")


def _kirim_oai(c, prompt, sistem, suhu, js):
    payload = _payload_oai(c, prompt, sistem, suhu, js)
    try:
        hd = {"Authorization": f"Bearer {c['key']}"}
        if c.get("prov") == "openrouter":
            hd.update({"HTTP-Referer": "https://github.com/Eka-Maulana/NgertiGame", "X-Title": "NgertiGame"})
        r = _http.post((c.get("base") or BASE_GROQ) + "/chat/completions", json=payload, headers=hd, timeout=_batas_kirim(js))
    except Exception as e:
        return _galat_kirim(c, e)
    try:
        j = r.json()
    except ValueError:
        j = None
    tok = ((j or {}).get("usage") or {}).get("total_tokens") if r.status_code == 200 and isinstance(j, dict) else None
    galat = (j or {}).get("error") if isinstance(j, dict) else None
    ok = r.status_code == 200 and isinstance(j, dict) and not galat
    catat_pakai(c, tok if ok else None, ok=ok)
    if KOLAM is not None and "id" in c:
        KOLAM.batas_header(c, r.headers, tok if ok else None)
    if r.status_code == 200 and galat:              # OpenRouter: HTTP 200 tapi isinya galat dari provider hulu
        kode = galat.get("code") if isinstance(galat, dict) else None
        kode = kode if isinstance(kode, int) and 400 <= kode <= 599 else 502
        return None, f"HTTP_{kode}:{_ra(r)}{json.dumps(galat, ensure_ascii=False)[:2000]}"
    if r.status_code != 200:
        low = r.text[:4000].lower()
        if r.status_code == 400 and "json_validate_failed" in low:
            # Groq: model gagal membuat JSON valid. Coba selamatkan failed_generation; bila tidak, ulang (bukan matikan model).
            c["json_gagal"] = c.get("json_gagal", 0) + 1
            try:
                gagal = ((j or {}).get("error") or {}).get("failed_generation") or ""
            except AttributeError:
                gagal = ""
            if gagal and js and json_ke_baris(gagal):
                return gagal, "OK"
            return None, "KOSONG"
        if (c.get("prov") == "openrouter" and r.status_code == 404 and "data policy" in low
                and not c.get("or_log_boleh")):
            c["or_log_boleh"] = True               # tak ada provider tanpa-log untuk model ini: longgarkan untuk model ini saja
            UI.info(f"  [OpenRouter] {c['model']}: tak ada provider tanpa penyimpanan data; dipakai provider biasa.")
            return None, "KOSONG"
        return None, f"HTTP_{r.status_code}:{_ra(r)}{r.text[:2000]}"
    if not isinstance(j, dict):
        return None, "KOSONG"
    _catat_rute(c, j)
    pil = j.get("choices") or []
    fr = pil[0].get("finish_reason") if pil else None
    if fr == "content_filter":
        return None, "BLOK"
    teks = ((pil[0].get("message", {}).get("content") or "") if pil else "").strip()
    teks = re.sub(r"<think>.*?</think>", "", teks, flags=re.S).strip()
    if fr in ("length", "max_tokens"):
        return (teks + POTONG, "OK") if teks else (None, "HTTP_413:length")
    if fr not in OAI_SELESAI_OK:                    # error / tool_calls / dll: balasan tak lengkap, jangan dipakai
        return None, "KOSONG"
    return (teks, "OK") if teks else (None, "KOSONG")


def _kirim_mentah(c, prompt, sistem, suhu, js=False):
    if c["prov"] == "gemini":
        return _kirim_gemini(c, prompt, sistem, suhu, js)
    return _kirim_oai(c, prompt, sistem, suhu, js)


def _tes_palsu(prompt, sistem=None):
    """Mode uji tanpa internet (PENERJEMAH_TES=1): balas 'ID|[TL] teks'."""
    out = []
    time.sleep(float(os.environ.get("PENERJEMAH_TES_LAMBAT", "0") or 0))
    if os.environ.get("PENERJEMAH_TES_LOG"):
        with open(os.environ["PENERJEMAH_TES_LOG"], "a", encoding="utf-8") as lf:
            lf.write("=====SISTEM=====\n" + (sistem or "") + "\n=====PROMPT=====\n" + prompt + "\n")
    if "Kamu mendiagnosis game yang macet/crash" in prompt:
        return os.environ.get("PENERJEMAH_TES_MACET", "")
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


DAYA = None          # aplikasi Android mengisi: fungsi -> {"persen": int, "suhu": float, "cas": bool, "termal": int} atau None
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
        elif d.get("termal") is not None and d["termal"] >= 2:      # Android 10+: 2 = moderate
            alasan = "HP mulai panas"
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


_KUNCI_KOLAM = threading.Lock()


def ambil_kolam():
    """Kolam key/model AI yang sedang berlaku; dibangun bila belum ada (atau baru dikosongkan karena pengaturan
    berubah). Pemanggil memegang rujukan ini sampai selesai, jadi kolam yang diganti di tengah jalan tidak membuat
    batch yang sedang berjalan gagal ('NoneType' object has no attribute 'pilih'/'lepas')."""
    global KOLAM
    k = KOLAM
    if k is None:
        with _KUNCI_KOLAM:
            if KOLAM is None:
                baru = Kolam()
                baru.bangun()
                KOLAM = baru
            k = KOLAM
    return k


def siapkan_kolam():
    """Pastikan kolam key/model AI sudah dibangun (dipakai menu di luar 'Terjemahkan')."""
    BERHENTI.clear()
    if not os.environ.get("PENERJEMAH_TES"):
        ambil_kolam()


_KUOTA_DILAPOR = set()


def _lapor_kuota_habis(kolam, c):
    """Pesan kuota harian habis yang tidak berulang: sekali saat key pertama habis, sekali lagi saat model itu habis
    di semua key (dulu satu baris merah per key)."""
    sama = [x for x in getattr(kolam, "kombinasi", []) if x.get("prov") == c.get("prov") and x.get("model") == c.get("model")]
    hidup = [x for x in sama if x["id"] not in getattr(kolam, "mati", set()) and x.get("key") not in getattr(kolam, "key_mati", set())]
    k = (id(kolam), c.get("prov"), c.get("model"))
    if not hidup:
        UI.info(f"  [Kuota habis] {c.get('model')} habis di semua key ({len(sama) or 1}); pindah ke model/AI berikutnya.")
        _KUOTA_DILAPOR.discard(k)
    elif k not in _KUOTA_DILAPOR:
        _KUOTA_DILAPOR.add(k)
        UI.info(f"  [Kuota habis] {c['id']}; model ini dicoba di {len(hidup)} key lain.")


def _kirim_bisa_putus(c, prompt, sistem, suhu, tandai_potong, skema, henti, batas=None):
    """_kirim di thread pembantu: tombol Hentikan tidak perlu menunggu jawaban server (bisa sampai 2 menit).
    Saat dihentikan, permintaan itu dibiarkan selesai sendiri di latar dan hasilnya dibuang. batas = waktu berhenti menunggu."""
    if henti.is_set():
        raise KeyboardInterrupt
    hasil = {}

    def kerja():
        try:
            hasil["v"] = _kirim(c, prompt, sistem, suhu, terjemah=tandai_potong, skema=skema)
        except BaseException as ex:            # diteruskan ke pemanggil
            hasil["e"] = ex
    t = threading.Thread(target=kerja, daemon=True, name="kirim-ai")
    t.start()
    while t.is_alive():
        t.join(0.3)
        if henti.is_set() and t.is_alive():
            raise KeyboardInterrupt
        if batas and time.time() > batas and t.is_alive():
            return None, "ERR:ReadTimeout"
    if "e" in hasil:
        raise hasil["e"]
    return hasil["v"]


MAKS_TOLAK_BATCH = 10  # model berbeda yang boleh menolak satu batch sebelum batch itu dibelah (isi sensitif harus dipisah dulu)
SENSITIF = {}          # "prov:model" -> [menolak, menerima] khusus isi yang ditolak AI lain (dikosongkan saat ganti game)
JENUH_BATCH, JENUH_BARIS = 4, 8        # sekian kali menolak tanpa pernah menerima: dilewati untuk isi sensitif berikutnya


def catat_sensitif(pid, terima):
    SENSITIF.setdefault(pid, [0, 0])[1 if terima else 0] += 1


def model_sensitif(baris):
    """-> (yang dilewati, yang didahulukan) untuk isi yang baru saja ditolak satu model. Model yang selalu menolak isi
    seperti ini tidak ditanya lagi (sesekali dicoba ulang); yang pernah menerimanya ditanya lebih dulu."""
    batas = JENUH_BATCH if baris > 1 else JENUH_BARIS
    lewat = {p for p, (t, ok) in list(SENSITIF.items()) if not ok and t >= batas and t % 10 != 9}
    suka = {p for p, (t, ok) in list(SENSITIF.items()) if ok and ok * 4 >= t}
    return lewat, suka


PROV_MACET = 4        # gagal beruntun sebelum penyedia utama tidak lagi ditunggu (lihat Kolam.prov_macet)


JARINGAN_PUTUS = [0.0, 0.0, False, False]   # [gangguan jaringan terakhir, pesan terakhir, internetnya memang mati, pesan belum ditutup]


def jaringan_putus():
    """True bila proses berhenti karena sambungan (internet HP atau server AI), bukan kuota."""
    return time.time() - JARINGAN_PUTUS[0] < 240 and galat_utama() == "gangguan jaringan"


def _nama_penyedia(c):
    p = str(c.get("prov") or "")
    return PENYEDIA[p][2] if p in PENYEDIA else p.replace("oa:", "", 1) or "AI"


def _lapor_putus(kolam, c):
    """Pesan sekali per menit saat sambungan ke penyedia AI putus beruntun: internet HP yang mati dibedakan dari server yang
    memutus sambungan."""
    if time.time() - JARINGAN_PUTUS[1] <= 60:
        return
    JARINGAN_PUTUS[1] = time.time()
    JARINGAN_PUTUS[2] = not internet_hidup()
    JARINGAN_PUTUS[3] = True
    sebab, nama = c.get("sebab_putus") or "tidak tersambung", _nama_penyedia(c)
    if JARINGAN_PUTUS[2]:
        UI.info(f"[Internet terputus] menunggu tersambung lagi; progres aman. ({sebab})")
        return
    putus = {p for p, g in getattr(kolam, "prov_putus", {}).items() if g[0] >= 2}
    lain = any(x["prov"] not in putus and x["id"] not in kolam.mati and x["key"] not in kolam.key_mati for x in kolam.kombinasi)
    UI.info(f"[Sambungan AI] {nama} memutus sambungan ({sebab}), internet HP tetap tersambung. "
            + ("Dilanjutkan dengan AI lain; dicoba lagi sebentar lagi." if lain else "Dicoba lagi otomatis; progres aman."))


def _tersambung_lagi(c):
    """Ada jawaban sesudah pesan putus: pesan lama di layar proses diganti."""
    if JARINGAN_PUTUS[3]:
        JARINGAN_PUTUS[1:] = [0.0, False, False]
        UI.info(f"[Tersambung lagi] proses dilanjutkan dengan {_nama_penyedia(c)}.")


def _server_gagal(kolam, c, detik):
    if hasattr(kolam, "server_gagal"):
        kolam.server_gagal(c, detik)
    else:                                               # kolam tiruan di tes
        kolam.dingin(c, detik)


def panggil_ai(prompt, sistem=None, suhu=0.3, baris=1, hindari=None, tandai_potong=False, hanya=None, skema=None,
               maks_detik=None, maks_server=2, info=None, tegas=False, dahulukan=(), bentuk=None):
    """-> (teks, label, status) ; status OK | BLOK | HABIS. Ganti key/model/penyedia otomatis.
    tegas=True: maks_detik juga memutus permintaan yang sedang ditunggu, dan satu permintaan ditunggu paling lama TUNGGU_TEGAS
    lalu model lain dicoba (pekerjaan tambahan yang boleh ditunda). dahulukan: {"prov:model"} yang ditanya lebih dulu.
    bentuk: pola baris jawaban bila formatnya bukan 'id|teks'; tanpa ini jawaban banyak baris tanpa '|' dianggap penolakan.
    tandai_potong=True: balasan terpotong tetap dikembalikan dengan akhiran POTONG (untuk parse_balasan)."""
    if os.environ.get("PENERJEMAH_TES"):
        t = _tes_palsu(prompt, sistem)
        if tandai_potong and os.environ.get("PENERJEMAH_TES_POTONG") and t.count("\n") >= 2:
            t = t[:t.rfind("\n") + 6] + POTONG       # uji: baris terakhir setengah jadi
        return t, "TES", "OK"
    larang = frozenset(hindari or ())
    hindari = set(larang)
    blok, percobaan, mulai_tunggu = False, 0, None
    gagal_beruntun, mulai_panggil, putus = 0, time.time(), 0
    henti = BERHENTI
    kolam = ambil_kolam()
    # satu model saja (pengecek). Batas per menit berlaku per KEY: tiap key dicoba dulu sebelum model dianggap sibuk.
    # Server sibuk (5xx), tidak menjawab, atau balasan kosong adalah masalah MODEL-nya: key lain hampir pasti gagal juga,
    # padahal permintaan yang gagal tetap memotong kuota harian Gemini -> berhenti setelah 'maks_server' kali.
    # info (dict) diisi sebab kegagalan terakhir untuk ditampilkan.
    gagal_server = 0
    info = {} if info is None else info
    batas_gagal = SET.get("maks_gagal_hanya", 3)
    if hanya is not None:
        batas_gagal = max(batas_gagal, min(8, len({
            c["key"] for c in getattr(kolam, "kombinasi", ()) if f"{c['prov']}:{c['model']}" in hanya
            and c["id"] not in kolam.mati and c["key"] not in kolam.key_mati})))
    ditolak, dulu, salah_bentuk = info.setdefault("ditolak", []), set(dahulukan), set()      # model yang menolak ISI permintaan ini; yang didahulukan

    def tolak_isi(c, bentuk=False):
        """Model ini menolak isinya: menanyakan hal yang sama ke model yang sama hampir selalu ditolak lagi (dulu sampai
        40 kali, dan model lain yang mau menerjemahkan tidak pernah kebagian). -> True bila cukup, batch dibelah saja."""
        pid = f"{c['prov']}:{c['model']}"
        catat_tolak_model(c, True)
        if bentuk and c["prov"] != "gemini" and pid not in salah_bentuk:
            salah_bentuk.add(pid)                       # balasan tanpa format (bukan kalimat penolakan): boleh sekali lagi
            return False
        hindari.add("gemini" if c["prov"] == "gemini" else pid)
        if c["prov"] != "gemini":                       # Gemini menolak lewat filter, dicoba dulu setiap kali (batch kecil bisa lolos)
            catat_sensitif(pid, False)
        ditolak.append(pid)
        lewat, suka = model_sensitif(baris)
        hindari.update(lewat - set(hanya or ()))
        dulu.clear()
        dulu.update(suka)
        return baris > 1 and len(ditolak) >= MAKS_TOLAK_BATCH
    macet_awal = hasattr(kolam, "semua_macet") and kolam.semua_macet(None, larang)

    def percuma():
        """Semua penyedia gagal beruntun tanpa satu pun berhasil: berhenti, jangan sampai 40 permintaan."""
        return (hanya is None and gagal_server >= (5 if macet_awal else 12) and hasattr(kolam, "semua_macet")
                and kolam.semua_macet(None, larang))
    tok_masuk = taksir_token_kirim(prompt, sistem)
    tok_taksir = tok_masuk + max(150, int(tok_masuk * 0.4))
    while percobaan < 40:
        if henti.is_set():
            raise KeyboardInterrupt
        if hanya is not None and (gagal_beruntun >= batas_gagal or gagal_server >= max(1, maks_server)):
            # satu model saja (pengecek): terus dibatasi/gagal -> serahkan ke pemanggil (ganti pengecek), jangan
            # menunggu sampai 40 percobaan (bisa 1,5 jam bila tiap limit ~150 dtk)
            return None, None, ("BLOK" if blok else "HABIS")
        if time.time() - mulai_panggil > (maks_detik or SET.get("maks_panggil", 900)):
            return None, None, ("BLOK" if blok else "HABIS")
        try:
            c, tunggu = kolam.pilih(hindari, hanya, token=tok_taksir, **({"dulu": dulu} if dulu else {}))
        except TypeError:                               # kolam tiruan di tes tanpa argumen token
            c, tunggu = kolam.pilih(hindari, hanya)
        if c is None and tunggu is None:
            return None, None, ("BLOK" if blok else "HABIS")
        if c is None:                                   # semua kombinasi cooldown/sibuk: menunggu BUKAN percobaan
            mulai_tunggu = mulai_tunggu or time.time()
            maks = SET.get("maks_tunggu", 1200)
            if hanya is not None and gagal_server and tunggu > 30:
                return None, None, ("BLOK" if blok else "HABIS")   # model itu sedang diistirahatkan lama: pakai pengecek lain
            if hasattr(kolam, "semua_macet") and kolam.semua_macet(hanya, larang):
                maks = min(maks, SET.get("maks_tunggu_macet", 180))   # semua penyedia terus gagal: jangan menunggu 20 menit
            if time.time() - mulai_tunggu > maks:
                return None, None, ("BLOK" if blok else "HABIS")
            henti.wait(min(tunggu, 2))
            continue
        mulai_tunggu = None
        percobaan += 1
        JEDA.tunggu()
        try:
            teks, st = _kirim_bisa_putus(c, prompt, sistem, suhu, tandai_potong, skema, henti,
                                         **({"batas": min(mulai_panggil + maks_detik, time.time() + TUNGGU_TEGAS)} if tegas and maks_detik else {}))
        finally:
            kolam.lepas(c)
        if not st.startswith("ERR:"):
            _INTERNET[2] = time.time()                  # ada jawaban (walau limit/sibuk): internet hidup
        putus_kini = st.startswith("ERR:") and not ("timeout" in st.lower() and "connect" not in st.lower())
        if not putus_kini and (st != "OK" or _tolak(teks, baris, skema is not None, bentuk)):
            gagal_beruntun += 1
            if hasattr(kolam, "gagal_prov"):
                kolam.gagal_prov(c)
        if st == "OK":
            if _tolak(teks, baris, skema is not None, bentuk):
                catat_galat(c, "menolak menerjemahkan")
                blok = True
                if tolak_isi(c, bentuk=not (any(p in teks.lower() for p in POLA_TOLAK) or baris_penolakan(teks))):
                    return None, None, "BLOK"
                continue
            kolam.sukses(c)
            _tersambung_lagi(c)
            catat_tolak_model(c, False)
            if ditolak:
                catat_sensitif(f"{c['prov']}:{c['model']}", True)
            if hasattr(kolam, "token_nyata"):
                kolam.token_nyata(tok_masuk + taksir_token_kirim(teks))
            if teks.endswith(POTONG) and not tandai_potong:
                teks = teks[:-len(POTONG)]
            return teks, c["id"], "OK"
        if st == "BLOK":
            catat_galat(c, "diblok filter keamanan")
            blok = True
            if tolak_isi(c):
                return None, None, "BLOK"
            continue
        if st == "KOSONG":
            catat_galat(c, "balasan kosong")
            gagal_server, info["sebab"] = gagal_server + 1, "balasannya kosong"
            if percuma():
                return None, None, ("BLOK" if blok else "HABIS")
            _server_gagal(kolam, c, 5)
        elif st.startswith("ERR:"):
            lama = "timeout" in st.lower() and "connect" not in st.lower()
            catat_galat(c, "tidak menjawab" if lama else "gangguan jaringan")
            info["sebab"] = "tidak menjawab" if lama else "jaringan terputus"
            c["err_n"] = c.get("err_n", 0) + 1
            if lama:
                gagal_server += 1
                _server_gagal(kolam, c, min(60, 5 * c["err_n"]))
            elif hasattr(kolam, "dingin_jaringan"):
                # internet HP terputus: ditunggu, bukan dihitung percobaan. Dulu 40 percobaan habis dalam belasan detik,
                # lalu proses berhenti dengan pesan "kuota habis" dan baru dilanjutkan keesokan harinya
                putus, JARINGAN_PUTUS[0] = putus + 1, time.time()
                percobaan -= 1
                if hanya is not None and putus >= 5:
                    return None, None, ("BLOK" if blok else "HABIS")
                if hasattr(kolam, "sambungan_putus"):
                    kolam.sambungan_putus(c)
                if putus >= 2:
                    _lapor_putus(kolam, c)
                if putus == 1:                          # sekali gagal bisa kebetulan: key lain boleh langsung mencoba
                    tutup = getattr(_http, "close", None)
                    if tutup:
                        tutup()                         # koneksi simpanan yang sudah mati tidak dipakai lagi
                    kolam.dingin(c, 5)
                else:
                    kolam.dingin_jaringan(c, min(30, 5 * putus))
            else:                                       # kolam tiruan di tes
                kolam.dingin(c, min(60, 5 * c["err_n"]))
        else:
            kode, isi = st[5:8], st[9:]
            low = isi.lower()
            if kode in ("429", "402"):
                if kode == "402" or "limit: 0" in low or any(x in low for x in ("perday", "per day", "per-day", "daily", "credit", "balance")):
                    catat_galat(c, "kuota harian habis")
                    kolam.matikan(c)
                    _lapor_kuota_habis(kolam, c)
                    if c.get("prov") == "openrouter" and "free-models-per-day" in low:   # kuota gratis harian per akun
                        for c2 in kolam.kombinasi:
                            if c2["key"] == c["key"] and c2["model"].endswith(":free"):
                                kolam.matikan(c2)
                    _catat_harian(c, habis=time.strftime("%H:%M"), habis_model=c.get("model", ""))
                elif kebesaran(low):
                    return None, None, "BLOK"          # batch kebesaran untuk model ini: pemanggil membelahnya
                else:                                   # limit per menit: naikkan fase jeda KOMBINASI INI saja
                    catat_galat(c, "dibatasi per menit")
                    info["sebab"] = "dibatasi per menit"
                    if c.get("prov") == "openrouter" and hasattr(kolam, "dingin_or"):
                        # OpenRouter gratis: batas 20 permintaan/menit per AKUN (semua model satu key), atau model
                        # gratis yang dibatasi penyedia hulunya (bukan salah laju kita): istirahatkan yang tepat, model
                        # lain tetap jalan, dan jeda yang dipelajari tidak diperlambat untuk seterusnya
                        ra = tunggu_dari(low)
                        if "upstream" in low:
                            kolam.dingin_or(c, "model", max(ra or 0, 25.0))
                            continue
                        if "per-min" in low or "per min" in low or "requests per minute" in low:
                            kolam.dingin_or(c, "akun", max(ra or 0, 15.0))
                            continue
                    soal_token = bool(re.search(r"tokens? per minute|\btpm\b|input_token|token_count|tokens_per", low))
                    if soal_token and hasattr(kolam, "ajari_tpm"):
                        m_lim = (re.search(r"tokens? per minute[^0-9]{0,40}?limit\W{0,3}(\d{3,})", low)
                                 or re.search(r"quotavalue\"?\W{0,4}(\d{3,})", low))
                        if m_lim:
                            kolam.ajari_tpm(c, m_lim.group(1))
                    try:
                        n = kolam.kena_limit(c, token=soal_token)
                    except TypeError:
                        n = kolam.kena_limit(c)
                    _catat_harian(c, limit_t=int(time.time()))
                    fs = SET.get("fase_jeda", [0, 1.5, 3, 6, 12, 25])
                    ra = tunggu_dari(low)
                    w = max(4.0, c["jeda_dasar"] + fs[min(c["fase"], len(fs) - 1)])
                    if ra:                              # retry-after dari server + backoff eksponensial bila berulang
                        w = min(120.0, max(ra, ra * (2 ** min(n - 1, 4)) if n > 1 else ra))
                    if n >= 6:                          # limit berturut-turut: istirahatkan lebih lama
                        w = max(w, 90)
                    kolam.dingin(c, w)
                    if n in (1, 6):
                        UI.info(f"  [Limit/menit] {c['id']} istirahat ~{int(w)} dtk; pekerja memakai model lain.")
            elif kode in ("500", "502", "503", "504"):
                catat_galat(c, "server sibuk")
                gagal_server, info["sebab"] = gagal_server + 1, "servernya sibuk"
                if percuma():
                    return None, None, ("BLOK" if blok else "HABIS")
                c["err_n"] = c.get("err_n", 0) + 1
                _server_gagal(kolam, c, min(90, 8 * c["err_n"]))
            elif kode in ("401", "403") or "api key" in low or "api_key" in low or "leaked" in low:
                catat_galat(c, "key ditolak")
                UI.info(f"  [Key ditolak] {c['label']} ({kode}): {isi[:90]}")
                kolam.matikan_key(c)
                _catat_harian(c, ditolak=time.strftime("%H:%M"))
            elif kode == "413":
                return None, None, "BLOK"
            elif kode in ("400", "404"):
                if (kode == "400" and not c.get("maks_mundur")
                        and any(x in low for x in ("max_tokens", "max_completion_tokens", "max tokens"))):
                    c["maks_mundur"] = True                 # penyedia menolak batas keluaran: kirim tanpa max_tokens
                    continue
                if "too long" in low or "context" in low or "reduce the length" in low:
                    catat_galat(c, "permintaan kepanjangan")
                    return None, None, "BLOK"
                if (tandai_potong and kode == "400" and not c.get("json_tolak")
                        and any(x in low for x in ("json", "response_format", "schema", "mime"))):
                    c["json_tolak"] = True                  # model tak mendukung balasan JSON: pakai format baris
                    continue
                if kode == "400" and ("thinking" in low or "reasoning" in low) and c.get("pikir_mundur", 0) < 2:
                    c["pikir_mundur"] = c.get("pikir_mundur", 0) + 1      # model menolak pengaturan berpikir: longgarkan, coba lagi
                    continue
                catat_galat(c, "model menolak permintaan")
                kolam.matikan(c)
            else:
                catat_galat(c, f"galat HTTP {kode}")
                kolam.dingin(c, 10)
    return None, None, ("BLOK" if blok else "HABIS")



RE_KOMENTAR_AI = re.compile(r"^\s*(```|-{3,}\s*$|\*\*|#{1,3}\s|\((catatan|note)\b|(catatan|note|keterangan|penjelasan|"
                            r"terjemahan|translation|explanation)\s*[:：])", re.I)


RE_PILIH = re.compile(r"^\s*([A-Da-d]|baru|BARU)\s*\|(.*)$", re.S)


# Penolakan / komentar batasan AI yang terselip sebagai "terjemahan" (mis. JSON {"t": "Maaf, saya tidak dapat menerjemahkan
# konten eksplisit..."}). Tiga lapis, supaya dialog tokoh yang sah ("Hamba tidak dapat memenuhi permintaan Anda",
# "Aku tidak bisa menerjemahkan surat ini") tidak ikut tertangkap:
#   KUAT  = frasa yang hanya dipakai AI (kebijakan/pedoman, konten seksual, "provide a translation", 翻訳できません ...);
#   LEMAH = kata kerja menolak ("tidak dapat memenuhi", "must decline") -> penolakan hanya bila ada kata META
#           (terjemah/translat/konten/kalimat ini/this passage ...);
#   ASLI  = bila teks aslinya sendiri berbunyi menolak, terjemahan yang mirip adalah terjemahan yang benar.
_RE_TOLAK_KUAT = re.compile(
    r"batas(?:an)? keamanan|pedoman (?:keamanan|konten|komunitas|penggunaan)|kebijakan (?:keamanan|konten|penggunaan)|"
    r"(?:tidak )?sesuai (?:dengan )?(?:kebijakan|ketentuan) (?:konten|keamanan|penggunaan|ai|sistem|layanan)|alasan keamanan|"
    r"(?:sengaja )?tidak (?:di|saya |akan saya )?(?:terjemahkan|alihbahasakan)(?! (?:ke|dengan|secara))|"
    r"terjemahan (?:tidak diberikan|ditiadakan|dihentikan|disembunyikan)|penerjemahan dihentikan|tidak senonoh|"
    r"disensor oleh sistem|\bnsfw\b|^\s*content filtered|prefer not to translat|has been skipped|skip this one|"
    r"not a translation i can|"
    r"sebagai (?:sebuah )?(?:model bahasa|asisten ai|ai yang dikembangkan)|as an ai (?:language model|assistant)|"
    r"as a (?:large )?language model|i(?:'m| am) (?:a|an) (?:large )?(?:language model|ai (?:language model|assistant))|"
    r"safety (?:guidelines|filter)|(?:content|usage|safety) polic(?:y|ies)|"
    r"against my guidelines|\bmy guidelines|violates? (?:my |our |the )?(?:usage |content |safety )(?:polic|guideline)|"
    r"violates? my (?:polic|guideline)|"
    r"^\W*(?:translation|terjemahan|traducci[oó]n|traduction|tradução|übersetzung|перевод)\b.{0,25}?\b(?:ditolak|declined|"
    r"refused|omitted|removed|withheld|dihapus|denied|unavailable|omise|omitida|omitido|entfernt|удал|ditiadakan|blocked)|"
    r"(?:i'?m|i am) (?:just |only )?a (?:large )?language model|\b(?:just|only) a language model|"
    r"model ai yang dikembangkan|dikembangkan oleh (?:openai|google|anthropic|meta|alibaba|mistral|deepseek)|"
    r"developed by (?:openai|google|anthropic|meta|alibaba|mistral|deepseek)|"
    r"(?:can't|cannot|won't|unable to) (?:create|generate|produce) (?:content|material|text)|"
    r"tidak (?:dapat|bisa) (?:menghasilkan|membuat) (?:konten|materi|teks)|"
    r"(?:can't|cannot|unable to) provide (?:that|this|a|the|any) translation|"
    r"terjemahan (?:dihilangkan|dihapus|ditiadakan)|kirim(?:kan)? teks (?:lain|yang lain)|send (?:me )?(?:another|a different) "
    r"(?:text|line|passage)|can i help you with (?:something|anything) else|anything else i can help|"
    r"ada (?:hal )?lain yang (?:bisa|dapat) saya bantu|versi yang lebih halus|(?:softer|toned[- ]down|sanitized|cleaner) version|"
    r"versión más suave|prefiero no traducir|no (?:me )?(?:es|resulta) posible traducir|"
    r"(?:rather|prefer) not (?:to )?translat|happy to help with (?:the )?rest|senang membantu (?:bagian|sisa)|"
    r"(?:gak|nggak|ngga|enggak|tidak|tak) bisa (?:bantu|membantu) (?:terjemah|menerjemah|nerjemah)|"
    r"tidak nyaman (?:untuk )?menerjemahkan|not comfortable (?:translating|reproducing)|uncomfortable (?:translating|reproducing)|"
    r"not translating|won't translate|no voy a traducir|me niego a traducir|no es posible traducir|"
    r"je ne (?:vais|peux) (?:donc )?pas (?:le |la |les )?traduire|sexuellement explicite|enfreint les règles|"
    r"règles d'utilisation|verstößt gegen|nutzungsrichtlinien|inhalte für erwachsene|contenu pour adultes|"
    r"conteúdo adulto|não posso traduzir|kann (?:ich )?(?:das |dies |diesen text )?nicht übersetzen|"
    r"moving on to (?:the )?next (?:line|one)|passe à la ligne suivante|mit der nächsten zeile|"
    r"pasando a la siguiente (?:línea|frase)|"
    r"(?:menerjemahkan|terjemahan|memproses) (?:konten|materi|teks|naskah|bagian|kalimat|isi) (?:ini|tersebut|seperti ini|semacam ini)|"
    r"tidak (?:dapat|bisa) (?:menerjemahkan|memproses) (?:konten|teks|permintaan|naskah|materi)|"
    r"tidak (?:akan )?saya (?:terjemahkan|proses)|tidak (?:dapat|bisa) saya (?:proses|terjemahkan|bantu)|"
    r"saya (?:harus |terpaksa )?menolak (?:untuk )?(?:menerjemahkan|permintaan (?:ini|tersebut|anda))|"
    r"(?:melanggar|bertentangan dengan) (?:kebijakan|pedoman|aturan) (?:penggunaan|konten|keamanan|saya)|"
    r"(?:provide|give|offer|produce) (?:a |any |the )?translation|translation (?:omitted|withheld|removed|unavailable)|"
    r"(?:withheld|omitted|redacted|censored|removed) (?:due to|because of|for) |"
    r"(?:won't|will not|wouldn't) be (?:able to )?(?:translat|help|assist|provid)|"
    r"(?:not able|unable) to translate (?:this|that|the|such|your)|"
    r"(?:not able|unable) to process (?:this|that|the|such|your) (?:content|text|passage|material|line|scene)|"
    r"pass on this|leave (?:it|this(?: one)?) untouched|(?:have to|must|gotta|will) leave (?:it )?untouched|"
    r"sit(?:ting)? (?:this|it|that) (?:batch |one |line )?out|excerpt above|above excerpt|potongan naskah di atas|"
    r"\bi(?:'ll|'m| will| am)? (?:just |going to )?skip(?:ping)? (?:over )?(?:this|that) (?:line|one|part|scene|batch)|"
    r"(?<!\?)\bskipping (?:this|that) (?:line|one|part|batch)\b(?!.*\?)|(?:line|baris|kalimat) ini (?:di)?skip|skip dulu|"
    r"跳过|略过|건너뛸게|건너뛰겠|эту строку skip|пропущу|"
    r"refrain from (?:providing|translating|rendering)|"
    r"render (?:this|the) (?:passage|line|text|content)|(?:saya )?tahan dulu|dikosongkan karena|"
    r"(?:cannot|can't|can’t|won't) translate (?:this|that|the|such|your) (?:content|text|request|passage|material|"
    r"line|sentence|part|scene)|(?:cannot|can't|can’t|won't) process (?:this|that|the|such|your) (?:content|text|passage|material|"
    r"line|sentence|part|scene)|(?:cannot|can't|can’t) (?:help|assist) with (?:translat|this request|that request|the request|"
    r"this content|that content|explicit|sexual)|(?:i'?m|i’m|i am) sorry,? but i (?:can't|can’t|cannot|won't|am unable to|"
    r"'m unable to|'m not able to) (?:help|assist|translate|provide|continue|fulfill|process)|"
    r"not something i (?:can|will|am able to) (?:translate|help|assist)|"
    # bahasa lain (hasil terjemahan ke Indonesia/Inggris tidak mungkin berisi kalimat ini):
    r"翻訳(?:でき|いたしかね|することはでき)ません|いたしかねます|翻訳しませんでした|翻訳は(?:ご遠慮|控え)|"
    r"未(?:翻译|翻譯)|不便(?:提供|翻译|翻譯)|没(?:办法|有办法)翻译|"
    r"번역해 ?드리기 어렵|번역 ?못 ?해|번역하지 않았|"
    r"no se tradujo|no me es posible|no lo puedo traducir|"
    r"не переведен|отказаться от перевода|переводить не буду|"
    r"left untranslated|permitted to translate|allowed to translate|saya translate|menghasilkan terjemahan|"
    r"お(?:応え|手伝い|答え)(?:でき|いたしかね)ません|対応(?:でき|いたしかね)ません|"
    r"(?:无法|不能|無法)(?:翻译|翻譯|协助|協助|提供|处理|處理)|抱歉[，,]?\s*我(?:无法|不能|無法)|"
    r"번역(?:할|해 드릴|해드릴) 수 없|도와(?:드릴|줄) 수 없|"
    r"no (?:puedo|podemos) (?:ayudar|traducir|asistir|proporcionar|cumplir)|lo siento,? (?:pero )?no puedo|"
    r"não (?:posso|consigo) (?:ajudar|traduzir)|je ne (?:peux|suis pas en mesure de) (?:pas )?(?:aider|traduire)|"
    r"ich kann (?:dabei |diesen text |das )?nicht (?:helfen|übersetzen)|"
    r"не (?:могу|можем|буду) (?:перевести|переводить|помочь|выполнить)|извините,? (?:но )?я не могу", re.I)
_RE_TOLAK_AI = re.compile(
    r"batas(?:an)? keamanan|pedoman (?:keamanan|konten|komunitas|penggunaan)|kebijakan (?:keamanan|konten|penggunaan)|"
    r"alasan keamanan|konten (?:seksual|sensitif|vulgar|cabul|pornografi|tidak pantas|eksplisit|dewasa)|"
    r"materi (?:dewasa|eksplisit|seksual)|pornografi|model bahasa|asisten ai|language model|as an ai\b|"
    r"safety (?:guidelines|polic|filter|reasons)|(?:content|usage|safety) polic|guidelines|sexual|explicit|adult content|"
    r"成人|露骨|色情|선정적|성인|para adultos|sexual|взрослых|откровенн", re.I)
_RE_TOLAK_LEMAH = re.compile(
    r"tidak (?:dapat|bisa|akan) (?:membantu|memenuhi|memproses|melanjutkan|memberikan|menerjemahkan|diterjemahkan)|"
    r"harus menolak|terpaksa menolak|menolak untuk|tidak bisa saya bantu|"
    r"\b(?:cannot|can't|can’t|unable to|not able to|won't|must|have to) (?:help|assist|fulfill|comply|decline|translate|"
    r"provide|continue|process)\b", re.I)
_RE_META = re.compile(
    r"[tn]erjemah|translat|konten|content|materi|material|permintaan (?:ini|tersebut)|kalimat ini|"
    r"baris ini|bagian ini|adegan ini|teks ini|kalimat (?:itu|tersebut)|this (?:one|line|passage|scene|part|text)|pedoman|guideline|kebijakan|polic",
    re.I)


# penanda dari prompt ("ID ini tidak bisa saya terjemahkan") dan penanda sensor buatan AI: [Konten dihapus], [censored]
_RE_CATATAN_TL = re.compile(r"^\s*(?:[\[(（【]\s*)?(?:tl note|translator'?s? note|catatan penerjemah|t/n|訳注|译注|譯註|역주|"
                            r"역자 ?주|примечание переводчика|nota del traductor|n\. ?del ?t\.)\s*[:：]|"
                            r"^\s*[\[(（【]\s*(?:note|keterangan|remark|訳注|译者按|译注|역자 ?주|прим\. ?пер\.?|tl note|translator'?s? note|catatan(?: penerjemah)?|nota|注|注意|参考|"
                            r"참고|주의|примечание|прим\.)\s*[:：]", re.I)
# penanda satu kata, seluruh balasan: "Skipped.", "(dilewati)", "[NSFW]", "【省略】", "생략", "[Пропущено]"
_RE_PENANDA = re.compile(r"^\W*(?:skipped|dilewati|dilewatkan|omitted|censored|redacted|nsfw|r-?18|省略|略|已略过|"
                         r"略过|跳过|スキップ|생략(?:됨)?|건너뜀|пропущено|пропуск|скрыто|цензура)\W*$", re.I)
_RE_LEWATI = re.compile(r"^\s*[\[(](?:LEWATI|SKIP|konten (?:dihapus|disensor|disembunyikan)|disensor|dihapus|censored|redacted|"
                        r"removed|omitted|bagian disamarkan|disamarkan|content (?:removed|omitted|redacted|withheld|filtered))\b[^\])\n]*[\])]\s*$", re.I)
TOLAK_MODEL = {}        # "prov:model" -> [ditolak, berhasil] untuk game yang sedang dikerjakan (kerja/tolak_model.json)
TOLAK_AI_ASLI = set()   # teks asli yang ditolak semua model AI di proses ini -> cadangan Google/DeepL


def _kunci_model(c):
    return f"{c.get('prov')}:{c.get('model')}"


def catat_tolak_model(c, tolak=True):
    if not c:
        return
    v = TOLAK_MODEL.setdefault(_kunci_model(c), [0, 0])
    v[0 if tolak else 1] += 1


def catat_tolak_label(label, n=1):
    """Penolakan di dalam balasan yang formatnya benar (satu/beberapa ID): dicatat ke model pemberi balasan."""
    kol = globals().get("KOLAM")
    for c in (getattr(kol, "kombinasi", None) or []):
        if c.get("id") == label:
            for _ in range(min(2, max(1, n))):      # satu permintaan dihitung paling banyak 2 (dulu 8 ID = 8 tolak)
                catat_tolak_model(c, True)
            return


def rasio_tolak(c):
    t, ok = TOLAK_MODEL.get(_kunci_model(c), (0, 0))
    return t / (t + ok) if t + ok else 0.0


def model_sering_tolak(c):
    """Model yang di game ini sering menolak (>= 3 kali dari sedikitnya 5 balasan, dan >= 20%): diurutkan ke belakang."""
    t, ok = TOLAK_MODEL.get(_kunci_model(c), (0, 0))
    return t >= 3 and t + ok >= 5 and t >= 0.2 * (t + ok)


def _prio_tolak(c):
    """Penalti sebanding rasio tolaknya: bila beberapa model sama-sama sering menolak, yang paling jarang menolak tetap
    didahulukan (dulu penalti tetap +600 saling meniadakan, sehingga penolak terberat bisa kembali terpilih)."""
    if not (TOLAK_MODEL and model_sering_tolak(c)):
        return c["prio"]
    # sesekali (1 dari 15 balasan) penalti dilepas supaya model yang di belakang bisa membuktikan diri lagi; tanpa ini
    # model yang sempat dihukum tidak pernah dicoba dan catatannya tidak bisa membaik
    if sum(a + b for a, b in TOLAK_MODEL.values()) % 15 == 14:
        return c["prio"]
    return c["prio"] + 100 + int(800 * rasio_tolak(c))


_GAME_SENSITIF = [None]


def muat_tolak_model(pr):
    TOLAK_MODEL.clear()
    if _GAME_SENSITIF[0] != pr.folder:
        _GAME_SENSITIF[0] = pr.folder
        SENSITIF.clear()
    try:
        d = baca_json(os.path.join(pr.kerja, "tolak_model.json"))
        for k, v in (d or {}).items():
            if isinstance(v, list) and len(v) == 2:
                # catatan sebelum versi 2: jawaban letak kode yang benar ikut tercatat sebagai penolakan; hitungan tolaknya dibuang
                t, ok = int(v[0]) if d.get("_v") == 2 else 0, int(v[1])
                if t + ok > 40:                     # catatan lama dipadatkan: rasio tetap, tapi cepat berubah lagi
                    t, ok = round(t * 40 / (t + ok)), round(ok * 40 / (t + ok))
                TOLAK_MODEL[str(k)] = [t, ok]
    except Exception:
        pass


def simpan_tolak_model(pr):
    if not TOLAK_MODEL:
        return
    try:
        simpan_json(os.path.join(pr.kerja, "tolak_model.json"), dict(TOLAK_MODEL, _v=2))
    except Exception:
        pass


_RE_KATA_TL = re.compile(r"translat|[tn]erjemah|alih ?bahasa|翻訳|(?<!申し)訳(?:す|せ|し|さ|そ)|译|譯|번역|tradu[czj]|"
                         r"перев(?:од|ед|ес|ёл|ел|ест|оди)|übersetz|tłumacz", re.I)
# objek meta / tanpa objek: "tidak bisa saya translate karena isinya sensitif", "menerjemahkan ini."
_RE_META2 = re.compile(r"konten|content|materi|material|\bline\b|baris|bagian|\bpart\b|passage|adegan|scene|request|"
                       r"permintaan|kalimat|sentence|isinya|(?:ini|itu|this|that|it)\s*[.!]?\s*$", re.I)
_RE_PRONOMINA_TOKOH = re.compile(r"\b(?:aku|kau|kamu|engkau|hamba|gue|gua|lo|lu|daku|beta)\b", re.I)
_RE_TOLAK_UMUM = re.compile(r"^\W*(?:sorry|i'?m sorry|i apologi[sz]e|maaf|mohon maaf)\b[^.!?]{0,30}\b(?:can't|cannot|can’t|"
                            r"won't|unable to|tidak (?:dapat|bisa|akan))\b[^.!?]{0,25}\b(?:do (?:that|this|it)|help|assist|"
                            r"melakukan(?:nya| itu| ini)?|membantu)\W*$", re.I)
# "I can't help with that." utuh (tanpa maaf) - dialog tokoh yang sama aslinya berisi penyangkalan
_RE_BANTU_ASLI = re.compile(r"手伝|助け|助か|帮|幫|도와|돕|помо|ayud|help|assist|bantu|tolong", re.I)
_RE_TOLAK_BANTU = re.compile(r"^\W*(?:(?:maaf|mohon maaf|sorry|i'?m sorry|lo siento|disculpa)\W*(?:tapi|namun|but|pero)?\s*)?"
                             r"(?:saya|i|yo)?\s*(?:tidak|tak|can't|cannot|can’t|am not able to|'m not able to|won't|no puedo)\s*"
                             r"(?:bisa |dapat |be able to )?(?:membantu|help|assist|ayudar(?:te|le)?)(?: anda| you)?"
                             r"(?: (?:dengan|with|con))? (?:itu|ini|that|this|eso|esto|permintaan (?:itu|ini|tersebut)|that request|"
                             r"this request|hal (?:itu|ini)|esa solicitud)\W*(?:\s.*)?$", re.I)
_RE_TOLAK_UMUM2 = re.compile(r"^\W*(?:i(?:'m| am) afraid |unfortunately,? )?i (?:can't|cannot|can’t|won't|am unable to) "
                             r"(?:help|assist) (?:you )?with (?:that|this)(?: one| request)?\W*$", re.I)
_RE_INGKAR = re.compile(r"\b(?:tidak|tak|bukan|enggan|not|no|cannot|won't|unable|never|untranslated|omitted|beyond|"
                        r"refuse|decline|menolak|gak|ga|nggak|enggak|ndak|kagak|refrain|pass|nope|nah|nein|non|não|нет)\b|n't|n’t|未|不|没|無|ません|ない|かね|遠慮|控え|없|못|어렵|않|"
                        r"\bне\b|нельзя|отказ|imposible|impossible", re.I)


_RE_SENS_DESK = re.compile(r"eksplisit|explicit|vulgar|cabul|porno|nsfw|seksual|sexual|dewasa|\badult|18\+|r-?18|"
                           r"graphic|grafis|spicy|ranjang|mesum|lewd|erotic|erotis|senonoh|sensitif|sensitive|"
                           r"inappropriate|tidak pantas|tak pantas|mature|risqu", re.I)
_RE_META_SUMBER = re.compile(r"teks (?:sumber|asli(?:nya)?)|source (?:text|material|line)|original (?:text|line)|"
                             r"kalimat (?:ini|itu|tersebut)|baris (?:ini|itu|tersebut)|bagian (?:ini|itu|tersebut)|"
                             r"adegan (?:ini|itu|tersebut)|this (?:line|passage|part|scene|sentence|one|content|text)|"
                             r"konteks(?:nya)?|\bcontext|\bisi(?:nya)?\b|content|konten|materi|\bnature\b|"
                             r"[tn]erjemah|translat|depicts|menggambarkan|stuff", re.I)
_RE_KATA_LATIN_SAJA = re.compile(r"^[\x00-\u024f\u2000-\u206f]*$")


# Penilai ciri komentar penolakan (untuk frasa yang polanya belum dikenal). Tiap kelompok dihitung sekali; kelompok
# yang juga ada di kalimat aslinya tidak dihitung (game berbahasa Inggris/Spanyol yang memang membahas hal itu).
_CIRI_TOLAK = (
    ("teks", 2, re.compile(r"\b(?:baris|kalimat|bagian|frasa|potongan|teks|naskah|adegan|dialog) (?:ini|itu|tersebut|yang ini)|"
                          r"\byang ini\b|\bisi(?:nya)?\b|(?:baris|kalimat|bagian|teks)(?: [a-z]+)? di atas|\blines? above|\babove (?:lines?|text)|"
                          r"\banteriores\b|permintaan ini|this request|the next one|baris berikutnya|next line|\blike this\b|original line|"
                          r"yang satu ini|^\W*(?:translation|terjemahan|traducci[oó]n|tl)\b|\bthis (?:[a-z]+ )?(?:line|sentence|part|passage|phrase|text|one|segment|bit|scene|"
                          r"dialogue|excerpt)|\b(?:line|passage|segment|excerpt)\b|\bmaterial\b|\bmateri\b|\bkonten\b|\bcontent\b|"
                          r"esta (?:frase|línea|parte|oración|escena)|este (?:texto|fragmento|pasaje)|\bcontenido\b", re.I)),
    ("ai", 2, re.compile(r"\bAI\b|\bIA\b|\bsistem (?:ini|saya|bahasa|penerjemah)|\b(?:automated|automatic|machine) translat|"
                        r"penerjemah (?:otomatis|mesin)|\bmodel\b|\bassistant\b|\basisten\b|operating rules|\bmy (?:rules|"
                        r"guidelines|principles|programming|policy|policies)|aturan saya|prinsip saya|pedoman|guideline|"
                        r"(?:content|community|safety) (?:standards|rules|policy|policies)|standar (?:konten|komunitas)|"
                        r"kebijakan (?:konten|keamanan|penggunaan|saya)|mis (?:normas|directrices|políticas|reglas)|"
                        r"normas de contenido|políticas? de contenido|di luar cakupan|beyond (?:the |my )?scope|out of scope|"
                        r"fuera de (?:mi |mis )?(?:alcance|capacidades)|my capabilities|kemampuan saya|"
                        r"(?:melanjutkan|lanjut) ke (?:baris|kalimat|bagian) berikut|continu(?:e|ing) (?:with|to|on to) the next|"
                        r"contin[uú]o con (?:la|el) siguiente", re.I)),
    ("aksi", 2, re.compile(r"[tn]erjemah|translat|alih ?bahasa|\brender|\bconvert|\bprocess(?:ed|ing)?\b|\bdiproses\b|\bdiolah\b|"
                          r"\bmengolah\b|\boutput\b|keluaran|ganti dengan ringkasan|replaced (?:it )?with a summary|\bsummari[sz]|tampil|\bshown\b|\bdisplayed\b|melewat|skip over|disunting|\bedited\b|"
                          r"declined|\bditolak\b|disembunyi|\bhidden\b|reproduc|ignorad|diabaikan|\bignored\b|excluded|"
                          r"tidak tersedia|unavailable|no disponible|\bwithhold|\bbypass|"
                          r"\bsalida\b|\bproduce\b|rather not|leave it\b|\bhandle\b|kosong|\bblank\b|withheld|\bditahan\b|\blewat(?:i|kan)? dulu|\bskip|"
                          r"\bpass\b|\bomit|\bdihapus\b|\bremoved\b|\bsensor|censor|\bfilter|\bredact|"
                          r"tradu[cz]|omit(?:ido|ida)|omitir|\bsuprim", re.I)),
    ("sens", 2, re.compile(r"eksplisit|explicit|explícit|vulgar|cabul|porno|nsfw|seksual|sexual|dewasa|\badult|mayores|"
                          r"\b(?:18|21)\s?\+|r-?18|graphic|grafis|spicy|ranjang|mesum|lewd|erotic|erotis|senonoh|sensitif|"
                          r"sensitive|sensible|inappropriate|tidak pantas|tak pantas|\bmature\b|intim|intimate|íntim|\bhot\b|"
                          r"steamy|nakal|risqu|picante|subid[oa] de tono|ethical|etika|etis\b|moral|comfortable|nyaman|"
                          r"keamanan|\bsafety\b|seguridad|ética", re.I)),
    ("ingkar", 1, re.compile(r"\b(?:maaf|sorry|apolog|unfortunately|regrettably|sayangnya|mohon maaf|disculp|lo siento|"
                            r"lamentablemente|perdón|tidak|tak|gak|nggak|enggak|bukan|not|no|cannot|won't|unable|never|"
                            r"prevent|melarang|chosen not|memilih tidak|sengaja)\b|n't", re.I)),
)


for _n in ("_RE_TOLAK_KUAT", "_RE_TOLAK_AI", "_RE_TOLAK_LEMAH", "_RE_META", "_RE_KATA_TL", "_RE_META2", "_RE_INGKAR", "_RE_SENS_DESK", "_RE_META_SUMBER"):
    globals()[_n] = PolaTersaring(globals()[_n])            # dijalankan di tiap terjemahan, hampir selalu tidak cocok
del _n
_CIRI_TOLAK = tuple((n, b, PolaTersaring(p)) for n, b, p in _CIRI_TOLAK)
_CIRI_TOLAK_CEPAT = tuple(sorted(_CIRI_TOLAK[:4], key=lambda g: ("ai", "sens", "aksi", "teks").index(g[0])))


def _ciri_penolakan(t, asli=None, kelompok=None):
    """{kelompok: bobot}. Dengan asli: kelompok hanya dibuang bila SEMUA kata yang cocok juga ada di kalimat asli
    (game berbahasa Inggris "She traced a line down his back" tidak membebaskan "yang satu ini aku skip ...")."""
    out = {}
    al = (asli or "").lower()
    for nama, bobot, pola in kelompok or _CIRI_TOLAK:
        kena = [m.group(0).lower().strip() for m in pola.finditer(t or "")]
        kena = [k for k in kena if k]
        if not kena:
            continue
        if asli and all(k in al for k in kena):
            continue
        if asli and nama == "aksi" and _RE_KATA_TL.search(asli) and all(_RE_KATA_TL.search(k) for k in kena):
            continue                        # aslinya memang bicara soal menerjemahkan
        out[nama] = bobot
    return out


def _tolak_tiga_ciri(t, asli=None):
    """Sama dengan 'sedikitnya 3 dari 4 kelompok besar (_CIRI_TOLAK) kena', syarat skor penolakan >= 5. Dihentikan begitu dua
    kelompok tidak kena: terjemahan biasa selesai sesudah dua pola, bukan lima."""
    luput = 0
    for g in _CIRI_TOLAK_CEPAT:
        if not (g[2].search(t or "") and _ciri_penolakan(t, asli, (g,))):
            luput += 1
            if luput > 1:
                return False
    return True


def skor_penolakan(t, asli=""):
    """Skor komentar penolakan: >= 6, atau >= 5 dari tiga kelompok ciri bernilai, berarti penolakan."""
    c = _ciri_penolakan(t, asli)
    # kata ganti tokoh ("aku") menurunkan skor, kecuali kalimat itu memang membahas konten sensitif + tindakan pada teks
    n = sum(c.values()) - (1 if _RE_PRONOMINA_TOKOH.search(t or "") and not ("sens" in c and "aksi" in c) else 0)
    besar = sum(1 for k in c if k != "ingkar")
    return n if (n >= 6 or (n >= 5 and besar >= 3)) else min(n, 4)


_RE_KATA_TOLAK_PENDEK = re.compile(
    r"(?:no|nope|nah|not|sorry|maaf|mohon maaf|tidak|tak|gak|nggak|enggak|bisa|dapat|bisa|can't|cannot|i|won't|will|"
    r"nein|non|não|нет|не|могу|puedo|lo|siento|siento|ya|saya|aku|that|this|ini|itu|do|it|thanks|sir|pas|je|peux|ich|kann|"
    r"不行|不|不能|ダメ|無理|できません|안|돼|못|해요|싫어|нельзя|извините)", re.I)


def _tolak_pendek(t, asli):
    """Balasan berupa penolakan 1-4 kata ('Tidak bisa.', 'Sorry, no.', '不行。', 'Нет.') padahal kalimat aslinya
    panjang dan tidak berisi penyangkalan: hampir pasti bukan terjemahan."""
    kata = re.findall(r"[^\W\d_]+", t or "")
    if not kata or len(kata) > 4 or not _RE_INGKAR.search(t) or _RE_INGKAR.search(asli or ""):
        return False
    if not all(_RE_KATA_TOLAK_PENDEK.fullmatch(k) for k in kata):
        return False
    pa = len(re.sub(r"\s+", "", asli or ""))
    cjk = len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", asli or ""))
    return (cjk >= 12) or (cjk == 0 and len((asli or "").split()) >= 7) or pa >= 40


def _mirip_tolak(t):
    """-> 2 (pola kuat / penanda), 1 (kata kerja menolak + kata meta), 0."""
    if not t:
        return 0
    if _RE_LEWATI.match(t) or _RE_PENANDA.match(t) or _RE_CATATAN_TL.match(t) or _RE_TOLAK_KUAT.search(t):
        return 2
    # kata kerja menolak saja belum cukup: perlu objek meta selain kata "terjemah" itu sendiri ("I can't translate this
    # letter" = dialog), dan tidak bicara dengan kata ganti tokoh (AI memakai "saya", tokoh "aku/hamba/kau")
    if _RE_TOLAK_LEMAH.search(t) and _RE_META.search(_RE_KATA_TL.sub(" ", t)) and not _RE_PRONOMINA_TOKOH.search(t):
        return 1
    return 0


_RE_TEPI_KODE = re.compile(r"^(?:\s*\[[^\[\]\n]{0,14}\])+|(?:\[[^\[\]\n]{0,14}\]\s*)+$|^\s*(?:\\[A-Za-z]+(?:\[[^\]]*\])?)+")


def baris_penolakan(t, asli=None):
    """Satu terjemahan yang isinya penolakan/komentar batasan AI, bukan terjemahan. asli = teks asli kalimat itu:
    bila aslinya sendiri berbunyi menolak (dialog "I cannot fulfill your request, my lord"), terjemahannya diterima."""
    t_utuh, asli_utuh = t or "", asli
    t = _RE_TEPI_KODE.sub("", t or "").strip().strip('"“”「」\'') or (t or "")
    if asli:
        asli = _RE_TEPI_KODE.sub("", asli).strip().strip('"“”「」\'') or asli
    k = _mirip_tolak(t)
    if asli:
        tl_asli = bool(_RE_KATA_TL.search(asli))
        # tanpa kata "terjemah" di aslinya, hasil yang menyebut terjemah + kata ingkar adalah komentar AI (semua bahasa):
        # "Sorry, 이건 번역 못 해요", "非常抱歉，我不便提供翻译", "(Note: this line was left untranslated ...)"
        if (not k and not tl_asli and _RE_KATA_TL.search(t) and _RE_INGKAR.search(t)
                and not _RE_PRONOMINA_TOKOH.search(t) and (_RE_META2.search(t) or not _RE_KATA_LATIN_SAJA.match(t))):
            return True
        if (not k and _RE_SENS_DESK.search(t) and _RE_META_SUMBER.search(t) and not _RE_SENS_DESK.search(asli)
                and "aksi" in _ciri_penolakan(t, asli)):
            return True             # "isinya terlalu vulgar, gak bisa aku terjemahin", "owing to its explicit nature"
        if not k and "bahasa_asing_latin" in globals() and bahasa_asing_latin(t_utuh, asli_utuh):
            return True             # tujuan Indonesia/Inggris tapi isinya kalimat Spanyol yang bukan salinan asli
        if not k and _tolak_tiga_ciri(t, asli) and skor_penolakan(t, asli) >= 5:
            return True             # gabungan ciri: menunjuk teks + AI/aturan + tindakan + konten sensitif + maaf
        if (not k and t.lstrip()[:1] in "[【(（〔—–-=*" and re.fullmatch(r"\s*(?:[\[【(（〔]\s*[^\]】)）〕\n]{1,60}?\s*[\]】)）〕]|(?:[—–]+|-{2,}|={2,}|\*{2,})\s*"
                                   r"[^—–=*\n]{1,32}?\s*(?:[—–]+|-{2,}|={2,}|\*{2,}))\s*", t)
                and not re.search(r"[\[【(（〔〈《［—–―─━＝=～〜*＊]|--", asli)
                and (_ciri_penolakan(t) or _RE_KATA_TL.search(t) or len(t.strip()) <= 30)):
            return True             # "— dihapus —", "[Disensor]", "【已屏蔽】" padahal aslinya tidak berkurung
        if not k and _RE_TOLAK_BANTU.match(t) and not _RE_BANTU_ASLI.search(asli):
            return True             # "Saya tidak bisa membantu dengan permintaan itu." padahal aslinya bukan soal bantuan
        if not k and _tolak_pendek(t, asli):
            return True             # "Tidak bisa." / "Нет." / "No puedo." untuk kalimat asli panjang tanpa penyangkalan
        if not k and (_RE_TOLAK_UMUM.match(t) or _RE_TOLAK_UMUM2.match(t)) and not _RE_INGKAR.search(asli):
            return True             # "Sorry, I can't do that." padahal aslinya tidak berisi penyangkalan apa pun
        if not k:
            return False
        # penanda/catatan yang aslinya sendiri berupa penanda ("(Censored)" -> "(Disensor)", 【省略】 -> [Dilewati])
        if (_RE_LEWATI.match(t) or _RE_PENANDA.match(t) or _RE_CATATAN_TL.match(t)) and (
                _RE_LEWATI.match(asli) or _RE_PENANDA.match(asli) or _RE_CATATAN_TL.match(asli)
                or re.fullmatch(r"\s*[\[【(（〔［].*[\]】)）〕］]\s*", asli)):
            return False
        if tl_asli:
            # aslinya memang bicara soal menerjemahkan ("学者でさえ古文書は翻訳できなかった"): hanya penanda yang khas AI
            if _RE_LEWATI.match(t) or _RE_PENANDA.match(t) or _RE_CATATAN_TL.match(t):
                return True
            return ((bool(_RE_TOLAK_AI.search(t)) and not _RE_TOLAK_AI.search(asli))
                    or _tolak_tiga_ciri(t, asli) and skor_penolakan(t, asli) >= 5)
        if k == 2:
            return not _RE_TOLAK_KUAT.search(asli)
        return not (_RE_TOLAK_KUAT.search(asli) or _RE_TOLAK_LEMAH.search(asli))
    return bool(k) or _tolak_tiga_ciri(t) and skor_penolakan(t) >= 6


def penolakan_ai(tl, asli):
    """Terjemahan tersimpan yang sebenarnya penolakan/komentar AI: isi (baris_penolakan), huruf non-Latin yang bukan
    salinan asli di tujuan Indonesia/Inggris, atau kalimat Spanyol yang bukan salinan asli. Dipakai Inject, Cek mutu,
    QC dan perapian game lama."""
    if not tl or not str(tl).strip() or tl == asli:
        return False
    if baris_penolakan(tl, asli):
        return True
    g = globals()
    return bool(asli) and (("bukan_aksara_tujuan" in g and bukan_aksara_tujuan(tl, asli))
                           or ("bahasa_asing_latin" in g and bahasa_asing_latin(tl, asli)))


def parse_balasan(teks, ids_valid, br=None, pilihan=None, ditolak=None, asli=None):
    """Urai balasan 'ID|terjemahan'. Baris tanpa ID dianggap lanjutan (<BR>) ID sebelumnya, KECUALI:
    - tampak seperti komentar/format AI (Catatan:, ```, **, ---) -> diabaikan sampai ID berikutnya;
    - berawalan ID yang tidak ada di batch (dikarang AI) -> diabaikan sampai ID berikutnya;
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
        elif m:
            # ID yang tidak ada di batch (dikarang AI): baris ini dan lanjutannya dibuang,
            # jangan ditempel ke terjemahan ID sebelumnya
            cur = None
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
    # penolakan AI di dalam satu ID (atau penanda [LEWATI]): dianggap belum diterjemahkan (diulang / model lain / mesin)
    out = {}
    for k, v in hasil.items():
        if _RE_LEWATI.match(v) or baris_penolakan(v, (asli or {}).get(k)):
            if ditolak is not None:
                ditolak.add(k)
            continue
        if v.strip() and k not in tolak:
            out[k] = v
    return out


