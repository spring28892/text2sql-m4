# 社工資料整合 Text-to-SQL 平台

> 以自然語言查詢社會福利資料倉儲，實現跨系統資料整合與數據驅動決策

## 專案概述

本專案旨在透過 Text-to-SQL 技術，讓社工人員（督導及第一線社工）能以自然語言查詢儲存於 SQL Server Data Warehouse 中的多系統資料，包含：

- 兒童少年安置管理
- 脆弱家庭個案管理
- 身心障礙個案管理
- 其他社會福利相關資訊

## 核心功能

1. **自然語言查詢**：使用者輸入中文問題，系統自動轉換為 SQL 查詢
2. **跨系統整合查詢**：透過 hashed_id 串聯不同系統資料
3. **視覺化呈現**：查詢結果自動產生圖表
4. **報表匯出**：支援 Excel / CSV 匯出
5. **查詢透明度**：顯示生成的 SQL 與自然語言解釋
6. **安全機制**：SQL 驗證層確保僅執行 SELECT 查詢

## 技術架構

```
使用者 (Streamlit Web UI)
    ↓ 自然語言提問
查詢理解與路由層
    ↓ 分流簡單/複雜查詢
Text-to-SQL 引擎 (Vanna.ai + RAG)
    ↓ 利用 Data Dictionary + 範例 Q&A
本地 LLM (SQLCoder-70B / Llama 3.1 70B via vLLM)
    ↓ 生成 SQL
SQL 驗證與安全層
    ↓ 語法檢查 + 安全過濾
SQL Server Data Warehouse (Read-Only)
    ↓ 執行查詢
結果處理 + 視覺化 (Pandas + Plotly)
    ↓ 圖表 + 匯出
使用者介面
```

## 快速開始

### 前置需求

- Python 3.11+
- SQL Server 連線權限 (Read-Only)
- NVIDIA GPU (建議 48GB+ VRAM，如 RTX A6000)
- CUDA 12.x
- Ollama 或 vLLM（本地 LLM 推理）

### 安裝

```bash
# 1. 建立虛擬環境
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux

# 2. 安裝依賴
pip install -r requirements.txt

# 3. 複製並設定環境變數
copy .env.example .env
# 編輯 .env 填入 SQL Server 連線資訊

# 4. 部署本地 LLM（二擇一）
# 方案 A: Ollama（簡單）
scripts\setup_llm_ollama.ps1
# 方案 B: vLLM（高效能）
scripts\setup_llm_vllm.ps1

# 5. 訓練 Vanna（餵入 schema 與範例）
python scripts\train_vanna.py

# 6. 啟動應用程式
streamlit run app\streamlit_app.py
```

### 使用方式

1. 開啟瀏覽器訪問 `http://localhost:8501`
2. 在輸入框中用中文輸入問題，例如：
   - 「特定 hashed_id 個案，總共接受多少不同系統提供的服務或金援」
   - 「2026年1月台北市士林區的社福中心入住個案類型有哪幾類」
   - 「新北市板橋區老人照顧機構的入住案例數跟出院案例數」
3. 系統會自動生成 SQL、執行查詢並以表格/圖表呈現結果
4. 可展開「查看 SQL」檢視生成的查詢語句
5. 點擊「匯出」下載 Excel 或 CSV 檔案

## 專案結構

```
text2sql/
├── README.md                       # 本文件
├── requirements.txt                # Python 依賴
├── .env.example                    # 環境變數範本
├── docker-compose.yml              # Docker 部署配置
├── Dockerfile                      # Docker 映像定義
│
├── docs/                           # 文件
│   ├── architecture.md             # 架構設計文件
│   ├── poc_milestones.md           # POC 里程碑與時程表
│   ├── data_inventory_template.md  # 資料表盤點模板
│   ├── qa_training_template.md     # Q&A 訓練範例模板
│   ├── deployment_guide.md         # 部署指南
│   └── security_guidelines.md      # 安全與隱私規範
│
├── config/                         # 設定檔
│   ├── settings.py                 # 全域設定
│   └── database.py                 # 資料庫連線設定
│
├── src/                            # 核心程式碼
│   ├── llm/
│   │   ├── model_manager.py        # LLM 模型管理
│   │   └── prompt_templates.py     # Prompt 模板
│   ├── sql_engine/
│   │   ├── vanna_setup.py          # Vanna.ai 設定與整合
│   │   ├── sql_validator.py        # SQL 安全驗證
│   │   └── query_router.py         # 查詢複雜度路由
│   ├── training/
│   │   ├── schema_trainer.py       # Schema 訓練模組
│   │   └── sample_queries/
│   │       └── examples.yaml       # Q&A 訓練範例
│   ├── visualization/
│   │   └── chart_generator.py      # 圖表產生器
│   └── utils/
│       ├── logger.py               # 日誌系統
│       └── export.py               # 報表匯出
│
├── app/                            # Streamlit 前端
│   ├── streamlit_app.py            # 主應用程式
│   └── components/
│       ├── sidebar.py              # 側邊欄
│       ├── query_input.py          # 查詢輸入
│       ├── result_display.py       # 結果顯示
│       └── sql_viewer.py           # SQL 檢視器
│
├── scripts/                        # 工具腳本
│   ├── setup_llm_ollama.ps1        # Ollama 部署腳本
│   ├── setup_llm_vllm.ps1         # vLLM 部署腳本
│   ├── train_vanna.py              # Vanna 訓練腳本
│   └── test_queries.py             # 查詢準確度測試
│
└── tests/                          # 測試
    ├── test_sql_validator.py       # SQL 驗證測試
    ├── test_query_router.py        # 查詢路由測試
    └── test_vanna_accuracy.py      # Vanna 準確度測試
```

## 團隊

- **Data Scientist x2**：核心引擎開發與模型訓練
- **TPM x1**：專案管理、需求收集、使用者測試協調

## 授權

本專案為內部使用，未經授權不得對外散布。

## 技術選型依據

- **LLM**：SQLCoder-70B / Llama 3.1 70B（非中國模型，符合政府資安政策）
- **框架**：Vanna.ai（開源、支援 SQL Server、內建 RAG）
- **推理引擎**：vLLM / Ollama（本地部署，資料不外傳）
- **前端**：Streamlit（快速原型、內建視覺化）
- **視覺化**：Plotly（互動式圖表）
