# Bagian dari penerjemah.py (baris_nama). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# NAMA DI BARIS PERTAMA DIALOG ("Mashiro" lalu pindah baris, atau \N[1] sendirian) + HURUF LIAR DI UJUNG
# ==========================================================
# Banyak game RPG Maker menulis nama pembicara sebagai baris pertama teksnya, tanpa kotak nama. AI sering membuangnya
# karena mengira itu hanya keterangan, dan Inject dulu menyatukannya dengan kalimat saat membungkus baris.
_RE_TOKEN_KEPALA = re.compile(r"\{\d+\}")
_RE_KEPALA_KODE = re.compile(r"\\[NnPp]\[\d+\]")
_RE_PUNK_KEPALA = re.compile(r"[。、！!,，…「」『』“”\"()（）~～♪♥=<>|/\\]|[.:：;]\s*$|\.\.|[?？](?![?？]*$)")
_RE_KEPALA_LATIN = re.compile(r"[A-ZÀ-Þ0-9][\w'’.&-]*(?: (?:(?:of|the|and|no|de|la|von|van|di|da|#\d+)\b|[A-ZÀ-Þ0-9#][\w'’.&-]*)){0,3}")
_KEPALA_MAKS = 24
_BUKAN_NAMA = set("yes no and but so then well oh ah ok okay hey hi hello what why how who when where now here there this that "
                  "it i you he she they we my your his her our their the a an if or as in on at to for from with not just all "
                  "please thanks sorry good very really maybe because after before even still also let lets let's i'm i'll it's "
                  "ya tidak dan tapi lalu hei oke apa kenapa itu ini aku kamu dia kami kita "
                  "そして でも だから それで しかし あの えっと はい いいえ うん では じゃあ ところで".split())
KEPALA = {"nama": {}, "tl": {}}          # nama yang dikenal di game terakhir -> jumlah pemakaian; nama -> tulisan di terjemahan


def _polos_kepala(b):
    """Baris pertama tanpa kode warna/ukuran dan token; \\N[1] sendirian tetap."""
    b = _RE_TOKEN_KEPALA.sub("", b or "").strip()
    if _RE_KEPALA_KODE.fullmatch(re.sub(r"\\[Cc]\[\d+\]", "", b).strip()):
        return re.sub(r"\\[Cc]\[\d+\]", "", b).strip()
    return RE_KODE_WARNA.sub("", b).strip()


def calon_kepala(teks):
    """Nama di baris pertama bila bentuknya memungkinkan (pendek, tanpa tanda baca, ada kalimat sesudahnya), selain itu ''."""
    if "\n" not in (teks or ""):
        return ""
    b1, sisa = teks.split("\n", 1)
    if not sisa.strip():
        return ""
    n = _polos_kepala(b1)
    if _RE_KEPALA_KODE.fullmatch(n):
        return n
    n = re.sub(r"\s*[:：]$", "", n)
    if not n or kolom_teks(n) > _KEPALA_MAKS or _RE_PUNK_KEPALA.search(n) or n.lower() in _BUKAN_NAMA:
        return ""
    return n if re.search(r"\w", n) or re.fullmatch(r"[?？]{2,}", n) else ""


def _sambungan(teks):
    """Baris sesudahnya huruf kecil: kalimat yang terpotong pindah baris, bukan nama + ucapan."""
    return bool(re.match(r"[a-zß-ÿ]", RE_KODE_WARNA.sub("", _RE_TOKEN_KEPALA.sub("", teks.split("\n", 1)[1])).lstrip()))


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
            s.add(o.split("\n", 1)[1].strip())
        sambung[n] += _sambungan(o)
        t = e.get("translation") or ""
        if t.strip() and t.strip() != o.strip():
            ada_tl[n] += 1
            k = calon_kepala(t)
            if k:
                tl_hit.setdefault(n, Counter())[k] += 1
    banyak = sum(k for n, k in dipakai.items() if k >= 3)
    out, peta = {}, {}
    ist = {a: t for a, t in istilah or () if t}
    for n, k in dipakai.items():
        hit = tl_hit.get(n) or Counter()
        tetap = sum(hit.values())
        if _RE_KEPALA_KODE.fullmatch(n):
            pass
        elif n in tahu or n in ist:
            if sambung[n] > 0.5 * k:
                continue
        else:
            if k < 3 or len(isi[n]) < 3 or sambung[n] > 0.1 * k or banyak < 0.05 * n_dialog:
                continue
            if not (JP.search(n) or HANGUL.search(n) or _RE_KEPALA_LATIN.fullmatch(n) or re.fullmatch(r"[?？]{2,}", n)):
                continue
            if ada_tl[n] >= 3 and tetap < 0.5 * ada_tl[n]:        # terjemahan lain tidak memperlakukannya sebagai nama
                continue
        out[n] = k
        if _RE_KEPALA_KODE.fullmatch(n):
            peta[n] = n
        else:
            t, m = hit.most_common(1)[0] if hit else ("", 0)
            peta[n] = ist.get(n) or (t if t and (m >= 2 or n not in tahu) else n)
    return {"nama": out, "tl": peta}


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


