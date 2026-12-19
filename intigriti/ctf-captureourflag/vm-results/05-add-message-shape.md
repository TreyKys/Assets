# Pass 05 — B.2: add-message shape (own submission LCFAL1ZA)

## One-line result

Mapped the post-submit message write channel on our own submission. **`POST
/submissions/{code}/message`** with `{message, attachmentIds}` → **200**, returning the
new message id as a bare JSON string. Messages are deletable via **`DELETE
.../message/{id}`** → 204. A benign "probe" message was posted and then deleted (no
artifact left).

## Request / response shape

### Create
```
POST /api/core/researcher/submissions/{code}/message
Content-Type: application/json
{ "message": "<text, required, non-empty>", "attachmentIds": [] }
```
- Empty body `{}` → `400 UNVALI001` with
  `{"message":["'Message' must not be empty."],"attachmentIds":["'Attachment Ids' must not be empty."]}`
  — so the validated fields are exactly **`message`** (string) and **`attachmentIds`**
  (array). The field is `message`, not `content`.
- `{"message":"probe","attachmentIds":[]}` → **200**, body = `"cc6c6ab8-…"` (the new
  message's id, as a bare JSON string). An **empty `attachmentIds: []` is accepted** —
  the `NotEmpty` label only rejects the field being absent/null, not an empty array.

### Delete (cleanup)
```
DELETE /api/core/researcher/submissions/{code}/message/{id}  → 204
```
Messages the researcher created can be deleted (matches the
`lib-delete-message-confirm-modal` seen in the bundle).

## Notes / leads (not pursued — gated)

- The pass-04 inventory flagged "Add message" as a **post-submit write channel that may
  render staff-side** (triage). Now that the shape is known, the untested questions are:
  1. **Stored-XSS / markup injection:** does the `message` field render with any
     permissiveness (HTML/markdown/attachments) on the staff/triage side? Testing that
     safely would be a payload in our own submission + a staff-render confirmation
     (which we can't observe from the researcher seat) — a separate, carefully-scoped
     pass.
  2. **Cross-submission authz:** is `POST .../{code}/message` checked against
     submission ownership? (Same IDOR question as collaborators.) **Not tested** — the
     brief forbids posting to MSH5B19R or any non-owned code, and I did not.
- Only our own `LCFAL1ZA` was written to, and the test message was deleted.

## Hard-stop status

Not triggered. Own submission only; benign "probe" text; posted then deleted (204). No
MSH5B19R or other-submission code touched.
