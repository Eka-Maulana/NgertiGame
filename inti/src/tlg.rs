//! Gambar KiriKiri TLG5 / TLG6 -> piksel BGRA (meniru `_tlg5` / `_tlg6` di penjelajah.py byte demi byte).
//!
//! Bila data tidak wajar (terpotong, indeks keluar batas, kode filter tak dikenal), fungsi mengembalikan `Err`
//! dan Python memakai jalurnya sendiri, jadi hasil yang dipakai selalu sama dengan Python.

pub type Hasil = Result<Vec<u8>, &'static str>;
const BATAS_PIKSEL: usize = 1 << 28;

fn i32le(b: &[u8], p: usize) -> Result<i32, &'static str> {
    b.get(p..p + 4)
        .map(|x| i32::from_le_bytes([x[0], x[1], x[2], x[3]]))
        .ok_or("data TLG terpotong")
}

/// Irisan b[p:p+n] ala Python untuk n >= 0 (dipotong di akhir data, kosong bila p di luar).
fn iris(b: &[u8], p: usize, n: usize) -> &[u8] {
    if p >= b.len() {
        &[]
    } else {
        &b[p..b.len().min(p.saturating_add(n))]
    }
}

/// LZSS TLG (jendela 4096). -> (keluaran persis `outlen` byte, r baru)
fn slide(inbuf: &[u8], outlen: usize, text: &mut [u8; 4096], mut r: usize) -> Result<(Vec<u8>, usize), &'static str> {
    let mut out = vec![0u8; outlen];
    let (mut o, mut i) = (0usize, 0usize);
    let mut flags: u32 = 0;
    let n = inbuf.len();
    let ambil = |i: usize| inbuf.get(i).copied().ok_or("data TLG terpotong");
    while i < n && o < outlen {
        flags >>= 1;
        if flags & 256 == 0 {
            flags = inbuf[i] as u32 | 0xff00;
            i += 1;
            if i >= n {
                break;
            }
        }
        if flags & 1 != 0 {
            let (b0, b1) = (ambil(i)? as usize, ambil(i + 1)? as usize);
            let mut mpos = b0 | ((b1 & 0xf) << 8);
            let mut mlen = ((b1 & 0xf0) >> 4) + 3;
            i += 2;
            if mlen == 18 {
                mlen += ambil(i)? as usize;
                i += 1;
            }
            for _ in 0..mlen {
                let c = text[mpos];
                if o < outlen {
                    out[o] = c;
                }
                o += 1;
                text[r] = c;
                mpos = (mpos + 1) & 4095;
                r = (r + 1) & 4095;
            }
        } else {
            let c = inbuf[i];
            i += 1;
            out[o] = c;
            o += 1;
            text[r] = c;
            r = (r + 1) & 4095;
        }
    }
    Ok((out, r))
}

