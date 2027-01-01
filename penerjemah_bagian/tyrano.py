# Bagian dari penerjemah.py (tyrano). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# TYRANOSCRIPT
# ==========================================================
TAG_ATTR = {"glink": ("text",), "ptext": ("text",), "mtext": ("text",), "chara_new": ("jname",), "dialog": ("text", "label_ok", "label_cancel"), "button": ("hint",),
            "dialog_config_ok": ("text",), "dialog_config_cancel": ("text",)}
# Isi tag: cara ketat (kutipan berpasangan) dulu; bila kutipnya ganjil (mis. exp="obj[0].Destruction()"" di game
# KiriKiri), cara longgar: kutip dianggap huruf biasa, kurung siku bersarang satu tingkat tetap dikenali. Tanpa cara
# longgar, [0] di dalamnya dianggap tag dan sisa perintah ikut diambil sebagai kalimat.
_ISI_TAG = r"""(?:[^\[\]\n"']|"[^"\n]*"|'[^'\n]*'|\[[^\[\]\n]*\])*|(?:[^\[\]\n]|\[[^\[\]\n]*\])*"""
# spasi/tab sesudah "[" boleh: sebagian game KiriKiri menulis [ playbgm ...] / [ 待ち time=1000]; dulu baris seperti itu
# tidak dikenali sebagai tag, jadi baris perintah (makro BGM, efek layar) ikut diambil sebagai kalimat
RE_TAG = re.compile(r"\[[ \t]*(\w+)(" + _ISI_TAG + r")\]")
_KAG_GAME = {"tag": {}, "banding": set(), "tampil": set()}         # diisi kag_siapkan (kag_isi.py)
RE_TAG_AT = re.compile(r"^(\s*@)(\w+)(.*)$")
RE_AKHIR_P = re.compile(r"\[[ \t]*p(\s[^\]]*)?\]\s*$")
RE_TUTUP_SCRIPT = re.compile(r"\[(?:endscript|/iscript)\]|^@(?:endscript|/iscript)", re.I)
RE_TUTUP_HTML = re.compile(r"\[(?:endhtml|/html)\]|^@(?:endhtml|/html)", re.I)
_RE_ATTR_CACHE = {}


def RE_ATTR(a):
    """Regex atribut a="..." (di-cache: dulu di-compile ulang di setiap iterasi)."""
    r = _RE_ATTR_CACHE.get(a)
    if r is None:
        r = _RE_ATTR_CACHE[a] = re.compile(r"(\b%s\s*=\s*)([\"'])(.*?)\2" % a)
    return r


def tag_attr_efektif():
    """TAG_ATTR bawaan + tambahan pengguna (pengaturan 'tyrano_tag_ekstra': {"tag": ["atribut", ...]})."""
    t = dict(TAG_ATTR)
    for k, v in (SET.get("tyrano_tag_ekstra") or {}).items():
        t[str(k).lower()] = tuple(v) if isinstance(v, (list, tuple)) else (str(v),)
    for k, v in (SET.get("asisten_tag_teks") or {}).items():       # tag/macro buatan game yang dikenali Asisten
        t[k] = tuple(dict.fromkeys(t.get(k, ()) + tuple(v)))
    for k, v in _KAG_GAME["tag"].items():                          # atribut macro yang isinya ditampilkan (kag_isi.py)
        t[k] = tuple(dict.fromkeys(t.get(k, ()) + tuple(v)))
    return t


_RE_ATTR_POLOS = {}


def RE_ATTR_POLOS(a):
    """Atribut tanpa kutip: text=はい (sah di KAG). Hanya dipakai untuk tag yang dikenali Asisten."""
    r = _RE_ATTR_POLOS.get(a)
    if r is None:
        r = _RE_ATTR_POLOS[a] = re.compile(r"(\b%s\s*=\s*)([^\s\"'&%%\]\[=][^\s\"'\]\[=]*)(?=\s|$)" % re.escape(a))
    return r


def attr_teks_ks(nama_tag, a, isi):
    """Isi atribut a di satu tag -> [(k, nilai)]; k angka = berkutip, 'p0' = tanpa kutip (khusus tag dari Asisten)."""
    out = [(str(k), m.group(3)) for k, m in enumerate(RE_ATTR(a).finditer(isi))]
    if a in (SET.get("asisten_tag_teks") or {}).get(nama_tag, ()) or a in _KAG_GAME["tag"].get(nama_tag, ()):
        out += [(f"p{k}", m.group(2)) for k, m in enumerate(RE_ATTR_POLOS(a).finditer(isi))]
    return out


