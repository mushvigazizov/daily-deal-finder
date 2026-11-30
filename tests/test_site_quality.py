"""Qualitätstests für die Website (nur lesend – ändern keine Daten).

Prüft: Produktbestand, Affiliate-Links, Sitemap, HTML-Grundstruktur,
Kategorien, Vorschaubilder, Pinterest-Feed-Verweise und das Fehlen von
Preis-/Bewertungsanzeigen im Frontend-Code.
"""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.audit_affiliate_links import audit  # noqa: E402


def products():
    return json.loads((ROOT / "data/products.json").read_text(encoding="utf-8"))["products"]


def is_public(p):
    return (
        p.get("active", True) is not False
        and p.get("identity_locked") is True
        and p.get("verification_status") == "verified"
        and p.get("amazon_link_type") == "product"
    )


class ProductDataTests(unittest.TestCase):
    def test_all_products_preserved(self):
        self.assertGreaterEqual(len(products()), 84)

    def test_ids_unique(self):
        ids = [p["id"] for p in products()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_affiliate_audit_has_no_hard_errors(self):
        result = audit(ROOT)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["tag"], "dailydealf038-21")

    def test_every_category_has_german_and_english_title(self):
        for lang in ("de", "en"):
            i18n = json.loads((ROOT / f"data/i18n/{lang}.json").read_text(encoding="utf-8"))
            for category in {p["category"] for p in products() if p.get("active", True)}:
                with self.subTest(lang=lang, category=category):
                    self.assertIn(category, i18n["categories"])
                    self.assertTrue(i18n["categories"][category]["title"])

    def test_product_images_have_thumbnails(self):
        missing = []
        for p in products():
            image = p.get("image") or ""
            if is_public(p) and (ROOT / image).exists():
                if not (ROOT / "assets/products/thumbs" / Path(image).name).exists():
                    missing.append(p["id"])
        self.assertEqual(missing, [], "scripts/make_thumbnails.py ausführen")

    def test_no_ascii_umlaut_typos_in_german_texts(self):
        pattern = re.compile(r"\b(fur|Fur|Wassersaule|Qualitat|bewahrte|Zundung|Tagesausfluge|ermoglichen)\b")
        files = [ROOT / "data/products.json", *sorted((ROOT / "data/content").glob("*.de.json"))]
        for f in files:
            with self.subTest(file=f.name):
                self.assertIsNone(pattern.search(f.read_text(encoding="utf-8")))


class PinterestFeedTests(unittest.TestCase):
    def test_feed_points_to_existing_products(self):
        feed = json.loads((ROOT / "data/pinterest_content.json").read_text(encoding="utf-8"))
        ids = {p["id"] for p in products()}
        for pin in feed["pins"]:
            with self.subTest(pin=pin["product_id"]):
                self.assertIn(pin["product_id"], ids)
                self.assertTrue(pin["target_url"].startswith("/product.html?id="))

    def test_pin_url_scheme_still_supported_by_product_page(self):
        html = (ROOT / "product.html").read_text(encoding="utf-8")
        js = (ROOT / "js/products.js").read_text(encoding="utf-8")
        self.assertIn("initProductPage", html)
        self.assertIn("get('id')", js)


class SitemapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")

    def test_contains_every_public_product(self):
        for p in products():
            if is_public(p):
                with self.subTest(id=p["id"]):
                    self.assertIn(f"/produkt/{p['id']}/</loc>", self.sitemap)
                    self.assertIn(f"/en/product/{p['id']}/</loc>", self.sitemap)

    def test_contains_guides_and_policies(self):
        for page in sorted(ROOT.glob("ratgeber-*.html")):
            self.assertIn(f"/{page.name}</loc>", self.sitemap)
        for page in ("about.html", "impressum.html", "privacy.html", "affiliate-disclosure.html"):
            self.assertIn(f"/{page}</loc>", self.sitemap)

    def test_no_inactive_product(self):
        for p in products():
            if p.get("active", True) is False:
                self.assertNotIn(f"/{p['id']}/</loc>", self.sitemap)


