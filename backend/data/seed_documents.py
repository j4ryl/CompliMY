"""
Seed documents with Malaysia-specific demo content for the editor.
"""
from datetime import datetime, timezone


_DOC_001_PARAS = [
    (1, "MALAYSIAN CMSL FUND MANAGEMENT COMPLIANCE MANUAL"),
    (0, "Sample / illustrative version for NexHack 2026 POC use only. This is not legal advice."),
    (2, "Compliance Undertaking"),
    (0, "All personnel must read this Compliance Manual, understand their obligations, and acknowledge acceptance to the Compliance Officer."),
    (0, "I confirm that I have received, read and understood this Compliance Manual and will comply with the policies, procedures and regulatory obligations described in it."),
    (0, "Signature: ____________________\nDate: _______________\nName: ____________________"),
    (2, "DEFINITIONS"),
    (0, "\"CompliMY Capital\" or \"the Company\" refers to CompliMY Capital Management Sdn. Bhd.\n\"AML/CFT\" means anti-money laundering, countering financing of terrorism and targeted financial sanctions controls.\n\"AMLA\" refers to the Anti-Money Laundering, Anti-Terrorism Financing and Proceeds of Unlawful Activities Act 2001.\n\"BNM\" refers to Bank Negara Malaysia.\n\"CMSA\" refers to the Capital Markets and Services Act 2007.\n\"CMSL\" refers to a Capital Markets Services Licence.\n\"CO\" refers to the Compliance Officer.\n\"MyKad\" refers to the Malaysian national identity card.\n\"PDPA\" refers to the Personal Data Protection Act 2010.\n\"PEP\" means a politically exposed person.\n\"SC Malaysia\" refers to the Securities Commission Malaysia.\n\"STR\" means suspicious transaction report."),
    (2, "CHAPTER 1: APEX MY AND COMPLIANCE"),
    (3, "1.1 Compliance Position"),
    (0, "CompliMY Capital is a Malaysian Capital Markets Services Licensee for fund management. Compliance culture, client trust and auditability are treated as core operating requirements."),
    (3, "1.2 Responsibility for Compliance"),
    (0, "Ultimate responsibility rests with the Board, CEO and senior management. The Compliance Officer maintains the compliance calendar, regulatory change log, KYC evidence, breach register and audit trail."),
    (3, "1.3 Breaches of Compliance"),
    (0, "All suspected breaches must be reported to the Compliance Officer within one business day. Material breaches are escalated to senior management and reported to the relevant regulator where required."),
    (3, "1.4 Whistleblowing"),
    (0, "Personnel may raise concerns about misconduct, market abuse, bribery, fraud, data misuse or AML/CFT weakness without retaliation. Concerns are logged and investigated confidentially."),
    (2, "CHAPTER 2: LICENSING AND GOVERNANCE"),
    (3, "2.1 Corporate Licence"),
    (0, "CompliMY Capital holds a CMSL for fund management under the CMSA. Regulated activities must remain within the licence scope approved by SC Malaysia."),
    (3, "2.2 Permitted Business"),
    (0, "CompliMY Capital provides fund management services to eligible investors and collective investment vehicles permitted under Malaysian capital markets laws, SC Malaysia guidelines and the fund documents."),
    (3, "2.3 Fit and Proper Expectations"),
    (0, "Directors, responsible persons, licensed representatives and key control function holders must remain fit and proper. The assessment considers honesty, integrity, reputation, competence, capability and financial soundness."),
    (3, "2.4 Notifications"),
    (0, "Changes to regulated activities, key personnel, address, ownership, control functions or material outsourcing arrangements are reviewed by Compliance before submission to SC Malaysia or other authorities where required."),
    (2, "CHAPTER 3: ONGOING REGULATORY OBLIGATIONS"),
    (3, "3.1 Compliance Calendar"),
    (0, "The Compliance Officer maintains a Malaysia obligations calendar covering SC Malaysia filings, BNM/AMLA obligations, Companies Commission of Malaysia corporate filings, tax deadlines, internal attestations and board reporting."),
    (3, "3.2 Capital and Financial Resources"),
    (0, "The CFO and Compliance Officer monitor capital, liquidity and financial resources against the Company's licence conditions and board-approved risk appetite. Potential shortfalls are escalated immediately."),
    (3, "3.3 External Audit"),
    (0, "Annual financial statements and compliance records are prepared for external audit. Audit findings are tracked to closure with named owners and target dates."),
    (3, "3.4 Technology and Outsourcing"),
    (0, "Technology vendors, cloud services and outsourced functions are subject to due diligence, data protection review, business continuity requirements, access controls and periodic reassessment."),
    (2, "CHAPTER 4: INVESTMENT COMPLIANCE"),
    (3, "4.1 Best Execution"),
    (0, "CompliMY Capital takes reasonable care to achieve fair execution outcomes for client portfolios, considering price, cost, speed, likelihood of execution and any client-specific instruction."),
    (3, "4.2 Aggregation and Allocation"),
    (0, "Client orders may be aggregated only where fair to participating clients. Allocations must follow the pre-approved allocation methodology and be documented."),
    (3, "4.3 Investment Limits"),
    (0, "Portfolio limits, concentration limits, mandate restrictions and Shariah or ESG screens where applicable are monitored before and after trade execution."),
    (2, "CHAPTER 5: BRIBERY AND CORRUPTION"),
    (3, "5.1 Anti-Corruption"),
    (0, "Personnel must not offer, request or accept gratification intended to improperly influence a business decision. CompliMY Capital maintains a zero-tolerance stance consistent with Malaysian anti-corruption expectations."),
    (3, "5.2 Gifts and Entertainment"),
    (0, "Cash and cash-equivalent gifts are prohibited. Non-cash gifts or entertainment above MYR 500 require prior Compliance approval and must be recorded in the gifts register."),
    (3, "5.3 Conflicts of Interest"),
    (0, "Personnel must disclose conflicts on joining, annually, and whenever a new conflict arises. Conflicts are managed through avoidance, disclosure, information barriers or senior management approval."),
    (2, "CHAPTER 6: MARKET ABUSE AND INSIDER DEALING"),
    (0, "False trading, market manipulation, misleading statements, front running, misuse of inside information and improper tipping are prohibited. Suspected market misconduct is escalated to Compliance immediately."),
    (3, "6.1 Inside Information"),
    (0, "Inside information is specific, non-public information that would reasonably be expected to affect the price or value of securities or derivatives. Personnel must not trade, advise others to trade, or disclose the information except through approved channels."),
    (2, "CHAPTER 7: RECORD KEEPING AND DATA PROTECTION"),
    (0, "Corporate, client, AML/CFT, investment and audit records are retained for the period required by applicable law and internal policy. Records must be accurate, complete, retrievable and protected against unauthorised alteration."),
    (3, "7.1 Personal Data"),
    (0, "Personal data, including MyKad/passport details, address, contact information, financial data and beneficial ownership information, is collected only for legitimate business and regulatory purposes. Processing must follow PDPA notice, consent, access, security, retention and disclosure principles."),
    (3, "7.2 Cross-Border Transfers"),
    (0, "Client data may be transferred outside Malaysia only after Compliance reviews legal basis, safeguards, vendor controls and client notice requirements."),
    (2, "CHAPTER 8: AML/CFT AND SANCTIONS"),
    (3, "8.1 Customer Due Diligence"),
    (0, "CDD is completed before establishing a business relationship. Individuals require name, MyKad/passport, address, date of birth, nationality, occupation, source of funds and source of wealth. Corporates require registration details, directors, authorised signatories, beneficial owners, ownership/control structure and source of funds."),
    (3, "8.2 Enhanced Due Diligence"),
    (0, "EDD applies to PEPs, higher-risk jurisdictions, complex structures, adverse media, unusual transaction patterns, high-value relationships and clients with unclear source of wealth. Senior management approval is required before onboarding high-risk clients."),
    (3, "8.3 Ongoing Monitoring"),
    (0, "Client risk ratings are refreshed periodically and when trigger events occur. Low-risk clients are reviewed at least every three years, medium-risk clients every two years and high-risk clients at least annually."),
    (3, "8.4 Suspicious Transaction Reporting"),
    (0, "Suspicious activity must be escalated to the Compliance Officer immediately. The Compliance Officer evaluates whether an STR should be submitted to the Financial Intelligence and Enforcement Department of BNM and records the decision rationale."),
    (3, "8.5 Targeted Financial Sanctions"),
    (0, "Customers, beneficial owners, directors and connected parties are screened against sanctions, terrorism financing, proliferation financing, PEP and adverse media sources. Positive or unresolved matches cannot be approved without Compliance sign-off."),
    (2, "CHAPTER 9: COMPLAINTS"),
    (0, "Complaints are logged, acknowledged, investigated and closed with evidence. Material complaints and recurring themes are reported to senior management and reflected in control improvements."),
    (2, "CHAPTER 10: REVIEW AND UPDATE"),
    (0, "This manual is reviewed at least annually and whenever a material regulatory update is identified. CompliMY may propose paragraph-level amendments, but Compliance must review and approve all changes before adoption."),
]


