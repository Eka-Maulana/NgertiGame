# Bagian dari penerjemah.py (penerjemahan). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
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


PEKERJA_KETAT = 3          # gerbang ketat: batch paralel maksimum setelah batch uji pertama lolos
RE_NAMA_KOTAK = re.compile(r"\\n[cr]?<([^<>\n]{1,24})>", re.I)      # Yanfly/VisuStella: \n<Nama>
_ES = set("el la los las de que y en un una es por con para se su al lo como más pero sus le ya este sí porque esta entre "
          "cuando muy sin sobre también hasta hay donde quien desde todo nos durante todos uno les ni contra otros ese eso "
          "ante ellos esto antes algunos qué unos yo otro otra él tanto esa estos mucho nada ella estar estas algo tengo "
          "tiene quiero está estoy gracias hola vamos puedo eres soy aquí ahora bien puedes tu mi vida".split())
_EN = set("the and is are you to of in that it for on with as this was i we be have not but at my your what do can will "
          "he she they there here from his her our just so if yes get go all out up".split())


def terlihat_inggris(teks):
    """True bila teks (di luar kode) tampak berbahasa Inggris: >= 5 kata dan >= 35% kata umum Inggris."""
    t = re.sub(r"\[[^\]]*\]|\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z]+|\\.|" + TAG_BUANG + r"|[<>]|\{\d+\}", " ", RE_NAMA_KOTAK.sub(r" \1 ", teks))
    kata = re.findall(r"[a-z']+", t.lower())
    return len(kata) >= 5 and sum(w in _EN for w in kata) / len(kata) >= 0.35


_ID = set("yang dan aku kamu tidak ini itu di ke dari dengan untuk apa ada sudah akan bisa saya kita kami mereka dia "
           "juga sangat tapi atau karena kalau jika belum lagi saja hanya harus mau ingin sini sana seperti oleh dalam "
           "pada lebih sedang masih begitu kenapa bagaimana siapa kapan mana ya kok sih dong lho deh nggak gak enggak "
           "aja banget sekarang nanti tadi terima kasih maaf tolong selamat".split())


def terlihat_indonesia(teks):
    """True bila teks (di luar kode) tampak berbahasa Indonesia: >= 4 kata dan >= 30% kata umum Indonesia."""
    t = re.sub(r"\[[^\]]*\]|\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z]+|\\.|" + TAG_BUANG + r"|[<>]|\{\d+\}", " ", RE_NAMA_KOTAK.sub(r" \1 ", teks))
    kata = re.findall(r"[a-z']+", t.lower())
    return len(kata) >= 4 and sum(w in _ID for w in kata) / len(kata) >= 0.30


def salah_bahasa(teks):
    """Hasil AI tampak bukan bahasa tujuan (Inggris saat tujuan Indonesia, Indonesia saat tujuan Inggris)."""
    return terlihat_indonesia(teks) if tujuan_en() else terlihat_inggris(teks)


_RE_INTI_CJK = re.compile(r"[\u3040-\u30fa\u30fd-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff6f\uff71-\uff9d"
                          r"\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]")
_RE_KATA_LATIN = re.compile(r"[A-Za-z\u00c0-\u00ff']{2,}")


# isi kurung keterangan (nama/istilah asli): 「」 tidak termasuk karena di naskah Jepang membungkus seluruh dialog
_RE_DLM_KURUNG = re.compile(r"\([^()]*\)|（[^（）]*）|『[^『』]*』|【[^【】]*】")
_RE_HIRAGANA = re.compile(r"[\u3041-\u309f]")


_RE_KUTIP_CJK = re.compile(r"「[^「」]*」|『[^『』]*』|（[^（）]*）|\([^()]*\)")


def _zh_berkana(t):
    """Kalimat Mandarin yang hanya diselipi kana: nama katakana (我叫サクラ) atau kutipan Jepang (她說：「さようなら」).
    Di luar kutipan tidak ada hiragana (partikel Jepang) dan ada huruf khas Mandarin."""
    luar = _RE_KUTIP_CJK.sub(" ", t)
    if not JP.search(luar):
        luar = t                       # seluruh baris dalam kutipan: 「小雪、行くぞ」 dinilai utuh
    if _RE_HIRAGANA.search(luar):
        return False
    if ZH_SEDERHANA.search(luar):
        return True
    return any(c not in "誰給還個過" for c in ZH_TRADISIONAL.findall(luar))


def kembar_tak_mirip(pasangan, min_pjg=18):
    """{id: (asli, terjemahan)} -> id yang terjemahannya identik dengan baris lain sebatch padahal kalimat aslinya
    berbeda jauh (rasio kemiripan < 0.35). Kalimat pendek ("Ya.", "Terima kasih!") tidak dihitung."""
    import difflib
    per = {}
    for i, (o, t) in pasangan.items():
        k = re.sub(r"\s+", " ", (t or "").strip().lower())
        if len(k) >= min_pjg:
            per.setdefault(k, []).append(i)
    out = {}
    for ids in per.values():
        if len(ids) < 2:
            continue
        for a in ids:
            n = 1 + sum(1 for b in ids if b != a and difflib.SequenceMatcher(None, pasangan[a][0], pasangan[b][0]).ratio() < 0.35)
            if n >= 2:
                out[a] = n
    return out


# kata fungsi bahasa Latin lain (Spanyol, Portugis, Prancis, Jerman, Italia): nama pinyin/Romaji tidak memuatnya
_KATA_FUNGSI_ES = frozenset("que el la los las por para con una uno un es está están no pero del al y mi tu su lo se me te "
                            "muy más esto eso esta este como cuando donde porque también ya sí sin sobre de en hay son fue "
                            "ser estoy eres tengo puedo nada algo todo bien "
                            "não dá foi mal isso uma um é com você "
                            "non je ne pas est cette ce les des pour avec désolé ligne et le "
                            "ich nicht diese dieser kann ist und der das ein eine aber wurde wegen daher ihn solche "
                            "entschuldigung leider "
                            "questo questa sono mi dispiace posso".split())
_KATA_FUNGSI_ID_EN = frozenset("yang dan di ke dari ini itu tidak sudah akan ada aku kamu saya anda dia kita kami untuk dengan "
                               "juga bisa harus ya apa kenapa the and to of is are you i it that this was be have not with "
                               "for my your".split())


def bahasa_asing_latin(tl, asli=""):
    """Tujuan Indonesia/Inggris tapi hasilnya kalimat Spanyol (bahasa Latin lain) yang bukan salinan asli."""
    import difflib
    # nama tokoh (pinyin "Su Wan", "Zhao Gongzi"), isi kurung nama 【…】 dan kode tidak ikut dinilai
    t = re.sub(r"【[^】]*】|\[[^\]]*\]|\\\w+(?:\[[^\]]*\])?|" + TAG_BUANG_SEMUA + r"|\{\d+\}", " ", tl or "")
    t = re.sub(r"(?<![.!?¡¿]\s)(?<!^)\b[A-ZÁÉÍÓÚÑ][\w'’-]*", " ", t.strip())
    kata = [k.lower() for k in _RE_KATA_LATIN.findall(t)]
    if len(kata) < 2 or deteksi_bahasa_teks(tl) != "Spanyol":
        return False
    es = sum(k in _KATA_FUNGSI_ES for k in kata)
    lokal = sum(k in _KATA_FUNGSI_ID_EN for k in kata)
    if lokal >= max(1, es) or not (es >= 2 or (es and re.search(r"[áéíóúñ¿¡]", t))):
        return False                   # "Hamba bernama Su Wan, tuan" = Indonesia, bukan Spanyol
    return difflib.SequenceMatcher(None, asli or "", tl).ratio() < 0.5


def bukan_aksara_tujuan(tl, asli=""):
    """Tujuan Indonesia/Inggris tapi hasil terjemahan didominasi huruf non-Latin (CJK/Hangul/Sirilik dll.) yang juga
    tidak dibawa dari aslinya sebagai nama/kode -> bukan terjemahan."""
    t = tl or ""
    if not re.fullmatch(r"\s*\[[^\]]*\]\s*", t):       # "[Содержимое скрыто: …]" utuh: isinya dicek, bukan kode
        t = re.sub(r"\{\d+\}|\[[\w./\\:=#-]*\]|" + TAG_BUANG_SEMUA + r"|\\\w+(?:\[[^\]]*\])?", " ", t)
    import difflib
    huruf = _RE_INTI_CJK.findall(t) + AKSARA_LAIN.findall(t)
    latin = sum(map(len, _RE_KATA_LATIN.findall(t)))
    kurung = re.fullmatch(r"\W*[\[【(（〔].{1,20}[\]】)）〕]\W*", t.strip() or "-") and not re.search(r"[\[【(（〔]", asli or "")
    if len(huruf) < (2 if kurung else 4) or len(huruf) <= latin:
        return False
    # mirip kalimat asli = AI hanya menyalin (bukan penolakan berbahasa sumber). Dibandingkan per urutan, bukan per
    # huruf: kalimat Rusia/Korea mana pun memakai huruf yang sama dengan aslinya.
    return difflib.SequenceMatcher(None, re.sub(r"\s+", "", asli or ""), re.sub(r"\s+", "", t)).ratio() < 0.5


def _latin_dominan(t):
    """Kalimat berhuruf Latin yang hanya diselipi tanda/istilah Jepang, Mandarin, atau Korea (ー ・ 「」, nama
    katakana/Han/Hangul dalam kurung, kutipan 「ありがとう」). Hiragana di luar kurung (partikel: だよ, する, の) berarti
    kalimat Jepang yang memakai kata Inggris, bukan sebaliknya."""
    kata = _RE_KATA_LATIN.findall(t)
    if len(kata) < 3:
        return False
    luar = _RE_KUTIP_CJK.sub(" ", t)
    if len(_RE_KATA_LATIN.findall(luar)) >= 3 and not _RE_INTI_CJK.search(luar):
        return True                    # Minji (민지) said 「ありがとう」 to Sakura.: di luar kutipan semuanya Latin
    if _RE_HIRAGANA.search(_RE_DLM_KURUNG.sub(" ", t)):
        return False
    return sum(map(len, kata)) >= 2 * max(1, len(_RE_INTI_CJK.findall(t)))


_RE_RUN_ASING = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff9f\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]+")


def asing_dijaga(teks):
    """Kalimat berhuruf Latin (bahasa sumber bukan Jepang/Korea/Mandarin) yang diselipi istilah Jepang/Han/Hangul,
    mis. rilis Inggris 'Young Wife (ワカヅマオメコ)': istilah itu dibiarkan persis seperti aslinya, tidak diterjemahkan
    atau dilatinkan AI."""
    b = SET.get("bahasa_sumber")
    if b in (None, "", "otomatis"):
        b = _BAHASA_GAME[0]          # Otomatis: ikut bahasa yang terdeteksi untuk game ini (game Jepang: tidak dijaga)
    return b in ("Inggris", "Spanyol", "Indonesia") and _latin_dominan(teks)


def lindungi_tl(teks, pola):
    """lindungi() untuk dikirim ke AI: kode game jadi token, dan istilah Jepang/Han/Hangul di kalimat berhuruf Latin
    ikut jadi token (dipulihkan apa adanya)."""
    m, daftar = lindungi(teks, pola)
    if not (_RE_RUN_ASING.search(m) and asing_dijaga(m)):
        return m, daftar

    def r(x):
        daftar.append(x.group(0))
        return "{%d}" % len(daftar)
    return _RE_RUN_ASING.sub(r, m), daftar


def jp_asing_utuh(o, t):
    """Huruf Jepang/Han/Hangul di terjemahan hanya istilah yang memang dibiarkan dari kalimat Latin aslinya."""
    if not asing_dijaga(o):
        return False
    ro = set(_RE_RUN_ASING.findall(o))
    return all(r in ro for r in _RE_RUN_ASING.findall(t))


def deteksi_bahasa_teks(teks):
    """Perkiraan bahasa satu teks: Jepang | Korea | Mandarin | Inggris | Spanyol | lain (aksara non-Latin lain)
    | ? (tak jelas, mis. kata tunggal). Huruf Han tanpa kana dianggap Jepang, kecuali memakai bentuk sederhana khas
    Mandarin atau bahasa sumber di Pengaturan memang Mandarin."""
    t = re.sub(r"\[[^\]]*\]|\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z]+|\\.|" + TAG_BUANG + r"|[<>]|\{\d+\}", " ", RE_NAMA_KOTAK.sub(r" \1 ", teks))
    if _latin_dominan(t):
        # rilis Inggris dari game Jepang: kurung 「」, tanda panjang ー, atau satu istilah katakana di kalimat Inggris
        # dulu membuat seluruh kalimat dianggap Jepang (lalu ditandai 'bahasa lain' bila bahasa sumber Inggris)
        t = HANGUL.sub(" ", JP.sub(" ", t))       # juga nama Korea dalam kurung: "Hey, Minji (민지)!"
    luar = _RE_KUTIP_CJK.sub(" ", t)
    if HANGUL.search(luar) and not KANA.search(luar):
        return "Korea"                 # 사쿠라(さくら)야: nama Jepang dalam kurung di kalimat Korea
    if KANA.search(t):
        return "Mandarin" if _zh_berkana(t) else "Jepang"
    if HANGUL.search(t):
        return "Korea"
    if JP.search(t):
        if JP_KHAS.search(t) and not ZH_SEDERHANA.search(t):
            return "Jepang"            # 戦闘, 経験値, 気: bentuk kanji Jepang, bukan Mandarin
        if SET.get("bahasa_sumber") == "Mandarin" or ZH_SEDERHANA.search(t):
            return "Mandarin"
        han = len(JP.findall(t))
        # tanpa kana: kalimat Jepang hampir selalu berkana, jadi huruf khas tradisional berarti Mandarin. Huruf yang juga
        # dipakai di Jepang (誰 給 還 個 過) baru dihitung bila ada dua atau lebih (nama/kata tunggal tidak terkena)
        zt = ZH_TRADISIONAL.findall(t)
        khas = [c for c in zt if c not in "誰給還個過"]
        if han >= 3 and (khas or len(zt) >= 2):
            return "Mandarin"
        return "Jepang"
    if len(SIRILIK.findall(t)) >= 3 and len(SIRILIK.findall(t)) >= len(re.findall(r"[A-Za-z]", t)):
        return "Rusia"
    if AKSARA_LAIN.search(t):
        return "lain"
    kata = re.findall(r"[A-Za-z\u00c0-\u00ff']+", t.lower())
    if not kata:
        return "?"
    es = sum(k in _ES for k in kata) + 3 * len(re.findall(r"[\u00f1\u00e1\u00e9\u00ed\u00f3\u00fa\u00fc\u00bf\u00a1]", t.lower()))
    en = sum(k in _EN for k in kata)
    if es > en and (es >= 2 or re.search(r"[\u00f1\u00e1\u00e9\u00ed\u00f3\u00fa\u00fc\u00bf\u00a1]", t.lower())):
        return "Spanyol"          # satu kata saja (mis. "Sin City", "Una") belum cukup untuk menyebut Spanyol
    return "Inggris" if en > es else "?"


_BAHASA_GAME = [None]      # bahasa game yang terakhir dikenali (untuk bahasa sumber Otomatis)


def bahasa_efektif(entries):
    """Bahasa sumber yang dipakai untuk menandai 'bahasa lain'. Campuran Jepang/Inggris dianggap Jepang."""
    b = deteksi_bahasa(entries)
    b = "Jepang" if b.startswith("campuran") else b
    _BAHASA_GAME[0] = b
    return b


def adalah_bahasa_lain(teks, bahasa):
    """True bila teks jelas BUKAN bahasa sumber (dicek lokal, tanpa token). Contoh: baris Inggris di game Jepang."""
    if bahasa not in BAHASA_SUMBER:
        return False
    t = re.sub(r"\{\d+\}", " ", teks)
    if not HURUF.search(t):
        return False
    if SET.get("saring_bahasa"):
        return _nilai_baris(t, bahasa)[0] == "lain"
    d = deteksi_bahasa_teks(t)
    if bahasa == "Jepang":
        # Kalimat Inggris/Korea/Mandarin di game Jepang tetap diterjemahkan ke Indonesia (kecuali saring_bahasa aktif).
        return d not in ("Jepang", "Inggris", "Korea", "Mandarin", "Rusia", "lain", "?")
    return d not in (bahasa, "?")          # tak jelas (kata tunggal, nama, "Attack"): bukan bukti bahasa lain


_RE_LATIN = re.compile(r"[A-Za-z\u00c0-\u024f]")


def jelas_bukan_sumber(teks, bahasa):
    """Teks jelas bukan bahasa sumber, dinilai dari teks itu sendiri (aturannya di bahasa_baris.py). Bahasa sumber
    beraksara sendiri (Jepang, Korea, Mandarin, Rusia) tidak ditulis hanya dengan huruf Latin: label pendek seperti
    'Q.SAVE', 'SETTINGS' dianggap bahasa lain. Baris yang bisa melihat tetangganya: peta_bahasa_lain."""
    return _nilai_baris(teks, bahasa)[0] == "lain"


_RE_EKST_BERKAS = re.compile(
    r"\.(?:png|jpe?g|webp|gif|bmp|tga|psd|ogg|wav|mp3|m4a|aac|mp4|webm|ogv|json|txt|csv|tsv|xml|ya?ml|ini|cfg|dat"
    r"|prefab|asset|unity|mat|shader|bundle|ab|dll|so|cs|js|lua|rb|py|rpy|rpyc|ks|tjs|scn|ttf|otf|fnt|atlas|anim"
    r"|controller|spine|skel|bytes|lang|po|mo)$", re.I)


def tampak_pengenal(teks):
    """True bila teks (sesudah kode dilindungi jadi {0}) berupa SATU kata tanpa spasi yang bentuknya pengenal
    kode/aset, bukan kata bahasa manusia: nama file/path (`UI/BacklogUI`, `bg_01.png`), `snake_case`, `camelCase`,
    `a.b`/`Q.SAVE`, `$var`, `key=value`, hash/GUID, atau huruf+angka seperti `Map001`. Berlaku untuk semua bahasa
    sumber: teks seperti ini hampir selalu dipakai kode game dan membuatnya macet bila diterjemahkan."""
    t = re.sub(r"\{\d+\}", " ", teks or "").strip()
    if len(t) < 3 or re.search(r"\s", t) or not re.search(r"[A-Za-z]", t):
        return False
    if _RE_EKST_BERKAS.search(t) or re.search(r"[_/\\|]|::|->|=>|\w=\w|\(\)|^[$#@%&]\w|\w\[\w*\]", t):
        return True
    if re.search(r"[A-Za-z]\.[A-Za-z]", t) and not re.fullmatch(r"(?:[A-Za-z]\.){2,}", t):
        return True                                   # a.b, Q.SAVE, Assets.Main; bukan singkatan "U.S.A."
    if re.search(r"[a-z][A-Z]|[A-Z]{2}[a-z]", t) and not re.fullmatch(r"(?:Mc|Mac)[A-Z][a-z]+[!?.,]*", t):
        return True                                   # BacklogUI, playerName, UIManager
    if re.fullmatch(r"[0-9a-fA-F-]{12,}", t) and re.search(r"\d", t) and re.search(r"[A-Fa-f]", t):
        return True                                   # hash / GUID
    if re.search(r"[A-Za-z]\d{2,}|\d{2,}[A-Za-z]{2,}", t) and not re.fullmatch(r"\d+(?:st|nd|rd|th)[!?.,]*", t, re.I):
        return True                                   # Map001, bg01, se12
    return False


PASANGAN_KURUNG = {"「": "」", "『": "』", "【": "】", "（": "）", "《": "》", "〈": "〉", "“": "”", "«": "»"}
_TUTUP_KURUNG = "".join(PASANGAN_KURUNG.values())
_RE_KODE_TEPI = r"(?:\[[^\[\]\n]{0,24}\]|\\[A-Za-z]+(?:\[[^\]\n]*\])?|\\.|<[^<>\n]{0,40}>|\{\d+\}|\s)*"
_RE_EKOR_KURUNG = re.compile(_RE_KODE_TEPI + r"$")
_RE_KEPALA_KURUNG = re.compile(r"^" + _RE_KODE_TEPI)
_RE_SAMPAH_EKOR = re.compile(r"([.…!?。！？~～—\-\"'』」]+)([A-Za-z]{1,3})$")


_RE_TAG_KUTIP = re.compile(r"^\[([\"'“”‘’])\]")
_RE_SAMPAH_DEPAN = re.compile(r"^(?:\s*\[\s*\\?[\"'“”‘’]?\s*\]|\s*[\"“”]|\s*\[(?=\s))+")
_RE_SAMPAH_BELAKANG = re.compile(r"(?:\[\s*\\?[\"'“”‘’]?\s*\]\s*|[\"“”]\s*|(?<=\s)\]\s*|(?<=[.…!?~])\s*\]\s*)+$")
_RE_TAG_DEPAN = re.compile(r"^\s*\[[A-Za-z_]\w*\]")


def jaga_kutip_kag(asli, tl):
    """KiriKiri versi Inggris: dialog '["]Kalimat."' (makro ["] = kutip pembuka, kutip penutup huruf biasa). AI sering
    merusak tepinya: '[\\"]Kalimat.[\\"]', '[]Kalimat.', '[ Kalimat ]', '[antilink]"Kalimat"'. Tepi itu dibangun ulang
    persis seperti asli; isi kalimat tidak disentuh."""
    m = _RE_TAG_KUTIP.match(asli or "")
    if not m or not tl or tl == asli:
        return tl
    tag, kutip = m.group(0), m.group(1)
    inti = tl
    if inti.startswith(tag):
        inti = inti[len(tag):]
    else:
        t = _RE_TAG_DEPAN.match(inti)
        if t and t.group(0).strip() not in asli:
            inti = inti[t.end():]                       # tag yang tidak ada di asli (mis. [antilink]) menggantikan ["]
        inti = _RE_SAMPAH_DEPAN.sub("", inti)
    ekor_a = re.search(r"((?:\[[A-Za-z_]\w*[^\[\]\n]*\]|\s)*)$", asli).group(1)
    badan_a = asli[:len(asli) - len(ekor_a)] if ekor_a else asli
    ekor_t = ekor_a if ekor_a.strip() and inti.endswith(ekor_a) else ""
    if ekor_t:
        inti = inti[:-len(ekor_t)]
    penutup = {'"': '"', "'": "'", "“": "”", "‘": "’"}.get(kutip, kutip)
    if badan_a.rstrip().endswith((penutup, '"')):
        p = badan_a.rstrip()[-1]
        inti = _RE_SAMPAH_BELAKANG.sub("", inti.rstrip()).rstrip()
        if not inti:
            return tl
        inti += p
    elif not inti.strip():
        return tl
    return tag + inti.lstrip() + ekor_t


