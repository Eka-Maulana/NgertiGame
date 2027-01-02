# Bagian dari penerjemah.py (letak kode game di dalam kalimat). Jangan diimpor sendiri: lihat BAGIAN di penerjemah.py.
# ==========================================================
# LETAK KODE
# Dulu yang diperiksa hanya jumlah kodenya. AI yang melewatkan "\t\<" di baris nama lalu menomori ulang sisanya menghasilkan
# "Akan kuberi \tharta karun\< milikku!\C[14]\C[0]": semua kode ada, semuanya salah tempat. Sekarang:
#  1. topeng_ai   : kode di tepi baris tidak dikirim ke AI (dipasang lagi sendiri), kode yang menempel jadi satu token;
#  2. nilai_letak : tiap warna/tebal harus membungkus kata, kode tepi harus di tepi;
#  3. betulkan_letak: yang bergeser dibetulkan tanpa AI bila polanya jelas.
# Jenis kode: 'isi' (tampil sebagai teks: nama, angka, variabel), 'diam' (jeda, klik, posisi), 'gaya' (warna, ukuran, tebal).
# ==========================================================
_GAYA_ATUR = {"C", "F", "FS", "FN", "FONT", "FZ", "CO", "OC", "OW", "TC", "HC", "LC"}
_KODE_DIAM = {"W", "WAIT", "WT", "PX", "PY", "X", "Y", "SE", "SV", "AF", "AA", "SPACE", "AX", "AY", "IMG", "FACE", "FF", "POP",
              "SPD", "SPEED", "A", "B", "D", "MX", "MY", "SOUND", "SHAKE"}
_TAG_GAYA = {"b", "i", "u", "s", "em", "strong", "color", "colour", "size", "font", "alpha", "mark", "sup", "sub", "nobr", "cps", "k", "a",
             "outline", "outlinecolor", "outline_color", "outline_size", "wave", "shake", "rainbow", "tornado", "fade", "center", "right",
             "left", "url", "bgcolor", "fgcolor", "hint", "plain", "lowercase", "uppercase", "smallcaps", "cspace", "mspace", "gradient",
             "link", "style", "material", "span", "code", "fill", "indent", "pulse", "bounce", "wiggle", "speed", "italic", "bold"}
_TAG_DIAM = {"r", "l", "p", "cm", "ct", "er", "wait", "w", "np", "pcm", "plc", "lr", "nor", "nw", "fast", "done", "clear", "vspace", "space",
             "br", "hr", "pause", "pg", "page", "click", "nowait", "endnowait", "delay", "wa", "waitclick", "lb", "rb", "pos", "voffset",
             "line-height", "align", "margin", "playse", "stopse", "quake", "wq", "ws", "wt", "close", "se", "voice"}
_RE_TAG = re.compile(r"^([<{\[])\s*(/?)\s*([A-Za-z_][\w-]*)?(.*?)[>}\]]$", re.S)
_RE_TOK = re.compile(r"\{(\d+)\}")
_RE_KATA_ISI = re.compile(r"[^\W_]|[?？…♪♥♡★]", re.U)


def jenis_kode(k, pola=None, semua=()):
    """-> ('isi'|'diam', '', '') atau ('gaya', keluarga, 'buka'|'tutup'|'atur'). semua: semua kode di teks yang sama (tag yang
    tidak dikenal dianggap gaya bila penutupnya ada)."""
    isi, diam = ("isi", "", ""), ("diam", "", "")
    c = k[:1]
    if c == "\\":
        m = re.match(r"\\([A-Za-z]+)\[(.*)\]$", k, re.S)
        if m:
            n = m.group(1).upper()
            return ("gaya", n, "atur") if n in _GAYA_ATUR else diam if n in _KODE_DIAM else isi
        if k in ("\\{", "\\}"):
            return ("gaya", "{}", "besar")
        if k in ("\\\\", "\\$") or re.match(r"\\[\"'#]", k):
            return isi if k != "\\$" else diam
        if pola is globals().get("KODE_RPGM") and k[1:2] in "nNG":
            return isi                                         # \n<Nama>, \G
        if re.match(r"\\c\d+;?$", k):
            return ("gaya", "C", "atur")                       # CatSystem2
        if k[1:2].isupper() and len(k) == 2 and pola is globals().get("KODE_GM_LONGGAR"):
            return ("gaya", "GM", "atur")                      # \Y \W (Undertale)
        return isi if k[1:].upper() == "G" else diam
    if re.fullmatch(r"#[0-9A-Fa-f]{6}", k):
        return ("gaya", "#", "atur")
    if re.fullmatch(r"!s\d+|!sd|!w\d+|!d\d+|@|/|/?%{1,2}|#|\^\d", k):
        return diam
    if pola is globals().get("KODE_WILLPLUS") and re.match(r"%[A-Z]", k):
        return diam
    if c not in "<{[" or k.startswith(("<<", "[[", "{{")):
        return isi
    m = _RE_TAG.match(k)
    if not m:
        return isi
    nama, sisa = (m.group(3) or "").lower(), m.group(4) or ""
    if m.group(2):
        return ("gaya", nama, "tutup")
    renpy = pola is globals().get("KODE_RENPY")
    if c == "{" and not renpy and nama not in _TAG_GAYA:
        return isi
    if c == "[" and renpy:
        return isi
    if nama == "resetfont":
        return ("gaya", "font", "tutup")
    tutup = {(m2.group(3) or "").lower() for m2 in map(_RE_TAG.match, semua) if m2 and m2.group(2)}
    gm = c == "[" and pola in (globals().get("KODE_GM"), globals().get("KODE_GM_LONGGAR"))
    if gm and nama not in tutup and nama.startswith("c_") and "c" in tutup:
        nama = "c"                                             # GameMaker: [c_red]..[/c]
    if nama and (nama in tutup or ("" in tutup and (gm or c == "<") and not sisa.strip())):
        return ("gaya", nama, "buka")
    if nama in _TAG_DIAM and not (nama == "p" and sisa.strip()):
        return diam
    if nama in _TAG_GAYA and (c == "<" or renpy or (nama == "font" and c == "[")):
        return ("gaya", nama, "buka")
    if c == "[" and pola is globals().get("KODE_GODOT") and re.match(r"=|\s+\w+=", sisa):
        return diam                                            # [speed=2], [wait t=1]: perintah, bukan nama/angka
    return isi


def _urai(topeng):
    """Teks bertoken -> [[str | int, ..] per baris]"""
    out = []
    for b in topeng.split("\n"):
        x = _RE_TOK.split(b)
        out.append([int(s) if j % 2 else s for j, s in enumerate(x) if j % 2 or s])
    return out


