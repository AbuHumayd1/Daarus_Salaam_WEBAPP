# Foundation scope

React/TypeScript/Vite and Django/DRF with PostgreSQL. Hosting candidates: Cloudflare Pages, Render and R2. No live infrastructure provisioned. Official logo and approved Stitch exports must be supplied before public UI implementation; do not substitute invented artwork. Palette tokens are provisional. Public website precedes authentication, academic structure, admissions, payments, learning portals and CBT. Beginner Arabic is live only. Preserve English-first instruction and distinguish Arabic source texts from teaching language. No production data or credentials in this public repository. Every phase requires review and passing checks before merge. Health endpoint is liveness only, not database readiness. Production TLS, deployment settings, lockfiles and browser tests remain required before release.

## Backend deployment on Render

Root directory: `backend`. Build command: `pip install -r requirements.lock`. Start command: `gunicorn config.wsgi:application`. Health check path: `/api/health/`.

Required environment variables:

- `DJANGO_SETTINGS_MODULE=config.production` (`manage.py` otherwise loads the development settings)
- `DJANGO_SECRET_KEY` (at least 50 characters)
- `DJANGO_ALLOWED_HOSTS` (comma-separated, no wildcard)
- `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`

Set `PGHOST` to the database's **external** hostname. Render's internal hostname uses a self-signed certificate, which fails the required `sslmode=verify-full`. Using the external hostname sends database traffic over TLS outside the private network.
