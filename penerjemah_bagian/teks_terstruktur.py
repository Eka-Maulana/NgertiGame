# Bagian dari penerjemah.py (teks_terstruktur). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# TEKS TERSTRUKTUR (dipakai Godot & Unity): JSON dengan posisi, file dialog, kunci teks
# ==========================================================
KUNCI_TEKS = {"text", "texts", "line", "lines", "dialog", "dialogue", "dialogs", "dialogues", "msg", "content", "body",
              "title", "caption", "subtitle", "subtitles", "description", "desc", "tooltip", "tooltip_text", "hint",
              "hint_tooltip", "label", "question", "answer", "choice", "choices", "option", "options", "prompt",
              "placeholder_text", "dialog_text", "bbcode_text", "window_title", "display_name", "displayname",
              "flavor", "flavor_text", "summary", "story", "narration", "info", "note", "speech", "sentence",
              "sentences", "m_text", "m_localized", "localized", "value_text", "button_text", "header", "footer"}
KUNCI_NAMA = {"speaker", "character", "name", "chara", "talker", "actor", "who", "m_speaker"}
KUNCI_BUKAN = {"id", "key", "keys", "type", "image", "img", "icon", "sound", "sfx", "bgm", "voice", "se", "path", "file",
               "anim", "animation", "portrait", "event", "event_id", "scene", "next", "flag", "var", "variable",
               "condition", "if", "script", "method", "signal", "target", "label_id", "jump", "font", "color",
               "uid", "guid", "url", "tag", "tags", "class", "node", "resource", "texture", "sprite", "music"}
RE_JALUR_FILE = re.compile(r"^(?:res|user|uid|https?|file)://|^[\w./\\-]+\.(?:png|jpe?g|webp|ogg|wav|mp3|tscn|scn|tres|res|gd|"
                           r"gdc|json|txt|csv|ttf|otf|shader|anim|prefab|asset|mat|cs)$", re.I)


def layak_teks_umum(s, kuat=False):
    """String yang wajar dianggap kalimat/teks tampilan (bukan id, jalur file, atau kode)."""
    t = (s or "").strip()
    if not t or not HURUF.search(t) or bukan_teks(t) or RE_JALUR_FILE.search(t):
        return False
    if JP.search(t):
        return True
    if " " not in t:
        if "_" in t or re.search(r"[a-z][A-Z]", t) or re.fullmatch(r"[A-Z0-9_.\-]+", t) and len(t) > 3:
            return False                       # id_biasa, camelCase, KUNCI_TERJEMAHAN
        return kuat and len(t) <= 40
    return True


class JsonPos:
    """Parser JSON kecil yang mencatat posisi setiap string -> isi bisa diganti tanpa mengubah format file."""

    def __init__(self, teks):
        self.t, self.i, self.str = teks, 0, []          # str: [(mulai, akhir, nilai, jalur(list))]
        self.akar = self._nilai([])
        self._ws()
        if self.i != len(self.t):
            raise ValueError("sisa data setelah JSON")

    def _ws(self):
        t, i = self.t, self.i
        while i < len(t) and t[i] in " \t\r\n\ufeff":
            i += 1
        self.i = i

    def _nilai(self, jalur):
        self._ws()
        c = self.t[self.i:self.i + 1]
        if c == "{":
            self.i += 1
            d = {}
            self._ws()
            if self.t[self.i] == "}":
                self.i += 1
                return d
            while True:
                self._ws()
                k = self._string(None)
                self._ws()
                if self.t[self.i] != ":":
                    raise ValueError("':' hilang")
                self.i += 1
                d[k] = self._nilai(jalur + [k])
                self._ws()
                c = self.t[self.i]
                self.i += 1
                if c == "}":
                    return d
                if c != ",":
                    raise ValueError("',' hilang")
        if c == "[":
            self.i += 1
            a = []
            self._ws()
            if self.t[self.i] == "]":
                self.i += 1
                return a
            while True:
                a.append(self._nilai(jalur + [len(a)]))
                self._ws()
                c = self.t[self.i]
                self.i += 1
                if c == "]":
                    return a
                if c != ",":
                    raise ValueError("',' hilang")
        if c == '"':
            return self._string(jalur)
        m = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|true|false|null").match(self.t, self.i)
        if not m:
            raise ValueError(f"karakter tak terduga di posisi {self.i}")
        self.i = m.end()
        return json.loads(m.group(0))

    def _string(self, jalur):
        a = self.i
        m = re.compile(r'"(?:[^"\\]|\\.)*"', re.S).match(self.t, a)
        if not m:
            raise ValueError("string tidak tertutup")
        self.i = m.end()
        v = json.loads(m.group(0))
        if jalur is not None:
            self.str.append((a, m.end(), v, jalur))
        return v


def json_tulis_str(s, ascii_=False):
    return json.dumps(s, ensure_ascii=ascii_)


