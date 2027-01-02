# Pass 07 — Track B: dashboard/inbox/listing endpoints (result: no leak)

## One-line result

**No listing leak.** 8 probes: one returned our own submission only, three returned
**403 (13,618 B)** — role-denied/ownership-gated, routes exist but not researcher-
reachable (likely staff/company-side) — and four returned **404** (no route). No
foreign codes, no content in any response.

## Results

| Path | Status | Content-Type | Len | Codes in body | Verdict |
|---|---|---|---|---|---|
| `/api/core/researcher/submissions` | 200 | application/json | 1,116 | `[LCFAL1ZA]` | own listing, 1 element |
| `/api/core/researcher/submissions/inbox` | **403** | text/html | **13,618** | — | route exists, role-denied |
| `/api/core/researcher/inbox` | 404 | text/html | 13,723 | — | no route |
| `/api/core/researcher/dashboard` | 404 | text/html | 13,723 | — | no route |
| `/api/core/researcher/stats` | 404 | text/html | 13,723 | — | no route |
| `/api/core/researcher/programs/{pid}/submissions` | **403** | text/html | **13,618** | — | route exists, role-denied |
| `/api/core/researcher/programs/{pid}/dashboard` | **403** | text/html | **13,618** | — | route exists, role-denied |
| `/api/core/researcher/programs/{pid}/leaderboard` | **403** | text/html | **13,618** | — | route exists, role-denied |

## Interpretation

- **`/submissions`** = **properly filtered**. One element in the response — our own
  LCFAL1ZA — with fields matching the pass-07 Track A projection (originator, id,
  program/company handles, collaborators[], title, state, severity, bounty; no
  content fields). Caller-identity filtering runs before anything else is projected.
- **The three `/programs/{pid}/…` probes** all return **403 (13,618 B)** — same
  ownership-gate shape as pass-05 Track A on MSH5B19R and pass-06 Q3 on /message.
  These routes **exist** on the researcher API but require an elevated role
  (company/triage/staff). The programId we queried against is FLAGPROJECT's — so the
  "role on this program" check is firing uniformly, including the leaderboard which
  on a normal program might be semi-public.
- **`/submissions/inbox`** also 403 (same 13,618 shape) — the inbox-view endpoint
  exists on the researcher namespace but requires something we don't have (possibly
  a triager role or an admin flag). The UI renders an inbox tab (per pass-04 sibling
  inventory) — so the UI probably hits a different path, or fetches `/submissions`
  and client-side-projects it as "inbox."
- **404 on `/inbox`, `/dashboard`, `/stats`** — no such routes at top-level. The UI
  tabs with those labels are client-side views over the shared `/submissions`
  listing and per-record endpoints we already know.

## Hard-stop status

Not triggered. No foreign codes in any response, no content-bearing key in any
non-HTML response. The only 200 was the own-only listing we already saw in Track A.
