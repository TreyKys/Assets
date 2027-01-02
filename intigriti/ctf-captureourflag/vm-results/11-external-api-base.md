# Pass 11 STEP 1 — External researcher API base URL discovered

## One-line result

**Confirmed: `https://api.pwn.intigriti.rocks/external/researcher/v1`** is the
sandbox-mirror base URL for the Intigriti External Researcher API. The PAT
authenticates via `Authorization: Bearer <PAT>` on the first probe —
`GET /external/researcher/v1/programs` returned **200** with a JSON listing of
programs, `Content-Type: application/json; charset=utf-8`.

## Request / response

```
GET /external/researcher/v1/programs HTTP/1.1
Host: api.pwn.intigriti.rocks
Authorization: Bearer <64-hex>-1
User-Agent: Mozilla/5.0 …
Accept: application/json, */*
X-Intigriti-Username: treyky

-> 200 application/json; charset=utf-8  (first 4096 B read)
```

Body starts:
```json
{"maxCount":25,"records":[{"id":"1d59ec18-425b-4e9f-8f02-7df6e7519a95",
"handle":"mytestprogram123","name":"mytestprogram123","following":false,
"minBounty":{"value":5.0,"currency":"EUR"},
"maxBounty":{"value":55555.0,"currency":"EUR"},
"confidentialityLevel":{"id":2,"value":"Application"},
"status":{"id":3,"value":"Open"},
"type":{"id":1,"value":"Bug Bounty"},
"webLinks":{"detail":"https://app.pwn.intigriti.rocks/auth/dashboard?redirect=/programs/subsidiarycompanyintigritipentestjultwentysix/mytestprogram123",...
```

## What this unlocks

1. **Base URL for all subsequent STEP-2/STEP-3 probes:**
   `https://api.pwn.intigriti.rocks/external/researcher/v1`
2. **Pagination model:** `maxCount` + `records[]` pattern. Confirms the sibling's
   "25 programs across 3 pages" observation — the default page is 25 records.
3. **Programs the PAT can see go beyond Flag Project.** First visible record is
   `mytestprogram123` owned by a company handle
   `subsidiarycompanyintigritipentestjultwentysix`. The external API scope is
   **broader than the SPA UI per-program context** — a researcher's PAT reads
   across all programs on the sandbox platform.
4. **`webLinks.detail` points into the SPA at `app.pwn.intigriti.rocks/auth/
   dashboard?redirect=/programs/{company}/{program}`** — confirming the
   `{company}/{program}` handle-path routing scheme the sibling noted.
5. **PAT format `-1` suffix** preserved on the token (`<64-hex>-1`); successfully
   authenticates. Not storing the value in this writeup.

## Scope note

The request stayed within our standing scope lock (`*.pwn.intigriti.rocks`). No
prod call (`api.intigriti.com`) was needed because the sandbox mirror worked on
the first attempt — the "prod one-shot" fallback in the brief's STEP 1 path
remained unused.

## Hard-stop status

Not triggered. 200 JSON contains a program listing (public-ish metadata
expected for the API's documented purpose — researcher's own program catalog).
No submission content, no other-researcher personal data in the first 4 KB
read.

## Next (STEP 2)

Enumerate the 6 documented endpoints against this base URL plus the BETA
`/payouts` — committing per step.
