#!/usr/bin/env python3
"""
Render the bilingual site into two indexable static trees.

    python3 tools/build_site.py

    src/**/*.html   ->   /**            Spanish  (default, market is Spain)
                    ->   /en/**         English

WHY THIS EXISTS
The site used to serve both languages from one URL and swap the text with
JavaScript. Google indexes what it is served, so only the default language
was ever indexable — Spanish keywords could not rank because there was no
Spanish document to rank. Two rendered trees fix that: each URL is one
language, in the HTML, with reciprocal hreflang.

WHY SPANISH SITS ON THE EXISTING SLUGS
GitHub Pages cannot issue 301s — only meta-refresh, which Google treats as
a weak signal. Moving Spanish to /es/ or to translated slugs would break
all 71 live URLs and force weak redirects for every one. Keeping the
existing paths means zero 404s and zero redirects, and the market being
targeted gets the URLs that already carry whatever equity exists. Slug
keywords are a far weaker signal than title, H1 and body — all of which
are Spanish now.

WHAT IT DOES PER PAGE
  · data-i18n        -> element text
  · data-i18n-html   -> element inner HTML
  · data-i18n-alt / -ph / -aria / -src -> the matching attribute
  · data-lang-block  -> keep this language's block, drop the other
  · <!--# … -->      -> a source-only comment (notes to whoever edits src/), dropped
  · every .js and .css reference gets ?v=<content hash of the file>, so a
    deploy is never hidden behind a browser's cached copy of the old script
  · <html lang>, <title>, <meta description>, og/twitter title+description
  · canonical -> itself;  hreflang es + en + x-default -> the pair
  · internal links rewritten so an English page links to English pages

SPANISH-ONLY PAGES (PART 47)
Pages under the prefixes in ES_ONLY (calorias/) are written
for the Spanish market and have no English counterpart: they are rendered
into the Spanish tree only, declare hreflang es + x-default (no en), and
appear once in the sitemap. Their title/description travel inside the
source as a `<!--# meta {...} -->` comment, written by their generator,
so neither page_meta.json nor the blog heuristics have to know them.

The i18n attributes are STRIPPED from the output. With the text baked in,
leaving them would let main.js re-translate the page on load from a stale
localStorage value and contradict the URL.
"""

import datetime
import html as htmllib
import json
import os
import re
import shutil
import subprocess
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pricing  # noqa: E402  (tools/pricing.json: prices and the dated offer)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
LANGS = ("es", "en")
DEFAULT = "es"                    # Spanish is the default tree, served at /
PREFIX = {"es": "", "en": "en/"}  # path prefix per tree
SITE = "https://getfotocal.com/"
TITLE_MAX = 60                    # beyond this Google truncates the snippet (PART 46: 60, not 62)

# Directories the builder owns and rewrites on every run. Anything else at
# the repo root (assets, css, js, CNAME, robots.txt …) is left alone.
OWNED = ["about", "account-deletion", "ai", "blog", "calculadoras", "calorias",
         "metodologia", "guias", "comparativa", "widget", "embed",            # seo-ranking, 2026-11
         "contact", "features", "privacy-policy", "subscription", "terms", "en",
         "coach-kal-ia"]
OWNED_FILES = ["index.html", "404.html"]

# Spanish-only sections: rendered once, hreflang es + x-default, no /en/ copy.
ES_ONLY = ()   # calculadoras/ (tools-seo) and calorias/ (lang-ux, 2026-11) are bilingual now; es-only blog posts still use ES_ONLY_MARK
# Per-page head meta carried inside the source: <!--# meta {"es": {"title": …, "desc": …}} -->
PAGE_META = re.compile(r'<!--#\s*meta\s*(\{.*?\})\s*-->', re.S)


ES_ONLY_MARK = "<!--# es-only -->"
_es_only_marked = {}


def es_only(rel):
    """Spanish-only: under an ES_ONLY prefix, or a page carrying the
    ES_ONLY_MARK comment (blog posts written for Spain with no English twin;
    tools/gen_blog.py emits it for posts whose JSON says "langs": ["es"])."""
    if ES_ONLY and rel.startswith(ES_ONLY):
        return True
    v = _es_only_marked.get(rel)
    if v is None:
        try:
            v = ES_ONLY_MARK in open(os.path.join(SRC, rel), encoding="utf-8").read()
        except OSError:
            v = False
        _es_only_marked[rel] = v
    return v


def langs_for(rel):
    return ("es",) if es_only(rel) else LANGS


# English pages that are rendered but kept out of Google (owner, 18 Dec 2026:
# Spain is the market; the 63 English dish pages were 71 % shared template
# and were holding back indexing). They stay online with noindex, follow;
# they leave the sitemap; their Spanish twins stop declaring hreflang="en".
# The English hub and the English calorie table are not affected.
def en_noindex(rel):
    return (rel.startswith("calorias/") and rel.count("/") == 2
            and rel not in ("calorias/index.html", "calorias/tabla-de-calorias/index.html"))


def sitemap_langs(rel):
    return ("es",) if en_noindex(rel) else langs_for(rel)


# ── dictionary ──────────────────────────────────────────────────────
def load_dict():
    """Pull the two language dictionaries straight out of the JS files, so
    the build can never drift from what the site actually ships."""
    import subprocess
    js = """
      global.window = {};
      require(process.argv[1]); require(process.argv[2]);
      process.stdout.write(JSON.stringify(window.FOTOCAL_I18N));
    """
    out = subprocess.run(
        ["node", "-e", js,
         os.path.join(ROOT, "assets/js/i18n.js"),
         os.path.join(ROOT, "assets/js/i18n-pages.js")],
        capture_output=True, text=True, check=True).stdout
    return json.loads(out)


