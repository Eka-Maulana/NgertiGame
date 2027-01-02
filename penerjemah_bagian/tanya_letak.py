# Bagian dari penerjemah.py (tanya letak kode ke AI). Jangan diimpor sendiri: lihat BAGIAN di penerjemah.py.
# ==========================================================
# TANYA LETAK
# Kalimat dengan banyak kode: terjemahannya sudah benar, yang sering meleset hanya letak warna dan nama/angkanya. Menerjemahkan ulang
# mengubah kalimatnya dan bisa meleset di tempat lain. Di sini terjemahannya TIDAK diubah; AI hanya ditanya "kata berwarna ini yang mana di
# terjemahan?", puluhan kalimat dalam satu permintaan. Jawabannya dicocokkan dengan letak yang sekarang: dua yang sama dipakai, yang
# berbeda ditanya sekali-dua kali lagi.
# ==========================================================
_RE_ADA_JAWABAN = re.compile(r"^\W*\d+\s*[.:]\s*\d+\s*[=:|]\s*\S", re.M)
_RE_SOAL = re.compile(r"^\W*(\d+)\s*[.:]\s*(\d+)\s*[=:|]\s*(.+?)\s*$")
_RE_TANDA_SOAL = re.compile(r"</?\s*\d+\s*>|\{\s*\d+\s*\}")
LETAK_RUMIT = 2              # mulai sekian warna/nama/angka dalam satu teks, letaknya selalu dicocokkan


class SoalLetak:
    """Satu terjemahan yang letak kodenya dicocokkan. butir: [(jenis 'gaya'|'isi', token asli | rentang, {token isi di dalamnya})]"""


def _padat(s):
    return re.sub(r"[ \t\u3000]", "", s)


def soal_letak(asli, tl, pola):
    """-> SoalLetak atau None (tidak ada yang perlu ditanyakan / susunan kodenya tidak biasa)."""
    a = _asli_urai(asli, pola)
    if not a.daftar or not a.sah:
        return None
    m, daftar, _ = _lindungi_tl_lama(tl, pola, a)
    if Counter(daftar) != Counter(a.daftar):
        return None
    s = SoalLetak()
    s.a, s.asli, s.tl, s.pola = a, asli, tl, pola
    inti = {n for isi in a.inti for n in isi if not isinstance(n, str)}
    if any(x in inti for x in a.liar):
        return None
    urut = [(b, p, x) for b, isi in enumerate(a.baris) for p, x in enumerate(isi) if not isinstance(x, str)]
    letak = {x: (b, p) for b, p, x in urut}
    s.butir, s.ikut, tanda = [], [], {}
    for r in sorted((r for r in a.rentang if r[0] in inti), key=lambda r: r[3]):
        if r[1] is None or r[1] not in inti:
            return None
        dalam = frozenset(x for x, q in letak.items() if r[3] < q < r[4] and a.jenis[x][0] == "isi")
        if _terlihat_isi(r[2]) or (not dalam and r[2].strip()):
            s.butir.append(("gaya", r, dalam))
        elif dalam:
            s.ikut.append((r, dalam))                          # warna yang hanya membungkus nama/angka: ikut nama/angkanya
        else:
            return None
    s.butir += [("isi", x, frozenset()) for b, p, x in urut if a.jenis[x][0] == "isi"]
    s.butir.sort(key=lambda u: u[1][3] if u[0] == "gaya" else letak[u[1]])
    if not s.butir:
        return None
    for k, u in enumerate(s.butir, 1):
        if u[0] == "isi":
            tanda[u[1]] = ["{%d}" % k]
        else:
            tanda.setdefault(u[1][1], []).insert(0, f"</{k}>")
            tanda.setdefault(u[1][0], []).append(f"<{k}>")
    s.soal = "\n".join("".join(x if isinstance(x, str) else "".join(tanda.get(x, ())) for x in isi).strip() for isi in a.baris)
    # terjemahan tanpa kode, dan letak kodenya sekarang (dihitung tanpa spasi)
    jenis = {n + 1: a.jenis_teks[k] for n, k in enumerate(daftar)}
    bar = _urai(m)
    teks, pos, sela = "", {}, {}
    for b, isi in enumerate(bar):
        teks += "\n" if b else ""
        for p, x in enumerate(isi):
            if isinstance(x, str):
                teks += x
            else:
                pos[x] = len(_padat(teks))
                kiri, kanan = (isi[p - 1] if p else ""), (isi[p + 1] if p + 1 < len(isi) else "")
                sela[x] = (isinstance(kiri, str) and kiri[-1:].isspace(), isinstance(kanan, str) and kanan[:1].isspace())
    s.polos = "\n".join(re.sub(r"[ \t]+", " ", x).strip() for x in teks.split("\n"))
    s.padat = _padat(s.polos)
    s.kini = {"isi": {}, "gaya": {}, "diam": {}}
    for x, p in pos.items():
        if jenis[x][0] != "gaya":
            s.kini[jenis[x][0]].setdefault(daftar[x - 1], []).append((p, *sela[x]))
    for r in _rentang_lk(bar, jenis)[0]:
        if r[1] is not None:
            s.kini["gaya"].setdefault(daftar[r[0] - 1], []).append(_ketat(s, pos[r[0]], pos[r[1]]))
    return s


