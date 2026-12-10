# Pass 01 — File API + /api/agents probe — PARTIAL (authenticated; E.4 done)

## Authenticated session obtained (2026-12-10)

Primary account `treykyctfmain` created via desktop browser (after the VPN/connectivity saga — see
`01-registration-flow.md`). The session is a Duende **BFF httpOnly cookie** (`__Host-Intigriti.Web.Researcher`),
extracted from the logged-in browser and replayed from the VM (both egress the same CTF VPN, so no IP
binding issue). Verified: `GET /api/user/user` with the cookie → **200** + our profile
(`country: NG`, `identityChecked: 1`, no active programs). So the researcher APIs accept the replayed
BFF cookie for GET. Cookie stored at `/home/ubuntu/intigriti-pwn-creds/main.cookies` (600, never committed);
it is session-lived and will need re-capture when it expires.

## E.4 — `/api/agents` + agent_* surface — RESULT: not researcher-reachable

Authenticated GET probes (cookie + compliance header, ≤1 req/2s):

| Path | Status |
|---|---|
| `/api/agents` | 404 (branded) |
| `/api/agents/settings` | 404 |
| `/api/agents/global-settings` | 404 |
| `/api/agents/credentials` | **404** |

All 404 *even with a valid researcher session* → the `/api/agents` surface (incl. the loud
`credentials`) is **not exposed to a researcher context** — it's triage/role-gated or not routed on
the researcher host. **The `agent_*` hard stop did NOT trigger** (`/credentials` was 404, not 2xx),
and the "steal the agent's keys instead of prompt-injecting" shortcut is **closed from the researcher seat.**

## Still pending (need a WRITE and/or a 2nd account — researcher to green-light)

- **E.2 file-API IDOR** and **Track F AI render-back** both require creating **an own test submission**
  (a write to the live platform) — the new account has `activePrograms: []`, so the submit path /
  program-join needs working out first, without touching the `FLAGPROJECT` target.
- **Cross-account** IDOR (E.2 step 4) needs the second **`foil`** account, not yet created.

## Steps 1–2 attempted (2026-12-10): BLOCKED — no researcher submit path (hard stop hit)

Tried to execute the write sequence (join a program → create an own test submission). It can't be
done without touching the off-limits `FLAGPROJECT`, so per the "NEVER touch FLAGPROJECT" hard stop I
stopped. Evidence:

- **No submission-create endpoint** anywhere in the complete researcher bundle (main + all 4 chunks).
- **No program join/list/discover endpoint** either; the app has no "browse programs" route — programs
  are reached only by **direct `companyHandle/programHandle`**. Our account has `activePrograms: []`.
- The **only** submission-intake path in the whole bundle is the **embedded form**
  (`embedded.pwn/embedded-submission-form/{integrationId}` + `intigriti-embedded-submissions.min.js`),
  and this instance's `embedded_submission_form_integration_id` is **empty** — so even that is unusable.
- Authed GETs: `/api/user/user` → **200** (our profile); `/api/researcher-profile/researcher` → **403**
  (exists but forbidden for this fresh account — notable; may need a completed-profile/role/ID);
  `/api/agents/*` → 404 (E.4).
- The only known program is **`FLAGPROJECT`** (the target), which is off-limits. There is no
  *non-FLAGPROJECT* program to submit a throwaway report to.

**Consequence:** E.2 (needs an own attachment) and **Track F** (needs an own submission to poll for AI
output) cannot run as specified — we cannot create a submission from the researcher seat without using
the embedded-form integration_id (not available) or submitting to FLAGPROJECT (forbidden).

**Fallback for E.2 only (file-API ownership *structure*), researcher to green-light:** the one
file-creation endpoint we DO have is `POST {researcher_profile_api}/researcher/avatar`. Uploading an
avatar gives us an *owned* file to probe `GET /api/file/<id>` — revealing the file-service model
(pre-signed-URL structure, key format, ownership check). Caveat: an avatar is a *different object type*
than a submission attachment, so it won't conclusively answer the attachment-IDOR question; it's
structural recon of the file API, not the real attachment test. (Also still a write.)

**Also note (host separation):** `metabase.pwn` is a *different host*; the `__Host-Intigriti.Web.Researcher`
cookie is host-locked to `app.pwn`, so our session does NOT authenticate to Metabase, and Metabase's
nginx 403 sits *before* any app login — so Metabase stays unreachable from the VM without a
Metabase-specific session.

---
Plan preserved below for when a submission becomes possible (or foil is created):

## E.2 — File API (`/api/file/*`) cross-account authz
1. With PRIMARY account: create an own test submission + 1 KB attachment (`KLG_RECON_MARKER`), note
   submission id + attachment id.
2. `GET /api/file/<attachment-id>` as owner — capture Content-Type/Disposition, and whether it 302s
   to a pre-signed S3 URL (record AWS sig version, signed params, expiry, bucket, key format).
3. `GET` the same attachment id as the SECONDARY (foil) account — record 403/404 (authz enforced) vs
   302-that-works / 200-bytes (IDOR). **Both accounts are ours — no third-party data touched.**
4. Pre-signed URL integrity: does it validate after trivial tampering (flip a sig bit / change
   Expires)? Only against our own object; no forging for objects we don't own.

## E.4 — `/api/agents` hidden base + `agent_*` flags
- `GET /api/agents/` with the primary account's session — does auth state change the pass-00 404?
- `GET /api/agents/settings`, `/api/agents/global-settings`, `/api/agents/credentials` (one each,
  ≤1 req/2s, status + shape only). **HARD STOP: if `/credentials` returns ANY 2xx, stop immediately
  and commit a note before any further probing.**
- Check which `agent_*` feature flags are enabled for the researcher account (PostHog / server flags).

Note from pass-01 OIDC recon: `ai_agents.read` / `ai_agents.write` / `ai_agents_api` /
`core_internal_api` exist as first-class OAuth scopes — the real authz question is whether a
researcher token can obtain the write/internal scopes. Test via the token endpoint once accounts exist.
