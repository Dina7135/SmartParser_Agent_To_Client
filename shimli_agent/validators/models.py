from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Optional


@dataclass
class CheckResult:
    check_name: str
    status: Literal["PASSED", "WARNING", "FAILED"]
    field_name: Optional[str] = None
    message: Optional[str]   = None


@dataclass
class ValidationResult:
    document_type: str
    document_number: Optional[str]
    overall_status: Literal["PASSED", "WARNING", "FAILED"]
    checks: list[CheckResult]
    confidence_score: float
    validated_at: datetime
    should_reextract: bool