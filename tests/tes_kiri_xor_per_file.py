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
print("LULUS tes_kiri_xor_per_file")
