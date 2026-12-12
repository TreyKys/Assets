#!/usr/bin/env python3
"""Single GET to metabase.pwn.intigriti.rocks/api/session/properties.

Reads the Metabase version string and checks for a leaked setup-token
(CVE-2023-38646 indicator). Uses a browser-like UA to pass the nginx
UA-based edge filter discovered in pass 02.

Compliance: X-Intigriti-Username header, 2s rate limit, scope-locked.
"""
import json, os, sys, time, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(HERE, ".last_request_ts")
LOG_PATH = os.path.join(HERE, "..", "vm-results", "00-requests.jsonl")

HEADER_NAME = "X-Intigriti-Username"
HEADER_VALUE = "treyky"
BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
TARGET = "https://metabase.pwn.intigriti.rocks/api/session/properties"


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


def probe():
    _rate_wait()

    req = urllib.request.Request(TARGET, method="GET")
    req.add_header(HEADER_NAME, HEADER_VALUE)
    req.add_header("User-Agent", BROWSER_UA)
    req.add_header("Accept", "application/json")

    status = None
    headers = {}
    body = b""
    err = None

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read()
            status = resp.status
            headers = dict(resp.headers.items())
    except urllib.error.HTTPError as e:
        status = e.code
        headers = dict(e.headers.items()) if e.headers else {}
        body = e.read() or b""
    except Exception as e:
        err = str(e)

    # Log the request
    entry = {
        "ts": time.time(),
        "url": TARGET,
        "status": status,
        "note": "metabase-version-probe",
        "request_headers_sent": {HEADER_NAME: HEADER_VALUE, "User-Agent": "browser-like"},
        "response_headers": headers,
        "body_len": len(body),
        "error": err,
    }
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")

    result = {"status": status, "error": err, "body_len": len(body)}

    if status == 200 and body:
        try:
            props = json.loads(body)
            result["version"] = props.get("version", {})
            result["setup_token_present"] = "setup-token" in props
            if "setup-token" in props:
                # HARD STOP: setup-token leaked = CVE-2023-38646 indicator
                result["HARD_STOP"] = True
                print("HARD STOP: setup-token present in /api/session/properties", file=sys.stderr)
                print("This is a CVE-2023-38646 indicator. Do NOT use it.", file=sys.stderr)
            # Extract only safe fields — no credentials, no tokens
            safe_keys = ["version", "engines", "has-user-setup", "enable-public-sharing",
                         "enable-embedding", "site-name", "custom-homepage"]
            result["safe_props"] = {k: props[k] for k in safe_keys if k in props}
        except json.JSONDecodeError:
            result["body_preview"] = body[:500].decode("utf-8", errors="replace")
    elif body:
        result["body_preview"] = body[:500].decode("utf-8", errors="replace")

    return result


if __name__ == "__main__":
    r = probe()
    print(json.dumps(r, indent=2))
