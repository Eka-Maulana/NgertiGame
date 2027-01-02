# Bagian dari penerjemah.py (cek_kualitas). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# CEK KUALITAS (PROSES 2): pengecek AI membaca terjemahan per bab dengan konteks penuh, menandai baris yang salah
# DENGAN BUKTI (kutipan persis), lalu hanya baris itu yang diterjemahkan ulang. Pengecek tidak pernah menulis ulang
# sendiri. Model pengecek dipilih dari tabel mutu lalu diuji dengan "bab uji" (kesalahan yang ditanam kode).
# ==========================================================
KATEGORI_CEK = {"salah_arti": "berat", "bergeser": "berat", "terlewat": "berat", "tambahan": "berat",
                "nama_istilah": "sedang", "kata_ganti": "sedang", "kaku": "ringan"}
SKEMA_CEK = {"type": "OBJECT", "properties": {"temuan": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "id": {"type": "INTEGER"}, "kategori": {"type": "STRING"}, "kutipan_asli": {"type": "STRING"},
    "kutipan_terjemahan": {"type": "STRING"}, "alasan": {"type": "STRING"}}, "required": ["id", "kategori", "alasan"]}}},
    "required": ["temuan"]}
# Tabel mutu kasar (0-100) untuk mengurutkan calon pengecek. Hanya urutan awal: yang menentukan tetap skor bab uji.
PERINGKAT_MODEL = [
    (r"(?:^|/)gemini-[\d.]+-pro|gemini-pro", 95), (r"gemini-3[\w.-]*flash(?!-lite)", 90),
    (r"(?:^|[-/_])(?:[1-9]|1[0-4])b\b|instant|nano|-mini\b", 40), (r"flash-lite", 74),
    (r"gemini-[\d.]+-flash", 86), (r"deepseek", 86), (r"glm-5", 84),
    (r"gpt-oss-120b|kimi-k2|qwen3-235b|llama-4-maverick|nemotron-3-ultra|minimax-m2", 82),
    (r"qwen3\.8|glm-4\.[67]|nemotron-3-super|muse-spark|inkling", 78),
    (r"llama-3\.3-70b|qwen3-32b|llama-4-scout|gpt-oss-20b|70b", 76), (r"gemma-4-31b", 66), (r"gemma", 55),
]
# Perkiraan batas permintaan per hari per key untuk tingkat gratis (sering berubah; bisa diganti lewat pengaturan
# "batas_harian_model": {"gemini-3.8-flash": 20, ...}). Dikoreksi sendiri saat server menolak (kuota habis).
# Gemini (laporan Okt 2026): flash 20, flash-lite 500, gemma 14400; kuota Gemini dihitung per project Google, jadi
# beberapa key dari project yang sama berbagi jatah. OpenRouter :free: 50/hari (1000 bila pernah beli kredit >= $10).
BATAS_HARIAN_AI = [(r"gemini-[\d.]+-pro", 50), (r"flash-lite", 500), (r"gemini[\w.-]*flash", 20), (r"gemma", 14400),
                (r":free$", 50), (r"", 500)]
CEK_UKURAN = 100            # baris per permintaan pengecek
CEK_UNIT_MAKS = 1000        # satu unit (bab) paling panjang; engine tanpa bab dipotong per 1000 baris berurutan
CEK_SALAH_WAJAR = 0.15     # bab uji: porsi baris "bersih" yang wajar memang salah (tanda di sana tidak dihukum)
CEK_BATAS_TANDA = 0.30      # > 30% baris satu potongan ditandai -> pengecek dicurigai, potongan ditahan
CEK_BATAS_PALSU = 0.5       # > 50% tanda ternyata palsu (terjemahan ulang hampir sama) -> pengecek dihentikan
CEK_SELISIH = 10            # pengecek lolos bila skornya paling jauh 10 poin di bawah yang terbaik
CEK_SKOR_MIN = 40
UJI_BERLAKU = 3 * 86400     # skor bab uji disimpan 3 hari


def skor_tabel(model):
    m = (model or "").lower()
    for pola, s in PERINGKAT_MODEL:
        if re.search(pola, m):
            return s
    return 60


def batas_harian_ai(prov, model):
    ganti = SET.get("batas_harian_model") or {}
    for k in (f"{prov}:{model}", model):
        if k in ganti:
            try:
                return max(1, int(ganti[k]))
            except (TypeError, ValueError):
                pass
    for pola, n in BATAS_HARIAN_AI:
        if re.search(pola, (model or "").lower()):
            return n
    return 500


def _file_cek(pr):
    return os.path.join(pr.kerja, "cek_kualitas.json")


def _file_baris(pr):
    """Ingatan cek per baris: satu sidik (kunci baris + terjemahannya) per baris teks, hanya ditambah di akhir file."""
    return os.path.join(pr.kerja, "cek_baris.txt")


def _sidik_cek(e):
    return hashlib.sha1(f"{_kunci_baris(e)}\x00{e.get('translation') or ''}".encode("utf-8")).hexdigest()[:14]


def baca_baris_dicek(pr):
    try:
        with open(_file_baris(pr), encoding="utf-8") as f:
            return set(f.read().split())
    except OSError:
        return set()


def catat_baris_dicek(pr, es, ids):
    """Baris ini sudah dibaca pengecek dengan terjemahan yang sekarang: tidak dikirim lagi selama tidak berubah."""
    with open(_file_baris(pr), "a", encoding="utf-8") as f:
        f.write("".join(_sidik_cek(es[i]) + "\n" for i in ids))


def _pindah_ingatan(pr, es, units, st):
    """Hasil cek versi lama dicatat per POTONGAN (sidik 100 baris). Potongan yang isinya belum berubah dipindahkan ke
    ingatan per baris, supaya game yang sedang di tengah cek tidak mulai lagi dari awal."""
    if os.path.exists(_file_baris(pr)):
        return
    datar = [i for _k, ids in units for i in ids]
    posisi = {i: k for k, i in enumerate(datar)}
    beres = set()
    for kp, sidik in list(st.get("selesai", {}).items()) + list((st.get("blok") or {}).items()):
        m = re.search(r"#(\d+)-(\d+)$", kp)
        if not m:
            continue
        a, b = int(m[1]), int(m[2])
        ids = datar[posisi[a]:posisi[b] + 1] if a in posisi and b in posisi else []
        if ids and _sidik_potongan(es, ids) == sidik:
            beres.update(ids)
        else:                        # pernah dicek, tetapi ada barisnya yang berubah: dibaca lagi PALING AKHIR
            for i in range(a, b + 1):
                if i in posisi:
                    st.setdefault("putar", {}).setdefault(_kunci_baris(es[i]), 0)
    catat_baris_dicek(pr, es, sorted(beres))


def susun_potongan(units, sudah, gabung=False):
    """Potongan <= CEK_UKURAN baris yang masih perlu dicek. Baris yang sudah dicek dan tidak berubah tidak dikirim lagi;
    unit yang sebagian sudah dicek hanya mengirim baris barunya + 2 baris sebelum & sesudahnya sebagai konteks. Dulu
    satu baris yang diterjemahkan ulang membuat seluruh 100 baris potongannya dibaca lagi, jadi melanjutkan cek hampir
    sama dengan mengulang dari awal. Potongan kecil berurutan digabung sampai CEK_UKURAN baris (gabung=True: cek
    selektif; selain itu hanya unit yang sebagian sudah dicek). -> [(kunci, kp, [id])]"""
    out = []
    for kunci, ids in units:
        perlu = {k for k, i in enumerate(ids) if i not in sudah}
        if not perlu:
            continue
        sebagian = len(perlu) < len(ids)
        if sebagian:
            ambil = {j for k in perlu for j in range(max(0, k - 2), min(len(ids), k + 3))}
            ids = [i for k, i in enumerate(ids) if k in ambil]
        for k in range(0, len(ids), CEK_UKURAN):
            pot = ids[k:k + CEK_UKURAN]
            if all(i in sudah for i in pot):
                continue
            boleh = gabung or sebagian
            if out and boleh and out[-1][2] and len(out[-1][1]) + len(pot) <= CEK_UKURAN:
                out[-1] = (out[-1][0], out[-1][1] + pot, True)
            else:
                out.append((kunci, list(pot), boleh))
    return [(kunci, f"{kunci}#{pot[0]}-{pot[-1]}", pot) for kunci, pot, _b in out]


def _file_uji(pr=None):
    """Skor bab uji disimpan per game (diuji dengan baris game itu sendiri)."""
    return os.path.join(pr.kerja if pr is not None else KERJA, "pengecek_uji.json")


def _file_awal(pr):
    return os.path.join(pr.kerja, "pengecek_awal.json")


def _norm(t):
    return re.sub(r"[\s\u3000]+", "", str(t or "")).lower()


def _bersih(t, pola):
    return re.sub(r"\s*\n\s*", " / ", pola.sub("", str(t or ""))).strip()


def sistem_cek(bahasa):
    tuj = nama_tujuan()
    return (f"Kamu PEMERIKSA TERJEMAHAN game dari bahasa {bahasa} ke {tuj}. Laporkan HANYA kesalahan nyata, bukan selera gaya.\n"
            "KATEGORI (pakai persis):\n"
            "- salah_arti: makna terjemahan berbeda dari asli.\n"
            "- bergeser: terjemahan berisi kalimat baris lain (tertukar/bergeser).\n"
            "- terlewat: sebagian isi asli tidak diterjemahkan.\n"
            "- tambahan: terjemahan menambah isi yang tidak ada di asli.\n"
            "- nama_istilah: nama/istilah tidak sesuai daftar ISTILAH atau ejaannya beda.\n"
            "- kata_ganti: kata ganti/sapaan tidak sesuai tokoh dan lawan bicaranya.\n"
            "- kaku: terlalu harfiah/kaku (hanya bila jelas mengganggu).\n"
            + ("Sufiks sapaan Jepang setelah nama (-san, -chan, -kun, -sama, -senpai, -sensei) dan sapaan Mr./Mrs./Ms./Miss "
               "di depan nama SENGAJA dipertahankan dari teks asli: itu BUKAN kesalahan, jangan dilaporkan.\n"
               if SET.get("pertahankan_sapaan", True) else "")
            + "Setiap temuan WAJIB menyertakan kutipan persis: kutipan_asli (potongan dari teks ASLI baris itu) dan "
            "kutipan_terjemahan (potongan dari TERJEMAHAN baris itu). Untuk terlewat cukup kutipan_asli; untuk tambahan "
            "cukup kutipan_terjemahan. Jangan mengutip dari baris lain. Bila ragu, jangan dilaporkan.\n"
            'Balas HANYA JSON: {"temuan": [{"id": nomor, "kategori": "...", "kutipan_asli": "...", '
            '"kutipan_terjemahan": "...", "alasan": "singkat"}]}. Bila tidak ada kesalahan: {"temuan": []}.')


def prompt_cek(baris, cerita="", tokoh=(), istilah=(), draf=()):
    """baris: [(id, pembicara, asli, terjemahan)] (kode game sudah dibuang). draf: id baris yang terjemahannya draf
    mesin (Google/DeepL): diminta diperiksa juga gaya bicara & sapaan menurut pembicara dan konteks."""
    teks = " ".join(b[2] for b in baris)
    t = ""
    if cerita:
        t += "RINGKASAN CERITA:\n" + cerita[:600] + "\n\n"
    tk = tokoh_relevan(teks, list(tokoh), [b[1] for b in baris]) if tokoh else []
    if tk:
        t += "TOKOH (asli -> penulisan | gender | gaya bicara):\n" + "\n".join(tk) + "\n\n"
    ist = istilah_relevan(teks + " " + " ".join(b[1] for b in baris), list(istilah)) if istilah else []
    if ist:
        t += ("ISTILAH WAJIB (LABEL = nama menu/perintah: di dialog boleh diterjemahkan sesuai konteks, jangan "
              "dilaporkan):\n" + "\n".join(
                  f"{a} = {tr}" + (" (LABEL)" if tr != a and istilah_label(a, tr) else "") if tr != a or jenis_istilah(a) == "penuh"
                  else f"{a} (LABEL" + (f"; padanan: {' / '.join(padanan_istilah(a))}" if padanan_istilah(a) else "") + ")"
                  for a, tr in ist) + "\n\n")
    draf = set(draf or ())
    if draf & {b[0] for b in baris}:
        t += ("Baris bertanda (draf mesin) diterjemahkan mesin tanpa konteks: periksa juga apakah kata ganti, sapaan, "
              "dan gaya bicaranya cocok dengan pembicara dan baris di sekitarnya; bila tidak, laporkan sebagai "
              "kata_ganti atau kaku.\n\n")
    bi = blok_idiom(teks, [a for a, _t in ist] + [b[1] or "" for b in baris]).strip()
    if bi:
        t += bi + "\nTerjemahan yang mengartikan ungkapan di atas kata per kata = salah_arti (laporkan).\n\n"
    simpang = set().union(*_GANTI_MENYIMPANG.values()) if _GANTI_MENYIMPANG else set()
    if simpang & {b[0] for b in baris}:
        t += ("Baris bertanda (kata ganti tak biasa) memakai kata ganti orang pertama yang berbeda dari kebiasaan tokoh itu "
              "di baris lain: laporkan kata_ganti bila tidak ada alasan di cerita (mis. bicara ke orang yang dihormati).\n\n")
    return t + "BARIS (id | pembicara | asli | terjemahan):\n" + "\n".join(
        f"{i} | {p or '-'}{' (draf mesin)' if i in draf else ''}{' (kata ganti tak biasa)' if i in simpang else ''} | {a} | {tl}"
        for i, p, a, tl in baris)


