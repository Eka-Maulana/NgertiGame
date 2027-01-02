# ---------- teks yang dipakai KODE game, bukan pemain: pemisah kolom tabel, baris nama kolom, string kode asli di game
# yang sudah ditambal (patch bahasa), aset mesin Unity. Kalau ikut diterjemahkan, game berhenti dengan
# NullReferenceException / layar kosong saat mulai. ----------
KOMA_TIRU = "\u201a"                                        # "‚": dipakai penambal supaya koma kalimat tidak memecah kolom CSV
_RE_KOMA_TIRU = re.compile(r"[^\W_][\"'.!?)\]]?\u201a(?=\s|$|<)")      # bukan kutip pembuka Jerman (‚kata‘)
_RE_SEL_KUTIP = re.compile(r'(?:^|,)"', re.M)
_KOMA = {"proyek": False, "paksa": False}                   # diisi siapkan_koma() sebelum Inject


def siapkan_koma(pr, entries):
    """Catat apakah tabel game ini memakai koma tiruan (bukti dari teks aslinya), atau dipaksa oleh pemulih game macet."""
    n = 0
    for e in entries or ():
        if str(e.get("path", "")).startswith(("al/k", "al/l", "c/", "l/")) and _RE_KOMA_TIRU.search(e.get("original") or ""):
            n += 1
            if n >= 5:
                break
    _KOMA["proyek"] = n >= 5
    _KOMA["paksa"] = bool(aturan_aman(pr).get("koma_tabel"))


def koma_ditiru(teks):
    """Koma biasa di terjemahan harus ditulis sebagai koma tiruan di file ini? (pembaca tabelnya tidak mengenal tanda kutip)"""
    if teks.lstrip("\ufeff \r\n\t")[:1] in ("{", "[", "<"):
        return False
    if _KOMA["proyek"] or len(_RE_KOMA_TIRU.findall(teks)) >= 3:
        return True
    return _KOMA["paksa"] and not _RE_SEL_KUTIP.search(teks)


def jaga_koma(o, tl):
    """Terjemahan tanpa koma pemisah tambahan. Baris yang aslinya sudah berkoma (mis. '1,1,,Kalimat,0') dijaga
    jumlah komanya; kalau tidak bisa, teks aslinya yang dikembalikan."""
    n = o.count(",")
    if tl.count(",") <= n:
        return tl
    if not n:
        return tl.replace(",", KOMA_TIRU)
    baru = re.sub(r",(?=\s|$|[\"'<])", KOMA_TIRU, tl)
    return baru if baru.count(",") <= n or not re.search(r",[\d\-,]|,$", o) else o


def jaga_daftar(o, tl):
    """Daftar yang dipecah kode game menurut pemisahnya ("Yes|No|Maybe", "Sword,Shield,Potion"): jumlah isi tetap dan
    tanpa spasi tambahan di sekitar pemisah. -> terjemahan yang aman, atau None bila jumlahnya berubah. Kalimat biasa
    (koma diikuti spasi, angka ribuan, diakhiri tanda baca) dikembalikan apa adanya."""
    if "\n" in o or "\\" in o or len(o) > 400:
        return tl
    for p, paling in (("|", 2), (";", 3), (",", 3)):
        if p not in o:
            continue
        isi = o.split(p)
        if len(isi) < paling or any(not x or x != x.strip() or len(x.split()) > 4 for x in isi):
            continue
        if p != "|" and (re.search(r"[.!?\u2026\u3002]$", o) or re.search(r"\d,\d{3}(?!\d)", o)):
            continue
        if not any(re.search(r"[^\W\d_]", x) for x in isi):
            continue
        t = [x.strip() for x in tl.split(p)]
        return p.join(t) if len(t) == len(isi) and all(t) else None
    return tl


_RE_NAMA_KOLOM = re.compile(r"[a-z_][A-Za-z0-9_]*")


def csv_baris_kunci(br):
    """Baris nama kolom di awal tabel (id,name,explain,...) yang dipakai kode untuk mencari kolom -> {offset sel}."""
    out = set()
    if len(br) < 4:
        return out
    for b in br[:3]:
        isi = [s for s in b if s[2].strip()]
        nama = [s for s in isi if _RE_NAMA_KOLOM.fullmatch(s[2].strip())]
        if len(nama) >= 3 and len(nama) >= 0.5 * len(isi) and not any(len(s[2].split()) >= 4 for s in isi) and \
                len({s[2].strip() for s in nama}) == len(nama):
            out |= {s[0] for s in nama}
    return out


