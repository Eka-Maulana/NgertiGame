# Bagian dari penerjemah.py (penanda_plugin). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# RPG MAKER: penanda plugin di komentar event (108/408)
# ==========================================================
# Sebagian plugin (MV/MZ) dan skrip (XP/VX/Ace) membaca komentar event sebagai perintah: baris pertama harus sama persis dengan
# penandanya, lalu baris di bawahnya ditampilkan ke pemain (mis. MPP_ChoiceEX: 選択肢ヘルプ + keterangan pilihan). Bila penandanya
# ikut diterjemahkan, kotaknya hilang. Penandanya dikenali dari game itu sendiri: isi parameter plugin, literal dan regex di kode
# yang membaca komentar. Komentar lalu dibagi jadi awal + isi + akhir; hanya isi yang diterjemahkan, awal dan akhir ditulis kembali
# persis seperti aslinya.
PENANDA_UMUM = ("ChoiceHelp", "<ChoiceHelp>", "選択肢ヘルプ", "<選択肢ヘルプ>")     # dipakai juga bila plugins.js tidak terbaca
_RE_BACA_KOMENTAR = re.compile(r"(?i)(?<![\w.])[14]08(?![\w.])|comment|コメント|注釈")
_RE_BACA_KOMENTAR_RB = re.compile(r"(?i)(?<![\w.])[14]08(?![\w.])|@comments\b")
_RE_BARIS_TAG = re.compile(r"\s*</?[^<>\n]+>\s*$")
PENANDA_PANJANG = 60                    # penanda selalu pendek; literal yang lebih panjang adalah kalimat


class Penanda:
    """Penanda komentar yang dikenal satu game."""

    def __init__(self):
        self.persis = {}                # penanda -> True bila sumbernya memang membaca komentar
        self.saudara = {}               # penanda -> semua isi parameter yang sama (penanda lain di daftar yang sama)
        self.awalan = []                # "ヘルプ:" dari startsWith/indexOf
        self.pola = []                  # regex
        self.kunci = set()              # literal yang dibandingkan di kode yang membaca komentar: dikunci di baris mana pun

    def tambah(self, teks, kuat, saudara=()):
        t = (teks or "").strip()
        if t and len(t) <= PENANDA_PANJANG and "\n" not in t:
            self.persis[t] = bool(kuat) or self.persis.get(t, False)
            if kuat and saudara:
                self.saudara.setdefault(t, set()).update(saudara)

    def tambah_awalan(self, teks):
        t = (teks or "").strip()
        if 2 <= len(t) <= PENANDA_PANJANG and "\n" not in t and t not in self.awalan:
            self.awalan.append(t)
            self.awalan.sort(key=len, reverse=True)

    def tambah_pola(self, raw):
        rx = _pola_penanda(raw)
        if rx is not None and all(rx.pattern != x.pattern for x in self.pola):
            self.pola.append(rx)


def _penanda_dasar():
    k = Penanda()
    for t in PENANDA_UMUM:
        k.tambah(t, True, PENANDA_UMUM)
    return k


PENANDA_GAME = {"kenal": _penanda_dasar()}   # diisi saat Ambil teks/Inject: penanda game yang sedang diproses


def _pola_penanda(raw):
    """Regex JS/Ruby -> regex Python, hanya bila memuat kata Jepang tetap (bukan sekadar kelas huruf). None bila tidak."""
    if len(raw) > 300:
        return None
    p = re.sub(r"\\u\{?([0-9a-fA-F]{4})\}?", lambda m: chr(int(m.group(1), 16)), raw)
    polos = re.sub(r"\[(?:\\.|[^\]\\])*\]", " ", p)
    if not re.search(JP.pattern + "{2}", polos) or not re.search(r"[<:：\[【]|^\^|^\\A", polos):
        return None                                         # /回復/ dan sejenisnya mencari kata, bukan membaca perintah
    p = re.sub(r"\(\?<([A-Za-z_]\w*)>", r"(?P<\1>", p).replace("\\/", "/").replace(r"\A", "^").replace(r"\z", "$").replace(r"\Z", "$").replace(r"\h", "[0-9a-fA-F]")
    try:
        return re.compile(p, re.I)
    except (re.error, OverflowError, RecursionError):
        return None


def _pecah_daftar(t):
    """Isi parameter "A,B" bisa berisi beberapa penanda."""
    return [t] + ([x for x in re.split(r"[,、|]", t) if x.strip()] if re.search(r"[,、|]", t) else [])


