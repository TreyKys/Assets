# Pass 04 — Track B: UI-absent action endpoint shape probes

## One-line result

**Two of nine paths are real-but-non-GET routes: `/collaborators` and `/cve` both
return 405.** The other seven return 404 (no route). The 405s confirm the
collaborator-invite and CVE features exist as **write endpoints server-side**, even
though the Chrome sibling found no buttons for them on this submission's UI
(role/state-gated rendering, live routes).

## Results (9 GET shape probes, own submission LCFAL1ZA)

| Path (`/api/core/researcher/submissions/FLAGPROJECT-LCFAL1ZA/…`) | Status | Meaning |
|---|---|---|
| `collaborators` | **405** | route exists, GET not allowed |
| `cve` | **405** | route exists, GET not allowed |
| `retests` | 404 | no route |
| `retest` | 404 | no route |
| `cve-publication` | 404 | no route |
| `cvePublicationRequest` | 404 | no route |
| `export` | 404 | no route |
| `withdraw` | 404 | no route |
| `activity` | 404 | no route |

## The 405s — what we can and can't tell

- **405 ≠ 404.** The CloudFront edge returns 404 for unrecognized paths and 405 for
  recognized path-patterns probed with a disallowed method. `collaborators` and `cve`
  matching a 405 means these are **configured routes** that simply don't serve GET.
- **No `Allow` header.** Both the GET-405 and a follow-up **OPTIONS** (also 405)
  returned **no `Allow` header** and the branded CloudFront HTML body — i.e. the
  method rejection happens at the **edge**, which doesn't echo the backend's allowed
  verbs. So we **cannot enumerate the exact verb** (POST/PUT/DELETE) non-destructively.
- Determining the verb would require trying POST/PUT/DELETE, which the brief gates
  behind a new go-ahead. **Not done.**

## Why this matters

The Chrome sibling found the UI renders **no** Collaborate/Invite or CVE buttons on
this submission (pass 04 inventory: the strings exist only as hidden legend text).
Track B shows the **backend routes are nonetheless live** (405, not 404). So the
"button not rendered" is UI gating (role/state/program), not a missing endpoint —
these are reachable write surfaces:

- `…/collaborators` — collaborator management. The interesting question (gated behind
  go-ahead): can a researcher POST a collaborator onto a submission, and is that
  authorization checked against submission ownership? A cross-submission collaborator
  add would be an IDOR/authz finding.
- `…/cve` — CVE action. Similar question: is the CVE write authorized per-submission?

Both require a POST to test, which is **not** authorized yet.

## The 404s

`retests`, `retest`, `cve-publication`, `cvePublicationRequest`, `export`,
`withdraw`, `activity` — no route at these paths on the researcher submission
namespace. The retest/CVE-publication/export/withdraw features (hidden legend text in
the UI) are either at unguessed paths, under a different namespace, or absent on this
CTF instance. (Consistent with pass 02's finding that there's no researcher export
endpoint.)

## Hard-stop status

Not triggered. GET/OPTIONS only. No POST. No MSH5B19R or foreign data in any response.

## Next (needs new go-ahead)

A single bounded verb-probe on `…/collaborators` and `…/cve` — try one `POST` with a
minimal/empty body on our **own** submission to read the shape of the response
(400 "missing field" vs 403 "not allowed" vs 200). That would reveal whether the
write is researcher-invokable and how it's authorized. Held for explicit go-ahead.
