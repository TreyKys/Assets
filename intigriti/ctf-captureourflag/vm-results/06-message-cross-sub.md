# Pass 06 — Q3: `/message` cross-submission authz (result: 403 — ownership gate uniform)

## One-line result

**`/message` has the same ownership check as `/collaborators`.** A single
`POST /api/core/researcher/submissions/FLAGPROJECT-MSH5B19R/message` with a benign
`{"message":"authz-check-probe","attachmentIds":[]}` returned **403** from the
backend. No cross-tenant write primitive on `/message`; the IDOR angle closes
cleanly across the researcher write surfaces we've mapped.

## Request / response

```
POST /api/core/researcher/submissions/FLAGPROJECT-MSH5B19R/message
X-Intigriti-Username: treyky
Content-Type: application/json
X-CSRF-TOKEN: <fresh pass-06 csrf>
Cookie: __Host-Intigriti.Web.Researcher=…

{"message":"authz-check-probe","attachmentIds":[]}
```

Response:

```
HTTP/… 403
server: Hidden
content-type: text/html
body_len: 13618
```

Body = the branded error page (meyerweb-reset HTML). Content hard-stop (`impact/
pocDescription/report/attachments/messages/…` keys in a JSON response) was armed and
**never triggered** — the response is HTML, not JSON, and carries no MSH5B19R
content.

## Interpretation: uniform ownership gate

The **13,618-byte** branded-HTML body length matches **exactly** the response pass-05
Track A got from `GET /submissions/FLAGPROJECT-MSH5B19R/routing` (also 403, same
`server: Hidden`, same `Content-Length: 13618`). That's not a coincidence — it's the
same ownership-check error page served from the application for the same reason.

Combined with pass-05 and this pass, the ownership gate on the submission resource is
**uniform across the researcher-facing API** for MSH5B19R:

| Surface | Verb | Status | Response |
|---|---|---|---|
| `/routing` | GET | 403 | 13,618 B branded HTML |
| base `/{code}` | HEAD | 405 | (0 body) |
| base `/{code}` | OPTIONS | 405 | branded HTML |
| **`/message`** | **POST** | **403** | **13,618 B branded HTML** (this pass) |

The server does not leak existence/originator information through any sibling route
tested, and the ownership check is applied **before** request-body validation (we
sent a well-formed message body; the 403 is HTML, not a JSON `UNVALI001` — so the
check fired before the validator even ran). This is the secure-by-construction
pattern: *authorize then validate*.

## What this closes

- **Cross-submission `/message` IDOR:** closed. Status: not vulnerable.
- **Pass-06 ladder:** the `allowCollaboration` thread (Q1+Q2) was already negative;
  Q3 now closes the `/message` variant. The researcher writes we've mapped
  (`PUT /collaborators` and `POST /message`) both check ownership before the body is
  processed.
- The pass-05 "live lead" reduces to: *collaborator-add is researcher-invokable by
  schema on owned submissions, and ownership-checked before body-validation runs on
  non-owned ones.* No IDOR here.

## What this doesn't close (noted; outside this pass)

- Whether the `allowCollaboration` flag can be set at submission-creation time
  (`POST /submission-drafts` body shape) — pass-05 overpost tested the draft PUT, not
  the create. If `allowCollaboration` is bindable on draft creation, a researcher
  could file a submission that already permits add-another, then try collaborator-add
  against their own sub (works, no IDOR), but the finding would be "researcher can
  override a program-level collaboration policy via POST-time injection" — different
  bug class, lower impact.
- Any surface we haven't mapped (e.g. `/submissions/{code}/<unknown-path>` on
  non-standard verbs). Pass-04 + pass-05 enumerated the obvious ones.

## Hard-stop status

Not triggered. Single POST, benign literal payload, backend 403, no JSON body, no
content keys in response. The request did not land on MSH5B19R's state (403 means the
server rejected it before processing). No flag text was returned (no body of
substance was returned at all).
