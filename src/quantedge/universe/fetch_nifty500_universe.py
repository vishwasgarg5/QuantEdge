"""Fetch and snapshot the latest Nifty 500 EQ constituents."""
from __future__ import annotations
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen
from io import BytesIO
import pandas as pd

DEFAULT_URL = "https://www.niftyindices.com/Index_Constituent/ind_nifty500list.csv"

def fetch_nifty500_universe(snapshot_root, fallback_path, as_of=None, source_url=DEFAULT_URL, timeout=30, reader=None):
    """Fetch official EQ constituents; reuse the last saved snapshot on failure."""
    as_of = as_of or date.today()
    root, fallback = Path(snapshot_root), Path(fallback_path)
    request = Request(source_url, headers={"User-Agent": "Mozilla/5.0 QuantEdge research"})
    source_status = "official"
    try:
        fetch = reader or urlopen
        with fetch(request, timeout=timeout) as response:
            frame = pd.read_csv(BytesIO(response.read()))
        if not {"Symbol", "Series"}.issubset(frame.columns):
            raise ValueError("Unexpected official constituent schema")
        frame = frame.loc[frame["Series"].astype(str).str.upper().eq("EQ")].copy()
        frame["Symbol"] = frame["Symbol"].astype(str).str.strip().str.upper()
        frame = frame.loc[frame["Symbol"].str.fullmatch(r"[A-Z0-9&-]+", na=False)]
        frame["Ticker"] = frame["Symbol"] + ".NS"
        frame = frame.drop_duplicates("Symbol").sort_values("Symbol").reset_index(drop=True)
        if frame.empty:
            raise ValueError("Official source returned no EQ constituents")
        fallback.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(fallback, index=False)
    except Exception as exc:
        candidates = sorted(root.glob("*.csv")) if root.exists() else []
        source = candidates[-1] if candidates else fallback
        if not source.exists():
            raise RuntimeError("Nifty 500 source failed and no saved fallback exists") from exc
        frame = pd.read_csv(source)
        if "Ticker" not in frame and "Symbol" in frame:
            frame["Ticker"] = frame["Symbol"].astype(str).str.upper() + ".NS"
        if "Series" in frame:
            frame = frame.loc[frame["Series"].astype(str).str.upper().eq("EQ")]
        source_status = "fallback"
    root.mkdir(parents=True, exist_ok=True)
    snapshot = root / f"nifty500_{as_of:%Y_%m}.csv"
    frame.to_csv(snapshot, index=False)
    return frame.reset_index(drop=True), {"status": source_status, "snapshot": str(snapshot),
        "constituents": int(len(frame)), "as_of": as_of.isoformat()}
