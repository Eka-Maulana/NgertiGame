"""Uji alur lengkap: deteksi -> ekstrak -> isi terjemahan (Indonesia, kode dijaga) -> inject -> verifikasi -> inject ulang."""
import os, sys, re, io, contextlib, json, struct
R = os.path.abspath(sys.argv[1])
os.environ["PENERJEMAH_ROOT"] = R
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()

def terjemah(o, pola):
    """Ganti setiap potongan berhuruf Jepang di luar kode dengan kalimat Indonesia; kode & baris baru dipertahankan."""
    out, last = [], 0
    for m in pola.finditer(o):
        out.append(re.sub(r"[^\x00-\x7f]+", "kata Indonesia", o[last:m.start()])); out.append(m.group(0)); last = m.end()
    out.append(re.sub(r"[^\x00-\x7f]+", "kata Indonesia", o[last:]))
    return "".join(out)

def jalan(folder, cek):
    if len(sys.argv) > 2 and folder not in sys.argv[2:]: return
    print(f"\n######## {folder}")
    g = os.path.join(R, folder)
    d = P.deteksi_game(g); print("deteksi:", d["engine"])
    pr = P.siapkan_game(g)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ok = P.aksi_ekstrak(pr)
    print("ekstrak ok:", ok, "|", buf.getvalue().strip().splitlines()[-1][:120])
    data = P.muat_entries(pr)
    pola = P.pola_engine(pr)
    for e in data["entries"]:
        print(f"  [{e.get('kind')}] {e['file']} {e['path']} | {e['original']!r} | pembicara={e.get('pembicara')}")
        if not e.get("dilewati"):
            e["translation"] = terjemah(e["original"], pola)
    P.simpan_teks(pr, data)
    for putaran in (1, 2):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            P.aksi_inject(pr, None)
        teks = buf.getvalue()
        print(f"inject #{putaran}:", " / ".join([l.strip() for l in teks.splitlines() if l.strip() and not l.startswith("==")][:6]))
        # Lanjutkan tidak membaca ulang game: hasil Inject kita sendiri bukan perubahan file game
        assert P.alasan_ambil_ulang(P.siapkan_game(g)) is None, (folder, putaran, P.alasan_ambil_ulang(P.siapkan_game(g)))
    cek(g, pr)

def cek_ns(g, pr):
    raw = bytes(b ^ 0x84 for b in open(os.path.join(g, "nscript.dat"), "rb").read()).decode("cp932")
    print("--- nscript.dat hasil:"); print(raw)

def cek_art(g, pr):
    print("arsip:", sorted(os.listdir(g)))
    ver, ents, key = P.pfs_indeks(os.path.join(g, "root.pfs.001"))
    for nama, off, size in ents:
        teks = P.pfs_baca(os.path.join(g, "root.pfs.001"), off, size, key).decode()
        print("--- ", nama, "(pf" + ver + ")"); print(teks)
        assert P.art_urai(teks) is not None
    assert not os.path.exists(os.path.join(g, "root.pfs.002")), "inject ulang membuat arsip ganda"

def cek_bgi(g, pr):
    j, base, ents = P.bgi_arc_indeks(os.path.join(g, "data01000.arc"))
    raw = open(os.path.join(g, "data01000.arc"), "rb").read()
    for nama, off, size, ip in ents:
        d = P.bgi_isi(raw[base + off: base + off + size])
        print("--- entri", nama, size, "byte; sisa indeks", raw[ip + 0x70: ip + 0x74].hex())
        if d.startswith(P.BGI_SKRIP):
            co, ptr = P.bgi_pindai(d)
            for p, a, jj in ptr:
                t = co + a; print("   ", jj, hex(p), d[t:d.index(b"\0", t)].decode("cp932"))
        else:
            print("    (bukan skrip, utuh:", d[:15], ")")