def _rentang_lk(baris, jenis):
    """Rentang gaya: [(token buka, token tutup | None, teks di dalamnya, (baris, letak) buka, (baris, letak) tutup)], token tutup/atur
    ulang yang tidak menutup apa pun, dan apakah susunannya sah (tag ditutup sesuai urutan)."""
    buka, liar, hasil, sah = [], [], [], True
    for b, isi in enumerate(baris):
        for p, x in enumerate(isi):
            if isinstance(x, str):
                for r in buka:
                    r[2] += x
                continue
            kls, kel, op = jenis[x][:3]
            if kls != "gaya":
                continue
            if op in ("atur", "besar"):
                sebelum = [r for r in buka if r[5] == kel]
                reset = jenis[x][3]
                for r in sebelum:
                    buka.remove(r)
                    hasil.append((r[0], x, r[2], r[3], (b, p)))
                if not reset:
                    buka.append([x, None, "", (b, p), None, kel])
                elif not sebelum:
                    liar.append(x)
            elif op == "buka":
                buka.append([x, None, "", (b, p), None, kel])
            else:
                cocok = [r for r in buka if r[5] == kel or (not kel and r[5] not in ("C", "{}"))]
                if not cocok:
                    liar.append(x)
                    sah = False
                    continue
                r = cocok[-1]
                tag = [q for q in buka if jenis[q[0]][2] == "buka"]
                if tag and tag[-1] is not r:
                    sah = False
                buka.remove(r)
                hasil.append((r[0], x, r[2], r[3], (b, p)))
        for r in buka:
            r[2] += "\n"
    for r in buka:
        hasil.append((r[0], None, r[2], r[3], None))
    return hasil, liar, sah


def _jenis_semua(daftar, pola):
    """{nomor token: (kelas, keluarga, op, atur_ulang)}. Kode 'atur' yang mengembalikan ke keadaan awal (\\C[0], atau nilai yang
    sama dengan kode terakhir keluarga itu) = penutup."""
    j = {n + 1: jenis_kode(k, pola, daftar) for n, k in enumerate(daftar)}
    akhir, pertama = {}, {}
    for n in range(1, len(daftar) + 1):
        if j[n][2] in ("atur", "besar"):
            akhir[j[n][1]] = daftar[n - 1]
            pertama.setdefault(j[n][1], daftar[n - 1])
    out = {}
    for n, (kls, kel, op) in j.items():
        k = daftar[n - 1]
        reset = False
        if op == "atur":
            reset = bool(re.search(r"[\[c]0\]?;?$", k)) and kel in ("C", "TC", "HC", "LC", "OC") or \
                (kel not in ("C", "TC", "HC", "LC", "OC") and akhir[kel] == k and pertama[kel] != k) or k.upper() in ("#FFFFFF", "\\W")
        elif op == "besar":
            reset = k != pertama[kel]
        out[n] = (kls, kel, op, reset)
    return out


def _terlihat_isi(s):
    return bool(_RE_KATA_ISI.search(s))


class DaftarKode(list):
    """Daftar kode untuk pulihkan(), ditambah kode tepi tiap baris [(depan, belakang)] yang tidak dikirim ke AI."""
    tepi = None
    tanda = None       # {nomor token: "<1>" | "</1>" | "{2}"}: bentuk yang dikirim ke AI (ke_tanda / dari_tanda)
    jeda = ()          # [(baris, teks sebelum, teks penuh, kode)]: jeda sesudah tanda baca, dipasang sendiri di tanda baca yang sama
    garis = ()         # teks asli tiap baris (bertoken), untuk membelah terjemahan yang barisnya kurang
    kelas = ()         # 'isi' | 'diam' | 'gaya' per token
    pasang = None      # {token pembuka: (token penutup, jumlah kata yang dibungkus)}


def _blok_tepi(isi, jenis, balik=False):
    """Letak token di tepi depan (atau belakang) satu baris, sebelum huruf pertama / sesudah huruf terakhir."""
    out = []
    for p in (range(len(isi) - 1, -1, -1) if balik else range(len(isi))):
        x = isi[p]
        if isinstance(x, str):
            if x.strip():
                break
            continue
        if jenis[x][0] == "isi":
            break
        out.append(p)
    return out


def pisah_tepi(topeng, daftar, pola):
    """(teks bertoken, daftar) -> (baris hasil urai tanpa kode tepi, [(token depan, token belakang)] per baris, jenis).
    Warna yang hanya membungkus sebagian kalimat tidak dianggap kode tepi: ia harus ikut katanya."""
    jenis = _jenis_semua(daftar, pola)
    baris = _urai(topeng)
    depan, belakang = [], []
    for isi in baris:
        ada = any((isinstance(x, str) and x.strip()) or (not isinstance(x, str) and jenis[x][0] == "isi") for x in isi)
        depan.append([isi[p] for p in _blok_tepi(isi, jenis)] if ada else [])
        belakang.append([isi[p] for p in _blok_tepi(isi, jenis, True)][::-1] if ada else [])
    d_set = {x: b for b, xs in enumerate(depan) for x in xs}
    b_set = {x: b for b, xs in enumerate(belakang) for x in xs}
    rentang, liar, _ = _rentang_lk(baris, jenis)
    tahan = {x for x in list(d_set) + list(b_set) if jenis[x][0] == "diam"}
    tahan |= {x for x in liar if x in d_set or x in b_set}
    pas = {}                                                   # token gaya -> semua rentangnya membungkus baris utuh?
    for a, z, *_ in rentang:
        utuh = a in d_set and (z is None or z in b_set or (z in d_set and d_set[z] > d_set[a]))
        for x in (a, z):
            if x is not None:
                pas[x] = pas.get(x, True) and utuh
    ubah = True
    while ubah:                                                # rantai warna: satu mata rantai di tengah = semuanya ikut kalimat
        ubah = False
        for a, z, *_ in rentang:
            if z is not None and pas[a] != pas[z]:
                pas[a] = pas[z] = False
                ubah = True
    tahan |= {x for x, v in pas.items() if v}
    tepi = [([x for x in d if x in tahan], [x for x in t if x in tahan and x not in d]) for d, t in zip(depan, belakang)]
    inti = [[x for x in isi if isinstance(x, str) or x not in tahan] for isi in baris]
    return inti, tepi, jenis


def _boleh_gabung(a, b, jenis):
    """Dua kode yang menempel jadi satu token: penutup lalu pembuka tidak digabung (katanya bisa bertukar tempat)."""
    if jenis[a][0] == "isi" or jenis[b][0] == "isi":
        return False

    def arah(x):
        j = jenis[x]
        return "" if j[0] == "diam" else "tutup" if j[2] == "tutup" or j[3] else "buka"
    p, q = arah(a), arah(b)
    return not p or not q or p == q


def _kelompok_inti(isi, jenis):
    """Satu baris inti -> [str | [token, ..]] : token yang menempel disatukan."""
    out = []
    for x in isi:
        if isinstance(x, str):
            if out and isinstance(out[-1], str):
                out[-1] += x
            else:
                out.append(x)
        elif out and isinstance(out[-1], list) and all(_boleh_gabung(y, x, jenis) for y in out[-1]):
            out[-1].append(x)
        else:
            out.append([x])
    return out


