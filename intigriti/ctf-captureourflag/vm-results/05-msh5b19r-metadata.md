# Pass 05 — Track A: MSH5B19R metadata probes (result: locked down, no leak)

## One-line result

The target submission's metadata is **ownership-gated / method-restricted** — no
metadata leaked. `GET /routing` → **403** (we don't own it), `HEAD` → **405** (0 body
bytes), `OPTIONS` → **405**. Content hard-stop never triggered; no submission content
or originator identity was returned.

## Calls (metadata-only, 3 calls on the target)

| Probe | Request | Status | Body | Notes |
|---|---|---|---|---|
| A.1 | `GET /submissions/FLAGPROJECT-MSH5B19R/routing` | **403** | branded HTML (13,618 B) | ownership-gated — not a JSON routing object |
| A.2 | `HEAD /submissions/FLAGPROJECT-MSH5B19R` | **405** | **0 bytes** (verified) | HEAD not allowed on base submission path |
| A.3 | `OPTIONS /submissions/FLAGPROJECT-MSH5B19R` | **405** | branded HTML (13,758 B) | no `Allow` header exposed |

## Interpretation

- **Routing is ownership-gated.** Our own submission's `/routing` returns 200 with
  `{code, originator, view}` (pass-04 baseline). For MSH5B19R we get **403** — the
  server checks ownership on the routing endpoint and refuses. So routing is **not** a
  metadata side-channel around the ownership gate. Good (secure) behaviour, and a
  clean negative for us.
- **No originator leak.** The 403 body is the branded CloudFront/app error page, not a
  JSON object — so `originator.type` / `originator.programId` were **not** disclosed.
  Nothing about who filed MSH5B19R was revealed.
- **HEAD/OPTIONS on the base path → 405.** The base `/submissions/{code}` path is
  GET-only; HEAD and OPTIONS are method-rejected. The HEAD response correctly carried
  **zero body bytes** (the content hard-stop armed on any HEAD body; not triggered).
- The `ETag`/`Last-Modified` on these responses belong to the **static branded error
  pages** (`Last-Modified: Oct 2025`, same ETag `295c99…` for both 405s), **not** to
  the submission. No cache metadata about MSH5B19R itself leaked.

## Hard-stop status

**Not triggered.** No MSH5B19R content, no attachment keys, no other-researcher
identity in any response. All three responses were ownership/method rejections. The
metadata-probe path against the target is a dead end — the ownership gate holds even
for routing/HEAD/OPTIONS.
