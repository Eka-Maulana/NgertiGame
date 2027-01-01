//! ngerti_core — inti native NgertiGame.
//!
//! Dipanggil dari `penerjemah.py` lewat `ctypes` (ABI C biasa), jadi satu `.so` yang sama dipakai di
//! aplikasi Android (Chaquopy), Termux, dan PC tanpa terikat versi Python. Bila pustaka ini tidak ada,
//! Python memakai jalur cadangan dengan hasil yang sama persis (hanya lebih lambat).
//!
//! Aturan memori: buffer hasil dialokasikan di sini dan WAJIB dikembalikan lewat `ng_bebas`.
//! Semua fungsi mengembalikan 0 bila berhasil, negatif bila gagal; panik tidak pernah menembus batas FFI.

pub mod arsip;
pub mod biner;
pub mod glosarium;
pub mod js;
pub mod kompresi;
pub mod kunci;
pub mod tlg;
pub mod vn;
pub mod wolf;

use std::ffi::CStr;
use std::os::raw::{c_char, c_int};
use std::panic::{catch_unwind, AssertUnwindSafe};

/// Versi ABI. Naikkan bila tanda tangan fungsi berubah; Python menolak versi yang tidak dikenal.
pub const VERSI_ABI: u32 = 1;

#[no_mangle]
pub extern "C" fn ng_versi() -> u32 {
    VERSI_ABI
}

fn aman<F: FnOnce() -> c_int>(f: F) -> c_int {
    catch_unwind(AssertUnwindSafe(f)).unwrap_or(-99)
}

unsafe fn irisan<'a>(p: *const u8, n: usize) -> &'a [u8] {
    if p.is_null() || n == 0 {
        &[]
    } else {
        std::slice::from_raw_parts(p, n)
    }
}

unsafe fn irisan_mut<'a>(p: *mut u8, n: usize) -> &'a mut [u8] {
    if p.is_null() || n == 0 {
        &mut []
    } else {
        std::slice::from_raw_parts_mut(p, n)
    }
}

unsafe fn teks_c(p: *const c_char) -> Option<String> {
    if p.is_null() {
        return None;
    }
    CStr::from_ptr(p).to_str().ok().map(|s| s.to_owned())
}

/// Serahkan Vec ke pemanggil. Kembalikan lewat `ng_bebas(ptr, len)`.
unsafe fn serahkan(v: Vec<u8>, out: *mut *mut u8, out_n: *mut usize) {
    let b = v.into_boxed_slice();
    *out_n = b.len();
    *out = Box::into_raw(b) as *mut u8;
}

#[no_mangle]
pub unsafe extern "C" fn ng_bebas(p: *mut u8, n: usize) {
    if !p.is_null() {
        drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(p, n)));
    }
}

// ---------------------------------------------------------------- XOR & RGSS

/// XOR semua byte dengan satu kunci (di tempat).
#[no_mangle]
pub unsafe extern "C" fn ng_xor(p: *mut u8, n: usize, kunci: u8) -> c_int {
    aman(|| {
        biner::xor(irisan_mut(p, n), kunci);
        0
    })
}

/// Dekripsi isi berkas di arsip RGSS (kunci 32-bit, maju *7+3 tiap 4 byte). Di tempat.
#[no_mangle]
pub unsafe extern "C" fn ng_rgss_dekripsi(p: *mut u8, n: usize, kunci: u32) -> c_int {
    aman(|| {
        arsip::rgss_dekripsi(irisan_mut(p, n), kunci);
        0
    })
}

/// Ekstrak seluruh arsip .rgssad/.rgss2a/.rgss3a ke folder lewat mmap + tulis bertahap 64 KB:
/// RAM tetap kecil berapa pun ukuran arsipnya. Jumlah berkas ditulis ke `*jumlah`.
#[no_mangle]
pub unsafe extern "C" fn ng_rgss_ekstrak(path: *const c_char, tujuan: *const c_char, jumlah: *mut u32) -> c_int {
    aman(|| {
        let (Some(a), Some(t)) = (teks_c(path), teks_c(tujuan)) else { return -1 };
        match arsip::rgss_ekstrak(&a, &t) {
            Ok(n) => {
                if !jumlah.is_null() {
                    *jumlah = n as u32;
                }
                0
            }
            Err(_) => -2,
        }
    })
}

// ---------------------------------------------------------------- Unity

