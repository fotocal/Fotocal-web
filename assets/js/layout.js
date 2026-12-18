/* ═══════════════════════════════════════════════════════════════
   FOTOCAL — shared layout: navbar + footer + screenshot slots
   ───────────────────────────────────────────────────────────────
   HOW THIS WORKS (read this before adding a new page)

   This is a no-build static site, so the nav and footer are defined
   ONCE here and injected by JS. A page only needs:

     <div id="site-nav"></div>          <- nav is injected here
     <main id="main"> ... </main>
     <div id="site-footer"></div>       <- footer is injected here

     <script src="assets/js/i18n.js"></script>
     <script src="assets/js/layout.js" data-page="home"></script>
     <script src="assets/js/main.js"></script>

   data-page marks the active nav item (home | features | blog |
   subscription | about). Use the SAME relative depth for the script
   src as the page's depth — BASE below is derived from this script's
   own URL, so nested pages (e.g. /features/weight-loss/) resolve all
   links correctly with no hard-coded absolute paths.

   WHY JS INCLUDE instead of duplicating markup in 8 files:
   the site already requires JS for the ES/EN toggle, so JS is a hard
   dependency regardless. One source of truth means a nav change is a
   one-file edit rather than an 8-file edit. Trade-off accepted: the
   nav is not in the initial HTML for crawlers, so every page ALSO
   carries real <a> links to key routes inside its own <main> content
   and in the page source, and each page has proper <title>/<meta>.
   ═══════════════════════════════════════════════════════════════ */
