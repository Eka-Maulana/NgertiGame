# Kasus simulasi engine VN biner: sampel dari buat_sampel.py. Yang diuji: teks tetap terambil utuh, dan bila satu file
# isinya diacak, file itu dikenali terkunci sementara teks lain tetap terbaca. Jawabannya dihitung dari pembacaan sampel utuh.
import os
import random
import shutil
import subprocess
import sys
import tempfile

import bangun_lain  # noqa: F401

VN = ["BgiGame", "ArtemisGame", "WillGame", "SiglusGame", "Cs2Game", "YurisGame", "FvpGame", "CircusGame", "SilkyGame", "QlieGame",
      "MajiroGame", "SoftpalGame", "AgeGame", "EscudeGame", "ItuGame", "EntisGame", "NexasGame", "HexenGame", "Rm2kGame"]
_AKAR = os.path.join(tempfile.gettempdir(), "ngm_sampel_vn")


def sampel():
    if not os.path.isdir(os.path.join(_AKAR, "ok")):
        shutil.rmtree(_AKAR, ignore_errors=True)
        subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(sys.modules["bangun_lain"].__file__)), "..", "buat_sampel.py"), _AKAR + "/g"], capture_output=True, timeout=100)
        os.makedirs(os.path.join(_AKAR, "ok"))
    return _AKAR + "/g"


def daftar():
    a = sampel()
    return sorted(d for d in os.listdir(a) if os.path.isdir(os.path.join(a, d)))


UTAMA = {"AgeGame": "DATA1.ALF", "ArtGame": "root.pfs", "BgiGame": "data01000.arc", "CircusGame": "Script.pck", "Cs2Game": "scene.int", "EntisGame": "main.csx",
         "EscudeGame": "script.bin", "FvpGame": "game.hcb", "HexenGame": "data.arc", "ItufuruGame": "script.scd", "MajiroGame": "scenario.arc",
         "MajiroLooseGame": "start.mjo", "NexasGame": "Script.pac", "NexasPlainGame": "Script.pac", "QlieV2Game": "GameData/data0.pack", "QlieV31Game": "GameData/data0.pack",
         "Rm2kGame": "Map0001.lmu", "SigGame": "Scene.pck", "SilkyGame": "MES.ARC", "SoftpalGame": "SCRIPT.SRC", "SoftpalPacGame": "data.pac", "WillGame": "Rio.arc",
         "YuGame": "pac/ysbin.ypf"}


def acak(nama, sisa):
    """Isi file utama diacak (kepala `sisa` byte dibiarkan): harus dikenali terkunci, tidak ditulis ulang, tidak menghentikan app."""
    def f(g):
        from bangun_lain import Catat
        shutil.copytree(os.path.join(sampel(), nama), g)
        p = os.path.join(g, UTAMA[nama])
        b = open(p, "rb").read()
        n = max(len(b), 6000)
        with open(p, "wb") as h:
            h.write(b[:sisa] + random.Random(8).randbytes(n - sisa))
        c = Catat()
        c.netral = ["x"]
        return c.hasil(lambda *_: dict(tl=0, masuk=0, rusak=[]), terkunci=[os.path.basename(p)])
    return f


for _n in UTAMA:
    kasus("VN", "latih", _n + "-isi-acak")(acak(_n, 40))


def utuh(nama):
    """Sampel utuh: tidak boleh ada yang disebut terkunci."""
    def f(g):
        from bangun_lain import Catat
        shutil.copytree(os.path.join(sampel(), nama), g)
        return Catat().hasil(lambda *_: dict(tl=0, masuk=0, rusak=[]))
    return f


for _n in daftar():
    if _n == "SigGame":
        continue                                          # app memang mencetak pencarian kunci exe-nya
    kasus("VN", "sisihan", _n + "-utuh")(utuh(_n))
