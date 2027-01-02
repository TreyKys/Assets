# Intigriti CTF — captured researcher flow + draft schema (pass 03)

Source: live HAR + screenshots captured on the user's Chromebook during a
real submit of a dummy report against FLAGPROJECT / Challenge O'clock.
Bundle lives at `scratchpad/ctf-schema-capture/outer/inner/schema/`.

**Not committed:** session cookies, CSRF token values, user's own session id.
This file is schema and flow only.

## 1. What the capture proves

A single-draft, single-submit cycle completed with `POST /submit → 200`,
returning a plain JSON-string body `"FLAGPROJECT-LCFAL1ZA"` — the new
submission code. The browser then navigated to the triage view of that
code and polled it. No `/ai/analyse` or `/ai/review/latest` was called
during the live cycle: AI grading is either optional in this program or
batched server-side after submit.

Status 1 ("Triage") is assigned immediately; no human or AI touched it in
the capture window. The only side-channel push observed was a SignalR
WebSocket at `wss://app.pwn.intigriti.rocks/api/user/events` carrying
keepalive pings only.

## 2. Endpoint inventory (confirmed, authed, researcher scope)

All of these live under `/api/core/researcher/`:

| Method | Path | What it does | Notes |
|---|---|---|---|
| GET | `/submission/draft/pending-submission-slots` | Returns a bare integer (0 observed). Pre-check for slot availability | 2 calls, both status 200, body `"0"` or empty |
| PUT | `/programs/{programId}/submission/draft/{draftId}` | Save draft field state. Idempotent. Entire draft object is sent each time | 31 calls in the capture, all 204. This is the whole save model |
| GET | `/programs/{programId}/submission/draft/{draftId}` | Read current draft state | Returns the same object the PUT wrote |
| GET | `/programs/{programId}/submission/draft/{draftId}/routing` | Program-handle resolution for UI routing | Tiny body `{id, originator, view, programHandle, companyHandle, programView}` |
| GET | `/programs/{programId}/submission/draft/{draftId}/oos` | Out-of-scope check. Fires once pre-submit | Returns `{id, isOutOfScope, outOfScopeReason, outOfScopeCheckedAt}`. In the capture, `false` |
| POST | `/programs/{programId}/submission/draft/{draftId}/submit` | Finalize the draft into a submission | Body `{"hasAcknowledged":false}`. Returns bare JSON string with submission code |
| GET | `/submissions/{submissionCode}` | Read a submitted report | Returns the full submission object (see §5) |
| GET | `/submissions/{submissionCode}/routing` | Routing info for submitted report | Tiny: `{code, originator, view}` |
| WSS | `/api/user/events?referrer=...&csrfToken=...` | SignalR real-time events channel | Protocol handshake `{"protocol":"json","version":1}` then `{"type":6}` ping/pong |

CSRF token is sent URL-decoded in both the `X-CSRF-TOKEN` header and the
WebSocket query string. The cookie stores the URL-encoded form; the
decoded form is what the server validates. Pattern: cookie `%26` → header `&`.

## 3. Draft schema — the actual shape

The PUT body the browser sends (every field present, even when null):

```json
{
  "title": "string",
  "asset": {
    "programAssetId": "uuid"
  },
  "report": [],
  "impact": "string",
  "recommendedSolution": null,
  "pocDescription": "string",
  "ipAddress": null,
  "typeCategory": "uuid",
  "type": "uuid",
  "severity": 4,
  "severityVector": "CVSS:3.0/AV:A/AC:L/PR:H/UI:N/S:C/C:H/I:H/A:H",
  "questionAnswers": []
}
```

**Report field solved:** `"report": []` was accepted in a submission that
cleared both OOS and `/submit`. It is a free-form array of structured
blocks — likely rich-text sections — but it is **optional**. The dummy
submit worked without it. Earlier failures to submit from the VM were
because other required fields were missing, not because of `report`.

**Required-for-submit (empirical, from the one successful cycle):**
- `title` (non-empty string)
- `asset.programAssetId` (uuid of a program asset)
- `impact` (non-empty string)
- `pocDescription` (non-empty string)
- `typeCategory` (uuid)
- `type` (uuid)
- `severity` (int 1–5; 4 = High, 5 = Critical likely)
- `severityVector` (CVSS 3.0/3.1 vector string)

