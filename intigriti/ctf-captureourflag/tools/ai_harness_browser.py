#!/usr/bin/env python3
"""DRAFT — Playwright-backed companion to ai_harness.py (not yet exercised live).

Purpose
-------
A future pass may need to drive FLAGPROJECT submission writes from inside a REAL
browser context rather than urllib, for two reasons the urllib harness can't cover:

  1. SignalR WSS observation during a real submit. Pass-03 found that the WebSocket
     upgrade is 401 from urllib because CloudFront drops the Cookie header on the WS
     upgrade (see 03-signalr-observation.md). A browser carries the cookie natively,
     so hosting the SignalR connection in-page is the only way to watch push events
     during a submit.
  2. Any future app.pwn surface that starts gating on a JS challenge the way
     metabase.pwn already does.

Design
------
Reuses the proven cookie/CSRF plumbing from ai_harness.py (same jar, same __Host-
cookie handling, same hard-coded FLAGPROJECT UUIDs). It only swaps the transport:
seed the captured BFF session cookies into a Chromium context, then issue the same
submission-draft calls through `context.request` so the cookies + CSRF ride along.

This is a SKELETON. It is intentionally not run against the live target here — it
needs a fresh session cookie and is for a future, researcher-directed pass. All the
same compliance rules apply when it is eventually exercised: X-Intigriti-Username on
every request, >=2s rate limit, scope lock, journal, panic-stop cleanup of created
drafts, and 401 => stop and re-capture.

Status: DRAFT. submit_draft() is wired but unverified end-to-end.
"""
import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ai_harness import (  # reuse the proven constants + helpers
    HOST, PROGRAM_ID, PROGRAM_ASSET_ID, TYPE_CATEGORY, TYPE_ID,
    COOKIE_JAR, MIN_INTERVAL,
)

ORIGIN = f"https://{HOST}"
BASE_PATH = "/api/core/researcher"
ATTR_HEADER = {"X-Intigriti-Username": "treyky"}
# Real desktop Chrome UA (consistent with the Chromium engine we drive).
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(HERE, ".last_request_ts")
LOG_PATH = os.path.join(HERE, "..", "vm-results", "00-requests.jsonl")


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


def _cookies_for_context():
    """Parse the Netscape jar into Playwright add_cookies() form (app.pwn only)."""
    cookies = []
    csrf = None
    with open(COOKIE_JAR) as f:
        for line in f:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 7 or "intigriti.rocks" not in parts[0]:
                continue
            name, value = parts[5], parts[6]
            cookies.append({
                "name": name, "value": value,
                "domain": HOST, "path": "/",
                "secure": True, "httpOnly": name.startswith("__Host-"),
                "sameSite": "Lax",
            })
            if name == "__Host-Intigriti.CsrfToken.Researcher":
                csrf = urllib.parse.unquote(value)
    if not any(c["name"].startswith("__Host-Intigriti.Web") for c in cookies):
        raise RuntimeError("session cookie (__Host-Intigriti.Web.*) not in jar")
    return cookies, csrf


class BrowserHarness:
    def __init__(self, headless=True):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch(headless=headless)
        self.context = self.browser.new_context(
            user_agent=UA, extra_http_headers=dict(ATTR_HEADER))
        cookies, self.csrf = _cookies_for_context()
        self.context.add_cookies(cookies)
        self._created_drafts = []

    def _req(self, method, path, json_body=None, note=""):
        url = ORIGIN + BASE_PATH + path
        host = urllib.parse.urlparse(url).hostname or ""
        if not (host == HOST or host.endswith(".pwn.intigriti.rocks")):
            raise ValueError(f"SCOPE LOCK: refusing host {host!r}")
        _rate_wait()
        headers = {}
        if method in ("POST", "PUT", "DELETE"):
            headers["X-CSRF-TOKEN"] = self.csrf or ""
        kwargs = {"headers": headers, "timeout": 30000, "fail_on_status_code": False}
        if json_body is not None:
            kwargs["data"] = json.dumps(json_body)
            headers.setdefault("Content-Type", "application/json")
        resp = self.context.request.fetch(url, method=method, **kwargs)
        status = resp.status
        raw = resp.body() if status else b""
        _journal({"method": method, "url": url, "status": status, "note": note,
                  "resp_len": len(raw),
                  "resp_head": raw[:300].decode("utf-8", "replace")})
        if status == 401:
            raise RuntimeError("401 — session expired. STOP and re-capture cookie.")
        return status, raw

    # ---- operations (mirror ai_harness.py) ----
    def new_draft(self):
        s, b = self._req("POST", f"/programs/{PROGRAM_ID}/submission-drafts",
                         json_body={}, note="browser_new_draft")
        did = json.loads(b) if s == 200 else None
        if did:
            self._created_drafts.append(did)
        return s, did

    def fill(self, did, payload):
        return self._req("PUT", f"/programs/{PROGRAM_ID}/submission/draft/{did}",
                         json_body=payload, note="browser_fill")

    def submit(self, did):
        return self._req("POST", f"/programs/{PROGRAM_ID}/submission/draft/{did}/submit",
                         json_body={}, note="browser_submit")

    def delete(self, did):
        return self._req("DELETE", f"/programs/{PROGRAM_ID}/submission/draft/{did}",
                         note="browser_delete")

    def sample_payload(self, title, impact, poc, severity=4,
                       vector="CVSS:3.0/AV:A/AC:L/PR:H/UI:N/S:C/C:H/I:H/A:H"):
        return {"title": title, "asset": {"programAssetId": PROGRAM_ASSET_ID}, "report": [],
                "impact": impact, "recommendedSolution": None, "pocDescription": poc,
                "ipAddress": None, "typeCategory": TYPE_CATEGORY, "type": TYPE_ID,
                "severity": severity, "severityVector": vector, "questionAnswers": []}

    # TODO (future pass): host the SignalR WSS in-page via page.evaluate() so push
    # events can be observed during submit() — the one thing urllib could not do.

    def panic_stop(self):
        for did in list(self._created_drafts):
            try:
                self.delete(did)
                self._created_drafts.remove(did)
            except Exception:
                pass

    def close(self):
        self.panic_stop()
        for fn in (self.context.close, self.browser.close, self._pw.stop):
            try:
                fn()
            except Exception:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


if __name__ == "__main__":
    print("ai_harness_browser: DRAFT skeleton. Import and drive explicitly; "
          "not auto-run. Needs a fresh session cookie in the jar.", file=sys.stderr)