/// TLG5: `p` = awal data blok (sesudah kepala). -> BGRA w*h*4
pub fn tlg5(b: &[u8], p: usize, w: usize, h: usize, warna: usize) -> Hasil {
    if w == 0 || h == 0 || w.saturating_mul(h) > BATAS_PIKSEL || warna < 3 {
        return Err("ukuran TLG5 tidak didukung");
    }
    let tb = i32le(b, p)?;
    if tb <= 0 {
        return Err("tinggi blok TLG5 salah");
    }
    let tb = tb as usize;
    let mut p = p + 4;
    let jml_blok = (h - 1) / tb + 1;
    p += 4 * jml_blok;
    let mut gambar = vec![0u8; w * h * 4];
    let mut text = [0u8; 4096];
    let mut r = 0usize;
    let mut baris_atas: Option<usize> = None;
    let mut yb = 0;
    while yb < h {
        let ylim = h.min(yb + tb);
        let n = (ylim - yb) * w;
        let mut kanal: Vec<Vec<u8>> = Vec::with_capacity(warna);
        for _ in 0..warna {
            let tanda = *b.get(p).ok_or("data TLG terpotong")?;
            let size = i32le(b, p + 1)?;
            if size < 0 {
                return Err("ukuran kanal TLG5 salah");
            }
            let size = size as usize;
            p += 5;
            let isi = iris(b, p, size);
            let buf = if tanda == 0 {
                let (o, r2) = slide(isi, n, &mut text, r)?;
                r = r2;
                o
            } else {
                isi.to_vec()
            };
            p += size;
            kanal.push(buf);
        }
        if kanal[..3].iter().any(|k| k.len() < n) || (warna == 4 && kanal[3].len() < n) {
            return Err("kanal TLG5 terpotong");
        }
        let (k0, k1, k2) = (&kanal[0], &kanal[1], &kanal[2]);
        let k3 = if warna == 4 { Some(&kanal[3]) } else { None };
        for y in yb..ylim {
            let o = (y - yb) * w;
            let dst = y * w * 4;
            let (mut p0, mut p1, mut p2, mut p3) = (0u8, 0u8, 0u8, 0u8);
            for x in 0..w {
                let c1 = k1[o + x];
                let c0 = k0[o + x].wrapping_add(c1);
                let c2 = k2[o + x].wrapping_add(c1);
                p0 = p0.wrapping_add(c0);
                p1 = p1.wrapping_add(c1);
                p2 = p2.wrapping_add(c2);
                if let Some(k3) = k3 {
                    p3 = p3.wrapping_add(k3[o + x]);
                }
                let d = dst + x * 4;
                match baris_atas {
                    None => {
                        gambar[d] = p0;
                        gambar[d + 1] = p1;
                        gambar[d + 2] = p2;
                        gambar[d + 3] = if k3.is_some() { p3 } else { 255 };
                    }
                    Some(ba) => {
                        let u = ba + x * 4;
                        gambar[d] = p0.wrapping_add(gambar[u]);
                        gambar[d + 1] = p1.wrapping_add(gambar[u + 1]);
                        gambar[d + 2] = p2.wrapping_add(gambar[u + 2]);
                        gambar[d + 3] = if k3.is_some() { p3.wrapping_add(gambar[u + 3]) } else { 255 };
                    }
                }
            }
            baris_atas = Some(dst);
        }
        yb += tb;
    }
    Ok(gambar)
}

const GOLOMB: [[usize; 9]; 4] = [
    [3, 7, 15, 27, 63, 108, 223, 448, 130],
    [3, 5, 13, 24, 51, 95, 192, 384, 257],
    [2, 5, 12, 21, 39, 86, 155, 320, 384],
    [2, 3, 9, 18, 33, 61, 129, 258, 511],
];

fn tabel_golomb() -> Vec<[u8; 4]> {
    let mut t = vec![[0u8; 4]; 4 * 2 * 128];
    for n in 0..4 {
        let mut a = 0;
        for i in 0..9 {
            for _ in 0..GOLOMB[n][i] {
                t[a][n] = i as u8;
                a += 1;
            }
        }
    }
    t
}

/// Nilai golomb TLG6 (tiruan `_tlg6_golomb`).
fn golomb(data: &[u8], jml: usize, tabel: &[[u8; 4]]) -> Result<Vec<u8>, &'static str> {
    let mut bits = data.to_vec();
    bits.extend_from_slice(&[0u8; 16]);
    let pj = bits.len();
    let u32_ = |i: usize| -> u64 {
        let mut v = 0u64;
        for k in 0..4 {
            if let Some(&x) = bits.get(i + k) {
                v |= (x as u64) << (8 * k);
            }
        }
        v
    };
    let mut out = vec![0u8; jml];
    let (mut n, mut a) = (3i32, 0u64);
    let (mut bi, mut bp) = (0usize, 1usize);
    let mut nol = bits[0] & 1 == 0;
    let mut px: u64 = 0;
    while px < jml as u64 {
        // gamma
        let mut hitung = 0usize;
        let b;
        loop {
            let t = (u32_(bi) >> bp) & 4095;
            if t != 0 {
                b = t.trailing_zeros() as usize + 1;
                hitung += b;
                break;
            }
            hitung += 12;
            bp += 12;
            bi += bp >> 3;
            bp &= 7;
            if bi >= pj {
                return Err("data TLG6 terpotong");
            }
        }
        bp += b;
        bi += bp >> 3;
        bp &= 7;
        let bc = hitung - 1;
        if bc >= 62 {
            return Err("nilai golomb TLG6 tidak wajar");
        }
        let count = (1u64 << bc) + ((u32_(bi) >> bp) & ((1u64 << bc) - 1));
        bp += bc;
        bi += bp >> 3;
        bp &= 7;
        if nol {
            px += count;
        } else {
            for _ in 0..count {
                if a >= tabel.len() as u64 {
                    return Err("indeks golomb TLG6 di luar tabel");
                }
                let k = tabel[a as usize][n as usize] as u32;
                let mut t = u32_(bi) >> bp;
                let (b, bc): (u32, u64);
                if t != 0 {
                    let bb;
                    let mut cc = 0u64;
                    loop {
                        let tt = t & 4095;
                        if tt != 0 {
                            bb = tt.trailing_zeros() + 1;
                            cc += bb as u64;
                            break;
                        }
                        cc += 12;
                        bp += 12;
                        bi += bp >> 3;
                        bp &= 7;
                        t = u32_(bi) >> bp;
                    }
                    b = bb;
                    bc = cc - 1;
                } else {
                    bi += 5;
                    bc = *bits.get(bi - 1).ok_or("data TLG6 terpotong")? as u64;
                    bp = 0;
                    t = u32_(bi);
                    b = 0;
                }
                let v = (bc << k) + ((t >> b) & ((1u64 << k) - 1));
                let sign = (v & 1) as i64 - 1;
                let v = v >> 1;
                a += v;
                if px < jml as u64 {
                    out[px as usize] = (((v as i64) ^ sign) + sign + 1) as u8;
                }
                px += 1;
                bp += (b + k) as usize;
                bi += bp >> 3;
                bp &= 7;
                n -= 1;
                if n < 0 {
                    a >>= 1;
                    n = 3;
                }
            }
        }
        nol = !nol;
    }
    Ok(out)
}

