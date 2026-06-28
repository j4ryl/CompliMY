# Scraping Study: SC Malaysia and BNM

## What changed

CompliMY should not claim that it deeply parses every Malaysia regulator PDF. For the POC, the strongest defensible scope is:

- Deterministically scrape SC Malaysia guideline listings and selected detail pages.
- Use better PDF text extraction for the few fund-management documents that matter.
- Treat BNM as partially protected by AWS WAF from server-side scrapers and keep curated fallback coverage for demo reliability.

## SC Malaysia

SC's `https://www.sc.com.my/regulation/guidelines` page does not render guideline rows as normal server-side HTML. The visible list is driven by an embedded JavaScript object, `$X.PPG`, with records such as:

- `regulation/guidelines/fund-management`
- `regulation/guidelines/amla`
- `regulation/guidelines/conduct-for-capital-market-intermediaries`

The scraper now parses that embedded object directly, so we can collect SC guideline records without Selenium.

For the POC, focused deep scraping is limited to:

- Guidelines on Compliance Function for Fund Management Companies
- SC AML/CFT/CPF guidelines for reporting institutions in the capital market
- Guidelines on Conduct for Capital Market Intermediaries

This is enough to demonstrate the regulatory-change workflow for a CMSL fund manager without pretending to cover the whole regulator corpus.

## BNM

The old `https://www.bnm.gov.my/regulatory-documents` URL redirects to BNM home in a JS-capable browser. The current standards page is:

- `https://www.bnm.gov.my/banking-islamic-banking`

Plain server-side `curl`/`httpx` receives an AWS WAF JavaScript challenge from BNM in this environment. A browser can pass the challenge and see the page, but the backend scraper should not rely on that for the hackathon POC unless we introduce a dedicated browser-fetch worker.

For now, the scraper detects block/challenge HTML and avoids ingesting it as regulatory content. BNM coverage remains represented by curated seed items and source links.

## PDF Extraction Boundary

`pypdf` alone loses too much layout structure for regulatory PDFs. The scraper now prefers PyMuPDF block extraction and falls back to `pypdf`. This is still not a full paragraph-level legal parser; it is a better text layer for AI impact assessment.

The pitch boundary should be:

> We deeply parse the core fund-management compliance documents where paragraph-level accuracy matters. For long-tail circulars or protected sites, we surface source-linked alerts and route edge cases to human review instead of over-claiming full automation.

## Drop For POC

- Full BNM automated crawling through WAF.
- OCR/vision extraction for scanned PDFs.
- Whole-corpus paragraph-level diffing across every SC/BNM document.

## Keep For POC

- Focused SC detail-page scraping.
- Source-linked BNM seed coverage.
- PyMuPDF-first extraction.
- Human-review wording in the demo and README.
