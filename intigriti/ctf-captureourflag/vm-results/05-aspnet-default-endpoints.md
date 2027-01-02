# Pass 05 — B.7: ASP.NET default/diagnostic endpoints (result: none exposed — SPA catch-all)

## One-line result

**No diagnostic endpoint is exposed.** All 17 probed paths return **200 with the exact
same 235,179-byte Stencil SPA shell** (`index.html`) — the frontend's history-fallback
serving the app for any unmatched path. The 200s are **false positives**, not
swagger/hangfire/elmah/metrics/openapi exposures.

## Evidence

Every path returned `Content-Type: text/html`, length **235179**, body beginning
`<!doctype html><html lang="en" data-stencil-build="…" class="hydrated">` with the
cookieyes loader — i.e. the public SPA shell. The only per-response difference is the
`data-stencil-build` cache-bust hash. A real swagger/openapi/health endpoint would
return JSON or a distinct HTML UI; a hangfire/elmah dashboard would be its own app.
None did.

| Path | Status | Body |
|---|---|---|
| `/health` `/healthz` `/ready` `/livez` | 200 | SPA shell (catch-all) |
| `/metrics` | 200 | SPA shell |
| `/swagger` `/swagger/index.html` `/swagger/v1/swagger.json` | 200 | SPA shell |
| `/api-docs` `/openapi` `/openapi.json` | 200 | SPA shell |
| `/.well-known/openid-configuration` `/.well-known/oauth-authorization-server` | 200 | SPA shell |
| `/_debug` `/_profiler` `/hangfire` `/elmah` | 200 | SPA shell |

## Interpretation

`app.pwn.intigriti.rocks` is fronted by the SPA host (Stencil). Any path that is not
an `/api/*` route or a known static asset falls through to `index.html` (standard SPA
client-side-routing fallback). So these bare diagnostic paths never reach the ASP.NET
backend — they're absorbed by the frontend.

Consequence: this probe **cannot** surface backend diagnostic endpoints from the
`app.pwn` edge; real health/swagger (if any) would live under `/api/...` or on a
non-public host. Note the genuine OIDC discovery doc lives on **login.pwn**
(`login.pwn.intigriti.rocks/.well-known/openid-configuration`, mapped in pass 01), not
app.pwn.

## Hard-stop status

Not triggered. The only content returned was the public SPA shell. No diagnostic data,
no secrets, no admin UI. Negative result — no diagnostic-endpoint exposure at the edge.
