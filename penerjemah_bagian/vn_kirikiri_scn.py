# Bagian dari penerjemah.py (vn_kirikiri_scn). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- KiriKiri Z .scn (PSB, kadang dibungkus "mdf" zlib)
# Kepala PSB v3/v4: "PSB\0", u16 versi, u16 enkripsi, u32 panjang kepala, lalu offset: nama, indeks string, data string,
# offset chunk, panjang chunk, data chunk, akar. Pohon nilai dibaca utuh lalu ditulis ulang (tabel string dibangun
# ulang); tabel nama & data chunk disalin apa adanya sehingga semua indeks tetap sama.
def _psb_u(d, p, n):
    return int.from_bytes(d[p:p + n], "little")


def _psb_arr(d, p):
    cs = d[p] - 0x0C
    if not 1 <= cs <= 4:
        raise ValueError("array PSB tidak valid")
    n = _psb_u(d, p + 1, cs)
    q = p + 1 + cs
    es = d[q] - 0x0C
    q += 1
    if n < 0 or not 0 <= es <= 8 or q + n * es > len(d):
        raise ValueError("array PSB tidak valid")
    return [_psb_u(d, q + i * es, es) for i in range(n)], q + n * es


def psb_baca(d):
    """-> dict(kepala, nama_mentah, chunk_mentah, nama[], akar). Node: ('nul',) ('b',v) ('i',v) ('f',tipe,raw) ('s',str)
    ('c',idx) ('ia',[..]) ('l',[..]) ('d',[kunci],[nilai])."""
    if d[:4] != b"PSB\0":
        raise ValueError("bukan PSB")
    ver, enk, hl = struct.unpack_from("<HHI", d, 4)
    if ver < 2 or not 40 <= hl <= 64:
        raise ValueError(f"PSB versi {ver} belum didukung")
    o_nama, o_str, o_sdat, o_cof, o_clen, o_cdat, o_akar = struct.unpack_from("<7I", d, 12)
    if not (hl <= o_nama < o_akar < o_str < o_sdat <= o_cof <= len(d)):
        raise ValueError("tata letak PSB tidak biasa" + (" (terenkripsi)" if enk else ""))
    a, p1 = _psb_arr(d, o_nama)
    b, p2 = _psb_arr(d, p1)
    c, _ = _psb_arr(d, p2)
    nama = []
    for idx in c:
        bs, i, jaga = [], idx, 0
        while True:
            par = b[i]
            bs.append((i - a[par]) & 0xFF)
            if par == 0:
                break
            i = par
            jaga += 1
            if jaga > 1024:
                raise ValueError("tabel nama PSB rusak")
        nama.append(bytes(x for x in reversed(bs) if x).decode("utf-8", "replace"))
    so, _ = _psb_arr(d, o_str)
    strs = []
    for o in so:
        a0 = o_sdat + o
        e = d.find(b"\0", a0)
        strs.append(d[a0:e if e >= 0 else len(d)].decode("utf-8", "surrogateescape"))

    def nilai(p, dalam):
        if dalam > 300:
            raise ValueError("PSB terlalu dalam")
        t = d[p]
        q = p + 1
        if t == 1:
            return ("nul",)
        if t in (2, 3):
            return ("b", t == 3)
        if t == 4:
            return ("i", 0)
        if 5 <= t <= 12:
            return ("i", int.from_bytes(d[q:q + t - 4], "little", signed=True))
        if 0x0D <= t <= 0x14:
            return ("ia", _psb_arr(d, p)[0])
        if 0x15 <= t <= 0x18:
            return ("s", strs[_psb_u(d, q, t - 0x14)])
        if 0x19 <= t <= 0x1C:
            return ("c", _psb_u(d, q, t - 0x18))
        if t == 0x1D:
            return ("f", t, b"")
        if t == 0x1E:
            return ("f", t, d[q:q + 4])
        if t == 0x1F:
            return ("f", t, d[q:q + 8])
        if t == 0x20:
            offs, e = _psb_arr(d, q)
            return ("l", [nilai(e + o, dalam + 1) for o in offs])
        if t == 0x21:
            ks, q2 = _psb_arr(d, q)
            offs, e = _psb_arr(d, q2)
            return ("d", ks, [nilai(e + o, dalam + 1) for o in offs])
        raise ValueError(f"tipe PSB tidak dikenal: {t}")
    return {"kepala": d[:hl], "nama_mentah": d[o_nama:o_akar], "chunk_mentah": d[o_cof:],
            "clen": o_clen - o_cof, "cdat": o_cdat - o_cof, "nama": nama, "akar": nilai(o_akar, 0)}


