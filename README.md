# Finance RAG AI Scaffold (TWSE + TPEx + Disclosures)

> 目標：每日自動抓取 TWSE/TPEx 全市場資料 + 公告，落地到 DB；並產出 3 份 digest（TWSE/TPEx/公告）上傳到 OpenAI Vector Store，供 file_search 檢索。

## 你需要準備
- Python 3.10+
- OpenAI API Key（建議用環境變數 `OPENAI_API_KEY`）

## 專案結構
- rag_finance_ai/
  - ingest/        # 下載資料（TWSE/TPEx/MOPS）
  - digest/        # 計算指標、產生 Top100 與訊號
  - openai_vs/     # 建立 Vector Store / 上傳檔案
  - query/         # 查詢與整合（RAG）
  - utils/         # http/重試/快取/節流
- templates/       # 3 份 digest 模板
- prompts/         # 標準查詢 prompt + 決策 prompt
- docs/            # 流程圖與設計文件

## 執行方式（概念）
1) `python -m rag_finance_ai.main --date YYYY-MM-DD --mode ingest`
2) `python -m rag_finance_ai.main --date YYYY-MM-DD --mode build-digest`
3) `python -m rag_finance_ai.main --date YYYY-MM-DD --mode upload`

> 實務上你會用排程器（Windows Task Scheduler / cron）在盤後固定時間跑 1→2→3。

## OpenAI Vector Store / File Search
官方文件：
- File Search guide
- Vector stores API reference
- Retrieval guide