# ── helpers ─────────────────────────────────────────────────────────
def esc_attr(s):
    return (str(s).replace("&", "&amp;").replace('"', "&quot;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def esc_text(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def rel_to_root(rel_path, lang):
    """How many ../ to climb from this page back to its own tree root."""
    depth = rel_path.count("/")
    return "../" * depth if depth else ""


# Pages whose English URL is not the Spanish path under /en/ (owner, 7 Dec
# 2026: the app opens exactly /coach-kal-ia/ and /en/coach-kal-ai/). The key
# is the source path, the value the path each language uses instead.
LOCALIZED_PATHS = {"coach-kal-ia/": {"en": "coach-kal-ai/"}}


def localize(path, lang):
    """A path from the site root (no prefix) as this language publishes it."""
    for src_p, alts in LOCALIZED_PATHS.items():
        if lang in alts and (path == src_p or path.startswith(src_p)):
            return alts[lang] + path[len(src_p):]
    return path


def page_url(rel_path, lang):
    """Absolute public URL for a source path in a given tree."""
    p = rel_path[:-len("index.html")] if rel_path.endswith("index.html") else rel_path
    return SITE + PREFIX[lang] + localize(p, lang)


# ── the element rewriters ───────────────────────────────────────────
# Deliberately regex over a DOM parser: the pages carry hand-written
# formatting and comments that a parse/serialise round-trip would reflow,
# which would make every diff unreviewable. The patterns below are anchored
# on the exact attribute, so they only touch what they are aimed at.

TAG_WITH_KEY = re.compile(
    r'<(?P<tag>[a-zA-Z0-9]+)(?P<attrs>[^>]*?\bdata-i18n(?P<kind>-html)?="(?P<key>[^"]+)"[^>]*?)>',
    re.S)


def strip_text_markers(attrs):
    """Strip ONLY the text markers (data-i18n / data-i18n-html) that
    render_text_nodes itself resolves. It used to strip every i18n
    attribute on the tag, which meant a pass could silently swallow a
    marker that belonged to a LATER pass — that is exactly how /en/
    shipped the Spanish hero: the alt pass stripped data-i18n-src before
    the src pass ran. The rule now: each pass strips what it resolved,
    nothing else, so an unresolved marker survives into the output where
    check_site.py can see it."""
    return re.sub(r'\s+data-i18n(?:-html)?="[^"]*"', "", attrs)


def render_text_nodes(src, dic, missing):
    """Replace the inner content of every data-i18n / data-i18n-html element
    with its translation, and drop the attribute."""
    out = []
    i = 0
    for m in TAG_WITH_KEY.finditer(src):
        tag, attrs, kind, key = m.group("tag"), m.group("attrs"), m.group("kind"), m.group("key")
        val = dic.get(key)
        if val is None:
            missing.add(key)
            continue
        # find this element's matching close tag, allowing nested same-name tags
        start_body = m.end()
        depth = 1
        pos = start_body
        pat = re.compile(r"</?%s\b" % re.escape(tag), re.I)
        while depth and pos < len(src):
            mm = pat.search(src, pos)
            if not mm:
                break
            depth += -1 if src[mm.start():mm.start() + 2] == "</" else 1
            pos = mm.end()
        if depth:
            missing.add(key + " (unclosed <%s>)" % tag)
            continue
        end_body = src.rindex("</", start_body, pos)
        body = esc_text(val) if kind is None else val
        out.append(src[i:m.start()])
        out.append("<%s%s>%s" % (tag, strip_text_markers(attrs), body))
        i = end_body
    out.append(src[i:])
    return "".join(out)


ATTR_MAP = {"alt": "alt", "ph": "placeholder", "aria": "aria-label", "src": "src"}

TAG_WITH_ATTR_MARKER = re.compile(
    r'<([a-zA-Z0-9]+)([^>]*?\bdata-i18n-(?:alt|ph|aria|src)="[^>]*?)>', re.S)
ATTR_MARKER = re.compile(r'\bdata-i18n-(alt|ph|aria|src)="([^"]+)"')


def render_attr_nodes(src, dic, missing):
    """data-i18n-alt / -ph / -aria / -src set the corresponding real
    attribute. -src is how a screenshot differs per language: the dict
    holds this page's source-relative path to each language's capture,
    and rewrite_links() then retargets it for the tree like any other
    src, so the /en/ page really ships the English screen.

    ONE pass resolves EVERY marker a tag carries, and strips exactly the
    markers it resolved. This used to be one pass per marker kind, and
    that shipped a broken /en/ twice — first the preload was wrong and
    the img right, then the img wrong and the preload right — because
    whichever pass touched the tag last decided which attributes were
    still there to resolve. A missing key leaves its marker in the
    output on purpose: check_site.py fails on surviving markers."""
    def rep(m):
        tag, attrs = m.group(1), m.group(2)
        for kind, key in ATTR_MARKER.findall(attrs):
            val = dic.get(key)
            if val is None:
                missing.add(key)
                continue
            # <link rel="preload"> addresses its resource with href, not
            # src — data-i18n-src must retarget THAT, or the page preloads
            # one language's image and renders the other, downloading both.
            tgt = "href" if kind == "src" and tag.lower() == "link" else ATTR_MAP[kind]
            # (?<!-) so the real target never matches the tail of a
            # data-i18n-* marker that is still sitting in the tag
            tpat = re.compile(r'(?<!-)\b%s="[^"]*"' % re.escape(tgt))
            if tpat.search(attrs):
                attrs = tpat.sub('%s="%s"' % (tgt, esc_attr(val)), attrs, count=1)
            else:
                attrs = attrs.rstrip() + ' %s="%s"' % (tgt, esc_attr(val))
            attrs = re.sub(r'\s+data-i18n-%s="%s"' % (kind, re.escape(key)),
                           "", attrs, count=1)
        # data-srcset="440,660": the screen crops exist at several widths,
        # named <name>-<w>-<lang>.webp so the language suffix stays last
        # (check 9 keys on it). src becomes the smallest candidate; the
        # browser picks by its own pixel density from srcset, so a 2x
        # phone never downloads the 3x file.
        ms = re.search(r'\s+data-srcset="([^"]*)"', attrs)
        if ms:
            widths = [int(w) for w in ms.group(1).split(",") if w.strip()]
            # a <link rel="preload"> carries the same set as imagesrcset on href
            srcattr, setattr_ = ("href", "imagesrcset") if tag.lower() == "link" else ("src", "srcset")
            msrc = re.search(r'(?<!-)\b%s="([^"]*)"' % srcattr, attrs)
            base = msrc.group(1)
            cands = [(w, re.sub(r'-(es|en)\.webp$', r'-%d-\1.webp' % w, base)) for w in widths]
            attrs = attrs.replace(msrc.group(0), '%s="%s"' % (srcattr, cands[0][1]), 1)
            attrs = attrs.replace(ms.group(0), ' %s="%s"' % (setattr_, ", ".join("%s %dw" % (c, w) for w, c in cands)), 1)
        return "<%s%s>" % (tag, attrs)
    return TAG_WITH_ATTR_MARKER.sub(rep, src)


BLOCK_OPEN = re.compile(r'<(?P<tag>[a-zA-Z0-9]+)(?P<attrs>[^>]*?\bdata-lang-block="(?P<lang>[a-z]{2})"[^>]*?)>', re.S)


SOURCE_ONLY = re.compile(r'[ \t]*<!--#.*?-->[ \t]*\n?', re.S)


def render_lang_blocks(src, lang):
    """Keep this language's blocks (unwrapped of the marker + `hidden`),
    delete the other language's entirely."""
    while True:
        m = BLOCK_OPEN.search(src)
        if not m:
            return src
        tag, attrs, blang = m.group("tag"), m.group("attrs"), m.group("lang")
        start_body = m.end()
        depth, pos = 1, start_body
        pat = re.compile(r"</?%s\b" % re.escape(tag), re.I)
        while depth and pos < len(src):
            mm = pat.search(src, pos)
            if not mm:
                raise SystemExit("unclosed <%s data-lang-block>" % tag)
            depth += -1 if src[mm.start():mm.start() + 2] == "</" else 1
            pos = mm.end()
        # step past the closing tag's ">" — a deleted block used to leave
        # that character behind ("</a>>")
        pos = src.index(">", pos) + 1
        end_tag_start = src.rindex("</", start_body, pos)
        if blang == lang:
            # \s* not \s+, and a guard: this runs inside `while True`, so a
            # marker the strip failed to remove is an infinite loop, not a
            # rendering bug you notice. (It was: one missing space in an
            # attribute list hung the build.)
            clean = re.sub(r'\s*data-lang-block="[a-z]{2}"', "", attrs)
            if "data-lang-block" in clean:
                raise SystemExit("could not strip data-lang-block from <%s%s>" % (tag, attrs))
            clean = re.sub(r"\s+hidden\b", "", clean)
            src = (src[:m.start()] + "<%s%s>" % (tag, clean) +
                   src[start_body:end_tag_start] + src[end_tag_start:pos] + src[pos:])
        else:
            src = src[:m.start()] + src[pos:]


# Files both trees share. There is exactly one copy of each, at the site
# root, so a link to one must never pick up a language prefix.
SHARED_ROOTS = ("assets/", "css/", "js/", "CNAME", "robots.txt", "sitemap.xml",
                "site.webmanifest")

# Left alone entirely: other origins, page fragments, and non-http schemes.
EXTERNAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#|$)", re.I)


# ── cache stamps ──────────────────────────────────────────────────
# GitHub Pages serves every file with a ten-minute cache lifetime and the
# pages named their scripts and stylesheets with no version. So for ten
# minutes after a deploy a phone that already had the site open kept
# running the OLD layout.js against the NEW HTML, and a shipped fix looked
# like nothing had changed. Every script and stylesheet reference now
# carries ?v=<first 8 hex of the file's SHA-1>: a changed file is a new URL,
# an unchanged one keeps its URL, and the stamp is the same on every
# machine that builds the same bytes (the deploy renders too).
_STAMPS = {}
STAMPABLE = re.compile(r'\b(href|src)="([^"?#:]+\.(?:js|css))"')


def stamp_for(asset_rel):
    """asset_rel like 'assets/js/layout.js' (root-relative, no leading
    slash); the stamp of the file on disk, or None if there is no such file
    (the link checker reports that separately)."""
    if asset_rel not in _STAMPS:
        import hashlib
        path = os.path.join(ROOT, asset_rel)
        if not os.path.isfile(path):
            _STAMPS[asset_rel] = None
        else:
            with open(path, "rb") as f:
                _STAMPS[asset_rel] = hashlib.sha1(f.read()).hexdigest()[:8]
    return _STAMPS[asset_rel]


# ── bundles, inlined font CSS, pre-rendered chrome, AVIF pictures ──────
# (PART 48, 27-10-2026: Lighthouse measured 3–6 render-blocking stylesheets
# and 3 scripts per page, nav and footer built only by JS, and WebP-only
# screenshots. Each of these is fixed here, at build time, so the source
# pages and the generators stay as they are.)
DIST_DIR = os.path.join(ROOT, "assets", "dist")
FONTS_CSS = open(os.path.join(ROOT, "assets", "css", "fonts.css"), encoding="utf-8").read()
FONTS_CSS = re.sub(r"/\*.*?\*/", "", FONTS_CSS, flags=re.S)
FONTS_CSS = re.sub(r"\s+", " ", FONTS_CSS).strip()
PRELOAD_FONTS = ("fraunces-normal-latin.woff2", "instrument-sans-normal-latin.woff2")
CSS_LINK = re.compile(r'[ \t]*<link rel="stylesheet" href="((?:\.\./)*|/)assets/css/([a-z-]+)\.css">[ \t]*\n?')
JS_TAG = re.compile(r'[ \t]*<script src="((?:\.\./)*|/)assets/js/([a-z0-9-]+)\.js"((?:\s+[a-z-]+="[^"]*")*)></script>[ \t]*\n?')
JS_CORE = ("i18n", "layout", "main")


INLINE_CSS = {("site", "home")}


def bundle_html(src):
    """One minified stylesheet and one minified script per page, when the
    bundle exists in assets/dist/; fonts.css inlined; the two above-the-fold
    fonts preloaded; every external script deferred."""
    links = list(CSS_LINK.finditer(src))
    if links:
        prefix = links[0].group(1)
        names = [m.group(2) for m in links]
        combo = tuple(n for n in names if n != "fonts")
        bundle = "css-" + "-".join(combo) + ".css"
        head = ""
        if "fonts" in names:
            head += '  <link rel="preload" as="font" type="font/woff2" href="%sassets/fonts/%s" crossorigin>\n' % ("/", PRELOAD_FONTS[0])
            head += '  <link rel="preload" as="font" type="font/woff2" href="%sassets/fonts/%s" crossorigin>\n' % ("/", PRELOAD_FONTS[1])
            head += "  <style>%s</style>\n" % FONTS_CSS.replace("url(../fonts/", "url(/assets/fonts/")  # absolute: an inline <style> is not rewritten for /en/ (404s found 05-11-2026)
        if combo in INLINE_CSS and os.path.isfile(os.path.join(DIST_DIR, bundle)):
            # the home page: its stylesheet is used by no other page, so it
            # travels inside the HTML and nothing blocks the first paint
            # (PageSpeed "render-blocking requests", mobile LCP, 2026-11)
            css = open(os.path.join(DIST_DIR, bundle), encoding="utf-8").read()
            if "url(" in re.sub(r"url\((['\"]?)data:", "", css):
                raise SystemExit("inline stylesheet %s has a relative url(): make it absolute first" % bundle)
            head += "  <style>%s</style>\n" % css.replace("</", "<\\/")
        elif combo and os.path.isfile(os.path.join(DIST_DIR, bundle)):
            head += '  <link rel="stylesheet" href="%sassets/dist/%s">\n' % (prefix, bundle)
        else:
            head += "".join('  <link rel="stylesheet" href="%sassets/css/%s.css">\n' % (prefix, n) for n in combo)
        first = links[0].start()
        src = src[:first] + head + CSS_LINK.sub("", src[first:])
    tags = list(JS_TAG.finditer(src))
    if tags:
        prefix = tags[0].group(1)
        names = [m.group(2) for m in tags]
        core_ok = all(n in names for n in JS_CORE) and os.path.isfile(os.path.join(DIST_DIR, "js-core.js"))
        out, done_core = [], False
        for m in tags:
            n, attrs = m.group(2), m.group(3) or ""
            if core_ok and n in JS_CORE:
                if n == "layout":
                    out.append('<script src="%sassets/dist/js-core.js"%s defer></script>\n' % (prefix, attrs))
                continue
            if os.path.isfile(os.path.join(DIST_DIR, "js-%s.js" % n)):
                out.append('<script src="%sassets/dist/js-%s.js"%s defer></script>\n' % (prefix, n, attrs))
            else:
                out.append('<script src="%sassets/js/%s.js"%s defer></script>\n' % (prefix, n, attrs))
        first = tags[0].start()
        src = src[:first] + "".join(out) + JS_TAG.sub("", src[first:])
    return src


_CHROME = {}


def inject_chrome(src, lang):
    """Navigation and footer rendered into the HTML (tools/chrome/*.html, made
    by tools/render_chrome.mjs from the JS build). layout.js re-renders the
    same markup on load, so nothing moves; crawlers and no-JS visitors get the
    links without running anything."""
    if lang not in _CHROME:
        d = os.path.join(ROOT, "tools", "chrome")
        try:
            _CHROME[lang] = (open(os.path.join(d, "nav-%s.html" % lang), encoding="utf-8").read(),
                             open(os.path.join(d, "footer-%s.html" % lang), encoding="utf-8").read())
        except OSError:
            _CHROME[lang] = None
    c = _CHROME[lang]
    if not c:
        return src
    nav = c[0]
    # The switcher was captured on the home page; point it at THIS page's
    # counterparts, read from the hreflang alternates already in the head
    # (a Spanish-only page has no English alternate and goes to /en/).
    alts = dict(re.findall(r'<link rel="alternate" hreflang="(es|en)" href="%s([^"]*)">' % re.escape(SITE), src))
    # A twin kept out of Google (en_noindex) is not an hreflang alternate, but
    # the switcher still leads to it: <meta name="fc-twin-en"> carries the path.
    m = re.search(r'<meta name="fc-twin-en" content="/([^"]*)">', src)
    if m and "en" not in alts:
        alts["en"] = m.group(1)
    for l in ("es", "en"):
        target = "/" + alts[l] if l in alts else ("/en/" if l == "en" else "/")
        nav = re.sub(r'(class="lang-item" role="option" href=")[^"]*(" hreflang="%s")' % l, r'\g<1>%s\2' % target, nav, count=1)
        # the ES / EN pair in the phone menu (added 07-11-2026)
        nav = re.sub(r'(class="m-lang-item[^"]*"(?: aria-current="true")? href=")[^"]*(" hreflang="%s")' % l, r'\g<1>%s\2' % target, nav, count=1)
    src = src.replace('<div id="site-nav"></div>', '<div id="site-nav">%s</div>' % nav, 1)
    src = src.replace('<div id="site-footer"></div>', '<div id="site-footer">%s</div>' % c[1], 1)
    return src


PLAY_BARE = re.compile(r'href="(https://play\.google\.com/store/apps/details\?id=com\.fotokal\.app)"')


def tag_play_links(src, lang, rel):
    """Every Play Store link without its own UTM tags gets the page's section
    as utm_medium (home, features, blog, calculadoras, calorias…) and the page
    as utm_campaign, so Play Console's acquisition report shows which kind of
    page brings installs (seo-ranking, 2026-11). Links that already carry
    tags (the calculator and dish cards) keep theirs."""
    section = rel.split("/")[0] if "/" in rel else "home"
    page = rel[:-len("/index.html")].replace("/", "-") if rel.endswith("/index.html") else "home"
    tail = "&amp;utm_source=web&amp;utm_medium=%s&amp;utm_campaign=%s-%s" % (section, page, lang)
    return PLAY_BARE.sub(lambda m: 'href="%s%s"' % (m.group(1), tail), src)


IMG_TAG = re.compile(r"<img\b[^>]*>")
PRELOAD_IMG = re.compile(r'<link rel="preload" as="image"[^>]*>')


def wrap_pictures(src, lang, rel_path):
    """<picture> with an AVIF <source> around every WebP screenshot whose AVIF
    siblings all exist (tools/gen_avif.py); the hero preload switches to the
    AVIF set with type="image/avif" so a browser without AVIF ignores it."""
    page_dir = os.path.dirname(os.path.join(PREFIX[lang], rel_path))

    def fs(url):
        return os.path.join(ROOT, url.lstrip("/") if url.startswith("/") else os.path.normpath(os.path.join(page_dir, url)))

    def avif_set(srcset):
        parts = []
        for cand in srcset.split(","):
            cand = cand.strip()
            if not cand:
                continue
            u, _, d = cand.partition(" ")
            if not u.endswith(".webp") or not os.path.isfile(fs(u[:-5] + ".avif")):
                return None
            parts.append(u[:-5] + ".avif" + (" " + d if d else ""))
        return ", ".join(parts)

    def img(m):
        tag = m.group(0)
        a = dict(re.findall(r'([a-zA-Z-]+)="([^"]*)"', tag))
        srcv = a.get("src", "")
        if not srcv.endswith(".webp"):
            return tag
        aset = avif_set(a.get("srcset") or srcv)
        if aset is None:
            return tag
        sizes = ' sizes="%s"' % a["sizes"] if a.get("sizes") else ""
        return '<picture><source type="image/avif" srcset="%s"%s>%s</picture>' % (aset, sizes, tag)

    def pre(m):
        tag = m.group(0)
        a = dict(re.findall(r'([a-zA-Z-]+)="([^"]*)"', tag))
        aset = avif_set(a.get("imagesrcset") or a.get("href", ""))
        if aset is None or not a.get("href", "").endswith(".webp"):
            return tag
        tag = tag.replace('href="%s"' % a["href"], 'href="%s"' % (a["href"][:-5] + ".avif"), 1)
        if a.get("imagesrcset"):
            tag = tag.replace('imagesrcset="%s"' % a["imagesrcset"], 'imagesrcset="%s"' % aset, 1)
        return tag.replace('<link rel="preload" as="image"', '<link rel="preload" as="image" type="image/avif"', 1)

    src = IMG_TAG.sub(img, src)
    return PRELOAD_IMG.sub(pre, src)


def stamp_assets(src, lang, rel_path):
    """Stamp every .js/.css reference the rendered page makes, wherever the
    file lives (assets/…, the legal pages' css/ and js/, …). Runs after
    rewrite_links, so a root-relative URL is already what the tree serves
    and a relative one resolves from the rendered page's own location."""
    page_dir = os.path.dirname(os.path.join(PREFIX[lang], rel_path))

    def rep(m):
        url = m.group(2)
        if url.startswith("/"):
            asset_rel = url.lstrip("/")
        else:
            asset_rel = os.path.normpath(os.path.join(page_dir, url)).replace(os.sep, "/")
        stamp = stamp_for(asset_rel)
        if stamp is None:
            return m.group(0)
        return '%s="%s?v=%s"' % (m.group(1), url, stamp)
    return STAMPABLE.sub(rep, src)


def rewrite_links(src, lang, rel_path):
    """Make every internal link resolve correctly from inside its own tree.

    The Spanish tree is the source tree moved nowhere, so its relative links
    already work and it is returned untouched.

    English is the interesting case. Pages are mirrored under /en/ but the
    assets are NOT — there is one copy at the root. So `../../assets/…`,
    which is right in /features/scan-food/, resolves to /en/assets/… from
    /en/features/scan-food/ and 404s. Every internal link is therefore
    resolved against the page's own directory and re-emitted root-absolute:
    shared files as /assets/…, pages as /en/….
    """
    if lang == DEFAULT:
        return src

    here = os.path.dirname(rel_path)            # e.g. "features/scan-food"

    def resolve(url):
        """url as written -> path from the site root, no leading slash."""
        if url.startswith("/"):
            return url.lstrip("/")
        p = os.path.normpath(os.path.join(here, url)).replace(os.sep, "/")
        if p == ".":
            return ""                            # "../" from a one-deep page = the root
        return p[2:] if p.startswith("./") else p

    def retarget(url):
        """One URL as written -> the URL this tree should use."""
        if EXTERNAL.match(url):
            return url
        # keep any ?query#fragment attached to the end
        cut = min([i for i in (url.find("?"), url.find("#")) if i != -1] or [len(url)])
        path, tail = url[:cut], url[cut:]
        root = resolve(path)
        if path.endswith("/") and root and not root.endswith("/"):
            root += "/"                          # normpath eats the trailing slash
        if root.startswith(SHARED_ROOTS) or root in SHARED_ROOTS:
            return "/%s%s" % (root, tail)
        # A Spanish-only page has no /en/ copy: link to the Spanish one
        # rather than to a 404.
        if root and es_only(root.rstrip("/") + "/index.html"):
            return "/%s%s" % (root, tail)
        return "/%s%s%s" % (PREFIX[lang], localize(root, lang), tail)

    src = re.sub(r'\b(href|src)="([^"]*)"',
                 lambda m: '%s="%s"' % (m.group(1), retarget(m.group(2))), src)

    # srcset needs its own pass: it is a comma-separated list of
    # "url descriptor" pairs, not a single URL. It also matters more than it
    # looks — the browser picks from srcset in preference to src, so one
    # unrewritten candidate breaks the image in the /en/ tree while src
    # still points at something perfectly valid.
    def rep_srcset(m):
        out = []
        for cand in m.group(1).split(","):
            cand = cand.strip()
            if not cand:
                continue
            bits = cand.split(None, 1)           # url, then any descriptor
            out.append(" ".join([retarget(bits[0])] + bits[1:]))
        return 'srcset="%s"' % ", ".join(out)

    # imagesrcset (on a preload link) is the same list under another name
    return re.sub(r'\b(?:image)?srcset="([^"]*)"', lambda m: rep_srcset(m).replace('srcset="', m.group(0)[:m.group(0).index('=')] + '="', 1), src)


HEAD_PATTERNS = [
    (re.compile(r"<title>.*?</title>", re.S),                       '<title>{title}</title>'),
    (re.compile(r'<meta name="description" content="[^"]*">'),      '<meta name="description" content="{desc}">'),
    (re.compile(r'<meta property="og:title" content="[^"]*">'),     '<meta property="og:title" content="{title}">'),
    (re.compile(r'<meta property="og:description" content="[^"]*">'), '<meta property="og:description" content="{desc}">'),
    (re.compile(r'<meta name="twitter:title" content="[^"]*">'),    '<meta name="twitter:title" content="{title}">'),
    (re.compile(r'<meta name="twitter:description" content="[^"]*">'), '<meta name="twitter:description" content="{desc}">'),
]


DESC_MAX = 155
TRIMMED = {}


def fit_desc(d, rel=None):
    """A meta description of at most DESC_MAX characters, cut where a reader
    would stop: at a sentence end, else at a clause (comma, semicolon,
    colon) closed with a full stop, else at a word with an ellipsis. Never
    mid-word (the old fallback was d[:158], which cut words in half)."""
    d = " ".join(d.split())
    if len(d) <= DESC_MAX:
        return d
    floor = 110
    cut = max(d.rfind(". ", 0, DESC_MAX), d.rfind("? ", 0, DESC_MAX), d.rfind("! ", 0, DESC_MAX))
    if cut >= floor:
        out = d[:cut + 1]
    else:
        cut = max(d.rfind(", ", 0, DESC_MAX - 1), d.rfind("; ", 0, DESC_MAX - 1), d.rfind(": ", 0, DESC_MAX - 1))
        if cut >= floor:
            out = d[:cut].rstrip(" ,;:") + "."
        else:
            cut = d.rfind(" ", 0, DESC_MAX - 1)
            out = d[:cut].rstrip(" ,;:.") + "…"
    if rel:
        TRIMMED[rel] = (d, out)
    return out


# No language redirect (seo-google-fixes, 2026-11). The first-visit redirect by
# browser language that lived here is gone: Google's testing tool was sent to
# the English twin of a Spanish page. assets/js/main.js now offers the other
# language in a small dismissible bar instead, and never moves the visitor.


# Structured-data dates carry a time and the Madrid offset for that day
# (Search Console: "datePublished without a time zone"). The sources keep the
# plain date, which the sitemap and the blog index read; the published JSON-LD
# gets 09:00 Europe/Madrid, so +01:00 in winter and +02:00 in summer.
_SCHEMA_DATE = re.compile(r'("(?:datePublished|dateModified|dateCreated)":\s*")(\d{4})-(\d{2})-(\d{2})(")')


def schema_dates(html):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    def stamp(m):
        t = datetime(int(m.group(2)), int(m.group(3)), int(m.group(4)), 9, 0, tzinfo=ZoneInfo("Europe/Madrid"))
        iso = t.strftime("%Y-%m-%dT%H:%M:%S%z")
        return m.group(1) + iso[:-2] + ":" + iso[-2:] + m.group(5)
    return _SCHEMA_DATE.sub(stamp, html)


def render_head(src, lang, rel_path, meta):
    meta = dict(meta, desc=fit_desc(meta["desc"], "%s:%s" % (lang, rel_path)))
    t, d = esc_attr(meta["title"]), esc_attr(meta["desc"])
    # <title> takes text, not an attribute value
    src = HEAD_PATTERNS[0][0].sub(lambda _: "<title>%s</title>" % esc_text(meta["title"]), src, count=1)
    for pat, tpl in HEAD_PATTERNS[1:]:
        if pat.search(src):
            src = pat.sub(lambda _: tpl.format(title=t, desc=d), src, count=1)

    src = re.sub(r'<html([^>]*?)\slang="[a-z]{2}"', lambda m: "<html%s lang=\"%s\"" % (m.group(1), lang), src, count=1)

    # og:locale tells a social preview which language it is looking at, and
    # pairs with hreflang for anything reading Open Graph rather than link
    # tags. Only a dozen pages carried it by hand, so add it where it is
    # missing rather than asking 142 files to remember.
    loc = "es_ES" if lang == "es" else "en_US"
    alt = "en_US" if lang == "es" else "es_ES"
    if 'property="og:locale"' in src:
        src = re.sub(r'<meta property="og:locale" content="[^"]*">',
                     '<meta property="og:locale" content="%s">' % loc, src)
        src = re.sub(r'<meta property="og:locale:alternate" content="[^"]*">',
                     '<meta property="og:locale:alternate" content="%s">' % alt, src)
    else:
        src = re.sub(r"(</title>)",
                     '\\1\n  <meta property="og:locale" content="%s">'
                     '\n  <meta property="og:locale:alternate" content="%s">' % (loc, alt),
                     src, count=1)

    # canonical + reciprocal hreflang. x-default points at Spanish: it is the
    # default tree, and it is what a visitor with no matching locale should get.
    self_url = page_url(rel_path, lang)
    # A redirect stub (meta refresh + noindex, from tools/gen_blog.py) keeps the
    # canonical it declares — the target, not itself — but the target must sit
    # in this tree: the English stub canonicalises to /en/blog/<target>/.
    if 'http-equiv="refresh"' in src:
        m = re.search(r'<link rel="canonical" href="https://getfotocal\.com/([^"]*)">', src)
        if m:
            src = src.replace(m.group(0), '<link rel="canonical" href="%s">' % page_url(m.group(1), lang), 1)
    else:
        src = re.sub(r'<link rel="canonical" href="[^"]*">',
                     '<link rel="canonical" href="%s">' % self_url, src, count=1)
    if es_only(rel_path) or en_noindex(rel_path):
        # No English copy exists, so none is declared: an hreflang="en" that
        # 404s is a Search Console error, not a hint.
        alts = ('<link rel="alternate" hreflang="es" href="%s">\n'
                '  <link rel="alternate" hreflang="x-default" href="%s">'
                % (page_url(rel_path, "es"), page_url(rel_path, "es")))
    else:
        alts = ('<link rel="alternate" hreflang="es" href="%s">\n'
                '  <link rel="alternate" hreflang="en" href="%s">\n'
                '  <link rel="alternate" hreflang="x-default" href="%s">'
                % (page_url(rel_path, "es"), page_url(rel_path, "en"), page_url(rel_path, "es")))
    src = re.sub(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*">\s*'
                 r'(?:<link rel="alternate" hreflang="[^"]*" href="[^"]*">\s*)*',
                 alts + "\n  ", src, count=1)
    src = re.sub(r'<meta property="og:url" content="[^"]*">',
                 '<meta property="og:url" content="%s">' % self_url, src, count=1)
    if lang == "es" and en_noindex(rel_path):
        src = re.sub(r'(<link rel="canonical"[^>]*>)', lambda m: m.group(1) + '\n  <meta name="fc-twin-en" content="/en/%s">' % localize(rel_path[:-len("index.html")], "en"), src, count=1)
    if lang == "en" and en_noindex(rel_path):
        robots = '<meta name="robots" content="noindex, follow">'
        if re.search(r'<meta name="robots" content="[^"]*">', src):
            src = re.sub(r'<meta name="robots" content="[^"]*">', robots, src, count=1)
        else:
            src = re.sub(r'(<meta name="viewport"[^>]*>)', lambda m: m.group(1) + "\n  " + robots, src, count=1)

    # The shared share card has the tagline burned into it, so there is one
    # per language. Only the shared card is swapped — the eight pages that
    # point og:image at their own artwork keep it, and that artwork carries
    # no words to be in the wrong language.
    if lang != DEFAULT:
        src = src.replace(SITE + "assets/og-image.png",
                          SITE + "assets/og-image-%s.png" % lang)
    # Per-page share card (tools/gen_og.mjs renders one per page and language
    # into assets/og/). Only the shared card is replaced; a page that points
    # at its own artwork keeps it.
    _pub = localize(rel_path, lang)          # gen_og names cards after the published path
    og_id = ("home" if _pub == "index.html" else _pub[:-len("/index.html")].replace("/", "-")) + "-" + lang
    og_file = "assets/og/%s.jpg" % og_id
    if os.path.isfile(os.path.join(ROOT, og_file)) and re.search(r'<meta property="og:image" content="%sassets/og-image(?:-%s)?\.png">' % (re.escape(SITE), lang), src):
        # ?v= is the card's own hash: a new card is a new URL, so Facebook,
        # WhatsApp and Instagram fetch it instead of serving their old copy
        og_url = SITE + og_file + "?v=" + file_hash(os.path.join(ROOT, og_file))
        alt = esc_attr(OG_ALTS.get(og_id) or "Fotocal")
        tags = ['<meta property="og:image" content="%s">' % og_url,
                '<meta property="og:image:width" content="1200">',
                '<meta property="og:image:height" content="630">',
                '<meta property="og:image:type" content="image/jpeg">',
                '<meta property="og:image:alt" content="%s">' % alt]
        sq = "assets/og/%s-square.jpg" % og_id
        if os.path.isfile(os.path.join(ROOT, sq)):
            # a second, square card for apps that crop to 1:1 (the first one stays the default)
            tags += ['<meta property="og:image" content="%s?v=%s">' % (SITE + sq, file_hash(os.path.join(ROOT, sq))),
                     '<meta property="og:image:width" content="1080">',
                     '<meta property="og:image:height" content="1080">',
                     '<meta property="og:image:type" content="image/jpeg">',
                     '<meta property="og:image:alt" content="%s">' % alt]
        src = re.sub(r'<meta property="og:image" content="[^"]*">(\s*<meta property="og:image:(?:width|height|type|alt)" content="[^"]*">)*',
                     lambda _: "\n  ".join(tags), src, count=1)
        src = re.sub(r'<meta name="twitter:image" content="[^"]*">(\s*<meta name="twitter:image:alt" content="[^"]*">)?',
                     lambda _: '<meta name="twitter:image" content="%s">\n  <meta name="twitter:image:alt" content="%s">' % (og_url, alt), src, count=1)
    other = "en" if lang == "es" else "es"
    if ('<meta property="og:locale:alternate"' not in src and '<meta property="og:locale"' in src
            and re.search(r'<link rel="alternate" hreflang="%s"' % other, src)):
        src = re.sub(r'(<meta property="og:locale" content="[^"]*">)',
                     lambda m: m.group(1) + '\n  <meta property="og:locale:alternate" content="%s">' % ("en_US" if other == "en" else "es_ES"), src, count=1)
    if '<meta property="og:site_name"' not in src and '<meta property="og:title"' in src:
        src = src.replace('<meta property="og:title"', '<meta property="og:site_name" content="Fotocal">\n  <meta property="og:title"', 1)
    # Referrer policy (site health, 7 Dec 2026): GitHub Pages cannot send the
    # header, so it goes in the HTML. Sends only the origin to other sites,
    # never the full path; same-site links keep the full referrer.
    if '<meta name="referrer"' not in src and '<meta name="viewport"' in src:
        src = re.sub(r'(<meta name="viewport"[^>]*>)', lambda m: m.group(1) + '\n  <meta name="referrer" content="strict-origin-when-cross-origin">', src, count=1)
    return src


_OG_ALTS_FILE = os.path.join(ROOT, "assets", "og", "alts.json")
OG_ALTS = json.load(open(_OG_ALTS_FILE, encoding="utf-8")) if os.path.isfile(_OG_ALTS_FILE) else {}


def file_hash(path):
    import hashlib
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:8]


# ── structured data ─────────────────────────────────────────────────
LD_BLOCK = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)
TOKEN = re.compile(r"\{\{i18n:([A-Za-z0-9._-]+)\}\}")
SITE_URL = re.compile(re.escape(SITE) + r"(?!en/)(?!assets/)([^\"']*)")


