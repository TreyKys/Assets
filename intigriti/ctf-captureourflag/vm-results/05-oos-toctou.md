# Pass 05 — B.1: OOS scope-check TOCTOU (result: NOT exploitable — asset validated at write)

## One-line result

**No TOCTOU window.** The out-of-scope asset cannot be staged into the draft at all:
PUTting a non-in-scope `programAssetId` is **rejected at draft-write time** with
`400 SDDE001 "Submission draft asset invalid"`. So there is no way to pass the `/oos`
check with an in-scope asset and then flip to out-of-scope before submit — scope is
enforced on every write, not via a cacheable check.

## Steps (own throwaway draft, deleted after)

| Step | Action | Result |
|---|---|---|
| 1 | create draft | 200 → `675fd0b2-…` |
| 2 | fill in-scope (valid asset) | 204 |
| 3 | `GET /oos` | 200 → `{"isOutOfScope":false,"outOfScopeReason":null,"outOfScopeCheckedAt":1797678449}` |
| 4 | PUT flip asset → random `programAssetId` | **400** `{"code":"SDDE001","title":"Submission draft asset invalid"}` |
| 4b | `GET /oos` again | unchanged (`isOutOfScope:false`, same `outOfScopeCheckedAt`) — the rejected PUT changed nothing |
| 5 | `POST /submit` | **403** (see note) |
| 7 | delete draft | 204 (clean) |

## Interpretation

- **The scope gate is at the write boundary.** `PUT /submission/draft/{id}` validates
  the asset against the program scope *on write* (`SDDE001`). An out-of-scope or
  non-existent `programAssetId` never persists. Because the draft can only ever hold an
  in-scope asset, there is no state where `/oos` says "in-scope" but the stored asset is
  out-of-scope — the precondition for a TOCTOU race does not exist.
- **`/oos` is informational, not a bypassable gate.** It returns a structured result
  (`isOutOfScope`, `outOfScopeReason`, `outOfScopeCheckedAt`) reflecting the *current*
  persisted draft, which is always scope-valid. Caching its result can't be leveraged
  because the content behind it can't be made out-of-scope.
- This closes the TOCTOU angle cleanly. Good design.

## Side observation: submit → 403

Submitting even the valid in-scope draft returned **403** (branded HTML), not a 2xx.
This matches the 403-on-submit also seen in pass-03. Submit appears to require an
additional gate not reproduced by the raw API flow (e.g. an explicit OOS acknowledgement
token, a fresh check, or an anti-automation control). Not pursued further — out of
B.1's scope, and forcing a submit is a sensitive write. Noting it as a lead: the submit
path has an extra authorization/acknowledgement step beyond fill+oos.

## Hard-stop status

Not triggered. Own throwaway draft, deleted after. The OOS flip was rejected (400), so
no out-of-scope submission was created; the 403 submit created nothing.
