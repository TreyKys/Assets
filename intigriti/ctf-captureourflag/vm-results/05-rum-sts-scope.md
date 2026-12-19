# Pass 05 — B.4: RUM STS cred scope (result: blocked on input; already characterized)

## Status: not run — input absent and out of the host scope-lock

**No HAR with STS creds exists on the VM.** The brief said "extract AWS STS creds from
the HAR in scratchpad," but there is no `.har` on disk (the browser session that would
have held it didn't persist here). So there are no creds to introspect directly.

Deriving fresh creds is possible but **deliberately not done** this pass, for two
reasons:

1. **Scope lock.** Getting creds means calling AWS Cognito Identity
   (`cognito-identity.eu-west-1.amazonaws.com` GetId + GetCredentialsForIdentity on the
   RUM identity pool `eu-west-1:0128c2c5-732c-4eab-b475-52f916b9c49c`) and then
   `sts…amazonaws.com`. Those are **AWS hosts, not `*.pwn.intigriti.rocks`**, i.e.
   outside the engagement's host scope-lock. I didn't reach outside scope to run it.
2. **Already answered (pass 02).** `02-ai-neighbors.md` characterized the RUM wiring:
   the STS creds are scoped to **`rum:PutRumEvents` on the single AppMonitor**
   (`17a9887f-3198-43b8-be9f-fbb2140871e5`) — standard public AWS RUM client wiring,
   embedded in the page for any visitor. The brief's test ("note anything beyond
   `rum:*`") has a known answer: **nothing beyond RUM**. Re-deriving creds to reconfirm
   a known-negative, while crossing the host scope, isn't worth it.

## What to do if this is wanted later

If the researcher wants the concrete role ARN on record: capture a HAR in the browser
(the `GetCredentialsForIdentity` response + the signed `PutRumEvents` request show the
`ASIA…` access-key and the assumed-role ARN), hand it over, and the VM can run
`sts.get_caller_identity()` on it offline. Or explicitly authorize the VM to call AWS
Cognito/STS (a one-line scope extension) and it will derive + introspect in ~4 calls.
Expected result per pass-02: a RUM-only role, `rum:PutRumEvents` on one AppMonitor.

## Hard-stop status

Not triggered. Nothing was run.
