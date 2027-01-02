# Bagian dari penerjemah.py (istilah_mutu). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# ISTILAH (glosarium wajib) + PEMERIKSAAN MUTU
# ==========================================================
PUNK_AKHIR = "。！？!?.」』）)…♪"
LABEL_MUTU = {
    "geser": "terjemahan bergeser ke kotak sebelah (isi kotak tertukar / diulang)",
    "jepang": "masih ada aksara Jepang di terjemahan",
    "pendek": "terjemahan terlalu pendek dibanding asli (mungkin terpotong / ada yang hilang)",
    "panjang": "terjemahan terlalu panjang dibanding asli (mungkin kotak dialog tak muat)",
    "tolak": "isinya penolakan/komentar batasan AI, bukan terjemahan",
    "terpotong": "akhir kalimat mungkin terpotong",
    "sama": "masih sama dengan asli (belum diterjemahkan; menu 2 akan mengulanginya)",
    "inggris": "terjemahan bukan dalam bahasa tujuan (mis. masih Inggris padahal tujuannya Indonesia)",
    "sisa_ai": "ada sisa format/komentar AI (<br>/<BR>, nomor 'ID|', 'Berikut terjemahan', {n})",
    "kode_rusak": "kode kontrol rusak (mis. '\\ C[2]', 'C[2]' tanpa \\, atau ￥/＼ lebar): game bisa menampilkannya mentah",
    "tag_timpang": "tag pembuka/penutup tidak seimbang (mis. <b> tanpa </b>, {i} tanpa {/i}) padahal di asli seimbang",
    "letak_kode": "semua kode ada tetapi letaknya salah (mis. \\C[14]\\C[0] menumpuk di akhir, \\. di tengah kata)",
    "sjis": "ada huruf yang tidak ada di Shift-JIS (mis. emoji, ✓, —): di game ini akan tampil sebagai '?'",
    "pesan_tempel": "pesan pertempuran ditempel langsung setelah nama (mis. 'Ria' + pesan): tulis sebagai lanjutan "
                    "kalimat berhuruf kecil, mis. 'menyerang!' atau 'dikalahkan!', bukan 'Serang!'",
    "istilah_label": "kalimat dialog diisi Google/DeepL dan memuat istilah berkunci label tanpa padanan: periksa kata itu "
                     "sesuai konteks, atau isi padanannya di Istilah (mis. 'Escape = = | kabur')",
}
ISTILAH = []


def file_istilah(pr):
    return os.path.join(pr.kerja, "istilah.txt")


KEPALA_ISTILAH = ("# ISTILAH WAJIB. Satu baris: asli = terjemahan\n"
                  "# Hanya istilah yang muncul di batch yang dikirim ke AI (hemat token), dan dicek ulang setelah terjemah.\n"
                  "# Baris yang terjemahannya masih kosong diabaikan. Hapus baris yang tidak perlu.\n")


def istilah_daftar(pr):
    """Semua baris istilah.txt (termasuk yang terjemahannya masih kosong) -> [{"asli", "tl", "auto"}].
    auto=True: baris di blok otomatis hasil analisis cerita (nama tokoh)."""
    f = file_istilah(pr)
    out, auto = [], False
    if not os.path.exists(f):
        return out
    for b in _baca(f, encoding="utf-8-sig").splitlines():
        s = b.strip()
        if s == _AWAL.strip():
            auto = True
            continue
        if s == _AKHIR.strip():
            auto = False
            continue
        if not s or s.startswith("#") or "=" not in s:
            continue
        a, t = s.split("=", 1)
        if a.strip():
            out.append({"asli": a.strip(), "tl": t.strip(), "auto": auto})
    baca_istilah(pr)                   # jenis kunci (penuh/label) & nama tokoh terbaru
    for x in out:
        tetap = urai_istilah_tetap(x["tl"])
        if tetap is not None:
            x["kunci"] = jenis_istilah(x["asli"])
            x["kunci_pilih"] = tetap[0] or ""
            x["padanan"] = tetap[1]
        else:
            x["tl"], jenis = pisah_kunci(x["tl"])
            if jenis:
                x["kunci_tl"] = jenis          # istilah yang diterjemahkan dan dikunci (label/penuh)
    return out


