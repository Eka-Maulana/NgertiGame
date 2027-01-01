# Bagian dari penerjemah.py (teks_per_bagian). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# PENYIMPANAN TEKS PER BAGIAN  (_kerja/<game>/teks/...)
# ==========================================================
import functools
NAMA_DB_INDO = {"actors": "aktor", "classes": "kelas", "skills": "skill", "items": "item", "weapons": "senjata",
                "armors": "armor", "enemies": "musuh", "states": "status"}
INFO_JENIS = {   # jenis -> (fitur untuk menu editor, keterangan)
    "dialog": (["grup", "pembicara", "bungkus", "wajah"],
               "Percakapan. Kolom 'pembicara' boleh dikoreksi (dipakai AI untuk gaya bicara)."),
    "pilihan": (["grup"], "Pilihan jawaban. Usahakan singkat agar muat di jendela pilihan."),
    "nama": (["grup", "batas_panjang"], "Nama tokoh/pembicara, Ubah Nama/Julukan/Profil."),
    "menu": (["grup", "batas_panjang", "cek_kembar"], "Istilah menu, perintah, parameter, pesan battle, nama peta, judul game."),
    "database": (["grup", "batas_panjang", "cek_kembar"],
                 "Database. Nama yang dipakai script/plugin dipindah ke perlu_tinjau/database_dirujuk.json."),
    "plugin": (["grup"], "Teks di plugin JavaScript yang aman diubah."),
    "bahasa_lain": (["grup", "kembalikan_ke_bagian"], "Baris yang bukan bahasa sumber; dibiarkan apa adanya."),
    "tinjau": (["grup", "setujui", "alasan", "lokasi_rujukan"],
               "Belum diterjemahkan/disuntik sampai disetujui (\"boleh\": true)."),
    "dilewati": (["grup"], "Hanya kode/angka/simbol, data biner, atau baris kode game menurut saringan engine "
                           "(susunan potret, nama file, nama variabel, potongan skrip, kode warna; lihat 'alasan_kode'): "
                           "disalin apa adanya, tidak dikirim ke AI/mesin, tidak diubah saat Inject."),
    "tabel": (["grup", "batas_panjang"], "Tabel terjemahan bawaan game: isi satu bahasa yang ada diganti bahasa Indonesia "
              "(di dalam game pilih bahasa itu)."),
    "lolos": (["grup"], "Teks yang tampil di game tetapi tidak ikut terambil (dibuat plugin/kode game), tertangkap saat Uji main. "
              "RPG Maker MV/MZ: diterjemahkan lewat plugin kecil OCT_TeksLolos.js yang mengganti teks itu saat game berjalan."),
    "lainnya": (["grup"], "Teks lain."),
}
REL_TINJAU = "perlu_tinjau/skrip_dan_komentar.json"
REL_DIRUJUK = "perlu_tinjau/database_dirujuk.json"
GRUP_SISTEM = [(r"game_?title", "Judul game"), (r"currency", "Mata uang"), (r"elements", "Elemen"),
               (r"skill_?types", "Tipe skill"), (r"weapon_?types", "Tipe senjata"), (r"armor_?types", "Tipe armor"),
               (r"equip_?types|etypes", "Tipe equip"), (r"commands", "Perintah menu"), (r"basic", "Istilah dasar"),
               (r"params", "Parameter"), (r"messages", "Pesan battle & sistem"), (r"words", "Istilah menu"),
               (r"display_?name", "Nama peta")]


@functools.lru_cache(maxsize=2048)
def aman_file(n, maks=48):
    """Nama file yang aman & tetap terbaca (huruf Jepang boleh)."""
    n = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", str(n)).strip(" ._")
    n = re.sub(r"\s+", "_", n)
    return (n[:maks] or "tanpa_nama")


@functools.lru_cache(maxsize=2048)
def _stem(f):
    return os.path.splitext(os.path.basename(f or ""))[0]


def grup_dari_path(e):
    """Judul grup bila ekstraktor tidak memberi: diturunkan dari path."""
    p, low = e.get("path", ""), _stem(e.get("file", "")).lower()
    if low == "system" or p.lstrip("/").startswith(("terms", "@terms", "@words")) or re.search(r"display_?name", p, re.I):
        for pola_, judul in GRUP_SISTEM:
            if re.search(pola_, p, re.I):
                return judul
        return "Sistem"
    m = re.search(r"events/(\d+)/@?pages/(\d+)", p)
    if m:
        return f"Event {m.group(1)} • halaman {int(m.group(2)) + 1}"
    m = re.match(r"^/?(\d+)/@?pages/(\d+)", p)
    if m and low == "troops":
        return f"Troop #{m.group(1)} • halaman {int(m.group(2)) + 1}"
    m = re.match(r"^/?(\d+)/", p)
    if m:
        return f"#{m.group(1)}"
    return "(umum)"


# Baris kode aset: susunan potret/sprite, jalur sumber daya, daftar parameter yang tersimpan sebagai string biasa
# (umum di MonoBehaviour Unity), mis. "Queen.{q_default},BASE/HD/FC+NOSE,BASE/HD/FC/EYE>SAD". Bukan kalimat: bila
# diterjemahkan, potret/sprite gagal dimuat. Sengaja ketat: dialog normal hampir selalu berspasi/bertanda baca biasa.
_RE_TOKEN_KODE = re.compile(r"[\w.{}\[\]/<>+\-=:#@*~$%]+", re.A)
_RE_JALUR_BESAR = re.compile(r"(?:^|[^A-Za-z0-9_])[A-Z0-9_]{2,}(?:/[A-Za-z0-9_\-]+)+", re.A)


def _token_kode(t):
    """Satu potongan (dipisah koma) tampak seperti kode: jalur berhuruf besar, >=2 garis miring, '>' antar kata,
    placeholder {nama} atau nama=nilai."""
    return bool(_RE_JALUR_BESAR.search(t) or t.count("/") >= 2 or re.search(r"\w>\w", t)
                or re.search(r"\{[A-Za-z_]\w*\}", t) or re.search(r"\w=\w", t))


def baris_kode_aset(s):
    """True bila string adalah baris kode/susunan aset (lihat di atas), bukan teks untuk pemain."""
    if not s or not s.isascii() or not ("/" in s or ">" in s or "{" in s):
        return False
    s = re.sub(r"\s*([,;|])\s*", r"\1", s.strip())
    if len(s) < 6 or re.search(r"\s", s) or not s.isascii() or not re.search(r"[/>{]", s):
        return False
    tok = [t for t in re.split(r"[,;|]", s) if t]
    if not tok or not all(_RE_TOKEN_KODE.fullmatch(t) for t in tok):
        return False
    if len(tok) == 1:                      # satu jalur: >=3 garis miring, atau >=2 ditambah operator > / +
        t = tok[0]
        return bool(re.fullmatch(r"[\w.\-]+(?:/[\w.\-]+){3,}", t, re.A)
                    or (t.count("/") >= 2 and re.search(r"\w[>+]\w", t) and _RE_JALUR_BESAR.search(t)))
    n = sum(_token_kode(t) for t in tok)
    return n >= 2 and n * 2 >= len(tok)


