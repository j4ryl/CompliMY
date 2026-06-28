# CompliMY POC Setup Guide

## What Is Already Set Up

- Root `.env` with safe local defaults and blank secret slots
- `frontend/.env` for the Vite API URL and API key
- Local Python virtualenv path: `.venv`
- Malaysia seed database content: obligations, compliance manual, demo regulation and pending diffs
- Slack setup docs and app manifest for Mimi, the CompliMY Slack assistant. Slack is a demo channel for voice/audio ergonomics; production messaging should target Teams/Outlook.

## 1. Install Everything

From the repo root:

```bash
./setup.sh
```

This creates `.env` if missing, creates `.venv`, installs backend/frontend dependencies, initializes the database, and prints Slack readiness.

## 2. Configure `.env`

Open `.env`.

Minimum for web POC:

```bash
SECRET_KEY=changeme-dev-key
APP_BASE_URL=http://localhost:5173
OPENAI_API_KEY=PASTE_YOUR_OPENAI_KEY_HERE
```

Minimum for Slack POC:

```bash
SLACK_ENABLED=true
SLACK_BOT_TOKEN=PASTE_SLACK_BOT_TOKEN_HERE
SLACK_SIGNING_SECRET=...
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
SLACK_COMPLIANCE_ALERTS_CHANNEL_ID=C...

SLACK_DEAL_INTAKE_BOT_TOKEN=PASTE_SLACK_BOT_TOKEN_HERE
SLACK_DEAL_INTAKE_APP_TOKEN=PASTE_SLACK_APP_TOKEN_HERE
SLACK_DEAL_INTAKE_BOT_USER_ID=U...
SLACK_BD_PIPELINE_CHANNEL_ID=C...
SLACK_WEEKLY_REVIEW_CHANNEL_ID=C...
```

See [SLACK_SETUP.md](SLACK_SETUP.md) for exact Slack app setup steps.

## 3. Start The POC

Terminal 1:

```bash
./start-backend.sh
```

Terminal 2:

```bash
./start-frontend.sh
```

Open:

```text
http://localhost:5173
```

Terminal 3, after Slack tokens are configured:

```bash
./start-slack.sh
```

## 4. Verify

Backend health:

```bash
curl -s http://localhost:8000/health
```

Slack setup:

```bash
curl -s http://localhost:8000/api/slack/setup
```

Slack test alert:

```bash
curl -s -X POST http://localhost:8000/api/slack/test-alert \
  -H 'X-API-Key: changeme-dev-key'
```

Frontend build:

```bash
cd frontend
npm run build
```

## 5. Demo Flow

1. Dashboard: show Malaysia obligations and regulatory alert.
2. Regulatory Inbox: inspect the latest Malaysia regulatory updates.
3. Policy Review: review pending diffs for `REG-DEMO0001`.
4. Obligations: confirm deadlines and compliance score.
5. Client Review: create a case and run all checks.
6. Audit Trail: show accepted/rejected diffs are logged.
7. Slack: send a Mimi test alert, then post a lead in `#complimy-deal-intake`.

Example Slack lead:

```text
New lead: Rimba Capital Sdn Bhd. Contact: Aisha Rahman. Sector: fintech. Interested in MYR 2.5m growth financing. Malaysian resident. Please run KYC.
```

## Notes

- Without `OPENAI_API_KEY`, deterministic seed/demo paths still work, but real AI summaries and Slack chatbot replies will fail or fall back.
- Without Slack tokens, the web app is still a complete POC; Slack setup status will list missing values.
- Form auto-fill is intentionally not part of the Malaysia POC. The old form module was removed rather than relabelled without a verified SC/BNM/LFSA equivalent.
