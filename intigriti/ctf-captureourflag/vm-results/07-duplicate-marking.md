# Pass 07 — Track D: duplicate-marking flow (result: not researcher-facing)

## One-line result

**No researcher-facing duplicate-marking flow.** All 4 candidate paths are
dead — 3 return 404 (no route), 1 returns 405 (base path, method rejected).
No endpoint accepts a researcher-authored "this is a duplicate of X" write. If
the flow exists, it's a staff/triager operation outside the researcher
namespace.

## Probes (all on own submission `LCFAL1ZA`; body references MSH5B19R)

| Method | Path | Body | Status | Len |
|---|---|---|---|---|
| POST | `/submissions/LCFAL1ZA/duplicate-of` | `{"code":"FLAGPROJECT-MSH5B19R"}` | 404 | 13,723 |
| POST | `/submissions/LCFAL1ZA/duplicate` | `{"submissionCode":"FLAGPROJECT-MSH5B19R"}` | 404 | 13,723 |
| PATCH | `/submissions/LCFAL1ZA` | `{"duplicateOf":"FLAGPROJECT-MSH5B19R"}` | 405 | 13,758 |
| POST | `/submissions/LCFAL1ZA/state` | `{"closeReason":"duplicate","duplicateSubmission":"FLAGPROJECT-MSH5B19R"}` | 404 | 13,723 |

## Interpretation

- 3 × 404 (`/duplicate-of`, `/duplicate`, `/state`) — those are not routes on the
  researcher API. Consistent with pass-04 UI inventory: no "mark duplicate" button
  renders on the researcher view.
- 1 × 405 on `PATCH /submissions/LCFAL1ZA` — the base submission path exists
  (GET works) but doesn't accept PATCH. Same shape as pass-05 B.11 / pass-04
  mediation probe. No field-level mutation surface.

**No path exists through which a researcher could flag another submission as the
duplicate target** — which also means the "staff rendering the duplicate-of
pointer leaks the target's title/metadata" angle has no researcher trigger.
Duplicate-marking is a staff/triage action.

## Hard-stop status

Not triggered. No response contained anything about MSH5B19R (bodies were all
branded HTML error pages: "not found" or "method not allowed").
