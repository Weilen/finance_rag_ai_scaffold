# TPEx 盤後 Digest（上櫃）— {DATE}

## 0. 文件資訊
- Market      : TPEx
- Date        : {DATE}
- Data Source : TPEx OpenAPI (exchangeReport)
- Coverage    : All listed stocks
- GeneratedAt : {GENERATED_AT} (UTC+8)

---

## 1. 市場總覽（Market Overview）
- 加權指數：收盤 {INDEX_CLOSE}｜漲跌 {INDEX_CHG}（{INDEX_CHG_PCT}%）
- 全市場成交額：{MKT_TURNOVER}
- 上漲/下跌/平盤：{UP}/{DOWN}/{FLAT}
- 類股強弱 Top10（成交額/漲跌幅）：{SECTOR_TOP10}

---

## 2. 價格動能排行（Top 100）
### 2.1 漲幅 Top 100
| Rank | Symbol | Name | Close | Chg% | Volume | Turnover |
|---:|---|---|---:|---:|---:|---:|
{TOP100_GAINERS}

### 2.2 跌幅 Top 100
| Rank | Symbol | Name | Close | Chg% | Volume | Turnover |
|---:|---|---|---:|---:|---:|---:|
{TOP100_LOSERS}

### 2.3 成交額 Top 100
| Rank | Symbol | Name | Close | Chg% | Volume | Turnover |
|---:|---|---|---:|---:|---:|---:|
{TOP100_TURNOVER}

---

## 3. 量能異常（Volume & Liquidity）
### 3.1 爆量 Top 100（相對 20 日均量）
- 規則：Volume / Avg20Volume ≥ {VOL_SPIKE_X}
| Rank | Symbol | Name | Close | VolRatio | Volume | Avg20Vol |
|---:|---|---|---:|---:|---:|---:|
{TOP100_VOL_SPIKE}

### 3.2 急縮量 Top 100（相對 20 日均量）
- 規則：Volume / Avg20Volume ≤ {VOL_DRY_X}
| Rank | Symbol | Name | Close | VolRatio | Volume | Avg20Vol |
|---:|---|---|---:|---:|---:|---:|
{TOP100_VOL_DRY}

---

## 4. 技術型態訊號（Technical Signals）— Top 100/類
> 同一檔股票可同時出現在多個清單（訊號重疊合理）

### 4.1 突破類
#### 4.1.1 N 日新高（20/60/120）
{TOP100_ND_HIGHS}

#### 4.1.2 箱型突破（近 N 日區間）
{TOP100_RANGE_BREAKOUT}

#### 4.1.3 均線多頭排列成立（MA5>MA20>MA60）
{TOP100_MA_STACK_BULL}

### 4.2 回檔/失敗類
#### 4.2.1 突破失敗（收回區間/跌破突破點）
{TOP100_FALSE_BREAKOUT}

#### 4.2.2 高檔長黑（含量能條件）
{TOP100_BEARISH_ENGULF_OR_LONG_BLACK}

#### 4.2.3 跌破關鍵均線（5/20/60）
{TOP100_MA_BREAKDOWN}

### 4.3 均線交叉/乖離
#### 4.3.1 黃金交叉（MA5上穿MA20、MA20上穿MA60）
{TOP100_GOLDEN_CROSS}

#### 4.3.2 乖離過大（過熱/過冷）
{TOP100_DEVIATION_EXTREME}

---

## 5. 波動與風險（Volatility / Risk）
### 5.1 ATR 異常放大 Top 100
| Rank | Symbol | Name | Close | ATR% | ATR(14) |
|---:|---|---|---:|---:|---:|
{TOP100_ATR_SPIKE}

### 5.2 Gap（跳空）事件 Top 100
#### 5.2.1 向上跳空（Gap Up）
{TOP100_GAP_UP}

#### 5.2.2 向下跳空（Gap Down）
{TOP100_GAP_DOWN}

---

## 6. 籌碼面（Institutional / Flow）
### 6.1 三大法人合計買超 Top 100
{TOP100_INST_NETBUY}

### 6.2 外資連買/連賣 Top 100
{TOP100_FII_STREAK}

### 6.3 投信偏好 Top 100（連買/買超）
{TOP100_IT_STRENGTH}

---

## 7. 融資融券 / 借券（Margin / Short / SBL）
### 7.1 融資餘額大增 Top 100
{TOP100_MARGIN_UP}

### 7.2 融券餘額/回補異常 Top 100
{TOP100_SHORT_ANOMALY}

### 7.3 借券賣出放大 Top 100
{TOP100_SBL_SPIKE}

---

## 8. 估值快照（Investment View）
### 8.1 低 PB + 高殖利率 Top 100
{TOP100_LOW_PB_HIGH_YIELD}

### 8.2 PE 變化異常 Top 100（估值重估）
{TOP100_PE_CHANGE}

### 8.3 品質因子快照 Top 100（ROE/現金流/負債比等）
{TOP100_QUALITY}

---

## 9. 策略結論區（Strategy Takeaways）
- 📈 偏多觀察（技術 + 籌碼 + 量能共振）
  - {BULLISH_TAKEAWAYS}
- ⚠️ 風險警示（爆量下跌 / 融資過熱 / 跳空下跌）
  - {RISK_WARNINGS}
- ⛔ 不建議追價清單（流動性/波動/訊號衝突）
  - {DO_NOT_CHASE}

---

## 10. 資料來源與免責
- Source : TPEx OpenAPI
- Note   : 本文件為研究用途，非投資建議

---

## 11. TPEx 流動性/事件風險提示（必讀）
- 低流動性門檻（近 20 日平均成交額）：{LIQ_THRESHOLD}
- 今日低流動性警示名單 Top 100（Avg20Turnover < 門檻）
{TOP100_LOW_LIQ}

- 事件驅動高風險（公告密度/短期飆漲）Top 100
{TOP100_EVENT_DRIVEN_RISK}