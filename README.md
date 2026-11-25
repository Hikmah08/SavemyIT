# SavemyIT — Personal Application Agent

A standalone Personal Application Agent that discovers internship opportunities, understands a candidate's professional identity, prepares tailored applications, and assists with submission **only after explicit, cryptographic user approval**.

---

## What SavemyIT Does

1. **User Authentication & Identity:** Multi-tenant account isolation with username or email sign-in, display names, immediate account access, and secure password reset workflows.
2. **Professional Identity Workspace:** Comprehensive editable credentials covering personal details, multi-institution education, work and volunteering experience, technical projects, certifications, and skills with provenance tracking.
3. **Document Vault:** Private upload, parsing, and storage of CVs (PDF/DOCX), transcripts, and certificates.
4. **Source-based Opportunity Discovery:** Live Nigeria listings from Chevron's official careers index and employer-published job details, checked official career and student-programme pages for Shell, Seplat Energy, and MTN Nigeria, plus the Arbeitnow public job-board API for global listings. Search supports keyword, recency, location, discipline, and listing-status filters. Availability and eligibility are shown according to source evidence.
5. **Location Flexibility:** Geolocation via browser device coordinates and dependent cascading comboboxes (`Country -> State/Region -> City`) covering Nigeria (all 36 states + FCT), the UK, US, Germany, and Canada.
6. **Algorithmic Fit Scoring:** Compares profile-listed skills and preferences with source-provided listing details; it does not guarantee eligibility.
7. **Application Preparation:** Creates editable application drafts from saved profile facts and uses explicit placeholders where the user's own experience or motivation is needed.
8. **Cryptographic Approval Gate:** Deterministic SHA-256 content sealing. Any post-approval edits invalidate approval immediately, strictly blocking unauthorized submissions.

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

### Frontend Production Build
```powershell
cd frontend
npm run test
npm run lint
npm run build
```

---

## Email & Opportunity Workflows

* **Registration and Login:** Accounts become usable immediately; email verification is not required.
* **Password Reset Email:** Optional authenticated SMTP is used only for password recovery. Configure `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL`; `SMTP_PORT` defaults to `587` and `SMTP_FROM_NAME` defaults to `SavemyIT`. Resend can be used through SMTP (`smtp.resend.com`, username `resend`, API key as the password), but requires a verified sending domain for production mail. If reset email is not configured, the API reports that password reset is unavailable.
* **Production Documents:** Configure a private S3-compatible bucket using `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, and `S3_SECRET_ACCESS_KEY`; `S3_REGION` is optional when the provider does not require it. Backblaze B2's S3 endpoint and application keys are compatible. Document uploads fail closed when production storage is unavailable.
* **Production Database and Web:** Set `ENVIRONMENT=production`, `DATABASE_URL`, `SECRET_KEY`, `FRONTEND_URL`, and `CORS_ORIGINS` (a JSON array containing the HTTPS frontend origin). The frontend reads the public backend origin from `NEXT_PUBLIC_API_URL`.
* **Brave Search API:** `BRAVE_SEARCH_API_KEY` is read only by the backend. Brave calls remain disabled unless `BRAVE_SEARCH_ENABLED=true`, preventing unexpected API-credit use. Configure a provider usage cap before enabling. Search results are listed only after an allowlisted employer ATS page confirms structured `JobPosting` data and Nigeria or eligible-remote location evidence.
* **Vercel Git Deployments:** Use a commit author email associated with your GitHub account (including its GitHub-provided noreply address) so Vercel can authorize automatic deployments.
* **Opportunity Sources and Statuses:** Chevron listings are read from the employer's live Nigeria job index and the linked employer-published `JobPosting` data. When backend-only `BRAVE_SEARCH_API_KEY` is configured and `BRAVE_SEARCH_ENABLED=true`, Brave discovers candidate Nigeria-relevant internship postings; SavemyIT accepts a result only after the linked official ATS page returns matching `JobPosting` JSON-LD, a recent source publication date, and Nigeria or eligible-remote location data. Results are cached for 24 hours to limit paid searches. Shell SIWES, Seplat internship information, and MTN careers are shown only as checked evergreen programme/portal links; they are not described as current vacancies. Arbeitnow records remain unverified until checked at the employer's source. Closing dates and eligibility are shown only when present on the source. If providers fail, SavemyIT returns no fallback/demo opportunities.
