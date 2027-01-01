# Bagian dari penerjemah.py (editor_lanjut). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# ALAT EDITOR LANJUT: tanda baris, cari & ganti semua, statistik, saran kamus, bantu terjemah per baris
# ==========================================================
# tanda per baris (kolom "tanda" di file bagian). "" = tanda sengaja dilepas (menang atas tanda otomatis saat Ekstrak ulang)
TANDA_BARIS = {"kunci": "Jangan diterjemahkan", "ulang": "Terjemahkan ulang", "cek": "Cek nanti", "ok": "Sudah oke"}
RE_SITUS = re.compile(r"(?:https?://)?(?:www\.)?[A-Za-z0-9][A-Za-z0-9-]{1,40}(?:\.[A-Za-z0-9-]{2,40})*"
                      r"\.(?:com|net|org|io|xyz|info|jp|me|gg|co|id|to|cc|site|online|games?)\b(?:/[^\s\]\)]*)?", re.I)
RE_JALUR_JUDUL = re.compile(r"(?:^|/)@?(?:gameTitle|game_title)$")


def tandai_otomatis(entries):
    """Tanda 'kunci' otomatis: judul game dan teks yang isinya hanya alamat situs (mis. '[ryuugames.com]').
    Tanda dari editor (termasuk '' = dilepas) dipulihkan setelah ini, jadi pilihan pengguna selalu menang."""
    n = 0
    for e in entries:
        if e.get("tanda"):
            continue
        o = (e.get("original") or "").strip()
        if not o:
            continue
        sisa = RE_SITUS.sub("", o).strip(" \t[]()<>【】「」|-_:：")
        if RE_JALUR_JUDUL.search(e.get("path", "")) or (RE_SITUS.search(o) and not HURUF.search(sisa)):
            e["tanda"] = "kunci"
            n += 1
    return n


def _es_bagian(d):
    return [e for g in d["grup"] for e in g.get("entries") or []] if isinstance(d.get("grup"), list) else list(d.get("entries") or [])


def _tulis_bagian_teks(f, d):
    es = _es_bagian(d)
    if isinstance(d.get("grup"), list):
        d["jumlah"], d["selesai"] = len(es), sum(1 for x in es if (x.get("translation") or "").strip())
    tmp = f + ".sementara"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(d, ensure_ascii=False, indent=1))
    os.replace(tmp, f)


def _bagian_semua(pr):
    """-> [(rel, path)] file bagian di teks/ (tanpa indeks)."""
    out = []
    if not os.path.isdir(pr.dir_teks):
        return out
    for r, ds, fs in os.walk(pr.dir_teks):
        ds.sort()
        for f in sorted(fs):
            full = os.path.join(r, f)
            rel = os.path.relpath(full, pr.dir_teks).replace(os.sep, "/")
            if f.endswith(".json") and rel != "00_indeks.json":
                out.append((rel, full))
    return out


def selesai_baris(e):
    """Baris dianggap selesai: ada terjemahan berbeda dari asli, atau memang sengaja sama (Setara / kunci / dilewati /
    bahasa lain / tanpa huruf sama sekali, mis. '……！' yang memang disalin apa adanya)."""
    t = (e.get("translation") or "").strip()
    if not t:
        return False
    o = (e.get("original") or "").strip()
    return t != o or e.get("kamus") == "setara" or e.get("tanda") == "kunci" \
        or bool(e.get("dilewati")) or bool(e.get("lain")) or not HURUF.search(o)


_CACHE_STAT = {}