def _psb_n(v):
    n = 1
    while n < 8 and v >> (8 * n):
        n += 1
    return n


def _psb_tulis_arr(o, v):
    cs = min(_psb_n(len(v)), 4)
    o += bytes([0x0C + cs]) + len(v).to_bytes(cs, "little")
    es = _psb_n(max(v)) if v else 0
    o.append(0x0C + es)
    for x in v:
        o += x.to_bytes(es, "little")


def psb_tulis(doc):
    stri = {}

    def tulis(n, o):
        t = n[0]
        if t == "nul":
            o.append(1)
        elif t == "b":
            o.append(3 if n[1] else 2)
        elif t == "i":
            v = n[1]
            if v == 0:
                o.append(4)
            else:
                k = 1
                while k < 8 and not -(1 << (8 * k - 1)) <= v < (1 << (8 * k - 1)):
                    k += 1
                o.append(4 + k)
                o += v.to_bytes(k, "little", signed=True)
        elif t == "f":
            o.append(n[1])
            o += n[2]
        elif t == "s":
            i = stri.setdefault(n[1], len(stri))
            k = min(_psb_n(i), 4)
            o.append(0x14 + k)
            o += i.to_bytes(k, "little")
        elif t == "c":
            k = min(_psb_n(n[1]), 4)
            o.append(0x18 + k)
            o += n[1].to_bytes(k, "little")
        elif t == "ia":
            _psb_tulis_arr(o, n[1])
        else:
            anak = n[1] if t == "l" else n[2]
            blobs = []
            for x in anak:
                b = bytearray()
                tulis(x, b)
                blobs.append(bytes(b))
            sudah, offs, isi, acc = {}, [], bytearray(), 0
            for b in blobs:                      # isi kembar dipakai bersama (seperti file asli)
                if b not in sudah:
                    sudah[b] = acc
                    isi += b
                    acc += len(b)
                offs.append(sudah[b])
            o.append(0x20 if t == "l" else 0x21)
            if t == "d":
                _psb_tulis_arr(o, n[1])
            _psb_tulis_arr(o, offs)
            o += isi
    ent = bytearray()
    tulis(doc["akar"], ent)
    sd, offs = bytearray(), [0] * len(stri)
    for s, i in stri.items():
        offs[i] = len(sd)
        sd += s.encode("utf-8", "surrogateescape") + b"\0"
    so = bytearray()
    _psb_tulis_arr(so, offs)
    hl = len(doc["kepala"])
    o_akar = hl + len(doc["nama_mentah"])
    o_str = o_akar + len(ent)
    o_sdat = o_str + len(so)
    o_cof = o_sdat + len(sd)
    kep = bytearray(doc["kepala"])
    struct.pack_into("<7I", kep, 12, hl, o_str, o_sdat, o_cof, o_cof + doc["clen"], o_cof + doc["cdat"], o_akar)
    return bytes(kep) + doc["nama_mentah"] + bytes(ent) + bytes(so) + bytes(sd) + doc["chunk_mentah"]


def scn_buka(raw):
    """-> (doc, pakai_mdf)"""
    if raw[:4] == b"mdf\0":
        return psb_baca(zlib.decompress(raw[8:])), True
    return psb_baca(raw), False


def scn_simpan(doc, mdf):
    d = psb_tulis(doc)
    return b"mdf\0" + struct.pack("<I", len(d)) + zlib.compress(d, 9) if mdf else d


def _psb_ambil(doc, node, kunci):
    if not node or node[0] != "d":
        return None
    try:
        i = node[1].index(doc["nama"].index(kunci))
    except ValueError:
        return None
    return node[2][i]


def _psb_pasang(doc, node, kunci, nilai):
    try:
        i = node[1].index(doc["nama"].index(kunci))
    except ValueError:
        return False
    node[2][i] = nilai
    return True


def _scn_tampil(s):
    return s.replace("\r\n", "\n").replace("\\n", "\n")


def _scn_mentah(s):
    return s.replace("\r\n", "\n").replace("\r", "").replace("\n", "\\n")


