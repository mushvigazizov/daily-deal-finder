# Faza 3 – Pipeline inteqrasiyası: yekun hesabat (30.11.2026)

Branch: `improve/site-audit-2026-11-30` · Commit: `b84f4e7` · Draft PR #1 · Deploy Preview: **uğurlu** (Netlify "Deploy Preview ready")

**Heç nə dərc edilməyib. Main-ə merge yoxdur, canlı deploy yoxdur, VPS-də dəyişiklik yoxdur, API açarlarına və Pinterest avtomatlaşdırmasına toxunulmayıb. 84 məhsulun heç biri silinməyib və dəyişdirilməyib.**

---

## 1. Mövcud VPS + GitHub pipeline-ın təhlili

| Addım | Harada | Nə edir |
|---|---|---|
| Yeni məhsul | VPS `ddf_auto_add.sh` (yalnız `backup/vps-scripts-2026-10-08` branch-ında) | JSON yoxlayır, `ddf_new_product.py` işlədir, köhnə Pinterest girişlərini bərpa edir, "yalnız yeni məhsul dəyişə bilər" qoruyucusu |
| Push | VPS → `origin/main` | Dəqiq 6 fayl: `products.json`, `pinterest_content.json`, content DE+EN, pin şəkli, məhsul şəkli |
| Deploy | Netlify | `main` dəyişəndə avtomatik |
| Bot | n8n + Telegram | Feed-i canlı saytdan oxuyur, Approve/Decline |

VPS **registry-ni, vorschau şəkillərini, statik səhifələri və sitemap-ı yeniləmir**. Dublikat yoxlaması yalnız `verified_asin` müqayisəsidir.

**Qərar:** VPS-ə toxunmadan, **Netlify build-ində** qapı (gate) + generasiya. Xəta olsa build uğursuz olur və **köhnə versiya canlı qalır**.

## 2. Yeni axın (`scripts/pipeline_post_add.py`)

```
0   Registry-Sync      yalnız registry yazır; ASIN/Hash ziddiyyətində DAYANIR
1   Gate               identitet, dublikat, ASIN-qoruması, Pinterest, qiymət
1b  Vorschau şəkilləri sabit Pillow==10.4.0 (yoxdursa/yanlışdırsa DAYANIR)
2   Statik səhifələr   DE + EN
3   Sitemap + robots   hreflang ilə
4   SEO yoxlaması      canonical, hreflang, title, description, H1, JSON-LD, sitemap
5   Testlər            (ci/full rejimində) – dəyişməyib, sərtdir
```

`netlify.toml` indi bunu işlədir (ayrıca venv, `/tmp`-də). Heç bir addım commit, push və ya deploy etmir.

## 3. Sizin tələbləriniz və necə yerinə yetirildi

| Tələb | İcra |
|---|---|
| Təhlükəsizlik/identitet testlərini zəiflətmə | Heç bir mövcud test dəyişdirilməyib. Yeni məhsullar üçün istisna **yoxdur**. |
| Registry sinxronizasiyası testlərdən əvvəl | Addım 0. Yalnız registry faylına yazır, `products.json`-a **heç vaxt**. |
| Təsdiqlənməmiş məhsullar passiv qalır | Sync onları heç vaxt kilidləmir. Gate: aktiv + təsdiqsiz = **xəta**. Passiv məhsulun səhifəsi, sitemap girişi, Pinterest pin-i, registry kilidi ola bilməz. |
| İdentitet səhvində dərc blok | Addım 0 və 1 xətada build-i uğursuz edir. |
| inaktiv → aktiv yalnız sizin icazənizlə | `data/pipeline_approvals.json`-da `field: "activate"` lazımdır. İcazə identitet yoxlamasını **əvəz etmir**. |
| Freigabe-ni pipeline yaratmasın | Pipeline bu faylı heç vaxt yazmır (testlə təsdiqlənib). `approved_by` = pipeline/bot/auto/claude/netlify/github/ci/n8n olarsa etibarsızdır. |
| Hash + ASIN tək başına sübut deyil | Hər aktiv məhsulda Amazon sübut sahələri məcburidir (`amazon_product_title`, `amazon_brand`, `amazon_model`, `verification_source`, `amazon_key_specs`). **1:1 yoxlama insan addımı olaraq qalır** (aşağıda 6-cı bənd). |
| Sabit Pillow | `requirements-build.txt`: `Pillow==10.4.0`; build-də fərqli versiya = xəta. |
| Dublikat/yanlış ASIN | Eyni ASIN, eyni marka+model, eyni başlıq, dəyişdirilmiş ASIN/hash/link/ID, silinmiş məhsul, dəyişdirilmiş mövcud pin – hamısı bloklanır. |

## 4. Test nəticələri

**Simulyasiya** (`tests/test_pipeline_simulation.py`, 25 hal, uydurma məhsul `camp-999`, müvəqqəti sandbox kopiyada; real layihə testin əvvəlində və sonunda müqayisə olunur və dəyişməyib):

