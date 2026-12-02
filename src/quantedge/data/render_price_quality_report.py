"""Render the daily price-quality audit as valid Markdown."""
from __future__ import annotations


def render_price_quality_report(summary: dict) -> str:
    """Return a Markdown report with real line separators and stable field order."""
    tickers = ", ".join(summary["quarantined_tickers"]) or "None"
    lines = [
        "# Price quality audit",
        "",
        f"- Rows audited: {summary['rows_audited']}",
        f"- Extreme moves: {summary['extreme_moves']}",
        f"- Corporate-action matched: {summary['corporate_action_matched_moves']}",
        f"- Unexplained moves: {summary['unexplained_moves']}",
        f"- Quarantined tickers: {tickers}",
    ]
    return "\n".join(lines) + "\n"
