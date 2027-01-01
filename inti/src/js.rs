//! Kode JavaScript plugin (RPG Maker MV/MZ, TyranoScript, Twine).
//!
//! Bagian 1 (`literal`, `templat`, `topeng`, `konteks`) menyalin aturan Python di `rpgm_mv_mz.py` / `rpgm_isi.py` persis:
//! nomor literal (S0, S1, ...) tersimpan di proyek pengguna, jadi hasilnya wajib sama dengan jalur Python (diuji acak di
//! tests/tes_inti_js.py). Semua posisi dihitung per karakter, seperti indeks str Python.
//! Bagian 2 memakai oxc (pengurai JavaScript sungguhan) untuk memeriksa sintaks dan mencari literal yang dipakai kode
//! sebagai pembanding, dan `regress` untuk menjalankan pola regex dengan aturan JavaScript.

use oxc_allocator::Allocator;
use oxc_ast::ast::*;
use oxc_ast_visit::{walk, Visit};
use oxc_parser::Parser;
use oxc_span::{SourceType, Span};
use std::collections::{HashMap, HashSet};

// ---------------------------------------------------------------- bagian 1: sama persis dengan Python

/// str.isspace() / \s Python.
fn spasi(c: char) -> bool {
    c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c)
}

/// \w Python.
fn kata(c: char) -> bool {
    c == '_' || c.is_alphanumeric()
}

fn nama(c: char) -> bool {
    c == '$' || kata(c)
}

fn cari(s: &[char], dari: usize, c: char) -> usize {
    s.get(dari..).and_then(|x| x.iter().position(|&y| y == c)).map_or(s.len(), |p| dari + p)
}

/// Posisi sesudah komentar `//` atau `/*` yang mulai di i; None bila bukan komentar.
fn lewati_komentar(s: &[char], i: usize) -> Option<usize> {
    match (s[i], s.get(i + 1)) {
        ('/', Some('/')) => Some(cari(s, i, '\n')),
        ('/', Some('*')) => {
            let mut j = i + 2;
            while j + 1 < s.len() {
                if s[j] == '*' && s[j + 1] == '/' {
                    return Some(j + 2);
                }
                j += 1;
            }
            Some(s.len())
        }
        _ => None,
    }
}

/// s (sudah tanpa spasi di ujung) berakhir dengan salah satu kata.
fn akhiran(s: &[char], daftar: &[&str]) -> Option<usize> {
    daftar.iter().filter(|k| s.len() >= k.len() && k.chars().eq(s[s.len() - k.len()..].iter().copied())).map(|k| s.len() - k.len()).min()
}

fn rapikan(s: &[char]) -> &[char] {
    let mut n = s.len();
    while n > 0 && spasi(s[n - 1]) {
        n -= 1;
    }
    &s[..n]
}

const SEBELUM_REGEX: [&str; 11] = ["return", "typeof", "case", "in", "of", "else", "do", "void", "delete", "new", "throw"];
const SEBELUM_TEMPLAT: [&str; 13] =
    ["return", "typeof", "case", "in", "of", "else", "do", "void", "delete", "new", "throw", "yield", "await"];

pub type Rentang = (usize, usize);

