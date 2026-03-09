from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from config.settings import FINANCIAL_MIN_TOLERANCE, FINANCIAL_TOLERANCE_FACTOR


def money(value: float) -> float:
    return round(value, 2)


def tolerance_for(value: float) -> float:
    return max(FINANCIAL_MIN_TOLERANCE, abs(value) * FINANCIAL_TOLERANCE_FACTOR)


class Currency(str, Enum):
    ILS = "ILS"
    USD = "USD"
    EUR = "EUR"


class DocumentType(str, Enum):
    INVOICE = "invoice"
    CONSOLIDATED_INVOICE = "consolidated_invoice"  # ← להוסיף
    CREDIT_NOTE = "credit_note"
    DELIVERY_NOTE = "delivery_note"
    RECEIPT = "receipt"
    UNKNOWN = "unknown"


class LineItem(BaseModel):
    description: str = Field(
        description="תיאור הפריט או השירות",
        examples=["תערובת בטון C30", "משור גשר 31500", "שירותי פיקוח הנדסי"]
    )
    quantity: float = Field(
        description="כמות יחידות, שלילי מותר בזיכויים",
        examples=[192.0, 1.0, 60.0, -5.0]
    )
    unit: Optional[str] = Field(
        default=None,
        description="יחידת מידה של הפריט",
        examples=["טון", "יח'", "מ״ר", "ק״ג", "מטר"]
    )
    unit_price: Optional[float] = Field(
        default=None,
        description="מחיר ליחידה לפני הנחה ומס",
        examples=[9745.76, 250.0]
    )
    subtotal: Optional[float] = Field(
        default=None,
        description="סכום ביניים לשורה אחרי הנחה לפני מס",
        examples=[9745.76, 500.0]
    )
    discount: Optional[float] = Field(
        default=None,
        description="הנחה בשקלים לשורה זו",
        examples=[100.0, 50.0]
    )
    serial_number: Optional[str] = Field(
        default=None,
        description="מספר סידורי או קוד פריט אם קיים",
        examples=["SN-12345", "BT-9921"]
    )
    status: Optional[str] = Field(
        default=None,
        description="סטטוס הפריט למשל נשלח או חלקי משלוח",
        examples=["נשלח", "חלקי משלוח", "הושלם"]
    )
    item_date: Optional[date] = Field(
        default=None,
        description="תאריך אספקה ספציפי לפריט אם שונה מתאריך המסמך",
    )

    @field_validator("quantity")
    @classmethod
    def quantity_must_not_be_zero(cls, value: float) -> float:
        if value == 0:
            raise ValueError("quantity cannot be zero")
        return value


class PaymentFieldsMixin(BaseModel):
    payment_method: Optional[str] = Field(
        default=None,
        description="אמצעי תשלום",
        examples=["מזומן", "העברה בנקאית", "כרטיס אשראי", "צ׳ק"]
    )
    payment_terms: Optional[str] = Field(
        default=None,
        description="תנאי תשלום",
        examples=["30 יום", "שוטף + 30", "מיידי"]
    )
    payment_date: Optional[date] = Field(
        default=None,
        description="מועד תשלום בפועל או מועד פירעון",
        examples=["2024-02-15"]
    )


class BaseDocument(BaseModel):
    document_type: DocumentType = Field(
        description="סוג המסמך",
        examples=["invoice", "credit_note", "delivery_note", "receipt"]
    )
    document_number: str = Field(
        description="מספר ייחודי של המסמך",
        examples=["חשבונית 2024-001", "ת.משלוח 5521"]
    )
    document_date: date = Field(
        description="תאריך הנפקת המסמך",
        examples=["2024-01-15"]
    )
    currency: Currency = Field(
        default=Currency.ILS,
        description="מטבע המסמך",
        examples=["ILS", "USD"]
    )
    supplier_name: str = Field(
        description="שם הספק או החברה המנפיקה",
        examples=["עולם הכלים בע״מ", "סימנט ישראל"]
    )
    supplier_address: Optional[str] = Field(
        default=None,
        description="כתובת הספק",
        examples=["רחוב הבנאים 12, תל אביב"]
    )
    supplier_phone: Optional[str] = Field(
        default=None,
        description="טלפון הספק",
        examples=["03-1234567"]
    )
    supplier_email: Optional[str] = Field(
        default=None,
        description="דוא״ל הספק",
        examples=["info@supplier.co.il"]
    )
    customer_name: str = Field(
        default="בנסון נ.מ.ג נדל״ן בע״מ",
        description="שם הלקוח מקבל המסמך"
    )
    extraction_notes: Optional[str] = Field(
        default=None,
        description="הערות Claude על שדות לא ברורים או חלקיים במסמך"
    )


