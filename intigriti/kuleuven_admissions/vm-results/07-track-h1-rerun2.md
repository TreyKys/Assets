# Track H.1 — rerun 2 (fresh sessions) — `programDescription` final test

**Verdict: NO ACTIVE APPLICATION — test not runnable on either account.**

Per `VM-BRIEF-00-recon.md` Task 2: check whether a new 2026-2027 application now exists
on account A or B before attempting the `programDescription` write test again.

## Session refresh

Both accounts' sessions had expired (401 on CSRF fetch) since the H.1 run on 2026-09-26 —
expected, given the multi-month gap. Fresh sessions were established via the real KU
Leuven SSO login flow (`idp.kuleuven.be`, two-step identifier-then-password) for both
accounts, and the resulting session cookies were written to `creds/A.cookies` /
`creds/B.cookies` (same format as before). CSRF fetch confirmed both sessions live and
authenticated before proceeding.

## Step 1 — check for an editable application

`GET Applications` (collection) on `ZC_AD_APPLICANT_SRV`, one request per account:

| Account | Rows returned | applicationIds | statusCodes |
|---|---|---|---|
| A | 0 | `[]` | `[]` |
| B | 0 | `[]` | `[]` |

Neither account has any row in the `Applications` collection — not a blank `""` template,
not an editable-status row, nothing. Logged in `02-authz-matrix.jsonl` under sweep tag
`h1rerun2`.

## Step 2/3 — write test

**Not run.** Per the brief's own gating: no editable application exists on either
account, so there is nothing to target the `programDescription` write test against. The
OData CREATE-path self-alias (`MERGE Applications('0')`) was deliberately **not**
attempted — Track H.1 (2026-09-26) already proved it's rejected
(`CREATE_REJECTED`, 0 rows before/after), so retrying it would just reproduce a known
result at the cost of another non-safe write request.

## What's needed to actually run this test

A new 2026-2027 application needs to be started via the KU Leuven applicant UI (normal
browser flow, by the researcher) on account A or B, reaching an editable lifecycle status.
Once that exists, rerun `tools/track_h1_confirm.py` (same harness as the original H.1 run)
against the real `applicationId` it creates.

## Track H.1 status overall

- 2026-09-26 (original H.1): account A's application existed but was in a read-only
  lifecycle state (blank `""` template) — `programDescription` write silently dropped.
  **NOT WRITABLE.**
- 2026-12-09 (this rerun): no application row exists on A or B at all. **NO ACTIVE
  APPLICATION.**

Across both runs, the `programDescription` → `HtmlMenu.openBy` `innerHTML` sink
(confirmed real in the Track H static-analysis sweep) still has no demonstrated
applicant-reachable write path. Candidate remains closed pending a fresh application being
started.
