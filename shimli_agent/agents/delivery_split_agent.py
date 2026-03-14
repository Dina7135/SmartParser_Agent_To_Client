import json
import re
import time
from dataclasses import dataclass

from exceptions.custom_exceptions import (
    AgentProcessingError,
    DocumentParsingError,
    LLMConnectionError,
)
from models.document_reference import DocumentReference
from models.split_result import SplitResult
from services.llm_service import LLMService
from utils.logger import logger


@dataclass(frozen=True)
class DeliverySplitResult:
    splits: list[SplitResult]
    raw_response: str
    processing_time: float
    used_emergency_prompt: bool = False


class DeliverySplitAgent:
    """
    Identifies boundaries between delivery notes inside a consolidated invoice PDF.

    Does NOT extract field data — returns a split map only.
    Each SplitResult contains the page range and document number of one delivery note.

    If primary prompt (delivery_split.md) fails,
    falls back to split_emergency.md before raising.

    Called by ExtractionPipeline when document_type == DocumentType.CONSOLIDATED_INVOICE.
    """

    _PRIMARY_PROMPT   = "delivery_split"
    _EMERGENCY_PROMPT = "split_emergency"

    def __init__(self, llm_service: LLMService) -> None:
        self._llm_service = llm_service
        self._agent_name  = self.__class__.__name__

    def process(self, reference: DocumentReference) -> DeliverySplitResult:
        logger.info(f"[{reference.id}] {self._agent_name} started")
        start_time = time.monotonic()

        try:
            splits, raw, used_emergency = self._call_with_fallback(reference)
            processing_time = time.monotonic() - start_time

            logger.info(
                f"[{reference.id}] {self._agent_name} found {len(splits)} split(s) "
                f"in {processing_time:.2f}s"
                + (" [emergency prompt used]" if used_emergency else "")
            )

            return DeliverySplitResult(
                splits=splits,
                raw_response=raw,
                processing_time=processing_time,
                used_emergency_prompt=used_emergency,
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

    def _call_with_fallback(
        self,
        reference: DocumentReference,
    ) -> tuple[list[SplitResult], str, bool]:
        last_error: Exception | None = None

        for used_emergency, prompt_name in [
            (False, self._PRIMARY_PROMPT),
            (True,  self._EMERGENCY_PROMPT),
        ]:
            try:
                raw    = self._llm_service.call(
                    reference=reference,
                    prompt_name=prompt_name,
                )
                splits = self._parse(raw, reference)

                if not splits:
                    raise DocumentParsingError(
                        message="Split returned empty list — no delivery notes identified",
                        file_name=reference.original_name,
                    )

                return splits, raw, used_emergency

            except LLMConnectionError:
                raise

            except (DocumentParsingError, ValueError) as e:
                last_error = e
                if not used_emergency:
                    logger.warning(
                        f"[{reference.id}] Primary split prompt failed: {e}. "
                        f"Falling back to emergency prompt."
                    )

        raise AgentProcessingError(
            message=f"Both primary and emergency split prompts failed: {last_error}",
            file_name=reference.original_name,
        )

    def _parse(
        self,
        raw_response: str,
        reference: DocumentReference,
    ) -> list[SplitResult]:
        match = re.search(r"\[.*\]", raw_response, re.DOTALL)
        if not match:
            raise DocumentParsingError(
                message=f"No JSON array found in response: {raw_response[:200]}",
                file_name=reference.original_name,
            )

        try:
            data = json.loads(match.group())
        except json.JSONDecodeError as e:
            raise DocumentParsingError(
                message=f"Invalid JSON array from model: {e}",
                file_name=reference.original_name,
            ) from e

        try:
            return [SplitResult.model_validate(item) for item in data]
        except Exception as e:
            raise DocumentParsingError(
                message=f"SplitResult validation failed: {e}",
                file_name=reference.original_name,
            ) from e