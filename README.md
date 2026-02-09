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


📊 Data Governance & Repository Policy

This repository enforces a strict separation between source code, design assets, and runtime data to ensure reproducibility, auditability, and long-term maintainability.

1. Repository Layer Definitions
Layer	Directory	Git Policy	Description
Source Code	src/	✅ Commit	Core application logic
Prompts	prompts/	✅ Commit	RAG / LLM prompt definitions
Templates	templates/	✅ Commit	Report and output templates
Documentation	docs/	✅ Commit	Design, flow, and references
Runtime Data	runtime/	❌ Ignore	Generated or fetched data
Cache / Output	runtime/cache/	❌ Ignore	Temporary artifacts
2. Source of Truth Principle

Only assets that cannot be regenerated programmatically are committed to this repository.

The following items are explicitly excluded from version control:

Raw market data fetched from external APIs

Normalized or aggregated datasets

Daily / time-stamped output files

Cache, logs, and intermediate artifacts

All such data must be reproducible via scripts under src/.

3. Line Ending & Cross-Platform Policy

This repository enforces LF (\n) line endings across all text files via .gitattributes to ensure consistency across:

Windows

Linux

macOS

CI / Docker environments

4. Rationale

This policy prevents:

Repository bloat caused by large datasets

Noisy diffs due to regenerated outputs

Cross-platform execution issues

Ambiguity between design assets and runtime artifacts

5. Enforcement

.gitignore excludes all runtime output directories

.gitattributes normalizes line endings

Contributors must not commit runtime-generated files

| 項目                      | 狀態 |
| -----------------         | -- |
| 換行治理                  | ✅  |
| Data / Source 隔離        | ✅  |
| Repo 可長期維護           | ✅  |
| CI / Docker Ready         | ✅  |
| 新人可 Onboard            | ✅  |
