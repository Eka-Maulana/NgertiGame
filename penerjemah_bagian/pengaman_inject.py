# Bagian dari penerjemah.py (pengaman_inject). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# PENGAMAN UMUM SAAT INJECT
# ==========================================================
def tag_sama(ori, tl, pola):
    return Counter(pola.findall(ori)) == Counter(pola.findall(tl))


def entri(file, path, ori, kind=""):
    e = {"file": file, "path": path, "original": ori, "translation": ""}
    if kind:
        e["kind"] = kind
    return e


class Laporan:
    def __init__(self):
        self.dipakai = 0
        self.dilewati = []     # (file, path, alasan)

    def lewati(self, e, alasan):
        self.dilewati.append((e["file"], e["path"], alasan))


def terjemahan_valid(e, pola, lap):
    """Mengembalikan teks terjemahan yang aman dipakai, atau None."""
    tl = e.get("translation", "")
    if not tl.strip():
        return None
    if tl == e["original"]:
        return None
    if e.get("boleh_inject") is False or e.get("kind") in ("plugin_cmd", "script_rb"):
        lap.lewati(e, f"{e.get('kind', '')}: tidak boleh di-inject otomatis")
        return None
    if e.get("kind") == "script_manual" and e.get("path", "").endswith("/script") and not kurung_seimbang(tl):
        lap.lewati(e, "script: kurung/kutip tidak seimbang")
        return None
    if not tag_sama(e["original"], tl, pola):
        baik = perbaiki_kode_rpgm(e["original"], tl)
        if baik != tl and tag_sama(e["original"], baik, pola):
            tl = baik                                  # \N[1] yang jadi [1]/\[1] dipulihkan otomatis
        else:
            lap.lewati(e, "kode/tag game berbeda dari asli")
            return None
    if e.get("dirujuk") and e.get("boleh") is not True:
        lap.lewati(e, "dipakai script/plugin (" + "; ".join(e["dirujuk"][:2]) + "): belum disetujui")
        return None
    if e.get("kind") in ("database", "sistem", "nama"):
        o = e["original"]
        if berisiko(e) or e.get("kind") == "nama":
            tl = re.sub(r"\s*\n\s*", " ", tl)               # nama/istilah: satu baris
        tl = o[:len(o) - len(o.lstrip())] + tl.strip() + o[len(o.rstrip()):]   # spasi tepi asli dipertahankan
        if not tl.strip():
            lap.lewati(e, "terjemahan kosong")
            return None
        if e.get("id", f"{e.get('file')}|{e.get('path')}") in KEMBAR_DB:
            lap.lewati(e, "terjemahan sama dengan nama lain yang aslinya berbeda (" + KEMBAR_DB[e.get("id", f"{e.get('file')}|{e.get('path')}")] + ")")
            return None
    return tl


# Proteksi dua lapis sintaks untuk engine yang teksnya diambil per string dari biner atau bercampur kode (Unity,
# Godot, GameMaker, Unreal, VN biner). Engine yang sudah rapi per kotak pesan tidak diubah. Dialog biasa tidak tersentuh.
SINTAKS_DIJAGA = {"UNITY", "GODOT", "GAMEMAKER", "UNREAL", "ARTEMIS", "BGI", "WILLPLUS", "SIGLUS", "CATSYSTEM2", "YURIS",
                  "FVP", "CIRCUS", "SILKY", "QLIE", "MAJIRO", "SOFTPAL", "AGE", "ESCUDE", "ITUFURU", "ENTIS", "NEXAS",
                  "HEXENHAUS"}


def jaga_sintaks(entries, engine, pola, lap):
    """Lapis kedua (saat Inject): baris yang menurut saringan engine adalah sintaks/kode tetapi terjemahannya berbeda
    dari asli diganti teks asli (salinan entri; data proyek tidak diubah). -> (entries, jumlah yang dijaga)."""
    if engine not in SINTAKS_DIJAGA:
        return entries, 0
    out, n = [], 0
    for e in entries:
        tl = e.get("translation") or ""
        if tl.strip() and tl != e["original"] and not e.get("bukan_kode") and e.get("kind") != "lolos" and \
                (e.get("kode_aset") or alasan_kode(e, engine, pola)):
            lap.lewati(e, "sintaks/kode game: teks asli dipakai")
            e = dict(e, translation=e["original"])
            n += 1
        out.append(e)
    return out, n


KEMBAR_DB = {}


def cek_kembar_db(entries):
    """Poin 13c. Dua nama/istilah asli BERBEDA dalam satu kategori yang diterjemahkan SAMA -> keduanya tidak disuntik
    (script yang mencari lewat nama bisa salah ambil). -> jumlah entri yang ditahan."""
    KEMBAR_DB.clear()
    grup = {}
    for e in entries:
        if not berisiko(e):
            continue
        tl = (e.get("translation") or "").strip()
        if not tl or tl == e["original"].strip():
            continue
        kat = (e["file"], re.sub(r"\d+", "#", e["path"]))
        grup.setdefault(kat, {}).setdefault(tl.lower(), []).append(e)
    for kat, per_tl in grup.items():
        for tl, es in per_tl.items():
            if len({x["original"].strip() for x in es}) > 1:
                for x in es:
                    KEMBAR_DB[x.get("id", f"{x.get('file')}|{x.get('path')}")] = " / ".join(sorted({y["original"].strip() for y in es}))[:60]
    return len(KEMBAR_DB)