def _js_berkas_plugin(pr, nama):
    js = ci(pr.root, "js")
    p = ci(js, "plugins") if js else None
    bagian = str(nama).split("/")
    for i, b in enumerate(bagian):
        p = ci(p, b + ".js" if i == len(bagian) - 1 else b) if p else None
    return p if p and os.path.isfile(p) else None


def penanda_mv(pr):
    """Penanda dari plugin aktif: isi parameternya, dan literal/regex di kodenya (hanya plugin yang membaca komentar)."""
    k = _penanda_dasar()
    js = ci(pr.root, "js")
    pj = ci(js, "plugins.js") if js else None
    try:
        arr = plugins_js_baca(pr.cadangkan(pj))[1] if pj else []
    except Exception:
        arr = []
    for p in arr:
        if not isinstance(p, dict) or not p.get("status"):
            continue
        src, f = None, _js_berkas_plugin(pr, p.get("name") or "")
        try:
            if f and os.path.getsize(f) <= 3 * 1048576:
                src = _baca(pr.cadangkan(f), encoding="utf-8-sig", errors="replace")
        except OSError:
            pass
        if src is not None and not _RE_BACA_KOMENTAR.search(src):
            continue
        for w in mv_param_kumpul(pr, [p]).values():
            isi = [x for _, t in w["isi"] for x in _pecah_daftar(t)]
            for t in isi:
                k.tambah(t, True, [x.strip() for x in isi])
        if src is None:
            continue
        rapat = max(map(len, src.split("\n")), default=0) > 20000      # kode dimampatkan: hanya literal yang jelas dibandingkan
        rx = []
        lits = js_literals(src, rx)
        tp = js_topeng(src, lits)
        banding = js_pembanding(src, lits, tp)
        for i, (a, b, _) in enumerate(lits):
            if b - a > 300 or rapat and i not in banding:
                continue
            t = js_nilai(src[a:b])
            k.tambah(t, True)
            if i in banding and len(t.strip()) >= 2 and JP.search(t):
                k.kunci.add(t.strip())
            if JP.search(t):
                kt = js_konteks(tp, a, b)
                if kt[0] == "panggil" and kt[2] == 0 and kt[1] in ("startsWith", "indexOf"):
                    k.tambah_awalan(t)
                elif kt[0] == "panggil" and kt[2] == 0 and kt[1] == "RegExp":
                    k.tambah_pola(t)
        for a, b in rx:
            k.tambah_pola(src[a:b])
    return k


def penanda_rgss(pr):
    """Penanda dari skrip Ruby game: literal pendek, dan regex/awalan di bagian skrip yang membaca komentar (108/408)."""
    k = _penanda_dasar()
    f = rgss_file_skrip(pr)
    try:
        sk = rgss_skrip_isi(pr.cadangkan(f))[1] if f else []
    except Exception:
        sk = []
    for _i, _nm, kode in sk:
        if max(map(len, kode.split("\n")), default=0) > 20000:
            continue
        kode = kode.replace("\r\n", "\n")
        kuat = bool(_RE_BACA_KOMENTAR_RB.search(kode))
        if not kuat and not JP.search(kode):
            continue
        rx = []
        lits = rb_literals(kode, rx)
        tp = rb_topeng(kode, lits) if kuat else ""
        for a, b, q in lits:
            if b - a > 300:
                continue
            t = rb_buka(kode[a:b], q)
            if not t:
                continue
            k.tambah(t, kuat)
            if kuat and JP.search(t) and rb_konteks(tp, a, b)[:2] in (("panggil", "start_with"), ("panggil", "index")):
                k.tambah_awalan(t)
        for a, b in rx if kuat else ():
            k.tambah_pola(kode[a:b])
    return k


def penanda_kenal(pr):
    """Penanda game ini (dibaca sekali per proses dari salinan asli)."""
    k = pr.__dict__.get("_penanda")
    if k is None:
        try:
            k = penanda_mv(pr) if pr.engine in ("MV", "MZ") else penanda_rgss(pr) if pr.engine == "RGSS" else _penanda_dasar()
        except Exception:
            catat_galat_diam()
            k = _penanda_dasar()
        pr.__dict__["_penanda"] = k
    return k


