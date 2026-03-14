import re
from typing import Optional
from validators.models import CheckResult
from rapidfuzz import fuzz
from validators.constants import COMPANY_SUFFIXES, REEXTRACT_TRIGGERS, WARNING_WEIGHT, FAILED_WEIGHT


def normalize_company_name(name: Optional[str]) -> str:
    if not name:
        return ""
    result = name.lower()
    for suffix in COMPANY_SUFFIXES:
        result = re.sub(suffix, "", result, flags=re.IGNORECASE)
    result = re.sub(r"[^\w\s]", " ", result)
    return re.sub(r"\s+", " ", result).strip()


def normalize_item_description(desc: Optional[str]) -> str:
    if not desc:
        return ""
    result = desc.lower().strip()
    result = re.sub(r"[^\w\s]", " ", result)
    return re.sub(r"\s+", " ", result).strip()


def fuzzy_ratio(a: str, b: str) -> float:
    return fuzz.ratio(a, b) / 100.0

def should_reextract(extraction_notes: Optional[str]) -> bool:
    if not extraction_notes:
        return False
    notes_lower = extraction_notes.lower()
    return any(trigger in notes_lower for trigger in REEXTRACT_TRIGGERS)


def compute_confidence(checks: list[CheckResult]) -> float:
    warnings = sum(1 for c in checks if c.status == "WARNING")
    failures = sum(1 for c in checks if c.status == "FAILED")
    score = 1.0 - (warnings * WARNING_WEIGHT) - (failures * FAILED_WEIGHT)
    return round(max(0.0, score), 2)


def passed(check_name: str, field_name: Optional[str] = None) -> CheckResult:
    return CheckResult(check_name=check_name, status="PASSED", field_name=field_name)


def warning(check_name: str, message: str, field_name: Optional[str] = None) -> CheckResult:
    return CheckResult(check_name=check_name, status="WARNING",
                       field_name=field_name, message=message)


def failed(check_name: str, message: str, field_name: Optional[str] = None) -> CheckResult:
    return CheckResult(check_name=check_name, status="FAILED",
                       field_name=field_name, message=message)