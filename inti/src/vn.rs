//! Kompresi skrip visual novel: LZSS Siglus (buka + kemas), LZSS AGE/Eushully, LZW Escu:de, DSC BGI.
//!
//! Setiap fungsi meniru jalur Python di `penerjemah_bagian/` byte demi byte. Aturannya: bila jalur Python
//! akan gagal atau berperilaku aneh (indeks negatif, data terpotong), fungsi di sini mengembalikan `Err`,
//! lalu Python menjalankan jalurnya sendiri. Jadi hasil yang dipakai selalu sama dengan hasil Python.

pub type Hasil = Result<Vec<u8>, &'static str>;

fn u32le(b: &[u8], p: usize) -> Option<u32> {
    b.get(p..p + 4).map(|x| u32::from_le_bytes([x[0], x[1], x[2], x[3]]))
}

// ---------------------------------------------------------------- Siglus

/// Dekompres LZSS Siglus (`lzss_sig_buka`). `batas` = keluaran maksimum (usize::MAX = semua).
pub fn sig_lzss_buka(src: &[u8], batas: usize) -> Hasil {
    if src.len() < 8 {
        return Err("LZSS terlalu pendek");
    }
    let asli = u32le(src, 4).unwrap() as usize;
    if asli > 0x4000_0000 {
        return Err("ukuran LZSS tidak wajar");
    }
    let tuju = asli.min(batas);
    let mut out: Vec<u8> = Vec::with_capacity(tuju.min(1 << 24));
    let n = src.len();
    let mut si = 8usize;
    while out.len() < tuju {
        if si >= n {
            return Err("LZSS: data habis");
        }
        let fl = src[si];
        si += 1;
        for bit in 0..8 {
            if out.len() >= tuju {
                break;
            }
            if fl & (1 << bit) != 0 {
                if si >= n {
                    return Err("LZSS: data habis");
                }
                out.push(src[si]);
                si += 1;
            } else {
                if si + 2 > n {
                    return Err("LZSS: data habis");
                }
                let tok = src[si] as usize | (src[si + 1] as usize) << 8;
                si += 2;
                let (off, ln) = (tok >> 4, (tok & 15) + 2);
                let o = out.len();
                if off == 0 || off > o {
                    return Err("LZSS: referensi mundur salah");
                }
                let st = o - off;
                for j in 0..ln {
                    let b = out[st + j];
                    out.push(b);
                }
            }
        }
    }
    out.truncate(tuju);
    Ok(out)
}

pub const SIG_JENDELA: usize = 4095;
pub const SIG_MAKS: usize = 17;
pub const SIG_RANTAI: usize = 64;

/// Kemas LZSS Siglus sungguhan (`lzss_sig_kemas`): rakus, cocokan terpanjang dalam jendela 4095 byte
/// (panjang 2..17), seri dimenangkan jarak terdekat, rantai hash 2 byte diperiksa paling banyak 64 calon.
pub fn sig_lzss_kemas(d: &[u8]) -> Vec<u8> {
    let n = d.len();
    let mut out = vec![0u8; 8];
    out.reserve(n + n / 8 + 16);
    let mut kepala = vec![usize::MAX; 1 << 16];
    let mut sebelum = vec![usize::MAX; n];
    let masuk = |p: usize, kepala: &mut Vec<usize>, sebelum: &mut Vec<usize>| {
        if p + 1 < n {
            let k = d[p] as usize | (d[p + 1] as usize) << 8;
            sebelum[p] = kepala[k];
            kepala[k] = p;
        }
    };
    let mut i = 0usize;
    while i < n {
        let posisi_tanda = out.len();
        out.push(0);
        let mut tanda = 0u8;
        for bit in 0..8 {
            if i >= n {
                break;
            }
            let (mut panjang, mut jarak) = (0usize, 0usize);
            if i + 1 < n {
                let batas = SIG_MAKS.min(n - i);
                let mut j = kepala[d[i] as usize | (d[i + 1] as usize) << 8];
                let mut coba = 0;
                while j != usize::MAX && i - j <= SIG_JENDELA && coba < SIG_RANTAI {
                    if d[j + panjang] == d[i + panjang] {
                        let mut l = 2;
                        while l < batas && d[j + l] == d[i + l] {
                            l += 1;
                        }
                        if l > panjang {
                            panjang = l;
                            jarak = i - j;
                            if l == batas {
                                break;
                            }
                        }
                    }
                    j = sebelum[j];
                    coba += 1;
                }
            }
            if panjang >= 2 {
                let tok = (jarak << 4) | (panjang - 2);
                out.push(tok as u8);
                out.push((tok >> 8) as u8);
                for k in 0..panjang {
                    masuk(i + k, &mut kepala, &mut sebelum);
                }
                i += panjang;
            } else {
                tanda |= 1 << bit;
                out.push(d[i]);
                masuk(i, &mut kepala, &mut sebelum);
                i += 1;
            }
        }
        out[posisi_tanda] = tanda;
    }
    let total = out.len() as u32;
    out[0..4].copy_from_slice(&total.to_le_bytes());
    out[4..8].copy_from_slice(&(n as u32).to_le_bytes());
    out
}

