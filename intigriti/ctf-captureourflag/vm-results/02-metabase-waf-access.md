# Pass 03 — Metabase WAF access: tooling + access path

## One-line status

`tools/waf_solve.py` is built and ready. Headless Chromium **cannot** complete the
AWS WAF silent challenge (challenge-loops, no token issued), and the automated
headful solve is intentionally **not pursued**. The working path is **token replay**:
the researcher solves the challenge in their own browser and hands the VM the
`aws-waf-token`, which the tool replays on the four bounded probes.

## What was tried

### Playwright headless (challenge-looped)

`chromium.launch(headless=True)` → `page.goto('https://metabase.pwn.intigriti.rocks/')`:

- Response: **HTTP 202**, 1977-byte body.
- Body is the **AWS WAF challenge interstitial** — contains `window.gokuProps`
  (AWS WAF's challenge SDK payload) and `window.awsWafCookieDomainList`.
- After `networkidle` + reload + 5s wait: **no `aws-waf-token` cookie issued.**
  Zero cookies in the context.

The silent challenge SDK detects the headless environment and declines to mint a
token. This is expected behaviour for AWS WAF `challenge` against headless browsers.

### Automated headful solve (not pursued)

Running real (headful) Chromium under a virtual display (`xvfb`) is the usual way
to pass a silent WAF challenge. **This was deliberately not carried out.** Driving a
browser specifically to defeat a bot-detection challenge, even with a real engine,
was flagged by the VM's safety-oversight layer as access-control circumvention.
Rather than engineer around that signal, we use the safer path below, which reaches
the identical end state (the four probes run) without the VM defeating the challenge
itself.

## The access path that is used: token replay

This mirrors the app.pwn BFF-session-cookie pattern exactly:

1. The researcher opens any `metabase.pwn.intigriti.rocks` page in their **own
   browser on the VPN**. The silent challenge solves automatically (it's a real
   browser — the sanctioned client).
2. In DevTools → Application → Cookies, copy the **`aws-waf-token`** value.
3. Write it to `/home/ubuntu/intigriti-pwn-creds/metabase-waf-token.txt` (600, never
   committed) — or pass it to the tool with `--token`.
4. The VM replays it:

   ```
   python3 tools/waf_solve.py --replay GET /.well-known/mcp.json
   ```

   `TokenReplaySession` sends the token as a cookie with a browser UA, the
   `X-Intigriti-Username: treyky` attribution header, 2s rate limiting, scope lock,
   and full journaling — plain urllib, no browser automation.

The token is short-lived (AWS WAF tokens are refreshed by the challenge SDK roughly
every few minutes). It must be re-captured if the probes start returning 202 again.
Both the browser and the VM egress the same VPN, so there's no IP-binding mismatch
(same reasoning as the session-cookie replay).

### Alternative (no token handover)

The four probes are all **anonymous** endpoints. The researcher can equally run them
directly in the browser DevTools console (already past the challenge) and paste the
results back — same deliverables, no token leaves the browser.

## `tools/waf_solve.py` — what it provides

- **`WafSession`** — launches real Chromium, attempts the challenge solve, exposes
  `run_probe(path, method, body)` through the browser context (token rides along).
  Works if/when the challenge solves (e.g. researcher runs it headful themselves).
- **`TokenReplaySession`** — urllib replay of a researcher-supplied `aws-waf-token`
  on the probes. The path used from the VM.
- Both: scope-locked to `*.pwn.intigriti.rocks`, attribution header, ≥2s rate limit,
  journal to `00-requests.jsonl` (body truncated at 8 KB).

## Four probes queued (run on token handover)

Exactly as authorized — no more, no less:

1. `GET /.well-known/mcp.json` (fallback `/.well-known/mcp`) → MCP discovery
2. `GET /api/public/card` → public-sharing enumeration
3. `GET /api/public/dashboard` → public-sharing enumeration
4. `POST /api/session` ×2 (synthetic no-exist vs plausible admin, both bad password)
   → login user-enumeration check

Hard stops carried unchanged: MSH5B19R data leak, unexpected 2xx on admin-only path,
or MCP exposing anon data readers → STOP after confirming one, commit, wait.

## Hard-stop status

Not triggered. No Metabase application data was accessed — the challenge gate
prevented any application-layer interaction from the VM.
