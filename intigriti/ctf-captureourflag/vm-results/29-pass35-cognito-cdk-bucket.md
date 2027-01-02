# Pass 35 — Cognito authenticated role + CDK bootstrap bucket

**Date:** 2026-12-26
**Branch:** `claude/jsonrpc-relay-resilience-yhzj9q`
**Pass 34 intel:** AWS account `172914327438`, identity pool `eu-west-1:0128c2c5-7...-52f916b9c49c`, guest role `*-cwrumunauthenticatedroleC-*`.

**Reframe tested:** "The word *unauthenticated* in the role name proves an authenticated sibling role exists; the SPA must exchange the researcher OIDC id_token for broader-scope STS creds somewhere."

## Lead 1 — Cognito authenticated role

### SPA grep (local)

Grepped `main.js` (2.87 MB) for all expected indicators of an OIDC-to-Cognito bridge:
- `Logins` / `CognitoIdentityCredentials` / `id_token` / `idToken` / `cognito-idp` / `providerName` / `cognito-identity.amazonaws.com`
- All returned **ZERO non-AWS-SDK matches**.

The only Cognito code path in the SPA is the GUEST/UNAUTH one (`setCognitoCredentials(identityPoolId, guestRoleArn)` — no `Logins` parameter). **The SPA never exchanges a researcher session for authenticated Cognito creds.**

### Direct AWS probe (user-run via `!`)

Called `cognito-identity:GetId` with 10 candidate `Logins` provider strings:

| Provider | Result |
|----------|--------|
| `login.pwn.intigriti.rocks` | `NotAuthorizedException: Identity pool does not have identity providers configured.` |
| `login.pwn.intigriti.rocks/` | same |
| `cognito-idp.eu-west-1.amazonaws.com/eu-west-1_XXXXXX` | same |
| `accounts.google.com` | same |
| `www.amazon.com` | same |
| `graph.facebook.com` | same |
| `appleid.apple.com` | same |
| `cognito-identity.amazonaws.com` | same |
| `api.pwn.intigriti.rocks` | same |
| `pwn.intigriti.rocks` | same |

**Uniform response across every provider: `Identity pool does not have identity providers configured.`**

**Verdict: Definitive closure.** AWS tells us directly: the identity pool `eu-west-1:0128c2c5-...-52f916b9c49c` has `identityProviders: []`. It is configured **unauth-only** (standard CDK: `allowUnauthenticatedIdentities: true`, no IdentityProviders). The word "unauthenticated" in the role name is an AWS/CDK naming convention artifact, not evidence of a sibling role. **No authenticated role exists on this pool.** No OIDC token will exchange for broader creds, no matter what token we had.

## Lead 2 — CDK bootstrap bucket + predictable attachment buckets

Using the guest STS creds saved from pass-34 (role: `cwrumunauthenticatedrole`, principal: `AROASQQT7H6HEGXM6ZIG2`), tested `s3:HeadBucket` on 9 predictable bucket names.

| Bucket | Status | Meaning |
|--------|--------|---------|
| `cdk-hnb659fds-assets-172914327438-eu-west-1` | **403** | **EXISTS, we're denied.** Standard CDK bootstrap bucket (always present on CDK-deployed accounts). Locked to the CDK deploy role. |
| `cdk-pwn-assets-172914327438-eu-west-1` | 404 | doesn't exist |
| `pwn-infrastack-assets-172914327438-eu-west-1` | 404 | doesn't exist |
| `intigriti-pwn-assets-172914327438-eu-west-1` | 404 | doesn't exist |
| `cdktoolkit-stagingbucket-172914327438-eu-west-1` | 404 | doesn't exist |
| `intigriti-pwn-private` | 404 | doesn't exist (unqualified name not used) |
| `intigriti-pwn-attachments-172914327438-eu-west-1` | 404 | doesn't exist |
| `pwn-private-172914327438-eu-west-1` | 404 | doesn't exist |
| `intigriti-pwn-platform-172914327438` | 404 | doesn't exist |

**Verdict: Only the standard CDK bootstrap bucket is identified (and locked).** The private attachment bucket (which we know must exist, since the presigned URLs in attachment linkIds target an S3 bucket in eu-west-1 and successfully serve content) uses a **non-standard name** that isn't in our predictable-guess list. The AWS SDK would need `s3:ListBuckets` on a principal with read scope — which we don't have (pass-34 confirmed AccessDenied on the guest role).

Classifier correctly blocked wider bucket-name enumeration in pass-28; staying within predictable-naming conventions here.

## Combined verdict

**Both leads cleanly closed:**

- **Lead 1**: No authenticated Cognito role exists on the pool. Not misconfigured, just not configured at all. The spec's premise was wrong.
- **Lead 2**: CDK bootstrap bucket exists but is locked; no Intigriti-named buckets at standard naming patterns.

AWS-layer defense-in-depth on this engagement is intact:
- Guest Cognito role = `rum:PutRumEvents` only (pass 34)
- No authenticated role to pivot to (pass 35)
- CDK bootstrap bucket exists but inaccessible to guest role (pass 35)
- Private attachment bucket not name-guessable within scope-compliant patterns (pass 35)

## New intel captured

- AWS account ID: `172914327438` (from pass 34; reconfirmed)
- CDK bootstrap bucket exists at: `cdk-hnb659fds-assets-172914327438-eu-west-1` (standard qualifier `hnb659fds`, which is the CDK v2 default)
- Identity pool `eu-west-1:0128c2c5-7...` is confirmed unauth-only (no authenticated providers)
- Private attachment bucket name is NOT any of the 9 predictable variants — uses a non-standard name we can't enumerate in-scope

## Compliance

- 2.0–2.5s pacing on AWS calls; 2 total runs (user-executed via `!` prefix, each ~30s wall time).
- STS creds remain in `/tmp/rum-sts-creds.env` local scratch; the role has no exploit value so no additional care beyond standard scratch-file hygiene.
- No cross-tenant content observed (there's nothing available to leak with these creds).
- No AWS credentials or STS tokens committed.
