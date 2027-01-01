"""Simulasi bongkar -> Ambil teks -> Inject untuk engine yang sulit, dengan game buatan dari alat/format aslinya (lihat sim_unity/, sim_unreal/,
sim_godot/). Yang diukur per game: teks tampil yang terambil, yang terlewat, string teknis yang salah terambil, terjemahan yang benar-benar
masuk (diperiksa pembaca lain, bukan pembaca NgertiGame), isi lain yang ikut berubah, file terkunci yang dikenali dan tidak disentuh, waktu, memori.
Pakai: python tests/sim_ekstraksi.py <folder_kerja> <engine|semua> [latih|sisihan|akhir|semua] [--repo folder] [--json hasil.json] [--hanya regex]
       [--asisten] [--rinci] [--pekerja 4]
Game yang alat pembuatnya tidak terpasang dilewati. Kelompok 'akhir' hanya dijalankan di ujung."""
import contextlib
import io
import json
import multiprocessing as mp
import os
import re
import shutil
import sys
import time
import traceback

ARG = [a for a in sys.argv[1:] if not a.startswith("--")]


def opsi(nama, bawaan=None):
    return sys.argv[sys.argv.index(nama) + 1] if nama in sys.argv else bawaan


for _n in ("--repo", "--json", "--hanya", "--pekerja", "--bahasa", "--tahap", "--profil", "--memori", "--pemanggil", "--urut", "--baris", "--batas"):
    if opsi(_n) in ARG:
        ARG.remove(opsi(_n))
SINI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(opsi("--repo", os.path.dirname(SINI)))
R = os.path.abspath(ARG[0])
KASUS = []


def kasus(engine, grup, id_, **op):
    def f(fn):
        KASUS.append(dict(engine=engine, grup=grup, id=id_, buat=fn, **op))
        return fn
    return f


def rapat(t):
    return re.sub(r"\s+", "", t or "")


def jalur_app():
    app = os.path.join(REPO, "android", "app", "src", "main", "python")
    for p in (app, REPO):
        sys.path.insert(0, p)
    sys.path.append(os.path.join(app, "_cadangan"))
    try:
        import fsspec  # noqa: F401
    except ImportError:
        sys.path.append(os.environ.get("SIM_TIRUAN", "/home/claude/alat/tiruan"))


def siapkan_app(kerja):
    os.environ["PENERJEMAH_ROOT"] = kerja
    os.environ["PENERJEMAH_TES"] = "1"
    sys.stdin = open(os.devnull)
    import penerjemah as P
    P.muat_pengaturan()
    P.SET["ai_pilah"] = False                             # tanpa kunci AI: yang diukur aturan aplikasinya sendiri
    P.SET["qa_sebelum_inject"] = False
    P.SET["asisten_mode"] = "otomatis" if "--asisten" in sys.argv else "mati"
    if opsi("--bahasa"):
        P.SET["bahasa_sumber"] = opsi("--bahasa")
    return P


def isi_terjemahan(entries, pola):
    """Terjemahan contoh: kode/tag dipertahankan, kalimat jadi lebih panjang, huruf non-ASCII ikut. -> {asli: {terjemahan}}"""
    peta = {}
    pola = re.compile(r"\\n[cr]?<[^<>]*>|" + pola.pattern, pola.flags) if r"\n<" in "".join(e["original"] for e in entries[:2000]) else pola
    for i, e in enumerate(entries):
        if e.get("dilewati") and not e.get("translation"):
            continue
        a, out, isi = 0, [], False
        for m in list(pola.finditer(e["original"])) + [None]:
            t = e["original"][a:m.start() if m else None]
            if not isi and t.strip() and re.search(r"[^\W\d_]", t):
                br = t.split("\n")
                k = next(x for x, y in enumerate(br) if y.strip() and re.search(r"[^\W\d_]", y))
                kiri = re.match(r"^\s*[「『（(\"“]?", br[k]).group(0)
                kanan = re.search(r"[」』）)\"”]?\s*$", br[k]).group(0)
                br[k] = kiri + f"Terj{i}x kalimat contoh é yang lebih panjang daripada aslinya" + ("." if len(t) > 14 else "") + kanan
                br[k + 1:] = [re.match(r"\s*[「『（(\"“]?", y).group(0) + f"baris lanjutan {i} bagian {j}" + re.search(r"[」』）)\"”]?\s*$", y).group(0) if re.search(r"[\u3040-\u30ff\u3400-\u9fff]", y) else y for j, y in enumerate(br[k + 1:])]
                t, isi = "\n".join(br), True
            elif isi and re.search(r"[\u3040-\u30ff\u3400-\u9fff]{2,}", t):
                x = re.fullmatch(r"(?s)([^\w]*)(.*?)([^\w]*)", t)
                t = x.group(1) + "\n".join(f"lanjutan {i} potongan {len(out)}{j or ''}" for j, _ in enumerate(x.group(2).split("\n"))) + x.group(3)
            out.append(t)
            if m:
                out.append(m.group(0))
                a = m.end()
        if isi:
            e["translation"], e["sumber"] = "".join(out), "manual"
            peta.setdefault(e["original"], set()).add(e["translation"])
    return peta