def plain(s):
    """Dictionary values may carry markup (an <em> in a heading). Schema.org
    wants the words, not the emphasis."""
    return htmllib.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def render_jsonld(src, lang, rel_path, dic, missing, article=None):
    """Localise the structured data along with the page.

    Schema.org markup is a machine-readable claim about what the visitor is
    looking at. Leaving it in English on a Spanish page is not a cosmetic
    slip: the FAQ blocks are eligible for rich results, and Google checks
    them against the visible copy. Four things happen here.

      {{i18n:key}}   ->  the dictionary value for this language
      getfotocal.com URLs naming a page  ->  this tree's copy of that page
      inLanguage     ->  the tree's language, added if it was missing
      BlogPosting headline/description   ->  the article's own, per language

    The JSON is parsed and re-emitted rather than patched with regexes,
    because a half-escaped string here is invalid structured data — an error
    that shows up in Search Console weeks later, not in the browser.
    """
    def token(s):
        def rep(m):
            v = dic.get(m.group(1))
            if v is None:
                missing.add(m.group(1))
                return m.group(0)
            return plain(v)
        return TOKEN.sub(rep, s)

    def retarget(s):
        if lang == DEFAULT:
            return s
        return SITE_URL.sub(lambda m: m.group(0) if (m.group(1) and es_only(m.group(1).split("?")[0].split("#")[0].rstrip("/") + "/index.html"))
                            else SITE + PREFIX[lang] + m.group(1), s)

    def walk(node):
        if isinstance(node, str):
            return retarget(token(node))
        if isinstance(node, list):
            return [walk(x) for x in node]
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items()}
        return node

    def one(m):
        try:
            data = json.loads(m.group(2))
        except ValueError:
            return m.group(0)                    # not ours to fix; leave it
        data = walk(data)
        if isinstance(data, dict):
            if data.get("@type") == "BlogPosting" and article:
                title, desc = article
                if title:
                    data["headline"] = title
                if desc:
                    data["description"] = desc
            data.setdefault("inLanguage", lang)
        body = json.dumps(data, ensure_ascii=False, indent=2)
        return m.group(1) + "\n" + body + "\n  " + m.group(3)

    return LD_BLOCK.sub(one, src)