def istilah_kunci(pr, item, jenis, pakai_asli=False):
    """Kunci beberapa istilah/nama tokoh sekaligus. item: [{"asli", "tl"}]; yang belum ada di daftar ditambahkan.
    jenis: 'label' (menu/nama item wajib, dialog menurut konteks) | 'penuh' (ditulis sama di mana pun) | '' (lepas kunci).
    Istilah yang punya terjemahan dikunci pada terjemahannya; pakai_asli=True: ditulis persis seperti aslinya. Yang
    belum punya terjemahan dan bukan huruf Latin dilewati, supaya huruf Jepang/Han tidak terkunci tampil di game.
    -> {"dikunci": n, "baru": n, "kosong": [asli, ...]}"""
    if jenis not in ("label", "penuh", ""):
        raise ValueError("Jenis kunci tidak dikenal.")
    daftar = istilah_daftar(pr)
    per = {x["asli"].lower(): x for x in daftar}
    h = {"dikunci": 0, "baru": 0, "kosong": []}
    for y in item or []:
        a = re.sub(r"\s+", " ", str(y.get("asli") or "")).strip()
        if not a or "=" in a:
            continue
        x = per.get(a.lower())
        baru = x is None
        if baru:
            t = str(y.get("tl") or "").strip()
            x = {"asli": a, "tl": "=" if t in ("=", a) else t, "auto": False}
        tetap = urai_istilah_tetap(x["tl"])
        padanan = list(tetap[1]) if tetap else []
        dasar = "" if tetap else x["tl"]
        if not jenis:                                   # lepas: kembali ke terjemahan biasa (atau tetap tanpa jenis)
            if tetap and padanan:
                x["tl"] = padanan[0]
            elif tetap:
                x["tl"] = "="
            x.pop("kunci_tl", None)
        elif dasar and not pakai_asli:
            x["kunci_tl"] = jenis
        elif tetap or pakai_asli or re.search(r"[A-Za-z\u00c0-\u024f]", a) and not JP.search(a) and not HANGUL.search(a):
            x.pop("kunci_tl", None)
            pad = padanan or ([dasar] if dasar and dasar != a else [])
            x["tl"] = f"= [{jenis}]" + (" | " + "/".join(pad) if jenis == "label" and pad else "")
        else:
            h["kosong"].append(a)
            continue
        x["auto"] = False                               # pilihanmu: tidak ditulis ulang oleh ringkasan otomatis
        if baru:
            daftar.append(x)
            per[a.lower()] = x
            h["baru"] += 1
        h["dikunci"] += 1
    if h["dikunci"]:
        istilah_tulis(pr, daftar)
    return h


def istilah_tulis(pr, items):
    """Tulis ulang istilah.txt dari daftar [{"asli", "tl", "auto"}]. Komentar di luar blok otomatis dipertahankan."""
    f = file_istilah(pr)
    lama = _baca(f, encoding="utf-8-sig") if os.path.exists(f) else ""
    lama = re.sub(re.escape(_AWAL) + r".*?" + re.escape(_AKHIR) + r"\n?", "", lama, flags=re.S)
    kepala = [b for b in lama.splitlines() if b.strip().startswith("#")] or KEPALA_ISTILAH.rstrip("\n").split("\n")
    manual, auto, ada = [], [], set()
    for it in items:
        a = re.sub(r"\s+", " ", str(it.get("asli", ""))).strip()
        t = re.sub(r"\s+", " ", str(it.get("tl", ""))).strip()
        if not a or "=" in a or a.lower() in ada:
            continue
        ada.add(a.lower())
        if it.get("kunci_tl") in ("label", "penuh") and t and not t.startswith("="):
            t = f"{t} [{it['kunci_tl']}]"
        (auto if it.get("auto") else manual).append(f"{a} = {t}")
    teks = "\n".join(kepala) + "\n\n" + "".join(x + "\n" for x in manual)
    if auto:
        teks += "\n" + _AWAL + "\n" + "\n".join(auto) + "\n" + _AKHIR + "\n"
    tmp = f + ".sementara"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(teks)
    os.replace(tmp, f)
    return len(manual) + len(auto)


