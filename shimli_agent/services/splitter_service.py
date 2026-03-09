import json
import shutil
from datetime import datetime
from pathlib import Path

import pypdf

from config import settings
from models.base_document import DocumentType
from models.document_reference import DocumentReference, ProcessingStatus
from models.split_result import SplitMethod, SplitOutput, SplitPart, SplitResult
from services.llm_service import LLMService
from utils.logger import get_logger
from utils.prompt_loader import PromptLoader

logger = get_logger(__name__)


class SplitError(Exception):
    pass


class SplitterService:

    def __init__(self, llm_service: LLMService, prompt_loader: PromptLoader) -> None:
        self._llm = llm_service
        self._prompts = prompt_loader

    # ------------------------------------------------------------------ #
    #  Public                                                              #
    # ------------------------------------------------------------------ #

    def split(self, reference: DocumentReference) -> SplitResult:
        doc_path = reference.normalized_path or reference.path
        total_pages = self._get_total_pages(doc_path)

        logger.info(
            "split_started",
            document_id=reference.id,
            original_name=reference.original_name,
            total_pages=total_pages,
        )

        if total_pages > settings.MAX_SPLIT_PAGES:
            self._handle_manual_required(reference, total_pages, reason="document_too_large")
            raise SplitError(
                f"Document {reference.original_name!r} has {total_pages} pages, "
                f"max allowed is {settings.MAX_SPLIT_PAGES}."
            )

        result = self._try_primary(reference, doc_path, total_pages)
        if result:
            return result

        if settings.ENABLE_EMERGENCY_SPLIT:
            result = self._try_emergency(reference, doc_path, total_pages)
            if result:
                return result

        self._handle_manual_required(reference, total_pages, reason="split_failed")
        raise SplitError(
            f"Could not split {reference.original_name!r} "
            "after primary and emergency attempts."
        )

    # ------------------------------------------------------------------ #
    #  Split Attempts                                                      #
    # ------------------------------------------------------------------ #

    def _try_primary(
        self,
        reference: DocumentReference,
        doc_path: Path,
        total_pages: int,
    ) -> SplitResult | None:
        try:
            prompt = self._prompts.load(settings.SPLIT_PROMPT)
            raw = self._llm.send(prompt=prompt, file_path=doc_path)
            data = self._parse_json(raw)

            confidence = float(data.get("confidence", 0.0))
            reason = str(data.get("reason", ""))
            reported_pages = int(data.get("total_pages", total_pages))

            if reported_pages != total_pages:
                logger.warning(
                    "split_total_pages_mismatch",
                    document_id=reference.id,
                    reported=reported_pages,
                    actual=total_pages,
                )

            if confidence < settings.SPLIT_MIN_CONFIDENCE:
                logger.warning(
                    "split_low_confidence",
                    document_id=reference.id,
                    confidence=confidence,
                )
                return None

            parts = self._parse_parts(data)
            self._validate_parts(parts, total_pages)
            return self._build_result(
                reference, doc_path, parts, confidence, reason,
                total_pages, SplitMethod.PRIMARY,
            )

        except SplitError:
            raise
        except Exception as exc:
            logger.warning(
                "split_primary_failed",
                document_id=reference.id,
                error=str(exc),
            )
            return None

    def _try_emergency(
        self,
        reference: DocumentReference,
        doc_path: Path,
        total_pages: int,
    ) -> SplitResult | None:
        logger.warning(
            "split_low_confidence",
            document_id=reference.id,
            reason="falling_back_to_emergency",
        )
        logger.info("split_emergency_prompt_used", document_id=reference.id)

        try:
            prompt = self._prompts.load(settings.SPLIT_EMERGENCY_PROMPT)
            prompt = prompt.replace("{total_pages}", str(total_pages))
            raw = self._llm.send(prompt=prompt, file_path=doc_path)
            data = self._parse_json(raw)

            last_invoice_page = int(data.get("last_invoice_page", 0))
            confidence = float(data.get("confidence", 0.0))
            reason = str(data.get("reason", "emergency split"))

            if not 1 <= last_invoice_page <= total_pages:
                logger.warning(
                    "split_emergency_invalid_page",
                    document_id=reference.id,
                    last_invoice_page=last_invoice_page,
                    total_pages=total_pages,
                )
                return None

            if confidence < settings.SPLIT_MIN_CONFIDENCE:
                logger.warning(
                    "split_emergency_low_confidence",
                    document_id=reference.id,
                    confidence=confidence,
                )
                return None

            parts = self._build_emergency_parts(last_invoice_page, total_pages)
            self._validate_parts(parts, total_pages)
            return self._build_result(
                reference, doc_path, parts, confidence, reason,
                total_pages, SplitMethod.EMERGENCY,
            )

        except SplitError:
            raise
        except Exception as exc:
            logger.warning(
                "split_emergency_failed",
                document_id=reference.id,
                error=str(exc),
            )
            return None

    # ------------------------------------------------------------------ #
    #  Build                                                               #
    # ------------------------------------------------------------------ #

    def _build_result(
        self,
        reference: DocumentReference,
        doc_path: Path,
        parts: list[SplitPart],
        confidence: float,
        reason: str,
        total_pages: int,
        method: SplitMethod,
    ) -> SplitResult:
        outputs = self._cut_all(doc_path, parts, reference)
        result = SplitResult(
            outputs=outputs,
            original_id=reference.id,
            confidence=confidence,
            method=method,
            total_pages=total_pages,
            reason=reason,
        )
        self._save_split_metadata(reference, result)
        logger.info(
            "split_success",
            document_id=reference.id,
            method=method.value,
            confidence=confidence,
            parts=len(outputs),
        )
        return result

    @staticmethod
    def _build_emergency_parts(
        last_invoice_page: int,
        total_pages: int,
    ) -> list[SplitPart]:
        return [
            SplitPart(type=DocumentType.INVOICE, start=1, end=last_invoice_page),
            SplitPart(type=DocumentType.DELIVERY_NOTE, start=last_invoice_page + 1, end=total_pages),
        ]

    # ------------------------------------------------------------------ #
    #  Validation                                                          #
    # ------------------------------------------------------------------ #

    def _validate_parts(self, parts: list[SplitPart], total_pages: int) -> None:
        if len(parts) > settings.MAX_SPLIT_PARTS:
            raise SplitError(
                f"Too many parts: {len(parts)}, max allowed is {settings.MAX_SPLIT_PARTS}."
            )

        for part in parts:
            if part.start < 1 or part.end > total_pages:
                raise SplitError(
                    f"Part {part.type.value!r} out of bounds: "
                    f"pages {part.start}–{part.end}, document has {total_pages} pages."
                )

        self._validate_no_gaps(parts, total_pages)

    @staticmethod
    def _validate_no_gaps(parts: list[SplitPart], total_pages: int) -> None:
        covered: set[int] = set()
        for part in parts:
            covered.update(range(part.start, part.end + 1))

        missing = set(range(1, total_pages + 1)) - covered
        if missing:
            raise SplitError(
                f"Pages not covered by any part: {sorted(missing)}."
            )

    # ------------------------------------------------------------------ #
    #  PDF Cutting                                                         #
    # ------------------------------------------------------------------ #

    def _cut_all(
        self,
        doc_path: Path,
        parts: list[SplitPart],
        reference: DocumentReference,
    ) -> list[SplitOutput]:
        return [self._cut_single(doc_path, part, reference) for part in parts]

    def _cut_single(
        self,
        doc_path: Path,
        part: SplitPart,
        reference: DocumentReference,
    ) -> SplitOutput:
        output_path = self._resolve_output_path(reference.id, part.type)
        tmp_path = output_path.with_suffix(".tmp")

        reader = pypdf.PdfReader(str(doc_path))
        writer = pypdf.PdfWriter()

        for page_num in range(
            self._to_zero_indexed(part.start),
            self._to_zero_indexed(part.end) + 1,
        ):
            writer.add_page(reader.pages[page_num])

        with open(tmp_path, "wb") as f:
            writer.write(f)

        tmp_path.rename(output_path)

        if not output_path.exists() or output_path.stat().st_size == 0:
            raise SplitError(f"Cut file is empty or missing: {output_path}")

        logger.info(
            "split_cut_success",
            document_id=reference.id,
            doc_type=part.type.value,
            pages=f"{part.start}-{part.end}",
            path=str(output_path),
        )

        new_reference = DocumentReference(
            path=output_path,
            original_name=output_path.name,
            doc_type=part.type.value,
            parent_id=reference.id,
            status=ProcessingStatus.PENDING,
        )

        return SplitOutput(
            reference=new_reference,
            doc_type=part.type,
            page_start=part.start,
            page_end=part.end,
        )

    # ------------------------------------------------------------------ #
    #  Metadata                                                            #
    # ------------------------------------------------------------------ #

    def _save_split_metadata(
        self,
        reference: DocumentReference,
        result: SplitResult,
    ) -> None:
        metadata = {
            "original_id": reference.id,
            "original_name": reference.original_name,
            "method": result.method.value,
            "confidence": result.confidence,
            "reason": result.reason,
            "total_pages": result.total_pages,
            "timestamp": datetime.now().isoformat(),
            "parts": [
                {
                    "doc_type": o.doc_type.value,
                    "page_start": o.page_start,
                    "page_end": o.page_end,
                    "file": o.reference.original_name,
                }
                for o in result.outputs
            ],
        }
        metadata_path = settings.SPLITS_DIR / f"{reference.id}_split.json"
        metadata_path.write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _handle_manual_required(
        self,
        reference: DocumentReference,
        total_pages: int,
        reason: str,
    ) -> None:
        reference.status = ProcessingStatus.PENDING_MANUAL_SPLIT
        reference.error_message = reason

        context = {
            "reason": reason,
            "document_id": reference.id,
            "original_name": reference.original_name,
            "total_pages": total_pages,
            "timestamp": datetime.now().isoformat(),
            "prompt_version": "split_v1",
        }
        context_path = settings.MANUAL_REVIEW_DIR / f"{reference.id}_context.json"
        context_path.write_text(
            json.dumps(context, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        source = reference.normalized_path or reference.path
        shutil.copy2(source, settings.MANUAL_REVIEW_DIR / reference.original_name)

        logger.error(
            "split_failed_manual_required",
            document_id=reference.id,
            original_name=reference.original_name,
            reason=reason,
        )

    # ------------------------------------------------------------------ #
    #  Static Helpers                                                      #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _to_zero_indexed(page: int) -> int:
        return page - 1

    @staticmethod
    def _get_total_pages(doc_path: Path) -> int:
        return len(pypdf.PdfReader(str(doc_path)).pages)

    @staticmethod
    def _resolve_output_path(document_id: str, doc_type: DocumentType) -> Path:
        slug = doc_type.value.replace("_", "")
        return settings.SPLITS_DIR / f"{document_id}_{slug}.pdf"

    @staticmethod
    def _parse_json(raw: str) -> dict:
        import re
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            raise SplitError(f"No JSON found in LLM response: {raw[:200]!r}")
        return json.loads(match.group())

    @staticmethod
    def _parse_parts(data: dict) -> list[SplitPart]:
        raw_parts = data.get("parts", [])
        if not raw_parts:
            raise SplitError("LLM response contains no parts.")
        return [
            SplitPart(
                type=DocumentType(p["type"]),
                start=int(p["start"]),
                end=int(p["end"]),
            )
            for p in raw_parts
        ]