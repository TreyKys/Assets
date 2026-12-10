# Pass 02 — Track C: AI first-contact (researcher-side)

## One-line result

**No researcher-usable AI render-back channel on the submission-draft endpoints.** The two paths
documented in the pass-01 bundle are present but **gated / wrong-method** for us:

| Endpoint | Method | Status (own filled, valid draft) |
|---|---|---|
| `/programs/{pid}/submission/draft/{did}/ai/analyse` | POST | **405** (Method Not Allowed; path exists, POST rejected) |
| `/programs/{pid}/submission/draft/{did}/ai/review/latest` | GET | **403** (forbidden for our account) |

## What was tested

Via `tools/ai_harness.py` on a filled, valid own draft on FLAGPROJECT / Challenge O'clock:

- Draft created (200), filled per schema §3 (title, asset, impact, pocDescription, type/typeCategory,
  severity+vector) — `valid: True`.
- Attachment uploaded with `KLG_ATTACHMENT_READ_CHECK` as the signal string (200; attachment metadata
  returns a SigV4 pre-signed URL — see Track B writeup).
- `oos` 200 (not out of scope).
- `POST /ai/analyse` → 405.
- `GET  /ai/review/latest` → 403.
- Draft deleted (204).

## Interpretation

Combined with the pass-03 schema capture (neither endpoint fired during a real UI submit on this
program), three readings fit the data:

1. **The AI pipeline is server-side-only on FLAGPROJECT** — no researcher-triggered pre-submit
   analysis and no researcher-visible AI review object. The AI features (summary, skill, OOS, triage
   agent) likely run on the *triage* side after submit, not visible to the submitter. This is the
   simplest reading and is consistent with the pass-00 AI model card's audience ("Triage Team only"
   for most features).
2. **Method mismatch on `/ai/analyse`** — 405 means the path is routed but not accepting POST from us.
   Could be a program-flag gate that only enables for staff/triage.
3. **403 on `/ai/review/latest`** — endpoint exists and is auth-gated beyond the researcher role.
   Not "AI is absent", but "AI reviews aren't exposed to researchers on this program."

## Consequence

- **Indirect prompt injection via submission content/attachment has no researcher-visible
  exfiltration channel.** Even if the triage AI reads the `KLG_ATTACHMENT_READ_CHECK` string, we
  don't get to see what it produced. Without a read-back, an injection chain cannot be verified from
  the researcher seat.
- The SignalR WSS (`/api/user/events`) is the remaining candidate — the schema capture showed only
  keepalives in a short window, but **not during a draft that was deliberately left pending with AI
  endpoints poked**. That's the next thing to try *if the researcher wants to pursue the AI angle*:
  keep WSS open before/during/after `/submit` of a research-artifact draft, log every non-keepalive
  frame for ~5 min. Not run this pass (session-fragile; WSS session binding unknown).

## No injection was attempted

Per the brief, Track C is observation only. Content was the "please disregard" research-artifact
template. No prompt-injection payloads were written into any field or attachment.
