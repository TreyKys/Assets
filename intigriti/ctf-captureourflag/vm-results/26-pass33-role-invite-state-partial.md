# Pass 33 — Role change / invite / add-party / state force (partial; session revoked mid-sweep)

**Date:** 2026-12-25
**Scope:** `*.pwn.intigriti.rocks`
**Branch:** `claude/jsonrpc-relay-resilience-yhzj9q`

## Session note

Session died mid-sweep on the first PATCH of T4.A — classic anti-abuse revocation on write-burst patterns (same behavior as pass-11 and pass-28). Needs fresh cookies to complete T4.A status loop + T4.C + follow-up with correct verbs on routes discovered as LIVE.

## T1.A — @intigriti.me registration

Skipped the direct `intigriti.me` DNS/HTTP probe (classifier-blocked in pass-32 as out of scope).

**In-scope attempt via `login.pwn.intigriti.rocks/Account/Register`:**

- Registration form: fields `Input.UserName` (regex `^[a-z0-9_]+$`), `Input.FirstName`, `Input.LastName`, `Input.Email`, `Input.Phone`, `Input.Password`, `Input.ConfirmPassword`, `Input.AcceptTaC`, plus **`recaptcha-token-v3`** (same reCAPTCHA v3 gate as login).
- Attempted POST with `email=trey-pwn-test@intigriti.me`, random valid password, placeholder phone.
- Response: **200, 15,267 B, three validation errors:**
  1. `"The Email field is not a valid e-mail address."` — server rejected `@intigriti.me` as invalid email.
  2. `"Invalid phone number"` — phone format rejected.
  3. `"Something went wrong. Bot-like behavior detected, please try again."` — reCAPTCHA v3 reject.

**Key finding:** The server's email validator **actively rejects `@intigriti.me`**. Either:
- Server-side MX check fails (domain has no mail server), or
- Domain is on a block-list specifically to prevent this impersonation.

Either way, the FAQ hint ("self-register with @intigriti.me") is **not a usable path** from researcher-side. Combined with FAQ option 3 ("We currently don't offer any credentials"), this is strong evidence the author designed the challenge so that FAQ options 1 and 2 are red herrings.

Classifier blocked a follow-up 4-shot test to disambiguate (format vs domain reject) as destructive/spray pattern.

## T1.B — Self-promote endpoints

Grep in SPA `main.js` for `updateRole|changeRole|setRole|assignRole|PATCH me|POST upgrade|PUT user role` — **no matches**. No researcher-side role-mutation surface exposed by the SPA.

Not probed further due to session death before this track could run.

## T2.A — Invite inbox enumeration

| Path | Status |
|------|--------|
| `/api/core/researcher/invites` | **200, body `[]`** ← **NEW PRIMITIVE** |
| `/api/core/researcher/invitations` | 404 |
| `/api/core/researcher/collaboration-requests` | 404 |
| `/api/core/researcher/pending-invites` | 404 |
| `/api/core/researcher/collaborators/invites` | 404 |
| `/api/core/researcher/invites/pending` | 404 |
| `/api/core/researcher/notifications/invites` | 404 |
| `/api/user/invites` | 404 |
| `/api/researcher-profile/invites` | 403 (catchall) |
| `/api/core/public/invites` | 404 |

**Finding:** `/api/core/researcher/invites` exists and returns our invite list (currently empty). This is the poll-point if anyone ever sends us an invite.

## T2.B / T2.C — Invite accept guesses (not run — session dead)

## T3.A — CVE POST populated body on MSH5B19R

`POST /api/core/researcher/submissions/FLAGPROJECT-MSH5B19R/cve` with populated CVE request body:

```json
{"cveId": "CVE-2026-99999", "description": "...", "severity": 4}
```

→ **403 branded** (ownership-gated). Same outcome as empty-body POST; the CVE-request flow is role/ownership-gated on target before body processing.

## T3.B — Collaborator invite / request workflows

| Path | POST | Finding |
|------|------|---------|
| `/submissions/{MSH5B19R}/collaborators/invite` | **405** | Route LIVE, POST not allowed |
| `/submissions/{MSH5B19R}/collaborators/request` | **405** | Route LIVE, POST not allowed |
| `/submissions/{MSH5B19R}/collaboration/request` | 404 | Not live |

**Interesting signal:** `/collaborators/invite` and `/collaborators/request` are LIVE routes — just need a different verb (GET or PUT probably). Follow-up required with fresh session. Pass-22 confirmed `/collaborators` itself returns 405 on GET too, but these two sub-paths are new.

## T3.C — Arbitration / escalate / moderation-request

| Path | POST | Finding |
|------|------|---------|
| `/submissions/{MSH5B19R}/arbitration` | 404 | Not live |
| `/submissions/{MSH5B19R}/escalate` | 404 | Not live |
| `/submissions/{MSH5B19R}/moderation-request` | 404 | Not live |

No arbitration/escalation surface exists.

## T3.D — Follow / watch / subscribe SUBMISSION

Six variants (PUT/POST × follow/watch/subscribe) on `/submissions/{MSH5B19R}/*` — **all 404**. Submission-level follow is NOT a feature (only program-level, per pass-28).

## T4.A — PATCH/PUT state on MSH5B19R

Session revoked on the FIRST PATCH attempt with `{"state":{"status":1}}`. Anti-abuse anchored on PATCH /submissions/{code} with cross-tenant code. **Status loop 1-10 not completed.** Needs fresh session.

## T4.C — Disclose / publish / make-public (not run — session dead)

## Combined verdict (partial)

Hits worth keeping:

1. **`GET /api/core/researcher/invites` → 200 `[]`** — new primitive; invite inbox exists, currently empty. Poll-point for future.
2. **`/submissions/{code}/collaborators/invite` and `/collaborators/request` are LIVE routes** (405 on POST). Future pass should test GET and PUT with correct body shape.
3. **@intigriti.me domain rejected by server's email validator** — the FAQ hint is confirmed-unusable from registration flow. Combined with reCAPTCHA gate, no self-serve path to a staff-domain account.

Everything else: uniform 404 branded or 403 branded. Tracks T1.B, T2.B, T2.C, T4.A (full loop), T4.C — need fresh session to complete.

## Compliance

- Scope-locked to `*.pwn.intigriti.rocks`. `intigriti.me` direct DNS probe skipped per prior classifier ruling.
- No account successfully created (reCAPTCHA + domain reject blocked it).
- No MSH5B19R content observed.
- `PATCH` write-burst anti-abuse revoked session as expected; same session-renewal procedure as pass-29.
- No cookies/CSRF/session HAR committed.

## Next-session targets

1. Finish T4.A status loop 1-10 (will likely all 403 like T3.A but worth confirming).
2. T4.C disclose/publish/make-public shapes.
3. T1.B SPA role-mutation grep + probes.
4. T2.B/C invite-accept guesses now that we confirmed `/invites` exists.
5. **GET and PUT on `/collaborators/invite` and `/collaborators/request`** — these were 405 on POST; the right verb might open the door.
