# 每日自動更新流程圖（TWSE / TPEx / 公告 三管線）

```mermaid
flowchart TD
  A[Scheduler 每日盤後觸發] --> B{交易日?}
  B -- 否 --> Z[結束 / 記錄為休市]
  B -- 是 --> C[抓取 TWSE 數字資料
EOD/法人/融資融券/借券/估值]
  B -- 是 --> D[抓取 TPEx 數字資料
EOD/法人/融資融券/借券/估值]
  B -- 是 --> E[抓取 公告/重大訊息/財報
MOPS/TWSE/TPEx]

  C --> C1[Raw 存檔 json.gz]
  D --> D1[Raw 存檔 json.gz]
  E --> E1[Raw 存檔 html/json/csv]

  C1 --> C2[寫入 DB/Parquet
主鍵: market+date+symbol]
  D1 --> D2[寫入 DB/Parquet
主鍵: market+date+symbol]
  E1 --> E2[寫入 DB/文件庫
主鍵: source+id+date]

  C2 --> F[計算指標/排行/訊號
Top100 + 全策略]
  D2 --> G[計算指標/排行/訊號
Top100 + 全策略]
  E2 --> H[事件分類 + 摘要
Top100]

  F --> I[生成 rag_twse_digest_YYYYMMDD.md]
  G --> J[生成 rag_tpex_digest_YYYYMMDD.md]
  H --> K[生成 rag_disclosure_digest_YYYYMMDD.md]

  I --> L[Upload → Vector Store: vs_twse]
  J --> M[Upload → Vector Store: vs_tpex]
  K --> N[Upload → Vector Store: vs_disclosure]

  L --> O[Daily health report
成功/失敗/缺資料]
  M --> O
  N --> O
```

## 設計重點
- **數字資料不進 RAG**：先進 DB，RAG 只放「可回答的摘要」。
- **三份 digest 分三個 Vector Store**：查詢更乾淨（TWSE/TPEx/公告）。
- **每個 job 可獨立重跑**：補洞、重算指標不用重抓所有來源。