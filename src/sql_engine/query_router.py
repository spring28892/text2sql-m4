"""
查詢路由器

根據查詢的複雜度，自動選擇使用主力模型（精準）或快速模型。
提供查詢前處理、意圖辨識等功能。
"""

import re
from dataclasses import dataclass
from enum import Enum

from loguru import logger


class QueryComplexity(Enum):
    """查詢複雜度等級"""

    SIMPLE = "simple"  # 單表、簡單條件
    MEDIUM = "medium"  # 聚合、多條件
    COMPLEX = "complex"  # 跨系統、子查詢


class QueryIntent(Enum):
    """查詢意圖類型"""

    COUNT = "count"  # 計數
    LIST = "list"  # 列表
    AGGREGATE = "aggregate"  # 聚合統計
    TREND = "trend"  # 時間趨勢
    COMPARISON = "comparison"  # 比較
    DETAIL = "detail"  # 個案詳情
    CROSS_SYSTEM = "cross_system"  # 跨系統查詢


@dataclass
class QueryAnalysis:
    """查詢分析結果"""

    original_question: str
    cleaned_question: str
    complexity: QueryComplexity
    intent: QueryIntent
    use_fast_model: bool
    detected_entities: dict  # 偵測到的實體（地區、日期、ID 等）
    confidence: float


