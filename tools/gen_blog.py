#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render every blog post and the blog index from ONE template.

    python3 tools/gen_blog.py            # writes src/blog/<slug>/index.html × N and src/blog/index.html
    python3 tools/build_site.py          # then renders both trees as usual

Source of truth: tools/blog/posts/<slug>.json — one file per post with the
slug, category, ISO date (optional "updated"), keywords and, per language,
the title, the one-line lead and the body HTML. The writing lives there and
only there; this script never edits it.

What the template decides, once, for all 54 pages:
  · reading time, from the word count of THAT language's body (200 wpm),
    never a typed number
  · dates in each language's own format; an "Updated" line only when the
    JSON carries an updated date later than the published one, and
    dateModified in the structured data follows the same rule
  · related posts: three from the same category, ranked by shared
    keywords and then by date, balanced so that no post is left with
    nobody linking to it
  · previous / next inside the post's series (tools/blog/series.json),
    never by date — date order means nothing to a reader arriving from
    a search; the ends of a series point at its hub, /blog/series/<id>/
  · one hub page per series, and a series section on the index
  · BlogPosting + BreadcrumbList structured data; the build localises
    headline, description and inLanguage per tree and rewrites hreflang
  · one quiet route into the app after the article, and the disclaimer

Both languages are emitted as data-lang-block pairs; tools/build_site.py
keeps one per tree, so the two trees are identical in structure by
construction."""
import glob, html, json, os, re, sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTS = os.path.join(ROOT, "tools", "blog", "posts")
SRC = os.path.join(ROOT, "src", "blog")
PLAY = "https://play.google.com/store/apps/details?id=com.fotokal.app"
WPM = 200

MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
MONTHS_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

def fmt_date(iso, lang):
    y, m, d = (int(x) for x in iso.split("-"))
    return "%s %d, %d" % (MONTHS_EN[m - 1], d, y) if lang == "en" else "%d de %s de %d" % (d, MONTHS_ES[m - 1], y)

def words(body_html):
    return len(re.sub(r"<[^>]+>", " ", body_html).split())

def minutes(body_html):
    return max(1, round(words(body_html) / WPM))

def esc(s):
    return html.escape(s, quote=True)

def strip_tags(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()

def kwset(p):
    return set(k.strip().lower() for k in (p.get("keywords") or "").split(",") if k.strip())

# ── load ──────────────────────────────────────────────────────────────
posts = [json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(POSTS, "*.json")))]
# «Datos de Fotocal» boxes: a post body may hold <!--datos:NAME-->, replaced
# here with the box computed from the app catalogue (tools/fotocal_data.py).
import fotocal_data
for _p in posts:
    for _l in ("es", "en"):
        if _l not in _p:                     # Spanish-only posts ("langs": ["es"])
            continue
        _p[_l]["body"] = re.sub(r"<!--datos:(\w+)-->", lambda m: fotocal_data.box(m.group(1), _l, "../../calorias/"), _p[_l]["body"])
        _p[_l]["body"] = re.sub(r"<!--shot:([\w-]+)-->", lambda m: fotocal_data.shot(m.group(1), _l), _p[_l]["body"])

# A post with "langs": ["es"] exists in the Spanish tree only (written for
# Spain: menús, tapas, prices in euros). The templates still read p["en"],
# so the Spanish copy stands in, the rendered page carries the es-only
# marker that tools/build_site.py reads to skip the English copy, and every
# card, hub item and prev/next link to it is wrapped in a Spanish-only
# block so the English tree never links to a page that is not there.
def es_only_post(p): return p.get("langs") == ["es"]
def lb_attr(p): return ' data-lang-block="es"' if es_only_post(p) else ""
for _p in posts:
    if es_only_post(_p) and "en" not in _p:
        _p["en"] = dict(_p["es"])
by_slug = {p["slug"]: p for p in posts}
by_date = sorted(posts, key=lambda p: (p["date"], p["slug"]))
for p in posts:
    assert re.match(r"\d{4}-\d{2}-\d{2}$", p["date"]), p["slug"]
    if p.get("updated"):
        assert p["updated"] >= p["date"], ("updated before published", p["slug"])

# ── series: the reading order; every live post sits in exactly one ────
SERIES = json.load(open(os.path.join(ROOT, "tools", "blog", "series.json"), encoding="utf-8"))
SERIES.pop("_comment", None)
series_of = {}
for sid, sr in SERIES.items():
    assert re.match(r"[a-z0-9-]+$", sid), sid
    for n, slug in enumerate(sr["posts"]):
        assert slug in by_slug, ("series names a missing post", sid, slug)
        assert slug not in series_of, ("post in two series", slug)
        assert by_slug[slug]["category"] == sr["category"], ("post category disagrees with its series", slug, sid)
        series_of[slug] = (sid, n)
missing = [p["slug"] for p in posts if p["slug"] not in series_of]
assert not missing, ("posts in no series", missing)

# ── related: same category, keyword overlap, then nearest date; balanced ──
TOPIC_CALC = {"calories": "calorias-diarias", "weightloss": "deficit-calorico", "nutrition": "proteinas", "eating": "calorias-diarias",
              "movement": "tmb", "mindset": "imc"}


def tools_block(p):
    """Two dish pages + one calculator under every post: the dishes the post
    mentions most (Spanish body), else the two most searched."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import gen_dishes as GD
    from calcs.content import CALCS
    body = re.sub(r"<[^>]+>", " ", p["es"]["body"]).lower()
    scored = sorted(((body.count(d["name"].lower()), d) for d in GD.DISHES if d.get("status") == "ready"), key=lambda x: -x[0])
    dishes = [d for c, d in scored if c > 0][:2]
    for slug in ("tortilla-de-patatas", "paella-valenciana"):
        if len(dishes) < 2 and all(x["slug"] != slug for x in dishes):
            dishes.append(next(d for d in GD.DISHES if d["slug"] == slug))
    calc = next(c for c in CALCS if c["slug"] == TOPIC_CALC.get(p.get("category"), "calorias-diarias"))
    out = []
    for lang, lab, cal in (("es", "Herramientas para este tema", "Calorías %s %s"), ("en", "Tools for this topic", "Calories in %s")):
        links = []
        for d in dishes:
            name = (cal % (GD.de(d["article"]), d["name"])) if lang == "es" else cal % GD.cap(d["name"])
            links.append('<a href="../../calorias/%s/">%s</a>' % (d["slug"], GD.esc(name)))
        links.append('<a href="../../calculadoras/%s/">%s</a>' % (calc["slug"], GD.esc(calc[lang]["h1"])))
        out.append('      <p class="post-tools reveal" data-lang-block="%s"><strong>%s:</strong> %s</p>' % (lang, lab, " · ".join(links)))
    return "\n".join(out)


