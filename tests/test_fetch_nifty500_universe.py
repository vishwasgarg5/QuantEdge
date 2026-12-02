from pathlib import Path
import pandas as pd
from quantedge.universe.fetch_nifty500_universe import fetch_nifty500_universe

class Response:
    def __init__(self, payload): self.payload = payload
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return self.payload

def test_fetch_filters_eq_normalizes_symbols_and_snapshots(tmp_path):
    csv = b"Company,Symbol,Series\nA,AAA,EQ\nB,BBB,BE\n"
    frame, report = fetch_nifty500_universe(tmp_path / "snapshots", tmp_path / "latest.csv",
        as_of=pd.Timestamp("2025-01-15").date(), reader=lambda *a, **k: Response(csv))
    assert frame["Ticker"].tolist() == ["AAA.NS"]
    assert report["status"] == "official"
    assert Path(report["snapshot"]).exists()

def test_fetch_falls_back_to_latest_snapshot(tmp_path):
    root = tmp_path / "snapshots"
    root.mkdir()
    pd.DataFrame({"Symbol": ["OLD"], "Series": ["EQ"], "Ticker": ["OLD.NS"]}).to_csv(root / "nifty500_2024_12.csv", index=False)
    frame, report = fetch_nifty500_universe(root, tmp_path / "missing.csv",
        as_of=pd.Timestamp("2025-01-15").date(), reader=lambda *a, **k: (_ for _ in ()).throw(OSError("offline")))
    assert frame["Ticker"].tolist() == ["OLD.NS"]
    assert report["status"] == "fallback"