/// Pindai data mentah MonoBehaviour (tanpa typetree) untuk string serialisasi Unity:
/// [u32 panjang][UTF-8][padding 0 ke kelipatan 4]. Hasil: rangkaian (u32 offset, u32 panjang_total,
/// u32 panjang_teks, byte teks) little-endian.
#[no_mangle]
pub unsafe extern "C" fn ng_unity_pindai(p: *const u8, n: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| {
        let hasil = biner::unity_pindai(irisan(p, n));
        let mut v = Vec::new();
        for (o, u, t) in hasil {
            v.extend_from_slice(&(o as u32).to_le_bytes());
            v.extend_from_slice(&(u as u32).to_le_bytes());
            v.extend_from_slice(&(t.len() as u32).to_le_bytes());
            v.extend_from_slice(t);
        }
        serahkan(v, out, out_n);
        0
    })
}

/// Deretan yang mungkin kalimat di data mentah (peta cakupan teks): rangkaian (u8 jenis, u32 panjang, byte).
#[no_mangle]
pub unsafe extern "C" fn ng_pindai_kalimat(p: *const u8, n: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| {
        let mut v = Vec::new();
        for (jenis, t) in biner::pindai_kalimat(irisan(p, n)) {
            v.push(jenis);
            v.extend_from_slice(&(t.len() as u32).to_le_bytes());
            v.extend_from_slice(t);
        }
        serahkan(v, out, out_n);
        0
    })
}

// ---------------------------------------------------------------- kode JavaScript plugin

fn tulis_u32(v: &mut Vec<u8>, x: usize) {
    v.extend_from_slice(&(x as u32).to_le_bytes());
}

fn tulis_teks(v: &mut Vec<u8>, t: &str) {
    tulis_u32(v, t.len());
    v.extend_from_slice(t.as_bytes());
}

/// Baca satu file JavaScript (UTF-8) sekaligus. Hasil (u32 LE, posisi per karakter): jumlah literal, tiap literal (awal,
/// akhir, kutip, jenis konteks, argumen, teks nama, teks wadah); jumlah regex + (awal, akhir); jumlah templat + (awal,
/// akhir); lalu topeng UTF-8 sampai akhir.
#[no_mangle]
pub unsafe extern "C" fn ng_js_baca(p: *const u8, n: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| {
        let Ok(t) = std::str::from_utf8(irisan(p, n)) else { return -2 };
        let s: Vec<char> = t.chars().collect();
        let (lits, rx) = js::literal(&s);
        let tpl = js::templat(&s, &lits);
        let tp = js::topeng(&s, &lits, &tpl);
        let mut v = Vec::with_capacity(n + 32 * lits.len() + 64);
        tulis_u32(&mut v, lits.len());
        for &(a, b, q) in &lits {
            let k = js::konteks(&tp, a, b);
            for x in [a, b, q as usize, k.jenis as usize, k.arg as usize] {
                tulis_u32(&mut v, x);
            }
            tulis_teks(&mut v, &k.nama);
            tulis_teks(&mut v, &k.wadah);
        }
        for daf in [&rx, &tpl] {
            tulis_u32(&mut v, daf.len());
            for &(a, b) in daf {
                tulis_u32(&mut v, a);
                tulis_u32(&mut v, b);
            }
        }
        v.extend_from_slice(tp.iter().collect::<String>().as_bytes());
        serahkan(v, out, out_n);
        0
    })
}

/// Periksa sintaks JavaScript. Hasil kosong = sah; selain itu u32 baris, u32 kolom (mulai 1), lalu pesan UTF-8.
#[no_mangle]
pub unsafe extern "C" fn ng_js_periksa(p: *const u8, n: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| {
        let Ok(t) = std::str::from_utf8(irisan(p, n)) else { return -2 };
        let mut v = Vec::new();
        if let Err((b, k, pesan)) = js::periksa(t) {
            tulis_u32(&mut v, b);
            tulis_u32(&mut v, k);
            v.extend_from_slice(pesan.as_bytes());
        }
        serahkan(v, out, out_n);
        0
    })
}

/// Literal yang dipakai kode sebagai pembanding (oxc): rangkaian (u32 awal, u32 akhir). -3 = kode tidak bisa diurai.
#[no_mangle]
pub unsafe extern "C" fn ng_js_pembanding(p: *const u8, n: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| {
        let Ok(t) = std::str::from_utf8(irisan(p, n)) else { return -2 };
        let Some(h) = js::pembanding(t) else { return -3 };
        let mut v = Vec::with_capacity(8 * h.len());
        for (a, b) in h {
            tulis_u32(&mut v, a);
            tulis_u32(&mut v, b);
        }
        serahkan(v, out, out_n);
        0
    })
}

