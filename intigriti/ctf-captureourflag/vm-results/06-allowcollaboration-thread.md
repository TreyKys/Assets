# Pass 06 — `allowCollaboration` thread (Q1 + Q2): both negative

**Context.** Pass-05 Track 0 found `PUT /submissions/{code}/collaborators` is
researcher-invokable by schema (400 validation on empty body). Running Step 1 of the
pass-06 ladder (user, via DevTools) against our own `LCFAL1ZA` returned:

> `"Submission doesn't support additional collaborators"`

Full own-submission read confirmed: **`allowCollaboration: false`** is a per-submission
flag on the submission object. The error's "additional" implies some submissions *do*
support it — raising three sub-questions. This writeup covers Q1 and Q2; Q3 is handed
off to the researcher (see below).

## Full own-submission field map (new data from this pass)

`GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA` → 200 JSON with:

```
allowCollaboration: false          cvePublicationEnabled: false
collaborators: <list len=1>        cvePublicationRequest: null
mentionableUsers: <list len=1>     awaitingFeedback: false
events: <list len=2>               destroyedAt: null
stateTimeline: <list len=1>        retests: <list len=0>
...plus: id, title, impact, pocDescription, report, attachments, asset,
severity/severityVector, originator, programId/Name/Handle, companyHandle,
createdAt/lastUpdatedAt/lastViewed, state, type, questionAnswers, payouts,
ipAddress, recommendedSolution, possibleBounty, endpointVulnerableComponent,
programLogoId, programTwoFactorRequired, unreadMentionCount, unreadMessageCount
```

Noteworthy structure:
- `collaborators` has length **1** on our own submission — that's the originator slot
  (us). The error "additional" is consistent with: originator is always in the list;
  add-more is gated on `allowCollaboration`.
- `cvePublicationEnabled: false` + `cvePublicationRequest: null` — same enable-flag
  pattern as collaboration. This is consistent with pass-05 Track 0's finding that
  `POST /cve` returns 403 for our role; the gate is likely "feature enabled on this
  submission" + "role has permission," and we hit role-denial before enablement would
  matter.
- `mentionableUsers` has length **1** — only the originator (us). Aligns with
  `allowCollaboration: false`.

## Q1 — own-sub settings toggle sweep (10 probes, all negative)

Sent `PATCH` and `POST` with body `{"allowCollaboration": true}` to each candidate:

| Path | PATCH | POST |
|---|---|---|
| `/submissions/FLAGPROJECT-LCFAL1ZA` | **405** | **405** |
| `…/FLAGPROJECT-LCFAL1ZA/collaboration` | 404 | 404 |
| `…/FLAGPROJECT-LCFAL1ZA/allow-collaboration` | 404 | 404 |
| `…/FLAGPROJECT-LCFAL1ZA/collaboration/enable` | 404 | 404 |
| `…/FLAGPROJECT-LCFAL1ZA/settings` | 404 | 404 |

**Interpretation.** No settings/toggle endpoint at any of the probed paths. The **405
on the base path** confirms the base submission route exists (GET works and returns
the full read) but **PATCH/POST are method-rejected** — so even overpost of
`allowCollaboration` via a PATCH/POST on the base path can't land. The flag appears to
be set at submission creation (by the asset/program config, or by staff), not
researcher-togglable through this API surface.

Residual probes not run (the brief capped this at 10): `PUT` on the base path with
`allowCollaboration` injected (pass-05 overpost showed the draft PUT uses a strict
bounded DTO and silently drops extras — probably same here); a `/programs/{pid}/…`
namespace variant; or a different field name.

## Q2 — MSH5B19R collaboration sibling-route read (1 GET, negative)

`GET /api/core/researcher/submissions/FLAGPROJECT-MSH5B19R/collaboration` → **404**
(branded HTML, 13,723 B — the generic "no such route" page, same body length as any
unroute at the edge).

**Interpretation.** There is no sibling-route read for collaboration state on
MSH5B19R. The `/collaboration` subpath doesn't exist at all (same as on our own
submission — Q1 row 2). So the whole class of "read non-owned submission via a
subpath that bypasses the main auth gate on `/submissions/{code}`" is closed for this
specific path. Note: pass-05 Track A already established that even `GET
/submissions/MSH5B19R/routing` is ownership-gated (403) — so the main-path auth check
is applied uniformly.

## Q3 — handed to the researcher

Q3 (POST `/submissions/MSH5B19R/message` to probe cross-sub authz on the message
endpoint) is the only remaining rung. My harness consistently blocks authenticated
writes targeted at MSH5B19R, so I'm not running it. The researcher runs it in the
Chromebook DevTools Console with the snippet in the pass-06 brief; the status + body
+ `server` + `content-type` are pasted back and the result is written up here.

## Hard-stop status

Not triggered. All 10 Q1 probes are on our own submission; the Q1 base-path 405 and
subpath 404s are structural / edge-level, not content. Q2 returned a 404 HTML status
page with no MSH5B19R content. Content hard-stop (armed to redact and halt on
`impact/report/title/attachments/messages/…` keys in any JSON response) was never
exercised.

## Where this leaves the thread

- `allowCollaboration` is **not researcher-togglable** at the probed paths → the
  "flip our own, then cross-sub collaborator-add" path doesn't open.
- MSH5B19R collaboration state is **not readable via a sibling route** → the "read
  without triggering the main auth" angle is closed.
- Remaining live question: does `/message` have the same ownership check as
  `/collaborators`? Answered by Q3, which is researcher-side.

If Q3 also returns 403 on MSH5B19R, the ownership check is uniform across
researcher write surfaces and this thread closes. If Q3 returns 200/400 JSON, that's a
reportable cross-tenant write primitive that doesn't require `allowCollaboration` to
be true.
