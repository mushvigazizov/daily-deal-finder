#!/usr/bin/env python3
"""Erzeugt statische, SEO-freundliche Produktseiten (Deutsch + Englisch).

URLs:  /produkt/<id>/   (de)      /en/product/<id>/   (en)

- Liest NUR data/products.json, data/content/<id>.<lang>.json, data/i18n/*.json, data/config.json.
- Verändert keine Produktdaten, keine ASINs, keine Links, keine Pinterest-Dateien.
- Zeigt weder Preise noch Bewertungen. Der Amazon-Link erscheint nur bei vollständig
  bestätigten Produkten (gleiche Regeln wie js/products.js::getVerifiedAmazonUrl).
- Bestehende URLs (product.html?id=...) bleiben unverändert erreichbar.
- Standardmäßig wird geschrieben; mit --check wird nur geprüft, ob die Dateien aktuell sind.
Nur Standardbibliothek (Python 3.8+).
"""
import argparse
import json
import re
import shutil
import sys
from html import escape
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://daily-deal-finder.com"
LANGS = ("de", "en")
OUT_DIRS = {"de": "produkt", "en": "en/product"}
RELATED_LIMIT = 4


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def page_path(lang, pid):
    return "/%s/%s/" % (OUT_DIRS[lang], pid)


def page_url(lang, pid):
    return SITE + page_path(lang, pid)


def verified_amazon_url(product, tag):
    asin = str(product.get("verified_asin") or "").strip().upper()
    url = str(product.get("verified_amazon_url") or "").strip()
    ok = (
        product.get("identity_locked") is True
        and str(product.get("verification_status") or "").lower() == "verified"
        and str(product.get("amazon_link_type") or "").lower() == "product"
        and re.fullmatch(r"[A-Z0-9]{10}", asin)
        and url == "https://www.amazon.de/dp/" + asin
    )
    if not ok:
        return None
    return url + ("?tag=" + quote(tag, safe="") if tag else "")


def merged(product, lang):
    """Wie js/products.js::mergeProductContent, mit Rückfall auf Deutsch."""
    for candidate in (lang, "de"):
        f = ROOT / ("data/content/%s.%s.json" % (product["id"], candidate))
        if f.exists():
            content = json.loads(f.read_text(encoding="utf-8"))
            out = dict(product)
            out.update(content)
            out["id"] = product["id"]
            out["seo_description"] = (
                content.get("meta_description") or product.get("seo_description") or product.get("short_description") or ""
            )
            return out
    return dict(product)


def t(tr, path, default=""):
    cur = tr
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur if isinstance(cur, str) else default


def apply_static_i18n(html, tr):
    """Setzt Texte von data-i18n-Elementen schon beim Bauen (für Suchmaschinen ohne JS)."""
    def repl(m):
        value = t(tr, m.group(2))
        return m.group(1) + (escape(value) if value else m.group(3)) + m.group(4)
    return re.sub(r'(<[^>]*data-i18n="([^"]+)"[^>]*>)([^<]*)(</)', repl, html)


def shell_parts():
    html = (ROOT / "product.html").read_text(encoding="utf-8")
    header = re.search(r"<header class=\"topbar\">.*?</header>", html, re.S).group(0)
    footer = re.search(r"<footer class=\"footer\">.*?</footer>", html, re.S).group(0)
    return header, footer


def is_public(product, tag):
    return product.get("active", True) is not False and bool(verified_amazon_url(product, tag))