class HtmlStructureTests(unittest.TestCase):
    pages = sorted(ROOT.glob("*.html"))

    def test_every_page_has_viewport_header_and_menu_script(self):
        for page in self.pages:
            html = page.read_text(encoding="utf-8")
            with self.subTest(page=page.name):
                self.assertIn('name="viewport"', html)
                self.assertIn('class="menu-toggle"', html)
                self.assertIn("/js/nav.js", html)
                self.assertIn("skip-link", html)
                self.assertEqual(html.count("<h1"), 1 if page.name != "product.html" else 0)

    def test_internal_links_exist(self):
        for page in self.pages:
            html = page.read_text(encoding="utf-8")
            for href in re.findall(r'href="(/[^"#?]*)', html):
                if href == "/":
                    continue
                with self.subTest(page=page.name, href=href):
                    self.assertTrue((ROOT / href.lstrip("/")).exists(), href)

    def test_homepage_seo_basics(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="de">', html)
        self.assertIn('hreflang="x-default"', html)
        self.assertIn("application/ld+json", html)
        self.assertEqual(html.count('rel="canonical"'), 1)

    def test_all_five_guides_linked_from_homepage(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for page in sorted(ROOT.glob("ratgeber-*.html")):
            self.assertIn(f'href="/{page.name}"', html)

    def test_guides_show_affiliate_note_before_content(self):
        for page in sorted(ROOT.glob("ratgeber-*.html")):
            html = page.read_text(encoding="utf-8")
            with self.subTest(page=page.name):
                self.assertIn("affiliate-note", html)
                self.assertLess(html.index("affiliate-note"), html.index("<h2"))


class FrontendCodeTests(unittest.TestCase):
    def test_no_price_or_rating_rendering(self):
        for name in ("products.js", "category.js"):
            source = (ROOT / "js" / name).read_text(encoding="utf-8")
            with self.subTest(file=name):
                for forbidden in ("€", "product.rating", "review_count", "p.rating", "price"):
                    self.assertNotIn(forbidden, source.replace("price-note", "").replace("product.price_note", ""))

    def test_javascript_syntax(self):
        if not shutil.which("node"):
            self.skipTest("node nicht installiert")
        for js in sorted((ROOT / "js").glob("*.js")):
            with self.subTest(file=js.name):
                result = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_json_files_valid(self):
        for f in [*(ROOT / "data").glob("*.json"), *(ROOT / "data/i18n").glob("*.json")]:
            with self.subTest(file=f.name):
                json.loads(f.read_text(encoding="utf-8"))


class ContentConsistencyTests(unittest.TestCase):
    def test_every_active_product_has_german_and_english_content(self):
        for p in products():
            if p.get("active", True) is not False:
                for lang in ("de", "en"):
                    with self.subTest(id=p["id"], lang=lang):
                        self.assertTrue((ROOT / f"data/content/{p['id']}.{lang}.json").exists())

    def test_content_title_matches_product_brand(self):
        """Verhindert veraltete Texte eines ersetzten Produkts (z. B. camp-004)."""
        for p in products():
            if p.get("active", True) is False:
                continue
            brand = (p.get("brand") or "").split()[0].lower()
            for lang in ("de", "en"):
                data = json.loads((ROOT / f"data/content/{p['id']}.{lang}.json").read_text(encoding="utf-8"))
                title = (data.get("title") or data.get("seo_title") or "").lower()
                if brand and p["id"] != "camp-072":  # Sterillium wird von Bode hergestellt
                    with self.subTest(id=p["id"], lang=lang):
                        self.assertIn(brand, title)

    def test_product_page_noindex_and_jsonld_without_price(self):
        js = (ROOT / "js/products.js").read_text(encoding="utf-8")
        self.assertIn("noindex, follow", js)
        self.assertIn("application/ld+json", js)
        self.assertNotIn("offers", js)
        self.assertNotIn("aggregateRating", js)

    def test_ai_visual_note_in_both_languages(self):
        for lang in ("de", "en"):
            d = json.loads((ROOT / f"data/i18n/{lang}.json").read_text(encoding="utf-8"))
            self.assertIn("ai_visual_note", d["product"])


if __name__ == "__main__":
    unittest.main()
