"""Uji Ren'Py: ekstrak .rpy (extend, pembicara berupa string, string multi-baris).
Pakai: python tests/tes_renpy.py <folder_kerja>"""
import os, sys, io, json, types, pickle, zlib, struct, shutil
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
os.environ["PENERJEMAH_ROOT"] = R
os.environ["PENERJEMAH_TES"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(D))
import penerjemah as P
P.muat_pengaturan()

# ---------- .rpy: dialog ----------
RPY = '''define e = Character("Eileen", color="#c8ffc8")
define m = Character(_("Ibu"))

screen hud():
    text "Skor kamu"
    textbutton _("Lanjutkan") action Return()
    textbutton "Simpan" action ShowMenu("save")
    text "[nilai] poin"
    add "gambar/latar.png"

label start:
    e "Halo semua, apa kabar?"
    extend " Semoga baik."
    "Narator" "Hari mulai gelap."
    e "Kalimat ini panjang
       dan berlanjut ke baris berikutnya."
    $ renpy.notify("Permainan disimpan")
    $ renpy.notify(_("Bab baru terbuka"))
    menu:
        "Pilihan pertama":
            pass
    return
'''
hasil = P.rpy_ekstrak_teks(RPY, "script.rpy")
per_teks = {e["original"]: e for e in hasil}
dialog = [e["original"] for e in hasil if e.get("kind") == "dialog"]
for t in ("Halo semua, apa kabar?", " Semoga baik.", "Hari mulai gelap.",
          "Kalimat ini panjang dan berlanjut ke baris berikutnya."):
    assert t in dialog, (t, dialog)
assert per_teks["Hari mulai gelap."]["pembicara"] == "Narator", per_teks["Hari mulai gelap."]
assert per_teks[" Semoga baik."]["pembicara"] == "", per_teks[" Semoga baik."]
assert per_teks["Pilihan pertama"]["kind"] == "pilihan"
print("  ok: .rpy extend, pembicara string, dialog multi-baris")

print("LULUS")