def build_page(product, lang, tr, header, footer, tag, public_products, categories):
    pid = product["id"]
    other = "en" if lang == "de" else "de"
    p = merged(product, lang)
    title = p.get("title") or product.get("title") or pid
    seo_title = p.get("seo_title") or title
    desc = p.get("seo_description") or p.get("short_description") or ""
    canonical = page_url(lang, pid)
    image_rel = product.get("image") or ""
    has_image = bool(image_rel) and (ROOT / image_rel).exists()
    og_image = SITE + "/" + image_rel if has_image else SITE + "/assets/logo.png"
    alt = p.get("alt_text") or title
    cat = product.get("category") or ""
    cat_label = t(tr, "categories.%s.title" % cat, cat)
    cat_url = "/category.html?category=%s%s" % (quote(cat), "&lang=en" if lang == "en" else "")
    amazon = verified_amazon_url(product, tag)
    home = "/" + ("?lang=en" if lang == "en" else "")
    button_text = p.get("button_text") or t(tr, "common.view_on_amazon", "View on Amazon")

    # Kopfzeile mit statischen Sprachlinks
    switcher = (
        '<div class="language-switcher" aria-label="Language selector">\n'
        '      <a href="%s" data-language="en" data-static="1" hreflang="en"%s>EN</a>\n'
        '      <a href="%s" data-language="de" data-static="1" hreflang="de"%s>DE</a>\n'
        "    </div>"
    ) % (
        page_path("en", pid), ' class="active" aria-current="page"' if lang == "en" else "",
        page_path("de", pid), ' class="active" aria-current="page"' if lang == "de" else "",
    )
    head_html = re.sub(r'<div class="language-switcher".*?</div>', switcher, header, flags=re.S)
    head_html = head_html.replace('<a class="brand" href="/">', '<a class="brand" href="%s">' % home)
    if lang == "en":
        head_html = head_html.replace('aria-label="Menü öffnen"', 'aria-label="Open menu"').replace(
            'aria-label="Hauptmenü"', 'aria-label="Main menu"')

    features = p.get("features") or []
    long_desc = p.get("long_description") or p.get("short_description") or ""

    if has_image:
        media = (
            '<img src="/%s" alt="%s" class="product-main-image" width="1024" height="1536" '
            'decoding="async" fetchpriority="high">\n'
            '          <span class="ai-visual-badge ai-visual-badge-large">%s</span>'
        ) % (escape(image_rel, True), escape(alt, True), escape(t(tr, "common.ai_visual", "KI-Visualisierung")))
        ai_note = '<p class="ai-visual-note">%s</p>' % escape(t(tr, "product.ai_visual_note"))
    else:
        media = '<div class="product-placeholder product-placeholder-large">%s</div>' % escape(title)
        ai_note = ""

    amazon_block = ""
    if amazon:
        amazon_block = (
            '<div class="product-trust-row">\n'
            '            <div class="product-trust-item">%s</div>\n'
            '            <div class="product-trust-item">%s</div>\n'
            '            <div class="product-trust-item">%s</div>\n'
            "          </div>\n"
            '          <a href="%s" target="_blank" rel="nofollow sponsored noopener" class="button cta">%s</a>\n'
            '          <p class="price-note">%s</p>\n'
            '          <p class="disclosure">%s</p>'
        ) % (
            escape(t(tr, "product.trust_amazon")), escape(t(tr, "product.trust_selection")),
            escape(t(tr, "product.trust_affiliate")), escape(amazon, True), escape(button_text),
            escape(t(tr, "product.price_note")), escape(t(tr, "product.affiliate_disclosure")),
        )

    related = [r for r in public_products if r["id"] != pid and r.get("category") == cat][:RELATED_LIMIT]
    related_html = ""
    if related:
        items = "".join(
            '<li><a href="%s">%s</a></li>' % (page_path(lang, r["id"]), escape(merged(r, lang).get("title") or r["id"]))
            for r in related
        )
        related_html = (
            '<section class="related-products"><h2>%s</h2><ul>%s</ul></section>'
            % (escape("Ähnliche Empfehlungen" if lang == "de" else "Related picks"), items)
        )

    crumbs = [(t(tr, "nav.home", "Home"), home), (cat_label, cat_url), (title, page_path(lang, pid))]
    crumb_html = " &rsaquo; ".join(
        '<a href="%s">%s</a>' % (escape(u, True), escape(n)) if i < 2 else "<span>%s</span>" % escape(n)
        for i, (n, u) in enumerate(crumbs)
    )

    product_ld = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": title,
        "description": desc,
        "sku": product.get("sku") or pid,
        "image": og_image,
        "url": canonical,
        "inLanguage": lang,
    }
    if product.get("brand"):
        product_ld["brand"] = {"@type": "Brand", "name": product["brand"]}
    if product.get("amazon_model"):
        product_ld["model"] = product["amazon_model"]
    crumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u}
            for i, (n, u) in enumerate(crumbs)
        ],
    }

    def ld(obj):
        return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")

    skip = t(tr, "common.skip_to_content", "Skip to content")
    doc = """<!doctype html>
<html lang="{lang}" data-lang-fixed="{lang}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{seo_title}</title>
  <meta name="description" content="{desc}" />
  <meta name="robots" content="index, follow" />
  <link rel="canonical" href="{canonical}" />
  <link rel="alternate" hreflang="de" href="{url_de}" />
  <link rel="alternate" hreflang="en" href="{url_en}" />
  <link rel="alternate" hreflang="x-default" href="{url_de}" />
  <meta property="og:type" content="product" />
  <meta property="og:site_name" content="Daily Deal Finder" />
  <meta property="og:title" content="{og_title}" />
  <meta property="og:description" content="{desc}" />
  <meta property="og:image" content="{og_image}" />
  <meta property="og:url" content="{canonical}" />
  <meta property="og:locale" content="{locale}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:image" content="{og_image}" />
  <link rel="icon" type="image/svg+xml" href="/assets/logo.svg" />
  <link rel="apple-touch-icon" href="/assets/logo.svg" />
  <link rel="stylesheet" href="/styles.css" />
  <link rel="stylesheet" href="/styles/base.css" />
  <link rel="stylesheet" href="/styles/header.css" />
  <link rel="stylesheet" href="/styles/footer.css" />
  <link rel="stylesheet" href="/styles/product.css" />
  <script type="application/ld+json">{product_ld}</script>
  <script type="application/ld+json">{crumb_ld}</script>
</head>
<body class="product-detail-page">
<a class="skip-link" href="#main" data-i18n="common.skip_to_content">{skip}</a>
  {header}

  <main id="main" class="product-page-container">
    <nav class="breadcrumbs" aria-label="Breadcrumb">{crumbs}</nav>
    <div class="product-hero">
      <section class="product-media-panel">
        <div class="product-main-image-wrap">
          {media}
        </div>
        {ai_note}
      </section>

      <section class="product-info-panel">
        <span class="product-kicker">{kicker}</span>
        <h1>{title}</h1>
        {brand}
        <div class="product-description">
          <p>{long_desc}</p>
        </div>
        {features}
        {amazon_block}
      </section>
    </div>
    {related}
  </main>

  {footer}

  <script src="/js/i18n.js" defer></script>
  <script src="/js/nav.js" defer></script>
</body>
</html>
""".format(
        lang=lang, seo_title=escape(seo_title), desc=escape(desc, True), canonical=canonical,
        url_de=page_url("de", pid), url_en=page_url("en", pid),
        og_title=escape(p.get("pinterest_title") or title, True), og_image=og_image,
        locale="de_DE" if lang == "de" else "en_US",
        product_ld=ld(product_ld), crumb_ld=ld(crumb_ld), skip=escape(skip),
        header=head_html, media=media, ai_note=ai_note, crumbs=crumb_html,
        kicker=escape(cat_label or t(tr, "common.recommended_product")), title=escape(title),
        brand=('<p class="product-brand">%s: %s</p>' % (escape(t(tr, "common.brand", "Brand")), escape(product["brand"]))
               if product.get("brand") else ""),
        long_desc=escape(long_desc),
        features=('<ul class="features">%s</ul>' % "".join("<li>%s</li>" % escape(f) for f in features)) if features else "",
        amazon_block=amazon_block, related=related_html, footer=footer,
    )
    return apply_static_i18n(doc, tr)


