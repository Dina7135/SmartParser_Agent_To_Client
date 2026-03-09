import shutil
import uuid
from pathlib import Path

from config.settings import INCOMING_DIR, SUPPORTED_INPUT_FORMATS
from exceptions.custom_exceptions import DocumentParsingError, UnsupportedFileTypeError
from models.document_reference import DocumentReference
from utils.logger import logger


class FileService:

    def load(self, file_path: Path) -> DocumentReference:
        self._validate_exists(file_path)
        self._validate_is_file(file_path)
        self._validate_format(file_path)

        document_id = str(uuid.uuid4())
        incoming_path = self._copy_to_incoming(file_path, document_id)

        reference = DocumentReference(
            path=incoming_path,
            original_name=file_path.name.strip(),
            id=document_id,
        )

        logger.info(f"[{reference.id}] Received document: {reference.original_name} → {incoming_path}")
        return reference

    def _validate_exists(self, file_path: Path) -> None:
        if not file_path.exists():
            raise DocumentParsingError(
                message=f"File not found: {file_path}",
                file_name=str(file_path),
            )

    def _validate_is_file(self, file_path: Path) -> None:
        if not file_path.is_file():
            raise DocumentParsingError(
                message=f"Path is a directory, not a file: {file_path}",
                file_name=str(file_path),
            )

    def _validate_format(self, file_path: Path) -> None:
        if file_path.suffix.lower() not in SUPPORTED_INPUT_FORMATS:
            raise UnsupportedFileTypeError(
                message=f"Unsupported file type: {file_path.suffix}. Supported: {SUPPORTED_INPUT_FORMATS}",
                file_name=file_path.name,
            )

    def _copy_to_incoming(self, file_path: Path, document_id: str) -> Path:
        destination = INCOMING_DIR / f"{document_id}{file_path.suffix.lower()}"

        if not INCOMING_DIR.exists():
            logger.warning(f"INCOMING_DIR was missing, recreating: {INCOMING_DIR}")
            INCOMING_DIR.mkdir(parents=True, exist_ok=True)

        try:
            shutil.copy2(file_path, destination)
        except PermissionError as e:
            raise DocumentParsingError(
                message=f"Permission denied while copying file: {e}",
                file_name=file_path.name,
            )
        except OSError as e:
            raise DocumentParsingError(
                message=f"Failed to copy file to incoming (disk full or OS error): {e}",
                file_name=file_path.name,
            )

        return destination