# Pass 18 — DNS canary: actually working this time (OAST client built, probe files ready)

## Status

**DNS-layer logging infrastructure is working end-to-end.** canarytokens.org's
API is captcha-gated (Cloudflare Turnstile), so I built an interactsh OAST
client from scratch using OpenSSL CLI for the crypto that would normally need
`cryptography`/`rsa` libs.

- **Register:** `POST https://oast.fun/register` with `{public-key, secret-key, correlation-id}`  →  200 "registration successful"
- **Payload host (this session):** `1uqlouuzzae9eayrrdh0l94t1dh6s8392.oast.fun`
- **Poll:** `GET /poll?id=<corr>&secret=<uuid>`  →  JSON with RSA-OAEP-SHA256-wrapped AES session key + base64 AES-encrypted records array
- **Decrypt:** RSA-OAEP via `openssl pkeyutl -decrypt -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256`; records via **`openssl enc -aes-256-ctr -d`** (NOT `-aes-256-cfb` as older interactsh docs say — the server upgraded to CTR mode)

End-to-end verified in smoke test: 7 fresh hits logged, decrypted cleanly,
full record structure visible including `protocol`, `q-type`, `raw-request`,
`raw-response`, `remote-address`, `timestamp`.

## Fire blocked — cookie expired

I built the two probe payloads (SVG attachment with `<image xlink:href="http://<host>/p18-svg">` and markdown message with `![](http://<host>/p18-md)`) and tried to POST them to LCFAL1ZA. The internal-API cookie session has expired (401 from `/api/user/user`). The PAT (external API) still works but has no message/attachment write endpoint on submissions.

**Need:** fresh `app.pwn.intigriti.rocks` cookie capture (same drill — drop VM tunnel, Chromebook to the dashboard, grab `__Host-Intigriti.Web.Researcher` + `__Host-Intigriti.CsrfToken.Researcher`, disconnect, paste).

## Ready to fire on cookie refresh

- Probe files staged in `/home/ubuntu/.claude/jobs/6bff3cd1/tmp/pass18_probe.svg` and `pass18_msg.txt`
- OAST session state in `/home/ubuntu/intigriti-pwn-creds/oast/state.json` (mode 600, not committed)
- OAST RSA keypair in same dir (mode 600, not committed)
- Fire script ready; poll script ready

## Side discoveries this pass

1. **canarytokens.org** has moved to a captcha-gated API (`POST /api/generate` + Cloudflare Turnstile). The classic programmatic flow won't work from CLI anymore.
2. **interactsh is on AES-256-CTR**, not CFB. Confirmed empirically by testing all 6 common AES modes against a captured record — only CTR gave 100% readable plaintext.
3. **OpenSSL CLI alone is sufficient** for both RSA-OAEP decrypt and AES-256-CTR decrypt. No Python crypto library needed — handy for environments where `pip install cryptography` is unavailable.
4. **Python urllib + openssl subprocess can interact weirdly** with DNS state (intermittent `gaierror` after openssl runs). Workaround: use curl via subprocess for the HTTP leg.

## Why this pass matters for the story

Pass-15/16/17 established "no HTTP egress observed to two different hosts over 3+ hours." The remaining uncertainty was "DNS-only egress untestable." Pass-18 closes that gap: once the fire lands, we'll know definitively whether the backend resolves external hostnames (DNS beacon fires but HTTP doesn't → egress-sealed but not DNS-sealed; neither fires → fully sealed or no processor; both fire → active processor we haven't accounted for).

## Cross-reference

- `11-external-api-base.md` — external PAT-API discovered
- `15-trojan-fired.md` — pass-15 message+SVG vectors (0 hits on webhook.site)
- `16-processor-sealed.md` — pass-16 attachment file-type sweep (0 hits)
- `17-dns-canary-test.md` — differential HTTP origin, requestcatcher.com (0 hits; DNS gap noted)
- `18-dns-canary-working.md` — this file
