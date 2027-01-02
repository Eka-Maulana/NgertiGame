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
    if e.get("sumber") == "manual" and not SET.get("poles_baris_manual", False):
        return None                    # sudah kamu betulkan sendiri (editor / Cek mutu): tidak ditimpa AI
    if e.get("lain") or e.get("tanda") == "kunci":
        return None                    # bahasa lain / dibiarkan asli: bukan teks yang diterjemahkan
    asli = (e.get("original") or "").strip()
    if asli and sumber_tujuan and deteksi_bahasa_teks(asli) in ("Jepang", "Korea", "Mandarin", "lain") \
            and not (e.get("translation") or "").strip():
        return None                    # game berbahasa tujuan: baris Jepang/Cina/Korea tanpa terjemahan bukan untuk dipoles
    if asli and not sumber_tujuan and baris_bukan_sumber(e):
        return None                    # bahasa asal disaring: baris berbahasa lain (mis. Cina di game Jepang) tidak dipoles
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
            "- janggal: kalimat kaku, terlalu harfiah, janggal atau sulit dipahami; tulis ulang agar terdengar seperti "
            "ucapan alami penutur asli (susunan kalimat boleh diubah), tanpa mengubah arti.\n"
            "- istilah: nama/istilah yang ditulis berbeda dari baris lain atau dari daftar istilah wajib.\n"
            "Aturan: jangan mengubah arti, isi, angka, penyangkalan (tidak/bukan), nama tokoh, atau kata ganti & gaya "
            "bicara tokoh (aku/kamu, gue/lo, saya/Anda). "
            "Jangan menambah atau membuang informasi. Semua kode, tag, dan simbol khusus (mis. \\N[1], [p], <color>, {0}) "
            "harus tetap persis sama dan di tempat yang sama. Baris yang sudah baik JANGAN disertakan. "
            "Teksnya fiksi (game) yang bisa bertema dewasa: baris yang tidak ingin kamu sunting cukup dilewati, jangan "
            "menulis komentar atau penolakan di dalam teks."
            + (" Sufiks sapaan setelah nama (-san, -chan, -kun, -sama, -senpai, -sensei, -dono) dan sapaan di depan nama "
               "(Mr., Mrs., Ms., Miss, Dr.) SENGAJA dipertahankan: jangan dibuang, jangan diganti Kak/Pak/Bu/Tuan/Nona, "
               "dan jangan dianggap salah ketik." if SET.get("pertahankan_sapaan", True) else "")
            + (" Kolom 'asli' adalah teks sumber: pakai hanya sebagai acuan arti." if ada_asli else
               " Tidak ada teks sumber: karena itu ubah sesedikit mungkin dan jangan menebak arti.")
            + "\nIsi 'teks' HANYA teks yang sudah dipoles untuk baris itu: tanpa nomor, nama pembicara, teks asli, atau tanda '|'."
            + "\nBalas JSON: {\"perbaikan\": [{\"id\": n, \"teks\": \"versi yang sudah dipoles\", "
            "\"jenis\": \"ketik|janggal|istilah\", \"alasan\": \"singkat\"}]}. Bila tidak ada yang perlu diperbaiki: "
            "{\"perbaikan\": []}.")


def prompt_poles(baris, ada_asli, istilah=(), cerita="", saran=None, nama=()):
    h = []
    if cerita:
        h.append("RINGKASAN CERITA:\n" + cerita[:600])
    # hanya istilah yang muncul di baris permintaan ini (dulu 40 istilah pertama, belum tentu yang dipakai)
    teks_semua = " ".join(f"{pem} {asli} {teks}" for _i, pem, asli, teks in baris)
    ist = [f"{a} = {b}" + (" (TETAP, jangan diterjemahkan)" if b == a else "")
           for a, b in istilah_relevan(teks_semua, list(istilah or ()), 40)]
    if ist:
        h.append("ISTILAH WAJIB (harus tetap dipakai persis; jangan diganti sinonim):\n" + "\n".join(ist))
    nm = sorted({n for n in nama or () if n and re.search(r"[A-Za-z]", n) and n.lower() in teks_semua.lower()})[:20]
    if nm:
        h.append("NAMA (ejaan tetap persis, jangan diganti/diartikan): " + ", ".join(nm))
    if ada_asli:
        bi = blok_idiom(" ".join(f"{pem} {asli}" for _i, pem, asli, _t in baris),
                        [a for a, _b in (istilah or ())] + [pem for _i, pem, _a, _t in baris]).strip()
        if bi:
            h.append(bi + "\nTerjemahan yang mengartikan ungkapan di atas kata per kata = 'janggal': perbaiki ke maknanya.")
    kepala = "id | pembicara | asli | teks" if ada_asli else "id | pembicara | teks"
    isi = [kepala]
    for i, pem, asli, teks in baris:
        isi.append(f"{i} | {pem} | {asli} | {teks}" if ada_asli else f"{i} | {pem} | {teks}")
    h.append("BARIS:\n" + "\n".join(isi))
    sr = [f"{i}: {saran[i]}" for i, *_r in baris if saran and saran.get(i)]
    if sr:
        # temuan ringan Cek kualitas (kaku/harfiah, idiom diterjemahkan kata per kata): dulu hanya dicatat, tidak pernah
        # diperbaiki. Baris ini boleh disusun ulang lebih bebas asal arti, nama, istilah, dan kode tetap.
        h.append("CATATAN PEMERIKSA (baris ini dinilai bermasalah oleh pemeriksa: perbaiki sesuai catatan bila memang benar "
                 "menurut teks asli; yang kaku/harfiah disusun ulang sewajarnya, idiom diganti padanan yang lazim; arti, "
                 "nama, dan kode tetap sesuai asli):\n" + "\n".join(sr))
    return "\n\n".join(h)


