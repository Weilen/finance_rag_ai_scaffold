from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from string import Template
import pandas as pd
import numpy as np


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_template(path: Path) -> Template:
    return Template(path.read_text(encoding="utf-8"))


def _list_available_dates(lake_root: Path, domain: str, market: str) -> list[str]:
    p = lake_root / f"domain={domain}" / f"market={market}"
    if not p.exists():
        return []
    dates = []
    for ddir in p.glob("date=*"):
        dates.append(ddir.name.split("=", 1)[1])
    return sorted(dates)


def _read_domain_day(lake_root: Path, domain: str, market: str, d: str) -> pd.DataFrame:
    p = lake_root / f"domain={domain}" / f"market={market}" / f"date={d}"
    if not p.exists():
        return pd.DataFrame()
    files = sorted(p.glob("*.parquet"))
    if not files:
        return pd.DataFrame()
    return pd.concat((pd.read_parquet(f) for f in files), ignore_index=True)


def _read_history(lake_root: Path, domain: str, market: str, end: date, lookback_days: int) -> pd.DataFrame:
    dates = _list_available_dates(lake_root, domain, market)
    if not dates:
        return pd.DataFrame()

    end_s = end.isoformat()
    eligible = [x for x in dates if x <= end_s]
    if not eligible:
        return pd.DataFrame()

    take = eligible[-lookback_days:]
    dfs = []
    for ds in take:
        df = _read_domain_day(lake_root, domain, market, ds)
        if not df.empty:
            dfs.append(df)
    if not dfs:
        return pd.DataFrame()

    out = pd.concat(dfs, ignore_index=True)
    out["date"] = pd.to_datetime(out["date"])
    return out


