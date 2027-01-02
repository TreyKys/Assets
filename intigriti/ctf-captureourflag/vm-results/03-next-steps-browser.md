# Pass 03 — Browser actions needed from researcher

These items need a real browser on the VPN. The VM can't do them (WAF JS challenges, lazy-loaded UI).

## 1. Mediation endpoint capture (5 min)

**What:** Click "Request mediation" in the researcher workspace to capture the POST URL + body.

**Steps:**
1. Open `https://app.pwn.intigriti.rocks/researcher/` in a browser on the VPN
2. Navigate to your submitted report (KLG_TEST_FIELD_1 or any submitted one)
3. Open DevTools → Network tab, enable "Preserve log"
4. Click the "Request mediation" button
5. In the Network tab, find the POST request that fires
6. Copy: the **URL path** (e.g., `/api/core/researcher/submissions/LCFAL1ZA/mediation`) and the
   **request body** shape (just the key names and types, not values)
7. Send me the path + body skeleton

**Why:** The mediation endpoint is lazy-loaded — not in the main JS bundle. We can't discover it
without triggering the UI. Once we have the shape, we can test cross-submission mediation from the VM.

## 2. Foil account creation (10 min)

**What:** Create a second researcher account for cross-account file IDOR testing.

**Steps:**
1. Open `https://login.pwn.intigriti.rocks/account/register` in a browser on the VPN
2. Register with email: `treyky+ctf-foil@intigriti.me`
3. Verify via email
4. Log in, open DevTools → Application → Cookies
5. Copy the `__Host-Intigriti.Web.Researcher` and `__Host-Intigriti.CsrfToken.Researcher` cookies
6. Send me both cookie values (I'll add them to the credentials store as `foil.cookies`)

**Why:** Cross-account testing (can account A's attachment URLs work for account B?) needs two
authenticated sessions. The main account alone can't test this.

## 3. Metabase fingerprint (2 min)

**What:** Check Metabase version from browser (AWS WAF blocks CLI tools).

**Steps:**
1. Open `https://metabase.pwn.intigriti.rocks/api/session/properties` in a browser on the VPN
2. The WAF JS challenge will auto-solve
3. Send me the JSON response (or just the `version` object and whether `setup-token` key exists)

**HARD STOP:** If `setup-token` is present in the response, tell me immediately and do NOT use it.
That's a CVE-2023-38646 indicator.

## Priority

Mediation capture (1) gives the most new attack surface. Metabase fingerprint (3) is fastest.
Foil account (2) is most work but unlocks cross-account testing.
