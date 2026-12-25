import copy
import json
from pathlib import Path
import tempfile
import unittest

from renttrace.audit import audit_ledger, load_ledger
from renttrace.report import render_report


def ledger(invoices=None, payments=None):
    return {
        "portfolio": "Test portfolio",
        "period": "2026-12",
        "invoices": invoices if invoices is not None else [],
        "payments": payments if payments is not None else [],
    }


def invoice(invoice_id="INV-1", amount=100):
    return {"invoice_id": invoice_id, "property": "Unit 1", "expected": amount}


def payment(payment_id="PAY-1", invoice_id="INV-1", amount=100):
    return {"payment_id": payment_id, "invoice_id": invoice_id, "amount": amount}


class AuditTests(unittest.TestCase):
    def test_exact_payment(self):
        report = audit_ledger(ledger([invoice()], [payment()]))
        self.assertEqual(report["invoices"][0]["status"], "SETTLED")
        self.assertEqual(report["summary"]["coverage_pct"], 100.0)

    def test_missing_payment(self):
        report = audit_ledger(ledger([invoice()]))
        self.assertEqual(report["invoices"][0]["status"], "MISSING")
        self.assertEqual(report["summary"]["outstanding"], 100)

    def test_partial_payment(self):
        report = audit_ledger(ledger([invoice()], [payment(amount=40)]))
        self.assertEqual(report["invoices"][0]["status"], "PARTIAL")
        self.assertEqual(report["summary"]["outstanding"], 60)

    def test_split_payments_match_one_invoice(self):
        report = audit_ledger(ledger([invoice()], [
            payment("PAY-1", amount=45), payment("PAY-2", amount=55)
        ]))
        self.assertEqual(report["invoices"][0]["status"], "SETTLED")
        self.assertEqual(len(report["invoices"][0]["evidence"]), 2)

    def test_overpayment_cannot_hide_missing_rent(self):
        report = audit_ledger(ledger(
            [invoice(), invoice("INV-2")], [payment(amount=200)]
        ))
        summary = report["summary"]
        self.assertEqual(summary["net_variance"], 0)
        self.assertEqual(summary["outstanding"], 100)
        self.assertEqual(summary["overpaid"], 100)
        self.assertEqual(summary["coverage_pct"], 50.0)

    def test_duplicate_payment_is_not_counted_twice(self):
        report = audit_ledger(ledger([invoice()], [payment(), payment()]))
        self.assertEqual(report["summary"]["matched_received"], 100)
        self.assertEqual(report["incidents"][0]["kind"], "DUPLICATE")

    def test_conflicting_payment_keeps_first_valid_record(self):
        report = audit_ledger(ledger([invoice()], [payment(amount=50), payment(amount=100)]))
        self.assertEqual(report["summary"]["matched_received"], 50)
        self.assertEqual(report["incidents"][0]["kind"], "CONFLICT")

    def test_invalid_payment_does_not_reserve_payment_id(self):
        report = audit_ledger(ledger([invoice()], [payment(amount="100"), payment()]))
        self.assertEqual(report["summary"]["matched_received"], 100)
        self.assertEqual(report["incidents"][0]["kind"], "INVALID")

    def test_non_positive_or_non_integer_amounts_are_invalid(self):
        bad_amounts = [True, False, 0, -5, 2.5, "100", None]
        report = audit_ledger(ledger([invoice()], [
            payment(str(index), amount=value) for index, value in enumerate(bad_amounts)
        ]))
        self.assertEqual(report["summary"]["matched_received"], 0)
        self.assertEqual(report["summary"]["incident_counts"]["INVALID"], len(bad_amounts))

    def test_unmatched_payment_is_not_applied(self):
        report = audit_ledger(ledger([invoice()], [payment(invoice_id="OTHER")]))
        self.assertEqual(report["summary"]["matched_received"], 0)
        self.assertEqual(report["summary"]["unmatched_received"], 100)
        self.assertEqual(report["summary"]["unique_received"], 100)

    def test_empty_ledger(self):
        report = audit_ledger(ledger())
        self.assertIsNone(report["summary"]["coverage_pct"])
        self.assertEqual(report["summary"]["outstanding"], 0)

    def test_invalid_invoices_fail_explicitly(self):
        with self.assertRaises(ValueError):
            audit_ledger(ledger([invoice(amount=True)]))
        with self.assertRaises(ValueError):
            audit_ledger(ledger([invoice(), invoice()]))

    def test_input_is_not_mutated(self):
        data = ledger([invoice()], [payment()])
        original = copy.deepcopy(data)
        self.assertEqual(audit_ledger(data), audit_ledger(data))
        self.assertEqual(data, original)

    def test_malformed_schema_fails_explicitly(self):
        for data in (None, [], {"portfolio": "x", "period": "x", "invoices": {}, "payments": []}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                audit_ledger(data)

    def test_malformed_json_loads_as_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text('{"unclosed":', encoding="utf-8")
            with self.assertRaises(json.JSONDecodeError):
                load_ledger(path)

    def test_demo_ledger_reconciliation_invariants(self):
        fixture = Path(__file__).resolve().parents[1] / "data" / "portfolio.json"
        report = audit_ledger(load_ledger(fixture))
        summary = report["summary"]
        self.assertEqual(summary["invoice_count"], 20)
        self.assertEqual(summary["expected"], 6_375_000)
        self.assertEqual(summary["matched_received"], 5_585_000)
        self.assertEqual(summary["outstanding"], 840_000)
        self.assertEqual(summary["overpaid"], 50_000)
        self.assertEqual(summary["unmatched_received"], 100_000)
        self.assertEqual(summary["unique_received"], summary["matched_received"] + summary["unmatched_received"])
        self.assertEqual(summary["net_variance"], summary["overpaid"] - summary["outstanding"])
        self.assertEqual(summary["incident_counts"], {
            "DUPLICATE": 1, "CONFLICT": 1, "UNMATCHED": 1, "INVALID": 1
        })

    def test_report_escapes_untrusted_html(self):
        data = ledger([{"invoice_id": "INV-1", "property": "<script>alert(1)</script>", "expected": 100}])
        data["portfolio"] = "<img src=x onerror=alert(1)>"
        html = render_report(audit_ledger(data))
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertNotIn("<img src=x onerror=alert(1)>", html)
        self.assertIn("data-status=\"MISSING\"", html)


if __name__ == "__main__":
    unittest.main()
