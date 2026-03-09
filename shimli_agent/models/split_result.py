from enum import Enum

from pydantic import BaseModel, field_validator, model_validator

from models.base_document import DocumentType
from models.document_reference import DocumentReference


class SplitMethod(str, Enum):
    PRIMARY = "primary"
    EMERGENCY = "emergency"
    MANUAL_REQUIRED = "manual_required"


class SplitPart(BaseModel):
    """חלק אחד מתשובת Claude — טווח עמודים וסוג מסמך."""
    type: DocumentType
    start: int  # 1-indexed
    end: int    # 1-indexed

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: DocumentType) -> DocumentType:
        allowed = {
            DocumentType.INVOICE,
            DocumentType.DELIVERY_NOTE,
            DocumentType.CREDIT_NOTE,
        }
        if v not in allowed:
            raise ValueError(f"SplitPart type must be one of {allowed}, got: {v}")
        return v

    @model_validator(mode="after")
    def validate_range(self) -> "SplitPart":
        if self.end < self.start:
            raise ValueError(f"end ({self.end}) must be >= start ({self.start})")
        return self


class SplitOutput(BaseModel):
    """קובץ אחד שנוצר בפועל לאחר החיתוך."""
    reference: DocumentReference
    doc_type: DocumentType
    page_start: int
    page_end: int

    model_config = {"arbitrary_types_allowed": True}

    @model_validator(mode="after")
    def validate_pages(self) -> "SplitOutput":
        if self.page_end < self.page_start:
            raise ValueError(
                f"page_end ({self.page_end}) must be >= page_start ({self.page_start})"
            )
        return self


class SplitResult(BaseModel):
    """התשובה הסופית המלאה מ-splitter_service."""
    outputs: list[SplitOutput]
    original_id: str
    confidence: float
    method: SplitMethod
    total_pages: int
    reason: str | None = None

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"confidence must be between 0 and 1, got: {v}")
        return v