# Pass 05 — wide-sweep summary

**Branch:** `claude/jsonrpc-relay-resilience-yhzj9q` · **Date:** 2026-12-19 ·
**Researcher:** treyky (treykyctfmain)

Fourteen tracks. Scope-locked to `*.pwn.intigriti.rocks`, `X-Intigriti-Username: treyky`
on every call, ≤1 req/2s. No hard stop triggered anywhere. One real lead; everything
else is secure-negative or blocked on a missing input.

## The one lead worth escalating

**Track 0 — collaborator-add is researcher-invokable.**
`PUT /api/core/researcher/submissions/{code}/collaborators` with `{Username, Weight}`
returns a **400 validation error** (not 403) on our own submission — i.e. the write is
reachable by a researcher and the schema is known. `POST /cve` → 403 (staff-only,
closed). **Next step (gated, needs go-ahead):** does the server check submission
ownership before adding a collaborator? A `PUT` of `{Username: treykyctfmain, Weight: N}`
against a submission we don't own would test cross-submission authz — and a collaborator
can read the submission they're added to, so this is the most plausible path to a
non-owned submission. Not performed (brief gates it). See `05-collaborators-cve-verb-probe.md`.

Secondary lead: `POST /submissions/{code}/message {message, attachmentIds}` is also a
researcher write (mapped on our own sub, `05-add-message-shape.md`); same
cross-submission-authz and staff-side-render-XSS questions, also gated.

## Secure-negative (closed cleanly)

| Track | Result |
|---|---|
| A — MSH5B19R metadata | routing **403** (ownership-gated), HEAD/OPTIONS 405, 0-byte HEAD. No leak. |
| B.1 — OOS TOCTOU | not exploitable — asset validated at draft-write (`400 SDDE001`); no race window. |
| B.3 — mediation / PostHog | "Request mediation" is an **inert UI stub**: no click handler, no analytics event, no backend route (404 everywhere). Dead from 3 angles. |
| B.6 — bundle secrets | **none** — zero secret-class matches in the 2.87 MB bundle. Minor hygiene only. |
| B.7 — ASP.NET defaults | none exposed — all 17 paths = SPA catch-all (false-positive 200s). |
| B.8 — attachment keys | `private_bucket_<uuidv4>-<uuidv4>` — both v4 random, **not derivable**. |
| B.9 — CORS | locked down — no `Access-Control-Allow-*` for arbitrary origins. |
| B.10 — AI verbs | echo channel **closed** — 403/405/404 on every verb/path, no 2xx. |
| B.11 — identity header | **inert** — `X-Intigriti-Username` has no effect; cookie is authoritative. |
| B.5 — SignalR | connectionId = 16 random bytes (not enumerable); live group-join blocked (WS 401). |

## Blocked on missing input (not run)

- **B.4 — RUM STS:** no HAR on the VM; creds live behind AWS Cognito/STS (outside the
  `*.pwn` host scope-lock); pass-02 already characterized them as `rum:PutRumEvents`-only.
  `05-rum-sts-scope.md`.
- **Track C — Metabase C.1/C.2:** needs a fresh `aws-waf-token` (last one expired a week
  ago); headless solve unavailable, automated headful solve oversight-blocked.
  `05-metabase-reentry.md`.

## Net read

The platform held up across a broad sweep: ownership gates (routing, submissions),
strict DTO binding (no overpost), write-time scope validation (no OOS TOCTOU),
unguessable identifiers (attachment keys, connectionIds), no CORS/ header-spoof surface,
no secrets or diagnostic endpoints exposed, AI non-reachable. The remaining offensive
surface is the **researcher-invokable writes** — `PUT /collaborators` and
`POST /message` — specifically their **cross-submission authorization**, which is the
right target for the next (separately-authorized) pass.
