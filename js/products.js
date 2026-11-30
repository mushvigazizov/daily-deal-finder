/**
 * Daily Deal Finder — Products Engine
 * Config & Data loaded via fetch(). Affiliate link auto-generated.
 */

let CONFIG = {};
let PRODUCTS = [];

const SUPPORTED_PRODUCT_LANGUAGES = ["de", "en"];
const DEFAULT_PRODUCT_LANGUAGE = "de";

let UI_TRANSLATIONS = {};
let BASE_PRODUCTS = null;

const PLACEHOLDER_IMAGE = "/assets/placeholder.svg";


function escapeHtml(value) {
  return String(value === undefined || value === null ? "" : value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}


// Kart şəkilləri üçün kiçik versiya (assets/products/thumbs/<id>.webp).
// Thumbnail yoxdursa, img "error" hadisəsi orijinal şəklə qayıdır.
function getThumbUrl(product) {
  const image = String((product && product.image) || "");
  const match = image.match(/^assets\/products\/([^/]+\.webp)$/);

  return match ? `/assets/products/thumbs/${match[1]}` : null;
}


function renderProductImage(product, { eager = false, hideCardOnFail = false } = {}) {
  const full = product.image ? `/${product.image}` : PLACEHOLDER_IMAGE;
  const thumb = getThumbUrl(product);
  const alt = escapeHtml(product.alt_text || product.title);

  return `<img
    src="${thumb || full}"
    data-full="${full}"
    ${hideCardOnFail ? 'data-hide-card-on-fail="1"' : ''}
    alt="${alt}"
    width="480"
    height="720"
    decoding="async"
    ${eager ? 'fetchpriority="high"' : 'loading="lazy"'}
  >`;
}


// Şəkil xətası: 1) thumbnail -> orijinal, 2) orijinal -> placeholder
document.addEventListener(
  "error",
  event => {
    const img = event.target;

    if (!img || img.tagName !== "IMG" || !img.dataset.full) return;

    if (img.dataset.fallbackStep === "placeholder") return;

    if (img.dataset.fallbackStep !== "full" && img.src.indexOf(img.dataset.full) === -1) {
      img.dataset.fallbackStep = "full";
      img.src = img.dataset.full;
      return;
    }

    img.dataset.fallbackStep = "placeholder";
    img.src = PLACEHOLDER_IMAGE;

    // Startseite: Produkte ohne Bild nicht prominent zeigen (bleiben in der Kategorie sichtbar)
    if (img.dataset.hideCardOnFail) {
      const card = img.closest(".product-card");
      if (card) card.hidden = true;
    }
  },
  true
);


async function loadUiTranslations() {
  const language = getProductLanguage();

  try {
    const response = await fetch(
      `/data/i18n/${language}.json`
    );

    if (!response.ok) {
      throw new Error(
        `UI translation request failed: ${response.status}`
      );
    }

    UI_TRANSLATIONS = await response.json();
  } catch (error) {
    console.warn("UI translations load failed", error);
    UI_TRANSLATIONS = {};
  }

  return UI_TRANSLATIONS;
}


function translateUi(key, fallback = "") {
  const value = key.split(".").reduce(
    (current, part) => {
      if (
        current &&
        Object.prototype.hasOwnProperty.call(current, part)
      ) {
        return current[part];
      }

      return null;
    },
    UI_TRANSLATIONS
  );

  return typeof value === "string" ? value : fallback;
}


function getProductLanguage() {
  const params = new URLSearchParams(window.location.search);
  const urlLanguage = params.get("lang");

  if (SUPPORTED_PRODUCT_LANGUAGES.includes(urlLanguage)) {
    return urlLanguage;
  }

  let savedLanguage = null;

  try {
    savedLanguage = localStorage.getItem("ddf_language");
  } catch (error) {
    savedLanguage = null;
  }

  if (SUPPORTED_PRODUCT_LANGUAGES.includes(savedLanguage)) {
    return savedLanguage;
  }

  return DEFAULT_PRODUCT_LANGUAGE;
}


function buildLocalizedUrl(path, extraParams = {}) {
  const url = new URL(path, window.location.origin);
  const language = getProductLanguage();

  url.searchParams.set("lang", language);

  Object.entries(extraParams).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.set(key, value);
    }
  });

  return `${url.pathname}${url.search}`;
}


