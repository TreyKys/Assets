# Pass 05 — B.3: PostHog event shape on mediation (result: NO event — button is inert)

## One-line result

**There is no PostHog event fired on "Request mediation."** The current researcher
bundle (`main-3JVA2WZV.js`) contains **no analytics `capture`/`track` call with any
event-name string** — the only `posthog.capture` is the SDK's built-in `$exception`
autocapture. The "Request mediation" button has **no click listener** in the compiled
template. It is a pure, inert UI stub.

> Recon only — no event was fired against anything.

## What the bundle shows

### Mediation button: no handler, no event

The Angular Ivy compiled template for the button:

```
Ys$2(2,`button`,9), py$2(3,`fa-icon`,10), U_$2(4,` Request mediation `), nd$2()()
```

`ɵɵelementStart(button)` → `ɵɵelement(fa-icon)` → `ɵɵtext(" Request mediation ")` →
`ɵɵelementEnd`. **No `ɵɵlistener("click", …)` instruction** is emitted for this button
— so there is no click handler, no fetch, no analytics call bound to it.

Grepping the whole researcher bundle (+ chunks) for mediation handlers
(`requestMediation`, `onMediation`, `mediate(`, `mediationRequest…`) → nothing (only
`stopImmediatePropagation` library noise and the unrelated `RemediationAdvice` draft
section enum).

### PostHog wiring (for reference)

- `posthog.init(…)` is present (main app bundle), initialized with a **runtime-config**
  token loaded from `assets/config/env.json` (preloaded by the shell), not hardcoded.
  The project key is the public `phc_JAfZW4Zxjt34zZELWJWaqL9ZkuGBQR8Ckbi9qBfaIIT`
  (pass-02; PostHog project keys are public/client-side by design).
- The **only** `.capture(...)` with a literal event name anywhere is
  `posthog.capture('$exception')` — PostHog's own error autocapture, not an
  app-defined event.
- **No app-defined event names** (`mediation_*`, `*_clicked`, etc.) exist in the
  bundle. So the premise "document the event fired on mediation click" resolves to:
  **no such event exists.**

## Significance: mediation is confirmed dead from three angles

1. **Backend** (Track A / pass-04): all mediation/dispute/escalate paths → 404 (not
   even a method-gated route).
2. **Client handler** (this track): the button has no click listener — inert stub.
3. **Analytics** (this track): no mediation event is fired; no app event names at all.

The "Request mediation" button is rendered but **wired to nothing** on this CTF
instance. It is not a hidden-endpoint CTF setup — it's an unimplemented/placeholder UI
control. The sibling's earlier "analytics fire on click" observation does not hold in
the current build (`main-3JVA2WZV.js`); either it referred to the older
`main-LHS5L4WZ.js` or was a misread.

## Hard-stop status

Not triggered. Static bundle analysis only; no event fired, no network write.
