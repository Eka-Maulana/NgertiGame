# Bagian dari penerjemah.py (menu_ringan_apk). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# APK dari game PC (RPG Maker MV/MZ, TyranoScript): MENU GAME opsional di dalam game (dulu "menu ringan" dan
# "menu cheat" terpisah; sejak 1.3.7 satu menu). Isinya: buka galeri, tambah gold, tampilan FPS, batas FPS, cheat
# (MV/MZ, bila apk_cheat: god mode, tembus tembok, pulihkan party, +10 level) dan pintasan Atur kontroler.
# Tersembunyi di balik tombol kecil berlogo NgertiGame (ketuk = buka, tahan = pindahkan), mati secara bawaan (pengaturan apk_menu_ringan; apk_cheat
# ikut menyalakan menu). Tidak bergantung pada gamepad virtual.
#   - MV/MZ: galeri = daftar milik plugin galerinya sendiri (RecollectionMode/MZ, DarkPlasma_Memories, MOG_PictureGallery,
#            kz_CGallery, atau switch di parameter/berkas data plugin galeri lain). Tanpa plugin: switch yang diperiksa peta
#            ruang galeri dan switch bernama galeri/CG/回想 yang memang dinyalakan game (atau nomor switch manual);
#            gold = $gameParty.gainGold; batas FPS: MZ lewat PIXI ticker.maxFPS, MV lewat SceneManager.requestUpdate.
#   - TyranoScript: galeri CG = nilai yang ditulis tag [cg] milik engine game itu sendiri (dibaca dari tyrano/*.js),
#            untuk semua gambar yang muncul di tag [cg storage=...] skenario. Tidak ada gold & batas FPS.
# ==========================================================

# Nama switch yang dianggap penanda galeri. Sengaja sempit: switch cerita yang ikut menyala bisa merusak alur.
POLA_SWITCH_GALERI = re.compile(
    r"回想|ギャラリー|鑑賞|おまけ|アルバム|シーン(?:解放|開放|回想)|ｃｇ|(?<![a-z0-9])cg(?![a-z])|"
    r"gallery|galeri|recollect|replay|album|memor(?:y|ies)[ _-]?(?:room|mode)|scene[ _-]?(?:unlock|open|gallery)|"
    r"h[ _-]?scene", re.I)
# Nama yang bukan tanda "adegan ini terbuka": judul bagian di daftar switch (回想↓, ---CG---), switch yang tidak boleh menyala
# (絶対ONにならん, 使わない, OFF固定), dan tanda sementara (回想中 = adegan sedang diputar ulang).
POLA_SWITCH_BUKAN_GALERI = re.compile(
    r"^\s*[↓↑→←⇓⇑▼▲▽△■□◆◇●○★☆─━―ー=＝*＊#\-_~〜]{2,}|[↓↑→←⇓⇑▼▲▽△]\s*$|^\s*[↓↑→←⇓⇑▼▲▽△]|[─━―=＝*＊\-]{3,}\s*$|"
    r"絶対.{0,8}(?:なら|しない|するな|禁止)|(?:ON|オン)に(?:しない|なら|するな)|(?:OFF|オフ)(?:固定|のまま)|使わない|使用(?:しない|禁止|不可)|"
    r"未使用|不使用|没(?:$|[^入頭])|unused|do ?n[o']t|never|always ?off|dummy|ダミー|"
    r"(?:回想|鑑賞|ギャラリー|アルバム|シーン|モード)(?:モード)?(?:再生)?中|再生中|閲覧中|(?:is|now|in)[ _-]?(?:replay|recollect|gallery|playing)", re.I)
BATAS_SWITCH_GALERI = 2000
FPS_PILIHAN = (0, 60, 30)               # 0 = ikut layar


def urai_nomor_switch(teks, maks=BATAS_SWITCH_GALERI):
    """'21-40, 55' -> [21, ..., 40, 55]. Nomor < 1 atau > 9999 dan sisa setelah 'maks' nomor diabaikan."""
    hasil = []
    for bagian in re.split(r"[,\s;]+", str(teks or "").strip()):
        m = re.fullmatch(r"(\d{1,4})(?:-(\d{1,4}))?", bagian)
        if not m:
            continue
        a = int(m.group(1))
        b = int(m.group(2) or a)
        if a > b:
            a, b = b, a
        for i in range(max(1, a), min(b, 9999) + 1):
            if i not in hasil:
                hasil.append(i)
            if len(hasil) >= maks:
                return hasil
    return hasil


def _cari_jalur(root, *bagian):
    """Berkas/folder di bawah root tanpa peduli huruf besar-kecil per segmen."""
    p = root
    for b in bagian:
        p = ci(p, b) if p else None
    return p


def switch_galeri_mv(root):
    """data/System.json -> [(nomor, nama)] switch yang namanya cocok POLA_SWITCH_GALERI."""
    p = _cari_jalur(root, "data", "System.json")
    if not p or not os.path.isfile(p):
        return []
    try:
        with open(p, "r", encoding="utf-8-sig") as f:
            nama = json.load(f).get("switches") or []
    except (OSError, ValueError, AttributeError):
        return []
    hasil = []
    for i, n in enumerate(nama):
        if i and isinstance(n, str) and n.strip() and POLA_SWITCH_GALERI.search(n):
            hasil.append((i, n.strip()))
    return hasil[:BATAS_SWITCH_GALERI]


# Plugin galeri MV/MZ (galeri CG/回想 di layar judul) biasanya membuka gambar dari switch yang ditulis di parameternya
# (mis. "Switch ID": "12", daftar struct berisi switch), atau di dalam berkas plugin (RecollectionMode: switch_id: 12).
_RE_KUNCI_SWITCH = re.compile(r"switch|スイッチ|^sw(?:_?id)?$|_sw$|sw_?id", re.I)
_RE_KUNCI_BUKAN = re.compile(r"hide|hidden|disable|非表示|無効|禁止|(?<!un)lock(?!ed)|off\b|menu|command|title|visible|show", re.I)
_RE_SWITCH_DI_JS = re.compile(r"""["']?switch_?id["']?\s*:\s*["']?(\d{1,4})(?!\d)""", re.I)


def _nomor_switch_param(nilai, kunci_switch, hasil, dalam=0):
    if dalam > 6 or len(hasil) >= BATAS_SWITCH_GALERI:
        return
    if isinstance(nilai, str):
        t = nilai.strip()
        if t[:1] in "[{":
            try:
                _nomor_switch_param(json.loads(t), kunci_switch, hasil, dalam + 1)
            except ValueError:
                pass
            return
        if kunci_switch and re.fullmatch(r"\d{1,4}", t) and 0 < int(t) <= 9999 and int(t) not in hasil:
            hasil.append(int(t))
    elif isinstance(nilai, (int, float)) and not isinstance(nilai, bool):
        if kunci_switch and 0 < int(nilai) <= 9999 and int(nilai) == nilai and int(nilai) not in hasil:
            hasil.append(int(nilai))
    elif isinstance(nilai, list):
        for v in nilai:
            _nomor_switch_param(v, kunci_switch, hasil, dalam + 1)
    elif isinstance(nilai, dict):
        for k, v in nilai.items():
            k = str(k)
            if _RE_KUNCI_BUKAN.search(k):
                continue
            _nomor_switch_param(v, kunci_switch or bool(_RE_KUNCI_SWITCH.search(k)), hasil, dalam + 1)


def daftar_plugin_mv(root):
    """js/plugins.js -> daftar plugin aktif [{name, status, description, parameters}]."""
    p = _cari_jalur(root, "js", "plugins.js")
    if not p or not os.path.isfile(p):
        return []
    try:
        with open(p, "rb") as f:
            t = f.read().decode("utf-8-sig", "replace")
        a, b = t.find("["), t.rfind("]")
        data = json.loads(t[a:b + 1]) if 0 <= a < b else []
    except (OSError, ValueError):
        return []
    return [x for x in data if isinstance(x, dict) and x.get("status") and isinstance(x.get("name"), str)]


def _baca_json_longgar(p, maks=8 * 1048576):
    """Berkas JSON game -> objek, atau None bila tidak ada, terkunci, atau rusak."""
    try:
        if not p or not os.path.isfile(p) or os.path.getsize(p) > maks:
            return None
        with open(p, "rb") as f:
            return json.loads(f.read().decode("utf-8-sig"))
    except (OSError, ValueError):
        return None


def _kode_plugin_mv(root, nama):
    f = _cari_jalur(root, "js", "plugins", *(nama + ".js").replace("\\", "/").split("/"))
    try:
        if f and os.path.isfile(f) and os.path.getsize(f) <= 2 * 1048576:
            with open(f, "rb") as fh:
                return fh.read().decode("utf-8", "replace")
    except OSError:
        pass
    return ""


def _berkas_data_plugin(root, nilai, dalam=0):
    """Berkas .json yang ditunjuk parameter plugin (mis. RecollectionModeMZData.json di img/system). -> [objek]"""
    out = []
    if isinstance(nilai, dict):
        nilai = list(nilai.values())
    if isinstance(nilai, list):
        for v in nilai:
            out += _berkas_data_plugin(root, v, dalam + 1) if dalam < 6 else []
    elif isinstance(nilai, str):
        t = nilai.strip()
        if t[:1] in "[{":
            try:
                return _berkas_data_plugin(root, json.loads(t), dalam + 1) if dalam < 6 else []
            except ValueError:
                return []
        if re.fullmatch(r"[^\n:*?\"<>|]{1,120}\.json", t, re.I) and ".." not in t:
            bagian = [x for x in t.replace("\\", "/").split("/") if x]
            for awal in ((), ("data",), ("img", "system"), ("js",), ("js", "plugins")):
                d = _baca_json_longgar(_cari_jalur(root, *awal, *bagian))
                if d is not None:
                    return [d]
    return out


def _switch_entri(data, kunci=("switch_id", "switchId", "switch")):
    """Nomor switch per adegan di data plugin galeri: daftar atau kamus berisi {"title", ..., "switch_id": 12}."""
    out = []
    for e in (data.values() if isinstance(data, dict) else data if isinstance(data, list) else ()):
        for k in kunci:
            v = e.get(k) if isinstance(e, dict) else None
            if isinstance(v, (int, str)) and not isinstance(v, bool) and re.fullmatch(r"\d{1,4}", str(v).strip()) and int(v) > 0:
                if int(v) not in out:
                    out.append(int(v))
                break
    return out


def plugin_galeri_mv(root):
    """Plugin galeri yang aktif dan daftar miliknya sendiri. -> {
      "reko": [switch]   RecollectionMode.js / RecollectionModeMZ (rinne_grid): dibuka langsung di daftar plugin itu
      "memori": [switch] DarkPlasma_Memories (data/Memories.json)
      "mog": jumlah      MOG_PictureGallery (gambar di $gameSystem._picgl_data)
      "kz": True         kz_CGallery (gambar di $gameSystem._galleryFlags)
      "switch": [nomor]  plugin galeri lain: switch di parameter, berkas data, atau kode pluginnya
      "nama": [plugin]}"""
    g = {"switch": [], "nama": []}
    for pl in daftar_plugin_mv(root):
        n, d, par = pl["name"], str(pl.get("description") or ""), pl.get("parameters") or {}
        kode = _kode_plugin_mv(root, n)
        if "rngdRecollectionModeMZSettings" in kode or not kode and n == "RecollectionModeMZ":
            if "recoCgSettingList" in par:                 # plugin utamanya, bukan tambalan yang ikut memakai variabelnya
                g["reko"] = [i for x in _berkas_data_plugin(root, par.get("recoCgSettingList")) for i in _switch_entri(x)]
                g["nama"].append(n)
            continue
        if "rngd_recollection_mode_settings" in kode:
            if re.search(r"rec_cg_set[\"']?\s*:", kode):
                g["reko"] = list(dict.fromkeys(int(m.group(1)) for m in _RE_SWITCH_DI_JS.finditer(kode) if int(m.group(1)) > 0))
                g["nama"].append(n)
            continue
        if "MemoriesManager" in kode:
            if "$dataMemories" in kode:
                x = _baca_json_longgar(_cari_jalur(root, "data", "Memories.json")) or {}
                g["memori"] = list(dict.fromkeys(i for k in ("scenes", "cgs", "tags") for i in _switch_entri(x.get(k) if isinstance(x, dict) else None)))
                g["nama"].append(n)
            continue
        if "_picgl_data" in kode:
            m = re.search(r"\d+", str(par.get("Number of Pictures") or ""))
            g["mog"] = int(m.group(0)) if m else 3
            g["nama"].append(n)
            continue
        if "_galleryFlags" in kode and "setGalleryFlag" in kode:
            g["kz"] = True
            g["nama"].append(n)
            continue
        if not (POLA_SWITCH_GALERI.search(n) or POLA_SWITCH_GALERI.search(d)):
            continue
        awal = len(g["switch"])
        _nomor_switch_param(par, False, g["switch"])
        for x in _berkas_data_plugin(root, par):
            _nomor_switch_param(x, False, g["switch"])
        for m in _RE_SWITCH_DI_JS.finditer(kode):
            i = int(m.group(1))
            if 0 < i <= 9999 and i not in g["switch"]:
                g["switch"].append(i)
        if len(g["switch"]) > awal:
            g["nama"].append(n)
    g["switch"] = g["switch"][:BATAS_SWITCH_GALERI]
    return g