def related_for(p):
    mates = [q for q in posts if q["category"] == p["category"] and q["slug"] != p["slug"]]
    kw = kwset(p)
    mates.sort(key=lambda q: (-len(kw & kwset(q)), abs((date.fromisoformat(q["date"]) - date.fromisoformat(p["date"])).days), q["slug"]))
    return [q["slug"] for q in mates[:3]]

related = {p["slug"]: related_for(p) for p in posts}
# balance: every post should be linked from at least one other post's list
def inbound():
    c = {p["slug"]: 0 for p in posts}
    for s, r in related.items():
        for t in r:
            c[t] += 1
    return c
for _ in range(3):
    inb = inbound()
    for orphan in [s for s, n in inb.items() if n == 0]:
        cat = by_slug[orphan]["category"]
        mates = [q["slug"] for q in posts if q["category"] == cat and q["slug"] != orphan]
        if not mates:
            continue
        # put the orphan into the list of the mate whose current picks are the most-linked (cheapest to lose one)
        best, drop = None, None
        for m in mates:
            if orphan in related[m]:
                break
            picks = related[m]
            if not picks:
                continue
            victim = max(picks, key=lambda t: inb[t])
            if best is None or inb[victim] > inb[drop]:
                best, drop = m, victim
        else:
            if best is not None and inb[drop] > 1:
                related[best] = [orphan if t == drop else t for t in related[best]]
                inb = inbound()

# ── templates ─────────────────────────────────────────────────────────
HEAD = """<!DOCTYPE html>
<!-- GENERATED by tools/gen_blog.py from tools/blog/posts/{slug}.json — do not edit here. -->
<html lang="en" class="no-js">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
{meta}  <title>{title_en} — Fotocal</title>
  <meta name="description" content="{lead_en}">
  <meta name="keywords" content="{keywords}">
  <link rel="canonical" href="https://getfotocal.com/blog/{slug}/">
  <link rel="alternate" hreflang="en" href="https://getfotocal.com/blog/{slug}/">
  <link rel="alternate" hreflang="es" href="https://getfotocal.com/blog/{slug}/">
  <link rel="alternate" hreflang="x-default" href="https://getfotocal.com/blog/{slug}/">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="Fotocal">
  <meta property="og:title" content="{title_en}">
  <meta property="og:description" content="{lead_en}">
  <meta property="og:url" content="https://getfotocal.com/blog/{slug}/">
  <meta property="og:image" content="https://getfotocal.com/assets/og-image.png">
  <meta property="article:published_time" content="{date}">
  <meta property="article:modified_time" content="{modified}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{title_en}">
  <meta name="twitter:description" content="{lead_en}">
  <meta name="twitter:image" content="https://getfotocal.com/assets/og-image.png">
  <meta name="theme-color" media="(prefers-color-scheme: light)" content="#FFFFFF">
  <meta name="theme-color" media="(prefers-color-scheme: dark)" content="#121212">
  <script type="application/ld+json" data-lang-block="en">{ld_post}</script>
  <script type="application/ld+json" data-lang-block="es">{ld_post_es}</script>
  <script type="application/ld+json">{ld_crumbs}</script>
{ld_faq}  <link rel="icon" type="image/png" sizes="32x32" href="../../assets/favicon-32.png?v=3">
  <link rel="icon" type="image/png" sizes="16x16" href="../../assets/favicon-16.png?v=3">
  <link rel="icon" href="../../assets/favicon.ico?v=3" sizes="32x32">
  <link rel="apple-touch-icon" sizes="180x180" href="../../assets/apple-touch-icon.png">
  <link rel="icon" type="image/png" sizes="192x192" href="../../assets/icon-192.png">
  <link rel="manifest" href="../../site.webmanifest">
  <link rel="stylesheet" href="../../assets/css/fonts.css">
  <link rel="stylesheet" href="../../assets/css/site.css">
  <link rel="stylesheet" href="../../assets/css/home.css">
  <link rel="stylesheet" href="../../assets/css/features.css">
  <link rel="stylesheet" href="../../assets/css/blog.css">
</head>
<body class="page-fx page-post">
<div id="site-nav"></div>

<main id="main">
  <article class="post">
    <header class="post-head">
      <div class="container-narrow">
        <nav class="post-crumbs reveal" aria-label="Breadcrumb">
          <a href="../../" data-i18n="nav.home">Home</a><span class="sep" aria-hidden="true">/</span><a href="../" data-i18n="nav.blog">Blog</a><span class="sep" aria-hidden="true">/</span><a href="../?cat={cat}" data-i18n="blog.cat.{cat}">{cat_en}</a>
        </nav>
        <h1 class="post-title reveal" data-lang-block="en">{title_en}</h1>
        <h1 class="post-title reveal" data-lang-block="es">{title_es}</h1>
        <p class="post-lead reveal" data-lang-block="en">{lead_en}</p>
        <p class="post-lead reveal" data-lang-block="es">{lead_es}</p>
        <div class="post-meta reveal">
          <span data-lang-block="en"><time datetime="{date}">{date_en}</time>{updated_en} · By Fotocal, Madrid</span>
          <span data-lang-block="es"><time datetime="{date}">{date_es}</time>{updated_es} · Por Fotocal, Madrid</span>
          <span class="dot" aria-hidden="true">&middot;</span>
          <span data-lang-block="en">{min_en} <span data-i18n="blog.min">min read</span></span>
          <span data-lang-block="es">{min_es} <span data-i18n="blog.min">min de lectura</span></span>
        </div>
{strip}      </div>
    </header>

    <figure class="post-cover reveal">
      <div class="container-narrow">
        <img src="../../assets/img/blog/{slug}.svg" width="1200" height="675" fetchpriority="high" decoding="async" alt="">
      </div>
    </figure>

    <div class="container-narrow">
{care_top}      <div class="post-body reveal" data-lang-block="en">
{body_en}
      </div>
      <div class="post-body reveal" data-lang-block="es">
{body_es}
      </div>

{faq}{care}      <p class="post-disclaimer reveal" data-i18n="blog.disclaimer">This article is general information, not medical advice.</p>

      <!--# One route into the app, after the article, stated as a fact
           the reader can act on. Free plan figures come from the app's
           gating code (src/lib/paywall.ts LIMITS): 2 photo scans a day. -->
      <aside class="ai-callout ai-callout-quiet post-app reveal">
        <div class="ai-callout-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h3l2-2h6l2 2h3v12H4z"/><circle cx="12" cy="13" r="3.5"/></svg></div>
        <div>
          <h3 data-i18n="blog.app.h">If you want to see this in your own meals</h3>
          <p data-i18n="blog.app.p">Fotocal logs a plate from a photo and shows the calories, macros and a health score. The free plan has no card and no time limit: 2 photo scans a day, the barcode scanner and Coach Kal without limits. Android only.</p>
          <p><a href="{play}" target="_blank" rel="noopener" data-i18n="cta.free">Get it free</a></p>
        </div>
      </aside>
      <!--# Per post (seo-ranking, 2026-11): two dish pages the post talks
           about (or the most searched ones) and the calculator for its topic,
           in both languages; tools/gen_blog.py tools_block(). -->
{tools}

      <nav class="post-nav reveal" aria-label="Previous and next article">
        {prev}
        {next}
      </nav>
    </div>
  </article>

  <section class="section sec-light-2 post-related">
    <div class="container">
      <header class="fx-chap">
        <span class="kicker reveal" data-i18n="blog.more">Keep reading</span>
        <h2 class="section-title reveal" data-i18n="blog.moreSub">More on this topic</h2>
      </header>
      <div class="habit-grid sf-grid-3">
{related}
      </div>
    </div>
  </section>
</main>

<div id="site-footer"></div>
<script src="../../assets/js/i18n.js"></script>
<script src="../../assets/js/layout.js" data-page="blog"></script>
<script src="../../assets/js/main.js"></script>
</body>
</html>
"""

