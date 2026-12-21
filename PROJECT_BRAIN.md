# PROJECT_BRAIN：臺北市政府地政局「智慧輿情戰情室 V1.0」
## 核心記憶與專案技術整合基準（Single Source of Truth｜v4.8 Word 跨表解析、去重補強、PWA 短名稱與免派案文案版）

> **文件更新日：** 2026-12-20
> **文件定位：** 本文件與 `TECH_MAP.yaml` 為本專案唯一真實來源（SSOT）。凡開啟新對話或進行各階段開發，AI 必須嚴格遵守本文件內所有原則、資安鐵律、權限矩陣與實碼規格；**手頭沒有最新實碼前，必須主動向使用者索取，絕不憑記憶臆測欄位或函式**。

---

## 一、 最高指導原則與資安／技術鐵律（Guardrails）

### 1. 最高設計原則
* **自動化優先：** 凡能透過排程、規則引擎、AI 預審或介面快捷鍵自動完成的環節，一律最大化自動化，將人力保留在最終判斷與異常處理。
* **零主機、零資料庫、零外包：** 純前端 GitHub Pages（HTML5 / CSS3 / 原生 JS / Bootstrap 5）＋ Google Sheets ＋ Google Apps Script（GAS）＋ GitHub Actions（Python 3）＋ Gemini API。
* **公務環境實測：** 府內公務電腦可開啟 `*.github.io` 與 `script.google.com`；TaipeiON 不開放外部 Webhook，故急件採 Email 通知＋前端一鍵複製 TaipeiON 單篇／批次通報文案。
* **視覺與文案定調：**
  * 低飽和暖奶油／莫蘭迪護眼色系（暖奶油底 `#FFFDF9`、柔白卡 `#FFFFFF`、柔框 `#EAE5DC`、墨黑字 `#2F2E2C`、霧面灰藍 `#4A6B82`；紅／黃／綠三色柔和膠囊）。
  * **白話化原則：** 前端與後端錯誤訊息嚴禁出現工程變數（如 `EXEC_KEY`、`VIEW_KEY`、`STAFF_KEY`、`APPROVER_KEY`、`OFFICE_KEYS_JSON`）或「金鑰」字眼，全面統一稱「**通行碼**」；單位統稱「**權責單位**」（涵蓋局本部 6 科、開發總隊、6 大地所）。
  * **禁用原生彈窗：** 全面以 Toast 角落輕提示或 Bootstrap Modal 取代原生 `alert()` / `confirm()`（v4.1 已全面清除最後 1 處原生 `confirm()`，改用 Bootstrap Modal）。

### 2. 公部門資安與內網相容鐵律
1. **移除公開靜態輿情 JSON：** GitHub Pages 為 Public Repo，絕不存放任何輿情資料或通行碼明文；所有資料一律帶通行碼向 GAS 請求。
2. **Drive 截圖 100% 走 GAS 驗證代理：** Google Drive 截圖權限一律「僅限本人」，絕不開公開連結；透過 GAS `action=getImage` 驗證後回傳 Base64 Data URI。
3. **通行碼管理與防暴力破解：**
   * 所有通行碼與機敏金鑰（`EXEC_KEY`、`VIEW_KEY`、`STAFF_KEY`、`APPROVER_KEY`、`OFFICE_KEYS_JSON`、`BOT_TOKEN`、`LINE_CHANNEL_ACCESS_TOKEN`、`GEMINI_API_KEY`）**僅存於 GAS `PropertiesService.getScriptProperties()`**。
   * **不支援網址帶碼（已移除 Magic Link）：** 徹底禁用 `?key=` 或 `#key=` 網址參數，避免截圖或轉傳網址外洩通行碼；同裝置由使用者手動輸入一次並以 `localStorage` 記憶。
   * **三頁登入防呆：** 皆附 `👁️` 顯示／隱藏切換（預設隱藏）、關閉手機鍵盤自動大寫／校正、強調英文大小寫一致、前端漸進冷卻（錯 3–4 次鎖 10s、5 次以上鎖 60s 並反白「如忘記通行碼，請洽新聞聯絡人」）；後端失敗固定延遲 `1.5s` 並以 `CacheService` 累計 10 分鐘異常次數（達 15 次寫入告警，不鎖全域）。
4. **本地化套件（`vendor/` 鐵律）：** 為防府內防火牆日後封鎖外部 CDN，Bootstrap 5 等前端套件須打包至專案 `vendor/` 目錄自給自足（v4.2 已全面改為讀取 `vendor/bootstrap/`，徹底移除外部 CDN）。
5. **信任邊界隔離：** 受控管道由 GAS 清洗入主庫 `Pending_Opinions`；外部黑盒 AI（Meta Muse）嚴禁直連主庫，僅寫入獨立檔案 `Muse_Staging`，由 GAS 單向拉回過濾。

