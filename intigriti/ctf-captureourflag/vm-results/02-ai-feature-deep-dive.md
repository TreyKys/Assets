# Intigriti "Capture Our Flag" — AI Feature Deep-Dive (02)

**Scope of this doc:** read-only analysis of the `/ai-model-card` page text and the first-party
client JS already fetched in pass 00 (`vm-results/00-bundle/`). **No interaction with any AI
feature.** No new network requests were made. Where the client doesn't reveal something, this
doc says so explicitly rather than guessing.

**One-line headline:** the researcher-facing SPA **never calls the AI** — `ai_agents_api`
(`/api/agents`) is defined in config but has **zero call sites**, and there is no AI endpoint
invoked anywhere in the researcher bundle. Every documented AI feature runs **server-side on the
Triage/company side**, consuming submission data. The researcher's only lever is the **content of
a submission** (and its attachments/comments), which triage-side Claude agents later read.

---

## 1. What the `/ai-model-card` page documents

Page version string: **"July 1st, 2026 (v4)"**. It declares three model technologies and eight
features. Full prose is preserved in the attack-surface doc extraction; the security-relevant bits:

### Models / infra
- **Anthropic Claude (LLM)** — "accessed via **Amazon Bedrock** in the EU region"; "provides
  contextual responses for text-based AI features."
- **Ember V1** (sentence-transformer, self-hosted on **AWS EKS**, EU) — embeddings for similarity.
- **XGBoost** (self-hosted) — binary classification (dupe/similarity).
- Serving: **Ray Serve** over gRPC on EKS; **Amazon Bedrock** for LLM. **"All requests are
  processed in real time without persistence. No data is stored or retained during inference."**

### Declared features (8)
| Feature | Model | Audience (declared) | Declared data scope |
|---|---|---|---|
| Submission Summarization | Claude | Triage Team **+ customers** (AI flag) | "Only the context of the current submission" |
| Submission Skill Labeling | Claude | Triage Team (shown to customers) | "Only the context of the current submission" |
| Submission Dupe Detection | XGBoost | Triage Team only | similarity within **same program & company** |
| Submission Similarity Detection | XGBoost | Triage Team only | within **same program & company** |
| Submission Out-of-scope Detection | Claude | Triage Team only | "current submission, program in scope and out of scope rules" |
| Submission Suggestions (title/endpoint) | Claude | Triage Team only | "current submission, program in scope and out of scope rules" |
| Researcher Recommendation | in-house two-tower NN (Keras/TF) | **Researchers** (dashboard, **BETA**) | researcher+program features/metadata |
| **Triage Agent** | **Claude via Google Cloud Vertex** | Triage Team only | **"tools for retrieving program and submission data within the same organisation, as well as public researcher profile information"** |

### System-prompt / tool-call hints
- Repeated phrase for the LLM features: **"a specialized system and user prompt"** — confirms a
  system+user prompt structure, but **no prompt text is leaked** anywhere in the client.
- **Only the Triage Agent is described as tool-using / agentic:** it "has access to **tools for
  retrieving program and submission data within the same organisation**, as well as public
  researcher profile information." This is the only explicit tool/function-call surface described.
- **Inconsistency worth noting:** the Triage Agent is "via **Google Cloud Vertex**", while every
  other LLM feature is "via **Amazon Bedrock**". Two different LLM gateways.

### Declared scoping (the crux for the challenge)
- Non-agent LLM features: **"Only the context of the current submission is provided to the model"**
  (summary/skill), plus program scope rules (out-of-scope/suggestions). This is a *stated* isolation.
- Triage Agent: scope is **"within the same organisation"** + public researcher profiles.
- **No rate limits are documented** anywhere on the page.
- Privacy: "securely stored and processed"; "Embeddings and aggregations minimize exposure of
  sensitive text"; "Human Oversight — final responsibility remains with human reviewers."

## 2. From the client code — how the SPA talks to the AI

**It doesn't.** Concrete evidence from `00-bundle/*.js`:

- `ai_agents_api` appears **once** — the `EnvService` definition
  `ai_agents_api:` `` `${app_host}/api/agents` ``. **`env.ai_agents_api` call sites: 0.** `/api/agents`
  string occurrences: 1 (the same definition).
- No `httpClient.get/post` to any `summary`/`suggestion`/`recommendation`/`agent`/`skill`-labeling
  endpoint exists. The only AI-adjacent HTTP call is `configuration_api/skills` — a **static skills
  catalogue**, not an AI inference call.
- **Researcher Recommendation** (the one feature aimed at researchers) has documentation but **no
  wired client endpoint** in this bundle — likely delivered inline with dashboard data or behind a
  PostHog flag; not a callable AI route here.
- No WebSockets (`new WebSocket`: 0) despite CSP allowing `wss://*.intigriti.rocks` — no AI
  streaming channel in this client.

