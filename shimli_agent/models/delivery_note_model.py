from datetime import date
from typing import Optional

from pydantic import Field, field_validator

from models.base_document import BaseDocument, DocumentType, LineItem


class DeliveryNoteModel(BaseDocument):
    """
    Structured model for delivery notes (תעודות משלוח).

    Delivery notes contain logistics information about shipped items.
    They must include line items but must not include financial data.
    Matching between delivery notes and invoices is done manually by office staff.
    """

    document_type: DocumentType = Field(
        default=DocumentType.DELIVERY_NOTE,
        description="סוג המסמך – תמיד delivery_note עבור תעודת משלוח"
    )
    delivery_date: Optional[date] = Field(
        default=None,
        description="תאריך המשלוח בפועל אם שונה מתאריך המסמך",
        examples=["2024-01-15"]
    )
    delivery_address: Optional[str] = Field(
        default=None,
        description="כתובת היעד של המשלוח, לא כתובת הספק",
        examples=["רחוב הבנאים 12, תל אביב"]
    )
    line_items: list[LineItem] = Field(
        default_factory=list,
        description=(
            "פירוט כל הפריטים שנשלחו. "
            "חלץ תיאור, כמות, יחידה ומספר סידורי אם קיים. "
            "אין מחירים בתעודת משלוח – השאר unit_price ו-subtotal ריקים"
        ),
        examples=[
            [
                {
                    "description": "תערובת בטון C30",
                    "quantity": 192.0,
                    "unit": "טון",
                    "serial_number": "BT-9921",
                    "status": "נשלח"
                },
                {
                    "description": "שקי מלט",
                    "quantity": 50.0,
                    "unit": "יח'",
                    "status": "חלקי משלוח"
                },
            ]
        ]
    )
    receiver_name: Optional[str] = Field(
        default=None,
        description="שם מקבל המשלוח בשטח",
        examples=["יוסי כהן", "מחסן מרכזי"]
    )
    receiver_signed: Optional[bool] = Field(
        default=None,
        description="האם יש חתימת מקבל על המסמך. true אם חתום, false אם לא",
        examples=[True, False]
    )
    logistics_notes: Optional[str] = Field(
        default=None,
        description="הערות לוגיסטיות כמו דרך משלוח, מצב הפריטים, או הערות על משלוח חלקי",
        examples=["חלקי משלוח – יתרה תסופק בשבוע הבא", "נמסר במחסן מרכזי"]
    )

    @field_validator("line_items")
    @classmethod
    def validate_line_items(cls, value: list[LineItem]) -> list[LineItem]:
        if not value:
            raise ValueError("line_items cannot be empty in a delivery note")

        items_with_price = [
            item.description
            for item in value
            if item.unit_price is not None or item.subtotal is not None
        ]
        if items_with_price:
            raise ValueError(
                f"Pricing fields (unit_price, subtotal) are not allowed in delivery notes. "
                f"Items with prices found: {items_with_price}"
            )

        return value