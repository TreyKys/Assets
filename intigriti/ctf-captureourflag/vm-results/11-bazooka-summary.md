# Pass 11 — Bazooka summary (external API enumeration via PAT)

**Branch:** `claude/jsonrpc-relay-resilience-yhzj9q` · **Date:** 2026-12-23 ·
**Researcher:** treyky (treykyctfmain) · **Auth:** PAT (Bearer), 64-hex-`-1`

## Base URL

**`https://api.pwn.intigriti.rocks/external/researcher/v1`** — sandbox mirror
confirmed on first probe; no prod call needed. (`11-external-api-base.md`)

## STEP 2 — endpoint results

| Endpoint | Status | Len | Notes |
|---|---|---|---|
| `GET /programs` | 200 | ~4K | 25-per-page, incl. other programs (public-ish catalog) |
| `GET /programs?limit=500&offset=0` | 200 | same | limit-param honored but page fits in default |
| `GET /programs/activities` | **200** | 29,447 | **121 program-metadata records** — domain-version + program-status events. **Zero submission codes, zero usernames.** |
| `GET /programs/activities?limit=500` | 200 | same | identical |
| `GET /programs/{FLAG_PID}` | 200 | 1,956 | Flag Project detail; public program, in-scope target = app.pwn tier-2 |
| `GET /programs/{FLAG_PID}/domains/1` | 404 | 127 | NFOUND001 |
| `GET /programs/{FLAG_PID}/rules-of-engagements/1` | 404 | 127 | NFOUND001 |
| `GET /payouts` | 200 | **27** | **`{"maxCount":0,"records":[]}` — scoped correctly** |
| `GET /payouts?limit=500` | 200 | 27 | identical empty |

Plus 9 extra undocumented-endpoint probes (`/submissions`, `/me`, `/user`,
`/dashboard`, `/notifications`, `/activities`, `/activity-feed`, `/profile`,
`/submissions/activities`) — **all 404 NFOUND001**. No submission module on the
external API.

## Activity-feed harvest

**Submission-code list: empty.** The 121-record activity feed contains only
program-metadata events (domain versions, program status changes). This is NOT
the SPA's in-app activity feed; the "other researchers' codes" visible in the
pass-10 recon were from a different, internal-API endpoint (cookie-authed).

## STEP 3 — per-code results

| Code | API | Path(s) tried | Result |
|---|---|---|---|
| FLAGPROJECT-LCFAL1ZA | external | 6 variants | all 404 NFOUND001 (one transient 919B CloudFront 403 that cleared on re-probe) |
| FLAGPROJECT-LCFAL1ZA | internal | `/submissions/{code}` | 200 (own, 2,740B expected content) |
| FLAGPROJECT-MSH5B19R | external | 6 variants | all 404 NFOUND001 |
| FLAGPROJECT-MSH5B19R | internal | `/submissions/{code}` | 403 / 13,618 (standard ownership-gate, unchanged from pass-05/06/07) |

**Conclusion:** external API has no submission endpoint; internal API's authz
on non-owned codes is unchanged. No new content read.

## STEP 4 — auth contradiction

`Basic base64($PAT:$PAT)` → **401, 0 body bytes**. Docs contradiction resolved:
**Bearer is the only supported auth method**. The alternative docs page saying
"HTTP Basic" is stale or wrong.

## STEP 5 — rate-limit shape

Two consecutive `GET /programs` with Bearer, 2s apart, both 200 with **no
`X-RateLimit-*` or `Retry-After` headers**. A future 403-on-rate-limit would be
indistinguishable from an authz 403 at the response-header level.

## New facts captured

- **Flag Project detail:** `handle=challengeoclock`, `confidentialityLevel=4
  (Public)`, program `type=Bug Bounty`, status=`Open`. In-scope target:
  `https://app.pwn.intigriti.rocks` (tier 2).
- **Multi-tenant program catalog:** the external API lists programs from
  multiple companies (including `subsidiarycompanyintigritipentestjultwentysix
  /mytestprogram123`). That's public-catalog data, not a leak.
- **PAT auth surface is independent of cookie session.** The cookie session
  expired mid-pass but the PAT stayed valid throughout. Useful: future passes
  can use PAT-only for external API work without needing a fresh cookie.

## Hard-stop status

**Not triggered.** No 2xx with foreign submission content, no non-empty
`/payouts` records, no cross-tenant payout leak, no pre-signed URLs for
non-owned attachments, and no body length suggesting real content was returned
from any 404 response.

## What this pass closes / opens

**Closes:**
- "External API exposes submissions" hypothesis → **no**, confirmed.
- "Bazooka via external activity feed" hypothesis → **no**, feed is
  program-metadata only.
- "Payouts leak cross-tenant" check → **secure**, our account sees only our
  (zero) payouts.
- "Bearer vs Basic docs contradiction" → **Bearer only**.

**Opens (not pursued this pass):**
- **The SPA's internal activity feed** — cookie-authed, different endpoint than
  this pass's. Pass-10 recon noted other-researcher codes are visible there.
  Next pass: harvest from the SPA-side activity feed. Needs fresh cookie
  (ours expired mid-pass).
- **Multi-tenant program browsing** — the external `/programs` lists more than
  Flag Project. There may be another program on the sandbox where
  `allowCollaboration=true` is set by its originator. If we can find such a
  submission via that program's own listing/activity, the collaborator-add path
  pass-06 mapped would then test differently.
- **`{company}/{program}` handle-path routing** — the sibling noted the SPA
  uses this. External API uses `/programs/{guid}` but accepts `/programs/{handle}`
  for some endpoints (TBD). Worth testing in a later pass.

## Cross-reference

- Base URL discovery: `11-external-api-base.md`
- Full endpoint enum + bazooka details: `11-external-api-enum.md`
- Pass-10 sibling intel that motivated this: `10-sibling-recon-intel.md`
- Pass-09 architecture map: `09-architecture-map.md`
