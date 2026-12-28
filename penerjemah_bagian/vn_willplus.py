# Bagian dari penerjemah.py (vn_willplus). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ---------------------------------------------------------- WillPlus / AdvHD (.ws2 di dalam .arc)
# Arsip .arc tanpa tanda: u32 jumlah_ekstensi; tiap ekstensi: ext[4] + u32 jumlah + u32 offset_tabel;
# tiap entri: nama[8 atau 12] + u32 ukuran + u32 offset (mutlak). Skrip .ws2 kadang diputar 2 bit per byte.
# Skrip dibaca dengan tabel operand per opcode (3 generasi mesin, dicoba berurutan): B=u8 H=u16 I=u32
# F=f32 A=alamat u32 S=string-NUL, huruf R = ulangi operand sebelumnya sebanyak u8.
# Teks boleh berubah panjang: semua operand alamat (A) dihitung ulang saat inject.
_WS2_SPEK = ("""
00 01=BHFAA 02=A 04=S 05 06=A 07=S 08=B 09=BHF 0a=HF 0b=HB 0c=HBHR 0d=HHF 0e=HHB 0f=B 11=SF 12=SBS 13
14=ISS 15=S 16=B 17 18=BS 19 1a=S 1b=B 1c=SSH 1d=H 1e=SSFFHHB 1f=SF 20=SFH 21=SHHH 22=SB
28=SSFFHHBHHB 29=SF 2a=SFH 2b=S 2c=S 2d=SB 2e 2f=SHF 32=S 33=SSBB 34=SSBB 35=SSBBB 36=SFFFFFFFBB 37=S
38=SB 39=SBBHR 3a=SBB 3b=SSHHHFFFFFFFF 3c=S 3d=H 3e 3f=SR 40=SSB 41=SB 42=SH 43=S 44=SSB 45=SHFFFF
46=SHBFFFF 47=SSHBBFFFFFHF 48=SSHBBS 49=SSS 4a=SS 4b=SHHFFFF 4c=SHHBFFFF 4d=SSHHBBFFFFFHF 4e=SSHHBBS
4f=SSHS 50=SSH 51=SSHFB 52=SSFHFBS 53=SS 54=SSS 55=SS 56=SBHFFFFFFFFFFFBFFFFBHSHSSF 57=SH 58=SS
59=SSH 5a=SHR 5b=SHB 5c=S 5d=SSB 5e=SFF 64=B 65=HBFFBS 66=S 67=BBHFFFFFB 68=B 6e=SS 6f=S 70=SH 71
72=SS 73=SSH fa fb=B fc=H fd fe=S ff""", """
1c=SSHB 5f=S 60=HHHH 61=BFFFF 62=S 63=SB 69=SBBFFFFFHF 6a=SHBBS 74=SS 75=SS 78=SSBB 79=SSF 7a=SSFBBS
7b=SS 7c=SSF 7d=SF 7e=S c8 c9=SSHHH ca=SS cb=SBB cc cd=SSSSSFB ce=B cf=SSF d0=SH d1=SH d2=S d3=S
d4=SHH f8 f9=BS""", """
11=SBF 14=ISSB 15=SB 16=BB 1e=SSFFHHBF 28=SSFFHHBHHBF 6b=SS 6c=SFF 78=SSBBB 7f=SFFFFF 80=S 81=SBSFFB
82=SSF 83=SSFF 84=SSSFHF 85=SSBF 86=SFFF 87=SF 88=SSSFHF 8c=SSSBB 8d=ISSBBS 8e=ISSBBS 8f=SS 90=S
96=HFFFF 97=HBFFFF 98=SHBBFFFFFHF 99=SHBBS 9a 9b=S 9c=SS 9d=S 9e=SB 9f=SB c9=SSHHHH e6=II e7 e8 f0=B""")


def _ws2_buat_tabel():
    out, cur = [], {}
    for blok in _WS2_SPEK:
        cur = dict(cur)
        for t in blok.split():
            op, _, sig = t.partition("=")
            cur[int(op, 16)] = sig
        out.append(cur)
    return out