def topeng_ai(teks, pola, asal=None):
    """Seperti lindungi_tl, tetapi AI hanya melihat kode yang letaknya memang harus ia tentukan. asal: hasil lindungi_tl."""
    m, daftar = asal or lindungi_tl(teks, pola)
    if not daftar or not SET.get("rapikan_letak_kode", True):
        return m, daftar
    inti, tepi, jenis = pisah_tepi(m, daftar, pola)
    baru, out, letak, kelas = DaftarKode(), [], {}, []
    jeda = []
    for b, isi in enumerate(inti):                             # "Hmm...\\. baiklah": jeda sesudah tanda baca tidak perlu dikirim
        penuh, kini, sisa = "".join(x for x in isi if isinstance(x, str)), "", []
        for x in isi:
            if isinstance(x, str):
                kini += x
            elif jenis[x][0] == "diam" and re.search(r"[.,!?…~、。！？]\s*$", kini) and sisa and (
                    isinstance(sisa[-1], str) or jenis[sisa[-1]][0] != "gaya"):
                if jeda and jeda[-1][0] == b and jeda[-1][1] == kini:
                    jeda[-1][3] += daftar[x - 1]
                else:
                    jeda.append([b, kini, penuh, daftar[x - 1]])
                continue
            sisa.append(x)
        inti[b] = sisa
    baru.jeda = jeda
    for isi in inti:
        s = ""
        for x in _kelompok_inti(isi, jenis):
            if isinstance(x, str):
                s += x
            else:
                baru.append("".join(daftar[n - 1] for n in x))
                letak.update(dict.fromkeys(x, len(baru)))
                kelas.append("gaya" if any(jenis[n][0] == "gaya" for n in x) else jenis[x[0]][0])
                s += "{%d}" % len(baru)
        out.append(s)
    if any(a or b for a, b in tepi):
        baru.tepi = [("".join(daftar[n - 1] for n in a), "".join(daftar[n - 1] for n in b)) for a, b in tepi]
    baru.garis, baru.kelas = out, kelas
    rentang = _rentang_lk(inti, jenis)[0]
    baru.pasang = {letak[a]: (letak[z], _jumlah_kata(s)) for a, z, s, *_ in rentang if z is not None and letak[a] != letak[z]}
    out = "\n".join(out)
    if not re.search(r"<\s*/?\s*\d+\s*/?\s*>", out):
        baru.tanda = _tanda_pasang(rentang, letak, jenis, len(baru))
    return out, baru


def _jumlah_kata(s):
    """Banyak kata yang dibungkus (Jepang/Mandarin: kira-kira tiga huruf = satu kata)."""
    return max(1, len(re.findall(r"[A-Za-z0-9\u00c0-\u024f\u0400-\u04ff\uac00-\ud7af'’-]+", s)) + math.ceil(len(JP.findall(s)) / 3))


def lengkapi_kode(teks, daftar):
    """Balasan yang kehilangan / menggandakan kode warna atau jeda dilengkapi sendiri (aplikasi tahu kode apa yang hilang). Hanya bila
    nama/angka game ('isi') utuh: itu tidak bisa ditebak tempatnya. -> teks bertoken lengkap atau None"""
    kelas = getattr(daftar, "kelas", None)
    if not kelas or len(kelas) != len(daftar):
        return None
    lihat = set()

    def satu(m):
        n = int(m.group(1))
        if not 0 < n <= len(daftar) or (n in lihat and kelas[n - 1] != "isi"):
            return ""
        lihat.add(n)
        return m.group(0)
    jml = Counter(int(x) for x in _RE_TOK.findall(teks))
    if any(k == "isi" and jml[n + 1] != 1 for n, k in enumerate(kelas)):
        return None
    t = _RE_TOK.sub(satu, teks)
    hilang = [n for n in range(1, len(daftar) + 1) if n not in lihat]
    for a, (z, kata) in (daftar.pasang or {}).items():
        if z in hilang and a not in hilang:                    # pembukanya ada: ditutup sesudah kata sebanyak aslinya
            p = t.index("{%d}" % a) + len("{%d}" % a)
            m = re.match(r"\s*(?:[^\s{}.,!?…。、！？]+[ ]?){1,%d}" % min(kata, 8), t[p:])
            if m:
                q = p + len(m.group(0).rstrip())
                t = t[:q] + "{%d}" % z + t[q:]
                hilang.remove(z)
        elif a in hilang and z not in hilang:                  # penutupnya ada: dibuka sebelum kata sebanyak aslinya
            p = t.index("{%d}" % z)
            m = re.search(r"(?:[^\s{}.,!?…。、！？]+[ ]?){1,%d}$" % min(kata, 8), t[:p])
            if m:
                q = m.start()
                while p - q and len(t[q:p].split()) > kata:
                    q = t.index(" ", q) + 1
                t = t[:q] + "{%d}" % a + t[q:]
                hilang.remove(a)
    return t + "".join("{%d}" % n for n in hilang)


def _tanda_pasang(rentang, letak, jenis, n):
    """Warna yang membungkus kata dikirim sebagai <1>kata</1>, bukan {1}kata{2}: AI jauh lebih jarang melepasnya dari katanya.
    Rantai warna (satu kode menutup sekaligus membuka) tetap memakai nomor. -> {token: bentuk} atau None"""
    pakai = Counter(letak[x] for a, z, *_ in rentang for x in (a, z) if x is not None)
    pasang = {letak[a]: letak[z] for a, z, s, *_ in rentang if z is not None and letak[a] != letak[z] and s.strip("\n ")
              and pakai[letak[a]] == 1 and pakai[letak[z]] == 1}
    if not pasang:
        return None
    balik, out, u = {z: a for a, z in pasang.items()}, {}, 0
    for t in range(1, n + 1):
        if t in balik and balik[t] in out:
            out[t] = "</" + out[balik[t]][1:]
            continue
        u += 1
        out[t] = f"<{u}>" if t in pasang else "{%d}" % u
    return out


def ke_tanda(teks, daftar):
    t = getattr(daftar, "tanda", None)
    return _RE_TOK.sub(lambda m: t.get(int(m.group(1)), m.group(0)), teks) if t else teks


_RE_TANDA_AI = re.compile(r"[<{｛＜]\s*(/?)\s*(\d+)\s*(/?)\s*[>}｝＞]")


def dari_tanda(teks, daftar):
    """Balasan AI ber-<1>..</1> kembali ke token {1} {2}. Salah tik kecil ({1}kata{/1}, <2> untuk {2}) ikut dipahami."""
    t = getattr(daftar, "tanda", None)
    if not t:
        return teks
    peta = {}
    for n, b in t.items():
        peta.setdefault((b.strip("<>{}/"), "/" in b), n)
    return _RE_TANDA_AI.sub(lambda m: "{%d}" % peta.get((str(int(m.group(2))), bool(m.group(1))), 900 + int(m.group(2))), teks)


def _belah_baris(b, n):
    """Kalimat dibelah jadi n baris di spasi terdekat, tidak di dalam tag ([font color=..])."""
    kata = re.findall(r"(?:\[[^\]\n]*\]|<[^<>\n]*>|\{[^{}\n]*\}|[^ ])+", b)
    if n < 2 or len(kata) < n:
        return [b]
    tuju, out, kini = len(b) / n, [], ""
    for i, k in enumerate(kata):
        if kini and len(out) < n - 1 and (len(kini) + len(k) / 2 > tuju or len(kata) - i <= n - 1 - len(out)):
            out.append(kini)
            kini = k
        else:
            kini = f"{kini} {k}" if kini else k
    return out + [kini]


