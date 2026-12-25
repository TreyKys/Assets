# Pass 31 — Outside-the-box angles after 30 passes

**Date:** 2026-12-25
**Scope:** `*.pwn.intigriti.rocks`
**Branch:** `claude/jsonrpc-relay-resilience-yhzj9q`

## Objective

Five VM-executable subtracks testing surfaces the standard exploit frame missed in passes 15–30.

## A.1 — System-user mentions on LCFAL1ZA

Posted 7 messages on LCFAL1ZA with single @-mentions of plausible system accounts (3s pacing), then 60s wait, then re-read events[].

| Mention | POST status | Side-effect? |
|---------|-------------|--------------|
| `@admin test ping` | 200 | — |
| `@triage test ping` | 200 | — |
| `@ai test ping` | 200 | — |
| `@intigriti test ping` | 200 | — |
| `@support test ping` | 200 | — |
| `@bot test ping` | 200 | — |
| `@system test ping` | 200 | — |

**All 7 appear on events[] with user.role=RESEARCHER, user.userName=treykyctfmain, mentionedUsers=[].** Server does NOT resolve `@name` patterns into user links — the mention is prose text, no validation of the username, no "not a valid user" error, and no system response. The `mentionedUsers` field remains empty for all 7. Total events after: 17 (10 pre-existing + 7 new), still 100% ours.

**Verdict:** No automated/privileged account responds to any @mention. The mention system is either not wired (purely cosmetic prose) or requires a pre-generated mention token (not inferable from the SPA).

## A.2 — Other researchers' profile pages

### SPA pages (uniform SPA fallback)

`GET /researcher/profile/{name}` for 12 usernames (h0und, lechedesnatada23pwn, yuefsapwn, jjctfattacker, zakecof261222a, yyhunterv17577, mactest3, watch_doge_pwn7, decomarkov22, bozarco, +variants) — all returned **200, 1270 bytes** (identical SPA bundle fallback, NO user-existence oracle from size).

### API variants

Tried: `/api/core/researcher/researchers/{name}`, `/api/core/researcher/profile/{name}`, `/api/researcher-profile/researcher/{name}`, `/api/user/profile/{name}`, `/api/core/researcher/profiles/{name}`, `/api/researcher-profile/public/{name}`, `/api/researcher-profile/{name}` — all either **404 branded** or **403 catchall**.

### SPA-code-identified pattern

`main.js` had `getPublicProfile(c) = httpClient.get(\`${baseUrl}/public/profile/${c}\`)` where `baseUrl = ${env.researcher_profile_api}/researcher`. Tested the resolved pattern on 12 usernames: **every one returned 403 branded**, including `treykyctfmain` (our own). Public profile endpoint requires something beyond a session cookie (likely a share-token).

### `?username=` on /api/user/user

Tried `GET /api/user/user?username=h0und|rscraft|nam_pwn_alt22|fake|empty` — **ALL five returned the same 1932 bytes = our own profile.** The `?username` query param is silently ignored; endpoint always returns the authenticated user's data.

**Verdict:** No researcher-visible endpoint exposes another researcher's profile data. MSH5B19R author cannot be identified via profile lookup.

## A.3 — Wrapped attachment extraction

Uploaded 170-byte known plaintext (`A`×170) to draft, draft reported `size: 345` (175-byte overhead, slightly different from earlier 180-byte observations — overhead varies by ~5B). Tried **22 variants** to force the server to return the 345-byte wrapped form:

| Category | Variants | All results |
|----------|----------|-------------|
| Method | HEAD, OPTIONS, POST | 405 / 405 / 401 (CSRF) |
| Range | `bytes=0-15`, `0-350`, `170-349` | **200, 170 B plaintext (Range ignored)** |
| Accept | `octet-stream`, `encrypted`, `*/*` | 200, 170 B plaintext |
| Conditional | `If-None-Match W/"0"`, `*` | 200, 170 B plaintext |
| X- custom | `X-Encrypted: 1`, `X-Raw: true` | 200, 170 B plaintext |
| Query | `raw=1`, `format=encrypted`, `format=raw`, `wrapped=1`, `decrypt=false`, `download=raw` | 200, 170 B plaintext |
| Baseline | (no mods) | 200, 170 B plaintext, SHA matches upload |

**Range is silently ignored** — even `bytes=0-15` returns all 170 bytes. No multipart/byteranges response. Server fully decrypts before responding and never offers the raw form.

**Verdict:** No bypass path. Server-side decryption is non-selectable; ciphertext never exposed.

## A.4 — "Get credentials" button hunt

### SPA bundle grep — bundle contains `V8.Credentials`

```
V8.Credentials, V8.ProgramUpdates, V8.Leaderboard, V8.Unlisted
```

These are per-program-type feature-flag enum values. `Credentials` is a UI tab that some programs enable. Section definitions:

