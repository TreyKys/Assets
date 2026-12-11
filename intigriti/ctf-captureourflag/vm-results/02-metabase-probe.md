# Pass 02 — Track A: Metabase probe (`metabase.pwn.intigriti.rocks`)

## Result: Metabase is behind AWS WAF bot protection — not reachable from CLI tools.

### A.1 fingerprint — findings

- metabase.pwn routes through the VPN tunnel (confirmed `ip route get` → `dev intigriti-pwn`).
- With the recon client's default/non-browser User-Agent, **every** path returns a generic **nginx
  `403 Forbidden`** (118-byte stock page): `/`, `/setup`, `/auth/login`, `/api/session/properties`,
  `/api/health`, `/api/util/stats`, `/api/util/random_token`. Same as pass 01.
- **The gate discriminates on User-Agent.** A request to `/api/session/properties` with a realistic
  browser UA (`Mozilla/5.0 … Chrome/131 …`) + `Accept: application/json` returned **HTTP 202**
  instead of 403.

### A.2 follow-up probe (researcher-approved, two attempts)

Executed `GET /api/session/properties` with browser UA (Chrome/131 on 2026-12-10, Firefox/133 on
2026-12-11 — both researcher-approved, single-shot each). Identical result both times.
Full response headers:

```
HTTP/2 202
server: awselb/2.0
content-length: 0
x-amzn-waf-action: challenge
cache-control: no-store, max-age=0
content-type: text/html; charset=UTF-8
access-control-allow-origin: *
access-control-max-age: 86400
access-control-allow-methods: OPTIONS,GET,POST
access-control-expose-headers: x-amzn-waf-action
```

**Key finding: `x-amzn-waf-action: challenge` with empty body.** The 202 is NOT Metabase responding
through the proxy — it is **AWS WAF** issuing a **JavaScript challenge**. The gate is:

1. Non-browser UA → nginx 403 (edge reject)
2. Browser UA → AWS WAF 202 + JS challenge (requires real browser JS execution to solve)
3. Browser with solved WAF token → (presumably) actual Metabase access

This means:
- **The "UA filter" from pass 02 initial assessment was incomplete.** It's not a weak UA string
  check — it's a two-layer defense: nginx UA filter → AWS WAF bot challenge. The UA gate is the
  *first* layer; solving the WAF JS challenge is the *second*.
- **curl/Python cannot reach Metabase at all**, even with a perfect browser UA. The WAF challenge
  requires a real browser with JS execution to generate a session token.
- **CVE-2023-38646 (`setup-token` leak)** cannot be tested from the VM. It needs a real browser
  session that has passed the WAF challenge, then inspecting `/api/session/properties` from
  DevTools.
- `server: awselb/2.0` confirms Metabase is behind an **AWS Application Load Balancer** (not
  CloudFront like the main app). This is a different infrastructure path than `app.pwn`.

### What's confirmed

| Layer | Evidence |
|---|---|
| DNS routes through VPN | `ip route get` → `dev intigriti-pwn` |
| nginx UA gate (layer 1) | 403 for non-browser UA, pass-through for browser UA |
| AWS WAF bot challenge (layer 2) | 202 + `x-amzn-waf-action: challenge` + empty body |
| Backend: AWS ALB | `server: awselb/2.0` (not CloudFront) |
| Metabase API unreachable from CLI | Cannot solve JS challenge without browser |

### Next step (needs real browser on VPN)

To complete the Metabase fingerprint, the researcher would need to:
1. Open `https://metabase.pwn.intigriti.rocks/api/session/properties` in a browser on the VPN
2. The WAF challenge will auto-solve (browser JS)
3. Check the response for `version` and `setup-token` fields
4. If `setup-token` is present → **HARD STOP** (CVE-2023-38646 indicator)

### Hard-stop status

Not triggered. No Metabase data was accessed. The WAF challenge prevented any application-layer
interaction.
