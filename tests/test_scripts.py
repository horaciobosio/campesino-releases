import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import catalog  # noqa: E402
import release_notes  # noqa: E402


class ClassifyTest(unittest.TestCase):
    def test_spanish_verbs_and_gitmoji(self):
        cases = {
            "Agregar ingles: la app ahora esta en español": ("Novedades", "Agregar ingles: la app ahora esta en español"),
            "Arreglar compilación en CI": ("Correcciones", "Arreglar compilación en CI"),
            "TV: arreglar recortes de texto": ("Mejoras", "TV: arreglar recortes de texto"),
            "✨: add price entity": ("Novedades", "add price entity"),
            "🐛: fix crash on start": ("Correcciones", "fix crash on start"),
            "🎨: new icon": ("Mejoras", "new icon"),
        }
        for subject, expected in cases.items():
            self.assertEqual(release_notes.classify(subject), expected, subject)

    def test_housekeeping_is_hidden(self):
        for subject in ("👷: stop asking the ci sdk", "CI: mover la limpieza", "Reintentar build: fallo transitorio", "🔖: v1.0.0"):
            self.assertIsNone(release_notes.classify(subject), subject)


class VersionCodeTest(unittest.TestCase):
    def test_codes_increase_with_the_version(self):
        self.assertEqual(catalog.version_code("v1.2.3"), 1_002_003)
        self.assertLess(catalog.version_code("1.9.999"), catalog.version_code("1.10.0"))
        self.assertLess(catalog.version_code("1.999.0"), catalog.version_code("2.0.0"))

    def test_rejects_non_versions(self):
        for bad in ("latest", "1.2", "v1.2.3-beta", "1.1000.0"):
            with self.assertRaises(SystemExit):
                catalog.version_code(bad)


class CatalogTest(unittest.TestCase):
    def run_add(self, root, version, date):
        notes = root / "notes.md"
        notes.write_text("### Novedades\n- Algo <nuevo> & mejor\n", encoding="utf-8")
        subprocess.run([
            sys.executable, str(ROOT / "scripts" / "catalog.py"), "--root", str(root), "add",
            "--app", "speed", "--version", version, "--apk-url", f"https://x/{version}.apk",
            "--sha256", "abc", "--size", "123", "--notes-file", str(notes), "--date", date,
        ], check=True)

    def test_add_builds_catalog_and_feed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "apps").mkdir()
            (root / "apps" / "speed.json").write_text(json.dumps({"id": "speed", "name": "Campesino Speed"}), encoding="utf-8")
            (root / "apps" / "file.json").write_text(json.dumps({"id": "file", "name": "Campesino File"}), encoding="utf-8")

            self.run_add(root, "v1.0.0", "2026-12-01T10:00:00Z")
            self.run_add(root, "v1.1.0", "2026-12-10T10:00:00Z")
            self.run_add(root, "v1.1.0", "2026-12-11T10:00:00Z")  # re-run of the same tag

            data = json.loads((root / "catalogo.json").read_text(encoding="utf-8"))
            speed = next(app for app in data["apps"] if app["id"] == "speed")
            self.assertEqual([v["version"] for v in speed["versions"]], ["1.1.0", "1.0.0"])
            self.assertEqual(speed["latest"]["versionCode"], 1_001_000)
            self.assertIsNone(next(app for app in data["apps"] if app["id"] == "file")["latest"])
            self.assertEqual(data["updated"], "2026-12-11T10:00:00Z")

            feed = (root / "feed.xml").read_text(encoding="utf-8")
            self.assertEqual(feed.count("<item>"), 2)
            self.assertIn("&lt;nuevo&gt; &amp; mejor", feed)

    def test_unknown_app_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "apps").mkdir()
            result = subprocess.run([
                sys.executable, str(ROOT / "scripts" / "catalog.py"), "--root", str(root), "add",
                "--app", "nope", "--version", "1.0.0", "--apk-url", "u", "--sha256", "s", "--size", "1",
                "--notes-file", __file__,
            ], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Unknown app", result.stderr)


if __name__ == "__main__":
    unittest.main()
