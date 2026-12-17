# Bagian dari penerjemah.py (proyek). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# CADANGAN FILE ASLI
# ==========================================================
class Proyek:
    def __init__(self, folder):
        self.folder = os.path.abspath(folder)     # folder game (absolut)
        self.nama = os.path.basename(folder.rstrip("/\\"))
        self.kerja = os.path.join(KERJA, aman_nama(self.nama))
        self.asli = os.path.join(ASLI, aman_nama(self.nama))
        self.file_json = os.path.join(self.kerja, "translate.json")
        self.file_glos = os.path.join(self.kerja, "glosarium.txt")
        self.file_periksa = os.path.join(self.kerja, "periksa.txt")
        self.dir_teks = os.path.join(self.kerja, "teks")                       # satu file per bagian
        self.file_indeks = os.path.join(self.dir_teks, "00_indeks.json")
        self.file_tinjau = os.path.join(self.dir_teks, *REL_TINJAU.split("/"))
        self.dir_riwayat = os.path.join(self.kerja, "riwayat")
        self._cache_teks = {}
        os.makedirs(self.kerja, exist_ok=True)
        lama = os.path.join(self.kerja, "tinjau.json")                          # migrasi tinjau.json versi lama
        if os.path.exists(lama) and not os.path.exists(self.file_tinjau):
            os.makedirs(os.path.dirname(self.file_tinjau), exist_ok=True)
            shutil.move(lama, self.file_tinjau)

    def rel(self, path):
        """Nama relatif terhadap folder isi game (dipakai sebagai nama 'file' di translate.json)."""
        return os.path.relpath(path, getattr(self, "root", self.folder)).replace("\\", "/")

    def _dest(self, path):
        ap = os.path.abspath(path)
        if ap.startswith(self.folder + os.sep):
            return os.path.join(self.asli, os.path.relpath(ap, self.folder))
        return os.path.join(self.asli, "_paket", os.path.relpath(ap, os.path.join(self.kerja, "paket")))

    def cadangkan(self, path):
        """Salin file ke _asli/ sekali saja. Mengembalikan path salinan asli (sumber yang selalu bersih)."""
        dest = self._dest(path)
        if not os.path.exists(dest) and os.path.exists(path):
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            sementara = dest + ".sementara"          # dibatalkan di tengah jalan: cadangan setengah jadi tidak dianggap asli
            shutil.copy2(path, sementara)
            os.replace(sementara, dest)
        return dest if os.path.exists(dest) else path

    def catat_baru(self, path):
        """Catat file BARU yang kita buat di folder game (akan dihapus saat Pulihkan)."""
        f = os.path.join(self.kerja, "_dibuat.json")
        daftar = baca_json(f) if os.path.exists(f) else []
        rel = os.path.relpath(os.path.abspath(path), self.folder)
        if rel not in daftar:
            daftar.append(rel)
            simpan_json(f, daftar)

    def daftar_dibuat(self):
        f = os.path.join(self.kerja, "_dibuat.json")
        return [os.path.join(self.folder, r) for r in baca_json(f)] if os.path.exists(f) else []

    def hapus_buatan(self):
        n = 0
        for p in self.daftar_dibuat():
            for q in (p, p + "c"):     # .rpy juga menghasilkan .rpyc saat game dijalankan
                if os.path.isfile(q):
                    os.remove(q)
                    n += 1
        f = os.path.join(self.kerja, "_dibuat.json")
        if os.path.exists(f):
            os.remove(f)
        return n

    def pulihkan_semua(self):
        n = 0
        n += self.hapus_buatan()
        if not os.path.isdir(self.asli):
            return n
        for r, _, fs in os.walk(self.asli):
            for f in fs:
                src = os.path.join(r, f)
                rel = os.path.relpath(src, self.asli)
                if rel.split(os.sep)[0] == "_paket":
                    dst = os.path.join(self.kerja, "paket", os.path.relpath(rel, "_paket"))
                else:
                    dst = os.path.join(self.folder, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                n += 1
        return n


