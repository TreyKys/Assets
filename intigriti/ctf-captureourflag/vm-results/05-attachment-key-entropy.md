# Pass 05 — B.8: attachment key entropy (result: v4 random — not derivable)

## One-line result

Attachment keys are `private_bucket_<uuid>-<uuid>` where **both UUIDs are version 4
(random)**. No embedded timestamp, no node-id, no sequence. ~244 bits of randomness
per key → **not guessable or derivable**. The timing-cadence test was unnecessary
(v4 carries no time component) and was skipped.

## Evidence (own throwaway draft, deleted after)

Two uploads:

```
private_bucket_eeba8c13-c8fc-4c31-92ba-789f39f7d794-e3acacd0-1e39-4ac5-b7eb-8e8b6844e067
                └──────── UUID #1 ────────┘ └──────── UUID #2 ────────┘
private_bucket_ec227198-0623-4706-a9c3-2b465b11aa83-d79e10ba-62b9-4cd7-9222-ca8e91d9e412
```

UUID version decode (the `4` in the third group `4xxx`):

| Key | UUID #1 | ver | UUID #2 | ver |
|---|---|---|---|---|
| upload 1 | `eeba8c13-…-4c31-…` | **4** | `e3acacd0-…-4ac5-…` | **4** |
| upload 2 | `ec227198-…-4706-…` | **4** | `d79e10ba-…-4cd7-…` | **4** |

All four UUIDs are v4. v4 = 122 bits of CSPRNG randomness each; no MAC/node, no
timestamp, no clock-seq. Two per key → the key space is effectively unguessable.

## Interpretation

- **No timing attack.** Because the UUIDs are v4 (not v1/v6/v7), uploading files at
  known times reveals nothing — there is no embedded `uuid.time` to correlate. So the
  planned "5 uploads 60s apart → extract timestamps → derive a pattern" analysis has no
  purchase; I stopped after confirming v4 (2 uploads) rather than burn the slow cadence.
- **Confirms pass-02 file-IDOR dead end, with specifics.** Attachment objects are
  addressed by two random v4 UUIDs *plus* require a capability-bearing SigV4 presigned
  URL (pass-02). The id itself is unguessable; even a correct id yields nothing without
  the time-limited signature. There is no key-derivation path.

## Hard-stop status

Not triggered. Own throwaway draft + own attachments, deleted after. No non-owned
attachment id was constructed or fetched; no presigned URL for a non-owned object was
requested.
