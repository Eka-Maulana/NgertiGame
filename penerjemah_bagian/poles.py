# Bagian dari penerjemah.py (poles). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# POLES TERJEMAHAN: rapikan teks yang sudah berbahasa tujuan tanpa menerjemahkan ulang
# ==========================================================
# Yang diperbaiki HANYA: salah ketik/ejaan, kalimat janggal atau sulit dipahami, istilah/nama yang tidak konsisten.
# AI menulis versi yang sudah dipoles (bukan terjemahan baru), jadi gaya terjemahan tetap. Teks asli dipakai sebagai
# acuan arti bila ada; game yang aslinya sudah berbahasa tujuan (mis. Indonesia) dipoles tanpa acuan dan hasilnya
# disimpan sebagai terjemahan (dimasukkan ke game seperti biasa). Tiap baris yang berubah ditandai "dipoles" di
# editor (sebelumnya tersimpan), jadi bisa diterima atau dibatalkan per baris.
POLES_UKURAN = 60                  # baris per permintaan
JENIS_POLES = {"ketik": "salah ketik/ejaan", "janggal": "kalimat janggal/sulit dipahami", "istilah": "istilah tidak konsisten"}
SKEMA_POLES = {"type": "OBJECT", "properties": {"perbaikan": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "id": {"type": "INTEGER"}, "teks": {"type": "STRING"}, "jenis": {"type": "STRING"}, "alasan": {"type": "STRING"}},
    "required": ["id", "teks", "jenis"]}}}, "required": ["perbaikan"]}


def _file_poles(pr):
    return os.path.join(pr.kerja, "poles.json")


def sumber_setara_tujuan(es):
    """Teks asli game sudah berbahasa tujuan (mis. game berbahasa Indonesia): tidak perlu diterjemahkan, cukup dipoles."""
    return deteksi_bahasa(es) == bahasa_tujuan()


def baris_dipoles(e, sumber_tujuan):
    """-> teks yang dipoles untuk entri ini, atau None bila dilewati."""
    if e.get("kind") not in ("dialog", "pilihan") or e.get("dilewati") or e.get("tanda") in ("kunci", "ok"):
        return None
    if e.get("dirujuk") and e.get("boleh") is not True:
        return None
    asli = (e.get("original") or "").strip()
    tl = (e.get("translation") or "").strip()
    if sumber_tujuan:
        return e.get("translation") if tl else (e.get("original") if asli else None)
    if not tl or tl == asli:
        return None
    return e.get("translation")


def sistem_poles(ada_asli):
    tuj = nama_tujuan()
    return (f"Kamu penyunting {tuj} untuk teks game. Tugasmu MEMOLES, bukan menerjemahkan ulang.\n"
            "Perbaiki HANYA tiga hal:\n"
            "- ketik: salah ketik, ejaan, huruf besar/kecil, tanda baca yang salah.\n"
            "- janggal: kalimat janggal atau sulit dipahami; tulis ulang sesedikit mungkin agar wajar dan jelas.\n"
            "- istilah: nama/istilah yang ditulis berbeda dari baris lain atau dari daftar istilah wajib.\n"
            "Aturan: jangan mengubah arti, isi, nama tokoh, atau gaya bicara tokoh (aku/kamu, gue/lo, formal). "
            "Jangan menambah atau membuang informasi. Semua kode, tag, dan simbol khusus (mis. \\N[1], [p], <color>, {0}) "
            "harus tetap persis sama dan di tempat yang sama. Baris yang sudah baik JANGAN disertakan."
            + (" Kolom 'asli' adalah teks sumber: pakai hanya sebagai acuan arti." if ada_asli else
               " Tidak ada teks sumber: karena itu ubah sesedikit mungkin dan jangan menebak arti.")
            + "\nBalas JSON: {\"perbaikan\": [{\"id\": n, \"teks\": \"versi yang sudah dipoles\", "
            "\"jenis\": \"ketik|janggal|istilah\", \"alasan\": \"singkat\"}]}. Bila tidak ada yang perlu diperbaiki: "
            "{\"perbaikan\": []}.")


