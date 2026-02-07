"""
資料庫連線管理模組

提供 SQL Server 的 Read-Only 連線管理。
"""

import pyodbc
from contextlib import contextmanager
from typing import Generator

import pandas as pd
from loguru import logger

from config.settings import get_settings


class DatabaseManager:
    """SQL Server 資料庫連線管理器"""

    def __init__(self):
        self.settings = get_settings().db
        self._connection: pyodbc.Connection | None = None

    @property
    def connection_string(self) -> str:
        return self.settings.connection_string

    def connect(self) -> pyodbc.Connection:
        """建立資料庫連線"""
        if self._connection is None or self._connection.closed:
            try:
                self._connection = pyodbc.connect(
                    self.connection_string,
                    timeout=get_settings().security.sql_timeout_seconds,
                    readonly=True,  # 強制 Read-Only
                )
                logger.info(
                    f"已連線至 SQL Server: {self.settings.host}/{self.settings.name}"
                )
            except pyodbc.Error as e:
                logger.error(f"SQL Server 連線失敗: {e}")
                raise
        return self._connection

    def disconnect(self):
        """關閉資料庫連線"""
        if self._connection and not self._connection.closed:
            self._connection.close()
            self._connection = None
            logger.info("SQL Server 連線已關閉")

    @contextmanager
    def get_connection(self) -> Generator[pyodbc.Connection, None, None]:
        """Context manager 取得資料庫連線"""
        conn = self.connect()
        try:
            yield conn
        finally:
            # 在 context manager 結束時不關閉連線（重複使用）
            # 如需要關閉，請呼叫 disconnect()
            pass

    def execute_query(self, sql: str, params: tuple = None) -> pd.DataFrame:
        """
        執行 SQL 查詢並回傳 DataFrame

        Parameters
        ----------
        sql : str
            SQL 查詢語句（僅允許 SELECT）
        params : tuple, optional
            查詢參數（參數化查詢）

        Returns
        -------
        pd.DataFrame
            查詢結果
        """
        max_rows = get_settings().security.max_query_rows
        timeout = get_settings().security.sql_timeout_seconds

        with self.get_connection() as conn:
            try:
                cursor = conn.cursor()
                cursor.timeout = timeout

                if params:
                    cursor.execute(sql, params)
                else:
                    cursor.execute(sql)

                # 取得欄位名稱
                columns = [desc[0] for desc in cursor.description]

                # 取得資料（限制最大筆數）
                rows = cursor.fetchmany(max_rows)

                df = pd.DataFrame.from_records(rows, columns=columns)

                logger.info(
                    f"查詢完成: {len(df)} 筆結果 "
                    f"(上限 {max_rows})"
                )

                return df

            except pyodbc.Error as e:
                logger.error(f"查詢執行失敗: {e}")
                raise

    def get_table_names(self) -> list[str]:
        """取得所有資料表名稱"""
        sql = """
            SELECT TABLE_SCHEMA + '.' + TABLE_NAME AS full_name
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_TYPE = 'BASE TABLE'
            ORDER BY TABLE_SCHEMA, TABLE_NAME
        """
        df = self.execute_query(sql)
        return df["full_name"].tolist()

    def get_table_schema(self, table_name: str) -> pd.DataFrame:
        """取得指定資料表的欄位結構"""
        # 拆分 schema.table 格式
        parts = table_name.split(".")
        if len(parts) == 2:
            schema, table = parts
        else:
            schema, table = "dbo", table_name

        sql = """
            SELECT
                COLUMN_NAME,
                DATA_TYPE,
                CHARACTER_MAXIMUM_LENGTH,
                IS_NULLABLE,
                COLUMN_DEFAULT
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = ?
              AND TABLE_NAME = ?
            ORDER BY ORDINAL_POSITION
        """
        return self.execute_query(sql, (schema, table))

    def get_table_ddl(self, table_name: str) -> str:
        """
        產生指定資料表的 CREATE TABLE DDL 語句
        用於 Vanna.ai 訓練
        """
        schema_df = self.get_table_schema(table_name)
        if schema_df.empty:
            return ""

        columns = []
        for _, row in schema_df.iterrows():
            col_name = row["COLUMN_NAME"]
            data_type = row["DATA_TYPE"].upper()
            max_len = row["CHARACTER_MAXIMUM_LENGTH"]
            nullable = row["IS_NULLABLE"]

            # 組裝欄位定義
            col_def = f"    {col_name} {data_type}"
            if max_len and pd.notna(max_len):
                col_def += f"({int(max_len)})"
            if nullable == "NO":
                col_def += " NOT NULL"

            columns.append(col_def)

        ddl = f"CREATE TABLE {table_name} (\n"
        ddl += ",\n".join(columns)
        ddl += "\n)"

        return ddl

    def test_connection(self) -> bool:
        """測試資料庫連線是否正常"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                result = cursor.fetchone()
                return result[0] == 1
        except Exception as e:
            logger.error(f"連線測試失敗: {e}")
            return False


# 全域資料庫管理器（單例模式）
_db_manager: DatabaseManager | None = None


def get_db_manager() -> DatabaseManager:
    """取得全域資料庫管理器"""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
    return _db_manager