# ---------- Saringan per engine ----------
# Setiap extractor sudah memilih string yang mirip teks, tapi tabel string mentah (Unity, Godot, Wolf, GameMaker,
# engine VN berkas biner) tetap bisa membawa nama file, pengenal, potongan kode, kode warna, hash, atau baris yang isinya
# hanya kode tampilan. Baris seperti itu tidak perlu diterjemahkan dan bisa merusak game bila diubah, jadi dipindah ke
# bagian Dilewati (teks asli dipakai) dengan alasannya. Semua aturan sengaja ketat: kalimat biasa hampir selalu
# berspasi atau bertanda baca, dan editor bisa mengembalikan baris mana pun ("Bukan kode: terjemahkan").
_EXT_ASET = ("png|jpe?g|webp|bmp|tga|gif|psd|dds|ktx|ogg|opus|wav|mp3|m4a|aac|flac|mid|midi|mp4|webm|ogv|avi|wmv|mpe?g|"
             "mov|ttf|otf|ttc|fnt|woff2?|ks|tjs|txt|json|csv|tsv|xml|ya?ml|ini|cfg|dat|bin|ast|lua|js|rpy|rpyc|rpa|scn|psb|"
             "pbd|tlg|tscn|scn|tres|res|gd|gdc|shader|anim|prefab|asset|mat|unity|cs|sav|ybn|ws2|mjo|ss|hcb|ani|amv|ain|"
             "exe|dll|so|xp3|arc|pak|pck|nsa|sar|pfs|int|rvdata2?|rxdata|lmu|ldb|lsd|mps|dbtype|project|common|"
             "efkefc|efk|spine|skel|atlas|live2d|moc3?|model3\\.json|motion3\\.json|exp3\\.json")
_RE_S_FILE = re.compile(r"^(?:(?:res|user|uid|https?|file|ftp)://\S*|[A-Za-z]:\\\S*|"
                        r"(?:[\w\-.\u3040-\u30ff\u3400-\u9fff]+[/\\])*[\w\-.\u3040-\u30ff\u3400-\u9fff]+\.(?:" + _EXT_ASET + r"))$",
                        re.I)
_RE_S_IDENT = re.compile(
    r"_?[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+_?"          # bg_room, SE_DOOR_01, chr_haruka
    r"|[a-z]{1,8}\d{2,}[a-z]?\d*"                          # bg01, ev012a, se03
    r"|[a-z][a-z0-9]*(?:\.[a-z_][a-z0-9_]*){2,}"            # ui.menu.title
    r"|[a-z]{2,}(?:[A-Z][a-z0-9]*)+"                        # playerName, onClick
    r"|(?:[A-Z][a-z0-9]+){3,}"                             # PlayerNameText
    r"|[A-Z][A-Za-z0-9]*(?:\.[A-Z][A-Za-z0-9]*){2,}")      # UnityEngine.UI.Text
_RE_S_KODE_OP = re.compile(r"==|!=|&&|\|\||\+=|-=|\*=|=>|\)\s*\{|\}\s*else\b|;\s*\}")
_RE_S_KODE_SIRI = re.compile(
    r"^(?:var|let|const|local)\s+[A-Za-z_$][\w$]*\s*=|^(?:function|func|def)\s+[A-Za-z_]\w*\s*\(|^function\s*\("
    r"|^[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*\([^()]*\)(?:\.[A-Za-z_]\w*\([^()]*\))*;?$")      # fungsi(1, 2);
_RE_S_ISI = re.compile(r"^([^\s=]+)\s*[-+*/]?=\s*(\S+|\"[^\"]*\"|'[^']*')\s*;?$")                  # a.b = 1
_RE_S_TJS = re.compile(r"^&?(?:f|sf|tf|mp|kag|global|game|sys)\.[\w\u3040-\u30ff\u3400-\u9fff.\[\]'\"]+")
_RE_S_WARNA = re.compile(r"^(?:#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})|(?:rgba?|hsla?)\([\d.,\s%]+\))$")
_RE_S_HASH = re.compile(r"^(?:[0-9a-fA-F]{16,}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|"
                        r"(?=[A-Za-z0-9+/]*\d)(?=[A-Za-z0-9+/]*[a-z])(?=[A-Za-z0-9+/]*[A-Z])[A-Za-z0-9+/]{24,}={0,2})$")
_RE_S_TAG = re.compile(r"</?[A-Za-z][\w\-]*(?:=[^<>\s]*)?(?:\s+[\w\-:]+\s*=\s*(?:\"[^\"<>]*\"|'[^'<>]*'|[^\s<>]+))*\s*/?>")
_RE_S_HURUF = re.compile(r"[^\W\d_]")                  # huruf aksara apa pun (Latin, Jepang, Korea, Sirilik, ...)
_RE_S_KALIMAT = re.compile(r"[\s。、！？!?「」『』（）…―～,.]")
_RE_S_LABEL_JP = re.compile(r"^[\w\u3040-\u30ff\u3400-\u9fff\uff10-\uff5a]+$")
_RE_S_AWALAN = re.compile(r"^[@$%][A-Za-z_\u3040-\u30ff\u3400-\u9fff][\w.\u3040-\u30ff\u3400-\u9fff]*$")
_RE_S_NODE = re.compile(r"^(?:\.\.?/)+[\w@%]+(?:/[\w@%]+)*$|^[A-Za-z_@%][\w@]*(?:/[A-Za-z_@%][\w@]*)+$", re.A)
_RE_S_JALUR_UE = re.compile(r"^/(?:Game|Script|Engine|Plugins?)/\S+$")
# Unity: nama tipe/assembly .NET yang tersimpan di data MonoBehaviour ("UnityEngine.Object, UnityEngine",
# "System.Collections.Generic.List`1[[System.String, mscorlib]]") dan teks bawaan komponen UI yang belum diganti
# pembuat game ("New Text"). Bukan teks yang tampil ke pemain; dulu ikut dikirim ke AI dan diterjemahkan.
_RE_S_TIPE = re.compile(
    r"^(?:UnityEngine|UnityEditor|Unity|System|TMPro|Microsoft|Mono|Newtonsoft|Assembly-CSharp(?:-firstpass)?)"
    r"(?:\.[A-Za-z_][\w`]*)*(?:\[\[.*\]\]|\[\])?(?:,\s*[\w.\-]+(?:,\s*(?:Version|Culture|PublicKeyToken)=[^,]*)*)?$"
    r"|^[A-Za-z_][\w`]*(?:\.[A-Za-z_][\w`]*)+(?:\[\[.*\]\]|\[\])?,\s*(?:Assembly-CSharp(?:-firstpass)?|UnityEngine[\w.]*|"
    r"mscorlib|netstandard|System[\w.]*|Unity\.[\w.]+)(?:,\s*(?:Version|Culture|PublicKeyToken)=[^,]*)*$")
_TEKS_BAWAAN_UNITY = {"new text", "new game object", "gameobject", "enter text...", "option a", "option b", "option c",
                      "text (tmp)", "text (legacy)", "button (legacy)", "new button", "new toggle"}

ALASAN_KODE = {
    "aset": "susunan aset (potongan gambar/sprite)",
    "file": "nama file atau jalur",
    "ident": "nama variabel/pengenal",
    "kode": "potongan kode skrip",
    "warna": "kode warna",
    "hash": "kode acak (hash/GUID)",
    "angka": "angka/simbol saja",
    "tag": "hanya kode tampilan, tanpa kata",
    "json": "data JSON",
    "label": "label/penanda skrip",
    "awalan": "nama variabel/label skrip",
    "node": "jalur node",
    "tipe": "nama tipe .NET atau teks bawaan Unity",
}
_S_DASAR = ("aset", "file", "warna", "hash", "angka", "tag")
_S_TABEL = _S_DASAR + ("ident", "kode", "json", "label")
_S_VN = _S_TABEL + ("awalan",)
SARING_ENGINE = {
    "UNITY": _S_TABEL + ("tipe",), "GODOT": _S_TABEL + ("node",), "UNREAL": _S_TABEL, "GAMEMAKER": _S_TABEL,
    "MV": _S_TABEL, "MZ": _S_TABEL, "RGSS": _S_TABEL, "RENPY": _S_TABEL, "TWINE": _S_TABEL,
    "TYRANO": _S_VN, "KIRIKIRI": _S_VN, "WOLF": _S_VN, "RM2K": _S_DASAR + ("kode", "label", "awalan"),
}
for _k in ("NSCRIPTER", "ARTEMIS", "BGI", "WILLPLUS", "SIGLUS", "CATSYSTEM2", "YURIS", "FVP", "CIRCUS", "SILKY", "QLIE",
           "MAJIRO", "SOFTPAL", "AGE", "ESCUDE", "ITUFURU", "ENTIS", "NEXAS", "HEXENHAUS"):
    SARING_ENGINE[_k] = _S_VN


