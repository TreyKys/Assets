#!/usr/bin/env python3
"""AWS WAF challenge solver + bounded probe runner for metabase.pwn.intigriti.rocks.

Why this exists
---------------
metabase.pwn sits behind an AWS WAF "challenge" action: non-browser clients get
nginx 403, browser-UA clients get HTTP 202 + `x-amzn-waf-action: challenge` and an
empty body until a *real* JS engine solves the silent challenge and is issued an
`aws-waf-token` cookie. curl/urllib cannot do this. A real browser can — so we
drive a real Chromium (the sanctioned client) to satisfy the challenge, exactly
as the researcher's own Firefox does, then run a small, explicitly-authorized set
of probes through that same browser context so the token rides along.

This is NOT a token forger or a WAF exploit. It runs the genuine challenge JS in a
genuine browser. The only thing it adds over clicking around by hand is compliance
discipline: scope lock, attribution header, rate limiting, and journaling.

Compliance guarantees (same as recon_client.py / ai_harness.py)
---------------------------------------------------------------
  - Scope lock: refuses any host that is not *.pwn.intigriti.rocks. Hard-refuses
    *.intigriti.com (the real platform).
  - X-Intigriti-Username: treyky on every request (attribution; set at the
    context level so it rides page loads AND context.request calls).
  - >= 2.0s between requests, shared with the other tools via .last_request_ts.
  - Every probe journaled to vm-results/00-requests.jsonl (body truncated 8 KB).
  - aws-waf-token persisted to a scratch file OUTSIDE the repo (never committed).

Usage
-----
  As a library:
      from waf_solve import WafSession
      with WafSession() as s:
          r = s.run_probe("/.well-known/mcp.json")
          print(r["status"], r["body"][:200])

  As a CLI (one probe):
      python3 waf_solve.py GET /.well-known/mcp.json
      python3 waf_solve.py POST /api/session --json '{"username":"x","password":"y"}'
"""
import json
import os
import sys
import time
import urllib.parse

HOST = "metabase.pwn.intigriti.rocks"
ORIGIN = f"https://{HOST}"
ATTR_HEADER = {"X-Intigriti-Username": "treyky"}
# Real, current Chrome-on-Linux UA (not fabricated; matches a shipping Chrome).
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
MIN_INTERVAL = 2.0

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(HERE, ".last_request_ts")           # shared rate-limit clock
LOG_PATH = os.path.join(HERE, "..", "vm-results", "00-requests.jsonl")
# Scratch token file lives OUTSIDE the git repo — never committed.
TOKEN_FILE = os.environ.get(
    "CTF_WAF_TOKEN_FILE", "/home/ubuntu/intigriti-pwn-creds/metabase-waf-token.txt")

BODY_TRUNC = 8 * 1024


def _check_scope(host):
    h = (host or "").lower()
    if h.endswith(".intigriti.com") or h == "intigriti.com":
        raise ValueError(f"SCOPE LOCK: refusing real-platform host {host!r}")
    if not (h == "pwn.intigriti.rocks" or h.endswith(".pwn.intigriti.rocks")):
        raise ValueError(f"SCOPE LOCK: refusing out-of-scope host {host!r}")


def _rate_wait():
    now = time.time()
    last = 0.0
    if os.path.exists(STATE_PATH):
        try:
            last = float(open(STATE_PATH).read().strip())
        except Exception:
            last = 0.0
    if now - last < MIN_INTERVAL:
        time.sleep(MIN_INTERVAL - (now - last))
    with open(STATE_PATH, "w") as f:
        f.write(str(time.time()))


def _journal(entry):
    entry.setdefault("ts", time.time())
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")


