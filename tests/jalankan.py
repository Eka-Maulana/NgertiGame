"""Uji regresi: buat game sampel sintetis lalu jalankan alur ekstrak -> inject untuk semua engine.
Pakai: python tests/jalankan.py [folder_kerja]"""
import os, sys, subprocess, tempfile
D = os.path.dirname(os.path.abspath(__file__))
kerja = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="oct_uji_")
os.makedirs(kerja, exist_ok=True)
def jalan(skrip, folder=None):
    r = subprocess.run([sys.executable, os.path.join(D, skrip), folder or kerja], capture_output=True, text=True,
                       stdin=subprocess.DEVNULL)   # uji tidak boleh menunggu masukan keyboard (input() langsung EOF)
    out = r.stdout + r.stderr
    print(out[-20000:])
    return r.returncode, out
kode, out = jalan("buat_sampel.py")
if kode: sys.exit("GAGAL: pembuatan sampel")
n_game = sum(1 for d in os.listdir(kerja) if os.path.isdir(os.path.join(kerja, d)) and not d.startswith("_"))
kode, out = jalan("uji.py")
n_det = out.count("deteksi:")
salah = []
if kode: salah.append("kode keluar %d" % kode)
if "Traceback" in out: salah.append("ada Traceback")
if n_det != n_game: salah.append("deteksi %d dari %d game" % (n_det, n_game))
print("\n== Ringkasan: %d game, %d terdeteksi ==" % (n_game, n_det))
if salah: sys.exit("GAGAL: " + "; ".join(salah))
kerja2 = os.path.join(kerja, "_mutu")
if jalan("buat_sampel.py", kerja2)[0] or jalan("tes_mutu.py", kerja2)[0]:
    sys.exit("GAGAL: tes_mutu")
kerja3 = os.path.join(kerja, "_ai")
if jalan("buat_sampel.py", kerja3)[0] or jalan("tes_ai.py", kerja3)[0]:
    sys.exit("GAGAL: tes_ai")
kerja4 = os.path.join(kerja, "_paragraf")
if jalan("buat_sampel.py", kerja4)[0] or jalan("tes_paragraf.py", kerja4)[0]:
    sys.exit("GAGAL: tes_paragraf")
if jalan("tes_gambar.py", os.path.join(kerja, "_gambar"))[0]:
    sys.exit("GAGAL: tes_gambar")
if jalan("tes_jelajah.py", os.path.join(kerja, "_jelajah"))[0]:
    sys.exit("GAGAL: tes_jelajah")
if jalan("tes_lanjut.py", os.path.join(kerja, "_lanjut"))[0]:
    sys.exit("GAGAL: tes_lanjut")
if jalan("tes_editor.py", os.path.join(kerja, "_editor"))[0]:
    sys.exit("GAGAL: tes_editor")
if jalan("tes_mutu_alur.py", os.path.join(kerja, "_mutu_alur"))[0]:
    sys.exit("GAGAL: tes_mutu_alur")
if jalan("tes_plugin.py", os.path.join(kerja, "_plugin_uji"))[0]:
    sys.exit("GAGAL: tes_plugin")
if jalan("tes_porting.py", os.path.join(kerja, "_porting"))[0]:
    sys.exit("GAGAL: tes_porting")
if jalan("tes_menu_ringan.py", os.path.join(kerja, "_menu"))[0]:
    sys.exit("GAGAL: tes_menu_ringan")
if jalan("tes_apk_stabil.py", os.path.join(kerja, "_apk_stabil"))[0]:
    sys.exit("GAGAL: tes_apk_stabil")
if jalan("tes_kompres.py", os.path.join(kerja, "_kompres"))[0]:
    sys.exit("GAGAL: tes_kompres")
if jalan("tes_kurung_sudut.py", os.path.join(kerja, "_kurung_sudut"))[0]:
    sys.exit("GAGAL: tes_kurung_sudut")
if jalan("tes_porting_asli.py", os.path.join(kerja, "_porting_asli"))[0]:
    sys.exit("GAGAL: tes_porting_asli")
if jalan("tes_godot_pck_tambahan.py", os.path.join(kerja, "_godot_pck"))[0]:
    sys.exit("GAGAL: tes_godot_pck_tambahan")
if jalan("tes_gambar_besar.py", os.path.join(kerja, "_gambar_besar"))[0]:
    sys.exit("GAGAL: tes_gambar_besar")
