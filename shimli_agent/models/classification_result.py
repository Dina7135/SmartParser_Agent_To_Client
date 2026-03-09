from pydantic import BaseModel, Field, field_validator

from models.base_document import DocumentType


class TopCandidate(BaseModel):
    doc_type: DocumentType
    confidence: float

    @field_validator("confidence")
    @classmethod
    def confidence_must_be_valid(cls, value: float) -> float:
        if not 0 <= value <= 1:
            raise ValueError(f"confidence must be between 0 and 1, got {value}")
        return value


class ClassificationResult(BaseModel):
    doc_type: DocumentType
    confidence: float
    reason: str
    top_candidates: list[TopCandidate] = Field(default_factory=list)

    @field_validator("confidence")
    @classmethod
    def confidence_must_be_valid(cls, value: float) -> float:
        if not 0 <= value <= 1:
            raise ValueError(f"confidence must be between 0 and 1, got {value}")
        return value

    @field_validator("reason")
    @classmethod
    def reason_must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("reason must not be empty")
        return value.strip()

    @field_validator("top_candidates")
    @classmethod
    def limit_top_candidates(cls, value: list[TopCandidate]) -> list[TopCandidate]:
        return value[:3]