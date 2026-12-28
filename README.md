# FastFlow Automation Studio

> **B2B Lead Cleaning & Bounce-Risk Audit • Instant Quote & Invoice Calculator • Production n8n Workflows**

🌐 **Live Website & Interactive Demos**: https://fastflow-automation-studio-765206858050.asia-east1.run.app  
- **Try Live Lead Auditor (+ MX/DNS check)**: https://fastflow-automation-studio-765206858050.asia-east1.run.app/lead-audit  
- **Try Live Instant Quote Calculator**: https://fastflow-automation-studio-765206858050.asia-east1.run.app/quote-studio

![B2B Lead Cleaning and Audit](public/assets/gig1_lead_cleaning.jpg)

![Instant Quote Calculator and n8n](public/assets/gig2_quote_automation.jpg)

## What's Inside

1. **Interactive Web Suite (`server.js` + `public/`)** — Zero-dependency Node.js web application featuring:
   - **Landing & Pricing Showcase** (`/`)
   - **B2B Lead Audit & ROI Studio** (`/lead-audit`) — CSV drag-and-drop, multi-key deduplication (email, phone, company+domain), email typo auto-recovery (`gmial.com → gmail.com`), disposable domain filtering, Tier A/B/C lead scoring, and **live server-side MX/DNS domain verification** (`POST /api/check-dns`).
   - **Instant Quote & Invoice Generator** (`/quote-studio`) — 3 industry presets (*Auto Detailing*, *Commercial Cleaning*, *AI Automation Agency*), live custom branding, deposit/tax calculator, printable PDF estimate, and structured **n8n / CRM Webhook JSON export**.
2. **Zero-Dependency Python CLI (`tools/lead_audit_engine.py`)** — Batch CSV lead cleaning, `--check-dns` domain resolution, and automated Markdown client audit report generation.
3. **Importable n8n Workflow Template (`templates/n8n_vn_order_sepay_zalo_template.json`)** — Webhook payment reconciliation → Google Sheets lookup/update → mismatch alerting via Telegram/Zalo.

## Quick Local Run

```bash
npm start
# Open http://localhost:8080
```

Run the Python batch lead cleaner CLI:

```bash
python3 tools/lead_audit_engine.py tools/sample_messy_leads.csv --check-dns --out-dir ./demo_output
```

## Services & Contact

- **Lead List Cleanup & Audit**: Fixed flat-rate delivery in 12–24h (`$15–$45`).
- **Custom Instant Quote Calculator / Starter n8n Workflow**: Fixed flat-rate delivery in 24–48h (`$95–$150`).
- **Custom Python Data Pipelines & Full Ops Automation**: Custom quote (`$245+`).
- **Direct Inquiry**: `hiep1882002@gmail.com`
