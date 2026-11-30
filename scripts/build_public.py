#!/usr/bin/env python3
"""Erzeugt dist/ = EXAKT das, was Netlify öffentlich ausliefert (Allowlist). Nur Standardbibliothek, Python 3.8+.

Intern bleiben (nie in dist/): core/, scripts/, tests/, docs/, reports/, backups/, README, Regel-Dateien,
.env.example, requirements, netlify.toml sowie die Arbeitsdaten data/state, data/amazon_candidates,
data/amazon_reference_images, data/verified_identities und data/pipeline_*.json.
Öffentlich bleibt alles, was Website, n8n-Bot und Pinterest brauchen (inkl. data/products.json und
data/pinterest_*.json). Es wird nichts verändert oder gelöscht außerhalb von dist/.
"""
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PUBLIC_FILES = ["styles.css", "robots.txt", "sitemap.xml", "_headers"]   # plus alle *.html im Hauptverzeichnis
PUBLIC_DIRS = ["styles", "js", "assets", "produkt", "en", "data"]
DATA_INTERNAL_DIRS = {"state", "amazon_candidates", "amazon_reference_images", "verified_identities"}
DATA_INTERNAL_PREFIX = "pipeline_"


def link_or_copy(src, dst):
    try:
        os.link(src, dst)  # folgt Symlinks; spart Zeit und Platz
    except OSError:
        shutil.copy2(src, dst)


def build(root=ROOT, out_name="dist"):
    root = Path(root)
    out = root / out_name
    if out.exists():
        shutil.rmtree(str(out))
    out.mkdir()
    for page in sorted(root.glob("*.html")):
        link_or_copy(str(page), str(out / page.name))
    for name in PUBLIC_FILES:
        if (root / name).exists():
            link_or_copy(str(root / name), str(out / name))
    for name in PUBLIC_DIRS:
        src = root / name
        if src.is_dir():
            ignore = (lambda d, n: [x for x in n if x in DATA_INTERNAL_DIRS or x.startswith(DATA_INTERNAL_PREFIX)]
                      if Path(d).resolve() == (src).resolve() and name == "data" else [])
            shutil.copytree(str(src), str(out / name), copy_function=link_or_copy, ignore=ignore)
    return out


def verify(out):
    """Pflichtdateien vorhanden, Internes abwesend."""
    problems = []
    for need in ("index.html", "404.html", "product.html", "category.html", "data/products.json", "data/config.json",
                 "data/pinterest_content.json", "sitemap.xml", "robots.txt", "_headers", "js/products.js"):
        if not (out / need).exists():
            problems.append("fehlt in dist: " + need)
    for bad in ("core", "scripts", "tests", "docs", "reports", "backups", "README.md", ".env.example",
                "requirements-build.txt", "netlify.toml", "data/state", "data/amazon_candidates",
                "data/amazon_reference_images", "data/verified_identities", "data/pipeline_approvals.json", "data/pipeline_known_issues.json"):
        if (out / bad).exists():
            problems.append("intern, darf nicht in dist: " + bad)
    for f in out.rglob("*"):
        if f.suffix in (".py", ".md", ".pdf") or f.name.startswith(".env"):
            problems.append("unerwarteter Dateityp in dist: " + str(f.relative_to(out)))
            break
    return problems


def main():
    out = build()
    problems = verify(out)
    files = sum(1 for p in out.rglob("*") if p.is_file())
    print("dist/ erzeugt: %d Dateien" % files)
    for p in problems:
        print("  FEHLER", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