/// Jalankan regex JavaScript. Masukan: pola \0 bendera \0 teks. Hasil: u32 jumlah; tiap kecocokan u32 jumlah kelompok
/// lalu (u32 panjang, byte) per kelompok; panjang 0xFFFFFFFF = kelompok tidak ikut cocok. -3 = pola tidak sah.
#[no_mangle]
pub unsafe extern "C" fn ng_js_regex(p: *const u8, n: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| {
        let Ok(t) = std::str::from_utf8(irisan(p, n)) else { return -2 };
        let mut b = t.splitn(3, '\0');
        let (Some(pola), Some(bendera), Some(teks)) = (b.next(), b.next(), b.next()) else { return -2 };
        let Some(h) = js::cocok(pola, bendera, teks, 1000) else { return -3 };
        let mut v = Vec::new();
        tulis_u32(&mut v, h.len());
        for m in h {
            tulis_u32(&mut v, m.len());
            for g in m {
                match g {
                    Some(x) => tulis_teks(&mut v, &x),
                    None => tulis_u32(&mut v, u32::MAX as usize),
                }
            }
        }
        serahkan(v, out, out_n);
        0
    })
}

// ---------------------------------------------------------------- Dekompresi

/// Zstd (resource Godot RSCC mode 2, dsb.). `batas` = ukuran hasil maksimum yang diizinkan.
#[no_mangle]
pub unsafe extern "C" fn ng_zstd_buka(p: *const u8, n: usize, batas: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| match kompresi::zstd_buka(irisan(p, n), batas) {
        Ok(v) => {
            serahkan(v, out, out_n);
            0
        }
        Err(_) => -2,
    })
}

/// Oodle (blok .pak/.ucas Unreal): buka. `ukuran` = ukuran hasil yang pasti.
#[no_mangle]
pub unsafe extern "C" fn ng_oodle_buka(p: *const u8, n: usize, ukuran: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| match kompresi::oodle_buka(irisan(p, n), ukuran) {
        Ok(v) => {
            serahkan(v, out, out_n);
            0
        }
        Err(_) => -2,
    })
}

/// Brotli (.unityweb WebGL): buka. `batas` = ukuran hasil maksimum yang diizinkan.
#[no_mangle]
pub unsafe extern "C" fn ng_brotli_dekompres(p: *const u8, n: usize, batas: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| match kompresi::brotli_buka(irisan(p, n), batas) {
        Ok(v) => {
            serahkan(v, out, out_n);
            0
        }
        Err(_) => -2,
    })
}

/// Brotli: kemas dengan kualitas 0..11 (Unity WebGL: 5), jendela `lgwin` (10..24; 0 = 22) dan meta-blok
/// metadata opsional di awal (`m`, `mn`; komentar Unity).
#[no_mangle]
pub unsafe extern "C" fn ng_brotli_kompres(p: *const u8, n: usize, kualitas: u32, lgwin: u32, m: *const u8, mn: usize,
                                           out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| match kompresi::brotli_kemas(irisan(p, n), kualitas, lgwin, irisan(m, mn)) {
        Ok(v) => {
            serahkan(v, out, out_n);
            0
        }
        Err(_) => -2,
    })
}

/// LZ4 blok (bundle UnityFS) tanpa kepala ukuran.
#[no_mangle]
pub unsafe extern "C" fn ng_lz4_kompres(p: *const u8, n: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| match kompresi::lz4_kemas(irisan(p, n)) {
        Ok(v) => {
            serahkan(v, out, out_n);
            0
        }
        Err(_) => -2,
    })
}

/// Buka LZ4 blok (bundle UnityFS) langsung ke penampung `dst` milik pemanggil: tanpa alokasi di Rust, jadi memori
/// tidak berlipat. -> jumlah byte hasil, atau negatif bila data rusak / penampung kurang.
#[no_mangle]
pub unsafe extern "C" fn ng_lz4_buka_ke(p: *const u8, n: usize, dst: *mut u8, dst_n: usize) -> i64 {
    match catch_unwind(AssertUnwindSafe(|| kompresi::lz4_buka_ke(irisan(p, n), irisan_mut(dst, dst_n)))) {
        Ok(Ok(k)) => k as i64,
        Ok(Err(_)) => -2,
        Err(_) => -99,
    }
}

/// FastLZ level 1/2 (resource Godot RSCC mode 0). `ukuran` = ukuran hasil yang diharapkan.
#[no_mangle]
pub unsafe extern "C" fn ng_fastlz_buka(p: *const u8, n: usize, ukuran: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| match kompresi::fastlz_buka(irisan(p, n), ukuran) {
        Ok(v) => {
            serahkan(v, out, out_n);
            0
        }
        Err(_) => -2,
    })
}

