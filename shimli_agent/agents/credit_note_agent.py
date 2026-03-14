from typing import Any

from models.document_reference import DocumentReference
from models.credit_note_model import CreditNoteModel
from agents.base_agent import BaseAgent
from utils.logger import logger


class CreditNoteAgent(BaseAgent[CreditNoteModel]):
    """
    Extracts structured data from credit note PDFs.

    Sends the document to Claude using credit_note.md prompt,
    parses the response into CreditNoteModel,
    and validates the result using ValidatorAgent.

    Called by AgentRouter when document_type == DocumentType.CREDIT_NOTE.

    Note: total_amount, subtotal, and vat_amount are expected negative.
    If Claude returns positive values — ValidatorAgent flags FAILED
    and BaseAgent retries with error context.
    """

    @property
    def prompt_name(self) -> str:
        return "credit_note"

    def parse(self, data: dict[str, Any], reference: DocumentReference) -> CreditNoteModel:
        try:
            return CreditNoteModel.model_validate(data)
        except Exception as e:
            logger.warning(
                f"[{reference.id}] CreditNoteModel validation failed: {e}"
            )
            raise