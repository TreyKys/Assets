# Pass 05 — B.9: CORS preflight probe (result: no CORS granted — secure)

## One-line result

**No cross-origin access is granted.** All four preflights from
`Origin: https://attacker.example` returned **204 with no CORS headers at all** — no
`Access-Control-Allow-Origin`, no `-Allow-Credentials`, no `-Allow-Methods`,
no `-Allow-Headers`. A browser would block any cross-origin read. No misconfiguration.

## Results

OPTIONS preflight, `Origin: https://attacker.example`,
`Access-Control-Request-Method: GET`, `Access-Control-Request-Headers: x-intigriti-username`:

| Endpoint | Status | ACAO | ACAC | ACAM | ACAH |
|---|---|---|---|---|---|
| `/api/user/user` | 204 | — | — | — | — |
| `/api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA` | 204 | — | — | — | — |
| `/api/core/researcher/submission/draft/pending-submission-slots` | 204 | — | — | — | — |
| `/api/core/public/programs` | 204 | — | — | — | — |

## Interpretation

The server answers the preflight with **204 and emits no `Access-Control-Allow-*`
headers**. Per the CORS model, absence of `Access-Control-Allow-Origin` means the
browser will **not** expose any cross-origin response to `attacker.example`. There is:

- **no `ACAO: *`** (so no wildcard exposure),
- **no reflected `ACAO: https://attacker.example`** (so no origin-reflection bug),
- **no `ACAC: true`** (so no credentialed cross-origin reads).

The checked endpoints include an authed read (`/submissions/{code}`), the slots
counter, the profile (`/user/user`), and a public endpoint (`/public/programs`) — none
grant cross-origin access. This is the secure default. No finding.

## Hard-stop status

Not triggered. OPTIONS preflights only, no data returned.
