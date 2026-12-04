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
| 2026-12-04 | Live checks (HTTPS redirect, security headers, external links) not run yet | info | First run on GitHub: Tuesday 8 Dec |

## Fixed

| Found | Fixed | Problem | How |
|---|---|---|---|
| 2026-11-23 | 2026-11-26 | IndexNow refused every ping (403, key not verified) | New key; Bing accepts (HTTP 200) |

## Waiting for the owner

| Found | Item | Why it needs the owner |
|---|---|---|

## Log

| Date | Built-site findings | Live findings | Fixed this week |
|---|---|---|---|
| 2026-12-04 | 0 (338 indexable pages, 528 external links listed) | not run yet | — (first run; checker tested against a deliberately broken page) |