def switch_galeri_plugin_mv(root):
    """Switch galeri dari parameter/berkas plugin galeri MV/MZ yang aktif. -> ([nomor], [nama plugin])."""
    g = plugin_galeri_mv(root)
    return list(dict.fromkeys(g["switch"] + (g.get("reko") or []) + (g.get("memori") or []))), g["nama"]


# ---------- bukti dari event game: switch mana yang dinyalakan, dimatikan, dan diperiksa ----------
_RE_SV_SET = re.compile(r"\$gameSwitches\s*\.\s*setValue\s*\(\s*(?:(\d{1,4})|([^,()\s][^,]*?))\s*,\s*(true|false|!0|!1)?")
_RE_SV_BACA = re.compile(r"\$gameSwitches\s*\.\s*value\s*\(\s*(\d{1,4})\s*\)|(?<![\w$.])s\[(\d{1,4})\]")

_RE_VAR_BACA = re.compile(r"\$gameVariables\s*\.\s*value\s*\(\s*(\d{1,4})\s*\)|(?<![\w$.])v\[(\d{1,4})\]")
_RE_VAR_BANDING = re.compile(r"\s*(>=|>|={2,3})\s*(\d{1,8})(?![\d.])")


def pakai_switch_mv(root):
    """Semua event game -> {"nyala", "mati", "baca", "ruang", "luar", "otomatis": set nomor switch, "dinamis": bool, "gambar_kz": {id: [selisih]}}.
    ruang = diperiksa di peta/event umum bernama galeri; luar = diperiksa di tempat lain; otomatis = syarat event yang langsung jalan."""
    h = {k: set() for k in ("nyala", "mati", "baca", "ruang", "luar", "otomatis")}
    h["dinamis"], h["gambar_kz"], h["ada_event"] = False, {}, False
    h["var_ruang"], h["var_luar"], h["var_diisi"] = {}, set(), set()     # {nomor: {(operator, nilai)}}, dipakai di luar, pernah diisi
    data = _cari_jalur(root, "data")
    if not data or not os.path.isdir(data):
        return h
    info = _baca_json_longgar(_cari_jalur(root, "data", "MapInfos.json")) or []
    peta_galeri = {int(m["id"]) for m in info if isinstance(m, dict) and str(m.get("id", "")).isdigit() and
                   (POLA_SWITCH_GALERI.search(str(m.get("name") or "")) or re.search(r"思い出|メモリー", str(m.get("name") or "")))}
    umum = _baca_json_longgar(_cari_jalur(root, "data", "CommonEvents.json"), 32 * 1048576)
    teks_umum = {c["id"]: _teks_event(c.get("list")) for c in umum if isinstance(c, dict) and isinstance(c.get("id"), int)} if isinstance(umum, list) else {}

    def baca_var(i, ruang, op=None, nilai=None):
        if isinstance(i, int) and 0 < i <= 9999:
            if ruang and op is not None and isinstance(nilai, int):
                h["var_ruang"].setdefault(i, set()).add((op, nilai))
            else:
                h["var_luar"].add(i)

    def baca(i, ruang):
        if isinstance(i, int) and 0 < i <= 9999:
            h["baca"].add(i)
            h["ruang" if ruang else "luar"].add(i)

    def skrip(t, ruang):
        for m in _RE_SV_SET.finditer(t):
            if m.group(1):
                h["mati" if m.group(3) in ("false", "!1") else "nyala"].add(int(m.group(1)))
            else:
                h["dinamis"] = True
        for m in _RE_SV_BACA.finditer(t):
            baca(int(m.group(1) or m.group(2)), ruang)
        for m in _RE_VAR_BACA.finditer(t):
            b = _RE_VAR_BANDING.match(t, m.end())       # mis. if(v[12]>=3) di pilihan
            baca_var(int(m.group(1) or m.group(2)), ruang, {">=": 1, ">": 3}.get(b.group(1), 0) if b else None, int(b.group(2)) if b else None)

    def perintah(lst, ruang):
        for c in lst or ():
            if not isinstance(c, dict):
                continue
            kode, p = c.get("code"), c.get("parameters") or []
            if kode:
                h["ada_event"] = True
            if kode == 121 and len(p) > 2 and isinstance(p[0], int) and isinstance(p[1], int):
                if p[2] == 0:
                    h["nyala"].update(range(max(1, p[0]), min(p[1], 9999) + 1))
                elif p[1] - p[0] < 5:                       # menghapus ratusan switch sekaligus = reset, bukan tanda sementara
                    h["mati"].update(range(max(1, p[0]), min(p[1], 9999) + 1))
            elif kode == 111 and len(p) > 1 and p[0] == 0:
                baca(p[1], ruang)
            elif kode == 111 and len(p) > 4 and p[0] == 1:
                baca_var(p[1], ruang, p[4] if p[2] == 0 else None, p[3])
                if p[2] != 0:
                    baca_var(p[3], ruang)
            elif kode == 122 and len(p) > 4 and isinstance(p[0], int) and isinstance(p[1], int):
                h["var_luar" if ruang else "var_diisi"].update(range(max(1, p[0]), min(p[1], 9999) + 1))
                if p[3] == 1:
                    baca_var(p[4], ruang)
            elif kode in (101, 401, 405) and p:
                for x in re.findall(r"\\[vV]\[(\d+)\]", " ".join(str(x) for x in p)):
                    baca_var(int(x), ruang)
            elif kode in (355, 655, 108, 408) and p and isinstance(p[0], str) or kode == 111 and len(p) > 1 and p[0] == 12 and isinstance(p[1], str):
                skrip(p[1] if kode == 111 else p[0], ruang)
            elif kode == 102 and p and isinstance(p[0], list):
                for t in p[0]:
                    skrip(str(t), ruang)
            elif kode == 356 and p and isinstance(p[0], str):
                a = p[0].split()
                if len(a) > 1 and a[1].isdigit():
                    s = h["gambar_kz"].setdefault(int(a[1]), []) if a[0] in ("enable_picture", "add_sabun", "add_sabun_single") else None
                    if s is not None and a[0] != "enable_picture" and len(a) > 2 and a[2].isdigit():
                        s += [x for x in (range(1, min(int(a[2]), 200) + 1) if a[0] == "add_sabun" else (int(a[2]),)) if x not in s]
    for f in sorted(os.listdir(data)):
        m = re.fullmatch(r"map(\d+)\.json", f.lower())
        if not m and f.lower() not in ("commonevents.json", "troops.json"):
            continue
        d = _baca_json_longgar(os.path.join(data, f), 32 * 1048576)
        if m and isinstance(d, dict):
            ruang = int(m.group(1)) in peta_galeri or bool(POLA_SWITCH_GALERI.search(str(d.get("displayName") or ""))) or bentuk_ruang_galeri(d, teks_umum)
            for ev in d.get("events") or ():
                for pg in (ev or {}).get("pages") or ():
                    k = pg.get("conditions") or {}
                    syarat = [k.get(f"switch{x}Id") for x in (1, 2) if k.get(f"switch{x}Valid")]
                    for i in syarat:
                        baca(i, ruang)
                    if k.get("variableValid"):
                        baca_var(k.get("variableId"), ruang, 1, k.get("variableValue"))
                    if pg.get("trigger") == 3 or pg.get("trigger") == 4 and not ruang:
                        h["otomatis"].update(i for i in syarat if isinstance(i, int))
                    perintah(pg.get("list"), ruang)
        elif isinstance(d, list):
            for ce in d:
                if not isinstance(ce, dict):
                    continue
                if ce.get("trigger") in (1, 2) and isinstance(ce.get("switchId"), int):
                    h["otomatis"].add(ce["switchId"])
                    baca(ce["switchId"], False)
                perintah(ce.get("list"), bool(POLA_SWITCH_GALERI.search(str(ce.get("name") or ""))))
                for pg in ce.get("pages") or ():
                    perintah(pg.get("list"), False)
    return h


def _teks_event(lst):
    """Kalimat dan pilihan yang tampil di satu daftar perintah event."""
    out = []
    for c in lst or ():
        p = c.get("parameters") if isinstance(c, dict) else None
        if p and c.get("code") in (401, 405) and isinstance(p[0], str):
            out.append(p[0])
        elif p and c.get("code") == 102 and isinstance(p[0], list):
            out += [str(x) for x in p[0]]
    return "\n".join(out)


# ajakan memutar ulang adegan, di game asli maupun yang sudah diterjemahkan
POLA_AJAKAN_ULANG = re.compile(
    r"回想|再生し|もう一度(?:見|み)|思い出(?:す|し|を)|振り返|回忆|回憶|回顾|回顧|重温|重溫|重播|再看一|회상|다시\s*(?:보|볼)|"
    r"re-?play|recollect|re-?watch|(?:view|watch|see|play)\b[^\n]{0,20}\b(?:scene|memory|event)|"
    r"(?:putar|tonton|lihat|mainkan)\s+(?:ulang|kembali)|(?:putar|tonton|lihat)\s+(?:adegan|kenangan)", re.I)
MIN_OBJEK_GALERI = 4


def bentuk_ruang_galeri(peta, teks_umum=None):
    """Ruang galeri dikenali dari bentuknya, apa pun nama petanya: sedikitnya 4 objek yang masing-masing diperiksa dengan
    switch/variabel berbeda dan menawarkan memutar ulang adegan (di event itu sendiri atau common event yang dipanggilnya).
    Ajakannya wajib ada: peta pindah cepat (tiap tujuan punya switch) bentuknya sama tetapi bukan galeri."""
    objek, syarat = 0, set()
    for ev in (peta or {}).get("events") or ():
        ada_syarat, teks, pilihan, putar = set(), [], False, False
        for pg in (ev or {}).get("pages") or ():
            k = pg.get("conditions") or {}
            ada_syarat |= {("s", k.get(f"switch{x}Id")) for x in (1, 2) if k.get(f"switch{x}Valid")}
            if k.get("variableValid"):
                ada_syarat.add(("v", k.get("variableId"), k.get("variableValue")))
            teks.append(_teks_event(pg.get("list")))
            for c in pg.get("list") or ():
                kode, p = (c.get("code"), c.get("parameters") or []) if isinstance(c, dict) else (0, [])
                if kode == 111 and len(p) > 1 and p[0] in (0, 1):
                    ada_syarat.add(("s", p[1]) if p[0] == 0 else ("v", p[1], p[3] if len(p) > 3 else None))
                elif kode == 117 and p:
                    teks.append((teks_umum or {}).get(p[0], ""))
                    putar = True
                elif kode in (201, 355, 231, 261, 356, 357):
                    putar = True
                elif kode == 102:
                    pilihan = True
        t = "\n".join(teks)
        if ada_syarat and putar and POLA_AJAKAN_ULANG.search(t) and (pilihan or "?" in t or "？" in t):
            objek += 1
            syarat |= ada_syarat
    return objek >= MIN_OBJEK_GALERI and len(syarat) >= MIN_OBJEK_GALERI


