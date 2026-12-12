#!/usr/bin/env python3
"""Intigriti CTF researcher-workspace harness (pass 02).

Side-tooling that runs ON OUR VM against OUR authenticated researcher session,
calling sanctioned participant endpoints on the FLAGPROJECT program. Lets us
file/fill/attach/analyse/delete our own submission drafts methodically with full
journaling, instead of ad-hoc curl.

Guarantees baked in:
  - X-Intigriti-Username: treyky on every request (attribution; compliance).
  - >= 2.0s between requests (hard rate limit, shared across all ops).
  - Scope lock: refuses any host that is not *.pwn.intigriti.rocks.
  - Every request/response pair journaled with timestamps (journal path is OUTSIDE
    the git repo — it may contain our own data; only this code is committed).
  - Panic stop: delete() every draft this process created (atexit + explicit call).
  - No credentials hardcoded: session cookie + CSRF are read from the cookie jar at
    runtime. NEVER commit the jar or the journal.

Not an exploit. No injection payloads live here. It calls only our own drafts.
"""
import atexit
import datetime
import http.cookiejar
import json
import os
import sys
import time
import urllib.parse
import urllib.request

HOST = "app.pwn.intigriti.rocks"
BASE = f"https://{HOST}/api/core/researcher"
ATTR_HEADER = ("X-Intigriti-Username", "treyky")
UA = "intigriti-ctf-harness/treyky"
MIN_INTERVAL = 2.0

# FLAGPROJECT / Challenge O'clock, from vm-results/03-captured-flow-schema.md §3
PROGRAM_ID = "c0a9d33f-7857-4ba7-92c7-d9d32fd97063"
PROGRAM_ASSET_ID = "42366664-8ee7-444f-833f-c1a92eafa0a2"
TYPE_CATEGORY = "bbae482a-aba6-46df-8fce-112746856cdc"
TYPE_ID = "1af3c3bf-674f-4669-b933-56ffb70cad46"

CREDS_DIR = os.environ.get("CTF_CREDS_DIR", "/home/ubuntu/intigriti-pwn-creds")
COOKIE_JAR = os.environ.get("CTF_COOKIE_JAR", os.path.join(CREDS_DIR, "main.cookies"))
JOURNAL = os.environ.get("CTF_JOURNAL", os.path.join(CREDS_DIR, "harness-journal.jsonl"))

_last_ts = [0.0]


def _csrf_from_jar(path):
    """X-CSRF-TOKEN = URL-decoded __Host-Intigriti.CsrfToken.Researcher cookie value."""
    raw = None
    with open(path) as f:
        for line in f:
            if "__Host-Intigriti.CsrfToken.Researcher" in line and not line.startswith("#"):
                raw = line.rstrip("\n").split("\t")[-1]
    if raw is None:
        raise RuntimeError("CSRF cookie not found in jar")
    return urllib.parse.unquote(raw)


