# patch.xp3 untuk arsip KiriKiri yang tiap skripnya disamarkan XOR dengan kunci berbeda (turunan adlr file asli,
# seperti game Kagachi-sama): patch harus disamarkan dengan kunci & adlr file aslinya, bukan ditulis polos.
import os, sys, io, struct, zlib, contextlib
R = os.path.abspath(sys.argv[1]); os.environ["PENERJEMAH_ROOT"] = R; os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import penerjemah as P
P.muat_pengaturan()
P.SET.update(analisis_awal="mati", cek_kualitas="mati", pengecek_awal=False, bahasa_sumber="otomatis", saring_bahasa=False)


def kunci_dari(adl):
    return (adl ^ (adl >> 8) ^ (adl >> 16) ^ (adl >> 24)) & 0xFF or 0x5A


def xp3_samar(path, files):
    """Arsip seperti milik game: flag protected, adlr = checksum isi polos, isi di-XOR kunci turunan adlr."""
    with open(path, "wb") as o:
        o.write(P.XP3_MAGIC + b"\0" * 8)
        idx = b""
        for nama, polos in files.items():
            adl = zlib.adler32(polos) & 0xFFFFFFFF
            data = bytes(b ^ kunci_dari(adl) for b in polos)
            off = o.tell(); o.write(data)
            nb = nama.encode("utf-16-le")
            info = struct.pack("<IQQH", 0x80000000, len(data), len(data), len(nb) // 2) + nb
            segm = struct.pack("<IQQQ", 0, off, len(data), len(data))
            body = (b"info" + struct.pack("<Q", len(info)) + info + b"segm" + struct.pack("<Q", len(segm)) + segm +
                    b"adlr" + struct.pack("<Q", 4) + struct.pack("<I", adl))
            idx += b"File" + struct.pack("<Q", len(body)) + body
        zi = zlib.compress(idx); ioff = o.tell()
        o.write(b"\x01" + struct.pack("<QQ", len(zi), len(idx)) + zi)
        o.seek(11); o.write(struct.pack("<Q", ioff))


g = os.path.join(R, "KagXor"); os.makedirs(g)
open(os.path.join(g, "Kagachi.exe"), "wb").write(b"MZ")
skrip = {"scenario/a.ks": "*start\r\n[cm]\r\nおはようございます。[p]\r\n今日はいい天気ですね。[p]\r\n",
         "scenario/b.ks": "*start\r\n[cm]\r\nどこへ行くの？[p]\r\n家に帰ります。[p]\r\n"}
xp3_samar(os.path.join(g, "data.xp3"), {n: t.encode("cp932") for n, t in skrip.items()})
pr = P.siapkan_game(g)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr)
kunci = P.baca_json(os.path.join(pr.kerja, "xp3_kunci.json"))
assert len(set(kunci.values())) == 2, kunci
data = P.muat_entries(pr)
for e in data["entries"]:
    e["translation"] = "Terjemahan " + str(len(e["original"])) + "[p]" if e["original"].endswith("[p]") else e["original"]
P.simpan_teks(pr, data)
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_inject(pr)
patch = os.path.join(g, "patch.xp3")
assert os.path.exists(patch)
adl = {}
with open(patch, "rb") as f:
    isi = P.xp3_indeks(f, adl)
    for n, (segs, _p) in isi.items():
        raw = P.xp3_baca(f, segs)
        polos = bytes(b ^ kunci_dari(adl[n]) for b in raw).decode("cp932")     # cara game membuka arsip
        assert "Terjemahan" in polos and "おはよう" not in polos and "どこへ" not in polos, (n, polos)
print("  ok: patch.xp3 disamarkan dengan kunci & adlr tiap file asli (dibuka game dengan aturan yang sama)")
assert not os.path.exists(os.path.join(g, "xp3filter.tjs"))       # aturan tak dikenal: tidak menebak filter

# aturan umum xor_hash (kunci = adlr & 0xFF, mis. Kagachi-sama): xp3filter.tjs dibuat otomatis, patch ikut aturannya
kunci_dari = lambda adl: adl & 0xFF
g2 = os.path.join(R, "KagHash"); os.makedirs(g2)
open(os.path.join(g2, "Kagachi.exe"), "wb").write(b"MZ")
skrip["scenario/c.ks"] = "*start\r\n[cm]\r\nありがとう。[p]\r\nまた明日ね。[p]\r\n"
xp3_samar(os.path.join(g2, "data.xp3"), {n: t.encode("cp932") for n, t in skrip.items()})
pr2 = P.siapkan_game(g2)
with contextlib.redirect_stdout(io.StringIO()):
    assert P.aksi_ekstrak(pr2)
flt = os.path.join(g2, "xp3filter.tjs")
assert open(flt).read() == "Storages.setXP3ArchiveExtractionFilter(function(h,o,b,l){b.xor(0,l,h);});", open(flt).read()
assert P.baca_json(os.path.join(pr2.kerja, "xp3_aturan.json"))["aturan"] == "xor_hash"
d2 = P.muat_entries(pr2)
for e in d2["entries"]:
    e["translation"] = "Terjemahan " + str(len(e["original"])) + "[p]" if e["original"].endswith("[p]") else e["original"]
P.simpan_teks(pr2, d2)
with contextlib.redirect_stdout(io.StringIO()):
    P.aksi_inject(pr2)
assert open(flt).read().startswith("Storages.")                   # tetap ada setelah Inject
patch2 = os.path.join(g2, "patch.xp3")
with open(patch2, "rb") as f:
    adl2 = {}
    idx2 = P.xp3_indeks(f, adler=adl2)
    for n, (segs, _p) in idx2.items():
        polos = bytes(b ^ (adl2[n] & 0xFF) for b in P.xp3_baca(f, segs)).decode("cp932")   # = isi xp3filter.tjs
        assert "Terjemahan" in polos, (n, polos)
        assert zlib.adler32(polos.encode("cp932")) & 0xFFFFFFFF == adl2[n]
    nama2 = set(idx2)
assert {"a.ks", "b.ks", "c.ks"} <= nama2 and "scenario/a.ks" in nama2, nama2      # dicari game di akar 'patch.xp3>'
assert P.kiri_kenali_samaran({"a": 1, "b": 2, "c": 3}, {"a": 8, "b": 16, "c": 24})[0] == "xor_hash_rshift_3"
assert P.kiri_kenali_samaran({"a": 7, "b": 7}, {})[0] == "xor_07"
assert P.kiri_kenali_samaran({"a": 1, "b": 9}, {"a": 1, "b": 9}) is None
print("  ok: aturan samaran umum dikenali -> xp3filter.tjs dibuat otomatis, patch.xp3 cocok dengan filternya")
print("LULUS tes_kiri_xor_per_file")
