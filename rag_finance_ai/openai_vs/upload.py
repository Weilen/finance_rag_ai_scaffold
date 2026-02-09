from __future__ import annotations
import os
from datetime import date
from pathlib import Path

from openai import OpenAI

# NOTE:
# You will create 3 vector stores once and store their IDs in env or a config file:
#   VS_TWSE_ID, VS_TPEX_ID, VS_DISC_ID
#
# Docs:
# - File Search guide
# - Vector stores API reference

def _upload_one(client: OpenAI, vector_store_id: str, file_path: Path, attributes: dict):
    # 1) Upload file to Files API
    f = client.files.create(file=file_path.open("rb"), purpose="assistants")
    # 2) Add file to Vector Store with attributes
    client.vector_stores.files.create(
        vector_store_id=vector_store_id,
        file_id=f.id,
        attributes=attributes
    )
    return f.id

def upload_digests(d: date, outdir: str):
    client = OpenAI()

    vs_twse = os.environ.get("VS_TWSE_ID")
    vs_tpex = os.environ.get("VS_TPEX_ID")
    vs_disc = os.environ.get("VS_DISC_ID")
    if not (vs_twse and vs_tpex and vs_disc):
        raise RuntimeError("Please set VS_TWSE_ID, VS_TPEX_ID, VS_DISC_ID env vars.")

    rag_dir = Path(outdir) / "rag_daily"
    twse_path = rag_dir / f"rag_twse_digest_{d.strftime('%Y%m%d')}.md"
    tpex_path = rag_dir / f"rag_tpex_digest_{d.strftime('%Y%m%d')}.md"
    disc_path = rag_dir / f"rag_disclosure_digest_{d.strftime('%Y%m%d')}.md"

    _upload_one(client, vs_twse, twse_path, {"market":"TWSE","date":d.isoformat(),"type":"EOD_DIGEST"})
    _upload_one(client, vs_tpex, tpex_path, {"market":"TPEX","date":d.isoformat(),"type":"EOD_DIGEST"})
    _upload_one(client, vs_disc, disc_path, {"market":"DISCLOSURE","date":d.isoformat(),"type":"DISCLOSURE_DIGEST"})