# Malaysia POC Notes

## Positioning

CompliMY is a compliance operating system for Malaysian FMCs holding a CMSL for the regulated activity of fund management. The POC should focus on one strong story: a compliance officer scans SC Malaysia / BNM updates, gets an AI impact summary, reviews paragraph-level policy diffs, and sees KYC guardrails enforced before approval.

## Regulatory Migration Checklist

- Replace old regulator framing with Malaysia CMSA, SC Malaysia, BNM AML/CFT, PDPA, SSM corporate filings and Labuan FSA where relevant.
- Replace old identifiers and currency examples with MyKad/passport, Sdn. Bhd., MYR and Malaysia investor/KYC terminology.
- Replace old portal obligations with a conservative POC calendar: SC Malaysia compliance review, AML/CFT risk assessment, STR decision log, targeted financial sanctions screening, PDPA data review, BCP, vendor risk and board reporting.
- Cite Malaysia-specific sources only in generated diffs: SC Licensing Handbook (SC-GL/LH-2007), SC Guidelines, CMSA, AMLA 2001, BNM AML/CFT policy documents and Labuan FSA guidance where applicable.
- Keep the market claim fund-management-specific. Do not pitch all CMSL holders as the target market.
- Production KYC vendor framing: Regtank / World-Check / Dow Jones / Tookitaki. Demo adapter: OpenSanctions.
- Keep compliance language conservative. Treat all seed obligations and deadlines as illustrative demo data unless verified against firm-specific licence conditions.
- Keep AI as an assistant only. KYC approval still requires completed sanctions/adverse-media checks and confidence guardrails.

## Sources To Cite In Pitch

- SC Malaysia guidelines page: https://www.sc.com.my/regulation/guidelines
- BNM regulatory documents page: https://www.bnm.gov.my/regulatory-documents
- BNM AML/CFT portal: https://amlcft.bnm.gov.my/
- Malaysia PDPA page: https://www.pdp.gov.my/ppdpv1/en/personal-data-protection-act-2010/
- Labuan FSA guidelines page: https://www.labuanfsa.gov.my/guidelines.html
- SC Malaysia public register: use it to verify the fund-management FMC count before final pitch

## POC Demo Path

1. Start on Dashboard and show compliance score, overdue/pending obligations and recent Malaysia regulatory updates.
2. Click "Trigger Scrape" or go to Documents where `REG-DEMO0001` already has pending Malaysia diffs.
3. In Documents, review three proposed changes: breach escalation, high-risk EDD approval and PDPA/KYC data handling.
4. Accept one diff, reject one diff, and show the audit trail.
5. Go to KYC, create a high-risk client, run all checks, and show that approval is blocked until screening and confidence requirements are met.

## Good Feature Additions

- Malaysia obligation generator: upload licence conditions or policy text, then generate a compliance calendar with owners and review frequency.
- Evidence vault: attach screenshots, PDFs, board minutes and KYC evidence to each obligation or diff.
- Board pack export: one-click monthly compliance report with obligations, incidents, KYC exceptions and regulatory changes.
- MyKad / company number validation: lightweight format checks for demo realism without integrating government systems.
- Risk heatmap: show KYC, obligations and regulatory updates by risk area: AML/CFT, PDPA, conduct, outsourcing, capital, cyber.

## Drop For Now

- Form auto-fill. The old form module has been removed; only add it back if mapped to a verified Malaysia-native SC/BNM/LFSA submission template.
- Deep live scraping of every regulator page. Use deterministic seed updates plus generic scraping for the POC.
- Voice commands/alerts. Strong agentic flourish, but keep type fallback and a pre-recorded clip because room noise or Wi-Fi can break live STT.
- Full Slack dual-bot setup. Keep it optional; the web app is enough for the judging flow.
- Production legal accuracy for filing deadlines. Use clearly labelled illustrative obligations unless a Malaysian compliance SME validates exact dates.

## Risk Notes

- This branch is suitable for hackathon demonstration, not production compliance.
- BNM and SC Malaysia requirements depend on the actual licence, activity scope, client types and fund structures.
- Any commercial pilot needs review by a Malaysian compliance/legal practitioner before real deployment.