def potret(g):
    import hashlib
    out = {}
    for r, ds, fs in os.walk(g):
        for f in fs:
            p = os.path.join(r, f)
            out[os.path.relpath(p, g).replace(os.sep, "/")] = hashlib.md5(open(p, "rb").read()).hexdigest()
    return out


def jalankan(i):
    import resource
    ks = KASUS[i]
    kerja = os.path.join(R, f"{ks['engine']}_{ks['grup']}_{re.sub(r'[^A-Za-z0-9]+', '', ks['id'])}")
    shutil.rmtree(kerja, ignore_errors=True)
    os.makedirs(kerja)
    h = {k: ks[k] for k in ("engine", "grup", "id")}
    log = io.StringIO()
    try:
        g = os.path.join(kerja, "Game")
        b = ks["buat"](g)
        if b is None:
            return None
        asli = potret(g)
        h.update(benar=len(set(map(str, b.get("benar", ())))), n_teknis=len(set(map(str, b.get("salah", ())))), n_kunci=len(b.get("terkunci", ())))
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(io.StringIO()):
            P = siapkan_app(kerja)
            m0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            t0 = time.time()
            try:
                pr = P.siapkan_game(g)
            except RuntimeError as ex:
                if not b.get("terkunci") or b.get("benar") or "terkunci" not in str(ex):
                    raise
                kunci = b["terkunci"]                      # engine pun tidak terbaca: pesannya harus menyebut file yang terkunci
                h.update(kena=0, luput=[], salah=[], asing=[], n=0, kunci_kenal=sum(os.path.basename(f) in str(ex) for f in kunci), kunci_palsu=False, pesan_ok=None,
                         tl=0, masuk=0, rusak=0, rusak_daf=[], belum=[], kunci_utuh=True, hilang=[], t_ambil=0, t_inject=0, mb=0, mb_total=0)
                return h
            h["baca"] = pr.engine
            try:
                P.aksi_ekstrak(pr)
            except (Exception, SystemExit) as ex:
                h["galat"] = repr(ex)[:200] + traceback.format_exc()[-300:]
            h["t_ambil"] = round(time.time() - t0, 2)
            h["mb"] = round((resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - m0) / 1024)
            data = P.muat_entries(pr) or {"entries": []}
        es = [e for e in data["entries"] if not e.get("dilewati")]
        ambil = {rapat(e["original"]) for e in es}
        semua = rapat("\n".join(e["original"] for e in es))
        benar, salah, netral = (list(dict.fromkeys(str(x) for x in b.get(k, ()))) for k in ("benar", "salah", "netral"))
        kena = [t for t in benar if rapat(t) in semua]
        h.update(benar=len(benar), kena=len(kena), luput=[t for t in benar if t not in kena][:60])
        h["salah"] = [t for t in salah if rapat(t) in ambil][:60]
        h["n_teknis"] = len(salah)
        kenal = rapat("\n".join(benar + netral + salah))
        rb = [rapat(x) for x in benar]
        h["asing"] = [e["original"][:80] for e in es if rapat(e["original"]) not in kenal and not any(t in rapat(e["original"]) for t in rb)][:60]
        h["n"] = len(es)
        ket = log.getvalue()
        kunci = b.get("terkunci", ())
        h["n_kunci"] = len(kunci)
        h["kunci_kenal"] = sum(1 for f in kunci if re.search(re.escape(os.path.basename(f)) + r"[^\n]*(terkunci|enkripsi)|(terkunci|enkripsi)[^\n]*" + re.escape(os.path.basename(f)), ket, re.I))
        h["kunci_palsu"] = bool(not kunci and re.search(r"(?<!tidak )(?<!bukan )(terenkripsi|terkunci|dienkripsi)", ket, re.I))
        pesan = b.get("pesan")
        h["pesan_ok"] = all(re.search(x, ket, re.I) for x in pesan) if pesan else None
        # ---- Inject, lalu diperiksa pembaca lain
        h["tl"] = h["masuk"] = h["rusak"] = 0
        if es:
            peta = isi_terjemahan(es, P.pola_engine(pr))
            with contextlib.redirect_stdout(log), contextlib.redirect_stderr(io.StringIO()):
                P.simpan_teks(pr, data)
                t0 = time.time()
                try:
                    P.aksi_inject(pr, None)
                except (Exception, SystemExit) as ex:
                    h["galat_inject"] = repr(ex)[:200] + traceback.format_exc()[-300:]
                h["t_inject"] = round(time.time() - t0, 2)
            h["mb_total"] = round((resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - m0) / 1024)
            tl_benar = {k: v for k, v in peta.items() if any(rapat(t) in rapat(k) or rapat(k) in rapat(t) for t in benar)}
            baru = potret(g)
            r = b["periksa"](g, peta, set(tl_benar))      # -> dict(tl, masuk, rusak=[...])
            h["tl"], h["masuk"], h["rusak_daf"] = r["tl"], r["masuk"], r["rusak"][:20]
            h["rusak"], h["belum"] = len(r["rusak"]), r.get("belum")
            h["kunci_utuh"] = all(asli.get(f) == baru.get(f) for f in kunci)
            h["hilang"] = [f for f in asli if f not in baru][:5]
        if "--log" in sys.argv:
            h["log"] = log.getvalue() if "--log-utuh" in sys.argv else log.getvalue()[-9000:]
    except Exception as ex:
        h["galat_sim"] = repr(ex)[:300] + traceback.format_exc()[-500:]
    if "--simpan" not in sys.argv:
        shutil.rmtree(kerja, ignore_errors=True)
    return h


