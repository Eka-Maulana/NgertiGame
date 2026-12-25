import json
import os
import shutil
import tempfile
import unittest

from core.applicators import apply_project, apply_translation, restore_backup
from core.detectors import detect_project, detect_text_sources
from core.extractors import extract_project, extract_segments, read_jsonl, write_jsonl
from core.models import Status

from . import fixtures as fx


def fake_tl(row):
    """Terjemahan pura-pura: 'ID:' + teks masked (placeholder dipertahankan)."""
    return "ID:" + row["masked"]


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ngerti_core_")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def translate_all(self, segs_path, fn=fake_tl, out="tl.jsonl"):
        out = os.path.join(self.dir, out)
        write_jsonl(out, ({"id": r["id"], "source": r["source"], "text": r["text"], "translation": fn(r)}
                          for r in read_jsonl(segs_path)))
        return out


class RpgMakerTest(Base):
    def test_detect_extract_apply(self):
        fx.make_rpgmv(self.dir)
        proj = detect_project(self.dir)
        self.assertEqual(proj.engine, "rpgmv")
        rels = sorted(s.rel for s in proj.sources)
        self.assertIn("www/data/Map001.json", rels)
        self.assertNotIn("www/data/MapInfos.json", rels)
        segs = os.path.join(self.dir, "segs.jsonl")
        counts = extract_project(proj, segs)
        rows = {r["id"]: r for r in read_jsonl(segs)}
        dlg = rows["www/data/Map001.json#events/1/pages/0/list/0/dialogue"]
        self.assertEqual(dlg["text"], "こんにちは、\\N[1]！\nいい天気だね。")
        self.assertEqual(dlg["tokens"], ["\\N[1]"])
        self.assertEqual(dlg["speaker"], "ハロルド")
        self.assertIn("www/data/Map001.json#events/1/pages/0/list/3/choices/1", rows)
        self.assertIn("www/data/Map001.json#events/1/pages/0/list/4/scroll", rows)
        self.assertIn("www/data/System.json#terms/messages/actionFailure", rows)
        self.assertIn("www/data/Items.json#1/description", rows)
        self.assertIn("www/data/System.json#currencyUnit", rows)
        self.assertGreater(counts["www/data/Map001.json"], 4)

        map_path = os.path.join(self.dir, "www", "data", "Map001.json")
        before = open(map_path, "rb").read()

        def tl(r):
            if r["id"].endswith("Map001.json#events/1/pages/0/list/0/dialogue"):
                return "Halo, ⟦0⟧!\nCuacanya cerah.\nBaris 3\nBaris 4\nBaris 5"
            return fake_tl(r)
        tlp = self.translate_all(segs, tl)
        # dry-run: tidak ada yang ditulis
        reps = apply_project(proj, tlp, dry_run=True)
        self.assertTrue(all(r.status in (Status.DRY_RUN, Status.NO_CHANGES) for r in reps), [r.summary() for r in reps])
        self.assertEqual(open(map_path, "rb").read(), before)
        self.assertFalse(os.path.exists(os.path.join(self.dir, ".backup")))
        mrep = next(r for r in reps if r.source.endswith("Map001.json"))
        self.assertIn("+", mrep.unified_diff)
        self.assertTrue(any(c.after.startswith("Halo") for c in mrep.changes))
        # tulis sungguhan
        reps = apply_project(proj, tlp)
        self.assertTrue(all(r.status == Status.OK for r in reps), [r.summary() for r in reps])
        data = json.loads(open(map_path, encoding="utf-8").read())
        lst = data["events"][1]["pages"][0]["list"]
        self.assertEqual([c["code"] for c in lst[:8]], [101, 401, 401, 401, 401, 101, 401, 102])
        self.assertEqual(lst[1]["parameters"][0], "Halo, \\N[1]!")
        self.assertEqual(lst[0]["parameters"][4], "ID:ハロルド")
        self.assertEqual(lst[7]["parameters"][0], ["ID:はい", "ID:いいえ"])
        self.assertEqual(data["data"], [0, 0, 0])
        text = open(map_path, encoding="utf-8").read()
        self.assertTrue(text.startswith('{\n"displayName"'))                  # tata letak editor dijaga
        actors = json.loads(open(os.path.join(self.dir, "www/data/Actors.json"), encoding="utf-8").read())
        self.assertEqual(actors[1]["profile"], "ID:勇者。\n二行目。")
        # terapkan ulang: dasar tetap teks asli dari .backup (tidak ada terjemahan bertumpuk, kunci tetap)
        reps = apply_project(detect_project(self.dir), tlp)
        self.assertTrue(all(r.status == Status.NO_CHANGES for r in reps), [r.summary() for r in reps])
        with open(map_path, encoding="utf-8") as f:
            self.assertNotIn("ID:ID:", f.read())
        segs2 = os.path.join(self.dir, "segs2.jsonl")
        extract_project(detect_project(self.dir), segs2)
        self.assertEqual(sorted(r["id"] for r in read_jsonl(segs2)), sorted(r["id"] for r in read_jsonl(segs)))
        # backup + pulihkan
        bdirs = os.listdir(os.path.join(self.dir, ".backup"))
        self.assertEqual(len(bdirs), 1)
        bdir = os.path.join(self.dir, ".backup", bdirs[0])
        self.assertTrue(os.path.exists(os.path.join(bdir, "www", "data", "Map001.json")))
        restored = restore_backup(bdir)
        self.assertIn("www/data/Map001.json", restored)
        self.assertEqual(open(map_path, "rb").read(), before)

    def test_skips_stale_and_broken_tokens(self):
        fx.make_rpgmv(self.dir)
        src = next(s for s in detect_text_sources(self.dir) if s.rel.endswith("Items.json"))
        segs = os.path.join(self.dir, "s.jsonl")
        extract_segments(src, segs)
        tlp = self.translate_all(segs, lambda r: "Memulihkan 500 HP.")          # token \C[2] \C[0] hilang
        rep = apply_translation(src, tlp)
        self.assertTrue(any("token hilang" in why for _, why in rep.skipped), rep.skipped)
        rows = list(read_jsonl(tlp))
        rows[0]["text"] = "teks lama"
        rows[0]["translation"] = "ID"
        write_jsonl(tlp, rows)
        rep = apply_translation(src, tlp)
        self.assertTrue(any("berubah" in why for _, why in rep.skipped))


