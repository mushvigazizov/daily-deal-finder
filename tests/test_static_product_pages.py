"""Prüft die statisch erzeugten Produktseiten (/produkt/<id>/ und /en/product/<id>/)."""
import json
import re
import subprocess
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://daily-deal-finder.com"
TAG = json.loads((ROOT / "data/config.json").read_text(encoding="utf-8"))["affiliate"]["amazon_associate_tag"]


def public_products():
    out = []
    for p in json.loads((ROOT / "data/products.json").read_text(encoding="utf-8"))["products"]:
        if (p.get("active", True) is not False and p.get("identity_locked") is True
                and p.get("verification_status") == "verified" and p.get("amazon_link_type") == "product"):
            out.append(p)
    return out


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.h1 = 0
        self.links = []
        self.canon = []
        self.alt = {}
        self.meta = {}
        self.title = ""
        self._in_title = False
        self.jsonld = []
        self._in_ld = False
        self.amazon = []
        self.imgs = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h1":
            self.h1 += 1
        if tag == "title":
            self._in_title = True
        if tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld = True
        if tag == "link" and a.get("rel") == "canonical":
            self.canon.append(a.get("href"))
        if tag == "link" and a.get("rel") == "alternate":
            self.alt[a.get("hreflang")] = a.get("href")
        if tag == "meta":
            self.meta[a.get("name") or a.get("property")] = a.get("content")
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
            if "amazon." in a["href"]:
                self.amazon.append(a)
        if tag == "img":
            self.imgs.append(a)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "script":
            self._in_ld = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_ld:
            self.jsonld.append(data)


def parse(path):
    c = Collector()
    c.feed(path.read_text(encoding="utf-8"))
    return c


class StaticProductPageTests(unittest.TestCase):
    def test_every_public_product_has_both_pages(self):
        for p in public_products():
            for rel in (f"produkt/{p['id']}/index.html", f"en/product/{p['id']}/index.html"):
                with self.subTest(page=rel):
                    self.assertTrue((ROOT / rel).exists())

    def test_pages_are_up_to_date_with_generator(self):
        result = subprocess.run([sys.executable, str(ROOT / "scripts/build_product_pages.py"), "--check"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_seo_tags_and_structure(self):
        for p in public_products():
            for lang, base in (("de", "produkt"), ("en", "en/product")):
                rel = f"{base}/{p['id']}/index.html"
                c = parse(ROOT / rel)
                url = f"{SITE}/{base}/{p['id']}/"
                with self.subTest(page=rel):
                    self.assertEqual(c.canon, [url])
                    self.assertEqual(c.alt.get("de"), f"{SITE}/produkt/{p['id']}/")
                    self.assertEqual(c.alt.get("en"), f"{SITE}/en/product/{p['id']}/")
                    self.assertEqual(c.alt.get("x-default"), c.alt.get("de"))
                    self.assertEqual(c.h1, 1)
                    self.assertTrue(c.title.strip())
                    self.assertTrue((c.meta.get("description") or "").strip())
                    self.assertEqual(c.meta.get("robots"), "index, follow")
                    self.assertEqual(c.meta.get("og:url"), url)
                    self.assertIn(f'<html lang="{lang}"', (ROOT / rel).read_text(encoding="utf-8"))

    def test_structured_data_valid_without_price_or_rating(self):
        for p in public_products():
            c = parse(ROOT / f"produkt/{p['id']}/index.html")
            data = [json.loads("".join(c.jsonld[i:i + 1])) for i in range(len(c.jsonld))]
            types = {d["@type"] for d in data}
            with self.subTest(id=p["id"]):
                self.assertEqual(types, {"Product", "BreadcrumbList"})
                product = next(d for d in data if d["@type"] == "Product")
                for forbidden in ("offers", "aggregateRating", "review", "price"):
                    self.assertNotIn(forbidden, product)

    def test_amazon_link_matches_verified_asin_and_tag(self):
        for p in public_products():
            for base in ("produkt", "en/product"):
                c = parse(ROOT / f"{base}/{p['id']}/index.html")
                with self.subTest(id=p["id"], base=base):
                    self.assertEqual(len(c.amazon), 1)
                    self.assertEqual(c.amazon[0]["href"], f"https://www.amazon.de/dp/{p['verified_asin']}?tag={TAG}")
                    self.assertIn("sponsored", c.amazon[0]["rel"])
                    self.assertIn("nofollow", c.amazon[0]["rel"])

    def test_no_prices_or_ratings_in_page_text(self):
        for rel in ("produkt/camp-002/index.html", "en/product/camp-002/index.html"):
            text = re.sub(r"<script.*?</script>", "", (ROOT / rel).read_text(encoding="utf-8"), flags=re.S)
            with self.subTest(page=rel):
                self.assertIsNone(re.search(r"\d+[.,]\d{2}\s?€|€\s?\d+|\bSterne\b|\bstars\b", text))

    def test_internal_links_resolve(self):
        for rel in ("produkt/camp-004/index.html", "en/product/camp-004/index.html", "produkt/camp-022/index.html"):
            c = parse(ROOT / rel)
            for href in c.links:
                if not href.startswith("/"):
                    continue
                path = href.split("?")[0].split("#")[0]
                target = ROOT / path.lstrip("/")
                with self.subTest(page=rel, href=href):
                    self.assertTrue(path == "/" or target.exists() or (target / "index.html").exists(), href)

    def test_images_exist_or_placeholder(self):
        for p in public_products():
            html = (ROOT / f"produkt/{p['id']}/index.html").read_text(encoding="utf-8")
            with self.subTest(id=p["id"]):
                if (ROOT / p["image"]).exists():
                    self.assertIn(f'src="/{p["image"]}"', html)
                    self.assertIn("ai-visual-badge", html)
                else:
                    self.assertIn("product-placeholder", html)
                    self.assertNotIn("<img src=\"/assets/products", html)

    def test_inactive_products_have_no_static_page(self):
        for pid in ("camp-010", "camp-011", "camp-013", "camp-017", "camp-018"):
            with self.subTest(id=pid):
                self.assertFalse((ROOT / "produkt" / pid).exists())
                self.assertFalse((ROOT / "en/product" / pid).exists())

    def test_old_dynamic_url_still_present(self):
        self.assertTrue((ROOT / "product.html").exists())
        feed = json.loads((ROOT / "data/pinterest_content.json").read_text(encoding="utf-8"))["pins"]
        for pin in feed:
            self.assertTrue(pin["target_url"].startswith("/product.html?id="))


if __name__ == "__main__":
    unittest.main()
