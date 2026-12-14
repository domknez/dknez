# domagoj-knez.dev

One-page personal site. Static: no build step, no framework, no dependencies.

```
index.html          the page
privacy.html        privacy notice and company details
404.html
robots.txt          allows search engines and AI crawlers
sitemap.xml
llms.txt            plain-text brief for language models
CNAME               knez.dev
assets/
  styles.css
  main.js
  portrait.jpg
  og.png            1200x630 social preview card
tools/
  make-og.py        regenerates og.png (uv run tools/make-og.py)
  make-cv.py        builds the CV PDF into build/cv/, which is never published
  cv-variants.example.json
                    format of CV variants; the real recipes are in
                    tools/cv-variants.json, which is not committed
  fonts/            Urbanist and JetBrains Mono as static TTF weights,
                    used by make-cv.py and make-og.py so they match the site
```

## Run locally

```sh
python3 -m http.server 8000   # then open http://localhost:8000
```

## DNS

knez.dev is registered at Namecheap; DNS is served by Cloudflare (nameservers
`dell` / `sean.ns.cloudflare.com`). The GitHub Pages A records and the `www`
CNAME are **DNS only** (grey cloud) on purpose — GitHub issues and renews the
certificate and must see its own IPs. Proxying them would break that.

## Deploy to GitHub Pages

1. Push to a repo. For `https://<user>.github.io` name the repo `<user>.github.io`; any other name serves at `https://<user>.github.io/<repo>/`.
2. Settings -> Pages -> Source: *Deploy from a branch*, branch `main`, folder `/ (root)`.
3. `.nojekyll` is already here so Jekyll does not touch the files.

### Custom domain

`CNAME` already contains `knez.dev`. Records live in Cloudflare (see DNS above):

| Type | Host | Value |
| --- | --- | --- |
| A | @ | 185.199.108.153 |
| A | @ | 185.199.109.153 |
| A | @ | 185.199.110.153 |
| A | @ | 185.199.111.153 |
| CNAME | www | `<user>.github.io.` |

Delete Namecheap's default *URL Redirect* / parking records first, or the A records will not take. Then GitHub -> Settings -> Pages -> Custom domain -> `knez.dev`, wait for the DNS check, and tick **Enforce HTTPS**.

`.dev` is on the HSTS preload list, so it is HTTPS-only by design — do not link to `http://` anywhere.

### After the domain resolves