class RenpyTest(Base):
    def test_rpy_only_rpyc_untouched(self):
        g = fx.make_renpy(self.dir)
        rpyc = open(os.path.join(g, "script.rpyc"), "rb").read()
        srcs = detect_text_sources(self.dir)
        self.assertEqual([s.rel for s in srcs], ["game/script.rpy"])     # tl/ dan .rpyc tidak diambil
        segs = os.path.join(self.dir, "s.jsonl")
        extract_segments(srcs[0], segs)
        rows = list(read_jsonl(segs))
        texts = [r["text"] for r in rows]
        self.assertEqual(texts, ["こんにちは、[player]！{w}元気？", "ナレーションです。", "どこへ行く？", "町へ", "家へ"])
        self.assertEqual(rows[0]["tokens"], ["[player]", "{w}"])
        self.assertEqual(rows[3]["kind"], "choice")
        tlp = self.translate_all(segs, lambda r: 'Kata "kutip" ' + r["masked"])
        rep = apply_translation(srcs[0], tlp)
        self.assertEqual(rep.status, Status.OK, rep.summary())
        out = open(os.path.join(g, "script.rpy"), encoding="utf-8").read()
        self.assertIn('e "Kata \\"kutip\\" こんにちは、[player]！{w}元気？"', out)
        self.assertIn('"Kata \\"kutip\\" 町へ" if gold > 0:', out)
        self.assertIn('x = "コード内の文字列"', out)
        self.assertEqual(open(os.path.join(g, "script.rpyc"), "rb").read(), rpyc)


