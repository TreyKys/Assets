# Pass 03 — Probe 1: Metabase MCP discovery

## One-line result

**No `.well-known` MCP discovery manifest is exposed.** Both candidate paths fall
through to the Metabase SPA catch-all route (HTTP 200 + the 1.27 MB frontend HTML),
which is the "no such endpoint" behaviour for a client-routed path. Per the brief,
MCP discovery stops here — `/api/mcp/*` was **not** walked.

## Access method validated

This is the first confirmation that **`aws-waf-token` replay works**. The researcher
solved the AWS WAF challenge in their own browser and handed over the token; the VM
replayed it via `tools/waf_solve.py --replay`. The GET reached the Metabase origin
(200, real content) instead of the 202 WAF challenge — so the token-replay path is
the working substitute for the blocked automated solve.

## What was tested (2 GETs)

| Path | Status | Body |
|---|---|---|
| `GET /.well-known/mcp.json` | 200 | 1,271,216 B — Metabase SPA `index.html` (`<!doctype html>…`) |
| `GET /.well-known/mcp` | 200 | 1,271,211 B — identical SPA shell |

Both responses are the Angular/Metabase frontend bundle, not a JSON document. There
is no AWS-WAF 202 and no `x-amzn-waf-action` header on these — the token cleared the
gate and the origin served the SPA for an unrouted path (SPA history-fallback).

## Interpretation

- The session/properties dump shows `mcp-enabled? = true` and
  `mcp-execute-sql-enabled = true`, so an MCP surface **exists** server-side.
- It is **not** advertised through a `.well-known` manifest, so there's no
  zero-auth discovery document to hand an attacker the endpoint map.
- Any actual MCP endpoints would live under `/api/*` (e.g. `/api/ee/mcp/*`,
  `/api/mcp/*`). The brief explicitly forbids walking those without a new
  go-ahead, so this probe stops cleanly here.

## Hard-stop status

Not triggered. No MCP data reader was called; no records were read. The only
content returned was the public frontend bundle.

## If pursued later (needs new go-ahead)

A single `GET /api/mcp` (or `/api/ee/mcp`) to learn the shape of its 401/403/200
would be the next bounded step — one request, then stop. Not done here.