### 3. GAS 併發與管線隔離鐵律
1. **強制寫入鎖：** 所有寫入操作一律包覆 `LockService.getScriptLock()`（`tryLock(10000)`，逾時回 429）。
2. **唯一鍵（`case_id`）：** 禁用列號，統一採 `TPyyyyMMdd-xxxx`（日期＋4 碼隨機碼）。
3. **表態零覆蓋：** 13 單位回報獨立存於 `Reviews_Log`，一律 `appendRow`，讀取時依 `case_id + unit_code` 取最新一筆。
4. **避開 CORS 預檢：** 前端 POST 強制 `Content-Type: text/plain;charset=utf-8`，body 放 `JSON.stringify(payload)`。
5. **管線隔離與關鍵字 SSOT：** 每日輿情 Word（`PROCESSED_DOC_HASHES`）與 LINE `.txt`（`PROCESSED_LINE_TXT_FINGERPRINTS`）完全獨立；所有 `include_keywords`、`exclude_keywords`、`whitelist` 統一由 Google Sheets 維護並經 `get_engine_config` 供應給 Python 爬蟲。

---

## 二、 五級通行碼權限矩陣與統一入口分流

所有人共用單一入口 **`index.html`**，輸入通行碼後自動導向對應畫面；任一頁面按下「登出」一律清除本機所有通行碼並導回 `index.html`。

| 角色層級 | 對應屬性鍵 | 登入後畫面與視角 | 權限範圍與治理規則 |
| :--- | :--- | :--- | :--- |
| **1. 最高長官** | `EXEC_KEY` | `index.html`（`👔 長官精簡視角`） | 隱藏幕僚鈕。嚴格 3 類白名單：① `待發言人裁示`；② 正式 `[已澄清]` 且屬紅燈／`media_count>=3`／`[長官交辦]`；③ 幕僚手動 `[已呈閱長官]`。預設排除觀察中案件。 |
| **2. 一般檢視** | `VIEW_KEY` | `index.html`（`🏛️ 戰情室總覽`） | 隱藏幕僚鈕。僅顯示「已初審核可」案件。 |
| **3. 一般幕僚** | `STAFF_KEY` | `index.html`（`🛠️ 幕僚總覽視角`）↔ `staff.html` | 顯示所有未結案案件；可初審、派科、交辦立案、立即收案、併案、批次產製 TaipeiON 通知。可依 TaipeiON 裁示代錄「確認 `[已澄清]`」與「裁示續辦」（後端自動標記 `[TaipeiON轉錄]`）。 |
| **4. 新聞發言人** | `APPROVER_KEY` | `index.html`（`⚖️ 發言人視角`，待裁示亮紅點）↔ `staff.html` | **向上相容完整幕僚權限**＋親核標記（`[系統親核]`）。進入 `staff.html` 時若有待裁示案件，自動切換至「⚖️ 待發言人裁示」分頁。 |
| **5. 權責單位（13 組）** | `OFFICE_KEYS_JSON` | 自動跳轉 `review.html`（`🏢 權責單位初審與回覆台`） | 僅見本單位主辦／協辦之「已初審核可」、「觀察中」及本單位補建交辦案；可回報草擬／陳核／擬澄清（標 `[科擬澄清:單位]`）／建議觀察／建議改派／建議併案；補建交辦強制鎖定 `main_unit = 本單位`。 |

---

## 三、 治理規則、SOP 脫鉤與排序準則

### 1. 13 單位與複合分派鐵律
* **局本部 6 科＋開發總隊（主辦）：** `測繪科`、`登記科`、`交易科`、`地價科`、`地用科`、`開發科`、`開發總隊`（另有 `不強派（市場感嘆）`）。
* **6 大地政事務所（原則協辦）：** `松山地政`、`古亭地政`、`建成地政`、`士林地政`、`中山地政`、`大安地政`（中正區模糊案標 `待確認地所`）。
* **強制複合規則：** 開發實務案由 `開發總隊` 主辦＋`開發科` 協辦；實價登錄哄抬＋蓋牌由 `地價科` 主辦＋`交易科` 協辦；地所窗口個案由局科主辦＋轄區地所協辦；純市場房價感嘆判綠燈＋`不強派（市場感嘆）`。

