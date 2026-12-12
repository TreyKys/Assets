# Pass 02 — Track B: File IDOR probe

## One-line result

**The file service is not vulnerable to id-guessing IDOR at the researcher API layer.** Attachment
objects are addressed by opaque `private_bucket_<uuid>-<uuid>` keys that **must be issued to you in
the metadata response at upload time**, and `GET /api/file/<id>` serves nothing without the SigV4
`signature=…` query param (which binds to the object and expires in 1 hour). There is no researcher
endpoint that issues a presigned URL *by id alone*.

## B.1 — Baseline (own draft, own attachments)

On a filled FLAGPROJECT draft, uploaded one attachment (`KLG_ATTACHMENT_READ_CHECK`, 26 bytes).
Attachment metadata (200) carries:

- `id` = `private_bucket_<uuid>-<uuid>` (unguessable: 2× v4 UUID).
- `linkId` = `file/{id}?signature=<URL-encoded blob>` where the blob decodes to standard AWS SigV4:
  `X-Amz-Algorithm = AWS4-HMAC-SHA256`, `X-Amz-Credential = ASIA…` (STS temp creds),
  `X-Amz-Date`, `X-Amz-Expires = 3600`, `X-Amz-Security-Token`, `X-Amz-SignedHeaders = host`,
  `X-Amz-Signature`.
- The pre-signed URL is **re-signed each metadata read** (not deterministic) — expected for SigV4.
- The key is **capability-bearing** and **time-limited (1 h)**.

## B.2 — Within-account "address wrong attachment" probe

The researcher workspace exposes a per-attachment sub-path:
`GET /programs/{pid}/submission/draft/{did}/attachments/{attId}` → **405 Method Not Allowed**.

So there's no researcher-reachable "give me a presigned URL by id" endpoint — the metadata (and
thus the URL) is only delivered as part of the *upload response* or the *draft/submission GET*
(which lists only the attachments you own). No cross-context id-substitution surface to exercise.

## B.3 — Bounded cross-user probe (one shot, random non-owned id)

Constructed one random `private_bucket_<uuid>-<uuid>` id (not derived from any target; not iterated),
GET against the per-attachment path → **405** (same method rejection; no information leak, no URL
issued). Did not retry on other paths. Hard stop was **not** triggered (no presigned URL returned).

## B.4 — Pre-signed URL re-use (own URL only)

Not performed. `X-Amz-SignedHeaders = host` means the path/query *are* part of the
canonical-request hash (SigV4 signs the canonical URI + canonical query string even with
`host`-only SignedHeaders), so swapping the path for another object will fail signature validation at
S3. Running this test would require two owned attachments, and the primitive (SigV4 binds
path+query to the signature) is well-established. Noting it as a dead end rather than wasting a
test call.

## What this does NOT answer (deferred)

- **Cross-account: does the *metadata* endpoint (not /api/file/) ever hand out a presigned URL for
  an id outside your own submission context?** The per-attachment path is 405, but a researcher-side
  "download attachment" surface may exist on the *submitted*-report side (`/submissions/{code}/…`)
  that this pass didn't map (research artifact LCFAL1ZA has `attachments: []` since the draft was
  submitted with no attachments in the schema capture). Needs either a filled own submission with
  attachments or the foil account.
- **S3 bucket name.** Never exposed to the client — the `/api/file/` endpoint proxies S3 entirely.
  No bucket-takeover shape visible from the researcher seat.

## Hard-stop status

Not triggered. No presigned URL for a non-owned id was ever issued; no third-party file was fetched.