# ---------- membagi komentar ----------
def _penanda_dalam(b, kenal, pertama=True):
    """Penanda yang sebaris dengan teksnya. -> (awal, teks, akhir); teks "" = seluruh baris dikunci; None = bukan penanda."""
    for rx in kenal.pola:
        m = rx.search(b[:500])
        if not m or not JP.search(m.group(0)) or b[:m.start()].strip():
            continue
        if rx.groups == 1 and m.start(1) >= 0 and kuat_teks(m.group(1)) == 2:
            return b[:m.start(1)], m.group(1), b[m.end(1):]
        if m.end() < len(b.rstrip()) and not rx.groups and kuat_teks(b[m.end():]) == 2:
            j = m.end() + len(re.match(r"[\s:：]*", b[m.end():]).group(0))
            return b[:j], b[j:], ""
        return b, "", ""
    s = b.lstrip()
    for p in kenal.awalan:
        if s.startswith(p) and (pertama or p[0] in "<＜[【@" or p[-1] in ":："):
            j = len(b) - len(s) + len(p)
            j += len(re.match(r"[\s:：]*", b[j:]).group(0))
            return (b[:j], b[j:], "") if kuat_teks(b[j:]) == 2 else (b, "", "")
    return None


def _penanda_perintah(b, kenal, pertama):
    """"立ち絵表示 左 笑顔": kata pertamanya penanda. Argumen pendek dikunci, kalimat di belakangnya diterjemahkan."""
    m = re.match(r"(\s*([^\s:：,、]+)[\s:：,、]+)(\S.*)$", b)
    if not m or not (m.group(2) in kenal.kunci or pertama and kenal.persis.get(m.group(2)) and JP.search(m.group(2))):
        return None
    isi = m.group(3)
    if kuat_teks(isi) == 2 and (re.search(r"[。！？…]", isi) or len(re.sub(r"\s", "", isi)) >= 12 and not re.search(r"\s", isi)):
        return m.group(1), isi, ""
    return b, "", ""


def penanda_bagi(teks, kenal):
    """-> (awal, isi, akhir, tengah). awal + isi + akhir selalu sama dengan teks. tengah: [(nomor baris, baris)] penanda di antara
    baris teks (atau seluruh teks tidak dibagi dan barisnya dijaga menurut nomornya)."""
    br = teks.split("\n")
    kunci, dalam = [False] * len(br), {}
    for i, b in enumerate(br):
        if not b.strip():
            continue
        if i == 0 and b.strip() in kenal.persis or b.strip() in kenal.kunci:
            kunci[i] = True
            continue
        d = _penanda_dalam(b, kenal, i == 0) or _penanda_perintah(b, kenal, i == 0)
        if d and d[1]:
            dalam[i] = d
        elif d or _RE_BARIS_TAG.match(b) and (JP.search(b) or any(kunci[:i]) or dalam):
            kunci[i] = True
    a, z = 0, len(br)
    while a < z and kunci[a]:
        a += 1
    while z > a and kunci[z - 1]:
        z -= 1
    if a == z:
        return (teks, "", "", []) if any(kunci) else ("", teks, "", [])
    awal, akhir = "".join(b + "\n" for b in br[:a]), "".join("\n" + b for b in br[z:])
    isi = br[a:z]
    lain = {i for i in range(a, z) if kunci[i]} | {i for i in dalam if i not in (a, z - 1)}
    if a in dalam and z - 1 != a and dalam[a][2] or z - 1 in dalam and z - 1 != a and dalam[z - 1][0]:
        lain |= {a, z - 1} & set(dalam)
    if lain:
        return "", teks, "", [(i, b) for i, b in enumerate(br) if kunci[i] or i in dalam]
    if a in dalam:
        awal, isi[0] = awal + dalam[a][0], isi[0][len(dalam[a][0]):]
    if z - 1 in dalam and dalam[z - 1][2]:
        akhir, isi[-1] = dalam[z - 1][2] + akhir, isi[-1][:-len(dalam[z - 1][2])]
    return awal, "\n".join(isi), akhir, []


def _norma_penanda(s):
    return re.sub(r"[\s<>＜＞\[\]【】:：.\-_]+", " ", s or "").strip().casefold()


def _kata_penanda(s):
    return set(re.findall(r"[^\W\d_]{3,}", _norma_penanda(s)))


