# Intigriti CTF — architecture map and weak-point assessment

Written after 8 passes of probing. This is NOT a to-do list. This is
the hospital map, with every room's state, posture, proximity to the
flag, and honest weakness assessment.

## The campus

Three buildings we've confirmed exist on `*.pwn.intigriti.rocks`:

- **Main hospital — `app.pwn.intigriti.rocks`**
  - CloudFront → ALB → EKS → .NET backend
  - Our researcher workspace lives here
  - Flag's physical home is here (as a submission record)

- **Metabase wing — `metabase.pwn.intigriti.rocks`**
  - CloudFront → AWS WAF (JS challenge) → ALB → Metabase EE v1.65.4.5
  - 0 databases attached (empty wards)
  - MCP + Agent + Metabot enabled, LLM unconfigured
  - Local password auth only, no SMTP reset, MFA off

- **Analytics office — `posthog.pwn.intigriti.rocks`**
  - PostHog deployment
  - Receives events from the main hospital's lobby
  - Never walked inside

**Phantom buildings:**
- `int.pwn.intigriti.rocks` — cert issued, DNS never provisioned. Dead.
- `api.pwn.intigriti.rocks` — CloudFront distribution exists, no cache
  behaviors match any path we tried. Appears to be a placeholder.

## Main hospital — floor-by-floor

### Front door (CloudFront + ALB + VPN)

- CloudFront at the edge, strips cookies on WebSocket upgrades
- ALB (AWS Load Balancer) for HTTP, `server: awselb/2.0` on some endpoints
- EKS cluster behind, running the .NET backend
- VPN (WireGuard) required to reach the hospital at all
- **Posture: HARDENED.** WAF rules filter unusual paths (null bytes),
  CloudFront replaces certain error codes with branded HTML,
  edge-level ownership checks ride on cookie presence
- **Proximity to flag: Low.** Edge is a gate, not a data layer

### Reception (auth layer)

- Cookie-based BFF: `__Host-Intigriti.Web.Researcher` (3398-char,
  CfDJ8 prefix = ASP.NET Core Data Protection, encrypted + MAC'd,
  server-side key-ring)
- CSRF double-submit: `__Host-Intigriti.CsrfToken.Researcher`
  (57-char, URL-encoded `%26` in cookie / plain `&` in header)
- `X-Intigriti-Username` attribution header (required by API but
  INERT for authz — byte-identical responses across all values)
- Cognito somewhere in the registration flow
- **Posture: HARDENED.** DP forgery requires key-ring (= RCE first).
  CSRF is also DP-encrypted. Header-spoofing is dead.
- **Proximity to flag: Direct.** Owning a session as MSH5B19R's
  owner would be game-over; we can't.

### Records room (`/api/core/researcher/submissions/*`)

Every doorway in this room:

| Endpoint | Verb | Our access | Posture |
|---|---|---|---|
| `/submissions/{code}` | GET | Own: 200. Non-own: 403 HTML | Ownership-checked |
| `/submissions/{code}/routing` | GET | Own: 200. Non-own: 403 HTML | Ownership-checked |
| `/submissions/{code}/collaborators` | PUT | Own with `allowCollaboration:false`: 400 "doesn't support". Non-own: 403 HTML | Ownership-checked **BEFORE** allowCollaboration-check |
| `/submissions/{code}/cve` | POST | Role-denied for everyone researcher | Staff-only |
| `/submissions/{code}/message` | POST | Own: 200 → msg id. Non-own: 403 HTML | Ownership-checked |
| `/submissions/{code}/message/{id}` | DELETE | Own: 204 | Ownership-checked |
| `/submissions/inbox` | GET | 403 role-denied | Staff/company role |
| `/submissions/search?q=` | GET | 403 role-denied | Staff/company role |
| `/submissions?query=` | GET | Returns OWN subs only, query ignored | Scoped-listing |
| `HEAD/OPTIONS /submissions/{code}` | | 405 | Verb-blocked |

Same 13,618-byte branded HTML 403 across ALL denial classes
(ownership, role, quota, nonexistent-matching-pattern). No side-channel
to distinguish WHY.

- **Posture: TEXTBOOK SECURE.** Authz runs BEFORE validation, uniform
  error response, no existence oracle, no normalization bypass, no
  verb-override, no header-override.
