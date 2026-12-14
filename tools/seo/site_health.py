"""Weekly site health check (owner's request, 4 Dec 2026).

    python3 tools/seo/site_health.py            # the built site in this checkout
    python3 tools/seo/site_health.py --live     # also the live site (headers, HTTPS,
                                                # redirects, external links); needs
                                                # network, so it runs in the
                                                # weekly-watchdog GitHub Action

Prints a Markdown report: one line per finding, grouped, most serious first.
Never changes anything. Exit code 0 always (it is a report, not a gate:
tools/check_site.py is the gate).

What it checks, both language trees:
  links & images   internal href/src that point to a missing file; external
                   links (live mode only)
  404 / redirects  meta-refresh stubs whose target is missing; indexable pages
                   left out of the sitemap; sitemap URLs with no page
  SEO              missing / duplicate <title> and description among indexable
                   pages; <img> with no alt attribute; canonical not pointing
                   to the page itself; hreflang pairs that do not point back;
                   orphan pages (no internal link from any other page); heavy
                   pages (HTML + images on the page over 1.5 MB)
  security         http:// resources (mixed content); third-party scripts;
                   things that look like secrets in tracked files; live mode:
                   HTTPS redirect, HSTS and the other security headers
"""
import collections, glob, html, json, os, re, subprocess, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SITE = "https://getfotocal.com/"
SKIP = re.compile(r"^(src|docs|tools|node_modules|\.github)/")
HEAVY = 1_500_000

findings = collections.defaultdict(list)          # group -> [(severity, text)]
def add(group, sev, text): findings[group].append((sev, text))

pages = {}
for f in glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True):
    rel = os.path.relpath(f, ROOT)
    if SKIP.match(rel):
        continue
    pages[rel] = open(f, encoding="utf-8", errors="replace").read()

def url_of(rel):
    return SITE + (rel[:-len("index.html")] if rel.endswith("index.html") else rel)

def is_noindex(h): return bool(re.search(r'<meta name="robots" content="[^"]*noindex', h))
def is_stub(h): return 'http-equiv="refresh"' in h

def resolve(rel, ref):
    """Path on disk for an internal href/src, or None for external/anchors."""
    ref = html.unescape(ref).split("#")[0].split("?")[0]
    if not ref or re.match(r"^(mailto:|tel:|javascript:|data:)", ref):
        return None
    if ref.startswith("//") or re.match(r"^https?://", ref):
        if not ref.startswith(SITE) and not ref.startswith("https://www.getfotocal.com/"):
            return None
        ref = "/" + ref.split("getfotocal.com/", 1)[1]
    if ref.startswith("/"):
        p = ref.lstrip("/")
    else:
        p = os.path.normpath(os.path.join(os.path.dirname(rel), ref))
    p = urllib.parse.unquote(p)
    if p.endswith("/") or p in ("", "."):
        p = os.path.join(p, "index.html")
    elif not os.path.splitext(p)[1]:
        p = os.path.join(p, "index.html")
    return os.path.normpath(p)

indexable = {r: h for r, h in pages.items() if r.endswith("index.html") and not is_noindex(h) and not is_stub(h)}
sitemap = set(re.findall(r"<loc>([^<]+)</loc>", open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()))

# ── links, images, inbound counts ──────────────────────────────────
inbound = collections.Counter()
external = collections.defaultdict(set)
broken = collections.defaultdict(set)
for rel, h in pages.items():
    body = re.sub(r"<script.*?</script>|<!--.*?-->", " ", h, flags=re.S)
    for attr, ref in re.findall(r'\b(href|src)="([^"]+)"', body):
        if attr == "href" and re.search(r'<link[^>]+href="%s"' % re.escape(ref), body) and not ref.endswith((".css", ".png", ".ico", ".webmanifest", ".svg", ".jpg")):
            continue                                  # canonical / alternate: checked below
        if ref.startswith("{{"):
            continue
        p = resolve(rel, ref)
        if p is None:
            if re.match(r"^https?://", ref):
                external[ref].add(rel)
            continue
        if not os.path.exists(os.path.join(ROOT, p)):
            broken[(attr, ref, p)].add(rel)
        elif p != rel and p.endswith("index.html"):
            inbound[p] += 1
    for ref in re.findall(r'srcset="([^"]+)"', body):
        for part in ref.split(","):
            u = part.strip().split(" ")[0]
            p = resolve(rel, u) if u else None
            if p and not os.path.exists(os.path.join(ROOT, p)):
                broken[("srcset", u, p)].add(rel)
