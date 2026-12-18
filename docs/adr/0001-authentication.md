# ADR 0001: Authentication approach

Status: accepted for implementation (Phase 2). Owner review welcome; the decision is reversible before production data exists.

## Context
The frontend is served from Cloudflare Pages (`*.pages.dev`) and the API from a separate registrable domain (Render `*.onrender.com`). Safari (including iPhone Safari, the owner's review device) blocks third-party cookies by default, so a cookie session set by the API would not be sent from the frontend.

## Decision
Opaque server-side session tokens sent as `Authorization: Bearer <token>`.

- 256-bit random token generated at login; only its SHA-256 digest is stored (`AuthSession`). A database leak does not reveal usable tokens.
- Sessions have an idle timeout (`AUTH_SESSION_IDLE_SECONDS`, 12 h) and absolute lifetime (`AUTH_SESSION_MAX_SECONDS`, 14 d), can be listed and revoked individually or all at once, and are revoked when a password, role or account status changes.
- The frontend keeps the token in `sessionStorage` (or `localStorage` if "keep me signed in" is ticked), guarded against storage being unavailable.
- Because no cookie is used for authentication, CSRF does not apply to the API; CSRF middleware is not enabled. CORS allows only the origins in `CORS_ALLOWED_ORIGINS`, without credentials.
- Passwords: Django's default PBKDF2 hasher, minimum 12 characters plus the standard validators.

## Trade-offs
- A script injected into the frontend (XSS) could read the token, unlike an HttpOnly cookie. Mitigations: no third-party scripts, React escaping, self-hosted fonts, and a Content-Security-Policy to be added in Phase 16. Tokens are short-lived and revocable.
- If frontend and API later share a parent domain, HttpOnly cookies plus CSRF protection can replace this with changes confined to `accounts/authentication.py` and `frontend/src/lib/api.ts`.

## Related safeguards
Database-backed rate limits (login, registration, reset, payment initiation), per-email failure lockout, non-enumerating responses for register/reset/verify, timing-equalised login, append-only audit events, privilege-escalation rules (grantor must outrank the role and hold its permissions; no self-role changes; last system administrator protected), and no public route that can create a privileged account. The first system administrator is created only with `manage.py create_system_admin`.
