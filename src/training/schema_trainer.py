"""
Schema 訓練模組

提供從 SQL Server 自動擷取 Schema 並訓練 Vanna 的功能。
"""

import sys
from pathlib import Path

from loguru import logger

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class SchemaTrainer:
    """
    Schema 訓練器

    從 SQL Server 擷取表結構，並以結構化方式訓練 Vanna。
    """

    def __init__(self, db_manager, vanna_manager):
        """
        Parameters
        ----------
        db_manager : DatabaseManager
            資料庫管理器
        vanna_manager : VannaManager
            Vanna 管理器
        """
        self.db = db_manager
        self.vn = vanna_manager

    def train_all_schemas(self, table_filter: list[str] = None) -> dict:
        """
        訓練所有（或指定的）資料表 Schema

        Parameters
        ----------
        table_filter : list[str], optional
            僅訓練指定的表名清單。若為 None 則訓練所有表。

        Returns
        -------
        dict
            訓練結果統計
        """
        stats = {"total": 0, "success": 0, "failed": 0, "skipped": 0}

        # 取得表名清單
        all_tables = self.db.get_table_names()
        logger.info(f"資料庫共有 {len(all_tables)} 張表")

        if table_filter:
            tables = [t for t in all_tables if t in table_filter]
            stats["skipped"] = len(all_tables) - len(tables)
            logger.info(f"篩選後 {len(tables)} 張表需要訓練")
        else:
            tables = all_tables

        stats["total"] = len(tables)

        for table_name in tables:
            try:
                ddl = self.db.get_table_ddl(table_name)
                if ddl:
                    self.vn.train_ddl(ddl)
                    stats["success"] += 1
                    logger.info(f"  ✅ {table_name}")
                else:
                    stats["failed"] += 1
                    logger.warning(f"  ⚠️ {table_name}: DDL 為空")
            except Exception as e:
                stats["failed"] += 1
                logger.error(f"  ❌ {table_name}: {e}")

        logger.info(
            f"Schema 訓練完成: "
            f"成功 {stats['success']}, "
            f"失敗 {stats['failed']}, "
            f"跳過 {stats['skipped']}"
        )

        return stats

    def train_documentation_from_dict(self, data_dict: dict[str, str]) -> int:
        """
        從字典格式的 Data Dictionary 訓練文件

        Parameters
        ----------
        data_dict : dict[str, str]
            鍵: 表名或主題, 值: 文件內容

        Returns
        -------
        int
            成功訓練的文件數量
        """
        success_count = 0

        for topic, content in data_dict.items():
            try:
                self.vn.train_documentation(content)
                success_count += 1
                logger.info(f"  ✅ 文件: {topic}")
            except Exception as e:
                logger.error(f"  ❌ 文件 {topic}: {e}")

        return success_count

    def train_cross_system_documentation(self):
        """
        訓練跨系統關聯文件

        這是最重要的訓練步驟之一，讓 LLM 知道如何跨系統串聯資料。
        """
        cross_system_doc = """
        ## 跨系統資料串聯說明

        本資料倉儲包含多個社會福利系統的資料，各系統間可透過
        hashed_id 欄位進行跨系統串聯。hashed_id 是個案的去識別化
        唯一識別碼，在所有系統中一致。

        ### 可串聯的系統:
        1. 兒童少年安置管理系統 - 表中的 hashed_id 對應個案
        2. 脆弱家庭個案管理系統 - 表中的 hashed_id 對應個案
        3. 身心障礙個案管理系統 - 表中的 hashed_id 對應個案

        ### 跨系統查詢方法:
        使用 UNION ALL 合併各系統的查詢結果，並以 hashed_id 作為
        串聯條件。每個子查詢需標記系統來源（如 N'兒少安置'、
        N'脆弱家庭'、N'身障服務'）。

        ### 地理維度:
        所有系統均包含「縣市」和「區域」欄位，可用於地區篩選。
        縣市使用全名（如 N'台北市'、N'新北市'），區域包含行政區名。

        ### 日期維度:
        - 使用 T-SQL 日期函數：DATEADD, DATEDIFF, FORMAT, GETDATE
        - 日期格式: 'YYYY-MM-DD'
        - 中文字串需使用 N'' 前綴
        - 使用 TOP N 而非 LIMIT（SQL Server 語法）
        """

        self.vn.train_documentation(cross_system_doc)
        logger.info("跨系統關聯文件訓練完成")

    def generate_schema_summary(self) -> str:
        """
        生成 Schema 摘要（用於 Prompt 中的快速參考）
        """
        tables = self.db.get_table_names()
        summary_lines = ["## 資料庫表格一覽\n"]

        for table_name in tables:
            try:
                schema_df = self.db.get_table_schema(table_name)
                columns = schema_df["COLUMN_NAME"].tolist() if not schema_df.empty else []
                col_str = ", ".join(columns[:10])
                if len(columns) > 10:
                    col_str += f" ... 等共 {len(columns)} 欄"
                summary_lines.append(f"- **{table_name}**: {col_str}")
            except Exception:
                summary_lines.append(f"- **{table_name}**: (無法取得欄位)")

        return "\n".join(summary_lines)