/// js_literals: (awal, akhir, kutip) isi '...' dan "...", serta isi regex /.../.
pub fn literal(s: &[char]) -> (Vec<(usize, usize, char)>, Vec<Rentang>) {
    let (mut out, mut rx) = (Vec::new(), Vec::new());
    let (mut i, n, mut prev) = (0usize, s.len(), None::<char>);
    while i < n {
        let c = s[i];
        if let Some(j) = lewati_komentar(s, i) {
            i = j;
            continue;
        }
        if c == '"' || c == '\'' {
            let mut j = i + 1;
            while j < n && s[j] != c && s[j] != '\n' {
                j += if s[j] == '\\' { 2 } else { 1 };
            }
            if j < n && s[j] == c {
                out.push((i + 1, j, c));
            }
            i = j + 1;
            prev = Some(c);
            continue;
        }
        if c == '`' {
            let mut j = i + 1;
            while j < n && s[j] != '`' {
                j += if s[j] == '\\' { 2 } else { 1 };
            }
            i = j + 1;
            prev = Some('`');
            continue;
        }
        if c == '/' {
            let boleh = match prev {
                None => true,
                Some(p) => "(,=:[!&|?{};+-*%<>~^".contains(p) || akhiran(rapikan(&s[i.saturating_sub(8)..i]), &SEBELUM_REGEX).is_some(),
            };
            if boleh {
                let (mut j, mut kelas) = (i + 1, false);
                while j < n && s[j] != '\n' {
                    match s[j] {
                        '\\' => {
                            j += 2;
                            continue;
                        }
                        '[' => kelas = true,
                        ']' => kelas = false,
                        '/' if !kelas => break,
                        _ => {}
                    }
                    j += 1;
                }
                if j < n && s[j] == '/' {
                    rx.push((i + 1, j));
                }
                i = j + 1;
                prev = Some('x');
                continue;
            }
        }
        if !spasi(c) {
            prev = Some(c);
        }
        i += 1;
    }
    (out, rx)
}

/// js_template: potongan teks di `...${...}...`; template bertag dilewati.
pub fn templat(s: &[char], lits: &[(usize, usize, char)]) -> Vec<Rentang> {
    let (mut out, mut i, n, mut k) = (Vec::new(), 0usize, s.len(), 0usize);
    while i < n {
        while k < lits.len() && lits[k].1 < i {
            k += 1;
        }
        if k < lits.len() && lits[k].0 - 1 <= i && i < lits[k].1 + 1 {
            i = lits[k].1 + 1;
            continue;
        }
        let c = s[i];
        if let Some(j) = lewati_komentar(s, i) {
            i = j;
            continue;
        }
        if c != '`' {
            i += 1;
            continue;
        }
        let awal12 = i.saturating_sub(12);
        let sebelum = rapikan(&s[awal12..i]);
        let bertag = sebelum.last().is_some_and(|&x| nama(x) || x == ')' || x == ']')
            && !SEBELUM_TEMPLAT.iter().any(|w| akhiran(sebelum, &[w]).is_some_and(|p| p == 0 || !nama(sebelum[p - 1])));
        let (mut j, mut awal, mut seg) = (i + 1, i + 1, Vec::new());
        while j < n && s[j] != '`' {
            if s[j] == '\\' {
                j += 2;
                continue;
            }
            if s[j] == '$' && s.get(j + 1) == Some(&'{') {
                seg.push((awal, j));
                let mut d = 1;
                j += 2;
                while j < n && d > 0 {
                    match s[j] {
                        q @ ('"' | '\'' | '`') => {
                            j += 1;
                            while j < n && s[j] != q {
                                j += if s[j] == '\\' { 2 } else { 1 };
                            }
                        }
                        '{' => d += 1,
                        '}' => d -= 1,
                        _ => {}
                    }
                    j += 1;
                }
                awal = j;
                continue;
            }
            j += 1;
        }
        if j < n && !bertag {
            seg.push((awal, j));
            out.extend(seg.into_iter().filter(|(a, b)| b > a));
        }
        i = j + 1;
    }
    out
}

/// js_topeng: isi string & template menjadi \x01, komentar menjadi spasi; panjang tetap.
pub fn topeng(s: &[char], lits: &[(usize, usize, char)], tpl: &[Rentang]) -> Vec<char> {
    let mut b = s.to_vec();
    for &(a, z) in lits.iter().map(|(a, z, _)| (*a, *z)).collect::<Vec<_>>().iter().chain(tpl) {
        b[a..z].fill('\u{1}');
    }
    let mut i = 0;
    while i + 1 < b.len() {
        let j = match (b[i], b[i + 1]) {
            ('/', '/') => cari(&b, i, '\n'),
            ('/', '*') => match (i + 2..b.len().saturating_sub(1)).find(|&x| b[x] == '*' && b[x + 1] == '/') {
                Some(x) => x + 2,
                None => {
                    i += 1;
                    continue;
                }
            },
            _ => {
                i += 1;
                continue;
            }
        };
        for c in &mut b[i..j] {
            if *c != '\n' {
                *c = ' ';
            }
        }
        i = j;
    }
    b
}

