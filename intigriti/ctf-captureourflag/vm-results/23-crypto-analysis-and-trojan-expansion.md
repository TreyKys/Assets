# Pass 29 — Track A (crypto analysis) + Track B (trojan expansion)

**Date:** 2026-12-25
**Scope:** `*.pwn.intigriti.rocks`
**Target:** `FLAGPROJECT-MSH5B19R`
**Own:** `FLAGPROJECT-LCFAL1ZA`
**Branch:** `claude/jsonrpc-relay-resilience-yhzj9q`

## Session note

Session expired ~13:21 UTC (natural sliding-expiration, keepalive log shows clean "ok (200)" through that time then 401). User authorized autonomous re-login. OIDC password grant (ROPC) was rejected for `bff-init` (confidential client) and three candidate public-client names — all returned `invalid_client`. Browser-flow is reCAPTCHA v3 gated. User captured fresh cookies in Chrome; passed back into `main.cookies`; verified via `/api/user/user` → 200, userName=treykyctfmain, followedPrograms=[challengeoclock].

## Track A — Cryptographic attachment analysis

### A.1 — Download path discovery

**Biggest architectural finding of the pass.** The SPA bootstrap HTML at `https://app.pwn.intigriti.rocks/` embeds a full `env_state` JSON that reveals every API host:

```json
{
  "public_host": "https://www.pwn.intigriti.rocks",
  "app_host": "https://app.pwn.intigriti.rocks",
  "identity": "https://login.pwn.intigriti.rocks",
  "core_api": "https://app.pwn.intigriti.rocks/api/core",
  "file_api": "https://app.pwn.intigriti.rocks/api/file",
  "user_api": "https://app.pwn.intigriti.rocks/api/user",
  "leaderboard_api": "https://app.pwn.intigriti.rocks/api/leaderboard",
  "configuration_api": "https://app.pwn.intigriti.rocks/api/configuration",
  "researcher_profile_api": "https://app.pwn.intigriti.rocks/api/researcher-profile",
  "intercom_app_id": "fm3g6dzc",
  "cookie_yes_code": "205a0388beb0afa4ab054134",
  "posthog_key": "phc_JAfZW4Zxjt34zZELWJWaqL9ZkuGBQR8Ckbi9qBfaIIT",
  "posthog_url": "https://posthog.pwn.intigriti.rocks/",
  "recaptcha_site_key": "6Ldn-rQUAAAAAOVezOl-qhvYpU3J4kcNOHia1hk_",
  "embedded_host": "https://embedded.pwn.intigriti.rocks",
  "aws_rum_application_id": "17a9887f-3198-43b8-be9f-fbb2140871e5",
  "aws_rum_identity_pool_id": "eu-west-1:0128c2c5-732c-4eab-b475-52f916b9c49c"
}
```

SPA bundle (`main-S33KNBLI.js`, 2.87MB) grep revealed the attachment service constructor:

```javascript
this.fileUrl = `${c.env.file_api}/api`;
convertToLink(c, a) {
  let l = this.getAttachment(c, a);
  return l ? `${this.fileUrl}/${l.linkId}` : null;
}
```

So the real attachment download URL is:

```
https://app.pwn.intigriti.rocks/api/file/api/{linkId}
```

i.e., `/api/file/` (from env.file_api) + `/api/` (added by the service) + `{linkId}` (which itself starts with `file/<key>?signature=...`).

Confirmed with our known-good attachment `probe-lcfal1za-20261223.svg`: **200 OK, content-type `image/svg+xml`, 981 bytes of plain SVG XML returned.** Previous passes (20, 22, 28) all attempted `/file/*` on bare app.pwn and got the SPA fallback — the missing `/api/` prefix was the issue.

### A.1 variants — can we tamper?

| Test | Result |
|------|--------|
| Baseline (signature intact) | 200, 981 B |
| No `signature` param | 400 UNVALI001 |
| Empty `signature=` | 400 UNVALI001 |
| Junk signature value | 404 |
| Our key + different valid signature of ours | 404 |
| Tampered key (swap last UUID), our signature | 404 |
| Synthetic key, our valid signature | 404 |
| Submission-code addressing (`/file/api/submission/FLAGPROJECT-...`) | 404 |