_RE_S_BACA = re.compile(r"[。、！？「」『』（）…―～]")      # tanda baca kalimat Jepang/Mandarin: tidak mungkin aset, warna, hash, pengenal, ...
_S_TANPA_BACA = frozenset(("aset", "warna", "hash", "ident", "label", "awalan", "node"))
_SARING_URUT = {}                                            # engine -> (semua aturan, aturan untuk teks bertanda baca Jepang): alasan khusus dulu


def _cek_saring(aturan, t, pola, engine):
    if aturan == "aset":
        return baris_kode_aset(t)
    if aturan == "file":
        if "." not in t and "/" not in t and "\\" not in t:
            return False
        return bool(_RE_S_FILE.match(t) or (engine == "UNREAL" and _RE_S_JALUR_UE.match(t)))
    if aturan == "warna":
        return bool(_RE_S_WARNA.match(t))
    if aturan == "hash":
        return len(t) >= 16 and bool(_RE_S_HASH.match(t))
    if aturan == "angka":
        return not _RE_S_HURUF.search(t) and bool(re.search(r"[0-9\uff10-\uff19]", t))
    if aturan == "tag":
        sisa = pola.sub("", t) if pola is not None else t
        sisa = _RE_S_TAG.sub("", sisa)
        return sisa != t and not _RE_S_HURUF.search(sisa)
    if aturan == "ident":
        return t.isascii() and " " not in t and len(t) >= 4 and bool(_RE_S_IDENT.fullmatch(t))
    if aturan == "kode":
        if engine in ("TYRANO", "KIRIKIRI") and _RE_S_TJS.match(t):
            return True
        if engine in ("TWINE", "TYRANO", "KIRIKIRI") and pola is not None and t[:1] in "[<(":
            sisa = pola.sub(" ", t).strip()               # tag di baris cerita boleh berisi == atau +=: yang dinilai kalimatnya
            if sisa and _RE_S_HURUF.search(sisa):
                t = sisa
        m = _RE_S_ISI.match(t) if "=" in t else None
        if m and re.search(r"[.$\[\]_]|^[a-z]", m.group(1)) and not re.search(r"[。、！？!?「」『』（）…―～,]", m.group(1)):
            return True                                    # penugasan variabel: f.flag = 1, $a=2, 春香_好感度=3
        if not t.isascii():
            return False
        if _RE_S_KODE_SIRI.match(t):
            return True
        if re.fullmatch(r"\W*(?:={2,}|-{2,}|\*{2,})\s*[^=*\n]*[A-Za-z]{2,}[^=*\n]*?\s*(?:={2,}|-{2,}|\*{2,})\W*", re.sub(r"^\[[^\]]*\]|\[[^\]]*\]$", "", t)):
            return False                                   # judul berbingkai: "=== Chapter 7: What Must Not Be Said ==="
        return bool(_RE_S_KODE_OP.search(t)) and not re.search(r"[A-Za-z]{2,}\s+[a-z]{2,}\s+[a-z]{2,}", t, re.I)
    if aturan == "json":
        if len(t) < 2 or (t[0], t[-1]) not in (("{", "}"), ("[", "]")):
            return False
        try:
            return isinstance(json.loads(t), (dict, list))
        except ValueError:
            return False
    if aturan == "awalan":
        return bool(_RE_S_AWALAN.match(t)) and (t[0] != "@" or bool(re.search(r"[\d_]|[^\x00-\x7f]", t)))
    if aturan == "label":
        return (bool(JP.search(t)) and "_" in t and len(t) <= 40 and bool(_RE_S_LABEL_JP.match(t))
                and not _RE_S_KALIMAT.search(t))
    if aturan == "tipe":
        return t.lower() in _TEKS_BAWAAN_UNITY or (t.isascii() and bool(_RE_S_TIPE.match(t)) and
                                                     ("." in t or "," in t))
    if aturan == "node":
        return bool(_RE_S_NODE.match(t)) and (t.startswith(".") or bool(re.search(r"[a-z][A-Z]|[A-Z]{2}[a-z]|_|\d|^[@%]", t)))
    return False


def alasan_kode(e, engine, pola=None):
    """-> kunci ALASAN_KODE bila baris ini kode/data menurut saringan engine-nya, atau None. Nama tokoh tidak disaring."""
    t = (e.get("original") or "").strip()
    if not t or e.get("kind") in ("nama", "lolos"):
        return None
    urut = _SARING_URUT.get(engine)
    if urut is None:
        x = tuple(sorted(SARING_ENGINE.get(engine, _S_TABEL), key=lambda x: x == "tag"))
        urut = _SARING_URUT[engine] = (x, tuple(a for a in x if a not in _S_TANPA_BACA))
    for a in urut[1 if not t.isascii() and _RE_S_BACA.search(t) else 0]:
        try:
            if _cek_saring(a, t, pola, engine):
                return a
        except re.error:
            continue
    return None


def rapikan_kode_aset(entries, engine=None, pola=None):
    """Tandai baris kode (saringan per engine) sebagai dilewati (bagian dilewati.json, teks asli dipakai). Terjemahan
    lama yang berbeda disimpan di 'tl_sebelum_kode' agar bisa dikembalikan dari editor ('Bukan kode: terjemahkan').
    Baris yang ditandai 'bukan_kode' di editor dikembalikan ke bagian asalnya. -> jumlah entri yang berubah."""
    n = 0
    # teks yang sama dibaca ulang belasan kali dalam satu proses: baris yang sudah dipastikan bukan kode tidak dinilai lagi
    kunci = (engine, pola and pola.pattern, len(entries), hash(tuple((e.get("original"), e.get("kind"), bool(e.get("lain"))) for e in entries)))
    if _KODE_DINILAI.get("kunci") == kunci:
        kena = _KODE_DINILAI["kena"]
        periksa = [e for i, e in enumerate(entries) if i in kena or e.get("bukan_kode")]
        kena = None
    else:
        periksa, kena = entries, set()
    for i, e in enumerate(periksa):
        if e.get("lain") or e.get("kind") == "lolos":
            continue
        if e.get("bukan_kode"):
            if e.get("kode_aset"):
                e.pop("kode_aset", None)
                e.pop("alasan_kode", None)
                e.pop("dilewati", None)
                n += 1
            continue
        o = e.get("original") or ""
        a = alasan_kode(e, engine, pola) if engine else ("aset" if baris_kode_aset(o) else None)
        if not a:
            continue
        if kena is not None:
            kena.add(i)
        ubah = not (e.get("dilewati") and e.get("kode_aset") and e.get("alasan_kode") == a)
        e["dilewati"] = e["kode_aset"] = True
        e["alasan_kode"] = a
        t = e.get("translation") or ""
        if t != o:
            if t.strip():
                e["tl_sebelum_kode"] = t
            e["translation"] = o
            ubah = True
        n += ubah
    if kena is not None:
        kena |= {i for i, e in enumerate(entries) if e.get("bukan_kode")}         # belum dinilai: diperiksa lagi bila tandanya dicabut
        _KODE_DINILAI.update(kunci=kunci, kena=kena)
    return n


_KODE_DINILAI = {}               # penilaian terakhir rapikan_kode_aset


