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
                if std::str::from_utf8(isi).is_ok() {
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
}
