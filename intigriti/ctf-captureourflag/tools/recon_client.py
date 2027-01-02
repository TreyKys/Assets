#!/usr/bin/env python3
"""Rate-limited, scope-locked GET client for the Intigriti CTF recon pass.

Hard-enforces (in code, not just by convention):
  - X-Intigriti-Username: treyky on every request
  - >=2s between requests
  - host must be exactly app.pwn.intigriti.rocks (refuses anything else)
  - GET only (no other verb is exposed)
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

HEADER_NAME = "X-Intigriti-Username"
HEADER_VALUE = "treyky"
ALLOWED_HOST = "app.pwn.intigriti.rocks"
MIN_INTERVAL = 2.0

HERE = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(HERE, "..", "vm-results", "00-requests.jsonl")

_state_path = os.path.join(HERE, ".last_request_ts")


def _wait():
    now = time.time()
    last = 0.0
    if os.path.exists(_state_path):
        try:
            last = float(open(_state_path).read().strip())
        except Exception:
            last = 0.0
    elapsed = now - last
    if elapsed < MIN_INTERVAL:
        time.sleep(MIN_INTERVAL - elapsed)
    with open(_state_path, "w") as f:
        f.write(str(time.time()))


def get(url, note="", timeout=20):
    parsed = urlparse(url)
    if parsed.hostname != ALLOWED_HOST:
        raise ValueError(
            f"REFUSING out-of-scope host: {parsed.hostname!r} "
            f"(allowed only: {ALLOWED_HOST})"
        )
    if parsed.scheme != "https":
        raise ValueError(f"REFUSING non-https scheme: {parsed.scheme!r}")

    _wait()

    req = urllib.request.Request(url, method="GET")
    req.add_header(HEADER_NAME, HEADER_VALUE)
    req.add_header("User-Agent", "intigriti-ctf-recon/treyky")

    status = None
    headers = {}
    body = b""
    final_url = url
    err = None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            status = resp.status
            headers = dict(resp.headers.items())
            final_url = resp.geturl()
    except urllib.error.HTTPError as e:
        status = e.code
        headers = dict(e.headers.items()) if e.headers else {}
        body = e.read() or b""
        final_url = e.url or url
    except Exception as e:
        err = str(e)

    entry = {
        "ts": time.time(),
        "url": url,
        "final_url": final_url,
        "status": status,
        "note": note,
        "request_headers_sent": {HEADER_NAME: HEADER_VALUE},
        "response_headers": headers,
        "body_len": len(body),
        "error": err,
    }
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")

    return {
        "status": status,
        "headers": headers,
        "body": body,
        "final_url": final_url,
        "error": err,
    }


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--note", default="")
    ap.add_argument("--save", default=None, help="path to save raw body bytes")
    args = ap.parse_args()

    r = get(args.url, note=args.note)
    print(f"status={r['status']} final_url={r['final_url']}", file=sys.stderr)
    if r["error"]:
        print(f"error={r['error']}", file=sys.stderr)
    for k, v in r["headers"].items():
        print(f"  {k}: {v}", file=sys.stderr)
    if args.save:
        os.makedirs(os.path.dirname(args.save) or ".", exist_ok=True)
        with open(args.save, "wb") as f:
            f.write(r["body"])
        print(f"[saved {len(r['body'])} bytes -> {args.save}]", file=sys.stderr)
    else:
        sys.stdout.buffer.write(r["body"])
