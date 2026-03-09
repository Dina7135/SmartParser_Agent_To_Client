import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from agents.classifier_agent import ClassifierAgent
from config import settings
from services.file_service import FileService
from services.llm_service import build_llm_service
from services.normalization_service import NormalizationService
from utils.logger import logger

DOCUMENTS_DIR = Path(
    r"C:\Users\user1\Documents\שעורי תכנות דיני\לפרקטיקום\שינפלד נדלן\SmartParser_Agent\Various_documents"
)

SUPPORTED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}

DIVIDER = "─" * 60


def print_header() -> None:
    print("\n" + "═" * 60)
    print("   🔍  Shimli Classifier Test")
    print("═" * 60)
    print(f"📁 Directory: {DOCUMENTS_DIR}")
    print(f"🎯 Threshold: {settings.MIN_CONFIDENCE_THRESHOLD}")
    print("═" * 60 + "\n")


def print_result(
    file_name: str,
    result,
    processing_time: float,
) -> None:
    confidence = result.model.confidence
    doc_type = result.model.doc_type
    reason = result.model.reason

    status = (
        "✅ extraction"
        if confidence >= settings.MIN_CONFIDENCE_THRESHOLD
        else "⚠️  manual review"
    )

    print(DIVIDER)
    print(f"📄 File:       {file_name}")
    print(f"🏷️  Type:       {doc_type}")
    print(f"📊 Confidence: {confidence:.2f}  →  {status}")
    print(f"💬 Reason:     {reason}")
    print(f"⏱️  Time:       {processing_time:.2f}s")

    if result.model.top_candidates:
        print("🔝 Top candidates:")
        for candidate in result.model.top_candidates:
            bar = "█" * int(candidate.confidence * 20)
            print(f"   {candidate.doc_type:<25} {candidate.confidence:.2f}  {bar}")


def print_error(file_name: str, error: Exception) -> None:
    print(DIVIDER)
    print(f"📄 File:  {file_name}")
    print(f"❌ Error: {type(error).__name__}: {error}")


def print_summary(
    total: int,
    succeeded: int,
    above_threshold: int,
    failed: int,
) -> None:
    print("\n" + "═" * 60)
    print("   📊  Summary")
    print("═" * 60)
    print(f"   Total files:       {total}")
    print(f"   ✅ Succeeded:      {succeeded}")
    print(f"   🎯 Above threshold:{above_threshold}")
    print(f"   ⚠️  Manual review:  {succeeded - above_threshold}")
    print(f"   ❌ Failed:         {failed}")
    print("═" * 60 + "\n")


def collect_files(directory: Path) -> list[Path]:
    files = [
        f for f in sorted(directory.iterdir())
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    return files


def run_tests() -> None:
    print_header()

    if not DOCUMENTS_DIR.exists():
        print(f"❌ Directory not found: {DOCUMENTS_DIR}")
        return

    files = collect_files(DOCUMENTS_DIR)

    if not files:
        print(f"⚠️  No supported files found in {DOCUMENTS_DIR}")
        print(f"   Supported formats: {SUPPORTED_EXTENSIONS}")
        return

    print(f"📂 Found {len(files)} files to test\n")

    file_service = FileService()
    normalization_service = NormalizationService()
    llm_service = build_llm_service()
    classifier = ClassifierAgent(llm_service)

    total = len(files)
    succeeded = 0
    above_threshold = 0
    failed = 0

    for file_path in files:
        try:
            # load
            reference = file_service.load(file_path)

            # normalize
            reference = normalization_service.normalize(reference)

            # classify
            result = classifier.process(reference)

            succeeded += 1
            if result.model.confidence >= settings.MIN_CONFIDENCE_THRESHOLD:
                above_threshold += 1

            print_result(
                file_name=file_path.name,
                result=result,
                processing_time=result.processing_time,
            )

        except Exception as e:
            failed += 1
            print_error(file_name=file_path.name, error=e)
            logger.exception(f"Test failed for {file_path.name}: {e}")

    print_summary(
        total=total,
        succeeded=succeeded,
        above_threshold=above_threshold,
        failed=failed,
    )


if __name__ == "__main__":
    run_tests()