_DOC_002_PARAS = [
    (1, "MALAYSIAN CMSL FUND MANAGEMENT RISK MANAGEMENT FRAMEWORK"),
    (0, "Sample / illustrative version for NexHack 2026 POC use only. This is not legal advice."),
    (2, "CHAPTER 1: INTRODUCTION"),
    (3, "1.1 Purpose"),
    (0, "This framework defines CompliMY Capital's approach to identifying, measuring, monitoring and controlling material risks in a Malaysian CMSL fund management business."),
    (3, "1.2 Regulatory Context"),
    (0, "The framework is designed for a fund manager regulated by SC Malaysia and operating under Malaysian capital markets, AML/CFT, data protection, company law and tax obligations."),
    (2, "CHAPTER 2: RISK CATEGORIES"),
    (3, "2.1 Market Risk"),
    (0, "Market risk covers adverse changes in equity, fixed income, currency, commodity and fund valuation factors. Portfolio stress testing is performed monthly and after material market events."),
    (3, "2.2 Credit and Counterparty Risk"),
    (0, "Counterparty exposure limits are approved by the Risk Committee. Exceptions require documented justification, senior approval and follow-up remediation."),
    (3, "2.3 Liquidity Risk"),
    (0, "Liquidity risk is monitored at both manager and fund level. Open-ended funds must consider redemption terms, asset liquidity, concentration and stress scenarios."),
    (3, "2.4 Operational Risk"),
    (0, "Operational incidents, trade errors, system outages, fraud indicators and control failures are logged, assessed and tracked to closure."),
    (3, "2.5 Compliance Risk"),
    (0, "Compliance risk is monitored through obligations tracking, regulatory change assessment, KYC controls, internal attestations and periodic compliance testing."),
    (3, "2.6 Data and Cyber Risk"),
    (0, "Systems handling client, portfolio or KYC data require access control, multi-factor authentication where practical, logging, backup, vulnerability management and incident response procedures."),
    (2, "CHAPTER 3: GOVERNANCE"),
    (3, "3.1 Board and Senior Management"),
    (0, "The Board approves the risk appetite and receives periodic risk and compliance reporting. Senior management owns remediation of material issues."),
    (3, "3.2 Risk Committee"),
    (0, "The Risk Committee reviews exposures, breaches, liquidity, incidents, outsourcing risks, cyber issues and regulatory change impact at least quarterly."),
    (3, "3.3 Three Lines of Defence"),
    (0, "Business teams own day-to-day risks, Compliance and Risk provide challenge and monitoring, and audit provides independent assurance."),
    (2, "CHAPTER 4: LIMITS AND ESCALATION"),
    (3, "4.1 Investment Limits"),
    (0, "Maximum single position: 20% of fund NAV unless mandate permits otherwise.\nMaximum sector concentration: 40% of fund NAV.\nMaximum country concentration outside Malaysia: 30% of fund NAV unless approved.\nMinimum portfolio liquidity: 50% of NAV realisable within five business days for liquid strategies."),
    (3, "4.2 Breach Escalation"),
    (0, "Risk limit breaches must be reported to the CIO and Compliance Officer within one business day. Material breaches require a remediation plan and Risk Committee reporting."),
    (2, "CHAPTER 5: BUSINESS CONTINUITY"),
    (0, "CompliMY Capital maintains a business continuity plan covering technology outage, market disruption, office inaccessibility, key person dependency, vendor failure and cyber incident scenarios. Tests are performed at least annually."),
    (2, "CHAPTER 6: OUTSOURCING AND THIRD PARTIES"),
    (0, "Material vendors are approved before onboarding and reviewed periodically. Contracts must include confidentiality, audit rights, incident notification, service levels, data protection and termination provisions."),
    (2, "CHAPTER 7: REGULATORY INCIDENTS"),
    (0, "Material regulatory, cyber, AML/CFT, privacy and client-impacting incidents are escalated to senior management and assessed for notification to SC Malaysia, BNM, the Personal Data Protection Commissioner or other authorities as applicable."),
    (2, "CHAPTER 8: REVIEW"),
    (0, "This framework is reviewed annually or when there is a material change in business model, investment strategy, outsourcing, technology, regulation or risk profile."),
]


