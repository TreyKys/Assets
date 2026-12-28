# Pass 38 — Extended Attack Surface Enumeration

## Session Summary
Continued from pass 37's auth server attacks. Executed all IdP grant types, SPA bundle deep analysis, AWS Cognito/S3 exploration, support auth flow, developer portal discovery, external API analysis, and user enumeration attempts.

## CLOSED VECTORS (this session)

### Auth Server (all tried, all failed)
- All IdP grant types (device_code, CIBA, token_exchange) → `invalid_client` (need client_secret for `bff-init`)
- JWT algorithm confusion (alg:none, HS256 with RSA key) → 401 (backend properly validates RS256)
- Single OIDC client `bff-init` confirmed (PAR-required, confidential)

### BFF Auth Flows — ALL fall back to Researcher
- `/auth/researcher` → Researcher cookie
- `/auth/company` → Researcher cookie (account lacks company role)
- `/auth/support` → Researcher cookie (account lacks support role)
- `/auth/dashboard` → Redirects to `/researcher/dashboard` (Researcher cookie)
- Conclusion: **impossible to get non-Researcher cookie with this account**

### AWS Path
- Cognito identity pool `eu-west-1:0128c2c5-732c-4eab-b475-52f916b9c49c` → unauthenticated RUM creds obtained
- S3 bucket `pwn-data` exists in `ap-southeast-1` (not eu-west-1)
- Cognito role has ZERO S3 permissions → all 403 on ListBucket, GetObject, etc.
- Other bucket names probed → all 404 or 403

### Headers & Tokens
- `X-Intigriti-LocalAccessToken` with PAT → 401 (`www-authenticate: Bearer`, needs JWT)
- `x-recaptcha-token` header → 401 (backend processes it)
- `__Host-Intigriti.Antiforgery` cookie from IdP on agents API → still "CSRF token validation failed"

### IdP Account Discovery
- Forgot password page → 404 (doesn't exist, can't enumerate emails)
- Registration for `support@intigriti.com` → succeeded (account didn't exist before)
- Registration is researcher-only, reCAPTCHA-gated
- Login error comparison → 400 for all attempts (reCAPTCHA server-side blocks)

### Other
- Embedded widget (`intigriti-embedded-submissions.js`) → just an iframe loader, no auth
- Developer portal at `/auth/developer` → Stencil.js app, 404 on routes, links to `/auth/dashboard`
- `/auth/bot` → SPA HTML (not a real auth flow)

## KEY DISCOVERIES

### 1. Agents API Architecture (from SPA SVG diagram)
- Uses "Signed tenant-scoped session token" for auth
- Gets "Decrypted submission data of a single submission" from Core API
- LLM stack: Anthropic Claude Sonnet/Haiku + Google Gemini on Bedrock/Vertex AI
- Bedrock Guardrails screens for prompt injection
- Sandbox with isolated micro VMs for running commands
- Triage agent username: `intigriti_triage_agent`

### 2. Role Enum (K4)
Seven roles: RESEARCHER, COMPANY, TRIAGE, SUPPORT, REWARD_SYSTEM, BOT, DEVELOPER

### 3. POST Attachments → 401 with `www-authenticate: Bearer`
- GET target attachments → 405 (Method Not Allowed)
- POST target attachments → 401 (`www-authenticate: Bearer`)
- POST own attachments → also 401
- The attachments POST endpoint requires Bearer token auth directly, not cookie

### 4. Company External API Has Submission Endpoints
- `/external/company/v1/submissions` → 401 UNAUTH001 (exists, not 404!)
- `/external/company/v1/submissions/FLAGPROJECT-MSH5B19R` → 401 UNAUTH001
- Researcher external API has NO submission endpoints (only programs/payouts/activities)

### 5. External API Swagger
- Researcher swagger: 6 GET-only endpoints (programs, payouts, activities)
- Company swagger at `/external/company/swagger` → 302 redirect (couldn't follow)
- No submission endpoints documented for researcher role

### 6. Activities Data
- Only program-level activities (domain version changes)
- No submission codes, no user references
- Keys: activity, createdAt, following, programId, type

## REMAINING VIABLE ATTACK VECTORS

### Priority 1: Re-fetch own submission with fresh cookies
- `mentionableUsers` field likely lists triage/bot users
- Could reveal real accounts with usernames, roles, user IDs
- Need fresh cookies (session expired)

### Priority 2: File API signature bypass
- Private files need `signature` param (pre-signed S3 URL params)
- Test if signature validation has flaws (empty sig, sig from different file)
- Need to know target's file IDs first

### Priority 3: HTTP request smuggling / parameter pollution
- BFF proxies to multiple backends
- Could potentially bypass auth through request smuggling
- CloudFront → BFF → backend chain may have CL/TE issues

### Priority 4: Company auth via unknown mechanism
- Company external API exists and has submission access
- Need company PAT or company auth somehow
- Registration only creates researcher accounts

## Scripts Created
- `scratchpad/probe_remaining.py` — multi-endpoint probe (auth paths, attachments, swagger, role prefixes)
- `scratchpad/probe2.py` — developer portal, company swagger, file API, attachments detail
- `scratchpad/probe3.py` — dashboard auth flow, Stencil app JS analysis
- `scratchpad/enumerate_users.py` — user enumeration via submission data, login errors, registration
- `scratchpad/api_deep_dive.py` — external API swagger, activities, undocumented endpoints
- `scratchpad/support_check.py` — support email verification, forgot password, login comparison