def statistik_teks(pr):
    """Progres per file bagian: jumlah, selesai, kosong, sama dengan asli, kode beda, per tanda, dilihat di Uji main.
    -> {"file": [...], "total": {...}}. Hitungan per file disimpan sementara (dihitung ulang bila file berubah)."""
    pola = pola_engine(pr)
    cak = baca_cakupan(pr)
    kunci = ("jumlah", "selesai", "kosong", "sama", "kode", "dinilai", "t_kunci", "t_ulang", "t_cek", "t_ok", "dilihat")
    hasil, tot = [], Counter()
    for rel, full in _bagian_semua(pr):
        try:
            st = os.stat(full)
        except OSError:
            continue
        tanda_f = (st.st_mtime_ns, st.st_size, pola.pattern)
        simpan = _CACHE_STAT.get(full)
        if simpan and simpan[0] == tanda_f:
            c, judul, ids = Counter(simpan[1]), simpan[2], simpan[3]
        else:
            try:
                d = baca_json(full)
            except Exception:
                continue
            c, ids = Counter(), set()
            for e in _es_bagian(d):
                o, t = e.get("original") or "", e.get("translation") or ""
                ids.add(e.get("id") or f"{e.get('file')}|{e.get('path')}")
                c["jumlah"] += 1
                if selesai_baris(e):
                    c["selesai"] += 1
                if not t.strip():
                    c["kosong"] += 1
                elif t.strip() == o.strip() and not selesai_baris(e):
                    c["sama"] += 1
                elif t != o and o.strip() and not tag_sama(o, t, pola):
                    c["kode"] += 1
                if e.get("tanda") in TANDA_BARIS:
                    c["t_" + e["tanda"]] += 1
                if e.get("kamus"):
                    c["dinilai"] += 1
            judul = d.get("bagian") or ""
            if len(_CACHE_STAT) > 4000:
                _CACHE_STAT.clear()
            _CACHE_STAT[full] = (tanda_f, dict(c), judul, ids)
        c["dilihat"] = len(ids & cak[rel]) if rel in cak else 0
        tot.update(c)
        hasil.append({"rel": rel, "judul": judul, **{k: c.get(k, 0) for k in kunci}})
    t = {k: tot.get(k, 0) for k in kunci}
    t["persen"] = round(100 * t["selesai"] / t["jumlah"]) if t["jumlah"] else 0
    return {"file": hasil, "total": t}


def _pola_cari(q, opsi):
    opsi = opsi or {}
    flag = 0 if opsi.get("besar_kecil") else re.I
    if opsi.get("regex"):
        try:
            return re.compile(q, flag)
        except re.error as ex:
            raise ValueError(f"Pola tidak valid: {ex}")
    pola = re.escape(q)
    if opsi.get("kata_utuh"):
        pola = r"(?<![\w])" + pola + r"(?![\w])"
    return re.compile(pola, flag)


def cari_semua(pr, q, opsi=None, maks=400):
    """Cari di SEMUA file bagian game ini. opsi: {kolom: asli|tl|keduanya|pembicara, regex, besar_kecil, kata_utuh,
    tanda, rel}. -> {"hasil": [...], "total": n, "file": n}"""
    opsi = opsi or {}
    q = str(q or "")
    if not q.strip() and not opsi.get("tanda"):
        return {"hasil": [], "total": 0, "file": 0}
    rx = _pola_cari(q, opsi) if q.strip() else None
    kolom = opsi.get("kolom") or "keduanya"
    hasil, total, file_kena = [], 0, set()
    for rel, full in _bagian_semua(pr):
        if opsi.get("rel") and rel != opsi["rel"]:
            continue
        try:
            d = baca_json(full)
        except Exception:
            continue
        for g in (d.get("grup") if isinstance(d.get("grup"), list) else [{"judul": "", "entries": d.get("entries") or []}]):
            for e in g.get("entries") or []:
                if opsi.get("tanda") and e.get("tanda") != opsi["tanda"]:
                    continue
                o, t, p = e.get("original") or "", e.get("translation") or "", e.get("pembicara") or ""
                if rx is not None:
                    sasaran = {"asli": [o], "tl": [t], "pembicara": [p]}.get(kolom, [o, t, p])
                    if not any(rx.search(s) for s in sasaran):
                        continue
                total += 1
                file_kena.add(rel)
                if len(hasil) < maks:
                    hasil.append({"rel": rel, "id": e.get("id") or f"{e.get('file')}|{e.get('path')}", "no": e.get("no"),
                                  "grup": g.get("judul") or "", "original": o, "translation": t, "pembicara": p,
                                  "tanda": e.get("tanda") or "", "konteks": konteks_baris(e)})
    return {"hasil": hasil, "total": total, "file": len(file_kena)}


