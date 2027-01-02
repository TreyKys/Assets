# Pass 62 — VM Brief: BFF Authorization Probe

## Situation

Cloud session is WAF-blocked from `*.pwn.intigriti.rocks`. All testing must
run from the browser (authenticated session on whitelisted IP) or a VM with
network access.

Previous attempts fetched `/api/core/researcher/submissions/LCFAL1ZA` from
DevTools and got 403. The cause is undiagnosed — could be WAF, app-level
authz, or wrong route.

## Confirmed facts from bundle analysis

### Base URL mappings (from env.json)
| env key | BFF route |
|---|---|
| `core_api` | `/api/core` |
| `user_api` | `/api/user` |
| `researcher_profile_api` | `/api/researcher-profile` |
| `configuration_api` | `/api/configuration` |
| `file_api` | `/api/file` |
| `core_websocket` | unknown (not in env.json, used for SignalR) |

### Submission API endpoints (confirmed in bundle)
| Method | Path | Notes |
|---|---|---|
| GET | `/api/core/researcher/submissions` | list own submissions |
| GET | `/api/core/researcher/submissions/{code}` | get one by code |
| GET | `/api/core/researcher/submissions/{code}/flyout-info` | **program metadata** (in-scope, out-of-scope, assets, FAQ) — NOT submission content |
| GET | `/api/core/researcher/submissions/{code}/duplicateinfo` | duplicate info |
| GET | `/api/core/researcher/submissions/{code}/routing` | routing/redirect info |
| PUT | `/api/core/researcher/submissions/{code}/view` | mark as viewed |
| POST | `/api/core/researcher/submissions/{code}/message` | send message |
| PUT | `/api/core/researcher/submissions/{code}/collaborators` | set collaborators |
| PUT | `/api/core/researcher/submissions/{code}/report` | update report |

### Cross-role endpoints (confirmed in bundle)
| Method | Path | Notes |
|---|---|---|
| GET | `/api/core/triage/message-templates?companyId={id}` | triage role |
| GET | `/api/core/company/message-templates?companyId={id}` | company role |
| GET | `/api/researcher-profile/triage/researcher/{userId}/warnings/summary?submissionCode={code}` | triage role, takes submissionCode as param |
| DELETE | `/api/researcher-profile/support/researcher/{userId}/warnings/{id}` | support role |

### Other endpoints
| Method | Path | Notes |
|---|---|---|
| POST | `/api/core/researcher/programs/{programId}/claim-credential` | credential system (V8.Credentials feature flag) |
| GET | `/api/core/researcher/reward-system/reward-requests?id={id}` | reward request by ID |
| POST | `/api/core/researcher/reward-system/reward-requests/claim?id={id}` | claim reward |
| GET | `/api/user/user` | current user info |

### SignalR hubs (WebSocket)
- `/api/user/events` — user-level events
- `${core_websocket}/events` — core submission events (real-time updates)

### CSRF interceptor behavior (confirmed in bundle)
The SPA's HTTP interceptor adds `X-CSRF-TOKEN` **only for POST/PUT/DELETE**,
and **only to URLs starting with `${location.origin}/api/` or `/agents/`**.
GET and HEAD requests get NO CSRF header. This is the SPA's own behavior —
if the server required CSRF on GET, normal browsing would 403.

### Flag Project identifiers
- Program handle: `challengeoclock`
- Company handle: found in external API listings (varies)
- Target submission code: `MSH5B19R`
- `FLAGPROJECT-MSH5B19R` format: `FLAGPROJECT` may be a program handle/id prefix — only use if confirmed in UI/Network traffic

## Execution plan

### Phase 1: Diagnose the 403

Before testing anything, classify what returned 403 on the user's own submission.

**From browser DevTools Console:**

```javascript
const r = await fetch('/api/core/researcher/submissions/LCFAL1ZA', {credentials:'include'});
const ct = r.headers.get('content-type') || '';
const server = r.headers.get('server') || '';
const xcache = r.headers.get('x-cache') || '';
const body = (await r.text()).slice(0,500);
console.log('Status:', r.status, '\nCT:', ct, '\nServer:', server, '\nX-Cache:', xcache, '\nBody:', body);
```

**Decision tree:**
- `server` contains `CloudFront` + `x-cache` contains `Error` → **WAF block.** The route may be wrong or the BFF doesn't proxy this path. Check Network tab for the real route.
- `content-type` contains `application/json` → **App-level authz.** Real 403 from the backend. Read the JSON body for error codes. The route exists but is denied.
- `text/html` containing `<!doctype` → **SPA fallback.** The route doesn't exist on the BFF — it fell through to the SPA catch-all. The API path is wrong.

### Phase 2: Capture the real request

The most reliable way to find the correct API call is to observe what the SPA actually does.

1. DevTools → **Network** tab
2. Filter: **Fetch/XHR** AND **WS** (both)
3. Navigate in the UI to open your own submission (LCFAL1ZA)
4. Watch for:
   - **XHR request** returning JSON with submission fields → right-click → Copy → **Copy as fetch**
   - **WebSocket message** on one of the SignalR hubs containing submission data → note the hub URL and message format

**Important:** Submission data may arrive via SignalR (`/api/core/researcher/events`
or the `core_websocket` hub) rather than a REST GET. If no XHR loads submission
detail, check WS messages. In that case, there is no Copy-as-fetch equivalent
for the detail load — the REST endpoints may still exist (the bundle defines
them), but the SPA might not use them for the initial load.

