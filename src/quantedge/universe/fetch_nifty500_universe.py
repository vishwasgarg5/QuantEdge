"""Fetch and snapshot Nifty 500 EQ constituents with source fallback."""
from __future__ import annotations
from datetime import date
from io import BytesIO
from pathlib import Path
from urllib.request import Request,urlopen
import pandas as pd

DEFAULT_URL="https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"
ARCHIVE_URL="https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv"

def fetch_nifty500_universe(snapshot_root,fallback_path,as_of=None,source_url=DEFAULT_URL,timeout=30,reader=None):
    """Fetch official CSV, try the NSE archive mirror, then use last saved snapshot."""
    as_of=as_of or date.today(); root=Path(snapshot_root); fallback=Path(fallback_path)
    urls=list(dict.fromkeys([source_url,DEFAULT_URL,ARCHIVE_URL])); frame=None; used_url=None; errors=[]
    for url in urls:
        request=Request(url,headers={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/125 Safari/537.36",
            "Referer":"https://www.niftyindices.com/indices/equity/broad-based-indices/NIFTY-500"})
        try:
            with (reader or urlopen)(request,timeout=timeout) as response: payload=response.read()
            if payload.lstrip().startswith(b"<"): raise ValueError("Constituent endpoint returned HTML instead of CSV")
            candidate=pd.read_csv(BytesIO(payload),encoding="utf-8-sig")
            columns={str(c).strip().lower():c for c in candidate.columns}
            if "symbol" not in columns or "series" not in columns:
                raise ValueError(f"Unexpected constituent columns: {list(candidate.columns)}")
            candidate=candidate.rename(columns={columns["symbol"]:"Symbol",columns["series"]:"Series"})
            candidate=candidate.loc[candidate["Series"].astype(str).str.strip().str.upper().eq("EQ")].copy()
            candidate["Symbol"]=candidate["Symbol"].astype(str).str.strip().str.upper()
            candidate=candidate.loc[candidate["Symbol"].str.fullmatch(r"[A-Z0-9&-]+",na=False)]
            candidate["Ticker"]=candidate["Symbol"]+".NS"
            candidate=candidate.drop_duplicates("Symbol").sort_values("Symbol").reset_index(drop=True)
            if candidate.empty: raise ValueError("Source returned no EQ constituents")
            frame=candidate; used_url=url; break
        except Exception as exc: errors.append(f"{url}: {type(exc).__name__}: {exc}")
    status="official"
    if frame is None:
        candidates=sorted(root.glob("*.csv")) if root.exists() else []
        saved=candidates[-1] if candidates else fallback
        if not saved.exists(): raise RuntimeError("Nifty 500 sources failed and no saved fallback exists: "+" | ".join(errors))
        frame=pd.read_csv(saved)
        if "Ticker" not in frame and "Symbol" in frame: frame["Ticker"]=frame["Symbol"].astype(str).str.upper()+".NS"
        if "Series" in frame: frame=frame.loc[frame["Series"].astype(str).str.upper().eq("EQ")]
        status="fallback"; used_url=None
    root.mkdir(parents=True,exist_ok=True); fallback.parent.mkdir(parents=True,exist_ok=True)
    snapshot=root/f"nifty500_{as_of:%Y_%m}.csv"; frame.to_csv(snapshot,index=False)
    if status=="official": frame.to_csv(fallback,index=False)
    return frame.reset_index(drop=True),{"status":status,"source_url":used_url,"snapshot":str(snapshot),
        "constituents":int(len(frame)),"as_of":as_of.isoformat(),"source_errors":errors if status=="fallback" else []}