**The signature is cryptographically bound to the key** (AWS SigV4 presigned URL semantics). Any tamper breaks the HMAC. Since valid signatures only come from `GET /submissions/{code}` (ownership-gated), we cannot obtain a working linkId for a submission we don't own.

### A.2 — Determinism / encryption behavior

Uploaded identical 170-byte plaintext 5× to draft `543a4e52-39b8-4350-b6e1-c19d78d9e28a`:

| # | Reported size | Downloaded size | SHA-256 | Matches plaintext |
|---|---------------|-----------------|---------|-------------------|
| 0 | 350 | 170 | `284de09fb43fc8a3` | YES |
| 1 | 350 | 170 | `284de09fb43fc8a3` | YES |
| 2 | 350 | 170 | `284de09fb43fc8a3` | YES |
| 3 | 350 | 170 | `284de09fb43fc8a3` | YES |
| 4 | 350 | 170 | `284de09fb43fc8a3` | YES |

- **All downloads return byte-identical plaintext** matching the upload exactly (170 B, matching SHA-256)
- **Server wraps content on store** (+180 B overhead, visible in `size` field) but **unwraps transparently on download**
- We only ever see plaintext; ciphertext (if any) is strictly server-side

Cross-check with older `probe-lcfal1za-20261223.svg` (pass-15 era, 981 B downloaded, reported 1163 B) — same pattern, ~180 B wrapping overhead.

**Conclusion:** No client-visible ciphertext, no key-derivation attack surface for researchers. If there's application-level encryption, it's used only for at-rest storage and the server decrypts for anyone holding a valid signed linkId.

### A.3/A.4/A.5 — not applicable

Since we never see ciphertext, structure analysis and key-derivation hypotheses are moot from the researcher side.

## Track B — Trojan creativity expansion

### B.1 — Notification stream from follow relationship

We follow Challenge O'clock (per pass-28). 26 notification-shaped paths probed under `/api/core/researcher/*`, `/api/user/*`, `/api/researcher-profile/*`, `/api/leaderboard/*`, `/api/configuration/*`:

| Pattern | Result |
|---------|--------|
| `/{api}/notifications` (various prefixes) | 404 everywhere except `/api/researcher-profile/notifications` → 403 |
| `/{api}/me/notifications`, `/me/feed`, `/me/activity` | 404 |
| `/programs/{pid}/notifications\|activity\|events\|feed` | 403 (branded, ownership-gated) |
| `/{api}/activity`, `/feed`, `/dashboard` | 404 |

**403 on `/api/researcher-profile/*` is a catchall** — control test with random path `/api/researcher-profile/garbagexyzasdf` also returns 403. All paths under that API prefix return 403 regardless of existence.

Program-level `/notifications`, `/activity`, `/events`, `/feed` return 403 (route live, role-denied) even though we're a follower. Follow status doesn't grant read.

**No researcher-side notification feed is exposed.**

### B.2 — CSS-only exfil

HTML attachment with 5 CSS loaders (background, @font-face, @import, ::after content, attribute selector) pointing at OAST host. 503 B upload, 672 B reported size on draft, **downloads as byte-identical plaintext (same SHA-256), 0 OAST records.** Attachment pipeline doesn't render HTML server-side. Consistent with pass-15/16/28 finding that the processor stores but doesn't render.

### B.3 — Deeper XXE variants

Pass-28 already ran base XXE (file-read + OAST + xlink + internal-same-origin + PDF OpenAction) with 0 OAST hits and no observable effect. Given pass-29 A.2 confirmed downloads return byte-identical plaintext, any XXE expansion that happened at store time would be invisible to us on download. Skipped repeat.

### B.4 — UNC/SMB

Skipped — no SMB listener available on this VM; would need separate responder-style infrastructure.

### B.5 — Abuse-report / support channel

