# Faster Climbing App — v3 Tech Spec & Development Plan

_Drafted 2026-12-06. Living document: update the status column as phases land._

## 1. Goals

| # | Goal | What "done" looks like |
|---|------|------------------------|
| G1 | **Understand Bicep at a solution-architect level** | All Azure resources are defined in `infra/` (written by Claude) and deployed from a pipeline. I can explain what Bicep can and can't do, where templates live, how they're parameterised, reused and governed, and how a change flows from PR → `what-if` → deployment. I've watched the environment be deleted and rebuilt from code. Writing and debugging Bicep myself is **not** a goal. |
| G2 | **Move to a new personal Azure account** | Everything runs in a subscription that isn't tied to my university identity. The old resources are decommissioned and the data is migrated. |
| G3 | **Make it great for two people at Urban Climb Blackburn** | Logging an attempt on a phone, mid-session, takes no more than about 3 taps and 10 seconds. My buddy and I can see each other's progress on the same routes. |
| G4 | **Clean, interview-ready repo** | One repo, one source of truth, no committed venvs, no hard-coded URLs, CI on every push. |

Non-goals for now: other gyms or companies, public sign-up, a native mobile app, and automating route scraping (Power Automate / Cliffhanger).

## 2. Current state (audited 2026-12-06)

### 2.1 Where the code actually lives

The latest code is **not** in this local checkout. This checkout's `main` is 26 commits behind `origin/main`, and it still holds the April 2025 version (login/register only).

| Location | What it holds | Last change |
|---|---|---|
| `origin/main` (GitHub, public) | React frontend only. Deployed to Static Web Apps (SWA) by the `jolly-river` workflow | 2025-06-15 |
| `origin/isolated-backend-deployment` | Python Functions backend only (`attempts`, `routes`, `login_user`, `register_users`, `misc_additions`) | 2025-06-15 |
| `origin/unified-dev` | Combined FE+BE dev branch, manually merged into the two above | 2025-06-15 |
| `../../ReactApp-main`, `ReactApp-isolated-backend`, `ReactAppWindsurf`, `tmp` | Untracked working copies of the same code (one contains `To_do_list.txt`) | Jun–Jul 2025 |
| `../database creation files/` | `database_creation.sql` (14 tables) + seed CSVs, **not in any repo** | 2025-05-29 |
| `../../Flask App/` | v1 Flask app (history only) | 2024–25 |

### 2.2 Live architecture (as deployed today, on the university-linked subscription)

```
 Phone browser
     │
     ▼
 Azure Static Web App (Free)  jolly-river-00b004d00.6.azurestaticapps.net
     │  React 19 (CRA), API base URL hard-coded in ~10+ fetch calls
     │  cross-origin (CORS) ─────────────┐
     ▼                                   ▼
                    Function App "climbing-backend-functions"
                    Python, v1 programming model (function.json), pymssql
                    CORS headers hand-written in every function
                                         │ SQL auth (DB_USER / DB_PASS app settings)
                                         ▼
                              Azure SQL Database (serverless, auto-pause)
```

Everything was created by clicking in the portal. There is no IaC.

Health check on 2026-12-06: the SWA returns 200. The API's **first** call returned 500 and the next calls returned 200. That points to the database waking from auto-pause or a Functions cold start. At the gym this means the first action after a break fails.

### 2.3 Issues found

**Security (fix during the rebuild):**
1. **No real authentication after login.** `attempts`, `routes` and other endpoints trust an `X-Username` header or a `?username=` query param. Anyone who knows the API URL can read or write anyone's data. (`api/attempts/__init__.py`)
2. **`login_user` logs the raw request body**, which includes the plaintext password, to App Insights / logs.
3. Passwords use a single round of SHA-256 with a salt. Upgrade to argon2/bcrypt, and rehash each user on their next login.
4. API errors return `str(e)` to the client, which leaks SQL and driver details.
5. The DB uses SQL username/password auth. Replace it with managed identity, so no DB password exists anywhere.

