"""Browser-Test (Playwright) für alle statischen Produktseiten.

Startet einen lokalen Server, öffnet jede Seite in Handy- und Desktop-Breite und prüft:
keine JS-Fehler, keine 4xx/5xx-Antworten, kein seitliches Scrollen, genau eine H1,
sichtbarer Amazon-Link mit Partner-Tag, funktionierender Sprachwechsel.
Wird übersprungen, wenn Playwright/Chromium fehlt.
"""
import functools
import http.server
import json
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

try:
    from playwright.sync_api import sync_playwright
except Exception:  # pragma: no cover
    sync_playwright = None

TAG = json.loads((ROOT / "data/config.json").read_text(encoding="utf-8"))["affiliate"]["amazon_associate_tag"]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipIf(sync_playwright is None, "Playwright nicht installiert")
class StaticPagesBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import os  # DDF_SERVE_DIR=dist prüft die tatsächlich veröffentlichte Ausgabe
        handler = functools.partial(Quiet, directory=os.environ.get("DDF_SERVE_DIR") or str(ROOT))
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.base = "http://127.0.0.1:%d" % cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        try:
            cls.browser = cls.pw.chromium.launch()
        except Exception as exc:  # Chromium nicht installiert
            cls.pw.stop()
            cls.server.shutdown()
            raise unittest.SkipTest("Chromium nicht verfügbar: %s" % exc)
        cls.products = [
            p for p in json.loads((ROOT / "data/products.json").read_text(encoding="utf-8"))["products"]
            if p.get("active", True) is not False and p.get("identity_locked") is True
        ]

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()

    def check_page(self, path, viewport, asin):
        ctx = self.browser.new_context(viewport=viewport)
        page = ctx.new_page()
        problems = []
        page.on("pageerror", lambda e: problems.append("JS-Fehler: %s" % e))
        page.on("response", lambda r: problems.append("%s %s" % (r.status, r.url)) if r.status >= 400 else None)
        page.goto(self.base + path)
        page.wait_for_load_state("load")
        page.wait_for_timeout(250)
        self.assertEqual(page.locator("h1").count(), 1, path)
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), viewport["width"], path + " scrollt seitlich")
        link = page.locator('a[href*="amazon.de"]')
        self.assertEqual(link.count(), 1, path)
        self.assertEqual(link.first.get_attribute("href"), "https://www.amazon.de/dp/%s?tag=%s" % (asin, TAG))
        ctx.close()
        self.assertEqual(problems, [], path)

    def test_all_pages_mobile(self):
        for p in self.products:
            for base in ("/produkt/", "/en/product/"):
                with self.subTest(page=base + p["id"]):
                    self.check_page("%s%s/" % (base, p["id"]), {"width": 390, "height": 844}, p["verified_asin"])

    def test_sample_pages_desktop(self):
        for p in self.products[:6]:
            with self.subTest(id=p["id"]):
                self.check_page("/produkt/%s/" % p["id"], {"width": 1280, "height": 900}, p["verified_asin"])

    def test_language_switch_and_menu(self):
        ctx = self.browser.new_context(viewport={"width": 390, "height": 844})
        page = ctx.new_page()
        page.goto(self.base + "/produkt/camp-012/")
        page.locator('.language-switcher a[data-language="en"]').click()
        page.wait_for_url("**/en/product/camp-012/")
        self.assertEqual(page.evaluate("document.documentElement.lang"), "en")
        page.locator(".menu-toggle").click()
        self.assertEqual(page.locator(".menu-toggle").get_attribute("aria-expanded"), "true")
        ctx.close()

    def test_old_product_url_still_works_and_points_to_static_page(self):
        ctx = self.browser.new_context()
        page = ctx.new_page()
        page.goto(self.base + "/product.html?id=camp-012")
        page.wait_for_selector("h1")
        self.assertEqual(
            page.locator('link[rel="canonical"]').get_attribute("href"),
            "https://daily-deal-finder.com/produkt/camp-012/",
        )
        ctx.close()


if __name__ == "__main__":
    unittest.main()
