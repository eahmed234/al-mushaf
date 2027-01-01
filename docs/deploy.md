# How the site is deployed

The site (wujuh.app, on Cloudflare Pages) is built and published by GitHub Actions, from the commit
that was pushed. Nobody deploys from a laptop: so the readings always come from the commit, and nothing is published
that did not pass every check.

It has two addresses, and both show the same site. **wujuh.app** (since 2026-12-28) is the one given to people: the links the app
shares, and what the pages say is their own address (`SITE` in `web/src/name.ts`). **al-mushaf.pages.dev** is the one Cloudflare
gives the Pages project: every installed app takes its readings from it (`DEFAULT_ORIGIN` in `web/src/store.ts`), and `deploy`
checks the live index there. So the project is never deleted or renamed, and that address is not sent on to the other.

The site publishes its own `robots.txt` (`web/scripts/site_files.ts` `robots`). The zone's managed `robots.txt` setting
should be off, so that Cloudflare does not put its own text before ours; look at `https://wujuh.app/robots.txt` after a
deploy. This has not yet been checked on the live site.

## The pages

The landing page is at `/`, the app at `/read/`, the page about it at `/about/`, the privacy page at `/privacy/` and where
the books differ at `/decisions/`, built from `web/landing.html`, `web/index.html`, `web/about.html`, `web/privacy.html`
and `web/decisions.html` (`web/vite.config.ts` writes them
there; the app build is the app alone, at its root). The landing page, the about page and the privacy page are written in
Arabic too, at `/ar/`, `/ar/about/` and `/ar/privacy/`, from
the same three files (`web/scripts/landing_html.ts` `arabicPage`, its sentences in `web/scripts/landing_ar.ts`; the build fails on a sentence with no Arabic). `/decisions/` is unlisted: no page links to it, it and its `X-Robots-Tag` in `_headers` ask
not to be indexed, and the service worker leaves it to the network. It is made of `build/reconciled/reconciled.json`
(`python3 -m render.reconciled_data build`) and the published readings ([data.md](data.md#reconciledyaml)). The app was at `/` until
2026-12-27, so the landing page's first script sends on to `/read/`, with its query and hash, a link with a place in it, a
reader with a stored place and an installed app; `/?home` always shows the landing page
([`web/test/routes.test.ts`](../web/test/routes.test.ts)). The manifest's `start_url` is `/read/` and its `id` stays `/`,
so an app installed before is the same app.

Beside the pages the site has, from the same build:

- `sitemap.xml` (every public page in both languages, not `/decisions/`) and `robots.txt`, which allows all and names it.
- `404.html`, in English and Arabic.
- `_headers`, to which the web build adds, for every address, a content security policy (the site's own files,
  WebAssembly, and the pages' inline scripts by their hashes), `X-Frame-Options: DENY`, a permissions policy and an opener
  policy. Cloudflare's own `Access-Control-Allow-Origin: *` is taken away but on `/data/`, where the apps
  fetch. `al-mushaf.pages.dev` and its preview hosts also answer `X-Robots-Tag: noindex`; wujuh.app does not.

## What happens on a push

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) has five jobs:

| Job | Does | Needs |
| --- | --- | --- |
| `tests` | the engine's tests (`cargo test --release`), `./mushaf check`, the whole record and the audit (`./mushaf record check --audit`), the Python tests (`tools/test.py -j 4 --strict`), `checks.ledger` (every ruling read off the books against the engine) and `checks.api` (KFGQPC's eight riwāyāt against it) | |
| `site` | builds from the commit: `./mushaf build` (the packs, options, vectors, page views, stop data and madd data of all twenty for every page layout, with their proof and checks; any error fails the job), `render.shapes`, the verses of the rulings (`render.shawahid_data`), the entries of `/decisions/` (`render.reconciled_data`), then in `web/` the assets (the readings cut into `data/v6/`, every page put together from them again and held to the build, and the landing page's pictures drawn last), `typecheck` and `npm run bundle` (the site from those assets), and `npm run sw-proof` on the site built (the worker in a headless Chrome, below). It stamps `build.json` (commit, time, run) into the site and uploads it as the artifact `site` (14 days), the two proofs as `proof` (90 days), and `build/` with the published assets as `built` (1 day), for `web` | |
| `web` | `npm test` on what `site` built, in six parts at the same time, each on a machine of its own (`npm test -- --part 1/6`; [`web/test/parts.ts`](../web/test/parts.ts) divides them, and its test holds that together they are all of the checks), then the app shells' tests (`npm test` in `mobile/`) | `site` |
| `deploy` | gives the readings their version ([packs.md](packs.md#the-version)): the live one's where the built index is the same but for its `build` stamp (commit and day, new at every build), else the next. Then publishes the artifact `site` with the `wrangler pages deploy` of [`tools/deploy/`](../tools/deploy/package.json)'s lockfile, and checks that the live `data/vN/index.json` is the one it published. The Cloudflare secrets are given to that one step, and the job cannot write to the repository. The index names every file of the readings, of every page layout, with the stops, signs, options, verses and search, so a change to any of them is tagged; a change to the web code alone is not | `tests`, `site`, `web` |
| `tag` | tags the commit `data-vMAJOR.MINOR.PATCH` where `deploy` gave a new number. The only job that may write to the repository; it has no secret | `deploy` |

**A push to a `dependabot/**` branch starts no run of its own**: its pull request does. Dependabot
([`.github/dependabot.yml`](../.github/dependabot.yml)) proposes updates weekly, grouped per ecosystem (GitHub Actions,
npm, cargo, pip). It proposes no new major version; a fix for a known fault is proposed whatever its version.

**A push that changes only documents runs none of it.** The push trigger has `paths-ignore` for `docs/**`, `README.md`,
`STATUS.md`, `mobile/*.md` and `.claude/CLAUDE.md`: nothing builds or tests reads them, and a run would only build and publish the same site again. A push that also changes any other file runs everything, and a pull request is not filtered at all, so a documents-only
change that goes through a pull request is still checked. Where `main` moves on to a documents-only commit while
the run of the commit before it is still going, that run publishes: `deploy` asks GitHub what changed since and goes on where it is
documents alone, for no other run would. (An empty commit starts no run either, so it publishes nothing.)
`tests/test_ci_deploy.py` reads the list: a path that something reads must not be on it.

`deploy` runs only on a push to `main` (not on a branch or a pull request), and only when all the other jobs passed. It
publishes nothing, and passes, when:

- `CLOUDFLARE_API_TOKEN` or `CLOUDFLARE_ACCOUNT_ID` is not set (the notice says so);
- `main` has moved on since the commit by more than documents (the run of the newer commit deploys; a slow run never replaces a newer site);
- the artifact's `build.json` is not of this commit (that one fails).

`tests` and `site` run side by side, then the `web` jobs, then the deploy. A change is live about ten minutes after the push;
one that leaves the engine as it is compiles nothing, and a changed `engine/Cargo.lock` compiles every dependency again, which
takes longer. Deploys run one at a time. Between runs
only `sources/` and the engine's dependencies and compiled state are cached, never `build/`: every job reads and builds the
whole repository, so what is published is what that commit makes.

The readings of all four page layouts are one tree, `data/v6/` ([packs.md](packs.md#what-is-published)). Each layout
has its own `site.json` and āyah indexes, the Madinah print's at the root and the Indo-Pak prints' under
`/indopak13/`, `/indopak16/` and `/indopak15/` ([packs.md](packs.md#the-other-page-layouts)). The fonts, the icons, the manifest, `sw.js`
and `404.html` are served once, at the root, as are the pages and the landing page's pictures (`landing/`). Some
hundreds of files and about 63 MB; Cloudflare Pages allows 20,000 files a site and 25 MiB a file. The readings beside the
twenty are a second tree, `data/v6-ways/` ([packs.md](packs.md#the-readings-beside-the-twenty)), about 9 MB more.

## What to do after a change

```bash
python3 tools/ship.py            # on the laptop: the record, the report, KFGQPC, the tests (--site: the packs and web too;
                                 # web's pages that its cache does not answer are left to CI where they are many, unless --pages)
git push                         # a branch; GitHub reads it all and builds the site
# merge to main once the jobs are green: the run on main deploys
```

If `main` is not protected yet (below) a push straight to `main` does the same: the run on that push deploys it when it
passes. Read the run: Actions → CI → the run → `tag` → the line "tag data-v6.…", or in `deploy` the notice saying why it did not
deploy.

To redeploy a commit (after adding the secrets, or when Cloudflare failed): Actions → CI → the latest run on `main` →
Re-run all jobs. To go back to an earlier site at once: Cloudflare dashboard → Workers & Pages → al-mushaf →
Deployments → the earlier one → Rollback. That is the only way back that does not go through a commit; the next push to
`main` publishes its own build again.

**After a deploy that changes the headers**, open `/`, `/read/`, `/about/` and `/privacy/` on wujuh.app: the browser's
console shows no Content-Security-Policy message. What Cloudflare can inject into or change in a page (analytics, Rocket
Loader, email obfuscation) would be blocked by the policy or would rewrite the `mailto:` links, so those zone features
stay off.

## The service worker and its kill switch

The web build ships `sw.js` (`web/src/sw.ts`, built by `web/vite.config.ts`; its header says what it caches and how a
page and the data it reads stay matched). It lets the site be opened again with no connection. What a deploy means for
a reader who has it:

- It holds the landing page, the app, `/about/` and `/privacy/`, with the Arabic of all but the app, and answers each address
  with its own; also what they need to start, and the licence texts, so that a credit opens offline. The landing page's
  pictures are not held: each is kept once it has been seen. `/decisions/`, `sitemap.xml` and `robots.txt` are left to the
  network.
- A visit with a connection gets the new page at once (the page is network first, three seconds' patience). The new
  worker installs beside the old one and takes over at the next launch, when no page of the site is open; an open page
  is never reloaded.
- Without a connection the reader gets the page of the worker in charge, with that page's own bundles. A worker from
  when the app was at `/` answers `/` with that app until the new one takes over.
- "Keep everything offline" (the Settings tab) asks it for every file of the readings; from then on a new build's files
  replace them by themselves, as for any page it holds (`carryOver`).
- A tab that no worker holds (a first visit, a browser with none) and that after a deploy asks for code of its own build
  that it has not loaded reloads itself, once, and comes back at its place (`web/src/mend.ts`); not with no connection.
- `_headers` sends `sw.js` with `Cache-Control: no-cache` (`web/scripts/assets.mjs`), so a change to it is seen on the
  next visit.

**To switch it off** (a worker that serves something wrong): set `SW_OFF = true` in `web/vite.config.ts` and deploy as
usual. The `sw.js` of that build takes over at once on each reader's next visit, empties the site's caches and
unregisters itself; the pages register none. Leave it on `true` long enough for readers to come by. **Never just delete
`sw.js`**: a browser that cannot fetch the script keeps the worker it has.

To try the worker: `?sw=1` lets a driven browser register it. The app's built-in browser pane does not run service
workers, so use a real browser.

`npm run sw-proof` (in `web/`, on a built `web/dist`) drives the built `sw.js` in a headless Chrome (`CHROME` names
one; exit 3 with none): it serves the site itself, cuts the network, and puts a second build, every bundle renamed, in
the first's place (`web/scripts/sw_proof.ts`). `-- --self-test` gives it broken builds, and passes where each is caught.

## One-time set-up (the maintainer's)

These are settings and secrets of the repository and the Cloudflare account. They are not in git and no session
creates them.

### 1. The Cloudflare token (Pages edit only)

1. Cloudflare dashboard → the profile menu (top right) → **My Profile** → **API Tokens** → **Create Token** →
   **Create Custom Token** (not a template).
2. Name it `al-mushaf GitHub Actions deploy`.
3. **Permissions**: one row only: **Account** · **Cloudflare Pages** · **Edit**. No zone, no user, no other account
   permission.
4. **Account Resources**: Include → **the one account that owns the al-mushaf Pages project** (not "All accounts").
5. Leave client IP filtering and the end date as you like (a token with no end date should be rotated by hand; put the
   date in your calendar if you set one).
6. **Continue to summary** → **Create Token**. Copy the token now: Cloudflare shows it once.
7. The **account ID**: Workers & Pages (the overview, on the right) or the dashboard URL
   `dash.cloudflare.com/<ACCOUNT_ID>/…`.

The token can publish and delete deployments of the account's Pages projects, nothing else. If it leaks, roll it in the same
page (**Roll**) and replace the secret.

### 2. The two secrets

GitHub → the repository → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**, twice:

| Name | Value |
| --- | --- |
| `CLOUDFLARE_API_TOKEN` | the token from step 1 |
| `CLOUDFLARE_ACCOUNT_ID` | the account ID |

The names must be exactly these; the workflow reads them as the environment variables wrangler expects. Then re-run the
latest run on `main` (above): `deploy` should deploy and print the tag.

### 3. The rule for `main`

GitHub → **Settings** → **Rules** → **Rulesets** → **New ruleset** → **New branch ruleset** (or **Settings → Branches →
Add branch protection rule** with the same fields):

1. Name `main`; **Enforcement status**: Active.
2. **Target branches** → Add target → **Include default branch**.
3. Tick **Restrict deletions** and **Block force pushes**.
4. Tick **Require status checks to pass**, then **Add checks** and add exactly these (they are in the list once a run
   has finished; `deploy` and `tag` are not among them, they must not be required):
   `tests`, `site`, `web (1)`, `web (2)`, `web (3)`, `web (4)`, `web (5)` and `web (6)`.
5. Leave **Require branches to be up to date before merging** off for now (the run on `main` builds the merged commit
   anyway, and `deploy` runs only if that passes).
6. Leave **Require a pull request before merging** off unless every change should go through one. A
   required status check already means a commit reaches `main` through a pull request whose checks passed, so with
   this rule the maintainer's own direct push is refused too: to keep one, add yourself (role **Repository admin**) to the
   **Bypass list**, "For pull requests only" if you want the pull request path to stay the default.
7. **Create**.

After this, a change to `main` is a pull request whose jobs already built, proved and tested it, and merging
it starts the run that deploys.

### 4. The site's name

wujuh.app is a zone of the same Cloudflare account and a custom domain of the Pages project (Workers & Pages → al-mushaf →
**Custom domains**), which makes its DNS record and its certificate. In the zone:

- **Caching → Configuration → Browser Cache TTL** is **Respect Existing Headers** (set 2026-12-28). The default, four hours, replaces the
  site's own rule for scripts and icons: `sw.js` came with `max-age=14400` in place of `no-cache`.
- **www.wujuh.app** only sends on to the same page of wujuh.app, so that a reader's place and bookmarks are in one site: a proxied
  `CNAME` from `www` to `wujuh.app` (DNS → Records), and the redirect rule "www to wujuh.app" (Rules → Redirect Rules), 301 from
  `http*://www.wujuh.app/*` to `https://wujuh.app/${2}`. It is not a custom domain of the Pages project.
- **Auto-renew** on, where the name was bought. If it lapses the links stop working, but no app loses its updates.
- **Real user monitoring is off** (Speed → Real user monitoring → "Disable completely", set 2026-12-28). A new zone has it on, and
  it puts Cloudflare's analytics script (`static.cloudflareinsights.com/beacon.min.js`) into every page; the site says it runs
  no analytics, so it stays off. A page opened in a browser must ask no host but the site's own.
- **Email Routing** is on (set 2026-12-28): `support@wujuh.app`, the address the site, the apps and the store listings give, is
  sent on to the maintainer's own mailbox by a routing rule (Email → Email Routing → Routing rules), and the zone has the
  `MX` and SPF records Cloudflare adds for it. It only receives. `npx wrangler email routing rules list wujuh.app` shows the rule.

### Optional

- A GitHub **environment** `production` with the two secrets in it (and you as required reviewer) turns every deploy
  into a button; then add `environment: production` to the `deploy` job. It was left out so the workflow works with
  repository secrets alone.
- A second owner for the Cloudflare account and the GitHub repository, with recovery codes stored apart.

## What is checked, and what is not

| | Checked before the site is published |
| --- | --- |
| The packs are of the commit | built from nothing in the same run; `build.json` names the commit and is checked by `deploy` |
| The packs hold | `./mushaf build`'s proof: random choices of every page against the engine, and the page's rows over their combinations |
| The stop data holds | `./mushaf build`'s checks: sampled pages of each rāwī read again from whole passages, the names and the contradictions over all of it |
| KFGQPC | `checks.api --all`: every sūrah of the eight riwāyāt it prints. `tools/ship.py` runs the same. `checks.usul_debt`, run by hand, sorts what is left for reading |
| The web client | typecheck and `vite build` in `site`; `npm test` (every page view and shape) in `web`, on the files the site is made of |
| The text did not move unseen | `./mushaf record check --audit` in the `tests` job (a condition of `deploy`) |
| The published readings are the build's | `npm run assets` in `site`: every page of every rāwī put together from them is the built one, and the folder is what its index says ([packs.md](packs.md#checking)) |
| The live site is the build | after the publish, the live `data/vN/index.json` equals the built one |
| The built `sw.js` works in a browser | `npm run sw-proof` in `site`, with its `--self-test`: offline, the pages and a page read before open again; a new build's worker waits while a page is open, which still gets its own bundles, and takes over once none is |
| A tab open across a deploy mends itself | `web/test/mend.test.ts` in `web`: one reload for a lazy load that failed, not a second, none with no connection, none in the app (the decision and its wiring; no browser) |

Not checked: the reload of such a tab in a browser, the worker in any browser but Chrome, a file of the readings still on
its way when `sw.register.ts` tells a new worker what the page has loaded (it is kept only once asked for again), and the
tests that need the books (`tests/ci_skips.txt`), which `tools/ship.py` runs on the laptop.