def urai_temuan(teks):
    """Balasan pengecek -> daftar dict (boleh berpagar ```json, atau daftar langsung). [] bila tak terbaca."""
    if not teks:
        return []
    t = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", str(teks).strip())
    try:
        j = json.loads(t)
    except ValueError:
        m = re.search(r"\{.*\}|\[.*\]", t, re.S)
        if not m:
            return []
        try:
            j = json.loads(m.group(0))
        except ValueError:
            return []
    if isinstance(j, dict):
        j = j.get("temuan") if isinstance(j.get("temuan"), list) else next((v for v in j.values() if isinstance(v, list)), [])
    return [x for x in (j or []) if isinstance(x, dict)]


RE_KELUH_SAPAAN = re.compile(r"sapaan|honorif|sufiks|-san|-chan|-kun|-sama|senpai|sensei|\bmr\.?\b|\bms\.?\b|\bmiss\b", re.I)


def terlalu_banyak_tanda(n_temuan, n_baris):
    """Pengecek yang menandai terlalu banyak baris satu potongan dicurigai (potongan ditahan). Potongan pendek tidak:
    3 tanda dari 6 baris itu wajar, apalagi di cek selektif yang hanya mengirim baris curiga + tetangganya (dulu temuan
    benar di potongan 1-4 baris dibuang karena melewati 30%)."""
    if n_baris < 10:
        return n_temuan > n_baris
    batas = CEK_BATAS_TANDA * (2 if SET.get("cek_pilih") else 1)
    return n_temuan > batas * n_baris


def saring_temuan(temuan, baris, istilah=()):
    """Buang temuan tanpa bukti: id bukan di potongan ini, kategori tak dikenal, kutipan tidak ada di teks baris itu,
    atau 'nama_istilah' padahal semua istilah wajib baris itu sudah dipakai. -> {id: (kategori, alasan)}"""
    peta = {int(i): (p, a, tl) for i, p, a, tl in baris}
    out = {}
    for x in temuan:
        try:
            i = int(x.get("id"))
        except (TypeError, ValueError):
            continue
        kat = str(x.get("kategori") or "").strip().lower()
        if i not in peta or kat not in KATEGORI_CEK:
            continue
        _, asli, tl = peta[i]
        ka, kt = _norm(x.get("kutipan_asli")), _norm(x.get("kutipan_terjemahan"))
        ok_a = bool(ka) and ka in _norm(asli)
        ok_t = bool(kt) and kt in _norm(tl)
        if kat == "terlewat":
            sah = ok_a
        elif kat == "tambahan":
            sah = ok_t
        else:
            sah = ok_a and ok_t
        if sah and kat == "nama_istilah":
            dipakai = [(a, tr) for a, tr in istilah if tr and istilah_dipaksa(a, tr, asli, "dialog")]
            if dipakai and all(tr.lower() in tl.lower() for _, tr in dipakai):
                sah = False                         # istilah sudah dipakai benar: tanda palsu
            elif not dipakai and any(istilah_label(a, tr) and istilah_cocok(a, asli) for a, tr in istilah):
                sah = False                         # kunci label yang memang boleh diterjemahkan di dialog
        if sah and kat in ("kata_ganti", "kaku") and SET.get("pertahankan_sapaan", True) and hitung_sapaan(tl) \
                and (hitung_sapaan(x.get("kutipan_terjemahan") or "") or RE_KELUH_SAPAAN.search(str(x.get("alasan") or ""))):
            sah = False                             # sapaan -san/-chan/Mr. yang sengaja dipertahankan, bukan kesalahan
        if not sah:
            continue
        lama = out.get(i)
        if lama is None or (KATEGORI_CEK[kat] == "berat" and KATEGORI_CEK[lama[0]] != "berat"):
            out[i] = (kat, str(x.get("alasan") or "")[:160])
    return out


def panggil_pengecek(pid, baris, cerita="", tokoh=(), istilah=(), bahasa="Jepang", draf=(), **kw):
    """Satu permintaan ke pengecek pid ("prov:model"). -> ({id: (kategori, alasan)}, status)."""
    teks, _label, st = panggil_ai(prompt_cek(baris, cerita, tokoh, istilah, draf), sistem_cek(bahasa), suhu=0.0,
                                  baris=len(baris), hanya={pid}, skema=SKEMA_CEK, **kw)
    if st != "OK":
        return {}, st
    return saring_temuan(urai_temuan(teks), baris, istilah), "OK"


# ---------- bab uji: kesalahan yang ditanam kode untuk mengukur mutu pengecek ----------
_GANTI_KG = [("aku", "saya"), ("kamu", "Anda"), ("saya", "aku"), ("Anda", "kamu")]