def _nama_mirip(a, b):
    """Nama game yang kemungkinan satu seri: awalan sama (>= 5 huruf) atau sangat mirip."""
    import difflib
    a, b = re.sub(r"[\W_]+", "", a.lower()), re.sub(r"[\W_]+", "", b.lower())
    if not a or not b:
        return False
    n = len(os.path.commonprefix([a, b]))
    return n >= min(5, len(a), len(b)) or difflib.SequenceMatcher(None, a, b).ratio() >= 0.7


def istilah_game_lain(pr):
    """Game lain yang punya daftar istilah (untuk dipakai bersama satu seri). Yang namanya mirip didahulukan."""
    out = []
    if not os.path.isdir(KERJA):
        return out
    for d in sorted(os.listdir(KERJA)):
        f = os.path.join(KERJA, d, "istilah.txt")
        if os.path.realpath(os.path.join(KERJA, d)) == os.path.realpath(pr.kerja) or not os.path.isfile(f):
            continue
        q = Proyek.__new__(Proyek)
        q.kerja = os.path.join(KERJA, d)
        it = [x for x in istilah_daftar(q) if x["tl"]]
        if it:
            out.append({"nama": d, "jumlah": len(it), "mirip": _nama_mirip(d, pr.nama)})
    out.sort(key=lambda x: (not x["mirip"], -x["jumlah"]))
    return out


def istilah_ambil(pr, nama_lain):
    """Tambahkan istilah yang sudah terisi dari game lain; istilah yang sudah ada di game ini tidak ditimpa. -> jumlah"""
    if os.sep in nama_lain or "/" in nama_lain or nama_lain.startswith("."):
        raise ValueError("Nama game tidak sah.")
    q = Proyek.__new__(Proyek)
    q.kerja = os.path.join(KERJA, nama_lain)
    if not os.path.isfile(file_istilah(q)):
        raise ValueError("Daftar istilah game itu tidak ditemukan.")
    sekarang = istilah_daftar(pr)
    ada = {x["asli"].lower() for x in sekarang}
    baru = [{"asli": x["asli"], "tl": x["tl"], "auto": False, "kunci_tl": x.get("kunci_tl")} for x in istilah_daftar(q)
            if x["tl"] and x["asli"].lower() not in ada]
    # baris yang di game ini masih kosong ikut diisi dari game lain
    isi = {x["asli"].lower(): x["tl"] for x in istilah_daftar(q) if x["tl"]}
    n_isi = 0
    for x in sekarang:
        if not x["tl"] and isi.get(x["asli"].lower()):
            x["tl"] = isi[x["asli"].lower()]
            n_isi += 1
    if baru or n_isi:
        istilah_tulis(pr, sekarang + baru)
    return len(baru) + n_isi


