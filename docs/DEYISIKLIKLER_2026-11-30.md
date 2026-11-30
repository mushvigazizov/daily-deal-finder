# Daily Deal Finder – Dəyişikliklər (30.11.2026)

Branch: `improve/site-audit-2026-11-30` (main-ə toxunulmayıb, canlı sayta deploy edilməyib)

## Ehtiyat nüsxə (Backup)
- GitHub branch: `backup/main-2026-11-30` (commit 90e7197)
- Tam bundle faylı: `ddf-full-backup-2026-11-30.bundle` (124 MB)
- Geri qaytarmaq üçün: main-i bu branch-a qaytarmaq kifayətdir.

## Toxunulmayanlar
- 84 məhsulun hamısı qalır; ID, ASIN, Amazon linkləri, şəkil və təsdiq sahələri dəyişməyib (testlə yoxlanıb).
- `data/pinterest_content.json`, `assets/pinterest/`, API açarları və giriş məlumatları dəyişməyib.
- Qiymət və reytinq göstərilmir.
- Yeni məhsul əlavə edilməyib, heç nə silinməyib.

## Texniki və məzmun düzəlişləri
- Almanca mətnlərdə umlaut səhvləri düzəldildi (fur → für və s.).
- Yanıltıcı "Test 2026" / "Review 2026" başlıq əlavələri çıxarıldı.
- 10 məhsulun kateqoriyası düzəldildi: camp-012/013/014/087 → camping, camp-057–061 → travel, camp-088 → fitness.
- Məhsul səhifəsində bütün məhsullar üçün sabit "Camping Auswahl" yazısı aradan qaldırıldı.
- Boş kateqoriyalar gizlədilir və `noindex` alır.

## Sürət və şəkillər
- 480 px kiçik şəkillər (`assets/products/thumbs/`, 87 fayl), tam şəkil ehtiyat kimi.
- Ana səhifə 84 əvəzinə təxminən 12 məhsul məzmunu yükləyir.
- Kateqoriya səhifəsi 24-lük hissələrlə və "Mehr laden" düyməsi ilə yüklənir.
- Skriptlər `defer`, yeni keş qaydaları (`_headers`).
- Şəkil tapılmasa `placeholder.svg` göstərilir.

## Dizayn və mobil görünüş
- Bütün səhifələrdə hamburger menyu (`js/nav.js`), eyni başlıq, "skip-link", fokus göstəricisi.
- Mobil başlıq hər səhifədə 65 px; footer mobildə tək sütun.
- Ana səhifədə 4 əvəzinə 12 məhsul (kateqoriyalar üzrə qarışıq).
- Kontrast yoxlaması: AA xətası yoxdur.
- 5 minimal səhifəyə tam şablon (viewport, başlıq, footer) verildi.

## SEO
- Standart dil almanca; `hreflang`, canonical, JSON-LD, Open Graph.
- `sitemap.xml` yenidən yaradıldı (103 URL), yalnız ictimai məhsullar.
- Ratgeber səhifələrində affiliate qeydi məzmundan əvvəl göstərilir.

## Affiliate yoxlaması
- `scripts/audit_affiliate_links.py`: təkrar ASIN yoxdur, hər ictimai məhsulun ASIN-i və linki `dailydealf038-21` etiketinə uyğundur.
- Qeyd: camp-001 üçün düzgün ASIN `B0BQRKM4SC`-dir (git tarixçəsində qəsdən dəyişdirilib); layihə qeydindəki `B0BS954M37` köhnədir. Amazon-da canlı yoxlama mümkün olmadı.

## Testlər
- Yeni: `tests/test_site_quality.py` (19 test, hamısı keçir).
- Köhnə 2 uğursuz test (`LOCKED IDENTITY GUARD`) dəyişikliklərdən əvvəl də var idi; məlumat vəziyyəti ilə bağlıdır, düzəldilməyib.

## Açıq məsələlər (sizin qərarınız)
- camp-022 yarımçıqdır (şəkil və məzmun faylı yoxdur).
- "KI-Visualisierung" nişanı real görünən şəkillərdə.
- 5 aktiv olmayan məhsul (camp-010/011/013/017/018) toxunulmadan qalıb.
- Merge və canlı deploy yalnız sizin icazənizlə.