def pulihkan_kepala(asli, tl, nama=None, k=None):
    """Terjemahan yang kehilangan baris nama, atau menyambungnya dengan kalimat, dikembalikan ke bentuk aslinya: nama di baris
    pertama (ditulis seperti di terjemahan lain), lalu kalimatnya. Teks bertoken ({1}) maupun berkode game sama saja."""
    k = k or KEPALA
    n = nama or kepala_dialog(asli, k)
    if not n or not (tl or "").strip() or tl.strip() == asli.strip():
        return tl
    b_asli, isi_asli = asli.split("\n", 1)
    tulis = k["tl"].get(n) or n
    varian = sorted({n, tulis}, key=len, reverse=True)
    b1, _, sisa = tl.lstrip("\n").partition("\n")
    p1 = re.sub(r"\s*[:：]$", "", _polos_kepala(b1))
    kode_nama = bool(_RE_KEPALA_KODE.fullmatch(n))
    if sisa.strip() and (p1.lower() in {v.lower() for v in varian} or (kode_nama and not p1)):
        return tl                                              # sudah di baris sendiri
    if sisa.strip() and not kode_nama and calon_kepala(tl) and k["nama"].get(n, 0) < 10 and len(p1.split()) <= 3 \
            and len(tl.split("\n")) >= len(asli.split("\n")):
        return tl                                              # nama yang jarang dipakai diterjemahkan dengan kata lain: biarkan
    # bungkus nama: kode/token di kiri dan kanannya di baris asli
    letak = b_asli.find(n)
    token_nama = _RE_TOKEN_KEPALA.fullmatch(b_asli.strip()) if letak < 0 else None
    if letak < 0 and not token_nama:
        return tl
    kepala = b_asli if token_nama else b_asli[:letak] + tulis + b_asli[letak + len(n):]
    t = tl.lstrip()
    # nama disambung di baris yang sama: 'Mashiro: Hai', '{1} Hai', atau 'Mashiro Hai' bila kalimat aslinya tidak menyebut nama itu
    inti = b_asli.strip() if token_nama else None
    for v in ([inti] if inti else varian):
        depan = re.escape(b_asli[:letak].strip()) if letak > 0 else ""
        blk = re.escape(b_asli[letak + len(n):].strip()) if letak >= 0 else ""
        m = re.match(r"\s*" + (f"(?:{depan})?" if depan else "") + re.escape(v) + (f"\\s*(?:{blk})?" if blk else "") + r"([ \t]*[:：][ \t]*|[ \t]+|\n)(?=\S)", t)
        if m and (":" in m.group(1) or "：" in m.group(1) or "\n" in m.group(1) or v not in isi_asli):
            return kepala.rstrip(" \t") + "\n" + t[m.end():]
    if token_nama or kode_nama:
        return tl                                              # kodenya hilang: urusan pemeriksa kode
    for kd in re.findall(r"\{\d+\}|\\[A-Za-z]+\[[^\]]*\]|\\[{}]", b_asli):      # kodenya tersisa di depan tanpa namanya
        if t.startswith(kd) and isi_asli.count(kd) < t.count(kd):
            t = t[len(kd):].lstrip()
    return kepala.rstrip(" \t") + "\n" + t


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


def rapikan_nama_dan_ekor(entries, nama=(), istilah=None):
    """Perbaiki terjemahan yang sudah ada tanpa AI: baris nama yang hilang/tersambung dan huruf liar di ujung. Suntingan manual
    dan baris yang sudah disetujui tidak disentuh. -> (jumlah nama, jumlah ekor)"""
    if istilah is None:
        istilah = globals().get("ISTILAH") or ()
    kenali_kepala(entries, nama, istilah)
    n_nama = n_ekor = 0
    for e in entries:
        t, o = e.get("translation") or "", e.get("original") or ""
        if not t.strip() or t.strip() == o.strip() or e.get("sumber") == "manual" or e.get("tanda") in ("ok", "kunci"):
            continue
        b = buang_ekor_liar(o, t)
        n_ekor += b != t
        if e.get("kind") == "dialog" and "\n" in o:
            c = pulihkan_kepala(o, b)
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


def bungkus_dialog(e, tl, lebar):
    """bungkus() yang menjaga nama di baris pertama tetap sendirian. -> (teks, baris nama atau '')"""
    if kepala_dialog(e.get("original") or "") and "\n" in tl:
        b1, isi = tl.split("\n", 1)
        if isi.strip() and kolom_teks(_polos_kepala(b1)) <= _KEPALA_MAKS + 8:
            return b1.rstrip() + "\n" + bungkus(isi, lebar), b1.rstrip()
    return bungkus(tl, lebar), ""


def kotak_dialog(e, tl, lebar, maks):
    """Dialog dibungkus lalu dibagi per kotak pesan; nama di baris pertama diulang di kotak lanjutannya. -> [[baris]]"""
    t, kepala = bungkus_dialog(e, tl, lebar)
    baris = t.split("\n")
    if not kepala or maks < 2:
        return pecah_kotak(baris, maks)
    return [[kepala] + k for k in pecah_kotak(baris[1:], maks - 1 if maks > 0 else maks)]
