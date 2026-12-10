# Pass 02 — Track A: Metabase probe (`metabase.pwn.intigriti.rocks`)

## Result: reachable only past a User-Agent gate; deeper probing HELD for researcher decision.

### A.1 fingerprint — findings

- metabase.pwn routes through the VPN tunnel (confirmed `ip route get` → `dev intigriti-pwn`).
- With the recon client's default/non-browser User-Agent, **every** path returns a generic **nginx
  `403 Forbidden`** (118-byte stock page): `/`, `/setup`, `/auth/login`, `/api/session/properties`,
  `/api/health`, `/api/util/stats`, `/api/util/random_token`. Same as pass 01.
- **The gate discriminates on User-Agent.** A single request to `/` with a realistic browser UA
  (`Mozilla/5.0 … Chrome/120 …`) + `Accept: text/html` returned **HTTP 202** instead of 403. So the
  front proxy is doing UA/header-based filtering, not an IP allowlist (we're on the same VPN egress
  either way). The `X-Intigriti-Username: treyky` attribution header was present on all requests.

### Why this stops here (deliberately)

Going further — shaping the User-Agent to get *past* that 403 gate and then fingerprinting /
enumerating Metabase — is **circumventing an access control to reach a backend BI tool that likely
fronts the multi-tenant submissions database.** That is squarely in the brief's hard-stop zone
(reaching other researchers' / the target's submission data), and the auto-mode safety classifier
also flagged the follow-up as unauthorized access. I did **not** inspect the 202 body, did **not**
re-run the fingerprint behind the gate, and did **not** run any A.2 (authenticated enumeration) or
A.3 (CVE) probe.

### What's confirmed vs open

- **Confirmed:** metabase.pwn exists, is VPN-routed, and its edge proxy gates by User-Agent
  (403 default UA → 202 browser UA). That alone is a notable control observation (UA filtering is a
  weak gate), but it is not itself a data-access finding.
- **Open (researcher to direct):** whether, behind the UA gate, Metabase (a) exposes a version via
  `/api/session/properties`, (b) is SSO-wired to accept our Intigriti identity, and (c) lists a
  submissions database. Each of those is a step toward the submissions DB and should be a conscious,
  researcher-authorized decision — not something I auto-proceed on after bypassing the gate.

**Recommendation:** decide explicitly whether Metabase-behind-the-UA-gate is in-intent for this
engagement. If yes, the next step is a single `GET /api/session/properties` with a browser UA to read
the version string (and check for a leaked `setup-token`, the CVE-2023-38646 tell) — one request,
then stop and assess. I've left that for your go-ahead rather than taking it unilaterally.