function buildProductUrl(productId) {
  // Statische, suchmaschinenfreundliche Produktseite (alte Adresse product.html?id= bleibt erreichbar)
  const id = encodeURIComponent(productId);
  return getProductLanguage() === "en"
    ? `/en/product/${id}/`
    : `/produkt/${id}/`;
}


async function loadConfig() {
  try {
    CONFIG = await fetch("/data/config.json").then(response => {
      if (!response.ok) {
        throw new Error(`Config request failed: ${response.status}`);
      }

      return response.json();
    });

    document.documentElement.lang = getProductLanguage();
  } catch (error) {
    console.warn("Config load failed", error);
    document.documentElement.lang = getProductLanguage();
  }
}


async function fetchLocalizedProductContent(productId, language) {
  const response = await fetch(
    `/data/content/${encodeURIComponent(productId)}.${language}.json`
  );

  if (!response.ok) {
    throw new Error(
      `Localized content request failed: ${productId}.${language}`
    );
  }

  return response.json();
}


function mergeProductContent(product, localizedContent) {
  if (!localizedContent || typeof localizedContent !== "object") {
    return product;
  }

  return {
    ...product,
    ...localizedContent,
    id: product.id,
    language: localizedContent.language || getProductLanguage(),
    seo_description:
      localizedContent.meta_description ||
      product.seo_description ||
      product.short_description ||
      "",
  };
}


async function localizeProduct(product, language) {
  const fallbackLanguages = [
    language,
    DEFAULT_PRODUCT_LANGUAGE,
  ].filter(
    (item, index, values) =>
      SUPPORTED_PRODUCT_LANGUAGES.includes(item) &&
      values.indexOf(item) === index
  );

  for (const fallbackLanguage of fallbackLanguages) {
    try {
      const localizedContent =
        await fetchLocalizedProductContent(
          product.id,
          fallbackLanguage
        );

      return mergeProductContent(
        product,
        localizedContent
      );
    } catch (error) {
      console.warn(
        `Content fallback failed for ${product.id}.${fallbackLanguage}`,
        error
      );
    }
  }

  return {
    ...product,
    language: DEFAULT_PRODUCT_LANGUAGE,
  };
}


async function loadBaseProducts() {
  if (BASE_PRODUCTS) return BASE_PRODUCTS;

  const response = await fetch("/data/products.json");

  if (!response.ok) {
    throw new Error(
      `Products request failed: ${response.status}`
    );
  }

  const data = await response.json();
  BASE_PRODUCTS = data.products || [];

  return BASE_PRODUCTS;
}


// Performans: yalnız lazım olan məhsulların lokallaşdırılmış məzmunu yüklənir.
// `selectFn` verilməyibsə, bütün məhsullar yüklənir (köhnə davranış).
async function loadProducts(selectFn) {
  try {
    const baseProducts = await loadBaseProducts();
    const language = getProductLanguage();
    const selected =
      typeof selectFn === "function"
        ? selectFn(baseProducts)
        : baseProducts;

    PRODUCTS = await Promise.all(
      selected.map(product =>
        localizeProduct(product, language)
      )
    );

    try {
      localStorage.setItem("ddf_language", language);
    } catch (error) {
      /* Speicher gesperrt (z. B. privater Modus) – ignorieren */
    }
    document.documentElement.lang = language;

    return PRODUCTS;
  } catch (error) {
    console.warn("Products load failed", error);
    return [];
  }
}

