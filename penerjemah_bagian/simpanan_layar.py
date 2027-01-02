# Bagian dari penerjemah.py (simpanan_layar). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# SIMPANAN LAYAR: hasil hitungan untuk tampilan (persen game, Cek mutu) yang bertahan antar buka aplikasi.
# Ada di _kerja/<game>/_layar/*.cache; boleh dihapus kapan saja (dihitung lagi). Yang dihitung ulang hanya file bagian
# dan kalimat yang berubah, jadi game puluhan ribu baris tidak dibaca dari awal tiap kali layarnya dibuka.
# ==========================================================
import base64
import binascii


def _file_layar(pr, nama):
    return os.path.join(pr.kerja, "_layar", nama + ".cache")


def baca_layar(pr, nama):
    try:
        with open(_file_layar(pr, nama), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def tulis_layar(pr, nama, d):
    if not os.path.isdir(pr.kerja):          # game baru saja dihapus: jangan membuat foldernya lagi
        return
    try:
        simpan_json(_file_layar(pr, nama), d, rapat=True, ringan=True)
    except (OSError, TypeError, ValueError):
        catat_galat_diam()


def _berkas_teks(pr):
    """{rel: (path, mtime_ns, ukuran)} file bagian yang dibaca muat_teks."""
    out = {}
    for rel, full in _bagian_semua(pr):
        if rel == REL_TINJAU:
            continue
        try:
            st = os.stat(full)
        except OSError:
            continue
        out[rel] = (full, st.st_mtime_ns, st.st_size)
    return out


def _ada_jurnal(pr):
    p = file_jurnal(pr)
    return bool(p and os.path.exists(p))


def _sidik_layar(*isi):
    h = hashlib.blake2b(digest_size=12)
    for x in isi:
        h.update(repr(x).encode("utf-8", "surrogatepass"))
        h.update(b"\0")
    return h.hexdigest()


def _tanda_file(p):
    try:
        st = os.stat(p)
        return st.st_mtime_ns, st.st_size
    except OSError:
        return None


def sidik_teks_game(pr):
    """Sidik keadaan teks game di disk (file bagian, indeks, jurnal, istilah): berubah bila salah satunya berubah."""
    return _sidik_layar(sorted((r, m, u) for r, (_p, m, u) in _berkas_teks(pr).items()), _tanda_file(pr.file_indeks),
                  _tanda_file(file_jurnal(pr) or ""), _tanda_file(file_istilah(pr)), _tanda_file(file_nama_kunci(pr)))


# ---------- persen game ----------
def _hitung_isi(es, pola):
    """-> (baris berisi teks, sudah diterjemahkan, kode game beda)"""
    total = isi = beda = 0
    for e in es:
        o = e.get("original") or ""
        if not o.strip():
            continue
        total += 1
        t = e.get("translation") or ""
        if t.strip():
            isi += 1
            if not tag_sama(o, t, pola):
                beda += 1
    return total, isi, beda


def _id_entri(e):
    return e.get("id") or f"{e.get('file')}|{e.get('path')}"


def _sidik_id(es):
    return _sidik_layar(sorted(_id_entri(e) for e in es))


def hitung_status(pr):
    """(jumlah baris, terisi, kode beda) untuk status_game. Bila hanya beberapa file bagian yang berubah sejak hitungan
    terakhir (menyimpan dari editor), hanya file itu yang dibaca. Semua teks dimuat lagi bila susunan filenya berubah,
    isi barisnya berpindah file, atau ada jurnal proses yang terhenti."""
    pola = pola_engine(pr)
    tanda = _sidik_layar(sidik_kode(), pola.pattern, getattr(pr, "engine", ""))
    kini = _berkas_teks(pr)
    lama = baca_layar(pr, "persen")
    per = lama.get("per") if lama.get("tanda") == tanda and not _ada_jurnal(pr) else None
    if per and set(per) == set(kini):
        cocok = True
        for rel, (full, m, u) in kini.items():
            v = per[rel]
            if v[0] == m and v[1] == u:
                continue
            try:
                es = _es_bagian(baca_json(full))
            except (OSError, ValueError, AttributeError, TypeError):
                cocok = False
                break
            if _sidik_id(es) != v[5]:            # baris bertambah/pindah, atau salinannya ada di file lain
                cocok = False
                break
            per[rel] = [m, u, *_hitung_isi(es, pola), v[5]]
        if cocok:
            tulis_layar(pr, "persen", {"tanda": tanda, "per": per})
            return tuple(sum(v[i] for v in per.values()) for i in (2, 3, 4))
    es = muat_teks(pr)["entries"]
    asal = getattr(pr, "_asal", None) or {}
    if _berkas_teks(pr) == kini and not _ada_jurnal(pr):        # muat_teks bisa menyimpan ulang (perapian proyek lama)
        bagi = {rel: [] for rel in kini}
        for e in es:
            bagi.setdefault(asal.get(_id_entri(e)), []).append(e)
        if len(bagi) == len(kini):
            per = {rel: [kini[rel][1], kini[rel][2], *_hitung_isi(b, pola), _sidik_id(b)] for rel, b in bagi.items()}
            tulis_layar(pr, "persen", {"tanda": tanda, "per": per})
            return tuple(sum(v[i] for v in per.values()) for i in (2, 3, 4))
    return _hitung_isi(es, pola)


# ---------- perapian terjemahan versi lama, file demi file ----------
def rapikan_lama_latar(pr, boleh=lambda: True):
    """rapikan_terjemahan_lama untuk thread latar saat layar game dibuka: tiap file bagian dibaca, dirapikan, lalu langsung
    ditulis bila belum disentuh siapa pun di antaranya, jadi suntingan di editor pada saat yang sama tidak tertimpa.
    boleh() salah (proses lain mulai) atau ada jurnal: berhenti, dicoba lagi lain kali. -> hasil atau None."""
    f = _file_rapi(pr)
    d = baca_json(f) if os.path.exists(f) else {}
    if d.get("versi") == RAPI_VERSI:
        return d
    if not ada_teks(pr) or not os.path.exists(pr.file_indeks) or _ada_jurnal(pr):
        return None
    n_k = n_t = n_s = n_p = n_l = n_ls = 0
    pola = pola_engine(pr)
    for full, m, u in _berkas_teks(pr).values():
        if not boleh():
            return None
        try:
            isi = baca_json(full)
            es = _es_bagian(isi)
        except (OSError, ValueError, AttributeError, TypeError):
            continue
        n = rapikan_kurung_semua(es)
        s, p = buka_kurung_sudut(es, pola) if pr.engine != "TWINE" else (0, 0)
        lk = sum(rapikan_letak_semua(es, pola))
        if n or s or p or lk:
            if _tanda_file(full) != (m, u) or _ada_jurnal(pr) or not boleh():
                return None
            _tulis_bagian_teks(full, isi)
            n_k, n_s, n_p, n_l = n_k + n, n_s + s, n_p + p, n_l + lk
        n_ls += hitung_letak(es, pola)
        n_t += hitung_penolakan(es)
        time.sleep(0)                                # beri giliran tampilan
    try:
        ring = bersihkan_ringkasan_tolak(pr)
        rapikan_istilah_tokoh(pr)
    except Exception:
        ring = False
    if not boleh() or not os.path.exists(pr.file_indeks):      # gamenya dihapus selagi dirapikan
        return None
    d = {"versi": RAPI_VERSI, "kurung": n_k, "tolak": n_t, "ringkasan": bool(ring), "tutup": _tutup_rapi(d, n_t),
         "sudut": n_s, "sudut_pulih": n_p, "letak": n_l, "letak_sisa": n_ls,
         "waktu": time.strftime("%Y-%m-%d %H:%M")}
    simpan_json(f, d)
    return d


# ---------- tanda 'bahasa lain' keliru: cukup sekali per versi program & pilihan bahasa ----------
def _tanda_lain(pr):
    try:
        meta = baca_json(pr.file_indeks).get("versi_program")      # impor pekerjaan membawa indeks dari HP/versi lain
    except (OSError, ValueError, AttributeError):
        meta = None
    return _sidik_layar(sidik_kode(), SET.get("bahasa_sumber"), SET.get("saring_bahasa"), meta)


def rapikan_tanda_lain_sekali(pr):
    """rapikan_tanda_lain, tetapi teks game tidak dimuat lagi bila sudah pernah diperiksa dengan aturan yang sama."""
    if not ada_teks(pr):
        return 0
    if baca_layar(pr, "lain").get("tanda") == _tanda_lain(pr):
        return 0
    n = rapikan_tanda_lain(pr)
    tulis_layar(pr, "lain", {"tanda": _tanda_lain(pr)})            # menyimpan teks menulis ulang indeks
    return n


# ---------- Cek mutu ----------
_RE_SET_TAK_PENGARUH = re.compile(r"key|kuota|^model_|^penyedia|^apk_|^asisten_|^unity_|^kompres|^gambar_|^batch_gagal|^mesin_"
                                  r"|^jeda|^gerbang|^lanjut|^poles|^qc_|^qa_|^paralel|^pekerja|^riwayat|^video|^teks_|hemat|^openrouter"
                                  r"|_uji$|^uji_|^folder|^rgss|^godot|^db_|^bak_|^hapus_|^auto_|^batas_ruang|^satu_model|^tunggu|^maks_tunggu")


def _sidik_set():
    """Pengaturan yang bisa mengubah hasil pemeriksaan (key, kuota, model, dsb. tidak ikut supaya simpanan tetap berlaku)."""
    return _sidik_layar(sorted((k, repr(v)) for k, v in SET.items() if not _RE_SET_TAK_PENGARUH.search(k)))


def tanda_mutu(pr, pola, ist, bahasa):
    return _sidik_layar(sidik_kode(), pola.pattern, pola.flags, list(ist), sorted((k, repr(v)) for k, v in ISTILAH_INFO.items()), bahasa,
                  getattr(pr, "engine", ""), _sidik_set())


def kunci_mutu(e):
    """8 byte per kalimat: semua kolom yang dilihat cek_mutu, supaya hasil lama dipakai hanya bila kalimatnya benar-benar sama."""
    f = (e.get("file") or "").rsplit("/", 1)[-1].lower()
    isi = (e["original"], e["translation"], e.get("kind"), e.get("lain"), e.get("bukan_lain"), lain_tetangga(e), e.get("kamus"), e.get("ui_kembali"), e.get("tanda") if e.get("tanda") in ("kunci", "ok") else None,
           e.get("sumber") if e.get("sumber") in ("manual", "mesin") else None, f[-3:], e.get("maks_byte"),
           (f, e.get("path")) if f in ("skills.json", "items.json", "states.json", "system.json") else None)
    return hashlib.blake2b(repr(isi).encode("utf-8", "surrogatepass"), digest_size=8).digest()


def memo_mutu_baca(pr, tanda):
    """{kunci: (kode_beda, [peringatan])} dari disk; kalimat tanpa masalah hanya disimpan kuncinya."""
    d = baca_layar(pr, "kalimat")
    if d.get("tanda") != tanda:
        return {}
    try:
        b = base64.b64decode(d.get("baik") or "")
        out = {b[i:i + 8]: (False, []) for i in range(0, len(b), 8)}
        for k, v in (d.get("ada") or {}).items():
            out[bytes.fromhex(k)] = (bool(v[0]), list(v[1]))
        return out
    except (ValueError, TypeError, IndexError, binascii.Error):
        return {}


def memo_mutu_tulis(pr, tanda, memo):
    baik, ada = bytearray(), {}
    for k, (beda, ks) in memo.items():
        if beda or ks:
            ada[k.hex()] = [int(beda), ks]
        else:
            baik += k
    tulis_layar(pr, "kalimat", {"tanda": tanda, "baik": base64.b64encode(bytes(baik)).decode(), "ada": ada})


def _tanda_halaman(pr):
    return _sidik_layar(sidik_kode(), sidik_teks_game(pr), _sidik_set(), getattr(pr, "engine", ""), pola_engine(pr).pattern)


def mutu_kelompok_simpanan(pr, maks, tambahan):
    """mutu_kelompok + tambahan(h) lewat simpanan: teks, istilah, pengaturan, dan program tidak berubah -> hasil terakhir."""
    tanda = _tanda_halaman(pr)
    d = baca_layar(pr, "mutu")
    if d.get("tanda") == tanda and d.get("maks") == maks and isinstance(d.get("isi"), dict):
        return d["isi"]
    pr._tanda_mutu = None
    h = mutu_kelompok(pr, maks=maks)
    if not h:
        return h
    tambahan(h)
    # teks yang diubah pihak lain selagi diperiksa: hasil tetap ditampilkan tetapi tidak disimpan
    if _tanda_halaman(pr) == (pr._tanda_mutu or tanda):
        tulis_layar(pr, "mutu", {"tanda": pr._tanda_mutu or tanda, "maks": maks, "waktu": time.strftime("%d-%m %H:%M"), "isi": h})
    return h


def mutu_terakhir(pr):
    """Hasil Cek mutu terakhir apa adanya (untuk langsung ditampilkan), ditambah basi=True bila sudah ada yang berubah."""
    d = baca_layar(pr, "mutu")
    if not isinstance(d.get("isi"), dict):
        return None
    return {**d["isi"], "basi": d.get("tanda") != _tanda_halaman(pr), "waktu": d.get("waktu", "")}


# ---------- satu kalimat dibetulkan dari Cek mutu: daftar langsung ikut berubah ----------
_MUTU_KERAS = MUTU_TETAP + ("sjis", "ui", "kotak")      # terlihat salah di game: 'Simpan' saja belum menghilangkannya


def _temuan_kalimat(pr, es, e, pola, ist, ukur):
    """{kode kelompok: keterangan} untuk satu kalimat, aturan yang sama dengan mutu_kelompok."""
    o, t, out = e["original"], e["translation"], {}
    if o.strip() and t.strip() and t != o and not tag_sama(o, t, pola):
        out["kode"] = ""
    for k in ([] if baris_bukan_sumber(e, pola) else cek_mutu(e, ist, pola, getattr(pr, "engine", "") in MESIN_SJIS)):
        if k.startswith("istilah:"):
            a = k[8:]
            out["istilah"] = f"{a} → {next((x for y, x in ist if y == a), '?')}"
        else:
            out[k] = ""
    if e.get("tanda") != "ok":
        b = e.get("batas_ui")
        if b and t.strip() and t != o and panjang_terlihat(t) > b:
            out["ui"] = f"lebar {panjang_terlihat(t)}, muat {b}"
        if ukur:
            for n, muat, satuan in daftar_meluber(pr.engine, [e], ukur).values():
                out["kotak"] = f"{n} {satuan}, kotak muat ±{muat}"
    return out


def _tambal_mutu(h, maks, item, lama, baru):
    """Pindahkan satu kalimat di daftar Cek mutu dari temuan `lama` ke `baru` tanpa memeriksa game lagi."""
    kel = {g["kode"]: g for g in h["kelompok"]}
    tampil = {k for k, g in kel.items() if any(str(x["id"]) == str(item["id"]) for x in g["item"])}
    ada = tampil | {k for k in lama if k in kel}
    for k in ada - set(baru):
        g = kel[k]
        g["item"] = [x for x in g["item"] if str(x["id"]) != str(item["id"])]
        g["jumlah"] = max(len(g["item"]), g["jumlah"] - 1)
    for k, cat in baru.items():
        jd = JUDUL_MUTU.get(k) or (k, LABEL_MUTU.get(k, k))
        g = kel.setdefault(k, {"kode": k, "judul": jd[0], "ket": jd[1], "jumlah": 0, "item": []})
        x = dict(item, cat=cat)
        if k in tampil:
            g["item"] = [x if str(y["id"]) == str(item["id"]) else y for y in g["item"]]
        else:
            g["jumlah"] += k not in ada
            g["item"] = ([x] + g["item"])[:maks]
    dulu, kini = bool(ada - {"ui"}), bool(set(baru) - {"ui"})
    h["bermasalah"] = max(0, h["bermasalah"] - dulu + kini)
    urut = list(JUDUL_MUTU)
    h["kelompok"] = sorted((g for g in kel.values() if g["jumlah"] > 0),
                           key=lambda g: urut.index(g["kode"]) if g["kode"] in urut else len(urut))
    h["habis"] = any(not g["item"] for g in h["kelompok"])       # yang tampil habis tetapi masih ada sisanya: perlu daftar baru


def betulkan_kalimat(pr, rel, eid, tl, setuju=False):
    """Simpan satu kalimat dari Cek mutu. Yang kamu simpan sendiri dianggap benar (tanda 'Sudah oke') kecuali masih ada hal
    yang terlihat salah di game (kode beda, tidak muat); itu dikembalikan di "sisa". setuju=True: 'Sudah benar', tetap
    ditandai oke. Daftar Cek mutu yang tersimpan ikut ditambal, jadi kalimatnya langsung hilang tanpa memeriksa seluruh
    game. -> {"kode_ok", "berubah", "oke", "sisa": [...], "mutu": daftar baru | None (perlu diperiksa ulang)}"""
    tanda0, d = _tanda_halaman(pr), baca_layar(pr, "mutu")
    h = d.get("isi") if d.get("tanda") == tanda0 and isinstance(d.get("isi"), dict) else None
    ukur = (d.get("isi") or {}).get("ukur") if isinstance(d.get("isi"), dict) else None
    pola, ist, k = pola_engine(pr), baca_istilah(pr), {}

    def nilai(es, e):
        k["es"], k["e"] = es, e
        k["lama"], k["geser0"] = _temuan_kalimat(pr, es, e, pola, ist, ukur), baris_bergeser(es)

    def tandai(es, e):
        if e.get("tanda") == "kunci":
            return
        semula = e.pop("tanda", None)
        k["sisa"] = _temuan_kalimat(pr, es, e, pola, ist, ukur)
        if (setuju or not any(x in _MUTU_KERAS for x in k["sisa"])) and e["translation"].strip():
            e["tanda"] = "ok"
        elif semula and semula != "ok":
            e["tanda"] = semula
        k["baru"] = _temuan_kalimat(pr, es, e, pola, ist, ukur)

    r = ubah_terjemahan(pr, rel, eid, tl, sebelum=nilai, sesudah=tandai)
    e, es = k["e"], k["es"]
    baru = k.get("baru")
    if baru is None:                                             # baris terkunci: tidak ditandai
        baru = _temuan_kalimat(pr, es, e, pola, ist, ukur)
    r["oke"] = e.get("tanda") == "ok"
    r["sisa"] = [{"kode": x, "judul": (JUDUL_MUTU.get(x) or (x, ""))[0], "ket": (JUDUL_MUTU.get(x) or ("", LABEL_MUTU.get(x, "")))[1],
                  "cat": c, "tetap": x in MUTU_TETAP} for x, c in baru.items()]
    r["mutu"] = None
    if h is None:
        return r
    maks, geser1 = d.get("maks") or 80, baris_bergeser(es)
    for i in set(k["geser0"]) | set(geser1):                     # kalimat tetangga yang ikut (tidak) bergeser
        if es[i] is not e and (i in k["geser0"]) != (i in geser1):
            x, ada = es[i], {g["kode"]: "" for g in h["kelompok"] if any(str(y["id"]) == str(es[i].get("id")) for y in g["item"])}
            kini = _temuan_kalimat(pr, es, x, pola, ist, ukur)
            if i in geser1:
                kini["geser"] = geser1[i]
            _tambal_mutu(h, maks, _item_mutu(x, rel, i), dict(ada, **({"geser": ""} if i in k["geser0"] else {})), kini)
    j = es.index(e)
    if j in geser1:
        baru = dict(baru, geser=geser1[j])
    if j in k["geser0"]:
        k["lama"]["geser"] = ""
    _tambal_mutu(h, maks, _item_mutu(e, rel, j), k["lama"], baru)
    tulis_layar(pr, "mutu", {"tanda": _tanda_halaman(pr), "maks": maks, "waktu": time.strftime("%d-%m %H:%M"), "isi": h})
    r["mutu"] = h
    return r


def _item_mutu(e, rel, i):
    return {"no": i, "id": e.get("id") or f"{e.get('file')}|{e.get('path')}", "rel": rel, "asli": e["original"][:2000],
            "tl": e["translation"][:2000], "cat": "", "pembicara": e.get("pembicara") or ""}
