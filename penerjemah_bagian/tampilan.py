# Bagian dari penerjemah.py (tampilan). Jangan diimpor sendiri: penerjemah.py menjalankan semua berkas
# di folder ini berurutan (lihat BAGIAN di penerjemah.py) di satu namespace, jadi nama dari bagian
# sebelumnya langsung bisa dipakai.
# ==========================================================
# TAMPILAN: progress bar, kotak ringkasan, penanda tahap
# ==========================================================
class _Tampilan:
    """Bar langsung 1 baris di terminal (Termux); di non-terminal otomatis jadi baris log per 10%."""

    def __init__(self):
        self.kunci = threading.RLock()
        self.tty = sys.stdout.isatty()
        enc = (getattr(sys.stdout, "encoding", "") or "").lower()
        self.unicode = "utf" in enc and not os.environ.get("PENERJEMAH_ASCII")
        self.warna = self.tty and not os.environ.get("NO_COLOR")
        self.bar = None
        self._ada_bar = False

    def c(self, kode, teks):
        return f"\033[{kode}m{teks}\033[0m" if self.warna else teks

    def lebar(self):
        return max(30, shutil.get_terminal_size((70, 24)).columns)

    def _hapus(self):
        if self.tty and self._ada_bar:
            sys.stdout.write("\r\033[2K")
            self._ada_bar = False

    def info(self, pesan):
        """Cetak pesan tanpa merusak bar (aman dipanggil dari thread pekerja)."""
        with self.kunci:
            self._hapus()
            print(pesan)
            sys.stdout.flush()
            if self.bar:
                self.bar.gambar(paksa=True)

    def tahap(self, no, total, nama):
        g = "━" if self.unicode else "="
        print("\n" + self.c("1;36", f"{g * 3} Tahap {no}/{total}: {nama} " + g * max(3, self.lebar() - len(nama) - 18)))

    def langkah(self, nama):
        """Judul langkah lanjutan (di aplikasi: satu baris di daftar langkah layar proses)."""
        print(f"\n■ {nama}")

    def kotak(self, judul, baris):
        u = self.unicode
        tl, tr, bl, br, h, v = ("╭", "╮", "╰", "╯", "─", "│") if u else ("+", "+", "+", "+", "-", "|")
        maks = self.lebar() - 4
        isi = []
        for b in baris:
            ind = " " * ((b.index(": ") + 2) if ": " in b[:18] else 2)
            isi.extend(textwrap.wrap(b, maks, subsequent_indent=ind, break_long_words=True) or [""])
        w = max([len(x) for x in isi] + [len(judul) + 2, 24])
        print(self.c("36", f"{tl}{h} {judul} {h * (w - len(judul) - 1)}{tr}"))
        for x in isi:
            print(self.c("36", v) + " " + x.ljust(w) + " " + self.c("36", v))
        print(self.c("36", f"{bl}{h * (w + 2)}{br}"))

    @staticmethod
    def _lw(s):
        return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)

    def bar_teks(self, persen, sel=12):
        n = int(sel * persen / 100)
        a, b = ("█", "░") if self.unicode else ("#", "-")
        return a * n + b * (sel - n)

    def menu(self, judul, bagian, status=None, sorot=None, kaki=None):
        """Menu berkotak. bagian = [(judul|None, [(kunci, teks[, gaya])])]; gaya: '' | 'bahaya'.
        status = baris info di atas; sorot = kunci langkah yang disarankan; kaki = baris petunjuk di bawah."""
        u = self.unicode
        tl, tr, bl, br, h, v, kl, kr = ("╭", "╮", "╰", "╯", "─", "│", "├", "┤") if u else ("+",) * 2 + ("+",) * 2 + ("-", "|", "+", "+")
        maks = min(self.lebar() - 4, 62)
        baris = []     # (polos, berwarna)

        def tambah(polos, warna=None):
            baris.append((polos, warna if warna is not None else polos))

        def garis():
            baris.append(None)

        for s in (status or []):
            for x in textwrap.wrap(s, maks, subsequent_indent="  ") or [""]:
                tambah(x)
        if status:
            garis()
        for bi, (hj, items) in enumerate(bagian):
            if hj:
                tambah(hj.upper(), self.c("1;36", hj.upper()))
            for it in items:
                kunci, teks = it[0], it[1]
                gaya = it[2] if len(it) > 2 else ""
                ket = it[3] if len(it) > 3 else ""
                tanda = ("▶" if u else ">") if kunci == sorot else " "
                awal = f"{tanda}{kunci:>3}  "
                ck = self.c("1;32" if kunci == sorot else "31" if gaya == "bahaya" else "1;33", f"{kunci:>3}")
                pecah = textwrap.wrap(teks, max(10, maks - len(awal))) or [""]
                for k, x in enumerate(pecah):
                    if k == 0:
                        tambah(awal + x, self.c("1;32", tanda) + ck + "  " + x)
                    else:
                        tambah(" " * len(awal) + x)
                for x in textwrap.wrap(ket, max(10, maks - len(awal))) if ket else []:
                    tambah(" " * len(awal) + x, " " * len(awal) + self.c("2", x))
        if kaki:
            garis()
            for x in textwrap.wrap(kaki, maks):
                tambah(x, self.c("2", x))
        w = max([self._lw(p[0]) for p in baris if p] + [self._lw(judul) + 2, 28])
        print(self.c("36", f"{tl}{h} ") + self.c("1", judul) + self.c("36", f" {h * max(1, w - self._lw(judul) - 1)}{tr}"))
        for b in baris:
            if b is None:
                print(self.c("36", kl + h * (w + 2) + kr))
            else:
                print(self.c("36", v) + " " + b[1] + " " * (w - self._lw(b[0])) + " " + self.c("36", v))
        print(self.c("36", f"{bl}{h * (w + 2)}{br}"))


