# Pass 07 — Track F: SignalR JoinGroup on MSH5B19R (result: blocked — WSS upgrade 401)

## One-line result

**Blocked at the transport.** Negotiate works (fresh `connectionId`), but the
WebSocket upgrade returns **401 from the backend** — CloudFront does not forward
the BFF session cookie on WS upgrades. Pass-03 established this. No JoinGroup
invocation could be sent from the VM. Not a researcher-reachable test from here;
needs a real browser session on the VPN.

## Evidence

```
[1] POST /api/user/events/negotiate?negotiateVersion=1   -> 200
    connectionId = 3mQnkJU0WXhUITg4dCIVyA

[2] WSS wss://app.pwn.intigriti.rocks/api/user/events?id=<token>
    (with Cookie: __Host-Intigriti.Web.Researcher=…)
    -> HTTP/1.1 401 Unauthorized
       server: Hidden
       access-control-allow-origin: https://app.pwn.intigriti.rocks
       x-cache: Error from cloudfront
       via: 1.1 … CloudFront
```

The 401 is from the **backend** (`server: Hidden` is the .NET app, and the CORS
headers echo `app.pwn` — so the backend did see the request), not from CloudFront's
static deny. The issue is that CloudFront's default WebSocket behavior **does not
forward cookies** on the initial upgrade HTTP request — so the backend sees the
upgrade without the BFF session cookie and denies it. Cookies would only forward on
WS in CloudFront if the cache behavior is configured with a cookie-forwarding
policy that explicitly lists them; it isn't.

## Can we invoke JoinGroup via SSE transport instead?

Pass-03 also tested the SSE transport (`ServerSentEvents`, which is a regular
long-lived HTTPS GET and does carry cookies). It connected but returned
`{"error":"Handshake was canceled."}` because SignalR SSE requires a **two-phase
handshake** (open SSE GET + concurrent POST with the protocol handshake) that
isn't trivially built from a single urllib client. Even if we built it, the
`invoke()` method would then need to be sent back via a separate POST — doable but
substantial engineering effort, and the Track F brief said "do it last" with a
"delicate" caveat. Deferred.

## Hard-stop status

Not triggered. Nothing was read; the connection never completed. The 401 body was
`transfer-encoding: chunked` with no body read (we errored out at the handshake).

## What actually tests this

A real browser session on the VPN. In DevTools Console on `app.pwn.intigriti.rocks`
after logging in, the SignalR client (`@microsoft/signalr`) already has the hub
connection open. Call `hubConnection.invoke("JoinGroup", "submission-FLAGPROJECT-
MSH5B19R")` (actual method name may vary — it's minified) and read the promise
resolution. That's one-line from the researcher's own session, authoritatively.

## Cross-reference

- Pass-03 `03-signalr-observation.md` — first established the 401 on WS upgrade.
- Pass-05 B.5 `05-signalr-own-groups.md` — confirmed connectionId is 16 random
  bytes (unguessable) and documented that live group-join can't be driven from the
  VM for this transport reason.
- This pass: re-confirmed the limitation unchanged (same 401, same `server:
  Hidden` from the backend).