def blog_meta(src, lang):
    """Blog articles keep their title and summary inside the document as
    data-lang-block pairs, so derive the head from those rather than
    duplicating them in page_meta.json."""
    t = re.search(r'<h1[^>]*data-lang-block="%s"[^>]*>(.*?)</h1>' % lang, src, re.S)
    d = re.search(r'<p[^>]*class="art-lead"[^>]*data-lang-block="%s"[^>]*>(.*?)</p>' % lang, src, re.S)
    if not d:
        d = re.search(r'data-lang-block="%s"[^>]*>([^<]{60,240})</p>' % lang, src, re.S)
    clean = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip()
    title = clean(t.group(1)) if t else None
    desc = clean(d.group(1)) if d else None
    return title, desc


# ── sitemap ─────────────────────────────────────────────────────────
# Tuning kept from the hand-written sitemap it replaces. Longest prefix wins.
WEIGHTS = [
    ("privacy-policy/", "yearly",  "0.5"),
    ("terms/",          "yearly",  "0.5"),
    ("account-deletion/", "yearly", "0.5"),
    ("about/",          "monthly", "0.6"),
    ("contact/",        "monthly", "0.6"),
    ("subscription/",   "monthly", "0.8"),
    ("features/",       "monthly", "0.9"),
    ("ai/",             "monthly", "0.9"),   # a feature page, just not under features/
    ("blog/",           "monthly", "0.7"),
    ("calorias/",       "monthly", "0.8"),   # PART 47: the Spanish dish pages
    ("calculadoras/",   "monthly", "0.8"),
    ("",                "monthly", "0.7"),
]


