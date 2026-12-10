# Pass 01 — File API + /api/agents probe — BLOCKED (needs authenticated accounts)

Both sub-tracks require a logged-in researcher session, which is blocked on account creation
(registration is reCAPTCHA v3 + email-verification gated — researcher must create the two accounts;
see `01-registration-flow.md`). Nothing here could run this pass. Plan preserved for when accounts exist:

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
