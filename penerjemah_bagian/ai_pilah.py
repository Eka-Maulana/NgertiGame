# Bagian dari penerjemah.py (ai_pilah). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# AI MEMILAH TEKS PER JALUR FIELD (Unity, Godot) + KAMUS JANGAN DITERJEMAHKAN (semua engine)
# ==========================================================
# Teks dikelompokkan per jalur field: Unity "Kelas:jalur" (mis. DialogueData:lines[].text), Godot
# "Godot:Tipe:properti" (mis. Godot:Label:text, Godot:Resource:lines.text). AI menilai
# KELOMPOK dari beberapa contoh nilainya (kalimat / nama / ui / teknis), bukan baris satu per satu, lalu satu
# keputusan berlaku untuk semua isi kelompok. AI tidak pernah melihat byte aset.
#
# Prinsip "kalau ragu, lewati":
#  - kelompok BARU (field yang aturan lama tidak ambil): diambil hanya bila penilai pertama sangat yakin "kalimat",
#    atau dua model berbeda sama-sama menilai "kalimat". Nama/label tidak pernah ditambah otomatis (sering dipakai
#    kode sebagai kunci). Selain itu dilewati.
#  - kelompok yang SUDAH diambil aturan lama: dibuang hanya bila dua model sama-sama menilai "teknis". Kalau ragu,
#    keputusan aturan lama dipakai (tidak mengurangi teks yang sekarang sudah diterjemahkan).
#  - tanpa key AI / AI gagal: hasil sama persis dengan sebelum fitur ini ada.
# Keputusan disimpan per game (ai_pilah.json) dan, bila terbukti, di pustaka bersama untuk game lain.
# Field yang dinilai teknis ditulis ke kamus jangan diterjemahkan (jangan_terjemah.txt) yang bisa diedit.
KAT_AI = ("kalimat", "nama", "ui", "teknis")
REL_AI_PILAH = "ai_pilah.json"
DIR_PUSTAKA = os.path.join(KERJA, "_pustaka")
AI_PILAH_BATCH = 20
AI_PILAH_MAKS_KELOMPOK = 400
AI_PILAH_CONTOH = 8
_RE_JAWAB_AI = re.compile(r"^\s*#?(\d+)\s*[|:]\s*(kalimat|nama|ui|teknis)\s*[|:]\s*(\d{1,3})", re.I | re.M)
_RE_GUID_AI = re.compile(r"\b[0-9a-fA-F]{32,}\b|\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                         r"[0-9a-fA-F]{12}\b")


def file_ai_pilah(pr):
    return os.path.join(pr.kerja, REL_AI_PILAH)


def file_pustaka_field():
    return os.path.join(DIR_PUSTAKA, "unity_field.json")


# ---------------- kamus jangan diterjemahkan (semua engine) ----------------
def file_jangan_terjemah(pr):
    return os.path.join(pr.kerja, "jangan_terjemah.txt")


def file_jangan_terjemah_bersama():
    return os.path.join(DIR_PUSTAKA, "jangan_terjemah.txt")


KEPALA_JT = (
    "# KAMUS JANGAN DITERJEMAHKAN. Satu baris per isi, '#' = catatan, baris kosong diabaikan.\n"
    "# Dicek paling awal saat Ambil teks: yang cocok tidak diambil, jadi tidak pernah dikirim ke penerjemah.\n"
    "#   teks biasa            baris yang isinya persis ini (huruf besar/kecil dibedakan)\n"
    "#   /regex/               baris yang cocok dengan regex Python, mis. /^SE_[0-9]+$/\n"
    "#   field: Kelas:jalur    (Unity) semua teks di field itu, mis. field: DialogueData:lines[].id\n"
    "# Blok 'otomatis' diisi AI saat Ambil teks (field yang dinilai kode/teknis). Hapus barisnya bila ternyata itu\n"
    "# teks yang tampil di game: keputusanmu diingat dan baris itu tidak ditulis lagi.\n")
AWAL_JT = "# --- otomatis: dinilai AI sebagai kode/teknis ---"
AKHIR_JT = "# --- akhir otomatis ---"


def urai_jangan_terjemah(teks):
    """-> {"persis": set, "regex": [(pola, rx)], "field": set, "salah": [baris]}"""
    out = {"persis": set(), "regex": [], "field": set(), "salah": []}
    for b in str(teks or "").splitlines():
        s = b.strip()
        if not s or s.startswith("#"):
            continue
        m = re.match(r"field\s*:\s*(\S.*)$", s, re.I)
        if m:
            out["field"].add(m.group(1).strip())
        elif len(s) > 2 and s.startswith("/") and s.endswith("/"):
            try:
                out["regex"].append((s, re.compile(s[1:-1])))
            except re.error:
                out["salah"].append(s)
        else:
            out["persis"].add(s)
    return out


def periksa_jangan_terjemah(teks):
    """Untuk aplikasi: -> (jumlah isi sah, [baris salah])."""
    a = urai_jangan_terjemah(teks)
    return len(a["persis"]) + len(a["regex"]) + len(a["field"]), a["salah"]


def _baca_teks_aman(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read()
    except OSError:
        return ""


def baca_jangan_terjemah(pr=None):
    """Kamus per game (bila pr) + kamus bersama digabung."""
    a = urai_jangan_terjemah(_baca_teks_aman(file_jangan_terjemah_bersama()))
    if pr is not None:
        b = urai_jangan_terjemah(_baca_teks_aman(file_jangan_terjemah(pr)))
        a["persis"] |= b["persis"]
        a["regex"] += b["regex"]
        a["field"] |= b["field"]
    return a


# Aturan bawaan (semua engine, selalu aktif, bisa dimatikan lewat pengaturan jangan_terjemah_bawaan): teks yang
# dipakai game sebagai nilai tetap. Pelajaran dari game nyata: nama bahasa di pemilih bahasa ("日本語", "English")
# dicocokkan kode dengan daftar bahasanya; akun media sosial dan kode bahasa bukan teks cerita (alamat web dan
# email sudah ditandai sebagai kunci oleh aturan lain).
NAMA_BAHASA_BAWAAN = {
    "English", "Japanese", "Chinese", "Korean", "Russian", "German", "French", "Spanish", "Italian", "Portuguese",
    "Indonesian", "Thai", "Vietnamese", "Polish", "Turkish", "Arabic", "Ukrainian", "Dutch", "Czech",
    "日本語", "简体中文", "繁體中文", "繁体中文", "中文", "한국어", "Русский", "Deutsch", "Français", "Español",
    "Italiano", "Português", "Português (Brasil)", "Bahasa Indonesia", "ภาษาไทย", "Tiếng Việt", "Polski", "Türkçe",
    "العربية", "Українська", "Nederlands", "Čeština", "English (US)", "English (UK)", "Simplified Chinese",
    "Traditional Chinese", "Chinese (Simplified)", "Chinese (Traditional)"}
_RE_JT_BAWAAN = [
    ("akun media sosial", re.compile(r"^\s*@[A-Za-z0-9_.]{2,30}\s*$")),
    ("kode bahasa", re.compile(r"^\s*[a-z]{2,3}([-_][A-Za-z]{2,4})?\s*$")),
]


def jangan_terjemah_bawaan(asli):
    """Alasan teks ditolak aturan bawaan, atau None."""
    if not SET.get("jangan_terjemah_bawaan", True):
        return None
    t = (asli or "").strip()
    if t in NAMA_BAHASA_BAWAAN:
        return "nama bahasa (dipakai pemilih bahasa game)"
    if len(t) <= 80:
        for nama, rx in _RE_JT_BAWAAN:
            if rx.match(t) and (nama != "kode bahasa" or "-" in t or "_" in t):
                return nama
    return None


def jangan_terjemah_tolak(jt, e, kunci=None):
    """Alasan entri ditolak kamus jangan diterjemahkan, atau None."""
    asli = e.get("original") or ""
    r = jangan_terjemah_bawaan(asli)
    if r:
        return f"aturan bawaan: {r}"
    if not jt:
        return None
    if asli.strip() in jt["persis"]:
        return "kamus jangan diterjemahkan (teks persis)"
    for pola, rx in jt["regex"]:
        if rx.search(asli):
            return f"kamus jangan diterjemahkan ({pola[:40]})"
    if jt["field"]:
        k = kunci if kunci is not None else kunci_ai(e)
        if k and k in jt["field"]:
            return f"kamus jangan diterjemahkan (field {k})"
    return None


def saring_jangan_terjemah(pr, entries):
    """Buang entri yang ada di kamus jangan diterjemahkan. -> (entries, jumlah dibuang)."""
    jt = baca_jangan_terjemah(pr)
    sisa = [e for e in entries if not jangan_terjemah_tolak(jt, e)]
    n = len(entries) - len(sisa)
    if n:
        print(f"  Kamus jangan diterjemahkan: {n} baris tidak diambil.")
    return sisa, n


def tambah_jangan_terjemah(path, baris):
    """Tambah baris [(isi, catatan)] ke blok otomatis file kamus (yang sudah ada tidak ditulis lagi). -> jumlah baru."""
    lama = _baca_teks_aman(path)
    ada = urai_jangan_terjemah(lama)
    sudah = ada["persis"] | {f"field: {f}" for f in ada["field"]} | {p for p, _ in ada["regex"]}
    baru = []
    for isi, cat in baris:
        if isi in sudah:
            continue
        sudah.add(isi)
        baru.append((f"# {cat}\n" if cat else "") + isi)
    if not baru:
        return 0
    if not lama.strip():
        lama = KEPALA_JT
    if AWAL_JT in lama and AKHIR_JT in lama:
        i = lama.index(AKHIR_JT)
        teks = lama[:i] + "\n".join(baru) + "\n" + lama[i:]
    else:
        teks = lama.rstrip("\n") + "\n\n" + AWAL_JT + "\n" + "\n".join(baru) + "\n" + AKHIR_JT + "\n"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(teks)
    os.replace(path + ".tmp", path)
    return len(baru)


def simpan_jangan_terjemah(path, teks):
    n, salah = periksa_jangan_terjemah(teks)
    if salah:
        raise ValueError("Regex tidak valid: " + "; ".join(salah[:3]))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(str(teks or ""))
    os.replace(path + ".tmp", path)
    return n


# ---------------- kunci kelompok per jalur field ----------------
def _jalur_umum(jalur):
    """["lines", 3, "text"] -> "lines[].text" (indeks larik disamakan supaya satu field = satu kelompok)."""
    out = ""
    for k in jalur:
        if isinstance(k, int):
            out += "[]"
        else:
            out += ("." if out else "") + str(k)
    return out


def kunci_ai(e):
    """Kunci kelompok entri: diisi engine saat Ekstrak (ai_kunci, mis. Godot) atau dihitung (Unity)."""
    return e.get("ai_kunci") or unity_kunci_field(e)


def unity_kunci_field(e):
    """Kunci kelompok 'Kelas:jalur' untuk entri MonoBehaviour, atau None bila entri tidak dinilai per field
    (tabel lokalisasi, skrip VN, komponen teks UI, teks kode, TextAsset, file lepas)."""
    f, p = str(e.get("file", "")), str(e.get("path", ""))
    if "::" not in f or f.endswith(("::lit", "::us")) or e.get("vn") or e.get("kelas") in KELAS_TEKS_UI:
        return None
    if str(e.get("grup", "")).startswith(("I2 Localization", "Tabel ")):
        return None
    kelas = e.get("kelas") or "MonoBehaviour"
    if p.startswith("t/"):
        try:
            jalur = json.loads(p[2:])
        except ValueError:
            return None
        if not isinstance(jalur, list) or not jalur:
            return None
        return f"{kelas}:{_jalur_umum(jalur)}"
    if p.startswith(("b/", "bb/")) and e.get("field"):
        return f"{kelas}:" + re.sub(r"\[\d+\]", "[]", str(e["field"]))
    return None


def kunci_tree(kelas, tree, jalur):
    """Kunci kelompok dari typetree: seperti _jalur_umum, tetapi elemen [SerializeReference] (RefIds[i] dengan
    type.class, mis. perintah skrip Naninovel 1.19+) diberi nama kelasnya: references.RefIds[PrintText].data.Text.value.
    Tanpa ini semua perintah (dialog, goto, set variabel) jatuh ke satu kelompok campur dan AI ragu."""
    out, node = "", tree
    for k in jalur:
        if isinstance(k, int):
            el = node[k] if isinstance(node, list) and 0 <= k < len(node) else None
            t = el.get("type") if isinstance(el, dict) else None
            nama = t.get("class") if isinstance(t, dict) else None
            out += f"[{nama}]" if isinstance(nama, str) and nama else "[]"
            node = el
        else:
            out += ("." if out else "") + str(k)
            node = node.get(k) if isinstance(node, dict) else None
    return f"{kelas or 'MonoBehaviour'}:{out}"


def kelas_tree(obj, tree):
    """Nama kelas skrip MonoBehaviour bertypetree (dari m_Script lewat MonoScript), kosong bila tidak terbaca."""
    s = tree.get("m_Script") if isinstance(tree, dict) else None
    if not isinstance(s, dict) or not s.get("m_PathID"):
        return ""
    try:
        sk = PETA_SKRIP[0].cari(obj, int(s.get("m_FileID") or 0), int(s["m_PathID"]))
        return sk[2] if sk else ""
    except Exception:
        return ""


def nilai_calon_layak(t):
    """String di field yang tidak diambil aturan lama yang layak dinilai AI: berhuruf, bukan id/jalur/GUID/kode,
    dan berbentuk kalimat (ada spasi) atau berhuruf Jepang/Cina/Korea."""
    s = (t or "").strip()
    if len(s) < 2 or len(s) > 4000 or not HURUF.search(s) or nilai_bukan_teks(s) or teks_kode_unity(s):
        return False
    if RE_JALUR_FILE.search(s) or _RE_GUID_AI.search(s) or _RE_KONTROL.search(s) or s[:1] in "{[<":
        return False
    return bool(" " in s or _RE_CJK.search(s))


def calon_kecil_layak(t):
    """String pendek (satu kata, "Ya", "Start") yang hanya diambil bila fieldnya terbukti berisi teks tampilan."""
    s = (t or "").strip()
    return 0 < len(s) <= 200 and bool(HURUF.search(s)) and not nilai_bukan_teks(s) and not teks_kode_unity(s) and not _RE_KONTROL.search(s) \
        and s[:1] not in "{[<" and not RE_JALUR_FILE.search(s)


def calon_tree(tree, diambil, kecil=False):
    """MonoBehaviour typetree: string di field yang tidak diambil -> [(jalur, teks)] untuk dinilai AI."""
    out = []

    def jalan(v, jalur, kunci):
        if isinstance(v, str):
            k = kunci.lower()
            if k in FIELD_LEWATI or k in ("m_name", "m_script"):
                return
            if json.dumps(jalur, ensure_ascii=False) not in diambil and (nilai_calon_layak(v) or (kecil and calon_kecil_layak(v))):
                out.append((jalur, v))
        elif isinstance(v, dict):
            for k, x in v.items():
                if k not in ("m_Script", "m_GameObject", "m_PathID", "m_FileID", "m_Name", "m_EditorClassIdentifier"):
                    jalan(x, jalur + [k], k)
        elif isinstance(v, list) and len(v) <= 20000:
            for i, x in enumerate(v):
                jalan(x, jalur + [i], kunci)
    jalan(tree, [], "")
    return out


def kelompokkan_field(entries):
    """-> {kunci: [entri]} untuk entri yang punya kunci field."""
    per = {}
    for e in entries:
        k = kunci_ai(e)
        if k:
            per.setdefault(k, []).append(e)
    return per


def contoh_kelompok(es, n=AI_PILAH_CONTOH):
    """Contoh nilai yang mewakili kelompok: berbeda-beda, tersebar dari awal sampai akhir, dan yang terpanjang."""
    unik = list(dict.fromkeys((e.get("ai_contoh") or e.get("original") or "").strip() for e in es if (e.get("original") or "").strip()))
    if len(unik) <= n:
        return unik
    pilih = [unik[round(i * (len(unik) - 1) / (n - 2))] for i in range(n - 1)]
    pilih.append(max(unik, key=len))
    return list(dict.fromkeys(pilih))[:n]


# ---------------- penilai AI ----------------
# Skema engine: pola jalur field yang sifatnya sudah pasti dari cara engine bekerja, diputuskan tanpa AI (lebih cepat
# dan tidak bergantung kuota). Kamus jangan diterjemahkan dan keputusan pengguna tetap menang. Petunjuk skema juga
# dikirim ke AI untuk kelompok lain. Pelajaran dari game nyata: perintah Naninovel dibedakan per kelas
# [SerializeReference]; ChoiceSummary pilihan dan defaultValue ManagedTextProvider adalah teks tampilan.
SKEMA_ENGINE = {
    "Unity": [
        (r"\[PrintText\]\.data\.Text\.value$", "kalimat", "Naninovel PrintText: dialog"),
        (r"\[AddChoice\]\.data\.(ChoiceSummary|Summary)\.value$", "kalimat", "Naninovel AddChoice: teks pilihan"),
        (r"^ManagedTextProvider:defaultValue$", "kalimat", "teks UI bawaan Naninovel"),
        (r"\[(CommentScriptLine|LabelScriptLine|DefineScriptLine)\]", "teknis", "komentar/label skrip Naninovel"),
        (r"\[(Goto|Gosub|Return|Stop|Wait|Jump|SetCustomVariable|Lipsync)\]", "teknis", "perintah alur Naninovel"),
        (r"\.(Path|ScriptPath|Label|AuthorId|SpeakerId|Id|Key|Tint|Appearance|Pose)\.value$", "teknis",
         "parameter perintah (jalur/id/kunci)"),
        (r":(m_ObjectArgumentAssemblyTypeName|m_TargetAssemblyTypeName|m_MethodName|m_StringArgument)$", "teknis",
         "UnityEvent (dipanggil kode)"),
        (r":(dateFormat|timeFormat|m_PathName|m_SceneName|sceneName|scenePath|resourcePath|assetPath)$", "teknis",
         "format/jalur yang dibaca kode"),
    ],
    "Godot": [
        (r":(name|animation|autoplay|script|resource_path|resource_name|scene_file_path|unique_name_in_owner|"
         r"theme_type_variation|layout_mode|process_mode)$", "teknis", "properti node yang dibaca engine"),
        (r"_path$|:path$|:file$", "teknis", "jalur file"),
        (r"^Godot:(Label|Button|RichTextLabel|LineEdit|TextEdit|CheckBox|CheckButton|LinkButton|MenuButton|"
         r"OptionButton|Label3D):(text|placeholder_text|tooltip_text|bbcode_text)$", "kalimat", "teks kontrol UI"),
    ],
}
_SKEMA_RX = {}


def skema_engine(engine, kunci):
    """-> (jenis 'kalimat'|'teknis', catatan) bila jalur field cocok skema engine, atau None."""
    if not SET.get("ai_pilah_skema", True):
        return None
    for pola, jenis, cat in SKEMA_ENGINE.get(engine, ()):
        rx = _SKEMA_RX.get(pola) or _SKEMA_RX.setdefault(pola, re.compile(pola))
        if rx.search(kunci or ""):
            return jenis, cat
    return None


SKEMA_PETUNJUK = {
    "Unity": "Petunjuk engine: pada skrip Naninovel, PrintText.Text adalah dialog dan AddChoice adalah pilihan; "
             "CommentScriptLine, LabelScriptLine, Goto, Path, AuthorId dan Id adalah teknis. Nama di field yang "
             "dibandingkan kode (pembicara, kunci warna, nama file) adalah teknis. Kelompok TabelSkrip:perintah berisi baris "
             "tabel skrip, sel dipisah ' | ': kalimat bila selnya jawaban yang dipilih pemain (Tea | Coffee); teknis bila "
             "argumen perintah (Mia | Smile, Rain | Start).",
    "Godot": "Petunjuk engine: text/tooltip_text pada kontrol UI adalah teks tampilan; name, animation, script, "
             "dan properti *_path adalah teknis. Item menu (item_N/text) dan judul tab tampil di layar.",
}

KET_KUNCI = {"Unity": "jalur field (Kelas:jalur; nama di dalam [..] adalah kelas objek di larik itu, mis. perintah "
                      "skrip visual novel seperti PrintText atau Goto)",
             "Godot": "jalur properti (Godot:Tipe node atau resource:properti, '?' = tipe tidak diketahui)"}


def _prompt_pilah(kelompok, bahasa, engine="Unity"):
    baris = []
    for i, (k, n, contoh) in enumerate(kelompok, 1):
        baris.append(f"{i}| {k} | {n} string")
        for c in contoh:
            c = re.sub(r"\s+", " ", c).strip()
            baris.append("   - " + json.dumps(c[:120] + ("…" if len(c) > 120 else ""), ensure_ascii=False))
    return (f"Kamu memeriksa isi field di aset game {engine} sebelum diterjemahkan. Tiap kelompok berisi "
            f"{KET_KUNCI.get(engine, 'jalur field')}, jumlah string, dan contoh nilainya. Tentukan jenis kelompok:\n"
            "kalimat = dialog, cerita, deskripsi, pesan, atau teks lain yang dibaca pemain\n"
            "nama = nama tokoh, benda, atau tempat yang tampil di layar\n"
            "ui = label tombol atau menu yang tampil di layar\n"
            "teknis = id, kunci, nama file/aset/scene/animasi/suara, perintah skrip, nama variabel, atau nilai lain "
            "yang dibaca kode (mengubahnya bisa merusak game)\n"
            "Nilai jalur field dan bentuk contohnya. Bila ragu, beri yakin rendah.\n"
            + (SKEMA_PETUNJUK[engine] + "\n" if engine in SKEMA_PETUNJUK else "")
            + f"Bahasa sumber game: {bahasa}.\n"
            "Balas HANYA satu baris per kelompok dengan format nomor|jenis|yakin (yakin 0-100), tanpa penjelasan.\n\n"
            + "\n".join(baris))


def urai_jawaban_pilah(teks, jumlah):
    """-> {indeks (0-based): (jenis, yakin)}"""
    out = {}
    for m in _RE_JAWAB_AI.finditer(teks or ""):
        i = int(m.group(1)) - 1
        if 0 <= i < jumlah and i not in out:
            out[i] = (m.group(2).lower(), max(0, min(100, int(m.group(3)))))
    return out


def ada_key_ai():
    return bool(os.environ.get("PENERJEMAH_TES") or SET.get("gemini_keys") or SET.get("groq_keys")
                or SET.get("openrouter_keys") or SET.get("penyedia_lain"))


def nilai_kelompok_ai(kelompok, bahasa, hindari=None, engine="Unity"):
    """kelompok: [(kunci, jumlah, contoh)] -> ({kunci: (jenis, yakin, model)}, model_terpakai). Gagal -> {}.
    Waktu tunggu limit dibatasi pendek: Ambil teks tidak boleh tertahan lama hanya karena kuota AI sedang penuh."""
    hasil, dipakai = {}, set()
    lama = {k: SET.get(k) for k in ("maks_panggil", "maks_tunggu", "maks_tunggu_macet")}
    SET.update({"maks_panggil": 150, "maks_tunggu": 90, "maks_tunggu_macet": 60})
    try:
        return _nilai_kelompok_ai(kelompok, bahasa, hindari, hasil, dipakai, engine)
    finally:
        for k, v in lama.items():
            if v is None:
                SET.pop(k, None)
            else:
                SET[k] = v


def _nilai_kelompok_ai(kelompok, bahasa, hindari, hasil, dipakai, engine="Unity"):
    for a in range(0, len(kelompok), AI_PILAH_BATCH):
        pot = kelompok[a:a + AI_PILAH_BATCH]
        try:
            teks, label, st = panggil_ai(_prompt_pilah(pot, bahasa, engine), suhu=0.1, baris=len(pot),
                                         hindari=set(hindari or ()))
        except KeyboardInterrupt:
            raise
        except Exception as ex:
            print(f"  [AI pilah] gagal dipanggil ({ex.__class__.__name__}); kelompok ini memakai aturan lama.")
            break
        if st != "OK" or not teks:
            print("  [AI pilah] AI tidak tersedia (kuota/key); kelompok sisanya memakai aturan lama.")
            break
        dipakai.add(label)
        for i, (j, y) in urai_jawaban_pilah(teks, len(pot)).items():
            hasil[pot[i][0]] = (j, y, label)
    return hasil, dipakai


def putuskan_kelompok(j1, j2, asal, ambang):
    """j1/j2: (jenis, yakin, model) atau None. asal: 'diambil' (aturan lama sudah mengambil) | 'calon'.
    -> 'ambil' | 'lewati' | 'tetap' (pakai keputusan aturan lama) | 'ragu' (calon: dilewati) | None (perlu j2)."""
    if j1 is None:
        return "tetap" if asal == "diambil" else "ragu"
    t1 = j1[0] != "teknis"
    if asal == "calon":
        if j1[0] == "kalimat" and j1[1] >= ambang:
            return "ambil"
        if not t1 and j1[1] >= ambang:
            return "lewati"
        if j2 is None:
            return None
        if j1[0] == "kalimat" and j2[0] == "kalimat":
            return "ambil"
        if not t1 and j2[0] == "teknis":
            return "lewati"
        return "ragu"
    if t1:                                          # sudah diambil dan penilai pertama setuju itu teks
        return "tetap"
    if j2 is None:
        return None
    return "lewati" if j2[0] == "teknis" else "tetap"


def _ap_baca_json(path, bawaan):
    try:
        d = baca_json(path)
        return d if isinstance(d, type(bawaan)) else bawaan
    except Exception:
        return bawaan


def _kunci_bersama(k):
    """Kunci yang aman dipakai game lain: kelas skrip / tipe diketahui (bukan MonoBehaviour umum atau '?')."""
    return bool(k) and not k.startswith(("MonoBehaviour:", "Godot:?:", AWAL_TABEL))


def _nama_game(pr):
    return getattr(pr, "nama", "") or os.path.basename(getattr(pr, "folder", "") or "")


def unity_ai_pilah(pr, entries, calon):
    return ai_pilah(pr, entries, calon, "Unity")


def ai_pilah(pr, entries, calon, engine="Unity"):
    """entries: hasil aturan lama; calon: entri dari field yang tidak diambil (bertanda ai_kunci).
    -> entries baru (kelompok teknis dibuang, kelompok kalimat dari calon ditambahkan)."""
    jt = baca_jangan_terjemah(pr)
    jt_game = urai_jangan_terjemah(_baca_teks_aman(file_jangan_terjemah(pr)))
    jt_bersama = urai_jangan_terjemah(_baca_teks_aman(file_jangan_terjemah_bersama()))
    simpan = _ap_baca_json(file_ai_pilah(pr), {})
    cache = simpan.get("kelompok") if isinstance(simpan.get("kelompok"), dict) else {}
    pustaka = _ap_baca_json(file_pustaka_field(), {})
    ambang = int(SET.get("ai_pilah_yakin", 80))
    per_lama = kelompokkan_field(entries)
    per_calon = kelompokkan_field(calon)
    keputusan, sumber = {}, {}

    for k in list(per_lama) + [x for x in per_calon if x not in per_lama]:
        c = cache.get(k) or {}
        if k in jt["field"]:
            keputusan[k], sumber[k] = "lewati", "kamus"
            continue
        if c.get("ditulis") and k not in jt_game["field"]:
            keputusan[k], sumber[k] = "ambil" if k in per_calon else "tetap", "pengguna"   # baris otomatis dihapus
            continue
        sk = skema_engine(engine, k)
        if sk:
            if sk[0] == "teknis":
                keputusan[k] = "lewati"
            else:
                keputusan[k] = "tetap" if k in per_lama else "ambil"
            sumber[k] = "skema"
            continue
        p = pustaka.get(k) or {}
        if p.get("ditulis") and k not in jt_bersama["field"] and p.get("keputusan") == "lewati":
            p = {}                                      # pengguna menghapusnya dari kamus bersama
        if c.get("keputusan") in ("ambil", "lewati", "tetap", "ragu"):
            keputusan[k], sumber[k] = c["keputusan"], c.get("sumber", "ai")
        elif p.get("keputusan") in ("ambil", "lewati"):
            keputusan[k], sumber[k] = p["keputusan"], "pustaka"

    perlu = [k for k in list(per_lama) + list(per_calon) if k not in keputusan]
    perlu = list(dict.fromkeys(perlu))
    perlu.sort(key=lambda k: -len(per_lama.get(k) or per_calon.get(k) or []))
    if len(perlu) > AI_PILAH_MAKS_KELOMPOK:
        print(f"  [AI pilah] {len(perlu)} kelompok field; {AI_PILAH_MAKS_KELOMPOK} terbesar dinilai, sisanya memakai "
              "aturan lama.")
        perlu = perlu[:AI_PILAH_MAKS_KELOMPOK]
    nilai1, nilai2 = {}, {}
    if perlu and SET.get("ai_pilah", True) and ada_key_ai():
        bahasa = SET.get("bahasa_sumber", "Jepang")
        daftar = [(k, len(per_lama.get(k) or per_calon[k]), contoh_kelompok(per_lama.get(k) or per_calon[k]))
                  for k in perlu]
        print(f"  [AI pilah] menilai {len(daftar)} kelompok field {engine}...")
        nilai1, model1 = nilai_kelompok_ai(daftar, bahasa, engine=engine)
        kedua = [x for x in daftar if x[0] in nilai1 and putuskan_kelompok(
            nilai1[x[0]], None, "diambil" if x[0] in per_lama else "calon", ambang) is None]
        if kedua:
            nilai2, _ = nilai_kelompok_ai(kedua, bahasa, hindari=model1, engine=engine)
        for k in perlu:
            if k not in nilai1:
                continue                                # AI tidak menjawab: tidak disimpan, dicoba lagi lain kali
            asal = "diambil" if k in per_lama else "calon"
            kp = putuskan_kelompok(nilai1[k], nilai2.get(k), asal, ambang)
            if kp is None:
                kp = "tetap" if asal == "diambil" else "ragu"
            keputusan[k], sumber[k] = kp, "ai"
            es = per_lama.get(k) or per_calon[k]
            cache[k] = {"keputusan": kp, "sumber": "ai", "asal": asal, "n": len(es),
                        "j1": list(nilai1[k]), "j2": list(nilai2[k]) if k in nilai2 else None,
                        "contoh": contoh_kelompok(es, 3), "t": int(time.time())}

    # kelompok teknis ke kamus jangan diterjemahkan (per game; dua penilai sepakat -> juga pustaka bersama)
    tulis_game, tulis_bersama = [], []
    for k, kp in keputusan.items():
        c = cache.get(k)
        if kp != "lewati" or sumber.get(k) != "ai" or not c or c.get("ditulis"):
            continue
        cth = ", ".join(json.dumps(x[:40], ensure_ascii=False) for x in (c.get("contoh") or [])[:2])
        tulis_game.append((f"field: {k}", f"{c.get('n', 0)} string, mis. {cth}"))
        c["ditulis"] = True
        j1, j2 = c.get("j1"), c.get("j2")
        if _kunci_bersama(k) and j1 and j2 and j1[0] == "teknis" and j2[0] == "teknis":
            p = pustaka.setdefault(k, {})
            p.update({"keputusan": "lewati", "ditulis": True, "t": int(time.time())})
            p["game"] = list(dict.fromkeys((p.get("game") or []) + [_nama_game(pr)]))[-5:]
            tulis_bersama.append((f"field: {k}", f"dua model menilai teknis ({_nama_game(pr)})"))
    if tulis_game:
        tambah_jangan_terjemah(file_jangan_terjemah(pr), tulis_game)
    if tulis_bersama:
        tambah_jangan_terjemah(file_jangan_terjemah_bersama(), tulis_bersama)
        try:
            os.makedirs(DIR_PUSTAKA, exist_ok=True)
            simpan_json(file_pustaka_field(), pustaka)
        except OSError:
            pass

    pr._ai_pilah_daun = {re.split(r"[.:]", k.replace("[]", ""))[-1] for k, kp in keputusan.items()
                         if k in per_calon and kp in ("ambil", "lewati")}
    # terapkan
    buang = {k for k, kp in keputusan.items() if kp == "lewati" and k in per_lama}
    hasil = [e for e in entries if not (kunci_ai(e) in buang)]
    n_tambah = 0
    for k, es in per_calon.items():
        if keputusan.get(k) != "ambil" or k in per_lama:
            continue
        for e in es:
            if not k.startswith(AWAL_TABEL) and not nilai_calon_layak(e.get("original")):     # pencilan di kelompok kalimat (jalur, GUID, kode)
                continue
            if not k.startswith(AWAL_TABEL):                 # sel tabel bukan field typetree: tidak ikut uji muat per field
                e["ai_pilah"] = k
            e.pop("ai_contoh", None)
            hasil.append(e)
            n_tambah += 1
    hit = Counter(keputusan.values())
    tulis_kelompok_ai(pr, per_lama, per_calon, keputusan, sumber, cache)
    try:
        os.makedirs(pr.kerja, exist_ok=True)
        simpan_json(file_ai_pilah(pr), {"versi": 1, "kelompok": cache,
                                         "ringkas": {"ambil": hit.get("ambil", 0), "lewati": hit.get("lewati", 0),
                                                     "ragu": hit.get("ragu", 0), "tetap": hit.get("tetap", 0),
                                                     "ditambah": n_tambah, "dibuang": len(entries) - len(
                                                         [e for e in entries if kunci_ai(e) not in buang])}})
    except OSError:
        pass
    if keputusan:
        n_buang = len(entries) - (len(hasil) - n_tambah)
        print(f"  [AI pilah] {len(keputusan)} kelompok field: {n_tambah} baris ditambah dari field baru, "
              f"{n_buang} baris teknis dibuang, {hit.get('ragu', 0)} kelompok ragu dilewati.")
    return hasil


def tulis_kelompok_ai(pr, per_lama, per_calon, keputusan, sumber, cache):
    """ai_pilah_kelompok.txt: semua kelompok field + keputusan + contoh (ikut laporan masalah, untuk diagnosis)."""
    def v(j):
        return f"{j[0]} {j[1]}% ({j[2]})" if j else "-"
    baris = ["# keputusan | sumber | asal | jumlah | penilai 1 | penilai 2 | kunci | contoh"]
    semua = list(per_lama) + [k for k in per_calon if k not in per_lama]
    semua.sort(key=lambda k: -len(per_lama.get(k) or per_calon.get(k) or []))
    for k in semua:
        es = per_lama.get(k) or per_calon[k]
        c = cache.get(k) or {}
        cth = " ¦ ".join(re.sub(r"\s+", " ", x)[:60] for x in contoh_kelompok(es, 4))
        baris.append(" | ".join([keputusan.get(k, "belum dinilai"), sumber.get(k, "-"),
                                 "diambil" if k in per_lama else "calon", str(len(es)), v(c.get("j1")), v(c.get("j2")),
                                 k, cth]))
    try:
        with open(os.path.join(pr.kerja, "ai_pilah_kelompok.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(baris) + "\n")
    except OSError:
        pass


def ai_pilah_ringkas(pr):
    """Untuk aplikasi: ringkasan + daftar keputusan per kelompok."""
    d = _ap_baca_json(file_ai_pilah(pr), {})
    kel = d.get("kelompok") if isinstance(d.get("kelompok"), dict) else {}
    daftar = [{"kunci": k, "keputusan": v.get("keputusan"), "asal": v.get("asal"), "n": v.get("n", 0),
               "j1": v.get("j1"), "j2": v.get("j2"), "contoh": (v.get("contoh") or [])[:3]}
              for k, v in kel.items()]
    urut = {"ambil": 0, "lewati": 1, "ragu": 2, "tetap": 3}
    daftar.sort(key=lambda x: (urut.get(x["keputusan"], 9), -int(x["n"] or 0)))
    return {"ringkas": d.get("ringkas") or {}, "kelompok": daftar[:300], "jumlah": len(daftar)}


def ai_pilah_lupakan(pr):
    """Hapus keputusan AI game ini (dinilai ulang saat Ambil teks berikutnya). Kamus tidak disentuh."""
    try:
        os.remove(file_ai_pilah(pr))
        return True
    except OSError:
        return False


# ---------------- uji muat setelah Inject + batal otomatis ----------------
def pustaka_terbukti(pr, kunci):
    """Kelompok kalimat dari AI yang lolos Inject + uji muat -> pustaka bersama (dipakai game lain tanpa tanya AI)."""
    kunci = [k for k in kunci if _kunci_bersama(k)]
    if not kunci:
        return 0
    pustaka = _ap_baca_json(file_pustaka_field(), {})
    n = 0
    for k in kunci:
        p = pustaka.setdefault(k, {})
        if p.get("keputusan") == "lewati":
            continue
        if p.get("keputusan") != "ambil":
            n += 1
        p.update({"keputusan": "ambil", "t": int(time.time())})
        p["game"] = list(dict.fromkeys((p.get("game") or []) + [_nama_game(pr)]))[-5:]
    try:
        os.makedirs(DIR_PUSTAKA, exist_ok=True)
        simpan_json(file_pustaka_field(), pustaka)
    except OSError:
        return 0
    return n


def unity_uji_muat_berkas(pr, bagian, rel, objek):
    """Buka file aset hasil Inject dari disk seperti saat dimuat (XOR/WebGL dibuka, UnityPy memuat ulang) dan baca
    tiap objek yang diubah. objek: {path_id: 't' (typetree) | 'b' (biner) | 'ta'}. -> None bila lolos, atau alasan."""
    try:
        data = xor_buka(_gabung(list(bagian)), os.path.join(pr.root, rel), "bundle", pr)
        data, _ = webgl_buka(data)
        env = _env_dari(data)
        ketemu = set()
        for obj in env.objects:
            j = objek.get(obj.path_id)
            if j is None:
                continue
            ketemu.add(obj.path_id)
            if j == "t":
                obj.read_typetree()
            elif j == "b":
                obj.get_raw_data()
            else:
                obj.read()
        hilang = set(objek) - ketemu
        if hilang:
            return f"{len(hilang)} objek hilang"
    except Exception as ex:
        return f"{ex.__class__.__name__}: {str(ex)[:60]}"
    return None


def unity_uji_muat(pr, entries, lap, ulang):
    """Uji muat file aset yang berisi terjemahan dari kelompok tambahan AI. Gagal -> file disuntik ulang tanpa
    kelompok itu (dari salinan asli), kelompoknya ditandai 'lewati' + masuk kamus. ulang(entries, lap) = Inject biasa.
    -> (jumlah file dibatalkan, kunci yang lolos)."""
    per = {}
    for e in entries:
        k = e.get("ai_pilah")
        if not k or not (e.get("translation") or "").strip() or e["translation"] == e.get("original"):
            continue
        f = str(e.get("file", ""))
        if "::" not in f:
            continue
        rel, pid = f.rsplit("::", 1)
        try:
            pid = int(pid)
        except ValueError:
            continue
        per.setdefault(rel, {"obj": {}, "kunci": set()})
        per[rel]["obj"][pid] = "t" if str(e.get("path", "")).startswith("t/") else "b"
        per[rel]["kunci"].add(k)
    if not per:
        return 0, set()
    peta = dict(UnitySumber(pr).daftar)
    gagal, lolos = {}, set()
    for rel, isi in per.items():
        if rel not in peta:
            continue
        alasan = unity_uji_muat_berkas(pr, peta[rel], rel, isi["obj"])
        if alasan:
            gagal[rel] = alasan
        else:
            lolos |= isi["kunci"]
    n = 0
    for rel, alasan in gagal.items():
        kunci = per[rel]["kunci"]
        print(f"  [!] Uji muat {rel} gagal ({alasan}): {len(kunci)} kelompok tambahan AI dibatalkan, "
              "file disuntik ulang dari salinan asli.")
        bagian = peta[rel]
        sisa = [e for e in entries if str(e.get("file", "")).rsplit("::", 1)[0] == rel and e.get("ai_pilah") not in kunci]
        for e in entries:
            if str(e.get("file", "")).rsplit("::", 1)[0] == rel and e.get("ai_pilah") in kunci:
                lap.lewati(e, f"uji muat gagal setelah Inject ({alasan}) -> kelompok AI dibatalkan, asli dipakai")
        for p in bagian:                                 # kembalikan dulu ke asli: bila sisa kosong, inilah hasilnya
            a = pr._dest(p)
            if os.path.exists(a):
                shutil.copyfile(a, p)
        if sisa:
            ulang(sisa, lap)
        n += 1
        tandai_ai_gagal(pr, kunci, alasan)
    lolos -= {k for rel in gagal for k in per[rel]["kunci"]}
    return n, lolos


def tandai_ai_gagal(pr, kunci, alasan):
    simpan = _ap_baca_json(file_ai_pilah(pr), {})
    cache = simpan.setdefault("kelompok", {})
    baris = []
    for k in kunci:
        c = cache.setdefault(k, {"asal": "calon"})
        c.update({"keputusan": "lewati", "sumber": "uji_muat", "ditulis": True, "t": int(time.time())})
        baris.append((f"field: {k}", f"uji muat gagal setelah Inject ({alasan[:60]})"))
    try:
        simpan_json(file_ai_pilah(pr), simpan)
    except OSError:
        pass
    tambah_jangan_terjemah(file_jangan_terjemah(pr), baris)
