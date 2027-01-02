# Pass 02 — Track H: Mediation workflow probe

## One-line result

**Mediation endpoint is lazy-loaded and not in the main researcher bundle we fetched.** Static grep
finds the UI text ("Request mediation") in the submitted-report view but no URL template; the common
guess paths all 404. Mapping needs a browser-side capture of the button being clicked, which is a
small focused HAR, not blind guessing.

## H.1 — Static map of the researcher workspace bundle

The pass-01 `researcher/main-LHS5L4WZ.js` (4.5 MB) contains:

- **UI strings:** `"Request mediation"` present (twice, in template-compile output for the
  submitted-report view).
- **Enum strings:** `Remediation`, `RemediationAdvice` are present as *draft-field* section labels
  (`_0.RemediationAdvice = 4`) — unrelated to the mediation workflow.
- **Submission-scoped POST endpoints found:**
  `/{code}/attachments`, `/{code}/attachments/{id}`, `/{code}/collaborators`, `/{code}/collaborators/{id}`,
  `/{code}/cve`, `/{code}/duplicateinfo`, `/{code}/flyout-info`, `/{code}/message`, `/{code}/message/{id}`,
  `/{code}/view`.
- **No `mediation`-shaped template URL** in this bundle. So the mediation POST handler is in a
  **lazy-loaded chunk** that the main bundle hasn't pulled yet — the UI probably fetches it only
  when the "Request mediation" button is clicked.

## H.2 — Shape probe (own submission, GET-only)

Direct GET probes on common paths against our own `FLAGPROJECT-LCFAL1ZA`:

| Path | Status |
|---|---|
| `GET /submissions/LCFAL1ZA/mediation` | 404 |
| `GET /submissions/LCFAL1ZA/mediation/request` | 404 |

Submission read model itself has **no `mediation`-shaped fields** (`GET /submissions/LCFAL1ZA` = 200,
`state = {status:1, closeReason:null, duplicateSubmission:null}`, no `media*`/`dispute*` keys).

Did **not** iterate more guess paths — that crosses into the enumeration the brief forbids.

## H.3 — Cross-submission test

Not run. Prerequisite is a mapped POST shape from H.1, which we don't have.

## What to do next (needs the researcher)

The cheap unblock is identical to how we got the draft schema originally: **one UI click with
DevTools Network tab open.** Tap "Request mediation" on the LCFAL1ZA post-submit view in a browser
on the VPN, capture the single POST URL + body shape, send me the path + body skeleton (not the
values), and I'll run H.2/H.3 cleanly.

Bank: **"Request mediation" is a real UI action on the submitted view; endpoint is lazy-chunked;
not reachable blind.**