// ---------------------------------------------------------------- Skrip VN & gambar KiriKiri
// Semua meniru jalur Python byte demi byte. Kode -3 = "pakai jalur Python" (data tidak wajar).

unsafe fn kirim(h: Result<Vec<u8>, &'static str>, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    match h {
        Ok(v) => {
            serahkan(v, out, out_n);
            0
        }
        Err(_) => -3,
    }
}

/// LZSS Siglus: buka. `batas` = keluaran maksimum (usize::MAX = semua).
#[no_mangle]
pub unsafe extern "C" fn ng_sig_lzss_buka(p: *const u8, n: usize, batas: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim(vn::sig_lzss_buka(irisan(p, n), batas), out, out_n))
}

/// LZSS Siglus: kemas sungguhan (cocokan terpanjang, jendela 4095).
#[no_mangle]
pub unsafe extern "C" fn ng_sig_lzss_kemas(p: *const u8, n: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim(Ok(vn::sig_lzss_kemas(irisan(p, n))), out, out_n))
}

/// LZSS arsip AGE/Eushully mulai `off` sepanjang `panjang` byte.
#[no_mangle]
pub unsafe extern "C" fn ng_age_lzss(p: *const u8, n: usize, off: usize, panjang: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim(Ok(vn::age_lzss(irisan(p, n), off, panjang)), out, out_n))
}

/// LZW 'acp' Escu:de.
#[no_mangle]
pub unsafe extern "C" fn ng_esc_lzw_buka(p: *const u8, n: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim(vn::esc_lzw_buka(irisan(p, n)), out, out_n))
}

/// 'DSC FORMAT 1.00' BGI.
#[no_mangle]
pub unsafe extern "C" fn ng_dsc_buka(p: *const u8, n: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim(vn::dsc_buka(irisan(p, n)), out, out_n))
}

/// TLG5 -> BGRA. `pos` = awal data blok, w/h/warna dari kepala.
#[no_mangle]
pub unsafe extern "C" fn ng_tlg5_buka(p: *const u8, n: usize, pos: usize, w: usize, h: usize, warna: usize,
                                      out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim(tlg::tlg5(irisan(p, n), pos, w, h, warna), out, out_n))
}

/// TLG6 -> BGRA. `pos` = posisi max_bit_length, w/h/warna dari kepala.
#[no_mangle]
pub unsafe extern "C" fn ng_tlg6_buka(p: *const u8, n: usize, pos: usize, w: usize, h: usize, warna: usize,
                                      out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim(tlg::tlg6(irisan(p, n), pos, w, h, warna), out, out_n))
}

// ---------------------------------------------------------------- Glosarium (Aho-Corasick)

/// Buat pencocok dari daftar istilah (UTF-8, dipisah byte 0). Kembalikan handle atau null.
#[no_mangle]
pub unsafe extern "C" fn ng_ac_baru(p: *const u8, n: usize) -> *mut glosarium::Pencocok {
    catch_unwind(AssertUnwindSafe(|| match glosarium::Pencocok::baru(irisan(p, n)) {
        Some(x) => Box::into_raw(Box::new(x)),
        None => std::ptr::null_mut(),
    }))
    .unwrap_or(std::ptr::null_mut())
}

/// Cari istilah mana saja yang muncul di teks (UTF-8). Hasil: daftar indeks u32 unik, urut kemunculan pertama.
#[no_mangle]
pub unsafe extern "C" fn ng_ac_cari(
    h: *const glosarium::Pencocok,
    p: *const u8,
    n: usize,
    out: *mut *mut u8,
    out_n: *mut usize,
) -> c_int {
    aman(|| {
        if h.is_null() {
            return -1;
        }
        let idx = (*h).cari(irisan(p, n));
        let mut v = Vec::with_capacity(idx.len() * 4);
        for i in idx {
            v.extend_from_slice(&(i as u32).to_le_bytes());
        }
        serahkan(v, out, out_n);
        0
    })
}

/// Seperti ng_ac_cari, tetapi hasilnya ditulis ke tempat yang sudah disediakan pemanggil (`muat` indeks u32), tanpa
/// alokasi yang harus dibebaskan: untuk teks pendek yang ditanya puluhan ribu kali. -> jumlah indeks (bisa > muat), atau -1.
#[no_mangle]
pub unsafe extern "C" fn ng_ac_cari_ke(h: *const glosarium::Pencocok, p: *const u8, n: usize, out: *mut u32, muat: usize) -> i64 {
    catch_unwind(AssertUnwindSafe(|| {
        if h.is_null() || out.is_null() {
            return -1;
        }
        let idx = (*h).cari(irisan(p, n));
        for (k, i) in idx.iter().take(muat).enumerate() {
            *out.add(k) = *i as u32;
        }
        idx.len() as i64
    }))
    .unwrap_or(-1)
}

