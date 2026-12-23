# Pass 07 — wide-sweep summary

**Branch:** `claude/jsonrpc-relay-resilience-yhzj9q` · **Date:** 2026-12-23 ·
**Researcher:** treyky (treykyctfmain)

Ten tracks run, one deferred. Scope-locked throughout; no hard stop triggered.
No new offensive surface opened — the sweep **tightens the secure-by-construction
picture** considerably, and the single most interesting result is a **positive
security observation** about Intigriti's unified-error discipline.

## Headline

**The 13,618-byte branded HTML 403 page is one unified error** that this
backend returns for **ownership denial, role denial, quota exhaustion, AND
nonexistent codes that match the submission route pattern**. From outside, these
four scenarios are byte-identical. No side-channel distinguishes them. That's
OWASP-recommended unified-error discipline against enumeration — and it's
*architectural*, not case-by-case.

## Results

| Track | Scope | Result | Deliverable |
|---|---|---|---|
| **A — Search** | 5 fetches | No leak. `/submissions/search` 403 (staff-only); listings 200 return own-only. Bonus: captured our userId `40019682-748d-439c-9595-808a30807b6c`. | `07-search-endpoint.md` |
| **J — Authz bypass** | 17 probes | All negative. Path normalization, header URL rewrites (`X-Original-URL`/`X-Rewrite-URL` family), and Content-Type binder switch — none desync authz from routing. Backend is **authorize-then-validate-then-bind**. | `07-authz-bypass.md` |
| **B — Listings** | 8 fetches | No leak. `/submissions/inbox`, `/programs/{pid}/dashboard/submissions/leaderboard` all 403 (route exists, role-denied). Nothing lists other researchers' data. | `07-listings.md` |
| **0 — Create-overpost** | 1 create + GET-back + DELETE | Not vulnerable. Draft DTO has 27 fields, **neither `allowCollaboration` nor `cvePublicationEnabled` among them** — those are submission-level, server-populated from program config at submit-time. | `07-create-overpost.md` |
| **C.1 — Code normalization** | 9 variants on MSH5B19R | No bypass. 7 baseline 403, 1 CloudFront 400 (null byte), 1 routing 404. Normalization is consistent across route and authz. | `07-code-fuzzing.md` |
| **C.2 — Code enumeration** | 10 random codes | **Positive finding: no existence oracle.** All 10 → 403/13,618. Server returns uniform error for "exists-not-yours" AND "doesn't exist." No code-space enumeration. | `07-code-fuzzing.md` |
| **D — Duplicate-marking** | 4 probes | No researcher-facing flow. All 404/405. Duplicate-marking is a staff/triage action. | `07-duplicate-marking.md` |
| **G — Submit-403 diagnosis** | lifecycle test | **Closed pass-05 B.1.** It's slot exhaustion (`pending-submission-slots = 0`); LCFAL1ZA occupies our one slot, no researcher path clears it. 403 is the unified error page, not an auth gate. | `07-submit-403-diagnosis.md` |
| **E — Verb-override** | 4 probes | No mismatch. All baseline 403. Backend doesn't consume `X-HTTP-Method-Override` family. | `07-verb-override.md` |
| **F — SignalR JoinGroup** | 1 attempt | Blocked at transport (WS upgrade 401 — CloudFront strips cookies; same as pass-03). Never got to invoke JoinGroup. | `07-signalr-joingroup.md` |
| **H — Metabase content enum** | — | Deferred: WAF token 11 days old (expired). | `07-metabase.md` |

## New data captured

- **Our researcher `userId`:** `40019682-748d-439c-9595-808a30807b6c` (from `/submissions` listing's `collaborators[].researcher` projection).
- **Draft DTO vs submission DTO diff:** draft has 27 fields; submission adds `allowCollaboration`, `collaborators[]`, `cvePublicationEnabled`, `cvePublicationRequest`, `events[]`, `mentionableUsers`, `stateTimeline`, `retests`, `destroyedAt`, `awaitingFeedback`, `lastViewed`, `programLogoId`, `programTwoFactorRequired`, `unreadMentionCount`, `unreadMessageCount` — all server-populated, not researcher-controlled.
- **Three route-exists-role-denied endpoints** for future reference (all 403/13,618): `/researcher/submissions/search`, `/researcher/submissions/inbox`, `/researcher/programs/{pid}/{submissions,dashboard,leaderboard}`. These exist on the API but need a company/triage seat.

## Pattern recognized: the "13,618 unified error"

Across pass-05, pass-06, pass-07:

| Scenario | Returns |
|---|---|
| Ownership denial on `/submissions/{code}` (non-owned code) | 403 / 13,618 |
| Role denial on staff-facing route (we lack the role) | 403 / 13,618 |
| Quota exhaustion on submit | 403 / 13,618 |
| Nonexistent code that matches `/submissions/{code}` pattern | 403 / 13,618 |
| ... vs a routing miss (path doesn't match any route) | 404 / 13,723 |

So **"403 on the submission-code route pattern" carries no information** about
*why* it was rejected. For a bug bounty attacker looking for IDOR, this means:

- No "exists vs doesn't exist" oracle (C.2).
- No "my role vs anyone's role" oracle (Track B 403s indistinguishable from C.2).
- No "my quota vs auth" distinction on submit (Track G).

This is deliberate hardening. Exploiting any of these needs a side-channel beyond
status + body length.

## What this pass did NOT close

- **Metabase content enumeration (Track H)** — waiting on fresh WAF token.
- **SignalR JoinGroup (Track F)** — needs browser-side execution, not VM.
- **Collaborator-add schema-validation leak** — the pass-05 `PUT /collaborators {}`
  400 revealed `{Username, Weight}`; the authz check fires *before* validation on
  non-owned codes (pass-06 Q3's shape confirms), so we can't learn more by sending
  valid bodies. Would need another error surface that doesn't reach the authz
  gate.

## Net read

Six passes landed. The target backend is **monotonically secure** against the
researcher-reachable attack surface we've mapped: authz is uniformly enforced
before any binder, validator, or handler runs, and errors are uniform across
denial types so no side-channel tells the attacker *which* check failed. The two
researcher-invokable writes we found (`PUT /collaborators`, `POST /message`) both
check ownership before body-validation (pass-06).

If a flag path exists, it is **not** at the API layer from a researcher seat. The
remaining avenues are:
1. **Staff/triage seat** (not researcher-reachable).
2. **Platform configuration** (CTF-specific flag — e.g., a submission flagged
   `allowCollaboration: true` by staff that we'd then collaborator-add onto).
3. **Metabase** (deferred, pass-05 Track C / this Track H).
4. **Social / out-of-band** — e.g., staff asked to resolve LCFAL1ZA, which would
   free our slot but not otherwise help.

Standing by for direction.