def _ketat(s, p, q):
    """Tepi rentang tanpa baris baru."""
    while p < q and s.padat[p] == "\n":
        p += 1
    while q > p and s.padat[q - 1] == "\n":
        q -= 1
    return p, q


def _batas_kata(s, p, q):
    """Potongan p..q di teks tanpa spasi tidak memotong kata."""
    h = re.compile(r"[A-Za-z0-9\u00c0-\u024f\u0400-\u04ff\uac00-\ud7af]")
    if not hasattr(s, "putus"):
        s.putus, n = {0}, 0
        for c in s.polos:
            if c in " \t\u3000":
                s.putus.add(n)
            else:
                n += 1
    return all(x in s.putus or x in (0, len(s.padat)) or not (h.match(s.padat[x - 1]) and h.match(s.padat[x])) for x in (p, q))


def _tempat(s, cari, dekat, asal=None, geser=0, tepi=""):
    """Semua letak 'cari' (tanpa spasi) di terjemahan. Kata yang muncul beberapa kali: didahulukan yang barisnya sama dengan di asli (asal),
    lalu yang di awal/akhir baris bila potongannya memang di sana (tepi), lalu yang terdekat ke 'dekat'."""
    c, t, out, p = _padat(cari).lower(), s.padat.lower(), [], 0
    if len(t) != len(s.padat) or not c:
        return []
    while (p := t.find(c, p)) >= 0:
        out.append(p)
        p += 1
    out = [p for p in out if _batas_kata(s, p, p + len(c))]
    if len(out) > 1 and asal is not None and s.padat.count("\n") + 1 == len(s.a.baris):
        out = [p for p in out if _baris_ke(s, p + geser) == asal] or out
    if len(out) > 1 and "a" in tepi:
        out = [p for p in out if p == 0 or s.padat[p - 1] == "\n"] or out
    if len(out) > 1 and "z" in tepi:
        out = [p for p in out if p + len(c) == len(s.padat) or s.padat[p + len(c)] == "\n"] or out
    return sorted(out, key=lambda p: min(abs(p - d) for d in dekat))


def jawab_letak(s, k, teks):
    """Jawaban AI untuk butir ke-k -> letak: ('gaya') (awal, akhir) | ('isi') (letak, spasi kiri, spasi kanan); None bila tidak cocok."""
    jenis, x, _ = s.butir[k]
    teks = re.sub(r"(?i)\s*<br\s*/?>\s*", "\n", teks).strip().strip("\"“”`")
    kira = [round(len(s.padat) * (x[3][0] + 1 if jenis == "gaya" else 1) / (len(s.a.baris) + 1))]
    if jenis == "gaya":
        w = _RE_TANDA_SOAL.sub("", teks).strip()
        dekat = [p for p, _ in s.kini["gaya"].get(s.a.daftar[x[0] - 1], ())] or kira
        for c in (w, w.strip(" .,!?\"'“”「」")):
            t = _tempat(s, c, dekat, x[3][0])
            if t:
                return _ketat(s, t[0], t[0] + len(_padat(c)))
        return None
    m = re.search(r"\{\s*%d\s*\}" % (k + 1), teks)
    if not m:
        return None
    kiri, kanan = teks[:m.start()], teks[m.end():]
    sela = (kiri[-1:].isspace(), kanan[:1].isspace())
    kiri, kanan = (_padat(_RE_TANDA_SOAL.sub("", v)) for v in (kiri, kanan))
    asal = next(b for b, isi in enumerate(s.a.baris) if x in isi)
    dekat = [p for p, *_ in s.kini["isi"].get(s.a.daftar[x - 1], ())] or kira
    for c, maju in ((kiri + kanan, len(kiri)), (kiri + "\n" + kanan, len(kiri) + 1)):
        t = _tempat(s, c, [d - maju for d in dekat], asal, maju, ("a" if not kiri else "") + ("z" if not kanan else "")) if c.strip() else []
        if t:
            return (t[0] + maju, *sela)
    return None


