# Bagian dari penerjemah.py (baris_nama). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# NAMA DI BARIS PERTAMA DIALOG ("Mashiro" lalu pindah baris, atau \N[1] sendirian) + HURUF LIAR DI UJUNG
# ==========================================================
# Banyak game RPG Maker menulis nama pembicara sebagai baris pertama teksnya, tanpa kotak nama. AI sering membuangnya
# karena mengira itu hanya keterangan, dan Inject dulu menyatukannya dengan kalimat saat membungkus baris.
_RE_TOKEN_KEPALA = re.compile(r"\{\d+\}")
_RE_KEPALA_KODE = re.compile(r"\\(?:[NnPp]\[\d+\]|(?:cself|self|sys|cdb|udb|sdb)\[[^\]\n]*\])")      # RPG Maker | Wolf RPG
# kode di depan/belakang nama yang tidak tampil sebagai huruf: warna \\C[2], foto wajah \\F[m1_c], ukuran \\{, dst. (bukan kode nama)
_RE_KODE_GAYA = re.compile(r"\\(?!(?:[NnPp]|cself|self|sys|cdb|udb|sdb)\[)[A-Za-z]+\[[^\]\n]*\]|\\[{}.|!<>^$]")
# kode nama + kata: "\\n[2]'s Voice", "Suara \\n[2]"
_RE_KEPALA_CAMPUR = re.compile(r"\\[NnPp]\[\d+\](?:['’]s)?(?: [A-ZÀ-Þ][\w'’-]*){1,2}|[A-ZÀ-Þ][\w'’-]*(?: [\w'’-]+)? \\[NnPp]\[\d+\]")
_RE_TAG_KEPALA = re.compile(r"</?[A-Za-z][^<>\n]*>|\[/?(?:r|b|i|color|size|font|ruby)\b[^\[\]\n]*\]|\{/?(?:b|i|color|size|font|cps)\b[^{}\n]*\}", re.I)
# kode gaya semua engine di tepi baris nama. Hanya dibuang di awal/akhir baris, jadi kata biasa di tengahnya tidak ikut terpotong.
_KODE_TEPI = (r"\\(?!(?:[NnPp]|cself|self|sys|cdb|udb|sdb)\[)[A-Za-z-]*\[[^\]\n]*\]"      # RPG Maker, Wolf RPG: \\C[2], \\font[1], \\-[3]
              r"|\\(?![A-Za-z]+\[)(?:f[a-z]|p[a-z]|[cw]\d+;?|[A-Za-z]|[{}.|!<>^$_@-])"                # CatSystem2: \\fn, \\c2; | Circus, Entis, QLIE: \\k
              r"|!s\d+|!sd|![wd]\d+|#[0-9A-Fa-f]{6}"                                          # NScripter
              r"|＠(?:[A-Za-z]?\d+|[A-Za-z](?![A-Za-z0-9]))|@v[a-z0-9_]*\d|@[a-z](?![a-z])|\^\d"  # Siglus, Yu-Ris, NeXAS, GameMaker
              r"|%[A-Z]{1,3}\d+;?|%[A-Z]{1,2}(?=%|$)"                                        # WillPlus, FVP
              r"|<[#/]?[a-z0-9][^<>\n]{0,60}>|<[CLR/]>|\[/?[a-z_][^\[\]\n]*\]|\{/?[a-z][^{}\n]*\}")   # tag: Artemis, BGI, Softpal, KAG, Ren'Py, Unity
