"""AI tiruan untuk simulasi alur 'Jalankan semua' (sim_kemas.py --alur): penerjemah yang sesekali salah dan pengecek yang menandainya
dengan bukti. Tanpa internet. Penerjemah: tiap baris 'id|teks' dijawab kalimat Indonesia yang unik, token {n} dan tanda baca dipertahankan."""
import json
import os
import re
import sys
import time

HURUF = r"[\w\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af々ー]"
SALAH = "lalu semua membeli ikan di pasar"


class AI:
    def __init__(self, P):
        self.P, self.asli, self.tahu, self.salah = P, P.panggil_ai, {}, set()
        self.n = {"terjemah": 0, "cek": 0, "lain": 0, "uji": 0}
        self.ditandai = set()
        self.kenal, self.kenal_n = set(), []
        self.nomor = {}

        def bangun(kolam, *_a, **_k):                            # kolam dibangun lagi tiap pengaturan berubah: tetap berisi model tiruan
            for i, (prov, model) in enumerate((("gemini", "gemini-2.5-pro"), ("gemini", "gemini-2.5-flash"), ("groq", "llama-3.3-70b-versatile"),
                                               ("groq", "openai/gpt-oss-120b"))):
                kolam.kombinasi.append({"id": f"T{i}:{model}", "prov": prov, "key": f"tiruan{i}", "label": f"T{i}", "model": model, "base": None, "cadangan": [],
                                        "prio": i, "jeda_dasar": 0.0, "jeda_bawah": 0.0, "awal": [], "limit_t": 0.0, "fase": 0, "lancar": 0, "next": 0.0,
                                        "last_used": 0.0, "busy": 0})
        P.Kolam.bangun = bangun
        P.KOLAM = P.Kolam()
        P.KOLAM.bangun()
        P.panggil_ai = self

    def kalimat(self, t):
        """Terjemahan benar yang tetap untuk teks ini."""
        if t not in self.tahu:
            no = self.nomor.setdefault(t, len(self.nomor))
            if re.fullmatch(rf"{HURUF}(?:[ '・-]?{HURUF})*", t) and len(t) < 18:      # nama/label pendek: sependek aslinya
                self.tahu[t] = f"{'BDGHJKLMNPRST'[no % 13]}{'aiueo'[no // 13 % 5]}{'kmnrst'[no // 65 % 6]}{'aiueo'[no % 5]}"
                return self.tahu[t]
            potong, ke = re.split(r"(\{\d+\}|⏎|\\n|<[^<>]*>)", t), [0]

            def isi(p):
                m = re.search(rf"{HURUF}(?:.*{HURUF})?", p, re.S)
                if not m or p.startswith(("{", "<", "\\n")):
                    return p
                ke[0] += 1
                pjg = len(m.group(0)) * (1 if re.search(r"[A-Za-z]", m.group(0)) else 2)
                kata = " ".join([f"Kisah {chr(97 + no % 26)}{chr(97 + no // 26 % 26)}q" if ke[0] == 1 else f"sambungan {no % 7}q"] + re.findall(r"\d+", m.group(0)))
                for x in ("yang", "tenang", "ini", "berlanjut", "sampai", "malam", "di", "kota", "kecil", "itu") * 3:
                    if len(kata) >= pjg - 4:
                        break
                    kata += " " + x
                return p[:m.start()] + kata + p[m.end():].replace("？", "?").replace("。", ".").replace("！", "!").replace("、", ",")
            self.tahu[t] = "".join(isi(p) for p in potong)
        return self.tahu[t]

    def __call__(self, prompt, sistem=None, *a, **kw):
        bar = [(int(m.group(1)), m.group(3), m.group(4)) for m in re.finditer(r"^(\d+) \| (.*?) \| (.*?) \| (.*)$", prompt, re.M)]
        if kw.get("hanya") and bar:                              # pengecek
            self.n["cek"] += 1
            inti = lambda x: re.sub(r"\W+", "", re.sub(r"\{\d+\}", "", x))
            for v in list(self.tahu.values())[len(self.kenal_n):]:      # hanya yang baru: game besar punya puluhan ribu kalimat
                self.kenal_n.append(1)
                self.kenal.add(inti(v))
            kenal = self.kenal
            out = []
            for i, asli, tl in bar:
                if inti(tl) not in kenal:
                    if SALAH in tl:
                        self.ditandai.add(asli)
                    out.append({"id": i, "kategori": "tambahan" if SALAH in tl else "salah_arti", "kutipan_asli": asli[:6],
                                "kutipan_terjemahan": SALAH if SALAH in tl else tl[:10], "alasan": "isi tidak ada di naskah"})
            return json.dumps({"temuan": out}), next(iter(kw["hanya"])), "OK"
        if "TOKOH:" in prompt and "CERITA:" in prompt or not re.search(r"^\d+\|", prompt, re.M):
            self.n["lain"] += 1
            return self.asli(prompt, sistem)
        self.n["terjemah"] += 1
        out = []
        for m in re.finditer(r"^(\d+)\|(.*)$", prompt, re.M):
            t = m.group(2)
            tl = self.kalimat(t)
            if len(t) > 9 and self.nomor[t] % 9 == 4 and t not in self.salah and re.search(r"[。.!！]", t):
                self.salah.add(t)                                 # salah sekali; terjemahan ulang sesudah ditandai sudah benar
                tl = re.sub(r"([.!]?\W*)$", lambda z: ", " + SALAH + z.group(1), tl, count=1)
            out.append(f"{m.group(1)}|{tl}")
        return "\n".join(out), "Tiruan", "OK"


