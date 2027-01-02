# Bagian dari penerjemah.py (rpgm_mv_mz). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# RPG MAKER MV / MZ  (data/*.json)
# ==========================================================
ATTR_DB = ("name", "nickname", "profile", "description", "message1", "message2", "message3", "message4")
FILE_DB = ["Actors", "Classes", "Skills", "Items", "Weapons", "Armors", "Enemies", "States"]
ABAIKAN_JSON = {"animations.json", "mapinfos.json", "tilesets.json"}


RE_PESAN_TEMPEL = re.compile(r"^\d+/message[1-4]$")


def pesan_tempur_mv(e):
    """Pesan pertempuran RPG Maker MV/MZ:
    'tempel' = message1/2 skill & item, message1-4 status TANPA %1: game menempelkannya langsung di belakang nama
               (Ria + 'の攻撃！'), jadi terjemahan harus lanjutan kalimat berawalan spasi (' menyerang!');
    'pola'   = pesan berformat %1/%2 (System.json terms/messages, atau skill/status MZ): kalimat utuh dengan %n.
    None untuk teks lain."""
    f = (e.get("file") or "").rsplit("/", 1)[-1].lower()
    p = str(e.get("path") or "")
    o = e.get("original") or ""
    if f in ("skills.json", "items.json", "states.json") and RE_PESAN_TEMPEL.match(p) \
            and (f == "states.json" or p.endswith(("message1", "message2"))):
        return "pola" if re.search(r"%\d", o) else "tempel"
    if f == "system.json" and p.startswith("terms/messages/") and re.search(r"%\d", o):
        return "pola"
    return None


def rapikan_pesan_tempel(e, tl):
    """Pesan 'tempel' ditaruh langsung setelah nama: pastikan ada spasi pemisah ('Ria menyerang!', bukan 'RiaSerang!')."""
    if isinstance(tl, str) and tl and pesan_tempur_mv(e) == "tempel" and not tl[0].isspace() \
            and tl[0] not in ",.!?'’:;、。…-—~" and not (e.get("original") or "")[:1].isspace():
        return " " + tl
    return tl


def layak_teks(s):
    t = s.strip()
    return bool(t) and not t.isdigit() and bool(HURUF.search(t))


def mv_urutan_file(data_dir):
    semua = sorted(os.listdir(data_dir))
    low = {x.lower(): x for x in semua}
    urut = []
    if "system.json" in low:
        urut.append(low["system.json"])
    for n in FILE_DB:
        if n.lower() + ".json" in low:
            urut.append(low[n.lower() + ".json"])
    maps = [x for x in semua if re.fullmatch(r"map\d+\.json", x.lower())]
    urut += sorted(maps)
    for n in ("commonevents.json", "troops.json"):
        if n in low:
            urut.append(low[n])
    return urut


def mv_arg_kunci(par, k):
    return f"{par[0]}|{par[1]}|{k}"


def mv_arg_plugin(nama, path, par, hasil):
    """Argumen perintah plugin MZ (kode 357) yang dikenali Asisten sebagai teks (asisten_arg_plugin) -> entri langsung.
    True bila semua teks Jepang perintah ini sudah terambil (tidak perlu ke Tinjau lagi)."""
    mau = set(SET.get("asisten_arg_plugin") or ())
    if not mau:
        return False
    sisa = False
    for jalur, k, v in mv_arg_daun(par[3]):
        if mv_arg_kunci(par, k) in mau and v.strip():
            hasil.append(entri(nama, f"{path}/parameters/3/{jalur}", v, "sistem"))
        elif _string_ber_jp(v):
            sisa = True
    return not sisa


def mv_arg_daun(arg):
    """String di argumen perintah plugin, termasuk struct (JSON di dalam string). -> [(jalur, kunci_tanpa_nomor, nilai)];
    jalur memakai tanda ~ seperti parameter plugin (lihat plugins_js_terapkan)."""
    out = []

    def jalan(v, jalur, kunci, dalam):
        if isinstance(v, dict):
            for k, x in v.items():
                jalan(x, jalur + [str(k).translate(_JALUR_MASUK)], kunci + [str(k)], dalam)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                jalan(x, jalur + [str(i)], kunci, dalam)
        elif isinstance(v, str):
            t = v.strip()
            if t[:1] in "{[" and t[-1:] in "}]" and dalam < 5 and jalur:
                try:
                    isi = json.loads(t)
                except ValueError:
                    isi = None
                if isinstance(isi, (dict, list)):
                    jalan(isi, jalur[:-1] + [jalur[-1] + "~"], kunci, dalam + 1)
                    return
            out.append(("/".join(jalur), "/".join(kunci), v))
    jalan(arg, [], [], 0)
    return out


def mv_daftar_list(obj, path, hasil, nama, tinjau=None):
    """Ekstrak teks dari satu daftar perintah event. Teks berisiko (komentar/script/plugin) masuk `tinjau` bila diberikan."""
    i, n = 0, len(obj)
    while i < n:
        c = obj[i]
        if not isinstance(c, dict):
            i += 1
            continue
        kode, par = c.get("code"), c.get("parameters") or []
        if kode == 101:
            j, baris = i + 1, []
            while j < n and isinstance(obj[j], dict) and obj[j].get("code") == 401:
                baris.append((obj[j].get("parameters") or [""])[0])
                j += 1
            if baris and any(isinstance(b, str) and b.strip() for b in baris):
                hasil.append(entri(nama, f"{path}/{i}/dialogue", "\n".join(str(b) for b in baris), "dialog"))
                if par and isinstance(par[0], str) and par[0]:
                    hasil[-1]["wajah"] = 1
                if len(par) > 4 and isinstance(par[4], str) and par[4].strip():
                    hasil[-1]["pembicara"] = par[4].strip()
            if len(par) > 4 and isinstance(par[4], str) and layak_teks(par[4]):
                hasil.append(entri(nama, f"{path}/{i}/speaker", par[4], "nama"))
            i = j
            continue
        if kode == 105:
            j, baris = i + 1, []
            while j < n and isinstance(obj[j], dict) and obj[j].get("code") == 405:
                baris.append((obj[j].get("parameters") or [""])[0])
                j += 1
            if baris:
                hasil.append(entri(nama, f"{path}/{i}/scroll", "\n".join(str(b) for b in baris), "dialog"))
            i = j
            continue
        if kode == 102 and par and isinstance(par[0], list):
            for k, p in enumerate(par[0]):
                if isinstance(p, str) and layak_teks(p):
                    hasil.append(entri(nama, f"{path}/{i}/choices/{k}", p, "pilihan"))
        elif kode in (320, 324, 325) and len(par) > 1 and isinstance(par[1], str) and layak_teks(par[1]):
            hasil.append(entri(nama, f"{path}/{i}/name", par[1], "nama"))
        elif tinjau is not None and kode in (108, 355) and par and isinstance(par[0], str):
            kode_isi = 408 if kode == 108 else 655
            j, baris = i + 1, [par[0]]
            while j < n and isinstance(obj[j], dict) and obj[j].get("code") == kode_isi:
                baris.append(str((obj[j].get("parameters") or [""])[0]))
                j += 1
            gabung = "\n".join(baris)
            if kode == 108:
                e = komentar_entri(nama, f"{path}/{i}/comment", gabung)      # penanda plugin dikunci, hanya teksnya yang diambil
                if e:
                    tinjau.append(e)
            elif _string_ber_jp(gabung):
                for m in SCRIPT_TEKS_AMAN_JS.finditer(gabung):
                    isi = js_buka(m.group(2))
                    if _string_ber_jp(isi):
                        tinjau.append(_entri_tinjau(nama, f"{path}/{i}/script_aman/{m.start()}", isi, "script_aman"))
                if _string_ber_jp(SCRIPT_TEKS_AMAN_JS.sub("", gabung)):
                    tinjau.append(_entri_tinjau(nama, f"{path}/{i}/script", gabung, "script_manual", alasan="script:355"))
            i = j
            continue
        elif kode == 357 and len(par) > 3 and isinstance(par[3], dict) and \
                mv_arg_plugin(nama, f"{path}/{i}", par, hasil):
            pass
        elif tinjau is not None and kode in (356, 357) and par:
            teks = par[0] if kode == 356 else json.dumps(par[3] if len(par) > 3 else par, ensure_ascii=False)
            if isinstance(teks, str) and _string_ber_jp(teks):
                nm = (teks.split() or ["?"])[0] if kode == 356 else str(par[0])
                tinjau.append(_entri_tinjau(nama, f"{path}/{i}/plugin_cmd", teks, "plugin_cmd", alasan=f"plugin_cmd:{nm}"))
        i += 1


def _beri_grup(es, judul):
    for e in es:
        e.setdefault("grup", judul)