def tandai_dilewati(entries, pola, engine):
    """Poin 11b: teks event yang isinya hanya kode/angka/simbol ("---", "???", "1F", "\\C[2]\\C[0]") dan data biner
    -> bagian dilewati.json, disalin apa adanya tanpa AI. Database & System tidak disaring."""
    n = 0
    for e in entries:
        e.pop("dilewati", None)
        e.pop("kode_aset", None)
        e.pop("alasan_kode", None)
        o = e.get("original", "")
        a = None if bukan_teks(o) or e.get("bukan_kode") else alasan_kode(e, engine, pola)
        if bukan_teks(o):
            e["dilewati"] = True
        elif a:
            e["dilewati"] = e["kode_aset"] = True
            e["alasan_kode"] = a
        elif engine in ("MV", "MZ", "RGSS") and e.get("kind") in ("dialog", "pilihan", "nama"):
            v = re.sub(r"\s+", "", pola.sub("", o))
            if not HURUF.search(v) or re.fullmatch(r"[A-Za-z]?\d+[A-Za-z]{0,2}", v):
                e["dilewati"] = True
        n += bool(e.get("dilewati"))
    return n


def isi_grup(entries):
    """Lengkapi 'grup' (judul kelompok di file bagian). Database: '#12 Ramuan'. Event RGSS: + halaman."""
    nama_db = {}
    for e in entries:
        m = re.match(r"^/?(\d+)/@?name$", e.get("path", ""))
        if m and e.get("kind") in ("database", "nama"):
            nama_db[(e["file"], m.group(1))] = e["original"].strip()
    for e in entries:
        g = e.get("grup")
        p = e.get("path", "")
        if g and "halaman" not in g:
            m = re.search(r"@?pages/(\d+)", p)
            if m:
                g = f"{g} • halaman {int(m.group(1)) + 1}"
        if not g:
            g = grup_dari_path(e)
            m = re.match(r"^#(\d+)$", g)
            if m and (e["file"], m.group(1)) in nama_db:
                g = f"#{m.group(1)} {nama_db[(e['file'], m.group(1))]}"
        e["grup"] = g


MAKS_KUMPULAN_UNITY = 300      # baris per file bagian dialog Unity (satu objek tidak pernah dipecah)


def _obj_unity(e):
    """Objek Unity ('bundle::path_id') milik entri dialog, atau '' bila bukan."""
    f = e.get("file") or ""
    return f if e.get("kind") == "dialog" and "::" in f else ""


_RE_KEL_LAMA = re.compile(r"(?:^|/)Kumpulan \d{3}$")       # format 1.3.6e: urutan objek lintas aset


def wadah_unity(e):
    """Identitas wadah asal entri Unity: jalur container UnityPy (bila ada), selain itu file aset asalnya."""
    return e.get("wadah") or (e.get("file") or "").split("::")[0].replace("\\", "/")


def _label_wadah(w):
    w = w.replace("\\", "/")
    nama = os.path.splitext(os.path.basename(w))[0] or w
    return re.sub(r"\s+", " ", nama).strip()[:40] or "aset"


def kelompokkan_unity(entries, engine):
    """Unity: satu objek MonoBehaviour sering hanya berisi satu kalimat, jadi dulu tiap objek jadi satu file bagian
    (ratusan file). Objek-objek kini dikumpulkan menjadi file 'Kumpulan' PER WADAH ASAL (container UnityPy, atau
    file aset .assets/level/bundle bila tak ada container): objek dari aset berbeda tidak pernah digabung, jadi
    konteks yang dikirim ke AI tetap satu adegan/aset. Di dalam satu wadah dipecah per kira-kira
    MAKS_KUMPULAN_UNITY baris; satu objek tidak dipecah. Disimpan di e["kel"] ("<folder>/<wadah> Kumpulan NNN").
    Objek yang sudah punya Kumpulan format ini tetap di sana (tidak bergeser saat jumlah baris berubah); objek baru
    masuk Kumpulan baru di wadahnya. Format lama 'Kumpulan NNN' (lintas aset) disusun ulang sekali.
    -> jumlah entri yang berubah."""
    if engine != "UNITY":
        return 0
    urut, lama, wadah = {}, {}, {}
    for e in entries:
        o = _obj_unity(e)
        if o and not o.endswith(("::lit", "::us")):  # teks di kode IL2CPP/Mono punya bagian sendiri, bukan Kumpulan
            urut[o] = urut.get(o, 0) + 1
            wadah.setdefault(o, wadah_unity(e))
            k = e.get("kel")
            if k and o not in lama and not _RE_KEL_LAMA.search(k):
                lama[o] = k
    # label tampilan per wadah; dua wadah berbeda dengan nama sama diberi nomor
    label, dipakai = {}, {}
    for o in urut:
        w = wadah[o]
        if w in label:
            continue
        folder = os.path.dirname(o.split("::")[0].replace("\\", "/"))
        dasar = (folder + "/" if folder else "") + _label_wadah(w)
        n = dipakai.get(dasar.lower(), 0)
        dipakai[dasar.lower()] = n + 1
        label[w] = dasar if not n else f"{dasar} ({n + 1})"
    peta = {o: lama[o] for o in urut if o in lama}
    nomor, isi = {}, {}
    for o, k in peta.items():                       # Kumpulan yang sudah ada per wadah
        m = re.search(r" Kumpulan (\d+)$", k)
        if m:
            w = wadah[o]
            nomor[w] = max(nomor.get(w, 0), int(m.group(1)))
    for w in nomor:
        isi[w] = MAKS_KUMPULAN_UNITY + 1            # objek baru di wadah lama -> Kumpulan baru
    for o, n in urut.items():
        if o in peta:
            continue
        w = wadah[o]
        if not nomor.get(w) or isi.get(w, 0) + n > MAKS_KUMPULAN_UNITY:
            nomor[w], isi[w] = nomor.get(w, 0) + 1, 0
        isi[w] += n
        peta[o] = f"{label[w]} Kumpulan {nomor[w]:03d}"
    ubah = 0
    for e in entries:
        k = peta.get(_obj_unity(e))
        if k and e.get("kel") != k:
            e["kel"] = k
            ubah += 1
        elif not k and "kel" in e:
            del e["kel"]
            ubah += 1
    return ubah


_RE_BERKAS_PETA = re.compile(r"map(\d+)")