def jaga_kurung_jp(asli, tl):
    """Pulihkan kurung/kutip pembuka-penutup ala Jepang (「」『』【】（）“” ...) yang hilang, diganti tanda lain, atau
    tergeser huruf sampah di ujung kalimat oleh AI: '[「]Ah... nfuuuu' -> '[「]Ah... nfuuuu」',
    '...dengan lembut…….KU' -> '...dengan lembut…….'. Kode/tag di tepi kalimat (mis. [r], [p], \\C[2]) tidak
    disentuh. Kalimat yang memang berbeda bentuk dibiarkan."""
    if not tl or not asli or tl == asli:
        return tl
    if _RE_TAG_KUTIP.match(asli):
        return jaga_kutip_kag(asli, tl)
    ea, et = _RE_EKOR_KURUNG.search(asli), _RE_EKOR_KURUNG.search(tl)
    inti_a, inti_t, ekor_t = asli[:ea.start()], tl[:et.start()], tl[et.start():]
    if not inti_t.strip():
        return tl
    # huruf Latin pendek di ujung yang tidak ada di asli (mis. "pula…….y", "lembut…….KU")
    m = _RE_SAMPAH_EKOR.search(inti_t)
    g = m.group(2) if m else ""
    if m and not re.search(r"[A-Za-z]$", inti_a.rstrip()) and (len(g) == 1 or (g.isupper() and not inti_t[:m.start()].isupper())):
        inti_t = inti_t[:m.end(1)].rstrip()
    tutup = inti_a[-1:] if inti_a[-1:] in _TUTUP_KURUNG else ""
    _ascii = {"）": ")", "】": "]", "》": ">", "〉": ">"}
    if tutup in _ascii and inti_t.rstrip().endswith(_ascii[tutup]):
        tutup = ""                                     # "（…）" diterjemahkan "(…)": sudah benar
    if tutup and not inti_t.endswith(tutup) and inti_t.count(tutup) < inti_a.count(tutup):
        inti_t = re.sub(r"[」』】）》〉”»\"']$", "", inti_t.rstrip()) + tutup      # tanda penutup yang salah diganti
    ka, kt = _RE_KEPALA_KURUNG.match(inti_a), _RE_KEPALA_KURUNG.match(inti_t)
    buka_a, sisa_t = inti_a[ka.end():ka.end() + 1], inti_t[kt.end():]
    # hanya bila seluruh kalimat asli terbungkus ("「…」とロボットは言った" -> '"…" kata robot itu' dibiarkan)
    if (buka_a in PASANGAN_KURUNG and not sisa_t.startswith(buka_a) and inti_t.count(buka_a) < inti_a.count(buka_a)
            and inti_a.rstrip().endswith(PASANGAN_KURUNG[buka_a])
            and not (buka_a in "（【《〈" and re.match(r"[(\[<]", sisa_t))):
        inti_t = inti_t[:kt.end()] + buka_a + re.sub(r"^[「『【（《〈“«\"']", "", sisa_t)
    return inti_t + ekor_t


def bukan_bahasa_sumber(teks_bertopeng):
    """True bila teks ini dibiarkan apa adanya: bentuknya pengenal kode (semua bahasa, `saring_pengenal`), atau
    bahasa asal dipilih (penyaringan aktif) dan teks ini jelas berbahasa lain."""
    if SET.get("saring_pengenal", True) and tampak_pengenal(teks_bertopeng):
        return True
    b = SET.get("bahasa_sumber")
    if not SET.get("saring_bahasa") or b not in BAHASA_SUMBER or b == bahasa_tujuan():
        return False
    return jelas_bukan_sumber(teks_bertopeng, b)


def istilah_tetap_utuh(asli, istilah):
    """True bila seluruh teks (tanpa spasi tepi) adalah istilah wajib yang dibiarkan seperti aslinya ('X = ='):
    baris itu tidak dikirim ke AI/mesin sama sekali."""
    o = (asli or "").strip()
    return bool(o) and any(t == a and a.strip() == o for a, t in istilah or ())


RE_KOTAK_AWAL = re.compile(r"^(\s*(?:【[^】\n]{1,30}】|［[^］\n]{1,30}］)[ \t]*\n)")
_KUTIP = {"“": "”", "「": "」", "『": "』", '"': '"', "«": "»"}


def _peta_kotak_nama(entries, istilah=()):
    """Kotak nama asli -> kotak terjemahannya. Diambil dari baris lain yang kotaknya sama dan sudah diterjemahkan
    dengan kotak (pilihan terbanyak), lalu dari Istilah wajib untuk nama di dalam kotak."""
    hitung = {}
    for e in entries:
        mo, mt = RE_KOTAK_AWAL.match(e.get("original") or ""), RE_KOTAK_AWAL.match(e.get("translation") or "")
        if mo and mt:
            ko, kt = mo.group(1).strip(), mt.group(1).strip()
            hitung.setdefault(ko, {}).setdefault(kt, 0)
            hitung[ko][kt] += 1
    peta = {ko: max(v, key=v.get) for ko, v in hitung.items()}
    for a, tr in istilah or ():
        if a and tr:
            for buka, tutup in (("【", "】"), ("［", "］")):
                peta.setdefault(buka + a + tutup, buka + tr + tutup)
    return peta


def jaga_kotak_nama(entries, istilah=None):
    """Baris yang diawali kotak nama di teksnya sendiri ('【Ria】' lalu pindah baris) wajib tetap memakainya di
    terjemahan, begitu juga tanda kutip pembuka/penutupnya. Kadang AI/kamus hanya membalas isinya ('......Ah......Umm'),
    sehingga nama hilang di game. Terjemahan yang sudah diawali kotak nama apa pun (mis. nama yang diterjemahkan:
    【少女】 -> 【Gadis】) dibiarkan. Kotak yang hilang dipulihkan dengan nama terjemahannya bila diketahui (baris lain
    atau Istilah wajib), baru nama asli bila tidak ada. -> jumlah baris yang dipulihkan."""
    if istilah is None:
        istilah = globals().get("ISTILAH") or ()
    peta = None
    n = 0
    for e in entries:
        o, tl = e.get("original") or "", e.get("translation") or ""
        m = RE_KOTAK_AWAL.match(o)
        if not m or not tl.strip() or tl.strip() == o.strip() or e.get("sumber") == "manual":
            continue
        if RE_KOTAK_AWAL.match(tl) or re.match(r"\s*(?:【[^】\n]{1,30}】|［[^］\n]{1,30}］)", tl):
            continue                                   # sudah ada kotak nama (asli atau terjemahan)
        if peta is None:
            peta = _peta_kotak_nama(entries, istilah)
        kotak = m.group(1).strip()
        kotak_baru = peta.get(kotak, kotak)
        isi_o, isi_t = o[m.end():].strip(), tl.strip()
        buka = isi_o[:1]
        if buka in _KUTIP and isi_o.endswith(_KUTIP[buka]) and isi_t[:1] not in _KUTIP and isi_t[:1] not in "“”「」『』\"'":
            isi_t = buka + isi_t + _KUTIP[buka]
        e["translation"] = m.group(1).replace(kotak, kotak_baru, 1) + isi_t
        n += 1
    return n


def tandai_lain(entries, pola, bahasa=None):
    """Tandai entri yang terjemahannya masih sama dengan asli DAN berbahasa lain (bukan bahasa sumber).
    Entri bertanda 'lain' tidak diulang di menu 2 dan tidak dihitung 'sama dengan asli'.
    Tanda lama yang ternyata keliru dilepas. -> jumlah entri yang berubah tandanya."""
    bahasa = bahasa or bahasa_efektif(entries)
    if bahasa_disaring(bahasa):
        return sum(sinkron_lain(entries, pola, bahasa))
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


def teks_sumber_vn(s):
    """Engine VN Jepang yang memilah teks dari skrip/data biner: teks Jepang selalu diambil. Kalimat berhuruf Latin
    (rilis resmi berbahasa Inggris/Spanyol) ikut diambil hanya bila bahasa sumber di Pengaturan Inggris/Spanyol."""
    if JP.search(s):
        return True
    if SET.get("bahasa_sumber") not in ("Inggris", "Spanyol"):
        return False
    t = s.strip()
    return (" " in t and len(re.findall(r"[A-Za-z\u00c0-\u00ff']{2,}", t)) >= 2
            and not re.search(r"[A-Za-z0-9_]+[\\/][A-Za-z0-9_]|\.[A-Za-z0-9]{2,4}$|[{};=<>$|]|_\w", t))


def lepas_lain_keliru(entries, pola, bahasa=None):
    """Lepas tanda 'bahasa lain' yang tidak cocok lagi dengan bahasa sumber sekarang (mis. dibuat saat bahasa sumber
    masih 'otomatis' dan salah ditebak, atau sebelum Pengaturan diubah). Bahasa sumber pilihan pengguna selalu dianggap
    bahasa utama. Terjemahan yang masih sama dengan asli dikosongkan supaya baris itu diterjemahkan lagi. -> jumlah."""
    bahasa = bahasa or bahasa_efektif(entries)
    if bahasa_disaring(bahasa):
        return sum(sinkron_lain(entries, pola, bahasa))
    n = 0
    for e in entries:
        if e.get("lain") and not adalah_bahasa_lain(pola.sub(" ", e["original"]), bahasa):
            del e["lain"]
            if (e.get("translation") or "").strip() == e["original"].strip() and e.get("tanda") != "kunci":
                e["translation"] = ""
            n += 1
    return n


def rapikan_tanda_lain(pr):
    """Saat editor dibuka: tanda 'bahasa lain' disamakan dengan bahasa asal di Pengaturan tanpa ekstrak ulang (yang keliru
    dilepas; baris bahasa lain yang belum diterjemahkan ditandai). -> jumlah baris yang berubah."""
    if not ada_teks(pr):
        return 0
    data = muat_teks(pr)
    if not data:
        return 0
    es, b = data["entries"], bahasa_efektif(data["entries"])
    if bahasa_disaring(b):
        tanda, n = sinkron_lain(es, pola_engine(pr), b)
    else:
        tanda, n = 0, lepas_lain_keliru(es, pola_engine(pr), b) if any(e.get("lain") for e in es) else 0
    if n or tanda:
        simpan_teks(pr, data)
    if tanda:
        print(f"[Info] {tanda} baris bukan bahasa {b} dipindahkan ke 'Bahasa lain' (dibiarkan asli).")
    if n:
        print(f"[Info] {n} baris yang ternyata berbahasa sumber ({b}) dikeluarkan dari "
              "'Bahasa lain' dan akan diterjemahkan.")
    return n + tanda


def deteksi_bahasa(entries):
    pilih = SET["bahasa_sumber"]
    if pilih in BAHASA_SUMBER:
        return pilih
    teks = [e["original"] for e in entries if e.get("kind") in ("dialog", "database")][:400]
    if not teks:
        return "campuran"
    ko = sum(1 for t in teks if HANGUL.search(t) and not KANA.search(t))
    zh = sum(1 for t in teks if not KANA.search(t) and JP.search(t) and deteksi_bahasa_teks(t) == "Mandarin")
    if max(ko, zh) / len(teks) > 0.3:
        return "Korea" if ko >= zh else "Mandarin"
    ru = sum(1 for t in teks if deteksi_bahasa_teks(t) == "Rusia")
    if ru / len(teks) > 0.3:
        return "Rusia"                             # dulu game berhuruf Sirilik dianggap "Inggris" (tidak diterjemahkan)
    jp = sum(1 for t in teks if JP.search(t))
    if jp / len(teks) < 0.05:
        kal = [t for t in teks if len(re.findall(r"[A-Za-z']+", t)) >= 4]
        if kal and sum(1 for t in kal if terlihat_indonesia(t)) / len(kal) > 0.5:
            return "Indonesia"                     # game aslinya sudah berbahasa Indonesia: cukup dipoles
    return "Jepang" if jp / len(teks) > 0.3 else ("Inggris" if jp / len(teks) < 0.05 else "campuran Jepang/Inggris")


