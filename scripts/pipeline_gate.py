#!/usr/bin/env python3
"""Qualitäts- und Identitäts-Gate für die DDF-Pipeline (nur lesend, nur Standardbibliothek, Python 3.8+).

Wird nach jedem neuen Produkt und vor jedem Deployment ausgeführt (Netlify-Build, CI, VPS-Skript).
Exit-Code 1 = FEHLER gefunden -> der Prozess muss stoppen. Das Skript schreibt nie Dateien.

Geprüft wird u. a.:
- JSON gültig; ID-Format; keine doppelten IDs
- Amazon-Identität jedes aktiven Produkts (ASIN, Link, Sperre, Hash) – 1:1-Regel
- Doppelte Produkte: gleiche ASIN, gleiche Marke+Modell, gleicher Titel
- Bestehende ASINs/Links/IDs wurden gegenüber dem Vergleichsstand nicht verändert (Baseline)
- Registry widerspricht keiner ASIN
- Deutsche UND englische Inhalte vorhanden, Marke passt zum Text
- Pinterest-Feed vollständig und unverändert (bestehende Pins, alte URL-Form /product.html?id=)
- Keine Preise/Bewertungen
Bekannte, dokumentierte Altlasten stehen in data/pipeline_known_issues.json (werden als WARNUNG gezeigt).
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ID_RE = re.compile(r"^camp-\d{3}$")
ASIN_RE = re.compile(r"^[A-Z0-9]{10}$")
PROTECTED = ("id", "amazon_asin", "verified_asin", "verified_amazon_url", "amazon_url",
             "amazon_link_type", "identity_hash")
PRICE_RE = re.compile(r"(\d+[.,]\d{2}\s?(€|EUR|eur)|€\s?\d+|\bUVP\b|\bstatt\s+\d+)")


class Report:
    def __init__(self, known):
        self.errors, self.warnings, self.known_hits, self.notes = [], [], [], []
        self._known = {(k.get("id"), k.get("check")) for k in known}

    def error(self, pid, check, message):
        if (pid, check) in self._known:
            self.known_hits.append("%s [%s] %s" % (pid, check, message))
        else:
            self.errors.append("%s [%s] %s" % (pid or "-", check, message))

    def warn(self, pid, check, message):
        self.warnings.append("%s [%s] %s" % (pid or "-", check, message))


def read_json(path, report, label):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        report.error(None, "json", "%s fehlt" % label)
    except ValueError as exc:
        report.error(None, "json", "%s ist kein gültiges JSON: %s" % (label, exc))
    return None


def git_show(ref, relpath):
    try:
        out = subprocess.run(["git", "show", "%s:%s" % (ref, relpath)], cwd=str(ROOT),
                             capture_output=True, text=True, timeout=30)
    except Exception:
        return None
    return out.stdout if out.returncode == 0 else None


def items(payload, key):
    if isinstance(payload, dict):
        return payload.get(key, [])
    return payload if isinstance(payload, list) else []


def norm(text):
    return re.sub(r"[^a-z0-9äöüß]+", " ", str(text or "").lower()).strip()


def check_products(root, report, products):
    seen_ids, asin_owner, model_owner, title_owner = {}, {}, {}, {}
    # Gültige Kategorien = die Kategorien, die die Website-Übersetzungen kennen (de + en)
    categories = set()
    for lang in ("de", "en"):
        i18n = read_json(root / ("data/i18n/%s.json" % lang), report, "i18n/%s.json" % lang) or {}
        keys = set((i18n.get("categories") or {}).keys())
        categories = keys if not categories else categories & keys

    try:
        from core.amazon.identity_lock import verify_existing_lock
    except Exception as exc:  # pragma: no cover
        verify_existing_lock = None
        report.warn(None, "identity", "Hash-Prüfung nicht verfügbar: %s" % exc)

    for p in products:
        pid = p.get("id")
        if not isinstance(pid, str) or not ID_RE.match(pid):
            report.error(pid, "id", "ID-Format muss camp-NNN sein")
            continue
        if pid in seen_ids:
            report.error(pid, "duplicate-id", "ID doppelt vorhanden")
        seen_ids[pid] = p
        active = p.get("active", True) is not False

        for field in ("amazon_asin", "verified_asin"):
            asin = str(p.get(field) or "").strip().upper()
            if ASIN_RE.match(asin):
                owner = asin_owner.get(asin)
                if owner and owner != pid:
                    report.error(pid, "duplicate-asin", "ASIN %s gehört schon zu %s" % (asin, owner))
                asin_owner.setdefault(asin, pid)

        if not active:
            continue

        # Identität (1:1-Regel)
        asin = str(p.get("verified_asin") or "").strip()
        if p.get("identity_locked") is not True:
            report.error(pid, "identity", "identity_locked ist nicht true")
        if str(p.get("verification_status") or "").lower() != "verified":
            report.error(pid, "identity", "verification_status ist nicht verified")
        if str(p.get("amazon_link_type") or "").lower() != "product":
            report.error(pid, "identity", "amazon_link_type ist nicht product")
        if not ASIN_RE.match(asin):
            report.error(pid, "identity", "verified_asin ungültig")
        else:
            if str(p.get("amazon_asin") or "").strip() != asin:
                report.error(pid, "asin-mismatch", "amazon_asin (%s) != verified_asin (%s)" % (p.get("amazon_asin"), asin))
            if p.get("verified_amazon_url") != "https://www.amazon.de/dp/" + asin:
                report.error(pid, "asin-mismatch", "verified_amazon_url passt nicht zur ASIN")
            if p.get("amazon_url") and p.get("amazon_url") != "https://www.amazon.de/dp/" + asin:
                report.error(pid, "asin-mismatch", "amazon_url passt nicht zur ASIN")
        if verify_existing_lock is not None:
            result = verify_existing_lock(p)
            if not result.valid:
                report.error(pid, "identity-hash", "; ".join(result.issues) or "Hash passt nicht")

        # Nachweis der Amazon-Identität (1:1-Prüfung): die erfassten Amazon-Angaben müssen vorhanden sein
        for field in ("amazon_product_title", "amazon_brand", "amazon_model", "verification_source"):
            if not str(p.get(field) or "").strip():
                report.error(pid, "identity-evidence", "Nachweisfeld fehlt: %s" % field)
        if not p.get("amazon_key_specs"):
            report.error(pid, "identity-evidence", "amazon_key_specs fehlen")

        # Pflichtfelder
        for field in ("title", "brand", "category", "short_description", "image"):
            if not str(p.get(field) or "").strip():
                report.error(pid, "fields", "Pflichtfeld fehlt: %s" % field)
        if not p.get("features"):
            report.error(pid, "fields", "features fehlen")
        if categories and p.get("category") not in categories:
            report.error(pid, "category", "unbekannte Kategorie %r" % p.get("category"))
        image = str(p.get("image") or "")
        if image and not (root / image).exists():
            report.error(pid, "image", "Produktbild fehlt: %s" % image)

        # Dubletten
        key = (norm(p.get("amazon_brand") or p.get("brand")), norm(p.get("amazon_model")))
        if key[1]:
            owner = model_owner.get(key)
            if owner and owner != pid:
                report.error(pid, "duplicate-product", "gleiche Marke+Modell wie %s" % owner)
            model_owner.setdefault(key, pid)
        t = norm(p.get("title"))
        owner = title_owner.get(t)
        if t and owner and owner != pid:
            report.error(pid, "duplicate-product", "gleicher Titel wie %s" % owner)
        title_owner.setdefault(t, pid)

        # Keine Preise / Bewertungen
        for field in ("price", "price_eur", "old_price", "discount"):
            if p.get(field) not in (None, "", 0):
                report.error(pid, "price", "Feld %s darf nicht gesetzt sein" % field)
        for field in ("rating", "review_count"):
            if p.get(field) not in (None, ""):
                report.error(pid, "rating", "Feld %s darf nicht gesetzt sein (unbestätigt)" % field)
        for field in ("title", "short_description", "long_description", "seo_description"):
            if PRICE_RE.search(str(p.get(field) or "")):
                report.error(pid, "price", "Preisangabe im Text (%s)" % field)
    return seen_ids


def check_content(root, report, products):
    for p in products:
        pid = p.get("id")
        if not pid or p.get("active", True) is False:
            continue
        brand = norm(p.get("brand")).split(" ")[0] if p.get("brand") else ""
        for lang in ("de", "en"):
            f = root / "data/content" / ("%s.%s.json" % (pid, lang))
            if not f.exists():
                report.error(pid, "content-" + lang, "Inhaltsdatei fehlt: %s" % f.name)
                continue
            try:
                c = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                report.error(pid, "content-" + lang, "Inhaltsdatei ungültig")
                continue
            if c.get("id") != pid:
                report.error(pid, "content-" + lang, "id in Datei ist %r" % c.get("id"))
            title = norm(c.get("title") or c.get("seo_title") or "")
            if not title:
                report.error(pid, "content-" + lang, "kein Titel/SEO-Titel")
            elif brand and brand not in title:
                report.error(pid, "brand-title", "%s: Marke %r fehlt im Titel (Text eines anderen Produkts?)" % (lang, brand))
            for field in ("seo_title", "meta_description", "title", "short_description", "long_description"):
                if PRICE_RE.search(str(c.get(field) or "")):
                    report.error(pid, "price", "Preisangabe in %s (%s)" % (f.name, field))


def check_registry(root, report, products):
    """Nach dem Registry-Sync muss jedes Produkt einen passenden Eintrag haben."""
    registry = read_json(root / "scripts/importers/asin_import_template.json", report, "Registry")
    if not isinstance(registry, list):
        report.error(None, "registry", "Registry ist keine Liste")
        return
    by_id = {}
    for r in registry:
        if isinstance(r, dict):
            if r.get("id") in by_id:
                report.error(r.get("id"), "registry", "doppelter Registry-Eintrag")
            by_id[r.get("id")] = r
    for p in products:
        pid = p.get("id")
        rec = by_id.get(pid)
        if rec is None:
            report.error(pid, "registry", "kein Registry-Eintrag (zuerst scripts/amazon/sync_registry_all.py --write)")
            continue
        active = p.get("active", True) is not False
        if not active:
            if rec.get("identity_locked") is True:
                report.error(pid, "registry", "inaktives Produkt ist in der Registry gesperrt/bestätigt")
            continue
        if rec.get("identity_locked") is not True:
            report.error(pid, "registry", "aktives Produkt ist in der Registry nicht gesperrt")
            continue
        if rec.get("verified_asin") != p.get("verified_asin"):
            report.error(pid, "registry-asin", "Registry-ASIN %s != Produkt-ASIN %s" % (rec.get("verified_asin"), p.get("verified_asin")))
        if rec.get("identity_hash") != p.get("identity_hash"):
            report.error(pid, "registry-hash", "Registry-Hash passt nicht zum Produkt-Hash")


def check_pinterest(root, report, products, feed_payload):
    pins = items(feed_payload, "pins")
    ids = {p.get("id"): p for p in products}
    seen = set()
    for pin in pins:
        pid = pin.get("product_id")
        if pid in seen:
            report.error(pid, "pinterest", "Pin doppelt im Feed")
        seen.add(pid)
        if pid not in ids:
            report.error(pid, "pinterest", "Feed verweist auf unbekanntes Produkt")
            continue
        if ids[pid].get("active", True) is False:
            report.error(pid, "pinterest-inactive", "Pin für ein inaktives (unbestätigtes) Produkt")
        if pin.get("target_url") != "/product.html?id=%s" % pid:
            report.error(pid, "pinterest-url", "target_url muss /product.html?id=%s sein (alte URL-Form bleibt)" % pid)
        for field in ("title", "description", "image", "board"):
            if not str(pin.get(field) or "").strip():
                report.error(pid, "pinterest", "Feldwert leer: %s" % field)
        image = str(pin.get("image") or "")
        if image and not (root / image).exists():
            report.error(pid, "pinterest-image", "Bild fehlt: %s" % image)
        pin_img = root / "assets/pinterest" / ("%s-pin.webp" % pid)
        if not pin_img.exists():
            report.warn(pid, "pinterest-image", "assets/pinterest/%s-pin.webp fehlt" % pid)


def resolve_baseline(ref_arg):
    candidates = [ref_arg] if ref_arg else []
    if not ref_arg:
        if os.environ.get("CACHED_COMMIT_REF"):
            candidates.append(os.environ["CACHED_COMMIT_REF"])
        candidates.append("origin/main")
    for ref in candidates:
        if ref and git_show(ref, "data/products.json") is not None:
            return ref
    return None


FORBIDDEN_APPROVERS = ("pipeline", "bot", "auto", "claude", "netlify", "github", "system", "ci", "n8n")


def check_approvals(report, approvals):
    """Freigaben müssen von einem Menschen stammen (Name, Datum, Begründung). Die Pipeline erzeugt nie welche."""
    for a in approvals:
        who = str(a.get("approved_by") or "").strip()
        problems = []
        if not ID_RE.match(str(a.get("id") or "")):
            problems.append("id ungültig")
        if not str(a.get("field") or "").strip():
            problems.append("field fehlt")
        if not who or who.lower() in FORBIDDEN_APPROVERS:
            problems.append("approved_by fehlt oder ist kein Mensch")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(a.get("date") or "")):
            problems.append("date (JJJJ-MM-TT) fehlt")
        if not str(a.get("reason") or "").strip():
            problems.append("reason fehlt")
        if problems:
            report.error(a.get("id"), "approval", "Freigabe ungültig: " + ", ".join(problems))


def check_baseline(root, report, products, feed_payload, ref, approvals, require_new=False):
    base_products = json.loads(git_show(ref, "data/products.json"))
    base_products = items(base_products, "products")
    now = {p.get("id"): p for p in products}
    approved = {(a.get("id"), a.get("field")) for a in approvals}
    base_ids = {b.get("id") for b in base_products}
    for pid, cur in now.items():
        if pid not in base_ids:
            is_active = cur.get("active", True) is not False
            report.notes.append("NEU: %s (%s) %s" % (pid, cur.get("title"), "aktiv" if is_active else "inaktiv"))
            if is_active and require_new and (pid, "publish") not in approved:
                report.error(pid, "new-product-approval", "neues aktives Produkt braucht eine Freigabe (field=publish) in data/pipeline_approvals.json")
    for old in base_products:
        pid = old.get("id")
        cur = now.get(pid)
        if cur is None:
            report.error(pid, "baseline", "Produkt wurde gegenüber %s entfernt (Löschen nicht erlaubt)" % ref)
            continue
        was_active = old.get("active", True) is not False
        now_active = cur.get("active", True) is not False
        if not was_active and now_active and (pid, "activate") not in approved:
            report.error(pid, "activation", "Wechsel inaktiv -> aktiv nur mit ausdrücklicher Freigabe (field=activate) in data/pipeline_approvals.json")
        for field in PROTECTED:
            if old.get(field) != cur.get(field) and (pid, field) not in approved:
                report.error(pid, "baseline-protected", "%s geändert: %r -> %r (nur mit Freigabe in data/pipeline_approvals.json)" % (field, old.get(field), cur.get(field)))
    # Pinterest: bestehende Pins dürfen nicht verschwinden oder verändert werden
    raw = git_show(ref, "data/pinterest_content.json")
    if raw is not None and feed_payload is not None:
        old_pins = {x.get("product_id"): x for x in items(json.loads(raw), "pins")}
        new_pins = {x.get("product_id"): x for x in items(feed_payload, "pins")}
        for pid, old in old_pins.items():
            cur = new_pins.get(pid)
            if cur is None:
                report.error(pid, "baseline-pinterest", "Pin-Eintrag wurde entfernt")
                continue
            for field in ("product_id", "title", "description", "image", "target_url", "board", "status"):
                if old.get(field) != cur.get(field):
                    report.error(pid, "baseline-pinterest", "Pin-Feld %s geändert" % field)


def run_gate(root=ROOT, baseline_ref=None, skip_baseline=False):
    root = Path(root)
    known_payload = {}
    kf = root / "data/pipeline_known_issues.json"
    if kf.exists():
        known_payload = json.loads(kf.read_text(encoding="utf-8"))
    report = Report(known_payload.get("known_issues", []))
    approvals, require_new = [], False
    af = root / "data/pipeline_approvals.json"
    if af.exists():
        approvals_payload = json.loads(af.read_text(encoding="utf-8"))
        approvals = approvals_payload.get("approvals", [])
        require_new = approvals_payload.get("require_approval_for_new_products") is True
    check_approvals(report, approvals)

    payload = read_json(root / "data/products.json", report, "products.json")
    products = items(payload, "products")
    feed = read_json(root / "data/pinterest_content.json", report, "pinterest_content.json")
    for extra in ("data/config.json", "data/i18n/de.json", "data/i18n/en.json"):
        read_json(root / extra, report, extra)
    if not products:
        report.error(None, "products", "keine Produkte gefunden")
        return report, None

    check_products(root, report, products)
    check_content(root, report, products)
    check_registry(root, report, products)
    if feed is not None:
        check_pinterest(root, report, products, feed)
    ref = None
    if not skip_baseline:
        ref = resolve_baseline(baseline_ref)
        if ref:
            try:
                check_baseline(root, report, products, feed, ref, approvals, require_new)
            except Exception as exc:
                report.error(None, "baseline", "Vergleich mit %s fehlgeschlagen: %s" % (ref, exc))
        else:
            report.warn(None, "baseline", "kein Vergleichsstand verfügbar – Änderungsschutz für bestehende ASINs übersprungen")
    return report, ref


def print_report(report, ref):
    print("=" * 78)
    print("DDF PIPELINE GATE")
    print("=" * 78)
    print("Vergleichsstand :", ref or "keiner")
    print("Fehler          : %d" % len(report.errors))
    print("Warnungen       : %d" % len(report.warnings))
    print("Bekannte Altlast: %d" % len(report.known_hits))
    for line in report.errors:
        print("  FEHLER   ", line)
    for line in report.warnings[:15]:
        print("  WARNUNG  ", line)
    if len(report.warnings) > 15:
        print("  ... %d weitere Warnungen" % (len(report.warnings) - 15))
    for line in report.known_hits:
        print("  BEKANNT  ", line)
    for line in report.notes:
        print("  HINWEIS  ", line)
    print("Ergebnis        :", "GESTOPPT (Fehler)" if report.errors else "BESTANDEN")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--baseline-ref", help="Git-Stand zum Vergleich (z. B. origin/main)")
    parser.add_argument("--no-baseline", action="store_true", help="Änderungsschutz überspringen")
    args = parser.parse_args()
    report, ref = run_gate(ROOT, args.baseline_ref, args.no_baseline)
    print_report(report, ref)
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
