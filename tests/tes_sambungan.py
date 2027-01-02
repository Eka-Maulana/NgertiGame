"""Uji sambungan ke server AI yang putus: pindah ke penyedia lain, pesan yang benar (internet mati atau server AI), pesan diganti
sesudah pulih, dan tahap letak kode tidak menahan terjemahan yang sudah jadi. Tanpa internet; jam dipercepat 200x.
Pakai: python tests/tes_sambungan.py <folder_kerja>"""
import contextlib
import io
import os
import shutil
import sys
import threading
import time as _t
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ.pop("PENERJEMAH_TES", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import penerjemah as P
P.muat_pengaturan()
CEPAT, T0 = 200.0, _t.time()


def ok(m):
    print("  ok: " + m)


class Jam:
    """Modul time yang berjalan lebih cepat."""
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


GEM = Balasan(200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "1|Halo"}]}}]})
GRQ = Balasan(200, {"choices": [{"finish_reason": "stop", "message": {"content": "1|Halo"}}]})


class Http:
    """jawab(penyedia, detik) -> Balasan, atau pengecualian yang dilempar."""
    def __init__(self, jawab, lama=1):
        self.jawab, self.lama, self.t0, self.kirim = jawab, lama, JAM.time(), []

    def get(self, u, **k):
        if "generativelanguage" in u:
            return Balasan(200, {"models": [{"name": "models/" + m, "supportedGenerationMethods": ["generateContent"]} for m in P.SET["model_gemini"]]})
        return Balasan(200, {"data": [{"id": m} for m in P.SET["model_groq"]]})

    def post(self, u, **k):
        prov = "gemini" if "generativelanguage" in u else "groq"
        self.kirim.append((prov, JAM.time() - self.t0))
        JAM.sleep(self.lama)
        b = self.jawab(prov, JAM.time() - self.t0)
        if isinstance(b, Exception):
            raise b
        return b


class RemoteDisconnected(ConnectionError):
    pass


TUTUP = RemoteDisconnected("('Connection aborted.', Remote end closed connection without response)")
MATI = ConnectionError("Failed to resolve host: getaddrinfo failed")
P.time, P.BERHENTI = JAM, Tanda()
P.SET.update(openrouter_keys=[], penyedia_lain=[], penyedia_utama="gemini")


def jalan(jawab, n=1, groq=True, hidup=True, lama=1, **kw):
    """-> (hasil, permintaan, log, detik)"""
    P.SET.update(gemini_keys=["AIzaTiruan1", "AIzaTiruan2"], groq_keys=["gsk_tiruan"] if groq else [])
    P.KOLAM, P._http, P.internet_hidup = None, Http(jawab, lama), lambda: hidup
    P.JARINGAN_PUTUS[:], P._INTERNET[:] = [0.0, 0.0, False, False], [0.0, False, 0.0]
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        P.ambil_kolam()
        h, t0 = P._http, JAM.time()
        h.t0 = t0
        hasil = [P.panggil_ai("1|Hello", "sistem", baris=1, **kw) for _ in range(n)]
    return hasil, h.kirim, b.getvalue(), JAM.time() - t0


# 1. Gemini memutus sambungan, internet hidup: langsung pindah ke Groq (dulu menunggu Gemini terus, Groq tidak pernah ditanya)
hasil, kirim, log, dtk = jalan(lambda p, t: TUTUP if p == "gemini" else GRQ, n=6)
assert [x[2] for x in hasil] == ["OK"] * 6 and all(x[1].startswith("Q1:") for x in hasil), hasil
assert sum(p == "gemini" for p, _ in kirim) <= 4 and dtk < 90, (kirim, dtk)
assert "[Sambungan AI] Gemini memutus sambungan (server menutup sambungan, RemoteDisconnected)" in log and "AI lain" in log, log
assert "Internet terputus" not in log and "[Tersambung lagi] proses dilanjutkan dengan Groq." in log, log
ok("server Gemini memutus sambungan: pindah ke Groq, pesannya menyebut server dan sebabnya")

# 2. Gemini pulih: dicoba sesekali dan dipakai kembali sebagai yang utama
hasil, kirim, log, dtk = jalan(lambda p, t: (TUTUP if t < 60 else GEM) if p == "gemini" else GRQ, n=60, lama=4)
label = [x[1][0] for x in hasil]
assert all(x[2] == "OK" for x in hasil) and "Q" in label and label[-1] == "G", label
ok("sesudah pulih, penyedia utama dipakai kembali")