def tag_di_baris(b):
    """[(nama_tag, isi_atribut)] untuk bentuk [tag ...] maupun baris '@tag ...' (setara di TyranoScript)."""
    m = RE_TAG_AT.match(b)
    if m:
        return [(m.group(2).lower(), m.group(3))]
    return [(tm.group(1).lower(), tm.group(2)) for tm in RE_TAG.finditer(b)]


def _nilai_layak(v):
    """Nilai atribut yang layak diterjemahkan: ada huruf, dan bukan ekspresi (&...) / makro (%...)."""
    return bool(HURUF.search(v)) and not v.lstrip().startswith(("&", "%"))


def _ambil_chara_name(isi_tag):
    """Nilai name= pada chara_new, termasuk yang berspasi (name="Akari Koto")."""
    for pola in (r'\bname\s*=\s*"([^"]*)"', r"\bname\s*=\s*'([^']*)'", r"\bname\s*=\s*([^\s\]]+)"):
        m = re.search(pola, isi_tag)
        if m:
            return m.group(1)
    return None


def tyrano_files(pr):
    data = ci(pr.root, "data")
    sc = ci(data, "scenario") if data else None
    hasil = []
    if sc:
        for r, _, fs in os.walk(sc):
            for f in sorted(fs):
                if f.lower().endswith(".ks"):
                    hasil.append(os.path.join(r, f))
    if data and SET.get("asisten_ks_luar"):              # resep Asisten: skrip cerita di luar data/scenario
        for r, ds, fs in os.walk(data):
            if sc and os.path.abspath(r).startswith(os.path.abspath(sc)):
                continue
            hasil += [os.path.join(r, f) for f in sorted(fs) if f.lower().endswith(".ks")]
    return sorted(hasil)


def _bisa_utf8(b):
    try:
        b.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def deteksi_enc(raw):
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8", b"\xef\xbb\xbf"
    if raw.startswith(b"\xff\xfe"):
        return "utf-16-le", b"\xff\xfe"
    if raw.startswith(b"\xfe\xff"):
        return "utf-16-be", b"\xfe\xff"
    try:
        raw.decode("utf-8")
        return "utf-8", b""
    except UnicodeDecodeError:
        pass
    # satu-dua byte rusak tidak boleh membuat seluruh berkas dianggap Shift-JIS (jadi mojibake):
    # nilai hanya baris ber-non-ASCII (baris ASCII selalu 'valid' di keduanya)
    na = [b for b in raw.split(b"\n") if any(c >= 0x80 for c in b)]
    rusak = sum(1 for b in na if not _bisa_utf8(b))
    if na and rusak <= max(1, int(0.05 * len(na))) and len(na) - rusak >= 4 * rusak:
        return "utf-8", b""
    return enc_vn(), b""


_PERINGATAN_KS = set()


def _peringatan_sekali(kunci, pesan):
    if kunci not in _PERINGATAN_KS:
        _PERINGATAN_KS.add(kunci)
        print(pesan)


def baca_ks(path):
    """-> (daftar baris, meta=(encoding, bom), gaya baris baru). Mendukung UTF-8, UTF-16 dan Shift-JIS."""
    raw = kiri_buka_teks(_baca(path, "rb"))       # teks tersamar FE FE -> UTF-16 polos (ditulis polos saat Inject)
    enc, bom = deteksi_enc(raw)
    teks = raw[len(bom):].decode(enc, errors="replace")
    ada_crlf = "\r\n" in teks
    if ada_crlf and "\n" in teks.replace("\r\n", ""):
        _peringatan_sekali(("nl", path), f"  [!] {os.path.basename(path)}: akhir baris campuran (CRLF & LF); akan diseragamkan saat Inject")
    if enc == "utf-8" and "\ufffd" in teks and b"\xef\xbf\xbd" not in raw:
        _peringatan_sekali(("rusak", path), f"  [!] {os.path.basename(path)}: ada byte UTF-8 rusak (dibaca sebagai '?'); sisa berkas tetap UTF-8")
    nl = "\r\n" if ada_crlf else "\n"
    return teks.replace("\r\n", "\n").split("\n"), (enc, bom), nl


def _tak_bisa_encode(teks, enc):
    jumlah = 0
    for ch in set(teks):
        if ord(ch) < 128:
            continue
        try:
            ch.encode(enc)
        except UnicodeEncodeError:
            jumlah += teks.count(ch)
    return jumlah