def ringkas(hs):
    j = lambda k: sum((len(h.get(k) or []) if isinstance(h.get(k), list) else h.get(k) or 0) for h in hs)
    b, k = j("benar"), j("kena")
    return (f"game {len(hs):>3} | terambil {k}/{b} ({100 * k / max(1, b):.1f}%) terlewat {b - k} | salah ambil teknis {j('salah')}/{j('n_teknis')} "
            f"asing {j('asing')} | Inject masuk {j('masuk')}/{j('tl')} ({100 * j('masuk') / max(1, j('tl')):.1f}%) rusak {j('rusak')} | "
            f"terkunci dikenali {j('kunci_kenal')}/{j('n_kunci')} salah kira terkunci {j('kunci_palsu')} | gagal jalan {sum(1 for h in hs if h.get('galat') or h.get('galat_inject') or h.get('galat_sim'))} | "
            f"waktu ambil {j('t_ambil'):.0f}s Inject {j('t_inject'):.0f}s | memori puncak {max([h.get('mb_total') or h.get('mb') or 0 for h in hs] or [0])} MB")


if __name__ == "__main__":
    eng = ARG[1] if len(ARG) > 1 else "semua"
    grup = ARG[2] if len(ARG) > 2 else "latih"
    jalur_app()
    sys.path.insert(0, SINI)
    for nm in ("sim_unity", "sim_unreal", "sim_godot"):
        f = os.path.join(SINI, nm, "kasus.py")
        if os.path.exists(f) and (eng == "semua" or eng.lower() == nm[4:]):
            sys.path.insert(0, os.path.join(SINI, nm))
            exec(compile(open(f, encoding="utf-8").read(), f, "exec"))
            sys.path.pop(0)
    lain = os.path.join(SINI, "sim_lain")                 # kasus_<nama>.py: engine lain (rpgm, renpy, kag, gm, twine, vn, ...)
    if os.path.isdir(lain):
        sys.path.insert(0, lain)
        for nm in sorted(os.listdir(lain)):
            if re.fullmatch(r"kasus_\w+\.py", nm) and eng.lower() in ("semua", "lain", nm[6:-3]):
                exec(compile(open(os.path.join(lain, nm), encoding="utf-8").read(), nm, "exec"), dict(globals()))
    pilih = [i for i, k in enumerate(KASUS) if (grup == "semua" or k["grup"] == grup) and (not opsi("--hanya") or re.search(opsi("--hanya"), k["id"]))]
    os.makedirs(R, exist_ok=True)
    with mp.get_context("fork").Pool(int(opsi("--pekerja", 4)), maxtasksperchild=1) as pool:
        hasil = [h for h in pool.imap(jalankan, pilih, chunksize=1) if h]
    for h in hasil:
        ok = h.get("kena") == h.get("benar") and not h.get("salah") and h.get("masuk") == h.get("tl") and not h.get("rusak") and not h.get("galat") \
            and h.get("kunci_kenal", 0) == h.get("n_kunci", 0) and not h.get("kunci_palsu") and not h.get("galat_inject") and not h.get("galat_sim")
        print(f"{'OK' if ok else 'XX'} {h['engine']:<7}{h['grup']:<8}{h['id']:<34} {h.get('kena')}/{h.get('benar')} salah={len(h.get('salah') or [])} asing={len(h.get('asing') or [])} "
              f"masuk={h.get('masuk')}/{h.get('tl')} rusak={h.get('rusak')} kunci={h.get('kunci_kenal')}/{h.get('n_kunci')}{'P' if h.get('kunci_palsu') else ''} {h.get('t_ambil')}s/{h.get('t_inject')}s {h.get('mb_total', h.get('mb'))}MB")
        if "--rinci" in sys.argv:
            for k in ("galat_sim", "galat", "galat_inject", "luput", "salah", "asing", "rusak_daf", "belum", "hilang", "log"):
                if h.get(k):
                    print(f"      {k}: {h[k] if isinstance(h[k], str) else json.dumps(h[k][:12], ensure_ascii=False)}")
    for g in ("latih", "sisihan", "akhir"):
        hs = [h for h in hasil if h["grup"] == g]
        if hs:
            print(f"== {eng} {g}: {ringkas(hs)}")
    if opsi("--json"):
        json.dump(hasil, open(opsi("--json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
