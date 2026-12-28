//! Dekompresi: Zstd (lewat ruzstd, Rust murni), Brotli (crate brotli, Rust murni) dan FastLZ level 1/2.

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

/// Oodle (Kraken, Mermaid, Selkie, Leviathan, LZNA, Bitknit) lewat crate oozextract. `ukuran` = ukuran hasil yang tercatat di arsip.
pub fn oodle_buka(data: &[u8], ukuran: usize) -> Result<Vec<u8>, String> {
    let mut out = Vec::new();
    out.try_reserve_exact(ukuran).map_err(|e| e.to_string())?;
    out.resize(ukuran, 0);
    let n = oozextract::Extractor::new().read_from_slice(data, &mut out).map_err(|e| e.to_string())?;
    if n != ukuran {
        return Err("ukuran hasil Oodle tidak cocok".into());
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

/// Brotli: buka (.unityweb WebGL). `batas` = ukuran hasil maksimum yang diizinkan.
pub fn brotli_buka(data: &[u8], batas: usize) -> Result<Vec<u8>, String> {
    let mut dec = brotli::Decompressor::new(data, 64 * 1024);
    let mut out = Vec::new();
    (&mut dec).take(batas as u64 + 1).read_to_end(&mut out).map_err(|e| e.to_string())?;
    if out.len() > batas {
        return Err("hasil melebihi batas".into());
    }
    Ok(out)
}

/// Brotli: kemas dengan kualitas `kualitas` (0..11; Unity WebGL memakai 5 agar cepat) dan jendela `lgwin` bit.
/// `metadata` (boleh kosong) ditulis sebagai meta-blok metadata di awal aliran, seperti komentar
/// "UnityWeb Compressed Content (brotli)" yang dipakai loader WebGL Unity untuk mengenali isi terkompresi.
pub fn brotli_kemas(data: &[u8], kualitas: u32, lgwin: u32, metadata: &[u8]) -> Result<Vec<u8>, String> {
    use brotli::enc::encode::{BrotliEncoderOperation as Op, BrotliEncoderParameter as Par, BrotliEncoderStateStruct};
    use brotli::enc::{interface, StandardAlloc};
    let lgwin = if lgwin == 0 { 22 } else { lgwin.clamp(10, 24) };
    let mut st = BrotliEncoderStateStruct::new(StandardAlloc::default());
    st.set_parameter(Par::BROTLI_PARAM_QUALITY, kualitas.min(11));
    st.set_parameter(Par::BROTLI_PARAM_LGWIN, lgwin);
    let mut nop = |_d: &mut interface::PredictionModeContextMap<interface::InputReferenceMut>,
                   _c: &mut [interface::StaticCommand],
                   _m: interface::InputPair,
                   _a: &mut StandardAlloc| ();
    let mut out = Vec::new();
    let mut buf = vec![0u8; 64 * 1024];
    let mut total = None;
    let mut jalan = |st: &mut BrotliEncoderStateStruct<StandardAlloc>, op: Op, masuk: &[u8], out: &mut Vec<u8>,
                     selesai: &dyn Fn(&BrotliEncoderStateStruct<StandardAlloc>, usize) -> bool| -> Result<(), String> {
        let mut sisa = masuk.len();
        let mut posisi = 0usize;
        loop {
            let mut avail_out = buf.len();
            let mut off_out = 0usize;
            let ok = st.compress_stream(op, &mut sisa, masuk, &mut posisi, &mut avail_out, &mut buf, &mut off_out,
                                        &mut total, &mut nop);
            out.extend_from_slice(&buf[..off_out]);
            if !ok {
                return Err("kompresi Brotli gagal".into());
            }
            if selesai(st, sisa) {
                return Ok(());
            }
        }
    };
    if !metadata.is_empty() {
        if metadata.len() > 1 << 24 {
            return Err("metadata terlalu besar".into());
        }
        jalan(&mut st, Op::BROTLI_OPERATION_EMIT_METADATA, metadata, &mut out,
              &|st, sisa| sisa == 0 && !st.has_more_output())?;
    }
    jalan(&mut st, Op::BROTLI_OPERATION_FINISH, data, &mut out, &|st, _| st.is_finished())?;
    Ok(out)
}

#[cfg(test)]
mod uji_brotli {
    #[test]
    fn bolak_balik() {
        let teks: Vec<u8> = (0..20000u32).flat_map(|i| format!("baris {} teks Unity\n", i % 97).into_bytes()).collect();
        let k = super::brotli_kemas(&teks, 5, 0, b"").unwrap();
        assert!(k.len() < teks.len() / 4);
        assert_eq!(super::brotli_buka(&k, teks.len()).unwrap(), teks);
        assert!(super::brotli_buka(&k, 10).is_err());
        let km = super::brotli_kemas(&teks, 5, 22, b"UnityWeb Compressed Content (brotli)").unwrap();
        assert_eq!(&km[0x20..0x26], b"brotli");
        assert_eq!(super::brotli_buka(&km, teks.len()).unwrap(), teks);
    }
}


/// LZ4 blok tanpa kepala ukuran (blok bundle UnityFS). Hasil dibaca balik untuk memastikan benar.
pub fn lz4_kemas(data: &[u8]) -> Result<Vec<u8>, String> {
    let k = lz4_flex::block::compress(data);
    match lz4_flex::block::decompress(&k, data.len()) {
        Ok(v) if v == data => Ok(k),
        _ => Err("lz4 tidak cocok saat dibaca balik".into()),
    }
}

/// Buka blok LZ4 langsung ke penampung milik pemanggil (ukuran hasil sudah diketahui dari bundle). -> jumlah byte.
pub fn lz4_buka_ke(src: &[u8], dst: &mut [u8]) -> Result<usize, String> {
    lz4_flex::block::decompress_into(src, dst).map_err(|e| e.to_string())
}

#[cfg(test)]
mod uji_lz4 {
    #[test]
    fn lz4_bolak_balik() {
        let d: Vec<u8> = (0..200_000u32).map(|i| (i % 251) as u8 ^ ((i / 1000) as u8)).collect();
        let k = super::lz4_kemas(&d).unwrap();
        assert!(k.len() < d.len());
        assert_eq!(lz4_flex::block::decompress(&k, d.len()).unwrap(), d);
        let mut o = vec![0u8; d.len()];
        assert_eq!(super::lz4_buka_ke(&k, &mut o).unwrap(), d.len());
        assert_eq!(o, d);
        assert!(super::lz4_buka_ke(&k, &mut o[..d.len() / 2]).is_err());
    }
}

#[cfg(test)]
mod uji_oodle {
    #[test]
    fn oodle_blok_utuh() {
        let isi: Vec<u8> = (0..70_000u32).map(|i| (i % 251) as u8).collect();
        let mut u = vec![0x4C, 0x06];
        u.extend_from_slice(&isi);
        assert_eq!(super::oodle_buka(&u, isi.len()).unwrap(), isi);
        assert!(super::oodle_buka(&u[..100], isi.len()).is_err());
        assert!(super::oodle_buka(b"bukan data oodle", 5000).is_err());
    }
}
