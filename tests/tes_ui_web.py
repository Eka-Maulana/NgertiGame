"""Uji statis tampilan aplikasi (assets/web/index.html): tidak ada lagi dialog bawaan peramban (alert/confirm),
tombol yang hanya berisi ikon punya nama untuk pembaca layar, pencarian pengaturan terpasang, opsi lanjutan dimuat setelah Python siap, dan (bila node ada)
semua skrip di halaman sah sintaksnya.
Pakai: python tests/tes_ui_web.py <folder_kerja>"""
import os, re, sys, json, shutil, subprocess
R = os.path.abspath(sys.argv[1]); shutil.rmtree(R, ignore_errors=True); os.makedirs(R)
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(AKAR, "android", "app", "src", "main", "assets", "web", "index.html"), encoding="utf-8").read()
skrip = re.findall(r"<script(?![^>]*src)[^>]*>(.*?)</script>", html, re.S)
F_LANJUT = os.path.join(AKAR, "android", "app", "src", "main", "assets", "web", "lanjut.js")
lanjut = open(F_LANJUT, encoding="utf-8").read()
_RE_RINTIS = re.compile(r"^function (\w+)\(\.\.\.a\)\{return lanjut\(\)\.\1\(\.\.\.a\)\}$", re.M)
rintisan = _RE_RINTIS.findall("\n".join(skrip))
# bagian jarang dipakai ada di lanjut.js (dimuat saat pertama dibuka): diuji bersama isi halaman, rintisannya dibuang
kode = _RE_RINTIS.sub("", "\n;\n".join(skrip)) + "\n;\n" + lanjut
tanpa_komentar = re.sub(r"/\*.*?\*/", "", kode, flags=re.S)
asli = re.findall(r"(?<![\w.$])(alert|confirm|prompt)\(", tanpa_komentar)
assert not asli, f"masih ada dialog bawaan peramban: {asli}"
assert "function dialog(" in kode and "const tanya=" in kode and "const kabar=" in kode
assert 'id="dlg" role="alertdialog"' in html
assert "if(dlgTerbuka())" in kode, "tombol kembali Android harus menutup dialog"
print("  ok: alert/confirm diganti dialog bertema; tombol kembali menutupnya")
# WebView lama: color-mix(var()) membatalkan seluruh deklarasi walau ada cadangan di depannya (latar menu bawah pernah kosong)
luar = re.sub(r"@supports \(color:color-mix.*", "", html)
assert "color-mix(" not in luar, "color-mix hanya boleh di dalam @supports"
assert "nav#nav{background:var(--pn);" in html
print("  ok: latar menu bawah tetap ada di WebView lama")
assert 'if(y>48) bk.add("gulir");else if(y<3) bk.remove("gulir")' in html, "judul layar: dua batas guliran supaya tidak bergetar"
# Cek mutu: hasil Terjemahkan ulang tampil dulu (sebelum -> sesudah, termasuk yang tidak berubah), bisa dikembalikan
assert 'id="mUlang"' in kode and 'oct("mutu_ulang_tutup",[S.game])' in kode and 'oct("mutu_ulang_lama",[S.game,x.id])' in kode
api = open(os.path.join(AKAR, "android", "app", "src", "main", "python", "app_api.py"), encoding="utf-8").read()
assert '"mutu_ulang_tutup": mutu_ulang_tutup' in api and '"mutu_ulang_lama": mutu_ulang_lama' in api and 'h["ulang"]' in api
assert 'oct("poles_masalah",[S.game])' in kode and 'oct("poles_kembalikan",[S.game,ids])' in kode and 'if(p==="pb"){polesBermasalah();return}' in kode
assert '"poles_masalah": poles_masalah' in api and '"poles_kembalikan": poles_kembalikan' in api and 'h["poles_masalah"]' in api
print("  ok: Cek mutu menampilkan hasil Terjemahkan ulang sebelum daftar diperbarui")
# pindah tab tidak menunggu Python: daftar game & sampul dimuat di latar (dulu tab Game tertahan 1-2 detik di HP)
assert 'function keTab(t){S.tab=t;S.tumpuk=[];tampil(t);render(t);if(t==="tGame"&&Date.now()-(S.muatT||0)>3000) muatDataLatar(false)}' in kode
assert 'octLatar("daftar",[!!segar])' in kode and 'octLatar("sampul_banyak",[fs])' in kode and 'oct("sampul",' not in kode
assert '"daftar", "sampul", "sampul_banyak")' in api and "_DAFTAR" in api
print("  ok: pindah tab langsung bergeser; daftar game dan sampul dimuat di latar")
print("  ok: Cek mutu: Batalkan hasil poles yang bermasalah (daftar dulu, pilih, kembalikan)")
# "Apa yang baru": sekali setelah memperbarui ke rilis resmi, tidak di versi uji, bisa dibuka lagi dari Pengaturan
assert 'id="setBaru"' in html and '$("setBaru").onclick=bukaBaru' in kode
assert "function tampilBaru(" in kode and "/uji/i.test(v)" in kode and "[tampilOnb,tampilBaru,cekPembaruanOtomatis]" in kode
assert 'lsSet("baru_dilihat",BARU_ID)' in kode and "if(onbTerbuka())" in kode
print("  ok: panduan Apa yang baru (sekali, bukan versi uji, bisa dibuka lagi)")
# rilis 1.4.1: isi panduan untuk rilis ini (gabungan 1.4.0 + 1.4.1); peringatan sebelum Ambil teks/Terjemahkan di engine yang teksnya bercampur kode
versi = open(os.path.join(AKAR, "android", "VERSI"), encoding="utf-8").read().strip()
assert 'const BARU_ID="rilis-%s"' % versi in kode, "isi Apa yang baru harus diganti untuk rilis " + versi
assert 'j:"Unity, Unreal Engine, dan Godot: eksperimental"' in kode and "function eksCip(x)" in kode and "s.eksperimental?" in kode and "x.eksperimental?" in kode
assert '"eksperimental": d["engine"] in P.MESIN_EKSPERIMENTAL' in api and '"eksperimental": pr.engine in P.MESIN_EKSPERIMENTAL' in api
assert "async function peringatanSulit(s,p)" in kode and "if(!await peringatanSulit(s,p)) return;" in kode
assert '!s.perlu_cek||!["1","2","A"].includes(p)' in kode and 'lsSet("sulitOk:"+s.folder,true)' in kode
api = open(os.path.join(AKAR, "android", "app", "src", "main", "python", "app_api.py"), encoding="utf-8").read()
assert api.count("in P.SINTAKS_DIJAGA") == 2, "daftar game dan status game harus membawa perlu_cek"
print("  ok: panduan rilis 1.4.0 dan peringatan Unity dan sejenisnya (sekali per game, bisa dibatalkan)")

