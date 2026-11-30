"""Interner Code und Arbeitsdaten dürfen nicht öffentlich ausgeliefert werden; was die Seite braucht, bleibt offen."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUST_BLOCK = ["/core/*", "/scripts/*", "/tests/*", "/docs/*", "/reports/*", "/backups/*", "/data/state/*",
              "/data/amazon_candidates/*", "/data/amazon_reference_images/*", "/data/pipeline_approvals.json",
              "/data/pipeline_known_issues.json", "/.env.example", "/requirements-build.txt", "/netlify.toml"]
MUST_STAY_PUBLIC = ["/data/products.json", "/data/config.json", "/data/pinterest_content.json",
                    "/data/content/camp-001.de.json", "/data/i18n/de.json", "/assets/products/camp-001.webp",
                    "/js/products.js", "/sitemap.xml", "/produkt/camp-001/"]


def rules():
    text = (ROOT / "netlify.toml").read_text(encoding="utf-8")
    out = []
    for block in text.split("[[redirects]]")[1:]:
        m = re.search(r'from\s*=\s*"([^"]+)"', block)
        if m and "status = 404" in block and "force = true" in block:
            out.append(m.group(1))
    return out


def matches(pattern, path):
    if pattern.endswith("/*"):
        return path.startswith(pattern[:-1])
    return path == pattern


class ExposureTests(unittest.TestCase):
    def test_internal_paths_are_blocked(self):
        r = rules()
        for path in MUST_BLOCK:
            self.assertTrue(any(matches(p, path) for p in r), "nicht gesperrt: " + path)

    def test_public_paths_not_blocked(self):
        r = rules()
        for path in MUST_STAY_PUBLIC:
            self.assertFalse(any(matches(p, path) for p in r), "versehentlich gesperrt: " + path)

    def test_site_does_not_reference_blocked_paths(self):
        pattern = re.compile(r"/(core|scripts|tests|docs|reports|backups)/|/data/(state|amazon_candidates|amazon_reference_images|pipeline_)")
        for f in list((ROOT / "js").glob("*.js")) + list(ROOT.glob("*.html")):
            self.assertIsNone(pattern.search(f.read_text(encoding="utf-8")), "interner Pfad in " + f.name)


if __name__ == "__main__":
    unittest.main()
