# 社工資料整合 Text-to-SQL 平台

> Mac Mini M4 16GB 版本 — 開發與 POC 測試環境

## 版本說明

此為 **Mac Mini M4 16GB (Apple Silicon)** 最佳化版本，與 GPU 工作站版本（master 分支）的主要差異：

| 項目 | 本版本 (m4-mini) | GPU 版本 (master) |
|------|-----------------|-------------------|
| 硬體 | Mac Mini M4 16GB | GPU 工作站 (A6000 48GB) |
| 主力模型 | Phi-4 14B | SQLCoder-70B |
| 快速模型 | Llama 3.1 8B | SQLCoder-15B |
| 推理引擎 | Ollama (Metal) | Ollama / vLLM (CUDA) |
| 預估回應 | 5-15 秒 | 2-6 秒 |
| 適合場景 | 開發/測試/Demo | 正式使用/多人 |

## 快速開始

### 1. 前置需求

- macOS 14+ (Sonoma)
- Python 3.11+
- Homebrew
- SQL Server 連線權限 (Read-Only)

### 2. 一鍵部署 Ollama + 模型

```bash
chmod +x scripts/setup_llm_ollama.sh
./scripts/setup_llm_ollama.sh
```

此腳本會自動：
- 安裝 Ollama
- 安裝 SQL Server ODBC Driver
- 下載 `llama3.1:8b`（快速模型，~5GB）
- 下載 `phi4:14b`（主力模型，~9GB）

### 3. 安裝 Python 環境

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. 設定環境變數

```bash
cp .env.example .env
# 編輯 .env，填入 SQL Server 連線資訊
```

### 5. 訓練 Vanna

```bash
# 從範例 Q&A 訓練
python scripts/train_vanna.py --examples src/training/sample_queries/examples.yaml

# 如果已連線 SQL Server，可自動擷取 Schema
python scripts/train_vanna.py --auto-schema
```

### 6. 啟動應用程式

```bash
streamlit run app/streamlit_app.py
```

開啟瀏覽器訪問 `http://localhost:8501`

## M4 16GB 可用模型

| 模型 | 大小 | 記憶體需求 | 推理速度 | 適用場景 |
|------|------|-----------|---------|---------|
| **llama3.1:8b** | 8B | ~5GB | ~20-25 tok/s | 快速模型、中文理解佳 |
| **phi4:14b** | 14B | ~9GB | ~12-18 tok/s | 主力模型、推理能力強 |
| codellama:13b | 13B | ~8GB | ~15-20 tok/s | 備選、程式碼專用 |
| gemma2:9b | 9B | ~6GB | ~18-22 tok/s | 備選、Google 出品 |
| mistral:7b | 7B | ~5GB | ~22-28 tok/s | 備選、穩定可靠 |

> 注意：M4 16GB **無法**運行 70B 以上的模型。Ollama 會自動管理模型載入/卸載。

## M4 版本特殊設計

### 模型切換策略

由於 Ollama 在 16GB 記憶體下一次只能載入一個模型，切換模型需要 5-10 秒載入時間。
因此 M4 版本的查詢路由器做了調整：

```
GPU 版本: SIMPLE → 快速模型, MEDIUM/COMPLEX → 主力模型
M4 版本:  SIMPLE/MEDIUM → 快速模型, COMPLEX → 主力模型
```

只有跨系統查詢等複雜查詢才會切換到較大的主力模型，減少模型切換開銷。

### 記憶體最佳化

- Context window 限制為 4096 tokens（GPU 版本為 8192）
- 查詢結果上限降為 5000 筆（GPU 版本為 10000）
- SQL 逾時延長至 90 秒（GPU 版本為 60 秒）

## 專案結構

```
text2sql-m4/
├── README.md                       # 本文件
├── requirements.txt                # Python 依賴
├── .env.example                    # 環境變數範本 (M4 版)
├── docker-compose.yml              # Docker 配置 (無 GPU)
├── Dockerfile                      # Docker 映像
├── docs/                           # 文件
├── config/                         # 設定檔 (M4 最佳化)
│   ├── settings.py                 # 全域設定（無 vLLM）
│   └── database.py                 # 資料庫連線
├── src/
│   ├── llm/
│   │   ├── model_manager.py        # LLM 管理（僅 Ollama + Azure）
│   │   └── prompt_templates.py     # Prompt 模板
│   ├── sql_engine/
│   │   ├── vanna_setup.py          # Vanna.ai (4096 ctx)
│   │   ├── sql_validator.py        # SQL 安全驗證
│   │   └── query_router.py         # 查詢路由（M4 策略）
│   ├── training/                   # 訓練模組
│   ├── visualization/              # 圖表產生
│   └── utils/                      # 工具模組
├── app/
│   └── streamlit_app.py            # Web 介面
├── scripts/
│   ├── setup_llm_ollama.sh         # macOS Ollama 部署腳本
│   ├── train_vanna.py              # Vanna 訓練
│   └── test_queries.py             # 準確度測試
└── tests/                          # 測試
```

## 從 M4 遷移到 GPU 工作站

當準備轉到 GPU 工作站正式使用時，只需：

1. 切換到 master 分支（GPU 版本）
2. 修改 `.env` 中的模型設定為 70B
3. ChromaDB 訓練資料可直接複製過去（`data/chromadb/` 目錄）

```bash
# 複製訓練資料到 GPU 工作站
scp -r data/chromadb/ user@gpu-server:/path/to/text2sql/data/
```

## 授權

本專案為內部使用，未經授權不得對外散布。

## 技術選型

- **LLM**: Phi-4 14B / Llama 3.1 8B（非中國模型，符合政府資安政策）
- **框架**: Vanna.ai（開源、支援 SQL Server、內建 RAG）
- **推理引擎**: Ollama（Apple Metal 加速）
- **前端**: Streamlit
- **視覺化**: Plotly
