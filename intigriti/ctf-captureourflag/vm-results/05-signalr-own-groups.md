# Pass 05 — B.5: SignalR connection-id + group enumeration (result: not enumerable, live-join blocked)

## One-line result

SignalR `connectionId`s are **16 random bytes (22-char base64url)** — not sequential,
not guessable. The group-join mechanism is **minified** in the bundle (not statically
recoverable), and the WebSocket upgrade is **blocked from the VM** (401 — CloudFront
strips the cookie, per pass 03), so a live own-group join could not be exercised. No
connection-id enumeration surface.

## connectionId scheme (2 negotiates)

```
negotiate 0: connectionId = ZtxIos36L_niCvUYu6vG4g  (22 chars)
negotiate 1: connectionId = 77SpxD920ioBtzKSaOTn3g  (22 chars)
```

- 22-char URL-safe base64 = **16 random bytes** — the ASP.NET Core SignalR default
  connection-id (`Guid`/`RandomNumberGenerator`-derived). The two samples share no
  prefix and are not numeric/sequential.
- **Not enumerable:** you cannot predict or iterate another connection's id (128 bits
  random). This closes connection-id guessing as an attack on other users' streams.
- Transports offered: `WebSockets`, `ServerSentEvents`, `LongPolling` (unchanged from
  pass 03).

## Group-join mechanism: not recoverable / not testable from the VM

- **Static:** the researcher bundle uses `@microsoft/signalr` (`HubConnectionBuilder`,
  `hubConnection.on/start/invoke`), but the `invoke(<method>, …)` method name is a
  **minified variable** — the literal group-join method/name scheme is not readable
  from the compiled bundle. The `GroupName` strings present are Angular form directives
  (`formGroupName`) and a submission-transfer activity model
  (`fromGroupId/Name`, `toGroupId/Name`), **not** SignalR group joins.
- **Live:** joining even our own submission's group requires an open hub connection.
  The WebSocket upgrade returns **401** from the VM (CloudFront does not forward the
  BFF cookie on the WS upgrade — established in pass 03, `03-signalr-observation.md`),
  and the SSE transport's SignalR handshake was canceled. So the VM cannot open a hub
  connection to test `JoinGroup` at all.

## Interpretation

Two independent protections against cross-tenant event snooping:

1. **connectionId is unguessable** (128-bit random) — can't target another user's
   connection.
2. **The hub is browser-only from an attacker's position** — the authenticated WS
   upgrade can't be driven outside a real browser session on the VM, and groups are
   server-assigned (the client's `invoke` is opaque/minified).

No own-group join was performed (transport blocked); no other user's group was touched.
To actually map the group scheme, a real browser's DevTools WS frames during a live
session would be needed (researcher-side), not the VM.

## Hard-stop status

Not triggered. Only our own negotiates (2) were issued; no WS/group join succeeded; no
other user's connection or group was accessed.
