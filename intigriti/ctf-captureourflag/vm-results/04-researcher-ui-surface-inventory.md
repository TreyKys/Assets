# Intigriti CTF — Researcher UI action surface on a submitted report

Source: Claude-in-Chrome session with `mcp__claude-device__chrome_*` tools,
driving the user's real Chrome on VPN. Target page:
`/researcher/inbox/submissions/FLAGPROJECT-LCFAL1ZA` (the user's own test
submission). Button scan performed via DOM walk + menu expansion.

## Actionable surface — what EXISTS on the page

Submission-level actions:
- **Request mediation** (button, top-right of submission header)
- **Show history** (button next to Status field; expands state-change history)
- **Add message** (control in Activity thread; posts a message to the submission)

Content layout: two tabs within the submission — `Report` and `Activity`.

Global nav (not per-report): Dashboard, Programs, Inbox, search box, Show
filters, Sort by: Last activity, Programs: All, `treykyctfmain` account menu.

One unlabeled icon button in the header is an inbox filter panel toggle
(`Tier: All`, `Type: All`, search) — a list control, NOT a per-report
action.

## Actions that do NOT appear as buttons on this submission

Checked explicitly, none rendered:

- Collaborate / Invite collaborator / Add collaborator — the string
  "Collaborated with" exists in page markup but only as a hidden
  label/legend, not as a clickable control.
- Request retest / File retest / Retest — "Retesting" similarly exists
  as hidden legend text only.
- CVE publication / Request CVE
- Share / Public link / Generate link
- Export / Download / PDF
- Delete / Withdraw

## What this does NOT tell us

**"Button not rendered" ≠ "endpoint doesn't exist."** The absence tells
us about UI gating, not about backend routes. Features that ship as
code paths but don't render buttons here could be:

- **State-gated**: only rendered when `state.status` moves past Triage
  (e.g. retest is normally offered after a submission is Resolved).
- **Role-gated**: rendered only for staff / triage seats, not for
  the researcher who filed the submission.
- **Program-gated**: FLAGPROJECT may have collab/CVE/export disabled by
  a program-level flag because it's a CTF.
- **Lazy-loaded**: a dynamic import chunk that loads only when a
  precondition is met (e.g. `state.status == 3`); the main bundle doesn't
  include the button at all until the chunk loads.
- **Code-dead**: the hidden legend text is a leftover and the
  endpoint was removed.

## Open probes for the VM (direct, no UI needed)

Queue the following GET-only shape probes with a fresh session, ONE call
per path, same `X-Intigriti-Username: treyky` header + rate cap:

```
GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/collaborators
GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/retests
GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/retest
GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/cve
GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/cve-publication
GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/cvePublicationRequest
GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/export
GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/pdf
GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/share
GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/withdraw
GET /api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/activity
```

Also, from the same tracked list but under the submission draft namespace
(these might live on drafts, not submissions):

```
GET /api/core/researcher/programs/{pid}/submission/draft/{did}/collaborators
GET /api/core/researcher/programs/{pid}/submission/draft/{did}/retests
```

**Interpretation of responses:**
- `404` → endpoint doesn't exist at that path (confirmed dead for this
  submission and verb).
- `401` → auth issue (shouldn't happen on this session).
- `403` → endpoint exists, you're not authorized. **Interesting** — means
  the route is real, just role-gated or state-gated. Note the exact
  error body text; sometimes it leaks "role required".
- `405` → endpoint exists on another HTTP method. Try HEAD/OPTIONS to
  enumerate allowed verbs.
- `200` → unexpected. STOP and commit before parsing the body.

Do NOT try these against MSH5B19R. Only against
FLAGPROJECT-LCFAL1ZA (our own submission).

## Mediation endpoint — being captured separately

In parallel with this, the Chrome-side session is capturing the mediation
POST in two forms:
1. Pre-submit JS form inspection (shape without firing)
2. Post-submit network capture (actual request + response)

Result will land as `vm-results/04-mediation-endpoint.md`.

## What this shifts

- Collab / Retest / CVE as "just click the button" attack paths are
  **dead for this submission state** (buttons not present).
- They remain **alive as URL-guess probes** — the VM's next cheap pass
  resolves whether the endpoints exist at all.
- Mediation remains the single confirmed per-report lever on this view.
- The "Add message" control is itself worth noting: it's a post-submit
  write channel. If messages are forwarded to Intigriti staff and
  rendered with any permissiveness (images, iframes, markdown), that's
  a staff-side render surface we hadn't counted.
