"""
圖表產生器

根據查詢結果自動產生適合的 Plotly 圖表。
"""

from typing import Literal

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from loguru import logger


ChartType = Literal["bar", "hbar", "line", "pie", "table", "scatter", "none"]


class ChartGenerator:
    """
    自動圖表產生器

    根據查詢結果的特徵自動選擇適合的圖表類型並生成 Plotly 圖表。
    """

    # 圖表主題色（社工友善的柔和配色）
    COLOR_PALETTE = [
        "#4E79A7",  # 藍
        "#F28E2B",  # 橙
        "#E15759",  # 紅
        "#76B7B2",  # 青
        "#59A14F",  # 綠
        "#EDC948",  # 黃
        "#B07AA1",  # 紫
        "#FF9DA7",  # 粉
        "#9C755F",  # 棕
        "#BAB0AC",  # 灰
    ]

    CHART_LAYOUT = dict(
        font=dict(family="Microsoft JhengHei, sans-serif", size=14),
        plot_bgcolor="white",
        paper_bgcolor="white",
        margin=dict(l=60, r=30, t=60, b=60),
        hoverlabel=dict(font_size=13),
    )

    def suggest_chart_type(self, df: pd.DataFrame, question: str = "") -> ChartType:
        """
        根據資料特徵建議圖表類型

        Parameters
        ----------
        df : pd.DataFrame
            查詢結果
        question : str
            原始問題（用於輔助判斷）
        """
        if df is None or df.empty:
            return "none"

        rows, cols = df.shape

        # 只有一筆一欄 → 不需圖表
        if rows == 1 and cols == 1:
            return "none"

        # 太多欄位 → 表格
        if cols > 6:
            return "table"

        # 偵測數值欄和類別欄
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        categorical_cols = df.select_dtypes(exclude="number").columns.tolist()

        # 問題中提到「趨勢」→ 折線圖
        if any(kw in question for kw in ["趨勢", "變化", "每月", "逐月", "逐年"]):
            if len(numeric_cols) >= 1:
                return "line"

        # 只有一個數值欄 + 一個類別欄
        if len(numeric_cols) == 1 and len(categorical_cols) == 1:
            unique_count = df[categorical_cols[0]].nunique()
            if unique_count <= 8:
                return "pie"
            elif unique_count <= 20:
                # 類別名稱較長用水平
                max_label_len = df[categorical_cols[0]].astype(str).str.len().max()
                if max_label_len > 6:
                    return "hbar"
                return "bar"
            else:
                return "table"

        # 兩個數值欄 → 散點圖或長條圖
        if len(numeric_cols) >= 2 and len(categorical_cols) >= 1:
            return "bar"

        # 多列有日期類型 → 折線圖
        date_cols = df.select_dtypes(include="datetime").columns.tolist()
        if date_cols and numeric_cols:
            return "line"

        # 預設
        if rows <= 30 and numeric_cols:
            return "bar"

        return "table"

    def generate(
        self,
        df: pd.DataFrame,
        question: str = "",
        chart_type: ChartType = None,
        title: str = None,
    ) -> go.Figure | None:
        """
        生成圖表

        Parameters
        ----------
        df : pd.DataFrame
            查詢結果
        question : str
            原始問題（用於標題和判斷）
        chart_type : ChartType, optional
            指定圖表類型，若不指定則自動判斷
        title : str, optional
            圖表標題，若不指定則使用問題

        Returns
        -------
        go.Figure | None
            Plotly 圖表，或 None（不適合圖表化）
        """
        if df is None or df.empty:
            return None

        if chart_type is None:
            chart_type = self.suggest_chart_type(df, question)

        if chart_type == "none":
            return None

        chart_title = title or question or "查詢結果"

        try:
            fig = self._create_chart(df, chart_type, chart_title)
            if fig:
                fig.update_layout(**self.CHART_LAYOUT, title=chart_title)
            return fig
        except Exception as e:
            logger.warning(f"圖表生成失敗: {e}")
            return None

    def _create_chart(
        self, df: pd.DataFrame, chart_type: ChartType, title: str
    ) -> go.Figure | None:
        """根據類型建立圖表"""
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        categorical_cols = df.select_dtypes(exclude="number").columns.tolist()

        if not numeric_cols:
            return None

        x_col = categorical_cols[0] if categorical_cols else df.columns[0]
        y_col = numeric_cols[0]

        if chart_type == "bar":
            fig = px.bar(
                df,
                x=x_col,
                y=y_col,
                color=x_col if len(df) <= 15 else None,
                color_discrete_sequence=self.COLOR_PALETTE,
                text=y_col,
            )
            fig.update_traces(textposition="outside")
            return fig

        elif chart_type == "hbar":
            fig = px.bar(
                df,
                x=y_col,
                y=x_col,
                orientation="h",
                color=x_col if len(df) <= 15 else None,
                color_discrete_sequence=self.COLOR_PALETTE,
                text=y_col,
            )
            fig.update_traces(textposition="outside")
            return fig

        elif chart_type == "line":
            # 嘗試將 x 軸轉為日期
            df_plot = df.copy()
            try:
                df_plot[x_col] = pd.to_datetime(df_plot[x_col])
            except (ValueError, TypeError):
                pass

            if len(numeric_cols) > 1:
                # 多條線
                fig = go.Figure()
                for i, col in enumerate(numeric_cols):
                    fig.add_trace(
                        go.Scatter(
                            x=df_plot[x_col],
                            y=df_plot[col],
                            name=col,
                            mode="lines+markers",
                            line=dict(color=self.COLOR_PALETTE[i % len(self.COLOR_PALETTE)]),
                        )
                    )
                return fig
            else:
                fig = px.line(
                    df_plot,
                    x=x_col,
                    y=y_col,
                    markers=True,
                    color_discrete_sequence=self.COLOR_PALETTE,
                )
                return fig

        elif chart_type == "pie":
            fig = px.pie(
                df,
                names=x_col,
                values=y_col,
                color_discrete_sequence=self.COLOR_PALETTE,
                hole=0.3,  # 環形圖
            )
            fig.update_traces(textinfo="label+percent+value")
            return fig

        elif chart_type == "scatter":
            if len(numeric_cols) >= 2:
                fig = px.scatter(
                    df,
                    x=numeric_cols[0],
                    y=numeric_cols[1],
                    color=x_col if categorical_cols else None,
                    color_discrete_sequence=self.COLOR_PALETTE,
                )
                return fig
            return None

        elif chart_type == "table":
            fig = go.Figure(
                data=[
                    go.Table(
                        header=dict(
                            values=list(df.columns),
                            fill_color="#4E79A7",
                            font=dict(color="white", size=13),
                            align="center",
                        ),
                        cells=dict(
                            values=[df[col] for col in df.columns],
                            fill_color="white",
                            font=dict(size=12),
                            align="center",
                            height=30,
                        ),
                    )
                ]
            )
            return fig

        return None