// ---------------------------------------------------------------- AGE / Eushully

/// LZSS arsip AGE (`_age_lzss`): jendela 4096 mulai 0xFEE, bit tanda 1 = literal. Tidak pernah gagal.
pub fn age_lzss(d: &[u8], off: usize, n: usize) -> Vec<u8> {
    let mut out = Vec::new();
    let mut fr = [0u8; 0x1000];
    let mut fp = 0xFEEusize;
    let akhir = d.len().min(off.saturating_add(n));
    let mut i = off;
    while i < akhir {
        let c = d[i];
        i += 1;
        for b in 0..8 {
            if i >= akhir {
                break;
            }
            if (c >> b) & 1 != 0 {
                let v = d[i];
                i += 1;
                out.push(v);
                fr[fp & 0xFFF] = v;
                fp += 1;
            } else {
                if i + 2 > akhir {
                    break;
                }
                let (lo, hi) = (d[i] as usize, d[i + 1] as usize);
                i += 2;
                let (o, ln) = (lo | (hi & 0xF0) << 4, (hi & 0xF) + 3);
                for k in 0..ln {
                    let v = fr[(o + k) & 0xFFF];
                    out.push(v);
                    fr[fp & 0xFFF] = v;
                    fp += 1;
                }
            }
        }
    }
    out
}

// ---------------------------------------------------------------- Escu:de

/// LZW 'acp' Escu:de (`esc_lzw_buka`). Data harus berawalan "acp" dan minimal 8 byte (dicek pemanggil).
pub fn esc_lzw_buka(d: &[u8]) -> Hasil {
    if d.len() < 8 || &d[..3] != b"acp" {
        return Err("bukan acp");
    }
    let uk = u32::from_be_bytes([d[4], d[5], d[6], d[7]]) as usize;
    let mut out: Vec<u8> = Vec::with_capacity(uk.min(1 << 24));
    let mut bit = 64usize;
    let total = d.len() * 8;
    let mut kamus: Vec<usize> = Vec::new();
    let mut lebar = 9usize;
    while out.len() < uk {
        if lebar > 64 {
            return Err("lebar kode LZW tidak wajar");
        }
        if bit + lebar > total {
            return Err("data LZW habis");
        }
        let mut t: u64 = 0;
        for _ in 0..lebar {
            t = (t << 1) | ((d[bit >> 3] >> (7 - (bit & 7))) & 1) as u64;
            bit += 1;
        }
        if t == 0x100 {
            break;
        }
        if t == 0x101 {
            lebar += 1;
            continue;
        }
        if t == 0x102 {
            lebar = 9;
            kamus.clear();
            continue;
        }
        kamus.push(out.len());
        if t < 0x100 {
            out.push(t as u8);
        } else {
            let t = t - 0x103;
            if t + 1 >= kamus.len() as u64 {
                return Err("token LZW rusak");
            }
            let t = t as usize;
            let s = kamus[t];
            let n = (uk - out.len()).min(kamus[t + 1] - s + 1);
            for k in 0..n {
                let b = out[s + k];
                out.push(b);
            }
        }
    }
    Ok(out)
}

// ---------------------------------------------------------------- BGI / Ethornell

#[derive(Clone, Copy)]
enum Simpul {
    Kosong,
    Daun(usize),
    Cabang(usize, usize),
}

fn taruh(simpul: &mut Vec<Simpul>, i: usize, s: Simpul) {
    if simpul.len() <= i {
        simpul.resize(i + 1, Simpul::Kosong);
    }
    simpul[i] = s;
}