def sitemap_entry(path):
    """changefreq + priority for a root-relative page path."""
    if path == "":
        return "monthly", "1.0"
    if path == "blog/":
        return "weekly", "0.8"
    for prefix, freq, pri in WEIGHTS:
        if path.startswith(prefix):
            return freq, pri
    return "monthly", "0.7"


def page_lastmod(rel, raw):
    """When this page's content last changed, for <lastmod>.

    One date for the whole sitemap (what this replaced) tells Google nothing:
    every URL looked edited on every deploy, so the signal was ignored. Per
    page: the article's own modified date where it states one (blog posts,
    dish pages: article:modified_time; calculators: dateModified in their
    structured data), else the last commit that touched the source file,
    else today for a file not yet committed."""
    m = re.search(r'<meta property="article:modified_time" content="(\d{4}-\d{2}-\d{2})', raw)
    if not m:
        m = re.search(r'"dateModified":\s*"(\d{4}-\d{2}-\d{2})', raw)
    if m:
        return m.group(1)
    try:
        out = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%cs", "--", os.path.join("src", rel)],
                             capture_output=True, text=True, check=True).stdout.strip()
        if out:
            return out
    except (subprocess.CalledProcessError, OSError):
        pass
    return datetime.date.today().isoformat()


def write_sitemap(srcs, lastmod=None):
    """One <url> per page per language, each declaring both alternates.

    Both trees are listed: the whole point of the split is that Google can
    index Spanish AND English. The xhtml:link alternates inside each entry
    say the same thing as the <link rel="alternate"> tags in the documents —
    Google wants the pairing confirmed from at least one of the two, and
    giving it both costs nothing.

    404.html is skipped: it is noindex, and a sitemap is a list of pages you
    want indexed."""
    NS = "http://www.w3.org/1999/xhtml"
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
           '        xmlns:xhtml="%s">' % NS]
    count = 0
    for rel in srcs:
        # noindex pages are not asking to be ranked (404, and redirect stubs
        # for URLs whose feature left the app), so they are not listed
        raw = open(os.path.join(SRC, rel), encoding="utf-8").read()
        if rel == "404.html" or 'content="noindex' in raw:
            continue
        path = rel[:-len("index.html")] if rel.endswith("index.html") else rel
        freq, pri = sitemap_entry(path)
        langs = sitemap_langs(rel)
        lastmod = page_lastmod(rel, raw)
        for lang in langs:
            count += 1
            out.append("  <url>")
            out.append("    <loc>%s</loc>" % page_url(rel, lang))
            out.append("    <lastmod>%s</lastmod>" % lastmod)
            out.append("    <changefreq>%s</changefreq>" % freq)
            out.append("    <priority>%s</priority>" % pri)
            for alt in langs:
                out.append('    <xhtml:link rel="alternate" hreflang="%s" href="%s"/>'
                           % (alt, page_url(rel, alt)))
            out.append('    <xhtml:link rel="alternate" hreflang="x-default" href="%s"/>'
                       % page_url(rel, DEFAULT))
            out.append("  </url>")
    out.append("</urlset>")
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(out) + "\n")
    return count


