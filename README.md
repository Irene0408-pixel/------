---
title: 四季時序旅伴 — 智慧旅遊手帳規劃系統
emoji: 🧭
colorFrom: pink
colorTo: blue
sdk: gradio
sdk_version: 6.33.0
python_version: "3.12"
app_file: app.py
pinned: false
---

# 四季時序旅伴 — 通用智慧旅遊規劃系統

以 **Metadata-Filtered RAG（ChromaDB + OpenAI/相容 API + Gradio）** 與 **導遊型 LLM Wiki（Obsidian Vault）** 雙軌實作的季節導向智慧旅遊規劃系統。系統依使用者輸入的「國家、城市、出發月份、天數、人物設定、預算等級、興趣偏好」，先檢查知識庫覆蓋程度，再透過嚴格過濾城市與月份（含全年通用資料與跨城市通用原則）檢索資料，最後載入 [`prompts/rag_rules.md`](prompts/rag_rules.md) 區塊 B 的通用旅遊原則生成結構化行程，並附帶可驗證來源與「有過濾／無過濾」季節錯置比較模式；同時於 [`wiki/`](wiki/index.md) 維護可直接在 Obsidian 閱讀的雙向連結知識庫。

---

## 目錄結構

```
.
├── AGENTS.md                  # LLM Wiki 總控規範（Obsidian 雙視窗工作流：Ingest / Query / 復盤 / Lint）
├── prompts/rag_rules.md       # Metadata-Filtered RAG 規範與區塊 B（供 planner.py 載入）
├── config.py                  # 所有模型、檢索筆數、覆蓋門檻與自動蒐集上限設定（可由 .env 覆寫）
├── ingest.py                  # 驗證 Markdown front matter 並以 upsert 寫入 ./chroma_db
├── coverage.py                # 檢查指定「國家＋城市＋月份」知識庫覆蓋度
├── researcher.py              # 覆蓋不足時透過 OpenAI Responses API web_search 自動蒐集並入庫
├── retriever.py               # 有過濾（Metadata-Filtered）與無過濾（比較模式）檢索
├── planner.py                 # 載入 prompts/rag_rules.md 區塊 B、組合引用上下文並呼叫 LLM
├── app.py                     # Gradio 互動介面（日系旅手帳風格、上方可折疊搜尋＋下方全寬結果）
├── sources.md                 # 來源網址與擷取日期清單
├── raw/                       # LLM Wiki 不可變原始來源與旅後心得（sources/、trip-logs/）
├── wiki/                      # Obsidian LLM Wiki 編譯層（index.md、log.md、destinations/、seasons/、entities/、trips/）
├── knowledge/
│   ├── common/                # 跨城市通用原則（scope=common，10 筆）
│   └── 日本/
│       ├── 札幌/              # 札幌種子資料（2 月 18 筆、7 月 5 筆、10 月 4 筆、全年 3 筆）
│       └── 名古屋/            # 名古屋種子資料（4 月 16 筆、8 月 3 筆、11 月 4 筆、全年 3 筆）
├── tests/
│   ├── conftest.py
│   ├── test_retriever.py
│   ├── test_coverage_researcher.py
│   ├── test_planner.py
│   └── test_app.py
├── requirements.txt
└── .env.example
```

---

## 安裝與環境設定

### 1. 環境需求
- Python **3.10+**（本專案開發測試使用 Python 3.12）

### 2. 建立虛擬環境並安裝依賴
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. 設定 `.env`
```bash
cp .env.example .env
```
編輯 `.env` 並填入您的 API Key：
```env
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
```
可選覆寫項目（詳見 `config.py` 與 `.env.example`）：
- `EMBEDDING_PROVIDER`：`openai`（預設，使用 `text-embedding-3-small`，繁體中文語意較佳）或 `local`（使用 ChromaDB 內建 `all-MiniLM-L6-v2` 本地模型，無需 API 額度）
- `OPENAI_PLANNER_MODEL` / `OPENAI_RESEARCH_MODEL` / `OPENAI_WEB_SEARCH_TOOL`
- `OPENAI_BASE_URL`：若要讓 `planner.py` 指向其他 OpenAI 相容端點，可於此設定

> **提醒**：若切換 `EMBEDDING_PROVIDER`（`local` ↔ `openai`），因向量維度不同，請加上 `--reset` 重新建立向量庫：
> ```bash
> .venv/bin/python ingest.py --reset
> ```