JUDUL_MUTU = {   # judul singkat & penjelasan untuk orang awam (ruang Cek mutu di aplikasi)
    "geser": ("Terjemahan bergeser", "Isi kotak ini milik kotak sebelahnya: dialog tampak acak, diulang, salah tokoh, "
              "atau ada bagian yang hilang. Biasanya di narasi yang dipecah per baris. Pilih semua lalu Terjemahkan ulang."),
    "kode": ("Kode game berbeda", "Baris ini DILEWATI saat dimasukkan ke game (teks asli tetap dipakai). "
             "Samakan kode seperti \\C[2], \\N[1], [r] atau {nama} dengan teks asli."),
    "istilah": ("Istilah wajib tidak dipakai", "Terjemahan memakai kata lain untuk nama/istilah yang sudah kamu tetapkan."),
    "jepang": ("Masih ada huruf Jepang", "Sebagian kalimat belum diterjemahkan."),
    "sama": ("Belum diterjemahkan", "Terjemahan masih sama persis dengan teks asli."),
    "inggris": ("Salah bahasa", "AI menjawab bukan dalam bahasa tujuan (Pengaturan › Bahasa tujuan)."),
    "pendek": ("Terlalu pendek", "Mungkin ada bagian kalimat yang hilang."),
    "terpotong": ("Akhir kalimat terpotong", "Kalimat asli selesai dengan tanda baca, terjemahannya berhenti di tengah."),
    "tolak": ("Berisi penolakan AI", "AI menolak menerjemahkan dan menulis alasannya di kotak ini (sering di adegan "
              "dewasa). Jalankan QC terjemahan: baris ini diterjemahkan ulang, dialihkan ke model lain bila perlu."),
    "sisa_ai": ("Sisa format AI", "Ada tulisan tambahan dari AI seperti <br>, nomor 'ID|' atau 'Berikut terjemahan'."),
    "kotak": ("Tidak muat di kotak dialog", "Engine ini tidak bisa memindah kelebihan teks ke halaman berikutnya, "
              "jadi baris bawahnya bisa keluar kotak dan tidak terbaca. Persingkat, atau jalankan QC terjemahan: "
              "dialog ini dipersingkat AI otomatis."),
    "panjang": ("Terlalu panjang", "Bisa tidak muat di kotak dialog. Sering tidak apa-apa; cek sekilas saja."),
    "kode_rusak": ("Kode kontrol rusak", "Kode seperti \\C[2] berubah (spasi setelah \\, \\ hilang, atau ￥/＼ lebar). "
                   "Game bisa menampilkannya mentah. Samakan dengan teks asli."),
    "tag_timpang": ("Tag tidak berpasangan", "Tag pembuka/penutup seperti <b>…</b>, {i}…{/i} atau [color]…[/color] "
                    "tidak lengkap padahal di asli lengkap. Tambahkan penutup yang hilang atau hapus yang berlebih."),
    "letak_kode": ("Kode salah tempat", "Kodenya lengkap, tetapi warna/jedanya tidak lagi di kata yang benar. Yang polanya jelas sudah "
                   "dibetulkan otomatis tanpa AI; sisanya pilih semua lalu Terjemahkan ulang."),
    "sjis": ("Huruf tak didukung game", "Game ini hanya bisa menampilkan huruf Shift-JIS. Emoji, ✓ atau — akan tampil "
             "sebagai '?'. Ganti dengan huruf biasa."),
    "ui": ("Teks menu terlalu lebar", "Kata di menu/tombol lebih lebar dari kotaknya. Isi versi yang lebih pendek."),
    "pesan_tempel": ("Pesan pertempuran", "Game menempelkan pesan ini langsung setelah nama tokoh/musuh. Tulis lanjutan "
                     "kalimatnya dengan huruf kecil, mis. 'menyerang!' atau 'dikalahkan!', agar tampil 'Ria menyerang!'."),
    "istilah_label": ("Istilah label di dialog", "Kalimat ini diisi Google/DeepL dan memuat istilah berkunci label. Pastikan "
                      "kata itu diterjemahkan sesuai konteks, atau isi padanannya di Istilah (mis. kabur/lari)."),
}


def baris_bergeser(es):
    """{indeks: alasan} untuk baris yang terjemahannya bergeser ke kotak sebelah (deteksi_geser), dihitung per file
    menurut urutan naskah. Baris kosong, bahasa lain, dikunci, dan nama/database tidak ikut dihitung."""
    if not SET.get("cek_geser", True):
        return {}
    per = {}
    for i, e in enumerate(es):
        t = (e.get("translation") or "").strip()
        if (not t or t == (e.get("original") or "").strip() or baris_bukan_sumber(e) or e.get("tanda") == "kunci"
                or e.get("dilewati") or e.get("kind") in ("nama", "database", "lolos")):
            continue
        per.setdefault(e.get("file", ""), []).append((i, e["original"], e["translation"]))
    out = {}
    for urut in per.values():
        out.update(deteksi_geser(urut))
    return {i: a for i, a in out.items() if es[i].get("tanda") != "ok"}


_MEMO_MUTU = {}          # folder kerja -> (tanda istilah/pola/pengaturan, {kunci entri: (kode_beda, [peringatan])})


