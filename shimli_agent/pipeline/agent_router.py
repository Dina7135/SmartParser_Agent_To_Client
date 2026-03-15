from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from agents.base_agent import AgentResult, BaseAgent
from agents.credit_note_agent import CreditNoteAgent
from agents.delivery_note_agent import DeliveryNoteAgent
from agents.invoice_agent import InvoiceAgent
from agents.validator_agent import ValidatorAgent
from exceptions.custom_exceptions import AgentProcessingError, UnroutableDocumentError
from models.base_document import DocumentType
from models.classification_result import ClassificationResult
from models.document_reference import DocumentReference
from models.split_result import SplitResult
from services.llm_service import LLMService
from services.splitter_service import SplitError, SplitterService
from config import settings
from utils.logger import logger


@dataclass(frozen=True)
class RouterResult:
    """
    The return value of AgentRouter.route().

    source_document_type:
        The document type identified by the classifier.
        For a consolidated invoice this is CONSOLIDATED_INVOICE even
        though agent_results contains Invoice + DeliveryNote results.

    source_reference:
        The original DocumentReference of the file that was processed.
        Used by ExcelService to get document_id and source_file name.

    agent_results:
        One entry per successfully extracted document.
        - INVOICE / DELIVERY_NOTE / CREDIT_NOTE  →  list of length 1
        - CONSOLIDATED_INVOICE                   →  invoice header (1)
                                                    + delivery notes (N)

    failed_references:
        DocumentReferences of parts that failed inside a consolidated
        invoice. Empty for simple documents.
        The pipeline copies these to for_manual_review/.
    """

    source_document_type: DocumentType
    source_reference:     DocumentReference
    agent_results:        list[AgentResult[Any]]
    failed_references:    list[DocumentReference] = field(default_factory=list)

    @property
    def partial(self) -> bool:
        """True when at least one part of a consolidated invoice failed."""
        return bool(self.failed_references)


