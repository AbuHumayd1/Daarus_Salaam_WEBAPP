# Phases 1G–5: status, validation and open decisions

Scope: public-site audit (1G), authentication and RBAC (2), academic structure (3), admissions (4) and test-mode payments (5). Decision record for authentication: `docs/adr/0001-authentication.md`. Configuration: `docs/foundation.md`.

## What exists
- Accounts: `Permission`, `Role`, `User`, `UserRole`, `AuthSession`, `OneTimeToken`, `AuthEvent`, `ThrottleHit`.
- Academics: delivery modes, teaching arrangements, subjects, programmes, tracks, levels, academic years, semesters, cohorts, courses, curriculum units, lessons, class groups, instructor assignments, timetable slots, calendar events, immutable programme revisions.
- Admissions: applicant profile, application, information requests, placement outcomes, staff notes, application events (append-only), enrolment.
- Finance: fee items, invoices (lines, adjustments), payments, refunds, Paystack event log, finance audit log (append-only).
- Frontend: sign-in/register/reset/activate/verify, applicant dashboard, details, application flow, invoices, payment return, receipt, staff admissions queue and detail, staff finance overview. Account screens appear only when `VITE_API_BASE_URL` is set.

## Validation actually performed
- Backend: 169 tests on PostgreSQL 16 (local and CI). `manage.py check`, `makemigrations --check` clean. Fresh migrate on an empty database and upgrade from the Phase 0 migration state both verified. `pip-audit` and `npm audit`: no known vulnerabilities at the time of the run.
- Frontend: production build; Playwright in Chromium and WebKit (WebKit only in CI). The account/payment screens are tested against a **mocked API**, so those tests validate the screens and the client contract, not the integrated stack.

## Not validated
- No end-to-end test of the deployed frontend against a deployed backend (no backend is hosted).
- No real Paystack sandbox transaction has been made; the gateway is tested with a fake. Webhook signature logic is unit-tested only.
- No real email delivery (console backend only).
- Staff screens for programme, user and role management and for issuing invoices are not built; those operations exist only as API endpoints.
- Student, instructor and guardian dashboards are placeholders for Phase 6–7.
- Upgrade note: the Phase 0 database used Django's default `auth_user` table. The new custom user model is a separate table; existing rows in `auth_user` are not migrated. No backend was ever deployed and no registration path existed, so no real accounts are affected.

## Owner decisions needed
1. Admissions policy, guardian requirements and approval to set `ADMISSIONS_ENABLED=true`.
2. Fee amounts, billing periods, scholarship/discount and refund policy (the system holds no built-in amounts).
3. Email provider and sender address.
4. Paystack test keys and webhook registration; written approval before any live key.
5. Backend host and database endpoint (TLS verification approach); first system administrator account.
6. Confirmation of the content claims listed in `docs/phase-1.md`.
7. Official logo, approved imagery, programme videos and syllabi (not fabricated).

## Preview-only demonstration mode
Purpose: let the owner inspect every Phase 2–5 screen from a phone without a backend or credentials.

- Mock API and synthetic data live in `frontend/src/demo/` (all names, emails, references and amounts are invented; state is kept in the browser tab's `sessionStorage` and can be reset from the demo bar).
- It is compiled in only when `vite.config.mjs` decides so: a Cloudflare Pages build of a branch other than `main` (`CF_PAGES_BRANCH`), or `VITE_DEMO_MODE=true`. A build for the production branch with `VITE_DEMO_MODE=true` fails. Production builds contain none of the demo code (checked in CI by grepping `dist/`).
- Second guard at runtime (`src/demo/flag.ts`): even a demo build refuses to run on `daarus-salaam-webapp.pages.dev` or any host other than `localhost`, `127.0.0.1` and other `*.pages.dev` hosts (tested).
- The real authentication and authorisation code is unchanged. In demo mode the HTTP layer is replaced by the mock, which enforces the same permission names so role restrictions can be seen; it proves nothing about the real backend.
- Entry points: `/demo` (guide with direct links, each opening a screen as the role it needs via `?demo_role=`), the bottom demo bar (role switcher, reset), and demo sign-in accounts shown on the sign-in page. Payment uses a clearly labelled demo checkout page; no money moves and no card data is requested.
- Tests: `npm run test:demo` (Playwright, demo build, including widths 320–1920 in both themes).
