from models.base_document import LineItem
from validators.constants import MAX_REASONABLE_QUANTITY
from validators.models import CheckResult
from validators.utils import normalize_item_description, passed, warning


def validate_line_items(
    items: list[LineItem],
    is_invoice: bool = False,
) -> list[CheckResult]:
    checks: list[CheckResult] = []
    checks.extend(_check_negative_subtotals(items, is_invoice))
    checks.extend(_check_quantities(items))
    checks.extend(_check_duplicates(items))
    return checks


def _check_negative_subtotals(items: list[LineItem], is_invoice: bool) -> list[CheckResult]:
    if not is_invoice:
        return []
    neg = [i.description for i in items if i.subtotal is not None and i.subtotal < 0]
    if neg:
        return [warning("item_subtotals_positive",
                        f"Items with negative subtotal (discount rows?): {neg}",
                        "line_items")]
    return [passed("item_subtotals_positive", "line_items")]


def _check_quantities(items: list[LineItem]) -> list[CheckResult]:
    large = [i.description for i in items
             if i.quantity is not None and i.quantity > MAX_REASONABLE_QUANTITY]
    if large:
        return [warning("item_quantities_reasonable",
                        f"Suspiciously large quantities (>{MAX_REASONABLE_QUANTITY}): {large}",
                        "line_items")]
    return [passed("item_quantities_reasonable", "line_items")]


def _check_duplicates(items: list[LineItem]) -> list[CheckResult]:
    seen: set[tuple] = set()
    duplicates: list[str] = []
    for item in items:
        key = (normalize_item_description(item.description), item.quantity)
        if key in seen:
            duplicates.append(item.description)
        else:
            seen.add(key)
    if duplicates:
        return [warning("no_duplicate_items",
                        f"Possible duplicate items (OCR duplication?): {duplicates}",
                        "line_items")]
    return [passed("no_duplicate_items", "line_items")]