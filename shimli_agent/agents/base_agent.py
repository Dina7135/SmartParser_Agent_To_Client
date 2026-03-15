import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Generic, Optional, TypeVar

from exceptions.custom_exceptions import (
    AgentProcessingError,
    DocumentParsingError,
    LLMConnectionError,
)
from models.document_reference import DocumentReference
from services.llm_service import LLMService
from agents.validator_agent import ValidatorAgent
from validators.models import ValidationResult
from config import settings
from utils.logger import logger

T = TypeVar("T")

_REEXTRACT_NOTICE = """
---
REEXTRACTION NOTICE:
A previous extraction of this document was flagged for uncertainty.

The model reported the following issues:
{extraction_notes}

Please re-examine the document carefully with these specific issues in mind.
For each uncertain field: look again before returning null.
If still uncertain after careful review — return null and explain in extraction_notes.
"""

_REEXTRACT_NOTES_FALLBACK = (
    "No specific notes provided — please re-read the entire document carefully."
)


@dataclass(frozen=True)
class AgentResult(Generic[T]):
    model: T
    raw_response: str
    processing_time: float
    attempts: int
    validation: Optional[ValidationResult] = None
    should_reextract: bool = False


class BaseAgent(ABC, Generic[T]):
    """
    Abstract base class for all document extraction agents.

    Each agent is responsible for a single document type.
    Subclasses must implement:
        - prompt_name: the name of the markdown prompt file under prompts/
        - parse: converts a raw dict from Claude into a typed Pydantic model

    Retry logic:
        - On JSON or validation failure → retry with error context
        - On should_reextract=True from Validator → retry with extraction_notes context
        - Maximum attempts: settings.AGENT_MAX_RETRIES (includes reextraction)
        - After max attempts with should_reextract=True → manual review
    """

    MAX_RETRIES: int = settings.AGENT_MAX_RETRIES

    def __init__(self, llm_service: LLMService, validator_agent: ValidatorAgent) -> None:
        self._llm_service = llm_service
        self._validator   = validator_agent
        self._agent_name  = self.__class__.__name__

    @property
    @abstractmethod
    def prompt_name(self) -> str:
        ...

    @abstractmethod
    def parse(self, data: dict[str, Any], reference: DocumentReference) -> T:
        ...

    def validate_model(self, model: T) -> Optional[ValidationResult]:
        return self._validator.validate(model)

    def process(self, reference: DocumentReference) -> AgentResult[T]:
        logger.info(f"[{reference.id}] {self._agent_name} started")
        start_time = time.monotonic()

        try:
            model, raw_response, validation, attempts = self._call_with_retry(reference)
            processing_time = time.monotonic() - start_time

            logger.info(
                f"[{reference.id}] {self._agent_name} finished "
                f"in {processing_time:.2f}s after {attempts} attempt(s)"
            )

            return AgentResult(
                model=model,
                raw_response=raw_response,
                processing_time=processing_time,
                attempts=attempts,
                validation=validation,
                should_reextract=validation.should_reextract if validation else False,
            )

        except (DocumentParsingError, AgentProcessingError):
            raise

        except Exception as e:
            processing_time = time.monotonic() - start_time
            logger.error(
                f"[{reference.id}] {self._agent_name} failed "
                f"after {processing_time:.2f}s: {e}"
            )
            raise AgentProcessingError(
                message=f"{self._agent_name} failed: {e}",
                file_name=reference.original_name,
            ) from e

    def _call_with_retry(
        self,
        reference: DocumentReference,
    ) -> tuple[T, str, Optional[ValidationResult], int]:
        last_error: Exception | None = None
        error_context: str | None    = None
        extraction_notes: str | None = None

        for attempt in range(self.MAX_RETRIES + 1):
            try:
                raw_response = self._llm_service.call(
                    reference=reference,
                    prompt_name=self.prompt_name,
                    system_override=self._build_system_prompt(
                        error_context=error_context,
                        extraction_notes=extraction_notes,
                    ),
                )
                logger.debug(
                    f"[{reference.id}] Raw response attempt {attempt + 1}: {raw_response}"
                )

                data       = self._parse_json(raw_response, reference)
                model      = self.parse(data, reference)
                validation = self.validate_model(model)

                if validation is not None and validation.should_reextract:
                    if attempt < self.MAX_RETRIES:
                        extraction_notes = (
                            getattr(model, "extraction_notes", None)
                            or _REEXTRACT_NOTES_FALLBACK
                        )
                        logger.info(
                            f"[{reference.id}] Reextraction triggered "
                            f"(attempt {attempt + 1}): {extraction_notes}"
                        )
                        continue
                    else:
                        logger.warning(
                            f"[{reference.id}] should_reextract=True after max attempts "
                            f"— sending to manual review"
                        )

                return model, raw_response, validation, attempt + 1

            except (DocumentParsingError, ValueError) as e:
                last_error       = e
                error_context    = str(e)
                extraction_notes = None
                if attempt < self.MAX_RETRIES:
                    logger.warning(
                        f"[{reference.id}] {self._agent_name} attempt {attempt + 1} "
                        f"failed: {e}. Retrying with error context."
                    )
                    continue
                logger.error(
                    f"[{reference.id}] {self._agent_name} all attempts failed: {e}"
                )

            except LLMConnectionError:
                raise

        raise DocumentParsingError(
            message=f"Failed after {self.MAX_RETRIES + 1} attempts: {last_error}",
            file_name=reference.original_name,
        )

    def _build_system_prompt(
        self,
        error_context: str | None,
        extraction_notes: str | None,
    ) -> str | None:
        if extraction_notes:
            return _REEXTRACT_NOTICE.format(extraction_notes=extraction_notes)
        if error_context:
            return (
                f"Your previous response had the following error: {error_context}\n"
                f"Please fix the error and return valid JSON only."
            )
        return None

    def _parse_json(
        self,
        raw_response: str,
        reference: DocumentReference,
    ) -> dict[str, Any]:
        logger.debug(f"[{reference.id}] Parsing JSON from response")

        match = re.search(r"\{.*\}", raw_response, re.DOTALL)
        if not match:
            raise DocumentParsingError(
                message=f"No JSON found in response: {raw_response[:200]}",
                file_name=reference.original_name,
            )

        try:
            return json.loads(match.group())
        except json.JSONDecodeError as e:
            raise DocumentParsingError(
                message=f"Invalid JSON from model: {e}",
                file_name=reference.original_name,
            ) from e
