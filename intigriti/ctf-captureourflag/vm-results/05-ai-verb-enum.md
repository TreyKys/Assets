# Pass 05 — B.10: AI endpoint verb enumeration (result: echo channel stays closed)

## One-line result

**No verb or path opens the AI channel.** On a throwaway draft, every AI endpoint is
gated: `ai/analyse` and `ai/review/latest` return **403 on GET** and **405 on
OPTIONS/PUT/PATCH/DELETE**; `ai/review/all`, `ai/suggestions`, `ai/summary` are
**404**. No 2xx anywhere. Confirms (pass 02/03) that AI runs server-side only and is
not researcher-reachable.

## Verb matrix (own throwaway draft, deleted after)

| Endpoint | OPTIONS | GET | PUT | PATCH | DELETE |
|---|---|---|---|---|---|
| `…/ai/analyse` | 405 | **403** | 405 | 405 | 405 |
| `…/ai/review/latest` | 405 | **403** | 405 | 405 | 405 |
| `…/ai/review/all` | — | **404** | — | — | — |
| `…/ai/suggestions` | — | **404** | — | — | — |
| `…/ai/summary` | — | **404** | — | — | — |

All bodies were the branded HTML status pages (no JSON, no `Allow` header exposed).

## Interpretation

- `ai/analyse` / `ai/review/latest` **exist** (403/405, not 404) but are **not
  invokable by a researcher**: GET is forbidden (403), and the mutating verbs are
  method-rejected (405). The only verb these take is the server/triage-side POST, which
  pass-02 already found returns 403/405 for our role. So there is **no researcher-facing
  read of AI output** — the "AI echo-back channel" stays closed.
- `ai/review/all` / `ai/suggestions` / `ai/summary` **do not exist** (404) — no
  alternate AI read surface.
- Net: the AI pipeline (Bedrock summary / triage agent, per the model card) produces
  output that is **never surfaced to the researcher seat** through any verb on any of
  these paths.

## Note on a transient 401

An initial run (via the journaling harness) hit a one-off **401 on `PATCH
ai/analyse`**, but the `DELETE` immediately after succeeded (204) and a profile check
was 200 — so the session was never dead; it was a transient edge blip. The clean
re-run (direct client) shows the consistent **405** for that call. No session
expiry occurred.

## Hard-stop status

Not triggered. Own throwaway draft, deleted after. No AI response citing any
submission ID was returned (all 403/404/405). No MSH5B19R reference.
