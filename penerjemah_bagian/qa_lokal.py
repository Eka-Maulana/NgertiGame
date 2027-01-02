# Bagian dari penerjemah.py (qa_lokal). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# ASISTEN QA LOKAL (0 token AI): laporan_qa.json sebelum Inject / Kemas APK
# ==========================================================
QA_KRITIS, QA_PERINGATAN, QA_SARAN = "KRITIS", "PERINGATAN", "SARAN"
_QA_ASING = re.compile(r"[\u3040-\u30ff\u4e00-\u9faf\uac00-\ud7af\u0400-\u04ff]")


def audit_qa_lokal(pr, tulis=True, maks=2000):
    """Audit heuristik semua terjemahan. Kode temuan: TAG_RUSAK (kritis), TEKS_TERPOTONG_UI, BELUM_DITERJEMAHKAN
    (peringatan), ISTILAH_TIDAK_KONSISTEN (saran). TAG_RUSAK yang bisa dipulihkan otomatis membawa saran_perbaikan.
    -> {"waktu_audit", "ringkasan": {kritis, peringatan, saran}, "temuan": [...]}"""
    data = muat_entries(pr)
    if not data:
        return None
    es = data["entries"]
    pola, ist = pola_engine(pr), baca_istilah(pr)
    peta = data.get("nama_peta") or {}
    tol = float(SET.get("toleransi_ui", 1.3))
    temuan = []
    hitung = Counter()

    def catat(i, e, tingkat, kode, pesan, saran=""):
        hitung[tingkat] += 1
        if len(temuan) >= maks:
            return
        rel = bagian_untuk(e, data.get("engine") or pr.engine, peta)[0]
        temuan.append({"id": e.get("id") or f"{rel}:{i}", "file": rel, "indeks": i, "tingkat": tingkat, "kode": kode,
                       "pesan": pesan, "asli": e["original"][:1000], "terjemahan": e.get("translation", "")[:1000],
                       "saran_perbaikan": saran})
    for i, e in enumerate(es):
        o, t = e.get("original", ""), e.get("translation", "") or ""
        if not t.strip() or e.get("kind") in ("lolos",):
            continue
        if t != o and not tag_sama(o, t, pola):
            baik = perbaiki_kode_rpgm(o, t)
            bisa = baik != t and tag_sama(o, baik, pola)
            hilang = [k for k in dict.fromkeys(pola.findall(o)) if o.count(k) > t.count(k)]
            catat(i, e, QA_KRITIS, "TAG_RUSAK",
                  ("Kode " + ", ".join(hilang[:4]) + " hilang/berubah pada terjemahan." if hilang else
                   "Kode/tag game pada terjemahan berbeda dengan asli.") + (" Bisa dipulihkan otomatis." if bisa else ""),
                  baik if bisa else "")
            continue
        b = e.get("batas_ui")
        if b and not e.get("batas_lunak") and panjang_terlihat(t.strip()) > b:
            catat(i, e, QA_PERINGATAN, "TEKS_TERPOTONG_UI",
                  f"Lebar {panjang_terlihat(t.strip())} kolom melebihi batas {b} (toleransi {tol:g}x asli): bisa terpotong di menu.")
        vt = pola.sub("", t)
        if (t.strip() == o.strip() and perlu_ulang(e, pola)) or (_QA_ASING.search(vt) and not e.get("lain")):
            catat(i, e, QA_PERINGATAN, "BELUM_DITERJEMAHKAN",
                  "Terjemahan masih sama dengan teks asli." if t.strip() == o.strip() else "Masih ada huruf Jepang/Korea/Kiril.")
            continue
        for a, tr in ist:
            if tr.strip() and istilah_dipaksa(a, tr, o, e.get("kind")) and not istilah_cocok(tr, t) \
                    and tr.strip().lower() not in t.lower():
                catat(i, e, QA_SARAN, "ISTILAH_TIDAK_KONSISTEN", f"Istilah '{a}' seharusnya '{tr}'.")
                break
    batas_baris = int(SET.get("pindai_batas_baris", 0) or 0)      # diisi alat Pindai terjemahan
    if batas_baris > 0:
        versi = defaultdict(set)
        for e in es:
            t = (e.get("translation") or "").strip()
            if t and t != (e.get("original") or "").strip():
                versi[(e.get("original") or "").strip()].add(re.sub(r"\s+", " ", t))
        for i, e in enumerate(es):
            o, t = e.get("original", ""), (e.get("translation") or "")
            if not t.strip() or t.strip() == o.strip() or e.get("kind") in ("lolos",):
                continue
            panjang = max((len(b.strip()) for b in pola.sub("", t).split("\n")), default=0)
            if panjang > batas_baris:
                catat(i, e, QA_SARAN, "BARIS_TERLALU_PANJANG", f"Satu baris {panjang} huruf, melebihi batas {batas_baris}.")
            elif len(versi.get(o.strip(), ())) > 1:
                catat(i, e, QA_SARAN, "TERJEMAHAN_TIDAK_SAMA",
                      f"Teks asli yang sama diterjemahkan {len(versi[o.strip()])} cara berbeda.")
    lap = {"waktu_audit": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "ringkasan": {"kritis": hitung[QA_KRITIS], "peringatan": hitung[QA_PERINGATAN], "saran": hitung[QA_SARAN]},
           "temuan": temuan}
    if tulis:
        simpan_json(os.path.join(pr.kerja, "laporan_qa.json"), lap)
    return lap