if jalan("tes_sentuh_rpgm.py", os.path.join(kerja, "_sentuh"))[0]:
    sys.exit("GAGAL: tes_sentuh_rpgm")
if jalan("tes_lang_csv.py", os.path.join(kerja, "_lang_csv"))[0]:
    sys.exit("GAGAL: tes_lang_csv")
if jalan("tes_pesan_tempur.py", os.path.join(kerja, "_pesan_tempur"))[0]:
    sys.exit("GAGAL: tes_pesan_tempur")
if jalan("tes_bahasa_campur.py", os.path.join(kerja, "_bahasa_campur"))[0]:
    sys.exit("GAGAL: tes_bahasa_campur")
if jalan("tes_inti_vn.py", os.path.join(kerja, "_inti_vn"))[0]:
    sys.exit("GAGAL: tes_inti_vn")
if jalan("tes_renpy.py", os.path.join(kerja, "_renpy"))[0]:
    sys.exit("GAGAL: tes_renpy")
if jalan("tes_bungkus_vn.py", os.path.join(kerja, "_bungkus_vn"))[0]:
    sys.exit("GAGAL: tes_bungkus_vn")
if jalan("tes_simpan_jurnal.py", os.path.join(kerja, "_simpan_jurnal"))[0]:
    sys.exit("GAGAL: tes_simpan_jurnal")
if jalan("tes_mv_wordwrap.py", os.path.join(kerja, "_mv_wordwrap"))[0]:
    sys.exit("GAGAL: tes_mv_wordwrap")
if jalan("tes_pratinjau_editor.py", os.path.join(kerja, "_pratinjau_editor"))[0]:
    sys.exit("GAGAL: tes_pratinjau_editor")
if jalan("tes_penanda_editor.py", os.path.join(kerja, "_penanda_editor"))[0]:
    sys.exit("GAGAL: tes_penanda_editor")
if jalan("tes_pad_engine.py", os.path.join(kerja, "_pad_engine"))[0]:
    sys.exit("GAGAL: tes_pad_engine")
if jalan("tes_inti_js.py", os.path.join(kerja, "_inti_js"))[0]:
    sys.exit("GAGAL: tes_inti_js")
if jalan("tes_asisten_rpgm.py", os.path.join(kerja, "_asisten_rpgm"))[0]:
    sys.exit("GAGAL: tes_asisten_rpgm")
if jalan("tes_asisten_mesin_lain.py", os.path.join(kerja, "_asisten_lain"))[0]:
    sys.exit("GAGAL: tes_asisten_mesin_lain")
if jalan("tes_baris_nama.py", os.path.join(kerja, "_baris_nama"))[0]:
    sys.exit("GAGAL: tes_baris_nama")
if jalan("tes_nama_mesin_lain.py", os.path.join(kerja, "_nama_mesin_lain"))[0]:
    sys.exit("GAGAL: tes_nama_mesin_lain")
if jalan("sim_nama_mesin.py", os.path.join(kerja, "_sim_nama"))[0]:
    sys.exit("GAGAL: sim_nama_mesin")
if jalan("tes_js_plugin.py", os.path.join(kerja, "_js_plugin"))[0]:
    sys.exit("GAGAL: tes_js_plugin")
if jalan("tes_penanda_plugin.py", os.path.join(kerja, "_penanda_plugin"))[0]:
    sys.exit("GAGAL: tes_penanda_plugin")
if jalan("tes_perilaku_rpgm.py", os.path.join(kerja, "_perilaku_rpgm"))[0]:
    sys.exit("GAGAL: tes_perilaku_rpgm")
if jalan("tes_perilaku_rgss.py", os.path.join(kerja, "_perilaku_rgss"))[0]:
    sys.exit("GAGAL: tes_perilaku_rgss")
if jalan("tes_ui_web.py", os.path.join(kerja, "_ui_web"))[0]:
    sys.exit("GAGAL: tes_ui_web")
if jalan("tes_folder_game.py", os.path.join(kerja, "_folder_game"))[0]:
    sys.exit("GAGAL: tes_folder_game")
if jalan("tes_asisten.py", os.path.join(kerja, "_asisten"))[0]:
    sys.exit("GAGAL: tes_asisten")
if jalan("tes_laporan_kunci.py", os.path.join(kerja, "_laporan_kunci"))[0]:
    sys.exit("GAGAL: tes_laporan_kunci")
if jalan("tes_kemas_apk.py", os.path.join(kerja, "_kemas_apk"))[0]:
    sys.exit("GAGAL: tes_kemas_apk")