If a REST request is found: copy it. Note the exact URL, method, and all headers.

### Phase 3: IDOR testing

Use the **exact method and headers** from the copied request. Do not add headers
or change the method.

**Test A: Direct code swap**
Change the submission code in the copied request from LCFAL1ZA to MSH5B19R.
Run. Record status and body.

**Test B: Sub-endpoints**
Using the same headers:

```javascript
// Use ONLY the headers from your Copy-as-fetch. Do not add extras.
// Keep the same HTTP method (probably GET).
const targets = [
  '/api/core/researcher/submissions/MSH5B19R',
  '/api/core/researcher/submissions/MSH5B19R/routing',
  '/api/core/researcher/submissions/MSH5B19R/duplicateinfo',
];

for (const p of targets) {
  const r = await fetch(p, { credentials: 'include' });
  const ct = r.headers.get('content-type') || '';
  let body;
  if (ct.includes('json')) {
    body = JSON.stringify(await r.json()).slice(0,400);
  } else {
    const t = await r.text();
    body = t.includes('<!doctype') ? '[SPA fallback]' : t.slice(0,200);
  }
  console.log(p, r.status, ct.split(';')[0], body);
  await new Promise(r => setTimeout(r, 3000));
}
```

**Interpreting results:**
- 403 with JSON → ownership is enforced server-side. Move on.
- 403 from CloudFront → route doesn't exist on BFF.
- 200 with JSON containing other user's data → **IDOR found.**
- 200 with your own data only (e.g., `/submissions` list) → not IDOR, working as intended.
- SPA fallback → route not proxied by BFF.

**Note on `flyout-info`:** This endpoint returns program metadata (in-scope
rules, assets, FAQ, severity assessment), NOT submission content. It won't
have `pocDescription`. Skip it unless you're checking for unexpected data.

**Note on `FLAGPROJECT-MSH5B19R`:** Only test this format if the UI or
Network traffic actually uses it. If the bundle uses just `MSH5B19R` as the
code, `FLAGPROJECT-` is the program handle prefix from the display format,
not part of the API path.

### Phase 4: Cross-role endpoints

These require finding your user ID first. Get it from the Network tab — look
for any request to `/api/user/user` or `/api/user` that returns your profile.

```javascript
// Get user ID from the SPA's actual user endpoint
const r = await fetch('/api/user/user', {credentials:'include'});
if (r.ok) {
  const d = await r.json();
  console.log('User data:', JSON.stringify(d).slice(0,500));
  // Look for: d.id, d.sub, d.userId — whichever field has the GUID
}
```

If `/api/user/user` doesn't work (SPA fallback), check the Network tab for
the actual user-info request the app makes.

Once you have your user ID:

```javascript
const userId = 'YOUR_GUID_HERE';

const crossRole = [
  `/api/researcher-profile/triage/researcher/${userId}/warnings/summary?submissionCode=MSH5B19R`,
  '/api/core/triage/message-templates',
  '/api/core/company/message-templates',
];

for (const p of crossRole) {
  const r = await fetch(p, {credentials:'include'});
  const ct = r.headers.get('content-type') || '';
  let body = '[non-json]';
  if (ct.includes('json')) {
    try { body = JSON.stringify(await r.json()).slice(0,400); } catch(e) {}
  }
  console.log(p, r.status, body);
  await new Promise(r => setTimeout(r, 3000));
}
```

**Expected:** 403 on all (role-gated). **Interesting:** 200 with any data.

The triage warnings endpoint is the most promising — it takes `submissionCode`
as a query parameter, and the authorization check might only validate the
triage role (which could be misconfigured) rather than submission ownership.

### Phase 5: Version fingerprint

Only run this if Phases 1-4 don't produce results. Goal: determine if
CVE-2026-40372 (ASP.NET Data Protection 10.0.0-10.0.6) applies.

```javascript
const tests = [
  ['/api/core/researcher/submissions/', 'trailing slash'],
  ['/api/core/researcher', 'missing segment'],
  ['/api/core/nonexistent', 'bad controller'],
];

for (const [path, desc] of tests) {
  const r = await fetch(path, {credentials:'include'});
  const ct = r.headers.get('content-type') || '';
  const body = ct.includes('json') ? JSON.stringify(await r.json()).slice(0,300) : (await r.text()).slice(0,200);
  console.log(`[${desc}]`, r.status, ct.split(';')[0], body);
  await new Promise(r => setTimeout(r, 3000));
}
```

Look for: ASP.NET error pages with version strings, `traceId` format,
problem-details JSON with `extensions` field showing framework version.

## What we're looking for

1. **IDOR on submission detail** — GET MSH5B19R returns `pocDescription`
2. **Cross-role leak** — triage/company endpoint returns submission data to researcher
3. **Collaborator injection** — PUT collaborators on MSH5B19R adds us (state-changing, needs CSRF token from a real POST capture)
4. **Version confirmation** — .NET 10.0.0-10.0.6 enables CVE-2026-40372 cookie forge

## Constraints

- Scope: `*.pwn.intigriti.rocks`
- Rate: ~1 req/2.5s (3s delays in scripts are safe)
- No cross-tenant writes for authz enum
- We don't control the account that owns MSH5B19R
- Submissions are never triaged
- `__Host-` cookie is host-only — only sent to `app.pwn.intigriti.rocks`
