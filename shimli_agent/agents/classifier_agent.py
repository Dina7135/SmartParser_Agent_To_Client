from typing import Any, Optional

from agents.base_agent import BaseAgent
from exceptions.custom_exceptions import DocumentParsingError
from models.base_document import DocumentType
from models.classification_result import ClassificationResult, TopCandidate
from models.document_reference import DocumentReference
from validators.models import ValidationResult


class ClassifierAgent(BaseAgent[ClassificationResult]):
    """
    Classifies a document into one of the known document types.

    Responsibilities:
        - Send the normalized PDF to Claude with the classify prompt
        - Parse and validate the classification result
        - Return AgentResult[ClassificationResult]

    Not responsible for:
        - Routing decisions (pipeline responsibility)
        - Splitting consolidated invoices (pipeline calls splitter_service)
        - Manual review routing (pipeline responsibility)
        - Updating DocumentReference fields (pipeline responsibility)
    """

    @property
    def prompt_name(self) -> str:
        return "classify"

    def validate_model(self, model: ClassificationResult) -> Optional[ValidationResult]:
        return None

    def parse(
        self,
        data: dict[str, Any],
        reference: DocumentReference,
    ) -> ClassificationResult:
        doc_type       = self._parse_doc_type(data, reference)
        confidence     = self._parse_confidence(data, reference)
        reason         = data.get("reason", "")
        top_candidates = self._parse_top_candidates(data)

        return ClassificationResult(
            doc_type=doc_type,
            confidence=confidence,
            reason=reason,
            top_candidates=top_candidates,
        )

    def _parse_doc_type(
        self,
        data: dict[str, Any],
        reference: DocumentReference,
    ) -> DocumentType:
        try:
            return DocumentType(data["doc_type"])
        except (KeyError, ValueError) as e:
            raise DocumentParsingError(
                message=f"Invalid or missing doc_type in classification response: {e}",
                file_name=reference.original_name,
            ) from e

    def _parse_confidence(
        self,
        data: dict[str, Any],
        reference: DocumentReference,
    ) -> float:
        try:
            return float(data["confidence"])
        except (KeyError, ValueError, TypeError) as e:
            raise DocumentParsingError(
                message=f"Invalid or missing confidence in classification response: {e}",
                file_name=reference.original_name,
            ) from e

    def _parse_top_candidates(
        self,
        data: dict[str, Any],
    ) -> list[TopCandidate]:
        top_candidates: list[TopCandidate] = []
        for candidate in data.get("top_candidates", [])[:3]:
            try:
                top_candidates.append(
                    TopCandidate(
                        doc_type=DocumentType(candidate["doc_type"]),
                        confidence=float(candidate["confidence"]),
                    )
                )
            except (KeyError, ValueError):
                continue
        return top_candidates