def variabel_ruang_galeri(pakai):
    """Variabel yang hanya diperiksa di ruang galeri dan diisi di permainan -> [[nomor, nilai, harus_sama]] supaya semua adegan terbuka."""
    out = []
    for i, cek in sorted(pakai["var_ruang"].items()):
        if i in pakai["var_luar"] or i not in pakai["var_diisi"]:
            continue
        minimal = [n + (op == 3) for op, n in cek if op in (1, 3)]          # 0 =, 1 >=, 2 <=, 3 >, 4 <, 5 !=
        sama = {n for op, n in cek if op == 0 and n}
        if minimal and not sama and not any(op in (2, 4) for op, _ in cek):
            out.append([i, max(minimal), False])
        elif len(sama) == 1 and not minimal:
            out.append([i, min(sama), True])
    return [x for x in out if 0 < x[1] <= 99999999]


def saring_switch_nama(ditemukan, pakai):
    """Switch bernama galeri yang boleh dinyalakan: bukan judul bagian/larangan/tanda sementara, dan (bila event game terbaca)
    memang pernah dinyalakan game serta tidak menjalankan event dengan sendirinya. -> [(nomor, nama)]"""
    out = []
    for i, n in ditemukan:
        if POLA_SWITCH_BUKAN_GALERI.search(n) or i in pakai["otomatis"] or i in pakai["mati"]:
            continue
        if pakai["ada_event"] and i not in pakai["nyala"] and not (pakai["dinamis"] and i in pakai["baca"]):
            continue
        out.append((i, n))
    return out


def switch_ruang_galeri(pakai, nama_switch):
    """Switch yang HANYA diperiksa di peta/event galeri dan dinyalakan di permainan: tanda adegan terbuka, apa pun namanya."""
    return sorted(i for i in (pakai["ruang"] & pakai["nyala"]) - pakai["luar"] - pakai["mati"] - pakai["otomatis"]
                  if not POLA_SWITCH_BUKAN_GALERI.search(nama_switch.get(i, "")))


def _nama_switch_mv(root):
    d = _baca_json_longgar(_cari_jalur(root, "data", "System.json"))
    return {i: str(n) for i, n in enumerate((d.get("switches") if isinstance(d, dict) else None) or []) if i and n}


def galeri_mv(root):
    """Data galeri MV/MZ. Daftar milik plugin galeri menang; tebakan dari nama switch hanya dipakai bila tidak ada plugin."""
    pg = plugin_galeri_mv(root)
    g = {k: pg[k] for k in ("reko", "memori", "mog") if k in pg}
    if pg.get("kz"):
        g["kz"] = [[i, s] for i, s in sorted(pakai_switch_mv(root)["gambar_kz"].items())]
    if pg["switch"]:
        g["switch"] = pg["switch"]
    g = {k: v for k, v in g.items() if v or k in ("reko", "memori")}
    if g:
        return dict(g, sumber="plugin", contoh=[], plugin=pg["nama"][:5])
    ditemukan, pakai = switch_galeri_mv(root), pakai_switch_mv(root)
    ditemukan = saring_switch_nama(ditemukan, pakai)
    nomor = [i for i, _ in ditemukan]
    ruang = [i for i in switch_ruang_galeri(pakai, _nama_switch_mv(root)) if i not in nomor]
    variabel = variabel_ruang_galeri(pakai)[:BATAS_SWITCH_GALERI]
    if not nomor and not ruang and not variabel:
        return None
    return dict({"switch": (nomor + ruang)[:BATAS_SWITCH_GALERI], "sumber": "+".join(x for x, ada in (("nama", nomor), ("ruang", ruang or variabel)) if ada),
                 "contoh": [n for _, n in ditemukan[:5]], "plugin": []}, **({"variabel": variabel} if variabel else {}))


_RE_TAG_CG = re.compile(r"""(?:\[|^[ \t]*@)[ \t]*cg[ \t]+[^\]\n]*?storage[ \t]*=[ \t]*(?:"([^"\n]+)"|'([^'\n]+)'|([^\s\]"']+))""",
                        re.I | re.M)
# Tag [cg] TyranoScript: dulu di engine (variable.sf.cg_view[pm.storage] = "on"), di proyek biasa makro di
# data/scenario/tyrano.ks (sf.cg_view[mp.storage] = "on"). Wadah & nilainya dibaca dari kode game itu sendiri.
_RE_TYRANO_CG_JS = re.compile(r"""(?:variable\.|(?<![\w.$]))sf\.([A-Za-z_$][\w$]*)\[\s*[pm]*\.storage\s*\]\s*=\s*("[^"\\\n]{0,20}"|'[^'\\\n]{0,20}'|true|1)""")
# [setreplay name= storage= target=]: sf.replay_view[mp.name] = {storage:mp.storage, target:mp.target}
_RE_TYRANO_REPLAY = re.compile(r"""(?:variable\.|(?<![\w.$]))sf\.([A-Za-z_$][\w$]*)\[\s*[pm]*\.name\s*\]\s*=\s*\{\s*["']?storage["']?\s*:\s*[pm]*\.storage\s*,\s*["']?target["']?\s*:\s*[pm]*\.target""")
_RE_TYRANO_TAG = re.compile(r"""(?:\[[ \t]*|^[ \t]*@)(cg|cg_image_button|setreplay)\b([^\]\n]*)""", re.I | re.M)
_RE_TYRANO_ATR = re.compile(r"""([\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'\]]+))""")


def _teks_ks_tyrano(root):
    """Isi semua skenario .ks -> [teks]"""
    out = []
    sc = _cari_jalur(root, "data", "scenario")
    if sc and os.path.isdir(sc):
        for akar, _ds, fs in os.walk(sc):
            for f in sorted(fs):
                if not f.lower().endswith(".ks"):
                    continue
                try:
                    with open(os.path.join(akar, f), "rb") as fh:
                        raw = fh.read()
                except OSError:
                    continue
                enc, bom = deteksi_enc(raw)
                out.append(raw[len(bom):].decode(enc, "replace"))
    return out


def _kode_engine_tyrano(root):
    dir_js = _cari_jalur(root, "tyrano")
    if dir_js and os.path.isdir(dir_js):
        for akar, _ds, fs in os.walk(dir_js):
            for f in sorted(fs):
                if not f.lower().endswith((".js", ".ks")):
                    continue
                p = os.path.join(akar, f)
                try:
                    if os.path.getsize(p) > 4 * 1048576:
                        continue
                    with open(p, "rb") as fh:
                        yield fh.read().decode("utf-8", "replace")
                except OSError:
                    continue


def cg_tyrano(root):
    """-> {"var": wadah sf, "nilai": nilai 'sudah dilihat', "cg": [storage], "replay": {"var", "isi": {nama: {storage, target}}}}
    (bagian yang ada saja) atau None bila tidak bisa dipastikan. Daftar CG dari tag [cg] dan tombol galerinya
    ([cg_image_button graphic="a.jpg,b.jpg"] terbuka menurut gambar pertamanya); replay dari tag [setreplay]."""
    import itertools
    ks, wadah, rep = _teks_ks_tyrano(root), None, None
    for t in itertools.chain(_kode_engine_tyrano(root), ks):
        m = None if wadah else _RE_TYRANO_CG_JS.search(t)
        if m:
            v = m.group(2)
            wadah = (m.group(1), v[1:-1] if v[0] in "\"'" else (True if v == "true" else 1))
        m = None if rep else _RE_TYRANO_REPLAY.search(t)
        if m:
            rep = m.group(1)
        if wadah and rep:
            break
    if not wadah and not rep:
        return None

    def tetap(x):                                          # &f.x / %mp = nilai dinamis, lewati
        return bool(x) and "&" not in x and "%" not in x
    cg, isi = [], {}
    for t in ks:
        for m in _RE_TYRANO_TAG.finditer(t):
            atr = {}
            for x in _RE_TYRANO_ATR.finditer(m.group(2)):
                atr[x.group(1).lower()] = (x.group(2) if x.group(2) is not None else x.group(3) if x.group(3) is not None else x.group(4)).strip()
            jenis = m.group(1).lower()
            if jenis == "setreplay":
                if rep and tetap(atr.get("name")) and tetap(atr.get("storage")) and (tetap(atr.get("target")) or not atr.get("target")):
                    isi.setdefault(atr["name"], {k: atr[k] for k in ("storage", "target") if atr.get(k)})
                continue
            s = atr.get("storage", "") if jenis == "cg" else atr.get("graphic", "").split(",")[0]
            if wadah and tetap(s) and s not in cg:
                cg.append(s)
    out = {"var": wadah[0], "nilai": wadah[1], "cg": cg[:5000]} if cg else {}
    if isi:
        out["replay"] = {"var": rep, "isi": dict(list(isi.items())[:2000])}
    return out or None


def flag_galeri_tyrano(root):
    """Flag sf galeri yang ditulis skenario/plugin game Tyrano sendiri ([eval exp="sf.cg01=1"], sf.kaisou_3 = true).
    -> {nama: nilai}."""
    teks = []
    d = _cari_jalur(root, "data")
    if d and os.path.isdir(d):
        for akar, _ds, fs in os.walk(d):
            for f in sorted(fs):
                low = f.lower()
                if not low.endswith((".ks", ".js")):
                    continue
                p = os.path.join(akar, f)
                try:
                    if os.path.getsize(p) > 4 * 1048576:
                        continue
                    with open(p, "rb") as fh:
                        raw = fh.read()
                except OSError:
                    continue
                enc, bom = deteksi_enc(raw)
                teks.append(raw[len(bom):].decode(enc, "replace"))
    return flag_sf_dari_teks(teks)


# TyranoBuilder: makro tb_cg / tb_replay (system/builder.ks) menulis sf.cg_id[id] = "on" dan sf.replay_id[id] = "on";
# tombol galeri/replay (tb_cg_image_button / tb_replay_image_button) terbuka bila id-nya ada di sana.
_RE_TB_ID = re.compile(r"""\[\s*tb_(cg|replay)(?:_image_button)?\b[^\]]*?\bid\s*=\s*(?:"([^"\n]+)"|'([^'\n]+)'|([^\s\]"']+))""", re.I)


def galeri_builder_tyrano(root):
    """-> {"cg_id": {id: "on"}, "replay_id": {id: "on"}} dari skenario TyranoBuilder, atau {} bila bukan."""
    teks = _teks_ks_tyrano(root)
    makro = next((t for t in teks if "sf.cg_id[mp.id]" in t or "sf.replay_id[mp.id]" in t), "")
    hasil = {}
    for jenis, wadah in (("cg", "cg_id"), ("replay", "replay_id")):
        if f"sf.{wadah}[mp.id]" not in makro:
            continue                                  # makro game ini lain: jangan menebak
        ids = {}
        for t in teks:
            for m in _RE_TB_ID.finditer(t):
                if m.group(1).lower() != jenis:
                    continue
                i = (m.group(2) or m.group(3) or m.group(4) or "").strip()
                if i and "&" not in i and "%" not in i:
                    ids[i] = "on"
        if ids:
            hasil[wadah] = dict(list(ids.items())[:2000])
    return hasil


