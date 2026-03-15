from pathlib import Path

import dotenv

from config.settings import initialize_directories, validate_environment
from services.file_service import FileService
from services.llm_service import build_llm_service
from services.normalization_service import NormalizationService
from utils.logger import logger

TEST_FILE = Path(r"C:\\Users\\user1\\Documents\\שעורי תכנות דיני\\לפרקטיקום\\שינפלד נדלן\\SmartParser_Agent\\Various_documents\\3645.jpeg")


def test_pipeline() -> None:
    initialize_directories()
    validate_environment()

    file_service = FileService()
    normalization_service = NormalizationService()
    llm_service = build_llm_service()

    logger.info("=== Starting Pipeline Test ===")

    reference = file_service.load(TEST_FILE)
    logger.info(f"[{reference.id}] File loaded successfully")

    reference = normalization_service.normalize(reference)
    logger.info(f"[{reference.id}] Normalization complete")

    raw_response = llm_service.call(
        reference=reference,
        prompt_name="classify",
    )

    logger.info(f"[{reference.id}] Claude response: {raw_response}")

    print("\\n=== Claude Response ===")
    print(raw_response)
    print("======================\\n")


if __name__ == "__main__":
    dotenv.load_dotenv()
    test_pipeline()

