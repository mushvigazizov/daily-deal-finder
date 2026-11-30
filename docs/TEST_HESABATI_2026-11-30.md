# Daily Deal Finder – Yekun test hesabatı (30.11.2026)

Branch: `improve/site-audit-2026-11-30` · Preview: https://deploy-preview-1--dailydealfinder.netlify.app
Merge və canlı deploy EDİLMƏYİB (yalnız sizin icazənizlə).

## Nəticə qısa
| № | Yoxlama | Nəticə |
|---|---------|--------|
| 1 | 2 uğursuz identiklik testi | Səbəb tapıldı, sayt xətası deyil (aşağıda) |
| 2 | 84 məhsulun tamlığı | 84/84 var; məlumat boşluqları qeyd olundu |
| 3 | 5 qeyri-aktiv məhsul | Aktiv olmamalıdır, qərar sizindir |
| 4 | camp-001 (1:1 ASIN) | `B0BQRKM4SC` saxlanıldı (xarici mənbələrlə təsdiq) |
| 5 | camp-022 | Mətn faylları əlavə edildi, şəkil çatışmır |
| 6 | SEO (dinamik məhsullar) | İşləyir; noindex və JSON-LD əlavə edildi |
| 7 | KI şəkil işarələməsi | Hər şəkildə nişan + izahat mətni əlavə edildi |
| 8 | Backup faylı | Çatdırılır |
| 9 | Test hesabatı | Bu sənəd |

## 1. İki uğursuz test (`test_run_identity_workflow`)
- Səbəb: köhnə "identity workflow" reyestri (`scripts/importers/asin_import_template.json` və `data/verified_identities/`) yalnız ilk ~6 məhsulu bilir. Sonradan avtomatik pipeline ilə əlavə edilən məhsullar (camp-021…088) reyestrdə yoxdur; camp-004/016/019 reyestrdə "locked" deyil. Guard buna görə "BLOCKED" verir.
- Sayt xətası DEYİL və Pinterest/n8n pipeline-ı bu workflow-dan istifadə etmir.
- DİQQƏT: bu workflow `--write` rejimində camp-001-in ASIN-ini köhnə `B0BS954M37` dəyərinə QAYTARIR (şablondakı köhnə qeyd). Test bunu işə salanda `data/products.json` dəyişir. Buna görə testlər yalnız surət üzərində işlədilməlidir. Mən bu dəyişikliyi geri qaytardım və yoxladım: camp-001 yenə `B0BQRKM4SC`-dir.
- Düzəliş təklifi (icazə gözləyir): reyestri 79 aktiv məhsuldan sinxronlaşdırmaq və şablonda camp-001-i yeniləmək.

## 2. 84 məhsul
- 84 məhsul, ID-lər unikal, ASIN/link/identiklik sahələri ilkin vəziyyətlə eynidir.
- 79 aktiv (hamısı təsdiqlənmiş + kilidli), 5 qeyri-aktiv.
- Tapılan problem: camp-004 almanca mətn faylı köhnə məhsulun (Campingaz yuxu çantası) mətnini saxlayırdı, halbuki məhsul Yuzonc İsomatıdır. Düzəldildi: yalnız məhsulun təsdiqlənmiş sahələrindən (başlıq, SEO, Pinterest mətni) götürüldü.
- Qeyd: camp-010 və camp-013 mətn faylları da başqa məhsulun mətnini saxlayır (Outsunny, Esbit); qeyri-aktivdirlər, dəyişdirilməyib.
- Pinterest feed-də camp-022 üçün göstərilən şəkil `assets/products/camp-022.webp` repoda yoxdur (əvvəldən belədir).

## 3. Qeyri-aktiv məhsullar (camp-010, 011, 013, 017, 018)
- 01.10.2026-da "ASIN-siz, təsdiqsiz" olduğu üçün gizlədilib. İndi ASIN var, lakin yalnız "manual" qeyd var; Amazon başlığı (`amazon_product_title`), model və identiklik kilidi YOXDUR → 1:1 qaydasına görə aktivləşdirilə bilməz.
- camp-010/013 mətnləri başqa məhsula aiddir; camp-018-də mətn faylları ümumiyyətlə yoxdur.
- Hərəkət: heç nə silinmədi, aktivləşdirilmədi. Məhsul səhifəsi indi `noindex` ilə "tapılmadı" göstərir.