def pasang_jeda(teks, jeda):
    """Jeda yang tidak dikirim ke AI dipasang di tanda baca yang sama (teks masih bertoken)."""
    bs = teks.split("\n")
    for b, sebelum, penuh, kode in reversed(jeda):
        b = min(b, len(bs) - 1)
        peta, polos = [], ""                                   # letak di teks polos -> letak di teks bertoken
        for m in re.finditer(r"(\{\d+\}|\ue011[^\ue012]*\ue012)|(.)", bs[b]):
            if m.group(2):
                peta.append(m.end())
                polos += m.group(2)
        p = _letak_jeda(sebelum, len(sebelum), polos, penuh)
        q = peta[p - 1] if p else 0
        bs[b] = bs[b][:q] + "\ue011" + kode + "\ue012" + bs[b][q:]
    return "\n".join(bs)


def _belah_sesuai(bs, garis):
    """Baris terjemahan kurang: 'Nama:' dipisah dulu, lalu dibelah di akhir kalimat bila di aslinya baris itu juga akhir kalimat."""
    if garis and re.search(r"[:：]\s*$", _RE_TOK.sub("", garis[0])):
        m = re.match(r"[^\n:：]{1,40}[:：](?=\s*\S)", bs[0])
        if m:
            return [m.group(0), bs[0][m.end():].lstrip()] + bs[1:]
    mulai = 1 if len(bs) > 1 else 0
    for k in range(mulai, len(garis) - 1):
        m = re.search(r"([.,!?…。、！？])\W*$", _RE_TOK.sub("", garis[k]))
        if not m or k >= len(bs):
            continue
        jenis = "[.!?…。！？]" if m.group(1) in ".!?…。！？" else "[,、]"
        tuju = len(garis[k]) / max(1, len(garis[k]) + len(garis[k + 1])) * len(bs[k])
        titik = [x.end() for x in re.finditer(jenis + r"+(?:\{\d+\}|[\"'”’」)])*(?=\s+\S)", bs[k])]
        if titik:
            p = min(titik, key=lambda x: abs(x - tuju))
            return bs[:k] + [bs[k][:p], bs[k][p:].lstrip()] + bs[k + 1:]
    return None


def pasang_tepi(tl, tepi, garis=()):
    """Kode tepi dipasang lagi ke barisnya. Terjemahan yang barisnya lebih sedikit dibelah supaya tiap baris asli yang berkode
    tetap punya tempat; baris tambahan tidak diberi kode."""
    if not tepi or not any(a or b for a, b in tepi):
        return tl
    bs = tl.split("\n")
    if len(bs) < len(tepi):
        perlu = max(k for k, (a, b) in enumerate(tepi) if a or b) + 1
        while len(bs) < perlu:
            x = _belah_sesuai(bs, garis)
            if x:
                bs = x
                continue
            p = max(range(len(bs)), key=lambda k: len(bs[k]) if k or len(bs) == 1 else 0)
            x = _belah_baris(bs[p], 2 if len(bs) > 1 else min(perlu - len(bs) + 1, max(1, len(bs[p].split(" ")))))
            if len(x) < 2:
                break
            bs[p:p + 1] = x
    n = len(bs)
    dep, bel = [""] * n, [""] * n
    for k, (a, b) in enumerate(tepi):
        if k < n:
            dep[k] += a
        else:
            bel[n - 1] += a
        bel[n - 1 if k == len(tepi) - 1 else min(k, n - 1)] += b
    return "\n".join(d + x + z for d, x, z in zip(dep, bs, bel))


def _di_tepi(inti_baris, jenis):
    d = [inti_baris[p] for p in _blok_tepi(inti_baris, jenis)]
    b = [inti_baris[p] for p in _blok_tepi(inti_baris, jenis, True)]
    return d, b


class _Asli:
    """Hasil urai teks asli (dihitung sekali, dipakai untuk menilai lalu membetulkan)."""
    def __init__(self, teks, pola):
        self.m, self.daftar = lindungi(teks, pola)
        self.inti, self.tepi, self.jenis = pisah_tepi(self.m, self.daftar, pola)
        self.baris = _urai(self.m)
        self.rentang, self.liar, self.sah = _rentang_lk(self.baris, self.jenis)
        self.garis = ["".join(x if isinstance(x, str) else "{%d}" % x for x in isi) for isi in self.inti]
        self.jenis_teks = {k: self.jenis[n + 1] for n, k in enumerate(self.daftar)}


@functools.lru_cache(maxsize=512)
def _asli_urai(teks, pola):
    return _Asli(teks, pola)


def _isi_gaya(rentang, daftar):
    """[(kode pembuka, teks yang dibungkus)]"""
    return [(daftar[a - 1], re.sub(r"\s+", " ", s).strip()) for a, _, s, *_ in rentang]


def _lindungi_tl_lama(tl, pola, a):
    """lindungi() untuk terjemahan. Kode satu huruf yang menempel ke kata ("\\tharta") tidak terbaca sebagai kode (mesin RPG Maker
    pun menelannya sampai akhir kata): bila kode itu memang kurang dibanding aslinya, ia dipisahkan dulu. -> (m, daftar, menempel)"""
    m, daftar = lindungi(tl, pola)
    if "\\" not in tl:
        return m, daftar, False
    kurang = {k: n for k, n in (Counter(a.daftar) - Counter(daftar)).items() if re.fullmatch(r"\\[A-Za-z]", k)}
    if not kurang:
        return m, daftar, False
    for k, n in kurang.items():
        tl = re.sub(re.escape(k) + r"(?=[A-Za-z])", lambda x: x.group(0) + "\ue010", tl, count=n)
    m, daftar = lindungi(tl, pola)
    return m.replace("\ue010", ""), [k.replace("\ue010", "") for k in daftar], True


def kode_lengkap(asli, tl, pola):
    """Semua kode asli ada di terjemahan (jumlahnya sama), termasuk yang menempel ke kata."""
    a = _asli_urai(asli, pola)
    return Counter(_lindungi_tl_lama(tl, pola, a)[1]) == Counter(a.daftar)