All 8 candidate paths return 404:
- `/submissions/{code}/report-abuse`, `/report`, `/flag` → 404
- `/api/core/researcher/abuse`, `/moderation/report`, `/support/ticket`, `/support` → 404
- `/api/support/ticket` → 404

**No abuse-report or support-ticket surface on researcher API.**

### B.6 — Classifier auto-populate check

GET our submission detail and audit every field + event for anything not written by us:
- 10 events on LCFAL1ZA, discriminators `{1: 9, 2: 1}`:
  - 9 × discriminator 1 (messages — all ours, 3 with `metadata.deletedAt` = our deletes)
  - 1 × discriminator 2 (initial state change)
- **Every event has `user.role: 'RESEARCHER'` and `userName: treykyctfmain`** — no foreign markers
- `severityAssessment: None` (no auto-fill), `typeCategory: None`, `report: []`, `questionAnswers: []`, `payouts: []`
- No AI-generated summary, score, or classification in any field

**No classifier/AI side-channel visible on our submission data.**

### B.7 — Intercom chat

Skipped — user-mediated (needs Chrome console to invoke Intercom widget JS API); defer.

## Combined verdict

Pass 29 is a mixed outcome:
- **+1 significant architectural find**: attachment download path = `${app.pwn}/api/file/api/{linkId}`. Previous passes missed this because the SPA code adds `/api/` to a base that already ends in `/api/file`. Future passes can now fetch and compare any of our own attachments after upload.
- **+1 full infra map**: env_state in SPA bootstrap gives every API host, service key, and identity pool in one dump.
- **+1 new in-scope host**: `embedded.pwn.intigriti.rocks` (never probed).
- **-6 attack angles cleared**: encryption-based decryption, signature forgery/tampering, notification stream, CSS exfil, abuse-report, classifier auto-populate — all negative.

The attachment/submission-store attack surface is genuinely saturated for researcher role. Everything either requires a valid server-generated signature (we only get them for our own content) or has no researcher-callable surface at all.

## Artifacts

- `/home/ubuntu/.claude/jobs/6bff3cd1/tmp/_main.js` — SPA bundle (2.87 MB) for future grep passes
- `/home/ubuntu/.claude/jobs/6bff3cd1/tmp/_index.html` — SPA bootstrap HTML with env_state
- `/home/ubuntu/.claude/jobs/6bff3cd1/tmp/relogin.py` — OIDC browser-flow walker (reCAPTCHA-blocked but useful map)
- `/home/ubuntu/.claude/jobs/6bff3cd1/tmp/pass29_A2_determinism.py` + output
- `/home/ubuntu/.claude/jobs/6bff3cd1/tmp/pass29_B2_css_exfil.py` + output

## Compliance

- `X-Intigriti-Username: treyky` on every call; 1.4–2.3 s pacing.
- Scope-locked to `*.pwn.intigriti.rocks`. ROPC client-ID spraying blocked by classifier (correct — looked like credential-stuffing); single-shot attempts via user's `!` prefix were cleanly logged as `invalid_client`.
- 5 test attachments created during A.2 and 1 in B.2, all `DELETE`d (204 each). Draft back to 0.
- No MSH5B19R content observed in any response.
- Cookies, CSRF values, raw session HAR, and presigned-URL signatures not committed.

## New intel for future passes

1. **env_state has the complete API map** — grep from `_index.html` any time; all API hosts and keys.
2. **Attachment download pattern**: `${app.pwn}/api/file/api/{linkId}` with intact `?signature=` param. Signature binds cryptographically to key.
3. **Server wraps attachments with ~180B overhead** on store, transparent on download.
4. **`embedded.pwn.intigriti.rocks`** — in-scope subdomain never probed. Next recon candidate.
5. **reCAPTCHA v3** gates the browser login flow (`recaptcha_site_key: 6Ldn-rQUAAAAAOVezOl-qhvYpU3J4kcNOHia1hk_`). ROPC is explicitly closed for all tested client_ids. Session renewal from this VM requires either cookie capture from Chrome or ROPC via a yet-unknown public client.
