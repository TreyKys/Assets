# Pass 62 — Results

## Summary

Ownership is enforced uniformly on all submission REST endpoints. No IDOR.
Cross-role paths aren't proxied through the BFF. Version is masked.
The full submission code format (`FLAGPROJECT-LCFAL1ZA`) is required, not the
short form (`LCFAL1ZA`).

## Phase 1: Code format

- `GET /api/core/researcher/submissions/LCFAL1ZA` → 403 (even for OWN submission)
- `GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA` → 200

**The API requires the full `FLAGPROJECT-` prefixed code.** Previous 403 on own
submission was not a CSRF or header issue — it was the wrong code format.

## Phase 2: Sub-endpoint IDOR test

| Endpoint | OWN (FLAGPROJECT-LCFAL1ZA) | TARGET (FLAGPROJECT-MSH5B19R) |
|---|---|---|
| `/{code}` | 200 | 403 CF |
| `/{code}/flyout-info` | 200 (4018b, program metadata) | 403 CF |
| `/{code}/duplicateinfo` | 204 (no content) | 403 CF |
| `/{code}/routing` | 200 (115b: `{code, originator, view}`) | 403 CF |

All ownership-blocked for target. The ownership check applies uniformly
across all submission endpoints. No IDOR here.

## Phase 3: Cross-role endpoints

All 403 CloudFront or 404 SPA fallback. Triage and company paths are NOT
proxied through the researcher BFF at all:

- `/api/core/triage/message-templates` → not proxied
- `/api/core/company/message-templates` → not proxied
- `/api/researcher-profile/triage/researcher/{userId}/warnings/summary` → not proxied

This makes sense — the researcher BFF only proxies researcher-scoped paths.
Company/triage paths would be proxied through their respective BFFs
(`/company/`, `/support/`).

## Phase 4: Reward system

Backend reached but returns `UNVALI001` — expects a GUID id parameter.
We don't know any reward request GUIDs. Dead end without a valid GUID.

## Phase 5: Version fingerprint

No framework version leaked in error responses. Server header: `Hidden`.
No `X-AspNet-Version`, `X-AspNetCore-Version`, or version in error bodies.
CVE-2026-40372 applicability remains unknown.

## Phase 6: SignalR

- POST negotiate → 403 HTML (CSRF blocked from VM, no browser interceptor)
- GET negotiate on `/api/user/events` → 405 (route exists, needs POST)

Browser-originated requests would pass CSRF (SPA interceptor adds
`X-CSRF-TOKEN` on POST). SignalR negotiate needs to be tested from browser.

## Phase 7: User info

`/api/user/user` → 200, 1932b profile. Country: NG.
User follows the target program (challengeoclock).

## Conclusions

### Dead ends (confirmed)
- IDOR on submission REST endpoints — ownership uniformly enforced
- Cross-role paths via researcher BFF — not proxied
- Version fingerprinting via headers/errors — fully masked
- Reward system — needs unknown GUID

### Still live
1. **`/auth/company` browser test** — TOP PRIORITY.
   Navigate to `app.pwn.intigriti.rocks/auth/company` in browser.
   This may trigger authentication with `bff-company` client (which allows
   `company_api` scope). If the IdP issues a token without checking for an
   actual company account, we get a session with company API access. The
   company BFF would then proxy company paths including
   `/api/core/company/submissions/{code}`.

2. **SignalR from browser** — The SPA's WebSocket connection receives
   real-time submission events. If subscription is topic-based (you subscribe
   to a submission code), it might not enforce ownership at the subscription
   level. Test from browser where CSRF passes.

3. **CVE-2026-40372** — If we can't determine the version from the outside,
   try the exploit blind. The HMAC validation flaw allows forging a cookie
   payload without the key. Worth attempting if all other paths fail.

4. **External Company API** — If `/auth/company` grants a company session,
   try `api.pwn.intigriti.rocks/external/company/v1/submissions/FLAGPROJECT-MSH5B19R`
   with whatever bearer token that session provides.
