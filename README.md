# SavemyIT — Personal Application Agent

A standalone Personal Application Agent that discovers internship opportunities, understands a candidate's professional identity, prepares tailored applications, and assists with submission **only after explicit, cryptographic user approval**.

---

## What SavemyIT Does

1. **User Authentication & Identity:** Multi-tenant account isolation with username or email sign-in, display names, immediate account access, and secure password reset workflows.
2. **Professional Identity Workspace:** Comprehensive editable credentials covering personal details, multi-institution education, work and volunteering experience, technical projects, certifications, and skills with provenance tracking.
3. **Document Vault:** Private upload, parsing, and storage of CVs (PDF/DOCX), transcripts, and certificates.
4. **Live Opportunity Discovery:** Current listings from the Arbeitnow public job-board API with keyword, recency, location, and listing-type filtering. Eligibility and availability must be confirmed at the source.
5. **Location Flexibility:** Geolocation via browser device coordinates and dependent cascading comboboxes (`Country -> State/Region -> City`) covering Nigeria (all 36 states + FCT), the UK, US, Germany, and Canada.
6. **Algorithmic Fit Scoring:** Compares profile-listed skills and preferences with source-provided listing details; it does not guarantee eligibility.
7. **Application Preparation:** Creates editable application drafts from saved profile facts and uses explicit placeholders where the user's own experience or motivation is needed.
8. **Cryptographic Approval Gate:** Deterministic SHA-256 content sealing. Any post-approval edits invalidate approval immediately, strictly blocking unauthorized submissions.

---

## Design System & Branding

* **Midnight Navy:** `#14243A`
* **Signature Emerald:** `#159B78`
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
backend/.venv/Scripts/uvicorn.exe app.main:app --reload --port 8000
```
Interactive API documentation: `http://localhost:8000/docs`.

### 2. Start the Frontend Application

```powershell
cd frontend
npm run dev
```
Access the application at `http://localhost:3000`.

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
npx next build
```

---

## Email & Opportunity Workflows

* **Registration and Login:** Accounts become usable immediately; email verification is not required.
* **Password Reset Email:** Optional authenticated SMTP is used only for password recovery. Configure `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL`; `SMTP_PORT` defaults to `587` and `SMTP_FROM_NAME` defaults to `SavemyIT`. Resend can be used through SMTP (`smtp.resend.com`, username `resend`, API key as the password), but requires a verified sending domain for production mail. If reset email is not configured, the API reports that password reset is unavailable.
* **Production Documents:** Configure a private S3-compatible bucket using `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, and `S3_SECRET_ACCESS_KEY`; `S3_REGION` is optional when the provider does not require it. Backblaze B2's S3 endpoint and application keys are compatible. Document uploads fail closed when production storage is unavailable.
* **Production Database and Web:** Set `ENVIRONMENT=production`, `DATABASE_URL`, `SECRET_KEY`, `FRONTEND_URL`, and `CORS_ORIGINS` (a JSON array containing the HTTPS frontend origin). The frontend reads the public backend origin from `NEXT_PUBLIC_API_URL`.
* **Vercel Git Deployments:** Use a commit author email associated with your GitHub account (including its GitHub-provided noreply address) so Vercel can authorize automatic deployments.
* **Live Opportunity Feed:** SavemyIT queries the public Arbeitnow API. Listings are marked unverified unless independently checked by the user. When the provider is unavailable, the feed returns no listings; the application does not fabricate fallback opportunities.
