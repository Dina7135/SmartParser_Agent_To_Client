import functools
from pathlib import Path
from config.settings import PROMPTS_DIR
from exceptions.custom_exceptions import DocumentParsingError
from utils.logger import logger

@functools.lru_cache(maxsize=None)
def _read_prompt_file(prompt_path: Path) -> str:
    return prompt_path.read_text(encoding="utf-8").strip()

def load_prompt(prompt_name: str, variables: dict[str, str] | None = None) -> str:
    prompt_path = PROMPTS_DIR / f"{prompt_name}.md"

    if not prompt_path.exists():
        raise DocumentParsingError(
            message=f"Prompt file not found: {prompt_name}.md",
            file_name=str(prompt_path)
        )

    text = _read_prompt_file(prompt_path)
    logger.info(f"Loaded prompt: {prompt_name}")

    if variables:
        for key, value in variables.items():
            text = text.replace(f"{{{{{key}}}}}", value)

    return text