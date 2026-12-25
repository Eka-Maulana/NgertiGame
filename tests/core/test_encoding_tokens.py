import codecs
import os
import tempfile
import unittest

from core.encoding import detect_bytes, encode_text, preview, unencodable_chars
from core.token_guard import TWINE_PATTERNS, TokenError, has_translatable_text, protect, restore

JP = "こんにちは、世界。①テスト"


class EncodingTest(unittest.TestCase):
    def roundtrip(self, raw, expect_enc):
        d = detect_bytes(raw)
        self.assertEqual(d.encoding, expect_enc)
        self.assertEqual(encode_text(d.text, d.encoding), raw)
        return d

    def test_utf8_and_bom(self):
        self.roundtrip("ok\n".encode() + JP.encode(), "utf-8")
        d = self.roundtrip(codecs.BOM_UTF8 + JP.encode(), "utf-8-sig")
        self.assertTrue(d.bom)

    def test_utf16(self):
        self.roundtrip(codecs.BOM_UTF16_LE + JP.encode("utf-16-le"), "utf-16")
        self.roundtrip(("abc " + JP).encode("utf-16-le"), "utf-16-le")

    def test_japanese_legacy(self):
        self.roundtrip("こんにちは、世界。テストです。".encode("shift_jis"), "shift_jis")
        self.roundtrip(JP.encode("cp932"), "cp932")          # ① hanya ada di CP932
        self.roundtrip("こんにちは、世界。テストです。".encode("euc_jp"), "euc_jp")

    def test_newline_and_unencodable(self):
        d = detect_bytes("a\r\nb".encode())
        self.assertEqual(d.newline, "\r\n")
        self.assertEqual(unencodable_chars("Café ✓", "shift_jis"), ["é", "✓"])

    def test_preview(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "a.txt")
            open(p, "wb").write("ゲームの台詞です。".encode("shift_jis"))
            rows = preview(p)
            chosen = [r for r in rows if r["chosen"]]
            self.assertEqual(chosen[0]["encoding"], "shift_jis")
            self.assertIn("ゲーム", chosen[0]["sample"])
            self.assertTrue(any(r["encoding"] == "utf-8" and not r["ok"] for r in rows))


class TokenTest(unittest.TestCase):
    def test_protect_restore(self):
        t = "Halo {0}, %s dan %d!\\n<b>tebal</b> [color=red]merah[/color] \\C[2]x\\C[0] \\t"
        p = protect(t)
        for tok in ("{0}", "%s", "%d", "\\n", "<b>", "</b>", "[color=red]", "[/color]", "\\C[2]", "\\t"):
            self.assertIn(tok, p.tokens)
        self.assertNotIn("{0}", p.masked)
        self.assertEqual(restore(p.masked, p.tokens), t)
        moved = p.masked.replace("⟦0⟧", "").replace("Halo ", "Halo ⟦0⟧ ")
        self.assertIn("{0}", restore(moved, p.tokens))

    def test_missing_and_foreign(self):
        p = protect("A {0} B {1}")
        with self.assertRaises(TokenError):
            restore("A ⟦0⟧ B", p.tokens)
        with self.assertRaises(TokenError):
            restore("A ⟦0⟧ ⟦1⟧ ⟦2⟧", p.tokens)
        with self.assertRaises(TokenError):
            restore("A {0} B", p.tokens)          # mentah tanpa placeholder: {1} hilang
        self.assertEqual(restore("X {1} Y {0}", p.tokens), "X {1} Y {0}")

    def test_wiki_links(self):
        p = protect("Pergi [[Kota]] sekarang")
        self.assertEqual(p.tokens, ["[[Kota]]"])
        tw = protect("Go [[Market->Pasar]] <<set $a to 1>>", TWINE_PATTERNS)
        self.assertEqual(tw.tokens[:2], ["[[", "->Pasar]]"])
        self.assertIn("Market", tw.masked)

    def test_only_code(self):
        self.assertFalse(has_translatable_text(protect("{0} %s <br/>").masked))
        self.assertTrue(has_translatable_text(protect("{0} apel").masked))


if __name__ == "__main__":
    unittest.main()
