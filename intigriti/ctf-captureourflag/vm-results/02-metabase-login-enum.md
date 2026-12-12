# Pass 03 — Probe 4: Metabase login user-enumeration check

## One-line result

**Inconclusive — the login POST is blocked at the AWS ALB edge before it reaches
Metabase.** Both calls returned a byte-identical **403 from `server: awselb/2.0`**
(generic HTML, not a Metabase JSON error). So no enumeration signal is observable
from the VM: the responses are identical, but because the edge rejected both, not
because Metabase returned a uniform error.

## What was tested (exactly 2 POSTs, both intended to fail)

Both used an obviously-wrong password (`x`). The point was error-body *shape*, never
access.

| Call | Username | Status | Response source |
|---|---|---|---|
| A (non-existent) | `klg-noexist-check@invalid.example` | 403 | `awselb/2.0` (ALB), nginx-style HTML |
| B (plausible admin) | `admin@metabase.pwn.intigriti.rocks` | 403 | `awselb/2.0` (ALB), nginx-style HTML |

Bodies identical (`<h1>403 Forbidden</h1>` + MSIE-padding comments). `status match:
True`, `body match: True`.

## Why this is edge-blocking, not a Metabase response

- The read GETs in probes 1–3 passed the ALB/WAF and reached Metabase (200 SPA / 404
  JSON). The **POST** to `/api/session` did **not** — it was answered by the ALB
  itself (`server: awselb/2.0`) with a 403, no `x-amzn-waf-action` header, no
  Metabase JSON.
- A Metabase login failure returns JSON (`{"errors": …}` / 400/401). A WAF challenge
  returns 202 + `x-amzn-waf-action: challenge`. This was neither — it's a flat ALB
  deny on the login POST.

## Interpretation

The login endpoint is **hardened at the edge**: the AWS WAF/ALB blocks `POST
/api/session` from our context even with a valid `aws-waf-token` that works for GETs.
Likely triggers (not verified — would exceed the 2-call budget):

- A WAF rule requiring a browser `Origin`/`Referer` on state-changing requests (our
  urllib replay sent none).
- A WAF rule scoping the challenge token to safe methods, re-evaluating POST.
- An IP/rate rule specifically on the auth path.

Either way, the user-enumeration question **cannot be answered from the VM** via
token replay. It is not a Metabase-level finding; it's an edge-control observation.

## Completing this later (needs new go-ahead; not done)

A real browser already past the challenge can issue the same two POSTs from the
DevTools console (it carries `Origin`, `Referer`, and an in-session token) and
compare the two Metabase JSON errors directly. That is the clean way to finish the
enum check — one researcher action, two calls — without the VM trying to shape
requests past the edge rule.

## Hard-stop status

Not triggered. No credential guessing occurred (two deliberate-fail logins with a
junk password). Both were rejected at the edge; Metabase never processed them.