if jalan("tes_kemas_tanpa_inject.py", os.path.join(kerja, "_kemas_tanpa_inject"))[0]:
    sys.exit("GAGAL: tes_kemas_tanpa_inject")
if jalan("tes_ekstraksi_lain.py", os.path.join(kerja, "_ekstraksi_lain"))[0]:
    sys.exit("GAGAL: tes_ekstraksi_lain")
if jalan("tes_vn_rusak.py", os.path.join(kerja, "_vn_rusak"))[0]:
    sys.exit("GAGAL: tes_vn_rusak")
if jalan("tes_asisten_engine.py", os.path.join(kerja, "_asisten_engine"))[0]:
    sys.exit("GAGAL: tes_asisten_engine")
if jalan("tes_kotak_umum.py", os.path.join(kerja, "_kotak_umum"))[0]:
    sys.exit("GAGAL: tes_kotak_umum")
if jalan("tes_unity_kode.py", os.path.join(kerja, "_unity_kode"))[0]:
    sys.exit("GAGAL: tes_unity_kode")
if jalan("tes_unity_slot.py", os.path.join(kerja, "_unity_slot"))[0]:
    sys.exit("GAGAL: tes_unity_slot")
if jalan("tes_lz4_unity.py", os.path.join(kerja, "_lz4_unity"))[0]:
    sys.exit("GAGAL: tes_lz4_unity")
if jalan("tes_inject_diam.py", os.path.join(kerja, "_inject_diam"))[0]:
    sys.exit("GAGAL: tes_inject_diam")
if jalan("tes_rgss_tanpa_ruby.py", os.path.join(kerja, "_rgss_tanpa_ruby"))[0]:
    sys.exit("GAGAL: tes_rgss_tanpa_ruby")
if jalan("tes_templat_renpy.py", os.path.join(kerja, "_templat_renpy"))[0]:
    sys.exit("GAGAL: tes_templat_renpy")
if jalan("tes_kirim_log.py", os.path.join(kerja, "_kirim_log"))[0]:
    sys.exit("GAGAL: tes_kirim_log")
if jalan("tes_teks_jelas.py", os.path.join(kerja, "_teks_jelas"))[0]:
    sys.exit("GAGAL: tes_teks_jelas")
if jalan("tes_kode_aset.py", os.path.join(kerja, "_kode_aset"))[0]:
    sys.exit("GAGAL: tes_kode_aset")
if jalan("tes_saring_engine.py", os.path.join(kerja, "_saring_engine"))[0]:
    sys.exit("GAGAL: tes_saring_engine")
if jalan("tes_ringkasan.py", os.path.join(kerja, "_ringkasan"))[0]:
    sys.exit("GAGAL: tes_ringkasan")
if jalan("tes_belajar.py", os.path.join(kerja, "_belajar"))[0]:
    sys.exit("GAGAL: tes_belajar")
if jalan("tes_bahasa_sumber.py", os.path.join(kerja, "_bahasa_sumber"))[0]:
    sys.exit("GAGAL: tes_bahasa_sumber")
if jalan("tes_pencari_kunci.py", os.path.join(kerja, "_pencari_kunci"))[0]:
    sys.exit("GAGAL: tes_pencari_kunci")
for _t in ("tes_ukuran_sama", "tes_jaga_otomatis", "tes_pemulih_macet", "tes_bahasa_ketat", "tes_kiri_xor_per_file"):
    if jalan(_t + ".py", os.path.join(kerja, "_" + _t))[0]:
        sys.exit("GAGAL: " + _t)
if jalan("tes_kata_kode.py", os.path.join(kerja, "_kata_kode"))[0]:
    sys.exit("GAGAL: tes_kata_kode")
if jalan("tes_unity_kumpulan.py", os.path.join(kerja, "_unity_kumpulan"))[0]:
    sys.exit("GAGAL: tes_unity_kumpulan")
if jalan("tes_unity_jenis.py", os.path.join(kerja, "_unity_jenis"))[0]:
    sys.exit("GAGAL: tes_unity_jenis")
if jalan("tes_ai_pilah.py", os.path.join(kerja, "_ai_pilah"))[0]:
    sys.exit("GAGAL: tes_ai_pilah")
if jalan("tes_baca_menyeluruh.py", os.path.join(kerja, "_baca_menyeluruh"))[0]:
    sys.exit("GAGAL: tes_baca_menyeluruh")
