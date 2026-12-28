# Bagian dari penerjemah.py (vn_circus). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- Circus / Adv32 (.mes lepas atau di dalam .pck)
# .mes: u32 N, N x u32 offset (relatif ke 4+4N) yang menunjuk awal tiap pesan/nama/suara, lalu kode.
# Op 0x4B = nama tokoh, 0x4C = pesan, disusul teks NUL; tiap byte = byte Shift-JIS - 0x20. Lompatan memakai label nama,
# jadi saat teks berubah panjang cukup tabel offset di kepala yang digeser. Huruf latin disimpan sebagai huruf lebar
# (font game tidak punya huruf latin biasa): diubah ke ASCII saat ekstrak dan dikembalikan ke huruf lebar saat inject.
# .pck: u32 jumlah, (offset,ukuran) x jumlah, lalu entri 0x40 = nama[0x38] + offset + ukuran.
KODE_CIRCUS = re.compile(r"\\[A-Za-z]")


def mes_urai(d):
    """-> (n, base, offs[], segmen [(pos_op, awal, akhir, op)]) ; ValueError bila bukan .mes"""
    if len(d) < 12:
        raise ValueError("bukan .mes")
    n = _u32(d, 0)
    base = 4 + 4 * n
    if not 1 <= n <= 1000000 or base >= len(d):
        raise ValueError("bukan .mes")
    offs = list(struct.unpack_from(f"<{n}I", d, 4))
    if any(b < a for a, b in zip(offs, offs[1:])) or base + offs[-1] >= len(d):
        raise ValueError("tabel offset .mes tidak valid")
    seg, akhir, teks, cocok = [], -1, 0, 0
    for o in offs:
        p = base + o
        if p == akhir:
            continue
        akhir = p
        op = d[p]
        if op in (0x4B, 0x4C, 0x36):
            cocok += 1
        if op not in (0x4B, 0x4C):
            continue
        e = d.find(b"\0", p + 1)
        if e < 0:
            raise ValueError("teks .mes tak berujung")
        seg.append((p, p + 1, e, op))
        teks += 1
    if not teks or cocok * 10 < len(set(offs)) * 9:
        raise ValueError("bukan .mes Circus yang dikenali")
    return n, base, offs, seg


def _mes_dek(b):
    s = bytes((c + 0x20) & 0xFF for c in b).decode(enc_vn(), "replace")
    return "".join(" " if c == "　" else chr(ord(c) - 0xFEE0) if "！" <= c <= "～" else c for c in s)


def _mes_enk(t):
    out = []
    for c in t.replace("\r", ""):
        m = c if c == "\n" else "　" if c == " " else chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c
        try:
            m.encode(enc_vn())
        except UnicodeEncodeError:
            m = teks_sjis_aman(m) or "？"
            m = "".join(chr(ord(x) + 0xFEE0) if "!" <= x <= "~" else x for x in m)
        out.append(m)
    b = "".join(out).encode(enc_vn(), "replace")
    return bytes((c - 0x20) & 0xFF for c in b)


def mes_tulis(d, ganti):
    """ganti {pos_op: teks_baru}"""
    n, base, offs, seg = mes_urai(d)
    out, cur, delta = bytearray(d[:base]), base, []
    for p, a, e, op in seg:
        if p not in ganti:
            continue
        nb = _mes_enk(ganti[p])
        if 0 in nb:
            continue
        out += d[cur:a] + nb
        cur = e
        delta.append((p, len(nb) - (e - a)))
    out += d[cur:]
    acc, j = 0, 0
    for i, o in enumerate(offs):
        while j < len(delta) and delta[j][0] < base + o:
            acc += delta[j][1]
            j += 1
        struct.pack_into("<I", out, 4 + 4 * i, o + acc)
    return bytes(out)


