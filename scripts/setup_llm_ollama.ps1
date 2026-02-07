# =============================================
# Ollama LLM 部署腳本 (Windows PowerShell)
# =============================================
# 本腳本用於在 Windows 環境中部署 Ollama 及下載所需的 LLM 模型。
#
# 前置需求:
#   - NVIDIA GPU + CUDA 驅動程式
#   - 網路連線（用於下載模型）
#   - 至少 50GB 硬碟空間
#
# 使用方式:
#   .\scripts\setup_llm_ollama.ps1
# =============================================

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host " Ollama LLM 部署腳本" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

# --- Step 1: 檢查 Ollama 是否已安裝 ---
Write-Host "[1/5] 檢查 Ollama 安裝狀態..." -ForegroundColor Yellow

$ollamaPath = Get-Command ollama -ErrorAction SilentlyContinue

if ($null -eq $ollamaPath) {
    Write-Host "  Ollama 未安裝，正在下載安裝程式..." -ForegroundColor Yellow

    $installerUrl = "https://ollama.com/download/OllamaSetup.exe"
    $installerPath = "$env:TEMP\OllamaSetup.exe"

    Invoke-WebRequest -Uri $installerUrl -OutFile $installerPath
    Write-Host "  下載完成，請執行安裝程式: $installerPath" -ForegroundColor Green
    Write-Host "  安裝完成後請重新執行本腳本。" -ForegroundColor Yellow
    Start-Process $installerPath
    exit 0
}
else {
    $ollamaVersion = ollama --version 2>&1
    Write-Host "  Ollama 已安裝: $ollamaVersion" -ForegroundColor Green
}

# --- Step 2: 檢查 GPU ---
Write-Host ""
Write-Host "[2/5] 檢查 GPU 狀態..." -ForegroundColor Yellow

try {
    $gpuInfo = nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>&1
    Write-Host "  GPU: $gpuInfo" -ForegroundColor Green
}
catch {
    Write-Host "  警告: 無法偵測 NVIDIA GPU，模型推理可能會很慢" -ForegroundColor Red
}

# --- Step 3: 啟動 Ollama 服務 ---
Write-Host ""
Write-Host "[3/5] 確認 Ollama 服務運行中..." -ForegroundColor Yellow

try {
    $response = Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -Method Get -ErrorAction Stop
    Write-Host "  Ollama 服務已運行" -ForegroundColor Green
}
catch {
    Write-Host "  正在啟動 Ollama 服務..." -ForegroundColor Yellow
    Start-Process ollama -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 3
    Write-Host "  Ollama 服務已啟動" -ForegroundColor Green
}

# --- Step 4: 下載模型 ---
Write-Host ""
Write-Host "[4/5] 下載 LLM 模型..." -ForegroundColor Yellow

# 主力模型: SQLCoder (Text-to-SQL 專用)
# 注意: Ollama 可能需要使用社群提供的 SQLCoder 模型
# 如果沒有 sqlcoder 的 Ollama 版本，可用 codellama 或 llama3.1 替代
$models = @(
    @{ Name = "llama3.1:70b"; Description = "Llama 3.1 70B - 主力通用模型 (需要 ~40GB VRAM)" },
    @{ Name = "llama3.1:8b"; Description = "Llama 3.1 8B - 快速模型 (需要 ~6GB VRAM)" },
    @{ Name = "codellama:34b"; Description = "Code Llama 34B - 程式碼專用 (需要 ~20GB VRAM)" }
)

Write-Host ""
Write-Host "  可用模型清單:" -ForegroundColor Cyan
foreach ($model in $models) {
    Write-Host "    - $($model.Name): $($model.Description)"
}

Write-Host ""
Write-Host "  建議：先下載 llama3.1:8b 做初步測試，再下載 70b 版本做正式使用" -ForegroundColor Yellow
Write-Host ""

# 先下載快速模型做測試
$fastModel = "llama3.1:8b"
Write-Host "  正在下載快速模型: $fastModel ..." -ForegroundColor Yellow
Write-Host "  (此步驟可能需要 10-30 分鐘，取決於網路速度)" -ForegroundColor Gray

ollama pull $fastModel

Write-Host "  快速模型下載完成!" -ForegroundColor Green

# --- Step 5: 驗證 ---
Write-Host ""
Write-Host "[5/5] 驗證模型..." -ForegroundColor Yellow

$installedModels = ollama list 2>&1
Write-Host "  已安裝的模型:" -ForegroundColor Cyan
Write-Host $installedModels

# 測試生成
Write-Host ""
Write-Host "  測試 SQL 生成..." -ForegroundColor Yellow

$testPrompt = "Generate a simple SQL SELECT query to count all rows from a table called 'test_table'. Return only SQL, no explanation."
$testResult = ollama run $fastModel $testPrompt 2>&1

Write-Host "  測試結果: $testResult" -ForegroundColor Green

# --- 完成 ---
Write-Host ""
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host " 部署完成!" -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Ollama API: http://localhost:11434" -ForegroundColor White
Write-Host "  已安裝模型: $fastModel" -ForegroundColor White
Write-Host ""
Write-Host "  下一步:" -ForegroundColor Yellow
Write-Host "    1. 更新 .env 檔案中的 LLM 設定" -ForegroundColor White
Write-Host "    2. 如需下載主力模型 (70B)，執行:" -ForegroundColor White
Write-Host "       ollama pull llama3.1:70b" -ForegroundColor Gray
Write-Host "    3. 執行 Vanna 訓練:" -ForegroundColor White
Write-Host "       python scripts\train_vanna.py" -ForegroundColor Gray
Write-Host ""
