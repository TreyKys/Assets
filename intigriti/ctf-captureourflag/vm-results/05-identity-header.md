# Pass 05 — B.11: identity-header behavior (result: header is inert — cookie is authoritative)

## One-line result

**`X-Intigriti-Username` has no effect on routing, authorization, or response.** Across
three endpoints and four header variants (`treyky` / `treykyctfmain` / empty / absent),
every response was **byte-identical** (same status, length, and SHA-256). The header is
purely cosmetic (compliance attribution); the **session cookie is the sole identity**.

## Results

Each endpoint, GET, varying only `X-Intigriti-Username`:

### `/api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA`
| Header | Status | Len | SHA-256(12) |
|---|---|---|---|
| `treyky` | 200 | 2379 | `052b67fc72eb` |
| `treykyctfmain` | 200 | 2379 | `052b67fc72eb` |
| empty `""` | 200 | 2379 | `052b67fc72eb` |
| absent | 200 | 2379 | `052b67fc72eb` |

### `/api/core/researcher/submission/draft/pending-submission-slots`
All four → 200, len 1, SHA `5feceb66ffc8` (identical).

### `/api/user/user`
All four → 200, len 1894, SHA `9af2c415b46a` (identical).

## Interpretation

The `X-Intigriti-Username` header does **not** change identity, routing, or
attribution at the application layer — responses are driven entirely by the
`__Host-Intigriti.Web.Researcher` session cookie. Sending a different username (our
own `treykyctfmain`), an empty value, or omitting the header entirely yields the exact
same bytes.

Consequence: there is **no header-based identity-spoofing or routing attack surface**.
The header is a request-attribution convention for this engagement (and possibly
server-side logging), not an authorization input. This closes the "can we impersonate
via the attribution header" angle cleanly.

> Per the rule, no variant named a real other user — only our own values, empty, and
> absent were tested.

## Hard-stop status

Not triggered. Own endpoints, GET only, identical responses.