def istilah_hilang(lama_tl, baru_tl, istilah):
    """Istilah wajib (terjemahannya) yang ada di terjemahan lama tetapi hilang dari hasil Poles, atau None."""
    lo, bo = (lama_tl or "").lower(), (baru_tl or "").lower()
    for a, t in istilah or ():
        t = (t or "").strip()
        if len(t) >= 2 and t.lower() in lo and t.lower() not in bo:
            return a
    return None


def kode_mutu_teks(e, teks, ist, pola, sjis=False):
    """Kode peringatan Cek mutu untuk entri `e` bila terjemahannya `teks` (sama dengan yang dihitung ruang Cek mutu:
    kode/tag berbeda, cek_mutu, lebar kotak UI)."""
    x = dict(e, translation=teks)
    o = x.get("original") or ""
    ks = set(cek_mutu(x, ist or (), pola, sjis))
    if o.strip() and teks.strip() and teks != o and not tag_sama(o, teks, pola):
        ks.add("kode")
    b = x.get("batas_ui")
    if b and teks.strip() and teks != o and panjang_terlihat(teks) > b:
        ks.add("ui")
    return ks


_RE_INGKAR_TL = re.compile(r"\b(?:tidak|tak|bukan|jangan|belum|enggak|nggak|ngga|gak|kagak|ndak|not|never|no|nothing|"
                           r"nobody|none|nowhere|neither|nor|cannot|can't|won't|don't|doesn't|didn't|isn't|aren't|wasn't|"
                           r"weren't|shouldn't|wouldn't|couldn't|haven't|hasn't|hadn't|mustn't)\b|n't\b", re.I)
_ORANG_KG = {**{w: 1 for w in "aku saya gue gua gw ane beta hamba i me my".split()},
             **{w: 2 for w in "kamu anda lo lu elo kau engkau dikau you your".split()},
             **{w: 4 for w in "kalian kami kita we us our".split()}}


def orang_kg(t):
    """Himpunan 'orang' kata ganti (1 = pertama, 2 = kedua, 4 = jamak) di teks: kamu -> kau tetap orang kedua."""
    return {_ORANG_KG[w] for w in re.findall(r"[a-z']+", (t or "").lower()) if w in _ORANG_KG}


_KATA_GANTI_TL = frozenset("aku saya gue gua gw ane kamu anda lo lu elo kau engkau dikau kalian kami kita beta hamba "
                           "i me my you your we us our".split())


def invarian_rusak(lama, baru, nama=(), istilah=()):
    """Hasil Poles yang mengubah isi, bukan gaya: angka, penyangkalan (tidak/bukan/not), nama tokoh/istilah, atau
    kata ganti (aku/saya, kamu/Anda). -> alasan (str) atau None. Dulu penjaga hanya melihat kemiripan huruf, jadi
    'Aku tidak akan pergi' -> 'Aku akan pergi' lolos, sedangkan penghalusan yang menyusun ulang kalimat ditolak."""
    if sorted(re.findall(r"\d+", lama)) != sorted(re.findall(r"\d+", baru)):
        return "angka berubah"
    if len(_RE_INGKAR_TL.findall(lama)) != len(_RE_INGKAR_TL.findall(baru)):
        return "penyangkalan berubah"
    lo, bo = lama.lower(), baru.lower()
    # nama yang dibetulkan ke ejaan resmi (glosarium/NAMA/saran ejaan): "Syouta" -> "Shouta" bukan perubahan isi
    resmi = [str(n).strip().lower() for n in list(nama or ()) + [t for _a, t in (istilah or ()) if t] if str(n).strip()]
    dibetulkan = any(len(n) >= 2 and n in bo and n not in lo for n in resmi)
    for n in list(nama or ()) + [t for _a, t in (istilah or ()) if t]:
        n = str(n).strip()
        if len(n) >= 2 and re.search(r"[A-Za-z]", n) and n.lower() in lo and n.lower() not in bo:
            return f"nama/istilah {n} hilang"
    # nama yang belum ada di daftar: kata berhuruf besar di tengah kalimat dan teks berwarna (\C[n]…\C[0]) tetap ada
    for m in re.finditer(r"\\C\[[1-9]\d*\]([^\\]{2,30})\\C\[0\]", lama):
        if m.group(1).strip() and m.group(1).strip().lower() not in bo and not dibetulkan:
            return f"teks berwarna {m.group(1).strip()} berubah"
    for m in re.finditer(r"(?<![.!?。！？\n\"“「(\[])\s+([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})*)", lama):
        w = m.group(1)
        if w.lower() not in _KATA_GANTI_TL and w not in ("Tuan", "Nona", "Nyonya", "Kak", "Pak", "Bu", "Mbak", "Mas") \
                and w.lower() not in bo and not dibetulkan:
            return f"nama {w} hilang"
    kg = lambda t: {w for w in re.findall(r"[a-z']+", t) if w in _KATA_GANTI_TL}
    if kg(lo) != kg(bo):
        return "kata ganti berubah"
    return None


