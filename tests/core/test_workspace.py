import os
import shutil
import tempfile
import unittest

from core.detectors import detect_project
from core.models import Status
from core.workspace import game_work_dir, prepare_input

from . import fixtures as fx


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ngerti_ws_")
        self.root = os.path.join(self.dir, "NgertiGame")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def apk_bytes(self):
        src = os.path.join(self.dir, "src")
        fx.make_rpgmv(os.path.join(src, "assets"))
        files = {}
        for d, _, fs in os.walk(src):
            for f in fs:
                p = os.path.join(d, f)
                files[os.path.relpath(p, src).replace(os.sep, "/")] = open(p, "rb").read()
        files["AndroidManifest.xml"] = b"\0binary"
        return files

    def test_folder_apk_xapk(self):
        res = prepare_input(self.dir, self.root)
        self.assertEqual(res.data["kind"], "folder")
        apk = fx.make_zip(os.path.join(self.dir, "Game.apk"), self.apk_bytes())
        res = prepare_input(apk, self.root)
        self.assertEqual(res.status, Status.OK, res.message)
        work = res.data["game_dir"]
        self.assertEqual(work, game_work_dir(apk, self.root))
        self.assertTrue(work.startswith(os.path.join(self.root, "_game")))
        self.assertEqual(detect_project(work).engine, "rpgmv")
        self.assertEqual(prepare_input(apk, self.root).message, "memakai hasil ekstrak sebelumnya")

        base = fx.make_zip(os.path.join(self.dir, "tmp", "base.apk"), self.apk_bytes())
        split = fx.make_zip(os.path.join(self.dir, "tmp", "config.arm64_v8a.apk"), {"lib/arm64-v8a/x.so": b"so"})
        xapk = fx.make_zip(os.path.join(self.dir, "Game.xapk"), {
            "base.apk": open(base, "rb").read(), "config.arm64_v8a.apk": open(split, "rb").read(),
            "Android/obb/com.x/main.1.com.x.obb": b"obbdata", "manifest.json": b"{}"})
        res = prepare_input(xapk, self.root)
        self.assertEqual(res.status, Status.OK, res.message)
        self.assertEqual(detect_project(res.data["game_dir"]).engine, "rpgmv")
        self.assertTrue(os.path.exists(os.path.join(res.data["game_dir"], "obb", "main.1.com.x.obb")))
        self.assertFalse(os.path.exists(res.data["game_dir"] + ".paket"))

    def test_encrypted_apk(self):
        apk = fx.make_zip(os.path.join(self.dir, "Enc.apk"), {"assets/a.txt": b"x"})
        fx.mark_zip_encrypted(apk)
        self.assertEqual(prepare_input(apk, self.root).status, Status.ENCRYPTED_UNSUPPORTED)


if __name__ == "__main__":
    unittest.main()
