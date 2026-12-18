//! Wolf RPG Editor lewat pustaka `fenriir` (WTFPL): arsip DXA `.wolf` semua generasi (v5/v6/v8, kunci
//! dicari otomatis dari tabel kunci Wolf) dan enkripsi/kompresi file data (Wolf 2.x, 3.x LZ4, 3.x Pro).
//!
//! Format pertukaran dengan Python sengaja sederhana: daftar `[u32 panjang][bytes]` berurutan.

use fenriir::dxa::{builder::Builder, detect, header::Generation};
use fenriir::rpg::{
    coder::{Decoded, FileType},
    encoder::DataFile,
};

fn tulis_bytes(out: &mut Vec<u8>, b: &[u8]) {
    out.extend_from_slice(&(b.len() as u32).to_le_bytes());
    out.extend_from_slice(b);
}

/// Urai `[u32 panjang][bytes]...` -> potongan-potongan.
pub fn urai_daftar(mut b: &[u8]) -> Option<Vec<&[u8]>> {
    let mut out = Vec::new();
    while !b.is_empty() {
        if b.len() < 4 {
            return None;
        }
        let n = u32::from_le_bytes([b[0], b[1], b[2], b[3]]) as usize;
        if b.len() < 4 + n {
            return None;
        }
        out.push(&b[4..4 + n]);
        b = &b[4 + n..];
    }
    Some(out)
}

/// Isi arsip: `[nama][isi]` berpasangan untuk tiap file (nama mentah dalam code page arsip).
pub fn arsip_buka(arsip: &[u8]) -> Result<Vec<u8>, String> {
    let (a, _) = detect::open(arsip, &[]).map_err(|e| format!("{e}"))?;
    let mut out = Vec::new();
    for entry in a.entries() {
        let isi = a.read(entry).map_err(|e| format!("{e}"))?;
        tulis_bytes(&mut out, &entry.path);
        tulis_bytes(&mut out, &isi);
    }
    Ok(out)
}

/// Bangun ulang arsip dengan kunci, urutan dan kompresi yang sama; `ganti` = `[nama][isi]` berpasangan.
/// Gagal bila ada nama yang tidak ada di arsip (game bisa memakai jalur lain).
pub fn arsip_ganti(arsip: &[u8], ganti: &[u8]) -> Result<Vec<u8>, String> {
    let bagian = urai_daftar(ganti).ok_or("daftar ganti rusak")?;
    if bagian.len() % 2 != 0 {
        return Err("daftar ganti tidak berpasangan".into());
    }
    let mut b = {
        let (a, _) = detect::open(arsip, &[]).map_err(|e| format!("{e}"))?;
        a.rebuild().map_err(|e| format!("{e}"))?
    };
    for p in bagian.chunks(2) {
        if !b.replace(p[0], p[1].to_vec()) {
            return Err(format!("{} tidak ada di arsip", String::from_utf8_lossy(p[0])));
        }
    }
    b.finish().map_err(|e| format!("{e}"))
}

/// Arsip baru dari `[nama][isi]` berpasangan, dengan kunci bawaan Wolf generasi itu (untuk uji).
pub fn arsip_buat(files: &[u8], generasi: u32) -> Result<Vec<u8>, String> {
    let bagian = urai_daftar(files).ok_or("daftar file rusak")?;
    let g = match generasi {
        5 => Generation::V5,
        6 => Generation::V6,
        _ => Generation::V8,
    };
    let kunci = detect::KNOWN_KEYS
        .iter()
        .find(|k| k.generation == g && k.crypt_version == 0)
        .ok_or("tidak ada kunci bawaan untuk generasi ini")?;
    let mut b = Builder::new(g).key(kunci.key);
    for p in bagian.chunks(2) {
        if p.len() == 2 {
            b.insert(p[0], p[1].to_vec()).map_err(|e| format!("{e}"))?;
        }
    }
    b.finish().map_err(|e| format!("{e}"))
}

fn jenis(j: u32) -> Option<FileType> {
    Some(match j {
        0 => FileType::GameDat,
        1 => FileType::CommonEvent,
        2 => FileType::DataBase,
        4 => FileType::Map,
        5 => FileType::TileSetData,
        _ => return None,
    })
}

/// Buka enkripsi/kompresi file data. -> `[flag: bit0 UTF-8, bit1 ada lapisan][isi terbuka]`.
pub fn data_buka(raw: &[u8], j: u32) -> Result<Vec<u8>, String> {
    let ft = jenis(j).ok_or("jenis file tidak dikenal")?;
    let d = Decoded::load(raw, ft, None).map_err(|e| format!("{e}"))?;
    let berlapis = !d.encoding().steps().is_empty() || !d.prefix().is_empty();
    let mut out = vec![(d.is_utf8() as u8) | ((berlapis as u8) << 1)];
    out.extend_from_slice(d.bytes());
    Ok(out)
}

/// Pasang lagi enkripsi/kompresi file asli `raw` pada isi terbuka yang sudah diubah.
pub fn data_tutup(raw: &[u8], j: u32, isi: &[u8]) -> Result<Vec<u8>, String> {
    let ft = jenis(j).ok_or("jenis file tidak dikenal")?;
    let d = Decoded::load(raw, ft, None).map_err(|e| format!("{e}"))?;
    d.check_payload(isi).map_err(|e| format!("{e}"))?;
    let mut f = DataFile::from_decoded(&d);
    f.set_payload(isi.to_vec());
    f.finish().map_err(|e| format!("{e}"))
}

#[cfg(test)]
mod uji {
    use super::*;

    #[test]
    fn arsip_bolak_balik() {
        let mut f = Vec::new();
        for (n, i) in [(&b"BasicData/CommonEvent.dat"[..], &b"isi-ce"[..]), (b"MapData/Map001.mps", b"peta")] {
            tulis_bytes(&mut f, n);
            tulis_bytes(&mut f, i);
        }
        for g in [5, 6, 8] {
            let a = arsip_buat(&f, g).unwrap();
            let isi = arsip_buka(&a).unwrap();
            let d = urai_daftar(&isi).unwrap();
            assert!(d.chunks(2).any(|p| p[0] == b"MapData/Map001.mps" && p[1] == b"peta"));
            let mut ganti = Vec::new();
            tulis_bytes(&mut ganti, b"MapData/Map001.mps");
            tulis_bytes(&mut ganti, b"peta baru yang lebih panjang");
            let b = arsip_ganti(&a, &ganti).unwrap();
            let d2 = arsip_buka(&b).unwrap();
            let d2 = urai_daftar(&d2).unwrap();
            assert!(d2.chunks(2).any(|p| p[0] == b"MapData/Map001.mps" && p[1] == b"peta baru yang lebih panjang"));
            assert!(d2.chunks(2).any(|p| p[0] == b"BasicData/CommonEvent.dat" && p[1] == b"isi-ce"));
            tulis_bytes(&mut ganti, b"Tidak/Ada.dat");
            tulis_bytes(&mut ganti, b"x");
            assert!(arsip_ganti(&a, &ganti).is_err());
        }
    }
}