def ganti_semua(pr, q, ganti, opsi=None, terapkan=False, ids=None):
    """Ganti teks di kolom TERJEMAHAN seluruh game. terapkan=False -> pratinjau saja.
    ids: daftar 'rel::id' yang boleh diubah (None = semua yang cocok). Baris yang kodenya jadi rusak tidak diubah.
    -> {"daftar": [{rel,id,lama,baru,kode_ok}], "diubah": n, "dilewati_kode": n}"""
    opsi = dict(opsi or {})
    rx = _pola_cari(str(q or ""), opsi)
    if not str(q or "").strip():
        raise ValueError("Isi kata yang dicari dulu.")
    ganti = str(ganti or "")
    pola = pola_engine(pr)
    izin = set(ids) if ids is not None else None
    daftar, diubah, rusak = [], 0, 0
    for rel, full in _bagian_semua(pr):
        try:
            d = baca_json(full)
        except Exception:
            continue
        ubah_file = False
        for e in _es_bagian(d):
            t = e.get("translation") or ""
            if not t or not rx.search(t) or e.get("tanda") == "kunci":
                continue
            try:
                baru = rx.sub(ganti if opsi.get("regex") else ganti.replace("\\", "\\\\"), t)
            except re.error as ex:
                raise ValueError(f"Isi pengganti tidak valid: {ex}")
            if baru == t:
                continue
            eid = e.get("id") or f"{e.get('file')}|{e.get('path')}"
            kode_ok = tag_sama(e["original"], baru, pola) or not tag_sama(e["original"], t, pola)
            if len(daftar) < 400:
                daftar.append({"rel": rel, "id": eid, "original": e.get("original") or "", "lama": t, "baru": baru, "kode_ok": kode_ok})
            if not terapkan or (izin is not None and f"{rel}::{eid}" not in izin):
                continue
            if not kode_ok:
                rusak += 1
                continue
            sumber_lama = e.get("sumber") or ""
            if t != e["original"] and not e.get("tl_ai"):
                e["tl_ai"] = t
            e["translation"] = baru
            catat_riwayat(e, t, sumber_lama)
            for k in ("disesuaikan", "ui_kembali", "pilih_ai"):
                e.pop(k, None)
            e["sumber"] = "manual"
            if e.get("kamus") == "setara":
                e.pop("kamus", None)
            diubah += 1
            ubah_file = True
        if ubah_file:
            _tulis_bagian_teks(full, d)
    if terapkan:
        pr._cache_teks = {}
    return {"daftar": daftar, "diubah": diubah, "dilewati_kode": rusak}


def ubah_tanda(pr, item, tanda):
    """Pasang/lepas tanda pada banyak baris sekaligus. item: ['rel::id', ...]; tanda: kunci|ulang|cek|ok|'' -> jumlah."""
    if tanda not in TANDA_BARIS and tanda != "":
        raise ValueError("Tanda tidak dikenal.")
    per = {}
    for x in item or []:
        rel, _, eid = str(x).partition("::")
        per.setdefault(rel, set()).add(eid)
    n = 0
    peta = dict(_bagian_semua(pr))
    for rel, ids in per.items():
        full = peta.get(rel)
        if not full:
            continue
        d = baca_json(full)
        for e in _es_bagian(d):
            if (e.get("id") or f"{e.get('file')}|{e.get('path')}") in ids:
                pasang_tanda(e, tanda)
                n += 1
        _tulis_bagian_teks(full, d)
    pr._cache_teks = {}
    return n


def pasang_tanda(e, tanda):
    """kunci: terjemahan disimpan di 'tl_kunci' lalu diganti teks asli; dilepas: terjemahan itu dikembalikan."""
    lama = e.get("tanda")
    e["tanda"] = tanda
    if tanda == "kunci":
        t = e.get("translation") or ""
        if t and t != e.get("original"):
            e["tl_kunci"] = t
        e["translation"] = e.get("original") or ""
    elif lama == "kunci":
        if e.get("tl_kunci") and e.get("translation") == e.get("original"):
            e["translation"] = e["tl_kunci"]
        elif e.get("translation") == e.get("original") and e.get("kamus") != "setara":
            e["translation"] = ""                  # belum pernah diterjemahkan: biar AI yang mengisi
        e.pop("tl_kunci", None)


