# ---------- Jaga otomatis (T2): mutu dan bentuk dibereskan sendiri di "Terjemahkan otomatis" ----------
# Pengguna cukup menerima hasilnya. Sebelum Inject: baris yang ditandai Cek mutu diterjemahkan ulang sekali; yang
# masih berbahaya bagi game dikembalikan ke teks asli. Sesudah Inject: tiap file yang berubah dibaca ulang dan
# kerangkanya (tag, perintah, indentasi, struktur data) dibandingkan dengan aslinya; baris yang merusak kerangka
# dikembalikan ke asli lalu Inject diulang. Ringkasannya ditulis ke kerja/laporan_otomatis.json.

KAT_ULANG = ("kode", "kode_rusak", "tag_timpang", "letak_kode", "sisa_ai", "inggris", "pendek", "terpotong", "jepang", "geser")
KAT_ASLI = ("kode", "kode_rusak", "tag_timpang", "sisa_ai", "inggris")     # masih ada setelah diulang -> asli
LABEL_PENDEK = 40            # "Terlalu pendek" pada teks sependek ini biasanya label menu (Q.SAVE -> CEPAT): asli
NAMA_KAT = {"kode": "kode game berbeda", "kode_rusak": "kode kontrol rusak", "tag_timpang": "tag tidak berpasangan", "letak_kode": "kode salah tempat",
            "sisa_ai": "sisa format AI", "inggris": "salah bahasa", "pendek": "label terlalu pendek"}


def _boleh_diurus(e):
    t = e.get("translation") or ""
    return (t.strip() and t != e.get("original") and e.get("sumber") != "manual" and e.get("tanda") != "kunci"
            and not e.get("dilewati"))


def temuan_mutu(pr, es):
    """-> {indeks: [kategori]} untuk baris yang perlu diurus otomatis."""
    pola, ist = pola_engine(pr), baca_istilah(pr)
    tandai_lain(es, pola)
    hasil = hasil_mutu_entri(pr, es, pola, ist)
    out = {}
    geser = baris_bergeser(es)
    for i, e in enumerate(es):
        if not _boleh_diurus(e):
            continue
        beda, ks = hasil[i]
        kat = (["kode"] if beda else []) + [k for k in ks if k in KAT_ULANG and k != "kode"] + (["geser"] if i in geser else [])
        if kat:
            out[i] = kat
    return out


def _kat_bahaya(e, kat):
    b = [k for k in kat if k in KAT_ASLI]
    if not b and "pendek" in kat and len((e.get("original") or "").strip()) <= LABEL_PENDEK:
        b = ["pendek"]
    return b


def perbaiki_mutu_otomatis(pr, ulang=True):
    """Sebelum Inject. -> {"temuan", "diulang", "pulih", "asli": [{"asli","tl","alasan"}]}."""
    lap = {"temuan": 0, "diulang": 0, "pulih": 0, "asli": []}
    data = muat_entries(pr)
    if not data:
        return lap
    t = temuan_mutu(pr, data["entries"])
    lap["temuan"] = len(t)
    if not t:
        return lap
    print(f"\n[Jaga otomatis] {len(t)} baris ditandai Cek mutu.")
    if ulang and not BERHENTI.is_set():
        print("  Diterjemahkan ulang sekali dengan petunjuk masalahnya…")
        try:
            terjemah(pr, paksa=set(t), alasan={i: list(k) for i, k in t.items()})
        except Exception as ex:
            catat_galat_diam()
            print(f"  [Info] Terjemah ulang dilewati ({ex.__class__.__name__}).")
        lap["diulang"] = len(t)
        data = muat_entries(pr)
        t2 = temuan_mutu(pr, data["entries"])
        lap["pulih"] = len(set(t) - set(t2))
        t = t2
    es = data["entries"]
    for i, kat in t.items():
        e = es[i]
        bahaya = _kat_bahaya(e, kat)
        if not bahaya:
            continue
        lap["asli"].append({"asli": e["original"][:200], "tl": e["translation"][:200], "alasan": NAMA_KAT.get(bahaya[0], bahaya[0])})
        lama, e["translation"] = e["translation"], e["original"]
        catat_riwayat(e, lama, e.get("sumber") or "")       # bisa dikembalikan lewat Riwayat kalimat
        e["aman_asli"] = bahaya[0]
        e["tanda"] = "kunci"                            # tidak diterjemahkan lagi di putaran berikutnya
    if lap["asli"]:
        simpan_teks(pr, data)
    print(f"  Beres setelah diulang: {lap['pulih']}; dibiarkan asli demi keamanan: {len(lap['asli'])}.")
    return lap


