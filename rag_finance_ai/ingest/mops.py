from __future__ import annotations
from datetime import date
from pathlib import Path

def ingest_all(d: date, outdir: str):
    """Ingest disclosures/earnings. Implementation depends on which MOPS endpoints/pages you use.
    建議策略：先抓你能穩定取得的“公告清單/CSV/JSON”，再逐步擴張。
    """
    base = Path(outdir)
    raw_dir = base / "raw" / d.strftime("%Y%m%d") / "disclosure"
    raw_dir.mkdir(parents=True, exist_ok=True)

    # TODO: download and store raw disclosures; then normalize into DB table with source/id/date
    # Keep links/titles/timestamps for traceability.
    pass