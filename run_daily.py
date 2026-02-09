from datetime import date
from pathlib import Path
import logging

from rag_finance_ai.ingest import twse, tpex
from rag_finance_ai.normalize.market_day_all import normalize_market_day_all

def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    d = date(2026, 1, 4)
    outdir = Path("out")

    enable = {
        "eod": True,
        "valuation": False,
    }

    print(f"[1/4] ingest TWSE {d} ...")
    twse.ingest_all(d, str(outdir), enable=enable)

    print(f"[2/4] ingest TPEX {d} ...")
    tpex.ingest_all(d, str(outdir), enable=enable)

    print("[3/4] done")

    norm_path = normalize_market_day_all(d, str(outdir))
    print(f"[4/4] normalized -> {norm_path}")

if __name__ == "__main__":
    main()