_RE_TEPI_AWAL = re.compile(r"(?:\s*(?:" + _KODE_TEPI + r"))+\s*")
_RE_TEPI_AKHIR = re.compile(r"(?:\s*(?:" + _KODE_TEPI + r"))+\s*$|(?<=\w)[@\\/]\s*$")
_RE_KURUNG_NAMA = re.compile(r"[【〔\[［<＜《≪]\s*([^【】〔〕\[\]［］<>＜＞《》≪≫\n]+|\\[A-Za-z]+\[[^\]\n]*\])\s*[】〕\]］>＞》≫]")
_RE_PINDAH_BARIS = re.compile(r"\s+|\[r\]", re.I)               # spasi, baris baru, dan [r] (KiriKiri/Tyrano)
_RE_BARIS_KODE = re.compile(r"(?:@-?\d+[ \t]*\n)+")          # Wolf RPG: '@1' (foto wajah) di baris sendiri sebelum nama / kalimatnya
_RE_PUNK_KEPALA = re.compile(r"[。、！!,，…「」『』“”\"()（）~～♪♥<>|/\\]|(?<!\w)=|=(?!\w)|[.:：;]\s*$|\.\.|[?？](?![?？]*$)")
_RE_KEPALA_LATIN = re.compile(r"[A-ZÀ-Þ0-9][\w'’.&=-]*(?: (?:(?:of|the|and|no|de|la|von|van|di|da|#\d+)\b|[A-ZÀ-Þ0-9#][\w'’.&=-]*)){0,3}")
_KEPALA_MAKS = 24
_BUKAN_NAMA = set("yes no and but so then well oh ah ok okay hey hi hello what why how who when where now here there this that "
                  "it i you he she they we my your his her our their the a an if or as in on at to for from with not just all "
                  "please thanks sorry good very really maybe because after before even still also let lets let's i'm i'll it's "
                  "ya tidak dan tapi lalu hei oke apa kenapa itu ini aku kamu dia kami kita "
                  "そして でも だから それで しかし あの えっと はい いいえ うん では じゃあ ところで".split())
KEPALA = {"nama": {}, "tl": {}}          # nama yang dikenal di game terakhir -> jumlah pemakaian; nama -> tulisan di terjemahan


def _inti_nama(n):
    """Nama di dalam kurung nama: '【Mashiro】' -> 'Mashiro'; tanpa kurung: apa adanya."""
    m = _RE_KURUNG_NAMA.fullmatch(n)
    return m.group(1).strip() if m else n


def _polos_kepala(b):
    """Baris pertama tanpa kode warna/ukuran dan token; \\N[1] dan kurung nama ('【Mashiro】') tetap."""
    b = _RE_TOKEN_KEPALA.sub("", b or "").strip()
    b = _RE_TEPI_AKHIR.sub("", _RE_TEPI_AWAL.sub("", b, 1) if _RE_TEPI_AWAL.match(b) else b).strip()
    if _RE_KURUNG_NAMA.fullmatch(b):
        return b
    b = _RE_TAG_KEPALA.sub("", b).strip()
    k = re.sub(r"\s*[:：]$", "", _RE_KODE_GAYA.sub("", b).strip())
    if _RE_KEPALA_KODE.fullmatch(k) or _RE_KEPALA_CAMPUR.fullmatch(k):
        return k
    return RE_KODE_WARNA.sub("", b).strip()


def lepas_baris_kode(teks):
    """('@1\\n', sisanya): baris kode di awal teks Wolf RPG yang bukan nama dan bukan kalimat; game lain: ('', teks)."""
    m = _RE_BARIS_KODE.match(teks or "")
    return (m.group(0), teks[m.end():]) if m else ("", teks or "")


def calon_kepala(teks, maks=_KEPALA_MAKS):
    """Nama di baris pertama bila bentuknya memungkinkan (pendek, tanpa tanda baca, ada kalimat sesudahnya), selain itu ''."""
    teks = lepas_baris_kode(teks)[1]
    if "\n" not in teks:
        return ""
    b1, sisa = teks.split("\n", 1)
    if not sisa.strip():
        return ""
    n = re.sub(r"\s*[:：]$", "", _polos_kepala(b1))
    i = _inti_nama(n)
    if _RE_KEPALA_KODE.fullmatch(i) or _RE_KEPALA_CAMPUR.fullmatch(i):
        return n
    if not i or kolom_teks(i) > maks or _RE_PUNK_KEPALA.search(i) or i.lower() in _BUKAN_NAMA:
        return ""
    return n if re.search(r"\w", i) or re.fullmatch(r"[?？]{2,}", i) else ""


