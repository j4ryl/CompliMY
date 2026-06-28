# Slack Setup For Full POC

This POC supports two Slack demo flows. Production messaging should be channel-agnostic and target Teams/Outlook for Malaysian regulated finance teams.

- Compliance alerts: Mimi posts high-impact Malaysia regulatory updates to a compliance channel.
- Deal intake: Mimi parses a message in a deal-intake channel into a deal, creates a KYC case, runs screening, and posts the risk result back in-thread.

## 1. Create Slack App

1. Go to https://api.slack.com/apps
2. Create New App -> From an app manifest
3. Paste `slack-app-manifest.example.yml`
4. Create the app and install it to your workspace

The manifest includes the `commands` bot scope, which Slack requires for `/generate-teaser`.

## 2. Create Channels

Create or choose these channels:

- `#complimy-compliance-alerts`
- `#complimy-deal-intake`
- `#complimy-weekly-review`

Invite Mimi into all three channels with `/invite @Mimi`.

## 3. Copy Slack Values Into `.env`

In Slack app settings:

- Basic Information -> Signing Secret -> `SLACK_SIGNING_SECRET`
- OAuth & Permissions -> Bot User OAuth Token -> `SLACK_BOT_TOKEN`
- OAuth & Permissions -> Bot User OAuth Token -> also use as `SLACK_DEAL_INTAKE_BOT_TOKEN`
- Basic Information -> App-Level Tokens -> create token with `connections:write` -> `SLACK_DEAL_INTAKE_APP_TOKEN`
- Incoming Webhooks -> copy webhook URL -> `SLACK_WEBHOOK_URL`
- Channel IDs -> right click channel -> Copy Link -> last path segment starts with `C...`

Set:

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

## 4. Verify Backend Slack Config

Start backend:

```bash
./start-backend.sh
```

Check setup status:

```bash
curl -s http://localhost:8000/api/slack/setup
```

Send a test compliance alert:

```bash
curl -s -X POST http://localhost:8000/api/slack/test-alert \
  -H 'X-API-Key: changeme-dev-key'
```

## 5. Run Mimi

In a separate terminal:

```bash
./start-slack.sh
```

Then post this in `#complimy-deal-intake`:

```text
New lead: Rimba Capital Sdn Bhd. Contact: Aisha Rahman. Sector: fintech. Interested in MYR 2.5m growth financing. Malaysian resident. Please run KYC.
```

Expected POC behavior:

- Mimi replies with a deal summary.
- Mimi creates a KYC case in the web app.
- Mimi runs sanctions/adverse-media checks.
- Mimi posts the risk result in the Slack thread.
- If high risk, Mimi alerts the compliance channel.

## 6. Public Event URL Note

Mimi's deal-intake flow uses Socket Mode, so it does not need a public webhook URL.

The compliance chatbot endpoint is available at `/api/slack/events`. If you want Slack Event Subscriptions to hit that endpoint directly, expose the backend with ngrok or a deployed URL and set:

```text
https://YOUR_PUBLIC_BACKEND/api/slack/events
```

For the hackathon POC, Socket Mode plus test alert is usually enough.
