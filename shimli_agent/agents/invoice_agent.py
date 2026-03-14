from typing import Any

from models.document_reference import DocumentReference
from models.invoice_model import InvoiceModel
from agents.base_agent import BaseAgent
from utils.logger import logger


class InvoiceAgent(BaseAgent[InvoiceModel]):
    """
    Extracts structured data from invoice PDFs.

    Sends the document to Claude using invoice.md prompt,
    parses the response into InvoiceModel,
    and validates the result using ValidatorAgent.

    Called by AgentRouter when document_type == DocumentType.INVOICE.
    """

    @property
    def prompt_name(self) -> str:
        return "invoice"

    def parse(self, data: dict[str, Any], reference: DocumentReference) -> InvoiceModel:
        try:
            return InvoiceModel.model_validate(data)
        except Exception as e:
            logger.warning(
                f"[{reference.id}] InvoiceModel validation failed: {e}"
            )
            raise