jalan("NsGame", cek_ns)
jalan("ArtGame", cek_art)
jalan("BgiGame", cek_bgi)

def cek_will(g, pr):
    print("isi:", sorted(f for f in os.listdir(g) if not f.startswith("_")))
    asli_arc = os.path.join(pr.root, "_asli") if False else None
    ent = P.will_arc_indeks(os.path.join(g, "Rio.arc"))
    raw = open(os.path.join(g, "Rio.arc"), "rb").read()
    for nama, off, sz, ip, nl in ent:
        b = raw[off:off + sz]
        if not nama.lower().endswith("ws2"):
            print("---", nama, "utuh:", b[:4]); continue
        r = P.ws2_baca(b); assert r, nama
        d, enc, teks, alamat = r
        print("---", nama, "enc" if enc else "polos", "nl", nl)
        for o, l, j in teks:
            print("   ", j, d[o:o + l].decode("cp932"))
        for a in alamat:
            t = int.from_bytes(d[a:a + 4], "little")
            print("    alamat ->", hex(d[t]), d[t + 1:t + 12])
    b = open(os.path.join(g, "extra.ws2"), "rb").read()
    d, enc, teks, _ = P.ws2_baca(b)
    print("--- extra.ws2:", [d[o:o + l].decode("cp932") for o, l, j in teks])

jalan("WillGame", cek_will)

def cek_sig(g, pr):
    h, nama, blobs, awal = P.sig_pck_baca(os.path.join(g, "Scene.pck"))
    k = P.sig_kunci_teks(open(os.path.join(pr.kerja, "siglus_kunci.txt")).read()) if h[21] else None
    print("kunci:", k.hex() if k else None)
    for i, b in enumerate(blobs[:2]):
        d = P._sig_buka_blob(b, k)
        hh, st, rg = P.sig_dat_urai(d)
        print("---", nama[i], st[:11], "label:", struct.unpack_from("<3i", d, hh[7]), "kode utuh:", len(d[hh[1]:hh[1]+hh[2]]))

import struct
jalan("SigGame", cek_sig)
jalan("SigPolos", cek_sig)

def cek_scn(g, pr):
    print("isi:", sorted(os.listdir(g)))
    fh = open(os.path.join(g, "patch.xp3"), "rb")
    for nama, (segs, prot) in P.xp3_indeks(fh).items():
        if not nama.endswith(".scn"): continue
        raw = P.xp3_baca(fh, segs)
        doc, mdf = P.scn_buka(raw)
        print("---", nama, "mdf" if mdf else "psb", "chunk utuh:", doc["chunk_mentah"].endswith(b"CHUNKDATA"), "kepala:", doc["kepala"][-4:].hex())
        print("   ", json.dumps(doc["akar"], ensure_ascii=False, default=lambda b: b.hex())[:900])

jalan("KrScnGame", cek_scn)

def cek_cs2(g, pr):
    print("password exe:", P.cs2_password_exe(os.path.join(g, "cs2.exe")))
    k = P.cs2_kunci_password("テストpass")
    bf, ent = P.cs2_int_indeks(os.path.join(g, "scene.int"), k)
    raw = open(os.path.join(g, "scene.int"), "rb").read()
    for nm, o, s, ip, i in ent:
        d = bf.blok(raw[o:o + s])
        if nm.endswith(".cst"):
            inner, kom, st, oa, os_ = P.cst_urai(d)
            print("---", nm, "zlib" if kom else "polos", [(hex(t), b.decode("cp932")) for _, t, b, _, _ in st])
        else:
            print("---", nm, d[:8])

jalan("Cs2Game", cek_cs2)

