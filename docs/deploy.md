# How the site is deployed

The site (al-mushaf.pages.dev, on Cloudflare Pages) is built and published by GitHub Actions, from the commit
that was pushed. Nobody deploys from a laptop: `npm run deploy` in `web/` only prints this and fails.
Why: until 2026-12-17 the site was built on one laptop from an incremental `build/`, and nothing checked that the tree
was clean, that CI had passed, or that the packs came from the commit being deployed
([audit-2026-12-17.md](audit-2026-12-17.md) §2, option B).

## What happens on a push

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) has five jobs:

| Job | Does | Needs |
| --- | --- | --- |
| `python` | the whole test suite (`tools/test.py --strict`) | |
| `record` (10 parts) | the whole record, every rāwī and sūrah (`tools/recorded.py check`) | |
| `web` | `npm run typecheck`: the quick answer before `site` is done | |
| `site` | builds from nothing, in this order: the packs (`render.pack build`, 0 errors), the vectors, the proof (`render.pack prove`, 0 failures), the page views, the stop data and its checks, the madd data and its check, `checks.api` (KFGQPC's eight riwāyāt against the engine), then in `web/` the assets, `typecheck`, `npm test` and `npm run build`. It stamps `build.json` (commit, time, run) into the site and uploads it as the artifact `site` (14 days) and the proofs as `proofs` (90 days) | |
| `deploy` | publishes the artifact `site` with `wrangler pages deploy`, then checks that the live `pack/vN/index.json` is the built one, and tags the commit `pack-vN-DATE` (`.2`, `.3` … for a second one the same day UTC) when the packs changed: the built index, without its `build` stamp (commit and day, new at every build), differs from the live one. Stop-data, madd-data or web-only changes get no tag | `python`, `record`, `web`, `site` |

`deploy` runs only on a push to `main` (not on a branch or a pull request), and only when all four jobs passed. It
publishes nothing, and passes, when:

- `CLOUDFLARE_API_TOKEN` or `CLOUDFLARE_ACCOUNT_ID` is not set (the notice says so);
- `main` has moved on since the commit (the run of the newer commit deploys; a slow run never replaces a newer site);
- the artifact's `build.json` is not of this commit (that one fails).

The `site` job takes about 37 minutes on GitHub's 4-core runner (first full run, 2026-12-18): packs 14, vectors and
validity 1, proof 2, page views 8 (all twenty ruwāt, every page: 12,080 views, since web's tests name pages of single
ruwāt by hand), stop data 7, madd data under 1, `checks.api` under 1, web's tests 4, the build under 1. The `record` matrix takes less.
Web's `npm test` ran 200 tests there: 194 passed, 6 skipped: five need a side file of past work ("no side file", under `build/`) and one
needs `dist-app/` (`npm run build:app`). Deploys run one at a time. The `site` job keeps nothing between runs (not `build/`, not the reach state): it reads the
whole repository each time, so what is published is what that commit makes.

## What to do after a change

```bash
python3 tools/ship.py            # on the laptop: the record, the report, KFGQPC, the packs, the proof, the tests
git push                         # a branch; GitHub reads it all, and the site job builds the site
# merge to main once the jobs are green: the run on main deploys
```

If `main` is not protected yet (below) a push straight to `main` does the same: the run on that push deploys it when it
passes. Read the run: Actions → CI → the run → `deploy` → the line "tag pack-v5-…" or the notice saying why it did not
deploy. Record the deploy in STATUS's Site row (commit and tag).

To redeploy a commit (after adding the secrets, or when Cloudflare failed): Actions → CI → the latest run on `main` →
Re-run all jobs. To go back to an earlier site at once: Cloudflare dashboard → Workers & Pages → al-mushaf →
Deployments → the earlier one → Rollback. That is the only way back that does not go through a commit; the next push to
`main` publishes its own build again.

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
   has finished; `deploy` is not one of them, it must not be required):
   `python`, `web`, `site`, and `record (1)` … `record (10)`.
5. Leave **Require branches to be up to date before merging** off for now (the run on `main` builds the merged commit
   anyway, and `deploy` runs only if that passes).
6. Leave **Require a pull request before merging** off until agents push under their own identity (audit option C). A
   required status check already means a commit reaches `main` through a pull request whose checks passed, so with
   this rule the maintainer's own direct push is refused too: to keep one, add yourself (role **Repository admin**) to the
   **Bypass list**, "For pull requests only" if you want the pull request path to stay the default.
7. **Create**.

After this, a change to `main` is a pull request whose `site` job already built, proved and tested it, and merging
it starts the run that deploys.

### Optional

- A GitHub **environment** `production` with the two secrets in it (and you as required reviewer) turns every deploy
  into a button; then add `environment: production` to the `deploy` job. It was left out so the workflow works with
  repository secrets alone.
- A second owner for the Cloudflare account and the GitHub repository, with recovery codes stored apart (audit §4).

## Evidence that CI's build is the laptop's

On 2026-12-18 the `site` job built the packs of a commit from nothing, and every bundle and catalogue the index names (1,520
bundles, the options catalogues) was byte-identical to the site then live, which had been built on the laptop from its
incremental `build/` of the same data. The two indexes differed only in `build`, the stamp the build adds. So the first CI
deploy changes nothing a reader sees unless the commit changed it.

## What is checked, and what is not

| | Checked before the site is published |
| --- | --- |
| The packs are of the commit | built from nothing in the same run; `build.json` names the commit and is checked by `deploy` |
| The packs hold | `prove`: random choices against the engine and the relation (the default draws; `render.pack prove --all` is for by hand) |
| KFGQPC | `checks.api`: sūrahs 1-3 of the eight riwāyāt it prints (the default of the check). `checks.usul_debt`, every sūrah, is `tools/ship.py`'s step |
| The web client | typecheck, `npm test`, `vite build` |
| The text did not move unseen | the `record` job (not a condition of the build; of the `deploy` job) |
| The live site is the build | after the publish, the live `pack/vN/index.json` equals the built one |

Not checked: that the site's web code (not the packs) is what a reader's cached page runs (a deploy breaks open tabs
until they reload), and the 35 tests that need private inputs (`tests/ci_skips.txt`), which `tools/ship.py` runs on
the laptop.