CARE = """      <!--# Set "caution": true in the post's JSON. The wording is the one the
           weight-loss feature page carries (sp.weight-loss.care.*), and it is
           reserved for posts about deficits, rates of loss, fasting, cravings
           or binge eating — not applied by reflex. -->
      <aside class="ai-callout post-care reveal">
        <div class="ai-callout-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l8 3.5v5c0 5-3.4 8.9-8 10.5-4.6-1.6-8-5.5-8-10.5v-5z"/><path d="M12 8v4M12 16h.01"/></svg></div>
        <div>
          <p class="ai-callout-h" data-i18n="blog.care.h">This is not medical advice</p>
          <p data-i18n="blog.care.p">If you are pregnant, living with diabetes or another condition, taking medication, under eighteen, or have any history of an eating disorder, please speak to a doctor or a registered dietitian before changing how you eat or using a calorie tracker. Their advice comes first, and nothing here overrides it.</p>
        </div>
      </aside>
"""

REDIRECT = """<!DOCTYPE html>
<!-- GENERATED by tools/gen_blog.py from tools/blog/redirects.json: the post at this
     URL was retired and its one useful idea lives at the target. A live, indexed
     URL must never 404, so this stub redirects (meta refresh 0 = a permanent
     redirect to search engines), declares the target canonical and is noindex,
     which tools/build_site.py reads to keep it out of the sitemap. -->
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <meta name="description" content="This article moved to {title}.">
  <meta name="robots" content="noindex, follow">
  <meta http-equiv="refresh" content="0; url=../{target}/">
  <link rel="canonical" href="https://getfotocal.com/blog/{target}/">
  <link rel="stylesheet" href="../../assets/css/fonts.css">
  <link rel="stylesheet" href="../../assets/css/site.css">
</head>
<body>
  <main id="main" class="container-narrow" style="padding:3rem 0">
    <h1 data-lang-block="en">{title_en}</h1>
    <h1 data-lang-block="es">{title_es}</h1>
    <p class="art-lead" data-lang-block="en">This article was retired and its content now lives in the article below. You are being taken there automatically.</p>
    <p class="art-lead" data-lang-block="es">Este artículo se retiró y su contenido vive ahora en el artículo de abajo. Te llevamos allí automáticamente.</p>
    <p data-lang-block="en"><a href="../{target}/">Continue to {title_en}</a></p>
    <p data-lang-block="es"><a href="../{target}/">Ir a {title_es}</a></p>
  </main>
</body>
</html>
"""

