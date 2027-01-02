# Pass 01 — Sub-app recon (unauthenticated surface)

Compliant GET-only (`X-Intigriti-Username: treyky`, ≤1 req/2s, `*.pwn.intigriti.rocks` only).
VPN widened this pass to route the sibling-host /24s (app + login + embedded + posthog + metabase
EC2) through the tunnel; general VM traffic stays on `ens5`.

## login.pwn.intigriti.rocks — Duende IdentityServer (.NET) — **reachable, rich**

- `/` → 200, redirects to `/account/login`; custom .NET login UI (loads `/monitoring.bundle.js`
  with the AWS RUM identity pool `eu-west-1:0128c2c5-...`, same as the app).
- `/.well-known/openid-configuration` → 200 (full config; see `01-registration-flow.md` for scopes
  + grants). This is the platform IdP: all app auth bounces here (`/connect/authorize` via PAR).
- `/account/register` → 200, self-serve but **reCAPTCHA v3 + CSRF + email-verification gated**
  (see registration-flow doc). Account creation is researcher-gated.
- **Highest-value sub-app.** The OIDC scope list is the clearest map of the internal API taxonomy
  we have, and the authn surface (PAR, ROPC `password` grant, token-exchange) is where the
  authenticated-phase authz tests live.

## metabase.pwn.intigriti.rocks — gated

Blanket nginx **403** even on-VPN unauthenticated. Full detail in `01-metabase-recon.md`.

## embedded.pwn.intigriti.rocks — CloudFront, root empty

- `/` → **404**, but the **branded CloudFront/app error template** (meyerweb reset CSS), i.e. it's
  CloudFront-fronted and shares the app's error document. Root has no content.
- From pass-00 bundle analysis, the real surface is `/embedded-submission-form/{integration_id}`
  and `/assets/js/intigriti-embedded-submissions.min.js`. The app's `embedded_submission_form_integration_id`
  was empty (`""`), so we have no integration id to request a live widget. Needs either an id from
  an authenticated program context or the researcher to supply one. Deferred.

## posthog.pwn.intigriti.rocks — live PostHog, API gated

- `/` → **404 text/plain** with PostHog's own ASCII-art 404 ("where am i?") → a real, live PostHog
  instance (not CloudFront).
- `/api/projects/@current/session_recordings` → **401** `{"type":"authentication_error",
  "code":"not_authenticated"}`. The classic exposed-recordings misconfig is **NOT present** — the
  API requires auth. Single status-only probe; no data returned, no hard-stop.
- Client-side `posthog_key` (`phc_...`) is a public ingestion key (by design). No further probing;
  PostHog self-hosted analytics with auth-gated APIs is low-EV from a researcher context.

## Net

- `login.pwn` is the substantive unauthenticated find (IdP taxonomy + authn surface).
- `metabase.pwn` is gated (needs auth to assess).
- `embedded.pwn` needs an integration id.
- `posthog.pwn` is properly gated.
- Everything deeper is authenticated → blocked on researcher-created accounts.
