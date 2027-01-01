# Bagian dari penerjemah.py (tinjau). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# TINJAU.JSON (Tier 2): teks berisiko diekstrak terpisah, AI & inject hanya untuk yang disetujui (boleh: true)
# ==========================================================
CATATAN_TINJAU = {
    "komentar": "Comment 108/408. AMAN diterjemahkan bila ini narasi atau credit. Penanda yang dibaca plugin sudah dipisah dan ditulis kembali apa adanya. "
                "JANGAN isi jika baris berisi tag plugin <...> atau directive @...",
    "script_aman": "String argumen $gameMessage.* (RPG Maker MV/MZ) atau $game_message.* (VX Ace). AMAN diterjemahkan.",
    "script_manual": "Script 355 di luar whitelist. HATI-HATI: bisa berisi logika/nama variabel. Isi hanya jika ini teks dialog; jangan ubah nama variabel atau angka.",
    "plugin_cmd": "Plugin command 356/357. TIDAK di-inject otomatis. Parameter diurai plugin berdasar posisi; salah terjemah = plugin rusak.",
    "plugin_param": "Parameter plugin. AMAN bila ini teks yang tampil ke pemain. JANGAN isi jika nilainya nama file, path, atau JSON.",
    "js_literal": "Literal string di file .js. PERIKSA KONTEKS dulu: drawText/setText = aman; nama key/save/dataName = jangan.",
    "script_rb": "Skrip Ruby custom (Scripts.rvdata2). TIDAK di-inject otomatis. Referensi untuk edit manual.",
}
SARAN_TINJAU = {"komentar": "aman", "script_aman": "aman", "script_manual": "hati-hati", "plugin_cmd": "jangan",
                "plugin_param": "hati-hati", "js_literal": "hati-hati", "script_rb": "hati-hati"}
KIND_TINJAU_AI = ("komentar", "script_aman", "script_manual", "plugin_param", "js_literal")
SCRIPT_TEKS_AMAN_JS = re.compile(r'\$gameMessage\.(?:add|setChoices|setSpeakerName)\s*\(\s*(["\'])((?:(?!\1).|\\.)*)\1', re.S)
SCRIPT_TEKS_AMAN_RB = re.compile(r'\$game_message\.(?:texts|choices)\.push\s*\(\s*(["\'])((?:(?!\1).|\\.)*)\1', re.S)


def _string_ber_jp(teks):
    return bool(JP.search(teks))


def _entri_tinjau(nama, path, original, kind, alasan=None):
    return {"file": nama, "path": path, "original": original, "translation": "", "boleh": None, "kind": kind,
            "alasan": alasan or kind, "saran": SARAN_TINJAU.get(kind, "hati-hati"),
            "catatan": CATATAN_TINJAU.get(kind, "Periksa manual."), "boleh_inject": kind not in ("plugin_cmd", "script_rb")}


def _boleh(e):
    v = e.get("boleh")
    if v is True:
        return True
    if v is False or v is None:
        return False
    if isinstance(v, str):
        return v.strip().lower() in ("true", "1", "ya", "y", "boleh", "ok", "✓")
    if isinstance(v, (int, float)):
        return bool(v)
    return False


def kurung_seimbang(teks):
    """Kurung ()[]{} dan kutip '"` seimbang (kutip yang di-escape diabaikan)."""
    pasangan = {")": "(", "]": "[", "}": "{"}
    stack, kutip, i, n = [], None, 0, len(teks)
    while i < n:
        c = teks[i]
        if kutip:
            if c == "\\":
                i += 2
                continue
            if c == kutip:
                kutip = None
        elif c in "\"'`":
            kutip = c
        elif c in "([{":
            stack.append(c)
        elif c in ")]}":
            if not stack or stack.pop() != pasangan[c]:
                return False
        i += 1
    return not stack and kutip is None


def ganti_literal_js(kode, asli, baru, regex=None):
    """Ganti isi literal whitelist ($gameMessage.add("...")) yang nilainya == asli. Tanda kutip di baru di-escape."""
    rx = regex or SCRIPT_TEKS_AMAN_JS
    keluar, pos = [], 0
    for m in rx.finditer(kode):
        if js_buka(m.group(2)) != asli:
            continue
        keluar.append(kode[pos:m.start(2)])
        keluar.append(js_tutup(baru, m.group(1)))
        pos = m.end(2)
    keluar.append(kode[pos:])
    return "".join(keluar)


