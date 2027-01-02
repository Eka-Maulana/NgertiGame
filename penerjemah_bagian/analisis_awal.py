# Bagian dari penerjemah.py (analisis_awal). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# ANALISIS AWAL: ringkasan cerita + tokoh (nama terkunci, gaya bicara per tokoh)
# ==========================================================
def file_ringkas(pr):
    return os.path.join(pr.kerja, "ringkasan.txt")


_RE_TOKOH = re.compile(r"^\s*[-*•]?\s*(.+?)\s*(?:->|=>|→|=)\s*(.+?)\s*$")
# AI kadang menulis istilah/catatan di dalam daftar tokoh: "Istilah khusus: Covenant -> Perjanjian, Souls -> Jiwa, ..."
_RE_JUDUL_ISTILAH = re.compile(r"^\s*[-*•]?\s*(?:daftar\s+)?(?:istilah|glosarium|glossary|(?:special\s+|key\s+)?terms?|terminology|kosakata|padanan)\b"
                               r"[^:：=>→|]{0,40}[:：]\s*", re.I)
_RE_JUDUL_CATATAN = re.compile(r"^\s*[-*•]?\s*(?:catatan|notes?|hubungan|sebutan|panggilan|relationships?)\b[^:：=>→|]{0,40}[:：]\s*", re.I)
_RE_PANAH = re.compile(r"\s*(?:->|=>|→)\s*")


def _pasangan_sebaris(t):
    """'Covenant -> Perjanjian, Souls -> Jiwa.' -> [("Covenant", "Perjanjian"), ("Souls", "Jiwa")]"""
    out = []
    for x in re.split(r"\s*[,;、|]\s*(?=[^,;、|]*?(?:->|=>|→))", t):
        p = _RE_PANAH.split(x.strip(), maxsplit=1)
        if len(p) == 2 and p[0].strip() and p[1].strip(" ."):
            out.append((p[0].strip(" \"'“”"), p[1].strip().rstrip(".").strip(" \"'“”")))
    return out


def _baris_tokoh(baris):
    """Baris daftar tokoh -> [(asli, latin, sisa)]. Baris di bawah judul 'Istilah khusus:' diberi judulnya, lihat pisah_istilah_tokoh."""
    out, judul = [], ""
    for b in baris:
        if b.strip().startswith("#"):
            continue
        m = _RE_TOKOH.match(b)
        if not m:
            if _RE_KEPALA_TOKOH.match(b):
                judul = ""
            elif (_RE_JUDUL_ISTILAH.match(b) or _RE_JUDUL_CATATAN.match(b)) and b.strip()[-1] in ":：":
                judul = b.strip().lstrip("-*• ") + " "
            continue
        asli, (latin, _, sisa) = re.sub(r"^\d+[.)][ \t]*", "", m.group(1)).strip(), m.group(2).partition("|")
        if asli and latin.strip():
            if _RE_JUDUL_ISTILAH.match(asli) or _RE_JUDUL_CATATAN.match(asli):
                judul = ""
            out.append((judul + asli, latin.strip(), sisa.strip()))
    return out


def pisah_istilah_tokoh(daftar):
    """Baris istilah/catatan yang tercampur di daftar tokoh dipisahkan; beberapa tokoh dalam satu baris dipecah.
    -> (tokoh, [(istilah, terjemahan)], [catatan])"""
    tokoh, ist, cat = [], [], []
    for a, l, s in daftar:
        utuh = f"{a} -> {l}" + (f" | {s}" if s else "")
        m = _RE_JUDUL_ISTILAH.match(a)
        if m:
            ist += [(x, t) for x, t in _pasangan_sebaris(utuh[m.end():]) if len(x) <= 40 and len(t) <= 60 and "=" not in x]
            continue
        if _RE_JUDUL_CATATAN.match(a):
            cat.append(utuh)
            continue
        if _RE_PANAH.search(l):
            p = _pasangan_sebaris(f"{a} -> {l}")
            if len(p) > 1 and all(len(x) <= 30 and len(t) <= 40 and not re.search(r"[()（）]", x + t) for x, t in p):
                tokoh += [(x, t, "") for x, t in p[:-1]] + [(*p[-1], s)]
                continue
        tokoh.append((a, l, s))
    return tokoh, ist, cat


def tambah_istilah(pr, pasangan):
    """Istilah baru ditaruh di istilah.txt sebagai istilah biasa; yang sudah ada tidak diubah. -> jumlah yang ditambah"""
    item = istilah_daftar(pr)
    ada = {x["asli"].lower() for x in item}
    n = 0
    for a, t in pasangan:
        if a.lower() not in ada and not baris_penolakan(t, a):
            ada.add(a.lower())
            item.append({"asli": a, "tl": t, "auto": False})
            n += 1
    if n:
        istilah_tulis(pr, item)
    return n


def rapikan_istilah_tokoh(pr):
    """Hasil analisis versi lama: 'Istilah khusus: Covenant' yang tersimpan sebagai nama tokoh dipecah jadi istilah biasa.
    -> jumlah baris keliru yang dirapikan"""
    n, baru = 0, []
    f = file_ringkas(pr)
    if os.path.exists(f):
        bagian = re.split(r"(?im)^\s*TOKOH\s*:?\s*$", _baca(f, encoding="utf-8-sig"), maxsplit=1)
        semua = _baris_tokoh(bagian[1].splitlines()) if len(bagian) > 1 else []
        tokoh, ist, cat = pisah_istilah_tokoh(semua)
        if tokoh != semua:
            shutil.copy2(f, f + ".bak")
            tulis_ringkasan(pr, "\n".join([bagian[0].strip()] + cat), tokoh)
            baru += ist
            n += 1
    item = istilah_daftar(pr)
    sisa = []
    for x in item:
        # hanya baris yang jelas salah baca: berjudul "Istilah ...:" atau terjemahannya masih memuat pasangan lain
        if x["tl"] and (_RE_JUDUL_ISTILAH.match(x["asli"]) or _RE_JUDUL_CATATAN.match(x["asli"])
                        or (x.get("auto") and _RE_PANAH.search(x["tl"]))):
            tokoh, ist, _c = pisah_istilah_tokoh([(x["asli"], x["tl"], "")])
            if tokoh != [(x["asli"], x["tl"], "")]:
                baru += ist
                sisa += [{"asli": a, "tl": t, "auto": True} for a, t, _s in tokoh]
                n += 1
                continue
        sisa.append(x)
    if sisa != item:
        istilah_tulis(pr, sisa)
    if baru:
        tambah_istilah(pr, baru)
    return n