def _ensure_cols(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    for c in cols:
        if c not in df.columns:
            df[c] = np.nan
    return df


def _compute_indicators(eod_hist: pd.DataFrame) -> pd.DataFrame:
    need = ["date", "symbol", "open", "high", "low", "close", "volume", "turnover", "name"]
    eod_hist = _ensure_cols(eod_hist.copy(), need)

    eod_hist = eod_hist.sort_values(["symbol", "date"])
    g = eod_hist.groupby("symbol", sort=False)

    # prev_close + chg%
    eod_hist["prev_close"] = g["close"].shift(1)
    eod_hist["chg_pct"] = (eod_hist["close"] / eod_hist["prev_close"] - 1.0) * 100.0

    # avg20 vol + vol ratio
    eod_hist["avg20_vol"] = g["volume"].rolling(20, min_periods=10).mean().reset_index(level=0, drop=True)
    eod_hist["vol_ratio"] = eod_hist["volume"] / eod_hist["avg20_vol"]

    # MA
    for n in (5, 20, 60):
        eod_hist[f"ma{n}"] = g["close"].rolling(n, min_periods=max(3, n // 2)).mean().reset_index(level=0, drop=True)
    eod_hist["ma_stack_bull"] = (eod_hist["ma5"] > eod_hist["ma20"]) & (eod_hist["ma20"] > eod_hist["ma60"])

    # deviation vs MA20
    eod_hist["dev_ma20_pct"] = (eod_hist["close"] / eod_hist["ma20"] - 1.0) * 100.0

    # TR / ATR(14)
    prev_close = eod_hist["prev_close"]
    tr1 = (eod_hist["high"] - eod_hist["low"]).abs()
    tr2 = (eod_hist["high"] - prev_close).abs()
    tr3 = (eod_hist["low"] - prev_close).abs()
    eod_hist["tr"] = np.nanmax(np.vstack([tr1.to_numpy(), tr2.to_numpy(), tr3.to_numpy()]), axis=0)
    eod_hist["atr14"] = g["tr"].rolling(14, min_periods=8).mean().reset_index(level=0, drop=True)
    eod_hist["atr_pct"] = (eod_hist["atr14"] / eod_hist["close"]) * 100.0

    # gap
    eod_hist["prev_high"] = g["high"].shift(1)
    eod_hist["prev_low"] = g["low"].shift(1)
    eod_hist["gap_up"] = eod_hist["open"] > eod_hist["prev_high"]
    eod_hist["gap_down"] = eod_hist["open"] < eod_hist["prev_low"]

    # new highs/lows
    for n in (20, 60, 120):
        eod_hist[f"hh{n}"] = g["high"].rolling(n, min_periods=max(10, n // 2)).max().reset_index(level=0, drop=True)
        eod_hist[f"ll{n}"] = g["low"].rolling(n, min_periods=max(10, n // 2)).min().reset_index(level=0, drop=True)
        eod_hist[f"is_new_high_{n}"] = eod_hist["high"] >= eod_hist[f"hh{n}"]
        eod_hist[f"is_new_low_{n}"] = eod_hist["low"] <= eod_hist[f"ll{n}"]

    # Golden cross signals (today vs yesterday)
    eod_hist["ma5_prev"] = g["ma5"].shift(1)
    eod_hist["ma20_prev"] = g["ma20"].shift(1)
    eod_hist["ma60_prev"] = g["ma60"].shift(1)

    eod_hist["gc_5_20"] = (eod_hist["ma5_prev"] <= eod_hist["ma20_prev"]) & (eod_hist["ma5"] > eod_hist["ma20"])
    eod_hist["gc_20_60"] = (eod_hist["ma20_prev"] <= eod_hist["ma60_prev"]) & (eod_hist["ma20"] > eod_hist["ma60"])

    # MA breakdown (close cross below)
    eod_hist["bd_20"] = (g["close"].shift(1) >= eod_hist["ma20_prev"]) & (eod_hist["close"] < eod_hist["ma20"])
    eod_hist["bd_60"] = (g["close"].shift(1) >= eod_hist["ma60_prev"]) & (eod_hist["close"] < eod_hist["ma60"])

    return eod_hist


def _md_table(rows: list[list], header: list[str]) -> str:
    out = []
    out.append("| " + " | ".join(header) + " |")
    out.append("|" + "|".join(["---"] * len(header)) + "|")
    for r in rows:
        out.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return "\n".join(out) + "\n"


def _top100_price_tables(df_day: pd.DataFrame) -> tuple[str, str, str]:
    for c in ["symbol", "name", "close", "chg_pct", "volume", "turnover"]:
        if c not in df_day.columns:
            df_day[c] = np.nan

    gainers = df_day.sort_values("chg_pct", ascending=False).head(100)
    losers = df_day.sort_values("chg_pct", ascending=True).head(100)
    tops = df_day.sort_values("turnover", ascending=False).head(100)

    def rows(dfx):
        r = []
        for i, it in enumerate(dfx.itertuples(index=False), start=1):
            r.append(
                [
                    i,
                    getattr(it, "symbol", ""),
                    getattr(it, "name", "") or "",
                    f"{getattr(it,'close',np.nan):.2f}" if pd.notna(getattr(it, "close", np.nan)) else "",
                    f"{getattr(it,'chg_pct',np.nan):.2f}" if pd.notna(getattr(it, "chg_pct", np.nan)) else "",
                    f"{int(getattr(it,'volume',0)):,}" if pd.notna(getattr(it, "volume", np.nan)) else "",
                    f"{int(getattr(it,'turnover',0)):,}" if pd.notna(getattr(it, "turnover", np.nan)) else "",
                ]
            )
        return r

    header = ["Rank", "Symbol", "Name", "Close", "Chg%", "Volume", "Turnover"]
    return _md_table(rows(gainers), header), _md_table(rows(losers), header), _md_table(rows(tops), header)


def _top100_volume_anomaly(df_day: pd.DataFrame) -> tuple[str, str]:
    for c in ["vol_ratio", "avg20_vol", "symbol", "name", "close", "volume"]:
        if c not in df_day.columns:
            df_day[c] = np.nan

    spike = df_day.sort_values("vol_ratio", ascending=False).head(100)
    dry = df_day.sort_values("vol_ratio", ascending=True).head(100)

    header = ["Rank", "Symbol", "Name", "Close", "VolRatio", "Volume", "Avg20Vol"]

    def build(dfx):
        rows = []
        for i, it in enumerate(dfx.itertuples(index=False), start=1):
            rows.append(
                [
                    i,
                    getattr(it, "symbol", ""),
                    getattr(it, "name", "") or "",
                    f"{getattr(it,'close',np.nan):.2f}" if pd.notna(getattr(it, "close", np.nan)) else "",
                    f"{getattr(it,'vol_ratio',np.nan):.2f}" if pd.notna(getattr(it, "vol_ratio", np.nan)) else "",
                    f"{int(getattr(it,'volume',0)):,}" if pd.notna(getattr(it, "volume", np.nan)) else "",
                    f"{int(getattr(it,'avg20_vol',0)):,}" if pd.notna(getattr(it, "avg20_vol", np.nan)) else "",
                ]
            )
        return rows

    return _md_table(build(spike), header), _md_table(build(dry), header)


def _top100_atr(df_day: pd.DataFrame) -> str:
    for c in ["atr_pct", "atr14", "symbol", "name", "close"]:
        if c not in df_day.columns:
            df_day[c] = np.nan
    top = df_day.sort_values("atr_pct", ascending=False).head(100)

    header = ["Rank", "Symbol", "Name", "Close", "ATR%", "ATR(14)"]
    rows = []
    for i, it in enumerate(top.itertuples(index=False), start=1):
        rows.append(
            [
                i,
                getattr(it, "symbol", ""),
                getattr(it, "name", "") or "",
                f"{getattr(it,'close',np.nan):.2f}" if pd.notna(getattr(it, "close", np.nan)) else "",
                f"{getattr(it,'atr_pct',np.nan):.2f}" if pd.notna(getattr(it, "atr_pct", np.nan)) else "",
                f"{getattr(it,'atr14',np.nan):.4f}" if pd.notna(getattr(it, "atr14", np.nan)) else "",
            ]
        )
    return _md_table(rows, header)


def _top100_gap(df_day: pd.DataFrame, direction: str) -> str:
    col = "gap_up" if direction == "up" else "gap_down"
    if col not in df_day.columns:
        return "TBD\n"
    sub = df_day[df_day[col] == True].copy()  # noqa
    if sub.empty:
        return "(無)\n"
    if direction == "up":
        sub["gap_strength"] = (sub["open"] / sub["prev_high"] - 1.0) * 100.0
    else:
        sub["gap_strength"] = (sub["open"] / sub["prev_low"] - 1.0) * 100.0

    top = sub.sort_values("gap_strength", ascending=False).head(100)

    header = ["Rank", "Symbol", "Name", "Open", "PrevRef", "Gap%"]
    rows = []
    for i, it in enumerate(top.itertuples(index=False), start=1):
        prev_ref = getattr(it, "prev_high", np.nan) if direction == "up" else getattr(it, "prev_low", np.nan)
        rows.append(
            [
                i,
                getattr(it, "symbol", ""),
                getattr(it, "name", "") or "",
                f"{getattr(it,'open',np.nan):.2f}" if pd.notna(getattr(it, "open", np.nan)) else "",
                f"{prev_ref:.2f}" if pd.notna(prev_ref) else "",
                f"{getattr(it,'gap_strength',np.nan):.2f}" if pd.notna(getattr(it, "gap_strength", np.nan)) else "",
            ]
        )
    return _md_table(rows, header)


def _top100_new_highs(df_day: pd.DataFrame) -> str:
    cols = ["is_new_high_20", "is_new_high_60", "is_new_high_120"]
    for c in cols:
        if c not in df_day.columns:
            df_day[c] = False

    sub = df_day[(df_day["is_new_high_20"]) | (df_day["is_new_high_60"]) | (df_day["is_new_high_120"])].copy()
    if sub.empty:
        return "(無)\n"

    sub["score"] = (
        sub["is_new_high_120"].astype(int) * 3
        + sub["is_new_high_60"].astype(int) * 2
        + sub["is_new_high_20"].astype(int) * 1
    )
    sub = sub.sort_values(["score", "chg_pct"], ascending=[False, False]).head(100)

    header = ["Rank", "Symbol", "Name", "Close", "Chg%", "NH20", "NH60", "NH120"]
    rows = []
    for i, it in enumerate(sub.itertuples(index=False), start=1):
        rows.append(
            [
                i,
                getattr(it, "symbol", ""),
                getattr(it, "name", "") or "",
                f"{getattr(it,'close',np.nan):.2f}" if pd.notna(getattr(it, "close", np.nan)) else "",
                f"{getattr(it,'chg_pct',np.nan):.2f}" if pd.notna(getattr(it, "chg_pct", np.nan)) else "",
                "Y" if getattr(it, "is_new_high_20", False) else "",
                "Y" if getattr(it, "is_new_high_60", False) else "",
                "Y" if getattr(it, "is_new_high_120", False) else "",
            ]
        )
    return _md_table(rows, header)


# ======= 新增：補齊 TBD 的核心訊號 Top100 =======

def _top100_ma_stack_bull(df_day: pd.DataFrame) -> str:
    # MA5>MA20>MA60，並用 (MA5/MA60 - 1) 當強度
    need = ["ma5", "ma20", "ma60", "symbol", "name", "close"]
    for c in need:
        if c not in df_day.columns:
            df_day[c] = np.nan

    sub = df_day[df_day.get("ma_stack_bull", False) == True].copy()  # noqa
    if sub.empty:
        return "(無)\n"

    sub["stack_strength"] = (sub["ma5"] / sub["ma60"] - 1.0) * 100.0
    sub = sub.sort_values("stack_strength", ascending=False).head(100)

    header = ["Rank", "Symbol", "Name", "Close", "MA5", "MA20", "MA60", "Strength%"]
    rows = []
    for i, it in enumerate(sub.itertuples(index=False), start=1):
        rows.append(
            [
                i,
                it.symbol,
                it.name or "",
                f"{it.close:.2f}" if pd.notna(it.close) else "",
                f"{it.ma5:.2f}" if pd.notna(it.ma5) else "",
                f"{it.ma20:.2f}" if pd.notna(it.ma20) else "",
                f"{it.ma60:.2f}" if pd.notna(it.ma60) else "",
                f"{it.stack_strength:.2f}" if pd.notna(it.stack_strength) else "",
            ]
        )
    return _md_table(rows, header)


def _top100_ma_breakdown(df_day: pd.DataFrame) -> str:
    # 跌破 MA20 / MA60（今日 cross below），用乖離與跌幅排序
    for c in ["bd_20", "bd_60", "dev_ma20_pct", "chg_pct", "symbol", "name", "close", "ma20", "ma60"]:
        if c not in df_day.columns:
            df_day[c] = np.nan

    sub = df_day[(df_day["bd_20"] == True) | (df_day["bd_60"] == True)].copy()  # noqa
    if sub.empty:
        return "(無)\n"

    # breakdown severity：優先 MA60 跌破，其次 MA20；再用跌幅與乖離
    sub["bd_score"] = sub["bd_60"].astype(int) * 2 + sub["bd_20"].astype(int) * 1
    sub = sub.sort_values(["bd_score", "chg_pct", "dev_ma20_pct"], ascending=[False, True, True]).head(100)

    header = ["Rank", "Symbol", "Name", "Close", "Chg%", "BD20", "BD60", "MA20", "MA60", "DevMA20%"]
    rows = []
    for i, it in enumerate(sub.itertuples(index=False), start=1):
        rows.append(
            [
                i,
                it.symbol,
                it.name or "",
                f"{it.close:.2f}" if pd.notna(it.close) else "",
                f"{it.chg_pct:.2f}" if pd.notna(it.chg_pct) else "",
                "Y" if bool(it.bd_20) else "",
                "Y" if bool(it.bd_60) else "",
                f"{it.ma20:.2f}" if pd.notna(it.ma20) else "",
                f"{it.ma60:.2f}" if pd.notna(it.ma60) else "",
                f"{it.dev_ma20_pct:.2f}" if pd.notna(it.dev_ma20_pct) else "",
            ]
        )
    return _md_table(rows, header)


def _top100_golden_cross(df_day: pd.DataFrame) -> str:
    # MA5 上穿 MA20、MA20 上穿 MA60（今日觸發）
    for c in ["gc_5_20", "gc_20_60", "chg_pct", "symbol", "name", "close", "ma5", "ma20", "ma60"]:
        if c not in df_day.columns:
            df_day[c] = np.nan

    sub = df_day[(df_day["gc_5_20"] == True) | (df_day["gc_20_60"] == True)].copy()  # noqa
    if sub.empty:
        return "(無)\n"

    # score：20/60 更重量級
    sub["gc_score"] = sub["gc_20_60"].astype(int) * 2 + sub["gc_5_20"].astype(int) * 1
    sub = sub.sort_values(["gc_score", "chg_pct"], ascending=[False, False]).head(100)

    header = ["Rank", "Symbol", "Name", "Close", "Chg%", "GC5/20", "GC20/60", "MA5", "MA20", "MA60"]
    rows = []
    for i, it in enumerate(sub.itertuples(index=False), start=1):
        rows.append(
            [
                i,
                it.symbol,
                it.name or "",
                f"{it.close:.2f}" if pd.notna(it.close) else "",
                f"{it.chg_pct:.2f}" if pd.notna(it.chg_pct) else "",
                "Y" if bool(it.gc_5_20) else "",
                "Y" if bool(it.gc_20_60) else "",
                f"{it.ma5:.2f}" if pd.notna(it.ma5) else "",
                f"{it.ma20:.2f}" if pd.notna(it.ma20) else "",
                f"{it.ma60:.2f}" if pd.notna(it.ma60) else "",
            ]
        )
    return _md_table(rows, header)


def _top100_deviation_extreme(df_day: pd.DataFrame) -> str:
    # 乖離極值：dev_ma20_pct 絕對值 Top100，但保留方向（過熱/過冷）
    for c in ["dev_ma20_pct", "chg_pct", "symbol", "name", "close", "ma20"]:
        if c not in df_day.columns:
            df_day[c] = np.nan

    sub = df_day.copy()
    sub["abs_dev"] = sub["dev_ma20_pct"].abs()
    sub = sub.sort_values("abs_dev", ascending=False).head(100)

    header = ["Rank", "Symbol", "Name", "Close", "DevMA20%", "AbsDev", "Hot/Cold", "MA20"]
    rows = []
    for i, it in enumerate(sub.itertuples(index=False), start=1):
        direction = ""
        if pd.notna(it.dev_ma20_pct):
            direction = "HOT" if it.dev_ma20_pct > 0 else "COLD"
        rows.append(
            [
                i,
                it.symbol,
                it.name or "",
                f"{it.close:.2f}" if pd.notna(it.close) else "",
                f"{it.dev_ma20_pct:.2f}" if pd.notna(it.dev_ma20_pct) else "",
                f"{it.abs_dev:.2f}" if pd.notna(it.abs_dev) else "",
                direction,
                f"{it.ma20:.2f}" if pd.notna(it.ma20) else "",
            ]
        )
    return _md_table(rows, header)


def _build_one_market(d: date, outdir: str, market: str, template_name: str, out_name: str):
    base = Path(outdir)
    lake_root = base / "lake"
    rag_dir = base / "rag_daily"
    rag_dir.mkdir(parents=True, exist_ok=True)

    # 取近 130 個交易日（足夠算 MA60 + 120 日新高）
    hist = _read_history(lake_root, domain="eod", market=market, end=d, lookback_days=130)
    if hist.empty:
        (rag_dir / out_name).write_text(f"# {market} digest {d.isoformat()}\n\n(無資料)\n", encoding="utf-8")
        return

    hist = _compute_indicators(hist)

    day = hist[hist["date"] == pd.to_datetime(d.isoformat())].copy()
    if day.empty:
        (rag_dir / out_name).write_text(f"# {market} digest {d.isoformat()}\n\n(當日無資料)\n", encoding="utf-8")
        return

    # Top100 tables
    top_gainers, top_losers, top_turnover = _top100_price_tables(day)
    top_vol_spike, top_vol_dry = _top100_volume_anomaly(day)
    top_atr = _top100_atr(day)
    top_gap_up = _top100_gap(day, "up")
    top_gap_down = _top100_gap(day, "down")
    top_new_highs = _top100_new_highs(day)

    # Filled signals
    top_ma_stack = _top100_ma_stack_bull(day)
    top_ma_bd = _top100_ma_breakdown(day)
    top_gc = _top100_golden_cross(day)
    top_dev = _top100_deviation_extreme(day)

    tpl = _load_template(_repo_root() / "templates" / template_name)

    defaults = {
        "DATE": d.isoformat(),
        "GENERATED_AT": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "INDEX_CLOSE": "TBD",
        "INDEX_CHG": "TBD",
        "INDEX_CHG_PCT": "TBD",
        "MKT_TURNOVER": f"{int(day['turnover'].fillna(0).sum()):,}",
        "UP": str(int((day["chg_pct"] > 0).sum())),
        "DOWN": str(int((day["chg_pct"] < 0).sum())),
        "FLAT": str(int((day["chg_pct"] == 0).sum())),
        "SECTOR_TOP10": "TBD",
        "VOL_SPIKE_X": "2.0",
        "VOL_DRY_X": "0.5",
        "TOP100_GAINERS": top_gainers,
        "TOP100_LOSERS": top_losers,
        "TOP100_TURNOVER": top_turnover,
        "TOP100_VOL_SPIKE": top_vol_spike,
        "TOP100_VOL_DRY": top_vol_dry,
        "TOP100_ATR_SPIKE": top_atr,
        "TOP100_GAP_UP": top_gap_up,
        "TOP100_GAP_DOWN": top_gap_down,
        "TOP100_ND_HIGHS": top_new_highs,

        # ✅ 補齊核心訊號
        "TOP100_MA_STACK_BULL": top_ma_stack,
        "TOP100_MA_BREAKDOWN": top_ma_bd,
        "TOP100_GOLDEN_CROSS": top_gc,
        "TOP100_DEVIATION_EXTREME": top_dev,

        # 其他留 TBD（下一批再補）
        "TOP100_RANGE_BREAKOUT": "TBD\n",
        "TOP100_FALSE_BREAKOUT": "TBD\n",
        "TOP100_BEARISH_ENGULF_OR_LONG_BLACK": "TBD\n",

        # 需要其它 domain 才能做的
        "TOP100_INST_NETBUY": "TBD\n",
        "TOP100_FII_STREAK": "TBD\n",
        "TOP100_IT_STRENGTH": "TBD\n",
        "TOP100_MARGIN_UP": "TBD\n",
        "TOP100_SHORT_ANOMALY": "TBD\n",
        "TOP100_SBL_SPIKE": "TBD\n",
        "TOP100_LOW_PB_HIGH_YIELD": "TBD\n",
        "TOP100_PE_CHANGE": "TBD\n",
        "TOP100_QUALITY": "TBD\n",
        "BULLISH_TAKEAWAYS": "TBD",
        "RISK_WARNINGS": "TBD",
        "DO_NOT_CHASE": "TBD",

        # TPEx 追加欄位
        "LIQ_THRESHOLD": "TBD",
        "TOP100_LOW_LIQ": "TBD\n",
        "TOP100_EVENT_DRIVEN_RISK": "TBD\n",
    }

    md = tpl.safe_substitute(defaults)
    (rag_dir / out_name).write_text(md, encoding="utf-8")


def build_all_digests(d: date, outdir: str):
    ymd = d.strftime("%Y%m%d")
    _build_one_market(
        d=d,
        outdir=outdir,
        market="TWSE",
        template_name="twse_digest_template.md",
        out_name=f"rag_twse_digest_{ymd}.md",
    )
    _build_one_market(
        d=d,
        outdir=outdir,
        market="TPEX",
        template_name="tpex_digest_template.md",
        out_name=f"rag_tpex_digest_{ymd}.md",
    )

    # 公告 digest：等你 ingest/mops 做完再填真資料
    base = Path(outdir)
    rag_dir = base / "rag_daily"
    rag_dir.mkdir(parents=True, exist_ok=True)
    disc_tpl = _load_template(_repo_root() / "templates" / "disclosure_digest_template.md")

    disc_defaults = {
        "DATE": d.isoformat(),
        "GENERATED_AT": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "TWSE_COUNT": "TBD",
        "TPEX_COUNT": "TBD",
        "TOTAL_COUNT": "TBD",
        "TOP100_MAJOR_EVENTS": "TBD\n",
        "EARNINGS_HIGHLIGHTS": "TBD\n",
        "SHORT_VOL_IMPACT": "TBD",
        "SHORT_LIQ_IMPACT": "TBD",
        "SHORT_COMMON_PATTERNS": "TBD",
        "MID_FUNDAMENTAL": "TBD",
        "MID_VAL_SENS": "TBD",
        "MID_KPIS": "TBD",
        "TOP50_HIGH_FREQ_DISCLOSURE": "TBD\n",
        "TOP50_THEME_OVERHEAT": "TBD\n",
    }
    md_disc = disc_tpl.safe_substitute(disc_defaults)
    (rag_dir / f"rag_disclosure_digest_{ymd}.md").write_text(md_disc, encoding="utf-8")