def circus_pck_indeks(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        n = _u32(f.read(4), 0)
        if not 0 < n <= 500000 or 4 + n * 0x48 > size:
            return None
        pas = f.read(n * 8)
        tab = f.read(n * 0x40)
    awal, out = 4 + n * 0x48, []
    for i in range(n):
        nm = tab[i * 0x40:i * 0x40 + 0x38].split(b"\0")[0]
        o, s = struct.unpack_from("<II", tab, i * 0x40 + 0x38)
        if not nm or o < awal or o + s > size or struct.unpack_from("<II", pas, i * 8) != (o, s):
            return None
        out.append((nm.decode("cp932", "replace"), o, s, i))
    return out


def circus_cek(d, isi):
    for r, ds, fs in os.walk(d):
        if r[len(d):].count(os.sep) >= 3:
            ds[:] = []
        for f in fs:
            p = os.path.join(r, f)
            fl = f.lower()
            try:
                if fl.endswith(".mes"):
                    mes_urai(_baca(p, "rb"))
                    return True
                if fl.endswith(".pck") and r == d:
                    ent = circus_pck_indeks(p)
                    if ent and any(e[0].lower().endswith(".mes") for e in ent):
                        return True
            except Exception:
                catat_galat_diam()
    return False


def circus_sumber(pr):
    """-> [(rel, 'lepas'|'pck', path_game, path_bersih, nama_entri, data)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for r, ds, fs in os.walk(pr.root):
        if r[len(pr.root):].count(os.sep) >= 3:
            ds[:] = []
        ds[:] = sorted(x for x in ds if not x.startswith("_"))
        for f in sorted(fs):
            p = os.path.join(r, f)
            if os.path.abspath(p) in dibuat:
                continue
            rel = os.path.relpath(p, pr.root).replace("\\", "/")
            fl = f.lower()
            try:
                if fl.endswith(".mes"):
                    d = _baca(pr.cadangkan(p), "rb")
                    mes_urai(d)
                    out.append((rel, "lepas", p, None, f, d))
                elif fl.endswith(".pck") and r == pr.root:
                    ent = circus_pck_indeks(p)
                    if not ent or not any(e[0].lower().endswith(".mes") for e in ent):
                        continue
                    src = pr.cadangkan(p)
                    with open(src, "rb") as h:
                        for nm, o, s, _i in ent:
                            if nm.lower().endswith(".mes"):
                                h.seek(o)
                                d = h.read(s)
                                try:
                                    mes_urai(d)
                                except ValueError:
                                    continue
                                out.append((f"{rel}/{nm}", "pck", p, src, nm, d))
            except ValueError:
                pass
            except Exception as e:
                print(f"[SKIP] {rel}: {e.__class__.__name__}: {str(e)[:100]}")
    return out


def circus_ekstrak(pr):
    entries, nama_ada = [], {}
    for rel, _j, _p, _s, _n, d in circus_sumber(pr):
        _n2, _b, _o, seg = mes_urai(d)
        nm_aktif = None
        for p, a, e, op in seg:
            t = _mes_dek(d[a:e])
            if not t.strip():
                continue
            if op == 0x4B:
                nm_aktif = t
                if t not in nama_ada:
                    nama_ada[t] = entri("nama tokoh", f"nama:{t}", t, "nama")
                continue
            en = entri(rel, f"M{p:x}", t, "dialog")
            if nm_aktif:
                en["pembicara"] = nm_aktif
            nm_aktif = None
            en["grup"] = rel
            entries.append(en)
    return entries + list(nama_ada.values())


def circus_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_CIRCUS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_pck, n = {}, 0
    for rel, jenis, p, src, nm, d in circus_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        _n2, _b, _o, seg = mes_urai(d)
        ganti = {}
        for pos, a, e, op in seg:
            t = _mes_dek(d[a:e])
            if op == 0x4B:
                baru = tl_nama.get(t)
            else:
                en = daftar.get(f"M{pos:x}")
                baru = terjemahan_valid(en, KODE_CIRCUS, lap) if en else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is not None and baru != t:
                ganti[pos] = baru
        if not ganti:
            continue
        data = mes_tulis(d, ganti)
        if jenis == "lepas":
            tulis_atomik(p, data)
            n += 1
        else:
            per_pck.setdefault((p, src), {})[nm] = data
    for (p, src), gt in per_pck.items():
        tmp = p + ".sementara"
        shutil.copyfile(src, tmp)
        gt_ent = circus_pck_indeks(src)
        with open(tmp, "r+b") as o:
            for nm, _off, _sz, i in gt_ent:
                if nm not in gt:
                    continue
                o.seek(0, 2)
                pos = o.tell()
                o.write(gt[nm])
                isi = struct.pack("<II", pos, len(gt[nm]))
                o.seek(4 + i * 8)
                o.write(isi)
                o.seek(4 + len(gt_ent) * 8 + i * 0x40 + 0x38)
                o.write(isi)
        os.replace(tmp, p)
        n += len(gt)
        print(f"  {os.path.basename(p)}: {len(gt)} skrip diperbarui (asli aman di _asli/).")
    return n