_RE_TOLAK_RING = re.compile(
    r"batas(?:an)? keamanan|pedoman (?:keamanan|konten|penggunaan)|kebijakan (?:keamanan|konten|penggunaan)|"
    r"safety (?:guidelines|policy|restrictions)|content policy|"
    r"(?:saya |aku |i )?(?:tidak (?:dapat|bisa)|cannot|can't|can’t|unable to) (?:membantu|memenuhi|memproses|membuat|"
    r"memberikan|melanjutkan|help|fulfill|assist|provide|create)|"
    r"melanggar (?:kebijakan|pedoman)|violates? (?:my|the|our) (?:policy|policies|guidelines)", re.I)


def teks_penolakan(t):
    """Balasan AI berupa penolakan/penjelasan batasan, bukan ringkasan cerita (game dewasa). Dulu tersimpan sebagai
    ringkasan, lalu ikut dikirim sebagai konteks ke setiap permintaan terjemahan."""
    s = (t or "").strip()
    if not s:
        return False
    low = s.lower()
    if any(p in low for p in POLA_TOLAK):
        return True
    return len(_RE_TOLAK_RING.findall(s)) >= 1 and not re.search(r"(?im)^[ \t]*CERITA[ \t]*:", s)


def baca_ringkasan(pr):
    """-> (cerita:str, tokoh:[(asli, latin, sisa)]). 'latin' = '=' berarti nama dipertahankan persis seperti aslinya."""
    f = file_ringkas(pr)
    if not os.path.exists(f):
        return "", []
    cerita, baris_t, di_tokoh = [], [], False
    for b in _baca(f, encoding="utf-8-sig").splitlines():
        if re.match(r"^\s*TOKOH\s*:?\s*$", b, re.I):
            di_tokoh = True
            continue
        if not di_tokoh:
            if b.strip():
                cerita.append(b.strip())
            continue
        baris_t.append(b)
    tokoh, _ist, catatan = pisah_istilah_tokoh(_baris_tokoh(baris_t))
    cerita = "\n".join(cerita + catatan)
    if teks_penolakan(cerita):
        cerita = ""                    # penolakan AI yang terlanjur tersimpan: jangan dipakai sebagai konteks
    # ejaan yang meleburkan sebutan ke nama ("stik drum Genji") tidak disalin AI dari ringkasan: ditulis aslinya
    for asli, latin, _s in tokoh:
        if latin != "=" and len(latin) >= 3 and not ejaan_nama_wajar(asli, latin):
            cerita = re.sub(r"(?<![A-Za-z])" + re.escape(latin) + r"(?![A-Za-z])", asli, cerita)
    return cerita, tokoh


def bersihkan_ringkasan_tolak(pr):
    """ringkasan.txt yang isinya penolakan AI: disalin ke ringkasan_ditolak.txt, lalu dihapus (tanpa tokoh, supaya
    analisis dibuat ulang) atau ditulis ulang tanpa cerita (tokoh dipertahankan). -> True bila dibersihkan."""
    f = file_ringkas(pr)
    if not os.path.exists(f):
        return False
    try:
        isi = _baca(f, encoding="utf-8-sig")
    except OSError:
        return False
    bagian = re.split(r"(?im)^\s*TOKOH\s*:?\s*$", isi, maxsplit=1)
    if not teks_penolakan(bagian[0]):
        return False
    try:
        shutil.copy2(f, os.path.join(pr.kerja, "ringkasan_ditolak.txt"))
    except OSError:
        pass
    _c, tokoh = baca_ringkasan(pr)
    if tokoh:
        tulis_ringkasan(pr, "", tokoh)
    else:
        os.remove(f)
    print("[Info] Ringkasan cerita sebelumnya berisi penolakan AI (bukan ringkasan); "
          + ("ceritanya dikosongkan, daftar tokoh dipertahankan." if tokoh else "dibuang dan akan dibuat ulang."))
    return True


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
            if latin != "=" and not ejaan_nama_wajar(asli, latin):
                # ejaan analisis meleburkan sebutan ke nama (ゲンじい -> Genji): jangan disalin AI ke dialog/kotak nama
                ms = makna_sebutan(asli)
                nama = ms or "(nama + sebutan: sebutannya diterjemahkan, nama tetap)"
            out.append(f"{asli} -> {nama}" + (f" | {sisa}" if sisa else "") + (" (nama tidak diubah)" if latin == "=" else ""))
            if len(out) >= maks:
                break
    return out


# Profil tokoh: tampilan terstruktur dari blok TOKOH di ringkasan.txt (satu sumber, dibaca AI lewat tokoh_relevan).
_GENDER = {"perempuan": "perempuan", "wanita": "perempuan", "cewek": "perempuan", "female": "perempuan", "f": "perempuan",
           "laki-laki": "laki-laki", "lelaki": "laki-laki", "pria": "laki-laki", "cowok": "laki-laki", "male": "laki-laki",
           "m": "laki-laki", "?": "", "-": ""}


def _urai_profil(sisa):
    """'perempuan | aku-kamu, lembut | contoh: "..."' -> {gender, gaya, contoh}."""
    bag = [b.strip() for b in (sisa or "").split("|")]
    gender, gaya, contoh = "", [], ""
    for i, b in enumerate(bag):
        if not b:
            continue
        if i == 0 and b.lower() in _GENDER:
            gender = _GENDER[b.lower()]
        elif re.match(r"(?i)^contoh\s*:", b):
            contoh = b.split(":", 1)[1].strip()
        else:
            gaya.append(b)
    return {"gender": gender, "gaya": " | ".join(gaya), "contoh": contoh}