for (attr, ref, p), where in sorted(broken.items()):
    w = sorted(where)
    add("Broken links and images", "high", "`%s` → missing `%s` (on %d page(s), e.g. `%s`)" % (ref, p, len(w), w[0]))

# ── redirects, sitemap ─────────────────────────────────────────────
for rel, h in pages.items():
    if is_stub(h):
        m = re.search(r'http-equiv="refresh" content="\d+;\s*url=([^"]+)"', h)
        if m:
            p = resolve(rel, m.group(1))
            if p and not os.path.exists(os.path.join(ROOT, p)):
                add("404s, redirects and sitemap", "high", "redirect stub `%s` points to a missing page `%s`" % (rel, m.group(1)))
for rel in indexable:
    if rel == "404.html":
        continue
    if url_of(rel) not in sitemap:
        add("404s, redirects and sitemap", "medium", "indexable page not in the sitemap: `%s`" % url_of(rel))
have = {url_of(r) for r in indexable}
for u in sorted(sitemap - have):
    add("404s, redirects and sitemap", "high", "sitemap lists a URL with no indexable page: `%s`" % u)

# ── SEO ────────────────────────────────────────────────────────────
titles, descs = collections.defaultdict(list), collections.defaultdict(list)
for rel, h in indexable.items():
    t = re.search(r"<title>([^<]*)</title>", h)
    d = re.search(r'<meta name="description" content="([^"]*)"', h)
    if not t or not t.group(1).strip(): add("SEO", "high", "missing <title>: `%s`" % rel)
    else: titles[t.group(1).strip()].append(rel)
    if not d or not d.group(1).strip(): add("SEO", "high", "missing meta description: `%s`" % rel)
    else: descs[d.group(1).strip()].append(rel)
    can = re.search(r'<link rel="canonical" href="([^"]+)"', h)
    if not can: add("SEO", "high", "no canonical: `%s`" % rel)
    elif can.group(1) != url_of(rel): add("SEO", "medium", "canonical of `%s` points elsewhere: `%s`" % (rel, can.group(1)))
    alts = dict((l, u) for l, u in re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)"', h))
    for lang, u in alts.items():
        if lang == "x-default" or u == url_of(rel):
            continue
        orel = u.replace(SITE, "") + ("index.html" if u.endswith("/") else "")
        oh = pages.get(orel)
        if oh is None:
            add("SEO", "high", "hreflang `%s` on `%s` points to a missing page `%s`" % (lang, rel, u))
        elif url_of(rel) not in oh:
            add("SEO", "medium", "hreflang not reciprocal: `%s` → `%s`" % (rel, u))
    for img in re.findall(r"<img\b[^>]*>", h):
        if not re.search(r"\balt=", img):
            add("SEO", "medium", "image without alt attribute on `%s`: `%s`" % (rel, img[:90]))
    size = len(h.encode("utf-8"))
    for src in set(re.findall(r'<img[^>]+src="([^"]+)"', h)):
        p = resolve(rel, src)
        if p and os.path.exists(os.path.join(ROOT, p)):
            size += os.path.getsize(os.path.join(ROOT, p))
    if size > HEAVY:
        add("SEO", "medium", "heavy page (%.1f MB of HTML + images): `%s`" % (size / 1e6, rel))
for t, rs in titles.items():
    if len(rs) > 1: add("SEO", "medium", "duplicate title on %d pages (%s): «%s»" % (len(rs), ", ".join("`%s`" % r for r in rs[:3]), t))
for d, rs in descs.items():
    if len(rs) > 1: add("SEO", "medium", "duplicate description on %d pages (%s)" % (len(rs), ", ".join("`%s`" % r for r in rs[:3])))
for rel in sorted(indexable):
    if rel in ("index.html", "en/index.html", "404.html"):
        continue
    if inbound[rel] == 0:
        add("SEO", "medium", "orphan page (no internal link to it): `%s`" % url_of(rel))

# ── security ───────────────────────────────────────────────────────
scripts = collections.Counter()
for rel, h in pages.items():
    for ref in re.findall(r'\b(?:src|href)="(http://[^"]+)"', h):
        if not ref.startswith("http://www.w3.org"):
            add("Security", "high", "mixed content (http://) on `%s`: `%s`" % (rel, ref))
    for src in re.findall(r'<script[^>]+src="(https?://[^"]+)"', h):
        scripts[src] += 1
