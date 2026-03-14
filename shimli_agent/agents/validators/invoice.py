from models.invoice_model import InvoiceModel
from validators.constants import ITEMS_SUM_TOLERANCE, VAT_MATH_TOLERANCE
from validators.line_items import validate_line_items
from validators.models import CheckResult
from validators.utils import failed, passed, warning


def validate_invoice(doc: InvoiceModel) -> list[CheckResult]:
    checks: list[CheckResult] = []
    checks.extend(_check_total_positive(doc.total_amount))
    checks.extend(_check_subtotal_positive(doc.subtotal))
    checks.extend(_check_vat_not_negative(doc.vat_amount))
    checks.extend(_check_vat_subtotal_same_sign(doc.subtotal, doc.vat_amount))
    checks.extend(_check_vat_math(doc.subtotal, doc.vat_amount, doc.total_amount))
    checks.extend(_check_vat_ratio(doc.subtotal, doc.vat_amount, doc.vat_percent))
    checks.extend(_check_delivery_refs(doc.delivery_note_references))
    checks.extend(_check_line_items(doc))
    return checks


def _check_total_positive(total_amount) -> list[CheckResult]:
    if total_amount is not None and total_amount <= 0:
        return [failed("invoice_total_positive",
                       f"total_amount {total_amount} must be positive", "total_amount")]
    return [passed("invoice_total_positive", "total_amount")]


def _check_subtotal_positive(subtotal) -> list[CheckResult]:
    if subtotal is not None and subtotal < 0:
        return [failed("invoice_subtotal_positive",
                       f"subtotal {subtotal} is negative — likely OCR error", "subtotal")]
    return [passed("invoice_subtotal_positive", "subtotal")]


def _check_vat_not_negative(vat_amount) -> list[CheckResult]:
    if vat_amount is not None and vat_amount < 0:
        return [failed("invoice_vat_not_negative",
                       f"vat_amount {vat_amount} is negative in an invoice", "vat_amount")]
    return [passed("invoice_vat_not_negative", "vat_amount")]


def _check_vat_subtotal_same_sign(subtotal, vat_amount) -> list[CheckResult]:
    if subtotal is None or vat_amount is None:
        return []
    if (subtotal >= 0) != (vat_amount >= 0):
        return [warning("invoice_vat_subtotal_same_sign",
                        f"subtotal ({subtotal}) and vat_amount ({vat_amount}) have different signs",
                        "vat_amount")]
    return [passed("invoice_vat_subtotal_same_sign", "vat_amount")]


def _check_vat_math(subtotal, vat_amount, total_amount) -> list[CheckResult]:
    if any(v is None for v in [subtotal, vat_amount, total_amount]):
        return []
    diff = abs((subtotal + vat_amount) - total_amount)
    if diff > VAT_MATH_TOLERANCE:
        return [warning("invoice_vat_math",
                        f"subtotal({subtotal}) + vat({vat_amount}) = "
                        f"{subtotal + vat_amount:.2f} ≠ total({total_amount}) — diff={diff:.2f} ₪",
                        "total_amount")]
    return [passed("invoice_vat_math", "total_amount")]


def _check_vat_ratio(subtotal, vat_amount, vat_percent) -> list[CheckResult]:
    if any(v is None for v in [subtotal, vat_amount, vat_percent]):
        return []
    if subtotal <= 0:
        return []
    expected = vat_percent / 100
    actual   = vat_amount / subtotal
    if actual < 0:
        return [failed("invoice_vat_ratio",
                       f"vat_ratio {actual:.4f} is negative — impossible", "vat_amount")]
    if actual > expected + 0.01:
        return [failed("invoice_vat_ratio",
                       f"vat_ratio {actual:.2%} exceeds declared {vat_percent}%", "vat_amount")]
    if actual < expected - 0.01:
        return [warning("invoice_vat_ratio",
                        f"vat_ratio {actual:.2%} < declared {vat_percent}% "
                        f"— may be mixed/exempt VAT", "vat_amount")]
    return [passed("invoice_vat_ratio", "vat_amount")]


def _check_delivery_refs(refs) -> list[CheckResult]:
    if not refs:
        return [warning("invoice_delivery_refs_present",
                        "delivery_note_references is empty — verify this is a service invoice",
                        "delivery_note_references")]
    bad = [r for r in refs if len(r) < 3 or not any(c.isdigit() for c in r)]
    if bad:
        return [
            passed("invoice_delivery_refs_present", "delivery_note_references"),
            warning("invoice_delivery_refs_format",
                    f"Suspicious delivery_note_references: {bad}",
                    "delivery_note_references"),
        ]
    return [passed("invoice_delivery_refs_present", "delivery_note_references")]


def _check_line_items(doc: InvoiceModel) -> list[CheckResult]:
    if not doc.line_items:
        return [warning("invoice_has_line_items", "line_items is empty", "line_items")]

    checks = [passed("invoice_has_line_items", "line_items")]
    checks.extend(validate_line_items(doc.line_items, is_invoice=True))

    item_sum  = sum(i.subtotal for i in doc.line_items
                    if i.subtotal is not None and i.subtotal > 0)
    reference = doc.subtotal if doc.subtotal is not None else doc.total_amount
    if reference is not None and item_sum > 0:
        diff  = abs(item_sum - reference)
        label = "subtotal" if doc.subtotal is not None else "total_amount (subtotal missing)"
        if diff > ITEMS_SUM_TOLERANCE:
            checks.append(warning("invoice_items_sum",
                                   f"Sum of positive item subtotals ({item_sum:.2f}) "
                                   f"differs from {label} ({reference:.2f}) by {diff:.2f} ₪",
                                   "line_items"))
        else:
            checks.append(passed("invoice_items_sum", "line_items"))

    return checks