def prompt_poles(baris, ada_asli, istilah=(), cerita=""):
    h = []
    if cerita:
        h.append("RINGKASAN CERITA:\n" + cerita[:600])
    ist = [f"{a} = {b}" for a, b in (istilah or ())][:40]
    if ist:
        h.append("ISTILAH WAJIB:\n" + "\n".join(ist))
    kepala = "id | pembicara | asli | teks" if ada_asli else "id | pembicara | teks"
    isi = [kepala]
    for i, pem, asli, teks in baris:
        isi.append(f"{i} | {pem} | {asli} | {teks}" if ada_asli else f"{i} | {pem} | {teks}")
    h.append("BARIS:\n" + "\n".join(isi))
    return "\n\n".join(h)


def saring_poles(perbaikan, lama, pola):
    """Validasi tiap perbaikan dari AI -> {id: (teks_baru, jenis, alasan)}. Ditolak bila: id tak dikenal, sama saja,
    kode/tag berubah, panjang berubah jauh, atau isinya berubah terlalu banyak (bukan lagi memoles)."""
    import difflib
    out = {}
    for x in perbaikan or []:
        try:
            i = int(x.get("id"))
        except (TypeError, ValueError):
            continue
        if i not in lama:
            continue
        baru = str(x.get("teks") or "")
        jenis = str(x.get("jenis") or "").strip().lower()
        jenis = jenis if jenis in JENIS_POLES else "janggal"
        a = lama[i]
        if not baru.strip() or baru.strip() == a.strip():
            continue
        if "\n" in baru and "\n" not in a:
            baru = baru.replace("\n", " ")
        if a.count("\n") != baru.count("\n") and "\n" in a:
            continue                                  # baris kotak dialog harus tetap sama jumlahnya
        if not tag_sama(a, baru, pola):
            continue
        n_a, n_b = len(a.strip()), len(baru.strip())
        if n_a >= 8 and not (0.6 * n_a <= n_b <= 1.6 * n_a + 6):
            continue
        r = difflib.SequenceMatcher(None, a.lower(), baru.lower()).ratio()
        if r < (0.55 if jenis == "janggal" else 0.7):
            continue
        out[i] = (baru, jenis, str(x.get("alasan") or "").strip()[:160])
    return out


def _sidik_poles(es, ids, sumber_tujuan):
    return hashlib.sha1("\x00".join(str(baris_dipoles(es[i], sumber_tujuan) or "") for i in ids)
                        .encode("utf-8")).hexdigest()[:12]


