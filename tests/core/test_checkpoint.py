import json
import os
import shutil
import tempfile
import unittest

from core.applicators import apply_project
from core.checkpoint import CheckpointStore, run_translation
from core.detectors import detect_project
from core.extractors import extract_source
from core.models import QuotaExhausted, Status
from core.translate_stub import LLMTranslateStub, echo_translate_batch

from . import fixtures as fx


class CheckpointTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ngerti_ckpt_")
        fx.make_rpgmv(self.dir)
        self.proj = detect_project(self.dir)
        self.db = os.path.join(self.dir, "_kerja", "checkpoint.sqlite")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def load(self, store):
        pid = store.register_project(self.proj)
        for s in self.proj.sources:
            store.load_segments(pid, extract_source(s))
        return pid

    def test_quota_pause_and_resume(self):
        calls = {"n": 0}

        def flaky(segs):
            calls["n"] += 1
            if calls["n"] == 3:
                raise QuotaExhausted("429 kuota habis")
            return ["ID " + s.masked for s in segs]

        with CheckpointStore(self.db) as st:
            pid = self.load(st)
            total = st.state(pid).total
            res = run_translation(st, pid, flaky, batch_size=4)
            self.assertEqual(res.status, Status.PAUSED_QUOTA)
            state = res.data["state"]
            self.assertEqual(state.done, 8)
            self.assertEqual(state.stopped_reason, "kuota")
            self.assertTrue(state.last_file)
            self.assertGreaterEqual(state.last_offset, 0)
            self.assertTrue(state.segment_hash)
        # sesi baru (aplikasi ditutup lalu dibuka lagi): lanjut dari posisi terakhir
        seen = []
        with CheckpointStore(self.db) as st:
            pid = self.load(st)                                       # muat ulang tidak menghapus kemajuan
            self.assertEqual(st.state(pid).done, 8)

            def rest(segs):
                seen.extend(s.id for s in segs)
                return ["ID " + s.masked for s in segs]
            out = os.path.join(self.dir, "tl.jsonl")
            res = run_translation(st, pid, rest, batch_size=50, out_jsonl=out)
            self.assertEqual(res.status, Status.OK)
            self.assertTrue(res.data["state"].finished)
            self.assertEqual(len(seen), total - 8)
            rows = [json.loads(x) for x in open(out, encoding="utf-8")]
            self.assertEqual(len(rows), total)
        reps = apply_project(self.proj, out)
        self.assertTrue(all(r.status == Status.OK for r in reps), [r.summary() for r in reps])

    def test_changed_text_requeues_and_cancel(self):
        with CheckpointStore(self.db) as st:
            pid = self.load(st)
            run_translation(st, pid, echo_translate_batch)
            self.assertTrue(st.state(pid).finished)
            seg = extract_source(self.proj.sources[0])[0]
            seg.text += "（改）"
            st.load_segments(pid, [seg])
            self.assertEqual([s.id for s in st.pending(pid)], [seg.id])
            res = run_translation(st, pid, echo_translate_batch, should_stop=lambda: True)
            self.assertEqual(res.status, Status.PARTIAL)
            self.assertEqual(st.state(pid).stopped_reason, "dibatalkan")

    def test_llm_stub(self):
        stub = LLMTranslateStub(send=lambda prompt: json.dumps(["A ⟦0⟧", "B"]))
        with CheckpointStore(self.db) as st:
            pid = self.load(st)
            segs = st.pending(pid, 2)
            self.assertIn("⟦n⟧", stub.build_prompt(segs))
            self.assertEqual(stub(segs), ["A ⟦0⟧", "B"])
        with self.assertRaises(NotImplementedError):
            LLMTranslateStub()(segs)


if __name__ == "__main__":
    unittest.main()