def hasil_mutu_entri(pr, es, pola, ist):
    """[(kode_beda, [peringatan])] per entri. Hasil per kalimat diingat, juga setelah aplikasi ditutup (_layar/kalimat.cache),
    jadi membuka Cek mutu lagi hanya memeriksa kalimat yang berubah (game besar: puluhan ribu kalimat)."""
    sjis = getattr(pr, "engine", "") in MESIN_SJIS
    ingat_lain(es, pola)
    tanda = tanda_mutu(pr, pola, ist, bahasa_efektif(es))
    lama = _MEMO_MUTU.get(pr.kerja)
    memo = lama[1] if lama and lama[0] == tanda else memo_mutu_baca(pr, tanda)
    baru, out, hitung = {}, [], 0
    for e in es:
        k = kunci_mutu(e)
        h = memo.get(k) or baru.get(k)
        if h is None:
            hitung += 1
            o, t = e["original"], e["translation"]
            # terjemahan lama dari baris yang bukan bahasa asal: hanya beda kode yang dilaporkan (mutunya tidak dinilai)
            h = (bool(o.strip() and t.strip() and t != o and not tag_sama(o, t, pola)),
                 [] if baris_bukan_sumber(e, pola) else cek_mutu(e, ist, pola, sjis))
        baru[k] = h
        out.append(h)
    _MEMO_MUTU.clear()                       # cukup game yang sedang dibuka: yang lain ada di disk
    _MEMO_MUTU[pr.kerja] = (tanda, baru)
    if hitung or len(baru) != len(memo):
        memo_mutu_tulis(pr, tanda, baru)
    return out


_PERIKSA_ANTRE, _PERIKSA_KUNCI = {}, threading.Lock()


def _periksa_latar(pr, es, pola, hasil, ist):
    """Tulis periksa.txt di thread (game besar: beberapa detik). Bila masih menulis, permintaan baru menunggu
    giliran dan hanya yang terakhir yang dikerjakan."""
    with _PERIKSA_KUNCI:
        jalan = pr.kerja in _PERIKSA_ANTRE
        _PERIKSA_ANTRE[pr.kerja] = (pr, es, pola, hasil, ist)
    if jalan:
        return

    def kerja():
        while True:
            with _PERIKSA_KUNCI:
                arg = _PERIKSA_ANTRE.get(pr.kerja)
                _PERIKSA_ANTRE[pr.kerja] = None
                if arg is None:
                    del _PERIKSA_ANTRE[pr.kerja]
                    return
            try:
                tulis_periksa(arg[0], arg[1], arg[2], hasil=arg[3], istilah=arg[4])
            except Exception:
                catat_galat_diam()
    threading.Thread(target=kerja, daemon=True, name="periksa").start()


RAPI_VERSI = 3          # naikkan bila ada perbaikan otomatis baru untuk terjemahan buatan versi lama


def _file_rapi(pr):
    return os.path.join(pr.kerja, "rapi_lama.json")


def rapikan_kurung_semua(es):
    """Kurung/kutip tepi yang dirusak AI (「」, ["]) dipulihkan tanpa AI. Terjemahan buatanmu sendiri tidak disentuh."""
    n = 0
    for e in es:
        t = e.get("translation") or ""
        if t.strip() and t != e.get("original") and e.get("sumber") != "manual":
            b = jaga_kurung_jp(e.get("original") or "", t)
            if b != t:
                e["translation"] = b
                n += 1
    return n


_RE_SUDUT_GANDA = re.compile(r"<<(?![a-z_/][^<>\n]*[\"$=])[A-Za-z][^<>\n]{0,62}>>")
_RE_SALAH_TAG = re.compile(r"<<[A-Za-z/]|[\[{]\s*[IiBbUuSs]\s+[^\]}=]*[\]}]")


def _kalimat_terkunci(o, t, pola):
    """Kalimat <<...>> yang dulu dikunci sebagai tag, sehingga terbawa utuh ke terjemahan. <<Rem>> (satu kata) bukan."""
    for m in _RE_SUDUT_GANDA.finditer(o):
        x = m.group(0)
        if x in t and re.search(r"[A-Za-z]\W*\s+\W*[A-Za-z]|[.!?~…]>>$", x) and not pola.search(x):
            return True
    return False