def scn_titik(doc):
    """Semua teks di .scn -> [(jenis N/M/S, id, teks_tampil, pembicara, fungsi_ganti(teks_baru))]."""
    out = []
    akar = doc["akar"]
    scenes = _psb_ambil(doc, akar, "scenes")
    if not scenes or scenes[0] != "l":
        return out
    for si, sc in enumerate(scenes[1]):
        texts = _psb_ambil(doc, sc, "texts")
        if texts and texts[0] == "l":
            for ti, t in enumerate(texts[1]):
                if t[0] != "l" or len(t[1]) < 2:
                    continue
                it = t[1]
                nm = it[0][1] if it[0][0] == "s" and it[0][1] else None
                if it[1][0] == "l":                 # bentuk baru: [nama, [varian bahasa...], suara]
                    var = it[1][1]
                    if not var or var[0][0] != "l":
                        continue
                    v0 = var[0][1]
                    tambal = len(var) >= 2 and var[-1][0] == "l"
                    if nm:
                        def g_nama(baru, it=it, var=var, tambal=tambal):
                            if tambal and var[-1][1]:
                                var[-1][1][0] = ("s", baru)
                            else:
                                it[0] = ("s", baru)
                        out.append(("N", f"N{si}-{ti}", nm, None, g_nama))
                    if len(v0) < 2 or v0[1][0] != "s" or not v0[1][1]:
                        continue

                    def g_teks(baru, v0=v0, var=var, tambal=tambal):
                        r = _scn_mentah(baru)
                        if tambal:
                            vl = var[-1][1]
                            while len(vl) < 2:
                                vl.append(("s", ""))
                            vl[1] = ("s", r)
                            return
                        v0[1] = ("s", r)
                        if len(v0) > 2 and v0[2][0] == "i":
                            v0[2] = ("i", len(re.sub(r"\[[^\]]*\]", "", r.replace("\\n", ""))))
                        for k in range(3, len(v0)):
                            if v0[k][0] == "s":
                                v0[k] = ("s", r.replace("\\n", ""))
                    out.append(("M", f"T{si}-{ti}", _scn_tampil(v0[1][1]), nm, g_teks))
                elif len(it) >= 3 and it[2][0] == "s" and it[2][1]:   # bentuk lama: [nama, nama_tampil, teks, ...]
                    if nm:
                        def g_nama2(baru, it=it):
                            if it[1][0] == "s" and it[1][1]:
                                it[1] = ("s", baru)
                            else:
                                it[0] = ("s", baru)
                        out.append(("N", f"N{si}-{ti}", it[1][1] if it[1][0] == "s" and it[1][1] else nm, None, g_nama2))

                    def g_teks2(baru, it=it):
                        it[2] = ("s", _scn_mentah(baru))
                    out.append(("M", f"T{si}-{ti}", _scn_tampil(it[2][1]), nm, g_teks2))
        sels = _psb_ambil(doc, sc, "selects")
        if sels and sels[0] == "l":
            for ki, s in enumerate(sels[1]):
                tn = _psb_ambil(doc, s, "text")
                if not tn or tn[0] != "s" or not tn[1]:
                    continue

                def g_pil(baru, s=s):
                    r = ("s", _scn_mentah(baru))
                    lang = _psb_ambil(doc, s, "language")
                    akhir = lang[1][-1] if lang and lang[0] == "l" and len(lang[1]) >= 2 else None
                    if akhir and akhir[0] == "d":
                        _psb_pasang(doc, akhir, "text", r)
                        return
                    _psb_pasang(doc, s, "text", r)
                    if lang and lang[0] == "l" and lang[1] and lang[1][0][0] == "d":
                        _psb_pasang(doc, lang[1][0], "text", r)
                out.append(("S", f"S{si}-{ki}", _scn_tampil(tn[1]), None, g_pil))
    return out


def scn_ekstrak_file(rel, raw, nama_ada):
    doc, _m = scn_buka(raw)
    hasil = []
    for j, pid, teks, pem, _g in scn_titik(doc):
        if j == "N":
            if teks not in nama_ada:
                nama_ada[teks] = entri("nama tokoh", f"nama:{teks}", teks, "nama")
            continue
        e = entri(rel, pid, teks, "dialog" if j == "M" else "pilihan")
        if pem:
            e["pembicara"] = pem
        e["grup"] = rel
        hasil.append(e)
    return hasil


def scn_inject_file(raw, daftar, tl_nama, lap, pola):
    doc, mdf = scn_buka(raw)
    ubah = 0
    for j, pid, teks, _p, ganti in scn_titik(doc):
        if j == "N":
            baru = tl_nama.get(teks)
        else:
            e = daftar.get(pid)
            baru = terjemahan_valid(e, pola, lap) if e else None
            if baru is not None:
                lap.dipakai += 1
        if baru is not None and baru != teks:
            ganti(baru)
            ubah += 1
    return scn_simpan(doc, mdf) if ubah else None