def nilai_letak(asli, tl, pola, a=None):
    """'' bila letak kode di terjemahan wajar, atau alasannya. Hanya untuk teks yang jumlah kodenya sudah sama (tag_sama)."""
    a = a or _asli_urai(asli, pola)
    if not a.daftar or not a.sah:
        return ""
    m, daftar, nempel = _lindungi_tl_lama(tl, pola, a)
    if Counter(daftar) != Counter(a.daftar):
        return ""
    if nempel:
        return "kode menempel ke kata"
    jenis = {n + 1: a.jenis_teks[k] for n, k in enumerate(daftar)}
    baris = _urai(m)
    # 1. kode tepi tetap di tepi
    if len(baris) == len(a.tepi):
        for isi, (d, b) in zip(baris, a.tepi):
            td, tb = _di_tepi(isi, jenis)
            if Counter(a.daftar[n - 1] for n in d) - Counter(daftar[n - 1] for n in td):
                return "kode awal baris tidak di awal"
            if Counter(a.daftar[n - 1] for n in b) - Counter(daftar[n - 1] for n in tb):
                return "kode akhir baris tidak di akhir"
            lebih = Counter(daftar[n - 1] for n in td) - Counter(a.daftar[n - 1] for n in d)
            if any(jenis_diam(a.jenis_teks[k]) for k in lebih) and lebih - Counter(
                    a.daftar[n - 1] for isi_a in a.baris for n in _di_tepi(isi_a, a.jenis)[0]) and _terlihat_isi("".join(
                    x for x in isi if isinstance(x, str))):
                return "kode jeda pindah ke awal baris"
    elif a.tepi[0][0]:
        td, _ = _di_tepi(baris[0], jenis)
        if Counter(a.daftar[n - 1] for n in a.tepi[0][0]) - Counter(daftar[n - 1] for n in td):
            return "kode awal baris tidak di awal"
    # 2. warna/tebal yang membungkus kata tetap membungkus kata
    rentang, liar, sah = _rentang_lk(baris, jenis)
    if not sah or len(liar) != len(a.liar):
        return "tag tertutup sebelum dibuka"
    if Counter((a.daftar[x - 1], z and a.daftar[z - 1]) for x, z, *_ in a.rentang) != Counter((daftar[x - 1], z and daftar[z - 1]) for x, z, *_ in rentang):
        return "warna/gaya tidak ditutup"
    ca = Counter(k for k, s in _isi_gaya(a.rentang, a.daftar) if _terlihat_isi(s))
    ct = Counter(k for k, s in _isi_gaya(rentang, daftar) if _terlihat_isi(s))
    if ca - ct:
        return "warna/gaya tidak membungkus kata"
    if Counter(jenis_tutup(a.rentang)) != Counter(jenis_tutup(rentang)):
        return "warna/gaya tidak ditutup"
    if len(baris) == len(a.baris) and len(baris) > 1:          # warna di kalimat tidak boleh pindah ke baris nama / melompati baris
        la, lt = ([(daftar_[r[0] - 1], r[3][0] == 0, "\n" in r[2]) for r in rr if _terlihat_isi(r[2])]
                  for rr, daftar_ in ((a.rentang, a.daftar), (rentang, daftar)))
        if Counter(la) != Counter(lt):
            return "warna/gaya melompat ke baris lain"
    # rentang pendek yang di terjemahan menelan seluruh teks
    pjg_a, pjg_t = len(_RE_TOK.sub("", a.m).strip()), len(_RE_TOK.sub("", m).strip())
    if pjg_a >= 20 and pjg_t > 12 and max((len(s) for _, s in _isi_gaya(a.rentang, a.daftar)), default=0) < 0.4 * pjg_a \
            and any(len(s) > 0.9 * pjg_t for _, s in _isi_gaya(rentang, daftar)):
        return "warna/gaya membungkus seluruh kalimat"
    # 3. kode yang di asli berada di tengah kalimat tidak ditumpuk di ujung
    akhir_a = {a.daftar[n - 1] for n in _di_tepi(a.baris[-1], a.jenis)[1]}
    tumpuk = [daftar[n - 1] for n in _di_tepi(baris[-1], jenis)[1]]
    if [k for k in tumpuk if k not in akhir_a and jenis_diam(a.jenis_teks[k])]:
        return "kode jeda menumpuk di akhir"
    return ""


def curiga_letak(asli, tl, pola):
    """Letaknya sah tetapi janggal (rentang warna jauh lebih panjang dari aslinya, atau nama/angka pindah baris): layak ditanya sekali
    lagi ke AI, tidak diubah sendiri. -> 0 (wajar) sampai makin janggal."""
    a = _asli_urai(asli, pola)
    if not a.daftar or not a.sah:
        return 0
    b = _asli_urai(tl, pola)
    n = 0
    pa, pt = max(1, len(_RE_TOK.sub("", a.m).strip())), max(1, len(_RE_TOK.sub("", b.m).strip()))
    ra, rb = _isi_gaya(a.rentang, a.daftar), _isi_gaya(b.rentang, b.daftar)
    for k in {k for k, _ in ra}:
        xa, xb = sorted(len(s) / pa for q, s in ra if q == k), sorted(len(s) / pt for q, s in rb if q == k)
        if len(xa) != len(xb):
            n += 1
            continue
        n += sum(1 for x, y in zip(xa, xb) if y > 2.2 * x + 0.12 or y < 0.25 * x - 0.02)
    akhir = re.compile(r"[.!?。！？]")
    # warna yang berhenti di kata sambung ("Kunci Perak di") padahal aslinya tidak: meleset satu-dua kata
    n += max(0, sum(_sambung(s, True) for _, s in rb) - sum(_sambung(s, True) for _, s in ra))
    if not any(JP.search(s) for _, s in ra):
        n += max(0, sum(_sambung(s, False) for _, s in rb) - sum(_sambung(s, False) for _, s in ra))
    n += max(0, sum(bool(akhir.search(s)) for _, s in rb) - sum(bool(akhir.search(s)) for _, s in ra))
    if len(a.baris) == len(b.baris) > 1:
        la, lb = ([Counter(d[x - 1] for x in isi if not isinstance(x, str) and j[x][0] == "isi") for isi in bb]
                  for bb, d, j in ((a.baris, a.daftar, a.jenis), (b.baris, b.daftar, b.jenis)))
        n += 2 * (la != lb)                                    # nama/angka pindah baris: mengubah arti, bukan cuma warna
    n += 2 * max(0, _lowong(b) - _lowong(a)) + 2 * max(0, _tercecer(b) - _tercecer(a))
    return n


_RE_TERCECER = re.compile(r"[\w)\]\"'”’][.!?。！？]+[\"'”’)]*[ \t]*\ue000+[ \t]*$", re.M)


def _tercecer(x):
    """Nama/angka yang ditumpuk sesudah tanda baca akhir baris: 'Bawakan apel ya.\\N[1]'"""
    return len(_RE_TERCECER.findall("\n".join(
        "".join(s if isinstance(s, str) else "\ue000" if x.jenis[s][0] == "isi" else "" for s in isi) for isi in x.baris)))


_KATA_SAMBUNG = frozenset("di ke dari dan atau yang dengan untuk pada sampai kalau jika tapi tetapi hanya itu ini juga akan sedang tidak "
                          "the a an of to in on at and or with for from by until if but only is are was were will".split())


def _sambung(s, akhir):
    k = re.findall(r"[^\W\d_]+", s.lower())
    return bool(k) and k[-1 if akhir else 0] in _KATA_SAMBUNG


_RE_LOWONG = re.compile(r"(?m)(?:^|[^\s.])[ \t]+[,.!?:;](?!\.)|^[,:;]|[(\[][ \t]*[)\]]|[^\s:]:[ \t]+:")


def _lowong(x):
    """Bekas tempat nama/angka yang tercabut: 'juga diikuti , kan?', ', harganya emas.'"""
    polos = "\n".join("".join(s if isinstance(s, str) else x.daftar[s - 1] if x.jenis[s][0] == "isi" else "" for s in isi) for isi in x.baris)
    return len(_RE_LOWONG.findall(polos))


_RE_AKHIR_KATA = re.compile(r"[.,!?…。、！？]+\s*$")


_RE_AWAL_KATA = re.compile(r"^[\s,.;:、。]+")


