# Bagian dari penerjemah.py (pelajaran). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# BELAJAR DARI KOREKSIMU, LINTAS GAME
#  - Pelajaran per tokoh: suntinganmu atas hasil AI (kolom tl_ai -> translation) dibandingkan per kata. Penggantian yang
#    berulang (mis. "saya" -> "aku" untuk satu tokoh >= 2 kali) jadi catatan gaya tokoh itu, ditambah contoh ucapan yang
#    sudah kamu setujui atau sunting. Dikirim ke AI per batch hanya untuk pembicara yang muncul.
#  - Pelajaran umum: penggantian kata yang sama di beberapa tokoh/teks, dikumpulkan dari semua game
#    (_kerja/pelajaran_global.json, diperbarui saat Inject seperti kamus global).
#  - Warisan seri: profil tokoh & pelajaran dari game satu seri (nama mirip + tokoh sama) dibawa ke game baru.
#  - Mutu model: model yang menerjemahkan tiap baris dicatat (kolom "model"), lalu dihitung berapa yang kamu koreksi.
# ==========================================================
FILE_PELAJARAN_GLOBAL = os.path.join(KERJA, "pelajaran_global.json")
_RE_KATA_P = re.compile(r"[A-Za-zÀ-ɏ]+(?:['-][A-Za-zÀ-ɏ]+)*")
PEL_MIN = 2            # penggantian kata minimal muncul sekian kali (per tokoh) sebelum jadi catatan
PEL_MIN_UMUM = 3       # penggantian kata umum (lintas tokoh / lintas game)
PEL_MAKS_CATATAN = 6
PEL_MAKS_CONTOH = 2
PEL_MAKS_UMUM = 12
PELAJARAN = {"tokoh": {}, "umum": []}


def file_pelajaran(pr):
    return os.path.join(pr.kerja, "pelajaran.json")


def file_warisan(pr):
    return os.path.join(pr.kerja, "pelajaran_warisan.json")


def _kata_tl(t):
    return [w.lower() for w in _RE_KATA_P.findall(_pola_semua().sub(" ", t or ""))]


def _rata(t):
    return re.sub(r"\s+", " ", _pola_semua().sub("", t or "")).strip()


def dikoreksi(e):
    """Baris hasil AI/kamus yang kemudian kamu sunting (versi sebelumnya tersimpan di tl_ai)."""
    a, t = (e.get("tl_ai") or "").strip(), (e.get("translation") or "").strip()
    if not a or not t or e.get("dilewati") or a == (e.get("original") or "").strip():
        return False
    if not (e.get("sumber") == "manual" or e.get("kamus") in ("netral", "khusus")):
        return False
    return kunci_setara(a) != kunci_setara(t)


def disetujui(e):
    """Terjemahan yang sudah kamu periksa: dinilai Benar, atau kamu sunting sendiri."""
    t = (e.get("translation") or "").strip()
    if not t or e.get("dilewati") or t == (e.get("original") or "").strip():
        return False
    return e.get("kamus") == "benar" or e.get("sumber") == "manual"


def _beda_kata(a, b):
    """Kata yang kamu ganti/hapus dari terjemahan AI. -> [(kata_ai, kata_kamu|"")]; kosong bila ditulis ulang total."""
    import difflib
    wa, wb = _kata_tl(a), _kata_tl(b)
    if not wa or not wb:
        return []
    sm = difflib.SequenceMatcher(None, wa, wb, autojunk=False)
    if sm.ratio() < 0.5:
        return []
    out = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "replace" and i2 - i1 == 1 and j2 - j1 == 1:
            out.append((wa[i1], wb[j1]))
        elif op == "delete" and i2 - i1 == 1:
            out.append((wa[i1], ""))
    return out


def _teks_catatan(a, b):
    return f'pakai "{b}", bukan "{a}"' if b else f'jangan pakai "{a}"'


