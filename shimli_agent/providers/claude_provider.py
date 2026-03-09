import base64
import json
import os
import re
import random
import time
from pathlib import Path

import anthropic

from config.settings import (
    AGENT_MAX_RETRIES,
    CLAUDE_MODEL,
    LATENCY_WARNING_THRESHOLD,
    LLM_TIMEOUT_SECONDS,
    MAX_PDF_SIZE_MB,
    MAX_TOKENS,
    NORMALIZED_MEDIA_TYPE,
    validate_environment,
)
from exceptions.custom_exceptions import DocumentParsingError, LLMConnectionError
from utils.logger import logger

RETRY_BASE_DELAY_SECONDS = 2.0
BUFFER_SIZE_BYTES = 64 * 1024  # 64KB

RETRYABLE_ERRORS = (
    anthropic.RateLimitError,
    anthropic.InternalServerError,
    anthropic.APITimeoutError,
)


class ClaudeProvider:

    def __init__(self, client: anthropic.Anthropic) -> None:
        self._client = client

    def send(self, pdf_path: Path, prompt: str, system_prompt: str = "") -> str:
        self._validate_pdf_size(pdf_path)
        request = self._prepare_request(pdf_path, prompt, system_prompt)
        raw_text = self._send_request_with_retry(request, pdf_path)
        return self._clean_response(raw_text)

    def _prepare_request(
        self, pdf_path: Path, prompt: str, system_prompt: str
    ) -> dict:
        pdf_data = self._encode_pdf(pdf_path)

        request: dict = {
            "model": CLAUDE_MODEL,
            "max_tokens": MAX_TOKENS,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "document",
                            "source": {
                                "type": "base64",
                                "media_type": NORMALIZED_MEDIA_TYPE,
                                "data": pdf_data,
                            },
                        },
                        {
                            "type": "text",
                            "text": prompt,
                        },
                    ],
                }
            ],
        }

        if system_prompt:
            request["system"] = [
                {
                    "type": "text",
                    "text": system_prompt,
                    "cache_control": {"type": "ephemeral"},
                }
            ]

        return request

    def _send_request_with_retry(self, request: dict, pdf_path: Path) -> str:
        """
        Send request to Claude with exponential backoff + jitter retry
        on transient errors (rate limits, server errors, timeouts).
        Non-retryable errors (auth, invalid request) fail immediately.
        Jitter prevents retry storms when multiple requests fail simultaneously.
        """
        last_error: Exception | None = None

        for attempt in range(AGENT_MAX_RETRIES + 1):
            try:
                return self._send_request(request, pdf_path)

            except LLMConnectionError as e:
                last_error = e
                if not self._is_retryable(e) or attempt >= AGENT_MAX_RETRIES:
                    raise

                delay = RETRY_BASE_DELAY_SECONDS * (2 ** attempt) + random.uniform(0, 1)
                logger.warning(
                    f"[{pdf_path.name}] Claude request failed – retrying in {delay:.1f}s",
                    extra={
                        "doc_filename": pdf_path.name,
                        "attempt": attempt + 1,
                        "retry_delay": round(delay, 2),
                        "error": str(e),
                        "error_type": type(e).__name__,
                    },
                )
                time.sleep(delay)

        raise LLMConnectionError(
            message=f"Claude failed after {AGENT_MAX_RETRIES + 1} attempts: {last_error}",
            file_name=str(pdf_path),
        )

    def _send_request(self, request: dict, pdf_path: Path) -> str:
        logger.info(f"Sending document to Claude: {pdf_path.name}")
        start_time = time.monotonic()

        try:
            response = self._client.messages.create(
                **request,
                timeout=LLM_TIMEOUT_SECONDS,
            )
            latency = time.monotonic() - start_time
            self._log_latency(pdf_path, latency)

            if not response.content or len(response.content) == 0:
                raise LLMConnectionError(
                    message="Claude returned an empty response",
                    file_name=str(pdf_path),
                )

            text = response.content[0].text
            if not text:
                raise LLMConnectionError(
                    message="Claude returned an empty text block",
                    file_name=str(pdf_path),
                )

            return text

        except RETRYABLE_ERRORS as e:
            raise LLMConnectionError(
                message=f"Claude transient error: {e}",
                file_name=str(pdf_path),
            ) from e

        except anthropic.APIError as e:
            raise LLMConnectionError(
                message=f"Claude API call failed: {e}",
                file_name=str(pdf_path),
            ) from e

    def _is_retryable(self, error: LLMConnectionError) -> bool:
        """
        Check retryability based on the original cause of the error.
        Uses isinstance on the original exception rather than string matching.
        """
        cause = error.__cause__
        return isinstance(cause, RETRYABLE_ERRORS)

    def _log_latency(self, pdf_path: Path, latency: float) -> None:
        log_data = {
            "doc_filename": pdf_path.name,
            "latency_seconds": round(latency, 2),
        }
        if latency > LATENCY_WARNING_THRESHOLD:
            logger.warning(
                f"[{pdf_path.name}] High latency: {latency:.2f}s "
                f"(threshold: {LATENCY_WARNING_THRESHOLD}s)",
                extra=log_data,
            )
        else:
            logger.info(
                f"[{pdf_path.name}] Claude responded in {latency:.2f}s",
                extra=log_data,
            )

    def _clean_response(self, text: str) -> str:
        """
        Remove markdown code blocks that Claude sometimes adds
        despite being instructed not to.
        e.g. ```json {...} ``` → {...}
        JSON validation is handled downstream by base_agent._parse_json.
        """
        logger.debug(f"Raw response preview: {text[:300]}")
        cleaned = re.sub(r"```(?:json)?\s*|```", "", text)
        return cleaned.strip()

    def _validate_pdf_size(self, pdf_path: Path) -> None:
        size_mb = pdf_path.stat().st_size / (1024 * 1024)
        if size_mb > MAX_PDF_SIZE_MB:
            raise DocumentParsingError(
                message=f"PDF size {size_mb:.1f}MB exceeds limit of {MAX_PDF_SIZE_MB}MB",
                file_name=str(pdf_path),
            )

    def _encode_pdf(self, pdf_path: Path) -> str:
        """
        Buffered reading (64KB chunks) to avoid memory spikes
        when processing large PDF files.
        """
        chunks: list[bytes] = []
        with open(pdf_path, "rb") as f:
            while chunk := f.read(BUFFER_SIZE_BYTES):
                chunks.append(chunk)
        return base64.standard_b64encode(b"".join(chunks)).decode("utf-8")


def build_claude_provider() -> ClaudeProvider:
    validate_environment()
    api_key = os.getenv("CLAUDE_API_KEY")
    if not api_key:
        raise ValueError("CLAUDE_API_KEY is not set")
    client = anthropic.Anthropic(api_key=api_key, timeout=LLM_TIMEOUT_SECONDS)
    return ClaudeProvider(client=client)