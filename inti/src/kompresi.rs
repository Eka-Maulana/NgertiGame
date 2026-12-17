//! Dekompresi: Zstd (lewat ruzstd, Rust murni) dan FastLZ level 1/2.

use std::io::Read;

pub fn zstd_buka(data: &[u8], batas: usize) -> Result<Vec<u8>, String> {
    let mut src = data;
    let mut dec = ruzstd::decoding::StreamingDecoder::new(&mut src).map_err(|e| e.to_string())?;
    let mut out = Vec::new();
    (&mut dec).take(batas as u64 + 1).read_to_end(&mut out).map_err(|e| e.to_string())?;
    if out.len() > batas {
        return Err("hasil melebihi batas".into());
    }
    Ok(out)
}

pub fn fastlz_buka(src: &[u8], ukuran: usize) -> Result<Vec<u8>, String> {
    if src.is_empty() {
        return Ok(Vec::new());
    }
    let level = (src[0] >> 5) + 1;
    let mut out: Vec<u8> = Vec::with_capacity(ukuran);
    let mut ip = 0usize;
    let ambil = |ip: &mut usize| -> Result<u8, String> {
        let b = *src.get(*ip).ok_or("data FastLZ terpotong")?;
        *ip += 1;
        Ok(b)
    };
    let mut ctrl = (ambil(&mut ip)? & 31) as usize;
    loop {
        if ctrl >= 32 {
            let mut ln = (ctrl >> 5) - 1;
            let mut ofs = (ctrl & 31) << 8;
            let rf: isize;
            if level == 1 {
                if ln == 6 {
                    ln += ambil(&mut ip)? as usize;
                }
                rf = out.len() as isize - ofs as isize - 1 - ambil(&mut ip)? as isize;
            } else {
                if ln == 6 {
                    loop {
                        let c = ambil(&mut ip)?;
                        ln += c as usize;
                        if c != 255 {
                            break;
                        }
                    }
                }
                let code = ambil(&mut ip)? as usize;
                let mut r = out.len() as isize - ofs as isize - code as isize - 1;
                if code == 255 && ofs == (31 << 8) {
                    ofs = ((ambil(&mut ip)? as usize) << 8) + ambil(&mut ip)? as usize;
                    r = out.len() as isize - ofs as isize - 8191 - 1;
                }
                rf = r;
            }
            if rf < 0 {
                return Err("data FastLZ rusak".into());
            }
            let mut r = rf as usize;
            for _ in 0..ln + 3 {
                let b = out[r];
                out.push(b);
                r += 1;
            }
        } else {
            let n = ctrl + 1;
            let lit = src.get(ip..ip + n).ok_or("data FastLZ terpotong")?;
            out.extend_from_slice(lit);
            ip += n;
        }
        if ip >= src.len() {
            break;
        }
        ctrl = ambil(&mut ip)? as usize;
        if out.len() > ukuran {
            return Err("hasil FastLZ melebihi ukuran".into());
        }
    }
    if out.len() != ukuran {
        return Err("ukuran hasil FastLZ tidak cocok".into());
    }
    Ok(out)
}

#[cfg(test)]
mod uji {
    use super::*;

    #[test]
    fn fastlz_literal_dan_salin() {
        // literal "abc" lalu salin 6 byte dari jarak 3 -> "abcabcabc"
        let src = [2u8, b'a', b'b', b'c', (4 << 5), 2];
        assert_eq!(fastlz_buka(&src, 9).unwrap(), b"abcabcabc");
    }
}