def tulis_ks(path, baris, meta, nl):
    enc, bom = meta
    teks = nl.join(baris)
    if enc not in ("utf-8", "utf-16-le", "utf-16-be"):
        hilang = _tak_bisa_encode(teks, enc)
        if hilang:
            print(f"  [!] {os.path.basename(path)}: {hilang} karakter tidak ada di {enc} (mis. emoji) dan akan menjadi '?'. "
                  f"Hindari karakter itu di terjemahan.")
    with open(path, "wb") as f:
        f.write(bom + teks.encode(enc, errors="replace"))


# Sisa baris (setelah tag dibuang) yang berupa potongan perintah/skrip, bukan kalimat: obj.Fungsi(), a[0], exp="..",
# ..."] (ekor tag yang rusak). Hanya bila tidak ada huruf Jepang/CJK dan tidak tampak seperti kalimat biasa.
_RE_SISA_KODE = re.compile(r"""\w\.\w+\s*\(|\w\[\d+\]|\b[A-Za-z_]\w*\s*=\s*["'\w&%]|["']\s*\]\s*$|^\s*\]|\(\s*\)\s*;""")
_RE_KATA_KALIMAT = re.compile(r"(?<![\w.])[A-Za-z][a-z']+(?![\w.(])")
# KAG/KiriKiri: tag yang menutup satu pesan (pindah halaman / kotak pesan dibersihkan)
RE_AKHIR_PESAN_KAG = re.compile(r"\[[ \t]*(?:p|pg|np|pcm|cm|er|ct)(?:\s[^\]]*)?\]\s*$", re.I)
_RE_AKHIR_KALIMAT_KAG = re.compile(r"[。．！？!?」』）)…―～♪]\s*$")


def sisa_kode_ks(sisa):
    """True bila sisa baris .ks (tanpa tag) adalah potongan kode/perintah, bukan teks yang tampil ke pemain."""
    t = sisa.strip()
    if not t or JP.search(t) or re.search(r"[\u3400-\u9fff\uac00-\ud7af]", t):
        return False
    if not _RE_SISA_KODE.search(t):
        return False
    return len(_RE_KATA_KALIMAT.findall(t)) < 3


def teks_baris_ks(b):
    """Bagian baris .ks yang tampil ke pemain (tag dibuang), atau '' bila baris itu hanya tag/kode."""
    t = RE_TAG.sub("", b.strip())
    if not HURUF.search(t) or sisa_kode_ks(t):
        return ""
    return t


def klasifikasi_ks(baris, hash_nama=True, tag_attr=None, kag=False):
    """Menghasilkan daftar item: ('teks', a, b) | ('nama', i) | ('attr', i, tag, attr, k).
    kag=True (KiriKiri): satu pesan berakhir di [p]/[pg]/[np]/[cm]/[er]; tanpa itu, kelompok dipotong di akhir
    kalimat setelah 8 baris (paling banyak 16), bukan di tengah kalimat."""
    tag_attr = tag_attr_efektif() if tag_attr is None else tag_attr
    item = []
    in_script = in_html = in_komen = False
    grup = []

    def flush():
        if grup:
            item.append(("teks", grup[0], grup[-1]))
            grup.clear()

    def atribut(i, raw):
        hitung = {}
        for nama_tag, isi in tag_di_baris(raw):
            for a in tag_attr.get(nama_tag, ()):
                for kk, v in attr_teks_ks(nama_tag, a, isi):
                    polos = kk.startswith("p")
                    k = hitung.get((nama_tag, a, polos), 0)
                    hitung[(nama_tag, a, polos)] = k + 1
                    if _nilai_layak(v) and (not polos or kuat_teks(v)) and v not in _KAG_GAME["banding"]:
                        item.append(("attr", i, nama_tag, a, f"p{k}" if polos else k))

    for i, raw in enumerate(baris):
        s = raw.strip()
        low = s.lower()
        if in_komen:
            if "*/" in s:
                in_komen = False
            continue
        if s.startswith("/*"):
            flush()
            in_komen = "*/" not in s
            continue
        if in_script:
            if RE_TUTUP_SCRIPT.search(low):
                in_script = False
            continue
        if in_html:
            if RE_TUTUP_HTML.search(low):
                in_html = False
            continue
        if "[iscript]" in low or low.startswith("@iscript"):
            flush()
            in_script = not RE_TUTUP_SCRIPT.search(low)
            continue
        if "[html" in low or low.startswith("@html"):
            flush()
            in_html = not RE_TUTUP_HTML.search(low)
            continue
        if not s or s.startswith((";", "*")):
            flush()
            continue
        if s.startswith("@"):
            flush()
            atribut(i, raw)              # @glink/@ptext/... setara dengan [glink]/[ptext]/...
            continue
        if s.startswith("#") and hash_nama:
            flush()
            if _nilai_layak(s[1:]):
                item.append(("nama", i))
            continue
        tanpa_tag = teks_baris_ks(s)
        atribut(i, raw)
        if tanpa_tag:
            grup.append(i)
            if kag:
                if (RE_AKHIR_PESAN_KAG.search(s) or len(grup) >= 16 or
                        (len(grup) >= 8 and _RE_AKHIR_KALIMAT_KAG.search(RE_TAG.sub("", s)))):
                    flush()
            elif RE_AKHIR_P.search(s) or len(grup) >= 8:
                flush()
        else:
            flush()
    flush()
    return item


