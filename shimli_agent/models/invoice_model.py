from datetime import date
from typing import Optional

from pydantic import Field, field_validator
from models.base_document import DocumentType, FinancialDocumentBase


class InvoiceModel(FinancialDocumentBase):
    document_type: DocumentType = Field(
        default=DocumentType.INVOICE,
        description="סוג המסמך – תמיד invoice עבור חשבונית"
    )
    invoice_date: Optional[date] = Field(
        default=None,
        description=(
            "תאריך חיוב או אספקה אם שונה מתאריך המסמך. "
            "אם יש כמה תאריכים, זהו התאריך הצמוד למספר החשבונית"
        ),
        examples=["2024-01-14"]
    )
    total_amount: float = Field(
        description=(
            "סכום כולל אחרי מסים והנחות. "
            "זהו סה״כ לתשלום של החשבונית הנוכחית בלבד, לא יתרת חשבון"
        ),
        examples=[60255.0, 9745.76]
    )
    allocation_number: Optional[str] = Field(
        default=None,
        description=(
            "מספר הקצאה של רשות המיסים — המספר הארוך שמופיע ליד 'מספר הקצאה'. "
            "שונה מ-document_number שהוא המספר הקצר של החשבונית עצמה"
        ),
        examples=["20260224150518083055055992", "050076785"]
    )
    project_site: list[str] = Field(
        default_factory=list,
        description=(
            "שמות האתרים או הפרויקטים שאליהם מתייחסת החשבונית. "
            "חפש בתיאורי הפריטים, בכותרת, או בהערות. "
            "החזר רשימה — פריט אחד לכל אתר"
        ),
        examples=[["אופקים"], ["בני ברק", "רמת גן"]]
    )
    delivery_note_references: list[str] = Field(
        default_factory=list,
        description=(
            "רשימת מספרי תעודות משלוח המוזכרות בחשבונית. "
            "חפש בכותרת, בתיאורי פריטים, ובהערות. "
            "החזר מספרים בלבד ללא טקסט נוסף"
        ),
        examples=[["14985"], ["21788", "21789", "21790"]]
    )
    purchase_order_number: Optional[str] = Field(
        default=None,
        description=(
            "מספר הזמנת רכש אם מופיע במסמך. "
            "עשוי להופיע כ: הזמנה, הזמנת רכש, מספרכם, אסמ', הזמנתכם, "
            "PO, PO Number, Order Number, Customer Order"
        ),
        examples=["317522", "PO-2024-001"]
    )
    total_weight: Optional[str] = Field(
        default=None,
        description=(
            "משקל כולל של המשלוח אם מופיע מפורשות במסמך. "
            "חלץ כולל יחידת המידה בדיוק כפי שכתוב. "
            "אל תסכם משקלים משורות הפריטים"
        ),
        examples=["8,220 ק״ג", "12.5 טון", "15,540.00"]
    )

    @field_validator("total_amount")
    @classmethod
    def total_amount_must_be_positive(cls, value: float) -> float:
        if value <= 0:
            raise ValueError(
                "total_amount must be positive in an invoice. "
                "For credits use CreditNoteModel"
            )
        return value

    @field_validator("allocation_number")
    @classmethod
    def clean_allocation_number(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        # OCR often introduces spaces and dashes into long numeric sequences
        return value.replace(" ", "").replace("-", "")

    @field_validator("purchase_order_number")
    @classmethod
    def clean_purchase_order_number(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip()

    @field_validator("delivery_note_references")
    @classmethod
    def validate_delivery_note_references(cls, value: list[str]) -> list[str]:
        # If multiple candidate values appear in the document,
        # prefer references closest to the invoice number header area
        cleaned = [v.strip() for v in value if v and v.strip()]
        return list(dict.fromkeys(cleaned))

    @field_validator("project_site")
    @classmethod
    def validate_project_site(cls, value: list[str]) -> list[str]:
        # If multiple candidate values appear in the document,
        # prefer the site name closest to the invoice number
        cleaned = [v.strip() for v in value if v and v.strip()]
        return list(dict.fromkeys(cleaned))


# Financial fields intentionally use float.
# The system extracts data from LLM-generated JSON (Claude),
# and values are for validation/display only.
# No financial calculations are performed here.
# If accounting-grade precision is required in the future,
# switch to Decimal in base_document.