CARD = """        <a class="habit-card sf-read post-card reveal" href="{href}"{delay}{lb}>
          <span class="log-tag" data-i18n="blog.cat.{cat}">{cat_en}</span>
          <h3 data-lang-block="en">{title_en}</h3>
          <h3 data-lang-block="es">{title_es}</h3>
          <p data-lang-block="en">{lead_en}</p>
          <p data-lang-block="es">{lead_es}</p>
          <span class="post-card-meta"><span data-lang-block="en">{date_en} · {min_en} <span data-i18n="blog.min">min read</span></span><span data-lang-block="es">{date_es} · {min_es} <span data-i18n="blog.min">min de lectura</span></span></span>
          <span class="fx-link" data-i18n="feat.read">Read →</span>
        </a>"""

NAVITEM = """<a class="post-nav-item{cls}" href="{href}"{lb}><small data-i18n="blog.{which}">{label}</small><strong data-lang-block="en">{title_en}</strong><strong data-lang-block="es">{title_es}</strong></a>"""

# The strip under the article meta: which series this is, and where in it.
STRIP = """        <p class="post-series reveal">
          <a href="../series/{sid}/"><span data-lang-block="en">Part {n} of {total} in <strong>{title_en}</strong></span><span data-lang-block="es">Parte {n} de {total} de <strong>{title_es}</strong></span></a>
        </p>
"""

# Six filter chips. Each series sits wholly inside one; the keys are the
# blog.cat.<key> strings in assets/js/i18n-pages.js.
CAT_EN = {"calories": "Calorie counting", "weightloss": "Weight loss", "nutrition": "Nutrition", "eating": "Everyday eating",
          "mindset": "Mindset", "movement": "Movement and sleep"}

def card(q, href, i=0):
    return CARD.format(href=href, lb=lb_attr(q), delay=(' style="--rd:%.2fs"' % (0.06 * i)) if i else "", cat=q["category"], cat_en=CAT_EN[q["category"]],
                       title_en=q["en"]["title"], title_es=q["es"]["title"], lead_en=q["en"]["lead"], lead_es=q["es"]["lead"],
                       date_en=fmt_date(q["date"], "en"), date_es=fmt_date(q["date"], "es"), min_en=minutes(q["en"]["body"]), min_es=minutes(q["es"]["body"]))

def hub_nav(sid, cls):
    sr = SERIES[sid]
    return NAVITEM.format(cls=cls, lb="", href="../series/%s/" % sid, which="series.all", label="All articles in this series", title_en=sr["en"]["title"], title_es=sr["es"]["title"])

def seo_meta(p):
    """Optional per-language <title>/description override ("seo" in the post JSON), carried
    as the build's inline meta comment. The headline and the lead on the page do not change."""
    seo = p.get("seo")
    if not seo:
        return ""
    m = {}
    for lang in ("en", "es"):
        s = seo.get(lang) or {}
        m[lang] = {"title": s.get("title") or strip_tags(p[lang]["title"]), "desc": s.get("desc") or strip_tags(p[lang]["lead"])}
    return "  <!--# meta %s -->\n" % json.dumps(m, ensure_ascii=False)


FAQ_BLOCK = """      <!--# "faq" in the post's JSON: only questions people actually ask
           (Search Console, "Otras preguntas", the owner's google.es notes),
           never filler for the schema. Rendered per language with a
           matching FAQPage in <head>. -->
      <section class="post-faq reveal" data-lang-block="{lang}">
        <h2>{heading}</h2>
{items}
      </section>
"""
FAQ_ITEM = """        <details class="faq-item">
          <summary><span>{q}</span><i class="faq-plus" aria-hidden="true"></i></summary>
          <p>{a}</p>
        </details>"""
FAQ_HEADING = {"en": "Questions people ask", "es": "Preguntas que hace la gente"}

def faq_html(p):
    out = ""
    for lang in ("en", "es"):
        qs = (p.get("faq") or {}).get(lang) or []
        if not qs: continue
        out += FAQ_BLOCK.format(lang=lang, heading=FAQ_HEADING[lang], items="\n".join(FAQ_ITEM.format(q=q["q"], a=q["a"]) for q in qs))
    return out

def faq_ld(p):
    out = ""
    for lang in ("en", "es"):
        qs = (p.get("faq") or {}).get(lang) or []
        if not qs: continue
        out += '  <script type="application/ld+json" data-lang-block="%s">%s</script>\n' % (lang, json.dumps({"@context": "https://schema.org", "@type": "FAQPage",
               "mainEntity": [{"@type": "Question", "name": strip_tags(q["q"]), "acceptedAnswer": {"@type": "Answer", "text": strip_tags(q["a"])}} for q in qs]}, ensure_ascii=False))
    return out