### 2. 燈號排序與紅燈 4 層危急權重
* 全站列表一律依 **紅燈 ＞ 黃燈 ＞ 綠燈** 排序。
* **紅燈內部 4 層權重（由上至下）：**
  1. **分秒必爭置頂：** `媒體索授權`（`網路第三類急迫`）／`待發言人裁示`／`長官交辦`（頂部同步顯示急報條）。
  2. **政治敏感／擴散升溫：** `議員點名`（白名單命中）／`media_count >= 3`（`🔥 擴散升溫`）／`[觀察中升溫]`。
  3. **未回報缺口：** 尚未有單位回報 ＞ 草擬中／已陳核。
  4. **已澄清下沉：** 標記正式 `[已澄清]` 之紅燈案件自動沉至紅燈區最底部。

### 3. 交辦立案、觀察中與澄清雙軌閉環
* **雙軌交辦：** 幕僚立案標 `[長官交辦]`；單位補建標 `[科內交辦/待幕僚核]` 並鎖定本單位。有連結做 URL 正規化撞車防呆（409 提示）；無連結填錨點詞 `[交辦錨點:...]` 僅產出弱關聯候選 `[疑似關聯交辦:TP...]`，**禁止無連結自動硬併**。
* **觀察中狀態：** 保留 10 天同案比對池；若併案使 `media_count >= 3` 或命中紅燈／白名單，標 `[觀察中升溫]` 提醒幕僚；預設不進 `EXEC_KEY`。
* **已澄清認定（選項 B 定案）：** 權責單位回報 `CLARIFIED` 僅標 `[科擬澄清:單位]`；經發言人或幕僚確認後才正式列 `[已澄清]`，後端依通行碼自動區分 `[系統親核]` 與 `[TaipeiON轉錄]`。併案時若子案有擬澄清摘要，自動帶入母案 `Reviews_Log` 並標 `[母案待確認澄清]`。
* **批次 TaipeiON 通知：** `staff.html`「已初審核可」分頁支援全選／僅未回報／紅黃燈快選，提供 **A 詳細版（依單位列案名）** 與 **C 簡單版（純權管點名）** 一鍵切換與編輯後複製。

---

## 四、 Google Sheets 資料庫現況（單主表實碼對齊）

實碼已收斂為**以 `Pending_Opinions`（24 欄）為核心單主表**，透過 `review_status`（`待幕僚初審`／`待發言人裁示`／`已初審核可`／`觀察中`／`已解決`／`已刪除`／`誤抓排除`）與 `flags` 控管全生命週期（`Cases_Main` 雖由初始化腳本建立，現行路由已不使用雙表搬移）。

* **核心分頁：** `Pending_Opinions`（24 欄，第 23–24 欄為 `media_count`、`media_sources`）、`Reviews_Log`（10 欄）、`Trash`、`Filtered_Log`（8 欄）、`AI_Calibration`（8 欄）、`Keywords_Config`（6 欄）、`Whitelist_Config`（7 欄）、`Redline_Config`（4 欄）、`Quick_Phrases`（5 欄）、`System_Meta`（4 欄）。
* **外部獨立中繼表：** `Muse_Staging`（`Target_Keywords`、`Raw_Inbox`、`Heartbeat_Log`）。

---

## 五、 已完成里程碑與後續待辦開發池

### 已完成里程碑（截至 v4.8）
* **階段 1A/1B：** 11 分頁初始化、每日輿情 Word（方案 B）、LINE Webhook（文字／單網址抓文降級／補圖／雙保險 OCR／檔案收件）、LINE 跨月 `.txt`（3 天窗＋逐則指紋去重）、Muse 隔離拉取＋心跳監測、10 分鐘排程與前端 `⚡ 立即收案`。
* **階段 C：** GitHub Actions Python 爬蟲（`fetch_opinions.py` ＋ `sources.yaml`，嚴格區分 `published_at` 與 `collected_at`，禁止 `lastmod` 降級；新聞 3 天硬篩）。
* **階段 D-1 / D-3 / v2–v4：** 擴散熱度（24 欄＋媒體清單 Modal）、雙軌交辦、觀察中與澄清閉環、五級通行碼統一入口、白話文案＋`👁️` 切換＋漸進冷卻＋後端 1.5s 防暴力延遲、手機版全寬卡片與單行膠囊、紅燈 4 層排序、幕僚手機版瘦身與 TaipeiON A/C 批次通知、同批候選聚類函式（`groupBatchCandidates_`）。

