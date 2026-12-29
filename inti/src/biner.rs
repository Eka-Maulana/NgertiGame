//! Operasi byte umum: XOR dan pemindai string serialisasi Unity.

pub fn xor(data: &mut [u8], kunci: u8) {
    for b in data.iter_mut() {
        *b ^= kunci;
    }
}

/// -> [(offset, panjang_total_termasuk_prefix_dan_padding, byte_teks)]
pub fn unity_pindai(raw: &[u8]) -> Vec<(usize, usize, &[u8])> {
    let mut hasil = Vec::new();
    let n = raw.len();
    let mut p = 0usize;
    while p + 4 <= n {
        let ln = u32::from_le_bytes([raw[p], raw[p + 1], raw[p + 2], raw[p + 3]]) as usize;
        if (1..=16384).contains(&ln) && p + 4 + ln <= n {
            let pad = (4 - ln % 4) % 4;
            let akhir = p + 4 + ln + pad;
            if akhir <= n && raw[p + 4 + ln..akhir].iter().all(|&b| b == 0) {
                let isi = &raw[p + 4..p + 4 + ln];
                // byte kendali (selain tab/baris baru) = bukan teks: biasanya panjang palsu yang menelan data biner
                // berisi string asli; dilewati agar string asli di dalamnya tetap ditemukan
                let bersih = isi.iter().all(|&b| b >= 0x20 || b == b'\t' || b == b'\n' || b == b'\r');
                if bersih && std::str::from_utf8(isi).is_ok() {
                    hasil.push((p, 4 + ln + pad, isi));
                    p = akhir;
                    continue;
                }
            }
        }
        p += 4;
    }
    hasil
}

fn ascii_tampak(b: u8) -> bool {
    (0x20..=0x7e).contains(&b)
}

/// Panjang satu "huruf" UTF-8 longgar di awal `d` (sama dengan pola `[\x20-\x7e]|[\xc2-\xf4][\x80-\xbf]{1,3}`), 0 bila bukan.
fn unit_utf8(d: &[u8]) -> usize {
    match d.first() {
        Some(&b) if ascii_tampak(b) => 1,
        Some(&b) if (0xc2..=0xf4).contains(&b) => {
            let k = d[1..].iter().take(3).take_while(|&&c| (0x80..=0xbf).contains(&c)).count();
            if k == 0 { 0 } else { 1 + k }
        }
        _ => 0,
    }
}

/// Satu huruf Shift-JIS longgar: dua byte, atau ASCII. 0 bila bukan.
fn unit_sjis(d: &[u8]) -> usize {
    match d.first() {
        Some(&b) if ascii_tampak(b) => 1,
        Some(&b) if (0x81..=0x9f).contains(&b) || (0xe0..=0xef).contains(&b) => match d.get(1) {
            Some(&c) if (0x40..=0x7e).contains(&c) || (0x80..=0xfc).contains(&c) => 2,
            _ => 0,
        },
        _ => 0,
    }
}

/// Penghitung syarat minimum kalimat: paling banyak berapa kata (>= 2 huruf) yang mungkin ada, dan porsi hurufnya.
/// Huruf non-ASCII belum diketahui jenisnya, jadi dihitung sebagai "mungkin huruf, mungkin pemisah" (batas atas).
#[derive(Default)]
struct Syarat {
    kata: usize,
    seg: usize,
    seg_ragu: usize,
    huruf: usize,
    bukan_spasi: usize,
    lebar: usize,
}

impl Syarat {
    fn tutup(&mut self) {
        self.kata += match self.seg_ragu {
            0 => usize::from(self.seg >= 2),
            r => ((self.seg + 1) / 3).min(r + 1),
        };
        self.seg = 0;
        self.seg_ragu = 0;
    }

    fn tambah(&mut self, unit: &[u8]) {
        if unit.len() == 1 {
            let b = unit[0];
            if b != b' ' {
                self.bukan_spasi += 1;
            }
            if b.is_ascii_alphabetic() {
                self.huruf += 1;
                self.seg += 1;
            } else {
                self.tutup();
            }
        } else {
            self.bukan_spasi += 1;
            self.huruf += 1;
            self.seg += 1;
            self.seg_ragu += 1;
            if unit.len() >= 3 {
                self.lebar += 1;
            }
        }
    }

    fn mungkin(mut self) -> bool {
        self.tutup();
        self.lebar >= 4 || (self.kata >= 3 && 2 * self.huruf >= self.bukan_spasi)
    }
}

