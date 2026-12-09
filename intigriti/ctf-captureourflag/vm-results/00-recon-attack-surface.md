# Intigriti "Capture Our Flag" — Recon Pass 00 — Technical Record

**Target:** `app.pwn.intigriti.rocks` (sole in-scope asset per VM-BRIEF-00-recon.md)
**Method:** GET-only, `X-Intigriti-Username: treyky` on every request, ≤1 req/2s.
**Result: BLOCKED AT RECON — no application content was reachable.** Every path tested
returned a byte-identical static 403 page. The JS-bundle analysis (1.3) and endpoint
probing (1.4) steps could not run because there is no app shell/bundle being served to
pull endpoints from.

Full request log: `vm-results/00-requests.jsonl` (7 requests, all compliant — header set,
≥2s spacing, `app.pwn.intigriti.rocks` only). Raw saved body: `vm-results/00-bundle/root.html`.

## 1.1 — Reachability + baseline

```
GET https://app.pwn.intigriti.rocks/
X-Intigriti-Username: treyky
→ HTTP/2 403
```

Response headers (trimmed to notable ones):

| Header | Value |
|---|---|
| `Content-Type` | `text/html` |
| `Content-Length` | `13618` (identical on every path tested) |
| `Server` | `Hidden` |
| `x-amz-server-side-encryption` | `AES256` |
| `X-Cache` | `Error from cloudfront` |
| `Via` | `1.1 <hash>.cloudfront.net (CloudFront)` |
| `strict-transport-security` | `max-age=63072000; includeSubDomains; preload` |
| `Cross-Origin-Opener-Policy` | `same-origin-allow-popups` |
| `Cache-Control` | `no-store, no-cache, must-revalidate, proxy-revalidate` |
| `ETag` | `"feb3cb8b3ebb48ed831b18e0526a6f7b"` (same on every path) |
| `Last-Modified` | `Mon, 06 Oct 2025 12:48:08 GMT` |

No redirect occurred (`final_url` == requested URL on every call) — this is a direct 403,
not an SSO bounce.

**Infrastructure:** CloudFront in front of what is very likely an S3 origin (the
`x-amz-server-side-encryption` and `X-Cache: Error from cloudfront` headers are classic
S3-behind-CloudFront signatures; `Server: Hidden` is intigriti's own origin masking, seen
consistently on their real platform too).

**TLS certificate** (passive — handshake only, no HTTP request sent, so not rate-limited
against the HTTP budget):
- Subject: `CN = *.pwn.intigriti.rocks`
- SAN: `DNS:*.pwn.intigriti.rocks, DNS:pwn.intigriti.rocks`
- Issuer: Amazon RSA 2048 S23
- Validity: 2026-11-17 → 2027-06-03

The cert is fresh and issued specifically for this subdomain — this is live, currently
provisioned infrastructure, not a stale/unconfigured placeholder. No unexpected extra
hostnames in the SAN list.

## 1.2 — Catch-all behavior (the actual finding)

Every single path tested — including a deliberately random, certainly-nonexistent path —
returned the **exact same 403 response**: same status, same `Content-Length: 13618`, same
`ETag`, same body.

| Path | Status | Bytes | ETag match |
|---|---|---|---|
| `/` | 403 | 13618 | baseline |
| `/robots.txt` | 403 | 13618 | ✓ identical |
| `/this-path-should-not-exist-9x7q2` | 403 | 13618 | ✓ identical |
| `/sitemap.xml` | 403 | 13618 | ✓ identical |
| `/favicon.ico` | 403 | 13618 | ✓ identical (note: binary favicon would never legitimately be `text/html`) |
| `/security.txt` | 403 | 13618 | ✓ identical |
| `/.well-known/security.txt` | 403 | 13618 | ✓ identical |

Also tested and ruled out: a standard browser `User-Agent` (Chrome/Win10 string) in place
of the recon client's own UA produced the byte-identical response — this is **not**
bot/UA-based filtering.

**The body itself is diagnostic.** It is not a generic CloudFront/S3 "Access Denied" XML
error — it's a fully-styled, branded intigriti page:

```html
<title>intigriti - ethical hacking and managed bug bounty platform</title>
...
<body>
  <div class="error-page-container">
    <div class="error-logo"></div>
    <h1>Forbidden</h1>
    <div class="text">You actually don't have access to this page.</div>
    <div class="action-container">
      <a href="./" class="btn btn-primary">Return to app</a>
    </div>
  </div>
</body>
```

The HTML has intigriti's real CSS reset, color tokens (`#4c59a8`), and Google Fonts link —
this is the **same deploy pipeline/template as the production platform**, just configured
(deliberately or as a precondition) to serve this one static "Forbidden" page for literally
every request right now. It contains **no `<script>` tags at all** — this is not the SPA
shell with a client bundle that failed to load; it's a standalone static error document.

## 1.3 / 1.4 — Bundle analysis & endpoint probing: not executable

Both steps depend on reaching real application content (a bundle to grep, or endpoints the
bundle reveals). Since every path returns the same static error document with no scripts,
there is nothing to extract. **No endpoint inventory, no submission data-model map, no
AI/LLM feature identification, and no auth/session model could be produced from this VM in
the current state of the target.**

## Working theory — why everything 403s

The error text ("You actually don't have access to this page") reads like the app's own
in-app permission-denied page, not CloudFront's default error template — meaning the
*application itself* is rendering this, or CloudFront has been pointed at a static
error-document fallback that happens to reuse the app's styling. Either way, access to the
real app is being gated **uniformly, independent of path**, which points to one of:

1. **A precondition on the main platform.** Many bug-bounty platforms only provision/open
   the target (IP allowlist, signed CloudFront cookie, or session token) after the
   researcher explicitly "starts" or "launches" the program from the real platform UI.
   That step happens on `app.intigriti.com`, which is out of scope for this VM to touch —
   **this needs to be checked/done by the researcher directly**, not from here.
2. **A required signed-cookie/header CloudFront check** (e.g. CloudFront signed cookies,
   or a Lambda@Edge/CloudFront Function gate) that nothing in a cold, cookie-less GET
   request can satisfy.
3. Less likely given the fresh, correctly-issued cert and polished branded error page: the
   environment is mid-provisioning/paused.

## Recommended next step (for the researcher, not this VM)

Visit the actual "Capture Our Flag" program page on the real platform and confirm the
target shows as **active/started** for this account, and check whether launching it sets
a cookie or requires a specific flow before `app.pwn.intigriti.rocks` serves real content.
Once that's confirmed, this recon pass can be re-run — the tooling (`tools/recon_client.py`)
is in place and ready to go (rate limit, header, and domain-scope lock are enforced in code).
