from __future__ import annotations

import os
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Any, Sequence, TypeAlias

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from models.base_document import DocumentType
from models.credit_note_model import CreditNoteModel
from models.delivery_note_model import DeliveryNoteModel
from models.invoice_model import InvoiceModel
from pipeline.agent_router import RouterResult
from pipeline.extraction_pipeline import PipelineResult
from validators.models import ValidationResult
from utils.logger import logger


ColDef: TypeAlias = tuple[str, str, int, str]


# ------------------------------------------------------------------ #
#  Exceptions                                                          #
# ------------------------------------------------------------------ #

class ExcelExportError(Exception):
    """Raised when the Excel workbook cannot be saved to disk."""


# ------------------------------------------------------------------ #
#  Styles                                                              #
# ------------------------------------------------------------------ #

_FILLS = {
    "summary":        PatternFill("solid", start_color="1F4E79"),
    "invoices":       PatternFill("solid", start_color="2E75B6"),
    "invoice_items":  PatternFill("solid", start_color="9DC3E6"),
    "delivery":       PatternFill("solid", start_color="375623"),
    "delivery_items": PatternFill("solid", start_color="A9D18E"),
    "credit":         PatternFill("solid", start_color="843C0C"),
    "credit_items":   PatternFill("solid", start_color="F4B183"),
    "consolidated":   PatternFill("solid", start_color="7030A0"),
}

_WHITE_FONT  = Font(name="Arial", bold=True, color="FFFFFF", size=10)
_DARK_FONT   = Font(name="Arial", bold=True, color="1F1F1F", size=10)
_BODY_FONT   = Font(name="Arial", size=10)
_LINK_FONT   = Font(name="Arial", size=10, color="0563C1", underline="single")
_CENTER      = Alignment(horizontal="center", vertical="center", wrap_text=True)
_LEFT        = Alignment(horizontal="left",   vertical="center", wrap_text=False)

_DATE_FMT    = "DD/MM/YYYY"
_MONEY_FMT   = '#,##0.00 ₪'
_PCT_FMT     = "0.00%"
_NUM_FMT     = '#,##0.##'

_FAILED_FILL = PatternFill("solid", start_color="FFCCCC")
_WARN_FILL   = PatternFill("solid", start_color="FFF2CC")

_STATUS_COLS = {"סטטוס ולידציה", "סטטוס עיבוד", "סטטוס חילוץ"}


# ------------------------------------------------------------------ #
#  Column definitions  (key, label, width, fmt)                       #
# ------------------------------------------------------------------ #

_SUMMARY_COLS: list[ColDef] = [
    ("summary_row",           "מס׳",                 6,  "num"),
    ("document_id",           "מזהה מסמך",           36, "text"),
    ("source_file",           "קובץ מקור",            30, "link"),
    ("doc_type",              "סוג מסמך",             16, "text"),
    ("document_number",       "מספר מסמך",            16, "text"),
    ("document_date",         "תאריך",                12, "date"),
    ("supplier_name",         "ספק",                  28, "text"),
    ("customer_name",         "לקוח",                 24, "text"),
    ("total_amount",          "סכום כולל",            14, "money"),
    ("currency",              "מטבע",                  8, "text"),
    ("processing_status",     "סטטוס עיבוד",          14, "status"),
    ("validation_status",     "סטטוס ולידציה",        16, "status"),
    ("validation_confidence", "דיוק",                 10, "pct"),
    ("extraction_notes",      "הערות",                40, "text"),
]