def _sama_letak(s, jenis, a, b):
    if jenis == "isi":
        return a[0] == b[0]
    beda = s.padat[min(a[0], b[0]):max(a[0], b[0])] + s.padat[min(a[1], b[1]):max(a[1], b[1])]
    return not re.search(r"\w", beda) and a[0] < b[1] and b[0] < a[1]


def _baris_ke(s, p):
    return s.padat.count("\n", 0, p)


def _wajar_kini(s, k, y):
    """Letak sekarang boleh ikut 'memberi suara': barisnya sama dengan aslinya dan nama/angkanya tidak menempel ke kata."""
    jenis, x, _ = s.butir[k]
    asal = x[3][0] if jenis == "gaya" else next(b for b, isi in enumerate(s.a.baris) if x in isi)
    if s.padat.count("\n") + 1 == len(s.a.baris) and asal not in (_baris_ke(s, y[0]), _baris_ke(s, y[1] if jenis == "gaya" else y[0])):
        return False
    if jenis == "gaya":
        return True
    huruf = re.compile(r"[A-Za-z\u00c0-\u024f]")
    isi = s.a.baris[asal]
    p = isi.index(x)
    kiri, kanan = (isi[p - 1] if p else ""), (isi[p + 1] if p + 1 < len(isi) else "")
    asli_k, asli_n = isinstance(kiri, str) and huruf.match(kiri[-1:] or " "), isinstance(kanan, str) and huruf.match(kanan[:1] or " ")
    return not ((not y[1] and not asli_k and y[0] and huruf.match(s.padat[y[0] - 1]))
                or (not y[2] and not asli_n and y[0] < len(s.padat) and huruf.match(s.padat[y[0]])))


def _bentrok(s, i, j, a, b):
    """Dua warna yang di aslinya terpisah jatuh di kata yang sama."""
    (ra, rb) = (s.butir[i][1], s.butir[j][1])
    bersarang = (ra[3] < rb[3] and rb[4] < ra[4]) or (rb[3] < ra[3] and ra[4] < rb[4])
    return not bersarang and a[0] < b[1] and b[0] < a[1]


def _suara_letak(s, jawaban):
    """-> {butir: [[letak, banyak suara], ..]} terbanyak dulu. Letak sekarang = satu suara."""
    out, sisa = {}, {}
    for k, (jenis, x, _) in enumerate(s.butir):
        kode = s.a.daftar[(x[0] if jenis == "gaya" else x) - 1]
        kini = sisa.setdefault((jenis, kode), list(s.kini[jenis].get(kode, ())))
        hit = []
        for v in (j[k] for j in jawaban if j.get(k) is not None):
            h = next((h for h in hit if _sama_letak(s, jenis, h[0], v)), None)
            if h:
                h[1] += 1
            else:
                hit.append([v, 1])
        for h in sorted(hit, key=lambda h: -h[1]):
            y = next((y for y in kini if _sama_letak(s, jenis, y, h[0]) and _wajar_kini(s, k, y)), None)
            if y is not None:
                kini.remove(y)
                h[0], h[1] = y, h[1] + 1
                break
        out[k] = sorted(hit, key=lambda h: -h[1])
    return out


