from datetime import date
from typing import Optional

from pydantic import Field, field_validator

from models.base_document import BaseDocument, DocumentType


class ReceiptModel(BaseDocument):
    """
    Structured model for receipts (קבלות).

    Minimal base model – receipts are not yet fully supported.
    When received, documents of this type are routed to manual review.
    Full extraction support planned for a future version.
    """

    document_type: DocumentType = Field(
        default=DocumentType.RECEIPT,
        description="סוג המסמך – תמיד receipt עבור קבלה"
    )
    receipt_date: Optional[date] = Field(
        default=None,
        description="תאריך קבלת התשלום",
        examples=["2024-01-15"]
    )
    payment_method: Optional[str] = Field(
        default=None,
        description="אמצעי התשלום",
        examples=["מזומן", "העברה בנקאית", "כרטיס אשראי", "צ׳ק"]
    )
    amount_paid: Optional[float] = Field(
        default=None,
        description="סכום ששולם בפועל",
        examples=[5000.0, 12500.0]
    )
    reference_document: Optional[str] = Field(
        default=None,
        description="מספר חשבונית או מסמך מקור אם מצוין בקבלה",
        examples=["חשבונית 2024-001"]
    )

    @field_validator("amount_paid")
    @classmethod
    def amount_paid_must_be_positive(cls, value: Optional[float]) -> Optional[float]:
        if value is not None and value <= 0:
            raise ValueError("amount_paid must be positive in a receipt")
        return value