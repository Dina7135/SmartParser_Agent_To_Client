import json
import re
import shutil
from datetime import datetime
from pathlib import Path

import pypdf

from config import settings
from models.base_document import DocumentType
from models.document_reference import DocumentReference, ProcessingStatus
from models.split_result import SplitMethod, SplitOutput, SplitPart, SplitResult
from services.llm_service import LLMService
from utils.logger import logger


class SplitError(Exception):
    pass


class SplitterService:

    def __init__(self, llm_service: LLMService) -> None:
        self._llm = llm_service

    # ------------------------------------------------------------------ #
    #  Public                                                              #
    # ------------------------------------------------------------------ #

    def split(self, reference: DocumentReference) -> SplitResult:
        doc_path    = reference.normalized_path or reference.path
        total_pages = self._get_total_pages(doc_path)

        logger.info(
            f"[{reference.id}] split started — "
            f"file={reference.original_name!r} pages={total_pages}"
        )

        if total_pages > settings.MAX_SPLIT_PAGES:
            self._handle_manual_required(reference, total_pages, reason="document_too_large")
            raise SplitError(
                f"Document {reference.original_name!r} has {total_pages} pages, "
                f"max allowed is {settings.MAX_SPLIT_PAGES}."
            )

        result = self._try_primary(reference, total_pages)
        if result:
            return result

        if settings.ENABLE_EMERGENCY_SPLIT:
            result = self._try_emergency(reference, total_pages)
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
        total_pages: int,
    ) -> SplitResult | None:
        try:
            raw  = self._llm.call(reference=reference, prompt_name=settings.SPLIT_PROMPT)
            data = self._parse_json(raw)

            confidence     = float(data.get("confidence", 0.0))
            reason         = str(data.get("reason", ""))
            reported_pages = int(data.get("total_pages", total_pages))

            if reported_pages != total_pages:
                logger.warning(
                    f"[{reference.id}] split page mismatch — "
                    f"reported={reported_pages} actual={total_pages}"
                )

            if confidence < settings.SPLIT_MIN_CONFIDENCE:
                logger.warning(
                    f"[{reference.id}] primary split low confidence={confidence:.2f}"
                )
                return None

            doc_path = reference.normalized_path or reference.path
            parts    = sorted(self._parse_parts(data), key=lambda p: p.start)
            self._validate_parts(parts, total_pages)

            return self._build_result(
                reference, doc_path, parts, confidence, reason,
                total_pages, SplitMethod.PRIMARY,
            )

        except SplitError:
            raise
        except Exception as exc:
            logger.warning(f"[{reference.id}] primary split failed — {exc!r}")
            return None

    def _try_emergency(
        self,
        reference: DocumentReference,
        total_pages: int,
    ) -> SplitResult | None:
        logger.warning(f"[{reference.id}] falling back to emergency split prompt")

        try:
            raw  = self._llm.call(
                reference=reference,
                prompt_name=settings.SPLIT_EMERGENCY_PROMPT,
            )
            data = self._parse_json(raw)

            last_invoice_page = int(data.get("last_invoice_page", 0))
            confidence        = float(data.get("confidence", 0.0))
            reason            = str(data.get("reason", "emergency split"))

            if not 1 <= last_invoice_page <= total_pages:
                logger.warning(
                    f"[{reference.id}] emergency split invalid page "
                    f"last_invoice_page={last_invoice_page} total={total_pages}"
                )
                return None

            if confidence < settings.SPLIT_MIN_CONFIDENCE:
                logger.warning(
                    f"[{reference.id}] emergency split low confidence={confidence:.2f}"
                )
                return None

            doc_path = reference.normalized_path or reference.path
            parts    = sorted(
                self._build_emergency_parts(last_invoice_page, total_pages),
                key=lambda p: p.start,
            )
            self._validate_parts(parts, total_pages)

            return self._build_result(
                reference, doc_path, parts, confidence, reason,
                total_pages, SplitMethod.EMERGENCY,
            )

        except SplitError:
            raise
        except Exception as exc:
            logger.warning(f"[{reference.id}] emergency split failed — {exc!r}")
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
        result  = SplitResult(
            outputs=outputs,
            original_id=reference.id,
            confidence=confidence,
            method=method,
            total_pages=total_pages,
            reason=reason,
        )
        self._save_split_metadata(reference, result)
        logger.info(
            f"[{reference.id}] split success — "
            f"method={method.value} parts={len(outputs)} confidence={confidence:.2f}"
        )
        return result

    @staticmethod
    def _build_emergency_parts(
        last_invoice_page: int,
        total_pages: int,
    ) -> list[SplitPart]:
        return [
            SplitPart(type=DocumentType.INVOICE,       start=1,                     end=last_invoice_page),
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

        self._validate_coverage(parts, total_pages)

    @staticmethod
    def _validate_coverage(parts: list[SplitPart], total_pages: int) -> None:
        seen: set[int] = set()

        for part in parts:
            for page in range(part.start, part.end + 1):
                if page in seen:
                    raise SplitError(
                        f"Page {page} is covered by more than one part — overlap detected."
                    )
                seen.add(page)

        missing = set(range(1, total_pages + 1)) - seen
        if missing:
            raise SplitError(f"Pages not covered by any part: {sorted(missing)}.")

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
        output_path = self._resolve_output_path(reference.id, part)
        tmp_path    = output_path.with_suffix(".tmp")

        try:
            with open(doc_path, "rb") as pdf_file:
                reader = pypdf.PdfReader(pdf_file)
                writer = pypdf.PdfWriter()

                for page_num in range(
                    self._to_zero_indexed(part.start),
                    self._to_zero_indexed(part.end) + 1,
                ):
                    writer.add_page(reader.pages[page_num])

                with open(tmp_path, "wb") as out_file:
                    writer.write(out_file)

            shutil.move(str(tmp_path), str(output_path))

        except Exception:
            if tmp_path.exists():
                tmp_path.unlink()
            raise

        if not output_path.exists() or output_path.stat().st_size == 0:
            raise SplitError(f"Cut file is empty or missing: {output_path}")

        logger.info(
            f"[{reference.id}] cut success — "
            f"type={part.type.value!r} pages={part.start}-{part.end}"
        )

        new_reference = DocumentReference(
            id=f"{reference.id}_{part.type.value}_{part.start}_{part.end}",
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
            "original_id":   reference.id,
            "original_name": reference.original_name,
            "method":        result.method.value,
            "confidence":    result.confidence,
            "reason":        result.reason,
            "total_pages":   result.total_pages,
            "timestamp":     datetime.now().isoformat(),
            "parts": [
                {
                    "doc_type":   o.doc_type.value,
                    "page_start": o.page_start,
                    "page_end":   o.page_end,
                    "file":       o.reference.original_name,
                }
                for o in result.outputs
            ],
        }
        settings.SPLITS_DIR.mkdir(parents=True, exist_ok=True)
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
        reference.status        = ProcessingStatus.PENDING_MANUAL_SPLIT
        reference.error_message = reason

        context = {
            "reason":        reason,
            "document_id":   reference.id,
            "original_name": reference.original_name,
            "total_pages":   total_pages,
            "timestamp":     datetime.now().isoformat(),
        }

        settings.MANUAL_REVIEW_DIR.mkdir(parents=True, exist_ok=True)

        context_path = settings.MANUAL_REVIEW_DIR / f"{reference.id}_context.json"
        context_path.write_text(
            json.dumps(context, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        source      = reference.normalized_path or reference.path
        destination = settings.MANUAL_REVIEW_DIR / f"{reference.id}_{reference.original_name}"
        shutil.copy2(source, destination)

        logger.error(
            f"[{reference.id}] split failed — manual required "
            f"file={reference.original_name!r} reason={reason!r}"
        )

    # ------------------------------------------------------------------ #
    #  Static Helpers                                                      #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _to_zero_indexed(page: int) -> int:
        return page - 1

    @staticmethod
    def _get_total_pages(doc_path: Path) -> int:
        with open(doc_path, "rb") as f:
            return len(pypdf.PdfReader(f).pages)

    @staticmethod
    def _resolve_output_path(document_id: str, part: SplitPart) -> Path:
        slug = part.type.value.replace("_", "")
        return settings.SPLITS_DIR / f"{document_id}_{slug}_{part.start}_{part.end}.pdf"

    @staticmethod
    def _parse_json(raw: str) -> dict:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            raise SplitError(f"No JSON found in LLM response: {raw[:200]!r}")
        try:
            return json.loads(match.group())
        except json.JSONDecodeError as exc:
            raise SplitError(f"Invalid JSON in LLM response: {exc}") from exc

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
