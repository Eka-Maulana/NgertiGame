# Bagian dari penerjemah.py (pengaman_inject). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# PENGAMAN UMUM SAAT INJECT
# ==========================================================
def tag_sama(ori, tl, pola):
    if ori == tl:
        return True
    a, b = pola.findall(ori), pola.findall(tl)
    return a == b or (len(a) == len(b) and Counter(a) == Counter(b))


_RE_TIPE_NET = re.compile(r"\b(?:UnityEngine|UnityEditor|System|TMPro)(?:\.[A-Za-z_][\w`]*)+")


def rapikan_tipe_net(ori, tl):
    """Nama tipe .NET dari teks asli yang di terjemahan hanya berubah spasinya di sekitar titik dipulihkan."""
    for t in set(_RE_TIPE_NET.findall(ori)):
        if t in tl:
            continue
        pola = r"\s*\.\s*".join(re.escape(x) for x in t.split("."))
        tl = re.sub(r"\b" + pola + r"\b", lambda m: t, tl)
    return tl


def _jenis_tag(t):
    if t.startswith("<"):
        return "tag"
    if t.startswith(("{", "%")):
        return "placeholder"
    if t.startswith("\\"):
        return "kode escape"
    if t.startswith("["):
        return "kurung"
    return "nama tipe"


def beda_tag(ori, tl, pola):
    """Rincian untuk laporan Inject: ' (tag hilang: <color=red>; placeholder berlebih: {1})'."""
    a, b = Counter(pola.findall(ori)), Counter(pola.findall(tl))
    bag = []
    for judul, c in (("hilang", a - b), ("berlebih", b - a)):
        per = {}
        for t in c:
            per.setdefault(_jenis_tag(t), []).append(t[:30])
        bag += [f"{j} {judul}: {', '.join(v[:3])}" for j, v in per.items()]
    return f" ({'; '.join(bag)})" if bag else ""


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


_RE_R_KAG = re.compile(r"\[r\]", re.I)


def terjemahan_valid(e, pola, lap):
    """Mengembalikan teks terjemahan yang aman dipakai, atau None."""
    tl = e.get("translation", "")
    if not tl.strip():
        return None
    if tl == e["original"]:
        return None
    if penolakan_ai(tl, e["original"]) and e.get("sumber") not in ("manual", "mesin"):
        lap.lewati(e, "isinya penolakan AI, bukan terjemahan (teks asli dipakai; perbaiki lewat QC terjemahan)")
        return None
    if e.get("boleh_inject") is False or e.get("kind") in ("plugin_cmd", "script_rb"):
        lap.lewati(e, f"{e.get('kind', '')}: tidak boleh di-inject otomatis")
        return None
    if e.get("kind") == "script_manual" and e.get("path", "").endswith("/script") and not kurung_seimbang(tl):
        lap.lewati(e, "script: kurung/kutip tidak seimbang")
        return None
    tl = jaga_kurung_jp(e["original"], tl)            # 「」 hilang / diganti huruf sampah oleh AI
    daftar = jaga_daftar(e["original"], tl)           # "Sword,Shield,Potion": jumlah isi daftar harus tetap
    if daftar is None:
        lap.lewati(e, "daftar berpemisah (dipecah kode game): jumlah isinya berubah -> asli dipakai")
        return None
    tl = daftar
    if pola is globals().get("KODE_UNITY"):
        tl = rapikan_tipe_net(e["original"], tl)      # "UnityEngine. UI.Text" -> "UnityEngine.UI.Text"
    bks = e.get("_kag_bungkus")          # dialog KAG yang dibungkus ulang: letak/jumlah [r] boleh beda dari asli
    if bks and tag_sama(_RE_R_KAG.sub("", e["original"]), _RE_R_KAG.sub("", tl), pola):
        tl = kag_bungkus_teks(tl, *bks)
    elif not tag_sama(e["original"], tl, pola):
        baik = perbaiki_kode_rpgm(e["original"], tl)
        if baik == tl or not tag_sama(e["original"], baik, pola):
            baik = betulkan_letak(e["original"], tl, pola)[0] or tl
        if baik != tl and tag_sama(e["original"], baik, pola):
            tl = baik                                  # \N[1] yang jadi [1]/\[1] dipulihkan otomatis
        else:
            lap.lewati(e, "kode/tag game berbeda dari asli" + beda_tag(e["original"], tl, pola))
            return None
    if e.get("dirujuk") and e.get("boleh") is not True:
        lap.lewati(e, "dipakai script/plugin (" + "; ".join(e["dirujuk"][:2]) + "): belum disetujui")
        return None
    if e.get("_vn_pecah"):                  # NScripter dsb.: kelebihan baris pindah ke halaman berikutnya
        tl = vn_pecah_halaman(tl, *e["_vn_pecah"])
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
        # Unity: saringan kode hanya dijalankan saat Ekstrak/Terjemahkan (satu sumber, tanda kode_aset); Inject tidak
        # menyaring ulang dengan regex, sehingga kalimat yang lolos ke teks/ atau ditandai 'bukan kode' tidak ditolak.
        kode = e.get("kode_aset") or (engine != "UNITY" and alasan_kode(e, engine, pola))
        if tl.strip() and tl != e["original"] and not e.get("bukan_kode") and e.get("kind") != "lolos" and kode:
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