#[derive(Debug, Clone, PartialEq, Default)]
pub struct Konteks {
    /// 0 lain, 1 banding, 2 kunci, 3 panggil, 4 isi, 5 balik
    pub jenis: u8,
    pub arg: u32,
    pub nama: String,
    /// nama wadah (labels = {yes: "..."}); dipakai Python bila `nama` bukan kunci yang dikenal
    pub wadah: String,
}

/// Pembaca mundur: tiap fungsi memakan dari ujung kanan dan mengembalikan sisa di kirinya.
fn mundur_kata<'a>(s: &'a [char], boleh: fn(char) -> bool) -> Option<(&'a [char], &'a [char])> {
    let mut n = s.len();
    while n > 0 && boleh(s[n - 1]) {
        n -= 1;
    }
    (n < s.len()).then(|| s.split_at(n))
}

fn mundur_titik(s: &[char]) -> Option<&[char]> {
    let s = rapikan(s);
    (s.last() == Some(&'.')).then(|| rapikan(&s[..s.len() - 1]))
}

fn kecil(c: char) -> char {
    match c {
        '\u{17f}' => 's',
        '\u{212a}' => 'k',
        _ => c.to_ascii_lowercase(),
    }
}

fn akhiran_kecil(s: &[char], k: &str) -> Option<usize> {
    let n = k.len();
    (s.len() >= n && s[s.len() - n..].iter().map(|&c| kecil(c)).eq(k.chars())).then(|| s.len() - n)
}

fn batas_kata(s: &[char], p: usize) -> bool {
    p == 0 || !kata(s[p - 1])
}

fn teks(s: &[char]) -> String {
    s.iter().collect()
}

/// `x.metode` di ujung s (huruf besar/kecil bebas) -> isi sebelum titik.
fn sebelum_metode<'a>(s: &'a [char], metode: &str) -> Option<&'a [char]> {
    let s = rapikan(s);
    akhiran_kecil(s, metode).and_then(|p| mundur_titik(&s[..p]))
}

fn nama_panggil(kiri: &[char]) -> String {
    let r = rapikan(kiri);
    let Some((sisa, nm)) = mundur_kata(r, nama) else { return String::new() };
    let nm_s = teks(nm);
    let mut hasil = nm_s.clone();
    match nm_s.as_str() {
        "add" if sebelum_metode(kiri, "add").is_some_and(|x| akhiran_kecil(x, "message").is_some()) => hasil = "addText".into(),
        "push"
            if sebelum_metode(kiri, "push").is_some_and(|x| {
                ["text", "message", "line", "log", "texts", "messages", "lines", "logs"].iter().any(|w| akhiran_kecil(x, w).is_some())
            }) =>
        {
            hasil = "addText".into()
        }
        "text" | "innerText" if nm_s == "text" && mundur_titik(sisa).is_some() => hasil = "addText".into(),
        "setup" | "create" if mundur_titik(sisa).is_some_and(|x| akhiran(x, &["Dialog"]).is_some_and(|p| batas_kata(x, p))) => {
            hasil = "addText".into()
        }
        _ => {}
    }
    // console.xxx( dan new XxxError(
    if let Some((s2, _)) = mundur_kata(r, kata) {
        if mundur_titik(s2).is_some_and(|x| akhiran_kecil(x, "console").is_some_and(|p| batas_kata(x, p))) {
            return "log".into();
        }
        if akhiran_kecil(r, "error").is_some() {
            let s3 = rapikan(s2);
            if s3.len() < s2.len() && akhiran_kecil(s3, "new").is_some_and(|p| batas_kata(s3, p)) {
                return "log".into();
            }
        }
    }
    hasil
}

