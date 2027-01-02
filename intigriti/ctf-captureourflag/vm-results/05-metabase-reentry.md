# Pass 05 — Track C: Metabase re-entry (C.1 + C.2) — BLOCKED on fresh WAF token

## Status: not run — needs a fresh `aws-waf-token`

Both C.1 (cross-origin SSO check) and C.2 (anonymous content enumeration) require
getting past the **AWS WAF silent challenge** on `metabase.pwn.intigriti.rocks`. The
only working method is **token replay** of an `aws-waf-token` the researcher captures
in their own browser (pass-03 `02-metabase-waf-access.md`). The token from the previous
session (`/home/ubuntu/intigriti-pwn-creds/metabase-waf-token.txt`) is **~1 week old
and expired** (WAF challenge tokens live minutes). Without a fresh one, every request
returns the `202 + x-amzn-waf-action: challenge` interstitial, so neither C.1 nor C.2
can execute.

Headless solving of the challenge from the VM is not available (Playwright headless
challenge-loops; automated headful solve is blocked by the VM's safety oversight —
both documented in `02-metabase-waf-access.md`).

## What these would do (ready to run on a fresh token)

- **C.1** `GET metabase.pwn/api/user/current` with the `__Host-Intigriti.Web.Researcher`
  cookie — tests whether the Intigriti BFF session is honored cross-origin by Metabase
  (expected 401; a 200 would be a cross-origin SSO finding). Note: the `__Host-` cookie
  is host-locked to app.pwn, so this is a deliberate manual cross-origin replay.
- **C.2** 15 anonymous `GET`s (`/api/dashboard`, `/api/collection`, `/api/card`,
  `/api/snippet`, `/api/setting`, `/api/transform`, `/api/action`, `/api/metric`,
  `/api/segment`, `/api/pulse`, `/api/notification`, `/api/activity/recent_views`,
  `/api/geojson`, `/api/public/card/`, `/api/public/dashboard/`) via WAF-token replay,
  no Metabase session — looking for any 200 returning identifiable titles/snippets
  (the flag could live in a card/collection title). Pass-03 already found
  `/api/public/{card,dashboard}` (list) → 404 and the instance has 0 databases
  attached, so the realistic surface is Metabase's own metadata (collections/cards the
  CTF may have seeded), not a submissions DB.

## Unblock

Researcher captures a fresh `aws-waf-token` from a browser on the VPN (DevTools →
Application → Cookies → `metabase.pwn.intigriti.rocks` → `aws-waf-token`), pastes it or
drops it at `/home/ubuntu/intigriti-pwn-creds/metabase-waf-token.txt`, and the VM runs
both C.1 and C.2 in one batch (~16 calls) via `tools/waf_solve.py --replay`.

## Hard-stop status

Not triggered. Nothing was run.
