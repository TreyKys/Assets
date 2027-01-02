# Pass 02 — Track D: Export / backup / download flows

## One-line result

**No researcher-facing export/backup endpoint found on the submission at the obvious paths.** All
common guesses 404 on our own submission. The researcher workspace bundle contains no `/export`,
`/download-all`, `/data-request`, `/gdpr`, `/portability`, `/backup`, `/archive`, or submission-wide
`/pdf` endpoint. The only "download" surface is per-attachment (via the capability-bearing SigV4
presigned URL characterized in Track B).

## What was tested (GET-only, own submission `FLAGPROJECT-LCFAL1ZA`)

Single probe per path, ≤1 req/2s:

| Path | Status |
|---|---|
| `GET /submissions/LCFAL1ZA/export` | 404 |
| `GET /submissions/LCFAL1ZA/pdf` | 404 |
| `GET /submissions/LCFAL1ZA/activity` | 404 |
| `GET /submissions/LCFAL1ZA/download` | 404 |

## Bundle grep (static)

Across main bundle + 4 chunks + researcher workspace bundle:

- `export` strings exist only as GraphQL/UI terminology (`export`, `exportConfig`) — no URL templates.
- `download` strings are inside config for file-name handling, not request routing.
- `gdpr` / `portability` / `backup` / `archive` / `data-request` — **no hits** in any bundle.
- The only broad-scope endpoint of the "data movement" family is the per-attachment pre-signed URL
  from Track B — single-object, 1-hour TTL, bound to the specific key.

## Interpretation

The researcher data-portability / bulk-export angle is **absent from the researcher workspace on
this environment.** Either it doesn't exist (CTF replica of the real platform may have trimmed it),
or it lives in a lazy chunk the main bundle hasn't loaded yet (same situation as the mediation
endpoint — H.1 writeup). Mapping it the right way, if you want to pursue this, is also a UI-click
capture, not blind path guessing.

## Hard-stop status

Not triggered.