/// 'DSC FORMAT 1.00' (`dsc_buka`): Huffman dengan tabel kedalaman teracak + LZ jarak 12 bit.
pub fn dsc_buka(b: &[u8]) -> Hasil {
    if b.len() < 0x220 {
        return Err("DSC terlalu pendek");
    }
    let magic = ((b[0] as u32) | (b[1] as u32) << 8) << 16;
    let mut kunci = u32le(b, 0x10).unwrap();
    let ukuran = u32le(b, 0x14).unwrap() as usize;
    let jml = u32le(b, 0x18).unwrap() as usize;
    let mut kodes: Vec<(u8, usize)> = Vec::new();
    for i in 0..512 {
        let v0 = 20021u32.wrapping_mul(kunci & 0xffff);
        let mut v1 = (magic | (kunci >> 16)).wrapping_mul(20021).wrapping_add(kunci.wrapping_mul(346));
        v1 = (v1.wrapping_add(v0 >> 16)) & 0xffff;
        kunci = (v1 << 16).wrapping_add(v0 & 0xffff).wrapping_add(1);
        let dk = b[0x20 + i].wrapping_sub(v1 as u8);
        if dk != 0 {
            kodes.push((dk, i));
        }
    }
    kodes.sort();
    let mut simpul: Vec<Simpul> = Vec::new();
    let mut letak: [Vec<usize>; 2] = [vec![0], Vec::new()];
    let (mut nxt, mut perlu, mut kedalaman, mut sisi, mut n) = (1usize, 1usize, 0usize, 0usize, 0usize);
    while n < kodes.len() {
        let cur = sisi;
        sisi ^= 1;
        let mut ada = 0usize;
        while n < kodes.len() && kodes[n].0 as usize == kedalaman {
            let t = *letak[cur].get(ada).ok_or("pohon DSC rusak")?;
            taruh(&mut simpul, t, Simpul::Daun(kodes[n].1));
            ada += 1;
            n += 1;
        }
        if n >= kodes.len() {
            break;
        }
        let buat = perlu.checked_sub(ada).ok_or("pohon DSC rusak")?;
        if buat * 2 > 2 * (kodes.len() - n) + 512 {
            return Err("pohon DSC rusak");
        }
        let mut baru = vec![0usize; buat * 2];
        for i in 0..buat {
            baru[2 * i] = nxt;
            baru[2 * i + 1] = nxt + 1;
            let t = *letak[cur].get(ada + i).ok_or("pohon DSC rusak")?;
            taruh(&mut simpul, t, Simpul::Cabang(nxt, nxt + 1));
            nxt += 2;
        }
        letak[sisi] = baru;
        kedalaman += 1;
        perlu = buat * 2;
        if kedalaman > 256 {
            return Err("pohon DSC rusak");
        }
    }
    let data = &b[0x220..];
    let nbit = data.len() * 8;
    let ambil_bit = |pos: usize| (data[pos >> 3] >> (7 - (pos & 7))) & 1;
    let ambil = |s: &Vec<Simpul>, i: usize| -> Result<Simpul, &'static str> {
        match s.get(i) {
            Some(Simpul::Kosong) | None => Err("pohon DSC rusak"),
            Some(x) => Ok(*x),
        }
    };
    let mut pos = 0usize;
    let mut out: Vec<u8> = Vec::with_capacity(ukuran.min(1 << 24));
    for _ in 0..jml {
        let mut node = ambil(&simpul, 0)?;
        let kode = loop {
            match node {
                Simpul::Cabang(a, c) => {
                    if pos >= nbit {
                        return Err("data DSC terpotong");
                    }
                    node = ambil(&simpul, if ambil_bit(pos) == 1 { c } else { a })?;
                    pos += 1;
                }
                Simpul::Daun(k) => break k,
                Simpul::Kosong => return Err("pohon DSC rusak"),
            }
        };
        if kode >= 256 {
            if pos + 12 > nbit {
                break;
            }
            let mut off = 0usize;
            for k in 0..12 {
                off = (off << 1) | ambil_bit(pos + k) as usize;
            }
            let off = off + 2;
            pos += 12;
            let cnt = (kode & 0xff) + 2;
            if off > out.len() {
                return Err("referensi DSC salah");
            }
            let src = out.len() - off;
            for k in 0..cnt {
                let v = out[src + k];
                out.push(v);
            }
        } else {
            out.push(kode as u8);
        }
    }
    out.truncate(ukuran);
    Ok(out)
}

#[cfg(test)]
mod uji {
    use super::*;

    #[test]
    fn siglus_kemas_buka_bolak_balik() {
        let mut d = Vec::new();
        for i in 0..20000u32 {
            d.extend_from_slice(format!("baris {} halo halo halo\n", i % 97).as_bytes());
        }
        d.extend((0..3000u32).map(|i| (i.wrapping_mul(2654435761) >> 13) as u8));
        let k = sig_lzss_kemas(&d);
        assert!(k.len() < d.len() / 2, "harus benar-benar terkompres");
        assert_eq!(u32le(&k, 0).unwrap() as usize, k.len());
        assert_eq!(sig_lzss_buka(&k, usize::MAX).unwrap(), d);
        assert_eq!(sig_lzss_buka(&k, 10).unwrap(), &d[..10]);
        assert_eq!(sig_lzss_buka(&sig_lzss_kemas(b""), usize::MAX).unwrap(), b"");
        assert_eq!(sig_lzss_buka(&sig_lzss_kemas(b"a"), usize::MAX).unwrap(), b"a");
        assert!(sig_lzss_buka(&k[..k.len() - 3], usize::MAX).is_err());
    }

    #[test]
    fn age_literal() {
        // tanda 0xFF lalu 3 literal
        assert_eq!(age_lzss(&[0xFF, b'a', b'b', b'c'], 0, 4), b"abc");
        // literal 'a' lalu salin 3 dari jendela posisi 0xFEE
        assert_eq!(age_lzss(&[0x01, b'a', 0xEE, 0xF0], 0, 4), b"aaaa");
    }

    #[test]
    fn lzw_literal() {
        // "acp" + ukuran 2 (big endian) + kode 9 bit 'h' 'i' + akhir
        let mut bits: u64 = 0;
        let mut nb = 0;
        for v in [b'h' as u64, b'i' as u64, 0x100] {
            bits = (bits << 9) | v;
            nb += 9;
        }
        bits <<= 32 - nb;
        let mut d = b"acp\0\0\0\0\x02".to_vec();
        d.extend_from_slice(&(bits as u32).to_be_bytes());
        assert_eq!(esc_lzw_buka(&d).unwrap(), b"hi");
    }
}
