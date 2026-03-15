from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from agents.classifier_agent import ClassifierAgent
from exceptions.custom_exceptions import (
    AgentProcessingError,
    DocumentParsingError,
    LLMConnectionError,
    UnroutableDocumentError,
)
from models.document_reference import DocumentReference, ProcessingStatus
from pipeline.agent_router import AgentRouter, RouterResult
from services.file_service import FileService
from services.normalization_service import NormalizationService
from utils.logger import logger


@dataclass
class PipelineResult:
    """
    סיכום ריצה אחת של ה-pipeline.

    router_results:    כל התוצאות המוצלחות — מועברות ל-ExcelService.
    failed_references: כל הקבצים שהועברו ל-manual review.
    failed:            סך כל הכשלים — כולל partial failures בתוך consolidated.
    """
    processed:         int                     = 0
    succeeded:         int                     = 0
    failed:            int                     = 0
    manual_review:     int                     = 0
    router_results:    list[RouterResult]      = field(default_factory=list)
    failed_references: list[DocumentReference] = field(default_factory=list)


class ExtractionPipeline:
    """
    Coordinates the full document extraction workflow.

    Pipeline steps per document:
        1. normalize  — convert image to PDF if needed
        2. classify   — identify document type
        3. route      — extract structured data via the correct agent(s)
        4. handle partial failures — copy failed parts to manual review
        5. save       — copy processed file to output/

    Failed documents are copied to for_manual_review/.
    LLMConnectionError stops the entire run immediately.
    """

    def __init__(
        self,
        file_service: FileService,
        normalization_service: NormalizationService,
        classifier_agent: ClassifierAgent,
        router: AgentRouter,
    ) -> None:
        self._file_service  = file_service
        self._normalization = normalization_service
        self._classifier    = classifier_agent
        self._router        = router

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    def run(self, directory: Path | None = None) -> PipelineResult:
        """
        סורקת תיקייה ומעבדת את כל הקבצים הנתמכים שבה.

        Args:
            directory: תיקייה לסריקה.
                       ברירת מחדל: VARIOUS_DOCUMENTS_DIR (בתוך FileService)

        Returns:
            PipelineResult עם סיכום הריצה וכל ה-RouterResults

        Raises:
            LLMConnectionError:   אם ה-API לא זמין — עוצר הכל
            DocumentParsingError: אם תיקיית המקור לא קיימת
        """
        references = self._file_service.scan_directory(directory)

        if not references:
            logger.info("pipeline finished — nothing to process")
            return PipelineResult()

        logger.info(f"pipeline starting — {len(references)} file(s) to process")

        result = PipelineResult(processed=len(references))

        for reference in references:
            router_result = self._process_one(reference)

            if router_result is None:
                result.failed        += 1
                result.manual_review += 1
                result.failed_references.append(reference)
                continue

            result.succeeded += 1
            result.router_results.append(router_result)

            for failed_ref in router_result.failed_references:
                self._file_service.copy_to_manual_review(
                    failed_ref,
                    reason="partial extraction in consolidated invoice",
                )
                result.failed        += 1
                result.manual_review += 1
                result.failed_references.append(failed_ref)

        logger.info(
            f"pipeline finished — "
            f"processed={result.processed} "
            f"succeeded={result.succeeded} "
            f"manual_review={result.manual_review} "
            f"failed={result.failed}"
        )

        return result

    # ------------------------------------------------------------------ #
    #  Single document processing                                          #
    # ------------------------------------------------------------------ #

    def _process_one(
        self,
        reference: DocumentReference,
    ) -> RouterResult | None:
        """
        מעבד מסמך בודד דרך כל שלבי ה-pipeline.

        Args:
            reference: DocumentReference של הקובץ לעיבוד

        Returns:
            RouterResult — עיבוד הצליח
            None         — הקובץ הועבר ל-manual review

        Raises:
            LLMConnectionError — תמיד מבעבעת, לא נתפסת כאן
        """
        reference.status = ProcessingStatus.PROCESSING
        logger.info(f"[{reference.id}] starting — file={reference.original_name!r}")

        try:
            normalized     = self._normalization.normalize(reference)
            logger.info(f"[{reference.id}] normalized")

            classification = self._classifier.process(normalized)
            logger.info(
                f"[{reference.id}] classified — "
                f"type={classification.model.doc_type.value!r} "
                f"confidence={classification.model.confidence:.2f}"
            )

            router_result = self._router.route(classification.model, normalized)
            logger.info(
                f"[{reference.id}] extracted — "
                f"{len(router_result.agent_results)} result(s) "
                f"partial={router_result.partial}"
            )

            self._file_service.save_to_output(normalized)
            logger.info(f"[{reference.id}] saved to output")

            return router_result

        except LLMConnectionError:
            logger.critical(
                f"[{reference.id}] LLM connection failed — stopping pipeline"
            )
            raise

        except UnroutableDocumentError as exc:
            logger.warning(f"[{reference.id}] unroutable — reason={exc!r}")
            self._file_service.copy_to_manual_review(reference, reason=str(exc))
            return None

        except (AgentProcessingError, DocumentParsingError) as exc:
            logger.error(f"[{reference.id}] processing failed — reason={exc!r}")
            self._file_service.copy_to_manual_review(reference, reason=str(exc))
            return None

        except Exception as exc:
            logger.exception(f"[{reference.id}] unexpected error — reason={exc!r}")
            self._file_service.copy_to_manual_review(
                reference,
                reason=f"unexpected error: {exc!r}",
            )
            return None