- Google Search Console: add `knez.dev`, verify by DNS TXT, submit `https://knez.dev/sitemap.xml`
- Bing Webmaster Tools: import from Search Console in one click (this also feeds DuckDuckGo, which uses Bing's index)

## Before going live

- [x] `assets/portrait.jpg`
- [x] `assets/og.png` — regenerate with `uv run tools/make-og.py` if the photo or the strapline changes

- [ ] GitHub and LinkedIn URLs in the contact section (currently `github.com/domknez`, `linkedin.com/in/dknez`)
- [ ] Bump `lastmod` in `sitemap.xml` when you change the page

## SEO and AI search

- `robots.txt` allows every mainstream crawler and explicitly allows AI crawlers (GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended, Applebot-Extended, CCBot and others) so the site can be indexed *and cited* by AI answers.
- `sitemap.xml` — one URL; bump `lastmod` when the content changes materially.
- `llms.txt` — a plain-text brief for language models at `/llms.txt`, following the llmstxt.org convention: stack, projects, education, availability, all as flat facts. Keep it in sync with the page.
- JSON-LD `@graph` in `index.html`: `WebSite`, `ProfilePage`, `Person` and `Organization` (CoreTech). This is what feeds knowledge panels and gives AI answers something unambiguous to quote. Validate at <https://validator.schema.org/>.
- All content is server-rendered HTML with real `h1`/`h2`/`h3` structure — no JavaScript needed to read the page, which is what most AI crawlers require.
- No email address in the markup, so it is also absent from structured data on purpose.

## Building the CV

The site publishes no CV. `tools/make-cv.py` builds it into `build/cv/`, which is
ignored and never deployed; jobs-scanner keeps it from there and sends it out.

```sh
uv run tools/make-cv.py                     # build/cv/main.pdf
uv run tools/make-cv.py --upload <url>      # and add it to jobs-scanner as "Main"
```

That makes the site the only public source of these facts, which is why every
claim in a CV has to appear on the page or in `llms.txt`: jobs-scanner checks each
CV against both on upload, and a recruiter reading the two side by side would see
any gap.

It draws the CV with ReportLab using the same fonts and palette as the site, so the PDF and the page look like one thing. Text stays selectable and the fonts are embedded.

Both scripts in `tools/` carry their dependencies in a PEP 723 header, so `uv`
builds a throwaway environment per script and nothing lands on the host Python.
`reportlab` is pinned: the page is laid out by hand and a renderer change would
move it.

It lays out in one flowing column and breaks to a second page automatically if the content grows; page numbers only appear when there is more than one page.

## IndexNow

`29f239836caba5dbf0ed709c34f2a9c1.txt` at the site root is the IndexNow verification key. Submitting a URL
tells Bing, DuckDuckGo, Yandex, Seznam and Naver to recrawl immediately instead
of waiting for their own schedule. Google does not participate.

```sh
curl -X POST https://api.indexnow.org/indexnow \
  -H 'Content-Type: application/json' \
  -d '{"host":"knez.dev","key":"29f239836caba5dbf0ed709c34f2a9c1","keyLocation":"https://knez.dev/29f239836caba5dbf0ed709c34f2a9c1.txt","urlList":["https://knez.dev/"]}'
```

Do not delete the key file — the endpoint fetches it to prove you own the domain.

## Visitor counter (`worker/`)

A Cloudflare Worker at `count.knez.dev` with a D1 database. The page POSTs
`/hit` once per load; the Worker counts a visitor at most once per day using
`sha256(secret | date | ip | user-agent)` — no cookie, unlinkable across days,
rows purged after 48 h — and ignores crawlers via Cloudflare's verified-bot
flag plus a user-agent pattern. `GET /count` returns `{ total, today }`.
Each counted visitor also adds one to daily totals in the `stats` table:
country (`request.cf.country`), referring host (the page sends
`document.referrer`'s host name as the POST body) and device type. Read them
with `npx wrangler d1 execute knez-counter --remote --command "SELECT dim, val,
SUM(n) n FROM stats GROUP BY dim, val ORDER BY dim, n DESC"`.
Browsers with Do Not Track or Global Privacy Control are shown the number but
not counted.

First deploy, from `worker/`:

```sh
npx wrangler login                       # opens a browser, once
npx wrangler d1 create knez-counter      # paste the database_id it prints into wrangler.toml
npx wrangler d1 migrations apply knez-counter --remote   # also after adding a migration
openssl rand -hex 32 | npx wrangler secret put SALT
npx wrangler deploy                      # also creates the count.knez.dev DNS record
```

Later deploys are just `npx wrangler deploy`. Check it with
`curl https://count.knez.dev/count`.

## Notes

- **Theme** follows the OS by default; the toggle sets an explicit choice in `localStorage`. The inline script in `<head>` applies it before first paint, so there is no flash.
- **Email** never appears as one string in the HTML. `main.js` assembles `mailto:` from `data-u` / `data-d` at runtime. Stops regex scrapers, not headless browsers. If the domain is behind Cloudflare, leave Scrape Shield -> *Email Address Obfuscation* on as well.
- **Fonts** are self-hosted in `assets/fonts/` (Urbanist and JetBrains Mono, latin and latin-ext woff2 from Google Fonts), so no visitor IP goes to a font CDN. The `@font-face` rules sit at the top of `styles.css`.
- **Analytics** — Cloudflare Web Analytics, cookieless, added by a small inline script at the end of each page (the zone is DNS only, so Cloudflare cannot inject it). The script skips loading it when the browser sends Do Not Track or Global Privacy Control, as the visit counter does. The token is public by design. It only reports visits to knez.dev, not localhost.
- **Privacy** — `privacy.html` is the GDPR notice and the company details CoreTech has to publish. Update it whenever a new service touches visitor data.
- **Brand** is the coretech Fold mark: one band folded twice into a C. It lives once in `index.html` as an SVG `<symbol id="fold">`; each place that shows it sets `--mf` (front of the band) and `--mb` (back) in CSS.
- **Colours** are bordeaux tone on tone: bordeaux `#8E1F2F`, oxblood `#2B0811`, wine `#62111F`. Light is the default; dark follows the OS unless the toggle says otherwise. Both sets of tokens sit at the top of `styles.css`.

## CV variants

`uv run tools/make-cv.py --variant <name>` builds a variant into
`build/cv/<name>.pdf`. A variant only reorders, re-frames and expands what the
site already says, so nothing in it contradicts knez.dev. With
`--upload <jobs-scanner URL>` the PDF is added to jobs-scanner, which checks every
claim in it against the site. Without `--variant` the main CV goes up as "Main",
with no focus to match jobs on. `--list` shows the variants.

