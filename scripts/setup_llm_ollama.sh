#!/bin/bash
# =============================================
# Ollama LLM 部署腳本 (macOS / Apple Silicon)
# =============================================
# 本腳本用於在 Mac Mini M4 環境中部署 Ollama 及下載所需的 LLM 模型。
#
# 前置需求:
#   - macOS 14+ (Sonoma 或更新)
#   - Apple Silicon (M4)
#   - 至少 20GB 可用硬碟空間
#   - Homebrew (建議)
#
# 使用方式:
#   chmod +x scripts/setup_llm_ollama.sh
#   ./scripts/setup_llm_ollama.sh
# =============================================

set -e

echo "============================================="
echo " Ollama LLM 部署腳本 (Mac Mini M4)"
echo "============================================="
echo ""

# --- Step 1: 檢查系統 ---
echo "[1/6] 檢查系統環境..."

# 確認 Apple Silicon
ARCH=$(uname -m)
if [ "$ARCH" = "arm64" ]; then
    echo "  ✅ Apple Silicon 架構: $ARCH"
else
    echo "  ⚠️  非 Apple Silicon 架構: $ARCH（效能可能不佳）"
fi

# 確認 macOS 版本
OS_VERSION=$(sw_vers -productVersion)
echo "  ✅ macOS 版本: $OS_VERSION"

# 確認記憶體
MEM_GB=$(sysctl -n hw.memsize | awk '{printf "%.0f", $1/1073741824}')
echo "  ✅ 記憶體: ${MEM_GB}GB"

if [ "$MEM_GB" -lt 16 ]; then
    echo "  ⚠️  記憶體不足 16GB，大型模型可能無法運行"
fi

# --- Step 2: 安裝 Ollama ---
echo ""
echo "[2/6] 檢查 Ollama 安裝狀態..."

if command -v ollama &> /dev/null; then
    OLLAMA_VERSION=$(ollama --version 2>&1 || echo "unknown")
    echo "  ✅ Ollama 已安裝: $OLLAMA_VERSION"
else
    echo "  Ollama 未安裝，正在安裝..."

    if command -v brew &> /dev/null; then
        echo "  使用 Homebrew 安裝..."
        brew install ollama
    else
        echo "  使用官方安裝腳本..."
        curl -fsSL https://ollama.com/install.sh | sh
    fi

    echo "  ✅ Ollama 安裝完成"
fi

# --- Step 3: 啟動 Ollama 服務 ---
echo ""
echo "[3/6] 確認 Ollama 服務運行中..."

if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "  ✅ Ollama 服務已運行"
else
    echo "  正在啟動 Ollama 服務..."
    ollama serve &
    sleep 3

    if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
        echo "  ✅ Ollama 服務已啟動"
    else
        echo "  ❌ Ollama 服務啟動失敗，請手動執行: ollama serve"
        exit 1
    fi
fi

# --- Step 4: 安裝 ODBC Driver ---
echo ""
echo "[4/6] 檢查 SQL Server ODBC Driver..."

if odbcinst -q -d | grep -q "ODBC Driver"; then
    echo "  ✅ ODBC Driver 已安裝"
else
    echo "  正在安裝 Microsoft ODBC Driver..."
    if command -v brew &> /dev/null; then
        brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release
        brew update
        HOMEBREW_ACCEPT_EULA=Y brew install msodbcsql18 mssql-tools18
        echo "  ✅ ODBC Driver 18 安裝完成"
    else
        echo "  ⚠️  請先安裝 Homebrew，然後重新執行本腳本"
        echo "  安裝 Homebrew: /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
    fi
fi

# --- Step 5: 下載模型 ---
echo ""
echo "[5/6] 下載 LLM 模型..."
echo ""
echo "  Mac Mini M4 16GB 建議模型:"
echo "    ┌─────────────────────────────────────────────────┐"
echo "    │ 模型               大小    用途                  │"
echo "    ├─────────────────────────────────────────────────┤"
echo "    │ llama3.1:8b        ~5GB   快速模型 (中文佳)      │"
echo "    │ phi4:14b           ~9GB   主力模型 (推理強)      │"
echo "    │ codellama:13b      ~8GB   備選 (程式碼專用)      │"
echo "    └─────────────────────────────────────────────────┘"
echo ""

# 下載快速模型
echo "  [1/2] 下載快速模型: llama3.1:8b ..."
echo "         (約 5GB，需 5-15 分鐘)"
ollama pull llama3.1:8b

echo "  ✅ llama3.1:8b 下載完成"

# 下載主力模型
echo ""
echo "  [2/2] 下載主力模型: phi4:14b ..."
echo "         (約 9GB，需 10-25 分鐘)"
ollama pull phi4:14b

echo "  ✅ phi4:14b 下載完成"

# --- Step 6: 驗證 ---
echo ""
echo "[6/6] 驗證安裝..."

echo "  已安裝的模型:"
ollama list

# 測試快速模型
echo ""
echo "  測試 SQL 生成 (llama3.1:8b)..."
TEST_RESULT=$(ollama run llama3.1:8b "Generate a simple T-SQL SELECT query to count rows from a table called 'test_table'. Return ONLY the SQL, no explanation." 2>&1 | head -5)
echo "  結果: $TEST_RESULT"

# --- 完成 ---
echo ""
echo "============================================="
echo " 部署完成! 🎉"
echo "============================================="
echo ""
echo "  Ollama API: http://localhost:11434"
echo "  主力模型:   phi4:14b"
echo "  快速模型:   llama3.1:8b"
echo "  平台:       Mac Mini M4 (${MEM_GB}GB)"
echo ""
echo "  下一步:"
echo "    1. 複製並設定環境變數:"
echo "       cp .env.example .env"
echo "       # 編輯 .env 填入 SQL Server 連線資訊"
echo ""
echo "    2. 安裝 Python 依賴:"
echo "       python -m venv venv"
echo "       source venv/bin/activate"
echo "       pip install -r requirements.txt"
echo ""
echo "    3. 訓練 Vanna:"
echo "       python scripts/train_vanna.py --examples src/training/sample_queries/examples.yaml"
echo ""
echo "    4. 啟動應用程式:"
echo "       streamlit run app/streamlit_app.py"
echo ""
echo "  效能參考:"
echo "    llama3.1:8b  → ~20-25 tokens/sec (回應 3-5 秒)"
echo "    phi4:14b     → ~12-18 tokens/sec (回應 5-10 秒)"
echo ""
