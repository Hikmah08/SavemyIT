# SavemyIT — Personal Application Agent

A standalone Personal Application Agent that discovers internship opportunities, understands a candidate's professional identity, prepares tailored applications, and gates every application behind **explicit user approval of an exact, hash-identified version**.

> **What SavemyIT does not do:** it does not send applications to employers, and it does not call an external AI model. Application assistance is a deterministic, rules-based engine that only reuses facts you saved. After you approve a version, you submit it on the employer's own page and record that here.

---

## What SavemyIT Does

1. **User Authentication & Identity:** Multi-tenant account isolation with username or email sign-in, display names, immediate account access, and secure password reset workflows.
2. **Professional Identity Workspace:** Comprehensive editable credentials covering personal details, multi-institution education, work and volunteering experience, technical projects, certifications, and skills with provenance tracking.
3. **Document Vault:** Private upload, parsing, and storage of CVs (PDF/DOCX), transcripts, and certificates.
4. **Source-based Opportunity Discovery:** Live Nigeria listings from Chevron's official careers index and employer-published job details, checked official career and student-programme pages for Shell, Seplat Energy, and MTN Nigeria, plus the Arbeitnow public job-board API for global listings. Search supports keyword, recency, location, discipline, and listing-status filters. Availability and eligibility are shown according to source evidence.
5. **Location Flexibility:** Geolocation via browser device coordinates and dependent cascading comboboxes (`Country -> State/Region -> City`) covering Nigeria (all 36 states + FCT), the UK, US, Germany, and Canada.
6. **Explainable Fit Estimate:** Weighted comparison (skills 40, education 20, location 20, industry 20) of saved profile facts with source-provided listing details. Factors the listing or profile gives no data for are scored neutral (50%) and reported as *not assessable*; the response includes a per-factor breakdown that sums to the percentage and a data-coverage figure. It is not an eligibility decision.
7. **Application Preparation:** Creates one editable draft per opportunity from saved profile facts, with explicit `[Add …]` placeholders where your own experience or motivation is needed. Drafts cannot be approved until every placeholder is replaced.
8. **Approval Gate:** Approval requires an authenticated, explicit confirmation *and* the SHA-256 hash of the version you reviewed (a stale tab gets HTTP 409). The hash covers the cover letter, answers, CV version, opportunity, version number and each attached document's identity and file SHA-256. Any material edit, or deleting/replacing an attached file, invalidates the approval. The hash proves *which content* was approved; your signed-in session and confirmation prove *who* approved it.
9. **Submission Record:** After approval, "I submitted this version on the employer's site" records `submission_method = user_reported_external`. Nothing is transmitted by SavemyIT, and the UI never claims it was.

---

## Design System & Branding

* **Midnight Navy:** `#14243A`
* **Signature Emerald:** `#08775A`
* **Deep Slate:** `#243B53`
* **Mint Tint:** `#DDF4EB`
* **Pearl Grey:** `#F5F7FA`

---

## Prerequisites

* **Node.js**: v20+ (tested on v24.18.0)
* **npm**: v10+ (tested on v11.16.0)
* **Python**: 3.12+ (tested on Python 3.13)

---

## Getting Started

### 1. Start the Backend API

```powershell
$env:PYTHONPATH="backend"
python -m uvicorn app.main:app --reload --port 8001
```