/// js_konteks untuk literal [a, b) di topeng.
pub fn konteks(tp: &[char], a: usize, b: usize) -> Konteks {
    let k = |jenis, nama: String, arg| Konteks { jenis, arg, nama, wadah: String::new() };
    let kiri = if a == 0 { &tp[..0] } else { &tp[a.saturating_sub(1201).min(a - 1)..a - 1] };
    let ka = (b + 1).min(tp.len());
    let mut kanan = &tp[ka..(b + 40).min(tp.len()).max(ka)];
    while kanan.first().is_some_and(|&c| spasi(c)) {
        kanan = &kanan[1..];
    }
    let r = rapikan(kiri);
    let banding_kanan = matches!(kanan, ['!' | '=', '=', ..])
        || matches!(kanan, ['i', 'n', ..]) && kanan.get(2).is_none_or(|&c| !kata(c));
    let banding_kiri = matches!(r, [.., '!' | '=', '=']) || akhiran(r, &["case"]).is_some_and(|p| batas_kata(r, p));
    if banding_kanan || banding_kiri {
        return k(1, String::new(), 0);
    }
    if kanan.first() == Some(&':') && kanan.get(1) != Some(&':') && matches!(r.last(), Some('{' | ',')) {
        return k(2, String::new(), 0);
    }
    if r.last() == Some(&'[') && kanan.first() == Some(&']') {
        let x = rapikan(&r[..r.len() - 1]);
        if x.last().is_some_and(|&c| nama(c) || c == ')' || c == ']') {
            return k(2, String::new(), 0);
        }
    }
    let (mut d, mut koma, mut dalam) = (0i32, 0u32, 0i32);
    for i in (0..kiri.len()).rev() {
        let c = kiri[i];
        let awal = &kiri[..i];
        match c {
            ')' | ']' | '}' => d += 1,
            '(' | '[' | '{' => {
                if d > 0 {
                    d -= 1;
                } else if c == '(' {
                    let polos = mundur_kata(rapikan(awal), nama).map(|(_, x)| teks(x)).unwrap_or_default();
                    match polos.as_str() {
                        "return" => return k(5, String::new(), 0),
                        "if" | "while" | "for" | "switch" | "" => koma = 0,
                        _ => return k(3, nama_panggil(awal), koma),
                    }
                } else {
                    koma = 0;
                    dalam += 1;
                }
            }
            _ if d > 0 => {}
            ',' => koma += 1,
            ';' => break,
            ':' if dalam == 0 => {
                let bersih: Vec<char> = awal.iter().copied().filter(|&c| c != '\u{1}').collect();
                if let Some((sisa, nm)) = nama_berkutip(&bersih) {
                    let tanya = awal.iter().rposition(|&c| c == '?' || c == ':').is_some_and(|p| awal[p] == '?');
                    if !tanya && diawali_kurung(&bersih, sisa) {
                        let mut h = k(4, nm, 0);
                        h.wadah = nama_wadah(awal);
                        return h;
                    }
                }
            }
            '=' if !(i > 0 && "=!<>".contains(kiri[i - 1])) && !kiri.get(i + 1).is_some_and(|&x| x == '=' || x == '>') => {
                let x = rapikan(awal);
                if mundur_kata(x, nama).and_then(|(s, _)| mundur_titik(s))
                    .is_some_and(|x| akhiran(x, &["TextManager"]).is_some_and(|p| batas_kata(x, p)))
                {
                    return k(4, "text".into(), 0);
                }
                return k(4, nama_tujuan(awal), 0);
            }
            'n' => {
                let x = &kiri[..=i];
                if akhiran(x, &["return"]).is_some_and(|p| batas_kata(x, p)) {
                    return k(5, String::new(), 0);
                }
            }
            _ => {}
        }
    }
    k(0, String::new(), 0)
}

/// `["']?([\w$]+)["']?\s*$` -> (panjang sisa di kiri nama, nama)
fn nama_berkutip(s: &[char]) -> Option<(usize, String)> {
    let mut r = rapikan(s);
    if matches!(r.last(), Some('"' | '\'')) {
        r = &r[..r.len() - 1];
    }
    mundur_kata(r, nama).map(|(x, n)| (x.len(), teks(n)))
}