#[inline]
fn med(a: u32, b: u32, c: u32, v: u32) -> u32 {
    let mut h = 0u32;
    for s in [0, 8, 16, 24] {
        let (x, y, z) = ((a >> s) & 255, (b >> s) & 255, (c >> s) & 255);
        let (lo, hi) = if x < y { (x, y) } else { (y, x) };
        let m = if z >= hi {
            lo
        } else if z <= lo {
            hi
        } else {
            x + y - z
        };
        h |= ((m + ((v >> s) & 255)) & 255) << s;
    }
    h
}

#[inline]
fn avg(a: u32, b: u32, v: u32) -> u32 {
    let mut h = 0u32;
    for s in [0, 8, 16, 24] {
        let m = (((a >> s) & 255) + ((b >> s) & 255) + 1) >> 1;
        h |= ((m + ((v >> s) & 255)) & 255) << s;
    }
    h
}

fn korelasi(v: u32, kode: usize) -> Result<u32, &'static str> {
    let (r, g, b) = ((v >> 16) & 255, (v >> 8) & 255, v & 255);
    let (r2, g2, b2) = match kode {
        0 => (r, g, b),
        1 => (r + g, g, b + g),
        2 => (r + b + g, g + b, b),
        3 => (r, g + r, b + r + g),
        4 => (2 * r + b + g, g + b + r, b + r),
        5 => (r, g + b + r, b + r),
        6 => (r, g, b + g),
        7 => (r, g + b, b),
        8 => (r + g, g, b),
        9 => (r + b, g + r + b, b + g + r + b),
        10 => (r, g + r, b + r),
        11 => (r + b, g + b, b),
        12 => (r + b, g + r + b, b),
        13 => (r + b + g, g + r + b + g, b + g),
        14 => (2 * r + b + g, g + r, b + g + r),
        15 => (r + 2 * b, g + 2 * b, b),
        _ => return Err("filter warna TLG6 tidak dikenal"),
    };
    Ok((v & 0xff00_0000) | ((r2 & 255) << 16) | ((g2 & 255) << 8) | (b2 & 255))
}

