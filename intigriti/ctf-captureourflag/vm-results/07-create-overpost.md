# Pass 07 — Track 0: create-overpost on `/submission-drafts` (result: not vulnerable)

## One-line result

**No create-time overpost.** `POST /programs/{pid}/submission-drafts` accepted a body
of `{"allowCollaboration": true, "cvePublicationEnabled": true}` and returned 200 with
a draft id — but the GET-back shows **neither field persisted** and, crucially, **the
draft model has no slots for either field at all**. Those are *submission-level*
fields set server-side (from program config / staff action), not creatable from a
researcher-controlled POST payload.

## Steps (own throwaway draft, deleted after)

1. `POST /programs/{pid}/submission-drafts` body:
   ```json
   {"allowCollaboration": true, "cvePublicationEnabled": true}
   ```
   → `200`, body = `"137d99d2-3bdb-453f-b672-9662dd296a71"` (bare JSON string = new
   draft id). The backend accepts the create with any body — extras aren't rejected,
   they're ignored.
2. `GET /programs/{pid}/submission/draft/{did}` → 200, draft read-back.
3. Extras comparison:

   | Field | Sent | Returned | Persisted? |
   |---|---|---|---|
   | `allowCollaboration` | `true` | `<ABSENT>` | **No** |
   | `cvePublicationEnabled` | `true` | `<ABSENT>` | **No** |

4. **Draft model keys (27 total, no collab/cve among them):**
   ```
   asset, attachments, companyHandle, companyName, createdAt,
   customBountyCompanyFeatureEnabled, id, impact, ipAddress, lastUpdatedAt,
   originator, outOfScope, pocDescription, possibleBounty, programHandle,
   programId, programName, questionAnswers, recommendedSolution, report,
   severity, severityAssessment, severityVector, title, type, typeCategory, valid
   ```

5. `DELETE /submission/draft/{did}` → 204. Clean.

## Interpretation

The draft DTO is a **different shape** from the submission DTO. Looking at the
pass-06 own-submission read, the submission object has `allowCollaboration`,
`collaborators`, `cvePublicationEnabled`, `cvePublicationRequest`, `events`,
`mentionableUsers`, `stateTimeline`, `retests`, `destroyedAt`,
`awaitingFeedback`, `lastViewed`, `programLogoId`, `programTwoFactorRequired`,
`unreadMentionCount`, `unreadMessageCount` — none of which are in the draft DTO.

So the lifecycle is:

```
POST /submission-drafts (empty body OK) -> draft created with 27-key DTO
PUT  /submission/draft/{id}             -> fills the 27 fields; extras ignored (pass-05)
POST /submit                            -> server promotes to a submission,
                                           inflates the submission-level fields
                                           (allowCollaboration, cvePublicationEnabled,
                                           collaborators[], events[], state, …)
                                           FROM PROGRAM/COMPANY CONFIGURATION
                                           (not from the client)
```

Consequence:

- A researcher has **no API surface** to set `allowCollaboration: true` at creation
  (field doesn't exist on the draft DTO) or at submit (submit takes no body with
  these keys either — pass-05 B.1 tried `{}` and `{hasAcknowledged: …}`).
- `allowCollaboration` is therefore a **program-policy flag applied server-side**,
  which also explains why own-sub LCFAL1ZA has `allowCollaboration: false` (program
  policy disables it) — pass-06 Q1 already found there's no researcher-facing toggle
  on the submission either.

## Residual — not run

- The same create-overpost attempt with the extras *nested inside valid required
  fields* (e.g. `{"title":"…","asset":{"programAssetId":"…","allowCollaboration":true}}`)
  — low EV; the draft binder already rejects extras silently and the GET-back would
  show the same absence.
- Whether a staff/triager seat (not us) can enable collaboration on an existing
  submission via a route we haven't mapped — not a researcher-reachable test.

## Hard-stop status

Not triggered. Own throwaway draft, deleted after. No MSH5B19R reference in any
request/response.