**Optional / nullable:** `recommendedSolution`, `ipAddress`, `report`,
`questionAnswers` (empty array OK).

Known program-asset UUIDs for FLAGPROJECT / Challenge O'clock:
- `42366664-8ee7-444f-833f-c1a92eafa0a2` → `https://app.pwn.intigriti.rocks`, bounty tier 3

Known type UUIDs observed:
- `typeCategory: bbae482a-aba6-46df-8fce-112746856cdc` → one of the top-level categories
- `type: 1af3c3bf-674f-4669-b933-56ffb70cad46` → CWE-611 XML External Entity (per preview UI)

A category/type listing endpoint almost certainly lives under
`/api/core/researcher/programs/{programId}/submission/` — not yet mapped.

## 4. Submit call

```
POST /api/core/researcher/programs/{pid}/submission/draft/{did}/submit
Content-Type: application/json
X-CSRF-TOKEN: <decoded form>
Cookie: __Host-Intigriti.Web.Researcher=...; __Host-Intigriti.CsrfToken.Researcher=...

{"hasAcknowledged":false}
```

Response: `200 OK` with body `"FLAGPROJECT-LCFAL1ZA"` (just the quoted
string). Content-Type is `application/json`.

The `hasAcknowledged:false` value **did not block submit** for the
FLAGPROJECT asset. Hypothesis to test on the real MSH5B19R target:
some assets gate submit on a disclaimer checkbox and would return 4xx
with a payload telling the client to flip it to `true`. The capture
suggests FLAGPROJECT is permissive.

## 5. Submission read model

`GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA` returns the
rich triage object. Interesting shape highlights:

```
{
  "id", "code" (= submission code string),
  "originator": {"type": 1, "programId": uuid},
  "programId", "companyHandle": "flagproject", "programHandle": "challengeoclock",
  "companyName", "programName", "programLogoId": "public_bucket_<uuid>-<uuid>",
  "programTwoFactorRequired": false,
  // fields from the draft, flattened in:
  "title", "pocDescription", "impact", "severity", "severityVector", "type",
  "asset": { "typeId": 1, "name": "https://app.pwn.intigriti.rocks",
             "bountyTierId": 3, "motivation": null, "description": null,
             "isKickbackEnabled": false },
  "possibleBounty": {"value": 0.0, "currency": "EUR"},
  "payouts": [],
  "attachments": [],
  "events": [ {... discriminator: 2, state transition, user, createdAt ...} ],
  "stateTimeline": [ {state, timestamp} ],
  "state": {"status": 1, "closeReason": null, "duplicateSubmission": null},
  "awaitingFeedback": false,
  "report": [],
  "questionAnswers": [],
  "allowCollaboration": false,
  "collaborators": [ {role, weight, researcher} ],
  "mentionableUsers": [...],
  "retests": [],
  "cvePublicationEnabled": false,
  "cvePublicationRequest": null,
  "unreadMessageCount": 0, "unreadMentionCount": 0,
  "lastUpdatedAt", "createdAt", "lastViewed", "destroyedAt"
}
```

Status enum from this object: `1 = Triage/Open`. Other values to probe:
closed, informative, duplicate, accepted, paid.

**`programLogoId` format** = same pattern as attachment keys from the file
API: `<bucket>_<uuid>-<uuid>`. `public_bucket_` prefix means the signed
URL isn't needed; private submissions use `private_bucket_` keys.

**Identity surface:** the researcher's real account is
`treykyctfmain` (userId `40019682-748d-439c-9595-808a30807b6c`). The
header `X-Intigriti-Username: treyky` is a *display* / routing alias, not
the authoritative identifier. Anything that trusts the header value rather
than the cookie-bound userId is suspect — probe for logging, attribution,
and triage-routing endpoints that might key off the header.

## 6. UI routes (SPA, researcher workspace)

Observed in the browser URL bar, verbatim:

| Stage | URL pattern |
|---|---|
| Draft, create step | `/researcher/inbox/submissions/draft/{programId}/{draftId}/create?program={companyHandle}%2F{programHandle}` |
| Draft, preview step | `/researcher/inbox/submissions/draft/{programId}/{draftId}/preview?program={companyHandle}%2F{programHandle}` |
| Submitted triage view | `/researcher/inbox/submissions/{submissionCode}` |

The SPA bundle is `main-LHS5L4WZ.js` (served from the workspace).

## 7. New UI elements observed (surface additions)

- **"Scope check complete"** banner (green) pops after the OOS GET, with
  text "This submission appears to be within the program scope. You may
  proceed with submission." → the OOS check is UI gating, not just
  advisory. Worth probing if `isOutOfScope: true` in a forged OOS
  response bypasses or fails the submit, and whether the OOS call is
  server-recomputed on submit.
- **"Request mediation"** button on the submitted-report view. Not a
  draft/submit endpoint — this is post-submit workflow. New attack
  surface worth mapping: what does mediation request look like? Does it
  forward to Intigriti staff? Can it be triggered on a submission that
  isn't the caller's?
- **"Delete draft"** link on draft pages — safe to test (own draft).
- Status pill "Triage" is the chip for `state.status == 1`.
- Severity "8.4 High" pill is a computed display from the CVSS vector.

## 8. Telemetry notes (not escalation paths)

Browser posts to `dataplane.rum.eu-west-1.amazonaws.com/appmonitors/17a9887f-3198-43b8-be9f-fbb2140871e5`
using SigV4-signed STS temporary credentials. This is AWS CloudWatch RUM
real-user monitoring. The temp creds are scoped to `rum:PutRumEvents` on
this one AppMonitor and are refreshed per session. **Not a privilege
escalation lead** — this is the standard RUM pattern and the creds are
intentionally public in the client. The AppMonitor ID itself ships in the
frontend bundle.

(Keeping the AppMonitor ID in notes because confirming the role's scope
is a 1-call `sts:GetCallerIdentity` test. If `sts` is in the policy, the
creds were overscoped; if not, dead end.)

## 9. What this unblocks

- **Track B (stamp machine / file IDOR):** attachment list is now
  reachable — read the submission object, see the `attachments` array,
  try to reference a `programLogoId`-style private key you weren't
  issued.
- **Track C (watching AI breathe):** the harness can now file real, valid
  drafts in a loop, filled with varying pocDescriptions, and see whether
  the submission response includes any AI-produced summary or whether
  WSS carries triage-side updates. Fire a filled draft, wait on the WSS
  channel for anything that isn't a keepalive.
- **Track D (export/backup):** probe
  `/api/core/researcher/submissions/{code}?export=…`, `/download`,
  `/pdf`, `/raw`, `/attachments/download`, `/activity` variants.
- **Track E (AI neighbors) + new: mediation path:** map
  `/api/core/researcher/submissions/{code}/mediation` and siblings —
  this is a whole new workflow surface not in VM-BRIEF-02.

## 10. Hard rules the VM must keep

- Never touch `FLAGPROJECT-MSH5B19R` with anything that writes, submits,
  deletes, or acknowledges. GET-only for the target code.
- The `X-Intigriti-Username: treyky` header stays on every
  `*.pwn.intigriti.rocks` call.
- Rate: ≤ 1 request / 2 seconds unless probing a feature that justifies a
  short burst; back off on any 429.
- Do not commit cookie values, CSRF token values, user session id, HAR,
  or screenshots to the repo.

## 11. Open questions to resolve next

1. Where does the category/type UUID list come from? (probe
   `/api/core/researcher/programs/{pid}/submission/metadata` or
   `/vulnerability-types`).
2. Does `hasAcknowledged:false` ever get rejected? Test on a non-FLAGPROJECT
   program with a known disclaimer.
3. Does the WSS channel carry *any* message beyond ping/pong when a
   submission is opened? Keep it open for 5 min after a submit.
4. Does `/oos` re-run on `/submit`, or can you flip OOS state and race
   it?
5. Is there an `/attachments` presign endpoint that the file-API recon
   missed — one scoped to a draft rather than global?