def _sambungan(teks):
    """Baris sesudahnya huruf kecil: kalimat yang terpotong pindah baris, bukan nama + ucapan."""
    teks = lepas_baris_kode(teks)[1].split("\n", 1)[-1]
    return bool(re.match(r"[a-zß-ÿ]", RE_KODE_WARNA.sub("", _RE_TAG_KEPALA.sub("", _RE_TOKEN_KEPALA.sub("", teks))).lstrip()))


def hitung_kepala(entries, nama=(), istilah=()):
    """Kenali nama yang dipakai sebagai baris pertama dialog di game ini. Nama tokoh yang sudah diketahui cukup muncul sekali;
    yang lain harus dipakai berulang untuk kalimat berbeda dan memang dibiarkan di baris sendiri oleh terjemahan lain.
    -> {"nama": {nama: jumlah}, "tl": {nama: tulisannya di terjemahan}}."""
    dipakai, isi, sambung, tl_hit, ada_tl = Counter(), {}, Counter(), {}, Counter()
    tahu = {str(n).strip() for n in nama or () if n} | {a.strip() for a, t in istilah or () if t == a}
    n_dialog = 0
    for e in entries:
        o = e.get("original") or ""
        if e.get("kind") == "nama" or (str(e.get("file") or "").lower().startswith("actors") and str(e.get("path") or "").endswith("name")):
            tahu.add(RE_KODE_WARNA.sub("", o).strip())
            continue
        if e.get("kind") != "dialog" or "\n" not in o:
            continue
        n_dialog += 1
        n = calon_kepala(o)
        if not n:
            continue
        dipakai[n] += 1
        s = isi.setdefault(n, set())
        if len(s) < 4:
            s.add(lepas_baris_kode(o)[1].split("\n", 1)[1].strip())
        sambung[n] += _sambungan(o)
        t = e.get("translation") or ""
        if t.strip() and t.strip() != o.strip():
            ada_tl[n] += 1
            k = calon_kepala(t)
            if k:
                tl_hit.setdefault(n, Counter())[k] += 1
    banyak = sum(k for n, k in dipakai.items() if k >= 3)
    kuat = n_dialog >= 50 and banyak >= 0.4 * n_dialog       # game ini memang selalu menulis nama di baris pertama
    out, peta = {}, {}
    ist = {a: t for a, t in istilah or () if t}
    for n, k in dipakai.items():
        hit = tl_hit.get(n) or Counter()
        tetap = sum(hit.values())
        i = _inti_nama(n)
        if _RE_KEPALA_KODE.fullmatch(i):
            pass
        elif n in tahu or n in ist or i in tahu or i in ist:
            if sambung[n] > 0.5 * k:
                continue
        elif kuat and not sambung[n] and ada_tl[n] and tetap == ada_tl[n] and (_RE_KEPALA_LATIN.fullmatch(i) or _RE_KEPALA_CAMPUR.fullmatch(i) or JP.search(i) or HANGUL.search(i)
                                                                              or (k >= 3 and hit.get(n) == k)):
            pass                                               # tokoh yang muncul sekali-dua kali ("Cat"); terjemahannya juga menaruhnya sendirian
        else:
            if k < 3 or len(isi[n]) < 3 or sambung[n] > 0.1 * k or banyak < 0.05 * n_dialog:
                continue
            if not (JP.search(i) or HANGUL.search(i) or _RE_KEPALA_LATIN.fullmatch(i) or _RE_KEPALA_CAMPUR.fullmatch(i) or re.fullmatch(r"[?？]{2,}", i)):
                continue
            if ada_tl[n] >= 3 and tetap < 0.5 * ada_tl[n]:        # terjemahan lain tidak memperlakukannya sebagai nama
                continue
        out[n] = k
        if _RE_KEPALA_KODE.fullmatch(i):
            peta[n] = n
        else:
            t, m = hit.most_common(1)[0] if hit else ("", 0)
            peta[n] = ist.get(n) or (n.replace(i, ist[i], 1) if ist.get(i) else "") or (t if t and (m >= 2 or n not in tahu) else n)
    return {"nama": out, "tl": peta, "varian": {n: {t for t, m in h.items() if m >= 2} for n, h in tl_hit.items() if n in out}}


