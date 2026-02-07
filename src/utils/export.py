"""
報表匯出模組

支援將查詢結果匯出為 Excel 和 CSV 格式。
"""

import io
from datetime import datetime

import pandas as pd
from loguru import logger


class ExportManager:
    """報表匯出管理器"""

    @staticmethod
    def to_csv(df: pd.DataFrame, filename: str = None) -> tuple[bytes, str]:
        """
        匯出為 CSV

        Parameters
        ----------
        df : pd.DataFrame
            查詢結果
        filename : str, optional
            檔案名稱

        Returns
        -------
        tuple[bytes, str]
            (CSV 位元組內容, 檔案名稱)
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"查詢結果_{timestamp}.csv"

        csv_bytes = df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")

        logger.info(f"CSV 匯出完成: {filename} ({len(df)} 筆)")
        return csv_bytes, filename

    @staticmethod
    def to_excel(
        df: pd.DataFrame,
        filename: str = None,
        sheet_name: str = "查詢結果",
        question: str = None,
        sql: str = None,
    ) -> tuple[bytes, str]:
        """
        匯出為 Excel（含格式化）

        Parameters
        ----------
        df : pd.DataFrame
            查詢結果
        filename : str, optional
            檔案名稱
        sheet_name : str
            工作表名稱
        question : str, optional
            查詢問題（會寫入額外工作表）
        sql : str, optional
            SQL 查詢（會寫入額外工作表）

        Returns
        -------
        tuple[bytes, str]
            (Excel 位元組內容, 檔案名稱)
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"查詢結果_{timestamp}.xlsx"

        buffer = io.BytesIO()

        with pd.ExcelWriter(buffer, engine="xlsxwriter") as writer:
            # 主要資料工作表
            df.to_excel(writer, sheet_name=sheet_name, index=False, startrow=0)

            workbook = writer.book
            worksheet = writer.sheets[sheet_name]

            # 格式設定
            header_format = workbook.add_format(
                {
                    "bold": True,
                    "bg_color": "#4E79A7",
                    "font_color": "white",
                    "border": 1,
                    "text_wrap": True,
                    "align": "center",
                    "valign": "vcenter",
                }
            )

            cell_format = workbook.add_format(
                {
                    "border": 1,
                    "text_wrap": True,
                    "valign": "vcenter",
                }
            )

            number_format = workbook.add_format(
                {
                    "border": 1,
                    "num_format": "#,##0",
                    "valign": "vcenter",
                }
            )

            # 套用標頭格式
            for col_idx, col_name in enumerate(df.columns):
                worksheet.write(0, col_idx, col_name, header_format)

                # 自動調整欄寬
                max_len = max(
                    df[col_name].astype(str).str.len().max(),
                    len(str(col_name)),
                )
                worksheet.set_column(col_idx, col_idx, min(max_len + 4, 50))

            # 如果有提供查詢資訊，加入「查詢資訊」工作表
            if question or sql:
                info_sheet = workbook.add_worksheet("查詢資訊")
                info_format = workbook.add_format(
                    {"bold": True, "font_size": 12}
                )
                value_format = workbook.add_format(
                    {"text_wrap": True, "valign": "top"}
                )

                row = 0
                info_sheet.write(row, 0, "匯出時間", info_format)
                info_sheet.write(
                    row, 1, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), value_format
                )

                if question:
                    row += 1
                    info_sheet.write(row, 0, "查詢問題", info_format)
                    info_sheet.write(row, 1, question, value_format)

                if sql:
                    row += 1
                    info_sheet.write(row, 0, "SQL 查詢", info_format)
                    info_sheet.write(row, 1, sql, value_format)

                row += 1
                info_sheet.write(row, 0, "結果筆數", info_format)
                info_sheet.write(row, 1, len(df), value_format)

                info_sheet.set_column(0, 0, 15)
                info_sheet.set_column(1, 1, 80)

        excel_bytes = buffer.getvalue()

        logger.info(f"Excel 匯出完成: {filename} ({len(df)} 筆)")
        return excel_bytes, filename