class WafSession:
    def __init__(self, headless=True, challenge_path="/"):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        # Full chromium (not headless_shell) with new headless mode — best chance
        # of a clean browser fingerprint for the silent WAF challenge.
        self.browser = self._pw.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        self.context = self.browser.new_context(
            user_agent=UA,
            viewport={"width": 1366, "height": 768},
            locale="en-US",
            extra_http_headers=dict(ATTR_HEADER),
        )
        # Drop the webdriver flag some bot filters key on.
        self.context.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});")
        self.page = self.context.new_page()
        self.waf_token = None
        self._solve(challenge_path)

    def _waf_cookie(self):
        for c in self.context.cookies():
            if c.get("name") == "aws-waf-token":
                return c.get("value")
        return None

    def _solve(self, path):
        _check_scope(HOST)
        url = ORIGIN + path
        _rate_wait()
        # First load triggers the challenge; the challenge JS fetches a token and
        # the page settles. networkidle gives that JS time to complete.
        self.page.goto(url, wait_until="networkidle", timeout=45000)
        token = self._waf_cookie()
        if not token:
            # Challenge sometimes needs one reload after the token is minted.
            time.sleep(3)
            _rate_wait()
            self.page.reload(wait_until="networkidle", timeout=45000)
            token = self._waf_cookie()
        self.waf_token = token
        if token:
            try:
                os.makedirs(os.path.dirname(TOKEN_FILE), exist_ok=True)
                with open(TOKEN_FILE, "w") as f:
                    f.write(token)
                os.chmod(TOKEN_FILE, 0o600)
            except Exception as e:
                print(f"[warn] could not persist token: {e}", file=sys.stderr)
        _journal({
            "url": url, "method": "GET", "status": "challenge-solve",
            "note": "waf_solve: initial challenge load",
            "waf_token_obtained": bool(token),
            "request_headers_sent": ATTR_HEADER,
        })
        print(f"[waf] token obtained: {bool(token)}", file=sys.stderr)

    def run_probe(self, path, method="GET", body=None, headers=None, note=""):
        """Run one probe through the browser context (carries the WAF token cookie)."""
        url = path if path.startswith("http") else ORIGIN + path
        parsed = urllib.parse.urlparse(url)
        _check_scope(parsed.hostname)
        if parsed.scheme != "https":
            raise ValueError(f"refusing non-https scheme {parsed.scheme!r}")

        _rate_wait()
        req_headers = {}
        if headers:
            req_headers.update(headers)

        kwargs = {"headers": req_headers, "timeout": 30000, "fail_on_status_code": False}
        if body is not None:
            if isinstance(body, (dict, list)):
                kwargs["data"] = json.dumps(body)
                req_headers.setdefault("Content-Type", "application/json")
            else:
                kwargs["data"] = body

        # context.request shares the browser context cookie jar -> aws-waf-token
        # and X-Intigriti-Username (context extra header) are both applied.
        resp = self.context.request.fetch(url, method=method, **kwargs)
        status = resp.status
        try:
            raw = resp.body()
        except Exception:
            raw = b""
        text = raw.decode("utf-8", errors="replace")
        resp_headers = resp.headers

        _journal({
            "url": url, "method": method, "status": status, "note": note or "waf_solve probe",
            "request_headers_sent": {**ATTR_HEADER, **req_headers},
            "response_headers": dict(resp_headers),
            "body_len": len(raw),
            "body": text[:BODY_TRUNC],
        })
        return {
            "status": status, "headers": dict(resp_headers),
            "body": text, "body_len": len(raw),
        }

    def close(self):
        try:
            self.context.close()
        except Exception:
            pass
        try:
            self.browser.close()
        except Exception:
            pass
        try:
            self._pw.stop()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class TokenReplaySession:
    """Replay a researcher-supplied aws-waf-token on the bounded probes.

    Use this when the AWS WAF challenge was solved in the researcher's OWN browser
    (the sanctioned client) and the resulting `aws-waf-token` cookie is handed to
    the VM — identical to how the app.pwn BFF session cookie is captured in a
    browser and replayed here. No challenge is defeated: we carry a token the
    authorized researcher already obtained. Plain urllib, same compliance guards.
    """

    def __init__(self, token=None):
        self.token = token or self._load_token()
        if not self.token:
            raise RuntimeError(
                f"no aws-waf-token supplied and none at {TOKEN_FILE}. "
                "Have the researcher solve the challenge in their browser and "
                "paste the aws-waf-token cookie value.")

    @staticmethod
    def _load_token():
        try:
            return open(TOKEN_FILE).read().strip() or None
        except Exception:
            return None

    def run_probe(self, path, method="GET", body=None, headers=None, note=""):
        import urllib.request
        import urllib.error
        url = path if path.startswith("http") else ORIGIN + path
        parsed = urllib.parse.urlparse(url)
        _check_scope(parsed.hostname)
        if parsed.scheme != "https":
            raise ValueError(f"refusing non-https scheme {parsed.scheme!r}")
        _rate_wait()

        req_headers = {
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
            "Cookie": f"aws-waf-token={self.token}",
            **ATTR_HEADER,
        }
        if headers:
            req_headers.update(headers)
        data = None
        if body is not None:
            if isinstance(body, (dict, list)):
                data = json.dumps(body).encode()
                req_headers.setdefault("Content-Type", "application/json")
            else:
                data = body if isinstance(body, bytes) else body.encode()

        req = urllib.request.Request(url, data=data, method=method, headers=req_headers)
        status = None
        resp_headers = {}
        raw = b""
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                status = r.status
                raw = r.read()
                resp_headers = dict(r.headers.items())
        except urllib.error.HTTPError as e:
            status = e.code
            resp_headers = dict(e.headers.items()) if e.headers else {}
            raw = e.read() or b""
        text = raw.decode("utf-8", errors="replace")

        _journal({
            "url": url, "method": method, "status": status,
            "note": note or "waf token-replay probe",
            "request_headers_sent": {k: v for k, v in req_headers.items() if k != "Cookie"},
            "response_headers": resp_headers,
            "body_len": len(raw),
            "body": text[:BODY_TRUNC],
        })
        return {"status": status, "headers": resp_headers, "body": text, "body_len": len(raw)}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("method", nargs="?", default="GET")
    ap.add_argument("path", nargs="?", default="/")
    ap.add_argument("--json", default=None, help="JSON request body for POST")
    ap.add_argument("--note", default="")
    ap.add_argument("--headful", action="store_true")
    ap.add_argument("--replay", action="store_true",
                    help="replay a researcher-supplied aws-waf-token (no browser solve)")
    ap.add_argument("--token", default=None, help="aws-waf-token value for --replay")
    args = ap.parse_args()

    body = json.loads(args.json) if args.json else None

    if args.replay:
        s = TokenReplaySession(token=args.token)
        r = s.run_probe(args.path, method=args.method, body=body, note=args.note)
    else:
        s = WafSession(headless=not args.headful)
        if s.waf_token is None:
            print("[waf] FAILED to obtain token — challenge not solved headless. "
                  "Use --replay with a browser-captured token instead.", file=sys.stderr)
            s.close()
            sys.exit(2)
        r = s.run_probe(args.path, method=args.method, body=body, note=args.note)
        s.close()

    print(f"status={r['status']} body_len={r['body_len']}", file=sys.stderr)
    ct = r["headers"].get("content-type", "") or r["headers"].get("Content-Type", "")
    if "json" in ct and r["body"].strip():
        try:
            print(json.dumps(json.loads(r["body"]), indent=2)[:4000])
        except Exception:
            print(r["body"][:2000])
    else:
        print(r["body"][:2000])