# tombol statis (HTML) yang tidak berisi teks harus punya aria-label
badan = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
tanpa_nama = []
for m in re.finditer(r"<button\b([^>]*)>(.*?)</button>", badan, re.S):
    atr, isi = m.group(1), m.group(2)
    teks = re.sub(r"<[^>]+>", "", isi).strip()
    if not teks and "aria-label" not in atr:
        tanpa_nama.append(m.group(0)[:120])
assert not tanpa_nama, tanpa_nama
# tombol ikon yang dibuat skrip: ik(...) saja tanpa teks harus diberi title/aria-label atau dinamai otomatis
assert "function namaiTombol(" in kode and "MutationObserver" in kode
dinamis = [m.group(0)[:140] for m in re.finditer(r"<button class=\"ib\"[^>]*>'\+ik\([^)]*\)\+'</button>", kode)
           if "aria-label" not in m.group(0) and "title=" not in m.group(0)]
assert not dinamis, dinamis
assert 'aria-hidden="true"' in kode.split("const ik=", 1)[1][:120], "ikon SVG harus disembunyikan dari pembaca layar"
print("  ok: tombol ikon punya nama untuk TalkBack")

assert 'id="setCari"' in html and "function siapCariSet(" in kode and 'id="setLompat"' in html
print("  ok: pencarian dan lompat kelompok di Pengaturan terpasang")

