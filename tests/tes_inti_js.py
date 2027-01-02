"""Pembaca kode JavaScript: inti Rust (inti/src/js.rs) wajib sama persis dengan jalur Python, karena nomor literal tersimpan di
proyek pengguna. Diuji dengan kode acak, skrip milik NgertiGame sendiri, dan contoh kecil. Pakai: python tests/tes_inti_js.py <folder_kerja>"""
import os, random, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
R = os.path.abspath(sys.argv[1]); os.makedirs(R, exist_ok=True)
os.environ["PENERJEMAH_TES"] = "1"
os.environ["PENERJEMAH_ROOT"] = R
import penerjemah as P  # noqa: E402
P.muat_pengaturan()


def python(src):
    rx = []
    lits = P.js_literals_py(src, rx)
    tpl = P.js_template_py(src, lits)
    tp = P.js_topeng_py(src, lits, tpl)
    return lits, rx, tpl, tp, [P.js_konteks_py(tp, a, b) for a, b, _ in lits]


def rust(src):
    s = P._JsSumber(src)
    return s.lits, s.regex, s.templat, s.topeng, [s.konteks[a, b] for a, b, _ in s.lits]


inti = P.inti_rust(paksa=True)
ada = inti is not None and all(inti.ada(x) for x in ("js_baca", "js_periksa", "js_pembanding_ast", "js_regex"))
if not ada:
    print("  [lewati] inti Rust tidak ada / versi lama (", P._INTI["info"], "): uji kesamaan dilewati")
else:
    KATA = ("a b text name サヤ title labels return case in of if while for switch typeof new Error TypeError console log warn Dialog create setup message add push "
            "lines text innerText TextManager foo $x _y 名前 add drawText const var else do this 1 23 Ⅳ x̄").split()
    TANDA = ["(", ")", "[", "]", "{", "}", ",", ";", ":", "?", "=", "==", "===", "!=", "!==", "=>", "<=", ">=", "+", "+=", "-", "*", "/", "//", "/*", "*/", ".", "::",
             "'", '"', "`", "${", "\\", "\n", " ", "\t", "　", "\x1c", "|", "&&", "'a'", '"b c"', "'日本'", "`t ${x} u`", "/r['\"]/g", "// k\n", "/* k */", "''", "\u2028"]
    acak = random.Random(7)
    t0, n = time.time(), 0
    while time.time() - t0 < (12 if "--lama" not in sys.argv else 60):
        src = "".join((acak.choice(KATA) + acak.choice(["", " ", ""])) if acak.random() < .45 else acak.choice(TANDA) for _ in range(acak.choice([6, 15, 40, 120, 700])))
        x, y = python(src), rust(src)
        if x != y:
            i = next(i for i in range(5) if x[i] != y[i])
            j = next((j for j, (p, q) in enumerate(zip(x[i], y[i])) if p != q), None)
            open(os.path.join(R, "beda.js"), "w", encoding="utf-8").write(src)
            raise AssertionError(f"beda di bagian {i}, nomor {j}: python {x[i][j] if j is not None else len(x[i])!r} rust {y[i][j] if j is not None else len(y[i])!r}\n{x[0][j] if i == 4 else ''} {src[max(0, (x[0][j][0] if i == 4 else 0) - 80):][:160]!r}")
        n += 1
    print(f"  ok: {n} kode acak dibaca sama persis")
    for nm in ("JS_OCG_GAMEPAD", "JS_OCG_MENU", "JS_OCG_LANCAR", "JS_SENTUH_RPGM"):
        s = getattr(P, nm)
        assert python(s) == rust(s), nm
        assert inti.js_periksa(s) == (), (nm, inti.js_periksa(s))
    for f in sys.argv[2:]:
        if f.endswith(".js"):
            s = open(f, encoding="utf-8-sig", errors="replace").read()
            t0 = time.time(); x = python(s); t1 = time.time(); y = rust(s); t2 = time.time()
            i = next((i for i in range(5) if x[i] != y[i]), None)
            j = next((j for j, (p, q) in enumerate(zip(x[i], y[i])) if p != q), None) if i is not None else None
            assert i is None, (f, i, j, x[i][j], y[i][j], s[max(0, x[0][j][0] - 90):][:180] if i == 4 else "")
            print(f"  sama: {os.path.basename(f)} {len(s) // 1024} KB, {len(x[0])} literal, Python {t1 - t0:.2f}s Rust {t2 - t1:.3f}s, sintaks {inti.js_periksa(s) or 'sah'}")
    print("  ok: skrip sungguhan dibaca sama persis dan sintaksnya sah")
    assert inti.js_periksa("var a = 1;\nvar b = 'あ' 'c';\n")[0] == 2
    assert inti.js_regex(r"<Help:\s*(.+?)(?:,(\d+))?>", "gi", "<help: あ い> <Help:c,3>") == [["<help: あ い>", "あ い", None], ["<Help:c,3>", "c", "3"]]
    kode = "const L=['左','右'];\nfunction f(a,b){ if(L.includes(a)) this.drawText('こんにちは',0,0); return a===(b?'甲':'乙'); }\n" + "// isi\n" * 300
    src = [kode[a:b] for a, b, _ in P.js_literals(kode)]
    assert {src[k] for k in P.js_pembanding(kode)} == {"左", "右", "甲", "乙"}, P.js_pembanding(kode)
    assert [t for _, t in P.js_tampil(kode)] == ["こんにちは"]
    print("  ok: pemeriksa sintaks, regex JavaScript, dan pembanding dari pohon kode")
# ingatan: hasil sama dengan atau tanpa, daftar yang dikembalikan tidak berbagi isi, ukuran dibatasi
k2 = "this.drawText('halo dunia', 0, 0);\n" * 80
a = P.js_literals(k2); a.clear()
assert len(P.js_literals(k2)) == 80 and P.js_topeng(k2) is P.js_topeng(k2)
lama, P.JS_SIMPAN_MAKS = P.JS_SIMPAN_MAKS, 6000
for i in range(9):
    P.js_literals(k2 + str(i))
assert len(P._JS_SIMPAN) <= 2 and len(P._JS_TOPENG) == len(P._JS_SIMPAN)
P.JS_SIMPAN_MAKS = lama
P.js_lupakan(); assert not P._JS_SIMPAN and not P._JS_TOPENG
print("  ok: ingatan kode plugin")
print("LULUS tes_inti_js")
