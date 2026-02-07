"""
查詢路由器測試

測試 QueryRouter 的查詢分析功能。
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.sql_engine.query_router import (
    QueryRouter,
    QueryComplexity,
    QueryIntent,
)


@pytest.fixture
def router():
    return QueryRouter()


class TestQueryIntent:
    """測試查詢意圖偵測"""

    def test_cross_system_intent(self, router):
        q = "特定個案總共接受多少不同系統提供的服務"
        analysis = router.analyze(q)
        assert analysis.intent == QueryIntent.CROSS_SYSTEM

    def test_aggregate_intent(self, router):
        q = "目前安置中的兒少總共有多少人"
        analysis = router.analyze(q)
        assert analysis.intent == QueryIntent.AGGREGATE

    def test_list_intent(self, router):
        q = "社福中心入住個案類型有哪幾類"
        analysis = router.analyze(q)
        assert analysis.intent == QueryIntent.LIST

    def test_trend_intent(self, router):
        q = "過去12個月每月新開案的脆弱家庭個案數量趨勢"
        analysis = router.analyze(q)
        assert analysis.intent == QueryIntent.TREND

    def test_comparison_intent(self, router):
        q = "台北市各區的個案數比較"
        analysis = router.analyze(q)
        assert analysis.intent == QueryIntent.COMPARISON


class TestQueryComplexity:
    """測試查詢複雜度評估"""

    def test_simple_query(self, router):
        q = "目前安置中的兒少有多少人"
        analysis = router.analyze(q)
        assert analysis.complexity == QueryComplexity.SIMPLE

    def test_medium_query(self, router):
        q = "過去12個月每月新開案的數量趨勢"
        analysis = router.analyze(q)
        assert analysis.complexity == QueryComplexity.MEDIUM

    def test_complex_query(self, router):
        q = "特定個案總共接受多少不同系統的服務和金援"
        analysis = router.analyze(q)
        assert analysis.complexity == QueryComplexity.COMPLEX


class TestModelSelection:
    """測試模型選擇"""

    def test_simple_uses_fast_model(self, router):
        q = "兒少安置總人數"
        analysis = router.analyze(q)
        assert analysis.use_fast_model is True

    def test_complex_uses_primary_model(self, router):
        q = "特定個案在所有系統的完整服務紀錄"
        analysis = router.analyze(q)
        assert analysis.use_fast_model is False


class TestEntityExtraction:
    """測試實體提取"""

    def test_extract_city(self, router):
        q = "台北市的兒少安置個案數"
        analysis = router.analyze(q)
        assert analysis.detected_entities.get("city") == "台北市"

    def test_extract_city_and_district(self, router):
        q = "新北市板橋區的老人照顧機構"
        analysis = router.analyze(q)
        assert analysis.detected_entities.get("city") == "新北市"
        assert analysis.detected_entities.get("district") == "板橋區"

    def test_extract_date(self, router):
        q = "2026年1月的個案統計"
        analysis = router.analyze(q)
        assert "date_references" in analysis.detected_entities


class TestEdgeCases:
    """測試邊界情況"""

    def test_empty_question(self, router):
        analysis = router.analyze("")
        assert analysis.confidence < 0.5

    def test_very_short_question(self, router):
        analysis = router.analyze("人數")
        assert analysis.confidence < 0.8

    def test_normal_length_question(self, router):
        q = "台北市士林區2026年1月的入住個案類型"
        analysis = router.analyze(q)
        assert analysis.confidence >= 0.8