def penanda_arti(entries, kenal):
    """Terjemahan penanda yang pernah ditulis AI, dari terjemahan lama yang jumlah barisnya sama. -> {penanda: {baris yang sudah dinormalkan}}"""
    hitung = {}
    for e in entries:
        tl = (e.get("translation") or "").strip("\n")
        if not tl.strip() or e.get("penanda") or not _entri_komentar(e):
            continue
        awal, isi, akhir, _ = penanda_bagi(e["original"], kenal)
        if not awal.endswith("\n") or not isi or tl.count("\n") != e["original"].count("\n"):
            continue
        t0 = _norma_penanda(tl.split("\n")[0])
        if t0 and t0 != _norma_penanda(awal.split("\n")[0]):
            hitung.setdefault(awal.split("\n")[0].strip(), {}).setdefault(t0, set()).add(isi)
    out = {}
    for m, per in hitung.items():
        semua = set().union(*per.values())
        out[m] = {t for t, isi in per.items() if len(isi) >= 2 or len(semua) == 1}
    return out


def penanda_lepas(tl, awal, isi, akhir, arti=None):
    """Isi terjemahan tanpa baris penandanya: penanda asli, terjemahannya, atau penanda yang sudah dibuang AI. "" bila tidak bisa dipastikan."""
    br = (tl or "").split("\n")
    kepala, depan = awal.split("\n")[:-1], awal.split("\n")[-1]
    belakang, ekor = akhir.split("\n")[0], akhir.split("\n")[1:]
    sama = len(br) == (awal + isi + akhir).count("\n") + 1
    semua_arti = set().union(*(arti or {}).values()) if arti else set()
    for k in kepala:
        if not br:
            break
        t0, tahu = _norma_penanda(br[0]), (arti or {}).get(k.strip()) or semua_arti
        if t0 == _norma_penanda(k) or t0 in tahu:
            br.pop(0)
        elif sama and (not tahu or _kata_penanda(br[0]) & set().union(*map(_kata_penanda, tahu)) or len(t0) <= 2 * max(map(len, tahu)) or not t0):
            br.pop(0)                                       # jumlah barisnya sama: baris pertama pasti penandanya
        else:
            m = next((m for x in sorted(tahu | {_norma_penanda(k)}, key=len, reverse=True)
                      for m in [re.match(r"\W*" + r"\W+".join(map(re.escape, x.split())) + r"\W*[:：\-–]\s*", br[0], re.I)] if x and m), None)
            if m:
                br[0] = br[0][m.end():]                     # "Bantuan Pilihan: teks" di satu baris
            break
    for k in reversed(ekor):
        if br and (sama or _norma_penanda(br[-1]) == _norma_penanda(k) or _RE_BARIS_TAG.match(br[-1])):
            br.pop()
    if depan and br:
        if br[0].startswith(depan):
            br[0] = br[0][len(depan):]
        elif depan.rstrip()[-1:] in (":", "：", ">", "＞"):
            m = re.match(r"[^:：>＞\n]{1,60}[:：>＞]\s*", br[0])
            if m:
                br[0] = br[0][m.end():]
            elif JP.search(isi) and len(br[0]) > 200:
                return ""
    if belakang and br:
        if br[-1].endswith(belakang):
            br[-1] = br[-1][:-len(belakang)]
        elif belakang.strip() in (">", "＞"):
            br[-1] = br[-1].rstrip(" >＞")
    return "\n".join(br)


def _entri_komentar(e):
    p = e.get("path") or ""
    return p.endswith("/comment") and NOTE_SEP not in p


def komentar_rapi(e, kenal, arti=None):
    """Entri komentar dengan penanda terpisah: original = isi saja, "penanda" = [awal, akhir]. Entri lama (penanda masih di dalam
    teks) disesuaikan bersama terjemahannya, tanpa AI. -> entri (salinan bila berubah)"""
    if not _entri_komentar(e):
        return e
    tl = e.get("translation") or ""
    if e.get("penanda"):
        awal, akhir = e["penanda"]
        if tl.strip() and awal.endswith("\n") and tl.split("\n")[0].strip() == awal.split("\n")[0].strip():
            tl = penanda_lepas(tl, awal, e["original"], akhir, arti)
        return dict(e, translation=tl) if tl != e.get("translation") else e
    awal, isi, akhir, tengah = penanda_bagi(e["original"], kenal)
    if tengah:
        return e
    if not awal and not akhir:
        # penanda palsu yang ditambahkan AI di komentar tanpa penanda ("Bantuan Pilihan" karena mencontoh baris lain)
        br = tl.split("\n")
        if arti and len(br) > e["original"].count("\n") + 1 and any(_norma_penanda(br[0]) in x for x in arti.values()):
            return dict(e, translation="\n".join(br[1:]))
        return e
    return dict(e, original=isi, penanda=[awal, akhir],
                translation=penanda_lepas(tl, awal, isi, akhir, arti) if tl.strip() and isi.strip() else "")


