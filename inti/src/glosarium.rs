//! Pencocokan glosarium/istilah massal: satu lintasan Aho-Corasick untuk ratusan istilah.

use aho_corasick::{AhoCorasick, MatchKind};

pub struct Pencocok {
    ac: AhoCorasick,
    jumlah: usize,
}

impl Pencocok {
    /// `data`: istilah UTF-8 dipisah byte 0. Istilah kosong dilewati tetapi tetap memakan satu indeks.
    pub fn baru(data: &[u8]) -> Option<Self> {
        let pola: Vec<&[u8]> = data.split(|&b| b == 0).collect();
        let jumlah = pola.len();
        // istilah kosong diganti pola yang mustahil muncul agar indeks tetap sejajar
        let pola: Vec<&[u8]> = pola.into_iter().map(|p| if p.is_empty() { &b"\xff\xfe\xff\xfe"[..] } else { p }).collect();
        let ac = AhoCorasick::builder().match_kind(MatchKind::Standard).build(&pola).ok()?;
        Some(Self { ac, jumlah })
    }

    /// Indeks istilah yang muncul (unik, urut kemunculan pertama). Termasuk istilah yang tumpang tindih.
    pub fn cari(&self, teks: &[u8]) -> Vec<usize> {
        let mut sudah = vec![false; self.jumlah];
        let mut hasil = Vec::new();
        for m in self.ac.find_overlapping_iter(teks) {
            let i = m.pattern().as_usize();
            if i < self.jumlah && !sudah[i] {
                sudah[i] = true;
                hasil.push(i);
            }
        }
        hasil
    }
}

#[cfg(test)]
mod uji {
    use super::*;

    #[test]
    fn cari_istilah() {
        let p = Pencocok::baru("勇者\0魔王\0\0魔王城".as_bytes()).unwrap();
        let h = p.cari("勇者よ、魔王城へ行け".as_bytes());
        assert_eq!(h, vec![0, 1, 3]);
    }
}