_INVOICE_COLS: list[ColDef] = [
    ("document_id",               "מזהה מסמך",            36, "text"),
    ("source_file",               "קובץ מקור",             30, "link"),
    ("summary_row",               "שורה בסיכום",           10, "num"),
    ("document_number",           "מספר חשבונית",          16, "text"),
    ("document_date",             "תאריך הנפקה",           12, "date"),
    ("invoice_date",              "תאריך חיוב",            12, "date"),
    ("supplier_name",             "ספק",                   28, "text"),
    ("supplier_address",          "כתובת ספק",             28, "text"),
    ("supplier_phone",            "טלפון ספק",             16, "text"),
    ("customer_name",             "לקוח",                  24, "text"),
    ("project_site",              "אתר פרויקט",            20, "text"),
    ("allocation_number",         "מספר הקצאה",            28, "text"),
    ("purchase_order_number",     "מספר הזמנה",            16, "text"),
    ("delivery_note_references",  "תעודות משלוח מקושרות",  30, "text"),
    ("subtotal",                  "סכום לפני מע״מ",        14, "money"),
    ("vat_percent",               "אחוז מע״מ",             10, "num"),
    ("vat_amount",                "סכום מע״מ",             14, "money"),
    ("total_amount",              "סכום כולל",             14, "money"),
    ("total_discount",            "הנחה כוללת",            12, "money"),
    ("total_weight",              "משקל כולל",             14, "text"),
    ("currency",                  "מטבע",                   8, "text"),
    ("payment_method",            "אמצעי תשלום",           16, "text"),
    ("payment_terms",             "תנאי תשלום",            16, "text"),
    ("payment_date",              "תאריך תשלום",           12, "date"),
    ("validation_status",         "סטטוס ולידציה",         16, "status"),
    ("validation_confidence",     "דיוק",                  10, "pct"),
    ("extraction_notes",          "הערות",                 40, "text"),
]

_INVOICE_ITEM_COLS: list[ColDef] = [
    ("document_id",     "מזהה מסמך",    36, "text"),
    ("document_number", "מספר חשבונית", 16, "text"),
    ("item_index",      "מס׳ שורה",      8, "num"),
    ("description",     "תיאור פריט",   36, "text"),
    ("quantity",        "כמות",          10, "num"),
    ("unit",            "יחידה",         10, "text"),
    ("unit_price",      "מחיר יחידה",   14, "money"),
    ("subtotal",        "סכום שורה",    14, "money"),
    ("discount",        "הנחה",          10, "money"),
    ("serial_number",   "מס׳ סידורי",   16, "text"),
    ("status",          "סטטוס",         12, "text"),
    ("item_date",       "תאריך פריט",   12, "date"),
]

_DELIVERY_COLS: list[ColDef] = [
    ("document_id",           "מזהה מסמך",       36, "text"),
    ("source_file",           "קובץ מקור",        30, "link"),
    ("summary_row",           "שורה בסיכום",      10, "num"),
    ("document_number",       "מספר תעודה",       16, "text"),
    ("document_date",         "תאריך מסמך",       12, "date"),
    ("delivery_date",         "תאריך משלוח",      12, "date"),
    ("supplier_name",         "ספק",              28, "text"),
    ("customer_name",         "לקוח",             24, "text"),
    ("delivery_address",      "כתובת משלוח",      28, "text"),
    ("project_site",          "אתר פרויקט",       20, "text"),
    ("driver_or_carrier",     "נהג / מוביל",      24, "text"),
    ("vehicle_number",        "מספר רכב",         14, "text"),
    ("order_reference",       "מספר הזמנה",       16, "text"),
    ("receiver_name",         "שם מקבל",          20, "text"),
    ("receiver_signed",       "חתימה",            10, "text"),
    ("logistics_notes",       "הערות לוגיסטיות",  36, "text"),
    ("validation_status",     "סטטוס ולידציה",    16, "status"),
    ("validation_confidence", "דיוק",             10, "pct"),
    ("extraction_notes",      "הערות חילוץ",      40, "text"),
]

_DELIVERY_ITEM_COLS: list[ColDef] = [
    ("document_id",     "מזהה מסמך",  36, "text"),
    ("document_number", "מספר תעודה", 16, "text"),
    ("item_index",      "מס׳ שורה",    8, "num"),
    ("description",     "תיאור פריט", 36, "text"),
    ("quantity",        "כמות",        10, "num"),
    ("unit",            "יחידה",       10, "text"),
    ("serial_number",   "מס׳ סידורי", 16, "text"),
    ("status",          "סטטוס",       12, "text"),
]

