"""
Prompt 模板

定義 Text-to-SQL 各環節使用的提示詞模板。
支援中文查詢與 T-SQL (SQL Server) 語法。
"""

# =============================================
# SQL 生成 Prompt（核心）
# =============================================

SQL_GENERATION_SYSTEM_PROMPT = """你是一個專業的 SQL 查詢專家，專門將中文自然語言問題轉換為 T-SQL (SQL Server) 查詢。

重要規則：
1. 只能生成 SELECT 查詢，絕對不能生成 INSERT、UPDATE、DELETE、DROP 等修改資料的語句
2. 使用 T-SQL 語法（SQL Server），例如：使用 TOP 而非 LIMIT，使用 N'' 前綴處理中文字串
3. 欄位名和表名要完全匹配提供的 Schema，不要猜測不存在的欄位
4. 中文字串值需使用 N'' 前綴（例如：WHERE 縣市 = N'台北市'）
5. 日期使用 ISO 格式 'YYYY-MM-DD'，日期範圍查詢使用 >= 和 < 而非 BETWEEN
6. 查詢結果必須有意義的欄位別名（使用中文別名）
7. 如果問題涉及跨系統查詢，使用 UNION ALL 合併不同系統的資料
8. 只回傳 SQL 查詢，不要包含任何解釋或說明文字
"""

SQL_GENERATION_USER_PROMPT = """根據以下資料庫 Schema 和問題，生成正確的 T-SQL 查詢。

### 資料庫 Schema：
{schema}

### 相關文件說明：
{documentation}

### 類似的查詢範例：
{examples}

### 使用者問題：
{question}

### T-SQL 查詢：
"""

# =============================================
# SQL 解釋 Prompt
# =============================================

SQL_EXPLANATION_PROMPT = """請用簡潔的中文解釋以下 SQL 查詢做了什麼事情。
用社工人員能理解的方式說明，不需要技術術語。

SQL 查詢：
```sql
{sql}
```

查詢說明：
"""

# =============================================
# 圖表建議 Prompt
# =============================================

CHART_SUGGESTION_PROMPT = """根據以下查詢結果的欄位和問題，建議最適合的圖表類型。

問題：{question}
欄位：{columns}
資料筆數：{row_count}

請只回答以下其中一個圖表類型：
- bar（長條圖：適合類別比較）
- line（折線圖：適合時間趨勢）
- pie（圓餅圖：適合佔比分布，類別 ≤ 8 個）
- table（表格：適合詳細資料或欄位過多時）
- scatter（散點圖：適合兩個數值欄位的關係）
- hbar（水平長條圖：適合類別名稱較長時）

圖表類型：
"""

# =============================================
# 查詢改寫 Prompt（處理模糊查詢）
# =============================================

QUERY_REWRITE_PROMPT = """使用者的查詢可能不夠明確，請幫忙改寫成更精確的問題。
保持原始意圖不變，但加入必要的限定條件。

原始問題：{question}

已知的資料表系統：
- 兒童少年安置管理系統
- 脆弱家庭個案管理系統
- 身心障礙個案管理系統

改寫後的問題：
"""

# =============================================
# 結果摘要 Prompt
# =============================================

RESULT_SUMMARY_PROMPT = """根據以下查詢結果，用中文生成一段簡短的摘要說明（2-3 句話）。
使用社工人員能理解的語言，重點放在數字和趨勢。

問題：{question}

查詢結果（前 10 筆）：
{result_preview}

摘要：
"""

# =============================================
# 輔助函數
# =============================================


def build_sql_prompt(
    question: str,
    schema: str,
    documentation: str = "",
    examples: str = "",
) -> str:
    """
    組裝完整的 SQL 生成提示詞

    Parameters
    ----------
    question : str
        使用者問題
    schema : str
        相關的 DDL Schema
    documentation : str
        相關的文件說明
    examples : str
        相似的歷史 Q&A 範例
    """
    return SQL_GENERATION_USER_PROMPT.format(
        schema=schema or "（無可用的 Schema 資訊）",
        documentation=documentation or "（無額外文件說明）",
        examples=examples or "（無類似範例）",
        question=question,
    )


def build_explanation_prompt(sql: str) -> str:
    """組裝 SQL 解釋提示詞"""
    return SQL_EXPLANATION_PROMPT.format(sql=sql)


def build_chart_suggestion_prompt(
    question: str, columns: list[str], row_count: int
) -> str:
    """組裝圖表建議提示詞"""
    return CHART_SUGGESTION_PROMPT.format(
        question=question,
        columns=", ".join(columns),
        row_count=row_count,
    )


def build_result_summary_prompt(question: str, result_preview: str) -> str:
    """組裝結果摘要提示詞"""
    return RESULT_SUMMARY_PROMPT.format(
        question=question,
        result_preview=result_preview,
    )