def kenali_kepala(entries, nama=(), istilah=()):
    """hitung_kepala untuk game yang sedang dikerjakan (dipakai saat membungkus dialog dan memasang nama)."""
    global KEPALA
    KEPALA = hitung_kepala(entries, nama, istilah)
    return KEPALA


def kepala_dialog(teks, k=None):
    """Nama di baris pertama teks ini bila termasuk nama yang dikenal di game ini (kenali_kepala), selain itu ''."""
    n = calon_kepala(teks)
    jml = (k or KEPALA)["nama"].get(n) if n else None
    if not jml or (_sambungan(teks) and jml < 10):
        return ""
    return n


def _nama_kata_lain(tl, n, k):
    """Baris pertama terjemahan sudah berisi nama ini dengan kata lain ('Shopkeeper' -> 'Pemilik Toko'): dipakai berulang untuk nama
    itu, nama tokoh lain yang dikenal, atau bentuknya jelas nama (dua kata atau lebih, semuanya berhuruf besar)."""
    c = calon_kepala(tl, _KEPALA_MAKS + 8)
    return bool(c) and (c in ((k.get("varian") or {}).get(n) or ()) or c in k["nama"] or c in k["tl"].values() or set(c.split()) <= set(n.split())
                        or (" " in c and bool(_RE_KEPALA_LATIN.fullmatch(c)) and all(w[0].isupper() for w in c.split())))