UI = _Tampilan()


def fmt_waktu(detik):
    detik = int(max(0, detik))
    j, sisa = divmod(detik, 3600)
    m, s = divmod(sisa, 60)
    return f"{j}:{m:02d}:{s:02d}" if j else f"{m:02d}:{s:02d}"


class Progres:
    def __init__(self, judul, total_batch, total_teks):
        self.judul = judul
        self.tb, self.tt = max(1, total_batch), max(1, total_teks)
        self.sb = self.st = self.terlewat = self.gagal = 0
        self.dasar = 0                # bagian dari st yang sudah selesai sebelum proses ini (melanjutkan): tidak dihitung laju
        self.mulai_t = time.time()
        self.model = Counter()
        self._putar = 0
        self._persen_cetak = -1
        self.satuan, self.satuan_batch, self.ket = "teks", "batch", ""   # label angka & keterangan (mis. pengecek aktif)

    def mulai(self):
        UI.bar = self
        self.gambar(paksa=True)

    def tambah(self, ok=0, miss=0, label=None, gagal=False):
        with UI.kunci:
            self.sb += 1
            self.st += ok
            self.terlewat += miss
            if gagal:
                self.gagal += 1
            if label and label != "-":
                self.model[label.split("#")[0]] += ok
            self.gambar(paksa=True)

    @property
    def persen(self):
        return min(100, int(100 * (self.st + self.terlewat) / self.tt))

    def eta(self):
        selesai = self.st + self.terlewat
        baru, dur = selesai - self.dasar, time.time() - self.mulai_t
        if baru < 1 or dur < 3:
            return None
        return (self.tt - selesai) / (baru / dur)

    def gambar(self, paksa=False):
        with UI.kunci:
            p = self.persen
            if not UI.tty:                      # log biasa: tiap 10% saja
                if p // 10 != self._persen_cetak // 10 or p == 100:
                    if p != self._persen_cetak:
                        print(f"{self.judul}: {p}% ({self.st + self.terlewat}/{self.tt} {self.satuan}, "
                              f"{self.sb}/{self.tb} {self.satuan_batch})" + (f" · {self.ket}" if self.ket else ""))
                self._persen_cetak = p
                return
            self._putar = (self._putar + 1) % 4
            spin = "|/-\\"[self._putar] if not UI.unicode else "⠋⠙⠹⠸"[self._putar]
            e = self.eta()
            bagian = {
                "pct": f"{p}%", "batch": f"{self.sb}/{self.tb} {self.satuan_batch}",
                "teks": f"{self.st + self.terlewat}/{self.tt} {self.satuan}",
                "waktu": f"⏱ {fmt_waktu(time.time() - self.mulai_t)}" if UI.unicode else fmt_waktu(time.time() - self.mulai_t),
                "sisa": f"sisa ~{fmt_waktu(e)}" if e is not None else "sisa ~--:--",
                "warn": f"⚠ {self.terlewat}" if (self.terlewat or self.gagal) else None,
            }
            urut = ["pct", "batch", "teks", "waktu", "sisa", "warn"]
            buang = ["teks", "batch", "waktu"]          # dibuang berurutan bila layar sempit
            lebar = UI.lebar() - 1
            kepala = f"{spin} {self.judul} "
            while True:
                sisa_teks = " · ".join(bagian[k] for k in urut if bagian.get(k))
                if len(kepala) + 10 + 1 + len(sisa_teks) <= lebar:
                    break
                if buang:
                    bagian[buang.pop(0)] = None
                elif kepala != f"{spin} ":
                    kepala = f"{spin} "
                else:
                    break
            panjang = max(6, min(30, lebar - len(kepala) - len(sisa_teks) - 1))
            isi = int(panjang * p / 100)
            bar = ("█" * isi + "░" * (panjang - isi)) if UI.unicode else ("#" * isi + "." * (panjang - isi))
            baris = kepala + UI.c("32", bar) + " " + sisa_teks
            if UI.warna:
                sys.stdout.write("\r\033[2K" + baris)
            else:
                sys.stdout.write("\r" + baris.ljust(lebar)[:lebar])
            sys.stdout.flush()
            UI._ada_bar = True

    def selesai(self):
        with UI.kunci:
            if UI.tty:
                self.gambar(paksa=True)
                sys.stdout.write("\n")
                UI._ada_bar = False
            UI.bar = None


class ProgresKompres(Progres):
    """Persen & sisa waktu menurut beratnya pekerjaan, bukan jumlah file (ribuan file kecil dilewati seketika)."""
    tunggu = ""                       # alasan sedang berhenti sebentar; didahulukan dari keterangan biasa

    def __init__(self, n, bobot):
        super().__init__("Kompres", n, n)
        self.satuan = self.satuan_batch = "file"
        self.bobot, self.beres, self.jeda, self.cetak_t = max(bobot, 0.001), 0.0, 0.0, 0.0

    @property
    def ket(self):
        return self.tunggu or self._ket

    @ket.setter
    def ket(self, v):
        self._ket = v

    @property
    def persen(self):
        return 100 if self.st >= self.tt else min(99, int(100 * self.beres / self.bobot))

    def eta(self):
        dur = time.time() - self.mulai_t - self.jeda
        return None if self.beres <= 0 or dur < 5 or self.tunggu else max(0.0, self.bobot - self.beres) * dur / self.beres

    def maju(self, bobot=0.0, ket=None):
        self.st += 1
        self.sb += 1
        self.beres += bobot
        if ket is not None:
            self.ket = ket
        if time.time() - self.cetak_t >= 0.5 or self.st >= self.tt:
            self.cetak_t = time.time()
            self.gambar()
