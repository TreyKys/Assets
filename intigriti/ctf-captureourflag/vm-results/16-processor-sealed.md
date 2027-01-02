# Pass 16 — Attachment-processor confirmation test (result: sealed / no outbound-egress processor)

## One-line result

**No beacon fired across 11 vectors in 3 hours.** Every file type the brief asked
about — SVG, HTML, PDF, Markdown, plain text — was accepted (200) on upload to
`POST /submissions/FLAGPROJECT-LCFAL1ZA/attachments`, and every embedded external
reference (SVG `<image>`, HTML `<img>`, PDF URI-action link, markdown `![](URL)`,
bare URL on a line) was silent. **`total requests: 0`** on the webhook.site
backchannel. Either no processor runs on our submission content at all, or it
runs in an egress-sealed sandbox, or external references are stripped before
anything with internet access sees them.

## Uploads

Each file was uploaded via `POST /api/core/researcher/submissions/FLAGPROJECT-
LCFAL1ZA/attachments` (the submission-direct multipart endpoint newly mapped in
pass 15), one at a time, 2 minutes apart. All returned **200** with a
`private_bucket_<uuid>-<uuid>` id — regardless of file type.

| File | Content-Type sent | Status | Notes |
|---|---|---|---|
| `p16_svg.svg` (342 B) | `image/svg+xml` | 200 | SVG with `<image href>` to webhook |
| `p16_html.html` (249 B) | `text/html` | 200 | raw HTML with `<img src>` to webhook |
| `p16_pdf.pdf` (1,750 B) | `application/pdf` | 200 | reportlab-generated PDF with URI-action hyperlink |
| `p16_md.md` (207 B) | `text/markdown` | 200 | markdown with `![](URL)` |
| `p16_txt.txt` (146 B) | `text/plain` | 200 | plain text containing just the webhook URL on one line |

**Upload-time accepts everything.** No content-type enforcement, no sanitization
visible in the response, no filename/MIME mismatch rejection. An attachment id
is returned for every file. The server treats attachments as opaque blobs at
upload-time.

## Observation window

| Pass | Vectors | Poll window | Beacons |
|---|---|---|---|
| 15 | 6 (message body L1 markdown img, L2a HTML img, L2b CSS link, L3a inline script+fetch, L3b AI instruction, L4 SVG attachment w/ embedded image+@import+script) | 24 polls × 5 min = 120 min | **0** |
| 16 | 5 (SVG, HTML, PDF, MD, TXT attachments) | 12 polls × 5 min = 60 min (post-upload, overlapping pass-15 window) | **0** |

**webhook.site cross-check:** final `GET /token/{TOKEN}/requests?sorting=newest`
returned `total: 0` — not a polling-logic bug on our side; the webhook never
received any request.

## Interpretation (ranked by likelihood)

1. **No active processor runs on researcher submissions** in the current
   state. Attachments are stored as opaque blobs; messages are stored as
   opaque text. Nothing automatically renders a preview, extracts URLs, OCRs
   PDFs, or feeds content to an AI pipeline that would make outbound
   requests. Consistent with the earlier observation that v1–v3 pass-14
   prompt-injection messages sat unresponded for 8+ hours.
2. **Processor runs in an egress-sealed sandbox.** A thumbnailer /
   sanitizer / AI service exists, it processes our content, but it can't
   reach `webhook.site` (network policy: deny-egress or allowlist to
   AWS/Anthropic/Bedrock only). The processor's work is invisible from
   outside its VPC.
3. **External references are stripped** by a sanitizer layer *before* any
   downstream service with egress sees the content. Our beacon URLs are
   replaced/removed so the processor never attempts to fetch them.
4. **Processor is scheduled, not event-driven.** The pipeline runs on a
   schedule we haven't aligned with (nightly batch, weekly, etc.). Would
   only show in a much longer observation window.
5. **Staff/triage did not view this submission** in the 3-hour window.
   (LCFAL1ZA is a test submission; no reason for staff to open it.)

## Side discoveries

- **`POST /submissions/{code}/attachments`** multipart upload works on a
  submitted-state submission (confirmed in pass 15; used here for all 5
  uploads). Adds a third live route to the pass-07 Track B
  `/submissions/{code}/*` family alongside `/collaborators` and `/cve`.
- **`DELETE /submissions/{code}/attachments/{id}`** returns 204 on
  researcher-owned attachments. Fourth live route. Clean cleanup confirmed
  — all 5 pass-16 attachments removed; no orphan artifacts left on
  LCFAL1ZA.

## What this closes

- The **"stored-vector Trojan" angle** (pass-15) across message body + SVG
  attachment: **does not fire** in 3 hours. The 6 pass-15 message/SVG
  vectors + 5 pass-16 attachment vectors are all silent.
- The **"attachment processor has outbound egress"** hypothesis: **no
  evidence**. If a processor exists at all, it's either sandboxed or
  strips external refs.
- The **"AI pipeline reads submission threads with tool-call access"**
  hypothesis for stage-1 recon: also silent. The L3b instruction block
  addressed to any AI reader with GET-request ability did not fire.

## What this doesn't close (noted; not pursued)

- A much longer observation window (24h+) could catch a scheduled batch.
- Staff-side rendering may have fetched URLs but been egress-sealed from
  webhook.site; we'd need an in-network / cloud-side callback (not viable
  from researcher position).
- An out-of-band trigger event (someone asks staff to look at LCFAL1ZA)
  would prove the staff-view-is-rendered-but-sealed hypothesis.

## Hard-stop status

Not triggered. Zero beacons means no foreign content / credentials / flag
string could possibly have been captured. The hits file was never created
(no hits to record).

## Cleanup housekeeping

- All 5 pass-16 attachments deleted (204 each) via `DELETE /submissions/
  {code}/attachments/{id}`.
- Pass-15 messages (`fb1be278-...` payload-text and `d84b84d2-...` SVG-attachment
  message) and pass-15 SVG attachment (`08984b12-...`) are **still live** on
  LCFAL1ZA — if you want them cleaned too, DELETE `/message/{id}` and
  `/attachments/{id}` on those. Left for now in case there's a *much*
  longer processing delay than the 3-hour window.
- Pass-15 throwaway draft (`00bd7a6d-...`) with its vestigial cross-draft
  attachment remains undeletable (403). Not critical.
- Webhook.site backchannel token still valid for ~6.9 days (7-day TTL from
  pass-15 setup). Held in `/home/ubuntu/intigriti-pwn-creds/
  webhook_token.txt`.
