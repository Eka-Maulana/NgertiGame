"""Uji penjaga kuota: AI tiruan di tingkat HTTP (sim_kuota) tidak boleh dikirimi permintaan berulang yang sia-sia, dan gambar yang ditolak
tidak dikirim 12x. Tanpa internet. Pakai: python tests/tes_hemat_kuota.py <folder_kerja> [folder kode lain]"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import threading
import time as _t

SINI = os.path.dirname(os.path.abspath(__file__))
R = os.path.abspath(sys.argv[1])
REPO = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.dirname(SINI)
shutil.rmtree(R, ignore_errors=True)
os.makedirs(R)


def ok(t):
    print("  ok:", t)


# 1) Terjemahkan: (permintaan paling banyak, kalimat yang boleh belum jadi). Angka sebelum diperbaiki ada di komentar.
BATAS = {"normal": (22, 0),
         "sensitif": (330, 8),             # semua AI menolak 8 kalimat (dulu 1.611)
         "sensitif_satu": (70, 0),         # satu model mau menerjemahkannya (dulu 1.536, dan 6 kalimat tidak jadi)
         "kode_rusak": (22, 0),            # beberapa kalimat kehilangan kode game (dulu 27)
         "salin": (24, 0),                 # beberapa kalimat disalin apa adanya (dulu 28)
         "putus": (45, 0),                 # internet hilang semenit (dulu 183)
         "gemini_mati": (55, 0)}           # server Gemini sibuk terus (dulu 84)
r = subprocess.run([sys.executable, os.path.join(SINI, "sim_kuota.py"), os.path.join(R, "sim"), ",".join(BATAS), "--repo", REPO,
                    "--baris", "200", "--cepat", "120"], capture_output=True, text=True, timeout=600)
salah = []
for nama, (maks, sisa) in BATAS.items():
    m = re.search(rf"^{nama} +teks (\d+)/(\d+) \| permintaan (\d+)", r.stdout, re.M)
    if not m:
        salah.append(f"{nama}: tidak ada hasil")
        continue
    jadi, semua, n = map(int, m.groups())
    print(f"  {nama}: {n} permintaan (batas {maks}), {jadi}/{semua} kalimat jadi")
    if n > maks or semua - jadi > sisa or not semua:
        salah.append(f"{nama}: {n} permintaan, {jadi}/{semua}")
assert not salah, "; ".join(salah) + "\n" + (r.stdout + r.stderr)[-3000:]
ok("Terjemahkan: penolakan, kode hilang, server sibuk, dan internet putus tidak memboroskan permintaan")

# 2) Pindai gambar
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
sys.path.insert(0, REPO)
import penerjemah as P
P.muat_pengaturan()
os.environ.pop("PENERJEMAH_TES", None)
CEPAT, T0 = 200.0, _t.time()


class Jam:
    def __getattr__(self, n):
        return getattr(_t, n)

    def time(self):
        return T0 + (_t.time() - T0) * CEPAT

    monotonic = perf_counter = time

    def sleep(self, d):
        _t.sleep(max(0, d) / CEPAT)


JAM = Jam()


class Tanda(threading.Event().__class__):
    def wait(self, timeout=None):
        return super().wait(None if timeout is None else timeout / CEPAT)


class Balasan:
    def __init__(self, kode, isi):
        self.status_code, self._j, self.headers, self.text = kode, isi, {}, str(isi)

    def json(self):
        return self._j


BAIK = Balasan(200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "[]"}]}}]})
TOLAK = Balasan(200, {"candidates": [{"finishReason": "PROHIBITED_CONTENT"}]})


class Http:
    def __init__(self, jawab):
        self.jawab, self.n, self.t0 = jawab, 0, JAM.time()

    def get(self, u, **k):
        return Balasan(200, {"models": [{"name": "models/" + m, "supportedGenerationMethods": ["generateContent"]} for m in P.SET["model_gemini"]]})

    def post(self, u, **k):
        self.n += 1
        JAM.sleep(2)
        b = self.jawab(JAM.time() - self.t0)
        if b is None:
            raise ConnectionError("Network is unreachable")
        return b


P.SET.update(gemini_keys=[f"AIzaTiruan{i}" for i in range(5)], groq_keys=[], openrouter_keys=[], penyedia_lain=[])
P.time, P.BERHENTI = JAM, Tanda()


def pindai(jawab, n=4):
    P.KOLAM, P._http = None, Http(jawab)
    with contextlib.redirect_stdout(io.StringIO()):
        st = [P.panggil_gemini_gambar(b"gambar%d" % i, "image/jpeg", "p", kuat=True)[1] for i in range(n)]
    return st, P._http.n


assert pindai(lambda t: BAIK) == (["OK"] * 4, 4)
st, n = pindai(lambda t: TOLAK)
assert st == ["DITOLAK"] * 4 and n <= 12, (st, n)               # dulu 48
st, n = pindai(lambda t: None if t < 60 else BAIK)
assert st == ["OK"] * 4 and n <= 12, (st, n)                    # dulu gambar yang belum pernah dibaca dicap gagal
st, n = pindai(lambda t: Balasan(429, {"error": "per minute, retry in 40s"}) if t < 100 else BAIK)
assert st == ["OK"] * 4, (st, n)
ok("Pindai gambar: yang ditolak paling banyak 3 permintaan, internet putus dan batas per menit ditunggu")

assert not P._gbr_perlu_ulang({"status": "gagal", "ditolak": 2}) and P._gbr_perlu_ulang({"status": "gagal", "ditolak": 1})
assert P._gbr_perlu_ulang({"status": "gagal"})
ok("gambar yang ditolak dua kali tidak dikirim lagi tiap Pindai, kecuali Pindai ulang")
print("LULUS")