Behind a reverse proxy (Railway, Render, Nginx), start uvicorn with `--proxy-headers --forwarded-allow-ips="*"` (or your proxy's address) so per-client rate limits see real client addresses.
Interactive API documentation: `http://localhost:8001/docs`.
Health check: `http://localhost:8001/health`.

### 2. Start the Frontend Application

```powershell
cd frontend
Copy-Item .env.example .env.local
npm run dev
```
Access the application at `http://localhost:3001` (Next.js uses this when port 3000 is already occupied).
The frontend reads `NEXT_PUBLIC_API_URL` from `frontend/.env.local` and calls this backend at `http://localhost:8001/api/v1`. Start both services in separate terminals. If the frontend uses port 3001, include `http://localhost:3001` in the development backend's `CORS_ORIGINS`. For deployments, set `NEXT_PUBLIC_API_URL` to the backend's public origin and configure the backend's `FRONTEND_URL` and `CORS_ORIGINS` with the frontend's exact HTTPS origin.

---

## Running Automated Tests

### Backend Test Suite
```powershell
$env:PYTHONPATH="backend"
backend/.venv/Scripts/pytest.exe -v backend/tests
```
Tests run against an isolated temporary SQLite database and upload directory (see `backend/tests/conftest.py`); they never touch `backend/app/data`.

### Frontend Production Build
```powershell
cd frontend
npm run test
npm run lint
npm run build
```

---

## Email & Opportunity Workflows

* **Registration and Login:** Accounts become usable immediately; email verification is not required (and the UI does not claim an email is verified). Sign-in is rate limited per account identifier (10 attempts / 5 minutes) and per client address. Signing out revokes every session for the account.
* **Password Reset:** Reset tokens are single-use, expire after one hour, and are stored only as SHA-256 digests. Completing a reset signs out all existing sessions.
* **Password Reset Email:** Optional authenticated SMTP is used only for password recovery. Configure `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL`; `SMTP_PORT` defaults to `587` and `SMTP_FROM_NAME` defaults to `SavemyIT`. Resend can be used through SMTP (`smtp.resend.com`, username `resend`, API key as the password), but requires a verified sending domain for production mail. If reset email is not configured, the API reports that password reset is unavailable.
* **Production Documents:** Configure a private S3-compatible bucket using `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, and `S3_SECRET_ACCESS_KEY`; `S3_REGION` is optional when the provider does not require it. Backblaze B2's S3 endpoint and application keys are compatible. Document uploads fail closed when production storage is unavailable.
* **Production Database and Web:** Set `ENVIRONMENT=production`, `DATABASE_URL`, `SECRET_KEY`, `FRONTEND_URL`, and `CORS_ORIGINS` (a JSON array containing the HTTPS frontend origin). The frontend reads the public backend origin from `NEXT_PUBLIC_API_URL`.
* **Brave Search API:** `BRAVE_SEARCH_API_KEY` is read only by the backend. Brave calls remain disabled unless `BRAVE_SEARCH_ENABLED=true`, preventing unexpected API-credit use. Configure a provider usage cap before enabling. Search results are listed only after an allowlisted employer ATS page confirms structured `JobPosting` data and Nigeria or eligible-remote location evidence.
* **Vercel Git Deployments:** Use a commit author email associated with your GitHub account (including its GitHub-provided noreply address) so Vercel can authorize automatic deployments.
* **Opportunity Sources and Statuses:** Chevron listings are read from the employer's live Nigeria job index and the linked employer-published `JobPosting` data. When backend-only `BRAVE_SEARCH_API_KEY` is configured and `BRAVE_SEARCH_ENABLED=true`, Brave discovers candidate Nigeria-relevant internship postings; SavemyIT accepts a result only after the linked official ATS page returns matching `JobPosting` JSON-LD, a recent source publication date, and Nigeria or eligible-remote location data. Results are cached for 24 hours to limit paid searches; availability is re-derived from the source closing date on every read, so a cached listing is shown as closed once its deadline passes. Shell SIWES, Seplat internship information, and MTN careers are shown only as checked evergreen programme/portal links; they are not described as current vacancies. Arbeitnow records remain unverified until checked at the employer's source. Closing dates and eligibility are shown only when present on the source. Each source is fetched independently, so one outage never hides the others, and live source reads are cached in-process for `OPPORTUNITY_SOURCE_CACHE_SECONDS` (default 900) with a single refresh under concurrent requests. If providers fail, SavemyIT returns no fallback/demo opportunities.
* **Saved Opportunities:** Saving (bookmarking) a listing requires sign-in and is stored per user.
* **Document Vault:** Accepts PDF, DOCX, PNG and JPG up to 10 MB, checked by file signature (DOCX also by archive structure and decompressed size). Each upload has a document type (CV, transcript, certificate, recommendation/SIWES letter, cover letter, other) and its SHA-256 is recorded. Storage keys are server-generated; deletion fails closed if private storage cannot delete the file.
