"""Simulation der kompletten Pipeline mit einem ERFUNDENEN Produkt (camp-999) – ohne etwas zu veröffentlichen.

Alles läuft in einer temporären Kopie des Projekts (Sandbox). Große Bilddateien sind dort nur Symlinks auf das
Original; geschrieben wird ausschließlich in die Sandbox. Am Ende wird geprüft, dass das echte Projekt unverändert ist.

Erfolgsfall : ein vollständig verifiziertes Produkt läuft durch (Registry-Sync, Gate, Vorschaubild, DE/EN-Seiten,
              Sitemap, SEO-Prüfung) und wird NICHT veröffentlicht/gepusht.
Fehlerfälle : doppelte ASIN, geänderte ASIN eines bestehenden Produkts, kaputter Hash, fehlende DE/EN-Inhalte,
              unbestätigtes aktives Produkt, Pin für inaktives Produkt, entferntes Produkt, Aktivierung ohne Freigabe,
              Freigabe durch die Pipeline selbst, fehlende Nachweisfelder, fehlende/falsche Pillow-Version u. a.
Keiner der Fehlerfälle darf durchlaufen. Es werden keine Prüfungen abgeschwächt oder übersprungen.
"""
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.amazon.identity_lock import compute_identity_hash  # noqa: E402

