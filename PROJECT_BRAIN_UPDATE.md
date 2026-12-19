## 階段 1B / C / D-1 核心進度與架構鐵律（2026-12-20 更新）

### 1. 實碼核對與隔離鐵律
- **實碼核對鐵律**：手頭沒有最新實碼前，必須主動向使用者索取，絕不憑記憶臆測欄位或函式。
- **管線隔離**：每日輿情 Word（方案 B：`ingestDailyWordDocs`）與 LINE 跨月 `.txt`（`ingestTvBackupTxt`）完全獨立，雜湊鍵分開維護（`PROCESSED_DOC_HASHES` vs `PROCESSED_LINE_TXT_FINGERPRINTS`）。
- **關鍵字 SSOT**：所有 `include_keywords`、`exclude_keywords` 與 `whitelist` 統一由 Google Sheets 維護並透過 GAS `get_engine_config` 供應；GitHub 端僅保留技術性的 `scripts/sources.yaml`，不另建 `keywords_rules.yaml`。

### 2. 收案與排程升級
- **GAS 背景排程**：`installStage1ATriggers()` 統一改為每 **10 分鐘**巡檢（Word / LINE `.txt` / Muse）。
- **前端快捷鍵**：`staff.html` 頂部新增金鑰保護的 `⚡ 立即收案`（呼叫 `run_ingest_now`，支援 `all`/`word`/`txt`/`muse`）。
- **LINE 收案**：`.txt` 採 3 天滑動視窗＋逐則指紋去重＋無日期檔 `[無日期待核]` 降級（單檔上限 30 則）；LINE 單一網址抓文受限時以 `force_keep: true` 保留原連結進待審。

### 3. Python 自動爬蟲（階段 C）
- **架構**：`scripts/fetch_opinions.py` ＋ `scripts/sources.yaml` ＋ `.github/workflows/fetch_opinions.yml`（上班時段每 30 分鐘、假日每 3 小時，支援手動 `workflow_dispatch`）。
- **時間防誤判**：嚴格區分 `published_at` 與 `collected_at`，News Sitemap 僅採 `<news:publication_date>`，**絕不降級使用 `<lastmod>`**；新聞類嚴格執行 3 天硬篩。
- **穩定度設定**：`batch_size: 5`、`timeout: 150s`、單批 `try/except` 錯誤隔離；TVBS 改走 `gnews_site` 零維護保底。
- **PTT 房板（待辦）**：已實作 `home-sale` 4 道漏斗＋首週觀察模式（`PTT_OBSERVE_ONLY=true`），因 GitHub Actions 機房 IP 遭 PTT 網頁版回傳 500，暫列待辦，待全站跑順後改接 Atom Feed 或備援方案。

### 4. 擴散熱度累計（階段 D-1）
- `Pending_Opinions` 擴充第 23 欄 `media_count` 與第 24 欄 `media_sources`（執行 `upgradeSchemaForStageD1()` 一鍵補齊）。
- 幕僚點選 `📦 確認併入已解決` 時，自動將子案媒體家數與來源併入母案；母案累計 **>= 3 家媒體**自動標記 `[🔥擴散升溫]`，並於 `index.html` 總覽與詳情頁高亮顯示。

### 5. 下一階段（階段 D-2 待開發）
- 建置業務科初審頁 `review.html`（13 組 `Office Key`、建議併案、移除待確認地所、澄清觀測）。
- 回頭處理 PTT `home-sale` Atom Feed／備援收網與誤報降噪調校。
