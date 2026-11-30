"""Nur Öffentliches wird ausgeliefert: dist/ (Allowlist) enthält keinen internen Code und keine Arbeitsdaten,
aber alles, was Website, n8n-Bot und Pinterest brauchen."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_public  # noqa: E402

MUST_BE_PUBLIC = ["index.html", "404.html", "product.html", "category.html", "data/products.json", "data/config.json",
                  "data/pinterest_content.json", "data/pinterest_publication_ledger.json", "data/content/camp-001.de.json",
                  "data/i18n/de.json", "assets/products/camp-001.webp", "js/products.js", "styles.css", "sitemap.xml",
                  "robots.txt", "_headers", "produkt/camp-001/index.html", "en/product/camp-001/index.html"]
MUST_BE_PRIVATE = ["core", "scripts", "tests", "docs", "reports", "backups", "README.md", ".env.example",
                   "requirements-build.txt", "netlify.toml", "MEHSUL_QAYDALARI.md", "data/state",
                   "data/amazon_candidates", "data/amazon_reference_images", "data/verified_identities",
                   "data/pipeline_approvals.json", "data/pipeline_known_issues.json"]


class DistExposureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="ddf-dist-")
        built = build_public.build(ROOT, out_name="dist")  # entsteht im Projekt (per .gitignore ignoriert) ...
        cls.dist = Path(cls.tmp) / "dist"
        shutil.move(str(built), str(cls.dist))             # ... und wird sofort ins Temp-Verzeichnis verschoben
        cls.problems = build_public.verify(cls.dist)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_builder_reports_no_problems(self):
        self.assertEqual(self.problems, [])

    def test_public_files_are_present(self):
        for rel in MUST_BE_PUBLIC:
            self.assertTrue((self.dist / rel).exists(), "fehlt in dist: " + rel)

    def test_internal_files_are_absent(self):
        for rel in MUST_BE_PRIVATE:
            self.assertFalse((self.dist / rel).exists(), "intern, aber in dist: " + rel)

    def test_no_source_or_secret_files_anywhere_in_dist(self):
        bad = [str(f.relative_to(self.dist)) for f in self.dist.rglob("*")
               if f.suffix in (".py", ".md", ".pdf", ".toml", ".txt") and f.name != "robots.txt" or f.name.startswith(".env")]
        self.assertEqual(bad, [])

    def test_site_does_not_reference_private_paths(self):
        pattern = re.compile(r"/(core|scripts|tests|docs|reports|backups)/|/data/(state|amazon_candidates|amazon_reference_images|verified_identities|pipeline_)")
        for f in list((ROOT / "js").glob("*.js")) + list(ROOT.glob("*.html")):
            self.assertIsNone(pattern.search(f.read_text(encoding="utf-8")), "interner Pfad in " + f.name)

    def test_netlify_publishes_only_dist(self):
        toml = (ROOT / "netlify.toml").read_text(encoding="utf-8")
        self.assertRegex(toml, r'publish\s*=\s*"dist"')
        self.assertIn("pipeline_post_add.py --mode netlify", toml)

    def test_dist_is_not_committed(self):
        self.assertIn("dist/", (ROOT / ".gitignore").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