function getVerifiedAmazonUrl(product) {
  if (!product || typeof product !== "object") return null;

  const asin = String(product.verified_asin || "").trim().toUpperCase();
  const verifiedUrl = String(product.verified_amazon_url || "").trim();
  const verificationStatus = String(
    product.verification_status || ""
  ).trim().toLowerCase();
  const linkType = String(
    product.amazon_link_type || ""
  ).trim().toLowerCase();

  const isValidAsin = /^[A-Z0-9]{10}$/.test(asin);
  const expectedUrl = `https://www.amazon.de/dp/${asin}`;

  const isVerified =
    product.identity_locked === true &&
    verificationStatus === "verified" &&
    linkType === "product" &&
    isValidAsin &&
    verifiedUrl === expectedUrl;

  if (!isVerified) return null;

  const tag = String(
    CONFIG.affiliate?.amazon_associate_tag || ""
  ).trim();

  return tag
    ? `${verifiedUrl}?tag=${encodeURIComponent(tag)}`
    : verifiedUrl;
}


function renderAmazonButton(product, className = "button") {
  const url = getVerifiedAmazonUrl(product);

  if (!url) return "";

  const label =
    product.button_text ||
    translateUi(
      "common.view_on_amazon",
      "View on Amazon"
    );

  return `
    <a
      href="${url}"
      target="_blank"
      rel="nofollow sponsored noopener"
      class="${className}"
    >${label}</a>
  `;
}

// ========== ANA SƏHİFƏ ==========

const HOME_PRODUCT_LIMIT = 12;


function getCategoryLabel(slug) {
  const key = String(slug || "").toLowerCase();

  return translateUi(`categories.${key}.title`, key);
}


function renderProductGrid(products, containerId) {
  const container = document.getElementById(containerId);
  const publicProducts = products.filter(
    product =>
      product.active !== false &&
      Boolean(getVerifiedAmazonUrl(product))
  );
  if (!container) return;

  if (!publicProducts.length) {
    container.innerHTML =
      `<p class="empty">${translateUi(
        "common.products_not_found",
        "Keine Produkte gefunden. Bald verfügbar!"
      )}</p>`;
    return;
  }

  container.innerHTML = publicProducts.map((p, index) => {
    const title = escapeHtml(p.title);
    const imgHtml = p.image
      ? renderProductImage(p, { eager: index < 2, hideCardOnFail: true })
      : `<div class="product-placeholder" aria-label="${title}">${title}</div>`;
    return `
    <article class="product-card">
      <a
          href="${getVerifiedAmazonUrl(p)}"
          target="_blank"
          rel="nofollow sponsored noopener"
          aria-label="${title}"
        >
          <div class="product-image-wrap">
      ${imgHtml}
      <span class="ai-visual-badge">${translateUi(
        "common.ai_visual",
        "AI Visual"
      )}</span>
    </div>
      </a>
      <div class="info">
        <span class="category-tag">${escapeHtml(getCategoryLabel(p.category))}</span>
        <h3>
            <a
              href="${getVerifiedAmazonUrl(p)}"
              target="_blank"
              rel="nofollow sponsored noopener"
            >${title}</a>
          </h3>
        <p>${escapeHtml(p.short_description || '')}</p>
        ${getVerifiedAmazonUrl(p) ? `
          ${renderAmazonButton(p)}
          <span class="ad-badge">${translateUi(
            "common.advertisement",
            "#Ad"
          )}</span>
        ` : `
          <span class="button disabled amazon-pending-button"
                aria-disabled="true"
                role="status">
            ${translateUi(
              "common.amazon_link_pending",
              "Amazon link under review"
            )}
          </span>
        `}
      </div>
    </article>
  `}).join('');
}