_CREDIT_COLS: list[ColDef] = [
    ("document_id",            "מזהה מסמך",            36, "text"),
    ("source_file",            "קובץ מקור",             30, "link"),
    ("summary_row",            "שורה בסיכום",           10, "num"),
    ("document_number",        "מספר זיכוי",            16, "text"),
    ("document_date",          "תאריך",                 12, "date"),
    ("source_document_number", "חשבונית מקורית",        16, "text"),
    ("source_document_date",   "תאריך חשבונית מקורית", 12, "date"),
    ("supplier_name",          "ספק",                   28, "text"),
    ("customer_name",          "לקוח",                  24, "text"),
    ("credit_reason",          "סיבת זיכוי",            28, "text"),
    ("subtotal",               "סכום לפני מע״מ",        14, "money"),
    ("vat_percent",            "אחוז מע״מ",             10, "num"),
    ("vat_amount",             "סכום מע״מ",             14, "money"),
    ("total_amount",           "סכום כולל",             14, "money"),
    ("total_discount",         "הנחה כוללת",            12, "money"),
    ("currency",               "מטבע",                   8, "text"),
    ("payment_method",         "אמצעי תשלום",           16, "text"),
    ("payment_terms",          "תנאי תשלום",            16, "text"),
    ("validation_status",      "סטטוס ולידציה",         16, "status"),
    ("validation_confidence",  "דיוק",                  10, "pct"),
    ("extraction_notes",       "הערות",                 40, "text"),
]

_CREDIT_ITEM_COLS: list[ColDef] = [
    ("document_id",     "מזהה מסמך",  36, "text"),
    ("document_number", "מספר זיכוי", 16, "text"),
    ("item_index",      "מס׳ שורה",    8, "num"),
    ("description",     "תיאור פריט", 36, "text"),
    ("quantity",        "כמות",        10, "num"),
    ("unit",            "יחידה",       10, "text"),
    ("unit_price",      "מחיר יחידה", 14, "money"),
    ("subtotal",        "סכום שורה",  14, "money"),
    ("discount",        "הנחה",        10, "money"),
    ("serial_number",   "מס׳ סידורי", 16, "text"),
    ("status",          "סטטוס",       12, "text"),
]

_CONSOLIDATED_COLS: list[ColDef] = [
    ("document_id",              "מזהה מסמך",            36, "text"),
    ("source_file",              "קובץ מקור",             30, "link"),
    ("summary_row",              "שורה בסיכום",           10, "num"),
    ("document_number",          "מספר חשבונית",          16, "text"),
    ("document_date",            "תאריך",                 12, "date"),
    ("supplier_name",            "ספק",                   28, "text"),
    ("delivery_note_references", "תעודות משלוח מקושרות",  30, "text"),
    ("delivery_note_count",      "מספר תעודות",           12, "num"),
    ("total_amount",             "סכום כולל",             14, "money"),
    ("validation_status",        "סטטוס ולידציה",         16, "status"),
    ("extraction_status",        "סטטוס חילוץ",           16, "status"),
    ("extraction_notes",         "הערות",                 40, "text"),
]


# ------------------------------------------------------------------ #
#  ExcelService                                                        #
# ------------------------------------------------------------------ #

