//! Arsip RPG Maker XP/VX/VX Ace (.rgssad, .rgss2a, .rgss3a): baca indeks & ekstrak lewat mmap.

use memmap2::Mmap;
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::path::{Component, Path, PathBuf};

const BLOK: usize = 64 * 1024;

pub fn rgss_dekripsi(data: &mut [u8], mut kunci: u32) {
    let mut i = 0;
    while i + 4 <= data.len() {
        let k = kunci.to_le_bytes();
        data[i] ^= k[0];
        data[i + 1] ^= k[1];
        data[i + 2] ^= k[2];
        data[i + 3] ^= k[3];
        kunci = kunci.wrapping_mul(7).wrapping_add(3);
        i += 4;
    }
    let k = kunci.to_le_bytes();
    for (j, b) in data[i..].iter_mut().enumerate() {
        *b ^= k[j];
    }
}

pub struct Entri {
    pub nama: String,
    pub offset: usize,
    pub ukuran: usize,
    pub kunci: u32,
}

fn u32le(b: &[u8], p: usize) -> Option<u32> {
    b.get(p..p + 4).map(|x| u32::from_le_bytes([x[0], x[1], x[2], x[3]]))
}

fn rusak() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "indeks arsip RGSS rusak")
}

pub fn rgss_indeks(buf: &[u8]) -> io::Result<Vec<Entri>> {
    if buf.len() < 8 || &buf[..6] != b"RGSSAD" {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "bukan arsip RGSS"));
    }
    let mut daftar = Vec::new();
    if buf[7] == 3 {
        let key = u32le(buf, 8).ok_or_else(rusak)?.wrapping_mul(9).wrapping_add(3);
        let kb = key.to_le_bytes();
        let mut pos = 12;
        loop {
            let off = u32le(buf, pos).ok_or_else(rusak)? ^ key;
            if off == 0 {
                break;
            }
            let ukuran = (u32le(buf, pos + 4).ok_or_else(rusak)? ^ key) as usize;
            let fkey = u32le(buf, pos + 8).ok_or_else(rusak)? ^ key;
            let nl = (u32le(buf, pos + 12).ok_or_else(rusak)? ^ key) as usize;
            let nb = buf.get(pos + 16..pos + 16 + nl).ok_or_else(rusak)?;
            let nama: Vec<u8> = nb.iter().enumerate().map(|(i, b)| b ^ kb[i % 4]).collect();
            pos += 16 + nl;
            daftar.push(Entri { nama: String::from_utf8_lossy(&nama).into_owned(), offset: off as usize, ukuran, kunci: fkey });
        }
    } else {
        let mut key: u32 = 0xDEAD_CAFE;
        let maju = |k: &mut u32| *k = k.wrapping_mul(7).wrapping_add(3);
        let mut pos = 8;
        while pos < buf.len() {
            let nl = (u32le(buf, pos).ok_or_else(rusak)? ^ key) as usize;
            maju(&mut key);
            pos += 4;
            let nb = buf.get(pos..pos + nl).ok_or_else(rusak)?;
            let mut nama = Vec::with_capacity(nl);
            for b in nb {
                nama.push(b ^ (key as u8));
                maju(&mut key);
            }
            pos += nl;
            let ukuran = (u32le(buf, pos).ok_or_else(rusak)? ^ key) as usize;
            maju(&mut key);
            pos += 4;
            daftar.push(Entri { nama: String::from_utf8_lossy(&nama).into_owned(), offset: pos, ukuran, kunci: key });
            pos += ukuran;
        }
    }
    Ok(daftar)
}

/// Path aman di bawah `akar`: tolak `..`, path absolut, dan karakter yang tidak sah di sistem berkas Android.
pub fn path_aman(akar: &Path, nama: &str) -> Option<PathBuf> {
    let bersih: String = nama
        .replace('\\', "/")
        .chars()
        .map(|c| if matches!(c, ':' | '*' | '?' | '"' | '<' | '>' | '|') || (c as u32) < 32 { '_' } else { c })
        .collect();
    let rel = Path::new(bersih.trim_start_matches('/'));
    let mut hasil = akar.to_path_buf();
    for k in rel.components() {
        match k {
            Component::Normal(x) => hasil.push(x),
            Component::CurDir => {}
            _ => return None,
        }
    }
    if hasil == akar {
        None
    } else {
        Some(hasil)
    }
}

pub fn rgss_ekstrak(path: &str, tujuan: &str) -> io::Result<usize> {
    let f = File::open(path)?;
    // SAFETY: berkas hanya dibaca; bila diubah proses lain saat dibaca, hasil terburuk adalah data salah, bukan UB di Rust aman.
    let mm = unsafe { Mmap::map(&f)? };
    let akar = Path::new(tujuan);
    let mut n = 0;
    let mut buf = vec![0u8; BLOK];
    for e in rgss_indeks(&mm)? {
        let Some(dst) = path_aman(akar, &e.nama) else { continue };
        let Some(isi) = mm.get(e.offset..e.offset + e.ukuran) else { continue };
        if let Some(d) = dst.parent() {
            fs::create_dir_all(d)?;
        }
        let mut out = BufWriter::new(File::create(&dst)?);
        let mut kunci = e.kunci;
        for potong in isi.chunks(BLOK) {
            let b = &mut buf[..potong.len()];
            b.copy_from_slice(potong);
            rgss_dekripsi(b, kunci);
            // BLOK kelipatan 4: kunci maju tepat (panjang/4) kali per potongan penuh
            for _ in 0..potong.len() / 4 {
                kunci = kunci.wrapping_mul(7).wrapping_add(3);
            }
            out.write_all(b)?;
        }
        out.flush()?;
        n += 1;
    }
    Ok(n)
}

#[cfg(test)]
mod uji {
    use super::*;

    #[test]
    fn dekripsi_balik() {
        let asli: Vec<u8> = (0..1000u32).map(|x| (x * 31) as u8).collect();
        let mut d = asli.clone();
        rgss_dekripsi(&mut d, 0x1234_5678);
        assert_ne!(d, asli);
        rgss_dekripsi(&mut d, 0x1234_5678);
        assert_eq!(d, asli);
    }

    #[test]
    fn path_berbahaya_ditolak() {
        let a = Path::new("/tmp/x");
        assert!(path_aman(a, "../luar").is_none());
        assert!(path_aman(a, "Data\\Map001.rvdata2").unwrap().ends_with("Data/Map001.rvdata2"));
        assert!(path_aman(a, "a:b?.txt").unwrap().ends_with("a_b_.txt"));
    }
}