## 4. camp-001 (1:1 qaydası)
- ASIN `B0BQRKM4SC`: model 2176906 (Coleman Bedrock 2), marka Coleman, 2 nəfərlik, 3000 mm su sütunu, ~2,5–2,8 kq. Bir neçə kənar mağaza/Amazon-dan götürən saytlar eyni ASIN-i və eyni model nömrəsini göstərir.
- Tarixçə: 05.10.2026 commit 4c59dd1 köhnə `B0BS954M37` ASIN-ini bu ASIN-lə əvəz edib (Amazon yönləndirməsi, eyni model).
- Layihə qeydindəki `B0BS954M37` köhnədir. Amazon.de-də birbaşa yoxlama mümkün olmadı (sessiya girişi bloklayır) → zəhmət olmasa linki bir dəfə özünüz açıb yoxlayın: https://www.amazon.de/dp/B0BQRKM4SC
- Linklər dəyişdirilmədi.

## 5. camp-022 (Feandrea İt Yorğanı)
- Məhsul məlumatları (ASIN B09QPC39P4, başlıq, ölçü, material) artıq təsdiqlənmişdi; yeni məlumat uydurulmadı.
- Əlavə edildi: `data/content/camp-022.de.json` və `.en.json` (yalnız məhsulun təsdiqlənmiş sahələrindən).
- ŞƏKİL çatışmır: `assets/products/camp-022.webp` yoxdur. Mövcud `assets/pinterest/camp-022-pin.webp` KI səhnəsidir və Amazon məhsulunun real şəkli kimi təsdiqlənməyib, ona görə istifadə edilmədi. Sizin qərarınız: VPS-də orijinal fayl varsa onu repoya əlavə etmək.

## 6. SEO
- Məhsul səhifələri JavaScript ilə yüklənir; Google bunu render edir. Test: başlıq, açıqlama, canonical düzgün qurulur.
- Əlavə edildi: `Product` JSON-LD (qiymət və reytinqsiz), tapılmayan/qeyri-aktiv məhsul üçün `noindex, follow`.
- Sitemap 79 aktiv məhsulu ehtiva edir (103 URL). Boş kateqoriyalar noindex.
- Qalan məhdudiyyət: HTML mənbəyində məhsul mətni yoxdur (yalnız JS ilə). Tam həll üçün hər məhsula statik səhifə yaradılmalıdır; bu, ayrı işdir və Pinterest linklərini (`product.html?id=…`) saxlamaq şərti ilə mümkündür.

## 7. KI şəkil işarələməsi
- Hər məhsul şəklində "KI-Visualisierung" nişanı var (kartlarda və məhsul səhifəsində).
- Əlavə edildi: məhsul səhifəsində şəkil altında izahat ("KI-vizuallaşdırmadır, real məhsuldan fərqlənə bilər, orijinal şəkillər Amazon.de-də") – DE/EN; KI-izahat səhifəsində də eyni mətn.
- Açıq sual: şəkillərin hamısının KI olub-olmadığını mən təsdiqləyə bilmirəm; nişan hamısı üçün qoyulub (ehtiyatlı variant).

## 8. Backup
- `ddf-full-backup-2026-11-30.bundle` (124 MB) sizə göndərilir. Bərpa: `git clone ddf-full-backup-2026-11-30.bundle daily-deal-finder`.
- GitHub: branch `backup/main-2026-11-30`.

## Testlər
- Yeni `tests/test_site_quality.py`: 23 test, hamısı keçir.
- Bütün test dəsti: 130 test, yalnız yuxarıdakı 2 köhnə uğursuzluq.
- Pinterest faylları (`pinterest_content.json`, `assets/pinterest/`) dəyişməyib.