def pulihkan_kepala(asli, tl, nama=None, k=None):
    """Terjemahan yang kehilangan baris nama, atau menyambungnya dengan kalimat, dikembalikan ke bentuk aslinya: nama di baris
    pertama (ditulis seperti di terjemahan lain), lalu kalimatnya. Teks bertoken ({1}) maupun berkode game sama saja."""
    k = k or KEPALA
    n = nama or kepala_dialog(asli, k)
    if not n or not (tl or "").strip() or tl.strip() == asli.strip():
        return tl
    awal, sisa_asli = lepas_baris_kode(asli)
    if not awal and nama:                                      # '@1' yang sudah jadi token saat dikirim ke AI: '{1}\\nNama\\n...'
        m = re.match(r"\{\d+\}[ \t]*\n", asli)
        if m and "\n" in asli[m.end():] and _polos_kepala(asli[m.end():].split("\n", 1)[0]) == n:
            awal, sisa_asli = m.group(0), asli[m.end():]
    if awal:
        if not tl.startswith(awal):
            return tl                                          # kodenya hilang/berpindah: urusan pemeriksa kode
        return awal + pulihkan_kepala(sisa_asli, tl[len(awal):], n, k)
    b_asli, isi_asli = asli.split("\n", 1)
    tulis = k["tl"].get(n) or n
    varian = sorted({n, tulis}, key=len, reverse=True)
    b1, _, sisa = tl.lstrip("\n").partition("\n")
    p1 = re.sub(r"\s*[:：]$", "", _polos_kepala(b1))
    kode_nama = bool(_RE_KEPALA_KODE.fullmatch(_inti_nama(n)))
    if sisa.strip() and (_inti_nama(p1).lower() in {_inti_nama(v).lower() for v in varian} or (kode_nama and not p1)):
        return tl                                              # sudah di baris sendiri
    if sisa.strip() and not kode_nama and calon_kepala(tl) and k["nama"].get(n, 0) < 10 and len(p1.split()) <= 3 \
            and len(tl.split("\n")) >= len(asli.split("\n")):
        return tl                                              # nama yang jarang dipakai diterjemahkan dengan kata lain: biarkan
    if sisa.strip() and not kode_nama and _nama_kata_lain(tl, n, k) and _polos_kepala(isi_asli.split("\n", 1)[0]) != p1:
        return tl                                              # jangan sampai namanya dobel
    # bungkus nama: kode/token di kiri dan kanannya di baris asli
    letak = b_asli.find(n)
    token_nama = re.fullmatch(r"(?:\{\d+\})+", b_asli.strip()) if letak < 0 else None      # \\F[m1_c]\\n[2] -> '{1}{2}'
    if letak < 0 and not token_nama:
        return tl
    kepala = b_asli if token_nama else b_asli[:letak] + tulis + b_asli[letak + len(n):]
    t = tl.lstrip()
    # nama disambung di baris yang sama: 'Mashiro: Hai', '{1} Hai', atau 'Mashiro Hai' bila kalimat aslinya tidak menyebut nama itu
    inti = b_asli.strip() if token_nama else None
    for v in ([inti] if inti else varian):
        depan = re.escape(b_asli[:letak].strip()) if letak > 0 else ""
        blk = re.escape(re.sub(r"\s*\[r\]\s*$", "", b_asli[letak + len(n):], flags=re.I).strip()) if letak >= 0 else ""
        blk += r"(?:\s*\[r\])?" if re.search(r"\[r\]\s*$", b_asli, re.I) else ""      # KAG: AI boleh membuang [r] saat menyambung
        m = re.match(r"\s*" + (f"(?:{depan})?" if depan else "") + re.escape(v) + (f"\\s*(?:{blk})?" if blk else "") + r"([ \t]*[:：][ \t]*|[ \t]+|\n|(?=[\"'“‘「『(（]))(?=\S)", t)
        # 'Mashiro "Jago masak"...' : kutip/kurung tepat sesudah nama = awal ucapan, walau kalimatnya juga menyebut nama itu
        ucap = m and _RE_BUKA_UCAP.match(t[m.end():]) and not RE_KODE_WARNA.sub("", _RE_TOKEN_KEPALA.sub("", isi_asli)).lstrip().startswith(v)
        if m and (":" in m.group(1) or "：" in m.group(1) or "\n" in m.group(1) or v not in isi_asli or ucap):
            return kepala.rstrip(" \t") + "\n" + t[m.end():]
    if token_nama or kode_nama:
        return tl                                              # kodenya hilang: urusan pemeriksa kode
    for kd in re.findall(r"\{\d+\}|\\[A-Za-z]+\[[^\]]*\]|\\[{}]", b_asli):      # kodenya tersisa di depan tanpa namanya
        if t.startswith(kd) and isi_asli.count(kd) < t.count(kd):
            t = t[len(kd):].lstrip()
    return kepala.rstrip(" \t") + "\n" + t


_RE_BUKA_UCAP = re.compile(r"[\"'“‘「『(（]")
_RE_UCAP_SEBARIS = re.compile(r"((?:\\[A-Za-z]+\[[^\]]*\]|\\[{}])*)([^\s\"'“‘「『(（\\][^\n\"“‘「『(（\\]*?)((?:\\[A-Za-z]+\[[^\]]*\]|\\[{}])*)"
                              r"[ \t\u3000]+(?=([\"'“‘「『(（]))")
_TUTUP_UCAP = {'"': '"', "'": "'", "“": "”", "‘": "’", "「": "」", "『": "』", "(": ")", "（": "）"}