# sapaan di kalimat asli (Jepang/Korea/Mandarin): bila ada, sapaan di terjemahan memang dari aslinya
_RE_SAPAAN_SUMBER = re.compile(r"さん|ちゃん|くん|君|様|さま|先輩|先生|殿|씨|님|선배|언니|오빠|누나|형|小姐|先生|少爷|公子|大人|师父")


def saring_poles(perbaikan, lama, pola, a_asli=None, pem=None, istilah=None, nama=(), mutu=None, saran=None):
    """Validasi tiap perbaikan dari AI -> {id: (teks_baru, jenis, alasan)}. Ditolak bila: id tak dikenal, sama saja,
    kode/tag berubah, panjang berubah jauh, isinya berubah terlalu banyak (bukan lagi memoles), atau (mutu: fungsi
    (id, teks) -> kode Cek mutu) hasilnya memunculkan peringatan Cek mutu yang belum ada di teks lama."""
    import difflib
    out = {}
    for x in perbaikan or []:
        try:
            i = int(x.get("id"))
        except (TypeError, ValueError):
            continue
        if i not in lama:
            continue
        baru = buang_pipa(a_asli.get(i, "") if a_asli else "", str(x.get("teks") or ""), (pem or {}).get(i, ""),
                          nama=nama)
        if "|" in baru and "|" not in lama[i]:
            continue                                  # masih berisi salinan format baris ('nama | asli | teks')
        if baris_penolakan(baru, (a_asli or {}).get(i) or lama[i]) and not baris_penolakan(lama[i]):
            continue                                  # AI menolak / berkomentar soal batasan, bukan hasil poles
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
        asli_i = a_asli.get(i) if a_asli else None
        if asli_i and tag_sama(asli_i, baru, pola):   # jumlah kodenya sama belum cukup: warnanya harus tetap di kata yang benar
            x_b, st = betulkan_letak(asli_i, baru, pola)
            if st == "salah" or (curiga_letak(asli_i, x_b, pola) > curiga_letak(asli_i, a, pola)):
                continue
            baru = x_b
            if baru.strip() == a.strip():
                continue
        if sapaan_hilang(a, baru) and not (a_asli and saran and saran.get(i) and not hitung_sapaan(a_asli.get(i, ""))
                                            and not _RE_SAPAAN_SUMBER.search(a_asli.get(i, ""))):
            continue                                  # -san/-chan/Mr./Ms. dibuang atau diganti: bukan memoles
        if istilah and istilah_hilang(a, baru, istilah):
            continue                                  # istilah wajib (mis. Tidur) dibuang/diganti sinonim: ditolak
        n_a, n_b = len(a.strip()), len(baru.strip())
        bebas = bool(saran and saran.get(i))         # ditandai Cek kualitas: boleh disusun ulang lebih jauh
        rusak = invarian_rusak(a, baru, nama, istilah)
        # kalimat kaku/harfiah ("kamu bicara dua kalimat lebih sedikit" -> "diam kau") wajar berganti struktur & kata ganti
        kaku = bebas and re.search(r"kaku|harfiah|literal|janggal|idiom|peribahasa|makna|ungkapan|tidak alami|awkward",
                                   saran.get(i), re.I)
        if rusak and not (bebas and rusak in ("kata ganti berubah", "penyangkalan berubah")
                          and re.search(r"kata.ganti|salah.arti|negasi|penyangkal", saran.get(i), re.I)) \
                and not (kaku and rusak == "kata ganti berubah" and orang_kg(a) >= orang_kg(baru)):
            continue                                  # isi berubah (angka/negasi/nama/kata ganti): bukan memoles
        # isi terjaga: penghalusan boleh menyusun ulang kalimat lebih jauh (dulu 43% penghalusan bersih ditolak)
        if n_a >= 8 and not ((0.3 if kaku else 0.5 if bebas else 0.55) * n_a <= n_b <= (1.8 if bebas else 1.7) * n_a + 6):
            continue
        r = difflib.SequenceMatcher(None, a.lower(), baru.lower()).ratio()
        if r < (0.1 if kaku else 0.3 if bebas else 0.4 if jenis == "janggal" else 0.6):
            continue
        if mutu is not None and mutu(i, baru) - mutu(i, a):
            continue                                  # dulu lolos: Cek mutu bertambah setelah Poles
        out[i] = (baru, jenis, str(x.get("alasan") or "").strip()[:160])
    return out


