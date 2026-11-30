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


def _locked_conflicts(product: dict, old: dict | None) -> list[str]:
    """Widersprüche zwischen einem bereits GESPERRTEN Registry-Eintrag und dem Produktdatensatz."""
    if not old or old.get("identity_locked") is not True:
        return []
    pid = product["id"]
    issues = []
    product_locked = (
        product.get("identity_locked") is True
        and product.get("verification_status") == "verified"
        and product.get("active", True) is not False
    )
    if not product_locked:
        issues.append(f"{pid}: Registry ist gesperrt, das Produkt aber nicht (stille Herabstufung nicht erlaubt)")
        return issues
    old_asin = str(old.get("verified_asin") or "").strip().upper()
    new_asin = str(product.get("verified_asin") or "").strip().upper()
    if old_asin and old_asin != new_asin:
        issues.append(f"{pid}: ASIN-Konflikt – Registry {old_asin}, Produkt {new_asin}")
    old_hash = str(old.get("identity_hash") or "").strip()
    new_hash = str(product.get("identity_hash") or "").strip()
    if old_hash and old_hash != new_hash:
        issues.append(f"{pid}: Hash-Konflikt – Registry und Produkt haben verschiedene Identity-Hashes")
    return issues


def plan(products: list[dict], registry: list[dict]):
    """Berechnet die neue Registry. Löscht nie einen Eintrag und überschreibt nie eine gesperrte Identität."""
    old_by_id = {}
    problems = []
    for record in registry:
        rid = record.get("id")
        if rid in old_by_id:
            problems.append(f"{rid}: doppelter Registry-Eintrag")
        old_by_id[rid] = record
    seen = set()
    new_registry = []
    for product in products:
        pid = product["id"]
        if pid in seen:
            problems.append(f"{pid}: doppelte Produkt-ID in products.json")
            continue
        seen.add(pid)
        old = old_by_id.get(pid)
        conflicts = _locked_conflicts(product, old)
        problems.extend(conflicts)
        is_locked = (
            product.get("identity_locked") is True
            and product.get("verification_status") == "verified"
            and product.get("active", True) is not False
        )
        if conflicts:
            new_registry.append(old)
            continue
        if is_locked:
            record = build_locked_record(product)
            result = verify_existing_lock(record)
            if not result.valid:
                problems.append(f"{pid}: Sperre ungültig – {'; '.join(result.issues)}")
                new_registry.append(old if old else build_unverified_record(product, None))
                continue
        else:
            record = build_unverified_record(product, old)
        new_registry.append(record)
    # Einträge ohne Produkt bleiben unverändert erhalten (es wird nie etwas gelöscht).
    for rid, record in old_by_id.items():
        if rid not in seen:
            new_registry.append(record)
    return new_registry, problems


def sync(root: Path, write: bool = False):
    """Gibt (ok, info) zurück. Schreibt nur die Registry-Datei und nur mit write=True – nie products.json."""
    products_path = root / "data/products.json"
    registry_path = root / "scripts/importers/asin_import_template.json"
    payload = json.loads(products_path.read_text(encoding="utf-8"))
    products = payload["products"] if isinstance(payload, dict) else payload
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    new_registry, problems = plan(products, registry)
    old_by_id = {r.get("id"): r for r in registry}
    changed = [r["id"] for r in new_registry if r != old_by_id.get(r["id"])]
    info = {
        "products": len(products),
        "registry_before": len(registry),
        "registry_after": len(new_registry),
        "locked": sum(1 for r in new_registry if r.get("identity_locked") is True),
        "changed": changed,
        "problems": problems,
        "written": False,
    }
    if problems:
        return False, info
    if write and changed:
        registry_path.write_text(json.dumps(new_registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        info["written"] = True
    return True, info


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="Registry-Datei schreiben (products.json bleibt unberührt).")
    args = parser.parse_args()

    ok, info = sync(ROOT, write=args.write)
    print("=" * 78)
    print("IDENTITY REGISTRY SYNC (products.json wird nicht verändert)")
    print("=" * 78)
    print(f"Produkte           : {info['products']}")
    print(f"Registry vorher    : {info['registry_before']} Einträge")
    print(f"Registry nachher   : {info['registry_after']} Einträge, davon gesperrt: {info['locked']}")
    print(f"Geänderte Einträge : {len(info['changed'])} {info['changed'][:10]}")
    for p in info["problems"]:
        print("  PROBLEM:", p)
    print("Modus              :", "WRITE" if args.write else "DRY RUN (nichts geschrieben)")
    if not ok:
        print("Ergebnis           : ABGEBROCHEN – Probleme müssen zuerst geklärt werden. Nichts wurde geschrieben.")
        return 1
    if info["written"]:
        print("Registry geschrieben:", REGISTRY_PATH.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
