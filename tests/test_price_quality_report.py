from quantedge.data.render_price_quality_report import render_price_quality_report


def test_price_quality_report_uses_real_markdown_line_breaks():
    report = render_price_quality_report({
        "rows_audited": 12,
        "extreme_moves": 3,
        "corporate_action_matched_moves": 1,
        "unexplained_moves": 2,
        "quarantined_tickers": ["ABC.NS", "XYZ.NS"],
    })

    assert report.splitlines() == [
        "# Price quality audit",
        "",
        "- Rows audited: 12",
        "- Extreme moves: 3",
        "- Corporate-action matched: 1",
        "- Unexplained moves: 2",
        "- Quarantined tickers: ABC.NS, XYZ.NS",
    ]
    assert r"\n" not in report
    assert report.endswith("\n")


def test_price_quality_report_renders_empty_quarantine():
    report = render_price_quality_report({
        "rows_audited": 0,
        "extreme_moves": 0,
        "corporate_action_matched_moves": 0,
        "unexplained_moves": 0,
        "quarantined_tickers": [],
    })

    assert "- Quarantined tickers: None" in report