def tepi_asli(o, tl):
    """Spasi/baris baru di tepi string kode dipertahankan ("Day  " + angka): AI sering membuangnya."""
    if not o.strip() or not tl.strip():
        return tl
    return o[:len(o) - len(o.lstrip())] + tl.strip() + o[len(o.rstrip()):]


def literal_kode_asli(lits):
    """String kode yang ASLI di game yang sudah ditambal bahasa lain -> {indeks}.
    Kompilator IL2CPP menyimpan string berurutan menurut abjad. Patch bahasa menimpa kalimat di tempatnya, jadi kalimat
    hasil patch tidak berurutan lagi, sedangkan string Latin yang masih berurutan (Map, Open, pesan pustaka) tidak pernah
    diterjemahkan pembuat patch: itu nama yang dipakai kode. Game tanpa patch / yang tabelnya tidak berurutan -> kosong."""
    import bisect
    n = len(lits)
    if n < 300:
        return set()
    ekor, di, sebelum = [], [], [-1] * n
    for k, (_, t) in enumerate(lits):                       # barisan naik terpanjang
        p = bisect.bisect_right(ekor, t)
        if p == len(ekor):
            ekor.append(t)
            di.append(k)
        else:
            ekor[p], di[p] = t, k
        sebelum[k] = di[p - 1] if p else -1
    if len(di) < 0.75 * n:
        return set()
    urut, k = set(), di[-1]
    while k >= 0:
        urut.add(k)
        k = sebelum[k]
    if sum(1 for k, (_, t) in enumerate(lits) if k not in urut and il2cpp_teks_layak(t)) < 20:
        return set()
    return {lits[k][0] for k in urut if lits[k][1][:1].isascii()}


# ---- pemulih game macet: galat "nama tidak ditemukan" saat game mulai ----
_RE_DERAU_LOG = re.compile(r"\bGED\b|GED_ERROR|libEGL|\bEGL_|MALI DEBUG|BLASTBufferQueue|BufferQueueProducer|"
                           r"The referenced script .{0,80}is missing|Choreographer|OpenGLRenderer")
_RE_UNITY_MULAI = re.compile(
    r"(?:NullReferenceException|KeyNotFoundException|FormatException|IndexOutOfRangeException|ArgumentException|"
    r"ArgumentOutOfRangeException|InvalidOperationException)\b[^\n]*(?:\n[^\n]*){0,6}?\bat "
    r"(?!Unity|System\.|TMPro\.|Naninovel\.)([\w.<>+`]+)[.:](?:Awake|OnEnable|Start|MoveNext|Init\w*|Load\w*|Setup\w*|Parse\w*|Read\w*)\b")


def buang_derau_log(teks):
    """Baris driver grafis dan peringatan biasa Unity juga muncul di game yang sehat: tidak dibaca sebagai penyebab."""
    return "\n".join(b for b in teks.split("\n") if not _RE_DERAU_LOG.search(b))


def pulih_unity_mulai(pr, es, hasil):
    """Kode game gagal menemukan nama / kolom saat mulai: kembalikan teks kode bertahap, yang paling berisiko dulu.
    -> True bila ada yang diubah."""
    at = aturan_aman(pr)
    k = int(at.get("unity_mulai", 0))
    kode = [i for i, e in enumerate(es) if str(e.get("file", "")).endswith(("::lit", "::us"))
            and (e.get("translation") or "").strip() not in ("", (e.get("original") or "").strip())]
    if k == 0:
        idx = [i for i in kode if es[i].get("pemakai") != "tampil" and len((es[i].get("original") or "").split()) <= 2
               and not re.search(r"[.!?\u2026]\s*$", es[i].get("original") or "")]
        if idx:
            _kembalikan(es, idx, "kunci")
            hasil["tindakan"].append(f"{len(idx)} kata pendek di kode game (dipakai sebagai nama) dikembalikan ke asli")
        if not at.get("koma_tabel"):
            hasil["tindakan"].append("koma di tabel data ditulis tanpa memecah kolom, nama kolom dan pengaturan tombol memakai isi asli")
        aturan_aman_ubah(pr, koma_tabel=True, unity_mulai=1)
        return True
    if k == 1 and kode:
        _kembalikan(es, kode, "kunci")
        hasil["tindakan"].append(f"{len(kode)} teks di kode game dikembalikan ke asli")
        aturan_aman_ubah(pr, unity_mulai=2)
        return True
    return False                                            # sudah dicoba semua: lanjut ke langkah berikutnya