FAKE_ID = "camp-999"
FAKE_ASIN = "B0SIMTEST9"
TEMPLATE_ID = "camp-002"
GIT_ENV = {
    "GIT_AUTHOR_NAME": "sim", "GIT_AUTHOR_EMAIL": "sim@example.invalid",
    "GIT_COMMITTER_NAME": "sim", "GIT_COMMITTER_EMAIL": "sim@example.invalid",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, payload):
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_template(dest):
    """Kopiert das Projekt in die Sandbox. assets/ ist ein echter Ordner mit Symlinks (nur thumbs/ wird kopiert)."""
    dest = Path(dest)
    for entry in ROOT.iterdir():
        if entry.name in (".git", "assets", "__pycache__", "backups", "reports"):
            continue
        target = dest / entry.name
        if entry.is_dir():
            shutil.copytree(str(entry), str(target), symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(str(entry), str(target))
    assets = dest / "assets"
    assets.mkdir()
    for entry in (ROOT / "assets").iterdir():
        if entry.name == "products":
            continue
        os.symlink(str(entry), str(assets / entry.name))
    products = assets / "products"
    products.mkdir()
    for entry in (ROOT / "assets/products").iterdir():
        if entry.name == "thumbs":
            shutil.copytree(str(entry), str(products / "thumbs"))
        else:
            os.symlink(str(entry), str(products / entry.name))
    env = dict(os.environ, **GIT_ENV)
    for cmd in (["git", "init", "-q"], ["git", "add", "-A"], ["git", "commit", "-q", "-m", "baseline"]):
        subprocess.run(cmd, cwd=str(dest), env=env, check=True, capture_output=True)


class Sandbox:
    def __init__(self, template, base):
        self.root = Path(base) / ("run-%d" % Sandbox.counter())
        shutil.copytree(str(template), str(self.root), symlinks=True)

    _n = 0

    @classmethod
    def counter(cls):
        cls._n += 1
        return cls._n

    # --- Daten ---
    @property
    def products_path(self):
        return self.root / "data/products.json"

    def load_products(self):
        return read_json(self.products_path)

    def save_products(self, payload):
        write_json(self.products_path, payload)

    def load_feed(self):
        return read_json(self.root / "data/pinterest_content.json")

    def save_feed(self, payload):
        write_json(self.root / "data/pinterest_content.json", payload)

    def product(self, payload, pid):
        return next(p for p in payload["products"] if p["id"] == pid)

    # --- Fake-Produkt ---
    def approve_fake(self):
        """Simuliert die ausdrückliche Freigabe des Eigentümers (die Pipeline selbst erzeugt nie eine)."""
        path = self.root / "data/pipeline_approvals.json"
        data = read_json(path)
        data["approvals"].append({"id": FAKE_ID, "field": "publish", "approved_by": "Eigentümer (Simulation)",
                                  "date": "2026-11-30", "reason": "Simulationstest"})
        write_json(path, data)

    def add_fake_product(self, approve=True, **overrides):
        if approve:
            self.approve_fake()
        payload = self.load_products()
        template = self.product(payload, TEMPLATE_ID)
        text = json.dumps(template, ensure_ascii=False)
        text = (text.replace(TEMPLATE_ID, FAKE_ID).replace("Skandika", "Simulia")
                .replace("skandika", "simulia").replace("Nordland 4", "Testzelt X1")
                .replace(template["verified_asin"], FAKE_ASIN))
        fake = json.loads(text)
        fake["sku"] = "DDF-CAMP-999"
        fake["updated_at"] = fake["created_at"] = "2026-11-30"
        fake.update(overrides.pop("fields", {}))
        if overrides.pop("rehash", True):
            fake["identity_hash"] = compute_identity_hash(fake)
        payload["products"].append(fake)
        self.save_products(payload)

        # echte Bilddatei nur in der Sandbox (kein Symlink auf das Original)
        shutil.copyfile(str(self.root / "assets/products/camp-002.webp"), str(self.root / "assets/products/camp-999.webp"))

        for lang in ("de", "en"):
            src = self.root / "data/content" / ("%s.%s.json" % (TEMPLATE_ID, lang))
            body = (src.read_text(encoding="utf-8").replace(TEMPLATE_ID, FAKE_ID).replace("Skandika", "Simulia")
                    .replace("Nordland 4", "Testzelt X1"))
            (self.root / "data/content" / ("%s.%s.json" % (FAKE_ID, lang))).write_text(body, encoding="utf-8")

        feed = self.load_feed()
        pin = next(x for x in feed["pins"] if x["product_id"] == TEMPLATE_ID)
        new_pin = json.loads(json.dumps(pin, ensure_ascii=False).replace(TEMPLATE_ID, FAKE_ID)
                             .replace("Skandika", "Simulia").replace("Nordland 4", "Testzelt X1"))
        feed["pins"].append(new_pin)
        feed["total_pins"] = len(feed["pins"])
        self.save_feed(feed)
        return fake

    def edit_fake(self, **fields):
        payload = self.load_products()
        self.product(payload, FAKE_ID).update(fields)
        self.save_products(payload)

    # --- Pipeline ---
    def run(self, extra=None, env=None):
        cmd = [sys.executable, "scripts/pipeline_post_add.py", "--mode", "netlify", "--baseline-ref", "HEAD"] + (extra or [])
        full_env = dict(os.environ, **GIT_ENV)
        full_env.update(env or {})
        result = subprocess.run(cmd, cwd=str(self.root), env=full_env, capture_output=True, text=True, timeout=300)
        return result.returncode, result.stdout + result.stderr

    def page(self, lang):
        base = "produkt" if lang == "de" else "en/product"
        return self.root / base / FAKE_ID / "index.html"


class PipelineSimulation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import PIL  # noqa: F401
        except ImportError:
            raise AssertionError("Pillow fehlt: pip install -r requirements-build.txt")
        pinned = [l for l in (ROOT / "requirements-build.txt").read_text().splitlines() if l.lower().startswith("pillow==")]
        import PIL
        assert pinned and PIL.__version__ == pinned[0].split("==")[1].strip(), (
            "Die Tests müssen mit der festen Pillow-Version laufen (%s), installiert ist %s" % (pinned, PIL.__version__))
        cls.tmp = tempfile.mkdtemp(prefix="ddf-sim-")
        cls.template = Path(cls.tmp) / "template"
        cls.template.mkdir()
        build_template(cls.template)
        cls.real_before = cls._real_fingerprint()

    @classmethod
    def tearDownClass(cls):
        after = cls._real_fingerprint()
        shutil.rmtree(cls.tmp, ignore_errors=True)
        assert after == cls.real_before, "Das echte Projekt wurde durch die Simulation verändert!"

    @staticmethod
    def _real_fingerprint():
        files = ["data/products.json", "data/pinterest_content.json", "data/pipeline_approvals.json",
                 "scripts/importers/asin_import_template.json", "sitemap.xml", "netlify.toml"]
        out = {f: sha(ROOT / f) for f in files if (ROOT / f).exists()}
        out["thumbs"] = len(list((ROOT / "assets/products/thumbs").glob("*.webp")))
        out["pages"] = len(list((ROOT / "produkt").glob("*")))
        out["no_fake"] = not (ROOT / "produkt" / FAKE_ID).exists() and not (ROOT / "data/content/camp-999.de.json").exists()
        return out

    def sandbox(self):
        return Sandbox(self.template, self.tmp)

    def assertBlocked(self, sb, code, output, needle, step=None):
        self.assertEqual(code, 1, "Pipeline hätte stoppen müssen:\n" + output[-1500:])
        self.assertIn(needle, output)
        if step:
            self.assertIn("PIPELINE GESTOPPT in Schritt " + step, output)
        self.assertNotIn("PIPELINE BESTANDEN", output)
        self.assertFalse(sb.page("de").exists(), "DE-Seite darf bei Fehler nicht entstehen")
        self.assertFalse(sb.page("en").exists(), "EN-Seite darf bei Fehler nicht entstehen")

    # ------------------------------------------------------------------ Erfolgsfall
    def test_success_verified_new_product(self):
        sb = self.sandbox()
        sb.add_fake_product()
        products_before = sb.load_products()
        approvals_before = sha(sb.root / "data/pipeline_approvals.json")
        registry_before = read_json(sb.root / "scripts/importers/asin_import_template.json")
        code, out = sb.run()
        self.assertEqual(code, 0, out[-2500:])
        self.assertIn("PIPELINE BESTANDEN", out)
        self.assertIn("NEU: camp-999", out)
        # Seiten, Sitemap, Vorschaubild
        for lang, base in (("de", "produkt"), ("en", "en/product")):
            text = sb.page(lang).read_text(encoding="utf-8")
            self.assertIn('<link rel="canonical" href="https://daily-deal-finder.com/%s/camp-999/" />' % base, text)
            self.assertIn('hreflang="de"', text)
            self.assertIn('hreflang="en"', text)
        sitemap = (sb.root / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("/produkt/camp-999/</loc>", sitemap)
        self.assertIn("/en/product/camp-999/</loc>", sitemap)
        self.assertTrue((sb.root / "assets/products/thumbs/camp-999.webp").exists())
        # Registry: neuer Eintrag gesperrt, alte Einträge unverändert, nichts gelöscht
        registry = read_json(sb.root / "scripts/importers/asin_import_template.json")
        by_id = {r["id"]: r for r in registry}
        self.assertEqual(len(registry), len(registry_before) + 1)
        self.assertTrue(by_id[FAKE_ID]["identity_locked"])
        self.assertEqual(by_id[FAKE_ID]["verified_asin"], FAKE_ASIN)
        for old in registry_before:
            self.assertEqual(by_id[old["id"]], old, "Bestehender Registry-Eintrag verändert: " + old["id"])
        # Die Pipeline darf products.json, den Pinterest-Feed und Freigaben nicht anfassen
        self.assertEqual(sb.load_products(), products_before)
        self.assertEqual(sha(sb.root / "data/pipeline_approvals.json"), approvals_before)
        # Alle bisherigen Produkte/ASINs/Links bleiben erhalten
        base = read_json(ROOT / "data/products.json")["products"]
        now = {p["id"]: p for p in sb.load_products()["products"]}
        self.assertEqual(len(base) + 1, len(now))
        for old in base:
            for field in ("id", "amazon_asin", "verified_asin", "verified_amazon_url", "amazon_url", "identity_hash"):
                self.assertEqual(old.get(field), now[old["id"]].get(field))
        # Öffentliches Verzeichnis: neue Seiten drin, nichts Internes
        dist = sb.root / "dist"
        self.assertTrue((dist / "produkt/camp-999/index.html").exists())
        self.assertTrue((dist / "en/product/camp-999/index.html").exists())
        for private in ("core", "scripts", "tests", "docs", "data/state", "data/pipeline_approvals.json", "netlify.toml"):
            self.assertFalse((dist / private).exists(), private)
        # Nichts veröffentlicht: kein Remote, kein Push
        self.assertNotIn("git push", out)

    def test_success_is_repeatable(self):
        sb = self.sandbox()
        sb.add_fake_product()
        self.assertEqual(sb.run()[0], 0)
        code, out = sb.run(["--check-only"])
        self.assertEqual(code, 0, out[-1500:])

    def test_unverified_products_stay_inactive_and_hidden(self):
        sb = self.sandbox()
        sb.add_fake_product()
        code, out = sb.run()
        self.assertEqual(code, 0, out[-1500:])
        payload = sb.load_products()
        inactive = [p["id"] for p in payload["products"] if p.get("active") is False]
        self.assertEqual(sorted(inactive), ["camp-010", "camp-011", "camp-013", "camp-017", "camp-018"])
        sitemap = (sb.root / "sitemap.xml").read_text(encoding="utf-8")
        registry = {r["id"]: r for r in read_json(sb.root / "scripts/importers/asin_import_template.json")}
        for pid in inactive:
            self.assertNotIn("/%s/</loc>" % pid, sitemap)
            self.assertFalse((sb.root / "produkt" / pid).exists())
            self.assertFalse((sb.root / "en/product" / pid).exists())
            self.assertIsNot(registry[pid].get("identity_locked"), True)

    # ------------------------------------------------------------------ Fehlerfälle: Identität
    def test_block_duplicate_asin(self):
        sb = self.sandbox()
        other = sb.product(sb.load_products(), "camp-001")["verified_asin"]
        sb.add_fake_product(fields={"verified_asin": other, "amazon_asin": other,
                                    "verified_amazon_url": "https://www.amazon.de/dp/" + other,
                                    "amazon_url": "https://www.amazon.de/dp/" + other})
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "duplicate-asin")

    def test_block_changed_asin_of_existing_product(self):
        sb = self.sandbox()
        payload = sb.load_products()
        p = sb.product(payload, "camp-002")
        p.update({"verified_asin": "B0HACKED99", "amazon_asin": "B0HACKED99",
                  "verified_amazon_url": "https://www.amazon.de/dp/B0HACKED99",
                  "amazon_url": "https://www.amazon.de/dp/B0HACKED99"})
        p["identity_hash"] = compute_identity_hash(p)  # sogar mit passendem neuem Hash
        sb.save_products(payload)
        code, out = sb.run()
        self.assertEqual(code, 1, out[-1500:])
        self.assertIn("ASIN-Konflikt", out)
        self.assertIn("PIPELINE GESTOPPT in Schritt 0", out)

    def test_block_changed_hash_of_existing_product(self):
        sb = self.sandbox()
        payload = sb.load_products()
        sb.product(payload, "camp-003")["amazon_model"] = "Anderes Modell"
        sb.save_products(payload)
        code, out = sb.run()
        self.assertEqual(code, 1, out[-1500:])
        self.assertIn("PIPELINE GESTOPPT in Schritt 0", out)

    def test_block_broken_hash(self):
        sb = self.sandbox()
        sb.add_fake_product(fields={"identity_hash": "0" * 64}, rehash=False)
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "Sperre ungültig", step="0")

    def test_block_unverified_product_marked_active(self):
        sb = self.sandbox()
        sb.add_fake_product(fields={"identity_locked": False, "verification_status": "needs_verification"})
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "[identity]", step="1")

    def test_block_missing_identity_evidence_even_with_valid_hash(self):
        sb = self.sandbox()
        sb.add_fake_product(fields={"verification_source": ""})
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "identity-evidence", step="1")

    def test_block_missing_amazon_model(self):
        sb = self.sandbox()
        sb.add_fake_product(fields={"amazon_model": ""})
        code, out = sb.run()
        self.assertEqual(code, 1, out[-1500:])
        self.assertNotIn("PIPELINE BESTANDEN", out)

    def test_block_asin_without_link_match(self):
        sb = self.sandbox()
        sb.add_fake_product(fields={"verified_amazon_url": "https://www.amazon.de/dp/B0OTHER123"})
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "asin-mismatch", step="1")

    def test_block_duplicate_product_same_model(self):
        sb = self.sandbox()
        base = sb.product(sb.load_products(), TEMPLATE_ID)
        sb.add_fake_product(fields={"amazon_brand": base["amazon_brand"], "amazon_model": base["amazon_model"]})
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "duplicate-product", step="1")

    def test_block_price_or_rating(self):
        sb = self.sandbox()
        sb.add_fake_product(fields={"rating": 4.7})
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "[rating]", step="1")

    # ------------------------------------------------------------------ Fehlerfälle: Inhalte / Pinterest
    def test_block_missing_german_content(self):
        sb = self.sandbox()
        sb.add_fake_product()
        (sb.root / "data/content/camp-999.de.json").unlink()
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "content-de", step="1")

    def test_block_missing_english_content(self):
        sb = self.sandbox()
        sb.add_fake_product()
        (sb.root / "data/content/camp-999.en.json").unlink()
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "content-en", step="1")

    def test_block_missing_product_image(self):
        sb = self.sandbox()
        sb.add_fake_product()
        (sb.root / "assets/products/camp-999.webp").unlink()
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "[image]", step="1")

    def test_block_pin_for_inactive_product(self):
        sb = self.sandbox()
        feed = sb.load_feed()
        pin = dict(feed["pins"][0])
        pin["product_id"] = "camp-010"
        pin["target_url"] = "/product.html?id=camp-010"
        feed["pins"].append(pin)
        sb.save_feed(feed)
        code, out = sb.run()
        self.assertEqual(code, 1, out[-1500:])
        self.assertIn("pinterest-inactive", out)

    def test_block_changed_existing_pin(self):
        sb = self.sandbox()
        feed = sb.load_feed()
        feed["pins"][0]["target_url"] = "/produkt/" + feed["pins"][0]["product_id"] + "/"
        sb.save_feed(feed)
        code, out = sb.run()
        self.assertEqual(code, 1, out[-1500:])
        self.assertIn("pinterest-url", out)

    def test_block_removed_product(self):
        sb = self.sandbox()
        payload = sb.load_products()
        before = len(payload["products"])
        payload["products"] = [p for p in payload["products"] if p["id"] != "camp-006"]
        self.assertEqual(len(payload["products"]), before - 1)
        sb.save_products(payload)
        code, out = sb.run()
        self.assertEqual(code, 1, out[-1500:])
        self.assertIn("entfernt", out)

    # ------------------------------------------------------------------ Aktivierung & Freigaben
    def test_block_activation_without_approval(self):
        sb = self.sandbox()
        payload = sb.load_products()
        sb.product(payload, "camp-010")["active"] = True
        sb.save_products(payload)
        code, out = sb.run()
        self.assertEqual(code, 1, out[-1500:])
        self.assertIn("[activation]", out)

    def test_approval_does_not_replace_identity_check(self):
        sb = self.sandbox()
        payload = sb.load_products()
        sb.product(payload, "camp-010")["active"] = True
        sb.save_products(payload)
        write_json(sb.root / "data/pipeline_approvals.json", {"approvals": [
            {"id": "camp-010", "field": "activate", "approved_by": "Mishka", "date": "2026-11-30", "reason": "Test"}]})
        code, out = sb.run()
        self.assertEqual(code, 1, out[-1500:])
        self.assertNotIn("[activation]", out)
        self.assertIn("[identity]", out)

    def test_block_approval_created_by_pipeline(self):
        sb = self.sandbox()
        write_json(sb.root / "data/pipeline_approvals.json", {"approvals": [
            {"id": "camp-010", "field": "activate", "approved_by": "pipeline", "date": "2026-11-30", "reason": "auto"}]})
        code, out = sb.run()
        self.assertEqual(code, 1, out[-1500:])
        self.assertIn("Freigabe ungültig", out)

    def test_real_policy_requires_approval_for_new_products(self):
        self.assertIs(read_json(ROOT / "data/pipeline_approvals.json").get("require_approval_for_new_products"), True)

    def test_new_product_blocked_without_approval_then_passes_with_it(self):
        sb = self.sandbox()
        sb.add_fake_product(approve=False)
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "new-product-approval", step="1")
        sb.approve_fake()
        code, out = sb.run()
        self.assertEqual(code, 0, out[-1500:])

    def test_approval_for_other_product_does_not_cover_new_product(self):
        sb = self.sandbox()
        sb.add_fake_product(approve=False)
        path = sb.root / "data/pipeline_approvals.json"
        data = read_json(path)
        data["approvals"].append({"id": "camp-001", "field": "publish", "approved_by": "Eigentümer", "date": "2026-11-30", "reason": "x"})
        write_json(path, data)
        code, out = sb.run()
        self.assertBlocked(sb, code, out, "new-product-approval", step="1")

    # ------------------------------------------------------------------ Fehlerfälle: Umgebung
    def _stub(self, body):
        stub = Path(self.tmp) / ("stub-%d" % Sandbox.counter())
        (stub / "PIL").mkdir(parents=True)
        (stub / "PIL/__init__.py").write_text(body, encoding="utf-8")
        return str(stub)

    def test_block_without_pillow(self):
        sb = self.sandbox()
        sb.add_fake_product()
        stub = self._stub("raise ImportError('Pillow absichtlich nicht verfügbar')")
        code, out = sb.run(env={"PYTHONPATH": stub})
        self.assertBlocked(sb, code, out, "Pillow ist nicht installiert", step="1b")

    def test_block_wrong_pillow_version_in_build(self):
        sb = self.sandbox()
        sb.add_fake_product()
        stub = self._stub("__version__ = '0.0.1'")
        code, out = sb.run(env={"PYTHONPATH": stub})
        self.assertBlocked(sb, code, out, "fest vorgegeben ist", step="1b")


if __name__ == "__main__":
    unittest.main()
