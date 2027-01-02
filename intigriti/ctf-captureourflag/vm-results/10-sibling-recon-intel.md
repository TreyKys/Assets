# Intigriti CTF — Sibling recon intel (13-page report synthesized)

Source: Chrome-side Claude's 6-phase recon sweep (OSINT + architecture
+ UI walk + Metabase + subdomains + username enum), delivered as a
PDF on 2026-12-23. Everything in this file is derived from that report.

## The headline: vuln class is officially confirmed

Intigriti's own public comms describe this CTF as **"Crack our
authorization"** with **"application-level encryption on top of
encryption-at-rest."** The vuln class is **authorization/access
control**, and the flag is in a submission. **We've been looking for
the right kind of bug.**

Nobody has cracked it yet. The Flag Project leaderboard is empty.
No public writeups. Challenge genuinely unsolved.

## Six subdomains alive (we only knew four)

| Subdomain | Status | Purpose |
|---|---|---|
| app.pwn.intigriti.rocks | Alive (VPN) | Main researcher SPA (known) |
| **login.pwn.intigriti.rocks** | **Alive** | **OIDC account management (NEW)** |
| metabase.pwn.intigriti.rocks | Alive (WAF) | Metabase EE (known) |
| posthog.pwn.intigriti.rocks | Alive | PostHog analytics (root 404 + ASCII hedgehog) |
| api.pwn.intigriti.rocks | CloudFront 403 | Likely SPA-proxied internally |
| int.pwn.intigriti.rocks | Unresolvable | Dead or specific-VPN-routed |

**login.pwn is NEW. We never knew it existed.** Hosts:
- User info (email, username, first/last name)
- **Avatar upload up to 4MB** (classic SSRF/XSS/filesize-abuse surface)
- Password change
- 2FA configuration
- Separate `__Host-Intigriti.Antiforgery` CSRF cookie (own boundary)
- Linked from main app via "Account" nav item
- OIDC correlation cookie (`__Secure-Intigriti.OpenIdConnect.Correlation*`, 15-min TTL)

**This is an entire auth-adjacent subdomain we never touched.**

## Personal Access Tokens exist

**`/researcher/personal-access-tokens` page.** Has a "Create new PAT"
button. "Researcher API" section. Links to the researcher API
knowledge base. **No PATs created yet on our account.**

PATs are programmatic API access with (probably) different scoping
than cookie auth. If the PAT-authenticated API surface includes
endpoints not exposed to the web UI, that's an entire attack surface
we've never mapped.

## Three API prefixes, not one (we missed two)

- `/api/core/researcher/*` (known)
- `/api/user/*` (partial)
- **`/api/researcher-profile/*` (NEW)**

Multiple backend services. Different code owners usually → different
authorization discipline. Worth enumerating each.

## New endpoints captured from SPA navigation