def putuskan_letak(s, jawaban):
    """jawaban: [{butir: letak}] per putaran -> ({butir: letak yang disepakati dua suara}, [butir yang belum sepakat])"""
    suara = _suara_letak(s, jawaban)
    pasti = {k: h[0] for k, h in suara.items() if h and h[0][1] >= 2 and (len(h) < 2 or h[0][1] > h[1][1])}
    gaya = [k for k in pasti if s.butir[k][0] == "gaya"]
    lepas = set()
    for i, j in itertools.combinations(gaya, 2):
        if _bentrok(s, i, j, pasti[i][0], pasti[j][0]):        # salah satunya pasti keliru: butuh satu suara lagi
            kalah = [k for k in (i, j) if pasti[k][1] < 3] or [i, j]
            lepas.update(kalah)
    pasti = {k: v[0] for k, v in pasti.items() if k not in lepas}
    return pasti, [k for k in range(len(s.butir)) if k not in pasti]


def susun_letak(s, letak):
    """Terjemahan dengan kode di letak yang dipilih. -> teks atau None bila susunannya tidak wajar."""
    a = s.a
    if any(k not in letak for k in range(len(s.butir))):
        return None
    isi = {s.butir[k][1]: v for k, v in letak.items() if s.butir[k][0] == "isi"}
    rentang = [(s.butir[k][1], list(v), s.butir[k][2]) for k, v in letak.items() if s.butir[k][0] == "gaya"]
    for r, dalam in s.ikut:
        ps = [isi[x][0] for x in dalam]
        rentang.append((r, [min(ps), max(ps)], dalam))
    buka = {r[0]: v for r, v, _ in rentang}
    for r, v, _ in rentang:                                    # rantai warna: penutupnya sekaligus membuka warna berikutnya
        if r[1] in buka:
            q = buka[r[1]][0]
            if q < v[1] - 2 or re.search(r"\w", s.padat[min(v[1], q):max(v[1], q)]):
                return None
            v[1] = q
    n = len(s.padat)
    tutup_k, tutup_i, buka_i, buka_n, angka = ({} for _ in range(5))
    for r, (p, q), dalam in sorted(rentang, key=lambda y: y[0][3]):
        if not 0 <= p <= q <= n:
            return None
        di_p, di_q = [x for x in dalam if isi[x][0] == p], [x for x in dalam if isi[x][0] == q]
        (buka_i.setdefault(min(di_p), []) if di_p else buka_n.setdefault(p, [])).append(a.daftar[r[0] - 1])
        if r[1] not in buka:
            (tutup_i.setdefault(max(di_q), []) if di_q else tutup_k.setdefault(q, [])).insert(0, a.daftar[r[1] - 1])
    for x in sorted(isi):
        angka.setdefault(isi[x][0], []).append(x)
    for b, (kode, p) in _jeda_soal(s):
        tutup_k.setdefault(p, []).append(kode)
    out, c = "", 0

    def sela(p, spasi):
        h = "".join(tutup_k.get(p, ()))
        if p not in angka:
            return h + spasi + "".join(buka_n.get(p, ()))
        for j, x in enumerate(angka[p]):
            _, kiri, kanan = isi[x]
            if kiri and not h.endswith(" "):
                h += " "
            h += "".join(buka_i.get(x, ())) + a.daftar[x - 1] + "".join(tutup_i.get(x, ()))
            h += " " if kanan else ""
        return h + "".join(buka_n.get(p, ()))
    spasi = ""
    for ch in s.polos:
        if ch in " \t\u3000":
            spasi += ch
            continue
        out += sela(c, spasi) + ch
        spasi, c = "", c + 1
    out += sela(c, spasi)
    out = "\n".join(x.strip(" ") for x in out.split("\n"))
    tepi = [("".join(a.daftar[y - 1] for y in d), "".join(a.daftar[y - 1] for y in t)) for d, t in a.tepi]
    h = pasang_tepi(out, tepi, a.garis)
    if Counter(lindungi(h, s.pola)[1]) != Counter(a.daftar) or nilai_letak(s.asli, h, s.pola) or not tag_sama(s.asli, h, s.pola):
        return None
    return h


