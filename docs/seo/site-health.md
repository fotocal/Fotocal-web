# Site health: running list

Kept by the weekly routine (runbook §4b, owner's request of 4 Dec 2026).
Every Monday, after the post: run the health check, fix ONE thing (the most
important safe one), and update this file. Big or risky items go under
"Waiting for the owner" and are not touched without his OK.

How the check runs:
- `python3 tools/seo/site_health.py`: the built site (both languages):
  links, images, redirects, sitemap, titles, descriptions, alt text,
  canonical, hreflang, orphan pages, page weight, mixed content, scripts,
  and secrets in tracked files.
- The live half (HTTPS redirect, security headers, external links) runs on
  GitHub every Tuesday in the `weekly-watchdog` workflow (job `live-health`),
  because this session cannot reach getfotocal.com. Read it with
  `gh api repos/fotocal/Fotocal-web/actions/workflows/weekly-watchdog.yml/runs?per_page=1`
  and the job log.
- `python3 tools/check_site.py` and the other runbook checks remain the gate
  for every merge.

Rules: never delete pages, change DNS or the domain, add paid services,
change the design, or change anything outside the repo. Ask first.

## Open

| Found | Problem | Severity | Notes |
|---|---|---|---|
| 2026-12-04 | `https://ciqual.anses.fr/` answered 503 (linked as a source on many dish pages) | medium | Still 503 on 8 Dec. Probably their site refuses automated checks rather than being down; keep the link (it is the official source) and keep watching |
| 2026-12-14 | Competitor facts on the comparison pages last checked 10 Sep (95 days) | medium | Needs a recheck on the makers' own sites, which this session cannot reach; asked the owner (see Waiting) |
| 2026-12-04 | No `Content-Security-Policy` | low | A `<meta http-equiv>` CSP is possible but can break scripts and styles; needs a careful test first |

## Fixed

| Found | Fixed | Problem | How |
|---|---|---|---|
| 2026-11-23 | 2026-11-26 | IndexNow refused every ping (403, key not verified) | New key; Bing accepts (HTTP 200) |
| 2026-12-04 | 2026-12-14 | Live check tested only the first 150 of 531 external links, and flagged the referrer policy we had already set in the page | `site_health.py`: a new slice of 150 links each week, and a policy set with `<meta>` counts |
| 2026-12-14 | 2026-12-14 | check_site crashed on its own stale-data warning | Fixed the `warn()` call |
| 2026-12-04 | 2026-12-07 | No referrer policy on the live site | `<meta name="referrer" content="strict-origin-when-cross-origin">` on every page, added at build time (GitHub Pages cannot send the header) |

## Waiting for the owner

| Found | Item | Why it needs the owner |
|---|---|---|
| 2026-12-14 | Recheck Cal AI, MyFitnessPal and Yazio facts (prices, features) for the comparison pages | Needs their websites, which this session cannot reach: either allow those hosts for this cloud environment, or have the assistant check the pages listed in `tools/compare_data.json` → `checked_at` |
| 2026-12-04 | HSTS, X-Content-Type-Options, X-Frame-Options and Permissions-Policy headers are missing on the live site | GitHub Pages cannot send custom headers. The only way to add them is a CDN in front of the site (for example Cloudflare's free plan), which means changing DNS. Low risk today: the site is static, has no logins and already forces HTTPS. |

## Log

| Date | Built-site findings | Live findings | Fixed this week |
|---|---|---|---|
| 2026-12-04 | 0 (338 indexable pages, 528 external links listed) | 7: CIQUAL source link 503; 6 security headers missing (HTTPS redirect OK; 150 of 528 external links checked) | — (first run, recorded only; fixes start Monday 7 Dec) |
| 2026-12-07 | 0 (339 indexable pages, 529 external links listed) | from the 4 Dec run: 7 (next run Tue 8 Dec) | Referrer policy on every page |
| 2026-12-14 | 0 problems; 1 warning (competitor data 95 days old) | 8 Dec run: CIQUAL 503 + 6 header notes | Live checker: rotating link slices + meta policies count; check_site crash fixed |
