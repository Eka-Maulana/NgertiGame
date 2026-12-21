# Bagian dari penerjemah.py (cek_ai). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# CEK AI: apakah key & model bisa dipakai, kuota masih ada?
# ==========================================================
def _klasifikasi(st):
    """status mentah dari _kirim -> (kode, keterangan singkat)"""
    if st == "OK":
        return "OK", "bisa dipakai"
    if st in ("BLOK", "KOSONG"):
        return "OK", "bisa dipakai (balasan tes kosong/diblok, tidak masalah)"
    if st.startswith("ERR:"):
        return "JARINGAN", f"gagal terhubung ({st[4:]})"
    kode, isi = st[5:8], st[9:]
    low = isi.lower()
    if kode == "429":
        if "perday" in low.replace(" ", "").replace("_", "").replace("-", "") or "daily" in low or "per day" in low:
            return "HARIAN", "kuota HARIAN habis (tunggu reset, kira-kira tengah malam waktu Pasifik)"
        m = re.search(r"retry(?:delay)?\D{0,12}(\d+(?:\.\d+)?)\s*s", low)
        return "LIMIT", "kena batas per menit/sementara" + (f", coba lagi ~{int(float(m.group(1)))} dtk" if m else "")
    if kode in ("400", "401", "403"):
        if "location" in low or "not supported" in low:
            return "WILAYAH", "tidak tersedia di wilayahmu / tidak diizinkan"
        return "KEY", f"key ditolak ({kode}): periksa key-nya"
    if kode == "404":
        return "MODEL", "model tidak tersedia untuk key ini"
    if kode.startswith("5") or kode == "503":
        return "SERVER", f"server penyedia sedang sibuk ({kode})"
    return "LAIN", f"HTTP {kode}: {isi[:60]}"


def cek_ai():
    if os.environ.get("PENERJEMAH_TES"):
        print("Mode uji (--tes): tidak ada permintaan sungguhan.")
        return
    if not any(SET.get(kk) for kk, _, _ in PENYEDIA.values()):
        print("Belum ada API key. Isi dulu di Pengaturan (5).")
        return
    k = Kolam()
    k.bangun()
    print(f"Menguji {len(k.kombinasi)} kombinasi key + model dengan permintaan sangat kecil "
          "(memakai sedikit sekali kuota)...")
    hasil = {}

    def uji(c):
        st = "ERR:Timeout"
        for _ in range(2):
            _t, st = _kirim(c, "Balas hanya dengan kata: OK", None, 0.0)
            if not st.startswith("ERR:"):
                break
        if _klasifikasi(st)[0] == "LIMIT":                # batas per menit: tunggu sebentar lalu coba sekali lagi
            t = tunggu_dari(st.lower()) or jeda_dasar_model(c["prov"], c["model"], c.get("base"))
            time.sleep(min(12.0, max(1.0, float(t))))
            _t, st2 = _kirim(c, "Balas hanya dengan kata: OK", None, 0.0)
            if not st2.startswith("ERR:"):
                st = st2
        return c, st

    def uji_key(daftar):
        """Model-model satu key diuji bergantian (bukan serentak) dengan jarak per akun, agar batas per menit
        akun (OpenRouter, Z.ai, Cloudflare) tidak habis oleh cek itu sendiri."""
        out = []
        for i, c in enumerate(daftar):
            if i:
                time.sleep(jeda_akun(c["prov"], c.get("base")) if CEK_AI_JEDA is None else CEK_AI_JEDA)
            out.append(uji(c))
        return out

    per_kunci = {}
    for c in sorted(k.kombinasi, key=lambda x: x.get("prio", 0)):
        per_kunci.setdefault(c["key"] or c["label"], []).append(c)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for hasil_key in pool.map(uji_key, per_kunci.values()):
            for c, st in hasil_key:
                hasil[c["id"]] = (c, *_klasifikasi(st))
    # laporan per key
    per_key = {}
    for c, kode, ket in hasil.values():
        per_key.setdefault(c["label"], []).append((c["model"], kode, ket))
    total_ok = 0
    for label in sorted(per_key):
        daftar = per_key[label]
        ok = [m for m, kd, _ in daftar if kd == "OK"]
        total_ok += len(ok)
        kk = next((v[0] for v in PENYEDIA.values() if v[1] == label[:1]), None)
        try:
            kunci = SET[kk][int(label[1:]) - 1]
        except (KeyError, ValueError, IndexError, TypeError):
            kunci = ""
        print(f"\n[{label}] key {samarkan(kunci)}: {len(ok)} dari {len(daftar)} model bisa dipakai")
        for m, kd, ket in daftar:
            print(f"   {'✓' if kd == 'OK' else '✗'} {m}: {ket}")
    kodes = Counter(kd for _, kd, _ in hasil.values())
    dibatasi = kodes.get("LIMIT", 0)
    print("\n--- KESIMPULAN ---")
    if total_ok:
        print(f"AI BISA DIPAKAI: {total_ok} dari {len(hasil)} kombinasi siap sekarang. Silakan terjemahkan.")
        if dibatasi:
            print(f"  {dibatasi} kombinasi lain sedang dibatasi per menit: bisa dipakai lagi setelah jeda, "
                  "jadi tidak dihitung rusak.")
        if total_ok + dibatasi <= 2:
            print("  Tapi tinggal sedikit; kurangi pekerja paralel ke 1-2 atau tambah key.")
    else:
        if dibatasi:
            print(f"AI BELUM SIAP SAAT INI: {dibatasi} kombinasi sedang dibatasi per menit (bisa dipakai lagi setelah jeda).")
            print("  - Tunggu 1-2 menit lalu cek lagi, atau langsung terjemahkan: jeda diatur otomatis.")
        else:
            print("AI TIDAK BISA DIPAKAI sekarang.")
        if kodes.get("HARIAN"):
            print("  - Kuota harian habis: tunggu reset (kira-kira pukul 16.00 WITA) atau tambah key dari akun lain / key Groq.")
        if kodes.get("KEY"):
            print("  - Ada key ditolak: periksa/ganti key di Pengaturan (3).")
        if kodes.get("JARINGAN"):
            print("  - Gagal terhubung: periksa koneksi internet.")
        if kodes.get("WILAYAH"):
            print("  - Dibatasi wilayah: coba penyedia lain (Groq) atau VPN yang diizinkan.")
    print("(Hasil ini kondisi saat ini; kuota bisa berubah selama menerjemahkan.)")
    print("Uji mutu terjemahan per penyedia ada di tombol tersendiri (Uji mutu AI).")


