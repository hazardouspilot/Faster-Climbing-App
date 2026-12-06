# Legacy Azure inventory (v2, university-linked subscription)

_Captured 2026-12-06 via read-only `az` queries. Identifiers (subscription/tenant IDs, IPs, admin logins) deliberately omitted — this repo is public._

## Subscription
- Offer: **Azure Sponsorship** (`Sponsored_2016-01-01`), spending limit **Off**.
- Spend: **~A$0.26/month** (Sep–Nov 2026), almost entirely SQL Database storage while paused. App Service & Storage ≈ $0.

## Resource groups & resources

### `ClimbingApp-Resource-Group` (australiaeast)
| Resource | Type | Notes |
|---|---|---|
| `faster-climbing-database-server` | SQL logical server | SQL auth **and** Entra admin (Entra-only = off). Public network access on. TLS 1.2. |
| `…/climbing-database` | SQL Database | **General Purpose serverless** `GP_S_Gen5`, max 1 vCore, min 0.5, auto-pause 15 min, max size 1 GB, **zone-redundant** backup storage. **Not** on the free offer. Status at capture: Paused. Created 2025-04-12. |
| `harrys-database-server` | SQL logical server | **Empty** (only `master`). Leftover — delete at cut-over. |
| `Climbing-Logbook-App` | Static Web App | **Free** SKU, region eastasia. Host `jolly-river-00b004d00.6.azurestaticapps.net`. Linked to GitHub repo, branch `main`. No custom domain. |
| `Climbing-Logbook-App` | Application Insights | For SWA. |
| `broken-swa-logs` | Application Insights | Leftover from debugging — delete at cut-over. |
| `Application Insights Smart Detection` | Action group | Auto-created. |

### `climbingbackendfunctions` (australiaeast)
| Resource | Type | Notes |
|---|---|---|
| `climbing-backend-functions` | Function App (Linux) | **Flex Consumption** (`FC1`), Python **3.10**, 2048 MB instances, max 100 instances. **No managed identity**, `httpsOnly: false`, deployment storage auth = connection string. Functions: `attempts`, `login_user`, `misc_additions`, `register_users`, `routes`. |
| `FLEX-climbing-backend-functions-2964` | App Service plan | FC1. |
| `climbingbackendfunctions` | Storage account | Standard_LRS. Runtime + deployment storage. |
| `climbingbackendfunctions` | Application Insights | For Function App. |

## Configuration (names only)

**Function App platform CORS:** allows the SWA host + `http://localhost:3000` (so CORS is configured at the platform *and* hand-written in code).

**Function App app settings:** `ALLOWED_ORIGIN`, `APPLICATIONINSIGHTS_CONNECTION_STRING`, `AzureWebJobsStorage`, `DATABASE`, `DB_HOST`, `DB_NAME`, `DB_PASS`, `DB_USER`, `DEPLOYMENT_STORAGE_CONNECTION_STRING`, `MY_HOST`, `MY_PASS`, `MY_USER` (the `MY_*` / `DATABASE` set look like leftovers).

**SWA app settings:** `AZURE_STATIC_WEB_APPS_API_TOKEN`, `AZURE_STATIC_WEB_APPS_API_TOKEN_JOLLY_RIVER_00B004D00`, `DB_HOST`, `DB_NAME`, `DB_PASS`, `DB_USER`, `APPLICATIONINSIGHTS_CONNECTION_STRING` — none are needed by a frontend-only SWA; the deploy tokens should never be app settings.

**SQL firewall:** `AllowAllWindowsAzureIps` (0.0.0.0 — admits traffic from *any* Azure customer's services, not just ours), ~14 stale dated client-IP rules, and a `replit access` rule.

## Findings that shape v3
1. Everything was portal-created; drift (leftover servers, duplicate settings, stale firewall rules) is exactly what IaC prevents.
2. Already on Flex Consumption — v3 keeps the plan type but adds managed identity, HTTPS-only, identity-based storage, newer Python.
3. DB → **free offer** in v3 (`useFreeLimit`), locally-redundant backups, Entra-only auth, no "allow all Azure" rule.
4. Secrets duplicated across SWA and Function App settings → v3 has **no DB secrets at all**.
5. Cost isn't a driver for urgency (~$0.26/mo); access to the sponsored subscription is.
