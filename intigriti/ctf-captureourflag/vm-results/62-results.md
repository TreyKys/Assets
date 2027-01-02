# Pass 62 — Results

## Summary

**CORRECTED:** The target 403s were CloudFront HTML responses (`x-cache: Error
from cloudfront`), NOT app-level JSON 403s. This means the requests may not
have reached the app server. The "ownership uniformly enforced" conclusion
is NOT confirmed — those could be WAF/edge blocks, not real authz checks.
Must re-test from browser and inspect response bodies.

Full submission code format (`FLAGPROJECT-LCFAL1ZA`) is confirmed required.
Cross-role paths aren't proxied through the researcher BFF. Version masked.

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

Target returned 403 on all. **BUT:** these are CloudFront HTML 403s, not
app-level JSON 403s. The ownership conclusion is unconfirmed — need to
re-test from browser session and inspect response body/content-type.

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

1. **SignalR frame inspection** — TOP PRIORITY.
   DevTools → Network → WS. Open the existing `/api/core/researcher/events`
   connection. Click → Messages tab. Look for frames containing MSH5B19R,
   submission state changes, or pocDescription. Also check `/api/user/events`.
   Use the app's OWN connection (don't manually negotiate). Real-time event
   streams often apply different filtering than per-object REST checks.
   Our account follows the target program — program-level events may leak
   target metadata.

2. **Re-test target 403s from browser** — The VM's "403 CF" results need
   classification. From browser DevTools, fetch the target endpoints and
   inspect response body + content-type:
   - `application/json` body → real app-level authz (ownership confirmed)
   - HTML body with CloudFront headers → WAF/edge block (inconclusive)

3. **Check the 1116-byte submission list** — The trailing-slash list
   `GET /api/core/researcher/submissions/` returned 200 with 1116 bytes.
   Inspect the full JSON. If it includes MSH5B19R or other researchers'
   submissions, that's a leak even if the detail endpoint is 403.

4. **Profile/role mutation** — Search the bundle for PUT/PATCH on
   `/api/user/...` that accepts role or company fields. Test on OWN account
   to see if server ignores privileged fields.

### Confirmed dead
- `/auth/company` — redirects to /researcher (tested multiple times)
- CVE-2026-40372 — version unconfirmed, deprioritize
- External Company API — needs company credentials we don't have

### Corrections applied
- "Browser handles CSRF natively" is FALSE. Raw fetch() from console does
  NOT get X-CSRF-TOKEN. The SPA interceptor only adds it via Angular
  HttpClient. For manual POSTs, copy the exact token from a Network tab
  capture or from the csrfToken in the WebSocket URL query string.
- CloudFront 403 ≠ app-level ownership check. Must inspect body.