class AgentRouter:
    """
    Routes a classified document to the correct extraction agent(s)
    and returns a RouterResult.

    Responsibilities:
        - Enforce confidence threshold (settings.ROUTER_MIN_CONFIDENCE)
        - Dispatch to the matching agent(s)
        - Handle consolidated invoices: split → extract invoice header
          and each delivery note, skip failed delivery notes with warning,
          raise immediately if the invoice header itself fails

    Not responsible for:
        - Classification          (ClassifierAgent)
        - Physical file moves     (ExtractionPipeline)
        - Excel export            (ExcelService)
        - Manual review writes    (ExtractionPipeline)

    All agents and route maps are built once in __init__ and reused.
    SplitterService is injected to keep this class unit-testable.
    """

    def __init__(
        self,
        llm_service:      LLMService,
        validator_agent:  ValidatorAgent,
        splitter_service: SplitterService,
    ) -> None:
        self._splitter = splitter_service

        self._invoice_agent       = InvoiceAgent(llm_service, validator_agent)
        self._delivery_note_agent = DeliveryNoteAgent(llm_service, validator_agent)
        self._credit_note_agent   = CreditNoteAgent(llm_service, validator_agent)

        self._simple_routes: dict[DocumentType, BaseAgent] = {
            DocumentType.INVOICE:       self._invoice_agent,
            DocumentType.DELIVERY_NOTE: self._delivery_note_agent,
            DocumentType.CREDIT_NOTE:   self._credit_note_agent,
        }

        self._part_agents: dict[DocumentType, BaseAgent] = {
            DocumentType.INVOICE:       self._invoice_agent,
            DocumentType.DELIVERY_NOTE: self._delivery_note_agent,
        }

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    def route(
        self,
        classification: ClassificationResult,
        reference:      DocumentReference,
    ) -> RouterResult:
        """
        Main entry point. Called once per document from ExtractionPipeline.

        Args:
            classification: result from ClassifierAgent.process()
            reference:      DocumentReference for the normalised file

        Returns:
            RouterResult — check .partial to detect incomplete extractions

        Raises:
            UnroutableDocumentError  — confidence below threshold, or
                                       doc_type has no handler
            AgentProcessingError     — agent failed after all retries, or
                                       consolidated invoice header failed,
                                       or split yielded zero extractable parts
            SplitError               — consolidated invoice could not be split
        """
        doc_type   = classification.doc_type
        confidence = classification.confidence

        logger.info(
            f"[{reference.id}] routing "
            f"type={doc_type.value!r} "
            f"confidence={confidence:.2f} "
            f"file={reference.original_name!r}"
        )

        if confidence < settings.ROUTER_MIN_CONFIDENCE:
            logger.warning(
                f"[{reference.id}] confidence {confidence:.2f} below threshold "
                f"{settings.ROUTER_MIN_CONFIDENCE} — routing to manual review"
            )
            raise UnroutableDocumentError(
                doc_type=doc_type,
                file_name=reference.original_name,
            )

        if doc_type in self._simple_routes:
            return self._handle_simple(
                reference, self._simple_routes[doc_type], doc_type
            )

        if doc_type == DocumentType.CONSOLIDATED_INVOICE:
            return self._handle_consolidated(reference)

        logger.warning(
            f"[{reference.id}] no handler for "
            f"type={doc_type.value!r} "
            f"file={reference.original_name!r}"
        )
        raise UnroutableDocumentError(
            doc_type=doc_type,
            file_name=reference.original_name,
        )

    # ------------------------------------------------------------------ #
    #  Simple route  (one agent → one result)                             #
    # ------------------------------------------------------------------ #

    def _handle_simple(
        self,
        reference: DocumentReference,
        agent:     BaseAgent,
        doc_type:  DocumentType,
    ) -> RouterResult:
        result = agent.process(reference)
        return RouterResult(
            source_document_type=doc_type,
            source_reference=reference,
            agent_results=[result],
        )

    # ------------------------------------------------------------------ #
    #  Consolidated invoice  (split → invoice header + delivery notes)    #
    # ------------------------------------------------------------------ #

    def _handle_consolidated(self, reference: DocumentReference) -> RouterResult:
        """
        Flow:
            1. SplitterService.split()
               → cuts the PDF, returns SplitResult with ready DocumentReferences
            2. _extract_parts() iterates outputs:
               - INVOICE part      → InvoiceAgent  (raises immediately on failure)
               - DELIVERY_NOTE     → DeliveryNoteAgent (skip + warn on failure)
               - other types       → skipped silently
            3. Raise if zero results were collected

        Returns RouterResult with partial=True when any delivery note failed.
        The pipeline is responsible for acting on partial results.
        """
        logger.info(f"[{reference.id}] consolidated invoice — starting split")

        split_result: SplitResult = self._splitter.split(reference)

        if not split_result.outputs:
            raise AgentProcessingError(
                message="SplitterService returned zero outputs.",
                file_name=reference.original_name,
            )

        logger.info(
            f"[{reference.id}] split complete — "
            f"{len(split_result.outputs)} part(s) "
            f"method={split_result.method.value} "
            f"confidence={split_result.confidence:.2f}"
        )

        agent_results, failed_references = self._extract_parts(
            reference, split_result
        )

        if not agent_results:
            raise AgentProcessingError(
                message=(
                    f"Consolidated invoice split into {len(split_result.outputs)} "
                    f"part(s) but all extractions failed — nothing to return."
                ),
                file_name=reference.original_name,
            )

        if failed_references:
            logger.warning(
                f"[{reference.id}] partial extraction — "
                f"{len(agent_results)} succeeded, "
                f"{len(failed_references)} failed "
                f"failed_ids={[r.id for r in failed_references]!r}"
            )
        else:
            logger.info(
                f"[{reference.id}] consolidated done — "
                f"{len(agent_results)} part(s) extracted"
            )

        return RouterResult(
            source_document_type=DocumentType.CONSOLIDATED_INVOICE,
            source_reference=reference,
            agent_results=agent_results,
            failed_references=failed_references,
        )

    def _extract_parts(
        self,
        parent_reference: DocumentReference,
        split_result:     SplitResult,
    ) -> tuple[list[AgentResult[Any]], list[DocumentReference]]:
        """
        Iterates split outputs and extracts each known part type.

        INVOICE parts:
            Critical — if extraction fails, raises AgentProcessingError
            immediately. Without the invoice header there is no payment
            record to associate the delivery notes with.

        DELIVERY_NOTE parts:
            Non-critical — failed parts are collected in failed_references
            so one bad note does not discard the rest.

        Other types:
            Skipped silently with a debug log.

        Returns:
            (agent_results, failed_references)
        """
        agent_results:     list[AgentResult[Any]]  = []
        failed_references: list[DocumentReference] = []

        for output in split_result.outputs:
            agent = self._part_agents.get(output.doc_type)

            if agent is None:
                logger.debug(
                    f"[{parent_reference.id}] skipping split part "
                    f"type={output.doc_type.value!r} "
                    f"pages={output.page_start}–{output.page_end}"
                )
                continue

            logger.info(
                f"[{parent_reference.id}] extracting "
                f"type={output.doc_type.value!r} "
                f"pages={output.page_start}–{output.page_end} "
                f"child_id={output.reference.id}"
            )

            try:
                result = agent.process(output.reference)
                agent_results.append(result)

            except AgentProcessingError as exc:
                if output.doc_type == DocumentType.INVOICE:
                    logger.error(
                        f"[{parent_reference.id}] invoice header extraction failed "
                        f"child_id={output.reference.id} "
                        f"error={exc!r}"
                    )
                    raise

                logger.warning(
                    f"[{parent_reference.id}] delivery note extraction failed — "
                    f"skipping part "
                    f"pages={output.page_start}–{output.page_end} "
                    f"child_id={output.reference.id} "
                    f"error={exc!r}"
                )
                failed_references.append(output.reference)

        return agent_results, failed_references