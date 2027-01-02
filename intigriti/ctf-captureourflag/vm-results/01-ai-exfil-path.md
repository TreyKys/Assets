# Pass 01 — Track F: AI render-back path — BLOCKED (needs authenticated account)

**The one question:** does any AI-produced output ever land somewhere a researcher can read? If not,
indirect prompt injection has no exfiltration channel and the AI angle is dead.

**Status this pass: UNANSWERED — blocked.** Answering it requires creating an own submission and
watching its researcher-side view for server-populated AI fields, which needs a logged-in account.
Registration is captcha/verification-gated (researcher-created; see `01-registration-flow.md`).

What pass-00/02 already established (no interaction needed):
- The researcher SPA makes **no AI calls**; all AI runs triage/company-side.
- The model card says most AI features are "Triage Team only"; **Submission Summarization** lists
  "customers" and **Researcher Recommendation** is researcher-dashboard (BETA) — those two are the
  only candidates for researcher-visible AI output.

When accounts exist (F.1): create a submission, poll its own view endpoint (≤1 req/2s, ~30 min) for
any field not in the input — skill tags, auto summary, suggested endpoint, out-of-scope flag, triage
notes, badges — and record field/API-path/render-format if any appears. Outcome is binary:
- "AI output visible to researcher at [path], rendered as [format]" → exfil channel for a later chain, or
- "AI output never visible to researcher" → AI injection angle closed; pivot to Track E (infra).