if jalan("tes_alat_berkas.py", os.path.join(kerja, "_alat_berkas"))[0]:
    sys.exit("GAGAL: tes_alat_berkas")
if jalan("tes_layar_kosong.py", os.path.join(kerja, "_layar_kosong"))[0]:
    sys.exit("GAGAL: tes_layar_kosong")
if jalan("tes_kirikiri_kag.py", os.path.join(kerja, "_kirikiri_kag"))[0]:
    sys.exit("GAGAL: tes_kirikiri_kag")
if jalan("tes_cek_kualitas.py", os.path.join(kerja, "_cek_kualitas"))[0]:
    sys.exit("GAGAL: tes_cek_kualitas")
if jalan("tes_cek_lanjut.py", os.path.join(kerja, "_cek_lanjut"))[0]:
    sys.exit("GAGAL: tes_cek_lanjut")
if jalan("tes_daftar_model.py", os.path.join(kerja, "_daftar_model"))[0]:
    sys.exit("GAGAL: tes_daftar_model")
if jalan("tes_jeda_pulih.py", os.path.join(kerja, "_jeda_pulih"))[0]:
    sys.exit("GAGAL: tes_jeda_pulih")
if jalan("tes_poles.py", os.path.join(kerja, "_poles"))[0]:
    sys.exit("GAGAL: tes_poles")
if jalan("tes_terhenti.py", os.path.join(kerja, "_terhenti"))[0]:
    sys.exit("GAGAL: tes_terhenti")
if jalan("tes_mesin.py", os.path.join(kerja, "_mesin"))[0]:
    sys.exit("GAGAL: tes_mesin")
if jalan("tes_godot_skrip.py", os.path.join(kerja, "_godot_skrip"))[0]:
    sys.exit("GAGAL: tes_godot_skrip")
if jalan("tes_unreal_oodle.py", os.path.join(kerja, "_unreal_oodle"))[0]:
    sys.exit("GAGAL: tes_unreal_oodle")
if jalan("tes_project_packer.py", os.path.join(kerja, "_project_packer"))[0]:
    sys.exit("GAGAL: tes_project_packer")
if jalan("tes_external_tool_runner.py", os.path.join(kerja, "_external_tool_runner"))[0]:
    sys.exit("GAGAL: tes_external_tool_runner")
if jalan("tes_hemat_kuota.py", os.path.join(kerja, "_hemat_kuota"))[0]:
    sys.exit("GAGAL: tes_hemat_kuota")
if jalan("tes_sambungan.py", os.path.join(kerja, "_sambungan"))[0]:
    sys.exit("GAGAL: tes_sambungan")
if jalan("tes_lanjut_tahap.py", os.path.join(kerja, "_lanjut_tahap"))[0]:
    sys.exit("GAGAL: tes_lanjut_tahap")
if jalan("tes_simpanan_layar.py", os.path.join(kerja, "_simpanan_layar"))[0]:
    sys.exit("GAGAL: tes_simpanan_layar")
if jalan("tes_bahasa_campuran.py", os.path.join(kerja, "_bahasa_campuran"))[0]:
    sys.exit("GAGAL: tes_bahasa_campuran")
if jalan("tes_mutu_langsung.py", os.path.join(kerja, "_mutu_langsung"))[0]:
    sys.exit("GAGAL: tes_mutu_langsung")
if jalan("tes_kunci_banyak.py", os.path.join(kerja, "_kunci_banyak"))[0]:
    sys.exit("GAGAL: tes_kunci_banyak")
if jalan("tes_letak_kode.py", os.path.join(kerja, "_letak_kode"))[0]:
    sys.exit("GAGAL: tes_letak_kode")
if jalan("tes_profil_ai.py", os.path.join(kerja, "_profil_ai"))[0]:
    sys.exit("GAGAL: tes_profil_ai")
if jalan("tes_koneksi_model.py", os.path.join(kerja, "_koneksi_model"))[0]:
    sys.exit("GAGAL: tes_koneksi_model")
if jalan("tes_lancar.py", os.path.join(kerja, "_lancar"))[0]:
    sys.exit("GAGAL: tes_lancar")
# modul core/ (pipeline teks polos, arsip polos, integrasi, text_clean): unittest dengan fixture dummy
r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", os.path.join("tests", "core"), "-t", "."],
                   cwd=os.path.dirname(D), capture_output=True, text=True)
print((r.stdout + r.stderr)[-6000:])
if r.returncode:
    sys.exit("GAGAL: tests/core")
print("LULUS")
