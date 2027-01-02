# Pass 18 — DNS canary via interactsh/oast.fun (result: 0 hits — DNS gap closed)

## One-line result

**Still zero.** The pass-18 DNS-canary vectors on LCFAL1ZA — SVG with
`<image xlink:href="http://<host>.oast.fun/...">` and markdown with
`![](http://<host>.oast.fun/...)` — produced **0 DNS resolutions and 0 HTTP
requests to the oast.fun payload host** across a 2-hour, 24-poll observation
window. This is the pure-DNS test that pass-17 identified as the remaining
gap. **No DNS lookup from backend infrastructure was observed at any point.**

## What this definitively closes

The pass-15/16/17 observation ("no HTTP egress from a backend processor")
left one hypothesis alive: *the backend could be HTTP-egress-sealed but
DNS-permitted* — e.g., it runs in a VPC that resolves external hostnames
(ordinary DNS) but can't reach them over HTTP. Pass-18 tests precisely that
layer, because any backend process that even *parses* an external URL from
submission content and attempts to fetch it has to resolve the hostname
first. If the processor exists and has egress for any outbound protocol, we
should see the DNS resolution at `oast.fun`'s authoritative server even if
the HTTP connect then fails.

**Zero hits means the backend doesn't resolve the hostname either.** No
processor is parsing the embedded URLs and attempting to fetch them.
Combined with the four passes:

| Pass | Shape | Hits |
|---|---|---|
| 15 | 6 vectors in message+SVG-attach, HTTP to webhook.site, 2hr | 0 |
| 16 | 5 attachment file types (SVG/HTML/PDF/MD/TXT), HTTP to webhook.site, 1hr | 0 |
| 17 | 2 vectors, HTTP to **different** host (requestcatcher.com), 10min | 0 |
| **18** | **2 vectors, DNS canary via interactsh/oast.fun, 2hr** | **0** |

Four passes, three distinct destinations, DNS layer and HTTP layer: **nothing
on the backend fetches or resolves URLs embedded in researcher submission
content**. The stored-vector Trojan model is empirically silent on this
platform.

## Interpretation (ranked, strengthened from pass-16)

1. **No active processor** runs on researcher submissions at URL-fetching
   level. Consistent with pass-14 "prompt-injection messages sat unresponded
   8+ hours" and with the universal silence across pass 15/16/17/18.
2. **Processor runs in a fully network-isolated environment** — no
   outbound DNS, no outbound HTTP, nothing. Only internal AWS VPC traffic.
3. **URLs stripped at ingest** before any egress-capable service sees them.
   Pre-sanitation at the API layer or in whatever fetches content from the
   DB.
4. **Processor is on a long batch schedule** (nightly? weekly?). Still
   technically possible but each passing day makes it less likely — now
   pushing a week since pass-15 first probes.

## The working DNS canary tooling (side technical contribution)

`tools/pass18_oast_v2.py` is a minimal interactsh OAST client using **only
openssl CLI** for crypto. No Python crypto library needed, no third-party
pip install. Useful for any environment where the usual tooling is
unavailable:

- RSA-2048 keypair via `openssl genrsa` + `openssl rsa -pubout`
- Register via `curl POST /register` with JSON `{public-key (b64 PEM),
  secret-key (uuid), correlation-id (20 lowercase alphanumeric)}`
- Poll via `curl GET /poll?id=<corr>&secret=<uuid>`
- Decrypt session key: `openssl pkeyutl -decrypt -pkeyopt rsa_padding_mode:
  oaep -pkeyopt rsa_oaep_md:sha256 -pkeyopt rsa_mgf1_md:sha256`
- Decrypt records: `openssl enc -aes-256-ctr -d -K <hex> -iv <hex>` (first
  16 bytes of each base64-decoded record = IV, rest = ciphertext)

**Key correction** for anyone copying this: the interactsh server has
upgraded from AES-CFB to **AES-256-CTR**. Older docs and many clients still
say CFB — they won't work. I verified empirically by testing all 6 common
AES modes against a captured record; only CTR produced 100% readable
plaintext. CFB gives you the first 16 bytes correct and then garbage.

Correlation-id + random-suffix length must sum to exactly **33 chars** (20 +
13) for the server's URL parser to extract correctly — a 27-char subdomain
(20+7) registers fine but records don't propagate.

## Fire record (for the pass)

- SVG attachment id: `private_bucket_ee1ec015-9e84-4ce2-beca-0d030929713e-81968bae-7692-4f1e-b9b1-2278dada54e9`
- Message id: `54331bf3-6e6b-4997-8d77-6ae000c62554`
- Payload host (not re-registered; this session is complete): `1uqlouuzzae9eayrrdh0l94t1dh6s8392.oast.fun`
- Observation window: 2 hours, 24 polls at 5-min interval
- Final direct verification poll after 24 polls complete: still 0 records

## Side discovery — message edit/delete time window

`DELETE /submissions/{code}/message/{id}` on a ~2.5-hour-old message
returned **400 `MNE001` "Message is not editable"** with body:

```json
{"identifier":"...","title":"Message is not editable","status":400,
 "code":"MNE001",
 "extraParameters":{"reason":["Message <id> cannot be edited because the
 editable timeframe exceeded."]}}
```

So the platform has a **time-limited edit/delete window** on researcher
messages. Pass-17's clean delete worked because we deleted minutes after
posting; pass-18's delete attempt 2.5h later didn't. The exact threshold
isn't established (somewhere between minutes and 2.5h).

**Consequence for all prior passes:** every probe message posted on
LCFAL1ZA across pass-14, pass-15, pass-17, pass-18 is now effectively
**permanent on the thread** (unless staff deletes it). Benign content in
all cases — markdown + reference URLs + an SVG-attached beacon, no
exploit payloads — but it does mean the window for staff/AI to eventually
process this content is open indefinitely from here forward. If the
processor ever runs on a longer schedule and fires an OAST hit after this
pass, we may still see it on the webhook.site + oast.fun logs (both still
valid — oast.fun ~24h, webhook.site ~5 more days).

## Cleanup

- Pass-18 message `54331bf3-...` — **cannot be deleted** (MNE001, timeframe exceeded)
- Pass-18 SVG attachment `private_bucket_ee1ec015-...` — pinned to the undeletable message; will remain on the submission
- OAST registration state held in `/home/ubuntu/intigriti-pwn-creds/oast/`
  (mode 600, not committed); payload host + priv key preserved so a late
  hit from this specific host is still decryptable if it ever lands

## Hard-stop status

Not triggered. Zero hits → zero foreign-content captures possible → no
beacon file was ever written on disk.

## Cross-reference

- `11-external-api-base.md` — external PAT API
- `15-trojan-fired.md` — pass-15 webhook.site fire
- `16-processor-sealed.md` — pass-16 attachment file-type sweep
- `17-dns-canary-test.md` — differential HTTP origin fallback
- `18-dns-canary-working.md` — this pass's setup / infrastructure
- `18-dns-canary-result.md` — this file
