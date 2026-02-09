from __future__ import annotations
import argparse
from datetime import date
from rag_finance_ai.ingest import twse, tpex, mops
from rag_finance_ai.digest.build_digest import build_all_digests
from rag_finance_ai.openai_vs.upload import upload_digests

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--date", required=True, help="YYYY-MM-DD")
    p.add_argument("--mode", required=True, choices=["ingest", "build-digest", "upload", "all"])
    p.add_argument("--outdir", default="out", help="where to write digests/raw/db")
    return p.parse_args()

def main():
    args = parse_args()
    d = date.fromisoformat(args.date)

    if args.mode in ("ingest", "all"):
        # 1) download raw + write DB (placeholders)
        twse.ingest_all(d, args.outdir)
        tpex.ingest_all(d, args.outdir)
        mops.ingest_all(d, args.outdir)

    if args.mode in ("build-digest", "all"):
        # 2) compute features + generate 3 digests
        build_all_digests(d, args.outdir)

    if args.mode in ("upload", "all"):
        # 3) upload digests to OpenAI vector stores
        upload_digests(d, args.outdir)

if __name__ == "__main__":
    main()