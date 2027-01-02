# Pass 08 — Subdomain surface recon (result: no new surface)

## One-line result

**No new attack surface.** `int.pwn.intigriti.rocks` and 27 brute-forced
subdomains under `*.int.pwn.intigriti.rocks` **don't resolve in DNS**.
`api.pwn.intigriti.rocks` resolves (same CloudFront /24 as app.pwn) but **every
one of 23 path probes returns 404 with a 0-byte body** — auth or unauth makes
no difference. The host is reachable at the CDN but has no cache behaviors
matching any path we tried. No cross-host auth weakness.

## DNS resolution table

| Host | Resolves to | Notes |
|---|---|---|
| `api.pwn.intigriti.rocks` | **143.204.194.102** | Same CloudFront /24 as app.pwn.intigriti.rocks |
| `int.pwn.intigriti.rocks` | **(does not resolve)** | CT-log entry exists but no DNS record |
| `*.int.pwn.intigriti.rocks` (27 brute names) | **0/27 resolve** | `admin api app staff auth backend database docs dev internal portal services webhooks dashboard tools management console prometheus grafana kibana elastic jenkins gitlab registry nexus artifactory sonar` — all NXDOMAIN |

The 27 names tried under `int.pwn.intigriti.rocks` all return NXDOMAIN, consistent
with the parent zone itself having no A record. The CT-log wildcard certificate
was issued but the DNS was never provisioned (common for issued-but-unused certs,
or a now-retired deployment).

## HTTP response table — STEP 1 + 2 (unauth) and STEP 4 (authed)

### api.pwn.intigriti.rocks

| Path | Unauth | Authed (cookies) | Server/Via |
|---|---|---|---|
| `/` | 404 / 0 B | *(same)* | — / CloudFront |
| `/health` | 404 / 0 B | *(same)* | — / CloudFront |
| `/healthz` | 404 / 0 B | *(same)* | — / CloudFront |
| `/openapi` | 404 / 0 B | *(same)* | — / CloudFront |
| `/openapi.json` | 404 / 0 B | *(same)* | — / CloudFront |
| `/swagger` | 404 / 0 B | *(same)* | — / CloudFront |
| `/swagger/v1/swagger.json` | 404 / 0 B | *(same)* | — / CloudFront |
| `/api-docs` | 404 / 0 B | *(same)* | — / CloudFront |
| `/.well-known/openid-configuration` | 404 / 0 B | *(same)* | — / CloudFront |
| `/.well-known/oauth-authorization-server` | 404 / 0 B | *(same)* | — / CloudFront |
| `/graphql` | 404 / 0 B | *(same)* | — / CloudFront |
| `/api` `/api/v1` `/v1` | 404 / 0 B | *(same)* | — / CloudFront |
| `/status` `/version` | 404 / 0 B | *(same)* | — / CloudFront |
| STEP 4 (authed) — `/api/user/user` | — | 404 / 0 B | — / CloudFront |
| STEP 4 — `/auth/company` | — | 404 / 0 B | — / CloudFront |
| STEP 4 — `/researcher/` | — | 404 / 0 B | — / CloudFront |
| STEP 4 — `/api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA` | — | 404 / 0 B | — / CloudFront |
| STEP 4 — `/submissions/inbox` + 3× `/programs/{pid}/…` | — | 404 / 0 B | — / CloudFront |

### int.pwn.intigriti.rocks

Every probe failed at the DNS resolve step (no HTTP ever reached a server).

## Verdict per host

- **`api.pwn.intigriti.rocks`** → **dormant CloudFront distribution**. DNS +
  CloudFront exist, but no cache behavior matches the paths we probed. The
  0-byte 404 (vs app.pwn's 13,723-byte branded 404) indicates a *different*
  CloudFront distribution with a minimal/empty default origin response. Possible
  real paths exist that we haven't guessed (e.g. company-side namespace, a
  specific versioned prefix), but there is no researcher-reachable surface via
  the paths we checked.
- **`int.pwn.intigriti.rocks`** → **unreachable**. No DNS; probably an issued-
  but-unprovisioned subdomain from the CT-log wildcard certificate.
- **`*.int.pwn.intigriti.rocks`** (27 brute names) → **unreachable**. Zero
  resolutions. Standard infra/ops/admin/CI tool names don't exist under the
  int.pwn zone.

## Cross-host auth weakness test (STEP 4) — negative

The four role-denied endpoints from pass-07 Track B were probed on `api.pwn`
with the **same researcher cookies** that return 200/403 on `app.pwn`:

- `/api/core/researcher/submissions/inbox`
- `/api/core/researcher/programs/{pid}/submissions`
- `/api/core/researcher/programs/{pid}/dashboard`
- `/api/core/researcher/programs/{pid}/leaderboard`

Plus auth-flow entries `/api/user/user`, `/auth/company`, `/researcher/`, and
the own-sub read `/submissions/FLAGPROJECT-LCFAL1ZA`.

**All 8 probes: 404 / 0 B.** Our cookies are never evaluated — the request
doesn't reach an origin that cares. There is **no host-scoped auth weakness**:
auth cookies from app.pwn simply don't apply on api.pwn because the api.pwn
distribution doesn't have an API behind it (at least not at these paths).

Note: `__Host-` prefixed cookies are host-locked anyway (they would only be sent
to the exact host they were set on). But since we sent them explicitly as a
`Cookie:` header to api.pwn, that host-locking didn't apply client-side. The
test still answers the question: no cross-host auth exposure exists because
nothing processes them.

## Hard-stop status

Not triggered. No 2xx with content, no staff/admin/internal keyword in any
response, no successful write (none attempted). Every result was 404/0B or
DNS failure.

## Budget / scope

- 2 bare GETs (STEP 1) — scope-locked to `*.pwn.intigriti.rocks`.
- 30 doc-path probes (STEP 2, 15 × 2 hosts) — same scope.
- 27 DNS resolves (STEP 3) — local, no HTTP.
- 8 authed probes (STEP 4) — same scope.

Total: **40 HTTP requests + 29 DNS resolves**. Well under the ~60 budget. Rate
limiter honored at 2s between HTTP calls. Scope-lock verified at every call via
`check_scope()` (refuses anything not `*.pwn.intigriti.rocks`).

## What this closes / opens

**Closes:** the "CT-log-discovered subdomains are a parallel attack surface"
hypothesis. int.pwn and its wildcard don't resolve; api.pwn is dormant at the
paths standard bug-bounty recon would probe.

**Open (not pursued here):** if api.pwn is a company-side API (the `api.`
subdomain naming suggests it), its real paths might be a different prefix we
haven't guessed — e.g., `/companies/`, `/triage/`, `/customers/`, `/v2/...`,
or path-based routing from a specific `Origin` / `Referer` header. That would
require either a much larger path-fuzz (outside this pass's budget) or a
sibling-side capture from a browser that happens to hit api.pwn (none of the
app.pwn UI we've seen does; it's the API for a non-researcher persona if
anything).