WS2_OPS = _ws2_buat_tabel()
_ROR2 = bytes(((b >> 2) | (b << 6)) & 0xFF for b in range(256))
_ROL2 = bytes(((b << 2) | (b >> 6)) & 0xFF for b in range(256))
KODE_WILLPLUS = re.compile(r"%[A-Z]{1,3}\d*;?|\\[nrt]")
RE_WS2_EKOR = re.compile(r"(?:%[KP])+$")


class _Ws2Gagal(Exception):
    pass


def ws2_urai(d, ops):
    """Disassembler -> (teks [(off, panjang_tanpa_nul, jenis)], posisi_alamat). jenis: N nama, M pesan, P pilihan."""
    n, batas = len(d), len(d) - 8
    teks, alamat = [], []
    pos = 0

    def u8():
        nonlocal pos
        if pos >= n:
            raise _Ws2Gagal
        pos += 1
        return d[pos - 1]

    def operand(c, hasil):
        nonlocal pos
        if c == "B":
            hasil.append(u8())
        elif c in "HIFA":
            k = 2 if c == "H" else 4
            if pos + k > n:
                raise _Ws2Gagal
            if c == "A":
                alamat.append(pos)
            pos += k
            hasil.append(None)
        elif c == "S":
            e = d.find(b"\0", pos)
            if e < 0:
                raise _Ws2Gagal
            hasil.append((pos, e - pos))
            pos = e + 1
        else:
            raise _Ws2Gagal

    def operands(sig):
        hasil, i = [], 0
        while i < len(sig):
            if i + 1 < len(sig) and sig[i + 1] == "R":
                for _ in range(u8()):
                    operand(sig[i], hasil)
                i += 2
            else:
                operand(sig[i], hasil)
                i += 1
        return hasil

    def instruksi():
        op = u8()
        sig = ops.get(op)
        if sig is None:
            raise _Ws2Gagal
        return op, operands(sig)

    while pos < batas:
        op, o = instruksi()
        if op == 0x0F:                                 # pilihan: tiap opsi H S B H + 1 instruksi lompat
            for _ in range(o[0]):
                oo = operands("HSBH")
                if oo[1][1]:
                    teks.append((oo[1][0], oo[1][1], "P"))
                instruksi()
        elif op == 0x14 and len(o) >= 3 and o[2][1]:
            teks.append((o[2][0], o[2][1], "M"))
        elif op == 0x15 and o and o[0][1]:
            teks.append((o[0][0], o[0][1], "N"))
        elif op == 0x3F:
            tanda = False
            for s in o:
                if d[s[0]:s[0] + s[1]] == b"char":
                    tanda = True
                elif tanda and s[1]:
                    teks.append((s[0], s[1], "M"))
                    tanda = False
        elif op == 0x72 and len(o) >= 2 and o[1][1]:
            teks.append((o[1][0], o[1][1], "M"))
    teks.sort()
    return teks, alamat


def ws2_baca(raw):
    """-> (data_terdekripsi, terenkripsi?, teks, alamat) atau None bila bukan .ws2 yang dikenali."""
    if len(raw) < 16:
        return None
    kosong = None
    for enc, d in ((False, raw), (True, raw.translate(_ROR2))):
        for ops in WS2_OPS:
            try:
                t, a = ws2_urai(d, ops)
            except (_Ws2Gagal, IndexError):
                continue
            if t:
                return d, enc, t, a
            kosong = kosong or (d, enc, t, a)      # terurai tapi tanpa teks: bisa kebetulan, coba cara baca lain dulu
    return kosong


def ws2_pecah(jenis, s):
    """-> (awalan, isi, akhiran) : %LC/%LF di depan nama, %K%P di belakang pesan disimpan utuh."""
    if jenis == "N":
        a = s[:3] if s[:3] in ("%LC", "%LF") else ""
        return a, s[len(a):], ""
    m = RE_WS2_EKOR.search(s)
    k = m.group(0) if m else ""
    return "", s[:len(s) - len(k)], k