def _sidik_poles(es, ids, sumber_tujuan):
    return hashlib.sha1("\x00".join(str(baris_dipoles(es[i], sumber_tujuan) or "") for i in ids)
                        .encode("utf-8")).hexdigest()[:12]


def _kunci_baris(e):
    return str(e.get("id") or f"{e.get('file', '')}|{e.get('path', '')}")


def _sidik_baris(teks):
    return hashlib.sha1(str(teks or "").encode("utf-8")).hexdigest()[:10]


def _muat_status_poles(pr, es, ids, sumber_tujuan):
    """Status per baris {kunci: sidik teks saat terakhir dipoles}. Dulu dicatat per potongan ("i0-iN") dan hanya di akhir
    proses, jadi Poles yang terhenti (aplikasi ditutup, dimatikan sistem) mulai lagi dari awal, dan batas potongan bergeser
    begitu ada baris baru yang diterjemahkan. Catatan lama diubah otomatis."""
    try:
        st = baca_json(_file_poles(pr)) if os.path.exists(_file_poles(pr)) else {}
    except Exception:
        st = {}
    if not isinstance(st.get("baris"), dict):
        st["baris"] = {}
    lama = st.pop("selesai", None)
    if isinstance(lama, dict):
        for k, sidik in lama.items():
            try:
                a, b = (int(x) for x in k.split("-"))
            except ValueError:
                continue
            pot = [i for i in ids if a <= i <= b]
            if pot and sidik and sidik == _sidik_poles(es, pot, sumber_tujuan):
                for i in pot:
                    st["baris"][_kunci_baris(es[i])] = _sidik_baris(baris_dipoles(es[i], sumber_tujuan))
    return st


MODE_LANJUT = [False]     # True saat dijalankan dari tombol Lanjutkan di aplikasi: menu lanjut/ulang tidak ditanyakan


def _skor_uji_berlaku(pr):
    """{pid: skor} bab uji game ini yang masih berlaku (UJI_BERLAKU)."""
    uji, kini = {}, time.time()
    try:
        if os.path.exists(_file_uji(pr)):
            for pid, v in (baca_json(_file_uji(pr)) or {}).items():
                if isinstance(v, dict) and kini - float(v.get("waktu", 0) or 0) < UJI_BERLAKU and v.get("skor") is not None:
                    uji[pid] = int(v["skor"])
    except (OSError, ValueError, TypeError):
        return {}
    return uji


def larangan_poles(pr):
    """Model yang tidak pernah dipakai Poles -> {pid: sebab}: dikecualikan pengguna di tabel peringkat, atau skor bab
    ujinya di game ini di bawah CEK_SKOR_MIN. Poles lebih baik menunggu kuota daripada memakai model lemah: baris yang
    sudah diterjemahkan dengan baik bisa menjadi lebih buruk."""
    out = {pid: f"skor uji {n}" for pid, n in _skor_uji_berlaku(pr).items() if n < CEK_SKOR_MIN}
    out.update((pid, "dikecualikan") for pid in pengecek_kecuali())
    return out


def urut_model_poles(pr, kolam):
    """Urutan model untuk Poles, terbaik dulu. -> [(pid, skor, asal)]
    1. Model yang punya skor bab uji game ini (masih berlaku, lolos minimal): skor tertinggi dulu. Bab uji menanam
       kesalahan di baris game ini lalu menghitung berapa yang tertangkap, jadi paling cocok untuk Poles.
    2. Model lain menurut tabel mutu (lintas penyedia, bukan penyedia utama dulu).
    Model di larangan_poles (dikecualikan / skor bab uji rendah) tidak ikut, juga tidak sebagai cadangan."""
    if kolam is None or not kolam.kombinasi:
        return []
    uji, larang = _skor_uji_berlaku(pr), larangan_poles(pr)
    awal = {}
    for c in kolam.kombinasi:
        if c["id"] in kolam.mati or c["key"] in kolam.key_mati:
            continue
        pid = f"{c['prov']}:{c['model']}"
        if pid in larang:
            continue
        awal[pid] = min(awal.get(pid, c.get("prio", 0)), c.get("prio", 0))

    def kunci(pid):
        if pid in uji:
            return (0, -uji[pid], awal[pid])
        return (1, -skor_tabel(pid.split(":", 1)[1]), awal[pid])
    return [(pid, uji.get(pid, skor_tabel(pid.split(":", 1)[1])), "bab uji" if pid in uji else "tabel")
            for pid in sorted(awal, key=kunci)]


