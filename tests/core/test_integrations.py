import json
import os
import shutil
import struct
import tempfile
import unittest

from core.integrations import (ConfigError, GameMakerIntegration, GodotIntegration, RenpyIntegration,
                               UnityIntegration, UnrealIntegration, get_integration, load_config)
from core.integrations.unity_adapter import bundle_encrypted
from core.integrations.unreal_adapter import (LOCRES_MAGIC, LocRes, Pak, export_locres_csv, export_locres_po,
                                              import_locres_csv, import_locres_po, read_locres, write_locres,
                                              write_pak_v3)
from core.models import Status

from . import fixtures as fx


def sample_locres(version=3):
    return LocRes(version, [("Game", 111, [["Greeting", 1, 2, "こんにちは"], ["Bye", 3, 4, "さようなら"]]),
                            ("UI", 222, [["Start", 5, 6, "スタート"], ["Dup", 7, 8, "こんにちは"]])])


class IntegrationTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ngerti_int_")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_config_rejects_keys(self):
        p = fx.write(os.path.join(self.dir, "integrations.json"), json.dumps({"unreal": {"aes_key": "0x00"}}))
        with self.assertRaises(ConfigError):
            load_config(p)
        with self.assertRaises(ConfigError):
            UnityIntegration({"decrypt_key": "x"})
        with self.assertRaises(ConfigError):
            GodotIntegration({"tidak_dikenal": 1})
        p = fx.write(os.path.join(self.dir, "ok.json"), json.dumps({"unreal": {"culture": "ja"}}))
        self.assertEqual(load_config(p)["unreal"]["culture"], "ja")

    def test_gamemaker(self):
        p = fx.make_gamemaker(os.path.join(self.dir, "data.win"),
                              ["obj_player", "Hello, traveler!", "こんにちは。", "spr_idle", "x = 1;"])
        it = get_integration(p, {})
        self.assertIsInstance(it, GameMakerIntegration)
        res = it.list(p)
        self.assertEqual(res.status, Status.OK)
        self.assertEqual([i["text"] for i in res.items], ["Hello, traveler!", "こんにちは。"])
        info = json.loads(res.message)
        self.assertEqual(info["name"], "UjiGame")
        self.assertEqual(info["bytecode_version"], 17)
        self.assertEqual(info["version"], [1, 2, 3, 4])
        out = it.extract(p, os.path.join(self.dir, "gm"))
        self.assertEqual(out.status, Status.OK)
        self.assertTrue(os.path.exists(os.path.join(self.dir, "gm", "strings.jsonl")))
        packed = fx.write(os.path.join(self.dir, "game.unx"), b"\x78\x9c" + b"\0" * 64)
        self.assertEqual(GameMakerIntegration({}).list(packed).status, Status.ENCRYPTED_UNSUPPORTED)

    def test_locres_roundtrip_and_csv_po(self):
        for ver in (3, 2, 1, -1):
            lr = sample_locres(ver)
            back = read_locres(write_locres(lr))
            self.assertEqual([(n, [k[0] for k in ks], [k[3] for k in ks]) for n, _h, ks in back.namespaces],
                             [(n, [k[0] for k in ks], [k[3] for k in ks]) for n, _h, ks in lr.namespaces])
        lr = sample_locres()
        csvp = os.path.join(self.dir, "Game.csv")
        self.assertEqual(export_locres_csv(lr, csvp), 4)
        rows = open(csvp, encoding="utf-8-sig").read().splitlines()
        rows[1] = rows[1].rstrip(",") + ",Halo"
        open(csvp, "w", encoding="utf-8-sig").write("\n".join(rows) + "\n")
        self.assertEqual(import_locres_csv(lr, csvp), 1)
        self.assertEqual(read_locres(write_locres(lr)).namespaces[0][2][0][3], "Halo")
        pop = os.path.join(self.dir, "Game.po")
        export_locres_po(lr, pop)
        txt = open(pop, encoding="utf-8").read().replace('msgid "スタート"\nmsgstr ""', 'msgid "スタート"\nmsgstr "Mulai"')
        open(pop, "w", encoding="utf-8").write(txt)
        self.assertEqual(import_locres_po(lr, pop), 1)
        self.assertEqual(lr.namespaces[1][2][0][3], "Mulai")

    def test_unreal_pak_plain_and_encrypted(self):
        data = write_locres(sample_locres())
        pak = os.path.join(self.dir, "Game-Windows.pak")
        write_pak_v3(pak, "../../../", {"Game/Content/Localization/Game/ja/Game.locres": data,
                                         "Game/Content/Localization/Game/en/Game.locres": data,
                                         "Game/Content/Maps/Level.umap": b"umap"})
        it = UnrealIntegration({"culture": "ja"})
        self.assertTrue(it.can_handle(pak))
        res = it.list(pak)
        self.assertEqual(res.status, Status.OK)
        self.assertEqual([i["name"] for i in res.items], ["Game/Content/Localization/Game/ja/Game.locres",
                                                          "Game/Content/Maps/Level.umap"])
        out = it.extract(pak, os.path.join(self.dir, "ue"))
        self.assertEqual(out.status, Status.OK)
        loc = os.path.join(self.dir, "ue", "Game", "Content", "Localization", "Game", "ja", "Game.locres")
        self.assertEqual(open(loc, "rb").read(), data)
        ex = UnrealIntegration({}).extract(loc, os.path.join(self.dir, "csv"))
        self.assertTrue(ex.files[0].endswith("Game.csv"))
        # indeks terenkripsi: bit enkripsi di footer v4+ -> tidak diproses
        enc = os.path.join(self.dir, "enc.pak")
        footer = bytes([1]) + struct.pack("<IIQQ", 0x5A6F12E1, 4, 0, 0) + b"\0" * 20
        fx.write(enc, b"\0" * 64 + footer)
        self.assertEqual(UnrealIntegration({}).list(enc).status, Status.ENCRYPTED_UNSUPPORTED)

    def test_godot_renpy_wrappers(self):
        pck = fx.make_pck(os.path.join(self.dir, "g.pck"), {"lang/tr.csv": b"keys,ja\n", "a.png": b"x"}, 2)
        g = GodotIntegration({"only_text_resources": True})
        self.assertEqual([i["text"] for i in g.list(pck).items], [True, False])
        res = g.extract(pck, os.path.join(self.dir, "gd"))
        self.assertEqual(res.files, ["lang/tr.csv"])
        enc = fx.make_pck(os.path.join(self.dir, "e.pck"), {"a": b"x"}, 2, dir_encrypted=True)
        self.assertEqual(g.list(enc).status, Status.ENCRYPTED_UNSUPPORTED)
        rpa = fx.make_rpa(os.path.join(self.dir, "archive.rpa"), {"script.rpyc": b"c", "bg.png": b"p"})
        r = RenpyIntegration({"only_scripts": True})
        self.assertEqual(r.extract(rpa, os.path.join(self.dir, "rp")).files, ["script.rpyc"])

    def test_unity_precheck(self):
        self.assertTrue(bundle_encrypted(fx.make_unityfs_header("2019.4.40f1", 0x243)))
        self.assertFalse(bundle_encrypted(fx.make_unityfs_header("2022.3.10f1", 0x243)))   # 0x200 = padding baru
        self.assertTrue(bundle_encrypted(fx.make_unityfs_header("2022.3.10f1", 0x1043)))
        enc = fx.write(os.path.join(self.dir, "enc.bundle"), fx.make_unityfs_header("2019.4.1f1", 0x243))
        u = UnityIntegration({})
        self.assertTrue(u.can_handle(enc))
        self.assertEqual(u.list(enc).status, Status.ENCRYPTED_UNSUPPORTED)
        plain = fx.write(os.path.join(self.dir, "plain.bundle"), fx.make_unityfs_header("2021.3.1f1", 0x43))
        res = u.list(plain)
        if u.dependency():
            self.assertEqual(res.status, Status.DEPENDENCY_MISSING)
        else:
            self.assertIn(res.status, (Status.OK, Status.CORRUPT))


if __name__ == "__main__":
    unittest.main()