def audit_gaya_ai(pr, maks=60, per_batch=15):
    """QA tahap B (opsional, memakai kuota AI): AI berperan sebagai editor bahasa memeriksa dialog bertokoh yang lolos
    tahap A: kata ganti (aku/kamu, saya/Anda, hamba/Paduka) sesuai tokoh, dan kalimat yang terdengar seperti terjemahan
    harfiah. Temuan masuk laporan_qa.json (kode GAYA_BAHASA, tingkat SARAN) dengan saran_perbaikan. -> jumlah temuan."""
    lap = audit_qa_lokal(pr)
    data = muat_entries(pr)
    if not lap or not data:
        return 0
    es = data["entries"]
    pola = pola_engine(pr)
    bermasalah = {t["indeks"] for t in lap["temuan"]}
    cerita, tokoh = baca_ringkasan(pr)
    profil = {a: _urai_profil(sp) for a, _, sp in tokoh}
    calon = [i for i, e in enumerate(es)
             if i not in bermasalah and (e.get("pembicara") or "").strip() and e.get("kind") == "dialog"
             and (e.get("translation") or "").strip() and e["translation"] != e["original"] and tag_sama(e["original"], e["translation"], pola)
             and not e.get("tanda") == "ok"]
    calon = calon[:maks]
    if not calon:
        print("  [QA-AI] tidak ada dialog bertokoh yang perlu diaudit.")
        return 0
    bhs = "Inggris" if tujuan_en() else "Indonesia"
    sistem = (f"Kamu editor bahasa {bhs} untuk terjemahan game. Periksa setiap terjemahan: (1) kata ganti & sapaan sesuai "
              "tokoh dan lawan bicaranya (aku/kamu, saya/Anda, hamba/Paduka) dan konsisten; (2) kalimat yang kaku atau terdengar "
              "seperti terjemahan harfiah. Hanya laporkan yang benar-benar perlu diperbaiki. Pertahankan semua kode game "
              "(mis. \\N[1], \\V[2], [r], {w}) persis. Balas HANYA JSON: "
              '[{"id": nomor, "masalah": "penjelasan singkat", "saran": "terjemahan perbaikan"}]. Bila semua baik: [].')
    global KOLAM
    temuan, total = [], 0
    for k in range(0, len(calon), per_batch):
        kel = calon[k:k + per_batch]
        nama = sorted({es[i]["pembicara"].strip() for i in kel})
        prof = [f"- {n}: " + ", ".join(f"{x}={v}" for x, v in (profil.get(n) or {}).items() if v) for n in nama if profil.get(n)]
        prompt = (("Ringkasan cerita:\n" + cerita[:500] + "\n\n" if cerita and cerita.strip() != "CERITA: -" else "")
                  + ("Profil tokoh:\n" + "\n".join(prof) + "\n\n" if prof else "")
                  + "Baris:\n" + "\n".join(json.dumps({"id": i, "pembicara": es[i]["pembicara"], "asli": es[i]["original"][:300],
                                                       "terjemahan": es[i]["translation"][:300]}, ensure_ascii=False) for i in kel))
        if os.environ.get("PENERJEMAH_TES"):
            balas = json.dumps([{"id": kel[0], "masalah": "uji", "saran": es[kel[0]]["translation"] + "!"}])
        else:
            if KOLAM is None:
                KOLAM = Kolam()
                KOLAM.bangun()
            balas, _, st = panggil_ai(prompt, sistem, suhu=0.2)
            if st != "OK":
                print(f"  [QA-AI] berhenti: {st}")
                break
        m = re.search(r"\[.*\]", balas or "", re.S)
        try:
            hasil = json.loads(m.group(0)) if m else []
        except ValueError:
            hasil = []
        for h in hasil if isinstance(hasil, list) else []:
            try:
                i = int(h.get("id"))
            except (TypeError, ValueError, AttributeError):
                continue
            if i not in kel:
                continue
            saran = str(h.get("saran") or "").strip()
            e = es[i]
            if saran and not tag_sama(e["original"], saran, pola):
                saran = ""                                   # saran yang merusak kode game tidak ditawarkan
            rel = bagian_untuk(e, data.get("engine") or pr.engine, data.get("nama_peta") or {})[0]
            temuan.append({"id": e.get("id") or f"{rel}:{i}", "file": rel, "indeks": i, "tingkat": QA_SARAN, "kode": "GAYA_BAHASA",
                           "pesan": str(h.get("masalah") or "")[:300], "asli": e["original"][:1000],
                           "terjemahan": e["translation"][:1000], "saran_perbaikan": saran})
            total += 1
    lap["temuan"] += temuan
    lap["ringkasan"]["saran"] += total
    lap["audit_ai"] = {"waktu": time.strftime("%Y-%m-%dT%H:%M:%S"), "diperiksa": len(calon), "temuan": total}
    simpan_json(os.path.join(pr.kerja, "laporan_qa.json"), lap)
    print(f"  [QA-AI] {len(calon)} dialog diperiksa, {total} saran gaya bahasa -> laporan_qa.json")
    return total