class FinancialDocumentBase(PaymentFieldsMixin, BaseDocument):
    line_items: list[LineItem] = Field(
        description="פירוט כל הפריטים מטבלת הפירוט. חלץ את כל השורות כולל עמודת הנחה לכל שורה בנפרד",
        examples=[
            [
                {"description": "תערובת בטון C30", "quantity": 192.0, "unit": "טון", "unit_price": 250.0, "subtotal": 48000.0},
                {"description": "שירותי פיקוח הנדסי", "quantity": 1.0, "unit_price": 3500.0, "subtotal": 3500.0},
            ]
        ]
    )
    subtotal: Optional[float] = Field(
        default=None,
        description="סכום לפני מע״מ",
        examples=[51500.0]
    )
    vat_percent: Optional[float] = Field(
        default=None,
        description="אחוז מע״מ בין 0 ל-100",
        examples=[17.0, 18.0]
    )
    vat_amount: Optional[float] = Field(
        default=None,
        description="סכום מע״מ בשקלים",
        examples=[8755.0]
    )
    total_amount: float = Field(
        description="סכום כולל אחרי מסים והנחות",
        examples=[60255.0]
    )
    total_discount: Optional[float] = Field(
        default=None,
        description="הנחה כוללת על כל המסמך אם קיימת",
        examples=[500.0]
    )

    @field_validator("line_items")
    @classmethod
    def line_items_must_not_be_empty(cls, value: list[LineItem]) -> list[LineItem]:
        if not value:
            raise ValueError("line_items cannot be empty")
        return value

    @field_validator("vat_percent")
    @classmethod
    def vat_percent_must_be_valid(cls, value: Optional[float]) -> Optional[float]:
        if value is not None and not (0 <= value <= 100):
            raise ValueError(f"vat_percent must be between 0 and 100, got {value}")
        return value

    @model_validator(mode="after")
    def validate_financial_consistency(self) -> "FinancialDocumentBase":
        if (
            self.vat_percent is not None
            and self.subtotal is not None
            and self.vat_amount is not None
        ):
            expected_vat = money(self.subtotal * self.vat_percent / 100)
            if abs(expected_vat - money(self.vat_amount)) > tolerance_for(expected_vat):
                raise ValueError(
                    f"vat_amount {self.vat_amount} does not match "
                    f"subtotal {self.subtotal} × vat_percent {self.vat_percent}%"
                )

        if self.subtotal is not None and self.line_items:
            items_with_subtotal = [item for item in self.line_items if item.subtotal is not None]
            if items_with_subtotal:
                calculated_subtotal = money(sum(item.subtotal for item in items_with_subtotal))
                if abs(calculated_subtotal - self.subtotal) > tolerance_for(self.subtotal):
                    raise ValueError(
                        f"sum of line_items subtotals {calculated_subtotal} "
                        f"does not match subtotal {self.subtotal}"
                    )

        if (
            self.subtotal is not None
            and self.vat_amount is not None
            and self.total_amount is not None
        ):
            expected_total = money(self.subtotal + self.vat_amount)
            if abs(expected_total - money(self.total_amount)) > tolerance_for(expected_total):
                raise ValueError(
                    f"total_amount {self.total_amount} does not match "
                    f"subtotal {self.subtotal} + vat_amount {self.vat_amount}"
                )

        return self