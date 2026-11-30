# Daily Deal Finder – Aktueller Projektstand (30.11.2026)

Ersetzt die veralteten Angaben aus `DDF_CURRENT_STATE_2026-08-16.md`. Quelle: Repository, Branch `improve/site-audit-2026-11-30` (nicht gemergt, nicht live).
Es wurde **keine Produktidentität neu bestätigt**. Nichts wurde bei Amazon.de live geprüft.

## Katalog
- 84 Produkte (`camp-001` … `camp-088`, ohne Lücken in den IDs der vorhandenen Produkte). 79 aktiv, 5 inaktiv.
- 79 aktive Produkte: `verification_status = verified`, `identity_locked = true`, gültige ASIN, Link `https://www.amazon.de/dp/<ASIN>` + Tag `dailydealf038-21`. Die Sperre (Hash) jedes Produkts wurde technisch geprüft.
- 5 inaktive Produkte (camp-010, 011, 013, 017, 018): **nicht bestätigt** (kein Amazon-Titel, kein Modell, keine Sperre). Bleiben inaktiv. Die Texte von camp-010 und camp-013 gehören zu anderen Produkten.
- Keine Preise, keine Bewertungen auf der Website.

## Korrekturen gegenüber alten Notizen
| Alte Angabe | Aktuell |
|---|---|
| „20 Produkte, 8 verifiziert“ | 84 Produkte, 79 aktiv/gesperrt, 5 inaktiv |
| camp-001: ASIN `B0BS954M37` | `B0BQRKM4SC` (Commit 4c59dd1 vom 05.10.2026: Amazon leitete die alte ASIN auf diese um; gleiche Modellnummer 2176906). `B0BS954M37` ist veraltet. Letzte Live-Prüfung bei Amazon steht aus. |
| camp-018: `amazon_link_type = pending` | inaktiv, nicht aktiviert |
| „12 Produkte ohne Registry-Eintrag“ | Registry enthält jetzt alle 84 Produkte (79 gesperrt, 5 „needs_verification“) |
| Produktseiten nur `product.html?id=` | zusätzlich statische Seiten `/produkt/<id>/` (de) und `/en/product/<id>/` (en); `product.html?id=` bleibt erreichbar (Pinterest) und verweist per canonical auf die statische Seite |

## Identity-Workflow (Schutzregeln)
- `scripts/amazon/run_identity_workflow.py` ist standardmäßig nur lesend.
- Schreiben nur mit `--write --confirm-write`. Bestehende ASINs, Amazon-Links und IDs werden nie automatisch überschrieben; Ausnahme nur pro Produkt mit `--allow-asin-change <ID>` (ausdrückliche Freigabe des Eigentümers).
- `scripts/amazon/sync_registry_all.py` gleicht die Registry mit `products.json` ab (Probelauf standardmäßig; ändert `products.json` nie).

## Neue Produkte (Pipeline)
Nach dem Hinzufügen eines Produkts ausführen: `python3 scripts/build_product_pages.py && python3 scripts/generate_seo_files.py`. Bis dahin ist das Produkt über `product.html?id=` erreichbar.

## Offen
- camp-022: kein bestätigtes Produktbild vorhanden (nur das KI-Pinterest-Bild). Bild muss vom Eigentümer geliefert werden.
- Pinterest-Feed verweist für camp-022 auf `assets/products/camp-022.webp` (Datei fehlt).
- Pinterest Standard Access: Stand laut Projektnotiz (Demo-Video akzeptiert 25.10.2026), nicht neu geprüft.
- Merge nach `main` und Live-Gang nur mit ausdrücklicher Zustimmung.