def komentar_utuh(e, tl):
    """Teks komentar lengkap yang ditulis ke game."""
    awal, akhir = e.get("penanda") or ("", "")
    return awal + tl + akhir


def komentar_entri(nama, path, teks):
    """Entri Tinjau untuk satu komentar, atau None bila tidak ada teks yang perlu diterjemahkan."""
    awal, isi, akhir, tengah = penanda_bagi(teks, PENANDA_GAME["kenal"])
    if not awal and not akhir and (re.match(r"^\s*<[A-Za-z]", teks) or re.match(r"^\s*@[A-Za-z_]", teks) or re.match(r"^\s*[\-=*#\\/]{3,}\s*$", teks)):
        return None
    if not _string_ber_jp(isi):
        return None
    e = _entri_tinjau(nama, path, isi, "komentar")
    if awal or akhir:
        e["penanda"] = [awal, akhir]
    return e


def penanda_pastikan(blok, baru, kenal):
    """Pemeriksaan terakhir sebelum ditulis: penanda di komentar baru harus sama persis dengan komentar aslinya.
    -> (teks, keadaan) keadaan: "" sudah benar | "pulih" dikembalikan | "batal" tidak bisa dipastikan, pakai komentar asli."""
    awal, isi, akhir, tengah = penanda_bagi(blok, kenal)
    if tengah:
        br, asli = baru.split("\n"), blok.split("\n")
        if len(br) != len(asli):
            return blok, "batal"
        ubah = [i for i, b in tengah if br[i] != b]
        for i in ubah:
            br[i] = asli[i]
        return "\n".join(br), "pulih" if ubah else ""
    if not awal and not akhir:
        return baru, ""
    if baru.startswith(awal) and baru.endswith(akhir) and len(baru) >= len(awal) + len(akhir):
        return baru, ""
    t = penanda_lepas(baru, awal, isi, akhir)
    return (awal + t + akhir, "pulih") if t.strip() else (blok, "batal")


# ---------- Ambil teks & Inject ----------
def penanda_dipakai(entries, kenal):
    """Penanda yang benar-benar ada di komentar game ini beserta saudaranya di parameter yang sama."""
    out = set()
    for e in entries:
        if not _entri_komentar(e):
            continue
        awal = (e.get("penanda") or [penanda_bagi(e["original"], kenal)[0]])[0]
        m = awal.split("\n")[0].strip()
        if awal.endswith("\n") and kenal.persis.get(m):
            out |= {m} | kenal.saudara.get(m, set())
        for x in {m, m.rstrip(" 　:：,、")} if awal and not awal.endswith("\n") else ():
            if kenal.persis.get(x):                         # "実績解除 teks": penanda sebaris
                out.add(x)
    return out


def _entri_penanda(e, dipakai):
    """Entri parameter/kode yang isinya penanda itu sendiri: menerjemahkannya memutus plugin dari komentarnya."""
    if (e.get("original") or "").strip() not in dipakai:
        return False
    f = str(e.get("file") or "").lower()
    return f.startswith("js/") or f.startswith("scripts.")


def penanda_saring(entries, tinjau, kenal):
    """Saat Ambil teks: parameter/literal yang merupakan penanda tidak ditawarkan untuk diterjemahkan. -> entries"""
    dipakai = penanda_dipakai(list(tinjau or ()) + entries, kenal)
    if not dipakai:
        return entries
    n = len(entries) + len(tinjau or ())
    entries = [e for e in entries if not _entri_penanda(e, dipakai)]
    if tinjau is not None:
        tinjau[:] = [e for e in tinjau if not _entri_penanda(e, dipakai)]
    n -= len(entries) + len(tinjau or ())
    jml = sum(1 for e in list(tinjau or ()) + entries if e.get("penanda"))
    print(f"  Penanda plugin di {jml} komentar event dikunci, hanya teks di bawahnya yang diterjemahkan."
          + (f" {n} parameter/kode yang berisi penanda itu juga dibiarkan asli." if n else ""))
    return entries


def lebar_komentar(asli=()):
    """Lebar satu baris keterangan yang ditampilkan plugin: selebar kotak pesan tanpa foto wajah, atau selebar baris keterangan
    asli terpanjang bila itu lebih lebar (paling lebar satu layar). 0 = tidak dibungkus."""
    if lebar_jenis("dialog"):
        return lebar_jenis("dialog")
    k = LEBAR.get("kotak")
    if SET.get("mode_bungkus", "otomatis") == "otomatis" and k:
        n = int(k["area"] * float(SET.get("faktor_px", 0.97)))
        return Px(max(n, min(int(max((ukur_px(b, k) for t in asli for b in t.split("\n")), default=0)), k.get("area_asli") or k["area"])))
    return int(LEBAR.get("p90") or 0)


