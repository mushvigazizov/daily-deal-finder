function getCategorySlug() {
  const params = new URLSearchParams(window.location.search);

  return (
    params.get("category") ||
    "camping"
  ).toLowerCase();
}


function productMatchesCategory(product, slug) {
  return (
    product.category || ""
  ).toLowerCase() === slug;
}


function getCategoryInfo(slug) {
  return {
    title: translateUi(
      `categories.${slug}.title`,
      translateUi(
        "category.default_title",
        "Category"
      )
    ),
    description: translateUi(
      `categories.${slug}.description`,
      translateUi(
        "category.default_description",
        "Explore practical product ideas selected for everyday use."
      )
    ),
  };
}


const CATEGORY_PAGE_SIZE = 24;


function categoryCardHtml(product, index) {
  // CATEGORY_VERIFIED_AMAZON_V4
  const amazonUrl = getVerifiedAmazonUrl(product);
  const title = escapeHtml(product.title);

  return `
      <article class="product-card">
        <a
          class="product-card-media-link"
          href="${buildProductUrl(product.id)}"
          aria-label="${title}"
        >
          <div class="product-image-wrap">
            ${renderProductImage(product, { eager: index < 2 })}
            <span class="ai-visual-badge">${translateUi(
              "common.ai_visual",
              "AI Visual"
            )}</span>
          </div>
        </a>

        <div class="product-card-body">
          <span class="category-tag">${escapeHtml(
            getCategoryLabel(product.category)
          )}</span>

          <h3>
            <a href="${buildProductUrl(product.id)}">${title}</a>
          </h3>

          <p>${escapeHtml(product.short_description || "")}</p>

          <div class="product-card-actions">
            ${
              amazonUrl
                ? `
                  ${renderAmazonButton(
                    product,
                    "button category-amazon-button"
                  )}
                  <span class="ad-badge">${translateUi(
                    "common.advertisement",
                    "#Ad"
                  )}</span>
                `
                : `
                  <span
                    class="button disabled amazon-pending-button"
                    aria-disabled="true"
                  >
                    ${translateUi(
                      "common.amazon_link_pending",
                      "Amazon link under review"
                    )}
                  </span>
                `
            }
          </div>
        </div>
      </article>
    `;
}


function renderCategoryProducts(products, grid, append = false, offset = 0) {
  const html = products
    .map((product, index) => categoryCardHtml(product, offset + index))
    .join("");

  if (append) {
    grid.insertAdjacentHTML("beforeend", html);
  } else {
    grid.innerHTML = html;
  }
}


function setCategorySeo(slug, info, hasProducts) {
  const language = getProductLanguage();
  const url =
    `https://daily-deal-finder.com/category.html?category=${encodeURIComponent(slug)}` +
    (language === "en" ? "&lang=en" : "");

  const canonical = document.querySelector('link[rel="canonical"]');
  if (canonical) {
    canonical.href = url;
  } else {
    const link = document.createElement("link");
    link.rel = "canonical";
    link.href = url;
    document.head.appendChild(link);
  }

  setMetaContent('meta[property="og:title"]', `${info.title} | Daily Deal Finder`);
  setMetaContent('meta[property="og:description"]', info.description);
  setMetaContent('meta[property="og:url"]', url);

  // Leere Kategorien nicht indexieren (dünner Inhalt)
  if (!hasProducts && !document.querySelector('meta[name="robots"]')) {
    const robots = document.createElement("meta");
    robots.name = "robots";
    robots.content = "noindex, follow";
    document.head.appendChild(robots);
  }
}


async function loadCategoryPage() {
  const slug = getCategorySlug();
  const grid = document.getElementById("product-grid");

  try {
    await Promise.all([
      loadConfig(),
      loadUiTranslations(),
    ]);

    const info = getCategoryInfo(slug);

    document.title =
      `${info.title} | Daily Deal Finder`;

    const metaDescription = document.querySelector(
      'meta[name="description"]'
    );

    if (metaDescription) {
      metaDescription.content = info.description;
    }

    const titleElement = document.getElementById(
      "category-title"
    );

    const descriptionElement = document.getElementById(
      "category-description"
    );

    if (titleElement) {
      titleElement.textContent = info.title;
    }

    if (descriptionElement) {
      descriptionElement.textContent = info.description;
    }

    const baseProducts = await loadBaseProducts();

    // Geprüfte Produkte zuerst, danach neueste zuerst
    const filtered = baseProducts
      .filter(product =>
        product.active !== false &&
        productMatchesCategory(product, slug)
      )
      .sort((a, b) => {
        const verifiedDiff =
          Number(Boolean(getVerifiedAmazonUrl(b))) -
          Number(Boolean(getVerifiedAmazonUrl(a)));

        return (
          verifiedDiff ||
          String(b.created_at || "").localeCompare(String(a.created_at || ""))
        );
      });

    setCategorySeo(slug, info, filtered.length > 0);

    if (!filtered.length) {
      grid.innerHTML = `
        <div class="empty-state">
          <h2>${translateUi(
            "category.coming_soon_title",
            "Recommendations for this category are coming soon."
          )}</h2>

          <p>${translateUi(
            "category.coming_soon_description",
            "We are preparing carefully selected product ideas for this category."
          )}</p>
        </div>
      `;

      return;
    }

    let shown = 0;
    const moreWrap = document.getElementById("load-more-wrap");
    const moreButton = document.getElementById("load-more");

    async function showNextPage(append) {
      const slice = filtered.slice(shown, shown + CATEGORY_PAGE_SIZE);
      const localized = await loadProducts(() => slice);

      renderCategoryProducts(localized, grid, append, shown);
      shown += slice.length;

      if (moreWrap) {
        moreWrap.hidden = shown >= filtered.length;
      }

      if (moreButton) {
        moreButton.textContent =
          `${translateUi("common.show_more", "Mehr anzeigen")} (${filtered.length - shown})`;
      }
    }

    if (moreButton) {
      moreButton.addEventListener("click", () => showNextPage(true));
    }

    await showNextPage(false);
  } catch (error) {
    console.error("Category page load failed", error);

    grid.innerHTML = `
      <div class="empty-state">
        <h2>${translateUi(
          "category.load_error_title",
          "Products could not be loaded."
        )}</h2>

        <p>${translateUi(
          "category.load_error_description",
          "Please try again later."
        )}</p>
      </div>
    `;
  }
}


loadCategoryPage();
