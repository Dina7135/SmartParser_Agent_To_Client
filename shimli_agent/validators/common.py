from datetime import date
from typing import Union

from models.credit_note_model import CreditNoteModel
from models.delivery_note_model import DeliveryNoteModel
from models.invoice_model import InvoiceModel
from validators.constants import FUZZY_MATCH_THRESHOLD, MAX_DOCUMENT_AGE_YEARS
from validators.models import CheckResult
from validators.utils import failed, fuzzy_ratio, normalize_company_name, passed, warning

_EXPECTED_CUSTOMER = "בנסון נ.מ.ג נדל״ן"
_EXPECTED_CUSTOMER_NORMALIZED = normalize_company_name(_EXPECTED_CUSTOMER)

AnyDocument = Union[InvoiceModel, DeliveryNoteModel, CreditNoteModel]


def validate_common_fields(doc: AnyDocument) -> list[CheckResult]:
    checks: list[CheckResult] = []
    checks.extend(_check_document_number(doc.document_number))
    checks.extend(_check_document_date(doc.document_date))
    checks.extend(_check_supplier_name(doc.supplier_name))
    checks.extend(_check_customer_name(doc.customer_name))

    if isinstance(doc, (InvoiceModel, CreditNoteModel)):
        checks.extend(_check_total_amount(doc.total_amount))

    return checks


def _check_document_number(document_number) -> list[CheckResult]:
    if not document_number:
        return [failed("document_number_present", "document_number is null", "document_number")]
    if len(document_number.strip()) < 3:
        return [warning("document_number_length",
                        f"document_number '{document_number}' is suspiciously short",
                        "document_number")]
    return [passed("document_number_present", "document_number")]


def _check_document_date(document_date) -> list[CheckResult]:
    if not document_date:
        return [failed("document_date_present", "document_date is null", "document_date")]

    checks = [passed("document_date_present", "document_date")]
    today  = date.today()

    if document_date > today:
        checks.append(warning("document_date_not_future",
                               f"document_date {document_date} is in the future",
                               "document_date"))
    else:
        checks.append(passed("document_date_not_future", "document_date"))

    cutoff = today.replace(year=today.year - MAX_DOCUMENT_AGE_YEARS)
    if document_date < cutoff:
        checks.append(warning("document_date_not_too_old",
                               f"document_date {document_date} is more than "
                               f"{MAX_DOCUMENT_AGE_YEARS} years ago — possible OCR error",
                               "document_date"))
    else:
        checks.append(passed("document_date_not_too_old", "document_date"))

    return checks


def _check_supplier_name(supplier_name) -> list[CheckResult]:
    if not supplier_name:
        return [failed("supplier_name_present", "supplier_name is null", "supplier_name")]
    return [passed("supplier_name_present", "supplier_name")]


def _check_customer_name(customer_name) -> list[CheckResult]:
    if not customer_name:
        return [failed("customer_name_present", "customer_name is null", "customer_name")]
    ratio = fuzzy_ratio(
        normalize_company_name(customer_name),
        _EXPECTED_CUSTOMER_NORMALIZED,
    )
    if ratio < FUZZY_MATCH_THRESHOLD:
        return [failed("customer_name_benson",
                       f"customer_name '{customer_name}' does not match "
                       f"'בנסון' (similarity={ratio:.0%})",
                       "customer_name")]
    return [passed("customer_name_benson", "customer_name")]


def _check_total_amount(total_amount) -> list[CheckResult]:
    if total_amount is None:
        return [failed("total_amount_present", "total_amount is null", "total_amount")]
    if total_amount == 0:
        return [failed("total_amount_nonzero",
                       "total_amount is 0.00 — likely OCR error", "total_amount")]
    return [passed("total_amount_present", "total_amount")]