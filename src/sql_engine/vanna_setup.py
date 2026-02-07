"""
Vanna.ai 設定與整合模組（Mac Mini M4 版本）

整合 Vanna.ai Text-to-SQL 框架，支援：
- ChromaDB 向量資料庫（RAG 儲存）
- Ollama LLM 後端（Apple Silicon Metal 加速）
- Azure OpenAI 備用方案
- SQL Server 連線

M4 16GB 最佳化:
- 預設使用較小的 context window (4096 tokens)
- 圖表生成失敗時 gracefully fallback（節省推理資源）
"""

from pathlib import Path
from typing import Any

import pandas as pd
from loguru import logger

from vanna.chromadb import ChromaDB_VectorStore
from vanna.ollama import Ollama as VannaOllama

from config.settings import get_settings


class SocialWelfareVanna(ChromaDB_VectorStore, VannaOllama):
    """
    社工資料查詢 Vanna 實例（M4 版本）

    繼承 ChromaDB（向量儲存）+ Ollama（LLM 後端）。
    針對 M4 16GB 最佳化 context window 和生成參數。
    """

    def __init__(self, config=None):
        settings = get_settings()

        # ChromaDB 設定
        chroma_config = {
            "path": settings.chroma.persist_dir,
        }

        # Ollama 設定（M4 最佳化參數）
        ollama_config = {
            "model": settings.llm.ollama_model_primary,
            "ollama_host": settings.llm.ollama_base_url,
            # M4 16GB 記憶體有限，限制 context window
            "num_ctx": 4096,
            # 降低最大生成 token 數（SQL 通常不需要太長）
            "num_predict": 1024,
        }

        # 合併設定
        merged_config = {**chroma_config, **ollama_config}
        if config:
            merged_config.update(config)

        # 初始化父類別
        ChromaDB_VectorStore.__init__(self, config=merged_config)
        VannaOllama.__init__(self, config=merged_config)

        logger.info(
            f"Vanna 初始化完成 (M4 模式) - "
            f"LLM: {settings.llm.ollama_model_primary}, "
            f"ChromaDB: {settings.chroma.persist_dir}, "
            f"Context: 4096 tokens"
        )


class VannaManager:
    """
    Vanna 管理器

    負責 Vanna 實例的生命週期管理、訓練、查詢等操作。
    """

    def __init__(self):
        self.settings = get_settings()
        self._vn: SocialWelfareVanna | None = None

    @property
    def vn(self) -> SocialWelfareVanna:
        """取得 Vanna 實例（延遲初始化）"""
        if self._vn is None:
            self._init_vanna()
        return self._vn

    def _init_vanna(self):
        """初始化 Vanna 實例"""
        # 確保 ChromaDB 目錄存在
        chroma_dir = Path(self.settings.chroma.persist_dir)
        chroma_dir.mkdir(parents=True, exist_ok=True)

        self._vn = SocialWelfareVanna()

        # 設定 SQL Server 連線
        self._vn.connect_to_mssql(
            odbc_conn_str=self.settings.db.connection_string
        )

        logger.info("Vanna SQL Server 連線已建立")

    def train_ddl(self, ddl: str) -> str:
        """
        訓練 DDL（表結構）

        Parameters
        ----------
        ddl : str
            CREATE TABLE 語句

        Returns
        -------
        str
            訓練 ID
        """
        train_id = self.vn.train(ddl=ddl)
        logger.info(f"DDL 訓練完成: {train_id}")
        return train_id

    def train_documentation(self, documentation: str) -> str:
        """
        訓練文件說明（Data Dictionary、業務規則等）

        Parameters
        ----------
        documentation : str
            文件內容

        Returns
        -------
        str
            訓練 ID
        """
        train_id = self.vn.train(documentation=documentation)
        logger.info(f"文件訓練完成: {train_id}")
        return train_id

    def train_qa(self, question: str, sql: str) -> str:
        """
        訓練 Q&A 範例

        Parameters
        ----------
        question : str
            自然語言問題
        sql : str
            對應的正確 SQL

        Returns
        -------
        str
            訓練 ID
        """
        train_id = self.vn.train(question=question, sql=sql)
        logger.info(f"Q&A 訓練完成: {question[:50]}...")
        return train_id

    def ask(self, question: str, auto_train: bool = True) -> dict[str, Any]:
        """
        提問並取得 SQL 和結果

        Parameters
        ----------
        question : str
            自然語言問題
        auto_train : bool
            是否自動將成功的查詢加入訓練集

        Returns
        -------
        dict
            包含 sql, dataframe, figure 等
        """
        logger.info(f"使用者提問: {question}")

        # 生成 SQL
        sql = self.vn.generate_sql(question=question)
        logger.info(f"生成 SQL: {sql}")

        result = {
            "question": question,
            "sql": sql,
            "dataframe": None,
            "figure": None,
            "error": None,
        }

        if sql is None or sql.strip() == "":
            result["error"] = "無法生成 SQL 查詢"
            return result

        try:
            # 執行 SQL
            df = self.vn.run_sql(sql=sql)
            result["dataframe"] = df

            # 嘗試生成圖表
            try:
                if df is not None and not df.empty:
                    plotly_code = self.vn.generate_plotly_code(
                        question=question, sql=sql, df=df
                    )
                    if plotly_code:
                        fig = self.vn.get_plotly_figure(
                            plotly_code=plotly_code, df=df
                        )
                        result["figure"] = fig
            except Exception as e:
                logger.warning(f"圖表生成失敗（不影響查詢結果）: {e}")

            logger.info(
                f"查詢成功: {len(df) if df is not None else 0} 筆結果"
            )

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"SQL 執行失敗: {e}")

        return result

    def generate_sql_only(self, question: str) -> str | None:
        """
        僅生成 SQL，不執行

        Parameters
        ----------
        question : str
            自然語言問題

        Returns
        -------
        str | None
            生成的 SQL 查詢
        """
        return self.vn.generate_sql(question=question)

    def get_training_data(self) -> pd.DataFrame:
        """取得所有訓練資料"""
        return self.vn.get_training_data()

    def remove_training_data(self, train_id: str) -> bool:
        """移除指定訓練資料"""
        return self.vn.remove_training_data(id=train_id)

    def get_related_ddl(self, question: str) -> list[str]:
        """取得與問題相關的 DDL"""
        return self.vn.get_related_ddl(question=question)

    def get_similar_questions(self, question: str) -> list[str]:
        """取得相似的歷史問題"""
        return self.vn.get_similar_question_sql(question=question)


# 全域 Vanna 管理器（單例模式）
_vanna_manager: VannaManager | None = None


def get_vanna_manager() -> VannaManager:
    """取得全域 Vanna 管理器"""
    global _vanna_manager
    if _vanna_manager is None:
        _vanna_manager = VannaManager()
    return _vanna_manager