def minta_switch_galeri(root):
    """Galeri tidak ketemu otomatis: tanya nomor switch-nya. Jawaban yang bukan nomor switch game ini ditanyakan lagi. -> teks atau ''"""
    nama = _baca_json_longgar(_cari_jalur(root, "data", "System.json"))
    nama = nama.get("switches") if isinstance(nama, dict) else None
    maks = len(nama) - 1 if isinstance(nama, list) and len(nama) > 1 else 9999
    awal = "Galeri tidak ditemukan di game ini. Lewati saja bila game ini tidak punya galeri atau kamu tidak tahu nomornya."
    while True:
        j = tanya(awal + " Nomor switch galeri (mis. 21-40,55) | Enter = lewati", "").strip()
        if not j:
            print("  Galeri dilewati: menu game dibuat tanpa tombol Buka galeri.")
            return ""
        nomor = [i for i in urai_nomor_switch(j) if i <= maks]
        if nomor:
            return ",".join(map(str, nomor))
        awal = f"\"{j[:20]}\" bukan nomor switch game ini" + (f" (hanya ada 1 sampai {maks})." if maks < 9999 else ".")


def galeri_web(root, engine, manual=""):
    """Data galeri untuk menu ringan. MV/MZ: {"switch": [..], "sumber": "nama"|"ruang"|"manual"} atau daftar plugin
    galerinya (lihat plugin_galeri_mv); Tyrano: cg_tyrano(); None bila tidak ada."""
    if engine in ("MV", "MZ"):
        nomor = urai_nomor_switch(manual)
        if nomor:
            return {"switch": nomor, "sumber": "manual"}
        return galeri_mv(root)
    if engine == "TYRANO":
        g = cg_tyrano(root) or {}
        sf = flag_galeri_tyrano(root)
        if sf:
            g["sf"] = sf
        peta = galeri_builder_tyrano(root)
        if peta:
            g["peta"] = peta
        return g or None
    return None


def konfigurasi_menu_ringan(opsi, engine, root):
    """Konfigurasi window.__OCG_MENU_CFG__ atau None bila menu ringan tidak dipakai."""
    opsi = opsi or {}
    rpgm = engine in ("MV", "MZ")
    cheat = rpgm and bool(opsi.get("cheat", SET.get("apk_cheat", False)))
    if not (opsi.get("menu_ringan", SET.get("apk_menu_ringan", False)) or cheat) or engine not in MESIN_WEB:
        return None
    try:
        batas = int(opsi.get("fps_batas", SET.get("apk_menu_fps_batas", 0)) or 0)
    except (TypeError, ValueError):
        batas = 0
    galeri = galeri_web(root, engine, opsi.get("galeri_switch", SET.get("apk_menu_galeri_switch", "")))
    cfg = {"engine": engine, "gold": rpgm, "fpsCap": rpgm, "cheat": cheat,
           "fpsAwal": bool(opsi.get("fps_tampil", SET.get("apk_menu_fps_tampil", False))),
           "capAwal": batas if rpgm and batas in FPS_PILIHAN else 0}
    if galeri:
        cfg["galeri"] = {k: v for k, v in galeri.items() if k not in ("contoh", "plugin")}
    return cfg


def blok_menu_ringan(cfg):
    """Sisipan index.html (sebelum </body>) untuk menu ringan."""
    return ("<!-- OCG_MENU -->\n<script id=\"ocg-menu-cfg\">window.__OCG_MENU_CFG__ = " +
            json.dumps(cfg, ensure_ascii=True).replace("</", "<\\/") +
            ";</script>\n<script type=\"text/javascript\" src=\"js/ocg_menu.js\"></script>\n<!-- /OCG_MENU -->\n").encode()


def ringkas_menu_ringan(cfg):
    """Satu baris ringkasan untuk log build."""
    if not cfg:
        return ""
    g = cfg.get("galeri") or {}
    if any(k in g for k in ("reko", "memori", "mog", "kz")):
        n = len(set(g.get("reko") or ()) | set(g.get("memori") or ()))
        galeri = "galeri " + " + ".join(x for x in ((f"{n} adegan" if n else "adegan" if "reko" in g or "memori" in g else ""),
                                                    (f"{g['mog']} gambar" if g.get("mog") else ""),
                                                    (f"{len(g['kz'])} gambar" if g.get("kz") else ""),
                                                    (f"{len(g['switch'])} switch" if g.get("switch") else "")) if x) + " (dari plugin galeri game)"
    elif "switch" in g:
        galeri = f"galeri {len(g['switch'])} switch" + (f" + {len(g['variabel'])} variabel" if g.get("variabel") else "") + {"manual": " (manual)", "plugin": " (dari plugin galeri game)"}.get(
            g.get("sumber"), " (termasuk ruang galeri)" if "ruang" in str(g.get("sumber")) else "")
    elif "cg" in g or "sf" in g or "peta" in g or "replay" in g:
        pt = dict(g.get("peta") or {})
        if g.get("replay"):
            pt["replay_id"] = dict(pt.get("replay_id") or {}, **g["replay"]["isi"])
        galeri = "galeri " + " + ".join(x for x in ((f"{len(g['cg'])} CG" if g.get("cg") else ""),
                                                    (f"{len(g['sf'])} flag" if g.get("sf") else ""),
                                                    (f"{len(pt['cg_id'])} CG TyranoBuilder" if pt.get("cg_id") else ""),
                                                    (f"{len(pt['replay_id'])} replay" if pt.get("replay_id") else "")) if x)
    else:
        galeri = "galeri tidak terdeteksi"
    bagian = [galeri] + (["+gold"] if cfg.get("gold") else []) + ["FPS"] + (["batas FPS"] if cfg.get("fpsCap") else []) \
        + (["cheat"] if cfg.get("cheat") else [])
    return "menu game: " + ", ".join(bagian)


