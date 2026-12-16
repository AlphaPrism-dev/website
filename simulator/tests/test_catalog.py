import base64
import json
from pathlib import Path
import unittest
import zipfile

from tools.catalog import released, unpack, sha

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".work/upstream"
DIST = ROOT / "dist"


class TestCatalog(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((DIST / "catalog.json").read_text())

    def test_release_and_channels(self):
        apps, _ = released(CACHE / "release.zip")
        expected = {sha(data) for data in apps.values()}
        self.assertEqual({app["hash"] for app in self.catalog["stable"]}, expected)

        def ids(scope):
            return {app["id"] for app in self.catalog[scope]}

        self.assertLessEqual(ids("package"), ids("all"))
        self.assertTrue({"FilmSims3D", "RecipeLab", "Cine422"} <= ids("package"))
        self.assertNotIn("HelloA7M3", ids("package"))
        self.assertEqual(len(ids("all")), len(self.catalog["all"]))
        self.assertLessEqual(len(ids("all")), 16)
        self.assertNotIn("OpenGate32", ids("all"))

    def test_code_integrity(self):
        files = {p.stem: p for p in (CACHE / "mods").rglob("*.mod")}
        for app in self.catalog["all"]:
            if not app.get("guest"):
                continue
            raw = files[app["id"]].read_bytes()
            self.assertEqual(sha(raw), app["hash"])
            name, code, sub, *_ = unpack(raw)
            self.assertEqual(name, app["name"])
            self.assertEqual(code, base64.b64decode(app["guest"]["code"]))
            self.assertEqual(sub, base64.b64decode(app["menu"])[92:])
            corrupt = bytearray(raw)
            corrupt[68 + 40 * raw[64]] ^= 1
            with self.assertRaises(ValueError):
                unpack(corrupt)
            if sub:
                corrupt = bytearray(raw)
                corrupt[-1] ^= 1
                with self.assertRaises(ValueError):
                    unpack(corrupt)

    def test_distribution(self):
        web_preview = CACHE / "mods/holy_grail/build/Time-Lapse-Overdrive.html"
        self.assertEqual((DIST / "time-lapse.html").read_bytes(), web_preview.read_bytes())
        self.assertFalse(any(p.suffix in (".so", ".mod", ".TAR", ".elf") for p in DIST.rglob("*")))
        with zipfile.ZipFile(DIST / "source.zip") as z:
            self.assertIn("upstream/mods/ilce_7m3/color/NOTICE.md", z.namelist())
            self.assertIn("upstream/mods/holy_grail/src/grail.c", z.namelist())
            self.assertIn("upstream/loader/tools/native_camera/mlv2/core.c", z.namelist())
            self.assertIn("upstream/loader/LICENSE", z.namelist())
            self.assertNotIn("upstream/loader/tools/research/install_mlv2.py", z.namelist())
            self.assertFalse(any(s.startswith("/") or ".." in Path(s).parts for s in z.namelist()))
