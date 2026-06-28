# CompliMY

CompliMY is an AI compliance workspace built for **NexHack 2026**. It helps Malaysian fund management teams turn regulatory updates, internal policy changes, KYC screening, Slack coordination, and audit trails into a unified compliance command center.

The product is designed for a Malaysian Capital Markets Services Licence fund management context, with demo coverage across SC Malaysia, Bank Negara Malaysia, PDPA, SSM, and Labuan FSA style updates.

## Quick Links

- **[Pitch Deck](https://docs.google.com/presentation/d/1x_Uz-PDCudM9QF0QvsOhwML7RfefhuAV/edit?usp=drivesdk&ouid=103822909212403502781&rtpof=true&sd=true)** – NexHack 2026 presentation
- **[Video Demo](https://youtu.be/LyYkQE-Kxgk)** – Full walkthrough of CompliMY in action

## What It Demonstrates

CompliMY focuses on a realistic compliance operating flow:

```text
Dashboard
  -> Regulatory Inbox
  -> Policy Review
  -> Obligations
  -> Client Review
  -> Slack Integration
  -> Audit Trail
```

### Core Demo Story

1. A regulatory update enters the **Regulatory Inbox**.
2. CompliMY assesses which internal policy or framework is affected.
3. The system generates human-reviewable policy diffs in **Policy Review**.
4. Compliance can export reviewed material to **Google Docs**.
5. Relationship managers submit investors through **Client Review** or Slack.
6. KYC screening checks sanctions, PEP status, adverse media, and AI risk.
7. Mimi, the Slack assistant, posts alerts and intake results where teams already work.
8. Every important action is preserved in the **Audit Trail**.

## Feature Highlights

### Regulatory Inbox

- Ingests Malaysian regulatory and compliance updates.
- Stores source, publication date, source URL, PDF URL when available, and duplicate hashes.
- Produces impact summaries and affected-document mapping.
- Falls back to deterministic demo output when AI is unavailable, so the workflow keeps moving.

### Policy Review

- Generates paragraph-level policy diffs against internal compliance documents.
- Keeps AI suggestions human-in-the-loop: compliance officers accept, reject, or edit.
- Records review decisions for audit evidence.
- Supports Google Docs export for collaborative review.

### Obligations

- Tracks recurring compliance duties such as reviews, attestations, filings, and board reporting.
- Maps obligations back to regulatory themes.
- Produces a compliance score based on actual open and completed tasks.

### Client Review / KYC

- Supports relationship-manager and compliance views.
- Runs demo screening through OpenSanctions.
- Supports adverse-media search and AI risk summary when OpenAI is configured.
- Shows closest screening candidates instead of treating weak matches as confirmed hits.
- Enforces guardrails before approval.

### Slack Integration

Mimi is the CompliMY Slack assistant.

- Compliance alerts channel: posts high-impact regulatory updates with source, affected document, and action.
- Deal intake channel: parses lead messages, creates KYC cases, runs checks, and posts concise results.
- Weekly review channel: supports pipeline and compliance summaries.

### Audit Trail

CompliMY logs material actions with timestamp, actor, entity, action, confidence where relevant, and payload. This is intended to demonstrate explainability and evidence capture, not silent AI decision-making.

## Architecture

```text
React + TypeScript + Vite frontend
        |
        | /api
        v
FastAPI backend
        |
        +-- SQLite demo database
        +-- OpenAI impact analysis, adverse media, risk summary, and TTS hooks
        +-- OpenSanctions demo KYC screening
        +-- Slack Bolt Socket Mode bot
        +-- Google Docs / Sheets integration hooks
        +-- Zoho CRM integration hooks
        +-- Malaysian regulatory source ingestion
```

## Tech Stack

| Area | Technology |
| --- | --- |
| Frontend | React 18, TypeScript, Vite, TanStack Query |
| Backend | Python, FastAPI, Uvicorn, SQLite |
| AI | OpenAI API, OpenAI web search-capable flows, OpenAI TTS |
| Screening | OpenSanctions demo adapter |
| Messaging | Slack Bolt, Slack Socket Mode |
| Documents | Google Docs API, Google Drive API, python-docx |
| Data | SQLite, openpyxl |
| Scraping | httpx, BeautifulSoup, pypdf |

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- npm
- A Slack workspace, only if testing Slack
- Google Cloud OAuth credentials, only if testing Google Docs export

### 1. Clone And Install

```bash
git clone https://github.com/j4ryl/CompliMY.git
cd CompliMY
./setup.sh
```

The setup script creates local env files, installs Python and frontend dependencies, initializes the SQLite demo database, and seeds demo data.

### 2. Configure Environment

Edit `.env`:

```text
SECRET_KEY=changeme-dev-key
APP_BASE_URL=http://localhost:5173
API_BASE_URL=http://localhost:8000

OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o

OPENSANCTIONS_API_KEY=

SLACK_ENABLED=false
SLACK_BOT_TOKEN=
SLACK_SIGNING_SECRET=
SLACK_WEBHOOK_URL=
SLACK_COMPLIANCE_ALERTS_CHANNEL_ID=

SLACK_DEAL_INTAKE_BOT_TOKEN=
SLACK_DEAL_INTAKE_APP_TOKEN=
SLACK_DEAL_INTAKE_BOT_USER_ID=
SLACK_BD_PIPELINE_CHANNEL_ID=
SLACK_WEEKLY_REVIEW_CHANNEL_ID=

GOOGLE_DRIVE_FOLDER_ID=
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
```

Edit `frontend/.env` if you changed the backend URL or API key:

```text
VITE_API_BASE_URL=http://localhost:8000
VITE_API_KEY=changeme-dev-key
```

### 3. Run The App

Open three terminals if you want the full demo:

```bash
./start-backend.sh
```

```bash
./start-frontend.sh
```

```bash
./start-slack.sh
```

Then open:

- Web app: `http://localhost:5173`
- Backend health: `http://localhost:8000/health`
- API docs: `http://localhost:8000/docs`

## Slack Setup

For the NexHack demo, Slack is optional but useful because it shows CompliMY working where teams already coordinate.

Minimum setup:

1. Create a Slack app.
2. Enable Socket Mode.
3. Create a bot token with chat and channel permissions needed by your workspace.
4. Create an app-level token with `connections:write`.
5. Install the app to your workspace.
6. Invite Mimi to the demo channels.
7. Add the channel IDs and tokens to `.env`.

See `SLACK_SETUP.md` for the fuller checklist.

## Google Docs Export

Google Docs export is optional for the core app, but helpful for demoing policy-review handoff.

Recommended local demo path:

1. Create a Google Cloud OAuth Desktop client.
2. Save the OAuth JSON locally as `backend/google-oauth.json`.
3. Generate a local OAuth token as `backend/google-token.json`.
4. Set `GOOGLE_DRIVE_FOLDER_ID` in `.env`.
5. Do not commit either JSON file.

The repository ignores Google credential files by default.

## Demo Flow For Judges

1. Start at **Dashboard** and explain the one-workspace compliance story.
2. Go to **Regulatory Inbox**, reset the demo, and trigger scrape.
3. Open a high-impact update and show affected document and impact summary.
4. Go to **Policy Review** and show generated diffs.
5. Export to Google Docs if credentials are configured.
6. Go to **Obligations** and explain regulation-to-obligation mapping.
7. Go to **Client Review** and open the Rimba Capital demo case.
8. Show sanctions/PEP screening, adverse media, AI risk assessment, and final review.
9. Show Mimi in Slack for deal intake and compliance alerts.
10. End at **Audit Trail** to show evidence capture.

## Guardrails

CompliMY is built to demonstrate assisted compliance, not autonomous approval.

- AI-generated policy changes require human review.
- Sanctions and adverse-media checks must run before approval.
- Screening matches are displayed with context and confidence.
- Weak candidates are not treated as confirmed hits.
- Missing AI output becomes a manual-review signal.
- Every material action is logged.

## Local Data And Secrets

The following are intentionally ignored and should remain local:

- `.env`
- `frontend/.env`
- `backend/google-*.json`
- `backend/data/*.db`
- Python caches, build output, and local node modules

If a real key is ever committed accidentally, rotate it immediately and remove it from Git history.

## Useful Commands

```bash
./setup.sh
./start-backend.sh
./start-frontend.sh
./start-slack.sh
```

```bash
cd frontend
npm run build
```

```bash
python3 -m py_compile backend/main.py backend/routes/kyc.py backend/services/openai_service.py mimi/bot.py
```

## API Overview

### Regulations

- `GET /api/regulations`
- `POST /api/regulations/scrape`
- `POST /api/regulations/scrape-relevant`
- `POST /api/regulations/{id}/assess`
- `POST /api/regulations/{id}/generate-diffs`

### KYC

- `GET /api/kyc/clients`
- `POST /api/kyc/clients`
- `POST /api/kyc/clients/{id}/sanctions-check`
- `POST /api/kyc/clients/{id}/adverse-media-check`
- `POST /api/kyc/clients/{id}/ai-summary`
- `POST /api/kyc/clients/{id}/run-all-checks`
- `POST /api/kyc/clients/{id}/approve`
- `POST /api/kyc/clients/{id}/reject`

### Documents, Obligations, Audit

- `GET /api/documents`
- `PATCH /api/documents/{id}`
- `POST /api/documents/{id}/push-to-google-docs`
- `GET /api/obligations`
- `GET /api/obligations/score`
- `GET /api/audit`

## Production Notes

For production, CompliMY would connect to firm-approved systems:

- Regtank, World-Check, Dow Jones, Tookitaki, or another approved screening provider.
- Document management and policy repositories used by the compliance team.
- Official regulatory data sources and licensed feeds.
- SSO, RBAC, encryption, retention controls, and security monitoring.

The NexHack implementation is a working proof of concept with adapter boundaries for these replacements.

## License

MIT License.