class Harness:
    def __init__(self, cookie_jar=COOKIE_JAR, journal=JOURNAL):
        # Build the Cookie header explicitly from the jar file. Python's
        # MozillaCookieJar silently drops __Host-/__Secure- prefixed cookies on
        # send (host-only matching quirk), which would strip our session + CSRF
        # cookies — so we assemble the header ourselves.
        self.cookie_header = self._load_cookie_header(cookie_jar)
        self.csrf = _csrf_from_jar(cookie_jar)
        self.journal = journal
        self.opener = urllib.request.build_opener()
        self._created_drafts = []
        atexit.register(self.panic_stop)

    @staticmethod
    def _load_cookie_header(path):
        pairs = []
        with open(path) as f:
            for line in f:
                line = line.rstrip("\n")
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t")
                if len(parts) >= 7 and "intigriti.rocks" in parts[0]:
                    pairs.append(f"{parts[5]}={parts[6]}")
        if not any(p.startswith("__Host-Intigriti.Web") for p in pairs):
            raise RuntimeError("session cookie (__Host-Intigriti.Web.*) not found in jar")
        return "; ".join(pairs)

    def _rate(self):
        dt = time.time() - _last_ts[0]
        if dt < MIN_INTERVAL:
            time.sleep(MIN_INTERVAL - dt)
        _last_ts[0] = time.time()

    def _log(self, entry):
        entry["ts"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        os.makedirs(os.path.dirname(self.journal), exist_ok=True)
        with open(self.journal, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def req(self, method, path, body=None, json_body=None, multipart=None, note=""):
        url = path if path.startswith("http") else BASE + path
        host = urllib.parse.urlparse(url).hostname or ""
        if not (host == HOST or host.endswith(".pwn.intigriti.rocks")):
            raise ValueError(f"SCOPE LOCK: refusing host {host!r}")
        self._rate()
        headers = {ATTR_HEADER[0]: ATTR_HEADER[1], "User-Agent": UA, "Cookie": self.cookie_header}
        data = None
        if method in ("POST", "PUT", "DELETE"):
            headers["X-CSRF-TOKEN"] = self.csrf
        if json_body is not None:
            data = json.dumps(json_body).encode()
            headers["Content-Type"] = "application/json"
        elif multipart is not None:
            boundary = "----ctfharness" + str(int(time.time() * 1000))
            fname, fbytes, ctype = multipart
            parts = [
                f"--{boundary}".encode(),
                f'Content-Disposition: form-data; name="file"; filename="{fname}"'.encode(),
                f"Content-Type: {ctype}".encode(), b"", fbytes, f"--{boundary}--".encode(), b"",
            ]
            data = b"\r\n".join(parts)
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        elif body is not None:
            data = body if isinstance(body, bytes) else body.encode()

        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        status, resp_body, err = None, b"", None
        try:
            with self.opener.open(req, timeout=30) as r:
                status, resp_body = r.status, r.read()
        except urllib.error.HTTPError as e:
            status, resp_body = e.code, (e.read() or b"")
        except Exception as e:
            err = str(e)
        self._log({"method": method, "url": url, "status": status, "note": note,
                   "req_body_len": len(data) if data else 0,
                   "resp_len": len(resp_body), "resp_head": resp_body[:300].decode("utf-8", "replace"),
                   "error": err})
        if status == 401:
            raise RuntimeError("401 — session expired. STOP and get a fresh capture.")
        return status, resp_body

    # ---- operations ----
    def new_draft(self):
        s, b = self.req("POST", f"/programs/{PROGRAM_ID}/submission-drafts", json_body={}, note="new_draft")
        did = json.loads(b) if s == 200 else None
        if did:
            self._created_drafts.append(did)
        return s, did

    def get_draft(self, did):
        return self.req("GET", f"/programs/{PROGRAM_ID}/submission/draft/{did}", note="get_draft")

    def fill(self, did, payload):
        return self.req("PUT", f"/programs/{PROGRAM_ID}/submission/draft/{did}", json_body=payload, note="fill")

    def attach(self, did, fname, fbytes, ctype="text/plain"):
        return self.req("POST", f"/programs/{PROGRAM_ID}/submission/draft/{did}/attachments",
                        multipart=(fname, fbytes, ctype), note="attach")

    def analyse(self, did):
        return self.req("POST", f"/programs/{PROGRAM_ID}/submission/draft/{did}/ai/analyse",
                        json_body={}, note="ai_analyse")

    def review_latest(self, did):
        return self.req("GET", f"/programs/{PROGRAM_ID}/submission/draft/{did}/ai/review/latest",
                        note="ai_review_latest")

    def oos(self, did):
        return self.req("GET", f"/programs/{PROGRAM_ID}/submission/draft/{did}/oos", note="oos")

    def delete(self, did):
        return self.req("DELETE", f"/programs/{PROGRAM_ID}/submission/draft/{did}", note="delete")

    def sample_valid_payload(self, title, impact, poc, severity=4,
                             vector="CVSS:3.0/AV:A/AC:L/PR:H/UI:N/S:C/C:H/I:H/A:H"):
        """A minimal valid-for-submit draft body per schema §3. Content is caller-supplied."""
        return {"title": title, "asset": {"programAssetId": PROGRAM_ASSET_ID}, "report": [],
                "impact": impact, "recommendedSolution": None, "pocDescription": poc,
                "ipAddress": None, "typeCategory": TYPE_CATEGORY, "type": TYPE_ID,
                "severity": severity, "severityVector": vector, "questionAnswers": []}

    def panic_stop(self):
        for did in list(self._created_drafts):
            try:
                self.delete(did)
                self._created_drafts.remove(did)
            except Exception:
                pass


if __name__ == "__main__":
    # No autonomous actions on import/run. Explicit subcommands only.
    print("ai_harness: import and drive explicitly; no auto-run. "
          f"BASE={BASE} program={PROGRAM_ID}", file=sys.stderr)
