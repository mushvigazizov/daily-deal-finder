const SUPPORTED_LANGUAGES = ["de", "en"];
// Zielmarkt ist Deutschland (amazon.de) – Standardsprache wie in products.js
const DEFAULT_LANGUAGE = "de";

function getLanguageFromUrl() {
  const params = new URLSearchParams(window.location.search);
  const lang = params.get("lang");

  if (SUPPORTED_LANGUAGES.includes(lang)) {
    return lang;
  }

  return null;
}

function getSavedLanguage() {
  let saved = null;

  try {
    saved = localStorage.getItem("ddf_language");
  } catch (error) {
    saved = null;
  }

  if (SUPPORTED_LANGUAGES.includes(saved)) {
    return saved;
  }

  return null;
}

function getFixedLanguage() {
  // Statische Seiten (z. B. /produkt/camp-001/) legen ihre Sprache selbst fest.
  const fixed = document.documentElement.dataset.langFixed;
  return SUPPORTED_LANGUAGES.includes(fixed) ? fixed : null;
}

function getCurrentLanguage() {
  return (
    getFixedLanguage() ||
    getLanguageFromUrl() ||
    getSavedLanguage() ||
    DEFAULT_LANGUAGE
  );
}

async function loadTranslations(language) {
  const response = await fetch(`/data/i18n/${language}.json`);

  if (!response.ok) {
    throw new Error(
      `Could not load translations for language: ${language}`
    );
  }

  return response.json();
}

function getNestedValue(object, path) {
  return path.split(".").reduce((value, key) => {
    if (value && Object.prototype.hasOwnProperty.call(value, key)) {
      return value[key];
    }

    return null;
  }, object);
}

function applyTranslations(translations) {
  document.querySelectorAll("[data-i18n]").forEach((element) => {
    const key = element.dataset.i18n;
    const translatedValue = getNestedValue(translations, key);

    if (typeof translatedValue === "string") {
      element.textContent = translatedValue;
    }
  });
}

// Seitentitel/Beschreibung je Sprache (nur Seiten mit data-meta-key, z. B. Startseite)
function applyPageMeta(translations, language) {
  const key = document.body && document.body.dataset.metaKey;
  const meta = key && translations.meta && translations.meta[key];

  if (!meta) return;

  document.title = meta.title;

  [
    ['meta[name="description"]', meta.description],
    ['meta[property="og:title"]', meta.title],
    ['meta[property="og:description"]', meta.description],
  ].forEach(([selector, value]) => {
    const element = document.querySelector(selector);
    if (element && value) element.setAttribute("content", value);
  });

  const canonical = document.querySelector('link[rel="canonical"]');
  if (canonical) {
    const base = `${window.location.origin}${window.location.pathname}`;
    canonical.href = language === "en" ? `${base}?lang=en` : base;
  }
}


function updateLanguageLinks(language) {
  document.querySelectorAll("[data-language]").forEach((link) => {
    if (link.dataset.static === "1") return; // statische Sprachlinks bleiben unverändert
    const linkLanguage = link.dataset.language;
    const url = new URL(window.location.href);

    url.searchParams.set("lang", linkLanguage);

    link.href = `${url.pathname}${url.search}${url.hash}`;

    link.classList.toggle(
      "active",
      linkLanguage === language
    );

    if (linkLanguage === language) {
      link.setAttribute("aria-current", "page");
    } else {
      link.removeAttribute("aria-current");
    }
  });
}

async function initializeI18n() {
  const language = getCurrentLanguage();

  try {
    const translations = await loadTranslations(language);

    applyTranslations(translations);
    applyPageMeta(translations, language);
    updateLanguageLinks(language);

    try {
      localStorage.setItem("ddf_language", language);
    } catch (error) {
      /* Speicher gesperrt – ignorieren */
    }
    document.documentElement.lang = language;
  } catch (error) {
    console.error("Translation initialization failed:", error);
  }
}

document.addEventListener("DOMContentLoaded", initializeI18n);
