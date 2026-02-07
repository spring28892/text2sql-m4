"""
日誌系統

使用 Loguru 提供結構化日誌，支援：
- 檔案日誌（自動旋轉）
- 查詢日誌（記錄所有 Text-to-SQL 的查詢歷程）
"""

import sys
from pathlib import Path

from loguru import logger

from config.settings import get_settings


def setup_logger():
    """設定全域日誌系統"""
    settings = get_settings().log

    # 確保日誌目錄存在
    log_dir = Path(settings.dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    # 移除預設的 handler
    logger.remove()

    # 加入標準輸出（開發用）
    logger.add(
        sys.stderr,
        level=settings.level,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        colorize=True,
    )

    # 一般日誌檔（自動旋轉）
    logger.add(
        log_dir / "app_{time:YYYY-MM-DD}.log",
        level=settings.level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        rotation="00:00",  # 每天午夜旋轉
        retention="30 days",
        encoding="utf-8",
    )

    # 查詢專用日誌（記錄所有 Text-to-SQL 查詢）
    logger.add(
        log_dir / "queries_{time:YYYY-MM-DD}.log",
        level="INFO",
        format="{time:YYYY-MM-DD HH:mm:ss} | {message}",
        rotation="00:00",
        retention="90 days",
        encoding="utf-8",
        filter=lambda record: "query_log" in record["extra"],
    )

    logger.info("日誌系統已初始化")


def log_query(
    question: str,
    sql: str,
    success: bool,
    row_count: int = 0,
    duration_ms: float = 0,
    error: str = None,
    user: str = "anonymous",
):
    """
    記錄查詢日誌

    Parameters
    ----------
    question : str
        使用者問題
    sql : str
        生成的 SQL
    success : bool
        是否成功
    row_count : int
        結果筆數
    duration_ms : float
        耗時（毫秒）
    error : str
        錯誤訊息
    user : str
        使用者
    """
    log_entry = {
        "user": user,
        "question": question,
        "sql": sql,
        "success": success,
        "row_count": row_count,
        "duration_ms": round(duration_ms, 2),
        "error": error,
    }

    logger.bind(query_log=True).info(str(log_entry))