def pasang_urutan_poles(kolam, urutan):
    """Model terbaik dipakai dulu: tiap model jadi tingkat sendiri (prio), jadi model berikutnya baru dipakai bila
    model di depannya habis kuota, macet, atau terlalu lama menunggu. -> prio lama (untuk dikembalikan)."""
    lama = {id(c): c.get("prio", 0) for c in kolam.kombinasi}
    pos = {pid: n for n, (pid, _s, _a) in enumerate(urutan)}
    for c in kolam.kombinasi:
        pid = f"{c['prov']}:{c['model']}"
        c["prio"] = pos.get(pid, len(pos)) * 1000 + c.get("prio", 0) % 1000
    return lama


def kembalikan_urutan(kolam, lama):
    for c in kolam.kombinasi:
        if id(c) in lama:
            c["prio"] = lama[id(c)]


def poles_terjemahan(pr, paksa_ulang=False):
    """Poles semua baris dialog/pilihan yang sudah berbahasa tujuan. Progres disimpan per baris selama proses berjalan,
    jadi Poles yang terhenti melanjutkan dari baris yang belum dipoles. -> ringkasan dict atau None."""
    global KOLAM
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ambil teks dulu.")
        return None
    es = data["entries"]
    pola = pola_engine(pr)
    sumber_tujuan = sumber_setara_tujuan(es)
    ingat_lain(es, pola)
    ids = [i for i, e in enumerate(es) if baris_dipoles(e, sumber_tujuan)]
    if not ids:
        print("Belum ada teks berbahasa " + nama_tujuan() + " yang bisa dipoles. Terjemahkan dulu, atau pilih "
              "bahasa sumber Indonesia di Pengaturan bila game ini aslinya sudah berbahasa Indonesia.")
        return {"potongan": 0, "dipoles": 0}
    st = _muat_status_poles(pr, es, ids, sumber_tujuan)
    sudah = lambda i: st["baris"].get(_kunci_baris(es[i])) == _sidik_baris(baris_dipoles(es[i], sumber_tujuan))
    n_sudah = sum(1 for i in ids if sudah(i))

    def catat_total():
        """Jumlah baris untuk layar game, dicatat sebelum hasil pertama datang supaya kemajuannya langsung terlihat."""
        if (st.get("total"), st.get("sudah")) != (len(ids), n_sudah):
            st["total"], st["sudah"] = len(ids), n_sudah
            try:
                simpan_json(_file_poles(pr), st)
            except OSError:
                pass
    if n_sudah:
        catat_total()
    if paksa_ulang:
        st["baris"], n_sudah = {}, 0
    elif n_sudah:
        sisa = len(ids) - n_sudah
        print()
        if not sisa and MODE_LANJUT[0]:
            j = "0"
        elif sisa and MODE_LANJUT[0]:
            print(f"Melanjutkan Poles: {n_sudah} dari {len(ids)} baris sudah dipoles, {sisa} baris lagi.")
            j = "1"
        elif sisa:
            UI.menu("Poles terjemahan", [(None, [
                ("1", f"Lanjutkan ({sisa} baris lagi)", "", "Baris yang sudah dipoles tidak diulang."),
                ("2", "Mulai ulang dari awal", "", "Semua baris dipoles lagi; hasil poles sebelumnya tetap bisa dibatalkan di editor."),
                ("0", "Batal")])],
                status=[f"Sudah dipoles: {n_sudah} dari {len(ids)} baris ({100 * n_sudah // len(ids)}%)."])
            j = tanya("Pilih", "1").strip()
        else:
            UI.menu("Poles terjemahan", [(None, [
                ("2", "Mulai ulang dari awal", "", "Semua baris dipoles lagi."),
                ("0", "Kembali")])],
                status=[f"Semua {len(ids)} baris sudah dipoles. Baris yang terjemahannya berubah akan dipoles lagi otomatis."])
            j = tanya("Pilih", "0").strip()
        if j == "0" or (not sisa and j != "2"):
            print("Semua baris sudah dipoles." if not sisa else "Dibatalkan.")
            return {"potongan": 0, "dipoles": 0}
        if j == "2":
            st["baris"], n_sudah = {}, 0
    todo_baris = [i for i in ids if not sudah(i)]
    potongan, kini, kunci = [], [], None
    for i in todo_baris:
        k = es[i].get("grup") or es[i].get("file") or ""
        # berkas/grup kecil digabung sampai ±60 baris per permintaan: dulu tiap berkas kecil jadi satu permintaan sendiri,
        # jadi game dengan banyak berkas pendek mengirim ratusan permintaan kecil dan cepat kena batas per menit
        if kini and (len(kini) >= POLES_UKURAN or (k != kunci and len(kini) >= POLES_UKURAN * 3 // 4)):
            potongan.append(kini)
            kini = []
        kunci = k
        kini.append(i)
    if kini:
        potongan.append(kini)
    todo = potongan
    if not todo:
        print("Semua baris sudah dipoles.")
        return {"potongan": 0, "dipoles": 0}
    ada_asli = not sumber_tujuan
    print(f"\n== POLES TERJEMAHAN: {pr.nama} ==\n{len(ids)} baris, {len(todo)} permintaan"
          + (f" (lanjut: {n_sudah} baris sudah dipoles sebelumnya)" if n_sudah else "")
          + (" (game berbahasa " + nama_tujuan() + ": dipoles tanpa teks sumber, arti tidak diubah)" if sumber_tujuan
             else " (teks asli dipakai sebagai acuan arti)"))
    if os.environ.get("PENERJEMAH_TES") and not getattr(pr, "_tes_poles", False):
        return None
    if KOLAM is None or not KOLAM.kombinasi:
        if not os.environ.get("PENERJEMAH_TES"):
            KOLAM = Kolam()
            KOLAM.bangun()
    kol = KOLAM
    urutan = urut_model_poles(pr, kol)
    larang = larangan_poles(pr)
    lewat = sorted({pid for c in (kol.kombinasi if kol else ()) for pid in (f"{c['prov']}:{c['model']}",) if pid in larang})
    if lewat:
        print("Tidak dipakai untuk Poles: " + ", ".join(f"{pid.split(':', 1)[1]} ({larang[pid]})" for pid in lewat[:6])
              + (f", dan {len(lewat) - 6} model lain" if len(lewat) > 6 else "") + ".")
    st.pop("henti", None)
    if lewat and not urutan:
        st["henti"] = "tidak ada model AI yang layak"
        st["total"], st["sudah"] = len(ids), n_sudah
        simpan_json(_file_poles(pr), st)
        print("[!] Poles belum dijalankan: tidak ada model AI yang layak saat ini. Model lain habis kuota, dikecualikan, atau "
              f"skor ujinya di bawah {CEK_SKOR_MIN}. Lanjutkan setelah kuota pulih, tambah key di Pengaturan, atau buka "
              "Periksa > Peringkat AI pengecek untuk memakai lagi model yang dikecualikan.")
        return {"potongan": len(todo), "dipoles": 0, "gagal": len(todo), "sudah": n_sudah, "total": len(ids)}
    prio_lama = pasang_urutan_poles(kol, urutan) if urutan else None
    if urutan:
        print("Model Poles, terbaik dulu: " + ", ".join(
            f"{pid.split(':', 1)[1]} ({'skor bab uji' if a == 'bab uji' else 'tabel mutu'} {sk})"
            for pid, sk, a in urutan[:4]) + (f", lalu {len(urutan) - 4} model cadangan" if len(urutan) > 4 else ""))
    if not st.get("total"):
        catat_total()
    try:
        return _poles_jalan(pr, data, es, ids, st, sudah, n_sudah, todo, pola, sumber_tujuan, ada_asli)
    finally:
        if prio_lama:
            kembalikan_urutan(kol, prio_lama)


def _poles_jalan(pr, data, es, ids, st, sudah, n_sudah, todo, pola, sumber_tujuan, ada_asli):
    cerita, _tokoh = baca_ringkasan(pr)
    cerita = "" if cerita.strip() == "CERITA: -" else cerita
    ist = baca_istilah(pr)
    nama_p = nama_tokoh(pr, es)
    try:                                       # ejaan nama tempat/kelompok (saran) ikut dijaga & boleh jadi ejaan pembetulan
        nama_p = set(nama_p) | {t for _a, t in baca_istilah_saran(pr)}
    except Exception:
        catat_galat_diam()
    tandai_lain(es, pola)
    sjis = getattr(pr, "engine", "") in MESIN_SJIS
    mutu = lambda i, t: kode_mutu_teks(es[i], t, ist, pola, sjis)
    gagal, n_dipoles, n_tolak = 0, 0, 0
    per_jenis = Counter()
    BERHENTI.clear()
    prog = Progres("Memoles", len(todo), sum(len(p) for p in todo))
    prog.satuan, prog.satuan_batch = "baris", "permintaan"
    if n_sudah:
        prog.ket = f"lanjut dari {n_sudah}/{len(ids)} baris"
    prog.mulai()
    simpan_t = [time.time(), False]

    def simpan(paksa=False):
        """Simpan teks & status poles bertahap: hasil yang sudah jadi tidak hilang bila proses terhenti."""
        if not simpan_t[1] or (not paksa and time.time() - simpan_t[0] < 15):
            return
        try:
            simpan_teks(pr, data)
            st["total"], st["sudah"] = len(ids), sum(1 for i in ids if sudah(i))   # untuk tombol Lanjutkan
            simpan_json(_file_poles(pr), st)
            simpan_t[0], simpan_t[1] = time.time(), False
        except OSError:
            pass

    def terapkan(pot, h):
        nonlocal n_dipoles
        for i, (baru, jenis, alasan) in h.items():
            e = es[i]
            sebelumnya = e.get("translation") or ""
            sumber_lama = e.get("sumber") or ""
            pl = e.get("poles") if isinstance(e.get("poles"), dict) else None
            e["poles"] = {"jenis": jenis, "alasan": alasan,
                          # dipoles lagi: 'lama' tetap teks sebelum poles pertama, jadi Batalkan kembali ke teks semula
                          "lama": pl["lama"] if pl and e.get("sumber") == "poles" else
                          (sebelumnya if sebelumnya.strip() else e.get("original", "")),
                          "sumber_lama": pl.get("sumber_lama", "") if pl and e.get("sumber") == "poles" else sumber_lama}
            e["translation"] = baru
            e["sumber"] = "poles"
            e.pop("cek_saran", None)
            if sebelumnya.strip():
                catat_riwayat(e, sebelumnya, sumber_lama)        # bisa dikembalikan lewat 🕘 Riwayat di editor juga
            per_jenis[jenis] += 1
            n_dipoles += 1
        for i in pot:
            st["baris"][_kunci_baris(es[i])] = _sidik_baris(baris_dipoles(es[i], sumber_tujuan))
        simpan_t[1] = True

    lemah = set(larangan_poles(pr))

    def kerja(pot):
        lama = {i: baris_dipoles(es[i], sumber_tujuan) for i in pot}
        baris = [(i, (es[i].get("pembicara") or "").strip(), _bersih(es[i]["original"], pola) if ada_asli else "",
                  lama[i]) for i in pot]
        saran = {i: str(es[i]["cek_saran"])[:140] for i in pot if es[i].get("cek_saran") and ada_asli
                 and not str(es[i]["cek_saran"]).startswith("terjemahan ulang membuang")}
        teks, _label, s = panggil_ai(prompt_poles(baris, ada_asli, ist, cerita, saran, nama_p), sistem_poles(ada_asli), suhu=0.2,
                                     baris=len(pot), skema=SKEMA_POLES, hindari=lemah | pengecek_kecuali())
        if s != "OK":
            return pot, None, s
        return pot, saring_poles(urai_temuan(teks), lama, pola, {i: es[i].get("original", "") for i in pot},
                                 {i: (es[i].get("pembicara") or "").strip() for i in pot}, ist, nama_p, mutu, saran), s

    ex = ThreadPoolExecutor(max_workers=max(1, min(len(todo), jumlah_pekerja())))
    try:
        antre, putaran = list(todo), 0
        while antre:
            futs = [ex.submit(kerja, p) for p in antre]
            ulang, habis, belah = [], False, False
            while futs:                                   # menunggu bertahap: Hentikan langsung terasa
                selesai_f, futs = wait(futs, timeout=0.5)
                for f in selesai_f:
                    pot, h, s = f.result()
                    if h is None:
                        habis = habis or s == "HABIS"
                        if s == "BLOK" and len(pot) > 4:  # kebesaran/diblok: belah dua, kirim lagi
                            ulang += [pot[:len(pot) // 2], pot[len(pot) // 2:]]
                            belah = True
                        elif s == "BLOK":
                            # beberapa baris ini ditolak AI: dicatat selesai (tetap memakai terjemahannya). Dulu dikirim
                            # lagi tiap putaran dan tiap Poles dijalankan, jadi progres tidak pernah sampai 100%
                            terapkan(pot, {})
                            n_tolak += len(pot)
                            prog.tambah(ok=len(pot))
                        else:
                            ulang.append(pot)
                        continue
                    terapkan(pot, h)                      # langsung di sini (satu thread): aman dan tersimpan bertahap
                    prog.tambah(ok=len(pot))
                simpan()
                if BERHENTI.is_set():
                    raise KeyboardInterrupt
            putaran += 0 if belah else 1               # memisahkan baris yang ditolak bukan percobaan ulang
            # permintaan yang gagal dicoba lagi di proses yang sama (dulu harus menjalankan Poles berkali-kali);
            # berhenti bila semua model memang habis kuota (HABIS) atau sudah 3 putaran
            if not ulang or putaran >= 3 or habis:
                gagal += len(ulang)
                prog.tambah(miss=sum(len(p) for p in ulang))
                break
            antre = ulang
            prog.ket = f"mengulang {sum(len(p) for p in ulang)} baris yang tadi gagal"
        ex.shutdown(wait=True)
    except KeyboardInterrupt:
        BERHENTI.set()
        ex.shutdown(wait=False, cancel_futures=True)      # hasil yang sudah masuk tetap disimpan di bawah
    finally:
        prog.selesai()
        simpan_t[1] = True
        simpan(paksa=True)
    total_sudah = sum(1 for i in ids if sudah(i))
    if gagal and not BERHENTI.is_set():
        st["henti"] = "kuota AI yang layak habis atau dibatasi"
        simpan_t[1] = True
        simpan(paksa=True)
    if n_tolak:
        print(f"[Info] {n_tolak} baris dilewati karena AI menolak memoles isinya; terjemahannya tetap dipakai.")
    if gagal:
        print(f"[!] {gagal} dari {len(todo)} permintaan Poles tidak mendapat balasan: semua model AI yang layak sedang "
              "habis kuota atau dibatasi. Tekan Lanjutkan setelah kuota pulih (model siap: Cek AI); bagian yang sudah "
              "selesai tidak diulang.")
    print(f"Selesai: {n_dipoles} baris dipoles" + (" (" + ", ".join(f"{n} {JENIS_POLES[j]}" for j, n in per_jenis.most_common())
                                                 + ")" if n_dipoles else "") + ".")
    print(f"Progres poles: {total_sudah} dari {len(ids)} baris sudah diperiksa"
          + ("." if total_sudah >= len(ids) else "; jalankan Poles lagi untuk melanjutkan dari sini."))
    if n_dipoles:
        print("Di editor, pilih tampilan 'Dipoles' untuk melihat sebelum/sesudahnya; tiap baris bisa diterima atau dibatalkan.")
        print("Masukkan ke game (Inject) lagi agar hasil poles tampil di game.")
    return {"potongan": len(todo), "dipoles": n_dipoles, "gagal": gagal, "jenis": dict(per_jenis),
            "sudah": total_sudah, "total": len(ids)}


def _label_kode(k, ist):
    return {"kode": "kode game berbeda", "ui": "terlalu lebar untuk kotaknya"}.get(k) or label_mutu(k, ist)


def poles_bermasalah(pr, data=None):
    """Baris hasil Poles (belum diterima) yang sebaiknya dikembalikan: (a) setelah dipoles muncul peringatan Cek mutu yang
    tidak ada di teks sebelum dipoles, atau (b) sebelum dipoles sudah kamu betulkan sendiri (sumber manual) lalu
    tertimpa Poles. -> [{"i", "id", "rel", "asli", "sekarang", "lama", "alasan"}]"""
    data = data or muat_entries(pr)
    if not data:
        return []
    es = data["entries"]
    pola, ist = pola_engine(pr), baca_istilah(pr)
    tandai_lain(es, pola)
    sjis = getattr(pr, "engine", "") in MESIN_SJIS
    asal = getattr(pr, "_asal", {}) or {}
    out = []
    for i, e in enumerate(es):
        p = e.get("poles")
        if not isinstance(p, dict) or e.get("sumber") != "poles":
            continue
        kini, lama = e.get("translation") or "", p.get("lama") or ""
        alasan = []
        if p.get("sumber_lama") == "manual":
            alasan.append("sudah kamu betulkan sendiri sebelum dipoles")
        if lama.strip() and lama != e.get("original"):
            baru_k = kode_mutu_teks(e, kini, ist, pola, sjis) - kode_mutu_teks(e, lama, ist, pola, sjis)
            alasan += ["muncul setelah dipoles: " + _label_kode(k, ist) for k in sorted(baru_k)]
        if not alasan:
            continue
        rel = asal.get(e.get("id")) or bagian_untuk(e, data.get("engine") or pr.engine, data.get("nama_peta") or {})[0]
        out.append({"i": i, "id": str(e.get("id") or f"{e.get('file')}|{e.get('path')}"), "rel": rel,
                    "asli": e.get("original", "")[:2000], "sekarang": kini[:2000], "lama": lama[:2000], "alasan": alasan})
    return out


def poles_kembalikan(pr, ids=None):
    """Kembalikan baris hasil Poles ke teks sebelum dipoles (seperti tombol Batalkan di editor). ids: daftar id dari
    poles_bermasalah (None = semua yang bermasalah). Baris yang dikembalikan dicatat sudah dipoles, jadi Poles
    berikutnya tidak langsung memolesnya lagi. -> jumlah baris."""
    data = muat_entries(pr)
    if not data:
        return 0
    es = data["entries"]
    calon = poles_bermasalah(pr, data)
    pilih = None if ids is None else {str(x) for x in ids}
    st = _muat_status_poles(pr, es, [], False)
    tujuan = sumber_setara_tujuan(es)
    n = 0
    for c in calon:
        if pilih is not None and c["id"] not in pilih:
            continue
        e = es[c["i"]]
        p = e.get("poles") or {}
        kini = e.get("translation") or ""
        lama = p.get("lama")
        e["translation"] = lama if lama is not None and lama != e.get("original") else (lama if p.get("sumber_lama") else "")
        e["sumber"] = p.get("sumber_lama") or "manual"
        e.pop("poles", None)
        catat_riwayat(e, kini, "poles")
        st["baris"][_kunci_baris(e)] = _sidik_baris(baris_dipoles(e, tujuan))
        n += 1
    if n:
        simpan_teks(pr, data)
        simpan_json(_file_poles(pr), st)
    return n

