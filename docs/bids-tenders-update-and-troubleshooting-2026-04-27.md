# AutoBid Bids and Tenders Update

Date: 2026-04-27

## Summary

This update brings the current Vite React dashboard closer to the supplied reference screens and fixes the visible `/bids` and tender score issues.

The main changes are:

- `/bids` now uses the reference-style AutoBid header, with `Tenders`, `Bids`, generated bid count, and the Clerk user button in the top bar.
- Generated bids now use a two-column review layout with bid list, bid detail, and bid content sections.
- Bid detail now exposes tender reference, match score, rate and margin, generated time, status, copy action, and PDF download.
- Bid download now points to `.pdf` output instead of `.txt`.
- Tender match scores now display as percentages such as `75%`.
- Empty tender scores now display as `Pending` instead of `- / 100`.
- The backend `/bids` API now returns the extra metadata the redesigned page needs.
- The running Docker frontend and backend containers were restarted so `localhost:3000` and `localhost:8000` serve the updated code.

## Files Updated

### Frontend

File: `frontend/src/App.tsx`

Updates:

- Added bid-page-specific shell behavior so `/bids` can use a different header from the rest of the app.
- Added the reference-style `BidsHeader` with AutoBid branding, dashboard subtitle, `Tenders` and `Bids` nav links, bid count, and user menu.
- Added reusable formatting helpers:
  - `formatDateTime`
  - `formatMatchPercent`
  - `formatRateAndMargin`
- Updated tender rows to use cleaner spacing and percentage score badges.
- Updated tender detail match display from `85/100` to `85%`.
- Updated generated bid cards to show status, score or PDF-ready fallback, and formatted generation time.
- Updated bid detail to show:
  - Tender title
  - Tender external reference when available
  - Match score as a percentage
  - Rate and margin
  - Generated timestamp
  - Status badge
- Replaced the old document/download action with a `Download .pdf` action.
- Added a `Copy text` button for bid text.
- Removed the dry-run button from the bid detail layout because it was not part of the requested reference layout.

### Frontend API Types

File: `frontend/src/api.ts`

Updates:

- Extended the `Bid` type with:
  - `tender_external_id`
  - `match_score`
  - `hourly_rate_eur`
  - `margin_percent`
  - `pdf_download_url`

Why:

The bids page needed these fields to match the reference layout without hardcoding values.

### Backend Bid API

File: `backend/app/api/bid.py`

Updates:

- Added shared bid serialization through `_serialize_bid`.
- Added financial formatting support through `_bid_financials`.
- Updated generated-bid responses to include:
  - Tender external reference
  - Match score
  - Hourly rate
  - Margin percentage
  - DOCX download URL
  - PDF download URL
- Updated `GET /bids` to return the metadata required by the redesigned bids page.
- Updated `GET /bids/{bid_id}` to return the same metadata plus `bid_text`.
- Kept `GET /bids/{bid_id}/download.pdf` as the PDF download endpoint.

Why:

The frontend could not render the reference-style bid detail accurately without tender reference, score, rate, and margin values from the API.

## Behavior Changes

### Bids Page

URL:

```text
http://localhost:3000/bids
```

Expected behavior:

- The top header should match the reference style.
- The active `Bids` tab should be highlighted.
- The generated bid count should appear in the header.
- Selecting a bid should load detail content on the right.
- The primary download button should say `Download .pdf`.
- The download URL should resolve to the backend PDF endpoint.
- The bid content panel should show stored generated bid text.

### Tenders Page

URL:

```text
http://localhost:3000/tenders
```

Expected behavior:

- Match scores should show as percentages, for example `75%`.
- Missing scores should show `Pending`.
- The old `- / 100` and `75 / 100` style should no longer appear.
- Tender rows should have more consistent spacing and a clearer score/status column.

### Tender Detail Page

URL pattern:

```text
http://localhost:3000/tenders/{tender_id}
```

Expected behavior:

- The match row should show a percentage such as `85%`.
- If no match score exists, it should show `Not analysed`.

## Verification Performed

Frontend build:

```sh
cd frontend
npm run build
```

Result:

```text
Built successfully.
```

Backend syntax check:

```sh
py -3 -m compileall backend\app backend\migrations
```

Result:

```text
Compile completed successfully.
```

Backend tests:

```sh
C:\Users\wegen\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest backend\tests
```

Result:

```text
3 passed
```

Local runtime checks:

```sh
Invoke-WebRequest -UseBasicParsing http://localhost:3000/bids
Invoke-WebRequest -UseBasicParsing http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/bids
```

Results:

- `localhost:3000/bids` returned `200`.
- `localhost:8000/health` returned healthy status.
- `GET /bids` returned 3 bids and included `pdf_download_url`, `tender_external_id`, `match_score`, `hourly_rate_eur`, and `margin_percent`.
- A PDF download endpoint returned `200` with `application/pdf`.

## Troubleshooting

### `/bids` Still Shows the Old Layout

Cause:

The Vite dev server can keep an old transformed module in memory, even when the mounted source file has changed.

Fix:

Restart the frontend container:

```sh
docker restart autobid_frontend
```

Then verify Vite is serving the updated module:

```sh
$content = (Invoke-WebRequest -UseBasicParsing http://localhost:3000/src/App.tsx).Content
$content.Contains('Download .pdf')
$content.Contains('Public Tender Dashboard')
$content.Contains(' / 100')
```

Expected result:

