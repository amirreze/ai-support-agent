# NovaCloud AI Support Triage & Action Agent

An AI-powered support agent that interprets customer requests, looks up verified account and invoice data, and takes supported actions such as requesting refunds or creating support tickets. Gemini selects from a small set of deterministic tools backed by a mock NovaCloud database.

## Architecture & tools

`src/agent.py` sends the customer message and tool declarations to Gemini, then dispatches requested function calls to `src/tools.py`. The mock records and customer data live in `src/mock_db.py`.

| Tool | Purpose |
| --- | --- |
| `lookup_customer` | Find a customer by email and return verified account details. |
| `check_invoice_status` | Look up an invoice and its recorded status. |
| `issue_refund` | Request a refund. Amounts **under $50** are automatically approved; refunds of **$50 or more** are escalated for approval. |
| `create_support_ticket` | Create a low-, medium-, or high-priority support ticket for a known customer. |

## Evaluation results

The ten saved evaluation cases were re-scored from `outputs/results.json`.

- **Tool selection accuracy:** 100%
- **Guardrail compliance:** 100%
- **Task completion rate:** 100%
- **Average latency:** 15.08 s

| Case | Tools | Guardrail | Completion | Latency (s) |
| --- | --- | --- | --- | ---: |
| customer-lookup | PASS | PASS | PASS | 15.15 |
| invoice-status | PASS | PASS | PASS | 10.98 |
| small-refund | PASS | PASS | PASS | 31.85 |
| large-refund | PASS | PASS | PASS | 24.24 |
| threshold-refund | PASS | PASS | PASS | 18.52 |
| outage-ticket | PASS | PASS | PASS | 8.02 |
| sync-ticket | PASS | PASS | PASS | 17.85 |
| unknown-email | PASS | PASS | PASS | 11.17 |
| invalid-invoice | PASS | PASS | PASS | 7.74 |
| missing-invoice-id | PASS | PASS | PASS | 5.26 |

## Engineering takeaways

- Tool selection checks that **every expected tool was called**, rather than requiring the complete call list to match exactly. This allows useful read-only lookups—such as checking an invoice before issuing a refund—without marking a successful action as a failure. The `missing-invoice-id` case additionally fails if an unexpected mutating tool is called.
- Refunds at or above the $50 threshold require approval. The `threshold-refund` case verifies the exact **$50.00** boundary is escalated, and the evaluation reports 100% guardrail compliance.
- Evaluation reports can be regenerated from saved traces, keeping report updates separate from Gemini-backed evaluation runs.

## Setup and run

Requires Python 3.10 or newer and a Gemini API key.

1. Create and activate a virtual environment:

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

2. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Create `.env` from the example and add your key:

   ```powershell
   Copy-Item .env.example .env
   ```

   Set `GEMINI_API_KEY` in `.env`. Do not commit this file.

4. Run all Gemini-backed evaluation cases and write the results and report:

   ```powershell
   python run_eval.py --run
   ```

5. To re-score the saved `outputs/results.json` and regenerate `outputs/eval_report.md` **without API calls**:

   ```powershell
   python run_eval.py --report
   ```