def pisah_sebaris(asli, tl, k=None):
    """Aslinya sendiri menulis 'Mashiro "Good at cooking"...' sebaris, padahal di game ini nama selalu di barisnya sendiri:
    nama di terjemahan dipindah ke baris sendiri. Hanya untuk nama yang dikenal (dipakai >= 3 kali) yang langsung diikuti
    kutip/kurung pembuka; 'Robert "Si Besi" Smith' (kutip lalu sambungan kalimat) tidak disentuh."""
    k = k or KEPALA
    m, t = _RE_UCAP_SEBARIS.match(asli or ""), _RE_UCAP_SEBARIS.match(tl or "")
    if not m or not t or k["nama"].get(m.group(2), 0) < 3 \
            or t.group(2).lower() not in {m.group(2).lower(), (k["tl"].get(m.group(2)) or "").lower()}:
        return tl
    sisa = asli[m.end():]
    akhir = sisa.find(_TUTUP_UCAP[m.group(4)], 1)
    if akhir > 0 and re.match(r"\s*\w", sisa[akhir + 1:]):
        return tl
    return tl[:t.end(3)] + "\n" + tl[t.end():]


_RE_LIAR_TUTUP = re.compile(r"(?<=[)\]）］】」』”\"])[A-Za-z]{1,2}(?=\s*$)")
_RE_LIAR_SERU = re.compile(r"(?<=[!?！？。])[A-Za-z](?=\s*$)")


def buang_ekor_liar(asli, tl):
    """Huruf yang menempel sesudah tanda penutup ('...sedikit...)k') padahal aslinya selesai di tanda penutup: sisa balasan AI."""
    o, t = (asli or "").rstrip(), (tl or "").rstrip()
    if len(t) < 3 or not o or o[-1].isalnum() or not t[-1].isascii() or not t[-1].isalpha():
        return tl
    for r in (_RE_LIAR_TUTUP, _RE_LIAR_SERU):
        m = r.search(t)
        if m and not re.search(r"\\[A-Za-z]{1,3}$", t) and not r.search(o):
            if r is _RE_LIAR_TUTUP and t[m.start() - 1] in "]\"" and o[-1] != t[m.start() - 1]:
                continue                                       # \\N[1]k / "kata"ku: bagian dari kalimat
            return t[:m.start()]
    return tl


def _buang_nama_dobel(e, t):
    """'Shopkeeper\\nPemilik Toko\\n...': nama yang dulu ditambahkan aplikasi di atas nama yang sudah diterjemahkan dengan kata
    lain. Hanya bila riwayat baris ini membuktikannya (teks sebelumnya dimulai dari baris kedua yang sekarang)."""
    b1, _, sisa = t.partition("\n")
    n = kepala_dialog(e.get("original") or "")
    if n and calon_kepala(sisa, _KEPALA_MAKS + 8) and _polos_kepala(b1) in (n, KEPALA["tl"].get(n)) \
            and any(str((r or {}).get("t") or "").partition("\n")[0] == sisa.partition("\n")[0] for r in e.get("riwayat") or []):
        return sisa
    return t


def rapikan_nama_dan_ekor(entries, nama=(), istilah=None):
    """Perbaiki terjemahan yang sudah ada tanpa AI: baris nama yang hilang/tersambung dan huruf liar di ujung. Kata-kata
    suntingan manual dan baris yang sudah disetujui tidak disentuh; di sana nama yang tersambung hanya dipindah ke barisnya
    sendiri (isinya sama, cuma baris barunya kembali). -> (jumlah nama, jumlah ekor)"""
    if istilah is None:
        istilah = globals().get("ISTILAH") or ()
    kenali_kepala(entries, nama, istilah)
    n_nama = n_ekor = 0
    for e in entries:
        t, o = e.get("translation") or "", e.get("original") or ""
        if not t.strip() or t.strip() == o.strip() or e.get("tanda") == "kunci":
            continue
        pasti = e.get("sumber") == "manual" or e.get("tanda") == "ok"
        if pasti:
            if e.get("kind") == "dialog":
                c = pisah_sebaris(o, pulihkan_kepala(o, t) if "\n" in o else t)
                if c != t and _RE_PINDAH_BARIS.sub("", c) == _RE_PINDAH_BARIS.sub("", t):
                    n_nama += 1
                    e["translation"] = c
                    catat_riwayat(e, t, e.get("sumber"))
            continue
        b = buang_ekor_liar(o, t)
        n_ekor += b != t
        if e.get("kind") == "dialog" and _buang_nama_dobel(e, b) != b:
            b = _buang_nama_dobel(e, b)
            n_nama += 1
        elif e.get("kind") == "dialog":
            c = pisah_sebaris(o, pulihkan_kepala(o, b) if "\n" in o else b)
            n_nama += c != b
            b = c
        if b != t:
            e["translation"] = b
            catat_riwayat(e, t, e.get("sumber"))
    return n_nama, n_ekor