/// `[{,]\s*["']?[\w$]+["']?\s*$`
fn diawali_kurung(s: &[char], sisa: usize) -> bool {
    let x = &s[..sisa];
    let y = if matches!(x.last(), Some('"' | '\'')) { &x[..x.len() - 1] } else { x };
    matches!(rapikan(y).last(), Some('{' | ',')) || matches!(rapikan(x).last(), Some('{' | ','))
}

/// `([\w$]+)\s*[=:]\s*\{[^{}]*$`
fn nama_wadah(s: &[char]) -> String {
    let Some(p) = s.iter().rposition(|&c| c == '{' || c == '}') else { return String::new() };
    if s[p] != '{' {
        return String::new();
    }
    let x = rapikan(&s[..p]);
    if !matches!(x.last(), Some('=' | ':')) {
        return String::new();
    }
    mundur_kata(rapikan(&x[..x.len() - 1]), nama).map(|(_, n)| teks(n)).unwrap_or_default()
}

/// `([\w$]+)\s*(?:\[[^\]]*\]\s*)?[+]?$`
fn nama_tujuan(s: &[char]) -> String {
    let coba = |s: &[char]| -> Option<String> {
        let plus = s.last() == Some(&'+');
        let x = rapikan(if plus { &s[..s.len() - 1] } else { s });
        if x.last() == Some(&']') {
            let e = x.len() - 1;
            let q = x[..e].iter().rposition(|&c| c == ']').map_or(0, |p| p + 1);
            return (q..e).filter(|&p| x[p] == '[').find_map(|p| mundur_kata(rapikan(&x[q..p]), nama).map(|(_, n)| teks(n)));
        }
        mundur_kata(x, nama).map(|(_, n)| teks(n))
    };
    if s.last() == Some(&'\n') && s.len() > 1 && s[s.len() - 2] == '+' {
        return coba(&s[..s.len() - 1]).unwrap_or_default();       // `$` Python juga cocok sebelum baris baru terakhir
    }
    coba(s).unwrap_or_default()
}

// ---------------------------------------------------------------- bagian 2: oxc

/// Posisi byte -> posisi karakter (banyak pertanyaan, urutan bebas).
struct Posisi<'a> {
    src: &'a str,
    titik: Vec<(usize, usize)>,
}

impl<'a> Posisi<'a> {
    fn baru(src: &'a str) -> Self {
        let mut titik = vec![(0, 0)];
        if !src.is_ascii() {
            for (n, (b, _)) in src.char_indices().enumerate() {
                if n % 256 == 0 {
                    titik.push((b, n));
                }
            }
        }
        Posisi { src, titik }
    }
    fn kar(&self, b: u32) -> usize {
        let b = b as usize;
        if self.titik.len() == 1 {
            return b;
        }
        let (b0, n0) = self.titik[self.titik.partition_point(|x| x.0 <= b) - 1];
        n0 + self.src[b0..b].chars().count()
    }
}

/// Sintaks sah? Err((baris mulai 1, kolom mulai 1, pesan)) untuk galat pertama.
pub fn periksa(src: &str) -> Result<(), (usize, usize, String)> {
    let al = Allocator::default();
    let h = Parser::new(&al, src, SourceType::script()).parse();
    if !h.diagnostics.has_errors() {
        return Ok(());
    }
    let Some(g) = h.diagnostics.first() else { return Ok(()) };
    let p = g.labels.first().map_or(0, |l| l.offset() as usize).min(src.len());
    let p = (0..=p).rev().find(|&x| src.is_char_boundary(x)).unwrap_or(0);
    let baris = src[..p].matches('\n').count() + 1;
    let kolom = src[..p].chars().rev().take_while(|&c| c != '\n').count() + 1;
    Err((baris, kolom, g.message.to_string()))
}

const CARI_ISI: [&str; 4] = ["includes", "indexOf", "lastIndexOf", "has"];

#[derive(Default)]
struct Pembanding {
    kena: HashSet<(u32, u32)>,
    /// nama variabel/field -> literal yang menjadi isinya
    isi: HashMap<String, Vec<Span>>,
    /// nama yang dibandingkan atau dicari isinya
    dicari: HashSet<String>,
}