# ---------- baca / tulis tinjau.json ----------
def muat_tinjau(pr):
    if not os.path.exists(pr.file_tinjau):
        return None
    try:
        d = baca_json(pr.file_tinjau)
        d.setdefault("entries", [])
        return d
    except Exception as ex:
        print(f"[Peringatan] perlu_tinjau/skrip_dan_komentar.json rusak ({ex}).")
        return None


def tulis_tinjau(pr, tinjau_baru):
    """Dipanggil setelah Ekstrak. Pertahankan boleh & terjemahan lama (kunci: file+path+original), lalu simpan."""
    if tinjau_baru is None:                       # ekstrak_tinjau mati: tinjau.json lama tidak disentuh
        return 0
    lama_boleh, lama_tr, arti = {}, {}, {}
    kenal = penanda_kenal(pr) if any(e.get("penanda") for e in tinjau_baru) else None
    if os.path.exists(pr.file_tinjau):
        shutil.copy2(pr.file_tinjau, pr.file_tinjau + ".bak")
        try:
            lama = baca_json(pr.file_tinjau + ".bak")["entries"]
            if kenal:                                 # berkas lama: penanda plugin masih di dalam teks komentar
                arti = penanda_arti(lama, kenal)
                lama = [komentar_rapi(e, kenal, arti) for e in lama]
            for e in lama:
                k = (e["file"], e["path"], e["original"])
                if e.get("boleh") is not None:
                    lama_boleh[k] = e["boleh"]
                if (e.get("translation") or "").strip():
                    lama_tr[k] = e["translation"]
        except Exception:
            catat_galat_diam()
    for e in tinjau_baru:
        k = (e["file"], e["path"], e["original"])
        if k in lama_boleh:
            e["boleh"] = lama_boleh[k]
        if k in lama_tr:
            e["translation"] = lama_tr[k]
    if not tinjau_baru:
        if os.path.exists(pr.file_tinjau):
            os.remove(pr.file_tinjau)
        return 0
    simpan_json(pr.file_tinjau, {"engine": pr.engine, "varian": pr.varian, "entries": tinjau_baru})
    per = Counter(e["kind"] for e in tinjau_baru)
    print(f"{len(tinjau_baru)} entri perlu ditinjau -> {pr.file_tinjau}  ({', '.join(f'{k}: {v}' for k, v in per.most_common())})")
    print("  Teks ini TIDAK ikut diterjemahkan/disuntik sebelum kamu setujui (menu 12 Tinjau, atau ubah \"boleh\": true di berkas).")
    return len(tinjau_baru)


def tinjau_siap_inject(pr, pola, lap):
    """Entri tinjau yang disetujui (boleh), sudah ada terjemahannya, dan jenisnya boleh di-inject."""
    d = muat_tinjau(pr)
    if not d or not SET.get("ekstrak_tinjau", True) or not INJEK["tinjau"]:
        return []
    out, skip = [], 0
    for e in d["entries"]:
        if not _boleh(e):
            continue
        if e.get("kind") in ("plugin_cmd", "script_rb") or e.get("boleh_inject") is False:
            lap.lewati(e, f"{e.get('kind')}: tidak pernah di-inject otomatis")
            skip += 1
            continue
        if not (e.get("translation") or "").strip():
            continue
        out.append(e)
    if out or skip:
        print(f"  Dari perlu_tinjau/skrip_dan_komentar.json: {len(out)} entri disetujui & siap disuntik" + (f", {skip} plugin_cmd/script_rb dilewati (tidak pernah di-inject)" if skip else ""))
    return out


