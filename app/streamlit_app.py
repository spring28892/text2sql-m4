"""
社工資料查詢平台 - Streamlit 主應用程式

以自然語言查詢社會福利資料倉儲。
"""

import sys
import time
from pathlib import Path

import streamlit as st

# 加入專案根目錄到 Python Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import get_settings
from src.utils.logger import setup_logger, log_query

# 初始化日誌
setup_logger()

# --- 頁面設定 ---
st.set_page_config(
    page_title="社工資料查詢平台",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- 自訂 CSS ---
st.markdown(
    """
    <style>
    /* 主標題 */
    .main-title {
        font-size: 2rem;
        font-weight: 700;
        color: #1a1a2e;
        margin-bottom: 0.5rem;
    }
    .sub-title {
        font-size: 1rem;
        color: #6c757d;
        margin-bottom: 2rem;
    }

    /* 查詢輸入框 */
    .stTextArea textarea {
        font-size: 1.1rem;
        border: 2px solid #4E79A7;
        border-radius: 10px;
    }

    /* 成功/失敗提示 */
    .result-success {
        padding: 1rem;
        border-left: 4px solid #59A14F;
        background-color: #f0f9f0;
        border-radius: 0 8px 8px 0;
    }
    .result-error {
        padding: 1rem;
        border-left: 4px solid #E15759;
        background-color: #fdf0f0;
        border-radius: 0 8px 8px 0;
    }

    /* SQL 程式碼區塊 */
    .sql-block {
        background-color: #f8f9fa;
        border: 1px solid #dee2e6;
        border-radius: 8px;
        padding: 1rem;
        font-family: 'Consolas', 'Monaco', monospace;
    }

    /* 側邊欄 */
    .sidebar-section {
        padding: 0.5rem 0;
        border-bottom: 1px solid #eee;
    }

    /* 隱藏 Streamlit 預設元素 */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    </style>
    """,
    unsafe_allow_html=True,
)


# --- Session State 初始化 ---
def init_session_state():
    """初始化 Session State"""
    defaults = {
        "query_history": [],
        "current_result": None,
        "current_sql": None,
        "current_df": None,
        "current_figure": None,
        "vanna_manager": None,
        "is_connected": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


init_session_state()


# --- 側邊欄 ---
def render_sidebar():
    """渲染側邊欄"""
    with st.sidebar:
        st.markdown("### ⚙️ 系統設定")

        # 連線狀態
        if st.session_state.is_connected:
            st.success("✅ 資料庫已連線")
        else:
            st.warning("⚠️ 資料庫未連線")

        # LLM 狀態
        st.markdown("---")
        st.markdown("### 🤖 LLM 模型")

        settings = get_settings()
        st.text(f"後端: {settings.llm.llm_backend}")
        st.text(f"主力: {settings.llm.primary_model}")
        st.text(f"快速: {settings.llm.fast_model}")

        # 連線按鈕
        st.markdown("---")
        if st.button("🔌 測試連線", use_container_width=True):
            test_connections()

        # 範例查詢
        st.markdown("---")
        st.markdown("### 💡 範例查詢")

        example_queries = [
            "目前安置中的兒少總共有多少人？",
            "2026年1月台北市士林區的社福中心入住個案類型有哪幾類？",
            "新北市板橋區老人照顧機構的入住案例數跟出院案例數",
            "過去12個月每月新開案的脆弱家庭個案數量趨勢",
            "哪個縣市的身心障礙個案數量最多？前10名",
        ]

        for q in example_queries:
            if st.button(f"📝 {q[:25]}...", key=f"ex_{hash(q)}", use_container_width=True):
                st.session_state["_example_query"] = q

        # 查詢歷史
        st.markdown("---")
        st.markdown("### 📜 查詢歷史")

        if st.session_state.query_history:
            for i, item in enumerate(reversed(st.session_state.query_history[-10:])):
                status = "✅" if item.get("success") else "❌"
                short_q = item["question"][:30] + "..."
                st.text(f"{status} {short_q}")
        else:
            st.text("尚無查詢記錄")


def test_connections():
    """測試資料庫和 LLM 連線"""
    # 測試資料庫
    with st.spinner("測試資料庫連線..."):
        try:
            from config.database import get_db_manager

            db = get_db_manager()
            if db.test_connection():
                st.session_state.is_connected = True
                st.sidebar.success("✅ 資料庫連線成功")
            else:
                st.sidebar.error("❌ 資料庫連線失敗")
        except Exception as e:
            st.sidebar.error(f"❌ 資料庫連線錯誤: {str(e)[:100]}")

    # 測試 LLM
    with st.spinner("測試 LLM 連線..."):
        try:
            from src.llm.model_manager import get_llm_manager

            llm = get_llm_manager()
            health = llm.health_check()
            if health["status"] == "healthy":
                st.sidebar.success(f"✅ LLM 連線成功 ({health['backend']})")
            else:
                st.sidebar.warning(f"⚠️ LLM 未就緒 ({health['backend']})")
        except Exception as e:
            st.sidebar.warning(f"⚠️ LLM 連線錯誤: {str(e)[:100]}")


# --- 主要內容區 ---
def render_main():
    """渲染主要內容區"""
    # 標題
    st.markdown(
        '<div class="main-title">社工資料查詢平台</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="sub-title">以自然語言查詢社會福利資料倉儲 — 跨系統整合 · 視覺化呈現 · 報表匯出</div>',
        unsafe_allow_html=True,
    )

    # 查詢輸入
    render_query_input()

    # 查詢結果
    if st.session_state.current_result is not None:
        render_results()


def render_query_input():
    """渲染查詢輸入區"""
    # 檢查是否有範例查詢被點擊
    default_value = st.session_state.get("_example_query", "")

    question = st.text_area(
        "📝 請輸入您的問題：",
        value=default_value,
        height=100,
        placeholder="例如：2026年1月台北市士林區的社福中心入住個案類型有哪幾類？",
        key="query_input",
    )

    # 清除範例查詢暫存
    if "_example_query" in st.session_state:
        del st.session_state["_example_query"]

    col1, col2, col3 = st.columns([2, 1, 1])

    with col1:
        submit = st.button(
            "🔍 查詢",
            type="primary",
            use_container_width=True,
        )

    with col2:
        clear = st.button("🗑️ 清除結果", use_container_width=True)

    with col3:
        sql_only = st.button("📄 僅生成 SQL", use_container_width=True)

    if clear:
        st.session_state.current_result = None
        st.session_state.current_sql = None
        st.session_state.current_df = None
        st.session_state.current_figure = None
        st.rerun()

    if submit and question.strip():
        execute_query(question.strip())

    if sql_only and question.strip():
        generate_sql_only(question.strip())


def execute_query(question: str):
    """執行查詢"""
    start_time = time.time()

    with st.spinner("🔄 正在分析您的問題並生成查詢..."):
        try:
            # 1. 查詢路由分析
            from src.sql_engine.query_router import QueryRouter

            router = QueryRouter()
            analysis = router.analyze(question)

            # 2. 生成 SQL（透過 Vanna）
            from src.sql_engine.vanna_setup import get_vanna_manager

            vn_manager = get_vanna_manager()
            result = vn_manager.ask(question)

            # 3. SQL 驗證
            if result["sql"]:
                from src.sql_engine.sql_validator import SQLValidator

                validator = SQLValidator()
                validation = validator.validate(result["sql"])

                if not validation.is_valid:
                    result["error"] = f"SQL 安全驗證失敗: {'; '.join(validation.errors)}"
                else:
                    result["sql"] = validation.sql  # 使用驗證後的 SQL

            duration_ms = (time.time() - start_time) * 1000

            # 4. 儲存結果
            st.session_state.current_result = result
            st.session_state.current_sql = result.get("sql")
            st.session_state.current_df = result.get("dataframe")
            st.session_state.current_figure = result.get("figure")

            # 5. 如果 Vanna 沒有產生圖表，嘗試用內建的圖表產生器
            if (
                st.session_state.current_figure is None
                and st.session_state.current_df is not None
                and not st.session_state.current_df.empty
            ):
                from src.visualization.chart_generator import ChartGenerator

                chart_gen = ChartGenerator()
                st.session_state.current_figure = chart_gen.generate(
                    st.session_state.current_df, question
                )

            # 6. 記錄查詢歷史
            history_item = {
                "question": question,
                "sql": result.get("sql"),
                "success": result.get("error") is None,
                "row_count": (
                    len(result["dataframe"])
                    if result.get("dataframe") is not None
                    else 0
                ),
                "duration_ms": duration_ms,
                "complexity": analysis.complexity.value,
            }
            st.session_state.query_history.append(history_item)

            # 7. 記錄日誌
            log_query(
                question=question,
                sql=result.get("sql", ""),
                success=result.get("error") is None,
                row_count=history_item["row_count"],
                duration_ms=duration_ms,
                error=result.get("error"),
            )

        except Exception as e:
            st.session_state.current_result = {
                "question": question,
                "sql": None,
                "dataframe": None,
                "figure": None,
                "error": f"系統錯誤: {str(e)}",
            }


def generate_sql_only(question: str):
    """僅生成 SQL，不執行"""
    with st.spinner("🔄 正在生成 SQL..."):
        try:
            from src.sql_engine.vanna_setup import get_vanna_manager

            vn_manager = get_vanna_manager()
            sql = vn_manager.generate_sql_only(question)

            st.session_state.current_result = {
                "question": question,
                "sql": sql,
                "dataframe": None,
                "figure": None,
                "error": None if sql else "無法生成 SQL",
            }
            st.session_state.current_sql = sql
        except Exception as e:
            st.session_state.current_result = {
                "question": question,
                "sql": None,
                "dataframe": None,
                "figure": None,
                "error": f"SQL 生成錯誤: {str(e)}",
            }


def render_results():
    """渲染查詢結果"""
    result = st.session_state.current_result

    if result is None:
        return

    # 錯誤顯示
    if result.get("error"):
        st.error(f"❌ {result['error']}")

    # SQL 顯示
    if result.get("sql"):
        with st.expander("🔍 查看生成的 SQL", expanded=False):
            st.code(result["sql"], language="sql")

            # SQL 解釋（TODO: 接入 LLM 生成自然語言解釋）
            st.markdown("---")
            st.markdown("**📖 查詢說明**")
            st.info("此功能將在 LLM 連線後自動生成 SQL 的自然語言解釋。")

    # 資料表格
    df = result.get("dataframe")
    if df is not None and not df.empty:
        st.markdown(f"### 📊 查詢結果（共 {len(df)} 筆）")

        # 顯示表格
        st.dataframe(
            df,
            use_container_width=True,
            height=min(400, (len(df) + 1) * 35 + 38),
        )

        # 圖表
        fig = st.session_state.current_figure
        if fig is not None:
            st.markdown("### 📈 視覺化")
            st.plotly_chart(fig, use_container_width=True)

        # 匯出按鈕
        render_export_buttons(df, result)

        # 回饋按鈕
        render_feedback_buttons()

    elif result.get("sql") and not result.get("error"):
        st.info("💡 SQL 已生成但尚未執行。點擊「查詢」按鈕執行查詢。")


def render_export_buttons(df, result):
    """渲染匯出按鈕"""
    from src.utils.export import ExportManager

    st.markdown("### 📥 匯出")
    col1, col2 = st.columns(2)

    with col1:
        csv_bytes, csv_name = ExportManager.to_csv(df)
        st.download_button(
            label="📄 匯出 CSV",
            data=csv_bytes,
            file_name=csv_name,
            mime="text/csv",
            use_container_width=True,
        )

    with col2:
        excel_bytes, excel_name = ExportManager.to_excel(
            df,
            question=result.get("question"),
            sql=result.get("sql"),
        )
        st.download_button(
            label="📊 匯出 Excel",
            data=excel_bytes,
            file_name=excel_name,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )


def render_feedback_buttons():
    """渲染使用者回饋按鈕"""
    st.markdown("### 💬 結果正確嗎？")
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("✅ 正確", use_container_width=True):
            st.success("感謝回饋！此查詢已記錄為正確範例。")

    with col2:
        if st.button("❌ 不正確", use_container_width=True):
            st.warning("感謝回饋！我們將改善此類查詢的準確度。")

    with col3:
        if st.button("⚠️ 部分正確", use_container_width=True):
            st.info("感謝回饋！請說明哪些部分需要修正。")


# --- 啟動應用程式 ---
def main():
    render_sidebar()
    render_main()


if __name__ == "__main__":
    main()
else:
    # Streamlit 直接執行時
    main()