def cek_bahasa_sumber(entries, bahasa=None):
    """Periksa apakah 'Bahasa sumber' di Pengaturan cocok dengan teks game. None bila cocok / tidak bisa dinilai.
    Bila keliru -> {"pilih", "saran", "persen_lain", "persen_kode", "pesan"}: mis. sumber Inggris padahal dialognya
    Mandarin, sehingga dialog terbuang oleh penyaringan dan yang tersisa hanya nama variabel/aset."""
    pilih = bahasa or SET.get("bahasa_sumber")
    if pilih not in BAHASA_SUMBER or pilih == "Indonesia":
        return None
    hit, kode, sisa, n, han, ada_kana = Counter(), 0, 0, 0, 0, False
    for e in entries:
        if e.get("tanda") == "kunci" or e.get("dilewati") or e.get("kind") == "lolos":
            continue
        o = (e.get("original") or "").strip()
        if not o or not HURUF.search(o):
            continue
        n += 1
        d = deteksi_bahasa_teks(o)
        bobot = 3 if e.get("kind") == "dialog" else 1
        if KANA.search(o):
            ada_kana = True
        elif d == "Jepang":
            han += bobot                          # huruf Han tanpa kana: Jepang atau Mandarin, diputus di akhir
            if pilih != "Jepang":
                continue
        if d not in ("?", pilih):
            hit[d] += bobot
            continue
        sisa += 1
        if tampak_pengenal(o):
            kode += 1
        elif d == pilih:
            hit[pilih] += bobot
    if n < 15:
        return None
    if han and pilih != "Jepang":
        hit["Jepang" if ada_kana else "Mandarin"] += han     # dialog Jepang hampir selalu memakai kana
    elif han and not ada_kana and han >= 10:
        hit["Mandarin"] += han
        hit["Jepang"] = max(0, hit["Jepang"] - han)
    total = sum(hit.values())
    lain = [(b, v) for b, v in hit.most_common() if b != pilih and b in BAHASA_SUMBER]
    saran = lain[0][0] if lain else None
    p_lain = round(100 * sum(v for b, v in hit.items() if b != pilih) / total) if total else 0
    p_kode = round(100 * kode / sisa) if sisa else 0
    if total and saran and hit[saran] >= 2 * hit[pilih] and p_lain >= 50:
        pesan = (f"Bahasa sumber diset {pilih}, tetapi {p_lain}% teks game ini berbahasa lain (terbanyak {saran}). "
                 f"Kalimat {saran} itu tidak akan diterjemahkan. Ganti Bahasa sumber ke {saran} di Pengaturan.")
    elif sisa >= 15 and p_kode >= 60 and hit[pilih] < max(5, sisa // 5):
        pesan = (f"Bahasa sumber diset {pilih}, tetapi {p_kode}% teks yang tersisa tampak seperti kode/nama variabel, "
                 f"bukan kalimat. Dialog game kemungkinan memakai bahasa lain"
                 + (f" ({saran}). Ganti Bahasa sumber ke {saran}." if saran else
                    ", atau belum ikut terbaca. Pilih bahasa sumber 'otomatis' lalu Ambil teks lagi."))
    else:
        return None
    return {"pilih": pilih, "saran": saran, "persen_lain": p_lain, "persen_kode": p_kode, "pesan": pesan}


def simpan_cek_bahasa(pr, entries=None):
    """Simpan hasil cek_bahasa_sumber ke kerja/cek_bahasa.json (dibaca layar game di aplikasi), cetak peringatan."""
    f = os.path.join(pr.kerja, "cek_bahasa.json")
    try:
        if entries is None:
            entries = muat_entries(pr)["entries"]
        h = cek_bahasa_sumber(entries)
        if not h:
            h = cek_file_terkunci(pr, entries)          # Unity: teks sumber di bundle yang isinya diperiksa game
    except Exception:
        catat_galat_diam()
        return None
    if h:
        simpan_json(f, h)
        print("[Peringatan] " + h["pesan"])
    elif os.path.exists(f):
        os.remove(f)
    return h


def buat_glosarium(pr, entries, bahasa):
    if os.path.exists(pr.file_glos):
        return _baca(pr.file_glos, encoding="utf-8").strip()
    print("Membuat glosarium (sekali saja, boleh Anda edit setelahnya)...")
    ringkasan = _sampel_naskah(entries, bahasa, pembicara=False)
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
    """True bila asli berbahasa Jepang tetapi terjemahan masih memuat kana/kanji (di luar kode game).
    Sama untuk Hangul: teks Korea yang hurufnya masih tersisa di terjemahan."""
    o, t = pola.sub("", e_original), pola.sub("", tl)
    if jp_asing_utuh(o, t):
        return False               # istilah Jepang di kalimat Inggris yang sengaja dibiarkan
    return bool((JP.search(o) and JP.search(t)) or (HANGUL.search(o) and HANGUL.search(t)))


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


def _inti_teks(t, pola=None):
    """Huruf & angka saja (tanpa tag, [variabel], {kode}, tanda baca, spasi), huruf kecil: untuk membandingkan isi."""
    t = pola.sub(" ", t) if pola is not None else t
    t = re.sub(r"\{[^{}]*\}|\[[^\[\]]*\]|" + TAG_BUANG_SEMUA, " ", t)
    return re.sub(r"[\W_]+", "", t).lower()


def buang_pipa(ori, tl, pembicara="", pola=None, nama=()):
    """AI kadang menyalin format baris yang dikirim ('nama | asli | terjemahan') ke dalam terjemahan, mis.
    'Mia | Say no more. | Tak perlu banyak bicara.'. Bagian depan yang berupa nama pembicara, nama tokoh di `nama`
    (mis. ejaan Latin 'Enomoto' untuk pembicara 榎本), salinan teks asli, nomor, atau kosong dibuang; terjemahan di bagian terakhir
    disisakan. Teks asli yang memang berisi '|' tidak disentuh."""
    if "|" not in (tl or "") or "|" in (ori or ""):
        return tl
    bagian = tl.split("|")
    inti_o, inti_p = _inti_teks(ori, pola), _inti_teks(pembicara or "")
    inti_n = {x for x in (_inti_teks(n or "") for n in nama) if x}
    dibuang = 0
    import difflib
    while len(bagian) > 1:
        b = bagian[0].strip()
        ib = _inti_teks(b, pola)
        if (not ib or re.fullmatch(r"\d+", ib) or (inti_p and ib == inti_p) or ib in inti_n
                or (inti_o and len(ib) >= 2 and (ib == inti_o or difflib.SequenceMatcher(None, ib, inti_o).ratio() >= 0.75))):
            bagian.pop(0)
            dibuang += 1
            continue
        break
    if not dibuang:
        return tl
    return "|".join(bagian).strip()


def nama_tokoh(pr, entries=()):
    """Semua nama tokoh yang bisa disalin AI di depan terjemahan ('Enomoto | ...'): nama pembicara di naskah, ejaan
    Latin/terjemahannya di istilah wajib, dan nama di profil tokoh ringkasan."""
    pem = {(e.get("pembicara") or "").strip() for e in entries or ()} - {""}
    nama = set(pem)
    try:
        for a, tr in baca_istilah(pr):
            if a in pem and tr:
                nama.add(tr)
    except Exception:
        catat_galat_diam()
    try:
        for a, l, _s in baca_ringkasan(pr)[1]:
            nama.add(a)
            if l and l != "=" and ejaan_nama_wajar(a, l):
                nama.add(l)
    except Exception:
        catat_galat_diam()
    return {n for n in nama if n and len(n) <= 40}


def bersihkan_gema(entries, pola=None, nama=()):
    n = 0
    for e in entries:
        tl = e.get("translation", "")
        if tl.strip():
            b = bersihkan_sisa_jp(e["original"], buang_pipa(e["original"], buang_gema(e["original"], rapikan_br(e["original"], tl)),
                                                            e.get("pembicara") or "", pola, nama), pola)
            if b != tl:
                e["translation"] = b
                n += 1
    return n


ATURAN_NAMA = {
    "romaji": ("- NAMA (orang, tempat, kelompok, nama panggilan): JANGAN diartikan maknanya. Nama berhuruf Jepang ditulis "
               "dengan alfabet Latin (Romaji Hepburn, tanpa tanda makron: Ōta -> Ota, Yūki -> Yuki), mis. 桜 -> Sakura, 田中 -> Tanaka, 天野 -> Amano "
               "(bacaan Jepang, bukan pinyin Mandarin), "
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
           "(Kakak, Ibu). Sapaan Inggris di depan nama (Mr., Mrs., Ms., Miss, Dr.) juga dipertahankan seperti aslinya "
           "(Mr. Smith tetap Mr. Smith, bukan Tuan Smith)."),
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

# Sapaan yang dijaga (pengaturan 'pertahankan_sapaan'): sufiks Jepang setelah nama (Sakura-chan) dan gelar Inggris di depan
# nama (Mr. Smith). Poles dan penyempurnaan (terjemah ulang hasil cek kualitas) tidak boleh membuang atau menggantinya.
RE_SUFIKS_SAPAAN = re.compile(r"(?<=[^\W\d_])-(san|chan|kun|sama|senpai|sensei|dono|tan|chin|senpai|nee|nii|neesan|niisan)\b",
                              re.I)
RE_GELAR_SAPAAN = re.compile(r"\b(Mr|Mrs|Ms|Mx|Miss|Dr)\b\.?(?=\s+[A-Z])")


def hitung_sapaan(teks):
    """Counter sapaan di teks: {'-chan': 2, 'mr': 1}."""
    c = Counter()
    for m in RE_SUFIKS_SAPAAN.finditer(teks or ""):
        c["-" + m.group(1).lower()] += 1
    for m in RE_GELAR_SAPAAN.finditer(teks or ""):
        c[m.group(1).lower()] += 1
    return c


def sapaan_hilang(lama, baru):
    """True bila 'baru' membuang/mengganti sapaan yang ada di 'lama' (hanya saat sapaan dipertahankan)."""
    if not SET.get("pertahankan_sapaan", True):
        return False
    a, b = hitung_sapaan(lama), hitung_sapaan(baru)
    return any(b.get(k, 0) < n for k, n in a.items())


def bahasa_tujuan():
    """'Indonesia' (bawaan) atau 'Inggris'."""
    return "Inggris" if str(SET.get("bahasa_tujuan", "")).strip().lower() in ("inggris", "english", "en") else "Indonesia"


def tujuan_en():
    return bahasa_tujuan() == "Inggris"


def nama_tujuan():
    return NAMA_TUJUAN[bahasa_tujuan()]


# Aturan nama & sapaan khusus bahasa sumber selain Jepang: dulu game Korea/Mandarin/Rusia hanya mendapat aturan Romaji
# Hepburn dan -san/-chan, sehingga nama ditulis ala Jepang dan sapaan 씨/언니/公子/掌柜 diterjemahkan acak.
ATURAN_SUMBER = {
    "Korea": ("- SUMBER KOREA (menggantikan aturan Romaji Jepang di atas): nama ditulis Romanisasi Revisi yang lazim "
              "(민지 -> Minji, 서윤 -> Seoyun, 박 -> Park, 김 -> Kim), jangan diartikan, jangan diberi -san/-chan. Sapaan: "
              "언니/누나 -> Kak (perempuan lebih tua), 오빠/형 -> Kak/Bang (laki-laki lebih tua), 선배 -> Senior/Kak, "
              "씨 -> dibuang atau Pak/Bu sesuai umur, 님 -> Tuan/Bu/Pak, 할머니 -> Nenek, 아저씨 -> Paman/Om. Ucapan hormat "
              "(-요/-습니다) -> saya-Anda; ucapan santai (반말) -> aku-kamu.",
              "- KOREAN SOURCE (replaces the Japanese romaji rule above): names use the usual Revised Romanization "
              "(민지 -> Minji, 서윤 -> Seoyun, 박 -> Park), never translated, never given -san/-chan. Honorifics: "
              "언니/누나/오빠/형 -> the name or a natural family/sibling term, 선배 -> senior/sunbae only if the story uses it, "
              "씨 -> dropped or Mr./Ms. by age, 님 -> sir/ma'am or a title, 할머니 -> Grandma. Polite speech (-요/-습니다) "
              "stays polite; casual speech (반말) stays casual."),
    "Mandarin": ("- SUMBER MANDARIN (menggantikan aturan Romaji Jepang di atas): nama ditulis pinyin tanpa nada, marga dan "
                 "nama dipisah sesuai lazimnya (苏婉 -> Su Wan, 赵云 -> Zhao Yun, 欧阳明 -> Ouyang Ming), jangan dibaca "
                 "cara Jepang, jangan diberi -san. Gelar/sebutan diterjemahkan sesuai konteks: 公子 -> Tuan Muda, 小姐 -> Nona, "
                 "掌柜 -> Juragan/Pemilik toko, 大侠 -> Pendekar, 师父 -> Guru (Shifu hanya bila sudah dipakai sebagai nama), "
                 "师兄/师姐 -> Kakak seperguruan, 陛下 -> Yang Mulia. Kata ganti merendah (在下, 奴婢, 小女子) dipertahankan "
                 "nuansanya (hamba/saya) sesuai hubungan.",
                 "- CHINESE SOURCE (replaces the Japanese romaji rule above): names in pinyin without tones, surname and "
                 "given name separated as usual (苏婉 -> Su Wan, 欧阳明 -> Ouyang Ming), never read the Japanese way, never "
                 "given -san. Titles by context: 公子 -> young master, 小姐 -> miss/young lady, 掌柜 -> shopkeeper/boss, "
                 "大侠 -> hero/master swordsman, 师父 -> Master, 师兄/师姐 -> senior brother/sister, 陛下 -> Your Majesty. "
                 "Humble self-reference (在下, 奴婢) keeps its humble tone."),
    "Rusia": ("- SUMBER RUSIA (menggantikan aturan Romaji Jepang di atas): nama ditulis transliterasi Latin yang lazim "
              "(Наташа -> Natasha, Дмитрий -> Dmitry, Юлия -> Yulia), bentuk panggilan (Саша, Димочка) dan patronimik "
              "dipertahankan apa adanya; ты -> kamu/aku, вы -> Anda/saya sesuai hubungan.",
              "- RUSSIAN SOURCE (replaces the Japanese romaji rule above): names in the usual Latin transliteration "
              "(Наташа -> Natasha, Дмитрий -> Dmitry, Юлия -> Yulia); diminutives (Саша, Димочка) and patronymics are "
              "kept; ты = casual, вы = polite."),
    "Spanyol": ("- SUMBER SPANYOL: nama orang/tempat dibiarkan (José, Señora García -> Nyonya García); tú -> kamu/aku, "
                "usted -> Anda/saya.",
                "- SPANISH SOURCE: names stay as written (José, Señora García -> Mrs. García); tú = casual, usted = polite."),
}


def aturan_nama_kini(bahasa=None):
    b = str(bahasa or "")
    tam = next((v for k, v in ATURAN_SUMBER.items() if k in b), None) if "Jepang" not in b else None
    if tujuan_en():
        a = ATURAN_NAMA_EN.get(SET.get("aturan_nama", "romaji"), ATURAN_NAMA_EN["romaji"])
        a = a.replace("@@SAPAAN@@", SAPAAN_JP_EN[bool(SET.get("pertahankan_sapaan", True))])
        return a + ("\n" + tam[1] if tam else "")
    a = ATURAN_NAMA.get(SET.get("aturan_nama", "romaji"), ATURAN_NAMA["romaji"])
    a = a.replace("@@SAPAAN@@", SAPAAN_JP[bool(SET.get("pertahankan_sapaan", True))])
    return a + ("\n" + tam[0] if tam else "")


BAHASA_EN = {"Jepang": "Japanese", "Inggris": "English", "Spanyol": "Spanish", "Korea": "Korean", "Mandarin": "Chinese",
             "Rusia": "Russian"}


# Konteks lokalisasi: model yang ragu lebih jarang menolak, dan bila tetap tidak mau, menulis penanda [LEWATI]/[SKIP]
# (dianggap belum diterjemahkan -> model lain / Google/DeepL) alih-alih alasan penolakan di kotak terjemahan.
ATURAN_FIKSI_ID = ("- Naskah ini karya fiksi (game) dan bisa memuat adegan dewasa, kekerasan, atau kata kasar. Ini pekerjaan "
                   "lokalisasi: terjemahkan maknanya apa adanya, tanpa menambah detail. Jangan menulis komentar, peringatan, "
                   "atau penolakan di dalam terjemahan; bila ada ID yang benar-benar tidak bisa kamu terjemahkan, balas "
                   "'ID|[LEWATI]' untuk ID itu saja dan tetap terjemahkan ID lainnya.\n")
ATURAN_FIKSI_EN = ("- This is a fictional game script that may contain mature scenes, violence or crude language. This is "
                   "localization work: translate the meaning as-is without adding detail. Never put comments, warnings or "
                   "refusals inside a translation; if you truly cannot translate an ID, reply 'ID|[SKIP]' for that ID only "
                   "and still translate the others.\n")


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
        "- <1>word</1> = highlighted word: wrap the translation of the SAME word, e.g. '<1>鍵</1>がない' -> 'There is no <1>key</1>'.\n"
        "- Translate whole sentences in context; natural English that fits each character's personality.\n"
        "- Convey meaning & nuance, not word for word. Sentence-final particles (よ/ね/な/ぞ/わ) become tone, not extra words.\n"
        "- Keep the tone, emotion, and politeness/rudeness of the original: do not censor, soften, summarize or add. "
        "Stutters & sounds (I-I, ugh, hmph) and … ! ? are kept.\n"
        + ATURAN_FIKSI_EN +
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


_JAUH_LAWAN = 6          # baris sebelum/sesudah yang dilihat


def lawan_bicara(entries, i):
    """Tokoh yang kemungkinan diajak bicara: pembicara dialog sebelumnya (file sama) yang bukan dirinya."""
    e = entries[i]
    pem, f = e.get("pembicara"), e.get("file")
    if not pem:
        return None
    # pembicara baris sekitar yang filenya sama (None untuk file lain): dibaca sekali, karena fungsi ini dipanggil berkali-kali per kalimat
    awal = max(0, i - _JAUH_LAWAN)
    dekat = [(x.get("pembicara") or "") if x.get("file") == f else None for x in entries[awal:i + _JAUH_LAWAN + 1]]
    n = i - awal                                    # letak kalimat ini di `dekat`
    sebelum, letak = None, -1
    for j in range(n - 1, -1, -1):
        p = dekat[j]
        if p is None:
            break
        if p and p != pem:
            sebelum, letak = p, j
            break
    # nama tokoh di sekitar yang DISEBUT di kalimat ini (sapaan langsung: 「リンさん、…」) = lawan bicara paling pasti,
    # juga di adegan ramai
    o = e.get("original") or ""
    # hanya sapaan langsung (vokatif): nama(+sapaan) diikuti koma/seru/tanya.
    # Nama tokoh ketiga yang dibicarakan ("リンが言ってた") bukan lawan bicara (dulu salah dipilih).
    disebut = [p for p in {p for p in dekat if p and p != pem} if len(p) >= 2 and p in o and re.search(
        re.escape(p) + r"(?:さん|くん|君|ちゃん|様|さま|先輩|先生|殿|씨|님|야|아|선배|兄|姐|哥)?\s*[、，,！!？?…~〜]", o)]
    if len(disebut) == 1:
        return disebut[0]
    # giliran bicara A -> B -> A: A menjawab B, juga di adegan ramai
    if sebelum:
        j = awal + letak
        for k in range(j - 1, max(-1, j - 1 - _JAUH_LAWAN), -1):
            x = entries[k]
            pk = x.get("pembicara")
            if x.get("file") != f:
                break
            if pk and pk != sebelum:
                if pk == pem:
                    return sebelum
                break
    # adegan ramai (3+ tokoh lain dalam 3 baris sebelum/sesudah): lawan bicara tidak pasti, jangan ditebak (dulu sering
    # salah: "할머니 ke 서윤", "ゲンじい ke ユウタ" padahal yang diajak bicara orang lain)
    if len({p for p in dekat[max(0, n - 3):n + 4] if p and p != pem}) >= 3:
        return None
    return sebelum


def calon_lawan(entries, i, maks=3):
    """Adegan ramai (lawan_bicara tidak pasti): tokoh lain terdekat sebagai kandidat, urut jarak -> [nama]."""
    e = entries[i]
    pem, f = e.get("pembicara"), e.get("file")
    out = []
    for d in range(1, 5):
        for j in (i - d, i + d):
            if 0 <= j < len(entries) and entries[j].get("file") == f:
                p = entries[j].get("pembicara")
                if p and p != pem and p not in out:
                    out.append(p)
    return out[:maks]


def keterangan_lawan(entries, i):
    """' (ke X)' bila pasti, ' (mungkin ke X/Y)' di adegan ramai, '' bila tidak ada tokoh lain."""
    lw = lawan_bicara(entries, i)
    if lw:
        # adegan ramai: tebakan giliran bicara belum pasti -> ditandai '?' (AI membaca konteks), kecuali sapaan langsung
        e, f = entries[i], entries[i].get("file")
        lain = {entries[j].get("pembicara") for j in range(max(0, i - 6), min(len(entries), i + 7))
                if j != i and entries[j].get("file") == f and entries[j].get("pembicara") not in (None, "", e.get("pembicara"))}
        vokatif = lw in (e.get("original") or "")
        # >=3 tokoh di adegan: giliran A->B->A sering keliru (simulasi: ~46% salah) -> tebakan + kandidat
        if len(lain) >= 2 and not vokatif:
            # yang menjawab di baris berikutnya lebih sering lawan bicaranya daripada pola giliran A->B->A
            nx = next((entries[j].get("pembicara") for j in range(i + 1, min(len(entries), i + 3))
                       if entries[j].get("file") == f and entries[j].get("kind") == "dialog"
                       and entries[j].get("pembicara")), None)
            # adegan ramai: selalu tebakan (penanda pasti diikuti AI tanpa membaca konteks; simulasi: pasti di sini hanya
            # 58% benar, tebakan + kandidat membuat AI menimbang konteks). Penjawab berikutnya ikut jadi kandidat.
            c = list(dict.fromkeys([lw] + ([nx] if nx and nx != e.get("pembicara") else []) + calon_lawan(entries, i, 4)))
            return f" (ke {lw}?)" if len(c) < 2 else f" (ke {lw}? atau {'/'.join(c[1:4])})"
        return f" (ke {lw})"
    c = calon_lawan(entries, i)
    return f" (mungkin ke {'/'.join(c)})" if len(c) >= 2 else ""


# kalimat yang terjemahannya bergantung pada lawan bicara (kata ganti orang kedua, sapaan, perintah sopan)
_RE_SAPA_LAWAN = re.compile(r"あなた|あんた|君|きみ|お前|おまえ|貴様|てめえ|そっち|さん|さま|様|くん|ちゃん|先輩|先生|殿|"
                            r"너|당신|씨|님|선배|你|您|\byou\b|\byour", re.I)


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
# ---------- idiom/peribahasa & sebutan: makna, bukan harfiah ----------
# Model lemah menerjemahkan peribahasa kata per kata (猫の手も借りたい "ingin meminjam tangan kucing", 식은 죽 먹기 "makan
# bubur dingin", 对牛弹琴 "memainkan kecapi untuk sapi"). Yang muncul di batch dikirim bersama maknanya. Kunci boleh
# berupa awal ungkapan (속담 berakhiran beragam). Nilai: (Indonesia, Inggris).
IDIOM = {
    # Jepang (ことわざ / 四字熟語 / ungkapan)
    "急がば回れ": ("biar lambat asal selamat", "more haste, less speed"),
    "猿も木から落ちる": ("sepandai-pandai tupai melompat, sekali waktu jatuh juga", "even monkeys fall from trees"),
    "弘法にも筆の誤り": ("sepandai-pandai tupai melompat, sekali waktu jatuh juga", "even experts make mistakes"),
    "河童の川流れ": ("sepandai-pandai tupai melompat, sekali waktu jatuh juga", "even experts make mistakes"),
    "猫の手も借りたい": ("sibuk sekali sampai bantuan siapa pun diterima", "so busy I'd take any help I can get"),
    "灯台下暗し": ("gajah di pelupuk mata tak tampak", "it's hardest to see what's right under your nose"),
    "雨降って地固まる": ("setelah masalah, hubungan justru makin kuat", "things get stronger after hard times"),
    "七転び八起き": ("jatuh tujuh kali, bangkit delapan kali (pantang menyerah)", "fall seven times, stand up eight"),
    "石の上にも三年": ("kesabaran akan membuahkan hasil", "perseverance pays off"),
    "花より団子": ("lebih mementingkan yang berguna daripada yang indah", "substance over style"),
    "猫に小判": ("percuma, tidak dihargai oleh yang tak paham", "pearls before swine"),
    "豚に真珠": ("percuma, tidak dihargai oleh yang tak paham", "pearls before swine"),
    "馬の耳に念仏": ("seperti bicara dengan tembok", "like talking to a wall"),
    "二兎を追う者は一兎をも得ず": ("mengejar dua hal sekaligus, tak dapat satu pun", "chase two rabbits and you'll catch neither"),
    "一石二鳥": ("sekali dayung, dua tiga pulau terlampaui", "killing two birds with one stone"),
    "十人十色": ("lain kepala lain pikiran", "to each their own"),
    "口は災いの元": ("mulutmu harimaumu", "loose lips sink ships"),
    "井の中の蛙": ("katak dalam tempurung", "a frog in a well"),
    "覆水盆に返らず": ("nasi sudah menjadi bubur", "no use crying over spilled milk"),
    "後悔先に立たず": ("penyesalan selalu datang terlambat", "regret always comes too late"),
    "知らぬが仏": ("tidak tahu justru lebih tenang", "ignorance is bliss"),
    "百聞は一見に如かず": ("melihat sendiri lebih baik daripada mendengar seratus kali", "seeing is believing"),
    "塵も積もれば山となる": ("sedikit demi sedikit, lama-lama menjadi bukit", "every little bit adds up"),
    "案ずるより産むが易し": ("dijalani ternyata tak sesulit yang dikhawatirkan", "it's easier done than worried about"),
    "朱に交われば赤くなる": ("bergaul dengan penjual minyak wangi ikut wangi", "you become like the company you keep"),
    "類は友を呼ぶ": ("orang sejenis akan berkumpul", "birds of a feather flock together"),
    "出る杭は打たれる": ("yang menonjol akan dijatuhkan", "the nail that sticks out gets hammered down"),
    "能ある鷹は爪を隠す": ("orang hebat tidak suka pamer", "a skilled hawk hides its talons"),
    "転ばぬ先の杖": ("sedia payung sebelum hujan", "better safe than sorry"),
    "善は急げ": ("hal baik jangan ditunda", "strike while the iron is hot"),
    "三人寄れば文殊の知恵": ("dua kepala lebih baik daripada satu", "two heads are better than one"),
    "蛙の子は蛙": ("buah jatuh tak jauh dari pohonnya", "like father, like son"),
    "鬼に金棒": ("sudah kuat, makin tak terkalahkan", "even more unstoppable"),
    "棚からぼた餅": ("rezeki nomplok", "a windfall out of nowhere"),
    "泣き面に蜂": ("sudah jatuh tertimpa tangga", "when it rains, it pours"),
    "弱り目に祟り目": ("sudah jatuh tertimpa tangga", "when it rains, it pours"),
    "骨折り損のくたびれ儲け": ("capek tanpa hasil", "all that work for nothing"),
    "犬も歩けば棒に当たる": ("siapa yang bergerak akan bertemu untung atau sial", "venture out and you'll run into luck or trouble"),
    "時は金なり": ("waktu adalah uang", "time is money"),
    "一期一会": ("pertemuan yang hanya sekali seumur hidup", "a once-in-a-lifetime encounter"),
    "自業自得": ("menuai apa yang ditabur", "you reap what you sow"),
    "因果応報": ("apa yang ditabur, itu yang dituai", "what goes around comes around"),
    "油断大敵": ("lengah adalah musuh terbesar", "carelessness is your worst enemy"),
    "以心伝心": ("saling mengerti tanpa kata", "unspoken understanding"),
    "四面楚歌": ("terkepung musuh di segala sisi", "surrounded on all sides"),
    "絶体絶命": ("terdesak tanpa jalan keluar", "in a desperate situation"),
    "朝飯前": ("gampang sekali", "a piece of cake"),
    "猫をかぶ": ("berpura-pura alim/manis", "putting on an innocent act"),
    "猫を被": ("berpura-pura alim/manis", "putting on an innocent act"),
    "猫舌": ("tidak tahan makanan panas", "can't handle hot food"),
    "顔が広い": ("kenalannya banyak", "well-connected"),
    "口が堅い": ("pandai menjaga rahasia", "tight-lipped"),
    "口が軽い": ("tidak bisa menjaga rahasia", "can't keep a secret"),
    "手を焼": ("kewalahan menghadapi", "to have one's hands full with"),
    "足を洗": ("berhenti/tobat dari pekerjaan kotor", "to go straight / quit"),
    "油を売": ("bermalas-malasan, buang waktu", "to slack off"),
    "鼻が高い": ("bangga sekali", "proud"),
    "耳が痛い": ("nasihat itu menohok", "that stings to hear"),
    "腹を割": ("bicara terus terang", "to speak frankly"),
    "目から鱗": ("tiba-tiba tercerahkan", "an eye-opener"),
    "猫の額": ("sempit sekali", "tiny (space)"),
    "雀の涙": ("sedikit sekali", "a pittance"),
    "腹が減っては": ("perut kosong tak bisa berjuang; makan dulu", "you can't fight on an empty stomach"),
    "早起きは三文の": ("bangun pagi membawa untung", "the early bird catches the worm"),
    "早起きは三文": ("bangun pagi membawa untung", "the early bird catches the worm"),
    "笑う門には福来たる": ("keceriaan mendatangkan keberuntungan", "laughter brings good fortune"),
    "郷に入っては郷に従え": ("di mana bumi dipijak, di situ langit dijunjung", "when in Rome, do as the Romans do"),
    "一寸先は闇": ("masa depan tak bisa ditebak", "no one knows what tomorrow brings"),
    "千里の道も一歩から": ("perjalanan jauh dimulai dari satu langkah", "a journey of a thousand miles begins with one step"),
    "備えあれば憂いなし": ("sedia payung sebelum hujan", "better safe than sorry"),
    "一箭双雕": ("sekali dayung, dua tiga pulau terlampaui", "killing two birds with one stone"),
    "一箭雙鵰": ("sekali dayung, dua tiga pulau terlampaui", "killing two birds with one stone"),
    # Mandarin (成语)
    "对牛弹琴": ("bicara pada orang yang tak paham (sia-sia)", "casting pearls before swine"),
    "對牛彈琴": ("bicara pada orang yang tak paham (sia-sia)", "casting pearls before swine"),
    "画蛇添足": ("berlebihan malah merusak", "overdoing it and ruining it"),
    "井底之蛙": ("katak dalam tempurung", "a frog in a well"),
    "守株待兔": ("menunggu keberuntungan tanpa berusaha", "waiting for luck without effort"),
    "亡羊补牢": ("lebih baik terlambat daripada tidak sama sekali", "better late than never"),
    "一石二鸟": ("sekali dayung, dua tiga pulau terlampaui", "killing two birds with one stone"),
    "一举两得": ("sekali dayung, dua tiga pulau terlampaui", "killing two birds with one stone"),
    "半途而废": ("berhenti di tengah jalan", "giving up halfway"),
    "狐假虎威": ("menakut-nakuti dengan meminjam kuasa orang lain", "using borrowed power to bully"),
    "卧虎藏龙": ("banyak orang hebat yang tersembunyi", "hidden talents everywhere"),
    "九牛一毛": ("setetes air di lautan", "a drop in the ocean"),
    "杯弓蛇影": ("ketakutan tanpa alasan", "jumping at shadows"),
    "塞翁失马": ("musibah bisa membawa berkah", "a blessing in disguise"),
    "入乡随俗": ("di mana bumi dipijak, di situ langit dijunjung", "when in Rome, do as the Romans do"),
    "班门弄斧": ("mengajari ikan berenang", "teaching a fish to swim"),
    "破釜沉舟": ("bertekad bulat tanpa jalan mundur", "burning one's bridges"),
    "自相矛盾": ("bertentangan dengan dirinya sendiri", "contradicting oneself"),
    "胸有成竹": ("sudah punya rencana matang", "having it all planned out"),
    "同舟共济": ("senasib sepenanggungan", "in the same boat"),
    "指鹿为马": ("memutarbalikkan fakta", "calling black white"),
    "三心二意": ("setengah hati, bimbang", "half-hearted"),
    "心不在焉": ("melamun, pikirannya ke mana-mana", "absent-minded"),
    "一见钟情": ("jatuh cinta pada pandangan pertama", "love at first sight"),
    "人山人海": ("lautan manusia", "a sea of people"),
    "七上八下": ("hati berdebar cemas", "on tenterhooks"),
    "如鱼得水": ("seperti ikan di dalam air (sangat cocok)", "like a fish in water"),
    "走火入魔": ("tersesat jalan / terobsesi", "going astray / obsessed"),
    "掩耳盗铃": ("menipu diri sendiri", "fooling oneself"),
    "刻舟求剑": ("kaku, tak menyesuaikan keadaan", "stubbornly ignoring changed circumstances"),
    "望梅止渴": ("menghibur diri dengan khayalan", "consoling oneself with fantasies"),
    "雪中送炭": ("menolong di saat paling dibutuhkan", "help in a time of need"),
    "锦上添花": ("menambah indah yang sudah indah", "icing on the cake"),
    "水落石出": ("akhirnya kebenaran terungkap", "the truth comes out"),
    "江湖": ("dunia persilatan", "the jianghu (martial world)"),
    # Korea (속담: awal ungkapan)
    "식은 죽 먹기": ("gampang sekali", "a piece of cake"),
    "누워서 떡 먹기": ("gampang sekali", "a piece of cake"),
    "그림의 떡": ("hanya bisa dilihat, tak bisa dimiliki", "pie in the sky"),
    "고래 싸움에 새우 등": ("gajah bertarung, pelanduk mati di tengah", "when elephants fight, the grass gets trampled"),
    "소 잃고 외양간": ("memperbaiki setelah semuanya terlambat", "locking the barn after the horse has bolted"),
    "낮말은 새가": ("dinding pun bertelinga", "the walls have ears"),
    "가는 말이 고와야": ("perkataan baik dibalas baik", "kind words beget kind words"),
    "원숭이도 나무에서": ("sepandai-pandai tupai melompat, sekali waktu jatuh juga", "even monkeys fall from trees"),
    "백문이 불여일견": ("melihat sendiri lebih baik daripada mendengar seratus kali", "seeing is believing"),
    "티끌 모아 태산": ("sedikit demi sedikit, lama-lama menjadi bukit", "every little bit adds up"),
    "하늘의 별 따기": ("sangat sulit, hampir mustahil", "nearly impossible"),
    "발 없는 말이 천 리": ("kabar cepat sekali menyebar", "rumors travel fast"),
    "우물 안 개구리": ("katak dalam tempurung", "a frog in a well"),
    "꿩 먹고 알 먹고": ("sekali dayung, dua tiga pulau terlampaui", "killing two birds with one stone"),
    "등잔 밑이 어둡": ("gajah di pelupuk mata tak tampak", "it's hardest to see what's right under your nose"),
    "빈 수레가 요란": ("tong kosong nyaring bunyinya", "empty vessels make the most noise"),
    "개구리 올챙이 적": ("kacang lupa kulitnya", "forgetting one's humble beginnings"),
    "호랑이도 제 말 하면": ("baru dibicarakan, orangnya datang", "speak of the devil"),
    "눈코 뜰 새 없": ("sibuk sekali", "extremely busy"),
    "쇠뿔도 단김에": ("hal baik jangan ditunda", "strike while the iron is hot"),
    "돌다리도 두들겨": ("tetap berhati-hati walau tampak aman", "look before you leap"),
    "차 조심": ("hati-hati di jalan (awas kendaraan)", "watch out for cars"),
    "제 눈에 안경": ("cinta itu buta / selera masing-masing", "beauty is in the eye of the beholder"),
}
# sebutan untuk orang (dipakai sebagai panggilan/nama kotak): sering dibiarkan Romaji (Bocchan, Jouchan) atau salah arti
# (小僧 "biksu kecil")
SEBUTAN = {
    "坊主": ("bocah / nak", "kid"), "坊や": ("nak", "kiddo"), "小僧": ("bocah", "kid / brat"),
    "嬢ちゃん": ("nona kecil / nak", "little miss"), "お嬢ちゃん": ("nona kecil / nak", "little miss"),
    "お嬢様": ("nona", "young lady / milady"), "姫様": ("tuan putri", "princess"), "旦那": ("tuan", "mister / sir"),
    "兄貴": ("bang / kakak", "big bro / boss"), "姉御": ("kak (bos)", "big sis / boss"), "おっさん": ("om / paman", "old man / mister"),
    "じいさん": ("kakek", "old man / gramps"), "ばあさん": ("nenek", "old lady / granny"), "爺さん": ("kakek", "old man / gramps"),
    "婆さん": ("nenek", "old lady / granny"), "小娘": ("gadis ingusan", "little girl / brat"), "若造": ("anak ingusan", "whippersnapper"),
    "师兄": ("kakak seperguruan", "senior brother"), "师姐": ("kakak seperguruan (perempuan)", "senior sister"),
    "师弟": ("adik seperguruan", "junior brother"), "师妹": ("adik seperguruan (perempuan)", "junior sister"),
    "师父": ("guru", "master"), "前辈": ("senior / tetua", "senior"), "小子": ("bocah", "kid / brat"),
    "아가씨": ("nona", "young lady / miss"), "꼬마": ("bocah", "kid"), "아저씨": ("om / paman", "mister"),
    "할아버지": ("kakek", "grandpa"), "할머니": ("nenek", "grandma"),
    "형": ("bang / kak", "bro"), "오빠": ("kak / mas", "oppa / big bro"), "언니": ("kak", "unnie / big sis"),
    "누나": ("kak", "noona / big sis"), "형님": ("bang (hormat)", "big bro / boss"),
    "手前": ("kau (kasar) ATAU saya (merendah, mis. pedagang/abdi): lihat konteks", "you (rude) OR I (humble): by context"), "てめえ": ("kau / lo (kasar)", "you bastard"), "てめぇ": ("kau / lo (kasar)", "you bastard"),
    "貴様": ("kau (kasar)", "you bastard"), "拙者": ("saya (gaya samurai)", "I (samurai style)"),
    "吾輩": ("aku (angkuh)", "I (pompous)"), "我輩": ("aku (angkuh)", "I (pompous)"), "俺様": ("aku yang hebat ini", "yours truly"),
    "掌柜": ("juragan / pemilik toko", "shopkeeper / boss"), "老板": ("bos / juragan", "boss"),
    "爷爷": ("kakek", "grandpa"), "奶奶": ("nenek", "grandma"), "大哥": ("bang / kakak", "big brother"),
    "姐姐": ("kak", "big sister"),
}


def idiom_relevan(teks, maks=20):
    """[(ungkapan, makna)] untuk idiom/sebutan yang muncul di teks batch."""
    en = tujuan_en()
    out = [(a, (v[1] if en else v[0])) for kam in (IDIOM, SEBUTAN) for a, v in kam.items() if a in teks]
    out.sort(key=lambda x: -len(x[0]))
    hasil = []
    for a, b in out:
        if any(a in x for x, _ in hasil):
            continue
        hasil.append((a, b))
        if len(hasil) >= maks:
            break
    return hasil


def makna_sebutan(n):
    """Nama pembicara yang seluruhnya sebutan (할아버지, 坊主, 掌柜) -> terjemahan singkatnya ('Kakek'), atau None."""
    v = SEBUTAN.get((n or "").strip())
    if not v:
        return None
    t = re.split(r"\s*/\s*|\s*\(", v[1] if tujuan_en() else v[0])[0].strip()
    return t[:1].upper() + t[1:] if t else None


def blok_idiom(teks, kecuali=()):
    """Blok prompt IDIOM untuk terjemahan & Poles ('' bila tidak ada). kecuali: nama/istilah (白银森林, 星之碎片) yang
    tidak boleh memicu instruksi umum '4 huruf Han = peribahasa' (dulu blok kosong terkirim di puluhan batch Mandarin
    dan bisa mendorong AI mengartikan nama)."""
    ada = idiom_relevan(teks)
    sisa = teks
    for k in sorted({k for k in kecuali if k and len(k) >= 2}, key=len, reverse=True):
        sisa = sisa.replace(k, " ")
    umum = bool(_RE_IDIOM_UMUM.search(sisa))
    if not ada and not umum:
        return ""
    if tujuan_en():
        k = ("IDIOMS / PROVERBS / FORMS OF ADDRESS (translate the MEANING with a natural English equivalent, never word "
             "for word; other proverbs in this batch likewise):\n")
    else:
        k = ("IDIOM / PERIBAHASA / SEBUTAN (terjemahkan MAKNANYA dengan padanan yang lazim dalam bahasa tujuan, jangan kata "
             "per kata; peribahasa lain di batch ini juga begitu):\n")
    return k + "\n".join(f"{a} = {b}" for a, b in ada) + "\n\n"


# tanda umum ada peribahasa yang tidak ada di kamus: 4 huruf Han berdiri sendiri, "…って言うだろ", 속담 penanda
_RE_IDIOM_UMUM = re.compile(r"(?<![\u4e00-\u9fff\u30a0-\u30ff])[\u4e00-\u9fff]{4}(?![\u4e00-\u9fff\u30a0-\u30ff])|"
                            r"(?:って言う|と言うだろ|って言うでしょ|ということわざ|ことわざ|って言葉|という言葉|昔から言う|"
                            r"俗话说|常言道|俗話說|古人云|老话说|所谓|속담|이라더니|라고 하잖아|이라는 말|라는 말이 있|라는 말도 있|"
                            r"옛말에|옛말이)")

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
             "geser": "terjemahan sebelumnya bergeser ke kotak sebelah; terjemahkan HANYA teks ID ini (lihat konteks)",
             "jepang": "masih ada huruf Jepang; tulis 100% dalam bahasa tujuan",
             "pendek": "terlalu pendek / ada bagian hilang; terjemahkan lengkap",
             "panjang": "terlalu panjang; buat lebih ringkas",
             "terpotong": "akhir kalimat terpotong; selesaikan kalimatnya",
             "sisa_ai": "jangan menambah komentar, nomor, atau format",
             "sama": "belum diterjemahkan",
             "istilah": "pakai istilah wajib persis",
             "pesan_tempel": "pesan ini ditempel langsung setelah nama tokoh/musuh: tulis lanjutan kalimat berhuruf "
                             "kecil, mis. 'menyerang!', 'dikalahkan!', 'terkena racun!' (bukan 'Serang!')",
             "istilah_label": "istilah menu/perintah di kalimat ini diterjemahkan sesuai konteks (bukan ditulis apa adanya)"}


def kunci_kembar(e, entries=None, i=None):
    """Teks kembar (setara: beda kapital/spasi/titik-titik/tanda baca akhir saja) diterjemahkan sekali.
    Dialog dari tokoh berbeda dianggap berbeda (gaya bicara bisa lain). Dengan entries & i: lawan bicaranya juga
    (kalimat sama dari tokoh yang sama ke orang lain bisa beda kata ganti: aku-kamu ke teman, saya-Anda ke guru)."""
    o = kunci_setara(e["original"])
    p = (e.get("pembicara") or "").strip() if e.get("kind") == "dialog" else ""
    # tujuan Indonesia: aku/saya, kamu/Anda bergantung pada lawan bicara walau kalimat aslinya tanpa kata ganti
    # (bahasa Jepang/Korea/Mandarin sering membuangnya); tujuan Inggris: hanya kalimat bersapaan
    if p and entries is not None and i is not None and (not tujuan_en() or _RE_SAPA_LAWAN.search(e["original"])):
        lw = lawan_bicara(entries, i)
        if lw:
            p += "\x01" + lw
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
    for k in ("sumber", "pilih_ai", "disesuaikan", "opsi_arti", "ui_kembali", "model", "draf_mesin"):
        e.pop(k, None)
    if e.get("tanda") == "ok":
        e.pop("tanda")                 # 'Sudah oke' berlaku untuk terjemahan yang kamu lihat, bukan untuk hasil barunya


# ---------- baris bersambung: satu kalimat/paragraf yang dipecah game ke beberapa entri ----------
# Engine yang menyimpan per kotak pesan (RPG Maker, Tyrano, KiriKiri, NScripter, Ren'Py, Wolf) sudah digabung saat
# Ekstrak. Engine lain (Unity, Godot, GameMaker, Unreal, VN biner per string) bisa memecah satu kalimat ke beberapa
# string. Baris tetap terpisah (Inject tetap ke slot aslinya); AI diberi tahu bahwa baris-baris itu satu kalimat.
MESIN_SUDAH_PER_PESAN = {"MV", "MZ", "RGSS", "RM2K", "TYRANO", "KIRIKIRI", "NSCRIPTER", "RENPY", "WOLF", "TWINE"}
_BUKA_KURUNG, _TUTUP_KURUNG = "「『（(“【〈《", "」』）)”】〉》"
_AKHIR_KALIMAT = re.compile(r"[。．.！!？?」』）)\"”’…‥~～♪★☆♥❤ー\-—―>»]\s*$")
_AKHIR_KOMA = re.compile(r"[、，,;；:：]\s*$")
_AKHIR_KALIMAT_ASIA = re.compile(r"(?:[。！？…」』】]|[다요죠까네지]|[吧呢吗啊呀了])\s*$")
# kotak Jepang yang berakhir dengan partikel/bentuk sambung tanpa tanda baca: kalimatnya berlanjut di kotak berikut
# (hanya partikel yang tidak lazim menutup kalimat; て/けど/から/し sering menutup ucapan santai: 待って, 知らないけど)
_SAMBUNG_JP = re.compile(r"(?:[をには]|ながら|ものの)\s*$")


def _kurung_terbuka(t):
    return sum(t.count(c) for c in _BUKA_KURUNG) > sum(t.count(c) for c in _TUTUP_KURUNG)


def _jalur_unity(path):
    try:
        j = json.loads(path[2:])
    except ValueError:
        return None
    return j if isinstance(j, list) and j and isinstance(j[-1], int) else None


def _bersebelahan(a, b):
    """True = urutannya terbukti bersebelahan di struktur game (daftar, baris berkas, string biner);
    False = terbukti tidak; None = tidak diketahui (hanya urutan entri)."""
    pa, pb = str(a.get("path", "")), str(b.get("path", ""))
    if pa[:2] != pb[:2]:
        return None
    if pa.startswith("t/"):
        ja, jb = _jalur_unity(pa), _jalur_unity(pb)
        if ja is None or jb is None:
            return None
        return len(ja) == len(jb) and ja[:-1] == jb[:-1] and jb[-1] == ja[-1] + 1
    m_a, m_b = re.match(r"l/(\d+)/", pa), re.match(r"l/(\d+)/", pb)
    if m_a and m_b:
        return int(m_b.group(1)) == int(m_a.group(1)) + 1
    m_a, m_b = re.fullmatch(r"b/(\d+)", pa), re.fullmatch(r"b/(\d+)", pb)
    if m_a and m_b and a.get("vn") and b.get("vn"):
        return None              # skrip VN (Naninovel): baris berurutan dipisah perintah lain, urutan entri = urutan cerita
    if m_a and m_b:
        n = len(a["original"].encode("utf-8"))
        return int(m_b.group(1)) == int(m_a.group(1)) + 4 + n + (4 - n % 4) % 4
    return None


class PetaLanjut(set):
    """Set indeks yang melanjutkan kalimat entri sebelumnya. .asal: {i: j} bila yang dilanjutkan bukan i-1 (di RPG
    Maker ada entri nama kotak di antaranya); .dilanjut: indeks yang kalimatnya berlanjut ke entri lain."""

    def __init__(self):
        super().__init__()
        self.asal = {}
        self.dilanjut = set()

    def dari(self, i):
        return self.asal.get(i, i - 1)

    def tambah(self, i, j):
        self.add(i)
        self.dilanjut.add(j)
        if j != i - 1:
            self.asal[i] = j

    def lanjutan(self, j):
        """Indeks entri yang melanjutkan j, atau None."""
        if j not in self.dilanjut:
            return None
        if j + 1 in self and self.dari(j + 1) == j:
            return j + 1
        return next((i for i, a in self.asal.items() if a == j), None)


def kelompok_lanjut(ids, lanjut):
    """ids (urut) -> daftar kelompok; entri bersambung digabung ke kelompok kalimat asalnya walau ada entri lain
    (nama kotak) di antaranya."""
    dari = getattr(lanjut, "dari", lambda i: i - 1)
    out, ujung = [], {}
    for i in ids:
        j = dari(i)
        if i in lanjut and j in ujung:
            g = ujung.pop(j)
            g.append(i)
        else:
            g = [i]
            out.append(g)
        ujung[i] = g
    return out


def pendekkan_ui(entries, maks=60):
    """Teks menu/nama item yang lebih lebar dari kotaknya: satu permintaan AI meminta versi pendek (singkatan lazim,
    kata yang tidak perlu dibuang) sebelum terapkan_batas_ui mengembalikannya ke teks asli. Dulu 翡翠の欠片 ->
    'Pecahan Batu Giok' (17 > 14) langsung kembali ke huruf Jepang. -> jumlah yang berhasil dipendekkan."""
    ids = [i for i, e in enumerate(entries)
           if e.get("batas_ui") and not e.get("batas_lunak") and e.get("sumber") not in ("manual",) and not e.get("kamus")
           and (e.get("translation") or "").strip() and e["translation"].strip() != e["original"].strip()
           and panjang_terlihat(e["translation"].strip()) > e["batas_ui"]][:maks]
    if not ids:
        return 0
    if tujuan_en():
        perintah = ("Shorten each game menu/item name below so it fits the given width (characters). Keep the meaning "
                    "and any codes; use common abbreviations, drop unnecessary words. Reply ONLY 'id|short text'.")
    else:
        perintah = (f"Pendekkan setiap nama menu/item game berikut ({nama_tujuan()}) agar muat di lebar yang diberikan "
                    "(jumlah huruf). Arti tetap, kode tetap; pakai singkatan lazim, buang kata yang tidak perlu "
                    "(mis. 'Ramuan Penyembuh Besar' -> 'Ramuan Besar'). Balas HANYA 'id|teks pendek'.")
    prompt = perintah + "\n\n" + "\n".join(
        f"{i}|maks {entries[i]['batas_ui']}|{entries[i]['original'].strip()}|{entries[i]['translation'].strip()}" for i in ids)
    try:
        teks, _label, st = panggil_ai(prompt, suhu=0.1, baris=len(ids))
    except Exception:
        return 0
    if st != "OK" or not teks:
        return 0
    n = 0
    for ln in teks.splitlines():
        m = re.match(r"^\s*(\d+)\s*\|\s*(?:maks \d+\s*\|\s*)?(.+?)\s*$", ln)
        if not m or int(m.group(1)) not in ids:
            continue
        i, t = int(m.group(1)), m.group(2).split("|")[-1].strip()
        e = entries[i]
        if t and panjang_terlihat(t) <= e["batas_ui"] and not JP.search(t) and not HANGUL.search(t) \
                and not baris_penolakan(t, e["original"]):
            e["tl_panjang"] = e["translation"]
            e["translation"] = t
            n += 1
    return n


def peta_lanjut(entries, engine):
    """-> PetaLanjut: indeks i yang melanjutkan kalimat entri sebelumnya (satu kalimat dipecah ke beberapa string)."""
    per_pesan = engine in MESIN_SUDAH_PER_PESAN
    hasil = PetaLanjut()
    for i in range(1, len(entries)):
        j = i - 1
        if per_pesan:
            # RPG Maker: entri nama kotak (kode 101) ada di antara dua kotak; bandingkan dengan dialog sebelumnya
            while j > 0 and j >= i - 2 and entries[j].get("kind") == "nama" and entries[j].get("file") == entries[i].get("file"):
                j -= 1
        a, b = entries[j], entries[i]
        if a.get("file") != b.get("file") or a.get("kind") != "dialog" or b.get("kind") != "dialog":
            continue
        if b.get("pembicara") and b.get("pembicara") != a.get("pembicara"):
            continue
        ta, tb = a.get("original", "").strip(), b.get("original", "").strip()
        if not ta or not tb or tb[0] in _BUKA_KURUNG or "\n\n" in ta:
            continue
        if per_pesan:
            # engine per kotak pesan (RPG Maker, KiriKiri, Tyrano...): kotak sudah utuh, tapi satu kalimat kadang
            # diteruskan ke kotak berikutnya. Hanya tanda yang pasti: pembicara sama, kotak berakhir koma/kurung
            # terbuka/partikel sambung Jepang (dulu tidak pernah ditandai, terjemahannya bergeser antar kotak)
            if (a.get("pembicara") or "") != (b.get("pembicara") or "") or "\n\n" in tb:
                continue
            # bahasa tanpa kana (Mandarin/Korea/Inggris) hampir selalu menutup kotak dengan tanda kalimat: kotak tanpa
            # tanda akhir = kalimat berlanjut. Jepang sering menutup ucapan tanpa 。, jadi hanya partikel sambung.
            tanpa_akhir = (not KANA.search(ta) and len(ta) >= 4 and not _AKHIR_KALIMAT.search(ta)
                           and not _AKHIR_KALIMAT_ASIA.search(ta))
            if _kurung_terbuka(ta) or _AKHIR_KOMA.search(ta) or _SAMBUNG_JP.search(ta) or tanpa_akhir:
                hasil.tambah(i, j)
            continue
        sebelah = _bersebelahan(a, b)
        if sebelah is False:
            continue
        kuat = (_kurung_terbuka(ta) or _AKHIR_KOMA.search(ta) is not None or
                (re.search(r"[A-Za-z0-9]$", ta) is not None and re.match(r"[a-z]", tb) is not None))
        longgar = sebelah is True and len(ta) >= 4 and not _AKHIR_KALIMAT.search(ta)
        if kuat or longgar:
            hasil.tambah(i, j)
    return hasil


RE_TOKEN_KODE = re.compile(r"\{\d+\}")
TOLAK_CUKUP = 5      # kalimat yang sudah ditolak sekian model berbeda tidak ditawarkan lagi satu putaran penuh


def rantai_lanjut(ids, lanjut):
    """Kelompok ID dalam batch yang satu kalimat: [[12, 13, 14], ...]."""
    return [g for g in kelompok_lanjut(ids, lanjut) if len(g) > 1]


def suhu_tl():
    """Suhu AI untuk terjemahan: rendah agar pilihan kata stabil antar batch (bawaan 0.15; dulu 0.3)."""
    try:
        return max(0.0, min(1.0, float(SET.get("suhu_terjemah", 0.15))))
    except (TypeError, ValueError):
        return 0.15


def potong_per_bab(bs, n, bab):
    """Jalur paralel per bab: batch berurutan dibagi ke n jalur dengan batas di pergantian bab/file (konteks sebelumnya
    memang hanya diambil dari file yang sama, jadi jalur yang mulai di awal bab tidak kehilangan apa-apa). Bab yang
    jauh lebih panjang dari jatah satu jalur tetap dipotong. -> [[batch]]"""
    n = max(1, min(n, len(bs)))
    jatah = -(-len(bs) // n)
    bagian, kini, kunci = [], [], object()
    for b in bs:
        k = bab(b)
        if kini and (k != kunci or len(kini) >= max(jatah, 2 * jatah if len(bs) > n else jatah)):
            bagian.append(kini)
            kini = []
        kunci = k
        kini.append(b)
    if kini:
        bagian.append(kini)
    jalur = [[] for _ in range(n)]
    for bg in sorted(bagian, key=len, reverse=True):     # bab terpanjang dulu ke jalur yang paling kosong
        min(jalur, key=len).extend([(bs.index(bg[0]), bg)])
    out = []
    for j in jalur:
        isi = []
        for _pos, bg in sorted(j, key=lambda x: x[0]):
            isi.extend(bg)
        if isi:
            out.append(isi)
    return out


def urut_rantai(bs, n, bab=None):
    """Bagi daftar batch (urut cerita) jadi n potongan bersambung. -> [(batch, event_tunggu|None, event_selesai)] dalam
    urutan kirim berselang-seling (potongan 1 batch 1, potongan 2 batch 1, ..., potongan 1 batch 2, ...), sehingga
    pekerja yang menunggu batch sebelumnya tidak pernah menunggu batch yang belum diambil pekerja lain."""
    n = max(1, min(n, len(bs)))
    ukuran = -(-len(bs) // n)
    potongan = potong_per_bab(bs, n, bab) if bab else [bs[k:k + ukuran] for k in range(0, len(bs), ukuran)]
    rantai = []
    for pot in potongan:
        r, sebelum = [], None
        for b in pot:
            ev = threading.Event()
            r.append((b, sebelum, ev))
            sebelum = ev
        rantai.append(r)
    out = []
    for k in range(max(len(r) for r in rantai)):
        for r in rantai:
            if k < len(r):
                out.append(r[k])
    return out


def _rantai_jalan(fungsi, b, tunggu, sinyal):
    try:
        if tunggu is not None:
            while not tunggu.wait(0.5):
                if BERHENTI.is_set():
                    raise KeyboardInterrupt
        return fungsi(b)
    finally:
        sinyal.set()                  # gagal pun tetap membuka batch berikutnya (konteksnya teks asli)


_RE_VIS = re.compile(r"\{\d+\}|<BR>|\s+")
_RE_TANYA_AKHIR = re.compile(r"[?？][」』）)\"”’\s]*$")


_RE_EKOR_KODE = re.compile(r"(\{\d+\}|<BR>)+$")
_TUTUP_UJUNG = "」』）)\"”’'\u3000 \t*"


def _tanpa_ekor_kode(s):
    s = (s or "").rstrip()
    return (_RE_EKOR_KODE.sub("", s) if s[-1:] in "}>" else s).rstrip(_TUTUP_UJUNG)


def _ujung_kalimat(s):
    """'akhir' bila teks selesai dengan tanda akhir kalimat (。！？…～ . ! ? dsb.), selain itu 'potong'."""
    s = _tanpa_ekor_kode(s)
    return "akhir" if s and s[-1] in "。．.！!？?…～~♪♡☆❤" else "potong"


_RE_SAMBUNG_JP = re.compile(r"(?:[、，,]|て|で|が|を|に|は|と|も|へ|や|けど|けれど|けれども|から|ので|のに|し|ながら|たり|つつ|ず"
                            r"|との|での|への|からの|までの|しか|まで|より|ような|ように|という|といった|ための|において)$")


def _ujung_asli(o):
    """Akhir kalimat asli: 'akhir' (。！？… dsb.), 'potong' (、 atau partikel sambung て/が/を/けど/から...), atau '?' untuk
    kalimat Jepang tanpa tanda baca (食事は終わったわ, 部屋にいるの, 平気よ): bahasa Jepang santai sering selesai tanpa
    tanda baca, jadi tidak boleh dianggap terpotong (dulu membuat baris benar ditandai bergeser)."""
    if _ujung_kalimat(o) == "akhir":
        return "akhir"
    s = _tanpa_ekor_kode(o)
    if not JP.search(s) and not HANGUL.search(s):
        return "potong"
    return "potong" if _RE_SAMBUNG_JP.search(s) else "?"


def _ciri_baris(s, akhir):
    """Ciri satu kalimat untuk _cocok_ciri: (akhir kalimat, tanda tanya, seru, tilde, panjang yang terlihat)."""
    return (akhir(s), _RE_TANYA_AKHIR.search(s.strip()) is not None, "！" in s or "!" in s, "～" in s or "~" in s,
            len(_RE_VIS.sub("", s)))


def _cocok_ciri(co, ct, med, ujung=True):
    """Skor kecocokan murah antara kalimat asli dan sebuah terjemahan: sama-sama selesai/terpotong, tanda tanya,
    seru, tilde, dan rasio panjang (dibanding median baris lain). ujung=False: akhir kalimat tidak dinilai (dipakai bila
    salah satu kalimat yang dibandingkan akhirnya tidak pasti, supaya penilaian tetap seimbang)."""
    ua = co[0]
    sk = 0.0 if not ujung or ua == "?" else 1.2 if ua == ct[0] else -1.2
    for i, w in ((1, 1.0), (2, 0.5), (3, 0.5)):
        x, y = co[i], ct[i]
        if x or y:
            sk += w if x == y else -w
    lo, lt = co[4], ct[4]
    if lo >= 2 and lt:
        sk -= 0.8 * abs(math.log((lt / lo) / med))
    return sk


def deteksi_geser(urut):
    """[(kunci, asli, terjemahan)] berurutan -> {kunci: alasan} untuk terjemahan yang bergeser ke baris sebelah.
    AI kadang menyusun ulang narasi yang dipecah per baris lalu isinya meluber ke kotak berikutnya: tiap kotak berisi
    terjemahan kotak sesudahnya, lalu satu kotak kembar di ujung (dialog acak, diulang, salah tokoh). Ditandai bila
    sedikitnya 3 baris berdekatan jauh lebih cocok dengan kalimat sebelah daripada kalimatnya sendiri, atau dua
    baris bersebelahan berterjemahan sama padahal aslinya berbeda."""
    out = {}
    p = [(k, o or "", t or "") for k, o, t in urut]
    n = len(p)
    for k in range(n - 1):
        a, b = p[k], p[k + 1]
        if a[2].strip() and a[2].strip() == b[2].strip() and a[1].strip() != b[1].strip() and len(a[2].strip()) >= 6:
            out[a[0]] = out[b[0]] = "dua baris berturutan berterjemahan sama padahal aslinya berbeda (bergeser)"
    if n < 4:
        return out
    # tiap kalimat dibandingkan dengan dirinya dan kedua sebelahnya, jadi cirinya dihitung sekali saja
    co, ct = [_ciri_baris(o, _ujung_asli) for _, o, _t in p], [_ciri_baris(t, _ujung_kalimat) for _, _o, t in p]
    rs = sorted(ct[k][4] / co[k][4] for k in range(n) if co[k][4] >= 2 and ct[k][4])
    if not rs:
        return out
    med = max(0.2, rs[len(rs) // 2])
    for arah in (1, -1):
        d = []
        for k in range(n):
            j = k + arah
            if not (0 <= j < n and p[k][2].strip()):
                d.append(-9)
                continue
            uj = co[j][0] != "?" and co[k][0] != "?"
            d.append(_cocok_ciri(co[j], ct[k], med, uj) - _cocok_ciri(co[k], ct[k], med, uj))
        kl = []
        for k in range(n):
            if d[k] >= 0.8:
                if kl and k - kl[-1][-1] <= 3:
                    kl[-1].append(k)
                else:
                    kl.append([k])
        for c in kl:
            if len(c) >= 3 and sum(d[x] for x in c) >= 4.5:
                rentang = range(c[0], min(n, c[-1] + 2)) if arah == 1 else range(max(0, c[0] - 1), c[-1] + 1)
                for x in rentang:
                    out.setdefault(p[x][0], "terjemahan tampak bergeser ke baris "
                                   + ("sesudahnya" if arah == 1 else "sebelumnya") + " (isi kotak tertukar)")
    # pergeseran tidak sembuh sendiri di tengah: celah pendek di antara dua bagian yang bergeser ikut ditandai
    pos = [k for k in range(n) if p[k][0] in out]
    for a, b in zip(pos, pos[1:]):
        if 1 < b - a <= 9:
            for x in range(a + 1, b):
                if p[x][2].strip():
                    out.setdefault(p[x][0], "terletak di antara baris yang bergeser (kemungkinan ikut bergeser)")
    return out


def _rapat(x):
    return re.sub(r"[\s\-‐'’.]", "", (x or "").lower())


def cek_selaras_batch(pasangan, istilah=(), kinds=None):
    """{id: (asli_bertopeng, terjemahan)} -> {id: alasan} untuk terjemahan yang tampak tidak cocok dengan kalimatnya:
    panjang jauh berbeda dibanding baris lain di batch yang sama (tertukar baris / dipotong / dikarang), kalimat tanya
    yang tanda tanyanya hilang, atau istilah wajib yang muncul di asli tidak dipakai. Murah, tanpa AI."""
    if not SET.get("cek_selaras", True):
        return {}
    out, rasio = {}, {}
    if SET.get("cek_geser", True):
        out.update(deteksi_geser([(i, *pasangan[i]) for i in sorted(pasangan)]))
    for i, (o, t) in pasangan.items():
        vo, vt = _RE_VIS.sub("", o), _RE_VIS.sub("", t or "")
        if len(vo) >= 6 and vt:
            rasio[i] = len(vt) / float(len(vo))
    if len(rasio) >= 5:
        urut = sorted(rasio.values())
        med = urut[len(urut) // 2]
        for i, r in rasio.items():
            if r < med / 3.5 or r > med * 3.5:
                out[i] = "panjang terjemahan jauh berbeda dari kalimat asli"
    for i, (o, t) in pasangan.items():
        if i in out or not t:
            continue
        if _RE_TANYA_AKHIR.search(o) and len(_RE_VIS.sub("", o)) >= 4 and "?" not in t and "？" not in t:
            out[i] = "kalimat tanya kehilangan tanda tanya"
            continue
        for a, tr in istilah or ():
            # termasuk istilah yang dikunci 'tetap seperti aslinya' (tr == a): dulu tidak diperiksa, jadi AI bebas
            # menerjemahkannya (Attack -> Serang) walau sudah dikunci
            if tr and len(a) >= 2 and istilah_dipaksa(a, tr, o, (kinds or {}).get(i)) and tr.lower() not in t.lower() \
                    and _rapat(tr) not in _rapat(t):          # "Minjun" = "Min-jun" (beda tanda hubung/spasi saja)
                out[i] = (f"istilah wajib {a} harus tetap {a} (tidak diterjemahkan)" if tr == a
                          else f"istilah wajib {a} = {tr} tidak dipakai")
                break
    return out


# calon nama diri di naskah (tempat, kelompok, benda khusus). Dulu hanya nama tokoh & nama database yang dikunci, jadi
# nama tempat/faksi ditulis berbeda-beda. Diambil rentang UTUH (港町リュート, 白銀の森), bukan potongannya, dan hasilnya
# hanya SARAN ejaan di prompt (bukan istilah wajib): satu jawaban AI yang salah tidak lagi mengunci seluruh game, dan
# baris yang memakai varian sah tidak diulang.
_SUFIKS_JP = (r"(?:騎士団|商会|王国|帝国|学園|学院|神社|ギルド|"
              r"[森町村城国団教山川島街寺族門派宗谷湖塔館亭都郷峠洞窟砦])")
_RE_RENTANG_JP = re.compile(r"[\u4e00-\u9fff\u30a0-\u30ff・]+(?:の[\u4e00-\u9fff\u30a0-\u30ff]{0,4}" + _SUFIKS_JP
                            + r"(?![\u4e00-\u9fff]))?")
_RE_SUF_JP = re.compile(_SUFIKS_JP + r"$")
_RE_KATA3 = re.compile(r"[\u30a1-\u30fa][\u30a0-\u30ffー]{2,}")
_SUF_ZH = "城山派门宗帮国镇村阁楼谷峰殿宫教府庄岛湖林寨堂"
_RE_RUN_HAN = re.compile(r"[\u4e00-\u9fff]{3,}")
_HURUF_FUNGSI_ZH = re.compile(r"[的了等那这你我他她它们吧吗呢啊呀是和与就也都要会去从到在把被给对说很还又再才]")
_AWAL_ZH = re.compile(r"^(?:去|从|在|到|往|向|回|离开|进入|来到|前往|回到|穿过|靠近|守住|经过|住在|来自|为了|和|与|的|是)+")


def _calon_zh(entries):
    """Mandarin tanpa spasi: n-gram 3-6 huruf Han yang memuat akhiran tempat/kelompok dan muncul di >=3 baris; yang
    terpanjang dipertahankan (港口城鲁特, bukan 港口城 atau 穿过港口城). -> Counter {calon: jumlah baris}"""
    hit = Counter()
    for e in entries:
        if e.get("kind") not in ("dialog", "pilihan") or not e.get("original"):
            continue
        g = set()
        for run in _RE_RUN_HAN.findall(e["original"]):
            for a in range(len(run)):
                for n in range(3, 7):
                    x = run[a:a + n]
                    if len(x) == n and any(c in _SUF_ZH for c in x[1:]):
                        g.add(x)
        hit.update(g)
    # nama diri hampir tidak pernah memuat kata fungsi (的/了/等/那/你...): n-gram yang memuatnya melewati batas kata
    # ("红叶村的传闻", "白银森林等你")
    calon = {x: n for x, n in hit.items() if n >= 3 and not _AWAL_ZH.match(x) and not _HURUF_FUNGSI_ZH.search(x)}
    # buang potongan dari calon lebih panjang yang hampir sama seringnya, dan perpanjangan yang jauh lebih jarang
    out = Counter()
    for x, n in calon.items():
        if any(x != y and x in y and m >= 0.8 * n for y, m in calon.items()):
            continue
        out[x] = n
    return out
_RE_CALON_KO = re.compile(r"[\uac00-\ud7af]{2,6}\s?(?:마을|왕국|제국|기사단|길드|학원|숲|성|산|탑|신전)")
# kata serapan/umum yang sering tertangkap sebagai calon (AI tiruan & model lemah kadang menguncinya)
_CALON_UMUM = frozenset("スタート ゴールド メニュー アイテム スキル セーブ ロード レベル モンスター パーティ パーティー "
                        "ダメージ ポイント ショップ ドア コーヒー テーブル ベッド ゲーム ボス クエスト ミッション チーム "
                        "メンバー ボタン ステータス".split())


def _calon_jp(o):
    out = set()
    for m in _RE_RENTANG_JP.finditer(o):
        c = m.group(0).strip("・")
        if len(c) < 2 or c in _CALON_UMUM:
            continue
        if _RE_KATA3.search(c) or (_RE_SUF_JP.search(c) and len(c) >= 2):
            out.add(c)
    return out


def file_istilah_saran(pr):
    return os.path.join(pr.kerja, "istilah_naskah.txt")


def baca_istilah_saran(pr):
    """istilah_naskah.txt ('asli = saran') -> [(asli, saran)], panjang dulu."""
    out = []
    try:
        with open(file_istilah_saran(pr), encoding="utf-8") as f:
            for b in f.read().splitlines():
                if "=" in b and not b.lstrip().startswith("#"):
                    a, t = (x.strip() for x in b.split("=", 1))
                    if a and t:
                        out.append((a, t))
    except OSError:
        pass
    return sorted(out, key=lambda x: -len(x[0]))


def istilah_dari_naskah(pr, entries, tokoh_ring=(), bahasa="Jepang", maks=60):
    """Nama tempat/kelompok/benda khusus yang muncul berulang di dialog dieja/diterjemahkan SEKALI lewat satu
    permintaan AI lalu disimpan sebagai saran ejaan (istilah_naskah.txt). Kata umum dijawab '-' dan dilewati.
    -> jumlah istilah baru."""
    b = str(bahasa)
    if "Jepang" in b:
        ambil = _calon_jp
    elif "Mandarin" in b:
        ambil = None
    elif "Korea" in b:
        ambil = lambda o: {m.group(0).strip() for m in _RE_CALON_KO.finditer(o)}
    else:
        return 0
    if os.path.exists(file_istilah_saran(pr)):
        return 0                       # sekali per proyek; hapus berkasnya untuk membuat ulang
    ada = {a for a, _ in baca_istilah(pr)} | {t[0] for t in (tokoh_ring or ())} \
        | {(e.get("pembicara") or "").strip() for e in entries}
    ada = {x for x in ada if x and len(x) >= 2}
    hit, contoh = Counter(), {}
    entries = [e for e in entries if not baris_bukan_sumber(e)]
    zh = _calon_zh(entries) if ambil is None else None
    for e in entries:
        if e.get("kind") not in ("dialog", "pilihan") or not e.get("original"):
            continue
        o = e["original"]
        for c in (ambil(o) if ambil else {c for c in zh if c in o}):
            if c not in ada and not any(c in x for x in ada):
                hit[c] += 1
                contoh.setdefault(c, re.sub(r"\s+", " ", o).strip()[:60])
    calon = [c for c, n in hit.most_common(maks * 2) if n >= 3]
    # potongan dari calon yang lebih panjang (騎士 di dalam 騎士団, リュート di dalam 港町リュート) dibuang
    calon = [c for c in calon if not any(c != d and c in d for d in calon)][:maks]
    if not calon:
        return 0
    tam = next((v for k, v in ATURAN_SUMBER.items() if k in b), None) if "Jepang" not in b else None
    if tujuan_en():
        perintah = ("For each term below (from a video game script), give ONE fixed English rendering used everywhere. "
                    "Proper names of places, groups, factions and special items: keep the name (romanize; translate only "
                    "the generic part such as village, kingdom, order, guild: 黒森村 -> Kuromori Village). "
                    "If it is just an ordinary word or loanword (コーヒー, ドア, 先生), answer '-'.")
    else:
        perintah = (f"Untuk setiap istilah dari naskah game berikut, beri SATU padanan tetap dalam {nama_tujuan()} yang "
                    "dipakai di semua baris. Nama diri tempat, kelompok, faksi, dan benda khusus: namanya dipertahankan "
                    "(huruf Latin), hanya bagian umumnya diterjemahkan (黒森村 -> Desa Kuromori, 白銀騎士団 -> Ordo Kesatria "
                    "Hakugin / Ordo Kesatria Perak bila namanya bermakna jelas). Bila hanya kata umum atau kata serapan "
                    "biasa (コーヒー, ドア, 先生), jawab '-'.")
    if tam:
        perintah += " " + tam[1 if tujuan_en() else 0].lstrip("- ")
    prompt = (perintah + f" Bahasa sumber: {bahasa}.\nBalas HANYA 'nomor|hasil', satu baris per istilah.\n\n"
              + "\n".join(f"{k}|{c}   (contoh: {contoh[c]})" for k, c in enumerate(calon)))
    try:
        teks, _label, st = panggil_ai(prompt, suhu=0.1, baris=len(calon))
    except Exception:
        return 0
    if st != "OK" or not teks:
        return 0
    baru, dipakai = {}, {t.lower() for _a, t in baca_istilah(pr)}
    for ln in teks.splitlines():
        m = re.match(r"^\s*(\d+)\s*\|\s*(.+?)\s*$", ln)
        if not m or int(m.group(1)) >= len(calon):
            continue
        t = m.group(2).strip().strip('"')
        if t in ("-", "–", "—") or not re.search(r"[A-Za-z]", t) or JP.search(t) or HANGUL.search(t) or len(t) > 40 \
                or baris_penolakan(t, calon[int(m.group(1))]):
            continue
        if t.lower() in dipakai:
            continue                   # ejaan bentrok dengan istilah/tokoh lain: lebih baik tanpa saran
        dipakai.add(t.lower())
        baru[calon[int(m.group(1))]] = t
    with open(file_istilah_saran(pr), "w", encoding="utf-8") as fh:
        fh.write("# SARAN EJAAN nama tempat/kelompok/benda dari naskah (dibuat otomatis sekali; bukan istilah wajib).\n"
                 "# Pindahkan baris ke istilah.txt bila ingin dikunci. Hapus berkas ini untuk membuat ulang.\n"
                 + "".join(f"{a} = {t}\n" for a, t in baru.items()))
    return len(baru)


_RE_NAMA_LATIN_OK = re.compile(r"^[A-Za-z\u00c0-\u024f][A-Za-z\u00c0-\u024f0-9 .'\-]{0,29}$")


def istilah_dari_pembicara(pr, entries, tokoh_ring=(), bahasa="Jepang"):
    """Nama pembicara visual novel (mis. 【アリス】 / [nm t="アリス"]) dieja Latin SEKALI lewat satu permintaan AI, lalu
    jadi istilah wajib. Tanpa ini tiap batch (yang jalan paralel) menebak ejaannya sendiri: Arisu / Alice / Arisu-chan.
    Nama yang sudah ada di istilah.txt atau di profil tokoh ringkasan tidak disentuh. -> jumlah nama baru."""
    hitung = Counter((e.get("pembicara") or "").strip() for e in entries
                     if e.get("kind") == "dialog" and (e.get("pembicara") or "").strip() and not baris_bukan_sumber(e))
    ada = {a for a, _ in baca_istilah(pr)} | {t[0] for t in (tokoh_ring or ())}
    latin = bahasa == "Inggris" and not tujuan_en()      # id pembicara Inggris (Naninovel: Queen, Guard, Priscilla)
    calon = [n for n, k in hitung.most_common(80)
             if n not in ada and HURUF.search(n) and len(n) <= 16
             and (not n.isascii() or (latin and re.fullmatch(r"[A-Z][A-Za-z_\- ]{1,15}", n)))]
    if not calon:
        return 0
    if tujuan_en():
        perintah = ("Write each character name below in Latin letters for an English translation. Japanese personal "
                    "names: Hepburn romaji without macrons (Yūki -> Yuki). Titles/roles used as a speaker name "
                    "(先生, 店員, 謎の声) are translated briefly. Keep honorific suffixes as -san/-chan/-kun.")
    else:
        perintah = (f"Tulis setiap nama pembicara di bawah dengan huruf Latin untuk terjemahan ke {nama_tujuan()}. "
                    "Nama orang Jepang: Romaji Hepburn tanpa makron (Yūki -> Yuki), jangan diartikan. Jabatan/sebutan yang "
                    "dipakai sebagai nama pembicara (先生, 店員, 謎の声) diterjemahkan singkat (Guru, Pelayan, Suara misterius). "
                    + SAPAAN_JP[bool(SET.get("pertahankan_sapaan", True))]
                    + (" Nama Inggris: nama orang tetap (Priscilla -> Priscilla); jabatan/sebutan diterjemahkan singkat "
                       "(Queen -> Ratu, Guard -> Penjaga, Prince -> Pangeran)." if latin else ""))
    tam = next((v for k, v in ATURAN_SUMBER.items() if k in str(bahasa)), None) if "Jepang" not in str(bahasa) else None
    if tam:
        perintah += " " + tam[1 if tujuan_en() else 0].lstrip("- ")
    perintah += (" Name + kinship/rank title (タケばあ, 王老板, 지훈 형): translate the title, keep the name "
                 "(Granny Take, Boss Wang, Big Bro Jihun), never fuse it into one word (Takeba)."
                 if tujuan_en() else
                 " Nama + sebutan kekerabatan/jabatan (タケばあ, 王老板, 지훈 형): sebutannya diterjemahkan, namanya tetap "
                 "(Nenek Take, Bos Wang, Bang Jihun); jangan dilebur jadi satu kata (Takeba).")
    prompt = (perintah + f" Bahasa sumber: {bahasa}.\nBalas HANYA 'nomor|hasil', satu baris per nama.\n\n"
              + "\n".join(f"{k}|{n}" for k, n in enumerate(calon)))
    try:
        teks, _label, st = panggil_ai(prompt, suhu=0.1, baris=len(calon))
    except Exception:
        return 0
    if st != "OK" or not teks:
        return 0
    baru = [(n, makna_sebutan(n)) for n in calon if makna_sebutan(n)]
    for b in teks.splitlines():
        m = re.match(r"^\s*(\d+)\s*\|\s*(.+?)\s*$", b)
        if not m or int(m.group(1)) >= len(calon) or makna_sebutan(calon[int(m.group(1))]):
            continue
        t = m.group(2).strip().strip('"')
        if not _RE_NAMA_LATIN_OK.match(t):              # masih huruf Jepang / berisi penjelasan: lewati
            continue
        baru.append((calon[int(m.group(1))], t))
    # ejaan yang bentrok dengan tokoh lain (di jawaban ini atau istilah yang sudah ada) tidak dikunci
    hit = Counter(t.lower() for _a, t in baru) + Counter(t.lower() for a, t in baca_istilah(pr) if a != t)
    baru = [(a, ejaan_jp(a, ejaan_ko(a, t), bahasa)) for a, t in baru]
    baru = [f"{a} = {t}" for a, t in baru if hit[t.lower()] <= 1 and ejaan_nama_wajar(a, t)]
    if not baru:
        return 0
    f = file_istilah(pr)
    with open(f, "a", encoding="utf-8") as fh:
        fh.write("\n# otomatis dari nama pembicara (ejaan dipakai sama di semua baris; boleh diedit/dihapus)\n"
                 + "\n".join(dict.fromkeys(baru)) + "\n")
    return len(baru)


def _tujuan_siap(pr):
    """Sebelum mesin mengisi teks pendek: bahasa tujuan cocok dengan terjemahan yang sudah ada (kalau tidak, menu 2
    menolak & memberi tahu) dan dicatat lebih dulu, agar baris yang baru diisi mesin tidak dianggap 'terjemahan lama'."""
    try:
        es = muat_entries(pr)["entries"]
    except Exception:
        return False
    f_tuj = os.path.join(pr.kerja, "bahasa_tujuan.txt")
    lama_tuj = _baca(f_tuj, encoding="utf-8").strip() if os.path.exists(f_tuj) else ""
    sudah = any((e.get("translation") or "").strip() for e in es)
    if lama_tuj and lama_tuj != bahasa_tujuan() and sudah:
        return False
    if deteksi_bahasa(es) == bahasa_tujuan():
        return False
    if not sudah or not lama_tuj:
        tulis_atomik(f_tuj, bahasa_tujuan().encode("utf-8"))
    return True


def terjemah(pr, paksa=None, alasan=None):
    """paksa=None: terjemahkan yang kosong (menu 2). paksa=set(id): terjemahkan ulang HANYA entri itu (pass kedua);
    bila gagal, terjemahan lama dipertahankan. alasan={id: [kode mutu]} dikirim sebagai petunjuk ke AI."""
    lama = {}
    if paksa is None and not getattr(pr, "_proxy", False):
        alur_tandai(pr, "terjemah", "jalan")
    TOLAK_AI_ASLI.clear()
    muat_tolak_model(pr)
    try:
        rapikan_terjemahan_lama(pr)        # game dari versi lama: kurung/kutip & penolakan dirapikan sekali, tanpa AI
    except Exception:
        catat_galat_diam()
    mode_m = SET.get("mode_mesin", "ai") if paksa is None and not getattr(pr, "_proxy", False) and ada_teks(pr) else "ai"
    # Hemat kuota tanpa Gemini Batch: menu/item pendek lewat mesin agar kuota AI tersisa untuk dialog. Dengan Batch
    # (biaya ±50%), menu ikut AI seperti alur biasa supaya mutunya tidak turun.
    # Seimbang: menu, nama item dan teks sistem pendek lewat Google/DeepL (istilah dilindungi), dialog tetap AI.
    pendek_mesin = (mode_m == "cadangan" or (mode_m == "campur" and not batch_hemat_aktif())) and _tujuan_siap(pr)
    if pendek_mesin:
        try:
            kembar_dengan_mesin(pr)       # Hemat kuota: menu/item pendek kembar lewat mesin sekali, lalu disalin
        except Exception as ex:
            print(f"[Mesin] kalimat kembar dilewati: {ex}")
    if pendek_mesin:
        try:
            isi_dengan_mesin(pr, kind_pendek=True)
        except Exception as ex:
            print(f"[Mesin] dilewati: {ex}")
    if paksa is None and not getattr(pr, "_proxy", False):
        try:
            tandai_tunggu_letak(pr)
        except Exception:
            catat_galat_diam()
    try:
        _terjemah(pr, paksa, alasan, lama)
    finally:
        simpan_pakai_harian(paksa=True)
        simpan_tolak_model(pr)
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
            masih = sum(1 for i in lama if i < len(es) and cek_mutu(es[i], ist, pola, pr.engine in MESIN_SJIS))
            ganti = sum(1 for i in lama if i < len(es) and es[i]["translation"] != lama[i])
            data = es = None
            print(f"Pass kedua: {ganti} dari {len(lama)} baris berubah; {len(lama) - masih} tidak lagi bermasalah, {masih} masih ditandai.")
    if TOLAK_AI_ASLI and not BERHENTI.is_set() and (SET.get("mesin_saat_tolak", True) or mode_m in ("cadangan", "campur")) \
            and _tujuan_siap(pr):
        try:                                  # ditolak SEMUA model AI (adegan sensitif): Google/DeepL, semua mode
            n_m = isi_dengan_mesin(pr, hanya_asli=set(TOLAK_AI_ASLI))
            if n_m:
                print(f"[Mesin] {n_m} kalimat yang ditolak semua model AI diisi {MESIN_NAMA.get(mesin_dipilih(), 'mesin')} (ditandai 'dari mesin'; "
                      "QC/Poles boleh memperhalusnya, hasil mesin tetap dipakai bila AI menolak lagi).")
        except Exception as ex:
            print(f"[Mesin] cadangan penolakan dilewati: {ex}")
    if mode_m in ("cadangan", "campur") and not BERHENTI.is_set():
        try:
            isi_dengan_mesin(pr)              # sisa yang gagal / kuota AI habis -> Google/DeepL (ditandai 'dari mesin')
        except Exception as ex:
            print(f"[Mesin] dilewati: {ex}")
    if not getattr(pr, "_proxy", False) and ada_teks(pr) and not BERHENTI.is_set():
        try:
            cocokkan_letak(pr, None if paksa is None else set(paksa))      # kalimat berkode banyak: letak warna & nama dicocokkan
        except Exception as ex:
            catat_galat_diam()
            print(f"[Letak kode] dilewati: {ex.__class__.__name__}")
    # proses 2 sesudah mesin mengisi sisa baris: hasil Google/DeepL ikut dicek, dan dialog tidak lagi kosong
    if paksa is None and not getattr(pr, "_proxy", False) and not BERHENTI.is_set():
        alur_tandai(pr, "terjemah", "ok")
        if str(SET.get("cek_kualitas", "otomatis")).lower() in ("mati", "false", "0", "off"):
            alur_tandai(pr, "cek", "lewat", "cek kualitas mati di mode ini")
    if paksa is None and not getattr(pr, "_proxy", False) and not BERHENTI.is_set() and perlu_cek_otomatis(pr):
        alur_tandai(pr, "cek", "jalan")
        try:
            r_cek = cek_kualitas(pr)  # proses 2: cek berbukti per bab, hanya baris yang salah diterjemahkan ulang
            if not BERHENTI.is_set():
                alur_hasil_cek(pr, r_cek)
        except KeyboardInterrupt:
            raise
        except Exception as ex:
            alur_tandai(pr, "cek", "gagal", f"{ex.__class__.__name__}")
            print(f"[Cek kualitas] dilewati: {ex.__class__.__name__}: {str(ex)[:120]}")
    if paksa is None and not getattr(pr, "_proxy", False):
        terjemah_tinjau(pr)            # entri tinjau.json yang sudah disetujui (boleh: true)
    if ada_teks(pr) and not getattr(pr, "_proxy", False):
        data = muat_teks(pr)
        n_kotak = jaga_kotak_nama(data["entries"])
        if n_kotak + rapikan_nama_game(pr, data["entries"]):
            simpan_teks(pr, data)
        if n_kotak:
            print(f"[Info] {n_kotak} baris yang kehilangan kotak nama (【Nama】) dipulihkan.")
    if paksa is None and KOLAM is not None:
        KOLAM.cadangan_cek = set()     # penyisihan pengecek hanya untuk proses ini; Poles & bantu editor boleh memakainya
        KOLAM.sisa_cek = {}


def _terjemah(pr, paksa, alasan, lama):
    global KOLAM
    lama_s = {}                    # sumber terjemahan lama (untuk riwayat per kalimat)
    if not ada_teks(pr):
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan menu 1 (Ekstrak) dulu.")
        return
    data = muat_teks(pr)
    entries = data["entries"]
    pola = pola_engine(pr)
    pola_l = pola_plus(pr, pola)          # + pola pelindung pengguna & alamat situs (ikut disembunyikan dari AI)
    if pr.engine in SINTAKS_DIJAGA and rapikan_kode_aset(entries, pr.engine, pola):
        simpan_teks(pr, data)             # lapis pertama: baris sintaks/kode tidak pernah dikirim ke AI
    nama_pem = nama_tokoh(pr, entries)
    try:
        catat_nama_kunci(pr, entries, baca_ringkasan(pr)[1])   # nama tokoh = kunci penuh otomatis
    except Exception:
        pass
    if bersihkan_gema(entries, pola, nama_pem) + rapikan_nama_game(pr, entries):
        simpan_teks(pr, data)
    kepala = KEPALA                       # nama di baris pertama dialog (baris_nama.py); dipegang sendiri selama proses ini
    bahasa = deteksi_bahasa(entries)
    bahasa_ef = "Jepang" if bahasa.startswith("campuran") else bahasa
    if paksa is None:
        simpan_cek_bahasa(pr, entries)        # bahasa sumber keliru: dialog akan terbuang oleh penyaringan
    if bahasa == bahasa_tujuan():
        print(f"Teks game ini sudah ber{nama_tujuan()}; tidak ada yang perlu diterjemahkan (kuota AI tidak dipakai).\n"
              "Pakai **Poles terjemahan** untuk merapikan salah ketik, kalimat janggal, dan istilah yang tidak konsisten. "
              "Ganti 'Bahasa tujuan'/'Bahasa sumber' di Pengaturan bila deteksi ini keliru.")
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
    if lepas_lain_keliru(entries, pola, bahasa_ef) + tandai_lain(entries, pola, bahasa_ef):
        simpan_teks(pr, data)     # tanda lama yang keliru dilepas + terjemahan salinan dikosongkan: diterjemahkan lagi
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
    for v in list(PEMAKAIAN.values()) + list(RUTE.values()):
        v.clear()
    if not os.environ.get("PENERJEMAH_TES"):
        KOLAM = Kolam()
        KOLAM.bangun()
    mode_a = SET.get("analisis_awal", "tanya")
    try:
        bersihkan_ringkasan_tolak(pr)
    except Exception:
        catat_galat_diam()
    if (paksa is None and mode_a != "mati" and not os.path.exists(file_ringkas(pr)) and not os.path.exists(pr.file_glos)):
        analisis_awal(pr, entries, bahasa, mode_a)
        if os.path.exists(file_ringkas(pr)) and not getattr(pr, "_proxy", False):
            seri = seri_otomatis(pr, entries)          # game baru dari seri yang sudah pernah diterjemahkan
            if seri:
                ringkas.append(f"{'Seri':<14}: profil {seri[1]['tokoh']} tokoh, gaya {seri[1]['pelajaran']} tokoh & "
                               f"{seri[1].get('istilah', 0)} istilah dibawa dari {seri[0]}")
    cerita_ring, tokoh_ring = baca_ringkasan(pr)
    pakai_ring = bool(cerita_ring or tokoh_ring) and cerita_ring.strip() != "CERITA: -"
    glos = "" if pakai_ring else buat_glosarium(pr, entries, bahasa)[:2500]
    konteks = {"t": cerita_ring[:900] if pakai_ring else glos, "tokoh": tokoh_ring if pakai_ring else []}
    if pakai_ring:
        ringkas.append(f"{'Ringkasan':<14}: {len(tokoh_ring)} tokoh (nama terkunci, gaya bicara per tokoh)")
    global ISTILAH
    ISTILAH = baca_istilah(pr)
    ist_saran = baca_istilah_saran(pr)
    if ISTILAH:
        ringkas.append(f"{'Istilah':<14}: {len(ISTILAH)} wajib (dikirim hanya bila muncul di batch)")
    pel = pelajaran_game(pr, entries, simpan=not getattr(pr, "_proxy", False)) if SET.get("pakai_pelajaran", True) \
        else {"tokoh": {}, "umum": []}
    n_pel = sum(1 for x in pel["tokoh"].values() if x.get("catatan") or x.get("contoh"))
    if n_pel or pel["umum"]:
        ringkas.append(f"{'Dari koreksimu':<14}: gaya {n_pel} tokoh, {len(pel['umum'])} pilihan kata umum (semua game)")
    kamus = Kamus(pr, pola, None if getattr(pr, "_proxy", False) else entries) if SET.get("pakai_kamus", True) else None
    if kamus:
        rk = kamus.ringkas().splitlines()
        ringkas.append(f"{'Kamus':<14}: {rk[0]}")
        ringkas.append(f"{'':<14}  {rk[1]}")
    opsi = {}             # id -> pilihan arti tersimpan (AI yang memilih sesuai konteks)
    diperbarui = 0

    # --- salin otomatis tanpa AI: tak ada huruf / kembar ---
    cache = {} if kamus else {kunci_kembar(e, entries, j): e["translation"].strip() for j, e in enumerate(entries)
                              if e["original"].strip() and e["translation"].strip() and e["translation"].strip() != e["original"].strip()}
    auto = 0
    dibiarkan = 0
    dari_kamus = 0
    biner = 0
    topeng = {}
    saring = SET["saring_bahasa"] and bahasa in BAHASA_SUMBER
    if SET["saring_bahasa"] and not saring:
        print("[Info] Penyaringan bahasa butuh bahasa sumber yang dipilih (Jepang/Inggris/Spanyol/Korea/Mandarin), bukan 'otomatis'. Dilewati.")
    peta_lain = peta_bahasa_lain(entries, pola, bahasa) if saring else set()      # satu aturan dengan editor, QC & Poles
    diulang = 0
    lain_lewat = 0
    lain_baru = 0
    ditahan = 0
    salin_ai_lewat = 0
    dikembalikan_lain = 0
    pengenal = 0
    kurung = 0
    for i, e in enumerate(entries):
        if not e["original"].strip():
            continue
        if e.get("tanda") == "kunci":                 # ditandai 'jangan diterjemahkan' di editor
            if e["translation"] != e["original"]:
                e["translation"] = e["original"]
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
        if (paksa is None and e["translation"].strip() and e["translation"] != e["original"]
                and e.get("sumber") != "manual" and not e.get("bukan_lain")
                and ((SET.get("saring_pengenal", True) and tampak_pengenal(lindungi(e["original"], pola_l)[0]))
                     or i in peta_lain)):
            # terjemahan lama (sebelum penyaringan ini) dari baris yang bukan bahasa sumber: kembali ke asli
            e["translation"] = e["original"]
            _lepas_meta(e)
            if e.get("kind") in KIND_ULANG:
                e["lain"] = True
            dikembalikan_lain += 1
            continue
        if istilah_tetap_utuh(e["original"], ISTILAH):   # seluruh baris dikunci 'tetap seperti aslinya' di Istilah wajib
            if e["translation"] != e["original"]:
                e["translation"] = e["original"]
                e["sumber"] = "istilah"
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
            topeng[i] = topeng_ai(e["original"], pola_l)
            continue
        if e["translation"].strip() and e["translation"] != e["original"]:
            b = jaga_kurung_jp(e["original"], e["translation"])
            if b != e["translation"]:
                e["translation"] = b                  # 「」 yang hilang/diganti AI dipulihkan tanpa memanggil AI
                kurung += 1
        if e.get("lain") and e["translation"].strip():
            lain_lewat += 1
            continue
        if e["translation"].strip():
            # masih sama dengan asli padahal kalimat -> kemungkinan gagal/ditinggal; coba terjemahkan lagi
            sama_asli = e["translation"].strip() == e["original"].strip() and perlu_ulang(e, pola)
            if sama_asli and paksa is None and e.get("salin_ai", 0) >= 2:
                salin_ai_lewat += 1        # AI sudah 2x menyalinnya apa adanya: jangan habiskan kuota tiap Terjemahkan
                continue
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
        m, daftar = lindungi_tl(e["original"], pola_l)
        topeng[i] = topeng_ai(e["original"], pola_l, (m, daftar))
        if not HURUF.search(re.sub(r"\{\d+\}", "", m)):
            e["translation"] = e["original"]
            auto += 1
        elif SET.get("saring_pengenal", True) and not e.get("bukan_lain") and tampak_pengenal(m):
            e["translation"] = e["original"]          # nama variabel / path / kunci: tidak pernah diterjemahkan
            pengenal += 1
        elif i in peta_lain:
            e["translation"] = e["original"]
            if e.get("kind") in KIND_ULANG:
                e["lain"] = True
                lain_baru += 1
            dibiarkan += 1
        elif kamus and (kp := kamus.cari(e)):
            if kp[0] == "langsung":
                e["translation"], e["sumber"] = betulkan_letak(e["original"], kp[1], pola)[0] or kp[1], kp[2]
                if kp[3]:
                    e["disesuaikan"] = True
                dari_kamus += 1
            else:
                opsi[i] = kp[1]
        elif kunci_kembar(e, entries, i) in cache:
            e["translation"] = cache[kunci_kembar(e, entries, i)]
            auto += 1
    if diperbarui:
        ringkas.append(f"{'Suntinganmu':<14}: {diperbarui} baris kembar ikut diperbarui (versi lama digantikan suntingan Netral)")
    if opsi:
        ringkas.append(f"{'Arti ganda':<14}: {len(opsi)} baris punya beberapa arti tersimpan; AI memilih sesuai konteks")
    n_ui = terapkan_batas_ui(entries)
    if n_ui:
        ringkas.append(f"{'UI kepanjangan':<14}: {n_ui} teks menu/nama dari kamus terlalu lebar -> dikembalikan ke asli")
    if auto or dibiarkan or dari_kamus or biner or diperbarui or n_ui or dikembalikan_lain or pengenal or kurung:
        simpan_teks(pr, data)
        ringkas.append(f"{'Tanpa AI':<14}: {auto} otomatis (kode/angka/kembar), {dari_kamus} dari kamus")
        if biner:
            ringkas.append(f"{'Dilewati':<14}: {biner} data biner (bukan teks)")
        if dibiarkan:
            ringkas.append(f"{'Dibiarkan':<14}: {dibiarkan} bukan berbahasa {bahasa}")
        if kurung:
            ringkas.append(f"{'Kurung 「」':<14}: {kurung} tanda kurung/kutip yang hilang atau diganti AI dipulihkan")
        if pengenal:
            ringkas.append(f"{'Kode/variabel':<14}: {pengenal} nama variabel/path/kunci dibiarkan asli "
                           "(buka tanda 'bukan bahasa lain' di editor bila ternyata kalimat)")
        if dikembalikan_lain:
            ringkas.append(f"{'Dikembalikan':<14}: {dikembalikan_lain} terjemahan lama baris bukan bahasa {bahasa} / kode "
                           "kembali ke teks asli (suntingan manual tetap)")

    if ditahan:
        ringkas.append(f"{'Ditahan':<14}: {ditahan} nama dipakai script/plugin -> {REL_DIRUJUK} (setujui dulu)")
    if lain_lewat or lain_baru:
        ringkas.append(f"{'Bahasa lain':<14}: {lain_lewat + lain_baru} baris bukan bahasa {bahasa_ef}, dibiarkan & tidak diulang")
    if salin_ai_lewat:
        ringkas.append(f"{'Disalin AI':<14}: {salin_ai_lewat} baris sudah 2x disalin AI apa adanya (kemungkinan kode/nama), "
                       "tidak dikirim lagi; isi sendiri di editor bila memang kalimat")
    if diulang and paksa is not None:
        ringkas.append(f"{'Pass kedua':<14}: {diulang} baris bermasalah diterjemahkan ulang (yang lain tidak disentuh)")
    elif diulang:
        ringkas.append(f"{'Diulang':<14}: {diulang} baris masih sama dengan asli / masih berhuruf Jepang, diterjemahkan lagi")
    kelompok = {}
    lanjut = peta_lanjut(entries, pr.engine)
    if lanjut:
        ringkas.append(f"{'Bersambung':<14}: {len(lanjut)} baris melanjutkan kalimat baris sebelumnya; "
                       "AI menerjemahkannya sebagai satu kalimat, Inject tetap per baris")

    def kk(i):
        """Kunci kelompok kembar; baris dengan beberapa arti tersimpan dikerjakan sendiri-sendiri (konteks beda).
        Potongan kalimat bersambung juga sendiri-sendiri: potongan yang sama bisa beda terjemahan di kalimat lain."""
        if i in opsi or i in lanjut or i in lanjut.dilanjut:
            return (kunci_kembar(entries[i], entries, i), i)
        return kunci_kembar(entries[i], entries, i)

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
        "- Input 'ID|teks'. Balas HANYA 'ID|terjemahan', satu baris per ID: tanpa penjelasan, markdown, teks asli, atau tanda panah.\n"
        "- <BR> = ganti baris di dalam satu ID (posisinya boleh disesuaikan, tetap di ID itu); jangan pakai <br>, \\n atau tag HTML lain.\n"
        "- {1} {2} dst = kode game: salin PERSIS dengan jumlah sama (urutan boleh menyesuaikan tata bahasa); teks di sekitarnya tetap diterjemahkan.\n"
        "- <1>kata</1> = kata berwarna/tebal: bungkus terjemahan kata yang SAMA. 'the <1>key</1> is {2}' -> '<1>kunci</1> itu {2}'.\n"
        "- Terjemahkan per kalimat utuh sesuai konteks; bahasa Indonesia natural, luwes, sesuai watak tokoh.\n"
        "- Alihkan makna & nuansa, bukan kata per kata: susunan kalimat Indonesia yang wajar (hindari pasif berlebihan dan "
        "'adalah'/'dari'/'yang' bertumpuk). Partikel akhir (よ/ね/な/ぞ/わ, dsb.) cukup jadi nuansa (kok, sih, ya, dong, lho, deh) secukupnya.\n"
        "- Kata ganti konsisten sesuai tokoh & hubungannya: aku-kamu (akrab/sebaya), saya-Anda (sopan: orang asing, pelanggan, atasan); "
        "gue-lo hanya untuk tokoh yang memang gaul/kasar. Sapaan keluarga/jabatan tanpa nama: Kakak, Ayah, Ibu, Tuan, Nona, dll.\n"
        "- Pertahankan nada, emosi, dan tingkat sopan/kasar aslinya: jangan disensor, diperhalus, diringkas, atau ditambah. "
        "Gagap & suara (a-aku, ugh, hmph) serta tanda … ! ? ikut dipertahankan.\n"
        + ATURAN_FIKSI_ID +
        "- Menu, sistem, nama item/skill: singkat, lazim, konsisten (Mulai, Lanjutkan, Simpan, Muat, Pengaturan, Keluar); "
        "HP/MP/EXP/ATK dibiarkan.\n"
        "@@ATURAN_NAMA@@\n"
        "- Seluruh hasil harus bahasa Indonesia; jangan menyisakan hiragana/katakana/kanji. Rintihan/onomatope ditulis huruf Latin (ah, ngh, haa), tanpa huruf kecil っ/ッ.\n"
        "- Terjemahkan tiap ID dari teksnya sendiri: jangan menukar isi antar ID dan jangan menambah hal yang tidak ada di asli.\n"
        "- Isi tiap ID tidak boleh meluber ke ID lain: ID yang teks aslinya selesai (。！？……) diakhiri kalimatnya sendiri, "
        "dan potongan kalimat hanya boleh dibagi di antara ID BARIS BERSAMBUNG-nya. Jangan menggeser terjemahan ke ID "
        "sesudahnya lalu mengulang satu kalimat di ujung.\n"
        "- Semua bagian di atas 'TERJEMAHKAN:' (konteks, pembicara, istilah, dsb.) hanya bacaan: jangan diterjemahkan dan jangan ditulis di balasan."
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
        if ids is not None and len(ids) <= 3 and len(isi) > 600:
            # dipangkas per baris utuh; baris HUBUNGAN (siapa memanggil siapa) selalu ikut agar kata ganti tidak berubah
            ln = isi.split("\n")
            hub, di_hub = [], False
            for x in ln:
                if re.match(r"\s*(HUBUNGAN|RELATIONS)\b", x, re.I):
                    di_hub = True
                elif re.match(r"\s*[A-Z]{4,}[A-Z ]*:", x):
                    di_hub = False
                if di_hub and x.strip():
                    hub.append(x)
            hub = hub[:6]
            pot, n = [], 0
            for x in ln:
                if x in hub:
                    continue
                if n + len(x) > 450:
                    break
                pot.append(x)
                n += len(x) + 1
            isi = "\n".join(pot + hub) + "\n(dipersingkat)"
        # Aturan (sama untuk semua batch & semua game) di depan, konteks cerita di belakang: awal prompt yang sama
        # persis dipakai ulang oleh cache otomatis Gemini (token masukan lebih murah/hemat kuota).
        umum = ""
        if pel["umum"]:
            umum = ("\n\nPILIHAN KATA DARI KOREKSI PENGGUNA (di game-game sebelumnya; ikuti kecuali konteks jelas lain):\n"
                    + "\n".join("- " + x for x in pel["umum"]))
        return (sistem.replace("@@ATURAN_NAMA@@", aturan_nama_kini(bahasa)).replace("@@KONTEKS@@\n\n", "", 1)
                + f"\n\n{judul}\n{isi}" + umum)

    def br_asli(ids):
        return {i: topeng_dari(i)[0].count("\n") for i in ids}

    def topeng_dari(i):
        if i not in topeng:
            topeng[i] = topeng_ai(entries[i]["original"], pola_l)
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

    def baris_istilah_prompt(a, tr, ids):
        if tr != a:
            bebas = istilah_label(a, tr) and any(entries[i].get("kind") in KIND_KALIMAT and istilah_cocok(a, entries[i]["original"])
                                                 and not istilah_dipaksa(a, tr, entries[i]["original"], entries[i].get("kind")) for i in ids)
            return f"{a} = {tr}" + (" (di menu/nama item wajib; di dialog boleh disesuaikan konteks)" if bebas else "")
        if any(istilah_dipaksa(a, tr, entries[i]["original"], entries[i].get("kind")) for i in ids) \
                and not any(entries[i].get("kind") in KIND_KALIMAT and istilah_cocok(a, entries[i]["original"])
                            and not istilah_dipaksa(a, tr, entries[i]["original"], entries[i].get("kind")) for i in ids):
            return f"{a} = {a} (TETAP)"
        pd = padanan_istilah(a)
        return f"{a} (LABEL" + (f"; di kalimat pilih yang cocok: {' / '.join(pd)}" if pd else "") + ")"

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
        rantai = rantai_lanjut(ids, lanjut)
        awal_sambung = awal in lanjut and lanjut.dari(awal) not in set_ids
        lj = lanjut.lanjutan(akhir)
        akhir_sambung = lj is not None and lj not in set_ids
        if rantai or awal_sambung or akhir_sambung:
            t += ("BARIS BERSAMBUNG (game memecah satu kalimat ke beberapa baris; baris tetap terpisah di game):\n" +
                  "".join(f"- ID {' + '.join(map(str, r))} adalah SATU kalimat\n" for r in rantai) +
                  (f"- ID {awal} melanjutkan baris terakhir KONTEKS SEBELUMNYA\n" if awal_sambung else "") +
                  (f"- kalimat ID {akhir} masih berlanjut di KONTEKS SESUDAHNYA\n" if akhir_sambung else "") +
                  "Terjemahkan sebagai satu kalimat utuh yang mengalir, lalu bagi hasilnya ke ID yang sama dengan urutan "
                  "yang sama: tiap ID berisi potongan lanjutannya (jangan kosong, jangan digabung ke satu ID, jangan diberi "
                  "titik atau huruf besar di tengah kalimat).\n\n")
        if ctx:
            t += ("KONTEKS SEBELUMNYA (jangan diterjemahkan; 'asli => terjemahan' = yang sudah dipakai, ikuti gaya & kata gantinya):\n"
                  + "\n".join(ctx) + "\n\n")
        if sesudah:
            t += "KONTEKS SESUDAHNYA (jangan diterjemahkan, hanya bacaan):\n" + "\n".join(sesudah) + "\n\n"
        pem = [(i, entries[i]["pembicara"]) for i in ids if entries[i].get("pembicara")]
        if pem:
            t += ("PEMBICARA (hanya info, jangan ditulis di balasan; sesuaikan gaya bicara):\n"
                  + ", ".join(f"{i}={p}" + keterangan_lawan(entries, i) for i, p in pem) + "\n\n")
            kg = gaya_ganti.baris_prompt(ids)
            if kg:
                t += ("KATA GANTI YANG SUDAH DIPAKAI (pembicara -> lawan bicara: aku/kamu; pakai yang sama kecuali hubungan "
                      "jelas berubah):\n" + "\n".join(kg) + "\n\n")
        t += blok_idiom(" ".join(entries[i]["original"] + " " + (entries[i].get("pembicara") or "") for i in ids),
                        [a for a, _t in ISTILAH] + [a for a, _t in ist_saran]
                        + [entries[i].get("pembicara") or "" for i in ids])
        if "Jepang" in str(bahasa) and not tujuan_en():
            ono = onomatope_relevan(" ".join(entries[i]["original"] for i in ids), kamus_ono)
            if ono:
                t += ("ONOMATOPE (padanan Indonesia yang lazim; sesuaikan konteks, jangan ditulis Romaji):\n"
                      + "\n".join(f"{a} = {b}" for a, b in ono) + "\n\n")
        ist = istilah_relevan(" ".join(entries[i]["original"] + " " + (entries[i].get("pembicara") or "") for i in ids),
                              ISTILAH)
        if ist:
            t += ("ISTILAH WAJIB (pakai persis terjemahan ini; yang bertanda 'TETAP' ditulis persis seperti aslinya, "
                  "jangan diterjemahkan; yang bertanda 'LABEL' adalah nama menu/perintah: tetap asli hanya di teks "
                  "menu/sistem atau bila disebut sebagai menu, mis. [Escape]; di dialog terjemahkan sesuai konteks):\n"
                  + "\n".join(baris_istilah_prompt(a, tr, ids) for a, tr in ist) + "\n\n")
        sar = [(a, tr) for a, tr in istilah_relevan(" ".join(entries[i]["original"] for i in ids), ist_saran, 15)
               if a not in {x for x, _ in ist}]
        if sar:
            t += ("EJAAN NAMA TEMPAT/KELOMPOK (saran agar sama di semua baris; pakai kecuali jelas salah konteks):\n"
                  + "\n".join(f"{a} = {tr}" for a, tr in sar) + "\n\n")
        if konteks["tokoh"]:
            tk = tokoh_relevan(" ".join(entries[i]["original"] for i in ids), konteks["tokoh"],
                               [entries[i].get("pembicara") for i in ids])
            if tk:
                t += ("TOKOH DI BATCH INI (asli -> penulisan | gender | gaya bicara; patuhi, tapi jangan salin nama tokoh "
                      "atau tanda '|' ke depan terjemahan):\n") + "\n".join(tk) + "\n\n"
        if pem and pel["tokoh"]:
            gk = pelajaran_baris_prompt(pel, [p for _, p in pem])
            if gk:
                t += ("GAYA DARI KOREKSI PENGGUNA (koreksi & terjemahan yang sudah diperiksa untuk tokoh ini; "
                      "lebih kuat dari tebakan gaya bicara):\n" + "\n".join(gk) + "\n\n")
        halus = [i for i in ids if alasan and alasan.get(i) == ["halus"]]
        if halus:
            t += ("PERHALUS: baris ini sudah pernah diterjemahkan. Terjemahkan ulang dengan lebih natural, tepat konteks, dan konsisten; "
                  "perbaiki yang salah arti. Terjemahan lama (acuan, boleh diubah):\n" +
                  "\n".join(f"{i}: " + re.sub(r"\s+", " ", lama[i]).strip()[:160] for i in halus if lama.get(i)) + "\n\n")
        if alasan and any(i in alasan and i not in halus for i in ids):
            t += ("TERJEMAHAN SEBELUMNYA BERMASALAH, perbaiki (ID: masalah):\n" +
                  "\n".join(f"{i}: " + "; ".join(HINT_MUTU.get(k.split(":")[0], k) for k in alasan[i])
                            for i in ids if i in alasan and i not in halus) + "\n\n")
        kpl = [i for i in ids if entries[i].get("kind") == "dialog" and kepala_dialog(entries[i]["original"], kepala)]
        if kpl:
            t += ("NAMA DI BARIS PERTAMA (ID " + ", ".join(map(str, kpl)) + "): bagian sebelum <BR> pertama adalah nama yang "
                  "tampil di game. WAJIB ditulis lagi sebagai baris pertama, lalu <BR>, lalu kalimatnya.\n\n")
        tempel = [i for i in ids if pesan_tempur_mv(entries[i]) == "tempel"]
        pola_t = [i for i in ids if pesan_tempur_mv(entries[i]) == "pola"]
        if tempel:
            t += ("PESAN PERTEMPURAN (ID " + ", ".join(map(str, tempel)) + "): game menempelkan teks ini LANGSUNG di "
                  "belakang nama tokoh/musuh (Ria + pesan). Tulis sebagai lanjutan kalimat: kata kerja/keterangan "
                  "berhuruf kecil, sesuai subjek di depannya. Contoh: 'Attack!' / 'の攻撃！' -> 'menyerang!', 'Defeated!' "
                  "/ 'は倒れた！' -> 'dikalahkan!', 'Poisoned!' -> 'terkena racun!'. Jangan tulis perintah ('Serang!') "
                  "atau nama.\n\n")
        if pola_t:
            t += ("PESAN SISTEM/PERTEMPURAN (ID " + ", ".join(map(str, pola_t)) + "): %1 = nama tokoh/musuh, %2/%3 = angka "
                  "atau istilah (HP, MP). Terjemahkan jadi kalimat utuh yang wajar dan salin %1 %2 %3 persis, mis. "
                  "'%1 takes %2 damage!' -> '%1 menerima %2 kerusakan!', '%1の反撃！' -> '%1 melakukan serangan balik!'.\n\n")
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
            t += (f"PERHATIAN: terjemahkan SEMUA baris ke {nama_tujuan()}. Jangan menyalin teks asli apa adanya. "
                  "Baris yang aslinya sudah berbahasa Inggris (walau memakai kurung 「」 atau tanda ー) juga wajib "
                  "diterjemahkan.\n\n")
        sel = [i for i in ids if i in gagal_selaras]
        if sel:
            t += ("PERHATIAN: terjemahan sebelumnya untuk ID " + ", ".join(map(str, sel)) + " tidak cocok dengan "
                  "kalimat aslinya (" + "; ".join(sorted({alasan_selaras[i] for i in sel if i in alasan_selaras})) +
                  "). Terjemahkan tiap ID dari teks ID itu sendiri; jangan tertukar dengan baris lain, jangan "
                  "ditambah atau dikurangi.\n\n")
        if any(i in gagal_token for i in ids):
            t += "PERHATIAN: token seperti {1} {2} adalah kode game. Salin persis, jumlah dan urutannya sama, jangan diubah, dihapus atau ditambah.\n\n"
        sl = [i for i in ids if i in letak_lalu]
        if sl:
            t += ("PERHATIAN: letak tanda di ID " + ", ".join(map(str, sl)) + " tadi salah. <1>kata</1> harus membungkus terjemahan dari kata "
                  "yang sama (bukan kata lain, bukan seluruh kalimat), dan {1} (nama/angka) ditaruh di tempat artinya; jangan ditumpuk di akhir.\n\n")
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
            maks_mir = int(SET.get("maks_kalimat_mirip", 5) or 0)
            tl_salah = {re.sub(r"\s+", " ", str(v)).strip() for v in (lama or {}).values() if str(v).strip()} if alasan else set()
            for i in ids:
                if i in opsi or len(mir) >= maks_mir:
                    continue
                if i not in mirip_cache:
                    mirip_cache[i] = kamus.mirip(entries[i])
                pem_i = (entries[i].get("pembicara") or "").strip()
                for r, (_, asli_m, tl_m, asal, pems) in mirip_cache[i]:
                    if alasan and re.sub(r"\s+", " ", str(tl_m)).strip() in tl_salah:
                        continue                 # versi yang justru sedang diperbaiki (ditandai salah oleh cek kualitas)
                    if asal == "game lain" and not SET.get("mirip_game_lain", False):
                        continue                 # arti/nama dari game lain sering terbawa salah: bawaan hanya game ini
                    if asal == "game lain":
                        siapa = ", tokoh game lain" if pem_i else ""
                    elif pem_i and pem_i in pems:
                        siapa = ", pembicara sama"
                    elif pems:
                        siapa = ", diucapkan " + ", ".join(sorted(pems)[:2])
                    else:
                        siapa = ""
                    mir.append(f"{i}: {re.sub(chr(10), ' ', pola.sub('', asli_m))[:80]} => {re.sub(chr(10), ' ', pola.sub('', tl_m))[:100]}"
                               f"  [{int(r * 100)}% mirip, {asal}{siapa}]")
            if mir:
                t += ("KALIMAT MIRIP YANG PERNAH DITERJEMAHKAN (hanya referensi untuk arti; sesuaikan dengan kalimat sekarang, "
                      "perhatikan kata yang berbeda. Bila diucapkan tokoh lain, ikuti gaya bicara PEMBICARA SEKARANG, "
                      "bukan gaya referensinya):\n" + "\n".join(mir[:maks_mir]) + "\n\n")
        bu = [f"{i}=maks {entries[i]['batas_ui']}" for i in ids if entries[i].get("batas_ui")]
        if bu:
            t += ("BATAS PANJANG (teks menu/nama di kotak sempit; huruf Latin = 1, pakai kata pendek yang tetap jelas; "
                  "terjemahan yang lebih panjang tidak dipakai):\n" + ", ".join(bu) + "\n\n")
        return t + "TERJEMAHKAN:\n" + "\n".join(f"{i}|{ke_tanda(*topeng_dari(i)).replace(chr(10), '<BR>')}" for i in ids)

    gagal_jp = set()
    mirip_cache = {}
    gaya_ganti = GayaGanti(entries)
    kamus_ono = muat_onomatope()

    gagal_ing = set()        # baris yang terjemahannya masih memuat huruf Jepang
    kandidat_jp = {}        # hasil AI terakhir untuk baris itu (dipakai bila tetap gagal)
    kandidat_model = {}     # model yang memberi kandidat itu
    gagal_sama = set()      # baris yang dibalas AI persis sama dengan teks asli (dicoba ulang)
    gagal_token = set()     # baris yang kode/token-nya rusak di balasan AI (dicoba ulang, lalu per baris)
    gagal_letak = set()     # kodenya lengkap tetapi letaknya janggal (letak_kode.py): ditanya sekali-dua kali lagi
    letak_lalu = {}         # {baris: (teks terbaik sejauh ini, nilai janggal, percobaan ke-, model)}
    kandidat_kode = {}      # balasan terakhir yang kodenya kurang/lebih
    _arti = []

    def arti_warna(s):      # kata berwarna -> terjemahannya di baris lain game ini; disusun hanya bila diperlukan
        if not _arti:
            _arti.append(arti_sorotan(entries, pola))
        return _arti[0](s)

    gagal_selaras = set()   # terjemahan tidak cocok dengan kalimatnya (panjang jauh beda, tanya hilang, istilah wajib hilang)
    alasan_selaras = {}
    kandidat_sel = {}       # hasil AI terakhir baris itu (dipakai setelah semua percobaan, ditandai untuk dicek)

    simpan_t = [time.time()]
    berubah = set()         # indeks entri yang berubah sejak simpan berkala terakhir

    def simpan_ringan(ks=()):
        """Di dalam kunci_data: hasil batch langsung dicatat ke jurnal; file bagian disimpan berkala (tanpa fsync) dan
        hanya bagian yang berubah yang disusun ulang. Yang terakhir tetap disimpan penuh."""
        ks = list(ks)
        if ks:
            berubah.update(ks)
            jurnal_tambah(pr, [entries[k] for k in ks])
        if time.time() - simpan_t[0] >= float(SET.get("simpan_tiap", 15)):
            for k in berubah:
                entries[k]["id"] = entries[k].get("id") or f"{entries[k].get('file')}|{entries[k].get('path')}"
            simpan_teks(pr, data, rapat=True, ringan=True, ubah={entries[k]["id"] for k in berubah})
            berubah.clear()
            simpan_t[0] = time.time()

    def simpan_hasil(ids, hasil, pil=None, label=None):
        """Simpan balasan yang kodenya utuh. label = kombinasi AI yang menjawab ("Gemini 1:gemini-2.5-flash"): nama
        modelnya dicatat per baris (kolom "model") untuk statistik seberapa sering hasil tiap model kamu koreksi.
        -> himpunan id yang diterima (sisanya dicoba ulang)."""
        pil = pil or {}
        model = nama_model(label) if label else ""
        diterima, diubah = set(), []
        for i, tl in list(hasil.items()):      # baris nama yang dibuang AI dan huruf liar di ujung: dibetulkan di sini, bukan diulang
            teks, daftar = topeng_dari(i)
            tl = dari_tanda(tl, daftar)
            tl = buang_ekor_liar(teks, rapikan_br(teks, tl))
            nm = kepala_dialog(entries[i]["original"], kepala) if entries[i].get("kind") == "dialog" else ""
            hasil[i] = pulihkan_kepala(teks, tl, nm, kepala) if nm else tl
        selaras = cek_selaras_batch({i: (topeng_dari(i)[0], tl) for i, tl in hasil.items()}, ISTILAH,
                                    {i: entries[i].get("kind") for i in hasil})
        # penolakan yang polanya belum dikenal tetap tertangkap lewat bentuknya:
        #  - "terjemahan" sama persis untuk beberapa kalimat asli yang tidak mirip (AI mengulang komentar penolakan)
        #  - tujuan Indonesia/Inggris tapi hasilnya huruf non-Latin yang bukan salinan aslinya (penolakan berbahasa sumber)
        kembar = kembar_tak_mirip({i: (entries[i]["original"], tl) for i, tl in hasil.items()})
        # kembar 3+ atau kembar yang juga berciri komentar: ditolak; kembar 2 biasa: adegannya saja ditandai (batch kecil)
        tolak_bentuk = {i for i in kembar if kembar[i] >= 3 or baris_penolakan(hasil[i], entries[i]["original"])
                        or (skor_penolakan(hasil[i], entries[i]["original"]) >= 4 and not hasil[i].rstrip().endswith("?"))}
        for i in kembar:
            adegan_sens.add(adegan(i))
        tolak_bentuk |= {i for i, tl in hasil.items() if bukan_aksara_tujuan(tl, entries[i]["original"])}
        if tolak_bentuk:
            tandai_tolak(tolak_bentuk)
            hasil = {i: tl for i, tl in hasil.items() if i not in tolak_bentuk}
        # kalimat Spanyol di tujuan Indonesia/Inggris: salah bahasa (ulang dengan penegasan), BUKAN penolakan - tidak
        # menandai adegan sensitif/membelah batch (dulu nama pinyin "Su Wan" bisa disangka Spanyol)
        asing = {i for i, tl in hasil.items() if bahasa_asing_latin(tl, entries[i]["original"])}
        if asing:
            with kunci_data:
                gagal_ing.update(asing)
            hasil = {i: tl for i, tl in hasil.items() if i not in asing}
        with kunci_data:
            for i, tl in hasil.items():
                teks, daftar = topeng_dari(i)
                bersih = bersihkan_sisa_jp(teks, perbaiki_token(buang_pipa(teks, buang_gema(teks, rapikan_br(teks, tl)),
                                                                           entries[i].get("pembicara") or "",
                                                                           nama=nama_pem)))
                jadi, ok = pulihkan(bersih, daftar)
                if not ok:
                    gagal_token.add(i)
                    kandidat_kode[i] = (bersih, model)
                    continue
                lain = False
                if jadi.strip() == entries[i]["original"].strip() and entries[i].get("kind") in KIND_ULANG \
                        and (i in peta_lain if saring else adalah_bahasa_lain(teks, bahasa_ef)):
                    lain = True            # bukan bahasa sumber: wajar kalau sama dengan asli, tidak perlu diulang
                elif jadi.strip() == entries[i]["original"].strip() and perlu_ulang(entries[i], pola):
                    gagal_sama.add(i)      # AI hanya menyalin teks asli: anggap belum diterjemahkan
                    continue
                if not lain and salah_bahasa(jadi) and not salah_bahasa(entries[i]["original"]):
                    gagal_ing.add(i)       # AI membalas bukan dalam bahasa tujuan: coba lagi dengan penegasan
                    continue
                if i in selaras and not lain:
                    gagal_selaras.add(i)   # kemungkinan tertukar/dikarang: ulang; di percobaan terakhir dipakai + ditandai
                    alasan_selaras[i] = selaras[i]
                    kandidat_sel[i] = (jadi, model)
                    continue
                if sisa_jp(entries[i]["original"], jadi, pola):
                    gagal_jp.add(i)        # masih ada kana/kanji: coba lagi; di percobaan terakhir hasil AI dipakai apa adanya
                    kandidat_jp[i] = jadi
                    if model:
                        kandidat_model[i] = model
                    continue
                if daftar and not lain:            # semua kodenya ada: letaknya juga harus wajar (dibetulkan sendiri bila bisa)
                    jadi, nilai, lagi = terima_letak(entries[i]["original"], jadi, pola, letak_lalu.get(i), arti_warna)
                    if lagi:
                        letak_lalu[i] = (jadi, nilai, letak_lalu[i][2] + 1 if i in letak_lalu else 1, model)
                        gagal_letak.add(i)
                        pakai_teks(i, jadi, model)     # tersimpan dulu: kuota habis di tengah jalan pun hasilnya tidak hilang
                        diubah.extend(kelompok[kk(i)])
                        continue
                gagal_letak.discard(i)
                letak_lalu.pop(i, None)
                kandidat_kode.pop(i, None)
                gagal_token.discard(i)
                gagal_sama.discard(i)
                gagal_jp.discard(i)
                gagal_ing.discard(i)
                gagal_selaras.discard(i)
                diterima.add(i)
                for k in kelompok[kk(i)]:
                    x = entries[k]
                    diubah.append(k)
                    _lepas_meta(x)
                    x.pop("salin_ai", None)
                    x.pop("cek_selaras", None)
                    x.pop("cek_saran", None)
                    if model:
                        x["model"] = model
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
            simpan_ringan(diubah)
        return diterima

    def pakai_teks(i, teks, model):
        """Di dalam kunci_data: terjemahan dipakai untuk baris i dan kembarannya."""
        for k in kelompok[kk(i)]:
            x = entries[k]
            x["translation"] = teks if k == i else sesuaikan_akhir(teks, x["original"], entries[i]["original"])[0]
            x["sumber"] = "ai" if k == i else "kembar"
            if model:
                x["model"] = model
            if lama.get(k):
                catat_riwayat(x, lama[k], lama_s.get(k))

    def salin_asli(i, alasan):
        with kunci_data:
            for k in kelompok[kk(i)]:
                entries[k]["translation"] = lama.get(k) or entries[k]["original"]
                if i in gagal_sama and not lama.get(k):
                    entries[k]["salin_ai"] = entries[k].get("salin_ai", 0) + 1
            simpan_ringan(kelompok[kk(i)])
        UI.info(f"  [Dilewati] #{i} {alasan}; " + ("terjemahan lama dipertahankan." if lama.get(i) else "teks asli dipakai."))

    def bermasalah(i):
        return i in gagal_token or i in gagal_letak or i in gagal_sama or i in gagal_jp or i in gagal_ing or i in gagal_selaras

    def akhiri(i, label):
        """Baris yang tetap gagal setelah semua percobaan kelompok: TIDAK diulang per baris (boros kuota)."""
        if i in gagal_jp and i in kandidat_jp and bukan_aksara_tujuan(kandidat_jp[i], entries[i]["original"]):
            # hasil AI masih hampir seluruhnya huruf sumber (sering = penolakan berbahasa sumber yang tak dikenali):
            # jangan dipakai; diisi cadangan Google/DeepL bila aktif
            del kandidat_jp[i]
            TOLAK_AI_ASLI.update(entries[k]["original"] for k in kelompok[kk(i)])
        if i in gagal_jp and i in kandidat_jp:
            with kunci_data:
                for k in kelompok[kk(i)]:
                    entries[k]["translation"] = kandidat_jp[i]
                    entries[k]["sumber"] = "ai" if k == i else "kembar"
                    if kandidat_model.get(i):
                        entries[k]["model"] = kandidat_model[i]
                simpan_ringan(kelompok[kk(i)])
            UI.info(f"  [Sisa Jepang] #{i} masih ada huruf Jepang setelah dicoba ulang; hasil AI dipakai, cek periksa.txt")
            return True
        if i in gagal_selaras and i in kandidat_sel:
            jadi, mdl = kandidat_sel[i]
            with kunci_data:
                for k in kelompok[kk(i)]:
                    entries[k]["translation"] = jadi if k == i else sesuaikan_akhir(jadi, entries[k]["original"],
                                                                                 entries[i]["original"])[0]
                    entries[k]["sumber"] = "ai" if k == i else "kembar"
                    entries[k]["cek_selaras"] = alasan_selaras.get(i, "tidak selaras")   # diprioritaskan di Cek kualitas
                    if mdl:
                        entries[k]["model"] = mdl
                simpan_ringan(kelompok[kk(i)])
            return True
        cad = None
        if i in letak_lalu:                                    # letak kodenya masih janggal: dipakai yang terbaik dari semua percobaan
            cad = (letak_lalu[i][0], letak_lalu[i][3])
        elif i in gagal_token and i in kandidat_kode:          # kode warna/jeda yang hilang dilengkapi sendiri (nama & angkanya utuh)
            t, daftar = lengkapi_kode(kandidat_kode[i][0], topeng_dari(i)[1]), topeng_dari(i)[1]
            jadi, ok = pulihkan(t, daftar) if t else ("", False)
            if ok and not salah_bahasa(jadi) and not sisa_jp(entries[i]["original"], jadi, pola) \
                    and jadi.strip() != entries[i]["original"].strip():
                cad = (terima_letak(entries[i]["original"], jadi, pola, None, arti_warna)[0], kandidat_kode[i][1])
        if cad and cad[0]:
            with kunci_data:
                pakai_teks(i, *cad)
                simpan_ringan(kelompok[kk(i)])
            letak_lalu.pop(i, None)
            gagal_letak.discard(i)
            gagal_token.discard(i)
            return True
        salin_asli(i, "kode game rusak di balasan AI" if i in gagal_token else
                   "AI hanya menyalin teks asli (belum diterjemahkan, akan diulang di menu 2 berikutnya)" if i in gagal_sama
                   else "hasil AI masih bahasa Inggris" if i in gagal_ing
                   else "ditolak semua model / tak ada balasan")
        return False

    adegan_sens, ditolak_run = set(), set()
    n_kecil = max(2, int(SET.get("batch_sensitif", 8) or 8))

    def adegan(i):
        return (entries[i].get("file") or "", i // 60)

    def tandai_tolak(ids_t):
        for i in ids_t:
            ditolak_run.add(i)
            adegan_sens.add(adegan(i))

    def kode_hilang(hasil, diterima):
        """Baris yang SEMUA kode gamenya hilang di balasan: tanda komentar/penolakan yang belum dikenal. Balasan masih
        memakai token {1}, jadi tokennya yang dicari: dulu dicari kode aslinya ([r], \\N[1]) yang tidak pernah ada di
        sini, sehingga tiap baris berkode yang gagal cek apa pun dianggap penolakan dan seluruh adegannya dikirim 8
        baris per permintaan. Satu token yang terlupa itu biasa: baris itu saja yang diulang."""
        out = set()
        for i, tl in hasil.items():
            n = len(RE_TOKEN_KODE.findall(topeng_dari(i)[0]))
            if n and i not in diterima and tl.strip() and not RE_TOKEN_KODE.search(perbaiki_token(tl)) \
                    and (n >= 2 or skor_penolakan(tl, entries[i]["original"]) >= 3):
                out.add(i)
        return out

    def kerjakan(ids, hindari=None, coba_lain=True):
        """Kelompok dicoba 2x. Sisa yang gagal karena ISI (kode rusak / huruf Jepang / menyalin asli / Inggris)
        dicoba 1x lagi BERSAMA di penyedia lain, lalu diakhiri, tanpa dipecah per baris.
        Dibelah dua hanya bila masalahnya di BATCH: ditolak/kebesaran, atau banyak baris tak ada di balasan.
        Di adegan yang sudah pernah ditolak AI, batch langsung dikirim kecil (batch_sensitif) supaya kalimat sensitif
        cepat terpisah dan kalimat lain tidak ikut tertahan."""
        if len(ids) > n_kecil and any(adegan(i) in adegan_sens for i in ids):
            n_ok = n_g = 0
            lab = "-"
            for k in range(0, len(ids), n_kecil):
                a = kerjakan(list(ids[k:k + n_kecil]), hindari, coba_lain)
                n_ok, n_g, lab = n_ok + a[0], n_g + a[1], a[2]
            return n_ok, n_g, lab
        sisa, label, st = list(ids), "-", "OK"
        for _ in range(2):
            hd = hindari
            if any(i in gagal_token or i in gagal_letak for i in sisa) and ada_model_besar():
                hd = set(hindari or ()) | {"kecil"}          # kode rusak di model kecil: ulang di model besar
            inf = {}
            teks, label, st = panggil_ai(prompt_untuk(sisa), sistem_kini(sisa), suhu=suhu_tl(), baris=len(sisa),
                                         hindari=hd, tandai_potong=True, info=inf)
            if st == "OK":
                pil, dt = {}, set()
                hasil = parse_balasan(teks, set(sisa), br_asli(sisa), pil, ditolak=dt,
                                      asli={i: entries[i]["original"] for i in sisa})
                if not hasil and not dt and teks.strip() and "|" not in teks:
                    dt = set(sisa)                         # prosa tanpa satu pun "ID|": penolakan yang tak dikenali polanya
                if dt:
                    tandai_tolak(dt)
                    catat_tolak_label(label, len(dt))
                diterima = simpan_hasil(sisa, hasil, pil, label)
                hilang = kode_hilang(hasil, diterima)
                if hilang:
                    tandai_tolak(hilang)                     # semua kode hilang: biasanya komentar/penolakan yang belum dikenal
                sisa = [i for i in sisa if i not in diterima]
                if not sisa:
                    return len(ids), 0, label
                continue
            if st == "HABIS":
                raise RuntimeError("Semua kunci/model habis atau tak bisa dipakai")
            break
        if not sisa:
            return len(ids), 0, label
        if st == "BLOK":
            tandai_tolak(sisa)
        hilang = [i for i in sisa if not bermasalah(i)]           # tidak ada di balasan (terpotong / dilewati AI)
        # isi bergeser ke kotak sebelah di kedua percobaan: batch lebih kecil (model lebih jarang kehilangan urutan)
        geser = [i for i in sisa if "bergeser" in str(alasan_selaras.get(i, ""))]
        if len(sisa) > 1 and (st != "OK" or len(hilang) >= max(3, len(sisa) // 2) or len(geser) >= 3):
            tengah = len(sisa) // 2
            a = kerjakan(sisa[:tengah], hindari, coba_lain)
            b = kerjakan(sisa[tengah:], hindari, coba_lain)
            return len(ids) - (a[1] + b[1]), a[1] + b[1], b[2]
        ada_p = [p_ for p_, (kk, _, _) in PENYEDIA.items() if SET.get(kk)]
        if coba_lain and hindari is None and len(ada_p) >= 2 and not (st == "BLOK" and len(inf.get("ditolak") or ()) >= TOLAK_CUKUP):
            utama_p = SET.get("penyedia_utama") if SET.get("penyedia_utama") in ada_p else ada_p[0]
            a = kerjakan(sisa, {utama_p}, coba_lain=False)       # sekali lagi, bersama, di penyedia lain
            return len(ids) - a[1], a[1], a[2]
        for i in sisa:
            if i in ditolak_run or ((i in gagal_sama or i in gagal_token or i in gagal_jp) and adegan(i) in adegan_sens):
                TOLAK_AI_ASLI.update(entries[k]["original"] for k in kelompok[kk(i)])
        gagal = sum(0 if akhiri(i, label) else 1 for i in sisa)
        return len(ids) - gagal, gagal, label

    def buat_batch(daftar=None):
        b, huruf = [], 0
        for i in (wakil if daftar is None else daftar):
            n = len(topeng_dari(i)[0])
            sambung = i in lanjut and b and b[-1] == i - 1 and len(b) < SET["maks_baris_batch"] + 8 and \
                huruf + n <= SET["maks_karakter_batch"] * 1.5
            if b and not sambung and (huruf + n > SET["maks_karakter_batch"] or len(b) >= SET["maks_baris_batch"]):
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
    if (pr.engine in MESIN_SUDAH_PER_PESAN or pr.engine in VN_ENGINE or any(e.get("vn") for e in entries)) \
            and paksa is None and SET.get("nama_pembicara_istilah", True):
        n_pem = istilah_dari_pembicara(pr, entries, konteks["tokoh"], bahasa_ef)
        if n_pem:
            ISTILAH = baca_istilah(pr)
            nama_pem = nama_tokoh(pr, entries)        # ejaan Latin baru ikut dikenali saat membersihkan 'Nama | ...'
            ringkas.append(f"{'Nama pembicara':<14}: {n_pem} nama dieja sekali & dikunci (istilah wajib) agar sama di semua baris")
    if paksa is None and SET.get("istilah_naskah", True):
        try:
            n_nk = istilah_dari_naskah(pr, entries, konteks["tokoh"], bahasa_ef)
        except Exception:
            catat_galat_diam()
            n_nk = 0
        if n_nk:
            ringkas.append(f"{'Istilah naskah':<14}: {n_nk} nama tempat/kelompok/benda dieja sekali (saran ejaan di prompt)")
    ist_saran = baca_istilah_saran(pr)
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
    terisi_awal = sum(1 for e in entries if e["original"].strip() and e["translation"].strip())

    mode_gerbang = str(SET.get("gerbang_batch", "longgar") or "mati").lower()
    gerbang = {"beruntun": 0, "lolos": 0, "kunci": threading.Lock(), "uji": threading.Event()}

    def gerbang_catat(ids, hasil, dit, ok_format, n_tolak=0):
        """Gerbang validasi batch. Lapis 1 = format/skema (balasan terurai, semua ID ada, tidak terpotong);
        Lapis 2 = integritas isi (kode/tag game utuh, bukan salinan asli, bukan bahasa lain).
        Batch yang lapis 1-nya rusak beruntun -> antrean dihentikan (fail-fast); progres batch yang lolos sudah tersimpan."""
        l1 = ok_format and len(hasil) >= max(1, (len(ids) + 1) // 2)
        l2 = sum(1 for i in ids if i in gagal_token)
        if not l1 and n_tolak * 2 >= len(ids):
            # batch DITOLAK AI (adegan sensitif), bukan format rusak: dikerjakan kecil/mesin di tahap perbaikan. Dulu
            # dihitung gagal Lapis 1, jadi beberapa adegan sensitif berurutan menutup antrean dan ratusan baris
            # tertinggal bahasa asli
            return
        with gerbang["kunci"]:
            if l1:
                gerbang["beruntun"] = 0
                gerbang["lolos"] += 1
                if not l2:
                    gerbang["titik"] = {"batch_lolos": gerbang["lolos"], "id_terakhir": max(ids), "waktu": time.strftime("%Y-%m-%d %H:%M:%S")}
                return
            gerbang["beruntun"] += 1
            n = gerbang["beruntun"]
            batas = max(2, int(SET.get("gerbang_gagal_beruntun", 4) or 4))
            tutup = mode_gerbang != "mati" and n >= batas
            if tutup:
                gerbang["tutup"] = True
        if tutup:
            raise RuntimeError(f"gerbang: {n} batch beruntun balasannya tidak sesuai format (Lapis 1). "
                               "Dihentikan agar kuota tidak terbuang; progres batch yang lolos aman.")

    def satu_kali(ids):
        """Satu permintaan saja. -> (berhasil, miss, label, [id yang belum lolos]). Sisanya dikumpulkan lalu diulang
        bersama di akhir (jauh lebih hemat request daripada mengulang tiap batch)."""
        if gerbang.get("tutup"):                       # gerbang sudah menutup antrean: jangan kirim lagi
            return 0, 0, "-", list(ids)
        if len(ids) > n_kecil and any(adegan(i) in adegan_sens for i in ids):
            return 0, 0, "-", list(ids)                # adegan yang sudah ditolak AI: dikerjakan kecil di tahap perbaikan
        teks, label, st = panggil_ai(prompt_untuk(ids), sistem_kini(), suhu=suhu_tl(), baris=len(ids), tandai_potong=True)
        if st == "OK":
            pil, dt = {}, set()
            hasil = parse_balasan(teks, set(ids), br_asli(ids), pil, ditolak=dt,
                                  asli={i: entries[i]["original"] for i in ids})
            if not hasil and not dt and teks.strip() and "|" not in teks:
                dt = set(ids)                         # prosa tanpa satu pun "ID|": penolakan yang tak dikenali polanya
            if dt:
                tandai_tolak(dt)
                catat_tolak_label(label, len(dt))
            dit = simpan_hasil(ids, hasil, pil, label)
            hilang = kode_hilang(hasil, dit)
            if hilang:
                tandai_tolak(hilang)                     # semua kode hilang: biasanya komentar/penolakan yang belum dikenal
            sisa = [i for i in ids if i not in dit]
            gerbang_catat(ids, hasil, dit, not teks.endswith(POTONG) or len(hasil) >= len(ids) - 1,
                          sum(1 for i in ids if i in ditolak_run))
            return len(ids) - len(sisa), 0, label, sisa
        if st == "HABIS":
            raise RuntimeError("Semua kunci/model habis atau tak bisa dipakai")
        if st == "BLOK":
            tandai_tolak(ids)
        return 0, 0, label, list(ids)

    def satu_ketat(ids):
        """Mode gerbang ketat: yang gagal cek diulang tertarget (hanya ID itu). Batch pertama jalan sendirian sebagai
        uji; sisanya baru jalan (paralel kecil, lihat PEKERJA_KETAT) bila uji itu lolos, dan antrean ditutup begitu
        satu batch gagal lebih dari separuh barisnya."""
        if gerbang.get("tutup"):
            return 0, 0, "-", list(ids)
        with gerbang["kunci"]:
            penguji = not gerbang.get("uji_mulai")
            gerbang["uji_mulai"] = True
        if not penguji:
            while not gerbang["uji"].wait(0.5):
                if BERHENTI.is_set():
                    raise KeyboardInterrupt
            if gerbang.get("tutup"):
                return 0, 0, "-", list(ids)
        try:
            ok, miss, label = kerjakan(ids)
            with gerbang["kunci"]:
                # baris yang ditolak AI (isi sensitif) bukan tanda format rusak: tidak ikut menutup antrean
                if (miss - sum(1 for i in ids if i in ditolak_run)) * 2 > len(ids):
                    gerbang["tutup"] = True
                else:
                    gerbang["lolos"] += 1
                    gerbang["titik"] = {"batch_lolos": gerbang["lolos"], "id_terakhir": max(ids), "waktu": time.strftime("%Y-%m-%d %H:%M:%S")}
                    return ok, miss, label, []
        finally:
            if penguji:
                gerbang["uji"].set()               # buka antrean (atau biarkan yang menunggu melihat gerbang tertutup)
        raise RuntimeError(f"gerbang: {miss} dari {len(ids)} baris batch tidak lolos cek format/kode setelah diulang. "
                           "Batch berikutnya ditahan; progres sebelumnya aman.")

    def sampai_tuntas(ids):
        ok, miss, label = kerjakan(ids)
        return ok, miss, label, []

    def jalankan(judul, bs, fungsi):
        """Batch paralel. Hasil dipetakan per nomor baris, jadi urutan selesai tidak mempengaruhi urutan hasil."""
        global ISTILAH
        sisa_umum = []
        prog = Progres(judul, len(bs), sum(len(x) for x in bs))
        prog.mulai()
        n_pek = min(PEKERJA_KETAT, max(1, jumlah_pekerja())) if fungsi is satu_ketat else max(1, jumlah_pekerja())
        pool = ThreadPoolExecutor(max_workers=n_pek)
        try:
            if judul == "Menerjemahkan" and SET.get("rantai_berurutan", True) and n_pek > 1 and len(bs) > n_pek:
                # Tiap pekerja mengerjakan satu potongan cerita yang BERSAMBUNG secara berurutan: batch berikutnya baru
                # dikirim setelah batch sebelumnya di potongan itu selesai, jadi KONTEKS SEBELUMNYA berisi terjemahan
                # yang sudah jadi (kata ganti & istilah nyambung). Paralel hanya antar potongan yang berjauhan.
                futs = {}
                for b, tunggu, sinyal in urut_rantai(bs, n_pek, bab=lambda b: (entries[b[0]].get("file"),
                                                                                entries[b[0]].get("grup"))):
                    futs[pool.submit(_rantai_jalan, fungsi, b, tunggu, sinyal)] = b
            else:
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
                        if str(ex).startswith("gerbang:"):     # gerbang validasi batch: fail-fast, simpan titik aman
                            stat["gerbang"] = stat.get("gerbang") or str(ex)[8:].strip()
                            prog.tambah(miss=len(futs[f]), gagal=True)
                            pool.shutdown(wait=False, cancel_futures=True)
                            belum = set()
                            break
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

                    def revisi_latar(ids_ok=ids_ok):
                        """Di latar: batch lain tetap berjalan & progres tetap bergerak selama AI memperbarui analisis."""
                        global ISTILAH
                        try:
                            r = revisi_analisis(pr, entries, ids_ok, bahasa)
                        except Exception:
                            r = None
                        if r:
                            konteks["t"], konteks["tokoh"] = r[0][:900], r[1]
                            ISTILAH = baca_istilah(pr)
                            UI.info(f"  [Analisis diperbarui di ~15%] {len(r[1])} tokoh (nama lama tetap terkunci). Berkas: {file_ringkas(pr)}")
                    rv["latar"] = threading.Thread(target=revisi_latar, daemon=True, name="revisi_analisis")
                    rv["latar"].start()
                if not selesai_f:
                    prog.gambar()
        except KeyboardInterrupt:
            stat["henti"] = True
            BERHENTI.set()                              # pekerja yang sedang menunggu AI ikut berhenti
            pool.shutdown(wait=False, cancel_futures=True)
        else:
            pool.shutdown(wait=not stat["habis"], cancel_futures=stat["habis"])
        if rv.get("latar") and rv["latar"].is_alive() and not stat["henti"]:
            rv["latar"].join(timeout=120)              # tunggu sebentar agar ringkasan.txt tidak setengah tertulis
        prog.selesai()
        tot["ok"] += prog.st
        tot["miss"] += prog.terlewat
        tot["model"].update(prog.model)
        return sisa_umum

    gagal_batch = 0
    fungsi1 = satu_ketat if mode_gerbang == "ketat" else satu_kali
    sisa_awal = []
    if (paksa is None and not getattr(pr, "_proxy", False) and cek_aktif() and SET.get("pengecek_awal", True)
            and (not os.environ.get("PENERJEMAH_TES") or getattr(pr, "_tes_cek", False))):
        # Pengecek proses 2 dipilih di AWAL: blok dialog awal cerita diterjemahkan dulu, bab uji dibuat dari baris itu,
        # lalu model pengecek disisihkan dari sisa proses 1 agar kuotanya tidak habis untuk menerjemahkan.
        blok = set(blok_uji_awal(entries))
        b_awal = [b for b in batches if blok & set(b)]
        if blok and len(b_awal) < len(batches):
            print(f"Menerjemahkan {sum(len(b) for b in b_awal)} baris dialog awal dulu untuk memilih model pengecek...")
            sisa_awal = jalankan("Menerjemahkan", b_awal, fungsi1)
            batches = [b for b in batches if not (blok & set(b))]
            if not (stat["henti"] or stat["habis"] or stat.get("gerbang")):
                jadi = sum(1 for i in blok if entries[i]["translation"].strip())
                if jadi < 30 and sisa_awal:            # bab uji butuh >= 30 baris jadi: perbaiki sisa blok ini dulu
                    jalankan("Perbaikan", list(buat_batch(sorted(set(sisa_awal)))), sampai_tuntas)
                    sisa_awal = []
                with kunci_data:
                    simpan_teks(pr, data)
                try:
                    sisihkan_pengecek(pr, entries, pola, bahasa_ef)
                except Exception as ex:
                    print(f"  [Cek] pemilihan pengecek awal dilewati: {ex.__class__.__name__}: {str(ex)[:100]}")
    if batch_hemat_aktif() and paksa is None and not (stat["henti"] or stat["habis"] or stat.get("gerbang")):
        # blok dialog awal (pemilihan pengecek) sudah dikerjakan cara biasa di atas; sisanya lewat Batch
        wakil = [i for i in wakil if not entries[i]["translation"].strip()]
        batches = list(buat_batch())
        # --- mode hemat: semua batch dikirim sekaligus ke Gemini Batch API (biaya ±50%), hasil diambil belakangan ---
        def terapkan_batch(balasan):
            n_ok = 0
            for paket, teks in balasan:
                ids = [i for i, o in zip(paket["ids"], paket["asli"]) if i < len(entries) and entries[i]["original"] == o
                       and not entries[i]["translation"].strip()]
                if not ids or not teks:
                    continue
                if teks.lstrip().startswith(("[", "{", "```")):
                    teks = json_ke_baris(teks) or teks
                pil = {}
                n_ok += len(simpan_hasil(ids, parse_balasan(teks, set(ids), br_asli(ids), pil), pil, BATCH_MODEL[0]))
            return n_ok
        def paket_dari(bs):
            return [{"ids": b, "asli": [entries[i]["original"] for i in b], "prompt": prompt_untuk(b)} for b in bs]

        # dikirim bergelombang (bukan semuanya sekaligus): tiap gelombang dibuat sesudah hasil gelombang sebelumnya
        # diambil, jadi konteks sebelumnya, kata ganti, dan ringkasan sama seperti alur biasa
        st_b = batch_langkah(pr, paket_dari(gelombang_hemat(entries, batches)), sistem_kini(), terapkan_batch) \
            if batches else "lanjut"
        with kunci_data:
            simpan_teks(pr, data)
        if st_b == "diambil":
            n_sebelum = len(wakil)
            wakil = [i for i in wakil if not entries[i]["translation"].strip()]
            batches = list(buat_batch())
            berikut = gelombang_hemat(entries, batches)
            # gelombang tadi tidak menghasilkan apa-apa (balasan kosong/rusak): sisanya dikerjakan biasa, tidak dikirim ulang
            if len(wakil) < n_sebelum and len(berikut) > BATCH_SISA_BIASA:
                print(f"Mode hemat: gelombang berikutnya ({len(berikut)} dari {len(batches)} permintaan) dikirim dengan "
                      "terjemahan bagian sebelumnya sebagai konteks.")
                st_b = batch_langkah(pr, paket_dari(berikut), sistem_kini(), terapkan_batch)
            else:
                st_b = "lanjut"
        if st_b != "lanjut":
            return
        wakil = [i for i in wakil if not entries[i]["translation"].strip()]
        batches = list(buat_batch())
        if not batches:
            print("Semua sudah selesai.")
            return
        print(f"Sisa {len(wakil)} teks ({len(batches)} request) dikerjakan dengan cara biasa.")
    if stat["henti"] or stat["habis"] or stat.get("gerbang"):
        sisa1 = sisa_awal
    else:
        sisa1 = sisa_awal + jalankan("Menerjemahkan", batches, fungsi1)
    if not stat.get("gerbang") and os.path.exists(os.path.join(pr.kerja, "gerbang_batch.json")):
        try:
            os.remove(os.path.join(pr.kerja, "gerbang_batch.json"))
        except OSError:
            pass
    if stat.get("gerbang"):
        try:
            simpan_json(os.path.join(pr.kerja, "gerbang_batch.json"),
                        dict(gerbang.get("titik") or {}, alasan=stat["gerbang"], mode=mode_gerbang))
        except OSError:
            pass
    if sisa1 and not stat["henti"] and not stat["habis"] and not stat.get("gerbang"):
        sisa1 = sorted(set(sisa1))
        sebab = Counter("masih ada huruf Jepang" if i in gagal_jp else "kode game rusak" if i in gagal_token
                        else "tidak cocok dengan kalimat asli" if i in gagal_selaras
                        else "AI menyalin teks asli" if i in gagal_sama else "jawaban bahasa Inggris" if i in gagal_ing
                        else "tidak ada di balasan AI" for i in sisa1)
        print(f"Perbaikan: {len(sisa1)} baris belum lolos cek; diulang bersama (hemat request)...")
        print("  Sebab: " + " · ".join(f"{n} {k}" for k, n in sebab.most_common()))
        jalankan("Perbaikan", list(buat_batch(sisa1)), sampai_tuntas)
    dihentikan = stat["henti"]
    gagal_batch = stat["gagal"]
    if dihentikan:
        print("Dihentikan. Progres sudah tersimpan; jalankan lagi untuk melanjutkan.")
    if not dihentikan:
        try:
            n_pdk = pendekkan_ui(entries)
            if n_pdk:
                print(f"{n_pdk} teks menu/nama yang kepanjangan dipendekkan AI agar muat di kotaknya.")
        except Exception:
            catat_galat_diam()
    with kunci_data:
        n_ui = terapkan_batas_ui(entries)
        simpan_teks(pr, data)
    laporan_periksa(pr, entries, pola)
    kosong = sum(1 for e in entries if e["original"].strip() and not e["translation"].strip()
                 and not (e.get("dirujuk") and not e.get("boleh")))
    # baris yang benar-benar terisi selama proses ini: hitungan batch bisa kurang bila kuota habis memutus
    # pengumpulan hasil sebelum batch yang sudah jadi sempat dihitung (dulu bisa tampil "Selesai tanpa hasil")
    terisi_baru = sum(1 for e in entries if e["original"].strip() and e["translation"].strip()) - terisi_awal
    if terisi_baru > tot["ok"]:
        tot["ok"] = terisi_baru
    akhir = [f"{'Durasi':<14}: {fmt_waktu(time.time() - t_awal)}",
             f"{'Diterjemahkan':<14}: {tot['ok']} teks" + (f"  |  terlewat: {tot['miss']}" if tot["miss"] else "")]
    if tot["model"]:
        akhir.append(f"{'Model':<14}: " + ", ".join(f"{m} ({n})" for m, n in tot["model"].most_common(3)))
    if ringkas_pakai():
        akhir.append(f"{'Pemakaian AI':<14}: {ringkas_pakai()}")
    if ringkas_galat():
        akhir.append(f"{'Jenis gagal':<14}: {ringkas_galat()}")
    if RUTE["provider"]:
        akhir.append(f"{'OpenRouter':<14}: dilayani " + ", ".join(f"{p_} ({n})" for p_, n in RUTE["provider"].most_common(3))
                     + (f" | {sum(RUTE['turun'].values())}x model di luar daftar" if RUTE["turun"] else ""))
    if stat["habis"]:
        putus = jaringan_putus()
        akhir.append("Internet terputus terlalu lama: progres aman. Periksa sambungan, lalu tekan Lanjutkan." if putus and JARINGAN_PUTUS[2] else
                     "Server AI terus memutus sambungan: progres aman. Tekan Lanjutkan beberapa menit lagi." if putus else
                     "AI habis/tak bisa dipakai: progres aman. Tunggu reset kuota atau tambah key, lalu jalankan lagi.")
        if kosong and SET.get("lanjut_otomatis", True):
            w = catat_lanjut_kuota(pr)
            akhir.append(f"{'Lanjut nanti':<14}: otomatis {'dicoba lagi' if putus else 'setelah kuota pulih'}, ±{time.strftime('%H:%M', time.localtime(w))} "
                         "(aplikasi Android; bisa dimatikan di Pengaturan)")
    elif not kosong:
        hapus_lanjut_kuota(pr)
    if stat.get("gerbang"):
        akhir.append(f"{'Gerbang batch':<14}: {stat['gerbang']}")
        akhir.append(f"{'':<14}  titik aman: {os.path.join(pr.kerja, 'gerbang_batch.json')}; jalankan lagi untuk melanjutkan.")
    if gagal_batch:
        akhir.append(f"{'Batch gagal':<14}: {gagal_batch} (lihat {os.path.join(pr.kerja, 'error.log')})")
    if n_ui:
        akhir.append(f"{'UI kepanjangan':<14}: {n_ui} teks menu/nama terlalu lebar -> teks asli dipakai "
                     "(terjemahan AI ada di editor, filter 'UI dikembalikan ke asli')")
    akhir.append(f"{'Belum selesai':<14}: {kosong}" + ("  -> jalankan menu 2 lagi" if kosong else "  (semua beres)"))
    tanpa_hasil = not dihentikan and tot["ok"] == 0 and kosong > 0
    if tanpa_hasil:                   # jangan tampak "selesai" padahal tidak ada yang diterjemahkan
        sebab = galat_utama()
        akhir.insert(0, "Tidak ada baris yang berhasil diterjemahkan" + (f": sebagian besar permintaan {sebab}." if sebab else ".")
                     + " Jalankan Cek AI untuk melihat model yang siap, tambah key penyedia lain, atau coba lagi nanti.")
    UI.kotak("Dihentikan" if dihentikan else ("Selesai tanpa hasil" if tanpa_hasil else "Terjemahan tersimpan"), akhir)
    AKHIR_TL.clear()
    AKHIR_TL.update({"ok": tot["ok"], "kosong": kosong, "tanpa_hasil": tanpa_hasil, "habis": bool(stat["habis"]),
                     "dihentikan": bool(dihentikan), "sebab": galat_utama() if tanpa_hasil else ""})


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