```text
True
True
False
```

### `/bids` Page Loads But Metadata Is Missing

Symptoms:

- Reference value is missing.
- Match score is missing.
- Rate or margin is missing.
- PDF link is disabled or incorrect.

Likely cause:

The backend container is still running old Python code. The current backend command does not enable Uvicorn auto-reload.

Fix:

Restart the backend container:

```sh
docker restart autobid_backend
```

Then verify:

```sh
Invoke-RestMethod http://localhost:8000/bids
```

The bid objects should include:

- `tender_external_id`
- `match_score`
- `hourly_rate_eur`
- `margin_percent`
- `pdf_download_url`

### PDF Download Returns 404

Possible causes:

- The bid has no generated text.
- The stored PDF file path no longer exists.
- The backend container cannot write to `/data/bids`.
- The old bid was created before PDF generation was added.

Fix:

1. Confirm the bid has generated text:

```sh
Invoke-RestMethod http://localhost:8000/bids/{bid_id}
```

2. If `bid_text` exists, call the PDF endpoint:

```sh
Invoke-WebRequest -UseBasicParsing http://localhost:8000/bids/{bid_id}/download.pdf
```

The endpoint will regenerate the PDF if `pdf_path` is missing but `generated_text` exists.

3. Check the backend logs:

```sh
docker logs --tail 80 autobid_backend
```

### PDF Endpoint Returns 405 With `HEAD`

Cause:

The FastAPI route is implemented as `GET /bids/{bid_id}/download.pdf`. It does not currently implement `HEAD`.

Fix:

Use `GET` when testing:

```sh
Invoke-WebRequest -UseBasicParsing http://localhost:8000/bids/{bid_id}/download.pdf
```

Expected headers:

```text
Content-Type: application/pdf
Content-Disposition: attachment
```

### Tender Scores Still Show `- / 100`

Likely cause:

The frontend server is still serving an old Vite transform.

Fix:

Restart the frontend container:

```sh
docker restart autobid_frontend
```

Then verify the served source no longer contains the old display string:

```sh
$content = (Invoke-WebRequest -UseBasicParsing http://localhost:3000/src/App.tsx).Content
$content.Contains(' / 100')
```

Expected result:

```text
False
```

### `py -3 -m pytest backend\tests` Says `No module named pytest`

Cause:

The system Python selected by `py -3` may not have test dependencies installed.

Fix:

Use the bundled Codex Python runtime that has the required packages:

```sh
C:\Users\wegen\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest backend\tests
```

Alternative:

Install requirements into the selected local Python environment:

```sh
py -3 -m pip install -r backend\requirements.txt
py -3 -m pytest backend\tests
```

### `localhost:3000` Is Already In Use

Cause:

The Docker frontend container is already bound to port 3000.

Check:

```sh
Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue
docker ps --format "table {{.Names}}\t{{.Ports}}\t{{.Status}}"
```

Expected container:

```text
autobid_frontend   0.0.0.0:3000->3000/tcp
```

Fix:

Use the existing container instead of starting a second dev server, or stop/restart it intentionally:

```sh
docker restart autobid_frontend
```

### Backend Is Healthy But Frontend API Calls Fail

Check backend health:

```sh
Invoke-WebRequest -UseBasicParsing http://localhost:8000/health
```

Check CORS and runtime config:

- Backend `CORS_ORIGINS` should include `http://localhost:3000`.
- Frontend `VITE_API_URL` should point to `http://localhost:8000`.
- `frontend/public/runtime-config.json`, if present, should not override the API URL incorrectly.

Check browser network requests for calls to:

```text
http://localhost:8000/bids
http://localhost:8000/tenders
```

### Docker Container Does Not See Source Changes

Check the frontend mount:

```sh
docker inspect autobid_frontend --format "{{range .Mounts}}{{.Source}} -> {{.Destination}}{{println}}{{end}}"
```

Expected:

```text
C:\Users\wegen\Documents\Codex\2026-04-26\can-add-github-same-as-the\Autobid\frontend -> /app
```

Check the backend mount:

```sh
docker inspect autobid_backend --format "{{range .Mounts}}{{.Source}} -> {{.Destination}}{{println}}{{end}}"
```

Expected:

```text
C:\Users\wegen\Documents\Codex\2026-04-26\can-add-github-same-as-the\Autobid\backend -> /app
```

If the mounts point somewhere else, restart the stack from the expected project root.

## Recommended Checks After Future UI Changes

Run these before handing the app back for review:

```sh
cd frontend
npm run build
```

```sh
py -3 -m compileall backend\app backend\migrations
```

```sh
C:\Users\wegen\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest backend\tests
```

Then restart mounted containers when needed:

```sh
docker restart autobid_frontend
docker restart autobid_backend
```

Finally verify:

```sh
Invoke-WebRequest -UseBasicParsing http://localhost:3000/bids
Invoke-WebRequest -UseBasicParsing http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/bids
```

## Follow-Up Improvements

These are useful next steps, but were not required for the current fix:

- Add a `HEAD` route for PDF downloads so lightweight header checks work.
- Add a frontend test for score formatting to prevent `- / 100` from returning.
- Add an API test for `/bids` response shape.
- Add `--reload` to local-only backend development command if automatic code reload is desired.
- Split the bid page into smaller React components once the layout stabilizes.
- Add a visible toast for `Copy text` success/failure.
- Add generated PDF filename display beside the download action.