**Request shape / submission IDs passed client-side:** not determinable from the client, because
there are no AI calls to inspect. The SPA does address submissions as **`programId` +
`submissionCode`** (`getSubmissionUrl → /submissions/${programId}/${submissionCode}`), but the
submission **detail fetch and comment/message write endpoints are NOT in the researcher bundle** —
`getSubmission(code)` returns `/auth/company?redirect=/submissions/${code}`, i.e. it bounces to the
**company/auth side**. So the endpoints where submission content (and thus any injection payload)
is created/read live server-side, outside this SPA.

**How AI/submission output is rendered:** the SPA renders submission/comment **markdown** through:
`compile(text, isPreview, context, …) → sanitizer.sanitizeHtml(marked.parse(text))` where
`sanitizer` is Angular's **`DomSanitizer` (`sanitize(SecurityContext.HTML, …)`)**. Code blocks go
through highlight.js with `escapeHtml` on the language; inline images are injected as
`<img src="${escapeHtml(code)}"/>`; there's an @-mention system keyed on `submissionCode` /
`companyInternalMessage`. **`bypassSecurityTrustHtml` is used only in framework internals and the
SVG-icon builder — not on user content.** So client-side XSS surface via rendered content looks
constrained (markdown→sanitize), and is a secondary angle at best.

## 3. Where the AI's tool-access boundary sits

Per the model card, the **Triage Agent** is the only component that **fetches data via tools**
(not via the requesting user's session): it has "**tools for retrieving program and submission data
within the same organisation**." That describes an **agentic orchestration layer** that calls
retrieval tools on the agent's behalf, scoped by declaration to the agent's organisation. The other
LLM features are described as single-shot ("only the context of the current submission is
provided") — i.e. the orchestrator hands the model a fixed context rather than giving the model a
fetch tool.

**Implication (hypothesis, not tested):** the interesting boundary is the Triage Agent's tool layer.
If a researcher-controlled submission's text can steer the agent's tool calls, then "within the same
organisation" retrieval — which, for the `FLAGPROJECT` org, would include submission `MSH5B19R` — is
the plausible path. The open question is **whether "same organisation" / "current submission only"
is enforced server-side in the tool layer, or is merely instructed in the prompt** (prompt-only
scoping is bypassable; server-enforced tool scoping is not). The client cannot answer this.

## 4. `/api/agents` (the "hidden base")

- It is real in config (`${app_host}/api/agents`, only in code, **absent from the inline
  `env_state`**) but has **no consumer in the researcher SPA**.
- A bare `GET /api/agents` returned the branded **404** (pass 00 probe) — the base itself has no
  handler; real routes are sub-paths.
- **Request/response model: unknown.** Nothing in the client constructs an `/api/agents/...` path,
  carries an agent request body, or parses an agent response. This strongly implies `/api/agents`
  is a **triage-console / server-to-server API**, not reachable from the researcher's authenticated
  app. Determining its shape requires either the triage-side client (not in scope/possession) or
  interacting with it (explicitly deferred).
- Agent-related identifiers seen are **feature-flag enum strings**, not endpoints:
  `agent_global_settings`, `agent_credentials`, `agent_asset_endpoint_suggestion`,
  `agent_submission_reproduction_evidence_attachment`, `bulk_close_triage_agent_bot`.
  `agent_credentials` / `agent_global_settings` hint at an agent-config surface worth checking in a
  later phase.

## 5. Known-unknowns (require interacting with the AI — NOT done this turn)

1. **The actual AI endpoints + HTTP verbs + request/response schema** — none are present in the
   researcher client; they're triage/company-side.
2. **Is any AI feature reachable from a researcher's authenticated session at all?** The page says
   most are "Triage Team only"; Summarization lists "customers"; Recommendation is researcher-facing
   but unwired here. Reachability from the researcher seat is unconfirmed.
3. **The Triage Agent's exact tool set and tool-call schema**, and — critically — **whether
   org/submission scoping is enforced server-side or only via the system prompt.**
4. **Whether AI output is ever surfaced back to a researcher** (e.g. a summary/suggestion visible on
   the researcher's submission view). If it is, that's where an injected result could be *read*; if
   not, exfiltration would need an out-of-band channel.
5. **The submission-create / comment / attachment-upload request shapes** — the actual injection
   entry points — live on the company/intake side, not in this SPA.
6. **Whether the "only the context of the current submission" isolation holds** under adversarial
   submission content (the core prompt-injection question).
7. **The embedded submission form** (`embedded.pwn.intigriti.rocks`, separate host, empty
   `integration_id` here) — behavior unknown; out of the current `app.` recon scope.
8. **Model id / version / context window**, and whether tool-calling uses Bedrock function-calling vs
   Vertex — the card names both gateways but no versions.

---

*Produced read-only from already-captured artifacts. No AI feature was exercised; no request was
sent to the target for this doc. Offensive testing of any hypothesis above is a separate,
researcher-directed phase.*