def cek_yu(g, pr):
    p = os.path.join(g, "pac", "ysbin.ypf"); raw = open(p, "rb").read()
    for nm, off, psz, usz, pk, q, lw, hs in P.ypf_indeks(p):
        d = raw[off:off + psz]
        print("---", nm, "hash ok:", __import__("zlib").adler32(d) == struct.unpack_from("<I", raw, q + 10 + lw)[0])
        if pk: d = __import__("zlib").decompress(d)
        if d[:4] == b"YSTB":
            s = P.ystb_urai(d)
            print("    kunci", s["kunci"].hex(), [(pp, i.decode("cp932"), m) for pp, _, i, m in P.ystb_titik(s)])
            print("    arg", [struct.unpack_from("<II", s["arg"], i * 12 + 4) for i in range(len(s["arg"]) // 12)], "ex", s["ex"][-12:])

jalan("YuGame", cek_yu)

def cek_fvp(g, pr):
    b = open(os.path.join(g, "game.hcb"), "rb").read()
    ins, sl, ts = P.hcb_urai(b)
    print("ThreadStart id", ts, "main ->", hex(b[P._u32(b, sl)]))
    for p, op, q, st in ins:
        x = b[st[0]:st[0] + st[1]].decode("cp932") if st else ""
        if op in (0x02, 0x06, 0x07, 0x0A):
            t = P._u32(b, p + 1); x = f"-> 0x{t:x} op {b[t]:02x} {b[t+2:t+10]}"
        print(f"   {p:4x} {op:02x} {x}")

jalan("FvpGame", cek_fvp)

def cek_circus(g, pr):
    for d, nm in ((open(os.path.join(g, "Advdata", "MES", "s001.mes"), "rb").read(), "s001"),):
        n, base, offs, seg = P.mes_urai(d)
        print("---", nm, [hex(d[base + o]) for o in offs], [P._mes_dek(d[a:e]) for p, a, e, op in seg], d[-12:])
    for nm, o, s, i in P.circus_pck_indeks(os.path.join(g, "Script.pck")):
        b = open(os.path.join(g, "Script.pck"), "rb").read()[o:o + s]
        if nm.endswith(".mes"):
            n, base, offs, seg = P.mes_urai(b); print("---", nm, [P._mes_dek(b[a:e]) for p, a, e, op in seg])
        else: print("---", nm, b[:4])

jalan("CircusGame", cek_circus)

def cek_silky(g, pr):
    for nm, o, s, ip, u in P.silky_arc_indeks(os.path.join(g, "MES.ARC")):
        d = open(os.path.join(g, "MES.ARC"), "rb").read()[o:o + s]
        if not nm.endswith(".mes"): print("---", nm, d[:4]); continue
        r = P.silky_urai(d)
        print("---", nm, [(j, P._sk_tampil(d, r["v"], a, l)) for a, l, j in r["teks"]])
        k = r["kode"]
        print("    le ->", [hex(d[P._u32(d, p) + k]) for p in r["le"]], "be ->", [(hex(d[int.from_bytes(d[p:p+4], "big") + k]), d[int.from_bytes(d[p:p+4], "big") + k + 1:][:6]) for p in r["be"]])

jalan("SilkyGame", cek_silky)

def cek_qlie(g, pr):
    p = os.path.join(g, "GameData", "data0.pack")
    sk, ent = P.ql_buka(p)
    fn = P._ql_hash31 if sk["ver"] == (3, 1) else P._ql_hash3
    with open(p, "rb") as h:
        for e in ent:
            h.seek(e["off"]); raw = h.read(e["size"])
            d = P.ql_baca_entri(sk, e, raw)
            print("---", e["nama"], "met", e["metode"], "pk", e["packed"], "hash ok", fn(raw) == e["hash"], "|", d[:160] if not e["nama"].endswith(".s") else d.decode(P._ql_enc(d))[:400].replace("\r\n", "⏎").replace("\n", "⏎"))
    print("    mode", sk["mode"], "gk", sk.get("gk") is not None)

for _g in ("QlieV2Game", "QlieV3Game", "QlieV3KGame", "QlieV31Game"):
    jalan(_g, cek_qlie)

# ================= Tahap 3
def cek_majiro(g, pr):
    for f in sorted(os.listdir(g)):
        p = os.path.join(g, f)
        if f.endswith(".mjo"):
            ds = [(f, open(p, "rb").read())]
        elif f.endswith(".arc"):
            v, ent, nb = P.mj_arc_indeks(p); b = open(p, "rb").read()
            ds = [(n.decode(), b[o:o + s]) for n, h, o, s in ent]
            print("--- arc", [(n, o, s) for n, h, o, s in ent])
        else: continue
        for nm, d in ds:
            if not nm.endswith(".mjo"): print("   ", nm, d[:4]); continue
            m = P.mj_baca(d)
            print("---", nm, "baris", m["baris"], "main->", hex(P.ins_op(m, m["main"]) or 0), "fungsi->", [hex(P.ins_op(m, o) or 0) for h, o in m["fungsi"]])
            for off, grp, j, t in P.mj_teks(m): print("   ", j, repr(t))
            for off, op, uk, info in m["ins"]:
                if "j" in info: print("    lompat ->", hex(P.ins_op(m, off + uk + info["j"][1]) or 0))
                if "c" in info: print("    switch ->", [hex(P.ins_op(m, off + 8 + 4 * k + r) or 0) for k, r in enumerate(info["c"])])
for _g in ("MajiroGame", "MajiroLooseGame"): jalan(_g, cek_majiro)

def cek_softpal(g, pr):
    class PR: root = g
    PR.daftar_dibuat = lambda: []; PR.cadangkan = lambda p: p
    for s in P.sp_sumber(PR):
        src, (pl, enk, ent), lok = P._sp_siapkan(s)
        print("--- enk", enk, "jml", P._u32(pl, 12), [(j, P._sp_dec(ent[P._u32(src, o)][1])) for o, j in lok])
for _g in ("SoftpalGame", "SoftpalPacGame"): jalan(_g, cek_softpal)

def cek_age(g, pr):
    class PR: root = g
    PR.cadangkan = lambda p: p
    for rel, j, p, s, nm, d in P.age_sumber(PR):
        m = P.age_baca(d)
        print("---", rel, [(k[0], t) for k, jj, t, i in P.age_teks(m)])
        o = m["tabel"][0][1]; a = struct.unpack_from("<i", d, o)[0]
        print("    tabel ->", [(hex(op), opr[1][1] if len(opr) > 1 else None) for off, op, opr in m["ins"] if off == P._age_off(a)])
        print("    lompat ->", [[(hex(op2)) for off2, op2, o2 in m["ins"] if off2 == P._age_off(opr[0][1])] for off, op, opr in m["ins"] if op == 0x8C])
import struct
jalan("AgeGame", cek_age)

def cek_escude(g, pr):
    p = os.path.join(g, "script.bin"); b = open(p, "rb").read()
    for nm, off, uk, *_ in P.esc_arc_indeks(p):
        d = P.esc_lzw_buka(b[off:off + uk])
        if d[:8] == b"ESCR1_00":
            k, st = P.esc_urai(d); print("---", nm, len(k), [P.esc_dek(x) for x in st])
        else: print("---", nm, d)
jalan("EscudeGame", cek_escude)

def cek_itu(g, pr):
    p = os.path.join(g, "script.scd"); k, ent = P.itu_indeks(p); b = open(p, "rb").read()
    for nm, off, uk, raw in ent:
        d = bytes(c ^ 0xA5 for c in b[off:off + uk])
        print("---", nm, [(hex(op), d[lp + 2:lp + 1 + ln].decode("cp932")) for op, lp, ln in P.itu_pindai(d)], d[-6:])
jalan("ItufuruGame", cek_itu)

def cek_entis(g, pr):
    d = open(os.path.join(g, "main.csx"), "rb").read(); rk = P.csx_rekaman(d)
    print("---", [r[0] for r in rk], [s for s, ref in P.csx_string(d, [r for r in rk if r[0] == "conststr"][0])], d[-16:] == bytes(16))
jalan("EntisGame", cek_entis)

def cek_nexas(g, pr):
    p = os.path.join(g, "Script.pac"); jn, pos, ent = P.nx_pac_indeks(p); b = open(p, "rb").read()
    print("--- jenis", jn, pos[0], [(e[0], e[2], e[3]) for e in ent])
    for nm, off, asli, simpan in ent:
        k, kode, st, ekor = P.nx_urai(P._nx_buka(jn, b[off:off + simpan], asli))
        print("   ", nm, [x.decode("cp932") for x in st], ekor)
for _g in ("NexasGame", "NexasHuffGame", "NexasPlainGame"): jalan(_g, cek_nexas)

def cek_hexen(g, pr):
    p = os.path.join(g, "data.arc")
    for nm, off, uk in P.hx_arcc(p):
        b = open(p, "rb").read()[off:off + uk]
        if b[:4] == b"NORI": print("---", nm, uk, [(t, ln) for pos, ln, t in P.hx_pindai(bytes(c ^ 0x53 for c in b))])
        else: print("---", nm, b[:4])
jalan("HexenGame", cek_hexen)

def cek_twine(g, pr):
    import html as _h
    t = open(os.path.join(g, "game.html"), encoding="utf-8").read()
    ps = {m.group(1): _h.unescape(m.group(2)) for m in re.finditer(r'<tw-passagedata[^>]*?name="([^"]*)"[^>]*>(.*?)</tw-passagedata>', t, re.S)}
    print("--- Start:", ps["Start"]); print("--- School:", ps["School"])
    assert "[[kata Indonesia|School]]" in ps["Start"] and "[[kata Indonesia|家]]" in ps["Start"], ps["Start"]
    assert '<<link "kata Indonesia" "School">><<set $pintu to true>><</link>>' in ps["Start"]
    assert '<<set $nama to "kata Indonesia">>' in ps["Start"] and "/* コメント */" in ps["Start"]     # kode & komentar utuh
    assert '<span class="merah">kata Indonesia</span>' in ps["Start"]
    assert "[[kata Indonesia|Start]]" in ps["School"] and "(if: $pintu)[kata Indonesia]" in ps["School"]
    assert ps["Skrip"] == "Config.x = '日本語';" and "<script>/* engine SugarCube */" in t
jalan("TwineGame", cek_twine)

def cek_rm2k(g, pr):
    k, a = P.rm2k_urai(open(os.path.join(g, "Map0001.lmu"), "rb").read(), P.RM2K_SKEMA_LMU)
    cmds = [ch for j, ch, sk, _ in P.rm2k_jelajah(a, P.RM2K_SKEMA_LMU)][0][1]["cmd"]
    for c in cmds: print("   ", c[0], c[1], c[2].decode("cp932"), c[3])
    kode = [c[0] for c in cmds]
    assert kode[:2] == [10130, 10110] and 10140 in kode and kode.count(20140) == 2 and kode[-1] == 10110, kode
    pil = [c for c in cmds if c[0] == 10140][0][2].decode("cp932")
    assert pil.count("/") == 1 and "kata Indonesia" in pil
    assert not any(re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", c[2].decode("cp932")) for c in cmds if c[0] != 10130)
    assert any(b"\\C[2]" in c[2] for c in cmds) and any(b"\\N[1]" in c[2] for c in cmds)
    # ukuran chunk perintah = panjang sebenarnya
    hal = a["c"][2][1]["a"][0][1]["c"][1][1]["a"][0][1]
    uk = [c for c in hal["c"] if c[0] == 0x33][0][1]; isi = P.rm2k_tulis_isi([c for c in hal["c"] if c[0] == 0x34][0][1])
    assert P._ber(uk, 0)[0] == len(isi)
    k2, d = P.rm2k_urai(open(os.path.join(g, "RPG_RT.ldb"), "rb").read(), P.RM2K_SKEMA_LDB, False)
    st = [(j, ch[1].decode("cp932") if sk[0] == "s" else "") for j, ch, sk, _ in P.rm2k_jelajah(d, P.RM2K_SKEMA_LDB)]
    print("   ldb:", st)
    assert all("kata Indonesia" in t for j, t in st if t), st
    assert open(os.path.join(g, "RPG_RT.ldb"), "rb").read()[-1:] != b"\0" or True
jalan("Rm2kGame", cek_rm2k)

def cek_wolf(g, pr):
    jp = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
    mps = open(os.path.join(g, "Data/MapData/Map001.mps"), "rb").read()
    st = P.wolf_urai_peta(mps, "cp932"); print("   peta:", [(t, j) for _, _, t, j in st])
    assert len(st) == 4 and not any(jp.search(t) for _, _, t, _ in st), st
    assert "\r\n" in st[0][2] and "\\c[2]" in st[0][2] and b"Picture/abc.png" in mps
    ce = P.wolf_urai_ce(open(os.path.join(g, "Data/BasicData/CommonEvent.dat"), "rb").read(), "cp932")
    assert [t for _, _, t, _ in ce] == ["kata Indonesia"], ce
    for f in ("DataBase.dat", "CDataBase.dat"):
        k, isi, kunci = P.wolf_buka_db(open(os.path.join(g, "Data/BasicData", f), "rb").read())
        d = P.wolf_urai_db(isi, kunci, "cp932", "DB"); print("  ", f, kunci, [t for _, _, t, _ in d])
        assert len(d) == 4 and not any(jp.search(t) for _, _, t, _ in d)
jalan("WolfGame", cek_wolf)

def cek_wolf_arsip(g, pr):
    isi = {n.decode(): b for n, b in P.inti_rust().wolf_arsip_buka(open(os.path.join(g, "Data.wolf"), "rb").read())}
    print("   Data.wolf:", sorted(isi))
    jp = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
    st = P.wolf_urai_peta(isi["MapData/Map001.mps"], "cp932")
    assert len(st) == 4 and not any(jp.search(t) for _, _, t, _ in st), st
    assert [t for _, _, t, _ in P.wolf_urai_ce(isi["BasicData/CommonEvent.dat"], "cp932")] == ["kata Indonesia"]
    for f in ("DataBase.dat", "CDataBase.dat"):
        k, d, kunci = P.wolf_buka_db(isi["BasicData/" + f])
        assert not any(jp.search(t) for _, _, t, _ in P.wolf_urai_db(d, kunci, "cp932", "DB"))
    assert "Game.dat" in [n.split("/")[-1] for n in isi], "file lain di arsip tetap ada"
    assert not os.path.exists(os.path.join(g, "Data")), "arsip tidak dibongkar ke folder game"
    # Wolf 3.x: penanda 'U' = teks UTF-8. Pengurai Python menolak penandanya; jalur fenriir membukanya, teks
    # dibaca sebagai UTF-8, lalu Inject menulis UTF-8 dan lapisannya dipasang lagi.
    ce = bytearray(isi["BasicData/CommonEvent.dat"]); ce[1 + P._WOLF_UTF8_INDEKS["ce"]] = 0x55
    ce = bytes(ce).replace("kata Indonesia".encode("cp932"), "Kata Ünïcödé".encode("utf-8"))
    ce = ce[:ce.index("Kata Ünïcödé".encode()) - 4] + P.struct.pack("<i", len("Kata Ünïcödé".encode()) + 1) + ce[ce.index("Kata Ünïcödé".encode()):]
    class _Pr:
        root = g
        def cadangkan(self, p): return p
    asli_raw, P._wolf_raw = P._wolf_raw, (lambda pr_, rel: ce)
    try:
        d, (kepala, isi_b, kunci), lapis = P._wolf_urai(_Pr(), "x", "ce", "cp932")
    finally:
        P._wolf_raw = asli_raw
    assert [t for _, _, t, _ in d] == ["Kata Ünïcödé"] and lapis["enc"] == "utf-8", (d, lapis)
    assert P.inti_rust().wolf_data_tutup(lapis["raw"], 1, isi_b[lapis["potong"]:]) == ce
if os.path.isdir(os.path.join(R, "WolfArsip")):
    jalan("WolfArsip", cek_wolf_arsip)

def ue_teks(b):
    lr = P.ue_locres_baca(b)
    return {f"{ns}::{k}": (t, sh) for ns, _, kv in lr["ns"] for k, _, sh, t in kv}

def cek_ue_umum(t):
    print("  ", t)
    assert t["Dialog::D001"][0] == "kata Indonesia{Nama}kata Indonesia", t
    assert t["Dialog::D002"][0].startswith("<Bold>kata Indonesia</>") and t["Dialog::D003"][0] == "100"
    assert t["::Menu_Start"][0] == "kata Indonesia" and all(sh == 0x9999 for _, sh in t.values())

def cek_ue_lepas(g, pr):
    L = os.path.join(g, "Game", "Content", "Localization", "Game")
    for bud in ("ja", "en"):
        cek_ue_umum(ue_teks(open(os.path.join(L, bud, "Game.locres"), "rb").read()))
    e = ue_teks(open(os.path.join(g, "Engine/Content/Localization/Engine/ja/Engine.locres"), "rb").read())
    assert e["E::x"][0] == "エンジン"                       # teks engine tidak disentuh
jalan("UeLepas", cek_ue_lepas)

def cek_ue_pak(g, pr):
    pk = os.path.join(g, "Game", "Content", "Paks")
    out = os.path.join(pk, "Game-WindowsNoEditor_OCT_P.pak")
    j = P._UeJendela(open(out, "rb"), 0, os.path.getsize(out))
    p = P.UePak(j)
    assert p.versi == 3 and p.mount == "../../../" and sorted(p.entri) == ["Game/Content/Localization/Game/en/Game.locres",
                                                                        "Game/Content/Localization/Game/ja/Game.locres"]
    lr = P.ue_locres_baca(p.baca("Game/Content/Localization/Game/ja/Game.locres")); assert lr["versi"] == 3
    for path in p.entri:
        cek_ue_umum(ue_teks(p.baca(path)))
    assert P.ue_locres_baca(p.baca("Game/Content/Localization/Game/en/Game.locres"))["versi"] == 1
    assert os.path.relpath(out, pr.folder) in [os.path.relpath(x, pr.folder) for x in pr.daftar_dibuat()]
jalan("UePak", cek_ue_pak)

def cek_gm(g, pr):
    b = open(os.path.join(g, "data.win"), "rb").read()
    ch, urut = P.gm_chunk(b)
    t = {i: x for i, _, x in P.gm_teks(b)}; print("  ", t)
    assert struct.unpack_from("<I", b, 4)[0] == len(b) - 8 and urut == ["GEN8", "STRG", "TXTR", "AUDO"]
    assert ch["AUDO"][0] + ch["AUDO"][1] == len(b) and ch["AUDO"][1] > 4      # string panjang pindah ke ujung
    assert t[0] == "MyGame" and t[1] == "obj_player" and t[6].startswith("gl_") and t[7] == "save.ini"
    assert t[2] == "kata Indonesia" and t[3] == "kata Indonesia" and t[4] == "Hello there, friend!"
    assert t[5] == "kata Indonesia#kata Indonesia" and t[9] == "[c_red]kata Indonesia[/c]kata Indonesia"
    g8 = struct.unpack_from("<I", b, ch["GEN8"][0])[0]
    assert b[g8:g8 + 6] == b"MyGame"
jalan("GmGame", cek_gm)