def penanda_siapkan(pr, entries, lap):
    """Saat Inject: semua komentar event dalam bentuk awal + isi + akhir, terjemahan lama yang penandanya rusak diperbaiki, dan
    parameter/kode penanda tidak ikut diganti. -> entries"""
    PENANDA_GAME["kenal"] = _penanda_dasar()
    if pr.engine not in ("MV", "MZ", "RGSS") or not any(_entri_komentar(e) or str(e.get("file") or "").lower().startswith(("js/", "scripts.")) for e in entries):
        return entries
    semua = [e for e in (muat_tinjau(pr) or {}).get("entries") or [] if _entri_komentar(e)] + [e for e in entries if e.get("kind") == "dialog" and _entri_komentar(e)]
    if not semua:
        return entries
    kenal = PENANDA_GAME["kenal"] = penanda_kenal(pr)
    arti, dipakai = penanda_arti(semua, kenal), penanda_dipakai(semua, kenal)
    baris, asli = {}, {}                                    # penanda -> {jumlah baris isi}: beragam = teks bebas, boleh ditambah barisnya
    for e in semua:
        r = komentar_rapi(e, kenal)
        if r.get("penanda") and r["original"].strip():
            baris.setdefault(r["penanda"][0], set()).add(r["original"].count("\n") + 1)
            asli.setdefault(r["penanda"][0], set()).add(r["original"])
    lebar = {m: lebar_komentar(asli[m]) for m, x in baris.items() if len(x) > 1}
    out, n_jaga, n_baik, n_bungkus, nama = [], 0, 0, 0, Counter()
    for e in entries:
        if _entri_penanda(e, dipakai) and (e.get("translation") or "").strip():
            lap.lewati(e, "penanda yang dibaca plugin dari komentar event: tidak diterjemahkan")
            continue
        r = komentar_rapi(e, kenal, arti)
        if r.get("penanda"):
            tl = r.get("translation") or ""
            if tl.strip():
                n_jaga += 1
                nama[r["penanda"][0].split("\n")[0].strip()] += 1
                if r is not e and "penanda" not in e and not komentar_utuh(r, tl) == (e.get("translation") or ""):
                    n_baik += 1
                m = r["penanda"][0]
                if m.endswith("\n") and m in lebar:
                    b = _bungkus_komentar(tl, max(int(SET.get("maks_baris_kotak") or 0) or 4, max(baris[m])), lebar[m])
                    n_bungkus += b != tl
                    r = dict(r, translation=b)
        elif r is not e:
            n_baik += 1
        out.append(r)
    if n_jaga:
        print(f"  Penanda plugin di komentar event dijaga: {n_jaga} komentar ({', '.join(m[:30] for m, _ in nama.most_common(3))}).")
    if n_baik:
        print(f"  {n_baik} terjemahan komentar lama yang penandanya ikut diterjemahkan diperbaiki tanpa AI.")
    if n_bungkus:
        print(f"  {n_bungkus} keterangan yang lebih lebar dari kotaknya dipecah jadi beberapa baris.")
    return out


def _bungkus_komentar(tl, maks, lebar):
    """Baris yang lebih lebar dari kotaknya dipecah per kata; kotaknya hanya muat `maks` baris."""
    if lebar <= 0:
        return tl
    ukur = (lambda x: ukur_px(x, LEBAR["kotak"])) if isinstance(lebar, Px) else panjang_terlihat

    def pecah(b):
        r = bungkus(b, lebar, satukan=False)
        for f in (0.85, 0.7):                               # satu kata sendirian di baris terakhir: bagi lebih rata
            if "\n" not in r or ukur(r.rsplit("\n", 1)[1]) >= 0.2 * lebar:
                break
            rata = bungkus(b, type(lebar)(int(lebar * f)), satukan=False)
            if rata.count("\n") != r.count("\n"):
                break
            r = rata
        return r
    b = "\n".join(pecah(x) if x.strip() else "" for x in tl.split("\n"))
    if b.count("\n") < maks:
        return b
    b = bungkus(tl, lebar, satukan=True)
    return b if b.count("\n") < maks else tl
