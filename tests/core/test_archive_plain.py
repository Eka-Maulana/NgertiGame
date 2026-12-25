import os
import shutil
import struct
import tempfile
import unittest

from core import archive_plain
from core.archive_plain import safe_join
from core.models import Status

from . import fixtures as fx

FILES = {"game/script.rpy": b'label start:\n    "Halo"\n', "images/bg.png": b"\x89PNG-dummy" * 50,
         "data/日本語.txt": "テキスト".encode("utf-8")}


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ngerti_arc_")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def roundtrip(self, path, expect_adapter):
        ad = archive_plain.get_adapter(path)
        self.assertIsNotNone(ad, path)
        self.assertEqual(ad.name, expect_adapter)
        lst = ad.list_entries(path)
        self.assertEqual(lst.status, Status.OK, lst.message)
        self.assertEqual(sorted(e.name for e in lst.entries), sorted(FILES))
        out = os.path.join(self.dir, "out_" + expect_adapter)
        res = archive_plain.extract(path, out)
        self.assertEqual(res.status, Status.OK, res.message)
        for name, data in FILES.items():
            with open(os.path.join(out, *name.split("/")), "rb") as f:
                self.assertEqual(f.read(), data)

    def assertEncrypted(self, path, adapter=None):
        res = archive_plain.list_entries(path)
        self.assertEqual(res.status, Status.ENCRYPTED_UNSUPPORTED, res.message)
        out = os.path.join(self.dir, "tidak_boleh_ada")
        ex = archive_plain.extract(path, out)
        self.assertEqual(ex.status, Status.ENCRYPTED_UNSUPPORTED)
        self.assertFalse(os.path.exists(out))

    def test_rpa(self):
        self.roundtrip(fx.make_rpa(os.path.join(self.dir, "a3.rpa"), FILES, "3.0"), "rpa")
        self.roundtrip(fx.make_rpa(os.path.join(self.dir, "a2.rpa"), FILES, "2.0"), "rpa")
        p = fx.make_rpa(os.path.join(self.dir, "mod.rpa"), FILES, "3.0")
        b = bytearray(open(p, "rb").read())
        b[:7] = b"RPA-9.9"
        open(p, "wb").write(bytes(b))
        self.assertEncrypted(p)
        p = fx.make_rpa(os.path.join(self.dir, "bad.rpa"), FILES, "3.0")
        b = bytearray(open(p, "rb").read())
        off = int(b[8:24], 16)
        b[off:off + 8] = b"\xde\xad\xbe\xef" * 2                 # indeks tidak bisa dibuka = disamarkan
        open(p, "wb").write(bytes(b))
        self.assertEncrypted(p)

    def test_xp3(self):
        self.roundtrip(fx.make_xp3(os.path.join(self.dir, "data.xp3"), FILES), "xp3")
        self.roundtrip(fx.make_xp3(os.path.join(self.dir, "raw.xp3"), FILES, compress=False), "xp3")
        self.assertEncrypted(fx.make_xp3(os.path.join(self.dir, "prot.xp3"), FILES, protect=True))
        self.assertEncrypted(fx.make_xp3(os.path.join(self.dir, "enc.xp3"), FILES, corrupt_adler=True))
        self.assertEncrypted(fx.make_xp3(os.path.join(self.dir, "hash.xp3"), FILES, extra_chunk=b"hnfn"))

    def test_pck(self):
        self.roundtrip(fx.make_pck(os.path.join(self.dir, "g2.pck"), FILES, 2), "pck")
        self.roundtrip(fx.make_pck(os.path.join(self.dir, "g1.pck"), FILES, 1), "pck")
        self.roundtrip(fx.make_pck(os.path.join(self.dir, "game.exe"), FILES, 2, embed_prefix=b"MZ" + b"\0" * 500),
                       "pck")
        self.assertEncrypted(fx.make_pck(os.path.join(self.dir, "d.pck"), FILES, 2, dir_encrypted=True))
        self.assertEncrypted(fx.make_pck(os.path.join(self.dir, "f.pck"), FILES, 2, file_encrypted=True))

    def test_asar_zip(self):
        self.roundtrip(fx.make_asar(os.path.join(self.dir, "app.asar"), FILES), "asar")
        self.assertEncrypted(fx.make_asar(os.path.join(self.dir, "x.asar"), FILES, broken_header=True))
        self.roundtrip(fx.make_zip(os.path.join(self.dir, "game.zip"), FILES), "zip")
        apk = fx.make_zip(os.path.join(self.dir, "game.apk"), FILES)
        self.roundtrip(apk, "zip")
        enc = fx.make_zip(os.path.join(self.dir, "enc.zip"), FILES)
        fx.mark_zip_encrypted(enc)
        self.assertEncrypted(enc)

    def test_zip_slip_and_unknown(self):
        with self.assertRaises(ValueError):
            safe_join(self.dir, "../luar.txt")
        with self.assertRaises(ValueError):
            safe_join(self.dir, "C:/Windows/x")
        bad = fx.make_zip(os.path.join(self.dir, "slip.zip"), {"../../luar.txt": b"x"})
        res = archive_plain.extract(bad, os.path.join(self.dir, "o"))
        self.assertEqual(res.status, Status.CORRUPT)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "luar.txt")))
        other = fx.write(os.path.join(self.dir, "x.bin"), b"\0" * 100)
        self.assertEqual(archive_plain.list_entries(other).status, Status.UNSUPPORTED_FORMAT)


if __name__ == "__main__":
    unittest.main()
