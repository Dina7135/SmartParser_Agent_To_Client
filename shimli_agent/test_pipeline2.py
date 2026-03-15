import sys
from pathlib import Path

from agents.classifier_agent import ClassifierAgent
from agents.validator_agent import ValidatorAgent
from config.settings import OUTPUT_DIR, initialize_directories, validate_environment
from pipeline.agent_router import AgentRouter, RouterResult
from pipeline.extraction_pipeline import ExtractionPipeline, PipelineResult
from services.excel_service import ExcelService
from services.file_service import FileService
from services.llm_service import build_llm_service
from services.normalization_service import NormalizationService
from services.splitter_service import SplitterService
from utils.logger import logger

VARIOUS_DOCUMENTS_DIR = Path(
    r"C:\Users\user1\Documents\שעורי תכנות דיני\לפרקטיקום\שינפלד נדלן\SmartParser_Agent\Various_documents"
)


def _separator() -> None:
    print("\n" + "=" * 60 + "\n")


def _sanity_check(model) -> None:
    issues = []

    if not getattr(model, "document_number", None):
        issues.append("missing document_number")

    if not getattr(model, "document_date", None):
        issues.append("missing document_date")

    total     = getattr(model, "total_amount", None)
    is_credit = getattr(model, "document_type", None) and \
                model.document_type.value == "credit_note"
    if total is not None and total <= 0 and not is_credit:
        issues.append("total_amount <= 0")

    items = getattr(model, "line_items", None)
    if items is not None and len(items) == 0:
        issues.append("no line_items")

    if issues:
        print("  ⚠ sanity warnings:")
        for issue in issues:
            print(f"    • {issue}")


def _print_agent_result(agent_result) -> None:
    model      = agent_result.model
    validation = agent_result.validation

    _sanity_check(model)

    print(f"  סוג מסמך:    {model.document_type.value}")
    print(f"  מספר מסמך:   {model.document_number}")
    print(f"  תאריך:       {model.document_date}")
    print(f"  ספק:         {model.supplier_name}")

    total = getattr(model, "total_amount", None)
    if total is not None:
        print(f"  סכום כולל:   {total:,.2f}")

    if hasattr(model, "line_items") and model.line_items:
        print(f"  פריטים:      {len(model.line_items)}")
        for item in model.line_items[:3]:
            print(f"    • {item.description} — כמות: {item.quantity}")
        if len(model.line_items) > 3:
            print(f"    ... ועוד {len(model.line_items) - 3} פריטים")

    if validation:
        print(f"  validation:  {validation.overall_status} "
              f"(confidence: {validation.confidence_score:.2f})")
        failed = [c for c in validation.checks if c.status == "FAILED"]
        if failed:
            print("  כשלי validation:")
            for check in failed:
                print(f"    ✗ {check.field}: {check.message}")

    if model.extraction_notes:
        print(f"  הערות:       {model.extraction_notes}")


def _print_router_result(router_result: RouterResult) -> None:
    print(f"סוג מקור:  {router_result.source_document_type.value}")
    print(f"תוצאות:    {len(router_result.agent_results)}")

    if router_result.partial:
        print(f"  ⚠ partial — {len(router_result.failed_references)} חלק(ים) נכשלו")

    for i, agent_result in enumerate(router_result.agent_results, start=1):
        print(f"\n  --- תוצאה {i} ---")
        _print_agent_result(agent_result)


def _print_summary(result: PipelineResult) -> None:
    _separator()
    print("=== סיכום ריצה ===")
    print(f"עובדו:         {result.processed}")
    print(f"הצליחו:        {result.succeeded}")
    print(f"נכשלו:         {result.failed}")
    print(f"manual review: {result.manual_review}")

    if result.failed_references:
        print("\nקבצים שנכשלו:")
        for ref in result.failed_references:
            print(f"  ✗ {ref.original_name} — {ref.error_message}")


def build_pipeline() -> ExtractionPipeline:
    llm_service      = build_llm_service()
    validator_agent  = ValidatorAgent()
    splitter_service = SplitterService(llm_service)

    return ExtractionPipeline(
        file_service          = FileService(),
        normalization_service = NormalizationService(),
        classifier_agent      = ClassifierAgent(llm_service, validator_agent),
        router                = AgentRouter(
            llm_service      = llm_service,
            validator_agent  = validator_agent,
            splitter_service = splitter_service,
        ),
    )


def main() -> None:
    initialize_directories()
    validate_environment()

    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else VARIOUS_DOCUMENTS_DIR

    if not directory.exists():
        print(f"❌ תיקייה לא נמצאה: {directory}")
        sys.exit(1)

    print(f"מריץ על תיקייה: {directory}")

    pipeline = build_pipeline()

    logger.info(f"test_pipeline2 starting — directory={directory}")
    result   = pipeline.run(directory)

    _separator()
    print("=== תוצאות חילוץ ===")

    if not result.router_results:
        print("לא חולצו תוצאות.")
    else:
        for router_result in result.router_results:
            _separator()
            _print_router_result(router_result)

    _print_summary(result)

    if result.router_results:
        excel_service = ExcelService(OUTPUT_DIR)
        excel_path    = excel_service.export(result)
        print(f"\n✅ Excel נוצר: {excel_path}")


if __name__ == "__main__":
    main()
