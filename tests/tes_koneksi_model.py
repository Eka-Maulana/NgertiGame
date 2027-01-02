"""Uji cek daftar model saat koneksi bermasalah: koneksi simpanan yang sudah ditutup server diulang dengan koneksi baru, daftar
terakhir yang berhasil dipakai bila tetap putus, dan kotak merah di aplikasi hanya untuk kegagalan sungguhan. Server lokal, tanpa internet.
Pakai: python tests/tes_koneksi_model.py <folder_kerja>"""
import os, sys, io, json, re, shutil, socket, subprocess, threading, contextlib, time
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(k, None)
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()
AKTIF = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b"]


class Server:
    """Melayani satu permintaan per koneksi; permintaan kedua di koneksi yang sama diputus tanpa balasan (koneksi kedaluwarsa)."""
    def __init__(self):
        self.s = socket.socket(); self.s.bind(("127.0.0.1", 0)); self.s.listen(20)
        self.sambung = self.diputus = 0
        self.mode = "ok"
        self.url = "http://127.0.0.1:%d" % self.s.getsockname()[1]
        threading.Thread(target=self.terima, daemon=True).start()

    def terima(self):
        while True:
            c, _ = self.s.accept()
            self.sambung += 1
            threading.Thread(target=self.layani, args=(c,), daemon=True).start()

    def layani(self, c):
        c.recv(65536)
        if self.mode != "putus":
            isi = json.dumps({"data": [{"id": m, "active": True, "context_window": 131072} for m in AKTIF]}).encode()
            c.sendall(b"HTTP/1.1 %s\r\nContent-Length: %d\r\n\r\n" % (b"200 OK" if self.mode == "ok" else b"503 Sibuk", len(isi)) + isi)
            if c.recv(65536):
                self.diputus += 1
        c.close()


sv = Server()
P.BASE_GROQ = sv.url
P.SET.update({"gemini_keys": [], "openrouter_keys": [], "penyedia_lain": [], "groq_keys": ["kunci-uji"], "model_groq": ["llama-3.3-70b-versatile", "model-usang"]})


def cek():
    """Seperti memulai proses sesudah simpanan 30 menit kedaluwarsa. -> (model, tulisan)"""
    P._CACHE_MODEL.clear()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        return P.Kolam()._daftar_model()[("groq", "kunci-uji")], buf.getvalue()


m1, t1 = cek()
assert m1 == AKTIF and not t1, (m1, t1)
m2, t2 = cek()
assert sv.diputus == 1 and m2 == AKTIF and not t2, (sv.diputus, m2, t2)
print("  ok: koneksi simpanan yang sudah ditutup server diulang dengan koneksi baru, tanpa pesan")

sv.mode = "putus"; n = sv.sambung
m3, t3 = cek()
assert m3 == AKTIF and sv.sambung - n <= 2, (m3, sv.sambung - n)
assert t3.count("\n") == 1 and "Daftar model Groq belum bisa dicek (koneksi terputus)" in t3 and "terakhir yang berhasil" in t3 and "Error" not in t3, t3
sv.mode = "sibuk"
m4, t4 = cek()
assert m4 == AKTIF and "server sibuk" in t4, (m4, t4)
print("  ok: tetap putus / server sibuk -> daftar terakhir yang berhasil, pesan mudah dimengerti")

isi = open(P.FILE_MODEL_TERAKHIR, encoding="utf-8").read()
assert "kunci-uji" not in isi
d = json.loads(isi)
json.dump({k: [time.time() - 15 * 86400, v[1]] for k, v in d.items()}, open(P.FILE_MODEL_TERAKHIR, "w"))
m5, t5 = cek()
assert m5 == P.SET["model_groq"] and "daftar bawaan" in t5, (m5, t5)
open(P.FILE_MODEL_TERAKHIR, "w").write("rusak{")
assert cek()[0] == P.SET["model_groq"]
print("  ok: key tidak disimpan; daftar lebih dari 14 hari atau file rusak tidak dipakai")


class Lambat:
    n = 0
    def get(self, *a, **k):
        Lambat.n += 1
        raise type("ReadTimeout", (Exception,), {})("Read timed out")
asli, P._http = P._http, Lambat()
m6, t6 = cek()
P._http = asli
assert Lambat.n == 1 and "tidak menjawab" in t6, (Lambat.n, t6)
print("  ok: server yang tidak menjawab tidak ditunggu dua kali")

if shutil.which("node"):
    html = open(os.path.join(os.path.dirname(D), "android", "app", "src", "main", "assets", "web", "index.html"), encoding="utf-8").read()
    fn = re.search(r"function catMerah\(x\)\{[\s\S]*?\n\}\n", html).group(0)
    bukan = ["1 baris akan diterjemahkan ulang; baris lain tidak disentuh. Kalau gagal, terjemahan lama tetap dipakai.", t3.strip("\n"),
             "  [Info] MediaCodec gagal (x), dicoba dengan ffmpeg.", "  Auto-AI: 5 gambar diedit dipakai (0 gagal). Hasil di x", "  [Cek] bab uji 1: gagal (sibuk)", "Selesai: 20 baris"]
    merah = ["[ERROR] x", "  [galat] y", "  [Key ditolak] Gemini 1", "  [!] Gagal menandatangani: x", "  [VERIFIKASI GAGAL] a.dll: 2", "  - Gagal terhubung: periksa koneksi internet.",
             "Kuota habis di semua model", "Ruby gagal: x", "  Auto-AI: 5 gambar diedit dipakai (10 gagal)", "  [!] 3 scene gagal. Kalau gagal lagi, coba ulang"]
    r = subprocess.run(["node", "-e", fn + "const b=" + json.dumps(bukan) + ",m=" + json.dumps(merah) + ";const s=b.filter(catMerah).concat(m.filter(x=>!catMerah(x)));if(s.length){console.log(s.join('\\n'));process.exit(1)}"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    print("  ok: kotak merah hanya untuk kegagalan sungguhan")
print("LULUS tes_koneksi_model")