# ---- pemeriksaan bentuk sesudah Inject ----
_TAG_LIPAT = {"r", "l", "p", "br", "cr", "lr", "wait", "w"}     # tag pindah baris/tunggu: boleh ditambah word wrap


EXT_BENTUK = (".json", ".rpy", ".ks", ".tjs", ".xml", ".uxml", ".csv", ".tsv")


def berkas_diubah(pr, ext=None):
    """File game yang berbeda dari salinan aslinya -> [(path game, path asli)]. ext: hanya ekstensi ini."""
    out = []
    if not os.path.isdir(pr.asli):
        return out
    for r, _, fs in os.walk(pr.asli):
        for f in fs:
            if f.endswith(".sementara") or (ext and not f.lower().endswith(ext)):
                continue
            a = os.path.join(r, f)
            rel = os.path.relpath(a, pr.asli)
            if rel.split(os.sep)[0] == "_paket":
                p = os.path.join(pr.kerja, "paket", os.path.relpath(a, os.path.join(pr.asli, "_paket")))
            else:
                p = os.path.join(pr.folder, rel)
            if not os.path.isfile(p):
                continue
            try:
                if os.path.getsize(p) != os.path.getsize(a) or _isi_beda(p, a):
                    out.append((p, a))
            except OSError:
                continue
    return out


def _isi_beda(p, a, blok=1 << 20):
    with open(p, "rb") as f1, open(a, "rb") as f2:
        while True:
            x, y = f1.read(blok), f2.read(blok)
            if x != y:
                return True
            if not x:
                return False


def _teks(path):
    with open(path, "rb") as f:
        b = f.read()
    for enc in ("utf-8-sig", "utf-16", "cp932"):
        try:
            if enc == "utf-16" and not b[:2] in (b"\xff\xfe", b"\xfe\xff"):
                continue
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return None


_RE_STR_RPY = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'')


def _kerangka_rpy(baris):
    """Baris Ren'Py tanpa isi string: '    e "Halo"' -> '    e ""'. Kutip di dalam terjemahan yang tidak di-escape
    ('e "Halo "kamu""') mengubah kerangkanya ('e "" kamu ""')."""
    if '"""' in baris or "'''" in baris:
        return baris
    return _RE_STR_RPY.sub('""', baris)


def _tag_kag(baris):
    s = baris.strip()
    if s.startswith(";") or s.startswith("*"):
        return [s], {}, True                            # komentar / label: harus sama persis
    if s.startswith("@"):
        return (["@" + s[1:].split()[0]] if len(s) > 1 else ["@"]), {}, True
    tag = [t.lower() for t in re.findall(r"\[\s*([A-Za-z_][\w]*)", s)]
    lipat = {}
    for t in tag:
        if t in _TAG_LIPAT:
            lipat[t] = lipat.get(t, 0) + 1
    seimbang = s.count("[") == s.count("]")
    return [t for t in tag if t not in _TAG_LIPAT], lipat, seimbang


def _kag_rusak(x, y):
    """Baris asli x -> hasil y: tag/perintah lain harus sama urutannya; tag pindah baris/tunggu boleh bertambah
    (word wrap) tetapi tidak berkurang; kurung siku harus tetap seimbang."""
    ta, la, sa = _tag_kag(x)
    tb, lb, sb = _tag_kag(y)
    return ta != tb or any(lb.get(k, 0) < n for k, n in la.items()) or (sa and not sb)


