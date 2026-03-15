from pathlib import Path
from dotenv import load_dotenv
import os
from enum import Enum

ROOT_DIR = Path(__file__).parent.parent

dotenv_path = ROOT_DIR / ".env"
load_dotenv(dotenv_path=dotenv_path)

CLAUDE_MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 2048

MIN_CONFIDENCE_THRESHOLD = 0.85

class ProviderType(str, Enum):
    CLAUDE = "claude"

PROVIDER_REQUIRED_ENV_VARS = {
    ProviderType.CLAUDE: "CLAUDE_API_KEY",
}

DEFAULT_PROVIDER = ProviderType(
    os.getenv("DEFAULT_PROVIDER", ProviderType.CLAUDE.value)
)

NORMALIZE_TO_FORMAT = "pdf"
NORMALIZED_MEDIA_TYPE = "application/pdf"
SUPPORTED_INPUT_FORMATS = {".pdf", ".jpg", ".jpeg", ".png"}
MAX_PDF_SIZE_MB = 32
MAX_PDF_PAGES = 20
LLM_TIMEOUT_SECONDS = 120
LATENCY_WARNING_THRESHOLD = 15.0
NORMALIZATION_DPI = 150
NORMALIZATION_MAX_IMAGE_MB = 50
FINANCIAL_TOLERANCE_FACTOR = 0.001
FINANCIAL_MIN_TOLERANCE = 0.01
AGENT_MAX_RETRIES: int = 1
MAX_SPLIT_PAGES = 100
MAX_SPLIT_PARTS = 3
ENABLE_EMERGENCY_SPLIT = True
SPLIT_PROMPT = "split"
ROUTER_MIN_CONFIDENCE: float = 0.7
SPLIT_MIN_CONFIDENCE: float = 0.7
SPLIT_EMERGENCY_PROMPT = "split_emergency"

PROMPTS_DIR = ROOT_DIR / "prompts"
OUTPUT_DIR = ROOT_DIR / "output"
SAMPLE_DOCS_DIR = ROOT_DIR / "tests" / "sample_docs"
MANUAL_REVIEW_DIR = ROOT_DIR / "for_manual_review"
STORAGE_DIR = ROOT_DIR / "storage"
NORMALIZED_DIR = STORAGE_DIR / "normalized"
INCOMING_DIR = STORAGE_DIR / "incoming"
VARIOUS_DOCUMENTS_DIR = ROOT_DIR / "Various_documents"
SPLITS_DIR = STORAGE_DIR / "splits"

HEBREW_SYSTEM_PROMPT = """You are a document analysis expert specializing in Israeli business documents.
Documents may contain Hebrew, English, or mixed content.
Extract all fields exactly as they appear in the document, preserving the original language of each field.
Ensure all Hebrew strings are returned in correct logical reading order (not visual order).
If you encounter handwritten text, use context to disambiguate.
Return valid JSON only, no explanations."""

def initialize_directories() -> None:
    folders = [
        OUTPUT_DIR, PROMPTS_DIR, SAMPLE_DOCS_DIR,
        MANUAL_REVIEW_DIR, STORAGE_DIR, NORMALIZED_DIR, INCOMING_DIR
    ]
    for folder in folders:
        folder.mkdir(exist_ok=True, parents=True)

def validate_environment() -> None:
    required_env = PROVIDER_REQUIRED_ENV_VARS.get(DEFAULT_PROVIDER)

    if not required_env:
        raise ValueError(f"Unsupported provider: {DEFAULT_PROVIDER}")

    if not os.getenv(required_env):
        raise ValueError(
            f"Missing API key for provider '{DEFAULT_PROVIDER}'. "
            f"Expected env var: {required_env}"
        )