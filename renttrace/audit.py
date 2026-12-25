"""Pure-Python reconciliation rules. No file I/O or external services."""

from collections import Counter
import json
from pathlib import Path


def load_ledger(path):
    """Deserialize a UTF-8 JSON ledger."""
    with Path(path).open(encoding="utf-8") as source:
        return json.load(source)


def valid_text(value):
    return isinstance(value, str) and bool(value.strip())


def valid_amount(value):
    # bool is a subclass of int; True is not a valid amount.
    return type(value) is int and value > 0


def validate_invoice(invoice):
    return (
        isinstance(invoice, dict)
        and valid_text(invoice.get("invoice_id"))
        and valid_text(invoice.get("property"))
        and valid_amount(invoice.get("expected"))
    )


def validate_payment(payment):
    return (
        isinstance(payment, dict)
        and valid_text(payment.get("payment_id"))
        and valid_text(payment.get("invoice_id"))
        and valid_amount(payment.get("amount"))
    )


def audit_ledger(ledger):
    """Reconcile one portfolio period; never mutate the input dictionary."""
    if not isinstance(ledger, dict):
        raise ValueError("Ledger must be a JSON object.")
    if not valid_text(ledger.get("portfolio")) or not valid_text(ledger.get("period")):
        raise ValueError("Ledger requires non-empty portfolio and period strings.")
    invoices = ledger.get("invoices")
    payments = ledger.get("payments")
    if not isinstance(invoices, list) or not isinstance(payments, list):
        raise ValueError("Ledger requires invoices and payments arrays.")

    invoice_index = {}
    for row, invoice in enumerate(invoices, start=1):
        if not validate_invoice(invoice):
            raise ValueError(f"Invalid invoice at row {row}.")
        invoice_id = invoice["invoice_id"]
        if invoice_id in invoice_index:
            raise ValueError(f"Duplicate invoice ID at row {row}: {invoice_id}")
        invoice_index[invoice_id] = invoice

    # One bucket per invoice; each valid unique payment is applied at most once.
    totals = {invoice_id: 0 for invoice_id in invoice_index}
    evidence = {invoice_id: [] for invoice_id in invoice_index}
    seen_payments = {}
    incidents = []
    unmatched_total = 0
    unique_total = 0
    accepted_count = 0

    for row, payment in enumerate(payments, start=1):
        if not validate_payment(payment):
            incidents.append({
                "kind": "INVALID",
                "reference": f"Payment row {row}",
                "amount": None,
                "detail": "Rejected: payment_id, invoice_id and a positive integer amount are required.",
                "action": "Review the source record and correct its format.",
            })
            continue

        payment_id = payment["payment_id"]
        invoice_id = payment["invoice_id"]
        amount = payment["amount"]

        if payment_id in seen_payments:
            previous = seen_payments[payment_id]
            conflict = (previous["invoice_id"], previous["amount"]) != (invoice_id, amount)
            incidents.append({
                "kind": "CONFLICT" if conflict else "DUPLICATE",
                "reference": payment_id,
                "amount": amount,
                "detail": f"Row {row} repeats payment ID from row {previous['row']}; first valid record retained.",
                "action": "Verify both source records before changing the ledger.",
            })
            continue

        seen_payments[payment_id] = {
            "row": row, "invoice_id": invoice_id, "amount": amount
        }
        accepted_count += 1
        unique_total += amount

        if invoice_id not in invoice_index:
            unmatched_total += amount
            incidents.append({
                "kind": "UNMATCHED",
                "reference": payment_id,
                "amount": amount,
                "detail": f"Row {row} references unknown invoice {invoice_id}; not applied to rent.",
                "action": "Identify the correct invoice or confirm the payment is unrelated.",
            })
            continue

        totals[invoice_id] += amount
        evidence[invoice_id].append({
            "payment_id": payment_id, "source_row": row, "amount": amount
        })

    results = []
    for invoice_id, invoice in invoice_index.items():
        expected = invoice["expected"]
        received = totals[invoice_id]
        variance = received - expected
        if received == 0:
            status = "MISSING"
            action = "Verify whether the payment is absent from the source ledger."
        elif received < expected:
            status = "PARTIAL"
            action = "Review the remaining balance and any agreed adjustment."
        elif received > expected:
            status = "OVERPAID"
            action = "Check whether the excess is an advance or a recording error."
        else:
            status = "SETTLED"
            action = "No reconciliation action needed."

        results.append({
            "invoice_id": invoice_id,
            "property": invoice["property"],
            "expected": expected,
            "received": received,
            "variance": variance,
            "status": status,
            "evidence": evidence[invoice_id],
            "action": action,
        })

    expected_total = sum(item["expected"] for item in results)
    matched_total = sum(item["received"] for item in results)
    outstanding = sum(max(0, -item["variance"]) for item in results)
    overpaid = sum(max(0, item["variance"]) for item in results)
    covered = expected_total - outstanding
    statuses = Counter(item["status"] for item in results)
    incident_counts = Counter(item["kind"] for item in incidents)

    summary = {
        "expected": expected_total,
        "matched_received": matched_total,
        "outstanding": outstanding,
        "overpaid": overpaid,
        "unmatched_received": unmatched_total,
        "unique_received": unique_total,
        "net_variance": matched_total - expected_total,
        "coverage_pct": round(100 * covered / expected_total, 1) if expected_total else None,
        "invoice_count": len(results),
        "source_payment_count": len(payments),
        "accepted_payment_count": accepted_count,
        "settled_count": statuses["SETTLED"],
        "invoice_issue_count": len(results) - statuses["SETTLED"],
        "source_issue_count": len(incidents),
        "status_counts": dict(statuses),
        "incident_counts": dict(incident_counts),
    }

    return {
        "portfolio": ledger["portfolio"],
        "period": ledger["period"],
        "summary": summary,
        "invoices": results,
        "incidents": incidents,
    }
