# 超白話教學：從零開始跑起來

> 寫給不熟悉程式開發環境的社工夥伴和 PM，一步一步帶你把系統跑起來。
> 如果你是 Data Scientist，可以直接看 README.md。

---

## 目錄

1. [搞懂我們在幹嘛](#1-搞懂我們在幹嘛)
2. [確認你手上有什麼](#2-確認你手上有什麼)
3. [安裝基礎工具](#3-安裝基礎工具)
4. [下載 AI 模型](#4-下載-ai-模型)
5. [設定專案](#5-設定專案)
6. [連上資料庫](#6-連上資料庫)
7. [教 AI 認識你的資料](#7-教-ai-認識你的資料)
8. [啟動系統](#8-啟動系統)
9. [開始查詢](#9-開始查詢)
10. [常見問題](#10-常見問題)

---

## 1. 搞懂我們在幹嘛

簡單說，我們要做的事情是：

```
你用中文問問題  →  AI 幫你寫 SQL  →  去資料庫撈資料  →  顯示表格和圖表
```

例如你問：「台北市士林區 2026 年 1 月有多少安置個案？」

AI 會自動翻譯成資料庫聽得懂的語言（SQL），去資料庫幫你查，然後把結果用漂亮的表格和圖表顯示出來。

**整個系統有三個核心元件：**

| 元件 | 白話 | 軟體 |
|------|------|------|
| AI 大腦 | 幫你把中文翻成 SQL | Ollama + Llama/Phi 模型 |
| 翻譯引擎 | 讓 AI 學會你的資料長怎樣 | Vanna.ai |
| 使用者介面 | 你操作的網頁畫面 | Streamlit |

---

## 2. 確認你手上有什麼

開始之前，確認以下東西都有：

### 硬體

- [ ] 一台電腦（以下二擇一）：
  - **Mac Mini M4 16GB**（開發/測試用）→ 用 `d:\text2sql-m4` 的程式碼
  - **GPU 工作站**（正式使用）→ 用 `d:\text2sql` 的程式碼
- [ ] 網路連線（下載模型要用，之後可以離線運作）

### 資訊

- [ ] SQL Server 的連線資訊（跟 IT 要）：
  - 伺服器位址（IP 或網域名稱）
  - 連接埠（通常是 1433）
  - 資料庫名稱
  - 帳號（要 Read-Only 的就好）
  - 密碼
- [ ] 至少知道幾張資料表的名稱和用途

### 人

- [ ] 至少一位懂 SQL 的 Data Scientist（寫訓練範例用）
- [ ] 至少一位了解業務的督導或社工（提供查詢需求）

---

## 3. 安裝基礎工具

### 步驟 3.1：安裝 Python

Python 是這個系統用的程式語言。

**Windows：**
1. 到 https://www.python.org/downloads/ 下載 Python 3.11 或更新版本
2. 安裝時**務必勾選**「Add Python to PATH」
3. 安裝完打開 PowerShell，輸入 `python --version`，應該要看到版本號碼

**macOS：**
```bash
# 先安裝 Homebrew（如果還沒有的話）
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 安裝 Python
brew install python@3.11
```

### 步驟 3.2：安裝 Ollama

Ollama 是讓 AI 模型在你電腦上跑的軟體。

**Windows：**
1. 到 https://ollama.com/download 下載 Windows 版安裝檔
2. 執行安裝程式，一路下一步
3. 安裝完會自動在背景啟動

**macOS：**
```bash
brew install ollama
```

### 步驟 3.3：安裝 SQL Server ODBC Driver

這是讓 Python 能連上 SQL Server 的橋樑。

**Windows：**
1. 到 https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server 下載
2. 選「ODBC Driver 17 for SQL Server」
3. 安裝，一路下一步

**macOS：**
```bash
brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release
brew update
HOMEBREW_ACCEPT_EULA=Y brew install msodbcsql18
```

### 步驟 3.4：安裝 Git（如果還沒有的話）

**Windows：**
到 https://git-scm.com/download/win 下載安裝

**macOS：**
```bash
# macOS 通常已經內建，驗證一下
git --version
```

---

## 4. 下載 AI 模型

這一步會下載 AI 模型到你的電腦。模型很大，需要一些時間。

### 步驟 4.1：確認 Ollama 在運行

打開終端機（Windows 用 PowerShell，Mac 用 Terminal），輸入：

```bash
ollama list
```

如果看到一個空的表格或模型列表，代表 Ollama 有在跑。
如果出現錯誤，執行 `ollama serve` 手動啟動它。

### 步驟 4.2：下載模型

**Mac Mini M4 16GB：**
```bash
# 下載快速模型（約 5GB，5-15 分鐘）
ollama pull llama3.1:8b

# 下載主力模型（約 9GB，10-25 分鐘）
ollama pull phi4:14b
```

**GPU 工作站：**
```bash
# 下載快速模型（約 5GB）
ollama pull llama3.1:8b

# 下載主力模型（約 40GB，需較長時間）
ollama pull llama3.1:70b
```

### 步驟 4.3：驗證

```bash
ollama list
```

應該要看到你剛剛下載的模型。可以快速測試一下：

```bash
ollama run llama3.1:8b "用一句話說你好"
```

如果 AI 有回應中文，就代表成功了！按 Ctrl+D 或輸入 `/bye` 退出。

---

## 5. 設定專案

### 步驟 5.1：打開專案資料夾

```bash
# Windows（GPU 版本）
cd d:\text2sql

# 或 Mac Mini M4 版本
cd d:\text2sql-m4
```

### 步驟 5.2：建立 Python 虛擬環境

虛擬環境就像一個「房間」，把這個專案用到的套件跟其他專案隔開。

**Windows：**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

> 如果出現權限錯誤，先執行：
> `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`

**macOS：**
```bash
python3 -m venv venv
source venv/bin/activate
```

成功後，你的終端機提示符前面會出現 `(venv)` 字樣。

### 步驟 5.3：安裝套件

```bash
pip install -r requirements.txt
```

這會自動安裝所有需要的 Python 套件。可能需要 3-5 分鐘。

如果中間有紅字錯誤，最常見的原因是：
- ODBC Driver 沒裝好 → 回步驟 3.3
- 網路問題 → 確認網路連線，重試一次

### 步驟 5.4：建立環境設定檔

**Windows：**
```powershell
copy .env.example .env
```

**macOS：**
```bash
cp .env.example .env
```

---

## 6. 連上資料庫

### 步驟 6.1：編輯 .env 設定檔

用任何文字編輯器打開 `.env` 檔案（例如記事本、VS Code）。

找到以下這段，把 `your_password_here` 等地方改成真正的連線資訊：

```
DB_HOST=10.0.1.100          ← 改成 SQL Server 的 IP
DB_PORT=1433                ← 通常不用改
DB_NAME=social_welfare_dw   ← 改成你的資料庫名稱
DB_USER=readonly_user       ← 改成你的帳號
DB_PASSWORD=your_password_here  ← 改成你的密碼
```

> **重要**：`.env` 檔案包含密碼，**絕對不要**上傳到 Git 或分享給別人。
> 我們的 `.gitignore` 已經設定好會忽略它了。

### 步驟 6.2：測試連線

```bash
python -c "
from config.database import get_db_manager
db = get_db_manager()
if db.test_connection():
    print('連線成功！')
else:
    print('連線失敗，請檢查 .env 設定')
"
```

如果看到「連線成功！」就可以繼續了。

**連線失敗怎麼辦？**
- 確認 SQL Server 的 IP 和 Port 正確
- 確認帳號密碼正確
- 確認你的電腦可以連到 SQL Server（防火牆問題）
- 確認 ODBC Driver 有安裝好

---

## 7. 教 AI 認識你的資料

這是**最重要的一步**。AI 不會自動知道你的資料表長什麼樣子，你需要「教」它。

教的方式有三種，建議全部都做：

### 步驟 7.1：自動學習資料表結構

這會讓 AI 自動去看資料庫裡有哪些表、每張表有哪些欄位：

```bash
python scripts/train_vanna.py --auto-schema
```

你會看到類似這樣的輸出：
```
找到 150 張表
  ✅ dbo.兒少安置紀錄
  ✅ dbo.脆弱家庭個案
  ✅ dbo.身障個案基本資料
  ...
Schema 訓練完成: 成功 148, 失敗 2
```

### 步驟 7.2：餵入 Q&A 範例（關鍵步驟！）

這是提升準確度最有效的方式。你需要準備「問題 → 正確 SQL」的配對。

我們已經有一些範例在 `src/training/sample_queries/examples.yaml`，但你需要根據實際的資料表結構去修改它。

**怎麼改：**

1. 打開 `src/training/sample_queries/examples.yaml`
2. 把裡面的表名和欄位名改成你的資料庫裡真正的名稱
3. 跟懂 SQL 的 Data Scientist 一起確認每個 SQL 是正確的

然後訓練：

```bash
python scripts/train_vanna.py --examples src/training/sample_queries/examples.yaml
```

> **Pro Tip**：範例越多越準確。POC 階段目標至少 30 組，50 組更好。

### 步驟 7.3：餵入業務文件（選擇性）

如果有 Data Dictionary 或代碼對照表等文件（.md 或 .txt 格式），也可以讓 AI 學：

```bash
# 假設你把文件放在 docs/data_dictionary/ 目錄下
python scripts/train_vanna.py --docs docs/data_dictionary/
```

### 步驟 7.4：確認訓練結果

```bash
python scripts/train_vanna.py --list
```

這會列出目前 AI 學到的所有東西。

---

## 8. 啟動系統

經過以上步驟，你已經準備好了。啟動系統只需要一行指令：

```bash
streamlit run app/streamlit_app.py
```

你會看到類似這樣的訊息：

```
  You can now view your Streamlit app in your browser.

  Local URL: http://localhost:8501
  Network URL: http://192.168.1.100:8501
```

**打開瀏覽器**，輸入 `http://localhost:8501`，就會看到查詢介面了！

> 如果想讓同一個區域網路內的其他電腦也能使用，用 Network URL 那個網址。

### 怎麼停止系統？

在終端機按 `Ctrl + C` 就會停止。

### 怎麼重新啟動？

再執行一次 `streamlit run app/streamlit_app.py`。
記得先確認 Ollama 有在跑（`ollama list`）。

---

## 9. 開始查詢

### 基本用法

1. 在輸入框打中文問題
2. 按「查詢」按鈕
3. 等 AI 生成 SQL 並執行（M4 約 5-15 秒，GPU 約 2-6 秒）
4. 查看結果表格和圖表

### 試試這些問題

```
目前安置中的兒少總共有多少人？
```

```
2026年1月台北市士林區的社福中心入住個案類型有哪幾類？
```

```
新北市板橋區老人照顧機構的入住案例數跟出院案例數
```

```
過去12個月每月新開案的脆弱家庭個案數量趨勢
```

### 查詢技巧

- **越具體越好**：「台北市士林區 2026 年 1 月的安置個案數」比「有多少個案」好
- **指定時間**：AI 不知道你想看哪個時間範圍，記得說
- **指定地區**：如果想看特定縣市或行政區，明確寫出來
- **一次問一件事**：不要在一個問題裡問太多東西

### 結果不對怎麼辦？

1. 點「查看生成的 SQL」看 AI 寫了什麼
2. 按「不正確」回饋按鈕（讓我們知道要改進）
3. 試著換個問法重新問
4. 如果經常錯，跟 Data Scientist 說，補充訓練範例

---

## 10. 常見問題

### Q: 啟動時出現「ModuleNotFoundError」
**A:** 你可能沒有啟動虛擬環境。先執行：
- Windows: `.\venv\Scripts\Activate.ps1`
- macOS: `source venv/bin/activate`

### Q: 出現「連線逾時」或「SQL Server 連線失敗」
**A:** 檢查：
1. `.env` 裡的連線資訊是否正確
2. 你的電腦是否能 ping 到 SQL Server
3. 防火牆是否有擋 1433 port

### Q: AI 回答很慢（超過 30 秒）
**A:**
- M4 16GB：14B 模型本來就需要 10-15 秒，正常
- 如果第一次查詢特別慢（30 秒+），那是 Ollama 在載入模型，之後會快很多
- 試試用快速模型：把 `.env` 裡的 `OLLAMA_MODEL_PRIMARY` 改成 `llama3.1:8b`

### Q: AI 生成的 SQL 完全不對
**A:** 大部分情況是因為 AI 不認識你的表結構。解法：
1. 確認有跑過 `train_vanna.py --auto-schema`
2. 增加更多 Q&A 訓練範例
3. 在 `examples.yaml` 中加入跟這個查詢類似的範例

### Q: 可以匯出結果嗎？
**A:** 可以！查詢結果下方有「匯出 CSV」和「匯出 Excel」按鈕。

### Q: 多人同時用會怎樣？
**A:**
- M4 16GB：建議 1-2 人同時使用，多了會變慢
- GPU 工作站：可以支援 5-10 人同時使用

### Q: 資料會外傳嗎？
**A:** 不會。AI 模型完全在你的電腦上運行，查詢內容不會傳到任何外部伺服器。

### Q: 我改了資料庫裡的表結構，AI 怎麼更新？
**A:** 重新跑一次訓練：
```bash
python scripts/train_vanna.py --reset    # 先清掉舊的
python scripts/train_vanna.py --auto-schema  # 重新學
python scripts/train_vanna.py --examples src/training/sample_queries/examples.yaml
```

---

## 每日操作流程（正式使用後）

```
早上開機
  │
  ├── 1. 確認 Ollama 有在跑（通常會自動啟動）
  │       ollama list
  │
  ├── 2. 啟動查詢系統
  │       cd d:\text2sql
  │       .\venv\Scripts\Activate.ps1
  │       streamlit run app/streamlit_app.py
  │
  ├── 3. 打開瀏覽器 http://localhost:8501
  │
  └── 4. 開始查詢！

下班關機
  │
  └── 在終端機按 Ctrl+C 停止系統
      （Ollama 會自己停）
```

---

## 需要幫助？

- **技術問題**：找 Data Scientist
- **查詢需求**：先自己試，不行的話跟 DS 說，他們會補訓練範例
- **系統壞了**：重新啟動通常能解決 80% 的問題

```
萬能重啟大法：
1. 關掉 Streamlit（Ctrl+C）
2. 關掉 Ollama（關閉視窗或 Ctrl+C）
3. 重新啟動 Ollama（ollama serve）
4. 重新啟動 Streamlit（streamlit run app/streamlit_app.py）
```
