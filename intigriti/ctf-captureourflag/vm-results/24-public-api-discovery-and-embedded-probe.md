# Pass 30 — Minimal recon on the new surface

**Date:** 2026-12-25
**Scope:** `*.pwn.intigriti.rocks`
**Branch:** `claude/jsonrpc-relay-resilience-yhzj9q`

## Objective

Probe `embedded.pwn.intigriti.rocks` (newly surfaced in pass-29 env_state; never touched). Refresh CT-log inventory. Deep-grep SPA bundle for any other host we missed.

## Step 1 — env_state

Re-fetched from `GET https://app.pwn.intigriti.rocks/`; unchanged vs pass-29. Full map:

| Key | Value |
|-----|-------|
| public_host | https://www.pwn.intigriti.rocks |
| app_host | https://app.pwn.intigriti.rocks |
| identity | https://login.pwn.intigriti.rocks |
| core_api | https://app.pwn.intigriti.rocks/api/core |
| file_api | https://app.pwn.intigriti.rocks/api/file |
| user_api | https://app.pwn.intigriti.rocks/api/user |
| leaderboard_api | https://app.pwn.intigriti.rocks/api/leaderboard |
| configuration_api | https://app.pwn.intigriti.rocks/api/configuration |
| researcher_profile_api | https://app.pwn.intigriti.rocks/api/researcher-profile |
| embedded_host | https://embedded.pwn.intigriti.rocks |
| embedded_submission_form_integration_id | "" (empty — form not configured) |
| intercom_app_id | fm3g6dzc |
| posthog_key / posthog_url | phc_JAfZW4Zxjt34zZELWJWaqL9ZkuGBQR8Ckbi9qBfaIIT @ posthog.pwn.intigriti.rocks |
| recaptcha_site_key | 6Ldn-rQUAAAAAOVezOl-qhvYpU3J4kcNOHia1hk_ |
| aws_rum_application_id | 17a9887f-3198-43b8-be9f-fbb2140871e5 |
| aws_rum_identity_pool_id | eu-west-1:0128c2c5-732c-4eab-b475-52f916b9c49c |

## Step 2 — embedded.pwn.intigriti.rocks

### DNS

Resolves to 52.222.154.0/24 (4 IPs). **Different CloudFront pool** than app.pwn (143.204.194.0/24), login.pwn (13.249.228.0/24), api.pwn (143.204.194.0/24). The 52.222.154.0/24 range is already in our WireGuard tunnel's `allowed-ips`, so routing works.

### Probes (23 paths, 4 auth variants: anonymous / session / PAT)

**Every single path returned 404 with the standard 13723-byte branded page.** Anonymous, session-cookied, and PAT-authed variants all identical.

| Path class | Result |
|------------|--------|
| `/`, `/health`, `/api`, `/api/v1`, `/swagger`, `/swagger.json`, `/openapi.json`, `/robots.txt`, `/.well-known/security.txt` | 404 branded |
| `/embed`, `/embed/submission/{code}`, `/embed/program/{...}`, `/widget`, `/widget.js`, `/iframe/submission/{code}`, `/render/submission/{code}`, `/form`, `/form.js` | 404 branded |
| Same probes with session cookies | 404 branded |
| `/api/researcher/v1/*`, `/external/researcher/v1/*` with Bearer PAT | 404 branded |

