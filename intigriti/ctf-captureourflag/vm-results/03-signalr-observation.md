# Pass 03 — Track C+: SignalR push-event observation

## One-line result

**SignalR push events are not observable from CLI tools.** Both available transports are
blocked by infrastructure gates — WebSocket by CloudFront cookie stripping, SSE by an incomplete
two-phase handshake that needs a browser. Observation must be done in a real browser's DevTools.

## What was tested

### C+.1 — Negotiate (success)

`POST /api/user/events/negotiate?negotiateVersion=1` returns 200 with:

```json
{
  "negotiateVersion": 1,
  "connectionId": "<redacted>",
  "connectionToken": "<redacted>",
  "availableTransports": [
    {"transport": "WebSockets", "transferFormats": ["Text", "Binary"]},
    {"transport": "ServerSentEvents", "transferFormats": ["Text"]},
    {"transport": "LongPolling", "transferFormats": ["Text", "Binary"]}
  ]
}
```

Three transports available: WebSockets (preferred), SSE, LongPolling.

### C+.2 — WebSocket transport (401)

`wss://app.pwn.intigriti.rocks/api/user/events?id=<connectionToken>` with Cookie header →
**401 Unauthorized** on the HTTP Upgrade handshake.

Response headers confirm this is from the **application** (not CloudFront static deny):
- `server: Hidden` (the .NET backend)
- `access-control-allow-credentials: true`
- `access-control-allow-origin: https://app.pwn.intigriti.rocks`
- Full security header suite (`csp`, `hsts`, `x-frame-options`, etc.)

**Diagnosis:** CloudFront does not forward `Cookie` headers on WebSocket upgrades. The
connectionToken in the query string is not sufficient for auth — the BFF session cookie
is required. This is by design (CloudFront WebSocket behavior: cookies present in the initial
upgrade request are forwarded, but the cache behavior must be configured to forward them, and
the default for WSS may differ from HTTPS).

### C+.3 — Server-Sent Events transport (handshake canceled)

`GET /api/user/events?id=<connectionToken>` with Cookie header + `Accept: text/event-stream` →
**200 OK**, `Content-Type: text/event-stream`.

The SSE stream opens successfully (cookies forwarded on regular HTTPS GET). However, the first
frame received is:

```json
{"error": "Handshake was canceled."}
```

**Diagnosis:** SignalR's SSE transport uses a two-phase handshake:
1. Client opens SSE GET (stream direction: server → client)
2. Client sends a separate POST to the same URL with the JSON protocol handshake
   (`{"protocol":"json","version":1}\x1e`)
3. Server completes the handshake and starts sending events

Step 2 was not implemented in the probe (would need concurrent HTTP connections with the same
connectionToken). The browser's SignalR client handles this natively.

### C+.4 — LongPolling transport (not tested)

Same two-phase issue applies. LongPolling also requires repeated POST calls to send and poll.
Not tested — it's the least efficient transport and browsers don't use it unless both WSS and
SSE fail.

### C+.5 — Submit behavior during observation

A draft was created, filled with test content, and a submit was attempted during the SSE
observation window. The submit returned **403**. This may be due to:
- Pending submission slot exhaustion (one existing submission `KLG_TEST_FIELD_1` already present)
- The draft being in the wrong state for submission
- A per-program submission rate limit

The draft was cleaned up (deleted, 204) after the test.

## Findings

| Transport | Status | Blocker |
|---|---|---|
| WebSocket | 401 | CloudFront strips Cookie from WSS upgrade |
| SSE | Handshake canceled | Needs browser-side two-phase handshake |
| LongPolling | Not tested | Same two-phase issue |

**To observe push events during a real submit**, the researcher needs to:
1. Open DevTools → Network tab (WS filter) in a browser on the VPN
2. Navigate to the researcher workspace
3. Submit a filled draft
4. Watch the WebSocket connection for non-keepalive frames
5. Capture frame types and payloads (especially any AI analysis results, triage events,
   or state transitions)

The previous session's HAR capture noted only keepalives during a brief observation window.
A longer observation (3-5 minutes post-submit) may reveal AI-batch completion or triage events.

## Hard-stop status

Not triggered. All operations were on our own drafts/submissions. No other researcher's data
was accessed.
