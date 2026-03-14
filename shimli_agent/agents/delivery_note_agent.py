from typing import Any

from models.document_reference import DocumentReference
from models.delivery_note_model import DeliveryNoteModel
from agents.base_agent import BaseAgent
from utils.logger import logger


class DeliveryNoteAgent(BaseAgent[DeliveryNoteModel]):
    """
    Extracts structured data from delivery note PDFs.

    Sends the document to Claude using delivery_note.md prompt,
    parses the response into DeliveryNoteModel,
    and validates the result using ValidatorAgent.

    Called by AgentRouter in two cases:
        1. document_type == DocumentType.DELIVERY_NOTE (standalone)
        2. After DeliverySplitAgent splits a consolidated invoice
    """

    @property
    def prompt_name(self) -> str:
        return "delivery_note"

    def parse(self, data: dict[str, Any], reference: DocumentReference) -> DeliveryNoteModel:
        try:
            return DeliveryNoteModel.model_validate(data)
        except Exception as e:
            logger.warning(
                f"[{reference.id}] DeliveryNoteModel validation failed: {e}"
            )
            raise