def mv_ekstrak_obj(nama, data, nama_saja_=False, tinjau=None):
    """-> daftar entri aman (translate.json). Entri berisiko ditambahkan ke list `tinjau` bila diberikan."""
    hasil = []
    base = nama.lower()
    if base == "system.json":
        for k in ("gameTitle", "currencyUnit"):
            if isinstance(data.get(k), str) and layak_teks(data[k]):
                hasil.append(entri(nama, k, data[k], "sistem"))
        for k in ("elements", "skillTypes", "weaponTypes", "armorTypes", "equipTypes"):
            for i, v in enumerate(data.get(k) or []):
                if isinstance(v, str) and layak_teks(v):
                    hasil.append(entri(nama, f"{k}/{i}", v, "sistem"))
        t = data.get("terms") or {}
        for k in ("basic", "commands", "params"):
            for i, v in enumerate(t.get(k) or []):
                if isinstance(v, str) and layak_teks(v):
                    hasil.append(entri(nama, f"terms/{k}/{i}", v, "sistem"))
        for k, v in (t.get("messages") or {}).items():
            if isinstance(v, str) and layak_teks(v):
                hasil.append(entri(nama, f"terms/messages/{k}", v, "sistem"))
    elif base in [x.lower() + ".json" for x in FILE_DB]:
        for i, o in enumerate(data):
            if isinstance(o, dict):
                for a in (("name",) if nama_saja_ else ATTR_DB):
                    v = o.get(a)
                    if isinstance(v, str) and layak_teks(v):
                        hasil.append(entri(nama, f"{i}/{a}", v, "database"))
    elif re.fullmatch(r"map\d+\.json", base):
        if isinstance(data.get("displayName"), str) and layak_teks(data["displayName"]):
            hasil.append(entri(nama, "displayName", data["displayName"], "sistem"))
        for ei, ev in enumerate(data.get("events") or []):
            for pi, pg in enumerate((ev or {}).get("pages") or []):
                n0, t0 = len(hasil), len(tinjau or [])
                mv_daftar_list(pg.get("list") or [], f"events/{ei}/pages/{pi}/list", hasil, nama, tinjau)
                _beri_grup(hasil[n0:] + (tinjau or [])[t0:], f"Event {ei} '{(ev or {}).get('name', '')}' • halaman {pi + 1}")
    elif base == "commonevents.json":
        for i, ce in enumerate(data):
            if isinstance(ce, dict):
                n0, t0 = len(hasil), len(tinjau or [])
                mv_daftar_list(ce.get("list") or [], f"{i}/list", hasil, nama, tinjau)
                _beri_grup(hasil[n0:] + (tinjau or [])[t0:], f"Event umum #{i} '{ce.get('name', '')}'")
    elif base == "troops.json":
        for i, tr in enumerate(data):
            for pi, pg in enumerate((tr or {}).get("pages") or []):
                n0, t0 = len(hasil), len(tinjau or [])
                mv_daftar_list(pg.get("list") or [], f"{i}/pages/{pi}/list", hasil, nama, tinjau)
                _beri_grup(hasil[n0:] + (tinjau or [])[t0:], f"Troop #{i} '{(tr or {}).get('name', '')}' • halaman {pi + 1}")
    return hasil


def resolve(data, tokens):
    cur = data
    for t in tokens:
        cur = cur[int(t)] if isinstance(cur, list) else cur[t]
    return cur


# ---------- plugin pembungkus baris bawaan game (YEP/VisuMZ MessageCore, dsb.) ----------
MV_BUNGKUS_PLUGIN = {"nama": ""}        # diisi mv_inject: plugin game yang sudah membungkus dialog sendiri
RE_TAG_WORDWRAP = re.compile(r"<\s*word\s*wrap\s*>", re.I)


def _param_wordwrap(v, dalam=0):
    """True bila parameter plugin (boleh JSON bersarang, gaya VisuMZ) menyalakan word wrap."""
    if dalam > 6:
        return False
    if isinstance(v, str):
        t = v.strip()
        if t[:1] in "{[":
            try:
                return _param_wordwrap(json.loads(t), dalam + 1)
            except ValueError:
                return False
        return False
    if isinstance(v, list):
        return any(_param_wordwrap(x, dalam + 1) for x in v)
    if isinstance(v, dict):
        for k, x in v.items():
            kk = re.sub(r"[\s_]", "", str(k).lower())
            if "wordwrap" in kk and str(x).strip().lower() in ("true", "on", "1"):
                return True
            if _param_wordwrap(x, dalam + 1):
                return True
    return False


def mv_plugin_wordwrap(pr):
    """Nama plugin aktif di js/plugins.js yang menyalakan word wrap untuk semua pesan, atau ""."""
    js = ci(pr.root, "js")
    pj = ci(js, "plugins.js") if js else None
    if not pj:
        return ""
    try:
        _, arr, _ = plugins_js_baca(pj)
    except Exception:
        return ""
    for p in arr:
        if p.get("status") and _param_wordwrap(p.get("parameters") or {}):
            return str(p.get("name") or "plugin")
    return ""


def mv_dibungkus_game(tl):
    """Dialog ini dibungkus oleh plugin game (aktif untuk semua pesan, atau pesan memakai tag <WordWrap>)."""
    return bool(MV_BUNGKUS_PLUGIN["nama"]) or bool(RE_TAG_WORDWRAP.search(tl or ""))


def mv_terapkan(data, daftar, lap, cek_note=None):
    """Terapkan terjemahan ke objek JSON (salinan asli). daftar = entri yang sudah valid. cek_note: lihat note_cek_plugin."""
    ubah_list = {}   # id(list) -> (list, [(i, jenis, tl)])
    for e, tl in daftar:                                    # tag di komentar lebih dulu: indeks daftar belum bergeser
        if NOTE_SEP in e["path"] and e["path"].split(NOTE_SEP)[0].endswith("/comment"):
            try:
                ok = mv_terapkan_note(data, e, tl, cek_note)
            except (KeyError, IndexError, TypeError, ValueError):
                ok = ""
            if ok is True:
                lap.dipakai += 1
            else:
                lap.lewati(e, ok or "tag di komentar event tidak ditemukan lagi (game berubah?)")
    daftar = [x for x in daftar if not (NOTE_SEP in x[0]["path"] and x[0]["path"].split(NOTE_SEP)[0].endswith("/comment"))]
    for e, tl in daftar:
        tok = e["path"].split("/")
        kind = e.get("kind", "")
        try:
            if NOTE_SEP in e["path"] and not e["path"].split(NOTE_SEP)[0].endswith("/comment"):
                ok = mv_terapkan_note(data, e, tl, cek_note)
                if ok is True:
                    lap.dipakai += 1
                else:
                    lap.lewati(e, ok or "notetag tidak ditemukan lagi di note (game berubah?)")
                continue
            if kind == "dialog":
                lst = resolve(data, tok[:-2])
                ubah_list.setdefault(id(lst), (lst, []))[1].append((int(tok[-2]), tok[-1], tl, (lebar_untuk(e), e)))
            elif kind == "nama":
                lst = resolve(data, tok[:-2])
                idx_par = 4 if tok[-1] == "speaker" else 1
                lst[int(tok[-2])]["parameters"][idx_par] = tl.replace("\n", " ")
            elif kind in ("komentar", "script_manual"):
                lst = resolve(data, tok[:-2])
                if kind == "komentar":
                    ubah_list.setdefault(id(lst), (lst, []))[1].append((int(tok[-2]), "comment", komentar_utuh(e, tl), e))
                else:
                    ubah_list.setdefault(id(lst), (lst, []))[1].append((int(tok[-2]), "script", tl, None))
            elif kind == "script_aman":
                lst = resolve(data, tok[:-3])
                ubah_list.setdefault(id(lst), (lst, []))[1].append((int(tok[-3]), "script_aman", (e["original"], tl), None))
            elif kind == "pilihan":
                lst = resolve(data, tok[:-3])
                lst[int(tok[-3])]["parameters"][0][int(tok[-1])] = tl.replace("\n", " ")
            elif "~" in e["path"] and "parameters" in tok:
                i = tok.index("parameters")
                plugins_js_terapkan(resolve(data, tok[:i + 2]), tok[i + 2:], tl if "\n" in e["original"] else tl.replace("\n", " "))
            else:
                induk = resolve(data, tok[:-1])
                kunci = int(tok[-1]) if isinstance(induk, list) else tok[-1]
                if "parameters" in tok[:-1] and "\n" in e["original"]:
                    induk[kunci] = tl                       # argumen plugin beberapa baris
                else:
                    induk[kunci] = bungkus_deskripsi(tl) if tok[-1] in ("description", "profile") else tl.replace("\n", " ")
            lap.dipakai += 1
        except (KeyError, IndexError, TypeError, ValueError):
            lap.lewati(e, "lokasi tidak ditemukan di file (game berubah?)")
    maks, n_pulih = SET["maks_baris_kotak"], 0
    for lst, mods in ubah_list.values():
        for i, jenis, tl, lebar in sorted(mods, key=lambda x: -x[0]):
            if not (0 <= i < len(lst)) or not isinstance(lst[i], dict):
                lap.dipakai -= 1
                lap.lewati({"file": "?", "path": f"list/{i}", "original": str(tl)[:60]}, "lokasi tidak ditemukan di file (game berubah?)")
                continue
            if jenis in ("comment", "script", "script_aman"):
                kode_kepala, kode_isi = (108, 408) if jenis == "comment" else (355, 655)
                j = i + 1
                while j < len(lst) and isinstance(lst[j], dict) and lst[j].get("code") == kode_isi:
                    j += 1
                kepala = lst[i]
                indent = kepala.get("indent", 0)
                if jenis == "script_aman":
                    kode_lama = "\n".join(str((x.get("parameters") or [""])[0]) for x in lst[i:j])
                    kode_baru = ganti_literal_js(kode_lama, tl[0], tl[1])
                    if kode_baru == kode_lama:
                        continue
                    baris = kode_baru.split("\n")
                elif jenis == "comment":                     # penanda yang dibaca plugin harus sama persis dengan aslinya
                    tl, keadaan = penanda_pastikan("\n".join(str((x.get("parameters") or [""])[0]) for x in lst[i:j]), tl, PENANDA_GAME["kenal"])
                    if keadaan == "batal":
                        lap.dipakai -= 1
                        lap.lewati(lebar, "penanda plugin di komentar ini tidak bisa dipastikan: komentar asli dipakai")
                        continue
                    n_pulih += keadaan == "pulih"
                    baris = tl.split("\n")
                else:
                    baris = tl.split("\n")
                kepala.setdefault("parameters", [""])[0] = baris[0]
                lst[i:j] = [kepala] + [{"code": kode_isi, "indent": indent, "parameters": [b]} for b in baris[1:]]
                continue
            kode_isi = 401 if jenis == "dialogue" else 405
            j = i + 1
            while j < len(lst) and isinstance(lst[j], dict) and lst[j].get("code") == kode_isi:
                j += 1
            kepala = lst[i]
            indent = kepala.get("indent", 0)
            if jenis == "dialogue" and mv_dibungkus_game(tl):
                kotak = [tl.split("\n")]   # plugin game membungkus sendiri; dipecah lagi di sini malah memotong kalimat
            else:
                kotak = kotak_dialog(lebar[1], tl, lebar[0], maks) if jenis == "dialogue" else [bungkus_gulir(tl, lebar[0]).split("\n")]
            baru = []
            for k, ck in enumerate(kotak):
                baru.append(kepala if k == 0 else json.loads(json.dumps(kepala)))
                for b in ck:
                    baru.append({"code": kode_isi, "indent": indent, "parameters": [b]})
            lst[i:j] = baru
    if n_pulih:
        print(f"  {n_pulih} komentar event: penanda plugin dikembalikan persis seperti aslinya.")


