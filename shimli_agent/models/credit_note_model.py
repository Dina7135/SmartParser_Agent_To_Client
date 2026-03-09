from datetime import date
from typing import Optional

from pydantic import Field, field_validator, model_validator

from models.base_document import DocumentType, FinancialDocumentBase


class CreditNoteModel(FinancialDocumentBase):
    document_type: DocumentType = Field(
        default=DocumentType.CREDIT_NOTE,
        description="סוג המסמך – תמיד credit_note עבור חשבונית זיכוי"
    )
    source_document_number: str = Field(
        description="מספר החשבונית המקורית שנגדה ניתן הזיכוי",
        examples=["חשבונית 2024-001", "INV-5521"]
    )
    source_document_date: Optional[date] = Field(
        default=None,
        description="תאריך החשבונית המקורית שנגדה ניתן הזיכוי",
        examples=["2024-01-15"]
    )
    credit_reason: Optional[str] = Field(
        default=None,
        description="סיבת הזיכוי",
        examples=["מוצר פגום", "ביטול הזמנה", "הנחה שלא ניתנה", "פריטים שהוחזרו"]
    )
    total_amount: float = Field(
        description="סכום כולל של הזיכוי. חייב להיות שלילי כי מדובר בהחזר או הקטנת חוב",
        examples=[-5000.0, -9745.76]
    )

    @field_validator("total_amount")
    @classmethod
    def total_amount_must_be_negative(cls, value: float) -> float:
        if value >= 0:
            raise ValueError(
                "total_amount must be negative in a credit note. For invoices use InvoiceModel"
            )
        return value

    @model_validator(mode="after")
    def validate_line_items_are_negative(self) -> "CreditNoteModel":
        positive_items = [
            item.description
            for item in self.line_items
            if item.subtotal is not None and item.subtotal > 0
        ]
        if positive_items:
            warning = (
                f"positive subtotals found in credit note line items: {positive_items}. "
                f"Values should be negative. Please verify."
            )
            self.extraction_notes = (
                f"{self.extraction_notes}. {warning}"
                if self.extraction_notes
                else warning
            )
        return self


# Financial fields intentionally use float.
# The system extracts data from LLM-generated JSON (Claude),
# and values are for validation/display only.
# No financial calculations are performed here.
# If accounting-grade precision is required in the future,
# switch to Decimal in base_document.