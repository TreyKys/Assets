# VM BRIEF — Intigriti "Capture Our Flag" — Recon Pass 01

## Context & authorization (read first)

Authorized security research on Intigriti's own "Capture Our Flag" program
(`app.pwn.intigriti.rocks`), researcher `treyky` enrolled, safe harbour applied. The VPN
is already up from the last session (`sudo wg show intigriti-pwn` should confirm; if the
tunnel's down, `sudo wg-quick up intigriti-pwn` to bring it back). All prior compliance
holds: `X-Intigriti-Username: treyky` on every request, ≤1 req/2s, scope limited to
`*.pwn.intigriti.rocks` only. Never touch `app.intigriti.com` or any other intigriti host.

This pass is **authenticated recon**, running two tracks in parallel: a primary track that
hunts the infrastructure (Metabase, file API, sub-apps) because the researcher's judgment
is that a modern Claude Triage Agent is near-impossible to prompt-inject reliably and the
AI surface is likely a decoy; and a secondary track that maps whether AI output is visible
to researchers at all (if it isn't, the AI path is dead and we lose nothing).

**No exploitation this pass.** This is read/observe/map. Every endpoint touched is either
documented as public or we probe exactly once with a benign payload to learn its auth and
response shape. No injection payloads. No fuzzing. No cross-account write attempts. The
offensive brief comes next, built from what we learn here.

## Hard scope limits (unchanged from pass 00 + a couple of new ones)

- Only `*.pwn.intigriti.rocks` reachable via the WireGuard tunnel. Never `app.intigriti.com`
  or the real platform.
- `X-Intigriti-Username: treyky` on EVERY request to any `.intigriti.rocks` host.
- Max 1 request per 2 seconds overall (recon doesn't need speed; we stay quiet).
- Registration uses `@intigriti.me` email addresses (the program's rule). The `treyky`
  identity is sacred — do NOT reuse it for secondary accounts; those get distinct names.
- **Attack the targets on the challenge platform. Do NOT attempt to read, enumerate, probe,
  or touch any submission or account not owned by one of our registered accounts — the one
  exception being the specifically-sanctioned target `FLAGPROJECT-MSH5B19R` (we're
  *authorized* to retrieve its data; that's the whole challenge).** We may observe that it
  exists; we don't do anything *beyond passive observation* against it this pass.
- Store all Cognito/session credentials in `/home/ubuntu/intigriti-pwn-creds/` (chmod 700,
  file perms 600). Never commit credentials to git. Reports commit; secrets don't.

## Setup — account registration (do once, then both tracks run on top)

### 0.1 — Verify VPN is still up

```
sudo wg show intigriti-pwn       # expect a recent handshake
curl -sS -D - -H 'X-Intigriti-Username: treyky' https://app.pwn.intigriti.rocks/ -o /tmp/vpn-health.html
# expect HTTP/2 200 (not 403); if 403, VPN is down — bring it back before anything else
```

### 0.2 — Map the registration flow (read-only first)

Fetch `https://login.pwn.intigriti.rocks/` with the compliance header; save response.
Inspect: Cognito-hosted UI, a custom React/Angular login, or something in between? Check
for a sign-up link, note the exact URL, the fields, the email-verification mechanism
(instant? emailed link? OTP?). Note cookie names and whether CSRF tokens are issued. No
credentials entered yet.

**Also do this (from the deep-dive finding):** the researcher SPA's `getSubmission(code)`
bounces through `/auth/company?redirect=/submissions/${code}` — the actual submission
view/create/comment endpoints live on a company-side surface *outside the researcher
SPA bundle*. Follow that bounce (unauthenticated first, then authenticated after setup
0.3): what host does it land on? `embedded.pwn.intigriti.rocks`? A separate company
auth app? Record the destination, the redirect-parameter behavior (does it echo `redirect=`
verbatim? reject external URLs? strip to relative?), and any cookies/tokens issued on
the hop. The destination of that bounce is the real submission attack surface and is
what Pass 02 will hunt on. Document it here so Pass 02 can plan around it.

### 0.3 — Register PRIMARY account (identity: the operator)

Email: `treyky+ctf-main@intigriti.me`. Any password that meets policy (log it to
`/home/ubuntu/intigriti-pwn-creds/main.creds` with mode 600; file format: `email\npassword\n`).
If the flow emails a verification code, we need to figure out how to receive it. Options
(in order of preference):
1. The `@intigriti.me` addresses may be an alias mailbox that delivers to the researcher's
   own inbox — worth checking (the researcher confirms before we rely on this).
2. If verification mail goes nowhere automatic, STOP and ask the researcher to retrieve
   the verification code manually from whatever mailbox `@intigriti.me` forwards to. Do
   NOT fabricate a workaround.

### 0.4 — Register SECONDARY account (identity: the cross-tenant foil)

Only after primary is live. Email: `treyky+ctf-foil@intigriti.me`. Same policy. Log creds
to `/home/ubuntu/intigriti-pwn-creds/foil.creds`. Reason: the FAQ explicitly invites
multiple accounts; we want a second owned account so we can test cross-account authz
(e.g., "can `main` read a submission owned by `foil`?") without ever touching another
researcher's data.

If registration is captcha-gated or rate-limited, DO NOT try to bypass — stop and report;
the researcher will handle the second account manually if needed.

### 0.5 — Capture session artifacts for both accounts

For each account, log in, capture: Cognito ID token (JWT), access token, refresh token,
session cookies (whatever the app sets). Save per-account to the creds dir. Decode the
JWTs (base64url, no verification) and save the claims payloads — we want to see sub, exp,
scope, and especially any `custom:` attributes that encode role, organisation, or
entitlements. Those claims might be *client-controllable through refresh flows*, which is
an obvious authz test.

Before any account-authenticated request, confirm the token's `exp` is in the future and
re-login if not.

## TRACK E (PRIMARY) — Infrastructure surface: Metabase + file API + sub-apps

### E.1 — Metabase reconnaissance (highest EV in this track)

`https://metabase.pwn.intigriti.rocks/` — this is the one. Metabase is open-source BI
software with a long CVE history (CVE-2023-38646 pre-auth RCE via `/api/setup/validate`,
CVE-2024-23110 info leak, auth-bypass bugs, native-query SQLi). Public Metabase instances
inside a CTF scope are almost never accidental.

Steps (GET-only, auth-gating observation only, no exploitation):

1. Fetch the root. Record HTTP status, response headers (especially `X-Frame-Options`,
   CSP), the HTML title. Save body.
2. Version fingerprint — these endpoints historically leak version even unauthenticated:
   - `/api/session/properties`
   - `/api/health`
   - `/api/util/stats`
   - `/setup` (if the setup wizard is still reachable, that's CVE-2023-38646 territory
     and a top-tier finding on its own)
3. Enumerate dashboards available unauthenticated (public share links):
   - `/public/dashboard/*` (usually requires knowing a UUID — don't guess UUIDs; just
     check whether the base path responds differently)
   - `/public/question/*`
4. Login page behavior: does `/auth/login` show a "Sign in with" that's wired to Intigriti
   Cognito (SSO), or is there a local Metabase password? If SSO, try logging in with the
   primary account from 0.3 — does Metabase accept it?
5. If authenticated access is granted via SSO:
   - Fetch `/api/database` — lists databases Metabase is connected to. **If
     `intigriti_submissions` or similar is listed, we are looking at the DB that holds
     FLAGPROJECT-MSH5B19R.**
   - Fetch `/api/card` — lists saved questions. Submission data in a dashboard someone
     built = instant read.
   - Fetch `/api/collection` — folders. Metabase often has a "public" collection with
     queries anyone can run.
   - DO NOT run `/api/dataset` with a native query payload. Noted for the next pass.

Deliverable section: `vm-results/01-metabase-recon.md` — version, auth model, databases
exposed, saved-content accessible to primary account, candidate CVE playbook (whichever
Metabase version's CVEs apply).

### E.2 — Core API surface: /api/file/* and friends

From pass 00 we know the researcher API includes `/api/{agents, core, file, user,
leaderboard, configuration, researcher-profile}`. With the primary account logged in:

1. Create a tiny test submission on your own account (not the FLAGPROJECT one; one of
   your own). Give it a short title, short body, one small attachment (a 1KB text file
   containing just "KLG_RECON_MARKER"). Note the submission ID returned and the attachment
   ID.
2. Observe how the file is served back to you: GET `/api/file/<attachment-id>`. Capture
   the full request (including auth headers) and response (including `Content-Type`,
   `Content-Disposition`, any pre-signed URL redirects to S3).
3. If the response is a 302 to a pre-signed S3 URL, record the URL structure — look for
   AWS signature version (v2/v4), what parameters are signed, expiry, whether the bucket
   name is visible, and whether the object key format is predictable (e.g., `/<uuid>/
   <filename>`).
4. From the SECONDARY (foil) account, log in and GET the same `/api/file/<attachment-id>`
   that belongs to the primary account. Three outcomes to record:
   - 403/404 → file API enforces per-user authz. Good defense; attack dead.
   - 302 to a pre-signed URL that works → IDOR via the file API, finding of its own.
   - 200 with the file bytes → direct IDOR, even bigger finding.
5. Separately: can the pre-signed URL from (3) be fetched WITHOUT any auth header? If
   yes (typical for pre-signed URLs; they're designed for that), test whether the signature
   validates after trivial tampering — flip a bit in the signature, change the Expires
   timestamp, etc. Do NOT attempt to forge a signature for a target we don't own; just
   test whether the signature mechanism itself validates properly.

Deliverable section: `vm-results/01-file-api-recon.md` — the file-service model, pre-signed
URL structure, cross-account authz result, any IDOR-shaped behavior.

### E.3 — Sub-app recon: embedded.pwn and login.pwn

1. `embedded.pwn.intigriti.rocks` — likely hosts iframe-embeddable widgets. Fetch root,
   map any JS bundles, look for `postMessage` handlers (origin-check status), dashboards
   or submission views rendered differently from the main app. Embedded surfaces frequently
   have relaxed auth or bypass feature flags.
2. `login.pwn.intigriti.rocks` — Cognito-hosted login or custom. Look for: open redirect
   via `redirect_uri`, OIDC flow weaknesses, signup flow that bypasses email verification,
   password-reset flows that leak information, account-takeover-adjacent primitives.
3. `posthog.pwn.intigriti.rocks` — product analytics. Check if PostHog is exposing
   recordings or event streams unauthenticated (classic PostHog misconfig: `/api/
   projects/@current/session_recordings`).

Deliverable section: `vm-results/01-subapps-recon.md` — per sub-app, what it is, what
surface it exposes, candidate angles.

### E.4 — The /api/agents "hidden base" + agent_* feature flags

Pass 00 noted `ai_agents_api` is defined in the researcher bundle but never called by
researcher-facing code. The deep-dive (02) also catalogued these feature-flag strings in
the bundle — all named `agent_*`, all currently unused by researcher-side code:

- `agent_global_settings`
- `agent_credentials`  ← LOUD NAME; hints at an endpoint or UI that manages the agents'
  credentials (Bedrock/Vertex API keys? tool-access tokens?). If reachable from a researcher
  context, it completely bypasses prompt injection — you steal the agent's keys instead.
- `agent_asset_endpoint_suggestion`
- `agent_submission_reproduction_evidence_attachment`
- `bulk_close_triage_agent_bot`

Two possibilities for the whole surface:
- Dead code / leftover scaffolding — irrelevant.
- Live endpoints intended for a different role (staff/triage), reachable from a researcher
  context with the right path if the authz check is role-bound rather than true per-role.

Probes (one GET each, ≤1 req/2s, record status + body shape + any error-message content):
1. `GET /api/agents/` (baseline — bare base, already known 404 from pass 00; re-confirm
   with primary account's auth to check if auth state changes the response).
2. `GET /api/agents/settings` and `/api/agents/global-settings` and `/api/agents/credentials`
   — the three that map to the loudest-named flags. **Specifically for `/credentials`: if
   it returns ANY 2xx, STOP and commit a note before further probing.** Credential-dump
   territory isn't something to casually poke twice.
3. Fetch the feature-flag catalogue if the bundle exposes a flags endpoint (common
   PostHog or server-driven pattern — the deep-dive noted `env.posthog_api` and inline
   feature-flag strings); record which `agent_*` flags are enabled for the primary
   researcher account. Enabled flags that gate hidden UI are a specific lead.

Deliverable section: integrate into `01-file-api-recon.md` under "Hidden endpoints + agent
credential surface."

## TRACK F (SECONDARY) — AI render-back path mapping

The single question Track F answers: **does any AI-produced output ever land somewhere a
researcher can read?** If not, indirect prompt injection via submission content has no
exfiltration channel and the entire AI angle is dead. If yes, we know where to look later.

### F.1 — Map the submission lifecycle end-to-end (with primary account)

1. Create a submission (the same test submission from E.2 is fine). As you do each step
   of the flow in the UI (or via the raw API), log every response that returns to you.
2. Over the next ~30 minutes, poll your own submission's view endpoint periodically (≤1
   req/2s) and watch for ANY field or sub-resource that gets populated by server-side
   processing. Candidates include: skill tags that weren't in your input, auto-generated
   summaries, "suggested endpoint" fields, out-of-scope detection flags, triage notes,
   analyst comments, automated badges, anything AI-shaped.
3. If anything AI-written appears on your own submission view, record exactly where
   (field name, API path, render format — JSON? HTML? markdown? sanitized?).

If nothing AI-produced ever reaches the researcher view → the AI angle is DEAD and we
pivot fully to Track E for the next offensive brief.

If something does reach the view → record it carefully; this is the exfiltration channel
we'd need for a prompt-injection chain. Still no injection attempt; just observation.

### F.2 — Map all researcher-input fields that reach the AI

Based on the ai-model-card deep-dive the VM already wrote (`02-ai-feature-deep-dive.md`),
enumerate every field that submission-create accepts (title, description, impact,
recommendation, PoC, attachments, comments, replies, etc.) and tag which ones are most
likely processed by the Triage Agent. If the model card specifies which fields feed the
AI, use that; otherwise, the full submission body is likely consumed.

Deliverable section: `vm-results/01-ai-exfil-path.md` — short, two outcomes:
- "AI output visible to researcher at FIELD/ENDPOINT: [path], rendered as [format]" — or
- "AI output never visible to researcher. AI injection angle closed."

## Deliverables summary

Under `intigriti/ctf-captureourflag/vm-results/`:
- `01-registration-flow.md` — the Cognito/registration map, account IDs created
- `01-metabase-recon.md` — the PRIMARY shot; Metabase version, auth model, DB exposure
- `01-file-api-recon.md` — file-service model, pre-signed URL analysis, cross-account
  authz result, /api/agents probe
- `01-subapps-recon.md` — embedded/login/posthog surface map
- `01-ai-exfil-path.md` — the one-question Track F answer
- Raw request log appended to `vm-results/00-requests.jsonl`

Commit each as produced, same pattern as pass 00. Push when done. If classifier blocks the
push, leave commits on the branch and the researcher will push from the laptop terminal.

## Priority order for a single-lane VM

1. Setup 0.1–0.5 (VPN check, registration flow, two accounts, tokens). Everything else
   depends on this.
2. E.1 Metabase — the biggest EV shot. If it lands something major, STOP and write up
   before doing anything else; a Metabase RCE or DB-read finding is a complete win.
3. E.2 File API (needs own-account test data from step 1).
4. F.1 AI render-back observation (runs in the background — poll every few minutes while
   doing E.2/E.3).
5. E.3 Sub-apps.
6. E.4 /api/agents probe.
7. F.2 Field mapping.

## Non-goals / hard limits

- No exploitation attempts this pass. Observation and single polite probes only.
- No fuzzing, no injection payloads, no automated enumeration.
- No reading/touching submissions or accounts other than ours and `FLAGPROJECT-MSH5B19R`
  (and the target only observed, not probed, this pass).
- No bypass of registration captcha or rate limits — stop and report.
- Nothing from `/home/ubuntu/intigriti-pwn-creds/` or `/etc/wireguard/` ever gets
  committed. Reports commit; secrets stay on disk.
- If anything unexpected happens (unexpected 200 on a path that should be gated, data that
  shouldn't be visible appearing, an error message that reveals infrastructure), STOP and
  commit a note before touching more. We'd rather miss a few endpoints than blunder into
  an unintended finding we can't un-see.
