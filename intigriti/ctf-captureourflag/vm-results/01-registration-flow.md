# Pass 01 — Registration / Auth-flow map (partial — registration itself BLOCKED pending researcher)

Read-only mapping, compliant (header set, in-scope `*.pwn.intigriti.rocks`, ≤1 req/2s). No
credentials entered. No accounts created yet (see "Blocked" below).

## VPN health
`GET https://app.pwn.intigriti.rocks/` → **HTTP/2 200**, 212 KB app shell. Tunnel up (handshake recent).

## The `/auth/company?redirect=` bounce (deep-dive's flagged unknown — now mapped)

`GET /auth/company?redirect=/submissions/MSH5B19R` on the app host → **302** to:

```
https://login.pwn.intigriti.rocks/connect/authorize
  ?client_id=bff-init
  &request_uri=urn:ietf:params:oauth:request_uri:<opaque-hex>
  &x-client-SKU=ID_NET10_0&x-client-ver=8.19.2.0
```

**Interpretation:**
- The company-side auth is an **OIDC / IdentityServer-style BFF** (Backend-For-Frontend), NOT a
  raw SPA token flow. `client_id=bff-init`, and it uses **PAR (Pushed Authorization Requests)** —
  the `request_uri=urn:ietf:params:oauth:request_uri:...` means the authorization parameters
  (including the real redirect target) are **pushed to and stored server-side**, keyed by an
  opaque handle. The `x-client-SKU=ID_NET10_0 / ver=8.19.2.0` strings are **Microsoft.IdentityModel
  (.NET 10)** — so `login.pwn` runs a .NET OIDC provider (IdentityServer/Duende-style), with AWS
  Cognito possibly federated behind it (the AI model card claimed "Cognito"; the web login hop is
  .NET OIDC — note the apparent layering, not yet resolved).
- **Session cookie model (BFF):** sets `__Secure-Intigriti.OpenIdConnect.Nonce*` and
  `.Correlation*` (path `/signin-oidc`, `samesite=strict`, `httponly`), and **clears** a family of
  per-area host-prefixed cookies: `__Host-Intigriti.Web.{Init,Researcher,Company,Support,RewardSystem}`.
  So the authenticated session is cookie-based BFF (per app-area cookies), not a bearer-JWT SPA.
  This changes pass-01 setup 0.5 expectations: tokens may be **BFF session cookies**, not a
  client-readable Cognito JWT.

**Open-redirect classification (single benign probe):** `GET /auth/company?redirect=https://example.com/`
→ **302 to the same `login.pwn/connect/authorize`**, with a *different* opaque `request_uri` and
**no `example.com` reflected** in the Location. So at the unauthenticated first hop, `redirect=` is
**not reflected** (consumed into the server-side PAR object). Whether the **post-authentication**
redirect target is validated (the actual open-redirect / redirect-smuggling question) is **untested**
— it requires an authenticated run. Flagged for a later pass; not an open redirect at surface level.

## Sibling-host resolution (determines routing / scope for the rest of pass 01)

DNS only (no HTTP sent to these hosts). **None are inside our current VPN-routed range
`143.204.194.0/24`:**

| Host | A records | Looks like |
|---|---|---|
| `app.pwn.intigriti.rocks` | `143.204.194.0/24` | CloudFront (routed ✓) |
| `login.pwn.intigriti.rocks` | `13.249.228.{44,83,16,85}` | CloudFront (NOT routed) |
| `metabase.pwn.intigriti.rocks` | `40.180.115.132`, `54.217.107.239`, `99.81.109.102` | direct EC2/ALB, eu-west-1 (NOT routed) |
| `embedded.pwn.intigriti.rocks` | `52.222.154.{68,59,104,107}` | CloudFront (NOT routed) |
| `posthog.pwn.intigriti.rocks` | `13.227.173.{86,87,74,107}` | CloudFront (NOT routed) |

**Consequence:** reaching any sibling host through the VPN requires **widening the tunnel
`AllowedIPs`** beyond the current tight `143.204.194.0/24`, and **loosening the recon client's
hard app-host-only lock** to permit `*.pwn.intigriti.rocks`. Both are deliberate safety controls
set earlier — not changed without the researcher's go-ahead (see Blocked).

## Registration form (mapped read-only — `/account/register` → 200)

Custom Duende/.NET page. Form fields: `Input.FirstName`, `Input.LastName`, `Input.Email`,
`Input.Username`, `Input.Password`, `Input.ConfirmPassword`, `Input.Phone`, `Input.AcceptTaC`,
`Input.ReferralCode`, `Input.ReturnUrl`, `Input.Redirect`, marketing/product opt-ins, plus:
- **`__RequestVerificationToken`** — .NET antiforgery (CSRF) token, required.
- **`recaptcha-token-v3`** — **reCAPTCHA v3 gated.** Plus a "Verification" step (email).

→ Registration is **captcha + CSRF + (likely) email-verification gated.** Per the brief's hard stop,
not bypassed. The researcher creates `treyky+ctf-main@` and `treyky+ctf-foil@intigriti.me` manually.

## OIDC provider (login.pwn — Duende IdentityServer, from public discovery doc)

`/.well-known/openid-configuration` (public by design) → full config:
- **grant_types:** `authorization_code`, `client_credentials`, `refresh_token`, `implicit`,
  **`password` (ROPC — enabled; worth an authz note)**, `device_code`, `ciba`, `token-exchange`.
- PKCE `S256` supported; PAR + CIBA + device-flow endpoints present. No dynamic client registration.
- **`scopes_supported` enumerates the whole internal API taxonomy** — a recon goldmine:
  `user_api`, `company_api`, `company_external_api`, `configuration_api`, `support_api`, `core_api`,
  `core_internal_api`, `core_platform:read/write`, `file_api`, `feature_api`, `groups_api`,
  `communication_api`, `invoice_api`, `reward_system:read/write`, `researcher_profile_api`,
  `researcher_external_api(_platform)`, `external_api`, `external_integrations_api`,
  **`ai_agents.read`, `ai_agents.write`, `ai_agents_api`**, `baselinescanner_api`,
  `attack_surface:read/write`, `eh_platform`, `role`, `tac`, `offline_access`.
- **Authz leads for the authenticated phase:** (a) can a *researcher* token obtain `ai_agents.write`
  / `core_internal_api` / `company_api` scopes it shouldn't? (b) is the `password` grant usable by a
  public client (no secret)? (c) `token-exchange` for privilege escalation/delegation.

## BLOCKED — needs the researcher

1. **Account registration (gates ALL authenticated tracks: E.1 SSO, E.2, E.4, all of Track F).**
   The web auth is a .NET OIDC provider at `login.pwn`; registration almost certainly issues an
   email verification/OTP. This VM has **no mailbox access** for `treyky+ctf-main@intigriti.me` /
   `+ctf-foil@intigriti.me`. Per the brief's own hard stop ("if verification needs human
   intervention, STOP and ask"), stopping here. Need one of: (a) researcher registers both accounts
   and hands over creds/session, (b) researcher confirms `@intigriti.me` forwards to an inbox they
   will relay the code from, or (c) confirmation the flow is instant/no-verify.

2. **Scope-widening decision (gates the unauthenticated sibling-host recon: Metabase fingerprint,
   embedded/login/posthog roots).** Confirm whether to widen the VPN `AllowedIPs` + relax the
   client host-lock to `*.pwn.intigriti.rocks`. The `app.intigriti.com` / real-platform boundary
   stays hard either way.

Creds dir prepared: `/home/ubuntu/intigriti-pwn-creds/` (mode 700, empty).