def _contoh_tokoh(es):
    """Contoh ucapan yang kamu setujui: panjang sedang, utamakan yang memuat kata ganti (aku/kamu/gue...)."""
    calon = []
    for e in es:
        o, t = _rata(e["original"]), _rata(e["translation"])
        if not (8 <= len(t) <= 90) or not HURUF.search(t) or "\n" in o:
            continue
        calon.append((0 if _RE_KG.search(t) else 1, abs(len(t) - 40), o[:60], t))
    calon.sort()
    out, sudah = [], set()
    for _, _, o, t in calon:
        if t.lower() in sudah:
            continue
        sudah.add(t.lower())
        out.append(f"{o} => {t}")
        if len(out) >= PEL_MAKS_CONTOH:
            break
    return out


def hitung_pelajaran(entries):
    """Pelajaran dari koreksi di satu game. -> {"tokoh": {nama: {"catatan", "contoh", "koreksi"}}, "ganti": {"a|b": [n, [tokoh]]}}"""
    ganti = {}           # tokoh -> Counter((a, b))
    pakai = {}           # tokoh -> Counter(kata) di baris yang kamu setujui (bukti kata itu tetap kamu pakai)
    setuju = {}
    n_kor = Counter()
    for e in entries:
        pem = (e.get("pembicara") or "").strip() if e.get("kind", "dialog") == "dialog" else ""
        if disetujui(e):
            kata = set(_kata_tl(e["translation"]))
            pakai.setdefault(pem, Counter()).update(kata)
            if pem:
                setuju.setdefault(pem, []).append(e)
        if dikoreksi(e):
            n_kor[pem] += 1
            for a, b in _beda_kata(e["tl_ai"], e["translation"]):
                ganti.setdefault(pem, Counter())[(a, b)] += 1
    tokoh = {}
    for pem in set(ganti) | set(setuju):
        if not pem:
            continue
        cat = []
        for (a, b), n in (ganti.get(pem) or Counter()).most_common():
            if n < PEL_MIN:
                break
            if n <= pakai.get(pem, Counter()).get(a, 0) - n:     # kata itu masih sering kamu biarkan: bukan aturan
                continue
            cat.append(_teks_catatan(a, b))
            if len(cat) >= PEL_MAKS_CATATAN:
                break
        contoh = _contoh_tokoh(setuju.get(pem) or [])
        if cat or contoh:
            tokoh[pem] = {"catatan": cat, "contoh": contoh, "koreksi": n_kor.get(pem, 0)}
    umum = {}
    for pem, c in ganti.items():
        for (a, b), n in c.items():
            if not b or (a in _KG and b in _KG):      # kata ganti = urusan per tokoh, bukan aturan umum
                continue
            x = umum.setdefault(f"{a}|{b}", [0, []])
            x[0] += n
            if pem not in x[1]:
                x[1].append(pem)
    return {"tokoh": tokoh, "ganti": umum}


def _umum_dari(ganti_per_game, nama_kini=None):
    """Aturan pilihan kata umum dari kumpulan {game: {"a|b": [n, [tokoh]]}}."""
    tot, games, tokoh = Counter(), {}, {}
    for g, isi in ganti_per_game.items():
        for k, (n, pems) in isi.items():
            tot[k] += n
            games.setdefault(k, set()).add(g)
            tokoh.setdefault(k, set()).update(pems)
    kebalikan = {k: tot.get("|".join(reversed(k.split("|", 1))), 0) for k in tot}
    out = []
    for k, n in tot.most_common():
        if n < PEL_MIN_UMUM or n <= 2 * kebalikan[k]:
            continue
        if len(games[k]) < 2 and len(tokoh[k]) < 2 and "" not in tokoh[k]:
            continue                                    # hanya satu tokoh di satu game: itu gaya tokoh, bukan aturan umum
        a, b = k.split("|", 1)
        out.append(_teks_catatan(a, b))
        if len(out) >= PEL_MAKS_UMUM:
            break
    return out


def _muat_pel_global():
    if not os.path.exists(FILE_PELAJARAN_GLOBAL):
        return {"versi": 1, "ganti": {}, "model": {}}
    try:
        d = baca_json(FILE_PELAJARAN_GLOBAL)
        d.setdefault("ganti", {})
        d.setdefault("model", {})
        return d
    except Exception:
        return {"versi": 1, "ganti": {}, "model": {}}