def main():
    dic = load_dict()
    meta_all = json.load(open(os.path.join(ROOT, "tools", "page_meta.json"), encoding="utf-8"))

    srcs = []
    for base, _, files in os.walk(SRC):
        for f in files:
            if f.endswith(".html"):
                srcs.append(os.path.relpath(os.path.join(base, f), SRC).replace(os.sep, "/"))
    srcs.sort()

    # clear what we own, so a deleted source page cannot linger in the output
    for d in OWNED:
        p = os.path.join(ROOT, d)
        if os.path.isdir(p):
            shutil.rmtree(p)
    for f in OWNED_FILES:
        p = os.path.join(ROOT, f)
        if os.path.isfile(p):
            os.remove(p)

    missing = set()
    written = 0
    for rel in srcs:
        raw = open(os.path.join(SRC, rel), encoding="utf-8").read()
        inline_meta = PAGE_META.search(raw)
        inline_meta = json.loads(inline_meta.group(1)) if inline_meta else None
        for lang in langs_for(rel):
            s = SOURCE_ONLY.sub("", raw)
            s = render_lang_blocks(s, lang)
            s = render_text_nodes(s, dic[lang], missing)
            s = render_attr_nodes(s, dic[lang], missing)

            article = None
            if inline_meta:
                m = inline_meta[lang]
                # A blog post carrying an inline meta override still keeps its own
                # headline and lead in the Article structured data, per language.
                if rel.startswith("blog/"):
                    t, d = blog_meta(raw, lang)
                    if t and d:
                        article = (t, d)
            elif rel in meta_all:
                m = meta_all[rel][lang]
            else:
                t, d = blog_meta(raw, lang)
                article = (t, d)
                if not t or not d:
                    raise SystemExit("no %s title/summary derivable for %s" % (lang, rel))
                # The brand suffix is nice-to-have; the headline is not. Add it
                # only when it fits, rather than spending the last ten
                # characters of the snippet on a word already in the domain.
                # Spanish headlines run ~15% longer than the English, so a
                # fixed suffix truncated a third of the articles.
                suffix = " — Fotocal"
                m = {"title": t + suffix if len(t) + len(suffix) <= TITLE_MAX else t,
                     "desc": d}  # fit_desc() in render_head trims at a clause, never mid-word
            m = {k: (pricing.resolve(v, lang) if isinstance(v, str) else v) for k, v in m.items()}   # prices before the length fit
            s = pricing.resolve(s, lang)     # structural tokens, before the JSON-LD is parsed
            s = render_head(s, lang, rel, m)
            s = render_jsonld(s, lang, rel, dic[lang], missing, article)
            s = bundle_html(s)
            s = rewrite_links(s, lang, rel)
            s = stamp_assets(s, lang, rel)
            s = inject_chrome(s, lang)
            s = tag_play_links(s, lang, rel)
            s = wrap_pictures(s, lang, rel)
            s = pricing.resolve(s, lang)     # prices that arrived inside translated strings
            s = schema_dates(s)

            out = os.path.join(ROOT, PREFIX[lang], localize(rel, lang))
            os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
            open(out, "w", encoding="utf-8").write(s)
            written += 1

    if missing:
        print("MISSING KEYS:", file=sys.stderr)
        for k in sorted(missing):
            print("  " + k, file=sys.stderr)
        sys.exit(1)

    urls = write_sitemap(srcs)

    # llms.txt carries the prices too: built from its template, in English
    tpl = os.path.join(ROOT, "tools", "llms.src.txt")
    if os.path.exists(tpl):
        open(os.path.join(ROOT, "llms.txt"), "w", encoding="utf-8").write(pricing.resolve(open(tpl, encoding="utf-8").read(), "en"))

    print("%d source pages -> %d rendered (%s)" % (len(srcs), written, " + ".join(LANGS)))
    json.dump({k: v[1] for k, v in TRIMMED.items()}, open(os.path.join(ROOT, "tools", "seo", "trimmed-descriptions.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("sitemap.xml -> %d URLs" % urls)
    return srcs


if __name__ == "__main__":
    main()