# ---------- JavaScript (plugins.js & js/plugins/*.js) ----------
JS_SIMPAN_MIN = 1500              # potongan pendek (skrip event) lebih cepat dibaca langsung
JS_SIMPAN_MAKS = 8 * 2 ** 20      # karakter kode yang diingat
_JS_SIMPAN, _JS_TOPENG, _JS_KUNCI = {}, {}, threading.RLock()
_JS_JENIS = ("lain", "banding", "kunci", "panggil", "isi", "balik")


class _JsSumber:
    """Hasil baca satu file JavaScript. Ambil teks membaca plugin yang sama belasan kali (teks tampil, kunci, penanda, rujukan,
    lalu sekali lagi tiap uji Asisten); isinya sama, jadi cukup sekali. Dibaca inti Rust (`js_baca`) bila ada."""
    __slots__ = ("lits", "regex", "templat", "topeng", "konteks", "tampil", "banding", "n")

    def __init__(self, src):
        self.tampil = self.banding = None
        self.konteks, self.n = {}, len(src)
        h = pakai_inti("js_baca", src)
        if h:
            self.lits, self.regex, self.templat, self.topeng, kon = h
            for (a, b, _), (j, nm, arg, wadah) in zip(self.lits, kon):
                if wadah and not jenis_kunci(nm) and jenis_kunci(re.sub(r"s$", "", wadah)) == "tampil":
                    nm = wadah                            # labels = {yes: "...", no: "..."}: nama wadahnya yang menentukan
                self.konteks[a, b] = (_JS_JENIS[j], nm, arg)
        else:
            self.regex = []
            self.lits = js_literals_py(src, self.regex)
            self.templat = js_template_py(src, self.lits)
            self.topeng = js_topeng_py(src, self.lits, self.templat)


def js_sumber(src):
    """-> _JsSumber untuk kode yang cukup panjang, None untuk potongan pendek."""
    if len(src) < JS_SIMPAN_MIN:
        return None
    with _JS_KUNCI:
        s = _JS_SIMPAN.get(src)
        if s is None:
            s = _JsSumber(src)
            while _JS_SIMPAN and sum(x.n for x in _JS_SIMPAN.values()) + s.n > JS_SIMPAN_MAKS:
                _JS_TOPENG.pop(_JS_SIMPAN.pop(next(iter(_JS_SIMPAN))).topeng, None)
            _JS_SIMPAN[src] = _JS_TOPENG[s.topeng] = s
        return s


def js_lupakan():
    """Kosongkan ingatan kode plugin (proses selesai atau memori HP menipis)."""
    with _JS_KUNCI:
        _JS_SIMPAN.clear()
        _JS_TOPENG.clear()


def js_literals(src, regex=None):
    """Daftar (awal, akhir, kutip) isi literal string '...' dan "..." (komentar & regex dilewati). Isi regex /.../ dicatat ke
    daftar `regex` [(awal, akhir)] bila diberikan."""
    s = js_sumber(src)
    if s is None:
        return js_literals_py(src, regex)
    if regex is not None:
        regex += s.regex
    return list(s.lits)


def js_literals_py(src, regex=None):
    """Daftar (awal, akhir, kutip) isi literal string '...' dan "..." (komentar & regex dilewati). Isi regex /.../ dicatat ke
    daftar `regex` [(awal, akhir)] bila diberikan."""
    out, i, n, prev = [], 0, len(src), ""
    while i < n:
        c = src[i]
        if c == "/" and src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c in "\"'":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            if j < n and src[j] == c:
                out.append((i + 1, j, c))
            i, prev = j + 1, c
            continue
        if c == "`":
            j = i + 1
            while j < n and src[j] != "`":
                j += 2 if src[j] == "\\" else 1
            i, prev = j + 1, "`"
            continue
        if c == "/":
            tail = src[max(0, i - 8):i].rstrip()
            if prev == "" or prev in "(,=:[!&|?{};+-*%<>~^" or re.search(r"(return|typeof|case|in|of|else|do|void|delete|new|throw)$", tail):
                j, kelas = i + 1, False
                while j < n and src[j] != "\n":
                    ch = src[j]
                    if ch == "\\":
                        j += 2
                        continue
                    if ch == "[":
                        kelas = True
                    elif ch == "]":
                        kelas = False
                    elif ch == "/" and not kelas:
                        break
                    j += 1
                if regex is not None and src[j:j + 1] == "/":
                    regex.append((i + 1, j))
                i, prev = j + 1, "x"
                continue
        if not c.isspace():
            prev = c
        i += 1
    return out