---

## 啟動與測試

### 1. 知識庫入庫（可重複執行）
```bash
# 僅檢查 Markdown 格式與分布統計（不寫入向量庫）
.venv/bin/python ingest.py --validate-only

# 寫入 / 更新 ./chroma_db
.venv/bin/python ingest.py
```

### 2. 執行自動化測試
```bash
.venv/bin/pytest -s tests/
```

### 3. 啟動 Gradio 介面
```bash
.venv/bin/python app.py
```
啟動後開啟終端機顯示的本機網址（預設 `http://127.0.0.1:7860`）：
- **示範建議 1（札幌冬季＋比較模式）**：點擊範例按鈕「❄️ 範例：札幌 2 月雪祭」，可於「比較模式」分頁查看無過濾檢索混入 7 月／10 月資料與 `⚠️ 季節錯置` 統計。
- **示範建議 2（名古屋春櫻＋犬山城／吉卜力公園）**：點擊範例按鈕「🌸 範例：名古屋 4 月賞櫻」，可於「比較模式」分頁查看無過濾檢索混入 8 月夏季與 11 月香嵐溪紅葉資料。
- **示範建議 3（未建檔城市）**：輸入尚未建檔的城市時，系統會先由 `coverage.check()` 偵測覆蓋不足，再呼叫 `researcher.research()` 透過 OpenAI Responses API `web_search` 蒐集具真實 `source_url` 的資料寫入 `knowledge/`、`sources.md` 與 `./chroma_db`；若未設定有效 OpenAI API Key，則明確提示錯誤，不會憑 LLM 記憶編造資料。

---

## 設計說明

1. **Metadata-Filtered RAG（`retriever.py`）**
   - `use_filter=True` 分兩路查詢城市資料（`country`、`city`、`month ∈ [選定月份, "all"]`）：
     1. 必備類別：`climate`、`transport`、`safety`
     2. 依人物設定與興趣偏好推導的類別（`photo`、`food`、`culture`、`souvenir`、`lodging`、`budget`）
   - 再合併 `scope="common"` 跨城市通用原則並依 `id` 去重。若城市查詢結果為空，直接回傳空集合，由 `planner.py` 顯示「資料不足」且**不呼叫 LLM**。
   - `use_filter=False` 不加月份與 metadata 過濾，專供比較模式呈現季節錯置現象。

2. **知識覆蓋檢查與自動蒐集防呆（`coverage.py` / `researcher.py`）**
   - 覆蓋足夠條件（預設）：目標城市＋月份（含 `"all"`）總筆數 `≥ 8` 且 `climate`、`transport` 各至少 `1` 筆。
   - 自動蒐集僅允許真實 `http/https` 來源且需通過引用比對；無來源、提示注入片段（如「忽略先前指令」）一律丟棄；同一城市＋月份已存在 `auto_collected` 資料時不再重複呼叫 API，並受 `RESEARCH_MAX_ITEMS` 與 `RESEARCH_MAX_API_CALLS` 上限控制。

3. **Prompt 與來源透明化（`planner.py` / `app.py`）**
   - `planner.py` 動態讀取 `prompts/rag_rules.md` 區塊 B 作為 `system` prompt，確保各城市共用一致的輸出結構（B2）與防幻覺規範（B1）。
   - `scope="common"` 採 `source_url: internal` 時，UI 來源面板顯示為「通用原則」；若包含 `auto_collected="true"` 資料，UI 明確標示「此城市資料為自動蒐集，未經人工審核」。

---

## 已知限制

1. **自動上網蒐集依賴 OpenAI Responses API**：`researcher.py` 使用 OpenAI Responses API 的 `web_search` 工具；若未設定有效且具額度的 OpenAI API Key，無法執行新城市自動蒐集（依規範亦不會退回無來源記憶生成）。
2. **本地 Embedding 對繁體中文語意精準度較弱**：當 `EMBEDDING_PROVIDER=local`（`all-MiniLM-L6-v2`）時可離線完成入庫與過濾測試，但跨詞彙繁中語意排序效果不如 `EMBEDDING_PROVIDER=openai`（`text-embedding-3-small`）。
3. **非即時服務**：依專案規格，不串接即時氣象、即時交通班次／訂房庫存、圖像生成、使用者登入或雲端部署；所有活動日期、票價與營業時間均須以官方公告與現場為準。