fn nama_ujung(e: &Expression) -> Option<String> {
    match e.without_parentheses() {
        Expression::Identifier(i) => Some(i.name.to_string()),
        Expression::StaticMemberExpression(m) => Some(m.property.name.to_string()),
        _ => None,
    }
}

impl Pembanding {
    /// Semua literal yang bisa menjadi nilai ekspresi ini: "x", (a ? "x" : "y"), a || "x".
    fn nilai(&self, e: &Expression, out: &mut Vec<Span>) {
        match e.without_parentheses() {
            Expression::StringLiteral(s) => out.push(s.span),
            Expression::ConditionalExpression(c) => {
                self.nilai(&c.consequent, out);
                self.nilai(&c.alternate, out);
            }
            Expression::LogicalExpression(l) => {
                self.nilai(&l.left, out);
                self.nilai(&l.right, out);
            }
            _ => {}
        }
    }
    fn banding(&mut self, e: &Expression) {
        let mut v = Vec::new();
        self.nilai(e, &mut v);
        self.kena.extend(v.iter().map(|s| (s.start, s.end)));
        if let Some(n) = nama_ujung(e) {
            self.dicari.insert(n);
        }
    }
    /// Isi daftar: ["a", "b"], new Set([...]), Object.freeze([...]).
    fn daftar(&self, e: &Expression, out: &mut Vec<Span>) {
        match e.without_parentheses() {
            Expression::ArrayExpression(a) => {
                for x in &a.elements {
                    if let Some(x) = x.as_expression() {
                        self.nilai(x, out);
                    }
                }
            }
            Expression::NewExpression(n) if nama_ujung(&n.callee).as_deref() == Some("Set") => {
                if let Some(x) = n.arguments.first().and_then(|a| a.as_expression()) {
                    self.daftar(x, out);
                }
            }
            Expression::CallExpression(c) if nama_ujung(&c.callee).as_deref() == Some("freeze") => {
                if let Some(x) = c.arguments.first().and_then(|a| a.as_expression()) {
                    self.daftar(x, out);
                }
            }
            _ => {}
        }
    }
    fn simpan(&mut self, n: Option<String>, e: &Expression) {
        let mut v = Vec::new();
        self.daftar(e, &mut v);
        if let (Some(n), false) = (n, v.is_empty()) {
            self.isi.entry(n).or_default().extend(v);
        }
    }
}

impl<'a> Visit<'a> for Pembanding {
    fn visit_binary_expression(&mut self, e: &BinaryExpression<'a>) {
        if e.operator.is_equality() {
            for x in [&e.left, &e.right] {
                let mut v = Vec::new();
                self.nilai(x, &mut v);
                self.kena.extend(v.iter().map(|s| (s.start, s.end)));
            }
        }
        walk::walk_binary_expression(self, e);
    }
    fn visit_switch_case(&mut self, e: &SwitchCase<'a>) {
        if let Some(t) = &e.test {
            self.banding(t);
        }
        walk::walk_switch_case(self, e);
    }
    fn visit_call_expression(&mut self, e: &CallExpression<'a>) {
        if let Expression::StaticMemberExpression(m) = e.callee.without_parentheses() {
            if CARI_ISI.contains(&m.property.name.as_str()) {
                let mut v = Vec::new();
                self.daftar(&m.object, &mut v);
                self.kena.extend(v.iter().map(|s| (s.start, s.end)));
                if let Some(n) = nama_ujung(&m.object) {
                    self.dicari.insert(n);
                }
            }
        }
        walk::walk_call_expression(self, e);
    }
    fn visit_variable_declarator(&mut self, e: &VariableDeclarator<'a>) {
        if let (Some(x), Some(n)) = (&e.init, e.id.get_identifier_name()) {
            self.simpan(Some(n.to_string()), x);
        }
        walk::walk_variable_declarator(self, e);
    }
    fn visit_assignment_expression(&mut self, e: &AssignmentExpression<'a>) {
        let n = match &e.left {
            AssignmentTarget::AssignmentTargetIdentifier(i) => Some(i.name.to_string()),
            AssignmentTarget::StaticMemberExpression(m) => Some(m.property.name.to_string()),
            _ => None,
        };
        self.simpan(n, &e.right);
        walk::walk_assignment_expression(self, e);
    }
    fn visit_property_definition(&mut self, e: &PropertyDefinition<'a>) {
        if let Some(x) = &e.value {
            self.simpan(e.key.static_name().map(|x| x.to_string()), x);
        }
        walk::walk_property_definition(self, e);
    }
    fn visit_object_property(&mut self, e: &ObjectProperty<'a>) {
        self.simpan(e.key.static_name().map(|x| x.to_string()), &e.value);
        walk::walk_object_property(self, e);
    }
}

