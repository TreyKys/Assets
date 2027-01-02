# Pass 07 — Track A: search endpoint (result: no leak, one route-exists signal)

## One-line result

**No search-based leak.** Of 5 probes: two paths 404 (no endpoint), one endpoint
exists but is role-denied (**403, 13,618 B** — the ownership-gate shape), and the two
listing variants with `?q=/?query=` return a **properly filtered listing of our own
submission only** (the query string is ignored by the listing endpoint).

## Results

| Path | Status | Content-Type | Len | Interpretation |
|---|---|---|---|---|
| `/api/core/researcher/search?q=flag` | 404 | text/html | 13,723 | no route |
| `/api/core/researcher/search?q=test` | 404 | text/html | 13,723 | no route |
| `/api/core/researcher/submissions/search?q=flag` | **403** | text/html | **13,618** | **route exists, role-denied** (ownership-gate shape, same as MSH5B19R 403s) |
| `/api/core/researcher/submissions?query=flag` | 200 | application/json | 1,116 | own-listing, query ignored |
| `/api/core/researcher/submissions?q=flag` | 200 | application/json | 1,116 | own-listing, query ignored |

## What the 200s returned

A one-element JSON array — **our own LCFAL1ZA only**. The response is a projection of
our own submissions (even though our title `KLG_TEST_FIELD_1` doesn't match "flag"),
so the listing endpoint is **filtering on caller identity before applying the query
string, and ignoring the query string entirely**. No foreign codes anywhere. Fields
in the projection are: `originator{type,programId}`, `id`, program/company
identifiers, `collaborators[]`, `title`, `state`, `severityVector`, `severity`,
`bounty` — but **no `impact`/`pocDescription`/`report`/`attachments`** (so this is a
list-view projection, not a full submission read).

**Bonus: our identity is in the response.** The `collaborators[].researcher` object
revealed our `userId`: **`40019682-748d-439c-9595-808a30807b6c`**, `userName:
treykyctfmain`, `role: RESEARCHER`. (Pass-01/02 had the username; this is the first
time we've seen the GUID userId attached to the researcher.)

## The 403 on `/submissions/search`

`/api/core/researcher/submissions/search?q=flag` returned **403** with the exact
13,618-byte branded HTML shape that pass-05 Track A + pass-06 Q3 identified as the
backend's ownership-check error page. The route **exists** on the researcher API but
our role is denied. Most likely: this is the staff/triage-facing search endpoint,
accidentally in the researcher-namespace route table, or shared middleware that
requires elevated role for text-search. We can't invoke it without that role, and
the body carries no content.

Not pursued: trying POST/alternate methods, or body-param instead of query-string.
The 13,618 shape indicates the authz check is firing uniformly before anything else
would run; a method/body change wouldn't bypass a role gate.

## Hard-stop status

Not triggered. My script initially flagged `content_keys=['title']` in the 200 but
`foreign_codes=[]` — i.e. the only submission code in the response was our own. The
over-eager "any content key" trigger was superseded by the actual criterion from the
brief ("content excerpts from submissions whose code isn't LCFAL1ZA"). No foreign
content was ever returned.
