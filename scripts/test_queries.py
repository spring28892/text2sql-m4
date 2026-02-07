"""
查詢準確度測試腳本

用法:
    # 使用預設測試集
    python scripts/test_queries.py

    # 使用自訂測試集
    python scripts/test_queries.py --test-file path/to/test.yaml

    # 僅測試特定類別
    python scripts/test_queries.py --category 跨系統查詢

    # 詳細輸出
    python scripts/test_queries.py --verbose
"""

import argparse
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import yaml
from loguru import logger

from src.utils.logger import setup_logger


def load_test_cases(filepath: str) -> list[dict]:
    """載入測試案例"""
    with open(filepath, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def normalize_sql(sql: str) -> str:
    """正規化 SQL（用於比較）"""
    if not sql:
        return ""
    import re

    # 移除多餘空白和換行
    sql = re.sub(r"\s+", " ", sql.strip())
    # 轉大寫
    sql = sql.upper()
    # 移除結尾分號
    sql = sql.rstrip(";")
    return sql


def run_test(vn_manager, test_case: dict, verbose: bool = False) -> dict:
    """執行單一測試案例"""
    question = test_case["question"]
    expected_sql = test_case.get("sql", "")

    start_time = time.time()

    try:
        generated_sql = vn_manager.generate_sql_only(question)
        duration_ms = (time.time() - start_time) * 1000

        # 比較生成的 SQL 和預期的 SQL
        # 這裡使用簡單的正規化比較，實際上可能需要更精確的語義比較
        gen_normalized = normalize_sql(generated_sql or "")
        exp_normalized = normalize_sql(expected_sql)

        # 判斷是否正確（簡易版：字串匹配）
        # 在實際場景中，應該用「執行結果比較」(Execution Accuracy) 更為準確
        is_exact_match = gen_normalized == exp_normalized

        # 部分匹配：檢查關鍵元素
        partial_match_score = calculate_partial_match(gen_normalized, exp_normalized)

        result = {
            "id": test_case.get("id", "?"),
            "question": question,
            "expected_sql": expected_sql,
            "generated_sql": generated_sql,
            "exact_match": is_exact_match,
            "partial_match_score": partial_match_score,
            "duration_ms": duration_ms,
            "error": None,
        }

        if verbose:
            status = "✅" if is_exact_match else f"⚠️ ({partial_match_score:.0%})"
            logger.info(
                f"  {status} [{test_case.get('id', '?')}] {question[:50]}... "
                f"({duration_ms:.0f}ms)"
            )
            if not is_exact_match and verbose:
                logger.info(f"    預期: {expected_sql[:80]}...")
                logger.info(f"    生成: {(generated_sql or 'None')[:80]}...")

        return result

    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        return {
            "id": test_case.get("id", "?"),
            "question": question,
            "expected_sql": expected_sql,
            "generated_sql": None,
            "exact_match": False,
            "partial_match_score": 0.0,
            "duration_ms": duration_ms,
            "error": str(e),
        }


def calculate_partial_match(generated: str, expected: str) -> float:
    """計算部分匹配分數"""
    if not generated or not expected:
        return 0.0

    # 提取關鍵元素
    gen_tokens = set(generated.split())
    exp_tokens = set(expected.split())

    if not exp_tokens:
        return 0.0

    # 計算 token overlap
    overlap = gen_tokens & exp_tokens
    return len(overlap) / len(exp_tokens)


def print_summary(results: list[dict]):
    """印出測試摘要"""
    total = len(results)
    exact_matches = sum(1 for r in results if r["exact_match"])
    errors = sum(1 for r in results if r["error"])
    avg_partial = sum(r["partial_match_score"] for r in results) / total if total else 0
    avg_time = sum(r["duration_ms"] for r in results) / total if total else 0

    print("\n" + "=" * 60)
    print("  測試結果摘要")
    print("=" * 60)
    print(f"  總測試數量:       {total}")
    print(f"  完全匹配:         {exact_matches}/{total} ({exact_matches/total*100:.1f}%)")
    print(f"  平均部分匹配:     {avg_partial:.1%}")
    print(f"  錯誤數:           {errors}")
    print(f"  平均回應時間:     {avg_time:.0f} ms")
    print("=" * 60)

    if exact_matches / total < 0.6 if total > 0 else True:
        print("\n  ⚠️ 準確率未達 60%，建議：")
        print("    1. 增加更多訓練範例")
        print("    2. 改善 Data Dictionary 的描述")
        print("    3. 考慮使用更大的 LLM 模型")
    elif exact_matches / total >= 0.75:
        print("\n  ✅ 準確率達到 75%+，POC 目標達成!")


def main():
    parser = argparse.ArgumentParser(description="查詢準確度測試")
    parser.add_argument(
        "--test-file",
        type=str,
        default=str(PROJECT_ROOT / "src" / "training" / "sample_queries" / "examples.yaml"),
        help="測試案例檔案路徑",
    )
    parser.add_argument("--category", type=str, help="僅測試特定類別")
    parser.add_argument("--verbose", "-v", action="store_true", help="詳細輸出")
    args = parser.parse_args()

    setup_logger()

    logger.info("載入測試案例...")
    test_cases = load_test_cases(args.test_file)

    if args.category:
        test_cases = [t for t in test_cases if t.get("category") == args.category]

    logger.info(f"共 {len(test_cases)} 組測試案例")

    # 初始化 Vanna
    logger.info("初始化 Vanna...")
    from src.sql_engine.vanna_setup import get_vanna_manager

    vn_manager = get_vanna_manager()

    # 執行測試
    logger.info("開始測試...")
    results = []

    for i, test_case in enumerate(test_cases, 1):
        logger.info(f"[{i}/{len(test_cases)}] 測試中...")
        result = run_test(vn_manager, test_case, verbose=args.verbose)
        results.append(result)

    # 輸出摘要
    print_summary(results)


if __name__ == "__main__":
    main()