// Startseite: zuerst "featured", danach neueste Produkte reihum aus allen
// Kategorien (damit nicht nur eine Kategorie sichtbar ist).
function pickHomeProducts(baseProducts) {
  const publishable = baseProducts.filter(
    p => p.active !== false && Boolean(getVerifiedAmazonUrl(p))
  );
  const featured = publishable.filter(p => p.featured);
  const rest = publishable
    .filter(p => !p.featured)
    .sort((a, b) =>
      String(b.created_at || "").localeCompare(String(a.created_at || ""))
    );

  const groups = new Map();
  rest.forEach(p => {
    const key = p.category || "other";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(p);
  });

  const mixed = [];
  const queues = [...groups.values()];
  while (queues.some(queue => queue.length)) {
    queues.forEach(queue => {
      if (queue.length) mixed.push(queue.shift());
    });
  }

  return featured.concat(mixed).slice(0, HOME_PRODUCT_LIMIT);
}


// Kategorie-Kacheln: leere Kategorien ausblenden, sonst Anzahl anzeigen.
function updateCategoryCards(baseProducts) {
  const counts = {};
  baseProducts.forEach(p => {
    if (p.active === false || !getVerifiedAmazonUrl(p)) return;
    const key = String(p.category || "").toLowerCase();
    counts[key] = (counts[key] || 0) + 1;
  });

  document.querySelectorAll("[data-category-card]").forEach(card => {
    const key = card.dataset.categoryCard;
    const count = counts[key] || 0;

    if (!count) {
      card.hidden = true;
      return;
    }

    const label = card.querySelector(".category-count");
    if (label) {
      label.textContent =
        count === 1
          ? `1 ${translateUi("common.product_single", "Produkt")}`
          : `${count} ${translateUi("common.products_count", "Produkte")}`;
    }
  });
}


async function initHomePage() {
  await Promise.all([
    loadConfig(),
    loadUiTranslations(),
  ]);

  try {
    const baseProducts = await loadBaseProducts();
    updateCategoryCards(baseProducts);
  } catch (error) {
    console.warn("Category counts failed", error);
  }

  const products = await loadProducts(pickHomeProducts);
  renderProductGrid(products, 'product-grid');
}

// ========== MƏHSUL SƏHİFƏSİ ==========

function setMetaContent(selector, value) {
  const element = document.querySelector(selector);
  if (element && value) element.setAttribute("content", value);
}


function setRobotsNoindex() {
  let meta = document.querySelector('meta[name="robots"]');
  if (!meta) {
    meta = document.createElement('meta');
    meta.setAttribute('name', 'robots');
    document.head.appendChild(meta);
  }
  meta.setAttribute('content', 'noindex, follow');
}

// Strukturierte Daten (Product) – bewusst OHNE Preis, Bewertung oder Verfügbarkeit
function setProductJsonLd(product, productUrl, ogImage) {
  if (!getVerifiedAmazonUrl(product)) return;
  const old = document.getElementById('product-jsonld');
  if (old) old.remove();
  const data = {
    '@context': 'https://schema.org',
    '@type': 'Product',
    name: product.title,
    description: product.seo_description || product.short_description || '',
    sku: product.sku || product.id,
    image: ogImage,
    url: productUrl
  };
  if (product.brand) data.brand = { '@type': 'Brand', name: product.brand };
  const el = document.createElement('script');
  el.type = 'application/ld+json';
  el.id = 'product-jsonld';
  el.textContent = JSON.stringify(data);
  document.head.appendChild(el);
}

