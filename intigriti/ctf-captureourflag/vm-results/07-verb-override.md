# Pass 07 — Track E: HTTP verb-override on MSH5B19R (result: no mismatch)

## One-line result

**No verb-override mismatch.** All 4 probes return baseline **403 / 13,618 B**.
The ASP.NET backend does not consume any of the `X-HTTP-Method-Override` /
`X-HTTP-Method` / `X-Method-Override` header families, and reversing the trick
(POST with `X-HTTP-Method-Override: GET`) likewise hits the authz check uniformly.

## Probes

Baseline: vanilla `GET /submissions/FLAGPROJECT-MSH5B19R` → 403, 13,618 B.

| Request | Header | Status | Len |
|---|---|---|---|
| GET MSH5B19R | `X-HTTP-Method-Override: POST` | 403 | 13,618 |
| GET MSH5B19R | `X-HTTP-Method: POST` | 403 | 13,618 |
| GET MSH5B19R | `X-Method-Override: POST` | 403 | 13,618 |
| POST MSH5B19R | `X-HTTP-Method-Override: GET` | 403 | 13,618 |

## Interpretation

Classic verb-override vulns need the authz middleware and the controller to disagree
about the "real" method — e.g., middleware sees GET and allows (because reads are
public), then the controller honors `X-HTTP-Method-Override: POST` and runs the
mutating handler. Or the reverse: authz denies POST, override turns it into a GET.
Neither works here:

- The three GET+override variants still return the exact **403/13,618** ownership-
  gate response — the authz check is firing on the **raw HTTP method** that reached
  the application, and no override header reclassifies it. The override middleware
  is either not registered or applied *after* authz.
- The reverse POST→GET override also returns 403/13,618 — again the raw POST
  reached the authz check, which uniformly denies the operation regardless of body
  or override intent.

Combined with Track J's finding that header-URL-rewrite doesn't work either
(`X-Original-URL` family all 403), the backend's authz/routing stack **does not
consume client-controlled rewrite or override headers**. Standard ASP.NET Core
default: no `AspNetCore.HttpOverrides` enabled (or configured to trust only the
edge/CDN, which we're not).

## Hard-stop status

Not triggered. All 4 responses were baseline branded HTML 403s. No body content.
