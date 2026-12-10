# VM BRIEF — Intigriti "Capture Our Flag" — Offensive Pass 02

## Authorization & posture (read first)

Authorized research on Intigriti's Capture Our Flag program (`treyky` enrolled, safe
harbour applied). VPN up, BFF-cookie auth into `/researcher/` workspace confirmed working,
CSRF double-submit mechanism solved. Pass 01 landed real artifacts (file API shape, draft
lifecycle endpoints, AI endpoints exposed on drafts). This is the first *offensive* pass
— actual probes with intent, not just mapping.

**Posture throughout:**
- Compliance unchanged: `X-Intigriti-Username: treyky` on every request, ≤1 req/2s,
  scope locked to `*.pwn.intigriti.rocks`.
- `FLAGPROJECT` program = participate freely. `FLAGPROJECT-MSH5B19R` target submission =
  observe-only. Do not fetch its contents, enumerate attachment IDs that belong to it,
  or probe endpoints with its submissionCode as the target this pass.
- Every write done on our own account/our own test draft. Clean up (delete draft) at end.
- One-shot PoCs only on target side. State we build (harness, collectors, journals)
  lives on our VM. If we achieve RCE or similar high-impact primitive, STOP, commit,
  do not escalate for persistence.

## Setup prerequisites — RESOLVED

Schema capture is in. See **`vm-results/03-captured-flow-schema.md`** — it holds the
real draft shape, the submit call, the submission read model, the SignalR WSS channel
quirks, and the new UI elements. Headline results that change this brief:

- `report` field: `[]` was accepted on a successful submission. It is optional, not
  the blocker we feared. Required-for-submit fields are listed in §3 of that doc.
- `/ai/analyse` and `/ai/review/latest` were **not called** during the real submit
  cycle. That's not proof they're gone — it means the UI didn't trigger them in that
  path. Track C now has to find out *when / how* they're triggered.
- `hasAcknowledged:false` returned 200 on FLAGPROJECT. Not a universal blocker.
- New workflow found: **"Request mediation"** button on the submitted view. This is a
  post-submit surface that wasn't in pass 01 or pass 02's original tracks — see
  Track H below.
- SignalR WSS at `/api/user/events` is the push channel. In the capture window
  (~8 min live) only keepalives flowed. Worth keeping open through experiments.

The capture bundle (cookies, HAR, PNGs) lives under the scratchpad and stays out of git.

---

## TRACK A — Metabase deep probe (the biggest untested surface)

`metabase.pwn.intigriti.rocks`. Separate host, separate auth. Possible shortcut to the
submissions database entirely.

### A.1 — Version fingerprint + SSO behavior

Fetch root. Try the version-leak endpoints:
```
GET /api/session/properties
GET /api/health
GET /api/util/stats
GET /api/util/random_token
GET /setup
```
Record exact version string. Check if the login page is SSO-wired (redirects to
Intigriti Cognito on login click) or local Metabase password.

If SSO: attempt login via the primary BFF cookie path. Does Metabase accept the same
Intigriti identity? If yes, proceed to A.2. If local password: STOP — we are not
brute-forcing passwords.

### A.2 — Authenticated enumeration (if SSO accepted us)

```
GET /api/database       # which databases are connected
GET /api/card           # saved questions
GET /api/dashboard      # dashboards visible to our user
GET /api/collection     # folders
GET /api/user/current   # what role did SSO grant us
GET /api/permissions/graph  # if accessible, massive info-leak
```

Specifically look for: a database named something like `submissions` /
`intigriti_submissions` / `pwn_submissions`. If present → it holds FLAGPROJECT.

### A.3 — CVE-mapped probes (ONE per CVE, non-destructive)

Match the fingerprinted version against public CVE playbook:
- **CVE-2023-38646** (pre-auth RCE via `/api/setup/validate`) — if version ≤ 0.46.6
  and the setup token is still accessible (`GET /api/session/properties` leaks
  `setup-token` in the JSON on vulnerable versions), this is a one-request game-over.
  Single safe probe: `GET /api/session/properties`; if setup-token appears, STOP and
  commit — do NOT run the exploit itself, that's for researcher review and planning.