/// Deretan teks di data mentah yang MUNGKIN kalimat: (jenis, byte). jenis 0 = UTF-8 (>= 8 huruf), 1 = UTF-16LE ASCII
/// (>= 8 huruf), 2 = Shift-JIS (>= 6 huruf). Hanya membuang deretan yang pasti bukan kalimat; keputusan akhir tetap di
/// Python, jadi hasilnya sama persis dengan pola regex cadangan di `kalimat_di_data`.
pub fn pindai_kalimat(d: &[u8]) -> Vec<(u8, &[u8])> {
    let mut hasil = Vec::new();
    let n = d.len();
    let mut p = 0;
    while p < n {
        let (mut q, mut k) = (p, 0usize);
        let mut s = Syarat::default();
        loop {
            let u = unit_utf8(&d[q..]);
            if u == 0 {
                break;
            }
            s.tambah(&d[q..q + u]);
            q += u;
            k += 1;
        }
        if k >= 8 && s.mungkin() {
            hasil.push((0, &d[p..q]));
        }
        p = if k == 0 { p + 1 } else { q };
    }
    p = 0;
    while p + 1 < n {
        if d[p + 1] != 0 || !ascii_tampak(d[p]) {
            p += 1;
            continue;
        }
        let mut q = p;
        let mut s = Syarat::default();
        while q + 1 < n && d[q + 1] == 0 && ascii_tampak(d[q]) {
            s.tambah(&d[q..q + 1]);
            q += 2;
        }
        if q - p >= 16 && s.mungkin() {
            hasil.push((1, &d[p..q]));
        }
        p = q;
    }
    p = 0;
    while p < n {
        let (mut q, mut k, mut kana) = (p, 0usize, 0usize);
        loop {
            let u = unit_sjis(&d[q..]);
            if u == 0 {
                break;
            }
            if u == 2 && ((d[q] == 0x82 && d[q + 1] >= 0x9f) || (d[q] == 0x83 && d[q + 1] <= 0x96)) {
                kana += 1;
            }
            q += u;
            k += 1;
        }
        if k < 6 {
            p += 1;
            continue;
        }
        if kana >= 2 {
            hasil.push((2, &d[p..q]));
        }
        p = q;
    }
    hasil
}

#[cfg(test)]
mod uji {
    use super::*;

    fn s(t: &str) -> Vec<u8> {
        let mut v = (t.len() as u32).to_le_bytes().to_vec();
        v.extend_from_slice(t.as_bytes());
        while v.len() % 4 != 0 {
            v.push(0);
        }
        v
    }

    #[test]
    fn pindai() {
        let mut raw = vec![1u8; 28];
        raw.extend(s("Nama"));
        raw.extend(5i32.to_le_bytes());
        raw.extend(s("Halo, apa kabar?"));
        raw.extend(s("こんにちは"));
        let h = unity_pindai(&raw);
        assert_eq!(h.len(), 3);
        assert_eq!(h[1].0, 40);
        assert_eq!(h[1].2, "Halo, apa kabar?".as_bytes());
        assert_eq!(h[2].2, "こんにちは".as_bytes());
    }

    #[test]
    fn panjang_palsu_tidak_menelan_string() {
        // panjang 24 di depan data biner (ada byte 0/kendali) yang di dalamnya berisi string asli
        let mut raw = vec![1u8; 28];
        raw.extend(24u32.to_le_bytes());
        raw.extend([0u8, 0, 0, 0, 2, 0, 0, 0]);
        raw.extend(s("Once upon a"));
        let h = unity_pindai(&raw);
        assert!(h.iter().any(|x| x.2 == "Once upon a".as_bytes()), "{:?}", h);
    }

    #[test]
    fn pindai_kalimat_membuang_yang_pasti_bukan() {
        let mut d = vec![0u8, 1, 2];
        d.extend_from_slice(b"The quick brown fox jumps.");
        d.push(0);
        d.extend_from_slice(b"AAAAAAAAAAAAAAAA");
        d.push(0);
        d.extend_from_slice("これは長い文です".as_bytes());
        d.push(0);
        let h = pindai_kalimat(&d);
        let teks: Vec<&[u8]> = h.iter().filter(|x| x.0 == 0).map(|x| x.1).collect();
        assert_eq!(teks, vec![&b"The quick brown fox jumps."[..], "これは長い文です".as_bytes()]);
        let u16le: Vec<u8> = "Good morning to you".bytes().flat_map(|b| [b, 0]).collect();
        assert_eq!(pindai_kalimat(&u16le), vec![(1u8, &u16le[..])]);
    }
}
