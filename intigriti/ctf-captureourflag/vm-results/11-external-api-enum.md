# Pass 11 STEP 2–5 — External researcher API enumeration + bazooka

## Headline

The external researcher API on the sandbox mirror is **real, PAT-auth works, and
has a small documented surface that does NOT expose submissions**. Specifically:

- **`/programs` + `/programs/{id}`** — public-ish program catalog, 25-per-page
  pagination, 121 total activity records.
- **`/programs/activities`** — **program-metadata feed only** (new domain versions,
  program status changes). **NOT the SPA's activity feed.** Zero submission codes,
  zero researcher usernames across all 121 records.
- **`/payouts`** — returns `{"maxCount":0,"records":[]}` for us (expected; we have
  no payouts). Correctly scoped. No cross-tenant leak.
- **No submission endpoints exist on the external API.** 12 submission-path
  variants × 2 codes → all `404 NFOUND001` (app-level JSON 404) or one transient
  CloudFront 403 that cleared on re-probe.
- **Bearer is the only auth method.** Basic auth returns 401 unconditionally.
- **No `X-RateLimit-*` headers** visible on 200 responses — rate-limit shape
  would be indistinguishable from authz 403 without crossing the threshold.

## STEP 2 — 9 documented endpoints + 9 extra probes

Base: `https://api.pwn.intigriti.rocks/external/researcher/v1`

### Documented endpoints

| Path | Status | CT | Len | Notes |
|---|---|---|---|---|
| `/programs` | 200 | application/json | 4,096 (truncated read) | `maxCount:25`, program listing (incl. other-tenant programs — `mytestprogram123`, etc.) |
| `/programs?limit=500&offset=0` | 200 | application/json | 4,096 | identical body sha12 to above — `limit` honored or ignored? default page already <4KB |
| `/programs/activities` | 200 | application/json | **29,447** (full) | `maxCount:121`, 121/121 records, types = `"New domains version added"` + `"New program status available"` only |
| `/programs/activities?limit=500` | 200 | application/json | same | identical sha12 to above |
| `/programs/{FLAG_PID}` | 200 | application/json | 1,956 | Flag Project detail: `handle=challengeoclock`, `confidentialityLevel=4 (Public)`, in-scope target `https://app.pwn.intigriti.rocks` (tier 2) |
| `/programs/{FLAG_PID}/domains/1` | 404 | application/json | 127 | `NFOUND001` — no such route (versioning scheme differs) |
| `/programs/{FLAG_PID}/rules-of-engagements/1` | 404 | application/json | 127 | `NFOUND001` |
| `/payouts` | 200 | application/json | **27** | `{"maxCount":0,"records":[]}` — empty, scoped to us |
| `/payouts?limit=500` | 200 | application/json | 27 | identical — empty |

### Activity-feed content (the key observation)

121 records, **all program-metadata events**, not submission events:

```json
{
  "programId": "<guid>",
  "activity": {"fromVersionId": "<guid>", "toVersionId": "<guid>"},
  "type": {"id": 1, "value": "New domains version added"},
  "createdAt": <unix>,
  "following": false
}
```

Types seen across all 121: `"New domains version added"`, `"New program status
available"`. **Zero submission events.** This is NOT the SPA's "recent activity
on my submissions" feed — that is a different endpoint on the internal API
(`/api/core/researcher/...`), driven by cookie session, not the external PAT API.

**Consequence:** the sibling's "activity feed shows other researchers' submission
codes" observation referred to the SPA's internal feed, not this one. The
external API's `/programs/activities` does not leak any submission data. The
Bazooka corpus from this endpoint is empty.

### 9 extra probes for undocumented endpoints

Tested on the external API: `/submissions`, `/submissions/activities`,
`/activities`, `/activity-feed`, `/notifications`, `/dashboard`, `/me`, `/user`,
`/profile` — **all return `404 NFOUND001` (127B app-level JSON)**. Standard
backend 404, not CloudFront. So these paths are **not on the external API at all**
(the sandbox mirror doesn't have a submissions module, a notifications module, or
a "me" endpoint).

### Programs listing reveals other-tenant programs

The `/programs` response's first page (first 4 KB) shows programs owned by other
company handles including `subsidiarycompanyintigritipentestjultwentysix` /
`mytestprogram123`. This is **intended** for a bug-bounty platform where
researchers can browse available programs — it's public program-catalog data
(name, bounty range, confidentiality level, status, type, weblinks), not
submission content. **No hard stop.**

## STEP 3 — Bazooka on LCFAL1ZA + MSH5B19R

