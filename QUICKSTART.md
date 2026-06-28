# CompliMY Quick Start - 3 Steps Only

## Step 1: Get OpenAI API Key (2 minutes)

1. Go to: https://platform.openai.com/api-keys
2. Sign up/login → Click "Create new secret key"
3. Copy the key into your local `.env`; do not commit it.

## Step 2: Add Key to .env File (1 minute)

Open: `.env`

Find this line:
```bash
OPENAI_API_KEY=PASTE_YOUR_OPENAI_KEY_HERE
```

Replace with your actual key:
```bash
OPENAI_API_KEY=YOUR_REAL_OPENAI_KEY
```

Save the file.

## Step 3: Run Setup (5 minutes)

Open Terminal in the CompliMY folder:

```bash
./setup.sh
```

Wait for it to finish (installs dependencies + creates database).

---

## ✅ Done! Now Start It

**Terminal 1:**
```bash
./start-backend.sh
```

**Terminal 2:**
```bash
./start-frontend.sh
```

**Browser:**
```
http://localhost:5173
```

---

## 🎯 Demo Features

1. **Dashboard** - View compliance score
2. **KYC** - Create client → Run All Checks → See AI analysis
3. **Regulations** - Scrape → Assess Impact
4. **Documents** - Edit compliance manual
5. **Audit** - Full audit trail

---

## 🆘 If Something Breaks

```bash
# Stop everything (Ctrl+C in both terminals)
# Delete database
rm backend/data/compliance.db
# Run setup again
./setup.sh
# Start again
./start-backend.sh  # Terminal 1
./start-frontend.sh # Terminal 2
```

---

## 📊 Cost Estimate

- **Per KYC screening:** ~$0.10
- **Per regulation assessment:** ~$0.05
- **Demo budget:** $5 covers 50 KYC cases

---

## ✨ That's It!

Your NexHack 2026 project is ready to demo.
