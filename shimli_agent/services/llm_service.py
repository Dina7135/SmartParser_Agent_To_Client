import time

from config.settings import (
    DEFAULT_PROVIDER,
    HEBREW_SYSTEM_PROMPT,
    LATENCY_WARNING_THRESHOLD,
    ProviderType,
)
from exceptions.custom_exceptions import LLMConnectionError
from models.document_reference import DocumentReference
from providers.base_provider import BaseProvider
from providers.claude_provider import build_claude_provider
from utils.logger import logger
from utils.prompt_loader import load_prompt


class LLMService:

    def __init__(self, provider: BaseProvider) -> None:
        self._provider = provider

    def call(
        self,
        reference: DocumentReference,
        prompt_name: str,
        system_override: str | None = None,
    ) -> str:
        if not reference.normalized_path or not reference.normalized_path.exists():
            raise LLMConnectionError(
                message="normalized_path is missing or file does not exist.",
                file_name=reference.original_name,
            )

        prompt = load_prompt(prompt_name)
        system = (
        HEBREW_SYSTEM_PROMPT
        if system_override is None
        else f"{HEBREW_SYSTEM_PROMPT}\n\n{system_override}"
        )

        logger.info(f"[{reference.id}] Calling LLM with prompt: {prompt_name}")
        start_time = time.time()

        try:
            raw_response = self._provider.send(
                pdf_path=reference.normalized_path,
                prompt=prompt,
                system_prompt=system,
            )
        except LLMConnectionError:
            raise
        except Exception as e:
            logger.exception(f"[{reference.id}] Unexpected error during LLM call")
            raise LLMConnectionError(
                message=str(e),
                file_name=reference.original_name,
            )

        if not raw_response:
            raise LLMConnectionError(
                message="LLM returned empty response",
                file_name=reference.original_name,
            )

        latency = time.time() - start_time

        if latency > LATENCY_WARNING_THRESHOLD*0.75:
            logger.warning(f"[{reference.id}] LLM latency {latency:.2f}s is close to the {LATENCY_WARNING_THRESHOLD}s limit")

        logger.info(f"[{reference.id}] LLM responded in {latency:.2f}s: {reference.original_name}")

        return raw_response


def build_llm_service() -> LLMService:
    builders = {
        ProviderType.CLAUDE: build_claude_provider,
    }

    try:
        builder = builders[DEFAULT_PROVIDER]
    except KeyError:
        raise LLMConnectionError(
            message=f"Unsupported provider: {DEFAULT_PROVIDER}",
            file_name="llm_service",
        )

    return LLMService(provider=builder())