# Ikon tombol menu game (logo NgertiGame putih, latar transparan, 96x96 PNG = tajam sampai layar 3x).
IKON_MENU_GAME_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAGAAAABgCAYAAADimHc4AAATKUlEQVR42u1de5ScZXn/fd/MbjZLLpAQEgLkgl1DSInSoAgIAsaC"
    "tip6SqBajKVYoKV6qDGAtaWoFakVq8XqaRXEIhgabxwuiZQoWEBIgoEAMalAbk1IYBNCNpfdnZlf/5jnMQ9P3u8yl0126bznzJmZ"
    "b77vvTz3930uE5FEqx28FrdA0EJACwGt1kJACwGt1kJACwFNbhGAYgvJGUBqwj4gAlAAQADlFERXmjCOfYUa3et1zwGxLLQkwLfA"
    "6QDwEQDTBfiFOhFblM+UfsoyXuhVlnsU+MUmcmEa4utuxQaBXwFwGIDzAGwBcK/0WQLwSQCfB9AN4FwAy8xvaYtUYJUdR40EcAyA"
    "iQCOBjBKkBwB2AVgB4CtADYB2AzgZTdWLPdW6uCOyDzjP8d19tkQAgoCnKkAFgF4o1z/ewDXyeffyPtYAHcDOAvAKvNsCPAW6IcA"
    "OBnA2QBOB9AFYEJOKuwGsAHA4wCWAHgYwEa37nJOoCmAiwAOB/Ciu15uSMySrPUVy/sEkr9mte0lWSK5heRwkpHc8zfc19aSnCzX"
    "C6Y///n3SX5L7m9W20lyMcmPkhzlxotyrPVwkv9NchvJd5rfjyR5Jskx7v7cr1qBH8mkh5F8RBbXL8AnyWdJtpn7QPILBhCrSI6X"
    "60Uz4XaSHyO5IgOQr5JcLWPfQ/KHJH9AchHJB0muJPlyRh9rhTCOSCACD/wRZq0kealcn03yJbn2PMk31oOEWhFQlPdbDfArJMsk"
    "+2RSOonI3P81s4BlJA81fZ4vgNNWNp+7BdBXCaVNzLHAw0nOInkxye+Q3JCAiE0k5wvHem6IZJw24RxtC4VYQPJ+w/0k+TTJkWbt"
    "TUeAAvNyB/x++X5+gAIsJ9xsFvIAyZNJ3m2ulcznxSQ/5KjUc2IsfRcyFj2S5Ltk/FcDiHhGxJ7lBl3DQnPf/QJ8/e3HBg4Kg+87"
    "WDUNATrom4y8t8D/lPzeliK2YpJ3OgqncI5S/u0k3xIYu2goNMohJu0z9repJG8woqPfzOMGQ92eYB4VUWSBO4vkHpm3hcVlKWKt"
    "LgQoANtJPmGoVSn2thxY1986hfXLhoOUuk52QC/Uwso55m8BMpHkjWYNvfL+S5LHCjK0rSQ51hGi9jXXILIsr90ku/LqgzwL0MH+"
    "1g2mSnWEDBRnPH+YALpsqH47yUsS2H8gXrEjlFNEJ1lZbsXUOpKTEiha+/lmgCgfcOK3bgSobJ1KskcGKMt7nxEXhRwm63JHbY+Q"
    "nGbuG0jAh7jCcuXNAXG4IcFs9pw1XPQIDWeT5IfziKK81L8gYHJemyF6FKDjSD4lz+yR9++S7KhVYQ3AywJnnqPkrcIhaUDU6+8Q"
    "cVoy+nFdHqsoz+ROC3S+WvYCSXJaFeEwkg874P9jQOQUjYItDiA3+LEKTll/2ImSHSRnZMhzb5rb56/KIrI8ls9i07HK/vdnUIaf"
    "1G55/5IDfJxj/IGg9tBYasF9UNbaa/TcqBRK1utHkXzFiOiKcNGYNOsta7JvNdpdsfpQTra8zFH+f7gNT2QU4TdIPibm3q0kz24y"
    "ErSfmWL9PEzycZJ3kHyfuU+R8GdOMd+eQcl6/boAF8xLezYLAbcFLJ+zMrbvkZhhu4xSe0TM2IIxMSHiyLelJJfIEUYzkFAwMr7P"
    "jfWkWCzfEODHZi9wvUPC3AyFHImlt8WI7IocUwxP4oI0ajlaLB+7yXgoAyg6uUUGcd3GlLPA/4yhll55/yvT141yT+5NTcp8lKIr"
    "ZiP5eXPfNSS/ap5RLv2FWcc2OXxLEp1K4f8QINr3J3FBGjt9MmD5/FEKOxXM2Y416S4KHL5NNoAomRPLTqHANpLHiEydaKisVlMz"
    "knOnLU42k+TxMk673NctIsqKoi7ZFygBfisH908S7q+YzeZPkgg3beLL3HZ9rZiOIVbSax0k1xjML3ETVsRd4vpW+/lU0+dZ8tsH"
    "6jRX9f5z3VmTvs8x905zRypF8/ynzVz7SE43Vl6S9LjTrW+ncM9+SIgTXIwzALzZOSzuBLDX+H+9g4YALhTHiToq5iW4Iaa4PtSB"
    "vwDApwF8BsB35Z7RDXr9RrqxdM3/Ks6j+QDukmtjzH1lufefAbwgn9vkfiY4htTrdqv5XgYwAsAfBN3ACVRzlTvxrJA8KUMJxXKe"
    "X3GWQyHQ/6ecbklrFzXIAR8InLaGWoXkZ92z+v7nhlN3O53m4aA+hE1GFFdI/igEP88B6lKbbaIMIgBrADwpn8sJ1H8GgDcZ6vli"
    "gEqUEh9McHJXnJMdMi7qcPdVzPMlNz5MMEEJQJ/M5RfuPg00uF1cmhGA4QAuSghqoMCjB8B/OQ5/u3Bz2a47djdVhA1nuY6XAOjP"
    "iGyYa/r5OYCnAghTtl4qvuQCgF7j1La+4SKAH0g/hToRUADwvIiEgqzBOtC133YAj8g6YzNnC9BbjEP+AndfKHriPucrPhzAifvB"
    "PWDFnGFYMsv6iYzTY7Nh57nuwCtkLUzMcEE+JudIUQN7AX12NMmfpYy1Wo6hQ2Pp9xnOaJiZIJL1/ilmN60W4TUejp4DYKi/JNjv"
    "A7A8QQzo86dIxAIAvCrUnRSopX1skmiHfwKwThT8XlF410sUxUt1ih8fqLUDwDkArpVojT0y1gYA/wLgVOGUKDBWRa4/Y+AQA3i3"
    "g5u/fz2A1U6kzdpPFAaU1s3u2Hh1ji34Dc6dmGcHa03ZTjnynmJOSeux/fOM1S77kKnGy5U1X3/UoE6kpOf8SUKv8RsnmqFKrV0O"
    "o2uEG+IUan6bufZzF2CVRp0a/bZbKH+tMXWjJoYX2rH6hONeENleSKD8kPHwM3PtzaJUKwEu0O8r3fejJU7qt9diF+3VLtFnHgEh"
    "ja+THuGQ9ngNsZk0VkFs7Ogymh/b2chY+vszIs4gSrUrQQxp+x+3vxolkX37IQAmim2M6/SFlHA9xep4+bzHDMoagVNpJMRvgMdS"
    "7nhZZDuctEgy5zc6SygysIpsaKJywGESEmgB/L8ZCJhkJrDFhO5xiOYlVDLCMV8AcIJcm5zR10ti+rYZeExIQgCERZRdFEivJAA0"
    "ch0qAvpyyO/KIEZA0twjs0ZtR2aIrJ0SOHyouXZoWnBupwGQIqAnY8K2w+0pi4iMMpxZR7j6gWi7jOmY1LYmrD3U+kQsWwSMSENA"
    "ewDj/RkipdN83puilHTn+DUAV6QcaB3MVgLwUQDfS4jitmsEgGEZsCkFwvHb0mRxlMJOyNAFeRXvERmWw8FsRdGDafOLmj2gbf11"
    "5BD0JnBQkty/WA63hg1CBGwD8ICh3lBrD6w9SlHcxQBXJAJ3T0Bed2YM8or5PCpFydLI2Z9g6LYjzOcdGfe2o5rFY+HXE0KA1dpW"
    "XhdSFA2NqaVtvJGdadZEPEhFUFqioa5lnLm2KcOSGmGUbhQg2P04YIdwwfAkuzUwoY0OAWOdpVDLIgdzU6I61lxbl/HMOKN0vRlL"
    "q4Rpdnre7p+UQRHrzTOjUXU3DvbNVj17Az0pmGKuP5dgfMTmlADmLI1ZCNiFaoahvdaVMIjqiG5z/GCPXKPXEQIUTtOxz0e9zaw7"
    "aWPZ5WDVY8QWPZUW3AGStuMQdkXaZx4yCDq9jrOgocIBZ5prK2XjGScQJ2TDab9vEikT3AfoIE+772/wB0iBgX5qfnuHnCeVX0dc"
    "4H3lQNWvnSRq1fU6011/1hg3+3GAAvMJ07EeN5+QMJhO7FGjeCei6qDP4xMYKuKngmoutPV7LM6Q/8cAmOYI9wlPyCEEPCWWkN2K"
    "n5HCAQUxX5eYPi55HYkghdH5YtdTxPRShB05ev/JstksG1H9S4+02FFzJGblStfpbMNaSfLxDjOh9wI4Hq891Buqsr8sZvnFRpne"
    "gX1RIkny/xwD11gsxV95pR0nKNUl7vos0egMPFOSSS0C8Gtz4DRvkB641dIUwHPE/qdIh1sSrB+LsNnut8fEYoyTOMBi7x6zUSsJ"
    "QN+XonTU13qj2UX/scjNocoFys0dAK4x61iIqu+6kCB+IgCnyf7J+ovvDcIvIXpgGMnnXIDpspRMD73eKUG8Gpz7o0GQB1bvS+c8"
    "3yVkz0iJVSoEKglojsGUUBRFnlATG+d+Wkr6ZdHlzmow0nkNxvgfjJcNrtphAPnvOZI0xktYvY2tXVxLeLredEIgI35BjgDd2IS2"
    "lyRibnyDEW4HCwE/dYkmeRI0rgnkVVxYS4KGncD9LtGgV2Lps1hwlnBArwvWKjQx2GqgU1cvdzluf5qD+EaS3OhSlDaQPCQp0Cxr"
    "Eu81lKxc8O2cSXpXuwV8yVBBNAQQsMREwd2dMyt0XgBe19aTpGczwVcYjGqZgRk5kXCXQ8J8kwIUDXIE/KEYFEslkDgtKyaWMjk+"
    "Qe8VEVuJ4jfPRC4IpF7el4EAm5+1ymUb/vUgEUdJFVXsq8PVEEqj/q8HqP/6RhK1kaBUFQkX5CxV8AaTLdLr2PJgWUdRjqTwOEeQ"
    "sM79bSYJUPOqt+YJr8/Ljme7bPkyyRdzDFAwFtUGxwl3Sl7tgdYLOs50EYlvd4o0xMlZ5dtWBAj0L/LsgWqRibcFBlmYYxB9/lgJ"
    "z7Y6YbXJij8QiFCAThazUtsX6uBIXfNXAnB5zOUbN4QAFUPjherLrizLJ1KqZdmYfEjdhLvdRo0k/82UhkHeyTegYM8xNSx0k3mv"
    "lNXJs3MvmroSdrOqSDgpLzJrnfh5boenA85OmHicQIWfM8BXRG6T60cFFptVFy5E5YUAR6mYGSW1IpQQ+k31wzMyjISCEWHbAyXL"
    "rm12yTKP9ZsCKaw2y7zoJtAmFDHSIeWdUqvBt+1S7XC2q+HmZW/RvQo5F61AHW0SqiuGI/tIXpFARAVTL/Q5ky+moufBWsut1VN7"
    "rd3U0bQlbDaR/F1zmKdnKUtNdcKjpJ82Y+bNF4sh1FYJws+XupzDcs71CEHghQm7UPv5aldAUPOcb5HDRThzdQzJXwXWv1nqa9R0"
    "5FJr9XR1z01ENa1zMl6bdbIZwHsArJAIgntQLW/cK96hKwB8XY65bXzQkQCuRLXY9/iEsfvFWbRRHNvd4uTol+i90ahmrUySlwaU"
    "LUA1g9+XFrYpse8GcLPEQPVjX+b+clRzgleZsJv7UE1KLBl/QQnAuyQ4oVBT3FMDimyGKf9o2XCrVCdZb6hKqeR014c/WR0rBVfv"
    "N+Zqo+3pnBupqVINhqYmnorE84TyHw3oQEqN07qO3Rs9K3+LOXotG/YNVcG9PEMxe/k9TWTxQlGOpRoBv1nK5pyaIwvS6qubAgZC"
    "xexjfNGPv2zE59HIHziot+x0cUd2Go+a9QTtFNFzWw72jIynyYqLDolIO07EyzESrTHMhFf2oJoe9RtUkyye83GYOcSrJhd+DNUi"
    "HZ3Oo1cx90UAPo5qnnFWWf6miqAQJ7xVxFHFcIFyxAruqxVdS13QPGc1efcwtdzfYY4Xesy+p2zW1WsqaLU1AsNm+WpHGoc+TWAS"
    "UC3gsVp8xPoPF8Ucznot3GGVvMbb21chcN3+WUMlp/+3KPfuBXASqv+F0OHimyqm3zZjHNQPxyZQ/xxHHXQcYPXCf5I87gBWyq2l"
    "gKvWOP1iwAAoJXz+jjFz69IBjQJ/rgFyv7GCFrgJVwxyesQ5M3mAakXXU0v6EJJXijeLzsZXAnrC/G4rpi83/pGaz7IaAf6lhtLV"
    "ZOs2Rbj/xGywfOlLivV0k5yUhmR/zOYV707SJ0eKF2tNAPB2rjfK81PdJtSaqnPq0Tv1susnAsDfTPJEp5gmSW1Ov7h+t/tcJNw0"
    "PkUZF13B1yjwit0xRUiBj+C+v0npzpjbUnNaa0N2vunmT+eAyV1us54N2NUBClgnVQhDZ0HqW17hFlsKlCzbJhUGP07y98xRQKMn"
    "oNNIfkSKx653Y/YH5vKyeO78WixQLzXH6nazudgU6IuatQ/Qbfx1AP4O+wpcFFEt5vEesbu9PWy3++1iX18pIe9wVkqE/ZO316Na"
    "cuxJCZvfKjlp21GtsGJbu4TFHyV7hi7ZN8yU8YrOwgqNuwvAtyXCb52J+isnrOkUVIsL/o6sm2IdPS+hiWszcyVqoPwPufKNZPXP"
    "DY6uwSmjIuAy7itnT8dRfTmK+fWIA3yL6JktolPSniuZvv19G8X66WL+f1gqGsvpLiOSe+Tz55rlEdMOvuxcisuNzC7UYfLFIou/"
    "J6LHVzDsN7FFfS5CL6v6oX+2j+G/TnmA1b+2OrQGwCcR1mdd/3PywCaPCNKt93RUk5gnoFoR8ALJk6rt9O+1LGyzK09DtbbmmS4T"
    "0W/OiNcW+Qv1nfS3gzskSWIRqn8u96w7Wsm7cfNj6ubsXDk9XQrgq3lStfLqAM17nSCZf8ucbqg3+jgO5B0MF7l9ooTFHy9H2mOR"
    "nonv2045Hl8jx+OPy7w3B+bQjDpFtRJiTQiwSEj63mgoeJySBDIS1Qz1ccIt4+QwrsMca+wWJf2iKGr9HAohj+uk9jxIiFBDLnSt"
    "p6HNpJisMSKDEDYJKAeiIteAccDBTpawcj3tIM/Wqxv0/ytcxNBoQ+YPmuvNAGy1FgJaCGi1FgJaCGi1FgL+f7X/A6MKIlYcpv2g"
    "AAAAAElFTkSuQmCC"
)

