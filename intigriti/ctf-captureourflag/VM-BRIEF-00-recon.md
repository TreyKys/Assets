# VM BRIEF — Intigriti "Capture Our Flag" — Recon pass (00) + KU Leuven programDescription final test

## Authorization (read first)

Both tasks below are **authorized security research on Intigriti bug bounty programs the
researcher (`treyky`) is enrolled in, with safe harbour explicitly applied.**

- **Task 1 — CTF recon:** target `app.pwn.intigriti.rocks` is the single in-scope asset of
  Intigriti's "Capture Our Flag" program. The program explicitly invites researchers to exploit
  the platform; safe harbour applies. This brief does **recon only** — GET-only surface mapping,
  no exploitation, no auth-bypass attempts, no flag capture. Think "read the publicly-served app
  and understand it," nothing offensive yet.
- **Task 2 — KU programDescription:** own-account authorization test on the KU Leuven Admissions
  program (same program worked all session, Tracks A–H). Own test accounts A/B only.

### CTF program rules — COMPLY EXACTLY (non-negotiable)

1. **`X-Intigriti-Username: treyky` header on EVERY SINGLE REQUEST** to `*.intigriti.rocks`.
   This is the program's mandatory attribution header. A request without it is non-compliant
   anonymous probing and voids safe harbour. Set it globally in the client; verify it's present
   on every call in the logs.