function renderProductPage(product) {
  if (!product || product.active === false) {
    document.getElementById('product-page').innerHTML =
      `<p>${translateUi("common.product_not_found", "Produkt nicht gefunden.")}</p>`;
    setRobotsNoindex();
    return;
  }

  const title = escapeHtml(product.title);
  // Kanonische Adresse = statische Produktseite (product.html?id= bleibt für Pinterest/alte Links erreichbar)
  const productUrl =
    "https://daily-deal-finder.com" +
    (getVerifiedAmazonUrl(product) ? buildProductUrl(product.id) : `/product.html?id=${encodeURIComponent(product.id)}`);

  // Meta update
  document.title = product.seo_title || product.title;
  const metaDesc = document.querySelector('meta[name="description"]');
  if (metaDesc) metaDesc.content = product.seo_description || product.short_description;
  const canonical = document.querySelector('link[rel="canonical"]');
  if (canonical) {
    canonical.href = productUrl;
  }

  // OG update
  const ogImage = product.image
    ? `https://daily-deal-finder.com/${product.image}`
    : 'https://daily-deal-finder.com/assets/logo.png';
  setMetaContent('meta[property="og:title"]', product.pinterest_title || product.title);
  setMetaContent('meta[property="og:description"]', product.pinterest_description || product.short_description);
  setMetaContent('meta[property="og:image"]', ogImage);
  setMetaContent('meta[property="og:url"]', productUrl);
  setMetaContent('meta[name="twitter:image"]', ogImage);
  setProductJsonLd(product, productUrl, ogImage);

  // Page render
  document.getElementById('product-page').innerHTML = `
    <div class="product-hero">
      <section class="product-media-panel">
        <div class="product-main-image-wrap">
          ${product.image ? `<img src="/${product.image}" data-full="/${product.image}" alt="${escapeHtml(product.alt_text || product.title)}" class="product-main-image" width="1024" height="1536" decoding="async" fetchpriority="high">` : `<div class="product-placeholder product-placeholder-large">${title}</div>`}
          <span class="ai-visual-badge ai-visual-badge-large">${translateUi("common.ai_visual", "AI Visual")}</span>
        </div>
        <p class="ai-visual-note">${translateUi("product.ai_visual_note", "Hinweis: Das Bild ist eine KI-Visualisierung und kann vom echten Produkt abweichen. Originalfotos und Details findest du auf Amazon.de.")}</p>
      </section>

      <section class="product-info-panel">
        <span class="product-kicker">${escapeHtml(product.category ? getCategoryLabel(product.category) : translateUi("common.recommended_product", "Empfohlenes Produkt"))}</span>
        <h1>${title}</h1>
        ${product.brand ? `<p class="product-brand">${translateUi("common.brand", "Marke")}: ${escapeHtml(product.brand)}</p>` : ''}

        <div class="product-description">
          <p>${escapeHtml(product.long_description || product.short_description || '')}</p>
        </div>

        ${product.features?.length ? `
        <ul class="features">
          ${product.features.map(f => `<li>${escapeHtml(f)}</li>`).join('')}
        </ul>` : ''}

        ${getVerifiedAmazonUrl(product) ? `
          <div class="product-trust-row">
            <div class="product-trust-item">${translateUi("product.trust_amazon", "Amazon.de")}</div>
            <div class="product-trust-item">${translateUi("product.trust_selection", "Sorgfältige Auswahl")}</div>
            <div class="product-trust-item">${translateUi("product.trust_affiliate", "Affiliate-Hinweis")}</div>
          </div>

          ${renderAmazonButton(product, "button cta")}

          <p class="price-note">${translateUi("product.price_note", "*Preise und Verfügbarkeit können sich ändern. Aktuellen Preis bitte direkt auf Amazon.de prüfen.")}</p>
          <p class="disclosure">${translateUi("product.affiliate_disclosure", "Als Amazon Associate verdienen wir an qualifizierten Käufen.")}</p>
        ` : `
          <span class="button disabled amazon-pending-button"
                aria-disabled="true"
                role="status">
            ${translateUi(
              "common.amazon_link_pending",
              "Amazon link under review"
            )}
          </span>
        `}
      </section>
    </div>
  `;
}

async function initProductPage() {
  await Promise.all([
    loadConfig(),
    loadUiTranslations(),
  ]);

  const id = new URLSearchParams(window.location.search).get('id');
  const products = await loadProducts(base => base.filter(p => p.id === id));
  const product = products.find(p => p.id === id);

  renderProductPage(product);
}
