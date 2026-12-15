# Foundation scope

React/TypeScript/Vite and Django/DRF with PostgreSQL. Hosting candidates: Cloudflare Pages, Render and R2. Frontend foundation hosted on Cloudflare Pages; backend infrastructure not provisioned. Official logo and approved Stitch exports must be supplied before public UI implementation; do not substitute invented artwork. Palette tokens are provisional. Public website precedes authentication, academic structure, admissions, payments, learning portals and CBT. Beginner Arabic is live only. Preserve English-first instruction and distinguish Arabic source texts from teaching language. No production data or credentials in this public repository. Every phase requires review and passing checks before merge. Health endpoint is liveness only, not database readiness. Production TLS, deployment settings, lockfiles and browser tests remain required before release.

## Backend deployment on Render

Root directory: `backend`. Build command: `pip install -r requirements.lock`. Start command: `gunicorn config.wsgi:application`. Health check path: `/api/health/`.

Required environment variables:

- `DJANGO_SETTINGS_MODULE=config.production` (`manage.py` otherwise loads the development settings)
- `DJANGO_SECRET_KEY` (at least 50 characters)
- `DJANGO_ALLOWED_HOSTS` (comma-separated, no wildcard)
- `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`

Before provisioning, verify the provider's private endpoint certificate chain and hostname. Prefer private connectivity with `sslmode=verify-full` and a trusted CA via `PGSSLROOTCERT` where supported. If private verification is unavailable, evaluate a verified external endpoint with restricted network access and explicit owner approval; never weaken TLS verification. No endpoint choice is approved yet.

Before deployment, verify that the trusted TLS proxy overwrites client-supplied X-Forwarded-Proto and that direct origin access is restricted. The current health endpoint is liveness only; add database readiness before backend release. Hosted TLS, proxy and readiness validation are release gates, not claims of completed testing.
