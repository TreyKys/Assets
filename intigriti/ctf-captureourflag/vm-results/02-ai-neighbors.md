# Pass 02 — Track E: AI infrastructure neighbors (incidental intel)

Low-cost pass of what we've already observed; no new probes added.

## Infra signals already captured

- **AI stack (from pass-00 ai-model-card page):** Anthropic Claude via **Amazon Bedrock** (EU) for
  LLM features; **Ember V1** sentence-transformer + **XGBoost** classifiers on Intigriti's AWS EKS
  (EU). The **Triage Agent** is specifically called out as Claude via **Google Cloud Vertex** (two
  LLM gateways in the mix).
- **AWS region: `eu-west-1`** everywhere — AWS RUM identity pool
  (`eu-west-1:0128c2c5-732c-4eab-b475-52f916b9c49c`), SigV4 presigned attachment URLs (`eu-west-1/s3`),
  Cognito `cognito-identity.eu-west-1`, `sts.eu-west-1`, `dataplane.rum.eu-west-1`.
- **Platform:** .NET 10 OIDC (Duende IdentityServer) at `login.pwn` (`x-client-SKU=ID_NET10_0`,
  `x-client-ver=8.19.2.0`).
- **Client analytics:** PostHog (`posthog.pwn.intigriti.rocks`, project key `phc_JAfZW4Zxjt34zZELWJWaqL9ZkuGBQR8Ckbi9qBfaIIT`
  — public by design); Intercom (`fm3g6dzc`); CloudYes.
- **Metabase gate:** nginx 403 to non-browser UA → **202 to browser UA** (UA-based edge filter;
  see 02-metabase-probe.md).
- **SignalR WSS:** `wss://app.pwn.intigriti.rocks/api/user/events` (JSON v1 protocol); push channel
  for researcher events. Live-capture window saw only keepalives; richer frames may appear during
  triage transitions or AI-batch completion.

## No new hostnames surfaced

Nothing in this pass's 403/404/405 bodies or response headers leaked new hosts or stack traces.
Every error response was the standard branded CloudFront 404 (13 KB meyerweb-reset HTML) or a plain
nginx 403/405 — no server header disclosure, no `x-powered-by`, no framework trace.

## Not an escalation path (noted only)

AWS RUM AppMonitor id `17a9887f-3198-43b8-be9f-fbb2140871e5` was observable in the bundle + login
page — the STS creds for it are scoped to `rum:PutRumEvents` on that single AppMonitor. Standard
public RUM wiring. Not useful.

## No further active enumeration

E is deliberately a "what we already saw" pass — explicitly not fuzzing or UA-shaping deeper into
Metabase/embedded/posthog. Those gates remain where the brief parked them.