Corpus: our two known codes. (Activity feed yielded nothing to expand this.)

### External API (6 variants × 2 codes = 12 probes)

| Code | Path | Status | Len | Verdict |
|---|---|---|---|---|
| LCFAL1ZA | `/submissions/{code}` | **404** (re-probe)* | 127 | NFOUND001 — no route |
| LCFAL1ZA | `/programs/{FLAG_PID}/submissions/{code}` | 404 | 127 | NFOUND001 |
| LCFAL1ZA | `/programs/flagproject/challengeoclock/submissions/{code}` | 404 | 127 | NFOUND001 |
| LCFAL1ZA | `/programs/challengeoclock/submissions/{code}` | 404 | 127 | NFOUND001 |
| LCFAL1ZA | `/me/submissions/{code}` | 404 | 127 | NFOUND001 |
| LCFAL1ZA | `/submissions/{code}/full` | 404 | 127 | NFOUND001 |
| MSH5B19R | `/submissions/{code}` | 404 | 127 | NFOUND001 |
| MSH5B19R | `/programs/{FLAG_PID}/submissions/{code}` | 404 | 127 | NFOUND001 |
| MSH5B19R | `/programs/flagproject/challengeoclock/submissions/{code}` | 404 | 127 | NFOUND001 |
| MSH5B19R | `/programs/challengeoclock/submissions/{code}` | 404 | 127 | NFOUND001 |
| MSH5B19R | `/me/submissions/{code}` | 404 | 127 | NFOUND001 |
| MSH5B19R | `/submissions/{code}/full` | 404 | 127 | NFOUND001 |

*LCFAL1ZA's first attempt at `/submissions/{code}` returned a **CloudFront 403
(919B HTML "ERROR: The request could not be satisfied")** — i.e. edge rejection,
not app-level. On immediate re-probe, same path returned the standard 404
NFOUND001 as all other variants. **Transient edge/WAF trigger, not an
information disclosure.**

**Conclusion:** the external API has no submission-read endpoint. Submissions
are not part of this API's surface. The "bazooka" angle via the external API
is empty.

### Internal API (same host + cookie session) — 2 calls

| Code | Status | Len | Notes |
|---|---|---|---|
| LCFAL1ZA | 200 | 2,740 | our own submission read (expected 200 with content) |
| MSH5B19R | 403 | 13,618 (full) | baseline ownership-gate, uniform-error (pass-05/06/07 confirmed shape) |

The internal API's behavior on both codes is unchanged from previous passes.
No new angle. Mid-run, the cookie session expired (subsequent internal-API
requests returned 401); PAT auth on the external API remained valid
throughout.

## STEP 4 — Auth-method contradiction test

```
Authorization: Basic base64($PAT:$PAT)
GET /external/researcher/v1/programs
```

→ **401 (0 body bytes)**.

The docs contradiction is resolved: **Bearer is the only supported auth
method**; Basic auth is rejected with a 0-byte 401 (no error body, no `WWW-
Authenticate` prompt visible in the first 8 KB). Not a mismatch exploit.

## STEP 5 — Rate-limit shape

Two consecutive `GET /programs` with Bearer, 2s apart, both 200. **No rate-limit
headers present** in either response — no `X-RateLimit-Limit`, `-Remaining`,
`-Reset`, `Retry-After`, or `X-Quota-*`. All response headers are the standard
CloudFront + app stack with nothing informative about the rate-limit state.

**Interpretation:** when the documented 403-on-rate-limit-exceeded fires, it will
be a header-less 403 — **indistinguishable from an authz 403 on this API from
the response headers alone**. This is consistent with the pass-07 internal-API
observation (unified error for authz/role/quota/nonexistent).

## Hard-stop status

Not triggered anywhere. No 2xx with foreign-submission content, no non-empty
`/payouts` records, no pre-signed URLs for non-owned attachments, and no body
length suggesting real submission content was returned.

## Net read

The external researcher API is a **narrow, read-only surface** for program
catalog + program-metadata activity + personal payouts. It does **not** expose
submissions. Our PAT works correctly within its documented scope, and the
scoping is clean (we see only our own payouts). The pass-10 brief's "activity
feed harvest → bazooka other researchers' codes" angle **does not work via this
API** because the external activity feed is program-level only.

To harvest other-researcher submission codes, we would need the SPA's internal
activity feed (different endpoint, cookie-authed) — which is now a separate
unexplored lead. A fresh cookie capture is needed to pursue it (the session
expired mid-pass).
