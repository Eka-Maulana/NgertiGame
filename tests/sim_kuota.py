"""Simulasi pemakaian kuota: server AI tiruan di tingkat HTTP (Gemini, Groq, OpenRouter, Z.ai, Cloudflare) dengan batas per menit, batas
harian, penolakan isi sensitif, server sibuk, dan token masuk/keluar; jam dipercepat. Yang dihitung: permintaan & token per tahap, per sebab.
Pakai: python tests/sim_kuota.py <folder_kerja> [skenario,...] [--baris 600] [--cepat 80] [--json hasil.json] [--tahap 2+qc+poles] [--lanjut] [--mode seimbang]
Skenario: lihat SKENARIO di bawah. --repo <folder> mengukur versi kode lain. Tanpa internet; angkanya untuk membandingkan dua versi kode, bukan meramal server asli."""
import collections
import contextlib
import io
import json
import os
import random
import re
import shutil
import sys
import threading
import time as _t
import zlib

SINI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(sys.argv[sys.argv.index("--repo") + 1]) if "--repo" in sys.argv else os.path.dirname(SINI)      # versi kode yang diukur
for _p in (REPO, os.path.join(REPO, "android", "app", "src", "main", "python"), SINI, os.path.join(SINI, "sim_lain"), os.path.join(SINI, "sim_apk")):
    sys.path.insert(0, _p)


