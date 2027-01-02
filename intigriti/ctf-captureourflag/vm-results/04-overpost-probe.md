# Pass 04 — Track C: overpost / mass-assignment test (result: NOT VULNERABLE)

## One-line result

**No mass-assignment.** The draft PUT endpoint uses a strict bounded DTO — all four
injected extra fields the UI never sends were silently dropped; none persisted. The
"ASP.NET Core model binders accept any JSON field without `[Bind]`" assumption does
**not** hold here.

## Method (our own throwaway draft, deleted after)

1. Created a throwaway FLAGPROJECT draft → `id=60b7c056-…` (status 200).
2. `PUT` the standard valid body **plus** four extras the UI never sends.
3. `GET` the draft back; compared injected vs persisted.
4. Deleted the draft (status 204). Clean — no orphan.

## Extras-in vs extras-out

| Injected field | Value sent | Value in GET-back | Persisted? |
|---|---|---|---|
| `userId` | `00000000-0000-0000-0000-000000000000` | absent | **No** |
| `collaborators` | `[]` | absent | **No** |
| `state` | `{"status": 7}` | absent | **No** |
| `code` | `KLG_TEST_OVERPOST_PROBE` | absent | **No** |

`PUT` returned **204** (accepted the request), but the GET-back shows the binder
**ignored every extra** — they are not in the returned model at all.

## What the draft model actually binds

The returned draft's key set (the DTO's real surface):

```
asset, attachments, companyHandle, companyName, createdAt,
customBountyCompanyFeatureEnabled, id, impact, ipAddress, lastUpdatedAt,
originator, outOfScope, pocDescription, possibleBounty, programHandle, programId,
programName, questionAnswers, recommendedSolution, report, severity,
severityAssessment, severityVector, title, type, typeCategory, valid
```

None of `userId`, `collaborators`, `state`, or `code` appear — the endpoint binds an
explicit request view-model, not the underlying entity. `state` (status),
`originator`, `id`, `code`/submissionCode and timestamps are server-controlled and
not settable by the client.

## Interpretation

The draft write path is **not** vulnerable to overpost/mass-assignment. A researcher
cannot flip `state.status`, inject a `userId`/owner, seed `collaborators`, or force a
`code` via extra JSON fields. The backend is disciplined here (explicit DTO), which
also fits Track B: writes like collaborators/cve are separate, dedicated routes
rather than fields you can smuggle into the draft body.

## Hard-stop status

Not triggered. Own throwaway draft only, deleted after. No `state` transition took
effect (extra ignored), so no weird submitted/closed artifact was created. No
MSH5B19R or foreign data in the response.