JS_OCG_MENU = r"""/* js/ocg_menu.js (NgertiGame) - menu game: buka galeri, tambah gold, tampilan & batas FPS, cheat (MV/MZ), atur kontroler */
(function (G) {
  if (!G || G.__OCG_MENU_LOADED__) return;
  G.__OCG_MENU_LOADED__ = true;
  var cfg = G.__OCG_MENU_CFG__ || {};
  var RPGM = cfg.engine === 'MV' || cfg.engine === 'MZ';
  var KUNCI = 'ocg_menu_v1';
  var simpan = {};
  try { simpan = JSON.parse(G.localStorage.getItem(KUNCI)) || {}; } catch (e) { simpan = {}; }
  var st = {
    fps: simpan.fps != null ? !!simpan.fps : !!cfg.fpsAwal,
    cap: simpan.cap != null ? (Number(simpan.cap) || 0) : (Number(cfg.capAwal) || 0),
    tombol: simpan.tombol != null ? !!simpan.tombol : true,
    letak: simpan.letak && typeof simpan.letak === 'object' ? simpan.letak : {},
    galeri: !!simpan.galeri
  };
  if (!cfg.fpsCap) st.cap = 0;
  function tulis() { try { G.localStorage.setItem(KUNCI, JSON.stringify(st)); } catch (e) {} }
  function fmt(n) { return String(Math.floor(n)).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); }

  function mz() { return cfg.engine === 'MZ' || (G.Utils && G.Utils.RPGMAKER_NAME === 'MZ'); }
  function diDalamGame() {
    var SM = G.SceneManager, s = SM && SM._scene;
    if (!s || !G.$gameParty || !G.$gameSwitches) return false;
    if (G.Scene_Boot && s instanceof G.Scene_Boot) return false;
    if (G.Scene_Title && s instanceof G.Scene_Title) return false;
    if (G.Scene_Gameover && s instanceof G.Scene_Gameover) return false;
    return true;
  }
  var BELUM = 'Mulai atau muat game dulu (bukan di layar judul).';

  // ---------- aksi ----------
  function tambahGold(n) {
    if (!cfg.gold) return { ok: false, pesan: 'Tidak tersedia di game ini.' };
    if (!diDalamGame()) return { ok: false, pesan: BELUM };
    var p = G.$gameParty, a = p.gold();
    p.gainGold(n);
    var b = p.gold();
    if (b === a) return { ok: false, pesan: 'Gold sudah maksimal (' + fmt(b) + ').' };
    return { ok: true, pesan: 'Gold +' + fmt(b - a) + ' (sekarang ' + fmt(b) + ').' };
  }

  // ---------- galeri MV/MZ: daftar milik plugin galerinya, dibuka tanpa menyentuh save ----------
  // RecollectionMode (MV) / RecollectionModeMZ (rinne_grid) membaca switch dari semua save; di sini hasil bacanya yang dilengkapi.
  function nomorAdegan(d) {
    var out = [], k, i;
    for (k in d || {}) {
      if (!d[k] || typeof d[k] !== 'object') continue;
      i = Number(d[k].switch_id != null ? d[k].switch_id : d[k]['switch']);
      if (i > 0 && out.indexOf(i) < 0) out.push(i);
    }
    return out;
  }
  function reko() {
    try {
      if (typeof rngdRecollectionModeMZSettings !== 'undefined' && typeof rngdRecollectionGlobalContents !== 'undefined')
        return { mz: true, isi: nomorAdegan(G[rngdRecollectionModeMZSettings.recoCgSettingList]), buka: rngdRecollectionGlobalContents.switches,
                 judul: (rngdRecollectionModeMZSettings.recModeSelectWindow || {}).recModeSelectWindowRecoTitle };
    } catch (e) {}
    try {
      if (typeof rngd_recollection_mode_settings !== 'undefined' && typeof Window_RecList !== 'undefined')
        return { mz: false, isi: nomorAdegan(rngd_recollection_mode_settings.rec_cg_set),
                 judul: (rngd_recollection_mode_settings.rec_mode_window || {}).recollection_title };
    } catch (e) {}
    return null;
  }
  function pasangReko() {
    var r = reko(), p, asli;
    if (!r || !r.isi.length) return 0;
    if (r.mz) { r.isi.forEach(function (i) { r.buka[i] = true; }); return r.isi.length; }
    p = Window_RecList.prototype;
    asli = p.get_global_variables;
    if (typeof asli !== 'function') return 0;
    if (!asli.__ocg) {
      p.get_global_variables = function () {
        asli.apply(this, arguments);
        if (!st.galeri) return;
        if (!this._global_variables) this._global_variables = { switches: {} };
        nomorAdegan(rngd_recollection_mode_settings.rec_cg_set).forEach(function (i) { this._global_variables.switches[i] = true; }, this);
      };
      p.get_global_variables.__ocg = true;
    }
    return r.isi.length;
  }
  function pasangMemori() {                // DarkPlasma_Memories: MemoriesManager.loadSwitches() -> [boolean]
    var d = G.$dataMemories, M = G.MemoriesManager, asli, isi;
    if (!d || !M || typeof M.loadSwitches !== 'function') return 0;
    isi = nomorAdegan(d.scenes).concat(nomorAdegan(d.cgs), nomorAdegan(d.tags));
    asli = M.loadSwitches;
    if (!asli.__ocg) {
      M.loadSwitches = function () {
        var h = [];
        try { h = asli.apply(this, arguments) || []; } catch (e) { if (!st.galeri) throw e; }
        if (st.galeri) isi.forEach(function (i) { h[i] = true; });
        return h;
      };
      M.loadSwitches.__ocg = true;
    }
    return isi.length;
  }
  function pasangGaleri() { return pasangReko() + pasangMemori(); }
  function segarkanDaftar() {              // daftar adegan sedang tampil: gambar ulang sekarang juga
    try {
      var s = G.SceneManager._scene, w = s && s._rec_list;
      if (!w) return;
      if (w.get_global_variables) w.get_global_variables();
      w.refresh();
    } catch (e) {}
  }

  function bukaGaleriMV(g) {
    var n = 0, nSw = 0, i, r, gs, perlu = !!(g.switch || g.mog || g.kz || g.variabel), sudah = st.galeri, cadangan = null, pesan = [];
    if (g.reko || g.memori) {
      st.galeri = true;
      n = pasangGaleri();
      if (n) { tulis(); segarkanDaftar(); }
      else { st.galeri = sudah; cadangan = (g.reko || []).concat(g.memori || []); perlu = perlu || cadangan.length > 0; }
      if (n) {
        r = reko();
        pesan.push(sudah ? 'Semua adegan & CG galeri sudah terbuka' : n + ' adegan/CG galeri dibuka');
        pesan.push('Lihat di layar judul' + (r && r.judul ? ', menu \u201c' + r.judul + '\u201d' : '') + '. Tidak perlu simpan game');
      }
    }
    if (perlu && !diDalamGame()) return n ? { ok: true, pesan: pesan.join('. ') + '.' } : { ok: false, pesan: BELUM };
    var daftar = (g.switch || []).concat(cadangan || []);
    for (i = 0; i < daftar.length; i++) {
      if (!G.$gameSwitches.value(daftar[i])) { G.$gameSwitches.setValue(daftar[i], true); nSw++; }
    }
    if (daftar.length) pesan.push(nSw ? nSw + ' switch galeri dinyalakan. Simpan game supaya tetap terbuka' : 'Semua switch galeri sudah menyala');
    var nV = 0;
    (g.variabel || []).forEach(function (x) {      // [nomor, nilai yang diminta ruang galeri, harus sama persis]
      var kini = Number(G.$gameVariables.value(x[0])) || 0;
      if (x[2] ? kini !== x[1] : kini < x[1]) { G.$gameVariables.setValue(x[0], x[1]); nV++; }
    });
    if (nV) pesan.push(nV + ' variabel galeri diisi. Simpan game supaya tetap terbuka');
    else if (g.variabel && !daftar.length) pesan.push('Semua adegan galeri sudah terbuka');
    gs = G.$gameSystem;
    var nG = 0;
    if (g.mog && gs) {                     // MOG_PictureGallery: _picgl_data[i] = [terbuka, nama berkas]
      if (!gs._picgl_data && gs.make_picture_list) gs.make_picture_list();
      (gs._picgl_data || []).forEach(function (x) { if (x && !x[0]) { x[0] = true; nG++; } });
    }
    if (g.kz && gs && gs.setGalleryFlag) { // kz_CGallery: _galleryFlags[id][selisih]
      g.kz.forEach(function (x) {
        [0].concat(x[1] || []).forEach(function (d) {
          var f = gs._galleryFlags && gs._galleryFlags[x[0]];
          if (!(f && f[d])) { gs.setGalleryFlag(x[0], d, true); nG++; }
        });
      });
    }
    if (g.mog || g.kz) pesan.push(nG ? nG + ' gambar galeri dibuka. Simpan game supaya tetap terbuka' : 'Semua gambar galeri sudah terbuka');
    if (!pesan.length) return { ok: false, pesan: 'Galeri game ini tidak bisa dibuka dari sini.' };
    return { ok: true, pesan: pesan.join('. ') + '.' };
  }

  function bukaGaleri() {
    var g = cfg.galeri;
    if (!g) return { ok: false, pesan: 'Galeri game ini tidak terdeteksi.' };
    var n = 0, i;
    if (RPGM) return bukaGaleriMV(g);
    if (g.cg || g.sf || g.peta || g.replay) {
      var kag = G.TYRANO && G.TYRANO.kag;
      if (!kag || !kag.variable || !kag.variable.sf) return { ok: false, pesan: 'Game belum siap, coba lagi sebentar.' };
      var sf = kag.variable.sf, nf = 0, np = 0, k;
      if (g.cg) {
        if (!sf[g.var] || typeof sf[g.var] !== 'object') sf[g.var] = {};
        for (i = 0; i < g.cg.length; i++) {
          if (sf[g.var][g.cg[i]] !== g.nilai) { sf[g.var][g.cg[i]] = g.nilai; n++; }
        }
      }
      if (g.peta) {                                  // TyranoBuilder: sf.cg_id / sf.replay_id = {id: "on"}
        for (k in g.peta) {
          if (!Object.prototype.hasOwnProperty.call(g.peta, k)) continue;
          if (!sf[k] || typeof sf[k] !== 'object') sf[k] = {};
          for (var id in g.peta[k]) {
            if (Object.prototype.hasOwnProperty.call(g.peta[k], id) && sf[k][id] !== g.peta[k][id]) { sf[k][id] = g.peta[k][id]; np++; }
          }
        }
      }
      if (g.replay) {                                // [setreplay]: sf.replay_view[nama] = {storage, target}
        var w = g.replay.var, rp = g.replay.isi;
        if (!sf[w] || typeof sf[w] !== 'object') sf[w] = {};
        for (k in rp) {
          if (Object.prototype.hasOwnProperty.call(rp, k) && !sf[w][k]) { sf[w][k] = { storage: rp[k].storage, target: rp[k].target }; np++; }
        }
      }
      if (g.sf) {
        for (k in g.sf) {
          if (Object.prototype.hasOwnProperty.call(g.sf, k) && !sf[k]) { sf[k] = g.sf[k]; nf++; }
        }
      }
      try { if (kag.saveSystemVariable) kag.saveSystemVariable(); } catch (e) {}
      if (!n && !nf && !np) return { ok: true, pesan: 'Semua CG & adegan galeri sudah terbuka.' };
      return { ok: true, pesan: [n ? n + ' CG' : '', np ? np + ' replay/CG' : '', nf ? nf + ' flag galeri' : '']
        .filter(Boolean).join(' + ') + ' dibuka. Kembali ke judul lalu buka lagi menunya.' };
    }
    return { ok: false, pesan: 'Galeri game ini tidak terdeteksi.' };
  }

  // ---------- cheat (RPG Maker MV/MZ, bila dinyalakan saat build) ----------
  var dewa = false;
  function pakaiCheat() {
    if (!cfg.cheat || !RPGM) return { ok: false, pesan: 'Cheat tidak tersedia di game ini.' };
    if (!diDalamGame()) return { ok: false, pesan: BELUM };
    return null;
  }
  function anggota() { var p = G.$gameParty; return (p && p.members) ? p.members() : []; }
  function jagaDewa() {
    if (!dewa || !diDalamGame()) return;
    anggota().forEach(function (a) {
      if (a.hp < a.mhp) a.setHp(a.mhp);
      if (a.mp < a.mmp) a.setMp(a.mmp);
    });
  }
  function aturDewa(nyala) {
    var t = pakaiCheat(); if (t) return t;
    dewa = nyala == null ? !dewa : !!nyala;
    jagaDewa();
    return { ok: true, pesan: dewa ? 'God mode menyala: HP & MP party selalu penuh.' : 'God mode mati.' };
  }
  function tembus() {
    var t = pakaiCheat(); if (t) return t;
    var p = G.$gamePlayer;
    if (!p || !p.setThrough) return { ok: false, pesan: 'Pemain belum ada di peta.' };
    var baru = !(p.isThrough && p.isThrough());
    p.setThrough(baru);
    return { ok: true, pesan: baru ? 'Tembus tembok menyala.' : 'Tembus tembok mati.' };
  }
  function pulihkan() {
    var t = pakaiCheat(); if (t) return t;
    var m = anggota();
    m.forEach(function (a) { if (a.recoverAll) a.recoverAll(); });
    return { ok: true, pesan: m.length + ' anggota party dipulihkan.' };
  }
  function naikLevel(n) {
    var t = pakaiCheat(); if (t) return t;
    var naik = 0;
    anggota().forEach(function (a) {
      var maks = a.maxLevel ? a.maxLevel() : 99, baru = Math.min(maks, a.level + n);
      if (baru > a.level) { a.changeLevel(baru, false); naik++; }
    });
    return naik ? { ok: true, pesan: naik + ' anggota party naik ' + n + ' level (maks. level game).' } : { ok: false, pesan: 'Party sudah di level maksimal.' };
  }

  // ---------- batas FPS ----------
  var akhirMV = 0;
  function pasangCap() {
    if (!cfg.fpsCap) return true;
    if (G.__OCG_LANCAR__) { G.__OCG_LANCAR__.aturCap(st.cap); return true; }     // mode lancar mengatur jeda gambar
    if (mz()) {
      var app = G.Graphics && G.Graphics._app;
      if (!app || !app.ticker) return false;
      app.ticker.maxFPS = st.cap > 0 ? st.cap : 0;
      return true;
    }
    var SM = G.SceneManager;
    if (!SM || !SM.requestUpdate || !SM.update) return false;
    if (!SM.__ocgCap) {
      var asli = SM.requestUpdate;
      SM.requestUpdate = function () {
        if (!(st.cap > 0)) return asli.apply(this, arguments);
        if (this._stopped) return;
        var self = this;
        G.requestAnimationFrame(function tunggu(t) {
          if (st.cap > 0 && akhirMV && t - akhirMV < 1000 / st.cap - 2) { G.requestAnimationFrame(tunggu); return; }
          akhirMV = t;
          self.update();
        });
      };
      SM.__ocgCap = true;
    }
    return true;
  }
  function aturCap(n) {
    if (!cfg.fpsCap) return { ok: false, pesan: 'Batas FPS tidak tersedia di game ini.' };
    st.cap = Number(n) > 0 ? Number(n) : 0;
    tulis();
    pasangCap();
    return { ok: true, pesan: st.cap ? 'Batas FPS ' + st.cap + '.' : G.__OCG_LANCAR__ ? G.__OCG_LANCAR__.status() : 'FPS mengikuti layar.' };
  }

  // ---------- hitung FPS ----------
  var hitung = 0, hitungDipasang = false;
  function pasangHitung() {
    if (hitungDipasang) return true;
    if (RPGM && G.__OCG_LANCAR__) return G.__OCG_LANCAR__.siap ? (hitungDipasang = true) : false;
    if (RPGM && mz()) {
      var app = G.Graphics && G.Graphics._app;
      if (!app || !app.ticker) return false;
      app.ticker.add(function () { hitung++; });
      return (hitungDipasang = true);
    }
    if (RPGM) {
      var SM = G.SceneManager;
      if (!SM || !SM.renderScene) return false;
      var r = SM.renderScene;
      SM.renderScene = function () { hitung++; return r.apply(this, arguments); };
      return (hitungDipasang = true);
    }
    return false;
  }
  function banyakGambar() { var L = RPGM && hitungDipasang && G.__OCG_LANCAR__; return L ? L.gambar() : hitung; }
  var lupJalan = false;
  function lupCadangan() {                 // Tyrano / hook belum siap: hitung frame layar
    if (hitungDipasang || !st.fps) { lupJalan = false; return; }
    hitung++;
    G.requestAnimationFrame(lupCadangan);
  }

  function pantau() {                      // tunggu mesin game siap, lalu pasang hook (maks ±60 detik)
    var n = 0;
    (function coba() {
      var a = pasangCap(), b = RPGM ? pasangHitung() : true;
      // galeri yang sudah dibuka pemain dipasang lagi tiap game dibuka, sesudah semua plugin dan datanya dimuat
      var c = !(st.galeri && cfg.galeri && (cfg.galeri.reko || cfg.galeri.memori)) || !!(G.SceneManager && G.SceneManager._scene && pasangGaleri());
      if (!(a && b && c) && ++n < 600) G.setTimeout(coba, 100);
    })();
  }

  G.__OCG_MENU__ = { tambahGold: tambahGold, bukaGaleri: bukaGaleri, aturCap: aturCap, pasangCap: pasangCap,
                     pasangHitung: pasangHitung, keadaan: st, hitung: banyakGambar,
                     aturDewa: aturDewa, tembus: tembus, pulihkan: pulihkan, naikLevel: naikLevel, jagaDewa: jagaDewa,
                     dewa: function () { return dewa; } };
  pantau();
  if (cfg.cheat && G.setInterval) G.setInterval(jagaDewa, 500);
  if (typeof G.document === 'undefined') return;

  // ---------- tampilan ----------
  var D = G.document;
  function init() {
    var gaya = D.createElement('style');
    gaya.textContent = [
      '#ocg-menu-btn { position: fixed; left: 6px; top: 6px; left: calc(6px + env(safe-area-inset-left)); top: calc(6px + env(safe-area-inset-top)); width: 36px; height: 36px; border-radius: 50%; background: rgba(0,0,0,0.6) url("data:image/png;base64,__OCG_IKON__") center / 30px 30px no-repeat; border: 1px solid rgba(255,255,255,0.3); opacity: 0.28; z-index: 100010; padding: 0; touch-action: none; -webkit-touch-callout: none; user-select: none; -webkit-user-select: none; }',
      '#ocg-menu-btn:active { opacity: 0.9; }',
      '#ocg-menu-btn.sembunyi { opacity: 0.1; }',
      /* ada tombol Menu di bar gamepad: tombol ini hilang sepenuhnya, tidak menelan ketukan ke game */
      '#ocg-menu-btn.hilang { visibility: hidden; pointer-events: none; }',
      '#ocg-menu-btn.seret, #ocg-fps.seret { opacity: 1 !important; box-shadow: 0 0 0 3px #5b9bff; }',
      '#ocg-fps { position: fixed; left: 48px; top: 13px; left: calc(48px + env(safe-area-inset-left)); top: calc(13px + env(safe-area-inset-top)); padding: 2px 6px; border-radius: 6px; background: rgba(0,0,0,0.3); color: #7dff9a; font: 700 12px monospace; opacity: 0.6; z-index: 100010; pointer-events: none; display: none; }',
      '#ocg-fps.on { display: block; }',
      '#ocg-menu-panel { position: fixed; inset: 0; background: rgba(6,10,24,0.72); z-index: 100011; display: none; align-items: center; justify-content: center; padding: 16px; padding: max(10px, env(safe-area-inset-top)) max(10px, env(safe-area-inset-right)) max(10px, env(safe-area-inset-bottom)) max(10px, env(safe-area-inset-left)); box-sizing: border-box; font-family: sans-serif; }',
      '#ocg-menu-panel.on { display: flex; }',
      '.ocg-m-kartu { background: #141d45; color: #fff; border: 1px solid #2e408a; border-radius: 14px; padding: 10px 12px; width: 100%; max-width: 300px; max-height: 100%; box-sizing: border-box; display: flex; flex-direction: column; }',
      /* kepala (judul + Tutup) tetap terlihat; isi menu bisa digulir bila lebih tinggi dari layar */
      '.ocg-m-kepala { flex: 0 0 auto; display: flex; justify-content: space-between; align-items: center; gap: 8px; }',
      '.ocg-m-isi { flex: 1 1 auto; min-height: 0; overflow-y: auto; -webkit-overflow-scrolling: touch; overscroll-behavior: contain; touch-action: pan-y; margin: 0 -4px; padding: 0 4px 2px; }',
      '.ocg-m-baris { display: flex; gap: 5px; margin-top: 5px; flex-wrap: wrap; }',
      '.ocg-m-b { flex: 1 1 auto; background: #1e2b63; border: 1px solid #394ea3; color: #fff; border-radius: 8px; padding: 6px 7px; font-size: 11.5px; font-weight: 700; line-height: 1.2; }',
      '.ocg-m-b.on { background: #1f9d63; border-color: #5fd39a; }',
      '.ocg-m-b.awas { background: #a3541f; border-color: #f0a060; }',
      '.ocg-m-pesan { margin-top: 5px; font-size: 11.5px; color: #c9d4ff; }',
      '.ocg-m-pesan:empty { display: none; }',
      '.ocg-m-kecil { font-size: 10.5px; color: #9aa6d6; margin-top: 6px; line-height: 1.3; }',
      /* layar mendatar/pendek: kartu lebih lebar, isi dua kolom agar menu muat tanpa banyak menggulir */
      '@media (orientation: landscape), (max-height: 520px) { .ocg-m-kartu { max-width: 560px; }'
        + ' .ocg-m-isi { display: flex; flex-wrap: wrap; align-content: flex-start; column-gap: 8px; }'
        + ' .ocg-m-isi > .ocg-m-baris { flex: 1 1 calc(50% - 8px); min-width: 0; }'
        + ' .ocg-m-isi > .ocg-m-kecil, .ocg-m-isi > .ocg-m-pesan, .ocg-m-isi > .ocg-m-lebar { flex: 1 1 100%; } }'
    ].join('\n');
    D.head.appendChild(gaya);

    var btn = D.createElement('button');
    btn.type = 'button'; btn.id = 'ocg-menu-btn'; btn.setAttribute('aria-label', 'Menu game');
    var fpsEl = D.createElement('div');
    fpsEl.id = 'ocg-fps';
    var panel = D.createElement('div');
    panel.id = 'ocg-menu-panel';
    var h = '<div class="ocg-m-kartu"><div class="ocg-m-kepala"><b>Menu</b>' +
      '<button type="button" class="ocg-m-b" style="flex:0 0 auto" id="ocg-m-tutup">Tutup</button></div><div class="ocg-m-isi" id="ocg-m-isi">';
    if (cfg.galeri) h += '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-galeri">Buka galeri</button></div>';
    if (cfg.gold) h += '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-g1">+10.000 Gold</button>' +
      '<button type="button" class="ocg-m-b" id="ocg-m-g2">+100.000 Gold</button></div>';
    if (cfg.cheat && RPGM) h += '<div class="ocg-m-kecil">Cheat</div><div class="ocg-m-baris">' +
      '<button type="button" class="ocg-m-b" id="ocg-m-dewa">God mode</button><button type="button" class="ocg-m-b" id="ocg-m-tembus">Tembus tembok</button></div>' +
      '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-pulih">Pulihkan party</button><button type="button" class="ocg-m-b" id="ocg-m-level">+10 level party</button></div>';
    h += '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-fps">Tampilkan FPS</button></div>';
    if (RPGM && G.__OCG_LANCAR__) h += '<div class="ocg-m-kecil">Mode lancar</div><div class="ocg-m-baris ocg-m-lebar">' +
      '<button type="button" class="ocg-m-b" data-lancar="otomatis">Otomatis</button><button type="button" class="ocg-m-b" data-lancar="hemat">Hemat</button>' +
      '<button type="button" class="ocg-m-b" data-lancar="penuh">Kualitas penuh</button></div>';
    if (cfg.fpsCap) h += '<div class="ocg-m-kecil">Batas FPS (hemat baterai & HP tidak panas)</div><div class="ocg-m-baris ocg-m-lebar">' +
      '<button type="button" class="ocg-m-b" data-cap="0">' + (G.__OCG_LANCAR__ ? 'Ikut mode' : 'Ikut layar') + '</button><button type="button" class="ocg-m-b" data-cap="60">60</button>' +
      '<button type="button" class="ocg-m-b" data-cap="30">30</button></div>';
    if (G.__OCG_SENTUH__) h += '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-sentuh">Bantu sentuhan</button></div>';
    h += '<div class="ocg-m-baris" id="ocg-m-pad-baris" style="display:none"><button type="button" class="ocg-m-b" id="ocg-m-pad">Atur kontroler</button></div>';
    if (G.OCTAPK && G.OCTAPK.bagikanLog) h += '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-log">Kirim catatan masalah</button></div>';
    h += '<div class="ocg-m-baris"><button type="button" class="ocg-m-b" id="ocg-m-sembunyi">Sembunyikan tombol menu</button></div>' +
      '<div class="ocg-m-pesan" id="ocg-m-pesan"></div>' +
      '<div class="ocg-m-kecil">Tahan lama tombol menu atau angka FPS untuk memindahkannya.</div></div></div>';
    panel.innerHTML = h;
    [btn, panel].forEach(function (el) {
      ['touchstart', 'touchmove', 'touchend', 'touchcancel', 'mousedown', 'mousemove', 'mouseup', 'pointerdown', 'pointerup', 'wheel']
        .forEach(function (j) { el.addEventListener(j, function (e) { e.stopPropagation(); }, { passive: false }); });
    });
    D.body.appendChild(fpsEl);
    D.body.appendChild(panel);
    D.body.appendChild(btn);

    var pesanEl = D.getElementById('ocg-m-pesan'), abaikanSampai = 0;
    function pesan(r) { pesanEl.textContent = r.pesan; pesanEl.style.color = r.ok ? '#9ff0b8' : '#ffc38a'; }
    function buka() { panel.classList.add('on'); segarkan(); var isi = D.getElementById('ocg-m-isi'); if (isi) isi.scrollTop = 0; }
    function tutup() { panel.classList.remove('on'); pesanEl.textContent = ''; }
    function segarkan() {
      var f = D.getElementById('ocg-m-fps');
      f.classList.toggle('on', st.fps);
      f.textContent = st.fps ? 'FPS tampil' : 'Tampilkan FPS';
      panel.querySelectorAll('[data-cap]').forEach(function (b) { b.classList.toggle('on', Number(b.getAttribute('data-cap')) === st.cap); });
      panel.querySelectorAll('[data-lancar]').forEach(function (b) { b.classList.toggle('on', b.getAttribute('data-lancar') === G.__OCG_LANCAR__.mode()); });
      btn.classList.toggle('sembunyi', !st.tombol);
      btn.classList.toggle('hilang', !st.tombol && !!G.__OCG_PAD__);
      var bs = D.getElementById('ocg-m-sentuh');
      if (bs) { bs.classList.toggle('on', G.__OCG_SENTUH__.nyala()); bs.textContent = G.__OCG_SENTUH__.nyala() ? 'Bantu sentuhan: nyala' : 'Bantu sentuhan: mati'; }
      D.getElementById('ocg-m-sembunyi').textContent = st.tombol ? 'Sembunyikan tombol menu' : 'Tampilkan tombol menu';
      if (G.__OCG_PAD__ && G.__OCG_PAD__.tampilMenu) G.__OCG_PAD__.tampilMenu(!st.tombol);
      fpsEl.classList.toggle('on', st.fps);
      var dw = D.getElementById('ocg-m-dewa');
      if (dw) { dw.classList.toggle('on', dewa); dw.textContent = dewa ? 'God mode: nyala' : 'God mode'; }
      var tb = D.getElementById('ocg-m-tembus'), pl = G.$gamePlayer, tbOn = !!(pl && pl.isThrough && pl.isThrough());
      if (tb) { tb.classList.toggle('on', tbOn); tb.textContent = tbOn ? 'Tembus: nyala' : 'Tembus tembok'; }
      D.getElementById('ocg-m-pad-baris').style.display = G.__OCG_PAD__ ? 'flex' : 'none';
    }
    btn.addEventListener('click', function () { if (Date.now() < abaikanSampai) return; panel.classList.contains('on') ? tutup() : buka(); });
    D.getElementById('ocg-m-tutup').addEventListener('click', tutup);
    panel.addEventListener('click', function (e) { if (e.target === panel) tutup(); });
    var gEl = D.getElementById('ocg-m-galeri'), yakinSampai = 0;
    if (gEl) gEl.addEventListener('click', function () {
      var kini = Date.now();
      if (kini > yakinSampai) {            // ketuk dua kali: perubahan ini ikut tersimpan di save
        yakinSampai = kini + 3000;
        gEl.classList.add('awas'); gEl.textContent = 'Yakin? Ketuk lagi';
        G.setTimeout(function () { gEl.classList.remove('awas'); gEl.textContent = 'Buka galeri'; }, 3000);
        return;
      }
      yakinSampai = 0;
      gEl.classList.remove('awas'); gEl.textContent = 'Buka galeri';
      pesan(bukaGaleri());
    });
    var g1 = D.getElementById('ocg-m-g1'), g2 = D.getElementById('ocg-m-g2');
    if (g1) g1.addEventListener('click', function () { pesan(tambahGold(10000)); });
    if (g2) g2.addEventListener('click', function () { pesan(tambahGold(100000)); });
    [['ocg-m-dewa', function () { return aturDewa(); }], ['ocg-m-tembus', tembus], ['ocg-m-pulih', pulihkan],
     ['ocg-m-level', function () { return naikLevel(10); }]].forEach(function (x) {
      var el = D.getElementById(x[0]);
      if (el) el.addEventListener('click', function () { pesan(x[1]()); segarkan(); });
    });
    var logEl = D.getElementById('ocg-m-log');
    if (logEl) logEl.addEventListener('click', function () { try { G.OCTAPK.bagikanLog(); } catch (e) {} });
    D.getElementById('ocg-m-pad').addEventListener('click', function () {
      tutup();
      if (G.__OCG_PAD__) G.__OCG_PAD__.bukaAtur();
    });
    D.getElementById('ocg-m-fps').addEventListener('click', function () {
      st.fps = !st.fps; tulis(); segarkan(); jalankanFps(); letakSemua();
    });
    panel.querySelectorAll('[data-cap]').forEach(function (b) {
      b.addEventListener('click', function () { pesan(aturCap(Number(b.getAttribute('data-cap')))); segarkan(); });
    });
    panel.querySelectorAll('[data-lancar]').forEach(function (b) {
      b.addEventListener('click', function () { G.__OCG_LANCAR__.aturMode(b.getAttribute('data-lancar')); segarkan(); pesan({ ok: true, pesan: G.__OCG_LANCAR__.status() }); });
    });
    D.getElementById('ocg-m-sembunyi').addEventListener('click', function () {
      st.tombol = !st.tombol; tulis(); segarkan();
      pesan(st.tombol ? { ok: true, pesan: 'Tombol menu tampil lagi.' }
                      : { ok: true, pesan: G.__OCG_PAD__ ? 'Tombol disembunyikan. Buka menu lagi lewat \u2630 Menu di bar gamepad.'
                                                         : 'Tombol dibuat hampir tembus pandang. Ketuk tempat yang sama untuk membuka menu lagi.' });
    });
    var bsEl = D.getElementById('ocg-m-sentuh');
    if (bsEl) bsEl.addEventListener('click', function () {
      G.__OCG_SENTUH__.atur(!G.__OCG_SENTUH__.nyala()); segarkan();
      pesan({ ok: true, pesan: G.__OCG_SENTUH__.nyala() ? 'Di menu yang tidak bisa diklik: ketuk = OK, usap = arah, ketuk dua jari = batal.' : 'Bantuan sentuhan mati.' });
    });
    pasangPindah();
    G.__OCG_MENU__.buka = buka;
    if (G.__OCG_PAD__ && G.__OCG_PAD__.pasangMenu) G.__OCG_PAD__.pasangMenu(buka);

    // ---------- tahan lama (0,45 detik) pada tombol menu / angka FPS lalu geser: pindah tempat, tersimpan di HP ----------
    // Didengar di window (capture): angka FPS tetap tembus sentuhan, jadi ketukan biasa di atasnya sampai ke game.
    function letakkan(el, p) {
      if (!p) { el.style.left = ''; el.style.top = ''; return; }
      var W = G.innerWidth || 800, H = G.innerHeight || 450, r = el.getBoundingClientRect(), w = r.width || 36, h = r.height || 24;
      el.style.left = Math.max(0, Math.min(W - w, p.x * W - w / 2)) + 'px';
      el.style.top = Math.max(0, Math.min(H - h, p.y * H - h / 2)) + 'px';
    }
    function letakSemua() { letakkan(btn, st.letak.menu); letakkan(fpsEl, st.letak.fps); }
    function pasangPindah() {
      var tahan = null, sentuhAkhir = 0, T = G.addEventListener ? G : D, opsi = { passive: false, capture: true };
      function titik(e) { return (e.touches && e.touches[0]) || (e.changedTouches && e.changedTouches[0]) || e; }
      function kena(el, t, lebih) {
        var r = el.getBoundingClientRect();
        return t.clientX >= r.left - lebih && t.clientX <= r.right + lebih && t.clientY >= r.top - lebih && t.clientY <= r.bottom + lebih;
      }
      function batal() { if (tahan) { G.clearTimeout(tahan.jam); tahan.el.classList.remove('seret'); } tahan = null; }
      function awal(e) {
        var sentuh = e.type === 'touchstart', t = titik(e), el;
        if (sentuh) sentuhAkhir = Date.now();
        else if (Date.now() - sentuhAkhir < 1200 || e.button) return;      // mouse tiruan sesudah sentuhan
        batal();
        if (panel.classList.contains('on') || e.touches && e.touches.length > 1) return;
        el = st.tombol && kena(btn, t, 0) ? btn : st.fps && kena(fpsEl, t, 4) ? fpsEl : null;
        if (!el) return;
        tahan = { el: el, x: t.clientX, y: t.clientY, mouse: !sentuh, aktif: false };
        tahan.jam = G.setTimeout(function () {
          if (!tahan) return;
          tahan.aktif = true; tahan.el.classList.add('seret');
          try { if (G.TouchInput && G.TouchInput.clear) G.TouchInput.clear(); } catch (x) {}
          try { if (G.navigator && G.navigator.vibrate) G.navigator.vibrate(18); } catch (x) {}
        }, 450);
      }
      function gerak(e) {
        if (!tahan || (e.type === 'mousemove') !== tahan.mouse) return;
        var t = titik(e);
        if (!tahan.aktif) { if (Math.abs(t.clientX - tahan.x) + Math.abs(t.clientY - tahan.y) > 12) batal(); return; }
        e.preventDefault(); e.stopPropagation();
        tahan.p = { x: t.clientX / (G.innerWidth || 800), y: t.clientY / (G.innerHeight || 450) };
        letakkan(tahan.el, tahan.p);
      }
      function akhir(e) {
        if (!tahan || (e.type === 'mouseup') !== tahan.mouse) return;
        if (tahan.aktif) {
          abaikanSampai = Date.now() + 500;      // klik yang menyusul bukan perintah membuka menu
          if (tahan.p) { st.letak[tahan.el === btn ? 'menu' : 'fps'] = tahan.p; tulis(); }
        }
        batal();
      }
      T.addEventListener('touchstart', awal, { passive: true, capture: true });
      T.addEventListener('touchmove', gerak, opsi);
      T.addEventListener('touchend', akhir, opsi);
      T.addEventListener('touchcancel', batal, opsi);
      T.addEventListener('mousedown', awal, opsi);
      T.addEventListener('mousemove', gerak, opsi);
      T.addEventListener('mouseup', akhir, opsi);
      T.addEventListener('resize', letakSemua);
    }

    var jam = null, awalHitung = 0, awalWaktu = 0;
    function jalankanFps() {
      if (!st.fps) { if (jam) { G.clearInterval(jam); jam = null; } fpsEl.classList.remove('on'); return; }
      fpsEl.classList.add('on');
      if (!hitungDipasang && !lupJalan && G.requestAnimationFrame) { lupJalan = true; G.requestAnimationFrame(lupCadangan); }
      if (jam) return;
      awalHitung = banyakGambar(); awalWaktu = Date.now();
      fpsEl.textContent = '-- FPS';
      jam = G.setInterval(function () {
        var t = Date.now(), dt = t - awalWaktu;
        if (dt <= 0) return;
        var b = banyakGambar(), f = Math.max(0, Math.round((b - awalHitung) * 1000 / dt));
        awalHitung = b; awalWaktu = t;
        fpsEl.textContent = f + ' FPS';
        fpsEl.style.color = f >= 50 ? '#7dff9a' : (f >= 28 ? '#ffe27a' : '#ff8a8a');
      }, 500);
    }
    segarkan();
    jalankanFps();
    letakSemua();
  }
  D.readyState === 'loading' ? D.addEventListener('DOMContentLoaded', init) : init();
})(typeof window !== 'undefined' ? window : this);
"""
JS_OCG_MENU = JS_OCG_MENU.replace("__OCG_IKON__", IKON_MENU_GAME_B64)