def build_all():
    config = load("data/config.json")
    tag = str((config.get("affiliate") or {}).get("amazon_associate_tag") or "").strip()
    products = load("data/products.json")["products"]
    translations = {lang: load("data/i18n/%s.json" % lang) for lang in LANGS}
    header, footer = shell_parts()
    public = [p for p in products if is_public(p, tag)]
    result = {}
    for p in public:
        for lang in LANGS:
            result[OUT_DIRS[lang] + "/" + p["id"] + "/index.html"] = build_page(
                p, lang, translations[lang], header, footer, tag, public, None)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="Nur prüfen, nichts schreiben.")
    args = parser.parse_args()
    pages = build_all()

    if args.check:
        stale = [rel for rel, html in pages.items()
                 if not (ROOT / rel).exists() or (ROOT / rel).read_text(encoding="utf-8") != html]
        print("Statische Produktseiten: %d, veraltet/fehlend: %d" % (len(pages), len(stale)))
        for rel in stale[:20]:
            print("  -", rel)
        return 1 if stale else 0

    for rel, html in pages.items():
        target = ROOT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
    # Seiten von Produkten, die nicht mehr öffentlich sind, entfernen (nur generierte Ordner)
    for lang in LANGS:
        base = ROOT / OUT_DIRS[lang]
        if base.exists():
            for d in base.iterdir():
                if d.is_dir() and (d.name + "/index.html") and (OUT_DIRS[lang] + "/" + d.name + "/index.html") not in pages:
                    shutil.rmtree(d)
    print("Statische Produktseiten geschrieben: %d (%d Produkte x 2 Sprachen)" % (len(pages), len(pages) // 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