def bagian_untuk(e, engine, peta=None):
    """-> (file relatif di teks/, judul, jenis). Penempatan dihitung ulang setiap simpan, jadi entri pindah otomatis."""
    kind, f, p = e.get("kind", ""), e.get("file", ""), e.get("path", "")
    st = _stem(f)
    low = st.lower()
    if kind == "lolos":
        return REL_LOLOS, "Teks lolos (tertangkap saat Uji main)", "lolos"
    if e.get("dirujuk") and e.get("boleh") is not True:
        return REL_DIRUJUK, "Perlu tinjau - nama/istilah yang dipakai script/plugin", "tinjau"
    if e.get("lain"):
        return "bahasa_lain.json", "Bahasa lain (dibiarkan apa adanya)", "bahasa_lain"
    if e.get("dilewati"):
        return "dilewati.json", "Dilewati (kode/angka/simbol saja)", "dilewati"
    if engine in ("MV", "MZ", "RGSS"):
        if f.replace("\\", "/").startswith("js") or kind in ("plugin", "js"):
            return "plugin_js.json", "Teks plugin (JavaScript)", "plugin"
        if kind == "pilihan":
            return "pilihan.json", "Pilihan jawaban", "pilihan"
        if kind == "nama" or p.endswith("/profile"):
            return "nama_tokoh.json", "Nama tokoh & profil", "nama"
        m = _RE_BERKAS_PETA.fullmatch(low)
        if m and kind == "dialog":
            nm = (peta or {}).get(str(int(m.group(1))), "")
            return (f"dialog/{aman_file(st + ('_' + nm if nm else ''))}.json", f"Dialog - {st}" + (f" {nm}" if nm else ""), "dialog")
        if low == "commonevents" and kind == "dialog":
            return "dialog/Event_Umum.json", "Dialog - Event umum (Common Events)", "dialog"
        if low == "troops" and kind == "dialog":
            return "dialog/Battle_Troops.json", "Dialog - Saat battle (Troops)", "dialog"
        if m or low in ("system", "commonevents", "troops"):
            return "menu_sistem.json", "Menu & sistem", "menu"
        if low in NAMA_DB_INDO:
            return f"database/{NAMA_DB_INDO[low]}.json", f"Database - {NAMA_DB_INDO[low].capitalize()}", "database"
        return "data_tambahan.json", "Data tambahan (file data custom)", "database"
    if kind == "tabel":
        return f"tabel_terjemahan/{aman_file(_stem(f.split('::')[0]), 60)}.json", f"Tabel terjemahan bawaan - {f}", "tabel"
    if kind == "ui":
        return "tampilan_ui.json", "Tampilan: tombol, label, menu (scene/komponen)", "menu"
    if engine == "UNITY" and f.endswith("::us"):
        return REL_KODE_MONO, "Teks di kode (Mono)", "dialog"
    if engine == "UNITY" and f.endswith("::lit"):
        return "kode_il2cpp.json", "Teks di kode (IL2CPP)", "dialog"
    if kind == "dialog" and engine == "UNITY" and e.get("kel"):
        k = e["kel"]
        return f"dialog/{aman_file(k.replace('/', '_'), 60)}.json", f"Dialog - {k}", "dialog"
    if kind == "dialog":
        nm = aman_file(os.path.splitext(f.replace("\\", "/"))[0].replace("/", "_").replace("::", "_"), 60)
        return f"dialog/{nm}.json", f"Dialog - {f}", "dialog"
    if kind == "nama":
        return "nama_tokoh.json", "Nama tokoh", "nama"
    if kind == "atribut":
        return "tombol_dan_teks_layar.json", "Tombol & teks layar (glink/ptext/mtext/dialog)", "pilihan"
    if kind == "pilihan":
        return "pilihan.json", "Pilihan jawaban", "pilihan"
    return "lainnya.json", "Teks lain", "lainnya"


def ada_teks(pr):
    if getattr(pr, "_proxy", False):
        return os.path.exists(pr.file_json)
    return os.path.exists(pr.file_indeks) or os.path.exists(pr.file_json)


def _sidik_teks(t):
    """Pengganti isi file bagian di cache: cukup untuk tahu berubah atau tidak, tanpa menahan seluruh teks game dua kali di memori."""
    return hashlib.blake2b(t.encode("utf-8", "surrogatepass"), digest_size=16).digest()


def _baca_bagian(path, teks=None):
    d = baca_json(path) if teks is None else json.loads(teks)
    if isinstance(d.get("grup"), list):
        out = []
        for g in d["grup"]:
            for e in g.get("entries") or []:
                e.setdefault("grup", g.get("judul") or "")
                out.append(e)
        return out
    return list(d.get("entries") or [])


def muat_teks(pr):
    """Seluruh entri sebagai satu dict {"engine", "varian", ..., "entries": [...]} (urut sesuai game).
    Migrasi otomatis dari translate.json versi lama."""
    if getattr(pr, "_proxy", False):
        return baca_json(pr.file_json) if os.path.exists(pr.file_json) else None
    if not os.path.exists(pr.file_indeks):
        if not os.path.exists(pr.file_json):
            return None
        return _migrasi_translate_json(pr)
    meta = baca_json(pr.file_indeks)
    semua, sumber, asal = {}, {}, {}
    pr._cache_teks = {}
    pr._asal = asal
    for r, _, fs in os.walk(pr.dir_teks):
        for f in fs:
            full = os.path.join(r, f)
            rel = os.path.relpath(full, pr.dir_teks).replace(os.sep, "/")
            if not f.endswith(".json") or rel in ("00_indeks.json", REL_TINJAU):
                continue
            try:
                teks = _baca(full, encoding="utf-8-sig")
                es = _baca_bagian(full, teks)
            except Exception as ex:
                print(f"[Peringatan] {rel} tidak terbaca ({ex}); dilewati. Perbaiki atau hapus file itu.")
                continue
            pr._cache_teks[rel] = _sidik_teks(teks)
            del teks
            mt = os.path.getmtime(full)
            for e in es:
                k = e.get("id") or f"{e.get('file')}|{e.get('path')}"
                e["id"] = k
                for n, v in e.items():                    # teks yang sama (nama berkas, tokoh, kalimat di salinan lain) memakai satu objek
                    if v.__class__ is str:
                        e[n] = sys.intern(v)
                k = e["id"]
                if k not in semua or mt > sumber[k]:      # salinan ganda: file yang paling baru disunting menang
                    semua[k], sumber[k], asal[k] = e, mt, rel
    entries = sorted(semua.values(), key=lambda e: e.get("no", 0))
    data = {k: v for k, v in meta.items() if k not in ("bagian", "versi_program")}
    data["entries"] = entries
    n = jurnal_terapkan(pr, entries, sumber)
    if n:
        print(f"[Info] {n} terjemahan dari proses yang terhenti dipulihkan dari jurnal; tersimpan pada simpan berikutnya.")
    eng = data.get("engine") or getattr(pr, "engine", None)
    try:
        pola = pola_engine(pr)
    except Exception:
        pola = None
    if pindah_bagian_unity(pr, data, eng):
        simpan_teks(pr, data)
    k = rapikan_kode_aset(entries, eng, pola)
    if k:                                  # proyek lama: pindahkan baris kode ke dilewati.json sekali saja
        print(f"[Info] {k} baris kode game (nama file, nama variabel, susunan aset, dll.) dipindah ke bagian Dilewati: "
              f"tidak diterjemahkan, "
              f"teks asli dipakai. Bila keliru, buka bagian itu di editor lalu tekan 'Bukan kode: terjemahkan'.")
        simpan_teks(pr, data)
    return data


def pindah_bagian_unity(pr, data, engine):
    """Proyek Unity lama (satu file bagian per objek): entri dikumpulkan ke file 'Kumpulan'. Tanda 'Selesai diperiksa'
    / 'Diedit' di editor, pilihan bagian yang di-Inject, dan cakupan Uji main ikut dipindah ke file barunya.
    -> True bila ada entri yang pindah file (pemanggil menyimpan ulang; file lama terhapus otomatis)."""
    entries = data["entries"]
    if engine != "UNITY" or not any(_obj_unity(e) for e in entries):
        return False
    kelompokkan_unity(entries, engine)
    asal = getattr(pr, "_asal", None) or {}
    peta = data.get("nama_peta") or {}
    ke = {}                                     # file lama -> himpunan file baru
    for e in entries:
        lama = asal.get(e.get("id"))
        if lama and _obj_unity(e):
            baru = bagian_untuk(e, engine, peta)[0]
            if baru != lama:
                ke.setdefault(lama, set()).add(baru)
    if not ke:
        return False
    dari = {}                                   # file baru -> file-file lama asalnya
    for lama, bs in ke.items():
        for b in bs:
            dari.setdefault(b, set()).add(lama)
    # tanda editor: baru 'selesai' hanya bila SEMUA file asalnya sudah ditandai selesai
    f_tanda = os.path.join(pr.kerja, "tanda_editor.json")
    try:
        tanda = baca_json(f_tanda) if os.path.exists(f_tanda) else {}
    except Exception:
        tanda = {}
    if isinstance(tanda, dict) and any(r in tanda for r in ke):
        for b, ls in dari.items():
            t = dict(tanda.get(b) or {})
            ss = [(tanda.get(l) or {}).get("s") for l in ls]
            es = [x for x in [(tanda.get(l) or {}).get("e") for l in ls] + [t.get("e")] if x]
            if ss and all(ss):
                t["s"] = max(ss)
            if es:
                t["e"] = max(es)
            if t:
                tanda[b] = t
        for l in ke:
            if l not in dari:
                tanda.pop(l, None)
        simpan_json(f_tanda, tanda)
    # pilihan bagian yang dimasukkan ke game (Inject sebagian)
    f_st = os.path.join(pr.kerja, "status_inject.json")
    try:
        st = baca_json(f_st) if os.path.exists(f_st) else None
    except Exception:
        st = None
    if isinstance(st, dict) and isinstance(st.get("aktif"), list):
        aktif = set(st["aktif"])
        tambah = {b for b, ls in dari.items() if ls & aktif}
        st["aktif"] = sorted((aktif - set(ke)) | tambah)
        simpan_json(f_st, st)
    # cakupan Uji main per file bagian
    try:
        f_cak = file_cakupan(pr)
        cak = baca_json(f_cak) if os.path.exists(f_cak) else None
    except Exception:
        cak = None
    if isinstance(cak, dict) and any(r in cak for r in ke):
        for b, ls in dari.items():
            ids = set(cak.get(b) or [])
            for l in ls:
                ids |= set(cak.get(l) or [])
            if ids:
                cak[b] = sorted(ids)
        for l in ke:
            if l not in dari:
                cak.pop(l, None)
        simpan_json(f_cak, cak, rapat=True)
    for e in entries:
        if _obj_unity(e) and e.get("id") in asal:
            asal[e["id"]] = bagian_untuk(e, engine, peta)[0]
    print(f"[Info] Teks Unity dirapikan: {len(ke)} file bagian (satu per objek) dikumpulkan menjadi {len(dari)} file "
          f"'Kumpulan'. Terjemahan dan tanda di editor tetap.")
    return True