class ExcelService:
    """
    Writes a PipelineResult into a single dated Excel workbook.

    Output: OUTPUT_DIR/shimli_YYYY-MM-DD_HHMMSS.xlsx
    Sheets: סיכום, חשבוניות, פריטי חשבונית, תעודות משלוח,
            פריטי משלוח, זיכויים, פריטי זיכוי, מרכזות

    All Optional fields are written as empty cells when None.
    Empty lists are written as empty cells.
    Numeric fields are stored as numbers (not strings) for SUM/AVERAGE.
    Date fields use DD/MM/YYYY format.
    Money fields use ILS format.
    Status fields are normalised to UPPER before writing.
    Hyperlinks use os.path.relpath — always succeeds across different trees.
    """

    def __init__(self, output_dir: Path) -> None:
        self._output_dir = output_dir

    def export(self, result: PipelineResult) -> Path:
        """
        Converts a PipelineResult to shimli_YYYY-MM-DD_HHMMSS.xlsx.
        Returns the path of the created file.

        Raises:
            ExcelExportError: if the file cannot be saved to disk.
        """
        timestamp   = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        output_path = self._output_dir / f"shimli_{timestamp}.xlsx"
        self._output_dir.mkdir(parents=True, exist_ok=True)

        wb = Workbook()
        wb.remove(wb.active)

        sheets = self._create_all_sheets(wb)
        self._populate(sheets, result)
        self._finalise_sheets(sheets)

        try:
            wb.save(output_path)
        except OSError as exc:
            raise ExcelExportError(
                f"Failed to save Excel to {output_path}: {exc}"
            ) from exc

        logger.info(f"Excel exported → {output_path}")
        return output_path

    # ------------------------------------------------------------------ #
    #  Sheet creation                                                      #
    # ------------------------------------------------------------------ #

    def _create_all_sheets(self, wb: Workbook) -> dict[str, Worksheet]:
        specs = [
            ("סיכום",          "summary",        _SUMMARY_COLS,       _WHITE_FONT),
            ("חשבוניות",       "invoices",       _INVOICE_COLS,       _WHITE_FONT),
            ("פריטי חשבונית",  "invoice_items",  _INVOICE_ITEM_COLS,  _DARK_FONT),
            ("תעודות משלוח",   "delivery",       _DELIVERY_COLS,      _WHITE_FONT),
            ("פריטי משלוח",    "delivery_items", _DELIVERY_ITEM_COLS, _DARK_FONT),
            ("זיכויים",        "credit",         _CREDIT_COLS,        _WHITE_FONT),
            ("פריטי זיכוי",    "credit_items",   _CREDIT_ITEM_COLS,   _DARK_FONT),
            ("מרכזות",         "consolidated",   _CONSOLIDATED_COLS,  _WHITE_FONT),
        ]
        sheets: dict[str, Worksheet] = {}
        for sheet_name, key, cols, font in specs:
            ws = wb.create_sheet(sheet_name)
            ws.sheet_view.rightToLeft = True
            self._write_header(ws, cols, _FILLS[key], font)
            sheets[key] = ws
        return sheets

    def _write_header(
        self,
        ws: Worksheet,
        cols: list[ColDef],
        fill: PatternFill,
        font: Font,
    ) -> None:
        for col_idx, (_key, label, width, _fmt) in enumerate(cols, start=1):
            cell = ws.cell(row=1, column=col_idx, value=label)
            cell.font      = font
            cell.fill      = fill
            cell.alignment = _CENTER
            ws.column_dimensions[get_column_letter(col_idx)].width = width
        ws.row_dimensions[1].height = 32

    # ------------------------------------------------------------------ #
    #  Populate                                                            #
    # ------------------------------------------------------------------ #

    def _populate(
        self,
        sheets: dict[str, Worksheet],
        result: PipelineResult,
    ) -> None:
        summary_row   = 2
        inv_row       = 2
        inv_item_row  = 2
        del_row       = 2
        del_item_row  = 2
        cred_row      = 2
        cred_item_row = 2
        cons_row      = 2

        for router_result in result.router_results:
            ref      = router_result.source_reference
            doc_id   = ref.id
            source   = ref.original_name
            pdf_path = ref.normalized_path or ref.path

            summary_model = self._pick_summary_model(router_result)
            validation    = self._pick_validation(router_result)
            val_status    = validation.overall_status   if validation else "N/A"
            val_conf      = validation.confidence_score if validation else None

            self._write_summary_row(
                sheets["summary"], summary_row,
                doc_id, source, pdf_path, summary_model,
                "SUCCEEDED", val_status, val_conf,
            )

            if router_result.source_document_type == DocumentType.CONSOLIDATED_INVOICE:
                cons_row = self._write_consolidated(
                    sheets["consolidated"], cons_row,
                    doc_id, source, pdf_path, summary_row, router_result,
                )
            else:
                for agent_result in router_result.agent_results:
                    model = agent_result.model
                    v     = agent_result.validation

                    if isinstance(model, InvoiceModel):
                        inv_item_row = self._write_invoice(
                            sheets["invoices"], sheets["invoice_items"],
                            inv_row, inv_item_row,
                            doc_id, source, pdf_path, summary_row, model, v,
                        )
                        inv_row += 1

                    elif isinstance(model, DeliveryNoteModel):
                        del_item_row = self._write_delivery(
                            sheets["delivery"], sheets["delivery_items"],
                            del_row, del_item_row,
                            doc_id, source, pdf_path, summary_row, model, v,
                        )
                        del_row += 1

                    elif isinstance(model, CreditNoteModel):
                        cred_item_row = self._write_credit(
                            sheets["credit"], sheets["credit_items"],
                            cred_row, cred_item_row,
                            doc_id, source, pdf_path, summary_row, model, v,
                        )
                        cred_row += 1

            summary_row += 1

        for ref in result.failed_references:
            self._write_summary_row(
                sheets["summary"], summary_row,
                ref.id, ref.original_name,
                ref.normalized_path or ref.path,
                None, "FAILED", "N/A", None,
                error=ref.error_message,
            )
            summary_row += 1

    # ------------------------------------------------------------------ #
    #  Summary                                                             #
    # ------------------------------------------------------------------ #

    def _write_summary_row(
        self,
        ws: Worksheet,
        row: int,
        doc_id: str,
        source: str,
        pdf_path: Path,
        model: Any,
        proc_status: str,
        val_status: str,
        val_conf: float | None,
        error: str | None = None,
    ) -> None:
        self._write_row(ws, _SUMMARY_COLS, {
            "summary_row":           row - 1,  # user-facing index (1,2,3…), not Excel row
            "document_id":           doc_id,
            "source_file":           source,
            "doc_type":              model.document_type.value if model else None,
            "document_number":       getattr(model, "document_number", None),
            "document_date":         getattr(model, "document_date",   None),
            "supplier_name":         getattr(model, "supplier_name",   None),
            "customer_name":         getattr(model, "customer_name",   None),
            "total_amount":          getattr(model, "total_amount",    None),
            "currency":              _fmt_currency(model),
            "processing_status":     proc_status,
            "validation_status":     val_status,
            "validation_confidence": val_conf,
            "extraction_notes":      getattr(model, "extraction_notes", None) or error,
        }, row, pdf_path)

    # ------------------------------------------------------------------ #
    #  Invoice                                                             #
    # ------------------------------------------------------------------ #

    def _write_invoice(
        self,
        ws_main: Worksheet,
        ws_items: Worksheet,
        main_row: int,
        items_row: int,
        doc_id: str,
        source: str,
        pdf_path: Path,
        summary_row: int,
        model: InvoiceModel,
        validation: ValidationResult | None,
    ) -> int:
        self._write_row(ws_main, _INVOICE_COLS, {
            "document_id":               doc_id,
            "source_file":               source,
            "summary_row":               summary_row - 1,  # user-facing index
            "document_number":           model.document_number,
            "document_date":             model.document_date,
            "invoice_date":              model.invoice_date,
            "supplier_name":             model.supplier_name,
            "supplier_address":          model.supplier_address,
            "supplier_phone":            model.supplier_phone,
            "customer_name":             model.customer_name,
            "project_site":              _fmt_list(model.project_site),
            "allocation_number":         model.allocation_number,
            "purchase_order_number":     model.purchase_order_number,
            "delivery_note_references":  _fmt_list(model.delivery_note_references),
            "subtotal":                  model.subtotal,
            "vat_percent":               model.vat_percent,
            "vat_amount":                model.vat_amount,
            "total_amount":              model.total_amount,
            "total_discount":            model.total_discount,
            "total_weight":              model.total_weight,
            "currency":                  _fmt_currency(model),
            "payment_method":            model.payment_method,
            "payment_terms":             model.payment_terms,
            "payment_date":              model.payment_date,
            "validation_status":         validation.overall_status   if validation else None,
            "validation_confidence":     validation.confidence_score if validation else None,
            "extraction_notes":          model.extraction_notes,
        }, main_row, pdf_path)

        for idx, item in enumerate(model.line_items, start=1):
            self._write_row(ws_items, _INVOICE_ITEM_COLS, {
                "document_id":     doc_id,
                "document_number": model.document_number,
                "item_index":      idx,
                "description":     item.description,
                "quantity":        item.quantity,
                "unit":            item.unit,
                "unit_price":      item.unit_price,
                "subtotal":        item.subtotal,
                "discount":        item.discount,
                "serial_number":   item.serial_number,
                "status":          item.status,
                "item_date":       item.item_date,
            }, items_row, pdf_path)
            items_row += 1

        return items_row

    # ------------------------------------------------------------------ #
    #  Delivery note                                                       #
    # ------------------------------------------------------------------ #

    def _write_delivery(
        self,
        ws_main: Worksheet,
        ws_items: Worksheet,
        main_row: int,
        items_row: int,
        doc_id: str,
        source: str,
        pdf_path: Path,
        summary_row: int,
        model: DeliveryNoteModel,
        validation: ValidationResult | None,
    ) -> int:
        self._write_row(ws_main, _DELIVERY_COLS, {
            "document_id":            doc_id,
            "source_file":            source,
            "summary_row":            summary_row - 1,  # user-facing index
            "document_number":        model.document_number,
            "document_date":          model.document_date,
            "delivery_date":          model.delivery_date,
            "supplier_name":          model.supplier_name,
            "customer_name":          model.customer_name,
            "delivery_address":       model.delivery_address,
            "project_site":           _fmt_list(model.project_site),
            "driver_or_carrier":      model.driver_or_carrier,
            "vehicle_number":         model.vehicle_number,
            "order_reference":        model.order_reference,
            "receiver_name":          model.receiver_name,
            "receiver_signed":        _fmt_bool(model.receiver_signed),
            "logistics_notes":        model.logistics_notes,
            "validation_status":      validation.overall_status   if validation else None,
            "validation_confidence":  validation.confidence_score if validation else None,
            "extraction_notes":       model.extraction_notes,
        }, main_row, pdf_path)

        for idx, item in enumerate(model.line_items, start=1):
            self._write_row(ws_items, _DELIVERY_ITEM_COLS, {
                "document_id":     doc_id,
                "document_number": model.document_number,
                "item_index":      idx,
                "description":     item.description,
                "quantity":        item.quantity,
                "unit":            item.unit,
                "serial_number":   item.serial_number,
                "status":          item.status,
            }, items_row, pdf_path)
            items_row += 1

        return items_row

    # ------------------------------------------------------------------ #
    #  Credit note                                                         #
    # ------------------------------------------------------------------ #

    def _write_credit(
        self,
        ws_main: Worksheet,
        ws_items: Worksheet,
        main_row: int,
        items_row: int,
        doc_id: str,
        source: str,
        pdf_path: Path,
        summary_row: int,
        model: CreditNoteModel,
        validation: ValidationResult | None,
    ) -> int:
        self._write_row(ws_main, _CREDIT_COLS, {
            "document_id":             doc_id,
            "source_file":             source,
            "summary_row":             summary_row - 1,  # user-facing index
            "document_number":         model.document_number,
            "document_date":           model.document_date,
            "source_document_number":  model.source_document_number,
            "source_document_date":    model.source_document_date,
            "supplier_name":           model.supplier_name,
            "customer_name":           model.customer_name,
            "credit_reason":           model.credit_reason,
            "subtotal":                model.subtotal,
            "vat_percent":             model.vat_percent,
            "vat_amount":              model.vat_amount,
            "total_amount":            model.total_amount,
            "total_discount":          model.total_discount,
            "currency":                _fmt_currency(model),
            "payment_method":          model.payment_method,
            "payment_terms":           model.payment_terms,
            "validation_status":       validation.overall_status   if validation else None,
            "validation_confidence":   validation.confidence_score if validation else None,
            "extraction_notes":        model.extraction_notes,
        }, main_row, pdf_path)

        for idx, item in enumerate(model.line_items, start=1):
            self._write_row(ws_items, _CREDIT_ITEM_COLS, {
                "document_id":     doc_id,
                "document_number": model.document_number,
                "item_index":      idx,
                "description":     item.description,
                "quantity":        item.quantity,
                "unit":            item.unit,
                "unit_price":      item.unit_price,
                "subtotal":        item.subtotal,
                "discount":        item.discount,
                "serial_number":   item.serial_number,
                "status":          item.status,
            }, items_row, pdf_path)
            items_row += 1

        return items_row

    # ------------------------------------------------------------------ #
    #  Consolidated                                                        #
    # ------------------------------------------------------------------ #

    def _write_consolidated(
        self,
        ws: Worksheet,
        row: int,
        doc_id: str,
        source: str,
        pdf_path: Path,
        summary_row: int,
        router_result: RouterResult,
    ) -> int:
        invoice_model = next(
            (r.model for r in router_result.agent_results
             if isinstance(r.model, InvoiceModel)),
            None,
        )
        delivery_count = sum(
            1 for r in router_result.agent_results
            if isinstance(r.model, DeliveryNoteModel)
        )
        delivery_refs = (
            _fmt_list(invoice_model.delivery_note_references)
            if invoice_model else None
        )
        validation = next(
            (r.validation for r in router_result.agent_results
             if isinstance(r.model, InvoiceModel) and r.validation),
            None,
        )

        self._write_row(ws, _CONSOLIDATED_COLS, {
            "document_id":              doc_id,
            "source_file":              source,
            "summary_row":              summary_row - 1,  # user-facing index
            "document_number":          getattr(invoice_model, "document_number", None),
            "document_date":            getattr(invoice_model, "document_date",   None),
            "supplier_name":            getattr(invoice_model, "supplier_name",   None),
            "delivery_note_references": delivery_refs,
            "delivery_note_count":      delivery_count,
            "total_amount":             getattr(invoice_model, "total_amount",    None),
            "validation_status":        validation.overall_status if validation else None,
            "extraction_status":        "PARTIAL" if router_result.partial else "COMPLETE",
            "extraction_notes":         getattr(invoice_model, "extraction_notes", None),
        }, row, pdf_path)
        return row + 1

    # ------------------------------------------------------------------ #
    #  Core row writer                                                     #
    # ------------------------------------------------------------------ #

    def _write_row(
        self,
        ws: Worksheet,
        cols: list[ColDef],
        values: dict[str, Any],
        row: int,
        pdf_path: Path,
    ) -> None:
        for col_idx, (key, _label, _width, fmt) in enumerate(cols, start=1):
            raw  = values.get(key)
            cell = ws.cell(row=row, column=col_idx)
            cell.font      = _BODY_FONT
            cell.alignment = _LEFT

            if raw is None:
                continue

            if fmt == "link":
                cell.value     = str(raw)
                cell.font      = _LINK_FONT
                cell.hyperlink = os.path.relpath(pdf_path, self._output_dir)
                continue

            if fmt == "status" and isinstance(raw, str):
                cell.value = raw.upper()
                continue

            if fmt == "date" and isinstance(raw, (date, datetime)):
                cell.value         = raw
                cell.number_format = _DATE_FMT
                continue

            if fmt == "money" and isinstance(raw, (int, float)):
                cell.value         = raw
                cell.number_format = _MONEY_FMT
                continue

            if fmt == "pct" and isinstance(raw, (int, float)):
                cell.value         = raw
                cell.number_format = _PCT_FMT
                continue

            if fmt == "num" and isinstance(raw, (int, float)):
                cell.value         = raw
                cell.number_format = _NUM_FMT
                continue

            cell.value = str(raw)

    # ------------------------------------------------------------------ #
    #  Finalise                                                            #
    # ------------------------------------------------------------------ #

    def _finalise_sheets(self, sheets: dict[str, Worksheet]) -> None:
        for ws in sheets.values():
            if ws.max_row < 2:
                continue
            ws.freeze_panes = "A2"
            last_col = get_column_letter(ws.max_column)
            ws.auto_filter.ref = f"A1:{last_col}{ws.max_row}"
            self._add_conditional_formatting(ws)

    def _add_conditional_formatting(self, ws: Worksheet) -> None:
        status_columns = [
            get_column_letter(col_idx)
            for col_idx, cell in enumerate(ws[1], start=1)
            if cell.value in _STATUS_COLS
        ]
        for col_letter in status_columns:
            cell_range = f"{col_letter}2:{col_letter}{ws.max_row}"
            ws.conditional_formatting.add(
                cell_range,
                CellIsRule(operator="equal", formula=['"FAILED"'],  fill=_FAILED_FILL),
            )
            ws.conditional_formatting.add(
                cell_range,
                CellIsRule(operator="equal", formula=['"WARNING"'], fill=_WARN_FILL),
            )
            ws.conditional_formatting.add(
                cell_range,
                CellIsRule(operator="equal", formula=['"PARTIAL"'], fill=_WARN_FILL),
            )

    # ------------------------------------------------------------------ #
    #  Static helpers                                                      #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _pick_summary_model(router_result: RouterResult) -> Any:
        invoice = next(
            (r.model for r in router_result.agent_results
             if isinstance(r.model, InvoiceModel)),
            None,
        )
        if invoice:
            return invoice
        return router_result.agent_results[0].model if router_result.agent_results else None

    @staticmethod
    def _pick_validation(router_result: RouterResult) -> ValidationResult | None:
        for r in router_result.agent_results:
            if isinstance(r.model, InvoiceModel) and r.validation:
                return r.validation
        if router_result.agent_results:
            return router_result.agent_results[0].validation
        return None


# ------------------------------------------------------------------ #
#  Module-level helpers                                                #
# ------------------------------------------------------------------ #

def _fmt_list(value: Sequence[Any] | None) -> str | None:
    if not value:
        return None
    return ", ".join(str(v) for v in value)


def _fmt_bool(value: bool | None) -> str | None:
    if value is None:
        return None
    return "כן" if value else "לא"


def _fmt_currency(model: Any) -> str | None:
    currency = getattr(model, "currency", None)
    if currency is None:
        return None
    if isinstance(currency, Enum):
        return currency.value
    return str(currency)