**Repo hygiene:**
- A full Python 3.8 virtualenv is committed (`ReactApp/Lib/site-packages`, ~1,600 files), along with `__pycache__` files.
- There are two conflicting deploy workflows on push to `main`. `deploy.yml` uses Node 16 and passes DB secrets as build env vars, which do nothing at runtime.
- The frontend and backend are split across branches and folders. The schema and seed data live outside git.
- Create React App is deprecated. Move to Vite.
- There are no tests.

**Checked and fine:** the tracked `.env` only contains `WDS_SOCKET_*` dev-server settings. A quick history search (`DB_PASS=`) found no committed DB credentials. Run a proper scan (e.g. `gitleaks`) in Phase 1 anyway, because the repo is public.

### 2.4 What's good and worth keeping
- The schema is sound: normalised, with `GradeOrder` for comparing grades across systems, routes archived via `Existing` rather than deleted, and `Urban Climb, Blackburn` already seeded.
- The "projects" query (hardest unsent route+mode combos, with best result via `OUTER APPLY`) is the most valuable feature. Keep it and build on it.
- The v1 → v2 → v3 progression is a good story for interviews.

## 3. Target architecture (v3)

```
 GitHub repo (monorepo)
   frontend/  api/  db/  infra/  .github/workflows/
        │  GitHub Actions, OIDC federated login (no long-lived Azure secrets)
        ▼
 ┌──────────────── rg-climbing-prod (australiaeast) ───────────────┐
 │  Static Web App (Free) ── React (Vite) ── VITE_API_BASE         │
 │        │ CORS allow-list set in Bicep, not in code              │
 │        ▼                                                        │
 │  Function App (Flex Consumption, Python 3.12, v2 model)         │
 │     ├─ system-assigned managed identity ──► Azure SQL (Entra)   │
 │     ├─ Storage account (deployment + runtime, identity-based)   │
 │     └─ App Insights ──► Log Analytics workspace                 │
 │  Azure SQL logical server (Entra-only auth)                     │
 │     └─ Database using the **free offer** (useFreeLimit, AutoPause) │
 │  Budget + alert (email when spend > A$5)                        │
 └─────────────────────────────────────────────────────────────────┘
```

**Key decisions (recommendations; open to change):**

| Decision | Recommendation | Why |
|---|---|---|
| Backend hosting | **Standalone Function App on Flex Consumption** (not SWA managed functions) | SWA managed functions don't support managed identity, so DB passwords would come back. A standalone app also gives far more Bicep to learn: plan, storage, App Insights, identity, role assignments. The Linux Consumption plan is being phased out in favour of Flex. |
| CORS | Configure `siteConfig.cors.allowedOrigins` in Bicep from the SWA's output hostname | This removes the hand-written CORS headers that caused the v2 pain. The SWA URL feeds straight into the Function App config in one deployment. |
| Database | **Azure SQL free offer** (`useFreeLimit: true`, `freeLimitExhaustionBehavior: 'AutoPause'`) | $0 at our usage, same T-SQL, so the schema and queries carry over. Mitigate auto-pause with a retry-with-backoff in the DB layer and a "wake" ping when the app opens. |
| DB auth | Entra-only + Function App managed identity | No secrets. Shows a pattern employers look for. |
| App auth | Keep username/password, but issue a **signed session token** (JWT, HS256) on login. The API derives the user from the token and never from a header or param. The signing secret goes in Key Vault, referenced from app settings. | Smallest change that actually closes issue #1. Adds Key Vault to the Bicep. |
| Frontend | SWA Free, migrate CRA → Vite, one `api.js` client using `VITE_API_BASE` | Removes the ~10 hard-coded URLs. Faster builds. |
| CI/CD auth | GitHub OIDC → user-assigned identity with federated credential (also defined in Bicep) | No publish profiles or client secrets in GitHub. |
| Region | `australiaeast` | Closest to Melbourne. **Verify** Flex Consumption + SQL free offer availability there at build time. |

