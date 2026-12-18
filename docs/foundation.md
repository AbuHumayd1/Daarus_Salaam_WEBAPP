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

## Configuration added in Phases 2–5

Additional environment variables for the backend (none have production values committed; all are optional in development):

- `CORS_ALLOWED_ORIGINS` comma-separated frontend origins (e.g. the Cloudflare Pages URL). Default: none.
- `FRONTEND_BASE_URL` used in emailed links and as the default Paystack callback base.
- `NUM_PROXIES` number of trusted proxies for client-IP detection used by rate limits (0 by default; set to the real proxy depth in production).
- `AUTH_SESSION_IDLE_SECONDS`, `AUTH_SESSION_MAX_SECONDS` session lifetimes.
- `EMAIL_BACKEND` (console by default), `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL`. No email provider has been chosen.
- `ADMISSIONS_ENABLED` master switch, **false by default**. Leave false until the owner approves admissions policy and guardian requirements.
- `PAYSTACK_SECRET_KEY` (test key only), `PAYSTACK_CALLBACK_URL`, `PAYSTACK_BASE_URL`. A live key (`sk_live_`) is refused at start-up unless `PAYSTACK_ALLOW_LIVE=true`, which must not be set without owner approval.
- Frontend: `VITE_API_BASE_URL` (API origin, no trailing slash). When unset the account screens are hidden and the site behaves as the static public site.

First administrator: `python manage.py create_system_admin --email <address>` (password from `DJANGO_ADMIN_PASSWORD` or an interactive prompt). Optional draft programmes: `python manage.py seed_initial_programmes` (creates four unpublished drafts without invented content). Stale payment settlement: `python manage.py settle_stale_payments`.

Paystack webhook URL to register in the Paystack dashboard (test mode): `<API origin>/api/v1/finance/webhooks/paystack/`.
