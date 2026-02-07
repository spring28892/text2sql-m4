"""
Vanna.ai 訓練腳本

用法:
    # 從 YAML 範例檔訓練
    python scripts/train_vanna.py --examples src/training/sample_queries/examples.yaml

    # 從 SQL Server 自動擷取 Schema 訓練
    python scripts/train_vanna.py --auto-schema

    # 從 Data Dictionary 文件訓練
    python scripts/train_vanna.py --docs path/to/docs/

    # 完整訓練（Schema + 文件 + 範例）
    python scripts/train_vanna.py --auto-schema --docs path/to/docs/ --examples examples.yaml

    # 查看已訓練的資料
    python scripts/train_vanna.py --list

    # 重設訓練資料
    python scripts/train_vanna.py --reset
"""

import argparse
import sys
from pathlib import Path

# 加入專案根目錄
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import yaml
from loguru import logger

from config.settings import get_settings
from src.utils.logger import setup_logger


def load_yaml_examples(filepath: str) -> list[dict]:
    """載入 YAML 格式的訓練範例"""
    with open(filepath, "r", encoding="utf-8") as f:
        examples = yaml.safe_load(f)
    return examples or []


def train_from_examples(vn_manager, filepath: str):
    """從 YAML 範例檔案進行訓練"""
    logger.info(f"從範例檔案訓練: {filepath}")

    examples = load_yaml_examples(filepath)
    logger.info(f"共 {len(examples)} 組範例")

    success_count = 0
    error_count = 0

    for ex in examples:
        try:
            question = ex.get("question", "")
            sql = ex.get("sql", "")

            if not question or not sql:
                logger.warning(f"跳過不完整的範例: {ex.get('id', 'unknown')}")
                continue

            vn_manager.train_qa(question=question, sql=sql)
            success_count += 1
            logger.info(f"  ✅ [{ex.get('id', '?')}] {question[:50]}...")

        except Exception as e:
            error_count += 1
            logger.error(f"  ❌ [{ex.get('id', '?')}] 訓練失敗: {e}")

    logger.info(f"範例訓練完成: 成功 {success_count}, 失敗 {error_count}")


def train_from_auto_schema(vn_manager):
    """從 SQL Server 自動擷取 Schema 進行訓練"""
    logger.info("從 SQL Server 自動擷取 Schema...")

    from config.database import get_db_manager

    db = get_db_manager()

    # 取得所有表名
    tables = db.get_table_names()
    logger.info(f"找到 {len(tables)} 張表")

    success_count = 0
    for table_name in tables:
        try:
            ddl = db.get_table_ddl(table_name)
            if ddl:
                vn_manager.train_ddl(ddl)
                success_count += 1
                logger.info(f"  ✅ {table_name}")
        except Exception as e:
            logger.error(f"  ❌ {table_name}: {e}")

    logger.info(f"Schema 訓練完成: {success_count}/{len(tables)} 張表")


def train_from_docs(vn_manager, docs_dir: str):
    """從文件目錄進行訓練"""
    logger.info(f"從文件目錄訓練: {docs_dir}")

    docs_path = Path(docs_dir)
    if not docs_path.exists():
        logger.error(f"文件目錄不存在: {docs_dir}")
        return

    # 支援 .md 和 .txt 檔案
    doc_files = list(docs_path.glob("*.md")) + list(docs_path.glob("*.txt"))
    logger.info(f"找到 {len(doc_files)} 個文件")

    for doc_file in doc_files:
        try:
            content = doc_file.read_text(encoding="utf-8")
            if content.strip():
                vn_manager.train_documentation(content)
                logger.info(f"  ✅ {doc_file.name}")
        except Exception as e:
            logger.error(f"  ❌ {doc_file.name}: {e}")


def list_training_data(vn_manager):
    """列出所有訓練資料"""
    df = vn_manager.get_training_data()
    if df is not None and not df.empty:
        logger.info(f"共 {len(df)} 筆訓練資料:")
        print(df.to_string())
    else:
        logger.info("尚無訓練資料")


def reset_training_data(vn_manager):
    """重設（清空）所有訓練資料"""
    df = vn_manager.get_training_data()
    if df is not None and not df.empty:
        confirm = input(f"確定要刪除 {len(df)} 筆訓練資料？(y/N): ")
        if confirm.lower() == "y":
            for _, row in df.iterrows():
                try:
                    vn_manager.remove_training_data(row["id"])
                except Exception:
                    pass
            logger.info("訓練資料已清空")
        else:
            logger.info("取消重設")
    else:
        logger.info("無訓練資料需要清空")


def main():
    parser = argparse.ArgumentParser(
        description="Vanna.ai 訓練腳本 - 社工資料查詢平台",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "--examples",
        type=str,
        help="Q&A 範例 YAML 檔案路徑",
    )
    parser.add_argument(
        "--auto-schema",
        action="store_true",
        help="從 SQL Server 自動擷取表結構訓練",
    )
    parser.add_argument(
        "--docs",
        type=str,
        help="Data Dictionary / 業務文件目錄",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="列出所有訓練資料",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="重設（清空）所有訓練資料",
    )

    args = parser.parse_args()

    # 初始化
    setup_logger()
    logger.info("Vanna 訓練腳本啟動")

    from src.sql_engine.vanna_setup import get_vanna_manager

    vn_manager = get_vanna_manager()

    # 執行對應操作
    if args.list:
        list_training_data(vn_manager)
        return

    if args.reset:
        reset_training_data(vn_manager)
        return

    if not any([args.examples, args.auto_schema, args.docs]):
        parser.print_help()
        print("\n請指定至少一個訓練來源。")
        return

    if args.auto_schema:
        train_from_auto_schema(vn_manager)

    if args.docs:
        train_from_docs(vn_manager, args.docs)

    if args.examples:
        train_from_examples(vn_manager, args.examples)

    logger.info("訓練完成!")

    # 顯示訓練資料統計
    df = vn_manager.get_training_data()
    if df is not None:
        logger.info(f"目前總訓練資料: {len(df)} 筆")


if __name__ == "__main__":
    main()