def _tutup_sebelum_tanda(asli, tl, pola, a):
    """'\\C[2]buku merah.\\C[0]' -> '\\C[2]buku merah\\C[0].' dan 'Dengar\\C[2], badai' -> 'Dengar, \\C[2]badai' bila di asli
    warnanya tidak memuat tanda baca / spasi itu."""
    b = _asli_urai(tl, pola)
    bar = [list(x) for x in b.baris]
    buka, tutup = {a.daftar[x - 1] for x, _, s, *_ in a.rentang if _RE_AWAL_KATA.search(s)}, \
        {a.daftar[x - 1] for x, _, s, *_ in a.rentang if _RE_AKHIR_KATA.search(s.rstrip())}
    ubah = False
    for x, z, s, *_ in b.rentang:
        if not _terlihat_isi(s):
            continue
        for n, pola_t, maju in ((z, _RE_AKHIR_TEPI, False), (x, _RE_AWAL_KATA, True)):
            if n is None or b.daftar[x - 1] in (buka if maju else tutup) or (not maju and any(y == n for y, *_ in b.rentang)):
                continue
            isi = next(r for r in bar if n in r)
            p = isi.index(n)
            q = p + 1 if maju else p - 1
            while 0 <= q < len(isi) and not isinstance(isi[q], str) and b.jenis[isi[q]][0] == "diam":
                q += 1 if maju else -1
            if not (0 <= q < len(isi)) or not isinstance(isi[q], str):
                continue
            m = pola_t.search(isi[q])
            if not m or not m.group(0) or m.group(0) == isi[q]:
                continue
            kiri, kanan = (isi[q][:m.end()], isi[q][m.end():]) if maju else (isi[q][:m.start()], isi[q][m.start():])
            isi[q:q + 1] = [kiri, n, kanan]
            isi.pop(p if maju else p + 2)
            ubah = True
    if not ubah:
        return tl
    h = "\n".join("".join(x if isinstance(x, str) else b.daftar[x - 1] for x in isi) for isi in bar)
    return h if not nilai_letak(asli, h, pola, a) else tl


_RE_AKHIR_TEPI = re.compile(r"(?:[.,!?…。、！？]+\s*|\s+)$")


def jenis_diam(j):
    return j[0] == "diam"


def jenis_tutup(rentang):
    return [z is None for _, z, *_ in rentang]


def _susun(polos, letak):
    """polos: [teks per baris]; letak: [(baris, posisi, kode)] terurut -> teks"""
    per = [[] for _ in polos]
    for b, p, k in letak:
        per[b].append((p, k))
    out = []
    for s, xs in zip(polos, per):
        hasil, kini = "", 0
        for p, k in xs:                                        # urutan sisip dipertahankan untuk posisi yang sama
            hasil += s[kini:p] + k
            kini = max(kini, p)
        out.append(hasil + s[kini:])
    return "\n".join(out)


def _celah(baris, daftar, lepas):
    """Baris terurai -> (teks polos per baris, [(baris, posisi, [kode])] celah tempat kode dilepas). Kode yang tidak dilepas
    (nama/angka) tetap di dalam teks polos."""
    polos, celah = [], []
    for b, isi in enumerate(baris):
        s = ""
        for x in isi:
            if isinstance(x, str):
                s += x
            elif lepas(x):
                if celah and celah[-1][0] == b and not s[celah[-1][1]:].strip():
                    celah[-1][2].append(daftar[x - 1])
                else:
                    celah.append((b, len(s), [daftar[x - 1]]))
            else:
                s += daftar[x - 1]
        polos.append(s)
    return polos, celah


def _rapikan_sisa(s):
    return re.sub(r"[ \t]{2,}", " ", s)


_RE_TANDA_BACA = re.compile(r"(?:\.{2,}|[.,!?…~、。！？])+")


def _letak_jeda(teks_a, pos_a, teks_t, penuh=None):
    """Padanan letak jeda di terjemahan: tanda baca ke-n yang sama, atau tanda baca / batas kata terdekat pada perbandingan panjang
    yang sama."""
    penuh = teks_a if penuh is None else penuh
    tanda = list(_RE_TANDA_BACA.finditer(teks_t))
    sesudah_tanda = re.search(r"([.,!?…~、。！？])\s*$", teks_a[:pos_a])
    p = round(len(teks_t) * pos_a / max(1, len(penuh)))
    if sesudah_tanda and tanda:
        if len(tanda) == len(_RE_TANDA_BACA.findall(penuh)):
            return tanda[len(_RE_TANDA_BACA.findall(teks_a[:pos_a])) - 1].end()
        akhir = sesudah_tanda.group(1) not in ",、~"
        cal = [m.end() for m in tanda if (m.group(0)[-1] not in ",、~") == akhir and (m.end() < len(teks_t.rstrip()) or pos_a >= len(penuh.rstrip()))]
        if cal:
            return min(cal, key=lambda x: abs(x - p))
    batas = [m.start() for m in re.finditer(r"\s", teks_t)] + [len(teks_t)]
    return min(batas, key=lambda x: abs(x - p))


def _cari_kata(s, polos, pakai, cari=None):
    """Letak padanan kata berwarna 's' di terjemahan: tulisan yang sama (nama, angka) atau arti yang dikenal (cari)."""
    for c in [s] + [x for x in (cari(s) if cari else ()) if x]:
        c = c.strip()
        if len(c) < 2:
            continue
        cocok = []
        for b, t in enumerate(polos):
            for m in re.finditer(r"(?<!\w)" + re.escape(c) + r"(?!\w)", t, re.I):
                if not any(b == pb and m.start() < pz and m.end() > pa for pb, pa, pz in pakai):
                    cocok.append((b, m.start(), m.end()))
        if cocok:
            return cocok[0]
    return None


def betulkan_letak(asli, tl, pola, cari=None):
    h, st = _betulkan_potong(asli, tl, pola, cari)
    if st and h and h != tl:
        a = _asli_urai(asli, pola)
        h = _tutup_sebelum_tanda(asli, h, pola, a) if a.rentang and a.sah else h
    return h, st


def _potongan(asli, tl, pola, kalimat=False):
    """Kelompok baris terkecil yang kodenya sudah sama dengan kelompok baris aslinya: satu baris yang rusak tidak ikut merusak
    baris lain. kalimat: batasnya juga harus akhir kalimat di kedua teks. -> [(teks asli, terjemahan)] atau None"""
    a, t = asli.split("\n"), tl.split("\n")
    if len(a) != len(t) or len(a) < 2:
        return None
    induk = _asli_urai(asli, pola)
    out, mulai = [], 0
    ca, ct = Counter(), Counter()
    for k in range(len(a)):
        ca.update(lindungi(a[k], pola)[1])
        ct.update(_lindungi_tl_lama(t[k], pola, induk)[1])
        if ca == ct and (not kalimat or k == len(a) - 1 or all(
                re.search(r"[.!?…。！？:：][\"'”’」』)]*\s*$", pola.sub("", x[k])) for x in (a, t))):
            out.append(("\n".join(a[mulai:k + 1]), "\n".join(t[mulai:k + 1])))
            mulai, ca, ct = k + 1, Counter(), Counter()
    return out if mulai == len(a) and len(out) > 1 else None


