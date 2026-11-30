# Daily Deal Finder – 2-ci mərhələ: yekun hesabat (30.11.2026)

Branch: `improve/site-audit-2026-11-30` · Merge və canlı deploy EDİLMƏYİB.
Dəyişməyənlər (yoxlanıb, ilkin backup ilə müqayisədə): 84 məhsul, bütün ID-lər, ASIN-lər, Amazon linkləri, kimlik hash-ləri, Pinterest faylları (`pinterest_content.json`, `assets/pinterest/`, ledger, prompts), `config.json` və giriş məlumatları.

## Nəticə cədvəli
| № | Tapşırıq | Nəticə |
|---|----------|--------|
| 1 | Identity Registry-ni 84 məhsul üçün düzəltmək | Tamamlandı |
| 2 | Workflow-un ASIN/link/ID-ni avtomatik üzərinə yazmasını əngəllə | Tamamlandı |
| 3 | Yoxlama rejimi yalnız oxumaq | Tamamlandı |
| 4 | Köhnə layihə qeydlərini yeniləmək | Tamamlandı (təsdiqlənməmiş heç nə "təsdiqli" yazılmadı) |
| 5 | Statik SEO məhsul səhifələri (DE + EN) | Tamamlandı: 158 səhifə |
| 6 | Mövcud URL-lərin qorunması | Tamamlandı (yönləndirməyə ehtiyac olmadı) |
| 7 | camp-022 real şəkli | Heç bir yerdə tapılmadı |
| 8 | 5 təsdiqsiz məhsul qeyri-aktiv | Qeyri-aktiv qaldı |
| 9 | Pinterest avtomatlaşdırması | Toxunulmadı |
| 10 | Bütün testlər | 152 test, hamısı keçir |
| 11 | Replica Suite skill-ləri | replica-test, replica-design (əvvəl), replica-recon (əvvəl) |

## 1. Identity Registry
- Səbəb (əvvəlki hesabatdan): registr yalnız 19 məhsulu bilirdi.
- Yeni alət: `scripts/amazon/sync_registry_all.py` – registri `products.json`-dan sinxronlaşdırır; `products.json`-a heç vaxt yazmır; standart rejim "DRY RUN".
- Nəticə: 84 qeyd. 79 aktiv məhsul "locked" (hər birinin hash-i texniki olaraq yoxlanıb və uyğun gəlir). 5 qeyri-aktiv məhsul (camp-010, 011, 013, 017, 018) `needs_verification` kimi qeyd olunub, kilidsiz.
- camp-001 qeydi artıq məhsulla eynidir: `B0BQRKM4SC` (köhnə `B0BS954M37` şablondan çıxarıldı).
- Əvvəl uğursuz olan 2 test indi keçir (testlər dəyişdirilmədi, söndürülmədi).

## 2–3. Workflow qoruması
- `run_identity_workflow.py` standart olaraq YALNIZ oxuyur.
- `--write` tək başına kifayət deyil: məhsulları həqiqətən dəyişəcək yazma üçün əlavə olaraq `--confirm-write` (sizin açıq icazəniz) tələb olunur; yoxsa proqram "REFUSED" verir, fayla toxunmur, backup yaratmır.
- Mövcud ASIN, `verified_amazon_url`, `amazon_url` üzərinə yazmaq qadağandır ("GESCHÜTZT" xətası). İstisna yalnız konkret ID üçün `--confirm-write --allow-asin-change <ID>` ilə.
- Axtarış-linki yer tutucuları ("s?k=...") qorunmur, çünki real ASIN deyil.
- Yeni testlər: `tests/amazon/test_registry_protection.py` (8 test, yalnız müvəqqəti fayllarla işləyir; real data dəyişmir).

## 4. Layihə qeydləri
- Yeni sənəd: `docs/PROJEKTSTAND_2026-11-30.md` və Project-də `DDF_CURRENT_STATE_2026-11-30.md`. Köhnə 16.08. sənədi tarixi arxiv kimi saxlanıldı.
- Düzəlişlər: 84 məhsul (20 yox), camp-001 ASIN-i, registr vəziyyəti, yeni URL-lər, workflow qaydaları.
- Qeyd: Project təlimatındakı "camp-001: B0BS954M37" sətri köhnədir; onu siz özünüz yeniləyin (mən Project təlimatlarını dəyişə bilmirəm). `B0BQRKM4SC` Amazon-da bir dəfə sizin tərəfinizdən yoxlanmalıdır.

