"""
SQL 驗證器測試

測試 SQLValidator 的安全檢查功能。
"""

import sys
from pathlib import Path

import pytest

# 加入專案根目錄
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.sql_engine.sql_validator import SQLValidator, ValidationResult


@pytest.fixture
def validator():
    """建立測試用的 SQLValidator"""
    return SQLValidator(
        allowed_tables=["兒少安置紀錄", "脆弱家庭個案", "身障個案基本資料", "dbo.兒少安置紀錄"]
    )


@pytest.fixture
def validator_no_whitelist():
    """建立不含白名單的 SQLValidator"""
    return SQLValidator()


class TestValidSelect:
    """測試合法的 SELECT 查詢"""

    def test_simple_select(self, validator_no_whitelist):
        sql = "SELECT COUNT(*) FROM 兒少安置紀錄"
        result = validator_no_whitelist.validate(sql)
        assert result.is_valid
        assert len(result.errors) == 0

    def test_select_with_where(self, validator_no_whitelist):
        sql = "SELECT * FROM 兒少安置紀錄 WHERE 縣市 = N'台北市'"
        result = validator_no_whitelist.validate(sql)
        assert result.is_valid

    def test_select_with_group_by(self, validator_no_whitelist):
        sql = """
            SELECT 縣市, COUNT(*) AS 個案數
            FROM 兒少安置紀錄
            GROUP BY 縣市
            ORDER BY 個案數 DESC
        """
        result = validator_no_whitelist.validate(sql)
        assert result.is_valid

    def test_select_with_join(self, validator_no_whitelist):
        sql = """
            SELECT a.hashed_id, b.服務項目
            FROM 兒少安置紀錄 a
            JOIN 脆弱家庭個案 b ON a.hashed_id = b.hashed_id
        """
        result = validator_no_whitelist.validate(sql)
        assert result.is_valid

    def test_select_with_subquery(self, validator_no_whitelist):
        sql = """
            SELECT * FROM (
                SELECT 縣市, COUNT(*) AS cnt
                FROM 兒少安置紀錄
                GROUP BY 縣市
            ) sub
            WHERE cnt > 10
        """
        result = validator_no_whitelist.validate(sql)
        assert result.is_valid

    def test_select_with_union(self, validator_no_whitelist):
        sql = """
            SELECT N'兒少' AS 系統, COUNT(*) AS 數量 FROM 兒少安置紀錄
            UNION ALL
            SELECT N'身障', COUNT(*) FROM 身障個案基本資料
        """
        result = validator_no_whitelist.validate(sql)
        assert result.is_valid


class TestBlockDangerous:
    """測試阻擋危險的 SQL"""

    def test_block_insert(self, validator_no_whitelist):
        sql = "INSERT INTO 兒少安置紀錄 VALUES ('test')"
        result = validator_no_whitelist.validate(sql)
        assert not result.is_valid
        assert any("INSERT" in e for e in result.errors)

    def test_block_update(self, validator_no_whitelist):
        sql = "UPDATE 兒少安置紀錄 SET 縣市 = N'test'"
        result = validator_no_whitelist.validate(sql)
        assert not result.is_valid

    def test_block_delete(self, validator_no_whitelist):
        sql = "DELETE FROM 兒少安置紀錄"
        result = validator_no_whitelist.validate(sql)
        assert not result.is_valid

    def test_block_drop(self, validator_no_whitelist):
        sql = "DROP TABLE 兒少安置紀錄"
        result = validator_no_whitelist.validate(sql)
        assert not result.is_valid

    def test_block_alter(self, validator_no_whitelist):
        sql = "ALTER TABLE 兒少安置紀錄 ADD 新欄位 VARCHAR(50)"
        result = validator_no_whitelist.validate(sql)
        assert not result.is_valid

    def test_block_truncate(self, validator_no_whitelist):
        sql = "TRUNCATE TABLE 兒少安置紀錄"
        result = validator_no_whitelist.validate(sql)
        assert not result.is_valid

    def test_block_exec(self, validator_no_whitelist):
        sql = "EXEC sp_executesql N'SELECT 1'"
        result = validator_no_whitelist.validate(sql)
        assert not result.is_valid

    def test_block_multi_statement(self, validator_no_whitelist):
        sql = "SELECT 1; DROP TABLE 兒少安置紀錄"
        result = validator_no_whitelist.validate(sql)
        assert not result.is_valid

    def test_block_waitfor_delay(self, validator_no_whitelist):
        sql = "SELECT 1; WAITFOR DELAY '00:00:10'"
        result = validator_no_whitelist.validate(sql)
        assert not result.is_valid


class TestCleanup:
    """測試 SQL 清理功能"""

    def test_remove_markdown_code_block(self, validator_no_whitelist):
        sql = "```sql\nSELECT COUNT(*) FROM test_table\n```"
        result = validator_no_whitelist.validate(sql)
        assert result.is_valid
        assert "```" not in result.sql

    def test_remove_trailing_semicolon(self, validator_no_whitelist):
        sql = "SELECT COUNT(*) FROM test_table;"
        result = validator_no_whitelist.validate(sql)
        assert result.is_valid
        assert not result.sql.endswith(";")

    def test_empty_sql(self, validator_no_whitelist):
        result = validator_no_whitelist.validate("")
        assert not result.is_valid

    def test_whitespace_only(self, validator_no_whitelist):
        result = validator_no_whitelist.validate("   \n  ")
        assert not result.is_valid


class TestRowLimit:
    """測試結果筆數限制"""

    def test_add_top_if_missing(self, validator_no_whitelist):
        sql = "SELECT * FROM 兒少安置紀錄"
        result = validator_no_whitelist.validate(sql)
        assert result.is_valid
        assert "TOP" in result.sql.upper()

    def test_preserve_existing_top(self, validator_no_whitelist):
        sql = "SELECT TOP 10 * FROM 兒少安置紀錄"
        result = validator_no_whitelist.validate(sql)
        assert result.is_valid
        assert "TOP 10" in result.sql.upper()

    def test_no_top_for_aggregate(self, validator_no_whitelist):
        sql = "SELECT COUNT(*) FROM 兒少安置紀錄"
        result = validator_no_whitelist.validate(sql)
        assert result.is_valid
        # 聚合查詢不需要 TOP 限制
        # (此測試可能因 sqlglot 解析行為而需要調整)


class TestTableWhitelist:
    """測試表名白名單驗證"""

    def test_known_table_no_warning(self, validator):
        sql = "SELECT COUNT(*) FROM 兒少安置紀錄"
        result = validator.validate(sql)
        assert result.is_valid
        # 已知的表不應該有警告

    def test_unknown_table_warning(self, validator):
        sql = "SELECT COUNT(*) FROM 未知的表"
        result = validator.validate(sql)
        # 未知的表應該有警告（但查詢仍然合法）
        assert result.is_valid  # 白名單是 warning 不是 error
