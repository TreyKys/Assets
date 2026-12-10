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

Plan preserved below for when those are green-lit:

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
