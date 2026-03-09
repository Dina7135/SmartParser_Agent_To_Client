from pathlib import Path
from typing import Protocol


class BaseProvider(Protocol):
    def send(self, pdf_path: Path, prompt: str, system_prompt: str = "") -> str:
        ...