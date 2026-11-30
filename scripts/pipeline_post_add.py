#!/usr/bin/env python3
"""DDF-Pipeline nach einem neuen Produkt: prüfen -> statische Seiten + Sitemap erzeugen -> prüfen -> testen.

Reihenfolge (jeder Schritt stoppt den ganzen Prozess bei einem Fehler, Exit-Code 1):
  0  REGISTRY  scripts/amazon/sync_registry_all.py     (schreibt NUR die Registry; bricht bei ASIN-/Hash-Konflikt ab;
                                                        sperrt nie ein unbestätigtes Produkt)
  1  GATE      scripts/pipeline_gate.py                (Identität, Dubletten, ASIN-Schutz, Pinterest, Preise)
  1b BILDER    scripts/make_thumbnails.py              (Vorschaubilder; feste Pillow-Version, sonst Abbruch)
  2  SEITEN    scripts/build_product_pages.py          (statische DE/EN-Produktseiten)
  3  SITEMAP   scripts/generate_seo_files.py           (sitemap.xml mit hreflang, robots.txt)
  4  PRÜFUNG   SEO-Daten DE+EN je Seite, Sitemap vollständig, JSON-LD gültig, inaktive Produkte nirgends sichtbar
  4b DIST      scripts/build_public.py                 (nur Modus netlify: dist/ = einzige öffentliche Ausgabe)
  5  TESTS     (nur Modus full/ci) Identitäts- und Qualitätstests (unittest) – unverändert streng

Modi:
  netlify  Schritte 1-4. Wird im Netlify-Build ausgeführt: schlägt ein Schritt fehl, schlägt der Build fehl
           und Netlify veröffentlicht NICHT (die vorherige Version bleibt live).
  ci       Schritte 1-5 ohne Browser-Test.  full  Schritte 1-5 mit Browser-Test.
  --check-only  schreibt nichts (prüft nur, ob Seiten/Sitemap aktuell sind).

Das Skript pusht nie, committet nie, deployt nie und berührt weder Pinterest noch den VPS.
Nur Standardbibliothek (Python 3.8+).
"""
import argparse
import json
import re
import subprocess
import sys
import time
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import pipeline_gate  # noqa: E402

SITE = "https://daily-deal-finder.com"
FAST_TESTS = ["tests.amazon", "tests.test_site_quality", "tests.test_static_product_pages"]
BROWSER_TESTS = ["tests.test_e2e_static_pages"]


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canon, self.alt, self.meta, self.title, self.ld = [], {}, {}, "", []
        self.h1 = 0
        self._t = self._l = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self._t = tag == "title"
        self._l = tag == "script" and a.get("type") == "application/ld+json"
        if tag == "h1":
            self.h1 += 1
        if tag == "link" and a.get("rel") == "canonical":
            self.canon.append(a.get("href"))
        if tag == "link" and a.get("rel") == "alternate":
            self.alt[a.get("hreflang")] = a.get("href")
        if tag == "meta":
            self.meta[a.get("name") or a.get("property")] = a.get("content")

    def handle_endtag(self, tag):
        if tag in ("title", "script"):
            self._t = self._l = False

    def handle_data(self, data):
        if self._t:
            self.title += data
        if self._l:
            self.ld.append(data)


def step(title):
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def run(cmd):
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


def pinned_pillow(root):
    """Liest die feste Pillow-Version aus requirements-build.txt."""
    for line in (root / "requirements-build.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*pillow\s*==\s*([0-9][^\s#]*)", line, re.I)
        if m:
            return m.group(1)
    return None


def check_pillow(root, strict):
    """Pillow muss importierbar sein. Im Build (strict) muss es genau die feste Version sein."""
    wanted = pinned_pillow(root)
    try:
        import PIL
    except ImportError:
        return ["Pillow ist nicht installiert (pip install -r requirements-build.txt)"]
    if not wanted:
        return ["requirements-build.txt enthält keine feste Pillow-Version (Pillow==x.y.z)"]
    if PIL.__version__ != wanted:
        message = "Pillow %s installiert, fest vorgegeben ist %s" % (PIL.__version__, wanted)
        if strict:
            return [message]
        print("  WARNUNG", message)
    return []