**Expected cost:** about $0–2/month. SWA Free, Flex Consumption's free grant, the SQL free offer, App Insights under 5 GB, and a few cents of storage cover it. Because the design fits free tiers, **startup credits are a bonus, not a dependency**. Microsoft for Startups eligibility rules change often, so check them when applying. The fallback is a standard Azure free account.

## 4. Bicep layout and learning path

```
infra/
  main.bicep               # targetScope = 'subscription'; creates RG, calls modules
  main.prod.bicepparam
  bicepconfig.json         # linter rules turned up to 'error'
  modules/
    budget.bicep           # 1st: tiny, subscription-scoped, immediately useful
    monitoring.bicep       # Log Analytics + App Insights; outputs connection string
    staticWebApp.bicep     # outputs defaultHostname
    keyVault.bicep         # RBAC mode; JWT secret
    sql.bicep              # server (Entra admin), free-offer database
    functionApp.bicep      # Flex plan, storage, MI, role assignments, CORS, app settings
    githubOidc.bicep       # user-assigned identity + federatedIdentityCredential + roles
```

### How the Bicep work is run

Claude writes and debugs all the Bicep. My role is **architect-reviewer**. Every infra change follows the same visible loop:

1. **Brief:** Claude explains in plain terms what the module does and why it's designed that way: trade-offs, security, cost.
2. **Read-through:** I skim the `.bicep` file with Claude's annotations, at the level of "what resources, what connects to what, what's parameterised". I don't read it line by line.
3. **`what-if` preview:** Claude runs it and I eyeball the diff of exactly what Azure will create, change or delete. **This is the approval gate.**
4. **Deploy:** only after I say go. Then a quick look at the result in the portal.
5. **Re-run unchanged:** this shows idempotence (zero changes), which is the core promise of declarative IaC.

### What each module demonstrates (architect-level takeaways)