def rapikan_nama_game(pr, entries):
    """rapikan_nama_dan_ekor dengan nama tokoh & istilah game ini. -> jumlah baris yang berubah (pemanggil menyimpan)."""
    try:
        a, b = rapikan_nama_dan_ekor(entries, NAMA_KUNCI_PENUH, baca_istilah(pr))
    except (TypeError, ValueError, KeyError, AttributeError):
        catat_galat_diam()
        return 0
    if a:
        print(f"[Info] {a} dialog yang kehilangan nama di baris pertama dipulihkan (tanpa AI).")
    if b:
        print(f"[Info] {b} terjemahan dengan huruf liar di ujungnya dirapikan (tanpa AI).")
    return a + b


def pisah_kepala(asli, tl, k=None):
    """-> (baris awal yang harus tetap sendirian, sisanya). Baris awal = nama pembicara (dan baris kode '@1' Wolf RPG), atau ''.
    Dipakai semua pembungkus baris: nama tidak boleh ikut disatukan dengan kalimatnya."""
    asli, tl = asli or "", tl or ""
    awal = lepas_baris_kode(asli)[0]
    awal_tl, isi = lepas_baris_kode(tl)
    if bool(awal) != bool(awal_tl):
        awal_tl, isi = "", tl
    if "\n" in isi and (kepala_dialog(asli, k) or pisah_sebaris(asli, isi.replace("\n", " ", 1), k) == isi):
        b1, sisa = isi.split("\n", 1)
        if sisa.strip() and kolom_teks(_polos_kepala(b1)) <= _KEPALA_MAKS + 8:
            return awal_tl + b1.rstrip(), sisa
    return (awal_tl.rstrip("\n"), isi) if awal_tl and isi.strip() else ("", tl)


def kepala_game(entries):
    """hitung_kepala dengan nama tokoh & istilah yang sedang berlaku, tanpa mengubah KEPALA (mengukur kotak, pratinjau)."""
    return hitung_kepala(entries, globals().get("NAMA_KUNCI_PENUH") or (), globals().get("ISTILAH") or ())


def tanpa_kepala(asli, k):
    """Kalimatnya saja: baris nama / baris kode di awal bukan acuan lebar kotak dialog."""
    teks = lepas_baris_kode(asli)[1]
    return teks.split("\n", 1)[1] if kepala_dialog(teks, k) else teks


def bungkus_dialog(e, tl, lebar):
    """bungkus() yang menjaga nama di baris pertama tetap sendirian. -> (teks, baris nama atau '')"""
    b1, isi = pisah_kepala(e.get("original"), tl)
    return (b1 + "\n" + bungkus(isi, lebar), b1) if b1 else (bungkus(tl, lebar), "")


def kotak_dialog(e, tl, lebar, maks):
    """Dialog dibungkus lalu dibagi per kotak pesan; nama di baris pertama diulang di kotak lanjutannya. -> [[baris]]"""
    t, kepala = bungkus_dialog(e, tl, lebar)
    baris = t.split("\n")
    if not kepala or maks < 2:
        return pecah_kotak(baris, maks)
    return [[kepala] + k for k in pecah_kotak(baris[1:], maks - 1 if maks > 0 else maks)]
