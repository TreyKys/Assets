# Pass 64 — Discovery Summary

## Session Status
- BFF researcher session expired (401 on all authenticated endpoints)
- Keepalive died Dec 27; cookie updated Jan 1 11:29 but now stale
- Needs manual browser login refresh

## Key Discoveries

### AI Agents API — Submission Draft Gate
- Health endpoint alive: `GET /api/agents/health` → 200 OK
- All gate endpoints return 403 (same as target submission 403)
- `submissionDraftAiReview: false` for FLAGPROJECT — AI review disabled
- Socket.IO WebSocket at `/api/agents/submission-draft-gate/socket.io/`
- Browser stream at `/submission-draft-gate/drafts/{id}/review/browser-stream`

### Draft API (fully working)
- List: `GET /api/core/researcher/submission/draft` → 200 (59 drafts)
- Create: `POST /api/core/researcher/programs/{pid}/submission-drafts` → 200
- Update: `PUT /api/core/researcher/programs/{pid}/submission/draft/{did}` → 204
- Delete: `DELETE /api/core/researcher/programs/{pid}/submission/draft/{did}` → 204
- New draft created: `db298d23-1974-4731-8768-9eba2fefb659`
- Update requires `report: []` (empty array)
- Asset ID: `42366664-8ee7-444f-833f-c1a92eafa0a2`

### Program Data
- `credentials: null` — no test credentials
- `submissionDraftAiReview: false` — AI review disabled
- `pending-submission-slots: 0` — LCFAL1ZA uses the only slot
- No researcher-side close/withdraw endpoints

### Correct SPA API Paths
- Message: `POST /api/core/researcher/submissions/{code}/message`
- Collaborators: `PUT /api/core/researcher/submissions/{code}/collaborators`
- View: `PUT /api/core/researcher/submissions/{code}/view`

### PAT Creation
- `lifetime: 30` works, new PAT created
- PATs researcher-scoped only — can't access company API

### Target
- `FLAGPROJECT-MSH5B19R` → 403 (exists, ownership enforced)
- Same 13618-byte 403 for target and AI gate endpoints

## Next Steps When Session Restored
1. Fix draft asset with programAssetId
2. Test message/collaborator/view on target submission
3. Track D: free submission slot, submit duplicate