| Step | Module | What it shows about Bicep |
|---|---|---|
| 1 | `budget` | Governance as code: cost guardrails are deployed like any other resource. Deployment scopes (subscription vs resource group). |
| 2 | `main` + RG | **Composition:** one entry point calls reusable modules. `.bicepparam` files give one template many environments (dev/prod). |
| 3 | `monitoring` | Dependencies are inferred from references. Bicep works out the deploy order, so nobody writes it by hand. |
| 4 | `staticWebApp` | **Outputs feed inputs:** the SWA's URL flows into the API's CORS setting automatically, with nothing copied and pasted. |
| 5 | `keyVault` | Secrets handling: `@secure()` params, RBAC role assignments, and why secrets never appear in templates or logs. |
| 6 | `sql` | Security posture expressed declaratively (Entra-only auth, firewall). Cost options such as the free offer are just properties. |
| 7 | `functionApp` | Passwordless architecture: managed identity plus role assignments replace connection strings. |
| 8 | `githubOidc` | Even the pipeline's own access to Azure is defined in code, with least privilege. |
| 9 | Platform patterns | **Reuse at scale:** Azure Verified Modules (Microsoft's official module library), private module registries (sharing modules across teams), template specs, and **deployment stacks** (managing a whole environment as one unit, with deletion protection). Plus a demo of what Bicep *can't* do (data, in-database users) and where scripts or pipelines take over. |

At least once, we tear down the whole resource group and rebuild it from code. That's the most convincing demonstration of what IaC buys you.

### Deliverable for job conversations

`docs/BICEP_ARCHITECT_NOTES.md`, written by Claude as we go. One page covering: what Bicep is vs ARM / Terraform / clicking in the portal, how this repo's templates are structured and reused, the deployment flow, governance and security patterns used, and limitations hit. It's a talking-points sheet rather than a tutorial.

**Things Bicep can't do alone** (scripted separately in `db/`):
- `CREATE USER [func-app-name] FROM EXTERNAL PROVIDER` plus role grants inside the database, which is T-SQL.
- Loading data (bacpac import or seed scripts).

## 5. Phased plan

### Phase 0: Rescue and inventory (do first; the old account could lose access)
- [x] `az login` to the **old** university-linked account. `az resource list` → `docs/legacy-inventory.md` (resource names, SKUs, regions, app setting **names only**). _Done 2026-12-06._
- [ ] Export the database: SqlPackage `/Action:Export` to a local `.bacpac` (install with `dotnet tool install -g microsoft.sqlpackage`). Store it **outside git**, because it holds user data and password hashes. Record row counts per table.
- [ ] Also export the schema script (`/Action:Extract` → dacpac or script) to diff against `database_creation.sql`.

### Phase 1: Consolidate the repo
- [ ] Tag the current state: `v2-frontend-final` (origin/main) and `v2-backend-final` (isolated-backend-deployment).
- [ ] New branch `v3`: monorepo layout `frontend/` (from origin/main), `api/` (from isolated-backend), `db/` (schema + seed CSVs + migration scripts), `infra/`, `docs/`.
- [ ] Delete the committed venv, `__pycache__`, `deploy.yml`, and the old `api/` from this branch. Fix `.gitignore` (`local.settings.json`, `.venv`, `*.bacpac`).
- [ ] Run `gitleaks detect` over the full history.
- [ ] Add `CLAUDE.md` (layout, commands, conventions, link to this plan).
- [ ] Archive or delete the untracked sibling copies once their content is confirmed to be in git (`To_do_list.txt` → GitHub issues or `docs/backlog.md`).

### Phase 2: New Azure account and Bicep foundations
- [ ] *(Me, manual)* Create a personal Microsoft account and Azure subscription. Apply for credits if eligible. Install the Bicep VS Code extension (`ms-azuretools.vscode-bicep`, not currently installed) and run `az bicep install`.
- [ ] Bicep steps 1–6 from §4: budget, RG, monitoring, SWA, Key Vault, SQL.
- [ ] Claude deploys from this machine, showing the `what-if` and waiting for my approval each time. No pipeline yet.

### Phase 3: Data migration
- [ ] Import the bacpac into the new free-offer database. Check row counts against Phase 0.
- [ ] Run `db/grant-function-identity.sql` after the Function App exists (Phase 4).

### Phase 4: Backend modernisation
- [ ] Migrate to the **Python v2 programming model**: a single `function_app.py` with blueprints per area (`auth`, `routes`, `attempts`, `reference`).
- [ ] New `db.py`: managed identity token auth (pyodbc with access token, or Microsoft's `mssql-python` driver; evaluate both), retry-with-backoff for auto-pause wake-up, one shared connection helper.
- [ ] JWT issue/verify. Every endpoint derives `username` from the token. Remove `X-Username` and `?username=`.
- [ ] Remove password and body logging. Return generic 500s and log details server-side only. Upgrade hashing to argon2 with rehash-on-login.
- [ ] Delete hand-written CORS code, because CORS now comes from Bicep.
- [ ] `pytest` coverage for the attempt-numbering and projects logic.
- [ ] Bicep step 7: `functionApp` module; deploy the API.

### Phase 5: Frontend modernisation
- [ ] CRA → Vite. A single `src/api.js` with `VITE_API_BASE`, token handling, and 401 → logout.
- [ ] Mobile-first layout pass (see §6).

### Phase 6: CI/CD
- [ ] Bicep step 8: `githubOidc` module; add the federated credential.
- [ ] `infra.yml`: on PR → lint + `what-if`, posted as a PR comment. On `main` → deploy.
- [ ] `api.yml` / `web.yml` with path filters, so each deploys only when its folder changes.
- [ ] A GitHub `production` environment with a required reviewer (me) for infra deploys.

### Phase 7: Cut-over and decommission
- [ ] Final delta export/import, if any data changed since Phase 3.
- [ ] My buddy and I switch to the new URL (optionally a custom domain on SWA Free).
- [ ] After two weeks of use: delete the old resources from the university subscription.
- [ ] Update `climbing_app_SUMMARY_FOR_RESUME.md` with the v3 / Bicep story.

### Phase 8: Blackburn features (§6), ongoing

## 6. Product backlog: built for two climbers at Urban Climb Blackburn

The main friction is **data entry at the wall**, on a phone, between climbs. Prioritise in that order.

**P1: Make the core loop fast**
- Home gym = Urban Climb Blackburn, set per user (on the existing to-do list). The app opens straight to the wall picker.
- Remember the last wall, climb type and mode. Stay logged in (token refresh).
- Logging an attempt: tap route → tap result. Date, time, mode and attempt number default sensibly. Notes are optional.
- **"Wall reset" action:** archive every route at a location in one tap (sets `Existing = 0`), then a quick bulk-add of grade+colour pairs for the new set. Blackburn resets walls regularly, and this is where data entry hurts most.
- Show a "waking up the database…" message on first load instead of an error.

**P2: Climbing together**
- `ClimberConnections` table (on the existing to-do list), simplified for two users.
- On each route, show "you: 3 attempts, best = fell at top · buddy: sent".
- **Today's session view:** both climbers' attempts today, grouped by wall.
- Quick tags on attempts: crimpy / pumpy / techy / scary (on the existing to-do list).

**P3: Nice to have**
- Pin a project manually to override the automatic projects (on the existing to-do list).
- Profile: best 5 sends in the last 12 months.
- PWA install, plus an offline queue for attempts when gym signal is poor.
- `DateAdded` on routes, and an audit log table.

## 7. Working with Claude Code on this project: limits and how we handle them

| Limitation | How we handle it |
|---|---|
| Claude can't use the VS Code Azure extension's sign-in or explorer. | I run `az login` myself (type `! az login` in the Claude prompt). Claude then uses `az` CLI with my credentials. Optional: register the **Azure MCP Server** with Claude Code (`claude mcp add`); it reuses `az` credentials. The VS Code Azure MCP extension already installed is for Copilot, not Claude. |
| Claude can't create accounts, accept terms, add payment methods, apply for credits, or complete browser sign-in flows. | These are manual steps for me, marked *(Me, manual)* above. |
| Deploying or deleting cloud resources is outward-facing and can cost money. | Claude always runs `what-if` and shows the diff, then asks before any `az deployment … create`, `az stack`, or delete. Claude never touches the old subscription's resources until Phase 7, and only with my explicit go-ahead. |
| Claude's memory doesn't persist between sessions. | This plan, `CLAUDE.md` and `docs/legacy-inventory.md` are the shared state. Work one phase per session and tick boxes as we go. |
| Claude's knowledge of fast-moving Azure details (API versions, the Flex Consumption schema, free-offer regions) can be stale. | Verify against `az provider show`, the Bicep linter (`use-recent-api-versions`), and current Microsoft Learn docs before trusting them. |
| Claude writes all the code, so it's easy for me to stay passive and learn nothing. | Every infra step uses the brief → read-through → `what-if` → approve → deploy loop in §4. Claude keeps `docs/BICEP_ARCHITECT_NOTES.md` up to date, so the understanding is captured as we go. |
| Claude can't test the app on a phone at the gym. | Claude runs the app locally with mobile viewport checks. The real-world test is our next session at Blackburn; log the friction points as issues. |
| Moving data between tenants needs both identities. | Use a local bacpac as the bridge: export while logged into the old account, import with the new one. |

## 8. Open decisions
1. Keep homemade username/password with JWT (recommended), or switch to an external identity provider (Entra External ID, or SWA built-in auth, which would require SWA Standard at about US$9/month to link the backend)?
2. Rename the repo, or keep `Faster-Climbing-App`?
3. Use a custom domain?
4. Keep any of the old user accounts and data, or start with just the two of us?

## 9. Status

| Phase | Status |
|---|---|
| 0 Rescue & inventory | Not started |
| 1 Consolidate repo | Not started |
| 2 Azure account + Bicep foundations | Not started |
| 3 Data migration | Not started |
| 4 Backend modernisation | Not started |
| 5 Frontend modernisation | Not started |
| 6 CI/CD | Not started |
| 7 Cut-over | Not started |
| 8 Blackburn features | Not started |