def _gabung_profil(p):
    bag = [p.get("gender") or "?"] if (p.get("gender") or p.get("gaya") or p.get("contoh")) else []
    gaya = re.sub(r"\s*\|\s*", ", ", (p.get("gaya") or "").replace("\n", " ").strip())
    if gaya:
        bag.append(gaya)
    contoh = (p.get("contoh") or "").replace("\n", " ").replace("|", "/").strip()
    if contoh:
        bag.append("contoh: " + contoh)
    return " | ".join(bag)


def profil_tokoh_data(pr):
    """-> {cerita, tokoh:[{asli, latin, gender, gaya, contoh}], pembicara:[{nama, n, ada}]} (pembicara terbanyak dulu)."""
    cerita, tokoh = baca_ringkasan(pr)
    daf = [dict(asli=a, latin=("" if l == "=" else l), tetap=(l == "="), **_urai_profil(s)) for a, l, s in tokoh]
    hitung = Counter()
    data = muat_teks(pr) if ada_teks(pr) else None
    for e in (data or {}).get("entries", []):
        p = (e.get("pembicara") or "").strip()
        if p and len(p) <= 40:
            hitung[p] += 1
    ada = {t["asli"] for t in daf}
    pem = [{"nama": n, "n": c, "ada": n in ada, **({"umum": True} if pembicara_umum(n) else {})} for n, c in hitung.most_common(300)]
    try:                                           # catatan gaya dari koreksimu (hanya dibaca, dibangun ulang tiap Terjemahkan)
        pel = pelajaran_game(pr, (data or {}).get("entries", []), simpan=False)["tokoh"]
    except Exception:
        pel = {}
    for t in daf:
        x = pel.get(t["asli"]) or {}
        t["pelajaran"] = list(x.get("catatan") or [])
        t["pelajaran_contoh"] = list(x.get("contoh") or [])
        t["pelajaran_dari"] = x.get("dari") or ""
    return {"cerita": cerita, "tokoh": daf, "pembicara": pem}


_RE_PEMBICARA_UMUM = re.compile(
    r"(?i)^(?:[\W_]+|(?:every(?:one|body)|all|both|crowd|people|villagers|narrat(?:or|ion)|system|voices?|unknown|someone|nobody|semua(?: orang)?|narator|"
    r"全員|みんな|皆|一同|ナレーション|システム|謎の声|旁白|众人|大家|系统|모두|내레이션|시스템)[\W_]*)$")


def pembicara_umum(nama):
    """'Everyone', '???', narator: bukan satu tokoh, jadi gaya bicaranya tidak bisa disamakan."""
    return bool(_RE_PEMBICARA_UMUM.match((nama or "").strip()))


PROFIL_PER_KIRIM, PROFIL_CONTOH = 30, 6


def _contoh_ucapan(daftar, n=PROFIL_CONTOH):
    """Beberapa ucapan yang mewakili: tersebar di seluruh naskah, bukan yang terlalu pendek, tidak berulang."""
    unik = list(dict.fromkeys(t for t in daftar if len(t) >= 2))
    bagus = [t for t in unik if 12 <= len(t) <= 160] or unik
    if len(bagus) > n:
        bagus = [bagus[round(k * (len(bagus) - 1) / (n - 1))] for k in range(n)]
    return [t[:140] for t in bagus]


def _prompt_profil(pot, cerita, istilah):
    """pot: [(nomor, nama, [ucapan])]"""
    id_ = not tujuan_en()
    return ((f"Ringkasan cerita:\n{cerita[:700]}\n\n" if cerita and cerita.strip() != "CERITA: -" else "")
            + ("Ejaan yang sudah dipakai: " + "; ".join(istilah) + "\n\n" if istilah else "")
            + "Tebak profil tiap tokoh game di bawah dari cuplikan ucapannya. Satu baris per tokoh, format PERSIS:\n"
            "nomor | penulisan nama | gender | gaya bicara\n"
            f"- penulisan nama: nama orang ditulis dengan huruf Latin dan JANGAN diartikan; sebutan umum (Old Man, Vendor, 店員) diterjemahkan ke {nama_tujuan()}; "
            "tulis = bila dipertahankan persis.\n"
            "- gender: perempuan, laki-laki, atau ? bila tidak yakin (jangan asal menebak).\n"
            + ("- gaya bicara: pasangan kata ganti (aku-kamu / gue-lo / saya-Anda), lalu 1-4 kata sifat bicaranya. Contoh: aku-kamu, ceria, blak-blakan\n" if id_ else
               "- gaya bicara: 2-5 words in English. Example: casual, cheerful, blunt\n")
            + _NETRAL + "Tanpa kalimat pembuka, tanpa markdown.\n\n"
            + "\n".join(f"{n}. {nama}\n" + "\n".join("   - " + u for u in ucapan) for n, nama, ucapan in pot) + "\n")


def _urai_isi_profil(teks, pot):
    """-> {nama: {latin, tetap, gender, gaya}}"""
    nama_ke, out = {str(n): nama for n, nama, _ in pot}, {}
    for b in (teks or "").splitlines():
        m = re.match(r"^[\s*`|-]*(\d+)[\s*`.)]*\|\s*(.+)$", b.strip())
        nama = nama_ke.get(m.group(1)) if m else None
        if not nama or nama in out:
            continue
        x = [y.strip(" *`").strip() for y in m.group(2).strip(" |").split("|")]
        if len(x) < 2:
            continue
        if len(x) > 3 and x[0] == nama:                        # AI mengulang nama aslinya di kolom pertama
            x = x[1:]
        latin, gender = re.split(r"\s*->\s*", x[0])[-1].strip()[:60], _GENDER.get(x[1].lower().strip(" ."), "")
        gaya = ", ".join(y for y in x[2:] if y and y not in "?-")
        tetap = latin == "=" or latin == nama
        if teks_penolakan(gaya) or "\n" in gaya:
            gaya = ""
        if not tetap and (not latin or latin in "?-" or (not ejaan_nama_wajar(nama, latin))):
            latin = ""
        out[nama] = {"latin": "" if tetap else latin, "tetap": tetap, "gender": gender, "gaya": gaya[:120].strip(" ,")}
    return out