def render_post(p, idx):
    sid, n = series_of[p["slug"]]
    order = SERIES[sid]["posts"]
    prev_p = by_slug[order[n - 1]] if n > 0 else None
    next_p = by_slug[order[n + 1]] if n + 1 < len(order) else None
    modified = p.get("updated") or p["date"]
    upd_en = (' <span class="post-updated">Updated <time datetime="%s">%s</time></span>' % (p["updated"], fmt_date(p["updated"], "en"))) if p.get("updated") and p["updated"] != p["date"] else ""
    upd_es = (' <span class="post-updated">Actualizado <time datetime="%s">%s</time></span>' % (p["updated"], fmt_date(p["updated"], "es"))) if p.get("updated") and p["updated"] != p["date"] else ""
    def ld_for(lang): return json.dumps({
        "@context": "https://schema.org", "@type": "BlogPosting",
        "headline": strip_tags(p["en"]["title"]), "description": strip_tags(p["en"]["lead"]),
        "datePublished": p["date"], "dateModified": modified,
        "author": {"@type": "Organization", "name": "Fotocal", "url": "https://getfotocal.com/about/"},
        "publisher": {"@type": "Organization", "name": "Fotocal", "logo": {"@type": "ImageObject", "url": "https://getfotocal.com/assets/img/logo.png"}},
        "mainEntityOfPage": {"@type": "WebPage", "@id": "https://getfotocal.com/blog/%s/" % p["slug"]},
        "image": "https://getfotocal.com/assets/img/blog/%s.svg" % p["slug"],
        "articleSection": CAT_EN[p["category"]], "keywords": p.get("keywords") or "",
        "wordCount": words(p["en"]["body"]), "isAccessibleForFree": True,
        "isPartOf": {"@type": "Collection", "name": SERIES[sid][lang]["title"], "url": "https://getfotocal.com/blog/series/%s/" % sid, "position": n + 1},
    }, ensure_ascii=False)
    ld_post, ld_post_es = ld_for("en"), ld_for("es")
    ld_crumbs = json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "{{i18n:nav.home}}", "item": "https://getfotocal.com/"},
        {"@type": "ListItem", "position": 2, "name": "{{i18n:nav.blog}}", "item": "https://getfotocal.com/blog/"},
        {"@type": "ListItem", "position": 3, "name": strip_tags(p["en"]["title"]), "item": "https://getfotocal.com/blog/%s/" % p["slug"]}]}, ensure_ascii=False)
    # the first and last post of a series point back at the hub instead of at nothing
    prev_html = NAVITEM.format(cls="", lb=lb_attr(prev_p), href="../%s/" % prev_p["slug"], which="prev", label="Previous in the series", title_en=prev_p["en"]["title"], title_es=prev_p["es"]["title"]) if prev_p else hub_nav(sid, "")
    next_html = NAVITEM.format(cls=" post-nav-next", lb=lb_attr(next_p), href="../%s/" % next_p["slug"], which="next", label="Next in the series", title_en=next_p["en"]["title"], title_es=next_p["es"]["title"]) if next_p else hub_nav(sid, " post-nav-next")
    strip = STRIP.format(sid=sid, n=n + 1, total=len(order), title_en=SERIES[sid]["en"]["title"], title_es=SERIES[sid]["es"]["title"])
    rel = "\n".join(card(by_slug[s], "../%s/" % s, i) for i, s in enumerate(related[p["slug"]]))
    care = CARE if p.get("caution") else ""
    return HEAD.format(meta=seo_meta(p) + ("  <!--# es-only -->\n" if es_only_post(p) else ""), care="", care_top=care, faq=faq_html(p), ld_faq=faq_ld(p), slug=p["slug"], title_en=esc(strip_tags(p["en"]["title"])), title_es=esc(strip_tags(p["es"]["title"])),
                       lead_en=esc(strip_tags(p["en"]["lead"])), lead_es=esc(strip_tags(p["es"]["lead"])), keywords=esc(p.get("keywords") or ""),
                       date=p["date"], modified=modified, date_en=fmt_date(p["date"], "en"), date_es=fmt_date(p["date"], "es"),
                       updated_en=upd_en, updated_es=upd_es, min_en=minutes(p["en"]["body"]), min_es=minutes(p["es"]["body"]),
                       cat=p["category"], cat_en=CAT_EN[p["category"]], body_en=p["en"]["body"], body_es=p["es"]["body"],
                       ld_post=ld_post, ld_post_es=ld_post_es, ld_crumbs=ld_crumbs, play=PLAY, prev=prev_html, next=next_html, related=rel, strip=strip, tools=tools_block(p))


# ── series hub: /blog/series/<id>/ ─────────────────────────────────────
HUB = """<!DOCTYPE html>
<!-- GENERATED by tools/gen_blog.py from tools/blog/series.json — do not edit here. -->
<html lang="en" class="no-js">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title_en} — Fotocal</title>
  <meta name="description" content="{intro_en}">
{robots}  <link rel="canonical" href="https://getfotocal.com/blog/series/{sid}/">
  <link rel="alternate" hreflang="en" href="https://getfotocal.com/blog/series/{sid}/">
  <link rel="alternate" hreflang="es" href="https://getfotocal.com/blog/series/{sid}/">
  <link rel="alternate" hreflang="x-default" href="https://getfotocal.com/blog/series/{sid}/">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Fotocal">
  <meta property="og:title" content="{title_en}">
  <meta property="og:description" content="{intro_en}">
  <meta property="og:url" content="https://getfotocal.com/blog/series/{sid}/">
  <meta property="og:image" content="https://getfotocal.com/assets/og-image.png">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{title_en}">
  <meta name="twitter:description" content="{intro_en}">
  <meta name="twitter:image" content="https://getfotocal.com/assets/og-image.png">
  <meta name="theme-color" media="(prefers-color-scheme: light)" content="#FFFFFF">
  <meta name="theme-color" media="(prefers-color-scheme: dark)" content="#121212">
  <script type="application/ld+json" data-lang-block="en">{ld}</script>
  <script type="application/ld+json" data-lang-block="es">{ld_es}</script>
  <script type="application/ld+json">{ld_crumbs}</script>
  <link rel="icon" type="image/png" sizes="32x32" href="../../../assets/favicon-32.png?v=3">
  <link rel="icon" type="image/png" sizes="16x16" href="../../../assets/favicon-16.png?v=3">
  <link rel="icon" href="../../../assets/favicon.ico?v=3" sizes="32x32">
  <link rel="apple-touch-icon" sizes="180x180" href="../../../assets/apple-touch-icon.png">
  <link rel="icon" type="image/png" sizes="192x192" href="../../../assets/icon-192.png">
  <link rel="manifest" href="../../../site.webmanifest">
  <link rel="stylesheet" href="../../../assets/css/fonts.css">
  <link rel="stylesheet" href="../../../assets/css/site.css">
  <link rel="stylesheet" href="../../../assets/css/home.css">
  <link rel="stylesheet" href="../../../assets/css/features.css">
  <link rel="stylesheet" href="../../../assets/css/blog.css">
</head>
<body class="page-fx page-blog page-series">
<div id="site-nav"></div>

<main id="main">
  <article class="post hub">
    <header class="post-head">
      <div class="container-narrow">
        <nav class="post-crumbs reveal" aria-label="Breadcrumb">
          <a href="../../../" data-i18n="nav.home">Home</a><span class="sep" aria-hidden="true">/</span><a href="../../" data-i18n="nav.blog">Blog</a><span class="sep" aria-hidden="true">/</span><a href="../../?cat={cat}" data-i18n="blog.cat.{cat}">{cat_en}</a>
        </nav>
        <span class="kicker reveal" data-i18n="blog.series.one">A series</span>
        <h1 class="post-title reveal" data-lang-block="en">{title_en}</h1>
        <h1 class="post-title reveal" data-lang-block="es">{title_es}</h1>
        <p class="post-lead art-lead reveal" data-lang-block="en">{intro_en}</p>
        <p class="post-lead art-lead reveal" data-lang-block="es">{intro_es}</p>
        <div class="post-meta reveal">
          <span data-lang-block="en">{count} articles · {min_en} <span data-i18n="blog.min">min read</span></span>
          <span data-lang-block="es">{count} artículos · {min_es} <span data-i18n="blog.min">min de lectura</span></span>
        </div>
      </div>
    </header>

    <div class="container-narrow">
{body}      <ol class="hub-list reveal">
{items}
      </ol>
      <p class="hub-back reveal"><a href="../../" data-i18n="blog.series.back">← All articles</a></p>
    </div>
  </article>
</main>

<div id="site-footer"></div>
<script src="../../../assets/js/i18n.js"></script>
<script src="../../../assets/js/layout.js" data-page="blog"></script>
<script src="../../../assets/js/main.js"></script>
</body>
</html>
"""