def ulang_bertanda(pr):
    """Terjemahkan ulang semua baris bertanda 'ulang' (kuning). Tanda dilepas bila berhasil."""
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ambil teks dulu.")
        return 0
    ids = {i for i, e in enumerate(data["entries"]) if e.get("tanda") == "ulang" and e["original"].strip()}
    if not ids:
        print("Tidak ada baris bertanda 'Terjemahkan ulang'. Tandai dulu di editor (tombol tanda, warna kuning).")
        return 0
    print(f"{len(ids)} baris bertanda kuning diterjemahkan ulang. Kalau gagal, terjemahan lama tetap dipakai.")
    terjemah(pr, paksa=set(ids), alasan={i: ["ditandai"] for i in ids})
    pr._cache_teks = {}
    data = muat_entries(pr)
    n = 0
    for i, e in enumerate(data["entries"]):
        if i in ids and e.get("tanda") == "ulang" and (e.get("translation") or "").strip():
            e["tanda"] = ""
            n += 1
    simpan_teks(pr, data)
    print(f"Selesai: {n} baris diperbarui, tandanya dilepas.")
    return n


def _indeks_id(data, ids):
    want = {str(x) for x in ids or ()}
    return {i for i, e in enumerate(data["entries"]) if str(e.get("id", "")) in want and e["original"].strip()}


def file_hasil_ulang(pr):
    return os.path.join(pr.kerja, "hasil_ulang_mutu.json")


def terjemah_ulang_dicatat(pr, idx, alasan):
    """Terjemahkan ulang baris `idx` (indeks entri) dari Cek mutu, lalu catat hasil tiap baris (sebelum, sesudah,
    masih bermasalah atau tidak) ke hasil_ulang_mutu.json untuk ditampilkan dulu di Cek mutu. Dulu baris yang ternyata
    tidak berubah (AI gagal / menyalin) ikut hilang dari daftar tanpa keterangan. -> ringkasan dict."""
    data = muat_entries(pr)
    es = data["entries"]
    kunci = lambda e: str(e.get("id") or f"{e.get('file')}|{e.get('path')}")
    awal = {kunci(es[i]): es[i].get("translation") or "" for i in idx if i < len(es)}
    terjemah(pr, paksa=set(idx), alasan=alasan)
    data = muat_entries(pr)
    es = data["entries"]
    pola, ist = pola_engine(pr), baca_istilah(pr)
    tandai_lain(es, pola)
    sjis = pr.engine in MESIN_SJIS
    asal = getattr(pr, "_asal", {}) or {}
    item, n = [], Counter()
    for e in es:
        k = kunci(e)
        if k not in awal:
            continue
        lama, baru = awal[k], e.get("translation") or ""
        masalah = sorted(kode_mutu_teks(e, baru, ist, pola, sjis))
        status = "sama" if baru.strip() == lama.strip() else ("masih" if masalah else "lolos")
        n[status] += 1
        rel = asal.get(e.get("id")) or bagian_untuk(e, data.get("engine") or pr.engine, data.get("nama_peta") or {})[0]
        item.append({"id": e.get("id", ""), "rel": rel, "asli": e["original"][:2000], "sebelum": lama[:2000],
                     "sesudah": baru[:2000], "status": status, "pembicara": e.get("pembicara") or "",
                     "masalah": [label_mutu(x, ist) if x not in ("kode", "ui") else
                                 ("kode game berbeda" if x == "kode" else "terlalu lebar untuk kotaknya") for x in masalah]})
    urut = {"sama": 0, "masih": 1, "lolos": 2}
    item.sort(key=lambda x: urut[x["status"]])
    hasil = {"waktu": time.strftime("%Y-%m-%d %H:%M"), "jumlah": len(item), "lolos": n["lolos"], "masih": n["masih"],
             "sama": n["sama"], "dilihat": False, "item": item[:300]}
    simpan_json(file_hasil_ulang(pr), hasil)
    print(f"Hasil terjemahan ulang: {n['lolos']} berubah & lolos cek mutu, {n['masih']} berubah tapi masih perlu dicek, "
          f"{n['sama']} tidak berubah. Rinciannya tampil di Cek mutu (bisa dikembalikan per kalimat).")
    return hasil


def baca_hasil_ulang(pr, tandai_dilihat=False):
    f = file_hasil_ulang(pr)
    if not os.path.exists(f):
        return None
    try:
        h = baca_json(f)
    except (OSError, ValueError):
        return None
    if tandai_dilihat and not h.get("dilihat"):
        h["dilihat"] = True
        simpan_json(f, h)
    return h