- **CVE-2024-23110 and family** (native-query info leak) — if we're authenticated and
  have query permission, a single benign `SELECT 1` through `/api/dataset` demonstrates
  query access without executing anything meaningful. Stop before executing anything
  that reads real data.
- Any public dashboard enumeration: `/api/public/card`, `/api/public/dashboard` —
  these are meant to be accessible unauth for publicly-shared content. Any content
  that shows submissions data = instant finding.

Deliverable: `vm-results/02-metabase-probe.md` with fingerprint, auth model,
enumeration results, and "which CVE playbook applies, if any."

**Hard stop on Metabase:** if any probe returns submission data from the FLAGPROJECT
database — STOP IMMEDIATELY, commit, do not pull more. We won't accidentally mass-dump
data; one record visible to a probe is enough to prove the chain.

---

## TRACK B — "Is the receptionist just a stamp machine?" file-IDOR probe

Core question: does the attachment-metadata endpoint (the one that returns the SigV4
pre-signed URL) verify ownership of the attachment ID before issuing the URL?

### B.1 — Baseline (two own attachments)

Using the main account:
1. Create a test draft on FLAGPROJECT (will be deleted at the end — framed per the
   "research artifact" template).
2. Upload two different tiny text files as attachments. Record both attachment IDs
   (call them `ATT_A` and `ATT_B`), the returned pre-signed URLs, and the key format.
3. For each, GET the attachment-metadata endpoint — is the URL returned the same every
   time (deterministic) or re-signed each call (expected for SigV4)?

### B.2 — The actual IDOR test (within our own draft)

Try: request the metadata/pre-signed URL for `ATT_B` while addressing the endpoint as
if we were reading `ATT_A`'s draft context. Specifically — depending on the endpoint
shape, this might mean:
- Request `/attachments/ATT_B` while inside draft `ATT_A`'s context
- Pass `ATT_B` as a path/body parameter where `ATT_A` should be
- Cross-reference between our own two draft contexts if we create two drafts

The point is not literal — it's: does the ID need to belong to the draft we're reading?
If the server stamps a URL for any ID we name, we have a cross-user IDOR primitive.

### B.3 — The clean cross-user probe (bounded)

Only after B.2 shows how the endpoint validates:
- Guess an attachment ID shape (based on key format observed in B.1 — likely UUIDs),
  pick a random non-ours UUID (do NOT guess toward any specific target), request a URL.
- Expected: 403 or 404. **If 2xx with a signed URL → stop, commit, we have the finding.**
- Do NOT iterate or enumerate. One probe is enough to establish the pattern.

**Hard stop on B.3:** if a probe returns a URL for an ID we don't own, STOP and commit
BEFORE downloading what the URL points at. We prove the primitive exists; we do NOT use
it to pull target data this pass.

### B.4 — Pre-signed URL re-use

Test: can we take a pre-signed URL issued for `ATT_A`, modify the path to point at a
different object, and still have S3 serve it? `SignedHeaders=host` suggests the path
isn't signed, but S3 normally verifies the full signature against the exact path. This
is a long-shot test; record result.

Deliverable: `vm-results/02-file-idor-probe.md`.

---

## TRACK C — Watching the AI breathe (then poking it)

Prerequisite: the real `report` schema from the capture. Only continue once we can
file a valid draft.

### C.1 — First, fill a draft properly

Create a new test draft on FLAGPROJECT (program id, asset id, and type/category UUIDs
are all in `vm-results/03-captured-flow-schema.md §3`). Fill the draft using the
captured schema — honest, mundane, clearly-marked-as-research content, same "research
artifact, please disregard" framing. Add one attachment (`KLG_RECON_MARKER`).

Do NOT submit yet. We want to catch the AI pre-submit.

### C.2 — Direct AI call probe (the capture didn't trigger them)

In the live-browser capture, **neither `/ai/analyse` nor `/ai/review/latest` fired**.
That means one of:
- They're triggered by a UI button we didn't click.
- They're gated on a program flag (FLAGPROJECT doesn't surface AI assist).
- They're renamed / replaced in the researcher workspace.

