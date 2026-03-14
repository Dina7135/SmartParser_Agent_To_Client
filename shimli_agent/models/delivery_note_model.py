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

    If line_items cannot be extracted → ValidationError → manual_review.
    A delivery note without items has no value for reconciliation.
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
    project_site: list[str] = Field(
        default_factory=list,
        description=(
            "שמות האתרים או הפרויקטים שאליהם מתייחס המשלוח. "
            "חפש בכתובת היעד, בתיאורי הפריטים, ובהערות. "
            "החזר רשימה — פריט אחד לכל אתר"
        ),
        examples=[["אופקים"], ["בני ברק", "רמת גן"]]
    )
    line_items: list[LineItem] = Field(
        default_factory=list,
        description=(
            "פירוט כל הפריטים שנשלחו. "
            "חלץ תיאור, כמות, יחידה ומספר סידורי אם קיים. "
            "אין מחירים בתעודת משלוח – השאר unit_price ו-subtotal ריקים. "
            "שדה חובה — אם לא ניתן לחלץ פריטים, החזר רשימה ריקה "
            "והמערכת תעביר לבדיקה ידנית"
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
        description=(
            "האם יש חתימת מקבל על המסמך. "
            "true אם יש שרבוט או חתימה כלשהי בשדה החתימה, "
            "false אם השדה ריק לחלוטין, "
            "null אם לא ניתן לקבוע"
        ),
        examples=[True, False]
    )
    driver_or_carrier: Optional[str] = Field(
        default=None,
        description=(
            "שם הנהג או חברת ההובלה שביצעה את המשלוח. "
            "עשוי להופיע כ'שם המוביל', 'נהג', או שם חברת השילוח"
        ),
        examples=["טופ קמח מסחר והובלות בע\"מ", "יוסי לוי"]
    )
    vehicle_number: Optional[str] = Field(
        default=None,
        description=(
            "מספר הרכב המשלוח. "
            "רווחים פנימיים יוסרו אוטומטית, מקפים נשמרים"
        ),
        examples=["12-345-67", "101-46-310"]
    )
    order_reference: Optional[str] = Field(
        default=None,
        description=(
            "מספר הזמנה המקושר למשלוח זה. "
            "עשוי להופיע כ'הזמנה', 'מס' הזמנה', או 'אסמכתא'. "
            "משמש להצלבה מול חשבונית מרכזת"
        ),
        examples=["2611702", "NSO2605117"]
    )
    logistics_notes: Optional[str] = Field(
        default=None,
        description=(
            "הערות לוגיסטיות כמו דרך משלוח, מצב הפריטים, "
            "או הערות על משלוח חלקי"
        ),
        examples=["חלקי משלוח – יתרה תסופק בשבוע הבא", "נמסר במחסן מרכזי"]
    )

    @field_validator("line_items")
    @classmethod
    def validate_line_items(cls, value: list[LineItem]) -> list[LineItem]:
        if not value:
            raise ValueError(
                "line_items cannot be empty in a delivery note. "
                "Document will be sent to manual review."
            )

        items_with_price = [
            item.description
            for item in value
            if item.unit_price is not None or item.subtotal is not None
        ]
        if items_with_price:
            raise ValueError(
                f"Pricing fields (unit_price, subtotal) are not allowed "
                f"in delivery notes. Items with prices found: {items_with_price}"
            )

        return value

    @field_validator("project_site")
    @classmethod
    def validate_project_site(cls, value: list[str]) -> list[str]:
        cleaned = [v.strip() for v in value]
        if any(not v for v in cleaned):
            raise ValueError(
                "project_site must not contain empty strings"
            )
        return list(dict.fromkeys(cleaned))

    @field_validator("vehicle_number")
    @classmethod
    def validate_vehicle_number(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        # מסיר רווחים מהצדדים ומהאמצע, שומר מקפים
        return value.strip().replace(" ", "")