def _jeda_soal(s):
    """Jeda/klik di tengah kalimat: di tanda baca yang sama, atau di letaknya sekarang."""
    bs, out = s.polos.split("\n"), []
    sisa = {k: [p for p, *_ in v] for k, v in s.kini["diam"].items()}
    awal = [0]
    for x in bs:
        awal.append(awal[-1] + len(_padat(x)) + 1)
    for b, isi in enumerate(s.a.inti):
        t, penuh = "", "".join(y for y in isi if isinstance(y, str))
        for x in isi:
            if isinstance(x, str):
                t += x
            elif s.a.jenis[x][0] == "diam":
                kode, tb = s.a.daftar[x - 1], min(b, len(bs) - 1)
                p = awal[tb] + len(_padat(bs[tb][:_letak_jeda(t, len(t), bs[tb], penuh)]))
                if not re.search(r"[.,!?…~、。！？]\s*$", t) and sisa.get(kode):
                    p = min(sisa[kode], key=lambda y: abs(y - p))
                out.append((b, (kode, p)))
    return out


def perlu_dicocokkan(asli, tl, pola, minimal=None):
    """Terjemahan yang letak kodenya perlu dicocokkan dengan AI: masih salah/janggal, atau kodenya banyak. -> SoalLetak atau None"""
    if not SET.get("rapikan_letak_kode", True) or not pola.search(asli) or not tl or tl == asli:
        return None
    s = soal_letak(asli, tl, pola)
    if s and (len(s.butir) >= (minimal or LETAK_RUMIT) or nilai_letak(asli, tl, pola) or curiga_letak(asli, tl, pola)):
        return s
    return None


def prompt_letak(soal):
    """soal: [(nomor, SoalLetak, [butir yang ditanyakan])]"""
    t = ("Terjemahan game di bawah sudah benar, JANGAN diubah. Tugasmu hanya mencocokkan tanda di ASLI dengan kata di TL.\n"
         "- <1>kata</1> = kata berwarna: tulis potongan TL yang artinya sama dengan kata itu, disalin persis.\n"
         "- {2} = nama/angka yang belum ada di TL: tulis satu-dua kata TL sebelum tempatnya, lalu {2}, lalu satu-dua kata sesudahnya.\n"
         "Balas HANYA baris 'nomor.tanda=jawaban' untuk semua tanda yang diminta.\n"
         "Contoh:\n7 ASLI: Bring <1>two apples</1> to {2} at <3>night</3>.\n7 TL: Malam hari nanti bawa dua apel ke ya.\n7 TANDA: 1, 2, 3\n"
         "7.1=dua apel\n7.2=ke {2} ya\n7.3=Malam hari\n\n")
    for n, s, ks in soal:
        t += f"{n} ASLI: {s.soal}\n{n} TL: {s.polos}\n".replace("\n", "<BR>").replace(f"<BR>{n} TL:", f"\n{n} TL:")[:-4] + "\n" \
            + f"{n} TANDA: " + ", ".join(str(k + 1) for k in ks) + "\n"
    return t


def urai_jawaban_letak(teks, soal):
    """-> {nomor: {butir: letak}}"""
    peta, out = {n: s for n, s, _ in soal}, {}
    for b in (teks or "").splitlines():
        m = _RE_SOAL.match(b)
        if m and int(m.group(1)) in peta and 0 < int(m.group(2)) <= len(peta[int(m.group(1))].butir):
            s, k = peta[int(m.group(1))], int(m.group(2)) - 1
            v = jawab_letak(s, k, m.group(3))
            if v is not None:
                out.setdefault(int(m.group(1)), {})[k] = v
    return out


def pilih_letak(s, jawaban):
    """Sesudah semua putaran: yang disepakati, sisanya jawaban AI pertama yang wajar atau letak sekarang. -> teks (bisa sama dengan
    s.tl) dan apakah semuanya sepakat."""
    pasti, belum = putuskan_letak(s, jawaban)
    suara, pakai = _suara_letak(s, jawaban), dict(pasti)
    for k in belum:
        jenis, x, _ = s.butir[k]
        calon = [h[0] for h in suara[k]] + list(s.kini[jenis].get(s.a.daftar[(x[0] if jenis == "gaya" else x) - 1]) or ())
        if jenis == "gaya":
            calon = [v for v in calon if not any(s.butir[j][0] == "gaya" and _bentrok(s, k, j, v, w) for j, w in pakai.items())] or calon
        if not calon:
            return s.tl, False
        pakai[k] = calon[0]
    h = susun_letak(s, pakai)
    return (h or s.tl), bool(h) and not belum


