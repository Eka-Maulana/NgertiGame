"""Uji tahan rusak 18 engine VN: berkas skrip game buatan dibalik byte-nya, dipotong, atau disisipi, lalu Ambil teks dan Inject dijalankan.
Yang dicari: galat yang menghentikan seluruh game, pengulangan tanpa akhir, dan memori yang meledak.
Pemakaian: python3 tests/sim_lain/fuzz_vnb.py <dir kerja> [engine|semua] [kali]"""
import collections
import io
import multiprocessing as mp
import os
import random
import resource
import shutil
import signal
import sys
import traceback
from contextlib import redirect_stdout

S = os.path.dirname(os.path.abspath(__file__))
D = os.path.abspath(sys.argv[1])
MAU = sys.argv[2].upper() if len(sys.argv) > 2 else "SEMUA"
KALI = int(sys.argv[3]) if len(sys.argv) > 3 else 40
sys.argv = [sys.argv[0], D, "--asisten"] + (["--repo", os.environ["UJI_REPO"]] if os.environ.get("UJI_REPO") else [])
sys.path[:0] = [S, os.path.dirname(S), os.path.dirname(os.path.dirname(S))]
import builtins  # noqa: E402

builtins.kasus = lambda *a: (lambda f: f)
import kasus_vnb as KV  # noqa: E402
import sim_ekstraksi as SE  # noqa: E402


class Lama(BaseException):
    pass


def henti(*_):
    raise Lama()


def rusakkan(b, r, k):
    cara = os.environ.get("CARA") or r.choice(["balik", "balik", "potong", "sisip", "nol", "maks"])
    for _ in range(r.choice([1, 3, 20])):
        i = r.randrange(len(b)) if k % 3 else r.randrange(min(len(b), 600))
        if cara == "balik":
            b[i] ^= 1 << r.randrange(8)
        elif cara == "potong":
            del b[max(20, i):]
        elif cara == "sisip":
            b[i:i] = r.randbytes(3)
        else:
            b[i:i + 4] = (b"\0" if cara == "nol" else b"\xff") * 4


def satu(ek):
    e, k = ek
    r, kerja = random.Random(f"{e}{k}"), os.path.join(D, f"{e}{k}")
    g = os.path.join(kerja, "Game")
    shutil.rmtree(kerja, ignore_errors=True)
    os.makedirs(g)
    KV.buat(e, a=k % 9, seed=k)(g)
    calon = [os.path.join(q, f) for q, _d, fs in os.walk(g) for f in fs if not f.lower().endswith(".exe")]
    p = max(calon, key=os.path.getsize) if k % 4 else r.choice(calon)
    b = bytearray(open(p, "rb").read())
    rusakkan(b, r, k)
    open(p, "wb").write(b)
    signal.signal(signal.SIGALRM, henti)
    resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
    tahap, hasil, n = "ambil", "", 0
    try:
        signal.alarm(40)
        with redirect_stdout(io.StringIO()):
            P = SE.siapkan_app(kerja)
            try:
                pr = P.siapkan_game(g)
            except RuntimeError:                              # engine tidak terbaca lagi: aplikasi menjelaskan, tidak macet
                return e, -1, ""
            P.aksi_ekstrak(pr)
            data = P.muat_entries(pr) or {"entries": []}
            es = data["entries"]
            n = len(es)
            if es:
                SE.isi_terjemahan(es, P.pola_engine(pr))
                P.simpan_teks(pr, data)
                tahap = "inject"
                P.aksi_inject(pr, None)
    except (Exception, SystemExit, Lama) as ex:
        tb = traceback.extract_tb(ex.__traceback__)
        q = ([x for x in tb if x.filename.startswith("vn_")] or tb)[-1]
        hasil = f"{e} {tahap}: {type(ex).__name__} {str(ex)[:60]} @ {os.path.basename(q.filename)}:{q.lineno} {q.name}"
    finally:
        signal.alarm(0)
        shutil.rmtree(kerja, ignore_errors=True)
    return e, n, hasil


if __name__ == "__main__":
    SE.jalur_app()
    os.makedirs(D, exist_ok=True)
    with mp.get_context("fork").Pool(4, maxtasksperchild=1) as pool:
        out = pool.map(satu, [(e, k) for e in KV.SPEK if MAU in ("SEMUA", e) for k in range(KALI)], chunksize=1)
    gagal = collections.Counter(h for _e, _n, h in out if h)
    print(f"{len(out)} game rusak dicoba, {sum(gagal.values())} menghentikan Ambil teks atau Inject, {sum(1 for _e, n, _h in out if n > 0)} tetap menghasilkan teks")
    print("  tidak dikenali lagi:", dict(collections.Counter(e for e, n, _h in out if n < 0)))
    print("  terbuka tanpa teks:", dict(collections.Counter(e for e, n, h in out if n == 0 and not h)))
    for k, v in gagal.most_common():
        print(f"  {v}x {k}")
