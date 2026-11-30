#!/usr/bin/env python3
"""Synchronisiert die Identity-Registry mit data/products.json (nur lesend auf products.json).

Regeln:
- products.json wird NIE verändert (nur die Registry-Datei, und nur mit --write).
- Standard ist ein Probelauf (DRY RUN).
- Ein Produkt wird in der Registry nur dann als "locked" geführt, wenn es in products.json
  bereits verified + identity_locked ist UND der gespeicherte Hash zur Identität passt.
- Alle anderen Produkte (z. B. die fünf inaktiven) erhalten einen Eintrag mit
  status "needs_verification" ohne Sperre. Es wird nichts als bestätigt eingetragen,
  was nicht bereits bestätigt ist.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.amazon.identity_lock import verify_existing_lock  # noqa: E402

PRODUCTS_PATH = ROOT / "data/products.json"
REGISTRY_PATH = ROOT / "scripts/importers/asin_import_template.json"


def build_locked_record(product: dict) -> dict:
    asin = str(product["verified_asin"]).strip().upper()
    url = f"https://www.amazon.de/dp/{asin}"
    return {
        "id": product["id"],
        "title": product.get("title"),
        "current_amazon_asin": asin,
        "verified_asin": asin,
        "verified_amazon_url": url,
        "status": "verified",
        "notes": "Synchronisiert aus bereits bestätigtem und gesperrtem Produktdatensatz (sync_registry_all.py).",
        "amazon_product_title": product.get("amazon_product_title"),
        "amazon_brand": product.get("amazon_brand"),
        "amazon_model": product.get("amazon_model"),
        "verification_status": "verified",
        "verification_source": product.get("verification_source") or url,
        "amazon_size": product.get("amazon_size") or "",
        "amazon_color": product.get("amazon_color") or "",
        "amazon_key_specs": product.get("amazon_key_specs") or [],
        "identity_locked": True,
        "identity_hash": product.get("identity_hash") or "",
    }


def build_unverified_record(product: dict, old: dict | None) -> dict:
    if old and old.get("identity_locked") is not True:
        record = dict(old)
        record["id"] = product["id"]
        record.setdefault("status", "needs_verification")
        return record
    return {
        "id": product["id"],
        "title": product.get("title"),
        "current_amazon_asin": product.get("amazon_asin") or "",
        "verified_asin": "",
        "verified_amazon_url": "",
        "status": "needs_verification",
        "notes": "Nicht bestätigt: kein Amazon-Titel/Modell/Identitätssperre. Bleibt inaktiv bis zur 1:1-Prüfung.",
        "verification_status": "needs_verification",
    }


def plan(products: list[dict], registry: list[dict]):
    old_by_id = {r["id"]: r for r in registry}
    new_registry, problems = [], []
    for product in products:
        pid = product["id"]
        is_locked = (
            product.get("identity_locked") is True
            and product.get("verification_status") == "verified"
            and product.get("active", True) is not False
        )
        if is_locked:
            record = build_locked_record(product)
            result = verify_existing_lock(record)
            if not result.valid:
                problems.append(f"{pid}: Sperre ungültig – {'; '.join(result.issues)}")
                record = build_unverified_record(product, old_by_id.get(pid))
        else:
            record = build_unverified_record(product, old_by_id.get(pid))
        new_registry.append(record)
    return new_registry, problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="Registry-Datei schreiben (products.json bleibt unberührt).")
    args = parser.parse_args()

    payload = json.loads(PRODUCTS_PATH.read_text(encoding="utf-8"))
    products = payload["products"] if isinstance(payload, dict) else payload
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))

    new_registry, problems = plan(products, registry)
    locked = sum(1 for r in new_registry if r.get("identity_locked") is True)
    changed = [r["id"] for r in new_registry if r != next((o for o in registry if o["id"] == r["id"]), None)]

    print("=" * 78)
    print("IDENTITY REGISTRY SYNC (products.json wird nicht verändert)")
    print("=" * 78)
    print(f"Produkte           : {len(products)}")
    print(f"Registry vorher    : {len(registry)} Einträge")
    print(f"Registry nachher   : {len(new_registry)} Einträge, davon gesperrt: {locked}")
    print(f"Geänderte Einträge : {len(changed)}")
    for p in problems:
        print("  PROBLEM:", p)
    print("Modus              :", "WRITE" if args.write else "DRY RUN (nichts geschrieben)")

    if problems:
        print("Ergebnis           : ABGEBROCHEN – Probleme müssen zuerst geklärt werden.")
        return 1
    if args.write:
        REGISTRY_PATH.write_text(json.dumps(new_registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Registry geschrieben:", REGISTRY_PATH.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
