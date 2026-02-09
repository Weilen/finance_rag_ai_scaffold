from __future__ import annotations
import os
from openai import OpenAI

def ask_with_file_search(question: str, vector_store_ids: list[str]):
    client = OpenAI()
    resp = client.responses.create(
        model=os.environ.get("OPENAI_MODEL", "gpt-5-mini"),
        input=question,
        tools=[{"type":"file_search"}],
        tool_resources={"file_search":{"vector_store_ids":vector_store_ids}},
    )
    return resp

if __name__ == "__main__":
    # Example:
    #   python -m rag_finance_ai.query.chat "今天 TWSE 爆量且收黑前 20 名是哪些？"
    import sys, json
    q = " ".join(sys.argv[1:]) if len(sys.argv)>1 else "請列出近 7 天 TPEx 爆量且收黑的共通特徵"
    vs = [os.environ["VS_TWSE_ID"]]
    r = ask_with_file_search(q, vs)
    print(r.output_text)