class QueryRouter:
    """
    查詢路由器（M4 版本）

    分析使用者的自然語言查詢，決定：
    1. 查詢複雜度
    2. 查詢意圖
    3. 使用哪個 LLM 模型

    M4 16GB 注意事項:
    - Ollama 切換模型需要載入/卸載，有 5-10 秒延遲
    - 為減少切換開銷，僅在「跨系統查詢」時使用主力模型
    - 其餘查詢統一使用快速模型（llama3.1:8b）
    """

    # 跨系統關鍵詞（暗示需要 JOIN 多個系統）
    CROSS_SYSTEM_KEYWORDS = [
        "跨系統",
        "所有系統",
        "不同系統",
        "全部服務",
        "服務總覽",
        "完整紀錄",
        "所有紀錄",
        "所有服務",
        "總共接受",
        "歷程",
    ]

    # 聚合關鍵詞
    AGGREGATE_KEYWORDS = [
        "多少",
        "幾個",
        "幾位",
        "幾件",
        "總共",
        "總計",
        "合計",
        "平均",
        "最多",
        "最少",
        "佔比",
        "比例",
        "百分比",
        "統計",
    ]

    # 趨勢關鍵詞
    TREND_KEYWORDS = [
        "趨勢",
        "變化",
        "成長",
        "增加",
        "減少",
        "每月",
        "每季",
        "每年",
        "逐月",
        "逐年",
        "過去",
        "近年",
    ]

    # 比較關鍵詞
    COMPARISON_KEYWORDS = [
        "比較",
        "對比",
        "差異",
        "差別",
        "哪個.*多",
        "哪個.*少",
        "排名",
        "前幾",
        "前十",
        "跟.*比",
        "與.*比",
    ]

    # 列表關鍵詞
    LIST_KEYWORDS = [
        "列出",
        "有哪些",
        "哪幾類",
        "哪幾種",
        "清單",
        "名單",
    ]

    # 地區名稱模式
    REGION_PATTERN = re.compile(
        r"(台北市|新北市|桃園市|台中市|台南市|高雄市|基隆市|新竹市|嘉義市|"
        r"新竹縣|苗栗縣|彰化縣|南投縣|雲林縣|嘉義縣|屏東縣|宜蘭縣|花蓮縣|"
        r"台東縣|澎湖縣|金門縣|連江縣)"
        r"([\u4e00-\u9fff]{1,4}[區鄉鎮市])?"
    )

    # 日期模式
    DATE_PATTERN = re.compile(
        r"(\d{4})\s*[年/\-]\s*(\d{1,2})\s*[月]?"
        r"|"
        r"(去年|今年|前年|上個月|這個月|上季|這季)"
        r"|"
        r"過去\s*(\d+)\s*(個月|年|週|天)"
    )

    # hashed_id 模式
    HASHED_ID_PATTERN = re.compile(r"['\"]?([a-fA-F0-9]{8,64})['\"]?")

    def analyze(self, question: str) -> QueryAnalysis:
        """
        分析查詢問題

        Parameters
        ----------
        question : str
            使用者的自然語言問題

        Returns
        -------
        QueryAnalysis
            查詢分析結果
        """
        cleaned = self._clean_question(question)
        entities = self._extract_entities(cleaned)
        intent = self._detect_intent(cleaned)
        complexity = self._assess_complexity(cleaned, intent, entities)
        # M4 版本：僅在 COMPLEX 查詢時使用主力模型（減少模型切換開銷）
        # GPU 版本原始邏輯: use_fast = complexity == QueryComplexity.SIMPLE
        use_fast = complexity != QueryComplexity.COMPLEX
        confidence = self._calculate_confidence(cleaned, intent, complexity)

        analysis = QueryAnalysis(
            original_question=question,
            cleaned_question=cleaned,
            complexity=complexity,
            intent=intent,
            use_fast_model=use_fast,
            detected_entities=entities,
            confidence=confidence,
        )

        logger.info(
            f"查詢分析: complexity={complexity.value}, "
            f"intent={intent.value}, "
            f"fast_model={use_fast}, "
            f"confidence={confidence:.2f}"
        )

        return analysis

    def _clean_question(self, question: str) -> str:
        """清理問題文字"""
        # 移除前後空白
        question = question.strip()
        # 移除多餘空格
        question = re.sub(r"\s+", " ", question)
        return question

    def _extract_entities(self, question: str) -> dict:
        """提取問題中的實體"""
        entities = {}

        # 地區
        region_match = self.REGION_PATTERN.search(question)
        if region_match:
            entities["city"] = region_match.group(1)
            if region_match.group(2):
                entities["district"] = region_match.group(2)

        # 日期
        date_matches = self.DATE_PATTERN.findall(question)
        if date_matches:
            entities["date_references"] = date_matches

        # Hashed ID
        # 先檢查是否有明確提到 "hashed_id" 或 "個案ID"
        if re.search(r"(hashed.?id|個案\s*id|個案\s*編號)", question, re.IGNORECASE):
            id_match = self.HASHED_ID_PATTERN.search(question)
            if id_match:
                entities["hashed_id"] = id_match.group(1)

        return entities

    def _detect_intent(self, question: str) -> QueryIntent:
        """偵測查詢意圖"""
        # 跨系統查詢（最高優先級）
        if any(kw in question for kw in self.CROSS_SYSTEM_KEYWORDS):
            return QueryIntent.CROSS_SYSTEM

        # 趨勢分析
        if any(kw in question for kw in self.TREND_KEYWORDS):
            return QueryIntent.TREND

        # 比較分析
        if any(
            re.search(kw, question) for kw in self.COMPARISON_KEYWORDS
        ):
            return QueryIntent.COMPARISON

        # 列表查詢
        if any(kw in question for kw in self.LIST_KEYWORDS):
            return QueryIntent.LIST

        # 聚合統計
        if any(kw in question for kw in self.AGGREGATE_KEYWORDS):
            return QueryIntent.AGGREGATE

        # 個案詳情
        if "hashed_id" in question.lower() or "個案" in question:
            return QueryIntent.DETAIL

        # 預設為計數
        return QueryIntent.COUNT

    def _assess_complexity(
        self,
        question: str,
        intent: QueryIntent,
        entities: dict,
    ) -> QueryComplexity:
        """評估查詢複雜度"""
        # 跨系統一定是複雜查詢
        if intent == QueryIntent.CROSS_SYSTEM:
            return QueryComplexity.COMPLEX

        # 趨勢和比較通常是中等複雜度
        if intent in (QueryIntent.TREND, QueryIntent.COMPARISON):
            return QueryComplexity.MEDIUM

        # 聚合通常是中等
        if intent == QueryIntent.AGGREGATE:
            # 如果同時有多個條件，提升複雜度
            condition_count = sum([
                "city" in entities,
                "district" in entities,
                "date_references" in entities,
                "hashed_id" in entities,
            ])
            if condition_count >= 3:
                return QueryComplexity.MEDIUM
            return QueryComplexity.SIMPLE

        # 簡單列表和計數
        if intent in (QueryIntent.LIST, QueryIntent.COUNT, QueryIntent.DETAIL):
            return QueryComplexity.SIMPLE

        return QueryComplexity.MEDIUM

    def _calculate_confidence(
        self,
        question: str,
        intent: QueryIntent,
        complexity: QueryComplexity,
    ) -> float:
        """計算路由信心分數"""
        confidence = 0.8  # 基礎分數

        # 問題長度合理加分
        if 5 <= len(question) <= 100:
            confidence += 0.1

        # 偵測到明確意圖加分
        if intent != QueryIntent.COUNT:  # COUNT 是預設值，信心較低
            confidence += 0.1

        # 過短的問題降分
        if len(question) < 5:
            confidence -= 0.3

        # 確保在 0-1 範圍
        return max(0.0, min(1.0, confidence))