ESC_JS = {"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\", "/": "/"}


def js_template(src):
    """Potongan teks di template literal (lihat js_template_py)."""
    s = js_sumber(src)
    return js_template_py(src) if s is None else list(s.templat)


def js_template_py(src, lit=None):
    """Potongan teks di template literal `...${...}...` -> [(awal, akhir)]. Bagian ${...} dilewati (kurung seimbang,
    string di dalamnya ikut dilewati); template bertag (String.raw`...`) dilewati karena aturan escape-nya lain.
    Dinomori terpisah (T0, T1, ...) supaya nomor literal '...'/"..." (S0, S1, ...) dari ekstrak lama tidak bergeser."""
    out, lit = [], js_literals_py(src) if lit is None else lit
    di_lit = sorted((a - 1, b + 1) for a, b, _ in lit)
    i, n, k = 0, len(src), 0
    while i < n:
        while k < len(di_lit) and di_lit[k][1] <= i:
            k += 1
        if k < len(di_lit) and di_lit[k][0] <= i < di_lit[k][1]:
            i = di_lit[k][1]
            continue
        c = src[i]
        if c == "/" and src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c != "`":
            i += 1
            continue
        sebelum = src[max(0, i - 12):i].rstrip()
        bertag = bool(re.search(r"[\w$)\]]$", sebelum)) and not re.search(
            r"(^|[^\w$])(return|typeof|case|in|of|else|do|void|delete|new|throw|yield|await)$", sebelum)
        j, awal, seg = i + 1, i + 1, []
        while j < n and src[j] != "`":
            if src[j] == "\\":
                j += 2
                continue
            if src.startswith("${", j):
                seg.append((awal, j))
                d, j = 1, j + 2
                while j < n and d:
                    ch = src[j]
                    if ch in "\"'`":
                        q, j = ch, j + 1
                        while j < n and src[j] != q:
                            j += 2 if src[j] == "\\" else 1
                    elif ch == "{":
                        d += 1
                    elif ch == "}":
                        d -= 1
                    j += 1
                awal = j
                continue
            j += 1
        if j < n:
            seg.append((awal, j))
            if not bertag:
                out += [(a, b) for a, b in seg if b > a]
        i = j + 1
    return out


def js_buka_tpl(raw):
    return re.sub(r"\\(.)", lambda m: {"`": "`", "$": "$", "{": "{"}.get(m.group(1)) or ESC_JS.get(m.group(1), m.group(0)), raw, flags=re.S)


def js_tutup_tpl(teks):
    t = teks.replace("\\", "\\\\").replace("\r", "").replace("`", "\\`").replace("${", "\\${")
    return t.replace("\n", "\\n")


def js_kerangka(src):
    """Isi file .js di luar semua literal string/template: harus sama sebelum dan sesudah inject."""
    rentang = sorted([(a, b) for a, b, _ in js_literals(src)] + js_template(src))
    out, pos = [], 0
    for a, b in rentang:
        out.append(src[pos:a])
        pos = b
    out.append(src[pos:])
    return "\x00".join(out)


def js_cek(teks):
    """Sintaks JavaScript sah? -> "" bila sah, "baris N: sebab" bila tidak, None bila tidak bisa dicek di perangkat ini.
    Inti Rust (pengurai oxc) jalan juga di HP; tanpa inti dipakai `node --check`."""
    h = pakai_inti("js_periksa", teks.lstrip("\ufeff"))
    if h is not None:
        return f"baris {h[0]}: {h[2]}"[:160] if h else ""
    h = js_cek_node(teks)
    return None if h is None else "" if h else "sintaks salah"


def js_cek_node(teks):
    """True/False hasil `node --check`; None bila node tidak ada (HP) atau gagal dijalankan."""
    node = shutil.which("node")
    if not node:
        return None
    import tempfile, subprocess
    fd, tmp = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(teks)
        return subprocess.run([node, "--check", tmp], capture_output=True, timeout=30).returncode == 0
    except Exception:
        return None
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def js_buka(raw):
    return re.sub(r"\\(.)", lambda m: ESC_JS.get(m.group(1), m.group(0)), raw, flags=re.S)


def js_tutup(teks, kutip):
    t = teks.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "")
    return t.replace(kutip, "\\" + kutip)


def layak_js(s, bahasa):
    t = s.strip()
    if not t or "\\" in t and not JP.search(t):
        return False
    if JP.search(t):
        return True
    if bahasa == "Jepang":
        return False
    # Inggris: minimal dua kata, bukan jalur file/kode
    if " " not in t or len(t) < 5 or not re.match(r"^[A-Z\"'\\(\[]?[A-Za-z]", t):
        return False
    if re.search(r"[{};=<>$]|\.\w{2,4}\b|/|_\w", t) and not re.search(r"\s[a-z]{2,}\s", t):
        return False
    return True


def plugins_js_baca(path):
    src = _baca(path, encoding="utf-8-sig")
    a, b = src.find("["), src.rfind("]")
    return src[:a], json.loads(src[a:b + 1]), src[b + 1:]


def plugins_js_daun(obj, path, hasil, nama, bahasa):
    if isinstance(obj, dict):
        for k, v in obj.items():
            plugins_js_daun(v, f"{path}/{str(k).translate(_JALUR_MASUK)}", hasil, nama, bahasa)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            plugins_js_daun(v, f"{path}/{i}", hasil, nama, bahasa)
    elif isinstance(obj, str):
        t = obj.strip()
        if t[:1] in "{[" and t[-1:] in "}]":
            try:
                plugins_js_daun(json.loads(t), path + "~", hasil, nama, bahasa)
                return
            except ValueError:
                pass
        if layak_js(obj, bahasa) and not re.search(r"\.(png|jpg|ogg|m4a|wav|js|json|webp)$", t, re.I):
            hasil.append(entri(nama, path, obj, "plugin"))


def mv_js_ekstrak(pr, bahasa, tinjau=None, aturan_plugin=()):
    """Parameter plugins.js & literal js/plugins/*.js. Dengan `tinjau`, hasilnya masuk tinjau.json (plugin_param / js_literal)."""
    hasil = []
    js = ci(pr.root, "js")
    if not js:
        return hasil
    aktif = None
    pj = ci(js, "plugins.js")
    if pj:
        try:
            _, arr, _ = plugins_js_baca(pr.cadangkan(pj))
            aktif = set()
            for idx, p in enumerate(arr):
                if p.get("status"):
                    aktif.add(p.get("name", "").lower())
                if p.get("status"):
                    if tinjau is None:
                        plugins_js_daun(p.get("parameters") or {}, f"{idx}", hasil, "js/plugins.js", bahasa)
                    else:
                        tmp = []
                        plugins_js_daun(p.get("parameters") or {}, f"{idx}", tmp, "js/plugins.js", bahasa)
                        for e in tmp:
                            if aturan_plugin and _cocok_plugin(aturan_plugin, p.get("name"), e["path"]):
                                e["dari_aturan"] = True
                                hasil.append(e)
                            else:
                                tinjau.append(_entri_tinjau(e["file"], e["path"], e["original"], "plugin_param", alasan="plugin:" + str(p.get("name", ""))))
        except Exception as e:
            print(f"[Peringatan] plugins.js gagal dibaca: {e}")
    folder = ci(js, "plugins")
    if folder:
        for f in sorted(os.listdir(folder)):
            if not f.lower().endswith(".js") or (aktif is not None and f[:-3].lower() not in aktif):
                continue
            p = os.path.join(folder, f)
            try:
                src = _baca(pr.cadangkan(p), encoding="utf-8-sig")
            except Exception:
                continue
            potongan = [(f"S{k}", js_buka(src[a:b])) for k, (a, b, q) in enumerate(js_literals(src))]
            potongan += [(f"T{k}", js_buka_tpl(src[a:b])) for k, (a, b) in enumerate(js_template(src))]
            for kode, t in potongan:
                if layak_js(t, bahasa):
                    if tinjau is None:
                        hasil.append(entri(pr.rel(p), kode, t, "js"))
                    else:
                        tinjau.append(_entri_tinjau(pr.rel(p), kode, t, "js_literal", alasan="js:" + f))
    return hasil


def plugins_js_terapkan(obj, tokens, tl):
    """Ganti daun pada path (mendukung JSON bersarang bertanda ~)."""
    cur = obj
    for idx, t in enumerate(tokens):
        akhir = idx == len(tokens) - 1
        if t.endswith("~"):
            n = len(t) - len(t.rstrip("~"))                 # "~~": string JSON di dalam string JSON
            t = t[:-n].translate(_JALUR_KELUAR)
            k = t if isinstance(cur, dict) else int(t)
            lapis = [cur[k]]
            for _ in range(n):
                lapis.append(json.loads(lapis[-1]))
            isi = plugins_js_terapkan(lapis[-1], tokens[idx + 1:], tl) if not akhir else tl
            for _ in range(n):
                isi = json.dumps(isi, ensure_ascii=False, separators=(",", ":"))
            cur[k] = isi
            return obj
        key = int(t) if isinstance(cur, list) else t.translate(_JALUR_KELUAR)
        if akhir:
            cur[key] = tl
        else:
            cur = cur[key]
    return obj


def _ambil_param(obj, tokens):
    """Nilai di jalur parameter (lihat plugins_js_terapkan)."""
    for t in tokens:
        n = len(t) - len(t.rstrip("~"))
        k = t[:len(t) - n]
        obj = obj[int(k) if isinstance(obj, list) else k.translate(_JALUR_KELUAR)]
        for _ in range(n):
            obj = json.loads(obj)
    return obj


