# Təhlükəsizlik və yayıma hazırlıq – yekun vəziyyət (30.11.2026)

Branch: `improve/site-audit-2026-11-30` · Draft PR #1 · **Canlı yayım, merge və VPS dəyişikliyi YOXDUR (sizin təsdiqinizi gözləyir).**

## 1. Daxili faylların ictimai qovluqdan çıxarılması
`netlify.toml`: `publish = "dist"`. Build `scripts/build_public.py` ilə **yalnız allowlist** faylları `dist/`-ə qoyur.
- **Çıxarıldı (artıq mövcud deyil, 404 qaydasına ehtiyac yoxdur):** `core/`, `scripts/`, `tests/`, `docs/`, `reports/`, `backups/`, README, `MEHSUL_QAYDALARI.*`, `.env.example`, `requirements-build.txt`, `netlify.toml`, `data/state`, `data/amazon_candidates`, `data/amazon_reference_images`, `data/verified_identities`, `data/pipeline_*.json`.
- **Açıq qalır (inteqrasiyalar üçün):** bütün saytın səhifələri, `assets/`, `js/`, `styles/`, `data/products.json`, `data/config.json`, `data/categories.json`, `data/content`, `data/i18n`, `data/pinterest_*.json` (n8n/Pinterest oxuyur), `sitemap.xml`, `robots.txt`.
- Əvvəlki müvəqqəti 404 qaydaları silindi (artıq lazım deyil). `tests/test_exposure.py` hər build üçün yoxlayır.
- Brauzer testləri **real `dist/` çıxışına qarşı** da işlədildi: 4/4 keçdi.
- Sual: `pinterest_prompts.json` və `pinterest_publication_ledger.json` açıq qalıb, çünki n8n-in onları canlı domendən oxuyub-oxumadığını VPS-ə toxunmadan bilə bilmirəm. Oxumursa, bağlamaq olar.

## 2. Yeni məhsul üçün təsdiqiniz (müvəqqəti, aktivdir)
`data/pipeline_approvals.json` → `"require_approval_for_new_products": true`.
Yeni aktiv məhsul üçün siz bu faylda belə bir yazı əlavə etməlisiniz, əks halda Netlify build dayanır və **köhnə versiya canlı qalır**:
`{"id":"camp-0XX","field":"publish","approved_by":"<adınız>","date":"2026-MM-GG","reason":"..."}`
Pipeline bu faylı özü heç vaxt yazmır; "pipeline/bot/claude/..." adı ilə yazı etibarsızdır. Başqa məhsulun icazəsi yeni məhsulu örtmür (testlərlə təsdiqlənib).

## 3. VPS Registry inteqrasiyası (HAZIRDIR, VPS-ə TOXUNULMAYIB)
Fayllar: `docs/vps/ddf_auto_add.proposed.sh` (tam təklif olunan skript) və `docs/vps/ddf_auto_add.registry.patch` (orijinala sınaqdan keçmiş patch).
Dəyişiklik: diff-yoxlamadan sonra `sync_registry_all.py --write`, köhnə registry yazıları dəyişmədiyini yoxlayan mühafizə, 6 əvəzinə **7 fayl** push. Pinterest hissəsi (overlay, səhnə şəkli, pin dizaynı, köhnə qeydlərin bərpası) **dəyişməyib**. Skript sonda sizə icazə sətrini göstərir.
**Tətbiq sırası (sizin icazənizlə):** 1) PR merge → 2) VPS-də `git pull` (yeni `sync_registry_all.py` gəlir) → 3) patch-ı tətbiq et (`patch -p1 < docs/vps/ddf_auto_add.registry.patch`) → 4) bir test məhsulu ilə yoxla. Patch-ı merge-dən ƏVVƏL tətbiq etməyin: skript `sync_registry_all.py` yoxdursa özü dayanır.
Geri qaytarma: `git checkout origin/backup/vps-scripts-2026-10-08 -- scripts/ddf_auto_add.sh`.

## 4. Testlər
- Tam dəst (kopiyada, Pillow 10.4.0): **184 test, 0 xəta** (1 atlanıb: brauzer sistem Python-u ilə ayrıca işlədi).
- Brauzer testləri: **4/4**, həm repo kökündə, həm real `dist/`-də.
- Simulyasiya (uydurma məhsul, 28 hal) + VPS mühafizə testi + exposure testləri: keçdi.
- Heç bir test zəiflədilməyib; yeni test dəyişikliyi yalnız yeni "icazə tələb olunur" siyasətini əks etdirir.

## 5. Sizin son qərarınız lazımdır (canlıdan əvvəl)
1. PR #1-in `main`-ə merge edilməsi və canlı yayım.
2. VPS patch-ının tətbiqi (merge-dən sonra).
3. `camp-022` üçün real şəkil (hələ yoxdur; KI şəkli istifadə olunmayıb).
4. Merge-dən sonra brauzerdə yoxlayın: `daily-deal-finder.com/core/amazon/identity_lock.py` → 404 olmalıdır.