# 3. semua putus karena internet mati: pesan internet, ditunggu, lalu lanjut dan pesannya diganti
hasil, kirim, log, dtk = jalan(lambda p, t: MATI if t < 100 else GEM if p == "gemini" else GRQ, hidup=False)
assert hasil[0][2] == "OK" and "[Internet terputus] menunggu tersambung lagi" in log and "alamat server tidak ditemukan" in log, log
assert log.index("[Internet terputus]") < log.index("[Tersambung lagi]") and len(kirim) <= 14, (log, len(kirim))
ok("internet mati: ditunggu tanpa menghabiskan percobaan, pesannya diganti begitu tersambung")

# 4. hanya ada Gemini dan servernya putus: tetap dicoba lagi, tidak disebut internet terputus
hasil, kirim, log, dtk = jalan(lambda p, t: TUTUP if t < 60 else GEM, groq=False)
assert hasil[0][2] == "OK" and "Dicoba lagi otomatis" in log and "Internet terputus" not in log, log
ok("tanpa penyedia lain: dicoba lagi otomatis")

# 5. jawaban yang terlalu lama dibungkus ConnectionError: bukan sambungan putus
assert P._galat_kirim({"prov": "gemini", "key": "k", "model": "m", "label": "G1"}, ConnectionError("HTTPSConnectionPool: Read timed out."))[1].startswith("ERR:ReadTimeout")
# 6. batas tegas: tahap tambahan tidak menunggu lebih lama dari batasnya, baik antre maupun di tengah permintaan
hasil, kirim, log, dtk = jalan(lambda p, t: TUTUP, maks_detik=120, tegas=True)
assert hasil[0][2] == "HABIS" and dtk < 170, (hasil, dtk)
hasil, kirim, log, dtk = jalan(lambda p, t: GEM, lama=900, maks_detik=120, tegas=True)
assert hasil[0][2] == "HABIS" and dtk < 220, (hasil, dtk)
ok("batas tunggu tegas dipatuhi (dulu sampai 15 menit)")

# 7. letak kode: AI tidak menjawab -> terjemahan utuh, barisnya tetap ditandai untuk jalan berikutnya
asli = "\\C[2]Mia\\C[0] gave \\C[3]the key\\C[0] to \\N[1] and \\C[4]Ken\\C[0]."
tl = "\\C[2]\\C[0]\\C[3]Mia\\C[0] memberi kunci ke \\N[1]\\C[4] dan Ken\\C[0]."
e7 = P.entri("a.json", "c/1", asli, "dialog"); e7.update(translation=tl, letak_tunggu=1)


class Pr7:
    engine, nama, folder, kerja, root = "MV", "t", R, os.path.join(R, "k"), R
semua7 = {"entries": [e7]}
P.SET.update(rapikan_letak_kode=True, gemini_keys=["AIzaTiruan1"], groq_keys=["gsk_tiruan"])
P.KOLAM, P._http, P.internet_hidup = None, Http(lambda p, t: TUTUP), lambda: True
simpan_asli = P.muat_entries, P.simpan_teks, P.pola_engine
P.muat_entries, P.simpan_teks = (lambda pr: semua7), (lambda pr, d: None)
P.pola_engine = lambda pr: __import__("re").compile(r"\\[CN]\[\d+\]")
b, t0 = io.StringIO(), JAM.time()
try:
    with contextlib.redirect_stdout(b):
        h7 = P.cocokkan_letak(Pr7)
finally:
    P.muat_entries, P.simpan_teks, P.pola_engine = simpan_asli
assert h7 == (0, 0) and e7["translation"] == tl and e7.get("letak_tunggu") and JAM.time() - t0 < 200, (h7, b.getvalue())
assert "■ Mencocokkan letak warna & nama" in b.getvalue() and "1 dilanjutkan saat Terjemahkan berikutnya" in b.getvalue(), b.getvalue()
ok("letak kode ditunda bila AI tidak menjawab; judul langkahnya tampil sendiri")
src = open(os.path.join(os.path.dirname(os.path.abspath(P.__file__)), "penerjemah_bagian", "penerjemahan.py"), encoding="utf-8").read()
assert '"Selesai tanpa hasil" if tanpa_hasil else "Terjemahan tersimpan"' in src
print("LULUS tes_sambungan")