def ws2_ganti(d, enc, alamat, ganti):
    """ganti {off: (panjang_lama_tanpa_nul, bytes_baru_tanpa_nul)} -> bytes skrip baru (dienkripsi lagi bila perlu)."""
    urut = sorted(ganti.items())
    out, cur, titik, geser = bytearray(), 0, [], 0
    for off, (lama, baru) in urut:
        out += d[cur:off] + baru
        cur = off + lama
        geser += len(baru) - lama
        titik.append((cur, geser))                 # posisi >= cur (lama) bergeser sebesar 'geser'
    out += d[cur:]
    kunci = [t for t, _ in titik]

    def peta(x):
        i = bisect.bisect_right(kunci, x)
        return x + (titik[i - 1][1] if i else 0)
    for p in alamat:
        np = peta(p)
        struct.pack_into("<I", out, np, peta(struct.unpack_from("<I", d, p)[0]))
    out = bytes(out)
    return out.translate(_ROL2) if enc else out


def will_arc_indeks(path):
    """-> [(nama, offset, ukuran, posisi_entri_di_indeks, panjang_nama)] atau None bila bukan arsip WillPlus."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            kepala = f.read(4)
            if len(kepala) < 4:
                return None
            ne = _u32(kepala, 0)
            if not 1 <= ne <= 64 or 4 + ne * 12 > size:
                return None
            dirs = f.read(ne * 12)
            for nlen in (8, 12):
                es = nlen + 8
                akhir_tabel = 4 + ne * 12
                for i in range(ne):
                    c, t = struct.unpack_from("<II", dirs, i * 12 + 4)
                    if c:
                        akhir_tabel = max(akhir_tabel, t + c * es)
                out, ok = [], True
                for i in range(ne):
                    ext = dirs[i * 12:i * 12 + 4].split(b"\0")[0]
                    c, t = struct.unpack_from("<II", dirs, i * 12 + 4)
                    if not ext or any(b < 0x21 or b > 0x7E for b in ext) or c > 500000 or t + c * es > size:
                        ok = False
                        break
                    f.seek(t)
                    tab = f.read(c * es)
                    for k in range(c):
                        nm = tab[k * es:k * es + nlen].split(b"\0")[0]
                        sz, off = struct.unpack_from("<II", tab, k * es + nlen)
                        if not nm or any(b < 0x20 for b in nm) or off < akhir_tabel or off + sz > size:
                            ok = False
                            break
                        out.append((nm.decode("cp932", "replace") + "." + ext.decode("ascii"), off, sz, t + k * es, nlen))
                    if not ok:
                        break
                if ok and out:
                    return out
    except OSError:
        pass
    return None


def will_cek(d, isi):
    low = [f.lower() for f in isi]
    if any(f.endswith(".ws2") for f in low):
        return True
    for f in isi:
        if f.lower().endswith(".arc") and os.path.isfile(os.path.join(d, f)):
            ent = will_arc_indeks(os.path.join(d, f))
            if ent and any(n.lower().endswith(".ws2") for n, *_ in ent):
                return True
    return False


def will_sumber(pr):
    """-> [(rel, jenis('arc'|'lepas'), path_bersih, nama_entri, raw)]"""
    dibuat = {os.path.abspath(p) for p in pr.daftar_dibuat()}
    out = []
    for f in sorted(os.listdir(pr.root)):
        p = os.path.join(pr.root, f)
        if not os.path.isfile(p) or os.path.abspath(p) in dibuat:
            continue
        fl = f.lower()
        try:
            if fl.endswith(".ws2"):
                src = pr.cadangkan(p)
                with open(src, "rb") as h:
                    out.append((f, "lepas", src, f, h.read()))
            elif fl.endswith(".arc"):
                ent = will_arc_indeks(p)
                if not ent or not any(n.lower().endswith(".ws2") for n, *_ in ent):
                    continue
                src = pr.cadangkan(p)
                with open(src, "rb") as h:
                    for nama, off, sz, _ip, _nl in will_arc_indeks(src):
                        if nama.lower().endswith(".ws2"):
                            h.seek(off)
                            out.append((f"{f}/{nama}", "arc", src, nama, h.read(sz)))
        except Exception as e:
            print(f"[SKIP] {f}: {e.__class__.__name__}: {str(e)[:80]}")
    return out


def will_ekstrak(pr):
    entries, nama_ada, gagal = [], {}, 0
    for rel, _j, _src, _nm, raw in will_sumber(pr):
        r = ws2_baca(raw)
        if not r:
            gagal += 1
            continue
        d, _enc, teks, _a = r
        nm_aktif = None
        for off, ln, j in teks:
            awal, isi, _akh = ws2_pecah(j, d[off:off + ln].decode(enc_vn(), "replace"))
            if not isi.strip():
                continue
            if j == "N":
                nm_aktif = isi
                if isi not in nama_ada:
                    nama_ada[isi] = entri("nama tokoh", f"nama:{isi}", isi, "nama")
                continue
            e = entri(rel, f"{j}{off:x}", isi, "dialog" if j == "M" else "pilihan")
            if j == "M" and nm_aktif:
                e["pembicara"] = nm_aktif
            nm_aktif = None
            e["grup"] = rel
            entries.append(e)
    if gagal:
        print(f"  [!] {gagal} skrip .ws2 tidak dikenali (versi mesin berbeda) dan dilewati.")
    return entries + list(nama_ada.values())


def will_inject(pr, entries, lap):
    tl_nama, per_file = {}, {}
    for e in entries:
        if e.get("kind") == "nama" and e["path"].startswith("nama:"):
            tl = terjemahan_valid(e, KODE_WILLPLUS, lap)
            if tl is not None:
                tl_nama[e["original"]] = tl.replace("\n", " ").strip()
                lap.dipakai += 1
        else:
            per_file.setdefault(e["file"], {})[e["path"]] = e
    per_arc, n = {}, 0
    for rel, jenis, src, nama, raw in will_sumber(pr):
        daftar = per_file.get(rel, {})
        if not daftar and not tl_nama:
            continue
        r = ws2_baca(raw)
        if not r:
            continue
        d, enc, teks, alamat = r
        ganti = {}
        for off, ln, j in teks:
            awal, isi, akh = ws2_pecah(j, d[off:off + ln].decode(enc_vn(), "replace"))
            if j == "N":
                baru = tl_nama.get(isi)
            else:
                e = daftar.get(f"{j}{off:x}")
                baru = terjemahan_valid(e, KODE_WILLPLUS, lap) if e else None
                if baru is not None:
                    lap.dipakai += 1
            if baru is None or baru == isi:
                continue
            ganti[off] = (ln, (awal + teks_sjis_aman(baru) + akh).encode(enc_vn(), "replace").replace(b"\0", b" "))
        if not ganti:
            continue
        data = ws2_ganti(d, enc, alamat, ganti)
        if jenis == "lepas":
            tulis_atomik(os.path.join(pr.root, rel), data)
            n += 1
        else:
            per_arc.setdefault((rel.split("/", 1)[0], src), {})[nama] = data
    for (arc, src), gt in per_arc.items():
        will_arc_tulis(src, os.path.join(pr.root, arc), gt)
        print(f"  {arc}: {len(gt)} skrip diperbarui (arsip dibangun ulang; asli aman di _asli/).")
        n += len(gt)
    return n


def will_arc_tulis(src, dst, ganti):
    """Salin arsip asli lalu taruh skrip baru di ujung file; entri indeksnya diarahkan ke data baru."""
    ent = will_arc_indeks(src)
    tmp = dst + ".sementara"
    shutil.copyfile(src, tmp)
    with open(tmp, "r+b") as o:
        o.seek(0, 2)
        for nama, _off, _sz, ip, nlen in ent:
            if nama in ganti:
                pos = o.tell()
                o.write(ganti[nama])
                o.seek(ip + nlen)
                o.write(struct.pack("<II", len(ganti[nama]), pos))
                o.seek(0, 2)
    os.replace(tmp, dst)