for src, n in scripts.most_common():
    add("Security", "info", "third-party script on %d page(s): `%s` (check it is current and needed)" % (n, src))
SECRET = r"(sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY|AIza[0-9A-Za-z_-]{35}|xox[abp]-[A-Za-z0-9-]{10,}|eyJhbGciOi[A-Za-z0-9_-]{30,}\.[A-Za-z0-9_-]{20,})"
try:
    out = subprocess.run(["git", "grep", "-nIE", SECRET, "--", ".", ":!docs/WEB_SECURITY_PENTEST_2026-10.md", ":!tools/seo/site_health.py"],
                         cwd=ROOT, capture_output=True, text=True).stdout.strip()
except Exception:
    out = ""
for line in out.splitlines()[:20]:
    add("Security", "high", "possible secret in a tracked file: `%s` (value not shown)" % line.split(":", 2)[0])

# ── live checks (GitHub Action only) ───────────────────────────────
if "--live" in sys.argv:
    def get(u, method="GET"):
        req = urllib.request.Request(u, method=method, headers={"User-Agent": "fotocal-site-health/1.0"})
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k): return None
        op = urllib.request.build_opener(NoRedirect)
        try:
            r = op.open(req, timeout=15); return r.status, dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers or {})
        except Exception as e:
            return None, {"error": str(e)[:80]}
    st, hd = get("http://getfotocal.com/")
    if st not in (301, 308) or not str(hd.get("Location", "")).startswith("https://"):
        add("Security", "high", "http:// does not redirect to https:// (status %s)" % st)
    st, hd = get(SITE)
    hd = {k.lower(): v for k, v in hd.items()}
    if st != 200: add("404s, redirects and sitemap", "high", "home page answers %s" % st)
    page = ""
    try:
        page = urllib.request.urlopen(urllib.request.Request(SITE, headers={"User-Agent": "fotocal-site-health/1.0"}), timeout=15).read().decode("utf-8", "replace")
    except Exception:
        pass
    # A policy set with <meta> in the page counts (GitHub Pages cannot send
    # the header; site health fix of 7 Dec 2026 put the referrer policy there).
    meta_ok = {"referrer-policy": '<meta name="referrer"' in page,
               "content-security-policy": 'http-equiv="Content-Security-Policy"' in page}
    for hname, why in (("strict-transport-security", "HSTS"), ("content-security-policy", "CSP"),
                       ("x-content-type-options", "nosniff"), ("referrer-policy", "referrer policy"),
                       ("permissions-policy", "permissions policy"), ("x-frame-options", "clickjacking")):
        if hname not in hd and not meta_ok.get(hname):
            add("Security", "info", "live response has no `%s` header (%s); GitHub Pages cannot set custom headers, so only a CDN in front could add it" % (hname, why))
    # 150 links a run, a different slice each ISO week, so every external
    # link is checked over a few weeks (fix of 14 Dec 2026; it was always
    # the same first 150).
    import datetime
    links = sorted(external.items())
    per = 150
    slices = max(1, -(-len(links) // per))
    k = datetime.date.today().isocalendar()[1] % slices
    batch = links[k * per:(k + 1) * per]
    add("Live checks", "info", "external links checked this week: %d-%d of %d (slice %d of %d; a new slice each week)" % (k * per + 1, k * per + len(batch), len(links), k + 1, slices))
    for u, where in batch:
        st, _ = get(u, "HEAD")
        if st in (405, 403, None):
            st, _ = get(u)
        if st is None or st >= 400:
            add("Broken links and images", "medium", "external link answers %s: `%s` (on `%s`)" % (st, u, sorted(where)[0]))
else:
    add("Live checks", "info", "not run here (no network to getfotocal.com); the weekly-watchdog GitHub Action runs them with --live")

# ── report ─────────────────────────────────────────────────────────
order = {"high": 0, "medium": 1, "info": 2}
total = sum(len(v) for v in findings.values())
print("# Site health report\n")
print("%d indexable pages, %d HTML files, %d sitemap URLs, %d external links. %d finding(s).\n" % (len(indexable), len(pages), len(sitemap), len(external), total))
for g in ("Broken links and images", "404s, redirects and sitemap", "SEO", "Security", "Live checks"):
    if g in findings:
        print("## %s\n" % g)
        for sev, t in sorted(findings[g], key=lambda x: order[x[0]]):
            print("- **%s** %s" % (sev, t))
        print()