def _betulkan_potong(asli, tl, pola, cari=None):
    if not tl or tl == asli or not SET.get("rapikan_letak_kode", True) or (pola is not None and not pola.search(asli)):
        return tl, ""
    if not nilai_letak(asli, tl, pola):
        return _betulkan_letak(asli, tl, pola, cari)
    a = _asli_urai(asli, pola)
    m, daftar, _ = _lindungi_tl_lama(tl, pola, a)
    if len(daftar) == len(a.daftar):
        h = _coba_geser(asli, pola, a, _urai(m), daftar)
        if h is not None:
            return h, "betul"
    pot = _potongan(asli, tl, pola)
    if pot:
        hasil = [_betulkan_letak(x, y, pola, cari) for x, y in pot]
        if all(h is not None for h, _ in hasil):
            h = "\n".join(h for h, _ in hasil)
            salah = any(st == "salah" for _, st in hasil)
            if Counter(lindungi(h, pola)[1]) == Counter(_asli_urai(asli, pola).daftar) and (salah or not nilai_letak(asli, h, pola)):
                return h, "salah" if salah else "betul"
    return _betulkan_letak(asli, tl, pola, cari)


def _nilai_penuh(asli, tl, pola):
    return 10 if nilai_letak(asli, tl, pola) else curiga_letak(asli, tl, pola)


def _gabung_terbaik(asli, x, y, pola):
    """Dua percobaan: tiap kalimat diambil dari percobaan yang letak kodenya paling wajar."""
    px, py = _potongan(asli, x, pola, True), _potongan(asli, y, pola, True)
    if not px or not py:
        return None
    bx, by, bagian = {}, {}, asli.split("\n")
    for pot, b in ((px, bx), (py, by)):
        k = 0
        for o, t in pot:
            n = o.count("\n") + 1
            b[(k, k + n)] = t
            k += n
    # batas bersama: potongan yang sama rentangnya di kedua percobaan
    bersama = sorted({0} | ({j for _, j in bx} & {j for _, j in by}))
    out = []
    for i, j in zip(bersama, bersama[1:]):
        o = "\n".join(bagian[i:j])
        cal = ["\n".join(b[r] for r in sorted(b) if i <= r[0] and r[1] <= j) for b in (bx, by)]
        out.append(min(cal, key=lambda t: _nilai_penuh(o, t, pola)))
    h = "\n".join(out)
    return h if tag_sama(asli, h, pola) else None


def _betulkan_letak(asli, tl, pola, cari=None):
    """-> (teks, keadaan). keadaan: '' (sudah wajar / bukan urusan di sini), 'betul' (dibetulkan), 'salah' (letaknya tidak bisa
    dipastikan: teksnya sudah bersih dan aman dimainkan, tetapi warnanya tidak menempel ke kata)."""
    if not tl or tl == asli or not SET.get("rapikan_letak_kode", True) or (pola is not None and not pola.search(asli)):
        return tl, ""
    a = _asli_urai(asli, pola)
    alasan = nilai_letak(asli, tl, pola, a)
    if not alasan:
        h = _tutup_sebelum_tanda(asli, tl, pola, a) if a.rentang and a.sah and tag_sama(asli, tl, pola) else tl
        return h, "betul" if h != tl else ""
    m, daftar, _ = _lindungi_tl_lama(tl, pola, a)
    jenis = {n + 1: a.jenis_teks[k] for n, k in enumerate(daftar)}
    baris = _urai(m)
    tepi = [("".join(a.daftar[n - 1] for n in d), "".join(a.daftar[n - 1] for n in b)) for d, b in a.tepi]
    h = _coba_geser(asli, pola, a, baris, daftar)
    if h is not None:
        return h, "betul"
    berurut = daftar == a.daftar                               # urutannya persis: nomornya bergeser, termasuk kode nama/angka
    for semua in ((True, False) if berurut and any(j[0] == "isi" for j in jenis.values()) else (False,)):
        polos, celah = _celah(baris, daftar, lambda x: semua or jenis[x][0] != "isi")
        kel = [[a.daftar[n - 1] for n in g] for isi in a.inti for g in _kelompok_inti(isi, a.jenis)
               if isinstance(g, list) and (semua or a.jenis[g[0]][0] != "isi")]
        h = _coba_celah(asli, pola, a, polos, celah, kel, tepi, daftar)
        if h is not None:
            return h, "betul"
    polos, celah = _celah(baris, daftar, lambda x: jenis[x][0] != "isi")
    polos = [_rapikan_sisa(s) for s in polos]
    return _pasang_ulang(asli, pola, a, polos, tepi, cari)


def _coba_geser(asli, pola, a, baris, daftar):
    """AI melewatkan k kode pertama (biasanya di baris nama) lalu menomori ulang: kode ke-i sebenarnya kode ke-(i+k), dan k kode
    terakhir ditumpuk di ujung. Diterima hanya bila sesudah digeser balik semuanya wajar."""
    n = len(daftar)
    urut = [x for isi in baris for x in isi if not isinstance(x, str)]
    for k in range(1, min(6, n)):
        if [daftar[x - 1] for x in urut[n - k:]] != a.daftar[n - k:]:
            continue
        pakai, lalu, baru = set(), -1, {}
        for x in urut[:n - k]:
            s = daftar[x - 1]
            c = [i for i in range(n - k) if i not in pakai and a.daftar[i] == s]
            if not c:
                break
            lalu = lalu + 1 if lalu + 1 in c else c[0]
            pakai.add(lalu)
            baru[x] = a.daftar[lalu + k]
        else:
            buang = set(urut[n - k:])
            h = "".join(a.daftar[:k]) + "\n".join("".join(x if isinstance(x, str) else baru[x] for x in isi if x not in buang) for isi in baris)
            if Counter(lindungi(h, pola)[1]) == Counter(a.daftar) and not nilai_letak(asli, h, pola, a) and not curiga_letak(asli, h, pola):
                return h
    return None


def _coba_celah(asli, pola, a, polos, celah, kel, tepi, daftar):
    """Tempat yang dipilih AI sering benar, hanya kodenya yang tertukar: kode dibagikan ulang ke celah yang sama."""
    tengah, pinggir = [], []
    for c in celah:
        b, p, _ = c
        if not polos[b][:p].strip() or not polos[b][p:].strip():
            pinggir.append(c)
        else:
            tengah.append(c)
    if not kel:
        h = pasang_tepi("\n".join(_rapikan_sisa(s) for s in polos), tepi, a.garis)
        return h if not nilai_letak(asli, h, pola, a) else None
    kurang = len(kel) - len(tengah)
    if kurang < 0 or kurang > len(pinggir) or len(pinggir) > 8:
        return None
    terbaik = None
    for tambah in itertools.combinations(pinggir, kurang):
        pilih = sorted(tengah + list(tambah), key=lambda c: (c[0], c[1]))
        h = pasang_tepi(_susun(polos, [(b, p, "".join(k)) for (b, p, _), k in zip(pilih, kel)]), tepi, a.garis)
        if nilai_letak(asli, h, pola, a):
            continue
        tetap = sum(1 for (_, _, lama), k in zip(pilih, kel) if lama == k)
        nilai = (tetap, -sum(len(c[2]) for c in tambah))
        if terbaik is None or nilai > terbaik[0]:
            terbaik = (nilai, h)
    return terbaik and terbaik[1]