HUB_ITEM = """        <li class="hub-item"{lb}>
          <a class="hub-link" href="../../{slug}/">
            <span class="hub-num" aria-hidden="true">{n}</span>
            <span class="hub-text">
              <strong data-lang-block="en">{title_en}</strong><strong data-lang-block="es">{title_es}</strong>
              <span data-lang-block="en">{lead_en}</span><span data-lang-block="es">{lead_es}</span>
{notes}              <small><span data-lang-block="en">{min_en} <span data-i18n="blog.min">min read</span></span><span data-lang-block="es">{min_es} <span data-i18n="blog.min">min de lectura</span></span></small>
            </span>
          </a>
        </li>"""

def render_hub(sid):
    sr = SERIES[sid]
    ps = [by_slug[s] for s in sr["posts"]]
    notes = sr.get("notes") or {}
    def note(q):
        n = notes.get(q["slug"])
        if not n: return ""
        return '              <em class="hub-why" data-lang-block="en">%s</em><em class="hub-why" data-lang-block="es">%s</em>\n' % (n["en"], n["es"])
    items = "\n".join(HUB_ITEM.format(slug=q["slug"], lb=lb_attr(q), n=i + 1, title_en=q["en"]["title"], title_es=q["es"]["title"], lead_en=q["en"]["lead"], lead_es=q["es"]["lead"],
                                      min_en=minutes(q["en"]["body"]), min_es=minutes(q["es"]["body"]), notes=note(q)) for i, q in enumerate(ps))
    # "index": false in series.json keeps a hub as navigation only: noindex,
    # follow, and tools/build_site.py then leaves it out of the sitemap.
    robots = "" if sr.get("index", True) else '  <meta name="robots" content="noindex, follow">\n'
    body = ""
    if sr.get("body"):
        body = '      <div class="post-body hub-body reveal" data-lang-block="en">\n%s\n      </div>\n      <div class="post-body hub-body reveal" data-lang-block="es">\n%s\n      </div>\n' % (sr["body"]["en"], sr["body"]["es"])
    def ld_for(lang): return json.dumps({"@context": "https://schema.org", "@type": "Collection", "name": sr[lang]["title"], "description": sr[lang]["intro"],
                     "url": "https://getfotocal.com/blog/series/%s/" % sid,
                     "hasPart": [{"@type": "BlogPosting", "position": i + 1, "headline": strip_tags(q[lang]["title"]), "url": "https://getfotocal.com/blog/%s/" % q["slug"]} for i, q in enumerate(ps) if lang == "es" or not es_only_post(q)]}, ensure_ascii=False)
    ld_crumbs = json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "{{i18n:nav.home}}", "item": "https://getfotocal.com/"},
        {"@type": "ListItem", "position": 2, "name": "{{i18n:nav.blog}}", "item": "https://getfotocal.com/blog/"},
        {"@type": "ListItem", "position": 3, "name": "{{i18n:blog.series.t.%s}}" % sid, "item": "https://getfotocal.com/blog/series/%s/" % sid}]}, ensure_ascii=False)
    return HUB.format(ld_es=ld_for("es"), sid=sid, cat=sr["category"], cat_en=CAT_EN[sr["category"]], title_en=sr["en"]["title"], title_es=sr["es"]["title"],
                      intro_en=esc(sr["en"]["intro"]), intro_es=esc(sr["es"]["intro"]), count=len(ps),
                      min_en=sum(minutes(q["en"]["body"]) for q in ps), min_es=sum(minutes(q["es"]["body"]) for q in ps),
                      items=items, ld=ld_for("en"), ld_crumbs=ld_crumbs, robots=robots, body=body)