def cek_bentuk_berkas(path, asli):
    """-> None (baik / tidak diperiksa) atau (alasan, [nomor baris bermasalah, 1-based]). Baris kosong = seluruh file."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in EXT_BENTUK:
        return None
    tb, ta = _teks(path), _teks(asli)
    if ta is None:
        return None
    if tb is None:
        return ("file tidak bisa dibaca sebagai teks lagi", [])
    if ext == ".json":
        try:
            ja = json.loads(ta)
        except ValueError:
            return None                                 # asli pun bukan JSON murni (mis. js berisi data)
        try:
            jb = json.loads(tb)
        except ValueError as ex:
            return (f"JSON rusak ({str(ex)[:60]})", [getattr(ex, "lineno", 0)] if getattr(ex, "lineno", 0) else [])
        if type(ja) is not type(jb) or (isinstance(ja, dict) and set(ja) != set(jb)) or \
                (isinstance(ja, list) and len(ja) != len(jb)):
            return ("struktur JSON berubah", [])
        return None
    if ext in (".xml", ".uxml"):
        import xml.etree.ElementTree as ET
        try:
            ET.fromstring(ta.encode("utf-8"))
        except ET.ParseError:
            return None
        try:
            ET.fromstring(tb.encode("utf-8"))
        except ET.ParseError as ex:
            return (f"XML rusak ({str(ex)[:60]})", [ex.position[0]] if getattr(ex, "position", None) else [])
        return None
    if ext in (".csv", ".tsv"):
        import csv as _csv
        pis = "\t" if ext == ".tsv" else ","
        try:
            ra = list(_csv.reader(io.StringIO(ta), delimiter=pis))
            rb = list(_csv.reader(io.StringIO(tb), delimiter=pis))
        except _csv.Error as ex:
            return (f"CSV rusak ({ex})", [])
        if len(ra) != len(rb):
            return ("jumlah baris CSV berubah", [])
        salah = [i + 1 for i, (x, y) in enumerate(zip(ra, rb)) if len(x) != len(y)]
        return ("jumlah kolom CSV berubah", salah) if salah else None
    la, lb = ta.splitlines(), tb.splitlines()
    if len(la) != len(lb):
        return None                                     # Inject menambah/menghapus baris (word wrap): tidak dibandingkan
    salah = []
    for i, (x, y) in enumerate(zip(la, lb)):
        if x == y:
            continue
        if ext == ".rpy":
            if '"""' in x or "'''" in x:
                continue
            if _kerangka_rpy(x) != _kerangka_rpy(y):
                salah.append(i + 1)
        elif _kag_rusak(x, y):
            salah.append(i + 1)
    if salah:
        return ("indentasi/tanda kutip berubah" if ext == ".rpy" else "urutan tag/perintah berubah", salah)
    return None


def _tanpa_tag(t):
    """Isi kalimat tanpa tag/kode (untuk mencocokkan baris file dengan terjemahannya meski tagnya rusak)."""
    t = re.sub(r"\[[^\[\]\n]*\]|\{[^{}\n]*\}|" + tag_sudut(r"[^<>\n]*") + r"|\\[A-Za-z]+(?:\[[^\]]*\])?", "", t)
    return re.sub(r"\s+", " ", t.replace("[", "").replace("]", "")).strip()


def _entri_di_baris(es, rel, baris_teks):
    """Entri file `rel` yang terjemahannya muncul di salah satu baris bermasalah."""
    out = []
    for i, e in enumerate(es):
        if (e.get("file") or "").split("::")[0] != rel or not _boleh_diurus(e):
            continue
        tl = e["translation"].strip()
        bagian = [_tanpa_tag(x) for x in tl.splitlines()]
        bagian = [x for x in bagian if len(x) >= 2] or [_tanpa_tag(tl)]
        if any(b and b in _tanpa_tag(t) for t in baris_teks for b in bagian):
            out.append(i)
    return out