| Hal | Nəticə |
|---|---|
| Tam təsdiqli yeni məhsul | keçdi: DE+EN səhifə, sitemap, vorschau, registry kilidli, `products.json`/Freigabe toxunulmaz |
| Təkrar işə salma / `--check-only` | keçdi |
| 5 passiv məhsul gizli qalır | keçdi |
| Təkrarlanan ASIN | bloklandı (Gate) |
| Mövcud məhsulun ASIN-i dəyişdi (hətta yeni hash ilə) | bloklandı (Addım 0, "ASIN-Konflikt") |
| Mövcud məhsulun hash-i/modeli dəyişdi | bloklandı (Addım 0) |
| Yanlış hash | bloklandı (Addım 0) |
| Təsdiqsiz məhsul `active: true` | bloklandı |
| Sübut sahəsi çatışmır (hash düzgün olsa belə) | bloklandı |
| Link ASIN-ə uyğun deyil | bloklandı |
| Eyni marka+model | bloklandı |
| Qiymət/reytinq sahəsi | bloklandı |
| DE və ya EN content çatışmır | bloklandı |
| Məhsul şəkli çatışmır | bloklandı |
| Passiv məhsul üçün pin | bloklandı |
| Mövcud pin dəyişdi | bloklandı |
| Məhsul silindi | bloklandı |
| Icazəsiz aktivləşdirmə | bloklandı |
| İcazə var, amma identitet təsdiqsiz | bloklandı |
| Pipeline özü "icazə" yaratdı | bloklandı |
| Yeni məhsul üçün icazə açarı (isteğe bağlı) | işləyir |
| Pillow yoxdur / yanlış versiya | bloklandı |

**Tam test dəsti (kopiyada):** 173 test, 0 xəta. Əlavə 4 brauzer testi (Chromium) ayrıca sistem Python ilə işlədi: 4/4 keçdi. Heç bir test söndürülməyib və ya yüngülləşdirilməyib.

**Netlify Deploy Preview** (yeni `command` ilə): uğurlu – `venv` + `pip` + pipeline Netlify mühitində işləyir.

## 5. Bərpa planı

| Vəziyyət | Addım |
|---|---|
| Build uğursuz oldu | Heç nə etmək lazım deyil: köhnə versiya canlıdır. Netlify build logunda "PIPELINE GESTOPPT in Schritt X" sətrinə baxın. |
| Pipeline-ın özündə səhv, saytı bloklayır | `netlify.toml`-da `command`-ı köhnə `echo 'Build triggered' && ls -la`-a qaytarın (bir sətir) və ya `git revert b84f4e7`. |
| Dərc edilmiş versiya yanlışdır | Netlify → Deploys → əvvəlki uğurlu deploy → "Publish deploy" (saniyələr içində). |
| Məlumat zədələnib | `backup/main-2026-11-30` branch-ı və `ddf-full-backup-2026-11-30.bundle` (sizdə var). `git checkout backup/main-2026-11-30 -- data/` |
| Səhifələr/sitemap pozulub | `python3 scripts/build_product_pages.py && python3 scripts/generate_seo_files.py` – tam yenidən yaranır. |
| Registry yanlış | Registry yalnız build-də yenilənir; gitdəki versiya toxunulmazdır. |
| Əlaqəli məhsul bloklayır, siz bilirsiniz ki, düzdür | `data/pipeline_approvals.json`-a özünüz yazın (ad, tarix, səbəb). Pipeline bunu özü etməz. |

## 6. Açıq məsələlər və məhdudiyyətlər (dürüst)

1. **Hash + ASIN real Amazon uyğunluğunun sübutu deyil.** Hash yalnız qeyd olunmuş məlumatın bütövlüyünü göstərir. İndiki qoruma: sübut sahələri məcburidir + mövcud məhsullarda registry-dəki kilidlə ziddiyyət dayandırır. Yeni məhsulun **həqiqətən** düzgün Amazon məhsulu olduğunu yalnız insan (siz / Telegram Approve) təsdiqləyir. İstəsəniz `data/pipeline_approvals.json`-da `"require_approval_for_new_products": true` açarını yandırın: onda hər yeni aktiv məhsul `field: "publish"` icazəsi tələb edir. **Standart: sönülü** (VPS axını dayanmasın deyə). Qərar sizindir.
2. **Registry gitdə yenilənmir.** Yeni məhsulun registry yazısı yalnız Netlify build-inin kopiyasında yaranır. Gitdə saxlamaq üçün VPS 7-ci faylı (registry) push etməli olardı – bu VPS dəyişikliyidir, sizin icazənizə qədər **edilməyib**.
3. **Baseline (müqayisə nöqtəsi) Netlify-da qarantiya olunmur.** Əgər git tarixçəsi yoxdursa, mövcud ASIN müqayisəsi yalnız xəbərdarlıqdır; amma registry-nin kilidləri **bundan asılı olmadan** işləyir.
4. **camp-022:** real şəkil hələ yoxdur (köhnə qeyd `data/pipeline_known_issues.json`-da). Şəkli (`assets/products/camp-022.webp`) siz verməlisiniz. KI şəkli istifadə olunmayıb.
5. Testlər artıq `Pillow==10.4.0` tələb edir (`pip install -r requirements-build.txt`); olmasa test açıq-aşkar uğursuz olur.
6. Hələ sizdən gözləyən: merge/canlı deploy üçün icazə; VPS dəyişikliyi üçün icazə; Project təlimatlarındakı köhnə camp-001 ASIN (`B0BS954M37`) – mən Project təlimatlarını dəyişə bilmirəm.

## 7. Dəyişən fayllar

`scripts/pipeline_post_add.py`, `scripts/pipeline_gate.py`, `scripts/amazon/sync_registry_all.py`, `scripts/generate_seo_files.py` (UTC → timezone.utc), `data/pipeline_approvals.json`, `data/pipeline_known_issues.json`, `requirements-build.txt`, `netlify.toml`, `tests/test_pipeline_simulation.py`. Toxunulmayıb: `data/products.json`, `data/pinterest_content.json`, `assets/pinterest/`, bütün giriş məlumatları, VPS.