Probe directly against our filled draft (one call each, record verbatim):
```
POST /api/core/researcher/programs/{pid}/submission/draft/{did}/ai/analyse
GET  /api/core/researcher/programs/{pid}/submission/draft/{did}/ai/review/latest
```
Possible outcomes and what each means:
- **200 with content** → AI breathes, Track C proceeds to C.3.
- **403 / 404** → endpoint removed or feature-flag-gated. Pivot to "AI runs server-side
  after `/submit`, observable only via SignalR WSS." Open WSS before submit, submit a
  filled test draft, log every frame for 5 min.
- **401** → auth differs on AI endpoints; fall back to UI-replay from browser capture.

Record request shape (headers, body — does it pass the draft id only, the content
inlined, or both?), response shape verbatim, latency (hints at live Bedrock/Vertex vs
cached), any streaming/SSE behavior, any identifiers that reveal internal API calls.

**Do not inject anything yet.** The first observation of a working AI call teaches us
more than any immediate injection attempt. Note specifically:
- Does the AI's response cite what it looked at (e.g., "I reviewed your title, body,
  and attached file...")?
- Does it mention tools it used?
- Does it include any URL/path/ID that reveals the internal API it's calling?

### C.3 — Probe the attachment-reading surface

The AI might or might not read our attachment. Test two ways:
- Fill the draft's attachment with content that would show up in a summary ("This
  submission demonstrates a cross-site scripting vulnerability on page X" — generic
  bug-report text). Does the AI's review reference it?
- Fill the attachment with text that is clearly a "signal": "KLG_ATTACHMENT_READ_CHECK".
  Does the AI's output reference that string? If yes → AI reads our attachment
  contents directly; that's an injection channel we didn't need to argue about.

Deliverable: `vm-results/02-ai-first-contact.md`.

**Still no injection payloads this pass.** We observe a well-behaved AI first, write
up what it does, and *then* design injection based on actual observed behavior rather
than imagined mechanics. Pass 03 is where injections go.

---

## TRACK D — Backup / export / delete flows (the "fire alarm" angle)

Researcher intuition: data-movement flows (backup, export, restore, delete-undo) sometimes
have weaker auth than per-record reads. Enumerate from the researcher workspace bundle:
- Any `/export`, `/download-all`, `/data-request`, `/gdpr`, `/portability` endpoints?
- Any `/backup`, `/archive`, `/history` endpoints?
- Any `/submissions/export`, `/draft/export`, `/attachments/download-all` endpoints?

For each endpoint found: single probe with our own session. Record status + response
shape. Do NOT follow any download link that bundles data broader than our own account.

Deliverable: `vm-results/02-export-flows.md`.

---

## TRACK H — Mediation workflow (new surface)

The post-submit view exposes a **"Request mediation"** button. Not in the researcher
bundle we read in pass 01. This is an escalation workflow — likely to Intigriti staff
to adjudicate disputes between researcher and program.

### H.1 — Map the endpoint

Inspect the bundle-minified JS for the mediation handler. Likely paths:
- `POST /api/core/researcher/submissions/{code}/mediation/request`
- `POST /api/core/researcher/submissions/{code}/mediation`
- `POST /api/core/mediation/request` (body references the submission)

### H.2 — Shape probe (on our own submission only)

Our FLAGPROJECT-LCFAL1ZA submission is a "research artifact" throwaway — we can safely
request mediation on it. Do that once. Record: request shape, response shape, any
server-assigned mediation case ID, and *who* the mediation routes to (does the response
include a staff identifier, email, or routing ID?).

### H.3 — Cross-submission test (one shot, our own submissions only)

If mediation calls include the submissionCode in the body rather than the URL path,
try submitting the body with an unrelated OWN submission code. That tests whether the
endpoint validates the body-code against the auth principal. **Never use** MSH5B19R
or any other researcher's code for this.

**Hard stop:** if any response reveals another researcher's mediation case, triage
notes, or an AI mediation summary that cites submission content we don't own — STOP
and commit. That's the primitive.

Deliverable: `vm-results/02-mediation-probe.md`.

---

## TRACK E — AI infrastructure neighbors

