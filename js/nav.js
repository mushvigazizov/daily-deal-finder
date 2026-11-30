/**
 * Daily Deal Finder — Handy-Menü (Hamburger)
 * Funktioniert auf allen Seiten mit <button class="menu-toggle"> und <nav class="menu">.
 * Ohne JavaScript bleibt das Menü auf dem Handy als Liste sichtbar (siehe header.css, Klasse .js).
 */
(function () {
  "use strict";

  document.documentElement.classList.add("js");

  function init() {
    var header = document.querySelector(".topbar, .site-header");
    var button = document.querySelector(".menu-toggle");
    var menu = document.getElementById("site-menu");

    if (!header || !button || !menu) return;

    function setOpen(open) {
      header.classList.toggle("menu-open", open);
      button.setAttribute("aria-expanded", open ? "true" : "false");
      button.setAttribute(
        "aria-label",
        open
          ? (document.documentElement.lang === "en" ? "Close menu" : "Menü schließen")
          : (document.documentElement.lang === "en" ? "Open menu" : "Menü öffnen")
      );
    }

    button.addEventListener("click", function () {
      setOpen(button.getAttribute("aria-expanded") !== "true");
    });

    menu.addEventListener("click", function (event) {
      if (event.target.closest("a")) setOpen(false);
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && button.getAttribute("aria-expanded") === "true") {
        setOpen(false);
        button.focus();
      }
    });

    window.addEventListener("resize", function () {
      if (window.innerWidth > 900) setOpen(false);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
