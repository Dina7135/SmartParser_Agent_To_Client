from datetime import date
from typing import Optional

from pydantic import Field, field_validator
from models.base_document import DocumentType, FinancialDocumentBase, money, tolerance_for


class InvoiceModel(FinancialDocumentBase):
    document_type: DocumentType = Field(
        default=DocumentType.INVOICE,
        description="סוג המסמך – תמיד invoice עבור חשבונית"
    )
    invoice_date: Optional[date] = Field(
        default=None,
        description="תאריך חיוב או אספקה אם שונה מתאריך המסמך. אם יש כמה תאריכים, זהו התאריך הצמוד למספר החשבונית",
        examples=["2024-01-14"]
    )
    total_amount: float = Field(
        description="סכום כולל אחרי מסים והנחות. זהו סה״כ לתשלום של החשבונית הנוכחית בלבד, לא יתרת חשבון",
        examples=[60255.0, 9745.76]
    )

    @field_validator("total_amount")
    @classmethod
    def total_amount_must_be_positive(cls, value: float) -> float:
        if value <= 0:
            raise ValueError(
                "total_amount must be positive in an invoice. For credits use CreditNoteModel"
            )
        return value


# Financial fields intentionally use float.
# The system extracts data from LLM-generated JSON (Claude),
# and values are for validation/display only.
# No financial calculations are performed here.
# If accounting-grade precision is required in the future,
# switch to Decimal in base_document.