def _muat_warisan(pr):
    try:
        return baca_json(file_warisan(pr)) if os.path.exists(file_warisan(pr)) else {}
    except Exception:
        return {}


def pelajaran_game(pr, entries, simpan=True):
    """Pelajaran yang dipakai saat menerjemahkan game ini: koreksi game ini + warisan seri + aturan umum semua game.
    -> {"tokoh": {nama: {"catatan", "contoh", ...}}, "umum": [...]}"""
    h = hitung_pelajaran(entries)
    if simpan and (h["tokoh"] or h["ganti"]):
        try:
            os.makedirs(pr.kerja, exist_ok=True)
            simpan_json(file_pelajaran(pr), h)
        except OSError:
            pass
    tokoh = {k: dict(v) for k, v in h["tokoh"].items()}
    for nama, w in _muat_warisan(pr).items():          # dari game sebelumnya di seri yang sama: hanya yang belum ada
        x = tokoh.setdefault(nama, {"catatan": [], "contoh": []})
        for c in w.get("catatan") or []:
            if c not in x["catatan"] and len(x["catatan"]) < PEL_MAKS_CATATAN:
                x["catatan"].append(c)
        if not x["contoh"]:
            x["contoh"] = list(w.get("contoh") or [])[:PEL_MAKS_CONTOH]
        x["dari"] = w.get("dari")
    g = _muat_pel_global()
    per_game = dict(g.get("ganti") or {})
    per_game[pr.nama] = h["ganti"]                      # versi terbaru game ini menggantikan kontribusi lamanya
    return {"tokoh": tokoh, "umum": _umum_dari(per_game)}


def pelajaran_baris_prompt(pel, pembicara):
    """Baris prompt untuk pembicara di batch: catatan gaya dari koreksimu + contoh yang kamu setujui."""
    out = []
    for p in dict.fromkeys(x for x in pembicara if x):
        x = (pel.get("tokoh") or {}).get(p)
        if not x:
            continue
        bag = []
        if x.get("catatan"):
            bag.append("; ".join(x["catatan"]))
        if x.get("contoh"):
            bag.append("contoh yang sudah diperiksa: " + " / ".join(x["contoh"]))
        if bag:
            out.append(f"{p}: " + " | ".join(bag))
    return out


def sinkron_pelajaran(pr, entries):
    """Dipanggil saat Inject (bersama kamus global): kontribusi game ini ke pelajaran umum & mutu model diganti yang baru."""
    try:
        h = hitung_pelajaran(entries)
        g = _muat_pel_global()
        if h["ganti"]:
            g["ganti"][pr.nama] = h["ganti"]
        else:
            g["ganti"].pop(pr.nama, None)
        m = _mutu_model_entri(entries)
        if m:
            g["model"][pr.nama] = m
        else:
            g["model"].pop(pr.nama, None)
        simpan_json(FILE_PELAJARAN_GLOBAL, g)
        if h["tokoh"] or h["ganti"]:
            simpan_json(file_pelajaran(pr), h)
    except Exception as ex:
        print(f"[Peringatan] Pelajaran dari koreksi tidak tersimpan: {ex}")


# ---------------- warisan seri ----------------
def _proyek_lain(nama):
    if os.sep in nama or "/" in nama or nama.startswith(".") or not nama:
        raise ValueError("Nama game tidak sah.")
    q = Proyek.__new__(Proyek)
    q.kerja = os.path.join(KERJA, nama)
    q.nama = nama
    return q


def _nama_di_game(entries):
    pem = {(e.get("pembicara") or "").strip() for e in entries}
    teks = "\n".join(e.get("original") or "" for e in entries)
    return lambda n: bool(n) and (n in pem or (len(n) >= 2 and n in teks))