def buka_kurung_sudut(es, pola):
    """Akibat <<...>> yang dulu disangka tag: kalimat yang isinya terkunci dikosongkan supaya ikut Terjemahkan, dan kalimat
    yang dikembalikan ke bahasa asli oleh jaga otomatis dibuka (terjemahan lamanya dipakai lagi bila tercatat di riwayat).
    -> (jumlah yang perlu diterjemahkan, jumlah yang pulih tanpa AI)"""
    ulang = pulih = 0
    for e in es:
        o, t = e.get("original") or "", e.get("translation") or ""
        if e.get("aman_asli") in ("kode", "tag_timpang") and e.get("tanda") == "kunci" and _RE_SALAH_TAG.search(o):
            e.pop("aman_asli")
            e.pop("tanda")
            for r in e.get("riwayat") or []:
                x = r.get("t") if isinstance(r, dict) else ""
                if x and x != o and tag_sama(o, x, pola) and not cek_ketat(o, x) and not _kalimat_terkunci(o, x, pola) \
                        and not penolakan_ai(x, o):
                    e["translation"] = x
                    if r.get("s"):
                        e["sumber"] = r["s"]
                    pulih += 1
                    break
            else:
                e["translation"] = ""
                _lepas_meta(e)
                ulang += 1
            e.pop("salin_ai", None)
        elif "<<" in t and e.get("sumber") != "manual" and not e.get("tanda") and not e.get("lain") \
                and not e.get("dilewati") and _kalimat_terkunci(o, t, pola):
            e["translation"] = ""
            catat_riwayat(e, t, e.get("sumber") or "")
            _lepas_meta(e)
            e.pop("salin_ai", None)
            ulang += 1
    return ulang, pulih


def _tutup_rapi(d, tolak):
    """Kartu yang sudah ditutup tetap tertutup bila perapian versi baru tidak menemukan hal baru."""
    return bool(d.get("tutup")) and tolak <= (d.get("tolak") or 0)


def hitung_penolakan(es):
    return sum(1 for e in es if penolakan_ai(e.get("translation") or "", e.get("original"))
               and e.get("sumber") not in ("manual", "mesin"))


def catat_rapi_lama(pr, **isi):
    f = _file_rapi(pr)
    d = baca_json(f) if os.path.exists(f) else {}
    d.update(isi)
    simpan_json(f, d)
    return d


def rapikan_terjemahan_lama(pr, paksa=False):
    """Game yang diterjemahkan dengan versi lama: sekali per RAPI_VERSI, tanpa AI dan tanpa kuota:
    kurung/kutip tepi dipulihkan, ringkasan cerita berisi penolakan dibersihkan, dan kalimat yang isinya penolakan AI
    dihitung (diperbaiki lewat QC terjemahan; saat Inject teks aslinya yang dipakai). -> {kurung, tolak, ...} atau None."""
    f = _file_rapi(pr)
    d = baca_json(f) if os.path.exists(f) else {}
    if not paksa and d.get("versi") == RAPI_VERSI:
        return d
    if not ada_teks(pr):
        return None
    data = muat_entries(pr)
    if not data:
        return None
    es = data["entries"]
    n_k = rapikan_kurung_semua(es)
    n_nm = rapikan_nama_game(pr, es)
    n_s, n_p = buka_kurung_sudut(es, pola_engine(pr)) if pr.engine != "TWINE" else (0, 0)
    n_l, n_lb = rapikan_letak_semua(es, pola_engine(pr))
    try:
        rapikan_istilah_tokoh(pr)
    except Exception:
        catat_galat_diam()
    if n_k or n_s or n_p or n_nm or n_l or n_lb:
        simpan_teks(pr, data)
    try:
        ring = bersihkan_ringkasan_tolak(pr)
    except Exception:
        ring = False
    n_t = hitung_penolakan(es)
    d = {"versi": RAPI_VERSI, "kurung": n_k, "tolak": n_t, "ringkasan": bool(ring), "tutup": _tutup_rapi(d, n_t),
         "sudut": n_s, "sudut_pulih": n_p, "letak": n_l + n_lb, "letak_sisa": hitung_letak(es, pola_engine(pr)),
         "waktu": time.strftime("%Y-%m-%d %H:%M")}
    simpan_json(f, d)
    if n_s or n_p:
        print(f"[Rapikan] Kalimat <<...>> yang dulu disangka tag: {n_s} perlu diterjemahkan, {n_p} terjemahannya dipulihkan.")
    if n_l or n_lb:
        print(f"[Rapikan] Kode salah tempat: {n_l} kalimat dibetulkan" + (f", {n_lb} dibersihkan (warnanya belum menempel ke kata)" if n_lb else "") + ".")
    if n_k or n_t or ring:
        print(f"[Rapikan] Terjemahan lama: {n_k} kurung/kutip dipulihkan"
              + (", ringkasan cerita berisi penolakan AI dibersihkan" if ring else "")
              + (f"; {n_t} kalimat berisi penolakan AI (jalankan QC terjemahan untuk menerjemahkannya ulang)." if n_t else "."))
    return d