def periksa_bentuk(pr, ulang_inject=True, putaran=2):
    """Sesudah Inject. -> {"diperiksa", "masalah": [{"file","alasan","baris"}], "asli_baris", "file_asli": [...]}."""
    lap = {"diperiksa": 0, "masalah": [], "asli_baris": 0, "file_asli": []}
    for _ in range(putaran):
        ubah = berkas_diubah(pr, EXT_BENTUK)
        temuan = []
        for p, a in ubah:
            lap["diperiksa"] += 1
            try:
                r = cek_bentuk_berkas(p, a)
            except Exception:
                catat_galat_diam()
                r = None
            if r:
                temuan.append((p, a, r))
        if not temuan:
            break
        data = muat_entries(pr)
        es = data["entries"] if data else []
        perlu_ulang = False
        for p, a, (alasan, baris) in temuan:
            rel = pr.rel(p)
            lap["masalah"].append({"file": rel, "alasan": alasan, "baris": baris[:20]})
            print(f"  [Jaga otomatis] {rel}: {alasan}" + (f" (baris {', '.join(map(str, baris[:8]))})" if baris else ""))
            idx = []
            if baris and es:
                tb = (_teks(p) or "").splitlines()
                idx = _entri_di_baris(es, rel, [tb[n - 1] for n in baris if 0 < n <= len(tb)])
            if idx:
                for i in idx:
                    es[i]["translation"] = es[i]["original"]
                    es[i]["aman_asli"] = "bentuk"
                    es[i]["tanda"] = "kunci"
                lap["asli_baris"] += len(idx)
                perlu_ulang = True
                print(f"    {len(idx)} baris penyebabnya dikembalikan ke teks asli.")
            else:
                shutil.copyfile(a, p)                   # penyebab tidak bisa dipastikan: seluruh file kembali ke asli
                lap["file_asli"].append(rel)
                print("    Penyebabnya tidak bisa dipastikan per baris; file ini dikembalikan ke asli.")
        if perlu_ulang and data:
            simpan_teks(pr, data)
            if not ulang_inject:
                break
            print("  Inject diulang tanpa baris tadi…")
            aksi_inject(pr)
        else:
            break
    return lap


def laporan_otomatis(pr, mutu=None, bentuk=None):
    """Ringkasan akhir 'Terjemahkan otomatis' untuk pengguna; disimpan ke kerja/laporan_otomatis.json."""
    data = muat_entries(pr)
    es = data["entries"] if data else []
    n_tl = sum(1 for e in es if (e.get("translation") or "").strip() and e["translation"] != e["original"])
    n_aman = sum(1 for e in es if e.get("aman_asli"))
    hi = getattr(pr, "hasil_inject", None) or {}
    lap = {"waktu": int(time.time()), "kalimat": len(es), "diterjemahkan": n_tl, "masuk_game": hi.get("dipakai", 0),
           "dibiarkan_asli": n_aman, "mutu": mutu or {}, "bentuk": bentuk or {}}
    try:
        simpan_json(os.path.join(pr.kerja, "laporan_otomatis.json"), lap)
    except Exception:
        catat_galat_diam()
    print("\n== RINGKASAN TERJEMAHKAN OTOMATIS ==")
    print(f"  Kalimat diterjemahkan : {n_tl} dari {len(es)}")
    if mutu and mutu.get("temuan"):
        print(f"  Diperbaiki otomatis   : {mutu.get('pulih', 0)} dari {mutu['temuan']} baris yang ditandai Cek mutu")
    if n_aman:
        print(f"  Dibiarkan asli (aman) : {n_aman} baris. Lihat di Cek mutu bila ingin mencoba menerjemahkannya.")
    if bentuk and bentuk.get("file_asli"):
        print(f"  File dikembalikan     : {', '.join(bentuk['file_asli'][:5])}")
    if bentuk and bentuk.get("diperiksa") and not bentuk.get("masalah"):
        print(f"  Pemeriksaan bentuk    : {bentuk['diperiksa']} file game diperiksa, semuanya utuh.")
    return lap
