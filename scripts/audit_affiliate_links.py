#!/usr/bin/env python3
"""Affiliate-/ASIN-Audit (nur lesen, ändert nichts).

Prüft offline für alle Produkte in data/products.json:
- ASIN-Format (10 Zeichen A–Z/0–9) und Übereinstimmung von amazon_asin / verified_asin
- verified_amazon_url == https://www.amazon.de/dp/<ASIN>
- Identität gesperrt + verifiziert (Bedingung für einen sichtbaren Amazon-Link)
- doppelte ASINs
- Partner-Tag in data/config.json
- Bilddatei und Inhaltsdateien (de/en) vorhanden

Wichtig: Es wird NICHT bei Amazon abgefragt. Ob eine ASIN live existiert und zum
Produkt passt, bleibt Sache der bestehenden 1:1-Identitätsprüfung (scripts/amazon/).

Exit-Code 1 bei harten Fehlern (öffentlich sichtbares Produkt mit ungültigem Link).
Verwendung:  python3 scripts/audit_affiliate_links.py [--json]
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASIN_RE = re.compile(r"^[A-Z0-9]{10}$")


def audit(root=ROOT):
    data = json.loads((root / "data/products.json").read_text(encoding="utf-8"))
    config = json.loads((root / "data/config.json").read_text(encoding="utf-8"))
    tag = (config.get("affiliate") or {}).get("amazon_associate_tag", "")
    products = data["products"]

    errors, warnings = [], []
    by_asin = defaultdict(list)

    if not tag:
        errors.append(("config", "amazon_associate_tag fehlt"))

    for p in products:
        pid = p.get("id", "?")
        public = (
            p.get("active", True) is not False
            and p.get("identity_locked") is True
            and p.get("verification_status") == "verified"
            and p.get("amazon_link_type") == "product"
        )
        asin = str(p.get("verified_asin") or "").upper()
        legacy = str(p.get("amazon_asin") or "").upper()
        if asin:
            by_asin[asin].append(pid)

        problems = []
        if public:
            if not ASIN_RE.match(asin):
                problems.append("verified_asin ungültig")
            if p.get("verified_amazon_url") != f"https://www.amazon.de/dp/{asin}":
                problems.append("verified_amazon_url passt nicht zur ASIN")
            if legacy and legacy != asin:
                problems.append("amazon_asin != verified_asin")
        for msg in problems:
            errors.append((pid, msg))

        if not public:
            warnings.append((pid, "kein öffentlicher Amazon-Link (inaktiv oder nicht verifiziert)"))

        image = p.get("image")
        if public and (not image or not (root / image).exists()):
            warnings.append((pid, f"Bilddatei fehlt: {image}"))
        for lang in ("de", "en"):
            if public and not (root / f"data/content/{pid}.{lang}.json").exists():
                warnings.append((pid, f"Inhaltsdatei fehlt: {lang}"))

    for asin, ids in by_asin.items():
        if len(ids) > 1:
            errors.append(("ASIN doppelt", f"{asin}: {', '.join(ids)}"))

    return {
        "products": len(products),
        "public": sum(
            1
            for p in products
            if p.get("active", True) is not False
            and p.get("identity_locked") is True
            and p.get("verification_status") == "verified"
            and p.get("amazon_link_type") == "product"
        ),
        "tag": tag,
        "errors": errors,
        "warnings": warnings,
    }


def main():
    result = audit()
    if "--json" in sys.argv:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Produkte: {result['products']} | öffentlich verlinkt: {result['public']} | Tag: {result['tag']}")
        for who, msg in result["errors"]:
            print(f"FEHLER   {who}: {msg}")
        for who, msg in result["warnings"]:
            print(f"HINWEIS  {who}: {msg}")
        print("Ergebnis:", "FEHLER" if result["errors"] else "OK (keine harten Fehler)")
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