def _build_content(paras):
    lines = []
    for level, text in paras:
        prefix = {1: "# ", 2: "## ", 3: "### "}.get(level, "")
        lines.append(f"{prefix}{text}")
    return "\n".join(lines)


DOCUMENTS = [
    {
        "id": "DOC-001",
        "title": "Malaysia Compliance Manual",
        "doc_type": "policy",
        "description": "Master compliance manual for CompliMY Capital Management Sdn. Bhd.",
        "content": _build_content(_DOC_001_PARAS),
    },
    {
        "id": "DOC-002",
        "title": "Malaysia Risk Framework",
        "doc_type": "framework",
        "description": "Enterprise risk management framework for CompliMY Capital Management Sdn. Bhd.",
        "content": _build_content(_DOC_002_PARAS),
    },
]


def run(conn):
    """Insert seed documents if they do not already exist."""
    now = datetime.now(timezone.utc).isoformat()

    for doc in DOCUMENTS:
        existing = conn.execute(
            "SELECT id FROM documents WHERE id = ?", (doc["id"],)
        ).fetchone()

        if not existing:
            conn.execute(
                """INSERT INTO documents (id, title, doc_type, description, content, version, last_updated, updated_by)
                   VALUES (?, ?, ?, ?, ?, 1, ?, 'seed')""",
                (doc["id"], doc["title"], doc["doc_type"], doc["description"], doc["content"], now),
            )

    conn.commit()
    print("Seed documents: inserted successfully.")