SERIES_CARD = """        <a class="habit-card sf-read series-card reveal" href="series/{sid}/"{delay}>
          <span class="log-tag" data-i18n="blog.cat.{cat}">{cat_en}</span>
          <h3 data-lang-block="en">{title_en}</h3>
          <h3 data-lang-block="es">{title_es}</h3>
          <p data-lang-block="en">{intro_en}</p>
          <p data-lang-block="es">{intro_es}</p>
          <span class="post-card-meta"><span data-lang-block="en">{count} articles</span><span data-lang-block="es">{count} artículos</span></span>
          <span class="fx-link" data-i18n="blog.series.start">Start the series →</span>
        </a>"""

def series_cards():
    return "\n".join(SERIES_CARD.format(sid=sid, cat=sr["category"], cat_en=CAT_EN[sr["category"]], title_en=sr["en"]["title"], title_es=sr["es"]["title"],
                                        intro_en=sr["en"]["intro"], intro_es=sr["es"]["intro"], count=len(sr["posts"]),
                                        delay=(' style="--rd:%.2fs"' % (0.06 * i)) if i else "") for i, (sid, sr) in enumerate(SERIES.items()))

# ── index ─────────────────────────────────────────────────────────────
INDEX = """<!DOCTYPE html>
<!-- GENERATED by tools/gen_blog.py from tools/blog/posts/*.json — do not edit here. -->
<html lang="en" class="no-js">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Fotocal Blog — nutrition, calories and habits</title>
  <meta name="description" content="{count} practical, no-nonsense guides on nutrition, calorie counting, weight loss, macros and the everyday habits behind eating better.">
  <link rel="canonical" href="https://getfotocal.com/blog/">
  <link rel="alternate" hreflang="en" href="https://getfotocal.com/blog/">
  <link rel="alternate" hreflang="es" href="https://getfotocal.com/blog/">
  <link rel="alternate" hreflang="x-default" href="https://getfotocal.com/blog/">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Fotocal">
  <meta property="og:title" content="Fotocal Blog — nutrition, calories and habits">
  <meta property="og:description" content="{count} practical guides on nutrition, calorie counting, weight loss, macros and everyday habits.">
  <meta property="og:url" content="https://getfotocal.com/blog/">
  <meta property="og:image" content="https://getfotocal.com/assets/og-image.png">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="Fotocal Blog — nutrition, calories and habits">
  <meta name="twitter:description" content="{count} practical guides on nutrition, calorie counting, weight loss, macros and everyday habits.">
  <meta name="twitter:image" content="https://getfotocal.com/assets/og-image.png">
  <meta name="theme-color" media="(prefers-color-scheme: light)" content="#FFFFFF">
  <meta name="theme-color" media="(prefers-color-scheme: dark)" content="#121212">
  <script type="application/ld+json">{ld}</script>
  <script type="application/ld+json">{ld_crumbs}</script>
  <link rel="icon" type="image/png" sizes="32x32" href="../assets/favicon-32.png?v=3">
  <link rel="icon" type="image/png" sizes="16x16" href="../assets/favicon-16.png?v=3">
  <link rel="icon" href="../assets/favicon.ico?v=3" sizes="32x32">
  <link rel="apple-touch-icon" sizes="180x180" href="../assets/apple-touch-icon.png">
  <link rel="icon" type="image/png" sizes="192x192" href="../assets/icon-192.png">
  <link rel="manifest" href="../site.webmanifest">
  <link rel="stylesheet" href="../assets/css/fonts.css">
  <link rel="stylesheet" href="../assets/css/site.css">
  <link rel="stylesheet" href="../assets/css/home.css">
  <link rel="stylesheet" href="../assets/css/features.css">
  <link rel="stylesheet" href="../assets/css/blog.css">
</head>
<body class="page-fx page-blog">
<div id="site-nav"></div>

<main id="main">
  <section class="hero-x sec-dark fx-hero">
    <div class="container">
      <div class="fx-hero-inner">
        <div class="hero-glow" aria-hidden="true"></div>
        <span class="kicker reveal" data-i18n="blog.kicker">The Fotocal blog</span>
        <h1 class="hero-title reveal" data-i18n-html="blog.title">Notes on eating, <em class="accent">honestly</em>.</h1>
        <p class="hero-sub reveal" data-i18n="blog.lead">Practical, unglamorous writing on nutrition, weight and the habits that hold the whole thing together.</p>
      </div>
    </div>
  </section>

  <section class="section sec-light-2" id="series">
    <div class="container">
      <!--# Nine reading orders, from tools/blog/series.json. Every post is in
           exactly one; the hub at series/<id>/ lists it in order. -->
      <header class="fx-chap">
        <span class="kicker reveal" data-i18n="blog.series.kicker">Read in order</span>
        <h2 class="section-title reveal" data-i18n="blog.series.h">Nine short series, from first question to last</h2>
      </header>
      <div class="habit-grid sf-grid-3 series-grid">
{series}
      </div>
    </div>
  </section>

  <section class="section sec-light" id="all-posts">
    <div class="container">
      <!--# The featured card is the newest post. It is a filterable item like
           any other: same data-cat, counted by the chips, hidden when the
           active filter excludes it (assets/js/main.js, #blFeature). -->
      <a class="post-feature reveal" id="blFeature" data-cat="{f_cat}" href="{f_slug}/">
        <div class="post-feature-media"><img src="../assets/img/blog/{f_slug}.svg" width="1200" height="675" fetchpriority="high" decoding="async" alt=""></div>
        <div class="post-feature-body">
          <span class="post-feature-flag" data-i18n="blog.latest">Latest</span>
          <h2 data-lang-block="en">{f_title_en}</h2>
          <h2 data-lang-block="es">{f_title_es}</h2>
          <p data-lang-block="en">{f_lead_en}</p>
          <p data-lang-block="es">{f_lead_es}</p>
          <span class="post-card-meta"><span class="log-tag" data-i18n="blog.cat.{f_cat}">{f_cat_en}</span><span data-lang-block="en">{f_date_en} · {f_min_en} <span data-i18n="blog.min">min read</span></span><span data-lang-block="es">{f_date_es} · {f_min_es} <span data-i18n="blog.min">min de lectura</span></span></span>
        </div>
      </a>

      <div class="bl-filters reveal" role="group" aria-label="Filter posts by category">
        <button class="bl-chip" type="button" data-filter="all" aria-pressed="true"><span data-i18n="blog.all">All</span><span class="n">{count}</span></button>
{chips}
      </div>
      <p class="bl-count"><span id="blCount">{count}</span> <span data-i18n="blog.showing">articles</span></p>
      <div class="habit-grid sf-grid-3 post-grid" id="blGrid">
{cards}
      </div>
      <p class="bl-empty" id="blEmpty" hidden data-i18n="blog.none">No articles in this category yet.</p>
    </div>
  </section>

  <section class="final-band">
    <div class="container">
      <div class="final-band-inner reveal">
        <h2 data-i18n-html="blog.cta.title">Reading is good. <em class="accent-white">Doing is better</em>.</h2>
        <p data-i18n="blog.cta.sub">Put any of this into practice in about ten seconds a meal: photograph your plate and let Fotocal do the counting.</p>
        <a class="btn btn-white btn-lg" href="{play}" target="_blank" rel="noopener" data-i18n="cta.free">Get it free</a>
        <span class="final-note" data-i18n="cta.play">On Google Play · Android</span>
      </div>
    </div>
  </section>
</main>

<div id="site-footer"></div>
<script src="../assets/js/i18n.js"></script>
<script src="../assets/js/layout.js" data-page="blog"></script>
<script src="../assets/js/main.js"></script>
</body>
</html>
"""

