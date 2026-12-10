# Pass 01 — Metabase recon (`metabase.pwn.intigriti.rocks`)

**Result: reachable on the VPN but gated — blanket nginx 403 to unauthenticated, VPN-sourced
requests. Version fingerprint not obtainable without an authenticated session.** No exploitation
attempted; stopped at the gate.

## What was observed (GET-only, compliant)

| Path | Status | Body |
|---|---|---|
| `/` | **403** | generic **nginx** `<center><h1>403 Forbidden</h1></center>` (NOT the app's branded CloudFront 403) |
| `/api/session/properties` | 403 | same nginx 403 |
| `/api/health` | 403 | same nginx 403 |

## Routing sanity (this is Metabase's own gate, not a tunnel miss)

- Metabase A records `54.217.107.239 / 99.81.109.102 / 40.180.115.132` are **stable** and all inside
  the VPN-routed ranges; `ip route get 40.180.115.132` → `dev intigriti-pwn src 10.0.12.241`
  (confirmed through the tunnel).
- At the same moment, `app.pwn.intigriti.rocks/` returned **200** — tunnel healthy.
- So the 403 is **Metabase's own front-proxy (nginx) refusing us** — being on the VPN is necessary
  but not sufficient. Most likely it requires the authenticated BFF session (the
  `__Host-Intigriti.Web.*` cookies) or a stricter/internal allowlist. The `40.180.115.x` /
  `54.217.107.x` / `99.81.109.x` addresses look like a **direct EC2/ALB**, not CloudFront — i.e. a
  separately-fronted service.

## Why no further probing

- All version-leak endpoints (`/api/session/properties`, `/api/health`, `/api/util/stats`) sit
  behind the same nginx 403, so **version/CVE fingerprinting is not possible unauthenticated.**
- `/setup` reachability and the SSO-login path (brief E.1.4–5) require either an authenticated
  session or hitting the Metabase login UI, which the nginx gate currently blocks.
- Repeatedly probing a uniformly-gated host would just be noise (and drifts toward scanning), so
  recon stops here.

## Next (after accounts exist — researcher-gated)

Re-run E.1 with the primary account's BFF session cookies attached: does the nginx gate open for an
authenticated researcher? If yes → version fingerprint, `/api/database` (is `intigriti_submissions`
listed?), `/api/collection`, `/api/card` **without reading third-party submission content** — per
the hard stop, if saved questions/dashboards expose other participants' or the target's data, STOP
and write up rather than read. If the gate stays 403 for a researcher, Metabase is staff-only and
this track is likely dead from a researcher context.
