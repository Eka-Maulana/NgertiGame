//! Pencari Kunci: uji massal kandidat kunci AES-256 di bagian data exe (Godot .pck, Unreal .pak).
//! Kandidat = setiap jendela 32 byte (langkah tetap) yang tampak acak: >= 20 nilai byte berbeda, <= 3 byte nol.
//! Sama persis dengan jalur Python `kandidat_kunci_exe` + `_gd_uji` / `_ue_uji`, hanya jauh lebih cepat.

use aes::cipher::{generic_array::GenericArray, BlockDecrypt, BlockEncrypt, KeyInit};
use aes::Aes256;

/// Mode uji.
pub const GODOT_INDEKS: u32 = 1; // AES-CFB: blok pertama direktori PCK
pub const GODOT_FILE: u32 = 2; // AES-CFB: blok pertama file terenkripsi
pub const UNREAL: u32 = 3; // AES-ECB: blok pertama indeks .pak (juga varian tukar urutan byte per 4)

pub fn acak(w: &[u8]) -> bool {
    let mut lihat = [false; 256];
    let (mut beda, mut nol) = (0u32, 0u32);
    for &b in w {
        if b == 0 {
            nol += 1;
            if nol > 3 {
                return false;
            }
        }
        if !lihat[b as usize] {
            lihat[b as usize] = true;
            beda += 1;
        }
    }
    beda >= 20
}

fn u32le(b: &[u8], o: usize) -> u32 {
    u32::from_le_bytes([b[o], b[o + 1], b[o + 2], b[o + 3]])
}

fn godot_indeks_cocok(p: &[u8; 16]) -> bool {
    let n = u32le(p, 0);
    let sl = u32le(p, 4);
    n > 0 && n < 2_000_000 && sl > 6 && sl < 4096 && &p[8..14] == b"res://"
}

fn godot_file_cocok(p: &[u8; 16]) -> bool {
    const MAGIC: [&[u8; 4]; 11] = [b"RSRC", b"RSCC", b"GDSC", b"GDST", b"[gd_", b"[gd ", b"[rem", b"[res", b"GST2", b"OggS", b"\x89PNG"];
    if MAGIC.iter().any(|m| &p[..4] == *m) {
        return true;
    }
    p.iter().all(|&c| (0x20..0x7f).contains(&c))
}

fn tukar4(b: &[u8; 16]) -> [u8; 16] {
    let mut o = [0u8; 16];
    for i in (0..16).step_by(4) {
        for j in 0..4 {
            o[i + j] = b[i + 3 - j];
        }
    }
    o
}

fn unreal_cocok(p: &[u8; 16]) -> bool {
    let n = i32::from_le_bytes([p[0], p[1], p[2], p[3]]);
    (n > 0 && n < 1024 && &p[4..13] == b"../../../") || (n > -1024 && n < 0 && &p[4..10] == b".\0.\0/\0")
}

/// Uji satu kandidat kunci. `blok`: GODOT_* = iv(16) + sandi(16); UNREAL = sandi(16).
pub fn uji(mode: u32, kunci: &[u8], blok: &[u8]) -> bool {
    let c = Aes256::new(GenericArray::from_slice(kunci));
    match mode {
        GODOT_INDEKS | GODOT_FILE => {
            let mut b = GenericArray::clone_from_slice(&blok[..16]);
            c.encrypt_block(&mut b);
            let mut p = [0u8; 16];
            for i in 0..16 {
                p[i] = b[i] ^ blok[16 + i];
            }
            if mode == GODOT_INDEKS { godot_indeks_cocok(&p) } else { godot_file_cocok(&p) }
        }
        UNREAL => {
            let asli: [u8; 16] = blok[..16].try_into().unwrap();
            for (i, v) in [asli, tukar4(&asli)].iter().enumerate() {
                let mut b = GenericArray::clone_from_slice(v);
                c.decrypt_block(&mut b);
                let mut p: [u8; 16] = b.into();
                if i == 1 {
                    p = tukar4(&p);
                }
                if unreal_cocok(&p) {
                    return true;
                }
            }
            false
        }
        _ => false,
    }
}

/// Pindai rentang [awal, akhir) dengan langkah tetap; -> (posisi kunci pertama yang lolos, jumlah kandidat diuji).
pub fn cari(raw: &[u8], rentang: &[(usize, usize)], langkah: usize, mode: u32, blok: &[u8], batas: usize) -> (Option<usize>, usize) {
    let langkah = langkah.max(1);
    let mut n = 0usize;
    for &(a, b) in rentang {
        let b = b.min(raw.len());
        if b < a + 32 {
            continue;
        }
        let mut i = a - a % langkah;
        while i + 32 < b {
            let w = &raw[i..i + 32];
            if acak(w) {
                n += 1;
                if uji(mode, w, blok) {
                    return (Some(i), n);
                }
                if n >= batas {
                    return (None, n);
                }
            }
            i += langkah;
        }
    }
    (None, n)
}

#[cfg(test)]
mod tes {
    use super::*;

    #[test]
    fn fips197_dan_cari() {
        let k: Vec<u8> = (0u8..32).collect();
        let c = Aes256::new(GenericArray::from_slice(&k));
        let mut b = GenericArray::clone_from_slice(&[0x00, 0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88, 0x99, 0xaa, 0xbb, 0xcc, 0xdd, 0xee, 0xff]);
        c.encrypt_block(&mut b);
        assert_eq!(b.as_slice(), &[0x8e, 0xa2, 0xb7, 0xca, 0x51, 0x67, 0x45, 0xbf, 0xea, 0xfc, 0x49, 0x90, 0x4b, 0x49, 0x60, 0x89]);
        // indeks Unreal tiruan dienkripsi ECB, kunci ditanam di "exe"
        let mut polos = [0u8; 16];
        polos[0] = 10;
        polos[4..13].copy_from_slice(b"../../../");
        let mut s = GenericArray::clone_from_slice(&polos);
        c.encrypt_block(&mut s);
        let mut exe = vec![0u8; 1 << 16];
        exe[0x2000..0x2020].copy_from_slice(&k);
        let (pos, _) = cari(&exe, &[(0, exe.len())], 4, UNREAL, s.as_slice(), usize::MAX);
        assert_eq!(pos, Some(0x2000));
    }
}
