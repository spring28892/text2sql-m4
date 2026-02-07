# Q&A 訓練範例模板

## 使用說明

本模板用於收集和整理 Text-to-SQL 的訓練範例。
每組範例包含一個自然語言問題和對應的正確 SQL 查詢。
這些範例將被餵入 Vanna.ai 的 RAG 系統，是提升準確度的**最關鍵因素**。

### 收集原則
1. 從督導的日常工作中收集**真實的查詢需求**
2. 涵蓋**不同複雜度**：簡單查詢、聚合統計、跨系統串聯
3. 涵蓋**不同系統**：兒少安置、脆弱家庭、身障服務等
4. 包含**常見變化型**：同類問題的不同問法
5. 目標數量：POC 階段至少 **30-50 組**

---

## 範例格式

### 範例 1：簡單查詢（單表、單條件）

```yaml
- id: Q001
  category: 簡單查詢
  system: 兒少安置管理
  question: "目前安置中的兒少總共有多少人？"
  sql: |
    SELECT COUNT(*) AS 安置中人數
    FROM 兒少安置紀錄
    WHERE 離院日期 IS NULL
  difficulty: easy
  notes: "離院日期為 NULL 表示尚未離院，即仍在安置中"
```

### 範例 2：篩選查詢（單表、多條件）

```yaml
- id: Q002
  category: 篩選查詢
  system: 兒少安置管理
  question: "2026年1月台北市士林區的社福中心入住個案類型總共有哪幾類？"
  sql: |
    SELECT DISTINCT 安置類型, COUNT(*) AS 個案數
    FROM 兒少安置紀錄
    WHERE 縣市 = N'台北市'
      AND 區域 = N'士林區'
      AND 入住日期 >= '2026-01-01'
      AND 入住日期 < '2026-02-01'
    GROUP BY 安置類型
    ORDER BY 個案數 DESC
  difficulty: easy
  notes: "使用 N'' 前綴處理中文字串; 日期用範圍查詢避免格式問題"
```

### 範例 3：聚合統計（單表、GROUP BY）

```yaml
- id: Q003
  category: 聚合統計
  system: 兒少安置管理
  question: "新北市板橋區老人照顧機構的入住案例數跟出院案例數各是多少？"
  sql: |
    SELECT
      COUNT(CASE WHEN 入住日期 IS NOT NULL THEN 1 END) AS 入住案例數,
      COUNT(CASE WHEN 離院日期 IS NOT NULL THEN 1 END) AS 出院案例數
    FROM 機構安置紀錄
    WHERE 縣市 = N'新北市'
      AND 區域 = N'板橋區'
      AND 機構類型 = N'老人照顧機構'
  difficulty: medium
  notes: "使用 CASE WHEN 在同一查詢中計算不同條件的計數"
```

### 範例 4：跨系統查詢（多表 JOIN）

```yaml
- id: Q004
  category: 跨系統查詢
  system: 跨系統
  question: "特定 hashed_id 為 'abc123' 的個案，總共接受多少不同系統提供的服務或金援？"
  sql: |
    SELECT
      系統來源,
      服務類型,
      COUNT(*) AS 服務次數,
      COALESCE(SUM(補助金額), 0) AS 總金額
    FROM (
      SELECT N'兒少安置' AS 系統來源, 安置類型 AS 服務類型, NULL AS 補助金額
      FROM 兒少安置紀錄
      WHERE hashed_id = 'abc123'

      UNION ALL

      SELECT N'脆弱家庭' AS 系統來源, 服務項目 AS 服務類型, 補助金額
      FROM 脆弱家庭服務紀錄
      WHERE hashed_id = 'abc123'

      UNION ALL

      SELECT N'身障服務' AS 系統來源, 服務項目 AS 服務類型, 補助金額
      FROM 身障服務紀錄
      WHERE hashed_id = 'abc123'
    ) AS combined
    GROUP BY 系統來源, 服務類型
    ORDER BY 系統來源, 服務次數 DESC
  difficulty: hard
  notes: "跨系統查詢的關鍵範例。使用 UNION ALL 合併不同系統的資料。"
```

### 範例 5：時間趨勢分析

```yaml
- id: Q005
  category: 時間趨勢
  system: 脆弱家庭個案管理
  question: "過去12個月，每個月新開案的脆弱家庭個案數量趨勢？"
  sql: |
    SELECT
      FORMAT(開案日期, 'yyyy-MM') AS 月份,
      COUNT(*) AS 新開案數
    FROM 脆弱家庭個案
    WHERE 開案日期 >= DATEADD(MONTH, -12, GETDATE())
    GROUP BY FORMAT(開案日期, 'yyyy-MM')
    ORDER BY 月份
  difficulty: medium
  notes: "使用 FORMAT 將日期格式化為年月; DATEADD 計算相對日期"
```

### 範例 6：排名查詢

```yaml
- id: Q006
  category: 排名統計
  system: 身心障礙個案管理
  question: "哪個縣市的身心障礙個案數量最多？列出前10名"
  sql: |
    SELECT TOP 10
      縣市,
      COUNT(*) AS 個案數
    FROM 身障個案基本資料
    GROUP BY 縣市
    ORDER BY 個案數 DESC
  difficulty: easy
  notes: "SQL Server 使用 TOP N 而非 LIMIT"
```

---

## Q&A 收集工作表

請依照以下格式收集實際需求：

| ID | 類別 | 系統 | 自然語言問題 | SQL 查詢 | 難度 | 備註 |
|----|------|------|-------------|---------|------|------|
| Q001 | 簡單查詢 | 兒少安置 | | | easy | |
| Q002 | 篩選查詢 | 兒少安置 | | | easy | |
| Q003 | 聚合統計 | 脆弱家庭 | | | medium | |
| Q004 | 跨系統 | 多系統 | | | hard | |
| ... | | | | | | |

### 難度定義
- **easy**：單表查詢、簡單 WHERE 條件、基本 COUNT/SUM
- **medium**：GROUP BY 聚合、多條件篩選、日期運算、CASE WHEN
- **hard**：跨系統 JOIN/UNION、子查詢、窗口函數、複雜邏輯

### 類別建議
- 簡單查詢：直接查詢特定記錄
- 篩選查詢：帶條件的查詢
- 聚合統計：COUNT、SUM、AVG 等
- 跨系統查詢：需要串聯多個系統
- 時間趨勢：月度/年度趨勢
- 排名統計：TOP N、排序
- 比較分析：不同區域/時間的比較
- 個案追蹤：特定個案的完整服務歷程
