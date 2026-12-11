# Pass 02 — Offensive probing summary

**Branch:** `claude/jsonrpc-relay-resilience-yhzj9q`
**Dates:** 2026-12-10 through 2026-12-11
**Researcher:** treyky (treykyctfmain)

## What was done

Pass 02 probed eight tracks (A–H) from the researcher seat against FLAGPROJECT on
`app.pwn.intigriti.rocks`, using our own authenticated session and our own drafts/submissions.
No other researcher's data was accessed. All hard stops were honored.

## Track results

| Track | Target | Result | Deliverable |
|---|---|---|---|
| A — Metabase | `metabase.pwn.intigriti.rocks` | **Blocked by AWS WAF.** Two-layer defense: nginx UA gate + WAF JS challenge. CLI tools cannot reach Metabase; needs real browser. | `02-metabase-probe.md` |
| B — File IDOR | Attachment presigned URLs | **Dead at the id-guessing layer.** Files addressed by unguessable `private_bucket_<uuid>-<uuid>` keys; presigned URLs are capability-bearing (SigV4, 1h TTL). No endpoint issues a URL by id alone. | `02-file-idor-probe.md` |
| C — AI endpoints | `/ai/analyse`, `/ai/review/latest` | **Gated.** 405 Method Not Allowed / 403 for our researcher role on FLAGPROJECT. AI is server-side-only, not researcher-invocable. | `02-ai-first-contact.md` |
| C+ — SignalR push | `wss://…/api/user/events` | **Not observable from CLI.** WebSocket transport: 401 (CloudFront strips cookies from WSS upgrade). SSE transport: connects but SignalR handshake canceled (needs browser two-phase protocol). | `03-signalr-observation.md` |
| D — Export/backup | `/submissions/{code}/export`, etc. | **No export endpoints found.** No researcher-facing bulk download, GDPR portability, or PDF export paths. Only per-attachment presigned URLs. | `02-export-flows.md` |
| E — Infra neighbors | Incidental intel from all probes | AWS ALB for Metabase (vs CloudFront for main app), PostHog, Intercom, AWS RUM — standard analytics stack, nothing exploitable. | `02-ai-neighbors.md` |
| F — AI render-back | AI analysis visible to researcher? | **No.** Main SPA has zero AI call sites. Researcher workspace has the endpoints but they're 405/403. AI output is triage-side only. | `02-ai-first-contact.md` |
| H — Mediation | `/submissions/{code}/mediation` | **Lazy-loaded.** Not in the main JS bundle; common-guess paths 404. Needs browser UI-click capture. | `02-mediation-probe.md` |

## What was NOT found

- No IDOR, no access-control bypass, no data leak from any probe.
- No pre-signed S3 URL for a non-owned attachment was ever issued.
- No other researcher's submission data was accessed or enumerated.
- No CVE tested (Metabase version unknown — WAF prevents fingerprinting from CLI).
- No AI prompt injection attempted (AI endpoints not reachable from researcher seat).

## Infrastructure gates discovered

1. **AWS WAF JS challenge** on Metabase — not just UA filtering.
2. **CloudFront cookie stripping** on WebSocket upgrades — prevents CLI SignalR observation.
3. **AI endpoint role gating** — researcher role gets 405/403, not 404.
4. **Submission slot limiting** — pending-submission-slots = 0 blocks draft creation when slots exhausted.

## What needs browser action to continue

1. **Metabase fingerprint** — open `/api/session/properties` in browser, report version + whether `setup-token` exists.
2. **Mediation endpoint** — click "Request mediation" in researcher workspace with DevTools open, capture POST URL + body shape.
3. **Foil account** — register `treyky+ctf-foil@intigriti.me` for cross-account file IDOR testing.
4. **SignalR observation** — open DevTools WS tab, submit a draft, watch for non-keepalive frames for 3-5 min.

Detailed instructions in `03-next-steps-browser.md`.

## Honest assessment

The researcher-seat attack surface on this CTF instance is narrow. The platform's security
controls are solid: capability-bearing URLs for files, role-gated AI endpoints, WAF-protected
Metabase, CSRF double-submit on all writes. The most promising angle remains **AI prompt
injection via submission content** (the program is tagged "AI/LLM" in-scope), but the AI
pipeline is triage-side only — we can't observe its output from the researcher seat without
the SignalR push events or a triage-side view. The Metabase browser fingerprint is the fastest
path to a concrete finding (if `setup-token` is present, that's CVE-2023-38646 on a BI tool
that likely fronts the submissions database).
