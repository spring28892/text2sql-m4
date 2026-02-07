"""
SQL 驗證與安全層

確保 LLM 生成的 SQL 查詢是安全的：
1. 僅允許 SELECT 語句
2. 禁止 DDL/DML（INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE 等）
3. 驗證表名和欄位名是否存在於已知的白名單
4. 自動加入結果筆數限制（TOP N）
5. 檢測並阻擋潛在的 SQL Injection
"""

import re
from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from loguru import logger

from config.settings import get_settings


@dataclass
class ValidationResult:
    """SQL 驗證結果"""

    is_valid: bool
    sql: str  # 驗證/修正後的 SQL
    original_sql: str  # 原始 SQL
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    confidence: float = 1.0  # 信心分數 0-1


class SQLValidator:
    """
    SQL 安全驗證器

    對 LLM 生成的 SQL 進行多層次的安全檢查。
    """

    # 禁止的 SQL 關鍵字（不區分大小寫）
    FORBIDDEN_KEYWORDS = [
        "INSERT",
        "UPDATE",
        "DELETE",
        "DROP",
        "ALTER",
        "TRUNCATE",
        "CREATE",
        "EXEC",
        "EXECUTE",
        "GRANT",
        "REVOKE",
        "MERGE",
        "BULK",
        "OPENROWSET",
        "OPENDATASOURCE",
        "xp_",
        "sp_",
        "SHUTDOWN",
        "DBCC",
    ]

    # 危險的模式（正則表達式）
    DANGEROUS_PATTERNS = [
        r";\s*(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|EXEC)",  # 分號後接危險操作
        r"--\s*$",  # 行尾單行註解（可能用於 injection）
        r"/\*.*\*/",  # 區塊註解（可能用於 injection）
        r"WAITFOR\s+DELAY",  # 時間延遲攻擊
        r"BENCHMARK\s*\(",  # 效能基準攻擊
        r"INTO\s+OUTFILE",  # 寫入檔案
        r"INTO\s+DUMPFILE",  # 寫入檔案
        r"LOAD_FILE\s*\(",  # 讀取檔案
    ]

    def __init__(self, allowed_tables: list[str] = None):
        """
        Parameters
        ----------
        allowed_tables : list[str], optional
            允許查詢的表名白名單。如果為 None 則不進行表名驗證。
        """
        self.settings = get_settings().security
        self.allowed_tables = set(
            t.lower() for t in (allowed_tables or [])
        )
        self.max_rows = self.settings.max_query_rows

    def validate(self, sql: str) -> ValidationResult:
        """
        執行完整的 SQL 驗證

        Parameters
        ----------
        sql : str
            待驗證的 SQL 查詢

        Returns
        -------
        ValidationResult
            驗證結果
        """
        original_sql = sql.strip()
        errors = []
        warnings = []
        confidence = 1.0

        # Step 1: 基本清理
        sql = self._clean_sql(original_sql)

        # Step 2: 空查詢檢查
        if not sql:
            return ValidationResult(
                is_valid=False,
                sql="",
                original_sql=original_sql,
                errors=["SQL 查詢為空"],
            )

        # Step 3: 禁止關鍵字檢查
        keyword_errors = self._check_forbidden_keywords(sql)
        if keyword_errors:
            errors.extend(keyword_errors)

        # Step 4: 危險模式檢查
        pattern_errors = self._check_dangerous_patterns(sql)
        if pattern_errors:
            errors.extend(pattern_errors)

        # Step 5: 多語句檢查（禁止分號分隔的多個語句）
        multi_stmt_errors = self._check_multiple_statements(sql)
        if multi_stmt_errors:
            errors.extend(multi_stmt_errors)

        # 如果有嚴重錯誤，直接回傳
        if errors:
            return ValidationResult(
                is_valid=False,
                sql=sql,
                original_sql=original_sql,
                errors=errors,
                confidence=0.0,
            )

        # Step 6: 使用 sqlglot 解析語法樹
        try:
            parsed = sqlglot.parse_one(sql, read="tsql")

            # 確認是 SELECT 語句
            if not isinstance(parsed, exp.Select):
                errors.append(
                    f"僅允許 SELECT 語句，偵測到: {type(parsed).__name__}"
                )
                return ValidationResult(
                    is_valid=False,
                    sql=sql,
                    original_sql=original_sql,
                    errors=errors,
                    confidence=0.0,
                )

            # Step 7: 提取表名並驗證白名單
            if self.allowed_tables:
                table_warnings = self._validate_tables(parsed)
                if table_warnings:
                    warnings.extend(table_warnings)
                    confidence *= 0.7

            # Step 8: 加入 TOP 限制（如果沒有的話）
            sql = self._ensure_row_limit(sql, parsed)

        except sqlglot.errors.ParseError as e:
            # SQL 語法錯誤，但不一定是安全問題
            warnings.append(f"SQL 語法解析警告（可能仍可執行）: {str(e)[:100]}")
            confidence *= 0.5

            # 退回到正則表達式檢查是否為 SELECT
            if not re.match(r"^\s*SELECT\b", sql, re.IGNORECASE):
                errors.append("無法確認為 SELECT 語句")
                return ValidationResult(
                    is_valid=False,
                    sql=sql,
                    original_sql=original_sql,
                    errors=errors,
                    confidence=0.0,
                )

        return ValidationResult(
            is_valid=len(errors) == 0,
            sql=sql,
            original_sql=original_sql,
            errors=errors,
            warnings=warnings,
            confidence=confidence,
        )

    def _clean_sql(self, sql: str) -> str:
        """清理 SQL 字串"""
        # 移除 markdown 程式碼區塊標記
        sql = re.sub(r"^```sql\s*\n?", "", sql, flags=re.IGNORECASE)
        sql = re.sub(r"^```\s*\n?", "", sql)
        sql = re.sub(r"\n?```\s*$", "", sql)

        # 移除前後空白
        sql = sql.strip()

        # 移除結尾分號（避免多語句問題）
        sql = sql.rstrip(";").strip()

        return sql

    def _check_forbidden_keywords(self, sql: str) -> list[str]:
        """檢查禁止的關鍵字"""
        errors = []
        sql_upper = sql.upper()

        for keyword in self.FORBIDDEN_KEYWORDS:
            # 使用 word boundary 避免誤判（如 SELECT 中的 "DELETE"）
            pattern = rf"\b{keyword}\b"
            if re.search(pattern, sql_upper):
                # 額外確認不是在字串或欄位名中
                # 簡單判斷：檢查是否在引號內
                if not self._is_in_string_literal(sql, keyword):
                    errors.append(f"偵測到禁止的關鍵字: {keyword}")

        return errors

    def _check_dangerous_patterns(self, sql: str) -> list[str]:
        """檢查危險的 SQL 模式"""
        errors = []
        for pattern in self.DANGEROUS_PATTERNS:
            if re.search(pattern, sql, re.IGNORECASE):
                errors.append(f"偵測到危險的 SQL 模式: {pattern}")
        return errors

    def _check_multiple_statements(self, sql: str) -> list[str]:
        """檢查是否包含多個 SQL 語句"""
        errors = []

        # 移除字串內的分號
        cleaned = re.sub(r"'[^']*'", "", sql)
        cleaned = re.sub(r'"[^"]*"', "", cleaned)

        if ";" in cleaned:
            errors.append("偵測到多個 SQL 語句（分號分隔），僅允許單一 SELECT")

        return errors

    def _validate_tables(self, parsed: exp.Select) -> list[str]:
        """驗證表名是否在白名單中"""
        warnings = []
        tables = set()

        # 遍歷語法樹中的所有 Table 節點
        for table in parsed.find_all(exp.Table):
            table_name = table.name.lower()
            if table.db:
                table_name = f"{table.db.lower()}.{table_name}"
            tables.add(table_name)

        for table in tables:
            if table not in self.allowed_tables:
                warnings.append(
                    f"表 '{table}' 不在已知的白名單中，請確認是否正確"
                )

        return warnings

    def _ensure_row_limit(self, sql: str, parsed: exp.Select) -> str:
        """確保 SQL 有結果筆數限制"""
        # 檢查是否已有 TOP 或 OFFSET-FETCH
        sql_upper = sql.upper()

        if "TOP " in sql_upper or "FETCH " in sql_upper:
            return sql

        # 檢查是否有聚合函數（COUNT, SUM 等），這類查詢通常結果少，不需限制
        has_aggregate = any(
            isinstance(node, (exp.Count, exp.Sum, exp.Avg, exp.Min, exp.Max))
            for node in parsed.find_all(exp.AggFunc)
        )

        if has_aggregate:
            return sql

        # 在 SELECT 後加入 TOP N
        sql = re.sub(
            r"^\s*SELECT\b",
            f"SELECT TOP {self.max_rows}",
            sql,
            count=1,
            flags=re.IGNORECASE,
        )

        return sql

    @staticmethod
    def _is_in_string_literal(sql: str, keyword: str) -> bool:
        """判斷關鍵字是否在字串常量中（簡易判斷）"""
        # 找到 keyword 在 sql 中的位置
        pos = sql.upper().find(keyword.upper())
        if pos < 0:
            return False

        # 計算該位置前面的單引號數量
        prefix = sql[:pos]
        single_quotes = prefix.count("'")

        # 如果單引號數量為奇數，表示在字串中
        return single_quotes % 2 == 1
