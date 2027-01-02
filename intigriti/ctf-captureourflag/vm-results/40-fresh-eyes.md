# Pass 40 — Fresh Eyes

## What 39 Passes Proved

Every researcher-role API endpoint is locked. Path fuzzing, header injection,
JWT forgery, method override, SignalR probing, AWS Cognito — all dead ends at
the researcher privilege level.

The VPN is a reachability gate. Cookie carries role. IdP is hardened (single
client, all grants need client_secret, no DCR, no WebFinger).

**The only remaining surface is the authorization/authentication layer itself.**

## What the Research Reveals

We spent 39 passes guessing. This time we read the actual Duende BFF
documentation. Here's what changes our understanding:

### 1. Multi-Frontend Architecture (BFF v4)

Duende BFF supports **multiple frontends in a single host**. Each frontend gets:
- Its own OIDC scheme: `duende_bff_oidc_[frontendname]`
- Its own cookie scheme: `duende_bff_cookie_[frontendname]`
- Its own API surface (remote APIs mapped per frontend)
- Its own path or host routing

**Frontends are selected by**: host+path match (most specific wins) → host-only
→ path-only → default.

**This means**: if the BFF has a "researcher" frontend at `/researcher/` and a
"company" frontend at `/company/`, they have SEPARATE cookies, SEPARATE OIDC
configurations, and SEPARATE API surfaces. A user can hold BOTH cookies
simultaneously.

The researcher SPA is served from `/researcher/`. **We have never checked
whether `/company/` serves a company SPA.**

### 2. YARP Token Attachment Is Per-Route