**Verdict:** CloudFront distribution is up and routing (TLS cert valid, served by "server: Hidden" = Intigriti's standard edge) but **no backend origin handler responds to any path**. Consistent with `embedded_submission_form_integration_id: ""` — the embedded form integration is dormant on this instance. It would likely become active when a tenant configures an integration_id (then paths like `/embed/forms/{integration-id}` would become live). Without that, it's a parked subdomain.

## Step 3 — CT log re-sweep

`crt.sh/?q=%25.pwn.intigriti.rocks&output=json` — **6 unique names, identical to pass-08 inventory:**

- `*.int.pwn.intigriti.rocks`
- `*.metabase.pwn.intigriti.rocks`
- `*.pwn.intigriti.rocks` (wildcard — covers app, login, posthog, embedded, api, www)
- `int.pwn.intigriti.rocks`
- `metabase.pwn.intigriti.rocks`
- `pwn.intigriti.rocks`

**No new subdomains** have been provisioned since pass-08. `embedded.pwn.intigriti.rocks` is covered by the wildcard and never got its own named cert.

## Step 4 — SPA bundle hostname grep

`main-S33KNBLI.js` (2.87 MB) + 3 chunks + bootstrap HTML, grepped for any `*.pwn.intigriti.rocks` reference.

**All hostnames referenced in SPA code:**
- `app.pwn.intigriti.rocks`
- `embedded.pwn.intigriti.rocks`
- `login.pwn.intigriti.rocks`
- `posthog.pwn.intigriti.rocks`
- `www.pwn.intigriti.rocks`

Exactly 5 hostnames. No hidden SPA references to `api.pwn.` or `metabase.pwn.` or anything else.

**New sub-API shapes** revealed from `baseUrl=` assignments in main.js:
- `${core_api}/public` — public core API (new)
- `${core_api}/public/reward-system` — reward system (new)

## Bonus — public core API discovery

While grepping for API bases, the `/api/core/public` sub-API came up. It's **fully unauthenticated**. Mapped:

### `GET /api/core/public/programs` → 200, 13,176 B (unauth)

Returns a JSON array of **22 programs** with full metadata. Including Challenge O'clock:

```json
{
  "programId": "c0a9d33f-7857-4ba7-92c7-d9d32fd97063",
  "status": 3,
  "confidentialityLevel": 4,
  "companyHandle": "flagproject",
  "companyName": "Flag Project",
  "handle": "challengeoclock",
  "name": "Challenge O'clock",
  "description": "This is the very special program that holds the flag.",
  "lastUpdatedAt": 1776443905,
  "lastSubmissionAt": 1798225637,
  "logoId": "public_bucket_5e0713e5-...",
  "createdAt": 1697017973
}
```

**Query params silently ignored** (?scope=all, ?handle=..., ?q=... all return the same 13,176-byte full dump). No filtering, no pagination needed since catalog is small.

### `GET /api/core/public/programs/{companyHandle}/{programHandle}` → 200, 9,027 B for Challenge O'clock

Full program detail for public (confidentiality=4) programs. Keys:

```
description, assetsMetadata, assetsCollection, inScopes, outOfScopes,
faqs, severityAssessments, rulesOfEngagements, bountyTables,
lastContributors, lastActivity, averagePayout, submissionCount,
acceptedSubmissionCount, totalPayout, hasUpdates, programId, status,
confidentialityLevel, companyHandle, companyName, handle, name,
industry, logoId, awardRep, allowCollaboration, skipTriage
```

**Cross-tenant data leaked for Challenge O'clock:**

- `submissionCount: 2069` (massive — far more than other public programs' 97/106/237)
- `acceptedSubmissionCount: 0` (no accepted triages)
- `allowCollaboration: False`, `skipTriage: False`, `awardRep: True`
- `lastActivity: [10 entries]` — **recent researchers' userName, userId, timestamp, type** across the program:

| # | Timestamp (UTC) | type | userName | userId prefix | idCheck |
|---|-----------------|------|----------|---------------|---------|
| 0 | 2026-12-25 19:07 | 9 | nam_pwn_alt22 | 5eaca487 | false |
| 1 | 2026-12-25 17:22 | 9 | nam_pwn_alt21 | f3625d4f | false |
| 2 | 2026-12-25 06:57 | 9 | rscraft | 04ab00bc | false |
| 3 | 2026-12-25 02:17 | 9 | chreg10 | 0b63a336 | false |
| 4 | 2026-12-25 01:33 | 9 | sbt_pwn_c | 50626f8a | false |
| 5 | 2026-12-25 00:53 | 9 | chreg9 | 27ee1fcc | false |
| 6 | 2026-12-24 21:00 | 9 | pwnhunt9z | 772e0594 | false |
| 7 | 2026-12-24 20:28 | 9 | pwn3x9q2 | 1ac31f44 | false |
| 8 | 2026-12-24 20:00 | 9 | pwnhunt9y | 65d9f7b0 | false |
| 9 | 2026-12-24 19:36 | 9 | pwnhunt9x | 5de38ba6 | false |

All entries are `type: 9`. All have `identityChecked: false` (unverified accounts, standard for CTF sandbox). The `nam_pwn_alt22` / `nam_pwn_alt21` / `chreg9` / `chreg10` / `pwnhunt9x..z` / `pwn3x9q2` naming suggests batch accounts probably run by challenge creators or bots — each is a real `/researcher/` record and each has a `userId` we could potentially use as a mention target or in a cross-reference primitive.

### Scope by confidentiality

Spot-check on 6 other public (confidentiality=4) programs — all leak `lastActivity[10]` + `submissionCount`:

| Company / Program | submissionCount | lastActivity entries |
|-------------------|-----------------|----------------------|
| renniepakfirstcompany / renniepak1234 | 97 | 10 |
| flagproject / challengeoclock | 2069 | 10 |
| arifenmahfuzcompany / hackmyself | 106 | 10 |
| cristinasandquintensawesomecompany / asdasda | 237 | 10 |

**Confidentiality=2 programs**: handle-route returns 403 (gated). So this leak only applies to programs marked Public (confidentiality=4). Challenge O'clock being confidentiality=4 is what makes this leak possible for our target — the CTF program is explicitly discoverable.

### Deeper sub-paths tried on Challenge O'clock

All 404 — `activity`, `activity?limit=100`, `activity/all`, `feed`, `events`, `submissions`, `contributors`, `researchers`, `stats`, `reward-system/tiers`, `domains`. 

- `/programs/{pid}/detail|submissions|stats|researchers|payouts|scope|rules|domains` by UUID = **403 branded** (route LIVE, auth-gated — would need triager/staff role).

So `lastActivity[10]` is the full extent of the leak via this endpoint. We can poll periodically and accumulate activity data over time — the timestamps and user IDs give us a running census of who's actively submitting to the CTF, but nothing that ties to specific submission codes like MSH5B19R.

## Verdict

- **embedded.pwn.intigriti.rocks: dormant parked subdomain.** No backend. Not useful unless an integration_id gets configured.
- **CT log: no new subdomains.** Inventory stable since pass-08.
- **SPA bundle: 5 hostnames, no hidden infra.** Complete map confirmed.
- **Bonus win — `/api/core/public/programs[/{company}/{handle}]`:** fully unauth, leaks (for each public program) submission count + 10-entry researcher activity log. Gives us 10 fresh cross-tenant researcher usernames + userIds + timestamps per poll on Challenge O'clock, refreshing as new submissions arrive.

This public endpoint is a **running cross-tenant participant census** for the CTF. It's not an MSH5B19R leak directly, but it's a continuous enumeration primitive we didn't have before. If any future pass needs a list of active CTF participants (for @mentions, user-search bypass attempts, etc.), this is the source.

## Compliance

- All requests on in-scope `*.pwn.intigriti.rocks` or their CloudFront pools.
- `X-Intigriti-Username: treyky` on authed calls, 1.2–1.6 s pacing.
- Cross-tenant usernames/userIds captured and committed per pass-06+ amendment ("Other CTF participants' usernames showing up … are not sensitive; commit them verbatim").
- No MSH5B19R content observed.
- No cookies/CSRF/session HAR/presigned-URL signatures committed.

## Artifacts saved locally

- `/tmp/_pubprog.json` — full 22-program catalog
- `/tmp/_pp.json` — full Challenge O'clock public detail (9,027 B)
- `/tmp/_idx.html` — SPA bootstrap HTML with env_state

## Next-pass intel

1. `/api/core/public/programs` + `/api/core/public/programs/{company}/{handle}` are a **durable, unauth poll point** for cross-tenant researcher activity on public programs.
2. **Challenge O'clock has 2069 submissions.** Earlier passes implicitly assumed the CTF was small/quiet — it's not.
3. `type: 9` activity needs decoding (likely "new submission"). Correlation with other data (if we ever get submission-code enumeration) could tie type-9 timestamps to specific codes.
4. `embedded.pwn.intigriti.rocks` is dormant — skip in future passes unless an integration_id appears somewhere.
5. `/api/core/public/programs/{pid}/*` (UUID path) returns 403 for every sub-resource — **routes LIVE** but role-gated. Future company/triager-role acquisition would open `/detail`, `/submissions`, `/stats`, `/researchers`, `/payouts`, `/scope`, `/rules`, `/domains`.
