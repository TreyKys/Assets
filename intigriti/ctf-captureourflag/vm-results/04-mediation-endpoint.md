# Pass 04 — Track A: mediation endpoint hunt (result: NOT FOUND)

## One-line result

**No mediation endpoint exists at any of the 14 guessed paths — all 404.** The
"Request mediation" button (confirmed client-unwired by the Chrome sibling) does not
map to any submission-scoped, researcher-namespace, or core-namespace mediation/
dispute route we probed. Committed as `04-mediation-endpoint.md` (not
`-found.md`) because nothing was found.

## What was tested (14 GET shape probes, own submission LCFAL1ZA)

All returned **404** with the branded edge 404 body (`text/html`, 13,723 B):

Submission-scoped:
- `/submissions/FLAGPROJECT-LCFAL1ZA/mediation` → 404
- `/submissions/FLAGPROJECT-LCFAL1ZA/mediation/request` → 404
- `/submissions/FLAGPROJECT-LCFAL1ZA/mediate` → 404
- `/submissions/FLAGPROJECT-LCFAL1ZA/dispute` → 404
- `/submissions/FLAGPROJECT-LCFAL1ZA/escalate` → 404
- `/submissions/FLAGPROJECT-LCFAL1ZA/arbitration` → 404

Researcher namespace:
- `/researcher/mediation`, `/researcher/mediations`,
  `/researcher/mediation/FLAGPROJECT-LCFAL1ZA`, `/researcher/dispute`,
  `/researcher/disputes` → all 404

Core namespace:
- `/core/mediation/FLAGPROJECT-LCFAL1ZA`, `/core/mediation`, `/core/dispute` → all 404

## The key signal: 404 here vs 405 on Track B

This is the important interpretation. Track B found that **real-but-non-GET routes
return 405** on this stack (`/collaborators` and `/cve` both 405 — see
`04-endpoint-shape-probes.md`). A POST-only route, probed with GET, yields **405**,
not 404.

Every mediation path returned **404, never 405**. So the mediation route does **not
exist at any of these paths even as a non-GET verb** — it's not a hidden POST route
at `.../mediation` or `.../dispute` etc. If it were a POST-only backend endpoint at
one of these paths, we'd have seen a 405 like collaborators/cve did.

## Interpretation

The "Request mediation" button being labeled-but-unwired (sibling's finding: no
form, modal, fetch, or handler — only an analytics event on click) combined with
**404 at every plausible backend path** points to one of:

1. **Pure UI stub** — the feature is rendered but not implemented on this CTF
   instance (most consistent with the evidence: no frontend wiring + no backend
   route).
2. **Unguessed path/shape** — the route exists under a name/shape we didn't try
   (e.g. a GUID-based action route, a different namespace, or a verb+path combo like
   `POST /submissions/{id}/request-mediation`). The 14 we tried cover the obvious
   surface; we did not exhaustively fuzz (brief caps the probe set).

The "find the hidden mediation endpoint" hypothesis is **not confirmed**. Mediation
is not a reachable attack surface at the probed paths.

## Not done (per brief)

- No POST to any path (nothing to POST to — all 404).
- No further path fuzzing beyond the 14 authorized guesses without a new go-ahead.

## Hard-stop status

Not triggered. All 404. No MSH5B19R or foreign data in any response. GET-only.