def mv_js_inject(pr, daftar, lap, ikut=None, selaras=None):
    per_file = {}
    if (ikut or selaras) and ci(pr.root, "js") and ci(ci(pr.root, "js"), "plugins.js"):
        per_file["js/plugins.js"] = []
    for s in selaras or ():                                 # nama yang dicocokkan di kode plugin ikut terjemahannya
        for f in kunci_kode_mv(pr)["semua"].get(s, ()):
            per_file.setdefault(f, [])
    for e, tl in daftar:
        per_file.setdefault(e["file"], []).append((e, tl))
    for nama, lst in per_file.items():
        tujuan = os.path.join(pr.root, nama)
        sumber = pr.cadangkan(tujuan)
        if nama.endswith("plugins.js"):
            awal, arr, akhir = plugins_js_baca(sumber)
            for e, tl in lst:
                tok = e["path"].split("/")   # idx/key[~/sub...] ; ~ = JSON bersarang
                try:
                    plugins_js_terapkan(arr, [tok[0], "parameters"] + tok[1:], tl)
                    lap.dipakai += 1
                except Exception:
                    lap.lewati(e, "gagal menaruh di plugins.js")
            for jalur in sorted(pr.__dict__.get("_selaras_par") or ()) if selaras else ():
                tok = jalur.split("/")
                try:
                    lama = _ambil_param(arr, [tok[0], "parameters"] + tok[1:])
                    if str(lama).strip() in selaras:
                        plugins_js_terapkan(arr, [tok[0], "parameters"] + tok[1:], selaras[str(lama).strip()])
                except Exception:
                    catat_galat_diam()
            if ikut:                                        # nilai parameter yang persis nama barang ikut nama barunya
                for p in arr:
                    if p.get("status"):
                        bungkus_p = {"code": 357, "parameters": [0, 0, 0, p.get("parameters") or {}]}
                        mv_terapkan_ikut(bungkus_p, ikut)
                        p["parameters"] = bungkus_p["parameters"][3]
            isi = ",\n".join(json.dumps(p, ensure_ascii=False, separators=(",", ":")) for p in arr)
            with open(tujuan, "w", encoding="utf-8") as f:
                f.write(awal + "[\n" + isi + "\n]" + akhir)
        else:
            src = _baca(sumber, encoding="utf-8-sig")
            peta = {e["path"]: (e, tl) for e, tl in lst}
            ganti = []          # (awal, akhir, teks baru, entri)
            for k, (a, b, q) in enumerate(js_literals(src)):
                if f"S{k}" in peta:
                    e, tl = peta[f"S{k}"]
                    if js_buka(src[a:b]) == e["original"]:
                        ganti.append((a, b, js_tutup(tl, q), e))
                    else:
                        lap.lewati(e, "isi file .js berubah")
            for k, (a, b) in enumerate(js_template(src)):
                if f"T{k}" in peta:
                    e, tl = peta[f"T{k}"]
                    if js_buka_tpl(src[a:b]) == e["original"]:
                        ganti.append((a, b, js_tutup_tpl(tl), e))
                    else:
                        lap.lewati(e, "isi file .js berubah")
            if selaras:
                sudah = {a for a, *_ in ganti}
                aset, kunci = pr.__dict__.get("_selaras_aset") or (), kunci_kode_mv(pr)["file"].get(nama) or {}
                for k, (a, b, q) in enumerate(js_literals(src)):
                    t = js_nilai(src[a:b]) if a not in sudah and b - a <= 200 else None
                    if t in selaras and (t not in aset or k in kunci):
                        ganti.append((a, b, js_tutup(selaras[t], q), None))
            potong, pos = [], 0
            for a, b, t, _ in sorted(ganti, key=lambda x: x[0]):
                potong += [src[pos:a], t]
                pos = b
            potong.append(src[pos:])
            baru = "".join(potong)
            # pengaman: kode di luar teks harus tetap sama persis, dan sintaks JS harus tetap sah
            salah = ""
            if ganti and js_kerangka(baru) != js_kerangka(src):
                salah = "kode di luar teks ikut berubah"
            elif ganti:
                rusak = js_cek(baru)
                if rusak and not js_cek(src):
                    salah = f"sintaks JavaScript jadi tidak sah ({rusak})"
            if salah:
                for e in [x[3] for x in ganti if x[3]]:
                    lap.lewati(e, f"{nama}: {salah}; file dikembalikan ke asli")
                baru = src
                print(f"  [Peringatan] {nama}: {salah} setelah terjemahan dipasang; file dibiarkan asli.")
            else:
                lap.dipakai += sum(1 for x in ganti if x[3])
            with open(tujuan, "w", encoding="utf-8") as f:
                f.write(baru)


# ---------- file bahasa CSV (plugin Chimaki_Lang dan sejenisnya): dialog di event hanya kunci \T[kunci] ----------
# Kalimat aslinya ada di csv/<nama>.csv: kolom pertama kunci, lalu satu kolom per bahasa (tw, cn, en, ja ...).
# Terjemahan ditulis ke semua kolom bahasa, jadi game tampil berbahasa Indonesia apa pun bahasa yang dipilih pemain.
RE_KUNCI_LANG = re.compile(r"\\T\[[^\]\n]*\]", re.I)
LANG_CSV_KODE = {"Inggris": ("en",), "Jepang": ("ja", "jp"), "Korea": ("ko", "kr"), "Mandarin": ("cn", "tw", "zh", "sc", "tc"),
                 "Spanyol": ("es",)}
LANG_CSV_UMUM = ("tw", "cn", "zh", "sc", "tc", "en", "ja", "jp", "ko", "kr", "ru", "th", "es", "fr", "de", "vi", "id", "pt")


def _daftar_param(s):
    return [x.strip() for x in re.findall(r"""['"]([^'"]+)['"]""", str(s or "")) if x.strip()]


def info_lang_csv(pr):
    """Plugin bahasa CSV aktif (mis. utils/Chimaki_Lang) -> {plugin, langs, default, files[(nama, path)]} atau None."""
    js = ci(pr.root, "js")
    pj = ci(js, "plugins.js") if js else None
    if not pj:
        return None
    try:
        _, arr, _ = plugins_js_baca(pr.cadangkan(pj))
    except Exception:
        return None
    for p in arr:
        nama = str(p.get("name", ""))
        if not p.get("status") or not nama.split("/")[-1].lower().startswith("chimaki_lang"):
            continue
        par = p.get("parameters") or {}
        langs = [x.lower() for x in _daftar_param(par.get("allLang"))]
        nama_file = _daftar_param(par.get("loadfileName"))
        folder = ci(pr.root, "csv")
        files = []
        for n in nama_file:
            f = ci(folder, n + ".csv") if folder else None
            if f and os.path.isfile(f):
                files.append((n, f))
        if not files:
            return None
        return {"plugin": nama, "langs": langs, "default": str(par.get("defaultLang") or "").strip().lower(), "files": files}
    return None


def _baca_csv_lang(path):
    """-> (baris, info tulis) ; info = (bom, akhir_baris)."""
    import csv, io as _io
    raw = open(path, "rb").read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    teks = raw.decode("utf-8-sig")
    akhir = "\r\n" if "\r\n" in teks[:20000] else ("\r" if "\r" in teks[:20000] and "\n" not in teks[:20000] else "\n")
    return list(csv.reader(_io.StringIO(teks, newline=""))), (bom, akhir)


def _tulis_csv_lang(path, baris, info):
    import csv, io as _io
    bom, akhir = info
    buf = _io.StringIO(newline="")
    w = csv.writer(buf, lineterminator=akhir, quoting=csv.QUOTE_MINIMAL)
    w.writerows(baris)
    data = buf.getvalue().encode("utf-8")
    tulis_atomik(path, (b"\xef\xbb\xbf" if bom else b"") + data)


def _kolom_lang(header, info):
    """-> (kolom sumber, [semua kolom bahasa])"""
    kenal = set(info["langs"]) or set(LANG_CSV_UMUM)
    kol = [i for i, h in enumerate(header) if i > 0 and h.strip().lower() in kenal]
    if not kol:
        return None, []
    nama = {header[i].strip().lower(): i for i in kol}
    for k in LANG_CSV_KODE.get(SET.get("bahasa_sumber"), ()):
        if k in nama:
            return nama[k], kol
    if info["default"] in nama:
        return nama[info["default"]], kol
    return kol[0], kol