- `/api/configuration/categorytype`
- `/api/core/researcher/submissions` (GET returns current user's submissions)
- `/api/core/researcher/submission/draft` (singular, not /submission-drafts)
- `/api/core/researcher/programs/{company}/{program}/routing` (by handle, not GUID!)
- `/api/core/researcher/program/{guid}/leaderboard/alltime`
- `/api/core/researcher/programs/{company}/{program}` (program detail)
- `/api/researcher-profile/researcher/achievements/unseen`
- `/api/core/researcher/dashboard/recommended-programs/ai` (AI-powered)
- **`/api/core/researcher/programs/metrics` (POST!)** — a POST on a metrics endpoint is unusual, worth probing shape
- `/api/user/researcher/personalinfo/profile-complete`

Program handle format (`{company}/{program}`) is a parallel addressing
scheme to GUIDs. Worth testing if both are checked by the same authz
or if one is looser.

## THE ACTIVITY FEED LEAKS OTHER RESEARCHERS' CODES

This is the single most actionable intel in the whole report.

The Flag Project activity feed shows:
- Most recent submissions all dated 12/22/2026 (yesterday)
- Researchers: h0und, lechedesnatada23pwn{1-4}, yuefsapwn,
  jjctfattacker{1,2}, zakecof261222a, yyhunterv17577

**Their submission codes are visible in the feed itself.** The sibling
mentions this explicitly: "The activity feed shows other researchers'
submission codes."

**This changes the IDOR test fundamentally.** We've been testing cross-
tenant authz against MSH5B19R only. But the smarter test is against
EVERY visible other-researcher code from the activity feed.

- 403 on all = authz uniform, dead
- **403 on most, 200 on one** = the submission belongs to a researcher
  who configured something differently (e.g. allowCollaboration: true),
  AND we read the content. That's a finding even if it's not MSH5B19R —
  and it opens the mechanism for how MSH5B19R might be accessed too.

## Metabase hints (possibly literal)

Login page at `/auth/login`:
- Email placeholder: **"nicetoseeyou@email.com"** — explicit hint language
- Password placeholder: **"Shhh..."**
- Forgot password: "Please contact an administrator to have them reset
  your password" (no self-serve reset)
- Google SSO and OIDC SSO enabled in config, but client-id is null
- Password login enabled
- MFA enforcement off
- `/api/session/properties` leaks substantial config unauth
- Footer: "The OG way of writing our name… Let's never kill this one,
  F's in the chat"

The email placeholder is unusually conversational — could literally be
a hint or working credential. Worth testing: `nicetoseeyou@email.com` /
`Shhh...` (or variants of the password) on the Metabase login page.

## 25 programs across 3 pages

PWN sandbox hosts MULTIPLE programs, not just Flag Project. Other
program names contain XSS payloads as deliberate challenges (e.g.,
`"><s>{{7*7}}` baked literally into program names). **Multi-challenge
environment.** We've been tunnel-focused on one.

## Program-level contradiction worth exploiting

Program rules explicitly say **"No collaboration" — submissions must be
solo**. Yet the `/collaborators` endpoint is backend-live (returns
405/400 per verb instead of 404).

**Possible inconsistency:** the program's "No collaboration" rule may
be enforced only in UI copy, not at the backend. If the collaborator-
add endpoint works regardless of program policy, that's a real finding.
Our LCFAL1ZA returned "Submission doesn't support additional
collaborators" — which is a per-sub flag, not a program-level block.
But other researchers' submissions on the same program might have the
flag set differently.

## Interesting also-rans

- CookieYes ID: `205a0388beb0afa4ab054134`
- Anti-CSRF: `__Host-Intigriti.Antiforgery` (session scope)
- PostHog cookie description literally reads **"yolo"** — sandbox
  operators have a sense of humor; may indicate casual security on PostHog
- Google Analytics (UA + GA4), AWS CloudWatch RUM, Intercom — standard
  SaaS stack
- "Multi-account" patterns visible on leaderboard: lechedesnatada23pwn
  1-4, jjctfattacker 1-2, mactest2/3, decomarkov4/22. Several
  researchers are running 2-4 accounts for cross-tenant testing.
  **That's the foil-account pattern, in the wild.** It tells us other
  serious researchers consider cross-account tests essential.

## The refactored attack-surface ranking

**Old top-5** (my architecture map pass 09):
1. Metabase UI walk (~15-20%) ← sibling partially did this
2. AI side-channel exfil (~10-15%)
3. Submit-time overpost (~5-8%)
4. Attachment-prompt-injection (~5-8%)
5. Role elevation (~2-5%)

**New top-5 informed by the recon:**

1. **Harvest other researchers' submission codes from the activity feed,
   test cross-tenant GET on each.** (~20-30%) — the single most direct
   test of the confirmed vuln class; we have the codes, we have the
   endpoint, we know the authz pattern.
2. **Create a PAT and enumerate the Researcher API surface** (~10-15%)
   — entirely new auth model and potentially new endpoints.
3. **login.pwn account management + avatar upload** (~5-10%) — OIDC
   boundary bugs are common; avatar upload has SSRF/XSS history.
4. **Metabase login with "nicetoseeyou@email.com" / "Shhh..." literal
   test** (~3-5%) — low effort, hint is unusually specific.
5. **Program-level "No collaboration" vs backend `/collaborators`
   inconsistency** (~3-5%) — may reveal a program-policy enforcement
   gap on other researchers' subs.

Everything else from the old map (AI exfil, overpost, role elevation)
drops lower now because this list is more concrete.

## Immediate open questions the recon didn't answer

- Does MSH5B19R exist in the activity feed? (Sibling listed "recent"
  but didn't enumerate older ones — MSH5B19R might be older.)
- Does the activity feed show a timestamp or payout per entry?
- Does the "No collaboration" program rule mean the `/collaborators`
  endpoint 403s on ALL subs in the program, or only on some?
- Can we create a PAT right now on our own account?

Four small tests that would answer all of these.