RE_PEM_KS = re.compile(r"""\[(?:chara_ptext|nm|name|ns|cn|speaker|talk)\s+(?:[^\]]*?\s)?(?:name|t|text|n|chara)\s*=\s*["']?([^"'\]\s]+)""", re.I)
RE_PEM_KS_AT = re.compile(r"""^@(?:chara_ptext|nm|name|ns|cn|speaker|talk)\s+(?:.*?\s)?(?:name|t|text|n|chara)\s*=\s*["']?([^"'\s]+)""", re.I)
# KiriKiri: nama di awal baris teks, 【アリス】「…」 / ［アリス］, atau makro bernama tokoh tanpa atribut: [アリス]「…」
RE_PEM_KURUNG = re.compile(r"^(?:\[[^\]]*\])*\s*[【［]([^】］\n]{1,16})[】］]")
RE_PEM_TAG_NAMA = re.compile(r"^\s*\[([\u3040-\u30ff\u3400-\u9fff][\w\u3040-\u30ff\u3400-\u9fff]{0,11})\]")


def label_per_baris(baris):
    """Label adegan (*nama_label) yang berlaku di tiap baris .ks -> judul grup di file bagian."""
    out, cur = [], "(awal)"
    for raw in baris:
        s_ = raw.strip()
        if s_.startswith("*") and len(s_) > 1:
            cur = s_.split("|")[0]
        out.append(cur)
    return out


def pembicara_per_baris(baris):
    """Nama pembicara yang berlaku di tiap baris .ks: '#Nama' / '#Nama:ekspresi' (Tyrano), [chara_ptext name=..],
    [nm t=..] / @nm (KAG). '#' kosong = narasi. Hanya metadata untuk AI; teks game tidak diubah."""
    out, cur = [], ""
    for raw in baris:
        s_ = raw.strip()
        if s_.startswith("#"):
            cur = s_[1:].split(":")[0].strip()
        else:
            m = RE_PEM_KS.search(s_) or RE_PEM_KS_AT.match(s_)
            if m:
                cur = m.group(1).strip()
            else:
                m = RE_PEM_KURUNG.match(s_) or RE_PEM_TAG_NAMA.match(s_)
                if m and HURUF.search(m.group(1)):     # hanya untuk baris itu (narasi sesudahnya tanpa pembicara)
                    out.append(m.group(1).strip())
                    continue
        out.append(cur)
    return out


def nilai_attr_baris(b, tag, a, k):
    """Nilai atribut ke-k (urutan di baris; 'p0' = tanpa kutip) pada tag bernama `tag`, atau None."""
    polos = str(k).startswith("p")
    nilai = [v for nt, isi in tag_di_baris(b) if nt == tag for kk, v in attr_teks_ks(nt, a, isi)
             if kk.startswith("p") == polos]
    n = int(str(k).lstrip("p"))
    return nilai[n] if n < len(nilai) else None