def profil_game_lain(pr, entries=None):
    """Game lain yang punya profil tokoh. -> [{nama, tokoh, sama, mirip}] (yang satu seri dulu)."""
    out = []
    if not os.path.isdir(KERJA):
        return out
    if entries is None:
        d = muat_teks(pr) if ada_teks(pr) else None
        entries = (d or {}).get("entries", [])
    ada = _nama_di_game(entries)
    for d in sorted(os.listdir(KERJA)):
        p = os.path.join(KERJA, d)
        if not os.path.isfile(os.path.join(p, "ringkasan.txt")) or os.path.realpath(p) == os.path.realpath(pr.kerja):
            continue
        try:
            tokoh = baca_ringkasan(_proyek_lain(d))[1]
        except Exception:
            continue
        if tokoh:
            out.append({"nama": d, "tokoh": len(tokoh), "sama": sum(1 for a, _, _ in tokoh if ada(a)),
                        "mirip": _nama_mirip(d, pr.nama)})
    out.sort(key=lambda x: (not (x["mirip"] and x["sama"]), -x["sama"], -x["tokoh"]))
    return out


def profil_ambil(pr, nama_lain, entries=None, timpa=False):
    """Bawa profil tokoh (penulisan nama, gender, gaya bicara, contoh) dan pelajaran koreksi dari game lain.
    Hanya tokoh yang juga muncul di game ini. timpa=False: isian game ini tidak diubah, hanya yang kosong diisi.
    -> {"tokoh": n tokoh ditambah/dilengkapi, "pelajaran": n tokoh yang membawa pelajaran}"""
    q = _proyek_lain(nama_lain)
    if not os.path.isfile(os.path.join(q.kerja, "ringkasan.txt")):
        raise ValueError("Profil tokoh game itu tidak ditemukan.")
    if entries is None:
        d = muat_teks(pr) if ada_teks(pr) else None
        entries = (d or {}).get("entries", [])
    ada = _nama_di_game(entries)
    cerita, kini = baca_ringkasan(pr)
    daf = [dict(asli=a, latin=("" if l == "=" else l), tetap=(l == "="), **_urai_profil(s)) for a, l, s in kini]
    idx = {t["asli"]: t for t in daf}
    n = 0
    for a, l, s in baca_ringkasan(q)[1]:
        if not ada(a):
            continue
        lain = dict(asli=a, latin=("" if l == "=" else l), tetap=(l == "="), **_urai_profil(s))
        t = idx.get(a)
        if t is None:
            daf.append(lain)
            idx[a] = lain
            n += 1
            continue
        ubah = False
        for k in ("latin", "gender", "gaya", "contoh"):
            if lain.get(k) and (timpa or not t.get(k)) and t.get(k) != lain[k]:
                t[k] = lain[k]
                ubah = True
        if (timpa or not t.get("latin")) and lain["tetap"] and not t["tetap"]:
            t["tetap"], t["latin"], ubah = True, "", True
        n += ubah
    if n:
        profil_tokoh_simpan(pr, cerita, daf)
    n_pel = 0
    f = file_pelajaran(q)
    if os.path.isfile(f):
        try:
            pel_lain = (baca_json(f).get("tokoh") or {})
        except Exception:
            pel_lain = {}
        war = _muat_warisan(pr)
        for nama, x in pel_lain.items():
            if ada(nama) and (x.get("catatan") or x.get("contoh")):
                war[nama] = {"catatan": x.get("catatan") or [], "contoh": x.get("contoh") or [], "dari": nama_lain}
                n_pel += 1
        if n_pel:
            os.makedirs(pr.kerja, exist_ok=True)
            simpan_json(file_warisan(pr), war)
    return {"tokoh": n, "pelajaran": n_pel}


def seri_otomatis(pr, entries):
    """Game baru yang jelas satu seri dengan game lain (nama mirip DAN >= 2 tokoh sama): profil & pelajaran tokoh dari
    game sebelumnya dipakai (nama tokoh ikut seri), istilah yang belum ada ikut diambil. -> (nama_game, hasil) | None"""
    calon = [g for g in profil_game_lain(pr, entries) if g["mirip"] and g["sama"] >= 2]
    if not calon:
        return None
    g = calon[0]
    try:
        h = profil_ambil(pr, g["nama"], entries, timpa=True)
        try:
            h["istilah"] = istilah_ambil(pr, g["nama"])
        except ValueError:
            h["istilah"] = 0
    except Exception as ex:
        print(f"[Peringatan] Profil dari {g['nama']} tidak bisa dipakai: {ex}")
        return None
    return g["nama"], h