#[no_mangle]
pub unsafe extern "C" fn ng_ac_hapus(h: *mut glosarium::Pencocok) {
    if !h.is_null() {
        drop(Box::from_raw(h));
    }
}

// ---------------------------------------------------------------- Wolf RPG (fenriir)

/// Hasil Wolf: berhasil -> 0, gagal -> -3 dengan pesan galat (UTF-8) sebagai keluaran.
unsafe fn kirim_wolf(h: Result<Vec<u8>, String>, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    match h {
        Ok(v) => {
            serahkan(v, out, out_n);
            0
        }
        Err(e) => {
            serahkan(e.into_bytes(), out, out_n);
            -3
        }
    }
}

/// Arsip .wolf (DXA v5/v6/v8) -> `[nama][isi]` berpasangan.
#[no_mangle]
pub unsafe extern "C" fn ng_wolf_arsip_buka(p: *const u8, n: usize, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim_wolf(wolf::arsip_buka(irisan(p, n)), out, out_n))
}

/// Bangun ulang arsip .wolf dengan file yang diganti (`[nama][isi]` berpasangan).
#[no_mangle]
pub unsafe extern "C" fn ng_wolf_arsip_ganti(p: *const u8, n: usize, g: *const u8, gn: usize,
                                             out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim_wolf(wolf::arsip_ganti(irisan(p, n), irisan(g, gn)), out, out_n))
}

/// Arsip .wolf baru dengan kunci bawaan Wolf (untuk uji). `generasi` 5, 6 atau 8.
#[no_mangle]
pub unsafe extern "C" fn ng_wolf_arsip_buat(p: *const u8, n: usize, generasi: u32, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim_wolf(wolf::arsip_buat(irisan(p, n), generasi), out, out_n))
}

/// Buka enkripsi/kompresi file data Wolf. jenis: 0 Game.dat, 1 CommonEvent, 2 database, 4 peta, 5 tileset.
#[no_mangle]
pub unsafe extern "C" fn ng_wolf_data_buka(p: *const u8, n: usize, jenis: u32, out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim_wolf(wolf::data_buka(irisan(p, n), jenis), out, out_n))
}

/// Pasang lagi enkripsi/kompresi file data asli pada isi yang sudah diubah.
#[no_mangle]
pub unsafe extern "C" fn ng_wolf_data_tutup(p: *const u8, n: usize, jenis: u32, isi: *const u8, isi_n: usize,
                                            out: *mut *mut u8, out_n: *mut usize) -> c_int {
    aman(|| kirim_wolf(wolf::data_tutup(irisan(p, n), jenis, irisan(isi, isi_n)), out, out_n))
}

// ---------------------------------------------------------------- Pencari Kunci (AES-256)

/// Cari kunci AES-256 di rentang `rentang` (pasangan u64 awal/akhir, `nr` pasang) dari `raw`.
/// mode 1 = indeks PCK Godot, 2 = file PCK Godot (blok = iv16 + sandi16), 3 = indeks .pak Unreal (blok = sandi16).
/// -> 0 + `out_pos` = posisi kunci; 1 = tidak ditemukan; negatif = galat. `out_n` = jumlah kandidat yang diuji.
#[no_mangle]
pub unsafe extern "C" fn ng_kunci_aes_cari(
    p: *const u8, n: usize, rentang: *const u64, nr: usize, langkah: usize, mode: u32, blok: *const u8, nblok: usize,
    batas: usize, out_pos: *mut u64, out_n: *mut u64,
) -> c_int {
    aman(|| {
        let raw = irisan(p, n);
        let b = irisan(blok, nblok);
        if (mode == kunci::UNREAL && b.len() < 16) || (mode != kunci::UNREAL && b.len() < 32) {
            return -1;
        }
        let r: Vec<(usize, usize)> = if rentang.is_null() || nr == 0 {
            vec![(0, raw.len())]
        } else {
            std::slice::from_raw_parts(rentang, nr * 2).chunks(2).map(|c| (c[0] as usize, c[1] as usize)).collect()
        };
        let (pos, diuji) = kunci::cari(raw, &r, langkah, mode, b, if batas == 0 { usize::MAX } else { batas });
        *out_n = diuji as u64;
        match pos {
            Some(i) => {
                *out_pos = i as u64;
                0
            }
            None => 1,
        }
    })
}