def _tanam(kind, tl, tetangga, nama):
    """Ubah satu terjemahan sesuai jenis kesalahan. -> teks baru atau None bila jenis itu tidak bisa ditanam."""
    kata = tl.split()
    if kind == "bergeser":
        return tetangga if tetangga and _norm(tetangga) != _norm(tl) else None
    if kind == "terlewat":
        return " ".join(kata[:max(1, len(kata) * 2 // 5)]) if len(kata) >= 5 else None
    if kind == "tambahan":
        return tl.rstrip() + " Lalu semua orang pergi ke pasar membeli ikan."
    if kind == "salah_arti":
        if re.search(r"\b(tidak|bukan|jangan)\b", tl):
            return re.sub(r"\b(tidak|bukan|jangan)\s+", "", tl, count=1)
        return (" ".join(kata[:1] + ["tidak"] + kata[1:])) if len(kata) >= 3 else None
    if kind == "kata_ganti":
        for a, b in _GANTI_KG:
            if re.search(rf"\b{a}\b", tl):
                return re.sub(rf"\b{a}\b", b, tl, count=1)
        return None
    if kind == "nama_istilah":
        for a, b in nama:
            if a and b and a != b and re.search(rf"\b{re.escape(a)}\b", tl):
                return re.sub(rf"\b{re.escape(a)}\b", b, tl, count=1)
        return None
    return None


def buat_bab_uji(es, pola, n_baris=100, n_salah=20, acak=None):
    """Ambil <= n_baris dialog berurutan yang sudah diterjemahkan, tanam <= n_salah kesalahan.
    -> (baris [(id, pembicara, asli, terjemahan)], {id: jenis}) ; id lokal 1..n. ([], {}) bila datanya kurang."""
    import random
    rnd = acak or random.Random(7)
    calon = [e for e in es if e.get("kind") in ("dialog", "pilihan") and (e.get("translation") or "").strip()
             and e["translation"].strip() != e["original"].strip() and not e.get("dilewati")]
    if len(calon) < 30:
        return [], {}
    awal = max(0, len(calon) // 2 - n_baris // 2)
    pot = calon[awal:awal + n_baris]
    baris = [[k + 1, (e.get("pembicara") or "").strip(), _bersih(e["original"], pola), _bersih(e["translation"], pola)]
             for k, e in enumerate(pot)]
    nama = []
    for a, tr in baca_istilah_semua_dari(es):
        nama.append((tr, None))
    latin = sorted({tr for tr, _ in nama if tr})
    pasang = [(a, b) for a in latin for b in latin if a != b][:20]
    jenis = ["bergeser", "terlewat", "tambahan", "salah_arti", "kata_ganti", "nama_istilah"]
    ditanam = {}
    target = min(n_salah, len(baris) // 5)
    urut = list(range(len(baris)))
    rnd.shuffle(urut)
    j = 0
    for idx in urut:
        if len(ditanam) >= target:
            break
        for _ in range(len(jenis)):
            kind = jenis[j % len(jenis)]
            j += 1
            tetangga = baris[idx + 1][3] if idx + 1 < len(baris) else (baris[idx - 1][3] if idx else "")
            baru = _tanam(kind, baris[idx][3], tetangga, pasang)
            if baru:
                baris[idx][3] = baru
                ditanam[baris[idx][0]] = kind
                break
    return [tuple(b) for b in baris], ditanam


def baca_istilah_semua_dari(es):
    """Nama Latin yang sudah dipakai di terjemahan (dari pembicara yang sudah diterjemahkan lewat istilah) -> [(asli, latin)]."""
    out = []
    for a, tr in (ISTILAH or []):
        if tr and tr.isascii() and len(tr) >= 3:
            out.append((a, tr))
    return out[:30]


def skor_uji(temuan, ditanam, n):
    """Persen kesalahan tanaman yang tertangkap dikurangi persen baris bersih yang ditandai."""
    if not ditanam:
        return 0
    tangkap = sum(1 for i in ditanam if i in temuan)
    bersih = max(1, n - len(ditanam))
    palsu = sum(1 for i in temuan if i not in ditanam)
    # baris "bersih" bab uji adalah terjemahan game ini sendiri, yang sebagian memang salah: tanda di sana belum tentu
    # palsu. Sampai 15% baris bersih boleh ditandai tanpa penalti (dulu pengecek yang jeli malah gagal uji, dan cek
    # kualitas otomatis tidak berjalan sama sekali)
    # (pengecek yang menandai hampir semua baris tetap dihukum penuh)
    if palsu <= 0.4 * bersih:
        palsu = max(0.0, palsu - CEK_SALAH_WAJAR * bersih)
    return int(round(100.0 * tangkap / len(ditanam) - 100.0 * palsu / bersih))


UJI_GAGAL_JEDA = 3 * 3600    # model AI lain yang gagal dipanggil saat bab uji: tidak diuji lagi selama ini
UJI_GAGAL_UTAMA = 600        # model AI utama: sering hanya sibuk sebentar, boleh diuji lagi setelah 10 menit


def uji_baru_gagal(pr):
    """Model yang bab ujinya baru saja gagal dipanggil (sibuk, dibatasi, menolak): jangan diuji lagi dulu. Dulu tidak
    diingat, jadi model yang sama (mis. glm gratis) diuji berulang-ulang dan kuota habis untuk menguji."""
    try:
        d = baca_json(_file_uji(pr)) if os.path.exists(_file_uji(pr)) else {}
    except Exception:
        return set()
    kini, out = time.time(), set()
    for pid, v in (d or {}).items():
        t = v.get("gagal", 0) if isinstance(v, dict) else 0
        if not t:
            continue
        if v.get("sebab") == "BLOK":
            jeda = UJI_BERLAKU
        else:
            jeda = UJI_GAGAL_UTAMA if pid.split(":", 1)[0] == penyedia_utama() else UJI_GAGAL_JEDA
        if kini - t < jeda:
            out.add(pid)
    return out


def uji_tersimpan(pr):
    """Skor bab uji yang masih berlaku. -> {pid: skor}"""
    try:
        d = baca_json(_file_uji(pr)) if os.path.exists(_file_uji(pr)) else {}
    except Exception:
        return {}
    kini = time.time()
    return {p: v["skor"] for p, v in (d or {}).items()
            if isinstance(v, dict) and v.get("skor") is not None and kini - v.get("waktu", 0) < UJI_BERLAKU}


def uji_pengecek(pr, es, pola, kandidat, bahasa):
    """Skor bab uji tiap calon (1 permintaan per model, disimpan 3 hari). -> {pid: skor} (yang gagal dipanggil: tidak ada)."""
    simpan = {}
    try:
        simpan = baca_json(_file_uji(pr)) if os.path.exists(_file_uji(pr)) else {}
    except Exception:
        simpan = {}
    baris, ditanam = buat_bab_uji(es, pola)
    if not baris:
        return {}
    out, kini = {}, time.time()
    prog = Progres("Memilih pengecek", len(kandidat), len(kandidat))
    prog.satuan, prog.satuan_batch = "model diuji", "model"
    prog.mulai()
    for pid in kandidat:
        lama = simpan.get(pid)
        if lama and lama.get("skor") is not None and kini - lama.get("waktu", 0) < UJI_BERLAKU:
            out[pid] = lama["skor"]
            prog.tambah(ok=1)
            continue
        prog.ket = f"Menguji {pid.split(':', 1)[-1]} dengan bab uji"
        prog.gambar(paksa=True)
        temuan, st = panggil_pengecek(pid, baris, istilah=ISTILAH or (), bahasa=bahasa)
        if st != "OK":
            prog.tambah(miss=1)
            simpan[pid] = {"gagal": time.time(), "sebab": st}
            print(f"  [Cek] bab uji {pid}: gagal (" + ("ditolak model" if st == "BLOK" else "sibuk, dibatasi, atau kuota habis")
                  + "); model ini tidak diuji lagi untuk sementara.")
            continue
        prog.tambah(ok=1)
        out[pid] = skor_uji(temuan, ditanam, len(baris))
        simpan[pid] = {"skor": out[pid], "waktu": kini, "tangkap": sum(1 for i in ditanam if i in temuan),
                       "tanam": len(ditanam), "palsu": sum(1 for i in temuan if i not in ditanam)}
        print(f"  [Cek] bab uji {pid}: skor {out[pid]} ({simpan[pid]['tangkap']}/{len(ditanam)} kesalahan tertangkap, "
              f"{simpan[pid]['palsu']} tanda palsu)")
    prog.selesai()
    try:
        simpan_json(_file_uji(pr), simpan)
    except OSError:
        pass
    return out


def uji_satu_pengecek(pr, pid, maks_detik=150):
    """Tombol Uji di tabel peringkat: satu model diuji sekarang (1 permintaan), hasilnya langsung disimpan. Tidak memakai
    kartu progres proses. -> {"pid", "skor" (None = gagal dipanggil), "sebab"}; ValueError bila tidak bisa diuji."""
    data = muat_entries(pr)
    es = (data or {}).get("entries") or []
    baris, ditanam = buat_bab_uji(es, pola_engine(pr))
    if not baris:
        raise ValueError("Teks yang sudah diterjemahkan belum cukup untuk menguji model. Terjemahkan sebagian dialognya dulu.")
    bahasa = deteksi_bahasa(es)
    bahasa = "Jepang" if bahasa.startswith("campuran") else bahasa
    if pid not in calon_pengecek():
        return {"pid": pid, "skor": None, "sebab": "kuotanya habis hari ini atau key-nya ditolak"}
    temuan, st = panggil_pengecek(pid, baris, istilah=baca_istilah(pr) or (), bahasa=bahasa, maks_detik=maks_detik)
    kini = time.time()
    if st == "OK":
        skor = skor_uji(temuan, ditanam, len(baris))
        catatan = {"skor": skor, "waktu": kini, "tangkap": sum(1 for i in ditanam if i in temuan),
                   "tanam": len(ditanam), "palsu": sum(1 for i in temuan if i not in ditanam)}
        sebab = ""
    else:
        skor, catatan = None, {"gagal": kini, "sebab": st}
        sebab = "menolak isi teksnya" if st == "BLOK" else "sibuk, dibatasi, atau kuotanya habis"
    try:                                          # dibaca lagi tepat sebelum disimpan: hasil model lain tidak tertimpa
        simpan = baca_json(_file_uji(pr)) if os.path.exists(_file_uji(pr)) else {}
    except Exception:
        simpan = {}
    simpan[pid] = catatan
    simpan_json(_file_uji(pr), simpan)
    return {"pid": pid, "skor": skor, "sebab": sebab, "tangkap": catatan.get("tangkap"), "tanam": len(ditanam),
            "palsu": catatan.get("palsu")}


def calon_pengecek(batch=False, butuh=0):
    """Model di kolam (unik per penyedia+model) yang masih bisa dipakai, dari SEMUA penyedia (Gemini, Groq, OpenRouter,
    penyedia lain). Urutan kunci_urut: model AI utama pilihan pengguna dulu (terbaik untuk QC menurut tabel mutu), lalu
    model AI lain; model yang jatah hari ininya sudah 0 paling bawah. batch=True: hanya Gemini (Batch API)."""
    if KOLAM is None:
        return []
    lihat, out = set(), []
    for c in KOLAM.kombinasi:
        pid = f"{c['prov']}:{c['model']}"
        if pid in lihat or c["id"] in KOLAM.mati or c["key"] in KOLAM.key_mati or pid in pengecek_kecuali():
            continue
        if batch and (c["prov"] != "gemini" or c["model"].lower().startswith("gemma")):
            continue
        lihat.add(pid)
        out.append(pid)
    return sorted(out, key=kunci_urut)


def jatah_model(pid):
    """Perkiraan permintaan per hari untuk model ini: batas per key x jumlah key yang MASIH bisa memakai model itu
    (key yang kuota model ini sudah habis hari ini / ditolak tidak dihitung).
    Catatan: key dari satu project Google memakai kuota yang sama, jadi angka ini bisa terlalu besar."""
    prov, model = pid.split(":", 1)
    kom = [c for c in (KOLAM.kombinasi if KOLAM else []) if c["prov"] == prov and c["model"] == model]
    hidup = {c["key"] for c in kom if c["id"] not in KOLAM.mati and c["key"] not in KOLAM.key_mati} if kom else set()
    if kom and not hidup:
        return 0
    batas = batas_harian_ai(prov, model)
    if not hidup:
        return batas
    # sisa jatah HARI INI: batas per key dikurangi permintaan yang sudah dipakai model itu hari ini (terjemahan, poles,
    # cek sebelumnya). Dulu hanya batas penuh, jadi AI utama yang sudah terkuras terjemahan tetap dianggap cukup.
    try:
        pakai = (baca_pakai_harian() or {}).get("key", {})
    except Exception:
        pakai = {}
    sisa = 0
    for key in hidup:
        try:
            dipakai = int(((pakai.get(sidik_key(key)) or {}).get("per_model") or {}).get(model, 0))
        except Exception:
            dipakai = 0
        sisa += max(0, batas - dipakai)
    return sisa


def penyedia_utama():
    return str(SET.get("penyedia_utama", "gemini") or "gemini")


def pengecek_tambah():
    """Model yang ditambahkan pengguna ke daftar QC (tabel peringkat): pasti ikut diuji dan boleh dipakai walau skornya
    di bawah ambang cadangan (minimal CEK_SKOR_MIN). Urutannya tetap ditentukan skor, bukan pengguna. Sematan versi lama
    (pengecek_sematkan) dibaca sebagai tambahan."""
    d = SET.get("pengecek_tambah")
    return [str(p) for p in ((SET.get("pengecek_sematkan") if d is None else d) or [])]


def pengecek_kecuali():
    """Model yang dikecualikan pengguna: tidak pernah dipakai sebagai pengecek."""
    return {str(p) for p in (SET.get("pengecek_kecuali") or [])}


def kunci_urut(pid, skor=None):
    """Urutan pengecek: (jatah hari ini habis?, skor uji di bawah ambang?, bukan AI utama?, -mutu). Mutu = skor bab uji
    bila sudah diuji, selain itu tabel mutu. AI utama pilihan pengguna didahulukan; AI lain menjadi cadangan; model yang
    skornya jauh di bawah (mis. ditambahkan pengguna) selalu paling belakang, juga bila dari AI utama."""
    su = (skor or {}).get(pid)
    mutu = su if su is not None else skor_tabel(pid.split(":", 1)[1])
    return (jatah_model(pid) <= 0, su is not None and su < ambang_cadangan(skor),
            pid.split(":", 1)[0] != penyedia_utama(), -mutu)


def ambang_cadangan(skor):
    """Skor bab uji minimum untuk dipakai: paling jauh CEK_SELISIH poin di bawah model AI utama terbaik (bila ada AI
    utama yang lolos skor minimum), selain itu di bawah skor terbaik keseluruhan."""
    nilai = [v for v in (skor or {}).values() if v is not None]
    if not nilai:
        return CEK_SKOR_MIN
    utama = [v for p, v in skor.items() if v is not None and v >= CEK_SKOR_MIN and p.split(":", 1)[0] == penyedia_utama()]
    acuan = max(utama) if utama else max(nilai)
    return max(CEK_SKOR_MIN, acuan - CEK_SELISIH)


def _calon_beragam(urut, maks, butuh=0):
    """Calon yang diuji bab uji: <= 2 model terbaik AI utama, lalu model terbaik tiap AI lain (supaya cadangan dari
    penyedia lain ikut dinilai). Model lain ditambahkan (sampai 'maks') hanya bila jatah calon tadi kurang dari 'butuh'."""
    ut = [p for p in urut if p.split(":", 1)[0] == penyedia_utama()][:2]
    lain, lihat = [], set()
    for p in urut:
        pv = p.split(":", 1)[0]
        if pv != penyedia_utama() and pv not in lihat:
            lihat.add(pv)
            lain.append(p)
    awal = ut + lain
    awal += [p for p in pengecek_tambah() if p in urut and p not in awal]
    for p in urut:
        if len(awal) >= maks or (len(awal) >= 2 and butuh and sum(jatah_model(x) for x in awal) >= butuh):
            break
        if p not in awal:
            awal.append(p)
    return awal


def tulis_peringkat(pr, urut, skor, pilih, butuh, gagal=()):
    """Tabel peringkat pengecek dari seluruh penyedia (AI utama dulu, lalu cadangan dari AI lain): log proses +
    pengecek_peringkat.json di folder kerja game."""
    baris = susun_peringkat(urut, skor, pilih, gagal)
    amb = ambang_cadangan(skor)
    try:
        simpan_json(os.path.join(pr.kerja, "pengecek_peringkat.json"),
                    {"butuh": butuh, "ambang": amb, "utama": penyedia_utama(), "waktu": time.strftime("%Y-%m-%d %H:%M"),
                     "model": baris})
    except Exception:
        pass
    print(f"  [Cek] Peringkat pengecek (AI utama {penyedia_utama()} dulu, AI lain jadi cadangan bila skornya >= {amb}; "
          f"butuh ±{butuh} permintaan):")
    nama = {"dipakai": "UTAMA (dipakai)", "tidak tersedia": "tidak tersedia (sibuk/dibatasi/menolak)"}
    for n, b in enumerate([b for b in baris if b["peran"] != "belum diuji"][:12], 1):
        print(f"    {n:>2}. {b['pid']:<44} uji {b['uji'] if b['uji'] is not None else '-':>3} · mutu {b['mutu']:>3} · "
              f"jatah ±{b['jatah']} · {nama.get(b['peran'], b['peran'])}")
    return baris


def susun_peringkat(urut, skor, pilih=(), gagal=()):
    """Baris tabel peringkat: AI utama dulu, lalu AI lain; peran tiap model (dipakai/cadangan/tidak lolos/tidak
    tersedia/belum diuji/habis). gagal: model yang dicoba tetapi tidak bisa dipanggil (sibuk, dibatasi, menolak)."""
    amb = ambang_cadangan(skor)
    baris = []
    for p in sorted(dict.fromkeys(list(urut) + list(skor)), key=lambda p: (p in gagal and p not in skor, kunci_urut(p, skor))):
        su = skor.get(p)
        jt = jatah_model(p)
        peran = ("dikecualikan" if p in pengecek_kecuali() else "dipakai" if p in pilih else "habis" if jt <= 0
                 else "tidak tersedia" if su is None and p in gagal else "belum diuji" if su is None else "cadangan" if su >= amb or (p in pengecek_tambah()
                                                                                 and su >= CEK_SKOR_MIN)
                 else "tidak lolos")
        baris.append({"pid": p, "uji": su, "mutu": skor_tabel(p.split(":", 1)[1]), "jatah": jt, "peran": peran,
                      "utama": p.split(":", 1)[0] == penyedia_utama(), "dipilih": p in pilih,
                      "tambah": p in pengecek_tambah()})
    return baris


CEK_REHAT_MAKS = 5           # pengecek yang sibuk/dibatasi 5 kali beruntun tanpa satu pun berhasil: dilepas sesi ini
CEK_CADANGAN_POT = 2         # penjaga cadangan: dinilai setelah 2 potongan
CEK_CADANGAN_KALI = 2.5      # cadangan menandai > 2,5x laju AI utama (dan > 12% baris) -> dihentikan


def cadangan_menyimpang(pid, laju):
    """Penjaga cadangan: pengecek dari AI lain (bukan AI utama) yang setelah CEK_CADANGAN_POT potongan menandai jauh
    lebih banyak baris daripada pengecek AI utama (laju tanda per baris) dianggap tidak cocok untuk game ini.
    laju: {pid: [potongan, baris, tanda]}. -> teks laju (mis. '34% baris vs 8%') atau ''."""
    if pid.split(":", 1)[0] == penyedia_utama():
        return ""
    a = laju.get(pid)
    if not a or a[0] < CEK_CADANGAN_POT or not a[1]:
        return ""
    utama = [v for p, v in laju.items() if p.split(":", 1)[0] == penyedia_utama() and v[1]]
    if not utama:
        return ""
    lu = sum(v[2] for v in utama) / sum(v[1] for v in utama)
    lc = a[2] / a[1]
    if lc > 0.12 and lc > CEK_CADANGAN_KALI * max(lu, 0.02):
        return f"{round(lc * 100)}% baris vs {round(lu * 100)}%"
    return ""


def _lolos(skor):
    """Model yang boleh dipakai menurut skor bab uji, urut peringkat (AI utama dulu, lalu cadangan). -> [pid]"""
    amb, tb = ambang_cadangan(skor), pengecek_tambah()
    return sorted([p for p, v in skor.items() if v is not None and (v >= amb or (p in tb and v >= CEK_SKOR_MIN))],
                  key=lambda p: kunci_urut(p, skor))


def _ambil_utama(lolos, butuh):
    """Model utama dari daftar yang lolos: berurutan sampai jatah hari ininya cukup untuk 'butuh'. -> ([pid], jatah)"""
    pilih, jatah = [], 0
    for p in lolos:
        if jatah >= butuh and pilih:
            break
        if jatah_model(p) > 0:
            pilih.append(p)
            jatah += jatah_model(p)
    return (pilih, jatah) if pilih or not lolos else (lolos[:1], jatah_model(lolos[0]))


def pilih_pengecek(pr, es, pola, butuh, bahasa, batch=False):
    """-> (daftar pid pengecek terpilih, {pid: skor}, pesan). Model AI utama pilihan pengguna didahulukan; model
    terbaik tiap AI lain ikut diuji bab uji dan menjadi cadangan bila skornya tidak jauh (<= 10 poin) dari model AI
    utama terbaik. Pengecek diambil berurutan (AI utama dulu) sampai jatah hari ininya cukup untuk 'butuh'; model
    yang jatahnya habis dilewati."""
    maks = max(2, int(SET.get("uji_pengecek_maks", 6) or 6))
    urut = calon_pengecek(batch)
    baru_gagal = uji_baru_gagal(pr)
    siap = [p for p in urut if p not in baru_gagal] or urut
    calon = _calon_beragam(siap, maks, butuh)
    if not calon:
        return [], {}, "tidak ada model AI yang bisa dipakai sebagai pengecek"
    punya = {p: v for p, v in uji_tersimpan(pr).items() if p in urut}
    if sum(1 for p in _lolos(punya) if jatah_model(p) > 0) >= 2:
        # tabel yang masih berlaku sudah punya utama + cadangan: hanya penyedia yang belum pernah dinilai (key baru) dan
        # model yang baru ditambahkan pengguna yang diuji, ditambah model teratas AI utama yang belum pernah diuji padahal
        # diperkirakan lebih bagus daripada semua yang sudah punya skor (mis. pengguna baru menguji dua model Lite)
        top = max(punya.values())
        kenal = {p.split(":", 1)[0] for p in list(punya) + list(baru_gagal)}
        calon = list(punya) + [p for p in calon if p not in punya and (p.split(":", 1)[0] not in kenal
                                                                      or p in pengecek_tambah()
                                                                      or (p.split(":", 1)[0] == penyedia_utama()
                                                                          and skor_tabel(p.split(":", 1)[1]) > top))]
    calon += [p for p in punya if p not in calon]        # sudah punya skor (mis. diuji lewat tombol Uji): ikut tabel
    skor = uji_pengecek(pr, es, pola, calon, bahasa)
    # calon yang tidak tersedia (kuota habis, sibuk, key ditolak) diganti calon berikutnya, satu per satu, sampai tabel
    # punya utama + satu cadangan. Tiap model diuji paling banyak SEKALI; setelah ini tidak ada uji lagi selama cek.
    diuji = set(calon) | baru_gagal
    for _ in range(3):
        if len(_lolos(skor)) >= 2 or BERHENTI.is_set():
            break
        tambah = [p for p in calon_pengecek(batch) if p not in diuji][:1]
        if not tambah:
            break
        diuji.update(tambah)
        calon += tambah
        skor.update(uji_pengecek(pr, es, pola, tambah, bahasa))
    gagal = [p for p in list(calon) + sorted(baru_gagal) if p not in skor]
    if not skor:
        return [], {}, "bab uji tidak bisa dijalankan (data terjemahan kurang atau AI tidak tersedia)"
    lolos = _lolos({p: skor[p] for p in calon if p in skor})
    if not lolos:
        return [], skor, f"tidak ada pengecek yang lolos bab uji (skor terbaik {max(skor.values())}, minimal {CEK_SKOR_MIN})"
    pilih, jatah = _ambil_utama(lolos, butuh)
    try:
        tulis_peringkat(pr, urut + [p for p in calon if p not in urut], skor, pilih, butuh, gagal)
    except Exception:
        catat_galat_diam()
    pesan = ""
    if jatah < butuh:
        hari = -(-butuh // max(1, jatah))
        pesan = f"jatah harian pengecek ~{jatah} permintaan, butuh ~{butuh}: cek selesai dalam ~{hari} hari (dilanjutkan otomatis)"
    return pilih, skor, pesan


# ---------- pengecek dipilih di AWAL proses 1 ----------
def cek_aktif():
    return str(SET.get("cek_kualitas", "otomatis")).lower() not in ("mati", "false", "0", "off")


def blok_uji_awal(es, n=100, lewati=5):
    """Baris dialog/pilihan di awal cerita (bukan menu, nama item, atau baris sistem) untuk bab uji awal.
    Beberapa baris paling awal dilewati (sering judul/prolog sistem). -> [id] ([] bila dialognya < 40 baris)."""
    ids = [i for i, e in enumerate(es) if e.get("kind") in ("dialog", "pilihan") and (e.get("original") or "").strip()
           and not e.get("dilewati") and e.get("tanda") != "kunci" and not (e.get("dirujuk") and not e.get("boleh"))]
    if len(ids) < 40:
        return []
    mulai = min(lewati, max(0, len(ids) - n))
    return ids[mulai:mulai + n]


def perkiraan_permintaan_cek(es):
    n = sum(1 for e in es if e.get("kind") in ("dialog", "pilihan") and (e.get("original") or "").strip()
            and not e.get("dilewati"))
    pot = -(-n // CEK_UKURAN)
    return pot + max(1, pot // 6)


def _pid(c):
    return f"{c['prov']}:{c['model']}"


def sisihkan_pengecek(pr, es, pola, bahasa):
    """Dipanggil setelah blok dialog awal diterjemahkan: bab uji dari baris itu memilih pengecek, lalu model pengecek
    disisihkan dari proses 1 agar kuotanya tersisa untuk proses 2. Pengecek berkuota besar (jauh di atas kebutuhan
    cek, mis. Gemma) tetap boleh ikut menerjemahkan. -> daftar pid pengecek ([] bila tidak bisa dipilih)."""
    if KOLAM is None or not KOLAM.kombinasi:
        return []
    awal = [es[i] for i in blok_uji_awal(es)]
    butuh = perkiraan_permintaan_cek(es)
    pilih, skor, pesan = pilih_pengecek(pr, awal, pola, butuh, bahasa)
    if not pilih:
        print(f"  [Cek] pengecek belum bisa dipilih di awal: {pesan or 'bab uji gagal'}; dipilih lagi saat proses 2.")
        return []
    per = max(1, -(-butuh // len(pilih)))
    cadang = {p for p in pilih if jatah_model(p) < 3 * per + 100}
    longgar = [p for p in pilih if p not in cadang]
    tersisa = [c for c in KOLAM.kombinasi if _pid(c) not in cadang and c["id"] not in KOLAM.mati
               and c["key"] not in KOLAM.key_mati]
    if cadang and len({_pid(c) for c in tersisa}) < 2:
        print("  [Cek] model AI yang tersisa untuk menerjemahkan terlalu sedikit: pengecek tidak disisihkan penuh; "
              "sebagian kuotanya disisakan untuk cek kualitas.")
        cadang = set()
    KOLAM.cadangan_cek = set(cadang)
    # pengecek yang tetap ikut menerjemahkan: sisakan jatah cek-nya (dulu tidak disisakan sama sekali, jadi kuota AI
    # utama habis untuk terjemahan dan cek kualitas menunggu esok hari)
    KOLAM.sisa_cek = {}
    if SET.get("cek_sisakan_kuota", True):
        for p in pilih:
            if p not in cadang:
                KOLAM.sisa_cek[p] = min(per, max(0, jatah_model(p) - 1))
        if KOLAM.sisa_cek:
            print("  [Cek] kuota disisakan untuk cek kualitas: " + ", ".join(
                f"{p.split(':', 1)[-1]} ±{n} permintaan" for p, n in KOLAM.sisa_cek.items() if n))
    try:
        simpan_json(_file_awal(pr), {"pilih": pilih, "skor": dict(skor), "cadang": sorted(cadang),
                                     "butuh": butuh, "waktu": time.strftime("%Y-%m-%d %H:%M:%S")})
    except OSError:
        pass
    print("  [Cek] pengecek dipilih dari " + str(len(awal)) + " baris dialog awal: "
          + ", ".join(f"{p} (skor {skor.get(p)})" for p in pilih)
          + (f"; disisihkan dari terjemahan: {', '.join(sorted(cadang))}" if cadang else "")
          + (f"; tetap ikut menerjemahkan (kuota besar): {', '.join(longgar)}" if longgar else "")
          + (f"; {pesan}" if pesan else ""))
    return pilih


def pengecek_tersimpan(pr, batch=False):
    """Pengecek yang dipilih di awal proses 1 (masih ada di kolam). -> (pilih, skor) atau ([], {})."""
    try:
        d = baca_json(_file_awal(pr)) if os.path.exists(_file_awal(pr)) else None
    except Exception:
        d = None
    if not d:
        return [], {}
    ada = set(calon_pengecek(batch))
    pilih = [p for p in d.get("pilih", []) if p in ada]
    return pilih, (d.get("skor") or {})


# ---------- unit (bab) & potongan ----------
def baris_dicek(e):
    t = (e.get("translation") or "").strip()
    # dialog/pilihan, ditambah teks menu/sistem pendek yang diisi Google/DeepL (ditandai 'dari mesin')
    return ((e.get("kind") in ("dialog", "pilihan") or (e.get("sumber") == "mesin" and e.get("kind") in JENIS_PENDEK))
            and t and t != (e.get("original") or "").strip()
            and not e.get("dilewati") and e.get("tanda") not in ("kunci", "ok") and not disetujui(e)
            and not e.get("dirujuk") and not baris_bukan_sumber(e))       # terjemahan lama baris berbahasa lain tidak dicek


SUMBER_CURIGA = ("mesin", "kamus_global", "kamus_lokal")


def baris_curiga(e, ist=(), pola=None):
    """Cek kualitas selektif: baris yang perlu dibaca pengecek AI. Hasil mesin, hasil kamus tanpa konteks, draf,
    baris yang lolos dengan catatan di proses 1 (tidak selaras), dan baris yang ditandai aturan Cek mutu."""
    if e.get("sumber") in SUMBER_CURIGA or e.get("draf_mesin") or e.get("cek_selaras") or e.get("disesuaikan"):
        return True
    if pola is not None:
        try:
            return bool(cek_mutu(e, ist or (), pola))
        except Exception:
            return False
    return False


CEK_SAMPEL_MIN = 0.2          # cek selektif: paling sedikit 20% dialog dibaca pengecek
CEK_CUPLIK = 12               # panjang satu cuplikan sampel (baris dialog berurutan)
# idiom/peribahasa (成语/四字熟語 berdiri sendiri, ことわざ, 속담): sering diterjemahkan harfiah oleh model lemah
_RE_IDIOM = re.compile(r"(?<![\u4e00-\u9fff\u3040-\u30ff])[\u4e00-\u9fff]{4}(?![\u4e00-\u9fff\u3040-\u30ff])|"
                       r"[\u4e00-\u9fff\u3040-\u30ff]+(?:って言う|と言うだろ|ということわざ|ってやつ)|속담|이라더니|라고 하잖아")


_GANTI_MENYIMPANG = {}
_RE_KG_SANTAI = re.compile(r"俺|オレ(?![ン])|おれ(?![ーい])|僕|ボク|あたし|アタシ|おいら|オイラ|(?:^|[\s,])(?:나는|내가|난)\s")
_RE_HORMAT = re.compile(r"先生|先輩|様|さま|殿|師匠|社長|部長|선생님|선배|님|您|老师|師父|师父|前辈")
_RE_SANTAI_TL = re.compile(r"(?i)\b(?:kamu|kau|engkau|lo|lu|elo|elu|dikau)\b|\w+mu\b(?<!ilmu)(?<!jamu)(?<!temu)(?<!tamu)(?<!ramu)")
_KG1 = ("aku", "saya", "gue", "gua", "gw", "ane", "hamba", "beta", "i")


def ganti_menyimpang(es, tokoh=()):
    """Kata ganti orang pertama tiap tokoh (aku/saya/gue) dari semua terjemahannya: baris yang memakai bentuk minoritas
    padahal tokoh itu konsisten di >=4 baris lain = curiga (dulu tidak satu pun tertangkap QC). -> set indeks"""
    pakai = {}
    for i, e in enumerate(es):
        p = e.get("pembicara")
        if not p or e.get("kind") != "dialog":
            continue
        k = {w for w in re.findall(r"[a-z]+", (e.get("translation") or "").lower()) if w in _KG1}
        if len(k) == 1:
            pakai.setdefault(p, []).append((i, next(iter(k))))
    # profil tokoh analisis ('gue-lo, kasar'): kata ganti orang pertama yang diharapkan, dipakai walau tokoh itu
    # tidak konsisten di terjemahan (dulu Ryuu berganti saya/aku tak pernah ditandai)
    harap = {}
    for a, l, sisa in tokoh or ():
        k = [w for w in re.findall(r"[a-z]+", (sisa or "").lower()) if w in _KG1 and w != "i"]
        if k:
            for n in (a, l):
                if n and n != "=":
                    harap[n] = k[0]
    # 俺/僕/あたし/나 (santai) diterjemahkan 'saya': ditandai di prompt pengecek juga (dulu hanya ikut dipilih, model
    # pemeriksa lemah tetap melewatkannya)
    out = {i for i, e in enumerate(es) if e.get("kind") == "dialog" and _RE_KG_SANTAI.search(e.get("original") or "")
           and re.search(r"(?i)\bsaya\b", e.get("translation") or "")}
    for p, xs in pakai.items():
        hit = Counter(k for _i, k in xs)
        utama, n = hit.most_common(1)[0]
        h = harap.get(p)
        if h and h in {"gue", "gua", "gw"}:
            h = {"gue", "gua", "gw"}
        if h:
            hs = h if isinstance(h, set) else {h}
            out.update(i for i, k in xs if k not in hs)
        elif n >= 3 and n >= 0.6 * len(xs):
            out.update(i for i, k in xs if k != utama)
    return out


def baris_berisiko(es, i):
    """Dialog yang rawan salah walau lolos semua aturan: idiom/peribahasa, kalimat bersapaan di adegan yang lawan
    bicaranya tidak pasti, dan potongan kedua kalimat lintas kotak."""
    e = es[i]
    if e.get("kind") != "dialog":
        return False
    o = e.get("original") or ""
    if _RE_IDIOM.search(o) or idiom_relevan(o, 1) or _RE_IDIOM_UMUM.search(o):
        return True
    if i in _GANTI_MENYIMPANG.get(id(es), ()):
        return True
    # sapaan hormat di asli (先生/先輩/様/씨/님/您) tapi terjemahannya memakai kata ganti santai ke lawan bicara
    if _RE_HORMAT.search(o) and _RE_SANTAI_TL.search(e.get("translation") or ""):
        return True
    # kata ganti orang pertama santai di asli (俺/僕/あたし/나) tapi terjemahannya 'saya': gaya tokoh berubah
    if _RE_KG_SANTAI.search(o) and re.search(r"(?i)\bsaya\b", e.get("translation") or ""):
        return True
    if e.get("pembicara") and _RE_SAPA_LAWAN.search(o) and lawan_bicara(es, i) is None:
        return True
    return False


def unit_cek(es, pilih=False, ist=(), pola=None, tokoh=(), ingat=(), rinci=None):
    """Bab/adegan berurutan: 'grup' dari Ekstrak, atau file; lebih dari 1000 baris dipotong. -> [(kunci, [id])]
    pilih=True (cek selektif, mode Seimbang/Hemat): hanya baris curiga, masing-masing bersama 2 baris sebelum &
    sesudahnya di adegan yang sama sebagai konteks; baris yang bersih tidak dikirim ke pengecek (hemat token).
    ingat: sidik baris yang sudah pernah dicek (ikut dihitung sebagai sampel). rinci (dict): diisi rincian jumlahnya."""
    ikut = None
    _GANTI_MENYIMPANG.clear()
    _GANTI_MENYIMPANG[id(es)] = ganti_menyimpang(es, tokoh)
    if pilih:
        ikut = set()
        dicek = [i for i, e in enumerate(es) if baris_dicek(e)]
        curiga = {i for i in dicek if baris_curiga(es[i], ist, pola) or baris_berisiko(es, i)}
        # sampel minimum: dulu hampir tidak ada dialog yang dibaca (nama/item tidak lagi diisi mesin, jadi nyaris tak
        # ada baris "curiga") sehingga salah arti model lemah (idiom harfiah, salah makna) lolos semua
        dialog = [i for i in dicek if es[i].get("kind") == "dialog"]
        # mode Hemat: sampel lebih kecil (token)
        sampel = CEK_SAMPEL_MIN / 2 if SET.get("mode_terjemahan") == "hemat" else CEK_SAMPEL_MIN
        for i in sorted(curiga):
            e = es[i]
            for j in range(max(0, i - 2), min(len(es), i + 3)):
                if es[j].get("file") == e.get("file") and baris_dicek(es[j]) and (j == i or es[j].get("kind") != "nama"):
                    ikut.add(j)
        # sampel berupa cuplikan CEK_CUPLIK baris berurutan yang tersebar merata (sudah berisi konteksnya sendiri). Dulu
        # tiap 5 baris diambil 1 lalu ditambah 2 tetangga di kiri-kanan, jadi "20%" itu menjadi 80-99% game
        n_dekat = len(ikut) - len(curiga)
        kurang = int(len(dialog) * sampel) - sum(1 for i in dialog if i in ikut or (ingat and _sidik_cek(es[i]) in ingat))
        # letak & urutan cuplikan tetap (rasio emas: merata berapa pun jumlahnya), tidak ikut bergeser saat ada baris yang
        # diterjemahkan ulang; kalau bergeser, tiap kali dilanjutkan ada baris baru yang harus dibaca
        n_c = -(-len(dialog) // CEK_CUPLIK)
        for a in sorted(range(n_c), key=lambda a: a * 0.6180339887498949 % 1):
            if kurang <= 0:
                break
            baru = [i for i in dialog[a * CEK_CUPLIK:(a + 1) * CEK_CUPLIK]
                    if i not in ikut and not (ingat and _sidik_cek(es[i]) in ingat)]
            ikut.update(baru)
            kurang -= len(baru)
        if rinci is not None:
            rinci.update(curiga=len(curiga), dekat=n_dekat, sampel=len(ikut) - len(curiga) - n_dekat)
        if ingat:                                     # tetap terhitung di "melanjutkan: X dari N" (tidak dikirim lagi)
            ikut.update(i for i in dicek if _sidik_cek(es[i]) in ingat)
    unit, kini, kunci = [], [], None
    for i, e in enumerate(es):
        if not baris_dicek(e) or (ikut is not None and i not in ikut):
            continue
        k = e.get("grup") or e.get("file") or ""
        if kini and (k != kunci or len(kini) >= CEK_UNIT_MAKS):
            unit.append((f"{kunci}@{kini[0]}", kini))
            kini = []
        kunci = k
        kini.append(i)
    if kini:
        unit.append((f"{kunci}@{kini[0]}", kini))
    if pilih:
        # cek selektif: baris curiga tersebar di banyak adegan -> dulu 1 permintaan per adegan berisi 1-2 baris, tiap
        # permintaan mengulang ringkasan & aturan. Potongan kecil berurutan digabung sampai CEK_UKURAN baris.
        gab = []
        for k, ids in unit:
            if gab and len(gab[-1][1]) + len(ids) <= CEK_UKURAN:
                gab[-1] = (gab[-1][0], gab[-1][1] + ids)
            else:
                gab.append((k, list(ids)))
        unit = gab
    return unit


def _sidik_potongan(es, ids):
    return hashlib.sha1("\x00".join(es[i]["translation"] for i in ids).encode("utf-8")).hexdigest()[:12]


def _alasan_teks(kat, alasan):
    return f"cek {kat.replace('_', ' ')}: {alasan}".strip(": ")


def _hitung_permintaan():
    with _kunci_pakai:
        jenis = Counter()
        for (_nama, j), n in PEMAKAIAN["jenis"].items():
            jenis[j] += n
        return sum(PEMAKAIAN["req"].values()), sum(PEMAKAIAN["gagal"].values()), sum(PEMAKAIAN["token"].values()), jenis


def _ringkas_permintaan(awal):
    """'20 berhasil (±95 rb token), 6 gagal (4 server sibuk, 2 tidak menjawab)' sejak 'awal' (_hitung_permintaan)."""
    req, gagal, token, jenis = _hitung_permintaan()
    req, gagal, token, jenis = req - awal[0], gagal - awal[1], token - awal[2], jenis - awal[3]
    if req <= 0:
        return ""
    return (f"{req - gagal} berhasil (±{round(token / 1000)} rb token), {gagal} gagal"
            + (" (" + ", ".join(f"{n} {j}" for j, n in jenis.most_common(4)) + ")" if gagal and jenis else ""))


def cek_kualitas(pr, paksa_ulang=False):
    """Proses 2. Dipanggil setelah Terjemahkan selesai (setelan cek_kualitas) atau dari menu. -> ringkasan dict."""
    global KOLAM
    data = muat_entries(pr)
    if not data:
        return None
    es = data["entries"]
    pola = pola_engine(pr)
    bahasa = deteksi_bahasa(es)
    bahasa = "Jepang" if bahasa.startswith("campuran") else bahasa
    st = {}
    try:
        st = baca_json(_file_cek(pr)) if os.path.exists(_file_cek(pr)) and not paksa_ulang else {}
    except Exception:
        st = {}
    st.setdefault("selesai", {})
    # hitungan tanda palsu & pengecek yang dihentikan berlaku per sesi cek: dulu tersimpan selamanya, jadi satu sesi
    # buruk membuat QC berikutnya (menu QC terjemahan) langsung kosong
    st["palsu"], st["dihentikan"] = {}, []
    # temuan dari cek yang terhenti sebelum sempat diterapkan (Hentikan, aplikasi ditutup): dulu hilang, padahal
    # potongannya sudah tercatat selesai, jadi baris yang ditandai salah tidak pernah diterjemahkan ulang
    st.setdefault("temuan", {})
    per_kunci = {_kunci_baris(e): i for i, e in enumerate(es)}
    tertunda = {}
    for k, t in list(st["temuan"].items()):
        i = per_kunci.get(k)
        if i is not None and t.get("sidik") == _sidik_baris(es[i].get("translation")) and t.get("kat") in KATEGORI_CEK:
            tertunda[i] = (t["kat"], t.get("al", ""), t.get("pid", ""))
    ist0 = ISTILAH or baca_istilah(pr)
    try:
        tokoh0 = baca_ringkasan(pr)[1]
    except Exception:
        tokoh0 = ()
    rinci = {}
    ingat_lain(es, pola)
    units = unit_cek(es, bool(SET.get("cek_pilih")), ist0, pola, tokoh0, rinci=rinci)
    if (paksa_ulang or not os.path.exists(_file_cek(pr))) and os.path.exists(_file_baris(pr)):
        os.remove(_file_baris(pr))                    # QC dari awal / catatan cek dihapus: ingatan per baris ikut kosong
    if not paksa_ulang:
        _pindah_ingatan(pr, es, units, st)
    ingat = baca_baris_dicek(pr)
    if SET.get("cek_pilih"):
        if ingat:                                     # yang sudah pernah dibaca ikut dihitung: tidak perlu sampel baru
            units = unit_cek(es, True, ist0, pola, tokoh0, ingat, rinci)
        n_semua = sum(1 for e in es if baris_dicek(e))
        n_cek = sum(len(ids) for _k, ids in units)
        if n_semua and n_cek:
            print(f"  [Cek kualitas] selektif: {n_cek} dari {n_semua} baris dibaca pengecek ({rinci['curiga']} curiga + "
                  f"{rinci['dekat']} tetangganya + {rinci['sampel']} contoh" + (", termasuk yang sudah dicek)." if ingat else ")."))
    sudah = {i for _k, ids in units for i in ids if _sidik_cek(es[i]) in ingat}
    n_unit = sum(len(ids) for _k, ids in units)
    potongan = susun_potongan(units, sudah, bool(SET.get("cek_pilih")))
    # baris yang pernah dicek lalu diterjemahkan ulang diperiksa sekali lagi, tetapi SETELAH bagian yang belum pernah dicek
    putar = st.setdefault("putar", {})
    lagi = {kp for _k, kp, pot in potongan
            if 2 * sum(1 for i in pot if i not in sudah and _kunci_baris(es[i]) not in putar) < len(pot)}
    # antrean sendiri: pekerja mengerjakan satu bab utuh, jadi tanpa ini potongan lama terbawa ke depan bersama babnya
    potongan = [(kunci + "~lagi" if kp in lagi else kunci, kp, pot) for kunci, kp, pot in potongan]
    if not potongan:
        if tertunda:
            print(f"  [Cek] menerapkan {len(tertunda)} temuan dari cek sebelumnya yang terhenti.")
            r = _terapkan_temuan(pr, es, tertunda, [], set(), st)
            st["temuan"] = {}
            simpan_json(_file_cek(pr), st)
            r["potongan"] = 0
            return r
        print("  [Cek] semua bab sudah dicek.")
        return {"potongan": 0}
    # baris yang ditandai di proses 1 (tidak selaras) didahulukan
    potongan.sort(key=lambda x: (x[1] in lagi, not any(es[i].get("cek_selaras") for i in x[2]), x[2][0]))
    butuh = len(potongan) + max(1, len(potongan) // 6)
    batch = batch_hemat_aktif()
    if KOLAM is None or not KOLAM.kombinasi:
        if os.environ.get("PENERJEMAH_TES") and not getattr(pr, "_tes_cek", False):
            return None
        KOLAM = Kolam()
        KOLAM.bangun()
    cerita, tokoh = baca_ringkasan(pr)
    if cerita.strip() == "CERITA: -":
        cerita = ""
    ist = ISTILAH or baca_istilah(pr)
    if batch and len(potongan) > BATCH_SISA_BIASA:
        r_b = _cek_batch(pr, es, pola, potongan, cerita, tokoh, ist, bahasa, st)
        if r_b is not None:
            return r_b
        batch = False                     # Batch ditolak key ini: cek biasa, jangan dilewati
    # pengecek selalu diambil dari tabel peringkat (skor uji tersimpan dipakai lagi, jadi biasanya tanpa uji baru). Dulu
    # saat cek dilanjutkan dipakai daftar lama dari awal proses 1 yang isinya bisa cuma 2 model: keduanya dibatasi =
    # "semua pengecek sibuk", padahal puluhan model lain siap dan sudah lolos uji
    awal, skor_awal = pengecek_tersimpan(pr, batch)
    awal = [p for p in awal if jatah_model(p) > 0]
    pilih, skor, pesan = [], {}, ""
    if not (awal and butuh <= 2):                        # tinggal 1-2 permintaan: tidak sepadan menguji model
        pilih, skor, pesan = pilih_pengecek(pr, es, pola, butuh, bahasa, batch=batch)
    if not pilih and awal:                               # bab uji tidak bisa dijalankan: daftar dari awal proses 1
        pilih, skor, pesan = awal, {**skor_awal, **skor}, ""
    pilih = [p for p in pilih if p not in st["dihentikan"]]
    if not pilih:
        print(f"  [Cek] dilewati: {pesan or 'semua pengecek dihentikan karena terlalu banyak tanda palsu'}.")
        for _k, _kp, pot in potongan:                # editor: baris ini belum diperiksa pengecek
            for i in pot:
                es[i]["belum_dicek"] = True
        simpan_teks(pr, data)
        return {"potongan": 0, "pesan": pesan, "belum": sum(len(p[2]) for p in potongan)}
    n_baris = sum(1 for p in potongan for i in p[2] if i not in sudah)
    if sudah:
        print(f"  [Cek kualitas] melanjutkan: {len(sudah)} dari {n_unit} baris sudah dicek dan tidak dibaca lagi.")
    print(f"  [Cek kualitas] {len(potongan)} potongan ({n_baris} baris), pengecek: "
          + ", ".join(f"{p} (skor {skor.get(p)})" for p in pilih) + (f"; {pesan}" if pesan else ""))
    # cadangan: model lain yang lolos bab uji (dipakai bila pengecek terpilih kena limit / kuota habis)
    skor = dict(skor or {})
    if skor:
        # cadangan: AI utama dulu, lalu AI lain yang skornya tidak jauh dari model AI utama terbaik (dulu acuannya skor
        # terbaik keseluruhan dan urutnya skor saja, jadi penyedia lain hampir tidak pernah jadi pengganti)
        amb = ambang_cadangan(skor)
        cadangan = [p for p in sorted(skor, key=lambda p: kunci_urut(p, skor))
                    if p not in pilih and ((skor[p] or 0) >= amb or (p in pengecek_tambah()
                                                                    and (skor[p] or 0) >= CEK_SKOR_MIN))
                    and p not in st["dihentikan"] and p not in pengecek_kecuali()]
    else:
        cadangan = []
    # satu unit (bab) selalu satu pengecek; unit dibagi menurut sisa jatah
    sisa = {p: jatah_model(p) for p in pilih}
    # (model yang skornya di bawah ambang, mis. ditambahkan pengguna, hanya mendapat bagian yang tidak tertampung)
    per_unit, amb_u = {}, ambang_cadangan(skor)
    bagus = [p for p in pilih if (skor.get(p) or 0) >= amb_u]
    for kunci, kp, pot in potongan:
        if kunci not in per_unit:
            per_unit[kunci] = max([p for p in bagus if sisa[p] > 0] or sisa, key=lambda p: sisa[p])
        sisa[per_unit[kunci]] -= 1
    hasil, ditahan, habis, pindah = dict(tertunda), [], set(), []
    kunci_st = threading.Lock()
    urutan_unit = []
    for kunci, kp, pot in potongan:
        if kunci not in urutan_unit:
            urutan_unit.append(kunci)
    prog = Progres("Cek kualitas", len(potongan), n_unit)
    prog.satuan, prog.satuan_batch = "baris dicek", "potongan"
    prog.st = prog.dasar = len(sudah)              # melanjutkan: bar mulai dari yang sudah dicek, bukan dari 0

    jalan = {}                                     # permintaan yang sedang menunggu jawaban: utas -> (model, mulai)

    def ket():
        """Keterangan di bawah bar: sedang membaca (berapa lama), atau dijeda karena limit (hitung mundur)."""
        nm = lambda p: p.split(":", 1)[-1]
        now, tanda = time.time(), f" · ditandai {len(hasil)}"
        kerja_ = list(jalan.values())
        if kerja_:
            lama_ = int(now - min(t for _p, t in kerja_))
            t = "Pengecek: " + ", ".join(sorted({nm(p) for p, _t in kerja_})) + tanda
            prog.ket = t + (f" · menunggu jawaban AI {lama_} dtk" if lama_ >= 15 else "")
            return
        tidur = {p: t for p, t in rehat.items() if p not in habis and t > now}
        siap = [p for p in pilih if p not in habis and p not in tidur]
        if tidur and not siap:
            p = min(tidur, key=tidur.get)
            prog.ket = f"Dijeda: {nm(p)} dibatasi per menit, lanjut sendiri ±{int(tidur[p] - now) + 1} dtk lagi" + tanda
        else:
            prog.ket = ("Pengecek: " + ", ".join(nm(p) for p in siap) if siap else "Mencari pengecek pengganti") + tanda
    rehat, n_rehat = {}, {}                     # sibuk / dibatasi: pid -> boleh lagi (epoch); berapa kali beruntun
    pernah_sibuk, kunci_model, tunggu_info = set(), {}, {"t": 0.0}
    ket()
    prog.mulai()
    laju_tanda = {}                             # pid -> [potongan, baris, tanda] sesi ini (penjaga cadangan)
    blok_coba, diblok = {}, []                 # potongan yang ditolak filter keamanan: kp -> penyedia yang sudah dicoba

    def _habis_harian(pid):
        """True bila SEMUA key model ini sudah habis kuota harian / ditolak (bukan sekadar sibuk atau limit per menit)."""
        kol = KOLAM
        if kol is None:
            return True
        prov, model = pid.split(":", 1)
        kom = [c for c in kol.kombinasi if c["prov"] == prov and c["model"] == model]
        return not kom or all(c["id"] in kol.mati or c["key"] in kol.key_mati for c in kom)

    sebab_ai, lancar = {}, {}                      # pid -> sebab gagal terakhir; berapa kali berhasil beruntun
    sebab_gagal = {}                               # utas -> sebab model terakhirnya gagal (untuk pesan log)

    def hukum(pid):
        """Model gagal dipanggil: kuota harian habis -> dilepas; sibuk / limit per menit -> istirahat. Dipanggil dengan
        kunci_st dan SEBELUM kunci antrean model dilepas: dulu sesudahnya, jadi di sela itu pekerja berikutnya masih
        sempat mengirim permintaan yang pasti ditolak. -> sebab"""
        if pid in habis:
            return ""
        if _habis_harian(pid):
            habis.add(pid)
            rehat.pop(pid, None)
            return "kuota habis"
        if rehat.get(pid, 0) > time.time():
            return ""                              # pekerja lain sudah mengistirahatkannya: jangan dihukum dua kali
        if n_rehat.get(pid, 0) >= CEK_REHAT_MAKS:
            habis.add(pid)
            rehat.pop(pid, None)
            return "terus sibuk/dibatasi"
        n_rehat[pid] = n_rehat.get(pid, 0) + 1
        sb = sebab_ai.get(pid) or "sibuk/dibatasi"
        # batas per menit pulih dalam semenit: 60, 60, 90, 120, 150 dtk (dulu 60, 120, 180, 240, 300)
        # server sibuk biasanya beberapa menit: 60, 120, 180, 240, 300 dtk, karena tiap percobaan gagal memotong kuota
        kali = n_rehat[pid] / 2 if "menit" in sb else n_rehat[pid]
        rehat[pid] = time.time() + float(SET.get("cek_rehat_detik", 60)) * max(1, kali)
        return sb

    def ganti(lama, gagal=True):
        """Pengecek 'lama' gagal: ikuti tabel peringkat yang disusun SEKALI di awal, tanpa menguji model lagi. Kuota
        harian habis -> dilepas; sibuk / limit per menit -> istirahat sebentar. Lalu (1) model berikutnya di tabel yang
        siap (AI utama dulu, lalu cadangan), (2) bila semuanya istirahat: menunggu yang paling cepat pulih. Dulu model
        lain diuji di tengah cek setiap kali semua pengecek istirahat, jadi kuota habis untuk menguji.
        -> pid atau None (semua model di tabel habis)."""
        sebab = sebab_gagal.pop(threading.get_ident(), "") if gagal else ""

        def kandidat():
            now = time.time()
            return [p for p in pilih + cadangan if p not in habis and rehat.get(p, 0) <= now and p not in st["dihentikan"]]

        def istirahat():
            return {p: t for p, t in rehat.items() if p not in habis and p not in st["dihentikan"]}
        while True:
            if BERHENTI.is_set():
                return None
            with kunci_st:
                kand = kandidat()
            if kand:
                break
            with kunci_st:
                ist_ = istirahat()
                if not ist_:
                    if kandidat():
                        continue
                    ket()
                    return None
                sampai = min(ist_.values())
                umumkan = sampai > tunggu_info["t"] + 1           # satu pesan per masa tunggu, bukan per pekerja
                if umumkan:
                    tunggu_info["t"] = sampai
            jeda = max(0.05, sampai - time.time())
            if umumkan and jeda >= 1:
                UI.info(f"  [Cek] semua pengecek sedang istirahat (server sibuk/dibatasi); menunggu ±{int(jeda)} dtk (tidak memakai kuota).")
            if BERHENTI.wait(jeda):
                return None
        with kunci_st:
            baru = min(kand, key=lambda p: kunci_urut(p, skor))      # AI utama dulu, lalu cadangan AI lain
            if baru not in pilih:
                pilih.append(baru)
                sisa[baru] = jatah_model(baru)
            if baru != lama:
                pindah.append((lama, baru))
            ket()
        if baru != lama and sebab:
            UI.info(f"  [Cek] {lama.split(':', 1)[-1]} {sebab}; bab berikutnya dicek {baru.split(':', 1)[-1]}.")
        return baru

    def panggil(pid, *a, **kw):
        """panggil_pengecek; model yang pernah dibatasi di sesi ini dipanggil satu per satu (tidak diserbu semua pekerja
        begitu pulih). -> (temuan, status); status "REHAT" = keburu diistirahatkan pekerja lain, tidak ada permintaan."""
        with kunci_st:
            lok = kunci_model.setdefault(pid, threading.Lock()) if pid in pernah_sibuk else None
        ini = threading.get_ident()

        def kirim():
            jalan[ini], inf = (pid, time.time()), {}
            try:       # model yang baru gagal dicoba SEKALI dulu, bukan di semua key
                temuan, s_ = panggil_pengecek(pid, *a, info=inf, maks_server=1 if pid in pernah_sibuk else 2, **kw)
            finally:
                jalan.pop(ini, None)
            with kunci_st:
                if s_ == "OK":
                    n_rehat.pop(pid, None)             # sudah lancar lagi: hitungan sibuk dimulai dari nol
                    lancar[pid] = lancar.get(pid, 0) + 1
                    if lancar[pid] >= 3 and "server" in (sebab_ai.get(pid) or ""):
                        # server sudah longgar: boleh dipakai beberapa pekerja lagi. Yang dibatasi per menit tetap satu per
                        # satu: begitu diserbu lagi, langsung ditolak lagi
                        pernah_sibuk.discard(pid)
                elif s_ != "BLOK":
                    pernah_sibuk.add(pid)
                    lancar[pid], sebab_ai[pid] = 0, inf.get("sebab", "")
                    sebab_gagal[ini] = hukum(pid)
            return temuan, s_
        if lok is None:
            return kirim()
        with lok:
            if BERHENTI.is_set() or pid in habis or rehat.get(pid, 0) > time.time():
                return {}, "REHAT"
            return kirim()

    def kerja_unit(kunci):
        pid = per_unit[kunci]
        for _k, kp, pot in [x for x in potongan if x[0] == kunci]:
            while True:
                if BERHENTI.is_set():
                    return
                if pid in habis or rehat.get(pid, 0) > time.time():
                    pid = ganti(pid, gagal=False)
                    if pid is None:
                        return
                baris = [(i, (es[i].get("pembicara") or "").strip(), _bersih(es[i]["original"], pola),
                          _bersih(es[i]["translation"], pola)) for i in pot]
                temuan, s = panggil(pid, baris, cerita, tokoh, ist, bahasa,
                                    draf=[i for i in pot if es[i].get("draf_mesin")])
                if s == "REHAT":
                    continue
                if s == "BLOK":
                    # isi potongan ini ditolak filter keamanan / terlalu panjang: masalah POTONGAN, bukan pengecek.
                    # Dulu dianggap pengecek habis, jadi beberapa potongan sensitif menghabiskan semua pengecek dan
                    # cek berhenti. Kini dicoba sekali di pengecek penyedia lain; tetap ditolak -> dilewati.
                    lain = None
                    with kunci_st:
                        dicoba = blok_coba.setdefault(kp, {pid.split(":", 1)[0]})
                        now = time.time()
                        for p_ in pilih + cadangan:
                            if (p_.split(":", 1)[0] not in dicoba and p_ not in habis and rehat.get(p_, 0) <= now
                                    and p_ not in st["dihentikan"]):
                                lain = p_
                                break
                        if lain:
                            dicoba.add(lain.split(":", 1)[0])
                    if lain:
                        temuan, s = panggil(lain, baris, cerita, tokoh, ist, bahasa,
                                            draf=[i for i in pot if es[i].get("draf_mesin")])
                        if s == "OK":
                            break
                    with kunci_st:
                        st.setdefault("blok", {})[kp] = _sidik_potongan(es, pot)
                        for i in pot:
                            es[i]["belum_dicek"] = True
                        diblok.append(kp)
                        catat_baris_dicek(pr, es, pot)            # hasilnya akan sama: tidak dikirim lagi
                        simpan_json(_file_cek(pr), st)
                    temuan = None
                    break
                if s != "OK":
                    pid = ganti(pid)
                    if pid is None:
                        return
                    continue
                break
            if temuan is None:
                prog.tambah(miss=sum(1 for i in pot if i not in sudah), label=pid)
                continue
            temuan = {i: v for i, v in temuan.items() if i not in sudah}      # baris konteks sudah pernah dinilai
            with kunci_st:
                laju_t = laju_tanda.setdefault(pid, [0, 0, 0])      # [potongan, baris, tanda]
                laju_t[0] += 1
                laju_t[1] += len(pot)
                laju_t[2] += len(temuan)
                curiga = cadangan_menyimpang(pid, laju_tanda)
                if curiga:
                    # penjaga cadangan: pengecek AI lain menandai jauh lebih banyak daripada AI utama -> berhenti dipakai;
                    # potongan ini ditahan (diperiksa sendiri), tidak diterjemahkan ulang
                    if pid not in st["dihentikan"]:
                        st["dihentikan"].append(pid)
                        UI.info(f"  [Cek] cadangan {pid} dihentikan: menandai {curiga} jauh lebih banyak daripada "
                                "pengecek AI utama; bab berikutnya dicek pengecek lain.")
                    ditahan.append((kp, pid, len(temuan)))
                elif terlalu_banyak_tanda(len(temuan), len(pot)):
                    ditahan.append((kp, pid, len(temuan)))
                else:
                    for i, (kat, al) in temuan.items():
                        hasil[i] = (kat, al, pid)
                        st["temuan"][_kunci_baris(es[i])] = {"kat": kat, "al": al, "pid": pid,
                                                             "sidik": _sidik_baris(es[i].get("translation"))}
                st["selesai"][kp] = _sidik_potongan(es, pot)
                simpan_json(_file_cek(pr), st)
                catat_baris_dicek(pr, es, [i for i in pot if i not in sudah])
                ket()
            prog.tambah(ok=sum(1 for i in pot if i not in sudah), label=pid)

    n_pek = max(1, min(len(urutan_unit), len(pilih) * 2, jumlah_pekerja()))
    ex = ThreadPoolExecutor(max_workers=n_pek)
    pakai_awal = _hitung_permintaan()
    try:
        futs, segar = [ex.submit(kerja_unit, k) for k in urutan_unit], time.time()
        while futs:                                  # menunggu bertahap: Hentikan langsung terasa
            selesai_f, futs = wait(futs, timeout=0.5)
            for f in selesai_f:
                f.result()
            if BERHENTI.is_set():
                raise KeyboardInterrupt
            if time.time() - segar >= 2:              # layar tetap hidup saat menunggu jawaban / jeda limit
                segar = time.time()
                ket()
                prog.gambar()
        ex.shutdown(wait=True)
    except BaseException:
        BERHENTI.set()
        ex.shutdown(wait=False, cancel_futures=True)  # pekerja yang sedang menunggu ikut berhenti; progres cek sudah tersimpan
        raise
    finally:
        prog.selesai()
        teks_ai = _ringkas_permintaan(pakai_awal)      # juga saat dihentikan: terlihat berapa yang terbuang
        if teks_ai:
            print(f"  [Cek] permintaan AI: {teks_ai}")
    # tanda "belum dicek" untuk editor: potongan yang tertunda (kuota pengecek habis / dihentikan)
    # potongan yang ditolak AI tetap bertanda 'belum dicek' di editor, tapi tidak dihitung tertunda (tidak menunggu
    # kuota pulih untuk dicoba lagi: hasilnya akan sama)
    id_blok = {i for _k, kp_, pot in potongan if kp_ in diblok for i in pot if i not in sudah}
    belum = [kp_pot for kp_pot in potongan if st["selesai"].get(kp_pot[1]) != _sidik_potongan(es, kp_pot[2])
             and kp_pot[1] not in diblok]
    id_belum = {i for _k, _kp, pot in belum for i in pot if i not in sudah}
    for _k, _kp, pot in potongan:
        for i in pot:
            if i in id_belum or i in id_blok:
                es[i]["belum_dicek"] = True
            elif i not in sudah:
                es[i].pop("belum_dicek", None)
    simpan_teks(pr, data)
    if tertunda:
        print(f"  [Cek] {len(tertunda)} temuan dari cek sebelumnya yang terhenti ikut diterapkan.")
    r = _terapkan_temuan(pr, es, hasil, ditahan, habis, st)
    st["temuan"] = {}                                 # sudah diterapkan
    simpan_json(_file_cek(pr), st)
    # ringkasan akhir yang rapi
    n_dicek = n_baris - len(id_belum) - len(id_blok - id_belum)
    berat = sum(1 for k, _a, _p in hasil.values() if KATEGORI_CEK[k] == "berat")
    sedang = sum(1 for k, _a, _p in hasil.values() if KATEGORI_CEK[k] == "sedang")
    ringan = len(hasil) - berat - sedang
    baris_r = [f"{'Dicek':<14}: {len(potongan) - len(belum) - len(diblok)}/{len(potongan)} potongan ({n_dicek}/{n_baris} baris)",
               f"{'Pengecek':<14}: " + ", ".join(f"{p.split(':', 1)[-1]} (skor {skor.get(p)})" for p in pilih)]
    if pindah:
        baris_r.append(f"{'Diganti':<14}: " + "; ".join(f"{a.split(':', 1)[-1]} -> {b.split(':', 1)[-1]}" for a, b in pindah))
    baris_r.append(f"{'Ditandai':<14}: {len(hasil)} baris (berat {berat}, sedang {sedang}, ringan {ringan})")
    baris_r.append(f"{'Diulang':<14}: {r.get('ulang', 0)} baris diterjemahkan ulang")
    if diblok:
        baris_r.append(f"{'Ditolak AI':<14}: {len(diblok)} potongan ditolak pengecek (isi sensitif/terlalu panjang), "
                       "dilewati; periksa sendiri lewat filter 'Belum dicek' di editor")
    if ditahan:
        baris_r.append(f"{'Ditahan':<14}: {len(ditahan)} potongan terlalu banyak tanda, periksa sendiri di editor")
    if id_belum:
        teks_b = f"{'Belum dicek':<14}: {len(id_belum)} baris (filter 'Belum dicek' di editor)"
        if habis and not BERHENTI.is_set() and SET.get("lanjut_otomatis", True):
            w = catat_lanjut_kuota(pr)
            teks_b += f"; lanjut otomatis ±{time.strftime('%H:%M', time.localtime(w))} setelah kuota pulih"
        elif habis:
            teks_b += "; jalankan Terjemahkan lagi setelah kuota pulih"
        baris_r.append(teks_b)
    UI.kotak("Cek kualitas", baris_r)
    r["belum"] = len(id_belum)
    return r


def _terapkan_temuan(pr, es, hasil, ditahan, habis, st):
    """Berat & sedang: terjemah ulang lewat jalur biasa dengan alasannya (bergeser: tetangga ikut). Ringan: catatan
    saja. Lalu hitung tanda palsu per pengecek (terjemahan ulang hampir sama dengan yang lama)."""
    import difflib
    ulang, alasan, ringan = set(), {}, 0
    for i, (kat, al, pid) in hasil.items():
        # draf mesin yang kaku diulang juga; begitu pula menu/pesan sistem/nama peta (tidak ikut Poles dialog, jadi
        # catatannya dulu tidak pernah dipakai: 並び替え "Menyortir", 朝の村 "Desa pagi")
        if KATEGORI_CEK[kat] == "ringan" and not es[i].get("draf_mesin") and es[i].get("kind") in ("dialog", "pilihan"):
            # kategori ikut ditulis: Poles mengenali 'kaku: ...' dan boleh menyusun ulang kalimatnya
            es[i]["cek_saran"] = (f"{kat.replace('_', ' ')}: {al}" if al else "kaku: terlalu harfiah")[:160]
            ringan += 1
            continue
        ulang.add(i)
        alasan.setdefault(i, []).append(_alasan_teks(kat, al))
        if kat == "bergeser":
            for j in (i - 1, i + 1):
                if 0 <= j < len(es) and baris_dicek(es[j]):
                    ulang.add(j)
                    alasan.setdefault(j, []).append("cek: baris tetangganya tertukar/bergeser, pastikan isi sesuai asli")
    if ringan:
        simpan_teks(pr, {**muat_entries(pr), "entries": es})
    lama = {i: es[i]["translation"] for i in ulang}
    if ulang:
        print(f"  [Cek kualitas] {len(ulang)} baris diterjemahkan ulang (ditandai berat/sedang dengan bukti).")
        for i in ulang:
            if SET.get("pertahankan_sapaan", True) and hitung_sapaan(lama[i]):
                alasan.setdefault(i, []).append("pertahankan sufiks sapaan (-san/-chan/-kun) dan Mr./Ms. seperti "
                                                "terjemahan sebelumnya: " + ", ".join(sorted(hitung_sapaan(lama[i]))))
        es.clear()                                    # versi lama tidak dipakai lagi: jangan ditahan selama terjemah ulang
        terjemah(pr, paksa=set(ulang), alasan=alasan)
        d_baru = muat_entries(pr)
        baru = d_baru["entries"]
        dijaga = [i for i in ulang if i < len(baru) and sapaan_hilang(lama[i], baru[i].get("translation") or "")]
        for i in dijaga:                              # terjemahan ulang membuang -san/-chan/Mr.: pakai yang lama
            baru[i]["translation"] = lama[i]
            baru[i]["cek_saran"] = "terjemahan ulang membuang sapaan (-san/-chan/Mr.), terjemahan lama dipertahankan"
        if dijaga:
            simpan_teks(pr, d_baru)
            print(f"  [Cek kualitas] {len(dijaga)} baris tetap memakai terjemahan lama karena terjemahan ulangnya "
                  "membuang sapaan (-san/-chan/Mr./Ms.).")
        # baris yang benar-benar berubah diperiksa pengecek SEKALI lagi (di Terjemahkan/QC berikutnya); yang sudah dua
        # kali diulang dianggap selesai supaya cek tidak berputar terus di baris yang sama
        putar = st.setdefault("putar", {})
        beres = []
        for i in ulang:
            if i < len(baru) and baru[i].get("translation") != lama[i]:
                k = _kunci_baris(baru[i])
                putar[k] = putar.get(k, 0) + 1
                if putar[k] >= 2:
                    beres.append(i)
        sblm = [e.get("translation") for e in baru]
        n_kembar = samakan_kembar(baru, {i: lama[i] for i in ulang})
        # salinan kalimat memakai terjemahan yang sama dengan baris yang diperiksa: tidak perlu dicek sendiri-sendiri
        beres += [i for i, e in enumerate(baru) if e.get("translation") != sblm[i]]
        catat_baris_dicek(pr, baru, beres)
        if n_kembar:
            simpan_teks(pr, d_baru)
            print(f"  [Cek kualitas] {n_kembar} baris kembar (kalimat & pembicara sama) ikut memakai terjemahan ulangnya.")
        simpan_t_akhir = False
        for i, (kat, al, pid) in hasil.items():
            if i not in lama or KATEGORI_CEK[kat] == "ringan":
                continue
            r = difflib.SequenceMatcher(None, lama[i], baru[i]["translation"]).ratio()
            p = st["palsu"].setdefault(pid, {"n": 0, "palsu": 0})
            p["n"] += 1
            if r >= 0.9:
                p["palsu"] += 1
                # terjemahan ulang tidak mengubah apa-apa: catatan pemeriksa diteruskan ke Poles (dan terlihat di
                # editor) agar kesalahannya tidak lenyap begitu saja
                # (hanya bila benar-benar sama: perubahan kecil seperti istilah yang dibetulkan sudah menjawab temuannya)
                if al and not baru[i].get("cek_saran") and lama[i].strip() == baru[i]["translation"].strip():
                    baru[i]["cek_saran"] = f"{kat.replace('_', ' ')}: {al}"[:160]
                    simpan_t_akhir = True
        if simpan_t_akhir:
            simpan_teks(pr, d_baru)
        for pid, p in st["palsu"].items():
            if p["n"] >= 12 and p["palsu"] > CEK_BATAS_PALSU * p["n"] and pid not in st["dihentikan"]:
                st["dihentikan"].append(pid)
                print(f"  [Cek] pengecek {pid} dihentikan: {p['palsu']} dari {p['n']} tandanya ternyata tidak perlu diubah.")
    laju = {}
    for i, (kat, al, pid) in hasil.items():
        laju[pid] = laju.get(pid, 0) + 1
    if len(laju) >= 2:
        nilai = sorted(laju.values())
        tengah = nilai[len(nilai) // 2]
        for pid, n in laju.items():
            if n > 2 * tengah and tengah:
                print(f"  [Cek] pengecek {pid} menandai jauh lebih banyak dari pengecek lain; periksa hasilnya di editor.")
    simpan_json(_file_cek(pr), st)
    for kp, pid, n in ditahan:
        print(f"  [Cek] potongan {kp} DITAHAN: {pid} menandai {n} baris (> 30%). Tidak diterjemahkan ulang; periksa sendiri.")
    return {"ditandai": len(hasil), "ulang": len(ulang), "ringan": ringan, "ditahan": len(ditahan), "habis": sorted(habis)}


def _tetangga(es, k, arah):
    f = es[k].get("file")
    for j in range(k + arah, k + 4 * arah, arah):
        if not 0 <= j < len(es) or es[j].get("file") != f:
            return ""
        if (es[j].get("original") or "").strip():
            return es[j]["original"].strip()
    return ""


def adegan_mirip(es, i, j):
    """Dua salinan kalimat yang sama berada di adegan serupa: satu bab/grup yang sama, berdekatan di file yang sama,
    atau baris sebelum/sesudahnya sama. Salinan di adegan lain dibiarkan (arti & nadanya bisa beda)."""
    a, b = es[i], es[j]
    if a.get("grup") and a.get("grup") == b.get("grup") and a.get("file") == b.get("file"):
        return True
    if a.get("file") == b.get("file") and abs(i - j) <= 40:
        return True
    sb, ss = _tetangga(es, i, -1), _tetangga(es, i, 1)
    return bool((sb and sb == _tetangga(es, j, -1)) or (ss and ss == _tetangga(es, j, 1)))


def samakan_kembar(es, lama):
    """Terjemahan ulang satu baris (cek kualitas / pass kedua) ikut dipakai salinannya: kalimat asli & pembicara sama
    dan terjemahannya masih versi lama yang sama. Dulu hanya baris yang ditandai yang berubah, jadi kalimat yang sama
    tampil dengan dua terjemahan (aku/Anda bercampur). Suntingan manual & baris yang dinilai tidak disentuh. -> jumlah"""
    n = 0
    # lawan bicara ikut kunci: kalimat sama dari tokoh yang sama ke orang lain bisa beda kata ganti
    kunci = lambda j: (es[j]["original"].strip(), (es[j].get("pembicara") or "").strip(),
                       (lawan_bicara(es, j) or "") if es[j].get("pembicara") else "")
    dicari = {kunci(i) for i in lama if i < len(es)}
    peta, asli_dicari = {}, {d[0] for d in dicari}
    for j, x in enumerate(es):
        if j not in lama and x["original"].strip() in asli_dicari and kunci(j) in dicari:
            peta.setdefault(kunci(j), []).append(j)
    for i, tl_lama in lama.items():
        if i >= len(es):
            continue
        e = es[i]
        baru = (e.get("translation") or "").strip()
        if not baru or baru == (tl_lama or "").strip():
            continue
        for j in peta.get(kunci(i), ()):
            x = es[j]
            if (x.get("translation") or "").strip() != (tl_lama or "").strip() or x.get("sumber") == "manual" \
                    or x.get("kamus") or x.get("tanda") in ("kunci", "ok") or not adegan_mirip(es, i, j):
                continue
            x["translation"], x["sumber"] = e["translation"], "kembar"
            n += 1
    return n


def _file_batch_cek(pr):
    return os.path.join(pr.kerja, "batch_cek.json")


def _cek_batch(pr, es, pola, potongan, cerita, tokoh, ist, bahasa, st):
    """Mode hemat AI: semua potongan dikirim sebagai satu pekerjaan Gemini Batch (model Batch yang sama dengan proses 1),
    hasilnya diambil di Terjemahkan berikutnya. Bab uji tidak dijalankan agar 100% lewat Batch."""
    f = _file_batch_cek(pr)
    if os.path.exists(f):
        job = baca_json(f)
        keadaan, balas = _batch_cek(job)
        if keadaan == "tunggu":
            print("  [Cek kualitas] pekerjaan Batch masih diproses Google; hasil diambil saat Terjemahkan berikutnya.")
            return {"potongan": len(potongan), "batch": "tunggu"}
        os.remove(f)
        if keadaan == "selesai":
            hasil = {}
            pid = "gemini:" + str(job.get("model") or "batch")
            for k, pk in enumerate(job["paket"]):
                baris = [tuple(b) for b in pk["baris"]]
                temuan = saring_temuan(urai_temuan(balas.get(f"p{k}", "")), baris, ist)
                if not terlalu_banyak_tanda(len(temuan), len(baris)):
                    for i, (kat, al) in temuan.items():
                        hasil[i] = (kat, al, pid)
                st["selesai"][pk["kp"]] = _sidik_potongan(es, [b[0] for b in baris])
                catat_baris_dicek(pr, es, [b[0] for b in baris])
            simpan_json(_file_cek(pr), st)
            return _terapkan_temuan(pr, es, hasil, [], set(), st)
    paket = []
    for kunci, kp, pot in potongan:
        baris = [(i, (es[i].get("pembicara") or "").strip(), _bersih(es[i]["original"], pola),
                  _bersih(es[i]["translation"], pola)) for i in pot]
        paket.append({"kp": kp, "baris": baris, "prompt": prompt_cek(baris, cerita, tokoh, ist, [i for i, *_r in baris if es[i].get("draf_mesin")])
                      + "\n\n" + sistem_cek(bahasa)})
    try:
        nama, model, ki = _batch_kirim(paket, None, f"oct cek {pr.nama}")
    except RuntimeError as ex:
        catat_batch_gagal(ex)
        print(f"  [Cek kualitas] Gemini Batch tidak bisa dipakai ({str(ex).split('. Mode hemat')[0][:120]}); "
              "cek dilanjutkan dengan cara biasa.")
        return None
    simpan_json(f, {"nama": nama, "model": model, "key": ki, "dibuat": time.time(),
                    "paket": [{"kp": p["kp"], "baris": p["baris"], "prompt": p["prompt"] if os.environ.get("PENERJEMAH_TES") else ""}
                              for p in paket]})
    print(f"  [Cek kualitas] {len(paket)} potongan dikirim sekaligus ke Gemini Batch ({model}); hasil diambil nanti.")
    return {"potongan": len(paket), "batch": "kirim"}


def ulang_penolakan(pr):
    """Terjemahan yang isinya penolakan/komentar batasan AI (tersimpan sebelum penyaringnya ada) diterjemahkan ulang.
    Penolakan baru langsung ditolak parse_balasan, jadi baris ini dicoba model lain / mesin. -> jumlah yang beres."""
    data = muat_entries(pr)
    if not data:
        return 0
    es = data["entries"]
    # termasuk sisa QC yang terhenti: penolakan yang sudah dikosongkan (tl_tolak) tapi belum terisi lagi
    ids = [i for i, e in enumerate(es) if e.get("sumber") not in ("manual", "mesin") and (
        penolakan_ai(e.get("translation") or "", e.get("original"))
        or (e.get("tl_tolak") and (not (e.get("translation") or "").strip() or e["translation"] == e["original"])))]
    if not ids:
        return 0
    print(f"  [QC] {len(ids)} terjemahan berisi penolakan AI (bukan terjemahan): diterjemahkan ulang.")
    for i in ids:
        if penolakan_ai(es[i].get("translation") or "", es[i].get("original")):
            es[i]["tl_tolak"] = es[i]["translation"]
        es[i]["translation"] = ""                        # kosong: tidak dipakai sebagai acuan / tidak diinject
    simpan_teks(pr, data)
    terjemah(pr, paksa=set(ids), alasan={i: ["terjemahan sebelumnya berupa penolakan AI; terjemahkan kalimat fiksi ini "
                                              "apa adanya dengan bahasa yang wajar, tanpa komentar"] for i in ids})
    baru = muat_entries(pr)["entries"]
    tetap = {baru[i]["original"] for i in ids if not (baru[i].get("translation") or "").strip()
             or baru[i]["translation"] == baru[i]["original"] or penolakan_ai(baru[i]["translation"], baru[i]["original"])}
    if tetap and (SET.get("mesin_saat_tolak", True) or SET.get("mode_mesin", "ai") in ("cadangan", "campur")) \
            and not BERHENTI.is_set():
        try:                                             # tetap ditolak semua model AI: Google/DeepL (ditandai 'mesin')
            isi_dengan_mesin(pr, hanya_asli=tetap)
        except Exception as ex:
            print(f"  [QC] cadangan mesin dilewati: {ex}")
    baru = muat_entries(pr)["entries"]
    beres = sum(1 for i in ids if (baru[i].get("translation") or "").strip()
                and not penolakan_ai(baru[i]["translation"], baru[i]["original"])
                and baru[i]["translation"] != baru[i]["original"])
    try:
        catat_rapi_lama(pr, tolak=len(ids) - beres)
    except Exception:
        pass
    print(f"  [QC] {beres} dari {len(ids)} sekarang terjemahan biasa"
          + (f"; {len(ids) - beres} masih kosong (isi sendiri di editor, atau coba lagi saat model lain tersedia)." if beres < len(ids) else "."))
    return beres


def ulang_letak(pr):
    """Kode yang salah tempat: dibetulkan tanpa AI bila polanya jelas; lalu AI mencocokkan letaknya tanpa mengubah kata-katanya; yang
    masih salah diterjemahkan ulang sekali (baris yang sudah pernah diulang karena ini tidak diulang lagi; tetap terlihat di
    Cek mutu). -> (dibetulkan, diterjemahkan ulang)"""
    data = muat_entries(pr)
    if not data or not SET.get("rapikan_letak_kode", True):
        return 0, 0
    es, pola = data["entries"], pola_engine(pr)
    n = sum(rapikan_letak_semua(es, pola))
    if n:
        simpan_teks(pr, data)
    n_cocok = 0
    try:
        n_cocok = cocokkan_letak(pr, [i for i, e in enumerate(es) if baris_dicek(e)], minimal=99)[0]      # kata-katanya tetap, hanya letak kodenya
    except Exception:
        catat_galat_diam()
    data = muat_entries(pr)
    es = data["entries"]
    ids = [i for i, e in enumerate(es) if baris_dicek(e) and e.get("sumber") != "manual" and not e.get("letak_ulang")
           and pola.search(e["original"]) and nilai_letak(e["original"], e["translation"], pola)]
    for i in ids:
        es[i]["letak_ulang"] = 1
    if n or ids:
        simpan_teks(pr, data)
    if n:
        print(f"  [QC] {n} kalimat yang kodenya salah tempat dibetulkan tanpa AI.")
    if ids:
        print(f"  [QC] {len(ids)} kalimat yang warna/jedanya belum pasti diterjemahkan ulang.")
        terjemah(pr, paksa=set(ids), alasan={i: ["kode warna/jeda di terjemahan sebelumnya salah tempat"] for i in ids})
    return n + n_cocok, len(ids)


def jalankan_qc(pr, ulang=False):
    """Menu QC terjemahan: sesi cek kualitas (proses 2) dijalankan sendiri, tanpa menerjemahkan ulang. Hanya baris
    yang dinilai salah oleh pengecek yang diterjemahkan ulang. ulang=False: bagian yang sudah dicek dan tidak berubah
    dilewati (lanjut dari sesi sebelumnya); ulang=True: catatan sesi sebelumnya diabaikan, semua bagian dicek lagi."""
    data = muat_entries(pr)
    if not data:
        print("Teks game ini belum diambil. Jalankan Ambil teks dan Terjemahkan dulu.")
        return None
    es = data["entries"]
    ingat_lain(es, pola_engine(pr))
    n = sum(1 for e in es if baris_dicek(e))
    if not n:
        print("Belum ada terjemahan yang bisa dicek. Jalankan Terjemahkan dulu.")
        return None
    kosong = sum(1 for e in es if e.get("kind") in ("dialog", "pilihan") and e["original"].strip()
                 and not e["translation"].strip() and not e.get("dilewati"))
    print(f"\n== QC TERJEMAHAN: {pr.nama} ({'ulang dari awal' if ulang else 'lanjut dari sesi sebelumnya'}) ==")
    print(f"  {n} baris terjemahan dicek; terjemahan yang benar tidak diubah, hanya baris yang salah diterjemahkan ulang.")
    if kosong:
        print(f"  [Info] {kosong} baris belum diterjemahkan tidak ikut dicek (jalankan Terjemahkan untuk mengisinya).")
    if not cek_aktif():
        print("  [Info] Cek kualitas otomatis sesudah Terjemahkan sedang mati di Pengaturan; menu ini tetap menjalankannya.")
    try:
        rapikan_terjemahan_lama(pr)               # game dari versi lama: kurung/kutip & ringkasan dirapikan sekali
    except Exception:
        catat_galat_diam()
    try:
        n_t = ulang_penolakan(pr)                 # terjemahan lama yang isinya penolakan AI: diterjemahkan ulang dulu
    except KeyboardInterrupt:
        raise
    except Exception as ex:
        n_t = 0
        print(f"  [QC] penolakan AI dilewati: {ex.__class__.__name__}: {str(ex)[:120]}")
    try:
        ulang_letak(pr)
    except KeyboardInterrupt:
        raise
    except Exception as ex:
        print(f"  [QC] letak kode dilewati: {ex.__class__.__name__}: {str(ex)[:120]}")
    alur_tandai(pr, "cek", "jalan")               # kartu tahap di layar game ikut bergerak saat QC dijalankan sendiri
    try:
        hasil = cek_kualitas(pr, paksa_ulang=ulang)
    except Exception as ex:
        alur_tandai(pr, "cek", "gagal", ex.__class__.__name__)
        raise
    if not BERHENTI.is_set():                     # dihentikan: tetap tercatat 'jalan', tampil sebagai terhenti
        alur_hasil_cek(pr, hasil)
    if n_t and isinstance(hasil, dict):
        hasil = dict(hasil, penolakan=n_t)
    if SET.get("qc_persingkat", True) and not BERHENTI.is_set():
        try:
            n_s = persingkat_meluber(pr)          # dialog yang tidak muat di kotak (engine tanpa pemecah halaman)
            if n_s and isinstance(hasil, dict):
                hasil = dict(hasil, dipersingkat=n_s)
        except KeyboardInterrupt:
            raise
        except Exception as ex:
            print(f"  [Kotak dialog] dilewati: {ex.__class__.__name__}: {str(ex)[:120]}")
    return hasil


def perlu_cek_otomatis(pr):
    """Cek kualitas otomatis setelah Terjemahkan: setelan aktif, tidak ada baris dialog yang masih kosong, dan cukup
    banyak baris (>= 30)."""
    if str(SET.get("cek_kualitas", "otomatis")).lower() in ("mati", "false", "0", "off"):
        return False
    data = muat_entries(pr)
    if not data:
        return False
    es = data["entries"]
    if any(e.get("kind") in ("dialog", "pilihan") and e["original"].strip() and not e["translation"].strip()
           and not (e.get("dirujuk") and not e.get("boleh")) for e in es):
        return False
    ingat_lain(es, pola_engine(pr))
    return sum(1 for e in es if baris_dicek(e)) >= 30
