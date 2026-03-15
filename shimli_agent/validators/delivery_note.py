from models.delivery_note_model import DeliveryNoteModel
from validators.line_items import validate_line_items
from validators.models import CheckResult
from validators.utils import failed, passed, warning


def validate_delivery_note(doc: DeliveryNoteModel) -> list[CheckResult]:
    if not doc.line_items:
        return [failed("delivery_has_line_items",
                       "line_items is empty — delivery note has no reconciliation value",
                       "line_items")]

    checks = [passed("delivery_has_line_items", "line_items")]
    checks.extend(_check_no_prices(doc.line_items))
    checks.extend(_check_positive_quantities(doc.line_items))
    checks.extend(validate_line_items(doc.line_items, is_invoice=False))
    return checks


def _check_no_prices(items) -> list[CheckResult]:
    priced = [i.description for i in items
              if i.unit_price is not None or i.subtotal is not None]
    if priced:
        return [failed("delivery_no_prices",
                       f"Pricing fields found in delivery note: {priced}", "line_items")]
    return [passed("delivery_no_prices", "line_items")]


def _check_positive_quantities(items) -> list[CheckResult]:
    bad = [i.description for i in items
           if i.quantity is not None and i.quantity <= 0]
    if bad:
        return [warning("delivery_item_quantities_positive",
                        f"Items with non-positive quantity: {bad}", "line_items")]
    return [passed("delivery_item_quantities_positive", "line_items")]