def qa_terapkan_saran(pr, indeks):
    """Terapkan saran_perbaikan dari laporan_qa.json untuk entri bernomor `indeks` (list). -> jumlah diterapkan."""
    f = os.path.join(pr.kerja, "laporan_qa.json")
    data = muat_entries(pr)
    if not data or not os.path.exists(f):
        return 0
    lap = baca_json(f)
    pola, es, n = pola_engine(pr), data["entries"], 0
    mau = {int(x) for x in indeks}
    for t in lap.get("temuan", []):
        i = t.get("indeks")
        if i in mau and t.get("saran_perbaikan") and 0 <= i < len(es) and es[i]["translation"] == t.get("terjemahan"):
            if tag_sama(es[i]["original"], t["saran_perbaikan"], pola):
                lama = es[i]["translation"]
                es[i]["translation"] = t["saran_perbaikan"]
                catat_riwayat(es[i], lama, "qa")
                t["diterapkan"] = True
                n += 1
    if n:
        simpan_teks(pr, data)
        simpan_json(f, lap)
    return n


def qa_perbaiki_tag(pr):
    """Terapkan semua saran TAG_RUSAK yang bisa dipulihkan otomatis (\\N[1] -> [1] dsb.). -> jumlah yang diperbaiki."""
    data = muat_entries(pr)
    if not data:
        return 0
    pola, n = pola_engine(pr), 0
    for e in data["entries"]:
        o, t = e.get("original", ""), e.get("translation", "") or ""
        if t.strip() and t != o and not tag_sama(o, t, pola):
            baik = perbaiki_kode_rpgm(o, t)
            if baik == t or not tag_sama(o, baik, pola):       # "\\tharta" (kode menempel ke kata): dipisah dan ditaruh di tempatnya
                baik = betulkan_letak(o, t, pola)[0] or t
            if baik != t and tag_sama(o, baik, pola):
                e["translation"] = baik
                n += 1
    if n:
        simpan_teks(pr, data)
    return n


def ringkas_qa_sebelum_inject(pr):
    """Dipanggil sebelum Inject/Kemas APK: tidak memblokir, hanya memperbaiki tag yang pasti & melaporkan sisanya."""
    try:
        n = qa_perbaiki_tag(pr)
        lap = audit_qa_lokal(pr)
    except Exception as ex:                       # audit tidak boleh menggagalkan Inject
        print(f"  [QA] audit dilewati: {ex}")
        return None
    if not lap:
        return None
    r = lap["ringkasan"]
    if n:
        print(f"  [QA] {n} kode \\N[x]/\\V[x] yang rusak dipulihkan otomatis.")
    if r["kritis"] or r["peringatan"] or r["saran"]:
        print(f"  [QA] kritis {r['kritis']} · peringatan {r['peringatan']} · saran {r['saran']} -> {os.path.join(pr.kerja, 'laporan_qa.json')}"
              + (" (baris kritis tidak disuntik)" if r["kritis"] else ""))
    return lap