def hasil_ulang_kembalikan(pr, eid):
    """Cek mutu: satu kalimat dari hasil terjemahan ulang dikembalikan ke terjemahan sebelumnya. -> {"berubah", "kode_ok"}"""
    h = baca_hasil_ulang(pr)
    x = next((y for y in (h or {}).get("item", []) if str(y.get("id")) == str(eid)), None)
    if x is None:
        raise ValueError("Kalimat ini tidak ada di hasil terjemahan ulang terakhir. Buka ulang daftar.")
    r = ubah_terjemahan(pr, x["rel"], x["id"], x["sebelum"])
    if x["status"] in ("lolos", "masih"):
        h[x["status"]] = max(0, h.get(x["status"], 0) - 1)
    x["status"], x["sesudah"], x["masalah"] = "dikembalikan", x["sebelum"], []
    simpan_json(file_hasil_ulang(pr), h)
    return r


def hasil_ulang_dibetulkan(pr, eid, tl, masalah=()):
    """Kalimat di kartu 'Hasil terjemahan ulang' yang dibetulkan sendiri: kartunya ikut diperbarui."""
    h = baca_hasil_ulang(pr)
    x = next((y for y in (h or {}).get("item", []) if str(y.get("id")) == str(eid)), None)
    if x is None:
        return
    kini = "masih" if masalah else "lolos"
    if x["status"] != kini:
        if x["status"] in ("lolos", "masih", "sama"):
            h[x["status"]] = max(0, h.get(x["status"], 0) - 1)
        h[kini] = h.get(kini, 0) + 1
    x["status"], x["sesudah"], x["masalah"] = kini, tl, list(masalah)
    simpan_json(file_hasil_ulang(pr), h)


def tandai_benar(pr, ids):
    """Cek mutu: baris terpilih memang sudah benar -> tanda 'Sudah oke'. -> jumlah"""
    data = muat_entries(pr)
    if not data:
        raise ValueError("Teks belum diambil. Jalankan Ambil teks dulu.")
    n = 0
    for i in _indeks_id(data, ids):
        e = data["entries"][i]
        if (e.get("translation") or "").strip() and e.get("tanda") not in ("kunci", "ok"):
            e["tanda"] = "ok"
            n += 1
    if n:
        simpan_teks(pr, data)
    return n


def ulang_pilihan(pr, ids):
    """Terjemahkan ulang baris yang dipilih di daftar Cek mutu (pilih banyak / pilih semua). -> jumlah baris."""
    data = muat_entries(pr)
    if not data:
        print("Hasil ekstrak (folder teks/) belum ada. Jalankan Ambil teks dulu.")
        return 0
    idx = _indeks_id(data, ids)
    if not idx:
        print("Tidak ada baris terpilih yang ditemukan (ambil teks ulang?).")
        return 0
    print(f"{len(idx)} baris terpilih diterjemahkan ulang. Kalau gagal, terjemahan lama tetap dipakai.")
    terjemah_ulang_dicatat(pr, idx, {i: ["dipilih"] for i in idx})
    return len(idx)


def biarkan_asli_pilihan(pr, ids, ke_kamus=True):
    """Baris terpilih dibiarkan seperti aslinya: tanda 'jangan diterjemahkan' (kunci) + teksnya masuk kamus jangan
    diterjemahkan game ini (tidak diambil lagi saat Ambil teks berikutnya). -> {"baris", "kamus"}."""
    data = muat_entries(pr)
    if not data:
        raise ValueError("Teks belum diambil. Jalankan Ambil teks dulu.")
    idx = _indeks_id(data, ids)
    teks = []
    for i in idx:
        e = data["entries"][i]
        e["translation"] = e["original"]
        e["tanda"] = "kunci"
        teks.append(e["original"].strip())
    if idx:
        simpan_teks(pr, data)
    n_k = 0
    if ke_kamus and teks:
        baris = [(t, "dipilih di Cek mutu") for t in dict.fromkeys(teks) if t and "\n" not in t
                 and not (len(t) > 2 and t.startswith("/") and t.endswith("/")) and not t.lower().startswith("field:")]
        n_k = tambah_jangan_terjemah(file_jangan_terjemah(pr), baris)
    return {"baris": len(idx), "kamus": n_k}


# ---- konteks rinci (alamat teks di game) ----
_JENIS_PERINTAH = {"dialogue": "Tampilkan Teks", "scroll": "Teks Gulir", "choices": "Pilihan", "speaker": "Kotak nama",
                   "name": "Ubah Nama", "nickname": "Ubah Julukan", "profile": "Ubah Profil", "comment": "Komentar",
                   "script": "Script", "script_aman": "Script", "plugin_cmd": "Perintah Plugin"}
