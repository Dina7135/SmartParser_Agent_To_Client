from models.credit_note_model import CreditNoteModel
from validators.constants import VAT_MATH_TOLERANCE
from validators.models import CheckResult
from validators.utils import failed, passed, warning


def validate_credit_note(doc: CreditNoteModel) -> list[CheckResult]:
    checks: list[CheckResult] = []
    checks.extend(_check_total_negative(doc.total_amount))
    checks.extend(_check_credit_reason(getattr(doc, "credit_reason", None)))
    checks.extend(_check_vat_subtotal_same_sign(doc.subtotal, doc.vat_amount))
    checks.extend(_check_vat_math(doc.subtotal, doc.vat_amount, doc.total_amount))
    checks.extend(_check_vat_ratio(doc.subtotal, doc.vat_amount,
                                   getattr(doc, "vat_percent", None)))
    return checks


def _check_total_negative(total_amount) -> list[CheckResult]:
    if total_amount is not None and total_amount >= 0:
        return [failed("credit_total_negative",
                       f"total_amount {total_amount} must be negative", "total_amount")]
    return [passed("credit_total_negative", "total_amount")]


def _check_credit_reason(credit_reason) -> list[CheckResult]:
    if not credit_reason:
        return [warning("credit_reason_present",
                        "credit_reason is null — reason for credit is unknown",
                        "credit_reason")]
    return [passed("credit_reason_present", "credit_reason")]


def _check_vat_subtotal_same_sign(subtotal, vat_amount) -> list[CheckResult]:
    if subtotal is None or vat_amount is None:
        return []
    if (subtotal >= 0) != (vat_amount >= 0):
        return [warning("credit_vat_subtotal_same_sign",
                        f"subtotal ({subtotal}) and vat_amount ({vat_amount}) have different signs",
                        "vat_amount")]
    return [passed("credit_vat_subtotal_same_sign", "vat_amount")]


def _check_vat_math(subtotal, vat_amount, total_amount) -> list[CheckResult]:
    if any(v is None for v in [subtotal, vat_amount, total_amount]):
        return []
    diff = abs((subtotal + vat_amount) - total_amount)
    if diff > VAT_MATH_TOLERANCE:
        return [warning("credit_vat_math",
                        f"subtotal({subtotal}) + vat({vat_amount}) = "
                        f"{subtotal + vat_amount:.2f} ≠ total({total_amount}) — diff={diff:.2f} ₪",
                        "total_amount")]
    return [passed("credit_vat_math", "total_amount")]


def _check_vat_ratio(subtotal, vat_amount, vat_percent) -> list[CheckResult]:
    if any(v is None for v in [subtotal, vat_amount, vat_percent]):
        return []
    sub_abs = abs(subtotal)
    vat_abs = abs(vat_amount)
    if sub_abs <= 0:
        return []
    expected = vat_percent / 100
    actual   = vat_abs / sub_abs
    if actual < 0:
        return [failed("credit_vat_ratio", "vat_ratio is negative — impossible", "vat_amount")]
    if actual > expected + 0.01:
        return [failed("credit_vat_ratio",
                       f"vat_ratio {actual:.2%} exceeds declared {vat_percent}%", "vat_amount")]
    if actual < expected - 0.01:
        return [warning("credit_vat_ratio",
                        f"vat_ratio {actual:.2%} < declared {vat_percent}% "
                        f"— may be mixed/exempt VAT", "vat_amount")]
    return [passed("credit_vat_ratio", "vat_amount")]