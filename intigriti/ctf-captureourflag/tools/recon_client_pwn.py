#!/usr/bin/env python3
"""Rate-limited, scope-locked GET client for *.pwn.intigriti.rocks (Pass 01).

Same hard enforcement as recon_client.py, but the allowed host is any subdomain
of pwn.intigriti.rocks (the CTF environment), NOT just app. The real platform
(*.intigriti.com) is explicitly refused. Shares the 2s rate-limit state and the
request log with recon_client.py so overall pacing stays <=1 req/2s.
"""
import json, os, sys, time, urllib.error, urllib.request
from urllib.parse import urlparse

HEADER_NAME = "X-Intigriti-Username"
HEADER_VALUE = "treyky"
ALLOWED_SUFFIX = ".pwn.intigriti.rocks"
MIN_INTERVAL = 2.0

HERE = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(HERE, "..", "vm-results", "00-requests.jsonl")
_state_path = os.path.join(HERE, ".last_request_ts")  # shared with recon_client.py


def _check_host(host):
    if host is None:
        raise ValueError("REFUSING: no host")
    h = host.lower()
    if h.endswith(".intigriti.com") or h == "intigriti.com":
        raise ValueError(f"REFUSING real-platform host: {host!r}")
    if not (h == "pwn.intigriti.rocks" or h.endswith(ALLOWED_SUFFIX)):
        raise ValueError(f"REFUSING out-of-scope host: {host!r} (allowed: *{ALLOWED_SUFFIX})")


def _wait():
    now = time.time(); last = 0.0
    if os.path.exists(_state_path):
        try:
            last = float(open(_state_path).read().strip())
        except Exception:
            last = 0.0
    if now - last < MIN_INTERVAL:
        time.sleep(MIN_INTERVAL - (now - last))
    with open(_state_path, "w") as f:
        f.write(str(time.time()))


def get(url, note="", timeout=20, follow=True):
    parsed = urlparse(url)
    _check_host(parsed.hostname)
    if parsed.scheme != "https":
        raise ValueError(f"REFUSING non-https scheme: {parsed.scheme!r}")
    _wait()

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, method="GET")
    req.add_header(HEADER_NAME, HEADER_VALUE)
    req.add_header("User-Agent", "intigriti-ctf-recon/treyky")

    status = None; headers = {}; body = b""; final_url = url; err = None
    try:
        with opener.open(req, timeout=timeout) as resp:
            body = resp.read(); status = resp.status
            headers = dict(resp.headers.items()); final_url = resp.geturl()
    except urllib.error.HTTPError as e:
        status = e.code
        headers = dict(e.headers.items()) if e.headers else {}
        body = e.read() or b""; final_url = e.url or url
    except Exception as e:
        err = str(e)

    entry = {"ts": time.time(), "url": url, "final_url": final_url, "status": status,
             "note": note, "request_headers_sent": {HEADER_NAME: HEADER_VALUE},
             "response_headers": headers, "body_len": len(body), "error": err}
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")
    return {"status": status, "headers": headers, "body": body, "final_url": final_url, "error": err}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--note", default="")
    ap.add_argument("--save", default=None)
    ap.add_argument("--no-follow", action="store_true")
    args = ap.parse_args()
    r = get(args.url, note=args.note, follow=not args.no_follow)
    print(f"status={r['status']} final_url={r['final_url']}", file=sys.stderr)
    if r["error"]:
        print(f"error={r['error']}", file=sys.stderr)
    for k, v in r["headers"].items():
        print(f"  {k}: {v}", file=sys.stderr)
    if args.save:
        os.makedirs(os.path.dirname(args.save) or ".", exist_ok=True)
        open(args.save, "wb").write(r["body"])
        print(f"[saved {len(r['body'])} bytes -> {args.save}]", file=sys.stderr)