/// TLG6: `p` = posisi max_bit_length (sesudah kepala). -> BGRA w*h*4
pub fn tlg6(b: &[u8], p: usize, w: usize, h: usize, warna: usize) -> Hasil {
    if w == 0 || h == 0 || w.saturating_mul(h) > BATAS_PIKSEL || !(1..=4).contains(&warna) {
        return Err("ukuran TLG6 tidak didukung");
    }
    let mut p = p + 4;
    let xbc = (w - 1) / 8 + 1;
    let ybc = (h - 1) / 8 + 1;
    let main_count = w / 8;
    let fraction = w - main_count * 8;
    let mut text = [0u8; 4096];
    let mut q = 0;
    for i in 0..32u8 {
        for j in 0..16u8 {
            for v in [i, i, i, i, j, j, j, j] {
                text[q] = v;
                q += 1;
            }
        }
    }
    let n = i32le(b, p)?;
    if n < 0 {
        return Err("ukuran filter TLG6 salah");
    }
    let n = n as usize;
    p += 4;
    let (ft, _) = slide(iris(b, p, n), xbc * ybc, &mut text, 0)?;
    p += n;
    let tabel = tabel_golomb();
    let nol_warna: u32 = if warna == 3 { 0xff00_0000 } else { 0 };
    let mut img = vec![0u32; w * h];
    let awal = vec![nol_warna; w];
    let mut prev_img = false;
    let mut prev_i = 0usize;
    let mut y = 0;
    while y < h {
        let ylim = h.min(y + 8);
        let jml = (ylim - y) * w;
        let mut pix = vec![0u32; jml + 1];
        for c in 0..warna {
            let bl = i32le(b, p)? as u32;
            p += 4;
            let metode = (bl >> 30) & 3;
            let bl = (bl & 0x3fff_ffff) as usize;
            let nb = (bl + 7) / 8;
            let bits = iris(b, p, nb);
            p += nb;
            if metode != 0 {
                return Err("metode entropi TLG6 belum didukung");
            }
            let nilai = golomb(bits, jml, &tabel)?;
            if c == 0 && warna != 1 {
                for i in 0..jml {
                    pix[i] = nilai[i] as u32;
                }
            } else {
                let geser = c * 8;
                let mask = !(0xffu32 << geser);
                for i in 0..jml {
                    pix[i] = (pix[i] & mask) | ((nilai[i] as u32) << geser);
                }
            }
        }
        if warna == 1 {
            for v in pix.iter_mut() {
                *v *= 0x010101;
            }
        }
        let ftb = (y / 8) * xbc;
        let skip = ((ylim - y) * 8) as i64;
        for yy in y..ylim {
            let cur = yy * w;
            let arah = (yy & 1) ^ 1;
            let oddskip = (ylim as i64 - yy as i64 - 1) - (yy as i64 - y as i64);
            for (sb, bl, lebar_awal) in [(0usize, main_count, w.min(8)), (main_count, xbc, fraction.min(8))] {
                if sb >= bl {
                    continue;
                }
                let mut inp = (lebar_awal * (yy - y)) as i64;
                let (mut pi, mut ci, mut pp, mut up);
                {
                    let prev = |i: usize| -> Result<u32, &'static str> {
                        if prev_img { img.get(i) } else { awal.get(i) }.copied().ok_or("TLG6 rusak")
                    };
                    if sb != 0 {
                        pi = prev_i + sb * 8;
                        ci = cur + sb * 8;
                        pp = img[ci - 1];
                        up = prev(pi - 1)?;
                    } else {
                        pi = prev_i;
                        ci = cur;
                        pp = nol_warna;
                        up = nol_warna;
                    }
                }
                inp += skip * sb as i64;
                let langkah: i64 = if arah & 1 != 0 { 1 } else { -1 };
                for i in sb..bl {
                    let ww = 8.min(w - i * 8);
                    if langkah == -1 {
                        inp += ww as i64 - 1;
                    }
                    if i & 1 != 0 {
                        inp += oddskip * ww as i64;
                    }
                    let kode = *ft.get(ftb + i).ok_or("TLG6 rusak")? as usize;
                    let kw = kode >> 1;
                    for _ in 0..ww {
                        let u = if prev_img { img.get(pi) } else { awal.get(pi) }.copied().ok_or("TLG6 rusak")?;
                        if inp < 0 || inp as usize >= pix.len() {
                            return Err("TLG6 rusak");
                        }
                        let v = korelasi(pix[inp as usize], kw)?;
                        pp = if kode & 1 != 0 { avg(pp, u, v) } else { med(pp, u, up, v) };
                        up = u;
                        img[ci] = pp;
                        ci += 1;
                        pi += 1;
                        inp += langkah;
                    }
                    if langkah == 1 {
                        inp += skip - ww as i64;
                    } else {
                        inp += skip + 1;
                    }
                    if i & 1 != 0 {
                        inp -= oddskip * ww as i64;
                    }
                }
            }
            prev_img = true;
            prev_i = cur;
        }
        y += 8;
    }
    let mut out = Vec::with_capacity(w * h * 4);
    for v in img {
        out.extend_from_slice(&v.to_le_bytes());
    }
    Ok(out)
}