def isi_profil_ai(pr, nama):
    """Profil beberapa pembicara sekaligus ditebak AI dari ucapannya (30 tokoh per permintaan). Tidak menyimpan apa-apa: hasilnya
    diperiksa pengguna dulu. -> {"hasil": [{asli, latin, tetap, gender, gaya, contoh, n, umum}], "gagal": [nama], "sebab": str}"""
    pilih = [n for n in dict.fromkeys((x or "").strip() for x in nama or []) if n]
    if not pilih:
        raise ValueError("Pilih dulu tokohnya.")
    if not ada_teks(pr):
        raise ValueError("Teks game belum diambil. Jalankan Ambil teks dulu.")
    pola, ucapan, jumlah, mau = pola_engine(pr), defaultdict(list), Counter(), set(pilih)
    for e in muat_teks(pr)["entries"]:
        p = (e.get("pembicara") or "").strip()
        if p in mau:
            jumlah[p] += 1
            t = re.sub(r"\s+", " ", _bersih(e.get("original") or "", pola)).strip()
            if t.startswith(p):                                # nama yang ikut di baris pertama dialog
                t = t[len(p):].lstrip(" :：「")
            if t:
                ucapan[p].append(t)
    ist = {a: t for a, t in baca_istilah(pr)}
    cerita = baca_ringkasan(pr)[0]
    pot = [(k, n, _contoh_ucapan(ucapan[n])) for k, n in enumerate(pilih, 1) if ucapan.get(n)]
    gagal, hasil, sebab = [n for n in pilih if not ucapan.get(n)], {}, ""

    def kirim(bag, ulang=True):
        nonlocal sebab
        if BERHENTI.is_set():
            return
        pakai = [f"{n} = {ist[n]}" for _, n, _ in bag if ist.get(n)]
        for hindar in ({"kecil"} | pengecek_kecuali(), pengecek_kecuali()):           # model kecil hanya bila tidak ada yang lain
            teks, _label, st = panggil_ai(_prompt_profil(bag, cerita, pakai), "Kamu editor naskah game. Jawab hanya dengan format yang diminta.",
                                          suhu=0.2, baris=len(bag), hindari=hindar)
            if st != "HABIS":
                break
        if st == "OK":
            h = _urai_isi_profil(teks, bag)
            hasil.update(h)
            kurang = [x for x in bag if x[1] not in h]
            if kurang and ulang:
                kirim(kurang, False)
        elif st == "BLOK" and len(bag) > 1:                    # satu tokoh ditolak AI tidak menggagalkan yang lain
            kirim(bag[:len(bag) // 2], ulang)
            kirim(bag[len(bag) // 2:], ulang)
        else:
            sebab = "ditolak AI" if st == "BLOK" else "kuota AI habis atau server sibuk"

    for k in range(0, len(pot), PROFIL_PER_KIRIM):
        kirim(pot[k:k + PROFIL_PER_KIRIM])
        if sebab.startswith("kuota"):
            break
    if pot and not hasil:
        raise RuntimeError("AI sedang tidak bisa dipakai (" + (sebab or "jawabannya tidak terbaca") + "). Coba lagi nanti.")
    out = []
    for n in pilih:
        if n in hasil:
            p = dict(asli=n, contoh="", n=jumlah[n], umum=pembicara_umum(n), **hasil[n])
            if ist.get(n):                                     # ejaan yang sudah dikunci pengguna tetap dipakai
                p["latin"], p["tetap"] = ("", True) if ist[n] in ("=", n) else (ist[n], False)
            out.append(p)
        elif n not in gagal:
            gagal.append(n)
    return {"hasil": out, "gagal": gagal, "sebab": sebab}


def profil_tokoh_simpan(pr, cerita, daftar):
    """Tulis ulang ringkasan.txt dari profil (urutan dipertahankan) + perbarui nama terkunci di istilah."""
    tokoh, sudah = [], set()
    for p in daftar or []:
        asli = (p.get("asli") or "").replace("\n", " ").strip()
        if not asli or asli in sudah or "->" in asli:
            continue
        sudah.add(asli)
        latin = "=" if p.get("tetap") else ((p.get("latin") or "").replace("\n", " ").replace("|", "/").strip() or "=")
        tokoh.append((asli, latin, _gabung_profil(p)))
    if cerita is None:
        cerita = baca_ringkasan(pr)[0]
    os.makedirs(pr.kerja, exist_ok=True)
    tulis_ringkasan(pr, cerita or "", tokoh)
    tulis_istilah_tokoh(pr, tokoh)
    return len(tokoh)


_AWAL, _AKHIR = "# >>> otomatis dari analisis cerita (boleh diedit; baris di luar blok ini tidak disentuh)", "# <<< akhir blok analisis"


# sebutan kekerabatan/julukan di belakang nama (ゲンじい = Kakek Gen / Gen-jii): ejaan yang meleburkannya ke nama
# ("Genji") mengubah tokoh, jadi tidak dikunci (AI memilih sesuai konteks tiap baris)
_SUF_KERABAT = re.compile(r"(?:じい|じいちゃん|じいさん|爺|爺さん|ばあ|ばあちゃん|ばあさん|婆|にい|にいちゃん|兄|兄ちゃん|"
                          r"ねえ|ねえちゃん|姉|姉ちゃん|おじ|おば|叔父|叔母|先生|先輩|師匠|さん|様|ちゃん|くん|君|"
                          r"师父|师傅|掌柜|老板|大哥|大姐|爷爷|奶奶|师兄|师姐|前辈|"
                          r"할아버지|할머니|아저씨|아줌마|선생님|선배|형|누나|오빠|언니|씨|님)$")
_KATA_KERABAT = re.compile(r"(?i)\b(?:kakek|nenek|kak|kakak|abang|bang|paman|om|bibi|tante|guru|juragan|bos|boss|senior|"
                           r"pak|bu|tuan|nona|grandpa|gramps|granny|grandma|old man|uncle|aunt|brother|sister|bro|sis|"
                           r"master|teacher|shopkeeper|mister|sir|madam)\b|"
                           r"-(?:jii|jiisan|jiichan|baa|baasan|baachan|nii|niisan|nee|neesan|san|sama|chan|kun|dono|"
                           r"senpai|sensei|shishou|ssi|nim)\b")


_RR_AWAL = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"]
_RR_VOKAL = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi", "yu",
             "eu", "ui", "i"]
_RR_AKHIR = ["", "k", "k", "k", "n", "n", "n", "t", "l", "k", "m", "l", "l", "l", "p", "l", "m", "p", "p", "t", "t", "ng",
             "t", "t", "k", "t", "p", "t"]
_MARGA_KO = {"이": "Lee", "박": "Park", "김": "Kim", "최": "Choi", "정": "Jung", "강": "Kang", "조": "Cho", "윤": "Yoon",
             "장": "Jang", "임": "Lim", "한": "Han", "오": "Oh", "서": "Seo", "신": "Shin", "권": "Kwon", "황": "Hwang",
             "안": "Ahn", "송": "Song", "류": "Ryu", "유": "Yoo", "전": "Jeon", "홍": "Hong", "문": "Moon", "백": "Baek"}


def romanisasi_ko(nama):
    """Romanisasi Revisi sederhana untuk nama Hangul (per suku kata; marga umum memakai ejaan lazim): 김민지 -> Kim Minji.
    None bila bukan nama Hangul 2-4 suku kata."""
    n = (nama or "").strip()
    if not re.fullmatch(r"[\uac00-\ud7a3]{2,4}", n):
        return None

    def suku(c):
        k = ord(c) - 0xAC00
        return _RR_AWAL[k // 588] + _RR_VOKAL[(k % 588) // 28] + _RR_AKHIR[k % 28]
    if len(n) == 3 and n[0] in _MARGA_KO:
        return _MARGA_KO[n[0]] + " " + "".join(suku(c) for c in n[1:]).capitalize()
    return "".join(suku(c) for c in n).capitalize()


def _lentur_ko(x):
    x = re.sub(r"[^a-z]", "", (x or "").lower())
    for a, b in (("woo", "u"), ("oo", "u"), ("eo", "o"), ("ou", "o"), ("u", "o"), ("ee", "i"), ("lee", "i"), ("rh", "r")):
        x = x.replace(a, b)
    return x


def ejaan_ko(asli, latin):
    """Nama Hangul: ejaan analisis/AI yang tidak cocok (walau dilonggarkan: Jiwoo = Jiu, Youngchul = Yeongcheol) dengan
    Romanisasi Revisi diganti RR (dulu ejaan salah model lemah terkunci di semua baris). -> ejaan yang dipakai."""
    rr = romanisasi_ko(asli)
    if not rr or not latin or _lentur_ko(latin) == _lentur_ko(rr):
        return latin
    # marga + nama: cukup nama depannya yang cocok (Minji untuk 김민지)
    if len(asli.strip()) == 3 and _lentur_ko(latin) == _lentur_ko(rr.split(" ")[-1]):
        return latin
    return rr


_KANA_DUA = {"キャ": "kya", "キュ": "kyu", "キョ": "kyo", "シャ": "sha", "シュ": "shu", "ショ": "sho", "チャ": "cha",
             "チュ": "chu", "チョ": "cho", "ニャ": "nya", "ニュ": "nyu", "ニョ": "nyo", "ヒャ": "hya", "ヒュ": "hyu",
             "ヒョ": "hyo", "ミャ": "mya", "ミュ": "myu", "ミョ": "myo", "リャ": "rya", "リュ": "ryu", "リョ": "ryo",
             "ギャ": "gya", "ギュ": "gyu", "ギョ": "gyo", "ジャ": "ja", "ジュ": "ju", "ジョ": "jo", "ビャ": "bya",
             "ビュ": "byu", "ビョ": "byo", "ピャ": "pya", "ピュ": "pyu", "ピョ": "pyo", "ティ": "ti", "ディ": "di",
             "ファ": "fa", "フィ": "fi", "フェ": "fe", "フォ": "fo", "ウィ": "wi", "ウェ": "we", "ヴァ": "va", "シェ": "she",
             "ジェ": "je", "チェ": "che"}
_KANA_SATU = dict(zip("アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン"
                      "ガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ",
                      "a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho ma mi mu me "
                      "mo ya yu yo ra ri ru re ro wa o n ga gi gu ge go za ji zu ze zo da ji zu de do ba bi bu be bo pa pi "
                      "pu pe po vu".split()))


def romaji_kana(nama):
    """Hepburn untuk nama kana (hiragana/katakana): ショウ -> shou, ユウキ -> yuuki. None bila ada huruf lain."""
    n = "".join(chr(ord(c) + 0x60) if "\u3041" <= c <= "\u3096" else c for c in (nama or "").strip())
    if not n or not re.fullmatch(r"[\u30a1-\u30fa\u30fc]+", n):
        return None
    out, i = "", 0
    while i < len(n):
        if n[i:i + 2] in _KANA_DUA:
            out += _KANA_DUA[n[i:i + 2]]
            i += 2
            continue
        c = n[i]
        if c == "ッ":
            nx = _KANA_DUA.get(n[i + 1:i + 3]) or _KANA_SATU.get(n[i + 1:i + 2], "")
            out += ("t" if nx.startswith("ch") else nx[:1])
        elif c == "ー":
            out += out[-1:] if out and out[-1] in "aiueo" else ""
        elif c in _KANA_SATU:
            out += _KANA_SATU[c]
        else:
            return None
        i += 1
    return out


def _lentur_jp(x):
    x = re.sub(r"[^a-z]", "", (x or "").lower())
    for a, b in (("ou", "o"), ("oh", "o"), ("oo", "o"), ("uu", "u"), ("ei", "e"), ("ii", "i"), ("aa", "a"), ("ee", "e"),
                 ("l", "r"), ("v", "b")):
        x = x.replace(a, b)
    return x


def _rangka(x):
    x = (x or "").lower()
    for a, b in (("ph", "f"), ("th", "s"), ("ch", "c"), ("sh", "s"), ("ts", "s"), ("x", "ks"), ("l", "r"), ("v", "b"),
                 ("ce", "se"), ("ci", "si"), ("cy", "sy"), ("c", "k"), ("q", "k"), ("j", "z"), ("dz", "z")):
        x = x.replace(a, b)
    x = re.sub(r"[^a-z]|[aeiouyhw]", "", x)
    return re.sub(r"(.)\1+", r"\1", x)


# Kunrei/Nihon-shiki di nama -> Hepburn (Syouta -> Shouta, Kenzi -> Kenji); hanya pola yang hampir pasti Kunrei
_KUNREI = [("sy", "sh"), ("ty", "ch"), ("zy", "j"), ("tu", "tsu"), ("zi", "ji"), ("si", "shi"), ("ti", "chi"),
           ("hu", "fu")]


def ejaan_jp(asli, latin, bahasa=None):
    """Nama Jepang: ejaan Kunrei (Syouta, Kenzi) -> Hepburn; nama kana yang ejaannya tidak cocok walau dilonggarkan
    (ショウ -> 'Show') diganti Hepburn. Nama kanji tidak bisa dibaca di sini (bacaannya beragam). -> ejaan dipakai."""
    if not latin or not re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", asli or ""):
        return latin
    # nama berhuruf Han saja bisa Mandarin (胖虎 = Pang Hu, pinyin memang memakai hu/zi/si): Kunrei->Hepburn hanya
    # untuk nama berkana atau game berbahasa sumber Jepang
    if not re.search(r"[\u3040-\u30ff]", asli):
        sumber = str(bahasa or SET.get("bahasa_sumber") or "")
        if sumber and "Jepang" not in sumber and sumber.lower() != "otomatis":
            return latin
        # bahasa tidak diketahui: nama Han berejaan pinyin (marga + nama dipisah spasi, zh/x/q/-ang/-ong/-ian...) = Mandarin
        if sumber.lower() in ("", "otomatis") and re.search(
                r"(?i)\s|zh|x|q|ü|ao\b|[ae]ng\b|ong\b|ian|iu\b|uo|ui\b|ie\b|hs|ts'|\bch'|ung\b", latin):
            return latin
    if re.search(r"[\uac00-\ud7a3]", asli) or not re.fullmatch(r"[A-Za-z][A-Za-z\- ]*", latin.strip()):
        return latin
    kana = romaji_kana(asli)
    if kana and _lentur_jp(latin) != _lentur_jp(kana):
        # kerangka konsonan sama = variasi ejaan yang sah (アリス = Alice, マリー = Marie, ショウ = Show): dipertahankan;
        # hanya konsonan yang berbeda (ミツキ -> 'Mizuki', ケン -> 'Kent') yang jelas salah baca
        if _rangka(latin) == _rangka(kana):
            return latin
        return kana.capitalize()
    w = latin
    if re.search(r"(?i)sy|zy|ty[aou]|tu(?!s)|zi|(?<!s)(?<!c)hi?(?=x)|ti(?![aeo])|si(?![aeo])|hu", latin):
        lo = latin.lower()
        for a, b in _KUNREI:
            lo = re.sub(a if a not in ("tu", "si", "ti", "hu") else {"tu": r"tu(?!s)", "si": r"(?<![s])si", "ti": r"(?<![c])ti",
                                                                    "hu": r"(?<![sc])hu"}[a], b, lo)
        w = " ".join(p[:1].upper() + p[1:] for p in lo.split(" "))
    return w


def ejaan_nama_wajar(asli, latin):
    """False bila ejaan Latin analisis jelas meleburkan sebutan kekerabatan/julukan ke nama (ゲンじい -> 'Genji')."""
    a = (asli or "").strip()
    if a in SEBUTAN:                 # namanya sendiri sebutan (坊主, 할아버지): diterjemahkan sesuai makna, tidak dikunci
        return False
    m = _SUF_KERABAT.search(a)
    if not m or m.start() == 0:
        return True
    return bool(_KATA_KERABAT.search(latin or ""))


def tulis_istilah_tokoh(pr, tokoh):
    """Nama tokoh -> istilah wajib (terkunci). Menggantikan blok otomatis lama; istilah manual lain tidak disentuh."""
    f = file_istilah(pr)
    teks = _baca(f, encoding="utf-8-sig") if os.path.exists(f) else ""
    teks = re.sub(re.escape(_AWAL) + r".*?" + re.escape(_AKHIR) + r"\n?", "", teks, flags=re.S)
    manual = {b.split("=", 1)[0].strip() for b in teks.splitlines() if "=" in b and not b.lstrip().startswith("#")}
    # ejaan Latin yang sama untuk dua tokoh berbeda (任然/任琳 -> "Ren Ran"): tebakan analisis bentrok, jangan dikunci
    # (dulu satu salah tebak terkunci lalu dipakai di ratusan kotak nama tokoh lain)
    hit = Counter((l or "").strip().lower() for a, l, _ in tokoh if l and l != "=")
    hit.update(pisah_kunci(b.split("=", 1)[1].strip())[0].lower() for b in teks.splitlines()
               if "=" in b and not b.lstrip().startswith("#") and b.split("=", 1)[1].strip())
    tokoh = [(a, l if l == "=" else ejaan_jp(a, ejaan_ko(a, l)), s) for a, l, s in tokoh]
    baris = [f"{a} = {a if l == '=' else l}" for a, l, _ in tokoh if a not in manual and len(a) >= 2 and "\n" not in a
             and (l == "=" or (hit[(l or "").strip().lower()] <= 1 and ejaan_nama_wajar(a, l)))]
    if baris:
        teks = teks.rstrip("\n") + ("\n\n" if teks.strip() else "") + _AWAL + "\n" + "\n".join(baris) + "\n" + _AKHIR + "\n"
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(teks)
    return len(baris)


SAMPEL_MAKS = 12000          # huruf cuplikan naskah untuk analisis awal & glosarium (CJK ~1 token/huruf)


def _sampel_naskah(entries, bahasa, n_maks=SAMPEL_MAKS, pembicara=True):
    """Cuplikan naskah untuk AI: tanpa baris kembar, kode/angka, baris dilewati/bahasa lain/terkunci. Nama & database
    (maks 1/4 jatah) lalu dialog: 30% awal cerita berurutan, sisanya diambil merata sampai akhir game, supaya
    ringkasan mencakup seluruh cerita (bukan hanya bab awal) dengan prompt yang lebih pendek."""
    calon, lihat = [], set()
    peta = peta_bahasa_lain(entries, _RE_KODE_BARIS, bahasa)
    for i, e in enumerate(entries):
        if i in peta or e.get("dilewati") or e.get("lain") or e.get("tanda") == "kunci" or e.get("kind") == "lolos":
            continue
        o = (e.get("original") or "").replace("\n", " ").strip()
        if not o or o in lihat or not HURUF.search(o):
            continue
        lihat.add(o)
        calon.append((e, o))

    def baris(e, o):
        pem = f"({e['pembicara']}) " if pembicara and e.get("pembicara") else ""
        return f"[{e.get('kind', '')}] {pem}{o[:110]}"

    out, pakai = [], 0
    for e, o in calon:
        if e.get("kind") in ("nama", "database"):
            b = baris(e, o)
            if pakai + len(b) + 1 > n_maks // 4:
                break
            out.append(b)
            pakai += len(b) + 1
    dialog = [x for x in calon if x[0].get("kind") not in ("nama", "database")]
    if dialog:
        contoh = dialog[:: max(1, len(dialog) // 500)]
        rata = sum(len(baris(e, o)) + 1 for e, o in contoh) / len(contoh)
        k = max(1, int((n_maks - pakai) / max(rata, 1.0)))
        if k < len(dialog):
            awal = k * 3 // 10
            sisa = len(dialog) - awal
            dialog = dialog[:awal] + [dialog[awal + j * sisa // (k - awal)] for j in range(k - awal)]
        out += [baris(e, o) for e, o in dialog]
    return "\n".join(out)[:n_maks]


_RE_KEPALA_TOKOH = re.compile(r"(?im)^[ \t]*(?:TOKOH(?:[ \t-]+TOKOH)?|KARAKTER|CHARACTERS?|DAFTAR[ \t]+TOKOH)\b[^:\n]{0,40}:?[ \t]*")


def _urai_balasan_analisis(teks):
    """Ambil CERITA/HUBUNGAN dan TOKOH dari balasan AI. -> (cerita, tokoh) atau (None, None) bila bentuknya tak dikenali.
    Longgar terhadap gaya balasan model: markdown (**TOKOH:**, ## Tokoh), judul berbahasa Inggris, daftar tokoh yang
    dimulai di baris judulnya sendiri, atau tanpa daftar tokoh sama sekali (ringkasan cerita tetap dipakai)."""
    if teks_penolakan(teks):
        return None, None
    teks = re.sub(r"```\w*", "", teks or "")
    teks = re.sub(r"(?m)^[ \t]*#{1,6}[ \t]*", "", teks)              # judul markdown
    teks = re.sub(r"\*\*|__", "", teks)                             # tebal markdown
    teks = re.sub(r"(?im)^[ \t]*(STORY|SUMMARY|RINGKASAN(?:[ \t]+CERITA)?)[ \t]*:", "CERITA:", teks)
    teks = re.sub(r"(?im)^[ \t]*(RELATIONSHIPS?|RELASI)[ \t]*:", "HUBUNGAN:", teks)
    teks = teks.strip()
    m = _RE_KEPALA_TOKOH.search(teks)
    if not m:
        if re.search(r"(?im)^[ \t]*CERITA[ \t]*:", teks):
            cerita = "\n".join(x.strip() for x in teks.splitlines() if x.strip())
            return (cerita, []) if cerita else (None, None)
        return None, None
    awal, sisa = teks[:m.start()], teks[m.end():]
    tokoh = _baris_tokoh(sisa.splitlines())
    cerita = "\n".join(x.strip() for x in awal.splitlines() if x.strip())
    return (cerita, tokoh) if (cerita or tokoh) else (None, None)


_NETRAL = ("Ini karya fiksi yang bisa bertema dewasa. Ringkas secara netral dan umum (alur, suasana, hubungan, nama), "
           "tanpa detail grafis atau eksplisit, dan tanpa menilai isinya. Selalu isi formatnya.\n")


def analisis_awal(pr, entries, bahasa, mode="tanya", istilah_bahan=None):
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
              + ("nama asli -> penulisan Latin (Romaji Hepburn tanpa makron, JANGAN diartikan: 桜 -> Sakura) | gender | "
                 "panggilan & gaya bicara (aku-kamu / gue-lo / formal; sifat singkat)\n"
                 if "Jepang" in str(bahasa) or not any(k in str(bahasa) for k in ATURAN_SUMBER) else
                 "nama asli -> penulisan Latin (JANGAN diartikan) | gender | panggilan & gaya bicara (aku-kamu / gue-lo / "
                 "formal; sifat singkat)\n"
                 + next(v[0] for k, v in ATURAN_SUMBER.items() if k in str(bahasa)).lstrip("- ") + "\n")
              + ("(Game Jepang: nama berhuruf kanji dibaca dengan bacaan JEPANG, bukan pinyin Mandarin: 天野 -> Amano, "
                 "小雪 -> Koyuki, bukan Tianye/Xiaoxue.)\n" if "Jepang" in str(bahasa) else "") +
              "(Gender & hubungan ditebak dari cara tokoh dipanggil di dialog (じい/おばあちゃん/언니/오빠/姐姐/大哥, "
              "kata ganti, sebutan); bila tidak yakin tulis '?', jangan ditebak.)\n" +
              "(satu baris per tokoh bernama, maks 25; istilah khusus tidak ditulis di sini. Bila nama sebaiknya dipertahankan persis, tulis '=' sebagai penulisan Latin.)\n"
              + _NETRAL +
              "Tanpa basa-basi, tanpa markdown.\n\n"
              + (("DAFTAR ISTILAH GAME (nama/item/skill asli, bahan untuk mengenali tokoh & istilah; belum diterjemahkan):\n"
                  + ", ".join(istilah_bahan[:150]) + "\n\n") if istilah_bahan else "")
              + ringkasan)
    cerita = tokoh = label = None
    for coba in range(3):          # balasan tak terbaca (model lain menulis gaya berbeda/terpotong): minta sekali-dua lagi
        teks, label, st = panggil_ai(prompt if not coba else prompt + "\n\nPENTING: balasan sebelumnya tidak sesuai format. "
                                     "Tulis baris 'CERITA:' lalu 'HUBUNGAN:' lalu baris 'TOKOH:' sendiri diikuti satu tokoh "
                                     "per baris 'asli -> Latin | gender | gaya'. Tanpa markdown.", suhu=0.2)
        if st != "OK":
            break
        cerita, tokoh = _urai_balasan_analisis(teks)
        if cerita is not None:
            break
    if st != "OK" and cerita is None:
        print("[Info] Analisis awal dilewati (AI tidak tersedia). Glosarium biasa dipakai.")
        return False
    if cerita is None:
        try:                                          # simpan balasan terakhir untuk laporan (Kirim laporan)
            with open(os.path.join(pr.kerja, "analisis_tak_terbaca.txt"), "w", encoding="utf-8") as f:
                f.write(f"{label}\n{(teks or '')[:4000]}")
        except OSError:
            pass
        print(f"[Info] Balasan analisis tak terbaca ({label}); dilewati. Glosarium biasa dipakai.")
        return False
    if os.path.exists(file_ringkas(pr)):
        shutil.copy2(file_ringkas(pr), file_ringkas(pr) + ".bak")
    tokoh, ist_ai, catatan = pisah_istilah_tokoh(tokoh)
    cerita = "\n".join([cerita] + catatan).strip()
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
    tambah_istilah(pr, ist_ai)
    return True


def revisi_analisis(pr, entries, ids, bahasa):
    """Dipanggil sekali saat progres ~15%: perbarui ringkasan dengan cuplikan terjemahan yang sudah jadi.
    Penulisan Latin tokoh yang sudah ada TIDAK diubah (terkunci); tokoh baru ditambah; gender/gaya & cerita diperbarui.
    -> (cerita, tokoh) baru, atau None bila gagal."""
    cerita0, tokoh0 = baca_ringkasan(pr)
    if not ids or (not cerita0 and not tokoh0) or cerita0.strip() == "CERITA: -":
        return None
    # Utamakan baris yang sudah kamu periksa (dinilai Benar / kamu sunting): itu yang benar-benar mencerminkan gaya
    # tokoh. Hasil AI yang baru jadi hanya pelengkap, supaya analisis tidak belajar dari tebakannya sendiri.
    cek = [i for i, e in enumerate(entries) if e.get("pembicara") and disetujui(e)]
    cek = cek if len(cek) <= 24 else [cek[k * len(cek) // 24] for k in range(24)]
    sisa_n = max(16, 40 - len(cek))
    ids = [i for i in ids if i not in set(cek)]
    pilih = ids if len(ids) <= sisa_n else [ids[k * len(ids) // sisa_n] for k in range(sisa_n)]

    def _baris(i):
        e = entries[i]
        pem = f"{e['pembicara']}: " if e.get("pembicara") else ""
        return f"{pem}{e['original'].replace(chr(10), ' ')[:90]} => {e['translation'].replace(chr(10), ' ')[:90]}"
    contoh = "\n".join(_baris(i) for i in pilih if entries[i].get("translation"))
    if cek:
        contoh = ("(sudah diperiksa pengguna, paling bisa dipercaya untuk gaya bicara)\n" + "\n".join(_baris(i) for i in cek)
                  + "\n(hasil AI, belum diperiksa)\n" + contoh)
    cur = _baca(file_ringkas(pr), encoding="utf-8-sig")
    prompt = ("Berikut analisis cerita/tokoh awal sebuah game, lalu cuplikan terjemahan yang sudah jadi (asli => terjemahan).\n"
              "Perbarui analisisnya: tambahkan tokoh bernama yang BARU muncul, koreksi gender / panggilan / gaya bicara bila cuplikan "
              "menunjukkan hal berbeda, dan perbarui CERITA/HUBUNGAN. Jangan hapus tokoh yang ada. "
              "Balas HANYA berkas lengkap dengan format yang sama (CERITA/HUBUNGAN lalu 'TOKOH:' dan baris 'asli -> Latin | gender | gaya').\n"
              + _NETRAL + "\n"
              f"=== ANALISIS SAAT INI ===\n{cur}\n\n=== CUPLIKAN TERJEMAHAN ===\n{contoh}")
    teks, label, st = panggil_ai(prompt, suhu=0.2)
    if st != "OK":
        return None
    cerita1, tokoh1 = _urai_balasan_analisis(teks)
    if cerita1 is None:
        return None
    tokoh1, ist_ai, catatan = pisah_istilah_tokoh(tokoh1)
    cerita1 = "\n".join([cerita1] + catatan).strip()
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
    tambah_istilah(pr, ist_ai)
    return (cerita1 or cerita0), gabung