def tyrano_ekstrak(pr):
    entries = []
    kunci_chara, nama_polos = set(), {}
    kag_siapkan(pr)
    tag_attr = tag_attr_efektif()
    for p in tyrano_files(pr):                 # satu kali baca per berkas (dulu dua kali)
        nama = pr.rel(p)
        if os.path.basename(p).lower() in ("macro.ks", "config.ks"):
            print(f"  [Info] {os.path.basename(p)} ikut diekstrak; periksa hasilnya, biasanya berisi logika, bukan teks pemain.")
        baris, _, _ = baca_ks(pr.cadangkan(p))
        for b in baris:
            if "chara_new" in b.lower():
                for nt, isi in tag_di_baris(b):
                    if nt == "chara_new":
                        nm = _ambil_chara_name(isi)
                        if nm:
                            kunci_chara.add(nm)
                            if JP.search(nm) and not re.search(r"\bjname\s*=", isi):
                                nama_polos.setdefault(nm, (nama, len(entries)))
        pem = pembicara_per_baris(baris)
        lbl = label_per_baris(baris)
        n0 = len(entries)
        for it in klasifikasi_ks(baris, tag_attr=tag_attr):
            if it[0] == "teks":
                entries.append(entri(nama, f"L{it[1]}-{it[2]}", "\n".join(baris[it[1]:it[2] + 1]), "dialog"))
                if pem[it[1]]:
                    entries[-1]["pembicara"] = pem[it[1]]
            elif it[0] == "nama":
                entries.append(entri(nama, f"L{it[1]}#", re.sub(r":[^:]*$", "", baris[it[1]].strip()[1:]), "nama"))
            else:
                _, i, tag, a, k = it
                # nilai atribut ke-k (urutan global di baris) pada tag bernama `tag`
                nilai = nilai_attr_baris(baris[i], tag, a, k)
                if nilai is not None:
                    entries.append(entri(nama, f"L{i}@{tag}.{a}.{k}", nilai, "atribut"))
        dipakai = {j for it in klasifikasi_ks(baris, tag_attr=tag_attr) if it[0] == "teks" for j in range(it[1], it[2] + 1)}
        entries += [e for _, e in sorted(kag_isi_ekstrak(nama, baris, dipakai), key=lambda x: x[0])]
        for i, b in enumerate(baris):              # tokoh tanpa jname: yang tampil adalah name-nya sendiri
            if nama_polos and "chara_new" in b.lower() and len(tag_di_baris(b)) == 1 and nama_polos.pop(_ambil_chara_name(b), None):
                entries.append(entri(nama, f"J{i}", _ambil_chara_name(b), "nama"))
        for e in entries[n0:]:
            m = re.match(r"[LSEHJ](\d+)", e["path"])
            if m:
                e["grup"] = f"{nama} {lbl[int(m.group(1))]}"
    # nama karakter yang merupakan kunci chara_new tidak boleh diterjemahkan (juga bila diikuti ekspresi: "アリス (kaget)")
    hasil = []
    for e in entries:
        if e.get("kind") == "nama" and e["path"][0] == "L":
            nm = e["original"].split(":")[0].strip()
            if any(nm == k or nm.startswith((k + " ", k + "（", k + "(")) for k in kunci_chara):
                continue
        hasil.append(e)
    return hasil


