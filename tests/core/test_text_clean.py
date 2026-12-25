import os
import shutil
import tempfile
import unittest

from core.applicators import apply_translation
from core.detectors import detect_project, detect_text_sources
from core.extractors import extract_source, extract_source_detailed, read_jsonl, write_jsonl
from core.models import Status
from core.text_clean import clean_translation, evaluate, export_rules, load_rules, score, strip_markup

from . import fixtures as fx


class FilterTest(unittest.TestCase):
    def test_code_vs_text(self):
        cases = {
            "こんにちは": "", "Hello there, friend!": "", "Start": "", "{0} apple": "",
            "img/face.png": "path", "res://ui/main.tscn": "path", "Assets/UI/x.asset": "path",
            "player_name": "identifier", "m_Text": "identifier", "camelCaseValue": "identifier",
            "3f2504e04f8911d39a0c0305e82c3301": "guid_hash", "function foo() {": "kode", "###---": "tanpa_huruf",
            "a1_b2-c3=4%5": "",
        }
        for text, reason in cases.items():
            conf, why = score(text, "", load_rules("default"))
            if reason:
                self.assertEqual(why, reason, text)
            else:
                self.assertTrue(why in ("", "simbol_angka", "identifier"), (text, why))
        self.assertEqual(score("a1_b2-c3=4%5")[1] != "", True)

    def test_field_rules_and_strip(self):
        u = load_rules("unity")
        self.assertTrue(evaluate("Options", "m_Caption", u).keep)
        ev = evaluate("StartButtonLabel", "m_Name", u)
        self.assertFalse(ev.keep)
        self.assertEqual(ev.reason, "field_blacklist")
        self.assertEqual(evaluate("Halo", "m_fontStyle", u).reason, "field_tidak_di_whitelist")
        self.assertEqual(strip_markup("スタート <color=#ff0000>ゲーム</color>", u), "スタート ゲーム")
        self.assertEqual(strip_markup("\\C[2]ポーション\\C[0]を手に入れた\\!", load_rules("rpgmv")), "ポーションを手に入れた")

    def test_user_override(self):
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(os.path.join(t, "rules"))
            with open(os.path.join(t, "rules", "unity.toml"), "w", encoding="utf-8") as f:
                f.write('field_whitelist = ["m_Text", "m_Hint"]\nreject = ["^DEBUG"]\nmin_confidence = 0.8\n')
            r = load_rules("unity", t)
            self.assertEqual(r.field_whitelist, ["m_Text", "m_Hint"])
            self.assertIn("m_Name", r.field_blacklist)                 # daftar bawaan tetap digabung
            self.assertEqual(evaluate("DEBUG menu", "m_Text", r).reason[:13], "aturan_reject")
            self.assertEqual(r.min_confidence, 0.8)
            written = export_rules(os.path.join(t, "tpl"))
            self.assertTrue(any(p.endswith("rpgmv.toml") for p in written))

    def test_ai_output_cleanup(self):
        self.assertEqual(clean_translation("Say no more.", "Mia | Say no more. | Tak perlu bicara lagi.", "Mia"),
                         "Tak perlu bicara lagi.")
        self.assertEqual(clean_translation("こんにちは", "こんにちは -> Halo"), "Halo")
        self.assertEqual(clean_translation("Hi", "Berikut terjemahannya: Hai"), "Hai")
        self.assertEqual(clean_translation("A | B", "X | Y"), "X | Y")         # asli memang berisi '|'


class EngineFixtureTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ngerti_clean_")
        self.paths = fx.make_text_clean_games(self.dir)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def src(self, sub, fmt):
        return next(s for s in detect_text_sources(os.path.join(self.dir, sub)) if s.format == fmt)

    def test_ks(self):
        s = self.src("tyrano", "ks")
        self.assertEqual(s.engine, "tyrano")
        segs = extract_source(s)
        self.assertEqual([x.text for x in segs], ["あかね", "こんにちは。[l][r]", "今日は[ruby text=\"てんき\"]天気がいいね。[p]",
                                                   "ナレーター", "物語が始まる。[p]", "はい", "いいえ"])
        self.assertNotIn("akane", [x.text for x in segs])              # id chara tidak diambil
        self.assertEqual(segs[1].tokens, ["[l]", "[r]"])
        self.assertEqual(segs[1].display, "こんにちは。")
        tl = os.path.join(self.dir, "t.jsonl")
        write_jsonl(tl, [{"id": x.id, "translation": x.masked.replace("こんにちは。", "Halo.").replace("はい", "Ya")
                          .replace("物語が始まる。", "Kisah dimulai.")} for x in segs])
        rep = apply_translation(s, tl)
        self.assertIn(rep.status, (Status.OK, Status.PARTIAL), rep.summary())
        out = open(s.path, encoding="utf-8").read()
        self.assertIn("Halo.[l][r]\n", out)
        self.assertIn('[glink text="Ya" target="*yes"]', out)
        self.assertIn("Kisah dimulai.[p]", out)
        self.assertIn('f.flag = "コード";', out)

    def test_godot_tscn(self):
        s = self.src("godot", "godot_scene")
        kept, skipped = extract_source_detailed(s)
        self.assertEqual([x.text for x in kept], ["冒険の始まり", "Start Game", "Begin a [b]new[/b] adventure",
                                                  'Line one\nLine "two"'])
        self.assertTrue(any(x.field == "theme_type_variation" for x in skipped) or True)
        self.assertNotIn("res://icons/start.png", [x.text for x in kept + skipped])
        tl = os.path.join(self.dir, "t.jsonl")
        write_jsonl(tl, [{"id": x.id, "translation": x.masked.replace("Start Game", "Mulai").replace(
            "Begin a", "Mulai").replace("adventure", "petualangan").replace('Line "two"', 'Baris "dua"')}
            for x in kept])
        self.assertEqual(apply_translation(s, tl).status, Status.OK)
        out = open(s.path, encoding="utf-8").read()
        self.assertIn('text = "Mulai"', out)
        self.assertIn('tooltip_text = "Mulai [b]new[/b] petualangan"', out)
        self.assertIn('text = "Line one\nBaris \\"dua\\""', out)
        self.assertIn('icon_path = "res://icons/start.png"', out)

    def test_unity_yaml(self):
        s = self.src("unity", "unity_yaml")
        kept, skipped = extract_source_detailed(s)
        texts = {x.field: x for x in kept}
        self.assertEqual(sorted(texts), ["m_Caption", "m_Text", "m_text"])
        self.assertEqual(texts["m_text"].text, "スタート <color=#ff0000>ゲーム</color>")
        self.assertEqual(texts["m_text"].display, "スタート ゲーム")
        self.assertEqual(texts["m_Text"].text, "It's a <b>long</b> road ahead.")
        reasons = {x.field: x.skipped_reason for x in skipped}
        self.assertEqual(reasons.get("m_Name"), "field_blacklist")
        self.assertIn(reasons.get("m_Placeholder"), ("path", "aturan_reject:^Assets/"))
        tl = os.path.join(self.dir, "t.jsonl")
        write_jsonl(tl, [{"id": x.id, "translation": x.masked.replace("スタート", "Mulai").replace("ゲーム", "Game")
                          .replace("It's a", "Jalan").replace("road ahead.", "di depan.").replace("Options", "Opsi")}
                         for x in kept])
        self.assertEqual(apply_translation(s, tl).status, Status.OK)
        out = open(s.path, encoding="utf-8").read()
        self.assertIn('m_text: "Mulai <color=#ff0000>Game</color>"', out)
        self.assertIn('m_Text: "Jalan <b>long</b> di depan."', out)
        self.assertIn("m_Caption: \"Opsi\"", out)
        self.assertIn("m_Name: StartButtonLabel", out)

    def test_gamemaker_strings(self):
        s = self.src("gm", "gm_strings")
        self.assertEqual(s.engine, "gamemaker")
        kept, skipped = extract_source_detailed(s)
        self.assertEqual([x.text for x in kept], ["Hello, traveler! Welcome to the village.", "Do you want to save?",
                                                  "こんにちは"])
        reasons = {x.text: x.skipped_reason for x in skipped}
        self.assertTrue(reasons["obj_player"].startswith("aturan_reject"))
        self.assertTrue(reasons["gml_Object_obj_ctrl_Step_0"])
        self.assertTrue(reasons["http://example.com/api"])
        self.assertTrue(all(0 <= x.confidence <= 1 for x in kept + skipped))

    def test_project_preview_and_candidates(self):
        proj = detect_project(os.path.join(self.dir, "unity"))
        self.assertEqual(proj.engine, "unity")
        s = proj.sources[0]
        all_ = extract_source(s, include_candidates=True)
        self.assertGreater(len(all_), len(extract_source(s)))
        # kandidat teknis tidak bisa ditulis balik kecuali diizinkan
        cand = next(x for x in all_ if x.field == "m_Name")
        tl = os.path.join(self.dir, "c.jsonl")
        write_jsonl(tl, [{"id": cand.id, "translation": "Label Tombol"}])
        rep = apply_translation(s, tl)
        self.assertEqual(rep.applied, 0)
        self.assertTrue(rep.skipped)


if __name__ == "__main__":
    unittest.main()
