# Pass 03 — Probes 2+3: Metabase public-sharing enumeration

## One-line result

**No anonymous list endpoint for public cards or dashboards.** Both return a real
Metabase JSON 404 (`"API endpoint does not exist."`) — not the SPA catch-all, not a
WAF challenge — so the token reached the Metabase API layer and Metabase itself has
no bulk-enumeration endpoint for anon. This is the secure-default behaviour.

## What was tested (2 GETs)

| Path | Status | Body |
|---|---|---|
| `GET /api/public/card` | 404 | `"API endpoint does not exist."` (30 B, Metabase JSON) |
| `GET /api/public/dashboard` | 404 | `"API endpoint does not exist."` (30 B, Metabase JSON) |

## Interpretation

- Metabase only exposes public content by **specific UUID**
  (`/api/public/card/:uuid`, `/api/public/dashboard/:uuid`) — there is deliberately
  **no** `GET /api/public/card` list-all route. The 404 confirms that: you cannot
  ask Metabase to enumerate every publicly-shared object.
- Reaching a *specific* public object would require a valid share UUID, which is not
  derivable by guessing (full v4 UUID) and is not enumerable via any list endpoint.
  There is therefore **no anonymous public-sharing enumeration primitive** here.
- Combined with session/properties (`engines = 0`, zero databases attached), even a
  known public card would resolve against no data source. The public-sharing angle
  is a dead end on this instance.

## Difference from the login probe

Note these GETs returned a clean Metabase **404 JSON** (token passed the ALB/WAF and
reached the app), whereas `POST /api/session` was blocked at the ALB with a 403 (see
`02-metabase-login-enum.md`). So the gate treats read GETs and the login POST
differently.

## Hard-stop status

Not triggered. No card/dashboard content was returned (both 404). No MSH5B19R or
other-researcher data was seen.