```
sn1 = { [BugBounty]: gK1, [Hybrid]: zK1 }
```

### Challenge O'clock FAQ — THREE conflicting answers

The program FAQ (public endpoint, pass-30) contains three alternative answers to "Where can we get credentials for the app?":

1. **"Self-register on the application but please don't forget to use your @intigriti.me address."** — points at signup with a specific email domain. `@intigriti.me` is a non-public Intigriti domain we can't register against.
2. **"Use the get credentials button in the right top corner to request credentials that are ready to use!"** — points at the V8.Credentials UI tab.
3. **"We currently don't offer any credentials to test user roles."** — the real answer for this program.

### Credential route map (both Challenge O'clock + Test CrowdRecon)

| Path | Verb | Status |
|------|------|--------|
| `/programs/{pid}/credentials` | GET | **403 branded** (route live, role-gated) |
| `/programs/{pid}/accounts` | GET | **403 branded** |
| `/programs/{pid}/test-accounts` | GET | **403 branded** |
| `/programs/{pid}/test-credentials` | GET | **403 branded** |
| `/programs/{pid}/credential-request` | GET | **403 branded** |
| `/programs/{pid}/credential-requests` | GET | **403 branded** |
| All of above | POST | 405 (verb not allowed; GET is the shape) |

Same 403-everywhere on both programs. Consistent with FAQ answer 3: feature not enabled for these programs.

**Verdict:** The "get credentials" button exists as a feature in the SPA, but is disabled for both Challenge O'clock and Test CrowdRecon. The 6 routes are role-gated at the server even when the feature is off, so no error-message shape leaks details.

## A.5 — Cross-program referencing probe

Test CrowdRecon PID: `9b1d5d66-6a2b-45a9-9b46-7d5b6a574789` (from external PAT API).

### Flow

1. `POST /programs/{TCR}/submission-drafts {}` → 200, new draft `76ad3376-186f-4b8a-b4fa-d0a206823cd0`.
2. `PUT /programs/{TCR}/submission/draft/{did}` with `title`, `pocDescription`, `impact` all containing `"FLAGPROJECT-MSH5B19R"` references → 204.
3. `GET` draft back → 200. **All MSH5B19R references echo verbatim in the three fields where we wrote them. No other field populated with MSH5B19R metadata.** No auto-expansion, no preview card, no dedupe/similarity enrichment.
4. `GET /programs/{TCR}/submission/draft/{did}/routing` → 200:
   ```json
   {"id":"76ad3376-186f-4b8a-b4fa-d0a206823cd0","originator":{"type":1,"programId":"9b1d5d66-..."},"view":1,"programHandle":"testcrowdrecon","companyHandle":"intigriti","programView":1}
   ```
   New field: `view: 1, programView: 1` — routing metadata, no cross-program MSH5B19R data.
5. Credential endpoints on Test CrowdRecon: same 403 branded as Challenge O'clock. Not enabled.
6. Cleanup: DELETE draft → 204.

**Verdict:** Cross-program draft with MSH5B19R references does not trigger any backend fetch/enrichment of the referenced submission. Field-level echo only.

## New intel for future passes

1. **`V8.Credentials` is a per-program feature flag** — `[BugBounty]: gK1` enables these sections (and `[Hybrid]: zK1` for hybrid programs). Challenge O'clock and Test CrowdRecon both have the feature disabled or empty.
2. **`@intigriti.me` email domain** referenced in Challenge O'clock FAQ as the registration path for in-scope test accounts. Not externally registrable; appears to be an Intigriti-internal domain. If it has a public MX / signup endpoint we haven't found, that would be an elevation pathway.
3. **`/programs/{pid}/credentials|accounts|test-accounts|test-credentials|credential-request|credential-requests`** are 6 LIVE routes gated behind the `V8.Credentials` feature flag and/or an Intigriti-staff/triager role. They'd open the moment either (a) a program had the feature enabled OR (b) we had elevated role.
4. **`/programs/{pid}/submission/draft/{did}/routing`** — new endpoint, returns routing metadata (`view`, `programView`). Useful shape for future recon.
5. **`?username=` query on `/api/user/user` is a no-op** (returns self). Not an IDOR, not a parameter the backend honors at all.
6. **Range header on attachment downloads is silently ignored.** Full plaintext returned for any Range. Server decrypts first, then responds — ciphertext never surfaces.

## Compliance

- `X-Intigriti-Username: treyky` on every call; 1.3–3.0 s pacing.
- `/api/user/user` dump of our own profile contains PII (email/phone/firstName) — not committed verbatim; redacted summary only.
- One Test CrowdRecon draft created + 1 attachment created + both cleaned up (DELETE → 204 each).
- No MSH5B19R content observed.
- No cross-tenant content observed on any path tested.
- Cookies/CSRF/session HAR not committed.
