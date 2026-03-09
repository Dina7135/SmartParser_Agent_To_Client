import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from exceptions.custom_exceptions import (
    AgentProcessingError,
    DocumentParsingError,
    LLMConnectionError,
)
from models.document_reference import DocumentReference
from services.llm_service import LLMService
from config import settings
from utils.logger import logger

T = TypeVar("T")


@dataclass(frozen=True)
class AgentResult(Generic[T]):
    model: T
    raw_response: str
    processing_time: float


class BaseAgent(ABC, Generic[T]):
    """
    Abstract base class for all document extraction agents.

    Each agent is responsible for a single document type.
    Subclasses must implement:
        - prompt_name: the name of the markdown prompt file under prompts/
        - parse: converts a raw dict from Claude into a typed Pydantic model

    Retry logic is built in: on JSON or validation failure,
    Claude is retried once with the error message as context.
    """

    MAX_RETRIES: int = settings.AGENT_MAX_RETRIES

    def __init__(self, llm_service: LLMService) -> None:
        self._llm_service = llm_service
        self._agent_name = self.__class__.__name__

    @property
    @abstractmethod
    def prompt_name(self) -> str:
        ...

    @abstractmethod
    def parse(self, data: dict[str, Any]) -> T:
        ...

    def process(self, reference: DocumentReference) -> AgentResult[T]:
        logger.info(f"[{reference.id}] {self._agent_name} started")
        start_time = time.monotonic()

        try:
            model, raw_response = self._call_with_retry(reference)
            processing_time = time.monotonic() - start_time
            logger.info(
                f"[{reference.id}] {self._agent_name} finished in {processing_time:.2f}s"
            )
            return AgentResult(
                model=model,
                raw_response=raw_response,
                processing_time=processing_time,
            )

        except (DocumentParsingError, AgentProcessingError):
            raise

        except Exception as e:
            processing_time = time.monotonic() - start_time
            logger.error(
                f"[{reference.id}] {self._agent_name} failed after {processing_time:.2f}s: {e}"
            )
            raise AgentProcessingError(
                message=f"{self._agent_name} failed: {e}",
                file_name=reference.original_name,
            ) from e

    def _call_with_retry(self, reference: DocumentReference) -> tuple[T, str]:
        last_error: Exception | None = None
        error_context: str | None = None

        for attempt in range(self.MAX_RETRIES + 1):
            try:
                raw_response = self._llm_service.call(
                    reference=reference,
                    prompt_name=self.prompt_name,
                    system_override=self._build_system_with_context(error_context),
                )
                logger.debug(
                    f"[{reference.id}] Raw response attempt {attempt + 1}: {raw_response}"
                )

                data = self._parse_json(raw_response, reference)
                model = self.parse(data, reference)
                return model, raw_response

            except (DocumentParsingError, ValueError) as e:
                last_error = e
                error_context = str(e)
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

    def _build_system_with_context(self, error_context: str | None) -> str | None:
        if not error_context:
            return None
        return (
            f"Your previous response had the following error: {error_context}\\n"
            f"Please fix the error and return valid JSON only."
        )

    def _parse_json(
        self, raw_response: str, reference: DocumentReference
    ) -> dict[str, Any]:
        logger.debug(f"[{reference.id}] Parsing JSON from response")

        # Known limitation: greedy regex may match across multiple JSON objects.
        # Sufficient for MVP since system prompt enforces single JSON response.
        # Future: replace with proper JSON parser.
        match = re.search(r"\{.*\}", raw_response, re.DOTALL)
        if not match:
            raise DocumentParsingError(
                message=f"No JSON found in response: {raw_response[:200]}",
                file_name=reference.original_name,
            )

        json_text = match.group()

        try:
            return json.loads(json_text)
        except json.JSONDecodeError as e:
            raise DocumentParsingError(
                message=f"Invalid JSON from model: {e}",
                file_name=reference.original_name,
            ) from e