def mutu_kelompok(pr, maks=300):
    """Hasil cek mutu per kategori untuk ditampilkan (ruang Cek mutu di aplikasi). periksa.txt diperbarui di latar."""
    data = muat_entries(pr)
    if not data:
        return None
    es = data["entries"]
    pola, ist = pola_engine(pr), baca_istilah(pr)
    if rapikan_kurung_semua(es) + rapikan_nama_game(pr, es) + sum(rapikan_letak_semua(es, pola)):                   # kurung/kutip tepi yang dirusak AI (「」, ["]) dipulihkan tanpa AI
        simpan_teks(pr, data)
        pr._tanda_mutu = _tanda_halaman(pr)
    tandai_lain(es, pola)
    hasil = hasil_mutu_entri(pr, es, pola, ist)
    asal = getattr(pr, "_asal", {}) or {}
    kel, ukur = {}, None

    def tambah(k, i, e, cat=""):
        jd = JUDUL_MUTU.get(k) or (k, LABEL_MUTU.get(k, k))   # kode baru tanpa judul tidak boleh membuat Cek mutu gagal
        g = kel.setdefault(k, {"kode": k, "judul": jd[0], "ket": jd[1], "jumlah": 0, "item": []})
        g["jumlah"] += 1
        if len(g["item"]) < maks:
            rel = asal.get(e.get("id")) or bagian_untuk(e, data.get("engine") or pr.engine, data.get("nama_peta") or {})[0]
            g["item"].append({"no": i, "id": e.get("id", ""), "rel": rel, "asli": e["original"][:2000],
                              "tl": e["translation"][:2000], "cat": cat, "pembicara": e.get("pembicara") or ""})

    bermasalah = set()
    geser = baris_bergeser(es)
    for i, e in enumerate(es):
        o, t = e["original"], e["translation"]
        if i in geser:
            tambah("geser", i, e, geser[i])
            bermasalah.add(i)
        beda, ks = hasil[i]
        if beda:
            tambah("kode", i, e)
            bermasalah.add(i)
        for k in ks:
            if k.startswith("istilah:"):
                a = k[8:]
                tambah("istilah", i, e, f"{a} → {next((x for y, x in ist if y == a), '?')}")
            else:
                tambah(k, i, e)
            bermasalah.add(i)
        b = e.get("batas_ui")
        if b and e.get("tanda") != "ok" and t.strip() and t != o and panjang_terlihat(t) > b:
            tambah("ui", i, e, f"lebar {panjang_terlihat(t)}, muat {b}")
    try:
        engine = data.get("engine") or pr.engine
        ukur = ukur_kotak(es, _pola_kotak(engine)) if kotak_cara(engine) == "cek" else None
        for i, (n, muat, satuan) in sorted(daftar_meluber(engine, es, ukur).items()):
            if es[i].get("tanda") != "ok":
                tambah("kotak", i, es[i], f"{n} {satuan}, kotak muat ±{muat}")
                bermasalah.add(i)
    except Exception:
        catat_galat_diam()
    _periksa_latar(pr, es, pola, hasil, ist)
    urut = list(JUDUL_MUTU)
    return {"kelompok": sorted(kel.values(), key=lambda g: urut.index(g["kode"]) if g["kode"] in urut else len(urut)),
            "bermasalah": len(bermasalah),
            "jumlah": len(es), "istilah": len(ist), "ukur": ukur or None}