# fungsi yang memanggil Python (oct) tidak boleh dijalankan saat skrip dibaca: Python baru siap setelah cekSiap(),
# jadi panggilan itu gagal diam-diam (dulu: tombol pilihan di Pengaturan tidak terpilih dan tidak bisa diketuk)
def badan_fungsi(nama):
    m = re.search(r"\nfunction " + re.escape(nama) + r"\(", kode)
    if not m:
        return ""
    akhir = re.search(r"\n(?:function |\$\(|document\.|const |let )", kode[m.end():])
    return kode[m.end(): m.end() + (akhir.start() if akhir else 4000)]
terlalu_dini = [n for n in re.findall(r"^([A-Za-z_$][\w$]*)\(\);?\s*$", kode, re.M)
                if n != "cekSiap" and "oct(" in badan_fungsi(n)]
assert not terlalu_dini, f"dipanggil sebelum Python siap: {terlalu_dini}"
assert "muatSet" in badan_fungsi("rSet") and "isiSet(" in badan_fungsi("muatSet") and all(x in badan_fungsi("isiSet") for x in ("rLain", "rMesin", "muatOpsiLanjut")), \
    "opsi lanjutan harus dimuat saat tab Pengaturan dibuka"
print("  ok: pengaturan lanjutan (tombol pilihan & sakelar) dimuat saat tab Pengaturan dibuka, bukan saat skrip dibaca")