def ks_terapkan(baris, daftar, lap):
    """Terapkan terjemahan ke daftar baris .ks (TyranoScript / KAG). Mengembalikan baris baru."""
    ganti_grup = {}   # awal -> (akhir, [baris baru])
    ganti_nama = {}
    ganti_attr = {}   # i -> {(tag,attr,k): nilai}
    ganti_isi_kode = {}
    tag_efektif = tag_attr_efektif()
    for e in daftar:
        tl = terjemahan_valid(e, KODE_TYRANO, lap)
        if tl is None:
            continue
        p = e["path"]
        if p[0] in "SEHJ":
            ganti_isi_kode[p] = tl
        elif p.endswith("#"):
            ganti_nama[int(p[1:-1])] = re.sub(r":[^:]*$", "", tl.replace("\n", " ")) if ":" in e["original"] else tl.replace("\n", " ")
        elif "@" in p:
            i, sisa = p[1:].split("@")
            tag, a, k = sisa.split(".")
            ganti_attr.setdefault(int(i), {})[(tag, a, k if k.startswith("p") else int(k))] = tl.replace("\n", " ")
        else:
            a, b = p[1:].split("-")
            if not any(teks_baris_ks(x) for x in e["original"].split("\n")):
                # entri lama dari Ekstrak versi sebelumnya yang isinya hanya tag/perintah ([eval exp=...]):
                # jangan pernah ditulis ke game, perintah engine bisa rusak
                lap.lewati(e, "hanya tag/perintah engine, bukan teks (Ambil teks ulang untuk membersihkannya)")
                continue
            ganti_grup[int(a)] = (int(b), tl.split("\n"))
        lap.dipakai += 1
    if ganti_isi_kode:
        baris = list(baris)
        for p in [x for x in ganti_isi_kode if x[0] == "J"]:
            i, nm = int(p[1:]), ganti_isi_kode.pop(p).replace("\n", " ").replace('"', "'")
            baris[i] = re.sub(r"(chara_new\b)", lambda m: f'{m.group(1)} jname="{nm}"', baris[i], count=1, flags=re.I)
        kag_isi_terapkan(baris, ganti_isi_kode)
    hasil, i = [], 0
    while i < len(baris):
        if i in ganti_grup:
            akhir, baru = ganti_grup[i]
            hasil += baru
            i = akhir + 1
            continue
        b = baris[i]
        if i in ganti_nama:
            asli = b.strip()[1:]
            face = ":" + asli.split(":", 1)[1] if ":" in asli else ""
            b = "#" + ganti_nama[i] + face
        if i in ganti_attr:
            hitung = {}
            peta = ganti_attr[i]

            def ganti_isi(tag, isi, peta=peta, hitung=hitung):
                for a in tag_efektif.get(tag, ()):
                    def sub_attr(am, tag=tag, a=a):
                        k = hitung.get((tag, a), 0)
                        hitung[(tag, a)] = k + 1
                        nilai = peta.get((tag, a, k))
                        if nilai is None:
                            return am.group(0)
                        q = am.group(2)
                        return am.group(1) + q + nilai.replace(q, "") + q
                    isi = RE_ATTR(a).sub(sub_attr, isi)
                    if any(x == tag and y == a and str(z).startswith("p") for x, y, z in peta):
                        def sub_polos(am, tag=tag, a=a):
                            k = hitung.get((tag, a, "p"), 0)
                            hitung[(tag, a, "p")] = k + 1
                            nilai = peta.get((tag, a, f"p{k}"))
                            return am.group(0) if nilai is None else am.group(1) + '"' + nilai.replace('"', "'") + '"'
                        isi = RE_ATTR_POLOS(a).sub(sub_polos, isi)
                return isi
            mm = RE_TAG_AT.match(b)
            if mm:
                b = mm.group(1) + mm.group(2) + ganti_isi(mm.group(2).lower(), mm.group(3))
            else:
                b = RE_TAG.sub(lambda tm: tm.group(0)[:tm.start(1) - tm.start(0)] + tm.group(1) + ganti_isi(tm.group(1).lower(), tm.group(2)) + "]", b)
        hasil.append(b)
        i += 1
    return hasil


TYRANO_KOTAK_INFO = {}


def tyrano_inject(pr, entries, lap):
    try:                              # dialog dibungkus per kata; kelebihan baris pindah halaman dengan [p]
        entries, info = kag_bungkus(entries, {}, pr)
        if info:
            try:
                tulis_atomik(os.path.join(pr.kerja, "kag_kotak.json"), json.dumps(info).encode("utf-8"))
            except OSError:
                pass
            TYRANO_KOTAK_INFO.clear()
            TYRANO_KOTAK_INFO.update(info)
            if info["dibungkus"]:
                print(f"  Baris dialog dibungkus per kata: {info['dibungkus']} pesan (lebar kotak ±{info['lebar_em']} huruf "
                      f"lebar, {info['baris']} baris per halaman" +
                      (f", kelebihan dipecah dengan {info['pisah']}" if info["pisah"] else "") + ").")
    except Exception:
        catat_galat_diam()
    per_file = {}
    for e in entries:
        per_file.setdefault(e["file"], []).append(e)
    kag_siapkan(pr)
    n_file = n_ubah = 0
    for nama, daftar in per_file.items():
        tujuan = os.path.join(pr.root, nama)
        sumber = pr.cadangkan(tujuan)
        if not os.path.exists(sumber):
            continue
        baris, meta, nl = baca_ks(sumber)
        hasil = ks_terapkan(baris, daftar, lap)
        os.makedirs(os.path.dirname(tujuan), exist_ok=True)
        tulis_ks(tujuan, hasil, meta, nl)
        n_file += 1
        if _baca(tujuan, "rb") != _baca(sumber, "rb"):
            n_ubah += 1
    print(f"  Folder tujuan : {pr.root}")
    print(f"  Diperiksa ulang: {n_ubah} dari {n_file} file .ks benar-benar berbeda dari aslinya.")
    if n_file and not n_ubah:
        print("  [!] Tidak ada file yang berubah. Cek: apakah terjemahan sudah terisi, dan apakah ada baris 'kode berbeda' (menu 10)?")
    return n_file