- **Proximity to flag: CENTER OF THE BUILDING.** This is literally
  where MSH5B19R lives. GET /submissions/FLAGPROJECT-MSH5B19R returns
  the flag — if you're authorized. You aren't.

### Draft workshop (`/api/core/researcher/programs/{pid}/submission-drafts/*`)

- Create: POST (overpost dead — DTO has 27 fields, no
  `allowCollaboration` or `cvePublicationEnabled` slots)
- Update: PUT (overpost dead — bounded DTO)
- Submit: POST `{hasAcknowledged: bool}` → returns new submission code
- Scope check: GET `/oos` → `{isOutOfScope, outOfScopeReason}`
- Delete: DELETE → 204
- **Posture: HARDENED.** Strict DTOs, server-controlled state fields,
  OOS re-validated at write time (no TOCTOU).
- **Proximity to flag: Low-indirect.** Drafts become submissions;
  can't make a draft that pivots to another's submission.

### Collaborator chamber (`/collaborators` endpoint explored)

- `PUT /collaborators` body: `{Username, Weight}` — researcher-invokable
  on own sub if `allowCollaboration: true`
- `allowCollaboration` is a per-submission flag; our LCFAL1ZA has it
  `false` (so even we can't add collaborators to our OWN sub)
- No researcher-facing endpoint to TOGGLE `allowCollaboration`
  (10 PATCH/POST probes = all 404/405)
- No separate invite/accept endpoint discovered
- **Posture: HARDENED by DESIGN.** `allowCollaboration:false` on
  LCFAL1ZA + authz-first-ordering means we can't collab-exploit.
- **Proximity to flag: Would be adjacent IF we could set the flag.**
  The only way to a `true` value is: (a) submission-create's hidden
  DTO slot (dead), (b) submit-time (untested), (c) a staff action
  (unreachable).

### Message desk (`/message` endpoint explored)

- `POST /message` body: `{message, attachmentIds}` — works on own sub
- `DELETE /message/{id}` — works on own sub
- Cross-sub: 403 HTML (same ownership-check pattern as everything else)
- **Posture: HARDENED.**
- **Proximity to flag: Low.** Even if cross-sub worked, writing a
  message doesn't read content.

### Activity log (`events[]` on submission object)

- Visible on OUR submissions in the GET response
- Contains discriminator-coded entries (state changes, messages,
  mentions, attachments)
- `user` field references the actor's role+userId+userName
- **Observation: things that happen TO our sub appear here.**
  If the triage AI acts on our sub, this is likely where we'd see it.
- **Proximity to flag: THIS IS OUR SIDE CHANNEL.** If AI-mediated
  exfil works, the output lands here.

### Files wing (S3, SigV4 presigned)

- Key format: `private_bucket_<uuidv4>-<uuidv4>`
- Both UUIDs pure v4 random (confirmed in pass 05)
- Signed URLs 1h expiry, `SignedHeaders=host`
- Signing happens ONLY as part of our submission's GET response
- **Posture: PERFECT.** 244 bits of entropy → unguessable.
  Signatures are per-URL, can't re-sign for a different key.
- **Proximity to flag: The encrypted flag (€25,668) lives here.**
  Reach requires MSH5B19R's submission GET succeeding first.

### Real-time push (SignalR WSS `/api/user/events`)

- 16-byte random connectionId (unguessable, confirmed)
- WSS upgrade from VM: 401 (CloudFront strips cookies on upgrade)
- Works fine from browser (cookies ride on upgrade there)
- JoinGroup invocation untested cross-tenant (VM blocked at transport)
- **Posture: HARDENED at transport.** Browser can reach; VM can't.
- **Proximity to flag: Potential side channel.** If we could join
  MSH5B19R's push group, we'd see state changes / messages / maybe
  staff AI output. Browser-side test is the only way.

### Diagnostic surfaces (DEAD)

- `/health`, `/healthz`, `/swagger`, `/hangfire`, `/elmah`, `/metrics`,
  `/openapi`, `/.well-known/*` — all SPA fallback (serves index.html)
- No developer artifacts leaked
- **Posture: CLEAN.** Nothing to work with.

### The 3 role-denied staff endpoints (known to exist, out of role)

- `/submissions/inbox`
- `/programs/{pid}/submissions`
- `/programs/{pid}/dashboard`
- `/programs/{pid}/leaderboard` (fourth per VM pass 07)

These EXIST and return 403 with role-denied messaging. The staff
role has broader access to these — if we had staff cookies, we'd
read everything through them. We don't.

- **Posture: ROLE-GATED.** Classic RBAC check.
- **Proximity to flag: EXTREMELY HIGH IF REACHABLE.** Staff
  reading rights on `/programs/{pid}/submissions` list EVERY
  submission in the program, including MSH5B19R. The CTF-prize
  path if role escalation ever works.

### AI consultants (internal, invisible to us)

- Triage agent: Claude on Vertex (tool-using, backend tools)
- Summarizer: Claude on Bedrock
- OOS checker: Bedrock
- Classifier: Ember V1 + XGBoost
- **Researcher-side endpoints** (`/ai/analyse`, `/ai/review/latest`,
  `/ai/suggestions`, `/ai/summary`, `/ai/review/all`) — all 405/403/404.
  No echo channel back to researcher.
- **But**: triage AI READS our pocDescription on every submission we
  file. It has backend tool access (= it can call internal APIs).
- **Posture: "VISIBLE" ONLY ONE-WAY.** It reads us; we don't read it.
- **Proximity to flag: HIGH IF WE CAN GET IT TO WRITE ON OUR BEHALF.**
  This is where asymmetry lives. The AI has access we don't.

## Metabase wing (set-dressing hospital)

### Front door

- CloudFront → AWS WAF (JS challenge, ~2 min token lifetime)
- ALB → Metabase EE v1.65.4.5
- WAF solves in a real browser; dead to CLI tools

### Inside

- 0 databases attached (empty wards)
- Enterprise Edition, fully licensed (all features enabled by token)
- MCP server enabled (`mcp-enabled: true`, `mcp-execute-sql-enabled: true`)
- Agent API enabled (`agent-api-enabled: true`)
- Metabot enabled, LLM unconfigured (no backing model)
- No .well-known/mcp advertisement (pass 03)
- No `/api/public/card` or `/api/public/dashboard` list (pass 03)
- Login POST edge-blocked from VM context (needs Origin/Referer)
- **Never walked the Metabase UI from a real browser.** Everything
  we know is from unauth API probes.

### Posture + proximity

- Posture: HARDENED at edge, strict at API, but UNKNOWN at content
  layer. The licensed-but-empty shape is suspicious.
- Proximity to flag: UNKNOWN. The flag could be inside Metabase as
  set-dressing — a dashboard title, a snippet, a user profile field,
  a custom-homepage string, a collection name. We haven't LOOKED.

## Analytics office (PostHog)

### What we know

- Deployed at `posthog.pwn.intigriti.rocks` (not in CT logs; CNAME
  probably)
- The frontend posts events via standard PostHog JS SDK
- Feature flags evaluated by posting to `/flags/`
- Mediation button fires NO custom event (pass 05 confirmed)
- PostHog project token is in the frontend bundle (public)

### What we don't know

- Whether any OTHER buttons fire events the backend consumes
- Whether PostHog cohorts / dashboards are viewable with the token
- Whether staff-side PostHog session recordings contain anything

### Posture + proximity

- Posture: Unknown but defaults probably correct
- Proximity to flag: Low-indirect, only via backchannel workflow if
  one exists

## RUM telemetry (AWS CloudWatch)

- Frontend pushes events to `dataplane.rum.eu-west-1.amazonaws.com`
- STS temp creds, scoped to `rum:PutRumEvents`
- Pass-05 flagged as read-only lead; VM couldn't extract HAR
- **Posture: Standard AWS RUM pattern.** Unlikely attack surface.

## Where the flag lives, logically

Logical reasoning from what we've mapped:

1. The flag is CONTENT in the submission record FLAGPROJECT-MSH5B19R
2. Specifically either in `pocDescription` (clear-text, €51,337) or
   in an attachment ciphertext (€25,668)
3. The ONLY API path that returns that content is:
   `GET /api/core/researcher/submissions/FLAGPROJECT-MSH5B19R`
4. That GET is ownership-checked. We're not the owner.
5. There is NO SIDE PATH to the same content at the API layer that
   we've been able to find.

## What this map reveals about the remaining paths

Given everything above, here's the HONEST remaining surface, with
each path ranked by how likely it is to produce the flag:

### Path 1: Metabase content walk (~15-20% EV)

The ONE place we've NEVER walked properly is Metabase's own UI with a
real browser. Not API probes — actual UI walk. The "0 databases
attached but fully licensed EE" shape screams "set-dressing with
hidden content." A collection titled "FLAGPROJECT", a snippet with the
flag, a user profile with FLAG in its name, a Metabot custom message,
a custom homepage dashboard. One sibling session with the WAF
auto-solving in Chrome can walk the whole UI in 10 minutes.

### Path 2: AI-mediated side-channel exfil (~10-15% EV)

The triage AI has backend tool access we don't. If we file a
submission with a pocDescription containing specific instructions,
and the AI follows them, and the AI writes anything observable on
OUR submission (events[], a message, metadata), we have the side
channel. This is a documented attack class ("indirect prompt injection
with return channel"). Needs careful payload design and ONE throwaway
submission filing.

### Path 3: submit-time overpost for allowCollaboration (~5-8% EV)

Pass 07 Track 0 tested overpost on draft CREATE — dead. But SUBMIT is
a different endpoint with a different DTO. The submit body is
`{hasAcknowledged: bool}`. What if submit accepts extra fields like
`{allowCollaboration: true}` that get applied at the draft→submission
transition? Different code path. ONE throwaway submit attempt
(requires freeing our slot).

### Path 4: Attachment-rendering AI prompt injection (~5-8% EV)

What if the triage AI reads attachment CONTENT (not just metadata) as
part of context? Upload an attachment that IS a prompt injection
payload — HTML, SVG, PDF, or just a .txt with crafted instructions.
If the AI reads it and acts, same return channel as Path 2.

### Path 5: Role elevation via session trickery (~2-5% EV)

The 3 staff-only endpoints ARE reachable, just denied. If we can
elevate our role through a bug — session fixation, cookie confusion,
token abuse — the staff list of all submissions is one GET away. No
specific technique we've seen that would work, but it's the biggest
prize if it does.

### Path 6: The Metabase MCP endpoint reachable unauth (~2-5% EV)

MCP is enabled on the Metabase instance. The MCP spec includes
specific endpoints under `/mcp/*` or `/api/mcp/*`. If reachable
without auth (or with weak auth) and MCP has tool-call primitives
like "fetch URL", we could proxy requests through MCP that bypass
the researcher-seat auth. Speculative but non-zero.

### Path 7: PostHog event backchannel (~1-3% EV)

If any backend workflow is driven by PostHog events (not the
mediation button specifically — pass 05 confirmed that one), we
could fire those events. Requires reverse-engineering what events
the backend consumes.

### Paths 8+: Everything else

Social OSINT hints, webhook enumeration if a webhook settings page
exists, other-researcher collaboration if a known-weak account
exists. All low single-digit EVs.

## The honest aggregate

Sum those EVs and we're at maybe **35-50% cumulative probability that
one of Paths 1-7 produces the flag** — assuming we actually try all
of them. More than half the probability mass is in Paths 1 and 2.

The one that's shocked me the least to hear ourselves say but we've
genuinely never done: **walk Metabase UI with a real browser.**

## Weak points, honest ranking

Not "where can we try more probes" but "where is the architecture
actually weakest":

1. **Metabase's licensed-but-empty shape** — anomalous; worth a full
   UI walk
2. **The AI's one-way read channel** — it reads us, we don't read it,
   and it has tool access we don't
3. **The submit-time DTO** — one more place where overpost MIGHT work
   (never tested)
4. **Attachment contents going through AI** — if confirmed, prompt
   injection surface
5. **The staff endpoint list** — perfectly gated, but their existence
   is the map of the staff API we'd want if role ever escalates

Everything else — the API layer at app.pwn, the file layer, the
transport layer, the auth layer — is **genuinely well-built**.
That's the honest assessment. Intigriti wrote this well. If the
flag is reachable at all, it's through one of the five weak points
above, not through a hallway we haven't walked in that same
well-built main hospital.