# ---------- terjemahan AI untuk entri yang disetujui ----------
def terjemah_tinjau(pr):
    """Terjemahkan entri tinjau yang boleh=true dan belum punya terjemahan. Memakai mesin terjemah yang sama (kamus, istilah, kolam AI)."""
    d = muat_tinjau(pr)
    if not d or not SET.get("ekstrak_tinjau", True):
        return 0
    setuju = [e for e in d["entries"] if _boleh(e) and e.get("kind") in KIND_TINJAU_AI]
    antri = [e for e in setuju if not (e.get("translation") or "").strip() and e["original"].strip()]
    if not antri:
        print(f"[Tinjau] {len(setuju)} disetujui, 0 perlu diterjemahkan.")
        return 0
    print(f"[Tinjau] {len(setuju)} disetujui, {len(antri)} belum diterjemahkan.")
    import copy
    pr2 = copy.copy(pr)
    pr2._proxy = True
    pr2.file_json = os.path.join(pr.kerja, "tinjau_kerja.json")
    # penanda plugin tidak ikut dikirim ke AI, juga untuk berkas lama yang penandanya masih di dalam teks
    kenal = penanda_kenal(pr) if any(e.get("kind") == "komentar" for e in antri) else None
    kirim = [komentar_rapi(dict(e, translation=""), kenal) if kenal and e.get("kind") == "komentar" else dict(e, translation="") for e in antri]
    asal = {id(e): k["original"] for e, k in zip(antri, kirim)}
    bungkus_lama = {id(e): k["penanda"] for e, k in zip(antri, kirim) if k.get("penanda") and not e.get("penanda")}
    simpan_json(pr2.file_json, {"engine": pr.engine, "varian": pr.varian, "entries": [k for k in kirim if k["original"].strip()]})
    try:
        terjemah(pr2)
        hasil = baca_json(pr2.file_json)["entries"]
    finally:
        pass
    peta = {(e["file"], e["path"], e["original"]): e for e in hasil}
    sukses = 0
    for e in d["entries"]:
        o = asal.get(id(e), e["original"])
        r = peta.get((e["file"], e["path"], o))
        if not r:
            continue
        tl = (r.get("translation") or "").strip()
        if tl and tl != o.strip():
            awal, akhir = bungkus_lama.get(id(e)) or ("", "")
            e["translation"] = awal + r["translation"] + akhir
            e.pop("gagal", None)
            sukses += 1
        else:
            e["gagal"] = True
    simpan_json(pr.file_tinjau, d)
    try:
        os.remove(pr2.file_json)
    except OSError:
        pass
    print(f"[Tinjau] {sukses}/{len(antri)} berhasil diterjemahkan." + (" Yang gagal ditandai \"gagal\": true; jalankan lagi untuk mengulang." if sukses < len(antri) else ""))
    return sukses


# ---------- menu Tinjau ----------
def _status_boleh(e):
    return "✓" if _boleh(e) else ("✗" if e.get("boleh") is False else "?")


def tinjau_ringkasan(d):
    kelompok = {}
    for e in d["entries"]:
        kelompok.setdefault((e.get("saran", "hati-hati"), e["kind"]), []).append(e)
    baris = []
    for (saran, kind), es in sorted(kelompok.items(), key=lambda x: ({"aman": 0, "hati-hati": 1, "jangan": 2}.get(x[0][0], 3), x[0][1])):
        ya = sum(1 for e in es if _boleh(e))
        belum = sum(1 for e in es if e.get("boleh") is None)
        tanda = "  (!)" if saran == "hati-hati" else ("  (x)" if saran == "jangan" else "")
        baris.append(f"  [{saran}] {kind:<14}: {len(es)} entri ({ya} boleh=true, {belum} belum){tanda}")
    return baris


def tinjau_tampil(d, saran=None, kind=None, belum_saja=False):
    es = [e for e in d["entries"] if (saran is None or e.get("saran") == saran) and (kind is None or e["kind"] == kind)
          and (not belum_saja or e.get("boleh") is None)]
    if not es:
        print("Tidak ada entri yang cocok.")
        return
    for i in range(0, len(es), 10):
        blok = es[i:i + 10]
        print(f"--- {i + 1}-{i + len(blok)} dari {len(es)} ---")
        for e in blok:
            print(f"  [{_status_boleh(e)}] [{e.get('saran')}] {e['file']} : {e['path']}")
            print(f"       ASLI   : {e['original'][:100]!r}")
            print(f"       CATATAN: {e.get('catatan', '')[:120]}")
            if (e.get("translation") or "").strip():
                print(f"       HASIL  : {e['translation'][:100]!r}")
        if i + 10 < len(es) and tanya("Enter untuk lanjut, q = berhenti", "").lower().startswith("q"):
            return


def tinjau_bulk(d, nilai, saran=None, kind=None):
    n = 0
    for e in d["entries"]:
        if saran is not None and e.get("saran") != saran:
            continue
        if kind is not None and e["kind"] != kind:
            continue
        if e.get("kind") in ("plugin_cmd", "script_rb") and nilai is True:
            continue                                  # tidak pernah disuntik; jangan ditandai setuju
        if e.get("boleh") != nilai:
            e["boleh"] = nilai
            n += 1
    return n