SISTEM_LETAK = "Kamu mencocokkan kata berwarna dan nama/angka di kalimat game dengan terjemahannya. Jawab hanya dengan format yang diminta."
LETAK_PUTARAN, LETAK_PER_KIRIM, LETAK_HURUF = 4, 30, 9000
LETAK_TUNGGU, LETAK_TUNGGU_LAIN, LETAK_TOTAL = 120, 40, 180   # detik per kiriman, mencari model pembanding, dan seluruh tahap:
#                           pekerjaan tambahan ini tidak boleh menahan terjemahan yang sudah jadi


def _sidik_letak(e):
    return zlib.crc32(((e.get("original") or "") + "\0" + (e.get("translation") or "")).encode("utf-8", "replace"))


def _bagi_soal(daftar):
    out, n = [[]], 0
    for x in daftar:
        h = len(x[1].soal) + len(x[1].polos) + 40
        if out[-1] and (len(out[-1]) >= LETAK_PER_KIRIM or n + h > LETAK_HURUF):
            out.append([])
            n = 0
        out[-1].append(x)
        n += h
    return [x for x in out if x]


def tandai_tunggu_letak(pr):
    """Sebelum menerjemahkan: baris kosong berkode banyak ditandai 'letak_tunggu', jadi yang terhenti (kuota habis) tetap dicocokkan di
    jalan berikutnya, dan terjemahan lama yang sudah ada tidak ditanyakan semua."""
    if not SET.get("rapikan_letak_kode", True) or not ada_teks(pr):
        return 0
    data, pola, n = muat_teks(pr), pola_engine(pr), 0
    for e in data["entries"]:
        if not e.get("letak_tunggu") and not (e.get("translation") or "").strip() and len(pola.findall(e.get("original") or "")) >= 2:
            e["letak_tunggu"] = 1
            n += 1
    if n:
        simpan_teks(pr, data)
    return n


def _ai_siap():
    if os.environ.get("PENERJEMAH_TES"):
        return True
    try:
        return bool(ambil_kolam().kombinasi)
    except Exception:
        return False


