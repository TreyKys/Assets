# Pass 07 — Track G: pass-05 B.1 submit-403 diagnosis (result: slot exhaustion)

## One-line result

**The submit-403 is quota, not security.** `pending-submission-slots = 0` both
before and after three submit attempts. Our one slot on FLAGPROJECT is permanently
occupied by the existing LCFAL1ZA submission (status=1), so every new submit
returns 403 with the shared "operation not permitted" error page (the same
13,618-byte branded HTML the ownership-gate uses). No ack token, no role issue, no
program-state issue — just a per-researcher pending-submission cap.

## Evidence

| Step | Call | Result |
|---|---|---|
| pre | `GET /submission/draft/pending-submission-slots` | **`0`** |
| 1 | `POST /programs/{pid}/submission-drafts {}` | 200 — draft `3683b9b2…` created |
| 2 | `PUT …/draft/{did}` (valid in-scope payload) | 204 |
| 3 | `GET …/draft/{did}/oos` | 200 — `{isOutOfScope:false, outOfScopeReason:null, outOfScopeCheckedAt:…}` |
| 4a | `POST …/draft/{did}/submit {"hasAcknowledged":false}` | **403** / 13,618 B HTML |
| 4b | `POST …/draft/{did}/submit {"hasAcknowledged":true}` | **403** / 13,618 B HTML |
| 4c | `POST …/draft/{did}/submit {}` | **403** / 13,618 B HTML |
| post | `GET /pending-submission-slots` | **`0`** (unchanged) |
| cleanup | `DELETE …/draft/{did}` | 204 |

## Interpretation

- The **slots counter is 0 before and after** every submit attempt — i.e., no
  attempt landed (if even one had, the counter would have gone negative or stayed
  there if slot-decrement is on submission-accepted; either way the draft would
  have transitioned, which it didn't). Consistent with "every submit refused."
- **Body shape doesn't matter.** `{hasAcknowledged:false}`, `{hasAcknowledged:true}`,
  bare `{}` — all return the same 403. So there is **no acknowledgment field** the
  submit is waiting for. The pass-05 B.1 "extra gate beyond fill+oos" is **not an
  ack token** — it's a *quota gate* checked before body validation runs.
- The 403 body is **13,618 B** — the exact same length as:
  - MSH5B19R ownership-gate 403 (pass-05 Track A, pass-06 Q3)
  - `/submissions/inbox` role-denied 403 (pass-07 Track B)
  - `/programs/{pid}/leaderboard` role-denied 403 (pass-07 Track B)

  So the backend reuses **one unified 403 error page for "operation not permitted"
  across** ownership, role, and quota gates. From the outside they're
  indistinguishable — the server doesn't leak *why* a 403 fired. That's the
  unified-error pattern we also saw in Track C.2 (random-code probes all 403).

## Why slot is at 0

The LCFAL1ZA submission — our submitted-and-pending-triage test from earlier — is
`state.status = 1` (Triage) per the pass-06 own-sub read. That occupies the one
pending-submission slot the program allocates per researcher. Until staff resolves
or closes it, every new submit on FLAGPROJECT is 403.

**Can we clear the slot?** Not researcher-side:

- No `/withdraw` endpoint (pass-05 Track B: 404).
- No "mark duplicate / close self" endpoint (pass-07 Track D: all 404/405).
- No PATCH on the base path (pass-05 B.11 / pass-07 Track J: 405).

So the slot stays occupied by LCFAL1ZA indefinitely. The only path to submitting
another is staff-side resolution.

## What this closes / opens

- **Closes pass-05 B.1 open lead** ("submit returned 403 — unknown gate"). It's
  quota/slot-limit, uniformly returning 403 with the shared error page.
- **Consistent with pass-05 B.1 observation** (same 403 on submit of a valid
  in-scope draft — same mechanism).
- **Opens no new angle.** Slot-limit is standard rate-limiting, not an IDOR or
  authz bypass.

## Hard-stop status

Not triggered. Own throwaway draft, deleted after. No MSH5B19R reference in any
request/response.
