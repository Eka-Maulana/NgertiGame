# ---------------------------------------------------------------------------
# UNITY MONO: string di kode C# dipakai untuk apa?
# Tiap ldstr diikuti sampai tempat pemakaiannya (tumpukan IL disimulasikan): label.text = "..." tampil ke pemain,
# Debug.Log("...")/Find("...")/PlayerPrefs tidak. Bila diteruskan ke method game (Tampil(string s)), parameternya
# diikuti lagi di dalam method itu. Yang tidak jelas -> "" (dipakai aturan bentuk teks seperti biasa).
# ---------------------------------------------------------------------------
_IL_TUMPUK = {}                                              # opcode -> (ambil, taruh)
for _k, _v in (("00 01 07F", (0, 0)), ("02-0D 0E-0F 11-12 14-23", (0, 1)), ("0A-0D 10 13 26", (1, 0)), ("25", (1, 2)), ("2A", (0, 0)),
               ("2C-2D 39-3A 45", (1, 0)), ("2E-37 3B-44", (2, 0)), ("2B 38 DD DE DC", (0, 0)), ("46-50 65-6E 71 74-76 79 7B-7C 82-8B 8C-8E A5 B3-BA C2 C3 C6 D1-D5 E0", (1, 1)),
               ("51-57 DF 81 7D", (2, 0)), ("58-64 D6-DB 8F 90-9A A3", (2, 1)), ("70", (2, 0)), ("72 7E 7F D0", (0, 1)), ("73", (0, 1)), ("7A 80", (1, 0)),
               ("9B-A2 A4", (3, 0))):
    for _r in _k.split():
        if len(_r) == 3:
            continue
        _a, _, _b = _r.partition("-")
        for _o in range(int(_a, 16), int(_b or _a, 16) + 1):
            _IL_TUMPUK[_o] = _v
for _o in (0x0A, 0x0B, 0x0C, 0x0D):
    _IL_TUMPUK[_o] = (1, 0)                                  # stloc.0-3
_IL_TUMPUK2 = {0x00: (0, 1), 0x01: (2, 1), 0x02: (2, 1), 0x03: (2, 1), 0x04: (2, 1), 0x05: (2, 1), 0x06: (0, 1), 0x07: (1, 1), 0x09: (0, 1), 0x0A: (0, 1),
               0x0B: (1, 0), 0x0C: (0, 1), 0x0D: (0, 1), 0x0E: (1, 0), 0x0F: (1, 1), 0x11: (1, 0), 0x12: (0, 0), 0x13: (0, 0), 0x14: (0, 0), 0x15: (1, 0),
               0x16: (0, 0), 0x17: (3, 0), 0x18: (3, 0), 0x19: (0, 0), 0x1A: (0, 0), 0x1C: (0, 1), 0x1D: (1, 1), 0x1E: (0, 0)}
_RE_PAKAI_TAMPIL = re.compile(r"^(?:set_text|SetText|set_m_text|SetTextWithoutNotify|set_label|set_title|set_message|set_description|set_tooltip|set_placeholder|"
                              r"ShowMessage|ShowDialog\w*|ShowText|DisplayText|ShowToast|ShowPopup|ShowNotification|ShowSubtitle|AddMessage|TypeText)$")
_RE_PAKAI_KODE = re.compile(
    r"^(?:Log\w*|Assert\w*|print|Find\w*|FindWithTag|CompareTag|set_tag|set_name|Play|PlayOneShot|PlayDelayed|PlayScheduled|CrossFade\w*|StringToHash|"
    r"(?:Set|Reset)(?:Trigger|Bool|Integer)|Get(?:Bool|Integer|Float|Int|String|Axis\w*|Button\w*|Key\w*|Component\w*|Type|Method|Field|Property|Child)|"
    r"HasKey|DeleteKey|HasProperty|PropertyToID|(?:Enable|Disable)Keyword|LoadScene\w*|LoadLevel\w*|LoadAsset\w*|Load|LoadAll|LoadAsync|UnloadScene\w*|"
    r"Invoke\w*|CancelInvoke|StartCoroutine|StopCoroutine|SendMessage\w*|BroadcastMessage|OpenURL|Parse|TryParse|IsMatch|Match|Matches|Split|StartsWith|EndsWith|"
    r"Contains\w*|IndexOf|LastIndexOf|TryGetValue|get_Item|op_Equality|op_Inequality|Equals|Compare\w*|Exists|ReadAll\w*|WriteAll\w*|Combine|GetFiles|Delete|"
    r"CreateDirectory|OpenRead|OpenWrite|BeginSample|Trim\w*|NameToLayer|GetMask|ToString|Remove|SetEnvironmentVariable|GetEnvironmentVariable|Post|Get|Put|"
    r"SetRequestHeader|GetSceneByName|IsNullOrEmpty|Register\w*|Unregister\w*|Subscribe|Publish|Trigger|Emit)$")