(function () {
  "use strict";

  document.documentElement.classList.remove("no-js");

  /* ── Resolve site base from this script's own src ──
     assets/js/layout.js  ->  strip 3 segments  ->  site root.
     Works on GitHub Pages (/Fotocal-web/) and at a domain root. */
  var me = document.currentScript ||
           (function () { var s = document.getElementsByTagName("script"); return s[s.length - 1]; })();
  var BASE = me.src.replace(/assets\/(?:js|dist)\/[^\/]*$/, "");
  var PAGE = me.getAttribute("data-page") || "";

  var PLAY_URL = "https://play.google.com/store/apps/details?id=com.fotokal.app";
  /* The four official Fotocal accounts. These are the only social links on
     the site; every one opens in a new tab. */
  var FB_URL     = "https://www.facebook.com/share/1HbMUZSBJ6/";
  var IG_URL     = "https://www.instagram.com/getfotocal";
  var YT_URL     = "https://youtube.com/@getfotocal";
  var TIKTOK_URL = "https://www.tiktok.com/@getfotocal.com";

  /* ── Language comes from the document, never from storage ──
     The site is two rendered trees: Spanish at the root, English under
     /en/. The page already knows which one it is — it says so in
     <html lang>. Reading a saved preference here instead would let a
     visitor who once picked English see an English nav bolted onto a
     Spanish page, and would contradict the URL Google indexed. */
  var LANG = (document.documentElement.lang === "en") ? "en" : "es";

  /* Two resolvers, and the difference matters:
       u()     page links  -> must stay inside this language's tree
       asset() files       -> shared by both trees, never prefixed
     Getting these the wrong way round is the one mistake that silently
     half-works: /en/assets/... 404s, and /features/ from an English page
     drops the reader back into Spanish. */
  var LPREFIX = (LANG === "en") ? "en/" : "";
  var u = function (p) { return BASE + LPREFIX + p; };
  var asset = function (p) { return BASE + p; };

  /* This page in the other language, from the hreflang alternates in the
     head; the home page of that language if there is no twin. */
  function twin(l) {
    var a = document.querySelector('link[rel="alternate"][hreflang="' + l + '"]');
    if (a) { try { return new URL(a.href).pathname; } catch (e) { /* old browser */ } }
    /* an English twin kept out of Google (noindex) is not an hreflang
       alternate, but the switcher still leads to it */
    var m = document.querySelector('meta[name="fc-twin-' + l + '"]');
    if (m) return m.getAttribute("content");
    return l === "en" ? "/en/" : "/";
  }

  var POPULAR = [
    ["calorias/tortilla-de-patatas/", "Calorías tortilla de patatas", "Calories in tortilla de patatas"],
    ["calorias/paella-valenciana/", "Calorías paella", "Calories in paella"],
    ["calorias/croquetas-de-jamon/", "Calorías croquetas", "Calories in croquetas"],
    ["calorias/gazpacho/", "Calorías gazpacho", "Calories in gazpacho"],
    ["calorias/lentejas-estofadas/", "Calorías lentejas", "Calories in lentils"],
    ["calorias/cocido-madrileno/", "Calorías cocido madrileño", "Calories in cocido madrileño"],
    ["calorias/churros-con-chocolate/", "Calorías churros con chocolate", "Calories in churros"],
    ["calorias/huevo-cocido/", "Calorías huevo cocido", "Calories in a boiled egg"],
    ["calorias/platano/", "Calorías plátano", "Calories in a banana"],
    ["calorias/pizza/", "Calorías pizza", "Calories in pizza"],
    ["calculadoras/calorias-diarias/", "Calculadora de calorías", "Calorie calculator"],
    ["calculadoras/deficit-calorico/", "Calculadora de déficit calórico", "Calorie deficit calculator"],
    ["calculadoras/imc/", "Calculadora de IMC", "BMI calculator"],
    ["calculadoras/proteinas/", "Calculadora de proteínas", "Protein calculator"]
  ];

  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  /* Plain text for a key, HTML-escaped and ready to concatenate.
     Falls back to English, then to empty — an empty label is still better
     than printing the key name at a visitor.

     Nothing re-translates this later: main.js used to sweep data-i18n
     elements after injection, which meant the bar laid out twice (once
     empty, once with text) for ~0.12 of CLS. Now the text is right the
     first time and no data-i18n attributes are emitted at all. */
  function t(key) {
    var D = window.FOTOCAL_I18N;
    if (!D) return "";
    var v = (D[LANG] && D[LANG][key]);
    if (v == null) v = (D.en && D.en[key]);
    return v == null ? "" : esc(v);
  }

  /* ── Nav model — single source of truth ──
     Two shapes:
       href only      -> plain link
       children only  -> ONE button that opens a panel; the chevron is
                         decoration inside it, never a target of its own

     Features used to be a third, "split" shape: the word was a link to
     the overview and a separate caret button opened the panel. On a phone
     the word is the big target, so a tap meant to open the list landed on
     a page nobody asked for. That shape is gone: the parent opens the
     list and never navigates, and "All features" — the first entry — is
     the one way to the overview. */
  var NAV = [
    { id: "home",         key: "nav.home",         href: u("") },
    { id: "features",     key: "nav.features",     children: [
        { key: "nav.allFeatures",  href: u("features/") },
        { key: "nav.scanFood",     href: u("features/scan-food/") },
        { key: "nav.scanBarcode",  href: u("features/scan-barcode/") },
        { key: "nav.voiceLogging", href: u("features/voice-logging/") },
        { key: "nav.coach",        href: u("ai/") }
      ] },
    { id: "blog",         key: "nav.blog",         href: u("blog/") },
    { id: "calculadoras", key: "nav.calcs",        href: u("calculadoras/") },
    { id: "subscription", key: "nav.subscription", href: u("subscription/") },
    { id: "about",        key: "nav.about",        children: [
        { key: "nav.aboutUs",   href: u("about/") },
        { key: "nav.contactUs", href: u("contact/") },
        { key: "nav.faq",       href: u("faq/") }
      ] }
  ];

  var CARET = '<svg class="nav-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>';

  var PLAY_SVG = '<svg viewBox="0 0 32 34" class="play-badge-icon" aria-hidden="true">' +
    '<path d="M2.6 1.2C1.9 1.9 1.5 3 1.5 4.4v25.2c0 1.4.4 2.5 1.1 3.2l.2.2 14.1-14.1v-.6L2.8 1l-.2.2z" fill="#00D7FE"/>' +
    '<path d="M21.6 21.6l-4.7-4.7v-.6l4.7-4.7.1.1 5.6 3.2c1.6.9 1.6 2.4 0 3.3l-5.6 3.2-.1.2z" fill="#FFCE00"/>' +
    '<path d="M21.7 21.5L16.9 16.7 2.6 31 2.6 31c.5.6 1.4.6 2.4.1l16.7-9.6" fill="#FF3A44"/>' +
    '<path d="M21.7 12.1L5 2.5C4 1.9 3.1 2 2.6 2.6l14.3 14.1 4.8-4.6z" fill="#00F076"/></svg>';

  /* ── Logo ──
     Rendered at 32 CSS px, so srcset offers the 32/64/96 renders and the
     browser takes the one matching the display. A single large PNG scaled
     down in the browser is both heavier and softer than a file made at the
     size it is shown at.

     The whole set is generated by tools/make_icons.py from one master —
     changing the logo is re-running that script, not editing files here. */
  function logoHTML(href) {
    return '<a class="nav-logo" href="' + href + '" aria-label="Fotocal — home">' +
      '<img class="logo-mark" src="' + asset("assets/img/logo-32.png") + '" ' +
        'srcset="' + asset("assets/img/logo-32.png") + ' 1x, ' +
                    asset("assets/img/logo-64.png") + ' 2x, ' +
                    asset("assets/img/logo-96.png") + ' 3x" ' +
        'alt="" width="32" height="32" decoding="async">' +
      '<span>Fotocal</span></a>';
  }

  /* ── Build navbar ── */
  function navHTML() {
    var desktop = "", mobile = "";

    NAV.forEach(function (item) {
      /* data-page marks the SECTION, not the page. On /features/scan-food/
         it is still "features", so it must NOT become aria-current="page" —
         that would claim the visitor is on the overview when they are not.
         The section gets a class here; the exact page is resolved from the
         real URL in markCurrent() after injection. */
      var sec  = item.id === PAGE ? " has-section" : "";

      if (!item.children) {
        desktop += '<li class="nav-item' + sec + '"><a class="nav-link" href="' + item.href +
                   '">' + t(item.key) + '</a></li>';
        mobile  += '<li class="m-item' + sec + '"><a class="m-link" href="' + item.href +
                   '">' + t(item.key) + '</a></li>';
        return;
      }

      var pid = "nav-panel-" + item.id;
      var mid = "m-panel-" + item.id;

      var links = item.children.map(function (c) {
        return '<li><a href="' + c.href + '">' + t(c.key) + '</a></li>';
      }).join("");

      desktop += '<li class="nav-item' + sec + '" data-dropdown>' +
        '<button class="nav-link" type="button" aria-expanded="false" aria-haspopup="true" ' +
          'aria-controls="' + pid + '">' +
          '<span>' + t(item.key) + '</span>' + CARET +
        '</button>' +
        '<ul class="nav-panel" id="' + pid + '">' + links + '</ul>' +
        '</li>';

      mobile += '<li class="m-item' + sec + '" data-dropdown>' +
        '<button class="m-link" type="button" aria-expanded="false" aria-haspopup="true" aria-controls="' + mid + '">' +
          '<span>' + t(item.key) + '</span>' + CARET +
        '</button>' +
        '<div class="m-panel" id="' + mid + '"><div class="m-panel-inner"><ul>' + links + '</ul></div></div>' +
        '</li>';
    });

    return '' +
      '<a class="skip-link" href="#main">' + t("nav.skip") + '</a>' +
      '<div class="nav-wrap" id="navWrap">' +
        '<nav class="container nav" aria-label="Main">' +
          logoHTML(u("")) +
          '<ul class="nav-links">' + desktop + '</ul>' +
          '<div class="nav-actions">' +
            '<button class="lang-toggle" id="langToggle" type="button" ' +
              'aria-label="Change language / Cambiar idioma">' +
              '<span class="lang-opt" data-lang="en">EN</span>' +
              '<span class="lang-sep">/</span>' +
              '<span class="lang-opt" data-lang="es">ES</span>' +
            '</button>' +
            /* Phones only: a small Google Play button next to the menu, so
               the app is one tap away without a banner (seo-ranking, 2026-11). */
            '<a class="nav-get" href="' + PLAY_URL + '" target="_blank" rel="noopener" aria-label="' + t("cta.free") + ' · Google Play">' +
              PLAY_SVG.replace('class="play-badge-icon"', 'class="nav-get-icon"') + '<span>App</span></a>' +
            '<button class="nav-burger" id="navBurger" type="button" aria-expanded="false" ' +
              'aria-controls="navMobile" aria-label="Menu">' +
              '<span></span><span></span><span></span>' +
            '</button>' +
          '</div>' +
        '</nav>' +
      '</div>' +
      '<div class="nav-mobile" id="navMobile">' +
        '<ul>' + mobile + '</ul>' +
        /* ES / EN in the phone menu too (07-11-2026: only the header pill
           had it, and it is easy to miss on a phone). The build points
           these at this page's twin, as it does the header switcher. */
        '<div class="m-lang" role="group" aria-label="Idioma / Language">' +
          '<a class="m-lang-item' + (LANG === "es" ? ' is-current" aria-current="true' : '') + '" href="' + twin("es") + '" hreflang="es" lang="es" data-lang="es">Español</a>' +
          '<a class="m-lang-item' + (LANG === "en" ? ' is-current" aria-current="true' : '') + '" href="' + twin("en") + '" hreflang="en" lang="en" data-lang="en">English</a>' +
        '</div>' +
        '<a class="play-badge" href="' + PLAY_URL + '" target="_blank" rel="noopener">' +
          PLAY_SVG +
          '<span class="play-badge-text"><small>' + t("cta.badgeTop") + '</small><strong>Google Play</strong></span>' +
        '</a>' +
      '</div>';
  }

  /* ── Build footer ── */
  function footerHTML() {
    var year = new Date().getFullYear();
    return '' +
      '<footer class="footer">' +
        '<div class="container footer-grid">' +
          '<div class="footer-brand">' +
            logoHTML(u("")) +
            '<p>' + t("footer.tag") + '</p>' +
            /* Solid brand glyphs so each platform is recognisable at 18px.
               rel="noopener noreferrer" on every one: noopener severs the
               window.opener link, noreferrer withholds the referrer. */
            '<div class="footer-social">' +
              '<a href="' + FB_URL + '" target="_blank" rel="noopener noreferrer" aria-label="Fotocal on Facebook">' +
                '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
                '<path d="M24 12.07C24 5.4 18.63 0 12 0S0 5.4 0 12.07C0 18.1 4.39 23.1 10.13 24v-8.44H7.08v-3.49h3.05V9.41c0-3.02 1.79-4.69 4.53-4.69 1.31 0 2.68.24 2.68.24v2.97h-1.51c-1.49 0-1.96.93-1.96 1.89v2.25h3.33l-.53 3.49h-2.8V24C19.61 23.1 24 18.1 24 12.07z"/></svg></a>' +
              '<a href="' + IG_URL + '" target="_blank" rel="noopener noreferrer" aria-label="Fotocal on Instagram">' +
                '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
                '<path d="M12 2.16c3.2 0 3.58.01 4.85.07 1.17.05 1.8.25 2.23.41.56.22.96.48 1.38.9.42.42.68.82.9 1.38.16.42.36 1.06.41 2.23.06 1.27.07 1.65.07 4.85s-.01 3.58-.07 4.85c-.05 1.17-.25 1.8-.41 2.23-.22.56-.48.96-.9 1.38-.42.42-.82.68-1.38.9-.42.16-1.06.36-2.23.41-1.27.06-1.65.07-4.85.07s-3.58-.01-4.85-.07c-1.17-.05-1.8-.25-2.23-.41-.56-.22-.96-.48-1.38-.9-.42-.42-.68-.82-.9-1.38-.16-.42-.36-1.06-.41-2.23-.06-1.27-.07-1.65-.07-4.85s.01-3.58.07-4.85c.05-1.17.25-1.8.41-2.23.22-.56.48-.96.9-1.38.42-.42.82-.68 1.38-.9.42-.16 1.06-.36 2.23-.41 1.27-.06 1.65-.07 4.85-.07zM12 0C8.74 0 8.33.01 7.05.07 5.78.13 4.9.33 4.14.63c-.79.3-1.46.72-2.13 1.38C1.35 2.68.93 3.35.63 4.14.33 4.9.13 5.78.07 7.05.01 8.33 0 8.74 0 12s.01 3.67.07 4.95c.06 1.27.26 2.15.56 2.91.3.79.72 1.46 1.38 2.13.67.66 1.34 1.08 2.13 1.38.76.3 1.64.5 2.91.56C8.33 23.99 8.74 24 12 24s3.67-.01 4.95-.07c1.27-.06 2.15-.26 2.91-.56.79-.3 1.46-.72 2.13-1.38.66-.67 1.08-1.34 1.38-2.13.3-.76.5-1.64.56-2.91.06-1.28.07-1.69.07-4.95s-.01-3.67-.07-4.95c-.06-1.27-.26-2.15-.56-2.91-.3-.79-.72-1.46-1.38-2.13C21.32 1.35 20.65.93 19.86.63 19.1.33 18.22.13 16.95.07 15.67.01 15.26 0 12 0zm0 5.84a6.16 6.16 0 100 12.32 6.16 6.16 0 000-12.32zM12 16a4 4 0 110-8 4 4 0 010 8zm7.85-10.4a1.44 1.44 0 11-2.88 0 1.44 1.44 0 012.88 0z"/></svg></a>' +
              '<a href="' + YT_URL + '" target="_blank" rel="noopener noreferrer" aria-label="Fotocal on YouTube">' +
                '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
                '<path d="M23.5 6.19a3.02 3.02 0 00-2.12-2.14C19.5 3.55 12 3.55 12 3.55s-7.5 0-9.38.5A3.02 3.02 0 00.5 6.19C0 8.07 0 12 0 12s0 3.93.5 5.81a3.02 3.02 0 002.12 2.14c1.88.5 9.38.5 9.38.5s7.5 0 9.38-.5a3.02 3.02 0 002.12-2.14C24 15.93 24 12 24 12s0-3.93-.5-5.81zM9.55 15.57V8.43L15.82 12l-6.27 3.57z"/></svg></a>' +
              '<a href="' + TIKTOK_URL + '" target="_blank" rel="noopener noreferrer" aria-label="Fotocal on TikTok">' +
                '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
                '<path d="M12.53.02C13.84 0 15.14.01 16.44 0c.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z"/></svg></a>' +
            '</div>' +
          '</div>' +
          '<div class="footer-col">' +
            '<p class="footer-h">' + t("footer.product") + '</p>' +
            '<a href="' + u("") + '">' + t("nav.home") + '</a>' +
            '<a href="' + u("subscription/") + '">' + t("nav.subscription") + '</a>' +
            '<a href="' + u("blog/") + '">' + t("nav.blog") + '</a>' +
            /* Dish pages and calculators: both languages since 2026-11. */
            '<a href="' + u("calorias/") + '">' + t("nav.dishes") + '</a>' +
            '<a href="' + u("calculadoras/") + '">' + t("nav.calcs") + '</a>' +
            '<a href="' + u("guias/") + '">' + t("footer.guides") + '</a>' +
            '<a href="' + u("comparativa/") + '">' + t("footer.compare") + '</a>' +
            '<a href="' + u("metodologia/") + '">' + t("footer.method") + '</a>' +
            '<a href="' + PLAY_URL + '" target="_blank" rel="noopener">Google Play</a>' +
          '</div>' +
          '<div class="footer-col">' +
            '<p class="footer-h">' + t("nav.features") + '</p>' +
            '<a href="' + u("features/") + '">' + t("nav.allFeatures") + '</a>' +
            '<a href="' + u("features/scan-food/") + '">' + t("nav.scanFood") + '</a>' +
            '<a href="' + u("features/scan-barcode/") + '">' + t("nav.scanBarcode") + '</a>' +
            '<a href="' + u("features/voice-logging/") + '">' + t("nav.voiceLogging") + '</a>' +
            '<a href="' + u("ai/") + '">' + t("nav.coach") + '</a>' +
          '</div>' +
          '<div class="footer-col">' +
            '<p class="footer-h">' + t("footer.company") + '</p>' +
            '<a href="' + u("about/") + '">' + t("nav.aboutUs") + '</a>' +
            '<a href="' + u("contact/") + '">' + t("nav.contactUs") + '</a>' +
            '<a href="' + u("colabora/") + '">' + t("footer.partners") + '</a>' +
            '<a href="' + u("faq/") + '">' + t("nav.faq") + '</a>' +
            '<a href="' + u(LANG === "en" ? "coach-kal-ai/" : "coach-kal-ia/") + '">' + t("footer.coachInfo") + '</a>' +
            '<a href="' + u("privacy-policy/") + '">' + t("footer.privacy") + '</a>' +
            '<a href="' + u("terms/") + '">' + t("footer.terms") + '</a>' +
            '<a href="' + u("account-deletion/") + '">' + t("footer.deletion") + '</a>' +
          '</div>' +
        '</div>' +
        /* "Popular": the ten most-searched dishes and four calculators, on
           every page, so each is one click from anywhere (seo-ranking, 2026-11). */
        '<div class="container footer-popular">' +
          '<p class="footer-h">' + t("footer.popular") + '</p>' +
          '<p class="footer-pop-links">' + POPULAR.map(function (x) {
            return '<a href="' + u(x[0]) + '">' + esc(LANG === "en" ? x[2] : x[1]) + '</a>';
          }).join("") + '</p>' +
        '</div>' +
        '<div class="container footer-bottom">' +
          '<p>&copy; ' + year + ' Fotocal &middot; <span>' + t("footer.rights") + '</span></p>' +
          '<p>' + t("footer.made") + '</p>' +
        '</div>' +
      '</footer>';
  }

  /* ── Sticky mobile app bar ──
     Keeps the Play Store one tap away at any scroll depth on a phone.
     Built here rather than per-page: it began as an inline block in
     index.html, so it existed on the homepage and nowhere else — open
     any feature page or article and the CTA was gone. */
  /* The note split at its separator, so phone widths can stack it.
     On a 360px phone with Android text scaling at 1.3x, the row cannot
     hold the icon, the wordmark, the whole Spanish note and an unsquashed
     button — ~386px of minimums against 344 available. The wordmark is
     what gives (the icon carries the brand, and the visitor is already on
     getfotocal.com): below 430px the CSS hides it and stacks the note's
     two halves in its place, so "5 dias de prueba" survives every font
     scale intact. Clipping it was the one unacceptable outcome — it is
     the most persuasive fact on the bar, and it clipped precisely for
     the people who enlarged their text because they need it enlarged. */
  function noteHTML() {
    var note = t("cta.stickyNote");
    var i = note.indexOf(" \u00b7 ");
    if (i < 0) return '<span class="fc-appbar-note">' + note + '</span>';
    return '<span class="fc-appbar-note">' +
      '<span class="fc-note-a">' + note.slice(0, i) + '</span>' +
      '<span class="fc-note-sep"> \u00b7 </span>' +
      '<span class="fc-note-b">' + note.slice(i + 3) + '</span></span>';
  }

  /* ── Bottom download bar: OFF, code kept ──
     Replaced (Sept 2026) by the header button below plus the repeated
     buttons in the page. Everything the bar needs — markup, hide-on-
     scroll, dismissal, the body padding — is still here and still
     tested; flip this flag to bring it back if installs drop. */
  var APPBAR_ENABLED = false;

  /* ═══════════ Top install bar (mobile) ═══════════
     A slim bar pinned above the header on phones, the way an app-install
     banner works: icon, one line, our button, an X. It replaces the
     header download pill. Dismissal is remembered in localStorage so it
     never comes back on any page; a browser that blocks storage just
     shows it again. It sits in normal flow above the sticky header (the
     header's sticky offset follows it via body.fc-topbar-on), so content
     starts below it and closing it leaves no gap. Mobile only: on a
     desktop there is no app to install on that device, and the hero's
     own button is on screen. One flag turns it off. */
  var TOPBAR_ENABLED = true;
  var TOPBAR_KEY = "fc_topbar_dismissed";

  function topbarDismissed() {
    try { return window.localStorage.getItem(TOPBAR_KEY) === "1"; } catch (e) { return false; }
  }
  function topbarHTML() {
    return '' +
      '<div class="fc-topbar" id="fcTopbar" role="region" aria-label="' + t("cta.get") + '">' +
        '<img class="fc-topbar-ico" src="' + asset("assets/img/logo-64.png") + '" width="32" height="32" alt="">' +
        '<p class="fc-topbar-txt"><strong>Fotocal</strong><span>' + t("bar.line") + '</span></p>' +
        '<a class="btn btn-cta btn-sm fc-topbar-cta" href="' + PLAY_URL + '" target="_blank" rel="noopener">' + t("cta.free") + '</a>' +
        '<button class="fc-topbar-x" type="button" aria-label="' + t("cta.dismiss") + '">' +
          '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>' +
        '</button>' +
      '</div>';
  }
  if (TOPBAR_ENABLED && !topbarDismissed() && !document.getElementById("fcTopbar")) {
    document.body.insertAdjacentHTML("afterbegin", topbarHTML());
    var topbar = document.getElementById("fcTopbar");
    topbar.querySelector(".fc-topbar-x").addEventListener("click", function () {
      topbar.parentNode.removeChild(topbar); topbar = null;
      document.body.classList.remove("fc-topbar-on");
      window.removeEventListener("scroll", topbarSchedule);
      try { window.localStorage.setItem(TOPBAR_KEY, "1"); } catch (e) { /* storage blocked: the bar simply returns next time */ }
    });
    /* Not at the top of the page: the hero's own button is on screen
       there. The bar slides in once the hero has scrolled past, and
       stays. rAF-throttled: one class toggle per frame at most. */
    var topbarHero = document.querySelector(".hero-x, .sp-hero, .sb-hero");
    var topbarOn = false, topbarQueued = false;
    function topbarThreshold() {
      if (!topbarHero) return 320;
      return topbarHero.getBoundingClientRect().bottom + window.pageYOffset - 72;
    }
    function topbarApply() {
      topbarQueued = false;
      if (!topbar) return;
      var want = window.pageYOffset > topbarThreshold();
      if (want !== topbarOn) {
        topbarOn = want;
        topbar.classList.toggle("is-on", want);
        document.body.classList.toggle("fc-topbar-on", want);
      }
    }
    function topbarSchedule() { if (!topbarQueued) { topbarQueued = true; window.requestAnimationFrame(topbarApply); } }
    window.addEventListener("scroll", topbarSchedule, { passive: true });
    window.addEventListener("resize", topbarSchedule);
    topbarApply();
  }

  function appbarHTML() {
    return '' +
      '<div class="fc-appbar" id="fcAppbar" hidden>' +
        '<div class="fc-appbar-inner">' +
          /* 40 CSS px here, so 64 is the 1x-ish fit and 96 covers 2x. */
          '<img class="fc-appbar-logo" src="' + asset("assets/img/logo-64.png") + '" ' +
            'srcset="' + asset("assets/img/logo-64.png") + ' 1x, ' +
                        asset("assets/img/logo-96.png") + ' 2x" ' +
            'width="40" height="40" alt="" aria-hidden="true" decoding="async">' +
          '<div class="fc-appbar-txt">' +
            '<strong>Fotocal</strong>' +
            noteHTML() +
          '</div>' +
          '<a class="fc-appbar-cta" href="' + PLAY_URL + '" target="_blank" rel="noopener noreferrer">' +
            t("cta.get") + '</a>' +
          '<button class="fc-appbar-x" id="fcAppbarX" type="button" ' +
            'aria-label="' + t("cta.dismiss") + '">&times;</button>' +
        '</div>' +
      '</div>';
  }

  /* ── Inject ── */
  var navMount = document.getElementById("site-nav");
  var footMount = document.getElementById("site-footer");
  /* The build inlines the navigation (tools/chrome/nav-<lang>.html, rendered
     by tools/render_chrome.mjs from this very function), so when it is
     already there it is kept: same markup, no second render, no reflow on
     the critical path. markCurrent() below still marks the page. The footer
     is re-rendered because it carries the year. */
  if (navMount && !navMount.firstElementChild) navMount.innerHTML = navHTML();
  if (footMount) footMount.innerHTML = footerHTML();

  /* The bar is appended rather than mounted in a placeholder, so pages do
     not need a new empty div each. It is position:fixed, so where it sits
     in the DOM does not affect layout. */
  if (APPBAR_ENABLED && !document.getElementById("fcAppbar")) {
    document.body.insertAdjacentHTML("beforeend", appbarHTML());
  }

  (function () {
    var bar = document.getElementById("fcAppbar");
    var x = document.getElementById("fcAppbarX");
    if (!bar || !x) return;
    /* Dismissal lasts the session, not forever — someone who closes it on
       the homepage should not lose the CTA for good, but nor should it
       reappear on every page of the same visit. */
    try { if (sessionStorage.getItem("fc-appbar-x")) return; } catch (e) {}

    /* Reserve exactly the bar's own height at the foot of the page.
       The CSS used to carry a hard-coded 78px, which any change to the
       bar's contents could silently invalidate — and did: at 320px the
       Spanish note wrapped to four lines and the bar grew to 152px, so it
       sat over the last 74px of every page. Measuring removes the guess.
       offsetHeight is read while the bar is laid out but still translated
       off-screen, so this costs one layout and never a visible jump. */
    var setHeight = function () {
      document.body.style.setProperty("--fc-appbar-h", bar.offsetHeight + "px");
    };

    /* ── Reveal once, then get out of the way ──
       The bar first appears after 520px of scroll, as before. From then on
       it follows reading direction: scrolling DOWN tucks it away
       (translateY, 200ms ease-out — see the CSS), scrolling UP brings it
       back, and near the top of the page it is always present. A permanent
       bar reads as visually heavy; one that returns exactly when the
       reader signals "I'm done going deeper" does the same selling with
       half the weight.

       The 10px streak threshold is jitter armour: a finger resting on the
       glass and iOS rubber-banding both produce small alternating deltas,
       and without the streak the bar would flicker. A direction change
       resets the streak, so only 10px of *sustained* movement flips it.
       The page's bottom padding stays reserved while the bar is tucked —
       releasing it would reflow the page on every flick of the thumb. */
    var THRESH = 10;
    var revealed = false, dismissed = false;
    var lastY = Math.max(0, window.scrollY), streak = 0;

    var onScroll = function () {
      if (dismissed) return;
      var y = Math.max(0, window.scrollY);   /* rubber-band clamps to 0 */

      if (!revealed) {
        lastY = y;
        if (y <= 520) return;
        revealed = true;
        bar.hidden = false;
        setHeight();
        /* Two frames: unhiding and adding .show in the same frame gives
           the browser no start state to animate from, so it would snap. */
        requestAnimationFrame(function () {
          requestAnimationFrame(function () {
            bar.classList.add("show");
            document.body.classList.add("fc-appbar-on");
          });
        });
        return;
      }

      var d = y - lastY;
      lastY = y;
      if (d === 0) return;
      if ((d > 0) !== (streak > 0)) streak = 0;
      streak += d;

      if (streak > THRESH && y > 520) {
        bar.classList.remove("show");
      } else if (streak < -THRESH || y <= 520) {
        bar.classList.add("show");
      }
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();   /* in case the page is restored mid-scroll */

    /* A rotation or a resize can change the bar's height — re-measure, but
       only while it is actually on screen. */
    window.addEventListener("resize", function () {
      if (!bar.hidden) setHeight();
    }, { passive: true });

    x.addEventListener("click", function () {
      dismissed = true;
      bar.classList.remove("show");
      document.body.classList.remove("fc-appbar-on");
      try { sessionStorage.setItem("fc-appbar-x", "1"); } catch (e) {}
      setTimeout(function () { bar.hidden = true; }, 220);
    });
  })();

  /* ── Header download button ──
     The hero carries its own large button, so the one in the header
     stays out of the way until the visitor has scrolled past the hero,
     then shows and stays (body.fc-cta-on; the CSS does the rest, on
     every width). Pages without a hero block get it after the first
     screen. rAF-throttled: one class toggle per frame at most. */
  var HEADER_CTA_ENABLED = false;   /* the header pill is gone; the top bar replaced it */
  if (HEADER_CTA_ENABLED) (function () {
    var hero = document.querySelector(".hero-x, .sp-hero, .sb-hero");
    var on = false, queued = false;
    function threshold() {
      if (!hero) return 320;
      return hero.getBoundingClientRect().bottom + window.pageYOffset - 72;
    }
    function apply() {
      queued = false;
      var want = window.pageYOffset > threshold();
      if (want !== on) { on = want; document.body.classList.toggle("fc-cta-on", on); }
    }
    function schedule() { if (!queued) { queued = true; window.requestAnimationFrame(apply); } }
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    apply();
  })();

  /* ── Logo: prefer the real PNG, fall back to inline SVG ── */
  (function () {
    document.querySelectorAll("[data-logo-img]").forEach(function (img) {
      var svg = img.parentNode.querySelector("[data-logo-fallback]");
      var probe = new Image();
      probe.onload = function () { img.hidden = false; if (svg) svg.remove(); };
      probe.onerror = function () { img.remove(); };
      probe.src = img.src;
    });
  })();

  /* ═══════════ "You are here" ═══════════
     Resolved from the real URL rather than from data-page, because
     data-page only names the section. Without this the open Features
     panel was five identical white rows with no way to tell which one you
     were already reading.

       exact URL match  -> aria-current="page"  (loud: accent + marker)
       section match    -> .has-section         (quiet: just weight)  */
  function normPath(p) {
    try { p = decodeURI(p); } catch (e) {}
    p = p.replace(/index\.html?$/i, "");
    /* Add the trailing slash to directory URLs only. "/404.html" is a file
       and must not become "/404.html/". */
    if (!/\.[a-z0-9]+$/i.test(p) && !/\/$/.test(p)) p += "/";
    return p;
  }

  function markCurrent() {
    var here = normPath(location.pathname);
    var nav = document.getElementById("site-nav");
    if (!nav) return;

    nav.querySelectorAll("a[href]").forEach(function (a) {
      if (a.classList.contains("nav-logo")) return;   /* the logo is not a nav item */
      /* Nor is the skip link, nor an in-page jump. "#main" resolves to the
         current pathname, so without this the skip link claimed to be the
         page you are on — announced to a screen reader as such, which is
         the one audience that link exists for. */
      var raw = a.getAttribute("href") || "";
      if (raw.charAt(0) === "#") return;
      var url;
      try { url = new URL(a.getAttribute("href"), location.href); } catch (e) { return; }
      if (url.origin !== location.origin) return;     /* Play Store, socials */
      if (normPath(url.pathname) !== here) return;

      a.setAttribute("aria-current", "page");

      /* Light up the parent item too, so a hit inside a closed panel is
         still visible from the collapsed bar. */
      var item = a.closest(".nav-item, .m-item");
      if (item) item.classList.add("has-section");

      /* And open the mobile accordion it lives in — arriving at the drawer
         already showing where you are beats making you hunt for it. */
      var mPanel = a.closest(".m-panel");
      if (mPanel) {
        var mItem = mPanel.closest(".m-item");
        if (mItem) {
          mItem.classList.add("open");
          var mBtn = mItem.querySelector("button");
          if (mBtn) mBtn.setAttribute("aria-expanded", "true");
        }
      }
    });
  }
  markCurrent();

  /* ═══════════ Dropdowns ═══════════
     DESKTOP: opens on hover, with intent delays (see HOVER_IN/HOVER_OUT).
     TOUCH:   hover never fires, so the caret button is the only way in.
     KEYBOARD: unaffected by either — ArrowDown/Up/Escape below.

     An earlier version of this file was click-only and carried a warning
     against adding hover, because a naive mouseenter fights the click
     handler: hover opens the panel, then the click that follows toggles it
     straight back shut. Two things make hover safe here:

       1. mouseenter OPENS (force = true); it never toggles. Only the
          button toggles, so the two cannot cancel each other out.
       2. It is gated on (hover: hover) and (pointer: fine), so a touch
          device — where a tap synthesises a mouseenter immediately before
          the click — never runs it at all.  */

  /* Tuned by hand: 90ms is short enough that a deliberate hover feels
     instant, long enough that a mouse crossing the bar does not trip it.
     260ms out is generous on purpose — closing early is far more annoying
     than closing late. */
  var HOVER_IN = 90;
  var HOVER_OUT = 260;
  var hoverCapable = window.matchMedia("(hover: hover) and (pointer: fine)");

  function closeAll(except) {
    document.querySelectorAll("[data-dropdown].open").forEach(function (d) {
      if (d === except) return;
      d.classList.remove("open");
      var b = d.querySelector("button");
      if (b) b.setAttribute("aria-expanded", "false");
    });
  }

  function toggle(item, force) {
    var btn = item.querySelector("button");
    var open = force != null ? force : !item.classList.contains("open");
    if (open) closeAll(item);
    item.classList.toggle("open", open);
    if (btn) btn.setAttribute("aria-expanded", String(open));
    return open;
  }

  /* Only the links INSIDE the disclosed panel are arrow-key targets. */
  function panelLinks(item) {
    return [].slice.call(item.querySelectorAll(".nav-panel a, .m-panel a"));
  }

  document.querySelectorAll("[data-dropdown]").forEach(function (item) {
    var btn = item.querySelector("button");
    if (!btn) return;

    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      toggle(item);
    });

    /* Keyboard: Down opens and moves into the panel; Esc closes.
       stopPropagation matters: without it this event also bubbles to the
       item-level handler below, which would see focus already on link[0]
       and advance to link[1] — silently skipping the first entry. */
    btn.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        e.stopPropagation();
        toggle(item, true);
        var first = panelLinks(item)[0];
        if (first) first.focus();
      } else if (e.key === "Escape") {
        toggle(item, false);
      }
    });

    item.addEventListener("keydown", function (e) {
      var links = panelLinks(item);
      var i = links.indexOf(document.activeElement);
      if (e.key === "Escape") {
        e.preventDefault();
        toggle(item, false);
        btn.focus();
      } else if (e.key === "ArrowDown" && i > -1) {
        e.preventDefault();
        (links[i + 1] || links[0]).focus();
      } else if (e.key === "ArrowUp" && i > -1) {
        e.preventDefault();
        if (i === 0) { btn.focus(); } else { links[i - 1].focus(); }
      }
    });

    /* Close when focus leaves the whole item (keyboard tab-out) — unless
       the pointer is still resting on it, in which case the menu is open
       on purpose and yanking it away would be the bug. */
    item.addEventListener("focusout", function () {
      setTimeout(function () {
        if (item.contains(document.activeElement)) return;
        if (item.matches(":hover")) return;
        toggle(item, false);
      }, 0);
    });

    /* ── Hover to open (fine pointers only) ──
       HOVER_IN is intent: without it, dragging the mouse across the bar on
       the way to something else pops every menu open in turn.
       HOVER_OUT is grace: the panel sits 8px below the label, so a pointer
       travelling into it is briefly over neither. The delay covers that
       crossing, and the re-check on expiry means an early mouseleave never
       closes a menu the pointer has already arrived in. */
    if (hoverCapable.matches && item.closest(".nav-links")) {
      var inT = 0, outT = 0;
      var clear = function () { clearTimeout(inT); clearTimeout(outT); };

      item.addEventListener("mouseenter", function () {
        if (!hoverCapable.matches) return;
        clear();
        inT = setTimeout(function () { toggle(item, true); }, HOVER_IN);
      });

      item.addEventListener("mouseleave", function () {
        if (!hoverCapable.matches) return;
        clear();
        outT = setTimeout(function () {
          /* Keep it open if the pointer came back, or if the keyboard is
             in there — closing under an focused link would strand focus. */
          if (item.matches(":hover")) return;
          if (item.contains(document.activeElement)) return;
          toggle(item, false);
        }, HOVER_OUT);
      });

      /* A click on a panel link navigates; kill any pending open so the
         menu does not flash back up during the page transition. */
      item.addEventListener("click", clear);
    }
  });

  document.addEventListener("click", function () { closeAll(); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeAll(); });

  /* ═══════════ Mobile drawer ═══════════ */
  var burger = document.getElementById("navBurger");
  var drawer = document.getElementById("navMobile");
  if (burger && drawer) {
    burger.addEventListener("click", function (e) {
      e.stopPropagation();
      var open = !drawer.classList.contains("open");
      drawer.classList.toggle("open", open);
      burger.setAttribute("aria-expanded", String(open));
      document.body.classList.toggle("nav-locked", open);
      if (!open) closeAll();
    });
    drawer.addEventListener("click", function (e) { e.stopPropagation(); });
    drawer.querySelectorAll("a").forEach(function (a) {
      a.addEventListener("click", function () {
        drawer.classList.remove("open");
        burger.setAttribute("aria-expanded", "false");
        document.body.classList.remove("nav-locked");
      });
    });
    /* Close the drawer if the viewport grows into desktop layout. */
    window.matchMedia("(min-width: 56.25em)").addEventListener("change", function (ev) {
      if (ev.matches) {
        drawer.classList.remove("open");
        burger.setAttribute("aria-expanded", "false");
        document.body.classList.remove("nav-locked");
      }
    });
  }

  /* ═══════════ Navbar scrolled state ═══════════ */
  var navWrap = document.getElementById("navWrap");
  var onScroll = function () {
    if (navWrap) navWrap.classList.toggle("scrolled", window.scrollY > 8);
  };
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* ═══════════ Screenshot slots ═══════════
     Every phone screen in the markup is a .screen-slot with data-src +
     data-label. We try to load data-src; if the real screenshot exists it
     replaces the placeholder, otherwise the labelled placeholder stays.
     => never a broken-image icon, and adding the PNG is the only step
        needed to go live with real screens. */
  var CAMERA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>';

  /* Slot labels live in the dictionary, so they exist in EN *and* ES.
     data-label is only a hard fallback if the key is ever missing. */
  function slotLabel(slot) {
    var D = window.FOTOCAL_I18N || {};
    var key = slot.getAttribute("data-label-key");
    var v = (D[LANG] && D[LANG][key]) || (D.en && D.en[key]);
    return v || slot.getAttribute("data-label") || "";
  }

  document.querySelectorAll(".screen-slot").forEach(function (slot) {
    var src = slot.getAttribute("data-src");
    var key = slot.getAttribute("data-label-key");
    var label = slotLabel(slot);

    /* Paint the placeholder immediately. */
    slot.innerHTML =
      '<div class="slot-icon">' + CAMERA + '</div>' +
      '<div class="slot-label">' + label + '</div>' +
      '<div class="slot-note">' + t("slot.pending") + '</div>' +
      '<div class="slot-path">' + (src || "").replace(BASE, "") + '</div>';

    if (!src) return;
    var img = new Image();
    img.onload = function () {
      var el = document.createElement("img");
      el.src = src;
      el.alt = label;
      /* Explicit intrinsic size: the frame is aspect-ratio locked, so this
         just keeps the browser from ever reflowing around the image. */
      el.setAttribute("width", slot.getAttribute("data-w") || "540");
      el.setAttribute("height", slot.getAttribute("data-h") || "1152");
      el.decoding = "async";
      if (slot.hasAttribute("data-eager")) {
        el.loading = "eager";
        el.setAttribute("fetchpriority", "high");
      } else {
        el.loading = "lazy";
        /* main.js fades lazy images in by adding .is-loaded, but it does
           its sweep once at boot — and this element is created later, from
           inside a probe callback. Without marking it here it would sit at
           opacity 0 forever, loaded but invisible. */
        el.addEventListener("load", function () { el.classList.add("is-loaded"); }, { once: true });
        el.addEventListener("error", function () { el.classList.add("is-loaded"); }, { once: true });
        if (el.complete) el.classList.add("is-loaded");
      }
      slot.replaceWith(el);
    };
    img.src = src;
  });
})();