def cocokkan_letak(pr, ids=None, riwayat=True, minimal=None):
    """Letak warna/nama/angka di terjemahan berkode banyak atau janggal dicocokkan dengan AI; kata-kata terjemahannya tidak diubah.
    ids: hanya baris ini (None: yang baru diterjemahkan, 'letak_tunggu'). minimal: jumlah tanda yang membuat kalimat selalu dicocokkan
    (yang letaknya janggal selalu ikut); mode Hemat kuota memakai batas lebih tinggi. Yang sudah dicocokkan dan tidak berubah tidak ditanya lagi. -> (dibetulkan, dicocokkan)"""
    data = muat_entries(pr)
    if not data or not SET.get("rapikan_letak_kode", True):
        return 0, 0
    es, pola = data["entries"], pola_engine(pr)
    if minimal is None and SET.get("mode_mesin", "ai") == "cadangan":
        minimal = LETAK_RUMIT + 2
    kelompok = {}
    for i in ([i for i, e in enumerate(es) if e.get("letak_tunggu")] if ids is None else sorted(ids)):
        e = es[i] if i < len(es) else {}
        o, t = e.get("original") or "", e.get("translation") or ""
        if t.strip() and t != o and e.get("sumber") != "manual" and e.get("tanda") not in ("ok", "kunci") and not e.get("dilewati") \
                and pola.search(o) and e.get("letak_cek") != _sidik_letak(e):
            kelompok.setdefault((o, t), []).append(i)
    soal = [(n, s, k) for n, (k, s) in enumerate(((k, perlu_dicocokkan(*k, pola, minimal)) for k in kelompok), 1) if s]
    if not soal or not _ai_siap():
        return 0, 0
    UI.langkah("Mencocokkan letak warna & nama")
    print(f"  [Letak kode] {len(soal)} kalimat berkode dicocokkan letak warna & namanya (kata-katanya tidak diubah)...")
    jawaban = {n: [] for n, _, _ in soal}
    belum = {n: list(range(len(s.butir))) for n, s, _ in soal}
    pernah = set()                                             # model yang sudah menjawab: putaran berikutnya dari model lain bila ada
    tetap = pengecek_kecuali()

    def kirim(bag):
        """-> ([(bagian, hasil | None)], habis?). Model pembanding dicari sebentar saja; tidak ada yang siap = model yang sudah
        terbukti menjawab ditanya sekali lagi (dulu berburu semua model yang kuotanya habis, bisa lebih dari 30 menit)."""
        teks = label = st = None
        for jauhi, detik in ([(tetap | lain, LETAK_TUNGGU_LAIN)] if lain else []) + [(tetap, LETAK_TUNGGU)]:
            detik = min(detik, selesai - time.time())
            if detik < 5:
                break
            lancar = KOLAM.model_lancar(jauhi) if hasattr(KOLAM, "model_lancar") else ()
            teks, label, st = panggil_ai(prompt_letak(bag), SISTEM_LETAK, suhu=0.1, baris=sum(len(x[2]) for x in bag), hindari=jauhi,
                                         maks_detik=detik, tegas=True, bentuk=_RE_ADA_JAWABAN, **({"dahulukan": lancar} if lancar else {}))
            if st == "OK" or BERHENTI.is_set():
                break
        if st == "OK":
            pernah.add(next((f"{c['prov']}:{c['model']}" for c in getattr(KOLAM, "kombinasi", ()) if c["id"] == label), label))
            return [(bag, urai_jawaban_letak(teks, bag))], False
        if st == "BLOK" and len(bag) > 1 and not BERHENTI.is_set():
            a, x = kirim(bag[:len(bag) // 2])
            b, y = kirim(bag[len(bag) // 2:])
            return a + b, x or y
        # waktunya habis tetapi masih ada model yang belum dicoba: putaran berikutnya mencoba lagi sampai LETAK_TOTAL
        return [(bag, {} if st == "BLOK" else None)], st != "BLOK" and (selesai - time.time() < 20 or not _ada_model_lain(tetap))

    habis, selesai = False, time.time() + LETAK_TOTAL
    for ke in range(LETAK_PUTARAN):
        bagian = _bagi_soal([(n, s, belum[n]) for n, s, _ in soal if belum[n]])
        if not bagian or habis or BERHENTI.is_set():
            break
        lain = set(pernah) if _ada_model_lain(pernah | tetap) else set()
        with ThreadPoolExecutor(max_workers=max(1, min(len(bagian), jumlah_pekerja()))) as ex:
            for hasil, h in ex.map(kirim, bagian):
                habis = habis or h
                for bag, jw in hasil:
                    for n, s, _ in bag if jw is not None else ():
                        jawaban[n].append(jw.get(n, {}))
                        belum[n] = putuskan_letak(s, jawaban[n])[1]
    betul = cek = 0
    for n, s, k in soal:
        if not jawaban[n] or (belum[n] and len(jawaban[n]) < 2 and (habis or BERHENTI.is_set())):
            continue                                           # terhenti sebelum ada jawaban pembanding: dilanjutkan lain kali
        teks, _ = pilih_letak(s, jawaban[n])
        cek += 1
        for i in kelompok[k]:
            e = es[i]
            if teks != e["translation"]:
                lama, e["translation"] = e["translation"], teks
                if riwayat:
                    catat_riwayat(e, lama, e.get("sumber") or "")
                betul += 1
            e["letak_cek"] = _sidik_letak(e)
            e.pop("letak_tunggu", None)
    if cek:
        simpan_teks(pr, data)
    print(f"  [Letak kode] {cek} kalimat dicocokkan, {betul} letaknya dibetulkan"
          + (f"; {len(soal) - cek} dilanjutkan saat Terjemahkan berikutnya ({'dihentikan' if BERHENTI.is_set() else 'AI sedang tidak menjawab atau kuota habis'})." if cek < len(soal) else "."))
    return betul, cek


def _ada_model_lain(pakai):
    """Masih ada model siap selain yang sudah menjawab?"""
    try:
        kol = ambil_kolam()
        return any(c["id"] not in kol.mati and c["key"] not in kol.key_mati and f"{c['prov']}:{c['model']}" not in pakai
                   and not model_kecil(c["model"]) for c in kol.kombinasi)
    except Exception:
        return False