/// Isi literal (tanpa kutip, posisi karakter) yang menurut pohon kode dipakai sebagai pembanding: di kedua sisi ===, label
/// case, atau anggota daftar yang dicari dengan includes/indexOf/has. None bila kode tidak bisa diurai.
pub fn pembanding(src: &str) -> Option<Vec<Rentang>> {
    let al = Allocator::default();
    let h = Parser::new(&al, src, SourceType::script()).parse();
    if h.diagnostics.has_errors() {
        return None;
    }
    let mut p = Pembanding::default();
    p.visit_program(&h.program);
    for n in &p.dicari {
        if let Some(v) = p.isi.get(n) {
            p.kena.extend(v.iter().map(|s| (s.start, s.end)));
        }
    }
    let pos = Posisi::baru(src);
    let mut out: Vec<Rentang> = p.kena.iter().filter(|(a, b)| b > a).map(|&(a, b)| (pos.kar(a) + 1, pos.kar(b) - 1)).collect();
    out.sort_unstable();
    Some(out)
}

/// Semua kecocokan pola JavaScript: untuk tiap kecocokan, teks utuh lalu tiap kelompok (None = tidak ikut cocok).
pub fn cocok(pola: &str, bendera: &str, t: &str, maks: usize) -> Option<Vec<Vec<Option<String>>>> {
    let r = regress::Regex::with_flags(pola, bendera).ok()?;
    Some(r.find_iter(t).take(maks).map(|m| m.groups().map(|g| g.map(|x| t[x].to_string())).collect()).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn v(s: &str) -> Vec<char> {
        s.chars().collect()
    }

    #[test]
    fn literal_dan_regex() {
        let s = v("a('x'); // 'b'\nvar r=/['\"]/g, t=\"y\\\"z\";");
        let (l, r) = literal(&s);
        assert_eq!(l.iter().map(|&(a, b, _)| teks(&s[a..b])).collect::<Vec<_>>(), ["x", "y\\\"z"]);
        assert_eq!(r.iter().map(|&(a, b)| teks(&s[a..b])).collect::<Vec<_>>(), ["['\"]"]);
    }

    #[test]
    fn sintaks() {
        assert!(periksa("const a = {x: 1}; a?.x ?? 2;").is_ok());
        let (b, _, _) = periksa("var a = 1;\nvar b = 'x;\n").unwrap_err();
        assert_eq!(b, 2);
    }

    #[test]
    fn pembanding_dari_pohon() {
        let s = "const L=['左','右'];if(L.includes(a))f('halo');g(x===(b?'甲':'乙'));const K=new Set(['k']);K.has(z);h(['tampil']);";
        let c = v(s);
        let h: Vec<String> = pembanding(s).unwrap().iter().map(|&(a, b)| teks(&c[a..b])).collect();
        assert_eq!(h, ["左", "右", "甲", "乙", "k"]);
        assert!(pembanding("var = ;").is_none());
    }

    #[test]
    fn regex_js() {
        let h = cocok(r"<Help:\s*(.+?)>", "gi", "<help: a b> x <Help:c>", 9).unwrap();
        assert_eq!(h.len(), 2);
        assert_eq!(h[0][1].as_deref(), Some("a b"));
        assert!(cocok("(", "", "x", 9).is_none());
    }
}
