# Intigriti CTF — Metabase `/api/session/properties` (browser-fetched)

Source: user fetched the URL in their browser on VPN after the AWS WAF JS
challenge was solved. 847 KB JSON dumped; the critical fields are below.

## Headline results

### Dead leads (confirmed)
- **`setup-token: null`** + `has-user-setup: true` → **CVE-2023-38646 chain
  is dead.** Setup has been completed, the token was consumed.
- **Version `v1.65.4.5` dated 2026-11-16, hash `83bda4c`** → ~3 weeks old. All
  known 2023/2024 pre-auth RCEs are patched versions behind this.
- **`engines` count = 0** → **no databases are connected to this Metabase
  at all.** The "dump the submissions DB via a saved question" idea is
  dead; there is no database to query here.

### What this Metabase actually is

Fully-licensed Metabase Enterprise Edition, self-hosted, zero databases
attached, created 2026-06-11. That's not an accident.

- `is-hosted?: false` — not Metabase Cloud; sits on Intigriti's own infra
  (fronted by CloudFront + AWS WAF challenge + ALB per earlier probe).
- `cloud-gateway-ips: null` — confirms self-hosted.
- `analytics-uuid: cb10cd97-6984-4f78-97e3-027f44b48776` — unique instance fingerprint.
- `token-features` shows every expensive EE feature licensed: whitelabel,
  sandboxes, SCIM, sso (google/jwt/saml/oidc/ldap all licensed), audit app,
  admin-security-center, dashboard-subscription-filters, writable
  connection licensed (disabled), content-translation,
  embedding-SDK, serialization, dependencies, data-apps, tenants,
  multi-factor auth, snippet collections, cache granular controls.

This is **a deliberately-stood-up Metabase for the CTF**, not a leaky
corporate instance that got onto a public subdomain by accident.

## Attack surfaces that are actually enabled

### 1. MCP (Model Context Protocol) — enabled + SQL execution enabled

```
mcp-enabled? = true
mcp-execute-sql-enabled = true
agent-api-enabled? = true
ai-features-enabled? = true
```

Metabase 1.65 ships an **MCP server** that lets LLM agents execute SQL
against the instance's data. With zero databases attached the SQL blast
radius is empty **right now**, but the MCP endpoint itself is reachable.
Standard locations to probe (browser or Playwright):
- `GET /api/mcp/*`
- `GET /mcp/sse` (SignalR-style SSE, same shape we saw on `/api/user/events`)
- `GET /.well-known/mcp` or `/.well-known/mcp.json`
- `GET /api/agent/*` and `POST /api/agent/*` (the Agent API)

If any of these are reachable **unauthenticated** → big finding, because
MCP endpoints weren't meant to be world-exposed. If they require auth
but accept the WAF-bypass cookie we have, same story.

### 2. Metabot — enabled in UI but not wired to an LLM

```
metabot-enabled? = true
embedded-metabot-enabled? = true
llm-metabot-configured? = false
llm-metabot-supports-reasoning? = false
show-metabot = true
metabot-name = "Metabot"
```

The Metabot UI is live (`/metabot`, `/metabot/new`) but the backing LLM
isn't configured — so prompts are probably rejected or echoed. Still a
surface to map: the Metabot form may expose a token, a model-id endpoint,
or a feature-flag call that leaks instance config.

### 3. Auth posture (local-admin territory)

```
enable-password-login = true
google-auth-client-id = null
google-auth-enabled = false
ldap-enabled = false, ldap-configured? = false
oidc-login-providers = []
other-sso-enabled? = false
email-configured? = false
mfa-enforcement = "off"
password-complexity = {total: 6, digit: 1}
session-cookies = false         # cookies persist beyond browser close
```

Every SSO flavor is **licensed but unconfigured**. The only path in is
**local password**. `email-configured?: false` means there is also **no
password-reset channel** (no SMTP) — the admin account is a static
secret.

We do NOT brute-force this. But it tells us:
- A local admin account exists.
- MFA is OFF (feature licensed, enforcement "off").
- The one legit remaining probe is **`POST /api/session` with a nonsense
  password**: does the error distinguish "no such user" from "bad
  password"? That's a one-shot enumeration check Intigriti would consider
  fair-game for program scope work.

### 4. Public sharing / embedding

```
embedding-app-origin = null
enable-embedding-simple-feature? = true
enable-embedding-sdk-origins? = true
hide-embed-branding? = true
allowed-iframe-hosts = "youtube.com, youtu.be, loom.com, vimeo.com,
  docs.google.com, calendar.google.com, airtable.com, typeform.com,
  canva.com, codepen.io, figma.com, grafana.com, miro.com, excalidraw.com,
  notion.com, atlassian…"
```

Embedding features are enabled. **Public card/dashboard enumeration** is
worth a shot:
- `GET /api/public/card` (list)
- `GET /api/public/dashboard` (list)
- `GET /api/embed/card/<jwt>` / `GET /api/embed/dashboard/<jwt>`

If public-UUID brute-force is viable (Metabase has had info-leak CVEs
here historically), one benign enumeration call reveals it.

### 5. Other interesting flags

- `redirect-all-requests-to-https = false` — **app does not force HTTPS**.
  HSTS is handled upstream at CloudFront. If we can reach an internal
  origin directly, a plain-HTTP response is served. Not an attack by
  itself; keep in mind for any origin-pin discoveries.
- `security-center-enabled? = true` — admin-only, but the UI route
  (`/admin/security-center`) is worth an unauth probe for the shape of
  its 401/403.
- `table-data-editing? = true` — writable tables. Needs attached DB to
  matter.
- `custom-viz` family **disabled** (`custom-viz: false` in token-features)
  — kills the known XSS-via-plugin path.
- `snowplow-enabled = false` — no analytics beacons.

## What's committed (done)

- Version string, auth posture, feature inventory above.

## What's not committed

- The raw 847 KB JSON: sits in `/root/.claude/uploads/...` and
  `scratchpad/` only. Nothing sensitive, but it's redundant — this
  write-up carries every field that mattered.
- Browser `aws-waf-token` cookie: the user holds it. If the VM needs
  Metabase access for follow-on probes, either it goes Playwright (per
  the handoff I wrote) or the user hands over the token.

## Recommended next probes (budgeted, bounded)

1. **`POST /api/session` with a nonsense credential** — single call,
   browser context, see if the error enumerates user existence. One-shot,
   defensible.
2. **`GET /api/public/card` + `GET /api/public/dashboard`** — if either
   returns a non-empty list for anon, that's a direct finding. Two calls.
3. **MCP discovery one-shot** — `GET /.well-known/mcp.json` (or
   `/.well-known/mcp`). If 200, that's the shape of the whole MCP
   surface. One call.
4. **Agent API probe** — `GET /api/agent` (or `/api/agent/config`). One
   call for the shape of its 401/403/200.

None of these is more than 4 requests total. Do NOT iterate endpoint
guessing past that without a new go-ahead.

## What this changes for the CTF

The Metabase path, as a "dump the submissions DB" shortcut, is **dead**.
No databases are attached.

But Metabase on a CTF subdomain, with EE features fully licensed and MCP
enabled, is **plausibly a challenge target of its own** — "Challenge
O'clock" is the program name. The €51,337 clear-text flag could live
behind one of:
- Admin credentials (not pursued — no brute-force).
- A specific challenge path baked into this instance (public dashboard
  with the flag embedded, MCP-exposed flag, Metabot-exposed flag when
  configured).
- A vuln in v1.65.4.5 itself (nothing public yet, but the version is
  3 weeks old — worth a weekly check).