2. **Rate limit: ≤ 1 request per 2 seconds** (the program allows 10/sec; we stay far under it —
   recon doesn't need speed and slow traffic is lowest-risk).
3. Scope is **only** `app.pwn.intigriti.rocks` and its direct sub-resources. Do NOT touch
   `app.intigriti.com` (the real platform), `*.intigriti.com`, or anything not under the
   `.rocks` target.
4. Any account/registration uses an `@intigriti.me` email. (Recon Task 1 is unauthenticated —
   no account needed yet.)

---

## TASK 1 — CTF recon (GET-only surface map)

**Goal:** understand what `app.pwn.intigriti.rocks` *is* and what its attack surface looks like,
well enough that the researcher can plan a chain toward the stated objective (accessing the
submission data of `FLAGPROJECT-MSH5B19R`). **Map, don't attack.**

### 1.1 — Reachability + baseline

- `curl` the root with the compliance header, following redirects, capturing response headers:
  ```
  curl -sS -D - -H 'X-Intigriti-Username: treyky' https://app.pwn.intigriti.rocks/ -o /tmp/root.html
  ```
- Record: HTTP status, server header, any `X-Powered-By`, CSP, HSTS, cookies set, redirect chain.
- If it redirects to a login/SSO, note where. If it's a SPA, note the shell.

### 1.2 — Tech-stack fingerprint

- Identify the framework (React/Next/Vue/Angular/Svelte?), the server (nginx/Node/etc), any
  version strings. Check `/robots.txt`, `/sitemap.xml`, `/.well-known/`, `/favicon.ico`,
  `/security.txt`, common meta/generator tags.
- Note build fingerprints: `/_next/`, `/assets/`, hashed bundle names, source-map availability
  (`.js.map` — if source maps are served, that's a goldmine; pull them).

### 1.3 — Client bundle analysis (the core of recon)

- Fetch every first-party JS bundle referenced by the root HTML (respect rate limit).
- Beautify and grep each for:
  - **API endpoints / routes** — every path, REST or GraphQL, the client calls. Build the full
    endpoint inventory.
  - **GraphQL** — if present, look for an introspection endpoint, schema hints, operation names.
  - **Auth flow** — login/token endpoints, JWT handling, session cookie names, any client-side
    role/permission checks.
  - **The "submission" data model** — the challenge is about reading `FLAGPROJECT-MSH5B19R`'s
    submission data. Find how the client fetches/renders a submission: the endpoint, the ID
    format, the object shape, any `encrypted`/`ciphertext`/`decrypt` fields (the program's
    two-tier "clear text vs encrypted" split means the data is encrypted at some layer).
  - **AI/LLM feature** — the program tags "AI / LLM" as an in-scope skill. Find it: any
    `/chat`, `/ai`, `/assistant`, `/llm`, `/completion`, `/embed`, `/rag` endpoint, any
    client code that calls an LLM, any prompt-template strings. This is a strong hint the
    intended chain involves an AI feature (prompt injection, RAG data leak, agentic tool abuse).
  - **Feature flags, debug routes, admin paths, internal hostnames, hardcoded IDs, comments.**
- Save beautified bundles + a grep-hit index to `vm-results/00-bundle/`.

### 1.4 — Unauthenticated endpoint probe (GENTLE, GET-only, header set)

- For each interesting endpoint found in 1.3, issue a single GET (with the header, rate-limited)
  to observe: does it require auth (401/403), does it leak anything unauthenticated (200 with
  data), what's the response shape, what error format does it use (error formats reveal stack).
- **Do NOT** send payloads, auth-bypass attempts, injection, or writes. This is "knock politely
  and note who answers," not "try the lock." One clean GET per endpoint.
- If registration/login is self-serve with an `@intigriti.me` email, note the flow but do NOT
  create an account yet — that's a decision for the next phase.

### 1.5 — Deliverables

**`intigriti/ctf-captureourflag/vm-results/00-recon-attack-surface.md`** — the technical record:
- Reachability + headers + stack fingerprint
- Full endpoint inventory (path, method, auth-required?, response shape, notable)
- The submission data-model map (how a submission is fetched/rendered, the encrypted-field story)
- The AI/LLM feature writeup (what it is, how the client talks to it)
- Auth/session model
- Anything that looks like a deliberate soft spot (this is a CTF — the intended bug is in there
  somewhere; flag candidates but don't exploit)

**`intigriti/ctf-captureourflag/vm-results/00-recon-plain-english.md`** — THE PLAIN-LANGUAGE
VERSION (the researcher specifically asked for this; write it for someone sharp but who wants
zero jargon):
- "What this thing is" — describe the app like you'd describe it to a smart friend who doesn't
  do security. What does it do, who logs in, what's the valuable thing inside.
- "Where the doors are" — the ways data goes in and out, in plain words.
- "Where the soft spots might be" — in plain language, where the design looks like it could be
  tricked, and WHY. No CVE jargon; explain the *idea* of each potential weakness (e.g. "the app
  trusts the browser to say which user you are, instead of checking server-side" rather than
  "IDOR via client-controlled object reference").
- "The prize and the two ways to win" — explain the clear-text (€51,337) vs encrypted (€25,668)
  split in plain terms: one way gets the actual secret, the other gets the locked box.
- End with 3–5 "angles worth trying first," ranked, in plain language, each with a one-line why.

Commit both as produced.

---

## TASK 2 — KU Leuven programDescription final test (do AFTER Task 1)

Context: Track H found `Applications.programDescription` feeds `HtmlMenu`'s raw `innerHTML` sink
(real sink, confirmed). H.1 couldn't test writability because account A's application was in a
read-only lifecycle state (0 rows, blank template). The researcher may have started a NEW
2026-2027 application via the UI recently — if so, there's now an editable application to test.

Cookies: `~/kuleuven_creds/A.cookies` / `B.cookies` (committed in
`intigriti/kuleuven_admissions/creds/`). Scope/guardrails identical to all prior KU tracks:
`ZC_AD_APPLICANT_SRV` only, own accounts only, ≤1 req/s, restore any write.

1. **Check for an active application.** `GET /Applications` (collection) for account A, and B.
   Is there now a row with a real `applicationId` (not the blank `""` template) in an editable
   status (e.g. `000`/`022`/`041`/`101`/`202`)? Record what you find for both accounts.
2. **If an editable application exists:** run the staged write test on its `programDescription`
   (batched MERGE via the patched helper, per `VM-BRIEF-track-h1-programdescription-confirm.md`):
   - baseline read → inert marker `KLXSSPD_INERT_1` → readback (writable?)
   - if writable: `<b>KLXSSPD_2</b>` → readback (stored raw or encoded?) → restore baseline
   - NO executing payloads written server-side; non-executing HTML probe only.
3. **If no editable application exists on either account:** report that plainly — the test needs
   the researcher to start a new application via the UI first. Do not attempt the OData CREATE
   path (H.1 proved it's rejected).
4. Deliverable: append results to
   `intigriti/kuleuven_admissions/vm-results/07-track-h1-programdescription-confirm.md` (or a new
   `07-track-h1-rerun2.md`), with verdict: STORED RAW (finding) / ENCODED-or-STRIPPED (closed) /
   NOT WRITABLE / NO ACTIVE APPLICATION. Commit.

---

## Non-goals / hard limits (both tasks)

- **CTF recon is GET-only surface mapping. No exploitation, no payloads, no auth-bypass, no flag
  capture, no account creation.** That's the next phase, planned after the researcher reviews
  recon. This brief stops at "we understand the target."
- `X-Intigriti-Username: treyky` on every `.rocks` request, ≤1 req/2s, scope = the `.rocks` host
  only. Never touch `app.intigriti.com` or the real platform.
- KU: own accounts only, restore every write, no executing payloads server-side.
- Commit each deliverable as produced; if the VM's push is classifier-blocked, leave commits on
  the branch for the researcher to push (as in the last session).
