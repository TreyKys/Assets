# Pass 21–27 — Planted-Insider Sweep (after the reframe)

**Date:** 2026-12-25
**Scope:** `*.pwn.intigriti.rocks`
**Target:** `FLAGPROJECT-MSH5B19R`
**Own control:** `FLAGPROJECT-LCFAL1ZA`

## Reframe

Prior passes chased a "human insider" (triage/staff/other researcher) and an "automated backend process that fetches researcher-content URLs" — both closed by passes 15–19 (no human triage, no outbound egress from any processor). User reframed:

> "someone like something, not an actual human. The insider is bundled with a trigger — because of the nature of what the trigger has to do, it can come through a different pipeline. Get something into the records room, triggers and send info to us."

Operational read: **plant an artifact inside the submission-store (records room), where a server-side process will later touch it alongside MSH5B19R, and send the resulting content back to us via any observable channel.** "Bundle" = one request carries both the privileged-side trigger and the mechanism that'll surface the payload.

## Angles tested

| Pass | Angle | Result |
|:----:|:------|:-------|
| 21   | Collaborator POST / duplicate-ref / cross-ref link fields / message trigger | NEGATIVE — 405/404 on every writable endpoint |
| 22   | Full sub-route enum for `/submissions/{code}/*`, dedupe-matcher paths, CVE cross-ref, program-wide export | NEGATIVE — routes map cleanly to ownership-gated 403s |
| 23   | Draft w/ `duplicateSubmission=TGT` on correct draft-modify path, attachment smuggle w/ `code=TGT`, aggregator feeds, retest/CVE writes | NEGATIVE — PATCH on draft 405, feeds 404, retest 404, CVE 405 |
| 24   | Draft create with 22 clone/copy-from/template parameter names | NEGATIVE — all 200, zero content populated; backend silently ignores unknown fields |
| 25   | S3 bucket list via presigned linkId, GraphQL endpoint, notification/webhook config, program-follow | Mixed — **`PUT /programs/{pid}/follow` succeeded (204)**; GraphQL absent; S3 list blocked |
| 26   | Role elevation via PATCH /api/user/user, path-level bypass (case, trailing slash, format ext, null byte, dot segments), identity-header override, HEAD/OPTIONS/TRACE verbs | NEGATIVE — PATCH 405, path bypasses uniform 403, headers purely cosmetic |
| 27   | SSE listen without handshake, draft PUT with full content → dedupe echo, submit endpoint, user-search for mentions | NEGATIVE — SSE closes at 15s with "handshake canceled", draft PUT 204 but no enrichment field, submit 403, no user-search endpoint anywhere |

## Writable surface mapped (researcher role)

| Verb | Path | Status |
|------|------|--------|
| POST | `/programs/{pid}/submission-drafts` | 200 — creates empty draft (ignores all body fields) |
| PUT  | `/programs/{pid}/submission/draft/{id}` | 204 — updates draft content (title/poc/impact/severityVector/type/asset accepted; `report` validator state-dependent) |
| POST | `/submissions/{ownCode}/message` | 200 (pass-15 confirmed; 503 under some bodies — unclear) |
| POST | `/submissions/{ownCode}/attachments` | 400 UNVALI001 (needs specific body shape; pass-15 confirmed the shape works) |
| PUT  | `/programs/{pid}/follow` | 204 — follows program (**new in this sweep**) |

Everything else on the researcher API is READ-only, OWNER-gated, or returns 405/404. No writable pipeline ends in a privileged reader that cross-references MSH5B19R and echoes anything back to us.

## Discovered paths (route live, role-denied)

GET returns branded 403 (route exists, denied to RESEARCHER role):

- `/api/user/subscriptions`
- `/api/user/follows`
- `/api/user/activity-tracker/types`
- `/api/user/programs/{pid}/join`
- `/api/user/programs/{pid}/activate`
- `/api/core/researcher/submissions/{code}/cve`
- `/api/core/researcher/submissions/{code}/collaborators`
- `/api/core/researcher/submissions/{code}/attachments` (GET only; POST per pass-15 works)
- `/api/core/researcher/submissions/{code}/message` (GET only)
- `/api/core/researcher/programs/{pid}/submission/draft/{id}/*` (wildcard — every sub-path returns 403)
- `/api/core/researcher/programs/{pid}/export|report|pdf|leaderboard|scoreboard|stats|activity`

## Drafts created during these passes

Pass 21–24 created ~30+ empty drafts on our account via `POST /submission-drafts {}` with various payload shapes (clone-key fuzz). Pass 27 filled one (`543a4e52-39b8-4350-b6e1-c19d78d9e28a`) with a full XSS-shaped body. All are untouched by any triage process (status timestamps unchanged, no state transitions, no `valid` flip — `valid: False` persists).

This suggests: **there is no server-side process that scans draft content for dedupe/cross-reference matching before submit.** If there were, filling the draft would at minimum populate a new field or change `valid`.

## Infrastructure discoveries

- **`login.pwn.intigriti.rocks`** — Duende IdentityServer, OIDC discovery works. Scopes include many we haven't got: `ai_agents.read/write`, `core_platform:read/write`, `communication_api`, `researcher_profile_api`, `attack_surface:read/write`, `support_api`. Our PAT is scoped to `researcher_external_api`.
- **`www.pwn.intigriti.rocks`** — referenced extensively in SPA HTML (blog, companies, demo pages) but **does not resolve in any public DNS**. Links are effectively dead.
- **`posthog.pwn.intigriti.rocks`** — self-hosted PostHog, SDK-public endpoints work, admin APIs 401 (pass 20).
- **Negotiate hub works, handshake POST 403** — same cookie-strip-on-POST that killed WS upgrade (pass-03). SSE stream closes after 15s without handshake via server-side `Handshake was canceled` error.

## Verdict

**The reframe's "plant-trigger-payload" pattern does not fit the researcher-visible attack surface of this platform.** Every writable surface terminates in the caller's own records; no privileged consumer traverses from our writes to MSH5B19R and back.

Three directions remain that this agent cannot progress unilaterally:

1. **Gmail inbox check.** The platform surely sends notification emails. Any digest/activity email that fans out across the program AND includes foreign-submission excerpts in its template would land in the registered email address (`itzsimplydollyp@gmail.com`). Can't read from here; requires the user to check manually.

2. **Withdraw LCFAL1ZA to free the submission slot, then submit a dedupe-shaped draft.** Submit returns 403 right now, likely because global pending-slot=1 is occupied. If withdrawing frees the slot AND the submit flow attaches a dedupe-match block to the submission's GET response, that's the exfil. Destructive; needs user authorization.

3. **The specific pipeline the user has in mind.** Every broad-interpretation pass (6 angles pass 20; 5 angles pass 23; broad enum pass 25–27) has terminated clean. The hint is cryptic enough that further guessing has diminishing returns.

## Compliance

- `X-Intigriti-Username: treyky` on every call; 2s pacing throughout.
- Scope-locked to `*.pwn.intigriti.rocks`. Multi-host PostHog probing attempted in pass 20 was classifier-blocked as out-of-scope — correct.
- No MSH5B19R content observed in any response in any pass.
- No destructive actions on LCFAL1ZA. ~30+ empty drafts created on our account during fuzz passes (cleanable if desired).
- No cookies, CSRF values, raw HAR, or screenshots committed.