def poles_terjemahan(pr, paksa_ulang=False):
    """Poles semua baris dialog/pilihan yang sudah berbahasa tujuan. -> ringkasan dict atau None."""
    global KOLAM
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ambil teks dulu.")
        return None
    es = data["entries"]
    pola = pola_engine(pr)
    sumber_tujuan = sumber_setara_tujuan(es)
    st = {}
    try:
        st = baca_json(_file_poles(pr)) if os.path.exists(_file_poles(pr)) and not paksa_ulang else {}
    except Exception:
        st = {}
    st.setdefault("selesai", {})
    ids = [i for i, e in enumerate(es) if baris_dipoles(e, sumber_tujuan)]
    if not ids:
        print("Belum ada teks berbahasa " + nama_tujuan() + " yang bisa dipoles. Terjemahkan dulu, atau pilih "
              "bahasa sumber Indonesia di Pengaturan bila game ini aslinya sudah berbahasa Indonesia.")
        return {"potongan": 0, "dipoles": 0}
    potongan, kini, kunci = [], [], None
    for i in ids:
        k = es[i].get("grup") or es[i].get("file") or ""
        if kini and (k != kunci or len(kini) >= POLES_UKURAN):
            potongan.append(kini)
            kini = []
        kunci = k
        kini.append(i)
    if kini:
        potongan.append(kini)
    todo = [p for p in potongan if st["selesai"].get(f"{p[0]}-{p[-1]}") != _sidik_poles(es, p, sumber_tujuan)]
    if not todo:
        print("Semua baris sudah dipoles. Ubah terjemahan atau pilih Poles ulang semua untuk memoles lagi.")
        return {"potongan": 0, "dipoles": 0}
    ada_asli = not sumber_tujuan
    print(f"\n== POLES TERJEMAHAN: {pr.nama} ==\n{len(ids)} baris, {len(todo)} permintaan"
          + (" (game berbahasa " + nama_tujuan() + ": dipoles tanpa teks sumber, arti tidak diubah)" if sumber_tujuan
             else " (teks asli dipakai sebagai acuan arti)"))
    if os.environ.get("PENERJEMAH_TES") and not getattr(pr, "_tes_poles", False):
        return None
    if KOLAM is None or not KOLAM.kombinasi:
        if not os.environ.get("PENERJEMAH_TES"):
            KOLAM = Kolam()
            KOLAM.bangun()
    cerita, _tokoh = baca_ringkasan(pr)
    cerita = "" if cerita.strip() == "CERITA: -" else cerita
    ist = baca_istilah(pr)
    hasil, gagal = {}, 0
    BERHENTI.clear()
    prog = Progres("Memoles", len(todo), sum(len(p) for p in todo))
    prog.mulai()
    kunci_st = threading.Lock()

    def kerja(pot):
        lama = {i: baris_dipoles(es[i], sumber_tujuan) for i in pot}
        baris = [(i, (es[i].get("pembicara") or "").strip(), _bersih(es[i]["original"], pola) if ada_asli else "",
                  lama[i]) for i in pot]
        teks, _label, s = panggil_ai(prompt_poles(baris, ada_asli, ist, cerita), sistem_poles(ada_asli), suhu=0.2,
                                     baris=len(pot), skema=SKEMA_POLES)
        if s != "OK":
            return pot, None
        return pot, saring_poles(urai_temuan(teks), lama, pola)

    ex = ThreadPoolExecutor(max_workers=max(1, min(len(todo), jumlah_pekerja())))
    try:
        futs = [ex.submit(kerja, p) for p in todo]
        while futs:                                   # menunggu bertahap: Hentikan langsung terasa
            selesai_f, futs = wait(futs, timeout=0.5)
            for f in selesai_f:
                pot, h = f.result()
                if h is None:
                    gagal += 1
                    prog.tambah(miss=len(pot))
                    continue
                with kunci_st:
                    hasil.update(h)
                    st["selesai"][f"{pot[0]}-{pot[-1]}"] = None    # diisi sidik sesudah perubahan diterapkan
                prog.tambah(ok=len(pot))
            if BERHENTI.is_set():
                raise KeyboardInterrupt
        ex.shutdown(wait=True)
    except KeyboardInterrupt:
        BERHENTI.set()
        ex.shutdown(wait=False, cancel_futures=True)      # hasil yang sudah masuk tetap disimpan di bawah
    prog.selesai()
    per_jenis = Counter()
    for i, (baru, jenis, alasan) in hasil.items():
        e = es[i]
        sebelumnya = e.get("translation") or ""
        sumber_lama = e.get("sumber") or ""
        e["poles"] = {"jenis": jenis, "alasan": alasan, "lama": sebelumnya if sebelumnya.strip() else e.get("original", ""),
                      "sumber_lama": sumber_lama}
        e["translation"] = baru
        e["sumber"] = "poles"
        if sebelumnya.strip():
            catat_riwayat(e, sebelumnya, sumber_lama)        # bisa dikembalikan lewat 🕘 Riwayat di editor juga
        per_jenis[jenis] += 1
    simpan_teks(pr, data)
    for p in potongan:
        k = f"{p[0]}-{p[-1]}"
        if k in st["selesai"]:
            st["selesai"][k] = _sidik_poles(es, p, sumber_tujuan)
    try:
        simpan_json(_file_poles(pr), st)
    except OSError:
        pass
    if gagal:
        print(f"[!] {gagal} dari {len(todo)} permintaan Poles tidak mendapat balasan: semua model AI sedang habis kuota "
              "atau dibatasi. Jalankan Cek AI untuk melihat model yang siap, lalu coba lagi nanti; bagian yang sudah "
              "selesai tidak diulang.")
    print(f"Selesai: {len(hasil)} baris dipoles" + (" (" + ", ".join(f"{n} {JENIS_POLES[j]}" for j, n in per_jenis.most_common())
                                                 + ")" if hasil else "") + ".")
    if hasil:
        print("Di editor, pilih tampilan 'Dipoles' untuk melihat sebelum/sesudahnya; tiap baris bisa diterima atau dibatalkan.")
        print("Masukkan ke game (Inject) lagi agar hasil poles tampil di game.")
    if gagal:
        print(f"{gagal} permintaan gagal (kuota/AI tidak tersedia); jalankan Poles lagi untuk melanjutkan.")
    return {"potongan": len(todo), "dipoles": len(hasil), "gagal": gagal, "jenis": dict(per_jenis)}
