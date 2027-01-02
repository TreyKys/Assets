#!/usr/bin/env python3
"""Track H.1 rerun 2 — Step 1: check for an editable Applications row on A/B.

Per VM-BRIEF-00-recon.md Task 2 step 1. Read-only (GET Applications collection
for each account). No writes.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import authz_matrix as m


def main():
    client = m.Client()
    sessions = m.load_sessions(client, which=("A", "B"))
    logger = m.MatrixLogger(m.JSONL_PATH, append=True)

    for label, session in sessions.items():
        print(f"\n=== Account {label} — GET Applications ===", file=sys.stderr)
        r = m.read_entity(client, session, "Applications", logger, "h1rerun2",
                           f"H1rerun2 {label} Applications collection check")
        try:
            rows = json.loads(r.get("text", "")).get("d", {}).get("results", [])
        except Exception as e:
            print(f"  parse error: {e}", file=sys.stderr)
            rows = []
        print(f"  rows={len(rows)}", file=sys.stderr)
        for row in rows:
            app_id = row.get("applicationId")
            status = row.get("statusCode")
            pd = row.get("programDescription")
            program = row.get("program")
            print(f"  applicationId={app_id!r} statusCode={status!r} "
                  f"program={program!r} programDescription={pd!r}", file=sys.stderr)
        logger.log("h1rerun2", "Applications", "NOTE",
                   f"H1rerun2 {label} row summary",
                   {"status": "n/a", "text": ""},
                   [f"rows={len(rows)}",
                    f"applicationIds={[row.get('applicationId') for row in rows]}",
                    f"statusCodes={[row.get('statusCode') for row in rows]}"])


if __name__ == "__main__":
    main()