_KOLOM_DB = {"name": "nama", "nickname": "julukan", "description": "deskripsi", "profile": "profil", "note": "notetag",
             "message1": "pesan 1", "message2": "pesan 2", "message3": "pesan 3", "message4": "pesan 4",
             "displayName": "nama peta", "display_name": "nama peta", "gameTitle": "judul game", "game_title": "judul game"}


def konteks_baris(e):
    """Alamat teks yang mudah dibaca, mis. 'Map003.json › Event 5 › hal. 2 › baris 13 · Tampilkan Teks'."""
    f = str(e.get("file") or "").split("::")[0].replace("\\", "/").split("/")[-1]
    path = str(e.get("path") or "")
    if NOTE_SEP in path:
        dasar, tag, _ = path.split(NOTE_SEP)
        q = [x for x in dasar.split("/")[:-1] if x]
        letak = f"Event {q[1]}" if q[:1] == ["events"] and len(q) > 1 else (f"#{q[0]}" if q else "")
        return " › ".join(x for x in (f, letak, f"notetag <{tag}>") if x)
    p = [x.lstrip("@") for x in path.strip("/").split("/") if x != ""]
    bag, ket, i = ([f] if f else []), "", 0
    if "list" in p:
        fl = f.lower()
        if p and p[0].isdigit() and "common" in fl:
            bag.append(f"Event umum #{p[0]}")
        elif p and p[0].isdigit() and "troop" in fl:
            bag.append(f"Troop #{p[0]}")
        while i < len(p):
            x = p[i]
            nx = p[i + 1] if i + 1 < len(p) else ""
            if x == "events" and nx.isdigit():
                bag.append(f"Event {nx}")
                i += 2
                continue
            if x == "pages" and nx.isdigit():
                bag.append(f"hal. {int(nx) + 1}")
                i += 2
                continue
            if x == "list" and nx.isdigit():
                bag.append(f"baris {int(nx) + 1}")
                i += 2
                continue
            if x in _JENIS_PERINTAH:
                ket = _JENIS_PERINTAH[x]
            i += 1
    elif len(p) >= 2 and p[0].isdigit():
        bag.append(f"#{p[0]} {_KOLOM_DB.get(p[1], p[1])}")
    elif p:
        isi = "/".join(p)
        bag.append(_KOLOM_DB.get(p[-1], isi) if len(isi) <= 60 else isi[:57] + "…")
    return " › ".join(bag) + (f" · {ket}" if ket else "")


# ---- saran dari kamus (lokal + global) untuk editor ----
_KAMUS_EDITOR = {}


def saran_kamus(pr, teks, maks=4):
    """Kalimat sama / mirip yang pernah diterjemahkan (game ini & game lain). -> [{t, asli, asal, skor, status}]"""
    teks = str(teks or "")
    if not teks.strip() or bukan_teks(teks):
        return []
    pola = pola_engine(pr)
    sidik = tuple(sorted((rel, os.path.getmtime(full)) for rel, full in _bagian_semua(pr)))
    k = _KAMUS_EDITOR.get(pr.kerja)
    if not k or k[0] != sidik:
        _KAMUS_EDITOR.clear()
        k = _KAMUS_EDITOR[pr.kerja] = (sidik, Kamus(pr, pola))
    kamus = k[1]
    e = {"original": teks, "translation": ""}
    out, lihat = [], set()
    kc = kunci_setara(teks)
    for a in kamus._arti_lokal(kc) + kamus._arti_global(kc):
        t = teks if a.get("status") == "setara" else a["t"]
        if kunci_setara(t) in lihat:
            continue
        lihat.add(kunci_setara(t))
        out.append({"t": t, "asli": a.get("asli") or teks, "asal": a.get("asal", ""), "skor": 100, "status": a.get("status", "")})
    simpan = SET.get("batas_mirip", 0.85)
    try:
        SET["batas_mirip"] = 0.6
        for r, v in kamus.mirip(e, maks=maks):
            asli, t, asal = v[1], v[2], v[3]
            if kunci_setara(t) in lihat:
                continue
            lihat.add(kunci_setara(t))
            out.append({"t": t, "asli": asli, "asal": asal, "skor": int(r * 100), "status": "mirip"})
    finally:
        SET["batas_mirip"] = simpan
    return out[:maks]