def mv_lang_csv_ekstrak(pr, info=None):
    info = info or info_lang_csv(pr)
    hasil = []
    if not info:
        return hasil
    for _, f in info["files"]:
        try:
            baris, _ = _baca_csv_lang(pr.cadangkan(f))
        except Exception as e:
            print(f"[SKIP] {pr.rel(f)}: {e}")
            continue
        if not baris:
            continue
        src, _ = _kolom_lang(baris[0], info)
        if src is None:
            print(f"  [Peringatan] {pr.rel(f)}: kolom bahasa tidak ditemukan, file dilewati.")
            continue
        for i, r in enumerate(baris[1:], 1):
            kunci = r[0].strip() if r else ""
            teks = r[src] if len(r) > src else ""
            if not kunci or not teks.strip() or not re.search(r"[^\W\d_]", teks):
                continue
            e = entri(pr.rel(f), f"r{i}", teks, "nama" if kunci.lower().startswith("name_") else "dialog")
            e["kunci"] = kunci
            e["grup"] = "File bahasa (csv)"
            hasil.append(e)
    if hasil:
        print(f"  {len(hasil)} teks dari file bahasa csv ({info['plugin']}).")
    return hasil


def mv_lang_csv_inject(pr, daftar, lap):
    info = info_lang_csv(pr) or {"langs": [], "default": ""}
    per_file = {}
    for e, tl in daftar:
        per_file.setdefault(e["file"], []).append((e, tl))
    for nama, lst in per_file.items():
        tujuan = os.path.join(pr.root, nama)
        try:
            baris, tulis = _baca_csv_lang(pr.cadangkan(tujuan))
        except Exception as x:
            for e, _ in lst:
                lap.lewati(e, f"{nama} gagal dibaca: {x}")
            continue
        src, kol = _kolom_lang(baris[0], info) if baris else (None, [])
        if src is not None and koma_ditiru("\n".join(r[src] for r in baris if len(r) > src)):
            lst = [(e, jaga_koma(e["original"], tl)) for e, tl in lst]
        for e, tl in lst:
            try:
                i = int(e["path"][1:])
                r = baris[i]
            except (ValueError, IndexError):
                lap.lewati(e, "baris csv tidak ditemukan")
                continue
            if src is None or len(r) <= src or r[src] != e["original"] or (r[0].strip() != e.get("kunci", r[0].strip())):
                lap.lewati(e, "isi file csv berubah")
                continue
            while len(r) <= max(kol):
                r.append("")
            for k in kol:
                r[k] = tl
            lap.dipakai += 1
        _tulis_csv_lang(tujuan, baris, tulis)


def hanya_kunci_lang(s):
    return isinstance(s, str) and bool(RE_KUNCI_LANG.search(s)) and not RE_KUNCI_LANG.sub("", s).strip()


# ---------- aturan ekstrak buatan pengguna (MV/MZ): notetag & parameter plugin; opsi ekstrak per game ----------
OPSI_EKSTRAK = {"komentar": True, "script": True, "plugin": True, "js": True, "notetag_umum": False}
KET_OPSI_EKSTRAK = {"komentar": "Komentar event (Comment)", "script": "Script call di event", "plugin": "Parameter plugin (plugins.js)",
                    "js": "Teks di file js/plugins/*.js", "notetag_umum": "Notetag berisi teks Jepang (<Tag:teks>) di database & event"}
_KIND_OPSI = {"komentar": "komentar", "script_manual": "script", "script_aman": "script", "plugin_param": "plugin", "js_literal": "js"}
NOTE_SEP = "@@"
RE_JALUR_ISI_MV = re.compile(r"/(script_lit|var_lit|cmd)/\d+")
RE_NOTE_UMUM = re.compile(r"<([^<>:\n/]{1,40}):\s*([^<>\n]+)>")
RE_NOTE_KODE = re.compile(r"^[\w\s,.:+\-*/%=()\[\]'\"!?]*$", re.A)


def file_aturan_ekstrak(pr):
    return os.path.join(pr.kerja, "aturan_ekstrak.txt")


def file_opsi_ekstrak(pr):
    return os.path.join(pr.kerja, "opsi_ekstrak.json")


def baca_opsi_ekstrak(pr):
    o = dict(OPSI_EKSTRAK)
    try:
        with open(file_opsi_ekstrak(pr), encoding="utf-8") as f:
            o.update({k: bool(v) for k, v in json.load(f).items() if k in OPSI_EKSTRAK})
    except (OSError, ValueError, AttributeError):
        pass
    return o


