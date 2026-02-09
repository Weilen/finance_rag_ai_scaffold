# rag_finance_ai/normalize/market_day_all.py
from __future__ import annotations

import json
import logging
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

logger = logging.getLogger(__name__)

# -----------------------------
# Utilities
# -----------------------------

def _ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)

def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))

def _write_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    _ensure_dir(path.parent)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

def _none_if_blank(s: Any) -> Optional[str]:
    if s is None:
        return None
    if isinstance(s, str):
        t = s.strip()
        return t if t != "" else None
    return str(s)

def _to_int(x: Any) -> Optional[int]:
    s = _none_if_blank(x)
    if s is None:
        return None
    try:
        return int(s.replace(",", ""))
    except Exception:
        return None

def _to_float(x: Any) -> Optional[float]:
    s = _none_if_blank(x)
    if s is None:
        return None
    try:
        return float(s.replace(",", ""))
    except Exception:
        return None

def _roc_to_iso(roc_yyyymmdd: Any) -> Optional[str]:
    """
    Date='1150102' (民國115年01月02日) -> '2026-01-02'
    """
    s = _none_if_blank(roc_yyyymmdd)
    if s is None:
        return None
    if len(s) != 7 or not s.isdigit():
        return None
    roc_year = int(s[:3])
    mm = int(s[3:5])
    dd = int(s[5:7])
    year = roc_year + 1911
    try:
        return date(year, mm, dd).isoformat()
    except Exception:
        return None


# -----------------------------
# Normalized Schema
# -----------------------------

def normalize_twse_stock_day_all(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for r in rows:
        rec = {
            "market": "TWSE",
            "trade_date": _roc_to_iso(r.get("Date")),
            "code": _none_if_blank(r.get("Code")),
            "name": _none_if_blank(r.get("Name")),
            "open": _to_float(r.get("OpeningPrice")),
            "high": _to_float(r.get("HighestPrice")),
            "low": _to_float(r.get("LowestPrice")),
            "close": _to_float(r.get("ClosingPrice")),
            "change": _to_float(r.get("Change")),
            "volume": _to_int(r.get("TradeVolume")),
            "value": _to_int(r.get("TradeValue")),
            "transactions": _to_int(r.get("Transaction")),
            "bid": None,
            "ask": None,
            "raw": r,
        }
        out.append(rec)
    return out

def normalize_tpex_mainboard_quotes(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for r in rows:
        ask = r.get("LatestAskPrice")
        if ask is None:
            ask = r.get("LatesAskPrice")  # TPEX typo fallback

        rec = {
            "market": "TPEX",
            "trade_date": _roc_to_iso(r.get("Date")),
            "code": _none_if_blank(r.get("SecuritiesCompanyCode")),
            "name": _none_if_blank(r.get("CompanyName")),
            "open": _to_float(r.get("Open")),
            "high": _to_float(r.get("High")),
            "low": _to_float(r.get("Low")),
            "close": _to_float(r.get("Close")),
            "change": _to_float(r.get("Change")),
            "volume": _to_int(r.get("TradingShares")),
            "value": _to_int(r.get("TransactionAmount")),
            "transactions": _to_int(r.get("TransactionNumber")),
            "bid": _to_float(r.get("LatestBidPrice")),
            "ask": _to_float(ask),
            "raw": r,
        }
        out.append(rec)
    return out


# -----------------------------
# Orchestration
# -----------------------------

def normalize_market_day_all(d: date, outdir: str) -> Path:
    """
    讀取 ingest 產出的 pretty json，做 schema 統一後輸出 jsonl：
      out/normalized/YYYYMMDD/market_day_all.jsonl

    [新增最小改動]：
    - 印出 TWSE/TPEX 筆數與總筆數
    - 印出輸出檔案大小
    - 若 TWSE 或 TPEX 缺檔，會 warning（但不硬 fail）
    """
    outdir_p = Path(outdir)
    day_str = d.strftime("%Y%m%d")

    twse_path = outdir_p / "json" / day_str / "twse" / "eod_stock_day_all.json"
    tpex_path = outdir_p / "json" / day_str / "tpex" / "tpex_mainboard_quotes.json"

    all_rows: List[Dict[str, Any]] = []
    twse_count = 0
    tpex_count = 0

    # TWSE
    if twse_path.exists():
        twse_rows = _read_json(twse_path)
        if not isinstance(twse_rows, list):
            raise RuntimeError(f"[NORMALIZE] TWSE json is not a list: {twse_path}")
        norm_twse = normalize_twse_stock_day_all(twse_rows)
        twse_count = len(norm_twse)
        all_rows.extend(norm_twse)
    else:
        logger.warning("[NORMALIZE] missing TWSE pretty json: %s", twse_path)

    # TPEX
    if tpex_path.exists():
        tpex_rows = _read_json(tpex_path)
        if not isinstance(tpex_rows, list):
            raise RuntimeError(f"[NORMALIZE] TPEX json is not a list: {tpex_path}")
        norm_tpex = normalize_tpex_mainboard_quotes(tpex_rows)
        tpex_count = len(norm_tpex)
        all_rows.extend(norm_tpex)
    else:
        logger.warning("[NORMALIZE] missing TPEX pretty json: %s", tpex_path)

    out_path = outdir_p / "normalized" / day_str / "market_day_all.jsonl"
    _write_jsonl(out_path, all_rows)

    # === [新增] 統計資訊（最有用的 debug/回歸訊號）
    total = len(all_rows)
    size_bytes = out_path.stat().st_size if out_path.exists() else 0
    logger.info(
        "[NORMALIZE] day=%s twse=%s tpex=%s total=%s out=%s size_bytes=%s",
        day_str,
        twse_count,
        tpex_count,
        total,
        str(out_path),
        size_bytes,
    )

    return out_path