class TwineTest(Base):
    def test_html_and_twee(self):
        fx.make_twine(self.dir)
        srcs = {s.format: s for s in detect_text_sources(self.dir)}
        self.assertEqual(set(srcs), {"twine_html", "twee"})
        segs = os.path.join(self.dir, "s.jsonl")
        extract_segments(srcs["twine_html"], segs)
        rows = list(read_jsonl(segs))
        self.assertEqual([r["text"] for r in rows], ['Welcome to the "town".',
                                                     "You have $gold coins. [[Go to market->Market]]",
                                                     "The market is busy & loud."])
        self.assertIn("Go to market", rows[1]["masked"])
        self.assertIn("->Market]]", rows[1]["tokens"])
        tlp = self.translate_all(segs, lambda r: r["masked"].replace("Welcome to the", "Selamat datang di")
                                 .replace("Go to market", "Ke pasar").replace("busy & loud", "ramai & bising"))
        self.assertEqual(apply_translation(srcs["twine_html"], tlp).status, Status.OK)
        with open(os.path.join(self.dir, "story.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn("Selamat datang di &quot;town&quot;.", html)
        self.assertIn("[[Ke pasar-&gt;Market]]", html)
        self.assertIn("ramai &amp; bising", html)
        self.assertIn("&lt;&lt;set $gold to 5&gt;&gt;", html)
        self.assertIn("body { color: red }", html)

        segs2 = os.path.join(self.dir, "s2.jsonl")
        extract_segments(srcs["twee"], segs2)
        rows = list(read_jsonl(segs2))
        self.assertEqual([r["text"] for r in rows], ["Kisah Uji", "Halo, pengembara.",
                                                     "<<if $x>>Sudah datang lagi.<</if>>", "[[Masuk->Ruang]]",
                                                     "Ruangan ini gelap."])


class NeutralTest(Base):
    def test_po_csv_json_ini(self):
        fx.make_neutral(self.dir)
        srcs = {s.format: s for s in detect_text_sources(self.dir)}
        self.assertEqual(set(srcs), {"po", "csv", "json", "ini"})
        self.assertEqual(srcs["ini"].encoding, "shift_jis")
        allsegs = os.path.join(self.dir, "all.jsonl")
        for s in srcs.values():
            extract_segments(s, allsegs, append=True)
        rows = {r["id"]: r for r in read_jsonl(allsegs)}
        self.assertEqual(rows["lang/game.po#E2"]["text"], "Quit the game now?\nUnsaved progress is lost.")
        self.assertEqual(rows["lang/game.po#E3"]["text"], "メインメニュー")             # msgid berupa kunci
        self.assertIn("lang/game.po#E4:plural", rows)
        self.assertEqual(rows["lang/strings.csv#R1:C1"]["text"], "こんにちは, 旅人")
        self.assertIn("lang/ui.json#ui/title", rows)
        self.assertIn("lang/ui.json#ui/start", rows)
        self.assertNotIn("lang/ui.json#ui/icon", rows)
        self.assertNotIn("lang/ui.json#ui/id", rows)
        self.assertEqual(rows["lang/ui.json#dialog/1"]["tokens"], ["{name}"])
        self.assertEqual(rows["config/texts.ini#UI/title"]["text"], "冒険の書")
        self.assertNotIn("config/texts.ini#UI/font", rows)
        tlp = self.translate_all(allsegs, lambda r: r["masked"].replace("Start Game", "Mulai")
                                 .replace("こんにちは, 旅人", "Halo, pengelana").replace("冒険の書", "Buku Petualangan")
                                 .replace("はい", "Ya").replace("Hello", "Halo")
                                 .replace("Quit the game now?", "Keluar sekarang?").replace("apple", "apel"))
        for s in srcs.values():
            rep = apply_translation(s, tlp)
            self.assertIn(rep.status, (Status.OK, Status.PARTIAL), rep.summary())
        po = open(os.path.join(self.dir, "lang/game.po"), encoding="utf-8").read()
        self.assertIn('msgid "Start Game"\nmsgstr "Mulai"', po)
        self.assertIn('msgstr ""\n"Keluar sekarang?\\n"\n"Unsaved progress is lost."', po)
        self.assertIn('msgstr[0] "{0} apel"\nmsgstr[1] "{0} apels"', po)
        csvt = open(os.path.join(self.dir, "lang/strings.csv"), encoding="utf-8").read()
        self.assertIn('GREETING,"こんにちは, 旅人","Halo, pengelana"', csvt)                # kolom id diisi
        js = json.load(open(os.path.join(self.dir, "lang/ui.json"), encoding="utf-8"))
        self.assertEqual(js["ui"]["title"], "Buku Petualangan")
        self.assertEqual(js["ui"]["icon"], "img/icon.png")
        self.assertEqual(js["dialog"][1], "Halo {name}, welcome!")
        ini = open(os.path.join(self.dir, "config/texts.ini"), "rb").read().decode("shift_jis")
        self.assertIn('title = "Buku Petualangan"', ini)
        self.assertIn("ok=Ya", ini)

    def test_encoding_conflict(self):
        fx.make_neutral(self.dir)
        src = next(s for s in detect_text_sources(self.dir) if s.format == "ini")
        segs = os.path.join(self.dir, "s.jsonl")
        extract_segments(src, segs)
        tlp = self.translate_all(segs, lambda r: "Café ✓")
        before = open(src.path, "rb").read()
        rep = apply_translation(src, tlp)
        self.assertEqual(rep.status, Status.ENCODING_ERROR)
        self.assertEqual(open(src.path, "rb").read(), before)
        rep = apply_translation(src, tlp, options={"allow_utf8_fallback": True})
        self.assertEqual(rep.status, Status.OK)
        self.assertIn("Café ✓", open(src.path, encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
