from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from datetime import date
import pandas as pd


@dataclass(frozen=True)
class LakePath:
    root: Path          # out/lake
    domain: str         # eod / inst / margin / sbl / valuation ...
    market: str         # TWSE / TPEX
    d: date             # trading date

    def dir(self) -> Path:
        return self.root / f"domain={self.domain}" / f"market={self.market}" / f"date={self.d.isoformat()}"

    def file(self, filename: str = "data.parquet") -> Path:
        return self.dir() / filename


def write_domain_day_parquet(df: pd.DataFrame, lp: LakePath, filename: str = "data.parquet") -> Path:
    """
    A) 每個 domain 每天 1 檔：
      out/lake/domain=.../market=.../date=.../data.parquet
    """
    outdir = lp.dir()
    outdir.mkdir(parents=True, exist_ok=True)
    path = lp.file(filename)
    df.to_parquet(path, index=False)
    return path