node = shutil.which("node")
if node:
    f = os.path.join(R, "halaman.js")
    open(f, "w", encoding="utf-8").write(kode)
    r = subprocess.run([node, "--check", f], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    uji = os.path.join(R, "norm.js")
    awal = kode.index("function normCari(")
    open(uji, "w", encoding="utf-8").write(kode[awal:kode.index("\n", awal)] + '\nconsole.log(normCari("Bungkus BÁRIS ÉDITOR"))')
    out = subprocess.run([node, uji], capture_output=True, text=True).stdout.strip()
    assert out == "bungkus baris editor", out
    print("  ok: sintaks skrip halaman sah (node --check)")
    # lanjut.js: sah sebagai skrip, dan setiap rintisan di index.html punya fungsi bernama sama di daftar ekspornya
    r = subprocess.run([node, "--check", F_LANJUT], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    uji = os.path.join(R, "lanjut_uji.js")
    open(uji, "w", encoding="utf-8").write("const o=eval(require('fs').readFileSync(process.argv[2],'utf8'));"
                                          "console.log(JSON.stringify(Object.keys(o).filter(k=>typeof o[k]==='function')))")
    r = subprocess.run([node, uji, F_LANJUT], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    ekspor = set(json.loads(r.stdout))
    assert rintisan and set(rintisan) <= ekspor, set(rintisan) - ekspor
    halaman = "\n".join(skrip)
    dobel = [n for n in ekspor if re.search(r"\nfunction " + n + r"\((?!\.\.\.a\)\{return lanjut)", halaman)]
    assert not dobel, f"fungsi ada di index.html dan lanjut.js sekaligus: {dobel}"
    assert 'OCT.aset("lanjut.js")' in halaman and "fun aset(nama: String)" in open(os.path.join(
        AKAR, "android", "app", "src", "main", "java", "com", "oneclick", "translate", "Jembatan.kt"), encoding="utf-8").read()
    assert '$("setLapor").onclick=bukaLapor' in halaman and 'template:"1_bug.yml"' in halaman and 'id="crashLapor"' in halaman
    templat = open(os.path.join(AKAR, ".github", "ISSUE_TEMPLATE", "1_bug.yml"), encoding="utf-8").read()
    for kolom in ("versi", "tempat", "game", "langkah", "log"):            # nama kolom yang diisi tautan Laporkan kendala
        assert re.search(r"\bid: " + kolom + r"\b", templat) and kolom + ":" in halaman, kolom
    assert '"Aplikasi Android"' in templat
    print("  ok: Laporkan kendala mengisi kolom formulir bug GitHub yang ada")
    print(f"  ok: lanjut.js sah; {len(rintisan)} rintisan di index.html cocok dengan fungsinya")
    # pembaruan: rilis yang lebih baru tapi APK-nya belum terlampir (build tag masih jalan) tidak boleh dilaporkan
    # sebagai "sudah versi terbaru" (dulu begitu, jadi pengguna 1.3.1 tidak tahu 1.3.2 sedang disiapkan)
    fungsi = "".join("function " + n + "(" + badan_fungsi(n) for n in ("nilaiVersi", "bandingVersi", "pilihAset", "nilaiRilis"))
    uji = os.path.join(R, "rilis.js")
    open(uji, "w", encoding="utf-8").write("const OCT={};\n" + fungsi + r"""
const apk=n=>({name:n,size:1,browser_download_url:"https://x/"+n});
const hasil={
 kosong:nilaiRilis({tag_name:"v1.3.2",assets:[]},"1.3.1","arm64-v8a"),
 lain:nilaiRilis({tag_name:"v1.3.2",assets:[apk("pembungkus.apk")]},"1.3.1","arm64-v8a"),
 siap:nilaiRilis({tag_name:"v1.3.2",assets:[apk("NgertiGame-1.3.2-arm32.apk"),apk("NgertiGame-1.3.2-arm64.apk")]},"1.3.1","arm64-v8a"),
 arm32:nilaiRilis({tag_name:"v1.3.2",assets:[apk("NgertiGame-1.3.2-arm32.apk"),apk("NgertiGame-1.3.2-arm64.apk")]},"1.3.1","armeabi-v7a"),
 sama:nilaiRilis({tag_name:"v1.3.1",assets:[]},"1.3.1","arm64-v8a"),
 uji:nilaiRilis({tag_name:"v1.3.2",assets:[apk("NgertiGame-1.3.2-arm64.apk")]},"1.3.2-uji.5","arm64-v8a")};
console.log(JSON.stringify(Object.fromEntries(Object.entries(hasil).map(([k,v])=>[k,[v.baru,v.tungguApk,v.aset&&v.aset.name]]))));
""")
    r = subprocess.run([node, uji], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    import json
    h = json.loads(r.stdout)
    assert h["kosong"] == [False, True, None], h
    assert h["lain"] == [False, True, None], h
    assert h["siap"] == [True, False, "NgertiGame-1.3.2-arm64.apk"], h
    assert h["arm32"] == [True, False, "NgertiGame-1.3.2-arm32.apk"], h
    assert h["sama"][:2] == [False, False] and h["uji"][:2] == [False, False], h
    assert "u.tungguApk" in kode and "UPD.tungguApk) cekPembaruan(true)" in kode
    print("  ok: rilis baru yang APK-nya belum siap ditampilkan sebagai 'sedang disiapkan', bukan 'sudah versi terbaru'")
# editor gambar per folder: Cek & edit memuat folder yang dipilih, ada pilihan folder, pilihan baru tidak mencampur
for k in ('octLatar("gbr_daftar",[g.game,g.lihat||null])', "function gbPilihFolder", "x.dipindai<x.jumlah))",
          'oct("gbr_pilih",[g.game,pil])}catch(e){}g.langkah=3'):
    assert k in html or k in lanjut, k
print("  ok: editor gambar: satu folder tampil, folder lain lewat pilihan folder, folder yang selesai tidak ikut tercentang")
for k in ("data-brs=", "function gbLihatTanpa", 'id="gbTanpa"', 'data-gab=', 'data-pis=', '"gbr_gabung"', '"gbr_pisah"', "function gbGaya", "data-wh=", "data-lt=", "data-uk=", "function gbPindaiUlangFolder", 'id="gbUlangF"', 'id="gbUlangP"'):
    assert k in html or k in lanjut, k
print("  ok: editor gambar: warna huruf, warna latar, ukuran huruf, pindai ulang folder")
# Istilah & ringkasan: pilih beberapa / pilih semua, lalu kunci label, kunci utuh, atau hapus sekaligus
for k in ('id="iPilih"', "Pilih beberapa", 'id="iSemua"', "Pilih semua (", 'id="iKunciB"', "function lembarKunci",
          'id="iHapusB"', "S.istMode", 'id="tPilih"', 'id="tKunci"', '"istilah_kunci",[folder,xs,j,asli]', "Kunci utuh"):
    assert k in html or k in lanjut, k
print("  ok: istilah & profil tokoh: pilih beberapa / pilih semua, kunci label, kunci utuh, atau hapus sekaligus")
# log proses ringkas (rincian disembunyikan, tombol Lihat log lengkap) + bahasa asal menyalakan penyaringan
for k in ('id="kLengkap"', "Lihat log lengkap", "function barisRinci", "LOG_RINCI", "baris rincian disembunyikan"):
    assert k in html or k in lanjut, k
assert 'P.SET["saring_bahasa"] = P.SET["bahasa_sumber"] != "otomatis"' in api
print("  ok: log proses ringkas dengan Lihat log lengkap; memilih bahasa asal menyaring bahasa lain")
for k in ('id="hapusDeepl"', 'id="hapusGkey"', "function hapusKeyMesin", "hapus_key:k"):
    assert k in html or k in lanjut, k
print("  ok: tombol Hapus key DeepL / Google Cloud")
# Asisten perbaikan: ikon mengambang + gelembung + panel rincian (lanjut.js) + pengaturan; data lewat octLatar, tanpa polling
for k in ('id="asIkon"', 'id="asGel"', "function asMuat", "function asLukis", "function asBuka", "function asGelembung",
          'octLatar("asisten_daftar",[])', 'octLatar("asisten_baca",[ids])', "setPointerCapture", 'lsSet("asPos"',
          'data-olp="asisten_mode"', 'data-olp="asisten_ikon"', 'id="setAsisten"', 'id="setAsistenBuka"',
          "function asPanel(...a){return lanjut().asPanel(...a)}", "setTimeout(asMuat,1200)", "setTimeout(asMuat,400)"):
    assert k in html, k
for k in ("function asPanel()", '"asisten_hapus",[k.id]', '"asisten_resep_batal",[k.folder]',
          'jalankan("asisten_resep",[k.folder,x.kode],"Asisten: "+x.judul)', "jalankan(l.jenis,l.arg,l.judul)",
          "bukaLapor({folder:k.folder,teks})", 'data-aso="', "k.rinci", "Catatan proses", "Kembali ke cara bawaan", "Lanjut dari tahap ini",
          "Asisten bekerja otomatis untuk semua engine", "x.aksi?'Jalankan: ':'Coba: '"):
    assert k in lanjut, k
assert "({asPanel," in lanjut
for k in ('id="pAsisten"', 'id="wgAs"', "function asDiProses", "function asDiGame", "function asRingkasHtml"):
    assert k in html, k
assert 'a==="atur"' not in lanjut, "pengaturan asisten ada di panelnya sendiri, tidak melempar ke tab Pengaturan"
# tab Periksa dikelompokkan: setiap fitur "periksa" harus tercantum tepat sekali
fit = re.findall(r'\{id:"(\w+)",g:"periksa"', html)
sub = re.findall(r'"(\w+)"', re.search(r"const SUB_P=(.*?);\n", html, re.S).group(1).replace("Baca & betulkan", "").replace("Rapikan dengan AI", "")
                 .replace("Nama, istilah & cerita", "").replace("Pengambilan teks", ""))
assert sorted(fit) == sorted(sub), (sorted(fit), sorted(sub))
assert not re.search(r"setInterval\([^)]*as[A-Z]", html + lanjut), "asisten tidak boleh polling"
assert 'oct("asisten_daftar"' not in html + lanjut, "asisten_daftar harus lewat octLatar (UI tidak macet)"
print("  ok: asisten perbaikan: ikon mengambang (geser, tempel pinggir, tekan lama sembunyi), gelembung, panel, pengaturan; tanpa polling")
# proses game ini sedang berjalan: tombol tahap membuka layar proses, bukan memulai/mengantrekan lagi
assert "a&&a.berjalan" in html and "lhp.onclick=bukaProses" in html
# tabel peringkat AI pengecek: tombol Uji per model + Uji semua yang belum (konfirmasi jumlah permintaan, bisa dihentikan)
assert "statusKey(pakai[i],jenis)" in html and '" model habis"' in html      # key yang satu modelnya habis bukan "key habis"
assert "Sematkan" not in html and "Tambahkan ke QC" in html and "Keluarkan dari QC" in html
for k in ("data-uji=", "data-ujis=", 'jalankan("uji_pengecek",[folder,daftar]', 'class="pgB', "(1 per model"):
    assert k in html, k
print("  ok: peringkat AI pengecek: tombol Uji dan Uji semua yang belum")
print("LULUS")