## 5. Statik məhsul səhifələri
- Generator: `scripts/build_product_pages.py` (yalnız standart Python; `--check` rejimi var).
- URL-lər: `/produkt/<id>/` (alman), `/en/product/<id>/` (ingilis). 79 aktiv məhsul × 2 dil = 158 səhifə.
- Hər səhifədə: öz `<title>` və meta təsvir, `canonical`, `hreflang` (de, en, x-default), Open Graph/Twitter, `Product` və `BreadcrumbList` JSON-LD, məzmun HTML-də (JavaScript olmadan oxunur), breadcrumb, oxşar məhsullara daxili linklər, KI-şəkil nişanı və izahatı, Amazon düyməsi (`rel="nofollow sponsored noopener"`, tag `dailydealf038-21`), affiliate qeydi.
- Qiymət, reytinq, `offers`, `aggregateRating` YOXDUR. (Google "offers yoxdur" xəbərdarlığı verə bilər; bu, uydurma məlumat verməkdən yaxşıdır.)
- Sitemap: 182 URL; hər məhsul üçün DE və EN, hreflang əlavələri ilə.
- Dil: statik səhifələrdə dil səhifənin özü ilə təyin olunur (`data-lang-fixed`), dil keçidləri real linklərdir.
- Mobil: başlıq 65 px, üfüqi sürüşmə yoxdur.
- Yeni məhsul əlavə edildikdə işlədin: `python3 scripts/build_product_pages.py && python3 scripts/generate_seo_files.py`. Bu addım olmayana qədər yeni məhsul `product.html?id=` ilə işləyir (VPS pipeline-ı bunu avtomatik çağırmır; mən VPS-ə toxunmadım).

## 6. Mövcud URL-lər
- `product.html?id=...` olduğu kimi işləyir (Pinterest pinləri və Ratgeber linkləri üçün); yönləndirmə qurulmadı ki, pinlər pozulmasın.
- Dublikatın qarşısı: bu səhifə `canonical` ilə statik səhifəyə istinad edir. Qeyri-aktiv/tapılmayan ID-lər `noindex` alır.
- Ana səhifə və kateqoriya kartlarındakı "ətraflı" linkləri statik səhifələrə yönəlir.

## 7. camp-022 şəkli
Axtarılan yerlər: iş qovluğu, bütün lokal və uzaq branch-lar (main, backup, feature/*, premium-*, chore/*), bütün Git tarixçəsi, backup bundle, `backups/`, fayl sistemi.
- `assets/products/camp-022.webp` heç vaxt Git-ə əlavə edilməyib. Yalnız `assets/pinterest/camp-022-pin.webp` (3 versiya, 06.09.2026) var; bu, KI-səhnədir, Amazon məhsulunun real şəkli kimi təsdiqlənməyib.
- Nəticə: təsdiqlənmiş real şəkil tapılmadı, KI-şəkil istifadə edilmədi. Səhifədə sadə yer tutucu göstərilir.
- Server (VPS) və ya sizin kompüteriniz mənim üçün əlçatmazdır. Şəkil orada varsa, `assets/products/camp-022.webp` kimi əlavə edin.
- Mövcud problem: Pinterest feed-i camp-022 üçün bu mövcud olmayan faylı göstərir (əvvəldən).

## 8. Qeyri-aktiv 5 məhsul
Qeyri-aktiv, səhifəsiz, sitemap-sız qaldı; registrdə "needs_verification". Aktivləşdirmək üçün Amazon başlığı, modeli və 1:1 yoxlaması lazımdır.

## 10. Testlər
- Tam dəst: 152 test, hamısı keçir (əvvəl 130 test, 2 uğursuz).
- Yeni: `test_registry_protection` (8), `test_static_product_pages` (10), `test_e2e_static_pages` (4 brauzer testi: bütün 158 səhifə mobil enində, 6 nümunə desktopda; JS xətası, 4xx/5xx, üfüqi sürüşmə, H1 sayı, Amazon linki + tag, dil keçidi, mobil menyu, köhnə URL-in canonical-ı), `test_site_quality` genişləndirildi (23).
- Heç bir test söndürülməyib və ya yumşaldılmayıb. Testlər real datanı dəyişməsin deyə surət üzərində işlədildi.
- Əvvəlki səhvdən dərs: köhnə identiklik testi (`--write`) real `products.json`-u dəyişə bilirdi; indi yeni qoruma bunu mümkünsüz edir.

## Açıq məsələlər (sizin qərarınız)
1. camp-022 üçün real məhsul şəkli.
2. Amazon-da `B0BQRKM4SC` linkini bir dəfə yoxlayın.
3. Project təlimatındakı köhnə camp-001 ASIN-ini yeniləyin.
4. Yeni məhsul əlavəsində səhifə generatorunu pipeline-a qoşmaq (VPS tərəfi).
5. Footer mətnləri bütün saytda hələ ingiliscədir (əvvəldən).
6. Deploy Preview yoxlandıqdan sonra merge/live üçün açıq icazə.