CEK_AI_JEDA = None      # tes: paksa jarak antar model satu key (detik); None = jeda_akun()


def uji_mutu_ai():
    """Uji mutu per penyedia (1 permintaan terjemahan kecil per penyedia), terpisah dari Cek AI."""
    if os.environ.get("PENERJEMAH_TES"):
        print("Mode uji (--tes): tidak ada permintaan sungguhan.")
        return []
    if not any(SET.get(kk) for kk, _, _ in PENYEDIA.values()) and not SET.get("penyedia_lain"):
        print("Belum ada API key. Isi dulu di Pengaturan.")
        return []
    k = Kolam()
    k.bangun()
    print("--- UJI MUTU PER PENYEDIA (1 permintaan kecil per penyedia) ---")
    out = eval_penyedia(k.kombinasi)
    for r in out:
        tanda = "✓" if r["lolos"] else "✗"
        print(f"  {tanda} {r['penyedia']} / {r['model']}: lapis 1 {'OK' if r['l1'] else 'GAGAL'}, "
              f"lapis 2 {'OK' if r['l2'] else 'GAGAL'}, {r['detik']} dtk"
              + (f", dilayani {r['dilayani']}" if r.get("dilayani") and r["dilayani"] != r["model"] else "")
              + (f" ({r['ket']})" if r.get("ket") else ""))
    print("Lapis 1 = balasan lengkap & terurai, lapis 2 = kode game tetap utuh.")
    return out


FILE_EVAL = os.path.join(KERJA, "eval_penyedia.json")
EVAL_SAMPEL = [(1, "\\N[1]、今日は\\C[2]いい天気\\C[0]だね。"), (2, "金貨を\\V[5]枚手に入れた！"),
               (3, "「待って！」\nアリスは走り出した。")]


def eval_penyedia(kombinasi, sampel=None):
    """Evaluasi otomatis per penyedia: 1 batch kecil berkode game ke model teratas tiap penyedia.
    Lapis 1 = balasan terurai & semua ID ada & selesai normal; Lapis 2 = kode/tag game utuh. Hasil disimpan ke eval_penyedia.json."""
    sampel = sampel or EVAL_SAMPEL
    per_prov = {}
    for c in sorted(kombinasi, key=lambda x: x.get("prio", 0)):
        per_prov.setdefault(c["prov"], []).append(c)
    prompt = ("Terjemahkan ke Bahasa Indonesia. Pertahankan semua kode seperti \\N[1], \\C[2], \\V[5] persis.\n"
              + "\n".join(f"{i}|{t.replace(chr(10), '<BR>')}" for i, t in sampel))
    out = []
    for prov, calon in per_prov.items():
        teks, st, c, t0 = None, "ERR:-", calon[0], time.time()
        for c in calon[:3]:                 # model teratas dibatasi/habis -> coba model berikutnya (maks 3)
            t0 = time.time()
            try:
                teks, st = _kirim(c, prompt, "Kamu penerjemah game. Balas hanya baris 'ID|terjemahan'.", 0.1, terjemah=True)
            except Exception as e:
                teks, st = None, f"ERR:{e.__class__.__name__}"
            if _klasifikasi(st)[0] not in ("LIMIT", "HARIAN", "MODEL"):
                break
        r = {"penyedia": PENYEDIA.get(prov, (0, 0, prov))[2] if prov in PENYEDIA else prov, "model": c["model"],
             "detik": round(time.time() - t0, 1), "dilayani": c.get("dilayani", ""), "l1": False, "l2": False, "ket": ""}
        if st == "OK" and teks:
            hasil = parse_balasan(teks, {i for i, _ in sampel})
            r["l1"] = not teks.endswith(POTONG) and len(hasil) == len(sampel)
            r["l2"] = r["l1"] and all(tag_sama(t.replace("\n", "<BR>"), hasil[i], KODE_RPGM) for i, t in sampel if i in hasil)
            if not r["l1"]:
                r["ket"] = f"{len(hasil)}/{len(sampel)} baris terurai"
            elif not r["l2"]:
                r["ket"] = "kode game berubah"
        else:
            r["ket"] = st[:80]
        r["lolos"] = r["l1"] and r["l2"]
        out.append(r)
    try:
        simpan_json(FILE_EVAL, {"waktu": time.strftime("%Y-%m-%d %H:%M:%S"), "hasil": out})
    except OSError:
        pass
    return out