def json_ambil(teks, nama_file=""):
    """-> [(mulai, akhir, teks_asli, jenis, pembicara, awalan)] string teks dalam JSON (kunci teks / Ink / huruf Jepang)."""
    jp = JsonPos(teks)
    ink = isinstance(jp.akar, dict) and "inkVersion" in jp.akar
    out = []
    for a, b, v, jalur in jp.str:
        if not isinstance(v, str) or not v.strip():
            continue
        kunci = next((str(x).lower() for x in reversed(jalur) if isinstance(x, str)), "")
        if ink:
            if v.startswith("^") and layak_teks_umum(v[1:], True):
                out.append((a, b, v[1:], "dialog", "", "^"))
            continue
        if kunci in KUNCI_BUKAN:
            continue
        jenis = None
        if kunci in KUNCI_TEKS:
            if layak_teks_umum(v, True):
                jenis = "pilihan" if kunci.startswith(("choice", "option", "answer")) else "dialog"
        elif kunci in ("display_name", "displayname"):
            jenis = "nama"
        elif JP.search(v) and kunci not in KUNCI_NAMA and layak_teks_umum(v):
            jenis = "dialog"
        if not jenis:
            continue
        pem = ""
        induk = jp.akar
        for x in jalur[:-1]:
            induk = induk[x]
        if isinstance(induk, list) and len(jalur) >= 2:
            induk = jp.akar
            for x in jalur[:-2]:
                induk = induk[x]
        if isinstance(induk, dict):
            for k in KUNCI_NAMA:
                for kk, vv in induk.items():
                    if kk.lower() == k and isinstance(vv, str) and vv.strip() and vv != v:
                        pem = vv.strip()
                        break
                if pem:
                    break
        out.append((a, b, v, jenis, pem, ""))
    return out


def json_ganti(teks, ganti):
    """ganti: {mulai: (akhir, teks_baru, awalan)} -> teks JSON baru (format lain tidak berubah)."""
    bagian, i = [], 0
    pakai_ascii = "\\u" in teks and not re.search(r"[^\x00-\x7f]", teks)
    for a in sorted(ganti):
        b, baru, awal = ganti[a]
        bagian.append(teks[i:a])
        bagian.append(json_tulis_str(awal + baru, pakai_ascii))
        i = b
    bagian.append(teks[i:])
    hasil = "".join(bagian)
    json.loads(hasil)                       # pastikan tetap JSON sah
    return hasil


# ---------- file dialog berbasis baris: Dialogic 2 (.dtl), Dialogue Manager (.dialogue) ----------
RE_DTL_LEWAT = re.compile(r"^\s*(?:#|\[|label\b|jump\b|return\b|if\b|elif\b|else\b|set\b|join\b|leave\b|update\b|do\b|"
                          r"await\b|wait\b|style\b|signal\b|history\b|end\b)|^\s*$")
RE_DLG_LEWAT = re.compile(r"^\s*(?:#|~|=>|<=|if\b|elif\b|else\b|while\b|match\b|when\b|do!?\b|set\b|import\b|using\b|"
                          r"\$>|%|\[\[|\[if\b|\[ID:)|^\s*$")
RE_BARIS_UCAP = re.compile(r"^(\s*)(?:([^\s:\[\]#\"{}\-][^:\[\]#\"{}]{0,40}?)(\s*\([^()\n]*\))?\s*:\s+)?(\S.*?)\s*$")


def baris_dialog_ambil(teks, jenis_file):
    """-> [(no_baris, mulai_kolom, akhir_kolom, teks, jenis, pembicara)]"""
    lewat = RE_DTL_LEWAT if jenis_file == "dtl" else RE_DLG_LEWAT
    out = []
    for no, baris in enumerate(teks.split("\n")):
        b = baris.rstrip("\r")
        if lewat.match(b):
            continue
        m = re.match(r"^(\s*)-\s+(.*)$", b)
        if m:
            isi = m.group(2)
            ekor = re.search(r"\s*(?:\|.*|=>.*|\[if\b.*\]|\[ID:[^\]]*\])\s*$", isi)
            badan = isi[:ekor.start()] if ekor else isi
            if badan.strip() and layak_teks_umum(badan, True):
                a = m.start(2)
                out.append((no, a, a + len(badan.rstrip()), badan.rstrip(), "pilihan", ""))
            continue
        m = RE_BARIS_UCAP.match(b)
        if not m or not m.group(4):
            continue
        isi = m.group(4)
        ekor = re.search(r"\s*\[ID:[^\]]*\]\s*$", isi)
        if ekor:
            isi = isi[:ekor.start()]
        if not layak_teks_umum(isi, True):
            continue
        a = m.start(4)
        out.append((no, a, a + len(isi), isi, "dialog", (m.group(2) or "").strip()))
    return out


def baris_dialog_ganti(teks, ganti):
    """ganti: {no_baris: (mulai, akhir, baru)}"""
    br = teks.split("\n")
    for no, (a, b, baru) in ganti.items():
        if 0 <= no < len(br):
            baru = re.sub(r"\s*\n\s*", " ", baru)
            br[no] = br[no][:a] + baru + br[no][b:]
    return "\n".join(br)


