from datetime import datetime
from typing import Union

from models.credit_note_model import CreditNoteModel
from models.delivery_note_model import DeliveryNoteModel
from models.invoice_model import InvoiceModel
from validators.common import validate_common_fields
from validators.credit_note import validate_credit_note
from validators.delivery_note import validate_delivery_note
from validators.invoice import validate_invoice
from validators.models import CheckResult, ValidationResult
from validators.utils import compute_confidence, should_reextract

AnyDocument = Union[InvoiceModel, DeliveryNoteModel, CreditNoteModel]


class ValidatorAgent:

    def validate(self, doc: AnyDocument) -> ValidationResult:
        checks: list[CheckResult] = []
        checks.extend(validate_common_fields(doc))
        checks.extend(self._run_type_checks(doc))

        overall = self._compute_overall(checks)
        extraction_notes = getattr(doc, "extraction_notes", None)

        return ValidationResult(
            document_type=doc.document_type.value,
            document_number=doc.document_number,
            overall_status=overall,
            checks=checks,
            confidence_score=compute_confidence(checks),
            validated_at=datetime.now(),
            should_reextract=should_reextract(extraction_notes),
        )

    def _run_type_checks(self, doc: AnyDocument) -> list[CheckResult]:
        if isinstance(doc, InvoiceModel):
            return validate_invoice(doc)
        if isinstance(doc, CreditNoteModel):
            return validate_credit_note(doc)
        if isinstance(doc, DeliveryNoteModel):
            return validate_delivery_note(doc)
        return []

    @staticmethod
    def _compute_overall(checks: list[CheckResult]) -> str:
        if any(c.status == "FAILED" for c in checks):
            return "FAILED"
        if any(c.status == "WARNING" for c in checks):
            return "WARNING"
        return "PASSED"