def simpan_opsi_ekstrak(pr, opsi):
    o = baca_opsi_ekstrak(pr)
    o.update({k: bool(v) for k, v in (opsi or {}).items() if k in OPSI_EKSTRAK})
    os.makedirs(pr.kerja, exist_ok=True)
    with open(file_opsi_ekstrak(pr), "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)
    return o


CONTOH_ATURAN = """# Aturan ambil teks tambahan (RPG Maker MV/MZ). Satu aturan per baris, '#' = catatan.
#   note: Help Description      -> isi <Help Description:...> atau <Help Description>...</Help Description> di kolom note
#   plugin: NamaPlugin.parameter -> parameter plugin itu diterjemahkan langsung (tidak perlu disetujui di Tinjau)
#   plugin: NamaPlugin.*         -> semua parameter teks plugin itu
# Jalankan Ambil teks lagi setelah mengubah aturan.
"""


def baca_aturan_ekstrak(pr):
    """-> {"note": [tag...], "plugin": [(plugin_lower, param_lower_or_*)...], "salah": [baris...]}"""
    a = {"note": [], "plugin": [], "salah": []}
    try:
        with open(file_aturan_ekstrak(pr), encoding="utf-8-sig") as f:
            baris = f.read().splitlines()
    except OSError:
        return a
    for b in baris:
        b = b.strip()
        if not b or b.startswith("#"):
            continue
        m = re.match(r"(note|notetag|plugin)\s*:\s*(.+)$", b, re.I)
        if not m:
            a["salah"].append(b)
            continue
        jenis, isi = m.group(1).lower(), m.group(2).strip()
        if jenis in ("note", "notetag"):
            isi = isi.strip("<>").rstrip(":").strip()
            if isi and "<" not in isi and ">" not in isi:
                a["note"].append(isi)
            else:
                a["salah"].append(b)
        else:
            if "." not in isi:
                a["salah"].append(b)
                continue
            pl, pa = isi.rsplit(".", 1)
            a["plugin"].append((pl.strip().lower(), pa.strip().lower() or "*"))
    return a


def periksa_aturan_ekstrak(teks):
    """Untuk aplikasi: -> (jumlah aturan sah, [baris salah])."""
    ok, salah = 0, []
    for b in (teks or "").splitlines():
        b = b.strip()
        if not b or b.startswith("#"):
            continue
        if re.match(r"(note|notetag)\s*:\s*[^<>]+$", b, re.I) or re.match(r"plugin\s*:\s*.+\..*$", b, re.I):
            ok += 1
        else:
            salah.append(b)
    return ok, salah


def _note_cocok(note, tag):
    """Semua isi notetag `tag` dalam urutan muncul -> [(awal, akhir, isi)]."""
    t = re.escape(tag)
    hasil = []
    for m in re.finditer(r"<" + t + r"\s*:\s*([^>\n]*)>", note, re.I):
        hasil.append((m.start(1), m.end(1), m.group(1)))
    for m in re.finditer(r"<" + t + r">\r?\n?(.*?)\r?\n?</" + t + r">", note, re.I | re.S):
        hasil.append((m.start(1), m.end(1), m.group(1)))
    return sorted(hasil)


def note_ekstrak(nama, base_path, note, tags, umum, kind="database"):
    """Entri dari notetag. Path: <base>/note@@Tag@@k."""
    out = []
    if not isinstance(note, str) or "<" not in note:
        return out
    for tag in tags:
        for k, (a, b, isi) in enumerate(_note_cocok(note, tag)):
            if isi.strip() and layak_teks(isi):
                out.append(entri(nama, f"{base_path}/note{NOTE_SEP}{tag}{NOTE_SEP}{k}", isi, kind))
    if umum:
        sudah = {t.lower() for t in tags}
        for tag in dict.fromkeys(m.group(1).strip() for m in RE_NOTE_UMUM.finditer(note)):
            if tag.lower() in sudah:
                continue
            sudah.add(tag.lower())
            for k, (a, b, isi) in enumerate(_note_cocok(note, tag)):
                if JP.search(isi) and not RE_NOTE_KODE.match(isi) and layak_teks(isi):
                    out.append(entri(nama, f"{base_path}/note{NOTE_SEP}{tag}{NOTE_SEP}{k}", isi, kind))
    return out


def note_ganti(note, tag, k, asli, tl):
    """Ganti isi notetag ke-k. -> note baru atau None bila tidak cocok lagi."""
    c = _note_cocok(note, tag)
    if k >= len(c) or c[k][2] != asli:
        return None
    a, b, isi = c[k]
    if "\n" not in isi:
        tl = tl.replace("\r", "").replace("\n", " ").replace(">", "＞").replace("<", "＜")
    tl = tl.replace("</", "<\u200b/")
    return note[:a] + tl + note[b:]


def mv_note_semua(nama, data, tags, umum):
    """Notetag dari file data MV/MZ: database (objek dengan note) & event peta."""
    out = []
    base = nama.lower()
    if isinstance(data, list):
        for i, o in enumerate(data):
            if isinstance(o, dict) and "note" in o:
                out += note_ekstrak(nama, str(i), o.get("note"), tags, umum)
    elif isinstance(data, dict) and re.fullmatch(r"map\d+\.json", base):
        if "note" in data:
            out += note_ekstrak(nama, "", data.get("note"), tags, umum, "sistem")
        for ei, ev in enumerate(data.get("events") or []):
            if isinstance(ev, dict):
                out += note_ekstrak(nama, f"events/{ei}", ev.get("note"), tags, umum)
    for nm, path, lst, judul in _mv_semua_daftar({nama: data}):
        for i, teks, _ in _mv_komentar(lst):
            es = note_ekstrak(nama, f"{path}/{i}", teks, tags, umum)
            for e in es:
                e["path"] = e["path"].replace("/note" + NOTE_SEP, "/comment" + NOTE_SEP)
            _beri_grup(es, judul)
            out += es
    for e in out:
        e["path"] = e["path"].lstrip("/")
        e["dari_aturan"] = True
    return out


def _mv_komentar(lst):
    """Komentar event yang memuat tag. -> [(indeks 108, teks gabungan, jumlah baris)]"""
    out, i = [], 0
    while i < len(lst or ()):
        c = lst[i]
        if isinstance(c, dict) and c.get("code") == 108:
            j, baris = i + 1, [str((c.get("parameters") or [""])[0])]
            while j < len(lst) and isinstance(lst[j], dict) and lst[j].get("code") == 408:
                baris.append(str((lst[j].get("parameters") or [""])[0]))
                j += 1
            if "<" in "".join(baris):
                out.append((i, "\n".join(baris), j - i))
            i = j
        else:
            i += 1
    return out


# ---------- notetag hasil terjemahan dicek dengan pola yang dicari plugin game ----------
_POLA_META = (r"<([^<>:]+)(:?)([^>]*)>", "g", "")          # DataManager.extractMetadata: mengisi item.meta


def pola_note_mv(pr):
    """Regex di plugin aktif yang mungkin membaca note -> [(pola, bendera, kata tag kecil atau "")]."""
    if "_pola_note" in pr.__dict__:
        return pr._pola_note
    out, js = {_POLA_META: 1}, ci(pr.root, "js")
    pj = ci(js, "plugins.js") if js else None
    try:
        aktif = [str(p.get("name", "")) for p in plugins_js_baca(pr.cadangkan(pj))[1] if p.get("status")] if pj else []
    except (OSError, ValueError, AttributeError):
        aktif = []
    for nm in aktif:
        try:
            p = _js_berkas_plugin(pr, nm)
            src = _baca(pr.cadangkan(p), encoding="utf-8-sig", errors="replace") if p else ""
        except OSError:
            continue
        if not re.search(r"\bnote\b", src):
            continue
        rx = []
        js_literals(src, rx)
        for a, b in rx:
            pola = src[a:b]
            if "<" in pola and len(pola) <= 400 and len(out) < 400:
                m = re.search(r"<\W{0,6}?([^\W\d_]\w+)", re.sub(r"\\.|\(\?.", " ", pola))
                out[pola, re.match(r"[a-z]*", src[b + 1:b + 9]).group(0), m.group(1).lower() if m and "|" not in pola else ""] = 1
    pr._pola_note = list(out)
    return pr._pola_note


def note_cek_plugin(pola_note, lama, baru, isi, tl):
    """Plugin masih membaca note ini sesudah isi tag `isi` diganti `tl`? -> "" bila ya (atau tidak bisa dicek), atau sebabnya.
    Tiap pola yang membaca tag ini di note asli harus tetap membacanya di note baru, bagian lain tetap sama, dan bagian
    yang diterjemahkan terbaca utuh."""
    inti = inti_rust()
    if inti is None or not inti.ada("js_regex"):
        return ""
    rendah, isi_, tl_, sisa = lama.lower(), isi.strip(), tl.strip(), lama.replace(isi, "\0")
    for pola, bendera, kata in pola_note:
        if kata and kata not in rendah or "\n" in isi and pola == _POLA_META[0]:
            continue
        daf = [(lama, baru)]
        if re.search(r"(?<!\[)\^|\$", pola) and lama.count("\n") == baru.count("\n"):       # plugin yang membaca baris demi baris
            daf += [(a, b) for a, b in zip(lama.split("\n"), baru.split("\n")) if a != b]
        for a, b in daf:
            try:
                x = [m for m in inti.js_regex(pola, bendera, a) if m[0] not in sisa]      # yang tidak menyentuh teks ini: abaikan
                y = [m for m in inti.js_regex(pola, bendera, b) if m[0] not in sisa] if x else []
            except ValueError:
                break
            if len(y) < len(x):
                return "plugin game tidak mengenali tag ini lagi dengan teks terjemahannya"
            for m, n in zip(x, y):
                for g, h in zip(m[1:], n[1:]):
                    if g == h:
                        continue
                    if g is None or h is None or g.strip() not in isi_ and isi_ not in g:
                        return "bagian lain di tag ini ikut terbaca berbeda oleh plugin game"
                    if g.strip() == isi_ and h.strip() != tl_:
                        return "plugin game hanya membaca sebagian teks terjemahannya"
                    if re.fullmatch(r"\s*[-+]?\d+(?:\.\d+)?%?\s*", g) or not h.strip():
                        return "angka atau isian di tag ini hilang dari terjemahan"
    return ""


def _note_tulis(note, tag, k, e, tl, cek_note):
    """-> (note baru, "") atau (None, sebab)."""
    baru = note_ganti(note, tag, k, e["original"], tl)
    if baru is None:
        return None, ""
    if cek_note:
        c = _note_cocok(baru, tag)
        sebab = note_cek_plugin(cek_note, note, baru, e["original"], c[k][2]) if k < len(c) else \
            "plugin game tidak mengenali tag ini lagi dengan teks terjemahannya"
        if sebab:
            return None, sebab
    return baru, ""


def mv_terapkan_note(data, e, tl, cek_note=None):
    """Inject entri notetag. -> True bila berhasil, atau sebabnya ("" = tag tidak ditemukan)."""
    path, tag, k = e["path"].split(NOTE_SEP)
    tok = [t for t in path.split("/")[:-1] if t != ""]
    if path.endswith("/comment"):                           # tag di komentar event: jumlah barisnya dipertahankan
        lst, i = resolve(data, tok[:-1]), int(tok[-1])
        isi = next((x for x in _mv_komentar(lst) if x[0] == i), None)
        baru, sebab = _note_tulis(isi[1], tag, int(k), e, tl, cek_note) if isi else (None, "")
        if baru is None:
            return sebab
        br = baru.split("\n")
        br = br[:isi[2] - 1] + [" ".join(br[isi[2] - 1:])] if len(br) > isi[2] else br + [""] * (isi[2] - len(br))
        for x, y in zip(lst[i:i + isi[2]], br):
            x.setdefault("parameters", [""])[0] = y
        return True
    induk = resolve(data, tok) if tok else data
    baru, sebab = _note_tulis(induk.get("note") or "", tag, int(k), e, tl, cek_note)
    if baru is None:
        return sebab
    induk["note"] = baru
    return True


def _cocok_plugin(aturan, nama_plugin, path):
    tok = path.split("/")
    pa = tok[1].rstrip("~").lower() if len(tok) > 1 else ""
    pl = (nama_plugin or "").lower()
    return any(pl == a and (b == "*" or b == pa) for a, b in aturan)



def mv_catat_gagal(pr, p, nama, ex):
    """File data yang tidak bisa dibaca: terkunci, hanya terkompres, atau rusak/terpotong. File lain tetap diproses."""
    bagian = "dialog dan pilihan di peta itu" if re.match(r"(?i)map\d", nama) else "teks di " + nama
    try:
        b = contoh_berkas(p)
        jenis, ket = nilai_tak_dikenal(b[:64], b)
    except OSError:
        jenis, ket = "lain", ""
    awal = b.lstrip(b"\xef\xbb\xbf \r\n\t")[:1] if jenis != "lain" or ket else b""
    if jenis == "teks" and awal not in (b"{", b"[") and re.fullmatch(rb"[A-Za-z0-9+/=\r\n_-]{200,}", b[:4000].strip()):
        catat_tak_terbaca(pr, nama, "terkunci", "isinya deretan huruf acak (data disandikan pembuat game), bukan JSON biasa", bagian)
    elif jenis == "terkunci":
        catat_tak_terbaca(pr, nama, "terkunci", ket, bagian)
    elif jenis == "kompres":
        catat_tak_terbaca(pr, nama, "kompres", ket, bagian)
    else:
        catat_tak_terbaca(pr, nama, "rusak", "isi JSON-nya terpotong atau tidak sah" if awal in (b"{", b"[") else f"bukan JSON yang sah ({ex.__class__.__name__})", bagian)


def mv_ekstrak(pr):
    data_dir = ci(pr.root, "data")
    entries = []
    tinjau = [] if SET.get("ekstrak_tinjau", True) else None
    aturan, opsi = baca_aturan_ekstrak(pr), baca_opsi_ekstrak(pr)
    aturan["note"] = list(dict.fromkeys(aturan["note"] + list(SET.get("asisten_note_tag") or [])))
    PENANDA_GAME["kenal"] = penanda_kenal(pr)
    lewati = rgss_lewati()
    if lewati:
        print("  File sensitif dilewati: " + ", ".join(sorted(lewati)) + "  (ubah di Pengaturan no. 14)")
    semua = {}
    for nama in mv_urutan_file(data_dir):
        if file_dilewati(nama):
            continue
        p = os.path.join(data_dir, nama)
        try:
            data = semua[nama] = baca_json(pr.cadangkan(p))
            entries += mv_ekstrak_obj(nama, data, nama_saja(nama), tinjau)
            if aturan["note"] or opsi["notetag_umum"]:
                entries += mv_note_semua(nama, data, aturan["note"], opsi["notetag_umum"])
        except Exception as e:
            semua.pop(nama, None)
            mv_catat_gagal(pr, p, nama, e)
    info_csv = info_lang_csv(pr)
    if info_csv:
        n0 = len(entries)
        entries = [e for e in entries if not hanya_kunci_lang(e.get("original"))]
        if n0 - len(entries):
            print(f"  {n0 - len(entries)} baris event hanya berisi kunci \\T[...]; kalimatnya diambil dari file bahasa csv.")
        entries += mv_lang_csv_ekstrak(pr, info_csv)
    if SET["sertakan_js"]:
        entries += mv_js_ekstrak(pr, deteksi_bahasa(entries), tinjau, aturan["plugin"])
    if SET.get("mv_pilah_lokal", True):                     # skrip event, perintah plugin, parameter plugin, kode plugin yang jelas tampil
        ada = {(e["file"], e["path"]) for e in entries}
        lokal = mv_isi_event(semua, ada, pr)
        if SET["sertakan_js"]:
            lokal += [e for e in mv_isi_plugin(pr) if (e["file"], e["path"]) not in ada]
        if lokal:
            print(f"  {len(lokal)} teks tampil dari plugin dan skrip event.")
            entries += lokal
            if tinjau is not None:
                ambil = {(e["file"], e["path"]) for e in lokal}
                isi_lokal = {(e["file"], e["path"].split("/script_lit")[0].split("/cmd/")[0].split("/var_lit")[0]): set() for e in lokal}
                for e in lokal:
                    isi_lokal[(e["file"], e["path"].split("/script_lit")[0].split("/cmd/")[0].split("/var_lit")[0])].add(e["original"])

                def sisa(e):
                    if (e["file"], e["path"]) in ambil:
                        return False
                    d = isi_lokal.get((e["file"], re.sub(r"/(script|script_aman/\d+|plugin_cmd)$", "", e["path"])))
                    if not d:
                        return True
                    if e["kind"] == "script_aman":
                        return e["original"] not in d
                    t = e["original"]
                    for x in sorted(d, key=len, reverse=True):
                        t = t.replace(x, "").replace(js_tutup(x, '"'), "").replace(js_tutup(x, "'"), "")
                    return _string_ber_jp(t)
                tinjau[:] = [e for e in tinjau if sisa(e)]
    entries = penanda_saring(entries, tinjau, PENANDA_GAME["kenal"])
    entries = kunci_saring_mv(pr, entries, tinjau, semua)
    if tinjau is not None:
        n0 = len(tinjau)
        tinjau[:] = [e for e in tinjau if opsi.get(_KIND_OPSI.get(e.get("kind"), ""), True)]
        if n0 - len(tinjau):
            print(f"  {n0 - len(tinjau)} teks berisiko tidak diambil (opsi ekstrak game ini).")
    n_at = sum(1 for e in entries if e.get("dari_aturan"))
    if n_at:
        print(f"  {n_at} teks dari aturan ekstrak/notetag.")
    if aturan["salah"]:
        print("  [Peringatan] Aturan ekstrak tidak dikenali: " + "; ".join(aturan["salah"][:5]))
    pr.tinjau_baru = tinjau            # ditulis (dengan restore boleh/terjemahan lama) oleh aksi_ekstrak
    return entries


def mv_inject(pr, entries, lap):
    data_dir = ci(pr.root, "data")
    MV_BUNGKUS_PLUGIN["nama"] = "" if SET.get("mode_bungkus", "otomatis") == "tetap" else mv_plugin_wordwrap(pr)
    if MV_BUNGKUS_PLUGIN["nama"]:
        print(f"  Plugin {MV_BUNGKUS_PLUGIN['nama']} sudah membungkus baris dialog; terjemahan tidak dibungkus atau dipecah lagi.")
    per_file = {}
    js_daftar, csv_daftar = [], []
    # file sensitif: kembalikan ke asli (bila pernah disuntik versi lama) dan jangan disentuh lagi
    for n in mv_urutan_file(data_dir):
        if file_dilewati(n):
            tujuan = os.path.join(data_dir, n)
            asli = pr._dest(tujuan)
            if os.path.exists(asli):
                shutil.copy2(asli, tujuan)
    for e in penanda_siapkan(pr, list(entries) + tinjau_siap_inject(pr, KODE_RPGM, lap), lap):
        if not e["file"].startswith("js") and file_dilewati(e["file"]):
            continue
        tl = terjemahan_valid(e, KODE_RPGM, lap)
        if tl is None:
            continue
        tl = rapikan_pesan_tempel(e, tl)
        if e["file"].startswith("js"):
            js_daftar.append((e, tl))
        elif e["file"].lower().startswith("csv/"):
            csv_daftar.append((e, tl))
        else:
            per_file.setdefault(e["file"], []).append((e, tl))
    per_file, js_daftar, selaras = kunci_selaras(pr, per_file, js_daftar, lap)
    ikut, batal = peta_ikut([x for lst in per_file.values() for x in lst if x[0].get("ikut")], lap)
    per_file = {k: [x for x in v if id(x[0]) not in batal] for k, v in per_file.items()}
    ket_selaras = {"semua": kunci_kode_mv(pr)["semua"], "arg": set()}
    if ikut or selaras:                                     # rujukan ke nama barang bisa ada di file mana pun
        if selaras:
            orang = {e["original"].strip() for lst in per_file.values() for e, _ in lst if e.get("kind") == "nama"}
            ket_selaras["arg"] = arg_kunci_berkas(pr, orang)
        for nama in [n for n, _ in _isi_mentah(pr)]:
            if not file_dilewati(nama):
                per_file.setdefault(nama, [])
    for nama, lst in per_file.items():
        tujuan = os.path.join(data_dir, nama)
        try:
            data = baca_json(pr.cadangkan(tujuan))
        except ValueError:
            continue                                        # terkunci/rusak: dibiarkan
        isi = [x for x in lst if RE_JALUR_ISI_MV.search(x[0]["path"])]
        if isi:                                             # jumlah perintah tidak berubah, jadi dikerjakan sebelum kotak dialog dipecah
            mv_terapkan_isi(data, isi, lap)
            lst = [x for x in lst if not RE_JALUR_ISI_MV.search(x[0]["path"])]
        mv_terapkan(data, lst, lap, pola_note_mv(pr) if any(NOTE_SEP in e["path"] for e, _ in lst) else None)
        n_ikut = mv_terapkan_ikut(data, ikut) if ikut else 0
        n_ikut += selaras_data(data, nama, selaras, ket_selaras) if selaras else 0
        if (ikut or selaras) and not n_ikut and not lst and not isi:
            if os.path.exists(pr._dest(tujuan)):
                shutil.copy2(pr._dest(tujuan), tujuan)
            continue
        simpan_json(tujuan, data, rapat=True)
    if js_daftar or ikut or selaras:
        mv_js_inject(pr, js_daftar, lap, ikut, selaras)
    if csv_daftar:
        mv_lang_csv_inject(pr, csv_daftar, lap)
    return len(per_file) + len({e["file"] for e, _ in js_daftar}) + len({e["file"] for e, _ in csv_daftar})


