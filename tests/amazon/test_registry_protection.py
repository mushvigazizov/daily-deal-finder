"""Schutz der Identity-Registry und des Identity-Workflows (arbeitet nur in Temp-Dateien)."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.amazon import apply_locked_product_identities as apply  # noqa: E402
from scripts.amazon import sync_registry_all as sync  # noqa: E402

PRODUCTS = json.loads((ROOT / "data/products.json").read_text(encoding="utf-8"))
REGISTRY = json.loads((ROOT / "scripts/importers/asin_import_template.json").read_text(encoding="utf-8"))


class RegistryCompleteTests(unittest.TestCase):
    def test_registry_has_one_record_per_product(self):
        ids = [p["id"] for p in PRODUCTS["products"]]
        self.assertEqual(sorted(r["id"] for r in REGISTRY), sorted(ids))

    def test_locked_registry_matches_products_exactly(self):
        by_id = {r["id"]: r for r in REGISTRY}
        for p in PRODUCTS["products"]:
            record = by_id[p["id"]]
            with self.subTest(id=p["id"]):
                if p.get("identity_locked") is True and p.get("active", True) is not False:
                    self.assertIs(record.get("identity_locked"), True)
                    self.assertEqual(record["verified_asin"], p["verified_asin"])
                    self.assertEqual(record["verified_amazon_url"], p["verified_amazon_url"])
                    self.assertEqual(record["identity_hash"], p["identity_hash"])
                else:
                    self.assertIsNot(record.get("identity_locked"), True)

    def test_unconfirmed_products_are_not_marked_verified(self):
        by_id = {r["id"]: r for r in REGISTRY}
        for pid in ("camp-010", "camp-011", "camp-013", "camp-017", "camp-018"):
            with self.subTest(id=pid):
                self.assertNotEqual(by_id[pid].get("verification_status"), "verified")
                self.assertFalse(by_id[pid].get("verified_asin"))

    def test_sync_plan_is_idempotent(self):
        new_registry, problems = sync.plan(PRODUCTS["products"], REGISTRY)
        self.assertEqual(problems, [])
        self.assertEqual(new_registry, REGISTRY)


class OverwriteProtectionTests(unittest.TestCase):
    def test_no_changes_with_current_registry(self):
        _, changed, unchanged = apply.prepare_application(PRODUCTS, REGISTRY, applied_at="T")
        self.assertEqual(changed, [])
        self.assertEqual(len(unchanged), 79)

    def test_registry_with_other_asin_is_rejected(self):
        bad = copy.deepcopy(REGISTRY)
        record = next(r for r in bad if r["id"] == "camp-001")
        record["verified_asin"] = "B0BS954M37"
        record["verified_amazon_url"] = "https://www.amazon.de/dp/B0BS954M37"
        record["verification_source"] = record["verified_amazon_url"]
        record["identity_hash"] = apply.verify_existing_lock.__globals__["compute_identity_hash"](record)
        with self.assertRaises(apply.ApplyLockedIdentityError) as ctx:
            apply.prepare_application(PRODUCTS, bad, applied_at="T")
        self.assertIn("GESCHÜTZT", str(ctx.exception))

    def test_explicit_allowance_is_possible_only_per_id(self):
        bad = copy.deepcopy(REGISTRY)
        record = next(r for r in bad if r["id"] == "camp-001")
        record["verified_asin"] = "B0BS954M37"
        record["verified_amazon_url"] = "https://www.amazon.de/dp/B0BS954M37"
        record["verification_source"] = record["verified_amazon_url"]
        record["identity_hash"] = apply.verify_existing_lock.__globals__["compute_identity_hash"](record)
        _, changed, _ = apply.prepare_application(
            PRODUCTS, bad, applied_at="T", allow_asin_change=frozenset({"camp-001"})
        )
        self.assertEqual(changed, ["camp-001"])

    def test_write_without_confirmation_is_refused_and_file_untouched(self):
        """Eine echte Änderung (nicht ASIN) darf ohne --confirm-write nie geschrieben werden."""
        changed_registry = copy.deepcopy(REGISTRY)
        next(r for r in changed_registry if r["id"] == "camp-002")["amazon_color"] = "Testfarbe"
        # Hash neu berechnen, damit die Sperre gültig bleibt
        record = next(r for r in changed_registry if r["id"] == "camp-002")
        record["identity_hash"] = apply.verify_existing_lock.__globals__["compute_identity_hash"](record)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            products_file = tmp / "products.json"
            registry_file = tmp / "registry.json"
            products_file.write_text(json.dumps(PRODUCTS), encoding="utf-8")
            registry_file.write_text(json.dumps(changed_registry), encoding="utf-8")
            before = products_file.read_text(encoding="utf-8")
            with mock.patch.object(apply, "PRODUCTS_PATH", products_file), \
                 mock.patch.object(apply, "REGISTRY_PATH", registry_file), \
                 mock.patch.object(apply, "BACKUP_DIR", tmp / "bk"), \
                 mock.patch.object(sys, "argv", ["x", "--write"]):
                code = apply.main()
            self.assertEqual(code, 2)
            self.assertEqual(products_file.read_text(encoding="utf-8"), before)
            self.assertFalse((tmp / "bk").exists())


if __name__ == "__main__":
    unittest.main()