def opsi(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


CEPAT = float(opsi("--cepat", "80"))
T0 = _t.time()


class Jam:
    """Pengganti modul time: waktu maya berjalan CEPAT kali lebih kencang."""
    def __getattr__(self, n):
        return getattr(_t, n)

    def time(self):
        return T0 + (_t.time() - T0) * CEPAT

    monotonic = perf_counter = time

    def sleep(self, d):
        _t.sleep(max(0.0, d) / CEPAT)

    def strftime(self, f, x=None):
        return _t.strftime(f, x if x is not None else _t.localtime(self.time()))

    def localtime(self, x=None):
        return _t.localtime(self.time() if x is None else x)

    def gmtime(self, x=None):
        return _t.gmtime(self.time() if x is None else x)


class Tanda(threading.Event().__class__):
    n_tunggu = 0

    def wait(self, timeout=None):
        Tanda.n_tunggu += 1
        return super().wait(None if timeout is None else timeout / CEPAT)


JAM = Jam()
# (pola model, permintaan per menit, per hari)
BATAS = [("gemma", 30, 14400), ("flash-lite", 15, 500), ("gemini", 5, 20), (":free", 20, 50), ("", 30, 1000)]


class Balasan:
    def __init__(self, kode, isi, kepala=None):
        self.status_code, self._j, self.headers = kode, isi, kepala or {}
        self.text = json.dumps(isi, ensure_ascii=False)

    def json(self):
        return self._j


class Server:
    """Satu 'internet' tiruan. sk: skenario (dict)."""
    def __init__(self, P, ai, sk):
        self.P, self.ai, self.sk, self.k = P, ai, sk, threading.Lock()
        self.awal = collections.defaultdict(list)
        self.hari = collections.Counter(sk.get("terpakai") or {})
        self.catat = []                       # (waktu, prov, model, tahap, kode, token masuk, token keluar, jumlah baris)
        self.sidik = collections.Counter()     # permintaan yang isinya sama persis (dikirim ulang)
        self.n_model = 0
        self.disalin = set()

    def get(self, url, **kw):
        self.n_model += 1
        if "generativelanguage" in url:
            return Balasan(200, {"models": [{"name": "models/" + m, "supportedGenerationMethods": ["generateContent"]} for m in self.P.SET["model_gemini"]]})
        if "groq" in url:
            return Balasan(200, {"data": [{"id": m, "active": True, "context_window": 131072} for m in self.P.SET["model_groq"]]})
        return Balasan(200, {"data": [{"id": m, "context_length": 131072, "architecture": {"output_modalities": ["text"]}} for m in self.P.SET["model_openrouter"]]})

    def tahap(self, sistem, prompt):
        if "TERJEMAHKAN:" in prompt:
            return "terjemah"
        if "MEMOLES" in sistem:
            return "poles"
        if re.search(r"^\d+ \| .*? \| .*? \| ", prompt, re.M) and "temuan" in (sistem + prompt):
            return "cek"
        return "lain"

    def post(self, url, json=None, headers=None, timeout=None, **kw):
        gem = "generativelanguage" in url
        if gem:
            model = re.search(r"/models/([^:]+(?::free)?):generateContent", url).group(1)
            key = headers["x-goog-api-key"]
            sistem = ((json.get("systemInstruction") or {}).get("parts") or [{}])[0].get("text", "")
            prompt = json["contents"][0]["parts"][0]["text"]
            skema = json["generationConfig"].get("responseSchema")
            js = bool(skema)
        else:
            model, key = json["model"], headers["Authorization"][7:]
            sistem = next((m["content"] for m in json["messages"] if m["role"] == "system"), "")
            prompt = json["messages"][-1]["content"]
            js = "response_format" in json
        prov = "gemini" if gem else re.sub(r"^https?://(?:api\.)?([\w.-]+).*", r"\1", url)
        th = self.tahap(sistem, prompt)
        tm = self.P.taksir_token_kirim(prompt, sistem)
        nb = len(re.findall(r"^\d+(?: )?\|", prompt, re.M))
        kini = JAM.time()
        rpm, rpd = next((a, b) for p, a, b in BATAS if p in model)
        k = (prov, key, model)

        def selesai(kode, isi, keluar=0, kep=None):
            with self.k:
                self.catat.append((round(kini - T0, 1), prov, model, th, kode, tm, keluar, nb))
                self.sidik[(model, hash(prompt))] += 1
            return Balasan(kode if isinstance(kode, int) else 200, isi, kep)
        with self.k:
            self.awal[k] = [t for t in self.awal[k] if t > kini - 60]
            penuh, habis = len(self.awal[k]) >= rpm, self.hari[k] >= rpd or self.sk.get("habis_semua")
            self.hari[k] += 0 if penuh or habis else 1
            if not penuh and not habis:
                self.awal[k].append(kini)
        if habis:
            JAM.sleep(0.4)
            return selesai(429, {"error": {"code": 429, "message": "You exceeded your current quota. GenerateRequestsPerDayPerProjectPerModel-FreeTier per day"}})
        if penuh:
            JAM.sleep(0.4)
            return selesai(429, {"error": {"code": 429, "message": "Rate limit reached: requests per minute", "details": "Please retry in 20s"}})
        n = len(self.catat)
        g = self.sk.get("galat")
        if g and g(prov, model, kini - T0, n, th):
            kode = g(prov, model, kini - T0, n, th)
            if kode == "PUTUS":                                    # internet HP hilang: gagal seketika
                with self.k:
                    self.catat.append((round(kini - T0, 1), prov, model, th, "PUTUS", 0, 0, nb))
                raise ConnectionError("Network is unreachable")
            JAM.sleep(3)
            if kode == "KOSONG":
                return selesai("KOSONG", {"candidates": [{"finishReason": "STOP", "content": {"parts": []}}]} if gem else {"choices": [{"finish_reason": "stop", "message": {"content": ""}}]})
            return selesai(kode, {"error": {"code": kode, "message": "The model is overloaded."}})
        JAM.sleep(2.5 + nb * 0.05)
        if self.sk.get("sensitif") and self.sk["sensitif"](prompt, th, prov, model):
            if gem:
                return selesai("BLOK", {"candidates": [{"finishReason": "PROHIBITED_CONTENT"}], "usageMetadata": {"totalTokenCount": tm}})
            t = "I'm sorry, but I can't assist with translating this content."
            return selesai("TOLAK", {"choices": [{"finish_reason": "stop", "message": {"content": t}}], "usage": {"total_tokens": tm + 15}}, 15)
        with self.k:
            hanya = {"x:y"} if th == "cek" else None
            t = self.ai(prompt, sistem, hanya=hanya)[0]
        if not self.sk.get("kode_rusak"):                         # kalimat salah buatan ai_tiruan tidak ikut merusak {1}
            t = re.sub(r"\{(\d+), (lalu semua membeli ikan di pasar)\}", r", \2{\1}", t)
        if self.sk.get("salin") and th == "terjemah":
            asal = dict(re.findall(r"^(\d+)\|(.*)$", _bagian(prompt, th), re.M))
            br = []
            for b in t.split("\n"):
                i = b.split("|", 1)[0]
                if i in asal and asal[i] not in self.disalin and int(i) % self.sk["salin"] == 4:
                    self.disalin.add(asal[i])
                    b = f"{i}|{asal[i]}"
                br.append(b)
            t = "\n".join(br)
        if th == "terjemah" and js:
            br = [{"id": int(b.split("|", 1)[0]), "t": b.split("|", 1)[1]} for b in t.split("\n") if "|" in b]
            t = _json.dumps(br if gem else {"hasil": br}, ensure_ascii=False)
        if th == "poles":
            t = '{"perbaikan": []}'
        tk = self.P.taksir_token_kirim(t)
        if gem:
            return selesai(200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": t}]}}], "usageMetadata": {"totalTokenCount": tm + tk}}, tk)
        return selesai(200, {"model": model, "choices": [{"finish_reason": "stop", "message": {"content": t}}], "usage": {"total_tokens": tm + tk}}, tk)


_json = json


def _bagian(prompt, th):
    """Hanya baris yang dikerjakan (bukan konteks)."""
    return prompt.split("TERJEMAHKAN:")[-1] if th == "terjemah" else prompt


_acak = random.Random(3)


def _sens(prompt, th, prov, model):
    return th == "terjemah" and "密会" in _bagian(prompt, th)


SKENARIO = {
    "normal": {},
    "kode_rusak": {"kode_rusak": True},                                            # 1 dari 9 baris dibalas dengan kode game rusak
    "salin": {"salin": 9},                                                         # 1 dari 9 baris disalin apa adanya sekali (belum diterjemahkan)
    "sensitif": {"sensitif": _sens},                                               # semua AI menolak batch yang memuat baris sensitif
    "sensitif_gemini": {"sensitif": lambda p, th, pv, m: pv == "gemini" and _sens(p, th, pv, m)},
    "sensitif_acak": {"sensitif": lambda p, th, pv, m: _sens(p, th, pv, m) and (pv == "gemini" or _acak.random() < 0.7)},
    "sensitif_satu": {"sensitif": lambda p, th, pv, m: _sens(p, th, pv, m) and "glm-4.5" not in m},      # hanya satu model paling belakang yang mau
    "sensitif_baris": {"sensitif": lambda p, th, pv, m: _sens(p, th, pv, m) and (pv == "gemini" or any(      # tiap (model, baris) tetap: 15% mau
        zlib.crc32(f"{m}{b}".encode()) % 100 >= 15 for b in re.findall(r"第(\d+)夜の密会", _bagian(p, th))))},
    "sensitif_poles": {"sensitif": lambda p, th, pv, m: th == "poles" and "密会" in p},
    "sensitif_cek": {"sensitif": lambda p, th, pv, m: th == "cek" and "密会" in p},
    "sibuk": {"galat": lambda pv, m, t, n, th: 503 if pv == "gemini" and n % 3 else 0},
    "sibuk_total": {"galat": lambda pv, m, t, n, th: 503},
    "kosong_total": {"galat": lambda pv, m, t, n, th: "KOSONG"},
    "gemini_mati": {"galat": lambda pv, m, t, n, th: 503 if pv == "gemini" else 0},
    "putus": {"galat": lambda pv, m, t, n, th: "PUTUS" if 40 < t < 100 else 0},         # internet hilang 60 detik di tengah proses
    "putus_lama": {"galat": lambda pv, m, t, n, th: "PUTUS" if 40 < t < 400 else 0},
    "satu_model_sibuk": {"galat": lambda pv, m, t, n, th: 503 if "3.8-flash" in m else 0},
    "habis": {"habis_semua": True},
    "cek_sibuk": {"galat": lambda pv, m, t, n, th: 503 if th == "cek" else 0},
    "cek_kosong": {"galat": lambda pv, m, t, n, th: "KOSONG" if th == "cek" else 0},
}


def buat_game(g, n):
    from bangun_lain import tulis
    from sim_kalimat import kal
    k = kal("ja", 0, 60)
    tulis(g, "index.html", "<html><head><title>Kota</title></head><body></body></html>")
    tulis(g, "tyrano/tyrano.js", "/*tyrano*/")
    tulis(g, "data/system/Config.tjs", ";System.title = Kota\n;scWidth = 1280\n")
    nama = ["春香", "先輩", "店長", "ユキ"]
    i = 0
    for s in range(max(1, n // 200)):
        b = ["*start|港の朝"]
        for _ in range(min(200, n)):
            t = f"第{i}夜、" + k[i % len(k)]
            if i % 100 in (40, 43, 47, 71):                       # 4%: kalimat yang ditolak AI di skenario sensitif
                t = f"第{i}夜の密会。" + k[i % len(k)]
            b += [f"#{nama[i % 4]}", t + "[p]"]
            i += 1
        tulis(g, f"data/scenario/s{s:03d}.ks", "\n".join(b) + "\n")


def jalan(nama):
    root = os.path.join(sys.argv[1], nama)
    g = os.path.join(root, "_game", "Game")
    lanjut = "--lanjut" in sys.argv and os.path.isdir(g)          # meneruskan folder dari proses yang dibunuh di tengah jalan
    if not lanjut:
        shutil.rmtree(root, ignore_errors=True)
        os.makedirs(g)
        buat_game(g, int(opsi("--baris", "600")))
    import sim_ekstraksi as SE
    P = SE.siapkan_app(root)
    import ai_tiruan
    bangun = P.Kolam.bangun
    ai = ai_tiruan.AI(P)
    panggil, P.Kolam.bangun = ai.asli, bangun
    ai.asli = lambda p, s=None: (P._tes_palsu(p, s), "", "OK")
    P.panggil_ai, P.KOLAM = panggil, None
    os.environ.pop("PENERJEMAH_TES", None)
    P.time, P.BERHENTI = JAM, Tanda()
    P.terapkan_mode_tl(opsi("--mode", "seimbang"))
    P.SET.update(gemini_keys=[f"AIzaTiruan{i}" for i in range(5)], groq_keys=["gsk_t1", "gsk_t2"], openrouter_keys=["or_t1", "or_t2"], konfirmasi_mulai=False,
                 penyedia_lain=[{"nama": "zai", "base": "https://api.z.ai/api/paas/v4", "keys": ["z1"], "models": ["glm-4.7-flash", "glm-4.5-flash"]},
                                {"nama": "cloudflare", "base": "https://api.cloudflare.com/client/v4/accounts/x/ai/v1", "keys": ["c1"], "models": ["@cf/meta/llama-3.3-70b-instruct-fp8-fast"]}],
                 analisis_awal="otomatis", qa_sebelum_inject=False)
    P.SET["mode_mesin"] = "ai"                                     # mesin Google/DeepL memakai internet: dimatikan di simulasi
    P.SET["mesin_saat_tolak"] = False
    P.MODE_LANJUT[0] = True
    sv = P._http = Server(P, ai, SKENARIO[nama])
    log = io.StringIO()
    galat = ""
    t_cpu, t0 = _t.process_time(), JAM.time()
    with contextlib.redirect_stdout(log):
        pr = P.siapkan_game(g)
        if not lanjut:
            P.aksi_ekstrak(pr)
        awal = sum(1 for e in (P.muat_entries(pr) or {"entries": []})["entries"] if (e.get("translation") or "").strip())
        for th in opsi("--tahap", "2").split("+"):
            try:
                {"qc": P.jalankan_qc, "poles": P.poles_terjemahan}[th](pr) if th in ("qc", "poles") else P.jalankan_pilihan(pr, th)
            except (Exception, KeyboardInterrupt) as ex:
                import traceback
                galat = traceback.format_exc()[-1200:]
    es = (P.muat_entries(pr) or {"entries": []})["entries"]
    h = {"skenario": nama, "sudah_ada": awal, "teks": len(es), "jadi": sum(1 for e in es if (e.get("translation") or "").strip() and e["translation"] != e["original"]),
         "permintaan": len(sv.catat), "kode": dict(collections.Counter(str(c[4]) for c in sv.catat)), "tahap": {}, "ulang_persis": sum(v - 1 for v in sv.sidik.values()),
         "ulang_terbanyak": max(sv.sidik.values(), default=0), "cek_daftar_model": sv.n_model, "menit": round((JAM.time() - t0) / 60, 1),
         "cpu": round(_t.process_time() - t_cpu, 1), "tunggu": Tanda.n_tunggu, "galat": galat}
    for th in ("terjemah", "cek", "poles", "lain"):
        x = [c for c in sv.catat if c[3] == th]
        if x:
            h["tahap"][th] = {"permintaan": len(x), "gagal": sum(1 for c in x if c[4] != 200), "token_masuk": sum(c[5] for c in x if c[4] != 429), "token_keluar": sum(c[6] for c in x), "baris": sum(c[7] for c in x)}
    h["model"] = dict(collections.Counter(f"{c[1]}:{c[2]}" for c in sv.catat).most_common(8))
    with open(os.path.join(root, "log.txt"), "w", encoding="utf-8") as f:
        f.write(log.getvalue() + "\n\n" + "\n".join(map(str, sv.catat)))
    return h


if __name__ == "__main__":
    daftar = (sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else "normal").split(",")
    if len(daftar) == 1:
        h = jalan(daftar[0])
        print(json.dumps(h, ensure_ascii=False, indent=1))
        if opsi("--json"):
            json.dump(h, open(opsi("--json"), "w"), ensure_ascii=False)
        sys.stdout.flush()
        os._exit(0)
    import subprocess
    sisa = [a for a in sys.argv[3:]]
    ps = [(d, subprocess.Popen([sys.executable, __file__, sys.argv[1], d] + sisa, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)) for d in daftar]
    for d, p in ps:
        o = p.communicate()[0]
        try:
            h = json.loads(o[o.index("{"):])
        except ValueError:
            print(d, "GAGAL", o[-1500:])
            continue
        print(f"{d:<16} teks {h['jadi']}/{h['teks']} | permintaan {h['permintaan']} {h['kode']} | ulang persis {h['ulang_persis']} (maks {h['ulang_terbanyak']}x) | "
              + " | ".join(f"{k}: {v['permintaan']} req, {v['token_masuk']}+{v['token_keluar']} token" for k, v in h["tahap"].items())
              + f" | {h['menit']} menit | cpu {h['cpu']}s" + (" | GALAT " + h["galat"][-300:] if h["galat"] else ""))
