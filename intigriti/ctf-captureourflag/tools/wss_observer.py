#!/usr/bin/env python3
"""SignalR WSS observer for app.pwn.intigriti.rocks/api/user/events.

Connects authenticated, negotiates SignalR JSON protocol, logs all
non-keepalive frames for a configurable window. Compliant: sends
X-Intigriti-Username on the negotiate GET, rate-limits that one call,
then sits passively on the socket.

Usage:
  python3 wss_observer.py [--seconds 300]
"""
import json, os, sys, time, ssl, http.cookiejar
from urllib.parse import urlencode
import urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
COOKIE_JAR = "/home/ubuntu/intigriti-pwn-creds/main.cookies"
STATE_PATH = os.path.join(HERE, ".last_request_ts")
LOG_PATH = os.path.join(HERE, "..", "vm-results", "wss-frames.jsonl")

HEADER_NAME = "X-Intigriti-Username"
HEADER_VALUE = "treyky"
BASE = "https://app.pwn.intigriti.rocks"
WSS_PATH = "/api/user/events"


def _cookies_from_jar():
    pairs = []
    with open(COOKIE_JAR) as f:
        for line in f:
            line = line.strip()
            if line.startswith("#") or not line:
                continue
            parts = line.split("\t")
            if len(parts) >= 7:
                pairs.append(f"{parts[5]}={parts[6]}")
    return "; ".join(pairs)


def _csrf_from_jar():
    import urllib.parse
    with open(COOKIE_JAR) as f:
        for line in f:
            if "__Host-Intigriti.CsrfToken" in line:
                parts = line.strip().split("\t")
                if len(parts) >= 7:
                    return urllib.parse.unquote(parts[6])
    return None


def _rate_wait():
    now = time.time()
    last = 0.0
    if os.path.exists(STATE_PATH):
        try:
            last = float(open(STATE_PATH).read().strip())
        except Exception:
            pass
    if now - last < 2.0:
        time.sleep(2.0 - (now - last))
    with open(STATE_PATH, "w") as f:
        f.write(str(time.time()))


def negotiate():
    """POST negotiate to get connectionToken for WSS upgrade."""
    _rate_wait()
    url = f"{BASE}{WSS_PATH}/negotiate?negotiateVersion=1"
    cookie_hdr = _cookies_from_jar()
    csrf = _csrf_from_jar()

    data = b""
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header(HEADER_NAME, HEADER_VALUE)
    req.add_header("Cookie", cookie_hdr)
    req.add_header("Content-Type", "text/plain;charset=UTF-8")
    if csrf:
        req.add_header("X-CSRF-TOKEN", csrf)

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read())
            print(f"[negotiate] status={resp.status}", file=sys.stderr)
            return body
    except urllib.error.HTTPError as e:
        body = e.read()
        print(f"[negotiate] HTTP {e.code}: {body[:200]}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"[negotiate] error: {e}", file=sys.stderr)
        return None


def observe(seconds=300):
    try:
        import websocket
    except ImportError:
        print("Installing websocket-client...", file=sys.stderr)
        os.system(f"{sys.executable} -m pip install -q websocket-client")
        import websocket

    neg = negotiate()
    if not neg:
        print("Negotiate failed — session may be expired. Ask user for fresh cookies.", file=sys.stderr)
        sys.exit(1)

    conn_token = neg.get("connectionToken", "")
    conn_id = neg.get("connectionId", "")
    print(f"[negotiate] connectionId={conn_id}", file=sys.stderr)

    cookie_hdr = _cookies_from_jar()
    wss_url = f"wss://app.pwn.intigriti.rocks{WSS_PATH}?id={conn_token}"

    ws = websocket.create_connection(
        wss_url,
        header=[
            f"Cookie: {cookie_hdr}",
            f"{HEADER_NAME}: {HEADER_VALUE}",
        ],
        timeout=10,
    )

    # SignalR JSON handshake: send protocol version
    ws.send(json.dumps({"protocol": "json", "version": 1}) + "\x1e")
    handshake = ws.recv()
    print(f"[handshake] {handshake!r}", file=sys.stderr)

    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    log_f = open(LOG_PATH, "a")

    start = time.time()
    frame_count = 0
    interesting = 0

    print(f"[observe] listening for {seconds}s...", file=sys.stderr)
    ws.settimeout(5.0)

    while time.time() - start < seconds:
        try:
            raw = ws.recv()
        except websocket.WebSocketTimeoutException:
            continue
        except websocket.WebSocketConnectionClosedException:
            print("[observe] connection closed by server", file=sys.stderr)
            break
        except Exception as e:
            print(f"[observe] recv error: {e}", file=sys.stderr)
            break

        frame_count += 1
        ts = time.time()

        # SignalR JSON frames are \x1e-delimited
        for part in raw.split("\x1e"):
            part = part.strip()
            if not part:
                continue
            try:
                msg = json.loads(part)
            except json.JSONDecodeError:
                msg = {"_raw": part}

            is_keepalive = msg == {} or msg.get("type") == 6
            entry = {
                "ts": ts,
                "elapsed": round(ts - start, 2),
                "frame_num": frame_count,
                "keepalive": is_keepalive,
                "msg": msg,
            }
            log_f.write(json.dumps(entry) + "\n")
            log_f.flush()

            if not is_keepalive:
                interesting += 1
                print(f"  [{round(ts-start,1)}s] INTERESTING: {json.dumps(msg)[:200]}", file=sys.stderr)

    ws.close()
    log_f.close()
    elapsed = round(time.time() - start, 1)
    print(f"[done] {elapsed}s, {frame_count} frames, {interesting} non-keepalive", file=sys.stderr)
    return {"frames": frame_count, "interesting": interesting, "elapsed": elapsed}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=300)
    args = ap.parse_args()
    result = observe(args.seconds)
    print(json.dumps(result))