_RE_TIPE_KODE = re.compile(r"(?:Exception|Regex|GameObject|Uri|WWW|UnityWebRequest|StreamReader|StreamWriter|FileStream|DirectoryInfo|FileInfo|XmlDocument|SqlCommand|"
                           r"ProfilerMarker|CustomSampler|ProfilingSampler|InputAction\w*|Material|Shader|Debug|Mesh|Texture2D|RenderTexture|CommandBuffer|Stopwatch)$")
_TERUSKAN = {"Concat", "Format", "Join", "Replace", "ToUpper", "ToLower", "ToUpperInvariant", "ToLowerInvariant", "Append", "AppendLine", "AppendFormat", "Insert",
             "PadLeft", "PadRight", "Substring", "Clone", "Intern"}


class AlurString:
    """Pemakaian string literal di satu assembly."""

    def __init__(self, m):
        self.m, self.d = m, m.d
        self.sig, self._param = {}, {}
        t6 = m.tabel.get(6, [])
        self.awal_m = [r[5] for r in m.tabel.get(2, [])]
        self.badan = {}
        for i, r in enumerate(t6, 1):
            if r[0]:
                try:
                    o = m.off(r[0])
                    h = m.d[o]
                    if h & 3 == 2:
                        self.badan[i] = (o + 1, h >> 2)
                    elif h & 3 == 3:
                        self.badan[i] = (o + (struct.unpack_from("<H", m.d, o)[0] >> 12) * 4, struct.unpack_from("<I", m.d, o + 4)[0])
                except ValueError:
                    continue

    # ---- nama & tanda tangan method
    def _hitung(self, b):
        """(jumlah parameter, ada this, mengembalikan nilai)"""
        if b in self.sig:
            return self.sig[b]
        s = self.m.blob(b)
        f, p = s[0], 1
        if f & 0x10:
            _, p = _blob_int(s, p)
        n, p = _blob_int(s, p)
        while s[p] in (0x1F, 0x20):
            _, p = _blob_int(s, p + 1)
        self.sig[b] = (n, bool(f & 0x20), s[p] != 0x01)
        return self.sig[b]

    def method(self, tok):
        """token -> (nama, tipe pemilik, n, this, balik, indeks MethodDef atau None)"""
        t, i = tok >> 24, tok & 0xFFFFFF
        m = self.m
        if t == 0x2B:
            t, i = DotNetMeta.kode("MethodDefOrRef", m.baris(0x2B, i)[0])
        if t == 6:
            r = m.baris(6, i)
            k = bisect.bisect_right(self.awal_m, i) - 1
            return (m.s(r[3]), m.s(m.tabel[2][k][1])) + self._hitung(r[4]) + (i,)
        r = m.baris(0x0A, i)
        ct, ci = DotNetMeta.kode("MemberRefParent", r[0])
        tn = ""
        if ct in (1, 2):
            tn = m.nama_tipe(ct, ci)[1]
        elif ct == 0x1B:
            b = m.blob(m.baris(0x1B, ci)[0])
            if b[:1] == b"\x15":
                k, _ = _blob_int(b, 2)
                tt, ti = DotNetMeta.kode("TypeDefOrRef", k)
                tn = m.nama_tipe(tt, ti)[1] if tt in (1, 2) else ""
        return (m.s(r[1]), tn) + self._hitung(r[2]) + (None,)

    def nama_param(self, mi, k):
        """Nama parameter ke-k (mulai 1) method mi."""
        m = self.m
        r = m.tabel[6]
        a = r[mi - 1][5]
        b = r[mi][5] if mi < len(r) else len(m.tabel.get(8, [])) + 1
        for j in range(a, b):
            x = m.baris(8, j)
            if x and x[1] == k:
                return m.s(x[2])
        return ""

    # ---- alur satu nilai
    def ikuti(self, p, akhir, kode0, mi, dalam=0, langkah=400):
        """Nilai baru saja ditaruh di puncak tumpukan pada posisi p. -> himpunan {"tampil","kode",""}"""
        d, dtg, atas, lihat = self.d, 0, 0, set()            # atas = jumlah nilai di atas nilai yang diikuti
        hasil = set()
        while langkah and p < akhir and p not in lihat:
            lihat.add(p)
            langkah -= 1
            op = d[p]
            if op == 0xFE:
                o2 = d[p + 1]
                am, tr = _IL_TUMPUK2.get(o2, (0, 0))
                p2 = p + 2 + _IL2.get(o2, 0)
                if am > atas:
                    if o2 == 0x0E:                           # stloc
                        return hasil | self._lokal(p2, akhir, kode0, mi, struct.unpack_from("<H", d, p + 2)[0], dalam)
                    return hasil | {""}
                atas += tr - am
                p = p2
                continue
            if op in (0x2B, 0x38):                           # br
                p = p + 2 + struct.unpack_from("<b", d, p + 1)[0] if op == 0x2B else p + 5 + struct.unpack_from("<i", d, p + 1)[0]
                if not kode0 <= p < akhir:
                    return hasil | {""}
                continue
            if op in (0x28, 0x6F, 0x73):
                nm, tn, n, this, balik, idx = self.method(struct.unpack_from("<I", d, p + 1)[0])
                am = n + (this and op != 0x73)
                if atas < am:                                # nilai ini ikut dipakai panggilan
                    k = am - atas - (1 if this and op != 0x73 else 0)     # parameter ke-k (1..n), 0 = this
                    v = self._panggilan(nm, tn, k, n, idx, op == 0x73, dalam)
                    if v is not None:
                        return hasil | v
                    atas = 0                                 # hasilnya string lagi (Concat, Format): diikuti terus
                    if not balik:
                        return hasil | {""}
                else:
                    atas += (balik or op == 0x73) - am
                p += 5
                continue
            if op == 0x2A:                                   # return "...": dinilai dari nama methodnya
                return hasil | {self._dari_nama(self.m.s(self.m.tabel[6][mi - 1][3]))}
            am, tr = _IL_TUMPUK.get(op, (0, 0))
            n = _IL1.get(op)
            if n is None and op != 0x45:
                return hasil | {""}
            if am > atas:
                if op in (0x7D, 0x80):                       # stfld / stsfld
                    return hasil | {self._dari_nama(self._nama_field(struct.unpack_from("<I", d, p + 1)[0]))}
                if op in (0x0A, 0x0B, 0x0C, 0x0D):
                    return hasil | self._lokal(p + 1, akhir, kode0, mi, op - 0x0A, dalam)
                if op == 0x13:
                    return hasil | self._lokal(p + 2, akhir, kode0, mi, d[p + 1], dalam)
                if op == 0x25:                               # dup: ikuti salinan atasnya
                    atas += 0
                    p += 1
                    continue
                if op in (0x74, 0x75, 0x79, 0xA5, 0x8C):     # castclass, isinst, box
                    p += 5
                    continue
                if op == 0xA2:                               # stelem.ref: isi larik; dinilai dari pemakaian lariknya
                    atas = 0                                 # larik yang di-dup di bawahnya diikuti
                    p += 1
                    continue
                if op == 0x7A:
                    return hasil | {"kode"}
                return hasil | {""}
            atas += tr - am
            p += 1 + n if op != 0x45 else 5 + 4 * struct.unpack_from("<I", d, p + 1)[0]
        return hasil | {""}

    def _lokal(self, p, akhir, kode0, mi, no, dalam):
        """Disimpan ke variabel lokal: ikuti pembacaan pertamanya sesudah ini."""
        d = self.d
        while p < akhir and dalam < 4:
            op = d[p]
            if op == 0xFE:
                if d[p + 1] == 0x0C and struct.unpack_from("<H", d, p + 2)[0] == no:
                    return self.ikuti(p + 4, akhir, kode0, mi, dalam + 1)
                p += 2 + _IL2.get(d[p + 1], 0)
                continue
            if op == 0x45:
                p += 5 + 4 * struct.unpack_from("<I", d, p + 1)[0]
                continue
            if (0x06 <= op <= 0x09 and op - 6 == no) or (op == 0x11 and d[p + 1] == no):
                return self.ikuti(p + (1 if op < 0x0A else 2), akhir, kode0, mi, dalam + 1)
            n = _IL1.get(op)
            if n is None:
                break
            p += 1 + n
        return {""}

    def _nama_field(self, tok):
        t, i = tok >> 24, tok & 0xFFFFFF
        r = self.m.baris(t, i)
        return self.m.s(r[1]) if r and t in (4, 0x0A) else ""

    @staticmethod
    def _dari_nama(nm):
        nm = re.sub(r"^<(\w+)>k__BackingField$", r"\1", nm or "")
        nm = re.sub(r"^(?:get|set|Get|Set|Show|Display|Add|m)_?(?=[A-Z])", "", nm)
        j = jenis_kunci(nm)
        t = token_kunci(nm)
        if j == "tampil":
            return "tampil"
        if j == "kode" or (t and _RE_KUNCI_TEKNIS_LABEL.match(t[-1])):
            return "kode"
        return ""

    def _panggilan(self, nm, tn, k, n, idx, baru, dalam):
        """Nilai menjadi parameter ke-k. -> himpunan hasil, atau None bila keluaran panggilan harus diikuti."""
        if nm in _TERUSKAN and tn in ("String", "StringBuilder"):
            return None
        if baru:
            if _RE_TIPE_KODE.search(tn):
                return {"kode"}
        elif _RE_PAKAI_TAMPIL.match(nm) or (tn in ("GUI", "GUILayout", "EditorGUILayout") and nm in ("Label", "Button", "Box", "Toggle", "TextField", "Window")):
            return {"tampil"}
        elif idx is None:
            if _RE_PAKAI_KODE.match(nm) or _RE_TIPE_KODE.search(tn) or tn in ("PlayerPrefs", "Resources", "SceneManager", "Animator", "Input", "Path", "File", "Directory",
                                                                          "AudioMixer", "Application", "Type", "Enum", "AssetBundle", "Convert", "Encoding"):
                return {"kode"}
            if nm in ("Add", "set_Item") and tn.startswith("Dictionary"):
                return {"kode"} if k == 1 else {""}
            return {self._dari_nama(nm)}
        if idx is not None and k >= 1:
            v = {self._dari_nama(self.nama_param(idx, k))}
            if v == {""} and dalam < 3:
                v = self._dalam_method(idx, k, dalam)
            if v == {""}:
                v = {self._dari_nama(nm)}
            return v
        return {""}

    def _dalam_method(self, mi, k, dalam):
        """Parameter ke-k method game dipakai untuk apa di badannya."""
        kc = (mi, k)
        if kc in self._param:
            return self._param[kc]
        self._param[kc] = {""}
        if mi not in self.badan:
            return {""}
        a, n = self.badan[mi]
        d, p, akhir = self.d, a, a + n
        no = k if self._hitung(self.m.tabel[6][mi - 1][4])[1] else k - 1
        out = set()
        while p < akhir:
            op = d[p]
            if op == 0xFE:
                p += 2 + _IL2.get(d[p + 1], 0)
                continue
            if op == 0x45:
                p += 5 + 4 * struct.unpack_from("<I", d, p + 1)[0]
                continue
            if (0x02 <= op <= 0x05 and op - 2 == no) or (op == 0x0E and d[p + 1] == no):
                out |= self.ikuti(p + (1 if op < 6 else 2), akhir, a, mi, dalam + 1)
            x = _IL1.get(op)
            if x is None:
                break
            p += 1 + x
        self._param[kc] = out or {""}
        return self._param[kc]

    def semua(self):
        """-> {offset #US: "tampil" | "kode" | ""}"""
        per = {}
        for mi, (a, n) in self.badan.items():
            try:
                for q, off in il_ldstr(self.d, a, n):
                    try:
                        per.setdefault(off, set()).update(self.ikuti(q + 4, a + n, a, mi))
                    except (IndexError, KeyError, struct.error, TypeError):
                        per.setdefault(off, set()).add("")
            except (ValueError, IndexError, struct.error):
                continue
        return {o: "tampil" if "tampil" in v else "kode" if v == {"kode"} else "" for o, v in per.items()}


def il_pemakaian(data):
    """{offset #US: pemakaian} untuk satu DLL; {} bila metadatanya tidak bisa dibaca."""
    try:
        return AlurString(DotNetMeta(data)).semua()
    except (ValueError, IndexError, struct.error, KeyError):
        return {}