### 待辦開發池（依優先順序）
1. **【已完成｜v4.1 P1 實碼對齊小包】**（已落地：選項 B 核定軌跡、移除 `?key=`、清除原生 `confirm()`、修正 02/04/05 欄位與同名函式衝突、串接 `sanitizeGNewsItem_` 與 `groupBatchCandidates_`）
2. **【已完成｜v4.2 P2 內網自給自足】** 三頁前端已全面改讀 `vendor/bootstrap/`，移除外部 CDN 依賴。
3. **【已完成｜v4.3 P3 新聞稿雙軌追蹤】** 新增第 12 張分頁 `Press_Releases`（15 欄）；官網定時每 30 分鐘抓取（自動略過「採訪通知」＋ 0 額度抽出聯絡人對應 13 單位）；LINE 小群支援 `#澄清 [案號] 內容` 搶先建檔；收案自動比對露出與反噬（`🔥 二次反噬` 自動拉回母案紅燈並發急件告警）；`staff.html` 新增 `📢 新聞稿追蹤` 分頁、`index.html` 母案詳情窗顯示澄清成效。
4. **【已完成｜v4.4 P4 交辦附圖＋AI 讀圖預填＋市場感嘆降噪】** `staff.html` 與 `review.html` 同步開放 `Ctrl+V` 貼圖／手機選圖（上限 3 張、Canvas 1280px 壓縮）、存私人 Drive 並走 `getImage` 安全代理檢視、按需觸發 `✨ AI 讀圖預填`（不覆蓋已填欄位、失敗平滑降級）；`staff.html` 追蹤中將市場感嘆沉底收合並排除批次派案、`index.html` 預設勾選隱藏市場感嘆；`03_GeminiAndCalibration.gs` 新增 `AI_FALLBACK_COUNT` 降級記帳。
5. **【已完成｜v4.5 LINE 區間爬蟲戰報】** 上班日定時推播 3 次（09:00 早報／13:30 午報／17:30 晚報，假日靜默，月耗約 66 則安全控管免費額度），無新增且健康時採兩行精簡平安報；LINE 群組支援 `#戰報`／`#戰報 N`（0 推播額度隨時查）；`System_Meta` 同步記錄 `LAST_CRAWLER_PING` 爬蟲心跳。
6. **【已完成｜v4.5.1–v4.5.2 細節修補】** 修正官網新聞稿發稿日期抓取（列表頁民國日保底＋單篇寬鬆比對＋`總隊長`→`開發總隊`）；LINE Bot 新增 `#指令`／`#說明`／`#help` 指令表與 Quick Reply 快速按鈕（預留 `LINE_ALLOWED_USER_IDS` 私訊白名單）。
7. **【已完成｜v4.6 三頁暖系柔和版面優化】** 統一 `index.html`、`staff.html`、`review.html` 暖奶油與莫蘭迪柔和粉彩按鈕／徽章（降飽和＋深墨色字）、全卡片左側 4px 燈號色條、手機單行防折行導覽列＋底部 5.5rem 安全留白、`staff.html` 分頁橫滑漸層提示與件數徽章＋底部浮動 TaipeiON 批次動作列、`index.html` 市場感嘆隱藏透明提示列一鍵切換、`review.html` 輕量膠囊篩選列。
8. **【已完成｜v4.7 三角色獨立 PWA 支援】** 新增 `sw.js`（僅快取本地 `vendor/` 與 `icons/`，HTML 與 GAS API 嚴守網路優先不快取）、三支獨立 manifest（`manifest.webmanifest`／`manifest-staff.webmanifest`／`manifest-review.webmanifest`）與三色莫蘭迪吹哨巡查兔圖示（`icons/` 共 9 檔：總覽霧藍、幕僚暖杏、單位鼠尾草綠）；`index.html` 補齊 `WARROOM_OFFICE_KEY` 自動轉址防呆。
9. **【已完成｜v4.8 實戰微調合輯】** `04_IngestPipeline.gs` 修正每日輿情 Word 跨表格／跨段落解析（`parseSecretariatDocTables_` 提升 `current` 至文件層級遍歷 `body.getNumChildren()` 完整抓齊原文）、新增正規化標題指紋去重並將 `Trash` 分頁納入去重黑名單（根治 GNews 換網址與舊影片刪後復活）、入庫正規化舊「不強派」為「免派案（趨勢參考）」；三頁前端與三支 `.webmanifest` 套用 PWA 方案 A 4 字短名稱（`地政輿情`／`輿情初審`／`輿情回覆`）與全面升級「免派案（趨勢參考）」文案（向下相容舊資料）。
10. **【爬蟲補完】** PTT `home-sale` 改接 Atom Feed 或備援方案（Dcard 不納入）；待現有版本實跑觀察後再行排程。
