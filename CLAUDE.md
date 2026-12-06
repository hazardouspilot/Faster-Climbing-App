# CLAUDE.md

Climbing logbook monorepo: `frontend/` (React, CRA), `api/` (Python Azure Functions, v1 model, pymssql), `db/` (T-SQL schema + seed CSVs), `docs/`.

- **Plan & status:** `docs/DEV_PLAN.md` is the source of truth for where the project is heading (v3: Bicep, new Azure subscription). Update its status table when a phase lands.
- **Legacy Azure:** `docs/legacy-inventory.md`. The live app runs on a university-linked subscription that requires MFA for ARM writes. Azure CLI there can read but often can't write.
- **Users:** two climbers, mostly at Urban Climb Blackburn, logging on phones mid-session. Optimise for fast, low-tap logging.
- **Public repo:** never commit secrets, `local.settings.json`, `.bacpac` files, IPs, subscription/tenant IDs, or personal emails.
- **API base URL:** always go through `frontend/src/api.js`. Never hard-code the Function App URL in components.
- **Auth:** the API identifies the user from the signed token (`Authorization: Bearer …`) via `api/shared/auth.py`. Never trust a username from headers, query params or the body.
- **Deploys:** the frontend auto-deploys on merge to `main` (path-filtered to `frontend/**`). The API is deployed manually from VS Code. Changes that touch both need ordering: API first.
- **Bicep:** the user wants an architect-level understanding, not to write it. Claude writes the Bicep, explains it in plain terms, shows the `what-if`, and waits for approval before deploying.
- **Checks before committing:** `cd frontend && npm run build`; `cd api && .venv\Scripts\python -m pytest`.
