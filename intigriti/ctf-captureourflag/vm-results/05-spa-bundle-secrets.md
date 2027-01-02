# Pass 05 — B.6: SPA bundle secret scan (result: no secrets, clean hygiene)

## One-line result

**No secrets found.** A redacting scan of the current first-party bundle
(`main-OOQFHB4C.js` 2.87 MB + `chunk-J2476YUF/P75GFBEA/AJTAH7KG.js` + `polyfills`)
matched **zero** secret-class patterns. Only minor hygiene items (a dozen
`console.log`, 2 `debugger`) and the expected set of third-party hosts.

> Method note: the fetch (public JS) and the scan were split; the scan runs **locally**
> and reports **counts + redacted fingerprints only** — no raw secret values are
> reproduced here or on disk. (There were none to redact anyway.)

## Bundle inventory

Current build (rebuilt since the sibling's `main-LHS5L4WZ.js` — now `main-OOQFHB4C.js`):

| File | Size |
|---|---|
| `main-OOQFHB4C.js` | 2,871,533 B |
| `chunk-J2476YUF.js` | 30,499 B |
| `polyfills-4TTSXVYO.js` | 36,092 B |
| `chunk-P75GFBEA.js` | 4,690 B |
| `chunk-AJTAH7KG.js` | 2,264 B |
| `root.html` (shell) | 211,922 B |

(Several `chunk-*.js` names in the HTML resolved to the 235 KB SPA catch-all, i.e.
stale/renamed references — skipped.)

## Secret-class patterns: NONE matched

Scanned for: AWS `AKIA…`, Stripe `sk_/pk_`, Slack `xox[baprs]-`, SendGrid `SG.…`,
PEM private-key headers, Google `AIza…`, JWTs (`eyJ…`), literal `Bearer <token>`, and
`api_key/secret/access_token/client_secret/password = "…"` assignments.

**Zero matches in any file.** No hardcoded credentials, tokens, or keys in the client
bundle.

## Hygiene (counts only)

| Pattern | Count | Where |
|---|---|---|
| `console.log(` | 12 | `main-OOQFHB4C.js` |
| `debugger` | 2 | `main-OOQFHB4C.js` |
| external URLs | 83 | main (76), chunk-J2476YUF (6), polyfills (1) |

The 2 `debugger` statements shipped to prod are a minor hygiene note (not a security
finding).

## External hosts referenced (hosts only — all expected)

```
app.posthog.com, eu.posthog.com, us.posthog.com, us.i.posthog.com, posthog.com
cdn-cookieyes.com, widget.intercom.io, sentry.io
dataplane.rum.eu-west-1.amazonaws.com
fontawesome.com, angular.dev, stenciljs.com, chat.stenciljs.com
apps.apple.com, play.google.com
github.com, www.linkedin.com, x.com, www.facebook.com, yandex.com
bugcrowd.com, hackerone.com, yeswehack.com, www.first.org, evilmartians.com, www.w3.org, w3ctech.com
```

Nothing unexpected: analytics (PostHog), consent (CookieYes), support (Intercom), error
tracking (Sentry — no DSN with a key was matched, only the domain), AWS RUM, icon/CDN,
framework docs, app-store links, and social/reference links (the bug-bounty-platform
domains are reference links, not integrations). No staging/dev host, no internal
hostname leaked.

## Hard-stop status

Not triggered. No secrets, no credentials, no internal infrastructure leak in the
public client bundle.
