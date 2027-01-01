"""data.win besar untuk sim_beban.py (bukan kasus sim_ekstraksi)."""
from bangun_lain import GameGM


def buat(kalimat):
    gm = GameGM(16)
    idx = {}

    def s(t):                                               # daftar string aslinya mencari dari depan: terlalu lambat untuk puluhan ribu
        if t not in idx:
            idx[t] = len(gm.str)
            gm.str.append(t)
        return idx[t]
    idx.update({t: i for i, t in enumerate(gm.str)})
    gm.s = s
    for i in range(0, len(kalimat), 40):
        gm.skrip(f"gml_Object_obj_npc{i}_Create_0", [("[]=", "text", j, t) for j, t in enumerate(kalimat[i:i + 40])] + [("=", "state", f"walk_{i}")])
        gm.skrip(f"gml_Object_obj_npc{i}_Draw_0", [("c", "draw_text", 1, 1, ("ar", "text", 0))])
    return gm.bytes()
