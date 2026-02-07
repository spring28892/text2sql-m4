# =============================================
# 社工資料查詢平台 - Docker 映像
# =============================================
# 此映像包含 Streamlit 應用程式及所有依賴
# LLM 推理服務 (Ollama/vLLM) 需另外部署

FROM python:3.11-slim

# 設定環境變數
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# 安裝系統依賴（含 SQL Server ODBC 驅動）
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gnupg2 \
    unixodbc-dev \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && curl -fsSL https://packages.microsoft.com/config/debian/12/prod.list | tee /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y msodbcsql17 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# 建立工作目錄
WORKDIR /app

# 安裝 Python 依賴
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 複製應用程式
COPY . .

# 建立必要的目錄
RUN mkdir -p /app/data/chromadb /app/logs

# Streamlit 設定
RUN mkdir -p /root/.streamlit
RUN echo '[server]\nheadless = true\nport = 8501\naddress = "0.0.0.0"\n\n[theme]\nprimaryColor = "#4E79A7"\nbackgroundColor = "#FFFFFF"\nsecondaryBackgroundColor = "#F8F9FA"\ntextColor = "#1A1A2E"\n' > /root/.streamlit/config.toml

# 暴露端口
EXPOSE 8501

# 健康檢查
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

# 啟動命令
CMD ["streamlit", "run", "app/streamlit_app.py"]