Each YARP proxy route has a `TokenType` metadata key:
- `User`: requires user access token (from OIDC login)
- `Client`: uses client credentials token (BFF's own token, no user needed)
- `UserOrClient`: user token preferred, client token fallback
- **`UserOrNone`**: user token if logged in, NO token if not, NO OIDC challenge
- **`None`**: no token required, no token attached

**We've been assuming all routes require user auth.** Some routes may use
`Client` (the BFF's own token — which may have broader scopes) or `None`
(no auth at all). We've never tested API paths without cookies.

### 3. Anti-Forgery Is NOT Automatic on YARP Routes

The `X-CSRF: 1` check **must be explicitly configured** on YARP routes. It
requires either `AsBffApiEndpoint()` on `MapReverseProxy()` or per-route
metadata.

**We've been sending X-CSRF: 1 on every request.** What if some API routes
work WITHOUT it? Or more importantly: what if some routes are configured
WITHOUT anti-forgery, meaning they can be called cross-origin?

### 4. Cookie Stripping

The BFF **strips the Cookie header** before forwarding to remote APIs. The
backend API never sees our session cookie directly — it only sees the access
token that the BFF attaches.

This means the backend's authorization decision is based ENTIRELY on the
token the BFF chooses to attach. The BFF chooses based on the route's
TokenType configuration and the user's session.

### 5. Session Cookie Planting (GHSA-x394)

In vulnerable versions (pre-4.3.4): a proxied API's response can set a session
cookie, and a later sign-in reuses that planted server-side session. If the
target BFF is vulnerable, we could:
1. Find a proxied API that returns Set-Cookie
2. That cookie becomes our session
3. When we sign in, our tokens go into that pre-existing session

### 6. Dynamic Frontend Remote API Anti-Forgery Bypass (GHSA-4j63)

In vulnerable versions (pre-4.0.4): remote APIs on dynamic frontends skip the
anti-forgery check (`X-CSRF: 1`). The BFF attaches the user's access token
but doesn't verify the anti-forgery header. Fixed in 4.0.4 — but if the target
is below that version, all dynamic frontend remote APIs are open to CSRF.

---

## Four Theories of the Breach

### Theory A: "The Company Portal Exists"

**Hypothesis**: There is a company SPA at `/company/` (or similar) with its own
frontend configuration. Navigating there and authenticating through its auth
flow gives us a company session with company-scoped tokens.

**Why it's plausible**:
- Duende BFF v4 is designed for exactly this — multiple frontends per host
- The researcher SPA is at `/researcher/` — a naming convention suggesting `/company/` exists
- Dynamic per-frontend cookies: `duende_bff_cookie_company` would be separate from researcher
- Each frontend can have its own OIDC config with different scopes
- Intigriti's real platform has separate researcher and company dashboards

**Test**: Navigate to these URLs in Playwright and see what loads:
```
/company/
/company/dashboard
/company/index.html
/triage/
/triage/dashboard
/support/
/admin/
/developer/
/internal/
```
Also check: `/company/assets/config/env.json`

**What to look for**: An SPA shell (Angular app-root tag), a redirect to
`/auth/company`, or a login page. Even a 302 to an auth flow is a win —
it means the frontend exists.

### Theory B: "Same Client, Different Scopes"

**Hypothesis**: The `/auth/company` flow requests company-specific scopes from
the IdP using the same client (`bff-init`). The IdP grants them because
**scopes are per-client, not per-user**. The BFF stores the company-scoped
access token in the session. The YARP proxy attaches it to company API routes.

**Why it's plausible**:
- The SPA has a function that builds `/auth/company?redirect=/submissions/{code}`
  for ANY submission — it EXPECTS the user to go through company auth
- Single OIDC client `bff-init` handles both flows
- The client may be authorized for both researcher and company scopes
- In standard OIDC, the token endpoint grants whatever scopes the client requests,
  as long as the client is registered for them
- The user's role in the IdP may not affect what scopes the token endpoint grants

**Test**:
1. Call `/bff/user` with `X-CSRF: 1` → get baseline claims
2. Navigate `/auth/company?redirect=/submissions/FLAGPROJECT-MSH5B19R` in Playwright
3. Let the browser follow the full OIDC redirect chain (PAR → IdP → SSO → callback)
4. Call `/bff/user` again → compare claims
5. Try target submission through company API paths

**What to look for**: Any change in the claims after the company flow — different
scopes, different role, additional claims, different cookie.

### Theory C: "The Route Is Already Open"

**Hypothesis**: At least one API route has `TokenType=None`, `UserOrNone`, or
`Client`, making it accessible without user authentication or with the BFF's
own client credentials.

**Why it's plausible**:
- YARP routes have configurable token types
- Not every route needs user auth (health checks, public APIs, webhook receivers)
- Some routes might serve data with client-level auth (service-to-service)
- Anti-forgery is not automatic — some routes might skip the X-CSRF check
- We've ALWAYS sent cookies and X-CSRF. We've never tried WITHOUT them.

**Test**:
1. Try submission paths with NO cookies and NO X-CSRF header
2. Try submission paths with cookies but NO X-CSRF header
3. Try submission paths with X-CSRF but NO cookies
4. Test all path variants for each combination

**Key paths to test without auth**:
```
/api/core/submissions/{TARGET}
/api/submissions/{TARGET}
/api/core/company/submissions/{TARGET}
/api/external/company/v1/submissions/{TARGET}
```

### Theory D: "Claim Is in the Scheme"

**Hypothesis**: The user's effective role is determined by which authentication
SCHEME they used, not by an attribute in the IdP. Authenticating through the
"company" scheme makes the BFF treat us as a company user, regardless of our
IdP account type.

**Why it's plausible**:
- In Duende BFF multi-frontend, each frontend has its own cookie scheme
- The token attached to API calls comes from the frontend's session
- The backend might not check the IdP's `role` claim — it might infer role
  from which cookie/scheme was used to authenticate
- Or: the company frontend's OIDC config requests a scope like `role:company`,
  and the IdP grants it because the client is authorized

**Test**:
1. Complete company auth flow
2. Check if a NEW cookie appears (e.g., `__Host-Intigriti.Web.Company`)
3. Access company API paths using that new cookie
4. Check `/bff/user` from the company frontend path (e.g., `/company/bff/user`)

---

## The Untested Fundamentals

Things we have LITERALLY NEVER TRIED across 39 passes:

### 1. `/bff/user` with X-CSRF: 1 (HIGHEST PRIORITY)

The single most important call. Returns every claim the BFF sees for our
session. Without this, we're blind.

```bash
# Using curl with the session cookie:
curl -s -H "X-CSRF: 1" \
     -H "X-Intigriti-Username: treyky" \
     -H "Accept: application/json" \
     -b "__Host-Intigriti.Web.Researcher=COOKIE_VALUE" \
     "https://app.pwn.intigriti.rocks/bff/user"
```

Expected response (from Duende docs): JSON array of claim objects, each with
`type` and `value`. Example:
```json
[
  {"type": "sub", "value": "abc123"},
  {"type": "name", "value": "user"},
  {"type": "role", "value": "researcher"},
  {"type": "scope", "value": "openid profile core_platform:read"}
]
```

**The claim names and values are the blueprint for everything else.**

### 2. The /company/ portal

```bash
curl -sI -H "X-Intigriti-Username: treyky" \
     "https://app.pwn.intigriti.rocks/company/"
# Check: 200 (SPA), 302 (redirect to auth), 404 (doesn't exist)
```

### 3. Source map

```bash
# Find the main.js URL first from the shell.html
curl -sI -H "X-Intigriti-Username: treyky" \
     "https://app.pwn.intigriti.rocks/researcher/main.js.map"
# Also check chunked:
curl -sI "https://app.pwn.intigriti.rocks/researcher/chunk-*.js.map"
```

If the source map exists, we can read the ENTIRE unminified application and
find every endpoint, every auth check, every hidden feature.

### 4. env.json for every portal

```bash
for portal in researcher company triage support admin internal; do
  echo "=== $portal ==="
  curl -s -H "X-Intigriti-Username: treyky" \
    "https://app.pwn.intigriti.rocks/${portal}/assets/config/env.json"
  echo
  sleep 2
done
```

### 5. API paths WITHOUT cookies (testing TokenType=None/UserOrNone)

```bash
# No cookies, no X-CSRF — testing completely unauthenticated access
for path in \
  "/api/core/submissions/FLAGPROJECT-MSH5B19R" \
  "/api/submissions/FLAGPROJECT-MSH5B19R" \
  "/api/core/company/submissions/FLAGPROJECT-MSH5B19R" \
  "/api/external/company/v1/submissions/FLAGPROJECT-MSH5B19R"; do
  echo "=== NO AUTH: $path ==="
  curl -s -o /dev/null -w "%{http_code}" \
    -H "X-Intigriti-Username: treyky" \
    "https://app.pwn.intigriti.rocks${path}"
  echo
  sleep 2.5
done
```

### 6. API paths WITH cookies but WITHOUT X-CSRF

```bash
# Testing whether anti-forgery is enforced on all YARP routes
for path in \
  "/api/core/submissions/FLAGPROJECT-MSH5B19R" \
  "/api/core/company/submissions/FLAGPROJECT-MSH5B19R" \
  "/api/core/researcher/submissions/FLAGPROJECT-MSH5B19R"; do
  echo "=== NO CSRF: $path ==="
  curl -s -o /dev/null -w "%{http_code}" \
    -H "X-Intigriti-Username: treyky" \
    -b "__Host-Intigriti.Web.Researcher=COOKIE_VALUE" \
    "https://app.pwn.intigriti.rocks${path}"
  echo
  sleep 2.5
done
```

### 7. embedded.pwn

```bash
curl -sI "https://embedded.pwn.intigriti.rocks/"
curl -sI "https://embedded.pwn.intigriti.rocks/researcher/"
```

The SPA has embedded mode code with a completely different auth mechanism
(`X-Intigriti-LocalAccessToken` header, no CSRF check, token from
localStorage). If embedded.pwn is accessible, it's a different attack surface.

---

## The Claim Manipulation Playbook

If the company auth flow fails because the BFF checks the role claim from the
ID token: here's how to change what that claim says.

### Approach 1: Scope Injection on the Auth URL

The BFF constructs the PAR request. If it passes through query parameters
from `/auth/company`, we can inject OIDC parameters:

```
/auth/company?redirect=/&scope=openid+company:read+core_platform:read
/auth/company?redirect=/&claims={"id_token":{"role":{"value":"company"}}}
/auth/company?redirect=/&acr_values=company
/auth/company?redirect=/&resource=https://api.pwn.intigriti.rocks/external/company/v1
```

The `claims` parameter (RFC 5.5) is the most targeted: it tells the IdP to
include `role: company` in the ID token. If the IdP honors it without
cross-checking the user's actual attributes, the BFF sees `role: company`.

### Approach 2: /bff/login Parameter Forwarding

The standard BFF login endpoint might forward parameters differently than
the custom `/auth/company` endpoint:

```
/bff/login?returnUrl=/auth/company&acr_values=company
/bff/login?returnUrl=/submissions/FLAGPROJECT-MSH5B19R&scope=company:read
```

### Approach 3: Parallel Auth Confusion

Start both company and researcher flows in the same browser context:
1. Navigate `/auth/company?redirect=/target` (don't wait for completion)
2. Navigate `/auth/researcher?redirect=/` (complete this)
3. Let company flow complete

Both flows store state in the session. If the BFF correlates tokens to the
wrong flow, company tokens might end up usable through the researcher session.

### Approach 4: Callback Interception and Replay

Intercept the `/signin-oidc` callback URL using Playwright's route handler:
1. Start the company flow
2. Capture the callback URL with the authorization code
3. Replay it with modifications (added parameters, different cookies)
4. Check if the modified callback changes the session differently

### Approach 5: IdP Token Exchange (RFC 8693)

Hit the IdP's token endpoint directly:
```
POST https://login.pwn.intigriti.rocks/connect/token
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=RESEARCHER_ACCESS_TOKEN
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
&scope=company:read core_platform:read
&client_id=bff-init
&client_secret=...
```

We don't have the client_secret. But if the token exchange endpoint doesn't
require it (public client behavior), or if the BFF has a proxy to it...

---

## Execution Priority

```
 1. /bff/user + X-CSRF: 1              ← THE map of the castle
 2. /company/ portal check              ← the unlocked door
 3. /auth/company in Playwright + SSO   ← the main heist
 4. API paths WITHOUT auth              ← the open window
 5. env.json for all portals            ← the building plans
 6. Source map check                    ← the x-ray
 7. Scope injection on auth URLs        ← picking the lock
 8. embedded.pwn probe                  ← the side entrance
 9. /bff/login parameter forwarding     ← the fire escape
10. Parallel auth confusion             ← the shell game
```

**The first three items MUST be tested before anything else.** They are the
highest-probability, lowest-effort tests that have never been attempted.

---

## Critical Architecture Detail: OpenIdCallbackMiddleware

From the BFF v4 architecture docs: the middleware pipeline for multi-frontend is:

```
FrontendSelectionMiddleware → PathMappingMiddleware → OpenIdCallbackMiddleware
  → Your ASP.NET Core pipeline → MapRemoteRoutesMiddleware → ProxyIndexMiddleware
```

**OpenIdCallbackMiddleware handles OIDC callbacks for dynamic frontends**, so
each frontend does not have to be registered as its own scheme. This means
callback URLs are RELATIVE TO THE FRONTEND PATH.

If the company frontend is at `/company/`:
- Its callback is at `/company/signin-oidc` (or similar)
- Its login is at `/company/bff/login`
- Its user endpoint is at `/company/bff/user`

**Test these paths on the VM:**
```
/company/bff/user          (with X-CSRF: 1)
/company/bff/login
/company/signin-oidc
/company/bff/diagnostics
```

## Per-Frontend Remote API Configuration

The BFF config supports per-frontend API surfaces with different token types:

```json
{
  "frontends": {
    "from_config": {
      "remoteApis": [
        {
          "pathMatch": "/api/client-token",
          "targetUri": "https://backend:5010",
          "requiredTokenType": "Client"
        }
      ]
    }
  }
}
```

This means some API routes use the BFF's OWN client credentials — not the
user's token. The BFF's client token (`bff-init`) likely has broader scopes
than any individual user.

**What to test**: find routes that use `requiredTokenType: "Client"`. These
would work without user auth and might have company-level access.

## IIndexHtmlTransformer — Frontend-Specific Config

The BFF can inject frontend-specific JavaScript config into the SPA:
```javascript
window.__CONFIG__ = { frontend: 'company' }
```

If the company frontend exists and has this transformer, the SPA loads with
company-specific configuration. Check the page source of `/company/` for
injected `__CONFIG__` or similar.

---

## Sources

Research based on:
- [Duende BFF Session Management](https://docs.duendesoftware.com/bff/fundamentals/session/)
- [Duende BFF YARP Extensions](https://docs.duendesoftware.com/bff/fundamentals/apis/yarp/)
- [Duende BFF Remote APIs](https://docs.duendesoftware.com/bff/fundamentals/apis/remote/)
- [Duende BFF Multi-Frontend](https://docs.duendesoftware.com/bff/fundamentals/multi-frontend/)
- [Duende BFF Multi-Frontend Config](https://docs.duendesoftware.com/bff/fundamentals/multi-frontend/configuration/)
- [Duende BFF Token Extensibility](https://docs.duendesoftware.com/bff/extensibility/tokens/)
- [Duende BFF Getting Started Multi-Frontend](https://docs.duendesoftware.com/bff/getting-started/multi-frontend/)
- [Duende BFF v4 Announcement](https://duendesoftware.com/blog/20251202-duende-bffv4-now-available-multi-frontend-opentelemetry-and-simplified-security)
- GHSA-x394: Session cookie planting (fixed 4.3.4)
- GHSA-4j63: Anti-forgery bypass on dynamic frontends (fixed 4.0.4)
- GHSA-vvg7: Cookie forwarding to remote APIs
