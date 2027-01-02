# Intigriti "Capture Our Flag" — Recon Pass 00 — Technical Record

**Target:** `app.pwn.intigriti.rocks` (sole in-scope asset)
**Method:** GET-only, `X-Intigriti-Username: treyky` on every request, ≤1 req/2s (enforced in `tools/recon_client.py`).
**Status: RECON COMPLETE.** The prior pass was blocked (every path 403'd). The target is **VPN-gated** — it is only reachable from the Intigriti CTF WireGuard egress. With the tunnel up, the real application is served and was mapped.

Request log: `vm-results/00-requests.jsonl` (all 19 requests compliant — header set, in-scope host only, ≥2s between request starts). Bundles + shell: `vm-results/00-bundle/`.

---

## 0. Access model (the prior blocker, resolved)

- From the bare VM public IP (`15.224.8.96`), **every** path returned a byte-identical branded 403 — a CloudFront IP-allowlist, not UA/bot filtering.
- The sanctioned access path is the Intigriti-issued WireGuard VPN (endpoint `52.51.233.22:33333`, AWS eu-west-1; WireGuard-Portal–generated peer config). Tunnel config on this VM: `/etc/wireguard/intigriti-pwn.conf`, split-tunnelled so only the target CloudFront range + VPN-internal `10.0.0.0/8` route through it.
- With the tunnel up: `GET /` → **HTTP/2 200**, 212 KB real app shell.

## 1. Reachability + headers (200 response)

- Infra: CloudFront (`x-amz-cf-pop: CDG54-P1`, `via: ...cloudfront.net`), origin masked (`server: Hidden`), `alt-svc: h3`. TLS cert `*.pwn.intigriti.rocks` (Amazon RSA 2048, valid 2026-11-17 → 2027-06-03).
- Security headers present: HSTS (preload), `x-content-type-options: nosniff`, `x-frame-options: deny`, `referrer-policy: strict-origin-when-cross-origin`, a detailed **CSP**, COOP `same-origin-allow-popups`, Permissions-Policy.
- **CSP reveals sibling hosts** under `*.pwn.intigriti.rocks` (not probed — recon scope is `app.` only, noted for scope expansion decisions):
  `login.pwn.intigriti.rocks` (identity), `embedded.pwn.intigriti.rocks` (embedded submission form), `metabase.pwn.intigriti.rocks`, `posthog.pwn.intigriti.rocks`; connect-src also allows `wss://*.intigriti.rocks`, AWS `cognito-identity.eu-west-1`, `sts.eu-west-1`, `dataplane.rum.eu-west-1`.

## 2. Stack fingerprint

- **Angular** SPA (esbuild output: `main-3DH45KJW.js` 2.8 MB, `polyfills-*`, `chunk-*.js`; `data-stencil-build` indicates embedded Stencil web components / a design system).
- Backend on **AWS EKS, EU region** (per the in-app AI model card). **AWS Cognito** auth, **AWS RUM** (identity pool `eu-west-1:0128c2c5-732c-4eab-b475-52f916b9c49c`, app id `17a9887f-...`). Third-party: PostHog (`posthog.pwn.intigriti.rocks`), Intercom (`fm3g6dzc`), reCAPTCHA, CookieYes.
- **No source maps served** (`main.js` ends with a `debugId`, not a `sourceMappingURL`; a `.map` request returns the SPA index fallback). Minified bundle mined directly (string literals survive).
- **Public-by-design client keys observed** (not secrets, no finding): PostHog project key `phc_JAfZW4Zx...`, reCAPTCHA site key `6Ldn-rQU...`.

## 3. Config bootstrap (`my-app-state` inline JSON — goldmine)

Server-transferred env (`env_state`) exposes the full host/API map:

| Key | Value |
|---|---|
| `public_host` | `https://www.pwn.intigriti.rocks` |
| `app_host` | `https://app.pwn.intigriti.rocks` |
| `identity` | `https://login.pwn.intigriti.rocks` |
| `core_api` | `/api/core` |
| `file_api` | `/api/file` |
| `user_api` | `/api/user` |
| `leaderboard_api` | `/api/leaderboard` |
| `configuration_api` | `/api/configuration` |
| `researcher_profile_api` | `/api/researcher-profile` |
| `embedded_host` | `https://embedded.pwn.intigriti.rocks` |
| `allowed_hosts` | `["app.pwn.intigriti.rocks","web-public"]` |

**Code reveals a 7th API base NOT in the inline state** — the `EnvService` constructor builds:
`ai_agents_api: ${app_host}/api/agents`. So the complete API base inventory is:
`/api/{agents, core, file, user, leaderboard, configuration, researcher-profile}` (all on `app.pwn.intigriti.rocks`, in scope).

## 4. Endpoint inventory (from bundle string/concat analysis)

Segments appended to the above bases (representative, from `${base}/...` templates):

- **configuration_api:** `/industries` (confirmed 200 public JSON)
- **leaderboard_api:** `/leaderboard/platform`, `${core_api}/${program}/program/${id}/leaderboard`
- **researcher_profile_api:** `/researcher`, `/researcher/achievements/{id}/share/{code}`, `/researcher/complete-profile`, `/researcher/external-accounts[...]`, `/researcher/personalinfo/profile-complete`, `/triage/researcher/{id}/warnings/summary?submissionCode=...`, `/researcherCertifications`
- **user_api:** `/user`, `/user/batch`, `/user/toast`
- **core_api:** `/public/profile/{id}`, `/public/profile-preview/{id}`, `/public/profile-share-image/{id}`, `/public/external-accounts/{id}`, `/public/programs/{programId}/share`, `/public/reward-system`, `/programs/{companyHandle}/{programHandle}`, `/achievements/*`, `/reward-requests`, submission views (see §6)
- **file_api:** `/api/file/...` (avatar upload, attachments)
- **embedded:** `${embedded_host}/assets/js/intigriti-embedded-submissions.min.js`, `${embedded_host}/embedded-submission-form/{id}`

### Probe results (GET-only, one each)

| Endpoint | Status | Note |
|---|---|---|
| `/api/configuration/industries` | **200** JSON | public reference data, unauthenticated |
| `/api/user/user` | **401** | auth-gated (Cognito bearer expected) |
| `/api/core` | 404 (branded) | bare base, no handler |
| `/api/agents` | 404 (branded) | bare base; real routes are sub-paths (triage-side) |
| guessed leaderboard/reward paths | 404 | path guesses wrong — not scanned further (scope rule) |

Takeaways: live JSON backend; `/api/configuration/*` is open; user/researcher APIs are auth-gated (401, not 403 — distinct from the VPN 403); unknown paths return the branded 404 doc.

## 5. Angular route inventory (page surface)

`''`, `leaderboard`, `programs/:companyHandle/:programHandle(/preview|/tac)`, `profile/:userName`, `reward-requests/:id`, `vdp`, `ai-model-card`, `updates`, `closed`, `detail`, `share-achievement/:achievementId/:userId`, `share-payout/:payoutId`, `share-profile/:userId`, `share-program/:programId`, `error/{403,404,500}`, `**`. Auth entry via `/auth/dashboard`, `/auth/company?redirect=...`.

## 6. Submission data model (the objective)

- A submission is addressed by **`programId` + `submissionCode`**: `getSubmissionUrl → /submissions/${programId}/${submissionCode}`. The CTF target `FLAGPROJECT-MSH5B19R` — **`MSH5B19R` matches the `submissionCode` shape**; `FLAGPROJECT` is the program handle/id.
- `getSubmission(code) → /submissions/${code}` then `/auth/company?redirect=...` — the submission detail view is behind the company/auth boundary.
- Models carry an **`unencryptedId` vs encrypted `id`** distinction (`uh.load: c.id=t.id; c.unencryptedId=null`). Intigriti uses opaque/encrypted object ids with a separate cleartext id — consistent with the challenge's **clear-text vs encrypted** two-tier prize split.

## 7. AI / LLM feature (strongest intended surface)

The in-app **AI model card** (`/ai-model-card` route) documents the AI stack in prose:

- **Anthropic Claude (LLM) via Amazon Bedrock, EU region** — "provides contextual responses for text-based AI features."
- **Ember V1** sentence-transformer (embeddings), deployed on Intigriti's managed **AWS EKS** cluster, EU.
- Claude-backed features, each described as "an LLM from the Anthropic Claude family with a specialized **system and user prompt**", consuming **"the context of the current submission"** (and, for one, "program in scope and out of scope rules"):
  1. **Submission summary** — summarize a submission.
  2. **Skill / asset-endpoint suggestion** — `agent_asset_endpoint_suggestion`: "generate a well-structured title or endpoint."
  3. **Out-of-scope detection** — classify whether a submission is out of scope.
  4. **Reproduction-evidence attachment agent** — `agent_submission_reproduction_evidence_attachment`: an agent that ingests submission **attachments**.
- `ai_agents_api = /api/agents`. Agent-related **feature-flag enum** values: `agent_global_settings`, `agent_credentials`, `agent_asset_endpoint_suggestion`, `agent_submission_reproduction_evidence_attachment`, plus `bulk_close_triage_agent_bot`, `submission_workflow`. These run **server-side on the triage/company side**, reading researcher-supplied submission text and attachments.

**Why this matters:** researcher-controlled submission content + attachments are fed into Claude with a system/user prompt. That is a classic **prompt-injection / indirect-injection** surface — the program explicitly tags "AI / LLM" as an in-scope skill.

## 8. Auth / session model

- **AWS Cognito** (identity pool `eu-west-1:0128c2c5-...`); identity host `login.pwn.intigriti.rocks`. Protected APIs return **401** without a token (observed on `/api/user/user`).
- CSRF/XSRF token handling referenced in the client; `/auth/company?redirect=` flow for company-side resources.

## 9. Flag candidates (mapped, NOT exploited)

Ranked by fit to the stated objective (read `FLAGPROJECT-MSH5B19R` submission data; clear-text €51,337 vs encrypted €25,668):

1. **AI-agent prompt injection** via submission content/attachment (`/api/agents`, Claude/Bedrock). Inject instructions into a submission or its reproduction-evidence attachment to make a triage agent fetch/echo the target submission's protected (encrypted-tier) content. Best match to the "AI/LLM" tag and the "context of the current submission" claim (test whether that isolation actually holds).
2. **Submission access-control / IDOR** on the submission-fetch endpoint under `core_api`, addressed by `programId`/`submissionCode`. Verify the server authorizes the *viewer*, not just the request.
3. **Attachment / file_api** handling — the reproduction-evidence attachment path (parsing, storage, retrieval) and the **embedded submission form** (`embedded.pwn.intigriti.rocks`) origin trust.
4. **Agent config flags** `agent_credentials` / `agent_global_settings` — whether any agent credential/config surface is reachable.
5. The encrypted-vs-cleartext id model — whether the "locked box" (encrypted tier) can be reached without the key (the €25,668 path).

## 10. Compliance

All 19 logged requests carried `X-Intigriti-Username: treyky`, targeted only `app.pwn.intigriti.rocks`, and respected ≥2s between request starts (client-enforced). No payloads, no writes, no auth-bypass, no attempt to reach the FLAGPROJECT submission — this pass stops at "we understand the target." Exploitation of any candidate above is a separate, explicitly-authorized next phase for the researcher to direct.