def _pasang_ulang(asli, pola, a, polos, tepi, cari):
    """Semua kode gaya/jeda dilepas lalu dipasang dari nol: warna ke kata yang dikenali, jeda ke tanda baca yang sama."""
    letak, pakai, pasti = [], [], True
    inti_kode = {n for isi in a.inti for n in isi if not isinstance(n, str)}
    ujung = (len(polos) - 1, len(polos[-1].rstrip()))
    sisa = []
    for awal, akhir, s, *_ in sorted(a.rentang, key=lambda r: (r[3], -(len(r[2])))):
        if awal not in inti_kode:
            continue
        isi = re.sub(r"\s+", " ", _RE_TOK.sub("", s)).strip()
        h = _cari_kata(isi, polos, pakai, cari) if _terlihat_isi(isi) else None
        if h:
            pakai.append(h)
            letak.append((h[0], h[1], a.daftar[awal - 1]))
            if akhir is not None:
                letak.append((h[0], h[2], a.daftar[akhir - 1]))
        else:
            pasti = pasti and not _terlihat_isi(isi)
            sisa += [awal] + ([akhir] if akhir is not None else [])
    terpasang = Counter(k for _, _, k in letak) + Counter(a.daftar[n - 1] for n in dict.fromkeys(sisa))
    gaya = Counter(a.daftar[n - 1] for n in inti_kode if a.jenis[n][0] == "gaya")
    if terpasang != gaya:                                      # rantai warna (satu kode menutup sekaligus membuka): jangan ditebak
        letak, sisa, pasti = [], [n for n in sorted(inti_kode) if a.jenis[n][0] == "gaya"], False
    letak += [(ujung[0], ujung[1], a.daftar[n - 1]) for n in dict.fromkeys(sisa)]
    for b, isi in enumerate(a.inti):                           # jeda/klik di tengah kalimat
        s = ""
        tb = min(b, len(polos) - 1)
        for x in isi:
            if isinstance(x, str):
                s += x
            elif a.jenis[x][0] == "diam":
                penuh = "".join(y for y in isi if isinstance(y, str))
                letak.append((tb, _letak_jeda(penuh, len(s), polos[tb]), a.daftar[x - 1]))
    urut = sorted(range(len(letak)), key=lambda i: (letak[i][0], letak[i][1], i))
    h = pasang_tepi(_susun(polos, [letak[i] for i in urut]), tepi, a.garis)
    if Counter(lindungi(h, pola)[1]) != Counter(a.daftar):
        return None, "salah"
    return h, "betul" if pasti and not nilai_letak(asli, h, pola, a) else "salah"


def terima_letak(asli, jadi, pola, sebelum=None, cari=None):
    """Hasil AI yang kodenya lengkap -> (teks, nilai janggal, perlu ditanya lagi?). sebelum: (teks, nilai, percobaan ke-) baris ini.
    Yang sedikit janggal ditanya satu kali lagi; yang jelas rusak paling banyak dua kali lagi. Dua jawaban yang sama persis dianggap
    benar. Yang dipakai selalu yang paling wajar dari semua percobaan."""
    b, st = betulkan_letak(asli, jadi, pola, cari)
    if b is None:
        b, st = jadi, "salah"
    nilai = 10 if st == "salah" else curiga_letak(asli, b, pola)
    ke = sebelum[2] + 1 if sebelum else 1
    if sebelum and b == sebelum[0] and nilai < 10:
        return b, nilai, False
    if sebelum:
        calon = [(nilai, b), (sebelum[1], sebelum[0])]
        if nilai and sebelum[1]:
            h = _gabung_terbaik(asli, sebelum[0], b, pola)
            if h:
                calon.insert(0, (_nilai_penuh(asli, h, pola), h))
        nilai, b = min(calon, key=lambda x: x[0])
    return b, nilai, bool(nilai) and ke < (3 if nilai >= 2 else 2)


def arti_sorotan(es, pola):
    """Kata berwarna -> terjemahannya, dipelajari dari baris lain di game ini yang letak kodenya wajar, ditambah nama/istilah
    pendek yang sudah diterjemahkan. -> fungsi cari(kata) untuk betulkan_letak."""
    peta = {}
    for e in es:
        o, t = e.get("original") or "", e.get("translation") or ""
        if not t.strip():
            continue
        if len(o) <= 40 and "\n" not in o and not pola.search(o):
            peta.setdefault(o.strip().lower(), Counter())[t.strip()] += 1
            continue
        if t == o or len(o) > 600 or not pola.search(o) or not tag_sama(o, t, pola):
            continue
        a = _asli_urai(o, pola)
        if not a.rentang or nilai_letak(o, t, pola, a):
            continue
        b = _asli_urai(t, pola)
        ra, rb = _isi_gaya(a.rentang, a.daftar), _isi_gaya(b.rentang, b.daftar)
        if [k for k, _ in ra] == [k for k, _ in rb]:
            for (_, x), (_, y) in zip(ra, rb):
                if 2 <= len(x) <= 40 and y and "{" not in x + y:
                    peta.setdefault(x.lower(), Counter())[y] += 1

    def cari(s):
        c = peta.get(s.strip().lower())
        out = [t for t, _ in c.most_common(4)] if c else []
        return out + [v for k, v in (globals().get("ISTILAH") or {}).items() if k.strip().lower() == s.strip().lower()]
    return cari


def rapikan_letak_semua(es, pola, catat=True):
    """Terjemahan yang sudah ada: kode yang salah tempat dibetulkan tanpa AI. Suntinganmu sendiri, yang ditandai 'Sudah oke', dan
    yang dikunci tidak disentuh. -> (dibetulkan, hanya dibersihkan: warnanya belum menempel ke kata)."""
    if pola is None or not SET.get("rapikan_letak_kode", True):
        return 0, 0
    rusak = []
    for e in es:
        o, t = e.get("original") or "", e.get("translation") or ""
        if t.strip() and t != o and e.get("sumber") != "manual" and e.get("tanda") not in ("ok", "kunci") and pola.search(o) \
                and nilai_letak(o, t, pola):
            rusak.append(e)
    if not rusak:
        return 0, 0
    cari = arti_sorotan(es, pola)
    n = s = 0
    for e in rusak:
        o, t = e["original"], e["translation"]
        b, st = betulkan_letak(o, t, pola, cari)
        if not b or b == t or not tag_sama(o, b, pola):
            continue
        if st == "salah" and nilai_letak(o, t, pola) not in _LETAK_MENGGANGGU:
            continue                                           # hanya warnanya yang meragukan: biarkan, ditandai di Cek mutu
        e["translation"] = b
        if catat:
            catat_riwayat(e, t, e.get("sumber") or "")
        n += st == "betul"
        s += st == "salah"
    return n, s


# letak yang membuat kata hilang atau kode tampil/berjalan di tengah kalimat: dibersihkan walau warnanya belum bisa dipastikan
_LETAK_MENGGANGGU = ("kode menempel ke kata", "kode awal baris tidak di awal", "kode akhir baris tidak di akhir",
                     "kode jeda pindah ke awal baris", "kode jeda menumpuk di akhir")


def hitung_letak(es, pola):
    """Banyak terjemahan yang letak kodenya masih salah sesudah dirapikan (muncul di Cek mutu: 'Kode salah tempat')."""
    return sum(1 for e in es if (e.get("translation") or "").strip() and e["translation"] != e.get("original") and e.get("sumber") != "manual"
               and e.get("tanda") not in ("ok", "kunci") and pola.search(e.get("original") or "")
               and nilai_letak(e["original"], e["translation"], pola))
