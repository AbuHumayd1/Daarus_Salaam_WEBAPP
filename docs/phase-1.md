# Phase 1 — public website

Status: Phase 1A–1F implemented and audited in Phase 1G. Not approved for public launch until the outstanding assets and content confirmations below are supplied.

## Design identity: Emerald Signature
Colours (CSS custom properties in `frontend/src/styles.css`): `--imperial #003D2C`, `--emerald #008653`, `--mint #9DE9C4`, ivory `#F9F8F4`, ink `#10251D`, mist `#E3E8E2`, dark canvas `#101513`. No gold accents. Light and dark semantic tokens (`--paper`, `--card`, `--tint`, `--soft`, `--accent`, `--focus`) switch on `html[data-theme]`. Typography: Manrope (interface), EB Garamond (editorial headings), Amiri (Arabic), all self-hosted through `@fontsource` (Latin, Latin Extended and Arabic subsets; no third-party font requests).
Earlier drafts referenced Stitch navy/gold tokens; those were superseded by Emerald Signature and are no longer used.

## Frontend structure
`src/main.tsx` (entry) · `src/app/` (`App.tsx`, `routes.tsx` route table) · `src/lib/` (`router.tsx` History API router, `meta.tsx` head tags, `theme.ts`, `site.ts` constants, `motto.ts`) · `src/components/` · `src/pages/`.
To add a screen: create a page module and append a `RouteDef` to `routes` in `src/app/routes.tsx` (path with optional `:param`, `meta`, `element`, optional `footer`). Use `noindex: true` in `meta` for authenticated or private screens. Use `<Link>` for internal navigation.

## Phase 1G audit — what was verified and changed
- Phase 1F (contact, FAQ, policies, privacy, terms, shared footer) verified: pages render, are linked from the footer and pass the new checks.
- Invalid routes now render a real 404 page (`noindex`, no canonical) instead of the homepage; unknown programme slugs show "Programme not found". Trailing slashes resolve.
- SEO: per-route title, description, canonical, robots, Open Graph and Twitter tags; `sitemap.xml`, `robots.txt` (origin `https://daarus-salaam-webapp.pages.dev`). No `og:image`/`twitter:image` is emitted because no approved institutional image exists.
- Accessibility: skip link, landmarks, one `h1` per page with no skipped levels, labelled controls, `aria-current`, Escape closes the mobile menu and returns focus, focus moves to `<main>` after client-side navigation, visible focus rings (contrast-safe in both appearances), touch targets ≥ 44px.
- Contrast: the hero gradient end colour was darkened (`#00764A` → `#006243`) because mint text on it measured 4.03:1; all rendered text now measures ≥ 4.5:1 (≥ 3:1 for large text) in both appearances (`tests/contrast.spec.mjs`).
- Mobile Safari: `viewport-fit=cover` with safe-area padding, 16px form controls (prevents focus zoom), `100dvh` with `100vh` fallback, no hover-only affordances.
- Performance: fonts self-hosted; route modules lazy-loaded (homepage in the entry bundle); appearance applied before first paint by `public/theme-init.js` (an external script, compatible with a strict Content-Security-Policy).
- Loading, error and empty states: route loading placeholder, error boundary (including failed chunk loads), empty programme list message, `<noscript>` notice.

## Known limitations
- **Soft 404.** Cloudflare Pages serves `index.html` (HTTP 200) for unknown URLs. The page itself is `noindex`, but a true 404 status needs prerendering or a Pages Function. Do not add a top-level `404.html`: it disables the single-page fallback and breaks deep links.
- **Social previews.** Meta tags are set in the browser. Crawlers that do not run JavaScript (many link-preview bots) see the default homepage tags from `index.html` for every URL. Prerendering would fix this.
- **WebKit.** Tests are written to run on WebKit and CI installs it, but WebKit could not be installed in the authoring environment, so it was not run locally.
- No favicon (a blank `data:` icon avoids a stray request). Add the official logo/icon once supplied.

## Outstanding (owner) items — do not fabricate
- Official logo, original institutional imagery, introduction videos and captions, approved syllabus PDFs, programme durations (`programmeResources` in `src/programmes.ts` stays empty until supplied).
- Approved policies, privacy notice and terms (current pages are explicit pre-launch placeholders).

## Content claims requiring owner confirmation
Retained as written; please confirm or reword before launch:
1. "Saudi Curriculum Tracks", "Saudi Curriculum" and "Educational philosophy & Saudi curriculum" (homepage facts band, pillars and heading) — implies a specific national curriculum; confirm accuracy and any affiliation implied.
2. "Integrated CBT Exams" / "CBT — Integrated examinations planned" — the examination engine does not exist yet.
3. "Live & Recorded Cohorts" and "Private 1-on-1 Instruction" — confirm availability per programme.
4. "3 Semesters / Year" and "2 Cohort intakes every year" — confirm the academic calendar.
5. "Yoruba support where applicable" — confirm which programmes.
6. "traditional" / "formal classical scholarship" and the Ibtidā’iyyah → Iʿdādiyyah → Thānawiyyah progression — confirm wording; no accreditation is claimed anywhere and none should be implied.
7. Admissions WhatsApp and telephone numbers (`src/lib/site.ts`) — confirm they are the official contacts.
