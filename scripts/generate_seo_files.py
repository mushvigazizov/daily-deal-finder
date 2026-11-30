#!/usr/bin/env python3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from datetime import datetime, timezone
from xml.sax.saxutils import escape
from core.products import load_products

ROOT = Path(__file__).resolve().parents[1]
SITE_URL = "https://daily-deal-finder.com"

STATIC_PAGES = [
    "",
    "about.html",
    "contact.html",
    "privacy.html",
    "terms.html",
    "impressum.html",
    "affiliate-disclosure.html",
    "editorial-policy.html",
    "how-we-select-products.html",
    "ai-content-disclosure.html",
    "pinterest-integration.html",
    "our-mission.html",
]

GUIDE_PAGES = sorted(p.name for p in ROOT.glob("ratgeber-*.html"))


def iso_now():
    return datetime.now(timezone.utc).date().isoformat()


def is_public(product):
    """Nur Produkte, die auf der Website tatsächlich sichtbar verlinkt werden."""
    return (
        product.get("active", True) is not False
        and product.get("identity_locked") is True
        and product.get("verification_status") == "verified"
        and product.get("amazon_link_type") == "product"
        and bool(product.get("verified_asin"))
    )


def product_url(product):
    product_id = product.get("id")
    if not product_id:
        return None
    return f"product.html?id={product_id}"


def lastmod_of(product):
    return str(product.get("updated_at") or product.get("created_at") or iso_now())[:10]


def make_url_entry(loc, priority="0.7", changefreq="weekly", lastmod=None, alternates=None):
    alt = ""
    for hreflang, href in (alternates or []):
        alt += f'\n    <xhtml:link rel="alternate" hreflang="{hreflang}" href="{escape(href)}"/>'
    return f"""  <url>
    <loc>{escape(SITE_URL + "/" + loc)}</loc>{alt}
    <lastmod>{lastmod or iso_now()}</lastmod>
    <changefreq>{changefreq}</changefreq>
    <priority>{priority}</priority>
  </url>"""


def generate_sitemap():
    products = [p for p in load_products() if is_public(p)]
    entries = []

    for page in STATIC_PAGES:
        priority = "1.0" if page == "" else "0.5"
        entries.append(make_url_entry(page, priority=priority))

    for page in GUIDE_PAGES:
        entries.append(make_url_entry(page, priority="0.8"))

    categories = sorted({p.get("category") for p in products if p.get("category")})
    for slug in categories:
        entries.append(
            make_url_entry(f"category.html?category={slug}", priority="0.7")
        )

    # Statische Produktseiten (DE + EN) mit hreflang-Verweisen; product.html?id= bleibt
    # erreichbar, ist aber per canonical auf die statische Seite verwiesen.
    for product in products:
        pid = product.get("id")
        if not pid:
            continue
        de = f"produkt/{pid}/"
        en = f"en/product/{pid}/"
        alternates = [
            ("de", f"{SITE_URL}/{de}"),
            ("en", f"{SITE_URL}/{en}"),
            ("x-default", f"{SITE_URL}/{de}"),
        ]
        for loc in (de, en):
            entries.append(
                make_url_entry(loc, priority="0.8", lastmod=lastmod_of(product), alternates=alternates)
            )

    sitemap = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">
""" + "\n".join(entries) + """
</urlset>
"""

    (ROOT / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    return len(entries)

def generate_robots():
    robots = f"""User-agent: *
Allow: /

Sitemap: {SITE_URL}/sitemap.xml
"""
    (ROOT / "robots.txt").write_text(robots, encoding="utf-8")

def main():
    count = generate_sitemap()
    generate_robots()

    print("=" * 70)
    print("SEO FILE GENERATOR")
    print("=" * 70)
    print(f"URLs generated: {count}")
    print("Files: sitemap.xml, robots.txt")
    print("Status: PASS")

if __name__ == "__main__":
    main()