# ---------------- mutu model ----------------
def _mutu_model_entri(entries):
    """{model: [baris, dikoreksi, dinilai_benar]} dari baris yang diterjemahkan AI."""
    out = {}
    for e in entries:
        m = e.get("model")
        if not m or e.get("dilewati"):
            continue
        x = out.setdefault(m, [0, 0, 0])
        x[0] += 1
        if dikoreksi(e):
            x[1] += 1
        elif e.get("kamus") == "benar":
            x[2] += 1
    return out


def _baris_mutu(d):
    out = [{"model": m, "baris": v[0], "dikoreksi": v[1], "benar": v[2],
            "persen": round(100 * v[1] / v[0]) if v[0] else 0} for m, v in d.items() if v[0]]
    out.sort(key=lambda x: -x["baris"])
    return out


def mutu_model(pr, entries=None):
    """Seberapa sering hasil tiap model kamu koreksi: di game ini dan di semua game (data saat Inject terakhir).
    -> {"game": [...], "semua": [...]} ; tiap item {model, baris, dikoreksi, benar, persen}"""
    if entries is None:
        d = muat_teks(pr) if ada_teks(pr) else None
        entries = (d or {}).get("entries", [])
    kini = _mutu_model_entri(entries)
    semua = {}
    per = dict(_muat_pel_global().get("model") or {})
    per[pr.nama] = kini
    for isi in per.values():
        for m, v in isi.items():
            x = semua.setdefault(m, [0, 0, 0])
            for k in range(3):
                x[k] += v[k] if k < len(v) else 0
    return {"game": _baris_mutu(kini), "semua": _baris_mutu(semua)}


def nama_model(label):
    """Label kombinasi AI ("Gemini 1:gemini-2.5-flash") -> nama model ("gemini-2.5-flash")."""
    label = str(label or "")
    return label.split(":", 1)[1] if ":" in label else label


# ---------------- satu seri: istilah + profil tokoh + gaya dari koreksi ----------------
def seri_game_lain(pr):
    """Game lain yang bisa dijadikan sumber satu seri: punya istilah terisi dan/atau profil tokoh.
    -> [{nama, jumlah (istilah), tokoh, sama (tokoh yang juga muncul di sini), mirip}]"""
    gab = {}
    for x in istilah_game_lain(pr):
        gab[x["nama"]] = {"nama": x["nama"], "jumlah": x["jumlah"], "tokoh": 0, "sama": 0, "mirip": x["mirip"]}
    for x in profil_game_lain(pr):
        g = gab.setdefault(x["nama"], {"nama": x["nama"], "jumlah": 0, "tokoh": 0, "sama": 0, "mirip": x["mirip"]})
        g["tokoh"], g["sama"] = x["tokoh"], x["sama"]
    out = list(gab.values())
    out.sort(key=lambda x: (not x["mirip"], -x["sama"], -x["jumlah"], -x["tokoh"]))
    return out


def seri_ambil(pr, nama_lain):
    """Ambil istilah (yang belum ada) + profil & gaya tokoh yang juga muncul di game ini dari game lain satu seri.
    Isian game ini tidak ditimpa. -> {"jumlah": istilah, "tokoh": n, "pelajaran": n}"""
    q = _proyek_lain(nama_lain)
    ada_ist, ada_prof = os.path.isfile(file_istilah(q)), os.path.isfile(os.path.join(q.kerja, "ringkasan.txt"))
    if not ada_ist and not ada_prof:
        raise ValueError("Game itu belum punya istilah maupun profil tokoh.")
    h = {"jumlah": istilah_ambil(pr, nama_lain) if ada_ist else 0, "tokoh": 0, "pelajaran": 0}
    if ada_prof:
        h.update(profil_ambil(pr, nama_lain))
    return h
