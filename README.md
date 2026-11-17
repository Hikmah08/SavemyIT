# SavemyIT — Personal Application Agent

A standalone Personal Application Agent that discovers internship opportunities, understands a candidate's professional identity, prepares tailored applications, and assists with submission **only after explicit, cryptographic user approval**.

---

## What SavemyIT Does

1. **User Authentication & Identity:** Multi-tenant account isolation with username or email sign-in, display names, email verification, and password reset workflows.
2. **Professional Identity Workspace:** Comprehensive editable credentials covering personal details, multi-institution education, work and volunteering experience, technical projects, certifications, and skills with provenance tracking.
3. **Document Vault:** Private upload, parsing, and storage of CVs (PDF/DOCX), transcripts, and certificates.
4. **Live Opportunity Discovery:** Aggregation of live remote/internship opportunity feeds (Arbeitnow, RemoteOK, curated feeds) with keyword and location filtering.
5. **Location Flexibility:** Geolocation via browser device coordinates and dependent cascading comboboxes (`Country -> State/Region -> City`) covering Nigeria (all 36 states + FCT), the UK, US, Germany, and Canada.
6. **Algorithmic Fit Scoring:** Evaluates matching skills, gaps, academic alignment, and multi-location preferences with clear, transparent feedback.
7. **Application Preparation:** Tailored cover letter drafting and application question answers.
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

## Email & Opportunity Verification Workflows

* **Email Verification (Local Development):** Outgoing verification and reset emails are captured locally into `backend/app/data/dev_email_outbox.json` and presented directly in the registration confirmation screen for seamless local activation.
* **Production Email:** Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL`. Authenticated SMTP is required for registration verification and password resets.
* **Production Documents:** Configure the private S3-compatible `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, and `S3_SECRET_ACCESS_KEY`; document uploads fail closed when production storage is unavailable.
* **Production Database and Web:** Set `ENVIRONMENT=production`, `DATABASE_URL`, `SECRET_KEY`, `FRONTEND_URL`, and `CORS_ORIGINS` (a JSON array containing the HTTPS frontend origin). The frontend reads the public backend origin from `NEXT_PUBLIC_API_URL`.
* **Vercel Git Deployments:** Use a commit author email associated with your GitHub account (including its GitHub-provided noreply address) so Vercel can authorize automatic deployments.
* **Live Opportunity Feeds:** Live queries are dispatched asynchronously to public endpoints. If network is disconnected, the system seamlessly falls back to curated opportunities without failing.