CHIP = """        <button class="bl-chip" type="button" data-filter="{cat}" aria-pressed="false"><span data-i18n="blog.cat.{cat}">{cat_en}</span><span class="n">{n}</span></button>"""

def render_index():
    # the hero slot is shared by both trees, so it takes the newest bilingual post
    newest = [q for q in by_date if not es_only_post(q)][-1]
    rest = [q for q in reversed(by_date) if q is not newest]
    counts = {}
    for p in posts:
        counts[p["category"]] = counts.get(p["category"], 0) + 1
    chips = "\n".join(CHIP.format(cat=c, cat_en=CAT_EN[c], n=n) for c, n in sorted(counts.items(), key=lambda x: (-x[1], x[0])))
    cards = "\n".join(card(q, "%s/" % q["slug"]).replace('class="habit-card sf-read post-card reveal"', 'class="habit-card sf-read post-card bl-card reveal" data-cat="%s"' % q["category"]) for q in rest)
    ld = json.dumps({"@context": "https://schema.org", "@type": "Blog", "name": "Fotocal Blog", "url": "https://getfotocal.com/blog/",
                     "publisher": {"@type": "Organization", "name": "Fotocal"},
                     "blogPost": [{"@type": "BlogPosting", "headline": strip_tags(q["en"]["title"]), "url": "https://getfotocal.com/blog/%s/" % q["slug"], "datePublished": q["date"]} for q in reversed(by_date) if not es_only_post(q)]}, ensure_ascii=False)
    ld_crumbs = json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "{{i18n:nav.home}}", "item": "https://getfotocal.com/"},
        {"@type": "ListItem", "position": 2, "name": "{{i18n:nav.blog}}", "item": "https://getfotocal.com/blog/"}]}, ensure_ascii=False)
    return INDEX.format(count=len(posts), ld=ld, ld_crumbs=ld_crumbs, play=PLAY, chips=chips, cards=cards, series=series_cards(),
                        f_slug=newest["slug"], f_cat=newest["category"], f_cat_en=CAT_EN[newest["category"]],
                        f_title_en=newest["en"]["title"], f_title_es=newest["es"]["title"], f_lead_en=newest["en"]["lead"], f_lead_es=newest["es"]["lead"],
                        f_date_en=fmt_date(newest["date"], "en"), f_date_es=fmt_date(newest["date"], "es"),
                        f_min_en=minutes(newest["en"]["body"]), f_min_es=minutes(newest["es"]["body"]))

# ── write ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    for i, p in enumerate(by_date):
        d = os.path.join(SRC, p["slug"])
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(render_post(p, i))
    open(os.path.join(SRC, "index.html"), "w", encoding="utf-8").write(render_index())
    for sid in SERIES:
        d = os.path.join(SRC, "series", sid)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(render_hub(sid))
    print("series hubs:", len(SERIES))
    # retired posts: a redirect stub at the old URL, never a 404
    rpath = os.path.join(ROOT, "tools", "blog", "redirects.json")
    redirects = json.load(open(rpath, encoding="utf-8")) if os.path.exists(rpath) else {}
    for old_slug, target in redirects.items():
        assert target in by_slug, ("redirect target missing", old_slug, target)
        assert old_slug not in by_slug, ("redirect shadows a live post", old_slug)
        t = by_slug[target]
        d = os.path.join(SRC, old_slug)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(REDIRECT.format(
            target=target, title=esc(strip_tags(t["en"]["title"])), title_en=esc(strip_tags(t["en"]["title"])), title_es=esc(strip_tags(t["es"]["title"]))))
    print("redirect stubs:", len(redirects))
    inb = inbound()
    print("rendered %d posts + index; related: min inbound %d, orphans %d" % (len(posts), min(inb.values()), sum(1 for v in inb.values() if v == 0)))
