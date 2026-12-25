"""Command-line entry point: python3 -m renttrace INPUT --output-dir OUTPUT."""

import argparse
import json
from pathlib import Path
import sys

from .audit import audit_ledger, load_ledger
from .report import render_report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Reconcile rental payments and explain discrepancies.")
    parser.add_argument("ledger", type=Path, help="Source JSON ledger")
    parser.add_argument("--output-dir", type=Path, default=Path("output"), help="Report destination")
    args = parser.parse_args(argv)

    try:
        report = audit_ledger(load_ledger(args.ledger))
        html = render_report(report)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        (args.output_dir / "audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        (args.output_dir / "audit.html").write_text(html, encoding="utf-8")
    except (OSError, ValueError) as error:
        print(f"RentTrace: {error}", file=sys.stderr)
        return 1

    summary = report["summary"]
    print(f"{report['portfolio']} | {report['period']}")
    print(f"Expected:    {summary['expected']:,} KZT")
    print(f"Matched:     {summary['matched_received']:,} KZT")
    print(f"Outstanding: {summary['outstanding']:,} KZT")
    print(f"Overpaid:    {summary['overpaid']:,} KZT")
    print(f"Unmatched:   {summary['unmatched_received']:,} KZT")
    print(f"Reports: {args.output_dir / 'audit.json'} and {args.output_dir / 'audit.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