def all_products(root):
    payload = json.loads((root / "data/products.json").read_text(encoding="utf-8"))
    return payload.get("products", payload)


def public_products(root):
    payload = json.loads((root / "data/products.json").read_text(encoding="utf-8"))
    out = []
    for p in payload.get("products", payload):
        if (p.get("active", True) is not False and p.get("identity_locked") is True
                and p.get("verification_status") == "verified" and p.get("amazon_link_type") == "product"):
            out.append(p)
    return out


def verify_outputs(root):
    """SEO-Daten (DE+EN) jeder Produktseite und Sitemap prüfen. Gibt Fehlerliste zurück."""
    errors = []
    sitemap_path = root / "sitemap.xml"
    sitemap = sitemap_path.read_text(encoding="utf-8") if sitemap_path.exists() else ""
    if not sitemap:
        errors.append("sitemap.xml fehlt")
    for p in all_products(root):
        if p.get("active", True) is False:
            for base in ("produkt", "en/product"):
                if (root / base / p["id"]).exists():
                    errors.append("%s: inaktives Produkt hat eine statische Seite (%s)" % (p["id"], base))
            for base in ("produkt", "en/product"):
                if "/%s/%s/</loc>" % (base, p["id"]) in sitemap:
                    errors.append("%s: inaktives Produkt steht in der Sitemap" % p["id"])
    for p in public_products(root):
        pid = p["id"]
        image = str(p.get("image") or "")
        # Fehlt das Originalbild selbst, meldet das schon das Gate (Fehler oder dokumentierte Altlast).
        if image and (root / image).exists() and not (root / "assets/products/thumbs" / Path(image).name).exists():
            errors.append("%s: Vorschaubild fehlt" % pid)
        for lang, base in (("de", "produkt"), ("en", "en/product")):
            rel = "%s/%s/index.html" % (base, pid)
            f = root / rel
            if not f.exists():
                errors.append("%s: Seite fehlt (%s)" % (pid, rel))
                continue
            text = f.read_text(encoding="utf-8")
            h = Head()
            h.feed(text)
            url = "%s/%s/%s/" % (SITE, base, pid)
            checks = [
                (h.canon == [url], "canonical falsch"),
                (h.alt.get("de") == "%s/produkt/%s/" % (SITE, pid), "hreflang de falsch"),
                (h.alt.get("en") == "%s/en/product/%s/" % (SITE, pid), "hreflang en falsch"),
                (h.alt.get("x-default") == h.alt.get("de"), "hreflang x-default falsch"),
                (bool(h.title.strip()), "title leer"),
                (bool((h.meta.get("description") or "").strip()), "meta description leer"),
                (h.h1 == 1, "H1-Anzahl != 1"),
                ('<html lang="%s"' % lang in text, "html lang falsch"),
                (len(h.ld) == 2, "JSON-LD (Product+Breadcrumb) unvollständig"),
            ]
            for ok, message in checks:
                if not ok:
                    errors.append("%s (%s): %s" % (pid, lang, message))
            try:
                kinds = sorted(json.loads(x)["@type"] for x in h.ld)
                if kinds != ["BreadcrumbList", "Product"]:
                    errors.append("%s (%s): JSON-LD-Typen %s" % (pid, lang, kinds))
                for x in h.ld:
                    d = json.loads(x)
                    if d["@type"] == "Product" and any(k in d for k in ("offers", "aggregateRating", "review")):
                        errors.append("%s (%s): JSON-LD enthält Preis/Bewertung" % (pid, lang))
            except ValueError:
                errors.append("%s (%s): JSON-LD ungültig" % (pid, lang))
            if "/%s/%s/</loc>" % (base, pid) not in sitemap:
                errors.append("%s (%s): nicht in der Sitemap" % (pid, lang))
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=("netlify", "ci", "full"), default="full")
    parser.add_argument("--baseline-ref", help="Git-Stand zum Vergleich der bestehenden ASINs (z. B. origin/main)")
    parser.add_argument("--no-baseline", action="store_true")
    parser.add_argument("--check-only", action="store_true", help="nichts schreiben, nur prüfen")
    args = parser.parse_args()
    started = time.time()
    py = sys.executable

    step("SCHRITT 0 – REGISTRY-SYNC (nur die Registry, nie products.json; Abbruch bei Konflikt)")
    from scripts.amazon import sync_registry_all  # noqa: E402
    ok, info = sync_registry_all.sync(ROOT, write=not args.check_only)
    print("Produkte %d | Registry %d -> %d | gesperrt %d | geändert %s" % (
        info["products"], info["registry_before"], info["registry_after"], info["locked"], info["changed"][:10]))
    for problem in info["problems"]:
        print("  FEHLER", problem)
    if not ok:
        print("\nPIPELINE GESTOPPT in Schritt 0 (Identitätskonflikt). Es wurde nichts erzeugt und nichts veröffentlicht.")
        return 1
    if args.check_only and info["changed"]:
        print("\nPIPELINE GESTOPPT: Registry ist nicht aktuell (%d Einträge)." % len(info["changed"]))
        return 1

    step("SCHRITT 1 – GATE: Identität, Dubletten, ASIN-Schutz, Pinterest, Preise")
    report, ref = pipeline_gate.run_gate(ROOT, args.baseline_ref, args.no_baseline)
    pipeline_gate.print_report(report, ref)
    if report.errors:
        print("\nPIPELINE GESTOPPT in Schritt 1. Es wurde nichts erzeugt und nichts veröffentlicht.")
        return 1

    if not args.check_only:
        step("SCHRITT 1b – VORSCHAUBILDER (feste Pillow-Version)")
        problems = check_pillow(ROOT, strict=args.mode == "netlify")
        for problem in problems:
            print("  FEHLER", problem)
        if problems:
            print("\nPIPELINE GESTOPPT in Schritt 1b. Es wurde nichts veröffentlicht.")
            return 1
        if run([py, "scripts/make_thumbnails.py"]) != 0:
            print("\nPIPELINE GESTOPPT in Schritt 1b: Vorschaubilder konnten nicht erzeugt werden.")
            return 1

    if args.check_only:
        step("SCHRITT 2 – SEITEN (nur Prüfung)")
        if run([py, "scripts/build_product_pages.py", "--check"]) != 0:
            print("\nPIPELINE GESTOPPT: statische Seiten sind nicht aktuell.")
            return 1
    else:
        step("SCHRITT 2 – STATISCHE PRODUKTSEITEN (DE + EN) erzeugen")
        if run([py, "scripts/build_product_pages.py"]) != 0:
            print("\nPIPELINE GESTOPPT in Schritt 2.")
            return 1
        step("SCHRITT 3 – SITEMAP + robots.txt erzeugen")
        if run([py, "scripts/generate_seo_files.py"]) != 0:
            print("\nPIPELINE GESTOPPT in Schritt 3.")
            return 1

    step("SCHRITT 4 – PRÜFUNG der SEO-Daten (DE+EN), Sitemap, JSON-LD")
    errors = verify_outputs(ROOT)
    for e in errors[:30]:
        print("  FEHLER", e)
    if errors:
        print("\nPIPELINE GESTOPPT in Schritt 4 (%d Fehler)." % len(errors))
        return 1
    print("Alle statischen Seiten und die Sitemap sind vollständig und gültig.")

    if args.mode == "netlify" and not args.check_only:
        step("SCHRITT 4b – ÖFFENTLICHES VERZEICHNIS dist/ (nur Allowlist, nichts Internes)")
        if run([py, "scripts/build_public.py"]) != 0:
            print("\nPIPELINE GESTOPPT in Schritt 4b: dist/ ist unvollständig oder enthält Internes.")
            return 1

    if args.mode in ("ci", "full"):
        step("SCHRITT 5 – TESTS (Identität + Qualität)")
        modules = list(FAST_TESTS) + (BROWSER_TESTS if args.mode == "full" else [])
        if run([py, "-m", "unittest", "-v"] + modules) != 0:
            print("\nPIPELINE GESTOPPT in Schritt 5: Tests fehlgeschlagen.")
            return 1

    print()
    print("=" * 78)
    print("PIPELINE BESTANDEN (%.1f s) – bereit für das Deployment (es wurde NICHTS veröffentlicht)" % (time.time() - started))
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
