# Pass 63 — VM Brief: SignalR + 403 Classification + Submission List

## Priority 1: SignalR frame inspection

The SPA maintains two WebSocket connections that receive real-time events.
Real-time streams often apply different filtering than REST endpoints.
Our account follows the target program — program-level events may leak data.

**From browser DevTools (NOT console fetch):**

1. DevTools → **Network** → **WS** filter
2. Find the two WebSocket connections:
   - `wss://app.pwn.intigriti.rocks/api/user/events?referrer=...&csrfToken=...`
   - `wss://app.pwn.intigriti.rocks/ws/core/researcher/events?referrer=...&csrfToken=...`
3. Click each connection → **Messages** tab
4. Watch for any frames containing:
   - `MSH5B19R` or `FLAGPROJECT-MSH5B19R`
   - `pocDescription`
   - `submissionCode` or `submissionId`
   - Any submission data that isn't yours
5. Screenshot message frames, especially any with submission content

**Do NOT try to manually negotiate a new SignalR connection.** Use the app's
existing connections. Manual POST to negotiate will fail without the correct
CSRF token.

If the hub only shows events for your own submissions, note that and move on.
If it broadcasts program-level events (and you follow the target program),
record everything — it may include target metadata.

## Priority 2: Classify the target 403s

The VM returned "403 CF" (CloudFront HTML) for target submission endpoints.
This is ambiguous — it could be WAF blocking OR real app-level authz.
Must re-test from browser and inspect the actual response.

**From browser DevTools Console:**

```javascript
// Test target submission with full code format
const r = await fetch('/api/core/researcher/submissions/FLAGPROJECT-MSH5B19R', {credentials:'include'});
const ct = r.headers.get('content-type') || '';
const server = r.headers.get('server') || '';
const xcache = r.headers.get('x-cache') || '';
const body = (await r.text()).slice(0,500);
console.log('Status:', r.status);
console.log('Content-Type:', ct);
console.log('Server:', server);
console.log('X-Cache:', xcache);
console.log('Body:', body);
```

**Decision tree:**
- `content-type: application/json` + JSON body → **Real app-level 403.**
  Ownership IS enforced. Read the error code (e.g. `FORBID001`).
- `content-type: text/html` + CloudFront headers → **Edge block.**
  The request didn't reach the app. The route might be wrong, or the BFF
  doesn't proxy this path for non-owners. Try from browser Network tab
  by navigating to the submission URL in the SPA UI.
- 200 with JSON → **IDOR.** Capture everything.

Also test sub-endpoints:
```javascript
const paths = [
  '/api/core/researcher/submissions/FLAGPROJECT-MSH5B19R/routing',
  '/api/core/researcher/submissions/FLAGPROJECT-MSH5B19R/duplicateinfo',
];
for (const p of paths) {
  const r = await fetch(p, {credentials:'include'});
  const ct = r.headers.get('content-type') || '';
  const body = ct.includes('json') ? JSON.stringify(await r.json()).slice(0,400) : '[non-json]';
  console.log(p, r.status, ct.split(';')[0], body);
  await new Promise(r => setTimeout(r, 3000));
}
```

## Priority 3: Inspect the 1116-byte submission list

The VM found that `GET /api/core/researcher/submissions/` (with trailing
slash) returned 200 with 1116 bytes. This is the "list all submissions"
endpoint. If it includes other researchers' submissions, that's a data leak.

```javascript
const r = await fetch('/api/core/researcher/submissions', {credentials:'include'});
const data = await r.json();
console.log('Status:', r.status, 'Count:', JSON.stringify(data).length);
console.log('Full response:', JSON.stringify(data, null, 2));
// Check: does it only contain YOUR submissions, or others too?
// Look for MSH5B19R in the response
```

If it only contains your own submissions (expected), note that and move on.
If it contains MSH5B19R or submissions you didn't create — screenshot immediately.

## Priority 4: Profile/role mutation check

Search for endpoints that modify your user profile. If any accept role or
company fields, test whether the server ignores privileged fields.

```javascript
// First, get your current profile
const r = await fetch('/api/user/user', {credentials:'include'});
const profile = await r.json();
console.log('Profile:', JSON.stringify(profile, null, 2));
// Look for: role, roles, type, userType, accountType, company, companyId
// If any role-like field exists, note its current value
```

Do NOT send a PATCH/PUT to change role fields without recording the current
state first. Only test on your own account. If the profile has a role field,
report its value and the endpoint — we'll decide whether to test mutation.

## CSRF note

Raw `fetch()` from console does NOT get the X-CSRF-TOKEN header. The SPA
interceptor only adds it through Angular's HttpClient for POST/PUT/DELETE.

For Priorities 1-3 (all GET requests), this doesn't matter — GETs don't need
the CSRF header.

For Priority 4 (if it leads to a PUT/PATCH), you need the CSRF token:
- Find it in the WebSocket URL query string: `csrfToken=<value>`
- Or copy it from a real POST request in the Network tab
- Do NOT try `document.cookie` — the token is in JS memory

## Constraints
- Scope: `*.pwn.intigriti.rocks`
- Rate: ~1 req/2.5s (3s delays in scripts)
- No writes to target submission (we don't control that account)
- `/auth/company` is dead — redirects to /researcher (confirmed multiple times)