def aksi_tinjau(pr):
    d = muat_tinjau(pr)
    if not d or not d["entries"]:
        print("Belum ada perlu_tinjau/skrip_dan_komentar.json (tidak ada teks berisiko, atau belum Ekstrak). Jalankan menu 1 (Ekstrak) dulu.")
        return
    while True:
        print(f"\n=== Tinjau: {len(d['entries'])} entri ===\n\nStatus persetujuan:")
        print("\n".join(tinjau_ringkasan(d)))
        UI.menu("Tinjau", [(None, [
            ("1", "Tampilkan per status (aman / hati-hati / jangan)"),
            ("2", "Setujui SEMUA yang saran \"aman\" (cepat)"),
            ("3", "Setujui SEMUA yang saran \"hati-hati\" (dengan konfirmasi)"),
            ("4", "Setujui per jenis (kind)"),
            ("5", "Reset semua persetujuan (boleh: belum diputuskan)"),
            ("6", "Minta AI sarankan terjemahan (draf; kamu tetap menyetujui)"),
            ("0", "Kembali")])], status=[f"Berkas: {pr.file_tinjau}", "Bisa juga di editor.html: centang Setujui"])
        p = tanya("Pilih", "0")
        if p == "0":
            return
        if p == "1":
            s = tanya("Saran: aman / hati-hati / jangan (kosong = semua)", "").strip().lower()
            tinjau_tampil(d, saran=s or None)
        elif p == "2":
            print(f"{tinjau_bulk(d, True, saran='aman')} entri disetujui.")
        elif p == "3":
            if tanya("Entri \"hati-hati\" bisa berisi logika/nama variabel. Yakin setujui semua? (y/n)", "n").lower().startswith("y"):
                print(f"{tinjau_bulk(d, True, saran='hati-hati')} entri disetujui.")
        elif p == "4":
            kinds = sorted({e["kind"] for e in d["entries"] if e["kind"] not in ("plugin_cmd", "script_rb")})
            k = tanya("Jenis: " + " / ".join(kinds), "").strip()
            if k in kinds:
                print(f"{tinjau_bulk(d, True, kind=k)} entri disetujui.")
        elif p == "5":
            print(f"{tinjau_bulk(d, None)} entri direset.")
        elif p == "6":
            simpan_json(pr.file_tinjau, d)
            siapkan_kolam()
            terjemah_tinjau_draf(pr, d)
            d = muat_tinjau(pr)
        simpan_json(pr.file_tinjau, d)


def terjemah_tinjau_draf(pr, d):
    """Isi kolom translation (draf) untuk entri yang BELUM diputuskan, kecuali plugin_cmd/script_rb. Tidak menyetujui apa pun."""
    sementara = [e for e in d["entries"] if e.get("boleh") is None and e["kind"] in KIND_TINJAU_AI and not (e.get("translation") or "").strip()]
    if not sementara:
        print("Tidak ada entri yang perlu didraf.")
        return
    print(f"Membuat draf untuk {len(sementara)} entri belum diputuskan (hanya terjemahan; persetujuan tetap di kamu).")
    for e in sementara:
        e["_draf"] = True
        e["boleh"] = True                                # sementara, agar ikut diterjemahkan
    simpan_json(pr.file_tinjau, d)
    try:
        terjemah_tinjau(pr)
    finally:
        d2 = muat_tinjau(pr)
        for e in d2["entries"]:
            if e.pop("_draf", None):
                e["boleh"] = None
        simpan_json(pr.file_tinjau, d2)
    print("Draf terisi di kolom translation. Setujui yang kamu anggap benar (boleh: true).")


def rgss_tinjau_scripts(pr, maks=300):
    """Scripts.rvdata2/.rvdata/.rxdata: literal string ber-Jepang di skrip custom -> script_rb (referensi, TIDAK pernah di-inject)."""
    out = []
    data = ci(pr.root, "data")
    if not data:
        return out
    sc = next((os.path.join(data, n) for n in os.listdir(data) if n.lower() in ("scripts.rvdata2", "scripts.rvdata", "scripts.rxdata")), None)
    if not sc:
        return out
    import zlib
    try:
        raw = _baca(pr.cadangkan(sc), "rb")
    except Exception:
        return out
    idx = -1
    for m in re.finditer(rb"\x78[\x01\x5e\x9c\xda]", raw):
        try:
            kode = zlib.decompressobj().decompress(raw[m.start():]).decode("utf-8", "ignore")
        except Exception:
            continue
        idx += 1
        if not JP.search(kode):
            continue
        k = -1
        for lm in re.finditer(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'', kode):
            isi = lm.group(1) if lm.group(1) is not None else lm.group(2)
            if not JP.search(isi):
                continue
            k += 1
            out.append(_entri_tinjau(os.path.basename(sc), f"scripts/{idx}/S{k}", isi, "script_rb", alasan=f"{os.path.basename(sc)}:{idx}"))
            if len(out) >= maks:
                return out
    return out


