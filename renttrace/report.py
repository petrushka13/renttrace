"""Render an offline, dependency-free HTML report from the audit dictionary."""

from html import escape
from pathlib import Path
from string import Template


def money(amount):
    return f"{amount:,} ₸" if amount is not None else "—"


def sign_money(amount):
    return f"{'+' if amount > 0 else ''}{money(amount)}"


def invoice_rows(invoices):
    rows = []
    for item in invoices:
        status = item["status"]
        payments = "".join(
            f"<li><code>{escape(payment['payment_id'])}</code> · row {payment['source_row']} · "
            f"{money(payment['amount'])}</li>"
            for payment in item["evidence"]
        ) or "<li>No matched payments.</li>"
        evidence = (
            f"<details><summary>View evidence</summary><ul>{payments}</ul>"
            f"<p>{escape(item['action'])}</p></details>"
        )
        rows.append(f"""
        <tr data-status="{status}">
          <td><strong>{escape(item['property'])}</strong><small>{escape(item['invoice_id'])}</small></td>
          <td><span class="status {status.lower()}">{status.title()}</span></td>
          <td class="num">{money(item['expected'])}</td>
          <td class="num">{money(item['received'])}</td>
          <td class="num variance {status.lower()}">{sign_money(item['variance'])}</td>
          <td>{evidence}</td>
        </tr>""")
    return "".join(rows)


def incident_cards(incidents):
    cards = []
    for item in incidents:
        kind = item["kind"].lower()
        cards.append(f"""
        <article class="incident {kind}">
          <div class="incident-head">
            <span class="status {kind}">{escape(item['kind'].title())}</span>
            <strong>{money(item['amount'])}</strong>
          </div>
          <h3>{escape(item['reference'])}</h3>
          <p>{escape(item['detail'])}</p>
          <p class="action">{escape(item['action'])}</p>
        </article>""")
    return "".join(cards) or '<p class="empty">No source incidents detected.</p>'


def render_report(report):
    summary = report["summary"]
    coverage = summary["coverage_pct"]
    template = Template(
        Path(__file__).with_name("report_template.html").read_text(encoding="utf-8")
    )
    return template.substitute(
        portfolio=escape(report["portfolio"]),
        period=escape(report["period"]),
        expected=money(summary["expected"]),
        matched=money(summary["matched_received"]),
        outstanding=money(summary["outstanding"]),
        overpaid=money(summary["overpaid"]),
        unmatched=money(summary["unmatched_received"]),
        unique_received=money(summary["unique_received"]),
        net=sign_money(summary["net_variance"]),
        coverage=f"{coverage:.1f}%" if coverage is not None else "N/A",
        coverage_width=coverage if coverage is not None else 0,
        invoices=summary["invoice_count"],
        settled=summary["settled_count"],
        issues=summary["invoice_issue_count"],
        source_issues=summary["source_issue_count"],
        source_count=summary["source_payment_count"],
        accepted=summary["accepted_payment_count"],
        missing=summary["status_counts"].get("MISSING", 0),
        partial=summary["status_counts"].get("PARTIAL", 0),
        excess=summary["status_counts"].get("OVERPAID", 0),
        invoice_rows=invoice_rows(report["invoices"]),
        incident_cards=incident_cards(report["incidents"]),
    )