def simpan_teks(pr, data, ringan=False, rapat=False, ubah=None):
    """Tulis entri ke file-file bagian. Hanya file yang isinya berubah yang ditulis ulang.
    `ubah`: himpunan id entri yang berubah sejak simpan terakhir (simpan berkala saat menerjemahkan). Bagian yang
    tidak memuat satu pun id itu tidak disusun ulang (JSON-nya sama dengan cache), jadi simpan berkala tetap ringan
    untuk game besar. Setelah tersimpan, jurnal per batch dihapus karena isinya sudah masuk ke file bagian."""
    if getattr(pr, "_proxy", False):
        simpan_json(pr.file_json, data, rapat=rapat, ringan=ringan)
        return
    cache_ringkas = pr.__dict__.setdefault("_cache_ringkas", {})
    entries = data["entries"]
    if ubah is None or "_pratinjau" not in pr.__dict__:
        pr._pratinjau = info_pratinjau(pr, data)
    peta = data.get("nama_peta") or {}
    kelompokkan_unity(entries, data.get("engine") or pr.engine)
    per = {}
    for no, e in enumerate(entries):
        e["no"] = no
        e["id"] = e.get("id") or f"{e.get('file')}|{e.get('path')}"
        rel, judul, jenis = bagian_untuk(e, data.get("engine") or pr.engine, peta)
        b = per.setdefault(rel, {"judul": judul, "jenis": jenis, "grup": {}})
        b["grup"].setdefault(e.get("grup") or "(umum)", []).append(e)
    os.makedirs(pr.dir_teks, exist_ok=True)
    ringkas = []
    for rel, b in sorted(per.items()):
        es = [e for g in b["grup"].values() for e in g]
        if (ubah is not None and rel in pr._cache_teks and rel in cache_ringkas
                and cache_ringkas[rel]["jumlah"] == len(es) and not any(e["id"] in ubah for e in es)):
            ringkas.append(cache_ringkas[rel])         # bagian ini tidak berubah: tidak perlu disusun ulang
            continue
        fitur, ket = INFO_JENIS.get(b["jenis"], INFO_JENIS["lainnya"])
        selesai = sum(1 for e in es if (e.get("translation") or "").strip())
        obj = {"bagian": b["judul"], "jenis": b["jenis"], "fitur": fitur, "keterangan": ket,
               "lokasi": "_kerja/" + os.path.basename(pr.kerja) + "/teks/" + rel,
               "engine": data.get("engine") or pr.engine, "jumlah": len(es), "selesai": selesai,
               "pratinjau": pr._pratinjau,
               "grup": [{"judul": g, "entries": [{k: v for k, v in e.items() if k != "grup"} for e in lst]}
                        for g, lst in b["grup"].items()]}
        teks = json.dumps(obj, ensure_ascii=False, separators=(",", ":")) if rapat else json.dumps(obj, ensure_ascii=False, indent=1)
        ringkas.append({"file": rel, "judul": b["judul"], "jenis": b["jenis"], "jumlah": len(es), "selesai": selesai})
        cache_ringkas[rel] = ringkas[-1]
        sidik = _sidik_teks(teks)
        if pr._cache_teks.get(rel) == sidik:
            continue
        full = os.path.join(pr.dir_teks, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        tmp = full + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(teks)
            if not ringan:
                f.flush()
                os.fsync(f.fileno())
        os.replace(tmp, full)
        pr._cache_teks[rel] = sidik
    for rel in list(pr._cache_teks):                   # bagian yang kini kosong (semua entrinya pindah) -> hapus file
        if rel not in per:
            full = os.path.join(pr.dir_teks, *rel.split("/"))
            if os.path.exists(full):
                os.remove(full)
            del pr._cache_teks[rel]
            cache_ringkas.pop(rel, None)
    meta = {k: v for k, v in data.items() if k != "entries"}
    meta.update({"versi_program": VERSI, "bagian": ringkas})
    simpan_json(pr.file_indeks, meta, ringan=ringan)
    jurnal_hapus(pr)


# ---------- ukuran kotak dialog untuk pratinjau editor: rumus yang sama dengan saat Inject ----------
def info_pratinjau(pr, data):
    """Data kecil yang ikut ditulis ke tiap file bagian agar 🖼 Pratinjau dialog di editor.html membungkus terjemahan
    persis seperti Inject (lebar_untuk + bungkus + pecah_kotak untuk RPG Maker, bungkus_vn untuk engine VN)."""
    engine = data.get("engine") or getattr(pr, "engine", "")
    entries = data.get("entries") or []
    mode = SET.get("mode_bungkus", "otomatis")
    try:
        if engine in ("MV", "MZ", "RGSS"):
            w = sorted(panjang_terlihat(b) for e in entries if e.get("kind") == "dialog"
                       for b in e["original"].split("\n") if b.strip()) if mode == "otomatis" else []
            info = {"gaya": "rpgm", "mode": mode, "tetap": lebar_jenis("dialog") or
                    (max(0, int(SET.get("lebar_bungkus", 0) or 0)) if mode == "tetap" else 0),
                    "p90": w[int(len(w) * 0.9)] if len(w) >= 20 else 0, "maks": w[-1] if len(w) >= 20 else 0,
                    "faktor": float(SET.get("faktor_lebar", 0.8)), "satukan": bool(SET.get("rapikan_paragraf", True)),
                    "maks_baris": int(SET.get("maks_baris_kotak", 4) or 4), "bungkus_game": "", "px": None,
                    "kepala": sorted(hitung_kepala(entries, NAMA_KUNCI_PENUH, globals().get("ISTILAH") or ())["nama"])[:400]}
            if engine in ("MV", "MZ") and getattr(pr, "root", None) and mode != "tetap":
                info["bungkus_game"] = mv_plugin_wordwrap(pr)
            if mode == "otomatis" and not lebar_jenis("dialog") and getattr(pr, "root", None):
                lama = LEBAR.get("kotak")
                try:
                    k = siapkan_kotak(pr, data)
                finally:
                    LEBAR["kotak"] = lama
                if k:
                    info["px"] = {"area": k["area"], "area_wajah": k["area_wajah"], "font": k["ukuran_font"],
                                  "faktor_px": float(SET.get("faktor_px", 0.97))}
            return info
        kpl = sorted(kepala_game(entries)["nama"])[:400]           # nama di baris pertama: dibiarkan sendirian (pisah_kepala)
        kpl = {"kepala": kpl} if kpl else {}
        if engine in ("KIRIKIRI", "TYRANO"):
            return {**kag_info_pratinjau(pr, entries), **kpl}
        if engine in VN_ENGINE and engine not in VN_TANPA_BUNGKUS:
            pola = VN_ENGINE[engine].get("pola")
            lv, brs = lebar_baris_vn(entries, pola)
            info = {"gaya": "vn", "lebar": lv, **kpl}
            if lv and VN_PISAH.get(engine) and SET.get("kag_pisah_bawaan", "[p][er]") and mode != "mati":
                info.update({"baris": brs, "pisah": VN_PISAH[engine]})
            elif lv:
                uk = ukur_kotak(entries, pola)
                if uk:
                    info["baris_maks"] = uk["baris"]          # tidak dipecah: lebih dari ini = tidak muat
            return info
        if kotak_cara(engine) == "cek" and SET.get("cek_kotak", True) and mode != "mati":
            uk = ukur_kotak(entries, _pola_kotak(engine))
            if uk:
                return {"gaya": "umum", "kap": uk["kap"], "toleransi": float(SET.get("toleransi_kotak", 1.15))}
    except Exception:
        catat_galat_diam()
    return None


# ---------- jurnal per batch: hasil AI dicatat seketika, supaya tidak hilang bila proses mati sebelum simpan berkala ----------
NAMA_JURNAL = "jurnal_terjemah.jsonl"


def file_jurnal(pr):
    """Proyek bayangan (terjemahan entri tinjau) tidak memakai jurnal: berkasnya satu folder dengan proyek utama."""
    return None if getattr(pr, "_proxy", False) else os.path.join(pr.kerja, NAMA_JURNAL)


def jurnal_tambah(pr, entries):
    """Tambahkan terjemahan beberapa entri ke jurnal (satu baris JSON per entri, ditulis langsung ke disk)."""
    if not entries or not file_jurnal(pr):
        return
    w = time.time()
    isi = "".join(json.dumps({"id": e.get("id") or f"{e.get('file')}|{e.get('path')}", "t": e.get("translation") or "",
                              "s": e.get("sumber") or "", "w": w}, ensure_ascii=False) + "\n" for e in entries)
    try:
        try:
            f = open(file_jurnal(pr), "a", encoding="utf-8")
        except FileNotFoundError:                      # folder kerja belum ada: jarang, jadi tidak diperiksa tiap baris
            os.makedirs(pr.kerja, exist_ok=True)
            f = open(file_jurnal(pr), "a", encoding="utf-8")
        with f:
            f.write(isi)
    except OSError:
        pass


def jurnal_hapus(pr):
    if not file_jurnal(pr):
        return
    try:
        os.remove(file_jurnal(pr))
    except OSError:
        pass


def jurnal_terapkan(pr, entries, waktu_sumber=None):
    """Terapkan jurnal yang tertinggal (proses mati sebelum sempat simpan). Baris jurnal hanya dipakai bila lebih baru
    daripada file bagian asal entri itu (`waktu_sumber`: id -> mtime), jadi suntingan manual yang lebih baru menang.
    Baris terakhir yang terpotong diabaikan. -> jumlah entri yang dipulihkan."""
    p = file_jurnal(pr)
    if not p or not os.path.exists(p):
        return 0
    peta = {e.get("id") or f"{e.get('file')}|{e.get('path')}": e for e in entries}
    n = 0
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            baris = f.readlines()
    except OSError:
        return 0
    for b in baris:
        try:
            d = json.loads(b)
        except ValueError:
            continue
        e = peta.get(d.get("id"))
        if e is None or not isinstance(d.get("t"), str):
            continue
        if waktu_sumber and d.get("w", 0) <= waktu_sumber.get(d["id"], 0):
            continue
        if e.get("translation") != d["t"]:
            e["translation"] = d["t"]
            if d.get("s"):
                e["sumber"] = d["s"]
            n += 1
    return n


def _migrasi_translate_json(pr):
    """translate.json (versi lama) -> folder teks/. Terjemahan, tanda 'lain', pembicara dipertahankan."""
    print(f"[Migrasi] translate.json diubah ke format per bagian: {pr.dir_teks}")
    data = baca_json(pr.file_json)
    es = data["entries"]
    for no, e in enumerate(es):
        e["no"] = no
        e["id"] = f"{e.get('file')}|{e.get('path')}"
    if pr.engine != "RENPY":
        isi_pembicara(es)
    isi_grup(es)
    tandai_dilewati(es, pola_engine(pr), pr.engine)
    if pr.engine in ("MV", "MZ", "RGSS") and not data.get("nama_peta"):
        try:
            data["nama_peta"] = nama_peta(pr)
        except Exception:
            data["nama_peta"] = {}
    data.setdefault("engine", pr.engine)
    data.setdefault("varian", pr.varian)
    simpan_teks(pr, data)
    tujuan = pr.file_json + ".lama"
    os.replace(pr.file_json, tujuan)
    print(f"  Selesai. File lama disimpan sebagai {os.path.basename(tujuan)}. Jalankan Ekstrak (menu 1) sekali agar")
    print("  nama event, pembicara & teks baru ikut terisi (terjemahan tetap dipertahankan).")
    return data


RE_BERISIKO = re.compile(r"(^/?\d+/@?name$)|elements|skill_?types|weapon_?types|armor_?types|equip_?types|etypes|"
                         r"terms/@?(basic|commands|params)|@words|currency", re.I)
KODE_RUJUKAN = {108, 408, 355, 655, 356, 357, 111, 122}


def berisiko(e):
    """Kolom yang mungkin dipakai script/plugin/notetag sebagai PENGENAL (bukan sekadar tampilan)."""
    return e.get("kind") in ("database", "sistem") and bool(RE_BERISIKO.search(e.get("path", "")))


def _korpus_mv(pr):
    out = []
    root = pr.root
    js = ci(root, "js")
    if js:
        for f in [ci(js, "plugins.js")] + [os.path.join(ci(js, "plugins") or "", x) for x in sorted(os.listdir(ci(js, "plugins") or "."))
                                           if ci(js, "plugins") and x.lower().endswith(".js")]:
            if f and os.path.isfile(f):
                try:
                    out.append((pr.rel(f), _baca(pr.cadangkan(f), encoding="utf-8", errors="ignore")))
                except OSError:
                    pass
    data_dir = ci(root, "data")

    def jalan(o, label, acc):
        if isinstance(o, dict):
            if isinstance(o.get("note"), str) and o["note"].strip():
                acc.append((f"{label} #{o.get('id', '?')} note", o["note"]))
            if o.get("code") in KODE_RUJUKAN:
                acc.append((f"{label} perintah {o['code']}", json.dumps(o.get("parameters"), ensure_ascii=False)))
                return
            for v in o.values():
                jalan(v, label, acc)
        elif isinstance(o, list):
            for v in o:
                jalan(v, label, acc)
    for n in sorted(os.listdir(data_dir)) if data_dir else []:
        if n.lower().endswith(".json") and n.lower() not in ("mapinfos.json", "animations.json", "tilesets.json"):
            try:
                jalan(baca_json(pr.cadangkan(os.path.join(data_dir, n))), os.path.splitext(n)[0], out)
            except Exception:
                catat_galat_diam()
    return out


RUBY_RUJUKAN = r'''
require 'zlib'
KODE = [108, 408, 355, 655, 356, 357, 111, 122]
def str_dalam(o, acc, d = 0)
  return if d > 20
  case o
  when String then acc << ke_utf8(o)
  when Array then o.each { |x| str_dalam(x, acc, d + 1) }
  when Hash then o.each_value { |x| str_dalam(x, acc, d + 1) }
  end
end
def jalan(o, label, out, seen, d = 0)
  return if d > 80 || o.nil? || o.is_a?(String) || o.is_a?(Numeric) || o.is_a?(Symbol) || o == true || o == false || o.is_a?(UDDasar)
  return if seen[o.object_id]
  seen[o.object_id] = true
  case o
  when Array then o.each { |x| jalan(x, label, out, seen, d + 1) }
  when Hash then o.each_value { |x| jalan(x, label, out, seen, d + 1) }
  else
    if o.instance_variable_defined?(:@code) && KODE.include?(o.instance_variable_get(:@code))
      acc = []; str_dalam(o.instance_variable_get(:@parameters), acc)
      out << ["#{label} perintah #{o.instance_variable_get(:@code)}", acc.join("\n")] unless acc.empty?
      return
    end
    nt = o.instance_variable_get(:@note) if o.instance_variable_defined?(:@note)
    out << ["#{label} ##{o.instance_variable_get(:@id)} note", ke_utf8(nt)] if nt.is_a?(String) && !nt.strip.empty?
    o.instance_variables.each { |iv| jalan(o.instance_variable_get(iv), label, out, seen, d + 1) }
  end
end
data_dir, asli_dir, f_out = ARGV
out = []
Dir.children(data_dir).sort.each do |f|
  next unless f =~ /\.(rvdata2|rvdata|rxdata)\z/i
  next if f =~ /\A(animations|tilesets|mapinfos)\./i
  begin
    sumber = File.exist?(File.join(asli_dir, f)) ? File.join(asli_dir, f) : File.join(data_dir, f)
    obj = muat(sumber)
    if f =~ /\Ascripts\./i
      obj.each do |sc|
        next unless sc.is_a?(Array) && sc[2].is_a?(String)
        kode = ke_utf8(Zlib::Inflate.inflate(sc[2])) rescue next
        out << ["Scripts/#{ke_utf8(sc[1].to_s)}", kode]
      end
    else
      jalan(obj, File.basename(f, '.*'), out, {})
    end
  rescue Exception
  end
end
File.write(f_out, JSON.generate(out), encoding: 'UTF-8')
'''


def _korpus_rgss(pr):
    data_dir = ci(pr.root, "data")
    if not data_dir:
        return []
    if not rgss_pakai_ruby():
        return [tuple(x) for x in rgss_rujukan_python(data_dir, os.path.join(pr.asli, os.path.relpath(data_dir, pr.folder)))]
    ruby = cari_ruby()
    helper = os.path.join(pr.kerja, "rgss_rujukan.rb")
    with open(helper, "w", encoding="utf-8") as f:
        f.write(RUBY_HELPER.split("spec = JSON.parse")[0] + RUBY_RUJUKAN)
    out = os.path.join(pr.kerja, "_rujukan.json")
    sumber = os.path.join(pr.asli, os.path.relpath(data_dir, pr.folder))   # baca dari salinan asli bila ada
    subprocess.run([ruby, helper, data_dir, sumber, out], capture_output=True, text=True)
    if not os.path.exists(out):
        return []
    hasil = [tuple(x) for x in baca_json(out)]
    os.remove(out)
    return hasil


def korpus_rujukan(pr):
    """[(label, teks)] script, plugin & notetag. Selama satu kali Ambil teks file game tidak berubah, jadi dibaca sekali saja
    (pr._korpus_ambil dipasang _aksi_ekstrak)."""
    simpanan = pr.__dict__.get("_korpus_ambil")
    if simpanan:
        return simpanan
    korpus = _korpus_rgss(pr) if pr.engine == "RGSS" else _korpus_mv(pr)
    if simpanan is not None:
        pr._korpus_ambil = korpus
    return korpus


def pindai_rujukan(pr, entries):
    """Poin 13b. Nama/istilah database & System yang ditemukan di script, plugin, notetag, atau perintah
    script/komentar event dianggap DIPAKAI sebagai pengenal: ditahan (dirujuk) dan tidak diterjemahkan/disuntik
    sampai disetujui ("boleh": true). Nama 1 huruf selalu ditahan (terlalu mudah cocok di mana saja)."""
    risk = [e for e in entries if berisiko(e)]
    for e in entries:
        e.pop("dirujuk", None)
        e.pop("ikut", None)
    if not risk:
        return 0
    print(f"  Memindai rujukan {len(risk)} nama/istilah di script, plugin & notetag...")
    korpus = korpus_rujukan(pr)
    gabung = "\x00".join(t for _, t in korpus)
    n = 0
    for e in risk:
        o = e["original"].strip()
        if len(re.sub(r"\s", "", o)) <= 1:
            e["dirujuk"] = ["nama 1 huruf: terlalu mudah cocok di kode, ditahan demi aman"]
        elif o in gabung:
            e["dirujuk"] = [lbl for lbl, t in korpus if o in t][:3]
        if e.get("dirujuk"):
            n += 1
    if n and pr.engine in ("MV", "MZ", "RGSS") and SET.get("mv_pilah_lokal", True) and not (pr.engine == "RGSS" and rgss_pakai_ruby()):
        try:
            putus = (rgss_rujukan_ikut if pr.engine == "RGSS" else mv_rujukan_ikut)(pr, {e["original"].strip() for e in risk if e.get("dirujuk") and len(re.sub(r"\s", "", e["original"])) > 1})
            for e in risk:
                o = e["original"].strip()
                if not e.get("dirujuk") or len(re.sub(r"\s", "", o)) <= 1:
                    continue
                if o not in putus or putus[o] is None:      # hanya di komentar kode, atau semua rujukannya bisa ikut diganti
                    e.pop("dirujuk")
                    n -= 1
                    if o in putus:
                        e["ikut"] = 1
                else:
                    e["dirujuk"] = [putus[o]]
        except Exception:
            catat_galat_diam()
    if n:
        print(f"  {n} dari {len(risk)} dipakai script/plugin/notetag -> ditahan di teks/{REL_DIRUJUK}")
        print("  (setujui satu per satu di editor bila yakin aman; lokasinya tercatat di kolom 'dirujuk')")
    return n


def nama_peta(pr):
    """{"3": "Desa Awal"} dari MapInfos (nama di editor) atau displayName."""
    data_dir = ci(pr.root, "data")
    if not data_dir:
        return {}
    if pr.engine in ("MV", "MZ"):
        f = ci(data_dir, "MapInfos.json")
        if not f:
            return {}
        return {str(m["id"]): str(m.get("name") or "") for m in baca_json(f) if isinstance(m, dict) and m.get("id")}
    if pr.engine == "RGSS":
        f = next((os.path.join(data_dir, n) for n in os.listdir(data_dir) if n.lower().startswith("mapinfos.")), None)
        if not f:
            return {}
        if not rgss_pakai_ruby():
            try:
                return rgss_nama_peta_python(pr.cadangkan(f))
            except Exception:
                catat_galat_diam()
                return {}
        helper = os.path.join(pr.kerja, "rgss_peta.rb")
        with open(helper, "w", encoding="utf-8") as fh:
            fh.write(RUBY_HELPER.split("spec = JSON.parse")[0] + r'''
d = muat(ARGV[0]); h = {}
d.each { |k, v| h[k.to_s] = ke_utf8(v.instance_variable_get(:@name).to_s) rescue nil } if d.is_a?(Hash)
File.write(ARGV[1], JSON.generate(h), encoding: 'UTF-8')
''')
        out = os.path.join(pr.kerja, "_peta.json")
        subprocess.run([cari_ruby(), helper, pr.cadangkan(f), out], capture_output=True, text=True)
        if os.path.exists(out):
            h = baca_json(out)
            os.remove(out)
            return h
    return {}


