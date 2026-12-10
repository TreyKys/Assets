# Pass 01 — Authenticated write sequence: intake surface, file API (E.2), AI render-back (Track F)

Executed 2026-12-10 as `treykyctfmain` (BFF cookie replayed from VM). Compliant (header on every call,
≤1 req/2s). No vulnerability claimed; one own test draft created + deleted. **MSH5B19R never touched.**

## The real intake surface (step 3 — this is the big find)

The researcher app we analyzed in pass-00 (served at `/`) is a limited shell. Following the
`/auth/company?redirect=…` bounce **authenticated** redirects `/auth/company → /auth/dashboard →
/auth/researcher → /researcher` (200) — a **separate app** at `app.pwn.intigriti.rocks/researcher`
(`base href="/researcher/"`, bundle `/researcher/main-LHS5L4WZ.js`, ~4.5 MB). That workspace holds the
entire submission pipeline the pass-00 bundle lacked:

- **Program list (public, no auth needed):** `GET /api/core/public/programs` → 200, 22 programs. FLAGPROJECT =
  company `flagproject`, program `challengeoclock`, id `c0a9d33f-7857-4ba7-92c7-d9d32fd97063`, tacRequired=false.
  (Several *other* programs carry XSS/SSTI payloads in their names — other researchers' sandbox artifacts; untouched.)
- **Program detail:** `GET /api/core/public/programs/{companyHandle}/{programHandle}` → assets, scopes, 1817 submissions.
- **Submission flow (base `…/api/core/researcher`):**
  - `POST /programs/{programId}/submission-drafts` (body `{}` accepted) → returns a **draftId**
  - `GET /programs/{programId}/submission/draft/{draftId}` → draft object
  - `PUT /programs/{programId}/submission/draft/{draftId}` → full-object validation (see below)
  - `POST …/draft/{draftId}/attachments` (multipart `file=`) → attachment object + pre-signed link
  - `POST …/draft/{draftId}/submit` `{hasAcknowledged:true}` → finalize
  - `DELETE …/draft/{draftId}` → **204** (researcher CAN delete own drafts — confirmed)
  - AI: `GET …/draft/{draftId}/ai/analyse/availability`, `GET …/ai/review/latest`, `POST …/ai/analyse`, `…/oos`
- **Auth model:** BFF httpOnly cookie `__Host-Intigriti.Web.Researcher`. **CSRF on writes:** header
  `X-CSRF-TOKEN` = the **URL-decoded** value of the `__Host-Intigriti.CsrfToken.Researcher` cookie
  (double-submit; sending the raw `%26`-encoded value fails with "CSRF token validation failed"). GET needs no CSRF.

## Step 1 — join flow: NO gate

Creating a submission draft on FLAGPROJECT succeeded **directly** — no follow/accept-TAC/join call was
required first (tacRequired=false; `POST …/submission-drafts` returned 200 + a draftId immediately).
So participation friction is zero: any enrolled researcher can start a draft on the program with no join step.

## Step 2 — test submission: draft + attachment created; full submit blocked on report schema

- Draft created (id redacted), **attachment uploaded (200)** — 17-byte `KLG_RECON_MARKER` text file.
- **Full submit not completed.** `PUT` to fill the draft is a full-object validator: empty `report` →
  `"'Report' must not be empty"`; an arbitrary `report:[{section,content}]` → `"'Report' must be empty"`.
  That conditional flip means `report` must conform to the **program's specific report template**
  (tied to `questionAnswers`), not a free-form body. Reconstructing that schema blind would take many
  guessing writes for little recon value.
- **Cheapest way to finish a real submit later:** capture the exact `report`/draft JSON from ONE real
  browser submission (DevTools → Network) and replay it; then `…/submit {hasAcknowledged:true}`.
- Draft **deleted (204)** at the end; GET now 403 (gone). No artifact left in triage.

## Step 4 — E.2 file API: capability-URL model, id-guessing IDOR not viable

- **`GET /api/file/{attachmentId}` with NO signed param → 404** (same with and without our session).
  The API does **not** serve files by id+session. So you cannot fetch an attachment by guessing/enumerating its id.
- The attachment metadata (returned only in an **authorized** context — our own draft) carries a
  **capability-bearing pre-signed URL**: `linkId = file/{id}?signature=<url-encoded AWS params>`, where the
  params are **AWS SigV4** (`X-Amz-Algorithm=AWS4-HMAC-SHA256`), **STS temporary creds** (`ASIA…`
  access key + `X-Amz-Security-Token`), **`X-Amz-Expires=3600`** (1h), **`X-Amz-SignedHeaders=host`**,
  region **eu-west-1 / s3**. Object key format: **`private_bucket_<uuid>-<uuid>`**. The X-Amz params are
  wrapped in a single `signature=` query param → the `/api/file` endpoint **proxies S3** (bucket name never
  exposed to the client).
- **IDOR verdict (this layer):** mitigated. Files are gated behind unguessable, time-limited, capability
  URLs that you only obtain via an attachment-metadata response in a context you're authorized for. No
  signature forging was attempted (hard stop). **Open question → the cross-account test:** does the
  attachment-metadata endpoint hand a pre-signed URL for an attachment id you do NOT own? That needs the
  `foil` account + a non-owned id — and must avoid MSH5B19R — so it's deferred per the hard stops.

## Step 5/6 — Track F (AI render-back): the channel EXISTS in the researcher app but is GATED for us

- The researcher workspace exposes **AI on the draft itself**: `…/draft/{id}/ai/analyse`,
  `…/ai/analyse/availability`, `…/ai/review/latest`. So there *is* a researcher-visible AI render-back
  surface (unlike the pass-00 shell, which had none).
- But on our draft, **`GET …/ai/analyse/availability` and `GET …/ai/review/latest` → 403** (exists but
  forbidden for our fresh account). Could be account-gating (new account, `reputation:null`) or
  content-gating (empty/invalid draft). We could **not** re-test with content because filling the draft is
  blocked by the report-template schema (above). **Current answer: AI output is renderable to researchers in
  principle (the endpoints are in the researcher app), but is not accessible to our new account right now.**

## Bonus / notable

- `GET /api/researcher-profile/researcher` → **403** both before and after creating a draft (so it's not
  simply program-membership gated). A profile endpoint 403ing your *own* profile is odd — worth a closer look.
- `/api/core/public/programs` leaking the full program list (22, incl. other researchers' payload-named
  sandbox programs) unauthenticated is a mild info-exposure note.

## Status vs the ranked shots

- **File-API IDOR (E.2):** characterized — not viable by id-guessing; real question is cross-account
  metadata access (needs foil, deferred).
- **Metabase (E.1):** still unreached from the VM (separate host; our `app.pwn` cookie is host-locked; nginx
  403 before any login). Needs a Metabase-specific session. **Not started this push per instruction.**
- **AI injection (Track F):** render-back channel exists in the researcher app but is gated for our account.
