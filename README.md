# RentTrace

[![Python tests](https://github.com/petrushka13/renttrace/actions/workflows/tests.yml/badge.svg)](https://github.com/petrushka13/renttrace/actions/workflows/tests.yml)

**Python 3.9+ · Zero dependencies · 19 automated tests**

**Find the discrepancy. Trace the evidence.**

RentTrace turns a rental ledger into an explainable reconciliation report. It
matches payment records to invoices, identifies gaps without double counting,
and generates an interactive, offline HTML audit with the source evidence for
each finding.

Built as a small, zero-dependency Python portfolio project using synthetic data.

## Why this exists

A portfolio can appear fully paid in aggregate while individual units still
have outstanding balances. Duplicate records and unallocated receipts can
mislead a simple revenue total. RentTrace reconciles each invoice independently,
then separates accounting differences from source-data problems.

## Demo: 20 fictional rental units

| Finding | Result |
|---|---:|
| Expected rent | 6,375,000 KZT |
| Unique matched receipts | 5,585,000 KZT |
| Gross outstanding rent | 840,000 KZT |
| Gross overpayments | 50,000 KZT |
| Unmatched receipts | 100,000 KZT |
| Net matched variance | −790,000 KZT |

The sample contains two missing invoices, one partial payment, one overpayment,
one duplicate payment, one conflicting duplicate, one unmatched payment, and
one malformed record. It also includes a legitimate split payment.

The outstanding balance and source incidents are **not additive losses**.
For example, a duplicate record is excluded from receipts, not counted as
additional outstanding rent.

## Run in 30 seconds

Requires Python 3.9 or later. No packages, API keys, accounts, or database.

```bash
python3 -m renttrace data/portfolio.json --output-dir output
```

Open `output/audit.html` in a browser. The report includes:

- Coverage and receipt reconciliation
- Invoice-level status filtering and search
- Expandable payment evidence with source-row references
- Source integrity incident cards
- JSON export and a print layout

The pre-generated example is available in [demo/](demo/). To view it offline,
download both files into the same directory and open `audit.html`.
GitHub itself displays the HTML source rather than running the report.

## How it works

```text
JSON ledger
    |
    v
Deserialize + validate invoice contract
    |
    v
Validate payments -> reject malformed rows
    |
    v
Deduplicate by payment ID -> flag duplicate/conflict
    |
    v
Match to invoice ID -> isolate unmatched receipts
    |
    v
Classify invoice balances -> aggregate metrics
    |
    +--> audit.json
    +--> audit.html
```

The core is a pure function: `audit_ledger(ledger)`. A dictionary indexes
invoices and tracks per-invoice totals. This keeps the matching work linear
in the number of invoices and payments, excluding JSON parsing and report
rendering. The application does not modify the input ledger.

### Input format

```json
{
  "portfolio": "Sample portfolio",
  "period": "2026-12",
  "invoices": [
    {"invoice_id": "INV-1", "property": "Unit 01", "expected": 320000}
  ],
  "payments": [
    {"payment_id": "PAY-1", "invoice_id": "INV-1", "amount": 200000},
    {"payment_id": "PAY-2", "invoice_id": "INV-1", "amount": 120000}
  ]
}
```

Amounts are positive integers in whole KZT; identifiers are exact,
case-sensitive strings. Multiple unique payments may settle one invoice.
Invalid or duplicate invoice IDs stop the audit because the expected ledger is
ambiguous. Invalid payment rows are flagged and skipped.

### Rules and invariants

- A payment ID contributes at most once; the first valid record is kept.
- Conflicting duplicates are flagged for review, not automatically resolved.
- An unmatched valid payment is included in unique receipts, not matched rent.
- Missing rent, partial payments and excess payments are computed per invoice.
- Coverage = (expected rent − gross outstanding) / expected rent.
- Matched variance = gross overpayments − gross outstanding.
- The system never claims an anomaly proves fraud or that a bank payment is absent.

## Repository structure

```text
renttrace/
  audit.py              # pure reconciliation engine
  report.py             # safe HTML rendering
  report_template.html  # offline report layout and filters
  __main__.py           # command-line interface
data/portfolio.json     # fictional input data
demo/audit.json         # pre-generated machine-readable report
demo/audit.html         # pre-generated interactive report
tests/                  # unit and CLI integration tests
docs/                   # static demo and AI-assisted learning log
```

## Quality

```bash
python3 -m unittest discover -s tests -v
```

The 19 tests cover normal payments, split payments, missing and partial
payments, duplicates and conflicts, invalid inputs, unmatched receipts, empty
ledgers, non-mutation, HTML escaping, and command-line output.

## Scope and limitations

This is an educational reconciliation prototype, not a production accounting
system. It audits a provided ledger snapshot for one period and one currency;
it does not import bank feeds, reconcile bank statements, authenticate users,
perform real payment actions or validate the reporting period against dates.
All bundled examples are synthetic. Verify findings against source records
before taking action.

## Development approach

AI-assisted implementation with an explicit focus on understanding core Python
logic, technical review, and reproducible tests. Contributions and independent
learning evidence are tracked in [docs/LEARNING.md](docs/LEARNING.md).