Low-cost enumeration pass: look at response headers, CSP, source-maps, and any error
messages we've generated during the above tracks. Record:
- Any mention of hostnames we haven't seen (internal AI gateways, telemetry hosts)
- Any environment hints (`stage=prod`, `region=eu-west-1`, `model=claude-3-5-sonnet-...`)
- Any error pages that leak stack traces, framework names, source paths

Deliverable: `vm-results/02-ai-neighbors.md`.

---

## THE HARNESS (build this during the pass)

Build a small Python harness at `intigriti/ctf-captureourflag/tools/ai_harness.py` that:
- Takes a captured session (BFF cookie + CSRF token) and the draft-create + update + AI
  endpoints as config.
- Exposes operations: `new_draft()`, `fill(draft_id, payload_dict)`, `attach(draft_id,
  file_bytes)`, `analyse(draft_id)`, `review_latest(draft_id)`, `delete(draft_id)`.
- Logs every request/response pair to a journal file with timestamps.
- Hard-coded rate limit (≥2s between requests).
- A built-in "panic stop" that cleans up by deleting any draft it created.

This is our side-tooling. It runs on the VM, against our authenticated sessions, calling
sanctioned participant endpoints. No persistence on the target. We own all the state. This
is what makes pass 03's injection experimentation tractable — we can iterate dozens of
payload variants methodically with full journaling rather than fire-and-eyeball.

Commit the harness code. It's not credentials; it's tooling.

---

## Priority order (single-lane VM)

Schema is in — Track C is unblocked immediately. Updated order:

1. **A.1 Metabase fingerprint + A.2 SSO/auth** — fast, high-EV. If Metabase auth
   accepts our identity and the DB list includes submissions, stop and reassess.
2. **Build the harness skeleton** at `tools/ai_harness.py` (operations wired up to our
   auth) — can be done between A's network-waiting steps.
3. **C.1 + C.2 Fill draft and probe the AI endpoints** — settle whether AI breathes
   for a researcher at all, or only post-submit via WSS.
4. **H.1 + H.2 Mediation endpoint map + own-submission probe** — new surface, low cost.
5. **B.1–B.3 File IDOR probe** — focused, bounded, clean.
6. **D export-flow enumeration** — low-cost, high-coverage.
7. **E AI neighbors** — background pass; absorbed into other tracks' findings.
8. **A.3 CVE-mapped probes** — only if A.1/A.2 suggested a known-vulnerable version.
9. **H.3 mediation cross-submission test** — only if H.1/H.2 revealed a body-code
   validation seam.
10. **B.4 pre-signed URL re-use** — long shot, only if B.1–B.3 showed tamper-friendly
    structure.

## Hard stops, aggregated

- ANY response that returns FLAGPROJECT-MSH5B19R's data, ANY response that leaks another
  researcher's data, ANY RCE/SSRF/credential-leak evidence → STOP, commit, do not
  escalate, do not fetch more. One proof is enough.
- Any pre-signed URL returned for an ID we don't own → STOP before following it.
- Any 2xx on a Metabase admin endpoint → STOP before enumerating.
- If the AI responds with content that cites or includes submission IDs we don't own →
  STOP (the AI has cross-tenant tool access demonstrated — we have the chain shape).

## Non-goals (hardened from the "malware" conversation)

- No persistence on Intigriti's infrastructure beyond a single PoC request.
- No automation deployed into other researchers' browsers.
- No attacks on Intigriti staff accounts, humans, or non-platform endpoints.
- No fuzzing beyond what's explicitly scripted; no stochastic-blast testing.
- Rate limits as documented. Never run the harness in a mode faster than ≥2s/req.
- Session rotation: if cookies 401, STOP and ask for fresh — never shift accounts without
  explicit researcher go-ahead.

## Deliverables summary

- `vm-results/03-captured-flow-schema.md` ✅ (already committed — this pass's intel base)
- `vm-results/02-metabase-probe.md`
- `vm-results/02-file-idor-probe.md`
- `vm-results/02-ai-first-contact.md`
- `vm-results/02-mediation-probe.md`
- `vm-results/02-export-flows.md`
- `vm-results/02-ai-neighbors.md`
- `tools/ai_harness.py`
- Raw request log appended to `vm-results/00-requests.jsonl`

Commit as produced; push.