def panjangkan(g, n=120):
    """Tambahkan cerita n baris ke game (common event RPG Maker, atau naskah .ks): Cek kualitas baru jalan bila dialognya cukup banyak."""
    nama = ["アリス", "ボブ", "カイ"]
    baris = [(nama[i % 3], f"港の灯台で{i}番目の夜を過ごした。" if i % 2 else f"「{nama[(i + 1) % 3]}、{i}番目の鍵を見つけたの？」") for i in range(n)]
    for r, _d, fs in os.walk(g):
        for f in sorted(fs):
            q = os.path.join(r, f)
            if f == "CommonEvents.json":
                d = json.load(open(q, encoding="utf-8"))
                d.append({"id": len(d), "name": "cerita", "switchId": 1, "trigger": 0, "list": [x for a, b in baris for x in (
                    {"code": 101, "indent": 0, "parameters": ["", 0, 0, 2, a]}, {"code": 401, "indent": 0, "parameters": [b]})] + [{"code": 0, "indent": 0, "parameters": []}]})
                json.dump(d, open(q, "w", encoding="utf-8"), ensure_ascii=False)
                return [b for _a, b in baris]
            if f.endswith(".ks") and b"[p]" in (isi := open(q, "rb").read()):
                kode = "utf-16" if isi[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8" if b"\0" not in isi else None
                try:
                    t = isi.decode(kode)
                except (UnicodeDecodeError, TypeError):
                    continue
                t += "\r\n*cerita_sim|\r\n" + "\r\n".join(f"#{a}\r\n{b}[p]" for a, b in baris) + "\r\n"
                open(q, "wb").write(t.encode(kode))
                return [b for _a, b in baris]
    return []


def jalankan_semua(P, root, folder, batas=200):
    """'Jalankan semua' lewat jalur aplikasi (app_api.mulai), pertanyaan dijawab bawaannya. -> laporan"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "android", "app", "src", "main", "python"))
    import app_api as A
    A.P = P
    set_ = dict(P.SET)
    A.siapkan(root)
    P.SET.update(set_)
    ai = AI(P)
    type(P.siapkan_game(folder))._tes_cek = True                  # mode uji biasanya melewati Cek kualitas
    if "--teliti" in sys.argv:                                    # mode Teliti: semua baris dibaca pengecek
        P.SET["cek_pilih"] = False
    P.SET.update(cek_kualitas="otomatis", qa_sebelum_inject=True)
    A.mulai("pilihan", [folder, "A"], "Jalankan semua")
    lihat, tahap, akhir = set(), [], time.time() + batas
    while time.time() < akhir:
        r = A.ambil()
        x = A._tahap_kini()
        if x and (not tahap or tahap[-1] != x):
            tahap.append(x)
        if r["tanya"] and r["tanya"]["id"] not in lihat:
            lihat.add(r["tanya"]["id"])
            A.jawab("")
        if r["selesai"] and not A.K.pindah:
            pr = P.siapkan_game(folder)
            return dict(galat=r["galat"], ditanya=len(lihat), tahap=tahap, n=ai.n, salah=len(ai.salah), ditandai=len(ai.ditandai),
                        alur=A._alur(pr, folder, 100), log="".join(map(str, A.K.log)))
        time.sleep(0.02)
    return dict(galat="tidak selesai", log="".join(map(str, A.K.log)), tahap=tahap)
